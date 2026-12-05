# Outbox When Reliable Messaging Is Needed in Spring Batch

## Lesson Objectives

Suppose a Spring Batch job normalizes 20 million orders. Whenever an order status is successfully written to the database, the system must emit an `order.normalized.v1` event so search, data warehouse, or downstream services learn of the change. If the writer **commits the database first and then sends the message**, the worker can crash right between the two operations and the message is lost forever. If it **sends the message before committing**, consumers may receive an event for a change that the database later rolls back.

**Transactional Outbox** solves this problem by writing **both the business change and the event to emit inside the same database transaction**, then using a separate publisher to read the outbox and forward events to the broker. This guarantees the event intent is durably stored alongside business state, yet **does not automatically guarantee the broker receives the event only once**. A publisher may resend if an ACK is lost, so consumers generally must be idempotent.

This lesson **“Outbox When Reliable Messaging Is Needed”** belongs to the **Transaction boundary** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module explores scaling Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed processing while measuring bottlenecks, ensuring thread safety, handling retries/restarts, and operating jobs within real resource limits. An outbox is a critical boundary whenever a chunk both mutates a database and must reliably notify other systems.

After completing this lesson, you will be able to:

- Explain the **dual-write** bug and why a JDBC transaction does not automatically encompass a message broker.
- Trace the flow: business write → outbox insert → commit → publisher → broker → consumer.
- Design a PostgreSQL outbox table with event IDs, business versions, payloads, statuses, and retry metadata.
- Use Spring Batch 5.x to write business state and outbox atomically using the same `DataSource`/transaction manager.
- Choose between a polling publisher or Change Data Capture (CDC), understanding the limits of each approach.
- Use `FOR UPDATE SKIP LOCKED`, leases, and fencing tokens when multiple publishers run concurrently.
- Distinguish broker ACKs, database commits, at-least-once delivery, and business idempotency.
- Preserve per-aggregate ordering when business rules require it.
- Design inbox/deduplication, retries, DLQ/quarantine, restarts, backpressure, cleanup, and observability.
- Test critical crash windows and evaluate useful throughput rather than raw send attempts.

## 1. The Dual-Write Problem: Two Systems, Two Commits

A naïve writer typically does:

~~~java
saveOrderToDatabase(order);
kafkaTemplate.send("order-events", order.id(), event);
~~~

This looks reasonable, yet at least two stores hold state: **the database** and **the broker**. The two do not share a transaction by default.

| Order | Failure window | Consequence |
| --- | --- | --- |
| DB commit → publish | Worker dies after commit, before publish | DB has data; consumers never find out |
| Publish → DB commit | DB rolls back after broker received event | Consumers see an event for a non-existent change |
| Publish inside DB transaction | Broker receives event then DB transaction rolls back | Broker does not automatically roll back with JDBC |
| DB commit → publish → mark “sent” | Broker receives event, worker dies before recording status | Publisher after restart may send duplicates |
| Resend on timeout | Broker received event yet ACK was lost | Same event may be emitted twice |

Failures come not only from JVM crashes. DB failovers, broker partitions, process kills, network timeouts, pod evictions, and rolling deploys can all strike between the two operations.

### Why Wrapping with `@Transactional` Is Not Enough

Spring `@Transactional` with `DataSourceTransactionManager` or `JdbcTransactionManager` normally coordinates the configured **database transaction**. It does not automatically make broker publishing part of the same atomic commit. True distributed transactions require a supporting protocol/coordinator and resource managers; never infer that from an annotation.

For most event-driven batch pipelines, an Outbox is the pragmatic way to avoid an XA transaction spanning database and broker, trading off for **eventual publication** and duplicate handling.

## 2. Three Invariants of Transactional Outbox

The design must uphold at least three invariants:

**Invariant A — Atomic intent:** if a business change commits, a matching event intent is persisted in the outbox **in the same commit**; if the transaction rolls back, both roll back together.

**Invariant B — Durable retry:** after business commit, publishers can stop/restart while unsent events remain in storage for retries.

**Invariant C — Duplicate-safe downstream:** if the same event is delivered again, consumers never apply the business side effect twice.

Invariant A relies on **actually sharing the same database transaction**; B relies on durable storage, polling/CDC, and retention policies; C relies on business IDs, uniqueness, inbox/idempotency, and consumer-side transactions.

**An Outbox does NOT automatically guarantee:**

- Broker delivery strictly once across every failure window.
- Zero event publication latency.
- Global ordering across all aggregates or all partitions.
- Two separate databases committing atomically together.
- Consumer-side HTTP or email side effects automatically joining DB transactions.
- Zero data loss if an operator mistakenly deletes outbox rows before publishing.

## 3. End-to-End Architecture

~~~mermaid
flowchart LR
    IN[["Spring Batch input"]] --> S["Chunk Step"]
    S --> TX[["Single business DB transaction"]]
    TX --> B[("Business tables")]
    TX --> O[("Outbox events")]
    O --> PUB["Outbox Publisher / CDC"]
    PUB --> MQ[["Kafka / RabbitMQ"]]
    MQ --> C["Consumer service"]
    C --> I[("Inbox / Consumer DB")]
    C --> DOWN["Business side effect"]
~~~

The core idea is that both branches from `TX` to `B` and `O` belong to **one database transaction**. The `O → PUB → MQ` branch occurs **after commit**, retrying independently of the original `StepExecution`.

### Why Separate the Publisher from the Writer?

If a Spring Batch writer performs network publishing inside the transaction, the transaction must wait on the broker. That both lengthens DB connection/row lock holds and still fails to make the network call atomic with the DB.

Separating the publisher helps:

- Keep chunk transactions shorter.
- Let worker jobs finish independently of brief broker outages.
- Prevent broker failures from rolling back already-committed business data.
- Let publishers scale/retry independently according to backlog.
- Keep durable events available for reconciliation and controlled replay.

In return, the system must manage **outbox backlog, ordering, duplication, cleanup, and the “business committed, event not yet emitted” state**.

## 4. Distinguishing Step, `JobRepository`, and Publisher Transactions

Multiple transaction boundaries can coexist in Spring Batch:

| Boundary | Scope | What to verify |
| --- | --- | --- |
| **Chunk transaction** | Reader/processor/writer per Step configuration | Do business write and outbox insert actually share the same resource manager? |
| **`JobRepository` metadata** | `StepExecution`, read/write counts, `ExecutionContext` checkpoints | Same DB/transaction or a different `DataSource`? |
| **Publisher claim transaction** | Claims outbox rows to send | Ends before network send |
| **Publisher publish operation** | Broker client and ACK/confirm | Not atomic with outbox state by default |
| **Publisher mark-SENT transaction** | Persists publish result in DB | ACK can arrive before this transaction runs |
| **Consumer transaction** | Inbox/dedupe and downstream DB write | Do they share the same DB transaction? |

If `JobRepository` sits in database A while business tables and the outbox sit in database B, Step metadata updates and business writes **do not share an atomic transaction across both DBs**. Restart/idempotency mechanisms must tolerate metadata checkpoints lagging behind business commits or vice versa, depending on setup.

**The right transaction boundary for Outbox:** business updates and outbox inserts must use **the same `DataSource` connection/transaction manager** or a verified distributed transaction mechanism. One `@Transactional` annotation on a service is insufficient if the two repositories use different transaction managers.

## 5. When Is Outbox the Right Choice?

**Consider Outbox when:**

- Business state **must be saved** even during temporary broker outages.
- Every valid commit must yield an event publishable later.
- Events feed critical downstream systems: search indexes, accounting ledgers, analytics pipelines, integration services.
- The system must retry publication after worker crashes/pod evictions.
- Emitting events **shortly after commit** is acceptable.
- Consumers can implement idempotency/deduplication.

**Not every event needs an Outbox:**

- Progress/debug metrics can drop a few data points without breaking business rules.
- Logs can ship through centralized logging rather than a business outbox.
- Explicitly best-effort notifications can choose lighter mechanisms.
- If an application stores state solely in a transactional broker or solely in one DB, the dual-write issue may not arise in the same form.

**Decision question:** if a worker commits to the DB successfully yet fails to emit the message, is business correctness violated? If yes, an outbox is a strong candidate.

## 6. PostgreSQL Data Model

Examples use **PostgreSQL**; production requires tuning indexes, partitioning, retention, and permissions. Business table:

~~~sql
CREATE TABLE order_projection (
    order_id BIGINT PRIMARY KEY,
    source_version BIGINT NOT NULL,
    normalized_status TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (source_version >= 0)
);
~~~

Outbox table:

~~~sql
CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id BIGINT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'CLAIMED', 'SENT', 'DEAD')),
    attempts INTEGER NOT NULL DEFAULT 0
        CHECK (attempts >= 0),
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    leased_by TEXT,
    lease_token UUID,
    lease_until TIMESTAMPTZ,
    published_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (aggregate_type, aggregate_id,
            aggregate_version, event_type)
);
~~~

Suggested polling indexes:

~~~sql
CREATE INDEX idx_outbox_pending_schedule
    ON outbox_event (next_attempt_at, created_at, event_id)
    WHERE status = 'PENDING';

CREATE INDEX idx_outbox_claimed_lease
    ON outbox_event (lease_until, event_id)
    WHERE status = 'CLAIMED';

CREATE INDEX idx_outbox_aggregate_order
    ON outbox_event (aggregate_type, aggregate_id,
                     aggregate_version);
~~~

### Column Meanings

| Column | Purpose |
| --- | --- |
| `event_id` | Durable identity of a logical event; unchanged across retries |
| `aggregate_type/id` | Business entity type and key |
| `aggregate_version` | Business state version to manage ordering/stale events |
| `event_type` | Versioned event name per schema contract |
| `payload` | Event body to emit, persisted in the same transaction |
| `status` | `PENDING`/`CLAIMED`/`SENT`/`DEAD` for polling |
| `attempts` | Number of publisher claim/send attempts per policy |
| `next_attempt_at` | Timestamp when retry becomes eligible |
| `leased_by/lease_token/lease_until` | Temporary claim ownership across multiple publishers |
| `published_at` | When application recorded broker ACK/confirm |
| `created_at` | Enqueue timestamp for backlog and latency tracking |

**Note:** the unique key `(aggregate,version,type)` implies **at most one event of that type per version**. If the business contract allows multiple distinct events of the same type/version, adjust the constraint using an appropriate business event ID/version/subsequence.

### Schema Does Not Replace Domain Contracts

Never store arbitrary unversioned payloads without a schema. If an event saves JSON that consumers cannot parse after a deploy, the publisher can emit durably while the pipeline still breaks. Maintain backward compatibility and DLQ/quarantine.

## 7. Writing Business State and Outbox in **One SQL Transaction**

A useful PostgreSQL pattern uses a data-modifying CTE: insert an outbox event only when state is actually inserted or advances in version.

~~~sql
WITH changed AS (
    INSERT INTO order_projection (
        order_id, source_version, normalized_status
    )
    VALUES (
        :orderId, :sourceVersion, :normalizedStatus
    )
    ON CONFLICT (order_id)
    DO UPDATE SET
        source_version = EXCLUDED.source_version,
        normalized_status = EXCLUDED.normalized_status,
        updated_at = now()
    WHERE order_projection.source_version
          < EXCLUDED.source_version
    RETURNING order_id, source_version, normalized_status
)
INSERT INTO outbox_event (
    event_id,
    aggregate_type,
    aggregate_id,
    aggregate_version,
    event_type,
    payload
)
SELECT
    :eventId,
    'order',
    c.order_id,
    c.source_version,
    'order.normalized.v1',
    jsonb_build_object(
        'orderId', c.order_id,
        'sourceVersion', c.source_version,
        'normalizedStatus', c.normalized_status
    )
FROM changed AS c;
~~~

This SQL **must run inside the same transaction** as related chunk business operations. If `changed` returns no row because the source version was already processed or superseded, no new outbox event is inserted.

**Why is this mechanism atomic?**

- The CTE updates `order_projection` and executes `INSERT outbox_event` in a single SQL statement.
- If the outbox insert hits a unique violation or DB error, the statement/transaction rolls back per DB semantics, preventing committing business state without its event.
- When the chunk transaction commits, state and event intent become durable together.

### Business Semantic Limits

- This is a **snapshot by `source_version`**, not a delta event requiring every intermediate step.
- If payloads differ at the same `sourceVersion`, the predicate skips the later write; add **conflict detection** if business rules treat that as an error.
- `eventId` must remain **stable per business operation** across retries/restarts. Never call `UUID.randomUUID()` on every writer retry.
- If an event already exists due to a duplicate `eventId` while a different business update has not committed, the unique constraint may fail the transaction; treat that as an investigation signal rather than slapping `ON CONFLICT DO NOTHING` to silently drop events.
- The example does not cover record deletions or multiple event types on the same version; extend the contract if required.

## 8. Spring Batch 5.x: `ItemWriter` Sharing the Transaction

Java 17, Spring Batch 5.x, and Spring JDBC example. `OrderNormalization` holds **already-normalized** data with a stable event ID from upstream or an earlier stage.

~~~java
import java.util.UUID;

import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

record OrderNormalization(
        long orderId,
        long sourceVersion,
        String normalizedStatus,
        UUID eventId) {}

public final class OrderProjectionOutboxWriter
        implements ItemWriter<OrderNormalization> {

    private static final String SQL = """
        WITH changed AS (
            INSERT INTO order_projection (
                order_id, source_version, normalized_status
            )
            VALUES (:orderId, :sourceVersion, :normalizedStatus)
            ON CONFLICT (order_id)
            DO UPDATE SET
                source_version = EXCLUDED.source_version,
                normalized_status = EXCLUDED.normalized_status,
                updated_at = now()
            WHERE order_projection.source_version
                  < EXCLUDED.source_version
            RETURNING order_id, source_version, normalized_status
        )
        INSERT INTO outbox_event (
            event_id, aggregate_type, aggregate_id,
            aggregate_version, event_type, payload
        )
        SELECT
            :eventId, 'order', c.order_id, c.source_version,
            'order.normalized.v1',
            jsonb_build_object(
                'orderId', c.order_id,
                'sourceVersion', c.source_version,
                'normalizedStatus', c.normalized_status
            )
        FROM changed c
        """;

    private final NamedParameterJdbcTemplate jdbc;

    public OrderProjectionOutboxWriter(
            NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void write(
            Chunk<? extends OrderNormalization> chunk) {

        for (OrderNormalization order : chunk.getItems()) {
            MapSqlParameterSource parameters =
                    new MapSqlParameterSource()
                    .addValue("orderId", order.orderId())
                    .addValue("sourceVersion",
                            order.sourceVersion())
                    .addValue("normalizedStatus",
                            order.normalizedStatus())
                    .addValue("eventId", order.eventId());

            jdbc.update(SQL, parameters);
        }
    }
}
~~~

### Why Doesn't the Writer Open a Transaction Itself?

In a chunk-oriented step, `PlatformTransactionManager` is passed to `StepBuilder.chunk` so the framework opens a transaction per chunk. When `NamedParameterJdbcTemplate` uses **the `DataSource` managed by that transaction manager**, writer SQL statements participate in the transaction-bound connection.

**Dangerous mistake:** putting `REQUIRES_NEW` on the outbox insert or using a different `DataSource` than the business write. That allows business rollback with outbox commit, or vice versa.

### Things to Verify in a Real Project

- The Step uses the right `JdbcTransactionManager`/`DataSourceTransactionManager` for the business DB.
- `NamedParameterJdbcTemplate` actually points to that same `DataSource`.
- The writer never opens an out-of-transaction connection via `DriverManager.getConnection`.
- Stored procedures/triggers produce no out-of-transaction side effects.
- Event IDs remain unchanged if the reader restarts and items replay.
- If one chunk contains multiple records for the same aggregate, business version/order handling follows explicit rules.
- Logs and metrics never claim a message was published immediately upon inserting an outbox row.

**Performance note:** the example runs one statement per item for clarity. For high throughput, consider JDBC batching, multi-row SQL, or staging/merge; atomicity, uniqueness, ordering, and transaction boundaries must still be tested.

## 9. Configuring the Chunk Step and `TransactionManager`

Example Spring Batch 5.x worker step using the business DB's transaction manager:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step normalizeOrdersStep(
        JobRepository jobRepository,
        PlatformTransactionManager businessTransactionManager,
        ItemReader<OrderNormalization> reader,
        ItemWriter<OrderNormalization> writer) {

    return new StepBuilder(
            "normalizeOrdersStep", jobRepository)
            .<OrderNormalization, OrderNormalization>chunk(
                    250, businessTransactionManager)
            .reader(reader)
            .writer(writer)
            .build();
}
~~~

`JobRepository`, reader, writer, transaction manager, and `DataSource` beans must be defined in the application. This is an example, **not a standalone runnable project**.

### Restart Policy

A chunk can be reprocessed after a transaction rollback or crash. If the CTE committed before Step metadata updated on another resource, replaying the same `sourceVersion` produces no duplicate business update/event. That protects projection state against duplicates, yet you must verify **all other side effects** in writers/processors.

Never assume `@StepScope` guarantees transaction atomicity or thread safety. `@StepScope` scopes to `StepExecution`; in multi-threaded chunks, multiple chunk threads can still access a step-scoped bean concurrently.

## 10. Idempotency Keys and Event Identity Across Retries/Restarts

A common bug:

~~~java
public void write(Order order) {
    UUID eventId = UUID.randomUUID();
    insertBusinessAndOutbox(order, eventId);
}
~~~

When the writer is re-invoked after a timeout/restart, the event ID changes. The unique constraint on `event_id` **no longer recognizes** the same logical event.

### How to Choose an ID

- Use a stable business event ID provided by upstream when available.
- Or compute a deterministic ID from business identity, source version, event type, and a defined namespace.
- Never embed `JobExecutionId`/`StepExecutionId` in the ID if deduplication must work **across restarts**.
- Never use a transport-generated Kafka message ID as the default business key.
- For delta events, identity must represent **each individual operation**, not just the aggregate ID; two valid deltas on the same aggregate must have distinct IDs.

Example logical identity:

~~~text
businessEventId = upstream_event_uuid_42
aggregateType = order
aggregateId = 9000123
sourceVersion = 17
eventType = order.normalized.v1
~~~

**Important:** if payloads differ at the same `businessEventId`/version, detect the schema/data conflict. Never just slap `ON CONFLICT DO NOTHING` and silently treat two different events as one.

## 11. Chunk Retries Differ from Publisher Retries

Separate the two workflows:

~~~mermaid
flowchart TD
    B["Spring Batch chunk"] --> X{"Business + outbox transaction"}
    X -->|Commit| COM["Durable PENDING outbox"]
    X -->|Rollback| RET["Chunk retry / fail"]
    COM --> PUB["Independent Publisher"]
    PUB --> A{"Broker ACK/confirm?"}
    A -->|Yes| SENT["Mark SENT in DB"]
    A -->|No/UNKNOWN| LATER["Retry per policy"]
    LATER --> PUB
~~~

**Chunk retry** occurs before business commit or after an error visible to the transaction manager/`JobRepository`. **Publisher retry** occurs after the outbox row has committed, and can continue even after the original `JobExecution` is `COMPLETED`.

### Mistakes to Avoid

- Catching a publisher error and trying to roll back already-committed business changes: old commits cannot be rolled back that way.
- Mutating business state again when the publisher loses an ACK: unnecessary; simply retry publication.
- Allowing a `REQUIRES_NEW` outbox insert to emit an event when the business step rolls back: breaks atomicity.
- Treating `JobExecution COMPLETED` as proof that the broker received all outbox events: **false** when publication is async.
- Treating `outbox status SENT` as proof the consumer succeeded: usually it only means the producer received a broker ACK/confirm.

## 12. Polling Publisher vs. CDC: Two Solution Families

| Approach | How it works | Pros | Risks/costs |
| --- | --- | --- | --- |
| **Polling publisher** | Queries/claims `PENDING` rows and sends | Easy control over retries, batching, rate limits | Polling load, leases/reclaim, ordering |
| **CDC / log tailing** | Tails committed changes in DB WAL/binlog | Avoids scanning `PENDING`; can preserve DB log order | Connectors, WAL retention, snapshots/schema evolution |
| **Direct app dual write** | Writer calls DB and broker separately | Simple initially | **No atomic intent** without distributed transactions |
| **XA/2PC** | Coordinates resource managers | Atomic per protocol | Support/coordination/availability/complexity |

A system might start with a polling publisher and switch to CDC as volume grows. When migrating, build a cutover plan so **two publishers never emit the same event uncontrollably** and no transition gap is missed.

### Polling Is Still Eventual Consistency

Publishers may take seconds after commit to publish. If SLAs require events to reach consumers within 100 ms, benchmark p95/p99 publication lag; adding indexes and batching may not suffice if DB I/O, brokers, or consumers are saturated.

## 13. Polling: Claiming Outbox Rows with `SKIP LOCKED`

With multiple publisher workers, never let all workers read the same `PENDING` rows and send them together.

A PostgreSQL pattern to **claim inside a short transaction**:

~~~sql
WITH candidates AS (
    SELECT event_id
    FROM outbox_event
    WHERE (
        status = 'PENDING'
        AND next_attempt_at <= now()
    ) OR (
        status = 'CLAIMED'
        AND lease_until < now()
    )
    ORDER BY created_at, event_id
    FOR UPDATE SKIP LOCKED
    LIMIT :batchSize
)
UPDATE outbox_event AS e
SET status = 'CLAIMED',
    leased_by = :publisherId,
    lease_token = :leaseToken,
    lease_until = now()
        + (:leaseSeconds * INTERVAL '1 second'),
    attempts = attempts + 1
FROM candidates AS c
WHERE e.event_id = c.event_id
RETURNING
    e.event_id, e.aggregate_id, e.aggregate_version,
    e.event_type, e.payload, e.lease_token, e.attempts;
~~~

### Proper Usage

1. Open a DB transaction for **claiming**.
2. Execute the claim query above.
3. **Commit the claim transaction immediately**, releasing row locks.
4. Send messages to the broker **outside the claim transaction**.
5. Once broker ACK/confirm is verified, mark `SENT` in another short transaction.
6. On send failure, schedule retry and release the lease per policy.

`FOR UPDATE SKIP LOCKED` is great for **work-queue claiming**: other publishers skip locked rows and pick unclaimed ones. It does not guarantee strict global ordering or fairness.

**Never hold a transaction with row locks while calling Kafka/RabbitMQ.** Network sends can block for seconds, causing DB contention and defeating the purpose of separating the publisher.

### Limits of This Example

- `:leaseToken` must be freshly generated per **claim/batch claim** to distinguish old and new workers.
- Do not claim so many rows that leases expire before processing finishes.
- `lease_until < now()` is the reclaim condition; a slow/hung old producer may still be sending.
- Each event needs max attempts, dead-letter/quarantine policies, and retry backoff.
- When per-aggregate ordering is required, the generic claim query above is **insufficient**; see later sections.

## 14. Leases, Fencing, and Zombie Publishers

A publisher may claim a batch of 100 events and then suffer a GC pause/network timeout longer than the lease. A new publisher reclaims event E42; then the old publisher wakes up and also sends E42.

~~~text
T0  Publisher A claims E42, token=A1, lease until 10:00:30
T1  A pauses before or during publish
T2  Lease expires
T3  Publisher B claims E42, token=B9
T4  B sends E42
T5  A recovers and also sends E42
~~~

**Leases do not guarantee “send only once”.** They coordinate and reclaim work, yet network side effects already emitted cannot be recalled by changing a DB token.

### Fencing Tokens Protect DB State

When marking `SENT`:

~~~sql
UPDATE outbox_event
SET status = 'SENT',
    published_at = now(),
    leased_by = NULL,
    lease_token = NULL,
    lease_until = NULL
WHERE event_id = :eventId
  AND status = 'CLAIMED'
  AND lease_token = :leaseToken;
~~~

If Publisher A holds a stale token, the update affects **0 rows** after B has reclaimed; A cannot erase/overwrite the newer state. This protects **database updates via fencing**, not preventing A from having already published to the broker. Hence consumers still need deduplication.

### When Publishing Exceeds Lease Duration

- Size leases from p99 publish+confirm latency and batch size.
- Or implement **fenced** lease heartbeats/extensions while publishers remain active.
- Cap in-flight sends and concurrency.
- When a `SENT` update returns 0 rows, log/record a metric and reconcile—never treat it as unqualified success.
- Avoid using per-JVM clocks for lease ordering; let DB time govern whenever possible.

## 15. Wait for Broker ACK/Confirm Before Marking `SENT`

A `CLAIMED` event must never be marked `SENT` **merely because the client called `send()` successfully in local memory**. Wait for broker acceptance per configured delivery semantics/ACK level.

With **Kafka**, understand async producer sends/futures, acknowledgements, and `acks`/idempotent producer settings. With **RabbitMQ**, use publisher confirms/returns/routing guarantees matching your topology. Broker acceptance/ACK does not mean consumers have applied the business effect.

Timeline:

~~~text
Publisher claims E42 → DB COMMIT claim
Publisher sends E42 → Broker ACK/confirm
Publisher marks E42 SENT → DB COMMIT status
~~~

**Failure window that polling alone cannot eliminate:**

~~~text
Broker ACK succeeds
    ↓
Publisher dies before marking SENT
    ↓
Lease expires / retries
    ↓
Broker receives E42 again
~~~

That is why delivery is typically described as **at-least-once** when publication and retries are well designed—never promise **exactly-once broker delivery**.

### Broker ACKs May Not Suffice in Every Setup

- Kafka durability also depends on replication/ISR/`acks` policies and broker operations.
- RabbitMQ publisher confirms mean the broker accepted the publish per contract; messages can still drop if routing fails and returns/mandatory policies are unchecked.
- Broker retention/TTL or compacted-topic policies can delete messages over time; an outbox does not change downstream retention.
- ACK timeouts yield **`UNKNOWN`** state: you cannot know for sure whether the broker received the message.

**Rule:** without reliable confirmation, never mark `SENT`; retries can produce duplicates, so idempotent consumers are mandatory.

## 16. Publisher Failures and Retry Scheduling

An event can fail due to:

- Broker unavailable, DNS/TLS/permission errors.
- Invalid routing key/non-existent topic.
- Payload schema rejected by consumer/broker.
- Message exceeding size limits.
- Throttling/quotas.
- Worker crash after claim.
- Successful publish with lost ACK.

Never retry every error immediately on the same cadence.

Example updating failure and retry schedule (in a short transaction):

~~~sql
UPDATE outbox_event
SET status = CASE
        WHEN attempts >= :maxAttempts THEN 'DEAD'
        ELSE 'PENDING'
    END,
    next_attempt_at = :nextAttemptAt,
    leased_by = NULL,
    lease_token = NULL,
    lease_until = NULL
WHERE event_id = :eventId
  AND status = 'CLAIMED'
  AND lease_token = :leaseToken;
~~~

After this statement, the publisher must check affected rows; 0 rows can mean the lease was reclaimed, so it must not overwrite another worker's state.

### Retry Budgets and Poison Events

| Error type | Policy suggestion |
| --- | --- |
| Brief broker disconnect | Retry with exponential backoff + jitter |
| Throttling | Respect quotas and back off |
| Oversized message/unfixable serialization | `DEAD`/quarantine with diagnostics |
| Wrong topic/queue mapping | Alert deployment; never hot-retry infinitely |
| ACL/credential failure | Pause publication or mark publisher `BLOCKED`, fix config |
| `UNKNOWN` broker ACK status | Safe to retry if consumers deduplicate |
| Expired row lease | Controlled reclaim without losing events |

`DEAD` here means **failed to publish within publisher policy, requiring investigation/replay**; never delete silently. Replays must preserve event identity, payload, and audit trails.

### Jitter and Synchronized Retries

If thousands of publisher retries share a fixed 2-second timeout, they can wake up in lockstep. Jittered backoff, concurrency limits, and circuit breakers curb retry storms. Never spin up 100 publisher threads simply because the backlog grows while the broker is down.

## 17. Chunk Commit Succeeded Yet Publishers Have Not Run Yet: What State Is That?

A Spring Batch `JobExecution` can reach `COMPLETED` while the outbox still holds millions of `PENDING` rows.

This **is not necessarily a job bug** if the contract defines: “the job finishes once business state and event intents commit; downstream publication is a separate pipeline”.

However, distinguish two SLAs:

- **Business commit SLA:** time for chunks to persist state/outbox.
- **Event publication SLA:** interval from `outbox.created_at` to broker ACK or consumer completion.

If business rules require **all events published before declaring the job complete**, add a **barrier/wait step** after the writer to await `SENT` status for outbox events belonging to **that exact business run/cutoff**, with explicit timeouts and failure statuses. Since this barrier turns broker outages into job failures/timeouts, choose it deliberately.

### Never Wait on the Entire Unbounded Outbox Table

If other jobs continuously insert into the outbox, “zero `PENDING` rows in outbox table” may never be satisfied. Use a **`runId`/snapshot cutoff** to wait only on events scoped to the current job, or an explicit watermark.

## 18. Managing Per-Aggregate Event Ordering

For the same order, events might exist as:

~~~text
order=9000123, version=17, status=PAID
order=9000123, version=18, status=SHIPPED
order=9000123, version=19, status=DELIVERED
~~~

If publishers run in parallel, version 19 could be sent before version 18. Kafka partitioning by order ID keeps records **ordered as the producer appends to a partition**, yet **does not fix out-of-order sends from the publisher**.

### Design Options

1. **Per-aggregate serialization:** let only one publisher handle events for a given aggregate in version/sequence order before publishing the next.
2. **Keyed stream partitioning:** route all events for an aggregate ID to the same partition/consumer lane combined with an ordered publisher.
3. **Consumer version guards:** consumers ignore stale versions, or buffer/request replays for missing gaps if every intermediate event is required.
4. **Commutative/idempotent operations:** certain aggregations tolerate out-of-order arrival under proven mathematical properties.
5. **Snapshot events:** last-version-wins when only the latest state matters and intermediate versions can be skipped.

**The generic `SKIP LOCKED` claim query in section 13 does not guarantee this ordering.** When per-aggregate order is needed, shard claims/queues by aggregate and verify prior events were handled per required semantics. A global `ORDER BY created_at` is also insufficient when multiple publishers send concurrently.

## 19. Do Producer Idempotence and Kafka Transactions Replace Outbox?

Kafka features like idempotent producers and transactions protect specific scopes **within Kafka**, such as duplicates from producer retries or atomic read-process-write across topics/offsets when configured properly.

However, when **PostgreSQL is the business source of truth**, a Kafka transaction **does not automatically pull the JDBC commit into the same transaction**. If the database commits first and the Kafka transaction aborts, the dual-write gap remains. If Kafka commits first and the database rolls back, downstream sees an event with no business state.

An outbox is still required whenever the two resources lack true atomic coordination. Never call Kafka `enable.idempotence=true` an across-DB exactly-once solution.

### Kafka Keys and Versions

Use `aggregate_id` as the message key when affinity is needed; keep `event_id` and `aggregate_version` in payload/headers for consumer deduplication and stale-event checks. Ensure key serializers stay consistent across versions.

## 20. RabbitMQ Confirms and Routing

With RabbitMQ, publication spans multiple distinct stages:

- Connection/channel active.
- Client sends publish frame.
- Broker sends publisher confirm.
- Message routes to at least one queue per routing key/bindings.
- Consumer receives/ACKs message.

**Publisher confirms do not replace consumer ACKs**, and an unroutable publication can vanish per topology if the app ignores returns/mandatory routing. Inspect both confirms and returned/unroutable messages per your Spring AMQP/Integration configuration.

### During Broker Outages

- Outbox rows remain `PENDING`/`CLAIMED` with expiring leases.
- Publishers back off and lower concurrency.
- Business batches can keep committing intents if the business DB has capacity and storage budget.
- If the backlog crosses thresholds, apply backpressure/circuit breakers to **outbox writers**, preventing unbounded DB growth.

Test broker recovery for both **publication throughput** and **oldest outbox event age**, not just restored connections.

## 21. Consumer Inbox: Preventing Double Application of Events

Because publishers can send duplicates, **consumers must tolerate at-least-once delivery**. A common pattern is **Transactional Inbox**: commit consumer business state and the processed event ID in the same transaction.

PostgreSQL example in the consumer database:

~~~sql
CREATE TABLE consumed_event (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    payload_hash CHAR(64) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Transaction flow in the consumer:

~~~text
BEGIN consumer DB transaction

1. INSERT inbox(consumerName, eventId, payloadHash)
   ON CONFLICT DO NOTHING
2. If a new row was inserted:
      execute business DB update
   If eventId already existed:
      check payloadHash/version to detect conflicts
      if legitimate duplicate, skip applying business effect
3. COMMIT consumer DB transaction

After commit: ACK message / commit Kafka offset per policy
~~~

### Why Must Inbox and Business Update Share a Transaction?

If the inbox commits first while the business update fails, redelivering the event treats it as a duplicate and drops an effect that never happened. If the business update commits while the inbox does not, redelivery runs the business update again.

Therefore **sharing the same database/transaction manager** is required for an inbox to protect DB side effects. Across two different databases, you again need an outbox/saga or equivalent transactional coordination.

### Per-Event PostgreSQL Example

~~~sql
BEGIN;

WITH accepted AS (
    INSERT INTO consumed_event (
        consumer_name, event_id, payload_hash
    )
    VALUES (
        'billing-projection',
        :eventId,
        :payloadHash
    )
    ON CONFLICT (consumer_name, event_id) DO NOTHING
    RETURNING event_id
)
UPDATE billing_order_projection
SET normalized_status = :normalizedStatus,
    source_version = :sourceVersion
WHERE order_id = :orderId
  AND EXISTS (SELECT 1 FROM accepted);

COMMIT;
~~~

This illustrates logic only. The `billing_order_projection` table and initial row creation must be tailored to real business rules. Most importantly: **never rely solely on affected row count** to distinguish a legitimate duplicate from an event ID reused with a different payload; query and compare hashes or business versions on conflict.

### ACK After Business Commit Still Has a Duplicate Window

A consumer can commit its DB and die before sending the ACK/committing the offset. The broker redelivers; the inbox sees the old event ID and skips the side effect. The consumer then ACKs per policy. This targets **effectively-once business effects within the protected transaction scope**, without claiming transport-level exactly-once in every situation.

## 22. End-to-End Failure Matrix and Expected States

| Failure point | Business DB | Outbox | Broker | Recovery action |
| --- | --- | --- | --- | --- |
| Before chunk commit | Not committed | Not committed | Not sent | Batch rollback/retry per policy |
| After business+outbox commit, before claim | Committed | `PENDING` | Not sent | Publisher picks up later |
| After claim commit, before send | Committed | `CLAIMED` | Not sent | Lease expires/reclaimed |
| Broker received, publisher missed ACK | Committed | `CLAIMED`/`PENDING` | Possibly present | Safe retry thanks to consumer dedupe |
| Broker ACKed, before mark `SENT` | Committed | `CLAIMED` | Received | Resend may duplicate |
| Mark `SENT` DB commit | Committed | `SENT` | Confirmed received | Consumers continue processing |
| Consumer received then DB rolled back | Source committed | `SENT` | Event delivered | Broker redelivery/consumer retry |
| Consumer DB committed, before ACK | Both sides committed | `SENT` | May redeliver | Inbox prevents duplicate side effect |
| Poison/invalid-schema event | Committed | `DEAD` or quarantine | No business completion | Investigate, fix contract, replay |
| Outbox deleted before publish | Committed | Missing row | No event | **Invariant violated**; requires special audit/recovery |

**Reading the matrix:** Outbox protects **event intent alongside business commits**. It does not eliminate every duplicate window, does not protect non-idempotent consumers, and does not replace database retention/backups.

## 23. Out-of-Database Side Effects at the Consumer

A consumer might send emails, call a payment API, or update a third-party system. The consumer's inbox + business DB transaction **does not automatically cover** that external side effect.

Example:

~~~text
Consumer writes inbox DB
Consumer calls payment API → succeeds
Consumer dies before DB commit
Broker redelivers
Consumer calls payment API again → may double-charge
~~~

When business guarantees are required, options include:

- External API supporting a durable **idempotency key** tied to the business operation.
- Consumer storing **a second outbox** for outbound calls, with its own publisher/retries.
- Sagas/state machines and compensation/reconciliation when atomic commits do not exist.
- Status-query reconciliation when API timeouts return `UNKNOWN`.

Never stamp “exactly once” merely because both producer and consumer have outbox/inbox tables. Each **external side-effect boundary** must be designed explicitly.

## 24. Java: Polling Publisher Skeleton with Short Transactions

Java 17, Spring Framework/Boot 3.x, Spring Kafka 3.x, and Spring JDBC example. One publisher claims **one event per cycle** to keep the code clear and prevent leases of queued batch items from expiring. In production, increase batching/concurrency with explicit limits and heartbeats.

~~~java
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.support.TransactionTemplate;

record ClaimedOutboxEvent(
        UUID eventId,
        long aggregateId,
        long aggregateVersion,
        String eventType,
        String payload,
        UUID leaseToken) {}

@Component
public final class SimpleOutboxPublisher {

    private static final Logger log =
            LoggerFactory.getLogger(SimpleOutboxPublisher.class);

    private static final String CLAIM_SQL = """
        WITH candidate AS (
            SELECT event_id
            FROM outbox_event
            WHERE (
                status = 'PENDING'
                AND next_attempt_at <= now()
            ) OR (
                status = 'CLAIMED'
                AND lease_until < now()
            )
            ORDER BY created_at, event_id
            FOR UPDATE SKIP LOCKED
            LIMIT 1
        )
        UPDATE outbox_event AS e
        SET status = 'CLAIMED',
            leased_by = :publisherId,
            lease_token = :token,
            lease_until = now() + INTERVAL '60 seconds',
            attempts = attempts + 1
        FROM candidate AS c
        WHERE e.event_id = c.event_id
        RETURNING e.event_id, e.aggregate_id,
                  e.aggregate_version, e.event_type,
                  e.payload::text AS payload, e.lease_token
        """;

    private static final String MARK_SENT_SQL = """
        UPDATE outbox_event
        SET status = 'SENT',
            published_at = now(),
            leased_by = NULL,
            lease_token = NULL,
            lease_until = NULL
        WHERE event_id = :eventId
          AND status = 'CLAIMED'
          AND lease_token = :token
        """;

    private static final String RELEASE_SQL = """
        UPDATE outbox_event
        SET status = 'PENDING',
            next_attempt_at = now() + INTERVAL '5 seconds',
            leased_by = NULL,
            lease_token = NULL,
            lease_until = NULL
        WHERE event_id = :eventId
          AND status = 'CLAIMED'
          AND lease_token = :token
        """;

    private final TransactionTemplate dbTransactions;
    private final NamedParameterJdbcTemplate jdbc;
    private final KafkaTemplate<String, String> kafka;

    public SimpleOutboxPublisher(
            TransactionTemplate dbTransactions,
            NamedParameterJdbcTemplate jdbc,
            KafkaTemplate<String, String> kafka) {
        this.dbTransactions = dbTransactions;
        this.jdbc = jdbc;
        this.kafka = kafka;
    }

    @Scheduled(fixedDelay = 1000L)
    public void pollOnce() {
        UUID token = UUID.randomUUID();

        List<ClaimedOutboxEvent> events =
                dbTransactions.execute(status ->
                    jdbc.query(
                        CLAIM_SQL,
                        new MapSqlParameterSource()
                            .addValue("publisherId", "publisher-a")
                            .addValue("token", token),
                        (rs, rowNum) -> readEvent(rs)));

        if (events == null || events.isEmpty()) {
            return;
        }

        ClaimedOutboxEvent event = events.get(0);

        try {
            kafka.send(
                    "order.events",
                    Long.toString(event.aggregateId()),
                    event.payload())
                 .get(10, TimeUnit.SECONDS);

            Integer changed = dbTransactions.execute(status ->
                jdbc.update(
                    MARK_SENT_SQL,
                    eventParameters(event)));

            // If changed != 1: lease changed or DB error;
            // do not assume the event never reached the broker.
            if (changed == null || changed != 1) {
                throw new IllegalStateException(
                        "Outbox lease was lost");
            }

        } catch (InterruptedException ex) {
            try {
                releaseForRetry(event);
            } finally {
                Thread.currentThread().interrupt();
            }
            log.warn("Outbox send interrupted eventId={}",
                    event.eventId(), ex);
        } catch (Exception ex) {
            log.warn("Outbox send or mark-SENT failed eventId={}",
                    event.eventId(), ex);
            releaseForRetry(event);
        }
    }

    private void releaseForRetry(ClaimedOutboxEvent event) {
        dbTransactions.execute(status ->
            jdbc.update(
                RELEASE_SQL,
                eventParameters(event)));
    }

    private MapSqlParameterSource eventParameters(
            ClaimedOutboxEvent e) {
        return new MapSqlParameterSource()
                .addValue("eventId", e.eventId())
                .addValue("token", e.leaseToken());
    }

    private static ClaimedOutboxEvent readEvent(
            ResultSet rs) throws SQLException {
        return new ClaimedOutboxEvent(
                rs.getObject("event_id", UUID.class),
                rs.getLong("aggregate_id"),
                rs.getLong("aggregate_version"),
                rs.getString("event_type"),
                rs.getString("payload"),
                rs.getObject("lease_token", UUID.class));
    }
}
~~~

### Key Correctness Points on Transaction Boundaries

- `dbTransactions.execute` for the claim finishes **before** calling `kafka.send`.
- `kafka.send(...).get(...)` awaits the ACK/future outcome per Kafka producer settings; the snippet alone does not guarantee the broker cluster is configured for full durability.
- Marking `SENT` is a separate DB transaction; crashing before it can produce duplicates.
- `WHERE lease_token = :token` prevents an old publisher from overwriting the state of a publisher that reclaimed the row.
- `@Scheduled` requires `@EnableScheduling` or equivalent scheduling config to run.
- `TransactionTemplate` must use **the transaction manager of the outbox `DataSource`**.

### This Is Not Yet a Complete Production Publisher

- `publisher-a` must be replaced with a real per-instance configured identity, not the same hardcoded string across instances.
- The fixed 5-second retry delay must be replaced with exponential backoff + jitter, max attempts, and `DEAD` handling.
- Polling one event per second cannot handle large workloads; size batching, parallelism, pools, and deadlines carefully.
- A 60-second lease and 10-second send timeout are illustrative; measure p99 broker confirms and DB transaction latencies.
- `event_type`/`event_id`/`aggregate_version` should go in **headers or an envelope** per schema protocol; this code sends only the JSON payload. Source event identity must stay consistent with the payload.
- If a publisher thread catches `InterruptedException`, production may need to stop scheduling/shut down cleanly per lifecycle rather than just releasing the row.
- When marking `SENT` fails due to a DB outage, the catch block may also fail to release; lease expiry/reclaim must recover it.
- This skeleton does not enforce **per-aggregate ordering**. Use it only when business contracts allow it or ordered claim routing is added.

**Why present this skeleton:** to make *the three boundaries*—DB claim → network publish → DB mark—crystal clear without merging them into one lock-holding transaction waiting on the broker.

## 25. CDC (Change Data Capture) and Debezium Outbox Event Router

Instead of polling `PENDING` rows, another architecture uses **CDC**:

~~~mermaid
flowchart LR
    B["Batch chunk transaction"] --> D[("Business + Outbox DB")]
    D --> WAL[["DB WAL / change log"]]
    WAL --> CDC["CDC connector"]
    CDC --> K[["Kafka topics"]]
    K --> C["Consumers"]
~~~

With PostgreSQL, CDC uses logical replication/log decoding per configuration. Debezium offers an **Outbox Event Router** to route outbox rows into properly formatted records. Read the docs for your exact version when configuring schemas and transforms; column names in our example table **do not automatically match** the default schema expected by the Event Router.

### Advantages

- Eliminates publisher workers continuously scanning `PENDING` outbox rows.
- Observes committed inserts directly from the database commit log.
- Useful at high event rates when write workloads are properly tuned.
- Leverages the Kafka Connect ecosystem for monitoring and restarts.

### Risks

- Lagging logical replication slots retain WAL segments, risking disk exhaustion during connector outages.
- Snapshots/initialization and recovery must guarantee no events are skipped.
- Schema evolution can break connectors or consumers.
- Outbox status updates must not be emitted accidentally as business events; filter and route accurately.
- CDC connectors/restarts can still redeliver; downstream deduplication remains necessary.
- Kafka transactions/connectors do not automatically make consumer DBs exactly-once.
- Commit log order does not mean all consumers finish in the same order across topics/partitions.

### Polling vs. CDC: Choose by Context

If workload is moderate, the team does not yet operate CDC, and you want explicit DB-driven retry/quarantine policies, polling is easier to control. If throughput is high, polling scans must be minimized, and Kafka Connect/Debezium infrastructure is already operated, CDC may fit better. **Never run both publish paths simultaneously on the same outbox rows** unless deliberately designed with proven deduplication/routing contracts.

## 26. Scaling Publishers: Workers, Partition Keys, and Database Budgets

Adding publisher JVMs increases throughput until hitting limits in:

- DB claim/update QPS and index scans.
- Broker publish rate, partition counts, ACK latency, and quotas.
- Network bandwidth, CPU serialization, and TLS.
- JVM heap and in-flight event counts.
- The outbox DB connection pool.
- Consumer throughput and downstream backlogs.
- Per-aggregate ordering rules.

A rough model:

\[
R_{\mathrm{publication}}
\leq \min(R_{\mathrm{DB\ claim}},
          R_{\mathrm{broker}},
          R_{\mathrm{network}},
          R_{\mathrm{consumer\ sustainable}})
\]

Here `R_consumer sustainable` does not block broker ingestion in the short term, yet bounds the pipeline so **it does not accumulate unbounded backlog**.

### Adding Publishers Does Not Fix Ordering

If 20 publishers claim outbox rows without considering aggregate ID, they can send version 20 before version 19. To scale while preserving order:

- Shard publisher lanes by `hash(aggregate_id)` or a stable shard ID.
- Within each lane, emit versions of an aggregate sequentially.
- Or add a database query guard ensuring the prior version is already `SENT` before sending the next, with gap replay policies.
- In Kafka, route identical aggregate keys to the same partition and avoid concurrent sends that reorder by business sequence.
- In RabbitMQ, examine queue ordering/concurrent consumer/priority semantics; broker FIFO does not automatically guarantee consumer effect order.

**A hot aggregate can cap throughput of its lane**, preventing linear scaling merely by adding workers.

## 27. Outbox in Multi-Threaded Steps

In a multi-threaded step, multiple chunk threads can invoke the writer within one `StepExecution` and share the `DataSource` pool.

Questions to answer:

1. Is the reader thread-safe with accurate checkpoints?
2. Do processors/writers hold mutable shared state?
3. Can two chunks update the same order ID/source version simultaneously?
4. Is the event ID stable across chunk retries/rollbacks?
5. Do SQL upserts/version predicates handle concurrent conflicts safely?
6. Is the DB pool sized for both chunk transactions and `JobRepository`?
7. Are publishers decoupled from chunk threads so they never hold DB locks while publishing?

### `@StepScope` Does Not Guarantee One Writer Instance per Chunk

This scope binds to `StepExecution`. When multiple threads execute one `StepExecution`, a step-scoped writer can be accessed concurrently. The example writer in section 8 holds no per-chunk state in singleton fields, yet drivers, `ItemReader`, and other dependencies still must be audited.

### Chunk Commit Ordering

Chunks can commit out of input order. If outbox aggregate versions must appear consecutively, use version guards in the writer and ordered delivery/reconstruction policies in publisher/consumer. Never derive event sequences from chunk `readCount`.

## 28. Outbox in Local/Remote Partitioning

With partitioning, the manager creates input ranges, and worker `StepExecution`s write business data and outbox rows using worker transactions.

~~~mermaid
flowchart TB
    M["Manager Partitioner"] --> A["Worker partition A"]
    M --> B["Worker partition B"]
    A --> DB[("Business DB + Outbox")]
    B --> DB
    DB --> P["Independent Publisher"]
    P --> K[["Broker"]]
~~~

### Proper Boundaries

- Each worker step uses the same DB resource for business + outbox within **its chunk transaction**.
- Workers never publish directly to the broker inside the transaction.
- The manager never fabricates events on behalf of workers when events reflect worker business commits.
- Partition names and `ExecutionContext`s stay stable across restarts.
- If two partitions overlap or hit hot keys, unique constraints/version guards catch some duplicates without replacing proper partitioning design.

### Remote Partitioning

The manager may lose replies after a worker commits one or more chunks. When the `StepExecution` recovers/replays, idempotent business writes and stable outbox identities prevent domain-level duplicate events. **Never assign the same `StepExecution` to another worker while the old worker may still be running**; ownership/fencing and `JobRepository` must still be managed.

### Cluster-Wide Resource Budgets

If eight worker JVMs each have HikariCP max 12, worker ceiling alone is 96 connections; publisher instances and the manager also consume separate pools. Auto-scaling workers without accounting for publisher/`JobRepository` pools can exhaust DB connections, spike lock waits, and slow publication.

## 29. Remote Chunking: Manager Reads, Worker Writes Intent

In remote chunking, the manager typically reads and sends chunk messages while workers process/write and reply. When the worker's writer owns business commits, **the outbox row must be created in that same worker DB transaction**, rather than relying on the manager having sent the request.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Chunk request queue
    participant W as Worker
    participant D as Business DB/Outbox
    participant P as Publisher
    participant K as Downstream broker

    M->>Q: Chunk request
    Q->>W: Deliver chunk
    W->>D: BEGIN → business UPDATE + outbox INSERT
    D-->>W: COMMIT
    W-->>M: Chunk reply
    P->>D: Claim committed outbox
    P->>K: Publish event
~~~

**Double-duplicate hazard:** duplicates can occur both on the request queue **and** on publisher→broker. Idempotency must guard each logical event/operation. Never use transient chunk correlation IDs as domain keys if a business event can land in a different chunk on restart.

### Worker Commits Yet Manager Times Out

The manager may not know the worker committed; retries/redeliveries send the chunk to a worker again. SQL version guards and unique outbox event IDs turn replays into safe no-ops, yet business state and consumer effects must still be verified against the contract.

### Cross-Chunk Ordering

If the same aggregate is processed in two separate chunks under high worker concurrency, the later chunk can commit before the earlier one. Use key affinity, sequence guards, or suitable snapshot/commutativity guarantees rather than relying on broker FIFO alone.

## 30. Backpressure During Prolonged Broker Outages

An outbox decouples **business commits from immediate broker availability**, yet the system cannot buffer events infinitely if the broker stays down for days.

If ingestion generates 10,000 events/s with 1 KiB average payload:

\[
10,000\times1\ \mathrm{KiB}
=10,000\ \mathrm{KiB/s}
\approx 9.77\ \mathrm{MiB/s}
\]

before accounting for indexes, WAL, row overhead, replication, or table bloat. In one hour, raw payloads alone reach roughly **34 GiB** under these assumptions. Real DB storage footprint is considerably larger.

### Policies to Decide Upfront

- Maximum allowed rows/disk footprint in the outbox table?
- Maximum “oldest `PENDING` event age” before breaching publication SLAs?
- During a broker outage, should Batch jobs continue writing business state/outbox?
- Once backlog crosses thresholds, should job admission pause or readers throttle?
- When publishers recover, will maximum drain speed impact active DB writers?
- Should certain event types get priority, and how does that affect ordering?
- When to alert, lower concurrency, or enter degraded mode?

**Set backpressure around both business SLAs and storage budgets.** Never just provision a huge queue and later discover the outbox filled the database disk, halting all business transactions.

## 31. Metrics and Logging for Outbox

Dashboards should separate **business write throughput** from **publication throughput**.

| Metric | Meaning |
| --- | --- |
| `outbox_inserted_total` | Newly committed event intents |
| `outbox_pending_count` | Rows awaiting publication |
| `outbox_oldest_pending_age_seconds` | Age of oldest unpublished event |
| `outbox_claimed_count` | Events currently held by publishers |
| `outbox_expired_lease_total` | Claims recovered due to lease expiration |
| `outbox_publish_attempts_total` | Total publish attempts including retries |
| `outbox_published_total` | Events successfully marked `SENT` |
| `outbox_dead_total` | Poison/intervention-needed events |
| `outbox_publication_lag_seconds` | Gap from intent commit to broker confirm/mark `SENT` |
| `outbox_claim_latency_seconds` | Claim query/transaction duration |
| `broker_publish_ack_latency` | Broker acknowledgement latency |
| `publisher_fenced_updates_total` | `SENT` updates rejected due to stale tokens |
| `business_unique_commits_total` | Useful completed business work |
| `consumer_inbox_duplicates_total` | Redeliveries caught by deduplication |
| `consumer_processing_failures_total` | Events failing downstream application |

Metric names are illustrative; not all are emitted automatically by Spring Batch/Actuator.

### Structured Logging

~~~text
event=outbox_publish_attempt
eventId=99fc...a21
aggregateType=order
aggregateId=9000123
aggregateVersion=17
publisherInstance=outbox-publisher-2
attempt=3
leaseToken=lease-opaque
broker=Kafka
topic=order.events
outcome=ACK_UNKNOWN
elapsedMs=1250
~~~

In production, avoid logging full payloads/PII and use opaque IDs per policy. Keep `eventId`/`aggregateId`/`leaseToken` out of **high-cardinality** metric labels; use structured logs/traces for per-event lookups.

### Two Numbers to Watch Together

If `outbox_pending_count` drops while `outbox_oldest_pending_age` keeps climbing, publishers may be skipping stuck/poison events or misprioritizing. Never conclude “backlog is recovering” from total count alone.

## 32. Cleanup, Retention, and Outbox Table Growth

If every `SENT` event stays forever, the database grows indefinitely. If purged too early, you lose audit/replay capability during consumer incidents.

A retention policy must specify:

- Minimum retention of `SENT` events after broker confirmation?
- Separate business/audit/legal retention rules?
- Do consumers replay from the broker or from the outbox?
- Maximum expected publication lag and lease expiration?
- When message broker retention is short, does purging `SENT` outbox rows lose recovery capability?
- Daily/monthly partition archiving or object storage offloading?
- How long consumer inboxes retain IDs relative to retry/redelivery/replay windows?

### Never Delete Unfinished States

Never run cleanup like:

~~~sql
DELETE FROM outbox_event
WHERE created_at < now() - INTERVAL '7 days';
~~~

because it can delete unpublished **`PENDING`, `CLAIMED`, or `DEAD` events**. A safer minimum predicate:

~~~sql
DELETE FROM outbox_event
WHERE status = 'SENT'
  AND published_at < now() - INTERVAL '30 days';
~~~

This illustrates only the predicate; production must use **controlled batch deletes, partition drops, or archival** so giant transactions never bloat WAL or hold locks. Verify SLA/audit rules before choosing 30 days.

### Outbox and Inbox Retention Is an End-to-End Problem

If a producer can replay an event after 90 days while the consumer inbox keeps dedupe IDs for only 7 days, a replayed old event can trigger side effects a second time. Either restrict replay windows, keep business idempotency records longer, or enforce independent version/business guards.

## 33. Schema Evolution, Security, and Publishing Permissions

Outbox payloads can hold order, customer, or payment details. Storing them in both the DB and broker increases the data footprint.

### Schema Contracts

- Version `event_type`: `order.normalized.v1`.
- Define producer/consumer compatibility (additive fields, defaults, deprecations).
- Test legacy outbox rows still in flight when deploying new consumer versions.
- Never silently change field semantics while keeping the same JSON key.
- Quarantine unparseable events and provide recovery after schema fixes.
- With CDC, keep event router/connector schemas synchronized with physical tables.

### Security

- Never place passwords, tokens, or unnecessary sensitive data into outbox payloads.
- Where PII is required, apply encryption/field minimization, retention, and access controls per policy.
- Publishers generally need only `SELECT`/`UPDATE` on the outbox table, not write access to all business tables.
- Consumers should validate message/schema/source authenticity under an appropriate threat model.
- Avoid logging raw payloads, JDBC URLs with secrets, or broker credentials.
- Replay tooling requires auditing, RBAC, and rate limits to prevent duplicated payments/notifications.

**An event ID is not a capability token.** Knowing an event ID must never grant authorization to publish, replay, or read data.

## 34. Integration Tests: Atomic Business + Outbox Commit

The first test needs no broker. Its goal is proving transaction boundaries.

**Scenario A — Successful commit:**

1. Seed a new order input with `sourceVersion=17` and `eventId=E17`.
2. Run the Spring Batch chunk with the right business transaction manager.
3. Assert `order_projection` contains version 17.
4. Assert exactly one `outbox_event` exists with `eventId` E17 and matching payload/version.
5. Assert `JobRepository` `StepExecution` status and write counts match contract.

**Scenario B — Outbox insert fails:**

1. Set up a deliberate unique conflict or fault injection before the insert.
2. Run the chunk/writer.
3. Assert transaction rollback: **new business state was not committed** and no bad event exists.
4. If the Step retries, assert retries match the expected exception/budget—never pass merely because exceptions were swallowed.

**Scenario C — Duplicate input/restart:**

1. Re-run the same `sourceVersion`/`eventId`.
2. Assert zero extra business updates or new events are created.
3. Retry the same event ID with a conflicting payload/version; assert the conflict is detected per business policy.
4. Test restarting the same `JobInstance`/identifying parameters and checkpoints.

### Tricky Note: `JobRepository` May Live in Another DB

If `JobRepository` and business outbox reside on two `DataSource`s, test crashes **between business commit and metadata update**; worker replay must remain safe. Never test only the happy path of one transaction on one connection and assume the whole job restarts safely.

## 35. Fault Injection: Broker, Publisher, and Consumer

Using Testcontainers PostgreSQL and production-equivalent Kafka/RabbitMQ, stand up at least one worker job, one publisher, and one inbox-backed consumer.

| Fault injection point | Expected behavior |
| --- | --- |
| Worker crashes before chunk commit | Zero new business changes or outbox events |
| Worker crashes after business+outbox commit | `PENDING` events remain ready to publish |
| Publisher dies after claim before send | Lease expires and is reclaimed |
| Publisher dies after broker ACK before mark `SENT` | Possible duplicate; consumer deduplicates |
| Publisher lease expires while send is in flight | Fencing blocks `SENT` update with stale token |
| Broker down for 10 minutes | Backlog retained; outbox rows not deleted |
| Broker ACK times out despite message appended | Retry may duplicate without doubling effects |
| Consumer DB rolls back before ACK | Event safely reprocessed |
| Consumer DB commits before ACK/offset commit | Inbox blocks duplicate application |
| Poison event at publisher | Marked `DEAD`/quarantined, alerted, controlled replay |
| Two concurrent publishers | Never hold valid claims simultaneously; redeliveries still handled |
| Event versions 17, 18, 19 arrive out of order | Ordering/version guard enforces contract |
| Cleanup runs alongside publishers | Never deletes `PENDING`/`CLAIMED`/`DEAD` against policy |
| Consumer schema upgrade | Legacy events still parse or quarantine cleanly |

**Test assertions must cover DB state and business reconciliation**, not just counts of messages sent/received. Use condition-based deadlines/polling instead of fixed `Thread.sleep` to avoid flaky CI.

### An Easy-to-Miss Mistake

If the publisher receives a successful ACK and the test ends immediately, you have not tested the **mark `SENT` DB commit** or consumer inbox/side effects. Fault injection must verify the full sequence across every transaction boundary.

## 36. Case Study: 30 Million Orders in 50 Minutes

A system normalizes **30,000,000 orders** into PostgreSQL and must emit `order.normalized.v1` to downstream analytics. Business commit SLA is **50 minutes**, with target p99 publication lag within a business-acceptable window (say, 90 seconds in this problem).

Ideal minimum business throughput:

\[
R_{\mathrm{required}}=
\frac{30,000,000}{50\times60}
=10,000\ \mathrm{orders/s}
\]

This is the lower bound before accounting for startup, retries, tail partitions, and checkpoint overhead.

### Initial Design

The manager splits into 48 partitions across eight worker JVMs writing to PostgreSQL. Previously the writer did:

~~~text
UPDATE business projection → COMMIT
then publish Kafka message
~~~

When a brief Kafka outage occurred mid-job, some business rows committed with **no event**. Restarting workers could not easily identify which rows were missed, and replaying everything without idempotency risked duplicates.

### Moving to Outbox

1. Each worker chunk writes business projections and event intents in one DB transaction.
2. Event IDs/versions remain stable across restarts.
3. Publishers claim/send on dedicated pools, marking `SENT` only after broker ACK.
4. Consumers use inbox deduplication and aggregate version guards.
5. During Kafka outages, publishers back off and outbox backlog metrics trigger alerts.
6. Manager/worker admission enforces policies if outbox storage approaches budget.
7. Cleanup purges only `SENT` rows per retention/audit contracts.

### Hypothetical Benchmark

| Option | Business commit throughput | Publish throughput | Safety |
| --- | ---: | ---: | --- |
| Direct dual write, no retries | 12,000 orders/s | 12,000 attempts/s | Event-loss window exists |
| Dual write, heavy retries | 10,800 orders/s | 12,500 attempts/s | Duplicates/losses still possible |
| Outbox, single slow polling publisher | 10,200 orders/s | 4,000 events/s | Durable intent, growing backlog |
| Outbox, multiple bounded publishers | 10,100 orders/s | 12,000 events/s | Can drain backlog |
| Benchmarked Outbox + CDC | 10,300 orders/s | 12,500 events/s | Durable intent; dedupe still needed |

**All figures are hypothetical**, not actual benchmarks of Spring Batch/PostgreSQL/Kafka or Debezium. Publication throughput exceeds business throughput only while draining an existing backlog or other sources—brokers do not invent extra events.

### Measuring Outcomes Properly

- Business `JobExecution` finishes within SLA.
- Every logical business update has its matching committed intent.
- Zero event intents are lost if workers die before or after chunk commits.
- Publisher p99 lag and oldest pending age meet the secondary SLA.
- Consumers receive duplicates without applying business state twice.
- Backlog drains smoothly after Kafka recovers without exhausting DB connections/disk.
- Schema evolution never strands poison events indefinitely.

**Lesson learned:** Outbox transforms “we don't know which events were lost” into **a durable queue that can be measured, retried, and reconciled**. That is primarily a correctness transformation, not merely a speed optimization.

## 37. Outbox Backlog Runbook

When `outbox_oldest_pending_age` crosses thresholds, do not reflexively add publisher replicas.

**Step 1 — Assess state.** Count `PENDING`/`CLAIMED`/`DEAD`, oldest event age, expired leases, and insert vs. publish rates.

**Step 2 — Check the broker.** Inspect Kafka topics/partitions/ISR/`acks`, RabbitMQ confirms/routing, network/TLS, quotas, and broker-side throttling.

**Step 3 — Check publishers.** Inspect claims/s, p95/p99 publish latency, retry reasons, dead rows, stale leases, and fencing update failures.

**Step 4 — Check the DB.** Inspect claim index query plans, CPU/IOPS/WAL, connection pool waits, locks, table bloat, and CDC slot lag if using CDC.

**Step 5 — Check ordering.** Is a hot aggregate blocking a lane? Are there version gaps or consumers waiting on prior events?

**Step 6 — Choose action.** Fix broker/config/schemas, curb retry storms, raise bounded publisher concurrency if downstream has headroom, or throttle Batch writers as outbox storage nears capacity.

**Step 7 — Recover poison events.** Log audits, fix payloads/schemas, replay with exact event IDs or emit compensating events per policy; never delete failed rows and declare victory.

**Step 8 — Reconcile.** Compare committed business changes against outbox intents, `SENT` outbox rows against broker/consumer evidence, and downstream business effects.

### When Should You NOT Scale Out Publishers?

- DB claims/updates are already saturated.
- Kafka partition counts/quotas are the bottleneck.
- An aggregate requires strict sequential ordering.
- Downstream consumers are falling behind and broker backlogs are swelling.
- Poison messages keep publishers spinning on futile retries.

## 38. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| “Outbox delivers to the broker strictly once.” | Can resend after ACK-before-`SENT`; usually at-least-once. |
| “`@Transactional` covers JDBC and Kafka together automatically.” | No atomic dual-resource commit without dedicated coordination. |
| “Outbox `INSERT` can use `REQUIRES_NEW` for durability.” | Can emit events even when the business transaction rolls back. |
| “Job `COMPLETED` means consumers received all messages.” | Publication typically runs asynchronously after commit. |
| “Status `SENT` means the consumer finished processing.” | Usually indicates only broker ACK/confirm received. |
| “Publisher confirm = RabbitMQ message reached the right queue.” | Must verify routing/returns and topology. |
| “Kafka idempotent producer eliminates DB dual writes.” | Protects only Kafka-scoped guarantees; not atomic with JDBC. |
| “Leases prevent all duplicate publishes.” | Stale publishers can still send after lease expiry. |
| “`SKIP LOCKED` preserves strict event ordering.” | Supports concurrent claiming, not ordering. |
| “Funneling all events into one Kafka partition solves everything.” | Creates a throughput bottleneck; order by business key instead. |
| “Generating a random event ID per retry is fine.” | Breaks logical event deduplication. |
| “Consumers should ACK before DB commit for speed.” | Crashes can lose business effects. |
| “Inserting into inbox in a separate transaction suffices.” | Can mark processed before business updates commit. |
| “Outbox tables need no cleanup.” | Storage/indexes/WAL will grow without bound. |
| “Deleting all rows older than 7 days is safe.” | Can wipe unpublished `PENDING`/`DEAD` rows. |
| “CDC eliminates all duplicates.” | Connectors/restarts/consumers still have at-least-once failure windows. |
| “Adding workers clears the backlog.” | DB/broker/consumer or ordering lanes may be the real bottleneck. |
| “Outbox guarantees consumer correctness even with external APIs.” | External side effects still require idempotency/sagas. |

## 39. Production Design Checklist

- [ ] Identified which business events truly require durable emission.
- [ ] Business updates and outbox inserts share **the same real DB transaction**.
- [ ] Never publish directly to brokers inside chunk transactions as the sole reliability mechanism.
- [ ] Writers use the same `DataSource`/transaction manager for business + outbox.
- [ ] `JobRepository`/`DataSource` boundaries are clear, especially across separate DBs.
- [ ] Event IDs stay stable per business operation across retries/restarts.
- [ ] Duplicate source versions/payload conflicts are handled per business policy.
- [ ] Outbox schema includes payload version, uniqueness, retries, scheduling, and audit statuses.
- [ ] Publishers use short DB claim transactions and perform network sends **outside** transactions.
- [ ] Concurrent publishers use bounded `SKIP LOCKED`/leases/fencing.
- [ ] Publishers mark `SENT` only after verified broker ACK/confirm per configuration.
- [ ] `UNKNOWN` broker ACKs are handled with **duplicate-safe** retries.
- [ ] RabbitMQ routing/returns or Kafka `acks`/replication are configured properly.
- [ ] Retries enforce backoff/jitter, max attempts, and poison quarantine.
- [ ] Retention jobs never delete `DEAD`/`PENDING` rows.
- [ ] Per-aggregate ordering policies exist where business rules demand them.
- [ ] Consumers enforce inbox/deduplication/sequence guards inside matching transactions.
- [ ] External API side effects use idempotency keys or secondary sagas/outboxes.
- [ ] Remote chunking/partitioning replays never duplicate business events.
- [ ] Concurrency/pool budgets cover the entire worker/publisher cluster.
- [ ] Limits guard outbox backlog, storage/WAL, and oldest pending age.
- [ ] Business commit SLA and publication SLA are tracked separately.
- [ ] Schema evolution and CDC snapshots/recovery are tested.
- [ ] Metrics track inserted, claimed, `SENT`, `DEAD`, lease expirations, and publish latency.
- [ ] Logs include `eventId`, `aggregateVersion`, and phase without exposing sensitive payloads.
- [ ] Tested crashes before/after DB commit and before/after broker ACK.
- [ ] Tested consumer DB commit before ACK/offset commit.
- [ ] Replay/cleanup/runbooks exist with proper auditing and access controls.
- [ ] Reconcile business keys, events, and consumer effects—not just message attempt counts.

## 40. Self-Check Questions

**1. Why isn't committing the DB in Spring Batch and then calling Kafka send safe enough?**

Because the JVM can die after DB commit and before Kafka publish. There is no durable event left to retry automatically if only business tables were written.

**2. Where does Outbox atomicity live?**

Inside the single database transaction writing both business state and the outbox event intent. Publisher→broker is a separate transaction boundary.

**3. If an outbox insert fails inside the same chunk transaction, what must happen to the business update?**

It must roll back within the same transaction. If business state committed beforehand, the outbox invariant was broken.

**4. Why not generate a fresh UUID on every writer retry?**

Because the logical event gets a different ID and consumer/inbox deduplication by event ID will not recognize it as a duplicate.

**5. Why shouldn't a publisher hold row locks while waiting on Kafka ACKs?**

Because network waits stretch DB transactions/locks and cut throughput, potentially causing deadlocks or pool exhaustion.

**6. What do `SKIP LOCKED` and leases protect?**

They let publishers claim work cleanly and reclaim rows after crashes. They do not guarantee the broker receives an event only once.

**7. The broker ACK succeeded, yet the publisher dies before marking `SENT`. What happens?**

The outbox row may be resent after its lease expires; consumers must deduplicate using durable event identity.

**8. Does `SENT` status mean the consumer has already committed business state?**

No. It usually reflects that the producer received a broker ACK/confirm. Consumers may still lag or fail.

**9. Which operation must share a transaction with the inbox?**

The consumer's business DB side effect. Inserting into the inbox in a separate commit risks losing the business update on crash.

**10. If a consumer calls an external payment API outside the DB, does an inbox eliminate all duplicates?**

No. The API may execute before the inbox transaction commits; you need API idempotency keys, another outbox, sagas, or reconciliation.

**11. Does Kafka partitioning by aggregate key automatically guarantee event versions are emitted in order?**

No. It preserves append order within a partition, yet parallel publishers can still send a later version first; use ordered publishing or consumer sequence guards.

**12. Can polling Outbox and CDC run simultaneously unconditionally?**

No. Two publisher paths can emit the same event; you need explicit cutover plans, deduplication, and filtering/routing.

**13. When `JobExecution` is `COMPLETED` while Outbox still holds 100,000 `PENDING` rows, is that a bug?**

It depends on the contract. If the job is responsible only for committing business state + event intent, async publication can continue. Publication SLAs and backlogs must still be monitored.

**14. Why never clean up all events older than 7 days?**

Unpublished `PENDING`, `CLAIMED`, or `DEAD` rows may exist; deleting them destroys durable intents.

**15. 10,000 events are created per second while publishers send only 4,000. What happens?**

The outbox backlog grows by roughly 6,000 events/s (under steady assumptions). You must raise sustainable capacity, lower arrival rate, or apply backpressure before breaching storage or SLAs.

**16. In remote chunking, if a chunk is redelivered after a worker commit, how does Outbox help?**

Stable business event IDs/versions and atomic upsert/outbox prevent replays from creating bogus new intents; consumer deduplication guards against duplicate publishes.

**17. Why does `DEAD` status require auditing?**

Because business state already committed while its event failed to publish within retry budgets; deleting it silently leaves downstream permanently out of date.

**18. What are the final criteria for considering an Outbox design production-ready?**

Accurate business state, every change has a durable event intent, publication recovers across crashes/outages, consumer effects are idempotent, ordering follows contract, resources/backlogs stay within budget, and real SLAs are verified.

---

**Key takeaway:** Transactional Outbox does not merge the DB and broker into one shared transaction. It **persists business changes and event emission intents atomically in the database**, then delivers messages post-commit via retryable publishers/CDC. Because of ACKs, lease expirations, restarts, and network failures, duplicate delivery can still occur: rely on **stable event identities, consumer inboxes/idempotency, per-aggregate ordering, bounded retries, and reconciliation**. When scaling Spring Batch, keep chunk transactions short, decouple network publishing, budget pools/backlogs cluster-wide, and test **both before/after DB commits and before/after broker ACKs**. A sound design **never loses event intent on failure, recovers cleanly, and completes business effects within SLA**.

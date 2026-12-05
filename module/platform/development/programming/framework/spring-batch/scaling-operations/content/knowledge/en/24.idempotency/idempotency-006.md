# Message Deduplication in Distributed Spring Batch

> **Chapter:** Idempotency
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for high-volume workloads via multi-threaded steps, parallel steps, partitioning, and distributed processing models. This lesson analyzes **message deduplication** to safely handle broker redeliveries, worker retries/restarts, lost manager replies, and concurrent consumers.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **message delivery**, **message processing**, **business effect**, and the boundaries of `at-least-once` guarantees.
2. Choose a deduplication key that remains stable across retries, broker redeliveries, restarts, and multiple `JobExecution`s; avoid conflating broker message IDs with business event IDs.
3. Implement the **transactional inbox** pattern using unique constraints to handle concurrent duplicate deliveries without executing business logic twice.
4. Explain the **crash window** between database commits and ACKs, and select inbox, outbox, or idempotency keys appropriate for target systems.
5. Apply deduplication to Spring Batch remote chunking and remote partitioning, monitoring duplicates, latency, retries, and reconciliation.
6. Test message redelivery, mid-flight failures, parallel workers, and out-of-order delivery scenarios.

## 1. Why do duplicate messages occur?

In a distributed Batch processing system, the manager and workers typically communicate via a message broker. A message may be processed successfully by a worker while its **ACK or reply is lost** due to a network timeout, broker restart, consumer crash, or missed manager receipt.

If the broker prioritizes never losing messages, it will **redeliver** unacknowledged messages. That helps reliability, but means workers can observe **the same unit of work multiple times**.

### Concrete example

Suppose the manager requests recording transaction `PAY-1001`:

~~~text
T0  Broker delivers event PAY-1001 to Worker A
T1  Worker A updates the transaction table and COMMITs successfully
T2  Worker A loses connection before ACKing the broker
T3  Broker sees delivery was never ACKed -> redelivers event to Worker B
T4  Worker B sees the same event PAY-1001
T5  Without dedup -> may write/charge a second time
~~~

**Key point:** "The worker ran its code successfully" and "the broker recorded the ACK" are **two separate events**. There is no default atomic transaction spanning both the worker's database and the broker.

~~~mermaid
sequenceDiagram
    participant B as Message broker
    participant A as Worker A
    participant D as Business database
    participant W as Worker B
    B->>A: Deliver event E-1001
    A->>D: Apply E-1001
    D-->>A: COMMIT
    A--xB: Lost ACK
    B->>W: Redeliver event E-1001
    W->>D: Check idempotency key E-1001
    D-->>W: Already processed -> do not re-apply
    W->>B: ACK after confirming state
~~~

This diagram assumes the database and processing code enforce durable deduplication. Without it, Worker B has no reliable way to tell whether A already committed.

### Sources of duplicate messages

| Source | What can happen | What dedup must tolerate |
| --- | --- | --- |
| `at-least-once` broker | Un-ACKed messages get redelivered | Same event, multiple deliveries |
| Producer timeout | Producer republishes when uncertain if previous publish succeeded | Two distinct transport messages for one business event |
| Worker crash | Database commit succeeds before ACK | Redelivery after commit |
| Client/handler retry | Same work unit invoked multiple times | Duplicate requests within a single `JobExecution` |
| Spring Batch restart | New `StepExecution`/`JobExecution` reruns incomplete work | Old messages/work units reappear in a new attempt |
| Remote partition manager lost reply | Manager cannot tell if worker finished | Requests or outcomes may require reconciliation |
| Manual operator replay | Replay from dead-letter/quarantine | Old events intentionally reprocessed |

## 2. Three layers to separate: delivery, processing, business effect

| Layer | Question | Example |
| --- | --- | --- |
| **Delivery** | How many times did the broker deliver the message? | Event E-1001 delivered twice |
| **Processing attempt** | How many times did the consumer run its handler? | Both Worker A and B called `handle` |
| **Business effect** | How many times did the target system actually mutate? | Transaction E-1001 recorded only once |

We usually cannot prevent a broker from redelivering messages in every failure case. The practical goal is that **repeated deliveries still produce the same business outcome**, or at minimum emit no unwanted extra side effects.

### At-most-once, at-least-once, and exactly-once

| Delivery mode | Advantage | Risk |
| --- | --- | --- |
| `At-most-once` | Stops trying to redeliver after certain failures | Can lose messages if ACKed/marked processed before business commit |
| `At-least-once` | Retries delivery to avoid losing work | Consumer must handle duplicates |
| "Exactly-once" within one component | Can curb duplicates within a specific broker/transaction scope | Does **not** automatically guarantee external APIs, emails, or other DBs see side effects once |

**Never claim end-to-end exactly-once simply because a broker advertises an "exactly-once" mode.** Clearly define transaction boundaries and which target systems are actually protected.

## 3. Are deduplication and idempotency the same?

**Deduplication** is a mechanism to **identify and block repeated operations** based on identity: "Has this message/event already been processed?".

**Idempotency** is a property of an operation: re-executing the same valid request produces no further changes beyond the defined outcome.

Examples:

- `SET status='PAID' WHERE order_id=123` may be idempotent in terms of **final state**, yet still emit duplicate audits/events if extra side effects are unguarded.
- `balance = balance + 100` is **not idempotent**: calling it twice credits twice.
- Inserting a ledger row with unique key `(tenant_id, operation_id)` stops the same operation from executing twice even when two workers run concurrently.
- A transactional inbox records that an event was processed, yet calling an unprotected payment API inside that transaction can still cause a **double charge** across a crash window.

Therefore, **ingress deduplication** must pair with **idempotent target side effects**. No single "message marked processed" statement automatically secures an entire chain of systems.

## 4. Designing a dedup key: stable, unique, properly scoped

Choosing the right key is the single most critical part of message deduplication.

### Common ID types

| ID | Issued by | Suitable as a long-term dedup key? |
| --- | --- | --- |
| Broker delivery tag | Broker / consumer channel | **No**: can change on redelivery; narrow scope |
| Transport message ID | Adapter or producer | **Only if** the producer guarantees keeping it identical across retries/republishes |
| Business event ID | Event-originating system | **Yes**, if unique and stable for the same event |
| Business operation ID | Domain system | **Yes**, especially for charges/ledgers or execute-once actions |
| `StepExecutionId` | Spring Batch | **Insufficient** across restarts because new attempts get new IDs |
| `JobExecutionId` | Spring Batch | **Insufficient** when restarting the same `JobInstance` |
| Partition key | `Partitioner` | Useful for identifying work units, **insufficient** to distinguish items within a partition |
| Payload hash | Computed by consumer | Auxiliary only; two valid events can have identical payloads |

Suppose a system handles multiple event types and independent consumers. An inbox key could be:

~~~text
(consumerName, sourceSystem, businessEventId)
~~~

In multi-tenant services, ensure business event IDs are either **globally unique** or include the tenant:

~~~text
(consumerName, tenantId, sourceSystem, businessEventId)
~~~

**Why include `consumerName`?** One event can feed multiple subscribers performing **different business tasks**. `billing-consumer` processing event E-1 does not mean `analytics-consumer` should skip E-1.

### Same message ID, different payload

Two deliveries sharing the same event ID with different payloads represent an **identity conflict**, never a harmless duplicate to ignore.

Example:

~~~text
Event E-1001, amount=100.00  -> already processed
Event E-1001, amount=900.00  -> arrives later
~~~

If a consumer inspects only the ID and replies "already processed", it can mask producer bugs or data tampering. An inbox can also store `payload_hash` (computed from a **versioned canonical representation**) and compare hashes/key fields on duplicates. If they differ, **quarantine/alert** rather than overwriting business state.

A hash does not replace a business ID as a dedup key: two distinct legitimate events with identical payloads still represent two valid business executions.

## 5. Design pattern: transactional inbox

A **Transactional inbox** uses a unique-constrained table to record processed messages **in the same transaction as business mutations in the same database**.

~~~mermaid
flowchart TD
    B["Broker delivers event E"] --> W["Consumer worker"]
    W --> T["Begin DB transaction"]
    T --> I{"INSERT inbox key<br/>unique constraint"}
    I -- "First time" --> D["Apply business changes"]
    D --> C["COMMIT both inbox and business data"]
    I -- "Already exists" --> K["Verify identity/payload<br/>do not re-apply"]
    K --> A["Return duplicate success"]
    C --> A2["Return first-delivery success"]
    A --> ACK["ACK broker after DB commit"]
    A2 --> ACK
~~~

An "already exists" row counts as a safe duplicate **only if that inbox entry represents a successfully committed execution**. When the inbox and business logic share **one transaction**, any execution failing before commit rolls back its inbox row, avoiding false-positive skipping. If using an early-committed `PROCESSING` table or distributed workflow, add a state machine, leases, and recovery—never blindly skip every existing row.

### 5.1. PostgreSQL example schema

~~~sql
CREATE TABLE consumed_message (
    consumer_name     VARCHAR(100) NOT NULL,
    source_system     VARCHAR(100) NOT NULL,
    business_event_id VARCHAR(160) NOT NULL,
    payload_hash      VARCHAR(128) NOT NULL,
    processed_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, source_system, business_event_id)
);

CREATE TABLE order_ledger (
    tenant_id       VARCHAR(100) NOT NULL,
    operation_id    VARCHAR(160) NOT NULL,
    order_id        VARCHAR(160) NOT NULL,
    amount          NUMERIC(18, 2) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, operation_id)
);
~~~

Two unique constraints protect **two distinct goals**:

1. `consumed_message` prevents the same **event** from being re-applied by a consumer.
2. `order_ledger` prevents the same **business operation** from executing multiple times, even if a producer accidentally emits two event IDs for one operation.

The schema omits a `status` column because here the inbox row and business write commit **in the same transaction**, meaning a committed row proves the corresponding transaction committed. Multi-stage asynchronous workflows require explicit status tracking or an outbox instead of this shortcut.

### 5.2. Spring JDBC + @Transactional consumer example

~~~java
import java.math.BigDecimal;
import java.util.Objects;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

public record OrderPosted(
        String eventId,
        String sourceSystem,
        String payloadHash,
        String tenantId,
        String operationId,
        String orderId,
        BigDecimal amount) {}

@Service
public class OrderPostedConsumer {

    private final JdbcTemplate jdbc;

    public OrderPostedConsumer(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(transactionManager = "businessTransactionManager")
    public void consume(OrderPosted event) {
        final String consumer = "order-ledger-v1";

        // PostgreSQL: unique constraint atomically decides who claims the message.
        int inserted = jdbc.update(
                """
                INSERT INTO consumed_message
                    (consumer_name, source_system, business_event_id,
                     payload_hash)
                VALUES (?, ?, ?, ?)
                ON CONFLICT
                    (consumer_name, source_system, business_event_id)
                DO NOTHING
                """,
                consumer,
                event.sourceSystem(),
                event.eventId(),
                event.payloadHash());

        if (inserted == 0) {
            String priorHash = jdbc.queryForObject(
                    """
                    SELECT payload_hash
                    FROM consumed_message
                    WHERE consumer_name = ?
                      AND source_system = ?
                      AND business_event_id = ?
                    """,
                    String.class,
                    consumer, event.sourceSystem(), event.eventId());

            if (!Objects.equals(priorHash, event.payloadHash())) {
                throw new IllegalStateException(
                        "Duplicate event ID with mismatched payload");
            }
            return; // Committed duplicate: do not write to ledger again.
        }

        // Same DB transaction: failure here rolls back the inbox insert too.
        jdbc.update(
                """
                INSERT INTO order_ledger
                    (tenant_id, operation_id, order_id, amount)
                VALUES (?, ?, ?, ?)
                """,
                event.tenantId(),
                event.operationId(),
                event.orderId(),
                event.amount());
    }
}
~~~

This snippet uses **Java 17 text blocks** and PostgreSQL `ON CONFLICT`. In a real Java project, place `public` types such as `OrderPosted` and `OrderPostedConsumer` in **separate `.java` files**. It assumes the consumer is invoked through a **Spring proxy** so `@Transactional` takes effect, and `businessTransactionManager` manages the **same DataSource** holding both tables. If a broker adapter invokes the method via self-invocation inside the same class, verify that transaction proxying actually applies.

**Intentional limitations of this example:**

- `payloadHash` is computed/validated at ingestion per the application's canonicalization rules; the example assumes valid fields.
- There are no external API calls inside the transaction. If external APIs are required, use an outbox or target-side idempotency keys.
- When an event ID collides with a different hash, the method throws; operations should configure dead-letter/quarantine routing to avoid infinite retries.
- If the ledger already holds the same `operationId` from a **different event ID**, its unique constraint fails the transaction (rolling back the inbox insert too). Classify whether that represents a duplicate business operation or a payload conflict and reconcile before ACKing.
- In this example, `JdbcTemplate` must target the same transactional database. Annotating `@Transactional` does not guarantee atomicity across two separate datasources.

### Why not SELECT first, then INSERT?

The following code has a race condition:

~~~java
if (!alreadyProcessed(eventId)) {
    applyBusinessEffect();
    markProcessed(eventId);
}
~~~

Two workers can both observe "not yet processed" before either inserts a row. Only a **unique constraint / atomic insert** survives concurrency across threads and JVMs. Long-lived `IN_PROGRESS` states require claims/locks/leases and dead-owner recovery rather than plain `SELECT`s.

### ACK must happen after transaction completion

The broker adapter must acknowledge the message **after the transactional method returns cleanly and the commit has actually completed**. If the adapter ACKs before commit, a consumer crash can lose work while the broker considers the message done.

Because listener containers vary across auto-ack, manual-ack, batch ACK, and transaction synchronization, inspect your exact library/adapter semantics. Never call `acknowledge()` inside the body of a `@Transactional` method assuming it is safe: the transaction has **not committed yet** while code is still running inside the method.

## 6. Crash windows: decision table

| Crash point | Inbox/business DB | Broker | Safe behavior on redelivery |
| --- | --- | --- | --- |
| Before transaction starts | Unchanged | Un-ACKed | Process for the first time |
| After inbox INSERT, **before commit** | Transaction rolls back on connection/worker death | Un-ACKed | Reprocess normally |
| After business SQL, **before commit** | Both inbox and business roll back if sharing transaction | Un-ACKed | Reprocess normally |
| **After COMMIT, before ACK** | Both inbox and business committed | Broker may redeliver | Inbox detects duplicate and skips side effect |
| After ACK | Inbox and business committed | Broker marks complete | No redelivery needed |

This table assumes **one atomic database transaction**, ACK strictly after commit, and broker redelivery for un-ACKed messages. External HTTP, email, or messaging calls sit **outside this table's guarantees**.

### What if you mark the inbox first and commit the business write separately?

~~~text
Commit inbox E-1001 = processed
     ↓
Worker crashes before writing ledger
     ↓
Broker redelivers E-1001
     ↓
Consumer sees inbox entry -> skips
     ↓
Ledger permanently misses E-1001
~~~

This is a **false-positive deduplication** bug. Whenever inbox and business effects cannot share one transaction, use another coordination mechanism: an outbox, durable task state, target-side idempotency keys, or reconciliation.

## 7. Transactional outbox: when you must publish downstream messages

A worker may consume `OrderPosted`, update the database, and need to publish `OrderEnriched`. Publishing after DB commit risks losing the event if the worker crashes right before publishing. Publishing before DB commit risks emitting events for data that later rolls back.

A **Transactional outbox** records the **intent to publish** as a row in the **same transaction** as business data and inbox updates:

~~~mermaid
flowchart LR
    IN["Message broker input"] --> C["Consumer transaction"]
    C --> I[("Inbox unique key")]
    C --> D[("Business data")]
    C --> O[("Outbox event")]
    O --> P["Dispatcher / CDC"]
    P --> B["Message broker output"]
    B --> W["Downstream consumer<br/>separate inbox/dedup"]
~~~

An outbox dispatcher may publish **the same event multiple times** if publishing succeeds right before marking the outbox row sent. Downstream consumers therefore still need deduplication. **The outbox ensures durability of publish intent**, not end-to-end exactly-once delivery to every destination.

### What role does the outbox key play?

`outbox_event_id` should be a stable ID for a **business event**; the dispatcher reuses that exact ID across retries. Downstream consumers use it as their input business event ID. Never generate a fresh ID whenever the publisher retries the same outbox row.

A complete workflow typically follows:

1. Consumer receives input, checks inbox, and applies business effect in one transaction.
2. Same transaction writes an outbox row with a stable event ID.
3. Dispatcher reads unpublished outbox rows, publishes them, and marks `SENT` or updates dispatch progress accordingly.
4. Downstream consumers deduplicate by the outbox's stable event ID.
5. Monitoring/reconciliation tracks stale or unacknowledged outbox rows.

## 8. Applying this to Spring Batch remote chunking

In **remote chunking**, the manager typically **reads items and builds chunk requests**, sending chunks over middleware; workers process/write and send **replies** back to the manager.

~~~text
Manager:
  read items -> build chunk request -> publish request

Worker:
  consume request -> process/write -> reply

Manager:
  consume reply -> update progress/orchestration
~~~

### Potential duplication points

| Artifact | Why does it repeat? | What dedup/correlation is needed? |
| --- | --- | --- |
| **Chunk request** | Broker redelivery, manager resends after timeout | Stable chunk/work-unit ID and attempt tracking |
| **Business items inside chunk** | Chunk replayed, rolled back, or restarted | Item/operation-level business idempotency key |
| **Chunk reply** | Worker replies again, broker redelivers, or late reply | Correlation to request and attempt; manager handles replies idempotently |

Do not assume every version of Spring Batch Integration formats `ChunkRequest` keys identically. Base deduplication on **the framework's actual correlation metadata**, your exact version, and stable business identities; add an application-controlled envelope/event ID when needed.

### Why deduplicating chunk IDs alone can fall short

Suppose chunk #7 contains 200 items. The first attempt writes 120 items to a non-transactional target and crashes; the chunk gets resent. If you only deduplicate a chunk after full completion, those 120 already-written items get sent again.

**Item/operation-level idempotency at the target is required**, especially for APIs, files, or databases outside the inbox transaction. Chunk-level dedup reduces redundant work, yet cannot substitute for business-level deduplication when chunks leave partial side effects.

### Separating request/reply from commit state

The manager may receive a **success reply** from a worker yet fail before updating `JobRepository`, or a worker may commit while its reply never arrives. Therefore:

- Never treat receiving a reply twice as "process business logic twice".
- Never update manager state from a stale reply belonging to an expired attempt.
- Reconcile `StepExecution`/chunk state, request identity, and business ledgers for ambiguous cases.
- Ensure dedup retention covers the full valid retry/restart window.

## 9. Applying this to Spring Batch remote partitioning

In **remote partitioning**, the manager dispatches a **worker step execution** along with an `ExecutionContext` describing its processing range, usually via messaging; workers run the step in separate JVMs.

Example:

~~~text
JobInstance: import-orders-2026-11-26
Manager step: importManager
Partition key: range-0003
Input range: [300001, 400001)
Worker StepExecution attempt: ID=712
~~~

### Two distinct identity levels

**Work-unit identity** identifies the logical work slice, such as:

~~~text
(jobInstanceIdentity, managerStepName, partitionKey, inputSnapshotVersion)
~~~

This identifies "partition range-0003 in this run plan" as a logical piece of work. Meanwhile, **worker `StepExecutionId`** identifies **one execution attempt** of that piece; on restart it may get a different ID.

Never use work-unit identity alone to unconditionally block **all re-executions**: if a prior attempt failed mid-way, a valid worker must be allowed to resume/restart. Conversely, never rely solely on `StepExecutionId` to guard business effects across restarts because a new attempt gets a new ID.

| Goal | Suitable key and state |
| --- | --- |
| Prevent **two workers running the same execution concurrently** | Claim/lease/lock keyed by `StepExecutionId` or worker task ID, with state checks |
| Avoid re-running a `COMPLETED` partition | `JobRepository`, `StepExecutionSplitter`, and restart policies |
| Allow restarting a `FAILED` partition | New attempt/state linked to the **same logical partition** |
| Prevent writing an order twice within a partition | Unique business operation key at target DB/service |
| Prevent stale replies from completing a new attempt | Request/reply correlation including execution/attempt identity |

### Old worker still running while manager re-dispatches

Especially in remote partitioning, a worker may appear timed out while still actively running. A second worker assigned the same partition can read/write overlapping data.

Defenses can include:

- Coordinator checks execution state and prevents **two active owners** whenever possible.
- Timed leases/claims and fencing tokens if target resources validate owner generation.
- Per-record business idempotency keys / unique constraints.
- Verifying the prior worker has actually stopped before restarting rather than relying blindly on timeouts.
- Reconciling state across `JobRepository`, broker, and business store.

**An in-memory lock on the manager is insufficient** across multiple JVMs, failovers, or workers holding stale connections. Message deduplication also cannot stop a worker that already received a request from continuing writes after losing its lease; when risks are severe, enforce fencing or target-side guards.

## 10. Single-JVM vs. multi-JVM deduplication

An in-memory RAM cache can cut redundant computation inside **a single process**, yet is never an authoritative durable deduplication source.

| Mechanism | Useful for | Insufficient when |
| --- | --- | --- |
| `ConcurrentHashMap` in worker | Short-term intra-JVM duplicate suppression | Pod restarts, other JVMs, other consumers |
| Redis `SETNX` or TTL keys | Cutting duplicates, ephemeral cross-node coordination | Keys expire, side effects target non-transactional systems |
| DB unique constraint + transaction | Durable dedup across workers/JVMs | Side effects lie outside the DB transaction |
| Broker-side deduplication | Cutting duplicate publishes/deliveries within broker limits | Producer mints new event IDs or writes external DBs/APIs |
| Target-service idempotency key | Protecting downstream mutations | Service drops keys too early or returns inconsistent responses |

### Caution with Redis and PROCESSING state

Suppose a worker calls `SETNX(eventId)` and then calls an API. If the worker crashes after setting the key but before calling the API, subsequent workers see the key exists and **skip an unprocessed event**. Conversely, if the TTL expires after the API succeeded, the event can run twice.

To use cache/leases meaningfully, you need:

1. Explicit `PROCESSING` / `COMPLETED` state definitions;
2. Atomic claims with dead-owner recovery;
3. Retention exceeding the redelivery/replay window;
4. Target-side idempotency or reconciliation whenever atomic transactions are impossible.

Redis cannot form an atomic transaction with a separate database or HTTP API.

## 11. Retention, TTL, and out-of-order messages

### How long should dedup records be kept?

Size retention to the **longest window in which an event can be redelivered**, not just one chunk's runtime:

~~~text
Dedup retention
  >= valid redelivery window
     + dead-letter/quarantine replay retention
     + job restart/recovery window
     + operational safety margin
~~~

This is a **design guideline**, not an exact universal formula for every broker. When business rules require "an operation must never execute twice", maintain a **long-lived business ledger / unique key** rather than purging inbox rows after a few hours.

Before purging dedup rows, establish archival policies, replay rules, verification windows, and tests replaying old events post-cleanup.

### Duplicates vs. out-of-order events

Two messages:

~~~text
E-1: Order status = PAID, version = 4
E-2: Order status = CANCELLED, version = 5
~~~

If `E-2` arrives before `E-1`, they are **two distinct events**, so event-ID inbox deduplication **cannot stop an older state from overwriting a newer state**.

To handle out-of-order messages:

- Include source-assigned `aggregateId` and `aggregateVersion`/sequence.
- Enforce optimistic version checks or allowed state-machine transitions.
- Explicitly define whether stale events are ignored, deferred, or sent to reconciliation.
- Never infer ordering from consumer arrival timestamps.

Database example:

~~~sql
UPDATE orders
SET status = :newStatus,
    version = :newVersion
WHERE order_id = :orderId
  AND version = :expectedPreviousVersion;
~~~

If 0 rows update, it could be a duplicate, out-of-order delivery, or version conflict; the consumer must inspect current state and classify properly. Never unconditionally ACK just because update count is 0.

## 12. When deduplication breaks business logic

### False positive: two valid transactions treated as one

If a system keys dedup solely by `(customerId, amount)`, two legitimate orders from the same customer for the same amount represent **two separate business transactions**, yet one gets dropped.

### False negative: one operation gets two transport IDs

A producer times out and retries the same payment request while generating a new `UUID` per message. Deduplicating by transport ID treats them as two distinct events. Mint a stable **business operation ID** on the producer **before the first publish attempt** and reuse it across all retries.

### Wrong dedup namespace

Tenant A and Tenant B both have `orderId=1001`. If the inbox keys only on `orderId` without tenant/source, one tenant can block legitimate events from another. This is also a data-isolation issue, not merely a metrics error.

### Swallowing logic errors

A consumer sees the same event ID with a different payload amount and treats it as a normal duplicate. That can hide severe upstream corruption; alert/quarantine instead of staying silent.

## 13. Testing message deduplication

### 13.1. Unit tests: identity and policy

Unit tests should prove:

- Same `businessEventId` and canonical payload -> recognized as valid duplicate.
- Same event ID with differing payload -> conflict, not re-applied.
- Identical payload content with **distinct semantically meaningful event IDs** -> not wrongly suppressed.
- Same event ID for two distinct consumers -> each consumer executes its own work.
- Same order ID across different tenants -> no collision.

Unit tests verify logic only; **they do not prove unique constraints survive concurrency races**.

### 13.2. Integration tests: delivering the same message twice

Against a PostgreSQL test database:

~~~java
@Test
void duplicateMessageKhongGhiLedgerHaiLan() {
    OrderPosted event = new OrderPosted(
            "evt-1001",
            "orders-service",
            "sha256:example-stable-hash",
            "tenant-A",
            "op-1001",
            "order-1001",
            new BigDecimal("125.00"));

    consumer.consume(event);
    consumer.consume(event); // Simulated broker redelivery.

    Integer ledgerRows = jdbc.queryForObject(
            "SELECT COUNT(*) FROM order_ledger "
            + "WHERE tenant_id=? AND operation_id=?",
            Integer.class,
            "tenant-A", "op-1001");

    assertEquals(1, ledgerRows);
}
~~~

This is an **illustrative integration snippet**; it requires a Spring context, proxied `@Transactional` `OrderPostedConsumer`, SQL tables, and a `JdbcTemplate` wired to the right datasource. Tests should also assert amount, tenant, and inbox row contents. Checking `COUNT(*)` alone does not prove external side effects are safe if the consumer calls external APIs.

### 13.3. Concurrency tests: two workers receiving the same event

Two `@Transactional` consumers across two threads or JVMs attempt to process **the same event** simultaneously. Only one transaction should win the initial claim; the other should wait/hit the unique constraint and recognize the duplicate after commit, or fail retriably per DB semantics.

**Never run purely sequential tests** and declare multi-worker dedup safe. You need:

1. A test database matching production engines where feasible, such as PostgreSQL Testcontainers.
2. Two real connections/transactions synchronized with a latch to start nearly simultaneously.
3. Active unique constraints on both the inbox and business ledger.
4. Only one committed business effect; never two ledger rows.
5. Verification that if one worker rolls back, the remaining worker can still succeed.

Note that PostgreSQL `INSERT ... ON CONFLICT DO NOTHING` may **block waiting on the competing transaction** before resolving the duplicate. This behavior prevents races, yet contention and lock waits must be measured under load.

### 13.4. Testing crash windows

| Intentional failure point | Expected behavior |
| --- | --- |
| Crash before receiving message | Broker redelivers; processed for the first time |
| Crash after inbox INSERT, before commit | Transaction rolls back; redelivery succeeds |
| Crash after business SQL, before commit | Inbox and business roll back together; no partial effect |
| Crash after commit, before ACK | Redelivery detected as duplicate; no second write |
| Same event ID, different payload | Routed to conflict/quarantine, never ACKed as valid duplicate |
| Same business operation, different event ID | Unique operation key blocks double effect; reconciled |
| Restart `JobInstance` | Does not bypass business dedup using new `JobExecutionId` |
| Delayed or duplicate broker reply | Manager does not update newer attempt using stale reply |
| Dedup TTL expires before replay | Test catches duplicate side effect; fix retention/ledger |
| Two versions arrive out of order | Aggregate state never regresses to an older version |

### 13.5. Testing Spring Batch remote chunking/partitioning

For remote chunking:

- Simulate request redelivery, duplicate chunk replies, and replies arriving after manager timeouts.
- Verify writer side effects never duplicate by **business key**.
- Verify chunk progress and `JobRepository` state after restart.

For remote partitioning:

- Simulate an old worker still running while the manager dispatches the partition to another worker.
- Verify claims/fencing (if used) along with target-side idempotency.
- Verify `COMPLETED` partitions do not rerun improperly and `FAILED` partitions retain a clean restart path.

**Important:** Tests must reconcile outputs, not just assert `BatchStatus.COMPLETED` or ACK counts. A job can finish cleanly in Batch metadata while non-transactional side effects executed twice.

## 14. Observability and measuring bottlenecks

### Useful metrics

| Metric | Meaning |
| --- | --- |
| `messages_received_total` | Total deliveries received by consumers |
| `messages_duplicate_total` | Deliveries identified as duplicates |
| `messages_identity_conflict_total` | Same event ID with inconsistent payload/source metadata |
| `messages_processed_total` | Events successfully applied at consumer |
| `consumer_transaction_rollback_total` | Rolled-back consumer transactions |
| `inbox_insert_latency` / lock waits | Unique constraint overhead and contention |
| `outbox_pending` and oldest record age | Unpublished backlog |
| `broker_redelivery_total` / lag / DLQ depth | Transport stability and worker capacity |
| `business_duplicate_prevented_total` | Duplicate business operations caught across distinct event IDs |
| `reconciliation_mismatch_total` | Discrepancies across inbox, output, and ledger |

Never attach `businessEventId`, `orderId`, or `StepExecutionId` as **long-lived metric labels**, due to extreme cardinality. Use access-controlled logs/traces or inbox/ledger queries to investigate individual events.

### Throughput and dedup overhead

At millions of events, inbox rows and unique indexes can become bottlenecks. Optimize based on **real measurements**:

- Align keys and indexes with dedup queries; avoid unnecessary extra indexes.
- Size connection pools to match worker concurrency and database limits.
- Watch lock contention when identical keys are redelivered repeatedly.
- Maintain partition/archival policies for dedup records **aligned with retention**, never purging early just to save space.
- Batch inserts can lift throughput, yet a duplicate inside a batch must never drop the remaining valid events.
- Measure duplicate rates, transaction latency, throughput, CPU, I/O, and restartability before raising `gridSize` or consumer counts.

Increasing `gridSize` when the database is already bottlenecked on a unique index can make the job **slower**, not faster. Deduplication is a correctness requirement; never optimize by dropping unique constraints or ACKing early to "cut latency".

## 15. Runbook for duplicates or missing data

1. **Identify keys:** Source system, tenant, business event ID, operation ID, `JobInstance`, partition, and attempt.
2. **Separate transport duplicates from business duplicates:** How many deliveries/ACKs occurred vs. inbox rows vs. actual effects?
3. **Inspect transaction state:** Was there a crash between commit and ACK, or was the inbox committed separately from the business write?
4. **Check producer:** Did it mint a new message/event ID on publish retries? Does its outbox keep stable event IDs?
5. **Check consumer:** Does the unique constraint actually exist? Does `@Transactional` execute via proxy against the right datasource?
6. **Check worker concurrency:** Did two workers claim the same partition, did listeners share mutable singletons, or did a lease expire while the old worker kept running?
7. **Check retention:** Were inbox/Redis dedup keys purged before job restart or DLQ replay?
8. **Reconcile domain state:** Compare source events, inbox, ledger, outbox, and external systems by operation ID.
9. **Remediate safely:** Never delete inbox entries just to "rerun safely". For uncertain external effects, verify target state before deciding to replay or compensate.
10. **Update tests and guardrails:** Add regression tests for crash windows, two-workers-same-key, stale replies, schema mismatches, and circuit breakers if downstream overloads.

### When to quarantine?

Route to quarantine/manual review when:

- Same event ID carries a differing payload;
- Business operation key is missing or unresolvable;
- Message schema/version is unsupported;
- Ledger and inbox show contradictory results;
- External side-effect state is uncertain and cannot be auto-verified;
- An event keeps failing after exhausting its retry budget.

**Never treat quarantine as a silent skip.** Quarantine records need source identity, failure reason, timestamp, owner, resolution status, and a controlled replay path.

## 16. Scenario exercise

A Spring Batch job splits into 8 partitions to process transactions and publish messages to another service. Workers use a `ConcurrentHashMap<String, Boolean>` to skip duplicate events. Each partition writes to a database, yet workers ACK the broker as soon as they read a message, before commit. One day, the manager times out and restarts a partition on a new node while the old node is still running; several transactions appear twice in the downstream system, while other events vanish completely.

Answer the following:

1. Why is `ConcurrentHashMap` insufficient for deduplication across nodes and restarts?
2. Why can ACKing before database commit cause data loss?
3. Why can event ID, `StepExecutionId`, and business operation ID not be used interchangeably?
4. When two workers process the same partition, what mechanisms are needed beyond message deduplication?
5. If a worker must publish a downstream message after writing to the DB, which pattern prevents committing the DB without publishing?
6. Which tests and metrics would catch these flaws before production?

**Answer guidance:** In-memory caches are lost on restart and unshared across JVMs; early ACKs stop broker redelivery even if the business transaction rolls back. Use stable event IDs to deduplicate deliveries, business operation keys to guard side effects across attempts, and execution/partition identities for orchestration. Enforce unique DB constraints and a transactional inbox, ACK strictly after commit, use an outbox for outgoing messages, and add claims/fencing if stale workers can overlap. Test crashes before/after commit, redeliveries, concurrency, delayed replies, and restarts, and reconcile ledgers by operation ID.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): local/remote partitioning and scaling patterns.
- [Spring Batch Reference — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): message-driven patterns with Spring Integration.
- [Spring Batch Reference — Remote Chunking](https://docs.spring.io/spring-batch/reference/spring-batch-integration/remote-chunking.html): manager/worker chunk request–reply.
- [Spring Batch Reference — Remote Partitioning](https://docs.spring.io/spring-batch/reference/spring-batch-integration/remote-partitioning.html): remote worker `StepExecution`s.
- [Spring Batch Reference — JobRepository and Metadata Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): job/step metadata and restart.
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): `@Transactional`, proxies, and transaction scope.
- [PostgreSQL Documentation — INSERT ... ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): upserts and handling unique conflicts in PostgreSQL.

> **Takeaway:** Distributed messaging systems can deliver the same unit of work **multiple times**. The objective is **exactly-once business effect per business identity** or a reconcilable state—not assuming delivery happens only once. Rely on **stable event/operation IDs**, transactional inboxes or target idempotency keys, post-commit ACKs, outboxes for downstream events, and cross-JVM crash/restart and concurrency testing.

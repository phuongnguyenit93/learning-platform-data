# Managing Dedup Key Retention and Outbox Data in RabbitMQ

## 1. Why is retention part of business correctness?

Suppose a payment service publishes `PaymentCaptured` with `eventId=evt-pay-501` and `paymentOperationId=payop-501` over RabbitMQ. A consumer receives the event, updates order status, and writes the `evt-pay-501` marker into a **transactional inbox** inside the same PostgreSQL transaction. If RabbitMQ redelivers the message after the consumer commits because the ACK is lost, the inbox marker skips the duplicate side effect.

Six weeks later, however, an operator replays messages from a dead-letter queue (DLQ) to recover data. If the application deleted the inbox marker on day 30 while still allowing replays up to day 60, an old copy may be treated as a **brand-new event**.

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher/Outbox
    participant R as RabbitMQ
    participant C as Consumer
    participant DB as PostgreSQL Inbox + Business
    participant O as Operator/DLQ
    P->>R: Publish evt-pay-501
    R->>C: Deliver event
    C->>DB: BEGIN; INSERT inbox + UPDATE order; COMMIT
    C-->>R: ACK
    Note over DB: After 30 days: cleanup deletes inbox
    O->>R: Day 42: replay same eventId
    R->>C: Redeliver evt-pay-501
    C->>DB: Inbox marker missing
    Note over DB: Risk of repeating business effect without another invariant
```

**Retention is not merely about saving database disk space.** It determines whether the system still holds enough evidence to handle an old copy of a message safely.

There is a symmetric risk on the producer side. A transactional outbox stores events not yet published or not yet confirmed by a publisher confirm. If a cleanup job deletes an outbox row purely because it is older than 7 days during a broker outage, the event can be **permanently lost even though the business transaction committed**. Deleting the row right after calling `basicPublish` before knowing the confirm outcome also leaves results uncertain.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **inbox dedup keys**, business operation keys, short-lived mutexes/locks, outbox events, DLQs, and audit retention.
2. Calculate the **replay horizon** and a sound `safe_delete_after` timestamp instead of picking an arbitrary TTL.
3. Retain deduplication keys for at least as long as the system **still permits the same operation/event to return**.
4. Manage outbox states from `PENDING` through `IN_FLIGHT` and `CONFIRMED`, including lost publisher confirms.
5. Write PostgreSQL schemas, batch claim/confirm/cleanup SQL, and Java/Spring AMQP integrations.
6. Design retention holds, archival, partitioning, auditing, sensitive-data protection, and backlog observability.
7. Test crashes, post-cleanup replays, cleanup racing the dispatcher, and safe stopping conditions.

This lesson sits in the **Business Consistency** chapter of the RabbitMQ module, connecting exchanges/queues/bindings/routing, publisher confirms, manual consumer acknowledgements, retries/DLX, quorum queues, load control, and cluster operations in Java or Spring AMQP.

## 2. Six data classes with different lifecycles

| Data type | Example | Purpose | When can cleanup be considered? |
|---|---|---|---|
| **Inbox dedup marker** | `(tenant, consumer, eventId)` | Know which consumer already applied an event | Once **all accepted replay paths** have closed or an equivalent guard exists |
| **Business operation ledger** | `(tenant, paymentOperationId)` | Never execute the same charge/reservation intent twice | Based on business operation lifetime, audit, and legal policies; typically **longer than inbox** |
| **Short-lived lock/lease** | `lease_owner`, `lease_expires_at` | Grant one worker a single turn to process | Once the lease expires or the worker yields; **not a completion dedup marker** |
| **Transactional outbox row** | `eventId`, payload, `status=PENDING` | Guarantee an event committed with business state gets published | Only after valid publisher confirm and post-confirm audit/replay windows; **never delete PENDING/UNKNOWN by age** |
| **Broker message / DLQ copy** | A `basic.deliver` or dead-lettered message | Delivery, retries, investigation | Based on queue TTL, queue limits, DLQ retention, and dedicated redrive policies |
| **Audit/archive/backups** | Immutable event reference, tombstones, backups | Investigation/compliance/recovery | Per retention, legal holds, privacy rules, and storage-specific deletion workflows |

These represent **different meanings of “retention”**. Never look at a RabbitMQ queue's `x-message-ttl=7d` and conclude that PostgreSQL dedup keys only need 7 days; a message can sit in the outbox prior to publish, stay longer in a DLQ, be manually replayed, or be resent after an ambiguous publisher confirm.

### 2.1. An inbox marker is not a distributed lock

A Redis command such as:

```text
SET lock:evt-pay-501 worker-A NX PX 30000
```

can prevent two workers from running concurrently **for 30 seconds**, yet once the TTL expires, the lock vanishes. It does not prove the business operation committed. For a consumer running 45 seconds, the lock can even expire **before work finishes**, letting a second worker enter concurrently.

By contrast, an inbox row with a unique constraint committed **alongside the business update** is a durable completion marker; it must outlive the retry/redelivery horizon. Never delete it just because a lock duration elapsed.

### 2.2. An inbox marker differs from transient processing state

Some systems use `RECEIVED`, `PROCESSING`, `PROCESSED`, and `FAILED`. If `PROCESSING` is committed **before the business effect**, a worker crash can leave a key stuck in “in progress” forever, leaving another worker unsure whether to resume or skip.

Two common approaches:

- **Simple transactional inbox:** insert the processed marker inside the same transaction as the business effect. On rollback, no `PROCESSED` marker commits.
- **Durable workflow/claim state:** use explicit leases, fencing tokens, heartbeats, and recovery for long-running steps. `PROCESSING` must never be read as `SUCCESS`, nor replace an operation ledger.

Never overload a single `expires_at` column for both “worker claim rights” and “safe to forget dedup ID”; those two concepts have completely different lifetimes and failure modes.

### 2.3. Outbox confirmed differs from consumer processed

```text
Producer DB COMMIT + outbox row
  → dispatcher basicPublish
  → RabbitMQ publisher confirm ACK
  → outbox status=CONFIRMED
  → RabbitMQ may still hold message Ready/Unacked
  → downstream consumer COMMIT + consumer ACK
```

`CONFIRMED` in the outbox **proves only that the broker accepted publish responsibility under its semantics**, not that a downstream consumer committed. If end-to-end logic needs proof that Service B finished, use a dedicated **completion event, business workflow state, or reconciliation**, rather than inferring from publisher confirms.

## 3. Calculating dedup key retention from replay paths

### 3.1. Map the timeline before picking a number of days

```text
T0: source business COMMIT and INSERT outbox
T1: outbox dispatcher publishes successfully
T2: RabbitMQ delivers event to target queue
T3: consumer COMMIT and INSERT inbox
T4: consumer ACK; broker may still hold copies/DLQ
T5: operator may replay an old copy from DLQ
T6: external data source may run reconciliation/backfill
```

The elapsed time from T0 to T3 **is not fixed**. Publishers may wait for DB/cluster recovery; messages can sit Ready for days; consumers can retry through TTL/DLX; DLQs may be retained long-term. Moments T5 and T6 are where very late duplicates surface.

The **replay horizon** of an event is the latest point at which the system **still permits** the same event/operation to return to a consumer while expecting idempotency. Without a defined horizon, you cannot prove any finite dedup TTL safe.

### 3.2. Useful design formula

For stages that can occur **sequentially** along a single path, construct an upper bound:

\[
H_{path}=H_{outbox\_delay}+H_{broker\_wait}
 +H_{consumer\_retry}+H_{DLQ\_redrive}+H_{external\_replay}.
\]

If paths are **alternatives or overlapping**, take `max(H_path)` across feasible paths rather than mechanically summing parallel spans. Then add a safety margin `S` for clock skew, delayed jobs, and operations:

\[
R_{dedup}\ge \max(H_{path,1},H_{path,2},\ldots)+S.
\]

This is a **design model**, not a formula enforced automatically by RabbitMQ. You must define explicitly **from which point** intervals are measured, who can redrive, which sources can re-emit the same event ID, and whether limits are actively monitored and enforced.

### 3.3. Illustrative numerical example

Assume a notification event:

| Sequential stage | Business-committed limit |
|---|---:|
| Outbox may wait before dispatch | 7 days |
| RabbitMQ queue/backlog | 2 days |
| Consumer retries and delayed attempts | 3 days |
| DLQ allows redrive after final failure | 30 days |
| Operational safety margin | 7 days |

A conservative upper bound is **49 days from T0**: `7+2+3+30+7`. If the inbox row is written at T3, a simple approach keeps it at least **49 days from `processed_at`**; this is often slightly generous yet avoids overlooking delays before or after processing.

In a finer design, compute `safe_delete_after` from the **absolute replay cutoff** and `processed_at + minimumRetention`, taking the later timestamp. If DLQ redrive is extended from 30 to 90 days, you must **extend dedup markers or retain business tombstones** before letting operators replay further back.

These numbers are **an illustrative calculation only**, not default SLAs for every product.

### 3.4. What does unbounded replay mean?

If policy states “operators may replay any event at any time, even 5 years later”, you cannot set a **30-day** dedup TTL and promise side effects will never repeat. There are three consistent options:

1. Retain a **long-lived business operation ledger/tombstone** as needed to prevent duplicate operations.
2. Enforce a **replay cutoff**: reject events older than the horizon unless routed through a special backfill/reconciliation workflow.
3. Design side effects to be **inherently idempotent against current state/invariants** with enough audit history to block duplicates even after old inbox rows are compacted.

For financial ledgers or payment captures, business operation IDs typically outlive raw inbox payloads. Legal/security mandates can conflict with storing everything indefinitely; retain **minimal metadata protecting correctness**, encrypt/pseudonymize appropriately, and follow retention policies.

### 3.5. A “sliding TTL” can cause unbounded retention growth

If every duplicate delivery updates `last_seen_at` and pushes `expires_at=now()+30d`, a misbehaving producer can keep a dedup marker alive forever by continuously resending. That can be intentional if policy requires `30 days from the last duplicate`; otherwise it creates **unbounded retention** under retry storms.

Specify the policy explicitly:

- **Fixed horizon** anchored to event creation or successful processing, never auto-extended on repeat deliveries.
- **Sliding horizon** only when required by business rules and paired with a hard cap/max retention, metrics, and quotas.
- **Long-lived business ledger** decoupled from raw events/inbox so full PII/payloads need not stay purely for late duplicates.

## 4. Principles for choosing per-layer retention

### 4.1. Categorize by business risk

| Use case | Dedup marker | Business operation ID | Outbox confirmed row | Why |
|---|---|---|---|---|
| Short-lived notification | Covers retry/replay window with clear cutoff | May not need a long ledger | Clean up after confirm + short audit | Late sends may lose value; still prevent spam within horizon |
| Cache invalidation | Shorter window if operation is idempotent | Current version/snapshot often suffices | After confirm and ops policy | Repeated invalidations are usually safe, though stale events still need versions |
| Order status projection | Covers replay horizon + version guard | Durable aggregate/version record | After confirm + event reconstruction needs | Old events must not overwrite newer state |
| Inventory reservation | Dedup by event and reservation ID | Long-lived reservation ledger | Keep until publish confirmed and audit met | Prevent deducting stock twice |
| Payment/financial posting | Supports long-term replay and investigation | **Durable per financial obligations** | Raw payload archivable/compactable while preserving references | Never charge or book twice |
| Batch data pipeline with backfill | Depends on backfill policy | Batch/version checkpoint | Per source-of-truth/reprocess policy | Backfills months later can reintroduce old events |

**Never apply a blanket “7-day TTL” across every consumer** just for uniform dashboards. Weigh the business fallout if a marker disappears. Even a rare edge case 60 days later can be severe for payments.

### 4.2. Deletion has three distinct meanings

- **Removed from the hot table**: moved to archive/tombstone storage to reduce latency/space while still supporting duplicate checks.
- **No longer needed for idempotency**: policy and other invariants prove old events can no longer cause duplicate effects.
- **Purged across all storage**: hot DB, archives, backups, logs, DLQs, and external services must each be addressed; a hard delete in one table does not purge backups.

A row absent from `processed_inbox` **does not necessarily mean the ID was forgotten** if an independent operation ledger/tombstone still preserves lookup data. Once every layer of evidence is gone, however, you must either accept replay risk or reject stale events by cutoff.

## 5. PostgreSQL schema: store cleanup eligibility, not just creation time

### 5.1. Transactional inbox and business state

```sql
CREATE TABLE IF NOT EXISTS orders (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    status TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    last_payment_operation_id TEXT,
    PRIMARY KEY (tenant_id, order_id)
);

CREATE TABLE IF NOT EXISTS processed_inbox (
    tenant_id TEXT NOT NULL,
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    business_operation_id TEXT NOT NULL,
    payload_hash CHAR(64) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    safe_delete_after TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, consumer_name, event_id),
    CHECK (safe_delete_after >= processed_at)
);

CREATE INDEX IF NOT EXISTS processed_inbox_cleanup_idx
ON processed_inbox (safe_delete_after);
```

`safe_delete_after` is a **retention decision granted by business policy** upon successful processing or when extending the replay horizon. Never allow unauthenticated callers to supply a past timestamp to force premature deletion.

### 5.2. Independent business operation ledger

```sql
CREATE TABLE IF NOT EXISTS business_operation_ledger (
    tenant_id TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    operation_type TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    result_status TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    retention_class TEXT NOT NULL DEFAULT 'BUSINESS',
    PRIMARY KEY (tenant_id, operation_id)
);
```

If an event was purged from the inbox while `operation_id` remains in the ledger, the consumer can still guard the same **business intent** against a second execution. However, the ledger must record **enough fields for comparison** (tenant, aggregate, operation type, and fingerprint/result reference as needed); a bare ID alone cannot detect ID reuse with conflicting content.

**Never give a payment ledger a short TTL merely because the inbox already has an index.** Ledger lifetime is governed by how long operations can resurface and accounting obligations.

### 5.3. Outbox DDL with states and leases

```sql
CREATE TABLE IF NOT EXISTS outbox_events (
    id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    exchange_name TEXT NOT NULL,
    routing_key TEXT NOT NULL,
    payload JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_owner TEXT,
    claim_token UUID,
    lease_expires_at TIMESTAMPTZ,
    published_confirmed_at TIMESTAMPTZ,
    safe_delete_after TIMESTAMPTZ,
    last_error_category TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, event_id),
    CHECK (status IN ('PENDING', 'IN_FLIGHT', 'CONFIRMED', 'QUARANTINED')),
    CHECK (attempts >= 0),
    CHECK (aggregate_version >= 0),
    CHECK (safe_delete_after IS NULL OR
           (published_confirmed_at IS NOT NULL
            AND safe_delete_after >= published_confirmed_at))
);

CREATE INDEX IF NOT EXISTS outbox_dispatch_idx
ON outbox_events (next_attempt_at, created_at)
WHERE status IN ('PENDING', 'IN_FLIGHT');

CREATE INDEX IF NOT EXISTS outbox_cleanup_idx
ON outbox_events (safe_delete_after)
WHERE status = 'CONFIRMED';
```

`safe_delete_after` on the outbox **stays NULL during `PENDING`/`IN_FLIGHT`/`QUARANTINED`**; it is populated only after a valid publisher confirm under post-confirm retention rules. `NULL` here means **not yet eligible for cleanup**, not “delete immediately”.

`lease_owner` and `claim_token` identify the active dispatch attempt. If Worker A holds a row past lease expiry and Worker B reclaims it, a late confirm arriving for A **must not blindly overwrite** state managed by B.

### 5.4. Illustrative event contract

```json
{
  "tenantId": "tenant-a",
  "eventId": "evt-pay-501",
  "operationId": "payop-501",
  "aggregateId": "ORD-501",
  "aggregateVersion": 2,
  "eventType": "PaymentCaptured",
  "schemaVersion": 1
}
```

Event IDs and operation IDs must be minted and preserved **stably** across all publish/retry attempts; `claim_token`, publisher sequence numbers, and retry attempt IDs identify **one execution attempt**, never substituting for business identity. Pruning outbox payloads must not erase operation references needed for auditing and business idempotency.

## 6. Outbox lifecycle: state machine, publisher confirms, and ambiguous outcomes

### 6.1. An outbox needs more than `sent=true`

An outbox row must distinguish **unsent**, **claimed by a worker**, **broker-confirmed**, and **awaiting operator intervention**:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Business transaction COMMIT + outbox INSERT
    PENDING --> IN_FLIGHT: Dispatcher claim + lease
    IN_FLIGHT --> CONFIRMED: Confirm ACK and no mandatory return
    IN_FLIGHT --> PENDING: NACK / return / timeout / UNKNOWN
    IN_FLIGHT --> PENDING: Lease expired, another worker reclaims
    PENDING --> QUARANTINED: Payload/schema/routing error needing fix
    QUARANTINED --> PENDING: Operator approves retry
    CONFIRMED --> [*]: Safe retention + cleanup/archival
```

Another system might name states `NEW`, `SENDING`, `SENT`, `FAILED`; names matter less than **exact semantics and preserving events across failures**. Marking `SENT` just because `basicPublish()` returned without throwing **is not safe enough** for cleanup.

### 6.2. When may a row transition to `CONFIRMED`?

With RabbitMQ AMQP 0-9-1:

1. Dispatcher publishes to the intended exchange/routing key, preserving message identity.
2. Publisher channel has confirms enabled.
3. If delivery to a destination queue is required, publish with `mandatory=true` and enable **publisher returns**.
4. Received a **publisher confirm ACK** for that specific publish attempt.
5. No `basic.return` arrived for that attempt when routing to a queue is mandatory.
6. Persist `CONFIRMED` into the outbox DB inside a transaction, recording confirmation time and retention date.

RabbitMQ can confirm a publish that **could not route to any queue**; with `mandatory=true`, the broker sends `basic.return` and still sends confirm. Hence **confirm ACK alone does not prove delivery into a target queue** if the app ignores returns.

These mechanics follow official semantics in [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) and [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability).

### 6.3. Failure windows that cause duplicate outbox publishes

| Disruption point | Did broker receive event? | Visible DB state | Safe action |
|---|---|---|---|
| Crash before claiming outbox | Not published | `PENDING` | Another worker claims |
| Crash after claim, before publish | Not published | `IN_FLIGHT`, lease expires later | Reclaim and publish |
| Published to broker, before confirm reaches client | **UNKNOWN** | `IN_FLIGHT`/`PENDING` | Retry **same event ID**, consumer deduplicates |
| Broker confirm ACK sent, before marking `CONFIRMED` | Possibly durably stored | `IN_FLIGHT` | Retrying may produce duplicate; **never delete** |
| Marked `CONFIRMED` cleanly | Broker confirmed publish | `CONFIRMED` | Retain row until archive/retention completes |
| Deleted `CONFIRMED` too early | Publish confirmed yet downstream may lag | No payload/outbox audit left | Risks losing ability to redrive/reconcile |

**At-least-once publishing inherently produces duplicates** when confirms drop. Never mark an outbox row `CONFIRMED` on timeout by guessing the broker received it; nor delete `IN_FLIGHT` rows merely because a worker stayed disconnected for long.

### 6.4. `CONFIRMED` does not mean business-delivered

```mermaid
sequenceDiagram
    autonumber
    participant DB as Producer DB / Outbox
    participant D as Dispatcher
    participant R as RabbitMQ
    participant C as Consumer
    participant B as Consumer DB / Inbox
    DB->>D: Claim outbox row
    D->>R: basicPublish eventId=evt-501
    R-->>D: Publisher confirm ACK
    D->>DB: Set CONFIRMED + safe_delete_after
    Note over R,C: Message may still sit Ready, Unacked, or retrying
    R->>C: basic.deliver evt-501
    C->>B: BEGIN inbox + business UPDATE; COMMIT
    C-->>R: Consumer ACK
```

If Service A needs **certainty** that Service B finished before proceeding, require a **workflow/business-layer confirmation** (such as an `OrderProjectionApplied` event or status lookup), never outbox `CONFIRMED` status.

## 7. Transactional outbox at the producer: write on commit and keep until confirmed

### 7.1. Writing business state and outbox in the same DB transaction

Example Spring JDBC service writing `OrderPaid` state and event **in the same PostgreSQL database**:

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPaymentEventWriter {
    private final JdbcTemplate jdbc;

    public OrderPaymentEventWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public UUID recordPaidAndEnqueue(
        String tenantId,
        String orderId,
        String operationId,
        long expectedVersion
    ) {
        int updated = jdbc.update(
            "UPDATE orders SET status='PAID', version=version+1, " +
            "last_payment_operation_id=? " +
            "WHERE tenant_id=? AND order_id=? AND status='UNPAID' " +
            "AND version=?",
            operationId, tenantId, orderId, expectedVersion
        );
        if (updated != 1) {
            throw new IllegalStateException(
                "Invalid order state/version"
            );
        }

        UUID rowId = UUID.randomUUID();
        String eventId = "evt-" + rowId;
        String payload = String.format(
            "{\"eventId\":\"%s\",\"orderId\":\"%s\",\"operationId\":\"%s\"}",
            eventId, orderId, operationId
        );

        jdbc.update(
            "INSERT INTO outbox_events " +
            "(id,tenant_id,event_id,aggregate_id,aggregate_version," +
            "exchange_name,routing_key,payload,status) " +
            "VALUES (?,?,?,?,?,?,?,CAST(? AS jsonb),'PENDING')",
            rowId, tenantId, eventId, orderId, expectedVersion + 1,
            "orders.events.x", "orders.paid", payload
        );
        return rowId;
        // Spring COMMIT happens when method returns via proxy;
        // if outbox INSERT fails, UPDATE orders rolls back too.
    }
}
```

This is a **transactional illustration**, not a production JSON serializer: `String.format` directly interpolating fields can generate malformed or unsafe JSON on special characters. Production uses Jackson/Protobuf/Avro serializers with schema/version checks, tenant identity checks, and event IDs assigned **stably** within the business transaction.

**Key takeaway:** never call `basicPublish` straight inside a transactional method assuming the broker received it. `INSERT outbox` and `UPDATE orders` must COMMIT or ROLLBACK together. An independent dispatcher publishes afterward.

### 7.2. Why not delete `PENDING` rows by age?

A cron job such as:

```sql
-- ANTI-PATTERN: can permanently delete unpublished events.
DELETE FROM outbox_events
WHERE created_at < now() - INTERVAL '7 days';
```

can wipe out `PENDING`, `IN_FLIGHT`, and `QUARANTINED` rows during a prolonged broker outage. The result is a **committed business database whose events have vanished**.

Stronger rule:

> **For events lacking a valid publish confirm, high age must trigger alerts/escalation—never cleanup eligibility.**

`QUARANTINED` rows may stem from invalid payloads or misconfigured routing: until resolved via valid completion/compensation/reconciliation, never delete them simply because they entered a technical terminal state.

### 7.3. Track transaction outcomes, not void method returns

```text
Business transaction COMMIT   → outbox PENDING
Dispatcher acquires lease     → outbox IN_FLIGHT
RabbitMQ confirm ACK + routed → outbox CONFIRMED
Retention/holds complete      → archive/cleanup CONFIRMED
```

Calling `rabbitTemplate.send()` without an exception **is insufficient** to mark publishing confirmed. If confirms time out, the outcome is `UNKNOWN`, requiring retries with the same `eventId`. When retries place two copies into RabbitMQ, downstream transactional inboxes and business ledgers handle deduplication.

## 8. Safer dispatcher: claim via lease, then publish outside the transaction

### 8.1. Never hold DB transactions open across network waits

The dispatcher should avoid:

```text
BEGIN
SELECT ... FOR UPDATE
basicPublish + waitForConfirms(30s)
UPDATE status
COMMIT
```

That keeps DB row locks and connections tied up across network timeouts, risking lock contention, connection pool starvation, and stalls on other aggregates. Use a **short claim transaction**, publish after commit, and **record the result in another short transaction**.

### 8.2. Claiming a batch with PostgreSQL `SKIP LOCKED`

```sql
-- Inside ONE short transaction. :param placeholders are application
-- bind variables, not literal psql SQL syntax.
WITH candidates AS (
    SELECT id
    FROM outbox_events
    WHERE (
        status = 'PENDING'
        OR (status = 'IN_FLIGHT'
            AND lease_expires_at < clock_timestamp())
    )
      AND next_attempt_at <= clock_timestamp()
    ORDER BY next_attempt_at, created_at
    LIMIT 50
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_events o
SET status = 'IN_FLIGHT',
    lease_owner = :worker_id,
    claim_token = CAST(:claim_token AS uuid),
    lease_expires_at = clock_timestamp() + INTERVAL '45 seconds',
    attempts = attempts + 1
FROM candidates c
WHERE o.id = c.id
RETURNING o.id, o.event_id, o.tenant_id,
          o.exchange_name, o.routing_key,
          o.payload, o.claim_token;
```

Flow:

1. Worker mints a **fresh UUID claim token** for the batch.
2. Claims up to 50 rows in one DB transaction and **COMMITs immediately**.
3. Publishes each event outside DB transactions while bounding in-flight messages/bytes.
4. Tracks confirms and returns **per publish attempt**.
5. Only the worker still holding the valid `claim_token` may update a claimed row's state.

`FOR UPDATE SKIP LOCKED` prevents two workers from claiming the same row simultaneously. It **does not** prevent duplicate publishes if a lease expires while the older worker is still publishing, or if a confirm arrives yet the DB update fails. Downstream idempotency remains mandatory.

### 8.3. Recording publish results once broker-confirmed

```sql
UPDATE outbox_events
SET status = 'CONFIRMED',
    published_confirmed_at = clock_timestamp(),
    safe_delete_after = clock_timestamp() + INTERVAL '45 days',
    lease_owner = NULL,
    claim_token = NULL,
    lease_expires_at = NULL,
    last_error_category = NULL
WHERE id = CAST(:outbox_id AS uuid)
  AND status = 'IN_FLIGHT'
  AND claim_token = CAST(:claim_token AS uuid);
```

If `UPDATE` modifies **0 rows**, the worker lost its claim or the row already transitioned. Never overwrite newer state with a stale confirmation. Log/meter stale confirmations to understand duplicates rather than assuming the outbox row can now be removed.

**45 days is an example post-confirm retention**, not a RabbitMQ default. Real values must weigh auditing, redrives, replayable upstream sources, and privacy policies.

### 8.4. Handling `NACK`, `RETURN`, or `UNKNOWN`

```sql
UPDATE outbox_events
SET status = 'PENDING',
    next_attempt_at = clock_timestamp() + INTERVAL '30 seconds',
    lease_owner = NULL,
    claim_token = NULL,
    lease_expires_at = NULL,
    last_error_category = :error_category
WHERE id = CAST(:outbox_id AS uuid)
  AND status = 'IN_FLIGHT'
  AND claim_token = CAST(:claim_token AS uuid);
```

`UNKNOWN` after a lost confirm **does not** prove the broker missed the event. Retry with the **same event ID**; if the broker accepted the prior attempt, consumers deduplicate it. For unrecoverable errors (invalid schema, undeclared exchange, bad ACL), move the row to `QUARANTINED` with alerts/runbooks—**never delete** and never spin hot infinite retries.

### 8.5. Lease expiry does not mean the job is dead

If confirm wait timeout is 60 seconds while the lease is only 45 seconds, Worker B can reclaim the row while Worker A **is still actively working**. Therefore:

- Align publisher timeouts and lease durations coherently.
- For large batches, **renew leases** using the current `claim_token`.
- Every heartbeat/confirm update checks status and claim token to block stale workers from overwriting.
- Duplicate publishes can still happen across crashes/network partitions; inbox and business operation ledgers remain essential.

Never rely on leases to achieve exactly-once publishing. Leases prevent **concurrent normal-path claims**, not duplicates across failure windows.

### 8.6. `SKIP LOCKED` does not preserve per-aggregate ordering

Given two outbox rows:

```text
ORD-501 version=1 currently locked/claimed by dispatcher A
ORD-501 version=2 waiting for dispatcher B
```

Dispatcher B using `SKIP LOCKED` can **skip version 1 and publish version 2 first**. If business rules require per-`orderId` ordering, add per-key serialization or forbid **claiming a newer version while an earlier version for the same key is not yet `CONFIRMED`**.

Conceptual filter:

```sql
-- Append to candidate filter; assumes versions are assigned
-- monotonically inside the producer DB transaction.
AND NOT EXISTS (
    SELECT 1
    FROM outbox_events earlier
    WHERE earlier.tenant_id = o.tenant_id
      AND earlier.aggregate_id = o.aggregate_id
      AND earlier.aggregate_version < o.aggregate_version
      AND earlier.status <> 'CONFIRMED'
)
```

This is an illustrative fragment using alias `o` and cannot be pasted straight into the earlier CTE without aliasing `outbox_events o`. Production use must account for equal versions, archived rows, version gaps, claim races, and indexes. **The goal is enforcing business ordering**, not merely sorting `ORDER BY created_at` across workers.

## 9. Spring AMQP: dispatcher records confirms without auto-deleting rows

### 9.1. Correlate confirms/returns to the exact publish attempt

Spring AMQP offers `RabbitTemplate`, `CorrelationData`, publisher confirms, and returns. In Spring Boot, compatible deployments configure:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

`publisher-confirm-type=correlated` links broker outcomes to `CorrelationData`; `publisher-returns=true` and `mandatory=true` catch exchanges receiving a message with **no destination queue**. Create a dedicated correlation ID for **each specific publish attempt** of an outbox row—never rely on a single global boolean `returned` when multiple sends are in flight.

### 9.2. Dispatcher snippet for a claimed row

The Java snippet below focuses on the publisher boundary; `OutboxStateStore` is an **application interface** backed by the Section 8 claim/confirm/retry SQL. It is not a standalone runnable Spring app without repositories, beans, and topology.

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

record ClaimedOutbox(
    UUID rowId,
    UUID claimToken,
    String eventId,
    String exchange,
    String routingKey,
    String payloadJson
) {}

interface OutboxStateStore {
    // Transactional UPDATE guarded by row ID + claim token.
    void confirmed(UUID rowId, UUID claimToken);
    void retryLater(UUID rowId, UUID claimToken, String category);
}

@Service
public class ConfirmedOutboxDispatcher {
    private final RabbitTemplate template;
    private final OutboxStateStore store;

    public ConfirmedOutboxDispatcher(
        RabbitTemplate template, OutboxStateStore store
    ) {
        this.template = template;
        this.store = store;
    }

    public void publishOne(ClaimedOutbox row) {
        MessageProperties props = new MessageProperties();
        props.setMessageId(row.eventId());
        props.setContentType("application/json");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
            row.payloadJson().getBytes(StandardCharsets.UTF_8), props
        );
        // Attempt correlation ID does not alter business eventId.
        CorrelationData correlation = new CorrelationData(
            row.rowId() + ":" + row.claimToken()
        );

        try {
            template.send(
                row.exchange(), row.routingKey(), message, correlation
            );

            CorrelationData.Confirm confirmation =
                correlation.getFuture().get(20, TimeUnit.SECONDS);
            if (!confirmation.isAck()) {
                store.retryLater(row.rowId(), row.claimToken(), "NACK");
                return;
            }
            if (correlation.getReturned() != null) {
                store.retryLater(
                    row.rowId(), row.claimToken(), "UNROUTABLE"
                );
                return;
            }

            // Only mark CONFIRMED here with token guard.
            store.confirmed(row.rowId(), row.claimToken());
        } catch (Exception publishOrDatabaseFailure) {
            // Broker MAY have received publish yet confirm/DB
            // outcome was lost => UNKNOWN.
            store.retryLater(
                row.rowId(), row.claimToken(), "UNKNOWN"
            );
        }
    }
}
```

**Production failure-handling note:** `store.retryLater(...)` itself can fail during a database outage. In that case, log/meter safely and let the **lease expire** so another worker reclaims it. Never let a secondary exception inside `catch` mask the root error, and never claim a retry is scheduled before the DB update succeeds. Production deployments also require supervision, tuned timeouts, backpressure, and log secret scrubbing.

### 9.3. Why not publish “just once to be safe”?

Suppose `RabbitTemplate.send(...)` returns normally and the broker genuinely received the event, yet the confirm arrives late or the connection drops. If the dispatcher deleted the row to prevent duplicates, it could **lose events** whenever the broker did not actually store them.

If the dispatcher keeps the row and retries, it can create **two publishes** whenever the broker already accepted the first. The sound combination is:

```text
Producer outbox: at-least-once publish
      +
Consumer inbox/operation ledger: idempotent apply
      +
Business version/invariant: never overwrite invalid state
```

Never claim “outbox + confirms create exactly-once RabbitMQ delivery”. They solve **lost publishes after DB commit**, while downstream handles duplicates.

### 9.4. When publishers get blocked or the broker slows down

RabbitMQ enforces memory/disk alarms and flow control. During `connection.blocked`, publisher latency climbs and pending confirms accumulate; dispatchers must **cap in-flight messages/bytes** rather than loading 100,000 outbox rows into RAM hoping the broker absorbs them all.

On confirm timeouts, retain the row and retry with backoff. If a lease expires while a worker still waits on the broker, concurrent publish attempts can occur; consumers must tolerate duplicates, while `claim_token` keeps stale workers from overwriting DB state.

## 10. Consumer transactional inbox: compute retention inside the same transaction

### 10.1. Pattern and invariants

A consumer `order-payment-projector` receiving `PaymentCaptured` executes:

```text
BEGIN PostgreSQL
    INSERT processed_inbox with unique (tenant,consumer,eventId)
       safe_delete_after = max(processed_at + minRetention, replayCutoff)
    If duplicate: compare payload hash and business operation ID
    If new: conditional UPDATE orders, INSERT operation ledger if needed
COMMIT PostgreSQL
ACK RabbitMQ delivery after COMMIT
```

Here `replayCutoff` is a **trusted policy value**, never a caller-supplied timestamp attempting to shorten retention. In multi-tenant deployments, retention policies may vary by event type, yet tenants must not force premature deletion while business obligations remain active.

### 10.2. PostgreSQL INSERT and guards in one transaction

```sql
-- Fragment for the transaction processing a new message.
INSERT INTO processed_inbox (
    tenant_id, consumer_name, event_id,
    business_operation_id, payload_hash,
    safe_delete_after
)
VALUES (
    :tenant_id, :consumer_name, :event_id,
    :operation_id, :payload_hash,
    GREATEST(
        clock_timestamp() + INTERVAL '45 days',
        CAST(:trusted_replay_cutoff AS timestamptz)
    )
)
ON CONFLICT (tenant_id, consumer_name, event_id) DO NOTHING;

-- If INSERT = 1, proceed with conditional UPDATE and operation
-- ledger in the same transaction; on error, ROLLBACK inbox too.
-- If INSERT = 0, SELECT prior marker and compare identity/fingerprint.
```

If using a business operation ledger, `INSERT` into it in the **same transaction** guarded by unique `(tenant_id, operation_id)`. If the same event ID replays with a differing payload hash, raise an **ID conflict** rather than ACKing as a harmless duplicate. If a different event ID carries the same operation ID, do not re-execute the effect.

### 10.3. Spring JDBC service

The example below updates `orders.status`, assuming `business_operation_ledger` is properly designed and events are validated at the ingress boundary. Called synchronously from `@RabbitListener` through a **Spring transactional proxy**:

```java
import java.time.OffsetDateTime;
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class RetainedInboxService {
    private final JdbcTemplate jdbc;
    private static final String CONSUMER = "order-payment-projector";

    public record Event(
        String tenantId,
        String eventId,
        String orderId,
        String operationId,
        String payloadSha256
    ) {}

    public enum Outcome {
        APPLIED, DUPLICATE_EVENT, DUPLICATE_OPERATION
    }

    public RetainedInboxService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public Outcome apply(
        Event e, OffsetDateTime trustedReplayCutoff
    ) {
        int inserted = jdbc.update(
            "INSERT INTO processed_inbox " +
            "(tenant_id,consumer_name,event_id," +
            "business_operation_id,payload_hash,safe_delete_after) " +
            "VALUES (?,?,?,?,?,GREATEST(" +
            "clock_timestamp()+INTERVAL '45 days',?)) " +
            "ON CONFLICT (tenant_id,consumer_name,event_id) " +
            "DO NOTHING",
            e.tenantId(), CONSUMER, e.eventId(),
            e.operationId(), e.payloadSha256(),
            trustedReplayCutoff
        );

        if (inserted == 0) {
            var prior = jdbc.queryForObject(
                "SELECT business_operation_id,payload_hash " +
                "FROM processed_inbox " +
                "WHERE tenant_id=? AND consumer_name=? AND event_id=?",
                (rs, row) -> new String[] {
                    rs.getString(1), rs.getString(2).trim()
                },
                e.tenantId(), CONSUMER, e.eventId()
            );
            if (prior == null ||
                !Objects.equals(prior[0], e.operationId()) ||
                !Objects.equals(prior[1], e.payloadSha256())) {
                throw new IllegalStateException(
                    "Event ID reused with different payload"
                );
            }
            return Outcome.DUPLICATE_EVENT;
        }

        int newOp = jdbc.update(
            "INSERT INTO business_operation_ledger " +
            "(tenant_id,operation_id,operation_type," +
            "aggregate_id,result_status) " +
            "VALUES (? ,? ,'PAYMENT_CAPTURE',?,'APPLIED') " +
            "ON CONFLICT (tenant_id,operation_id) DO NOTHING",
            e.tenantId(), e.operationId(), e.orderId()
        );
        if (newOp == 0) {
            var oldAggregate = jdbc.queryForObject(
                "SELECT aggregate_id FROM business_operation_ledger " +
                "WHERE tenant_id=? AND operation_id=?",
                String.class, e.tenantId(), e.operationId()
            );
            if (!Objects.equals(oldAggregate, e.orderId())) {
                throw new IllegalStateException(
                    "Operation ID conflict"
                );
            }
            return Outcome.DUPLICATE_OPERATION;
        }

        int updated = jdbc.update(
            "UPDATE orders SET status='PAID',version=version+1, " +
            "last_payment_operation_id=? " +
            "WHERE tenant_id=? AND order_id=? AND status='UNPAID'",
            e.operationId(), e.tenantId(), e.orderId()
        );
        if (updated != 1) {
            // Roll back both inbox INSERT and operation INSERT.
            throw new IllegalStateException(
                "Order not in expected state"
            );
        }
        return Outcome.APPLIED;
        // Spring proxy COMMIT occurs before caller ACKs RabbitMQ.
    }
}
```

The example compares only `aggregate_id` on ledger conflict to stay focused on retention. Real payment applications **must** also compare operation type, amount/currency, provider reference, outcome, and fingerprint whenever those fields govern semantics. A `PAYMENT_CAPTURE` record must never validate a refund event sharing the same ID.

### 10.4. Consumer acknowledgement after DB commit

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RetainedInboxListener {
    private final RetainedInboxService service;
    private final ReplayPolicy replayPolicy;

    public RetainedInboxListener(
        RetainedInboxService service, ReplayPolicy replayPolicy
    ) {
        this.service = service;
        this.replayPolicy = replayPolicy;
    }

    @RabbitListener(
        queues = "orders.payment-events.q"
        // Container configured with Spring AcknowledgeMode.AUTO.
    )
    public void receive(Message message) {
        RetainedInboxService.Event e =
            EventDecoder.validateAndDecode(message); // app code
        service.apply(
            e, replayPolicy.safeThrough(e.tenantId(), e.eventId())
        );
        // Spring AUTO ACK after listener returns cleanly;
        // if service rolls back/throws, error handler governs retry.
    }
}
```

`ReplayPolicy` and `EventDecoder` are **application abstractions to implement**; the listener shows wiring rather than a standalone compilable class. Configure an error handler separating transient faults from identity conflicts; avoid infinite hot requeuing during PostgreSQL outages.

**Spring note:** Spring's `AcknowledgeMode.AUTO` ACKs after the listener completes cleanly; it differs from AMQP `autoAck=true`. Calling the `@Transactional` service through its bean proxy commits before the caller sees return, yet the broker ACK remains a separate step. Consumers must tolerate redelivery if the ACK is lost.

### 10.5. When an inbox row is purged while the operation ledger remains

If an old event returns after its inbox row is archived/deleted, `INSERT processed_inbox` will look “new”. The retained business operation ledger entry for `operation_id` returns `DUPLICATE_OPERATION`, preventing a second `UPDATE orders`.

**That is defense-in-depth, not license to purge inboxes recklessly.** Another consumer with its own side effect might not be protected by that operation ledger. And if an event ID is reused for a different action, a ledger lacking fingerprints could mask an error. Clean up only under explicit policy defining which layers remain responsible for correctness.

## 11. Safe inbox cleanup: eligibility, retention holds, and batched deletes

### 11.1. Never blindly pick `processed_at < now() - 7 days`

A dangerous query:

```sql
-- ANTI-PATTERN if DLQ/manual replay extends past 7 days.
DELETE FROM processed_inbox
WHERE processed_at < now() - INTERVAL '7 days';
```

It ignores the **replay horizon**, active investigations, retention holds, and business operation lifetimes. Old events replayed in week two can suddenly look “never processed”.

Instead, require:

1. Policy-computed `safe_delete_after` **extended prior to any replay window expansion**.
2. Zero active **legal/incident/manual-redrive holds**.
3. No business requirement to keep fingerprints/references in the hot inbox.
4. If the row is the sole idempotency proof, enforce a **cutoff rejecting older messages** or maintain an equivalent archive/tombstone guard.
5. Run cleanup in small batches with metrics/reporting—never wipe an entire table in one huge transaction.

### 11.2. Retention holds must be durably stored

```sql
CREATE TABLE IF NOT EXISTS inbox_retention_holds (
    id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    released_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS inbox_active_holds_idx
ON inbox_retention_holds (tenant_id, consumer_name, event_id)
WHERE released_at IS NULL;

CREATE TABLE IF NOT EXISTS outbox_retention_holds (
    id UUID PRIMARY KEY,
    outbox_id UUID NOT NULL,
    reason TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    released_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS outbox_active_holds_idx
ON outbox_retention_holds (outbox_id)
WHERE released_at IS NULL;
```

An event may carry multiple holds (incident investigation, legal audit, manual replay). Cleanup may run only when **no unreleased holds** remain for that key. Releasing a hold should not trigger instant blind deletion; the cleanup job still verifies `safe_delete_after` and policy.

### 11.3. Batched inbox cleanup

```sql
-- Run only after policy confirms replay cutoff.
-- Batch of up to 250 rows in a short transaction.
WITH eligible AS (
    SELECT i.tenant_id, i.consumer_name, i.event_id
    FROM processed_inbox i
    WHERE i.safe_delete_after < clock_timestamp()
      AND NOT EXISTS (
          SELECT 1
          FROM inbox_retention_holds h
          WHERE h.tenant_id = i.tenant_id
            AND h.consumer_name = i.consumer_name
            AND h.event_id = i.event_id
            AND h.released_at IS NULL
      )
    ORDER BY i.safe_delete_after
    LIMIT 250
    FOR UPDATE OF i SKIP LOCKED
)
DELETE FROM processed_inbox i
USING eligible e
WHERE i.tenant_id = e.tenant_id
  AND i.consumer_name = e.consumer_name
  AND i.event_id = e.event_id
RETURNING i.tenant_id, i.consumer_name, i.event_id;
```

`RETURNING` can feed **deleted counts and batch audits** into secure logging without necessarily printing every event ID to general logs. When non-deletable evidence is required, verify or create archives/operation tombstones **before** deleting hot rows.

`SKIP LOCKED` keeps cleanup from blocking behind inbox rows touched by active transactions. It **does not** substitute for coordinating with operators when extending replay windows—see Section 11.4.

### 11.4. Avoiding races between cleanup and manual replay decisions

Broken workflow:

```text
10:00:00 Operator clicks "Replay evt-501"
10:00:01 Cleanup deletes inbox evt-501 because retention expired
10:00:02 Tool inserts hold into another table
10:00:03 Tool publishes old event → inbox guard gone
```

**Checking `NOT EXISTS holds` alone fails if the replay tool inserts the hold too late.** One coordination pattern locks the **inbox row inside a transaction before authorizing replay**, creating the hold and extending `safe_delete_after` atomically:

```sql
BEGIN;

-- Must locate the row before authorizing standard replay.
SELECT safe_delete_after
FROM processed_inbox
WHERE tenant_id = :tenant
  AND consumer_name = :consumer
  AND event_id = :event_id
FOR UPDATE;

-- If SELECT returns 0 rows: DO NOT replay via this normal flow.
-- Route to backfill/reconciliation against the business ledger.

UPDATE processed_inbox
SET safe_delete_after = GREATEST(
    safe_delete_after,
    CAST(:new_replay_cutoff AS timestamptz)
)
WHERE tenant_id = :tenant
  AND consumer_name = :consumer
  AND event_id = :event_id;

INSERT INTO inbox_retention_holds (
    id, tenant_id, consumer_name, event_id, reason
) VALUES (
    CAST(:hold_id AS uuid),
    :tenant, :consumer, :event_id, 'MANUAL_REPLAY'
);

COMMIT;
```

By locking the same inbox row, cleanup's `FOR UPDATE ... SKIP LOCKED` skips rows held by the operator transaction. If cleanup already deleted the row **before** the replay transaction locked it, `SELECT` returns nothing: the tool must **reject standard replay** rather than pretending the marker still exists.

**Implementation requirement:** verify `SELECT` returned a row and check affected row counts before issuing holds/approvals; never blindly execute statements and commit. For bulk replays across an entire tenant/campaign, apply an audited **retention freeze/barrier** before opening replay rather than creating a million per-row holds after cleanup already started.

### 11.5. Rejecting stale events at the consumer gate

Even when cleanup follows the cutoff accurately, a buggy producer or operator could publish a 3-year-old event today. If policy allows inbox deletion after 90 days, the consumer needs to **check event age/horizon from a trusted source** before applying effects:

```text
If event falls within accepted replay horizon:
  → process via inbox + business invariants
If event falls outside accepted replay horizon:
  → do not create new business effect automatically
  → quarantine/reconcile or reject per contract
```

Never trust an unauthenticated publisher's `createdAt` header to bypass validation or extend retention indefinitely. For valid yet ancient events, establish explicitly whether the intent is a **duplicate**, a **business correction**, or a **reconstruction** before acting.

### 11.6. Never delete all markers in one giant transaction

A single multi-million-row `DELETE` triggers:

- Heavy WAL volume, replication lag, MVCC bloat, and autovacuum pressure.
- Lock and I/O contention against consumers inserting/querying the inbox.
- Long-running transactions prone to timeouts and painful rollbacks.
- Memory/audit spikes if `RETURNING` buffers huge row sets.

Execute batches of 100–1,000 rows tuned to DB metrics, bounded by duration/cadence, with a pause switch, backoff, and progress metrics. PostgreSQL `DELETE` does not immediately shrink disk files back to the OS; `VACUUM/autovacuum` reclaims dead tuples asynchronously.

## 12. Outbox cleanup: confirmed rows past retention only

### 12.1. Strict outbox cleanup guards

Minimum conditions for outbox deletion:

```text
status == CONFIRMED
AND published_confirmed_at IS NOT NULL
AND safe_delete_after < current_db_time
AND no active retention/legal/replay holds
AND (if policy requires archival) archival verified complete
```

A `PENDING` row aged 200 days is a **critical alertable incident**, not an “expired row ready to delete”. A `QUARANTINED` row aged 200 days must reach a terminal/compensated/audited resolution before dedicated retention applies.

### 12.2. Adding verified archival markers

```sql
ALTER TABLE outbox_events
ADD COLUMN IF NOT EXISTS archived_at TIMESTAMPTZ;
```

In this example, cleanup deletes `CONFIRMED` rows only after the archive worker stores and **verifies** them in appropriately retained storage and updates `archived_at`. Systems without payload archival requirements can apply another explicit policy—just never remove guards simply for “less code”.

### 12.3. Batched cleanup SQL

```sql
WITH eligible AS (
    SELECT o.id
    FROM outbox_events o
    WHERE o.status = 'CONFIRMED'
      AND o.published_confirmed_at IS NOT NULL
      AND o.safe_delete_after < clock_timestamp()
      AND o.archived_at IS NOT NULL
      AND NOT EXISTS (
          SELECT 1
          FROM outbox_retention_holds h
          WHERE h.outbox_id = o.id
            AND h.released_at IS NULL
      )
    ORDER BY o.safe_delete_after
    LIMIT 250
    FOR UPDATE OF o SKIP LOCKED
)
DELETE FROM outbox_events o
USING eligible e
WHERE o.id = e.id
RETURNING o.id, o.tenant_id, o.event_id;
```

Requiring `archived_at IS NOT NULL` is a **lab policy**, not a RabbitMQ requirement. Archival pipelines need integrity verification (checksums/versions/row counts), encryption, access control, retention, and tested recovery. A non-erroring upload call does not automatically guarantee durable availability under SLA.

### 12.4. When archives store payloads for replay

Clarify upfront:

| Question | Why must it be answered? |
|---|---|
| Do archived payloads hold PII/payment data? | Retention/authorization and encryption differ from hot tables |
| Can events be replayed from archive into RabbitMQ? | If yes, downstream dedup horizons must cover this path |
| Does replay keep the original `eventId`/operation ID or mint new ones? | Distinguishes **retrying the same intent** from a **business correction** |
| If archive is purged, does a business operation ledger/tombstone remain? | Prevents repeating side effects once dedup evidence disappears |
| On privacy erasure requests, are backups/logs/DLQs handled separately? | Deleting one outbox row does not erase every copy |

Never let a redrive tool invent a fresh `eventId` for an old operation purely to bypass the unique inbox key. Emitting a **new business correction** requires an explicit contract/state machine and a new event ID dedicated to that **new intent**.

### 12.5. Retaining `CONFIRMED` outbox metadata longer than payloads

An optimized pattern:

```text
Hot outbox table:
  PENDING/IN_FLIGHT/QUARANTINED + recent CONFIRMED

Archived confirmed events:
  encrypted payload / schema version / source references

Narrow publish receipt / tombstone:
  eventId, operationId, confirmed_at, archive reference
```

This limits hot-table bloat while retaining audit evidence of publication. **A publish receipt does not replace the consumer inbox**: confirmed publication never proves downstream commitment.

### 12.6. Alerting before touching unconfirmed rows

If `PENDING` breaches SLA, `IN_FLIGHT` leases stall, or `QUARANTINED` grows continuously, fire age and count alerts. Remove them only after workflow logic formally marks them **canceled/compensated** with matching state and audits—never run `DELETE WHERE status != 'CONFIRMED' AND created_at < ...`.

Production workflows may add an explicit `CANCELLED` state with reason, approver, and separate retention; the Section 5 DDL omits “canceled” unless a contract defines it. Never treat silent deletion as business cancellation without recording how the publish obligation was resolved.

## 13. Capacity, indexing, partitioning, and PostgreSQL bloat

### 13.1. Size storage before choosing retention

Suppose a consumer processes **200,000 distinct events daily** with 90-day inbox retention:

```text
200,000 rows/day × 90 days = 18,000,000 inbox rows
```

That counts rows only, before primary/secondary indexes, row headers, MVCC dead tuples, WAL, backups, replicas, and payload hashes. Outbox `JSONB` payloads can be far larger; event rate alone cannot estimate disk usage until 95th/99th percentile row sizes are measured.

Capacity plans should account for **peak ingress**, daily outbox confirmations, pending backlogs, average/percentile byte sizes, index multipliers, write amplification, and retention holds. Never truncate retention below safe limits just to hit a disk budget.

### 13.2. Indexes speed queries, not deletion eligibility

Hot-path indexes:

- Inbox uniqueness: `(tenant_id, consumer_name, event_id)`.
- Inbox cleanup: `safe_delete_after`.
- Outbox claims: `status`, `next_attempt_at`, `lease_expires_at`.
- Outbox cleanup: partial index on `safe_delete_after` where `status='CONFIRMED'`.
- Operation ledger: `(tenant_id, operation_id)`.

A cleanup index never **overrides** replay policy. A row sitting at the head of the `safe_delete_after` index may still carry a retention hold or pending reconciliation.

If dispatchers scan frequently for expired `IN_FLIGHT` leases, consider a partial index:

```sql
CREATE INDEX IF NOT EXISTS outbox_expired_lease_idx
ON outbox_events (lease_expires_at)
WHERE status = 'IN_FLIGHT';
```

Verify plans with `EXPLAIN (ANALYZE, BUFFERS)` in staging under representative data and load limits. Never add indexes blindly without measuring write amplification across `PENDING → IN_FLIGHT → CONFIRMED`.

### 13.3. Monthly partitioning has a uniqueness trap

PostgreSQL supports time-based partitioning to make dropping old partitions fast. However, on a **partitioned table**, parent unique/primary keys must **include all partition key columns**. If `processed_inbox` is partitioned by `processed_at` and uniqueness only covers `(tenant_id,consumer_name,event_id)` per partition, an old event ID can insert cleanly into a new month's partition once boundaries roll over.

Avoid:

```text
processed_inbox partitioned by month(processed_at)
  → each monthly partition UNIQUE(eventId)
  → assuming global eventId uniqueness across all months
```

Per-month unique constraints **do not** block the same event ID across two different months. Options:

1. Keep a **narrow unpartitioned dedup-key table** with a global unique key while partitioning heavy payloads/history monthly.
2. Hash-partition by **identity key** so uniqueness lives natively inside the partition key, accepting harder time-based drops.
3. Archive heavy historical fields while **retaining operation tombstones** long enough.
4. Partition by time only when business rules **strictly scope uniqueness per epoch** and replay cutoffs block cross-epoch duplicates.

The same applies to outbox: if partitioning by `created_at`, enforce `(tenant_id,event_id)` uniqueness **across partitions** or back it with an appropriately lived key registry.

### 13.4. Dropping a partition does not make every row safe to delete

Before running `DETACH/DROP` on an old partition, verify:

- Zero inbox/outbox rows have a future `safe_delete_after`.
- Zero `PENDING`, `UNKNOWN`, or `QUARANTINED` outbox rows or active retention holds remain inside it.
- Archives and the business operation ledger hold complete evidence.
- Backups, legal retention, privacy rules, and replay cutoffs are satisfied across the whole partition.

Even **one** critical unpublished `PENDING` outbox row forbids dropping a partition just because all other rows confirmed. Migrate exceptional rows to an active/hold partition before dropping, then validate referential/consistency invariants.

### 13.5. Cleanup and VACUUM

PostgreSQL uses MVCC: `DELETE` leaves dead tuples for `VACUUM/autovacuum` to reclaim for future inserts. Batched deletes prevent I/O and lock spikes, yet disk files do not immediately shrink to the OS.

Monitor autovacuum lag, dead tuples, index bloat, WAL rate, replica lag, and hot-query latency. `VACUUM FULL` takes heavy locks and is unsuitable as a nightly job on live tables; reserve aggressive compaction for planned maintenance after impact analysis.

## 14. Aligning retention across RabbitMQ, DLQs, streams, and outbox

### 14.1. `x-message-ttl` is not a dedup TTL

RabbitMQ supports:

- **Queue-level message TTL:** `x-message-ttl` or policy `message-ttl`, in milliseconds.
- **Per-message TTL:** AMQP `BasicProperties.expiration` as a **millisecond numeric string**.
- **Queue expiration:** `x-expires` or policy `expires`, controlling **unused queue** lifetime—not DB dedup records.
- **DLX:** expired/rejected messages route elsewhere when valid dead-letter routing exists.

If an event fans out to multiple queues, TTL applies **per queue copy**, never expiring every copy of that `eventId` across the broker.

```mermaid
flowchart LR
    OB[("Producer outbox<br/>PENDING to CONFIRMED")] --> X{"RabbitMQ exchange"}
    X --> A[("Main queue<br/>message TTL per policy")]
    A --> C["Consumer"]
    C --> IN[("Consumer inbox<br/>independent dedup retention")]
    A -.->|"expired / rejected"| DX{"Dead-letter exchange"}
    DX --> DL[("DLQ<br/>often retained longer than main")]
    DL -.->|"manual replay"| X
```

**Pitfall:** setting `message-ttl=2 days` on the main queue does not guarantee the event vanishes after 2 days from the **DLQ**, outbox archives, or source backfills. If DLQs retain messages for 90 days with manual replay allowed, inboxes must cover that horizon or consumers must reject/reconcile out-of-window replays.

### 14.2. Cross-layer retention review table

| Layer | Illustrative policy | Relation to dedup |
|---|---|---|
| Producer outbox `PENDING` | **Never auto-delete by age** | First publish can occur very late |
| Outbox `CONFIRMED` | Archive, then prune hot row after 45 days | Does not confirm consumer processing |
| Main RabbitMQ queue | 2-day TTL, or no TTL for critical events | Bounds only copies inside this queue |
| Retry wait queues | 5s/30s/2m buckets | One event can re-enter multiple times |
| Terminal DLQ | Review/redrive up to 90 days | Can replay duplicates at day 90 unless cutoff enforced |
| Consumer inbox | At least replay horizon + margin | Blocks event-level duplicates in DB |
| Payment operation ledger | Governed by payment/audit obligations | Blocks duplicate business operations after raw inbox compaction |
| Broker streams | Retention by segment/age/bytes | Readers can replay retained offsets; downstream still needs idempotency |

These are **illustrative figures**, not default prescriptions. For critical events that must not drop, never use message TTL or queue max-length as a shortcut to “clear backlogs quietly” without reconciliation.

### 14.3. Quorum queues do not eliminate dedup retention

Quorum queues provide majority replication, delivery limits, and version-dependent at-least-once dead-lettering. Nevertheless:

- Consumers can still **commit the database and lose the ACK**, triggering redelivery.
- Publishers can still **lose confirms**, prompting duplicate outbox retries.
- At-least-once DLX may retain pending dead letters in the source queue if targets reject; once recovered, duplicates still occur.
- Broker leader failovers never participate in PostgreSQL transactions.

Thus **quorum protects queue persistence**, whereas inboxes/operation ledgers protect **business effects**. Size dedup retention from real replay paths rather than shrinking it simply by adopting quorum queues.

### 14.4. RabbitMQ streams have separate retention

RabbitMQ streams store records in an append-only log retained by segment, age/bytes, and consumer offsets. Segment truncation **never deletes inbox/outbox rows**; conversely, long-retained stream segments allow batch reprocessing to feed identical events back to consumers days later.

When pairing streams with AMQP queues, define replay horizons using **stream retention and offset-seek permissions**. Never apply classic queue `x-message-ttl` rules to streams assuming old offsets disappeared.

### 14.5. Policy changes must follow a safe sequence

Suppose the DLQ replay window widens from 30 to 120 days. Safe sequence:

1. **Freeze/coordinate cleanup** for affected scopes.
2. Assess whether existing inbox markers and tombstones cover the extended horizon.
3. Extend `safe_delete_after` or add **business ledger/retention holds**.
4. Verify cleanup no longer deletes markers needing retention.
5. Only then expand DLQ retention/replay capabilities.

Doing the reverse — enabling 120-day replays before extending dedup — creates a **correctness gap**. Once days 31–120 markers are deleted, running `UPDATE safe_delete_after` on missing rows cannot restore idempotency guarantees.

## 15. Privacy, backups, legal holds, and multi-tenant retention

### 15.1. “Only a hash remains” does not automatically mean anonymous

A dedup row may carry `eventId`, `tenantId`, `paymentOperationId`, or a payload hash. If event IDs embed emails/phone numbers or hashes cover low-entropy data, authorized readers can still infer or link identities.

To minimize exposure:

- Use **opaque random IDs**, avoiding PII inside routing keys, event IDs, or correlation IDs.
- Persist only fields strictly necessary to match identity and business outcomes.
- Consider **HMACs with protected secrets** instead of raw/plain hashes for sensitive identifiers; key rotation requires a migration plan when dedup depends on HMACs.
- Separate raw payload retention from narrow operation-tombstone retention.
- Enforce encryption at rest/TLS, RBAC, and audits across redrive and archival operations.

Never assume `SHA-256(email)` constitutes strong anonymization. Equally, never store raw payment details forever claiming “idempotency needs long retention” — choose minimal legally compliant representations.

### 15.2. Deleting from hot tables leaves other copies intact

After pruning `outbox_events`:

```text
outbox hot table          : payload deleted
broker Ready/Unacked/DLQ  : message copy may remain
archive/object storage    : backup copy may remain
application logs/traces   : headers/payloads may be logged
database backups          : historical state may remain
analytics/warehouse       : event copy may be ingested
```

Retention and erasure must be managed **per system** according to legal obligations and data contracts. Running `DELETE` in PostgreSQL does not propagate erasure to RabbitMQ, backups, object storage, or downstream subscribers.

### 15.3. Legal holds and incident holds

When a business operation is disputed, operators can attach a hold:

```text
hold reason = PAYMENT_DISPUTE
scope = tenant-a / evt-pay-501 / order-payment-projector
approval = incident or legal owner
released_at = NULL
```

Cleanup pauses on matching rows until the hold is released and retention checks pass. Legal holds must sit in a **system with clear authority and auditing**, rather than letting arbitrary developers or tenants hold rows indefinitely.

Organizations often add fields such as `ticket_id`, `approved_by`, allowed `expires_on`, review cadence, archive references, and immutable audits. For legal holds, never configure `expires_on` to auto-expire without formal sign-off.

### 15.4. Multi-tenant policies

One tenant may mandate longer retention for financial audits; another prioritizes PII minimization. Keying dedup on `(tenant_id, consumer_name, event_id)` prevents identical event IDs colliding across tenants, provided `tenant_id` comes from a trusted source.

Never let one tenant publish replays for another tenant using valid routing keys to alter operations improperly. Broker vhost permissions, producer identities, message signatures/schemas, DB row ownership, and redrive authorization must all be verified.

### 15.5. Never let “right to erase” break core invariants

When privacy rules demand deleting user data while financial invariants must still block double charges:

- Identify **which fields** can delete immediately (raw payloads, display attributes).
- Identify minimal evidence legally permitted to persist (business transaction references, minimal tombstones).
- Restrict access, encrypt/pseudonymize, or segregate storage by retention tier.
- Prove old replays cannot re-trigger side effects, or reject events past cutoffs.

Exact legal duties vary by jurisdiction, contract, and industry; technical patterns supplement rather than replace organizational legal/compliance review.

## 16. Observability and runbooks: never let retention run silently

### 16.1. Functional metrics breakdown

| Area | Illustrative metric/signal | What to detect |
|---|---|---|
| Producer outbox | `outbox_pending_count`, `outbox_oldest_pending_age_seconds` | Events unpublished beyond SLA |
| Claim/lease | `outbox_inflight_expired_lease_count` | Crashed workers, slow broker, or stalled dispatchers |
| Confirm | `outbox_confirm_ack_total`, `outbox_confirm_nack_total`, `outbox_confirm_unknown_total` | Publish results, retry/duplicate risk |
| Routing | `outbox_unroutable_total` | Bad exchange/binding/vhost despite broker confirm |
| Outbox cleanup | `outbox_confirmed_cleanup_eligible_count`, `outbox_cleanup_deleted_total` | Eligible backlog not yet pruned |
| Archive | `outbox_archive_lag_seconds`, `outbox_archive_verification_failed_total` | Rows blocked from cleanup due to unverified archival |
| Inbox | `inbox_duplicate_event_total`, `inbox_operation_duplicate_total` | Duplicates from RabbitMQ/replays |
| Collisions | `inbox_event_identity_conflict_total` | Event ID reused with differing payload |
| Retention | `inbox_cleanup_eligible_count`, `inbox_cleanup_deleted_total` | Purge job health |
| Holds | `retention_active_hold_count`, `retention_hold_oldest_age_seconds` | Unreviewed/stale holds |
| Policy | `replay_rejected_outside_horizon_total` | Stale events attempting replay |
| Database | Lock waits, dead tuples, autovacuum lag, WAL/replica lag | Cleanup operational overhead |
| RabbitMQ | Ready/Unacked, redeliveries, DLQ oldest age, quorum health | Broker holding stale copies likely to redeliver |

Metric names are **illustrative application instrumentation**, not guaranteed built-ins from RabbitMQ or Spring AMQP. Use low-cardinality labels (service, event type, tenant tier, or bounded shards); never put `eventId` into Prometheus labels.

### 16.2. SQL queries to inspect backlog by status

```sql
-- For LAB DBs or budgeted scheduled diagnostics.
SELECT status,
       COUNT(*) AS rows,
       MIN(created_at) AS oldest_created_at
FROM outbox_events
GROUP BY status
ORDER BY status;

SELECT COUNT(*) AS overdue_pending
FROM outbox_events
WHERE status = 'PENDING'
  AND created_at < clock_timestamp() - INTERVAL '15 minutes';

SELECT COUNT(*) AS expired_leases
FROM outbox_events
WHERE status = 'IN_FLIGHT'
  AND lease_expires_at < clock_timestamp();

SELECT COUNT(*) AS confirmed_ready_for_cleanup
FROM outbox_events
WHERE status = 'CONFIRMED'
  AND safe_delete_after < clock_timestamp()
  AND archived_at IS NOT NULL;
```

On tables with hundreds of millions of rows, frequent `COUNT(*)` and `GROUP BY` queries carry heavy cost; rely on cached rollups, index-friendly sampling, or exporters. Note that `confirmed_ready_for_cleanup` above **does not subtract retention holds**—never translate it directly into a DELETE.

### 16.3. SQL queries to inspect inbox/holds

```sql
SELECT COUNT(*) AS inbox_past_retention_date
FROM processed_inbox
WHERE safe_delete_after < clock_timestamp();

SELECT COUNT(*) AS active_inbox_holds
FROM inbox_retention_holds
WHERE released_at IS NULL;

SELECT tenant_id, consumer_name, event_id,
       safe_delete_after
FROM processed_inbox
WHERE safe_delete_after < clock_timestamp()
ORDER BY safe_delete_after
LIMIT 20;
```

Those 20 rows are **preliminary candidates** before evaluating holds and archival rules. When investigating a specific `eventId`, also check the operation ledger, DLQ/replay logs, and event sources rather than deleting based solely on `processed_at`.

### 16.4. Runbook: `PENDING` outbox row aged 60 days

1. Confirm whether the `PENDING` row still requires publication or was business-canceled with audit history.
2. Check exchange/routing key/vhost, producer identity, and queue bindings using mandatory returns and confirms.
3. Inspect broker alarms, queue leaders/quorum, publisher blocked/flow control, and network timeouts.
4. Inspect dispatcher claims/leases, retry counts, last errors, and DB update failures after confirms.
5. On lost publisher confirms, **retry the same `eventId`**; never invent a new event ID.
6. On invalid payloads, transition to **`QUARANTINED`** with a reason for schema/reconciliation repair—do not DELETE.
7. Only after valid confirmation should retention timestamps and archival run before considering cleanup.

**Never** run `DELETE WHERE created_at < ...` across the outbox to silence disk-space alarms. That permanently erases events for committed transactions.

### 16.5. Runbook: DLQ replay after dedup retention expired

1. Verify operator **replay authorization**, justification, and batch size.
2. Query inbox markers, operation ledgers/tombstones, and latest business states.
3. If the marker was already purged, **never** assume the event is new; check whether operation ledgers/guards safely cover acceptance.
4. If idempotency evidence is missing, route through **manual reconciliation** instead of direct redrive.
5. If eligible, place holds/extend retention **prior to republishing** (via the Section 11.4 transactional gate).
6. Publish in batches using confirms, mandatory returns, and rate limits while preserving original event/operation IDs for the same intent.
7. Monitor consumer duplicates/no-ops/real transitions, update the runbook, and release holds with approval.

If an event lost business validity (expired OTP, canceled order, refunded payment), retaining a dedup key **does not justify applying the replay**. Consumers still enforce business state/version/deadline checks.

### 16.6. Runbook: extending retention from 30 to 180 days

```text
Prepare:
  - inventory replay sources, active DLQs, partitions, backups
  - determine whether days 31..180 markers were already purged
  - freeze cleanup for the affected scope
  - assess disk/cost and privacy/legal impacts

Migrate:
  - extend safe_delete_after/holds on surviving rows
  - backfill tombstones/ledgers if needed
  - enforce replay approval and event-age checks

Verify:
  - dry-run cleanup ensuring newly extended rows stay untouched
  - test duplicate replays, verifying single business effect
  - re-enable cleanup and widen replay window in order
```

**Deleted history gaps** cannot be healed simply by updating surviving rows. Where markers are missing, reconcile against archives/operation ledgers or restrict replays for older windows.

### 16.7. When cleanup slows down consumers

Check transaction durations, autovacuum lag, index bloat, lock waits, WAL volume, replication lag, query plans, and disk I/O. Lower batch sizes/cadence, schedule off-peak, scale capacity cleanly, or adopt partitioning/archival after solving **global uniqueness**. Never temporarily drop unique inbox constraints for throughput—those constraints are your concurrency guard.

## 17. PostgreSQL + RabbitMQ lab: verifying retention invariants

### 17.1. Preparation

Run strictly inside an **isolated lab database/vhost** using synthetic payloads, zero live payments/tenants, and never deleting production rows. Use local PostgreSQL and this lesson's RabbitMQ Java/Spring AMQP setup alongside schemas from Sections 5, 11, and 12.

Prepare:

- A producer with a transactional outbox and dispatcher implementing confirms, returns, and lease tokens.
- A consumer with transactional inbox `(tenant,consumer,eventId)`, business updates, and post-commit ACKs.
- A lab DLQ/parking queue and an approved/hold-gated replay utility.
- Access to SQL inspection, RabbitMQ Management UI, and application metrics.
- Timestamps logged across event creation, publish, confirm, consumer commit, manual replay, and cleanup.

Never run crashes/kills, revoke permissions, drop partitions, or exhaust disk on shared brokers/DBs; simulate failure windows strictly in the isolated lab.

### 17.2. Test A — Duplicate within the retention window

1. Publish `evt-demo-1` with operation `demo-op-1`.
2. Consumer records inbox + business effect in one DB transaction, then ACKs.
3. Republish the same event with the **identical event ID, operation ID, and payload**.
4. Consumer hits the unique inbox key, checks the fingerprint, commits no-op, and ACKs.
5. Query business counters/states.

**Expected:** RabbitMQ may deliver twice, yet the business transition runs **once**. Inbox `safe_delete_after` does not shorten when a duplicate arrives.

### 17.3. Test B — Premature dedup deletion causes bugs

To demonstrate the risk safely without live payments, create a **synthetic counter table**:

```sql
CREATE TABLE IF NOT EXISTS retention_lab_counter (
    id TEXT PRIMARY KEY,
    applied_count INTEGER NOT NULL DEFAULT 0
);
INSERT INTO retention_lab_counter(id)
VALUES ('demo-counter')
ON CONFLICT (id) DO NOTHING;
```

In a **lab transaction**, when `INSERT processed_inbox` for `eventId=evt-demo-2` succeeds, run `UPDATE retention_lab_counter SET applied_count=applied_count+1` and COMMIT. Replay while the inbox row exists → zero increment.

Next, in the **isolated lab DB**, intentionally delete **only `evt-demo-2`'s marker** and replay the event:

```sql
-- DELIBERATELY WRONG FOR LAB DEMONSTRATION ONLY.
DELETE FROM processed_inbox
WHERE tenant_id='tenant-demo'
  AND consumer_name='retention-demo'
  AND event_id='evt-demo-2';
```

**Expected:** the consumer finds no marker; when the effect is non-idempotent addition **without another ledger/invariant**, the counter increments a second time. This proves **deleting dedup markers alters correctness semantics**, not merely disk usage.

### 17.4. Test C — Business operation ledger blocks replay after inbox purge

Repeat Test B using two keys:

```text
eventId=evt-demo-3
businessOperationId=reservation-demo-3
```

Keep the `(tenant,operationId)` business operation ledger row even after deleting the inbox marker. Replaying the old event succeeds in inserting a fresh inbox row, yet **the existing operation ledger entry** stops the counter from updating again.

**Expected:** counter stays unchanged. Verify operation type/aggregate/payload identity rather than trusting any colliding operation ID blindly. Note that for another consumer owning a separate side effect, this single ledger may **not suffice**, so document test scope carefully.

### 17.5. Test D — Overdue `PENDING` outbox row stays immune to cleanup

In the lab DB, seed an outbox row:

```text
status = PENDING
created_at = 120 days ago
published_confirmed_at = NULL
safe_delete_after = NULL
```

Run the Section 12 **cleanup dry-run**: the row is skipped because `status != CONFIRMED`. Start/repair the dispatcher and routing so the broker confirms delivery cleanly, and only then populate `published_confirmed_at` and `safe_delete_after`.

**Expected:** age raises alerts/lag metrics without deleting publish duties. Any job deleting purely on `created_at` fails this test.

### 17.6. Test E — Lost confirm, dispatcher retries same ID

1. Insert outbox event `evt-demo-4` and claim token A.
2. Simulate the broker accepting the publish while the dispatcher **fails to write `CONFIRMED`** to DB.
3. Let the lease expire; Worker B reclaims with token B.
4. Worker B republishes `eventId=evt-demo-4`.
5. Consumer receives one or both copies, applying the effect once via inbox/operation ledger.
6. Have Worker A try updating the outbox with stale token A.

**Expected:** Worker A's `UPDATE ... WHERE claim_token=A` modifies **0 rows**, never overwriting B's state. Business effect runs once even though two publishes hit the broker.

### 17.7. Test F — `CONFIRMED` yet unarchived

Seed a lab outbox row:

```text
status=CONFIRMED
published_confirmed_at != NULL
safe_delete_after < now()
archived_at = NULL
```

Under archival-gated cleanup, the row **is not** deleted. Only after the archive worker sets `archived_at` following verified durable storage does the row qualify for batched cleanup—absent retention holds.

**Expected:** broker confirmation and verified archival are **two independent proofs**, never interchangeable.

### 17.8. Test G — Holds protect inbox rows during replay

Open two sessions against the **lab DB**:

1. Session A: `BEGIN`, `SELECT ... FOR UPDATE` on the inbox row, extend `safe_delete_after`, insert hold.
2. Before A commits, Session B runs batched cleanup with `FOR UPDATE SKIP LOCKED`.
3. B **skips deleting** the row locked by A.
4. A commits; B reruns cleanup and continues skipping due to the active hold and extended delete timestamp.

**Expected:** replay approval finishes only after the hold and retention extension commit, before republishing. If the row was already purged beforehand, Session A sees **zero rows** and blocks standard replay.

### 17.9. Test H — Extending DLQ policy from 30 to 120 days

1. Seed synthetic dataset with 45-day inbox markers.
2. Propose a 120-day replay policy; **do not enable replay yet**.
3. Freeze scope cleanup, extend `safe_delete_after`, and/or backfill tombstones.
4. Dry-run cleanup to verify days 31–120 markers stay preserved.
5. Flag any already-purged gaps as requiring reconciliation rather than auto-replay.
6. Enable 120-day replay only after correctness verification.

**Expected:** replay capabilities widen **after** deduplication protections, never before.

### 17.10. Test I — Partitioning/drops and uniqueness

Stage `evt-demo-5` processed in **Month A**, then replay the identical event ID in **Month B**. When uniqueness lives only inside monthly partitions, inserts can pass without conflict. Validate a **global dedup-key registry** or unpartitioned operation ledger ensuring replays never duplicate effects.

**Expected:** test designs against **duplicates crossing retention/partition boundaries**, not merely bursts within a single day.

### 17.11. Result recording table

| Test | Target invariant |
|---|---|
| A | Duplicate inside retention → zero second business effect |
| B | Premature deletion without other guards → **reproduces duplicate effect risk** |
| C | Retained business operation ledger → blocks reapplication after inbox purge |
| D | Old `PENDING` → alerted, **never deleted** |
| E | Unknown confirm + stale lease → at-least-once publish, idempotent consumer |
| F | `CONFIRMED` without archive → ineligible for cleanup |
| G | Hold + row lock → cleanup cannot race ahead of replay |
| H | Extended replay horizon → dedup extended before enabling replay |
| I | Cross-partition duplicates → global uniqueness preserved |

**Learning criterion:** explain **why** each guard exists and what breaks if omitted. Measure not just draining Ready queues or deleted row counts, but also **business effect counts, publish confirmations, duplicate catches, and replay gate outcomes**.

## 18. Self-assessment and design exercises

### 18.1. Scenario questions with answers

**Q1.** The main RabbitMQ queue sets `x-message-ttl=7 days`. Is a 7-day inbox dedup TTL enough?

**A:** **Not necessarily.** Events can wait in the outbox prior to publish, sit longer in DLQs, be replayed by operators, or arrive from upstream backfills. Size the horizon across **all valid replay paths** and operation ledgers.

**Q2.** A consumer processed `evt-1` on day 1 with 30-day inbox retention. The DLQ allows replays up to day 90. What happens if replayed on day 60?

**A:** Without another guard, the inbox marker is gone and the consumer can apply the business effect twice. Remedies: extend dedup retention, keep tombstones/operation ledgers, or **block replays beyond the supported horizon**.

**Q3.** A Redis lock has a 30-second TTL, while the PostgreSQL transaction can take 50 seconds. Is that lock sufficient for long-term deduplication?

**A:** No. The lock can expire mid-transaction, letting a second worker execute concurrently; nor does it prove success post-commit. Use unique DB keys/transactional inboxes, plus leases/fencing for long steps.

**Q4.** A `PENDING` outbox row is 120 days old and cleanup wants to purge it to save disk. Is that safe?

**A:** No, as long as the event retains a publish obligation. `PENDING` means no valid broker confirm was recorded; overdue rows trigger alerts/repairs/compensation per contract—never age-based deletion.

**Q5.** `RabbitTemplate.send()` returns cleanly. Should the outbox immediately set `CONFIRMED`?

**A:** No. Require the matching **publisher confirm** and, where queue routing is required, **mandatory return handling**. Returning from `send` does not prove broker acceptance.

**Q6.** Publisher confirm ACK arrives yet the message triggers `basic.return(NO_ROUTE)`. Should cleanup remove the outbox row?

**A:** No. Confirms still fire alongside unroutable returns. Where delivery to a queue is mandatory, this is `UNROUTABLE`; keep the row, fix bindings/routing, and retry under control.

**Q7.** The broker accepted a publish, and the dispatcher died before writing `CONFIRMED`. What should the next worker do?

**A:** Reclaim after lease expiry and retry the **same event ID**, accepting possible duplicates. Downstream consumers rely on inbox/operation idempotency. Never drop the row without confirmed persistence.

**Q8.** Worker A holds token A, its lease expires, and B claims token B. When A's late confirm arrives, should A write `CONFIRMED`?

**A:** In this design, **no** once `claim_token` equals B. Guarded `UPDATE WHERE claim_token=A` matches 0 rows. Because the broker may have taken A's copy while B republishes, downstream idempotency absorbs the potential duplicate.

**Q9.** Once outbox reaches `CONFIRMED`, can you assume Consumer B committed its database?

**A:** No. Publisher confirms and consumer ACKs are independent. Use completion events, business state queries, or reconciliation to confirm downstream outcomes.

**Q10.** Why can `SKIP LOCKED` scale outbox dispatch yet break per-order ordering?

**A:** Dispatcher B can skip locked version 1 and claim/publish version 2 first. Enforce per-aggregate/version serialization blocking newer versions until earlier ones confirm.

**Q11.** `processed_inbox` is partitioned monthly by `processed_at` with unique `eventId` per partition. Does this protect against cross-month duplicates?

**A:** Not automatically. PostgreSQL parent unique keys must include partition keys; per-month constraints do not stop the same event ID reappearing next month. Use an unpartitioned key table, hash partitioning on identity, or business cutoffs/ledgers.

**Q12.** An inbox row is past `safe_delete_after` yet has an active hold (`released_at=NULL`). Can cleanup delete it?

**A:** No. Eligibility requires **zero active holds**. Even after hold release, still verify retention timestamps and archive/operation ledger checks.

**Q13.** An operator replays an event first and inserts a retention hold second. Is there a race?

**A:** Yes. Cleanup can delete the marker between the two steps. Lock/insert the hold and extend retention before publishing, coordinated on the inbox row or via a barrier. If missing, disallow normal replay.

**Q14.** An outbox `CONFIRMED` row passed its cleanup timestamp, yet archival is unverified. Can it be deleted?

**A:** Under this lesson's archival-gated policy, **no**. Delete only after `archived_at` records verified persistence and zero holds apply. Without an archival requirement, govern cleanup via another approved explicit policy.

**Q15.** `PaymentCaptured` dropped out of the inbox 1 year ago, yet the operation ledger retains `payop-501`. What should happen on replay?

**A:** Query the operation ledger, verify tenant, aggregate, type, amount/currency/provider reference, and prior outcome, then treat as **duplicate/no-op** if intents match. Reconcile if evidence is incomplete; never charge or mutate twice.

**Q16.** Because payload hashes replaced raw bodies, can inbox rows stay forever as non-PII?

**A:** No. Event IDs, operation IDs, and hashes may still link back to individuals. Classify retention and privacy by actual data sensitivity, re-identification risk, access controls, and legal rules.

**Q17.** Why can deleting 10 million inbox rows in one `DELETE` degrade the server?

**A:** Heavy WAL, MVCC dead tuples, index bloat, locks, replication lag, and autovacuum pressure. Use bounded batches, track I/O/latency, and drop partitions only after verifying global uniqueness, holds, and retention.

**Q18.** A message is delivered three times while the business DB commits once. Is that necessarily a system bug?

**A:** No. RabbitMQ redelivers after lost ACKs and publishers resend on lost confirms. The objective is **idempotent business effects**, not zero broker redeliveries.

### 18.2. Design exercise: an ordering platform with two replay windows

An e-commerce system uses:

```json
{
  "eventId": "evt-order-784",
  "operationId": "payment-op-784",
  "tenantId": "tenant-shop",
  "aggregateId": "ORD-784",
  "aggregateVersion": 4,
  "eventType": "PaymentCaptured"
}
```

Assumptions:

- Producer holds `PENDING` outbox rows during RabbitMQ outages with no hard age-based deletion.
- Main RabbitMQ queue can back up for up to 3 days.
- Consumers retry up to 2 days before dead-lettering to a terminal DLQ.
- Terminal DLQ allows manual replays for 60 days after dead-lettering.
- Payment operation ledger must outlive inboxes for accounting rules.
- SRE wants hourly batched inbox/outbox cleanup of 500 rows.
- Product wants to extend DLQ replay from 60 to 180 days after 6 months in production.

**Design tasks:**

1. Define the replay horizon and inbox `safe_delete_after`, noting clock references and safety margins.
2. Specify cleanup criteria for `CONFIRMED` outbox rows and explain why 200-day-old `PENDING` rows stay kept.
3. Design `claim_token` and leases so late confirms do not make two dispatchers overwrite each other.
4. Identify where `eventId` uniqueness vs. `operationId` uniqueness applies.
5. Design a hold-gated, rate-limited manual replay flow and fallback if markers were already purged.
6. Propose archival, PII protection, and global uniqueness alongside time-based PostgreSQL partitioning.
7. Define dashboards/alerts surfacing backlogs, unknown confirms, holds, and out-of-horizon replays.

**Solution guidance:** payments require a durable business operation ledger; producer outboxes hold rows until valid confirm; consumer inboxes catch event-level duplicates; allowing 60-day replays **post-DLQ arrival** means accounting for pre-DLQ queue/retry delays rather than counting 60 days solely from creation. Extending to 180 days requires **extending dedup protections first**, auditing already purged intervals, and reconciling gaps via the operation ledger.

### 18.3. Code review exercise: spot three retention bugs

```java
// INTENTIONALLY FLAWED — for discussion only:
void publishAndForget(OutboxRow row) {
    rabbitTemplate.convertAndSend(
        row.exchange(), row.key(), row.payload()
    );
    outboxRepository.deleteById(row.id()); // A
}

void process(Event e) {
    if (!redis.setIfAbsent(e.eventId(), "1", 30)) {
        return;
    }
    businessRepository.apply(e);           // B
}

void nightlyCleanup() {
    inboxRepository.deleteOlderThanDays(7);  // C
}
```

**Bugs identified:**

- **A:** deletes outbox before receiving publisher confirms/returns and without reliable confirmation of broker receipt.
- **B:** 30-second (presumed) Redis TTL lock does not share a transaction with the business repository; crashes or expiry can drop or duplicate effects.
- **C:** hard 7-day inbox purge ignores replay horizons, holds, operation ledgers, and manual replay windows.

**Fix:** adopt outbox states/leases/confirms, transactional inboxes plus unique business operation ledgers, `safe_delete_after`, hold-gated cleanup, and audits—never attempt to patch A/B/C by bumping timeouts or consumer concurrency.

## 19. Production checklist, references, and conclusion

### 19.1. Scope and retention contract checklist

- [ ] **Event IDs**, **business operation IDs**, consumer scopes, and tenant scopes are clearly defined.
- [ ] Inbox markers commit with business updates; distributed lock TTLs are never confused with processed markers.
- [ ] Explicit replay horizons cover producer retries, broker backlogs, consumer retries, DLQ redrives, manual backfills, and stream offsets.
- [ ] Sequential paths sum delays properly; independent paths take conservative maxima plus safety margins.
- [ ] Policy computes absolute `safe_delete_after` or equivalent guards rather than `processed_at < now()-N`.
- [ ] For unbounded replays, a **long-lived business tombstone/operation ledger** exists, or out-of-horizon replays are rejected/reconciled.
- [ ] Inbox retention stays distinct from operation ledger retention; never wipe both while operations can still return.
- [ ] Payload conflict checks, tenant authorization, and replay permissions prevent treating conflicting ID reuse as valid duplicates.
- [ ] Replay window expansions ship **after extending dedup/tombstones**, never before.

### 19.2. Transactional outbox checklist

- [ ] Business updates and `INSERT outbox` occur **inside the same DB transaction**.
- [ ] Every event preserves a stable `eventId` across confirm timeouts and republishes.
- [ ] `PENDING`, `IN_FLIGHT`, `CONFIRMED`, and `QUARANTINED` carry clear meanings and runbooks.
- [ ] Short claim transactions use `FOR UPDATE SKIP LOCKED`, leases/claim tokens, and bounded batches.
- [ ] DB row locks/transactions never stay open while waiting on RabbitMQ publish confirms.
- [ ] Publishers enable correlated confirms and mandatory returns where queue routing is required.
- [ ] `CONFIRMED` commits only after matching confirm ACK, **no return**, and valid claim-token match.
- [ ] Publisher timeouts/disconnects enter `UNKNOWN` for backoff retries with the same event ID and idempotent downstream.
- [ ] `PENDING`, `IN_FLIGHT`, and `QUARANTINED` rows are never deleted by `created_at` without formal cancellation/transition.
- [ ] `CONFIRMED` outbox rows purge only after `safe_delete_after`, zero active holds, and verified archival if required.
- [ ] Per-aggregate ordering is protected when multiple dispatchers run `SKIP LOCKED`.

### 19.3. Safe data cleanup checklist

- [ ] Cleanup implements **dry-runs, batch limits, rate caps, pause switches, metrics, audits, and recovery plans**.
- [ ] Inbox cleanup respects retention timestamps, active holds, and stale-event replay rules.
- [ ] Manual redrive registers retention holds / extends `safe_delete_after` **before publishing**, synchronized on inbox row locks or barriers.
- [ ] Missing markers block standard replay or escalate to operation-ledger reconciliation.
- [ ] Partitioning respects PostgreSQL unique/partition-key rules without breaking cross-time uniqueness.
- [ ] Partitions containing `PENDING`, `UNKNOWN`, active holds, or non-eligible rows are never dropped.
- [ ] Autovacuum, WAL, replication lag, dead tuples, and index bloat are monitored after cleanup batches.
- [ ] Archival verifies integrity, encryption, access control, retention, and restore tests.
- [ ] Raw payloads, logs, backups, DLQs, and downstream stores manage independent erasures; hot-DB deletes are not global erasures.
- [ ] HMACs/hashes/event IDs are classified accurately for sensitivity, with rotation/migration plans for tokenized keys.

### 19.4. RabbitMQ testing and operations checklist

- [ ] Tested unknown publisher confirms, dispatcher crashes pre/post confirm, expired leases, and stale claim tokens.
- [ ] Tested duplicates inside retention, duplicates post-cleanup, and scope limits of operation-ledger protection.
- [ ] Tested aged `PENDING` outbox immunity to cleanup and unarchived `CONFIRMED` retention.
- [ ] Tested manual replay holds racing cleanup and widening replay horizons cleanly.
- [ ] Tested duplicate event IDs across partition/month boundaries and conflicting payload detection.
- [ ] Built dashboards covering producer outbox, consumer inbox, RabbitMQ Ready/Unacked/DLQ/Redeliveries, broker alarms, and quorum health.
- [ ] Avoided conflating RabbitMQ message TTL, `x-expires`, or stream retention with DB dedup/ledger retention.
- [ ] Maintained dedicated runbooks for overdue pending outboxes, unknown confirms, out-of-horizon DLQ replays, and legal holds.
- [ ] Completed security reviews for tenants, broker vhost permissions, DB roles, PII masking, secret storage, and redrive approvals.

### 19.5. Official documentation and verification sources

Links below cover verification against your exact **RabbitMQ, Spring AMQP, and PostgreSQL versions**:

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirm ACKs/NACKs, mandatory returns, consumer ACKs, and redelivery windows.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network faults, publisher retransmissions, and consumer idempotency needs.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publisher confirm strategies and publish-side protection.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL, queue expiration, per-queue scope, and DLX interactions.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing, rejected/expired messages, safety, and DLX loops.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, redelivery, delivery limits, and at-least-once dead-lettering.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): append-only logs, offsets, and segment retention via `max-age`/`max-length-bytes`.
- [Spring AMQP — RabbitTemplate / Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, mandatory returns, confirm futures, and callbacks.
- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): transactional listeners/containers and DB/broker boundaries.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): `@Transactional`, propagation, rollback, and boundaries.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): unique conflict handling for inbox/operation IDs.
- [PostgreSQL — SELECT locking](https://www.postgresql.org/docs/current/sql-select.html): `FOR UPDATE SKIP LOCKED` for batched claims and cleanup.
- [PostgreSQL — DELETE](https://www.postgresql.org/docs/current/sql-delete.html): `DELETE ... USING ... RETURNING` and batched CTEs.
- [PostgreSQL — Table Partitioning](https://www.postgresql.org/docs/current/ddl-partitioning.html): unique/primary key rules requiring partition keys.
- [PostgreSQL — Routine Vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html): MVCC dead tuples, autovacuum, space reclamation, and bloat.

RabbitMQ defines no universal retention period for inboxes or outboxes. It is an **application-level contract** shaped by publishing, retries, redrives, business idempotency, archival, and audit duties. SQL and code snippets here illustrate technical mechanics on **lab databases/vhosts**; review schemas, rollouts/migrations, load behavior, security, and failure handling prior to production deployment.

### 19.6. Decision flow summary

```mermaid
flowchart TD
    A["Event COMMITTED alongside business state?"] --> B[("Outbox PENDING")]
    B --> C["Dispatcher claims with lease/token"]
    C --> D{"Broker confirm ACK<br/>and no mandatory return?"}
    D -->|No/UNKNOWN| E["Keep outbox, retry same eventId with backoff"]
    E --> C
    D -->|Yes| F[("Outbox CONFIRMED")]
    F --> G{"Past safe_delete_after?<br/>No holds? Archive verified?"}
    G -->|No| H["Keep retaining / monitor"]
    G -->|Yes| I["Batch cleanup confirmed rows"]
    B -.-> R["RabbitMQ delivery, redelivery, DLQ replay"]
    R --> J["Consumer transactional inbox + business ledger"]
    J --> K{"Inside replay horizon or held?"}
    K -->|Yes| L["Retain dedup key/tombstone"]
    K -->|"No, alternative guard exists"| M["Eligible for batched inbox cleanup"]
```

### 19.7. Conclusion

**Dedup markers must never be purged merely for being “old”, and outbox rows must never be deleted merely for being “sent”.** In RabbitMQ, deliveries repeat due to lost publisher confirms, lost consumer ACKs, retries/DLX, quorum failovers, or operator redrives. Inbox retention must align with the **permitted replay horizon** and recurring business operations.

On the **producer outbox**, retain `PENDING/UNKNOWN` rows until broker confirm acceptance or an audited terminal workflow state; prune `CONFIRMED` rows only after retention, holds, and archival checks clear. On the **consumer inbox**, commit dedup markers with business effects, maintain a **business operation ledger/tombstone** where side effects require protection longer than raw event history, and synchronize manual replays with cleanup.

Combined with **unique constraints, publisher confirms/returns, manual or Spring post-commit consumer ACKs, idempotency, bounded retries, retention holds, safe batched cleanup, and observability**, RabbitMQ/Java/Spring AMQP applications can control long-term storage growth **without trading away business consistency just to shrink database row counts**.

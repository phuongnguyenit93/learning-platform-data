# Idempotent Consumers and Handling Duplicate Messages on Alibaba Cloud

## 1. Context, Objectives, and Scope

In the **Messaging and Event Processing** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, a Spring Boot application can emit events from RDS/PolarDB/OceanBase through **ApsaraMQ for RocketMQ, ApsaraMQ for Kafka, Simple Message Queue (formerly MNS), or EventBridge** to trigger consumers running on **ACK, ECS, or Function Compute**. These queues decouple services, cut synchronous latency, and absorb transient faults—at the cost that **the same event can arrive multiple times**.

Suppose payment for order `ORD-1001` is confirmed once, yet the `PaymentCaptured` event is delivered twice. If a consumer blindly adds 100 loyalty points per delivery, the buyer earns **200 points**. If it sends emails repeatedly, the customer receives duplicate messages. If it writes extra ledger entries or triggers a PSP refund twice, damage is far worse.

An **idempotent consumer** is designed so reprocessing an event **causes zero unintended additional business side effects**, verified even when:
- An ACK is lost after the database commits.
- A consumer is killed, restarts, or rebalances mid-flight.
- The broker redelivers per retry policy.
- A producer retries after a timeout or emits the same business event twice.
- An operator replays from a DLQ or rewinds offsets.
- Two consumer instances process the same key concurrently.

After completing this lesson, you will be able to:
1. Distinguish **at-most-once, at-least-once, and exactly-once** alongside each service's guarantee boundary.
2. Select **event identity / idempotency keys** from business semantics, distinct from broker Message IDs, Kafka offsets, and MNS `ReceiptHandle`s.
3. Design a **dedup ledger / inbox table** with unique constraints sharing **one DB transaction** with business mutations.
4. Execute the proper sequence: **receive → validate → commit business+dedup → ACK**.
5. Eliminate **SELECT-then-INSERT** race conditions and handle concurrent workers and ambiguous commit outcomes.
6. Combine **transactional outboxes, inboxes, and optimistic concurrency/versioning** when consumers emit downstream events.
7. Protect external side effects (email, SMS, payments, webhooks) using idempotency and state machines.
8. Configure retries, visibility timeouts, offsets, and DLQs across RocketMQ, Kafka, SMQ/MNS, EventBridge, and Function Compute.
9. Design fault-injection tests, replay verification, metrics, and runbooks.
10. Evaluate storage, TTL, cost, and access-control trade-offs for idempotency key persistence.

**Version scope:** Documentation references reflect Alibaba Cloud docs through **2026-11-29**. RocketMQ **4.x and 5.x** differ in SDKs, message types, and retry semantics; Kafka client configs, MNS queue options, EventBridge streams/rules, and Function Compute invocation modes likewise vary. Numerical examples are **hypothetical sandbox assumptions**, not universal SLAs or limits across every region and edition.

## 2. Idempotency Is a Property of Side Effects, Not Function Invocation Count

Mathematically, applying handler `T` to state `S`:

\[
T(T(S, m), m)=T(S, m)
\]

Reprocessing **the same message `m`** yields the exact same final state as processing it once within the defined business invariant.

Examples:
- **Naturally easier to make idempotent:** `SET order.status = 'PAID'` guarded by matching `payment_id`; `UPSERT` by unique ID and monotonic version.
- **Not idempotent by default:** `balance = balance + 100`; `INSERT` a ledger row with a freshly generated random ID; sending an email/SMS on every callback.
- **More dangerous than it looks:** "if not already PAID, update DB and send email" is not atomic between the database and the email provider.

### 2.1. Three Layers of Idempotency

| Layer | Meaning | Example |
|---|---|---|
| **Transport** | Same record may be redelivered | Broker retries, Kafka replay, MNS visibility |
| **Application processing** | Consumer distinguishes processed vs. unseen events | Unique key in `processed_events` |
| **Business side effect** | Operation executes only once per valid business intent | One loyalty award per `payment_id`, one refund per `refund_id` |

A Redis key can shed duplicate work, yet if Redis evicts keys or updates diverge from RDS transactions, it cannot prove **effectively-once business effects**.

### 2.2. Idempotency Never Means Skipping All Events with the Same `orderId`

A single order may emit:
- `OrderCreated`
- `PaymentCaptured`
- `ItemPacked`
- `Shipped`
- `Delivered`
- `Refunded`

Using **`orderId` alone** as the dedup key for *all* events drops valid lifecycle transitions! Distinguish **event ID** (each discrete event), **entity ID** (`orderId`), and **operation ID** (`paymentId`/`refundId`).

## 3. Sources of Duplicate Messages in Distributed Systems

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    participant DB as Business database
    P->>B: Publish PaymentCaptured(eventId=e-01)
    B-->>P: ACK publish
    B->>C: Deliver e-01
    C->>DB: Commit loyalty points + processed(e-01)
    DB-->>C: COMMIT OK
    C--xB: Consumption ACK lost
    B->>C: Redeliver e-01
    C->>DB: Check/write dedup ledger; detect already processed
    C-->>B: ACK duplicate safely
~~~

**Two deliveries from the broker do not prove a producer bug.** Processing can commit cleanly in the database while the return ACK drops in flight.

### 3.1. Common Duplicate Failure Windows

| Failure point | Outcome | Redelivery possible? |
|---|---|---|
| Publish times out after broker stored record | Producer retries, creating two broker messages | Yes |
| Consumer receives then crashes pre-processing | Zero DB effect; broker retries | Yes |
| Consumer commits DB then crashes before ACK | Effect committed; broker retries | Yes |
| ACK sent, dropped on network | Broker never learns of completion | Yes |
| Kafka rebalance before offset commit | Next consumer reads partition from earlier offset | Yes |
| SMQ visibility timeout expires mid-job | Second worker receives same message concurrently | Yes, even in parallel |
| EventBridge target errors / times out | Retried per rule/stream policy | Yes |
| Function Compute async invocation fails | Function re-invoked per mode/policy | Yes |
| Operator resets offsets / replays DLQ | Older records redelivered | Yes |
| Producer repeats operation under a new `eventId` | Two distinct IDs carry one business operation | Event-ID dedup alone insufficient |

### 3.2. Distinguish Two Classes of Duplicates

**Transport duplicates:** The same `eventId`/broker message is delivered repeatedly; event-identity inbox tables catch these cleanly.

**Business duplicates:** Two messages carry **different `eventId`s** for the same **payment capture, refund, or business intent** due to flawed upstream retries. Blocking these requires **business uniqueness** (`payment_id`, `refund_id`, `order_transition_id`, API idempotency keys)—never just checking `eventId`.

### 3.3. Never "ACK Upfront" to Avoid Duplicates

ACKing before committing business transactions risks crashing mid-work and **permanently losing business state**. Prefer **at-least-once delivery + idempotent side effects** over trading data loss for duplicate avoidance.

## 4. Delivery Semantics and Exactly-Once Boundaries

| Semantics | Summary | Risk | Usage |
|---|---|---|---|
| **At-most-once** | Delivers zero or one time | Crashes drop data | Low-value telemetry |
| **At-least-once** | Retries until confirmed within system limits | Can deliver repeatedly | Standard for business queues + idempotent consumers |
| **Scoped exactly-once** | Execution occurs once inside supported broker/processor boundaries | Never covers external DBs/APIs automatically | Use with explicit invariants and configs |
| **Effectively-once business effect** | Zero duplicate entries/charges/points per business operation | Must be engineered in app/DB/provider layers | Goal of this lesson |

ApsaraMQ for RocketMQ explicitly documents **at-least-once delivery without guaranteeing zero duplicates**; Kafka consumers likewise redeliver after uncommitted crashes. Kafka transactions or Flink exactly-once checkpoints govern **Kafka-to-Kafka / stream state**, **never automatically making external emails, PostgreSQL, RDS, or payment HTTP APIs idempotent**.

### 4.1. "Exactly-Once Delivery" ≠ "Exactly-Once Side Effect"

Practical goal:

\[
\#(\text{business effect for operation }k)\leq1
\]

Critical operations also require **liveness** (absent permanent errors, the effect eventually applies) plus recovery runbooks. Checking `<= 1` stops duplicates without proving messages cannot drop into DLQs or get stuck.

### 4.2. Scope-Bound Guarantees

- Kafka idempotent producers curb broker-protocol duplicates from producer retries, yet **never** prevent consumers from double-writing RDS.
- RocketMQ transactional messages align **producer** publishing with local TXs, yet consumers still face retries and redeliveries.
- Function Compute async `TaskID` blocks **duplicate task submissions** within supported Task Mode, not external DB/API effects.
- Ordered/FIFO streams govern delivery **ordering** per group/partition, never eliminating redelivery.

## 5. Which Alibaba Cloud Services Can Redeliver?

| Service | Delivery / ACK model | Duplicate triggers | Config settings to inspect |
|---|---|---|---|
| **ApsaraMQ for RocketMQ 5.x** | `ConsumeResult` / `ack` via Push or SimpleConsumer | Processing failures, timeouts, lost ACKs, send retries | Message key, consumer group, retry policy, DLQ, `MessageGroup` |
| **ApsaraMQ for Kafka** | Per-partition group offset commits | Pre-commit crash/rebalance, producer retries, offset resets | `enable.auto.commit`, `commitSync`, `max.poll.interval.ms`, `group.id` |
| **Simple Message Queue (SMQ/MNS)** | Receive → invisible → `DeleteMessage(ReceiptHandle)` | Visibility expiry, pre-delete crash, delete errors | `VisibilityTimeout`, `ChangeMessageVisibility`, receive count, DLQ |
| **EventBridge** | Rule/stream delivery to targets | Target timeouts/errors, redrives | Source+ID, rule/stream retry policy, DLQ |
| **Function Compute** | Sync / async / Task Mode invocations | Async retries, repeated triggers, submission retries | Invocation mode, retries, `TaskID`, destinations |
| **DTS / CDC triggers** | Change stream per connector | Checkpoints / reconnect replays | Log positions, primary keys, sequence numbers |
| **MNS → FC / MQ → FC** | Two chained delivery/invocation layers | Both trigger source and FC retry independently | End-to-end idempotency in function + sink |

Never assume identical retry caps across products. RocketMQ 4.x and 5.x differ across ordered/concurrent modes; EventBridge **event streams** follow different retry policies than individual **event rule targets**.

## 6. Design the Message Envelope at the Producer

Idempotency starts with **stable business identifiers**. Example contract:

~~~json
{
  "eventId": "evt-pay-90001-captured-v1",
  "eventType": "payment.captured",
  "eventVersion": 1,
  "source": "payments-service",
  "tenantId": "merchant-test-01",
  "aggregateType": "payment",
  "aggregateId": "payment-90001",
  "aggregateVersion": 7,
  "occurredAt": "2026-11-29T04:00:00Z",
  "correlationId": "checkout-demo-123",
  "data": {
    "paymentId": "payment-90001",
    "orderId": "order-1001",
    "amountMinor": 125000,
    "currency": "VND"
  }
}
~~~

This is an **illustrative contract**, not a mandatory RocketMQ/MNS/Kafka schema. Omit raw card data, passwords, payment tokens, and unneeded PII.

### 6.1. Field Semantics

- **`eventId`:** unique identifier preserved verbatim across retries of the *same event*; never generate fresh UUIDs per retry.
- **`eventType`:** classifies event meaning and business effect scope.
- **`source`:** emitting service, avoiding `eventId` collisions across producers.
- **`tenantId`:** multi-tenant isolation boundary for auth/authz.
- **`aggregateId`:** primary entity identifier, distinct from `eventId`.
- **`aggregateVersion`:** guards against out-of-order replays and enables monotonic updates.
- **`correlationId`:** distributed trace ID—**not a dedup key**.
- **`occurredAt`:** business timestamp—never a dedup key due to timestamp ties.
- **`data`:** minimal payload needed by consumers, typed and validated by `eventVersion`.

### 6.2. CloudEvents in EventBridge

EventBridge uses CloudEvents, requiring **`source + id`** to uniquely identify distinct events so consumers can catch transport duplicates. Sharing the same `id` across two valid business events from one `source` causes false drops:

~~~json
{
  "specversion": "1.0",
  "id": "evt-pay-90001-captured-v1",
  "source": "payments-service",
  "type": "payment.captured",
  "time": "2026-11-29T04:00:00Z",
  "data": {
    "paymentId": "payment-90001",
    "orderId": "order-1001"
  }
}
~~~

When EventBridge ingests Alibaba Cloud service events carrying pre-assigned `id`s, confirm **`id` stays unchanged across retries and transformations**; never mint `id` from consumer arrival time.

## 7. Selecting Consumer-Scoped Idempotency Keys

General composite key design:

\[
K=(\text{consumer namespace},\text{event source},\text{event ID})
\]

Example:
- Consumer namespace = **`loyalty-points-v2`**.
- Event source = **`payments-service`**.
- Event ID = **`evt-pay-90001-captured-v1`**.

**Why include consumer namespace?** Distinct microservices (e.g., email vs. loyalty) must *both* process `PaymentCaptured`. Sharing one dedup table keyed solely on `eventId` lets loyalty block email from running!

### 7.1. Frequently Misused Keys

| Candidate key | Suitable for dedup? | Reason |
|---|---|---|
| Broker-generated Message ID | Only when docs guarantee stability over that exact retry path | Producer resends mint new broker Message IDs for the same business fact |
| Kafka `(topic, partition, offset)` | Blocks reprocessing the same **record** in one group/pipeline | Fails when two offsets carry duplicate business retries |
| MNS `ReceiptHandle` | **No** | Mints a fresh handle on every receive and expires |
| `Correlation ID` | Usually no | Multiple distinct events share one checkout flow |
| `orderId` | Not across all event types | One order undergoes multiple valid state transitions |
| `paymentId + operationType` | Highly effective for matching invariants | Enforces one `PaymentCaptured` or `RefundIssued` in scope |
| `eventId + source + consumer` | Solid for transport replays | Pair with business uniqueness in case producers mint duplicate `eventId`s |
| Payload hash | Insufficient alone | Legitimate separate events can match hashes; risk of PII inference |
| Timestamp | **No** | Collides easily; vulnerable to clock drift and precision bounds |

### 7.2. Separate Event Keys from Business Keys

A customer might legitimately pay an order twice if the first payment refunded, yet one **specific `paymentId`** may award loyalty points only once:

- **Event dedup key:** `(loyalty-consumer, payment-service, event-0001)`.
- **Business uniqueness:** `(tenant_id, payment_id, reward_type)`.

Even if upstream emits **`event-0002`** referencing the same `payment_id`, the business unique constraint blocks double awards.

### 7.3. Explicitly Specify `eventId` Scope

Migrations can collide IDs between old and new topics; service restarts can reset naive sequence counters. Document explicitly:
- Which system assigns `eventId`?
- Is it unique per account, tenant, topic, source, or globally?
- Can IDs recycle after retention expires?
- When schema/`eventType` changes, does the same business fact reuse or bump the ID?
- Does DLQ replay preserve the original `eventId`?

Without clear identity contracts, even perfect SQL dedup tables filter inaccurately.

## 8. ACKs and Commits Must Follow Business Database Commits

Recommended pattern when DB mutations participate in one local transaction:

~~~mermaid
flowchart TD
    RECEIVE["Receive message m"] --> VALID["Parse, authenticate, validate schema"]
    VALID --> TX["BEGIN DB transaction"]
    TX --> CLAIM["INSERT processed_events unique key"]
    CLAIM --> UNIQUE{"Key exists?"}
    UNIQUE -->|Yes| ROLLOP["Skip re-applying business effect"]
    UNIQUE -->|No| ACT["Business INSERT/UPDATE + outbox in same TX"]
    ACT --> COMMIT["COMMIT DB transaction"]
    ROLLOP --> COMMIT
    COMMIT --> ACK["ACK broker / DeleteMessage / commit offset"]
    COMMIT -. "Commit/DB failure" .-> FAIL["Withhold ACK; let broker retry"]
    ACK --> END["Done"]
~~~

**Canonical order:** **receive → validate → transaction (dedup + business effects) → commit → ACK**.

### 8.1. Failure Windows

| Crash point | DB effect committed? | Broker ACKed? | Desired outcome |
|---|---|---|---|
| Before `BEGIN` | No | No | Retry executes cleanly on first run |
| After dedup insert, pre-update, uncommitted | No (TX rolls back) | No | Retry executes cleanly |
| After business update, before `COMMIT` | No (TX rolls back) | No | Retry executes cleanly |
| Right after `COMMIT`, before ACK | Applied once | No | Retry caught by unique key, then ACKed |
| ACK dropped on network | Applied once | Unrecorded | Retry caught by dedupe, then ACKed |
| Concurrent duplicate hits 2 workers | One TX wins unique insert | Uncertain | Losing worker skips side effect |
| `COMMIT` outcome uncertain due to timeout | Maybe applied | No | Retry checks business key/ledger |
| Consumer ACKs before `COMMIT` then crashes | No | Yes | **Lost side effect** (design bug) |

Prerequisite: **dedup row and business mutation must share the same database / transaction manager** (or proven atomic boundary). Splitting dedup in Redis from updates in RDS voids these guarantees.

### 8.2. Why Never ACK First?

~~~text
receive event
ACK broker       <-- removes message from broker retry path
update balance   <-- crashes / times out
~~~

ACKing upfront converts transient errors into **silent lost updates**. Never build "idempotency" by downgrading at-least-once delivery to at-most-once loss.

### 8.3. Bounding "Withhold ACK" Retries

When transient DB faults occur, brokers retry within limits; for permanent errors (broken schema, missing entity, denied ACL), withholding ACKs forever creates **poison messages**. Classify permanent vs. transient faults, apply backoff, and route to DLQ/quarantine rather than returning fake ACKs just to clear queues.

## 9. Race Condition: `SELECT` Before `INSERT` Fails Under Concurrency

Common flawed code:

~~~text
if NOT EXISTS (select event_id from processed_events):
    update balance += 100
    insert into processed_events(event_id)
ack()
~~~

With two concurrent workers:

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant DB as RDS
    A->>DB: SELECT event_id -> not found
    B->>DB: SELECT event_id -> not found
    A->>DB: UPDATE points += 100
    B->>DB: UPDATE points += 100
    A->>DB: INSERT processed_events
    B->>DB: INSERT processed_events (duplicate?)
~~~

Even with a `UNIQUE` index on the ledger, if `UPDATE` commits in a separate transaction or errors get swallowed, **points add twice**. "Check then act" breaks under concurrency without atomic claiming constraints.

### 9.1. Necessary Conditions

- Unique constraint covering **consumer namespace + event source + `eventId`**.
- Claim and business mutation execute in **one database transaction**.
- Duplicate conflicts skip **all business mutations**.
- Once committed cleanly, ACK duplicates normally.
- If duplicate `eventId` carries altered payload semantics, log alerts, quarantine, or reject per policy—never silently treat tampering or producer bugs as valid replays.

### 9.2. Never Treat Read-Before-Write as Authoritative

Pre-reads can optimize telemetry, yet **final arbitration belongs to the unique constraint and DB transaction**. Standalone Redis `SETNX` locks act solely as optimizations when loss/duplication from Redis/DB divergence is unacceptable.

## 10. `processed_events` / Inbox Ledger in RDS PostgreSQL

Sandbox **RDS PostgreSQL** example showing atomic transactions (MySQL upsert/constraint syntax differs—never copy PostgreSQL `ON CONFLICT` verbatim to MySQL or Hologres):

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(128) NOT NULL,
    event_source  VARCHAR(128) NOT NULL,
    event_id      VARCHAR(256) NOT NULL,
    event_type    VARCHAR(128) NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_source, event_id)
);

CREATE INDEX idx_processed_events_time
ON processed_events (processed_at);

CREATE TABLE orders (
    order_id VARCHAR(80) PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    payment_id VARCHAR(80),
    status VARCHAR(30) NOT NULL,
    amount_minor BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE loyalty_awards (
    tenant_id VARCHAR(80) NOT NULL,
    payment_id VARCHAR(80) NOT NULL,
    reward_type VARCHAR(40) NOT NULL,
    points INT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, payment_id, reward_type)
);
~~~

**Note:** tables above **exclude PII and credentials**. Production systems may require partitioning, tenant isolation, auditing, retention, and custom primary keys; omit raw event bodies from `processed_events` unless needed.

### 10.1. Atomic Claim with `ON CONFLICT DO NOTHING`

~~~sql
-- Execute inside the business transaction on RDS PostgreSQL.
INSERT INTO processed_events (
    consumer_name, event_source, event_id, event_type
) VALUES (
    'loyalty-consumer', 'payments-service',
    'evt-pay-90001-captured-v1', 'payment.captured'
)
ON CONFLICT (consumer_name, event_source, event_id)
DO NOTHING
RETURNING event_id;
~~~

- **1 row returned:** this transaction won the claim.
- **0 rows returned:** key already claimed; skip business effects and ACK after transaction completes cleanly.
- Concurrent inserts on the same key serialize at the DB unique index—both cannot win.
- **Never commit `INSERT processed_events` separately ahead of the business mutation transaction.**

### 10.2. Atomic Business Uniqueness Blocking Business Duplicates

~~~sql
INSERT INTO loyalty_awards (
    tenant_id, payment_id, reward_type, points
) VALUES (
    'merchant-test-01', 'payment-90001', 'capture_bonus', 100
)
ON CONFLICT (tenant_id, payment_id, reward_type)
DO NOTHING
RETURNING payment_id;
~~~

Even if **two different `eventId`s** target the same payment, the business unique constraint caps awards at one. Distinguish legitimate duplicate notifications from upstream contract bugs (e.g., matching ID with altered amount must **raise a conflict**, not return quiet success).

### 10.3. Why `processed_events` Must Share the Business Database

If `orders` sits in RDS while `processed_events` sits in Redis:
1. Redis `SETNX(key)` succeeds.
2. RDS update fails.
3. Broker retries; Redis still holds the key.
4. Consumer skips work and ACKs → **lost effect**.

Reversing the order:
1. RDS update succeeds.
2. Redis write fails.
3. Broker retries.
4. RDS updates a second time → **double effect**.

Whenever authoritative mutations live in RDS, keep the dedup ledger in the **same local DB transaction** or use an explicitly proven atomic design.

## 11. Spring Boot Consumer: Transaction + Deduplication + Business Write

Java sample demonstrating **service-level atomic execution**. Broker adapters (RocketMQ/Kafka/MNS) ACK **only after the `@Transactional` method commits cleanly**.

### 11.1. DTO and Result Enum

~~~java
public record PaymentCapturedEvent(
    String source,
    String eventId,
    String eventType,
    String tenantId,
    String paymentId,
    String orderId,
    long amountMinor,
    String currency
) {}

public enum ProcessingResult {
    APPLIED, DUPLICATE, ALREADY_AWARDED
}
~~~

### 11.2. Service Using `JdbcTemplate` and PostgreSQL

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.List;

@Service
public class PaymentLoyaltyConsumerService {
    private final JdbcTemplate jdbc;

    public PaymentLoyaltyConsumerService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ProcessingResult process(PaymentCapturedEvent event) {
        // Validate schema, authorization, and amount before mutating state.
        if (!"payment.captured".equals(event.eventType())
                || event.amountMinor() <= 0) {
            throw new IllegalArgumentException("Invalid payment event");
        }

        List<String> claims = jdbc.query(
            """
            INSERT INTO processed_events
              (consumer_name, event_source, event_id, event_type)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (consumer_name, event_source, event_id)
            DO NOTHING RETURNING event_id
            """,
            (rs, rowNum) -> rs.getString(1),
            "loyalty-consumer", event.source(), event.eventId(), event.eventType()
        );
        if (claims.isEmpty()) {
            return ProcessingResult.DUPLICATE;
        }

        // Same RDS PostgreSQL transaction. DB uniqueness prevents
        // distinct event IDs from double-awarding one business payment.
        List<String> awards = jdbc.query(
            """
            INSERT INTO loyalty_awards
              (tenant_id, payment_id, reward_type, points)
            VALUES (?, ?, 'capture_bonus', 100)
            ON CONFLICT (tenant_id, payment_id, reward_type)
            DO NOTHING RETURNING payment_id
            """,
            (rs, rowNum) -> rs.getString(1),
            event.tenantId(), event.paymentId()
        );

        // Additional outbox INSERTs can share this exact transaction.
        // Never send emails/SMS or call PSPs synchronously inside here.
        return awards.isEmpty()
            ? ProcessingResult.ALREADY_AWARDED
            : ProcessingResult.APPLIED;
    }
}
~~~

**Deployment notes:** requires a real `TransactionManager` bound to the **same `DataSource`**, called via Spring AOP proxy (no self-invocation bypass), matching PostgreSQL syntax and unique constraints. This snippet illustrates idempotency; production code must also validate canonical payment amounts/currencies and tenant authorization **prior to issuing awards**.

### 11.3. Broker Adapter Calling the Service Before ACKing

~~~java
// ADAPTER PSEUDOCODE: illustrative ACK/RETRY methods.
// Map to actual SDK/version APIs (RocketMQ, Kafka, MNS, or EventBridge).
void onMessage(BrokerMessage raw) {
    try {
        PaymentCapturedEvent event = validateAndParse(raw);
        ProcessingResult result = service.process(event);
        // @Transactional method returned after successful DB COMMIT.
        // Both APPLIED and DUPLICATE are safe to ACK.
        raw.ack();
    } catch (TransientInfrastructureException ex) {
        raw.retryLater(); // Withhold ACK; broker policy handles retry.
    } catch (Exception ex) {
        raw.failForRetryOrDlq(); // Never blindly ACK unmonitored permanent failures.
    }
}
~~~

In real apps: in **Kafka**, ACK means committing partition offsets; in **SMQ/MNS**, ACK is `DeleteMessage` with a valid `ReceiptHandle`; in **RocketMQ 5.x `PushConsumer`**, ACK means returning **`ConsumeResult.SUCCESS`** post-commit. Never treat this pseudocode interface as a real SDK API.

### 11.4. What If `COMMIT` Succeeds While JDBC Returns a Timeout?

The DB may have committed right before network connectivity dropped returning the response. On exception, the broker retries; the retry hits `processed_events`'s unique index and skips the duplicate effect cleanly—**exactly what the idempotency ledger solves**.

Note that if upstream mistakenly reuses an `eventId` for a different payload, the unique ledger suppresses the new data silently—so add **same-key / conflicting-payload detection** via fingerprints or authoritative cross-checks.

## 12. Transaction Boundaries and Dangerous Assumptions

### 12.1. Splitting Transactions Breaks Guarantees

Broken:

~~~text
BEGIN;
INSERT processed_events(eventId);
COMMIT;

BEGIN;
UPDATE points = points + 100;
COMMIT; -- crashes before update
~~~

Once the inbox commits alone, retries treat the message as already processed and **never add the points**. Always bundle both inside one transaction or build explicit recovery state machines.

### 12.2. `@Transactional` Plus Email Sending Is Not Atomic

~~~text
BEGIN RDS transaction
INSERT loyalty_award
sendEmail() -> email provider sends successfully
ROLLBACK RDS because DB error
~~~

Sent emails cannot roll back alongside RDS, causing duplicate or orphaned notifications. Emit via a **transactional outbox to an idempotent notification consumer** instead of calling unrecoverable HTTP endpoints mid-transaction.

### 12.3. What About Writing to Multiple Databases?

If a consumer updates RDS alongside OceanBase, Hologres, or OSS, **single-`DataSource` `@Transactional` never provides all-or-nothing atomicity**. Pick one primary transactional DB, persist an outbox there, and drive downstream sinks via at-least-once delivery + inboxes/Sagas. Notably, Hologres analytical DML lacks PostgreSQL OLTP transaction rollback semantics—never misuse it as a primary dedup transaction store.

### 12.4. Define What "Processed" Actually Promises

If a consumer merely pushes work onto an ephemeral in-memory queue and ACKs the broker immediately, process crashes lose the job. Any handoff ahead of ACKing must be **durably persisted** (outbox/inbox/state store) with retry and end-to-end observability.

## 13. Transactional Outbox Paired with Consumer Inbox

Consumers guard against **duplicate deliveries**, while producers ensure **DB commits and published events stay coupled**. **Transactional outbox** writes the business record and outgoing event together in one local DB transaction.

~~~mermaid
flowchart LR
    API["Order API"] --> DB["RDS: orders + outbox, 1 TX"]
    DB --> RELAY["Relay / CDC"]
    RELAY --> MQ["RocketMQ / Kafka / SMQ"]
    MQ --> CON["Idempotent consumer"]
    CON --> INBOX["RDS consumer: inbox + effect, 1 TX"]
~~~

### 13.1. Illustrative Outbox SQL

~~~sql
-- RDS PostgreSQL sandbox.
CREATE TABLE outbox_events (
    outbox_id VARCHAR(160) PRIMARY KEY,
    aggregate_id VARCHAR(160) NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);

BEGIN;
UPDATE orders
SET status='PAID', updated_at=now()
WHERE order_id='order-1001' AND status='PENDING';
-- Business service MUST verify affected rows = 1 before emitting event.
INSERT INTO outbox_events(outbox_id, aggregate_id, event_type, payload)
VALUES ('evt-order-1001-paid-v2', 'order-1001', 'order.paid',
        '{"orderId":"order-1001"}'::jsonb);
COMMIT;
~~~

This SQL demonstrates **transaction boundaries only**: production code must verify `affected_rows == 1`, validate tenant/amount/payment authority, and roll back if business preconditions fail.

### 13.2. Outbox Relays Still Emit Duplicates

If a relay gets a broker ACK yet crashes prior to setting `published_at`, it republishes that outbox row on recovery. Therefore:
- Keep **`outbox_id` deterministic** as the `eventId`.
- Consumers keep **`processed_events` inboxes** to drop duplicate deliveries.
- `published_at` confirms publish ACK, **not** that loyalty, email, or search succeeded.
- Each downstream consumer tracks its own namespace and status.

### 13.3. RocketMQ Transactional Messages as an Alternative

RocketMQ 5.x supports **transactional messages**: publishing an invisible half-message, executing a local transaction, and committing/rolling back with a checkback handler for uncertain results. This bridges **producer local TX and message availability**, yet downstream consumers still need idempotency and retries. Match `MessageType=Transaction`, SDK checkers, and timeouts to 5.x docs—never confuse it with cross-service XA spanning every DB and HTTP API.

## 14. Business Idempotency: State Machines and Versioning

Event-ID inboxes block repeats of the *same* event, yet upstream bugs can emit two *different* `eventId`s for the same **payment/refund intent**. Pair inboxes with business unique keys and conditional state machines.

### 14.1. Conditional State Transitions

~~~sql
UPDATE orders
SET status='PAID', payment_id='payment-90001', updated_at=now()
WHERE order_id='order-1001'
  AND tenant_id='merchant-test-01'
  AND status='PENDING'
RETURNING order_id;
~~~

Handling 0 returned rows:
- Order missing: event arrived before order entity—retry within bounds.
- Already `PAID` with identical `paymentId`: idempotent duplicate—ACK safely.
- Already `PAID` with a different `paymentId`: severe business conflict—alert/quarantine.
- `CANCELLED` / `REFUNDED`: state violation or out-of-order event.

Never blindly treat every zero-row update as "safe duplicate."

### 14.2. Version Fencing

~~~sql
-- SQL PSEUDOCODE assuming order_projection carries a version column.
UPDATE order_projection
SET status=:incoming_status, version=:incoming_version
WHERE order_id=:order_id
  AND version < :incoming_version;
~~~

Once version 8 writes, a late version 7 never overwrites downward. Also handle insert-if-absent races, version gaps, and conflicting same-version payloads. **Idempotency** and **ordering** solve distinct axes: `OrderShipped(v3)` and `OrderDelivered(v4)` carry unique IDs so both pass the inbox, yet can still arrive out of order.

### 14.3. Hot Rows / Documents

Even deduplicated unique events hitting one hot account balance row serialize on DB row locks. Adding worker pods will not cure row lock contention; rethink sharding, batching, or queue aggregation per domain invariants.

## 15. Multiple Consumer Groups, Namespaces, and Multi-Region

~~~mermaid
flowchart TD
    TOP["payment.captured topic"] --> L["Loyalty group"]
    TOP --> E["Email group"]
    TOP --> S["Search projection group"]
    L --> LD["loyalty_inbox + awards"]
    E --> ED["notification_inbox + jobs"]
    S --> SD["search_inbox + index updates"]
~~~

One event **must be handled by all three consumer groups**—cross-service processing is fan-out, not duplication. Follow:
- Assign a stable **`consumer_name=loyalty-v2`** shared across all replicas of the same logical consumer.
- Never use dynamic Pod names or hostnames as dedup namespaces.
- Give projection rebuilders (`v2`) a distinct namespace so rebuilds never re-trigger external payments or emails.
- Include verified `tenantId` inside business unique keys matching multi-tenant rules.

**Multi-Region:** Two Regions writing to separate local DBs lose global uniqueness via local inboxes alone. Active-active systems require global authority/fencing, replication consistency, or explicit reconciliation—never claim global exactly-once from local unique indexes alone.

## 16. External Side Effects: Email, SMS, PSPs, and Webhooks

### 16.1. Email/SMS via Notification Outbox

1. `PaymentCaptured` consumer writes inbox + unique `notification_job(tenant, order, notificationType)`.
2. Commits DB then ACKs broker.
3. Notification worker calls provider with a provider **idempotency key** if supported.
4. Stores provider reference ID and status `SENDING → DELIVERED / UNKNOWN / FAILED`.
5. On timeout, queries provider delivery status before retrying.
6. Caps retries, logs metadata, and masks PII.

When external providers lack idempotency keys or status lookups, **strictly-once email delivery cannot be mathematically guaranteed** across lost HTTP responses.

### 16.2. Payments and Refunds

Each refund must preserve one deterministic `refundId` and business unique key. Send **the exact same idempotency key** to the PSP across retries per provider specs; HTTP timeouts never prove a charge or refund did not happen. Reconcile PSP settlements against internal ledgers—never invent a fresh `refundId` or retry permanent rejections, and remember local DB rollbacks never undo completed external transfers.

### 16.3. HTTP Webhooks

Verify caller signatures/authenticity, validate schemas, persist inbox + effects in DB, and return HTTP 2xx **strictly after commit**. Return 5xx on transient DB failures so senders retry cleanly; never return 2xx while holding work solely in RAM. Quarantine/alert on malformed or unauthorized requests.

## 17. ApsaraMQ for RocketMQ 5.x: Retries and ACKs

RocketMQ guarantees **at-least-once delivery**. Consumer crashes/timeouts or lost ACKs drive redeliveries; producer publish timeouts can also emit a second broker message for the same business operation.

### 17.1. Consumer Modes

| Mode | ACK mechanism | Key reminders |
|---|---|---|
| `PushConsumer` 5.x | Listener returns `ConsumeResult.SUCCESS`/`FAILURE` | Return `SUCCESS` strictly **after DB commit** |
| `SimpleConsumer` 5.x | Explicit `receive` and `ack` | Manage `InvisibleDuration` and receive counts |
| Ordered / FIFO | `MessageGroup` + ordered consumption | Retries stall the group; duplicates still occur |
| RocketMQ 4.x SDK | Different APIs/TCP/HTTP | Never copy 5.x listeners straight into 4.x |

### 17.2. Illustrative Callback

~~~java
// PSEUDOCODE for RocketMQ 5.x SDK; omits builders and imports.
ConsumeResult consume(MessageView message) {
    try {
        Event event = validateAndParse(message);
        service.processInTransaction(event);
        return ConsumeResult.SUCCESS; // DB already committed.
    } catch (Exception ex) {
        recordFailureMetadataOnly(message, ex);
        return ConsumeResult.FAILURE; // Broker retries per group policy.
    }
}
~~~

Separate permanent from transient errors, configure DLQs, and monitor closely. Per June 2026 docs, unordered retries use step-backoff (10 s, 30 s, 1 min...), whereas FIFO uses fixed intervals; default and maximum retry caps depend on SDK/group/SKU (several 5.x configs default to 16 with a 1,000 cap). **Retries are never flow control.**

### 17.3. Producer Send Retries

When the SDK misses a publish ACK, the broker **may already have persisted the message**. Retrying creates a new broker Message ID; keeping a **stable `eventId`/business key** lets the consumer inbox handle it cleanly. Never treat a send timeout as proof the broker discarded the event.

## 18. Simple Message Queue (MNS/SMQ): Visibility and `ReceiptHandle`

In SMQ (formerly MNS), `ReceiveMessage` temporarily turns messages invisible. Failing to call `DeleteMessage` before the **visibility timeout** expires lets another worker receive the message. Each receive issues a fresh **`ReceiptHandle`**, invalidating expired older handles.

~~~mermaid
sequenceDiagram
    participant Q as SMQ
    participant A as Worker A
    participant B as Worker B
    participant DB as RDS
    Q->>A: Receive m + H1
    A->>DB: Commit inbox + effect
    Note over A,Q: H1 visibility expires
    Q->>B: Redeliver m + H2
    B->>DB: Duplicate key -> no effect
    B->>Q: DeleteMessage(H2)
    A->>Q: DeleteMessage(H1)
    Q-->>A: H1 expired
~~~

### 18.1. Correct Sequence

~~~text
Receive -> validate -> BEGIN RDS
  -> INSERT processed_events unique
  -> business mutation -> COMMIT
  -> DeleteMessage(current ReceiptHandle)
~~~

`ReceiptHandle` **is never an idempotency key**. If `DeleteMessage` fails post-commit, redeliveries hit the unique inbox harmlessly. Do not spin delete calls infinitely on expired handles.

### 18.2. Choosing Visibility Timeouts

March 2026 SMQ docs list a 30-second default visibility timeout. Size it above p99 processing + ACK latency, or renew via **`ChangeMessageVisibility`** before expiry. Too short triggers concurrent duplicate processing; too long delays crash recovery. Never equate visibility with an exclusive distributed lock.

### 18.3. DLQs and Retention

SMQ routes to DLQs once receive counts exceed thresholds; per June 2026 docs, **retention does not reset** upon moving to a DLQ. Audit access controls, encryption, TTLs, and retain stable business `eventId`s when redriving.

## 19. ApsaraMQ for Kafka: Offsets and Rebalances

Kafka consumer groups store committed offsets per partition. Crashing or rebalancing before offset commit triggers reprocessing from the last committed checkpoint.

### 19.1. Auto-Commit vs. Manual Commit

| Mode | Advantage | Risk |
|---|---|---|
| `enable.auto.commit=true` | Low boilerplate | Offsets race ahead of DB commits or lag behind on crash |
| `enable.auto.commit=false` | App controls commit timing | Wrong placement still loses or duplicates events |
| Kafka transactions / EOS | Strong within supported Kafka-to-Kafka boundaries | Never atomic with external RDS |
| RDS inbox + `commitSync` post-DB commit | Stops duplicate business effects | Transport still replays on crashes |

### 19.2. Lab Configuration

~~~properties
# Sandbox consumer: retrieve auth, TLS, hosts, and group from ApsaraMQ Console.
enable.auto.commit=false
auto.offset.reset=earliest
max.poll.records=100
~~~

**Use `earliest` strictly for labs and controlled replays**; production must evaluate `latest`/`earliest`/`none` and expired-offset behavior carefully.

### 19.3. Illustrative Consumer Loop

~~~java
// PSEUDOCODE; processes sequentially and avoids committing past failed records.
while (running) {
    ConsumerRecords<String, byte[]> records = consumer.poll(timeout);
    for (ConsumerRecord<String, byte[]> r : records) {
        Event event = parse(r.value());
        service.processInTransaction(event); // Commit RDS first.
    }
    consumer.commitSync(); // Strictly contiguous completed offsets only.
}
~~~

Production consumers must track contiguous completed offsets per partition, handle partition revocations during rebalances, and never share one `KafkaConsumer` across multiple threads.

### 19.4. Failure Window

Poll offset 15 → RDS commits → crash before committing offset 16 → new consumer polls 15 again → inbox catches duplicate → commits offset 16. That yields **effectively-once RDS business effects atop at-least-once transport**.

### 19.5. Resetting Offsets

Per March 2026 ApsaraMQ for Kafka docs, **stop every consumer in the group** before resetting offsets in the Console so live consumers do not overwrite the reset. Assess replay volume, inbox retention, costs, lag, and invariants—never test offset resets on live production groups without approval.

## 20. EventBridge: CloudEvents, Retries, and DLQs

EventBridge routes events across rules and event streams to targets. Target failures or timeouts trigger retries that **deliver the same event repeatedly**.

### 20.1. Relying on `source + id`

Per EventBridge CloudEvents docs, **`source + id`** must uniquely distinguish events:

~~~json
{
  "specversion": "1.0",
  "id": "evt-order-1001-paid-v2",
  "source": "orders-service",
  "type": "order.paid",
  "time": "2026-11-29T04:00:00Z",
  "data": {
    "orderId": "order-1001",
    "version": 2
  }
}
~~~

Consumers can key inboxes by `(consumer_name, source, id)`. Whenever EventBridge transforms or cross-service hops alter envelope identifiers, propagate an invariant **`businessEventId`** inside `data` instead of assuming transport IDs survive every route.

### 20.2. Retry Policies and Fault Tolerance

Per March 2026 EventBridge **event streams** docs:
- Default backoff retry may retry **3 times** spaced randomly 10–20 seconds apart.
- Exponential-decay retry policies retry extensively (up to 176 attempts over roughly one day per docs).
- **Fault tolerance allowed:** after exhausting retries, pushes to DLQ if set or discards, letting the stream continue.
- **Fault tolerance prohibited:** pauses the stream until errors resolve.

**Never extrapolate these stream defaults to every EventBridge rule target or integration mode**—check exact edition, region, and target settings.

### 20.3. HTTP Targets

- Authenticate EventBridge/caller requests and validate schemas/identities.
- Commit inbox and business mutations prior to returning HTTP 2xx.
- Return 5xx on transient DB outages to invite safe retries.
- Quarantine/alert permanent invalid events rather than spawning retry storms or un-audited drops.
- Log outcomes alongside `source + id` without printing PII/secrets.

### 20.4. DLQs Protect Recoverability

For zero-loss requirements, attach DLQs and alarms rather than letting 3-retry rules discard failed deliveries silently. Preserve `eventId` and audit records during redrives, checking DLQ retention, encryption, and cost limits.

## 21. Function Compute: Async Retries and `TaskID`

An **EventBridge/SMQ/MQ → Function Compute (FC) → RDS** chain stacks multiple retry layers across source triggers, async invocations, and DB retries.

### 21.1. Sync vs. Async vs. Async Task Mode

Per 2026 Function Compute docs:
- **Synchronous invocation:** no automatic FC async retries; callers retry directly.
- **Asynchronous invocation:** retries handled/unhandled errors automatically (docs cite **3 retries** default; infra/quota failures handle separately).
- **Asynchronous Task Mode:** tracks `queued`/`running`/`succeeded`/`failed` and deduplicates **task submissions sharing a `TaskID`** where supported.

### 21.2. `TaskID` Does Not Replace Consumer Inboxes

If a caller times out submitting an async task, retrying with the **same `TaskID`** stops duplicate task creation. Yet if the running function:
1. Executes and commits RDS.
2. Crashes before reporting completion.
3. Re-runs via retry policy.

the business mutation still requires a DB unique key/inbox. **`TaskID` bounds submission/orchestration**, never downstream DB or PSP idempotency.

### 21.3. Illustrative Handler

~~~python
# PSEUDOCODE; omits SDK setup, DB secrets, and trigger metadata.
def handler(event, context):
    message = verify_and_parse(event)
    result = service.process_in_transaction(message)
    # Return success strictly AFTER the DB transaction commits
    # or durable inbox/outbox state is saved.
    return {"result": result}
~~~

Real functions also optimize cold starts, DB connection pooling, trigger visibility timeouts, least-privilege RAM roles, and downstream circuit breakers.

### 21.4. Retry Amplification

When SMQ retries 3×, FC async retries 3×, and HTTP clients retry PSPs 3×, total attempts **multiply unpredictably**. Never rely blindly on naive `3×3×3` math—manage **cumulative retry budgets**, shared idempotency keys, and correlated distributed tracing.

## 22. Ordered Delivery Does Not Eliminate Duplicates

An order emits `CREATED(v1)`, `PAID(v2)`, `PACKED(v3)`, `SHIPPED(v4)`. If `v2` redelivers *after* `v4`:
- Inbox `eventId` keys drop exact redeliveries of `v2`.
- If upstream emitted a fresh `eventId`, version guards reject downward transitions.
- If every sequential transition must run in order, use ordered consumers with gap holdbacks when predecessors are absent.

### 22.1. RocketMQ FIFO `MessageGroup`

Per 5.x docs:
- Assign one **`MessageGroup`** (such as `orderId`) for events needing serial order.
- Producers must send serially so broker arrival matches business sequence.
- Consumers must process and ACK serially; async fan-out pools ruin ordering.
- A failing message **blocks subsequent messages in the same group**.
- Overly coarse groups like `"all-orders"` create throughput bottlenecks—scope at `orderId`/entity level.

### 22.2. Kafka Partition Ordering

Kafka orders records strictly **within each partition**; matching keys/partitioners land an order's records in one partition. Caveats:
- Producer concurrency and retries must preserve order.
- Consumer parallel worker pools scramble completion order.
- Cross-partition global ordering never exists.
- Resizing partitions re-hashes future keys across partitions.

### 22.3. At-Least-Once + FIFO Still Demands an Inbox

Lost ACKs or restarts still redeliver ordered/FIFO messages—never omit idempotency ledgers or state machines merely because a topic is FIFO.

## 23. Retries: Error Classification and Backoff

| Failure type | Example | Reaction |
|---|---|---|
| Transient DB / network | Connection timeout, primary failover | Backoff retry; withhold ACK |
| Temporary throttling | 429 / 503 with `Retry-After` | Bounded retry + provider idempotency key |
| Serialization / deadlock | Transaction conflict | Retry **entire transaction**, never a mid-TX statement after rollback |
| Missing parent entity | Child event arrived early | Bounded defer/retry with deadline |
| Invalid schema | Broken JSON, missing `eventId` | Quarantine/DLQ; never retry infinitely |
| Untrusted event | Bad auth/signature | Reject and alert |
| Permanent business conflict | Wrong currency/amount, illegal transition | Manual review / DLQ |
| Uncertain `COMMIT` outcome | Timeout right after DB commit | Retry with identical key and verify authority |
| Duplicate event | Inbox key exists with matching semantics | ACK safely with zero extra side effects |
| Same ID, different payload | Producer contract bug | Alert and quarantine; never skip quietly |

### 23.1. Exponential Backoff and Jitter

Application retry formula:

\[
d_n = \min(d_{\max},d_0\cdot2^n)+J_n
\]

With retry count `n`, base delay `d_0`, and bounded jitter `J_n` (e.g., `d_0=1s`, `d_max=30s` yields delays `1, 2, 4, 8, ..., 30s`). This illustrates **application retry pacing**, distinct from RocketMQ or EventBridge built-in retry schedules.

### 23.2. Deadlines and Retry Budgets

Define upfront:
- Maximum elapsed time before DLQ routing.
- Broker vs. application retry caps.
- Max allowed QPS hitting DBs and PSPs.
- SDK timeouts and SMQ/SimpleConsumer visibility leases.
- Circuit-breaking policy during full downstream outages.
- Authorization and expiry windows for manual redrives.

Never retry poison messages infinitely, nor treat retries as rate limiting. During downstream outages, trip circuit breakers and apply backpressure to prevent retry storms.

### 23.3. ACKing/Skipping Permanent Failures

Never return success to "silence errors" when business policy forbids silent drops. Whenever policy skips permanently invalid events, persist an audited **durable quarantine/DLQ record** approved by business owners with visible skip metrics.

## 24. Dead-Letter Queues (DLQs) and Safe Redrives

DLQs isolate messages exhausting retries for diagnosis and repair.

~~~mermaid
flowchart TD
    F["Retry exhausted"] --> D["DLQ"]
    D --> ALERT["Alarm, ticket, owner"]
    ALERT --> ROOT["Classify schema / config / business / dependency"]
    ROOT --> FIX["Fix root cause and sandbox test"]
    FIX --> GATE{"Approve redrive?"}
    GATE -->|No| HOLD["Quarantine, do not redrive"]
    GATE -->|Yes| REPLAY["Redrive with original ID + throttle"]
    REPLAY --> VERIFY["Verify inbox / business effects / metrics"]
    VERIFY --> CLOSE["Close incident and cleanup"]
~~~

### 24.1. Three Possible Redrive Outcomes

- **Uncommitted previously:** redrive applies the effect for the first time.
- **Committed previously, ACK dropped:** redrive catches the duplicate in the inbox and ACKs cleanly.
- **Invalid schema:** once fixed, verify per contract whether to keep the original `eventId` or issue a new correction event—never silently mutate semantic payloads under an identical ID.

### 24.2. MNS and EventBridge Nuances

- SMQ/MNS dead-letters when receive counts exceed policy; **retention does NOT reset** on DLQ entry per June 2026 docs.
- EventBridge event streams with fault tolerance allowed can discard events if no DLQ is set—unacceptable for zero-loss workflows.
- RocketMQ DLQ/retry semantics follow 5.x consumer groups and message types—never confuse them with **Message Integration** task DLQs.

### 24.3. Replay Checklist

1. Inventory message count, age, DLQ retention, and payload sensitivity.
2. Confirm idempotency ledgers and business keys cover the replay age.
3. Verify DB, PSP, and broker quota headroom.
4. Test a small batch in a sandbox verifying expected effects vs. skipped duplicates.
5. Approve runbook, rate limits, and abort triggers.
6. Replay in throttled batches with live monitoring.
7. Reconcile authoritative source totals against destination state.
8. Record audit evidence and close the ticket.

Never reset Kafka offsets or redrive production DLQs merely to run ad-hoc experiments.

## 25. Using Tair/Redis Dedup Caches: Fast, Yet Not Always Correct

A Redis key per `eventId` cuts DB lookups, yet **Tair/Redis `SETNX` and RDS `UPDATE` never share an ACID transaction**.

### 25.1. Lost-Effect Failure Window

~~~text
Redis SETNX(id)=success
RDS update fails
Broker retries
Redis key exists => consumer skips and ACKs
=> Lost business effect
~~~

Reordering (RDS first, Redis second) creates the inverse window: crashes between them cause double RDS effects on retry.

### 25.2. Proper Role for Caches

- Keep **RDS unique inboxes** authoritative for critical business mutations.
- Use caches strictly for telemetry, rate limiting, or fast duplicate pre-filtering *after* durable persistence—never trusting volatile cache hits alone to drop uncommitted work.
- Always fall back to RDS on cache misses or expirations.
- Never govern correctness retention by cache TTLs.
- Only rely on Redis atomicity (e.g., Lua scripts) when 100% of the business state itself lives durably in Redis under matching persistence/HA policies—never across external RDS/APIs.

## 26. Idempotency Key Retention and the Replay Horizon

A common operational question: **how long should we retain `processed_events`?**

Pruning inbox keys too early lets late replays **re-execute effects**. Factor in:
- Broker/topic retention.
- Maximum scheduled delay and retry lifetimes.
- DLQ retention and manual redrive lead times.
- Kafka historical offset reset bounds.
- Backups, restores, and cross-region DR catch-up.
- Compliance/audit mandates.
- Maximum external webhook resend windows.

### 26.1. Fundamental Sizing Inequality

\[
TTL_{\text{inbox}} \ge
H_{\text{longest allowed replay}}
\]

Whenever operators can replay from long-term OSS archives, `H` far exceeds broker retention—rendering a 3-day TTL dangerously short. For financial ledgers and payments, **long-lived business unique constraints** beat time-bounded inbox pruning.

### 26.2. Never Blindly Drop Dated Partitions Skipping Business Keys

If partitioning `processed_events` by day:
- Drop old partitions only once replays of those dates are forbidden or structurally guarded.
- Retain business unique tables like `loyalty_awards` or `payment_operations` long-term per compliance.
- Sync any retention change into offset-reset and archive-replay runbooks.
- Never prune keys ahead of a planned consumer projection rebuild.

### 26.3. Payload Fingerprints and Contract Violations

Same `eventId` carrying different payload contents indicates a contract violation rather than an idempotent replay. Store controlled **SHA-256 payload fingerprints** or cross-check canonical DB state without storing raw PII. Remember fingerprints never replace sender authentication, and hashing low-entropy secrets/PII risks dictionary inference.

### 26.4. Storage Sizing and Cost

At **50 million unique events/day** retained for **30 days**:

\[
Rows_{\text{inbox}}=50{,}000{,}000\times30
=1{,}500{,}000{,}000\ \text{rows}
\]

This drives massive index size, write IOPS, vacuum/compaction load, and backup costs (benchmark actual schemas). Mitigate by:
- Splitting ledgers per logical consumer.
- Range-partitioning by `processed_at`.
- Keeping business keys compact with zero raw payloads.
- Sizing TTL tightly to replay horizons.
- Scheduling batch prunes during quiet maintenance windows.
- Pairing bloom filters/caches strictly as read optimizations *in front of* authoritative constraints.

## 27. Observability: Measuring Duplicates and Dedup Effectiveness

### 27.1. Minimal Metric Set

| Metric | Meaning | Alert trigger |
|---|---|---|
| `messages_received_total` | Total deliveries including retries | Unexpected surge |
| `unique_events_applied_total` | Events creating real mutations | Drops below expected business volume |
| `duplicate_detected_total` | Inbox conflicts / dedup hits | Sharp ratio spike |
| `business_conflict_total` | Same intent with mismatched payload/state | Any nonzero hit on payment flows |
| `processing_error_total` | Transient/permanent error rates | Error budget exceeded |
| `db_transaction_latency` | p50/p95/p99 of atomic claim + effect | Tail p99 climbing |
| `ack_failure_total` | ACK / Delete / offset commit failures | Sustained errors |
| `retry_attempt_total` | Retry volume | Retry storm |
| `DLQ_depth` and `oldest_age` | Untriaged dead-letter backlog | Oldest age breaches SLA |
| `consumer_lag` | Kafka/RocketMQ backlog | Exceeds freshness SLO |
| `MNS visibility_expired_total` | Timeout-triggered redeliveries | Abnormal spike |
| `inbox_storage_bytes` | Ledger table + index growth | Exceeding storage/budget |
| `outbox_unpublished_oldest_age` | Stalled producer outbox items | Delayed eventual consistency |
| `external_effect_unknown_total` | Ambiguous PSP/email calls | Requires manual reconciliation |

Window formula:

\[
DuplicateRate =
\frac{\text{duplicate\_detected}}
{\text{messages\_received}}\times100\%
\]

Never judge health by a low duplicate rate alone—it might look low simply because **premature ACKs are silently dropping messages**. Always pair with **business completeness** and source reconciliation.

### 27.2. Logs and Traces Free of Sensitive Payloads

Log safely:
- `eventId`, source, `eventType`, and `consumerName`.
- Policy-approved `orderId`/`paymentId` references.
- Broker `messageId`, partition/offset, or delivery attempt counts.
- Outcome: `APPLIED` / `DUPLICATE` / `CONFLICT` / `RETRY` / `DLQ`.
- DB transaction duration and ACK latency.
- `correlationId`/`traceId` for OpenTelemetry, CloudMonitor, and SLS.

Never log passwords, `Authorization` headers, payment tokens, raw customer payloads, or unnecessary raw MNS receipt handles.

### 27.3. Sample SLOs

Hypothetical team targets:
- 99.9% of valid events apply or land in audited DLQ within 5 minutes.
- **0** duplicate business effects across managed keys.
- p95 business transaction duration < 300 ms.
- Priority DLQ oldest age < 30 minutes.
- Outbox oldest unpublished age < 1 minute.

These are **illustrative business targets**, not Alibaba Cloud SLAs.

## 28. Fault-Injection Test Matrix for Idempotency

"Sending two messages back to back and seeing one DB row" is insufficient. Exercise every **failure window** and concurrent worker race:

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | Single valid event | One effect, one inbox key, ACK |
| T02 | Resend same `eventId` | Zero new effects, ACK duplicate |
| T03 | Two workers claim same `eventId` concurrently | Only one TX wins unique key |
| T04 | Crash after claim before business update | TX rolls back; retry applies once |
| T05 | Crash after business update before `COMMIT` | Both inbox and effect roll back |
| T06 | Crash right after `COMMIT` before ACK | Redelivery produces zero second effects |
| T07 | ACK fails or drops on network | Broker retries; business effect remains single |
| T08 | Producer resends with new broker ID, same `eventId` | Inbox blocks duplicate |
| T09 | Fresh `eventId`, prior `paymentId` | Business unique constraint blocks duplicate |
| T10 | Identical `eventId`, altered amount | Flags contract conflict; never silently skips |
| T11 | Version 7 arrives after version 8 | Projection never rolls backward |
| T12 | Transient DB timeout | Withholds ACK; bounded retry succeeds |
| T13 | Corrupted JSON message | Routes to DLQ/quarantine without endless retries |
| T14 | DLQ redrive after bug fix | Applies solely unapplied events |
| T15 | Kafka rebalance before offset commit | Zero lost business effects |
| T16 | SMQ visibility expires mid-execution | Second worker produces zero double effects |
| T17 | FC async task resubmitted | `TaskID` and DB keys stay scoped cleanly |
| T18 | Replay after inbox TTL expiry | Long-term business constraints block double effects |
| T19 | Consumer v2 rebuilds projection from replay | Emits zero duplicate emails/charges |
| T20 | Two tenants collide on `eventId` | Tenant-scoped keys prevent cross-tenant collisions/leaks |

### 28.1. Test-Only Fault Hooks

Safe simulations:
- Simulated crashes before `BEGIN`, mid-TX, or post-`COMMIT` pre-ACK.
- Artificial processing stalls past SMQ visibility timeout.
- Sandbox Kafka consumer rebalances.
- Mock PSP accepting charges yet timing out HTTP responses.
- Producer retries preserving `eventId`.
- Small-batch DLQ redrives.

**Never kill live production DBs, reset production offsets, or hit live PSPs** for testing—run strictly against isolated sandbox mocks.

### 28.2. Verify Business Invariants Directly

Do not rely solely on log inspection. Assert in the database:
- Exactly **one** loyalty award per payment/reward type.
- Point balance increased by `100`, not `200`.
- Inbox keys and business rows share identical commit/rollback fate.
- ACKs execute strictly post-commit.
- Payload mismatches on shared keys trigger conflict alerts.
- Mock PSP receives one logical refund per idempotency key.
- Zero events dropped from flawed ACK/offset ordering.

## 29. Lab A: Unique Inbox on RDS PostgreSQL

**Environment:** authorized RDS PostgreSQL sandbox or test PostgreSQL using two separate SQL sessions—never production.

### 29.1. Setup

Create `processed_events` and `loyalty_awards` per Section 10 using synthetic `evt-pay-demo-1` and `payment-demo-1`.

### 29.2. Session A

~~~sql
BEGIN;
INSERT INTO processed_events
  (consumer_name, event_source, event_id, event_type)
VALUES
  ('lab-loyalty', 'lab-payment', 'evt-pay-demo-1', 'payment.captured')
ON CONFLICT (consumer_name, event_source, event_id)
DO NOTHING RETURNING event_id;

INSERT INTO loyalty_awards
  (tenant_id, payment_id, reward_type, points)
VALUES
  ('lab-tenant', 'payment-demo-1', 'capture_bonus', 100)
ON CONFLICT (tenant_id, payment_id, reward_type)
DO NOTHING RETURNING payment_id;

-- Hold transaction uncommitted to test concurrent Session B.
~~~

### 29.3. Session B

~~~sql
BEGIN;
INSERT INTO processed_events
  (consumer_name, event_source, event_id, event_type)
VALUES
  ('lab-loyalty', 'lab-payment', 'evt-pay-demo-1', 'payment.captured')
ON CONFLICT (consumer_name, event_source, event_id)
DO NOTHING RETURNING event_id;
~~~

In PostgreSQL, Session B blocks waiting on Session A's uncommitted unique index lock:
- If Session A **COMMIT**s, Session B receives **0 rows** and skips awarding.
- If Session A **ROLLBACK**s, Session B wins the claim and executes the award **inside Transaction B**.
- Never mutate business state in Session B when the claim returns duplicate.

### 29.4. Verification Queries

~~~sql
SELECT COUNT(*) AS inbox_count
FROM processed_events
WHERE consumer_name='lab-loyalty'
  AND event_source='lab-payment'
  AND event_id='evt-pay-demo-1';

SELECT COUNT(*) AS awards,
       COALESCE(SUM(points), 0) AS points
FROM loyalty_awards
WHERE tenant_id='lab-tenant'
  AND payment_id='payment-demo-1'
  AND reward_type='capture_bonus';
~~~

After a valid commit: **`inbox_count=1`, `awards=1`, `points=100`**. Inserting another `eventId` pointing to the same `paymentId` adds an inbox row while keeping the business award unique at 1.

## 30. Lab B: ApsaraMQ for RocketMQ 5.x

**Environment:** **sandbox** RocketMQ 5.x topic/group, Spring Boot on ECS/ACK (or authorized dev box), test RDS PostgreSQL—never production topics.

~~~mermaid
flowchart LR
    P["Test producer"] --> MQ["RocketMQ topic"]
    MQ --> A["Consumer A"]
    MQ --> B["Consumer B"]
    A --> DB["RDS inbox + award"]
    B --> DB
~~~

### 30.1. Steps

1. Create a Normal topic and consumer group `lab-loyalty` per Console / 5.x SDK.
2. Fetch private endpoints and credentials from an authorized secret/env store; never hard-code.
3. Producer emits events with stable `eventId` and `paymentId`.
4. Two consumers execute Section 11's `@Transactional` handler returning `ConsumeResult.SUCCESS` post-commit.
5. Replay the same `eventId` multiple times.
6. Enable a test hook simulating a crash after DB `COMMIT` before broker ACK.
7. Inspect broker retries, `duplicateDetected` metrics, and DB rows.
8. Publish a fresh `eventId` reusing the prior `paymentId` to test business uniqueness.
9. Publish a **synthetic** malformed event to verify DLQ routing/rules.
10. Capture metrics and clean up lab resources within budget.

### 30.2. Report Template

| Test | Deliveries | New inbox keys | Awards | Result |
|---|---:|---:|---:|---|
| Normal | ... | ... | ... | ... |
| Same `eventId` replay | ... | ... | ... | ... |
| Crash after `COMMIT` | ... | ... | ... | ... |
| New `eventId` / same payment | ... | ... | ... | ... |
| Malformed | ... | ... | ... | ... |

Never fabricate measurements before running tests.

## 31. Lab C: SMQ Visibility and Kafka Offsets

### 31.1. SMQ/MNS Visibility

1. Provision a test queue with a short controlled visibility timeout.
2. Send `eventId=lab-event-01`.
3. Worker A calls `ReceiveMessage`, commits inbox + effect, and intentionally skips `DeleteMessage`.
4. Once visibility expires, Worker B receives the same body under a fresh `ReceiptHandle`.
5. Worker B hits duplicate inbox and applies zero extra effects.
6. Worker B calls `DeleteMessage` with its active handle.
7. Worker A attempts deleting with its stale handle and observes expiration behavior.
8. Repeat using `ChangeMessageVisibility` to observe lease extension.
9. Wire a sandbox DLQ and exercise bounded receive counts.

### 31.2. Kafka Offsets

1. Provision a sandbox topic/group.
2. Configure `enable.auto.commit=false`.
3. Producer writes an event at offset `N`.
4. Consumer commits DB yet crashes before committing offset `N+1`.
5. Replacement consumer in the same group reads `N` again.
6. Inbox blocks duplicate business mutations.
7. Commit offset `N+1` after verifying clean duplicate skip.
8. Practice resetting offsets **only after stopping all consumers** in the sandbox.
9. Measure lag, delivery counts, and DB state.

### 31.3. Reflection Questions

- Why is an SMQ `ReceiptHandle` unstable across redeliveries?
- Why isn't a Kafka offset a replacement for `paymentId`?
- What risk arises if offsets commit prior to DB commits?
- How does a DB unique constraint serialize two competing workers claiming the same event?
- When producers emit two `eventId`s for one `paymentId`, how do business unique keys stop duplicates?

## 32. Lab D: EventBridge and Function Compute

1. Create a sandbox EventBridge rule/stream matching your edition.
2. Create an FC function receiving CloudEvents and writing inboxes in sandbox RDS.
3. Inject identical `source + id` pairs repeatedly through the test flow.
4. Simulate pre-commit failures and watch retries.
5. Simulate post-commit failures confirming retries cause zero double effects.
6. If testing Async Task Mode, submit **the same `TaskID`** twice per docs and observe deduplication.
7. Send a second `eventId` sharing the same `paymentId` to test DB uniqueness.
8. Configure a DLQ/failure destination and audit permissions and retention.
9. Block test functions from calling live PSPs/emails—route strictly to mock endpoints.
10. Clean up resources and report processed, duplicate, and conflict counts.

**`TaskID` blocks duplicate task submissions inside supported Task Mode**—never replacing downstream DB idempotency.

## 33. Case Study: Orders, Payments, Loyalty Points, and Emails

### 33.1. Assumptions

An e-commerce system uses:
- Payment service on ACK with RDS as source of truth.
- RocketMQ distributing `PaymentCaptured`.
- Loyalty service awarding points.
- Email service sending receipts.
- Search consumer maintaining order projections.
- EventBridge/FC wiring auxiliary workflows.

Requirements: **one payment yields strictly one loyalty award**, zero duplicate refunds, zero lost events across retries, DLQs, and full auditability.

### 33.2. Architecture

~~~mermaid
flowchart TD
    API["Checkout"] --> PAY["Payment service"]
    PAY --> DB["RDS: payment + outbox"]
    DB --> RELAY["Outbox relay"]
    RELAY --> MQ["ApsaraMQ for RocketMQ"]
    MQ --> L["Loyalty consumer"]
    MQ --> E["Notification consumer"]
    MQ --> S["Search consumer"]
    L --> LDB["Inbox + award, RDS TX"]
    E --> NDB["Inbox + notification job, RDS TX"]
    NDB --> MAIL["Provider, idempotency/reconcile"]
    S --> SEARCH["Versioned search projection"]
    MQ --> DLQ["Dead-letter recovery"]
~~~

### 33.3. Key Decisions

- Producer `outbox_id` acts as immutable `eventId` across relay retries.
- Loyalty inbox enforces uniqueness on `(consumer, source, eventId)`.
- Business awards enforce uniqueness on `(tenant, paymentId, rewardType)`.
- Notification inbox commits jobs pre-ACK; email calls use provider idempotency keys where available.
- Search projections enforce monotonic `aggregateVersion`.
- DLQs have owners, retention, tight ACLs, alerts, and redrive runbooks.
- Reconciliation sweeps cross-check source payments against awards, notifications, and search documents.

### 33.4. Scenarios to Explain

| Scenario | Handling |
|---|---|
| Identical `eventId` redelivered | Caught by inbox |
| Different `eventId`, same `paymentId` | Caught by business unique constraint on awards |
| Identical `eventId`, altered amount | Schema/contract conflict quarantined |
| Legitimate separate payment on same `orderId` | Allowed or rejected per payment business state machine |
| ACK dropped post-commit | Retried delivery blocked harmlessly without data loss |
| Email provider times out | Check provider idempotency/lookup before resending blindly |

## 34. Security and Environment Isolation on Alibaba Cloud

- Restrict RAM/ACL policies so producers/consumers access solely authorized topics, queues, and groups.
- Use VPC private endpoints, Security Groups, and TLS/SASL—never expose brokers or DBs publicly for convenience.
- Store secrets in KMS Secrets Manager or Kubernetes Secrets, never AccessKeys in source code.
- Exclude card tokens, passwords, JWTs, and unnecessary PII from event envelopes.
- Protect DLQs, outbox/inbox backups, and SLS logs as sensitive stores.
- Restrict load and fault tests strictly to sandbox MQ/RDS/FC/mock PSPs.
- Cap retries and deadlines to prevent runaway spend or flooding PSPs during incidents.
- Authenticate Internet webhooks via signatures/timestamps/sources and rate-limit forged replays.
- Never treat `eventId` or payload hashes as authentication proof.
- Enforce multi-tenant authorization and tenant-scoped dedup keys.

## 35. Troubleshooting and Common Misconceptions

| Symptom | Common cause | Check |
|---|---|---|
| Points added twice | Race condition or missing business unique key | Unique constraints and transaction boundaries |
| Inbox holds key yet business effect missing | Claim committed separately ahead of mutation | Merge into one transaction |
| Broker ACKed while DB failed | ACK executed ahead of `COMMIT` | Move ACK strictly after `COMMIT` |
| Repeats after restart | Crashed after DB commit before ACK/offset | Expected redelivery caught by inbox |
| Frequent Kafka rebalances | Exceeded `max.poll.interval.ms` or Pod churn | Consumer group logs |
| MNS `DeleteMessage` expired | Stale `ReceiptHandle` | Visibility timeout / active handle tracking |
| RocketMQ FIFO stalled | Single message retrying in group | `MessageGroup` / retry status |
| EventBridge targets see duplicates | Target timeouts/retries | `source + id` + consumer inbox |
| FC executes duplicate side effects | Relied solely on `TaskID` | Add DB business keys / transactions |
| Identical ID, altered amount | Producer contract bug | Alert + quarantine |
| DLQ redrive triggers duplicates | Inbox TTL too short | Expand retention / business unique constraints |
| Redis `SETNX` present, DB missing effect | Non-atomic Redis/DB split | Make DB authoritative |
| Duplicate emails sent | Provider timeout without idempotency key | Provider lookup / reconciliation |
| Consumer v2 skips events | Shared namespace with v1 | Isolate consumer namespaces intentionally |
| Order status regresses backward | Out-of-order arrivals | Version fencing / CAS / FIFO |
| Retry storm | Missing retry budget / backpressure | Bound retries + circuit breakers |

**Dangerous myths:** FIFO never eliminates duplicates; Kafka EOS never spans RDS automatically; MNS `ReceiptHandle` is not an `eventId`; `SELECT`-before-`INSERT` is racy; `@Transactional` never rolls back emails/PSPs; early ACKs drop data; short cache TTLs cannot substitute for DB unique keys; an empty DLQ does not guarantee zero discarded messages.

## 36. Production Checklist

- [ ] Event envelopes carry `eventId`, `source`, `type`, business keys, and version/timestamp.
- [ ] Producer retries preserve identical `eventId`s per logical event.
- [ ] Reliable producers use outboxes or transactional publishing matching business contracts.
- [ ] Inboxes enforce uniqueness across logical consumer namespace + `source` + `eventId`.
- [ ] Dedup claim and business mutations share one transactional DB.
- [ ] Business unique constraints protect payments, refunds, and awards.
- [ ] ACKs and offset commits happen **strictly after `COMMIT`**.
- [ ] Duplicates ACK safely while same-key payload conflicts trigger alerts.
- [ ] Version guards / state machines handle out-of-order deliveries.
- [ ] Kafka offsets commit strictly to contiguous processed records per partition.
- [ ] MNS handles track active `ReceiptHandle`s with proper visibility timeouts/extensions.
- [ ] RocketMQ 4.x/5.x SDKs and retry/DLQ policies match the actual broker version.
- [ ] EventBridge `source + id`, retry tolerances, and DLQs are configured explicitly.
- [ ] FC async/Task Mode retries still pair with consumer DB idempotency.
- [ ] External PSPs and email APIs enforce provider idempotency or reconciliation.
- [ ] Retry budgets, deadlines, jitter, circuit breakers, and DLQ runbooks exist.
- [ ] Inbox/business-key retention spans full replay horizons.
- [ ] Metrics cover duplicates, applied counts, errors, DLQs, lag, and ACK failures.
- [ ] Tested crashes after `COMMIT`, concurrent duplicates, Kafka rebalances, and MNS visibility timeouts.
- [ ] Test and prod isolated behind least-privilege RAM/VPC/TLS/secrets.
- [ ] Zero PII or secrets logged in event keys, DLQs, or traces.
- [ ] Source reconciliation and on-call escalation paths verified.

## 37. Official Alibaba Cloud Documentation

References checked against **2026** docs; exact limits and retry rules vary by service, version, edition, and region—verify in your live Console.

1. [RocketMQ 4.x: Duplicate delivery and at-least-once](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-4-x-series/getting-started/can-apsaramq-for-rocketmq-ensure-that-no-duplicate-messages-are-sent-to-consumers).
2. [RocketMQ 5.x: Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries).
3. [RocketMQ 5.x: Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1).
4. [RocketMQ 5.x: Sending retries and throttling](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sending-retry-and-throttling).
5. [RocketMQ 5.x: Transactional messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/transactional-messages).
6. [RocketMQ 5.x: Consumer types](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-types).
7. [RocketMQ 5.x: Usage limits](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/usage-limits).
8. [ApsaraMQ for Kafka: Best practices for consumers](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/best-practices-for-consumers).
9. [ApsaraMQ for Kafka: Client parameters](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/rules-for-configuring-client-parameters).
10. [ApsaraMQ for Kafka: Manage consumer offsets](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/how-can-i-manage-consumer-offsets-in-the-console).
11. [SMQ/MNS: Prevent duplicate consumption](https://www.alibabacloud.com/help/en/mns/support/how-does-mns-prevent-message-loss-or-repeated-consumption-when-multiple-consumer-clients-attempt-to-retrieve-a-message-from-a-queue-at-the-same-time).
12. [SMQ/MNS: Message visibility](https://www.alibabacloud.com/help/en/mns/developer-reference/visible-messages).
13. [SMQ/MNS: ChangeMessageVisibility](https://www.alibabacloud.com/help/en/mns/developer-reference/changemessagevisibility).
14. [SMQ/MNS: Dead-letter queue](https://www.alibabacloud.com/help/en/mns/developer-reference/dead-letter-queue).
15. [SMQ/MNS: Message trace](https://www.alibabacloud.com/help/en/mns/user-guide/message-track).
16. [EventBridge: Event overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-overview).
17. [EventBridge: Retry and dead-letter](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter).
18. [Function Compute: Error handling and retries](https://www.alibabacloud.com/help/en/functioncompute/error-handling-1-2).
19. [Function Compute: Asynchronous Task Mode](https://www.alibabacloud.com/help/en/functioncompute/asynchronous-task).
20. [Function Compute: Async invocation](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation).

**Version note:** retry numbers belong to their respective execution modes—never map EventBridge event stream defaults across every rule/target or apply RocketMQ 4.x flags to 5.x. SQL, JDBC, Spring Boot, and broker adapters illustrate core semantics and must be verified against target SDKs and engines.

**Conclusion:** **Duplicates are normal behavior in at-least-once systems.** Dependable idempotent consumers require **stable `eventId`s and business keys**, **unique inboxes inside the same DB transaction as business mutations**, and **post-commit ACKs**, paired with producer outboxes, version/state guards, DLQs, and external reconciliation. RocketMQ, Kafka, MNS/SMQ, EventBridge, and Function Compute each expose distinct retry models, yet **none automatically enforce exactly-once business effects** on RDS, PSPs, or emails. Only after testing concurrent duplicates, crash boundaries, lost ACKs, offset replays, and reconciliation can an application withstand real-world failures safely.

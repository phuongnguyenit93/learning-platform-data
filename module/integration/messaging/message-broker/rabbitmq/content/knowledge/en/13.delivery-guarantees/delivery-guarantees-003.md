# Why Business Exactly-Once Cannot Be Inferred from RabbitMQ Acknowledgements Alone

## 1. Introduction: Receiving Once Does Not Mean Executing Exactly Once

An e-commerce system sends a `CapturePayment` command via RabbitMQ. The consumer receives the command, calls the payment service, updates the database, and then sends `basic.ack` to the broker. In a test environment, everything appears fine: one message produces one payment record.

Now consider two different moments:

1. The consumer **successfully recorded the payment** and then lost its connection before the broker received the ack. RabbitMQ may redeliver the message. A new consumer could **charge the customer a second time** if it processes unconditionally.
2. The consumer sends ack **before** updating the database; then the process crashes. The broker already removed the message from the queue, yet the payment never finished. Work is **lost**.

Both can happen even though the application "uses acknowledgements." That is why **business-level exactly-once cannot be inferred from publisher confirms or consumer acknowledgements alone**.

In this RabbitMQ module, we have covered exchanges, queues, bindings, and routing; Java Client and Spring AMQP; publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, and security. This lesson belongs to the **Delivery Guarantees** chapter: connecting those pieces into an accurate model of the **scope and limits of delivery guarantees**.

### Learning Objectives

After this lesson, you can:

- Distinguish **message delivery**, **broker-accepted publish**, **consumer ack**, and **business effect committed**.
- Correctly explain `at-most-once`, `at-least-once`, and `exactly-once` within a **defined scope**.
- Pinpoint failure windows that cause **lost work** or **duplicate side effects** even when ack/confirm are configured.
- Design an **idempotent** consumer using transactions and inbox/unique constraints.
- Understand the roles of **transactional outbox**, external API idempotency keys, retry/DLQ, and state verification.
- Write RabbitMQ Java Client and Spring AMQP examples and reproducible fault-simulation labs.

## 2. There Are at Least Three Distinct Kinds of "Success"

Trace the path of a message:

```mermaid
sequenceDiagram
    autonumber
    participant APP as Order service
    participant MQ as RabbitMQ
    participant WORKER as Billing consumer
    participant DB as Business database
    APP->>MQ: basic.publish(eventId=evt-9001)
    MQ-->>APP: Publisher confirm ACK
    Note over APP,MQ: Broker handled publish under confirms mechanism
    MQ->>WORKER: basic.deliver(message, deliveryTag=17)
    WORKER->>DB: Business transaction
    DB-->>WORKER: COMMIT succeeded
    Note over WORKER,DB: Business effect committed
    WORKER-->>MQ: Consumer basic.ack(tag=17)
    Note over MQ: Broker processes ack and finishes delivery
```

| Signal | Who sends to whom? | What does it prove? | What does it **not** prove? |
|---|---|---|---|
| `basicPublish` call returns | Java client method | Client executed the send call per API | Broker definitely recorded it; right queue exists; consumer processed it |
| **Publisher confirm ACK** | Broker → publisher | Broker confirmed the publish per queue/exchange semantics | Consumer received or committed; message cannot be processed twice |
| `basic.return` with `mandatory=true` | Broker → publisher | Message could not route to any queue on the active path | Consumer/DB state; routing errors into the **wrong queue** |
| `basic.deliver` | Broker → consumer | Broker sent a delivery | Work is finished; side effects won't repeat |
| **Consumer `basic.ack`** | Consumer → broker | Consumer reports delivery processed per app contract; broker may drop message upon receipt | Consumer actually committed; broker received ack if network dropped mid-way |
| **Database COMMIT** | Database | Changes in the DB transaction committed | RabbitMQ received consumer ack; external API also finished |

**RabbitMQ's two ACK types are not directly linked:** publisher confirm ACK belongs to the **publish attempt on the sending channel**; consumer ack belongs to the **delivery on the receiving channel**. Their delivery tags / sequence numbers have different scopes and cannot be substituted for one another.

### 2.1. Ack Is a Protocol Event, Not a Business Audit Proof

RabbitMQ does not inspect your `payments` table or call the banking system to verify a transaction finished. The broker only knows whether a consumer sent `basic.ack` for a specific delivery tag or has not done so yet.

A consumer may:

- Ack **at the wrong time**, before committing.
- Ack after logging "success" but before durable persistence.
- Commit successfully and then lose connection before the ack reaches the broker.
- Receive the same **business event** again as a **new publish** caused by producer retries.

Thus, asking "Does RabbitMQ guarantee exactly-once?" is too imprecise. You must ask **exactly-once for what**: frame delivery, event record, balance deduction, payment API call, sent email, or final order state?

## 3. Three Delivery Guarantee Levels and Their Scopes

### 3.1. At-Most-Once: May Lose, Does Not Actively Redeliver

In **at-most-once delivery**, each message is delivered at most once within the examined scope, but may **not be delivered/processed** when a failure occurs. For example, using `autoAck=true` or acking before processing: the broker retains no right to redeliver if the app dies after the message was already treated as done.

```text
Broker delivers → treated as already acked
Consumer crashes → task unfinished → broker does not automatically redeliver
```

At-most-once can suit certain telemetry or skippable data, but is not suitable by default for payments, inventory, or tasks that must not be lost.

### 3.2. At-Least-Once: Tries Not to Lose, May Repeat

With **manual acknowledgement**, publisher confirms, durable queues/persistent messages, or appropriate quorum queues, the broker can redeliver a message when the consumer has not acked and the connection/channel closes. The practical target is **at-least-once delivery** subject to infrastructure and storage policies.

```text
Deliver → process → connection fails before broker ACK
           ↓
           Requeue/redeliver → reprocess → ACK
```

This is not an absolute promise across all failures. If a queue is purged/deleted, TTL/overflow drops messages, operators misconfigure DLX, or required durability is missing, data can still be lost. Quorum replication improves durability/availability while a majority remains, but does not turn a business consumer into exactly-once.

### 3.3. Exactly-Once: Scope Must Be Defined Explicitly

A business requirement like "**each `paymentOperationId` may be successfully captured at most once**" can be engineered using **idempotency + transactions + reconciliation**. That **does not mean** RabbitMQ only ever transmits one delivery.

| Statement | Expected from ack alone? | Correct phrasing / design |
|---|---|---|
| "Consumer only receives one delivery" | **No** with manual ack and connection errors | May redeliver; design for at-least-once |
| "Publisher confirm ACK means business work is done" | **No** | Confirm only proves broker handled publish; business needs its own state/ack |
| "Each event ID mutates a DB row exactly once" | **No** | Transactional inbox with unique key committed alongside side effect |
| "Each order is charged exactly once via external API" | **No** | Payment provider idempotency key + state machine + reconciliation |
| "Consumers A and B never receive two copies with the same event ID" | **No** | Broker may redeliver or producer may duplicate publishes; consumers must dedup |
| "Final outcome of an idempotent business operation" | **Achievable within scope** | Define keys, transaction boundaries, storage, retention, and failure handling |

**Do not equate exactly-once delivery with exactly-once effect.** Most practical systems allow **multiple deliveries** while ensuring **business side effects are applied once**.

### 3.4. Why the Word "Exactly" Requires an Operational Definition

Before promising a guarantee, clarify:

1. **Deduplication unit:** `eventId`, `tenantId + eventId`, `paymentOperationId`, or `orderId + transition`?
2. **Side-effect boundary:** one DB, multiple DBs, e-wallet, email sending, partner systems?
3. **State retention period:** how long are idempotency records kept, and could old events arrive after that window?
4. **Are repeated side effects tolerable?** Setting `status=PAID` twice differs from deducting money twice.
5. **Recovery path:** under which ID are external API timeouts reconciled, and are retries safe?

Without answers to these questions, an "exactly-once" claim is merely a vague description.

## 4. Analyzing Failure Windows Around Commit and Consumer ACK

Suppose a message `evt-9001` has been delivered by the broker to a consumer using manual ack:

```text
T0  Broker delivers message → Unacked
T1  Consumer starts business transaction
T2  Business database COMMIT
T3  Consumer sends basic.ack(deliveryTag)
T4  RabbitMQ receives and applies basic.ack
```

### 4.1. Failure Table

| Failure point | Business DB committed? | Ack reached broker? | Can broker redeliver? | Risk without idempotency |
|---|---|---|---|---|
| After T0, before T1 | No | No | Yes | Usually repeated attempt, higher latency |
| During transaction, before T2 | No, if rolled back properly | No | Yes | Side effects outside transaction may already have occurred |
| **After T2, before T3** | **Yes** | No | **Yes** | **Double effect** |
| **After calling ack T3, before T4** | Yes | **Uncertain** | **Possible** | **Double effect** |
| After T4 | Yes | Yes | Not for this acked delivery | Publisher retry / new publish can still duplicate |
| **Ack before T2** (flawed design) | No | Possibly already yes | Possibly **no** | **Lost work** |

A `basic.ack` from a consumer is a **one-way** operation; there is no "ack-of-ack" a client can use to confirm the frame was processed by the broker before the connection dropped.

### 4.2. Crash After Commit, Before Ack

```mermaid
sequenceDiagram
    autonumber
    participant Q as RabbitMQ
    participant A as Consumer A
    participant DB as DB
    participant B as Consumer B
    Q->>A: Deliver evt-9001, tag=7
    A->>DB: COMMIT paymentRecorded=true
    DB-->>A: OK
    A-xQ: Connection lost before broker receives ACK
    Note over Q: Delivery remains unACKed
    Q->>B: Redeliver evt-9001, tag=12
    B->>DB: Check inbox / idempotency
    DB-->>B: Event already committed, skip side effect
    B-->>Q: ACK new delivery, tag=12
```

**Observation:** RabbitMQ is fulfilling its duty as a queue by redelivering an unacknowledged delivery. It is the consumer's job to know whether the business work already completed previously.

### 4.3. Crash After Ack, Before Commit

```mermaid
sequenceDiagram
    autonumber
    participant Q as RabbitMQ
    participant A as Consumer A
    participant DB as DB
    Q->>A: Deliver evt-9001
    A-->>Q: basic.ack
    Note over Q: Broker removes message from queue
    A->>DB: Begin transaction
    A-xDB: Consumer crashes before COMMIT
    Note over DB: No business effect
    Note over Q: No unACKed delivery left to redeliver
```

**Observation:** acking early can lose work even when the queue is durable or quorum. The broker **cannot know** the business work is unfinished to recover it automatically.

### 4.4. Ack Lost in Transit

The consumer calls:

```java
businessRepository.commit();
channel.basicAck(tag, false);
```

`basicAck` returns, yet the TCP connection breaks immediately afterward. The broker **may or may not have received** the frame. The application cannot rely on the client call's return to conclude "no redelivery guaranteed."

Therefore, the sound design rule is **commit first, ack afterward, with idempotency**. It accepts potential duplicate deliveries in order to avoid losing business work.

## 5. Anti-Patterns That Create an Illusion of "Exactly-Once"

### 5.1. Acking Immediately Upon Receipt

```java
channel.basicConsume(
    "payments.commands.q",
    true, // autoAck=true
    (consumerTag, delivery) -> capturePayment(delivery.getBody()),
    consumerTag -> { }
);
```

With `autoAck=true`, the broker **does not wait** for `capturePayment`'s outcome. If the process crashes, the message may already be treated as finished while payment was never called or committed. This choice can cause **lost work**, not exactly-once.

### 5.2. Acking After Merely Enqueuing into RAM

```java
workExecutor.submit(() -> capturePayment(payload));
channel.basicAck(deliveryTag, false); // Dangerous
```

Calling `submit` may simply place a `Runnable` into an in-heap queue. Crashing after ack loses both the RabbitMQ delivery and the work item in RAM. To ack before final execution, you must guarantee the work was **durably handed off** to another system responsible for recovery.

### 5.3. Acking After `System.out.println("Success")`

A log line can be emitted just before a transaction actually commits, or reflect an incomplete async future. **Logs are not proof of commit**. Only ack once persistence/remote outcomes have been handled according to the business contract.

### 5.4. Using `redelivered` to Decide to Skip a Message

```java
if (delivery.getEnvelope().isRedeliver()) {
    channel.basicAck(tag, false); // WRONG: unconditionally skipped
    return;
}
```

`redelivered=true` only tells you the broker marked the message as **possibly previously delivered**, not whether the prior attempt committed. If the previous consumer crashed before committing, skipping every redelivery **loses business work**.

Conversely, `redelivered=false` **does not** prove the business event never occurred. A publisher may emit **a new publish** with the same `eventId` after losing a publisher confirm. Both publishes can be delivered for the first time by the broker with `redelivered=false`.

### 5.5. Using Delivery Tag for Deduplication

A consumer's `deliveryTag` is meaningful only **within the channel that received the message**. When redelivered on another channel, the tag changes. The inbox database must use `eventId` or a business operation key, never the tag.

```text
Delivery 1: eventId=evt-9001, channel=A, tag=17
Delivery 2: eventId=evt-9001, channel=B, tag=2
```

Different delivery tags, **same business event**.

### 5.6. Treating Quorum Queues or Persistent Messages as a Replacement for Idempotency

Quorum queues recover queue state via replication/quorum while a majority remains. `deliveryMode=2` on a durable classic queue supports durable message storage. Yet **message durability** and **correctness of business side effects** are orthogonal dimensions.

Once a message is validly acked, the queue has no knowledge of whether the database committed. Conversely, if the broker misses a consumer ack, a quorum queue can still redeliver the message even though the DB transaction already committed.

## 6. Publisher Retries Also Create Duplicates Without Consumer Crashes

### 6.1. Lost Publisher Confirm

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant Q as RabbitMQ
    participant C as Consumer
    P->>Q: Publish evt-9001
    Q->>Q: Queue receives message
    Q--xP: Publisher confirm ACK lost on network
    Note over P: Timeout, unsure whether broker received
    P->>Q: Retry evt-9001
    Q->>Q: May store another copy with same eventId
    Q->>C: Deliver copy 1
    C->>C: Commit or handle idempotently
    Q->>C: Deliver copy 2
    C->>C: Detect duplicate by eventId
```

Publisher confirm ACK indicates the broker confirmed the publish per queue/exchange mechanisms, **not that the consumer ran**. When a confirm is lost, the producer cannot distinguish "broker never received it" from "broker received it but the return signal was lost."

Do not design:

```text
Timeout → generate new event ID → republish → guaranteed exactly-once
```

Rather:

```text
Timeout → UNKNOWN outcome → controlled reconcile/retry
          keep same business event ID, rotate publish attempt ID
          consumer applies idempotency per business event/operation
```

### 6.2. Mandatory Returns Do Not Solve Business Duplicates

`mandatory=true` and `basic.return` help detect messages **routed to no queue**. An unreturned message **only indicates a route existed within the check's scope**, not that it reached the right consumer or was processed once by business logic.

For example, when a producer sends to the right queue twice because of a confirm timeout: **both attempts have a valid route**, neither triggers a return, the broker may ACK both, and the consumer still has to deduplicate.

### 6.3. Two Sources of Duplicates for the Same Event

| Duplicate source | Scenario | Is `redelivered` enough to identify? |
|---|---|---|
| Consumer redelivery | Committed then lost consumer ack; broker redelivers existing publish | May be `true`; does not prove commit |
| Publisher retry | Broker received publish but ACK was lost; producer sends second copy | **No**: both copies may have `redelivered=false` |
| Operator DLQ replay | Operator replays messages | No: may be a fresh publish |
| Outbox dispatcher retry | Dispatcher crashed before marking event sent | No: still creates multiple publishes |
| Duplicate emission from business service | Two commands for the same operation carry two different event IDs | No: requires a **business operation key** or state transition guard |

A good key depends on what constitutes a single unique operation. For example:

```text
messageId       = evt-9001         // ID of one event
paymentOpId     = payop-7721       // ID of business payment capture operation
publishAttempt  = attempt-abc123   // ID of one send attempt
deliveryTag     = 17               // Transient ID on consumer channel
```

Do not merge all these IDs into a single concept.

## 7. Why Are RabbitMQ ACK and DB Transactions Not Atomic?

### 7.1. Two Independent Durable Systems

A consumer interacts with:

1. **RabbitMQ** over an AMQP channel to receive deliveries and ack.
2. **A business database** over a separate connection/transaction to commit.

Even when both are reliable individually, there is no default single `COMMIT` operation coordinating **both a DB transaction and a consumer ack** in RabbitMQ.

Suppose:

```text
BEGIN DB TRANSACTION
UPDATE orders SET status = 'PAID'
COMMIT DB                 <-- succeeds
basic.ack                 <-- connection may drop before broker receives
```

Swap the order:

```text
basic.ack                 <-- broker may remove message
BEGIN DB TRANSACTION
UPDATE orders SET status = 'PAID'
process crash             <-- DB rolls back, message is gone
```

**No simple ordering eliminates both failure modes.** You must change the nature of the business effect so a repeated delivery **causes no additional side effect**.

### 7.2. Does `channel.txSelect()` Solve It?

RabbitMQ AMQP transactions scope operations on the channel/broker and are not a **distributed two-phase commit** with PostgreSQL, MySQL, or a payment API. Using `channel.txCommit()` does not turn `DB COMMIT` and `consumer basic.ack` into one linked atomic transaction.

Spring `@Transactional` by default also manages only transactions of resources controlled by the transaction manager. Putting `@Transactional` for the DB on a service method **does not mean** the broker ack becomes part of the same atomic transaction. Certain Spring AMQP mechanisms provide transaction/channel synchronization and best-effort one-phase patterns, yet failure windows must still be understood without inflating them into end-to-end exactly-once.

### 7.3. Does "Exactly-Once Processing" in Other Systems Apply Verbatim?

Some streaming technologies offer "exactly-once" guarantees **within the scope** of processing and writing to jointly managed transactional resources or combined deduplication. You cannot extrapolate from such claims that **all external APIs** like payment capture, email delivery, or partner systems become atomic transactions.

For RabbitMQ + DB + HTTP API, state requirements precisely like:

> For each `paymentOperationId`, the payment status in the DB transitions to `CAPTURED` at most once, even if the event is redelivered or published redundantly. Calling the payment provider must use the same idempotency key and include a reconciliation workflow for unknown outcomes.

This is a testable and operable goal, unlike an unscoped claim that "RabbitMQ processes exactly-once."

## 8. Design Principles: Idempotency and Proper Deduplication Keys

### 8.1. What Is an Idempotent Effect?

Intuitively, processing function `f` is idempotent if applying it twice for the same request yields no change in final result compared to applying it once:

```text
f(f(state, operationId), operationId) == f(state, operationId)
```

Examples:

- **Relatively easy to make idempotent:** "set `order.payment_status = PAID` if this operation was confirmed."
- **Not idempotent if executed blindly:** "`balance = balance - 100`" or "`invoice_count = invoice_count + 1`" on every delivery.
- **Idempotent with a key:** "create one `payment_attempt` with unique `paymentOperationId`, record state once, do not re-invoke side effect once complete."

**Idempotency is not simply ignoring every message sharing the same `orderId`.** One order can have multiple valid events: created, paid, cancelled, refunded. An overly broad key drops legitimate operations.

### 8.2. Choosing Unique Key Scope

| Case | Recommended dedupe key | Notes |
|---|---|---|
| One service handling globally unique event IDs | `(consumer_name, event_id)` | Multiple distinct services may process the same event |
| Event IDs unique only per tenant | `(tenant_id, consumer_name, event_id)` | Ensure tenant context is authenticated |
| Payment command retried across distinct event IDs | `payment_operation_id` | Guards against duplicate **business operations**, not just duplicate messages |
| Versioned state updates | `(aggregate_id, version)` or optimistic lock | Prevents stale events from overwriting newer state |
| Email send with business request ID | `notification_request_id` | Bound resends; sync with provider if supported |

If duplicates are tracked by `eventId` while a producer emits two different event IDs for the same charge command, **an event-ID inbox is not enough**. A business operation key or state-machine invariant check is required.

### 8.3. Do Not Rely Only on an In-Memory ID Cache

Checking:

```java
if (!cache.contains(eventId)) {
    chargeCard();
    cache.put(eventId, true);
}
```

is insufficient because:

1. **Race condition:** two consumers both see a cache miss and both execute.
2. **Crash:** the side effect ran, but the cache was never updated.
3. **Eviction/TTL:** the cache entry expires before a late producer/consumer retry arrives.
4. **Multi-instance:** each instance holds its own local cache.

Use a **unique constraint / atomic conditional update** in durable storage or an idempotency primitive supported downstream. When the business change and dedupe marker reside in **the same DB**, commit them in one transaction.

### 8.4. Inbox Retention Is Also Part of the Delivery Guarantee

If `processed_events` is retained for only 24 hours while a DLQ can be replayed after 30 days, an old message can bypass deduplication once its inbox row is purged. Therefore, design retention according to the **maximum retry/replay window and business requirements**, rather than purging inbox records purely by table size.

When dedupe state must expire after a period, enforce a policy rejecting overly stale events or validating business-state invariants, and document the guarantee boundary post-expiry.

## 9. Transactional Inbox: Executing Once Inside **One Database**

A case where a strong guarantee can be built is: the same `OrderPaid` event must never increment `paid_transition_count` twice inside the **same PostgreSQL database**. The condition is that recording `eventId` and mutating the order happen in **the same transaction**.

### 9.1. Lab Schema with Unique Constraint

```sql
CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    payment_status TEXT NOT NULL DEFAULT 'UNPAID',
    paid_transition_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS consumer_inbox (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

INSERT INTO orders (order_id, payment_status, paid_transition_count)
VALUES ('ORD-9001', 'UNPAID', 0)
ON CONFLICT (order_id) DO NOTHING;
```

`PRIMARY KEY (consumer_name, event_id)` ensures two concurrent consumers **cannot both commit a newly inserted processing record** for the same key pair. Including `consumer_name` allows independent services to validly process the same event without blocking each other.

In multi-tenant SaaS, if `event_id` is only unique per tenant, include `tenant_id` in the schema with key `(tenant_id, consumer_name, event_id)`, and authenticate tenant context before accessing the DB.

### 9.2. Idempotent Processing Transaction

```sql
BEGIN;

-- Application inspects the actual row count inserted.
INSERT INTO consumer_inbox (consumer_name, event_id, order_id)
VALUES ('order-payment-projector', 'evt-9001', 'ORD-9001')
ON CONFLICT (consumer_name, event_id) DO NOTHING;

-- Only when INSERT actually created exactly one new row:
UPDATE orders
SET payment_status = 'PAID',
    paid_transition_count = paid_transition_count + 1
WHERE order_id = 'ORD-9001'
  AND payment_status = 'UNPAID';

-- If an inbox row was just inserted yet UPDATE did not affect exactly one row,
-- the application must verify business invariants and ROLLBACK when appropriate.
COMMIT;
```

**Important:** This is **conditional application-driven SQL pseudo-flow**, not a claim that running those two SQL statements unconditionally deduplicates. On a duplicate, `INSERT ... ON CONFLICT DO NOTHING` returns **0** rows inserted; the application **must not execute the UPDATE**. On the first run, if `UPDATE` fails to affect one row, **roll back the inbox INSERT too** so the event is not falsely marked complete.

When two consumers handle `evt-9001` simultaneously, the unique constraint/transaction ensures one transaction wins; the other waits/observes the conflict per database rules and **skips the UPDATE** upon seeing the duplicate.

### 9.3. Distinguishing Effect-Once from Delivery-Once

```text
Delivery 1 evt-9001:
    inbox INSERT = 1
    orders UPDATE = 1
    DB COMMIT
    RabbitMQ ACK lost

Delivery 2 evt-9001:
    inbox INSERT = 0 (duplicate)
    no order UPDATE
    DB COMMIT/close transaction
    RabbitMQ ACK new delivery
```

RabbitMQ may have **delivered twice**, yet `paid_transition_count` incremented **exactly once**, provided transactions, unique constraints, and the absence of bypassing write paths hold.

In production, add payload hash/version verification, schema validation, tenant checks, business authorization, and order-state validation. Never ignore a producer emitting **the same event ID with a different payload**: this indicates a data bug or an attack and should not be silently accepted.

## 10. RabbitMQ Java Client: Idempotent Consumer and Ack After Commit

Example using Java 17+, RabbitMQ Java Client (`com.rabbitmq:amqp-client`), PostgreSQL JDBC, and Jackson Databind. The code shows a long-lived consumer on **a dedicated channel** with `basicQos`, manual ack, and a PostgreSQL transaction.

### 10.1. Topology and Input Data

```text
Exchange:       lab.orders.events       direct, durable
Routing key:    orders.paid
Queue:          lab.orders.paid.q       classic, durable
DLX:            lab.orders.dlx          direct, durable
DLQ:            lab.orders.failed.q     durable
DLX key:        orders.failed

Message ID:     evt-9001 (stable across retries)
Body:           {"eventId":"evt-9001","orderId":"ORD-9001","type":"OrderPaid"}
```

To try it:

- Set `RABBITMQ_URI` pointing to the lab RabbitMQ and right vhost; never commit passwords to code.
- Set `JDBC_URL`, `JDBC_USER`, `JDBC_PASSWORD` via environment/secrets.
- Run the two `CREATE TABLE` statements and `INSERT INTO orders` from Section 9 in a **dedicated lab PostgreSQL**.
- A durable classic queue is used for single-node illustration; for real HA, evaluate quorum queues with sufficient replicas/nodes. **Changing an existing queue's type** requires migration, not merely editing arguments.

### 10.2. Complete Illustrative Java Code

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ConnectionFactory;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.util.Map;
import java.util.concurrent.CountDownLatch;

public final class OrderPaidConsumer {
    private static final String QUEUE = "lab.orders.paid.q";
    private static final String EXCHANGE = "lab.orders.events";
    private static final String DLX = "lab.orders.dlx";
    private static final ObjectMapper MAPPER = new ObjectMapper();

    // True = new event updated business state and committed.
    // False = event was already processed by this service.
    static boolean applyOnce(String eventId, String orderId)
        throws Exception {
        try (java.sql.Connection db = DriverManager.getConnection(
            System.getenv("JDBC_URL"),
            System.getenv("JDBC_USER"),
            System.getenv("JDBC_PASSWORD")
        )) {
            db.setAutoCommit(false);
            try {
                int inserted;
                try (PreparedStatement stmt = db.prepareStatement(
                    "INSERT INTO consumer_inbox " +
                    "(consumer_name,event_id,order_id) " +
                    "VALUES (?,?,?) ON CONFLICT DO NOTHING"
                )) {
                    stmt.setString(1, "order-payment-projector");
                    stmt.setString(2, eventId);
                    stmt.setString(3, orderId);
                    inserted = stmt.executeUpdate();
                }

                if (inserted == 1) {
                    int updated;
                    try (PreparedStatement stmt = db.prepareStatement(
                        "UPDATE orders SET payment_status='PAID', " +
                        "paid_transition_count=paid_transition_count+1 " +
                        "WHERE order_id=? AND payment_status='UNPAID'"
                    )) {
                        stmt.setString(1, orderId);
                        updated = stmt.executeUpdate();
                    }
                    if (updated != 1) {
                        throw new IllegalStateException(
                            "Invalid order or wrong state: " +
                            orderId
                        );
                    }
                } else {
                    // Production: compare duplicate event ID content against
                    // stored orderId/payload hash to detect conflicts.
                }

                db.commit();       // both inbox and business effect
                return inserted == 1;
            } catch (Exception error) {
                db.rollback();     // do not persist inbox marker on failure
                throw error;
            }
        }
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (com.rabbitmq.client.Connection rabbit =
                 factory.newConnection("order-paid-consumer");
             Channel channel = rabbit.createChannel()) {

            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true
            );
            channel.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true
            );
            channel.queueDeclare(
                "lab.orders.failed.q", true, false, false, null
            );
            channel.queueBind(
                "lab.orders.failed.q", DLX, "orders.failed"
            );
            channel.queueDeclare(
                QUEUE, true, false, false,
                Map.of(
                    "x-dead-letter-exchange", DLX,
                    "x-dead-letter-routing-key", "orders.failed"
                )
            );
            channel.queueBind(QUEUE, EXCHANGE, "orders.paid");

            channel.basicQos(10);
            channel.basicConsume(
                QUEUE,
                false, // manual acknowledgement
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();
                    try {
                        String eventId =
                            delivery.getProperties().getMessageId();
                        if (eventId == null || eventId.isBlank()) {
                            throw new IllegalArgumentException(
                                "Missing messageId/eventId"
                            );
                        }
                        JsonNode body = MAPPER.readTree(
                            delivery.getBody()
                        );
                        String bodyEventId = body.path("eventId")
                            .asText("");
                        String orderId = body.path("orderId")
                            .asText("");
                        if (!eventId.equals(bodyEventId) ||
                            orderId.isBlank() ||
                            !"OrderPaid".equals(
                                body.path("type").asText("")
                            )) {
                            throw new IllegalArgumentException(
                                "Invalid message schema/identity"
                            );
                        }

                        boolean applied = applyOnce(eventId, orderId);
                        System.out.println(
                            applied ? "COMMITTED " + eventId
                                    : "DUPLICATE " + eventId
                        );
                    } catch (Exception processingError) {
                        // Demo: move error to DLQ for inspection, no hot
                        // requeue. Production: classify transient errors
                        // and design bounded backoff/retry.
                        if (channel.isOpen()) {
                            channel.basicNack(tag, false, false);
                        }
                        return;
                    }

                    // Ack must sit outside the business error catch.
                    // If ack fails due to network loss, DO NOT nack the old tag;
                    // broker can redeliver and inbox will dedup.
                    channel.basicAck(tag, false);
                },
                consumerTag -> { }
            );
            new CountDownLatch(1).await(); // keep consumer alive
        }
    }
}
```

### 10.3. Why Place Ack **After** `applyOnce`?

- If the transaction **rolls back before commit**, the consumer does not ack success; the demo rejects `requeue=false` to inspect in DLQ. Production requires retries for transient errors.
- If the transaction **commits successfully** yet the ack does not reach the broker, the message can redeliver. Next time `INSERT ... ON CONFLICT DO NOTHING` inserts 0 rows; the consumer skips the UPDATE and acks the new delivery.
- If the producer **publishes an extra copy** with the same `eventId`, the inbox still prevents repeated UPDATEs, even with `redelivered=false`.
- With two concurrent consumers, the **DB unique constraint** decides exactly one new insert, rather than a non-atomic check-then-insert in RAM.

In the demo code, `applyOnce` opens a fresh JDBC connection per delivery for readability; production should use a connection pool, timeouts, metrics, and proper shutdown procedures. For invalid schemas, never ACK as "fake success"; routing to a DLQ must pair with read/replay access controls, retention, and sensitive-data protections.

### 10.4. Publisher Sending the Same Event Twice

A Java publisher with an open `Channel` and declared topology can send the event:

```java
import com.rabbitmq.client.AMQP;
import java.nio.charset.StandardCharsets;

String json = """
    {"eventId":"evt-9001","orderId":"ORD-9001","type":"OrderPaid"}
    """;
AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
    .messageId("evt-9001")
    .contentType("application/json")
    .deliveryMode(2)
    .build();

channel.confirmSelect();
channel.basicPublish(
    "lab.orders.events", "orders.paid", true,
    props, json.getBytes(StandardCharsets.UTF_8)
);
channel.waitForConfirmsOrDie(5_000);
```

Republish the **same** `evt-9001` in the lab to watch the consumer log `DUPLICATE` while `paid_transition_count` remains 1. When using `mandatory=true`, production must also handle `basic.return` to detect unroutable messages; a publisher confirm ACK does not prove the event entered the expected queue.

For external APIs like a payment provider, **never invoke the charge directly inside `applyOnce` and assume the local DB transaction covers that API**. Use idempotency keys and the workflow described later.

## 11. Spring AMQP: `@Transactional` and Container Ack Timing

Spring AMQP reduces boilerplate when receiving messages, yet you must understand **two distinct ACK modes**:

- AMQP `autoAck=true`: broker **does not wait** for consumer processing; process loss after delivery can lose work.
- Spring `AcknowledgeMode.AUTO`: listener container **acks after the method completes normally** per framework semantics. It is not AMQP `autoAck=true`.
- Spring `AcknowledgeMode.MANUAL`: listener code calls `basicAck`/`basicNack` with the proper channel and delivery tag.

### 11.1. Business Service with Its Own Transaction

Assume a Spring Boot project with Spring JDBC, a DB-matching transaction manager, Jackson, and Spring AMQP. We keep the same schema from Section 9:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPaidProjectionService {
    private final JdbcTemplate jdbc;

    public OrderPaidProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean applyOnce(String eventId, String orderId) {
        int inserted = jdbc.update(
            "INSERT INTO consumer_inbox " +
            "(consumer_name,event_id,order_id) VALUES (?,?,?) " +
            "ON CONFLICT DO NOTHING",
            "order-payment-projector", eventId, orderId
        );
        if (inserted == 0) {
            // Already recorded in a previous successful transaction.
            // Production: verify payload/version when eventId matches.
            return false;
        }

        int updated = jdbc.update(
            "UPDATE orders SET payment_status='PAID', " +
            "paid_transition_count=paid_transition_count+1 " +
            "WHERE order_id=? AND payment_status='UNPAID'",
            orderId
        );
        if (updated != 1) {
            throw new IllegalStateException(
                "Order does not exist or invalid transition"
            );
        }
        // Transaction commits when proxy method returns normally.
        return true;
    }
}
```

Put `@Transactional` on a **service bean invoked by the listener from another bean** so transactions run through the Spring proxy; do not place it on private/self-invoked methods assuming the annotation opens a transaction.

On SQL errors, the propagating exception rolls back **both the inbox marker and the UPDATE**. If the event was already processed, `inserted=0` skips the side effect. When two workers handle duplicates concurrently, the unique constraint/DB transaction preserves consistency.

### 11.2. `AUTO` Acknowledgement Listener

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderPaidListener {
    private final OrderPaidProjectionService service;
    private final ObjectMapper mapper;

    public OrderPaidListener(
        OrderPaidProjectionService service,
        ObjectMapper mapper
    ) {
        this.service = service;
        this.mapper = mapper;
    }

    @RabbitListener(queues = "lab.orders.paid.q")
    public void receive(Message message) throws Exception {
        String eventId = message.getMessageProperties().getMessageId();
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing eventId");
        }

        JsonNode root = mapper.readTree(message.getBody());
        String orderId = root.path("orderId").asText("");
        if (!eventId.equals(root.path("eventId").asText("")) ||
            orderId.isBlank() ||
            !"OrderPaid".equals(root.path("type").asText(""))) {
            throw new IllegalArgumentException("Invalid schema or eventId");
        }

        service.applyOnce(eventId, orderId);
        // Once @Transactional in service commits successfully,
        // listener returns; AUTO container acks per its rules.
    }
}
```

Example Spring Boot configuration:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        default-requeue-rejected: false
```

**Do not blindly set `default-requeue-rejected=false` in production**: when the listener throws an exception, the container may reject/nack without requeue and the message only goes to a DLQ if the topology has a valid DLX. Transient DB errors require retries with backoff/limits; if DLX is missing, messages can be dropped. Retry/error-handler configuration must align with your DLQ strategy.

**Key point:** `@Transactional` protects **the DB operations** it manages. When the service returns after commit yet the container ack has not reached the broker, redelivery can still happen. The inbox makes redelivery safe; the annotation does not automatically make two systems one exactly-once unit.

### 11.3. Manual Acknowledgement When Finer Control Is Needed

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualOrderPaidListener {
    private final OrderPaidProjectionService service;
    private final com.fasterxml.jackson.databind.ObjectMapper mapper;

    public ManualOrderPaidListener(
        OrderPaidProjectionService service,
        com.fasterxml.jackson.databind.ObjectMapper mapper
    ) {
        this.service = service;
        this.mapper = mapper;
    }

    @RabbitListener(
        queues = "lab.orders.paid.q",
        ackMode = "MANUAL"
    )
    public void receive(Message message, Channel channel)
        throws Exception {
        long deliveryTag =
            message.getMessageProperties().getDeliveryTag();
        try {
            String eventId =
                message.getMessageProperties().getMessageId();
            String orderId = mapper.readTree(message.getBody())
                .path("orderId").asText("");
            if (eventId == null || eventId.isBlank() ||
                orderId.isBlank()) {
                throw new IllegalArgumentException("Invalid schema");
            }
            service.applyOnce(eventId, orderId);
        } catch (Exception processingError) {
            // Demo: park errors for inspection; needs DLX/DLQ.
            // Production: distinguish transient/permanent, bounded retries.
            if (channel.isOpen()) {
                channel.basicNack(deliveryTag, false, false);
            }
            return;
        }

        // Outside business catch block: never nack again if ack fails.
        channel.basicAck(deliveryTag, false);
    }
}
```

This is an **alternative** to the `AUTO` listener; do not register both listener classes on the lab queue simultaneously if you want a clean, predictable test scenario. If `basicAck` fails with a lost channel, **do not call `basicNack` with the old tag on a different channel**; leave the delivery unacknowledged for the broker to redeliver and let the new consumer rely on the inbox.

### 11.4. Why Is `multiple=true` Ack Especially Dangerous Under Concurrent Processing?

With multiple concurrent tasks on a single channel, calling:

```java
channel.basicAck(deliveryTag, true);
```

acks **every unacked delivery with tag ≤ `deliveryTag` on that channel**, including earlier tasks that **have not committed yet**. That can cause lost work. Prefer `multiple=false` for independently processed deliveries; never infer earlier messages finished merely from tag order.

## 12. Transactional Outbox: Avoiding Event Loss on the Publisher Side

An inbox solves **consumption duplicates**. Yet a gap remains on the emission side: the service commits `orders` to the DB and crashes **before calling `basicPublish`**. No message ever exists for the consumer to receive, even if the publisher uses confirms on normal sends.

### 12.1. Transactional Outbox Moves the Event into the Same DB Transaction

```mermaid
sequenceDiagram
    autonumber
    participant API as Order API
    participant DB as Orders DB + Outbox
    participant D as Outbox dispatcher
    participant MQ as RabbitMQ
    participant C as Consumer
    API->>DB: BEGIN, write Order + Outbox event
    API->>DB: COMMIT both in one transaction
    D->>DB: Read bounded pending batch
    D->>MQ: Publish (stable eventId)
    MQ-->>D: Publisher confirm ACK + not returned
    D->>DB: Mark outbox broker-accepted
    MQ->>C: Deliver event
    C->>C: Inbox + idempotent business commit
    C-->>MQ: Consumer ACK
```

In the DB:

```sql
CREATE TABLE IF NOT EXISTS outbox_events (
    event_id TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    broker_accepted_at TIMESTAMPTZ
);
```

The application creates the order and an outbox event **in the same transaction**:

```sql
BEGIN;
INSERT INTO orders (order_id, payment_status)
VALUES ('ORD-NEW-1', 'UNPAID');
INSERT INTO outbox_events (event_id, event_type, payload)
VALUES (
    'evt-order-new-1',
    'OrderCreated',
    '{"eventId":"evt-order-new-1","orderId":"ORD-NEW-1"}'
);
COMMIT;
```

**Illustrative syntax only:** in real systems, order table columns must match the application schema; test values must never run against production DBs. Against the table from Section 9, `paid_transition_count` has a default so the INSERT is accepted.

If the process crashes after `COMMIT` but before publishing, the outbox row persists for the dispatcher to continue. If the broker receives the message yet the confirm is lost, the dispatcher can resend the **same `eventId`**, and the consumer inbox blocks duplicate side effects.

### 12.2. Outbox Does Not Guarantee Exactly-Once Publishing

If a dispatcher follows this sequence:

```text
Publish evt-9001 → RabbitMQ records → ACK reaches dispatcher
Dispatcher crashes before UPDATE outbox status='SENT'
Restart → sees outbox still PENDING → publishes evt-9001 again
```

then the broker may receive **two publishes**, even though the outbox prevented **dropping the event**. An outbox generally targets **at-least-once publication**; the consumer inbox/idempotency is what keeps business effects safe.

`SENT` status should be recorded **after** the publisher receives a valid confirmation and verifies mandatory returns / routing contracts. On confirm timeout, mark for reconciliation instead of generating a new business event ID.

### 12.3. Dispatchers Must Also Bound Load

A large outbox cannot allow a dispatcher to load all `PENDING` rows onto the heap and publish without limits. Apply:

- Bounded batches/pages, e.g., tens or hundreds of rows matched to measured capacity.
- A cap of N publishes **awaiting confirm** and a total payload byte limit.
- Proper row claiming or locking when multiple dispatchers compete; avoid uncontrolled double-dispatch.
- Retries with backoff, deadlines, alerts on unsent row age, and a DLQ/parking workflow if an event is unroutable.
- Preserve business `eventId` across attempts; each send can carry a distinct `publishAttemptId` to correlate confirms/returns.

**Remember:** outbox + inbox is a practical way to achieve idempotent business outcomes with RabbitMQ at-least-once, not a claim that the network transmitted exactly one frame.

## 13. When Business Calls External APIs: No Shared Transaction Saves You

### 13.1. Payments, Emails, and Webhooks Do Not Roll Back with Your Database

A transactional inbox works well when both the side effect and dedupe marker live inside **one DB transaction**. But if a consumer does:

```text
1. Call paymentProvider.capture(...)
2. Write DB order = PAID
3. Commit DB
4. basic.ack
```

then these scenarios can occur:

- The provider **captured the payment**, yet the HTTP response was lost. The consumer times out not knowing whether the charge happened.
- The provider captured the payment, yet the local DB failed before commit; redelivery calls the provider again and may double-charge.
- The local DB recorded email sent, yet the email provider timed out; mail may already have been sent and retrying sends a second email.

**A PostgreSQL transaction cannot undo an HTTP request already processed by a provider.** Even if you write the inbox properly and ack after commit, placing a remote side effect in an unsafe position still causes duplicates.

### 13.2. Business Operation ID Must Travel with Retries

Example for payment capture:

```json
{
  "eventId": "evt-pay-capture-100",
  "paymentOperationId": "payop-7721",
  "orderId": "ORD-9001",
  "amountMinor": 125000,
  "currency": "VND"
}
```

`eventId` represents the message/business event; `paymentOperationId` represents **one immutable capture operation**. On retry or redelivery, keep the same `paymentOperationId`; never generate a new ID when retrying the **same payment intent**.

If the payment provider supports an **idempotency key**, send the same key per the provider's rules while ensuring amount/currency/merchant stay unchanged:

```text
POST /capture
Idempotency-Key: payop-7721
amountMinor: 125000
currency: VND
```

This is merely an **illustrative HTTP contract description**, not a real endpoint or a guarantee that every provider supports this header/semantics. Provider documentation governs idempotency-key retention, account scope, duplicate responses, mismatched-payload errors, and status lookup APIs.

### 13.3. State Machine for Unknown-Outcome Remote Side Effects

```mermaid
flowchart TD
    A["Receive CapturePayment<br/>stable operationId"] --> B{"Final state already exists<br/>for operationId?"}
    B -->|Already CAPTURED| ACK["Do not call provider again<br/>ACK delivery"]
    B -->|Unknown / unprocessed| P["Record/claim operation under control"]
    P --> CALL["Call provider with idempotency key"]
    CALL --> R{"Definite response?"}
    R -->|Success| COM["Commit CAPTURED + result<br/>in DB"]
    COM --> ACK
    R -->|Definite failure| F["Record failed/compensate<br/>per business logic"]
    F --> ACK2["ACK or DLQ per contract"]
    R -->|Timeout / UNKNOWN| U["Query provider/reconcile<br/>never charge blindly with new ID"]
    U --> B
```

If a provider **does not** support idempotency, the system needs alternatives such as status lookup by operation reference, locking/serializing business operations, and reconciliation; absolute guarantees may still be unattainable if the external API lacks sufficient information. Document that limitation in SLAs and business support procedures.

### 13.4. Do Not Confuse "Write DB Once" with "Call API Once"

A consumer might use an inbox to ensure only one DB row updates yet **still call the provider twice** if the call sits **before** the dedupe transaction or outside the state machine.

A sound design separates:

1. **Dedupe/claim operation:** durable action keyed by `paymentOperationId`.
2. **Remote call:** uses idempotency key, timeouts, and retry policy.
3. **Reconciliation:** on `UNKNOWN` outcomes, look up status before issuing a new request.
4. **Commit final state:** persist provider reference/result, allowing only valid state transitions.
5. **Consumer acknowledgement:** ACK after consumer work finishes safely or is durably handed off.

Never treat a consumer ACK as proof the provider ran only once; business proof lives in **business state + provider confirmation/reference**.

## 14. RabbitMQ Durability, Quorum, Retries, DLQ, and Streams Do Not Replace Effect-Once

### 14.1. Durable Classic Queues and Persistent Messages

A classic queue declared `durable=true` preserves its definition across broker restarts. For messages requiring durable storage, `deliveryMode=2` is typically used alongside publisher confirms. Yet queue durability **does not confirm** the recipient committed its transaction. If the consumer has not ACKed when the connection closes, the broker can redeliver.

Furthermore, if messages hit TTL, the queue reaches max length/overflow, DLX/alternate routing applies, or someone purges the queue, data can be removed/moved by policy. **At-least-once is conditional**, not an unconditional promise regardless of topology.

### 14.2. Quorum Queues: Majority and Redelivery Capability

Quorum queues maintain replicated state using Raft; with three members, a majority of two healthy communicating members is needed to sustain quorum-requiring operations. This improves availability/durability across node failures **within reasonable replica bounds**, without forming a transaction with an external DB.

```text
Quorum queue has majority
    → receives message and confirms per quorum semantics
    → delivers message to consumer
    → consumer commits DB
    → connection drops before broker ACK
    → message can still redeliver even though queue is safely replicated
```

In supported RabbitMQ versions, a quorum queue's **delivery limit** bounds how many times a message can be redelivered/requeued in poison-message scenarios. That can cause messages to be dead-lettered or dropped depending on topology; do not assume `at-least-once` means **infinite retries** until a consumer succeeds. Monitor retry attempts, DLQs, `delivery-limit`, and queue policies.

### 14.3. Dead-Lettering and Retries Do Not Turn Delivery into Exactly-Once

On processing failure, a consumer can:

```java
channel.basicNack(deliveryTag, false, true);  // requeue
channel.basicNack(deliveryTag, false, false); // reject, possibly DLX
```

Calling `basicNack(..., requeue=true)` can cause immediate redelivery, triggering a **hot retry loop**, spiking database load, and reordering processing. Nacking `requeue=false` can route to a dead-letter exchange if properly configured; otherwise, the message may be dropped.

A sound strategy normally requires:

- **Error classification:** permanent schema/permission errors vs transient DB timeouts.
- **Bounded retries and backoff:** avoid infinite loops.
- **DLQ/parking:** holds unprocessable messages with dedicated access controls and retention.
- **Safe replay:** preserves the original `eventId`/business operation key and checks idempotency.
- **Observability:** dead-letter reasons, retry counts, message age, and alert thresholds.

A DLQ aids **investigation and error recovery**; it does not eliminate duplicates. An operator redriving a message that actually succeeded before its ACK was lost must still be kept safe by the inbox.

### 14.4. Streams: Offset/Retention Is a Different Model

RabbitMQ streams allow multiple consumers to read records by offset and replay while records remain within retention. Reading a record **does not delete it** the way ACKing removes a message in classic/quorum queues.

Writing/checkpointing an offset:

- Records how far a reader has progressed per the client contract.
- **Does not prove** external side effects completed exactly once.
- If the consumer commits DB and crashes before saving the offset, it may re-read the record.
- If it saves the offset before committing DB and crashes, it may skip an unprocessed record.

Thus **the "commit side effect vs save offset" window has the same structure as "commit DB vs consumer ACK."** Use idempotency/transactions and proper checkpoint ordering; do not blindly apply classic/quorum `basicAck` assumptions to stream-native consumers.

### 14.5. Security and Tenant Isolation Are Prerequisites for Business Correctness

A shared-queue consumer may receive messages from multiple tenants. If `tenantId` is taken solely from unvalidated JSON, a delivery that is **100% valid at the AMQP level** could still update the **wrong tenant database**, violating business correctness.

For "once and to the right target" to hold:

- Derive tenant context from a trusted source; validate schema, authorization, and business operation IDs.
- Include `tenant_id` in the inbox key if IDs are only unique per tenant.
- Enforce least-privilege vhost/RabbitMQ permissions (`configure`, `write`, `read`), TLS, and secret managers.
- Never log payment bodies, tokens, passwords, or full credential-bearing URIs just to debug duplicates.

Routing to the right queue does not guarantee correct authorization or correct exactly-once effect.

## 15. Lab: Proving Duplicate Deliveries Yield a Single Business Effect

**Safety scope:** run only on **dedicated lab** RabbitMQ and PostgreSQL instances. Never kill production consumers, purge/delete real queues, or use real payment data. RabbitMQ Management UI is typically at `http://localhost:15672` when enabled; the Java client typically connects via AMQP on `5672` (or a TLS listener configured by your environment).

### 15.1. Preparing Topology, DB, and Publisher

1. Create topology `lab.orders.events`, `lab.orders.paid.q`, and DLX/DLQ per Section 10, or run the topology-declaring code from that section.
2. Run the `orders` and `consumer_inbox` table creation statements from Section 9 in the lab PostgreSQL.
3. Seed `ORD-9001` with `UNPAID` and `paid_transition_count=0`.
4. Ensure no third consumer exists and no TTL/overflow policy removes messages prematurely.
5. Prepare a publisher with stable `messageId=evt-9001` and publisher confirms. For `mandatory=true`, attach a return listener to spot routing errors.

Only when lab consumers are completely stopped and no critical data remains, reset via:

```sql
DELETE FROM consumer_inbox
WHERE consumer_name = 'order-payment-projector'
  AND event_id = 'evt-9001';

UPDATE orders
SET payment_status = 'UNPAID',
    paid_transition_count = 0
WHERE order_id = 'ORD-9001';
```

**Never run reset queries on production**: they intentionally wipe dedupe markers and mutate business state.

### 15.2. Experiment A — Publishing the Same Event ID Twice

1. Start the idempotent consumer.
2. Publisher sends `evt-9001` and waits for a valid confirm.
3. Publisher sends **a second time with the same `eventId`**, even with identical `messageId` on both AMQP messages.
4. Observe consumer logs: one `COMMITTED`, one `DUPLICATE` (order may vary with concurrency).
5. Inspect DB:

```sql
SELECT order_id, payment_status, paid_transition_count
FROM orders
WHERE order_id = 'ORD-9001';

SELECT consumer_name, event_id, order_id, processed_at
FROM consumer_inbox
WHERE event_id = 'evt-9001';
```

**Expected:** `payment_status=PAID`, `paid_transition_count=1`, and exactly one inbox row for `order-payment-projector/evt-9001`, despite **two publishes**. This comes from the database transaction/unique constraint, not RabbitMQ deduplicating automatically.

### 15.3. Experiment B — Crash Before COMMIT

1. Reset lab data; ensure the queue is clean or use a fresh event ID and matching order.
2. Set a debugger breakpoint inside `applyOnce` **after UPDATE but before `db.commit()`**.
3. Publish the event once. While paused at the breakpoint, observe `messages_unacknowledged` rise.
4. Force-stop **only the lab consumer process**, closing the DB connection and rolling back the uncommitted transaction.
5. Wait for RabbitMQ to detect the closed connection/channel and requeue the unacked message.
6. Restart the consumer and let the transaction commit and ack.

**Expected:** no inbox row remains from the aborted transaction; the next attempt runs INSERT+UPDATE and commits once. The redelivered event may carry `redelivered=true`, yet **the redelivered flag does not indicate whether the prior attempt committed**.

If the debugger closes the channel differently from a process crash, redelivery timing may differ. Watch consumer acknowledgement timeouts/heartbeats if pausing for too long.

### 15.4. Experiment C — Crash After COMMIT, Before ACK

1. Reset lab data and stop any other consumers.
2. Set a breakpoint **right before `channel.basicAck(tag,false)`**, after `applyOnce` has returned normally.
3. Publish the event. While paused, verify the DB already contains one inbox row and `paid_transition_count=1`.
4. Force-stop the lab consumer **before calling ACK**.
5. RabbitMQ requeues and a new consumer can pick it up.
6. The new consumer checks the inbox, detects the duplicate, **skips UPDATE**, and ACKs the new delivery.

**Expected:** the message is delivered at least twice, yet the DB shows **one business transition**. This directly proves: **acknowledgement alone does not ensure business exactly-once; inbox/transaction blocks duplicate side effects**.

### 15.5. Experiment D — Ack Before COMMIT (Intentionally Flawed)

In a separate test consumer, **swap the order**:

```java
channel.basicAck(deliveryTag, false); // INTENTIONALLY WRONG
// Simulate a crash here before the DB transaction.
applyOnce(eventId, orderId);
```

Run only against disposable lab queues/data. Once the broker processes the ack and the consumer is killed before DB commit, the queue has no unacked delivery left to redeliver while the order remains `UNPAID`.

**Expected:** likely **lost work**. This does not prove ACK achieves exactly-once; it proves early ack turns at-least-once into business data loss.

### 15.6. Experiment E — Lost Publisher Confirm, Resend Same Event

Reproducing a confirm loss at the exact millisecond depends on network timing and is hard to stabilize. Rather than shutting down production nodes, **simulate its consequence** in the lab:

1. Keep the consumer idempotent.
2. Publisher calls `basicPublish` for `evt-9001` and awaits broker confirm.
3. Pretend the application **failed to persist the confirm result** (simulating an app crash before updating the outbox); republish the **same `eventId`**.
4. Verify the DB effect still applies only once.

This experiment proves the system tolerates two publishes; it **is not** a true TCP packet-loss/ACK-loss simulation. To study real network faults, use an isolated network fault-injection environment with metrics and rollback capability.

### 15.7. Experiment F — Two Competing Consumers on the Same Event

1. Run two independent lab consumer instances reading from the same queue with appropriate `prefetch`.
2. Publish multiple copies of `evt-9001` closely together.
3. Observe the PostgreSQL unique constraint allowing only one new `INSERT` to commit while the other instance treats it as duplicate.
4. After consumers ACK, verify `Ready=0` and `Unacked=0` when no other messages remain.

**Expected:** never use check-then-insert in RAM. **Database unique constraints** are what resolve concurrent consumer races.

### 15.8. Results Table to Record

| Experiment | Duplicate delivery possible? | DB business effect | Cause of protection / failure |
|---|---|---|---|
| A: two publishes | Yes | **Once** | Inbox / unique constraint |
| B: crash before commit | Yes | **Once after retry** | Transaction rollback + redelivery |
| C: crash after commit, before ACK | Yes | **Once** | Inbox blocks reprocessing |
| D: ack before commit | Not necessarily redelivered | **Possibly 0 times** | Flawed design causes lost work |
| E: publisher retry | Yes | **Once** | Stable event ID + inbox |
| F: two competing consumers | Yes | **Once** | Atomic uniqueness in DB |

**Remember:** lab success proves the invariant only within the **scope of the test database**. It **does not** prove an external payment API was called once or that the broker never delivers duplicates.

## 16. Operations: Observing the Right Metrics and Diagnosing Duplicates/Loss

### 16.1. Metrics Across Layers

| Metric / metric group | Observation layer | Question answered |
|---|---|---|
| Publisher attempts and confirm ACK/NACK/timeout | Publisher application | How many times was an event sent; are any attempts `UNKNOWN`? |
| Mandatory returns / `NO_ROUTE` | Publisher / exchange | Are events failing to route to any queue? |
| `messages_ready` | RabbitMQ queue | How many messages are awaiting delivery? |
| `messages_unacknowledged` | RabbitMQ queue | How many deliveries were sent without broker ack yet? |
| Deliver, ack, nack, redelivery rates | RabbitMQ / consumer | At what rate are workers processing/requeuing? |
| Inbox insert success / duplicate count | Application / DB | How many new events vs safely skipped duplicates? |
| Business transaction commit / rollback rate | Application / DB | Are side effects actually completing? |
| Outbox pending rows and oldest age | Application / DB | Are committed events stuck waiting to be published? |
| Remote operation `UNKNOWN` / reconciled | Payment / email integration | Are external side effects left in an unknown state? |
| DLQ depth, retry attempts, dead-letter reasons | RabbitMQ | Are there poison messages or retry loops? |
| Quorum leader / replica health | RabbitMQ cluster | Does the queue have a healthy majority and availability? |
| Heap/GC, connections, prefetch, consumer capacity | Application / broker | Are backlogs or blocked consumers causing timeouts? |

Metric names like `consumer.inbox.duplicate` are **application instrumentation suggestions**; RabbitMQ does not emit all of them by default. Do not create a time series per event ID or operation ID due to extreme cardinality; use access-controlled, masked structured logs/traces instead.

### 16.2. Symptom Analysis

| Symptom | Likely cause | How to verify |
|---|---|---|
| Same `eventId` delivered twice | Lost consumer ACK, closed channel, nack requeue, or publisher retry | Compare publisher attempts, `redelivered`, inbox |
| `redelivered=false` yet inbox sees duplicate | Two publishes or fresh replay | Compare `messageId`, outbox history, publish attempt IDs |
| DB updated twice for same event | Missing unique constraint, transaction excludes side effect, cache race | Inspect SQL, isolation level, dedupe key, and DB logs |
| DB not updated yet queue is empty | Ack before commit, `autoAck`, reject without DLX, TTL/overflow/purge | Check ack mode, confirms, DLX, DB commit logs |
| Messages keep returning and backlog grows | Hot nack requeue, DB/provider outage, consumer timeout | Inspect retry policy, latency, ack timeout, and DLQ |
| `unknown delivery tag` error | Double ack, ack on wrong channel, uncontrolled `multiple=true` | Log channel ID/tag and audit ack calls |
| Quorum queue recently changed leader, duplicates appear | UnACKed deliveries during failover window | Check quorum health, inbox dedupe, reconnects |
| Outbox `PENDING` yet consumer already processed | Dispatcher got publish ACK then crashed before marking `SENT` | Retry same event ID; do not create a new business operation |
| Remote provider succeeded yet DB not updated | Lost HTTP response, DB failed after remote call | Query provider by operation ID, reconcile before retry |

### 16.3. Checklist for Investigating a "Double-Executed" Transaction

1. **Are the business operation IDs identical?** Two records sharing an event ID differ from two distinct valid commands.
2. **How many times did the producer publish?** Any timeout/lost confirm, outbox replay, or duplicate source command?
3. **How many times did the broker deliver?** Any consumer redelivery, channel recovery, lost ack, or nack requeue?
4. **When did the database commit?** Was an inbox marker written before ACK, or was there a rollback or two-consumer race?
5. **Is the dedupe key scoped properly?** Event ID, tenant ID, consumer name, payment operation ID?
6. **Which idempotency key did the external provider receive?** Is there a reference to reconcile unknown outcomes?
7. **Were there DLX transfers, retries, manual replays, or stream replays?** Did they preserve the original event ID?
8. **Was there an early ack or `multiple=true`?** That could drop uncommitted deliveries or confuse state.

Checking `Ready=0` or a "consumer success" log alone is never enough to confirm exactly-once or diagnose duplicates.

## 17. Self-Assessment Questions, Checklist, and Conclusion

### 17.1. Questions to Answer Correctly

**Q1.** A consumer uses `autoAck=true`, receives `ChargeCard`, and crashes before calling the payment provider. Does the broker guarantee redelivery?

**Answer:** No. Auto-ack does not wait for business processing to succeed. This risks **lost work**, not exactly-once.

**Q2.** A consumer uses manual ack, commits the database successfully, and crashes right before `basic.ack`. Is RabbitMQ allowed to redeliver the message?

**Answer:** Yes. The broker does not know the delivery finished. If the side effect is not idempotent, the new delivery can duplicate business execution.

**Q3.** A consumer calls `basicAck`, it returns normally, and TCP disconnects immediately after. Can we be certain the broker processed the ack?

**Answer:** No. Consumer acknowledgement has no ack-of-ack. Expect both possibilities and rely on business idempotency on redelivery.

**Q4.** A message arrives with `redelivered=false`. Does that prove `eventId` was never processed?

**Answer:** No. It may be a second publish of the same event after the producer lost a confirm. Dedupe by event/business key, never by `redelivered` alone.

**Q5.** Two consumers simultaneously receive two copies of `evt-9001`. Both run `if (!cache.contains(id))`. Is only one guaranteed to update the DB?

**Answer:** No. Both can see a cache miss. Use **unique constraints + transactions** or atomic conditional updates in durable storage.

**Q6.** A transactional inbox recorded `evt-9001` in the same DB transaction as `orders.payment_status=PAID`. After commit but before broker ack, the consumer crashes. How is the redelivery handled?

**Answer:** The new consumer sees the duplicate event ID, **skips the UPDATE**, and ACKs the new delivery. RabbitMQ still redelivers, yet the DB effect does not repeat.

**Q7.** An event-emitting service uses an outbox. After publisher confirm ACK but before marking the outbox row `SENT`, the dispatcher crashes. Can two publishes occur?

**Answer:** Yes. After restart, the dispatcher may resend the row still marked `PENDING`. Outbox prevents dropping events; consumer inbox/idempotency blocks duplicate effects.

**Q8.** A quorum queue has three replicas, holds majority, and confirmed the publish. The consumer commits the database and loses the ack. Does quorum eliminate business duplicates?

**Answer:** No. Replication protects queue state; it does not combine DB commit and consumer ack into one atomic transaction.

**Q9.** A consumer uses Spring `@Transactional` on a DB-updating service. The listener returns after commit and the container ACKs. Is that already exactly-once?

**Answer:** Not conclusively. The DB transaction and broker ack remain independent; crashing between them can cause redelivery. Transactional inbox and business invariants are still required.

**Q10.** A provider processed `CapturePayment`, yet the HTTP response timed out. Is it safe for the consumer to retry with a new `paymentOperationId`?

**Answer:** No. That can create two charges. Keep the same idempotency key if supported by the provider, query status by reference, and reconcile unknown outcomes.

**Q11.** Why not use `deliveryTag` as the primary key of `processed_events`?

**Answer:** Tags are channel-scoped; on redelivery over a new channel, the tag changes. The key must represent the stable event/business operation.

**Q12.** If inbox records are kept for only one day while a DLQ is replayed after a month, what is the risk?

**Answer:** Old events can be treated as new once their dedupe markers expire, causing duplicate side effects. Align retention with replay windows or validate durable business state/operation history.

### 17.2. Mini Design Exercise

Design a consumer handling `ReserveInventory` with fields:

```json
{
  "eventId": "evt-inv-1001",
  "tenantId": "tenant-a",
  "reservationOperationId": "reserve-551",
  "orderId": "ORD-1001",
  "sku": "SKU-ABC",
  "quantity": 2
}
```

Explain in writing:

1. Which dedupe key protects the **event** and which protects **a single inventory reservation** if the producer accidentally emits two event IDs for the same operation?
2. How should the transaction simultaneously decrement `available_quantity`, write the reservation record, and avoid recording "processed" when stock is insufficient?
3. If the reservation committed yet the consumer ack was lost, what will the redelivery do?
4. If a downstream warehouse API must be called, what do you do when HTTP times out and the warehouse may have reserved the stock?
5. Where do you place retries, DLQ, timeouts, and tenant permissions?

**Solution hint:** Use `(tenant_id, consumer_name, event_id)` for the inbox and unique `(tenant_id, reservation_operation_id)` for the inventory reservation. A single DB transaction runs conditional `UPDATE` on inventory `WHERE available_quantity >= quantity`, inserts the reservation and inbox rows, and rolls back completely if stock is short. Ack only after commit; on redelivery, check reservation/inbox and do not decrement inventory again. Remote APIs need idempotency keys and separate reconciliation. Tenant context must be authenticated rather than trusting the JSON body alone.

### 17.3. Checklist Before Claiming a System Is "Exactly-Once"

- [ ] **Define scope:** does "once" apply to a delivery, DB transition, charge, email, or business operation?
- [ ] Distinguished publisher confirm, mandatory returns, consumer ack, and business commit.
- [ ] Publisher has confirms/returns, timeout handling, stable event IDs, and an outbox where DB-commit loss must be prevented.
- [ ] Consumer uses appropriate ack mode; never acks before business transaction commit / durable handoff.
- [ ] Idempotency exists by **event ID and/or business operation ID** scoped properly to tenant/service.
- [ ] Inbox marker and same-DB business effect commit in **one transaction** with unique constraints; no in-RAM check-then-act.
- [ ] External API side effects use provider-supported idempotency keys/reconciliation or documented limits.
- [ ] Tested crashes before commit, after commit before ack, lost ack, publisher retry, and two competing consumers.
- [ ] Bounded retries, backoff, DLX/DLQ, retention, and safe replay procedures exist; no hot requeues.
- [ ] Selected queue type, durability, persistent messages, quorum replicas, and TTL/overflow matching actual storage needs.
- [ ] Graceful shutdown, prefetch/in-flight limits, consumer acknowledgement timeout monitoring, and broker alarms in place.
- [ ] Verified authz/tenant isolation, secrets protection, TLS, logs, and sensitive data handling.
- [ ] Monitoring tracks business commits, inbox duplicates, outbox pending, unknown publisher confirms, and redeliveries—not just `Ready=0`.
- [ ] SLAs/contracts state only what was verified within the defined scope, without extrapolating to all downstream systems.

### 17.4. Recommended References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): independence of the two acknowledgement types, redelivery, and publisher confirms.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): network/node failures, message recovery, and confirm uncertainty.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, delivery limits, and quorum queue limitations.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter triggers and routing conditions.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): limiting unacked deliveries and backpressure.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers, acknowledgement modes, and version-specific error handling.

### 17.5. Conclusion

**Acknowledgements only confirm a RabbitMQ protocol step, not a transaction spanning business state.** ACKing too early can lose work; committing then ACKing can trigger redeliveries on connection loss; losing a publisher confirm can leave two publishes in the broker. These are normal conditions that designs must withstand.

For RabbitMQ systems with strict correctness requirements, the practical model is typically:

```text
Transactional outbox
  → at-least-once publish + publisher confirm
  → durable/quorum queue + manual consumer acknowledgement
  → transactional inbox + idempotent business effect
  → ACK after commit
  → retry/DLQ/reconciliation on unknown outcomes
```

**It is possible to achieve "business side effects applied once within a defined scope" even when the same message is delivered multiple times.** Yet it must be proven via **proper business keys, transactions, idempotency, failure-window testing, and external reconciliation**—not merely by spotting `basic.ack` in a log.

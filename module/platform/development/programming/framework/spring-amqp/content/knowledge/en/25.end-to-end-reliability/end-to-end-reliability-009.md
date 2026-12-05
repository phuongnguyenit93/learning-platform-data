# Exactly-Once at the Business Effect Level and Broker Guarantee Limits

> **Chapter:** End-to-End Reliability  
> **Tech:** Spring AMQP, RabbitMQ  
> **Focus:** Designing so that **a business operation takes effect once** even when messages may be sent or redelivered multiple times; understanding precisely what publisher confirms, consumer acknowledgements, and broker transactions actually guarantee.

## 1. The Problem: A Message Can Be Processed Multiple Times, Yet Money Must Not Be Deducted Twice

Suppose an ordering system emits a `PaymentCaptured` event so the Order service marks the order paid. The Spring Boot application uses `RabbitTemplate` to send the event to an exchange, RabbitMQ routes it via a binding to a queue, and `@RabbitListener` updates the database. Everything looks fine until a very realistic failure happens:

1. The consumer receives `PaymentCaptured(operationId=pay-42)`.
2. The consumer updates the order and **commits the database successfully**.
3. The consumer loses its connection before RabbitMQ receives the acknowledgement.
4. The broker still considers that delivery unacknowledged and **redelivers the message**.
5. If the consumer executes the business logic again unprotected, the same operation can produce its side effect a second time.

Even with durable queues, persistent messages, publisher confirms, and manual acknowledgements, the gap between **committing a side effect** and **broker ack** still exists. Therefore, separate two questions:

- **Delivery guarantee:** How many times does the transport system deliver a message, and can it lose or duplicate messages?
- **Effect guarantee:** For a given business operation identifier, how many times can the actual data/money/state mutation take effect?

The objective of this lesson is **exactly-once effect within a controlled business scope**, typically achieved through idempotency, unique constraints, and data transactions. This **does not mean** RabbitMQ guarantees every message is published, stored, delivered, or processed only once across the whole system.

After this lesson, you will be able to identify failure windows at each send–store–receive–process–ack step; distinguish broker capabilities from application responsibilities; implement `@RabbitListener` with atomic inbox/deduplication in the database; combine transactional outbox with `RabbitTemplate`; and choose strategies for retries, dead-lettering, network failures, and external side effects outside the database.

## 2. At **What Scope** Is Exactly-Once Promised?

Common terms in messaging systems:

| Concept | Practical meaning | Crucial limitation |
| --- | --- | --- |
| **At-most-once delivery** | A delivery is never actively resent, accepting potential message loss. | No business effect may occur if the consumer crashes before processing. |
| **At-least-once delivery** | When no success confirmation is received, the system can redeliver to avoid dropping messages. | A message may reach the consumer multiple times; must tolerate duplicates. |
| **Exactly-once delivery** | Each message arrives once within a defined scope. | Should not be extrapolated from RabbitMQ features into an absolute promise across every network/consumer/database. |
| **Exactly-once business effect** | A given `operationId` produces at most one successful business change, while recovery mechanisms ensure the operation can complete. | Holds only for the designed resources, transactions, idempotency keys, and operational conditions; does not automatically extend to external APIs or systems. |

Key distinction: **"re-processing"** may occur technically, yet **"applying the effect twice"** must be blocked by the application. For instance, a listener may run twice and both runs return success; the database sees only one `PENDING → PAID` state transition for that operation.

`operationId` represents **one execution of a business intent** (such as a stock hold or payment capture) and must remain unchanged across all retries. `messageId`/`correlationId` are useful metadata for transport and tracing; if one business intent can emit multiple messages with different IDs, deduplicating solely by `messageId` **is not enough**. Define business-level idempotency keys before implementation.

## 3. What Does RabbitMQ Actually Guarantee?

```mermaid
flowchart LR
    A["Source business logic"] --> DB1[("Source DB")]
    A --> P["RabbitTemplate"]
    P -->|"Publish"| X["Exchange"]
    X -->|"Binding"| Q[("Durable queue")]
    Q -->|"Delivery"| L["@RabbitListener"]
    L --> DB2[("Consumer DB")]
    Q -.->|"Redelivery if unacked"| L
    X -.->|"Publisher confirm / return"| P
    L -.->|"Ack after processing"| Q
```

### 3.1. Four distinct confirmation layers

| Signal / setting | What it tells you | What it does **NOT** prove |
| --- | --- | --- |
| **Durable exchange/queue** | Topology definitions can survive broker restarts within that queue type's guarantees. | That every message is durably saved or cannot be lost in any failure. |
| **Persistent message** (`deliveryMode=PERSISTENT`) | Requests the broker to apply appropriate durable storage when routed to a supporting queue. | That the producer received confirmation the message is safe, or that the consumer processed it. |
| **Publisher confirm** | Broker confirms a publish was accepted under broker/queue semantics. | That the message routed to the right queue, business side effect committed, or the message will never be delivered twice. |
| **Publisher return** (`mandatory` + returns) | Can report that a publish hit an existing exchange but **could not be routed** to any queue. | That a consumer processed it; also does not replace confirms. |
| **Consumer ack** (`basicAck`, `AcknowledgeMode.AUTO`) | Broker may treat the delivery as finished; if ack is not recorded, it may redeliver. | That database side effects committed, unless the application explicitly orders steps properly. |
| **AMQP transaction** (`channelTransacted`) | Can commit/roll back AMQP operations on a channel. | An atomic distributed transaction across RabbitMQ, databases, HTTP APIs, and payment services. |

In Spring AMQP, `AcknowledgeMode.AUTO` means **the Spring listener container sends an ack after the handler method succeeds**. It is not broker `autoAck=true` (`AcknowledgeMode.NONE`), where the broker considers deliveries acknowledged immediately upon dispatch. For critical business effects, avoid `NONE` because messages can be lost if a consumer crashes before saving results.

Publisher confirms and consumer acknowledgements are **two independent mechanisms at opposite ends of the pipe**. A confirm `ack=true` is not a consumer ack; a consumer ack cannot repair a producer not knowing whether its publish succeeded.

### 3.2. The broker can redeliver even when every party does things right

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Spring @RabbitListener
    participant D as Database

    B->>C: Delivery operationId=pay-42
    C->>D: Transaction: insert inbox + update order
    D-->>C: COMMIT succeeded
    Note over C,B: Disconnect before broker sees ack
    B->>C: Redelivery same operationId=pay-42
    C->>D: Check inbox already processed
    D-->>C: Duplicate: skip side effect
    C-->>B: Ack new delivery
```

This is **normal redelivery** under at-least-once semantics. A sound design treats it as an expected event and protects business effects, instead of treating `redelivered=true` as a critical bug or trying to disable all redeliveries.

## 4. Failure Windows: "Did It Succeed?" Is Often Unknown

| Failure timing | Observed at sender/receiver | Risk if handled naively | Mitigation |
| --- | --- | --- | --- |
| Producer crashes **before publishing** | No confirm; no message may exist. | Business lost even though source committed. | **Transactional outbox** in source DB. |
| Broker accepts publish but confirm is lost on network | Producer uncertain whether publish succeeded. | Republish creates duplicate message. | Keep `operationId` stable, confirm + retry, idempotent consumer. |
| Message unroutable to any queue | Confirm may still report broker handled publish. | Event never reaches destination. | `mandatory`, publisher returns, topology monitoring. |
| Consumer crashes **before DB commit** | Delivery unacknowledged. | If acked early: lost effect; otherwise: redelivered. | Ack only after DB transaction succeeds. |
| Consumer commits DB, crashes **before ack** | Broker unsure ack happened. | Redelivery can write/deduct/charge twice. | Inbox/deduplication in same transaction as data mutation. |
| Ack reaches broker but app observation/response drops | App unsure of delivery state. | Uncontrolled business retries. | Lookup by `operationId` and idempotent side-effect design. |
| DB done then external service called; external succeeds, client times out | Outcome from caller's view is **UNKNOWN**. | Resending creates duplicate charge/notification. | Target-supported idempotency key or reconciliation/compensation workflow. |

A timeout, connection error, or missing confirm usually reports **"outcome unknown"**, not proof that the operation failed. Re-sending the same message without preserving a business key can turn a minor network glitch into a severe balance discrepancy.

## 5. Foundational Pattern: Idempotent Consumer + Transactional Inbox

Suppose an `order-paid` event with `operationId=pay-42` instructs moving order `42` to `PAID`. We want:

1. The first receipt creates exactly one effect in the database.
2. On broker redelivery, the listener may run again yet **never update a second time**.
3. If DB processing fails, both the dedup record and business mutation roll back so the system can retry.

To achieve this, place **recording the processed marker** and **the business side effect** in **the same database transaction**.

### 5.1. Illustrative PostgreSQL schema

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    payment_status VARCHAR(20) NOT NULL
);

CREATE TABLE processed_operations (
    consumer_name VARCHAR(80) NOT NULL,
    operation_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, operation_id)
);

INSERT INTO orders (id, payment_status) VALUES (42, 'PENDING');
```

The primary key `(consumer_name, operation_id)` is a **database-level duplicate barrier**, effective even when multiple consumers receive the same ID concurrently. Never rely on a `ConcurrentHashMap`, temporary memory, or `SELECT`-then-`INSERT` without a unique constraint as your final dedup barrier: app restarts erase memory, and two processes can both pass the check simultaneously.

If one event needs multiple independent consumers (e.g., one updates orders, one sends emails), **each consumer gets its own dedup namespace**; that is why the key includes `consumer_name`. Each consumer's mutations must reside within the transaction/reconciliation scope it manages.

### 5.2. Exchange, queue, binding, and DLX

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class ReliableOrderTopology {
    public static final String EXCHANGE = "demo.reliable.orders.exchange";
    public static final String QUEUE = "demo.reliable.orders.paid";
    public static final String DLX = "demo.reliable.orders.dlx";
    public static final String DLQ = "demo.reliable.orders.dlq";

    @Bean
    DirectExchange reliableOrdersExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    DirectExchange reliableOrdersDlx() {
        return new DirectExchange(DLX);
    }

    @Bean
    Queue reliableOrdersQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("failed")
                .build();
    }

    @Bean
    Queue reliableOrdersDlq() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding reliableOrderBinding() {
        return BindingBuilder.bind(reliableOrdersQueue())
                .to(reliableOrdersExchange()).with("paid");
    }

    @Bean
    Binding reliableOrderDeadBinding() {
        return BindingBuilder.bind(reliableOrdersDlq())
                .to(reliableOrdersDlx()).with("failed");
    }

    @Bean("reliableListenerFactory")
    SimpleRabbitListenerContainerFactory reliableListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false); // Demo: errors will go to DLQ
        factory.setPrefetchCount(10);
        return factory;
    }
}
```

In this simple example, `defaultRequeueRejected=false` turns unhandled exceptions into reject without requeue, allowing messages to dead-letter through the declared DLX. **In production, do not send every transient error straight to the DLQ**: use bounded retries with proper backoff, then route to the DLQ if failures persist. Keeping a dedicated demo queue helps observe the mechanism clearly.

`durable` queues preserve topology definitions; messages should also be published persistent. In production, choose queue types and replication/durability policies matching your acceptable data-loss budget. A misconfigured DLX may fail to route to the DLQ; monitor the dead-letter path too.

### 5.3. Service writing inbox and business logic **in one transaction**

The application needs `spring-boot-starter-jdbc`, a PostgreSQL datasource, and Boot's Spring transaction manager. Example code:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PaidOrderService {
    private final JdbcTemplate jdbc;

    public PaidOrderService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(String operationId, long orderId) {
        int inserted = jdbc.update("""
                INSERT INTO processed_operations(consumer_name, operation_id)
                VALUES (?, ?)
                ON CONFLICT DO NOTHING
                """, "order-paid-projection", operationId);

        if (inserted == 0) {
            // Already committed this operation in a previous attempt.
            return;
        }

        int updated = jdbc.update("""
                UPDATE orders
                SET payment_status = 'PAID'
                WHERE id = ? AND payment_status = 'PENDING'
                """, orderId);

        if (updated != 1) {
            throw new IllegalStateException(
                    "Unknown order or invalid state: " + orderId);
        }
    }
}
```

Pay attention to **ordering and transaction boundaries**. If the update fails, the exception rolls back the `processed_operations` record as well; redeliveries still have a chance to succeed. If two instances insert the same `operationId` concurrently, the unique constraint allows only one transaction to commit that key; the other detects the duplicate once the first transaction completes. The `inserted == 0` branch performs no second business mutation.

Place `@Transactional` on a **method of a Spring service bean invoked from another bean** so the Spring transaction proxy intercepts it. Never open/commit connections manually outside the managed transaction. The code relies on PostgreSQL (`ON CONFLICT DO NOTHING`); for other databases, use equivalent upsert syntax and check lock/transaction semantics.

### 5.4. `@RabbitListener` acks only after the service commits

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PaidOrderListener {
    private final PaidOrderService service;

    public PaidOrderListener(PaidOrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = ReliableOrderTopology.QUEUE,
            containerFactory = "reliableListenerFactory")
    public void onPaid(String body) {
        // Demo payload: operationId|orderId. Use JSON + schema in production.
        String[] parts = body.split("\\|", -1);
        if (parts.length != 2 || parts[0].isBlank()) {
            throw new IllegalArgumentException("Invalid paid event: " + body);
        }

        long orderId = Long.parseLong(parts[1]);
        service.applyOnce(parts[0], orderId); // DB transaction commits before returning
    }
}
```

With `AcknowledgeMode.AUTO`, the listener container **acks when `onPaid` returns normally**. `applyOnce` finishes the PostgreSQL transaction before `onPaid` returns; thus **DB commit precedes ack**. If the network drops between the two steps, the broker may redeliver the message, yet `processed_operations` blocks repeating the update. On DB error, the exception propagates to the listener so the container applies its retry/DLQ policy.

This gives an **exactly-once effect on `orders` updates per `operationId`** under the stated assumptions. The broker can still deliver duplicates. If the business operation also calls a payment/email API outside this transaction, the inbox record does not automatically protect side effects in that external system.

### 5.5. Publisher sending a test event and a duplicate copy

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class PaidOrderPublisher {
    private final RabbitTemplate template;

    public PaidOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String operationId, long orderId) {
        template.convertAndSend(
                ReliableOrderTopology.EXCHANGE,
                "paid",
                operationId + "|" + orderId,
                message -> {
                    message.getMessageProperties().setMessageId(operationId);
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                });
    }
}
```

Call `publish("pay-42", 42L)` **twice** after creating the schema and order row. Both publishes can travel through RabbitMQ as two distinct physical messages. Once the listener finishes, expect:

```sql
SELECT id, payment_status FROM orders WHERE id = 42;
-- 42 | PAID

SELECT COUNT(*) FROM processed_operations
WHERE consumer_name = 'order-paid-projection' AND operation_id = 'pay-42';
-- 1
```

Do not declare success solely from `COUNT(*)=1` without checking the order status: the goal is **committing the processed marker and business effect together**. Changing `operationId` between retries makes the inbox treat them as separate intents; producer design must keep the key stable.

Note that the direct-send example above demonstrates an idempotent consumer; **it is not enough to prevent lost events on the producer side when the source database commits and the app crashes before publishing**. That requires the transactional outbox in the next section.

## 6. Complementary Pattern: Transactional Outbox on the Producer Side

Suppose a payment command updates a transaction table and needs to emit a `PaymentCaptured` event. If implemented as:

```text
UPDATE payments SET status='CAPTURED';   -- Commit database
rabbitTemplate.convertAndSend(...);      -- App can crash here
```

The database changed, yet RabbitMQ **never received the event**. If you reverse the order and publish before DB commit, the event may reach consumers while the DB transaction later rolls back. No single Java call causes a database transaction and an AMQP publish to commit atomically as one shared transaction.

**Transactional outbox** solves this by persisting **business data and the event-publish request inside the same database transaction**:

```sql
CREATE TABLE outbox_events (
    event_id VARCHAR(100) PRIMARY KEY,
    operation_id VARCHAR(100) NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    payload TEXT NOT NULL,
    publish_status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

A source transaction executes **both** changes:

```text
BEGIN;
  UPDATE payments SET status='CAPTURED' WHERE id = :paymentId;
  INSERT INTO outbox_events(event_id, operation_id, event_type, payload)
  VALUES (:eventId, :operationId, 'PaymentCaptured', :payload);
COMMIT;
```

Afterward, an independent publisher/relay reads `PENDING` outbox rows, sends via `RabbitTemplate`, tracks publisher confirms and returns, and marks them published:

```mermaid
sequenceDiagram
    participant S as Source service
    participant D as Source DB
    participant R as Outbox relay
    participant B as RabbitMQ
    participant C as Idempotent consumer

    S->>D: BEGIN + business change + outbox row + COMMIT
    R->>D: Read PENDING event
    R->>B: Publish event with same operationId
    B-->>R: Publisher confirm / return
    R->>D: Mark sent when outcome is valid
    B->>C: Deliver / may redeliver
    C->>C: Inbox + business effect in same DB transaction
    C-->>B: Ack after commit
```

**Intentional remaining gap:** the relay may publish successfully and crash **before marking `SENT`**. On restart, it publishes **the same event again**. That is why **outbox achieves at-least-once publication**, not exactly-once message delivery; the receiving side still needs an inbox/idempotency.

With Spring Boot/RabbitMQ, publisher confirm and return config typically looks like:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

These signals must be handled by the relay **using each publish's exact correlation**. Only treat an event as eligible to mark `SENT` when the broker confirms acceptance and there is no unroutable return; on timeout/disconnect, retain a retryable status. A confirm `ack=true` does not prove routing succeeded when `mandatory=false`; returns must be checked alongside confirms. Never mark `SENT` immediately after `convertAndSend()` because returning from the send call does not prove the broker confirmed the message.

In deployments with multiple relays, use a safe row-claiming mechanism like `FOR UPDATE SKIP LOCKED`, leases, or optimistic versions; on crash or lease expiration, retry with the **same unchanged `event_id`/`operationId`**. Debezium/outbox CDC can also be used if it fits your infrastructure, while still keeping consumers idempotent.

## 7. Why Are AMQP Transactions Still Not System-Wide Exactly-Once?

Spring AMQP supports `RabbitTemplate.setChannelTransacted(true)`, transactional listener containers, and synchronization with external transaction managers. Yet these mechanisms only coordinate **some operations**; they do not form a distributed XA transaction across every system.

| Mechanism | Scope | Limitations |
| --- | --- | --- |
| AMQP transaction (`tx.select`/`tx.commit`/`tx.rollback`) | Publishes/acks on one transactional RabbitMQ channel. | Does not include JDBC commits or external APIs. |
| Spring DB transaction (`@Transactional`) | Data operations participating in the same DB transaction. | Unaware of broker confirm/ack outcomes. |
| Synchronizing AMQP with Spring transactions | Coordinates AMQP commit with external transaction via **Best Efforts 1 Phase Commit**. | Leaves a window where one side commits and the other fails; not a global two-phase commit. |
| Transactional outbox + inbox | Persists send intent at source and blocks duplicate effects at target. | Messages can still publish/deliver multiple times; correctness depends on stable IDs, unique keys, transactions, and operations. |

For example, a consumer writes to the database successfully and then AMQP commit/ack fails: the database already holds the data while RabbitMQ still redelivers. No `channelTransacted=true` setting can automatically undo an already-completed database commit. **An idempotent consumer is still mandatory** even when AMQP transactions are enabled.

## 8. Boundaries of Exactly-Once Effect When Calling External Systems

The `onPaid` example above only mutates one database managed by the service itself. If the listener also calls a payment gateway API, sends an email, creates a shipment, or updates two independent databases, the problem grows harder:

```text
Consumer DB transaction BEGIN
  Call paymentGateway.charge() -> payment gateway already charged card
  Consumer crashes before saving processed_operations
Consumer DB transaction does not commit

Redelivery -> charge() again -> may charge twice
```

A local database transaction **cannot roll back an action already completed at a payment gateway**. To achieve a once-only effect across external systems, you need an **idempotency contract supported by the target system**: pass the same `operationId` as an `Idempotency-Key`, check and store results by key at the target, or run a status lookup/reconciliation step before retrying. If the target lacks idempotency support, do not claim end-to-end exactly-once effects; use a workflow with `UNKNOWN` states, reconciliation, and appropriate compensation.

The same applies to email/SMS: duplicate delivery might be tolerable in some workflows, yet you cannot "undo" a message once a provider sends it. For strong guarantees, define **which exact side effects** are protected and what control your system has over where those side effects execute.

## 9. Retries, Dead-Lettering, and Idempotency Must Work Together

A policy that only calls `basicNack(requeue=true)` immediately can cause a hot loop when a listener hits a permanent error. Conversely, setting `defaultRequeueRejected=false` for all exceptions sends transient database errors straight to the DLQ prematurely. Classify failures:

| Error group | Examples | Appropriate handling |
| --- | --- | --- |
| **Transient** | Brief DB disconnect, network timeout, broker leader election. | Bounded retries with backoff/jitter; after cap, alert and move to DLQ. |
| **Permanent data error** | Invalid payload schema, invalid business state, missing identifier. | Reject without requeue, route to DLQ/quarantine for investigation. |
| **Already-committed duplicate** | Same `operationId` arrives again. | Skip repeating side effect; return success to ack delivery. |
| **Unknown external outcome** | Downstream API timed out after possibly executing side effect. | Look up by idempotency key, reconcile, or enter waiting state; avoid blind retries. |

`x-death` is added by the broker only when a message is dead-lettered, not as a complete counter for every in-queue retry. The `redelivered` header is a boolean and does not measure business execution attempts. If strict retry limits are required, use consistently managed attempt metadata/counters or delivery limits supported by the queue type (e.g., quorum queues), while logging by `operationId`.

Quorum queues offer options for stronger durability and safer dead-lettering depending on configuration, yet you must still examine cluster limits, persistence, disk pressure, and policies. Not every durable queue implies messages **can never be lost under any failure**; end-to-end guarantees still depend on publisher, consumer, and storage design.

## 10. Observing and Testing Failure Windows

Measure each layer individually instead of merely checking queue depth:

- **Producer:** `PENDING` outbox row count, oldest row age, publisher confirm ack/nack counts, publisher returns, timeouts, and publish attempts per `eventId`.
- **Broker:** publish/deliver/ack/redeliver rates, queue ready/unacked counts, DLQ depth, disk/quorum health, and unroutable messages.
- **Consumer:** inbox duplicate rate, processing success rate, actual business side effects count, transaction rollbacks, retries, DLQ counts, and latency from event creation to business commit.
- **Business:** unbreakable invariants such as `one payment capture per operationId`, `order cannot be paid twice`, ledger/monetary totals, and reconciliation cases.

### Fault-injection matrix to execute

| Test | Outcome to verify |
| --- | --- |
| Publish two messages with the same `operationId`. | Consumer may run twice, yet the DB records only one effect and one inbox marker. |
| DB throws exception before commit. | Both inbox marker and business mutation roll back; next attempt can re-execute. |
| Consumer crashes after DB commit but before broker ack. | On redelivery, no additional side effect occurs, and the message is eventually acked. |
| Relay crashes after confirm but before updating outbox. | Relay may republish; consumer still preserves an exactly-once effect. |
| Wrong routing key with publisher returns enabled. | Must not silently mark outbox `SENT`; alert fires for unroutable event. |
| Downstream API executed yet caller timed out. | Same idempotency key / lookup prevents executing a second time. |

For crash scenarios, run real integration tests with an actual broker/database and controlled fault injection; **you cannot prove these properties with unit tests calling the listener directly**. Essential discipline: each reproduction must verify **the final business state**, not just a log saying "consumer executed once."

## 11. Common Misconceptions

| Claim | Accurate understanding |
| --- | --- |
| "Durable queue + persistent message = exactly-once." | Those only support durability; messages can still duplicate on retries/redeliveries. |
| "Publisher confirm `ack` means the consumer updated the DB." | Confirm is a broker signal for publishing; consumer ack and DB commit are separate steps. |
| "`AcknowledgeMode.AUTO` prevents re-running the listener." | If an ack is lost, the broker can redeliver; idempotency must live in the business layer. |
| "Checking `SELECT id` before processing is enough." | Without a unique constraint and transaction, two consumers can both pass the check and execute. |
| "Just save `processed=true` first, then update order status." | If not in the same transaction, a crash can leave the marker saved with no side effect applied. |
| "Generating a new `messageId` per retry still deduplicates." | If keying on message ID, a retry with a new ID looks like a brand-new operation; keep operation IDs stable. |
| "Outbox guarantees the broker receives only one copy." | The relay can resend after a lost confirm or before marking sent; outbox prioritizes preserving send intent. |
| "`@Transactional` + `channelTransacted` means RabbitMQ and DB commit atomically." | Best-effort AMQP–DB synchronization is not XA. |
| "An inbox marker in DB prevents a payment gateway from charging twice." | A DB marker is insufficient if charging runs outside the DB transaction; downstream needs idempotency/reconciliation. |

## 12. Design Principles and Conclusion

To build reliable asynchronous processing with **Spring AMQP** and **RabbitMQ**, design as follows:

1. Define which **business effect** must be exactly-once and pick a durable `operationId` for that effect; never conflate it with delivery counts.
2. Persist source data and outbound events using a **transactional outbox** whenever losing events after DB commit is unacceptable.
3. Use `RabbitTemplate` with accurate topology, message persistence, and publisher confirms/returns as required, while preparing for the same event to be republished.
4. Have `@RabbitListener` consumers ack only after successful processing, placing **inbox deduplication + side effects in the same DB transaction** with a unique constraint strong enough for concurrency.
5. Classify retries by error type, cap attempts, use backoff/DLQ/observability; avoid infinite requeues and always preserve the same idempotency key.
6. For side effects outside the DB, require idempotency at the target system or use reconciliation/compensation; never promise exactly-once where you do not control the target.

**Core conclusion:** A broker can support durable delivery and at-least-once semantics, yet it cannot turn a RabbitMQ → consumer → database/API chain into **one single atomic business transaction**. An exactly-once business effect is achieved when the application **accepts that messages may be delivered more than once** while guaranteeing each operation key mutates business state only once within its controlled boundary.

### References

- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): failure modes, data safety, confirms, acknowledgements, and redelivery.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): two independent confirmation mechanisms and their limits.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durability, queue types, and data-preservation properties.
- [Spring AMQP — Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): configuring publish confirmations and publisher returns.
- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): `channelTransacted`, external transactions, and Best Efforts 1 Phase Commit.
- [Spring AMQP — Receiving Messages with `@RabbitListener`](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): listener containers and message receipt/acknowledgement mechanics.

# Atomicity Limits When Committing Two Different Systems

## 1. One Local Transaction Does Not Turn Two Systems Into One

In applications using **Spring AMQP** and **RabbitMQ**, a common requirement is updating data in a database while also sending or acknowledging a message:

- Save an order in PostgreSQL and then emit an `OrderCreated` event through `RabbitTemplate`.
- Receive `PaymentSucceeded` via `@RabbitListener`, update the payment status, and then ACK the message.
- Write a business record and publish a request for a shipping service.

We want both operations to succeed together or fail together. However, the **database** and **RabbitMQ** are two separate transaction-managing systems. Each has its own commit, its own network path, and its own failure modes. Spring's `@Transactional` does not automatically create an atomic commit spanning both systems.

This lesson in the **Transactions** chapter of module `SPRING_AMQP` explains the exact limits of local transactions, how `channelTransacted` coordinates with Spring transactions under the **Best Efforts 1 Phase Commit** model, which failure windows can lose or duplicate messages, and how to build a **transactional outbox + idempotent consumer** for reliable asynchronous flows.

After this lesson, you should be able to distinguish the following confirmations:

| Mechanism | Who Confirms What? | What Is Not Guaranteed? |
| --- | --- | --- |
| Database `COMMIT` | The database accepted the transaction's changes | That RabbitMQ received or stored the message |
| RabbitMQ `tx.commit` | The broker commits the AMQP operations belonging to the transaction **on that channel** | That the database also committed or can roll back with the broker |
| Publisher confirm (`basic.ack` for publish) | The broker confirms it processed the publish per queue semantics | That the consumer completed business processing or the sender's database committed |
| Consumer ACK | The consumer signals the delivery may be removed from the queue | That database side effects truly committed if the application ACKed at the wrong time |

**Atomicity** here means: *no observable intermediate state where only one of the two systems has committed*. That is a stronger guarantee than placing two Java calls inside one `@Transactional` method.

## 2. Why Is `@Transactional` Not Enough?

Consider the simple code below:

```java
@Service
public class OrderService {
    private final OrderRepository orders;
    private final RabbitTemplate rabbitTemplate;

    public OrderService(OrderRepository orders, RabbitTemplate rabbitTemplate) {
        this.orders = orders;
        this.rabbitTemplate = rabbitTemplate;
    }

    @Transactional
    public void createOrder(Order order) {
        orders.save(order); // Participates in the database transaction.
        rabbitTemplate.convertAndSend(
                "orders.events.x", "orders.created", order.getId());
    } // Database transaction normally commits when the method finishes.
}
```

This is an **example demonstrating risk**, not a reliable publishing approach.

If `RabbitTemplate` does not use a transacted channel or a suitable deferral mechanism, the publish command may already be accepted by the broker while the database **has not yet committed**. The database can subsequently roll back due to a constraint error, connection drop, or exception during the commit phase. In that case:

```mermaid
sequenceDiagram
    participant A as OrderService
    participant D as PostgreSQL
    participant R as RabbitMQ
    A->>D: BEGIN / INSERT order
    A->>R: Publish OrderCreated
    R-->>A: Publish accepted by broker
    A->>D: COMMIT
    D-->>A: Commit fails / ROLLBACK
    Note over R,D: Event exists while order does not
```

Reversing the order to **commit the database first and then publish** is still not enough. If the process crashes after the DB commit but before publishing, the order exists yet the event is never sent.

| Order of Two Operations | Failure Point | Consequence |
| --- | --- | --- |
| Publish first, DB commit later | DB commit fails | **Phantom event**: consumer sees an event without a corresponding committed record |
| DB commit first, publish later | Process crashes or broker does not receive publish | **Missing event**: DB changed without any notification |
| Publish succeeds, confirm not yet received | Connection drops while waiting for reply | Publish outcome is **uncertain**; resending may create a duplicate |
| DB commit succeeds, consumer ACK never reaches broker | Consumer killed / network lost | Message is redelivered; side effects may execute **twice** |

This is not a special quirk of Spring AMQP. It is the consequence of having two independently transactional resources without a true distributed commit protocol coordinating both.

## 3. What Can a RabbitMQ Transaction Guarantee?

AMQP 0-9-1 supports placing a channel in transaction mode (`tx.select`, `tx.commit`, `tx.rollback`). In Spring AMQP, `RabbitTemplate` and listener containers expose `channelTransacted=true`.

```java
RabbitTemplate template = new RabbitTemplate(connectionFactory);
template.setChannelTransacted(true);

template.convertAndSend(
        "orders.events.x", "orders.created", "ORD-42");
```

When running outside an existing Spring transaction, `RabbitTemplate` can start an AMQP transaction, send, and finish with a commit on the RabbitMQ channel. If the operation fails, the AMQP transaction can roll back. When a Spring transaction is active on the same thread, Spring AMQP can **defer committing/rolling back the Rabbit transaction until the Spring transaction finishes**.

Limits to keep in mind:

1. A RabbitMQ transaction covers only the AMQP operations of **the channel involved**; it does not control JDBC transactions.
2. `tx.commit` and the database's `COMMIT` are two separate commits.
3. Once one side has committed, rolling back the other **cannot retract** side effects already committed on the first side.
4. RabbitMQ transactions and publisher-confirm mode **cannot be used simultaneously on the same channel**. They are two distinct publish-confirmation mechanisms.
5. RabbitMQ transactions carry higher overhead than confirm-based publishing, so do not enable them everywhere without measuring load.

Spring's `RabbitTransactionManager` manages RabbitMQ resources on a connection factory. It **is not** an XA/JTA transaction manager and **does not** turn RabbitMQ + PostgreSQL into an atomic distributed transaction.

## 4. Best Efforts 1 Phase Commit in Spring AMQP

Spring AMQP can coordinate a Rabbit transaction with a database Spring `PlatformTransactionManager`. When a listener container is configured with:

```java
factory.setTransactionManager(databaseTransactionManager);
factory.setChannelTransacted(true);
```

the framework integrates AMQP operations and database processing into the transaction lifecycle, typically **committing the database first and committing RabbitMQ afterward**. If an error happens *before* the database commit step, both have a chance to roll back. But if the database has already committed and the Rabbit transaction commit fails, **there is no way to roll back the database**. Hence the pattern is called **Best Efforts 1 Phase Commit**, not a distributed atomic commit.

```mermaid
sequenceDiagram
    participant C as @RabbitListener
    participant D as Database
    participant R as RabbitMQ
    R->>C: Delivery OrderPaid
    C->>D: BEGIN / UPDATE orders
    C->>R: Publish ShipmentRequested (tx channel)
    C-->>C: Method finishes
    C->>D: COMMIT database
    D-->>C: COMMIT succeeds
    C->>R: tx.commit RabbitMQ (publish + ack)
    alt Rabbit commit succeeds
        R-->>C: Success
    else Rabbit commit fails or connection drops
        R--xC: Error or uncertain outcome
        Note over D,R: DB committed, Rabbit commit uncertain
    end
```

In certain failure modes, Spring transaction synchronization only **logs the Rabbit commit error after the DB has already committed**, rather than throwing an exception back to the business method. Spring AMQP supports `ConnectionFactoryUtils.enableAfterCompletionFailureCapture(true)` and `ConnectionFactoryUtils.checkAfterCompletion()` to detect post-completion errors on the same thread, though **detection is not synonymous with being able to roll back the database**. Check your version and call timing if you choose to use this API.

### 4.1. Sample Listener Container Configuration

The following example assumes a `ConnectionFactory`, a database `PlatformTransactionManager` (named `transactionManager`), and a queue `payments.received.q` with valid bindings already exist.

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class PaymentTransactionConfig {

    @Bean("paymentTxListenerFactory")
    public SimpleRabbitListenerContainerFactory paymentTxListenerFactory(
            ConnectionFactory connectionFactory,
            @Qualifier("transactionManager")
                    PlatformTransactionManager dbTxManager) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setChannelTransacted(true);
        factory.setTransactionManager(dbTxManager);
        factory.setPrefetchCount(5);
        return factory;
    }

    @Bean("txRabbitTemplate")
    public RabbitTemplate txRabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setChannelTransacted(true);
        return template;
    }
}
```

In this configuration, **the transaction manager passed in is the database manager**, not `RabbitTransactionManager`. Spring AMQP coordinates the transacted Rabbit channel via synchronization. This pattern illustrates the mechanism and should still be verified against the exact version in use.

Illustrative listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class PaymentListener {
    private final JdbcTemplate jdbc;
    private final RabbitTemplate txRabbitTemplate;

    public PaymentListener(
            JdbcTemplate jdbc,
            @Qualifier("txRabbitTemplate") RabbitTemplate txRabbitTemplate) {
        this.jdbc = jdbc;
        this.txRabbitTemplate = txRabbitTemplate;
    }

    @RabbitListener(
            queues = "payments.received.q",
            containerFactory = "paymentTxListenerFactory")
    public void onPayment(String orderId) {
        jdbc.update(
                "UPDATE orders SET status = ? WHERE id = ?",
                "PAID", orderId);

        txRabbitTemplate.convertAndSend(
                "shipping.commands.x",
                "shipping.request",
                orderId);

        // No manual ACK needed:
        // AUTO + transacted container handles acknowledge/commit.
    }
}
```

With this example, `jdbc.update` runs inside the DB transaction opened by the container, and `RabbitTemplate` is configured as transactional to coordinate AMQP operations. When the listener throws an exception, Spring AMQP can roll back the database transaction, roll back the Rabbit transaction, and reject/requeue the delivery per policy. Still, **there is no atomic guarantee if the subsequent commit step fails**.

### 4.2. Rollback and Requeue Are Two Different Decisions

The AMQP transaction and the decision of **whether the message is redelivered** are not a single operation:

- In `AUTO` mode, if the listener succeeds, the container ACKs per policy; if the listener fails, the container performs rollback/reject/nack accordingly.
- `defaultRequeueRejected=true` normally causes a failed delivery to be requeued after rollback; `AmqpRejectAndDontRequeueException` can request no requeue, allowing a DLX to route it to a DLQ if the queue is configured for one.
- `defaultRequeueRejected=false` can be applied to errors that should not be retried immediately; pair it with delayed retries and an attempt limit.
- When the database transaction commit **has succeeded** but the Rabbit commit fails, the broker can redeliver the message. The consumer must detect already-processed work to avoid executing side effects a second time.

**Beware of tight retry loops:** continuous rollbacks and immediate requeues on RabbitMQ can spin rapidly. Classify transient vs. permanent errors, and use backoff retries and DLQs when limits are exceeded.

## 5. Mapping Out the Failure Windows

Suppose a consumer processes `PaymentSucceeded`, updates an order, and then ACKs the delivery. The table below focuses on the order **DB commit → AMQP commit/ACK**:

| Failure Window | Database State | Broker State | On Replay |
| --- | --- | --- | --- |
| Error before DB commit | Uncommitted / rolled back | Delivery may be requeued | Reprocessed from scratch |
| DB commit fails | Rolled back | Rabbit transaction uncommitted; delivery returned per policy | Reprocessed |
| DB committed, AMQP commit not yet sent/completed | Changes persisted durably | Message may remain `unacked` or outcome unknown | May be redelivered; must be idempotent |
| Rabbit commit also succeeds | Committed | ACK/publish inside tx committed by broker | Flow succeeded |
| Rabbit commit succeeds, but reply to client is lost | Committed | Broker may have removed delivery / accepted new message | Cannot infer failure solely from timeout; reconcile |

If the processing chain is **HTTP → save DB → emit event**, transaction synchronization narrows some failure windows, yet the case where DB commits without the event appearing still exists. **A later commit failure cannot invalidate an earlier commit** merely through a Java exception.

## 6. Publisher Confirms Do Not Replace Distributed Transactions

Publisher confirms are generally better suited than RabbitMQ transactions for publish throughput. In Spring Boot, a common configuration is:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

When publishing:

```java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;

CorrelationData cd = new CorrelationData(UUID.randomUUID().toString());
rabbitTemplate.convertAndSend(
        "orders.events.x", "orders.created", "ORD-42", cd);

CorrelationData.Confirm confirm = cd.getFuture().get(10, TimeUnit.SECONDS);
if (!confirm.isAck() || cd.getReturned() != null) {
    throw new IllegalStateException("Message was not confirmed/routed");
}
```

**Distinctions:**

- A publisher confirm ACK means the broker confirmed the publish; it **does not prove a consumer processed it**.
- An unroutable message can still receive a publisher confirm ACK; therefore, when routing guarantees matter, enable `mandatory=true` and handle **returned messages**, while ensuring exchanges, queues, and bindings are accurate.
- A lost confirm can leave the client **unsure** whether the broker received the message. Retrying can create duplicates.
- Confirms do not participate in PostgreSQL's `COMMIT`. Even after waiting for a successful confirm, the database transaction can still roll back afterward.
- **Do not use `tx.select` and publisher confirms on the same Rabbit channel**; outbox designs typically use confirm-enabled publishing channels instead of Rabbit transactions.

Publisher confirms solve **publishing to the broker**, while a transactional outbox solves **recording business data alongside the intent to send an event**.

## 7. Transactional Outbox: Committing Data and Send Intent in One Database

If the requirement is that **every created order must have an `OrderCreated` event that can be re-emitted after a crash**, use a **transactional outbox**.

Instead of trying to commit PostgreSQL and RabbitMQ simultaneously, the application commits **two records in the same PostgreSQL transaction**:

1. The `orders` record.
2. The `outbox_events` record carrying the event ID, payload, and `PENDING` status.

An independent **relay** reads committed outbox rows, publishes them to RabbitMQ with publisher confirms, and then marks them `PUBLISHED`. If the relay crashes between publishing and marking, the event remains and will be republished.

```mermaid
flowchart LR
    API["Create Order API"] --> TX["DB transaction"]
    TX --> ORD["orders"]
    TX --> OUT["outbox_events: PENDING"]
    OUT --> RELAY["Outbox relay"]
    RELAY -->|"Publish + confirm"| EX["orders.events.x"]
    EX --> Q["shipping.order-created.q"]
    RELAY -->|"mark PUBLISHED"| OUT
    Q --> C["@RabbitListener"]
    C --> IN["inbox_events (dedup)"]
    C --> SHIP["shipments"]
```

There is no distributed atomic commit here. We **narrow the atomic operation** to a single system (PostgreSQL) and use retries + idempotency across the boundary to RabbitMQ.

### 7.1. Illustrative Table Model (PostgreSQL)

```sql
CREATE TABLE orders (
    id           VARCHAR(64) PRIMARY KEY,
    status       VARCHAR(32) NOT NULL
);

CREATE TABLE outbox_events (
    event_id     UUID PRIMARY KEY,
    aggregate_id VARCHAR(64) NOT NULL,
    event_type   VARCHAR(80) NOT NULL,
    payload      TEXT NOT NULL,
    state        VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_outbox_pending
    ON outbox_events (state, created_at);

-- On the receiving service, create an inbox to prevent executing the same event twice.
CREATE TABLE inbox_events (
    event_id UUID PRIMARY KEY,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE shipments (
    order_id VARCHAR(64) PRIMARY KEY,
    status VARCHAR(32) NOT NULL
);
```

In production deployments, the outbox needs `attempt_count`, `next_attempt_at`, `claimed_by`, `lease_until`, `last_error`, and a cleanup policy for `PUBLISHED` events. These columns let relays run concurrently and recover after crashes, without altering the atomic boundary of the database transaction.

### 7.2. Writing the Order and Outbox in the Same `@Transactional`

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PlaceOrderService {
    private final JdbcTemplate jdbc;

    public PlaceOrderService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public UUID placeOrder(String orderId) {
        UUID eventId = UUID.randomUUID();

        jdbc.update(
                "INSERT INTO orders(id, status) VALUES (?, ?)",
                orderId, "CREATED");

        jdbc.update("""
                INSERT INTO outbox_events
                    (event_id, aggregate_id, event_type, payload)
                VALUES (?, ?, ?, ?)
                """,
                eventId, orderId, "OrderCreated", orderId);

        return eventId;
    }
}
```

In this method there is **no `RabbitTemplate.convertAndSend(...)`**. If inserting the order or inserting the outbox row fails, PostgreSQL rolls back both. If the transaction commits, the application has at least durably saved the **intent to publish** so a relay can recover after a restart.

**Do not write to the outbox in a separate transaction** after saving the order, as that reintroduces a failure gap between two database commits. Nor should you delete an outbox row before the broker confirms it received the publish.

### 7.3. Relay Publishing with Confirms and Retries

The example below shows the relay contract; `OutboxStore` represents a repository/DAO that must implement **atomic claiming with a lease/lock** so multiple relays do not hold the same event indefinitely. The snippet intentionally focuses on commit boundaries and omits concurrent claim SQL.

```java
import java.util.List;
import java.util.UUID;

record OutboxRecord(UUID eventId, String payload) {}

interface OutboxStore {
    // Claim committed batch; use lease/lock so multiple relays do not contend.
    List<OutboxRecord> claimBatch(int max);
    void markPublished(UUID eventId);
    void releaseForRetry(UUID eventId, String reason);
}
```

```java
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class OutboxPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final OutboxStore outbox;

    public OutboxPublisher(RabbitTemplate rabbitTemplate, OutboxStore outbox) {
        this.rabbitTemplate = rabbitTemplate;
        this.outbox = outbox;
    }

    @Scheduled(fixedDelayString = "${app.outbox.poll-ms:1000}")
    public void publishPending() {
        for (OutboxRecord event : outbox.claimBatch(20)) {
            try {
                CorrelationData cd =
                        new CorrelationData(event.eventId().toString());

                rabbitTemplate.convertAndSend(
                        "orders.events.x",
                        "orders.created",
                        event.payload(),
                        message -> {
                            message.getMessageProperties().setMessageId(
                                    event.eventId().toString());
                            message.getMessageProperties().setDeliveryMode(
                                    MessageDeliveryMode.PERSISTENT);
                            return message;
                        },
                        cd);

                CorrelationData.Confirm confirm =
                        cd.getFuture().get(10, TimeUnit.SECONDS);

                if (!confirm.isAck() || cd.getReturned() != null) {
                    throw new IllegalStateException(
                            "Event not confirmed or not routed");
                }

                // DB commit marking PUBLISHED is a separate operation.
                // If a crash happens before this, the same eventId may be republished.
                outbox.markPublished(event.eventId());
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                outbox.releaseForRetry(event.eventId(), "Interrupted");
                return;
            } catch (Exception e) {
                outbox.releaseForRetry(
                        event.eventId(), e.getClass().getSimpleName());
            }
        }
    }
}
```

To run this relay, enable scheduling with `@EnableScheduling`, use a `RabbitTemplate` **not in Rabbit transaction mode**, enable publisher confirms/returns as in section 6, and ensure the exchange/binding exist. `OutboxStore` must be implemented with short database transactions for each claim and state update. Never hold a DB transaction open across a network publish under the mistaken belief that you achieved a distributed commit.

**Unavoidable failure point:**

```text
1. Relay publishes event_id=E1.
2. RabbitMQ stores the event and returns publisher confirm ACK.
3. Relay crashes BEFORE markPublished(E1) commits in PostgreSQL.
4. Another relay sees E1 still needs publishing and resends it.
5. Consumer receives E1 twice → must handle idempotently.
```

This is a recoverable **at-least-once publication** design, not *exactly-once delivery*.

## 8. Idempotent Consumer and Inbox: Handling Duplicates on the Receiving Side

Upon receiving `OrderCreated`, the shipping service must create exactly one shipment for `orderId`. The sender may emit duplicates due to a lost confirm; the receiver may also get redeliveries if it committed to the database before ACKing the message.

One deduplication approach is saving `event_id` into an **inbox** in the same database transaction as creating the shipment. This example uses PostgreSQL `ON CONFLICT DO NOTHING` to insert the event ID **atomically**, rather than calling `existsById()` followed by INSERT (which has a race condition when two consumers run concurrently).

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ShipmentCommandService {
    private final JdbcTemplate jdbc;

    public ShipmentCommandService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void createShipmentOnce(UUID eventId, String orderId) {
        int inserted = jdbc.update(
                "INSERT INTO inbox_events(event_id) VALUES (?) " +
                "ON CONFLICT (event_id) DO NOTHING",
                eventId);

        if (inserted == 0) {
            return; // Already committed this event in a previous run.
        }

        jdbc.update(
                "INSERT INTO shipments(order_id, status) VALUES (?, ?) " +
                "ON CONFLICT (order_id) DO NOTHING",
                orderId, "PENDING");

        // If the DB rolls back, both inbox and shipments roll back.
    }
}
```

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ShipmentEventListener {
    private final ShipmentCommandService shipmentService;

    public ShipmentEventListener(ShipmentCommandService shipmentService) {
        this.shipmentService = shipmentService;
    }

    @RabbitListener(queues = "shipping.order-created.q")
    public void onOrderCreated(Message message) {
        String rawEventId =
                message.getMessageProperties().getMessageId();
        if (rawEventId == null) {
            throw new IllegalArgumentException("Missing event ID");
        }

        UUID eventId = UUID.fromString(rawEventId);
        String orderId = new String(
                message.getBody(), StandardCharsets.UTF_8);

        shipmentService.createShipmentOnce(eventId, orderId);
        // With AUTO acknowledge, the listener returns after the service transaction
        // commits; container ACKs. If ACK is lost, redelivery is deduplicated.
    }
}
```

This is a reference pattern: declare/bind `shipping.order-created.q`, configure an appropriate message converter for real payloads, and define an error handling policy when an event lacks an ID or fails schema validation. Permanent data errors should route to a DLQ per policy to avoid tight requeues. APIs outside the database also need idempotency keys or compensating mechanisms, because a DB inbox will not roll back an HTTP request that already succeeded.

**Why have both `eventId` and `orderId`?** `eventId` identifies *the event emission* for delivery deduplication, whereas `orderId` identifies *the business entity*. One order can have several distinct events; never collapse all of them into a single event merely because they share `orderId`.

## 9. Choosing a Strategy by Reliability Requirements

| Design Approach | Strengths | Limits to Accept |
| --- | --- | --- |
| Database `@Transactional` + direct publish | Few components, low latency | Not atomic across DB/Rabbit; risks phantom/missing events |
| `channelTransacted=true` + DB transaction manager | Coordinates rollback/commit via Best Efforts 1 Phase Commit; suits some transactional listeners | Failure window still exists after DB commit before Rabbit commit; Rabbit tx adds overhead |
| Rabbit publisher confirms, without outbox | Knows the broker confirmed publish (or returned message) | Not atomically tied to DB commit; outcome can be ambiguous on network drops |
| Transactional outbox + confirms | DB and event-emit intent commit together; relay retries after crashes | Publishes can duplicate; requires relay, monitoring, and deduplication |
| Transactional inbox + idempotent handler | Prevents duplicate DB side effects on duplicate/redelivery | Does not cover side effects outside the DB; external systems need their own idempotency |
| CDC from outbox | Relay reads transaction log, reducing constant polling | Adds infrastructure and operations; still needs duplicate/idempotency handling |

There is no single best choice for every problem. For critical business events that must accurately reflect committed data changes, an **outbox is usually the clear foundational choice**. For internal tasks that can be reprocessed using business keys, a listener with local transactions, timely ACKs, and idempotency may already suffice.

### Event Ordering Considerations

An outbox guarantees the publish intent is stored, but if there are multiple relays or queues, **per-aggregate event ordering** must be designed separately. For example, an order emits `OrderCreated` then `OrderCancelled`; if the two events arrive out of order, the consumer must use an aggregate `version`/sequence and enforce valid ordering. Do not assume global ordering from `created_at` or a queue with multiple consumers.

## 10. Testing Failure Windows, Not Just the Happy Path

To evaluate a design, set up a lab with `orders`, `outbox_events`, a RabbitMQ broker, a relay, and `shipping.order-created.q`. For each run, use a distinct `orderId` and `eventId`, logging timestamps for DB commit, publish, confirm, ACK, and consumer transaction commit.

| Test | Intentional Fault Point | Expected Outcome |
| --- | --- | --- |
| A. DB rollback | Throw exception after INSERT order + outbox, before commit | No order, no committed outbox row, relay sends no event |
| B. Broker offline | Create order successfully, then stop RabbitMQ before relay publishes | Order and `PENDING` outbox row remain; relay retries when broker recovers |
| C. Relay dies after confirm | Kill relay after broker confirm, before `markPublished` | Event may republish; same `eventId`; inbox blocks duplicate shipment creation |
| D. Consumer dies after DB commit | Kill consumer before ACK | Broker may redeliver; DB already has inbox/shipment; handler skips duplicate effect |
| E. Unroutable publish | Remove binding or use wrong routing key | `mandatory`/returned message detects it; outbox is not `PUBLISHED` |
| F. DB commit succeeds, Rabbit tx commit fails | Inject connection error during Best Efforts AMQP commit | DB does not auto-rollback; must reconcile, allow redelivery, and handle idempotently |
| G. Concurrent duplicates | Two consumers receive the same `eventId` simultaneously | `inbox_events.event_id` unique key and DB transaction prevent double DB side effects |

**Useful observability signals:** overdue `PENDING`/`SENDING` outbox counts, latency from `created_at` to confirm, publisher nack/return rate, relay retry count, consumer redelivery count, deduplicated inbox records, and events needing reconciliation. Alert when the outbox accumulates abnormally; having a DLQ alone is not enough to safeguard the entire delivery pipeline.

## 11. Misconceptions to Avoid

1. **"`@Transactional` wraps `RabbitTemplate`, so both sides are atomic."** Incorrect. Transaction managers have resource scopes; they do not automatically provide 2PC.
2. **"`RabbitTransactionManager` is XA."** Incorrect. It manages RabbitMQ transactions and does not provide XA between a database and the broker.
3. **"`channelTransacted=true` completely eliminates lost events."** Incorrect. Commit can still fail on the Rabbit side after the database has committed.
4. **"Publisher confirm ACK means consumer processing finished."** Incorrect. Confirms belong to publishing; consumer ACKs belong to delivery processing.
5. **"If a confirm times out, the broker definitely did not receive the event."** Incorrect. The outcome can be indeterminate; resending requires a stable ID and an idempotent consumer.
6. **"Marking the outbox PUBLISHED before publishing is faster."** It can permanently lose events if the process crashes in between.
7. **"Upon receiving an event, just check `exists(eventId)` and then INSERT."** Two consumers can both see it missing; use a unique constraint and atomic INSERT inside the transaction.
8. **"Exactly-once is just enabling a RabbitMQ option."** Incorrect for arbitrary side effects across databases, HTTP APIs, and brokers; achieve effective once-only behavior through business keys, idempotency, or suitable coordination mechanisms.

## 12. Self-Check Questions

1. If `RabbitTemplate.convertAndSend(...)` returns normally inside `@Transactional`, why can PostgreSQL still roll back while the event already exists on the broker?
2. In Best Efforts 1 Phase Commit, which failure point leaves the database committed while the Rabbit transaction's commit is uncertain? Why can't the database be rolled back afterward?
3. How does `RabbitTransactionManager` differ from `DataSourceTransactionManager` in resource scope? Does either manager create XA between RabbitMQ and a database?
4. Why must publisher confirm ACKs be checked alongside `mandatory`/returns when you need assurance a message reached a queue?
5. What does an outbox preserve while the broker is offline? Why can a relay still send the same event twice?
6. In a consumer, why must inserting `eventId` into the inbox table sit in the same transaction as the business update?
7. When a consumer receives a redelivered message after the database already committed before the broker received ACK, what information should it rely on to decide to ACK without repeating side effects?
8. Design `lease_until` and `attempt_count` for an outbox relay running across three instances. Which race conditions must be avoided?
9. If a consumer calls a third-party payment API that lacks idempotency keys, why is a DB inbox transaction **not enough** to guarantee no double charge?

**Takeaway:** **A commit in one system cannot automatically roll back a completed commit in another system.** Spring AMQP supports RabbitMQ transactions and Best Efforts 1 Phase Commit with a database, yet a failure window remains between the two commits. For critical events, commit **data and outbox in the same database transaction**, relay using publisher confirms, monitor retries, and use idempotent consumers to handle duplicates.

### References

- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): `channelTransacted`, external transaction managers, Best Efforts 1 Phase Commit, rollback, and failure capture.
- [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate`, publisher confirms, returned messages.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): differences between ACK, publisher confirms, and AMQP transactions.

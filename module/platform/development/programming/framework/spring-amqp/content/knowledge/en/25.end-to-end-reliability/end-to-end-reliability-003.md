# Publisher Confirms, Consumer Acks, and Each Party's Responsibilities

## 1. End-to-End Reliability Does Not Live in a Single ACK Signal

In **Spring AMQP**, applications typically use `RabbitTemplate` to send messages and `@RabbitListener` to consume messages from RabbitMQ. Combining exchanges, queues, bindings, delivery confirmations, retries, dead-lettering, and transactions builds a more reliable asynchronous processing flow. However, **there is no single ACK that confirms the entire business operation succeeded**.

Consider a scenario where the Order Service emits an `OrderCreated` event for the Inventory Service to reserve stock:

1. Order Service writes the order to the database.
2. Order Service publishes `OrderCreated(orderId=O-1001)` to RabbitMQ.
3. RabbitMQ routes the event into the `inventory.order-created` queue.
4. Inventory Service reads the event and updates stock in its database.
5. Consumer sends an ACK so RabbitMQ removes the processed delivery.

In steps 2–3, **publisher confirm** answers the question: *did the broker accept the publish under RabbitMQ's confirmation mechanism?* In steps 4–5, **consumer ACK** answers: *did the consumer confirm receipt of the delivery?*

A positive publisher confirm **does not confirm** that inventory was updated. A consumer ACK **does not prove** that the order and inventory committed in a single distributed transaction. These two signals protect **two different boundaries**.

### Lesson Objectives

- Distinguish between positive/negative publisher confirms, publisher returns, consumer ACKs, and NACKs/rejects.
- Identify the responsibilities of the producer, RabbitMQ, the consumer, and the database across the entire message journey.
- Configure `publisher-confirm-type: correlated`, `publisher-returns`, and `mandatory` when using `RabbitTemplate`.
- Place consumer ACK after business logic has completed at the proper boundary, and recognize the gap between DB commit and ACK.
- Combine publisher confirms, transactional outbox, idempotency, retries, and dead-lettering according to the required level of guarantee.

## 2. One Diagram, Multiple Confirmation Boundaries

```mermaid
sequenceDiagram
    autonumber
    participant O as Order Service (Producer)
    participant OD as Order DB
    participant R as RabbitMQ
    participant I as Inventory Service (Consumer)
    participant ID as Inventory DB
    O->>OD: Commit Order + Outbox event
    OD-->>O: Commit OK
    O->>R: basic.publish(eventId=E-1001)
    R->>R: Accept publish, route to queue
    R-->>O: Publisher confirm ACK
    Note over O,R: Broker confirmation, not yet business confirmation
    R->>I: basic.deliver(E-1001)
    I->>ID: Record reservation (check idempotency)
    ID-->>I: Commit OK
    I-->>R: Consumer basic.ack(deliveryTag)
    Note over R,I: Broker can remove the ACKed delivery
```

In the diagram, the producer saves the event to an outbox before publishing to prevent event loss if the database commits successfully and the process crashes before sending. The outbox pattern is explained in section 8; publisher confirms and consumer ACKs still work even if an application does not yet use an outbox.

| Signal/Milestone | Who emits it? | What does it confirm? | What does it NOT confirm? |
|---|---|---|---|
| Producer business transaction commit | Producer's database | Business data committed under DB guarantees | That the event reached RabbitMQ |
| Publisher confirm ACK | RabbitMQ to publisher | Broker accepted the publish per confirm rules and topology durability | Whether the queue has consumers; whether consumer finished; whether downstream DB committed |
| Publisher confirm NACK | RabbitMQ to publisher | Broker could not confirm the publish succeeded | Does not by itself fully describe downstream status |
| Publisher return (`basic.return`) | RabbitMQ to publisher when `mandatory` and unroutable | Published message was not routed to any matching queue under return conditions | Not a consumer NACK; confirm can still be ACK |
| Consumer ACK (`basic.ack`) | Consumer to RabbitMQ | Consumer accepts responsibility for the delivery per application contract | That business logic definitely succeeded if code ACKs too early |
| Consumer NACK/reject | Consumer to RabbitMQ | Delivery was not accepted; requests requeue or reject | Guaranteed retry success; guaranteed DLQ |
| Consumer business transaction commit | Consumer's database | Data write operations committed | That the broker received the ACK from the consumer |

The core point is that signals across different systems **do not form a single atomic transaction**. A sound system must know what happens when a crash occurs between any two milestones.

## 3. Publisher Confirm: Responsibility from Producer to RabbitMQ

### 3.1. Positive confirm and negative confirm

RabbitMQ provides **publisher confirms**: the publisher enables confirm mode on the channel; the broker asynchronously emits ACKs or NACKs for publish commands. This is a confirmation stream **per publisher channel**, completely distinct from consumer acknowledgements.

- **Positive confirm (ACK):** the broker confirms the publish was handled under the guarantees provided by the exchange/queue and queue type. For persistent messages sent to durable queues, confirmation conditions relate to durable recording according to that queue type's mechanism; for quorum queues, quorum rules apply. Do not extrapolate this into "every downstream system succeeded."
- **Negative confirm (NACK):** the broker could not confirm the publish succeeded. The producer must record the error and decide to retry or mark the state as unknown.
- **No confirm before timeout:** the producer **cannot know for sure** whether the broker received it. Losing connection after the broker receives the message but before the confirm reaches the producer creates an **unknown outcome**. Retries must be safe against duplicate sends.

Do not interpret a confirm as a consumer ACK: even when a queue has zero consumers, the broker can still return a valid publisher confirm ACK after accepting the message into the topology.

### 3.2. Confirm ACK does not mean the message reached a queue

Suppose a producer publishes to exchange `orders.events` with routing key `order.created`, but no matching binding exists yet. If the exchange exists, RabbitMQ can handle the publish validly even though the message is not placed in any queue.

When `mandatory=false`, an unroutable message can be dropped while the publisher still receives a **positive confirm**. To detect this with standard exchanges, enable:

- `publisher-returns: true` on the connection factory to receive publisher returns.
- `mandatory: true` on `RabbitTemplate` (or `spring.rabbitmq.template.mandatory=true`).

If the message cannot be routed, RabbitMQ sends `basic.return`, while the publish may still receive a **publisher confirm ACK** because the broker processed the publish request. Therefore you must check **both confirm and return**.

Note: alternate exchanges, specialized routing topologies, and broker policies can change when a message is returned. A return indicates routing status under RabbitMQ rules, not proof of consumer receipt.

### 3.3. Four outcomes to interpret

| Confirm | Return | Interpretation | Suggested action |
|---|---|---|---|
| ACK | No | Broker confirmed publish; message was not returned as unroutable under config | Mark broker-accepted; track business processing separately |
| ACK | Yes | Exchange accepted publish, but message was unrouted and returned | Check exchange, routing key, binding; do not treat as delivered |
| NACK | Yes or No | Broker did not confirm publish succeeded | Record failure/incomplete state and perform controlled retry |
| Timeout/disconnect | Unknown | No conclusive outcome for that publish attempt | Keep event in outbox, retry with same event ID and idempotent consumer |

In this document, **broker-accepted** is a technical state on the publish path; it should never be named `PROCESSED` or `DELIVERED_TO_BUSINESS`.

## 4. Spring Boot and RabbitMQ Topology Configuration

This example uses Spring Boot with the `spring-boot-starter-amqp` dependency, a running RabbitMQ instance, and a Spring AMQP version supporting correlated confirms via `CorrelationData`. A publisher configuration can be written as:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
```

In real environments, do not hard-code passwords in source code and do not use the `guest` account for remote connections. Configure credentials via a secret manager or environment variables. Also configure reconnection mechanisms and connection/channel monitoring.

### 4.1. Declaring exchange, queue, and binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderEventTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String ROUTING_KEY = "order.created";
    public static final String QUEUE = "inventory.order-created";
    public static final String DLX = "inventory.dlx";
    public static final String DEAD_KEY = "inventory.failed";

    @Bean("orderEventsExchange")
    DirectExchange orderEventsExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean("inventoryOrderQueue")
    Queue inventoryOrderQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    Binding orderEventBinding(
            @Qualifier("inventoryOrderQueue") Queue queue,
            @Qualifier("orderEventsExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(ROUTING_KEY);
    }

    @Bean("inventoryDeadLetterExchange")
    DirectExchange inventoryDeadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean("inventoryDeadQueue")
    Queue inventoryDeadQueue() {
        return QueueBuilder.durable("inventory.dead").build();
    }

    @Bean
    Binding inventoryDeadBinding(
            @Qualifier("inventoryDeadQueue") Queue queue,
            @Qualifier("inventoryDeadLetterExchange") DirectExchange dlx) {
        return BindingBuilder.bind(queue)
                .to(dlx)
                .with(DEAD_KEY);
    }
}
```

A **durable exchange**, **durable queue**, and **persistent message** work together to raise data safety across broker restarts. These properties do not replace publisher confirms, nor do they guarantee every message survives every hardware failure or cluster misconfiguration. Choose queue types, replication policies, backups, and operations according to real requirements.

In RabbitMQ, a DLX defines where dead-lettered messages go under specific conditions (reject without requeue, TTL, queue limits, etc., depending on queue type). Having a DLX does not mean every application error automatically goes to the DLQ; the consumer must emit the appropriate signal or the application must explicitly republish.

## 5. Sending Messages with RabbitTemplate, CorrelationData, and Checking Returns

Spring AMQP's `CorrelationData` lets you match a publish call with its corresponding publisher confirm. It is **not** the `correlationId` used to match request–reply, nor is it the consumer's `deliveryTag`.

For clarity, the producer sends a string payload containing `orderId` and uses `eventId` as `messageId`. In real systems, the payload may be a versioned JSON schema; compatible converters are needed on both producer and consumer.

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.ReturnedMessage;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmedOrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public ConfirmedOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String eventId, String orderId) {
        CorrelationData correlation = new CorrelationData(eventId);

        rabbitTemplate.convertAndSend(
                OrderEventTopology.EXCHANGE,
                OrderEventTopology.ROUTING_KEY,
                orderId,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                correlation
        );

        try {
            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(10, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                throw new IllegalStateException(
                        "Broker NACK publish eventId=" + eventId
                        + "; reason=" + confirm.getReason());
            }

            ReturnedMessage returned = correlation.getReturned();
            if (returned != null) {
                throw new IllegalStateException(
                        "Message returned: eventId=" + eventId
                        + ", replyCode=" + returned.getReplyCode()
                        + ", replyText=" + returned.getReplyText());
            }

            // Succeeded at the PUBLISH BOUNDARY: broker confirmed,
            // message was not returned as unroutable.
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                    "Interrupted while waiting for publisher confirm", ex);
        } catch (ExecutionException | TimeoutException ex) {
            throw new IllegalStateException(
                    "Unable to determine publish outcome eventId=" + eventId,
                    ex);
        }
    }
}
```

This is an example of **waiting synchronously for confirm** so success conditions are easy to see. It is only suitable for publish paths or outbox relays with controlled concurrency and timeouts; do not use this pattern as-is to block bursts of HTTP requests under high load. In high-throughput applications, you can handle publisher confirms asynchronously with callbacks or `CompletableFuture`, while still maintaining a status table keyed by event ID.

Rules to follow when applying this:

- `publisher-confirm-type: correlated` must actually apply to the `ConnectionFactory` used by `RabbitTemplate`; if you create a connection factory manually, configure it accordingly.
- `publisher-returns: true` and `mandatory: true` must both be active to detect unroutable messages via returns. `CorrelationData#getReturned()` lets you inspect the corresponding returned message; in this Spring AMQP mechanism, the returned message is attached to correlation data before the confirm future completes.
- When a publish/confirm times out, **do not mark the event as successfully sent**. Because RabbitMQ may have received the event, replays must use the same event ID with an idempotent consumer.
- Each publish needs its own `CorrelationData` with a meaningful, stable ID for tracking. The correlation data ID supports publish confirmation; `messageId` is message metadata that consumers can use for deduplication.
- `MessageDeliveryMode.PERSISTENT` should be paired with a durable queue. Persistent messages sent to non-durable queues still lack the durability guarantees applications usually expect.

### 5.1. What are publisher confirm callbacks used for?

When you do not want to wait on each publish call, `RabbitTemplate` can use callbacks:

```java
rabbitTemplate.setConfirmCallback((correlation, ack, cause) -> {
    String eventId = correlation == null ? "unknown" : correlation.getId();

    if (ack) {
        // Record broker confirm ACK by eventId.
        // Still must check publisher return when routing is mandatory.
    } else {
        // Record NACK and route event into a controlled retry path.
    }
});

rabbitTemplate.setReturnsCallback(returned -> {
    // Record metric/alert for unroutable message.
    // Log exchange, routingKey, replyCode, replyText, and messageId.
});
```

These two callbacks are an **alternative pattern to waiting on the future in the previous example**—do not design two separate paths updating completion state concurrently and causing races. The callback arrives after `convertAndSend`; you must persist pending publish state **before** relying on callbacks. Do not run slow business logic, long blocking calls, or large transactions directly on the confirm handler thread; offload state updates to an appropriate worker.

### 5.2. When a publish does not enter a queue

To test returns yourself, temporarily change the routing key to `order.unknown` with no matching binding. With the exchange still existing, `mandatory=true`, and returns enabled, the producer can receive a **confirm ACK accompanied by a returned message**. Record the state as "routing failed"; **do not** assume Inventory received the event.

If the exchange does not exist, the broker may close the channel with a protocol exception instead of sending a normal publisher return. Error handling must account for channel/connection failures and timeouts; do not assume every misdirected send manifests as a `ReturnedMessage`.

## 6. Consumer ACK: Responsibility from RabbitMQ to Consumer

Consumer ACK is the signal sent by the consumer to the broker after receiving a delivery. With `@RabbitListener`, Spring AMQP typically uses `AcknowledgeMode.AUTO`: the container acknowledges automatically if the listener **returns normally**; if the listener fails, it applies the exception-handling, reject, or requeue policy.

| Spring ACK mode | Basic behavior | Risk if misused |
|---|---|---|
| `AUTO` | Spring listener container ACKs after the callback succeeds; exceptions go through error handling | Returning early while background work is still running causes premature ACK |
| `MANUAL` | Application explicitly calls `basicAck` or `basicNack/basicReject` | Forgetting to ACK, ACKing the wrong tag/channel, or ACKing before commit |
| `NONE` | RabbitMQ auto-acks when delivery is dispatched | Broker does not wait for processing outcome; failures after dispatch are not recovered via consumer ACK |

Specifically, **`AcknowledgeMode.AUTO` is not RabbitMQ auto-ack**. In Spring AUTO, consumer acknowledgements still exist and are controlled by the Spring container.

### 6.1. AUTO example: ACK after the service has committed

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryOrderListener {
    private final InventoryService inventoryService;

    public InventoryOrderListener(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @RabbitListener(queues = OrderEventTopology.QUEUE)
    public void onMessage(Message message) {
        String eventId = message.getMessageProperties().getMessageId();

        if (eventId == null || eventId.isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                    "Missing messageId used for deduplication");
        }

        String orderId = new String(
                message.getBody(), StandardCharsets.UTF_8);

        // @Transactional method on service, invoked through Spring proxy.
        // Must complete/commit before this method returns normally.
        inventoryService.reserveOnce(eventId, orderId);
    }
}
```

In this example, `reserveOnce` must use a DB transaction and deduplication. Because the service call finishes after the transaction commits (when the transactional proxy returns), the listener returns normally only after the commit milestone, and only then does the container send the ACK. If the handler throws an exception, Spring handles the error per container configuration. **Do not** confuse this with an exactly-once guarantee: the broker can still redeliver the message after commit but before receiving the ACK.

If a listener simply does:

```java
@RabbitListener(queues = "inventory.order-created")
public void onMessage(Message message) {
    executor.execute(() -> inventoryService.reserve(...));
    // Returns immediately: container can ACK before the job finishes.
}
```

then failures in the background job no longer reflect in the callback outcome. When true asynchronicity is needed, use a return type supported by Spring AMQP (such as `CompletableFuture<?>` on supported versions) so the container waits for the result, or use `MANUAL` with proper channel management. Never call `basicAck` for deliveries whose ACK is already managed by the framework via async return.

### 6.2. MANUAL example: ACK on success, reject on error

The example below is an **alternative to the AUTO listener above**. When practicing, register only **one** listener on the queue so verification is clear.

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualInventoryListener {
    private final InventoryService inventoryService;

    public ManualInventoryListener(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @RabbitListener(
            queues = OrderEventTopology.QUEUE,
            ackMode = "MANUAL"
    )
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            String eventId = message.getMessageProperties().getMessageId();
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException("Missing messageId");
            }

            String orderId = new String(
                    message.getBody(), StandardCharsets.UTF_8);
            inventoryService.reserveOnce(eventId, orderId);
        } catch (Exception failure) {
            // Example chooses to reject so the configured DLQ receives it.
            // Production must classify permanent vs. transient errors.
            channel.basicNack(tag, false, false);
            return;
        }

        // Runs only after the service completed and committed successfully.
        channel.basicAck(tag, false);
    }
}
```

The `multiple=false` parameter ensures ACKing/NACKing **a single delivery tag**. Never pass a delivery tag across channels; tags are scoped to the receiving channel. If `basicAck` hits a connection error, whether the broker received the ACK may be unknown; **do not** assume sending an extra NACK will fix it. When a channel/connection closes with unacked messages, the broker may redeliver them, so processing must be idempotent.

In the code above, `basicNack(tag, false, false)` requests **no requeue** and routes the message to the DLQ if the DLX/routing is configured. For transient errors, you can use bounded retries, a delayed retry topology, or another capped mechanism. Never use `requeue=true` indefinitely for recurring errors.

## 7. DB Commit and ACK Are Not Atomic

The typical sequence chosen when a consumer writes to a DB:

```text
receive -> validate -> begin DB transaction -> write -> commit DB -> ACK
```

This order avoids ACKing before data is written, yet a gap still remains:

```mermaid
sequenceDiagram
    autonumber
    participant R as RabbitMQ
    participant C as Consumer A
    participant DB as Inventory DB
    participant C2 as Consumer B
    R->>C: Deliver eventId=E-1001
    C->>DB: Write reservation(orderId=O-1001)
    DB-->>C: Commit succeeded
    Note over C,R: Crash before broker receives ACK
    C--xR: Connection lost
    R->>C2: Redeliver eventId=E-1001
    C2->>DB: Check unique eventId
    DB-->>C2: Already processed, skip repeating side effect
    C2->>R: ACK delivery
```

If the consumer merely runs `UPDATE inventory SET reserved = reserved + 1` each time it reads the event without deduplication, `O-1001` could have stock reserved twice. A reliable end condition is **at-least-once delivery + idempotent processing**, rather than assuming exactly-once from ACK.

### 7.1. Idempotency via a unique key in the database

PostgreSQL example showing how to build a unique processing record:

```sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(80) NOT NULL,
    message_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, message_id)
);
```

Within the same database transaction, the consumer records the processing marker and then applies the business operation. `ON CONFLICT DO NOTHING` is PostgreSQL syntax; for other databases, use the equivalent upsert/unique constraint mechanism.

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryService {
    private final JdbcTemplate jdbc;

    public InventoryService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void reserveOnce(String eventId, String orderId) {
        int inserted = jdbc.update("""
            INSERT INTO processed_messages(consumer_name, message_id)
            VALUES (?, ?)
            ON CONFLICT DO NOTHING
            """, "inventory-order-created", eventId);

        if (inserted == 0) {
            return; // Redelivery or duplicate publish already processed.
        }

        // Business example: requires a matching inventory_reservations table.
        // UNIQUE(order_id) is an appropriate additional business constraint.
        jdbc.update("""
            INSERT INTO inventory_reservations(order_id, status)
            VALUES (?, 'RESERVED')
            ON CONFLICT (order_id) DO NOTHING
            """, orderId);
    }
}
```

The key invariant to keep is **writing `processed_messages` and the business update in the same transaction**. If the transaction rolls back, the processed marker also rolls back so the message can be retried. If commit succeeds and the ACK is lost, the next attempt detects the existing event ID and skips reapplying the side effect.

`eventId` must remain stable across retries/republishes. Do not generate a new ID for the same event when an outbox relay retries; if the ID changes, the consumer cannot detect duplicates using the old key.

The example assumes a schema `inventory_reservations(order_id, status)`, which you need to create in your lab exercise. If the business logic writes multiple records or calls APIs outside the DB, design separate idempotency for each of those side effects.

## 8. Producer Responsibility: Transactional Outbox + Confirm

Publisher confirms **cannot by themselves bridge** the gap between the producer's DB commit and publishing to the broker.

### 8.1. Two naive sending approaches and their failure windows

**Write to DB first, then publish:**

```text
Order DB commit OK -> app crash -> RabbitMQ has not received OrderCreated
```

The order exists without an event. Publisher confirms do not help because the publish call never occurred.

**Publish first, then write to DB:**

```text
RabbitMQ confirm ACK -> Order DB rollback/crash
```

A consumer may process an event for an order that was never committed. Because the DB and RabbitMQ are independent, merely swapping their order does not eliminate these two failures.

### 8.2. Transactional outbox

**Transactional outbox** persists the business state and an unsent event record **in the same database transaction**. A worker reads the outbox and publishes afterward. It updates the record after receiving the confirm/return result.

```mermaid
flowchart TD
    A["Receive create order command"] --> B["DB transaction: write Order + Outbox(eventId)"]
    B --> C{"Commit succeeded?"}
    C -->|No| D["Roll back both Order and Outbox"]
    C -->|Yes| E["Relay reads unpublished event"]
    E --> F["RabbitTemplate publish + CorrelationData"]
    F --> G{"Confirm ACK and no return?"}
    G -->|No or timeout| H["Keep pending; retry with backoff"]
    H --> E
    G -->|Yes| I["Mark outbox published"]
    I --> J["Consumer receives and processes idempotently"]
```

Minimal schema:

```sql
CREATE TABLE outbox_events (
    event_id VARCHAR(120) PRIMARY KEY,
    event_type VARCHAR(100) NOT NULL,
    payload TEXT NOT NULL,
    state VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);
```

Inside one transaction:

```java
@Transactional
public void createOrder(CreateOrderCommand command) {
    // Write Order to DB.
    orderRepository.save(...);

    // Same transaction: insert outbox with a unique eventId,
    // e.g., a UUID generated once for this business event.
    outboxRepository.insert(eventId, "OrderCreated", orderId);
}
```

This is **business-level pseudocode**, where `CreateOrderCommand`, repositories, and `eventId/orderId` variables must be defined in the application. Its goal is to highlight the transaction boundary, not present a complete Java program.

A relay can execute these steps:

1. Select `PENDING` events using a claim/lease mechanism so multiple workers do not accidentally process duplicates.
2. Publish with a stable `eventId` as `CorrelationData.id` and `messageId`.
3. Only on confirm ACK **and no return**, mark `PUBLISHED` in the DB.
4. On NACK, return, timeout, or relay crash, retain the state to retry with backoff, limits, and alerts.
5. Run reconciliation for records pending too long; do not delete records until the retention policy is satisfied.

**Duplicates can still occur:** the broker sends confirm ACK, then the relay crashes **before** updating the outbox to `PUBLISHED`. On restart, the relay publishes the same event again. The idempotent consumer in section 7 closes this gap.

In real systems, do not let multiple instances scan `PENDING` records without locking, and do not keep a DB transaction open while waiting for a broker confirm. Use state columns, leases, ownership, or a consistent job-queue mechanism to handle races, retries, and recovery when workers die.

## 9. Each Party's Responsibilities in a Reliable Pipeline

| Component | Responsible for | Must NOT assume |
|---|---|---|
| Producer/Order Service | Generating stable event IDs; ensuring DB + outbox commit together; sending persistent messages; waiting for confirms and handling returns; safe retries | That calling `convertAndSend` means the broker stored it or downstream processed it |
| RabbitMQ broker | Routing via exchanges/bindings; maintaining queues per configured type/durability; emitting publisher confirms; dispatching deliveries; waiting for consumer ACK under manual acknowledgements | That the broker shares a transaction with either service's business database |
| Consumer/Inventory Service | Executing business logic; validating messages; deduplicating; committing before ACK; classifying errors for retry/DLQ; tracking progress | That each event is delivered only once or that ACK implies DB committed |
| Database | Commit, rollback, unique constraints, idempotency, outbox/inbox | That DB commit automatically sends consumer ACK or publisher confirm |
| Operations/Observability | Monitoring pending outbox, confirm NACK/timeout, publisher returns, queue backlog, unacked, DLQ, and business errors | That reliability exists just because a dashboard shows "connected" |

### Four application states to distinguish

An event can carry distinct states such as:

- `BUSINESS_COMMITTED`: Order and outbox record committed.
- `BROKER_ACCEPTED`: Confirm ACK, no unroutable return.
- `CONSUMER_APPLIED`: Consumer committed the business work or durable result record.
- `CONSUMER_ACKED`: Consumer ACKed the delivery to the broker.

The last two states can be observed through the consumer system, yet **the producer does not learn them automatically** from publisher confirms alone. If upstream needs certainty that downstream business work finished, design an explicit **business completion event**, status API, workflow/saga, or suitable response channel with correlation IDs.

Do not treat request–reply `correlationId`, publisher confirm `CorrelationData`, and consumer idempotency `messageId` as synonyms:

| ID | Primary scope | Example |
|---|---|---|
| `CorrelationData.id` | Matching a publish command with a publisher confirm in Spring | `E-1001` |
| `MessageProperties.messageId` | Application message/event ID passed to consumer, useful for deduplication | `E-1001` |
| `MessageProperties.correlationId` | Request–reply correlation or business correlation by contract | `REQ-203` |
| `deliveryTag` | Identifying a single delivery on a RabbitMQ channel | `42` |

You may choose the same `eventId` string for the first two IDs for convenient cross-referencing, but the two APIs serve **two distinct purposes**.

## 10. Failure Analysis by Location

| Failure point | What can happen | Recovery approach |
|---|---|---|
| Producer DB commits before publish, app crashes | Event lost if send intent was not persisted | Transactional outbox |
| Publish to valid exchange, routing key does not match | Confirm ACK even though message is returned or dropped | `mandatory` + publisher returns; verify topology |
| Broker returns NACK | Publish was not confirmed successful | Record NACK, keep outbox, controlled retry |
| Publisher times out before confirm | Broker may or may not have received the message | Retry with same event ID; consumer idempotency |
| Publisher receives confirm ACK, relay crashes before marking sent | Event may be republished | Outbox + idempotent consumer |
| Broker delivers message, consumer crashes before DB commit | Unacked delivery may be redelivered | Transaction rollback + retry |
| Consumer DB commits, crashes before ACK | Message redelivered even though side effect completed | Inbox/`processed_messages` + unique constraint |
| Consumer throws permanent data error | Continuous retries turn into a poison message | Reject without requeue, DLQ/error record |
| Queue has no active consumer | Backlog grows even while publisher confirms still ACK | Monitor `messages_ready`, SLA alerts |
| Consumer ACKs before background job finishes | Job fails while broker already deleted delivery | Wait for completion; async listener return or properly timed MANUAL ACK |
| DLX has no target binding | Rejected message may not reach expected error storage | Verify DLX/routing/queue and alert |

### Why not enable `requeue=true` indefinitely?

`basicNack(tag, false, true)` tells the broker to redeliver the message, but **does not automatically add delay or a retry cap**. If a message keeps failing due to bad data, the system can enter a hot loop, saturating CPU and consumer resources.

Classify errors: schema/validation failures are usually permanent errors, so reject without requeue to DLQ; transient database errors can retry with caps and backoff before moving to DLQ. In-listener retries (Spring Retry) and broker redelivery are **two separate layers**, and attempt counts can compound. When choosing a recoverer, check whether it returns normally (causing the container to ACK), throws a reject exception, or republishes to an error exchange.

### Publisher confirms are not equivalent to RabbitMQ transactions

RabbitMQ supports AMQP transactions and Spring AMQP provides ways to configure transactional channels, yet committing a broker transaction still **does not automatically become a shared atomic commit** with another database. Publisher confirms are typically used for high-throughput publishing flows and asynchronous handling; choose transactions or confirms based on specific constraints, and avoid mixing both on the same channel without understanding their interaction. For synchronizing DB writes and publishing, transactional outbox usually expresses the consistency boundary more clearly.

## 11. End-to-End Observability

Measure each stage rather than collapsing everything into a single "message success" metric:

- **Producer:** pending outbox count, relay wait time, time to confirm, confirm NACK count, timeouts, returns, connection/channel errors, and publish retries.
- **Broker:** `messages_ready`, `messages_unacknowledged`, publish/deliver/ack rates, queue state, quorum health (if using quorum queues), and dead-lettered message counts.
- **Consumer:** latency from deliver to processing/commit, business error rate, attempt counts, duplicates caught by inbox, time before ACK, and DLQ volume needing handling.
- **End-to-end:** from committed `OrderCreated` to committed `inventory reserved`, SLA-breaching events, events needing reconciliation, and replay success rate.

Structured logs should correlate by `eventId`, `orderId`, `traceId`, exchange, routing key, queue, consumer instance, confirm outcome, and DB outcome. Never log tokens, sensitive payment details, or payloads containing personal data.

Distinguish `traceId` used for distributed tracing from `messageId` used for idempotency; losing tracing context should never cause a consumer to reprocess business logic. Likewise, a message with `redelivered=true` signals a repeated delivery, but **is not a reliable retry counter**.

## 12. Verifiable Hands-On Exercises

### Exercise 1 — Confirm ACK with no consumer

Create the exchange, queue, and binding from section 4 without starting the Inventory Service. Send `E-1001` using the publisher from section 5. Observe the publisher confirm ACK even though the message remains in `messages_ready`. Explain the limits of confirms.

### Exercise 2 — Mandatory return on wrong routing key

Change `order.created` to `order.unknown` so no binding matches. Keep `mandatory=true` and `publisher-returns=true`. Observe `CorrelationData#getReturned()` is non-null while confirm may still ACK. Prove why checking only `confirm.isAck()` is insufficient.

### Exercise 3 — Missing confirm before timeout

Simulate broker/connection interruption right at publish time to see an unknown outcome. Design the relay to keep the outbox row `PENDING` and retry with the same `eventId`. Verify the consumer does not apply the event twice even if the broker accepted both sends.

### Exercise 4 — Crash after consumer DB commit

Insert a stop/crash point between `reserveOnce` committing and the consumer ACK. Restart and let RabbitMQ redeliver. Compare reservation row counts before/after and verify the unique constraint prevents duplicates.

### Exercise 5 — NACK and dead-letter

Send the consumer a message missing `messageId` or containing permanently invalid data. Use `AmqpRejectAndDontRequeueException` in AUTO or `basicNack(tag,false,false)` in MANUAL. Verify the DLX and `inventory.dead` received the failed message. Remove the DLX binding in a test environment and explain the impact.

### Exercise 6 — Outbox crash windows

Simulate three crash points: (a) after Order commit but before relay publish, (b) after confirm ACK but before outbox update, (c) after consumer commit but before ACK. Compare outbox state, queue state, and inbox/idempotency records. The goal is **no lost events and no duplicate side effects** even though messages may be sent/delivered multiple times.

### Exercise 7 — Designing an observability dashboard

Build a dashboard showing pending outbox, confirm timeouts, publisher returns, queue ready/unacked, consumer errors, DLQ depth, and end-to-end latency. Simulate a backlogged queue while confirms still ACK; explain why producer metrics alone are not enough to declare business SLAs met.

## 13. Self-Check Questions

1. Does a publisher confirm ACK prove the consumer successfully persisted data? Why or why not?
2. Why can a publish not routed to any queue still receive a publisher confirm ACK? Which additional settings and signals must be enabled and checked?
3. If a confirm times out while the broker actually received the message, what risk does a producer retry create? Which ID must stay stable?
4. If the consumer commits the DB and crashes before ACKing, what can the broker do? What database mechanism is required to stay safe?
5. Why should you not ACK when a listener has only submitted a job to an `Executor`?
6. Does reversing "DB commit then publish" into "publish then DB commit" create atomicity?
7. Does `basicNack(tag,false,false)` guarantee a message enters a DLQ? Which components must be configured?
8. If the producer must be certain Inventory reserved stock successfully, what additional mechanism must be designed beyond publisher confirms?
9. When an application enables `AcknowledgeMode.AUTO`, who actively sends the consumer acknowledgement? Is it the same as RabbitMQ auto-ack?
10. Why is idempotent processing still required even when publisher confirms, consumer ACKs, and an outbox are all in place?

## Key Takeaways

- **Publisher confirm** answers "did RabbitMQ handle the publish per broker guarantees?"; **consumer ACK** answers "did the consumer acknowledge the delivery?". Neither confirms the other's database.
- **Confirm ACK + no return** only indicates the publish path was accepted by the broker under configuration; it does not prove the consumer completed the business work.
- The producer needs an **outbox and a stable event ID** to bridge the gap between DB commit and publish. The consumer needs a **transaction and idempotency/inbox** to bridge the gap between DB commit and ACK.
- Timeouts and connection errors can leave send/receive outcomes **unknown**. Retry designs must tolerate duplicate messages; never assume end-to-end exactly-once delivery.
- Combine proper queues/exchanges/bindings, persistent messages, confirms/returns, properly timed ACKs, bounded retries, DLQs, and observability to build Spring AMQP systems that recover when individual components fail.

## References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)

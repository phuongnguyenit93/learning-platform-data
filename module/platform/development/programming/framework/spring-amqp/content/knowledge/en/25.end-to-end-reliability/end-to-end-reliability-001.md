# Why Durable Queues and Persistent Messages Are Not Enough to Guarantee Business Completion

In RabbitMQ, many applications start with two familiar settings: declaring a **durable queue** and sending **persistent messages**. This is an important foundation for reducing data loss when the broker restarts, but it is not enough to guarantee that an order has had an invoice generated, a payment has been recorded, or an email has been sent successfully.

To achieve **end-to-end reliability**, you must examine the entire journey from the transaction that creates the event, `RabbitTemplate` publishing, exchange routing to the queue, `@RabbitListener` processing, business transaction commit, through to consumer acknowledgement and failure recovery. Each leg has its own kind of confirmation and its own failure window.

This lesson belongs to the **SPRING_AMQP** module and focuses on integrating RabbitMQ with Spring AMQP via exchanges, queues, bindings, publisher confirms/returns, consumer acks, retries, dead-lettering, and transactions to build reliable asynchronous processing systems.

After this lesson, you will be able to:

- State accurately what durable queues and persistent messages protect against, as well as what they **do not protect**.
- Distinguish between **the broker accepting a message**, **the message being routed**, **the consumer receiving a delivery**, **business transaction commit**, and **the client knowing the outcome**.
- Identify the failure gaps that cause **message loss** or cause messages to be processed **multiple times**.
- Design practical flows using **publisher confirms/returns, transactional outbox, manual ack, idempotent consumers, bounded retries, and DLQs**.
- Define reliability verification criteria using fault-injection scenarios instead of checking queue configuration alone.

## 1. Defining It Right: What Does "Completed" Mean?

Suppose the Order service receives a request to create an order. It saves the order to the database and publishes an `OrderCreated` event. The Invoice service reads the event to create an invoice. Users only consider the workflow successful when the invoice appears exactly once.

```mermaid
flowchart LR
    U["Client places order"] --> O["Order service<br/>DB: order"]
    O --> P["RabbitTemplate<br/>publish OrderCreated"]
    P --> X["orders.events<br/>exchange"]
    X --> Q["invoices.order-created<br/>queue"]
    Q --> L["@RabbitListener<br/>Invoice service"]
    L --> D["DB: write invoice"]
    D --> A["Consumer ACK"]
    A --> Q
```

Point to clarify: RabbitMQ only knows about **messages/deliveries**; it does not know the business rule that "every order must have one valid invoice." If the message has entered the queue but the Invoice service keeps failing, the broker may still store the message very durably while the business process remains **incomplete**.

Therefore, separate this into at least five states:

| State | Who determines it? | What is asserted |
| --- | --- | --- |
| `ORDER_COMMITTED` | Order DB transaction | The order has been durably written |
| `EVENT_PUBLISHED` | Publisher confirm and return check | The broker accepted the publish and the request was routed according to the expected topology |
| `DELIVERED_TO_CONSUMER` | RabbitMQ delivers the message | The consumer received a delivery; it may be redelivered |
| `INVOICE_COMMITTED` | Invoice DB transaction | The invoice has been written and business invariants are satisfied |
| `PROCESSING_ACKED` | Consumer `basicAck` | The broker received the delivery acknowledgement; does not imply a correct business outcome if code acks at the wrong time |

**"ACKed" does not mean "business completed."** Conversely, **"business committed" does not guarantee the broker received the ACK**. This is the root reason why message-driven systems must support safe replay.

## 2. What Do Durable Queues and Persistent Messages Actually Protect?

### 2.1. Durable queue: the queue definition survives restarts

A queue with `durable=true` is declared so that the **queue definition** can be recovered after a broker restart. It does not automatically make every message in the queue persistent, does not guarantee healthy consumers, and does not protect data if an operator deletes the queue or changes retention policies.

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;

Queue queue = QueueBuilder.durable("invoices.order-created").build();
```

The declaration above creates a **durable classic queue** unless another queue-type configuration intervenes. If higher node-fault tolerance is required, you can explicitly choose a quorum queue for suitable use cases; **durable does not mean the queue has multiple replicas**.

### 2.2. Persistent message: requesting the broker to store messages durably

AMQP 0-9-1 defines the `deliveryMode` property. Setting `PERSISTENT` (value 2) requests that the message be stored durably when placed in an appropriate queue:

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

rabbitTemplate.convertAndSend(
    "orders.events",
    "order.created",
    orderCreatedPayload,
    message -> {
        message.getMessageProperties()
               .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        return message;
    }
);
```

This snippet assumes `rabbitTemplate` and `orderCreatedPayload` have already been created by the application. A persistent message in a durable queue has a better chance of surviving a broker restart than a transient message, but **that does not mean the `convertAndSend` call waited for the broker to write it safely**. That is the concern of **publisher confirms**.

For a message to survive a restart, you must consider **queue durability, message persistence, and the publish result together**. Furthermore, persistence does not equal availability during node loss: quorum queues use a replication/majority mechanism that differs from classic queues.

### 2.3. Two configuration flags only protect one segment of the path

| Component | Useful for | Not enough to guarantee |
| --- | --- | --- |
| `queue durable` | Queue remains declared after broker restart | Producer published successfully; consumer processed it; queue still exists if manually deleted |
| `message persistent` | Message is eligible for durable storage | Exchange routes to the right queue; message write is confirmed; application commits |
| `quorum queue` | Replicating data and keeping the queue available while quorum holds | Unpublished messages, business transactions, idempotency |
| `publisher confirm` | Broker ACK/NACK for the publish operation | Consumer received/processed the message; business commit; reply reached the client |
| `publisher return` + `mandatory` | Detecting publishes unroutable to any queue via normal routing | Queue has consumers, consumer succeeds, all fallback routing types |
| `consumer ack` | Broker knows consumer acknowledged the delivery | Database committed properly, external service completed, downstream received message |
| `retry` + DLQ | Providing an error-handling and investigation path | Automatic eventual success; total absence of duplicates |

## 3. Mapping Failure Gaps Along the Event Journey

Every arrow in the diagram is a **potential breaking point**:

```mermaid
sequenceDiagram
    participant O as Order service
    participant D1 as Order DB
    participant B as RabbitMQ
    participant I as Invoice listener
    participant D2 as Invoice DB
    O->>D1: 1. COMMIT order
    O->>B: 2. Publish OrderCreated
    B-->>O: 3. Confirm / return
    B->>I: 4. Deliver message
    I->>D2: 5. COMMIT invoice
    I-->>B: 6. basicAck
    Note over O,D1: If crash between (1) and (2):<br/>order exists but event is lost
    Note over I,D2: If crash after (5) before (6):<br/>invoice exists, message is redelivered
```

| Failure timing | What can happen | Why durable + persistent does not solve it |
| --- | --- | --- |
| DB committed, producer crashes **before publish** | Order exists without `OrderCreated` | Broker never saw the event |
| Producer publishes but loses connection **before receiving confirm** | Unknown whether the broker received the message | An ambiguous send may require retry and cause duplicates |
| Exchange exists but routing key/binding is wrong | Message does not reach the business queue and may be dropped | Durability does not create bindings |
| Message in queue, responder/consumer stopped | Business flow stalls indefinitely | A durable queue does not run processing code by itself |
| Message hits TTL/overflow/purge or is rejected without DLX | Message leaves the queue before business logic finishes | Expiry/policy settings and consumer control message lifecycle |
| Consumer acks **before DB commit**, then DB fails | Broker already removed the message; business logic is incomplete | Persistence cannot recover an already-acked message |
| DB commits, consumer crashes **before broker receives ack** | Message is redelivered; processing may repeat | Broker does not know about the DB commit |
| Consumer calls external payment service, then crashes | May double-charge on retry | Local DB transactions do not span external APIs automatically |
| Message fails repeatedly and enters DLQ | Message is isolated, but business process is still incomplete | DLQ is an error-handling destination, not a success signal |

Key takeaway: **a system's reliability cannot be stronger than its weakest link**. A highly durable queue cannot save a committed data transaction that never emitted an event, nor can it save an incorrect consumer ack.

## 4. Common Misconception: Producer Returning Means the Broker Received It

`RabbitTemplate.convertAndSend(...)` normally performs a publish, yet the method returning **does not by itself prove** that the broker stored the message or routed it to the right queue. In particular, the network can drop at a sensitive moment.

### 4.1. Publisher confirms and returns answer two different questions

| Signal | Meaning | Example |
| --- | --- | --- |
| Confirm `ack=true` | Broker confirms it accepted the publish according to queue/target type | Persistent message confirmed at the broker level |
| Confirm `ack=false` | Broker did not accept the publish | Must classify the error and retry per policy |
| No confirm received | **Unknown status** | Broker might have received it before the connection dropped |
| `basic.return` when `mandatory=true` | Message has no target queue under normal routing | Wrong routing key; exchange exists with no matching binding |
| No return | No `basic.return` error observed | Does not prove a consumer processed it; must consider topology/alternate exchange |

An **unrouted** request can still receive confirm `ack=true`; the broker handled the publish, even though no queue received it. Therefore, **correlated publisher confirms** and **publisher returns** must be combined when you need to know the send status.

A Spring Boot application can configure:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: correlated
    publisher-returns: true
```

For a `RabbitTemplate` dedicated to one-way event publishing, also enable `mandatory`:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class EventPublisherConfig {
    @Bean("eventTemplate")
    RabbitTemplate eventTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMandatory(true);
        return template;
    }
}
```

`publisher-confirm-type=correlated` enables using `CorrelationData` to match confirms to the exact publish attempt. `publisher-returns=true` and `mandatory=true` allow receiving returned messages when no target queue is found. **Neither confirmation tells you whether the invoice has been created.**

### 4.2. Confirms do not replace consistency between the DB and the broker

Suppose the code does:

```java
// Illustrating an unsafe implementation:
orderRepository.save(order);           // Database transaction
rabbitTemplate.convertAndSend(         // Publish to broker
        "orders.events", "order.created", payload);
```

If the database commits and the process dies before the publish call, there is no message for RabbitMQ to store. Conversely, if publishing happens before the database commits, a consumer may observe an event for an order that ultimately rolls back.

Even if publishing is called inside a `@Transactional` method, **a database transaction and an AMQP transaction are not automatically a distributed atomic transaction**. Using `channelTransacted=true` alone does not completely eliminate the synchronization gap between the two systems.

## 5. Protecting the DB → RabbitMQ Leg: Transactional Outbox

**Transactional outbox** changes how the intent to send an event is recorded: the same database transaction saves both the business change and an unpublished **outbox** record.

```mermaid
flowchart LR
    A["HTTP: create order"] --> B["DB transaction"]
    B --> C["orders"]
    B --> D["outbox_events<br/>PENDING"]
    D --> R["Outbox relay"]
    R -->|"RabbitTemplate"| X["orders.events"]
    X --> Q["invoices.order-created"]
    R -.->|"Confirm ACK and no return"| S["Mark PUBLISHED"]
    R -.->|"Error / unknown status"| D
```

If the application crashes after DB commit but before publishing, the `PENDING` record remains for the relay to send later. If the broker receives the event but the relay crashes before marking `PUBLISHED`, the relay may republish; thus the outbox achieves **controlled at-least-once delivery**, requiring an idempotent consumer to handle duplicates.

### 5.1. Illustrative data schema (PostgreSQL)

```sql
CREATE TABLE orders (
    order_id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status VARCHAR(32) NOT NULL
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    payload TEXT NOT NULL,
    state VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);

CREATE INDEX outbox_pending_idx
    ON outbox_events (created_at)
    WHERE state = 'PENDING';
```

Example Spring service using **the same database transaction manager** for both operations. `OrderRepository` and `OutboxRepository` are application-implemented interfaces/repositories:

```java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public OrderService(OrderRepository orders, OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public UUID createOrder(UUID customerId) {
        UUID orderId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();
        orders.insert(orderId, customerId, "CREATED");
        outbox.insertPending(
            eventId, orderId, "OrderCreated",
            "{\"orderId\":\"" + orderId + "\"}"
        );
        return orderId;
    }
}
```

If either database write fails, **the entire transaction rolls back**. The snippet above does not send the message immediately; the relay is responsible for publishing it afterward.

### 5.2. Relay publishing and marking complete only after a valid confirm

The snippet below is an example of a **polling relay** mechanism run by a managed background worker. It is not an HTTP handler, and each run processes a properly selected/locked record from the outbox:

```java
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
public class OutboxRelay {
    private final RabbitTemplate eventTemplate;
    private final OutboxRepository outbox;

    public OutboxRelay(
            @Qualifier("eventTemplate") RabbitTemplate eventTemplate,
            OutboxRepository outbox) {
        this.eventTemplate = eventTemplate;
        this.outbox = outbox;
    }

    // Called from a background worker. OutboxEvent and OutboxRepository are
    // application-provided types; not executed inside the order creation transaction.
    public boolean publishOne(OutboxEvent event) {
        CorrelationData correlation =
                new CorrelationData(event.eventId().toString());
        try {
            eventTemplate.convertAndSend(
                "orders.events", "order.created", event.payload(),
                message -> {
                    message.getMessageProperties().setMessageId(
                            event.eventId().toString());
                    message.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                correlation);

            // Bounded wait time for the relay worker.
            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(5, TimeUnit.SECONDS);

            if (confirm.isAck() && correlation.getReturn() == null) {
                outbox.markPublishedIfPending(event.eventId());
                return true;
            }
            return false; // NACK or unroutable: must still retry later
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            return false;
        } catch (Exception ex) {
            // Publish error/timeout: send status may be unknown.
            // Keep outbox PENDING, log, and retry with backoff.
            return false;
        }
    }
}
```

Assume `spring.rabbitmq.publisher-confirm-type=correlated`, `publisher-returns=true`, and `eventTemplate.setMandatory(true)` are enabled. When the broker returns an unroutable message, the returned message is attached to `CorrelationData`; the relay consumer **must not** check only `confirm.isAck()` and conclude it was routed.

**Things that must be added in a real relay implementation:** a claim/lease mechanism for multiple workers (e.g., row locking with `FOR UPDATE SKIP LOCKED`, lease timeouts, and recovery), batch size limits per pass, backoff, failure metrics, history cleanup, and handling stuck records. Avoid keeping a DB transaction open while waiting for a network confirm if possible. The scenario where the broker received the message but the relay timed out **must allow retrying with the same `eventId`**.

If you need to preserve event ordering for the same `aggregateId`, add ordered dispatch rules (aggregate sequence or per-key ordering). An outbox by itself does not guarantee ordering when multiple relays process concurrently.

## 6. Protecting the RabbitMQ → Business Leg: Ack After Commit

When `@RabbitListener` receives a message, two things must coordinate:

1. **Business transaction outcome:** did the event successfully create the invoice in the database?
2. **Consumer acknowledgement:** is the broker allowed to remove the delivery from the queue?

### 6.1. Early acks can lose work

```java
// WRONG approach:
channel.basicAck(tag, false);
invoiceService.createInvoice(orderId); // If this fails, the broker will not redeliver!
```

If the ack succeeds and the invoice creation transaction rolls back, the broker no longer has the delivery to resend. **No durable/persistent setting can automatically recover an already-acked message**.

### 6.2. Acking after commit can cause redelivery, so processing must be idempotent

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant L as Invoice listener
    participant D as Invoice DB
    B->>L: Deliver OrderCreated(eventId=E42)
    L->>D: Transaction: write invoice + processed_events
    D-->>L: COMMIT
    Note over L,B: Process dies before basicAck reaches broker
    B->>L: Redeliver OrderCreated(eventId=E42)
    L->>D: Check processed_events(E42)
    D-->>L: Already processed, skip repeating side effect
    L-->>B: basicAck
```

This is the reality of **at-least-once delivery**: stay safe against data loss by allowing replays, then control duplicates at the business layer. Do not use `redelivered` or `deliveryTag` as an idempotency key; they do not replace a stable event identifier.

### 6.3. Inbox/processed-events pattern and manual acknowledgement

With PostgreSQL, create a table marking processed events **in the same transaction as creating the invoice**:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE invoices (
    invoice_id UUID PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE,
    status VARCHAR(32) NOT NULL
);
```

Core idea:

```sql
-- In the SAME PostgreSQL transaction as creating the invoice:
INSERT INTO processed_events (consumer_name, event_id)
VALUES ('invoice-consumer', :eventId)
ON CONFLICT (consumer_name, event_id) DO NOTHING
RETURNING event_id;

-- Only when the INSERT returns a new row, execute:
INSERT INTO invoices (invoice_id, order_id, status)
VALUES (:invoiceId, :orderId, 'CREATED')
ON CONFLICT (order_id) DO NOTHING;
```

If the `processed_events` insert returns no row, this event has already been recorded and side effects should be skipped. If the invoice update transaction fails, the `processed_events` marker must **roll back with the same transaction**; never mark an event as processed in a separate transaction before creating the invoice.

Illustrative consumer code:

```java
import java.io.IOException;
import java.util.UUID;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {
    private final InvoiceProcessor invoiceProcessor;

    public OrderCreatedListener(InvoiceProcessor invoiceProcessor) {
        this.invoiceProcessor = invoiceProcessor;
    }

    @RabbitListener(queues = "invoices.order-created",
                    ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String eventIdText = message.getMessageProperties().getMessageId();

        try {
            if (eventIdText == null) {
                channel.basicReject(tag, false);
                return;
            }

            UUID eventId = UUID.fromString(eventIdText);
            // processOnce is on ANOTHER BEAN and has @Transactional:
            // returns normally only after the transaction has committed.
            invoiceProcessor.processOnce(eventId, message.getBody());
            channel.basicAck(tag, false);

        } catch (IllegalArgumentException ex) {
            // Permanently invalid payload/ID -> dead-letter.
            channel.basicReject(tag, false);

        } catch (TransientDataAccessException ex) {
            // Simple example for a transient error; production needs backoff.
            channel.basicNack(tag, false, true);
        }
    }
}
```

`InvoiceProcessor` is an application-implemented service. Its `processOnce` method is annotated with `@Transactional`, checks/inserts the unique `(consumer_name,event_id)` pair and creates the invoice in **the same database transaction**, returning only after commit. This listener snippet is not a complete copy-paste production component: it requires JSON deserialization setup, domain-specific error handling, retry management, DLQ configuration, and handling for uncaught exceptions. When `basicAck` fails to reach the broker, redelivery must still be safe.

**Note on error scoping:** `IllegalArgumentException` in the example is treated as a permanent payload error. In real systems, classify errors clearly so you do not accidentally dead-letter a code bug that needs fixing or requeue a bad message forever. With manual ack, never let a listener swallow an exception and forget to ack/nack a pending delivery.

## 7. Retry and DLQ Are Error-Handling Workflows, Not Proof of Completion

A persistent message in a durable queue can still fail to achieve a business outcome if the consumer keeps failing. Therefore, you need policies for poison messages and dependency failures:

| Error type | Example | Appropriate policy |
| --- | --- | --- |
| Transient error | Database overloaded, HTTP 503 | Retry with backoff, jitter, retry limit, and monitoring |
| Permanent data error | Missing order key, invalid schema | Reject with `requeue=false`, route to DLQ for analysis and data fix |
| Code/deployment bug | Consumer does not understand new schema | Isolate, rollback/fix code, replay after fix |
| Ordering error | Update event arrives before create event | Retry by key, version, or wait for dependency; avoid corrupting state |
| Prolonged resource failure | Low disk, lost quorum | Backpressure, restore infrastructure, monitor backlog |

With `basicNack(tag, false, true)`, the message is requested to be requeued; it may be redelivered **immediately**, causing a hot loop. To add delays or retry limits, you need extra mechanisms: retry queues + TTL/DLX, retry features suited to your RabbitMQ version, or application-level retries with an explicit budget. A final DLQ should have an owner or automation responsible for analyzing, fixing, and replaying messages.

Not every dead-lettering step has the same guarantees. With classic queues and default quorum queues, internal publishing to a DLX can be `at-most-once`. A source quorum queue can be configured for **at-least-once dead-lettering** when matching policy conditions are met, though you must still tolerate duplicates and track messages awaiting confirmation.

**DLQ does not mean "completed."** Messages in a DLQ must be treated as **unresolved business obligations**. Replaying from a DLQ must also reuse the same `eventId` so the idempotency filter can decide safely.

## 8. Sample Spring AMQP Topology Configuration

This example uses the `orders.events` exchange, `order.created` routing key, target queue `invoices.order-created`, and DLX `invoices.dlx`. Here, a **quorum queue** is chosen to illustrate broker-side replication; if you use a classic queue, adjust your node-fault tolerance assumptions.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class InvoiceTopology {
    @Bean
    DirectExchange ordersEvents() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    DirectExchange invoicesDlx() {
        return new DirectExchange("invoices.dlx", true, false);
    }

    @Bean
    Queue invoicesOrderCreated() {
        return QueueBuilder.durable("invoices.order-created")
                .quorum().build();
    }

    @Bean
    Queue invoicesDead() {
        return QueueBuilder.durable("invoices.dead")
                .quorum().build();
    }

    @Bean
    Binding orderEventBinding(Queue invoicesOrderCreated,
                              DirectExchange ordersEvents) {
        return BindingBuilder.bind(invoicesOrderCreated)
                .to(ordersEvents)
                .with("order.created");
    }

    @Bean
    Binding invoiceDeadBinding(Queue invoicesDead,
                               DirectExchange invoicesDlx) {
        return BindingBuilder.bind(invoicesDead)
                .to(invoicesDlx)
                .with("invoice.failed");
    }
}
```

The source queue's DLX configuration should be managed via a **broker policy** so operations can adjust it without deleting/redeclaring the queue. Test environment example (with appropriate permissions and vhost):

```bash
rabbitmqctl set_policy invoices-dlx '^invoices\.order-created$' \
  '{"dead-letter-exchange":"invoices.dlx",
    "dead-letter-routing-key":"invoice.failed"}' \
  --apply-to queues
```

This example sets up the dead-letter path but **does not yet enable at-least-once dead-lettering**. If your requirements forbid losing messages when the DLQ destination is temporarily unavailable, add the appropriate reliable policy for the source quorum queue along with related conditions such as `overflow=reject-publish`. Also account for publisher confirms, retries, idempotent consumers, and business outcomes: changing the queue type does not solve the entire journey by itself.

## 9. An Assurance Matrix Required Before Production

| Leg | What to guarantee | Typical mechanism | When an error occurs, what does the system know? |
| --- | --- | --- | --- |
| HTTP/API → Order DB | Order is committed once per request key | Unique request ID, DB transaction | Committed or not; if API response is lost, look up by idempotency key |
| Order DB → Event intent | Every valid order has a pending event | Transactional outbox | Relay can resend unfinished events |
| Relay → RabbitMQ | Publish is accepted by broker and routed | Publisher confirms, returns, `mandatory` | ACK/NACK/unroutable/unknown are distinguished |
| Queue → Consumer | Delivery can recover if consumer disconnects | Durable/persistent, quorum where appropriate, manual ack | Unacked deliveries can be redelivered |
| Consumer → Invoice DB | Invoice is not duplicated on redelivery | Transaction + unique key + inbox/processed-events | Whether the event was already executed or needs processing |
| Consumer → Broker | Acknowledge only after DB commit | `basicAck` after transaction succeeds | Lost ack remains safe thanks to idempotency |
| Retry/DLQ → Final outcome | Errors have owners and recovery paths | Backoff, DLQ, alerts, replay procedure | Backlog/pending exists rather than false success |
| Invoice DB → User | Final business status is known | Status query API, result webhook/event, SLA | User receives `COMPLETED`, `FAILED`, or `PENDING` per actual data |

**At-least-once delivery + idempotent processing** is usually a more practical goal than claiming system-wide `exactly-once`. Unique constraints prevent duplicates in a specific database; for side effects outside the database, you need idempotency from the target system, reconciliation, or a saga.

## 10. External Side Effects Beyond the Database and the "Charged but Lost Reply" Problem

Suppose a listener:

1. Calls the Payment API and receives a payment-succeeded response.
2. Crashes before saving the result to the database or sending `basicAck`.
3. RabbitMQ redelivers the same `OrderCreated` message.
4. The listener calls the Payment API again.

No durable, persistent, quorum, or publisher confirm setting automatically prevents **double charging**. You must pass a stable **idempotency key** to the Payment API (if supported), store the partner transaction ID, query the status when the outcome is unknown, and only then complete the local workflow.

For long-running or multi-step tasks, a **saga/state machine** model explicitly persists `PENDING_PAYMENT`, `PAYMENT_CONFIRMED`, `INVOICE_CREATED`, `FAILED_COMPENSATION_REQUIRED`, etc., so retries continue from a known state. Reconciliation is needed whenever an external system returns uncertain results.

**Requiring "the client sees the result exactly once" is yet another problem.** A user may lose the HTTP connection right after the server commits and resend the order creation request. The API also needs an **idempotency key** and a status lookup endpoint, just as the consumer needs idempotency when RabbitMQ redelivers.

## 11. Verifying Reliability with Intentional Fault Injection

Simply checking that a queue remains intact after a restart is **not enough**. Test failure boundaries in an integration environment with concrete expected outcomes.

| Test scenario | How to simulate | What must be proven |
| --- | --- | --- |
| Order service dies after DB commit before publish | Stop process between outbox transaction commit and relay | Order and pending outbox record still exist; relay publishes on restart |
| Broker receives message but relay misses confirm | Drop connection right during publish in test env | Relay retries with same event ID; Invoice DB still produces no duplicate invoice |
| Wrong binding | Temporarily remove the `order.created` binding | `mandatory` + returns detects unroutable; outbox is not marked published |
| Consumer dies after commit before ack | Stop listener immediately after invoice transaction | Message redelivers; unique event ID prevents repeating business work |
| Ack before commit (test only as counterexample) | Simulate wrong ordering in an isolated test | Message can be lost even with durable queue and persistent message |
| Invalid payload | Send malformed schema event | Message goes to DLQ per policy; system signals intervention needed, not business success |
| RabbitMQ loses one node | Stop one replica in a test quorum cluster | Verify quorum holds and re-verify publish/consume flow |
| External dependency returns uncertain outcome | Timeout Payment API after partner processed it | Idempotency key, status lookup, and reconciliation prevent duplicate side effects |

Metrics to monitor together:

- **At producer:** count of `PENDING` outbox records, age of oldest record, publish confirm ACK/NACK, `NO_ROUTE` returns, retry counts, and rate of `UNKNOWN` send states.
- **At broker:** `messages_ready`, `messages_unacknowledged`, deliver/ack/redeliver rates, quorum status, DLQ backlog, TTL/overflow, and disk resources.
- **At consumer:** transaction success/failure counts, blocked duplicates, retry counts, p95/p99 processing time, unprocessable messages, and ack exceptions.
- **At business level:** rate of created orders without an invoice after SLA, count of overdue `PENDING` orders, unknown payment states, and discrepancies found by reconciliation.

Attach a fixed **event ID** to every business event, a **business request ID** to every API request, and a trace/correlation ID across the system path. Never use `deliveryTag` as an event identity because the tag is channel-scoped and can change after redelivery.

## 12. Operational Invariants to State Explicitly

A reliable design can be evaluated against these **invariants**:

1. **No order created without an intent to emit an event:** every committed order must have a corresponding outbox record in the same database transaction.
2. **Never mark an outbox record complete just for calling `convertAndSend`:** there must be a valid broker confirm and no returned message when routing to a queue is required.
3. **Never ack before business state has committed:** the listener only acks after its transaction completes; rollback must lead to retry or dead-lettering.
4. **Never produce duplicate side effects on broker redelivery:** the consumer checks event ID via a unique constraint/transaction; external APIs must support idempotency or compensation.
5. **Never treat a DLQ as success:** dead-lettered messages remain monitored, triaged, fixed, and replayed in a controlled manner.
6. **Never declare completion from a single broker metric:** final status is measured by actual business data and SLAs.

When optimizing performance, preserve these invariants first before increasing prefetch, concurrency, batch size, or changing ack modes. Those optimizations widen the redelivery window and increase system pressure if idempotency is not yet in place.

## 13. Self-Check Questions

1. Why does `durable=true` only protect a queue's existence without proving that a message entered the queue?
2. If a persistent message is sent to a durable queue and the publisher loses connection before the confirm, can the sender conclude the message was definitely lost? If it retries, what risk arises?
3. An Order service commits an order successfully and crashes before publishing the event. Can publisher confirms or a quorum queue save the unsent event? Which mechanism is appropriate?
4. `@RabbitListener` successfully creates an invoice and loses connection before `basicAck`. How must the next redelivery be handled so two invoices are not created?
5. Why can a `basicAck` succeeding before the database transaction commits cause permanent business loss?
6. If a message enters a DLQ, can you tell the customer the business process is complete? What status should be shown and who owns handling it?
7. If the Payment API has already charged the customer but returned a timeout, how do you retry the message safely?
8. Distinguish `publisher confirm`, `publisher return`, `consumer ack`, `database commit`, and `business success` in one sentence each.

## References

- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): failure models, recovery, and handling duplicate messages.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): differences between publisher confirms and consumer acknowledgements.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue durability, message persistence, and queue management.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, queue guarantees, and limitations.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): routing failed messages and dead-lettering guarantees.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publishing, confirms, returns, and `CorrelationData`.
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener` and consumer acknowledgements.
- [Transactional Outbox — Pattern](https://microservices.io/patterns/data/transactional-outbox.html): coordinating database transactions and event publishing.
- [Idempotent Consumer — Pattern](https://microservices.io/patterns/communication-style/idempotent-consumer.html): safe handling when messages are redelivered.

# Meaning of At-Most-Once, At-Least-Once Delivery, and the Limits of Exactly-Once

In an asynchronous processing system, the question "was the message sent?" differs from "did the consumer receive it?" and "was the business operation executed exactly once?". A transaction may have committed successfully to the database while the consumer crashed before acknowledging the message; or the broker may have confirmed the publish while no consumer has processed it yet. Distinguishing these points is the foundation for designing reliable RabbitMQ flows.

This lesson belongs to the **AMQP Model** chapter of the **SPRING_AMQP** module, focusing on the meaning and limits of the three delivery guarantee levels when integrating RabbitMQ with Spring AMQP via `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings. Mechanisms such as publisher confirms, consumer acknowledgements, retries, dead-lettering, transactions, and observability will be directly connected to these guarantee levels.

After this lesson, you will be able to:

- Distinguish **at-most-once**, **at-least-once**, and **exactly-once** by how many times a message can be delivered or processed.
- Point out when a message can be lost, when it can be redelivered, and why ACK does not mean the business transaction is guaranteed system-wide.
- Explain how to choose `acknowledge-mode`, publisher confirms, and retries in Spring AMQP.
- Implement **idempotent** processing using event identifiers and database transactions to prevent side effects from duplicate messages.
- Recognize the limits of the "exactly-once" promise and how to apply outbox, inbox, DLQ, and metrics in real systems.

## 1. Clarify "Once" at Which Boundary

Suppose an application receives a `payment.captured` event to add 100 reward points to a customer. The system consists of a producer, RabbitMQ, and a consumer:

```mermaid
flowchart LR
    P["Payment Service<br/>Producer"] -->|Publish event| X{"RabbitMQ<br/>Exchange"}
    X -->|Binding| Q[("loyalty.events.q")]
    Q -->|Deliver| C["@RabbitListener<br/>Consumer"]
    C -->|Write reward points| D[("Loyalty Database")]
    C -.->|ACK after processing| Q
```

This journey contains multiple events that are **not a single atomic step**:

1. **Producer creates the event:** a business action generates an `eventId`.
2. **Producer publishes:** the application sends the message to an exchange.
3. **Broker receives and routes:** RabbitMQ handles the publish and resolves destination queues by exchange, routing key, and bindings.
4. **Broker delivers:** a consumer receives a delivery from the queue.
5. **Consumer executes business logic:** e.g., adds points and commits to the database.
6. **Consumer ACKs:** the broker is notified it can clear the acknowledged delivery from pending state.

A message may be **published once** yet **delivered multiple times**. Conversely, a producer may publish duplicates of the **same business event** due to retrying after a timeout. Multiple deliveries also do not necessarily produce multiple business changes if the consumer deduplicates properly.

Therefore, when saying a system achieves "at-least-once," you must specify the scope: from producer to broker, from queue to consumer, or from event to final database state. Those labels do not automatically describe every leg of the entire workflow.

### 1.1. Distinguishing Four Key Concepts

| Concept | Meaning | Common Signal |
|---|---|---|
| **Publish** | Producer sends a message to an exchange | `RabbitTemplate.convertAndSend(...)` is called |
| **Broker confirm** | Broker confirms the publish outcome via publisher confirms | Producer receives confirm ACK/NACK |
| **Consumer ACK** | Consumer notifies the broker that a delivery is complete | `basicAck` or ACK sent by the listener container |
| **Business effect** | Actual business state changes | Database write transaction commits, email is sent, funds are transferred |

**Do not extrapolate:** publisher confirm does not prove the consumer processed the message; consumer ACK does not prove the database or an external API committed the effect exactly once, unless the application explicitly designs and coordinates across those boundaries.

## 2. How Do the Three Delivery Guarantees Differ?

Across a clearly defined delivery boundary, they can be expressed as:

| Guarantee Level | Observable Delivery Count for One Message | Typical Trade-Off |
|---|---|---|
| **At-most-once** | 0 or 1 | May lose messages; avoids broker redelivering a delivery already considered finished |
| **At-least-once** | 1 or more when guarantee conditions hold | Reduces risk of missed messages, but requires handling duplicates |
| **Exactly-once** | Exactly 1 within a *committed scope* | Requires specialized mechanisms; hard to achieve across all distributed side effects |

These numbers are **semantic models**, not a promise that the system will complete work under every possible outage. At-least-once still depends on the message entering an appropriate queue, not being deleted or expired, broker and consumer recovering, and retry/redelivery policies continuing to allow processing. Exactly-once in one component does not imply exactly-once across multiple databases, brokers, and external services.

### 2.1. At-Most-Once: No Redelivery, Accepts Loss

With at-most-once, once the broker treats a delivery as complete, it will not try to resend that delivery if the consumer fails. For example, if a consumer uses broker **automatic acknowledgement** (auto-ack), the broker considers the message acknowledged as soon as it dispatches it to the consumer; if the process crashes right after receiving it and before adding points, the message can be lost.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Consumer
    participant DB as Database
    Q->>C: Delivery (auto-ack)
    Note over Q,C: Broker does not wait for ACK after processing
    C-xC: Process crash
    Note over DB: Points not added
    Note over Q: Does not redeliver this delivery
```

**When to consider?** Advisory data, telemetry where sampling loss is acceptable, non-critical notifications, and throughput-prioritized streams that do not need broker-level retries. If losing a single message results in lost money or inventory drift, this is generally not the right choice.

**Limitation:** at-most-once on the broker → consumer leg does not protect against a *producer publishing the same event twice*, multiple sources emitting the same event, or the application itself executing an operation multiple times.

### 2.2. At-Least-Once: Redeliver When Unacknowledged

The consumer receives messages in **manual acknowledgement** mode or Spring AMQP's corresponding **container-managed acknowledgement** mode. The broker keeps the message in an unacknowledged state until it receives an ACK. If the channel or connection closes before ACKing, unacked messages can be redelivered to another consumer or when the consumer reconnects.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C1 as Consumer A
    participant DB as Database
    participant C2 as Consumer B
    Q->>C1: Deliver eventId=evt-42
    C1->>DB: Add 100 points and commit
    C1-xQ: Connection lost before ACK
    Note over Q: Delivery not yet ACKed
    Q->>C2: Redeliver eventId=evt-42
    C2->>DB: Reprocesses if not deduplicated
    C2-->>Q: ACK
```

The message is not dropped just because one consumer crashes, yet **it can be processed twice**. In the example, the customer risks receiving 200 points instead of 100.

At-least-once is commonly used for payments, orders, inventory updates, and critical integration tasks **when paired with idempotency**. "At-least-once" does not mean business operations are automatically correct: redelivery only creates an opportunity to retry, while final correctness depends on handler code, data, and error policies.

### 2.3. Exactly-Once: Specify Exactly What Is Guaranteed

With exactly-once, each event takes effect **exactly once at a verifiable boundary**. There are at least three easily confused interpretations:

- **Exactly-once delivery:** the broker delivers only once. RabbitMQ with manual ACK/redelivery does not provide this guarantee under failure.
- **Exactly-once processing attempt:** the consumer executes the handler function only once. When a crash occurs after the handler finishes but before ACK, the broker cannot know the handler completed; the function may run again.
- **Exactly-once business effect:** the database or target resource reflects the effect of an event only once, even if the handler runs multiple times. This is usually the **practical design goal** achieved via idempotency and transactions.

Thus, saying "RabbitMQ/Spring AMQP guarantees exactly-once" is unsubstantiated unless you specify the scope and sustaining mechanism. The platform can help achieve an **effectively-once business effect** within a controlled boundary; it does not automatically ensure every external API, email, or transaction also executes strictly once.

## 3. Why Does ACK Create a Gap Between Delivery and Business Logic?

Consider a consumer process that needs to (a) commit a database transaction and (b) ACK the broker. These two actions belong to two independent systems and do not automatically form a single atomic operation.

### 3.1. ACK Before Commit: Risk of Lost Effect

```text
Receive message → ACK broker → write database → commit
                               ↳ crash right here
```

The broker has already removed the message from its pending list; the database has not been updated. After the consumer restarts, this message **will no longer be redelivered from that queue** to complete the task.

### 3.2. Commit Before ACK: Risk of Duplicate Processing

```text
Receive message → write database → commit → ACK broker
                                             ↳ crash right before ACK
```

The database has already added the points; the broker may still treat the delivery as unacknowledged and redeliver it. This is why **ACK after commit** is better for preventing lost effects, yet **not sufficient** on its own to achieve an exactly-once business effect.

### 3.3. Two Steps Cannot Happen Simultaneously via a Normal Call

Even when processing is fast and usually error-free, the process, network, or broker can fail at any point. Merely swapping the order of ACK and commit shifts the risk from "may be lost" to "may be duplicated." To tolerate redelivery, you must enable **subsequent attempts to recognize that the event has already been applied**.

An important principle:

> Accept that deliveries may repeat; protect the correctness of the business effect where state is stored.

## 4. Consumer Acknowledgements in RabbitMQ and Spring AMQP

RabbitMQ uses ACK/NACK at the consumer-to-broker protocol layer:

| Operation | Meaning for Current Delivery | Notes |
|---|---|---|
| `basicAck(deliveryTag, false)` | Confirms processing of delivery | After ACK, the broker will not redeliver that delivery |
| `basicNack(deliveryTag, false, true)` | Rejects, requests requeue | May be redelivered; risk of tight hot loop |
| `basicNack(deliveryTag, false, false)` | Rejects, does not requeue | Can dead-letter if a suitable DLX exists; otherwise may be dropped |
| `basicReject(deliveryTag, false)` | Rejects one delivery, does not requeue | Similar to NACK with `requeue=false` for a single delivery |
| Broker auto-ack | Broker does not wait for consumer ACK after processing | Lower overhead; risk of message loss if consumer stops |

`deliveryTag` is meaningful only on the **channel** that delivered the message. ACKing/NACKing on the wrong channel or with an invalid tag can close the channel. When ACKing individual deliveries, pass `multiple=false`; only use batch ACKing when you thoroughly understand all unacknowledged deliveries on the same channel.

### 4.1. Three Acknowledge Modes in Spring AMQP

Spring AMQP listener containers support options named:

| Spring `AcknowledgeMode` | How It Works | Relation to Delivery Semantics |
|---|---|---|
| `NONE` | Uses broker auto-ack; container does not ACK each message after the handler completes | Corresponds to an at-most-once approach on the delivery leg |
| `AUTO` | Container ACKs after the listener completes normally; decides reject/NACK on error per configuration and error handler | Fits an at-least-once processing foundation when retry/redelivery is designed |
| `MANUAL` | Application code itself is responsible for ACKing/NACKing on the channel | Gives explicit control over acknowledgement timing, though easy to misuse |

**Naming warning:** **Spring listener container** `AUTO` is not **broker auto-ack**. In typical Spring setups, `AUTO` still sends an ACK after successful processing. It is `NONE` that uses broker auto-ack.

A Spring Boot configuration for the `simple` container type:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        default-requeue-rejected: false
```

This configuration selects container-managed ACK, caps unacked deliveries per consumer via prefetch, and defaults to not requeuing rejected messages in applicable cases. **If no DLX is configured, rejecting without requeue can drop messages from the processing flow.** How Spring handles errors also depends on the exception, retry interceptor, and error handler; do not judge from a single YAML property alone.

### 4.2. Listener Example with AUTO Mode

```java
@Component
public class LoyaltyEventListener {
    private final LoyaltyService loyaltyService;

    public LoyaltyEventListener(LoyaltyService loyaltyService) {
        this.loyaltyService = loyaltyService;
    }

    @RabbitListener(queues = "loyalty.events.q")
    public void onPaymentCaptured(String eventJson) {
        loyaltyService.applyEvent(eventJson);
        // When the method returns normally, the AUTO container can ACK.
        // If an exception is thrown, retry/reject behavior depends on container config.
    }
}
```

If `loyaltyService.applyEvent(...)` runs a database transaction and returns only **after a successful commit**, the container ACKing after the call is the right order. Still, a crash can happen after commit and before ACK, so the listener must remain safe when receiving the same event again.

### 4.3. Illustrative MANUAL ACK Example

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.AmqpHeaders;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class ManualAckListener {
    private final OrderProcessingService processingService;

    public ManualAckListener(OrderProcessingService processingService) {
        this.processingService = processingService;
    }

    @RabbitListener(queues = "orders.processing.q", ackMode = "MANUAL")
    public void receive(String orderId, Channel channel,
                        @Header(AmqpHeaders.DELIVERY_TAG) long tag)
            throws IOException {
        try {
            processingService.processAndCommit(orderId);
            channel.basicAck(tag, false);
        } catch (RecoverableOrderException ex) {
            channel.basicNack(tag, false, true);
        } catch (InvalidOrderMessageException ex) {
            channel.basicNack(tag, false, false);
        }
    }
}
```

This is **mechanism-illustrative** code, assuming `processAndCommit` returns only after the transaction commits and both business exceptions are defined by the application. For system errors outside those two branches, the channel/connection and container must be handled deliberately to avoid hanging deliveries or wrong ACKs. Requeuing immediately on transient errors can cause tight loops; production should use bounded retries, backoff, and appropriate dead-lettering. When manual ACK timing is unnecessary, `AUTO` is usually simpler and less error-prone.

### 4.4. `redelivered` Is Not a Deduplication Key

The `redelivered=true` flag on a delivery indicates the broker has previously delivered that message; **it does not prove the previous attempt succeeded in business logic**. Conversely, an event published twice by the producer can enter the queue as two distinct messages, both appearing as fresh deliveries. Therefore, never use the `redelivered` flag as an idempotency key; use a **stable event identifier** managed by the producer.

## 5. Do Not Confuse Publisher Confirm with Consumer ACK

RabbitMQ has two independent confirmation systems:

```mermaid
sequenceDiagram
    participant P as Producer
    participant X as RabbitMQ
    participant C as Consumer
    participant DB as Database
    P->>X: Publish to exchange
    X-->>P: Publisher confirm ACK
    Note over P,X: Broker confirms the publish leg
    X->>C: Deliver from queue
    C->>DB: Commit business logic
    C-->>X: Consumer ACK
    Note over C,X: Confirms the consume leg
```

- **Publisher confirm** tells the producer whether the broker confirmed the publish under the broker's guarantees. A confirm ACK does not mean "a consumer read it" or "the message was definitely routed to a matching queue."
- **Publisher return** (when `mandatory` is enabled) notifies when a message could not be routed to any queue. An unroutable message can still receive a **publisher confirm ACK**; both returns and confirms must be monitored.
- **Consumer ACK** tells the broker a delivery finished; it does not send proof back to the producer that all downstream business logic succeeded.

A basic Spring Boot configuration enabling confirm and return callbacks:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

This only **enables observing publish outcomes**; the producer must still handle callbacks or await results with a timeout, distinguish confirm ACK/NACK and returned messages, decide when to retry, and reuse the same `eventId` when resending. A timeout leaves the producer **uncertain** whether the broker received it, so retrying may create two copies.

### 5.1. What Must Come Together When Claiming End-to-End At-Least-Once

To avoid dropping important events, a coordinated chain of mechanisms is required:

1. **Reliable event source:** the producer does not lose events between the database transaction and publishing; transactional outbox is a common solution.
2. **Confirmed publishing:** track publisher confirms, returns, and timeouts, and apply an explicit retry strategy.
3. **Correct topology:** proper exchanges, bindings, and queues; avoid unroutable messages.
4. **Durable broker storage:** queues and messages use suitable persistence, with queue types and replication matching risk tolerance; monitor disk/memory conditions.
5. **ACK after processing:** consumers ACK once business work commits; on failure, retry/reject per policy.
6. **Deduplication:** producers preserve the event identifier across retries and consumers enforce idempotency per side-effect type.
7. **Handling unrecoverable failures:** use DLQs, alerts, investigation, and controlled reprocessing workflows.

These conditions help design a system that can reprocess safely without corrupting data; **they do not mean recovery time is unbounded or that monitoring is unnecessary**.

## 6. Failure Scenario Matrix: Message Lost or Duplicated?

| Failure Point | What Broker/Producer Typically Sees | Potential Consequence | Mitigation |
|---|---|---|---|
| Producer times out during publish | Uncertain if broker received it | Resending may create duplicate messages | Confirms + stable `eventId`, idempotent consumer |
| Publish succeeds but no binding matches | Message enters no destination queue | Missed event | Mandatory returns, declared topology, alerting |
| Consumer crashes before database commit, before ACK | Delivery unacked | Message may be redelivered | ACK after processing, safe transaction rollback |
| Consumer commits then crashes before ACK | Broker has not received ACK | **Effect already happened yet message is redelivered** | Deduplicate inside the same business transaction |
| Consumer ACKs before database commit then crashes | Broker already treats it as done | **Lost business effect** | Never ACK before commit |
| Consumer repeatedly receives schema-invalid payload | Repeated NACK/retry | Queue clogged, infinite loop | Bounded retry, reject and DLQ |
| TTL, delivery limit, or queue policy drops message | No longer handled in primary queue | "At-least-once" no longer guarantees primary consumer succeeds | DLQ, alerts, reprocessing policy |
| External service executed effect, response lost | Consumer thinks it failed | Retrying request causes duplicate effect | External service idempotency key or reconciliation |

The matrix shows **failures do not happen only before processing**. The hardest case is typically "processing succeeded, but the ACK or response was lost," because the caller cannot tell whether the operation actually succeeded.

## 7. Achieving an Effectively-Once Business Effect via Idempotency

**Idempotency** means applying the same operation with the same identifier multiple times yields a business outcome equivalent to applying it once.

For the `payment.captured` event:

- **Non-idempotent:** every time `evt-42` arrives, add 100 points.
- **Idempotent:** the first time, add 100 points and record `evt-42` as processed; subsequent arrivals of `evt-42` simply confirm it has already been applied.

### 7.1. Using an Inbox or `processed_messages` Table

Suppose the consumer stores data in PostgreSQL. Create a marker table keyed by **consumer + eventId**, since the same event can be handled independently by multiple consumers for different business purposes:

```sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE loyalty_accounts (
    customer_id BIGINT PRIMARY KEY,
    points BIGINT NOT NULL DEFAULT 0
);
```

An example event generated **once** by the producer, preserving `eventId` across all republish attempts:

```json
{
  "eventId": "evt-42",
  "eventType": "payment.captured",
  "customerId": 1001,
  "points": 100
}
```

For simplicity and clarity of mechanism, the next Spring AMQP example receives a **JSON string** payload; the publisher uses `RabbitTemplate.convertAndSend(exchange, routingKey, jsonString)`. When using a POJO converter, both sides must configure compatible message converters and JSON schemas.

### 7.2. Spring: Recording the Marker and Updating Business State in the Same Transaction

The following code illustrates Spring Boot, Spring AMQP, Jackson (included in typical Spring Boot web apps), JDBC, and PostgreSQL. It assumes `JdbcTemplate` and `ObjectMapper` are configured and the `loyalty.events.q` queue exists with an appropriate binding.

```java
public record LoyaltyPointsEvent(
        String eventId,
        String eventType,
        long customerId,
        long points
) {}
```

The listener deserializes the message and calls a **separate service** so `@Transactional` executes through the Spring proxy:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class LoyaltyPointsListener {
    private final ObjectMapper objectMapper;
    private final LoyaltyPointsService service;

    public LoyaltyPointsListener(ObjectMapper objectMapper,
                                 LoyaltyPointsService service) {
        this.objectMapper = objectMapper;
        this.service = service;
    }

    @RabbitListener(queues = "loyalty.events.q")
    public void receive(String json) throws Exception {
        LoyaltyPointsEvent event =
                objectMapper.readValue(json, LoyaltyPointsEvent.class);
        service.applyOnce(event);
    }
}
```

The service uses `INSERT ... ON CONFLICT DO NOTHING` (PostgreSQL syntax). Only when inserting the marker row succeeds does it update the points; both changes happen inside **one database transaction**:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class LoyaltyPointsService {
    private final JdbcTemplate jdbc;

    public LoyaltyPointsService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(LoyaltyPointsEvent event) {
        if (event.eventId() == null || event.eventId().isBlank()
                || event.points() <= 0
                || !"payment.captured".equals(event.eventType())) {
            throw new IllegalArgumentException("Invalid event");
        }

        int inserted = jdbc.update("""
            INSERT INTO processed_messages(consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT DO NOTHING
            """, "loyalty", event.eventId());

        if (inserted == 0) {
            return; // This event was already applied by the loyalty consumer.
        }

        int updated = jdbc.update("""
            UPDATE loyalty_accounts
            SET points = points + ?
            WHERE customer_id = ?
            """, event.points(), event.customerId());

        if (updated != 1) {
            throw new IllegalStateException("Loyalty account not found");
        }
    }
}
```

**Why does this withstand redelivery?**

1. First attempt: the transaction inserts key `(loyalty, evt-42)`, adds 100 points, and commits.
2. If the consumer crashes **after commit but before ACK**, RabbitMQ redelivers `evt-42`.
3. Next attempt: the PRIMARY KEY constraint causes `INSERT ... ON CONFLICT DO NOTHING` to insert zero rows. The consumer skips adding points, returns normally, and the container can ACK.
4. If the first attempt fails **before commit**, the transaction rolls back **both the `processed_messages` row and the points update**. A redelivery can still execute the business logic from scratch.

The database uniqueness constraint also guards against **multiple consumers processing the same event concurrently**. Locking and transaction atomicity are stronger than an unsynchronized two-step "SELECT to check existence, then INSERT."

**Mandatory condition:** in this example, writing the marker and adding points must use the **same database and the same actual transaction**. Do not call an external money-transfer API, send an email, or publish an external message in the middle and assume those effects will roll back with the database. Real systems also need validation, business constraints, event ordering policies, and late-arriving data handling.

### 7.3. Limits of Key-Based Deduplication

Common mistakes:

- Generating a new `eventId` on each publish retry, making the consumer treat each copy as a different event.
- Using RabbitMQ's `deliveryTag` as a deduplication key. A tag is tied only to a delivery on a channel, not an event identity.
- Recording "processed" outside the business transaction: crashing between the two writes leaves the marker and the effect out of sync.
- Deduplicating globally by `eventId` alone when multiple consumers must handle the **same** event: each consumer needs its own namespace or table.
- Purging dedupe records too early: a late duplicate arriving after the retention window may be reprocessed.
- Treating `eventId` as sufficient to solve *out-of-order events*: idempotency prevents duplicates, whereas ordering and state transitions require separate checks.

## 8. Transactional Outbox: Avoiding Dropped Events at the Producer

Consumer-side deduplication solves half the problem: if the producer updates its database but fails before publishing the event, the consumer **has nothing to receive**.

For example, `Order Service` must save an order and emit `order.created`:

```text
BEGIN database transaction
  INSERT INTO orders ...
COMMIT

publish(order.created)  ← application crashes before this line
```

A well-known solution is the **transactional outbox**:

```mermaid
flowchart LR
    A["Order Service"] -->|Single DB transaction| DB[("orders + outbox")]
    DB --> W["Outbox publisher"]
    W -->|Publish + confirm| X{"RabbitMQ exchange"}
    X --> Q[("Consumer queue")]
    Q --> C["Idempotent consumer"]
    C --> R[("business DB + processed_messages")]
```

The producer writes the order and the outbox record in the **same DB transaction**. Another worker publishes unsent outbox records and marks them complete only according to the chosen confirmation rules. If the worker crashes after publishing but before marking complete, the same outbox event may be republished. That is acceptable **when the consumer is idempotent**.

The **producer outbox + consumer inbox/dedupe** pair closes two common gaps:

- Not losing an event that was recorded in the source transaction.
- Not stacking business side effects when an event is published or delivered multiple times.

This pair is **not a single atomic distributed transaction across all systems**. It achieves practical guarantees within designed boundaries, provided the outbox worker, databases, broker, and operational policies behave as expected.

## 9. Why Do RabbitMQ Transactions Not Automatically Create Exactly-Once?

RabbitMQ supports transactional operations at the **AMQP channel** level in suitable configurations; Spring AMQP also provides transaction support for messaging operations. Nevertheless:

- Broker transactions manage operations scoped to the broker/channel; JDBC transactions manage operations in the database.
- An ACK and a database commit do not automatically become a single **shared atomic transaction** just because both are invoked inside a `@Transactional` method.
- Spring can coordinate two resources sequentially, yet if a failure strikes between the two commits, a window of inconsistency still exists.
- Publisher confirms and channel transactions are distinct mechanisms; do not enable them interchangeably assuming combining both yields exactly-once.

The practical solution is usually **at-least-once delivery + idempotent business operations** inside one database transaction, adding an outbox when event emission must be guaranteed. For effects across external systems (sending emails, transferring funds, partner APIs), you must explicitly define the target API's idempotency key, reconciliation state, and recovery strategy.

### 9.1. External API Example: Hard to Achieve End-to-End Exactly-Once

A consumer calls a payment gateway with `idempotencyKey=charge-123`. The gateway processes it successfully, yet the network drops before returning the response. The consumer cannot infer the transaction failed merely from a timeout. Resending the request **with the same idempotency key** can allow the gateway to return the previous result instead of charging again, **if** the gateway supports it and retains idempotency records long enough.

If the external system lacks idempotency or a status lookup API, a blind retry can cause repeated effects. In that case you need reconciliation, `PENDING/UNKNOWN` states, manual intervention, or compensation; you cannot rely solely on RabbitMQ ACK.

## 10. How Do Retry, Requeue, and DLQ Relate to Guarantee Levels?

At-least-once requires opportunities to retry, yet **infinite retries** do not make a reliable design:

- **Consumer-side retry:** retry the same task with a bounded count and backoff. Spring Retry interceptors can support various strategies depending on configuration.
- **Broker requeue:** NACK with `requeue=true` can return a delivery to the queue; requeuing immediately while a permanent error persists causes a hot loop.
- **Dead-letter:** NACK/reject with `requeue=false` or other broker conditions can move the message to a dead-letter exchange if topology and policies allow.
- **DLQ and reprocessing:** a queue holding unprocessable messages enables investigation and controlled replay. Moving a message to a DLQ is **not** completing the business task.

```mermaid
flowchart TD
    Q[("Work queue")] --> L["@RabbitListener"]
    L --> D{"Processing succeeded?"}
    D -->|Yes| A["Commit then ACK"]
    D -->|No| R{"Retryable?"}
    R -->|Yes, budget remaining| W["Retry with backoff"]
    W --> L
    R -->|No or exhausted| N["Reject / NACK no requeue"]
    N --> X{"Dead-letter exchange"}
    X --> DLQ[("Dead-letter queue")]
    DLQ --> O["Monitor, fix error, reprocess"]
```

In RabbitMQ, DLX/DLQ setup, TTL, delivery limits, quorum queues, retry policies, and actual outcomes vary by version and queue type. Explicitly verify whether a message will be **retained, redelivered, dead-lettered, or dropped** on each branch. If you want "at least one successful processing," the DLQ must have an owner, alerts, and a follow-up handling procedure.

### 10.1. Classify Errors Before Retrying

| Error Type | Example | Suggested Strategy |
|---|---|---|
| Transient | Brief database disconnect, API rate limit | Bounded retry with backoff |
| Invalid data | Schema-invalid JSON, missing required field | Reject, DLQ, and investigate |
| Invalid business state | Order does not exist, invalid state transition | Check ordering and preconditions; fix data or DLQ |
| Indeterminate outcome | Timeout after calling payment API | Query status, retry with idempotency key, reconcile |
| Duplicate delivery | `eventId` already in inbox | Return success and ACK without applying effect a second time |

## 11. Observing Delivery Semantics in Production

The number of times a handler is invoked **is not** the number of times business logic was successfully applied. Track both in parallel:

| Metric / Log | Helps Answer |
|---|---|
| Publisher confirm ACK/NACK, returned messages, timeouts | Did events reach the broker and get routed properly? |
| Messages ready / unacknowledged | Is there a backlog, or are consumers holding deliveries too long? |
| Deliver/redeliver/reject/NACK rates | Is the system retrying abnormally? |
| Idempotency duplicate count per consumer | How many events are being redelivered or republished twice? |
| Business commit success/failure | How many times did the actual business effect succeed? |
| DLQ depth and message age | Are unrecoverable errors piling up unnoticed? |
| `eventId`, `traceId`, `businessId` | Can a single event be traced across producer, broker, and consumer? |

Distinguish two counts:

- `delivery_count`: number of message delivery/receive attempts.
- `applied_business_events`: number of unique events that successfully modified state.

For example, the broker may deliver `evt-42` three times; the consumer logs three handler invocations yet updates points only **once** due to idempotency. That can be the expected behavior of an at-least-once design.

## 12. Self-Check Scenarios

**Scenario A — at-most-once:** the broker delivers a message with auto-ack, and the consumer crashes after receiving it but before writing to the DB. Question: will the message be automatically redelivered, and can the business effect be missed?

*Expected answer:* the broker already considered the delivery complete under auto-ack, so it will not automatically redeliver that delivery; the business operation can be missed.

**Scenario B — at-least-once:** the consumer commits an order successfully and then loses its connection before ACKing. Question: can another delivery occur, and where must protection live?

*Expected answer:* redelivery can occur; business update logic needs idempotency, ideally recording the event marker in the same transaction as the business state.

**Scenario C — confirm:** the producer receives a publisher confirm ACK, yet no queue is bound to the exchange for the routing key just sent. Question: is a consumer guaranteed to receive the message?

*Expected answer:* no. Confirm ACK and unroutable status are two separate questions; monitor returns with `mandatory` enabled and verify topology.

**Scenario D — timeout:** the producer does not receive a confirm response in time and decides to republish. Question: can you get at-least-once while still producing two copies?

*Expected answer:* yes. The first publish outcome is uncertain; if both attempts are accepted by the broker, the consumer must recognize the same `eventId`.

**Scenario E — exactly-once effect:** two consumers concurrently receive the same `evt-42` and both try to add points. Question: is a `SELECT` checking `eventId` before `UPDATE` safe enough?

*Expected answer:* no, not without proper locking and transactions. Use a uniqueness constraint on the processing key and update business state in the same transaction.

**Scenario F — external API:** a money-transfer API executed the command, yet the response timed out. Question: do RabbitMQ ACK, NACK, or Spring `@Transactional` prove the money was not transferred?

*Expected answer:* no. You must check status with the API and use an idempotency key or reconciliation according to the external service's capabilities.

## 13. Design Checklist by Required Guarantee Level

| Need | Preferred Mechanism | Risk to Accept or Mitigate |
|---|---|---|
| Telemetry where losing a few messages is fine | Broker auto-ack / at-most-once on consumer leg | Messages lost if consumer crashes before processing |
| Important work where retries are acceptable | Consumer ACK after commit, retry/backoff, durability, and suitable publisher confirms | Duplicate deliveries and prolonged failures |
| Single state transition inside one DB | At-least-once + `eventId` + `processed_messages` table + transaction | Retain dedupe history long enough; handle ordering |
| Emitting events reliably from a source transaction | Transactional outbox + publish confirms + idempotent consumer | Publishes may repeat; requires outbox worker and monitoring |
| Side effects via external APIs | Idempotency key at target system + query/reconciliation | Cannot prove exactly-once using only the broker |
| Permanent failures must be traceable | Bounded retries, DLX/DLQ, alerts, and reprocessing | DLQ can accumulate if nobody acts on it |

**Key takeaway:** in Spring AMQP, acknowledgement configuration decides **when the broker may treat a delivery as complete**; it does not alone guarantee system correctness. At-most-once accepts loss to avoid broker redelivery; at-least-once accepts redelivery to increase processing completion; and exactly-once for **business effects** must be constructed with transactions, stable identifiers, and idempotent operations within the boundaries the application genuinely controls.

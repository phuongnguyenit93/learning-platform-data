# Distinguishing Broker Receipt Confirmation from Consumer Processing Success

In RabbitMQ, a publisher sends messages to an **exchange**; the broker routes messages by **binding/routing key** to one or more **queues**; consumers read deliveries from queues and run business logic. Along this flow exist **two independent confirmation types** that are frequently confused:

- **Publisher confirm:** The RabbitMQ broker responds to the publisher that **a publish attempt** was processed by the broker under the guarantees of the exchange and actual destination queues. This is a **broker-level** confirmation, not the outcome of executing business code.
- **Consumer acknowledgement:** A consumer sends `basic.ack` to the broker after receiving a delivery, per the application's ACK policy. This ACK updates **delivery state at the queue**, **is never automatically converted into a publisher confirm**, and does not by itself prove every business side effect succeeded.

Example: Order Service publishes `order.paid`, and the broker sends a **publisher confirm ACK**; meanwhile, the Billing consumer may be stopped, backlogged in the queue, or failing mid-processing. The publisher cannot conclude "the invoice was created successfully" from the confirm ACK. Conversely, a consumer may **have committed data** and lost its channel before ACKing, causing the message to be redelivered. This is the foundation for designing **outbox, idempotency, retries, dead-lettering, and business state tracking**.

This lesson belongs to the **Publisher Confirms** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: building asynchronous messaging with exchanges/queues/bindings, Java client and Spring AMQP; clarifying publisher confirms, consumer ACKs, classic/quorum queue durability, load limits, and cluster operations. Examples primarily use AMQP 0-9-1.

> **Core takeaway:** **Publisher confirm ACK ≠ consumer ACK ≠ business completion.** Each confirmation answers a different question at a different point in the data flow. When users must know "the order has finished processing," you need **separate business evidence**, not just a RabbitMQ ACK.

## 1. Which Milestones Does a Message Pass Through?

```mermaid
sequenceDiagram
    participant P as Publisher / Orders API
    participant X as RabbitMQ exchange
    participant Q as Queue billing.jobs
    participant C as Billing consumer
    participant DB as Billing database
    P->>X: basic.publish(exchange, routingKey, eventId)
    X->>Q: Route message by binding
    Note over X,Q: Broker accepts publish per queue durability
    X-->>P: Publisher confirm ACK
    Note over P: Only knows broker confirmed the publish
    Q->>C: basic.deliver(message, deliveryTag)
    C->>DB: Validate / transaction / write result
    DB-->>C: Commit succeeded
    C->>Q: Consumer basic.ack(deliveryTag)
    Note over C,DB: Business processing completed per contract
```

The diagram uses one queue for simplicity. In practice, the same message may route to **multiple independent queues**: Billing, Audit, Analytics. Each queue maintains its own backlog, deliveries, and ACKs; one consumer's ACK does not speak for all of them.

### Five Different Questions

| Question | Who Can Answer? | Valid Evidence | Cannot Be Inferred |
| --- | --- | --- | --- |
| Did the app record intent to emit an event? | App/DB | DB transaction + outbox record | RabbitMQ received it |
| Did the broker confirm **the publish attempt**? | RabbitMQ broker → publisher | Publisher confirm ACK/NACK | Consumer succeeded |
| Was the message routed to **the exact required queue set**? | Topology + broker + tests/monitoring | Bindings, mandatory returns, queue-level checks | All consumers finished |
| Was a delivery ACKed by the consumer? | Consumer → RabbitMQ | `basic.ack` on consuming channel; metrics | Side effects outside broker are always correct |
| Has the invoice/order finished business processing? | Owning business service | Status transaction/record, completion event, query API | Can be replaced by publisher confirm |

**A successful confirmation may arrive before or after other events** depending on delivery timing, processing capacity, and network paths. Do not treat the diagram as a strict chronological promise between the publisher's confirm and consumer execution: a fast consumer can finish processing before the publisher even observes its confirm.

## 2. What Does a Publisher Confirm Actually Confirm?

To receive publisher confirms via the RabbitMQ Java client, the publisher enables **confirm mode on the channel** with `channel.confirmSelect()`. Each publish on the channel receives a **publish sequence number**. RabbitMQ sends **`basic.ack` or `basic.nack`** for corresponding publishes; callbacks can include `multiple` to confirm multiple sequences at once.

### Layers to Distinguish

1. **`basicPublish()` succeeds:** no immediate synchronous error when the client writes frames; **not** proof the broker safely received the message.
2. **Publisher confirm ACK received:** the broker confirmed publish processing under the semantics matching where the message routed and the queue type. This is the milestone where **the publisher knows the broker took responsibility at the message broker layer**, not an acknowledgement from a business consumer.
3. **Publisher confirm NACK received:** the broker could not confirm a successful publish under an abnormal condition. Do not assume all queues/consumers rolled back all effects.
4. **Timeout/connection loss before confirm:** the publisher **does not know for sure** whether the broker received it. Retrying can produce duplicate messages.

### Message Durability Does Not Come from Confirms Alone

What an ACK guarantees depends on **the target queue and configuration**:

| Case | What to Understand |
| --- | --- |
| Message to durable classic queue, persistent message | Confirm ties to broker satisfying corresponding acceptance/storage guarantees; normally durably persisted per RabbitMQ semantics |
| Message to **quorum queue** | Confirm ties to message acceptance under quorum queue replication/consensus mechanics; fault tolerance requires sufficient members and quorum |
| **Non-persistent** message or transient queue | Confirm does not make it durable across broker restarts |
| Message routed to **multiple queues** | Broker must process publish across actual destination queues; confirm does not reflect business consumer progress per queue |
| Message **routed to no queue** | Confirm ACK can still happen; must inspect `mandatory`/returns and alternate exchanges |

Never state broadly that "broker ACK means the message is **permanently on disk forever**." Brokers remain subject to queue type, retention, TTL, queue deletion, cluster operations, catastrophic infrastructure failures, and replication policies. Nor is a publisher confirm a backup or replayable event store.

### Publisher Sequence Number Is Not Delivery Tag

| Property | Publisher Confirm Sequence | Consumer Delivery Tag |
| --- | --- | --- |
| Issued/tracked on | Publishing channel | Consuming channel |
| Used with | Broker reporting confirm ACK/NACK | Consumer calling `basicAck/basicNack/basicReject` |
| Scope | **One publishing channel** | **One consuming channel** |
| Across reconnects | New channel generation, new sequence | New channel generation, new tag |
| Cross-session event ID | **No** | **No** |

Never use either number as an idempotency key or business database identifier. Use a **stable `eventId`** generated by the application and preserved across retries.

## 3. What Does Consumer Acknowledgement Confirm?

A consumer receives messages from a queue on a channel. In **manual acknowledgement** mode (`autoAck=false` in RabbitMQ Java client, or `AcknowledgeMode.MANUAL` when a Spring listener manages it directly), the application calls:

```java
channel.basicAck(deliveryTag, false);
```

The broker marks that delivery acknowledged so it can be removed from the queue's **unacknowledged** set, according to the queue type's semantics.

### Does a Consumer ACK Truly Guarantee "Processed"?

**The `basic.ack` frame itself cannot prove business logic succeeded.** It only proves the consumer **sent an acknowledgement request**. Whether ACK reflects successful processing depends on **when the application sends ACK**:

| Order Inside Consumer | Risk |
| --- | --- |
| `basicAck` **before** DB commit | Consumer crashes after ACK but before commit → broker may not redeliver, business logic unfinished |
| Commit DB **first**, then `basicAck` | Connection loss before ACK can cause redelivery → idempotency required |
| ACK after **pushing task to in-memory queue** | In-memory queue lost on process death; ACK prevents recovery from broker |
| Commit DB/outbox in same transaction then ACK | Allows recovering work intent from DB; still needs idempotency for redelivery |
| Using `autoAck=true` | Broker does not wait for consumer processing confirmation; fits loss-tolerant streams, unsuitable by default for critical business workflows |

**Preferred pattern for workflows with side effects:** commit a durable/idempotent transaction first, then ACK on the exact **channel and deliveryTag** received. If the ACK is lost, reprocessing the same `eventId` must not duplicate side effects.

### Consumer ACKs Are Not Sent Back to the Publisher

RabbitMQ **never automatically pairs** a consumer's `basic.ack(deliveryTag)` with a publisher confirm to tell the publisher "your message's consumer finished." Consumer and publisher typically use **different connections/channels**, belong to two independent services, and may even run at completely different times.

If a task requires business feedback to the publisher, the application must design a **completion event**, **request–reply with correlation ID**, **DB status tracking**, or **status query API**. That is an application contract, not a feature derived from publisher confirms.

## 4. Four Scenarios: Broker ACKs Yet Business Outcomes Differ Widely

### 4.1. Publish ACKed, Consumer Offline

```text
T0  Orders API publishes evt-100 -> exchange
T1  RabbitMQ routes evt-100 -> billing.jobs (durable)
T2  RabbitMQ -> publisher confirm ACK
T3  Billing consumer is offline; message sits in queue, messages_ready > 0
T4  Consumer restarts and begins processing
T5  Consumer commits DB and ACKs delivery
```

At **T2**, the publisher only has evidence to report **"handed off to broker,"** not **"invoice created."**

### 4.2. Publish ACKed, Consumer Runs and Fails

```text
Publisher confirm ACK
    |
    v
Consumer receives event -> calls downstream API -> timeout
    |
    +-- NACK / retry with backoff
    +-- Exceeds max attempts -> Dead-letter queue / alert
```

The original publisher confirm ACK was still accurate: the broker accepted the message, and the **business processing step** failed later. Retries/DLQs never retroactively turn a confirm ACK into a NACK for the publisher.

### 4.3. Publish ACKed, Consumer ACKs Too Early

```text
T0 Publisher confirm ACK
T1 Consumer calls basic.ack immediately upon receiving message
T2 Consumer starts calling payment gateway
T3 Consumer crashes before transaction finishes
```

The broker considers the delivery finished because the consumer **ACKed early**; afterward no message remains in the queue for automatic redelivery. This is a consumer ACK timing bug, not a publisher confirm bug.

### 4.4. Publish ACKed, Consumer Commits Yet Delivery ACK Is Lost

```text
T0 Publisher confirm ACK
T1 Consumer processes evt-200, commits DB
T2 Channel/connection closes before broker receives consumer ACK
T3 RabbitMQ redelivers evt-200 while queue remains available
T4 New consumer sees evt-200 already processed, skips side effect
T5 New consumer ACKs delivery of the redelivered message
```

Here both publishing and business processing succeeded, yet the message **redelivers** because the consumer-side ACK had an uncertain outcome. Use an **idempotency key** and DB constraints to protect business state.

## 5. Routing: Publisher Confirm ACK Still Does Not Prove the Right Target Queue

Publishers send to an **exchange**, not directly to a list of queues. Without a matching binding or valid alternate exchange, the message may be **unroutable**.

| Routing Scenario | Publisher Confirm | `mandatory=true` and `basic.return` | Conclusion |
|---|---|---|---|
| Routed cleanly to `billing.jobs` | May ACK | No return | Broker accepted publish; consumer processing not yet certain |
| No queue matches routing key | Can **still ACK** | Broker can return message before confirm | No queue received it; confirm ACK does not save it |
| Billing matches, Audit binding missing | Can ACK | **No return just because Audit is missing** | Must verify required queue set via topology tests |
| Exchange does not exist | Channel-level error on publish | Not a normal unroutable case | Do not treat as normal confirm ACK |
| Routed via alternate exchange to fallback queue | Follows actual path publish result | Not necessarily a return | Must inspect AE path |

RabbitMQ sends **`basic.return`** to the publisher of a `mandatory` message when it cannot route the message to a queue under applied semantics. For a mandatory unroutable message, the returned message is delivered **before the corresponding publisher confirm**. Callbacks must therefore distinguish:

- **Confirm ACK + no return:** broker accepted publish and saw no returned message for that send; still verify **required queues** and business processing.
- **Confirm ACK + return:** broker processed the publish, yet the message **never reached the expected destination queue**.
- **Confirm NACK or timeout:** broker did not confirm publish success or outcome is unknown; never infer business processing.

`mandatory=true` only detects **total routing failure** under those semantics; it **does not detect one missing destination queue out of many** if the message still reached at least one other queue.

### Business Example: Two Independent Queues

```mermaid
flowchart LR
    P[Orders publisher] -->|order.paid| X["Topic exchange<br/>orders.events"]
    X -->|order.paid| B[Queue billing.jobs]
    X -->|order.#| A[Queue audit.jobs]
    B --> BC[Billing consumer]
    A --> AC[Audit consumer]
```

One publish can be **broker confirmed** after the broker processes target routes. Yet **Billing** may have already generated an invoice while **Audit** is still backlogged; publisher confirms **do not represent separate completion statuses of both groups**. If business rules require "both Billing and Audit finished," build a **workflow/status aggregation** fed by each group's results.

## 6. Java Client Practice: Publisher Confirm Arrives Before Business Processing

The Java example below illustrates **two channels** on the same connection: the publisher channel enables confirm mode; the consumer channel fetches the message **only after** the publisher receives confirm ACK. Thus you can directly observe an event that is **broker confirmed before any consumer has processed it**.

### 6.1. Create Test Topology and Receive Confirm

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public class ConfirmIsNotProcessingDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/rabbitmq-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("confirm-separation-lab");
             Channel publisher = connection.createChannel();
             Channel consumer = connection.createChannel()) {

            // Use these resources only in a lab vhost with configure rights.
            publisher.exchangeDeclare(
                    "lab.orders", BuiltinExchangeType.DIRECT, true);
            publisher.queueDeclare(
                    "lab.billing", true, false, false, null);
            publisher.queueBind(
                    "lab.billing", "lab.orders", "order.paid");

            publisher.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);
            publisher.addReturnListener(
                    (replyCode, replyText, exchange, routingKey, props, body) -> {
                        returned.set(true);
                        System.err.println("Unroutable: " + replyText);
                    });

            String eventId = UUID.randomUUID().toString();
            byte[] payload = ("order-paid:" + eventId)
                    .getBytes(StandardCharsets.UTF_8);
            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2) // persistent
                            .contentType("text/plain")
                            .build();

            publisher.basicPublish(
                    "lab.orders", "order.paid", true, properties, payload);

            // Wait for publisher confirms for publishes sent on this channel.
            publisher.waitForConfirmsOrDie(10_000);
            System.out.println("Broker confirmed publish " + eventId);

            if (returned.get()) {
                throw new IllegalStateException(
                        "Routing failed, despite publisher confirm");
            }

            // ONLY NOW does the consumer attempt to fetch the message.
            // Thus when confirm arrived: zero business processing had occurred.
            GetResponse response = consumer.basicGet("lab.billing", false);
            if (response == null) {
                throw new IllegalStateException(
                        "Message not available in lab queue");
            }

            String receivedId = response.getProps().getMessageId();
            long deliveryTag = response.getEnvelope().getDeliveryTag();
            if (!eventId.equals(receivedId)) {
                // Lab environment must be clean; never ACK unrelated messages.
                throw new IllegalStateException("Unexpected event in lab queue");
            }

            // Replace with real business transaction + idempotency.
            System.out.println("Business processing " + receivedId);
            consumer.basicAck(deliveryTag, false);
            System.out.println("Consumer ACK after processing " + receivedId);
        }
    }
}
```

**How to run:** create vhost `/rabbitmq-lab` and an authorized user before running; use the corresponding RabbitMQ Java client 5.x, set `RABBITMQ_USER`/`RABBITMQ_PASSWORD`, and run in an **isolated test environment**. Queue `lab.billing` is durable and not auto-deleted; after the experiment, clean up resources **only when certain they belong to no other system**.

**Key observation:** `Broker confirmed publish` prints **before** code fetches the message with `basicGet`. Because publisher and consumer execute sequentially in this experiment, it proves **a publisher confirm can complete before any business handler has run**.

**Limitations:** this is a lab, not a production app. `basicGet` inspects one message in a **test queue with no competing consumers**; never use it to read/ACK production queues directly. `System.out.println("Business processing")` is **not** a business transaction. The code omits retries, outbox, idempotency, full publisher NACK/return handling, and confirm timeout protection.

### 6.2. Why Are Separate Publisher and Consumer Channels Needed?

Each channel maintains its own sequence counter. For publisher confirms, `getNextPublishSeqNo()` belongs to the **publishing channel**; for consumers, `response.getEnvelope().getDeliveryTag()` belongs to the **consuming channel**.

```java
// Publishing channel:
long publishSeq = publisher.getNextPublishSeqNo();
publisher.basicPublish("lab.orders", "order.paid", true, properties, payload);

// Consuming channel:
GetResponse result = consumer.basicGet("lab.billing", false);
long deliveryTag = result.getEnvelope().getDeliveryTag();
consumer.basicAck(deliveryTag, false);
```

This snippet illustrates two **independent** contexts; do not append it to the previous program unless you intend to send an extra message. **Never call `consumer.basicAck(publishSeq, false)`**: that passes the wrong tag type and can trigger `406 PRECONDITION_FAILED - unknown delivery tag` or ACK the wrong delivery if numeric tags collide on the channel.

### 6.3. Can You Wait for Consumer ACK via `waitForConfirmsOrDie`?

**No.** `publisher.waitForConfirmsOrDie(...)` waits solely for **publisher confirms of publishes on the publisher channel**. It does not listen for consumer ACKs on another channel and has no semantics for awaiting handler completion.

When business logic requires processing outcomes, use a dedicated **completion event / status API** as in Section 10. Never build an infinite `waitForConfirmsOrDie()` loop expecting a consumer ACK a few seconds later.

## 7. Tracking Async Confirms and Indeterminate Publish Attempts

In production, publishers typically have multiple in-flight messages. RabbitMQ provides a **confirm listener** so applications receive ACK/NACK asynchronously by publishing-channel sequence number.

### 7.1. Sequence-Based Tracking Pattern

```java
import com.rabbitmq.client.Channel;
import java.util.NavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;

// Created exclusively for ONE publishing channel.
NavigableMap<Long, String> pending = new ConcurrentSkipListMap<>();
channel.confirmSelect();

channel.addConfirmListener(
        (deliveryTag, multiple) -> {
            if (multiple) {
                // Confirm all outstanding publishes with sequence <= tag.
                pending.headMap(deliveryTag, true).clear();
            } else {
                pending.remove(deliveryTag);
            }
        },
        (deliveryTag, multiple) -> {
            if (multiple) {
                // Before clearing, hand NACKed eventIds to a durable
                // error/reconciliation handler.
                var failedIds = new java.util.ArrayList<>(
                        pending.headMap(deliveryTag, true).values());
                recordFailures(failedIds); // Application-implemented method.
                pending.headMap(deliveryTag, true).clear();
            } else {
                String failedId = pending.remove(deliveryTag);
                recordFailure(failedId); // Application-implemented method.
            }
        });

// Only one thread owning the channel executes these three steps in order:
long sequence = channel.getNextPublishSeqNo();
pending.put(sequence, eventId);
channel.basicPublish(exchangeName, routingKey, true, properties, payload);
```

This is an **API illustration skeleton**, not a standalone Java class with full variables, imports, and `recordFailures/recordFailure` implementations. Production requires proper callbacks, channel recovery, race handling, returned-message correlation, and **durable** state storage.

### 7.2. Easy Mistakes to Make

- **ACK/NACK callbacks are not consumer callbacks.** They come strictly from the broker on the **publishing channel**.
- With `multiple=true`, process all outstanding sequences **not exceeding tag** on that channel. Never use sequence numbers as durable `eventId`s.
- **Never run slow DB I/O inside the Java client's network callback.** Offload outcomes to a managed executor/queue and ensure compensation if DB writes fail.
- **Backpressure:** bound outstanding confirms; otherwise, the `pending` map and buffers grow unbounded when the broker slows or hits resource alarms.
- **Channel generation:** after reconnect, old channel sequences must not carry into the new channel. Unconfirmed publishes must be treated as **unknown**, not automatically lost at the broker.
- **Returns and confirms must correlate to the exact message.** With multiple in-flight publishes, never use a global `returned` boolean for all events; use a correlation ID.
- **Never delete pending state before safely persisting the outcome.** If the callback clears the map and the process dies before committing the outbox, recovery has no record unless backed by another durable source.

### 7.3. Timeout Is Not NACK

```mermaid
flowchart TD
    A[Publisher sends evt-42] --> B{Broker response?}
    B -->|Confirm ACK| C[Broker confirmed publish]
    B -->|Confirm NACK| D[Record broker did not confirm]
    B -->|Timeout / connection lost| E[UNKNOWN: may or may not be received]
    C --> F{basic.return?}
    F -->|Yes| G[Unroutable per contract]
    F -->|No| H[Publish confirmed, still awaiting business logic]
    D --> I[Retry/reconcile by eventId]
    E --> I
```

For `evt-42`, the broker may have persisted the message and sent the confirm, only for the connection to drop **before the confirm reached the publisher**. The publisher sees the exact same timeout as when the broker never received it. If retried, the consumer may receive **two messages carrying the same `eventId`**. Hence, an **idempotent consumer** is a practical necessity even with publisher confirms enabled.

## 8. Spring AMQP: `CorrelationData` Confirms Publish, `@RabbitListener` Confirms Delivery

Spring AMQP offers ergonomic APIs while preserving the fundamental boundary: `RabbitTemplate` publishes and tracks confirms/returns; `@RabbitListener` is managed by a listener container to process messages and acknowledgements.

### 8.1. Enabling Correlated Confirms and Returns

Example Spring Boot configuration supporting these properties:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Verify configuration against your Spring Boot/Spring AMQP version and `ConnectionFactory` setup. If creating a custom `CachingConnectionFactory`, ensure all settings apply to the active instance. `mandatory=true` surfaces returned messages when unroutable, yet **does not replace publisher confirms**.

### 8.2. Publisher Marks Only "Broker Confirmed"

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final PublishOutcomeStore outcomes;

    public OrderEventPublisher(
            RabbitTemplate rabbitTemplate, PublishOutcomeStore outcomes) {
        this.rabbitTemplate = rabbitTemplate;
        this.outcomes = outcomes;
    }

    public void publishPaid(String eventId, String orderId) {
        CorrelationData correlation = new CorrelationData(eventId);
        // eventId must be durably stored before promising the caller.
        outcomes.markPending(eventId);

        try {
            rabbitTemplate.convertAndSend(
                    "orders.events",
                    "order.paid",
                    new OrderPaidEvent(eventId, orderId),
                    message -> {
                        message.getMessageProperties().setMessageId(eventId);
                        return message;
                    },
                    correlation);
        } catch (RuntimeException failure) {
            outcomes.markUnknown(eventId, failure);
            throw failure;
        }

        correlation.getFuture().whenComplete((confirm, error) -> {
            if (error != null || confirm == null) {
                outcomes.markUnknown(eventId, error);
            } else if (!confirm.isAck()) {
                outcomes.markPublishNack(eventId, confirm.getReason());
            } else if (correlation.getReturned() != null) {
                outcomes.markUnroutable(eventId);
            } else {
                outcomes.markBrokerConfirmed(eventId);
            }
            // FORBIDDEN to mark BUSINESS_COMPLETED in this callback!
        });
    }
}
```

In this example, `OrderPaidEvent` and `PublishOutcomeStore` are **custom business types/contracts you define**. `markPending`, `markUnknown`, `markPublishNack`, `markUnroutable`, and `markBrokerConfirmed` must persist state durably, with error detection/recovery if DB writes inside callbacks fail. `correlation.getReturned()` must be handled according to the Spring AMQP version used for correlated returns/confirms.

**Key point:** `markBrokerConfirmed(eventId)` should only transition to a status like **`BROKER_CONFIRMED`**—**never** update the order to `INVOICED` or `SETTLED` if those effects belong to a downstream consumer.

### 8.3. Consumer Processes Business Logic via Listener Container

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {
    private final BillingService billingService;

    public BillingListener(BillingService billingService) {
        this.billingService = billingService;
    }

    @RabbitListener(queues = "billing.jobs")
    public void onOrderPaid(OrderPaidEvent event) {
        // Transaction + eventId deduplication belong to BillingService.
        billingService.generateInvoiceOnce(
                event.eventId(), event.orderId());
        // Spring AUTO ACKs after listener returns normally
        // when the container is configured with AcknowledgeMode.AUTO.
    }
}
```

This example assumes the message converter can deserialize `OrderPaidEvent`, the queue exists, the listener container uses **`AcknowledgeMode.AUTO`**, and an error/retry policy is configured. `BillingService` must enforce transactions and idempotency. If the service throws, the container applies its error policy; publisher confirm never implies the broker finished business work.

**Note on Spring `AUTO`:** the container normally ACKs the delivery **after the listener completes cleanly**; it is **not** AMQP `autoAck=true`. With `MANUAL`, the app calls `channel.basicAck` itself on the exact delivery tag and channel. Never mix both and double-ACK.

### 8.4. Two Unrelated Callbacks

```text
OrderEventPublisher:
  CorrelationData future -> broker ACK/NACK/return
                            -> PublishOutcomeStore.BROKER_CONFIRMED

BillingListener:
  RabbitMQ delivery -> BillingService.generateInvoiceOnce(...)
                      -> commit DB -> consumer ACK
                      -> BillingService.INVOICE_CREATED
```

No built-in framework path automatically turns `CorrelationData` into `INVOICE_CREATED`. When needed, **Billing** must emit a completion event or update a queryable business status store.

## 9. Designing End-to-End State: From Request to Business Outcome

Instead of a single boolean `sent=true`, systems should record **separate status milestones** for intake, publishing, and business completion:

```mermaid
stateDiagram-v2
    [*] --> REQUEST_ACCEPTED: API accepts command and persists durably
    REQUEST_ACCEPTED --> PUBLISH_PENDING: Outbox record ready to send
    PUBLISH_PENDING --> PUBLISH_IN_FLIGHT: Relay basic.publish
    PUBLISH_IN_FLIGHT --> BROKER_CONFIRMED: Confirm ACK + valid routing
    PUBLISH_IN_FLIGHT --> PUBLISH_UNKNOWN: Timeout / connection loss
    PUBLISH_IN_FLIGHT --> ROUTING_FAILED: Returned / bad topology
    PUBLISH_UNKNOWN --> PUBLISH_PENDING: Retry/reconcile with same eventId
    ROUTING_FAILED --> PUBLISH_PENDING: Fix topology then retry
    BROKER_CONFIRMED --> BUSINESS_PROCESSING: Consumer receives delivery
    BUSINESS_PROCESSING --> BUSINESS_COMPLETED: Business commit succeeded
    BUSINESS_PROCESSING --> BUSINESS_RETRY: Handle transient failure
    BUSINESS_RETRY --> BUSINESS_PROCESSING: Retry with backoff
    BUSINESS_RETRY --> BUSINESS_FAILED: Retries exhausted / manual handling
    BUSINESS_COMPLETED --> [*]
```

This diagram is an **application state machine**, not built-in RabbitMQ states. Transitions like `BROKER_CONFIRMED → BUSINESS_PROCESSING` should be recorded only with **evidence from the consumer side**. The broker does not emit business processing statuses to the publisher. If a fast consumer completes before the publisher receives its confirm, the system must tolerate **out-of-order events** and never regress status backward.

### Avoid Using a Single `success` Column

| Example Status | Who Records It? | Meaning to Caller |
| --- | --- | --- |
| `ACCEPTED` | API and DB | Request was accepted and durably persisted |
| `PUBLISH_PENDING` | Outbox relay | Not yet known whether broker received message |
| `BROKER_CONFIRMED` | Publisher confirm callback | Confirmed by RabbitMQ at send stage |
| `PUBLISH_UNKNOWN` | Timeout/recovery | Unclear if broker received it; needs reconciliation |
| `ROUTING_FAILED` | Publisher returned message + routing contract | Did not reach expected queue |
| `BUSINESS_PROCESSING` | Consumer or workflow store | Business logic is executing |
| `BUSINESS_COMPLETED` | Owning business service | Business outcome committed |
| `BUSINESS_FAILED` | Service/workflow | Incomplete; needs retry or support |

In actual implementations, states can be split across **two axes**—`deliveryStatus` and `businessStatus`—instead of one linear sequence. For instance, a consumer may commit before a confirm callback updates the DB; two axes prevent a "late confirm" from overwriting `BUSINESS_COMPLETED`.

### Example Appropriate Status API

An API that does not block until invoice generation finishes can respond:

```http
POST /orders/123/invoice-requests
Content-Type: application/json

{"requestId":"req-123","orderId":"123"}
```

After committing processing intent to DB/outbox:

```http
HTTP/1.1 202 Accepted
Location: /invoice-requests/req-123
Content-Type: application/json

{"requestId":"req-123","status":"ACCEPTED"}
```

The client can poll:

```http
GET /invoice-requests/req-123

HTTP/1.1 200 OK
Content-Type: application/json

{"requestId":"req-123","publishStatus":"BROKER_CONFIRMED",
 "businessStatus":"PROCESSING"}
```

Only once Billing commits completion does the API report `businessStatus=COMPLETED` backed by business evidence. This is an **illustrative application contract**, not a built-in RabbitMQ endpoint. If using push notifications/webhooks or result events, carry the same `requestId/eventId` for correlation and authenticate recipients.

## 10. Properly Obtaining Proof That "Consumer Finished Processing"

There are several options, all requiring **the consumer owning the business logic to produce evidence**; no publisher confirm can do that for it.

### 10.1. Consumer Updates a Business Status Store

Example for Billing processing `OrderPaidEvent`:

1. Read the event and verify whether `eventId` is new or already processed per idempotency.
2. Execute the transaction creating the invoice / updating status.
3. Write `invoiceStatus=CREATED` or a business result record in the same DB transaction.
4. Commit cleanly.
5. Consumer sends **ACK for the delivery** on the right channel.
6. The API reads status from the **business data store** without guessing from broker metrics.

If status updates and business effects reside in **two separate databases**, design reconciliation or an outbox/completion event; never assume commits across two services form one atomic transaction.

### 10.2. Completion Event

```mermaid
sequenceDiagram
    participant Orders as Orders service
    participant MQ as RabbitMQ
    participant Billing as Billing service
    participant DB as Billing DB
    Orders->>MQ: publish order.paid(eventId=evt-42)
    MQ-->>Orders: publisher confirm ACK
    MQ->>Billing: deliver order.paid(evt-42)
    Billing->>DB: Commit invoice + completion outbox
    DB-->>Billing: Commit OK
    Billing->>MQ: consumer basic.ack
    Billing->>MQ: publish invoice.created(causationId=evt-42)
    MQ-->>Billing: publisher confirm ACK for invoice.created
    MQ->>Orders: deliver invoice.created(evt-42)
    Orders->>Orders: Update businessStatus=COMPLETED
```

This diagram **simplifies** completion event dispatch order: if Billing uses a **transactional outbox**, `invoice.created` may be sent by a relay **after** the handler committed and ACKed its input. Do not treat it as a guarantee that the relay publishes before the input ACK; the point is that **intent to emit the completion event is durably persisted alongside the invoice**, allowing resend after a crash.

A completion event needs:

- Its own `eventId` for the result event, plus **`causationId`** pointing to the input event/command.
- `requestId`/`orderId` or business key to match the workflow.
- Business outcome `SUCCESS`/`FAILED` and schema version.
- Appropriate publish/consume permissions, minimal data, and no embedded secrets.
- **Idempotent** consumers for the completion event, since retries can deliver duplicates.

### 10.3. Request–Reply with Correlation ID

RabbitMQ supports application-level request–reply: a requester publishes a message with `replyTo`/`correlationId`, and a responder processes it and **publishes a reply message**. This can fit short tasks requiring a deadline-bound response:

```text
Requester publishes command(correlationId=cmd-42, replyTo=reply.queue)
          |
          +--> Publisher confirm ACK: broker accepted command
          |
          +--> Responder processes/commits
          |
          +--> Responder publishes reply(correlationId=cmd-42, result=OK)
          |
          +--> Requester receives reply: learns outcome reported by responder
```

**A reply is a new business message**, not a consumer ACK. You need timeouts, duplicate/lost-reply handling, reply queue availability or **direct reply-to** per requirements, and explicit rules for when the responder completes work yet the reply fails to reach the requester.

Do not turn every asynchronous flow into synchronous RPC just for instant answers: that tightly couples services, raises latency, and sacrifices queue buffering when downstream is offline. For long tasks, `202 Accepted` + workflow status is usually simpler to operate.

### 10.4. Multiple Consumer Groups Must All Succeed

If `order.paid` goes to Billing, Audit, and Fulfillment, **no single consumer ACK** represents all three groups. A workflow record can track:

```text
eventId=evt-42
  brokerPublishStatus=BROKER_CONFIRMED
  billingStatus=COMPLETED
  auditStatus=COMPLETED
  fulfillmentStatus=PENDING

overallStatus=PENDING
```

Only when **all required groups** record contract-compliant outcomes should `overallStatus` transition to `COMPLETED`. If one group lags, monitor that group's retries, message age, and SLA rather than inferring from publisher confirms.

## 11. Transactional Outbox and Inbox/Idempotency: Bridging Two Reliability Milestones

**Publisher confirms** are vital, yet **they do not close the gap between a database and RabbitMQ**. For instance, an API commits an order in the DB and crashes before calling `basicPublish`; the broker never receives the event even though the business transaction succeeded.

**Transactional outbox** closes that gap by writing **business changes + event emission intent** inside **the same DB transaction**:

```mermaid
sequenceDiagram
    participant API as Orders API
    participant DB as Orders DB
    participant R as Outbox relay
    participant MQ as RabbitMQ
    participant C as Consumer
    API->>DB: Transaction: update order + insert outbox(evt-42)
    DB-->>API: Commit OK
    API-->>API: Return 202 / status ACCEPTED
    R->>DB: Fetch PENDING outbox
    R->>MQ: basic.publish(evt-42)
    MQ-->>R: Publisher confirm ACK
    R->>DB: Mark BROKER_CONFIRMED
    MQ->>C: basic.deliver(evt-42)
    C->>C: Process idempotently
    C->>MQ: Consumer basic.ack
```

### Two Failure Windows to Tolerate

**Window A — crash before publish:** the outbox record stays `PENDING`; after restart, the relay sends it. Committed event emission intent is never lost.

**Window B — crash after broker ACK but before writing confirmed to DB:** the broker **already has the message**, yet the DB still shows the record unsent. The relay may republish the same `eventId` → the consumer may receive duplicates. An outbox normally delivers **at-least-once**, making an **idempotent consumer** mandatory whenever business effects must not repeat.

### Example Recording Processed Status in the Consumer

```sql
-- PostgreSQL illustration; tables/constraints are application design.
BEGIN;

INSERT INTO processed_events(consumer_group, event_id)
VALUES ('billing', 'evt-42')
ON CONFLICT (consumer_group, event_id) DO NOTHING;

-- Execute business logic only if INSERT actually added a row.
-- Invoice creation and processed marker must share the same transaction.
-- Unique constraint exists on (consumer_group, event_id).

COMMIT;

-- After commit, consumer sends basic.ack on the channel holding the delivery.
```

**Never store `eventId` only in RAM** for deduplication: restarts or multiple replicas lose state. The processed marker must share the fate of **real business side effects**; if one transaction writes the marker and crashes before creating the invoice, the event could be falsely skipped. For side effects outside the DB, use target-side idempotency keys or reconciliation/orchestration.

### Useful Outbox States

| Outbox State | Meaning | Relay Action |
| --- | --- | --- |
| `PENDING` | Emission intent committed, not yet broker-confirmed | Publish with stable `eventId` |
| `IN_FLIGHT` | Publish attempted, awaiting confirm | Wait within bounded deadline |
| `BROKER_CONFIRMED` | Publisher confirm ACK and routing outcome meet contract | Never auto-convert to business completed |
| `ROUTING_FAILED` | Message returned / missing expected route | Alert/fix topology then replay controlledly |
| `UNKNOWN` | Lost confirm, network timeout | Idempotent retry/reconcile |
| `FAILED_FINAL` | Data or contract error that cannot auto-retry | Route to owned error-handling process |

With multiple relay replicas, use **time-bounded leases/claims** so two workers do not routinely emit the same record simultaneously. Even with proper leases, the window where broker ACK arrives before outbox commit remains; **consumer deduplication is still essential**.

## 12. Failure Matrix: Never Use One Signal for Every Failure Type

| Event | Publisher Confirm | Consumer ACK | Business Result | Proper Response |
| --- | --- | --- | --- | --- |
| Publish OK, consumer offline | ACK | None yet | Unprocessed | Wait/backlog; monitor message age |
| Publish OK, consumer succeeds | ACK | ACK | Committed | Update business status using consumer evidence |
| Publish OK, transient consumer error | ACK | NACK/requeue or unACKed | Incomplete | Retry with backoff and caps |
| Publish OK, permanent consumer error | ACK | Reject/NACK no-requeue per policy | Failed | DLQ/quarantine + business failure status |
| Unroutable publish with mandatory | May ACK | None | Unprocessed | Record return, fix binding/AE, retry |
| Publisher receives NACK | NACK | May be none; state needs check | Indeterminate from NACK | Handle publish failure/retry by event ID |
| Publisher times out before confirm | Unknown | May have ACKed or never arrived | Unknown | Outbox replay + idempotency/reconciliation |
| Consumer commits then loses ACK | ACK | Unknown | **Committed** | Redelivery may arrive; handle idempotently |
| Consumer ACKs before commit then crashes | ACK | ACK | **Uncommitted** | Hard to recover via broker alone; fix ACK placement |
| Queue deleted after confirm | Prior ACK | May be unACKed | Unprocessed | Investigate queue deletion; recover from source of truth |

On `PUBLISH_UNKNOWN`, **never display `BUSINESS_FAILED`**: the consumer may already have executed it. On `BROKER_CONFIRMED`, **never display `BUSINESS_COMPLETED`**: no consumer might even be running.

## 13. Reliability Also Depends on Queue Type, Replication, and Message Lifecycle

Publisher confirms only confirm publishing according to **the guarantees actually offered by the target queue/exchange**. Therefore, when evaluating a critical workflow, inspect the full topology:

### 13.1. Durable Classic Queue with Persistent Messages

Example:

```java
channel.exchangeDeclare(
        "payments.events",
        com.rabbitmq.client.BuiltinExchangeType.DIRECT,
        true);
channel.queueDeclare("payments.audit", true, false, false, null);
channel.queueBind("payments.audit", "payments.events", "payment.captured");

channel.confirmSelect();
channel.basicPublish(
        "payments.events",
        "payment.captured",
        true,
        com.rabbitmq.client.MessageProperties.PERSISTENT_TEXT_PLAIN,
        eventBody);
channel.waitForConfirmsOrDie(10_000);
```

This assumes `eventBody` was created and broker/user config is valid. Durable exchanges/queues and persistent messages are crucial when messages must survive restarts, yet they are **not** an end-to-end transaction with the Audit service. Broker confirms do not prevent an operator from deleting the queue, TTL expiration, or faults outside the fault model.

### 13.2. Quorum Queues

Quorum queues use replication and consensus; a publish is confirmed under quorum queue guarantees when the required member/quorum conditions are met. During leader failover or quorum loss, confirm latency can climb, publishes may be rejected/unconfirmed, and publishers must handle timeouts/unknowns rather than prematurely declaring business failure.

```text
Publisher
   |
   | publish evt-42
   v
RabbitMQ cluster
   +-- Quorum queue leader
   +-- Follower member 1
   +-- Follower member 2
   |
   +-- publisher confirm per quorum semantics
```

**Replicated copies are not three business executions.** Quorum replication protects **queue data** against certain node failures; the Billing consumer must still read a delivery, run a transaction, and ACK. If **quorum majority** is unavailable, do not expect the same guarantees as a healthy cluster.

### 13.3. Message TTL, Queue Limits, and Dead-Lettering

A message already confirmed by the broker can still:

- **Expire via TTL** before a consumer fetches it.
- Be dropped or dead-lettered when the queue hits length limits, depending on configuration.
- Be rejected/NACKed by a consumer and routed to a DLX, or dropped if no valid dead-letter path exists.
- Be deleted alongside the queue if deleted or expired.
- Sit in backlog longer than the business SLA despite an early publisher confirm ACK.

Thus, if an API must guarantee "processed within 30 seconds," **publisher confirms are not enough**. Measure **time-to-processing**, latency to business completion, retry rates, DLQ depth, and message age; alert on unfinished tasks even after publisher confirms arrive.

### 13.4. Publisher Confirms and Blocked Connections

When RabbitMQ hits a **memory/disk alarm**, the broker can block publishing connections, causing publishes/confirms to stall or halt progress. Publishers need:

1. Timeouts and caps on outstanding confirms.
2. Backpressure, avoiding unbounded connection/channel creation.
3. Retaining unconfirmed events in an outbox/job store.
4. Never treating `connection.blocked` as a consumer ACK or business failure.
5. Monitoring resource alarms and recovering once the broker is healthy.

Setting a huge `waitForConfirmsOrDie` timeout **does not solve** load or abnormal traffic spikes. Capacity design must accompany failure and shutdown design.

## 14. Observability: Two Dashboards and One Aggregate Status

Production RabbitMQ systems need **publisher signals**, **consumer signals**, and **business signals**, never merging everything into "message success."

| Layer | Metrics/Logs | Answers Question |
| --- | --- | --- |
| Publisher | Publish attempts/s, confirm ACK/NACK, confirm latency p95/p99 | Did the broker process the send? |
| Publisher routing | `basic.return` count, unroutable routing keys, alternate route stats | Did the message have a valid route? |
| Publisher reliability | Unconfirmed count, oldest outstanding age, `UNKNOWN`, outbox pending age | Which messages have unknown send outcomes? |
| Broker/queue | Ready/unacked counts, publish/deliver rates, queue type/leader/quorum | Is the message in a queue or is the cluster unhealthy? |
| Consumer | Consumer count, ACK/NACK/reject rates, handler errors, redelivery | Are deliveries/ACKs happening and are handlers failing? |
| Retry/DLQ | Retry attempts, DLQ depth, oldest DLQ age | Is work stuck or failing unhandled? |
| Business | Invoice created, payment settled, order fulfilled, failure rate | Did the actual business effect finish? |
| Workflow | Time from accepted → broker confirmed → business completed | Are end-to-end SLAs met? |

### Example Log Correlation

```text
INFO order-command-accepted requestId=req-42 eventId=evt-42 orderId=123
INFO publish-attempt eventId=evt-42 exchange=orders.events key=order.paid
INFO publish-confirm eventId=evt-42 result=ACK latencyMs=18
INFO consumer-delivery eventId=evt-42 queue=billing.jobs deliveryTag=11
INFO billing-transaction-committed eventId=evt-42 invoiceId=inv-123
INFO consumer-ack-requested eventId=evt-42 deliveryTag=11
INFO business-completed requestId=req-42 eventId=evt-42 invoiceId=inv-123
```

These logs are **illustrative**; in reality, a consumer's ACK frame receives no ACK-of-ACK back from the broker to make `consumer-ack-requested` an absolute guarantee. Choose correlation fields carefully, **never logging sensitive payloads, payment cards, tokens, or passwords**. `deliveryTag` is only useful alongside channel/generation, since tag numbers repeat across channels.

### Dashboards That Easily Mislead

**"Confirm ACK at 100%"** does not mean business completion is 100%. With 10,000 confirmed publishes yet only 9,800 Billing completions, investigate the 200 items pending, retrying, or failing on the consumer side.

**"Queue depth is 0"** does not mean all business logic succeeded: messages may be `unacked`, expired via TTL, dead-lettered, ACKed prematurely, or consumed without producing valid side effects.

**"High consumer ACK rate"** likewise does not mean business correctness if code ACKs before transactions or marks success without validation. Final outcomes must come from **the domain's source of truth**.

## 15. Runbook When Publisher Confirmed Yet Business Logic Remains Unfinished

### Step 1 — Verify Publish Evidence

Collect `eventId`, exchange/routing key, publish timestamp, sequence/`CorrelationData`, **ACK/NACK/RETURN/UNKNOWN** status, broker/vhost, and deployment revision. If the message had a `mandatory` return, inspect routing before searching for consumers.

### Step 2 — Inspect Topology

In the RabbitMQ Management UI or CLI, inspect **exchange type, target queue, binding key, vhost, and alternate exchange**. Never assume a confirm ACK proves all required queues exist.

Read-only CLI example for vhost `/orders`:

```bash
rabbitmqctl list_exchanges -p /orders name type durable
rabbitmqctl list_bindings -p /orders \
  source_name destination_name destination_kind routing_key arguments
rabbitmqctl list_queues -p /orders \
  name type consumers messages_ready messages_unacknowledged
```

Backslash `\` continues lines in POSIX shells; in Windows PowerShell, place arguments on one line. Field names depend on RabbitMQ version. Only read metadata; **never purge/delete production queues** to test.

### Step 3 — Inspect Queues and Consumers

- Does the queue exist, is its queue type right, does it have a leader/quorum?
- Is consumer count > 0? Is **single active consumer** or prefetch hitting limits?
- Is `messages_ready` climbing, `messages_unacknowledged` stuck, or `deliver/ack` rates dropping?
- Are there consumer cancellations/channel shutdowns, infinite retries, or unstarted listener containers?
- Does the DLQ hold messages for `eventId`? Are retention/TTL/length limits affecting it?

Never call `basicGet()` on a live queue to "peek if the message is there": reading can pull a real message out of the queue and disrupt processing. Use logs, metrics, and authorized observability tools; if probing is needed, use an **isolated test queue/vhost**.

### Step 4 — Inspect the Business Transaction

Cross-check `eventId` or business key in **the consumer's database**: did it commit, is it retrying, was it rejected, or is it in a DLQ? For external side effects, check idempotency keys and target state instead of looking only for RabbitMQ ACKs.

### Step 5 — Controlled Recovery

| Root Cause | Remediation |
| --- | --- |
| Missing binding/destination queue | Fix topology per owner; replay from outbox/source of truth if messages were lost |
| Consumer offline | Restore consumer/container, watch backlog drain |
| Downstream transient error | Retry with backoff and caps; avoid hot requeue loops |
| Poison message | Quarantine/DLQ + schema analysis; do not alter historical confirm ACKs |
| Quorum/leader unavailable | Recover cluster; keep unknown publishes in outbox, avoid deleting queues |
| Consumer ACKed too early | Fix commit → ACK order; recover from source of truth if needed |
| Confirm timeout caused duplicate events | Idempotent retry by `eventId`; reconcile effects |
| Lost business completion event | Check completion outbox/replay and consumer state |

### Step 6 — Verify Fix Outcome

The incident should be closed only once **business evidence** meets expectations: the real invoice exists, transaction is recorded, inventory updated, or workflow reached `COMPLETED`. A fresh publisher confirm after retry **remains only broker-level proof**, never a business incident closure criterion.

## 16. Common Mistakes and Fixes

| Mistake | Why Is It Wrong? | Right Approach |
| --- | --- | --- |
| `basicPublish()` returns → API returns "business complete" | Only proves send call had no immediate error | Separate `ACCEPTED`, confirm, and business statuses |
| Publisher confirm ACK means consumer ACKed | Different channels, directions, and meanings | Name explicitly `publisherConfirm` vs `consumerAck` |
| Confirm ACK means message stays on disk forever | Depends on queue type/persistence/TTL/deletion | Configure durability/replication and retention per SLA |
| No return means every required queue received it | One matching queue avoids unroutable | Verify topology/target queues independently |
| Consumer ACK means business logic definitely succeeded | Code may ACK early or handle errors poorly | ACK after transaction; track business results |
| Using publish sequence as delivery tag | Different channels and semantics | Use the proper API at each stage |
| Confirm timeout means publish definitely failed | Broker may have received while confirm was lost | `UNKNOWN` + idempotent retry/reconcile |
| Deleting outbox and failing order upon confirm NACK | NACK is insufficient domain-state evidence | Save outcome, retry/alert sensibly |
| Consumer committed before losing ACK so it's fine | Redelivery can duplicate side effects | Unique `eventId`, idempotent consumer |
| Using `autoAck=true` to avoid unknown tag errors | Drops deliveries when handler crashes | Manual ACK / true Spring AUTO when reliability is needed |
| Replaying from Audit DLQ to original exchange without considering Billing | Billing may reprocess already-handled events | Route retries selectively + idempotency |
| Measuring only queue depth or confirm ACK | Misses pending effects/poison messages | Track end-to-end and business SLOs |
| Updating order to PAID inside Spring confirm callback | Confirm covers broker only | Consumer/business service marks PAID upon commit |

## 17. Lab Practice: Separating Broker Confirms from Consumer Outcomes

Run in a RabbitMQ **development/test** environment with an isolated vhost and test queues containing no business data. Never delete production queues, stop live nodes/quorums, or simulate faults by filling shared disks. When inspecting messages with `basicGet` or Management UI, remember queue depth can change rapidly; use a **distinct `eventId` per run**.

### Exercise 1 — Broker ACK with No Consumer

1. Create durable direct exchange `lab.orders` and durable queue `lab.billing`, bound with `order.paid`.
2. Ensure no consumer is running on `lab.billing`.
3. Enable `confirmSelect()` and publish **one persistent message** with `eventId=lab-001`.
4. Wait on `waitForConfirmsOrDie` or confirm ACK callback.
5. Observe `messages_ready` in the queue; note **no consumer ACK** or business transaction has occurred yet.
6. Start the consumer afterward, process, and manually ACK the delivery on the consuming channel.

**Outcome to explain:** publisher confirm ACK can succeed **before any consumer runs**. It is broker-level confirmation, not invoice completion.

### Exercise 2 — Consumer Fails After Publish Confirmed

1. Keep the Exercise 1 topology.
2. Publish a new event and wait for publisher confirm ACK.
3. Inside the consumer, deliberately simulate a downstream failure **before business commit**.
4. Apply retry/backoff or dead-letter policy dedicated to the test queue.
5. Observe that the publisher confirm never turns into a NACK when the consumer fails.
6. After fixing the handler, let the consumer succeed and ACK; update business status.

**Outcome to explain:** consumer failure occurs at **a later stage**; publisher confirm is not an end-to-end business success contract.

### Exercise 3 — Publish ACKed Despite Unroutable Message

1. Create direct exchange `lab.unroutable` with no binding matching `missing.key`.
2. Publish with `mandatory=true` and publisher confirms enabled.
3. Observe **`basic.return`** when unroutable, and confirm per broker behavior.
4. Compare against `mandatory=false` on the same topology.
5. Add a binding and republish in test to confirm the destination queue receives it.

**Outcome to explain:** confirm ACK does not guarantee a destination queue exists; returns answer routing yet still cannot prove consumer processing.

### Exercise 4 — One of Two Required Queues Missing

1. Create `lab.billing` and `lab.audit`, both bound to `order.paid` on a test exchange.
2. Remove the binding to Audit **in the test vhost**.
3. Publish `order.paid` with mandatory returns + confirms.
4. Verify Billing still receives the event, whereas Audit does not.
5. Observe that because one destination queue existed, **no return fires**.
6. Add a topology validation check: expected queues `{billing, audit}`, actual `{billing}` → **FAIL**.

**Outcome to explain:** publisher confirms and mandatory returns do not replace a routing matrix when multiple business groups must receive the same event.

### Exercise 5 — Commit DB Then Lose Consumer ACK

1. Create event `evt-42` with a processed record in the test DB.
2. Consumer receives the message and commits an idempotent business operation.
3. Before sending ACK, close the consuming channel to simulate disconnect.
4. New consumer receives redelivery while the queue still holds the message.
5. Use `(consumerGroup, eventId)` to detect the business work already committed, skip side effects, and ACK the delivery **on the new channel with the new tag**.
6. Note that the original publish's publisher confirm **remains ACK**, unchanged.

**Outcome to explain:** duplicate consumer processing stems from uncertain delivery ACK, independent of publisher confirms.

### Exercise 6 — Lose Publisher Confirm Then Retry

1. Persist an event in the test outbox with a stable `eventId`.
2. Start publishing and simulate connection loss before receiving confirm (on an isolated test broker).
3. Mark the outbox record `UNKNOWN` rather than asserting `FAILED`.
4. Replay the same `eventId` after reconnect.
5. Verify consumer idempotency prevents two business effects if the broker accepted the first send.
6. Cross-check logs for publish attempts, queue deliveries, and business results.

**Outcome to explain:** lost confirms can cause **duplicate publishes** on retry; confirms reveal status, yet do not create exactly-once across DB/RabbitMQ.

### Exercise 7 — Spring AMQP: Comparing Two Callbacks

1. Create a Spring Boot test app with `publisher-confirm-type=correlated`, `publisher-returns=true`, `template.mandatory=true`.
2. Publish an `OrderPaidEvent` with `CorrelationData(eventId)`.
3. Inside `whenComplete`, record only `BROKER_CONFIRMED`; **do not create an invoice** in this callback.
4. Pause `@RabbitListener`; verify the publisher still receives confirms while the queue is ready.
5. Start the listener, let `BillingService.generateInvoiceOnce` commit, and let the container `AUTO` ACK.
6. Verify invoice status is recorded separately and no double ACK occurs.

**Outcome to explain:** `CorrelationData` belongs to the publisher; `@RabbitListener` and Billing's database belong to business processing.

### Exercise 8 — Two Consumer Groups Completing at Different Times

1. Bind the same event to both Billing and Audit queues.
2. Have Billing process immediately and Audit process with a controlled delay.
3. Observe publisher confirm ACK.
4. Once Billing commits and ACKs, record `billingStatus=COMPLETED`, `auditStatus=PENDING`.
5. Transition `overallStatus=COMPLETED` only after Audit finishes and provides evidence.

**Outcome to explain:** broker confirmation of publish to topology does not mean both consumer groups finished; workflows must define **their own completion criteria**.

## 18. Review and Systems-Thinking Questions

1. **How does a publisher confirm ACK differ from a consumer `basic.ack`?** Who sends each, on which channel, and what does each confirm?
2. Is `basicPublish()` returning cleanly equivalent to a publisher confirm ACK? Why?
3. A persistent message routes to a durable queue and gets a publisher confirm ACK. **The consumer is offline.** Should the API report `INVOICE_CREATED`?
4. Why can a message with a publisher confirm ACK still expire via TTL or move to a DLQ later?
5. A publisher sets `mandatory=true` and gets **confirm ACK alongside `basic.return`**. Is the requirement "message must reach Billing" satisfied?
6. An event must reach both Billing and Audit, yet only Billing is bound. Why does `mandatory=true` fail to guarantee catching the missing Audit binding?
7. A consumer uses Spring `AcknowledgeMode.AUTO`; should it also call `channel.basicAck` manually in the listener?
8. A consumer commits the invoice DB and loses its channel before ACK. What can happen when a new consumer starts?
9. A publisher loses connection before receiving confirm. Can it conclude the broker did not receive the message? What retry strategy limits harm?
10. Does `CorrelationData.getFuture()` completing with a confirm ACK allow updating payment status to completed?
11. How does a completion event differ from a publisher confirm? What correlation info does a completion event need?
12. When an event has three consumer groups, what condition allows a workflow to report `COMPLETED`?
13. Which failure window does a transactional outbox close, and why is an idempotent consumer still required?
14. Why is `messages_ready=0` insufficient proof that every message was processed cleanly by business logic?
15. If a quorum queue loses quorum, does a publisher confirm timeout mean the business consumer failed?

**Suggested Answers:** (1) confirm is sent by broker to publisher, delivery ACK is sent by consumer to broker; (2) no; (3) no; (4) confirm does not replace retention/processing; (5) not yet; (6) at least one queue still matched; (7) no if container is `AUTO`; (8) redelivery requiring idempotency; (9) no, use `UNKNOWN`/outbox; (10) no; (11) consumer-owned result event with causation/correlation IDs; (12) outcomes from all required groups; (13) DB commit + publish intent, yet broker ACK before outbox commit window remains; (14) fast consumer, unacked, TTL, DLQ, or early ACK; (15) no, distinguish confirm from business outcome.

## 19. Checklist Before Using Publisher Confirms for Business Commitments

| Question | Passing Criterion |
| --- | --- |
| Are `ACCEPTED`, `BROKER_CONFIRMED`, and `BUSINESS_COMPLETED` separated? | Distinct API states/contracts exist |
| Does the publisher actually enable confirms on the sending channel? | Yes, tracking ACK/NACK and timeouts |
| Is `mandatory`/returned-message handling enabled when routing matters? | Yes; ACK never treated as proof for all required queues |
| Are exchanges, bindings, vhost, and target queues verified? | Routing contract tests and clear owners exist |
| Do queue type/durability/replication match requirements? | Yes; confirms never assumed to create persistence |
| Are in-flight limits and backpressure enforced? | Yes; confirm latency and blocked states monitored |
| Are `NACK`, `RETURN`, and `UNKNOWN` classified separately? | Yes; never lumped into business failure |
| Is there an outbox/job store for unlosable events? | Durable commits and replay exist |
| Does the consumer ACK strictly **after** processing/commit? | Yes, or a designed durable handoff exists |
| Is the consumer idempotent across redeliveries and publish retries? | Yes, using event ID/business keys |
| Are retries/DLQs and permanent failure paths in place? | Yes; no infinite hot requeue loops |
| Is business completion backed by real evidence? | Status DB, completion events, or correlated replies |
| Do multiple consumer groups have separate completion criteria? | Yes; one publisher confirm never speaks for all |
| Do dashboards cover publisher + consumer + business metrics? | Yes; end-to-end SLOs observed |
| Were confirm timeouts, offline consumers, lost ACKs, and missing bindings tested? | Yes, in an isolated test broker/vhost |
| Do APIs/webhooks avoid reporting completion too early? | Yes, returning `202 Accepted`/pending upon intake |

## 20. Summary

A **publisher confirm ACK** tells you RabbitMQ **confirmed processing a publish attempt under broker and actual target-queue guarantees**. It does not confirm a consumer received it, does not confirm business logic committed, and does not automatically ensure every expected business queue was routed. A **consumer acknowledgement** is a separate signal sent by the consumer to the broker to settle a delivery; a delivery ACK carries business weight only when placed **after durable, contract-compliant processing**.

Therefore, when architecting RabbitMQ with the Java client or Spring AMQP, preserve **three distinct milestones**: **(1) accepted into durable storage/outbox, (2) broker-confirmed with valid routing, (3) business-completed backed by consumer evidence**. Combine publisher confirms/returns, suitable durable or quorum queues, manual ACK/Spring listener ACKs, retries/dead-lettering, idempotency, and completion events/workflow states. This prevents reporting "success" prematurely, handles duplicates safely, and supports truly verifiable end-to-end commitments.

### References

- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): definitions of both ACK types, confirm sequences, durable storage cases.
- [RabbitMQ – Publishers](https://www.rabbitmq.com/docs/publishers): `mandatory`, unroutable messages, publisher confirms, and the publish stage.
- [RabbitMQ – Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection errors, delivery/retry, and reliability mechanisms.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication mechanics, quorum, and message durability.
- [RabbitMQ – Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message/queue TTL after broker acceptance.
- [RabbitMQ – Publisher Confirms Tutorial (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java): enabling and tracking confirms in the Java client.
- [Spring AMQP – RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms, returns, callbacks, and publishing template.
- [Spring AMQP – Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers and ACK modes.

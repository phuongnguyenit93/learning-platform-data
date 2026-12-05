# Publisher Retries and the Risk of Duplicate Messages

## Lesson objectives

In **Spring AMQP**, an application can publish events using **RabbitTemplate** to a **RabbitMQ exchange**, after which the broker routes them to a queue via **bindings**, and a consumer receives them with **@RabbitListener**. When the network fluctuates, the broker is overloaded, or a connection closes, the publisher needs to **retry** to reduce the risk of losing events.

However, retrying introduces a critical issue: **the publisher may not know whether the previous message was already accepted by the broker**. If it resends, the broker can end up holding **two messages representing the exact same business event**.

After this lesson in the **Message Publishing** chapter, you will be able to:

1. Distinguish **synchronous send errors**, **publisher confirms**, **publisher returns**, and **consumer acknowledgements**.
2. Explain lost-confirm scenarios and why retries can create duplicate messages even when the application handles errors sensibly.
3. Understand the scope of **Spring Retry/RetryTemplate** on `RabbitTemplate` and what it does **not** solve on its own.
4. Configure **publisher-confirm-type: correlated**, **publisher-returns**, and **mandatory**; and track publish outcomes using **CorrelationData**.
5. Design **bounded retries, exponential backoff, jitter, an outbox**, and **consumer idempotency**.
6. Distinguish **at-least-once delivery** from **exactly-once business effect**, and verify the system via fault injection, metrics, and logs.

## 1. Why does a publisher need retries?

For example, **Order Service** saves an order successfully and then publishes an **OrderCreated** event for **Notification Service**, **Analytics Service**, and **Audit Service** to process asynchronously.

~~~mermaid
flowchart LR
    O["Order Service<br/>Producer / RabbitTemplate"] -->|"publish OrderCreated"| X{"orders.events<br/>topic exchange"}
    X -->|"binding order.created"| Q[("notification.orders<br/>durable queue")]
    Q --> L["Notification Service<br/>@RabbitListener"]
    L --> E["Send confirmation email"]
~~~

A publisher can fail because:

- The broker is not ready yet, the connection is refused, or the network drops.
- The channel closes during publishing.
- RabbitMQ sends a **publisher nack** because it cannot accept the message.
- The message reaches the exchange, yet **no matching queue** exists to route it to.
- The application does not receive a publisher confirm within the configured wait time.

**Not all of these failures should be retried the same way.** Transient connection errors can recover; wrong exchange names, missing permissions, wrong vhosts, or mismatched routing keys usually require **fixing configuration/topology**, and retrying continuously only adds load.

**Publisher retry** means **resending a publish attempt**. It **differs** from consumer retry when **@RabbitListener** receives a message and a DB/API call fails. Both retry loops can coexist in one system, increasing the chance an event is processed multiple times.

## 2. Three milestones along the delivery path

A **RabbitTemplate.convertAndSend(...)** call returning normally **does not mean** the consumer has processed the event, nor does it necessarily prove the broker durably persisted the message.

| Milestone | Reporting component | Meaning | What is NOT yet proven |
| --- | --- | --- | --- |
| **Send call returns** | RabbitTemplate/client | Client-side send operation completed without throwing a synchronous error | That the broker accepted or routed the message |
| **Publisher confirm ACK** | RabbitMQ broker → publisher | Broker accepted the publish per publisher confirms semantics | That any queue received it (unless returns are checked) or that the consumer finished |
| **Publisher return** | RabbitMQ broker → publisher | A `mandatory` message could not be routed to any matching queue | That it was a consumer error |
| **Consumer ACK** | Consumer → broker | Consumer/container confirmed a queue delivery | That external side effects were never previously applied twice |
| **Business outcome** | Database/external API | Invoice/email/ledger entry was processed under business rules | Confirm and ACK alone do not replace deduplication measures |

These are two independent acknowledgement mechanisms:

~~~text
Producer --basic.publish--> Broker --message delivery--> Consumer
Producer <--publisher ACK--- Broker <--consumer ACK-------- Consumer
            (publish)                           (delivery)
~~~

**Publisher confirm sequence numbers** belong to the publishing channel and correlate confirms. **Consumer delivery tags** belong to the consuming channel and ACK/NACK a delivery. Do not use either number as a durable business event identifier.

### Easily confused states table

| What the publisher observes | Sound interpretation | Action |
| --- | --- | --- |
| Confirm **ACK**, no return | Broker confirmed the publish and no unroutable return occurred with mandatory/returns active | Record **published**; do not yet treat business processing as complete |
| Confirm **ACK** yet **return** arrived | Broker processed the publish but **did not route** it to a queue | Fix topology/routing; do not mark delivered |
| Confirm **NACK** | Broker/framework reports the publish was not confirmed successfully | Record failure/uncertainty per context; retry under control |
| **Confirm wait timeout** | No outcome received before application deadline | **UNKNOWN**: broker may have accepted it and only the confirm was lost |
| **Connection/channel closed** during send | Connection or protocol transport failure occurred | Do not assume whether the broker received the message or not |
| **Return NO_ROUTE** | No destination queue matched bindings with `mandatory` enabled | Check exchange, bindings, routing key, and provisioning |
| Publish to **non-existent exchange** | Broker may close channel with a protocol error; not a normal `NO_ROUTE` return | Fix topology and inspect shutdown/confirm error |

**Important:** the broker can ACK **an unroutable message** after determining there is no destination queue. Therefore, checking only **confirm.isAck()** while ignoring **publisher returns** is insufficient.

## 3. Uncertain failures: the root cause of duplicate messages

Suppose the application publishes **OrderCreated(eventId=e-101)**. The broker receives and stores the message, but the network drops right before the confirm returns to the producer:

~~~mermaid
sequenceDiagram
    participant P as Order Service
    participant B as RabbitMQ
    participant Q as notification.orders
    P->>B: publish eventId=e-101 (attempt 1)
    B->>Q: Enqueue e-101
    B--xP: Publisher confirm ACK lost
    Note over P: Timeout, outcome UNKNOWN
    P->>B: publish eventId=e-101 (attempt 2)
    B->>Q: Enqueue e-101 again
    B-->>P: Publisher confirm ACK
    Note over Q: May contain two messages<br/>with the same eventId=e-101
~~~

**From the producer's perspective**, attempt 1 had no confirm and attempt 2 got an ACK; from the broker's perspective, **both publishes may have succeeded**. RabbitMQ on a standard AMQP 0-9-1 queue does not automatically deduce that two messages sharing `eventId` must be deduplicated.

This differs from **consumer redelivery**:

| Source of duplication | What happens | Is the **redelivered** flag reliable for detecting duplicates? |
| --- | --- | --- |
| **Publisher retry** | Two **`basic.publish`** calls create two message copies for the same event | **No**: the second copy can be delivered for the first time with `redelivered=false` |
| **Consumer crash before ACK** | One message in the queue is redelivered | May show `redelivered=true`, though still not sufficient for all cases |
| **Outbox dispatcher restart** | An outbox row already published before being marked complete is resent | **No**: this is a fresh publish from the broker's view |
| **Multiple queues bound to exchange** | Each queue intentionally receives a copy of the event | Intentional fan-out, not a duplicate within a single business group |

**Operational conclusion:** to achieve at-least-once delivery, producers must often resend messages whose **confirmation is unclear**. This inevitably creates **duplication risk**; consumers must process messages **idempotently**.

## 4. What does RetryTemplate on RabbitTemplate solve?

Spring AMQP supports **RetryTemplate** from Spring Retry to retry **synchronous operations** of `RabbitTemplate` when exceptions occur, especially broker connection failures.

Example flow:

~~~text
RabbitTemplate.convertAndSend(...)
    ├── Synchronous connection error / AmqpException
    │     └── RetryTemplate waits backoff and retries send
    └── Send call throws no synchronous exception
          └── Send call completes
                └── Publisher confirm/return arrives ASYNCHRONOUSLY later
~~~

**Attaching RetryTemplate to RabbitTemplate does not automatically turn publisher confirms into a synchronous call.** A NACK or timeout **after `convertAndSend` returns** does not automatically re-trigger that same `RetryTemplate`. To retry based on publisher confirm results, the application must build its own **asynchronous outcome tracking flow**.

Furthermore, when an error occurs during a synchronous send, the broker's state **can still be uncertain**; retrying after an exception can also create duplicate messages.

### 4.1. Simple Spring Boot retry configuration

Example with **Spring Boot 3.x**, **spring-boot-starter-amqp**, and Boot's auto-configured template:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    template:
      retry:
        enabled: true
        max-attempts: 3
        initial-interval: 500ms
        multiplier: 2.0
        max-interval: 3s
~~~

This configuration illustrates at most **3 total attempts** (initial attempt plus retries) with increasing intervals. This is **template retry for synchronous errors**, not a policy for **confirm timeouts**, **`NO_ROUTE`**, or **consumer exceptions**.

**Do not enable multiple uncoordinated retry layers at once.** If Spring Boot enables template retry while an outer scheduler also retries three times, total publish attempts multiply rapidly. When designing a reliable outbox publisher, pick clearly which layer owns retries and attempt counts.

### 4.2. Java config when a custom RetryTemplate is needed

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.retry.policy.SimpleRetryPolicy;
import org.springframework.retry.support.RetryTemplate;

RetryTemplate retryTemplate = new RetryTemplate();
SimpleRetryPolicy retryPolicy = new SimpleRetryPolicy(3);
ExponentialBackOffPolicy backOff = new ExponentialBackOffPolicy();
backOff.setInitialInterval(500);
backOff.setMultiplier(2.0);
backOff.setMaxInterval(3000);
retryTemplate.setRetryPolicy(retryPolicy);
retryTemplate.setBackOffPolicy(backOff);

rabbitTemplate.setRetryTemplate(retryTemplate);
~~~

This snippet illustrates **configuring an existing `RabbitTemplate` bean**, not a standalone Java application. **SimpleRetryPolicy by default can retry many exception types**; in production systems, restrict the policy to **recoverable transient errors** and avoid retrying schema, serialization, authorization, or bad-topology errors. Use a **RecoveryCallback** or external state tracking to know when synchronous retries are exhausted.

**RetryTemplate is not a transactional outbox**: if the process dies, in-memory pending retries are lost. Events that must be emitted reliably must be persisted to durable storage before handing off to the publishing pipeline.

## 5. Publisher confirms and returns in Spring AMQP

When you need to know whether the broker accepted a publish, enable **correlated publisher confirms**. When you need to know whether a message had a destination queue, enable **publisher returns** and **mandatory**. The two signals complement each other.

### 5.1. Spring Boot configuration

~~~yaml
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
      retry:
        enabled: false   # This example manages retries via outbox + confirms.
~~~

The example uses **guest/guest** only on a local broker; production must use dedicated accounts, secret management, and TLS as needed. Boot property names may differ across Spring Boot branches; check the documentation for your exact version.

**publisher-confirm-type: correlated** lets you attach a **CorrelationData** to each publish. **publisher-returns** and **mandatory** return messages that cannot route to any matching queue. If you forget `mandatory`, an unroutable message can be silently dropped by the broker while the producer only sees **ACK**.

### 5.2. Illustrative exchange, queue, and binding declarations

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersPublishingTopology {

    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue notificationOrdersQueue() {
        return QueueBuilder.durable("notification.orders").build();
    }

    @Bean
    Binding notificationOrdersBinding(Queue notificationOrdersQueue,
                                      TopicExchange ordersExchange) {
        return BindingBuilder.bind(notificationOrdersQueue)
                .to(ordersExchange)
                .with("order.created");
    }
}
~~~

`RabbitAdmin` can auto-declare these beans once a connection opens and the user has permissions. Note that **publisher confirms do not create queues automatically**; binding mistakes can still cause returns. To fan out an event to multiple business domains, declare separate independent queues and bindings.

### 5.3. Per-attempt CorrelationData and stable eventId

Suppose an event was created once with ID **evt-101**, and we may need multiple publish attempts. Distinguish:

| Identifier | Scope | Preserved across retries? |
| --- | --- | --- |
| **eventId** | One **business event** | **Yes, always preserved** |
| **MessageProperties.messageId** | AMQP message metadata | Should equal **eventId** (or another stable ID) |
| **CorrelationData.id** | One specific **publish attempt** | Should **differ per attempt** to track confirms cleanly |
| **attemptNo** | Publish attempt counter | Increments on each new attempt; not event identity |
| **consumer deliveryTag** | One message delivery on a consume channel | Varies; never use as `eventId` |

**Use two IDs for distinct purposes:** `eventId` enables consumer deduplication; `CorrelationData.id` lets the publisher correlate ACK/NACK for each send attempt. Two messages from different publish attempts sharing the same `eventId` **still represent one business event**.

## 6. Java example: publishing with confirms and checking returns

This example uses **Spring AMQP 3.x** with **Spring Boot 3.x**, matching the configuration in Section 5. The code illustrates outcome classification; state updates for retry/outbox are covered later.

### 6.1. Event payload and publish method

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

record OrderCreated(String eventId, String orderId, long totalAmount) {}

@Service
public class ConfirmedOrderPublisher {
    private static final Logger log =
            LoggerFactory.getLogger(ConfirmedOrderPublisher.class);

    private final RabbitTemplate template;
    private final ObjectMapper objectMapper;

    public ConfirmedOrderPublisher(RabbitTemplate template,
                                   ObjectMapper objectMapper) {
        this.template = template;
        this.objectMapper = objectMapper;
    }

    public void publish(OrderCreated event, int attemptNo)
            throws JsonProcessingException {

        // eventId was created and persisted before the first publish.
        // On retry, pass the exact same event without minting a new eventId.
        String json = objectMapper.writeValueAsString(event);
        MessageProperties properties = new MessageProperties();
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setContentEncoding(StandardCharsets.UTF_8.name());
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        properties.setMessageId(event.eventId());
        properties.setHeader("eventType", "order.created");
        properties.setHeader("schemaVersion", 1);

        Message message = new Message(
                json.getBytes(StandardCharsets.UTF_8), properties);

        // A DIFFERENT correlation id for each send attempt.
        String attemptId = event.eventId() + ":" + attemptNo;
        CorrelationData correlation = new CorrelationData(attemptId);

        try {
            template.send("orders.events", "order.created",
                          message, correlation);
        } catch (RuntimeException sendError) {
            log.warn("Publish failed synchronously eventId={} attempt={}",
                    event.eventId(), attemptNo, sendError);
            // Record uncertain outcome and enqueue for durable retry.
            // Do not assume the broker never received the message.
            throw sendError;
        }

        correlation.getFuture().whenComplete((confirm, error) -> {
            if (error != null) {
                log.warn("Confirm future failed eventId={} attempt={}",
                        event.eventId(), attemptNo, error);
                // UNKNOWN -> update outbox and schedule controlled retry.
                return;
            }

            if (confirm == null || !confirm.isAck()) {
                log.warn("Publish not confirmed eventId={} attempt={} reason={}",
                        event.eventId(), attemptNo,
                        confirm == null ? "no confirm" : confirm.getReason());
                // NACK/UNKNOWN -> apply appropriate handling policy.
                return;
            }

            if (correlation.getReturned() != null) {
                log.error("Unroutable eventId={} attempt={} reply={}",
                        event.eventId(), attemptNo,
                        correlation.getReturned().getReplyText());
                // ROUTING_ERROR -> inspect bindings/topology; do not mark sent.
                return;
            }

            log.info("Broker confirmed eventId={} attempt={}",
                    event.eventId(), attemptNo);
            // CONFIRMED_ROUTED -> mark outbox sent for eventId + attempt.
        });
    }
}
~~~

**Code walkthrough:**

1. **MessageProperties.messageId** keeps the same `eventId` across all attempts; the JSON body also carries `eventId`.
2. Each attempt creates its own **CorrelationData**; **getFuture()** is a **CompletableFuture** holding the confirm result.
3. **confirm.isAck()** only confirms that the broker accepted the publish, not that any consumer processed it successfully.
4. **correlation.getReturned()** reveals whether the message was returned when **mandatory** and **publisher-returns** are enabled. Spring AMQP ensures correlated return data is populated before the future completes with an ACK in standard supported flows.
5. On a synchronous error, future error, or wait timeout, you cannot automatically conclude the message was lost; record **UNKNOWN** and handle retries.
6. The callback branches here only **log + describe the action** without implementing persistence or retry scheduling; do not treat this standalone snippet as a complete production outbox publisher.

**Never call `Thread.sleep` or retry directly inside a confirm callback.** Update state and hand rescheduling to a worker/scheduler with backoff, deadlines, and attempt caps. Relying solely on in-memory callbacks is insufficient if callbacks stall or the app crashes.

### 6.2. Timing out on the confirm future is not proof of message loss

When you must wait synchronously for a confirm (typically suitable for demos or low-traffic flows):

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

try {
    var confirm = correlation.getFuture().get(5, TimeUnit.SECONDS);
    if (confirm.isAck() && correlation.getReturned() == null) {
        // Confirmed and no return observed per configuration.
    }
} catch (TimeoutException ex) {
    // UNKNOWN: do not assume the broker did not receive the message.
    // Persist status and let the retry scheduler handle it.
}
~~~

This snippet illustrates working with the **correlation** created in Section 6.1. **The 5-second timeout is an application deadline**, not a guarantee from RabbitMQ to return a confirm within 5 seconds. Persistent messages may confirm after delays due to disk fsync, replication, or broker load. Under high throughput, do not block a thread per message; prefer asynchronous callback/future handling and cap in-flight messages.

### 6.3. Shared callbacks vs per-message futures

Spring also allows configuring **RabbitTemplate.ConfirmCallback** and **ReturnsCallback**:

~~~java
template.setConfirmCallback((correlation, ack, cause) -> {
    String id = correlation == null ? "unknown" : correlation.getId();
    log.info("Publish confirm attemptId={} ack={} cause={}", id, ack, cause);
});

template.setReturnsCallback(returned ->
        log.warn("Returned message exchange={} key={} reason={}",
                returned.getExchange(),
                returned.getRoutingKey(),
                returned.getReplyText()));
~~~

Only **one** callback of each kind can be registered per `RabbitTemplate`, so individual requests must never call these setters. Section 6.1 used **CorrelationData.getFuture()** instead of a shared per-message confirm callback; you can use shared callbacks for telemetry, provided you avoid updating business state twice.

## 7. Designing retries right: classify errors before resending

Retry logic should answer three questions: **is it worth retrying**, **when to retry**, and **when to stop**.

| Error category | Examples | Recommended decision |
| --- | --- | --- |
| **Transient** | Broker restart, network drop, connection refused, temporary resource alarm | Retry with backoff + jitter, bounded attempts |
| **UNKNOWN** | Lost confirm/timeout, channel died after writing publish | Retry due to risk of event loss, **accepting duplicate risk** |
| **Routing/configuration** | `NO_ROUTE`, wrong exchange, missing binding | Alert/fix topology; retry only after fixing the condition |
| **Permanent application error** | JSON serialization bug, invalid payload, rejected credentials | Do not retry indefinitely; fix data/code/permissions |
| **Business expiration** | Event no longer valid past deadline | Mark for manual review or cancel per clear business policy |
| **Max attempts exceeded** | Retries still yield no clear outcome | Keep durable error state, alert, and support operator replay |

### 7.1. Exponential backoff + jitter

Illustrative policy:

~~~text
Attempt 1: send immediately
Attempt 2: after ~0.5 seconds
Attempt 3: after ~1 second
Attempt 4: after ~2 seconds
Attempt 5: after ~4 seconds
... cap wait at 30 seconds, add ±20% jitter
After N attempts: flag for operational intervention
~~~

**Backoff** reduces pressure on a recovering broker. **Jitter** prevents multiple instances from retrying in lockstep after a shared outage. These intervals are examples, not defaults in Spring AMQP or RabbitMQ.

Do not retry every exception under the same policy: if an exchange does not exist, three rapid retries will not declare it. Also avoid overly short deadlines that trigger duplicate publishes merely because the broker confirmed slightly slowly.

### 7.2. One event, multiple attempts

~~~text
eventId = evt-101  (IMMUTABLE)
  ├── attemptNo=1, attemptId=evt-101:1, result=UNKNOWN
  ├── attemptNo=2, attemptId=evt-101:2, result=NACK/UNKNOWN
  └── attemptNo=3, attemptId=evt-101:3, result=ACK_NO_RETURN
~~~

**Attempt count is dispatcher metadata**, not part of the event's identity. In many systems, the event body should stay **byte-for-byte identical** across all attempts for easier debugging and signature/contract verification. If you need to record `attemptNo`, prefer publisher metadata over mutating business payload content.

### 7.3. Avoid stacked retries across layers

Never let three layers independently retry the same event:

~~~text
HTTP request retry
  └── Service method @Retryable
        └── RabbitTemplate RetryTemplate
              └── Outbox scheduler retry
~~~

If each layer tries three times, one request can multiply publish calls far beyond expectations. Designate **one layer responsible for event state**, while keeping other layers strictly bounded or disabled.

For events requiring guarantees, a **DB outbox + dispatcher** is usually the right place to own retries across restarts. The HTTP request can return `orderId` and status **ACCEPTED/PENDING** once the order/outbox DB transaction commits, without waiting for consumers to finish.

## 8. Transactional outbox: never losing publish responsibility on crashes

Without an outbox, you have two separate operations:

~~~text
1. INSERT order → COMMIT DB
2. RabbitTemplate.convertAndSend(OrderCreated)
~~~

If the application crashes **between step 1 and step 2**, the order exists with no event. If you reverse the order and publish succeeds before a DB rollback, consumers may receive an event for a non-existent order.

**Transactional outbox** persists both the business change and the pending event record within **the same database transaction**:

~~~mermaid
flowchart LR
    API["POST /orders"] --> TX["DB transaction<br/>INSERT orders + INSERT outbox"]
    TX --> DB[("Database")]
    DB --> W["Outbox dispatcher<br/>claim + publish + wait confirm"]
    W --> B{"RabbitMQ"}
    B --> Q[("notification.orders")]
    Q --> C["Idempotent consumer"]
    B -.->|"ACK/RETURN/NACK"| W
    W -.->|"status + retryAt"| DB
~~~

### 8.1. Suggested outbox table

PostgreSQL example:

~~~sql
CREATE TABLE outbox_events (
    event_id           UUID PRIMARY KEY,
    event_type         VARCHAR(120) NOT NULL,
    routing_key        VARCHAR(150) NOT NULL,
    payload_json       JSONB NOT NULL,
    status             VARCHAR(30) NOT NULL DEFAULT 'PENDING',
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    next_attempt_at    TIMESTAMPTZ,
    locked_until       TIMESTAMPTZ,
    last_error         TEXT,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at       TIMESTAMPTZ
);
~~~

**event_id** must be generated **once** inside the business-creation transaction. **payload_json** is the event snapshot to publish; if the producer re-reads live tables and builds a different payload on each retry, multiple publishes of the same `eventId` may no longer carry the same meaning.

### 8.2. Single transaction for order and outbox

~~~java
@Transactional
public UUID createOrder(CreateOrderRequest request) {
    Order order = orderRepository.save(Order.create(request));
    UUID eventId = UUID.randomUUID();

    OrderCreated payload = new OrderCreated(
            eventId.toString(), order.getId().toString(), order.getTotal());

    outboxRepository.save(OutboxEvent.pending(
            eventId, "order.created", "order.created", payload));

    return order.getId();
}
~~~

This code is **business-oriented pseudocode**: `Order`, `CreateOrderRequest`, `outboxRepository`, and `OutboxEvent.pending` must be implemented by your application. What must be verified is that **both saves share the exact same DB transaction**. If the outbox lives in a separate database, that transaction no longer guarantees atomicity without additional design.

### 8.3. Dispatcher must track state and handle concurrency

A periodic worker performs:

1. Select due **PENDING/RETRY_DUE** rows and lock/claim them so multiple instances do not process the same row simultaneously (e.g., **`FOR UPDATE SKIP LOCKED`** or a timed lease).
2. Create a new attempt preserving the stored **`eventId`** and payload; record **`attemptNo`/`attemptId`**.
3. Publish with `RabbitTemplate` and **`CorrelationData`**; await outcome asynchronously without holding a DB transaction open while waiting on the broker.
4. On **ACK with no return**, update **`PUBLISHED`** for that matching `eventId`/`attempt` along with timestamp.
5. On **NACK, transient error, or UNKNOWN**, record the reason and **`next_attempt_at`**. On **`NO_ROUTE`**, transition to **`ROUTING_ERROR`** or trigger an appropriate alert.
6. When retries are exhausted, transition to **`NEEDS_ATTENTION`** rather than deleting the event, allowing operators to inspect and replay safely.

**Never hold DB row locks open across the wait for broker confirms**: waiting on the broker can be slow and cause lock contention. Use short claim/lease updates to acquire work, then update outcomes conditioned on **`eventId + attemptId + current status`**.

Example dispatcher crash scenario:

~~~text
T0  Outbox evt-101: PENDING
T1  Worker A claims evt-101, sends attempt 1
T2  Broker persists event
T3  Worker A crashes before updating PUBLISHED
T4  Lease expires; Worker B claims and sends attempt 2 (same eventId)
T5  Broker may contain 2 copies of evt-101
~~~

**An outbox prevents losing events between the DB and broker, yet by itself does not achieve exactly-once publishing.** Consumer idempotency is still required to handle duplicate events.

### 8.4. Race between a late confirm and a retry

A confirm ACK for attempt 1 can arrive **after** the dispatcher has already sent attempt 2. If callback 1 overwrites state without checking the active attempt, outbox history becomes confusing or retries get mishandled.

Your design should include **`attemptId`**, **`version`**, or a **fencing token**; state updates should match the attempt condition, and a confirmed **`PUBLISHED`** status should be treated as final for the event (unless an operator explicitly triggers a replay policy).

**Once an attempt is ACKed and routed successfully**, pending future retries not yet started should be cancelled. However, cancelling future retries **cannot delete a copy already published** by another in-flight attempt.

## 9. Consumer idempotency: limiting business side effects to once

Suppose Notification Service receives two copies of **OrderCreated(eventId=evt-101)**. If the consumer sends two emails, the customer gets duplicate notifications. To cap the effect at once, the consumer uses the **fixed `eventId`** and persists processed state.

### 9.1. PostgreSQL transaction example

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Within the same transaction as the business data update:

~~~java
@Transactional
public void handle(OrderCreated event) {
    int inserted = jdbcTemplate.update(
        """
        INSERT INTO processed_events (consumer_name, event_id)
        VALUES (?, ?)
        ON CONFLICT DO NOTHING
        """,
        "notification-service",
        UUID.fromString(event.eventId()));

    if (inserted == 0) {
        return; // This event was already processed by this consumer.
    }

    notificationRepository.createPendingNotification(
            event.eventId(), event.orderId());
}
~~~

This is an **illustrative snippet**: `notificationRepository` is defined by your application. Inserting into `processed_events` and creating the notification record **must share the same transaction**; otherwise a mid-flight failure could mark the event processed while the business work never committed.

**For external side effects outside the DB**, such as calling an email or payment provider, a DB transaction alone cannot guarantee the external API executes once. A safer pattern is writing a **`notification_outbox`** or job row keyed uniquely by `eventId`, then using provider-supported idempotency keys or dedicated status/reconciliation logic.

### 9.2. Why redelivered does not solve publisher-side duplicates

A duplicate produced by **publisher retry** is **a brand-new publish**. When RabbitMQ delivers that copy for the first time, **`redelivered=false`** is completely normal. Thus consumers cannot rely on **`MessageProperties.isRedelivered()`** to skip duplicates.

Likewise, **`CorrelationData.id`** on the producer and **`deliveryTag`** on the consumer are not business keys. Only a stable ID such as **`eventId`** paired with a **unique constraint** or equivalent idempotency mechanism limits duplicate effects.

### 9.3. Idempotency per consumer group

If Analytics, Audit, and Notification each have their own queue, **all three must process event e-101**. Therefore **`processed_events`** should use a composite key **`consumer_name + event_id`**, or each service should keep its own idempotency table.

Do not enforce a **system-wide unique `event_id`** shared across services if doing so lets Analytics process first and accidentally block Notification from handling the same event.

## 10. How can "exactly once" be misunderstood?

**RabbitMQ AMQP queues + publisher confirms + consumer ACKs** build a reliable transport, not an atomic transaction spanning **database → RabbitMQ → email/payment API**.

| Goal | What the system can do | Limitation |
| --- | --- | --- |
| **At-most-once** | Try sending once; do not retry on uncertainty | Events may be lost |
| **At-least-once** | Persist events and retry when unconfirmed; consumers use ACK/retry | Messages may be republished, redelivered, or reprocessed |
| **Exactly-once business effect** | Idempotent business design, unique constraints, provider idempotency keys, reconciliation | A **property of the entire business workflow**, not a single RabbitMQ flag |

**Publisher confirms** answer "did the broker accept the publish in confirm terms?". **Consumer ACK** answers "did the consumer/container confirm this delivery?". **Idempotency** answers "if the same event arrives twice, are business side effects applied only once?".

For actions like sending emails, charging payments, granting access, or deducting inventory, define **exactly-once effect** precisely: is it one database row, one charge applied by the payment provider, or one email seen by the user? None of those can be concluded solely because a message was ACKed.

## 11. Publisher observability and alerting

A reliable publishing service needs metrics for **both events and attempts**:

| Metric/log | Tracks | Meaning |
| --- | --- | --- |
| **publish_attempt_total** | Actual send invocations | Rises due to retries or traffic growth |
| **publisher_confirm_ack_total** | Broker ACKs per attempt | Not the count of unique business events |
| **publisher_confirm_nack_total** | Broker/framework NACKs | Requires investigating broker, channels, and connections |
| **publisher_return_total** | Unroutable messages with mandatory | Check topology/bindings/routing |
| **publish_unknown_total** | Timeouts or disconnects before a clear result | High duplicate-risk bucket |
| **outbox_pending_count** | Events needing publish or awaiting retry | Unfinished publishing backlog |
| **outbox_oldest_age_seconds** | Age of oldest unpublished event | Measures true business lag |
| **duplicate_event_total** | Consumer skips an already-processed `eventId` | Reflects retries, redeliveries, or outbox replays |
| **consumer_business_failure_total** | Business side effect failures | Cannot be inferred from publisher confirms |

Minimum logs should include **`eventId`**, **`attemptId`**, **`routingKey`**, **`exchange`**, **`confirm status`**, **`return reason`**, **`attemptNo`**, **`nextRetryAt`**, and workflow **`correlationId`**. Do not log full payloads containing sensitive information.

### Do not treat publisher ACK as proof an email was sent

For example, Order Service receives a confirm ACK while Notification Service is offline. The message may sit in **`notification.orders`** with zero emails sent. When APIs return status, distinguish **ORDER_CREATED**, **EVENT_PUBLISHED**, and **NOTIFICATION_SENT** if the business tracks each stage.

**Queue backlog, unacked messages, retries/DLQ, and consumer processing times** must be monitored alongside publisher metrics. Watching only confirm ACKs tells you nothing about consumer bottlenecks or business failures.

## 12. Testing failure scenarios and duplicates

Set up a local/test environment with the topology from Section 5 and a test consumer writing `eventId` into `processed_events`. Tests should assert both **message counts** and **unique business effects**.

### Scenario A — Normal publish

1. Publish **evt-101** while broker and queue are healthy.
2. Observe **confirm ACK** and no return.
3. Verify the listener receives it and the business transaction completes.
4. Expected result: one `eventId` processed once per consumer group.

### Scenario B — Wrong routing key

1. Publish to **orders.events** with key **order.unknown** when only binding **order.created** exists.
2. Enable mandatory + publisher returns as in Section 5.
3. Observe **return `NO_ROUTE`**; publisher confirm ACK may still arrive.
4. Do not mark the outbox row published; fix the binding or classify as a routing error.

### Scenario C — Temporary broker outage

1. Stop RabbitMQ before publishing.
2. Invoke send and observe connection exceptions and retry policy.
3. Restart the broker and let the dispatcher resend from the outbox.
4. Verify `eventId` stays unchanged; the publisher does not create a new business event on every retry.

### Scenario D — Confirm lost after broker accepts message

1. Use a fault-injection tool/network proxy or an integration test capable of severing the confirm return path at the exact right moment. Randomly killing the broker **does not guarantee** reproducing this exact race.
2. Have the broker receive eventId **evt-201**, then prevent the producer from **receiving the confirm**.
3. Observe the publisher record **UNKNOWN** and schedule a retry.
4. Publish attempt 2 with **the same `eventId`**; verify the queue can hold two messages.
5. Verify the consumer's unique constraint guarantees only **one DB side effect** executes.

### Scenario E — Consumer crash before ACK

1. Consumer commits to DB, then stops before sending ACK to the broker.
2. After the listener reconnects, the message may be redelivered.
3. Check `processed_events` to skip duplicate work and ACK properly after confirming a safe duplicate.
4. Distinguish this redelivery from a new message produced by publisher retry.

### Scenario F — Outbox dispatcher crash after publish

1. Worker claims outbox row, publishes, and broker ACKs.
2. Crash the worker **before updating `PUBLISHED`**.
3. Lease expires; another worker reads the same event and resends.
4. Verify **stable `eventId`, new `attemptId`, idempotent consumer**, and recorded duplicate metrics.

## 13. Common implementation mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Treating **`convertAndSend` without exception** as delivered | Loses unrouted messages or async broker errors | Enable confirms + returns + mandatory and handle results |
| Treating **confirm ACK** as consumer completion | Wrong business status | Track consumer outcomes separately |
| Treating **confirm timeout** as "broker never got it" | Resending creates duplicate messages | Record `UNKNOWN` and retry with stable `eventId` |
| **Generating a new UUID on every retry** | Consumer cannot recognize the same event | Generate `eventId` before first send and persist in outbox |
| Using confirm **`correlationId`** as default `eventId` | `CorrelationData` should vary per attempt | Separate `eventId` and `attemptId` |
| Immediately retrying **`NO_ROUTE`** errors | Adds load while topology remains broken | Stop/alert/fix bindings before replaying |
| Enabling **`RetryTemplate` + `@Retryable` + scheduler** together | Uncontrolled publish amplification | Have one layer own retries and track attempts |
| Unbounded retries with no jitter | Retry storm when broker recovers | Backoff, jitter, attempt caps, and retry budgets |
| Marking outbox **`PUBLISHED`** before confirm | Risks losing events if broker rejected/missed them | Mark only after matching confirmation conditions |
| Marking outbox complete on ACK even when returned | Silently drops unroutable messages | Check ACK **and** no return |
| Relying solely on **`redelivered`** | Fails to detect duplicate publishes | Idempotency by `eventId` |
| Recording processed `eventId` **outside the business transaction** | Can mark done while business work failed | Combine dedupe and DB side effect in one transaction |
| Sending email inside a DB transaction assuming atomicity | Email sent even if DB rolls back/crashes | Use notification outbox, provider idempotency, or reconciliation |
| Holding DB row locks while waiting for RabbitMQ confirm | Lock contention, lower throughput | Short lease/claim, conditional update by attempt |

## 14. Practice exercises

### Exercise 1 — Trace the lost-confirm race

Draw the timeline **publish → broker enqueue → confirm lost → retry → broker enqueue #2**. Explain why both messages can have **`redelivered=false`**, and identify which ID must remain unchanged.

### Exercise 2 — CorrelationData and NO_ROUTE

Using Section 5's config, publish 10 valid events, then try an unbound routing key. In **`CorrelationData`**'s future, inspect **`confirm.isAck()`** and **`getReturned()`**. Document when the publisher may mark the status as routed.

### Exercise 3 — Synchronous retry vs retry after confirm

Enable **`spring.rabbitmq.template.retry.enabled`** in a test environment. Stop the broker before sending and observe connection-error retries. Next, test the broker accepting a publish while the confirm times out; explain why `RetryTemplate` attached to `RabbitTemplate` **does not automatically retry after a confirm timeout**.

### Exercise 4 — Build an outbox table and dispatcher

Create the outbox table per Section 8, saving Order and event in one DB transaction. Build a dispatcher with **claim/lease**, **`next_attempt_at`**, **`maxAttempts`**, **`attemptId`**, and states **`PENDING`/`IN_FLIGHT`/`PUBLISHED`/`ROUTING_ERROR`/`NEEDS_ATTENTION`**. Verify worker restarts drop no events.

### Exercise 5 — Consumer deduplication

Create **`processed_events(consumer_name, event_id)`** with a unique constraint. Publish the same `eventId` twice using two distinct `CorrelationData`s. Verify the listener receives two messages while the DB holds only one effective business record.

### Exercise 6 — Reviewing retry storms

Simulate 20 producer instances losing connectivity simultaneously for 30 seconds. Design backoff + jitter and an in-flight limit. Explain how to use **`outbox_oldest_age_seconds`**, **`publish_unknown_total`**, and **`publisher_return_total`** to spot data-loss risks or broken routing.

### Self-assessment questions

1. Does a publisher confirm ACK prove the consumer processed the message?
2. Why can ACK still be `true` for an **unroutable** message?
3. What failure prevents the publisher from knowing whether the broker received the message before timing out?
4. Does `RabbitTemplate`'s `RetryTemplate` automatically retry after a confirm future completes with a NACK?
5. Why must **`eventId` stay constant** across attempts while `CorrelationData.id` represents each attempt?
6. Which gap between database and broker does a transactional outbox close, and why can an outbox still produce duplicates?
7. Does **`redelivered=false`** prove the consumer has never processed that `eventId` before?
8. Why should `eventId` in `processed_events` normally be paired with **`consumer_name`**?
9. How should retries handle **`NO_ROUTE`** or missing publish permissions?
10. What should happen when the producer receives a late confirm ACK after the scheduler has already launched a retry?

## 15. Official references

- [Spring AMQP 3.2 — AmqpTemplate: Retry, Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/3.2/amqp/template.html): `RetryTemplate`, asynchronous confirms, `CorrelationData` futures, and returned messages.
- [Spring AMQP 3.2 — Sending Messages](https://docs.spring.io/spring-amqp/reference/3.2/amqp/sending-messages.html): `RabbitTemplate.send`/`convertAndSend`, `CorrelationData`, and publish callbacks.
- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): `AmqpException` and retry options.
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): `spring.rabbitmq.template.retry` and publisher confirm/return properties.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publish confirmations, `basic.return`/ACK, network failure scenarios, and persistence.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): retransmitting unconfirmed messages, duplication risk, and consumer idempotency.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): producer connections, confirm handling, and data-safe design.

---

**Key takeaway:** **Publisher retries reduce the risk of losing events but can introduce duplicate messages**, especially when the broker accepted a publish whose confirm was lost. **`RabbitTemplate` `RetryTemplate`** helps retry synchronous errors; **publisher confirms + mandatory returns** tell you how far the broker accepted and routed a message, though outcomes can still be **`UNKNOWN`** on network failures. For reliable asynchronous processing, **preserve `eventId` across every attempt, manage bounded retries with an outbox, track each attempt, and implement consumer idempotency**. You cannot infer an exactly-once business effect from publisher confirms and consumer ACKs alone.

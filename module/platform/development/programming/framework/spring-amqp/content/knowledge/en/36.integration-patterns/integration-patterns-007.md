# Retry Queues, DLQs, and Failed-Message Handling Zones

In a Spring AMQP system, messages can fail due to **transient network glitches, overloaded databases, partner APIs returning 503, malformed schemas, or business constraints that will never hold**. If every exception triggers `basicNack(requeue=true)` immediately, consumers can spin endlessly on a bad message and starve valid ones. Conversely, if every error is dropped, critical business events can be lost.

A solid operational design separates three zones:

- **Retry queue**: a waiting zone for *recoverable* errors, with a **delay duration**, **attempt limit**, and observability.
- **Dead-letter queue (DLQ)**: a queue receiving messages dead-lettered by the **broker** upon reject-without-requeue, TTL expiration, length overflow, or exceeding delivery limits on quorum queues.
- **Parking lot / quarantine**: a **terminal isolation zone** where operators triage, fix root causes, preserve evidence, and decide whether to replay messages.

These three zones do not always have to be three separate queues in every architecture. A DLQ can double as a parking lot, yet **retry queues, DLQs, and parking lots serve distinct purposes, retention periods, access controls, and workflows**. You must clearly define what retries automatically and what requires human intervention.

This lesson belongs to the **Integration Patterns** chapter of the **SPRING_AMQP** module. We use `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, ACK/NACK, Spring Retry, dead-lettering, transactions, and observability to build a reliable asynchronous processing flow.

> **Principle:** *Retry is not a data-durability strategy.* Only retry when an error has a reasonable chance of clearing; never ACK before business work or moving the message to a safe zone is confirmed; every redelivery path must tolerate duplicates.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Classify failures into **transient**, **permanent**, **unknown**, and **infrastructure** instead of retrying every exception blindly.
2. Distinguish **in-listener retry** (Spring Retry) from **broker-side retry** (TTL + dead-letter exchange).
3. Design a `work queue → retry queue → work queue` topology plus a separate path to a **parking lot**.
4. Explain precisely when the broker dead-letters messages and what `x-death`, `reason`, `count`, `x-delivery-count`, and `retry_count` mean.
5. Write Java config for exchanges/queues/bindings, an exception-classifying listener, and a publisher moving failed messages to parking with publisher confirms.
6. Prevent infinite retry loops, bound wait times/backoff, and handle failures when parking publishing itself fails.
7. Compare TTL-based retries against **RabbitMQ 4.3+** native delayed retries on quorum queues and understand DLX safety limits.
8. Establish triage, remediation, controlled replay, audit trails, and idempotency workflows.
9. Design metrics, alerts, and integration tests covering happy paths, transient failures, poison messages, DLQs, and replays.

## 2. Retry Does Not Mean Requeue, and a DLQ Does Not Fix Bugs Automatically

A delivery in RabbitMQ AMQP 0-9-1 has several key outcomes:

| Outcome | Broker reaction | Purpose |
| --- | --- | --- |
| `basicAck` | Removes the processed delivery from the work queue. | Business processing succeeded or safely handed off to a new destination. |
| `basicNack(requeue=true)` | Places the message back on the queue for redelivery; usually **with zero delay** by default. | Very brief transient recovery, though risks hot loops. |
| `basicNack(requeue=false)` or `basicReject(requeue=false)` | Rejects; if the queue has a DLX, the broker dead-letters it; otherwise the message may be dropped. | Routes the message onto a configured error path. |
| Message TTL expires | Broker dead-letters per the **holding queue's** DLX if configured. | Ends the retry wait inside a delay queue. |
| Quorum queue exceeds `delivery-limit` | Broker drops or dead-letters per DLX. | Halts poison messages from redelivering too many times. |

**Avoid this misconception:** `basicNack(requeue=true)` does not route a message to a DLQ; it asks to redeliver on the same queue. **A DLQ is not an automatic "retry after 30 seconds" feature.** Delay requires designing a TTL queue, delayed exchange, native delayed retry, or external scheduler.

With `@RabbitListener` using `AcknowledgeMode.AUTO`, you usually do not call `basicAck` yourself:

- Method **returns normally** → container ACKs the delivery per config.
- Method **throws an exception** → container/error handler decides requeue vs. reject.
- Throwing `AmqpRejectAndDontRequeueException` → rejects without requeuing, regardless of `defaultRequeueRejected`.
- Throwing `ImmediateRequeueAmqpException` → forces immediate requeue regardless of `defaultRequeueRejected`; very easy to hot-loop if misused.

### Classify Exceptions Before Deciding

| Error category | Examples | Immediate retry? | Delayed retry? | Parking / quarantine? |
| --- | --- | --- | --- | --- |
| **Transient** | HTTP 429/503, flaky DB connection, lock timeout | Only a tiny count if appropriate | **Yes**, bounded backoff | After retry budget exhausts |
| **Permanent – data** | Malformed JSON, unsupported schema, missing required fields | No | No | **Yes**, preserve evidence |
| **Permanent – business** | Invariant violation, invalid ID, unsupported currency | No | Usually no | Yes, or handle per domain rules |
| **Infrastructure / config** | Missing exchange, wrong credentials, unbound DLX | Hot-retrying won't solve it | Can defer briefly after alerting | Needs config intervention |
| **Unknown** | Unclassified exception, new code bug | Never infinitely | A small budget if appropriate | **Yes**, plus alert |
| **Duplicate event** | Event already committed, ACK was lost | No need to re-run business logic | Not needed | No; handle idempotently then ACK |

**Never retry just because an exception occurred:** ask whether another attempt has a rational chance of succeeding, what total retry cost is acceptable, and where the stopping point lies.

## 3. Architectural Overview

A clean illustrative approach is **single-level TTL delay retry** paired with **explicit application publishing to parking**:

```mermaid
flowchart LR
    PRODUCER["RabbitTemplate producer"] --> WORKX["orders.work.x"]
    WORKX --> WORKQ["orders.work.q"]
    WORKQ --> CONSUMER["@RabbitListener"]
    CONSUMER -- "Success" --> ACK["ACK"]
    CONSUMER -- "Transient: reject without requeue" --> RETRYX["orders.retry.x<br/>work DLX"]
    RETRYX --> RETRYQ["orders.retry.30s.q<br/>TTL = 30 seconds"]
    RETRYQ -- "TTL expired, dead-letter" --> WORKX
    CONSUMER -- "Permanent / retry exhausted" --> PARKX["orders.parking.x"]
    PARKX --> PARKQ["orders.parking.q<br/>quarantine"]
    PARKQ --> OPS["Investigate / fix / manual replay"]
    OPS -. "Controlled replay" .-> WORKX
```

**Reading the diagram by responsibility:**

1. Producer publishes **business events** only to `orders.work.x` with the proper routing key.
2. Listener ACKs on success.
3. On transient errors with remaining retry budget, the listener **rejects without requeuing**; the broker dead-letters from the work queue into the retry exchange and retry queue.
4. The retry queue has **no business consumer**. When TTL expires, the broker dead-letters the message back to the work exchange.
5. The listener receives the event again, inspects retry history, and decides whether to process, wait again, or move to **parking**.
6. On permanent errors or exhausted retries, the application publishes the message **to the parking exchange**, waits for safe publish confirmation, and then **returns normally to ACK the original delivery**.
7. No automatic path leads from the parking queue back to the work queue. Replays happen only through a controlled procedure.

**Key distinction:** the work → retry and retry → work hops use **broker dead-lettering**; the work → parking hop in this pattern uses **application republishing**. Because a queue only has one primary DLX configuration, a single `x-dead-letter-exchange` on the work queue cannot automatically pick two distinct routes by exception type; you need application logic or a different topology.

### 3.1 Retry Queue, DLQ, and Parking Lot: Distinct Purposes

| Zone | Who moves messages in? | Returns to work automatically? | Retention and handler |
| --- | --- | --- | --- |
| **Retry / delay queue** | Broker DLX or producer/recoverer | **Yes**, when delay expires or schedule arrives | Short; automated, bounded |
| **DLQ** | Broker on dead-lettering | **Not by default** | Policy-based; investigated by app/operator |
| **Parking lot** | App after classification, or operator | **No** | Longer; tracked with case/audit state and approved replay |
| **Error database / table** | Recovery service or error handler | No | Traceability, reporting, manual actions |
| **Error stream** | App producer/consumer or broker | Varies | Independent retention/replay, usually without queue ACK semantics |

A DLQ can serve as a parking lot only if it genuinely has governance workflows, retention, access controls, and replay tooling; **renaming a queue does not create an error-handling process**.

## 4. When Does Dead-Lettering Actually Occur?

RabbitMQ dead-letters a message when:

1. A consumer sends `basic.reject`/`basic.nack` with `requeue=false`.
2. The message's **message TTL** expires in the queue.
3. The queue exceeds its max length and drops messages per overflow policy.
4. A quorum queue exceeds its configured delivery limit.

**Queue expiration (TTL on the queue itself)** is not equivalent to message TTL: when a queue expires and is deleted, its messages are **not dead-lettered** the way individual expired messages are.

A DLX is **just a normal exchange**. The queue must configure the DLX, and the target exchange and binding must exist. If the DLX or target queue is missing, dead letters can be dropped depending on queue type and strategy. Never assume a queue named `*.dlq` is safe without testing the routing path.

### 4.1 Policies vs. x-arguments

There are two ways to attach DLX/TTL settings to a queue:

- **Queue arguments**: `x-dead-letter-exchange`, `x-dead-letter-routing-key`, `x-message-ttl`, or via Spring `QueueBuilder`.
- **RabbitMQ policies**: broker applies DLX/TTL to groups of queues matching a regex and policy priority.

RabbitMQ recommends **policies** for DLX in operations because you can update them without deleting or redeclaring queues. Hardcoded application arguments cannot be changed once a queue exists and can take precedence over policies. This lesson uses `QueueBuilder` for clarity; in production consider provisioning via policies/IaC.

### 4.2 When Message TTL Expires

Use **queue-level message TTL**, e.g., `x-message-ttl=30000` (30 seconds)—avoid confusing it with `x-expires` (TTL of the **queue itself**).

- Messages remain in the retry queue for at least the TTL period before becoming eligible for dead-lettering.
- Expired messages are generally removed/dead-lettered only when reaching the **head of the queue** or via TTL sweep events; do not expect millisecond-exact timers.
- Mixing varying per-message TTLs on one queue risks **head-of-line blocking**: an already expired message sitting behind an unexpired one can wait far longer.
- When dead-lettered due to TTL, RabbitMQ records reason `expired` in the death history.

**Recommendation for TTL retries:** use a dedicated delay queue per delay tier with a fixed queue-level TTL, or use a broker-supported delayed delivery feature.

## 5. Declaring Topology with Spring AMQP

Examples target **Spring Boot 3.5 / Spring AMQP 3.2**, RabbitMQ 4.2, JDK 17+. Use `spring-boot-starter-amqp` for `RabbitTemplate`, `@RabbitListener`, `RabbitAdmin`, and Boot-managed connections.

### 5.1 Exchanges and Queues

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
public class RetryTopology {

    public static final String WORK_X = "orders.work.x";
    public static final String WORK_KEY = "orders.created";
    public static final String WORK_Q = "orders.work.q";

    public static final String RETRY_X = "orders.retry.x";
    public static final String RETRY_KEY = "wait.30s";
    public static final String RETRY_Q = "orders.retry.30s.q";

    public static final String PARK_X = "orders.parking.x";
    public static final String PARK_KEY = "orders.failed";
    public static final String PARK_Q = "orders.parking.q";

    @Bean
    DirectExchange workExchange() {
        return new DirectExchange(WORK_X);
    }

    @Bean
    DirectExchange retryExchange() {
        return new DirectExchange(RETRY_X);
    }

    @Bean
    DirectExchange parkingExchange() {
        return new DirectExchange(PARK_X);
    }

    @Bean
    Queue workQueue() {
        return QueueBuilder.durable(WORK_Q)
            .deadLetterExchange(RETRY_X)
            .deadLetterRoutingKey(RETRY_KEY)
            .build();
    }

    @Bean
    Queue retryQueue() {
        return QueueBuilder.durable(RETRY_Q)
            .ttl(30_000)
            .deadLetterExchange(WORK_X)
            .deadLetterRoutingKey(WORK_KEY)
            .build();
    }

    @Bean
    Queue parkingQueue() {
        return QueueBuilder.durable(PARK_Q).build();
    }

    @Bean
    Binding workBinding(
            @Qualifier("workQueue") Queue queue,
            @Qualifier("workExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
            .to(exchange).with(WORK_KEY);
    }

    @Bean
    Binding retryBinding(
            @Qualifier("retryQueue") Queue queue,
            @Qualifier("retryExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
            .to(exchange).with(RETRY_KEY);
    }

    @Bean
    Binding parkingBinding(
            @Qualifier("parkingQueue") Queue queue,
            @Qualifier("parkingExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
            .to(exchange).with(PARK_KEY);
    }
}
```

These queues, exchanges, and bindings are `@Bean`s so Spring Boot's `RabbitAdmin` can declare them on the broker once an AMQP 0-9-1 connection opens. **Do not** attach a listener to `RETRY_Q`: it exists strictly to hold messages until TTL expires and dead-letters them back to work. If a consumer accidentally ACKs a message in the retry queue, it will never return to work.

### 5.2 Routing Table to Verify on the Broker

| Source | Exchange | Routing key | Destination |
| --- | --- | --- | --- |
| Publisher | `orders.work.x` | `orders.created` | `orders.work.q` |
| Work queue rejected | `orders.retry.x` | `wait.30s` | `orders.retry.30s.q` |
| Retry queue message expired | `orders.work.x` | `orders.created` | `orders.work.q` |
| Application explicitly parks | `orders.parking.x` | `orders.failed` | `orders.parking.q` |
| Operator approved replay | `orders.work.x` | `orders.created` | `orders.work.q` |

If any binding is wrong, messages can vanish from the expected flow. In particular, **a publisher confirm ACK alone does not prove a message routed to a queue**; enable `mandatory`/returns whenever the application republishes.

### 5.3 Boot Config to Prevent Hot Retries and Verify Publishes

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        concurrency: 2
        prefetch: 10
        default-requeue-rejected: false
        retry:
          enabled: false
```

In this **broker TTL retry pattern**, in-listener Spring Retry is intentionally disabled: **each listener failure triggers exactly one delayed retry**, keeping attempt budgets crystal clear. Enabling Spring Retry simultaneously causes each TTL cycle to run multiple internal attempts, multiplying total invocations.

- `default-requeue-rejected: false`: uncaught listener exceptions reject without requeue, sending the message to the work queue's DLX.
- `AmqpRejectAndDontRequeueException` also forces reject-without-requeue even if another factory sets the default to `true`.
- `AcknowledgeMode.AUTO`: ACKs after normal method return—not RabbitMQ's `NONE` auto-ack mode.
- `publisher-confirm-type: correlated`, `publisher-returns`, and `mandatory` verify **application republishes to parking**.
- `prefetch=10` is not a retry count. With multiple consumers, unacked messages can reach `concurrency × prefetch` (roughly, depending on containers/replicas).

**Note:** if you define a custom `SimpleRabbitListenerContainerFactory` and specify `containerFactory`, apply these policies on the **actual factory**; do not assume Boot properties automatically override every custom factory.

## 6. `x-death`: Counting Broker-Side Retries

RabbitMQ records **dead-letter history** in the `x-death` header. It is a list of maps, each representing a **`(queue, reason)`** pair. Entries are aggregated per pair by the broker and include fields such as:

| Field | Meaning |
| --- | --- |
| `queue` | Queue where the message was dead-lettered. |
| `reason` | `rejected`, `expired`, `maxlen`, or `delivery_limit`. |
| `count` | Death count for that specific **`queue + reason`** pair. |
| `first-time` / `last-time` | First / most recent timestamp the broker dead-lettered that pair. |
| `exchange`, `routing-keys` | Where the message was published prior to death. |

In our topology:

- Each time **work** rejects for retry: `queue=orders.work.q, reason=rejected` increments by 1.
- Each time TTL expires in **retry**: `queue=orders.retry.30s.q, reason=expired` increments by 1.

Both numbers rise together across retry cycles, yet **never sum all `x-death.count` entries as the business retry count**. Messages may pass through multiple DLXs/reasons with different meanings.

### 6.1 Java Helper Reading the Right Entry

```java
import java.util.List;
import java.util.Map;
import org.springframework.amqp.core.Message;

public final class RetryHistory {
    private RetryHistory() {}

    public static long workRejections(Message message) {
        Object value = message.getMessageProperties()
            .getHeaders().get("x-death");

        if (!(value instanceof List<?> entries)) {
            return 0L; // First delivery normally has no x-death.
        }

        for (Object entry : entries) {
            if (!(entry instanceof Map<?, ?> death)) {
                continue;
            }
            if (!RetryTopology.WORK_Q.equals(
                        String.valueOf(death.get("queue")))) {
                continue;
            }
            if (!"rejected".equals(
                        String.valueOf(death.get("reason")))) {
                continue;
            }

            Object count = death.get("count");
            return count instanceof Number number
                    ? number.longValue() : 0L;
        }

        return 0L;
    }
}
```

This code intentionally **does not assume the first entry** belongs to the work queue: list ordering typically places the most recent death first, which may be the retry queue with reason `expired`. Client libraries and versions can format headers differently, so integration tests should inspect real `x-death` headers on your running broker.

### 6.2 Watch Out for RabbitMQ 4.x and Client-Supplied `x-death`

Starting with **RabbitMQ 4.0**, the broker no longer treats an `x-death` header sent by an application client during **republish** as broker-generated death history. Never copy `x-death` from a received message onto a newly published message expecting the broker to keep incrementing its count.

Spring AMQP **3.2+** provides `MessageProperties.getRetryCount()` and `incrementRetryCount()` for **application-republished** retries; when `retry_count` is absent and a broker DLX is used, the framework can map from `x-death.count`. In self-republishing architectures, **increment `retry_count` yourself** or use your own application header like `app_retry_attempt`, and test on your exact version.

**The primary pattern here uses broker dead-lettering work ↔ retry**, not client republishing for retries. Hence broker-maintained `x-death` across death cycles fits cleanly; the parking publisher **does not** try to forward `x-death`.

### 6.3 Example Attempt Progression

Given `MAX_DELAYED_RETRIES = 3`, TTL = 30 seconds:

| Listener run | Prior work rejections recorded | If still failing transiently |
| --- | --- | --- |
| **1** (t≈0) | 0 | Reject → retry #1. |
| **2** (t≈30s) | 1 | Reject → retry #2. |
| **3** (t≈60s) | 2 | Reject → retry #3. |
| **4** (t≈90s) | 3 | **Budget exhausted** → publish to parking, await confirm, then ACK. |

The intentional maximum is **4 business attempts** (initial + 3 delayed retries), not three listener runs. Timings are illustrative only; TTL/dead-lettering, scheduling, backlogs, and broker readiness never guarantee exact timestamps.

## 7. Producer: Keeping the Event ID Stable

A simple publish via `RabbitTemplate`:

```java
import java.util.UUID;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

record OrderCreated(UUID eventId, String orderId, long amountMinor) {}

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbit;
    private final ObjectMapper mapper;

    public OrderPublisher(RabbitTemplate rabbit, ObjectMapper mapper) {
        this.rabbit = rabbit;
        this.mapper = mapper;
    }

    public void publish(OrderCreated event) throws Exception {
        if (event.eventId() == null) {
            throw new IllegalArgumentException("Missing eventId");
        }
        String json = mapper.writeValueAsString(event);

        rabbit.convertAndSend(
            RetryTopology.WORK_X,
            RetryTopology.WORK_KEY,
            json,
            message -> {
                message.getMessageProperties()
                    .setMessageId(event.eventId().toString());
                message.getMessageProperties()
                    .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                return message;
            });
    }
}
```

With Spring's default `SimpleMessageConverter`, sending a **JSON String** creates an AMQP text body (typically `text/plain`), and `@RabbitListener(Message)` can parse bytes via Jackson directly. If you want a unified JSON converter, align producer and consumer on the same contract; never switch content type to JSON while still assuming `String` converts identically across versions.

**The snippet above does not wait for publisher confirms.** When events must not be lost between DB commit and publish, producers should use a **transactional outbox** plus correlated confirms and returns. Lost confirms may cause the producer to retry the same event; **never mint a new `eventId` for the same logical event**.

## 8. Parking Lot: Confirm Publish Before ACKing the Old Delivery

Once a listener decides to stop automatic retries, it must **safely hand off** the failed message to the parking lot. Never do:

```text
ACK work message
    -> publish to parking
    -> publish fails
    -> both work and parking copies lost
```

Safer sequence:

```text
Publish parking message
    -> wait for positive publisher confirm
    -> verify message routed (no mandatory return)
    -> listener returns normally
    -> container ACKs original delivery
```

A duplicate window still exists: if parking publish succeeds yet the work ACK is lost, the work message can redeliver and be parked again. Therefore **parking cases must deduplicate by event ID + failure episode**, or reconciliation/replay must tolerate duplicates.

### 8.1 `ParkingPublisher` with Confirms and Returns

```java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class ParkingPublisher {
    private final RabbitTemplate rabbit;

    public ParkingPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void parkAfterConfirm(
            Message original,
            String category,
            long previousRejects,
            Exception cause) throws Exception {

        MessageProperties meta = new MessageProperties();
        meta.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        meta.setContentType(
            original.getMessageProperties().getContentType());

        // Preserve original message ID for investigation/dedup.
        String originalId = original.getMessageProperties()
            .getMessageId();
        if (originalId != null) {
            meta.setMessageId(originalId);
        }

        // Do not copy broker's x-death onto the new message.
        meta.setHeader("app_error_category", category);
        meta.setHeader("app_original_queue", RetryTopology.WORK_Q);
        meta.setHeader("app_previous_rejections", previousRejects);
        meta.setHeader("app_exception_type",
                       cause.getClass().getSimpleName());

        Message parkingMessage =
            new Message(original.getBody(), meta);

        CorrelationData correlation =
            new CorrelationData(UUID.randomUUID().toString());

        rabbit.send(
            RetryTopology.PARK_X,
            RetryTopology.PARK_KEY,
            parkingMessage,
            correlation);

        var confirm = correlation.getFuture()
            .get(10, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Parking publish NACK: " + confirm.getReason());
        }
        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                "Parking message was unroutable");
        }
    }
}
```

This code relies on `spring.rabbitmq.publisher-confirm-type=correlated`, `publisher-returns=true`, and `template.mandatory=true` from section 5 so `CorrelationData.getFuture()` and `getReturned()` work as shown.

**Limitations to understand:**

- `get(10, TimeUnit.SECONDS)` blocks synchronously inside the listener; easy for learning, though it can cap throughput. Production systems can switch to an **outbox parking table** or dedicated forwarder to avoid pinning consumer threads.
- If the parking exchange/queue fails, the method throws and **does not ACK work**. With our topology and `defaultRequeueRejected=false`, the work message dead-letters **into the retry queue**, giving parking another shot after TTL. That provides a delayed fallback, yet still demands a **critical alert** because broker DLXs may not guarantee delivery by default.
- Confirms **do not guarantee exactly-once** transfer between two queues; the same event can show up twice in parking.
- Never embed full stack traces or sensitive data in headers. Use bounded error codes/exception class names; store redacted stack traces in a dedicated investigation store.
- Use `app_*` headers for application-owned metadata; never spoof broker `x-death` headers.

### 8.2 What Happens If Parking Succeeds but Work ACK Fails?

```mermaid
sequenceDiagram
    participant W as Work listener
    participant Q as Work queue
    participant P as Parking queue
    W->>P: Publish parking eventId=E-42
    P-->>W: Publisher confirm OK
    Note over W,Q: Connection drops before work ACK
    Q-->>W: Redeliver E-42
    W->>P: Park E-42 again (possible duplicate)
    Note over P: Deduplicate by event ID + case ID
```

**Never count raw messages in the parking queue as unique case counts.** One message can be parked multiple times after ACK/confirm glitches. Management tooling should maintain a `parking_cases` table or unique key separating cases, send attempts, and resolutions.

## 9. Listener: Process, Delayed Retry, or Park

The example consumes a **raw Spring AMQP `Message`** so it can read `x-death`. JSON parse / invariant errors are classified as permanent, known downstream outages as transient, and unclassified exceptions are parked for investigation. `TransientOrderException` and `InvalidOrderException` are **application-defined classes**, not Spring AMQP built-ins.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderWorkListener {
    private static final long MAX_DELAYED_RETRIES = 3L;

    private final ObjectMapper mapper;
    private final OrderProcessor processor;
    private final ParkingPublisher parking;

    public OrderWorkListener(
            ObjectMapper mapper,
            OrderProcessor processor,
            ParkingPublisher parking) {
        this.mapper = mapper;
        this.processor = processor;
        this.parking = parking;
    }

    @RabbitListener(queues = RetryTopology.WORK_Q)
    public void consume(Message incoming) throws Exception {
        long priorRejects = RetryHistory.workRejections(incoming);

        try {
            OrderCreated event = mapper.readValue(
                incoming.getBody(), OrderCreated.class);

            if (event.eventId() == null
                    || event.orderId() == null
                    || event.orderId().isBlank()
                    || event.amountMinor() <= 0) {
                throw new InvalidOrderException(
                    "Order event has invalid fields");
            }

            // Separate bean method; transaction commits
            // before returning from the listener.
            processor.processOnce(event);
        }
        catch (JsonProcessingException | InvalidOrderException ex) {
            // Permanent: never retry schema/invariant violations.
            parking.parkAfterConfirm(
                incoming, "PERMANENT", priorRejects, ex);
        }
        catch (TransientOrderException ex) {
            if (priorRejects < MAX_DELAYED_RETRIES) {
                // Work DLX -> retry queue TTL -> work.
                throw new AmqpRejectAndDontRequeueException(
                    "Delayed retry after transient failure", ex);
            }
            parking.parkAfterConfirm(
                incoming, "RETRY_EXHAUSTED", priorRejects, ex);
        }
        catch (Exception ex) {
            // Unknown: quarantine and alert, avoid infinite retries.
            parking.parkAfterConfirm(
                incoming, "UNCLASSIFIED", priorRejects, ex);
        }

        // AUTO ACK on normal return, including after
        // parkAfterConfirm() safely confirms parking.
    }
}
```

Define the two matching custom exceptions in the application:

```java
public class InvalidOrderException extends RuntimeException {
    public InvalidOrderException(String message) {
        super(message);
    }
}

// Place in its own Java file when declared public.
public class TransientOrderException extends RuntimeException {
    public TransientOrderException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

A `public` class must live in a Java file matching its name; the block above shows **two sample classes**, not two public classes to paste into one file. `OrderProcessor` is implemented in section 10.

### Special Behavior When the Parking Publisher Fails

An exception thrown inside a `catch` block by `parking.parkAfterConfirm(...)` **is not caught by sibling `catch` blocks of the same `try` statement**. It escapes the listener, so with `defaultRequeueRejected=false` the container rejects the work message into the retry queue. That gives the parking path another chance after TTL, instead of ACKing before parking succeeded.

This remains **best-effort protection** if the broker's DLX defaults to at-most-once. When business rules forbid losing failed messages even if parking infrastructure is down, use an **outbox / durable case record**, safe DLX configuration, or monitored handoff protocol.

### Why Not Call `rabbitTemplate.send(RETRY_X, ...)` and Return Immediately?

If the application republishes and then ACKs the original, there is a **non-atomic gap**. If the publish is not confirmed by the broker yet the listener returns and ACKs, the message can be lost. If publish succeeds and the original ACK drops, duplicates occur. Use publisher confirms/returns plus idempotency, or rely on broker DLX as in this example, so message transfer responsibility is unambiguous.

## 10. Idempotency and Transactions: Mandatory Whenever Retries Exist

Retries, broker restarts, and republishes produce **at-least-once delivery**: the same event may run multiple times. You must separate **delivery count** from **business effect count**.

A simple PostgreSQL design:

```sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE order_projection (
    order_id TEXT PRIMARY KEY,
    amount_minor BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Dedicated transactional service:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProcessor {
    private static final String CONSUMER = "orders-projection";
    private final JdbcTemplate jdbc;

    public OrderProcessor(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void processOnce(OrderCreated event) {
        int claimed = jdbc.update(
            """
            INSERT INTO processed_events(consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """,
            CONSUMER, event.eventId());

        if (claimed == 0) {
            return; // Duplicate delivery: do not apply a second time.
        }

        jdbc.update(
            """
            INSERT INTO order_projection(order_id, amount_minor)
            VALUES (?, ?)
            ON CONFLICT (order_id)
            DO UPDATE SET amount_minor = EXCLUDED.amount_minor,
                          updated_at = now()
            """,
            event.orderId(), event.amountMinor());
    }
}
```

Assuming events carry a stable ID:

1. First attempt succeeds → marker + projection **COMMIT in the same transaction**.
2. Connection dies before ACK → broker redelivers.
3. Next attempt finds the unique marker already present → service returns, **without applying the effect twice**.
4. Listener returns normally → current delivery is ACKed.

If `processOnce` hits a DB deadlock/timeout, the transaction **rolls back both marker and projection**; the error can be mapped to `TransientOrderException` at the right boundary for delayed retry. This sample service uses Spring JDBC and does not yet classify `DataAccessException` itself: real applications should separate transient errors from schema/migration bugs and map them to the defined exceptions.

**Note:** unique `eventId` blocks duplicate events, not **conflicting payloads sharing the same ID**. For critical events, also store a payload fingerprint/schema version and alert if one ID arrives with conflicting content.

## 11. Retry Budgets and Overall Deadlines

Set two limits side by side:

- **Attempt budget**: how many listener attempts an event gets (e.g., initial + 3 delayed retries).
- **Time budget / deadline**: total elapsed time from event creation until it must succeed or enter parking (e.g., 15 minutes), preventing endless stretching during broker outages or backlogs.

Example:

```text
t = 00:00    attempt #1 fails -> 30s retry
t = 00:30    attempt #2 fails -> 30s retry
t = 01:00    attempt #3 fails -> 30s retry
t = 01:30    attempt #4 fails -> parking

If the broker stalls for 10 minutes before attempt #4:
  actual event wait can exceed 11 minutes despite only three delays.
```

Never treat `TTL = 30s` as a **strict latency SLA**. Queuing, backlogs, and broker availability shift actual wait times.

### Retry Amplification Across Stacked Layers

Suppose simultaneously:

- HTTP SDK retries 3 times per business attempt.
- Spring Retry runs 4 attempts per listener invocation.
- Broker delayed retry runs 3 extra cycles after the first (4 invocations total).

Worst case hits downstream **3 × 4 × 4 = 48 times** for a single event. Document attempt budgets per layer and total amplification, especially during wide outages.

### Retries with Jitter

Fixed delays cause waves of messages failing together to return in lockstep. To avoid **retry storms**:

- Use **delay buckets** (e.g., 5s, 30s, 2m) with controlled distribution.
- With schedulers or app republishes, compute exponential backoff + jitter derived from event ID or bounded randomness.
- Cap concurrency, prefetch, and downstream DB/HTTP request rates.
- Use circuit breakers or pause consumers when downstream is definitely down.
- Alert when retry queues grow instead of blindly raising attempt limits.

## 12. In-Listener Retry with Spring Retry: When to Choose It?

Not every failure warrants a round-trip through a broker DLX.

**In-container Spring Retry** re-runs handler logic around the **same delivery** before settling it. It fits very brief glitches such as transient DB timeouts lasting hundreds of milliseconds; each retry holds the consumer thread and keeps the message unacked.

| Criterion | In-memory Spring Retry | Broker TTL retry |
| --- | --- | --- |
| Where wait happens | Inside listener/container and retry advice. | Message waits in broker retry queue. |
| Holds consumer thread during backoff? | Usually **yes**. | Usually **no**; consumer thread is freed. |
| Overhead | No queue hops per attempt; fast for short retries. | Adds dead-lettering/routing/disk; durable across long delays. |
| State | Retry state/attempts in JVM or interceptor. | Broker metadata `x-death`, queues. |
| On JVM restart | In-memory retries interrupted; unacked may redeliver. | Message remains in queue ready to resume if broker holds data. |
| Fits errors | Brief spikes, very short transient glitches. | Downstream outages lasting tens of seconds or minutes. |
| Stopping point | Retry policy / recoverer. | Application checks death count, TTL/deadline, terminal route. |

### 12.1 Alternative: Work Queue Dead-Letters Directly to DLQ

When delayed retry queues are unnecessary, you can configure **one terminal DLX**:

```text
work queue -- RejectAndDontRequeueRecoverer --> DLX --> failed.q
```

Using Spring Retry advice on a dedicated container factory:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;

@Bean
SimpleRabbitListenerContainerFactory boundedRetryFactory(
        ConnectionFactory connectionFactory) {

    var factory = new SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setDefaultRequeueRejected(false);

    var advice = RetryInterceptorBuilder.stateless()
        .maxRetries(2)
        .backOffOptions(300, 2.0, 1_000)
        .recoverer(new RejectAndDontRequeueRecoverer())
        .build();

    factory.setAdviceChain(advice);
    return factory;
}
```

**Do not drop this factory straight into section 5's work → retry topology without recalculating attempt counts.** This snippet targets an **alternative pattern** where the work queue's DLX routes to a **terminal DLQ**, not a TTL retry loop. Exact Spring Retry invocation counts depend on how the builder defines `maxRetries` in your version; tests must measure **initial attempt + retries** explicitly.

For permanent data errors, `@RabbitListener` can throw `AmqpRejectAndDontRequeueException` immediately to skip wasting retries. If a recoverer **swallows the exception and returns**, the container may ACK the message instead of dead-lettering it; never assume every recoverer behaves like a reject.

### 12.2 `RepublishMessageRecoverer` Is Not a Broker DLX

Spring AMQP provides:

- `RejectAndDontRequeueRecoverer`: once retries exhaust, throws to force rejection into the broker's DLX if configured.
- `RepublishMessageRecoverer`: **application publishes a new message** to an error exchange/routing key, usually adding error headers.
- `RepublishMessageRecovererWithConfirms`: supports waiting for publisher confirms and detecting publish failures/returns per config.

**Critical trade-off:** a republish recoverer that succeeds and returns causes the container to ACK the **original message**. If republish fails or confirm is uncertain, you must decide rollback/requeue/parking behavior to avoid losing data while tolerating duplicates. Never drop in `RepublishMessageRecoverer` assuming exactly-once handoff.

### 12.3 Stateless vs. Stateful Retry

- **Stateless:** retries within one listener invocation; straightforward for synchronous handling with a single managed transaction.
- **Stateful:** tracks retry state by message key across delivery boundaries; requires stable message identity and understanding of transaction rollback/requeue interactions.

Stateful retry helps when a transaction manager requires rolling back between attempts, yet misconfiguration (missing message IDs, unstable retry keys) causes hard-to-diagnose failures. Choose based on transaction boundaries, not merely to reduce log noise.

**Batch listeners** face extra constraints because it is hard to isolate which item in a batch failed; never copy a single-message retry policy onto a batch listener without verifying recoverer semantics.

## 13. Increasing Delays with Multiple Retry Queues

If 30 seconds is too frequent or too slow, introduce multiple delay queues:

```mermaid
flowchart LR
    W["orders.work.q"] --> E{"Failure count / policy"}
    E -->|"attempt 1"| Q1["retry.5s.q"]
    E -->|"attempt 2"| Q2["retry.30s.q"]
    E -->|"attempt 3"| Q3["retry.2m.q"]
    E -->|"budget exhausted"| P["parking.q"]
    Q1 --> W
    Q2 --> W
    Q3 --> W
```

**Architectural note:** a work queue has only one default DLX, so **you cannot create three delay queues and expect the broker to pick one by attempt number automatically**. You also need:

1. **Application republish** per attempt with publisher confirms/returns before ACKing the original; or
2. **A router / intermediary consumer** choosing the delay bucket by header and publishing safely; or
3. A delayed exchange/scheduler or **native quorum delayed retry** where supported by broker version.

With application republishing, use `retry_count` (Spring AMQP 3.2+) or a stable `app_retry_attempt` header and **increment it yourself** on each send. Never rely on client-supplied `x-death` on RabbitMQ 4.x.

### 13.1 Head-of-Line Blocking and Per-Message TTL

A common trick puts messages with varying TTLs into **one queue**. When the message at the head has a long TTL, an expired message behind it may **not be dead-lettered immediately**, skewing retry timing.

For fixed delay buckets, use **one `x-message-ttl` per queue**. If you need exact per-event schedules, consider broker native delayed retry (where available), a scheduler service, or a dedicated delay engine, and test concurrency and ordering.

### 13.2 Ordering When Messages Are Retried

If event A fails and enters a retry queue, the work consumer may process **B and C** before A returns. This is normal for delayed retries, yet **can break business ordering** for the same order ID.

Example:

```text
Order-42: A = created      -> fails, sent to 30s retry
Order-42: B = paid         -> processed successfully
Order-42: C = shipped      -> processed successfully
After 30s: A returns       -> processed out of order
```

Options:

- Design handlers to be **idempotent and state-aware**: B applies only if prerequisites exist, otherwise retries based on state.
- Use per-aggregate sequences/versions and **conditional updates** in the DB.
- Partition by aggregate key and enforce ordering at consumer/workflow level, accepting local head-of-line blocking.
- Never rely on retry queues to preserve ordering. A FIFO queue cannot preserve order once one message detours into a delay lane.

## 14. RabbitMQ Quorum Queues: `delivery-limit` and Native Delayed Retry

RabbitMQ quorum queues provide built-in **poison-message handling** via `x-delivery-count` and `delivery-limit`. Exceeding the limit drops or dead-letters the message. Since **RabbitMQ 4.0**, the default delivery limit on quorum queues is typically **20** (configurable via policy or queue arguments).

**Never treat `delivery-limit` as your entire business retry policy.** It counts failed deliveries per broker/version rules, and does not replace transient/permanent classification, business deadlines, or parking workflows.

### 14.1 Native Delayed Retry Exists Only from RabbitMQ 4.3 Onward

**RabbitMQ 4.3+** added **direct delayed retry for quorum queues**. When enabled via policy, messages stay in a delayed state inside the quorum queue itself rather than dead-lettering through a separate TTL queue.

The default **linear backoff** formula is:

```text
delay = min(minDelay × deliveryCount, maxDelay)
```

Configured via policy keys:

- `delayed-retry-type`: `disabled`, `all`, `failed`, or `returned`.
- `delayed-retry-min`: minimum delay (ms).
- `delayed-retry-max`: maximum delay cap (ms).

Example **valid only on RabbitMQ 4.3+ and already-quorum queues**, not on RabbitMQ 4.2:

```bash
rabbitmqctl set_policy qq-delayed-retry \
  '^orders[.]work[.]q$' \
  '{"delayed-retry-type":"all","delayed-retry-min":1000,"delayed-retry-max":30000}' \
  --priority 10 --apply-to quorum_queues
```

When using this feature, requeue paths and `basic.nack`/requeue semantics must follow that exact version's documentation. **Never stack the full work → TTL retry → work loop** on the same queue alongside native delayed retry without recalculating death/return rules and delivery counts.

**Crucial version milestone:** quorum queue docs introduce native delayed retry in **4.3**; RabbitMQ **4.2** still relies on TTL+DLX, plugins, or application schedulers for delayed delivery.

### 14.2 Dead-Lettering Can Drop Messages If the Target Is Unavailable

Default dead-lettering across exchanges is an internal republish—**not an across-queue exactly-once transaction**. On quorum queues, RabbitMQ supports **at-least-once dead-lettering** when configured properly:

- Source queue is a **quorum queue**.
- `dead-letter-strategy=at-least-once` is set.
- `overflow=reject-publish`, not `drop-head`.
- Valid target DLX/routing/bindings are defined.
- Broker version and feature flag prerequisites are met per docs.

When enabled, the broker retains messages in the source quorum queue until its internal dead-letter consumer receives confirms from the target. This **reduces message loss**, yet can still create **duplicates** at the target and build resource pressure if the target blocks.

In section 5's topology code, `QueueBuilder.durable(...)` creates classic queues by default, not quorum queues. **Do not assume that topology already has at-least-once dead-lettering.** Plan queue types, policies, overflow behavior, and broker migrations deliberately.

### 14.3 Quorum 4.2 and 4.3 Also Differ on Delivery Counts

RabbitMQ 4.2 counts poison messages and applies `delivery-limit` under 4.2 rules. RabbitMQ **4.3** refined counting between delivery failures vs. explicit returns and introduced `x-acquired-count`. Therefore, if your logic depends directly on `x-delivery-count`, test exact `reject`/`nack` behavior against your running broker rather than trusting an older blog post forever.

**In this lesson's TTL/DLX model**, the **work queue rejected** count in broker `x-death` is a clearer indicator of designed delay cycles, though it still never replaces unique event IDs and business policies.

## 15. Parking Lots Require an Operational Workflow, Not Just a Queue

A solid parking zone lets on-call engineers answer:

- Which message failed, from which producer/workflow, and when did it first fail?
- Does the payload contain sensitive data; who is authorized to view it?
- How many attempts ran; what were the latest error and root cause?
- Is this a **data, code, config, infrastructure, or business-state** failure?
- Should the message be fixed, or should data/consumer code be patched?
- On replay, how do we prevent executing business effects twice?
- Who approves replays, and is there an audit trail and rollback plan?

### 15.1 Suggested Case Management Table

```sql
CREATE TABLE parking_cases (
    case_id UUID PRIMARY KEY,
    event_id UUID NOT NULL,
    source_queue TEXT NOT NULL,
    failure_category TEXT NOT NULL,
    failure_summary TEXT,
    payload_reference TEXT,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_rejected_count BIGINT NOT NULL DEFAULT 0,
    status TEXT NOT NULL
        CHECK (status IN ('OPEN','INVESTIGATING',
                         'READY_TO_REPLAY','REPLAYING',
                         'RESOLVED','DISCARDED')),
    assigned_to TEXT,
    resolution_note TEXT,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE INDEX parking_cases_status_idx
    ON parking_cases(status, first_seen_at);
```

This is an **illustrative schema**; pair it with an audit table recording approver, timestamp, action, previous/new status, correlation ID, replay tracking, and justification for sensitive data access. If the same event parks twice, enforce a **unique key / dedup logic** on `(consumer, eventId, failureEpisode)` to update evidence rather than spawning endless duplicate cases.

### 15.2 Proper Replay Workflow

```mermaid
flowchart TD
    P["Message in parking"] --> TRIAGE["Triage: root cause + severity"]
    TRIAGE --> FIX["Fix code / config / data"]
    FIX --> VALIDATE["Validate schema, integrity, tenant"]
    VALIDATE --> APPROVE{"Approved for replay?"}
    APPROVE -- "No" --> HOLD["Keep quarantined / discard with audit"]
    APPROVE -- "Yes" --> PUB["Publish to work with confirms + returns"]
    PUB --> ACK{"Broker accepted & routed?"}
    ACK -- "No" --> RETRY["Keep case OPEN and retry with backoff"]
    RETRY --> PUB
    ACK -- "Yes" --> TRACK["Record replay attempt, await business completion"]
    TRACK --> RESULT{"Business effect succeeded?"}
    RESULT -- "No" --> TRIAGE
    RESULT -- "Yes" --> DONE["RESOLVED + audit trail"]
```

**Never delete a parking case right when `RabbitTemplate.send(...)` returns.** Wait for confirms and returns; ideally keep the case open until **consumer business completion** or explicit downstream settlement, because publisher confirms do not prove business commits.

If you **copy** the message to replay (without consuming from parking first), you easily retain the original for auditing. If you **consume-and-republish**, avoid ACKing parking before confirming the work publish and tolerate duplicates if the parking ACK drops.

### 15.3 Replay Options

| Option | Pros | Controls needed |
| --- | --- | --- |
| Replay **verbatim** with same event ID | Reproduces exact behavior, preserves evidence. | Idempotency; if payload is still invalid it parks again. |
| Replay after **fixing consumer/config** | Leaves original event untouched, avoids mutating history. | Version rollout and compatibility. |
| Emit a **new corrective event** | Models correction explicitly in the domain. | Never impersonate the original; link source event and audit. |
| Patch payload and emit **new event** | Fixes poison data. | Version/schema validation, approvals, and data-edit permissions. |
| Approved discard | Removes cases that must not apply. | Document reason, retention/legal holds, accepted-loss metrics. |

**Never change the `eventId` of the same logical event just to bypass idempotency markers.** If it truly represents a new corrective event with new business meaning, give it a new ID and an explicit `correctionOfEventId` link.

## 16. Observability, Alerting, and Bounding Error Zones

A strong retry setup watches more than DLQ depth. Combine broker metrics with application and business metrics:

| Metric / signal | Meaning |
| --- | --- |
| `orders.work.q: messages_ready` | Unassigned work backlog. |
| `orders.work.q: messages_unacknowledged` | In-flight deliveries; spikes on slow handlers or backend outages. |
| `orders.retry.30s.q: messages_ready` | Messages awaiting retry; detects retry storms. |
| `orders.parking.q: messages_ready` | Quarantined messages needing triage. |
| Redelivery / reject / dead-letter rates | Transient faults, poison messages, or retry loops. |
| `x-death.reason` histogram and `count` | Diagnoses why messages traverse DLXs. |
| Case age p95 / oldest open case | Detects unworked parking buildup. |
| `retry_success_after_n_attempts` | Measures retry policy effectiveness and backoff tuning. |
| `event_duplicate_skipped_total` | Idempotency saves when ACKs are lost. |
| Publisher confirm NACK/timeout and returned messages | Verifies parking/replay publishing reliability. |
| DLX target unavailability and quorum dead-letter backlog | Detects dead-lettering stalls. |

**`retry_success_after_n_attempts` and `event_duplicate_skipped_total` are custom metrics**, not built into Spring AMQP. Never put event IDs, user IDs, order IDs, or exception messages into **Prometheus labels**: that explodes cardinality. Put specific IDs into access-controlled structured logs/traces.

### 16.1 Severity-Differentiated Alerts

- **P0/P1:** confirmed parking publish failures, missing DLX target, broker storage/queue overflow, or inability to drain poison messages from source.
- **P2:** parking backlog exceeding budget, oldest case breaching SLA, surging retry rate, prolonged downstream outage.
- **P3:** low-frequency poison payloads, routine new cases for triage.

Maintain a **runbook**: inspect routing/DLX, verify quorum/permissions, pause publishers or lower concurrency during retry storms, inspect DB health, capture evidence, and only then replay.

### 16.2 Protecting Parking from Becoming an Unbounded Dump

Parking queues also face storage limits, message size caps, TTL/length policies, and data compliance rules. However, **setting a short message TTL on parking without archiving** can wipe evidence before operators respond. For long retention, store pointers + evidence in a DB/object store and use the queue as a work signal rather than the sole archive.

For huge messages, consider **Claim Check**: parking holds a reference to an immutable object, checksum, and metadata; keep the object alive throughout the replay/quarantine window.

## 17. Integration Tests to Cover

Use a **real RabbitMQ** via Testcontainers to verify TTL, routing, and headers; mocking `RabbitTemplate` never proves broker DLX behavior. With Spring Boot 3.5 / Testcontainers 1.x, you can start with:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@Testcontainers
class RetryParkingIntegrationTest {
    @Container
    @ServiceConnection
    static final RabbitMQContainer rabbit =
        new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4.2-management"));

    @Test
    void contextStartsWithRabbitMq() {
        // Add publishing, Awaitility, and assertions for each route.
    }
}
```

This shows only the **test fixture**; real integration tests must publish messages and assert outcomes, never treating container startup as proof that retries ran.

### Minimum Test Matrix

| Test | Trigger | Passing condition |
| --- | --- | --- |
| **Happy path** | Publish valid event. | Listener commits business state; work queue clears. |
| **Transient once** | Service fails once, then succeeds. | Message traverses work → retry → work; then ACKs; never parks. |
| **Retry exhausted** | Service always throws transient error. | Runs exact **4 attempts** per sample budget; parking confirmed. |
| **Permanent poison** | Malformed JSON or schema violation. | Parks immediately; does not wait through 3 TTL cycles. |
| **`x-death` history** | Run one TTL cycle. | Contains `work/rejected` and `retry/expired` entries with accurate counts. |
| **Parking publish failure** | Remove/disable parking target in test env. | Work is not ACKed as success; alerts/fallback triggers. |
| **Duplicate after ACK loss** | Commit DB then drop connection before ACK. | Unique marker prevents duplicate business effects. |
| **Unroutable parking** | Misconfigure parking exchange binding. | Mandatory return detected; handoff not marked successful. |
| **Quorum `delivery-limit`** | Use quorum queue and exceed limit intentionally. | Drops or DLXs per chosen policy without unexpected loss. |
| **Recovery / replay** | Fix issue, replay approved case. | Event ID preserved; business completion and audit updated. |

With a 30-second TTL and three retry cycles, exhaustion tests would take ~90+ seconds. To test quickly, provision **separate test queues with a few-hundred-millisecond TTL** and test-specific queue names; **never** mutate `x-message-ttl` on an existing production queue expecting same-name redeclaration to succeed.

Use **Awaitility** or bounded polling instead of `Thread.sleep(1000)` before asserting. When calling `RabbitTemplate.receive(...)` on a parking queue in tests, remember that it **consumes/ACKs** the message; run it only on isolated test queues with no competing consumer/operator.

### 17.1 Testing Failure of the DLX Path Itself

Some test suites only check happy paths, leaving broken DLX wiring undetected. Test deliberately:

1. Change the work → retry routing key to an unbound key.
2. Publish a transient poison message and observe it failing to reach the retry target.
3. Inspect broker logs/metrics, listener behavior, and recovery policies.
4. If using quorum at-least-once DLX, verify the broker retains messages until the target confirms, while also watching source backlog and duplicates.
5. Restore the binding and ensure the route is monitored rather than silently dropping messages.

Run this only in an isolated environment; never break the DLX on a live production queue.

## 18. Common Pitfalls

| Pitfall | Why it fails | Fix |
| --- | --- | --- |
| Throwing exceptions assuming everything enters DLQ | `defaultRequeueRejected` may be **true**, causing infinite requeues; queue may lack a DLX. | Define explicit reject policy, DLX, and tests. |
| Using `basicNack(requeue=true)` for all transient errors | Creates a zero-delay hot retry loop. | Use backoff retries or delayed queues. |
| Wiring work DLX → retry with no loop bound | Poison messages cycle forever. | Inspect `x-death`/counters, deadlines, and parking. |
| Summing all `x-death.count` values as retry count | Multiple `queue,reason` entries exist. | Count only `work/rejected` or explicit rule. |
| Reading `x-death[0]` assuming it is the work queue | Most recent death may be `retry/expired`. | Filter by `queue` + `reason`. |
| Copying `x-death` on app republish in RabbitMQ 4.x | Broker ignores client-supplied `x-death` history. | Use `retry_count` or `app_retry_attempt`. |
| Setting queue TTL (`x-expires`) instead of message TTL | Deletes the whole queue; messages don't dead-letter as expected. | Use `x-message-ttl` or `QueueBuilder.ttl`. |
| Mixing varying per-message TTLs in one queue | Expired messages stall behind unexpired heads. | Use delay buckets or native delayed retry. |
| Letting business consumers read the retry queue | Messages get ACKed before TTL routes them back to work. | Keep retry queues free of normal consumers. |
| Publishing to parking and returning before confirms | Message lost if publish fails while work ACKs. | Await confirms and mandatory returns, or use outbox. |
| Assuming parking confirm eliminates duplicates | Work ACK can be lost after parking. | Deduplicate parking cases by event ID. |
| Using `delivery-limit` alone as business retry budget | Varies by queue type/version; doesn't classify errors. | Combine business policy + deadlines + alerts. |
| Assuming default dead-lettering is at-least-once | Unavailable DLX targets can drop messages. | Use quorum at-least-once DLX where needed and test. |
| Enabling both Spring Retry and broker retry without computing total | Retry amplification and downstream overload. | Bound per-layer and total attempts. |
| Parking queue with no triage workflow | Errors pile up forever unfixed. | Case state machine, owner, SLA, runbook. |
| Replaying with a new event ID to bypass unique constraints | Causes duplicate business effects. | Keep logical event ID, or emit audited corrective events. |
| Deleting case right after publishing replay | Publisher confirm is not consumer business success. | Track business completion/ack. |
| Using trace ID as idempotency key | Trace IDs can change on retries or span multiple events. | Use a domain-stable event ID. |
| Not monitoring target DLQs or quorum source backlogs | Messages stall or drop when targets go down. | Metrics, alerts, retention/quotas, and failure drills. |

## 19. Hands-On Exercises

### Exercise A — From Hot Requeue to Delayed Retry

1. Write a listener throwing `ImmediateRequeueAmqpException` when a mock HTTP dependency returns 503; observe delivery counts spiking rapidly (test broker only).
2. Switch to `AmqpRejectAndDontRequeueException` and wire work → 5-second TTL retry queue → work.
3. Observe delivery counts and `x-death` headers inside the message.
4. Explain why delayed retries relieve downstream pressure while adding routing/disk overhead.

### Exercise B — Bounding Attempts and Routing to Parking

1. Set `MAX_DELAYED_RETRIES=2` to shorten test runtime.
2. Make the business handler fail transiently every time.
3. Verify exactly **3 processing attempts** occur (initial + two delayed retries).
4. Verify the parking publish received a confirm and was not returned.
5. Verify the work queue stops redelivering the event after parking succeeds.

### Exercise C — Error Classification

Feed three inputs in sequence:

- Malformed JSON: parks immediately.
- Valid event with temporary downstream 503: delayed retry then succeeds.
- Valid event referencing a non-existent business ID: domain rules decide reject/park vs. waiting for data; document the choice.

Measure attempt counts, queue depth, age, and error category.

### Exercise D — Controlled Replay

1. Create a `parking_cases` table and an operator API requiring approval permissions.
2. Allow replaying only fixed/approved cases.
3. Reuse the same `eventId` while recording a separate replay attempt/correlation ID.
4. Simulate a publisher confirm timeout: do not mark the case resolved before consumer business commit.
5. Replay a second time and verify idempotency prevents doubling the effect.

### Exercise E — Quorum Queues and DLX Target Failures

1. On a RabbitMQ 4.2 quorum queue, configure a DLX and disable the target.
2. Compare default at-most-once vs. at-least-once dead-lettering **under the right policy**.
3. Observe source backlog, retained dead letters, potential duplicates, and quotas/overflow.
4. If RabbitMQ 4.3+ is available, test native delayed retry on quorum queues and compare with TTL queues.
5. Document version differences before choosing a production strategy.

### Exercise F — Testing a Retry Storm

Generate 1,000 messages all hitting 503, and measure:

- Downstream requests/sec under immediate requeue.
- Requests/sec under 30-second TTL retry.
- Queue ready/unacked counts, CPU, thread pools, p95/p99 latency.
- Effect of raising concurrency/prefetch.
- Total cases eventually parked and triage duration.

Base conclusions on **successful business events/sec and overall system load**, not raw message delivery rates.

## 20. Production Deployment Checklist

1. **Flows:** work, retry, terminal DLQ/parking, and replay paths have documented diagrams, routing keys, and owners.
2. **Classification:** transient, permanent, and unknown exceptions have explicit policies and tests.
3. **Retry budget:** max attempts, time deadlines, backoff, jitter, and cross-layer total attempts are bounded.
4. **Broker:** durable queues, persistent messages, publisher confirms/returns; DLX/TTL/policies tested live.
5. **Versions:** RabbitMQ 4.2 TTL+DLX vs. 4.3 native quorum delayed retry; Spring AMQP 3.2 `retry_count` for client republishes.
6. **Headers:** parse `x-death` by `queue + reason`; never forge `x-*` headers.
7. **Parking handoff:** publish confirmed before ACKing work, or use outbox; tolerate and deduplicate duplicates.
8. **Idempotency:** stable event IDs, unique markers, and DB transactions.
9. **Quorum:** understand `delivery-limit`, `at-least-once dead-lettering`, `overflow=reject-publish`, and operational limits.
10. **Ordering:** delayed retries can reorder events; enforce version/state preconditions where required.
11. **Quarantine:** case states, SLAs, RBAC, audits, retention, and replay tools exist.
12. **Observability:** queue depths, redeliveries, `x-death`, retry success, parking age, confirm failures, and alerts.
13. **Tests:** real RabbitMQ, fault injection, ACK-loss/duplicates, unavailable DLX targets, and replay.
14. **Runbooks:** handle missing parking targets, retry storms, growing backlogs, full DLQs, and version migrations.
15. **Data protection:** strip sensitive payloads from logs/headers, restrict parking access, and obey retention/deletion rules.

## 21. Key Takeaways

- **Retry queues** hold *delayed* retries; **DLQs** receive broker dead-letters; **parking lots** stop automation for human triage and governance.
- **Never requeue infinitely.** Enforce error classification, attempt budgets, deadlines, backoff, and explicit terminal paths.
- **Work → TTL retry → work** is a common broker-side retry pattern; count `x-death` strictly by **`queue + reason`** and enforce a stopping cap.
- **RabbitMQ 4.x does not trust client-supplied `x-death` on republish.** When applications republish, use `retry_count` (Spring AMQP 3.2+) or an application attempt header.
- **RabbitMQ 4.3+ supports native delayed retries on quorum queues**; choose based on broker version and requirements—never apply 4.3 syntax to RabbitMQ 4.2.
- **Never ACK the original before parking handoff is safe.** Wait for confirms/returns, use an outbox when needed, and deduplicate after ACK-loss windows.
- **Quorum at-least-once dead-lettering** requires explicit configuration; default dead-lettering can drop messages if targets are unavailable.
- **Replays must be controlled and idempotent.** Publisher confirms only mean the broker accepted the publish; business completion is a separate state.

## References

- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): `AmqpRejectAndDontRequeueException`, `ImmediateRequeueAmqpException`, retry interceptors, recoverers, broker retries, and `retry_count`.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `defaultRequeueRejected`, `AcknowledgeMode.AUTO`, prefetch, and concurrency.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, correlated confirms, returns, and `mandatory`.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter reasons, policy setup, `x-death`, dead-letter cycles, and safety.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): queue-level TTL, per-message TTL, queue expiration, and head-of-line blocking.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): `delivery-limit`, native delayed retry from 4.3, and at-least-once dead-lettering.
- [RabbitMQ 4.2 — Quorum Queues](https://www.rabbitmq.com/docs/4.2/quorum-queues): quorum semantics and limits in version 4.2.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK, NACK, redeliveries, and publisher confirms.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): in-flight deliveries, prefetch, and backpressure.
- [Spring AMQP — Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html): testing `@RabbitListener`, `TestRabbitTemplate`, and broker integration.
- [Enterprise Integration Patterns — Dead Letter Channel](https://www.enterpriseintegrationpatterns.com/patterns/messaging/DeadLetterChannel.html): foundations of dead-letter/quarantine channels in integration architecture.

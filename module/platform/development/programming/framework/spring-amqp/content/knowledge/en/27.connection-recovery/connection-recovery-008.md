# Unconfirmed Publishes and Unacked Deliveries on Connection Loss

In a system using **RabbitMQ and Spring AMQP**, a connection drop can happen right in the middle of sending or processing a message. Two scenarios are especially hazardous:

1. **The producer sent a publish command, yet has not received a publisher confirm.** There is no way to know for sure whether the broker persisted the message.
2. **The broker delivered a message to a consumer, yet has not recorded an ACK.** When the channel/connection drops and the broker detects the failure, unacknowledged messages can be redelivered.

Both phenomena frequently lead to **duplicate messages**, even when automatic reconnection is configured. If an application mishandles uncertain outcomes, it can also **lose messages** or record corrupt business state.

This lesson belongs to the **Connection Recovery** chapter of the **SPRING_AMQP** module. We combine `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, publisher confirms, consumer acknowledgments, retries, and dead-lettering to pinpoint both failure windows, design safe recovery, and verify them with real disconnect scenarios.

## 1. Two Directions of Messaging, Two Different ACKs

RabbitMQ uses acknowledgment mechanisms with distinct purposes and scopes:

| Confirmation | Direction | What Does It Prove? | What Does It NOT Guarantee? |
|---|---|---|---|
| **Publisher confirm** | Broker → producer | Broker processed the publish to the guarantee level of the queue type and config; yields ACK or NACK | That a consumer received, processed, or ACKed it |
| **Publisher return** | Broker → producer | Message could not be routed to any queue when published with `mandatory` | That the broker stored it or a consumer processed it |
| **Consumer ACK** | Consumer → broker | Consumer confirms the delivery was handled successfully per application contract | That the producer knows, or that business effects cannot repeat |
| **Consumer NACK/reject** | Consumer → broker | Consumer failed processing and chose requeue or reject | That retries have delays, finite bounds, or a DLQ unless configured |

**Publisher ACK** and **consumer ACK** are two separate events. Publisher confirms correlate via **publisher-channel sequence numbers**; consumer ACKs use the **delivery tag on the receiving channel**. Never compare or cross-use the two tag spaces.

A simple lifecycle:

~~~mermaid
sequenceDiagram
    participant P as Producer (RabbitTemplate)
    participant B as RabbitMQ
    participant C as Consumer (@RabbitListener)
    participant D as Database
    P->>B: basic.publish(eventId=e1)
    B-->>P: publisher confirm ACK
    B->>C: basic.deliver(e1, deliveryTag=7)
    C->>D: Write business state
    D-->>C: COMMIT
    C->>B: basic.ack(tag=7)
~~~

In practice, connections can break **before or after** either confirmation path. Code must never assume "the message wasn't sent" just because a publisher confirm is missing, nor assume "the message won't be redelivered" simply because the consumer called `basicAck`.

## 2. Failure Window for Publishes Awaiting Confirm

Consider a producer sending `OrderCreated(eventId=e1)` and waiting for a correlated publisher confirm:

~~~text
T0  Producer builds message e1
T1  Producer calls RabbitTemplate.send(...)
T2  basic.publish travels over the network
T3  Broker may have received, routed, and persisted message e1
T4  Broker emits publisher confirm
T5  Producer receives confirm
~~~

If the connection drops **between T1 and T5**, the producer may observe a timeout, exception, or failed future completion due to channel closure. Yet **not receiving a confirm** alone does not prove the broker never received the message.

~~~mermaid
flowchart TD
    P["Producer sends e1"] --> L["Connection lost before confirm arrives"]
    L --> A{"Did broker process publish?"}
    A -->|No| U["e1 is not in broker"]
    A -->|Yes| V["e1 may already sit in queue"]
    U --> R["Producer cannot know outcome for sure"]
    V --> R
    R --> X["Persist send intent durably, retry e1"]
    X --> Y["May create duplicate if first attempt reached broker"]
    Y --> Z["Idempotent consumer keyed by eventId"]
~~~

### 2.1. Three Outcomes You Must Distinguish

| Producer Observation | Valid Conclusion | Suggested Action |
|---|---|---|
| Received **confirm ACK**, message not returned under `mandatory` | Broker confirmed the publish and the message routed per contract | Safe to record sent status; consumer still processes independently |
| Received **confirm NACK** or publisher return | Publish failed or did not route to the intended queue | Record failure, check topology, retry per policy |
| **Timeout, connection reset, channel closed before confirm** | **Unknown** whether broker received it | Do not mark sent; keep event and retry later; tolerate duplicates |

With `mandatory=true`, an unroutable message can be **returned** and still receive a publisher confirm ACK because the broker handled the publish command. Hence, **a confirm ACK alone does not prove a message reached its target queue**.

Losing the connection after the broker processes a publish—but before the producer receives the ACK—is a classic source of duplicates:

~~~text
Attempt 1:
  Producer sends e1 ----- RabbitMQ receives and stores e1
  Publisher confirm ACK ----X---- producer never receives it

Attempt 2 after reconnect:
  Producer resends e1 ----- RabbitMQ receives and stores e1 again

Consumer may receive 2 deliveries carrying the same eventId=e1.
~~~

Never generate a brand-new `eventId` when retrying **the same business event**. Use a **stable `eventId`** so downstream consumers can deduplicate, alongside a **unique correlation ID per publish attempt** to match confirms to specific attempts.

### 2.2. Even Received Confirms Have Limits

A publisher confirm reflects broker acceptance according to the queue type and its durability settings. For messages that must survive broker restarts, combine:

- **Durable exchange**, **durable queue**, and accurate bindings.
- **Persistent delivery mode** on messages.
- Appropriate queue type/cluster topology and fault-tolerance targets.
- Publisher confirms/returns, timeout handling, and full monitoring.

A confirm **does not mean any consumer received the message**, nor does it create an atomic transaction between RabbitMQ and the producer's database.

## 3. Configuring RabbitTemplate to Observe Publish Outcomes

Spring Boot enables correlated confirms and returns with:

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

Example declaring an exchange, queue, and binding:

~~~java
import org.springframework.amqp.core.*;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;

@Configuration
public class OrderMessagingTopology {
    public static final String EXCHANGE = "orders.events.x";
    public static final String QUEUE = "orders.created.q";
    public static final String ROUTING_KEY = "orders.created";
    public static final String PARKING_EXCHANGE = "orders.parking.x";
    public static final String PARKING_QUEUE = "orders.parking.q";
    public static final String PARKING_KEY = "orders.parking";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(PARKING_EXCHANGE)
                .deadLetterRoutingKey(PARKING_KEY)
                .build();
    }

    @Bean
    DirectExchange parkingExchange() {
        return new DirectExchange(PARKING_EXCHANGE, true, false);
    }

    @Bean
    Queue parkingQueue() {
        return QueueBuilder.durable(PARKING_QUEUE).build();
    }

    @Bean
    Binding parkingBinding(
            @Qualifier("parkingQueue") Queue queue,
            @Qualifier("parkingExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(PARKING_KEY);
    }

    @Bean
    Binding ordersBinding(
            @Qualifier("ordersQueue") Queue queue,
            @Qualifier("ordersExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(ROUTING_KEY);
    }
}
~~~

This example adds a **parking queue** so listeners can reject bad messages with `requeue=false` while preserving them for investigation. This parking queue **has no automatic route back to the main queue**; for delayed retries, design a bounded TTL/DLX loop. Whether the queue exists at publish time still depends on topology declaration and broker permissions. In Spring AMQP, `RabbitAdmin` can re-declare exchanges/queues/bindings once connectivity returns, yet it **does not replace verifying actual configuration and declare rights**.

Producer sending an event with a stable business ID:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class ConfirmedOrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public ConfirmedOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishOnce(UUID eventId, String jsonPayload) throws Exception {
        MessageProperties properties = new MessageProperties();
        properties.setMessageId(eventId.toString());
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
                jsonPayload.getBytes(StandardCharsets.UTF_8), properties);

        // Each attempt gets its own correlation ID; eventId stays the same.
        CorrelationData correlation =
                new CorrelationData(UUID.randomUUID().toString());

        rabbitTemplate.send(
                OrderMessagingTopology.EXCHANGE,
                OrderMessagingTopology.ROUTING_KEY,
                message,
                correlation);

        CorrelationData.Confirm confirm =
                correlation.getFuture().get(10, TimeUnit.SECONDS);

        if (!confirm.isAck() || correlation.getReturned() != null) {
            throw new IllegalStateException("Publish was not confirmed/routed");
        }
    }
}
~~~

This code uses `CorrelationData.getFuture()` to await the result. On timeout or connection loss, it throws an exception. **The caller must durably persist the "to-send" intent beforehand** if events cannot be dropped: holding the payload in memory or retrying purely in RAM fails if the process terminates abruptly.

When catching an exception from `publishOnce`, **neither delete the event record nor assume the broker never received it**. To retry safely, read from an outbox and resend with the same `eventId`; mark it sent only after receiving a confirm ACK with no return.

### 3.1. Avoid Blocking on Confirms in Latency-Sensitive Paths Unnecessarily

The snippet above blocks up to 10 seconds to illustrate verification. If thousands of messages are published back-to-back, waiting synchronously per confirm reduces throughput. For high throughput, use confirm callbacks/`CompletableFuture` to track **multiple in-flight publishes**, bound concurrent attempts, and mark each outbox row once its specific outcome confirms. Either way, timeouts remain **unknown outcomes**, never "publish definitely failed."

## 4. Connection Loss After Delivery but Before Consumer ACK

The second scenario happens on the receiving side. The broker delivers a message to a consumer, the consumer executes business logic, and `basicAck` is either not sent or not yet recorded by the broker.

~~~text
T0  RabbitMQ sends basic.deliver(e1, tag=15)
T1  Listener receives e1
T2  Listener calls database / API
T3  Database may have COMMITTED business effects
T4  Listener sends basicAck(tag=15)
T5  Broker records ACK
~~~

If the channel/connection closes **before T5**, the broker can redeliver the unacknowledged message. The broker has no way to know whether the database transaction succeeded.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C1 as Old consumer
    participant DB as Database
    participant C2 as Recovered consumer
    B->>C1: deliver e1, tag=15
    C1->>DB: INSERT/UPDATE for e1
    DB-->>C1: COMMIT succeeds
    Note over C1,B: Connection drops before ACK is recorded
    B--xC1: Channel closes; unacked delivery requeued
    B->>C2: redeliver e1, tag=1 (new channel)
    C2->>DB: applyOnce(e1)
    DB-->>C2: e1 already processed; skip re-execution
    C2->>B: basicAck(tag=1)
~~~

In this example, `tag=15` on the old channel and `tag=1` on the new channel are **two different delivery tags** for the same event. Delivery tags are valid only on the channel where the broker issued them. **Never reuse a pre-reconnect channel's tag to ACK on a new channel.**

### 4.1. What Does the Broker Do with Unacked Deliveries?

- For deliveries requiring manual ACK or post-processing container ACK, the broker tracks **unacked** state per channel.
- Once the broker **detects the channel/connection closed**, remaining unacked deliveries can be **requeued and redelivered** to active or recovered consumers.
- If the link is **silently broken and the broker has not detected it yet**, the broker holds deliveries unacked for a period. Heartbeats and dead-connection detection determine that delay.
- Messages requeued because a channel closed **do not automatically enter a DLX**, do not create `x-death` entries, and do not wait for retry/backoff delays.
- On redelivery, `redelivered` indicates prior delivery, yet it **is not a retry counter** and proves nothing about whether business effects committed.

An ACK may have been written to the socket right before a connection failure without the client knowing if the broker processed it. With consumer ACKs, `basicAck` receives no second ACK from the broker. Therefore, **even `basicAck` returning normally does not replace idempotency**.

### 4.2. Limits of AUTO and MANUAL Acknowledgment

| Mode | Typical Behavior | What Happens on Connection Loss |
|---|---|---|
| Spring AMQP `AcknowledgeMode.AUTO` | Container sends ACK after a synchronous listener returns cleanly (or when supported async types complete) | If the broker never received the ACK, the message can redeliver |
| `AcknowledgeMode.MANUAL` | Application calls `basicAck`/`basicNack` with delivery tag | Old tags/channels cannot be used once closed |
| `AcknowledgeMode.NONE` / broker auto-ack | Broker treats delivery as ACKed immediately upon dispatch without waiting for processing | If the app crashes mid-processing, messages can be **lost** for the consumer |

For workloads requiring reliable business execution, avoid broker auto-ack unless losing messages on consumer crash is acceptable. However, manual ACK alone still does not provide "exactly-once processing."

## 5. The Hardest Problem: Business Effects Committed, Yet ACK Never Reached Broker

Suppose a loyalty service credits points to a customer, then the RabbitMQ connection drops before ACK. If the broker redelivers the message and the listener repeats the addition, the customer gets credited twice.

**The primary solution is an idempotent consumer**, typically backed by an inbox table or unique business key. PostgreSQL example:

~~~sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The application can implement a dedicated processing service:

~~~java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class IdempotentOrderService {
    private final ProcessedEventRepository inbox;
    private final OrderProjectionRepository projection;

    public IdempotentOrderService(
            ProcessedEventRepository inbox,
            OrderProjectionRepository projection) {
        this.inbox = inbox;
        this.projection = projection;
    }

    @Transactional
    public void applyOnce(UUID eventId, byte[] payload) {
        // INSERT ... ON CONFLICT DO NOTHING; false if already processed.
        if (!inbox.insertIfAbsent("order-projection", eventId)) {
            return;
        }

        projection.apply(payload); // DB write inside the same transaction.
    }
}
~~~

`ProcessedEventRepository` and `OrderProjectionRepository` represent domain components here. They must share **the same database transaction**, with uniqueness enforced by the database. If `projection.apply(...)` fails, the transaction rolls back the inbox marker too, allowing redelivery to retry. Once committed, duplicate deliveries produce no extra changes.

Listener using manual ACK to highlight the post-DB-commit boundary:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.UUID;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {
    private final IdempotentOrderService service;

    public OrderCreatedListener(IdempotentOrderService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = OrderMessagingTopology.QUEUE,
            ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            UUID eventId = UUID.fromString(
                    message.getMessageProperties().getMessageId());
            service.applyOnce(eventId, message.getBody());
        } catch (Exception ex) {
            // Do not retry infinitely here: the queue needs a DLX/bounded retry setup.
            if (channel.isOpen()) {
                channel.basicNack(tag, false, false);
            }
            return;
        }

        // DB success is not enough: the broker still needs the ACK.
        if (channel.isOpen()) {
            channel.basicAck(tag, false);
        }
    }
}
~~~

Here `UUID.fromString(...)` can fail if a publisher omitted or malformed the message ID; such a message is NACKed rather than marked successful. Because the topology above configures a DLX to `orders.parking.q`, `basicNack(tag, false, false)` isolates it there. Classify errors and monitor poison messages; if adding automatic retries, cap attempts and separate transient errors from permanent ones.

**Race note:** `channel.isOpen()` is only an instantaneous check; the channel can still close right afterward, causing `basicAck` to throw `IOException`. Never attempt to reuse the old tag on another channel. When ACK fails, the message may redeliver, and `applyOnce` detects the already-committed event.

If a consumer calls an external API such as sending email or charging payments, the inbox database transaction **does not cover the HTTP call**. Pass an idempotency key to the external API where supported, or coordinate via a separate outbox so external side effects also have safe retry semantics.

## 6. Spring AMQP Connection Recovery Does Not Restore "In-Flight State"

Spring AMQP components typically involved in reconnection:

- **`CachingConnectionFactory`** manages connections/channels used by `RabbitTemplate` and listener containers, caching and recreating resources per lifecycle.
- **`SimpleMessageListenerContainer` (SMLC)** and **`DirectMessageListenerContainer` (DMLC)** detect consumer/channel failures and restore consumer registrations using appropriate recovery strategies and intervals.
- **`RabbitAdmin`** can re-declare application-managed exchanges, queues, and bindings when a new connection opens, if configured.
- The RabbitMQ Java client also has automatic connection/topology recovery, but in standard Spring AMQP apps **let Spring manage listener/connection recovery** rather than accidentally running two overlapping recovery layers.

Even when connections and listeners recover automatically, it **does not mean**:

1. Unconfirmed publishes automatically resend exactly once.
2. Confirm futures from an old channel receive definite broker outcomes after reconnect.
3. Old channel delivery tags remain valid on a new channel.
4. Finished consumer work is automatically treated as ACKed by the broker.
5. Non-durable queues or transient messages survive broker restarts.
6. Application-level side effects like DB commits or HTTP calls roll back when RabbitMQ disconnects.

That is the core distinction between **restoring connectivity** and **restoring end-to-end message reliability**.

### 6.1. Heartbeat, Backoff, and Topology

Example Spring Boot settings:

~~~yaml
spring:
  rabbitmq:
    addresses: rabbitmq-1:5672,rabbitmq-2:5672
    requested-heartbeat: 30s
    connection-timeout: 5s
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 16
        retry:
          enabled: false
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

`requested-heartbeat` helps both sides detect dead links when normal traffic pauses; it does not guarantee immediate requeue at the exact instant a cable disconnects. `connection-timeout` bounds connection setup time. When listing multi-node addresses, align cluster and client connection settings with your infrastructure; a list of hostnames **does not** substitute for message durability or instant failover.

Consumers take some time to reconnect and re-declare. `RabbitAdmin` needs sufficient permissions to re-declare topology; durable queues remain after reconnect if the broker retained data, whereas `auto-delete`/`exclusive` queues have different lifecycles. Include broker restarts and application restarts in your testing—not just TCP disconnects.

### 6.2. Do Not Put Unbounded Retries Inside Request Handlers

`RabbitTemplate` can be wrapped with Spring retry for transport errors. However, when the **initial publish attempt lacks a confirm**, automatic retries may emit a second copy even though the first attempt reached the broker. Therefore:

- Maintain a stable event ID and idempotent consumers.
- When surviving process crashes is required, persist publish intent durably first.
- Use bounded retries with exponential backoff + jitter; never block request threads indefinitely.
- Avoid hammering a newly recovered broker; throttle concurrent in-flight publishes.

## 7. Outbox Resolves Uncertain Publish States

For "write database then emit event" workflows, a **transactional outbox** durably stores the publish intent in the database:

~~~mermaid
flowchart LR
    CMD["Create order command"] --> DB["DB transaction"]
    DB --> O["orders"]
    DB --> OB["outbox_event: PENDING"]
    OB --> REL["Publisher relay"]
    REL --> MQ["RabbitTemplate → RabbitMQ"]
    MQ -->|"Confirm ACK + no return"| DONE["Mark SENT"]
    MQ -->|"Timeout / disconnect / NACK"| KEEP["Keep event, retry later"]
    KEEP --> REL
    MQ --> Q["Queue → @RabbitListener"]
    Q --> IN["Inbox idempotency"]
~~~

A minimal outbox table:

~~~sql
CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    payload_json JSONB NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX outbox_unsent_idx
    ON outbox_event (status, next_attempt_at, created_at);
~~~

Standard flow:

1. Within **the same database transaction**, insert into `orders` and `outbox_event(PENDING)`. Rolling back cancels both.
2. A relay reads unsent events, publishes via `RabbitTemplate`, and checks confirms/returns.
3. Upon a valid confirm ACK with no return, the relay marks the row `SENT`.
4. On timeout or disconnect, **retain the row** and retry with the **same `eventId`** after backoff.
5. If publishing succeeded but the relay crashed before marking `SENT`, the row gets republished; consumers deduplicate via the inbox.

In production, multiple relays need a claim/lease mechanism or database row locking to avoid racing on the same event, plus worker-crash recovery and retention cleanup for `SENT` rows. An outbox ensures events are not lost when a publisher process dies, yet it still delivers **at-least-once**, not exactly-once.

Do not place both RabbitMQ publishing and database commits inside a single `@Transactional` method assuming atomic distributed transactions across both systems. RabbitMQ channel transactions and Spring transaction synchronization do not provide XA-style atomic commit across DB and broker.

## 8. Requeue, Retry, and DLX Differ from Redelivery on Connection Death

Three common sources of redelivery carry distinct semantics:

| Cause | Triggered By | Message Path | Automatically Bounded? |
|---|---|---|---|
| Consumer calls `basicNack(tag, false, true)` | Application | Requeued to the same queue | No |
| Consumer calls `basicNack(tag, false, false)` | Application | Routed to DLX if configured; can go to retry/DLQ | No unless a limit is designed |
| Channel/connection closes while unacked | Broker upon detecting closure | Delivery may be **requeued for redelivery** | Does not guarantee application-level finite retries |

In particular, **messages requeued due to connection closure do not automatically generate `x-death` with reason `rejected`**. `x-death` tracks broker-managed dead-letter events (such as rejected or expired); never treat `x-death` as an absolute counter for every redelivery.

When delays between retries are needed, use a delayed/retry topology (TTL + DLX or equivalent) with strictly enforced stop criteria. After failing a bounded number of attempts, route messages to a **parking-lot/DLQ** for inspection rather than looping forever.

Different queue types and broker policies may enforce extra delivery limits (for example, quorum queue delivery limits). If relying on those, check **queue type, RabbitMQ version, and effective policies** rather than assuming they match application retry semantics.

## 9. Disconnect Scenario Matrix

| Disconnect Timing | What Producer / Consumer Sees | What Broker May Hold | Required Design |
|---|---|---|---|
| Before producer calls publish | No send attempt made | No message from that attempt | Keep unsent event in outbox |
| After publish sent, before broker receives | Timeout/channel close | Message likely absent | Retry with same `eventId` |
| Broker received publish, confirm lost in transit | Timeout/uncertain confirm | Message **may already be in queue** | Retry with same `eventId`; consumer deduplicates |
| Confirm ACK and valid route reached producer | Producer receives confirmation | Broker accepted publish per contract | Mark SENT; continue consumer monitoring |
| Confirm ACK received, yet message returned | Producer learns unroutable status | No matching destination queue | Fix binding/routing; do not mark SENT |
| Broker delivered message, consumer hasn't processed | Consumer loses connection | Delivery remains unacked then requeues | Redelivery; check idempotency state |
| Consumer committed DB, hasn't sent ACK | Listener knows DB done, no ACK sent | Delivery may redeliver | Inbox unique key blocks double write |
| Consumer sent ACK right before disconnect | Unsure whether broker received ACK | May be ACKed **or** will redeliver | Never ACK old tag; deduplicate on redelivery |
| Consumer dies before DB commit | DB transaction normally rolls back if configured | Delivery redelivered when channel closes | Retry message; atomic business transaction |
| Consumer still running background task on disconnect | Callback may keep running | Broker may requeue to another consumer | Idempotency/locking prevents concurrent duplicate processing |
| Broker restarts, queue/message non-durable | Client auto-reconnects | Message/queue may be lost | Durable topology, persistent messages, confirms, durability tests |
| Relay published then crashed before updating outbox | DB still shows PENDING/CLAIMED | Broker may already have received it | Republish with unchanged `eventId`; consumer deduplicates |

You cannot distinguish all these branches from an `AmqpConnectException` or a "connection reset" log line alone. From the app's perspective, very different broker-side states surface as the exact same client exception. Combine **publisher confirms/returns, outbox state, stable event IDs, and consumer inboxes** rather than guessing outcomes from exception names.

## 10. Deliberately Testing Connection Loss

Test in an integration environment with a real RabbitMQ broker; mocking `RabbitTemplate` only verifies method calls and cannot accurately simulate TCP/channel states or broker requeues.

### 10.1. Publisher-Side Tests

1. Send event `e1`, confirm exchange/queue/binding routing works; verify confirm ACK and zero returns.
2. Use fault injection or a network proxy to drop the connection **after the publish command is sent but before the confirm reaches the client**. Do not assume whether the broker received it.
3. Verify the outbox retains the event as pending when the confirm outcome is unknown.
4. Let the producer reconnect and retry **the same `eventId=e1`**. Record deliveries observed at the queue or consumer callbacks; one or two deliveries may appear depending on timing.
5. Publish with an invalid routing key and `mandatory=true` to verify publisher returns are caught even if a confirm ACK arrives.

### 10.2. Consumer-Side Tests

1. Configure manual ACK and have a consumer process an event inside a DB transaction.
2. Cut the connection after DB commit but before the broker records the ACK; or stop the consumer while deliveries remain *unacked*.
3. Wait for the broker to detect the closed channel/connection and observe message redelivery.
4. Verify **business effects happen only once** thanks to the inbox unique key, even if the listener runs multiple times.
5. Inspect the new delivery's tag and verify code never ACKs using the old tag.
6. Repeat with async consumers, slow handlers, multiple instances, and large `prefetch` to uncover concurrent duplicate processing.

Do not rely on default client retries alone to hit exact race timings, as disconnect windows are hard to trigger deterministically. Combine controlled test hooks, broker logs, and fault injection to exercise those boundary windows.

### 10.3. Post-Restart Verification Checklist

- Did `RabbitAdmin` re-declare topology as expected; are durability and persistence configured properly?
- Did listeners re-register consumers with zero "queue not found", permission, or channel errors?
- Did the outbox relay resume from un-`SENT` rows without dropping events across app restarts?
- Were unacked deliveries redelivered, and did the inbox table prevent duplicate business effects?
- Do DLQs and retry topologies isolate poison messages without creating infinite loops?

## 11. Production Observability and Alerting

To investigate incidents effectively, monitor **both publishers and consumers**:

| Signal | Operational Meaning |
|---|---|
| `connection_closed` / reconnect count | Disconnect frequency, pointing to infrastructure or heartbeat tuning issues |
| Pending and timed-out publisher confirms | Exposure to unknown-outcome publishes |
| Publisher NACK / returned messages | Broker rejections or invalid routing paths |
| Oldest `PENDING` outbox age | DB-committed events waiting on confirmed publication |
| Outbox retry attempts and publish lag | Recovery speed after broker outages; backoff effectiveness |
| Queue `messages_ready` and `messages_unacknowledged` | Queued backlog vs. in-flight unacked deliveries |
| Consumer redelivery rate | Signal of disconnects, NACK/requeues, or processing failures |
| Inbox duplicate event count | Measures idempotency hits and redelivery frequency |
| DLQ/parking-lot depth and message age | Failed messages needing intervention or exhausted retries |
| Latency from delivery receipt to ACK | Detects slow listeners, long transactions, or stuck async tasks |

Across logs and traces, propagate `eventId` and `correlationId` across publish/consume hops, adding `publishAttempt`, consumer instance, queue, message ID, error codes, and confirm outcomes. Always separate the **stable business `eventId`** from each **attempt ID** so duplicate deliveries are never mistaken for two independent business events.

When RabbitMQ recovers from an outage, outbox backlogs and queued messages can surge simultaneously. Limit concurrent in-flight publishes, apply backoff with jitter, size prefetch/concurrency prudently, and watch database load to avoid triggering a secondary outage during catch-up.

## 12. Misconceptions to Avoid

| Misconception | Accurate Explanation |
|---|---|
| "Publish timeout means the broker never received the message." | The outcome is **unknown** whenever confirmation does not reach the producer. |
| "Broker confirm ACK means the consumer finished processing." | Confirm only acknowledges publish receipt; consumer ACK is completely separate. |
| "If confirm ACK arrives, publisher returns aren't needed." | Unroutable publishes can still get confirm ACKs; `mandatory` returns are needed to detect them. |
| "Once the app reconnects, old confirm Futures resolve safely." | Old channel/confirm states do not survive across reconnect boundaries. |
| "A successful DB commit means the message won't redeliver." | If the consumer ACK has not reached the broker, the message can redeliver. |
| "Returning from `basicAck` guarantees the broker received it." | Consumer ACK is one-way; there is no second ACK confirming the ACK. |
| "`x-death` tracks every reconnect/redelivery count." | `x-death` records dead-letter events, not every channel-close requeue. |
| "Auto-ack is simpler and still loses no messages." | Under broker auto-ack, messages are lost if a consumer crashes mid-processing. |
| "Infinite publish retries give exactly-once delivery." | Retrying unknown outcomes creates duplicates; you need stable event IDs and dedup. |
| "Adding a DLQ alone handles connection loss." | A DLQ never replaces publisher confirms, an outbox, or consumer idempotency. |

## 13. Final Design Rules

**On the publisher side**, treat every publish **lacking an explicit confirm** as an **unknown outcome**. Persist send intent durably whenever business guarantees require it, retry with the same `eventId`, inspect confirms/returns, and mark completion only after valid broker confirmation.

**On the consumer side**, treat every delivery **whose ACK has not been confirmed by the broker** as **eligible for redelivery**, even after database or API work finishes. ACK only after business commits, never ACK using an old channel's delivery tag, and protect side effects with idempotency/unique constraints or downstream idempotency keys.

In **Spring AMQP**, reconnecting lets `RabbitTemplate` and `@RabbitListener` resume operating, yet it **never restores certainty for in-flight operations**. Resilient designs combine **publisher confirms + mandatory returns, durable topology, transactional outboxes where needed, at-least-once delivery, consumer idempotency, bounded retries, and observability**. That is how correctness holds even when networks, brokers, or processes fail right on acknowledgment boundaries.

# Timeout or Connection Loss When the Publish Outcome Is Unknown

In the **Confirms and Returns** chapter of **SPRING_AMQP**, there is an especially critical scenario: a producer sends a message via **RabbitTemplate**, yet **a timeout or connection drop occurs before the publisher confirm arrives**. At that moment, the application does not know for sure whether RabbitMQ accepted the message.

If it does not resend, the event may be lost. If it resends, the consumer may receive the same event twice. This lesson explains the **ambiguous outcome** state, how to distinguish **publisher confirms** from **publisher returns**, how to use **CorrelationData** in Spring AMQP, and how to combine **transactional outbox**, retries, and idempotent consumers for reliable asynchronous processing.

> **Principle:** Not receiving a confirm ACK does not prove the message was lost. When the publisher does not know the outcome, preserve the send intent and **`eventId`**, record an **`UNKNOWN`** state, and retry safely under a controlled policy.

## 1. Distinguishing Publishing, Routing, and Business Processing

RabbitMQ uses exchanges, routing keys, and bindings to pick queues. Messages are later received by consumers; each leg has its own confirmation mechanism.

~~~mermaid
flowchart LR
    P["Producer<br/>RabbitTemplate"] -->|"basic.publish"| E{"Exchange"}
    E -->|"Binding matches routing key"| Q[("Queue")]
    Q -->|"Delivery"| C["Consumer<br/>@RabbitListener"]
    E -.->|"Publisher confirm ACK/NACK"| P
    E -.->|"Return if NO_ROUTE + mandatory"| P
    C -.->|"Consumer ACK/NACK"| Q
~~~

| Signal | Origin | Meaning | Does NOT guarantee |
|---|---|---|---|
| **Publisher confirm ACK** | Broker → publisher | Broker processed the publish per queue and delivery-mode semantics | Consumer completed business processing |
| **Publisher confirm NACK** | Broker/framework → publisher | Publish was not confirmed successfully; may need resending | That no side effects occurred anywhere |
| **Publisher return** | Broker → publisher | Message could not be routed under mandatory rules | Consumer processing status |
| **Consumer ACK** | Consumer → broker | A delivery was processed/acknowledged | Whether the producer received a publisher confirm |
| **No confirm received** | No final outcome observed | Broker may or may not have received the message | That the message was definitely lost |

**A publisher ACK does not mean the message entered the expected queue under every configuration.** If an exchange exists without a matching binding, the broker can still send a publisher ACK because it processed the publish. When **`mandatory=true`**, the broker emits **`basic.return`** before the ACK to tell the producer the message was unroutable.

If an exchange uses an **alternate exchange**, a message that fails to route on the primary exchange may route via the alternate exchange. When the alternate exchange handles the message, the producer may not receive a mandatory return. Therefore, inspect the actual topology when investigating misrouted messages.

## 2. Why Do Timeouts Create an Ambiguous Outcome?

Suppose Order Service emits `OrderPlaced` with eventId **evt-101**.

~~~mermaid
sequenceDiagram
    participant P as Order Service
    participant B as RabbitMQ
    participant Q as Queue
    P->>B: basic.publish(evt-101)
    B->>Q: Store message
    B--xP: Publisher confirm ACK lost on network drop
    Note over P: Confirm wait timeout<br/>Outcome UNKNOWN
    P->>B: Reconnect and resend evt-101
    B->>Q: Receives extra copy
    Note over Q: Queue may hold 2 deliveries<br/>with the same eventId
~~~

A connection can fail at multiple points:

1. **Before publish frames reach the broker:** RabbitMQ never received the message.
2. **After the broker receives it, before durable persistence:** outcome depends on queue type and broker state.
3. **After the broker receives and ACKs, before the ACK reaches the client:** broker has the message, yet the producer times out.
4. **After the broker routes and a consumer processes it, while the producer still sees no ACK:** retrying can repeat side effects if the consumer is not idempotent.

All four cases can look identical on the producer side: **timeout, connection reset, channel closed, or missing confirm**. Thus, a timeout only proves that **the publisher observed no final outcome within the wait window**, not whether the broker received the message.

### 2.1. Why Not Just Check the Queue Message Count?

Opening RabbitMQ Management UI or reading **Ready / Unacked** counts is insufficient to verify whether a specific event was published successfully. A consumer may already have received and ACKed it; the message may have been dead-lettered; the queue holds other messages; and `messageId` is not a globally unique historical lookup index guaranteed by the broker.

If you need to know whether **business processing** completed, maintain business-level status tracking. Publisher confirms do not replace consumer processing acknowledgements.

## 3. Designing Explicit Publish States

Do not collapse every failure into a single `FAILED` state.

| Observed outcome | Suggested state | Appropriate action |
|---|---|---|
| Confirm ACK and no return received | **CONFIRMED** | Complete the publish step per broker criteria |
| **`NO_ROUTE`** return (potentially paired with ACK) | **UNROUTABLE** | Inspect exchange, binding, key, and vhost |
| Confirm NACK | **NACKED** | Record reason, apply bounded retry |
| Timeout awaiting confirm | **UNKNOWN** | Keep event, schedule safe inspection/resend |
| Connection lost before confirm | **UNKNOWN** if no definitive signal | Keep event and retry carefully |
| Send throws exception without proving never sent | **UNKNOWN** | Preserve send intent to avoid data loss |
| Consumer finishes processing | **BUSINESS_COMPLETED** | Track via separate business state |

A state machine can be used:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Commit outbox
    PENDING --> IN_FLIGHT: Dispatcher publish
    IN_FLIGHT --> CONFIRMED: ACK and no return
    IN_FLIGHT --> UNROUTABLE: Basic return
    IN_FLIGHT --> NACKED: NACK
    IN_FLIGHT --> UNKNOWN: Timeout / disconnect
    UNKNOWN --> PENDING: Schedule resend
    NACKED --> PENDING: Retry per policy
    UNROUTABLE --> PENDING: Fix route then retry
    CONFIRMED --> [*]: Publish step complete
~~~

**`UNKNOWN` is not synonymous with definite `FAILED`.** In real applications, also persist **attemptNo, lastAttemptId, lastError, nextRetryAt**, and update timestamps. When a late confirm callback arrives, update only the matching attempt to avoid overwriting a newer send attempt's state.

## 4. Spring Boot Configuration for Correlated Confirms and Returns

Add the Spring AMQP starter to your Maven project:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

Sample configuration for a broker with matching user and virtual host:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: app_dev
    username: learn_amqp
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    requested-heartbeat: 30s
    connection-timeout: 10s
~~~

| Property | Effect |
|---|---|
| **publisher-confirm-type: correlated** | Pairs publisher ACK/NACK with each **CorrelationData** |
| **publisher-returns: true** | Enables receiving returned unroutable messages |
| **template.mandatory: true** | Instructs the broker to return messages reaching zero queues |
| **requested-heartbeat** | Helps detect some dead connections; **not a publisher confirm timeout** |
| **connection-timeout** | Wait limit for establishing a connection; **not a publish ACK timeout** |

Specify confirm timeouts in **code awaiting the result**, e.g., **`CompletableFuture.get(10, TimeUnit.SECONDS)`**. Ten seconds is merely illustrative; in production, measure broker latency, disk flush times, quorum replication, and network conditions before picking thresholds.

**Do not confuse timeouts:** `connection-timeout` governs connection setup; `receive-timeout` applies to certain synchronous receive calls; `reply-timeout` governs request/reply; the future timeout in these examples is how long the app waits for a **publisher confirm**.

Spring AMQP also has confirm type **`simple`**, suited to certain confirm-wait styles. This lesson uses **`correlated`** to track individual sends and combine return details. Never use AMQP transactions and publisher confirms on the same channel.

## 5. Event ID and Publish Attempt ID Are Two Distinct Keys

Each business event needs an identifier that stays **stable across all send attempts**:

| Key | Example | Purpose |
|---|---|---|
| **eventId** | evt-101 | Uniquely identifies the business event for idempotency |
| **publishAttemptId** | evt-101:2 | Pairs each send attempt with its confirm/callback |
| **correlationId** (if needed) | checkout-5001 | Links workflows or request/reply exchanges |

Example:

~~~text
Immutable Event ID: evt-101

Attempt 1: CorrelationData("evt-101:1")
Attempt 2: CorrelationData("evt-101:2")
Attempt 3: CorrelationData("evt-101:3")
~~~

**Keep the same `eventId` on retries**, because the broker may have received the message on an earlier attempt. **Create a new `CorrelationData` per attempt**, because Attempt 1's confirm could arrive late after Attempt 2 has started.

In modern Spring AMQP, **`CorrelationData.getFuture()`** returns a **`CompletableFuture`** holding **`CorrelationData.Confirm`**. When correlated confirms, returns, and mandatory are all enabled, **`CorrelationData.getReturn()`** indicates whether the message was returned, and is populated before the confirm future completes with the associated ACK.

## 6. Spring AMQP Example: Publishing and Waiting with a Bounded Confirm Timeout

### 6.1. Declaring the Test Topology

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConfirmDemoTopology {
    public static final String EXCHANGE = "orders.confirm-demo";
    public static final String ROUTING_KEY = "order.placed";
    public static final String QUEUE = "orders.confirm-demo.q";

    @Bean
    public Declarables topology() {
        DirectExchange exchange =
                new DirectExchange(EXCHANGE, true, false);
        Queue queue = QueueBuilder.durable(QUEUE).build();

        return new Declarables(
                exchange,
                queue,
                BindingBuilder.bind(queue)
                        .to(exchange)
                        .with(ROUTING_KEY)
        );
    }
}
~~~

In standard Spring Boot setups, `RabbitAdmin` auto-declares these resource beans if auto-declaration is enabled. **Durable exchanges and queues** survive restarts; protecting messages further requires persistence, confirms, and suitable queue types.

### 6.2. Sending JSON Bytes and Reading Confirm/Return

~~~java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmAwarePublisher {
    public enum Outcome {
        CONFIRMED, UNROUTABLE, NACKED, UNKNOWN
    }

    private final RabbitTemplate template;

    public ConfirmAwarePublisher(RabbitTemplate template) {
        this.template = template;
    }

    public Outcome sendAndWait(
            String eventId,
            String attemptId,
            byte[] jsonBytes) {
        Message message = MessageBuilder.withBody(jsonBytes)
                .setContentType(MessageProperties.CONTENT_TYPE_JSON)
                .setContentEncoding("UTF-8")
                .setMessageId(eventId)
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .build();

        CorrelationData data = new CorrelationData(attemptId);

        try {
            template.send(
                    ConfirmDemoTopology.EXCHANGE,
                    ConfirmDemoTopology.ROUTING_KEY,
                    message,
                    data
            );

            CorrelationData.Confirm confirm =
                    data.getFuture().get(10, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                return Outcome.NACKED;
            }
            if (data.getReturn() != null) {
                return Outcome.UNROUTABLE;
            }
            return Outcome.CONFIRMED;

        } catch (TimeoutException ex) {
            return Outcome.UNKNOWN;
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            return Outcome.UNKNOWN;
        } catch (ExecutionException | AmqpException ex) {
            return Outcome.UNKNOWN;
        }
    }
}
~~~

Explanation:

- **CONFIRMED**: ACK received and no return under active settings; broker confirmed publish handling under its semantics.
- **UNROUTABLE**: Mandatory return observed; typically requires fixing bindings, routing keys, or topology.
- **NACKED**: Negative confirm; record the reason to investigate and retry.
- **UNKNOWN**: Wait expired or error lacked enough information to conclude the broker never received the message.

**`get(10, TimeUnit.SECONDS)` timing out does not cancel the message on the broker.** The future may still complete after the method returns `UNKNOWN`. This is an easy-to-follow synchronous example; avoid blocking per message like this in high-throughput publish paths.

To log root causes, use **`confirm.getReason()`** on NACK and **`data.getReturn().getReplyText()`** on return. For other errors, record exception details alongside `eventId`/`attemptId`. Never store only the enum and discard diagnostic context.

### 6.3. Asynchronous Alternative with Future Callbacks

Instead of blocking threads awaiting confirms, a dispatcher can handle outcomes asynchronously:

~~~java
CorrelationData data = new CorrelationData(attemptId);

template.send(
        ConfirmDemoTopology.EXCHANGE,
        ConfirmDemoTopology.ROUTING_KEY,
        message,
        data
);

data.getFuture().whenComplete((confirm, error) -> {
    if (error != null) {
        // Record UNKNOWN for the exact attemptId.
        return;
    }
    if (!confirm.isAck()) {
        // Record NACKED and confirm.getReason().
        return;
    }
    if (data.getReturn() != null) {
        // Record UNROUTABLE and return.getReplyText().
        return;
    }
    // Record CONFIRMED for the exact attemptId.
});
~~~

The snippet above is an **illustrative fragment** referencing variables initialized on the send path. In a real application, each branch should invoke an outbox state service **conditioned on `attemptId`** with its own error handling.

Only perform brief work inside callbacks. Spring AMQP supports **one `ConfirmCallback` and one `ReturnsCallback` per `RabbitTemplate`**; if multiple components call setters, later ones overwrite earlier ones. `CorrelationData` futures work well per event, or you can build a centralized callback dispatcher.

If using a return callback, avoid prolonged blocking logic. Spring AMQP documentation specifies that returns are processed before confirms in correlated mode, with timing caveats if a return callback stalls too long. Do not let a heavy callback delay confirm delivery for other messages.

## 7. Why Can a Publisher ACK Accompany `NO_ROUTE`?

Try publishing to:

~~~text
Exchange: orders.confirm-demo
Routing key: order.unknown
Mandatory: true
Existing binding: order.placed -> orders.confirm-demo.q
~~~

The exchange exists, but no binding matches. RabbitMQ can emit:

~~~text
basic.return: 312 NO_ROUTE
basic.ack: publisher confirm
~~~

**Both return and ACK can be accurate.** The ACK states the broker processed the publish; the return states no queue received the message under routing.

| Situation | Confirm | Return | Interpretation |
|---|---|---|---|
| Valid exchange, key matches queue | Usually ACK | No | Broker accepted message |
| Valid exchange, key misses, mandatory=true | Usually ACK | **NO_ROUTE** | Message returned |
| Key misses, mandatory=false | ACK may arrive | No | Message may be dropped silently |
| Exchange does not exist | Channel error, possible framework NACK | Not a normal NO_ROUTE | Broken topology |
| Network lost before confirm | No clear outcome | Uncertain | UNKNOWN |
| Alternate exchange routes it | May ACK | May be absent | Message took the alternate exchange path |

Thus, logic that **only checks `confirm.isAck()` to mark publish success** misses returned messages. Always inspect **returns alongside confirms**.

If the return is `NO_ROUTE`, immediately retrying the same message without changing topology only repeats the error. Stop and inspect the exchange, bindings, routing key, virtual host, and permissions before replaying.

## 8. Confirm Timeouts Differ from HTTP and Request/Reply Timeouts

An application can have multiple timeout settings:

| Limit | Meaning |
|---|---|
| **spring.rabbitmq.connection-timeout** | Wait limit for establishing a connection |
| **spring.rabbitmq.requested-heartbeat** | Helps detect dead connections |
| **CorrelationData future.get(timeout)** | Application wait limit for a publisher confirm |
| **RabbitTemplate receive-timeout** | Wait limit on certain synchronous receive calls |
| **RabbitTemplate reply-timeout** | Wait limit for replies in request/reply |
| **HTTP timeout** | How long an HTTP client waits for an API response |

Suppose an HTTP client calls **POST /orders**, Order Service saves the order, and publishes `OrderPlaced`. If both the HTTP timeout and publisher confirm timeout fire, you may get **two retry sources**:

1. The HTTP client resends **POST /orders**.
2. The outbox dispatcher resends the unconfirmed **OrderPlaced**.

Therefore, two protections are required:

- **Request idempotency key** so the same HTTP request does not create two orders.
- **`eventId`/idempotency key** so the consumer does not create two invoices from a resent event.

None of the timeouts in the table eliminates the possibility that the broker already received the message while the confirm went unobserved.

## 9. Transactional Outbox: Preserving Send Intent Across Crashes and Reconnects

### 9.1. The Problem with Publishing Directly After DB Commit

~~~text
1. INSERT order
2. COMMIT
3. RabbitTemplate.send(OrderPlaced)
4. Receive publisher confirm
~~~

If the process crashes after **COMMIT** and before **send**, the order is persisted yet the event is never emitted. If it crashes after **send** and before confirm, publish status is uncertain.

Putting the send call inside a Spring **`@Transactional`** method does not automatically create a distributed transaction across the database and RabbitMQ. A regular DB transaction cannot make broker and database commit atomically via that annotation alone.

### 9.2. Saving the Order and Outbox Row in the Same DB Transaction

~~~mermaid
flowchart TD
    R["POST /orders"] --> T["DB transaction"]
    T --> O["INSERT orders"]
    T --> E["INSERT outbox_event<br/>eventId, payload, status=PENDING"]
    O --> C["COMMIT"]
    E --> C
    C --> D["Outbox dispatcher"]
    D --> P["RabbitTemplate.send"]
    P --> A{"Confirm / return"}
    A -->|"ACK, no return"| OK["CONFIRMED"]
    A -->|"NO_ROUTE"| NR["UNROUTABLE"]
    A -->|"NACK"| NK["NACKED -> retry"]
    A -->|"Timeout/disconnect"| U["UNKNOWN -> retry"]
~~~

Persisted record:

~~~text
outbox_event
  event_id             evt-101
  event_type           order.placed
  payload_json         {"orderId":"ord-101", ...}
  exchange_name        orders.confirm-demo
  routing_key          order.placed
  status               UNKNOWN
  attempt_no           2
  last_attempt_id      evt-101:2
  next_retry_at        2026-11-26T03:00:00Z
  last_error           confirm_timeout
~~~

Workflow:

1. In one DB transaction, persist business data **and** the outbox record.
2. Dispatcher claims `PENDING` events using a **lease** or concurrency control if multiple instances run.
3. Send the message while keeping `eventId` constant in the payload or `messageId`.
4. Correlate outcomes using **`publishAttemptId`**.
5. Mark **CONFIRMED** only when publisher ACK arrives with no return under configured rules.
6. On `UNKNOWN`/`NACKED`, keep the record for bounded retries with backoff.
7. On `UNROUTABLE`, investigate topology and then replay.

If the process crashes before sending, the outbox row survives. If the broker received the message while the confirm was lost, the outbox row triggers a resend; thus **consumers must still be idempotent**.

### 9.3. Late Callbacks Must Never Overwrite Newer Attempts

Suppose Attempt 1 times out; the dispatcher starts Attempt 2; then Attempt 1's confirm arrives late. If the callback updates solely by `eventId`, it could overwrite the newer attempt's state.

Use conditional updates, for example:

~~~sql
UPDATE outbox_event
SET status = 'CONFIRMED'
WHERE event_id = :eventId
  AND last_attempt_id = :attemptId
  AND status IN ('IN_FLIGHT', 'UNKNOWN');
~~~

If zero rows are updated, the callback arrived too late or belonged to a superseded attempt. Log/record metrics accordingly rather than overwriting unconditionally.

**Ignoring a stale callback does not prove that earlier attempt never reached the broker.** That is why deduplication must still be enforced at the consumer. In multi-dispatcher deployments, also add versions/leases to handle race conditions beyond this example's scope.

## 10. Idempotent Consumers When Producers Resend

RabbitMQ does not deduplicate messages by **`messageId`** by default. Two publishes of the same `eventId` can yield two deliveries.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as Queue
    participant C as Billing consumer
    participant DB as Database
    P->>Q: evt-101 attempt 1
    P->>Q: evt-101 attempt 2
    Q->>C: Delivery 1
    C->>DB: Transaction: marker evt-101 + invoice
    C->>Q: ACK
    Q->>C: Delivery 2
    C->>DB: evt-101 already processed
    C->>Q: ACK, no new invoice created
~~~

On the consumer side, maintain a **`processed_event`** table with a unique constraint on `eventId`, or on **`consumerGroup + eventId`** if multiple independent consumer groups process the same event.

Processing flow:

1. Open a transaction.
2. Check/insert the idempotency marker backed by a unique constraint.
3. If already processed, skip side effects and return normally to ACK.
4. Otherwise, execute business logic and record the marker in the same transaction.
5. Commit first, then let the container ACK.

Listener boundary example:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {
    private final BillingService billingService;

    public BillingListener(BillingService billingService) {
        this.billingService = billingService;
    }

    @RabbitListener(queues = ConfirmDemoTopology.QUEUE)
    public void onOrderPlaced(Message message) {
        if (!MessageProperties.CONTENT_TYPE_JSON.equals(
                message.getMessageProperties().getContentType())) {
            throw new IllegalArgumentException("Expected JSON payload");
        }
        // Demo contract specifies UTF-8 JSON body.
        String jsonPayload = new String(
                message.getBody(), StandardCharsets.UTF_8);

        // Service must parse eventId, validate JSON,
        // and execute transaction + idempotency.
        billingService.processIdempotently(jsonPayload);
    }
}
~~~

**`BillingService`** is the business service you implement. The listener accepts raw **`Message`** to decode UTF-8 JSON bytes; if a shared JSON `MessageConverter` is configured on both producer and consumer, the listener can also accept an appropriate DTO.

For external side effects such as payments, writing a DB marker and then calling an HTTP API is still not crash-safe between those two steps. Use the external system's idempotency key or an additional workflow/outbox design.

## 11. Bounded Retries and Error Classification

Do not retry every failure on the same schedule.

| Outcome | Handling approach |
|---|---|
| **UNKNOWN** | Keep outbox row, generate new `attemptId`, retry same `eventId` |
| **NACKED** | Inspect reason, apply bounded retry or alert |
| **UNROUTABLE / NO_ROUTE** | Inspect routing key, binding, exchange, vhost, permissions; fix then replay |
| **Non-existent exchange** | Investigate topology and channel exceptions; do not loop publishes indefinitely |
| **Resource alarm / overloaded broker** | Throttle in-flight count, apply backoff, check disk/memory/network |
| **CONFIRMED** | Mark publish step done; do not infer consumer ACK |

Illustrative retry schedule:

~~~text
Attempt 1: send
Attempt 2: after 5 seconds + jitter
Attempt 3: after 30 seconds + jitter
Attempt 4: after 2 minutes + jitter
Past limit: NEEDS_ATTENTION, retain event and alert operators
~~~

Use **exponential backoff**, **jitter**, concurrency caps, and max-attempt limits so recovering instances do not stampede the broker. Preserve the committed **`eventId` and payload**, never minting a fresh event per retry.

Some applications retain events in an attention-required state instead of dropping `UNKNOWN` records after a few tries. Retention and replay decisions must follow business requirements.

## 12. Publisher Confirms and Data Durability

Guarantees also depend on topology:

- **Persistent message + durable queue:** Confirm is emitted under appropriate durable storage criteria, unlike sending to a transient non-durable queue.
- **Quorum queue:** Confirm reflects quorum acceptance/replication mechanics; producers need not infer it from consumer count.
- **Transient message or non-durable queue:** Confirms do not make messages survive arbitrary broker restarts.
- **One exchange routing to multiple queues:** Broker handles queue semantics across all matched queues before confirming.

Reliable design therefore combines **queue type, durability, persistent delivery mode, publisher confirms/returns, retries, consumer ACKs, and idempotency**.

**Publisher confirms do not guarantee exactly-once business processing.** Lost confirms cause producer retransmissions; the broker can deliver duplicates. Consumer ACKs can also be lost after business work commits.

## 13. Observable Hands-On Labs

### 13.1. Normal ACK

1. Enable confirms/returns/mandatory as in section 4.
2. Create section 6's topology and publish eventId **evt-ok-1** with routing key **order.placed**.
3. Observe the future complete with confirm ACK and `getReturn()` as null.
4. Check the message entering the queue; if a consumer is running, observe processing.
5. Explicitly distinguish **publisher ACK** and **consumer ACK** as two separate outcomes.

### 13.2. Unroutable Yet Still ACKed

1. Publish to the valid exchange with key **order.unknown**.
2. Leave no binding for this key.
3. Observe **`312 NO_ROUTE`** return when `mandatory=true`.
4. Observe the publisher ACK potentially arriving after the return.
5. Verify the app logs **`UNROUTABLE`**, not `CONFIRMED`.

### 13.3. Non-Existent Exchange

1. Publish to undeclared exchange **orders.missing.exchange**.
2. Observe channel error and cause; correlated future may receive NACK/framework error.
3. Do not confuse with `NO_ROUTE` on an existing exchange.
4. Retain the event in the outbox to fix topology and replay safely.

### 13.4. Connection Loss Before Confirm

1. In a test environment, save outbox eventId **evt-ambiguous-1** before sending.
2. Interrupt the connection mid-publish to reproduce a missing confirm.
3. When no outcome is observed, record **`UNKNOWN`**—do not claim the message was lost.
4. Reconnect and resend the same `eventId` with a fresh `CorrelationData` attempt.
5. Observe the consumer potentially receiving one or more copies depending on failure timing.
6. Verify idempotency: business side effects run only once.

This test is timing-sensitive. If the confirm arrives before the disconnect, record that outcome rather than assuming `UNKNOWN` handling is broken.

### 13.5. Delayed Confirms

1. Set up a suitable test queue and use a short confirm wait threshold.
2. Introduce controlled network/broker latency in the test environment.
3. Observe the future remaining incomplete past the wait threshold and completing later.
4. Verify the stale callback does not overwrite a newer attempt.
5. Monitor confirm latency and `UNKNOWN` rates instead of retrying infinitely.

## 14. Metrics and Incident Troubleshooting

| Metric or log | Question answered |
|---|---|
| **publisher_confirm_ack_total** | How many attempts did the broker ACK? |
| **publisher_confirm_nack_total** | How many NACKs occurred? |
| **publisher_return_total** | How many `NO_ROUTE` messages occurred? |
| **publisher_unknown_total** | How many attempts timed out or lost connection? |
| **publisher_confirm_latency** | How long do confirms take? |
| **outbox_pending / oldest_age** | How long have unfinished events been waiting? |
| **publish_retry_total** | Are retries spinning too fast? |
| **consumer_duplicate_skipped_total** | How many duplicates did idempotency skip? |
| **Ready, Unacked, Consumers** | Is the queue backed up or are workers stalled? |
| **DLQ depth** | Are business or schema failures persisting? |

Structured log example:

~~~text
eventId=evt-101
attemptId=evt-101:2
exchange=orders.confirm-demo
routingKey=order.placed
outcome=UNKNOWN
reason=confirm_timeout
elapsedMs=10000
~~~

Log **`eventId`, `attemptId`, `exchange`, `routingKey`, `return reason`, and `confirm latency`**, while avoiding raw payloads containing personal or sensitive data. If `UNKNOWN` spikes, inspect network, disk I/O, resource alarms, queue types, in-flight volume, and timeouts before accelerating retries.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Timeout means broker never received it | Duplicate sends on retry | Use `UNKNOWN` and idempotent consumers |
| Timeout means broker already received it | Dropped events | Retain in outbox until confirmed |
| Publisher ACK means consumer finished | Conflating confirmation scopes | Separate confirms from consumer ACKs |
| Checking only `confirm.isAck()` | Misses `NO_ROUTE` | Also check `CorrelationData.getReturn()` |
| Disabling mandatory/returns | Unroutables silently dropped | Enable returns + mandatory with confirms |
| Minting a new `eventId` on retry | Deduplication fails to recognize copies | Keep `eventId`, rotate `attemptId` |
| Keeping pending events only in RAM | Crash loses send intent | Transactional outbox |
| Publishing in DB `@Transactional` thinking it's atomic | DB and broker don't share one transaction | Transactional outbox |
| Stale callback overwrites newer attempt | Corrupted publish state | Conditional update keyed by attempt |
| Retrying `NO_ROUTE` continuously | Repeats broken config error | Fix topology before replaying |
| Non-idempotent consumer | Side effects applied repeatedly | Unique constraint and transaction |
| Synchronously awaiting confirm per message at high load | Low throughput | Async futures/callbacks and outbox dispatcher |

## 16. Self-Assessment Questions

1. The broker received the message, but the confirm ACK was lost. Can the publisher definitively verify the result by reading the queue's `Ready` count? Why or why not?
2. With confirm ACK and a `NO_ROUTE` mandatory return, is the right state `CONFIRMED` or `UNROUTABLE`?
3. Why cannot publisher confirms and consumer ACKs substitute for each other?
4. Why must `eventId` stay constant across retries while `CorrelationData.id` changes per attempt?
5. If Attempt 1's confirm callback arrives after Attempt 2 has started, how do you prevent corrupting outbox state?
6. Which failure window between database commit and publishing does a transactional outbox close?
7. If a consumer receives two deliveries with the same `eventId`, how must you design the transaction and unique constraint so only one invoice is created?
8. Why is retrying on `NO_ROUTE` without changing bindings usually pointless?

### Applied Exercise

Design a service emitting **`OrderPlaced`** with fields **`eventId`, `orderId`, `createdAt`**. Save the order and outbox row in the same database transaction; have a dispatcher send JSON with `messageId=eventId`; update status from correlated confirms/returns; retry `UNKNOWN` with backoff; and have a Billing consumer use `eventId` for idempotency. Simulate losing connection mid-publish and document at least two valid possibilities: **the message never reached the broker** or **the message arrived while the confirm was lost**.

## 17. Key Takeaways

- **Publisher ACK** is broker confirmation of publish handling, **not** proof of business consumer completion.
- **Mandatory returns** can accompany publisher ACKs; producers must inspect **both confirms and returns**.
- **Timeouts or disconnects before confirm leave an uncertain outcome**. Never assume guaranteed success or definite failure.
- **`CorrelationData`** binds one publish attempt to its confirm/return; **`eventId`** stays stable across retries.
- **Transactional outbox** preserves publish intent across process crashes and disconnects.
- **Idempotent consumers** handle potential duplicates when producers resend unconfirmed messages.
- Reliable systems combine **`RabbitTemplate`**, **`@RabbitListener`**, exchanges/queues/bindings, publisher confirms/returns, ACKs, retries, dead-lettering, and observability.

### Official References

- [RabbitMQ — Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher ACK/NACK and confirmation scope limits.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): lost confirms, retransmissions, and deduplication.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): network error handling and confirm timeouts.
- [Spring AMQP — Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, futures, and returns.
- [RabbitMQ — Reliable Publishing with Publisher Confirms](https://www.rabbitmq.com/tutorials/tutorial-seven-java): confirm waiting strategies and async handling.

# Setting Timeouts and Handling Uncertain Publish Outcomes

In asynchronous messaging with RabbitMQ, calling `basic.publish` **does not mean** the message was definitely received, durably persisted, routed to a queue, or processed by a consumer. The network can drop right as the publisher awaits a **publisher confirm**, the broker can apply **flow control** due to resource exhaustion, or the application can exceed its request deadline before receiving a result. In those moments, **not receiving a confirmation does not mean the message was definitely not sent**.

This lesson belongs to the **Message Publishing** chapter in module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. It focuses on **setting sensible timeouts** and handling **uncertain/ambiguous publish outcomes** when building systems using exchanges, queues, bindings, routing, the RabbitMQ Java Client, or Spring AMQP. Mechanisms including publisher confirms, mandatory returns, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations are connected so learners understand precisely what each mechanism can guarantee.

After this lesson, you will be able to:

- Distinguish **connection timeout, handshake timeout, heartbeat, publish-confirm timeout, blocked connection, and business deadline**.
- Explain why **confirm wait timeout** does not mean **publisher NACK** or **the message never reached the broker**.
- Separate **confirmed**, **returned/unroutable**, **nacked**, **unknown**, and **consumer-processed** outcomes.
- Write Java/Spring AMQP publishers with timeouts, exception handling, publisher confirms, and mandatory returns.
- Design **transactional outbox, bounded retries, stable event IDs, and idempotent consumers** to handle uncertain states.
- Observe broker status, quorum queues, resource alarms, and draft a runbook for ambiguous publish outcomes.

## 1. The hardest problem: publishers cannot always know what the broker did

Suppose Order Service creates order `O-1001` in its database and wants to emit event `orders.created` via topic exchange `orders.events`. After calling `basic.publish`, there is an interval while the message traverses the network, is routed by the broker, and may be written into a queue. A **publisher confirm** is the signal the broker sends back afterward when confirm mode is enabled.

```mermaid
sequenceDiagram
    participant P as Order Service / Publisher
    participant N as TCP/TLS
    participant R as RabbitMQ
    participant Q as billing.orders
    P->>N: basic.publish + properties + body
    N->>R: Transmit AMQP frames
    R->>Q: Route and handle message persistence
    R-->>N: basic.ack (publisher confirm)
    Note over N,P: Connection may drop or timeout may expire
    N--xP: Confirm fails to reach app
    P->>P: Publish outcome = UNKNOWN
    Note over P,Q: Queue may already have received the message
```

From the publisher's perspective, both scenarios below can appear as a **timeout**:

1. The message **never reached the broker** due to network error, congestion, or closed socket.
2. The message **reached the broker and entered the queue**, yet the confirm was delayed/lost before the client observed it.

If an application assumes timeout means "not sent" and republishes immediately, the same event can enter the queue **twice**. If it assumes timeout means "sent," the event can be **dropped** if the broker never received it. Therefore, **unknown** is a state that must be explicitly designed for, not a minor edge case to ignore.

### Do not equate four levels of success

| Level | Observable signal | Reasonable conclusion | Not yet proven |
| --- | --- | --- | --- |
| **Publish API returned** | `basicPublish(...)` or `RabbitTemplate.send(...)` returns normally | Send call completed on client side per API | Broker received/routed/persisted message |
| **Broker confirmed publish** | Publisher confirm ACK | Broker confirmed publish handling per RabbitMQ semantics | All consumers completed business processing |
| **Destination queue exists** | No `basic.return` under `mandatory` with working returns | Publish routed per mandatory criteria when paired with proper confirm signal | Specific queue/consumer committed |
| **Consumer finished processing** | Business app reports completion and consumer ACKs at right moment | Work reached app-defined completion | Consumer groups on other queues also finished |

**Note:** a publisher confirm ACK **can accompany `basic.return`** when a message routes to no queue. Never use confirm alone to conclude "reached queue," especially when `mandatory=true` is needed.

## 2. Timeout types commonly confused with one another

There is no single "RabbitMQ timeout" covering every scenario. Each layer bounds a different wait, with its own recovery and impact.

| Timeout / limit layer | Waiting for what? | Example config / mechanism | When exceeded |
| --- | --- | --- | --- |
| **TCP connection timeout** | Socket setup to broker or load balancer | `ConnectionFactory.setConnectionTimeout(...)` in Java Client | No AMQP connection yet; inspect network/DNS/port |
| **TLS/AMQP handshake timeout** | TLS handshake, AMQP protocol, auth, and connection open | Depends on Java Client, broker, and TLS stack config | Connection not yet ready to publish |
| **Heartbeat** | Detecting connections silent beyond heartbeat interval | `requestedHeartbeat`, negotiated with broker | Detects dead connection; **does not determine per-publish outcomes** |
| **Channel RPC timeout** | Waiting on responses to channel RPC calls like declare | `setChannelRpcTimeout(...)` where supported | Not a publisher confirm timeout |
| **Publisher confirm timeout** | Waiting for `basic.ack`/`basic.nack` in confirm mode | `waitForConfirmsOrDie(timeout)` or Spring future/callback | Unconfirmed publishes become **unknown outcome** |
| **Application deadline** | Time budget for an HTTP request/business job | App-defined timeout | Request expires even while publisher may still be sending or awaiting late confirm |
| **Broker resource flow control** | Broker blocks/throttles publishes due to alarm | `connection.blocked`, memory/disk alarms | Does not automatically close connection; publishes may hang/slow |
| **Consumer ACK timeout** | Broker waiting for consumer to ack a delivery | Broker-side acknowledgement timeout config | Can close the **consumer channel**; not a publisher timeout |

Values in the table belong to **different layers**. For example, `setConnectionTimeout(10000)` does not mean every publish finishes in 10 seconds. An already-open connection can still encounter resource alarms, slow routing, delayed confirms, or node failover.

### Choose timeouts by business requirement, not arbitrary numbers

A timeout plan should answer:

1. **Request budget:** how long at most can an endpoint/job wait?
2. **Connection budget:** how long to establish connections and try alternate nodes?
3. **Publish confirmation budget:** normal confirm latency and tail latencies (p95/p99) of your workload?
4. **Retry budget:** how much time and how many attempts before handing off to background processing?
5. **Backpressure budget:** when the broker blocks publishers, how many waiting events can the app retain in memory?
6. **Business SLA:** after how long without confirmation must an alert fire instead of merely retrying?

Illustrative example for a service not needing an immediate synchronous broker response:

```text
HTTP request:
  - Commit order + outbox in a DB transaction.
  - Return response once commit succeeds.

Outbox worker:
  - Connect to broker with its own configured timeouts.
  - Publish with stable eventId.
  - Wait for confirm within a 5-second attempt budget.
  - On timeout: record UNKNOWN state and retry with backoff.
  - On persistent failure: alert and handle operationally.
```

**Five seconds is only an illustrative value, not a fixed recommendation for every RabbitMQ cluster.** Over high-latency links, recovering quorum queue replicas, busy disks, or large publisher batches, measure first before setting timeouts. Too tight a timeout causes unnecessary retries and adds load to the broker; too loose a timeout ties up connections/threads/events and delays incident detection.

### Heartbeat is not a message confirmation timer

Heartbeats detect unresponsive connections. They **do not tell you whether event M was persisted**. A publisher can receive healthy heartbeats while messages go unroutable; conversely, a heartbeat timeout can occur after a message was already saved in a queue. Never treat `setRequestedHeartbeat(30)` as "the publisher will know the outcome within 30 seconds."

## 3. Four publish outcomes to handle differently

| Observed app outcome | Typical signal | Assessment | Recommended action |
| --- | --- | --- | --- |
| **CONFIRMED** | Publisher confirm ACK, return/routing verified | Broker confirmed publish handling; not consumer completion | Record broker-confirmed; await downstream work if required |
| **RETURNED / UNROUTABLE** | `basic.return` when `mandatory=true` | Reached no destination queue under mandatory criteria | Fix topology, routing key/vhost/permissions; keep event to resend after fix |
| **NACKED** | Publisher confirm NACK | Broker reported publish was not confirmed successfully | Log error, diagnose broker, controlled retry; never assume exactly-once |
| **UNKNOWN** | Confirm wait expired, connection lost, process crashed mid-send, unverified I/O error | **Uncertain** whether broker received/persisted | Retain event in outbox, reconcile late confirms if any, retry with same event ID and idempotent consumer |

While awaiting confirm, a `channel.close` from error `404` (missing exchange) provides a clearer cause than a network timeout. Still, if earlier unconfirmed publishes exist on the same channel, evaluate each message by actual signals; **do not assume all failed to reach the broker**.

### `basic.return`, publisher NACK, and timeout are three separate events

- `basic.return` describes a **queue routing issue** under `mandatory`. The broker typically sends return **before publisher confirm ACK** for that publish.
- Publisher `basic.nack` describes a **negative outcome** from the broker in confirm mode; it **does not mean the same thing** as a consumer calling `basic.nack` to reject a delivery.
- **Timeout** merely states **the client saw no result within its wait window**. It is neither proof the broker sent NACK nor a guarantee the broker will discard the message.

With exchanges configured with an **alternate exchange (AE)**, unmatched messages can route through the AE. Whether a return fires must be understood per the **final routing outcome** and actual topology; never assume every message missing a primary binding is returned.

## 4. A timeout does not cancel the publish

A common misconception is: "`waitForConfirmsOrDie(5000)` threw `TimeoutException`, so the broker definitely dropped the message." False. The timeout is a **client-side** wait limit; the broker can continue processing the message and send a confirm late. The client may have closed its connection and missed that confirm, or the callback may arrive after request logic marked a timeout.

```mermaid
flowchart TD
    START["Outbox event READY"] --> SENDING["Publish attempt IN_FLIGHT"]
    SENDING -->|"basic.return"| RETURNED["ROUTING_FAILED"]
    SENDING -->|"confirm NACK"| NACK["NACKED"]
    SENDING -->|"confirm ACK + no return"| CONFIRM["BROKER_CONFIRMED"]
    SENDING -->|"timeout / lost signal"| UNKNOWN["UNKNOWN"]
    RETURNED --> FIX["Check topology, retry after fix"]
    NACK --> BACKOFF["Retry with backoff"]
    UNKNOWN --> BACKOFF
    BACKOFF --> SENDING
    CONFIRM --> DOWNSTREAM["Monitor consumer/business separately"]
```

The diagram depicts **observable states**, not a rigid finite-state machine usable without handling callback races. A publish can be **returned and still confirm-ACKed**. If a late ACK arrives after logic assigned `UNKNOWN`, reconcile by **attempt ID** rather than blindly overwriting the status of a newer attempt.

**Specifically:**

- **Closing a channel after timeout** may free resources; it **does not recall** a message that already reached the broker.
- **Resending a message** is a new publish with a new confirm sequence; the broker may receive **both copies**.
- **An HTTP request timing out** does not necessarily stop a background publisher or cancel the message.
- **Increasing timeouts** reduces false alarms under high latency, yet cannot eliminate the uncertain window when network/process failures strike at the exact moment.

## 5. RabbitMQ Java Client example: confirm wait timeout

This example uses AMQP 0-9-1, declares a demo topology, and publishes UTF-8 JSON with `mandatory=true`. It demonstrates three signal sources: **return**, **publisher confirm**, and **timeout**. Run on a test broker; do not use demo queue names as-is in production.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public class ConfirmTimeoutExample {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setConnectionTimeout(10_000);    // TCP connection.
        factory.setRequestedHeartbeat(30);       // Heartbeat, not confirm timeout.
        // Configure actual vhost, credentials, and TLS in deployment.

        final String eventId = "event-O-1001-created"; // Keep stable across retries.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    "orders.events.demo", BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(
                    "billing.orders.demo", true, false, false, null);
            channel.queueBind(
                    "billing.orders.demo", "orders.events.demo", "orders.created");

            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener((code, reason, exchange, key, props, body) -> {
                returned.set(true);
                // Do not print body which may hold sensitive data.
                System.err.println("RETURN " + code + " " + reason
                        + " exchange=" + exchange + " key=" + key);
            });

            channel.confirmSelect();

            byte[] body = """
                    {"eventId":"event-O-1001-created",
                     "eventType":"orders.created",
                     "data":{"orderId":"O-1001"}}
                    """.getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                    .contentType("application/json")
                    .contentEncoding("UTF-8")
                    .deliveryMode(2)
                    .messageId(eventId)
                    .headers(Map.of("schema-version", 1))
                    .build();

            // Single publish to clearly illustrate return/confirm interaction.
            channel.basicPublish(
                    "orders.events.demo", "orders.created", true, props, body);

            try {
                channel.waitForConfirmsOrDie(5_000L);

                if (returned.get()) {
                    System.out.println("ROUTING_FAILED: broker returned the message");
                } else {
                    System.out.println("BROKER_CONFIRMED: consumer still not guaranteed finished");
                }
            } catch (TimeoutException timeout) {
                System.err.println("UNKNOWN: no confirm received within 5 seconds");
                // Production: persist event state in outbox, retry with backoff.
                // DO NOT claim the message never entered the queue.
            } catch (IOException io) {
                System.err.println("PUBLISH_FAILED_OR_UNKNOWN: " + io.getClass());
                // Must classify shutdown/NACK/I/O by exact cause.
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                System.err.println("UNKNOWN: waiting thread interrupted");
            }
        }
    }
}
```

The code uses **Java text blocks (Java 15+)** and the `waitForConfirmsOrDie(long timeout)` overload of RabbitMQ Java Client. Verify exception/callback signatures against your project's library version. The demo chooses **one publish on one channel**; in concurrent multi-message apps, `waitForConfirmsOrDie` waits for **outstanding publishes on the channel** and does not tell you which event got which confirm without dedicated tracking.

**Intentional limitations of the example:**

1. Does not build a real **transactional outbox**; console logs are illustrative and do not survive process crashes.
2. `AtomicBoolean` suffices for **one message**, not for correlating returns/confirms across multiple publishes, especially with late callbacks.
3. `mandatory=true` needs a return listener and proper return-before-confirm handling per library. Real systems must track each publish/attempt and callback outcome rather than checking one global flag.
4. Catching `IOException` cannot prove a single cause automatically: it could be channel shutdown, an API error from NACK, or an I/O fault. Inspect shutdown signals/logs and **keep `UNKNOWN` whenever the outcome is unproven**.
5. Even after a message receives broker confirm, the Billing consumer can still hit DB failures, redeliveries, or DLQ; that belongs to the **post-publish** lifecycle.

### Asynchronous tracking for high throughput

Do not block a thread per message with `waitForConfirmsOrDie` under high throughput. RabbitMQ Java Client provides **asynchronous publisher confirms**. For each channel in confirm mode:

- Before publishing, grab the **sequence number** for the next publish, e.g., `channel.getNextPublishSeqNo()`, and map it to the **attempt ID** and event ID.
- Register `ConfirmListener` for ACK/NACK. When a callback has `multiple=true`, the delivery tag confirms **a range of sequence numbers up through that tag**, not just one message.
- Use an appropriate concurrent data structure to clear confirmed `pending` items; enforce **per-attempt or batch timeouts**.
- Track `basic.return` separately via client- and architecture-appropriate correlation; **confirm ACK never overwrites unroutable status**.
- On channel/connection shutdown, unresolved `pending` entries must enter **reconciliation/`UNKNOWN` handling**, rather than being discarded as succeeded.

A state-tracking model:

```text
eventId = evt-123         // Business ID: stable across retries.
attemptId = evt-123:4     // Fourth send attempt: distinct from prior ones.
channelSeqNo = 37         // Meaningful only within this specific channel.

pending[(channelIdentity, 37)] = attemptId
attempt[attemptId] = IN_FLIGHT

confirm ACK seq=37  -> attempt ACKED per broker signal
return of attempt   -> attempt UNROUTABLE, never mark routed successfully
timeout seq=37      -> attempt UNKNOWN, event remains in outbox
```

**Note:** `deliveryTag` in publisher confirm callbacks is the publish sequence number on the **publisher channel**; it is not the consumer `deliveryTag` used for `basicAck`. Never mix the two tags or reuse old tags after opening a new channel.

## 6. Spring AMQP: bounding `CorrelationData` wait time

Spring AMQP provides `RabbitTemplate`, correlated publisher confirms, and publisher returns. When enabled, `CorrelationData` can hold a **confirmation future** and **returned message info** for the app to classify an attempt's outcome.

Example Spring Boot configuration:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5671
    ssl:
      enabled: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

**Note:** this is an illustrative skeleton, not a complete production TLS configuration. Verify CA/truststore, hostname/certificate verification, vhost, credentials, secret management, and your exact Spring Boot/Spring AMQP version. `publisher-returns=true` and `mandatory=true` detect unroutables; **confirm mode** provides broker publish handling status.

### Example attempt with an explicit deadline

The snippet below uses `CorrelationData.getFuture()` available in Spring AMQP versions supporting correlated confirms. It **returns attempt status** and does not delete the event from the outbox if waiting times out.

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmAwarePublisher {
    private final RabbitTemplate rabbitTemplate;

    public ConfirmAwarePublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public enum AttemptResult {
        BROKER_CONFIRMED, ROUTING_FAILED, NACKED, UNKNOWN
    }

    public AttemptResult sendAttempt(String eventId, int attemptNumber,
                                     String validatedJson) {
        byte[] body = validatedJson.getBytes(StandardCharsets.UTF_8);
        Message message = MessageBuilder.withBody(body)
                .setContentType("application/json")
                .setContentEncoding("UTF-8")
                .setMessageId(eventId) // Same eventId across all retries.
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .build();

        // Each send gets a distinct correlation while messageId stays identical.
        CorrelationData cd =
                new CorrelationData(eventId + ":attempt:" + attemptNumber);

        try {
            rabbitTemplate.send(
                    "orders.events", "orders.created", message, cd);

            CorrelationData.Confirm confirm =
                    cd.getFuture().get(5, TimeUnit.SECONDS);

            // With returns + mandatory configured, returned message is
            // linked to CorrelationData before confirm completes.
            if (cd.getReturned() != null) {
                return AttemptResult.ROUTING_FAILED;
            }
            return confirm.isAck()
                    ? AttemptResult.BROKER_CONFIRMED
                    : AttemptResult.NACKED;

        } catch (TimeoutException timeout) {
            return AttemptResult.UNKNOWN;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return AttemptResult.UNKNOWN;
        } catch (ExecutionException | AmqpException failure) {
            // May be connection/channel loss or library error.
            // Do not guess whether the broker stored the message.
            return AttemptResult.UNKNOWN;
        }
    }
}
```

**Conditions to interpret the example properly:**

- `validatedJson` must come from a suitable serializer/validator; the example omits schema validation, size limits, and encryption.
- `getFuture().get(5, TimeUnit.SECONDS)` bounds **only the calling thread's wait time**; it **does not cancel the publish being processed at the broker**.
- `cd.getReturned()` is reliable only when `mandatory`, publisher returns, and library correlation are configured properly. Test **missing binding** behavior on your exact version.
- `BROKER_CONFIRMED` means the broker confirmed the publish per confirm semantics and the app saw no return; **it does not mean the Billing consumer finished**.
- The method **does not persist state durably yet**. Production services must record the attempt/event in an outbox before sending, then update state with appropriate transactions/synchronization. If the process crashes after publishing yet before updating the DB, retries can still create duplicates.
- `ExecutionException` or `AmqpException` has many causes; not all share the same semantics. Analyze logs for specific root causes, and keep `UNKNOWN` whenever unproven.

### Handling confirms/returns asynchronously to avoid blocking requests

For high throughput, use `CorrelationData.getFuture().whenComplete(...)` or `RabbitTemplate.ConfirmCallback` per your architecture and persist outcomes to the outbox. Across different Spring AMQP versions, verify **callback/future ordering and how returned messages attach to `CorrelationData`**; avoid a single global variable for all publishes.

When a confirm callback arrives **past deadline**, update only the **applicable attempt ID**. For instance, if attempt 4 timed out and attempt 5 started, a late ACK for attempt 4 must not blindly overwrite attempt 5's state without reconciliation rules. Even if attempt 4 confirmed, attempt 5 may already have entered the queue too.

## 7. Transactional outbox: retaining events when outcomes are unclear

**Transactional outbox** solves "committed the order in DB yet unsure whether publish succeeded." Instead of updating the order, calling the broker, and hoping both succeed, write **order + outbox event within the same database transaction**:

```mermaid
flowchart LR
    API["HTTP: create order"] --> TX["DB transaction"]
    TX --> ORDER["orders table"]
    TX --> OUTBOX["outbox_events: READY"]
    OUTBOX --> WORKER["Outbox publisher worker"]
    WORKER -->|"basic.publish"| BROKER["RabbitMQ exchange"]
    BROKER --> QUEUE["billing.orders"]
    QUEUE --> CONS["Idempotent Billing consumer"]
    BROKER -.->|"confirm / return"| WORKER
    WORKER -.->|"update attempt/result"| OUTBOX
```

If the DB transaction fails, no outbox event exists to send. If the DB commits, **the event remains in the outbox** even if the app crashes or the broker is temporarily unreachable. A background worker reads and publishes until confirmed per policy, avoiding forcing HTTP requests to wait on the broker at all costs.

### Suggested data schema (illustrative)

```sql
CREATE TABLE outbox_events (
    event_id          VARCHAR(80) PRIMARY KEY,
    event_type        VARCHAR(120) NOT NULL,
    routing_key       VARCHAR(200) NOT NULL,
    payload_json      TEXT NOT NULL,
    status            VARCHAR(32) NOT NULL,
    attempt_count     INTEGER NOT NULL DEFAULT 0,
    next_attempt_at   TIMESTAMP,
    last_error_code   VARCHAR(80),
    created_at        TIMESTAMP NOT NULL,
    updated_at        TIMESTAMP NOT NULL
);

CREATE TABLE publish_attempts (
    attempt_id        VARCHAR(120) PRIMARY KEY,
    event_id          VARCHAR(80) NOT NULL,
    attempt_no        INTEGER NOT NULL,
    result            VARCHAR(32) NOT NULL,
    started_at        TIMESTAMP NOT NULL,
    finished_at       TIMESTAMP,
    UNIQUE (event_id, attempt_no)
);
```

This structure illustrates columns only; add indexes, foreign keys, locking/leases, concurrency control, retention policies, and sensitive-data encryption. Syntax may need adjusting for your DB engine and timestamp types. **Never store access tokens or secrets in outbox payloads** unless strictly required.

Useful statuses:

| Event status | Meaning | How to handle |
| --- | --- | --- |
| `READY` | DB committed event, publish not yet attempted | Worker picks up to send |
| `IN_FLIGHT` | An attempt is sending/awaiting outcome | Has lease/deadline for crash recovery |
| `CONFIRMED` | Confirm observed per policy and no unhandled return | Marked confirmed by broker; not downstream completion |
| `ROUTING_FAILED` | Broker returned unroutable | Keep event, report topology error, retry only after contract/routing fixed |
| `UNKNOWN` | Timeout/crash/disconnect, outcome undetermined | Retry with backoff, same event ID; consumer must be idempotent |
| `RETRY_WAIT` | Classified transient failure, awaiting next attempt | Use backoff/jitter and retry limit |
| `ACTION_REQUIRED` | Retry budget exhausted or permanent failure | Alert, inspect, and perform controlled replay |

**Never treat the status table as an exactly-once promise.** An attempt can publish successfully and then the process crashes before writing `CONFIRMED`. The worker will resend, causing a duplicate delivery. Outbox prevents **losing committed publish intent**, while idempotent consumers handle **duplicate business risk**.

### Background worker algorithm (pseudocode)

```text
for each eligible outbox event claimed with lease:
    attempt = persist_new_attempt(eventId, attemptNo)

    try:
        publish(exchange, routingKey, body, messageId=eventId)
        observe confirmation, return, or timeout

        if RETURNED:
            mark_attempt_routing_failed(attempt)
            mark_event_action_required_after_classification(event)
        else if CONFIRM_ACK and no_return:
            mark_attempt_confirmed(attempt)
            mark_event_confirmed(event)
        else:
            mark_attempt_unknown_or_nacked(attempt)
            schedule_retry_with_backoff(event, same_eventId)

    on process crash:
        recovery worker finds expired lease
        mark unconfirmed attempt UNKNOWN
        retry safely with same eventId

    stop repeating endlessly:
        alert when attempts, age, or backlog exceed limits
```

When **multiple workers read the outbox**, use locking or contention-safe lease claims so two workers do not grab the same event unchecked. Even when done well, valid race windows remain; rely on **consumer idempotency**, not on "the publisher surely only sent once."

## 8. Idempotent consumers: protecting side effects on duplicate retries

Suppose Billing Service receives `orders.created` and generates an invoice. If the publisher retries after `UNKNOWN`, the same event can enter `billing.orders` twice. Or Billing commits to DB and loses connection **before ACKing**, so the broker redelivers. Both are legitimate duplicate paths in *at-least-once* delivery.

A common solution maintains a **processed event ID table per subscriber**, using a unique constraint inside the same transaction as business work.

Illustrative pseudocode in PostgreSQL-style SQL:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(80) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

-- Single event-processing transaction:
BEGIN;

INSERT INTO processed_events (consumer_name, event_id, processed_at)
VALUES ('billing', 'evt-123', CURRENT_TIMESTAMP)
ON CONFLICT (consumer_name, event_id) DO NOTHING;

-- If INSERT actually inserted one row:
--   Create/update invoice in the same transaction.
-- If conflicted because event was already processed:
--   Do not repeat side effects.

COMMIT;

-- ACK to RabbitMQ after DB transaction completes.
```

This is logical pseudocode, **not a standalone SQL script that checks affected row counts and triggers ACK**. Application code must inspect the insert/conflict result and apply transactions and error rules properly. If the transaction rolls back, the processed marker must roll back alongside the business side effect. When downstream calls an external service outside the DB transaction, use API idempotency keys, saga state, or an equivalent mechanism.

### ACK, NACK, and DLX do not replace idempotency

- Consumer `basic.ack` confirms a delivery on its channel; publisher confirm is a **separate signal** on the publisher channel.
- `basic.nack(requeue=true)` or a lost consumer channel can trigger redelivery.
- `basic.nack(requeue=false)` can route the message to a dead-letter exchange if configured on the queue; otherwise the message may be dropped.
- **Quorum queues** provide durable storage and fault tolerance per config/quorum majority, yet do not prevent a consumer from creating two invoices if business deduplication is missing.

When multiple queues receive the same event, e.g., `billing.orders` and `audit.orders`, each subscriber needs its own **namespace/idempotency key**. Billing processing the event does not mean Audit finished and should skip it.

## 9. How to retry without turning timeouts into a message storm?

When the broker or network slows down, too many simultaneous publisher retries can worsen resource alarms. Retries must be **classified** and **bounded**.

| Cause | Retry immediately? | Handling direction |
| --- | --- | --- |
| Confirm not seen within deadline | Do not loop infinitely right away | `UNKNOWN` → outbox/backoff, same event ID |
| Temporary connection loss / TCP reset | Controlled retry after reconnect | Check broker/network and pending publishes |
| Broker `connection.blocked` due to disk/memory alarm | Do not accelerate retries | Backpressure, wait for resources to recover, bound queues |
| `basic.return` from wrong routing key / missing binding | Do not blindly retry broken topology | Alert and fix routing before retrying |
| `404 NOT_FOUND` from missing exchange | Do not retry on closed channel | Provision exchange, fix name/vhost, open new channel |
| `406 PRECONDITION_FAILED` from incompatible queue/exchange | Do not retry infinitely | Fix topology contract/migration |
| Confirm NACK | May retry after classifying | Log cause, backoff, maintain deduplication |
| Consumer schema/poison message error | Unrelated to publisher timeout directly | Reject/quarantine/DLQ, fix producer/consumer |

Example backoff with jitter, solely to illustrate scheduling:

```text
maxAttempts = 8
baseDelay = 1 second
capDelay = 5 minutes

for attemptNo from 1..maxAttempts:
    maxDelay = min(capDelay, baseDelay * 2^(attemptNo - 1))
    delay = random_between(0, maxDelay)  // full jitter
    schedule next attempt after delay

if exhausted:
    mark ACTION_REQUIRED
    alert operator; do not silently drop committed event
```

Tune values to SLA, publisher count, and system sensitivity. If an outbox holds millions of events, also limit **total sends per second, concurrent attempts, and unconfirmed publishes** to avoid self-amplifying overload.

### Do not use RabbitMQ TTL as a way to "cancel an uncertain publish"

Queue TTL or the `expiration` property governs message age inside a queue per RabbitMQ semantics. They **do not** answer "did the broker receive the publish before the producer timed out?" Nor can TTL undo side effects already committed by a consumer.

If business logic forbids processing expired requests, carry a **business deadline/expiry** in the contract and have the consumer verify it before executing side effects. Even then, a consumer that already committed before the deadline cannot be "undone" merely via `expiration`.

## 10. Timeouts and broker load limits

### Flow control can make publishers wait longer

When RabbitMQ hits **memory/disk alarms**, the broker can send `connection.blocked` per RabbitMQ's AMQP 0-9-1 mechanism; the publisher gets throttled or blocked from sending. This **is not** a statement that all connections closed, nor does it mean all publishes are NACKed.

A publisher should:

- Listen for blocked/unblocked notifications when supported by the library.
- Bound `IN_FLIGHT` event count and pending bytes in memory.
- Stop pushing more messages when unable to send safely; hold events in an outbox or bounded internal queue.
- Distinguish **blocked** from **NACKed** or **timed out**; each state requires different handling.
- Inspect queue backlog, consumer lag, free disk, memory watermarks, and broker alarms.

### Quorum queues and publisher confirms

For quorum queues, reliability rests on **replication/consensus**, so publish confirmations are affected by available members, inter-node networking, fsync, and load. If the quorum lacks its required majority, certain operations cannot make progress; confirms can delay or publishers can encounter errors depending on actual state.

**Never conclude "confirm lost = quorum definitely lost the message."** The broker may have committed to the quorum before returning the confirm even though the signal failed to reach the publisher. Conversely, a client reconnecting successfully to another node does not guarantee the target quorum queue is healthy.

With **classic queues**, throughput/durability depend on queue design, storage, and the owning node's state. Multiple RabbitMQ nodes **do not automatically replicate every classic queue**. Choose queue types and deadlines based on loss/fault tolerance requirements rather than latency alone.

## 11. Observing publish outcomes and building an incident runbook

Measure the right metrics:

| Metric | Purpose |
| --- | --- |
| Publish rate, confirm ACK/NACK, and p50/p95/p99 latency | Shows whether the broker confirms fast or slow and catches tail latency |
| Outbox counts for `IN_FLIGHT`, `UNKNOWN`, `RETRY_WAIT` | Shows unconfirmed send debt |
| `basic.return` / unroutable rate | Detects wrong exchanges/bindings/routing keys |
| Blocked connection counts and memory/disk alarms | Detects broker throttling publishers due to resources |
| Queue `messages_ready`, `messages_unacknowledged`, consumer count | Distinguishes slow publishing from slow consumers |
| Redelivery, retry, dead-letter counts | Detects duplicates, processing bugs, and poison messages |
| Quorum leader/majority availability and cluster health | Correlates confirm latency with node/replication incidents |
| Age of oldest outbox event and retries exceeding threshold | Measures event emission SLA, not just log error counts |

These CLI commands assist investigation without viewing payloads:

```bash
# Check node, plugins, and alarms with the appropriate tool.
rabbitmq-diagnostics status

# Inspect connections that may be blocked or closed.
rabbitmqctl list_connections name state channels

# Check actual exchanges and bindings in the default vhost.
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key

# Check backlog and consumer count per queue.
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers

# Cluster health; also check quorum queues per release.
rabbitmqctl cluster_status
```

Column names and CLI flags can change across RabbitMQ releases; check `--help` for your version if needed. If RabbitMQ Management/Prometheus is enabled, supplement with publish/confirm/return metrics, alarms, and queue throughput. **Never read full production bodies** or put tokens/PII into tickets just to diagnose wait times.

### Runbook: publisher timeout waiting for confirm

1. **Capture attempt details:** event ID, attempt ID, exchange, routing key, vhost, start time, timeout, observed return/confirm results, connected node. Do not log full body.
2. **Classify explicit signals:** did `basic.return`, confirm NACK, or `channel.close` happen, or was it a pure timeout? Keep `UNKNOWN` for pure timeouts.
3. **Check connectivity:** DNS/TCP/TLS, heartbeats, socket errors, blocked connections, broker logs, and node/cluster health.
4. **Check targets:** does the exchange exist, are bindings right, are queues present, do permissions, alternate exchanges, and vhost match?
5. **Check broker health:** disk/memory alarms, unconfirmed publish count, queue ingress, quorum majority, and consumer backlog.
6. **Preserve send data:** ensure events stay in outbox with lease/attempt tracking and backoff retries; prevent multiple workers from sending unchecked duplicates.
7. **Reconcile:** if a late confirm arrives, match the exact attempt. If still `UNKNOWN`, allow retry with **the same event ID** and idempotent consumers.
8. **Verify end-to-end:** inspect queues and Billing business outcomes; do not look only at publisher ACKs.
9. **Re-evaluate timeouts:** compare confirm latency histograms with timeouts and SLAs; avoid endlessly raising timeouts instead of fixing bottlenecks.

## 12. Real-world scenarios prone to wrong conclusions

### Scenario A — Confirm lost after message entered queue

Publisher sends `evt-123`, broker writes the message into `billing.orders` and sends confirm, yet the network drops. Publisher times out and retries. The consumer may receive **two deliveries of the same event**. Safe approach: **never delete from outbox without proof**, retry when needed with an **unchanged event ID**, and enforce idempotency at Billing.

### Scenario B — Return followed by confirm ACK

Publisher sends to topic exchange `orders.events` with routing key `orders.deleted.eu`, yet no queue binding matches. `mandatory=true` makes the broker send `basic.return(312 NO_ROUTE)`; afterward the broker can send a publisher confirm ACK for the publish. Checking only `ack=true` leads the publisher to **falsely report routed success**.

### Scenario C — Timeout too tight while quorum queue recovers

After a node failover, confirm latency spikes briefly. A publisher with a 100 ms timeout retries aggressively, piling on extra publish load. Measure failover latencies, set sensible timeouts and backoff, bound outstanding messages, and check quorum health; never jump to assuming the broker dropped data.

### Scenario D — HTTP request returns 504 yet outbox still publishes

The order-creation API commits its DB transaction, yet the client HTTP request hits a gateway timeout. The outbox worker later publishes successfully. The client retrying the order-creation HTTP request can cause duplicates **right at the API layer**, before RabbitMQ even comes in. Use an API idempotency key for order creation alongside stable outbox event IDs and idempotent consumers.

### Scenario E — Broker blocked, application retains too many pending items

A memory/disk alarm throttles publishing. The app keeps queuing messages in memory and spawning thousands of threads awaiting confirms, eventually hitting OOM. Bound pending attempts, apply backpressure, keep events durable in outbox, and watch blocked connections/alarms; increasing timeouts alone is insufficient.

### Scenario F — Consumer-side ACK lost

Billing saves the invoice yet loses connection before the broker records consumer ACK. The message is redelivered and Billing risks creating a second invoice. The fact that the publisher long ago received a confirm **does not prevent** this. Consumer transactions/deduplication are required.

### Scenario G — Retry regenerates `messageId`

A service generates a fresh UUID on every timeout and sends the same payload. Consumers deduplicating on `messageId` treat each attempt as a brand-new event. Separate the **stable event ID** from the **per-send attempt ID**; put the stable event ID in message metadata while confirm correlation can carry the attempt ID.

### Scenario H — Missing binding, yet scaling consumers

Publisher sends `orders.created.eu`, while Billing queue binds only `orders.created`. Scaling from 2 to 20 consumers still never routes the message to Billing. Check exchange type, bindings, routing keys, and mandatory returns; **timeouts/retries cannot fix broken topology**.

## 13. Hands-on labs

**Lab 1 — Distinguish return and confirm:**

1. In a lab vhost, create topic exchange `orders.events.demo` and queue `billing.orders.demo`, bound to `orders.created`.
2. Enable publisher confirms and `mandatory=true`, and register a return callback.
3. Publish `orders.created` with valid JSON and observe the confirm.
4. Publish `orders.unknown`, observe the return (assuming no queue/AE routes it) and the confirm separately.
5. Record a table with `returned`, `confirmAck`, `confirmNack`, `unknown`.

**Lab 2 — Safely test timeouts:**

1. Write a publisher with a simulated outbox in a test environment, keeping `eventId` fixed.
2. Set a very short confirm deadline **only in the lab** to trigger `UNKNOWN` outcomes.
3. Have the worker retry with backoff and a new attempt ID while keeping the same event ID in the message.
4. Use an idempotent consumer; reconcile publish count, deliveries, and business side effects.
5. Never use ultra-short timeouts in production as a way to increase throughput.

**Lab 3 — Connect with consumer failure:**

1. Build an order-processing consumer that commits to DB and intentionally drops connection before ACK in the lab.
2. Observe redelivery and verify business effects are not doubled thanks to processed-event IDs.
3. Contrast the role of publisher confirms against consumer ACKs when reporting results.

**Lab 4 — Inspect broker blocked state:**

In a private environment, study `connection.blocked` and memory/disk alarm metrics via safe testing capabilities. Never intentionally fill production disks. Describe how publishers bound pending confirms and preserve outbox state when the broker stops accepting more load.

## 14. Self-check questions

1. Does `basicPublish(...)` returning without throwing an exception prove the broker saved the message? Why or why not?
2. If `waitForConfirmsOrDie(5000)` times out, can you conclude the broker never received the message?
3. How do connection timeout, heartbeat timeout, and confirm timeout differ? Why does a single configuration value not cover all three?
4. How does `basic.return` differ from publisher `basic.nack` and consumer `basic.nack`?
5. When `mandatory=true`, why can the broker return a message and still send a publisher confirm ACK?
6. Why does raising the confirm wait timeout not completely eliminate `UNKNOWN` outcomes?
7. Which part of "DB committed yet publish uncertain" does an outbox solve? Why is an idempotent consumer still required?
8. On retry, which field must remain stable: event ID, attempt ID, or publish sequence number?
9. How do you handle a late confirm for attempt 3 while attempt 4 is sending without corrupting state?
10. How can a quorum queue losing its majority affect confirm latency and progress?
11. Does a broker emitting `connection.blocked` mean every publish is NACKed? Which metrics should you monitor?
12. A consumer committed business logic, yet its ACK was lost. Can an earlier publisher confirm prevent duplicates?
13. When a message fails to route due to a missing binding, does retrying unchanged with a larger timeout help?
14. Why should "broker confirmed publish" and "all subscribers processed successfully" be separated into two business states?

## 15. Remember

**A timeout while awaiting a publisher confirm only means the client observed no outcome within its wait limit; it does not mean RabbitMQ definitely never received the message.** With AMQP 0-9-1, distinguish **publish confirmed by broker**, **unroutable message returned**, **publisher NACK**, **`UNKNOWN` outcome**, and **consumer processing/ACK**. Each signal belongs to a different stage.

When publishing with the RabbitMQ Java Client or Spring AMQP, set timeouts per layer and SLA, track publisher confirms alongside mandatory returns, avoid tight retries during broker flow control, and track distinct **attempt IDs** while keeping **event IDs stable**. **Transactional outbox** preserves committed publish intent; **backoff retries** ride out transient faults; **idempotent consumers** prevent duplicate side effects when producers or brokers redeliver messages. That is how to build a reliable asynchronous publishing path without assuming a timeout tells you everything that happened across the network and broker.

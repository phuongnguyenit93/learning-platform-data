# Retrying After Failures and the Risk of Duplicate Messages

An ordering application emits an `order.created` event to RabbitMQ. The broker receives the message, writes it to the queue, and sends a **publisher confirm ACK**. At that exact moment the connection drops, so the ACK never reaches the publisher. The application concludes "unknown whether publishing succeeded" and **resends the same event**. RabbitMQ may accept both the first and second sends, causing the consumer to see **two messages for one order**. If the consumer sends an email, deducts inventory, or calls a payment API without deduplication, the business effect can happen **twice**.

This is the core paradox of reliable messaging: **retries prevent message loss on failure, yet retries can also introduce duplicates**. You cannot fix this solely by enabling publisher confirms, durable queues, or quorum queues.

This lesson belongs to the **Publisher Confirms** chapter in the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module. Within the context of building asynchronous systems using exchanges, queues, bindings, routing, Java, and Spring AMQP, it focuses on **retrying after failures and duplicate message risks**: classifying publish outcomes, tracking indeterminate states, capped retries, transactional outboxes, consumer idempotency, publisher returns, dead-lettering, load limiting, security, and cluster operations.

## 1. Learning Objectives

After completing this lesson, you can:

1. Explain why **losing a publisher confirm** can cause a publisher to resend a message the broker already saved.
2. Distinguish `BROKER_CONFIRMED`, `UNROUTABLE`, `NACK`, `UNKNOWN`, and configuration errors that must not be blindly retried.
3. Differentiate **publisher duplicates** from **consumer redeliveries** and **application republishes**.
4. Design retries that preserve the **business `eventId`**, while generating a **distinct `publishAttemptId`** per attempt.
5. Use a **transactional outbox** so events are never lost between database commits and RabbitMQ publishes.
6. Build an **idempotent** consumer using unique constraints and transactions to prevent duplicate side effects.
7. Implement Java Client and Spring AMQP examples plus labs verifying lost confirms and duplicate reception.
8. Control retry storms, backoff, DLQs, monitoring, and queue limits in production operations.

## 2. "Publish Call Finished" Differs from "Broker Confirmed" and "Consumer Processed"

A message passes through independent milestones:

~~~mermaid
sequenceDiagram
    participant P as Order Publisher
    participant B as RabbitMQ
    participant Q as Queue
    participant C as Consumer
    P->>B: basic.publish(exchange, routingKey, body)
    Note over P: basicPublish() may return<br/>before confirm arrives
    B->>Q: Route + accept message
    B-->>P: Publisher confirm basic.ack
    Q->>C: basic.deliver
    C->>C: Write business data
    C->>B: Consumer basic.ack
~~~

The diagram shows **responsibility boundaries**, without imposing an absolute chronological order between the publisher confirm and when the consumer starts processing.

| Milestone | What You Know | What Is **Not** Proven |
| --- | --- | --- |
| `basicPublish` returns | Client library finished the call with no synchronous error | Broker accepted or persisted the message |
| Publisher confirm **ACK** | Broker confirmed publish per RabbitMQ semantics | Consumer processed it; required business queue received it |
| Publisher confirm **NACK** | Broker did not confirm publish success | That nothing downstream ever produced a side effect; safe retry needed |
| Publisher **return** | `mandatory` message had no valid final routing path | Broker had a storage error; return differs from confirm |
| Consumer ACK | Broker received delivery acknowledgement from consumer | Database/outbound API actually executed exactly once |

**Note:** Publisher confirms are **broker → publisher**. Consumer acknowledgements are **consumer → broker**. The two ACKs live on different channels and scopes and cannot substitute for each other.

## 3. Classic Failure Window: Broker Received, ACK Lost

Consider `eventId=E-1001`:

~~~mermaid
sequenceDiagram
    participant P as Outbox Relay / Publisher
    participant B as RabbitMQ Broker
    participant Q as orders.created.q
    P->>B: basic.publish(eventId=E-1001), attempt A
    B->>Q: Accept message E-1001
    B--xP: Confirm ACK fails to reach publisher
    Note over P: Confirm timeout → UNKNOWN
    P->>B: basic.publish(eventId=E-1001), attempt B
    B->>Q: Accept another message E-1001
    B-->>P: Confirm ACK of attempt B
    Note over Q: Two messages with same eventId may exist
~~~

A publisher **cannot tell** from a timeout alone whether the broker received the message:

- If the broker **did not receive it**, retrying prevents losing the event.
- If the broker **did receive it while the confirm was lost**, retrying can create a duplicate copy.

Upon connection loss, neither automatic recovery APIs nor timeouts offer a free **exactly-once check**. You need a **durable event source** to retry and **consumer idempotency** to handle duplicates.

### Why Not "Just Wait Longer for Confirms"?

Increasing timeouts can reduce some unnecessary retries, yet **never eliminates** the possibility of a connection dropping right as the confirm returns. In distributed systems, there is always a window where the publisher **does not know the final outcome**. Timeouts should act as an **operational deadline**, not proof that "the message definitely never reached the broker."

## 4. Four Failure Timing Groups and Retry Decisions

| Timing | Example | Know If Broker Received? | Right Direction |
| --- | --- | --- | --- |
| **Before starting publish** | Payload validation failed; publish API never called | Definitely did not send this attempt | Fix data; no network retry needed yet |
| **During or right after `basicPublish`** | Socket error / connection closed | **Possibly UNKNOWN** if partial data left client | Retain event, verify, and retry safely |
| **Published, no publisher confirm yet** | Timeout, broker or network disrupted | **UNKNOWN** | Never mark definitively failed; use backoff/idempotency |
| **Confirm ACK received** | Broker confirmed publish | Broker confirmed per queue/topology semantics | Check returns/routing if needed; never retry just because "consumer hasn't shown up" |
| **Confirm NACK received** | Broker could not confirm publish | Attempt not confirmed successfully | Classify cause, controlled retry |
| **`basic.return` received** | Routing key matches no final binding | Message did not route to a final queue | **Fix topology/key**, never hot-retry identical input |
| **Non-existent exchange** | `NOT_FOUND` and channel closes | Topology error; not a normal return | Fix exchange name/vhost, deploy topology |
| **Incompatible declare** | `PRECONDITION_FAILED` | Resource property/config conflict | Investigate migration; never delete queues as a "quick fix" |

**Key point:** `UNKNOWN` simply means **the publisher lacks confirm evidence**. Never merge it with `NACK` or `UNROUTABLE`.

## 5. A Retry State Table Your Application Should Have

RabbitMQ does not maintain a business state table for publishers. Your application should model it explicitly:

| Application State | Meaning | May Retry Immediately? |
| --- | --- | --- |
| `PENDING` | Event durably saved, attempt not yet started | Yes, on schedule |
| `IN_FLIGHT` | Handed to publisher worker, awaiting confirm/return | **Do not launch parallel attempts** without an explicit strategy |
| `BROKER_CONFIRMED` | Confirm ACK received for attempt | Never retry solely because consumer is slow |
| `UNROUTABLE` | Confirmed no final destination queue | Block and fix topology/key first |
| `PUBLISH_NACK` | Broker NACKed attempt | Retry with backoff after classifying |
| `UNKNOWN` | Disconnect/timeout, unclear if broker received | Safe retry, **accepting duplicate risk** |
| `EXHAUSTED` | Retry budget or deadline exceeded | Escalate to operations, alert |

These states are **application design**, not AMQP properties. Storing only a boolean `sent=true/false` is insufficient: `false` cannot express "may have been sent successfully without receiving confirm."

~~~mermaid
flowchart TD
    P["PENDING"] --> S["IN_FLIGHT<br/>basic.publish"]
    S -->|"confirm ACK, valid routing"| A["BROKER_CONFIRMED"]
    S -->|"basic.return / no-route"| U["UNROUTABLE"]
    S -->|"confirm NACK"| N["PUBLISH_NACK"]
    S -->|"timeout / connection lost"| X["UNKNOWN"]
    N --> R{"Retry budget & transient error?"}
    X --> R
    R -->|"Budget left, after backoff"| P
    R -->|"Budget exhausted"| E["EXHAUSTED + alert"]
    U --> T["Fix key / exchange / binding<br/>then controlled replay"]
~~~

**Never transition `UNKNOWN` straight to `FAILED_PERMANENT`.** If the first publish was accepted by the broker, that labeling corrupts audits and might trigger emitting a brand-new event under a different ID.

## 6. Three Kinds of "Duplicate Messages" to Distinguish

| Mechanism | What Happens? | Typical Symptom | Defense |
| --- | --- | --- | --- |
| **Publisher retry duplicate** | Publisher emits **two separate messages** for the same event because it wasn't sure the first succeeded | Same `eventId`, possibly different `publishAttemptId` | Idempotency by `eventId` |
| **Consumer redelivery** | **One message already in the queue** is delivered again due to missing ack, closed channel, or requeue | `redelivered` flag may be `true` | Idempotent processing then ack |
| **Application republish/replay** | Retry worker, DLQ replay, or operator creates a new publish | Same event with a new attempt | Retry budget, idempotency, audit |

### `redelivered=false` Can Still Be a Duplicate

~~~text
Publisher:
  Attempt A: publish eventId=E1
  Attempt B: publish eventId=E1  (retry after timeout)

Queue receives two separate messages.
Consumer receives message A first time: redelivered=false
Consumer receives message B first time: redelivered=false

The same business event E1 can still be processed twice!
~~~

`redelivered` reflects **one message's broker redelivery history**, not a detector for duplicate business events. Conversely, `redelivered=true` does not prove the prior attempt's transaction committed.

### One Message Can Target Multiple Queues

An exchange can route the same event to `notification.q` and `analytics.q`. **Each queue is a distinct legitimate processing stream**; Analytics processing `eventId=E1` must never cause Notification to skip `E1`. Idempotency tables normally require a **`(consumer_name, event_id)`** key or equivalent business key, not a single global ID set shared across all consumers.

## 7. Which Identifiers Must Stay Constant on Retry?

| Field | Example | When Retrying Same Event | Notes |
| --- | --- | --- | --- |
| **`eventId`** | `evt-order-1001` | **Keep unchanged** | Business idempotency key |
| **`messageId`** (AMQP property) | `evt-order-1001` | Can keep unchanged per contract | RabbitMQ **does not auto-deduplicate** by this field |
| **`publishAttemptId`** | `attempt-3` | **Mint new** per attempt | Helps trace each network attempt |
| **Publish sequence number** | `42` | Issued by publishing channel | Unstable across channels/reconnects |
| **Spring `CorrelationData.id`** | `attempt-3` | Should be new per attempt | Correlates confirm/return of that send |
| **Consumer delivery tag** | `7` | Unrelated to publisher retry | Only for ACK/NACK on consuming channel |
| **Trace/span ID** | Per instrumentation | Preserve parent trace link, create new span | Never substitute for `eventId` |

Example message:

~~~json
{
  "eventId": "evt-order-1001",
  "eventType": "order.created",
  "schemaVersion": 1,
  "orderId": "ORD-1001",
  "occurredAt": "2026-11-28T04:00:00Z"
}
~~~

When republishing **the same event**, never alter `eventId` just to "bypass" duplicate checks. Instead, update metadata such as `publishAttemptId` and record retry history **outside the immutable business payload** where appropriate.

## 8. Publisher Confirms: Necessary Yet Insufficient to Eliminate Duplicates

With the RabbitMQ Java Client, a publisher can enable confirms:

~~~java
channel.confirmSelect();
long sequence = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, routingKey, true, properties, body);
channel.waitForConfirmsOrDie(5_000);
~~~

**`confirmSelect()` applies per channel.** Sequence numbers are managed by client/channel; when the broker confirms, ACK/NACK callbacks use `deliveryTag` pointing to that sequence. When `multiple=true`, the confirm applies to **all outstanding publishes with sequence ≤ tag** on that channel.

Points to remember when retrying:

- **Confirm ACK received:** broker confirmed the attempt under its semantics. Do not retry that attempt merely because the consumer is slow.
- **Confirm NACK:** attempt was not confirmed successfully by the broker; address the root cause and retry within budget.
- **Timeout or connection closed:** confirm missing, outcome **UNKNOWN**; retries may create duplicates.
- **Auto connection recovery** does not automatically guarantee exact replay of all in-flight publishes.
- Sequence numbers on a new channel do **not** represent sequences from the old channel. Track `channel generation` or allocate a dedicated tracker per channel.

### Publisher Returns Answer a Different Question

When `mandatory=true`, the broker sends `basic.return` if the exchange cannot route the message to any final queue. An **unroutable** message **can still receive a publisher confirm ACK**. Therefore:

~~~text
Confirm ACK  ≠  definitely entered business queue
Basic return ≠  broker never received the publish
No return    ≠  definitely reached every desired queue
~~~

If an **alternate exchange (AE)** routes the message to a fallback queue, the publisher normally **sees no unroutable return**, even though the message never entered the primary business queue. Monitor fallback queues and routing contracts.

## 9. Error Classification: Retrying Immediately Can Make Things Worse

| Error Category | Examples | Recommended Strategy |
| --- | --- | --- |
| **Transient** | Network drop, broker flow control, timeout, node restart | Retry with backoff/jitter; keep `eventId`; limit in-flight |
| **Uncertain outcome** | Confirm ACK may have been lost | Keep `UNKNOWN` state, idempotent retry |
| **Broker NACK** | Broker could not confirm attempt | Record, bounded retry after checking cause |
| **Bad routing** | Key matches no binding, `basic.return` | Block hot retries; fix exchange/key/binding |
| **Permission error** | User lacks write rights or wrong vhost | Fix ACL; never resend identical broken config repeatedly |
| **Invalid topology** | Missing exchange, `PRECONDITION_FAILED` on queue declare | Proper topology migration/deployment; never wipe data carelessly |
| **Invalid payload** | Bad schema, missing required fields | Fix producer/data; isolate and inspect |
| **Retry budget exhausted** | Repeated attempts still unconfirmed | Alert, park/dead-letter in suitable event store, operator decision |

Do not apply a blanket "on any exception, resend immediately" rule. Retrying a bad routing key **does not create a binding**; retrying while the broker is overloaded triggers a **retry storm** and spikes confirm latency.

## 10. Designing Backoff, Jitter, and Retry Budgets

A simple exponential backoff schedule:

\[
\text{delay}_{n}=\min(D_{\max},\,D_0\times 2^{n-1})
\]

Example `D0 = 1 second`, `Dmax = 30 seconds`:

| Retry Attempt | Base Delay Before Attempt | Notes |
| --- | ---: | --- |
| 1 | 1 second | No immediate retry |
| 2 | 2 seconds | Reduces broker pressure |
| 3 | 4 seconds | Gives broker time to recover |
| 4 | 8 seconds | Widens gap |
| 5 | 16 seconds | Widens gap |
| 6 onward | Max 30 seconds | Must cap total attempts or duration |

**Jitter** adds randomness so thousands of publishers do not retry in lockstep right as the broker recovers. For instance, you can pick a random delay between **50% and 100% of the base delay** per operational policy; this is a design choice, not an automatic RabbitMQ parameter.

Beyond wait times, include:

- **`maxAttempts`** and/or total retry deadline.
- **Outstanding/in-flight caps** so publishers do not accumulate unconfirmed messages infinitely.
- **Circuit breakers** or pauses when the broker is unavailable, avoiding relentless reconnect/publish spam.
- **Terminal error classification** for bad schemas, permissions, or missing exchanges.
- **Durable retry schedules** in an outbox or job store, not timers solely in RAM.
- **Alerts on `EXHAUSTED`**, so events never vanish silently.

### Why Not Retry Infinitely Inside the Same Callback?

Confirm/return callbacks run inside the client's callback dispatch context. Republishing directly from a callback on the same channel invites ordering conflicts, tracker overlap, and heavy load. Better to update **durable state** or signal a separate **outbox relay/worker** responsible for retries.

## 11. Transactional Outbox: Persisting Events Durably Before Trying to Send

If an application commits an order in its database and then publishes to RabbitMQ, it can crash between the two steps:

~~~text
DB COMMIT order=ORD-1001 succeeds
Application crashes before calling basicPublish
=> Order exists yet no order.created event exists.
~~~

**Transactional outbox** writes business changes and the event record **in the same database transaction**:

~~~mermaid
flowchart LR
    API["Order API"] --> DB[("Orders + Outbox<br/>same DB transaction")]
    DB --> RELAY["Outbox relay<br/>controlled retry"]
    RELAY -->|"publish eventId=E1"| E{"orders.events"}
    E --> Q[("orders.created.q")]
    E -.->|"confirm ACK/NACK"| RELAY
    Q --> C["Idempotent consumer"]
~~~

An illustrative **PostgreSQL** schema (illustrative only; adapt to your actual database):

~~~sql
CREATE TABLE outbox_event (
    event_id            VARCHAR(128) PRIMARY KEY,
    event_type          VARCHAR(128) NOT NULL,
    exchange_name       VARCHAR(128) NOT NULL,
    routing_key         VARCHAR(255) NOT NULL,
    payload             JSONB NOT NULL,
    state               VARCHAR(32) NOT NULL DEFAULT 'PENDING',
    attempts            INTEGER NOT NULL DEFAULT 0,
    next_attempt_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_until         TIMESTAMPTZ,
    last_error          TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_outbox_due
    ON outbox_event (state, next_attempt_at);
~~~

When creating an order:

~~~sql
BEGIN;
INSERT INTO orders (order_id, status)
VALUES ('ORD-1001', 'CREATED');
INSERT INTO outbox_event (
    event_id, event_type, exchange_name, routing_key, payload
) VALUES (
    'evt-order-1001', 'order.created', 'orders.events',
    'order.created',
    '{"eventId":"evt-order-1001","orderId":"ORD-1001"}'::jsonb
);
COMMIT;
~~~

After commit, the **relay** reads the outbox and publishes. If a confirm ACK is lost, the record remains for re-evaluation and retry. If the relay crashes after broker confirm but **before updating the outbox**, the same `eventId` may be republished. Thus **an outbox protects the event source without automatically preventing consumer duplicates**.

### A Production Relay Must Handle Concurrency

When multiple relays run in parallel:

1. **Claim** due records inside a transaction (e.g., using DB-appropriate locking/leases).
2. Record worker owner/lease or equivalent ownership so **two relays do not actively publish the same record** while a lease is valid.
3. Publish and correlate confirm/return results by **publish attempt ID**, not just a boolean.
4. Persist `CONFIRMED`, `UNROUTABLE`, `UNKNOWN`, or next retry schedule in a DB transaction.
5. When a worker dies, **lease expiration** lets another relay take over. The prior publish may already have reached the broker, so duplicate risk remains.

**Never hold a database lock open for the entire duration of waiting for publisher confirms.** Design leases and optimistic/concurrent state updates per system needs, monitoring overdue `IN_FLIGHT` records.

## 12. A Responsibility-Safe Retry Algorithm

~~~text
Input: stable eventId, persisted payload, and routing contract.

1. Claim due outbox event; increment attempts; create publishAttemptId.
2. On known terminal error (schema, permission, missing topology):
       mark BLOCKED, alert, do not hot-retry.
3. Create channel or acquire valid publish owner, enable confirms.
4. Publish message with immutable eventId; mandatory/return if needed.
5. If publisher confirm ACK and not returned per contract:
       mark BROKER_CONFIRMED.
6. If basic.return received:
       mark UNROUTABLE; investigate binding/key/AE.
7. If confirm NACK:
       record attempt NACK, schedule retry with backoff if appropriate.
8. If timeout, connection loss, or indeterminate outcome:
       record UNKNOWN; schedule retry ACCEPTING duplicates.
9. If retry budget exceeded:
       mark EXHAUSTED, emit alert, preserve event record.
10. Consumer uses eventId to check for duplicates before side effects.
~~~

This is **responsibility pseudocode**, not an automatic RabbitMQ API. One event may pass through multiple attempt states, while the **business `eventId` remains singular**.

### Separate Attempt Outcomes from Event State

Persist history:

~~~json
{
  "eventId": "evt-order-1001",
  "attempts": [
    {"attemptId": "a1", "result": "UNKNOWN"},
    {"attemptId": "a2", "result": "BROKER_CONFIRMED"}
  ],
  "deliveryGuarantee": "AT_LEAST_ONCE_WITH_IDEMPOTENT_CONSUMER"
}
~~~

This JSON is **illustrative application data**, not a RabbitMQ-provided field. Even when the second attempt gets confirm ACK, **the first attempt may also have been accepted by the broker**.

## 13. Java Client: Sending Two Attempts for One Event to Observe Duplicates

Example uses **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) and Java 11+. Assumes RabbitMQ at `localhost:5672`, vhost `retry-lab` created, and user authorized to declare queues and publish.

For simplicity, the program uses the **default exchange** `""` and a **durable queue** `lab.orders.retry.q`. In AMQP 0-9-1, publishing via the default exchange uses the queue name as the routing key. Two publishes carry **the same `eventId`** but **different `publishAttemptId`s**.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public final class DuplicatePublishDemo {
    private static final String QUEUE = "lab.orders.retry.q";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("retry-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.confirmSelect();

            // Lab: single publisher, dedicated queue, avoid stale messages.
            channel.addReturnListener(returned ->
                System.err.printf(
                    "RETURN key=%s messageId=%s reason=%s%n",
                    returned.getRoutingKey(),
                    returned.getProperties().getMessageId(),
                    returned.getReplyText())
            );

            String eventId = "evt-order-1001";

            publishAttempt(channel, eventId, "attempt-A");
            // Simulate relay unaware/unsure of first attempt's outcome:
            publishAttempt(channel, eventId, "attempt-B");

            System.out.println(
                "Two publish attempts finished; inspect queue.");
        }
    }

    private static void publishAttempt(
            Channel channel, String eventId, String attemptId)
            throws Exception {
        String json = "{\"eventId\":\"" + eventId + "\","
            + "\"orderId\":\"ORD-1001\"}";

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
            .messageId(eventId)
            .contentType("application/json")
            .deliveryMode(2)
            .headers(Map.of(
                "eventId", eventId,
                "publishAttemptId", attemptId
            ))
            .build();

        // mandatory=true: detect if destination queue is missing.
        channel.basicPublish(
            "", QUEUE, true, props,
            json.getBytes(StandardCharsets.UTF_8)
        );
        channel.waitForConfirmsOrDie(5_000);
        System.out.println(
            "BROKER CONFIRMED " + attemptId + ", eventId=" + eventId);
    }
}
~~~

### Predicted Results

- If the queue was initially empty with no consumers and the broker confirmed both publishes, **`messages_ready` should equal 2**.
- Both messages share `messageId=evt-order-1001` and `eventId`, while differing in `publishAttemptId`.
- **RabbitMQ does not automatically discard a copy** merely because `messageId` matches.
- The example actively sends two attempts to demonstrate duplicates. In a real incident, the first attempt might be `UNKNOWN`; **you do not need to sever the network to prove duplicates can happen**.
- `waitForConfirmsOrDie` reports only on publisher confirms, not whether a consumer processed or deduplicated them.

If `waitForConfirmsOrDie` times out or throws, the example exits with an exception. **Production must never interpret every exception as "broker definitely did not receive it"**; persist attempt status and handle from the outbox.

### Why Not Mint a New `eventId` for Attempt B?

If attempt B carries a new `eventId`, the consumer cannot tell the two messages represent **the same newly created order**. Keeping the old `eventId` lets the consumer recognize duplicates. A fresh **`publishAttemptId`** supports tracing without breaking the idempotency key.

## 14. Spring AMQP: Retrying Same `eventId`, Per-Attempt `CorrelationData`

With **Spring Boot** and `spring-boot-starter-amqp`, enable correlated publisher confirms and publisher returns:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: retry-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

Keep credentials in environment variables or a secret store. With `RabbitTemplate`, `CorrelationData` correlates confirm/return for **that specific publish attempt** without the application manually managing `getNextPublishSeqNo()`.

### Single Publish Attempt Code (No Infinite Self-Retry)

~~~java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmedOrderPublisher {
    public enum PublishOutcome {
        BROKER_CONFIRMED, UNROUTABLE, NACK, UNKNOWN
    }

    private final RabbitTemplate template;

    public ConfirmedOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public PublishOutcome publishOnce(String eventId, String json) {
        String attemptId = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(attemptId);

        try {
            template.convertAndSend(
                "",                       // default exchange
                "lab.orders.retry.q",
                json,
                message -> {
                    var p = message.getMessageProperties();
                    p.setMessageId(eventId);
                    p.setContentType("application/json");
                    p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    p.setHeader("eventId", eventId);
                    p.setHeader("publishAttemptId", attemptId);
                    return message;
                },
                correlation
            );

            CorrelationData.Confirm confirm =
                correlation.getFuture().get(5, TimeUnit.SECONDS);

            if (correlation.getReturned() != null) {
                return PublishOutcome.UNROUTABLE;
            }
            return confirm.isAck()
                ? PublishOutcome.BROKER_CONFIRMED
                : PublishOutcome.NACK;
        } catch (TimeoutException timeout) {
            // Unclear if broker received or ACK was lost.
            return PublishOutcome.UNKNOWN;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return PublishOutcome.UNKNOWN;
        } catch (AmqpException | java.util.concurrent.ExecutionException e) {
            // Further classify config/connection errors in real workflows.
            return PublishOutcome.UNKNOWN;
        }
    }
}
~~~

In Spring AMQP versions supporting `CorrelationData.getFuture()` and `getReturned()`, applications can inspect ACKs and returned messages via correlation. In the default-exchange example, the queue must exist beforehand to have a route. If an AE is enabled, **seeing no return does not guarantee the business queue received it**; also monitor topology and fallback queues.

**Never call `publishOnce` in an infinite retry loop directly inside an HTTP request.** Let an outbox relay schedule attempts, apply backoff/limits, store outcomes, and preserve `eventId` across retries. Even when this method returns `BROKER_CONFIRMED`, it does **not** prove a consumer processed it.

### What Must Be Added to Be Production-Ready?

- Timeouts and NACK/returns must be **persisted durably per attempt**; the code only returns an enum.
- When the broker reports NACK, inspect the cause before retrying.
- Separate `AmqpException` due to **invalid topology/permissions** from transport errors; the sample conservatively returns `UNKNOWN`, not a final policy.
- For high throughput, avoid blocking `Future.get` per message; use callbacks/futures and cap in-flight count.
- Never place full retry logic inside `ConfirmCallback` or let callbacks block on slow DB/HTTP calls.

## 15. Idempotent Consumer: Preventing Duplicate Business Effects

Suppose `evt-order-1001` is published twice. **The broker may deliver both**; the success criterion is not "the consumer receives exactly one delivery," but rather **side effects are safe when repeated**.

An idempotent consumer can check a processed table:

~~~sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE order_projection (
    order_id VARCHAR(100) PRIMARY KEY,
    status VARCHAR(32) NOT NULL
);
~~~

### Transaction So Dedupe State Never Runs Ahead of Business Logic

~~~text
BEGIN TRANSACTION
  INSERT processed_message(consumer_name, event_id)
      ON CONFLICT DO NOTHING
  IF newly inserted:
      APPLY side effects in the SAME transaction
  ELSE:
      Event already committed; skip duplicate effect
COMMIT

After transaction commits cleanly:
  CONSUMER ACK delivery
~~~

**Never insert and commit `processed_message`, then update business data in a separate transaction.** If the app crashes between the two transactions, the message is treated as a duplicate **even though business logic never ran**.

### Spring Example: Idempotent Service with `JdbcTemplate`

The snippet below uses **PostgreSQL** (`ON CONFLICT DO NOTHING`) and assumes both tables above exist. This Spring Boot 3 / Java 17+ example uses **Spring JDBC**, **Spring AMQP**, and **Jackson Databind**; the two Java classes live in **two files** in the application:

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjectionService {
    private final JdbcTemplate jdbc;

    public OrderProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(String eventId, String orderId) {
        int inserted = jdbc.update(
            "INSERT INTO processed_message(consumer_name, event_id) "
            + "VALUES (?, ?) ON CONFLICT DO NOTHING",
            "order-projection", eventId);
        if (inserted == 0) {
            // E1 was already committed by an earlier transaction.
            return;
        }

        jdbc.update(
            "INSERT INTO order_projection(order_id, status) "
            + "VALUES (?, 'CREATED') "
            + "ON CONFLICT (order_id) DO UPDATE "
            + "SET status = EXCLUDED.status",
            orderId);
    }
}
~~~

The listener in **Spring `AUTO` acknowledgement** mode receives `Message` directly to parse JSON from the body, independent of how `SimpleMessageConverter` interprets `contentType=application/json`:

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderProjectionListener {
    private static final ObjectMapper JSON = new ObjectMapper();
    private final OrderProjectionService service;

    public OrderProjectionListener(OrderProjectionService service) {
        this.service = service;
    }

    @RabbitListener(queues = "lab.orders.retry.q")
    public void onEvent(Message message) {
        String jsonText = new String(
            message.getBody(), StandardCharsets.UTF_8);
        var fields = parseAndValidate(jsonText);
        service.applyOnce(fields.eventId(), fields.orderId());
        // Container AUTO ACKs after listener returns cleanly.
        // @Transactional on service already committed before return.
    }

    private static EventFields parseAndValidate(String jsonText) {
        try {
            JsonNode root = JSON.readTree(jsonText);
            if (root == null || !root.isObject()) {
                throw new AmqpRejectAndDontRequeueException(
                    "Event body must be a JSON object");
            }
            return new EventFields(
                requiredText(root, "eventId"),
                requiredText(root, "orderId"));
        } catch (JsonProcessingException invalidJson) {
            throw new AmqpRejectAndDontRequeueException(
                "Invalid event JSON", invalidJson);
        }
    }

    private static String requiredText(JsonNode root, String name) {
        JsonNode value = root.path(name);
        if (!value.isTextual() || value.asText().isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                "Invalid event field: " + name);
        }
        return value.asText();
    }

    public record EventFields(String eventId, String orderId) {}
}
~~~

The example checks required `eventId`/`orderId`, yet **does not replace validating `schemaVersion`, source authorization, or full business validity** in a real system. When JSON is invalid, `AmqpRejectAndDontRequeueException` tells the container to reject without requeuing per Spring AMQP mechanics; to retain bad messages, configure an appropriate **DLX/DLQ**. Never let invalid payloads spin in an infinite hot requeue loop.

Spring `AUTO` means **the container ACKs after the listener finishes normally**; it is **not** Java Client's AMQP `autoAck=true`. With Spring `MANUAL`, the consumer must call `basicAck` with the exact `deliveryTag` and channel after commit. If a client ACKs early before commit, duplicate processing is not the only hazard—you can **lose business work**.

### Note on Side Effects Outside the Database

When a consumer sends emails, calls a payment gateway, or invokes another HTTP API, you cannot simply put that side effect inside a PostgreSQL transaction and expect atomicity across both systems. Use:

- Downstream idempotency keys where supported.
- An **outbox for downstream work** or a durable job system.
- Reconciliation/compensation if side effects cannot be made atomic.
- Business-level `PENDING`/`COMPLETED`/`UNKNOWN` state auditing.

## 16. Publisher Retries Differ from Consumer Retries and Dead-Lettering

~~~mermaid
flowchart LR
    O[("Outbox: event E1")] --> P["Publisher retry<br/>on NACK/UNKNOWN"]
    P --> E{"orders.events"}
    E --> Q[("orders.created.q")]
    Q --> C["Idempotent consumer"]
    Q -->|"reject, TTL, delivery limit"| D{"Dead-letter exchange"}
    D --> DLQ[("orders.failed.q")]
~~~

| Mechanism | When Triggered? | Which ID to Keep? | Pitfall |
| --- | --- | --- | --- |
| **Publisher retry** | Publish unconfirmed or broker NACKed | **Keep `eventId`** | Creating new message ID duplicates business effect |
| **Consumer redelivery** | Unacked delivery, requeue, or closed channel | Message's existing `eventId` | `redelivered` does not mean DB committed |
| **Consumer retry via exchange/queue** | Business error needing delay/backoff | Original `eventId`, add retry metadata | Republish loops, misrouting |
| **DLX/DLQ** | Message entered queue then met dead-letter condition | Original `eventId` and processing history | Without DLX/binding, message may be dropped |
| **Alternate exchange** | Exchange could not route message to any queue | Original `eventId` | Fallback queue is not the business queue |

**A DLQ is not the default place to store `UNKNOWN` publisher attempts**: when the publisher does not know whether the broker received it, the reliable source for retries is the **durable outbox/event store** on the publisher side. DLQs primarily hold messages that entered a queue and hit dead-letter conditions.

### Hot Requeue Is an Operational Bug

If a consumer continuously calls `basicNack(tag,false,true)` while the database is down, the broker redelivers immediately, creating a CPU/network loop and consuming prefetch. Implement retry budgets, backoff, and distinguish transient errors from poison messages.

## 17. Lab 1: Observing Two Messages with the Same `eventId`

**Environment:** vhost `retry-lab`, queue `lab.orders.retry.q`, no other consumers, initially empty queue. Use test data only.

1. Run **`DuplicatePublishDemo`** from Section 13.
2. Observe logs `BROKER CONFIRMED attempt-A` and `BROKER CONFIRMED attempt-B`.
3. Use RabbitMQ Management UI or CLI to inspect the queue:

~~~bash
rabbitmqctl list_queues -p retry-lab name messages_ready messages_unacknowledged consumers
~~~

4. Expect `messages_ready=2` if the queue started empty, both publishes were confirmed, no consumer ran, and no TTL/limit removed messages.
5. Use a lab consumer or **Get messages** in a mode that does not unintentionally discard test data, and read `messageId`, `eventId`, and `publishAttemptId`.

| Delivery | eventId | publishAttemptId | Interpretation |
| --- | --- | --- | --- |
| A | `evt-order-1001` | `attempt-A` | First send |
| B | `evt-order-1001` | `attempt-B` | Second send for **the same event** |

**Conclusion:** duplicate `messageId` **does not cause RabbitMQ to automatically deduplicate**. Both messages in the queue can be delivered for the first time with `redelivered=false`.

## 18. Lab 2: Duplicate Delivery Yet Business Logic Runs Once

Use the queue above and an idempotent consumer connected to a lab database. If implementing the Spring snippet from Section 15, add the **Jackson Databind** dependency, configure `DataSource`/`JdbcTemplate`, run the PostgreSQL schema, and add business validation before starting the listener.

### Scenario

1. Consumer receives attempt A message.
2. Transaction inserts `processed_message('order-projection','evt-order-1001')`, updates `order_projection`, and commits.
3. Listener returns cleanly; container ACKs delivery A.
4. Consumer receives attempt B message with the same `eventId`.
5. Unique constraint indicates `eventId` was already processed; consumer **skips updating business state again**.
6. Listener returns cleanly and ACKs delivery B.

### Results to Verify

| Metric/Object | Expected Outcome |
| --- | --- |
| Messages received by consumer | **2** deliveries |
| `processed_message` rows for same consumer + eventId | **1** |
| `order_projection` state for `ORD-1001` | **1 accurate final state** |
| `redelivered` flag on both messages | Both may be `false` |
| Deliveries ACKed | **2** independent ACKs (or managed appropriately by container) |

If the consumer crashes **after DB commit but before ACK**, the broker can redeliver attempt A. Idempotency checks still protect side effects. This is a different duplicate source from the publisher sending attempt B.

## 19. Lab 3: Lost Confirms and the `UNKNOWN` State

Test on a **lab broker** with controlled simulated network faults—never inject faults on production.

1. Publisher saves `eventId=E2` in a lab outbox record.
2. Enable confirms, publish the first time, and mark `IN_FLIGHT`.
3. Simulate disconnect or stop the client before observing all publisher confirms. **Never assume exactly which ACK/message was lost based solely on timing**.
4. Mark the unresolved attempt `UNKNOWN`.
5. Open a new channel and retry **same `eventId=E2`**, different `publishAttemptId`.
6. Inspect the queue and logs: there may be only the retry copy, or **both copies**.
7. Consumer uses idempotency to process safely regardless of how many copies the broker actually holds.

**Report accurately:** without receiving a confirm, you **do not know for sure** whether the broker received the message. Never write an assertion claiming every network cut always creates exactly two messages.

### Reconciling After Connection Recovery

~~~text
Channel A:
  publishSequence=12, eventId=E2, attempt=A
  connection lost -> state=UNKNOWN

Channel B:
  publishSequence=1,  eventId=E2, attempt=B
  confirm ACK -> state=BROKER_CONFIRMED

=> Attempt A may have reached the broker.
=> Consumer must still be idempotent by E2.
~~~

## 20. Lab 4: Publisher Return Is Not a Retry Timeout

Test in a lab vhost with a **named direct exchange** having one binding `order.created`. Send routing key `order.unknown` with `mandatory=true`, enabling return callback and publisher confirms.

| Observation | Explanation |
| --- | --- |
| `basic.return` with `NO_ROUTE` | No path to a final queue in topology |
| Publisher confirm ACK may arrive | Broker processed publish, yet did not route to a queue |
| Immediate retry with same key | Usually yields the exact same failure |
| Create matching binding then controlled republish | Can deliver **a new message** to destination queue |

If the primary exchange uses an **alternate exchange** and the AE routes to a fallback queue, **no return** does not mean the event reached the required business queue.

## 21. Logging, Metrics, and Alerting for Retries

An event needs **two layers of identity**: a stable business ID and a per-publish attempt ID.

~~~json
{
  "service": "order-service",
  "eventId": "evt-order-1001",
  "publishAttemptId": "attempt-B",
  "channelGeneration": "conn-7/channel-2",
  "publishSequence": 1,
  "exchange": "orders.events",
  "routingKey": "order.created",
  "confirm": "ACK",
  "return": "NOT_RETURNED",
  "retryReason": "PREVIOUS_ATTEMPT_UNKNOWN",
  "attemptCount": 2,
  "consumerOutcome": "NOT_OBSERVED"
}
~~~

This is an **illustrative application log**, not a RabbitMQ-emitted record. `confirm=ACK` cannot replace `consumerOutcome`, and `return=NOT_RETURNED` does not by itself prove all intended queues received it.

| Metric / Alert | Why Is It Useful? |
| --- | --- |
| Publish attempts and ACK/NACK rates | Broker confirmation ratio and failure rate |
| `UNKNOWN` or confirm timeouts | Slow connection/broker, retry duplicate risk |
| Publisher returns | Misconfigured routing/key/topology |
| Overdue pending/in-flight outbox rows | Broken workers, stuck leases, growing backlog |
| Retry attempts and `EXHAUSTED` | Retry storms or unsent events |
| Duplicates **detected by consumers** | Measures retry/redelivery rate needing suppression |
| Queue ready/unacknowledged, deliver/ack rates | Distinguishes backlog from slow consumer processing |
| DLQ, fallback queues, and message age | Detects poison messages and unroutable events |
| Memory/disk alarms, flow control, quorum health | Broker under pressure or unable to confirm |

**Never use `eventId`/`publishAttemptId` as per-event Prometheus labels** due to high cardinality; keep IDs in logs/tracing and aggregate metrics by service, exchange, queue, vhost, and outcome type.

## 22. Quorum Queues, Durability, Load Limits, and Security

**Quorum queues** provide quorum-based replication and publish confirmation semantics tied to corresponding commit/storage states. They are strong choices for node fault tolerance, yet still have limits:

- Quorum queues **do not deduplicate by `messageId`** in standard RabbitMQ AMQP workflows.
- When a publisher misses a confirm due to network loss, **retries can still create duplicates** even on quorum queues.
- Even with persistent messages and durable queues, wiping volumes/clusters or bad policies can cause data loss.
- Confirm ACK never replaces consumer acknowledgements, idempotency, or database transactions.
- Quorum queues and dead-lettering incur storage/replication overhead; monitor throughput, disk, memory, delivery limits, and recovery behavior.

### Protecting the Broker Against Retry Storms

- Enforce **max in-flight / confirm windows** at the publisher.
- Use exponential backoff + jitter and circuit breakers.
- Never launch parallel unbounded retry workers on the same outbox record.
- Monitor queue length/age, publisher confirm latency, memory/disk alarms, and broker flow control.
- Decouple durable emit sources from network callbacks so failures never "forget" pending events.

### Security and Permissions

- Publishers need **write** permission on exchanges in the right vhost; consumers need **read** on their queues. Topology deploy accounts may hold separate `configure` rights.
- Use **TLS** on connections requiring encryption; store credentials in a secret manager or secured environment variables.
- Avoid logging full payloads containing personal data, tokens, or payment info. `eventId`, attempt ID, and controlled metadata suffice for tracing.
- Restrict permissions to replay sensitive data; audit who triggered replays, why, attempt counts, and outcomes.

## 23. Common Anti-Patterns

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `basicPublish` throws no error ⇒ `sent=true` | Unsure whether broker confirmed | Publisher confirms |
| Timeout ⇒ "definitely never sent" | Retrying creates duplicates | `UNKNOWN` state and idempotency |
| Retrying same event with a **new `eventId`** | Consumer fails to recognize duplicate | Keep `eventId` stable |
| Relying solely on `redelivered` | Misses publisher duplicates | Business unique keys |
| Trusting `messageId` for broker deduplication | RabbitMQ still stores two publishes | Consumer idempotency |
| Continuously retrying `NO_ROUTE` | Does not create bindings; adds load | Fix routing/topology |
| Inspecting only publisher confirm ACK | Unroutable messages can still ACK | `mandatory`/returns, AE, smoke tests |
| Treating auto recovery as complete publish recovery | Outstanding attempts lose state | Outbox and controlled recovery |
| Deleting outbox right after publish call | Crash can lose events | Update after confirm/return per contract |
| No lease across multiple relays | Two relays can publish the same event concurrently | DB-appropriate claim/lease/locking |
| Writing idempotency first, committing business DB later | Crash between transactions loses business logic | Combine in same transaction |
| Consumer ACKing before commit | Lost business work on processing error | Commit before ACK |
| Consumer NACKing with infinite requeue | Hot loop, overloads RabbitMQ | Retry budget, backoff, DLQ |
| Unbounded outstanding retries | Spikes RAM, disk, latency on slow broker | Backpressure and alerts |
| Using publisher sequence as `eventId` | Sequences reset per channel | Business-level `eventId` |

## 24. Pre-Production Review Checklist

- [ ] Publish calls are **never** considered broker-confirmed merely for throwing no exception.
- [ ] Publisher confirms are enabled and ACK/NACK/timeout are all recorded.
- [ ] `mandatory`/returns and/or suitable AE exist when final routing must be guaranteed.
- [ ] `UNKNOWN` state handles lost confirms; retries never assume prior attempts definitely failed.
- [ ] `eventId` **stays unchanged** across retries; `publishAttemptId` distinguishes each attempt.
- [ ] Neither AMQP `messageId` nor `redelivered` is relied upon for broker deduplication.
- [ ] Durable event source (transactional outbox or equivalent) and leases exist for multi-relay setups.
- [ ] Retries classify error types, applying backoff/jitter, `maxAttempts`, and `EXHAUSTED` state.
- [ ] Permission, topology, schema, and unroutable errors are never hot-retried.
- [ ] Consumers check `(consumer_name,event_id)` or business key inside the transaction.
- [ ] Consumers ACK strictly after committing or verifying a duplicate was already handled.
- [ ] External side effects use idempotency keys or reconciliation/compensation.
- [ ] Both publisher duplicates **and** consumer redeliveries are tested, not only the happy path.
- [ ] DLX/DLQ, alternate exchanges, and retry queues are configured and verified separately.
- [ ] Durability/quorum queues and resource limits match fault-tolerance requirements.
- [ ] Alerts exist for outbox backlog, `UNKNOWN`, exhausted retries, publisher returns, DLQ, and consumer duplicates.
- [ ] TLS/least-privilege ACLs/vhosts, secure secrets, and sensitive-payload log avoidance are enforced.

## 25. Self-Assessment Questions

1. Why might a publisher that **already sent cleanly to the broker** still decide to retry?
2. On a confirm timeout, why can you not conclude the broker never persisted the message?
3. Distinguish `NACK`, `UNROUTABLE`, and `UNKNOWN`. Which one requires fixing routing rather than immediate retrying?
4. Do two messages sharing the same `messageId` in RabbitMQ cause the broker to auto-drop one copy?
5. Why can two publishes for the same `eventId` both arrive at the consumer with `redelivered=false`?
6. Should `publishAttemptId` change or stay constant across two retries? What about `eventId`?
7. A relay crashes after broker confirm but before updating the outbox. What can happen when the relay restarts?
8. What does unique constraint `(consumer_name,event_id)` solve? Why not share one table keyed only by `eventId` across all consumers?
9. Why must the idempotency row and business update live in **the same transaction**?
10. Does a publisher confirm ACK prove the business queue received the message or the consumer updated its DB?
11. When an AE routes to a fallback queue, why might no publisher return appear?
12. Do quorum queues guarantee zero duplicates after a confirm timeout?
13. Propose a retry schedule with exponential backoff, jitter, `maxAttempts`, and `EXHAUSTED` behavior.
14. If a consumer hits a transient error and repeatedly calls `nack(requeue=true)`, what is the operational impact?
15. Design a smoke test running the publisher twice with the same `eventId` and verifying the consumer writes only one business record.

## 26. References

- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): broker confirms, consumer ACKs, lost confirms, and semantics.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection failures, publisher recovery, and duplicate risks.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publishing, mandatory, publisher returns, and unroutable messages.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): routing, bindings, and target queues.
- [RabbitMQ — Alternate Exchanges](https://www.rabbitmq.com/docs/ae): fallback routing.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering after entering a queue.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): durability, replication, and limitations.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `Channel.confirmSelect`, `basicPublish`, `waitForConfirmsOrDie`.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, `CorrelationData`, publisher confirms/returns, and listener acknowledgements.

### Key Takeaways

**Retrying after failures can cause a single event to be published multiple times.** The classic cause is that the broker accepted the message, yet the publisher **missed the confirm** and knows only the **UNKNOWN** state. You cannot eliminate that failure window by raising timeouts, enabling durable/quorum queues, or relying on `messageId`. A reliable design must combine **publisher confirms**, **`mandatory`/returns** for routing, a **transactional outbox** to persist events before publishing, **capped/backed-off retries** with a stable `eventId`, and **transactional consumer idempotency**. The publisher is responsible for emitting at least once per contract; the consumer must tolerate duplicates and ACK only after finishing business logic.

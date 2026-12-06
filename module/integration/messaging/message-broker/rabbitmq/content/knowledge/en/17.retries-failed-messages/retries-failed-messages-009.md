# Republishing to an Error Queue and Verifying Publish Outcomes

Suppose the billing service's consumer receives an `invoice.created` event, tries calling an API three times, and still fails. To avoid blocking other invoices, the application decides to move the event to an **error queue** (`error queue`/`parking queue`) so operations can inspect and reprocess it later. The code below looks very short:

~~~java
// ANTI-PATTERN: do not use as a reliable workflow.
rabbitTemplate.convertAndSend("errors.x", "invoice.failed", message);
channel.basicAck(deliveryTag, false);
~~~

The problem is that `convertAndSend` or `basicPublish` **returning without throwing an exception** does not prove RabbitMQ stored the message in the error queue. The exchange might have no matching binding, the target queue could be full or reject the message, the broker might close the channel, or the connection could drop right when waiting for confirmation. If you ACK the original message too early, you can **lose both the original copy and the error-queue copy**.

Conversely, if the broker already confirmed the error-queue copy but the application crashes **before ACKing the original message**, the original message may be redelivered. The next attempt will **publish a second copy into the error queue**. That is an **at-least-once and idempotency** issue, not a bug in any individual AMQP command.

This lesson belongs to the **Retries and Failed Messages** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module. Within the context of asynchronous messaging systems with RabbitMQ (exchanges, queues, bindings, routing, Java/Spring AMQP), it focuses on **republishing failed messages and verifying publish outcomes**, coordinating publisher confirms, mandatory returns, consumer acknowledgements, retries, dead-lettering, quorum queues, load throttling, security, and cluster operations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **broker dead-lettering via DLX** from **application republishing** to an error exchange/queue.
2. Explain why `basicPublish` and `RabbitTemplate.convertAndSend` do not guarantee **the message is stored in the target queue**.
3. Distinguish **publisher confirm ACK**, **confirm NACK**, **mandatory return**, **channel exception**, and **timeout/UNKNOWN**.
4. Order **publish error copy → check confirms/returns → ACK original copy** correctly, understanding the limits of atomicity.
5. Analyze crash windows that cause **message loss**, **duplicates**, or **unknown outcomes**.
6. Build a Java Client example using two channels, durable error exchange/queue, and publisher confirms.
7. Configure Spring AMQP's **`RepublishMessageRecovererWithConfirms`** within listener retries.
8. Design labs testing **happy path, missing binding, target queue rejection, crash after confirm, and connection loss**.
9. Know when to use **quorum queue at-least-once dead-lettering**, outbox, idempotency, and reconciliation.

## 2. Three Concepts Often Confused

| Concept | Who Executes It? | Outcome Requiring Verification |
| --- | --- | --- |
| **Consumer NACK/reject, `requeue=false`** | Consumer instructs broker how to dispose of received delivery | Broker drops or dead-letters it **if source queue has a valid DLX** |
| **Broker DLX/dead-lettering** | RabbitMQ internally republishes a message **already in the source queue** via its dead-letter exchange | Whether target receives it depends on topology and dead-letter strategy |
| **Application republish to error exchange** | Java/Spring consumer acts as a **new publisher** | Must enable publisher confirms, handle returns/UNKNOWN, then decide on source ACK |

~~~mermaid
flowchart TD
    Q[("orders.work.q")] --> C{"Consumer processes"}
    C -->|"Success"| OK["Commit business TX<br/>→ ACK source"]
    C -->|"Retryable error"| R["Bounded backoff/retry"]
    C -->|"Terminal error"| D{"Choose handoff mechanism"}
    D -->|"Broker-driven"| DLX["Reject, requeue=false<br/>→ source DLX"]
    D -->|"Application-driven"| PUB["Publish to errors.x<br/>→ confirm + return check"]
    PUB -->|"Target confirmed by broker"| ACK["ACK source"]
    PUB -->|"NACK / return / UNKNOWN"| HOLD["DO NOT ACK source early<br/>route to recovery policy"]
~~~

**Warning:** `basicReject(tag,false)` is **not** a “guaranteed send to DLQ” command. It simply instructs the broker not to requeue the delivery. If the queue has no DLX, the target lacks a binding, or the dead-letter strategy does not guarantee transfer, the message can be lost.

## 3. Basic Topology: Source Queue and Error Queue

An application-republish flow should separate components clearly:

~~~mermaid
flowchart LR
    P["Primary publisher"] --> I{"invoices.x"}
    I -->|"invoice.created"| S[("invoices.work.q")]
    S --> C["Invoice consumer"]
    C -->|"After max retries"| EP["Error publisher<br/>confirms + mandatory"]
    EP --> E{"invoices.errors.x"}
    E -->|"invoice.failed"| D[("invoices.errors.q<br/>durable")]
    D --> O["Operator / repair worker<br/>with audit"]
    EP -.->|"Confirm ACK/NACK,<br/>basic.return"| EP
    C -.->|"ACK source after<br/>error publish confirmed"| S
~~~

Minimum prerequisites for this model to be sound:

- **Source queue**, **error queue**, and exchanges declared, with bindings matching routing keys.
- **Durable** error queue and republished messages with `deliveryMode=2` (`PERSISTENT`) when restart survival is required; also account for guarantees per queue type.
- Publisher enables **confirm mode**, along with `mandatory=true` and a **return handler** to detect messages routed to zero queues.
- Source consumer uses **manual ACK** or a listener container whose ACK semantics depend on recoverer success.
- **Stable event ID** across publishes/retries so the target consumer or replay deduplicates properly.
- Defined **retry budget, timeout, rate limit**, monitoring, and contingency plan when the error exchange/queue fails.

Do not confuse **published to an exchange** with **landed in the error queue**. An exchange routes messages; it is not a durable storage queue.

## 4. What Do Publisher Confirms Actually Confirm?

In AMQP 0-9-1, a publishing channel enables confirm mode via `confirmSelect()` **before publishing**. The broker then sends:

- **`basic.ack` (publisher confirm ACK)**: the broker accepted/handled the publish according to the semantics of the routed queues.
- **`basic.nack` (publisher confirm NACK)**: the publish attempt was not accepted by the broker due to an error condition; in multi-queue routing, some queues may still have received it.
- **No confirm within timeout**: outcome is **UNKNOWN**; never assume ACK or NACK.

For a **persistent message routed to a durable queue**, a confirm ACK is typically sent once the broker ensures persistence per that queue's semantics; for a **quorum queue**, quorum member acceptance is also required. However, publisher confirms do **not** confirm the error consumer processed the message, do not reflect a database transaction result, and do not replace backups or reconciliation.

### Single Publish Routed to Multiple Queues

If `errors.x` routes to two queues and **one queue rejects** (e.g., `overflow=reject-publish`), a confirm NACK **does not mean** the message failed to reach the other queue. Retrying with the same `eventId` can create a duplicate on the queue that accepted it.

## 5. `mandatory` and Publisher Returns: Why ACK Alone Is Not Enough

If an exchange **exists** yet has no binding to any queue and the publisher does not set `mandatory`, RabbitMQ can discard the message and still send a **publisher confirm ACK** because the exchange finished processing the publish.

With `mandatory=true`, the broker sends **`basic.return`** when a publish **cannot route to any queue**, and may still follow it with a **publisher confirm ACK**. Per RabbitMQ rules, when a mandatory message is returned, the **return is sent before the confirm** for that publish.

~~~mermaid
sequenceDiagram
    participant P as Error publisher
    participant B as RabbitMQ
    participant E as errors.x
    P->>B: basic.publish(mandatory=true)
    B->>E: Route
    Note over E: No queue matches binding
    B-->>P: basic.return(NO_ROUTE)
    B-->>P: publisher basic.ack
    Note over P: Outcome is UNROUTABLE,<br/>not safely stored
~~~

| Signal | Interpretation | Action on Source Delivery |
| --- | --- | --- |
| Confirm **ACK**, **no return**, valid route/queue | Error publish accepted by broker | Safe to ACK source after any other checks |
| Confirm **ACK** **and return** | Exchange processed it, but **no target queue** | **Do NOT ACK source** based on this publish |
| Confirm **NACK** | Broker did not confirm full acceptance | Keep responsibility for source, retry under control |
| Channel closed because exchange missing | Publish/protocol error, not `basic.return` | Hold source, fix topology/permissions |
| Timeout / connection loss | **UNKNOWN** | Do not assume failure; avoid early ACK; handle duplicates |

**`mandatory=true` does not verify every durable-storage condition.** It primarily detects **zero matching queue routes**; full/rejecting queues or disk/quorum failures require publisher confirms and broker monitoring.

## 6. Correct Handoff Sequence for Application Republishing

~~~mermaid
sequenceDiagram
    participant S as Source queue
    participant C as Source consumer
    participant E as Error exchange / queue
    C->>S: Receive delivery D, autoAck=false
    C->>C: Processing failed past retry budget
    C->>E: Publish error record (mandatory, persistent)
    E-->>C: Return? Confirm ACK/NACK?
    alt Confirm ACK and no return
        C->>S: basicAck(D.deliveryTag,false)
    else NACK / return / UNKNOWN
        C->>C: Do not acknowledge source success
        Note over C,S: Route to backoff recovery,<br/>possibly requeue or close channel
    end
~~~

The guiding rule is:

> **Release responsibility for the source delivery only after publishing the error copy has received the appropriate confirmation signal.**

Even so, publishing to the target and ACKing the source do **not form an atomic transaction**. Even when following this order strictly, duplicates can still happen. The goal of this workflow is to **prevent message loss from premature ACK**, not to magically achieve exactly-once delivery.

## 7. Failure Matrix: How Crash Timing Changes the Outcome

| Failure Point | Target Error Queue State | Source Delivery State | Consequence |
| --- | --- | --- | --- |
| Crash **before publish** | No error copy from this attempt | Unacked | Source can redeliver when connection closes |
| Publish sent, **confirm not yet received** | **UNKNOWN** | Unacked | Retry can duplicate; must be idempotent |
| Broker returns due to unroutable | No target queue received attempt | Unacked if coded properly | Fix DLX/binding; do not ACK early |
| Broker confirm **NACK** | Possibly unstored or partially routed across queues | Unacked | Retry/reconcile by `eventId` |
| Confirm **ACK**, crash **before source ACK** | Broker already accepted copy into error queue | Unacked | Crash → source redelivers → possible **two error copies** |
| **Sending source ACK**, connection drops | Error copy confirmed | Source ACK **UNKNOWN** | Source may redeliver; do not blindly double-ack tag |
| Source ACK processed by broker | Error copy confirmed | Source removed from unacked | Handoff finished at **broker level**, not business error handling |
| Source ACK **before** target confirm | Target may fail | Source already removed | **Data loss risk** — anti-pattern |

### Why Is “Exactly One Copy in the Error Queue” Hard?

RabbitMQ consumer ACKs and publisher confirms use **independent mechanisms**, often over **two separate channels**. There is no built-in distributed XA transaction spanning source ACK, error publish, and database side effects. Using `txSelect/txCommit` on a single AMQP channel **does not create an atomic transaction across a database or across queues/channels**, despite common misconceptions.

Proper practice is **at-least-once transfer + idempotent error sink**, or transferring responsibility via a **transactional outbox**.

## 8. When Outcome Is Unknown, Never Guess ACK or NACK

`waitForConfirmsOrDie(timeout)` and Spring `CorrelationData.getFuture().get(timeout)` can time out. **A timeout means the application has not observed confirmation**, not that the broker failed to persist the message.

~~~text
Publish error record E1
Broker stores E1 in errors.q
Broker sends confirm ACK
Network drops before client reads ACK

Application sees TIMEOUT
Yet errors.q may already contain E1
~~~

Therefore:

1. **Never ACK source** merely because `basicPublish` did not throw.
2. On confirm timeout, keep an **UNKNOWN** state in logs/outbox; if source is unacked, let it redeliver/retry with backoff.
3. Never mint a fresh `eventId` for the same original event on retries. Keep `eventId` stable and vary `publishAttemptId`.
4. The error queue processor must **deduplicate by business identity**, not delivery tag or `x-death` count.
5. For prolonged outages, **pause consumers / engage a circuit breaker** instead of tight infinite requeuing.

## 9. Broker DLX vs. Application Republish Have Different Histories

| Attribute | Broker DLX | Application Republish |
| --- | --- | --- |
| Trigger | Broker dead-letters message due to `rejected`, `expired`, `maxlen`, `delivery_limit` | Application code explicitly sends a new publish attempt |
| Configuration | `x-dead-letter-exchange`/policy on source queue | Exchange/routing key in code |
| `x-death` | Created and updated/compacted per `(queue,reason)` by broker | Not automatically recorded as an `x-death` step |
| Where publish is verified | Handled internally by broker; consumer receives no per-DLX publisher confirm | Application publisher receives confirms/returns |
| Can await internal target confirms? | Yes with properly configured **quorum at-least-once DLX** | Yes when application enables publisher confirms |
| Source ACK | Consumer calls `reject(...,false)`; broker owns dead-letter semantics | Consumer ACKs only after verifying error publish |
| Exception headers | Broker `x-death`, first/last-death | App/Spring recoverer may add `x-exception-*`, `retry_count` |

Specifically, since **RabbitMQ 4.0**, the broker does not trust client-supplied `x-death` headers as broker dead-letter history. Do not copy delivery headers verbatim and expect an application-republished message to keep incrementing `x-death.count` in the destination queue.

## 10. Choosing the Right Mechanism per Situation

| Requirement | Appropriate Approach |
| --- | --- |
| Consumer rejects without requeue and source already has DLX | **Broker DLX**; consider quorum at-least-once if source is quorum |
| Need custom error record formatting or tenant/error-type routing | **Application republish** + confirms/returns + idempotent error sink |
| Must record error intent atomically with business DB transaction | **Transactional outbox in the same DB transaction**, relay publishes with confirms |
| Simply discard expired/valueless messages | Broker reject/TTL with contract-defined auditing, avoiding unbounded DLQs |
| Need operator-approved replay after code fix | Parking queue with retention, ACLs, auditing, and bounded replay |
| Need to detect poison messages hitting quorum delivery limit | DLX/quorum policies, handle `delivery_limit`, log per broker version |

**Never use an error queue as a substitute for logging/auditing, and never use error logs as a durable message store.** They serve distinct lifecycles, access controls, and reconciliation requirements.

## 11. Designing the Error Message: IDs, Context, and Sensitive Data

An **error record** should contain enough context for investigation and replay without recklessly duplicating sensitive payloads:

~~~json
{
  "eventId": "invoice-evt-1042",
  "errorRecordId": "invoice-consumer:invoice-evt-1042",
  "originalExchange": "invoices.x",
  "originalRoutingKey": "invoice.created",
  "sourceQueue": "invoices.work.q",
  "errorCode": "PAYMENT_PROVIDER_UNAVAILABLE",
  "failedAtEpochMs": 1795842000000,
  "schemaVersion": 1
}
~~~

**`eventId`** must stay stable across retries. **`errorRecordId`** can use `(consumerGroup,eventId)` when only one terminal error record is needed per consumer group; if business rules allow multiple distinct terminal failures for the same event, the key must reflect that explicitly. **`publishAttemptId`** separately traces each send attempt and must never serve as the error-queue deduplication key.

### How Much Data Should Be Recorded

| Field | Include? | Notes |
| --- | --- | --- |
| `eventId`, `consumerGroup` | Yes | Stable business ID / processing group |
| Source exchange/queue/routing key | Yes | Supports route traceability |
| `errorCode`, `errorClass` | Yes | Controlled enum/error category |
| Timestamps/attempts | Yes | Clarify whether attempt count is app-side or broker-side |
| Original body | Per contract | Redact/encrypt, enforce retention, PII/access controls |
| Full stack trace | Not by default | Easily leaks secrets and bloats headers |
| Raw broker `x-death` | Do not treat as immutable audit | Read separate logs if needed; do not forge history |

If the original body must be stored for replay, enforce schema validation, max payload size, ACLs/TLS, and explicit TTL/retention. Never place credentials or token-bearing stack traces inside error headers.

## 12. Transient vs. Terminal Failures

**Do not route every exception to the error queue on the first failure.** A typical policy:

~~~mermaid
flowchart TD
    M["Received message"] --> V{"Valid schema/identity?"}
    V -->|"No"| T["Terminal/quarantine<br/>per policy"]
    V -->|"Yes"| X["Execute business logic"]
    X -->|"Success"| OK["Commit → ACK"]
    X -->|"Transient failure"| B{"Retry budget and<br/>deadline remaining?"}
    B -->|"Yes"| R["Backoff + jitter<br/>controlled retry"]
    B -->|"No"| T
    X -->|"Permanent failure"| T
    T --> P["Publish error record + confirms/returns"]
    P -->|"Confirmed"| A["ACK source"]
    P -->|"Unknown/failure"| H["Do NOT ACK source yet<br/>bounded recovery"]
~~~

Examples:

- **Transient**: HTTP 503 API error, connection timeout, DB deadlock—eligible for jittered, bounded retries.
- **Permanent**: invalid schema, missing contract object, immutable business rule violation.
- **Expired deadline**: no longer worthwhile to retry, though still needing audit/terminal handling per contract.
- **Broker error queue unavailable**: a **terminal-transfer infrastructure failure**, never a reason to ACK away the original message.

Error classification must align with **business decisions**, not merely exception class names.

## 13. Java Client: Topology for the Error-Queue Handoff Lab

This example uses **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`), **Java 11+**, broker `localhost:5672`, and a pre-created vhost `error-handoff-lab`. You need a lab account with declare, publish, and consume permissions; credentials come from `RABBITMQ_USER`/`RABBITMQ_PASSWORD`.

Because this code uses **application republishing**, the source queue **declares no DLX**. That keeps client publishing cleanly distinct from broker dead-lettering in the lab.

| Component | Name | Role |
| --- | --- | --- |
| Source direct exchange | `lab.invoice.events.x` | Receives original events |
| Durable source queue | `lab.invoice.work.q` | Holds incoming work messages |
| Error direct exchange | `lab.invoice.errors.x` | Receives error publish attempts |
| Durable error queue | `lab.invoice.errors.q` | Parking/error queue |
| Source routing key | `invoice.created` | Binding to work queue |
| Error routing key | `invoice.failed` | Binding to error queue |

~~~mermaid
flowchart LR
    P["Seed publisher"] --> S{"lab.invoice.events.x"}
    S -->|"invoice.created"| Q[("lab.invoice.work.q")]
    Q --> H["VerifiedErrorHandoff<br/>consumer + error publisher"]
    H --> E{"lab.invoice.errors.x"}
    E -->|"invoice.failed"| D[("lab.invoice.errors.q")]
~~~

### File `ErrorHandoffTopology.java`

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import java.io.IOException;

final class ErrorHandoffTopology {
    static final String SOURCE_EXCHANGE = "lab.invoice.events.x";
    static final String SOURCE_QUEUE = "lab.invoice.work.q";
    static final String ERROR_EXCHANGE = "lab.invoice.errors.x";
    static final String ERROR_QUEUE = "lab.invoice.errors.q";
    static final String SOURCE_KEY = "invoice.created";
    static final String ERROR_KEY = "invoice.failed";

    private ErrorHandoffTopology() {}

    static void declare(Channel ch) throws IOException {
        ch.exchangeDeclare(
            SOURCE_EXCHANGE, BuiltinExchangeType.DIRECT, true);
        ch.exchangeDeclare(
            ERROR_EXCHANGE, BuiltinExchangeType.DIRECT, true);

        ch.queueDeclare(
            SOURCE_QUEUE, true, false, false, null);
        ch.queueDeclare(
            ERROR_QUEUE, true, false, false, null);

        ch.queueBind(
            SOURCE_QUEUE, SOURCE_EXCHANGE, SOURCE_KEY);
        ch.queueBind(
            ERROR_QUEUE, ERROR_EXCHANGE, ERROR_KEY);
    }
}
~~~

**Note on durability:** durable exchanges/queues + persistent messages + publisher confirms strengthen broker-restart resilience, though queue type and cluster semantics still matter. **Classic durable queues** do not automatically replicate across cluster nodes like quorum queues. This lab starts with classic durable queues for simplicity; quorum queues are covered in a later section.

## 14. Java Client: Seed Publisher Generating Source Events with Confirms

The publisher declares topology, sends one new event with a unique `eventId`, enables `mandatory=true`, and waits for publisher confirm.

### File `ErrorSeedPublisher.java`

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;

public final class ErrorSeedPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("error-handoff-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            ErrorHandoffTopology.declare(channel);
            AtomicInteger returns = new AtomicInteger();
            channel.addReturnListener(returned -> {
                returns.incrementAndGet();
                System.err.println(
                    "RETURN original message: "
                    + returned.getReplyText());
            });

            channel.confirmSelect();
            String eventId = "invoice-event-" + UUID.randomUUID();
            String json = "{\"eventId\":\"" + eventId
                + "\",\"simulateFailure\":true}";
            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .contentType("application/json")
                    .deliveryMode(2) // persistent
                    .build();

            channel.basicPublish(
                ErrorHandoffTopology.SOURCE_EXCHANGE,
                ErrorHandoffTopology.SOURCE_KEY,
                true, properties,
                json.getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(5_000L);
            if (returns.get() > 0) {
                throw new IllegalStateException(
                    "Original event was unroutable");
            }
            System.out.println(
                "BROKER_CONFIRMED source eventId=" + eventId);
        }
    }
}
~~~

In this code, confirm only proves the broker handled the **initial publish**. It does **not** prove the source consumer processed it, nor does it guarantee a failed message will later be transferred successfully. Never rely on broker-generated message IDs: `eventId` here is publisher-assigned and must be stably managed in production.

## 15. Java Client: Verified Error-Message Handoff

This class demonstrates **fetching one message once via `basicGet(..., false)`**, not continuous polling. That makes failure windows easy to test in a lab, and is **not a high-throughput consumer design**.

Technical decisions:

1. Use **two channels**: one to **consume/ACK source**, one to **publish error**.
2. Keep only **one outstanding error message** on the publishing channel so its return callback and confirm correlate directly.
3. Call `confirmSelect()` before `basicPublish`.
4. Error message preserves the **original `messageId=eventId`** and adds a distinct `publishAttemptId` header.
5. **Do not copy untrusted `x-death`/source headers** into the error message; construct minimal new metadata.
6. **ACK source only after receiving publisher confirm ACK with zero mandatory returns.**
7. If source ACK was already *sent* when the connection fails, **never send an additional NACK on the same delivery tag**.

### File `VerifiedErrorHandoff.java`

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;

public final class VerifiedErrorHandoff {
    public static void main(String[] args) throws Exception {
        boolean exitAfterConfirm = args.length > 0
            && args[0].equals("exit-after-confirm");

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("error-handoff-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel source = connection.createChannel();
             Channel errorPublisher = connection.createChannel()) {

            // Topology must already exist from the seed step.
            // Do not auto-rebind here so NO_ROUTE can be tested.
            errorPublisher.confirmSelect();
            AtomicReference<String> returned =
                new AtomicReference<>();
            errorPublisher.addReturnListener(ret -> {
                returned.set(
                    "code=" + ret.getReplyCode()
                    + " text=" + ret.getReplyText());
            });

            GetResponse original = source.basicGet(
                ErrorHandoffTopology.SOURCE_QUEUE, false);
            if (original == null) {
                System.out.println("Source queue is empty");
                return;
            }

            long tag = original.getEnvelope().getDeliveryTag();
            boolean sourceAckAttempted = false;

            try {
                String eventId =
                    original.getProps().getMessageId();
                if (eventId == null || eventId.isBlank()) {
                    throw new IllegalArgumentException(
                        "Missing stable eventId");
                }

                String attemptId = UUID.randomUUID().toString();
                long failedAt = System.currentTimeMillis();
                var headers = Map.<String, Object>of(
                    "errorRecordId",
                    "invoice-consumer:" + eventId,
                    "originEventId", eventId,
                    "sourceQueue", ErrorHandoffTopology.SOURCE_QUEUE,
                    "sourceExchange",
                    original.getEnvelope().getExchange(),
                    "sourceRoutingKey",
                    original.getEnvelope().getRoutingKey(),
                    "errorCode", "SIMULATED_TERMINAL_FAILURE",
                    "publishAttemptId", attemptId,
                    "failedAtEpochMs", failedAt);

                AMQP.BasicProperties errorProps =
                    new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("application/json")
                        .deliveryMode(2)
                        .headers(headers)
                        .build();

                returned.set(null);
                errorPublisher.basicPublish(
                    ErrorHandoffTopology.ERROR_EXCHANGE,
                    ErrorHandoffTopology.ERROR_KEY,
                    true, // mandatory
                    errorProps,
                    original.getBody());

                // NACK/timeout throws an exception.
                errorPublisher.waitForConfirmsOrDie(5_000L);
                if (returned.get() != null) {
                    throw new IllegalStateException(
                        "Error publish was RETURNED: "
                        + returned.get());
                }

                System.out.println(
                    "TARGET_CONFIRMED eventId=" + eventId);

                if (exitAfterConfirm) {
                    // LAB ONLY: intentionally exit before source ACK.
                    // Demonstrates duplicate creation in error queue.
                    System.err.println(
                        "LAB INJECTION: exit before source ACK");
                    System.exit(42);
                }

                sourceAckAttempted = true;
                source.basicAck(tag, false);
                System.out.println(
                    "SOURCE_ACK_REQUESTED eventId=" + eventId);
            } catch (Exception failure) {
                System.err.println(
                    "HANDOFF_FAILED_OR_UNKNOWN: " + failure);

                if (!sourceAckAttempted && source.isOpen()) {
                    // One requeue in the lab only; exits on error.
                    // Production needs backoff and circuit breakers.
                    try {
                        source.basicNack(tag, false, true);
                    } catch (Exception nackFailure) {
                        System.err.println(
                            "NACK unknown: " + nackFailure);
                    }
                }
                // If ACK was already attempted, DO NOT double-NACK same tag.
                // Broker may already have received ACK; state is UNKNOWN.
                throw failure;
            }
        }
    }
}
~~~

### Practical Guarantees and Limits

- `waitForConfirmsOrDie` **does not verify routing**; the `basic.return` callback handles that.
- Because only one publish is outstanding on the error publishing channel, no sequence-to-eventId map is needed; concurrent production publishing must track sequences or `CorrelationData` individually.
- `source.basicAck` after target confirm only submits the client's ACK frame—**there is no independent receipt for a consumer ACK**. If the connection drops, the source ACK outcome is UNKNOWN.
- `basicNack(...,requeue=true)` runs **once in a single process** and then exits; production must never spin in a hot requeue loop when the error queue fails.
- `System.exit(42)` is the **sole lab fault-injection point**, active only when passing `exit-after-confirm`. Never copy it to production.
- The source message body is **preserved verbatim** for the error queue in the lab. Production must validate, redact/encrypt, and cap body size and retention.
- `messageId` is not an automatic RabbitMQ deduplication feature. The error queue can still hold two messages with the same `messageId`; the consumer/parking processor must enforce deduplication.

**This practice lowers data-loss risk from early ACK, yet does not make two channels atomic.** Achieving exactly-once DB side effects requires transaction/idempotency at the error processor or outbox/reconciliation.

## 16. Verification Steps When Source and Error Exchanges Differ

Run from the directory containing the compiled Java classes with RabbitMQ Java Client on the classpath:

~~~text
# 1. Seed publisher declares topology and sends one event.
java ErrorSeedPublisher

# 2. Consumer/republisher pulls one event and transfers it to errors.q.
java VerifiedErrorHandoff
~~~

### What to Verify Instead of Reading Logs Alone

| Before | After Successful Handoff |
| --- | --- |
| `lab.invoice.work.q` ready=1 | Ready=0, unacknowledged=0 |
| `lab.invoice.errors.q` ready=0 | Ready=1 (if no other error consumer is running) |
| Source unacked | Source ACK requested after target confirmed |
| No error record | Error record carries original `messageId` and `publishAttemptId` |

~~~bash
rabbitmqctl list_queues -p error-handoff-lab name messages_ready messages_unacknowledged consumers
~~~

Do not treat `ready=0` alone as proof of success: the source item might still be `unacknowledged`, another consumer might have picked up the error queue item, or routing might have sent it elsewhere. In the lab, ensure **no other consumers** attach to the source or error queue so measurements stay clear.

## 17. Lab A — Happy Path: Target Confirm Followed by Source ACK

**Goal:** verify event ordering on an error-free handoff.

1. Start with an **empty lab vhost/queues** and zero external consumers.
2. Run `ErrorSeedPublisher`.
3. Run `VerifiedErrorHandoff` **with no arguments**.
4. Observe `TARGET_CONFIRMED` **before** `SOURCE_ACK_REQUESTED`.
5. Check queue counts via CLI; inspect the error message's `messageId` and headers.
6. Do not ACK/consume the error queue message until inspection is complete.

Expected behavior is one message moving from source to error queue, though **you should measure this yourself in the lab** rather than treating text here as a live run.

### Question

If `source.basicAck(tag,false)` does not throw, can we conclude the error processor's database has already written an audit record? **No.** The error processor is a downstream stage; confirms only verify broker-level handling.

## 18. Lab B — Exchange Exists Without Binding: ACK Can Still Accompany Return

**Goal:** observe why waiting for confirms alone is insufficient.

1. Run the seed publisher to declare topology and publish a new event.
2. In the **RabbitMQ Management UI for the lab vhost**, temporarily **unbind** `lab.invoice.errors.q` from `lab.invoice.errors.x` for routing key `invoice.failed`.
3. Run `VerifiedErrorHandoff`. The code intentionally **does not redeclare/rebind** target topology, exposing misconfiguration.
4. The broker can emit `basic.return(NO_ROUTE)` followed by publisher confirm ACK; the code catches the return and **does not ACK source**.
5. The source message is requeued once and the process exits; verify the error queue has **no** new entry from this attempt.
6. **Restore the binding** in the lab vhost, then rerun handoff to complete transfer.

**Never perform unbind tests in production.** A **missing exchange** is a different failure class: the broker closes the channel with a protocol exception rather than issuing a normal `basic.return(NO_ROUTE)`.

## 19. Lab C — Error Queue Rejects Publishes

**Goal:** simulate `publisher confirm NACK` when the target is full.

1. Create **a new error queue** in the lab vhost with `max-length=1` and `overflow=reject-publish`.
2. Move the `errors.x/invoice.failed` binding to the new queue, avoiding simultaneous bindings to multiple queues if isolating a single target.
3. Pre-publish one message to the target to hit its length limit.
4. Seed one source event and run `VerifiedErrorHandoff`.
5. Observe publisher confirms; when the broker rejects the target publish, the code does not ACK source and the message redelivers after one requeue.
6. Restore capacity and binding, then verify the error record transfers cleanly on retry.

| Outcome | What It Does **NOT** Prove |
| --- | --- |
| Publisher confirm NACK | Target queue holds zero messages |
| Return | Broker durably stored target copy |
| `basicPublish` without exception | Broker confirmed the publish |
| Source requeued | Next retry won't produce a duplicate error record |

If an error exchange routes to multiple queues simultaneously and one accepts while another rejects, the producer can receive a **NACK for the publish** even though the other queue stored the message. Each receiving group needs idempotency/reconciliation.

## 20. Lab D — Crash After Confirm, Before Source ACK: Duplicates Are Possible

**Goal:** reproduce the failure window where even proper ordering cannot avoid duplicates.

~~~text
# Ensure topology/binding are valid and source has one message.
java ErrorSeedPublisher

# Run this flag ONLY in the LAB:
java VerifiedErrorHandoff exit-after-confirm

# Process exits before source basicAck. Once the broker
# detects connection closure, source may be requeued.
java VerifiedErrorHandoff
~~~

Expected observations:

- First run: **the target error queue received one copy with `eventId=E`**, while source stayed unacked.
- After process exit and connection closure, the unacked source delivery can requeue.
- Second run publishes **another error copy with the same `eventId`**, carrying a new `publishAttemptId`.
- Source is ACKed on the second run; the error queue may contain **two copies**.

**Conclusion:** transfer is **at-least-once**, not exactly-once. The error processor must dedupe on `errorRecordId`/`eventId` and guard business side effects inside transactions.

## 21. Lab E — Confirm Timeout or Connection Loss: UNKNOWN State

Goal: distinguish **“no confirmation received”** from **“broker rejected publish.”**

In a **controlled lab vhost**, inject network faults or drop the connection of **only the lab process** right after sending the error publish and before the confirm returns. Never disrupt a production broker or sever other applications' connections.

### Expected Scenario

~~~text
1. Source consumer receives eventId=E.
2. Error publisher sends E to errors.x.
3. Connection drops / confirm times out.
4. Application DOES NOT ACK source.
5. Upon reconnect, source E may redeliver.
6. Error queue may already hold E from attempt #1.
7. Attempt #2 may append another E.
~~~

**You cannot assume “attempt #1 failed” merely because the client saw a timeout.** Even when the broker disruption is temporary, unthrottled retries without backoff can overload the error queue further.

### What to Measure

| Signal | Role |
| --- | --- |
| `publishAttemptId` | Differentiate individual send attempts |
| `eventId` and `errorRecordId` | Correlate copies belonging to one business event |
| `confirmAck/Nack/Timeout` | Outcome observed by publisher |
| `sourceAckRequested` | Whether the application requested source ACK |
| Source `ready/unacknowledged` | Whether source item is queued or in flight |
| Error queue `ready/unacknowledged` | Whether error record arrived and was handled |
| Error processor unique constraint | Whether duplicate side effects were suppressed |

## 22. Lab F — Comparing Broker DLX and Application Republish

Create **a separate test topology** using broker DLX:

~~~java
// Fresh source queue, not already declared with differing x-arguments.
channel.exchangeDeclare(
    "lab.broker.dlx", com.rabbitmq.client.BuiltinExchangeType.DIRECT,
    true);
channel.queueDeclare(
    "lab.broker.failed.q", true, false, false, null);
channel.queueBind(
    "lab.broker.failed.q", "lab.broker.dlx", "failed");
channel.queueDeclare(
    "lab.broker.work.q", true, false, false,
    java.util.Map.of(
        "x-dead-letter-exchange", "lab.broker.dlx",
        "x-dead-letter-routing-key", "failed"));
~~~

Consumer reads a delivery from `lab.broker.work.q` and calls:

~~~java
channel.basicReject(
    delivery.getEnvelope().getDeliveryTag(),
    false // do not requeue
);
~~~

When the broker actually dead-letters the message, the copy in `lab.broker.failed.q` can carry:

~~~text
x-death[queue=lab.broker.work.q,reason=rejected,count=1]
x-first-death-queue=lab.broker.work.q
x-last-death-reason=rejected
~~~

By contrast, Java `VerifiedErrorHandoff` **application republish** issues a **brand-new published message** on `errors.x`. Never assume it carries broker `x-death`. To know why it entered the error queue, the application must explicitly store **`errorCode`, `sourceQueue`, `originalRoutingKey`, `eventId`, and `attempt`**.

**Important:** `basicReject(...,false)` with broker DLX **does not wait for a consumer-observed publisher confirm**. If your business contract requires at-least-once DLX transfer from a **quorum source queue**, see the quorum section below.

## 23. Spring AMQP: Enabling Correlated Confirms and Returns

For Spring Boot 3 / Spring AMQP 3.2 (Java 17+), reference configuration:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: error-handoff-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
        retry:
          enabled: false
~~~

In Spring:

- `publisher-confirm-type: correlated` tracks confirms via `CorrelationData`.
- `publisher-returns: true` + `template.mandatory: true` detects messages routed to no target queue.
- `acknowledge-mode: auto` means **the Spring container ACKs after the listener/recoverer finishes cleanly** per its semantics; **distinct from AMQP `autoAck=true`** in the Java Client.
- `prefetch: 1` simplifies the lab and limits in-flight retention if the error queue becomes unavailable.
- `retry.enabled: false` prevents adding an extra Boot retry interceptor **on top of the manual interceptor configured next**.

**When an environment defines multiple Rabbit connection factories or `RabbitTemplate` beans**, make sure confirms/returns are configured on the **exact `RabbitTemplate` used for republishing**, not just a different default template.

## 24. Spring AMQP: `RepublishMessageRecovererWithConfirms`

Spring provides **`RepublishMessageRecoverer`** to forward failed messages to another exchange after retries exhaust. However, standard **`RepublishMessageRecoverer` does not wait for publisher confirms**; it can return right after sending without knowing whether the broker accepted it.

Spring AMQP offers **`RepublishMessageRecovererWithConfirms`**, supporting:

- With `ConfirmType.CORRELATED`: awaits confirm; raises an exception on publisher NACK or mandatory return when the template is configured properly.
- With `ConfirmType.SIMPLE`: awaits confirmation via channel `waitForConfirmsOrDie`.
- Configurable **confirm timeout**, defaulting to roughly 10 seconds in the API.

### Spring Example: Retry Interceptor + Confirm-Enabled Recoverer

~~~java
import org.aopalliance.aop.Advice;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.retry.RepublishMessageRecovererWithConfirms;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class VerifiedRepublishConfig {
    @Bean
    Advice verifiedRetryAdvice(RabbitTemplate rabbitTemplate) {
        var recoverer = new RepublishMessageRecovererWithConfirms(
            rabbitTemplate,
            "lab.invoice.errors.x",
            "invoice.failed",
            CachingConnectionFactory.ConfirmType.CORRELATED);
        recoverer.setConfirmTimeout(5_000L);

        return RetryInterceptorBuilder.stateless()
            .maxAttempts(3) // Includes initial delivery attempt.
            .backOffOptions(500L, 2.0, 2_000L)
            .recoverer(recoverer)
            .build();
    }

    @Bean
    SimpleRabbitListenerContainerFactory verifiedContainerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory,
            Advice verifiedRetryAdvice) {
        var factory = new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setAdviceChain(verifiedRetryAdvice);
        factory.setPrefetchCount(1);
        factory.setConcurrentConsumers(1);
        // When recoverer FAILS, do NOT ACK source.
        // requeue=true can create a hot loop while target stays down:
        // production needs circuit breakers/consumer pause/backoff.
        factory.setDefaultRequeueRejected(true);
        return factory;
    }
}
~~~

### Listener Using the Custom Factory

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class FailedInvoiceListener {
    private final InvoiceService invoiceService;

    public FailedInvoiceListener(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @RabbitListener(
        queues = "lab.invoice.work.q",
        containerFactory = "verifiedContainerFactory")
    public void onInvoice(byte[] payload) {
        // Placeholder service with transaction/idempotency.
        // In the lab, throw an exception here to test maxAttempts.
        invoiceService.applyIdempotently(payload);
    }
}
~~~

`InvoiceService` is a business service to implement separately; the example focuses on retry/recoverer wiring.

### Once the Recoverer Runs

After the listener fails **three times within the interceptor-managed invocation**, the recoverer receives the message and failure cause:

1. Recoverer republishes the message to `lab.invoice.errors.x` with routing key `invoice.failed`.
2. Recoverer **waits for publisher confirm** instead of returning immediately after sending.
3. If the target confirms properly with no return, the recoverer **returns cleanly**.
4. The container can **ACK source** under Spring AUTO mode.
5. If the recoverer throws on NACK/return/timeout, the container's error path decides requeue vs. reject according to configuration.

**This is not an exactly-once guarantee**: if the target confirms successfully yet source ACK is lost, source can redeliver and the recoverer can emit a duplicate. The error queue processor still requires idempotency.

### Limits to Check Before Production

- `factory.setDefaultRequeueRejected(true)` avoids silently dropping failures when the recoverer fails, **but can create a hot requeue loop** while the target is down. Add circuit breakers, consumer pause, and out-of-band backoff where needed.
- Spring's `ConditionalRejectingErrorHandler` treats certain fatal exceptions specially; never assume every error follows `defaultRequeueRejected` if classified fatal. Verify against your exact framework version.
- Avoid accidentally enabling **two retry interceptors** (Boot's built-in retry plus a custom factory retry).
- Spring recoverers can attach exception metadata headers. Strip PII/secrets and full stack traces; configure redaction and retention.
- With **stateless retry**, attempts happen inside a single listener invocation; across connection drops, manage attempt budgets via durable retry state. Never assume `maxAttempts(3)` caps total executions across redeliveries.
- Use a **dedicated error `RabbitTemplate`/connection factory** when topology, quotas, channel caches, or publish permissions need isolation; configure confirms/returns on the actual template in use.

## 25. Comparing Spring Recoverers: With vs. Without Confirms

| Error Handling Approach | What It Does | When Source May Be ACKed |
| --- | --- | --- |
| Plain `RepublishMessageRecoverer` | Republishes error with added metadata | Recoverer can return **before publisher confirm** |
| `RepublishMessageRecovererWithConfirms` | Republishes and **awaits broker confirm/return** | After recoverer returns cleanly, container ACKs per mode |
| `RejectAndDontRequeueRecoverer` | Requests reject without requeue | Broker DLXs or drops per source queue setup |
| Custom recoverer + `RabbitTemplate`/`CorrelationData` | Full control of publish/confirm/routing/tracking | Only after custom verification succeeds |
| Transactional outbox | Persists handoff intent durably in DB | ACK source after DB commit; relay publishes error out-of-band |

When **verifying error-queue publish outcomes** is required, **`RepublishMessageRecovererWithConfirms`** or a custom confirm-aware recoverer fits the goal much better than plain `RepublishMessageRecoverer`. Still, the framework cannot turn target-publish + source-ACK into an atomic transaction, so duplicate handling remains mandatory.

## 26. Error Queue Processors Must Be Idempotent

At-least-once application republishing can leave **two or more copies** of the same failure in `errors.q`. If the error processor sends an alert email, opens a ticket, bills a fee, or auto-replays on every copy, duplicates will multiply side effects.

A simple defense is a **unique key on business identity**, committing before ACK.

### PostgreSQL Table for the Lab

~~~sql
CREATE TABLE IF NOT EXISTS lab_parked_errors (
    consumer_group VARCHAR(100) NOT NULL,
    event_id       VARCHAR(160) NOT NULL,
    first_seen_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    status         VARCHAR(32) NOT NULL DEFAULT 'PARKED',
    PRIMARY KEY (consumer_group, event_id)
);
~~~

### Spring Service Deduplicating via Unique Constraint

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ParkedErrorStore {
    private final JdbcTemplate jdbc;

    public ParkedErrorStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void recordOnce(String eventId) {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing eventId");
        }
        jdbc.update(
            "INSERT INTO lab_parked_errors(consumer_group,event_id) "
            + "VALUES (?,?) ON CONFLICT DO NOTHING",
            "invoice-consumer", eventId);
        // If already present, INSERT is skipped without creating
        // a second ticket / side effect for (consumerGroup, eventId).
    }
}
~~~

### Error Listener Enabled Only When Processing in the Lab

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("error-processor-lab")
public class IdempotentErrorListener {
    private final ParkedErrorStore store;

    public IdempotentErrorListener(ParkedErrorStore store) {
        this.store = store;
    }

    @RabbitListener(queues = "lab.invoice.errors.q")
    public void onError(Message message) {
        String eventId =
            message.getMessageProperties().getMessageId();
        store.recordOnce(eventId); // Transaction COMMITs before return.
        // Spring AUTO ACKs after listener succeeds.
    }
}
~~~

**This is only a DB idempotency example for the lab.** If side effects hit external systems (emails, support tickets, payment APIs), a DB unique `INSERT` alone **does not** enforce once-only execution externally. You need outboxes/workflows/provider idempotency keys and durably tracked completion state.

When you legitimately need **multiple distinct error records** for the same event across stages, widen the key to `(consumer_group,event_id,error_type)` or a more specific business key; never arbitrarily use `publishAttemptId` as the deduplication key.

## 27. Transactional Outbox: Persisting Responsibility Before Source ACK

Direct application republishing from a consumer solves many cases, yet still forces the client to keep both source and target channels open across failure windows. When the business requires **strong reconcilability**, another pattern is writing the error-handoff intent to an **outbox inside a DB transaction** and ACKing the source after commit.

~~~mermaid
sequenceDiagram
    participant Q as Source queue
    participant C as Consumer
    participant DB as Outbox DB
    participant R as Outbox relay
    participant E as Error queue
    Q->>C: Deliver eventId=E1
    C->>DB: INSERT error_outbox(E1) in transaction
    DB-->>C: COMMIT
    C->>Q: ACK source (after COMMIT)
    R->>DB: Poll pending E1
    R->>E: Publish E1, mandatory+confirms
    E-->>R: Confirm ACK (+ no return)
    R->>DB: Mark confirmed
~~~

### Illustrative Schema

~~~sql
CREATE TABLE IF NOT EXISTS lab_error_outbox (
    error_record_id VARCHAR(240) PRIMARY KEY,
    event_id        VARCHAR(160) NOT NULL,
    consumer_group  VARCHAR(100) NOT NULL,
    error_code      VARCHAR(80) NOT NULL,
    payload_json    JSONB NOT NULL,
    state           VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    attempts        INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    confirmed_at    TIMESTAMPTZ
);
~~~

Consumer error branch, **within one DB transaction**:

~~~sql
INSERT INTO lab_error_outbox (
    error_record_id, event_id, consumer_group,
    error_code, payload_json
) VALUES (
    'invoice-consumer:invoice-evt-1042',
    'invoice-evt-1042',
    'invoice-consumer',
    'TERMINAL_INVOICE_FAILURE',
    '{"eventId":"invoice-evt-1042"}'::jsonb
)
ON CONFLICT (error_record_id) DO NOTHING;
-- COMMIT succeeds before consumer ACKs source.
~~~

If the source ACK is lost, the event redelivers: `ON CONFLICT DO NOTHING` prevents writing duplicate outbox records. If the outbox DB transaction fails to commit, **do not ACK source**. The outbox relay publishes to the error queue with confirms/returns and only marks `CONFIRMED` upon receiving the proper signal.

### Outbox Still Must Handle UNKNOWN

If the relay publishes E1 and the broker stores it, yet the connection drops before the confirm arrives, the outbox record stays `PENDING/UNKNOWN`. The next relay pass can publish E1 again. This remains at-least-once transfer; the error sink must deduplicate.

**An outbox does not merge the DB and RabbitMQ into one atomic transaction.** It establishes a **durable ownership point** in the database so publish intent survives process crashes.

## 28. Quorum Queue At-Least-Once Dead-Lettering as an Alternative

If the application prefers **broker DLX** over application republishing, RabbitMQ provides **at-least-once dead-lettering** for **quorum source queues**. The broker runs an **internal dead-letter consumer** that forwards messages and awaits internal publisher confirms before clearing responsibility on the source.

Key prerequisites per RabbitMQ documentation:

1. Source queue is a **quorum queue**.
2. Policy/arguments specify `dead-letter-strategy=at-least-once`.
3. `overflow=reject-publish`, **not** default `drop-head`.
4. `dead-letter-exchange` and routing/bindings exist to an accepting target.
5. Required feature flags/versions are met (docs note `stream_queue` prerequisite in relevant versions) alongside sufficient RAM/disk.

~~~mermaid
flowchart LR
    S[("source.quorum.q<br/>at-least-once DLX")] -->|"Consumer reject,<br/>requeue=false"| INT["Internal dead-letter consumer"]
    INT -->|"Publish + internal confirms"| E{"errors.x"}
    E --> D[("errors.quorum.q")]
    INT -.->|"Settle at source only<br/>after target confirms"| S
~~~

### Illustrative Policy in Lab Vhost

~~~bash
# Illustrative only; DO NOT run on production queues.
rabbitmqctl set_policy -p error-handoff-lab qq-dlx '^lab\.quorum\.source\.q$' '{"dead-letter-strategy":"at-least-once","overflow":"reject-publish","dead-letter-exchange":"lab.invoice.errors.x","dead-letter-routing-key":"invoice.failed"}' --apply-to queues
~~~

**The source queue must truly be declared as quorum** beforehand; policies do not convert classic queues into quorum queues. When the target goes down, pending dead letters can **remain in the source**, continuing to count toward resource/length limits and exerting publisher backpressure. That is a property of stronger guarantees, not a bug to erase by raising limits indefinitely.

| Aspect | Application Republish + Confirms | Source Quorum At-Least-Once DLX |
| --- | --- | --- |
| Who publishes the error message | Java/Spring consumer | Broker internal consumer |
| Who waits for confirms | Application | Broker |
| Consumer customizes error body/route | Easy to customize | Depends on DLX config, headers, and routing |
| Needs app ACK on source? | Yes, after publish confirmed | Consumer rejects without requeue; broker manages dead-letter lifecycle |
| When target goes down | Consumer must retain source/retry/outbox | Pending dead letters can remain in source quorum queue |
| Can duplicates happen? | **Yes** | **Yes** (at-least-once) |
| Best suited for | Custom error record logic, rich business rules | Managed broker DLX with stronger transfer durability |

**Never assume ordinary RabbitMQ dead-lettering is already at-least-once**: many topologies still run **at-most-once DLX**, risking message loss when the target fails. Verify queue type, effective strategy, and run fault-injection tests.

## 29. Protecting the Error Queue from Overload or Turning into a “Data Graveyard”

Retaining error messages forever bloats disk and backups; deleting them too fast destroys forensic evidence. Therefore an error queue needs:

- A **retention policy** aligned with data/audit obligations, byte/storage caps, and message-age tracking.
- **Separate permissions** for error consumers/repair tools; never let every service replay freely.
- **Tested dead-letter escalation routing** where needed, without forming infinite cycles.
- **Rate limits** on repair/replay so recovering from an outage and replaying everything at once doesn't trigger a retry storm.
- **Idempotent replay** keyed by `eventId`; error records may coexist with originals or already-completed items.
- **PII redaction/encryption**, TTLs, and policy-driven deletion; never log raw sensitive payloads.
- A **capacity budget** sized to body size, confirm rate, and active consumer count.

An `errors.q` configured with `max-length` and `drop-head` can **silently drop older errors**. If error records are “must-retain” data, do not use `drop-head` just to keep dashboards clean; use `reject-publish`/outbox, storage planning, and alerts.

## 30. Managing Prefetch, Concurrency, and Confirm Timeouts

With application republishing inside a consumer callback, waiting 5–10 seconds for a confirm **holds the source delivery unacknowledged**. If multiple consumers stall simultaneously because the error exchange is broken, in-flight deliveries and RAM grow:

~~~text
8 consumers × prefetch 20 = up to ~160 deliveries
held/awaiting ACK across those consumers
~~~

This estimates the in-flight window, **not how many messages are actively executing in parallel**. Also account for real worker threads, payload sizes, DB pools, and thread usage.

### Operational Guidelines

| Parameter | Design Recommendation |
| --- | --- |
| Prefetch | Small/moderate cap sized to memory and processing speed |
| Concurrency | Never exceed DB/API capacity or broker publish channel capacity |
| Confirms window | Bound outstanding republishes; avoid unbounded queueing |
| Timeout | Matched to broker latency and SLOs; don't set tiny timeouts to “go faster” |
| Backoff/circuit breaker | When error queue stays down, **pause/throttle consumers** instead of hot requeuing |
| Error body size | Validate size, reject/quarantine oversized/corrupt payloads |
| Quorum health | Monitor majority, leader failovers, and target disk usage |

**Never share one `Channel` across multiple worker threads for unsynchronized `basicPublish` calls.** Delivery tags belong to the consuming channel; publisher sequence numbers belong to the publishing channel and must correlate accurately. In Spring, templates/caches manage channels, yet concurrency limits and channel telemetry remain essential.

## 31. Metrics and Logs Proving the Handoff Pipeline Works

Measuring only **source ready dropping** or **error queue ready rising** tells you nothing about how safely each event was handed off. At minimum track:

| Metric | Question Answered |
| --- | --- |
| `error_publish_attempts_total` | How many error publishes did the app attempt? |
| `error_publisher_confirm_ack_total` | How many were ACKed by the broker? |
| `error_publisher_confirm_nack_total` | How many were NACKed by the broker? |
| `error_publish_returned_total` | How many failed to route to any queue? |
| `error_publish_unknown_total` | How many timed out or lost connection? |
| `source_ack_requested_total` | At what rate did the app issue source ACKs? |
| `source_redelivery_total` | Are source messages redelivering after failovers/crashes? |
| `error_queue_ready/unacked/age` | Are error records arriving, stuck, or aging out? |
| `error_dedup_conflicts_total` | How many duplicates did the error store suppress? |
| `outbox_pending/unknown_age` | Are events stuck pending or awaiting reconciliation? |
| `recoverer_failures_total` | Is the Spring recoverer throwing on NACK/return/timeout? |
| `dlx_transfer_failures / pending` | Is broker at-least-once DLX backed up due to target issues? |

### Sample Structured Log

~~~json
{
  "service": "invoice-consumer",
  "eventId": "invoice-event-1042",
  "errorRecordId": "invoice-consumer:invoice-event-1042",
  "publishAttemptId": "attempt-34",
  "sourceQueue": "lab.invoice.work.q",
  "errorExchange": "lab.invoice.errors.x",
  "errorRoutingKey": "invoice.failed",
  "errorCode": "SIMULATED_TERMINAL_FAILURE",
  "targetPublishOutcome": "CONFIRMED",
  "mandatoryReturn": false,
  "sourceAckAction": "ACK_REQUESTED",
  "sourceRedelivered": false
}
~~~

This is an **illustrative application-emitted log**, not JSON emitted by RabbitMQ. `ACK_REQUESTED` indicates the app called source ACK, **not a guarantee the broker processed the ACK** if the connection just broke.

**Never attach `eventId`, `errorRecordId`, `publishAttemptId`, or delivery tags as per-message Prometheus labels** due to unbounded cardinality. Keep IDs in structured logs/traces; aggregate metrics by queue, consumer group, `errorCode`, and outcome.

### CLI Check in the Lab

~~~bash
rabbitmqctl list_queues -p error-handoff-lab name messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p error-handoff-lab
~~~

Cross-check **Management UI, publisher logs, and DB unique constraints**. An empty error queue may simply mean an error listener consumed the items; never assume `ready=0` implies message loss.

## 32. Symptom-Based Troubleshooting

| Symptom | Likely Cause | What to Check |
| --- | --- | --- |
| `basicPublish` succeeds without error yet `errors.q` stays empty | Exchange didn't route, missing mandatory return handling | Enable `mandatory`, inspect bindings and returns |
| Publisher confirm ACK received yet app logs error | Mandatory return fired before confirm | Check return callback / `CorrelationData.getReturned()` |
| Confirm NACK when `errors.q` is full | Target uses `reject-publish` or resource error | Inspect queue policy, backpressure, outbox |
| Publish to nonexistent exchange | Broker closes channel, not a normal return | Read shutdown signal, verify exchange exists |
| Timeout yet `errors.q` still received message | Confirm ACK lost in transit | Keep `eventId`, retry safely, deduplicate |
| Source redelivers after target confirmed | Crash / lost source ACK | Check failure windows, deduplicate error records |
| Error queue has two copies with same `messageId` | At-least-once application republish | Enforce `errorRecordId` / DB unique constraint |
| Spring error recoverer still ACKs source on unconfirmed publish | Non-confirming recoverer, wrong confirm type/config | Verify `RepublishMessageRecovererWithConfirms` and returns |
| Source hot-requeues while `errors.x` is down | `defaultRequeueRejected=true`, unthrottled retry loop | Pause consumers/circuit breaker, fix topology |
| Source message dropped after Spring exception | Fatal error handler, requeue policy, or DLX mismatch | Inspect error handler and broker delivery path |
| Body altered or headers missing after republish | Recoverer built a new message or sanitized metadata | Define explicit schema, versioning, `errorCode` |
| No `x-death` after application republish | Not broker DLX; RabbitMQ 4.0+ ignores client `x-death` | Record application-owned error metadata |
| DLQ empty even though consumer rejected with `requeue=false` | Missing DLX/binding on source or target error | Check broker logs and DLX strategy |
| Source quorum full despite low Ready count | Pending at-least-once dead letters holding capacity | Check target health and internal DLX worker |
| Error queue full and relay retries endlessly | Missing retention, rate limit, or backoff | Set quotas and terminal-escalation runbook |

### A Subtle Caveat

If an **application republish** sets `mandatory=true` and the **target exchange routes to two queues**, having **just one queue** match prevents a mandatory return. Publisher confirms may NACK if the other queue rejects, or ACK if all routed queues accept; confirms never give you a **per-consumer-group receipt**. Fan-out across groups requires independent reconciliation.

## 33. Runbook: Error Exchange or Error Queue Unavailable

**Step 1 — Verify the symptom**

1. Read channel/connection errors; separate **NO_ROUTE**, **confirm NACK**, and **UNKNOWN**.
2. Confirm the exchange exists, the error queue exists, routing-key bindings match, and vhost permissions allow publishing.
3. Check error queue length/overflow/TTL, quorum leader/majority health, and disk/memory alarms.
4. Determine how many **source deliveries are unacked** and whether apps are hot-requeuing.

**Step 2 — Stop incident amplification**

1. During prolonged target outages, **pause or trip the circuit breaker** on affected source consumers/republishers.
2. Never raise prefetch or concurrency to “push harder” into a broken target.
3. Keep outbox/source events durable; never ACK source messages away just to drop Ready counts.
4. Retry with **bounded backoff + jitter** so all instances do not retry in lockstep.
5. If the target DLQ is full, never purge uninvestigated error messages merely to make space.

**Step 3 — Recover**

1. Restore topology, permissions, queue capacity, or cluster quorum in an authorized manner.
2. Send **one canary test message** with `mandatory` + confirms; verify returns and destination arrival.
3. Re-enable consumers/relays incrementally with rate limits while watching error queue age.
4. Reconcile `CONFIRMED`/`UNKNOWN`/`PENDING` outbox rows against actual IDs in the error store.
5. Use **idempotent replay** and audit trails for items confirmed at target yet redelivered at source.
6. Write a postmortem: root cause, verified event count, UNKNOWNs, duplicates, outage duration, and preventive actions.

**Never declare “zero messages lost” from publisher confirm counts alone without reconciling against the error sink or durable outbox.**

## 34. Security and Access Controls When Transferring Failed Messages

- **Vhost/ACL:** source consumers need read on the source queue; error publishers need write on the error exchange; separate accounts and configure permissions where feasible.
- **TLS & credentials:** encrypt network links appropriately; inject credentials via secrets manager or environment, never hardcoded in source.
- **Body & headers:** never leave full stack traces, access tokens, payment details, or PII in DLQs without explicit policy controls.
- **Schema validation:** do not blindly trust external headers; validate `eventId`, routing, `errorCode`, and payload size.
- **Retention:** define TTLs, backups, deletion policies, and read/replay authorization for the error queue.
- **Replay authorization:** replays can re-trigger sensitive side effects; enforce audits, approvals where required, and idempotency.
- **DoS protection:** rate-limit error publishing/retries, cap queue bytes, bound outstanding confirms, and limit consumer concurrency.
- **Cluster operations:** test failovers and unavailable quorum targets in staging; never deliberately disrupt production brokers.

## 35. Pre-Production Review Checklist

- [ ] Clearly defined whether **broker DLX** or **application republish** handles each failure type.
- [ ] Explicit transient/permanent classification, `maxAttempts`, backoff+jitter, and deadlines.
- [ ] Error exchange, routing key, error queue, bindings, and permissions verified.
- [ ] Error queue is durable/quorum and republished messages are persistent per contract.
- [ ] Republisher enables publisher confirms **before publishing**.
- [ ] `mandatory=true` and **return handler** enabled and checked alongside confirms.
- [ ] `ACK/NACK/RETURN/UNKNOWN` handled distinctly; returning from `basicPublish` never treated as success.
- [ ] Source ACK issued **only after** error publish confirms cleanly or outbox DB transaction commits.
- [ ] No double-ACK or double-NACK on a delivery tag after a source ACK was attempted and failed uncertainly.
- [ ] Stable `eventId`/`errorRecordId` paired with a distinct `publishAttemptId`.
- [ ] Error processor / durable store is idempotent via unique constraints or equivalent guards.
- [ ] Backpressure/retry policy handles full or unavailable error queues without infinite hot requeues.
- [ ] In Spring, verified `RepublishMessageRecovererWithConfirms`, proper `ConfirmType`, and mandatory returns.
- [ ] Verified Spring `AUTO` vs. AMQP `autoAck`, exception classification, error handlers, and container retries.
- [ ] Where durable DB source tracking is required, DB outbox commits atomically and a relay publishes with confirms.
- [ ] Where quorum at-least-once DLX is used, verified `overflow`, version/features, quorum health, and pending DLX behavior.
- [ ] Tested missing binding, full-queue NACK, UNKNOWN timeout, and crash after confirm before ACK.
- [ ] Dashboards track source/error ready+unacked, confirms, returns, UNKNOWNs, DLQ age, and dedup conflicts.
- [ ] Retention policy, investigation/replay access controls, auditing, and PII redaction are in place.
- [ ] No unapproved fault injection, purges, or binding edits in production.

## 36. Self-Check Questions and Exercises

1. Why does `basicPublish` returning normally **not** prove a message reached the error queue?
2. What does a publisher confirm ACK verify, and what does it not verify?
3. With `mandatory=true` on an unroutable publish, which signals can RabbitMQ send and in what order?
4. If confirm ACK arrives alongside `basic.return(NO_ROUTE)`, may you ACK the source delivery?
5. How does publishing to a **nonexistent exchange** differ from publishing to an exchange with no matching binding?
6. Why does a confirm NACK on a message routed to two queues not guarantee neither queue received it?
7. Distinguish consumer `basicNack(tag,false,false)` from publisher confirm NACK.
8. How can crashing after target confirm yet before source ACK create duplicates?
9. Why must you never NACK the same delivery tag after attempting source ACK and encountering a channel failure?
10. Should `publishAttemptId` be used as the deduplication key instead of `eventId`? Explain.
11. Does application republishing automatically increment `x-death.count`?
12. In Spring, how does `RepublishMessageRecoverer` differ from `RepublishMessageRecovererWithConfirms`?
13. Why is setting `publisher-confirm-type=correlated` without returns/`mandatory` insufficient to catch `NO_ROUTE`?
14. When the recoverer throws due to confirm timeout, what risk does `defaultRequeueRejected=true` introduce?
15. How does Spring `AUTO` ACK differ from AMQP `autoAck=true`?
16. If the error processor uses a DB unique constraint, does that alone prevent duplicate emails on external systems?
17. Which loss window does a transactional outbox close, and why can it still publish duplicates?
18. Does quorum at-least-once DLX completely replace application republishing for every failure scenario?
19. Design a missing-binding lab specifying expected publisher signals and source state.
20. Design a post-confirm crash lab verifying two error copies share the same `eventId`.
21. When the error queue is full with 100,000 items remaining on source, what should the runbook tackle first?
22. Why is a `SOURCE_ACK_REQUESTED` log entry not proof the broker processed the consumer ACK?

## 37. References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirms, ordering of `basic.return` relative to confirms, independence of publisher/consumer ACKs.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): mandatory/unroutable, missing exchanges, channel errors.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): broker DLX, `x-death`, forwarding reliability limits.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): at-least-once dead lettering and prerequisites/caveats.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): full target queues, `reject-publish`, and publisher confirms.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): duplicates, reconnects, and UNKNOWN outcomes.
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basicNack` and `requeue` semantics.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): unacked delivery caps on consumers.
- [RabbitMQ Java Client — Channel API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): `confirmSelect`, `waitForConfirmsOrDie`, `basicReturn`, `basicAck`.
- [Spring AMQP — Resilience and Recovering from Errors](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): `RepublishMessageRecoverer`, `RepublishMessageRecovererWithConfirms`, and container retries.
- [Spring AMQP — RepublishMessageRecovererWithConfirms API (3.2)](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/retry/RepublishMessageRecovererWithConfirms.html): constructors with `ConfirmType`, confirm timeouts.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms, mandatory returns, and channel cache.
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `defaultRequeueRejected`, error handlers, and listener ACK modes.

### Takeaway

**Republishing to an error queue is not complete merely because `basicPublish` or `convertAndSend` returned without error.** With application republishing, **publish persistently to a properly bound error exchange**, enable **publisher confirms**, enable **`mandatory=true` with a return handler**, and **ACK the source message only after confirming a confirm ACK and zero returns**. If the confirm times out, the state is **UNKNOWN**; if the target confirmed yet the source ACK was lost, **duplicates in the error queue are possible**. You therefore need a stable `eventId`, an idempotent error processor, bounded retry/backoff, and reconciliation. In Spring AMQP, `RepublishMessageRecovererWithConfirms` awaits confirms when properly configured; for broker-driven DLX, quorum sources can enable **at-least-once dead-lettering** so the broker waits for internal confirms. For workflows requiring durable handoff across process crashes, a **transactional outbox** anchors ownership in the database while still requiring target idempotency. Always treat source ACK, publisher confirm, and error business processing as **three distinct outcomes**.

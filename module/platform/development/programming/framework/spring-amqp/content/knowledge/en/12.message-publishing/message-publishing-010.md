# Choosing the Publish Completion Point Based on Confirms Rather Than Mere Method Return

An order-creation API calls `rabbitTemplate.convertAndSend(...)` and gets no exception. Can it immediately write `notificationSent=true` to the database or tell the user that "the event was sent successfully"? **Not yet.** The send method returning mainly indicates that the call executed on the application side at that moment; it is not proof that the broker accepted and guaranteed the message in the way the business requires.

This lesson belongs to the **Message Publishing** chapter in the **SPRING_AMQP** module. The goal is to choose the **completion point of the message publishing step** based on **publisher confirms** together with **publisher returns**, instead of equating "`RabbitTemplate` method returned" with "successfully sent." This is the foundation for reliable RabbitMQ integration with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, retries, dead-lettering, transactions, and observability.

After this lesson, you will be able to:

- Distinguish **local send**, **broker confirm**, **routing return**, **consumer ACK**, and **business completion**.
- Configure `correlated` publisher confirms, publisher returns, and `mandatory` in Spring Boot.
- Attach `CorrelationData` to each publish, handling ACK/NACK and missing-outcome states.
- Define a message/outbox state machine to pick the right point to record **publish confirmed**.
- Distinguish **unroutable**, **NACK**, **timeout**, and uncertain-outcome scenarios.
- Design retries, idempotency, transactional outbox, and dashboards to prevent lost messages or uncontrolled duplicate processing.

> **API scope:** Examples target Spring Boot 3.x / Spring AMQP 3.x, Java 17+, and RabbitMQ over AMQP 0-9-1. Verify the documentation and dependency BOM of your running version before production use. Code snippets focus on the publish path; if using Spring AMQP 4.x or custom factory setups, verify the corresponding APIs.

## 1. Return from `RabbitTemplate` is not publish completion

Distinguish five milestones:

| Milestone | Evidence | What can be concluded? | What can **not** yet be concluded? |
| --- | --- | --- | --- |
| **A. Send method returns** | `convertAndSend(...)` returns with no exception | The app detected no synchronous error during the call. | Whether the broker received, routed, or persisted the message. |
| **B. Broker confirm ACK** | Correlated publisher confirm returns `ack=true` | The broker accepted the publish per confirm and queue-type semantics. | Whether the consumer finished; whether the message entered the intended queue. |
| **C. Publisher return** | `basic.return` / returned message | The message could not be routed by the exchange under return rules, usually due to no matching binding. | A confirm NACK; a returned message can still receive a broker confirm ACK. |
| **D. Consumer delivery/ACK** | Consumer receives, then sends `basic.ack` | Broker may treat the delivery as confirmed by the consumer. | Whether consumer-side database/side effects were applied exactly once. |
| **E. Business completion** | Business state or dedicated event/response | Consumer-side task is confirmed per application contract. | A replacement for producer-side confirms or event persistence. |

A typical asynchronous pipeline:

```mermaid
sequenceDiagram
    participant API as Order API
    participant P as RabbitTemplate
    participant X as RabbitMQ exchange
    participant Q as Durable queue
    participant C as @RabbitListener
    API->>P: convertAndSend(event, CorrelationData)
    P->>X: basic.publish
    P-->>API: Method returns (local)
    X->>Q: Route to queue
    opt Message unroutable, mandatory
        X-->>P: basic.return
    end
    X-->>P: Publisher confirm ACK/NACK
    Q->>C: basic.deliver
    C-->>Q: Consumer ACK after processing
    Note over API,P: Local return differs from publisher confirm
    Note over P,Q: Confirm differs from consumer ACK
```

The order in the diagram is conceptual: consumer delivery can occur before the producer handles its confirm callback; an unroutable returned message can also receive a confirm ACK. **Do not use log timestamps from two applications to prove that a confirm callback guarantees consumption finished.**

### 1.1. Defining "success" must match the business goal

| Application need | Point usable for recording | What else is needed? |
| --- | --- | --- |
| API only needs to **accept the request** for async processing | After **durably writing the request/outbox to DB** succeeds | `ACCEPTED` status; do not claim the broker already received it. |
| System needs to know **broker confirmed the publish** | Confirm `ack=true` and return check where applicable | `CorrelationData`, confirm timeout, retries for uncertain outcomes. |
| System needs to know **message entered a specific target queue** | Confirms/returns alone are not enough | Controlled topology, exact queue/routing key, or an explicit receiver-side signal. |
| User needs to know **work is finished** | Outcome recorded/responded by consumer | Business acknowledgment/callback/status query, idempotency. |

Thus, the same system can legitimately hold two valid states: **"Request accepted"** and **"Message confirmed by broker."** Do not label both as `SENT` if doing so misleads operators about reliability guarantees.

## 2. Publisher confirms and returns answer two different questions

### 2.1. Publisher confirms: did the broker process the publish?

When a channel is in confirm mode, RabbitMQ sends **publisher confirms** back to the publisher for published messages. Each publish has a channel sequence number; Spring AMQP can correlate the result with your application's `CorrelationData`.

- **ACK (`ack=true`):** the broker accepted the publish under the guarantees of the broker/queue type. For a persistent message routed to a durable queue, the confirm relates to appropriate durable persistence, though it still does not create a cross-broker–database transaction.
- **NACK (`ack=false`):** the broker could not confirm the publish successfully; the application must record the failure and handle it appropriately.
- **No confirm before deadline:** **unknown** status; do not blindly assume NACK or success. The confirm may arrive late or have been lost due to a disconnect.

Publisher confirms differ from **AMQP consumer acknowledgements**. A publisher-side ACK does not wait for consumers and does not confirm processing finished. A queue can have zero consumers and still confirm that the publish was accepted.

### 2.2. Publisher returns: could the message be routed?

An exchange can accept a publish yet **find no destination queue**. With `mandatory=true` and returns enabled, RabbitMQ can return the unroutable message.

Example direct exchange `orders.events.x` with only binding `order.created`:

```text
Publish key order.created  -> routes to orders.audit.q -> broker confirm ACK.
Publish key order.cretaed  -> no matching binding -> basic.return (if mandatory)
                         -> publisher confirm ACK can still occur.
```

Therefore, **a publisher ACK does not mean routing succeeded**. A returned message is not necessarily a broker NACK.

**Important limitation:** Receiving no return only means the broker did not return the message under the active conditions. If the exchange has an **alternate exchange**, or an unexpected binding exists, the broker may route to another queue without returning. Confirm + no return **does not prove** the message reached the right business queue, let alone that a consumer processed it.

### 2.3. Conditions to conclude "publish is confirmed"

In a problem with a properly managed exchange and bindings, a pragmatic criterion to mark the publishing step complete is:

1. Publisher confirm received an **ACK** matching the message/event.
2. No corresponding **returned message** was received, with `mandatory` and publisher returns properly configured.
3. No unresolved synchronous error occurred during publishing.

Name this state `BROKER_CONFIRMED` or `PUBLISHED_CONFIRMED`, **not** `BUSINESS_COMPLETED`. If the system requires proof that a message reached a specific queue or was processed, you need a dedicated consumer-side contract and confirmation.

## 3. Configuring Spring Boot to receive confirms and returns

With Spring Boot 3.x supporting these properties:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

| Property | Role |
| --- | --- |
| `publisher-confirm-type: correlated` | Enables correlated publisher confirms, supporting `CorrelationData` and confirm futures. |
| `publisher-returns: true` | Enables handling return notifications for unroutable messages. |
| `template.mandatory: true` | Tells the broker to return unroutable messages (when no valid route exists and no setting overrides that behavior). |

**Enabling YAML properties alone is not enough for business logic to wait on confirms.** You must also supply correlation data per publish, handle confirms/returns, enforce deadlines, and persist publish state updates.

In a default Spring Boot app, `CachingConnectionFactory`, `RabbitTemplate`, and listener infrastructure are typically auto-configured. When constructing `ConnectionFactory` or `RabbitTemplate` manually, ensure **publisher confirms/returns are actually enabled on the active factory/template**. Do not assume properties alone do anything without callbacks/futures.

### 3.1. Example topology for the publisher

Declare exchange, queue, and binding in the practice project:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.ExchangeBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderPublishTopology {
    @Bean
    DirectExchange orderEventsExchange() {
        return ExchangeBuilder.directExchange("orders.events.x")
                .durable(true).build();
    }

    @Bean
    Queue orderAuditQueue() {
        return QueueBuilder.durable("orders.audit.q").build();
    }

    @Bean
    Binding orderAuditBinding(
            @Qualifier("orderAuditQueue") Queue queue,
            @Qualifier("orderEventsExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange)
                .with("order.created");
    }
}
```

With `spring-boot-starter-amqp` and a valid connection, `RabbitAdmin` can declare these resource beans when the app connects to the broker. In multi-service environments, agree on **topology ownership** so applications do not declare the same exchange/queue with conflicting attributes.

`orderAuditQueue()` uses a durable queue for the exercise. To preserve critical messages, the producer must also choose **persistent delivery mode** and verify queue type and broker durability. Queue `durable` does not replace publisher confirms; the producer cannot tell a specific message was accepted simply because the queue exists.

## 4. Waiting for the confirm of the **exact publish** with `CorrelationData`

A publisher handling thousands of concurrent messages cannot equate "just received an ACK" with "every pending message succeeded." Each publish needs its own **correlation identifier** to link the outcome to a business record.

In Spring AMQP 3.x, `CorrelationData` provides:

- `getId()`: application-assigned correlation ID.
- `getFuture()`: a `CompletableFuture<CorrelationData.Confirm>` that completes when the matching confirm arrives.
- `getReturned()`: returned message information linked to the correlation data when returns are enabled and the message was returned.

With correlated confirms and returns properly configured, Spring AMQP populates returned message info on `CorrelationData` **before** the confirm future completes, letting you inspect a single publish in one place. Still, test on your target framework version and do not generalize this to every custom callback.

### 4.1. A publisher returning a decision rather than assuming success

The example below illustrates **Spring AMQP 3.x, Java 17+**. It returns the decision asynchronously without blocking an HTTP thread waiting on the broker:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmedOrderPublisher {
    public enum Status {
        BROKER_CONFIRMED,
        UNROUTABLE,
        NACK,
        UNKNOWN
    }

    public record Decision(
            String eventId, Status status, String detail) {}

    private final RabbitTemplate template;

    public ConfirmedOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CompletionStage<Decision> publish(
            String eventId, String jsonPayload) {

        CorrelationData correlation = new CorrelationData(eventId);
        CompletableFuture<Decision> result = new CompletableFuture<>();

        try {
            template.convertAndSend(
                    "orders.events.x",
                    "order.created",
                    jsonPayload,
                    message -> {
                        var properties = message.getMessageProperties();
                        properties.setMessageId(eventId);
                        properties.setContentType("application/json");
                        properties.setDeliveryMode(
                                MessageDeliveryMode.PERSISTENT);
                        return message;
                    },
                    correlation);
        } catch (AmqpException ex) {
            // Some synchronous errors definitely never sent; for network errors,
            // do not assume the broker never received the message.
            result.complete(new Decision(
                    eventId, Status.UNKNOWN, ex.getMessage()));
            return result;
        }

        correlation.getFuture().whenComplete((confirm, error) -> {
            if (error != null || confirm == null) {
                result.complete(new Decision(
                        eventId, Status.UNKNOWN, "No clear confirm received"));
                return;
            }
            if (!confirm.isAck()) {
                result.complete(new Decision(
                        eventId, Status.NACK, confirm.getReason()));
                return;
            }

            var returned = correlation.getReturned();
            if (returned != null) {
                result.complete(new Decision(
                        eventId, Status.UNROUTABLE,
                        returned.getReplyText()));
                return;
            }

            result.complete(new Decision(
                    eventId, Status.BROKER_CONFIRMED,
                    "Broker confirm ACK; no return"));
        });

        return result;
    }
}
```

Key points in the example:

1. **Each publish gets a fresh `CorrelationData`**; never reuse one correlation object across multiple in-flight publishes.
2. `eventId` can be the outbox or event record ID used to match the confirm with the send request. Sending `messageId` over the wire does not mean RabbitMQ deduplicates automatically.
3. `convertAndSend(...)` finishes, yet **the result is not yet `BROKER_CONFIRMED`**; code completes `result` only after observing a confirm or error.
4. **Confirm ACK + returned message** is classified as `UNROUTABLE`, not `BROKER_CONFIRMED`.
5. `Status.UNKNOWN` is the cautious state when the outcome is lost; do not equate it with `NACK`.

The example intentionally returns only a **technical publish decision** without updating a database. In production, callbacks execute on client/connection-related threads; **do not run heavy database work, block threads, or republish directly inside a confirm callback**. Offload the outcome to a bounded executor/worker and update state idempotently.

> **A note on JSON:** the example sends a `String` holding JSON and attaches `contentType=application/json` to demonstrate properties. Consumers need a matching converter/contract. For Java objects, configure a JSON converter on `RabbitTemplate` instead of assuming every object auto-serializes to JSON.

### 4.2. Do you need to register `ConfirmCallback`?

`RabbitTemplate` also provides callbacks:

```java
template.setConfirmCallback((correlation, ack, cause) -> {
    if (!ack) {
        System.err.println("Publisher NACK: " + cause);
    }
});

template.setReturnsCallback(returned -> {
    System.err.println("Returned: " + returned.getReplyText());
});
```

This is an **API illustration**; do not scatter it across arbitrary components. For a given `RabbitTemplate`, confirm/return callbacks must be managed by **one central configuration**; later registrations overwrite earlier ones. You can use `CorrelationData.getFuture()` for the outbox flow and centralized callbacks for metrics, while avoiding updating business state **twice** from both paths.

`ConfirmCallback` only delivers a generic confirmation event with correlation data; to mark a specific record, use `correlation.getId()` or a mapped ID. `ReturnsCallback` must also tie into correlation/tracing; never use returned message A to declare publish B failed.

### 4.3. Bounded synchronous waiting: only for flows that truly need it

Some administrative or test flows need to wait for the outcome on the same thread:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

CorrelationData data = new CorrelationData("evt-1001");
template.convertAndSend(
        "orders.events.x", "order.created", "O-1001", data);

try {
    CorrelationData.Confirm confirm =
            data.getFuture().get(5, TimeUnit.SECONDS);

    if (!confirm.isAck()) {
        // NACK: failed, handle separately.
    } else if (data.getReturned() != null) {
        // Return: routing did not meet requirements.
    } else {
        // Broker confirm ACK, no return.
    }
} catch (TimeoutException ex) {
    // UNKNOWN: do not blindly conclude NACK.
}
```

This is **illustrative** code showing a bounded deadline, not a complete production method to copy verbatim: you must also handle `InterruptedException`, `ExecutionException`, and `AmqpException`, and never block on a connection callback thread. The `convertAndSend` call in this snippet uses the existing converter/default delivery mode; for critical data, set persistent explicitly as in Section 4.1.

**Recommendation:** For high-load APIs, never hold an HTTP request/thread waiting on batches of confirms. Instead, persist the request durably, return `ACCEPTED`, and track confirms asynchronously; if business logic truly must wait, enforce a bounded timeout and return an explicit uncertain status upon deadline expiry.

## 5. State machine: when to mark a message "sent"?

To prevent semantic bugs, name states unambiguously:

| State | Meaning | Considered publish-complete? |
| --- | --- | --- |
| `READY` | Event request persisted, awaiting publisher execution. | **Not yet**. |
| `PUBLISHING` | An attempt has started; no broker outcome yet. | **Not yet**. |
| `BROKER_CONFIRMED` | Publish ACKed by broker with no matching return observed. | **Yes** for the broker-publish step under agreed conditions. |
| `UNROUTABLE` | Message returned because it could not route under active rules. | **No**; fix routing/topology. |
| `NACK` | Broker reported the publish could not be confirmed successfully. | **No**. |
| `UNKNOWN` | Network error, timeout, or lost outcome; unknown if broker received it. | **No**; requires safe reconciliation/retry. |
| `BUSINESS_COMPLETED` | Consumer executed and confirmed business work via a separate mechanism. | A **different milestone**; never mix with publisher confirm. |

```mermaid
stateDiagram-v2
    [*] --> READY: Event/outbox committed
    READY --> PUBLISHING: Dispatcher sends
    PUBLISHING --> BROKER_CONFIRMED: Confirm ACK and no return
    PUBLISHING --> UNROUTABLE: basic.return
    PUBLISHING --> NACK: Confirm NACK
    PUBLISHING --> UNKNOWN: Deadline or disconnect
    UNROUTABLE --> READY: Fix topology + schedule retry
    NACK --> READY: Retry with backoff
    UNKNOWN --> READY: Reconcile / idempotent retry
    BROKER_CONFIRMED --> [*]: Publish step complete
```

### 5.1. A technical state, not "order completed"

An order may sit in `CREATED` in the database while the event publish is `BROKER_CONFIRMED`, yet the billing system has not processed it yet. Publishing only finishes the **event-emission step**, not the entire workflow.

If an API returns:

```json
{
  "orderId": "O-1001",
  "requestStatus": "ACCEPTED",
  "eventPublishStatus": "PENDING"
}
```

that is an accurate response when the request committed with its outbox row but has no confirm yet. Once confirmed, the system can update the event publish status and/or emit a progress update. Returning `200 OK` vs `202 Accepted` is an API contract choice, not an automatic RabbitMQ feature.

### 5.2. Prevent late confirms from reverting state

A publish might time out at second 5 while its confirm ACK arrives at second 6. If the app already scheduled a retry, both the old and new attempts can affect the same event's state.

To control the race:

- Track **event ID** and **attempt ID** separately.
- Only allow valid state transitions; update the database using a version check or compare-and-set.
- When a late confirm arrives for an old attempt, audit it and reconcile against the current state.
- Never let an old callback overwrite `BROKER_CONFIRMED` back to `UNKNOWN` or `NACK` after another attempt already succeeded.

Example business rule: "An event only needs **one confirmed publish** to transition to `BROKER_CONFIRMED`." That does not prove other attempts were not received by the broker; consumers still need deduplication.

## 6. Transactional outbox: don't lose events before even waiting for confirms

Switching from `convertAndSend(...)` to `getFuture()` still leaves a major failure mode unsolved: **the application crashes after writing business data but before sending the event**.

Example:

```text
1. HTTP POST /orders
2. INSERT orders (O-1001) succeeds and COMMITs.
3. Java process dies before convertAndSend("order.created").
4. Database has the order; RabbitMQ has no event.
```

If the event existed only in producer memory, no trace remains after a restart to resend it. **Publisher confirms cannot heal this gap** because the publish never occurred.

The standard solution for reliable business workflows is the **transactional outbox**:

1. Within **the same database transaction**, write the business change and an outbox record in state `READY`.
2. DB commit succeeds; HTTP can return `ACCEPTED` per API contract.
3. A background dispatcher reads the outbox and sends messages with `CorrelationData` tied to the record.
4. Mark `BROKER_CONFIRMED` only after an ACK and no return under your chosen criteria.
5. On NACK, return, or `UNKNOWN`, record the reason and schedule retry/reconciliation; never delete the outbox row prematurely.

```mermaid
sequenceDiagram
    participant U as HTTP client
    participant S as Order service
    participant DB as Business DB + Outbox
    participant D as Outbox dispatcher
    participant R as RabbitMQ
    participant C as Consumer
    U->>S: Create order
    S->>DB: BEGIN + INSERT order + INSERT outbox READY
    DB-->>S: COMMIT
    S-->>U: 202 Accepted (request persisted)
    D->>DB: Claim READY event
    D->>R: basic.publish + CorrelationData
    R-->>D: Confirm ACK / NACK; optional basic.return
    alt ACK and no return
        D->>DB: BROKER_CONFIRMED
    else NACK, return, or UNKNOWN
        D->>DB: Record attempt + schedule retry/investigation
    end
    R->>C: Delivery
    C->>C: Idempotent processing
    C-->>R: Consumer ACK
```

### 6.1. Minimal outbox data model

Illustrative DDL (adjust syntax for your database):

```sql
CREATE TABLE outbox_event (
    event_id       VARCHAR(100) PRIMARY KEY,
    aggregate_id   VARCHAR(100) NOT NULL,
    exchange_name  VARCHAR(200) NOT NULL,
    routing_key    VARCHAR(200) NOT NULL,
    payload_json   TEXT NOT NULL,
    publish_status VARCHAR(32) NOT NULL,
    attempt_count  INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP NULL,
    confirmed_at   TIMESTAMP NULL,
    updated_at     TIMESTAMP NOT NULL
);
```

Sample rows:

| `event_id` | `aggregate_id` | `publish_status` | `attempt_count` |
| --- | --- | --- | --- |
| `evt-1001` | `O-1001` | `READY` | 0 |
| `evt-1002` | `O-1002` | `PUBLISHING` | 1 |
| `evt-1003` | `O-1003` | `BROKER_CONFIRMED` | 1 |
| `evt-1004` | `O-1004` | `UNKNOWN` | 2 |

Consider an additional attempts table or fields for `attempt_id`, confirm reason, returned reply code/text, last error, deadline, and trace ID. One outbox record can be published **multiple times** across retries, so `event_id` and `attempt_id` are two distinct concepts.

### 6.2. Why not mark success before publishing?

Wrong:

```java
// Wrong if status means "broker confirmed".
outbox.markAsSent(eventId);
rabbitTemplate.convertAndSend(exchange, routingKey, payload);
```

If publishing fails or the process dies, the database already says `SENT` while the broker received nothing.

Still wrong:

```java
rabbitTemplate.convertAndSend(exchange, routingKey, payload);
outbox.markAsSent(eventId); // Did not wait for publisher confirm.
```

The second snippet merely shifts the bug slightly later. A publish may not be ACKed by the broker yet, or may be returned due to a missing binding. Semantically right means transitioning to `BROKER_CONFIRMED` **only after checking the correlated confirm and returns**.

### 6.3. Do not treat outbox and RabbitMQ as one single transaction

Even with an outbox, one gap remains:

1. Broker accepted the message and sent confirm ACK.
2. Dispatcher crashes **before updating `BROKER_CONFIRMED` in the database**.
3. After restart, dispatcher resends the same event.

This is why **transactional outbox usually provides at-least-once publishing**, not end-to-end exactly-once. Consumers must tolerate duplicate messages via event IDs, unique constraints, idempotent updates, or an inbox/deduplication table.

When a system has both RabbitMQ transactions and Spring database transactions, do not assume the two transactions merge into a distributed two-phase commit. Evaluate transaction coordination capabilities in your stack; for most business apps, outbox + consumer idempotency is clearer and easier to recover.

### 6.4. Confirm outcome updates must be durable

Do not just set:

```java
boolean sent = true; // Only in RAM.
```

Instead, persist status by correlated ID. When the callback arrives, update the record conditionally to prevent races:

```sql
-- Illustrative: avoid overwriting an already-confirmed state.
UPDATE outbox_event
SET publish_status = 'BROKER_CONFIRMED',
    confirmed_at = CURRENT_TIMESTAMP,
    updated_at = CURRENT_TIMESTAMP
WHERE event_id = :eventId
  AND publish_status <> 'BROKER_CONFIRMED';
```

In practice, the `UPDATE` predicate should also check **attempt/version** and dispatcher claim ownership to handle out-of-order callbacks. The SQL above only illustrates the principle of **never reverting an already-confirmed state**, not a complete locking/retry algorithm.

## 7. Failure matrix: ACK, NACK, return, and UNKNOWN

Separating causes accurately prevents misguided retries and stops unconfirmed events from being marked "sent."

| Observation | Interpretation | Recommended status | Appropriate response |
| --- | --- | --- | --- |
| `convertAndSend` returns, no confirm yet | No proof of broker ACK yet. | `PUBLISHING` | Await correlation future; do not mark succeeded. |
| Confirm ACK, no return | Broker confirmed publish and no return occurred per config. | `BROKER_CONFIRMED` | Finish publish step and persist state durably. |
| Confirm ACK and return arrived | Broker accepted publish, yet routing failed requirements. | `UNROUTABLE` | Check exchange, binding, key, alternate exchange; alert. |
| Confirm NACK | Broker did not confirm publish successfully. | `NACK` | Record reason; retry with backoff/investigation. |
| Confirm timeout | Unknown whether broker received it. | `UNKNOWN` | Reconcile or retry safely, accounting for possible duplicates. |
| Connection reset during publish | Publish may or may not have reached broker. | `UNKNOWN` | Never assume "not sent"; retry idempotently. |
| Exchange does not exist | Channel exception/`NOT_FOUND` or other AMQP error. | `FAILED` / `UNKNOWN` per evidence | Fix topology/permissions; do not hot-retry infinitely. |
| Consumer ACKed | Delivery confirmed by consumer. | Not a publish status | Verify business outcome separately if needed. |

### 7.1. Timeout does not mean NACK

Scenario:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    P->>R: Publish E-1001
    R->>R: Accept / store message
    R--xP: Confirm ACK lost due to connection failure
    Note over P: Deadline expires, status UNKNOWN
    P->>R: Retry E-1001
    R->>R: May accept an extra copy of E-1001
```

If the publisher treats a timeout as "definitely not sent" and retries without an event ID/deduplication, consumers can process twice. If the publisher treats a timeout as "already sent," events can be lost when the broker genuinely never received them. **There is no completely risk-free choice based on timeout alone**; persist the event and accept that retries may produce duplicates guarded by deduplication.

### 7.2. Returns and DLX are two distinct mechanisms

Do not confuse them:

- **Publisher return**: happens on the **publish → exchange/routing** leg when the broker cannot route a message under `mandatory` rules.
- **Dead-letter exchange (DLX)**: applies when a message is **already inside a queue** and gets dead-lettered due to rejection, TTL, limits, or broker conditions.

If an exchange routes a message to no queue, configuring a DLX on some unrelated queue **will not rescue** that publish. Check bindings, publisher returns, or an appropriate **alternate exchange**.

### 7.3. Classify errors to retry properly

| Error category | Examples | Response |
| --- | --- | --- |
| **Transient** | Flaky broker connectivity, resource alarm, confirm timeout. | Backoff, jitter, attempt limits, circuit breaker when needed. |
| **Config/topology** | Wrong exchange, routing key, missing binding or permissions. | Stop hot retries, alert and fix config; replay from outbox afterward. |
| **Data/contract** | Invalid payload, converter fails before publish. | Validate and fix payload/schema; do not infinitely retry broken data. |
| **Load rejection** | Queue overflow `reject-publish` or broker backpressure. | Reduce publish rate, handle confirm NACKs, and adjust capacity. |
| **Uncertain outcome** | Disconnect mid-send or lost confirm ACK. | Idempotent retry; account for duplicate risk, do not delete outbox. |

Example backoff: wait 1s → 2s → 4s with jitter and a max cap. Tune numbers for your SLA and system capacity; do not treat these as Spring AMQP defaults.

## 8. Consumer ACK, retry, and idempotency remain necessary

Suppose the publisher gets a confirm ACK; immediately afterward a consumer receives the message:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrderConsumer {
    @RabbitListener(queues = "orders.audit.q")
    public void handle(String orderId) {
        // Real business logic must be idempotent by event ID.
        System.out.println("Consume: " + orderId);
    }
}
```

If the listener returns normally under Spring's `AcknowledgeMode.AUTO`, the container usually ACKs after the method completes. If the process dies after writing to the database but before ACKing, the message may be redelivered; **a successful publisher confirm does not prevent duplicate deliveries**.

A reliable consumer should:

1. Receive a stable **event ID**; never confuse event ID with per-attempt publish IDs.
2. Check whether the event was already processed using a unique constraint/inbox table or idempotent business updates.
3. Persist side effects and processed status within an appropriate database transaction.
4. Let the listener succeed/ACK only after required work completes.
5. Distinguish transient errors from unrecoverable errors, using bounded retries or dead-lettering.

**Note:** Spring's `AcknowledgeMode.AUTO` is not RabbitMQ consumer auto-ack; the Spring container actively acknowledges delivery when the method finishes according to policy. `AcknowledgeMode.NONE` has different semantics and can lose messages if a consumer crashes before finishing processing.

If business logic needs to know the consumer **executed** the work (not merely that the broker received the message), design a separate **business acknowledgment**: store `PROCESSED` status, emit a result event, callback, or query endpoint. Never use publisher confirms to answer that question.

## 9. Publisher observability and publish completion tracking

If an application only logs "Called `RabbitTemplate`," dashboards can still stay green while the broker receives no publishes. Good observability tracks **broker-confirmed outcomes**.

| Metric/event | Meaning | Suggested alert |
| --- | --- | --- |
| `publish_attempts_total` | Number of publish attempts made by the app. | Abnormal spike may indicate a retry loop. |
| `publisher_confirms_ack_total` | Publishes ACKed by the broker. | Sharp drop relative to attempts or SLA divergence. |
| `publisher_confirms_nack_total` | Publishes NACKed by the broker. | Signals overloaded broker/queues or abnormal condition. |
| `publisher_returns_total` | Publishes returned as unroutable. | Usually wrong exchange/binding/routing or mismatched topology rollout. |
| `publish_unknown_total` | Attempts timed out or missing outcome. | Requires reconciliation; never treat as sent. |
| `publish_confirm_latency` | Time from publish to confirm. | Monitor p50/p95/p99 against deadline. |
| `outbox_ready_age_seconds` | Age of oldest pending outbox record. | Event emission SLA may be breached. |
| `outbox_pending_count` | Events lacking a publish confirm. | Continuous growth indicates publisher bottleneck. |
| `consumer_redeliveries_total` | Deliveries redelivered to consumers. | Processing/ACK failures or duplicates from publish retries. |

Metric names in this table are **suggested application conventions**, not guaranteed default RabbitMQ/Micrometer names. Projects may use other names; what matters is the meaning and ability to correlate **event ID ↔ attempt ID ↔ confirm ↔ outbox status**.

### 9.1. Minimum log fields to investigate an event

Structured log example:

```json
{
  "eventId": "evt-1001",
  "attemptId": "attempt-3",
  "exchange": "orders.events.x",
  "routingKey": "order.created",
  "status": "BROKER_CONFIRMED",
  "confirmAck": true,
  "returned": false,
  "elapsedMs": 48
}
```

On returns, log reply code, reply text, exchange, and routing key. On NACKs, log reason and attempt; on `UNKNOWN`, log timeout/deadline and connection state. **Never dump sensitive full payloads** or credentials into logs just to debug confirms.

For cross-service tracing, you can inject correlation/trace IDs into message headers and configure Micrometer Observation per your Spring AMQP version. A trace between producer and consumer shows the path, **not** a substitute for confirms or ACKs.

### 9.2. Bounding in-flight publishes

Under heavy load, a publisher can accumulate many in-flight publishes while the broker confirms slowly. If the app keeps unbounded futures/`CorrelationData` in RAM or retries continuously, it can exhaust memory before RabbitMQ recovers.

Operational safeguards:

- Bound in-flight publishes with a worker pool/semaphore or rate limiter.
- Enforce deadlines and transition to `UNKNOWN` via a durable persisted workflow.
- Apply backpressure/queuing from the outbox instead of piling every message into RAM.
- Track confirms per attempt without reusing `CorrelationData`.
- Set max attempts/backoff and alert when an event stays stuck too long.

If the broker has active memory/disk alarms, immediate retries can worsen the condition. Back off and wait for broker recovery; for zero-loss requirements, keep event sources in durable storage.

## 10. Distinguishing confirms, returns, and queue types

Not all queue types carry the same cost and storage guarantees. When choosing the publish completion point, understand that **broker ACKs reflect the mechanism of the queue type used**:

| Queue type | Underlying mechanism | Implication for completion point |
| --- | --- | --- |
| **Classic** | Durable queue and persistent messages use local persistence rules on the queue's hosting node. | Confirm indicates broker accepted publish per those semantics; classic queues do not replicate data across other nodes. |
| **Quorum** | Replicated queue with quorum requirements to protect data on node failures. | Confirm reflects quorum queue acceptance; monitor sufficient replicas/quorum and disk resources. |
| **Stream** | Log-based storage with retention/offsets and separate publish APIs/mechanics. | Do not extrapolate all stream semantics from traditional AMQP queue `RabbitTemplate` examples. |

**Never promise "fsynced everywhere, zero-loss guaranteed" solely from a confirm ACK.** True durability depends on queue type, replica count, broker storage guarantees, and failure modes outside confirm scope. If SLAs demand HA/recovery across node loss, choose the right queue type and cluster topology from the start.

### 10.1. Exchange → multiple queues: a confirm is not per-subscriber delivery receipt

When a topic exchange routes `order.created` to Billing, Analytics, and Audit, a single publish can be confirmed by the broker without giving the publisher three separate business ACKs.

```mermaid
flowchart LR
    P[Producer + CorrelationData] --> X[orders.events.x]
    X --> QB[(billing.orders.q)]
    X --> QA[(analytics.orders.q)]
    X --> QL[(audit.orders.q)]
    QB --> B[Billing]
    QA --> A[Analytics]
    QL --> L[Audit]
    X -.Publisher confirm.-> P
```

If Analytics fails JSON parsing, Billing can still succeed. **A single publisher confirm does not distinguish per-group business success**. To know each subscriber's status, services must persist progress, emit result events, or run separate workflows.

### 10.2. Overflow with multiple queues can yield uneven results

If an exchange routes to two queues and one hits `max-length` with `overflow=reject-publish`, the broker may NACK the publish even though the other queue already accepted the message. **Retrying the same event can deliver a second copy to the queue that accepted it earlier.** Therefore:

- Consumers of every queue need idempotency.
- Producers must not assume a NACK means *zero queues* received the message.
- Alerts/metrics must identify which queue overflowed and its configured overflow policy.
- If multi-subscriber distribution must be coordinated transactionally, design application-level coordination.

## 11. Integration testing: do not merely mock `RabbitTemplate`

A unit test asserting `convertAndSend(...)` was called **does not prove publisher confirms work**. You need integration tests against a RabbitMQ broker with confirms/returns properties enabled, real topology, and deadline-bounded outcome waiting.

### 11.1. Experiment matrix

| Test | Setup | Outcome to verify |
| --- | --- | --- |
| **T1 — Happy path** | Valid exchange, binding, durable queue; persistent publish. | Correlation future gets confirm ACK; no return; outbox moves to `BROKER_CONFIRMED`. |
| **T2 — Wrong routing key** | Publish `order.cretaed` instead of `order.created` with mandatory/returns enabled. | Returned message present; confirm ACK may still arrive; **do not** mark succeeded. |
| **T3 — No consumer** | Queue has binding but no running listener. | Confirm ACK still arrives, proving confirm is not a business ACK. |
| **T4 — Non-existent exchange** | Send to `orders.missing.x`. | Hits AMQP/channel error or abnormal confirm; classify, do not mark succeeded. |
| **T5 — Confirm timeout** | Slow down broker/network or disconnect in lab. | Transitions to `UNKNOWN`; outbox retains event and retries under control. |
| **T6 — NACK** | Use a broker-reject scenario such as an appropriate overflow. | Record NACK per correlation; do not treat as success. |
| **T7 — Consumer failure** | Consumer throws exception after broker confirm. | Publish remains confirmed; consumer retry/DLQ is independent of publish status. |
| **T8 — Confirm ACK, DB update fails** | Simulate dispatcher failing to save status after confirm. | Outbox stays pending; restart may republish; consumer must deduplicate. |
| **T9 — Late confirm** | Deadline expires before ACK is handled. | Old callback does not overwrite newer state; attempts audited and duplicates handled. |
| **T10 — Multiple subscribers** | Topic exchange with three queues receiving same event. | Confirm does not substitute for individual subscriber results. |
| **T11 — Alternate exchange** | Message misses main binding but AE catches it. | May produce no return; verify expected queue via topology and contract. |
| **T12 — Consumer drops before ACK** | Consumer writes DB then disconnects before ACK. | Message may redeliver; business logic handles it idempotently. |

### 11.2. Caller code for the happy-path lab

Using `ConfirmedOrderPublisher` from Section 4:

```java
import java.util.concurrent.TimeUnit;

ConfirmedOrderPublisher.Decision decision = publisher.publish(
        "evt-lab-001",
        "{\"orderId\":\"O-LAB-001\",\"status\":\"CREATED\"}")
    .toCompletableFuture()
    .get(10, TimeUnit.SECONDS);

System.out.println(decision.status());
```

This is a **test/lab invocation snippet**, where `publisher` has already been injected or constructed in the app. Wrap it in a test method handling checked exceptions. Run once the broker and topology from Section 3 are ready; if no confirm arrives, `get(...)` times out—which signals a configuration check is needed, **not proof the message never reached the broker**.

### 11.3. Testing a wrong routing key to see ACK and return together

In the publish method, temporarily change the routing key to `order.cretaed`. Keep exchange `orders.events.x` without adding a binding for the typo. With `mandatory=true` and returns enabled, the expected output is:

```text
CorrelationData ID: evt-lab-002
Publisher confirm: ACK
ReturnedMessage: present (NO_ROUTE)
Business publish decision: UNROUTABLE
```

This shows that a **confirm ACK alone is insufficient to declare publishing successful under the routing contract**. Next, fix the key, republish, and record each attempt with a stable event ID. In a real outbox system, keep retries on backoff rather than looping tightly.

### 11.4. Concurrent multi-message test

Send 100 messages with 100 distinct `CorrelationData`s and event IDs. Verify:

- Every ACK/NACK/return/UNKNOWN result correlates cleanly by ID.
- No event's confirm is misattributed to another event.
- When blocking connectivity in the lab, every uncertain attempt enters recovery storage rather than vanishing from RAM without a durable trace.
- Confirm callbacks perform no long blocking operations.

**Environment note:** Never stop brokers, delete queues, trigger overflows, or block networks on a production system serving real traffic.

## 12. Implementation mistakes that misrecord "publish succeeded"

| Symptom / anti-pattern | Why is it wrong? | Fix |
| --- | --- | --- |
| Marking `SENT` right after `convertAndSend` | Only proves the client call threw no synchronous error. | Wait for correlated confirm, check returns, and persist exact technical state. |
| Enabling `publisher-confirm-type` without observing future/callback | App ignores confirm outcomes. | Read `CorrelationData.getFuture()` or centralized callbacks with a deadline. |
| Enabling `publisher-returns` with `mandatory=false` | Unroutable messages may be dropped without return by default. | Set `mandatory=true` when unroutable detection is needed. |
| Concluding from confirm ACK that message entered the right queue | Confirm does not name the target business queue; alternate exchanges may route elsewhere. | Verify topology/bindings and use business acknowledgments when needed. |
| Concluding from confirm ACK that consumer finished | Publisher confirms do not wait for consumers. | Track consumer/job state via a separate channel. |
| Marking `FAILED_NOT_SENT` after confirm timeout | Broker may have received it before the confirm was lost. | Record `UNKNOWN`, preserve event source, and retry idempotently. |
| Retrying after NACK with no backoff | Amplifies load during broker failure or queue overload. | Bounded retries, jitter, alerts, and in-flight limits. |
| Heavy DB updates or direct republish inside confirm callback | Can block connection/callback threads and create loops. | Offload processing to a bounded worker/executor. |
| Multiple components calling `setConfirmCallback` | Later callback overwrites earlier ones, losing results. | Centralize callback ownership; correlate via `CorrelationData`. |
| Retrying without keeping event ID stable | Consumer cannot tell two deliveries belong to one event. | Keep event ID constant across attempts; separate attempt ID. |
| Writing DB first, then sending to RabbitMQ without outbox | Process crash between steps loses the event. | Write business change and outbox row in one DB transaction. |
| Wrapping DB `@Transactional` around `RabbitTemplate` assuming atomicity | Broker and DB transactions do not auto-form a distributed transaction. | Outbox + idempotent consumer; review consistency contract. |
| Relying on DLQ to catch all publish errors | DLX handles queued messages, not all publish-time routing errors. | Use publisher returns, confirms, and alternate exchanges if needed. |
| Seeing queue `ready=0` and concluding all events finished | Messages may be `unacked`, dead-lettered, or received without committing yet. | Monitor ready/unacked, business status, and DLQs. |
| Marking `BROKER_CONFIRMED` solely from ACK on a `non-durable` queue | Broker accepted per queue semantics, without durable restart survival. | Choose durable queues, persistent delivery mode, and proper queue type/replication. |

### 12.1. Confirm future "never completes": what to check?

When an attempt stays stuck in `PUBLISHING` too long:

1. Verify the app uses the right `RabbitTemplate` and `ConnectionFactory` with correlated publisher confirms enabled.
2. Ensure each publish gets its own `CorrelationData` and code awaits that exact correlation's future.
3. Check broker/network health, exchange, channel closures, and application logs.
4. If using async callbacks/futures, verify callback threads are not blocked by DB/HTTP calls.
5. Check in-flight publish counts, connection/channel caches, and broker resources.
6. When the deadline expires, transition to `UNKNOWN`; never conclude the broker definitely never received it.

**Never fabricate `CompletableFuture.completedFuture(ack=true)` after `convertAndSend`** to skip waiting. Doing so merely disguises a local signal as a fake confirmation.

### 12.2. How should an HTTP API respond when confirms are slow?

Suppose an order-creation API runs in an outbox-backed system. One contract option:

| Situation when HTTP responds | Contract-appropriate response | How to interpret |
| --- | --- | --- |
| DB transaction saved order + outbox; no confirm yet | `202 Accepted` or success response with `eventPublishStatus=PENDING` | Request is durably saved; publishing will continue. |
| Broker confirmed ACK, consumer not done yet | `eventPublishStatus=BROKER_CONFIRMED` | Publish confirmed, **not** processing completed. |
| Failed to save order/outbox | Appropriate contract error, e.g., 5xx | No guarantee the request was saved. |
| Confirm timed out yet outbox committed | `PENDING/UNKNOWN` per API contract | Do not claim event loss or guaranteed send. |
| Business processing finished | `COMPLETED` or domain-specific status | Verified from consumer/workflow, not inferred from confirm. |

HTTP status codes are API architecture and SLA decisions; RabbitMQ does not pick `202` vs `200`. If an API strictly requires **returning success only after a broker confirm**, use a bounded timeout, return an uncertain status past deadline, and enforce an idempotency key so client retries do not create duplicate orders.

## 13. Pre-production checklist for publishers

### 13.1. Reliability and state

1. **Durable source of truth:** Ensure events survive crashes before publishing; consider an outbox in the same DB transaction.
2. **Correlation identifiers:** Each event has a stable ID; each publish attempt has its own attempt ID and `CorrelationData`.
3. **Explicit completion point:** Record `BROKER_CONFIRMED` only after correlated ACK and configured return checks.
4. **Complete error branches:** NACK, unroutable, timeout, sync exceptions, and connection resets each have explicit states and strategies.
5. **Uncertain outcomes:** Never treat timeouts as definitely unsent; retry with deduplication.
6. **Safe callbacks:** Never block callback threads; bound memory, executors, and in-flight counts.

### 13.2. Broker, routing, and consumers

1. Exchanges, queues, bindings, and routing keys are defined as contracts; test topology changes.
2. Queue type, durability, delivery mode, and publisher confirms align with durability requirements.
3. `mandatory` and publisher returns are enabled where unroutable detection is needed.
4. Processes exist to govern alternate exchanges and policies that alter routing.
5. Consumer ACK/NACK/requeue, retries, and DLX are tested independently of publisher confirms.
6. Business side effects are idempotent; broker message IDs do not auto-deduplicate.

### 13.3. Operations and observability

1. Metrics track confirm ACK/NACK, returns, timeouts, publish latency, and outbox backlog age.
2. Dashboards separate `broker confirmed` from `business completed`.
3. Logs include event ID, attempt ID, exchange, key, status, and reason without leaking sensitive payloads.
4. Runbooks exist for misrouting, broker outages, queue overflows, stuck consumers, lost confirms, and growing backlogs.
5. Periodically test recovery, reconcile unconfirmed messages, and clean up outbox rows **only after valid terminal states and clear retention policies**.

## 14. Practice exercises and review questions

### Exercise 1 — Prove method return differs from broker confirm

Create a Spring Boot app using Section 3's topology with correlated confirms enabled. Call `convertAndSend` for 10 events; record timestamps when the method returns and when `CorrelationData.getFuture()` completes. Compare both timestamps and explain why method-return time must not be treated as publish completion.

### Exercise 2 — Confirm ACK yet returned

Keep exchange and queue valid, and send an event with the wrong key `order.cretaed`. Enable mandatory/returns and verify the same event can receive both **confirm ACK** and a **returned message**. Classify the outcome in code as `UNROUTABLE` rather than `BROKER_CONFIRMED`.

### Exercise 3 — No consumer running

Stop `@RabbitListener` while keeping the queue and binding intact. Publish a persistent message to the durable queue. Observe the confirm ACK on the publisher and the `ready` count rising on the broker. Write a one-sentence explanation: "The broker confirmed the publish, while consumer-side business processing has not completed yet."

### Exercise 4 — Confirm timeout and duplicate risk

In the lab, simulate a connection reset right at publish time or use a tight deadline to produce `UNKNOWN`. From the outbox record, republish the event with **the same event ID** and a new attempt ID. Design the consumer using a `processed_events(event_id)` table with a unique constraint so the side effect never runs twice.

### Exercise 5 — Updating outbox only after confirm

Create states `READY`, `PUBLISHING`, `BROKER_CONFIRMED`, `UNROUTABLE`, `NACK`, and `UNKNOWN`. Write update logic keyed by `eventId` and `attemptId`. Simulate attempt 1's confirm arriving after attempt 2; verify the stale callback cannot downgrade a confirmed state to a less certain state.

### Exercise 6 — Distinguishing publisher failure from consumer failure

Send an event with valid routing and observe confirm ACK. Have the listener throw an intentional exception; verify retry/requeue/DLQ behavior per config. Explain why the publisher can remain `BROKER_CONFIRMED` while consumer-side processing fails.

### Exercise 7 — Operational dashboard

Design a dashboard showing publish attempts, confirm ACK/NACK, returns, unknown attempts, p95 confirm latency, outbox pending count/age, queue ready/unacked counts, and DLQ counts. Define one alert when `outbox_ready_age_seconds` breaches SLA and one alert when `publisher_returns_total` spikes.

### Self-check questions

1. Does `RabbitTemplate.convertAndSend(...)` returning without exception prove the broker ACKed the message?
2. How do publisher confirms differ from consumer ACKs?
3. Why can a message returned via `basic.return` still arrive with a publisher confirm ACK?
4. In Spring Boot configuration, which three properties work together to observe confirms and returns?
5. Why must every publish have its own `CorrelationData`?
6. With `CorrelationData.getFuture()`, how should you distinguish ACK, NACK, return, and timeout?
7. On a timeout with no confirm, why is marking `NOT_SENT` wrong?
8. A publish receives a confirm ACK, yet enters an alternate exchange. How do you know whether the business queue received the message?
9. Why must the outbox commit in the same database transaction as the business data?
10. Why can outbox + publisher confirms still produce duplicate messages?
11. If `publish_status=BROKER_CONFIRMED`, can you immediately set `order_status=PAID`?
12. Why do consumers still need idempotency when producers have publisher confirms and safe retries?
13. At which stages do DLX and publisher returns handle errors?
14. For an HTTP API whose confirms are slow while the outbox is persisted, how should the response be phrased without overpromising?
15. When publishing to two queues and one rejects due to overflow, why must retries account for duplicates in the other queue?

## 15. References

- [Spring AMQP — RabbitTemplate Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html#template-confirms): `CorrelationData`, confirms, returns, and callback behavior.
- [Spring AMQP — Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `RabbitTemplate`, `convertAndSend`, `MessagePostProcessor`, and message properties.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): RabbitMQ connection, template, and configuration properties.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): distinguishing producer confirms from consumer delivery ACKs.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): unroutable messages, mandatory publishing, and publishing reliability.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): connectivity, failure recovery, persistence, and guarantee boundaries.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durability, queue types, and lifecycle.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): overflow and publisher impact.
- [Transactional Outbox Pattern](https://microservices.io/patterns/data/transactional-outbox.html): solving dual-write between database and message broker.

**Key takeaway:** With RabbitMQ, **the send method returning is not the end of publishing**. When you need to know the broker accepted a message, correlate each publish with `CorrelationData`, await **confirm ACK**, check **returned messages** when using mandatory/returns, and only then transition to **`BROKER_CONFIRMED`**. When outcomes are lost, keep `UNKNOWN` and recover via outbox + idempotency. Publisher confirms conclude the **broker-publish step**—they do not finish consumer work and do not replace transactions, retries, dead-lettering, or business observability.

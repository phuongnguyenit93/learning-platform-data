# Combining Confirms, Returns, and Timeouts in the Publishing Flow

## Learning Objectives

When building asynchronous messaging systems with RabbitMQ via **Spring AMQP**, calling `RabbitTemplate.convertAndSend(...)` or `send(...)` without throwing an exception **is not enough to assert that an event reached the necessary queue**. To decide whether a send attempt succeeded or requires further action, the publisher must combine **publisher confirms**, **publisher returns**, and a **wait deadline (timeout)**.

This lesson belongs to the **Reliability in Spring** chapter and focuses on RabbitMQ **AMQP 0-9-1**, `RabbitTemplate`, `CorrelationData`, and how to use them in a recoverable publishing flow. After completing it, you will be able to:

1. Distinguish `basic.ack` / `basic.nack` of **publisher confirms** from `basic.return` and from **consumer acknowledgements**.
2. Enable `publisher-confirm-type: correlated`, `publisher-returns: true`, and `mandatory: true`.
3. Use `CorrelationData.getFuture()` together with `getReturn()` to classify each publish attempt's outcome.
4. Properly handle four outcomes: **confirmed with no return**, **confirmed but returned**, **nacked**, and **undetermined due to timeout/connection loss**.
5. Design retry/backoff, an outbox, and idempotency to avoid losing messages or recording duplicate business effects after a lost confirm.
6. Verify behavior by testing wrong routing keys, missing exchanges, and connection failures in a lab environment.

> The examples use RabbitMQ AMQP 0-9-1 with `RabbitTemplate`. On Spring Boot 3.x and 4.0–4.1, use `spring-boot-starter-amqp`; from Spring Boot 4.2 onward, use `spring-boot-starter-rabbitmq` for the same protocol. This lesson does not use the native RabbitMQ Streams producer.

## 1. Three Signals That Cannot Replace One Another

Suppose Order Service emits `OrderCreated` to direct exchange `orders.events` with routing key `orders.created`, expecting the message to route to queue `billing.order-created.q`.

A **publisher confirm** is RabbitMQ's response for a publish attempt:

- **ACK (confirm)**: the broker accepted/handled the publish under the publisher confirm semantics of the target queue type.
- **NACK (confirm)**: the broker could not confirm handling the publish under those semantics.
- **No confirm yet**: the application does not yet know the outcome; it must keep tracking or handle the uncertain state.

A **publisher return** occurs when the application sends a message with `mandatory=true`, yet the exchange **cannot route the message to any queue** and no other path retains it. The broker sends `basic.return` with a code and reason text, such as `312 NO_ROUTE`. A return indicates a **routing failure**, and does not imply the broker sends a publisher NACK.

A **timeout** is an application-side decision after a fixed wait window, such as `get(5, TimeUnit.SECONDS)` on a future. A timeout indicates **no result was received within the wait period**, not proof that the broker failed to store the message. A confirm may arrive after the deadline, or the broker may have persisted the message before the connection dropped on the way back to the producer.

```mermaid
flowchart TD
    A["Application publishes event"] --> B["RabbitMQ exchange"]
    B -->|"Route exists"| C[("Target queue")]
    B -->|"No route,<br/>mandatory=true"| D["basic.return / NO_ROUTE"]
    B --> E["basic.ack or basic.nack<br/>publisher confirm"]
    D --> F["Application records routing failure"]
    E --> G["Application updates confirm"]
    G --> H{"Enough information<br/>before deadline?"}
    F --> H
    H -->|"Yes"| I["Classify outcome"]
    H -->|"No"| J["UNKNOWN<br/>keep event for reconciliation"]
```

A single publish can emit **`basic.return` followed by `basic.ack`**. In that case, the ACK only indicates the broker processed the publish, **not that the expected queue received the message**. Thus, declaring success must evaluate both the return and the confirm.

### Basic Classification Table

| Confirm | Return | Publisher Decision | Interpretation |
| --- | --- | --- | --- |
| ACK | None | **CONFIRMED_NO_RETURN** | Broker confirmed the publish and the application saw no routing error under the configured mechanism. Does **not** mean the consumer processed it successfully. |
| ACK | Present, e.g. `NO_ROUTE` | **UNROUTABLE** | Broker handled the publish but could not route it as required. Investigate exchange, bindings, and routing key. |
| NACK | Present or absent | **NACKED** | Broker/framework reported an unsuccessful result; record any return info as well. |
| No confirm before deadline | Present or absent | **UNKNOWN_TIMEOUT** | Storage/confirm status is **undetermined**; do not automatically delete the source event. |
| `send(...)` throws connection/AMQP error | Uncertain | **UNKNOWN_OR_FAILED** | An error occurred on the send path; inspect the cause to know whether the broker received it. For network errors, conservatively keep `UNKNOWN`. |

**Limitation of "no return":** this is meaningful only when `publisher-returns` and `mandatory` are properly enabled, return callback/correlation wiring works, and results are collected completely. If an exchange has an **alternate exchange**, the message may be routed into a fallback queue; confirm ACK / no-return does not prove it reached the **specific business queue**. To verify final business execution, monitor the consumer and target data.

## 2. Prerequisites to Enable in Spring Boot

To use the `RabbitTemplate` and `CorrelationData` APIs in this lesson, the application must include the appropriate RabbitMQ **AMQP 0-9-1** starter:

```xml
<!-- Spring Boot 3.x or 4.0–4.1 -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

```xml
<!-- Spring Boot 4.2+ -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Let the Spring Boot parent/BOM select compatible Spring AMQP and RabbitMQ Java Client versions; avoid overriding versions copied from documentation of a different release branch.

### application.yml

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: /
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

| Property | Meaning | If Missing |
| --- | --- | --- |
| `spring.rabbitmq.publisher-confirm-type: correlated` | Configures `CachingConnectionFactory` to support **correlated publisher confirms**, tying ACK/NACK to each `CorrelationData`. | You cannot assume `CorrelationData.getFuture()` will receive confirm results as expected. |
| `spring.rabbitmq.publisher-returns: true` | Enables receiving returned messages when unroutable. | Returns cannot be collected through this mechanism. |
| `spring.rabbitmq.template.mandatory: true` | Requests the broker to return unroutable messages when applicable. | When `mandatory=false`, messages with no target queue may be dropped without `basic.return`. |

Note that `guest/guest` can usually only log in over loopback under default RabbitMQ settings. Use dedicated accounts, vhosts, TLS, and proper permissions outside lab environments.

**Why `correlated` instead of `simple`?** `ConfirmType.SIMPLE` suits certain channel-scoped publisher confirm wait operations. Here we must bind confirmations and returns to **each event and each send attempt**, making `CORRELATED` with `CorrelationData` clearer. Choosing a different mechanism requires adjusting the code flow accordingly.

## 3. CorrelationData: Tying Results to Each Send Attempt

Spring AMQP provides `org.springframework.amqp.rabbit.connection.CorrelationData`. Each send can supply a `CorrelationData` instance to store:

- **Correlation ID** of the publish attempt for logging and matching results.
- **`CompletableFuture<CorrelationData.Confirm>`** from `getFuture()`; a confirm exposes `isAck()` and `getReason()`.
- **`getReturn()`**: the returned message if unroutable and returns/mandatory are properly configured.

Example of the relevant steps:

```java
CorrelationData correlation = new CorrelationData("attempt-001");

rabbitTemplate.send(
    "orders.events",
    "orders.created",
    amqpMessage,
    correlation);

CorrelationData.Confirm confirm =
    correlation.getFuture().get(5, TimeUnit.SECONDS);

boolean confirmed = confirm.isAck();
var returned = correlation.getReturn();
```

**Relationship between business event ID and correlation ID:**

| ID Type | Example | Lifecycle | Purpose |
| --- | --- | --- | --- |
| `eventId` / idempotency key | `order-created-42` | **Unchanged** when retrying the same logical event | Consumer deduplicates events, outbox/inbox reconciliation |
| `attemptId` / `CorrelationData.id` | `order-created-42:7c96...` | **Distinct** for every publish attempt | Ties confirms/returns/timeouts to the exact send attempt |
| Publisher confirm sequence number | Protocol number on publisher channel | Scope of channel/publish | Used internally by Java/Spring to correlate confirmations |
| Consumer delivery tag | e.g. `deliveryTag=12` | Scope of **consumer channel** | Consumer acks/nacks a specific delivery; do not use as an event ID |

Do not reuse the same `CorrelationData` object for multiple **concurrent** sends. Create a new instance per attempt so futures/results are not overwritten or ambiguously owned.

### Ordering Between Return and Confirm

RabbitMQ sends `basic.return` **before** the corresponding `basic.ack` or `basic.nack` for an unroutable message when mandatory is enabled. Spring AMQP ensures `CorrelationData.getReturn()` is populated **before completing the confirm future**, provided returns are properly configured.

Spring AMQP documentation also notes that the return-callback-then-confirm-callback ordering is maintained as long as the returns callback completes within **60 seconds**; if the callback stalls too long, the confirm may be dispatched after that threshold. Therefore, **returns callbacks must be short with no blocking I/O**, and you should never rely on multi-threaded log output order to deduce protocol ordering.

Once `correlation.getFuture().get(...)` completes with an ACK, the code can immediately check `correlation.getReturn()` to classify the decision. This is simple for learning and testing. For high throughput, handle the future asynchronously, manage in-flight state, and keep logging/persistence off the callback thread.

## 4. Topology Example: One Queue Receiving a Valid Routing Key

The example uses a **direct exchange** `orders.events`, queue `billing.order-created.q`, and binding `orders.created`. Spring AMQP beans can be declared on the broker by `RabbitAdmin` if the account has permissions and auto-declaration is enabled:

```java
package com.example.orders;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MessagingTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String ROUTING_KEY = "orders.created";
    public static final String QUEUE = "billing.order-created.q";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding billingBinding(
            Queue billingQueue,
            DirectExchange ordersExchange) {
        return BindingBuilder.bind(billingQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
```

Test diagram in the lab:

```text
RabbitTemplate
  exchange   = orders.events
  routingKey = orders.created
                  |
                  v
         durable direct exchange
                  |
                  v
         billing.order-created.q

Try key = orders.unknown
  -> no matching binding
  -> basic.return when mandatory=true
  -> broker may still return confirm ACK
```

A `durable` exchange and queue along with `persistent` messages support durability, but you must still await publisher confirms and verify queue/cluster policies. **Confirm ACK does not prove the consumer finished business processing.**

## 5. Complete Code: Combining Confirms, Returns, and Timeouts

The following example uses **Java 17+** and Spring AMQP. Assume the application has the `RabbitTemplate` auto-configured by Spring Boot from `application.yml` in Section 2, and the topology from Section 4.

Conventions:

- `eventId` represents **one logical event**, sourced from an outbox or durable data store.
- `attemptId` is freshly generated for **each send**, used as `CorrelationData.id`.
- `messageId` is set to `eventId` and kept constant across retries.
- `timeout=5 seconds` is just so the lab does not hang indefinitely; production must tune it based on actual latency and SLAs.

```java
package com.example.orders;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ReliableOrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public ReliableOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public enum PublishState {
        CONFIRMED_NO_RETURN,
        UNROUTABLE,
        NACKED,
        UNKNOWN
    }

    public record PublishResult(
            PublishState state,
            String eventId,
            String attemptId,
            String detail) {
    }

    public PublishResult publish(
            String eventId, String json, String routingKey) {

        // Business event ID stays constant across retries.
        // New attempt ID reconciles each publish attempt.
        String attemptId = eventId + ":" + UUID.randomUUID();
        CorrelationData correlation = new CorrelationData(attemptId);

        MessageProperties properties = new MessageProperties();
        properties.setMessageId(eventId);
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setContentEncoding(StandardCharsets.UTF_8.name());
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
                json.getBytes(StandardCharsets.UTF_8),
                properties);

        try {
            rabbitTemplate.send(
                    MessagingTopology.EXCHANGE,
                    routingKey,
                    message,
                    correlation);

            // Await publisher confirm for this exact attempt.
            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(5, TimeUnit.SECONDS);

            // NACK is classified first; capture reason if present.
            if (!confirm.isAck()) {
                return new PublishResult(
                        PublishState.NACKED,
                        eventId,
                        attemptId,
                        String.valueOf(confirm.getReason()));
            }

            // Return is populated before future completes if
            // confirms + returns + mandatory are properly configured.
            var returned = correlation.getReturn();
            if (returned != null) {
                return new PublishResult(
                        PublishState.UNROUTABLE,
                        eventId,
                        attemptId,
                        "replyCode=" + returned.getReplyCode()
                            + ", replyText=" + returned.getReplyText()
                            + ", exchange=" + returned.getExchange()
                            + ", key=" + returned.getRoutingKey());
            }

            return new PublishResult(
                    PublishState.CONFIRMED_NO_RETURN,
                    eventId,
                    attemptId,
                    "Broker ACK; no basic.return observed");

        } catch (TimeoutException e) {
            return new PublishResult(
                    PublishState.UNKNOWN,
                    eventId,
                    attemptId,
                    "5 seconds elapsed without receiving publisher confirm");

        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return new PublishResult(
                    PublishState.UNKNOWN,
                    eventId,
                    attemptId,
                    "Waiting thread interrupted before result arrived");

        } catch (ExecutionException | CancellationException e) {
            return new PublishResult(
                    PublishState.UNKNOWN,
                    eventId,
                    attemptId,
                    "Confirm future failed or was cancelled: " + e);

        } catch (AmqpException e) {
            return new PublishResult(
                    PublishState.UNKNOWN,
                    eventId,
                    attemptId,
                    "Send failed / uncertain if broker received it: " + e);
        }
    }
}
```

### Calling It for One Event

```java
ReliableOrderPublisher.PublishResult result =
    reliableOrderPublisher.publish(
        "order-created-42",
        "{\"eventId\":\"order-created-42\",\"orderId\":\"DH-42\"}",
        MessagingTopology.ROUTING_KEY);

System.out.printf(
    "eventId=%s attemptId=%s state=%s detail=%s%n",
    result.eventId(),
    result.attemptId(),
    result.state(),
    result.detail());
```

This is a **synchronous-wait logic pattern** designed to make the three signals clear, not a high-throughput solution for thousands of messages per second. In production, store events in an outbox, publish asynchronously, limit in-flight messages, and update state on confirm/return; blocking sequentially on `get(...)` caps throughput by confirmation latency.

**Two important limitations of this example:**

1. `UNKNOWN` is a **state requiring reconciliation**, not a definite failure. The future may complete after the deadline; this one-shot code does not handle late callbacks. In production, the system tracks in-flight attempts and decides retries via a coordinator with durable state.
2. `CONFIRMED_NO_RETURN` is only sufficient for the criterion **"broker confirm + no return seen on the tested path"**. If the requirement is "the Billing queue definitely holds the message", you must verify topology/alternate exchanges, queue types, and associated guarantees. To guarantee Billing has *finished processing* it, you need consumer acknowledgements and Billing-side business records.

## 6. Asynchronous Callbacks: ConfirmCallback, ReturnsCallback, and Future

In a high-throughput system, you should not block every sending thread waiting for confirms. Spring AMQP provides three observation mechanisms:

| API | Signal Received | When to Use |
| --- | --- | --- |
| `RabbitTemplate.setConfirmCallback(...)` | `CorrelationData`, `ack`, and `cause` | Want a centralized callback observing confirms |
| `RabbitTemplate.setReturnsCallback(...)` | `ReturnedMessage` with body, replyCode, replyText, exchange, and routingKey | Want to centrally record routing failures |
| `CorrelationData.getFuture().whenComplete(...)` | Confirm for **one attempt** | Fits asynchronous pipelines and per-event reconciliation |

Example callback for **logging/metrics**:

```java
// Register once when configuring RabbitTemplate.
rabbitTemplate.setConfirmCallback((correlation, ack, cause) -> {
    String attempt = correlation == null
            ? "unknown" : correlation.getId();
    System.out.printf(
            "CONFIRM attempt=%s ack=%s cause=%s%n",
            attempt, ack, cause);
});

rabbitTemplate.setReturnsCallback(returned -> {
    String eventId = returned.getMessage()
            .getMessageProperties().getMessageId();
    System.err.printf(
            "RETURN eventId=%s code=%d text=%s exchange=%s key=%s%n",
            eventId,
            returned.getReplyCode(),
            returned.getReplyText(),
            returned.getExchange(),
            returned.getRoutingKey());
});
```

Each `RabbitTemplate` supports only **one** `ConfirmCallback` and **one** `ReturnsCallback` at a time. If multiple components need to observe the same template, use a centralized coordinator or intentionally configure multiple templates. Never re-register callbacks on each publish, because a later callback can overwrite an earlier one.

Tracking **per attempt**:

```java
CorrelationData correlation = new CorrelationData(attemptId);
rabbitTemplate.send(exchange, routingKey, message, correlation);

correlation.getFuture().whenComplete((confirm, failure) -> {
    if (failure != null) {
        // Future failed: transition to unknown state handling.
        return;
    }
    if (!confirm.isAck()) {
        // Record NACK; keep event for further handling.
        return;
    }
    if (correlation.getReturn() != null) {
        // ACK + RETURN: unroutable.
        return;
    }
    // ACK + no RETURN: update state to confirmed.
});
```

This snippet shows only the **result reception point**; it does not implement persistence, timeout scheduling, or concurrency control. Callbacks should hand off events to a bounded coordinator with separate database handling; do not block callbacks with slow queries, recursive retries, or complex RabbitMQ operations.

**Do not create two decision sources:** if you use both `ConfirmCallback` and `CorrelationData.future`, designate **one** single place responsible for updating the outbox. If both mark state or trigger retries, an event could be emitted twice due to a race condition. Keep the other callback strictly for logging/metrics.

### Special Caution: Late Callbacks After a Timeout

Suppose attempt A times out at second 5, the coordinator decides to retry with attempt B at second 8, and then A's ACK arrives at second 9. If both A and B write to a status column without checking attempt ID or version, A's late callback could overwrite B's newer state.

Therefore, each attempt needs an `attemptId`/`generation` and a clean state machine:

- Store a stable `eventId` and a fresh `attemptId` when sending.
- Update state only for the **matching attempt** inside the callback.
- Use conditional updates by version/attempt or transactions to prevent late callbacks from overwriting state.
- Never delete the source event simply because an ACK log line appears after the deadline; evaluate the full event's current state.

## 7. Timeouts: Why You Must Retain the UNKNOWN State

Suppose the broker persists `OrderCreated(eventId=42)` successfully, but the network drops **after persistence and before the confirm reaches the producer**:

```mermaid
sequenceDiagram
    autonumber
    participant P as Spring Publisher
    participant B as RabbitMQ Broker
    participant Q as Queue
    P->>B: basic.publish(eventId=42)
    B->>Q: Append/persist per queue policy
    B--xP: basic.ack lost due to network
    Note over P: Future did not complete before deadline
    P->>P: Timeout -> UNKNOWN, keep outbox
    P->>B: Retry with same eventId when connection recovers
    B->>Q: May create new delivery
    Note over Q: Consumer needs idempotency
```

The application **cannot infer from a timeout that the message was definitely not stored**. If it does not retry, it risks losing the event when the broker never received it. If it retries, a duplicate may appear when the broker already received the first attempt.

A resilient design usually chooses:

1. Persist the event in an **outbox** in the same transaction as the original business change.
2. Send using publisher confirms/returns and per-attempt correlation.
3. **ACK + no return:** mark as successfully published according to the chosen routing criteria.
4. **RETURN:** retain the event and route to routing/configuration error handling; do not infinitely retry with the same wrong key.
5. **NACK:** move to a bounded retry queue with backoff and alerting.
6. **TIMEOUT / network error:** retain `UNKNOWN` state, monitor connectivity/late confirms, and retry carefully with the **same event ID** and an idempotent consumer.

### Publisher Timeout Is Neither TTL Nor RPC Reply Timeout

| Concept | Role | What It Does NOT Mean |
| --- | --- | --- |
| `correlation.getFuture().get(5, SECONDS)` | How long the **application** waits for a confirm | Does not cancel or retract an already-published message on the broker |
| `RabbitTemplate.replyTimeout` | Waits for an **RPC reply** when using `sendAndReceive`/`convertSendAndReceive` | Not the publisher confirms timeout |
| `spring.rabbitmq.template.retry.*` | Retries the **send call** via Spring Retry when configured | Does not prove whether the broker received the previous attempt |
| Message TTL / queue TTL | Message expiration policy on the broker | Does not determine when the publisher future times out |

If the application calls `future.orTimeout(...)` to force the future to complete exceptionally, understand that it **mutates that future's state**. When you need to handle late confirms, keep the timeout as a **coordinator deadline** and manage asynchronous results separately, rather than treating forced future completion as proof that the broker aborted the publish.

## 8. Outbox: Binding Outcomes to Business State

Example publish history table:

| Column | Meaning |
| --- | --- |
| `event_id` | Stable logical event ID, unique key |
| `payload`, `exchange`, `routing_key` | Source details to replay the exact event |
| `status` | `READY`, `IN_FLIGHT`, `CONFIRMED`, `UNROUTABLE`, `NACKED`, `UNKNOWN` |
| `attempt_id`, `attempt_number` | Tracks current send attempt and prevents late callbacks from overwriting |
| `next_retry_at` | Next retry deadline with backoff |
| `last_error` | Most recent error for investigation |
| `created_at`, `updated_at` | Monitors publish latency, backlog, and incidents |

### State Transition Rules

```mermaid
flowchart TD
    R["READY"] -->|"Send + generate attemptId"| I["IN_FLIGHT"]
    I -->|"ACK, no RETURN"| C["CONFIRMED"]
    I -->|"ACK + RETURN"| U["UNROUTABLE"]
    I -->|"NACK"| N["NACKED"]
    I -->|"Timeout/connection lost"| X["UNKNOWN"]
    N -->|"Bounded retry/backoff"| R
    X -->|"Reconcile, careful retry"| R
    U -->|"Controlled routing/topology fix"| R
```

**The outbox must be more durable than process memory.** If you only use a `ConcurrentHashMap` holding futures, a process crash wipes all in-flight state from RAM. If the original business event committed to the DB without persisting the outbox row, an event-loss gap still exists.

A strong outbox pattern typically writes **business state + outbox event in the same DB transaction**, and a publisher worker polls incomplete records. After `CONFIRMED`, records can be marked complete per retention policy. On `UNKNOWN`, keep the record and reuse the same `eventId` when resending. Consumers should maintain an **inbox/idempotency key** or unique constraint on the event ID to prevent executing duplicate side effects.

**Do not treat RabbitMQ `messageId` as automatic deduplication on classic queues:** RabbitMQ does not automatically drop duplicates based on `messageId`. That ID helps the consumer application implement idempotency itself. Publisher deduplication features specific to **RabbitMQ Streams** are a separate topic.

### Retry by Error Category, Not Every Callback Identically

| Scenario | Immediate Action | How to Retry |
| --- | --- | --- |
| `NO_ROUTE` due to wrong key, missing binding | Alert topology/routing owners | After fixing contract/topology; do not hot-loop with the same bad key |
| Exchange does not exist | Investigate `NOT_FOUND` and channel shutdown | Wait until resource is provisioned, verify permissions and reconnect |
| `NACK` due to broker overload/incident | Record reason, metrics, and broker status | Backoff with jitter, cap attempts and in-flight count |
| Confirm timeout | Mark `UNKNOWN`; keep event | Retry after checking connectivity/latency; preserve business ID |
| ACK + no return | Mark `CONFIRMED` | Do not retry at publish level, but still track consumer business execution |
| Consumer processing failure | Publisher typically confirmed earlier | Consumer layer decides ack/retry/DLQ independently |

A publisher return does not automatically place a message into a **consumer DLQ**, because the message was never routed into a queue to trigger queue-level dead-lettering. Use an outbox or dedicated quarantine store if you want to retain unroutable messages.

## 9. Common Misinterpretations When Inspecting Outcomes

### ACK + RETURN Is Still a Failure for Routing Goals

```mermaid
sequenceDiagram
    autonumber
    participant P as RabbitTemplate
    participant E as Direct Exchange
    P->>E: publish mandatory=true, key=orders.unknown
    E-->>P: basic.return (NO_ROUTE)
    E-->>P: basic.ack (publisher confirm)
    Note over P: Confirm future: ACK; getReturn(): non-null
    Note over P: Decision: UNROUTABLE
```

A common mistake:

```java
if (confirm.isAck()) {
    markEventAsPublished(eventId); // WRONG without checking return.
}
```

Better: call `markEventAsPublished` only when **ACK and no return**, provided returns are properly configured and routing has been verified.

### Absence of Return Does Not Replace Topology Verification

Conditions that invalidate conclusions drawn from `return == null`:

- `mandatory=false` or `publisher-returns=false`.
- Publishing to an exchange with an **alternate exchange** where the message routes to a fallback queue instead of the intended business queue.
- The application did not properly attach `CorrelationData` or did not fully handle return callbacks.
- A callback stalled or a process crashed, making observation incomplete.

**Publisher confirms do not confirm consumer completion.** You still need consumer acks, DLQs, inbox/idempotency, backlog metrics, and independent business checks.

### Publishing to a Non-Existent Exchange

If the exchange does not exist on the broker, this is a **protocol/topology error**, not a `NO_ROUTE` from a valid exchange. RabbitMQ may close the channel with `NOT_FOUND`, and Java/Spring may report the error via an exception or framework-reported confirm NACK. Do not expect `ReturnsCallback` to always be called here.

Similarly, lacking publish permissions can cause the channel/connection to close. Record `ShutdownSignalException`, permissions/vhost, and configuration changes; do not use a tight retry loop as if it were a transient network blip.

### ACK + Persistent + Durable Does Not Guarantee Business Exactly-Once

Publisher ACK supports concluding that the broker accepted responsibility for the publish; **persistent messages**, durable queues, and queue type/replication policies govern durability details. Once a queue holds a message, a consumer can still receive a **redelivery** due to ack loss or crash; HTTP/DB side effects can also repeat. Combine a **fixed event ID + transactional inbox / idempotent consumer** to control duplicates.

## 10. Integration Testing and Operational Observability

### Minimal Test Suite

| Test Case | How to Trigger | Expectation |
| --- | --- | --- |
| **Valid** | Real exchange/queue/binding, key `orders.created` | Future ACK, `getReturn()==null`; queue holds message unless consumed immediately |
| **Unroutable** | Real exchange, key `orders.unknown`, `mandatory=true` | `getReturn()!=null` with `NO_ROUTE`, confirm usually ACK; decision `UNROUTABLE` |
| **Mandatory off** | Same key `orders.unknown` but `mandatory=false` | Usually no return, may still ACK; proves configuration is needed |
| **Missing exchange** | Publish to `orders.missing.exchange` on lab broker | No normal queue/return; channel may close, future NACK or exception |
| **Disconnect after publish** | Lab environment disconnects while awaiting confirm | May timeout / `UNKNOWN`; do not assume broker missed it, verify retry with same event ID |
| **Simulated NACK** | Fake/stub result handler or controlled broker error | State `NACKED`; never mark `CONFIRMED` |
| **ACK after timeout** | Simulate late future completion across multiple attempts | Late callback must not overwrite newer attempt's state |
| **Consumer error** | Publisher sends validly, Billing listener fails on receipt | Publisher can still ACK; consumer failure handled independently |

When testing with mocks/fakes, distinguish **application outcome-classification logic** from **real broker behavior**. State machine logic can be unit tested with mocked futures/returned messages; testing routing and return/confirm ordering requires a real RabbitMQ broker (e.g., Testcontainers or a lab broker).

### Useful Metrics and Logging

- `publish_attempt_total` by exchange name, routing key category, and outcome type.
- `publisher_confirm_latency` from send to confirm; measure p50/p95/p99 to choose sensible timeouts.
- `publisher_return_total` by normalized reply code / reply text.
- `publisher_nack_total`, `publisher_unknown_timeout_total`, count of in-flight attempts awaiting confirm.
- `outbox_pending`, count of `UNKNOWN` records, oldest record age, and retry delay.
- Connection/channel shutdown counts, recovery counts, queue depth, and broker unroutable rates.

Log `eventId`, `attemptId`, exchange, routing key, confirm ACK/NACK, return code, and deadline; avoid logging payloads with sensitive data. Do not use `eventId`/`attemptId` as **metric labels** because cardinality can grow unbounded.

## 11. Implementation Checklist

- [ ] Use the Spring Boot starter matching AMQP 0-9-1 and your Boot version.
- [ ] Enable `publisher-confirm-type: correlated`, `publisher-returns: true`, `template.mandatory: true`, and verify they take effect.
- [ ] Attach a dedicated `CorrelationData` per attempt; keep the event ID stable across all retries of the same event.
- [ ] Classify **ACK + RETURN** as a routing failure; do not look only at `confirm.isAck()`.
- [ ] Evaluate **ACK + no RETURN** within the known routing, alternate exchange, and queue policy scope.
- [ ] Treat confirm timeouts as **UNKNOWN**, never as "the broker definitely did not receive it".
- [ ] Persist event/payload/routing key in a durable outbox with per-attempt state and backoff.
- [ ] Prevent late callbacks from overwriting newer state; enforce version control and in-flight limits.
- [ ] Do not infinitely retry configuration errors like `NO_ROUTE` and missing exchanges.
- [ ] Keep callbacks short; do not block on network/DB or immediately republish in a loop inside callbacks.
- [ ] Equip consumers with an idempotency key and proper ack/retry/DLQ; do not confuse publisher confirm with completed processing.
- [ ] Test valid routing, no route, mandatory off, missing exchange, timeouts, and restarts against a lab broker.

## Self-Assessment Questions

1. Why can `RabbitTemplate.send(...)` return normally while the message is still lost due to routing?
2. A publish receives `basic.return(NO_ROUTE)` and then `basic.ack`. Should it be marked `CONFIRMED` or `UNROUTABLE`? Why?
3. Which properties must be configured so `CorrelationData.getReturn()` and `getFuture()` work properly?
4. How do `eventId` and `CorrelationData.id` differ during retries?
5. When `future.get(5, SECONDS)` times out, what might have happened inside the broker?
6. Why does `spring.rabbitmq.template.reply-timeout` not address publisher confirm timeouts?
7. Does publishing to a non-existent exchange necessarily invoke `ReturnsCallback`?
8. When an alternate exchange exists, does `ACK + no RETURN` prove the primary business queue received the message?
9. How do you prevent a late confirm callback from corrupting a newer attempt's state?
10. Why must an outbox be durable and consumers remain idempotent even when publisher confirms, returns, and mandatory are all enabled?

## References

- [Spring AMQP — AmqpTemplate: Publishing is Asynchronous, Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Connection and Resource Management: Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Spring Boot — Common Application Properties: RabbitMQ publisher confirms, returns and mandatory](https://docs.spring.io/spring-boot/appendix/application-properties/index.html)
- [Spring Boot — AMQP with RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Exchange and Routing Rules](https://www.rabbitmq.com/docs/exchanges)

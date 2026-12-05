# Unknown Delivery Tag Errors and Channel Closures

> **Chapter:** Troubleshooting  
> **Module:** SPRING_AMQP — learn RabbitMQ integration with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; practice delivery confirmations, retries, dead-lettering, transactions, and system observability to build reliable asynchronous processing flows.
>
> **Focus:** AMQP 0-9-1 error `PRECONDITION_FAILED - unknown delivery tag`, why the broker closes the channel, how to diagnose it in Spring AMQP, and how to test and fix it without creating duplicate processing or losing messages. Examples use **Spring Boot 3.x, Spring AMQP 3.x, RabbitMQ AMQP 0-9-1, and Java 17+**. For newer library versions, consult the matching documentation/APIs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Accurately explain `deliveryTag`, **per-channel** scoping, ACK/NACK/REJECT, and RabbitMQ's channel-close mechanism.
2. Distinguish `406 PRECONDITION_FAILED - unknown delivery tag` from other channel errors such as `404 NOT_FOUND`, `403 ACCESS_REFUSED`, `405 RESOURCE_LOCKED`, and `406 inequivalent arg`.
3. Locate typical root causes: **double ACKing**, ACKing on a different channel, late ACK after reconnect, misuse of `multiple=true`, mixing `AUTO` and `MANUAL`, or sending ACKs in `NONE` mode.
4. Fix Spring AMQP listeners: either let the container ACK via `AUTO` or settle **exactly once** via `MANUAL` on the right channel.
5. Handle asynchronous listeners (`CompletableFuture`, reactive, Kotlin `suspend`), transactions, concurrency, and batching without ACK ownership conflicts.
6. Diagnose shutdown reasons, logs/metrics across producer, broker, and listener containers; understand redelivery of unacked deliveries on channel closure.
7. Reproduce 406 in a test RabbitMQ instance and write integration tests to catch the bug before production.
8. Build a runbook to respond to channel-close storms, analyze business impact, and prevent recurrence.

### A Real-World Scenario

An application uses `@RabbitListener` to receive `PaymentConfirmed`, writes to PostgreSQL, and calls `channel.basicAck(tag, false)`. Occasionally the logs show:

```text
ShutdownSignalException: channel error;
protocol method: #method<channel.close>(
    reply-code=406,
    reply-text=PRECONDITION_FAILED - unknown delivery tag 17,
    class-id=60,
    method-id=80
)
```

The broker closes that channel; the Spring listener container opens a new channel or restarts the consumer. Afterward, the same event may be redelivered and update the database twice if the consumer is not idempotent.

Simply increasing retries or restarting pods does not fix the underlying defect. First you must determine **who ACKed/NACKed deliveryTag=17, on which channel, how many times, and under which ACK mode**.

## 2. AMQP Mechanics: Delivery Tags Belong to the Channel, Not the Message

When the broker delivers messages to a consumer using manual acknowledgements, each delivery carries a **delivery tag**—a monotonically increasing positive integer **scoped to the AMQP channel** over which the message was delivered.

```mermaid
flowchart TD
    Q["RabbitMQ queue"]
    C["AMQP connection / TCP"]
    A["Channel A: tag=1,2,3,..."]
    B["Channel B: tag=1,2,3,..."]
    L1["Consumer 1"]
    L2["Consumer 2"]
    Q --> C
    C --> A --> L1
    C --> B --> L2
```

Two channels **can simultaneously use the same numeric value** such as `deliveryTag=1` while representing **two completely different deliveries**. A delivery tag is NOT:

- `MessageProperties.messageId` or a business `eventId`;
- A cluster-wide unique RabbitMQ identifier;
- A stable identifier across reconnects or redeliveries;
- A publisher-confirm sequence number interchangeable with a consumer delivery tag;
- A consumer tag (subscription identifier);
- A native RabbitMQ Streams offset.

### 2.1. Four Mandatory Rules

1. **ACK/NACK/REJECT on the exact channel that received the delivery.** Never borrow a new channel from `RabbitTemplate` or `CachingConnectionFactory` to ACK an old tag.
2. **Settle each delivery exactly once.** Once ACK, NACK, or REJECT succeeds, the tag is no longer outstanding; sending another settlement for the same tag can trigger `unknown delivery tag`.
3. **A `deliveryTag` lives only as long as its channel.** After `channel.close`/reconnect, a new channel starts a fresh tag sequence, even for the same queue, `messageId`, or `listenerId`.
4. **`multiple=true` changes settlement scope.** It can ACK/NACK multiple outstanding deliveries on the **same channel**, not just one tag.

```mermaid
sequenceDiagram
    participant R as RabbitMQ
    participant A as Channel A
    participant B as Channel B
    R->>A: basic.deliver tag=5
    Note over A: Application holds tag=5
    A->>B: Pass long tag=5 to code using channel B
    B->>R: basic.ack(tag=5)
    R-->>B: channel.close(406 unknown delivery tag 5)
    Note over B: B closes, A may still stay alive
    A->>R: basic.ack(tag=5) (right channel)
```

**Never use the tag as a database deduplication key.** If the broker redelivers a message after a channel error, its tag on the new channel might be `1` even though it previously had tag `137`; use a stable `eventId` and business transactions.

### 2.2. ACK, NACK, REJECT, and Parameter Counts

| AMQP method in Java client | Parameters | Effect |
|---|---|---|
| `Channel.basicAck(tag, false)` | `multiple=false` | ACKs **one** delivery tag on that channel |
| `Channel.basicAck(tag, true)` | `multiple=true` | ACKs all outstanding deliveries with tags **less than or equal to** the given tag on that channel |
| `Channel.basicNack(tag, false, true)` | `multiple=false, requeue=true` | NACKs one delivery and requests requeue |
| `Channel.basicNack(tag, false, false)` | `requeue=false` | NACKs one delivery; broker dead-letters if a matching DLX exists, otherwise may discard |
| `Channel.basicReject(tag, false)` | `requeue=false` | REJECTs one delivery; has no `multiple` parameter |

**Publisher confirms use similar `basic.ack/basic.nack` method names in the opposite direction** (broker -> producer). Publisher-confirm sequence numbers are scoped to the publisher channel; never treat them as consumer ACK tags.

### 2.3. What Is the Exact Error?

RabbitMQ executes a settlement request and cannot find a valid outstanding delivery tag on that channel. The broker sends **`channel.close` with reply code `406 PRECONDITION_FAILED`**, typically accompanied by:

```text
PRECONDITION_FAILED - unknown delivery tag 17
```

This is a **channel-level AMQP protocol exception**, not necessarily a TCP socket failure, TLS certificate error, or RabbitMQ node crash. The parent connection usually stays alive while the failed channel cannot be used again.

RabbitMQ sends `channel.close` **asynchronously**. Consequently, the line of code sending the bad ACK sometimes **does not throw immediately**; the exception may surface a few milliseconds later when the shutdown frame arrives, or on the next channel operation. Always search for the **ACK/NACK operation preceding** the channel-close log rather than assuming the last stack frame is the cause.

## 3. Distinguish `channel.close` from `connection.close`

```mermaid
flowchart LR
    C["TCP/TLS Connection"]
    A["Channel A"]
    B["Channel B"]
    D["Channel C"]
    C --> A
    C --> B
    C --> D
    A --> X["406 unknown delivery tag -> A closes"]
    B --> Y["Keeps working if connection lives"]
    D --> Z["Keeps working if connection lives"]
```

| Scope | Symptom | Outstanding messages | Investigation path |
|---|---|---|---|
| **`Channel.close`** due to invalid tag | One channel fails; sibling channels on the connection can keep working | Unacked deliveries on the closed channel may be requeued | ACK ownership, channel ID, ackMode, `multiple` |
| **`Connection.close`** or TCP drop | All channels on that connection drop | Unacked deliveries across affected channels may be requeued | Network, TLS, heartbeats, broker restart, blocked connection |
| **Consumer cancel** | Subscription stops; does not mean connection closed | Depends on lifecycle/channel; check if consumer held unacked | Queue deletion, exclusive access, cancellation logic |
| **Application restart** | JVM/container shuts down; connection/channels gone | Deliveries not yet ACKed by the broker may redeliver | Graceful shutdown, DB commits, restart events |

In Spring AMQP, `CachingConnectionFactory` caches/reuses channels; listener containers manage consumer channels, while `RabbitTemplate` manages publish channels. **Never open or borrow another channel to ACK a message the container received on a different channel.**

### 3.1. Error Codes Commonly Lumped Under "Channel Closed"

| Reply code / message | Typical cause | Is it unknown delivery tag? |
|---|---|---|
| `406 PRECONDITION_FAILED - unknown delivery tag N` | Double ACK/NACK, ACK on wrong channel, stale tag | **Yes** |
| `406 PRECONDITION_FAILED - inequivalent arg ...` | Redeclaring queue/exchange with incompatible properties/arguments | **No** |
| `406 PRECONDITION_FAILED - delivery acknowledgement ... timed out` | Consumer failed to ACK within broker timeout | **No**; root cause is slow ACK |
| `404 NOT_FOUND - no queue/exchange ...` | Wrong vhost/resource name, undeclared resource | **No** |
| `403 ACCESS_REFUSED` | User lacks `read/write/configure` or operation forbidden | **No** |
| `405 RESOURCE_LOCKED` | Accessing an exclusive resource from a non-owning connection | **No** |
| `AlreadyClosedException` | Client attempted an operation on an already-closed channel/connection | **Secondary symptom**; inspect the earlier close reason |
| `AmqpIOException` / `ShutdownSignalException` | Spring/Java client wrapper or shutdown signal | **Identify type only by checking reply code and shutdown reason** |

Note: Not every `406` is caused by double ACKs. In postmortems, always record **reply-text and channel ID** to classify accurately.

## 4. Common Cause #1: Double ACKing

A handler can ACK twice when the same delivery passes through two settlement branches:

```java
// ANTI-PATTERN: test demonstration only, DO NOT deploy.
@RabbitListener(queues = "payments.confirmed.q", ackMode = "MANUAL")
public void broken(Message message, Channel channel) throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();
    updateDatabase(message);
    channel.basicAck(tag, false); // First ACK.
    audit(message);
    channel.basicAck(tag, false); // Second ACK -> 406.
}
```

### 4.1. Double ACKs Do Not Have to Sit on Adjacent Lines

| Failure pattern | Flow | Why it breaks |
|---|---|---|
| ACK in service and in listener | `service.processAndAck()` calls ACK; listener ACKs on return | Two places own delivery settlement |
| ACK in `try` and ACK in `finally` | Success path ACKs first, `finally` runs too | Duplicate ACK for the same tag |
| ACK succeeds then `catch` NACKs on audit/log error | Post-ACK logic throws; catch behaves as if unacked | NACKs an already-ACKed delivery |
| ACK in callback and in retry recoverer | Two completion paths for one delivery | No single settlement rule |
| Container `AUTO` while code calls `basicAck` | App ACKs first, container ACKs on listener return | Container and app fight over ACK ownership |
| Group batch ACK then individual ACK of an older tag | `basicAck(50,true)` followed by `basicAck(48,false)` | Tag 48 was already settled by the batch ACK |

A strong telltale sign is broker logs showing `unknown delivery tag N` right after a handler returned **normally**, especially when `@RabbitListener` is in `AUTO` mode.

### 4.2. Fix: One Owner Per Delivery

Choose **one of the two models**:

- **`AUTO`:** The application runs business logic and returns/throws. The **container** decides to ACK or reject/nack per error policy. Never call `Channel.basicAck/basicNack/basicReject` inside the listener.
- **`MANUAL`:** The application receives the delivery's channel and tag and settles it **exactly once**; the container will not ACK on normal return. Ensure every error branch makes an explicit settlement decision.

Never treat `NONE` as a variant of MANUAL; under `NONE`, the broker considers the delivery auto-acked upon dispatch, so any manual ACK has no matching outstanding tag.

## 5. Common Cause #2: Wrong Channel and Stale Tags After Reconnect

### 5.1. Never ACK via `RabbitTemplate.execute()`

```java
// ANTI-PATTERN: message arrived on listener channel A,
// while RabbitTemplate may provide a separate channel B.
@RabbitListener(queues = "payments.confirmed.q", ackMode = "MANUAL")
public void brokenCrossChannel(
    Message message,
    Channel inboundChannel
) {
    long tag = message.getMessageProperties().getDeliveryTag();
    rabbitTemplate.execute(channelB -> {
        channelB.basicAck(tag, false); // WRONG: tag belongs to inboundChannel.
        return null;
    });
}
```

This illustrates an anti-pattern assuming `rabbitTemplate` is injected. Channel B happening to hold a delivery with the same tag number **does not make the ACK valid**. Worse, if B happens to have an outstanding delivery with that tag number, you accidentally ACK the wrong message. Never rely on tag number alone to identify a message.

### 5.2. Never Persist a Tag and ACK After the Container Switches Channels

```text
T0: Consumer uses channel A, receives E100/tag=81
T1: App stores tag=81 in a long-running job/CompletableFuture
T2: Connection lost; A closes, E100 still unacked
T3: Container reconnects -> channel A' (a new instance)
T4: Old callback sends tag=81 on A' or another channel
T5: Broker returns 406 unknown delivery tag (or tag collides accidentally)
T6: E100 may be redelivered with a brand-new tag
```

**An old tag is worthless on a new channel.** Never put `{deliveryTag: 81}` in a Redis job to ACK later after a restart. Persist **business event IDs** and domain data; delivery settlement must stay strictly within that delivery's live lifecycle.

### 5.3. Offloading Work to `@Async`/Executor

```java
// ANTI-PATTERN: listener returns before task finishes,
// while container may AUTO-ACK as soon as method returns.
@RabbitListener(queues = "payments.confirmed.q")
public void brokenFireAndForget(Message msg, Channel channel) {
    executor.execute(() -> {
        process(msg);
        channel.basicAck(
            msg.getMessageProperties().getDeliveryTag(),
            false
        );
    });
}
```

In `AUTO` mode, the container ACKs when the listener returns; the background task then ACKs the same delivery again or hits a closed channel. Worse, the broker already received an ACK before `process(msg)` finished, leaving no guaranteed redelivery if the task crashes.

For real async processing, use **async return-type lifecycles supported by Spring AMQP**, or carefully manage channel threads, exceptions, and lifecycles under `MANUAL`. Never simply slap on `@Async` or `executor.execute` while treating `Channel` as an eternal session.

## 6. Common Cause #3: Misusing `multiple=true`

`multiple` in `Channel.basicAck(tag, multiple)` is a **cumulative batch-ACK** flag, not "ACK more safely."

Suppose the same channel holds unacked tags `11, 12, 13, 14`.

```mermaid
sequenceDiagram
    participant R as RabbitMQ
    participant C as Channel A
    R->>C: deliver tag=11
    R->>C: deliver tag=12
    R->>C: deliver tag=13
    R->>C: deliver tag=14
    C->>R: basic.ack(tag=13, multiple=true)
    Note over R: ACKs all outstanding <=13: 11,12,13
    C->>R: basic.ack(tag=12, multiple=false)
    R-->>C: channel.close(406 unknown delivery tag 12)
```

| Scenario | Assessment |
|---|---|
| Tags 11, 12, 13 all finished and a single **owner** ACKs `13,true` | Valid if ordering/ownership is guaranteed |
| Tag 13 finished while 11 and 12 are still running | **Dangerous:** prematurely ACKs unfinished deliveries |
| Thread A ACKs `13,true`, then Thread B ACKs `12,false` | **Can trigger 406** because tag 12 was already settled |
| Listener handles messages independently, `prefetch > 1` | Use `multiple=false`; simpler and safer |
| Batch has all delivered tags completed, one coordinator ACKs | `multiple=true` can be used for the highest contiguous completed tag |

In most `@RabbitListener` message-by-message handlers, **use `basicAck(tag, false)`**. To optimize ACK batching, prefer **container-level batching/ack features** or a centralized pending-tag tracker rather than toggling `multiple=true` ad hoc.

### 6.1. Why Concurrency Makes This Hard to Spot

With multiple consumers/channels, tags increment **per channel**, yet logs interleave:

```text
consumer-1 / channel-A / tag=21 / E100
consumer-2 / channel-B / tag=21 / E101
consumer-1 / channel-A / tag=22 / E102
```

Logging `tag=21` without channel identity and listener/container ID makes two distinct deliveries indistinguishable. Never let multiple threads share a single `Channel` to send ACKs arbitrarily; RabbitMQ Java client channels are not thread-safe for concurrent protocol operations. Keep channels scoped to their lifecycle and centralize settlement ownership.

## 7. Spring AMQP's Three ACK Modes

| Spring `AcknowledgeMode` | Who ACKs the delivery? | If handler throws | Right habit |
|---|---|---|---|
| `AUTO` (**default**) | Spring listener container ACKs on normal completion | Container rejects/nacks per error handler, retry, and `defaultRequeueRejected` | **Never manually call** `Channel.basicAck/basicNack` |
| `MANUAL` | Application is responsible for ACK/NACK/REJECT, or framework async completion for async return types | If app fails to settle, delivery remains unacked until channel close/other handling | Define one owner and settle every branch |
| `NONE` | RabbitMQ auto-acks on dispatch; no manual acknowledgement | Broker cannot redeliver via unacked mechanics for that delivery | **Never send manual ACK/NACK**; incompatible with `channelTransacted=true` |

**Terminology warning:** Spring `AUTO` is **container-managed acknowledgement**, distinct from RabbitMQ `autoAck=true` (Spring `NONE`). Developers reading "auto" and calling `basicAck` "just to be sure" frequently cause 406.

### 7.1. Spring Boot 3.x Configuration for `AUTO`

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 10
        default-requeue-rejected: false
```

Matching listener:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AutoAckPaymentListener {
    private final PaymentProjectionService projection;

    public AutoAckPaymentListener(PaymentProjectionService projection) {
        this.projection = projection;
    }

    @RabbitListener(
        id = "payment.auto.listener",
        queues = "payments.confirmed.q"
    )
    public void handle(Message raw) {
        // Dedicated DB service with @Transactional and idempotency.
        // Upon normal method return, the container handles ACK.
        projection.applyIdempotently(raw);
        // NEVER call channel.basicAck here.
    }
}
```

`PaymentProjectionService` is the project's business service. Once the database transaction commits and the listener returns, the container sends the ACK. If the process crashes after DB commit yet before ACK, RabbitMQ may redeliver, so the service still relies on `eventId` to prevent duplicate side effects.

### 7.2. Configuring `MANUAL` for a Dedicated Listener

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class ManualAckConfiguration {
    @Bean("manualAckListenerFactory")
    SimpleRabbitListenerContainerFactory manualAckListenerFactory(
        ConnectionFactory connectionFactory
    ) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setConcurrentConsumers(1);
        factory.setPrefetchCount(1);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

Single consumer / `prefetch=1` keeps lab exercises predictable; benchmark separately for production. `defaultRequeueRejected=false` does **not** auto-ACK in `MANUAL` mode and **does not replace** explicit settlement logic for each delivery.

### 7.3. Proper `MANUAL`: Settle Exactly Once

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualAckPaymentListener {
    private final PaymentProjectionService service;

    public ManualAckPaymentListener(PaymentProjectionService service) {
        this.service = service;
    }

    @RabbitListener(
        id = "payment.manual.listener",
        queues = "payments.manual.q",
        containerFactory = "manualAckListenerFactory"
    )
    public void handle(Message raw, Channel channel) throws IOException {
        long tag = raw.getMessageProperties().getDeliveryTag();
        Decision decision;

        try {
            service.applyIdempotently(raw);
            decision = Decision.ACK;
        } catch (UnprocessablePaymentException permanent) {
            decision = Decision.REJECT;
        } catch (RuntimeException transientFailure) {
            // In real systems, use bounded retry + backoff/parking;
            // avoid tight infinite requeue loops.
            decision = Decision.REQUEUE;
        }

        // Exactly ONE settlement path, on the delivery's receiving channel.
        switch (decision) {
            case ACK -> channel.basicAck(tag, false);
            case REJECT -> channel.basicNack(tag, false, false);
            case REQUEUE -> channel.basicNack(tag, false, true);
        }
    }

    private enum Decision { ACK, REJECT, REQUEUE }
}
```

`UnprocessablePaymentException` is a project-defined business exception classifying permanent failures. All settlements here use `multiple=false` and **never add another `basicAck` inside `finally`**.

**Limitations to understand:**

- An `IOException` while sending ACK/NACK **does not guarantee the broker never received the frame**. Never catch it and send `basicNack(tag, ...)` on another channel.
- `REQUEUE` here demonstrates the API. For prolonged DB outages, `requeue=true` can spin a hot redelivery loop; use bounded retries, DLQ/retry queues/quarantine, and backoff in production.
- `PaymentProjectionService.applyIdempotently` must commit its DB transaction before being treated as done. Inbox markers belong in the same transaction as side effects.
- If an event triggers external APIs outside the DB, an inbox marker alone is not enough: use a transactional outbox/downstream idempotency key or reconciliation.
- The AUTO and MANUAL listeners represent **two mutually exclusive alternatives**; do not subscribe both to the same work queue in one fixture assuming only one receives everything.

### 7.4. Overriding Mode via Annotation

Spring AMQP supports the `ackMode` attribute on `@RabbitListener`, e.g.:

```java
@RabbitListener(
    id = "payments.manual.override",
    queues = "payments.manual.q",
    ackMode = "MANUAL"
)
public void manualOne(
    String body,
    Channel channel,
    @Header(AmqpHeaders.DELIVERY_TAG) long tag
) throws IOException {
    service.process(body);
    channel.basicAck(tag, false);
}
```

This is a **fragment** requiring imports for `com.rabbitmq.client.Channel`, `org.springframework.messaging.handler.annotation.Header`, and `org.springframework.amqp.support.AmqpHeaders` alongside real beans/services. The listener attribute can **override the factory's ACK mode**. When debugging, check both the factory and the annotation—never assume `AUTO` just from reading `application.yml`.

## 8. Async Listeners, `CompletableFuture`, `Mono`, and Kotlin `suspend`

With `@RabbitListener` returning `CompletableFuture<?>`, `Mono<?>`, or Kotlin `suspend` (Spring AMQP 3.0.5+), a listener can finish **after the method returns**. Spring AMQP handles ACK/NACK upon async result completion, provided the right mode and version are used.

Per documentation, the container requires `AcknowledgeMode.MANUAL` so it **does not ACK prematurely**; starting in Spring AMQP 2.2.21/2.3.13/2.4.1+, the mode may switch to MANUAL automatically when an async return type is detected. Even so, **configure explicitly and test** rather than guessing adapter behavior.

### 8.1. Async Return Pattern Where Spring Manages ACK

```java
import java.util.concurrent.CompletableFuture;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class AsyncPaymentListener {
    private final AsyncPaymentProcessor processor;

    AsyncPaymentListener(AsyncPaymentProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
        queues = "payments.async.q",
        ackMode = "MANUAL"
    )
    public CompletableFuture<Void> handle(String eventJson) {
        // Future completes SUCCESS only after business work succeeds.
        return processor.processAsyncAndCommit(eventJson);
    }
}
```

Here, `AsyncPaymentProcessor` is a project-implemented service. Under this **async return contract**, the Spring adapter/container performs ACK/NACK on completion; **do not** also call `basicAck` manually in a continuation.

**Anti-pattern:** Returning `CompletableFuture.completedFuture(null)` immediately after enqueuing a background task; the container sees a completed future and ACKs early before side effects finish. The future must represent the **actual outcome** of the transaction/processing.

### 8.2. Errors Thrown Before Returning the Future

If the listener throws before creating an async result object, follow Spring AMQP's error handling for async return types, and on affected versions return an exceptionally completed future rather than exiting in a way not managed by the adapter. Configure error handlers/requeue policies explicitly and test failures both before and after future creation. On failed completion, requeue vs reject depends on exception type and `defaultRequeueRejected`.

### 8.3. Why Not Hold a Raw `Channel` in Long-Running Callbacks?

If you capture `Channel` and `deliveryTag` in a callback executing after a timeout/reconnect, that channel may already be closed; the stale callback no longer owns settlement for any redelivery. Java client channels also must not undergo concurrent protocol calls from multiple threads without synchronization. For async work, let the **listener adapter** settle on future completion; if managing manually, enforce strict ownership/lifecycle and test network drops.

### 8.4. Spring Retry Complicates Ownership

With **stateless** retry on listener containers, a single broker delivery can invoke the handler multiple times. Only **one final settlement** should send ACK/NACK/REJECT. Never let both a recovery handler and the listener ACK, and never send ACKs inside each retry attempt while the retry interceptor may still re-invoke the listener.

## 9. Transactions, Batching, Prefetch, and Timeouts

### 9.1. `channelTransacted` Does Not Fix Unknown Tags

When Spring AMQP uses transactional channels (`channelTransacted=true`), the broker requires `tx.commit` alongside acknowledgements to commit the AMQP transaction. However, **the delivery tag must still be valid when ACK/NACK is sent**; RabbitMQ can close the channel for an unknown tag before `tx.commit`.

Never enable `channelTransacted=true` hoping to "make ACKs safer" without understanding DB transaction synchronization, commit ordering, and throughput costs. It is different from publisher confirms. Spring's `RabbitTransactionManager` or best-efforts 1PC **does not create a distributed XA atomic transaction** between RabbitMQ and PostgreSQL.

### 9.2. Batching Widens Failure Scope If Misused

- `SimpleMessageListenerContainer.batchSize` affects how many messages are processed/ACKed per batch or transaction in supported modes.
- `DirectMessageListenerContainer.messagesPerAck` batches ACKs by count or time window where supported.
- Manual `basicAck(tag, true)` in app code is **not the same** as container-managed batching.
- Batch ACKs reduce protocol frames but widen the **redelivery window on channel closure**, and risk premature ACKs if your app has not verified every delivery in the range completed.

While diagnosing unknown tags, temporarily isolate a test queue with `prefetch=1`, no batching, and `multiple=false`. This is a debugging configuration, not necessarily optimal production throughput tuning.

### 9.3. Consumer Ack Timeout Is a Different 406 Error

RabbitMQ enforces a **consumer delivery acknowledgement timeout**: if a consumer holds a delivery unacked too long, the broker can close the channel with `PRECONDITION_FAILED` citing acknowledgement timeout. That may requeue outstanding deliveries, yet the **reply-text is not `unknown delivery tag`**.

If timeouts occur:

1. Measure handler p95/p99, DB locks, downstream HTTP latency, and thread starvation.
2. Inspect `prefetch`, batch durations, transaction timeouts, and consumer scheduling.
3. Shorten delivery hold times or split long jobs using checkpoints/outboxes.
4. Adjust broker acknowledgement timeouts only per SLA after real measurements.

Raising timeouts never fixes **double ACKs**; conversely, changing ACK modes never fixes a consumer hung too long without ACKing.

## 10. Data Consequences When a Channel Closes

When a channel with outstanding unacked deliveries closes, RabbitMQ **can automatically requeue** those deliveries for redelivery. That is a recovery mechanism, not proof messages moved to a DLQ. Deliveries **already ACKed by the broker** will not be requeued as unacked by that same channel closure.

```mermaid
sequenceDiagram
    participant MQ as RabbitMQ
    participant C as Consumer / Channel A
    participant DB as PostgreSQL
    MQ->>C: Deliver E200 tag=9
    C->>DB: COMMIT E200
    DB-->>C: Success
    Note over C,MQ: ACK has not reached broker yet
    C--xMQ: Channel A closes (406 / network)
    MQ-->>MQ: Requeue outstanding E200
    MQ->>C: Redeliver E200 on Channel B tag=1
    C->>DB: Check inbox(eventId=E200)
    DB-->>C: Already processed; skip side effect
    C->>MQ: ACK tag=1 on Channel B
```

In a **double ACK**, the first ACK may already have been processed by the broker before the second ACK triggered 406. That delivery need not redeliver; **other** unacked deliveries remaining on the same channel are the ones requeued. Therefore:

- Do not claim "unknown delivery tag definitely causes the just-processed message to redeliver."
- Do not claim "channel close definitely loses messages."
- Inspect ACK/close ordering and actual outstanding unacked counts.

### 10.1. Idempotent Consumers Are Mandatory

Database handling example:

```sql
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE payment_projection (
    payment_id UUID PRIMARY KEY,
    applied_count INTEGER NOT NULL DEFAULT 0
);
```

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PaymentProjectionService {
    private final JdbcTemplate jdbc;

    public PaymentProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(UUID eventId, UUID paymentId) {
        int inserted = jdbc.update(
            """
            INSERT INTO consumer_inbox(consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT DO NOTHING
            """,
            "payment-projection", eventId
        );
        if (inserted == 0) {
            return; // Another delivery/retry already committed this event.
        }

        jdbc.update(
            """
            INSERT INTO payment_projection(payment_id, applied_count)
            VALUES (?, 1)
            ON CONFLICT (payment_id)
            DO UPDATE SET applied_count =
                payment_projection.applied_count + 1
            """,
            paymentId
        );
    }
}
```

The inbox marker and business mutation share the **same DB transaction**. If the DB commits and the channel closes before ACK, redelivery checks **eventId**, skips the mutation, and ACKs the new delivery. Never use `deliveryTag` as a deduplication key since it changes across channels.

If processing also sends emails, HTTP calls, or external payments, a unique DB inbox row **is not enough**: use a transactional outbox, downstream idempotency keys, or reconciliation. Proper ACKing settles broker delivery—it does not make distributed side effects exactly-once.

## 11. Reading Logs and Identifying the Culprit

### 11.1. Log Patterns to Correlate

```text
RabbitMQ server log:
  operation basic.ack caused a channel exception
  precondition_failed: unknown delivery tag 17

Spring/Java client:
  ShutdownSignalException ... reply-code=406
  reply-text=PRECONDITION_FAILED - unknown delivery tag 17

Spring listener:
  Consumer failed / channel shutdown / retrying declaration
  Listener container consumer restarted
```

**Remember:** Server logs reveal the exact **protocol operation** that failed and the reply text; Spring stack traces sometimes show only where code noticed the shutdown. Correlate them by timestamp, connection name, channel number, queue, listener ID, and tag over a brief window before the error.

### 11.2. Which Fields Should You Log?

| Field | Why needed? | Notes |
|---|---|---|
| `listenerId` / container type | Identifies which SMLC/DMLC owns the channel | Assign stable IDs to `@RabbitListener` |
| `queue` / `consumerTag` | Identifies subscription and delivery source | Consumer tag is **not** delivery tag |
| `connectionName` / host/vhost | Matches broker logs to app instances | Spring `ConnectionNameStrategy` distinguishes pods |
| `channelNumber` / channel identity | Separates Channel A tag=17 from B tag=17 | Tag sequences are **not** app-wide unique |
| `deliveryTag` / `redelivered` | Tracks one delivery's lifecycle | Never use as an idempotency key |
| `eventId` / `messageId` | Links deliveries of the same event | Never use directly as a Prometheus label |
| `ackMode` / `multiple` / `settlementType` | Catches double ACKs or bad batch ACKs | Log right before calling ACK/NACK |
| `shutdown.replyCode` / `replyText` | Separates 406 unknown tag, inequivalent arg, timeout, 404/403 | Redact sensitive data |

Never log raw bodies with PII, passwords, tokens, or payment details. Put `eventId` in structured logs/traces while keeping metric label cardinality low.

### 11.3. Pre-Settlement Logging Example

```java
// Fragment inside a MANUAL listener; ch is the EXACT channel that received the message.
long tag = raw.getMessageProperties().getDeliveryTag();
log.debug(
    "rabbit.delivery.settle action=ACK eventId={} channel={} tag={} " +
    "multiple=false redelivered={}",
    eventId,
    ch.getChannelNumber(),
    tag,
    raw.getMessageProperties().isRedelivered()
);
ch.basicAck(tag, false);
```

This fragment assumes `raw`, `ch`, `eventId`, and `log` are already in scope. **Do not move ACKing into a separate logging filter/interceptor** when adding logs; keep observability alongside the single settlement owner.

### 11.4. Spring Container Consumer Failure Events

Spring AMQP publishes `ListenerContainerConsumerFailedEvent` when a consumer fails. You can capture it:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.listener.ListenerContainerConsumerFailedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class ConsumerFailureObserver {
    private static final Logger log =
        LoggerFactory.getLogger(ConsumerFailureObserver.class);

    @EventListener
    public void onFailure(ListenerContainerConsumerFailedEvent event) {
        log.warn(
            "rabbit.consumer.failure reason={} fatal={}",
            event.getReason(), event.isFatal(), event.getThrowable()
        );
    }
}
```

One event may fire for **multiple consumers** during a shared connection outage; do not assume every event maps to one failed **message**. For accurate alerting, combine reply codes/channel shutdown reasons with broker metrics and suppress alert storms during planned node restarts.

## 12. Broker-Side RabbitMQ Diagnostic Commands

Run in an appropriately authorized admin environment, preferring an isolated broker/test vhost:

```bash
# Inspect connections, users, vhosts, and active channel counts.
rabbitmqctl list_connections name user vhost channels

# Inspect currently open channels (a 406 channel is usually already gone).
rabbitmqctl list_channels

# Inspect ready/unacked counts per queue in a vhost.
rabbitmqctl list_queues -p /orders \
  name messages_ready messages_unacknowledged consumers

# Inspect consumers and consumer tags.
rabbitmqctl list_consumers -p /orders
```

RabbitMQ Management UI/HTTP API and the Prometheus plugin show connection/channel counts, unacked counts, redeliveries, and consumer registrations. Exact `rabbitmqctl` syntax/columns depend on broker version; run `rabbitmqctl help list_channels` or consult version docs for supported fields.

**Snapshot limitation:** A channel closed by 406 usually disappears before you run `list_channels`. Its absence **does not prove it never existed**. To reconstruct history, rely on broker logs, client shutdown listeners, traces, and error timestamps.

### 12.1. Do Not Confuse Counts with Causes

- `messages_unacknowledged` dropping after channel closure may simply mean messages were **requeued** back to `ready`.
- `messages_ready` climbing does not prove every message is a duplicate; it may simply be backlog.
- `redelivered` rising proves the broker redelivered; it is **not** proof the DB previously committed.
- Consumer counts looking normal seconds later does not rule out a channel-close storm: containers may be continuously reopening channels.
- DLQ growth can result from reject/requeue policies or quorum delivery limits; channel closures do not automatically dead-letter messages.

## 13. Step-by-Step Diagnostic Runbook

```mermaid
flowchart TD
    A["Log: Channel closed / 406"]
    B{"Does reply-text say 'unknown delivery tag'?"}
    C["No: classify 404/403/405/other 406, timeout..."]
    D["Yes: identify listenerId + channel number + deliveryTag"]
    E{"ACK mode?"}
    F["AUTO: look for manual basicAck/basicNack and @Async fire-and-forget"]
    G["MANUAL: look for double settlement, channel mismatch, multiple flag"]
    H["NONE: manual consumer ACK is forbidden"]
    I["Correlate broker/client timeline and shutdown reason"]
    J["Check unacked redelivery, DB idempotency, DLQ"]
    K["Fix ownership, test repro, and verify recovery"]
    A --> B
    B -->|No| C
    B -->|Yes| D --> E
    E -->|AUTO| F --> I
    E -->|MANUAL| G --> I
    E -->|NONE| H --> I
    I --> J --> K
```

### Step 1 — Isolate the Blast Radius

Confirm whether this affects **one channel** or an entire connection/broker node. Check consumer count, redelivery rate, queue ready/unacked, and DB transaction errors. If a channel-close storm impacts stability, throttle traffic or perform a controlled rollout/rollback once event compatibility is verified; **never delete queues** just to clear errors.

### Step 2 — Capture the Exact Shutdown Reason

Find the server/client `reply-code=406` and `reply-text`. Record exact channel number, connection name, and timestamp; distinguish unknown tag from delivery ack timeout and inequivalent queue arguments. Never classify solely from a bare `AlreadyClosedException` line.

### Step 3 — Identify ACK Ownership

Check `spring.rabbitmq.listener.simple.acknowledge-mode` / `direct.acknowledge-mode`, `SimpleRabbitListenerContainerFactory` / `DirectRabbitListenerContainerFactory` beans, and `@RabbitListener(ackMode=...)`. Search for every call to `basicAck`, `basicNack`, and `basicReject`, especially inside callbacks, `finally` blocks, retry advice, and async continuations.

### Step 4 — Locate Double Settlement or Wrong Channel

Compare pre-ACK/NACK logs by `channelNumber + tag + eventId`. Check whether `multiple=true` settled older tags still awaiting settlement elsewhere. Verify whether code holds `Channel` across reconnects or calls `RabbitTemplate.execute()` to ACK.

### Step 5 — Assess Data Impact

Identify which messages committed to the DB without broker ACK, whether they redelivered, and whether duplicate side effects occurred. Inspect DLQs if policy may have dead-lettered messages. Replay only after verifying the source of truth and idempotency.

### Step 6 — Fix, Test, and Deploy Safely

Enforce one settlement owner: Spring `AUTO` or app `MANUAL`. Add unit/integration tests for double ACK, cross-channel, `multiple`, connection drops, and DB-commit-before-ACK; monitor channel close rates, redeliveries, and business outcomes after deployment.

## 14. Reproducing the Error on a Test Broker

**Never run ACK-breaking scenarios against production queues.** Use RabbitMQ Testcontainers or a disposable vhost/queue, dummy payloads, and a single controlled consumer.

### 14.1. JUnit/Testcontainers Dependencies

```xml
<!-- Spring Boot 3.x BOM manages compatible versions. -->
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>rabbitmq</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.awaitility</groupId>
        <artifactId>awaitility</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

With Testcontainers 2.x, artifact group/module names may change; the dependencies above reflect common Boot 3.x / Testcontainers 1.x usage. Stick to your BOM and actual API versions without mixing major versions.

### 14.2. JUnit 5: Real Double ACK Causing 406

The test below uses the **RabbitMQ Java client directly** to reproduce the exact protocol behavior. No Spring listener is needed to trigger the error; the goal is to verify broker behavior.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.ShutdownSignalException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class UnknownTagProtocolTest {

    @Container
    static final RabbitMQContainer BROKER =
        new RabbitMQContainer("rabbitmq:4.1-management");

    @Test
    void doubleAckClosesOnlyItsChannel() throws Exception {
        ConnectionFactory client = new ConnectionFactory();
        client.setHost(BROKER.getHost());
        client.setPort(BROKER.getAmqpPort());
        // Default test container credentials are for isolated test environments only.

        try (Connection connection = client.newConnection()) {
            String queue = "ack-test-" + UUID.randomUUID();

            Channel channel = connection.createChannel();
            channel.queueDeclare(queue, false, false, false, null);
            channel.basicPublish("", queue, null,
                "event-1".getBytes(StandardCharsets.UTF_8));

            GetResponse delivery = channel.basicGet(queue, false);
            assertThat(delivery).isNotNull();
            long tag = delivery.getEnvelope().getDeliveryTag();

            channel.basicAck(tag, false); // Valid.
            channel.basicAck(tag, false); // Same tag already ACKed -> 406.

            // channel.close arrives asynchronously from the broker.
            await().atMost(Duration.ofSeconds(10))
                .until(() -> !channel.isOpen());

            ShutdownSignalException shutdown = channel.getCloseReason();
            assertThat(shutdown).isNotNull();
            assertThat(shutdown.getReason())
                .isInstanceOf(AMQP.Channel.Close.class);
            AMQP.Channel.Close reason =
                (AMQP.Channel.Close) shutdown.getReason();
            assertThat(reason.getReplyCode()).isEqualTo(406);
            assertThat(reason.getReplyText())
                .contains("unknown delivery tag");

            // Parent connection remains usable; open a fresh channel.
            assertThat(connection.isOpen()).isTrue();
            try (Channel cleanup = connection.createChannel()) {
                cleanup.queueDelete(queue);
            }
        }
    }
}
```

**What this test proves:** Calling `basicAck` twice on the same tag and channel causes the broker to send `406 channel.close` while the parent connection can remain open. It **does not** prove all unacked messages on the channel always redeliver, since the first-ACKed message was already settled by the broker.

Depending on network/scheduling, the second ACK call may fail client-side because the channel already closed; always inspect the shutdown reason rather than relying on which line threw immediately. For deterministic frame ordering assertions, add explicit synchronization/tracing in the test fixture instead of `Thread.sleep`.

### 14.3. Reproduce Wrong Channel

In an **isolated test**, keep one outstanding delivery on channel A, create a fresh channel B that never received deliveries, and send an ACK with the same tag number:

```java
// Fragment in a test with Connection and pre-created queue.
Channel inbound = connection.createChannel();
Channel wrong = connection.createChannel();
GetResponse msg = inbound.basicGet(queue, false);
long tagFromA = msg.getEnvelope().getDeliveryTag();

wrong.basicAck(tagFromA, false); // WRONG: tag belongs to inbound.
await().atMost(Duration.ofSeconds(10))
    .until(() -> !wrong.isOpen());

AMQP.Channel.Close reason =
    (AMQP.Channel.Close) wrong.getCloseReason().getReason();
assertThat(reason.getReplyCode()).isEqualTo(406);

// Only inbound, if still open, can settle tagFromA.
inbound.basicAck(tagFromA, false);
```

This is a fragment, not a complete test class; reuse connection and queue setup from `UnknownTagProtocolTest`. Never use a channel B that previously received deliveries for this test: if that tag number happens to exist on B, the ACK could settle a completely different message and skew results.

### 14.4. Reproduce Mixing `AUTO` and `MANUAL`

Create a test listener with `ackMode="AUTO"` that calls `channel.basicAck` before returning:

```java
// ANTI-PATTERN for an isolated vhost/queue integration test.
@RabbitListener(
    id = "bad-auto-listener",
    queues = "ack.auto.test.q",
    ackMode = "AUTO"
)
public void mixedAckMode(
    Message message, Channel channel
) throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();
    channel.basicAck(tag, false); // Application ACK.
    // Normal return -> AUTO container may ACK a second time.
}
```

Integration tests should assert `unknown delivery tag` in broker/client logs and container recovery, not that `mixedAckMode()` itself throws synchronously. After reproducing, **replace with an AUTO listener that never calls `basicAck`** or switch to a MANUAL factory with one settlement owner; never keep this anti-pattern in production.

### 14.5. Reproduce Out-of-Order `multiple=true`

On a test channel holding at least two outstanding tags:

```java
// Test only; both a and b were received on the same channel.
long tagA = first.getEnvelope().getDeliveryTag();
long tagB = second.getEnvelope().getDeliveryTag();
channel.basicAck(tagB, true);   // Already ACKed both A and B.
channel.basicAck(tagA, false); // WRONG: tagA was already ACKed.
```

Expect the channel to close with `406 unknown delivery tag tagA`. Assert `replyText` rather than merely catching `ShutdownSignalException`, because `406` has multiple distinct causes.

## 15. Regression Test Suite Protecting Fixed Code

### 15.1. Minimum Test Matrix

| Test | Setup | Key assertion |
|---|---|---|
| **T1 — AUTO success** | AUTO listener processes one event | Container ACKs; no 406 on channel |
| **T2 — AUTO exception** | Handler throws with DLX/DLQ configured | Container rejects/retries per policy; no self-ACK |
| **T3 — MANUAL success** | MANUAL handler calls `basicAck(tag,false)` once | Message settled; channel stays open |
| **T4 — MANUAL reject** | Validation error, `basicNack(tag,false,false)` | Message goes to DLQ if routed; no hot requeue |
| **T5 — Double ACK** | ACK same tag twice on test channel | Broker `406 unknown delivery tag` |
| **T6 — Wrong channel** | ACK channel A's tag on channel B | Only B hits `406`; A settles tag cleanly if open |
| **T7 — Multiple ACK overlap** | Group ACK then re-ACK an already settled tag | `406`; fix removes double settlement |
| **T8 — NONE mode** | Consumer uses autoAck and attempts manual ACK in test | No outstanding tag; protocol error occurs |
| **T9 — Async success** | `CompletableFuture` succeeds after DB commit | Container async-ACKs once; no manual ACK |
| **T10 — Async failure** | Future completes exceptionally | NACK/requeue/reject matches policy and version |
| **T11 — Connection loss** | Drop channel/connection while unacked | Redelivery uses new tag; never reuse old tag |
| **T12 — Post-commit/pre-ACK** | Commit DB then drop connection | Inbox blocks duplicate side effect; consumer recovers |
| **T13 — Prefetch/concurrency** | Multiple deliveries across multiple channels | No cross-channel ACKs; no global tag assumptions |
| **T14 — Consumer ack timeout** | Handler holds unacked past test broker limit | `406` occurs, yet **not unknown delivery tag** |
| **T15 — Queue mismatch** | Redeclare queue with mismatched args | `406 inequivalent arg`, distinct from ACK errors |
| **T16 — Broker restart** | Restart test broker preserving durable queue | Client reconnects, `eventId` idempotent, no stale-tag ACK |

**Never run fault tests in production**; they close channels, trigger mass requeues, and risk duplicate side effects without idempotency. Use Testcontainers with disposable queues/vhosts or prepared staging environments.

### 15.2. Waiting for Async Outcomes with Awaitility

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;
import java.time.Duration;

// Example in a JUnit test: do not assert immediately after sending the bad ACK frame.
await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(channel.isOpen()).isFalse()
    );
assertThat(channel.getCloseReason()).isNotNull();
```

Avoid `Thread.sleep(100)` or assuming `channel.close` arrives synchronously. To avoid false passes, assert **reply code + reply text**, not just `isOpen=false`, since a channel can close for other reasons.

### 15.3. Testing Idempotency After Redelivery

For an end-to-end check:

1. Producer sends event `E500` with a fixed `eventId`.
2. MANUAL consumer (or AUTO with a fault hook) writes DB state + inbox marker and commits.
3. Drop the channel **before the broker receives the ACK** via a test-environment fault hook.
4. Spring container recovers and RabbitMQ redelivers E500 with a **new `deliveryTag`**.
5. Consumer checks `consumer_inbox(E500)`, skips repeating the side effect, and ACKs the new delivery.
6. Assert the database mutation occurred exactly once and the consumer continues processing `E501`.

Place the fault hook **after the DB transaction commits/returns**, before container ACK. Simply throwing an exception from the listener when `defaultRequeueRejected=false` sends the message to the DLQ instead of redelivering due to a lost ACK—that is a **different scenario**.

## 16. Fixing the Bug Systematically

### 16.1. Code Review Checklist

- [ ] Verified real mode: `AUTO`, `MANUAL`, `NONE`, annotation overrides, factory, and container type.
- [ ] For `AUTO`: listener **never** calls `basicAck/basicNack/basicReject` manually.
- [ ] For `MANUAL`: each delivery has one owner, one settlement decision, no fallback ACK in `finally`.
- [ ] The `Channel` used to ACK is the exact channel provided for **that delivery**.
- [ ] `deliveryTag` is never persisted across reconnects or passed to another channel.
- [ ] Using `multiple=false` when processing messages independently.
- [ ] Batching/async completion never ACKs the same delivery from two layers.
- [ ] No background callbacks retain channels past container shutdown.
- [ ] DB transaction commits before ACK; duplicates handled via `eventId`/inbox.
- [ ] Schema/DB/network errors classified with bounded retries and tested DLQ routing.
- [ ] Logs capture channel ID + tag + listener ID + `eventId`, without secrets in metrics.
- [ ] Integration tests cover double ACK, wrong channel, reconnect, and redelivery.

### 16.2. Do Not Apply Bad Workarounds

| "Quick fix" | Why you must avoid it |
|---|---|
| Increasing `prefetch` or `concurrency` indefinitely | Does not fix settlement ownership; may increase unacked/requeues |
| Disabling broker error logging | Hides symptoms while channels keep closing |
| Catching `AlreadyClosedException` and ignoring all errors | Masks uncertain business outcomes |
| Adding a fallback `basicAck` in `finally` | Causes double ACKs |
| Opening a new channel on ACK failure to ACK the old tag | Tags are valid only on the original channel |
| Always using `multiple=true` to save ACK frames | Can ACK other deliveries prematurely or cause 406 |
| Switching to `NONE` to avoid handling ACKs | Broker settles before business logic completes; weakens safety |
| Deleting queues with unacked/ready to "reset" | Risks losing business data |
| Calling `basicNack(requeue=true)` in a loop | Causes hot requeue storms, high CPU/network, breaks ordering, doesn't fix 406 |
| Blaming a "RabbitMQ bug" just because you see `406` | Protocol exceptions normally indicate invalid client operations |

## 17. Case Study: `AUTO` Listener with Hidden Manual ACK in a Helper

### 17.1. Symptom

A release adds `AcknowledgementHelper.ack(message, channel)` inside a service "to make sure messages aren't lost." The listener still runs with default `AUTO`:

```java
@RabbitListener(id = "payments-v2", queues = "payments.confirmed.q")
public void consume(Message msg, Channel channel) throws IOException {
    projection.applyIdempotently(msg);
    acknowledgementHelper.ack(msg, channel);
    // Return -> Spring AUTO ACKs the exact same delivery again.
}
```

In quick tests, the handler logs "processed" while consumers occasionally restart. The broker logs:

```text
channel.close reply-code=406
PRECONDITION_FAILED - unknown delivery tag 72
```

### 17.2. Analysis

1. `@RabbitListener` has no `ackMode` override; the factory defaults to `AUTO`.
2. The helper calls `basicAck(72,false)`, so the broker removes the delivery from its outstanding list.
3. The handler returns normally; the `AUTO` container sends an ACK for tag 72 a second time.
4. RabbitMQ returns `406 unknown delivery tag 72` and closes the **channel**.
5. Any other unacked deliveries on that channel (if present) may be requeued; after recovery, the same business event may be processed again.

**Least-invasive fix:** Remove the helper ACK and let the `AUTO` container manage settlement. Keep the projection transaction and inbox idempotency. If `MANUAL` is genuinely required (explicit ACK after a long pipeline, group rejections), switch the listener/factory to `MANUAL` and ensure no container/async layer also ACKs the same delivery.

### 17.3. Evidence Required Before Closing the Incident

- Broker/client logs show zero `406 unknown delivery tag` after deployment.
- Channel create/close rates drop back to baseline; listener registry stays stable.
- Queue ready/unacked and redelivery rates stop spiking abnormally.
- Consumer DB shows zero duplicate side effects thanks to inbox/`eventId`.
- Publisher confirms/returns remain healthy (separate from consumer ACK).
- Integration tests verify `AUTO`, `MANUAL`, and the lost-ACK window.

### 17.4. Self-Check Questions

1. Why is delivery tag 72 no longer valid after the helper ACKed it?
2. Does the broker close just the channel or the entire connection on this error?
3. Why can the handler return normally while the channel-close log appears afterward?
4. Which messages can redeliver when the channel closes: already-ACKed ones or unacked ones?
5. Does setting `multiple=true` in the ACK helper make it safer?
6. What trade-off comes with switching to `ackMode="NONE"` to avoid the error?
7. If the DB commits yet the ACK fails to reach the broker, what mechanism protects against duplicate side effects?
8. If two consumers receive tag=72 on two channels, can the tag serve as `eventId`?

## 18. Summary and References

`PRECONDITION_FAILED - unknown delivery tag` is a **settlement protocol error**: RabbitMQ cannot find a valid outstanding tag on the **channel receiving the ACK/NACK/REJECT**, so it closes that channel. Common causes are double ACKs, ACKing on another channel, reusing tags after reconnect, misusing `multiple=true`, or mixing Spring `AUTO` and `MANUAL`. It is **distinct** from `406` errors caused by timeouts or incompatible queue declarations.

One simple yet vital prevention rule: **one delivery -> one ACK owner -> one settlement decision -> right channel -> right lifecycle**. With `AUTO`, let the container handle it; with `MANUAL`, settle exactly once and use `multiple=false` for per-message processing. Because channel closures can requeue unacked deliveries, build idempotent consumers, keep `eventId` stable, monitor redeliveries, and test the **DB-commit-before-ACK** window. Diagnose from **reply code/reply text + channel identity + ACK timeline**, never from a generic exception class name alone.

**Official Documentation Sources:**

- RabbitMQ — Consumer Acknowledgements, Double Acking, Unknown Tags: https://www.rabbitmq.com/docs/confirms
- RabbitMQ — Channels, Protocol Exceptions and Error Handling: https://www.rabbitmq.com/docs/channels
- RabbitMQ — AMQP 0-9-1 Compatibility and Conformance: https://www.rabbitmq.com/docs/specification
- RabbitMQ — Consumers, Delivery Acknowledgement Timeout: https://www.rabbitmq.com/docs/consumers
- Spring AMQP — Message Listener Container Configuration (`AcknowledgeMode`, batching, prefetch): https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html
- Spring AMQP — Annotation-driven Listener Endpoints and `ackMode`: https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html
- Spring AMQP — Asynchronous `@RabbitListener` Return Types: https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html
- Spring AMQP — Consumer Events: https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/consumer-events.html
- Spring AMQP — Choosing a Listener Container: https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html
- Spring AMQP — Resilience, Error Handling and Retry: https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html
- Spring AMQP — Transactions and AMQP Channel Transactions: https://docs.spring.io/spring-amqp/reference/amqp/transactions.html
- Testcontainers — RabbitMQ Module: https://java.testcontainers.org/modules/rabbitmq/

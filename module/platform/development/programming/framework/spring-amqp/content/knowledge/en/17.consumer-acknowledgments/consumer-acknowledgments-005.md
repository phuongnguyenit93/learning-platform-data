# Delivery Tags Are Meaningful Only Within Their Receiving Channel

A Spring AMQP consumer receives a message and calls `channel.basicAck(deliveryTag, false)`. If `deliveryTag = 7`, what does the number 7 identify? Can you take 7 from one listener and ACK it on a different channel? When a listener loses connection and opens a new channel, can you reuse the old delivery tag?

**Short answer:** in RabbitMQ AMQP 0-9-1, a **delivery tag is a delivery identifier scoped strictly to the exact AMQP channel that received that delivery**. The broker does not use delivery tags as global IDs for a message, queue, TCP connection, or business event. When manually acknowledging, you must use the **exact receiving channel** and the **exact delivery tag of that delivery**.

This lesson belongs to the **Consumer Acknowledgments** chapter in the **SPRING_AMQP** module. We will use `RabbitTemplate` to publish messages through an exchange, queue, and binding; use `@RabbitListener` alongside `Channel` to receive and ACK/NACK; and analyze bugs caused by wrong tags/channels, retries, dead-lettering, transactions, and observability. The central theme throughout is the **scope and lifecycle of a delivery tag**, not merely memorizing the signature of `basicAck`.

After this lesson, you will be able to:

1. Explain why two different channels can both have delivery tag `1` without colliding on the same delivery.
2. Distinguish a delivery tag from `messageId`, `correlationId`, `CorrelationData.id`, and publisher confirm sequence numbers.
3. Use `basicAck`, `basicNack`, and `basicReject` on the right channel, with the right `multiple` scope, and at the right time.
4. Understand what happens when ACKing on the wrong channel, ACKing twice, or ACKing a tag from a closed channel.
5. Configure `@RabbitListener(ackMode = "MANUAL")`, extract the channel and delivery tag properly, and avoid closing container-owned channels.
6. Design handling for multiple consumers, multiple threads, prefetch, reconnects, and redeliveries.
7. Combine consumer acknowledgments with retries, DLQs, idempotency, transactions, and monitoring to reduce risk of lost or duplicated messages.

## 1. Why do delivery tags exist?

RabbitMQ delivers a message to a consumer via the AMQP `basic.deliver` command. Each delivery includes metadata—among it a **delivery tag** so the consumer can report back to the broker:

- "I have finished processing this delivery" — `basic.ack`.
- "I could not process this delivery yet" — `basic.nack`.
- "I reject this delivery" — `basic.reject`.

The broker uses acknowledgments to track deliveries currently in the **unacknowledged** state (delivered but not yet confirmed by the consumer) under manual consumer acknowledgment mode.

A single message in a queue can be delivered multiple times—for instance, if a consumer dies before ACKing. **Each redelivery can carry a different delivery tag**, because a delivery tag belongs to **a delivery on a channel**, not permanently to the message.

### 1.1. Delivery tags are channel-scoped

Within a channel, the delivery tag is a monotonically increasing positive integer assigned by the broker for deliveries on that channel. Two channels maintain separate tag spaces, so the same number can appear on both:

```text
Connection to RabbitMQ
│
├── Channel A
│   ├── deliveryTag = 1  → message evt-100
│   ├── deliveryTag = 2  → message evt-102
│   └── deliveryTag = 3  → message evt-104
│
└── Channel B
    ├── deliveryTag = 1  → message evt-101
    ├── deliveryTag = 2  → message evt-103
    └── deliveryTag = 3  → message evt-105

A: basicAck(2, false)  → acknowledges delivery #2 on A (evt-102)
B: basicAck(2, false)  → acknowledges delivery #2 on B (evt-103)
```

Those two `basicAck(2, false)` calls are **not interchangeable**. Passing the wrong channel means the application no longer settles the original delivery.

### 1.2. Tag space is not queue space

A queue can have multiple competing consumers. Those consumers may use separate channels while reading from the exact same queue. In that case:

- Consumer A on channel A receives one message with tag `1`.
- Consumer B on channel B receives a different message with tag `1`.
- Both messages came from `orders.created.q`.
- Each consumer ACKs on its own channel.

Therefore, **you cannot identify a message from `queueName + deliveryTag` alone** without knowing the associated channel and lifecycle context. Even `channelNumber` is not a permanent global ID: channel numbers can be reused across connections and after reconnects.

```mermaid
flowchart LR
    Q[("orders.created.q")] -->|"evt-100"| A["Consumer A<br/>Channel A<br/>tag=1"]
    Q -->|"evt-101"| B["Consumer B<br/>Channel B<br/>tag=1"]
    A -->|"basicAck(1,false)<br/>on A"| RA["Broker confirms<br/>evt-100"]
    B -->|"basicAck(1,false)<br/>on B"| RB["Broker confirms<br/>evt-101"]
```

### 1.3. A delivery tag is not a message ID

| Property | Created/managed by | Scope | Preserved across redelivery/retry? |
|---|---|---|---|
| **Delivery tag** | RabbitMQ upon sending delivery | **One AMQP channel** | Must not be assumed preserved |
| AMQP `messageId` | Typically set by producer in message properties | Per application contract; travels with message | May stay the same if original message is redelivered |
| AMQP `correlationId` | Producer/application | Often used for request/reply, tracing | Depends on contract |
| `CorrelationData.id` | Spring AMQP on publisher side | Correlates one publish with a publisher confirm | Should be created fresh per publish attempt |
| `eventId` in payload | Business domain | Identity of the business event | **Should stay stable** across retries |
| Publisher confirm sequence number | Broker/client for publisher confirms | Publish channel and confirm mechanism | Distinct from consumer delivery tag |

**Do not store delivery tags in a database as a deduplication key.** They do not survive reconnects, consumer switches, or redeliveries. Use a stable business `eventId` backed by a unique constraint where needed.

## 2. Invariant rule: ACK/NACK on the exact receiving channel

Suppose a consumer receives:

```text
Message:
  eventId        = evt-100
  deliveryTag    = 7
  receivedOn     = Channel A
```

The valid acknowledgment for that delivery is:

```java
channelA.basicAck(7L, false);
```

Not:

```java
channelB.basicAck(7L, false); // WRONG: tag 7 belongs to channel A
```

### 2.1. What happens if you use channel B?

There are **two dangerous outcomes**:

1. **Channel B has no pending ACK for tag 7:** the broker may raise a protocol error `PRECONDITION_FAILED - unknown delivery tag 7` and close **channel B**.
2. **Channel B happens to hold a different delivery with tag 7:** the broker interprets the command as confirming **B's delivery**, causing the application to mistakenly ACK a completely different message. A's delivery remains unacknowledged.

Thus, saying "ACKing on the wrong channel always throws an error" is **false**. It can silently confirm a different delivery if that tag happens to be valid on the wrong channel.

```mermaid
flowchart TD
    S["Delivery evt-100<br/>tag=7, Channel A"] --> D{"ACK using Channel B?"}
    D -->|"B has no outstanding tag=7"| E["unknown delivery tag<br/>PRECONDITION_FAILED<br/>Channel B may close"]
    D -->|"B holds tag=7 for evt-200"| F["Wrongly ACKs evt-200 on B<br/>evt-100 on A remains unacked"]
    D -->|"No: ACK using A"| G["Properly ACKs evt-100"]
```

### 2.2. Which channel does the broker close?

When ACKing an invalid delivery tag, RabbitMQ typically raises a **channel-level exception** such as `PRECONDITION_FAILED - unknown delivery tag` and closes the channel that sent the bad command. By default, the entire TCP connection is not closed. However, a channel error may cause the listener container to recreate the consumer, leading unacknowledged messages to be redelivered.

In logs you may see lines like:

```text
PRECONDITION_FAILED - unknown delivery tag 7
reply-code=406
channel.close
```

These lines are **illustrative patterns**, not guaranteed exact log formatting across all RabbitMQ/Spring AMQP versions.

### 2.3. Tags increment per delivery, not per remaining queue count

Suppose on Channel A:

1. Receive tag 1, tag 2, tag 3.
2. ACK tag 2.
3. Next delivery gets tag 4.

The new tag is 4—it does not revert to 2 just because tag 2 was ACKed. The tag counter identifies **deliveries on that channel**, not current position in the queue.

When the old channel closes and the application opens a **new channel**, the counter on the new channel has its own lifecycle; low numbers like 1 reappear. Never reuse an old channel's tag on a new channel.

## 3. Syntax of ACK, NACK, reject, and the scope of `multiple`

The RabbitMQ Java client exposes:

```java
// Confirm delivery processed successfully.
channel.basicAck(long deliveryTag, boolean multiple);

// Negative response; optionally requeue.
channel.basicNack(
        long deliveryTag,
        boolean multiple,
        boolean requeue);

// Reject a single delivery, no multiple option.
channel.basicReject(long deliveryTag, boolean requeue);
```

Decision table:

| Command | Meaning | What to watch out for |
|---|---|---|
| `basicAck(tag, false)` | ACKs strictly **one delivery** with that tag on the channel | Usually the safest choice for independent processing |
| `basicAck(tag, true)` | ACKs **multiple unacked deliveries** up to that tag on **the same channel** | Can ACK unprocessed messages if misused |
| `basicNack(tag, false, true)` | NACKs one delivery and requests requeue | Can trigger continuous redelivery when errors persist |
| `basicNack(tag, false, false)` | NACKs one delivery, no requeue | Can dead-letter if queue has a valid DLX; otherwise may drop |
| `basicNack(tag, true, false)` | Batch NACKs deliveries on channel, no requeue | Very dangerous unless you intentionally settle the whole range |
| `basicReject(tag, false)` | Rejects one delivery, no requeue | Has no `multiple` parameter |
| `basicReject(tag, true)` | Rejects one delivery and requeues | Unsuitable for infinite retries of poison messages |

**Every command in this table still operates within the calling channel's tag space.** The `multiple` flag never expands scope to another queue, connection, or consumer.

### 3.1. Example where `multiple=true` is valid

Suppose Channel A has unacked deliveries with tags 11, 12, and 13. A **sequential worker** ensures all three succeeded. It can call:

```java
channelA.basicAck(13L, true);
```

This tells the broker to ACK all unacknowledged deliveries with tags **less than or equal to 13** on **Channel A**. It saves a few ACK frames, yet is only safe when the application knows for certain all involved deliveries have completed.

### 3.2. Example where `multiple=true` is wrong

Suppose two tasks run concurrently:

```text
Channel A:
  tag 11 → Task 1 is slow, hasn't committed database yet
  tag 12 → Task 2 committed database

Task 2 calls basicAck(12, true)

Consequence:
  Both tag 11 and tag 12 can be ACKed.
  If Task 1 fails afterward, the broker no longer has delivery tag 11
  to redeliver under normal consumer ACK guarantees.
```

When processing does not guarantee in-order completion, **use `multiple=false` per delivery**. You must also control channel access across threads; never assume ACKing from arbitrary thread-pool workers is safe.

### 3.3. Never ACK the same delivery twice

After ACKing/NACKing a tag, the application must never settle the same delivery again. For example:

```java
// Wrong: double ACK tag 10.
channel.basicAck(10L, false);
channel.basicAck(10L, false);
```

If the tag is no longer outstanding, the broker can return `unknown delivery tag` and close the channel. Similar situations arise when:

- An AUTO container already ACKs, yet the handler manually calls `basicAck`.
- A MANUAL handler ACKs before returning, then another callback branch ACKs again.
- Two threads both think they own the ACK for one delivery.
- An error path NACKs, yet a `finally` block still calls ACK.

**Each delivery needs exactly one settlement decision; strictly avoid uncoordinated duplicate ACK/NACK calls.**

## 4. Distinguish ACK modes before using delivery tags in Spring

Spring AMQP provides three common modes:

| Spring ACK mode | Who is responsible for acknowledging? | How is delivery tag used? |
|---|---|---|
| `AUTO` | Listener container sends ACK on success and applies error handler/reject on error | Handler usually **does not call basicAck/Nack** |
| `MANUAL` | Handler or Spring-contract async mechanism sends ACK/NACK | Handler retrieves tag and **exact Channel** to acknowledge |
| `NONE` | Broker auto-ack/no-ack, does not wait for ACK after processing | Must not manually ACK deliveries as in MANUAL mode |

**Terminology trap:** Spring's `AcknowledgeMode.AUTO` is **not** equivalent to `autoAck=true` in the RabbitMQ Java client. In Spring AUTO, the container typically ACKs **after** the handler returns normally. In Spring NONE, the broker does not wait for an ACK on delivered messages.

### 4.1. When should you leave it as AUTO?

```java
@RabbitListener(queues = "orders.created.q")
public void onOrderCreated(String orderId) {
    orderService.applyOrder(orderId);
}
```

With a synchronous handler and AUTO configuration:

1. The container receives the delivery.
2. The container invokes the handler.
3. The handler completes normally.
4. The container sends the appropriate ACK on the receiving channel.

If the handler throws an exception, the container/error handler decides retry, requeue, or reject per configuration. This is the easiest way to avoid tag-handling bugs and suits most synchronous handlers.

### 4.2. When is MANUAL needed?

Choose MANUAL if logic genuinely needs to decide when to ACK, such as:

- Processing a workflow that requires defining an explicit commit boundary.
- Separating transient vs. permanent errors to choose requeue vs. NACK.
- Controlling ACK of a specific message after an outcome is verified.
- An async listener mechanism requiring manual ACK per framework/version contract.

Do not pick MANUAL just "for more control" if the handler doesn't rigorously handle exceptions, timeouts, channel resets, and duplicates. Forgetting to ACK is a common cause of steadily climbing `messages_unacknowledged`.

## 5. Getting the right delivery tag and channel in `@RabbitListener`

In Spring AMQP, a method-level `@RabbitListener` can accept `org.springframework.amqp.core.Message` alongside `com.rabbitmq.client.Channel`. Both objects belong to **the same delivery invocation** managed by the listener container.

Minimal example:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListener {

    @RabbitListener(
            queues = "orders.created.q",
            ackMode = "MANUAL")
    public void handle(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        // Execute business work.
        handleMessage(message);

        // Both channel and delivery tag belong to the delivery being processed.
        channel.basicAck(tag, false);
    }

    private void handleMessage(Message message) {
        System.out.println("Body bytes=" + message.getBody().length);
    }
}
```

**Explanation:**

- `message.getMessageProperties().getDeliveryTag()` returns the tag of the delivery the container passed into the method.
- `Channel channel` is the listener channel actively processing this delivery.
- `basicAck(tag, false)` ACKs strictly one delivery.
- Do not store channel/tag in a singleton field for a different handler to reuse later.
- Never call `channel.close()`: the channel belongs to the listener container; closing it explicitly disrupts the consumer lifecycle.

### 5.1. Extracting tag via `@Header`

You can also inject the delivery tag directly via a Spring AMQP header:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;

@RabbitListener(
        queues = "orders.created.q",
        ackMode = "MANUAL")
public void handleWithHeader(
        String payload,
        @Header(AmqpHeaders.DELIVERY_TAG) long tag,
        Channel channel) throws IOException {

    processPayload(payload);
    channel.basicAck(tag, false);
}
```

This is an **alternative illustrative method**; do not register it concurrently with the listener in section 5 on the same queue in a test expecting a single consumer. `processPayload(...)` represents application logic.

Whether the tag comes from `MessageProperties` or `@Header`, **the rule is unchanged**: ACK using the exact `Channel` associated with that delivery.

### 5.2. Never close the listener's channel yourself

Common mistake:

```java
// Anti-pattern: DO NOT close a channel owned by the listener container.
@RabbitListener(queues = "orders.created.q", ackMode = "MANUAL")
public void unsafe(Message message, Channel channel) throws Exception {
    long tag = message.getMessageProperties().getDeliveryTag();
    try {
        process(message);
        channel.basicAck(tag, false);
    } finally {
        channel.close(); // WRONG: the container still manages this consumer.
    }
}
```

Erroneously closing the channel can cancel the consumer, trigger unnecessary retries/recovery, or cause other in-flight deliveries on that channel to become unacknowledged and redelivered.

If the application **explicitly creates** a channel via `ConnectionFactory.createConnection().createChannel(...)` outside a listener, ownership rules differ: the app must release the borrowed/created channel per the API contract. However, that channel is **not the channel for ACKing messages from `@RabbitListener`**.

## 6. Controlled acknowledgment workflow for business errors

In a reliable system, distinguish successful business processing from unrecoverable errors.

Conceptual flow:

```mermaid
flowchart TD
    D["Receive delivery<br/>tag T on channel C"] --> P{"Business processing"}
    P -->|"Success, commit"| A["C.basicAck(T, false)"]
    P -->|"Permanently invalid payload"| N["C.basicNack(T, false, false)"]
    P -->|"Transient error"| R["Controlled retry<br/>or route to retry queue"]
    A --> F["Broker releases unacked delivery"]
    N --> DLX{"Has dead-letter exchange?"}
    DLX -->|"Yes, matching routing"| DLQ[("DLQ / investigation")]
    DLX -->|"No"| DROP["Delivery may be dropped"]
```

In Spring, retry logic can live in the listener container, a retry interceptor, a recoverer, or the broker via retry/DLX queues. **Never turn every exception into `basicNack(tag, false, true)` in an infinite loop.**

### 6.1. MANUAL example without double ACK/NACK

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class IdempotentOrderConsumer {

    private final OrderProcessingService processingService;

    public IdempotentOrderConsumer(
            OrderProcessingService processingService) {
        this.processingService = processingService;
    }

    @RabbitListener(
            queues = "orders.created.q",
            ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = new String(
                message.getBody(), StandardCharsets.UTF_8);

        try {
            processingService.applyOnce(eventId);
        } catch (InvalidOrderEventException invalid) {
            // Data error unfixable by retrying the same payload.
            channel.basicNack(tag, false, false);
            return;
        } catch (RuntimeException transientOrUnknown) {
            // Demo avoids requeue to prevent a tight hot loop.
            // Production: classify errors and apply bounded retries.
            channel.basicNack(tag, false, false);
            return;
        }

        // Reached only when business processing succeeded.
        // If basicAck throws, DO NOT immediately call basicNack for the same tag:
        // the broker might have received the ACK while the client isn't sure.
        channel.basicAck(tag, false);
    }
}
```

`OrderProcessingService` and `InvalidOrderEventException` are application classes to implement/define separately in your project. Section 9 presents a more complete Java demo using simple error conditions without requiring these classes.

**Why keep `basicAck` outside the business `try/catch`?** Wrapping both `processingService.applyOnce(...)` and `channel.basicAck(...)` in the same `catch(RuntimeException)` block that calls NACK risks mistaking an acknowledgment or callback failure for a business failure. Worse, when an ACK outcome is uncertain, sending another ACK/NACK does not restore certainty.

### 6.2. Uncertain ACK outcome due to connection failure

Consider this sequence:

1. The consumer updates the database and commits successfully.
2. The consumer calls `channel.basicAck(tag, false)`.
3. The connection drops immediately afterward; the app doesn't know if the broker received the ACK.

If the broker didn't receive the ACK and the channel closed, the message can be **redelivered** on a new channel. Even if the application saw an exception on `basicAck`, that **does not prove business processing failed**.

Protection comes from using a stable `eventId`, recording processed state in the database with a unique constraint, and returning success if the same event already completed earlier. Never store a delivery tag as an idempotency key.

## 7. After reconnect, old tags are no longer usable

When a connection/channel closes, unacknowledged deliveries can return to ready state for broker redelivery according to consumer acknowledgement rules. After the container recovers, the new delivery arrives on a **new channel** with a tag belonging to that new lifecycle.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant A as Channel A (old)
    participant DB as Database
    participant B as Channel B (new)
    Q->>A: Deliver(evt-200, tag=15)
    A->>DB: Commit evt-200
    Note over A,Q: Channel A closes before broker receives ACK
    Q->>B: Redeliver(evt-200, tag=1)
    B->>DB: Check evt-200 already processed
    B-->>Q: basicAck(tag=1, false) on B
```

In this diagram, tags `15` and `1` are **examples only**. The takeaway is:

- Deliveries on the new channel have independent tags.
- ACKing tag 15 on channel B is wrong, even though the body is still `evt-200`.
- ACKing tag 1 on channel B is right if that is the new redelivery's tag.
- Prior DB commits must be recognized via `eventId`, not by tag.

### 7.1. Why can't you save `(channelNumber, deliveryTag)` for after restart?

`channel.getChannelNumber()` is helpful for diagnostic logs within the current lifecycle. However, channel numbers are assigned **within a single connection** and can be reused. After a JVM/container restart, the old connection and channel are gone.

Therefore, saving:

```text
channelNumber = 3
deliveryTag   = 15
```

into a database **does not authorize** a new instance to ACK the old delivery. AMQP ACK is an operation sent on the **live channel** owning that delivery. Once the old channel is gone, you must process and acknowledge the **new delivery** issued by the broker.

### 7.2. Can you use another channel on the same TCP connection?

**No.** "Same connection" does not make a tag valid on another channel. Channel A and Channel B maintain completely separate delivery tag counters and outstanding delivery sets.

This is a key distinction between:

- Sharing a TCP connection to save resources.
- Each consumer's logical channel and ACK scope.
- Business message IDs that span connections and redeliveries.

## 8. Multiple consumers, concurrency, and prefetch

Spring AMQP lets multiple consumers process the same queue via listener container concurrency.

Example:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 10
        acknowledge-mode: manual
```

This configures **SimpleMessageListenerContainer**. With the Direct container, properties sit under `spring.rabbitmq.listener.direct.*` and concurrency is configured differently.

### 8.1. Concurrency does not alter tag scope

When a container has two consumers:

```text
orders.created.q
   ├─ Consumer 1 → Channel C1 → tags 1, 2, 3, ...
   └─ Consumer 2 → Channel C2 → tags 1, 2, 3, ...

C1.basicAck(3, false): ACKs C1's delivery tag 3
C2.basicAck(3, false): ACKs C2's delivery tag 3
```

Two consumers reading from the same queue and both seeing tag **3** is completely normal.

### 8.2. Prefetch and outstanding deliveries

`prefetch=10` caps how many unacked deliveries the broker may push ahead to each consumer under RabbitMQ QoS semantics. With two consumers, roughly 20 deliveries can be unacknowledged concurrently if both are loaded under matching limits.

If application code forgets to ACK in MANUAL mode, unacknowledged deliveries can hit prefetch and the broker stops pushing new messages to those consumers. The queue keeps accumulating ready messages while handlers receive nothing further.

### 8.3. Batch ACK pitfalls when tasks complete out of order

Suppose a consumer prefetches 5 messages on the same channel and dispatches work to an executor:

```text
Tag 1 → Task 1: slow processing
Tag 2 → Task 2: finished
Tag 3 → Task 3: finished
Tag 4 → Task 4: still running
Tag 5 → Task 5: finished
```

If Task 5 calls `basicAck(5, true)`, unfinished deliveries tag 1 and 4 get ACKed too. If they fail afterward, the broker cannot know to redeliver already-acknowledged deliveries.

**Usually safe solutions:** run the listener synchronously with AUTO, or MANUAL ACK each delivery with `multiple=false`. If genuine async is needed, use an async return type supported by Spring AMQP and/or design safe channel-scoped ACK coordination without arbitrarily sharing raw channels across worker tasks.

## 9. Spring Boot hands-on: observing tags and ACKing on the right channel

The following example demonstrates a consumer receiving messages from RabbitMQ, logging channel number and tag, and ACKing/NACKing based on processing outcome. The main queue has a DLX to observe permanently failed messages.

### 9.1. Launch local RabbitMQ

```bash
docker run -d --rm --name rabbitmq-tag-lab -p 5672:5672 -p 15672:15672 -e RABBITMQ_DEFAULT_USER=demo -e RABBITMQ_DEFAULT_PASS=demo-local-only rabbitmq:4-management
```

- AMQP: `localhost:5672`.
- Management UI: `http://localhost:15672`.
- Lab-only credentials: `demo` / `demo-local-only`.

In production, never use demo credentials, expose management ports broadly, or skip authorization/TLS.

### 9.2. Choose the matching dependency

With Spring Boot **4.2.x** and RabbitMQ AMQP 0-9-1:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rabbitmq'
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
```

With Spring Boot **3.x or 4.0–4.1**, use `spring-boot-starter-amqp` instead of the RabbitMQ starter above. Starting in Spring Boot 4.2, `spring-boot-starter-amqp` targets generic AMQP 1.0 integration rather than serving as a drop-in replacement for RabbitMQ AMQP 0-9-1 `RabbitTemplate`/`@RabbitListener`.

Declare **only the one RabbitMQ starter matching your Boot version**, following the project's dependency management.

### 9.3. Configure `application.yml`

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: demo
    password: demo-local-only
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 2
        prefetch: 5
        acknowledge-mode: manual
```

Two consumers let you clearly see that **matching delivery tag numbers on two different channels are normal**. Publisher confirms/returns are enabled for optional producer diagnostics, though the main focus is **consumer ACK**. Configuration properties alone do not make the app observe publisher confirm results; add callbacks/futures separately if business logic depends on them.

### 9.4. Declare exchange, queue, DLX, and binding

Create `AckLabTopology.java`:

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
public class AckLabTopology {
    public static final String EXCHANGE = "ack.orders.direct";
    public static final String QUEUE = "ack.orders.created.q";
    public static final String KEY = "order.created";

    public static final String DLX = "ack.orders.dlx";
    public static final String DLQ = "ack.orders.dead.q";
    public static final String DEAD_KEY = "order.created.dead";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    DirectExchange deadExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue mainQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    Queue deadQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding mainBinding(
            @Qualifier("mainQueue") Queue queue,
            @Qualifier("ordersExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(KEY);
    }

    @Bean
    Binding deadBinding(
            @Qualifier("deadQueue") Queue queue,
            @Qualifier("deadExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(DEAD_KEY);
    }
}
```

The two queues serve separate purposes: the main queue for normal processing, and the dead queue for messages dead-lettered by the broker under configured rules. **The delivery tag of a message later consumed from the DLQ is a brand-new tag on the DLQ consumer's channel**, not inherited from the main queue.

### 9.5. Send messages via `RabbitTemplate`

Create `AckLabPublisher.java`:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class AckLabPublisher {
    private final RabbitTemplate rabbitTemplate;

    public AckLabPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void send(String eventId) {
        rabbitTemplate.convertAndSend(
                AckLabTopology.EXCHANGE,
                AckLabTopology.KEY,
                eventId
        );
    }
}
```

In this demo, the body is just an event ID to keep logs readable. In real systems, the payload is typically JSON containing `eventId`, `orderId`, `schemaVersion`, and standardized metadata.

### 9.6. MANUAL ACK consumer using the container-provided channel

Create `AckLabListener.java`:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AckLabListener {
    private static final Logger log =
            LoggerFactory.getLogger(AckLabListener.class);

    @RabbitListener(
            queues = AckLabTopology.QUEUE,
            ackMode = "MANUAL")
    public void handle(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = new String(
                message.getBody(), StandardCharsets.UTF_8);

        int channelNumber = channel.getChannelNumber();
        log.info(
                "RECEIVED channel={} tag={} eventId={} redelivered={}",
                channelNumber,
                tag,
                eventId,
                message.getMessageProperties().isRedelivered());

        try {
            if (eventId.startsWith("bad-")) {
                throw new IllegalArgumentException(
                        "Invalid event ID: " + eventId);
            }

            // Replace with idempotent business logic in real usage.
            log.info("PROCESSED eventId={}", eventId);

        } catch (IllegalArgumentException invalid) {
            log.warn(
                    "REJECT channel={} tag={} eventId={}",
                    channelNumber, tag, eventId);

            // NACK on the exact channel; no requeue so we can observe the DLQ.
            channel.basicNack(tag, false, false);
            return;
        }

        // ACK only this delivery, not a range.
        channel.basicAck(tag, false);
        log.info(
                "ACK_SENT channel={} tag={} eventId={}",
                channelNumber, tag, eventId);
    }
}
```

In this example:

- `Channel` is provided by the listener container alongside the delivery.
- `tag` comes from the delivery's `MessageProperties`.
- `multiple=false` prevents accidentally confirming multiple unfinished messages.
- `bad-*` is NACKed without requeue; the broker can dead-letter it to the DLQ per the declared topology.
- There is no `channel.close()` inside the handler.
- The `ACK_SENT` log shows code invoked ACK; if the connection drops, whether the broker reliably received the ACK still depends on transport state.

Do not attach another listener to the same queue "just to check logs more easily" if you want all messages routed through this class: the listeners will act as competing consumers.

### 9.7. HTTP endpoint to publish messages

Create `AckLabController.java`:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class AckLabController {
    private final AckLabPublisher publisher;

    public AckLabController(AckLabPublisher publisher) {
        this.publisher = publisher;
    }

    @PostMapping("/lab/events/{eventId}")
    public ResponseEntity<Void> publish(@PathVariable String eventId) {
        publisher.send(eventId);
        return ResponseEntity.accepted().build();
    }
}
```

Place all classes in a package scanned by `@SpringBootApplication`, start the broker and application, and send:

```bash
curl -X POST http://localhost:8080/lab/events/evt-100
curl -X POST http://localhost:8080/lab/events/evt-101
curl -X POST http://localhost:8080/lab/events/bad-102
```

Expected behavior:

- The two normal events are processed by the listener and ACKed.
- `bad-102` is NACKed with `requeue=false` and lands in `ack.orders.dead.q`.
- Logs may print the same tag `1` or `2` on **two different `channelNumber` values**. This is not a duplicate delivery.
- Log order can differ from publish order because two consumers are running.

Open the RabbitMQ Management UI (`http://localhost:15672`) to observe ready messages, unacknowledged messages, consumer count, and the DLQ.

### 9.8. A safe experiment: log channels and tags, don't cross-ACK live data

To see tag independence, run two consumers as configured, publish multiple messages, and inspect logs:

```text
channel=2 tag=1 eventId=evt-100
channel=3 tag=1 eventId=evt-101
channel=2 tag=2 eventId=evt-102
channel=3 tag=2 eventId=evt-103
```

This is **illustrative**; there is no guarantee RabbitMQ assigns exact channel numbers or distributes messages in this exact order. Your live observations may differ.

**Do not intentionally call `channelB.basicAck(tagA, ...)` in a system holding real data**, because it can legally confirm a wrong message with no error raised. Instead, use diagrams and logs to verify per-channel tag independence; if you ever need to test protocol errors, do so only in a completely isolated lab broker/queue.

## 10. Common bug patterns producing `unknown delivery tag`

| Situation | Failure mechanism | Fix |
|---|---|---|
| ACKing with a different channel | Tag does not exist in that channel's pending delivery set | Pass the exact `Channel` from the delivery |
| ACKing the same tag twice | Tag already ACKed, no longer outstanding | Single settlement path per delivery |
| AUTO listener also calling manual ACK | Container attempts to ACK again after handler | Explicitly pick either AUTO **or** MANUAL |
| NACKing then ACKing in `finally` | Delivery already NACKed; subsequent ACK is invalid | Separate error and success paths, `return` after NACK |
| Background task ACKing after reconnect | Old channel closed / tag invalidated | Never retain channel/tag beyond lifecycle; use controlled async |
| ACKing with an earlier delivery's tag | Tag already settled or from an old channel | Always extract tag from current delivery |
| `multiple=true` when tasks finish out of order | ACKs unfinished deliveries | Use `multiple=false` or safe ordered ACK coordination |
| Using tag 0/default outside delivery | Not a valid outstanding delivery | Only settle tags of actually delivered messages |

### 10.1. "Unknown delivery tag" is not a message body error

When the broker reports `unknown delivery tag`, the cause almost always involves **channel ACK state**, not malformed JSON, missing queue bindings, or missing exchanges.

A sensible investigation checklist:

1. Check the effective `acknowledge-mode` of the listener container.
2. Check whether any code path manually invokes `basicAck/basicNack/basicReject`.
3. Log `deliveryTag`, `channelNumber`, and consumer/listener ID.
4. Check for double ACK/NACK paths, especially inside `catch` and `finally`.
5. Inspect async tasks, thread pools, reconnects, channel shutdowns, and callback completion timing.
6. Check whether `multiple=true` accidentally confirmed unsettled tags.
7. Cross-check unacknowledged counts, redelivery counts, and RabbitMQ logs.

Never try to "fix" it by raising prefetch endlessly or disabling manual ACK without understanding why the application is settling tags incorrectly.

### 10.2. Cross-channel ACKs sometimes produce no error logs

If a tag happens to be valid on another channel, the broker ACKs that other delivery instead. Symptoms include:

- Another message gets marked finished while its handler is still running.
- The original message stays unacknowledged on its original channel.
- After the original channel closes, the original message is redelivered.
- No `PRECONDITION_FAILED` error appears on the erroneous ACK call.

Therefore, **absence of error logs does not prove the right message was ACKed**. Auditing how channels and tags flow through code matters more than just scanning for exceptions.

## 11. Multiple threads and asynchronous processing

A handler might receive a delivery and hand work off to a thread pool:

```java
// Anti-pattern: do not use this fire-and-forget style for reliable ACK.
@RabbitListener(
        queues = "orders.created.q",
        ackMode = "MANUAL")
public void unsafe(Message message, Channel channel) {
    long tag = message.getMessageProperties().getDeliveryTag();

    executor.submit(() -> {
        process(message);
        channel.basicAck(tag, false);
    });
}
```

This snippet is an **incomplete anti-pattern** (omitting checked exceptions, executor setup, and lifecycle); its goal is to show the hazard: a task retains a container-owned channel/tag after the method returned. If the connection drops, the container restarts, or tasks finish out of order, the ACK can arrive at the wrong moment or on a closed channel.

### 11.1. Does the RabbitMQ Java client allow ACKing from another thread?

In certain scenarios, ACKing an individual delivery from another thread is supported by the RabbitMQ Java client, provided you obey strict conditions:

- Exact receiving channel.
- Channel is still open and the delivery is still outstanding.
- ACK a single specific tag with `multiple=false`.
- Clear ownership of who performs the ACK, guaranteeing no duplicate calls.
- Handling channel shutdowns, callback failures, cancellations, and graceful stops.

**Do not extrapolate this single-ACK exception into "Channel is safe for arbitrary threads to publish/consume/ACK concurrently."** The RabbitMQ Java client discourages sharing channels across producer threads for unsynchronized operations, and batch ACKs with `multiple=true` are hazardous if tasks finish out of order.

### 11.2. Prefer synchronous processing or supported async APIs

- For fast-to-moderate business handlers, process on the listener thread and let AUTO ACK after the handler returns.
- With MANUAL, keep ACKing inside the handler scope whenever possible.
- For genuinely async flows, use async return types / listener container features supported by your Spring AMQP version; verify ACK, timeout, and exception propagation contracts.
- If results must be durably stored before ACK, persist to a database or internal durable queue first, then return once responsibility has safely transferred.

A pattern to avoid is holding a global `static Map<Long, Channel>`. Because tags collide across channels, a standalone `Long` key cannot uniquely identify a delivery; even a composite key cannot keep a channel alive across restarts.

## 12. Delivery tags when messages are dead-lettered or redelivered

### 12.1. Requeue and redelivery

When a consumer NACKs with `requeue=true`, the broker can redeliver the message. The new delivery tag depends on the **subsequent receiving channel**, even if it returns to the same consumer.

```text
Delivery 1:
  eventId = evt-400
  Channel A, tag=20
  basicNack(20, false, true)

Delivery 2:
  eventId = evt-400
  Channel A or B, tag=21 or 1 (illustrative)
  ACK using delivery 2's tag
```

**Never reuse tag 20 from the first delivery** when handling the second redelivery. Always read the tag from `MessageProperties` of the newly delivered message.

Flags/headers like `redelivered` or `x-death` help observe retries, but they do not replace `eventId` and cannot guarantee "processed exactly once."

### 12.2. Dead-lettering starts a new consumption stage

With `basicNack(tag, false, false)` on a queue configured with a DLX, the broker forwards the message to the dead-letter exchange and routes it to the DLQ per bindings. When a DLQ consumer later receives that message:

- It gets a delivery tag **from the DLQ consumer's channel**.
- The tag from the main queue **is not carried over to the DLQ for ACKing**.
- Dead-letter metadata may be attached explaining the reason/history.
- The event ID should remain in the payload for lookup and controlled replay.

Dead-lettering protects error flows, yet does not guarantee every NACK reaches a DLQ unless exchanges, bindings, and permissions are properly configured. With quorum queues, verify dead-letter and delivery-limit policies for your broker version.

## 13. Consumer ACK does not replace transactions and idempotency

The typical critical milestone inside a handler is:

```text
Receive delivery (channel A, tag=8)
    ↓
BEGIN DATABASE TRANSACTION
    ↓
Verify eventId not yet processed
    ↓
Write business changes + processed_events
    ↓
COMMIT DATABASE
    ↓
basicAck(tag=8, false) on channel A
```

An unavoidable reality: the database commit and RabbitMQ ACK live in **two different systems**. If the database commits yet the ACK fails to reach the broker, the message can be redelivered and processed again.

### 13.1. Idempotency pattern

Suppose an event carries `eventId=evt-500`. Inside a single database transaction:

1. Attempt to insert `evt-500` into a `processed_events` table with a unique constraint.
2. If it already exists, skip duplicate business side effects.
3. If it does not exist, apply the business changes and commit alongside the processed marker.
4. Handler finishes; ACK **the current delivery** on **the current channel**.

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
```

This DDL illustrates a primary-key constraint. Adapt upsert/duplicate checks and timestamp types to your actual database. Checking `SELECT EXISTS` followed by `INSERT` in two separate transactions risks race conditions across consumers.

### 13.2. Why publisher confirms differ from consumer ACKs

```mermaid
sequenceDiagram
    participant P as Order Service
    participant X as RabbitMQ
    participant C as Inventory Listener
    participant DB as Database
    P->>X: Publish(evt-500)
    X-->>P: Publisher confirm ACK
    X->>C: Deliver(evt-500, tag=8, Channel A)
    C->>DB: Commit idempotent business work
    C-->>X: Consumer basicAck(8, false) on A
```

Publisher confirms acknowledge the producer → broker hop; delivery tags and consumer ACKs belong to the broker → consumer hop. If the producer retries after missing a confirm, the same event can be published again; if the consumer loses an ACK, the same event can be redelivered. Both risks require a stable event ID and deduplication logic.

### 13.3. Transactional outbox

If Order Service commits an order to the database yet fails to publish `order.created`, the event can be lost. A transactional outbox writes the order state and event record inside **one database transaction**, after which a separate process publishes with publisher confirms and marks it sent.

An outbox **does not make delivery tags global**. Consumers still must ACK on their current receiving channel and process idempotently. These are two distinct reliability layers of an asynchronous system.

## 14. Observability and controlled fault testing

### 14.1. Metrics to monitor

| Metric / log field | Meaning |
|---|---|
| Queue messages ready | Messages waiting to be delivered |
| Queue messages unacknowledged | Deliveries sent but not yet ACKed |
| Consumer count | Registered consumers, helps assess concurrency |
| `deliveryTag` + `channelNumber` + listener ID | Diagnoses ACK scope within the active session |
| `eventId` | Traces the same event across redeliveries/retries |
| `redelivered` flag and redelivery rate | Detects redelivered messages |
| `PRECONDITION_FAILED` / channel shutdown | Signals wrong-tag ACK, double ACK, or other protocol errors |
| Consumer ACK/NACK/reject rates | Shows how processing is settling deliveries |
| DLQ depth and `x-death` | Tracks failed, dead-lettered messages for investigation |
| Handler latency/exception count | Distinguishes slow handlers from bad ACKs |
| Publisher confirms/returns | Distinguishes publish/routing errors from consumption errors |
| Database duplicate constraint conflicts | Signals duplicate processing or redeliveries |

Tag logs should always include **channel, timestamp, and consumer identity**. Never log `deliveryTag=7` alone and conclude two services received the same message.

### 14.2. Testing three scenarios

**Scenario A — Two concurrent consumers**

1. Enable concurrency = 2.
2. Publish 20 distinct event IDs.
3. Log channel number and tag for each delivery.
4. Look for identical tags on different channels.
5. Verify each delivery is ACKed on its matching channel.

**Scenario B — Permanent handler error**

1. Send event `bad-600`.
2. Consumer receives it and NACKs with `requeue=false`.
3. Inspect DLQ to verify DLX/binding works.
4. Verify the main queue does not loop endlessly on that message.
5. Check dead-letter metadata and event ID, without treating the old tag as usable in the DLQ.

**Scenario C — Reconnect between processing and ACK**

1. Run an isolated lab/staging setup with idempotent processing.
2. Deliberately drop the connection while a handler hasn't ACKed yet, in a controlled environment.
3. Observe consumer recovery and redelivery.
4. Verify the new delivery carries the new channel's tag.
5. Ensure business changes are not applied twice despite the message reappearing.

Never intentionally test wrong-channel ACKs in production. If a tag happens to be valid on the wrong channel, you can silently confirm the wrong message with zero errors.

## 15. Misconceptions to avoid

| Misconception | Correct understanding |
|---|---|
| "A delivery tag is a broker-wide unique message ID." | It identifies a delivery only within **one channel** |
| "Two consumers seeing tag 1 means they got the same message." | Two different channels both start at tag 1 for distinct deliveries |
| "Same TCP connection means any channel can ACK." | ACK must be sent on **the channel that received the delivery** |
| "ACKing a tag on the wrong channel always throws an error." | It can silently ACK a different delivery if that tag happens to be valid there |
| "An ACKed tag is immediately reused on the same channel." | Tags increment per delivery across the channel lifecycle, not by outstanding count |
| "After reconnect you can ACK using the old tag." | The new channel has its own tag space; you must process the new delivery |
| "Using `multiple=true` is always faster and safer." | It ACKs/NACKs a range and can settle unfinished deliveries |
| "Spring AUTO is broker auto-ack." | Spring AUTO typically ACKs based on handler outcome |
| "If you forget to ACK, the broker auto-ACKs after a while." | Deliveries remain unacknowledged until settled or the channel/consumer closes |
| "ACKing twice has no consequences." | It can raise a channel-level exception and force consumer recovery |
| "NACK `requeue=true` is retry with backoff." | Requeue can cause a tight hot loop; backoff requires a separate mechanism |
| "Dead-lettering preserves the delivery tag for the DLQ consumer." | The DLQ consumer receives a new delivery with its own channel's tag |
| "Saving the tag in the database guarantees exactly-once." | You need a stable event ID and business-level idempotency |
| "Publisher confirm ACK proves consumer ACK." | Those are two independent signals on separate hops |
| "Close the `Channel` in the listener to free resources." | The channel belongs to the listener container; never close it manually |

## 16. Practice exercises

### Exercise 1 — Matching tag numbers without duplicate deliveries

Channel A receives `evt-A` with tag 4, and channel B receives `evt-B` with tag 4. State the result of calling `basicAck(4, false)` on A and on B, and explain why the two tags do not conflict.

### Exercise 2 — What can cross-channel ACKing cause?

Channel A receives `evt-10` with tag 8. A developer mistakenly calls `basicAck(8, false)` on channel B. Analyze two cases: B has no outstanding tag 8, and B holds tag 8 for `evt-20`. Which case risks losing business side effects without raising an exception?

### Exercise 3 — Multiple ACK and processing order

A channel has unacked tags 20, 21, and 22. Tag 22's handler finishes before tag 20. If `basicAck(22, true)` is called, how does the broker interpret it? Propose a safer call when tasks run independently.

### Exercise 4 — Double ACK

A listener declares `acknowledge-mode: auto` yet still calls `channel.basicAck(tag, false)` inside the method. Explain why `unknown delivery tag` can occur and fix it using one clear ACK strategy.

### Exercise 5 — Disconnection and redelivery

Message `evt-500` is delivered on channel A with tag 18. The database commits, yet A closes before the broker receives the ACK. The message is redelivered on channel B with tag 1. Which tag must the consumer ACK? What should be persisted in the database to prevent double charging?

### Exercise 6 — Comparing ACK/NACK/reject

Explain `basicAck(7,false)`, `basicNack(7,false,true)`, `basicNack(7,false,false)`, and `basicReject(7,false)` when tag 7 is a valid delivery on the current channel. If the queue has no DLX, which cases risk discarding the message?

### Exercise 7 — Prefetch and forgetting to ACK

A listener container has 3 consumers, prefetch 5, and MANUAL ACK. All handlers forget to call ACK. What happens to `messages_unacknowledged` and incoming delivery rate? Why doesn't adding more consumers fix the root bug?

### Exercise 8 — Spot the async bug

A singleton keeps a `Map<Long, Channel>` so background tasks can ACK later. Identify at least three issues involving tag collisions across channels, channel lifetimes, thread safety, and cleanup. Propose replacing it with a synchronous listener or framework-supported async mechanism.

### Exercise 9 — Trace the dead-letter flow

Message `bad-900` receives tag 3 on channel A, is NACKed without requeue, and enters the DLQ. The DLQ consumer receives it with tag 2 on channel C. Explain which tag is used to ACK at each step and why the DLQ delivery cannot be ACKed using A's tag 3.

### Exercise 10 — Design a reliable consumer

Design an Order Service → Inventory Service pipeline using `RabbitTemplate`, publisher confirms, a direct exchange, bindings, queues, a MANUAL or AUTO listener, DLQ, bounded retries, idempotency, and a transactional outbox. Clearly identify **where delivery tags are created**, **where ACKs are valid**, and **which business IDs must stay durable**.

## 17. Summary

- **A delivery tag is meaningful only within its receiving channel.** Two channels can both receive tags 1, 2, 3 for completely different messages without conflict.
- **ACK/NACK must use the exact channel and tag of the current delivery.** Using the wrong channel can cause `unknown delivery tag` or mistakenly confirm a different delivery.
- **ACK one message at a time with `multiple=false`** when processing independently or finishing out of order. `multiple=true` is safe only when you are certain every covered delivery has completed.
- **Never ACK/NACK twice**, never close a channel provided by `@RabbitListener`'s container, and never persist delivery tags across reconnects.
- **Spring `AUTO` differs from `MANUAL`:** AUTO lets the container acknowledge based on handler outcome; MANUAL puts explicit channel-level acknowledgment in the handler's hands.
- **Redelivery creates a new delivery**, potentially on a new channel with a new tag. A delivery tag never replaces `eventId`, `messageId`, or an idempotency key.
- **End-to-end reliability** also demands publisher confirms/returns, bounded retries, DLQs, database transactions, outboxes, idempotent consumers, and monitoring unacknowledged counts.

Once you recognize that a delivery tag is a **temporary identifier for one delivery on one channel**, you avoid the subtlest ACK bugs in multi-consumer, multi-threaded, fault-tolerant Spring AMQP systems.

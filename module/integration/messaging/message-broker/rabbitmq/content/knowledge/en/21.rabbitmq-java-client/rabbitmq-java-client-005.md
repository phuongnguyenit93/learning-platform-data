# Manual Acknowledgement on the Exact Channel in Java Code

## 1. Learning Objectives and Context

After this lesson, you will be able to:

- Explain why `deliveryTag` is valid **only on the channel that received the message** and cannot be transferred to another channel for acknowledgement.
- Use the RabbitMQ Java Client (AMQP 0-9-1) to consume messages with `autoAck = false` and call `basicAck` at the right time.
- Handle failures with `basicNack` or `basicReject`; distinguish `multiple` from `requeue` and from publisher confirms.
- Diagnose `PRECONDITION_FAILED - unknown delivery tag`, messages stuck in the unacknowledged state, and redelivery loops.
- Design consumers with multiple processing threads, sensible connection sharing, disconnect recovery, and duplicate-processing prevention.
- Apply the same principles to `@RabbitListener` with Spring AMQP when manual acknowledgement is needed.

This lesson belongs to the **RabbitMQ Java Client** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module: building asynchronous messaging systems with exchanges, queues, bindings, and routing; practicing Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

**Running scenario:** A consumer reads `orders.work`, saves the result to the database, and then acknowledges the message. A seemingly minor mistake—creating a new channel to call `basicAck`—can cause RabbitMQ to close the channel and redeliver the message. To be safe, the application must retain the exact pair of **the receiving channel + the delivery tag of that delivery**.

> **Scope:** Examples in this lesson use `com.rabbitmq.client.Channel` from the Java Client over **AMQP 0-9-1**. The consumer offset tracking API of the **RabbitMQ Stream Java Client** is a different model and does not use `Channel.basicAck(deliveryTag, ...)`.

## 2. Channel and Delivery Tag: An Inseparable Pair

### 2.1. How Does a Connection Differ from a Channel?

- **Connection:** a TCP/AMQP connection between the application and the broker; can contain multiple channels.
- **Channel:** a logical channel inside a connection where the application registers consumers, receives deliveries, and sends acknowledgements.
- **Consumer:** registered via `basicConsume(...)` on a channel; RabbitMQ delivers messages to that consumer over that exact channel.
- **Delivery tag:** a monotonically increasing number per delivery **within the scope of a channel**, attached by the broker to the `Envelope` of each message delivery.

Example of one connection containing two channels:

```text
Connection C
│
├── Channel A
│   ├── deliveryTag = 1  -> OrderCreated(O-101)
│   ├── deliveryTag = 2  -> OrderPaid(O-101)
│   └── basicAck(2, false)  ✅ valid, acks A's delivery #2
│
└── Channel B
    ├── deliveryTag = 1  -> OrderCreated(O-202)
    └── basicAck(2, false)  ❌ A's tag 2 does not belong to B
```

In this example, if channel B has never received delivery number 2, sending `basicAck(2, false)` on B triggers `PRECONDITION_FAILED - unknown delivery tag 2` and **channel B is closed**. If B also happens to have a pending delivery tag 2, the number 2 represents **B's own different delivery**, and must never be interpreted as acknowledging A's delivery.

**Rule:** Acknowledge a message using **the exact `Channel` object that received that delivery** and **`delivery.getEnvelope().getDeliveryTag()` from that callback**.

| What It Is Not | What It Actually Is |
| --- | --- |
| `deliveryTag` is a system-wide message ID | It is an ID for **one delivery on one channel** |
| You can take channel A's tag and ack on B | Ack/nack/reject only on **channel A** |
| The tag is a queue sequence number | The tag increments per **channel delivery**, potentially across multiple consumers on that channel |
| After reconnecting, old tags remain usable | Old tags may become invalid after connection recovery |
| Acking messages by `messageId` | `basicAck` uses the **delivery tag**, while `messageId` is for business deduplication |

### 2.2. How Does Manual Acknowledgement Work?

```mermaid
sequenceDiagram
    participant Q as RabbitMQ Queue
    participant CH as Consumer Channel A
    participant S as Business Processing / Database
    Q->>CH: basic.deliver (deliveryTag=31)
    CH->>S: Validate, update state
    alt Success
        S-->>CH: Commit succeeded
        CH->>Q: basic.ack(31, multiple=false)
    else Transient error
        S-->>CH: Temporarily unable to process
        CH->>Q: basic.nack(31, multiple=false, requeue=true)
    else Unprocessable error
        S-->>CH: Permanently invalid payload
        CH->>Q: basic.reject(31, requeue=false)
        Note over Q: DLX if configured, otherwise dropped
    end
```

When calling `basicConsume(queue, false, ...)`, the `false` argument sets **`autoAck = false`**. RabbitMQ holds the delivery in the **unacknowledged** state until it receives a valid `ack`/`nack`/`reject`, or when the channel/connection closes, unacknowledged deliveries may be returned to the queue.

Do not set `autoAck = true` when work must succeed before RabbitMQ considers the message processed. In that mode, throwing an exception from the callback cannot ask the broker to recover the message merely via `basicAck` later.

### 2.3. Consumer Ack Is Not a Publisher Confirm

| Mechanism | Who Sends It? | What Does It Confirm? | API |
| --- | --- | --- | --- |
| **Consumer acknowledgement** | Consumer sends to RabbitMQ | This delivery has been processed/accepted by the consumer per application policy | `Channel.basicAck(deliveryTag, false)` |
| **Publisher confirm** | RabbitMQ sends to publisher | Broker confirms handling the publish command according to confirm semantics | `Channel.confirmSelect()`, confirm listener/`waitForConfirms` |
| **DB transaction commit** | Database | Business changes are committed to the DB | DB transaction API |

These three are independent. A consumer ack does not guarantee the DB committed if code calls it too early; a publisher confirm does not say the consumer finished processing.

## 3. Key APIs for Manual Acknowledgement

| API | Meaning | When to Use |
| --- | --- | --- |
| `basicConsume(queue, false, callback, cancelCallback)` | Register a **manual ack** consumer | Need to confirm after business processing |
| `basicAck(tag, false)` | Acknowledge **exactly one delivery** | Processing succeeded |
| `basicAck(tag, true)` | Acknowledge **all unacknowledged deliveries with tag ≤ tag** on the same channel | Controlled batch ack, ensuring all prior ones finished |
| `basicNack(tag, false, true)` | Negatively acknowledge and request **requeue** of one delivery | Retry on transient errors, with limits |
| `basicNack(tag, false, false)` | Negatively acknowledge; **do not requeue** | Route to DLX if configured, or discard |
| `basicReject(tag, false)` | Reject **one delivery**, do not requeue | Permanently invalid payload |
| `basicQos(10)` | Limit unacknowledged deliveries (prefetch) per configured scope | Prevent the consumer from buffering too much unfinished work |

Easily confused parameter names:
- `basicAck(long deliveryTag, boolean multiple)`: the second parameter is **multiple**, **not** `requeue`.
- `basicNack(long deliveryTag, boolean multiple, boolean requeue)`: the second parameter is **multiple**, and the third is **requeue**.
- `basicReject(long deliveryTag, boolean requeue)`: applies to a single delivery only; has no `multiple`.

With `requeue = false`, RabbitMQ routes the message to the **dead-letter exchange (DLX)** if the queue has one configured and a valid route exists; otherwise, the message may be dropped. Do not treat `basicReject(..., false)` as safe error storage unless a DLX/DLQ is designed.

## 4. Complete Java Example: Receiving and ACKing on the Same Channel

The example uses the Maven library `com.rabbitmq:amqp-client` (distinct from `com.rabbitmq:stream-client`). It requires RabbitMQ running at `localhost:5672`; the `orders.work` queue can be created by the application with the attributes below. The code targets Java 11+.

```java
import com.rabbitmq.client.CancelCallback;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.Delivery;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public final class ManualAckSameChannel {

    private static final String QUEUE = "orders.work";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel consumerChannel = connection.createChannel()) {

            // If the queue already exists, declaration must match old attributes.
            consumerChannel.queueDeclare(QUEUE, true, false, false, null);
            consumerChannel.basicQos(10);

            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                long deliveryTag = delivery.getEnvelope().getDeliveryTag();

                // Wrap only business processing in try/catch.
                // If basicAck throws IOException, do not automatically nack the same tag.
                try {
                    processOrder(delivery);
                } catch (InvalidPayloadException invalid) {
                    System.err.println("Invalid order, reject: " + invalid);
                    consumerChannel.basicReject(deliveryTag, false);
                    return;
                } catch (TransientProcessingException transientError) {
                    System.err.println("Temporary error: " + transientError);
                    // Minimal example: immediate requeue.
                    // Production: bound retries and use delayed retry/DLQ.
                    consumerChannel.basicNack(deliveryTag, false, true);
                    return;
                } catch (RuntimeException unexpected) {
                    System.err.println("Unhandled business error: " + unexpected);
                    // Configure DLX/DLQ before running in production, otherwise data is lost.
                    consumerChannel.basicNack(deliveryTag, false, false);
                    return;
                }

                // Same channel that registered basicConsume; each tag acked once.
                consumerChannel.basicAck(deliveryTag, false);
                System.out.println("ACK tag=" + deliveryTag);
            };

            CancelCallback onCancel = consumerTag ->
                    System.err.println("Consumer cancelled: " + consumerTag);

            // false = manual acknowledgement
            consumerChannel.basicConsume(QUEUE, false, onDelivery, onCancel);

            System.out.println("Waiting for orders...");
            new CountDownLatch(1).await(); // keep example running
        }
    }

    private static void processOrder(Delivery delivery) {
        String payload = new String(
                delivery.getBody(), StandardCharsets.UTF_8);

        if (payload.isBlank()) {
            throw new InvalidPayloadException("Body is blank");
        }

        // Replace with payload validation and idempotent business transaction:
        // orderService.applyOnce(eventId, payload);
        // May throw TransientProcessingException on temporary failures.
        System.out.println("Processed: " + payload);
    }

    private static final class InvalidPayloadException
            extends RuntimeException {
        InvalidPayloadException(String message) { super(message); }
    }

    private static final class TransientProcessingException
            extends RuntimeException {
        TransientProcessingException(String message) { super(message); }
    }
}
```

In the code:

1. `connection.createChannel()` creates **consumerChannel**. All `basicConsume`, `basicAck`, `basicReject`, and `basicNack` calls use **this exact variable**.
2. `delivery.getEnvelope().getDeliveryTag()` retrieves the tag of the **current delivery**. Do not take a tag from a previous delivery or from business metadata.
3. `autoAck = false` ensures the callback decides when the broker considers a delivery complete.
4. `processOrder` runs business logic only; ack after the method finishes **successfully**. If writing to a DB, wait until the DB commit succeeds.
5. Error branches return immediately after `nack/reject` to avoid falling through to `basicAck` at the end of the callback.
6. `basicQos(10)` sets a prefetch limit for the consumer, preventing unacknowledged deliveries from growing unchecked.
7. If `basicAck` itself throws an I/O error, the example **does not send** an additional `basicNack` for that tag. The ack may already have reached the broker or the channel may no longer be valid; monitor shutdown and accept redelivery via connection recovery.

**Note on the example:** `TransientProcessingException` illustrates the kind of error thrown by a real service layer, whereas the sample `processOrder` only checks for a blank body. Calling `basicNack(..., true)` can cause a failing message to be redelivered immediately, creating a **requeue loop**. In production, implement a retry strategy with attempt limits, delays, DLX/DLQ, and error observability.

### 4.1. Short Memorable Pattern

```java
// channel: the exact channel used for basicConsume
channel.basicConsume("orders.work", false, (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();

    processAndCommit(delivery.getBody());  // your business logic
    channel.basicAck(tag, false);          // only after success
}, consumerTag -> {});
```

This pattern shows only the **happy path**; when `processAndCommit` fails, you must add a nack/reject/retry policy. Avoid letting a default handler simply log a business exception and leave the delivery stuck unacknowledged forever.

## 5. Anti-Pattern: Using the Wrong Channel to Ack

This is **intentionally wrong code**, used only to understand the failure:

```java
Channel channelA = connection.createChannel();
Channel channelB = connection.createChannel();

channelA.basicConsume("orders.work", false, (consumerTag, delivery) -> {
    long tagReceivedOnA = delivery.getEnvelope().getDeliveryTag();

    // WRONG: message received on channelA, acknowledged on channelB!
    channelB.basicAck(tagReceivedOnA, false);
}, consumerTag -> {});
```

Because `deliveryTag` is valid only on channel A, calling ack on B **does not acknowledge A's delivery**. The broker may return `PRECONDITION_FAILED - unknown delivery tag ...` and close channel B. If an identical tag number happens to exist on B, this call even risks acknowledging a **different delivery** on B.

Fix it with a principled change:

```java
channelA.basicConsume("orders.work", false, (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();
    processAndCommit(delivery.getBody());
    channelA.basicAck(tag, false); // RIGHT: same channel A
}, consumerTag -> {});
```

Common mistakes in projects:

- A consumer receives a message on `consumerChannel`, but a helper `ack(long tag)` creates a new channel via `connection.createChannel()`.
- A global singleton `Channel` is configured and another consumer inadvertently uses it to ack.
- Passing `deliveryTag` to another service over HTTP/Kafka/DB and trying to ack using a new connection/channel.
- A Spring listener already receives a `Channel` parameter, yet the code calls `connectionFactory.createConnection().createChannel()` to ack.
- After reconnect/recovery, retaining a tag from an old callback and attempting to ack once the channel context has changed.

To prevent bugs, pass a **delivery-bound ack action** or keep the `(channel, deliveryTag)` pair within the appropriate processing scope. **Never persist the tag** into a DB as a durable event ID.

## 6. Why Do Double Ack and `multiple = true` Also Cause Errors?

### 6.1. Double Ack

```java
long tag = delivery.getEnvelope().getDeliveryTag();

channel.basicAck(tag, false); // First time: valid
channel.basicAck(tag, false); // Wrong: delivery already acked
```

The second ack can cause the broker to close the channel with `PRECONDITION_FAILED - unknown delivery tag ...`. A subtler variant:

```java
try {
    processBusiness(message);
    channel.basicAck(tag, false);
} catch (Exception e) {
    // DANGEROUS: if basicAck above failed due to I/O/timeout,
    // attempting basicNack with the same tag may cause duplicate errors or ambiguous ack/nack.
    channel.basicNack(tag, false, true);
}
```

Separate **business processing exceptions** from **ack/nack sending exceptions**. Each delivery must go through **a single terminal decision** per application policy: ack, nack, or reject. Subsequent connection errors are handled at the connection/consumer lifecycle level.

### 6.2. `multiple = true`: Cumulative Channel Acknowledgement

Suppose channel A currently has these unacknowledged deliveries:

| Delivery tag | Processing Status | Safe to Ack? |
| ---: | --- | --- |
| 41 | Completed | Yes |
| 42 | Writing to DB | Not yet |
| 43 | Completed | Yes |

Calling `channelA.basicAck(43, true)` does **not only** ack 43; it acks every **unacknowledged tag ≤ 43** on A, including **42 which is still in progress**. If the application crashes before the DB finishes 42, message 42 may not be redelivered and work is lost.

Use `basicAck(43, false)` if you are only certain message 43 is complete. Use `multiple = true` only when guaranteed that **all outstanding deliveries up to that tag have finished** and no other callback/worker is acking the same range.

### 6.3. Multiple Consumers on the Same Channel

On a channel, tags belong to the **channel**, not individually to a consumer. If consumer A receives tag 10 and consumer B receives tag 11 on the **same channel**, `basicAck(11, true)` can acknowledge tag 10 even though consumer A has not finished processing it. Distinguishing `consumerTag` does not make `multiple=true` any safer.

Common practice: **one channel per consumer processing independent work**, using `basicAck(tag, false)` to keep delivery ownership clear.

## 7. Multiple Threads, Multiple Channels, and Asynchronous Processing

### 7.1. Resource Organization

```text
                      TCP Connection (shared)
                               |
                   +-----------+-----------+
                   |                       |
               Channel A               Channel B
                   |                       |
            Consumer worker-A       Consumer worker-B
                   |                       |
              process(A)              process(B)
                   |                       |
           A.basicAck(tagA)        B.basicAck(tagB)
```

- A **Connection** can be shared across multiple channels; creating a new connection per message is expensive.
- A **Channel** is stateful. The Java Client recommends avoiding arbitrary concurrent sharing across threads; one long-lived channel per consumer/worker is easy to maintain.
- A consumer callback may run on a **Java Client dispatcher thread**, different from the thread that created the channel. This is normal; the callback acks via the **consumer's exact channel**.
- Deliveries on the same channel are dispatched in order, whereas different channels can run in parallel. Do not assume global ordering across channels.

### 7.2. Offloading Callback Work to a Thread Pool

Anti-pattern example:

```java
// UNSAFE if background work is unfinished while callback acks immediately.
channel.basicConsume(queue, false, (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();
    workerPool.submit(() -> updateDatabase(delivery.getBody()));
    channel.basicAck(tag, false); // WRONG: DB may still be running!
}, consumerTag -> {});
```

If a thread pool is needed, you must **wait for the task to complete** before acking, ensuring the business transaction succeeded. Acking from another thread can be acceptable in certain Java Client designs **if you still use the exact channel and `multiple = false`** while safely synchronizing channel operations. Cumulative `multiple=true` acks from asynchronous workers risk **double acks / premature completion**.

A safer design for channel ownership:

1. Each consumer keeps its own channel, with prefetch limiting in-flight messages.
2. The callback places the payload and tag into a bounded work queue; it **does not ack on submit**.
3. A worker completes the DB transaction and posts `SUCCESS` / `RETRYABLE` / `INVALID` to an ack coordinator.
4. A single dedicated ack/nack loop for **that channel** sends `basicAck(tag, false)` on success, or `basicNack`/`basicReject` per error policy.
5. On channel shutdown/recovery, invalidate outcomes of old deliveries no longer belonging to the current delivery session; rely on redelivery and idempotency to recover.

This prevents two workers from acking the same tag or acking before business logic ends. However, races between shutdown and completion must still be handled; no thread pool design makes a delivery tag stable across connections.

### 7.3. Why Not Create a New Channel Just to Ack from a Worker?

```java
workerPool.submit(() -> {
    try (Channel newChannel = connection.createChannel()) {
        updateDatabase(body);
        newChannel.basicAck(tagFromOldChannel, false); // WRONG
    }
});
```

A thread pool may use different threads, **but the channel that received the delivery must still be preserved**. Each new channel has its own delivery tag counter; acking on it has no relation to messages received on the old channel.

## 8. Disconnection, Automatic Recovery, and Redelivery

### 8.1. If DB Commits but Ack Never Reaches the Broker

```mermaid
sequenceDiagram
    participant R as RabbitMQ
    participant C as Java Consumer
    participant DB as Database
    R->>C: Deliver message M, deliveryTag=73
    C->>DB: Update order
    DB-->>C: COMMIT OK
    Note over C,R: Connection drops before RabbitMQ receives ack
    R-->>R: Requeue unacknowledged delivery
    R->>C: Redeliver M after reconnect
    C->>DB: Check eventId (already processed)
    DB-->>C: Already present -> skip duplicate mutation
    C->>R: Ack NEW delivery tag
```

Consumer acknowledgement provides **at-least-once** delivery under common failure modes: a message can be redelivered after work committed if the ack was lost. Therefore:

- Include a unique **eventId** or business key in the payload; persist it in a deduplication table within the same processing transaction.
- When encountering an already-processed event, **ack the new delivery** after verifying idempotency, without mutating the DB again.
- `Envelope.isRedeliver()` is a useful indicator, but **not** an absolute deduplication mechanism; rely on durable business IDs.
- Never store delivery tags as idempotency keys because tags can be reused on other channels and change after reconnects.

### 8.2. Automatic Recovery Does Not Allow Reusing Old Tags

Modern RabbitMQ Java Client versions support automatic recovery of connections, channels, topology, and consumers on connection loss (enabled by default since client 4.0). After recovery, the broker resets delivery tag counters. The Java Client **translates delivery tags** and **drops acknowledgements carrying stale tags** rather than sending them over the recovered channel.

That **does not mean** the old ack succeeded. Unacknowledged messages may be redelivered by the broker. For long-running tasks, tie asynchronous completion to the delivery/consumer lifecycle; if the channel was lost and recovered, do not treat a late ack as having completed the work.

Important: **protocol errors that close a channel**, such as `PRECONDITION_FAILED - unknown delivery tag`, **do not trigger automatic connection recovery** like a network outage does. Fix the double-ack or wrong-channel bug and establish a strategy to recreate closed consumers/channels.

### 8.3. Configure Bounded Retries

`basicNack(tag, false, true)` is an **immediate requeue**; the message can return to a failing consumer and cause a CPU/network spin loop. A better operational strategy:

- Distinguish **transient errors** (DB timeout, upstream unavailable) from **permanent errors** (bad schema, missing required field).
- Limit retry attempts with an explicit retry policy. Use retry queues with TTL/DLX for backoff, or an equivalent mechanism depending on topology.
- Route exhausted messages to a DLQ/quarantine for analysis; confirm completion of the retry flow only when durable handling exists.
- With **quorum queues**, consider delivery limits and quorum queue dead-lettering; never treat infinite requeue as safe behavior.

## 9. Spring AMQP: Ack Using the Channel Provided to the Listener

In Spring AMQP, `@RabbitListener` can accept `com.rabbitmq.client.Channel` as a parameter. When configured with `AcknowledgeMode.MANUAL`, you must ack/nack on **the exact channel passed in by the framework**.

Spring AMQP example with a dedicated container factory:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RabbitConsumerConfiguration {
    @Bean
    SimpleRabbitListenerContainerFactory manualAckContainerFactory(
            ConnectionFactory springConnectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(springConnectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(10);
        return factory;
    }
}
```

Listener:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrderManualAckListener {

    @RabbitListener(
        queues = "orders.work",
        containerFactory = "manualAckContainerFactory"
    )
    public void consume(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            processOrder(message.getBody()); // complete business transaction
        } catch (InvalidPayloadException e) {
            channel.basicReject(tag, false); // DLX if configured
            return;
        } catch (TransientProcessingException e) {
            channel.basicNack(tag, false, true); // requires bounded retry
            return;
        } catch (RuntimeException e) {
            channel.basicNack(tag, false, false); // DLX if configured
            return;
        }

        channel.basicAck(tag, false);
    }

    private void processOrder(byte[] payload) {
        // Replace with idempotent processing; throw business exceptions on failure.
    }

    static class InvalidPayloadException extends RuntimeException {}
    static class TransientProcessingException extends RuntimeException {}
}
```

Points to remember:

- `org.springframework.amqp.rabbit.connection.ConnectionFactory` configures the container; `com.rabbitmq.client.Channel` is used to ack in the callback. Do not confuse Spring's `ConnectionFactory` with the native client's `com.rabbitmq.client.ConnectionFactory`.
- `message.getMessageProperties().getDeliveryTag()` belongs to **the channel delivering that message**. Spring supplies the right channel via `consume(..., Channel channel)`.
- The listener **must not open another channel** just to call `basicAck`.
- If processing asynchronously or using a retry interceptor, align with manual ack and container exception behavior to avoid double acks; inspect the listener configuration in use.
- In the example, `requeue=true` only demonstrates the API; production needs bounded retries to prevent hot loops. Unhandled exceptions must have a clear policy for unacknowledged state and container lifecycle.

## 10. System Observability and Troubleshooting

### 10.1. Symptoms and Causes

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `PRECONDITION_FAILED - unknown delivery tag N` | Acked on a different channel, double ack, wrong batch ack, or stale tag | Log `channelNumber` + tag + consumerTag; trace where `basicConsume` and ack happen |
| Channel abruptly closes after `basicAck` | Broker detected a protocol exception | Inspect shutdown reason, fix bug, and recreate consumer/channel appropriately |
| `messages_unacknowledged` grows indefinitely | Missing ack/nack branch on exception; slow handler; callback only submits async | Add explicit terminal handling, monitor DB latency, tune prefetch |
| A message loops continuously | `basicNack(tag, false, true)` without backoff/limit | Delayed retry, DLQ, alerts, and distinguish permanent errors |
| An event is processed twice | DB committed before ack, connection dropped or consumer crashed | Upsert/idempotency by `eventId`; ack new delivery on redelivery |
| Acking one message accidentally drops others | `basicAck(tag, true)` while lower-tag deliveries are still running | Use `multiple=false` unless controlling the entire range |
| Worker ack fails after reconnect | Old worker completion arrived after recovery | Discard stale completions; never persist delivery tags; handle redelivery |
| High prefetch does not increase throughput | DB bottleneck, CPU bound, slow synchronous callback | Measure latency, optimize processing, configure prefetch to real capacity |

### 10.2. Useful Logging

At receipt and acknowledgement time, log with consistent context:

```text
RECEIVED eventId=evt-203 orderId=O-203 consumer=orders-worker-1
         channel=4 deliveryTag=121 redelivered=false
COMMITTED eventId=evt-203 transaction=tx-982
ACK_SENT eventId=evt-203 channel=4 deliveryTag=121 multiple=false
```

In the Java Client, `channel.getChannelNumber()` can log the **channel number**. This number helps diagnose within the current connection; it does **not** replace connection/channel identity when investigating across reconnects. Include application instance, connection name, consumerTag, and correlation ID for full traceability. Avoid logging payloads containing sensitive data.

Do not interpret `ACK_SENT` as RabbitMQ having returned a separate success confirmation for `basicAck`: AMQP consumer ack has no synchronous per-ack success reply. When connectivity drops right around sending ack, the application cannot be sure whether the broker received it. Idempotency handles that uncertainty.

### 10.3. Checking in the Management UI

In the **Queues and Streams** view of RabbitMQ Management:

1. Select `orders.work` and observe `Ready`, `Unacked`, consumer count, and deliver/ack rates.
2. Publish a valid message; after DB commit and `basicAck`, the unacked count returns to normal.
3. Trigger a business error in a test environment; verify the `nack/reject` branch executes per policy and the message reaches the DLQ if configured.
4. Deliberately use the wrong channel in an isolated test; observe `unknown delivery tag` logs and the closed channel state. Never run channel-breaking tests on production.
5. Drop the connection before ack, recover, and verify that the duplicate event does not modify the DB twice.

## 11. Practice Lab: Verifying Exact Channel and Ack Timing

**Prerequisites:** Running RabbitMQ, Java Client dependency `com.rabbitmq:amqp-client`, `orders.work` queue, and (if storing errors) consistent DLX/DLQ setup.

| Test | Action | Expected Result |
| --- | --- | --- |
| T1 — Success | Publish valid payload; DB processing succeeds | Acked on receiving channel; no remaining unacked |
| T2 — Wrong channel | Receive on A, attempt ack on B in test env | Cannot ack A; triggers `unknown delivery tag` / B closes |
| T3 — Double ack | Ack the same tag twice in test env | Detects protocol error; fix so only one terminal decision runs |
| T4 — Transient error | Simulate DB timeout, use bounded retry policy | Message retried per topology, no infinite loop |
| T5 — Permanent error | Invalid payload, reject without requeue | Message goes to DLQ if configured, or dropped per policy |
| T6 — Crash after commit | DB commits, kill consumer before ack | Message may redeliver; idempotency prevents duplicate update |
| T7 — Two consumers | Two channels on same connection, each receiving messages | Each tag acked by its respective consumer's channel |
| T8 — Async worker | Simulate slow task, ensure callback does not ack prematurely | Ack after commit; `multiple=false` avoids acking unfinished work |

**Completion criteria:** A learner can explain from logs **which channel owns the delivery**, **whether business processing succeeded**, **whether exactly one ack/nack/reject was sent**, and **how duplicate processing is prevented if redelivered**.

## 12. Self-Check Questions

1. **Channel A receives delivery tag 15. Can you call `channelB.basicAck(15, false)`?** No. Tags are scoped to A; 15 on B does not represent A's delivery.
2. **Does `basicAck(tag, false)` mean `requeue=false`?** No. The `false` parameter of `basicAck` is `multiple=false`.
3. **Why must you wait for DB commit before acking?** Acking before commit can let the broker consider the message processed even if the DB fails to save.
4. **If you ack after commit, why is idempotency still needed?** The connection can drop between commit and the broker receiving the ack, leading to redelivery.
5. **Is it valid for a callback to submit a task to a pool and ack immediately?** No, unless the task has already finished; the DB operation may fail after the ack.
6. **What does `basicAck(50, true)` do?** Acks all unacknowledged deliveries with tag ≤ 50 on **that exact channel**.
7. **Is a callback running on a dispatcher thread different from the channel-creating thread always wrong?** No. What matters is using the right channel, safe concurrency management, and no double acks.
8. **Can a delivery tag be used to prevent duplicate processing after reconnect?** No. Use a durable business key such as `eventId`.

## 13. Key Takeaways for Production

- Enable manual ack with **`autoAck=false`** and acknowledge **after processing succeeds**.
- Retrieve the tag from **`delivery.getEnvelope().getDeliveryTag()` of the current callback**.
- Always ack/nack/reject on **the exact channel that received the delivery**; never open another channel to acknowledge.
- Prefer **`basicAck(tag, false)`** when processing independently or asynchronously; only batch-ack when all earlier deliveries have completed.
- Design retries, DLQ, prefetch, recovery, and **idempotency** together; prepare for redelivery and duplicate processing at the business layer.
- Distinguish consumer acks from publisher confirms and database transactions: each mechanism protects a different leg.

## References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tag scope, ack/nack/reject, multiple, requeue, redelivery, and prefetch.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): creating channels, DeliverCallback, thread safety, manual ack, and automatic recovery.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, connection recovery, and monitoring.
- [RabbitMQ — Work Queues (Java tutorial #2)](https://www.rabbitmq.com/tutorials/tutorial-two-java): manual consumer example, acknowledgements, and load distribution.

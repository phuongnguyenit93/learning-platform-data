# `basic.get` and the Limitations of Fetching Individual Messages in RabbitMQ

## 1. Lesson Objectives

In the **Message Consuming** chapter, learners typically encounter two ways of consuming messages with **AMQP 0-9-1**:

- **`basic.get`**: the application **actively asks the broker once** whether a queue has a ready message, and receives at most **one** message.
- **`basic.consume`**: the application **registers a long-lived consumer**; the broker proactively pushes deliveries to the consumer whenever messages are ready and capacity is available.

Both can use acknowledgements. However, `basic.get` **is not a simpler version of `basic.consume` meant to be run in an infinite loop in production**. It incurs an extra request–response round trip for every fetch, wasting resources especially when the queue is frequently empty. RabbitMQ recommends preferring **long-lived consumers** for most workloads.

This lesson belongs to module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: building asynchronous messaging systems with exchanges, queues, bindings, routing, and Java/Spring AMQP, combined with publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

After this lesson, you will be able to:

1. Interpret `basic.get`, `basic.get-ok`, and `basic.get-empty` using a sequence diagram.
2. Use `Channel#basicGet(queue, autoAck)`, read `GetResponse`, and handle `null` responses.
3. Choose automatic or manual acknowledgement, and use `basicAck`/`basicNack` with the right delivery tag and channel.
4. Analyze limitations in latency, throughput, busy polling, empty polls, delivery order, and scalability.
5. Explain why **QoS prefetch does not apply to `basic.get`**, even when `autoAck=false`.
6. Compare `basic.get` with `basic.consume` and Spring AMQP `RabbitTemplate.receive` / `@RabbitListener`.
7. Design experiments, observe broker metrics, and choose the right approach when building reliable consumers.

> **Scope:** This lesson focuses on RabbitMQ **AMQP 0-9-1**. Some APIs in the Stream Protocol, MQTT, or AMQP 1.0 do not have field-for-field equivalent operations, so do not mix their semantics.

## 2. Quick Overview: How Does `basic.get` Work?

Suppose a publisher sends an `order.created.v1` event through exchange `orders.events`, and a binding routes it to queue `billing.orders.q`. A Java worker wants to fetch one message to process immediately when requested.

The `basic.get` flow:

```mermaid
sequenceDiagram
    participant W as Java worker
    participant B as RabbitMQ broker
    participant Q as billing.orders.q
    W->>B: basic.get(queue="billing.orders.q", noAck=false)
    B->>Q: Check Ready messages
    alt A Ready message exists
        Q-->>B: Fetch one message
        B-->>W: basic.get-ok + envelope/properties/body
        Note over W: Process and commit business work
        W->>B: basic.ack(deliveryTag)
    else No Ready message
        B-->>W: basic.get-empty
        Note over W: Java client returns null
    end
```

**Each call corresponds to one synchronous query.** The broker does not hold a `basic.get` open waiting for a new message. If the queue is empty at check time, the broker returns `basic.get-empty` immediately; to check again, the application **must send a new call**.

Results:

| Broker side | RabbitMQ Java client side | Meaning |
| --- | --- | --- |
| `basic.get-ok`, with message | Non-`null` `GetResponse` | Fetched **one** delivery |
| `basic.get-empty` | `null` | At check time, no message was ready to fetch |
| Queue does not exist in vhost | Exception/protocol error; channel usually closes | **Not the same** as an empty queue |
| Connection error, closed channel, or broker unresponsive | Exception/timeout depending on case | Delivery status may be uncertain |

If a message is in the **Unacked** state on another consumer, it is no longer a Ready message for a new `basic.get` call. Thus `null` **does not prove all messages have been processed**.

### One Call, One Message

```java
GetResponse response = channel.basicGet("billing.orders.q", false);
```

- The first parameter is the **queue name** in the connection's vhost, not an exchange name.
- The second parameter is `autoAck`. With `false`, you must acknowledge or reject the delivery afterward.
- The result is **at most one** message, or `null`.
- There is no `consumerTag` for a long-lived subscription, because `basic.get` does not register a consumer.
- The received message has **body, BasicProperties, and Envelope**, similar to much of the information in a `basic.consume` delivery.

Do not call `basic.get` directly on an exchange or with a routing key. Routing happens **earlier**, when the publisher sends the message to an exchange and the broker selects queues via bindings.

## 3. What Does `GetResponse` Contain?

When a message is available, the RabbitMQ Java client returns `com.rabbitmq.client.GetResponse`.

```java
GetResponse response = channel.basicGet("billing.orders.q", false);

if (response == null) {
    System.out.println("No Ready message right now");
} else {
    byte[] body = response.getBody();
    AMQP.BasicProperties properties = response.getProps();
    Envelope envelope = response.getEnvelope();
    int remaining = response.getMessageCount();

    System.out.println("messageId=" + properties.getMessageId());
    System.out.println("type=" + properties.getType());
    System.out.println("exchange=" + envelope.getExchange());
    System.out.println("routingKey=" + envelope.getRoutingKey());
    System.out.println("redelivered=" + envelope.isRedeliver());
    System.out.println("ready-after-this-get≈" + remaining);
    System.out.println("body-bytes=" + body.length);
}
```

Related imports: `com.rabbitmq.client.GetResponse`, `com.rabbitmq.client.AMQP`, and `com.rabbitmq.client.Envelope`.

| Component | API | Purpose |
| --- | --- | --- |
| Body | `getBody()` | Payload as bytes; decode per contract |
| Message properties | `getProps()` | `contentType`, `messageId`, `correlationId`, `headers`, `type`, etc. |
| Exchange routed from | `getEnvelope().getExchange()` | Inspect routing source |
| Routing key | `getEnvelope().getRoutingKey()` | Inspect routing key used by publisher |
| Delivery tag | `getEnvelope().getDeliveryTag()` | Ack/nack on the **exact channel** that received it |
| Redelivery flag | `getEnvelope().isRedeliver()` | Indicates this may be a redelivery |
| Message count | `getMessageCount()` | Snapshot estimate of Ready messages remaining after this get |

### `getMessageCount()` Is Not a Stable Count

Suppose `getMessageCount() = 4`. That **does not promise** subsequent calls will fetch exactly four messages because:

- Another publisher may have just added a message.
- Another consumer may fetch and ack one.
- Messages may expire, be dropped due to max-length, or move via DLX.
- An unacked message may be requeued.
- The queue/cluster may be failing over or experiencing consumer changes.

`getMessageCount()` reflects the moment the broker replied `basic.get-ok`; **do not use it as a transactional batch termination condition or exact backlog statistic**. For overall visibility, check per-queue metrics `messages_ready` and `messages_unacknowledged`, keeping in mind they change continuously.

### `redelivered=true` Does Not Prove Processing Happened

If `isRedeliver()` returns `true`, the message was previously delivered and may have been returned to the queue. This flag **does not indicate whether a business transaction committed**. Consumers still need idempotency based on `messageId`/event ID or a business key.

## 4. Two Acknowledgement Modes for `basic.get`

The `autoAck` parameter is a **reliability** choice, not merely a performance optimization.

### 4.1. `autoAck=true`: Broker Considers the Delivery Finished

```java
GetResponse response = channel.basicGet("jobs.pending.q", true);
```

If a message is present, the broker treats it as acknowledged upon delivery in this mode. The application **does not send `basicAck`**.

Advantage: fewer protocol operations, suitable for reading disposable data or very simple checks. However, if the process crashes, deserialization fails, or the database transaction fails after the delivery was sent, the message **will not be automatically redelivered by the broker** because it is already considered acked.

**Do not choose automatic ack for orders or payments just to write shorter code.**

### 4.2. `autoAck=false`: Manual Acknowledgement

```java
GetResponse response = channel.basicGet("jobs.pending.q", false);

if (response != null) {
    long tag = response.getEnvelope().getDeliveryTag();

    try {
        processAndCommit(response.getBody());
        channel.basicAck(tag, false);
    } catch (Exception ex) {
        channel.basicNack(tag, false, true);
        // Requeued in this example; production needs error classification and bounded retries.
    }
}
```

This is a **code snippet**: `processAndCommit` is a business-processing method you must implement yourself.

- `basicAck(tag, false)` acknowledges the delivery with that tag, **not a batch ack**.
- `basicNack(tag, false, true)` rejects and **allows requeue**.
- `basicNack(tag, false, false)` rejects **without requeue**; if the queue has an appropriate DLX configured, the message can be dead-lettered, otherwise it may be discarded.
- `basicReject(tag, requeue)` is the single-delivery variant; `basicNack` also supports `multiple`.

When `autoAck=false`, the fetched message becomes **Unacked** on the channel until handled. If the channel/connection drops before the ack reaches the broker, unacked messages are usually **requeued automatically**. Because a network failure can occur between **DB commit** and **ack**, the business effect may have already occurred while the message is still redelivered.

**Consequence:** an **idempotent** consumer is required—do not promise "exactly-once" processing solely through manual ack.

### 4.3. Delivery Tags Are Scoped to the Channel

Each delivery received via `basic.get` or `basic.consume` carries a delivery tag assigned by the broker on the **receiving channel**. You must ack/nack **on the same channel**.

```java
// Wrong: message fetched on channelA but acked on channelB.
GetResponse response = channelA.basicGet("jobs.pending.q", false);
if (response != null) {
    channelB.basicAck(
        response.getEnvelope().getDeliveryTag(), false);
}
```

Using the wrong scope or acking a tag twice can cause `PRECONDITION_FAILED - unknown delivery tag`, closing the channel. Do not store a delivery tag in a database intending to ack after reconnecting: a new connection/channel has a **new tag scope**. When processing after a reconnect, read the fresh delivery and use its new tag.

### 4.4. Avoid Infinite Hot Requeues

When a consumer encounters a "poison message" (invalid JSON, failed validation), the loop:

```text
basic.get → processing error → basic.nack(requeue=true)
        → immediate basic.get again → same message → fails again ...
```

can create a **requeue/redelivery loop**, wasting CPU and bandwidth and starving other messages. Distinguish between:

- **Transient errors:** downstream timeout/overload → delay, backoff, bounded retries.
- **Permanent errors:** invalid schema/unprocessable → nack without requeue and route to DLX if configured.
- **Unknown errors:** preserve event ID, structured logs, safe state, and decide based on evidence.

With quorum queues, there may be a **delivery limit** and specific dead-letter policies; never rely on infinite nack/requeue as a reliability strategy.

## 5. Why Is `basic.get` Unsuitable for Continuously Running Consumers?

### 5.1. One Request–Response Round Trip per Message

In `basic.consume`, the client sends a subscription request **once**, and the broker pushes deliveries asynchronously to the consumer. Conversely, each `basic.get` requires the broker to receive the query command and reply with `get-ok` or `get-empty`.

```mermaid
flowchart TB
    subgraph GET["Polling: basic.get"]
      G1["basic.get"] --> G2["get-ok or get-empty"]
      G2 --> G3["App decides to query again"]
      G3 --> G1
    end
    subgraph CONSUME["Long-lived: basic.consume"]
      C1["basic.consume (subscribe once)"] --> C2["Broker proactively sends basic.deliver"]
      C2 --> C3["Process + basic.ack"]
      C3 --> C2
    end
```

The cost of polling includes:

1. Client ↔ broker **round trip** for every fetch.
2. Broker overhead to process the command and build the response.
3. `get-empty` responses when the queue is empty, doing no useful work.
4. Synchronous blocking in the application flow: waiting for a reply just to know if a message exists.
5. Having to write polling schedules, backoff, shutdown, reconnect, and error tracking manually.

Running an unthrottled `basicGet` loop can generate huge numbers of empty requests. Switching from a tight loop to sleeping reduces request volume but introduces **detection latency for new messages**.

### 5.2. The Trade-Off Between Latency and Resource Usage

| Strategy | When queue is empty | When a new message arrives | Trade-off |
| --- | --- | --- | --- |
| Continuous tight polling | Many `get-empty` calls | Can be seen quickly | Wastes CPU/network/broker; avoid |
| Poll every 5 seconds | Fewer empty requests | May wait nearly 5 seconds | Higher latency; depends on interval |
| Poll with exponential backoff | Reduces load when empty long | Higher latency after consecutive empties | Must balance backoff against SLA |
| Long-lived `basic.consume` | No repeated polling commands | Broker pushes delivery when ready | Requires managing consumer lifecycle, callbacks, and concurrency |

**Qualitative example:** If a job arrives right after a queue check, a polling worker only sees it on the **next check**. A long-lived consumer can receive the delivery immediately when the message arrives and credit/capacity is available.

### 5.3. Adding More Pollers to "Speed Up" Easily Increases Overhead

Multiple instances calling `basic.get` on the same queue compete for messages (each message goes to one consumer/poller at a time), but total **empty polls and round trips** also multiply. Opening more connections and channels does not solve the fundamental limitation; it adds socket, memory, and management overhead.

If high consumer throughput is the goal, prefer **multiple long-lived consumers with manual ack, proper prefetch, and concurrency**, measuring database bottlenecks and actual processing time.

## 6. Important: `basic.qos` / Prefetch **Does Not Apply** to `basic.get`

This is a technical distinction well worth remembering.

In RabbitMQ, `basic.qos(prefetchCount)` controls how many **unacked consumer subscription deliveries** the broker pushes to the application. **QoS prefetch has no effect on messages fetched with `basic.get`**, **even when `autoAck=false`**.

Example:

```java
channel.basicQos(1);

GetResponse first = channel.basicGet("jobs.pending.q", false);
GetResponse second = channel.basicGet("jobs.pending.q", false);
GetResponse third = channel.basicGet("jobs.pending.q", false);

// If Ready messages remain in the queue, all three calls can return messages
// even though first is unacked and prefetchCount = 1.
```

**Do not assume** `basicQos(1)` causes subsequent `basicGet` calls to block, return null, or wait for an ack. With a pull API, the application itself is responsible for **limiting how many Unacked messages it holds**.

Options when you still must use `basic.get`:

- Call `basicGet` next only after the current message is processed and acked/nacked; or
- Use a semaphore/counter of active tasks and call `basicGet` only when capacity remains; or
- Switch to `basic.consume` if you want the broker to throttle delivery flow via prefetch.

### Practical Consequence Example

An application sets `basicQos(10)` and launches 200 tasks, each calling `basicGet(queue, false)` on separate channels without acking immediately. **There is no automatic "only 10 Unacked messages" limit** for this get mechanism.

Possible impacts:

- Many messages held in `Unacked` state.
- Increased broker memory and retained state.
- Reduced availability of those messages to other consumers.
- When the connection drops, massive batch requeues.
- Quorum queues may experience additional storage/replication load.

If you want the broker to dispense messages according to processing capacity and control in-flight concurrency, a consumer subscription with prefetch is the better choice.

## 7. Complete Java Lab: Fetch One Message, Ack, and Observe Empty State

The lab below uses the **RabbitMQ Java client** (`com.rabbitmq:amqp-client`) and Java 17+. It assumes RabbitMQ runs locally at `localhost:5672` with permission to declare queues in the target vhost.

To prevent the experiment from **consuming leftover messages from prior exercises**, the example uses a **server-named, non-durable, exclusive** queue belonging only to the current connection, automatically deleted when the connection closes. This is purely a lab choice—**do not use an exclusive reply queue as a production business queue**.

### 7.1. Maven Setup

Add the dependency to your existing Java project's `pom.xml`:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
</dependency>
```

This version is an **example**; use a version aligned with your application and project dependency policy.

### 7.2. Complete Java Program

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public class BasicGetOneShotDemo {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(
                System.getenv().getOrDefault("RABBITMQ_USER", "guest"));
        factory.setPassword(
                System.getenv().getOrDefault("RABBITMQ_PASSWORD", "guest"));

        try (Connection connection = factory.newConnection("basic-get-demo");
             Channel channel = connection.createChannel()) {

            // Lab: temporary server-named queue owned solely by this connection.
            // autoDelete=false because no consumer is registered;
            // exclusive=true ensures the queue is deleted when connection closes.
            String queueName = channel.queueDeclare(
                    "", false, true, false, null).getQueue();

            System.out.println("Temporary queue = " + queueName);

            // Publish an event via default exchange (routing key = queue name).
            String messageId = UUID.randomUUID().toString();
            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .messageId(messageId)
                            .type("order.created.v1")
                            .build();

            String json = "{\"orderId\":\"ORD-1001\"}";
            channel.confirmSelect();
            channel.basicPublish(
                    "", queueName, true, props,
                    json.getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);

            // Fetch once, manual ack.
            GetResponse response = channel.basicGet(queueName, false);

            if (response == null) {
                throw new IllegalStateException(
                        "Expected one message in lab queue");
            }

            long deliveryTag = response.getEnvelope().getDeliveryTag();
            try {
                String receivedJson = new String(
                        response.getBody(), StandardCharsets.UTF_8);

                System.out.println("Message ID = "
                        + response.getProps().getMessageId());
                System.out.println("Body = " + receivedJson);
                System.out.println("Remaining Ready after get = "
                        + response.getMessageCount());

                // Lab: treat as successful processing.
                // Production: validate + commit database before ACK.
                if (!receivedJson.contains("ORD-1001")) {
                    throw new IllegalArgumentException("Unexpected body");
                }

                channel.basicAck(deliveryTag, false);
                System.out.println("ACK sent");
            } catch (Exception processingFailure) {
                // Lab: return to queue. Production must use bounded retries.
                channel.basicNack(deliveryTag, false, true);
                throw processingFailure;
            }

            // Second call: queue is now empty so returns null immediately.
            GetResponse empty = channel.basicGet(queueName, false);
            System.out.println("Next basicGet empty? " + (empty == null));
        }

        // Closing connection removes the temporary exclusive queue.
    }
}
```

**Expected output** (queue name and message ID are generated randomly):

```text
Temporary queue = amq.gen-...
Message ID = ...
Body = {"orderId":"ORD-1001"}
Remaining Ready after get = 0
ACK sent
Next basicGet empty? true
```

In the example, the publisher and receiver share a single channel for minimal demonstration; the two operations execute sequentially. In real systems, publisher and consumer responsibilities are typically separated and channels are managed safely apart.

**Why use publisher confirms here?** To know the broker processed the publish before the demo calls get; it does not replace consumer ACK. With a non-durable lab queue, confirms **do not make the queue/message durable**.

### 7.3. Experimenting with Manual Ack and Redelivery

Try replacing `channel.basicAck(deliveryTag, false)` with:

```java
channel.basicNack(deliveryTag, false, true);
```

Then call `basicGet` again:

```java
GetResponse again = channel.basicGet(queueName, false);
if (again != null) {
    System.out.println("redelivered = "
            + again.getEnvelope().isRedeliver());
    channel.basicAck(
            again.getEnvelope().getDeliveryTag(), false);
}
```

You can observe the message returning and the `redelivered` flag. However, exact ordering/immediate availability depends on queue state and delivery contention; never design production code assuming "after nack, the very next get is guaranteed to return the exact same message".

### 7.4. Testing Empty and Nonexistent Queues

- **Empty queue:** `basicGet(queueName, false)` returns `null`.
- **Nonexistent queue:** calling `basicGet("queue.that.does.not.exist", false)` can cause `NOT_FOUND (404)`, and the broker closes the channel.
- **No consumers:** `list_queues consumers` can display `0` while `basicGet` still retrieves messages because it **does not register a subscription**.

Always use a **new channel** after a channel-level protocol exception; do not continue calling ack/get on a closed channel.

## 8. Controlled Polling: If You Must Use `basic.get`

In some workloads, an application only wants to check a queue on user demand or on a fixed schedule rather than running a continuous consumer. In that case `basic.get` may fit, provided it has **bounds and stopping conditions**.

### 8.1. Bounded Polling Pattern

```java
// Code snippet: assumes channel is open, queue exists,
// process(byte[]) executes business logic idempotently.
int emptyChecks = 0;
final int maxEmptyChecks = 8;
long delayMillis = 200;

while (!Thread.currentThread().isInterrupted()
       && emptyChecks < maxEmptyChecks) {

    GetResponse item = channel.basicGet("jobs.pending.q", false);

    if (item == null) {
        emptyChecks++;
        Thread.sleep(delayMillis);
        delayMillis = Math.min(delayMillis * 2, 2_000L);
        continue;
    }

    emptyChecks = 0;
    delayMillis = 200;

    long tag = item.getEnvelope().getDeliveryTag();
    try {
        process(item.getBody());
        channel.basicAck(tag, false);
    } catch (Exception problem) {
        // Avoid immediate infinite loops on failing messages:
        // use an appropriate DLX/retry scheduler for production.
        channel.basicNack(tag, false, false);
    }
}
```

This pattern only illustrates **backoff and limiting empty checks**. It does not solve downstream timeouts, shutdown with Unacked messages, transaction management, metrics, or deciding between DLX and dropping messages.

**Safety note:** If code calls `basicNack(..., false, false)` on a queue **without a DLX**, messages can be dropped. Use this only when the system has an explicit error-handling strategy; do not copy verbatim for payment processing.

### 8.2. Scheduled Polling vs. Infinite Loops

You can use a scheduled job:

```text
Once per hour:
    open/reuse connection safely
    fetch at most N messages using basic.get
    commit business work + ack each message
    stop after N items or K consecutive empty checks
```

This suits **bounded** admin/batch tasks. Do not create a new connection on a schedule for every `basic.get`; manage and reuse connections/channels over the application lifecycle.

### 8.3. If You Need to Wait for Messages, Do Not Use a Tight Get Loop

`basic.get` **has no "wait up to 10 seconds for a new message" parameter at the AMQP request level**. A get call checks current state and returns immediately.

To wait for messages without empty polling overhead, switch to **`basic.consume`** or a framework API that uses a consumer subscription to wait. With Spring AMQP, see the dedicated notes in the next section.

## 9. Replacing with `basic.consume` for Continuous Processing

### 9.1. How It Works

```mermaid
sequenceDiagram
    participant C as Java consumer
    participant B as RabbitMQ
    C->>B: basic.qos(prefetch=10)
    C->>B: basic.consume(queue, autoAck=false)
    B-->>C: basic.consume-ok (consumerTag)
    loop While queue has messages and consumer has credit
        B-->>C: basic.deliver + body/properties
        C->>C: Validate, process, commit
        C->>B: basic.ack(deliveryTag)
    end
    C->>B: basic.cancel (on shutdown)
```

A consumer subscription maintains state on the broker so the broker sends deliveries when messages arrive, without requiring a new `basic.get` for every message.

### 9.2. Java Callback Consumer Example

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public class LongLivedConsumerDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        Connection connection = factory.newConnection("billing-consumer");
        Channel channel = connection.createChannel();

        // Assumes queue is already provisioned and properly bound.
        // Prefetch takes effect with this subscription.
        channel.basicQos(10);

        channel.basicConsume(
                "billing.orders.q",
                false, // manual ACK
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();
                    try {
                        String body = new String(
                            delivery.getBody(), StandardCharsets.UTF_8);

                        // Validate + business transaction + idempotency.
                        System.out.println("Process " + body);
                        channel.basicAck(tag, false);
                    } catch (Exception failure) {
                        // Unrecoverable error: dead-letters if DLX exists.
                        channel.basicNack(tag, false, false);
                    }
                },
                consumerTag ->
                        System.out.println("Consumer cancelled: " + consumerTag)
        );

        System.out.println("Listening for messages");
        // Production service keeps process running and manages shutdown explicitly.
    }
}
```

This is a listener example; in production you must manage connection/channel lifecycle, automatic recovery, errors, and shutdown hooks. A consumer callback is not a database transaction; ack only after safe completion.

### 9.3. Key Comparison Table

| Criterion | `basic.get` | `basic.consume` |
| --- | --- | --- |
| Model | **Pull** / polling | **Push** / long-lived subscription |
| Received per call | At most **1 message** or empty | Broker delivers many messages via callbacks |
| When queue is empty | `get-empty` / Java `null` immediately | Consumer stays registered; no repeated polling needed |
| Round trip per message | Dedicated request required | No get request per delivery |
| Consumer tag / subscription | **No** subscription | Has `consumerTag` and consumer lifecycle |
| Consumer count in queue metrics | `basic.get` creates no consumer | Shows registered consumers |
| Automatic/manual ack | Both supported | Both supported |
| QoS prefetch | **No effect** | Effective per RabbitMQ semantics |
| Latency on new message | Depends on polling schedule | Broker can push immediately when consumer is ready |
| High-load capability | Inefficient, especially on empty queues | Better with proper prefetch/concurrency |
| When to use | Tests, admin tools, bounded batches, on-demand single fetch | Continuously processing workers/services |
| Error handling | Custom retry/backoff required | Callbacks/containers support lifecycle; still need business retry |

**`basic.consume` is not always faster in every scenario**: if a task runs very rarely and only needs to fetch one exact message, creating a long-lived consumer may be unnecessary. For continuously running services, however, a subscription is the better default.

## 10. Spring AMQP: Is `RabbitTemplate.receive` Like `basic.get`?

Spring AMQP provides `AmqpTemplate` / `RabbitTemplate` for receiving individual messages:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class SpringOneShotReader {
    private final RabbitTemplate rabbitTemplate;

    public SpringOneShotReader(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void checkOnce() {
        Message message = rabbitTemplate.receive("billing.orders.q");
        if (message == null) {
            System.out.println("No message ready");
            return;
        }

        System.out.println("Received bytes: " + message.getBody().length);
    }
}
```

When the **receive timeout is 0** (the default), receiving one message performs **non-blocking polling**, matching `basic.get` semantics: empty queue → returns `null`. However, there is an **important detail when setting a positive timeout**.

### 10.1. `receive(timeout)` Is Not Just Repeated `basic.get`

In modern Spring AMQP, `RabbitTemplate.receive(queueName, timeoutMillis)` or a positive `receiveTimeout` allows **waiting for a message for a period of time**. Spring uses a **temporary consumer** to wait instead of repeatedly sending `basic.get` commands.

Example:

```java
Message message = rabbitTemplate.receive(
        "billing.orders.q",
        2_000L); // Wait up to ~2 seconds.

if (message == null) {
    System.out.println("Timeout without message");
}
```

**Why not use this for a high-throughput worker?** Spring documentation notes that receiving with a positive timeout can create a new consumer **for each receive call**, making it unsuitable for high-frequency workloads. For a continuously processing service, use `@RabbitListener` or a long-lived listener container.

### 10.2. `receiveAndConvert` and the Ack Boundary

```java
Object payload = rabbitTemplate.receiveAndConvert(
        "billing.orders.q");

if (payload != null) {
    System.out.println("Decoded payload = " + payload);
}
```

`receiveAndConvert` applies the configured `MessageConverter` and returns an object; you must understand the content type/schema and deserialization risks.

**Do not confuse `RabbitTemplate.receive` with `Channel.basicGet(..., false)`.** `RabbitTemplate` manages channels, acknowledgements, and transactions per template configuration; the `receive` API does not hand you a long-lived delivery tag/channel to call `basicAck` after an arbitrary database transaction. If business logic needs **exact manual ack after commit**, use the RabbitMQ Java client with properly managed `basicGet(queue, false)` or, better yet, a Spring listener container with `AcknowledgeMode.MANUAL`/`AUTO` as appropriate.

### 10.3. Spring `@RabbitListener` for Long-Lived Consumers

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingOrderListener {
    @RabbitListener(queues = "billing.orders.q")
    public void onMessage(String payload) {
        // Validate, idempotency, and business commit.
        System.out.println("Processed " + payload);
    }
}
```

The listener container maintains consumers and can configure concurrency, prefetch, retries, requeue, and ack modes. Spring `AcknowledgeMode.AUTO` typically means the container **acks after the listener completes successfully**, **unlike AMQP auto-ack**, which delivers without waiting for application ack.

If processing needs transactional boundaries or database integration, design commit and ack order explicitly; do not assume a single annotation guarantees exactly-once.

## 11. Designing an On-Demand Batch Worker

Suppose an operations tool only fetches **up to 20 messages** per run. This is where `basic.get` can be used appropriately if properly bounded.

### Decisions Before Writing Code

1. The target queue must **exist** and the account must have `read` permission in the right vhost.
2. Fetch at most `N` messages; stop when the queue is empty.
3. Use `autoAck=false` for important data.
4. Every message must follow **validate → business write → ack**; handle errors via DLX/retry.
5. Set an **overall timeout** for the job; do not poll forever when no data exists.
6. Do not rely on `GetResponse.messageCount` to determine the exact count of messages to fetch.
7. Log `messageId`, processing time, ACK count, reject count, and empty checks.
8. Never use a single shared `Channel` concurrently across multiple threads.

### Bounded Batch Pseudocode

```text
processed = 0
empty = 0

while processed < MAX_ITEMS and job_not_cancelled:
    response = basic.get(queue, noAck=false)
    if response is empty:
        empty += 1
        stop this batch             # queue is empty at check time

    try:
        validate_and_commit_business(response.body, response.messageId)
        basic.ack(response.deliveryTag)
        processed += 1
    catch permanent_error:
        basic.reject(response.deliveryTag, requeue=false)
    catch transient_error:
        schedule_retry_with_backoff()
        # Only ack original after retry copy is safely sent/persisted.
        # If state cannot be preserved, keep error so redelivery can occur.
```

For critical workflows, an alternative is subscribing via `basic.consume` with bounded concurrency and **closing the subscription after receiving N messages**. This is more complex than simple batch polling, yet avoids per-message round trips.

**Do not create/close a TCP connection for every message.** If you must poll, reuse the connection/channel across a bounded processing session. Connections are expensive in sockets and handshakes; channels are lighter but still require proper lifecycle management.

## 12. Ordering, Contention, and Reliability

### 12.1. "FIFO" Does Not Guarantee Business Completion Order

RabbitMQ enqueues and delivers in queue order under normal conditions, but the following factors alter observed completion order:

- Multiple consumers or pollers on the same queue.
- An unacked message requeued after an error.
- One consumer processing slower than another.
- Queues using priorities, TTL, DLX, or queue-type-specific behaviors.
- Messages published concurrently from multiple channels/producers.

Therefore **`basic.get` does not automatically enforce business completion order**. Fetching message A before B does not prove A commits to the DB before B if processing runs concurrently.

If ordering per `orderId` or aggregate is required, design partitioning/serialization, version/sequence checks, and proper redelivery handling.

### 12.2. Ready and Unacked Message States

```mermaid
stateDiagram-v2
    [*] --> Ready: Publisher routes to queue
    Ready --> Unacked: basic.get(autoAck=false)
    Unacked --> Done: basic.ack
    Unacked --> Ready: basic.nack(requeue=true)
    Unacked --> Ready: Channel/connection lost before ack
    Unacked --> DeadLetter: basic.nack(requeue=false) + DLX
    Unacked --> Discarded: basic.nack(requeue=false) without DLX route
    Ready --> Discarded: TTL or other policy (per config)
```

When `autoAck=true`, the broker considers the delivery acknowledged immediately under automatic ack mode, so there is no step where the application sends `basicAck`. With manual ack, these states can be observed through queue metrics.

### 12.3. At-Least-Once Demands Idempotent Consumers

A scenario:

```text
T1: Worker calls basic.get(autoAck=false), receives messageId=evt-1001.
T2: Worker writes to DB successfully.
T3: Network drops before broker receives basic.ack.
T4: Broker closes channel, requeues unacked message.
T5: Another worker/instance calls basic.get and receives evt-1001 again.
```

Without idempotency, the worker might record the invoice twice. Practical solutions typically use a unique constraint or a processed-events table keyed by `messageId`/business key inside the **same data transaction**. Seeing that the event was already processed, the worker can ack without repeating side effects.

### 12.4. Quorum Queues, Backpressure, and System Failures

With quorum queues, the broker also handles replication, leader election, and delivery limits. Fetching via `basic.get` does not alter these properties and **cannot bypass** resource alarms or disk limits.

- Publisher confirms indicate the broker processed the publish per confirm semantics; they do not replace consumer acks.
- Under disk/memory alarms, publishing can block and backlogs grow.
- Quorum queues need a node majority to operate properly; polling does not speed up failover.
- Slow consumers require bounded in-flight work, metrics, and retry policies—not infinite polling loops.
- Requeued or dead-lettered deliveries must be measured, especially poison messages or those exceeding retry limits.

## 13. Observing `basic.get` in RabbitMQ

RabbitMQ Management UI and Prometheus/management metrics can reveal polling behavior, including successful/empty get counts and delivery rates. Exact metric names vary by version/plugin; check your cluster's dashboards and documentation.

### 13.1. Basic Inspection Commands

If you have RabbitMQ administrative access:

```bash
# Ready messages and messages waiting for ACK.
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers

# Inspect channel counts, consumers, and Unacked per connection/channel.
rabbitmqctl list_channels \
  connection number consumer_count messages_unacknowledged
```

If using Docker Compose with service `rabbitmq`:

```bash
docker compose exec rabbitmq rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers
```

In the Management UI, **Queues and Streams** shows Ready/Unacked, consumers, and rates depending on version. A queue with **consumer count = 0** can still have messages consumed via `basic.get`, because get **does not create a long-lived consumer subscription**.

### 13.2. Metrics Worth Monitoring

| Metric | Meaning | Signal |
| --- | --- | --- |
| `messages_ready` | Messages not yet delivered/fetched | Continuously rising → workers cannot keep up |
| `messages_unacknowledged` | Messages delivered but not yet ACKed | Rising → workers holding many in-flight, possibly stuck |
| Consumer count | Active registered subscriptions | May be 0 with `basic.get` |
| Get rate, get-empty rate | Frequency of successful/empty gets | High empty rate → wasteful busy polling |
| Redelivery rate | Messages redelivered | High → crashes, nack/requeue loops, or business errors |
| CPU, network, channel/connection count | Infrastructure cost | Rises when spawning many pollers |
| End-to-end latency | From event publish to business completion | Can be high due to polling intervals |
| DLQ / retries | Failed or expired messages | Needs an owner and remediation process |

### 13.3. Management UI "Get messages" Is Only for Intentional Inspection

The RabbitMQ Management UI has a manual "Get messages" feature. It can use pull mechanics with ack/requeue options. Do not treat it as a **read-only, zero-impact** viewer, because fetching messages can alter delivery state and even remove messages if an inappropriate ack mode is selected.

For production data, prefer dashboards/metrics or message-preserving inspection tools, and avoid casual use of "Get messages" on queues holding orders or payments.

## 14. Common Pitfalls

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `basicGet` always returns `null` | Queue genuinely empty, messages are Unacked, another consumer fetched them, or wrong queue/vhost | Check Ready/Unacked, consumers, bindings, and vhost |
| `basicGet` returns `null` right before a publish | Get **does not wait** for future messages | Use `basic.consume` or scheduled/backoff polling |
| CPU/network spike when queue is empty | `while(true) basicGet` loop without delay | Stop busy polling; use a long-lived consumer |
| Set `basicQos(1)` yet still hold many Unacked gets | Prefetch **does not apply** to get | Self-limit in-flight work or use `basic.consume` |
| Messages lost after crash | `autoAck=true` or acking before commit | Use manual ack after commit and idempotency |
| Message reappears after DB commit | Ack never reached broker; message requeued | Deduplicate using event ID/unique constraint |
| `PRECONDITION_FAILED - unknown delivery tag` | Ack/nack on wrong channel, stale tag, or double-ack | Use the right channel/tag per delivery; never persist tags across reconnects |
| `NOT_FOUND (404)` | Queue does not exist or wrong vhost | Provision queue, check name/vhost; open new channel after error |
| Continuous nack requeue loops | Poison message or downstream always failing | Backoff, bounded retries, DLX/DLQ, and alerts |
| `getMessageCount()` jumps unexpectedly | Concurrent publishers and consumers; unstable snapshot | Do not use count as primary control flow |
| Large Ready backlog while worker fetches slowly | One request–response per get, round-trip latency | Switch to `basic.consume` and tune concurrency/prefetch |
| Spring `receive(timeout)` causes resource load | Temporary consumer per positive-timeout receive | Use a long-lived listener container |
| Queue has messages but `consumers=0` | App only uses pull API or consumers disconnected | Check get rate; evaluate switching to a subscription |
| Consumer receives messages from another environment | Misconfigured vhost/queue naming or credentials | Verify topology and read permissions in the right vhost |

## 15. Scenario-Based Exercises with Answers

**Q1.** A worker calls `basicGet(queue, false)` once at 10:00:00 when the queue is empty. A publisher sends a message at 10:00:01. Will the 10:00:00 get call automatically wait and receive that message?

**A:** No. It already returned `get-empty`/`null`; the worker must call again or use a consumer subscription.

**Q2.** `basicQos(1)` is set, yet a worker calls `basicGet(queue, false)` 5 times in a row without acking. What can happen?

**A:** If enough Ready messages exist in the queue, the worker can receive 5 Unacked deliveries. Prefetch does not restrict `basic.get`.

**Q3.** A queue has 100 Ready messages, yet `consumers=0`. Can a Java client still fetch messages?

**A:** Yes. `basic.get` does not register a consumer subscription, so consumer count can remain 0.

**Q4.** A worker fetches a message with `autoAck=true` and crashes before writing to the database. Does RabbitMQ automatically redeliver it?

**A:** Not under normal ACK mechanisms, because the message was already marked acked at delivery. Critical data should use manual ack.

**Q5.** A worker fetches a message on channel 1, then attempts to ack it on channel 2. What is the result?

**A:** Wrong delivery tag scope—likely `PRECONDITION_FAILED` and channel closure. Ack on the channel that received it.

**Q6.** A message is fetched, not yet acked, and the worker loses its connection. What happens?

**A:** When the broker detects connection/channel loss, Unacked messages are typically requeued for redelivery. Other consumers must tolerate redelivery.

**Q7.** `GetResponse.getMessageCount()` returns `0`. Can the job conclude no new messages will ever arrive?

**A:** No. That is only the Ready count at response time. Producers can publish more immediately afterward.

**Q8.** In a service processing thousands of events per minute, a developer writes a `basicGet` loop every 10 ms. Should this design be kept?

**A:** Usually no. Polling loops waste round trips and empty requests, and cannot use prefetch. Use `basic.consume` or Spring `@RabbitListener` with proper concurrency and acks.

**Q9.** A consumer receives invalid JSON and calls `basicNack(tag, false, true)`, then immediately calls get again. What is the risk?

**A:** A requeue loop, reprocessing the poison message indefinitely. Reject with DLX or use bounded retries after error classification.

**Q10.** Does Spring `rabbitTemplate.receive("jobs.q", 2_000)` necessarily call `basic.get` repeatedly for two seconds?

**A:** No. With a positive timeout, Spring AMQP can create a temporary consumer to wait; it differs from the `basic.get` pull API and should likewise not be used as a high-throughput worker.

**Q11.** A `basic.get` worker fetches event A before B, then hands them to two parallel threads. Is the DB guaranteed to write A before B?

**A:** No. Fetch order does not mean processing completion order. Manage ordering per aggregate or serialize business execution when needed.

**Q12.** An admin batch only needs to fetch at most one message if available right now, without running a continuous service. Can `basic.get` be used?

**A:** Yes. This is a valid use case, provided acks are handled properly, errors are managed, and it is not turned into a hot polling loop.

## 16. Checklist Before Choosing a Message Consumption Mechanism

- **Actual need:** one-off on-demand fetch, or continuous processing service?
- **Acceptable latency:** will waiting until the next poll violate SLAs?
- **Understand `null`:** is an empty queue at get time distinguished from a missing queue?
- **Acknowledgement:** are manual ack after commit and idempotency used for critical messages?
- **Delivery tags:** acking on the right channel, never double-acking?
- **Prefetch:** remembered that `basic.qos` does not apply to `basic.get`?
- **Overhead:** measured get-empty rate, network/CPU, and latency when the queue is empty?
- **In-flight limit:** if using get, did you self-limit Unacked deliveries?
- **Failure handling:** transient vs. permanent errors separated, no infinite requeues, DLX/DLQ in place?
- **Topology:** right vhost, exchange/binding/routing declared?
- **Backpressure:** monitoring Ready/Unacked, memory/disk alarms, quorum queue health?
- **Spring AMQP:** distinguished non-waiting `receive()`, `receive(timeout>0)`, and `@RabbitListener`?
- **Security:** account has queue `read` permission; credentials/TLS not hardcoded for production?
- **Shutdown/reconnect:** closing connections/channels cleanly, handling unacked redelivery?
- **Production:** if stable throughput and latency are needed, preferring long-lived consumer subscriptions?

## 17. Summary

**`basic.get` is a synchronous pull API; each call receives at most one message or an immediate empty response.** It is useful for labs, admin tools, and bounded batches, and is usually **unsuitable for continuously running production consumers** because polling incurs round trips, empty requests, latency, and high overhead.

Three key takeaways:

1. **`basic.get` does not register a long-lived consumer:** a queue may report `consumers=0` while clients still fetch messages.
2. **Manual ack still applies, but prefetch does not:** `basic.qos` does not limit messages fetched via `basic.get`; the client must manage delivery tags and in-flight counts itself.
3. **Choose `basic.consume` for continuous processing:** the broker pushes deliveries, supports prefetch/concurrency, avoids empty polling, and simplifies load management via Java callbacks or Spring `@RabbitListener`.

For reliable RabbitMQ systems, message consumption must combine proper exchange/queue/binding topology, publisher confirms, consumer acknowledgements, idempotency, retry/DLX, quorum queues, load limits, security, and monitoring. No single `get` command guarantees end-to-end processing success.

### References

- [RabbitMQ — Consumers: Polling for Individual Messages](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [Spring AMQP — Polling Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/polling-consumer.html)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Listener Container Properties](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)

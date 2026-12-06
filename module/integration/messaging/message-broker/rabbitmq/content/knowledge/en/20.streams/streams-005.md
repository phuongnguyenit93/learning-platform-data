# Reading via AMQP 0-9-1 and via the RabbitMQ Stream Protocol

## Lesson Objectives

After this lesson, you will be able to:

- Explain why the same RabbitMQ Stream can be read using either an AMQP 0-9-1 client or a RabbitMQ Stream Protocol client.
- Configure an AMQP 0-9-1 consumer with `basic.consume`, `basic.qos`, `basic.ack`, and the `x-stream-offset` argument.
- Use the Java Stream Client to read from `first`, `next`, or a specific offset; understand the role of offset tracking on restart.
- Choose the appropriate protocol for integration, replay, throughput, and operational requirements.

In the module on building asynchronous messaging systems with RabbitMQ, the **Streams** section extends the exchange–queue–binding model you have learned: instead of treating a message as a job removed from a queue after processing, treat a stream as an **append-only log** from which multiple applications can independently replay data.

## 1. Two Read Paths on the Same Stream

Suppose an order service writes `OrderCreated` events to the `orders.events` stream. An analytics service wants to replay all events to build reports; an alerting service only cares about data generated from the moment it starts running.

`orders.events` remains **one** resource in RabbitMQ. There are two main access paths in this lesson:

1. **AMQP 0-9-1:** the stream is declared as a queue with `x-queue-type=stream`. Consumers use the familiar `basicConsume` API and pass the starting read position argument.
2. **RabbitMQ Stream Protocol:** clients connect to a dedicated stream port and use a specialized API to subscribe, select offsets, store progress, and leverage chunk-based delivery.

~~~mermaid
flowchart LR
    P["Producer / Exchange"] --> S[("RabbitMQ Stream\norders.events")]
    S --> A["AMQP 0-9-1 consumer\nport 5672\nbasic.consume"]
    S --> B["Stream Protocol consumer\nport 5552\nStream Java Client"]
    A --> X["Existing integration app"]
    B --> Y["Replay / analytics app"]
~~~

Reading a message **does not delete** it from the stream. Data is removed from the log only according to **retention** settings (such as `x-max-age`, `x-max-length-bytes`), or when the stream is deleted. Consequently, two consumers can read the same event without competing for messages as in a standard work queue.

### Quick Comparison

| Aspect | AMQP 0-9-1 | RabbitMQ Stream Protocol |
| --- | --- | --- |
| Default connection | TCP `5672`; TLS typically `5671` | TCP `5552`; TLS typically `5551` if configured |
| Java client | `com.rabbitmq:amqp-client` | `com.rabbitmq:stream-client` |
| Opening a read stream | `channel.basicConsume(queue, ...)` | `environment.consumerBuilder().stream(...)` |
| Choosing start point | Consumer argument `x-stream-offset` | `OffsetSpecification` |
| Flow control | `basicQos` + `basicAck`, counted per message | **Chunk**-based credits, largely managed by the stream client |
| Storing position for recovery | App stores checkpoint elsewhere itself | Supports broker-side offset tracking or external storage |
| Specialized features | Access streams via existing AMQP APIs | Also supports producer deduplication, stream-specific APIs, super streams |
| Best suited for | Reusing existing AMQP apps, moderate loads | Large-scale replay, high throughput, heavy data reads |

**Note:** This is a difference in **access protocol**, not two storage engines. When a producer sends a message over AMQP 0-9-1, RabbitMQ converts its content into an internal AMQP 1.0 storage format inside the stream; a Stream Protocol client can still read that message's body. Some complex AMQP header types such as nested tables have conversion limitations, so the examples use simple UTF-8 bodies.

## 2. Preparing the Lab Environment

Prerequisites:

- RabbitMQ running on `localhost`; AMQP 0-9-1 connections on `5672`.
- To use the **Stream Protocol**, enable the `rabbitmq_stream` plugin and expose port `5552`. Creating/reading a stream via AMQP 0-9-1 does not require opening this port.
- JDK 17 or higher and a Maven/Gradle project with both `com.rabbitmq:amqp-client` and `com.rabbitmq:stream-client` in versions compatible with your RabbitMQ broker.
- An account with `configure`, `write`, and `read` permissions on the vhost containing the stream. The default `guest/guest` account is only for local development.

If running RabbitMQ directly on your machine:

~~~bash
rabbitmq-plugins enable rabbitmq_stream
~~~

If running with Docker, run the command above **inside the container** and publish both ports `5672` and `5552`. In a cluster or Docker setup with proxies/NAT, pay attention to `stream.advertised_host` and `stream.advertised_port`: the stream client uses topology information returned by the broker to connect to the node holding a stream replica; the advertised address must be reachable from the application.

To compare the two Java snippets below, use the same new stream name, for example `orders.events.lab001`. Run the **AMQP program first** to create the stream and write three messages; then run the Stream Protocol program to read them back.

## 3. Reading via AMQP 0-9-1

### 3.1. Declaring a Stream Using the Queue API

When calling `queueDeclare`, set:

- `x-queue-type = stream`: specifies the queue type.
- `durable = true`; `exclusive = false`; `autoDelete = false`: streams are durable, never exclusive or temporary queues.
- `x-max-age = 1h`: keeps data for up to one hour so the lab does not accumulate data indefinitely. Cleanup occurs by segment and is not necessarily exact to the individual message or second.

A stream can still be bound to an exchange. For simplicity, the lab publishes through the **default exchange** (name `""`) with a routing key equal to the stream name; RabbitMQ routes directly to the declared stream.

### 3.2. Full Java Example: Publishing and Reading Back

Create `AmqpStreamReadDemo.java` in a project with `amqp-client`:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.Delivery;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class AmqpStreamReadDemo {
    public static void main(String[] args) throws Exception {
        String stream = args.length > 0 ? args[0] : "orders.events.lab001";

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.queueDeclare(
                stream,
                true, false, false,
                Map.of(
                    "x-queue-type", "stream",
                    "x-max-age", "1h"
                )
            );

            // Sample data: streams are append-only, not emptied by consumption.
            channel.confirmSelect();
            for (int i = 1; i <= 3; i++) {
                byte[] body = ("OrderCreated#" + i)
                    .getBytes(StandardCharsets.UTF_8);
                channel.basicPublish(
                    "", stream, MessageProperties.PERSISTENT_TEXT_PLAIN, body
                );
            }
            channel.waitForConfirmsOrDie(10_000);

            // Streams require prefetch > 0 and manual acknowledgement.
            channel.basicQos(100);
            CountDownLatch readThree = new CountDownLatch(3);

            String consumerTag = channel.basicConsume(
                stream,
                false, // autoAck = false
                Map.of("x-stream-offset", "first"),
                (String tag, Delivery delivery) -> {
                    String body = new String(
                        delivery.getBody(), StandardCharsets.UTF_8
                    );
                    System.out.println("AMQP read: " + body);

                    // Ack to return credit after successful processing.
                    channel.basicAck(
                        delivery.getEnvelope().getDeliveryTag(), false
                    );
                    readThree.countDown();
                },
                tag -> { }
            );

            if (!readThree.await(15, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Did not read 3 messages in time");
            }
            channel.basicCancel(consumerTag);
        }
    }
}
~~~

Illustrative output when the stream is **new and empty before running**:

~~~text
AMQP read: OrderCreated#1
AMQP read: OrderCreated#2
AMQP read: OrderCreated#3
~~~

Key takeaways from the example:

1. `queueDeclare(..., Map.of("x-queue-type", "stream", ...))` creates the stream. Reusing an existing queue name with an incompatible type or declaration arguments causes RabbitMQ to return an error rather than converting the queue into a stream.
2. `confirmSelect` and `waitForConfirmsOrDie` verify that the broker acknowledged the publishes; do not assume data was durably written merely because `basicPublish` returned.
3. `basicConsume` is a **continuous subscription**, not a single-message poll.
4. `basicQos(100)` caps unacknowledged messages; `autoAck=false` paired with `basicAck` is the proper way to consume a stream over AMQP 0-9-1.
5. `basicAck` frees receive credit; it **does not delete messages from the stream** and **does not automatically persist a durable checkpoint** for future runs.

If you run again with the same stream name and `first`, the application will **read the older messages first**. Each run also appends three new events. To keep lab runs easy to compare, change the stream name argument on each run, e.g., `orders.events.lab002`.

### 3.3. Selecting the Start Position with `x-stream-offset`

This is a **consumer argument**, passed when calling `basicConsume`; it is not a queue argument and does not alter the reading position of other consumers.

| Value | Meaning When Consumer Subscribes |
| --- | --- |
| `"first"` | Read from the first message **still retained** by retention. |
| `"last"` | Read from the **last written chunk**. May receive multiple older messages in that chunk; does not mean "only the single latest message." |
| `"next"` or omitted | Read only new messages appended **after** the subscription starts. |
| Numeric offset, e.g., `5000L` | Start at the requested offset, clamped into the currently available data bounds if out of range. |
| `java.util.Date` | Start near the broker arrival timestamp; lookup precision is chunk-based and AMQP 0-9-1 protocol timestamps are in seconds. |
| Time interval, e.g., `"10m"` | Start from data corresponding to roughly ten minutes before the current time. |

Examples of substituting the argument in `basicConsume`:

~~~java
Map.of("x-stream-offset", "next") // wait only for new events
Map.of("x-stream-offset", 120L)   // read from offset 120, if still retained
Map.of("x-stream-offset", new java.util.Date(
    System.currentTimeMillis() - 3_600_000
))                                 // roughly 1 hour ago
~~~

**Distinguish offset from delivery tag:** an offset is a position **in the stream**; a delivery tag is a per-delivery sequence number **on the AMQP channel** used for ACKs. Never store `delivery.getEnvelope().getDeliveryTag()` as a checkpoint offset. To resume durably with AMQP 0-9-1, store the valid offset alongside processing progress in a separate store and pass it back via `x-stream-offset` when subscribing.

## 4. Reading with the RabbitMQ Stream Protocol

### 4.1. How Does the Mechanism Differ from AMQP 0-9-1?

The Stream Protocol is a dedicated binary protocol served through the `rabbitmq_stream` plugin. Clients can discover stream topology and connect directly to an appropriate node; consumers receive data in **chunks**. Protocol credit operates per chunk, and the Java Stream Client handles most of the credit replenishment for the application.

Consequently, you do not use `basicConsume`, `basicQos`, or `basicAck` in Stream Client code. Instead, you choose an `OffsetSpecification` and process messages in `messageHandler`. Saving the reading position (`storeOffset`) is a separate feature from AMQP acknowledgements.

### 4.2. Java Example: Reading Back the Three AMQP-Published Messages

Create `NativeStreamReadDemo.java` in a project with `stream-client`. Run `AmqpStreamReadDemo` beforehand with the same stream name:

~~~java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class NativeStreamReadDemo {
    public static void main(String[] args) throws Exception {
        String stream = args.length > 0 ? args[0] : "orders.events.lab001";
        CountDownLatch readThree = new CountDownLatch(3);

        try (Environment environment = Environment.builder()
                .host("localhost")
                .port(5552)
                .build()) {

            Consumer consumer = environment.consumerBuilder()
                .stream(stream)
                .offset(OffsetSpecification.first())
                .messageHandler((context, message) -> {
                    String body = new String(
                        message.getBodyAsBinary(), StandardCharsets.UTF_8
                    );
                    System.out.printf(
                        "Stream Protocol offset=%d, body=%s%n",
                        context.offset(), body
                    );
                    readThree.countDown();
                })
                .build();

            try {
                if (!readThree.await(15, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Did not read 3 messages in time");
                }
            } finally {
                consumer.close();
            }
        }
    }
}
~~~

On a fresh stream created by the AMQP example, typical output is:

~~~text
Stream Protocol offset=0, body=OrderCreated#1
Stream Protocol offset=1, body=OrderCreated#2
Stream Protocol offset=2, body=OrderCreated#3
~~~

In this example, the native consumer receives **the exact same three messages that the AMQP consumer already read and acked**. This proves stream reads are **non-destructive**. Offsets start at 0 in a fresh stream in the example; in real systems, offsets may be non-contiguous or no longer start at 0 due to retention and internal storage details.

### 4.3. Choosing Offsets with the Stream Client

Replace `.offset(...)` in the builder:

~~~java
.offset(OffsetSpecification.first())       // earliest still-retained data
.offset(OffsetSpecification.last())        // start at the last chunk
.offset(OffsetSpecification.next())        // only new data
.offset(OffsetSpecification.offset(120L))  // from the chosen offset
~~~

Business examples:

- **Rebuild a monthly report:** use `first()` or an offset at the target boundary; remember retention may have removed older data.
- **Monitor new alerts:** use `next()` to avoid processing historical data.
- **Recover an interrupted worker:** load the offset from a checkpoint and resume according to your processing policy, rather than defaulting to `first()` every time.

### 4.4. Storing Read Position (Offset Tracking) to Resume

The Stream Protocol supports storing offsets on the broker by **consumer name**. Illustrative configuration (builder excerpt, assuming `environment`, `stream`, and a business handler `process` already exist):

~~~java
Consumer consumer = environment.consumerBuilder()
    .stream(stream)
    .name("billing-projection") // stable name across restarts
    .offset(OffsetSpecification.first())
    .manualTrackingStrategy()
    .builder()
    .messageHandler((context, message) -> {
        process(message);     // store only after processing succeeds
        context.storeOffset();
    })
    .build();
~~~

In real applications, **do not write a checkpoint on every single message** unless necessary; typically you write in batches or periodically to reduce I/O overhead. With a named consumer and a stored offset, the Java Stream Client can read that checkpoint back on reconnect or startup, prioritizing the stored position over `first()`. Depending on your processing model, storing the offset in the same database transaction as the business result can provide stronger recovery guarantees.

**Right/wrong warning:** storing an offset too early (before DB writes commit) can skip work on crash. If the DB write succeeds but the process crashes before storing the offset, the next run may see the message again. Therefore, consumers must be **idempotent** (for example using `eventId` and a unique constraint to prevent duplicate writes); offset tracking alone does not make the whole system exactly-once.

## 5. Common Pitfalls When Comparing the Two Read Paths

### 5.1. ACK, Offset, and Retention Are Three Separate Concepts

| Operation | Effect | No Effect On |
| --- | --- | --- |
| AMQP `basicAck(deliveryTag, false)` | Tells the broker the delivery was processed, returns prefetch credit | Does not delete the event from the stream; does not automatically persist a recovery offset |
| Stream Client `context.storeOffset()` | Saves the reading position of a named consumer via the tracking mechanism | Does not delete messages; does not replace a business transaction |
| Retention `x-max-age` / `x-max-length-bytes` | Removes old data segments according to limits | Does not depend on whether consumers have acked or checkpointed |

For example, a consumer lagging 2 hours behind while a stream retains only 1 hour of data can lose the ability to replay expired records. Choose retention based on the **maximum outage/lag window you must recover from**, data volume, and disk budget; monitor disk growth, actual data retention age, and consumer lag.

### 5.2. Do Not Mechanically Apply Classic/Quorum Queue Behavior

- Streams are always durable and do not support exclusive/auto-delete like temporary queues.
- Streams do not have message priority or standard queue dead-letter exchanges. When processing fails, design retries, error records, and position tracking at the application layer; do not assume `basicNack(requeue=true)` creates a classic-queue retry loop.
- With AMQP 0-9-1, streams require positive prefetch and manual ack. Global QoS (`basicQos(..., true)`) is not supported for streams; use per-consumer prefetch.
- `last` means the **last chunk**, not strictly the single final message. If you need exact event boundaries, use specific offsets or checkpoints.
- Use a new stream name when repeating the lab; `first` intentionally reads all retained history, so it may print more messages than expected.

### 5.3. Choosing a Protocol for Your Use Case

**Continue using AMQP 0-9-1** when your Java/Spring AMQP application is already integrated with RabbitMQ, you want to introduce a stream into a pipeline with moderate read throughput, and you accept managing checkpoints yourself along with the AMQP adapter's limitations.

**Prefer the Stream Protocol** when you need high-volume replay, many independent subscribers, high throughput, broker-side offset tracking, producer deduplication, or super streams. In a cluster, verify reachability of broker-advertised node addresses and configure TLS/ACLs accordingly. With Spring, use the RabbitMQ Stream Java Client APIs or dedicated Spring stream integration rather than assuming a regular `@RabbitListener` supports every stream feature.

## 6. Self-Check Lab

1. Enable the stream plugin, expose port `5552`, and create a Java project with the two dependencies listed above.
2. Run `AmqpStreamReadDemo` with a new stream name `orders.events.lab001`. Verify that three messages are sent and read/acked via AMQP.
3. Run `NativeStreamReadDemo` with **the exact same stream name**. Verify the same three payloads `OrderCreated#1..3` and observe their offsets.
4. Run `NativeStreamReadDemo` again with `OffsetSpecification.next()`: the app will wait because no new messages arrive; in parallel, run the AMQP producer again to generate new data and verify that only the new messages are received. When running with `next()` without a producer, the example's timeout is the expected outcome.
5. Try `OffsetSpecification.offset(1L)`: the consumer starts at the second event of a fresh stream. Then try `first()` to confirm older messages remain until retention removes them.
6. Upgrade the native example to a named consumer that stores its offset **after** processing; stop and rerun it to compare where reading starts versus an untracked consumer.

**Completion criteria:** you can explain why two readers receive the same message, why an AMQP ack does not delete data, the difference between `first`/`last`/`next`, and when you must manage checkpoints yourself.

## 7. Common Troubleshooting

| Symptom | What to Check and How to Fix |
| --- | --- |
| AMQP error when declaring the stream | Check `x-queue-type=stream`, `durable=true`, `exclusive=false`, `autoDelete=false`; verify the name does not already exist with a different type or arguments. |
| AMQP consumer receives no historical data | Did you omit `x-stream-offset` (which defaults to `next`), or has retention expired? Test `first` on a fresh stream with data. |
| AMQP consumer stalls after several deliveries | Check `basicQos`, `autoAck=false`, and whether the callback calls `basicAck` after successful processing. |
| Native client cannot connect to port `5552` | Check that `rabbitmq_stream` is enabled, port is open, host/credentials/vhost/ACLs are valid, and the advertised address is reachable. |
| Native consumer restarts and does not read from `first` | Check whether `.name(...)` and offset tracking from a previous run are active: a stored checkpoint may take precedence. |
| Duplicate messages observed after restart | Check when offsets are stored relative to business writes; enforce idempotency and checkpoint after processing. |
| Data is no longer available to replay | Check retention, segment size, consumer lag, and storage capacity. |

## References

- [RabbitMQ Streams — concepts, AMQP 0-9-1, and retention](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ Stream Plugin — ports, credit flow, and topology](https://www.rabbitmq.com/docs/stream)
- [RabbitMQ Core vs Stream Plugin — feature matrix and interoperability](https://www.rabbitmq.com/docs/stream-core-plugin-comparison)
- [Java Stream tutorial: Hello World](https://www.rabbitmq.com/tutorials/tutorial-one-java-stream)
- [Java Stream tutorial: Offset Tracking](https://www.rabbitmq.com/tutorials/tutorial-two-java-stream)

> **Remember:** With RabbitMQ Streams, choosing AMQP 0-9-1 or the Stream Protocol determines **how clients access the stream and track reads**. Both read the same append-only log; messages do not vanish just because one consumer has finished processing them.

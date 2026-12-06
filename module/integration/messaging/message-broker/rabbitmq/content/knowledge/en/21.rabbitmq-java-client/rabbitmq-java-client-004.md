# Creating a Consumer with DeliverCallback and CancelCallback

In RabbitMQ, a **consumer** is a component that subscribes to receive messages from a queue and processes them asynchronously. When using the **RabbitMQ Java Client** (AMQP 0-9-1), the concise and common approach is to call `Channel.basicConsume(...)` with two callbacks:

- `DeliverCallback`: invoked when RabbitMQ delivers a message to the consumer.
- `CancelCallback`: invoked when the **broker unexpectedly initiates consumer cancellation**, for example when the queue the consumer is subscribed to gets deleted.

This lesson belongs to the **RabbitMQ Java Client** chapter in the module on building asynchronous messaging systems with RabbitMQ. We will build a real consumer, receive messages, ACK/NACK properly, observe cancellation signals, and then expand to lifecycle and operational management. Concepts of exchanges, queues, bindings, and routing are used in the examples, laying the groundwork for upcoming lessons on publisher confirms, retries, dead-lettering, quorum queues, and load control.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the signatures of `DeliverCallback` and `CancelCallback` along with the asynchronous delivery mechanism of `basicConsume`.
2. Create a Java consumer using lambdas, read UTF-8 payloads, consumer tags, delivery tags, and message metadata.
3. Choose between `autoAck=true` and `autoAck=false`; use `basicAck`, `basicNack`, and appropriate prefetch settings.
4. Distinguish between **broker-initiated cancellation**, application-invoked `channel.basicCancel()`, and connection loss/channel close events.
5. Handle errors, stop consumers, inspect message redelivery, and organize callbacks safely when multiple threads are involved.

## 2. How Does a Consumer Work?

In the AMQP 0-9-1 model, producers publish messages to an exchange; the exchange routes them by bindings/routing keys to queues. A consumer subscribes to a queue, and RabbitMQ **pushes messages** via `basic.deliver` as data arrives.

```mermaid
flowchart LR
    P["Java producer"] -->|basicPublish| X["Exchange"]
    X -->|binding / routing key| Q["Queue"]
    Q -->|basic.deliver| D["DeliverCallback"]
    D -->|processing succeeds| A["basicAck"]
    D -->|processing fails| N["basicNack"]
    B["Broker cancels subscription"] -.->|basic.cancel| C["CancelCallback"]
```

Unlike `basicGet()` (where the application actively polls for one message at a time), `basicConsume()` establishes a **subscription** so the broker pushes data. This is the right approach for a worker continuously receiving tasks. Calling `basicConsume()` completes registration and returns a **consumer tag**; thereafter, the library invokes callbacks on its dispatch threads as messages arrive.

Therefore, avoid creating a new consumer per message and avoid polling loops like `while(true) { basicGet(...); }`.

## 3. The Two Callbacks and API Signatures

The interfaces reside in the `com.rabbitmq.client` package:

```java
@FunctionalInterface
public interface DeliverCallback {
    void handle(String consumerTag, Delivery message) throws IOException;
}

@FunctionalInterface
public interface CancelCallback {
    void handle(String consumerTag) throws IOException;
}
```

In Java, you can pass lambdas instead of implementing classes manually:

```java
DeliverCallback onDeliver = (consumerTag, delivery) -> {
    // Receive data and process
};

CancelCallback onCancel = consumerTag -> {
    // Handle consumer cancellation signal from broker
};

String consumerTag = channel.basicConsume(
        "orders.work", false, onDeliver, onCancel);
```

This is a commonly used overload:

```java
String basicConsume(
    String queue,
    boolean autoAck,
    DeliverCallback deliverCallback,
    CancelCallback cancelCallback
) throws IOException;
```

| Parameter | Role |
|---|---|
| `queue` | Name of an existing queue to subscribe to |
| `autoAck` | `true`: broker considers the message ACKed upon delivery; `false`: application must ACK/NACK manually |
| `deliverCallback` | Handles each pushed message |
| `cancelCallback` | Handles unexpected subscription cancellation notices from the broker |
| Return value | `consumerTag` identifying the subscription, used for `basicCancel()` and monitoring |

**Note:** `consumerTag` is **different** from `deliveryTag`. A consumer tag identifies the subscription; a delivery tag is a sequence number identifying **a single message delivery on the channel**, used in ACK/NACK calls.

### Reading Data from `Delivery`

```java
DeliverCallback onDeliver = (consumerTag, delivery) -> {
    byte[] body = delivery.getBody();
    String text = new String(body, StandardCharsets.UTF_8);

    long deliveryTag = delivery.getEnvelope().getDeliveryTag();
    String routingKey = delivery.getEnvelope().getRoutingKey();
    boolean redelivered = delivery.getEnvelope().isRedeliver();
    String contentType = delivery.getProperties().getContentType();

    System.out.printf(
        "consumer=%s deliveryTag=%d routingKey=%s redelivered=%s " +
        "contentType=%s body=%s%n",
        consumerTag, deliveryTag, routingKey, redelivered,
        contentType, text);
};
```

`Delivery.getBody()` returns `byte[]`. Producer and consumer must agree on encoding; the examples use UTF-8. Application headers, `messageId`, `correlationId`, and `contentType` are inside `delivery.getProperties()`. When handling business data, validate content and schema before updating the database.

## 4. Preparing RabbitMQ and the Java Dependency

The examples use Java 17+ and RabbitMQ Java Client 5.x. You can run RabbitMQ locally with Docker:

```bash
docker run -d --name rabbitmq-java-consumer-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

AMQP uses port `5672`. RabbitMQ Management is at `http://localhost:15672` (default on a local broker: `guest/guest`). If RabbitMQ is already running on these ports, use the existing instance.

Example Maven dependency for `com.rabbitmq:amqp-client`:

```xml
<dependencies>
    <dependency>
        <groupId>com.rabbitmq</groupId>
        <artifactId>amqp-client</artifactId>
        <version>5.37.0</version>
    </dependency>
</dependencies>
```

Version `5.37.0` is a reference version for the APIs used below; in real projects, align with your application's Java client version and library upgrade policies. This is the **AMQP 0-9-1 Java Client**, distinct from `com.rabbitmq:stream-client`, which uses the RabbitMQ Stream protocol.

## 5. Complete Example: Consumer with Two Callbacks and Manual ACK

We build a worker that processes order events from the `demo.orders.work.v1` queue. If processing fails, the message is NACKed with `requeue=false` and routed to the dead-letter queue `demo.orders.failed.v1`. The example declares topology directly inside the program so it can run standalone; in production environments, a policy can be used to configure dead-lettering.

Create the file `OrderWorkConsumer.java`:

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.CancelCallback;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

public final class OrderWorkConsumer {
    private static final String WORK_QUEUE = "demo.orders.work.v1";
    private static final String FAILED_QUEUE = "demo.orders.failed.v1";
    private static final String DLX = "demo.orders.dlx.v1";
    private static final String FAILED_KEY = "failed";

    private static void declareTopology(Channel channel) throws Exception {
        channel.exchangeDeclare(DLX, BuiltinExchangeType.DIRECT, true);
        channel.queueDeclare(FAILED_QUEUE, true, false, false, null);
        channel.queueBind(FAILED_QUEUE, DLX, FAILED_KEY);

        Map<String, Object> args = new HashMap<>();
        args.put("x-dead-letter-exchange", DLX);
        args.put("x-dead-letter-routing-key", FAILED_KEY);
        channel.queueDeclare(WORK_QUEUE, true, false, false, args);
    }

    private static void processOrder(String body) {
        if (body.isBlank() || body.startsWith("INVALID:")) {
            throw new IllegalArgumentException("Invalid order event: " + body);
        }

        // Replace with real processing: validate, write to database, call services...
        System.out.println("  processed: " + body);
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("guest");
        factory.setPassword("guest");

        try (Connection connection = factory.newConnection("order-worker");
             Channel channel = connection.createChannel()) {

            declareTopology(channel);

            // At most 5 unacknowledged messages dispatched to this consumer.
            channel.basicQos(5);

            AtomicBoolean brokerCancelled = new AtomicBoolean(false);

            DeliverCallback deliverCallback = (consumerTag, delivery) -> {
                long deliveryTag = delivery.getEnvelope().getDeliveryTag();
                String body = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);

                System.out.printf(
                        "received consumer=%s deliveryTag=%d redelivered=%s body=%s%n",
                        consumerTag,
                        deliveryTag,
                        delivery.getEnvelope().isRedeliver(),
                        body);

                try {
                    processOrder(body);
                    channel.basicAck(deliveryTag, false);
                    System.out.println("  ACK " + deliveryTag);
                } catch (RuntimeException processingError) {
                    System.err.println("  Processing failed: "
                            + processingError.getMessage());

                    // false = do not requeue; DLX routes message to FAILED_QUEUE.
                    channel.basicNack(deliveryTag, false, false);
                    System.err.println("  NACK " + deliveryTag);
                }
            };

            CancelCallback cancelCallback = consumerTag -> {
                brokerCancelled.set(true);
                System.err.println(
                        "Broker cancelled consumer unexpectedly: " + consumerTag);
                // In production: trigger alert, update health/status,
                // decide whether to re-subscribe or stop the service.
            };

            String consumerTag = channel.basicConsume(
                    WORK_QUEUE,
                    false,             // manual ACK
                    deliverCallback,
                    cancelCallback);

            System.out.println("Listening on " + WORK_QUEUE
                    + " as consumer " + consumerTag);
            System.out.println("Press Enter to stop.");
            System.in.read();

            if (channel.isOpen() && !brokerCancelled.get()) {
                channel.basicCancel(consumerTag); // stop receiving new messages
            }
            // Close channel/connection when exiting try-with-resources.
        }
    }
}
```

### Walking Through the Steps

1. `factory.newConnection(...)` opens a **long-lived connection** to RabbitMQ; `connection.createChannel()` creates a channel to execute AMQP commands.
2. `declareTopology()` creates the exchange, work queue, failed queue, and binding. The work queue has a dead-letter exchange to collect rejected messages.
3. `channel.basicQos(5)` sets prefetch: limits the number of **unacknowledged** deliveries sent to the consumer, preventing excessive buffering when processing is slow.
4. `basicConsume(WORK_QUEUE, false, ...)` registers the consumer in manual ACK mode and returns the consumer tag.
5. Upon receiving a message, `DeliverCallback` decodes the payload, executes business logic, and calls `basicAck(deliveryTag, false)` on success.
6. When `processOrder` throws `RuntimeException`, the program calls `basicNack(deliveryTag, false, false)`. Because the work queue has a DLX, the message is routed to the failed queue.
7. When the broker sends an unexpected cancellation notice, `CancelCallback` updates the flag and logs the consumer tag; the application must decide how to proceed depending on the cause.
8. When the user presses Enter, the program calls `basicCancel(consumerTag)` and closes resources.

**Limitations of the example:** `processOrder` only logs and validates strings. Production code must ensure database writes/side effects complete before ACKing and design idempotent processing because messages can be redelivered after failures or disconnects. Closing the channel immediately after `basicCancel` may cause in-flight unacknowledged messages to be redelivered; graceful shutdown needs to wait for running tasks to complete.

## 6. Small Producer to Test the Consumer

Start the consumer first to create the queues and DLX. Then run the following `SendSampleOrders.java` file:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class SendSampleOrders {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            String[] events = {
                    "order-101-created",
                    "order-102-paid",
                    "INVALID:missing-customer-id",
                    "order-103-shipped"
            };

            for (String event : events) {
                channel.basicPublish(
                        "",                     // default exchange
                        "demo.orders.work.v1",  // queue name = routing key
                        MessageProperties.PERSISTENT_TEXT_PLAIN,
                        event.getBytes(StandardCharsets.UTF_8));
                System.out.println("sent: " + event);
            }
        }
    }
}
```

Expected results:

- Three valid messages are processed by `processOrder` and ACKed.
- The `INVALID:missing-customer-id` message is NACKed with `requeue=false`; it appears in `demo.orders.failed.v1`.
- In RabbitMQ Management, the `demo.orders.work.v1` queue's `Ready` count drops to zero once ACKed/NACKed; the failed queue holds one message waiting to be inspected.

This sender example focuses on demonstrating the consumer lifecycle. To confirm the broker received **each publish** in critical applications, the producer should enable **publisher confirms**, handle publish failures, and handle unroutable messages.

## 7. DeliverCallback, ACK/NACK, and Message Ownership

**Manual acknowledgement** determines when RabbitMQ is allowed to finalize delivery of a message. For task queues, ACK after processing succeeds.

| Outcome | Java API | Effect |
|---|---|---|
| Processing succeeded | `channel.basicAck(tag, false)` | Broker marks message as processed |
| Failed, return to queue immediately | `channel.basicNack(tag, false, true)` | Message may be redelivered; easily creates a hot retry loop |
| Failed, do not requeue | `channel.basicNack(tag, false, false)` | Message goes to DLX if configured; otherwise may be discarded |
| Reject single delivery | `channel.basicReject(tag, false)` | Similar to single-item reject, supports DLX |
| `autoAck=true` mode | Do not call `basicAck` manually | Broker treats as ACKed upon delivery; failures after receipt can lose work |

The `multiple` parameter in `basicAck(tag, multiple)` specifies whether to ACK a single delivery (`false`) or all unacknowledged deliveries up to that tag on the same channel (`true`). With concurrent workers or while learning, use `false` to reduce the risk of accidental ACKs.

Points to remember:

- `deliveryTag` **is valid only on the channel that received the message**. ACKing on another channel or ACKing the same tag twice can trigger `PRECONDITION_FAILED - unknown delivery tag` and close the channel.
- Never ACK inside a `finally` block regardless of outcome: doing so could mark failed messages as completed.
- If neither ACK nor NACK is sent, the message remains in the `Unacked` state; when the channel/connection closes, the broker can redeliver it to another consumer.
- `basicNack(..., true)` should only be used for transient errors if there is a retry and backoff policy. Continuous immediate requeue can overload CPU and the broker.
- Distinguish between **transient errors** (dependent service unavailable) and **permanent errors** (malformed payload). Design delayed retries, retry limits, and DLQs to match business requirements.
- Manual ACK mode does not automatically make an application **exactly once**: systems typically operate with *at least once* semantics because side effects may succeed while the ACK fails. Idempotency keys, unique constraints, or deduplication are required.

### Why Is Prefetch Needed?

Suppose a consumer takes two seconds to process a message:

- `basicQos(1)` dispatches only one unacknowledged message at a time, which is simple but limits pending work inside the consumer.
- `basicQos(10)` allows up to 10 unacknowledged messages under RabbitMQ's typical per-consumer configuration; effectiveness depends on processing speed, message size, and resources.
- Prefetch set too high increases `Unacked` messages, consumes memory, increases latency, and can distribute load unevenly across workers.

There is no single standard prefetch value for every system. Start with a small value, measure throughput, latency, `Unacked` counts, and processing duration, and then tune accordingly.

## 8. When Is CancelCallback Actually Invoked?

`CancelCallback` handles **asynchronous `basic.cancel` notifications sent by the broker**, such as when the queue a consumer is attached to gets deleted or becomes unavailable. The Java client supports the `consumer_cancel_notify` extension to receive this signal.

Three easily confused scenarios:

| Scenario | Initiator | Appropriate Callback / Signal |
|---|---|---|
| Consumer receives a message | Broker sends `basic.deliver` | `DeliverCallback` |
| Queue is deleted and broker cancels subscription | Broker sends `basic.cancel` asynchronously | `CancelCallback` |
| Application calls `channel.basicCancel(consumerTag)` | Client sends `basic.cancel`, broker replies `basic.cancel-ok` | Do **not** expect `CancelCallback` to fire; the full `Consumer` API provides `handleCancelOk` |
| Channel/connection closes due to network error or shutdown | Transport/channel state change | `ShutdownListener` or `ConsumerShutdownSignalCallback`, combined with automatic recovery |

Example logging inside the callback:

```java
CancelCallback onCancel = consumerTag -> {
    System.err.println(
        "Consumer " + consumerTag + " was cancelled by broker");
    // Record metrics, alert, or transition service to degraded state.
};
```

The consumer tag must be retained to actively stop the right subscription:

```java
String tag = channel.basicConsume(
        "demo.orders.work.v1", false, deliverCallback, onCancel);

// When application receives shutdown signal:
channel.basicCancel(tag);
```

**Important:** `basicCancel` stops new deliveries but does not automatically ACK or requeue **already delivered** messages waiting to be processed. In-flight messages must still complete and be ACKed/NACKed. When a channel closes with unacknowledged deliveries, the broker can redeliver them. During graceful shutdown, stop accepting new deliveries, wait for in-progress messages to finish, and then close the channel and connection.

### Observing Broker-Initiated Cancellation

Perform this only in a test environment:

1. Run `OrderWorkConsumer` and observe the printed consumer tag.
2. Open Management, select queue `demo.orders.work.v1`, and **Delete** the queue.
3. The broker sends a subscription cancellation notification; the callback logs the cancelled consumer tag.
4. Recreate the queue or restart the application according to the appropriate recovery procedure.

If the application **actively** calls `basicCancel(tag)` when the user presses Enter, you will not see the log line from `CancelCallback` because it was not a broker-initiated cancellation.

## 9. Distinguishing Cancellation from Shutdown; Monitoring Recovery

Network disconnects, channel closures, authentication errors, or broker restarts can stop a consumer from receiving messages **without** a `basic.cancel` notification. Therefore, critical applications must monitor both channels and connections:

```java
connection.addShutdownListener(signal -> {
    System.err.println("Connection shutdown: " + signal.getMessage());
});

channel.addShutdownListener(signal -> {
    System.err.println("Channel shutdown: " + signal.getMessage());
});
```

The Java client also provides a `basicConsume` overload accepting `ConsumerShutdownSignalCallback` to observe shutdown events tied to a consumer:

```java
ConsumerShutdownSignalCallback onShutdown = (consumerTag, signal) -> {
    System.err.println(
        "Consumer " + consumerTag + " stopped: " + signal.getMessage());
};

String tag = channel.basicConsume(
        "demo.orders.work.v1",
        false,
        deliverCallback,
        cancelCallback,
        onShutdown);
```

For long-running applications, consider **automatic connection recovery** and **topology recovery** in the RabbitMQ Java Client. Both are enabled by default in Java Client 5.x and can also be configured explicitly:

```java
ConnectionFactory factory = new ConnectionFactory();
factory.setHost("localhost");
factory.setAutomaticRecoveryEnabled(true);
factory.setTopologyRecoveryEnabled(true);
```

Automatic recovery can re-establish connections, channels, topology, and consumers after certain network interruptions. However, **do not treat every broker-initiated consumer cancellation as a self-healing network glitch**. If a queue was intentionally deleted, permissions were revoked, or the application declared topology incorrectly, fix the root cause and implement appropriate re-registration logic. Monitor health/readiness, delivery rates, callback exceptions, and consumer counts rather than relying solely on socket state.

In production, avoid placing the entire restart/recovery strategy directly inside `CancelCallback` if there is a risk of duplicate subscriptions or race conditions. Forward the event to a lifecycle management component with backoff, retry limits, and queue health checks.

## 10. Threading: Where Do Callbacks Run and What Should Be Avoided?

In the RabbitMQ Java Client, callbacks are dispatched via the connection's **dedicated executor**, not necessarily on the thread that called `basicConsume()`. Deliveries on the **same channel** are dispatched to consumers in the order sent by the broker, whereas different channels can execute concurrently.

Practical consequences:

- **Do not close the connection immediately after `basicConsume()`.** The connection and channel must stay open for as long as the consumer runs.
- **Do not arbitrarily share a `Channel` across multiple threads** concurrently. Protocol frame errors, double ACKs, and channel closures can occur. For concurrent workers, prefer one clear processing flow per worker/channel.
- **Avoid running very long tasks on callback dispatch threads**, as this can delay subsequent deliveries on the same channel; consider offloading work to a bounded executor while managing ACKs on the same channel.
- If offloading work to another thread, each delivery must be ACKed/NACKed **exactly once**, on the original channel. Do not use `multiple=true` when multiple threads can finish messages out of order.
- Prefer one consumer per channel to simplify processing order, error handling, and lifecycle management.

For short tasks, processing directly inside `DeliverCallback` as in the example is easy to control. For heavy tasks, design an internal bounded work queue, protect resources, and ACK after side effects complete; increasing the number of consumers/channels is often easier to trace than sharing one channel.

## 11. Guided Practice: Verifying States

| Step | Action | Expected Result |
|---|---|---|
| 1 | Run RabbitMQ and `OrderWorkConsumer` | Logs `Listening on ... as consumer ...` |
| 2 | Run `SendSampleOrders` | `DeliverCallback` prints payload, delivery tag, then ACK/NACK |
| 3 | Open `demo.orders.failed.v1` queue in Management | Contains message `INVALID:missing-customer-id` |
| 4 | Stop consumer with Enter | Application calls `basicCancel`; do **not** expect `CancelCallback` to run |
| 5 | Restart consumer, delete work queue via Management | `CancelCallback` reports broker cancelled consumer |
| 6 | Simulate slow processing and close channel before ACK in test environment | Unacknowledged message may be redelivered with `redelivered=true` |

**Extension exercise:** Add counters for ACKed/NACKed messages and processing duration; export metrics labeled by queue name and error type, avoiding consumer tags as high-cardinality metric labels. For retries, design a delayed retry queue + DLQ with a retry limit rather than infinite immediate requeue.

## 12. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| `basicConsume` fails, channel closes | Queue does not exist or missing `read` permission | Check queue/vhost and user permissions; declare queue before subscribing |
| Consumer receives no messages | Wrong queue/vhost, missing binding, or messages taken by another consumer | Verify route, queue depth, consumer count, `Ready/Unacked` |
| Queue continuously holds `Unacked` messages | Forgot to ACK/NACK or processing hung | Monitor callbacks and delivery tags; set task timeouts and ACK/NACK on all branches |
| Messages processed multiple times | ACK failed after side effect or reconnect/requeue | Build idempotent logic based on business keys |
| Channel closes with `unknown delivery tag` | ACKed on wrong channel or duplicate ACK | ACK exactly once on the channel that received the delivery, `multiple=false` |
| `CancelCallback` does not run after `basicCancel()` | Client-initiated cancellation does not fire this callback | Log active cancellation in the flow calling `basicCancel` |
| `CancelCallback` does not run when broker loses network | This is shutdown/recovery, not broker sending `basic.cancel` | Add shutdown listeners and manage recovery |
| Message disappears after NACK | `requeue=false` but queue has no DLX | Configure dead-lettering and check DLX routing |
| Failing message redelivered continuously | `basicNack(tag, false, true)` creates a hot retry loop | Use delayed retries with backoff and max attempts |
| Low throughput, low CPU | Prefetch too low, slow callback, too few consumers | Measure processing time and carefully increase consumers/prefetch |
| Queue redeclaration hits `PRECONDITION_FAILED` | Existing queue attributes/arguments differ from new declaration | Check actual configuration; use policies for dynamically updatable parameters |

## 13. Self-Check Questions

1. What two parameters does `DeliverCallback` receive? Distinguish between `consumerTag` and `deliveryTag`.
2. Why is `autoAck=true` unsuitable when processing orders that require database writes?
3. What happens if the user presses Enter and the application calls `basicCancel(tag)`? Must `CancelCallback` be invoked?
4. When a queue is deleted while being consumed, which event notifies the Java client?
5. When a message receives `basicNack(tag, false, false)`, where does it go if the queue has a DLX? What if the queue has no DLX?
6. Why should you not call `basicAck(tag, true)` when multiple threads may process messages concurrently?
7. What is the difference between a broker cancel and a channel shutdown? What must be monitored to detect both?

**Answer hints:** (1) consumer tag and `Delivery`; the delivery tag is inside `Delivery.getEnvelope()`; (2) processing failures after delivery still cause the broker to treat the message as completed; (3) stops subscription, `CancelCallback` is not a signal for client-initiated cancellations; (4) `basic.cancel` notification and `CancelCallback`; (5) dead-lettered or discarded; (6) risk of accidentally ACKing incomplete deliveries; (7) cancellation is a consumer event, shutdown is a channel/connection state change, requiring listeners/recovery.

## 14. Key Takeaways

- `basicConsume(queue, autoAck, deliverCallback, cancelCallback)` registers an asynchronous consumer and returns a `consumerTag`.
- `DeliverCallback` contains business processing; with `autoAck=false`, ACK only after processing succeeds and NACK/Reject according to policy upon failure.
- `CancelCallback` is for **broker-initiated cancellation**. When the application itself calls `basicCancel(consumerTag)`, do not expect this callback to run.
- Disconnections or channel closures must be monitored using **shutdown callbacks/listeners** and dedicated recovery mechanisms.
- ACK/NACK must use the **delivery tag of the exact channel**; consider prefetch, load limits, idempotent processing, and graceful shutdown.

## References

- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): consumers, callbacks, ACKs, connections, and thread safety.
- [RabbitMQ — Tutorial 2: Work Queues (Java)](https://www.rabbitmq.com/tutorials/tutorial-two-java): `DeliverCallback`, manual ACK, and `basicQos`.
- [RabbitMQ — Consumer Cancel Notification](https://www.rabbitmq.com/docs/consumer-cancel): semantics of broker-initiated cancellation.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): `basicCancel`, in-flight deliveries, and prefetch.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK semantics, errors, and redelivery.
- [RabbitMQ Java Client — Channel API (5.37.0)](https://javadoc.io/static/com.rabbitmq/amqp-client/5.37.0/com/rabbitmq/client/Channel.html): `basicConsume` and `basicCancel` overloads.

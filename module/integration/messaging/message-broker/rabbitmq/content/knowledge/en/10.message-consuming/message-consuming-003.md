# Consumer Registration, Consumer Tags, and Cancellation in RabbitMQ

## 1. Context and Lesson Objectives

A RabbitMQ queue can hold thousands of messages even when no application is currently running to read them. When Billing Service starts, it needs to **register a consumer** on the `billing.orders` queue. After successful registration, the broker begins pushing deliveries to the application's callback. When the service needs to stop receiving new tasks for maintenance or a new deployment, it must know the **consumer tag** of the current subscription to request **consumer cancellation**.

This is a core part of the **Message Consuming** chapter in the RabbitMQ module, directly tied to exchanges, queues, bindings, routing, and asynchronous processing in Java/Spring AMQP. Proper registration and cancellation also help control **consumer acknowledgements, retries, dead-lettering, quorum queues, prefetch, load limiting, permissions, and graceful shutdown**.

After this lesson, you will be able to:

1. Distinguish queues, consumer subscriptions, consumer tags, delivery tags, and channels.
2. Use `basic.consume` / `Channel.basicConsume(...)` to subscribe to messages under the push model.
3. Obtain broker-generated consumer tags or supply intentional client tags, and use them within their proper scope.
4. Call `basic.cancel` / `Channel.basicCancel(tag)` to stop receiving new deliveries.
5. Explain why **cancelling a consumer does not mean ACK/NACKing already-received messages**, does not automatically delete the queue, and does not guarantee handlers have finished.
6. Distinguish client-initiated cancellation, unexpected broker-initiated cancellation, channel/connection closure, and connection recovery.
7. Manage listeners using `@RabbitListener`, `RabbitListenerEndpointRegistry`, and `ConsumerTagStrategy` in Spring AMQP.
8. Design, monitor, and test safe consumer lifecycles in a lab environment.

> **Core Principle:** A consumer is a **subscription with a lifecycle** on a queue. The **consumer tag identifies the subscription**, whereas the **delivery tag identifies an individual message delivery for ACK/NACK**. The two tags must never be used interchangeably.

## 2. What Really Is a Consumer in RabbitMQ?

In AMQP 0-9-1, a **consumer** is not necessarily a standalone process. One application can open one connection, create multiple channels, and register one or more consumers across queues. A consumer is a **long-lived delivery subscription**; the broker pushes messages to a callback when data is available.

~~~mermaid
flowchart LR
    P["Publisher"] -->|"publish(exchange, routingKey)"| X["Exchange"]
    X -->|"binding"| Q["Queue: billing.orders"]
    Q -->|"basic.deliver"| CA["Consumer A<br/>tag=amq.ctag-A"]
    Q -->|"basic.deliver"| CB["Consumer B<br/>tag=amq.ctag-B"]
    CA -.->|"basic.ack/basic.nack via channel"| Q
    CB -.->|"basic.ack/basic.nack via channel"| Q
~~~

The diagram shows **two consumers on one queue**. RabbitMQ distributes deliveries among consumers based on availability, prefetch, and scheduling; **each message is not automatically broadcast to both**.

An `order.created` event can be delivered to Billing and Audit independently if each service owns its **own queue** with matching bindings. However, two Billing instances reading from `billing.orders` normally **share the work**, rather than each receiving a copy.

### 2.1. Push API vs. Polling

| Receiving approach | Java Client | Characteristics |
| --- | --- | --- |
| **Subscription (push)** | `channel.basicConsume(...)` | Subscribe once; broker pushes multiple deliveries; returns a consumer tag |
| **Polling (pull)** | `channel.basicGet(...)` | Each call asks the broker for at most one message; creates no tagged consumer subscription |
| **Spring listener container** | `@RabbitListener` / container | Framework manages subscriptions, channels, threads, acks, and recovery |

For continuously processing applications, a **push consumer** is usually more efficient than polling because it avoids repeated round trips when the queue is empty and supports prefetch/backpressure.

`basicGet` does not return a consumer tag and has no "basicCancel for a single basicGet". If code is polling, stopping the polling loop is not an AMQP `basic.cancel`.

## 3. Consumer Lifecycle: From Registration to Cancellation

A subscription goes through these stages:

~~~mermaid
sequenceDiagram
    participant A as Java/Spring application
    participant B as RabbitMQ broker
    participant Q as Queue
    A->>B: Open connection and channel
    A->>B: basic.consume(queue, autoAck, consumerTag?)
    B-->>A: basic.consume-ok(consumerTag)
    Note over A,B: Consumer is registered
    Q-->>A: basic.deliver(tag, deliveryTag, body)
    A->>B: basic.ack(deliveryTag)
    A->>B: basic.cancel(consumerTag)
    B-->>A: basic.cancel-ok(consumerTag)
    Note over A,B: No new deliveries sent to this consumer<br/>after cancel takes effect
    A->>B: Close channel/connection once in-flight work drains
~~~

Recommended sequence for a service:

1. Declare or verify the queue and bindings before subscribing.
2. Create a channel with the proper acknowledgement mode and prefetch.
3. Call `basicConsume` and store the returned consumer tag.
4. Receive deliveries; process and ACK/NACK per policy.
5. When shutting down, **stop accepting new work** via `basicCancel(tag)` or stopping the listener container.
6. Allow running handlers to finish, ACK/NACK, then close the channel/connection.
7. If shutdown times out or the connection drops, prepare for **redelivery** and protect with idempotency.

A consumer can re-register after cancellation; that becomes a **new subscription**, potentially with a different tag. Never treat a consumer tag as an immutable identity for a business service.

## 4. Five Easily Confused Identifiers

| Identifier | Example | Scope and purpose |
| --- | --- | --- |
| **Queue name** | `billing.orders` | Broker resource the application reads from; can outlive consumers |
| **Consumer tag** | `amq.ctag-...` | Identifies **one consumer subscription**; used in `basicCancel` and monitoring |
| **Delivery tag** | `17` | Delivery sequence number on the **receiving channel**; used for `basicAck`, `basicNack`, `basicReject` |
| **Message ID** | `evt-2026-017` | Property set by publisher for tracing/deduplication; not issued by consumer registration |
| **Correlation ID** | `req-42` | Matches request/reply or correlates business flows; not used for cancelling |

Example:

~~~text
Queue:          billing.orders
Consumer tag:   billing-instance-1-6ea2
Delivery tag:   17
Message ID:     evt-2026-017
Correlation ID: req-42
~~~

The command to cancel a consumer is:

~~~java
channel.basicCancel(consumerTag);
~~~

The command to ACK a delivery is:

~~~java
channel.basicAck(deliveryTag, false);
~~~

**Do not pass a consumer tag to `basicAck`; do not pass a delivery tag to `basicCancel`.** Even though libraries refer to both as "tags", they have **different data types and semantics**.

### 4.1. Consumer Tag Identifies a Subscription, Not a Queue

A single queue can have **multiple consumer tags** because multiple instances consume from it. A single application can have multiple consumer tags if listener concurrency is greater than 1. After a restart, the number of tags or tag values can change even though the queue name remains `billing.orders`.

A tag is generally meaningful only for managing the consumer during its current lifecycle and should not be persisted as a long-term business key or used as an idempotency key.

## 5. Registering a Consumer with `basic.consume`

AMQP 0-9-1 provides the `basic.consume` method to subscribe a consumer to a queue. In the RabbitMQ Java Client, a convenient API is:

~~~java
String consumerTag = channel.basicConsume(
    "billing.orders",  // Existing queue name
    false,             // autoAck = false: use manual ACK
    deliverCallback,
    cancelCallback
);
~~~

Upon success, the broker replies with `basic.consume-ok` and provides the consumer tag. The Java Client returns that `String` from `basicConsume`.

### 5.1. Key Parameters

| Parameter / Attribute | Purpose | What to avoid |
| --- | --- | --- |
| Queue name | Specifies where to receive messages | Confusing with publisher routing key |
| `autoAck` | `true`: broker considers message acked on delivery; `false`: requires ACK/NACK | Enabling auto-ack for tasks with important side effects |
| Optional consumer tag | Client requests a tag or lets broker generate one | Reusing duplicate tags across consumers/recovery |
| Consumer `exclusive` (certain overloads) | Requests only one consumer on supported queues | Confusing with queue `exclusive` |
| Delivery callback | Processes messages pushed by the broker | Blocking callback too long or ACKing on wrong channel |
| Cancel callback | Notified when broker unexpectedly cancels consumer | Assuming this always runs on client-initiated `basicCancel` |

For a **nonexistent** queue, a consume request usually causes a channel error, such as `404 NOT_FOUND`; the broker does not automatically create a queue just because `basicConsume` was called.

### 5.2. One Consumer Can Receive Many Messages

`basicConsume` **is not** a "fetch one message" call. Once registered, the callback can execute for **many consecutive deliveries** until the subscription is cancelled, the channel/connection is closed, or the broker cancels the subscription for another reason.

In real applications, opening and closing a consumer for **each** message increases round trips, subscription state churn, and race risks. Typically you subscribe at startup and keep it active until shutdown.

## 6. Broker-Generated vs. Client-Specified Consumer Tags

### 6.1. Letting the Broker Generate One

`basicConsume` overloads without a consumer tag parameter let the Java Client/broker generate a tag automatically via supported mechanisms:

~~~java
String tag = channel.basicConsume(
    "billing.orders",
    false,
    (consumerTag, delivery) -> {
        // Process and ACK here.
    },
    consumerTag -> {
        System.err.println("Unexpected cancel: " + consumerTag);
    }
);
System.out.println("Registered tag = " + tag);
~~~

RabbitMQ typically uses formats like `amq.ctag-...`. **Do not predict or manually reconstruct the tag string**; always use the **return value** from registration.

Per the RabbitMQ Java Client, calling an overload without a tag or passing an empty string for the consumer tag instructs the broker to generate a node-unique tag.

### 6.2. Supplying a Meaningful Tag for Observability

You can request a custom tag when readable logs or monitoring are helpful:

~~~java
String desiredTag =
    "billing-worker-" + java.util.UUID.randomUUID();

String actualTag = channel.basicConsume(
    "billing.orders",
    false,
    desiredTag,
    deliverCallback,
    cancelCallback
);
~~~

This Java Client overload accepts an **application-chosen consumer tag**. Always use the returned `actualTag` for operations, even when you supplied the desired tag.

**Recommendation:** Generate unique tags for active subscriptions, even across multiple instances or channels. The RabbitMQ Java Client warns that reusing tags on the same connection can make monitoring confusing and interfere with automatic recovery.

### 6.3. Uniqueness Scope

In AMQP 0-9-1, consumer tags identify consumers on a **channel**, and clients/brokers must maintain uniqueness within the active scope. In practice, **generate tags unique across the entire application/connection** so two consumers never accidentally share the same name.

Tags can repeat across two different connections without referring to the same subscription; therefore never manage or cancel a consumer on connection B by taking a string tag obtained from connection A and calling cancel on a different channel.

### 6.4. Avoid Sensitive Data in Tags

Although helpful for observability, consumer tags must not embed tokens, user emails, customer data, or secrets. Use a service/queue prefix and a short random ID. Combine connection name, vhost, queue, and consumer tag in logs when you need to pinpoint a subscriber.

## 7. Cancelling a Consumer with `basic.cancel`

When a service wants to **stop receiving new deliveries**, it sends `basic.cancel` with the registered consumer tag:

~~~java
channel.basicCancel(consumerTag);
~~~

The broker replies with `basic.cancel-ok`. Once cancellation takes effect, the broker stops sending new deliveries for that subscription; however, deliveries sent before cancellation took effect may **still be in flight**.

### 7.1. What Does Cancelling a Consumer NOT Do?

| Operator expectation | Does `basicCancel` do it? |
| --- | --- |
| Stop the specified subscription | **Yes** |
| Stop all other consumers on the same queue | **No** |
| Delete a normal queue | **No**, unless the queue's auto-delete conditions apply |
| ACK already-received deliveries | **No** |
| Automatically NACK/requeue all in-flight messages | **No** |
| Clear remaining backlog in the queue | **No** |
| Close the entire channel | **No** |
| Close the connection | **No** |
| Change exchanges/bindings/routing keys | **No** |

In particular, **cancelling a consumer does not automatically requeue unacknowledged messages**. To force the broker to make unacked deliveries available again, closing the associated **channel/connection** can trigger requeueing, though that must be weighed carefully because it can cause redelivery/duplicate business execution.

### 7.2. Deliveries May Already Be in Flight

~~~mermaid
sequenceDiagram
    participant A as Application
    participant B as RabbitMQ
    A->>B: basic.consume(queue, autoAck=false)
    B-->>A: basic.consume-ok(tag=T)
    B-->>A: basic.deliver(deliveryTag=21)
    A->>B: basic.cancel(consumerTag=T)
    B-->>A: basic.cancel-ok(T)
    Note over A: Handler for deliveryTag 21<br/>may still be running
    A->>B: basic.ack(deliveryTag=21)
    Note over A,B: Queue still exists; consumer T cancelled
~~~

Between issuing cancel and receiving `cancel-ok`, the client can still receive deliveries that were already in transit. Crucially: **do not assume all in-flight work is done just because `cancel-ok` arrived**. Wait for handlers to complete and ACK/NACK according to actual state.

### 7.3. Multiple Consumers on One Channel

If consumers `A` and `B` are registered on the same channel, then:

~~~java
channel.basicCancel(tagA);
~~~

cancels **only consumer A**; consumer B is not cancelled by that request and can keep receiving messages. However, **closing the channel** stops all consumers on that channel and affects unacked deliveries belonging to that channel.

## 8. Client-Initiated vs. Broker-Initiated Cancellation

There are two distinct cases—do not handle them as the same event:

### 8.1. Client-Initiated Cancellation

The application calls `basicCancel(tag)`, and the broker replies `basic.cancel-ok`. This is an **intentional** shutdown or subscription change. Do not treat it as an outage and immediately re-register the consumer if the operator's goal was to stop it.

### 8.2. Unexpected Broker-Initiated Cancellation

RabbitMQ provides the **consumer cancellation notifications** extension. When a queue is deleted, becomes unavailable, or a related event occurs, the broker can send `basic.cancel` **asynchronously from the broker side**. The RabbitMQ Java Client supports the `consumer_cancel_notify` capability by default for supported clients.

Applications receive this event via `CancelCallback` or `DefaultConsumer.handleCancel(...)`:

~~~java
String tag = channel.basicConsume(
    "billing.orders",
    false,
    (consumerTag, delivery) -> {
        // Business handler.
    },
    consumerTag -> {
        // Usually an unexpected broker-initiated subscription cancel.
        System.err.println(
            "Broker cancelled consumer: " + consumerTag);
        // Log/alert; inspect queue, channel, and recovery.
    }
);
~~~

**Do not blindly call `basicConsume` in an infinite loop inside the cancel callback.** If an administrator intentionally deleted the queue, automatically recreating it can fight administrative actions or trigger an error loop. Classify the cause, permissions, and topology before resubscribing.

### 8.3. `DefaultConsumer` Callbacks Clearly Distinguish Both Cases

The RabbitMQ Java Client provides `DefaultConsumer` for overriding callbacks:

| Callback | When invoked |
| --- | --- |
| `handleConsumeOk(tag)` | Broker confirms consumer registration |
| `handleDelivery(tag, envelope, properties, body)` | New delivery arrives |
| `handleCancelOk(tag)` | Confirms client-requested cancel |
| `handleCancel(tag)` | Broker cancels consumer unexpectedly |
| `handleShutdownSignal(tag, signal)` | Consumer's channel/connection closes or fails |

A channel/connection closing due to a socket error **is not the same** as the broker proactively sending `basic.cancel` when a queue is deleted. Handle shutdown/recovery separately; do not just register `CancelCallback` and assume you caught every consumer loss scenario.

## 9. Consumer Tag Is Not Delivery Tag: ACK Rules

In a Java Client callback, a delivery provides:

~~~java
String consumerTag = receivedConsumerTag;
long deliveryTag = delivery.getEnvelope().getDeliveryTag();
String exchange = delivery.getEnvelope().getExchange();
String routingKey = delivery.getEnvelope().getRoutingKey();
boolean redelivered = delivery.getEnvelope().isRedeliver();
~~~

`consumerTag` identifies the **receiving subscription**; `deliveryTag` identifies the **specific delivery on the channel**.

Acknowledge properly:

~~~java
channel.basicAck(deliveryTag, false);
~~~

NACK if processing fails:

~~~java
channel.basicNack(deliveryTag, false, false);
~~~

`basicNack(..., requeue=false)` can dead-letter the message if the queue has a configured DLX, or drop it if there is no DLX; do not assume every error will be retried.

### 9.1. Delivery Tags Are Channel-Scoped

Never use `deliveryTag=21` from Channel A to ACK on Channel B. The broker can reject it as an invalid tag and close the channel. When connection recovery opens a new channel, delivery tags can restart; never persist delivery tags long-term in a database to ACK after a restart.

The RabbitMQ Java Client includes delivery tag handling during automatic recovery, but applications should still ACK on the exact channel that received the delivery and never assume tags are global.

### 9.2. Cancelling a Subscription with Unacked Messages

If `basicCancel` occurs while 10 messages are unacked:

- The broker stops sending new deliveries to **that consumer** once cancellation takes effect.
- Those ten delivered messages remain in the channel's **unacknowledged** state.
- The application can finish processing and ACK/NACK them while the channel remains open.
- If the channel/connection closes before ACK, the broker can redeliver the messages to another consumer or after recovery.

This is why shutdown requires **draining in-flight work**, rather than calling `basicCancel` and immediately closing the channel.

## 10. Java Client: Lab Program to Subscribe, Receive, ACK, and Cancel

The example below demonstrates a complete lifecycle on a **temporary broker-named queue**. The queue uses `exclusive=true` and `autoDelete=false` to clearly demonstrate: **cancelling a consumer does not automatically delete the queue**; the queue is only removed when the declaring connection closes.

Requirements:

- RabbitMQ running on `localhost:5672`.
- `com.rabbitmq:amqp-client` dependency compatible with the broker.
- Environment variables `RABBITMQ_USER` and `RABBITMQ_PASSWORD` set.
- Java 11 or later.

### 10.1. Lab Code

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class ConsumerLifecycleLab {
    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        try (Connection connection =
                 factory.newConnection("consumer-lifecycle-lab");
             Channel channel = connection.createChannel()) {

            // Broker chooses queue name; exclusive ensures queue auto-removes
            // when connection closes. Avoid autoDelete to show
            // basicCancel does NOT delete the queue.
            AMQP.Queue.DeclareOk declared =
                channel.queueDeclare("", false, true, false, null);
            String queueName = declared.getQueue();

            System.out.println("Queue name = " + queueName);

            channel.basicQos(2);  // At most 2 unacked deliveries.
            CountDownLatch processed = new CountDownLatch(1);

            String consumerTag = channel.basicConsume(
                queueName,
                false,              // Manual ACK.
                (tag, delivery) -> {
                    long deliveryTag =
                        delivery.getEnvelope().getDeliveryTag();
                    String body = new String(
                        delivery.getBody(),
                        StandardCharsets.UTF_8
                    );

                    try {
                        System.out.println(
                            "DELIVERY consumerTag=" + tag
                            + " deliveryTag=" + deliveryTag
                            + " body=" + body);

                        // Business logic before ACK.
                        channel.basicAck(deliveryTag, false);
                    } catch (Exception failure) {
                        channel.basicNack(
                            deliveryTag, false, false);
                        System.err.println(
                            "Failed to process: " + failure);
                    } finally {
                        processed.countDown();
                    }
                },
                tag -> System.err.println(
                    "Unexpected broker cancel: " + tag)
            );

            System.out.println("Consumer tag = " + consumerTag);

            channel.confirmSelect();
            channel.basicPublish(
                "", queueName, null,
                "before-cancel".getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);

            boolean complete = processed.await(10, TimeUnit.SECONDS);
            if (!complete) {
                channel.basicCancel(consumerTag);
                throw new IllegalStateException(
                    "No delivery observed in lab");
            }

            // Consumer processed/ACKed first message;
            // now cancel subscription.
            channel.basicCancel(consumerTag);
            System.out.println(
                "Consumer cancelled: " + consumerTag);

            // Queue still exists because autoDelete=false.
            channel.basicPublish(
                "", queueName, null,
                "after-cancel".getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);

            long ready =
                channel.queueDeclarePassive(queueName)
                    .getMessageCount();

            System.out.println("Ready after cancel = " + ready);
            // Expect ready=1, since no consumer remains.
        }
        // Closing connection removes the exclusive queue.
    }
}
~~~

### 10.2. Expected Output

~~~text
Queue name = amq.gen-...
Consumer tag = amq.ctag-...
DELIVERY consumerTag=amq.ctag-... deliveryTag=1 body=before-cancel
Consumer cancelled: amq.ctag-...
Ready after cancel = 1
~~~

**Observe four distinctions:**

1. `queueName` comes from `DeclareOk.getQueue()`, while `consumerTag` comes from `basicConsume(...)`: **two different names**.
2. The delivery callback receives both the consumer tag and the numeric delivery tag.
3. After `basicCancel(consumerTag)`, the subscription has ended, yet the queue still exists **on this connection** because `autoDelete=false`.
4. The `after-cancel` message has no consumer to receive it, so it sits in Ready state. When the connection closes, the exclusive queue is removed.

If you run on a broker version or lab environment with different policies, verify topology and permissions. The code uses a broker-named queue to avoid impacting production queues or deleting shared queues.

### 10.3. Limitations of This Example

This is a **single-message smoke test**, using a latch to determine when the handler finished before cancelling. It is **not** a complete graceful shutdown pattern for thousands of concurrently running handlers.

When a business exception occurs, `basicNack(requeue=false)` in the example can drop the message if the queue has no DLX. In real applications, configure a DLX, logging, and appropriate retries. Temporary exclusive queues are not meant for durable data retention.

## 11. Java Client: Client-Specified Consumer Tag and Lifecycle Callbacks

To better see `basic.consume-ok`/`basic.cancel-ok`, use `DefaultConsumer`:

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DefaultConsumer;
import com.rabbitmq.client.Envelope;
import com.rabbitmq.client.ShutdownSignalException;
import java.io.IOException;
import java.util.UUID;

// Assume valid Channel channel and String queueName already exist.
String desiredTag = "billing-" + UUID.randomUUID();

DefaultConsumer consumer = new DefaultConsumer(channel) {
    @Override
    public void handleConsumeOk(String consumerTag) {
        System.out.println("CONSUME_OK " + consumerTag);
    }

    @Override
    public void handleDelivery(
            String consumerTag, Envelope envelope,
            AMQP.BasicProperties properties, byte[] body)
            throws IOException {
        try {
            // Business handler: validate/perform idempotent work.
            channel.basicAck(envelope.getDeliveryTag(), false);
        } catch (Exception e) {
            channel.basicNack(
                envelope.getDeliveryTag(), false, false);
        }
    }

    @Override
    public void handleCancelOk(String consumerTag) {
        System.out.println("CANCEL_OK " + consumerTag);
    }

    @Override
    public void handleCancel(String consumerTag)
            throws IOException {
        System.err.println("BROKER_CANCEL " + consumerTag);
    }

    @Override
    public void handleShutdownSignal(
            String consumerTag,
            ShutdownSignalException signal) {
        System.err.println(
            "CHANNEL_OR_CONNECTION_CLOSED " + consumerTag);
    }
};

String actualTag = channel.basicConsume(
    queueName, false, desiredTag, consumer);
System.out.println("Registered = " + actualTag);

// When needing to stop receiving:
channel.basicCancel(actualTag);
~~~

**Differences:**

- `handleConsumeOk` notifies that registration succeeded.
- `handleCancelOk` corresponds to **client-requested cancellation**.
- `handleCancel` corresponds to **unexpected broker cancellation**.
- `handleShutdownSignal` reflects channel/connection closure; do not mistake it for `basic.cancel-ok`.

The snippet illustrates callback APIs, not a complete `main` method. Do not close the channel from another thread while a callback is ACKing on that same channel. Use a lifecycle manager to coordinate stopping and draining in-flight work.

## 12. Safely Closing a Consumer: Cancel, Drain, ACK, Close

A service processing thousands of messages cannot simply do:

~~~java
channel.basicCancel(consumerTag);
channel.close();
~~~

If handlers are still running or deliveries remain unacked, closing the channel immediately can cause the broker to **requeue** those deliveries. After reconnection, another consumer reprocesses them; if the earlier business logic committed to the database before ACKing, it can create **duplicate side effects**.

### 12.1. Graceful Shutdown Flow

~~~mermaid
flowchart TD
    SIG["SIGTERM / readiness=false"] --> STOP["Stop accepting new requests/tasks"]
    STOP --> CANCEL["basic.cancel(consumerTag)"]
    CANCEL --> DRAIN["Wait for in-flight handlers to finish<br/>within configured timeout"]
    DRAIN --> DONE{"All in-flight done?"}
    DONE -->|"Yes"| ACK["Ensure proper ACK/NACK<br/>for each delivery"]
    ACK --> CLOSE["Close channel/connection"]
    DONE -->|"Timeout"| REC["Close channel in controlled manner<br/>accept redelivery + idempotency"]
    REC --> CLOSE
~~~

With the Java Client, the application needs to **track running handlers and wait for completion**. Each delivery callback may submit an asynchronous task. To ensure you do not miss callbacks already dispatched before cancel, you must also handle the **race between callback dispatch and recording in-flight tasks**—do not simply read an `AtomicInteger` equal to 0 at a single instant and assume no work remains.

A simpler approach in framework-based environments is using a **listener container lifecycle** that supports stopping and graceful draining, rather than implementing all concurrency and shutdown logic yourself.

### 12.2. Callback Handling Guidelines

- ACK/NACK **on the channel that received the delivery**, using the exact delivery tag.
- Do not casually use `basicAck(tag, true)` when multiple worker threads ACK concurrently; the `multiple` flag can cause double ACKs.
- If offloading work to a thread pool, enforce a **bounded queue** and backpressure rather than creating unbounded futures.
- Do not block for long inside consumer callback threads, as that can stall other callbacks on the same channel.
- When stopping, do not accept new tasks in application handlers after shutdown begins.
- Consumers should apply finite timeouts for database/API calls; never wait forever and hang shutdown.

## 13. Spring AMQP: How Does `@RabbitListener` Create Consumers?

Spring AMQP manages consumers via **listener containers**. Instead of calling `channel.basicConsume` directly, `@RabbitListener` binds your method to a container, and the container registers one or more AMQP consumers on the queue.

### 13.1. Example Listener Logging Tags

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
class BillingMessageListener {

    @RabbitListener(
        id = "billingOrdersListener",
        queues = "billing.orders"
    )
    public void handle(
            String payload,
            @Header(AmqpHeaders.CONSUMER_TAG) String consumerTag,
            @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String routingKey) {

        System.out.println(
            "consumerTag=" + consumerTag
            + ", routingKey=" + routingKey
            + ", body=" + payload
        );

        // Validate + process idempotently here.
        // With ACK mode AUTO, container ACKs when handler succeeds.
    }
}
~~~

`id="billingOrdersListener"` is the **Spring listener endpoint/container ID**, **not the AMQP consumer tag**. The actual RabbitMQ consumer tag may differ and will change when the container recreates consumers after reconnects or concurrency scaling.

If a listener processes JSON objects, configure an appropriate message converter and schema. This example uses `String` to focus on lifecycle; never log sensitive payloads in production.

### 13.2. Who Declares the Queue?

`@RabbitListener(queues = "billing.orders")` **does not ensure the queue already exists**. The queue must be pre-declared via IaC, `RabbitAdmin`, or `Queue`/`Exchange`/`Binding` beans.

Example topology beans:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class BillingQueueTopology {
    @Bean
    DirectExchange billingExchange() {
        return new DirectExchange("billing.commands", true, false);
    }

    @Bean
    Queue billingOrdersQueue() {
        return new Queue("billing.orders", true);
    }

    @Bean
    Binding billingOrdersBinding(
            Queue billingOrdersQueue,
            DirectExchange billingExchange) {
        return BindingBuilder.bind(billingOrdersQueue)
            .to(billingExchange)
            .with("billing.order");
    }
}
~~~

In Spring Boot with `spring-boot-starter-amqp`, `RabbitAdmin` is usually auto-configured when conditions are met, though it requires `configure` permissions on the vhost. With multiple instances, keep topology consistent to avoid `PRECONDITION_FAILED`.

## 14. Spring: Starting and Stopping with `RabbitListenerEndpointRegistry`

Instead of holding a consumer tag to call `basicCancel` manually, Spring manages the lifecycle of the **entire listener container**.

A listener can be marked **not to start automatically**:

~~~java
@RabbitListener(
    id = "billingOrdersListener",
    queues = "billing.orders",
    autoStartup = "false"
)
public void receive(String payload) {
    // Process business message.
}
~~~

Then control it via `RabbitListenerEndpointRegistry`:

~~~java
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.stereotype.Service;

@Service
class BillingConsumerLifecycle {
    private final RabbitListenerEndpointRegistry registry;

    BillingConsumerLifecycle(
            RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void start() {
        MessageListenerContainer container =
            requireContainer();
        container.start();
    }

    public void stop() {
        MessageListenerContainer container =
            requireContainer();
        container.stop();
    }

    public boolean isRunning() {
        return requireContainer().isRunning();
    }

    private MessageListenerContainer requireContainer() {
        MessageListenerContainer container =
            registry.getListenerContainer("billingOrdersListener");
        if (container == null) {
            throw new IllegalStateException(
                "Listener endpoint not registered");
        }
        return container;
    }
}
~~~

**Distinguish:**

- `billingOrdersListener` is the **Spring listener container ID**, stable in config.
- One container can create **multiple AMQP consumer tags**, depending on concurrency and queue count.
- `container.stop()` coordinates stopping consumers without requiring manual `basicCancel` per tag.
- When restarted, the container may create **new consumer subscriptions**; do not cache old tags to manage the container.

By default, Spring AMQP attempts to process waiting prefetched messages before stopping the container per applicable policy/version; settings such as `forceStop` can change this behavior and cause unprocessed messages to be requeued. Never assume every stop finishes all side effects: timeouts, exception policies, and idempotency are still needed.

### 14.1. When Should You Stop a Listener Without Shutting Down the App?

- Pausing Billing while the downstream database undergoes maintenance.
- Stopping a specialized event-group consumer before a new schema rollout.
- Detecting a poison message that requires operational intervention.
- Controlled traffic shifting from one consumer group to another.

Note: stopping consumers **does not stop publishers**. If publishers continue sending to the queue, the backlog will keep growing; ensure appropriate queue limits, disk budget, and monitoring.

## 15. Spring `ConsumerTagStrategy`: Assigning Meaningful Tags

Spring AMQP supports `ConsumerTagStrategy` to generate consumer tags from the queue name or instance details.

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.support.ConsumerTagStrategy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.util.UUID;

@Configuration
class TaggedListenerFactoryConfiguration {

    @Bean
    SimpleRabbitListenerContainerFactory taggedConsumerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setPrefetchCount(8);
        factory.setConcurrentConsumers(2);
        factory.setAcknowledgeMode(
            org.springframework.amqp.core.AcknowledgeMode.AUTO
        );

        ConsumerTagStrategy tagStrategy = queue ->
            "billing-" + queue + "-" + UUID.randomUUID();
        factory.setConsumerTagStrategy(tagStrategy);
        return factory;
    }
}
~~~

Attach the factory to a listener:

~~~java
@RabbitListener(
    id = "billingOrdersListener",
    queues = "billing.orders",
    containerFactory = "taggedConsumerFactory"
)
public void handle(String payload) {
    // Process...
}
~~~

Each created consumer gets a tag per the strategy, such as `billing-billing.orders-<uuid>`. Do not omit the UUID if multiple instances or concurrency would produce duplicate tags. Tag names are useful for observability, not as business event keys.

The Spring examples in sections 13–15 are **alternative configuration options**—do not copy two `@RabbitListener` methods with the same `id` into the same application. Choose one listener with one lifecycle strategy.

## 16. Manual ACK, Auto ACK, and Consumer Tags

### 16.1. AMQP `autoAck=true` vs. Spring `AcknowledgeMode.AUTO`

| Mode | Behavior |
| --- | --- |
| AMQP Java Client `basicConsume(queue, true, ...)` | Broker treats delivery as acknowledged upon dispatch, not waiting for handler ACK |
| AMQP Java Client `basicConsume(queue, false, ...)` | Handler must send `basicAck` or `basicNack`/`basicReject` |
| Spring listener container `AcknowledgeMode.AUTO` | Container sends ACK when handler succeeds according to policy |
| Spring listener container `AcknowledgeMode.MANUAL` | Listener is responsible for calling ACK/NACK on Channel |
| Spring listener container `AcknowledgeMode.NONE` | Does not send manual ACK; equivalent to AMQP auto-ack mechanism |

Never assume that a callback being invoked means "processing succeeded" when using auto-ack. For tasks with side effects like payments, database writes, or API calls, use appropriate manual/deferred ACK and idempotency.

### 16.2. Spring Manual ACK Example

~~~java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import java.io.IOException;

class ManualAckListener {
    @RabbitListener(
        id = "manualBillingListener",
        queues = "billing.orders",
        ackMode = "MANUAL"
    )
    public void receive(
            String body,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag,
            @Header(AmqpHeaders.CONSUMER_TAG) String consumerTag)
            throws IOException {

        try {
            // Validate and process body idempotently.
            processBusiness(body);
            channel.basicAck(deliveryTag, false);
        } catch (Exception error) {
            channel.basicNack(deliveryTag, false, false);
        }
    }

    private void processBusiness(String body) {
        // Implement business transaction here.
    }
}
~~~

This listener example should be placed in a real Spring component if using `@RabbitListener`. Verify DLX configuration for `requeue=false`; without a DLX, failing messages can be dropped. Do not swallow exceptions without recording errors/metrics in production.

When a callback receives both `consumerTag` and `deliveryTag`, only `deliveryTag` is passed to `basicAck`/`basicNack`. `consumerTag` is used to identify the delivery source and manage the subscription.

## 17. Prefetch and Concurrency When Registering Multiple Consumers

Registering multiple consumers on the same queue can increase throughput, but also increases unacked deliveries and load on downstream systems.

### 17.1. Prefetch Caps In-Flight Messages

In the RabbitMQ Java Client:

~~~java
channel.basicQos(10);  // Typically applies prefetch count per consumer.
channel.basicConsume(queueName, false, deliverCallback, cancelCallback);
~~~

RabbitMQ applies `basic.qos` with per-consumer prefetch semantics in common configurations, differing from pure AMQP's per-channel interpretation; consult consumer prefetch documentation if using `global=true` or multiple consumers per channel.

**Prefetch is not a byte count.** With 4 consumers × prefetch 10 × 2 MiB messages, in-flight message bodies alone take roughly 80 MiB, excluding decoded objects and buffers.

### 17.2. Spring Listener Concurrency

Example:

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 8
~~~

A listener container can run **multiple consumer registrations**. If there are three application instances and each runs two consumers, the queue can show **six consumers** on the broker.

Stopping the container on one instance cancels only that instance's consumers; other instances keep consuming the queue. Never mistake "container stopped" on one process for the entire system having stopped consuming.

### 17.3. Consumer Tags Help Identify Individual Subscribers

In the RabbitMQ Management UI, you can see consumer tags alongside channels, ACK mode, and prefetch. This helps locate a slow instance or consumer leak. However, a tag itself does not tell you exact resource footprint; inspect throughput, queue backlog, consumer capacity, and heap.

## 18. Exclusive Consumer, Exclusive Queue, and Single Active Consumer

These three concepts are distinct:

| Mechanism | Meaning | Use case |
| --- | --- | --- |
| **Exclusive queue** | Queue bound to its declaring connection; other connections are restricted and queue is deleted when owner connection closes | Temporary reply/session queues |
| **Exclusive consumer** | One consumer requests exclusive access to read a supported **classic queue**; no other consumers may coexist | Special single-consumer access at a time |
| **Single Active Consumer (SAC)** | Multiple consumers can register, yet only one is active while others stay on standby per queue mechanism | Failover active consumer while keeping standby subscriptions ready |

### 18.1. Exclusive Consumer Is Not an Exclusive Queue

With `basic.consume` setting `exclusive=true` on a classic queue, the broker only accepts it if no other consumer exists on the queue per exclusivity rules. If the exclusive consumer is cancelled, the application must ensure a new consumer registers if processing should continue.

Quorum queues do not use the classic **exclusive consumer** mechanism; if you need a single active consumer, evaluate **Single Active Consumer**.

### 18.2. Single Active Consumer vs. `concurrency=1`

SAC at the broker/queue level guarantees only one active consumer at a time for supported queue types; standby consumers can take over if the active consumer cancels or drops. Setting `concurrency=1` on each Spring instance **does not guarantee** only one active consumer cluster-wide, because multiple instances can still consume concurrently.

For standard queues, SAC is declared via an argument:

~~~java
Map<String, Object> arguments = new HashMap<>();
arguments.put("x-single-active-consumer", true);

channel.queueDeclare(
    "orders.serial",
    true,
    false,
    false,
    arguments
);
~~~

The snippet requires `java.util.Map`/`java.util.HashMap` imports. Do not alter arguments of an existing production queue via an incompatible re-declare; perform a controlled topology migration if attributes must change.

## 19. Consumers Cancelled Due to Disconnection or Topology Changes

A consumer can disappear not only because of `basicCancel`:

- Connection or channel closed.
- Queue deleted or became unavailable.
- Broker node failure.
- Cluster/leader changes affecting consumers depending on support and config.
- Spring listener container stopped or restarted.
- Temporary exclusive/auto-delete queue disappeared due to owner connection or consumer lifecycle.
- Application tried to consume from a nonexistent queue and the channel closed with an error.

### 19.1. Automatic Recovery in the Java Client

The RabbitMQ Java Client supports automatic connection recovery and topology recovery within its configured scope. The typical logical recovery sequence is:

~~~text
Connection -> Channels -> Queues -> Exchanges -> Bindings -> Consumers
~~~

Do not register **duplicate** consumers manually while connection recovery is re-establishing subscriptions. Choose **one clear owner**: client automatic recovery or coordinated application recovery logic.

After recovery:

- Consumer tags may change depending on how consumers are created/restored.
- Delivery tags can be reassigned on the new channel.
- Exclusive/server-named queues may be recreated with new names if supported.
- Unacked messages from before the outage may be redelivered.
- Events published during the window a temporary queue was gone **are not replayed** by the exchange.

### 19.2. Spring Listener Containers and Recovery

Spring AMQP listener containers manage connections, channels, and consumer registrations according to framework policy. When encountering missing queues, cancellations, or connection resets, restart/recovery behavior depends on container type, `missingQueuesFatal`, `RabbitAdmin`, and backoff/recovery settings.

Do not catch every callback just to call `registry.start()` immediately and indefinitely. Instead, inspect framework logs, queue/binding state, permissions, and retry intervals. Especially distinguish **intentional stops** from **broker-initiated cancels**.

### 19.3. Auto-Delete Queues After Cancel

An `autoDelete=true` queue is normally deleted when its **last consumer disappears**, provided the queue previously had at least one consumer. Thus, `basicCancel(tag)` **can indirectly cause queue deletion** if it was the last consumer of an auto-delete queue.

For normal durable/non-auto-delete queues, however, `basicCancel` **does not delete the queue**. If you need to retain backlog while a service is offline, use a queue with a stable lifecycle and appropriate properties.

## 20. Monitoring Consumer Tags and Lifecycle in Operations

### 20.1. RabbitMQ Management UI

If the broker has the Management Plugin at `http://localhost:15672`:

1. Open **Queues and Streams** and select `billing.orders`.
2. View **Consumers**: number of registered consumers and details of consumer tags, channels/connections, ACK mode, and prefetch.
3. Stop a listener or call `basicCancel`; watch the consumer count decrease.
4. Check `messages_ready` rising if publishers keep sending while no consumer remains.
5. Check `messages_unacknowledged` if handlers are still processing or failing to ACK.
6. Inspect Connections/Channels and logs when a consumer tag disappears unexpectedly.

Combine consumer tags with **connection name, queue name, and vhost** to pinpoint the exact process. Do not infer authorization from a tag prefix, as it is not an authentication identity.

### 20.2. RabbitMQ CLI

If the broker runs in Docker Compose service `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_consumers
docker compose exec rabbitmq rabbitmqctl list_queues name consumers messages_ready messages_unacknowledged
docker compose exec rabbitmq rabbitmqctl list_connections name state channels
docker compose exec rabbitmq rabbitmq-diagnostics status
~~~

To query a specific vhost:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_consumers -p /
~~~

Column syntax/formatting can vary by RabbitMQ version; run `rabbitmqctl list_consumers --help` for valid columns. Never attempt to cancel a consumer by deleting the queue from the Management UI when you only need to stop one subscriber.

### 20.3. Signals Worth Alerting On

| Metric or signal | Operational question |
| --- | --- |
| Consumer count per queue | Did a subscriber vanish or multiply abnormally? |
| Consumer tags + connection name | Which instance/session is reading the queue? |
| `messages_ready` | Is backlog growing while consumers are stopped? |
| `messages_unacknowledged` | Are handlers slow or forgetting to ACK? |
| Delivery/ACK/NACK rates | Are consumers processing correctly and keeping pace with publishers? |
| Consumer capacity | Does the queue need more consumers or performance tuning? |
| Redelivery/DLQ | Are shutdowns/crashes increasing retries? |
| Channel/connection closures | Were consumers lost due to broker or application lifecycle? |
| Memory/disk alarms, flow | Is the broker throttling load? |
| Time to drain | How long does graceful shutdown take; does it exceed deploy deadlines? |

Do not use a **higher** consumer count as the sole metric of success. More consumers can increase database contention, inflight/prefetch volume, and lower actual throughput.

## 21. Common Errors and Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `basicConsume` reports `404 NOT_FOUND` | Queue does not exist or wrong vhost | Declare queue/binding first, check vhost |
| `basicConsume` reports `403 ACCESS_REFUSED` | Missing read or required permission | Check user/vhost permissions |
| Consumer tag appears in UI but no deliveries arrive | Queue empty; SAC standby; prefetch/in-flight full or other consumer taking | Check Ready, Unacked, active flag, ACK mode |
| Tag disappears after restart | Subscription is a runtime resource; recovery recreates it | Use current tag; never cache old tags |
| Cancelled tag A yet consumer B still receives | `basicCancel` only cancels A | Stop all intended tags/containers |
| Cancelled consumer yet Ready keeps rising | Publishers still publishing | Assess backlog, pause producers, or plan draining |
| Cancelled yet Unacked > 0 | Cancel does not ACK/NACK in-flight | Wait for processing, ACK/NACK, or planned shutdown |
| Message processed twice after shutdown | ACK failed/connection dropped before ACK | Idempotency, monitor transactions + ACK |
| `CancelCallback` does not fire on app-initiated cancel | Callback is mainly for broker-initiated cancels | Use `handleCancelOk` or stop coordination logic |
| Queue vanished after cancel | `autoDelete` queue and last consumer left | Use durable/non-auto-delete queues when backlog retention is needed |
| Spring shows many consumer tags from one `@RabbitListener` | Container concurrency > 1 | Check `concurrentConsumers` and instance count |
| Spring stops and restarts with a different tag | Container creates a new subscription | Control via registry container ID |
| Exclusive queue reports `RESOURCE_LOCKED` | Another connection owns the queue | Check declaring connection; use server-generated names for temporary queues |
| New consumer rejected due to exclusive consumer | Queue already has an exclusive consumer | Choose another consumer, SAC, or migration |
| Consumer callback overloads CPU | Slow handler, high concurrency/prefetch | Limit load, measure CPU/heap/downstream |
| Broker proactively cancelled due to deleted queue | Topology/lifecycle change | Alert, verify owner before recreating queue |

### 21.1. Boundary Between Tags and Retries

When a message fails, the consumer **ACKs/NACKs the delivery tag**—it does not "cancel the consumer to retry the message". Cancelling a consumer only stops the subscription; retries are handled via requeue, DLX, retry queues, backoff, or application logic.

Do not handle a poison message by endlessly cancelling and re-registering new consumers: that fixes neither payload nor schema and causes churn, log flooding, or redelivery loops.

## 22. Three Real-World Deployment Scenarios

### Scenario A — Rolling Deployment of Billing Service

You have three Billing instances consuming `billing.orders`. During rollout:

1. Mark the old instance unready for new tasks.
2. Stop the listener container or cancel the subscription on that instance.
3. Wait for already-received handlers to finish/ACK within a time limit.
4. Close the connection and stop the old process.
5. Bring up the new instance, then verify consumer count, tags, ACK rate, and backlog.

Other instances keep receiving messages. If shutdown times out, unacked deliveries may redeliver; transactions/idempotency must tolerate this.

### Scenario B — Short-Lived Debug Subscriber

A console tool wants to observe events for a few minutes. It can create a **server-named exclusive queue**, register a consumer, and store the tag. When the user stops watching:

1. `basicCancel(tag)` stops the subscription.
2. If the queue is auto-delete and this was the last consumer, the queue can delete itself.
3. Closing the connection removes any remaining exclusive queue.

Never use temporary queues for important commands that must preserve backlog while the console is offline.

### Scenario C — System Requiring One Active Consumer

If business logic requires ordered processing with a single active consumer, do not simply set the tag to `"leader"` or assume the consumer with the alphabetically smallest tag gets priority. Evaluate **single active consumer**, concurrency, prefetch, and idempotency/aggregate versioning.

When the active consumer cancels, a standby can take over via SAC, though unacked messages and ordering must still be evaluated under actual queue semantics.

## 23. Hands-On Lab: Subscribe, Cancel, Re-Subscribe

### 23.1. Preparation

- Local RabbitMQ lab running via Docker/Compose.
- AMQP port `5672` and Management port `15672` if the plugin is enabled.
- User with declare/consume/publish permissions in the lab vhost.
- Java Client or Spring Boot with `spring-boot-starter-amqp`.
- A **dedicated lab queue**; never test cancel/delete on production queues.

### 23.2. Lab 1 — Verify `basicConsume` and `basicCancel`

1. Run `ConsumerLifecycleLab` from Section 10.
2. Record the **queue name**, **consumer tag**, and **delivery tag** in a table.
3. Verify the `before-cancel` message is received and ACKed.
4. Observe the consumer tag in the Management UI while the subscription runs (extend the lab window in a controlled way if you need longer observation).
5. After `basicCancel`, verify consumer count drops.
6. Publish `after-cancel` and verify one Ready message stays in the queue while the connection remains open.
7. Close the connection; the exclusive queue disappears.

### 23.3. Lab 2 — Client-Specified Consumer Tag

1. Create another lab queue or use an empty queue in an isolated vhost.
2. Use the `basicConsume(queue, false, desiredTag, ...)` overload.
3. Set a tag with prefix `lab-consumer-` and a UUID.
4. Verify the tag in the CLI/UI and callback.
5. Cancel using the **returned actual consumer tag**.
6. Re-subscribe to the same queue after cancel and observe the new subscription tag.

Do not intentionally provoke duplicate-tag errors on a shared broker.

### 23.4. Lab 3 — Spring Start/Stop

1. Create `@RabbitListener(id="billingOrdersListener", autoStartup="false")`.
2. Start the application; confirm the listener container is not yet receiving messages.
3. Invoke `RabbitListenerEndpointRegistry.getListenerContainer("billingOrdersListener").start()` via a lab management method.
4. Verify the consumer tag appears and messages are processed.
5. Call `container.stop()`; observe consumer count drop to 0 for that instance.
6. Publish more messages: they wait in the queue if no other consumer is active.
7. Call `start()` again; verify waiting messages are processed and the tag may differ.

### 23.5. Lab 4 — In-Flight Messages During Cancel

1. Use **manual ACK**, prefetch=2, and a bounded slow handler.
2. Publish two messages, let the consumer receive them without ACKing right away.
3. Call `basicCancel(tag)` and observe Unacked can remain > 0.
4. Let the handler finish and ACK; Unacked drops.
5. Repeat on another lab queue, then **close the channel before ACK**; observe redelivery when a new consumer subscribes.
6. Record `redelivered` and the event ID to explain why idempotency is necessary.

This lab controls ACK timing to teach delivery mechanics—**it is not a guide for dropping messages in production**.

### 23.6. Result Log Sheet

| Action | Consumer tag | Queue consumers | Ready | Unacked | Conclusion |
| --- | --- | ---: | ---: | ---: | --- |
| Before register | — | … | … | … | … |
| After basicConsume | … | … | … | … | … |
| While handler is processing | … | … | … | … | … |
| After basicCancel | … | … | … | … | … |
| After ACKing in-flight | … | … | … | … | … |
| After re-registering | … | … | … | … | … |

Record **actual** data from UI/CLI/logs; exact numbers depend on timing and environment queue policies.

## 24. Self-Check Questions

1. Which AMQP 0-9-1 method registers a consumer? What is the Java Client API name?
2. Where is the consumer tag generated when calling `basicConsume` without passing a tag?
3. How do consumer tag and delivery tag differ in type, scope, and purpose?
4. Does a queue having three consumer tags mean three identical copies of a message are delivered to all three?
5. Does calling `basicCancel(tag)` delete the queue? When can queue deletion happen?
6. Why can a consumer still have Unacked messages after receiving `basic.cancel-ok`?
7. If a channel closes before the handler ACKs, what can the broker do with already-delivered messages?
8. Is the Java Client's `CancelCallback` the right callback to catch every client-initiated cancel?
9. How does `DefaultConsumer.handleCancel` differ from `handleCancelOk`?
10. Why should a consumer tag not serve as an event's idempotency key?
11. Does `basicGet` create a consumer tag like `basicConsume`?
12. Does `@RabbitListener(id="ordersListener")` set the AMQP consumer tag to `ordersListener`?
13. Which object does Spring manage via `RabbitListenerEndpointRegistry.getListenerContainer(id)`?
14. If a Spring container has `concurrency=4`, how many consumers can one listener endpoint typically create?
15. How do exclusive consumer, exclusive queue, and single active consumer differ?
16. Why is SAC better than manually naming a tag `leader` in certain scenarios?
17. When a queue is deleted, how does a consumer cancellation notification differ from a publisher confirm?
18. Does a quorum queue change the rules of `basicCancel(tag)` or the requirement to ACK delivery tags?
19. A producer keeps publishing while all consumers have cancelled: what can happen to the queue?
20. To prevent data loss and limit duplicate processing during a rolling shutdown, what steps must you control?

## 25. Pre-Production Operations Checklist

- [ ] Queue/bindings are declared consistently and consumers have `read` permission in the right vhost.
- [ ] Consumers are **long-lived** subscriptions, not opened/closed per message.
- [ ] Actual **consumer tags** returned at registration are stored/logged.
- [ ] **Consumer tag** is clearly separated from **delivery tag**, message ID, and correlation ID.
- [ ] Manual ACK or container ACK is used based on contract-compliant processing completion.
- [ ] Handlers implement idempotency for redelivery/retry scenarios.
- [ ] Prefetch/concurrency are tuned for load, message size, and downstream capacity.
- [ ] Client-initiated cancels do not trigger infinite resubscribe loops.
- [ ] **Broker-initiated cancels**, shutdown signals, connection recovery, and missing queues are handled.
- [ ] Graceful shutdown stops new subscriptions, drains in-flight work, ACKs/NACKs, and then closes channels.
- [ ] Shutdown timeout planning accounts for unacked deliveries and redelivery.
- [ ] Spring uses **container IDs** to start/stop, never managing via stale tags after reconnects.
- [ ] `ConsumerTagStrategy` generates sufficiently unique tags without embedding sensitive data.
- [ ] Auto-delete/exclusive queues are only used when short lifecycles are intended.
- [ ] Evaluated single active consumer, exclusive consumer, and queue type if only one active consumer is needed.
- [ ] Metrics exist for consumer count, ready/unacked, ACK/NACK, DLQ, consumer capacity, and shutdown duration.
- [ ] RabbitMQ accounts are secured with vhost permissions, TLS, and proper secrets management.
- [ ] Tested cancel and redelivery in an **isolated lab**, never on a production queue.

## 26. Conclusion

**`basic.consume` registers a subscription on a queue and returns a consumer tag.** The broker pushes multiple deliveries to the handler throughout the subscription lifecycle. **`basic.cancel` uses that consumer tag to stop receiving new deliveries** for that consumer.

Always keep these separate:

- **Queue name**: identifies where messages are stored.
- **Consumer tag**: identifies a subscription, used for cancellation/monitoring.
- **Delivery tag**: identifies a delivery on a channel, used for ACK/NACK.
- **Client cancel**: an intentional stop request, distinct from an unexpected broker cancel.
- **Cancelling a subscription**: does not auto-ACK/NACK in-flight messages, does not delete normal queues, and does not prove business work succeeded.

In the RabbitMQ Java Client, you manage `basicConsume`, `basicCancel`, callbacks, and channels directly. In Spring AMQP, `@RabbitListener` and listener containers perform the registration, while `RabbitListenerEndpointRegistry` manages the lifecycle by **listener ID**, not AMQP consumer tag. Regardless of framework, graceful shutdown, prefetch, consumer acknowledgements, recovery, idempotency, retry/DLX, and monitoring remain essential for operating asynchronous systems safely.

### References

- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Cancellation Notifications](https://www.rabbitmq.com/docs/consumer-cancel)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Single Active Consumer](https://www.rabbitmq.com/docs/consumers#single-active-consumer)
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html)
- [Spring AMQP — Consumer Tags](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/consumerTags.html)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)

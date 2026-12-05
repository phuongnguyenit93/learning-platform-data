# Thread Safety and Responsibility for Closing Directly Accessed Channels

In a Spring Boot application, you may call `RabbitTemplate.convertAndSend(...)` concurrently from many HTTP requests while `@RabbitListener` methods are processing dozens of messages. Behind these APIs are RabbitMQ **AMQP connections** and **channels**. Misunderstanding channel usage scope can cause erratic publish failures, ACKing the wrong delivery, resource leaks, or accidentally closing a channel managed by the framework.

Rule to remember from the very beginning:

> **A RabbitMQ `Channel` must not be shared for multiple threads to operate on concurrently.** Use Spring AMQP's lifecycle-managed abstractions for normal flows. When explicitly acquiring a channel, clearly identify who owns it and where it must be released.

This lesson belongs to the **Connections and Channels** chapter of the **SPRING_AMQP** module. You will use the context of an application sending messages with `RabbitTemplate`, receiving with `@RabbitListener`, and routing via exchanges/queues/bindings to understand safe channel management. The content also connects to publisher confirms, consumer acknowledgements, retries, dead-lettering, transactions, and asynchronous system observability.

After this lesson, you will be able to:

- Distinguish the lifetime and cost of a TCP connection vs. an AMQP channel.
- Explain why a singleton `RabbitTemplate` is normally thread-safe for concurrent calls whereas a single `com.rabbitmq.client.Channel` must not be shared across threads directly.
- Understand what `CachingConnectionFactory` does with `close()` and channel caching.
- Choose between `RabbitTemplate.execute(...)` and manually calling `ConnectionFactory.createConnection().createChannel(...)`.
- Know when you **must close** a channel you acquired yourself and when you **must not close** a channel managed by a listener container.
- Use consumer ACK/NACK with the right channel, delivery tag, and processing flow.
- Diagnose channel leaks, excessive channels, double-ACK errors, and connection disruptions.

## 1. How Do Connections and Channels Differ?

RabbitMQ normally uses a **TCP connection** to link the client to the broker. Inside one connection, the application can open many **AMQP channels**; a channel is the logical stream for sending AMQP commands, receiving deliveries, and performing operations such as publishing, acknowledging, and declaring topology.

```mermaid
flowchart LR
    subgraph APP["Spring Boot Application"]
        T["RabbitTemplate"]
        L1["@RabbitListener A"]
        L2["@RabbitListener B"]
        D["Low-level ChannelCallback"]
    end
    subgraph CONN["One TCP connection (illustrative)"]
        C1["Channel 1"]
        C2["Channel 2"]
        C3["Channel 3"]
        C4["Channel 4"]
    end
    T --> C1
    L1 --> C2
    L2 --> C3
    D --> C4
    CONN --> B["RabbitMQ broker"]
```

The diagram illustrates independent channels over a shared connection. Actual connection/channel counts depend on `ConnectionFactory`, listener container, publisher connection settings, and application load.

| Component | Scope | Characteristics |
|---|---|---|
| **TCP connection** | Physical/logical link between client and broker | Involves handshake, authentication, heartbeat; relatively expensive |
| **AMQP channel** | Numbered virtual channel inside a connection | Lighter than a connection, yet still consumes broker/client resources |
| **Spring `ConnectionFactory`** | Component supplying connections | Determines caching, timeouts, and creation/closure strategies |
| **`RabbitTemplate`** | Spring API for publishing and select messaging operations | Borrows/uses channels per template and connection factory mechanisms |
| **Listener container** | Component receiving deliveries for `@RabbitListener` | Owns consumer lifecycles and the channels used for receiving |

**A connection can serve as the transport for many channels.** Having many threads in an application does not mean each thread must create a new TCP connection. Opening a connection per message triggers repeated handshakes, heartbeats, and higher operational cost.

Conversely, a channel **is not an unconditionally thread-safe communication stream for arbitrary threads to use simultaneously**. Normally, each logical operation or each consumer should use its own channel coordinated by the library.

## 2. Why Should a RabbitMQ Channel Not Be Used Concurrently from Multiple Threads?

The RabbitMQ Java client's `com.rabbitmq.client.Channel` object was not designed as an API where multiple producer threads write arbitrarily without coordination. If two threads concurrently publish on the same channel, they can interleave AMQP frames improperly; confirm state, delivery tags, or ordered channel operations are also easily corrupted.

**Unsafe** example:

```java
import com.rabbitmq.client.Channel;

// Error illustration: the same channel is used by two threads to publish.
Channel sharedChannel = /* a channel obtained from a connection */;

Runnable publishA = () -> {
    try {
        sharedChannel.basicPublish(
                "orders.events", "order.created", null, "A".getBytes());
    } catch (Exception ex) {
        throw new RuntimeException(ex);
    }
};

Runnable publishB = () -> {
    try {
        sharedChannel.basicPublish(
                "orders.events", "order.created", null, "B".getBytes());
    } catch (Exception ex) {
        throw new RuntimeException(ex);
    }
};

// Running publishA and publishB concurrently on sharedChannel: avoid this design.
```

The code above is an **anti-pattern illustration**, not a complete runnable program. The problem is not the strings A or B, but two threads claiming concurrent access to one channel.

### 2.1. Common Misconceptions

- **Sharing a connection** and **sharing a channel** are two different choices. Connections are designed by the library to carry multiple channels; channels should not be operated on concurrently by producer threads.
- **Using a singleton `RabbitTemplate`** is not equivalent to directly using a singleton `Channel`. The template and connection factory manage allocating and returning channels per call.
- Wrapping every call in `synchronized(channel)` may prevent some concurrent writes, yet creates a bottleneck and still requires handling confirms, callbacks, transactions, and ownership. That is not a recommended pattern for Spring AMQP applications.
- A homegrown `ThreadLocal<Channel>` is not automatically safe either: thread pools reuse threads long-term, channels can stay held/unclosed, or be used after the broker closed them.
- A closed channel or channel-level exception makes subsequent operations on that channel fail; a channel cannot be treated as an indestructible resource.

### 2.2. When Multiple Threads Need to Publish

The standard choice is to **share a Spring-managed `RabbitTemplate` bean**, letting each call borrow a channel through the framework's supported mechanism:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.events",
                "order.created",
                orderId
        );
    }
}
```

Many requests or tasks can call `publishCreated(...)` on the same service/template. There is no need to create a new `RabbitTemplate` per request and no need to store a `Channel` in a field to "save overhead".

Safety of borrowing/returning channels **does not** automatically make all business logic thread-safe. Mutable fields in services, payload objects mutated across threads, custom callbacks, and event ordering still require proper design.

## 3. How Does Spring AMQP Manage Channels?

In standard Spring Boot setups, `spring-boot-starter-amqp` supplies `CachingConnectionFactory` for RabbitMQ. With the common channel caching mode, it uses a shared connection for normal channels and retains eligible channels for reuse.

Conceptual operation:

```mermaid
sequenceDiagram
    participant A as Application
    participant T as RabbitTemplate
    participant F as CachingConnectionFactory
    participant R as RabbitMQ
    A->>T: convertAndSend(...)
    T->>F: Borrow channel
    F-->>T: Channel for the operation
    T->>R: Publish via channel
    T->>F: Release channel
    Note over F: May place channel into cache<br/>for reuse
    T-->>A: Complete call
```

**Important point about `close()`:** when a channel is provided by a `CachingConnectionFactory`, calling `close()` on a channel proxy borrowed manually by the application usually means **returning the channel to Spring's management/cache mechanism**. It does not necessarily close the physical channel immediately on the broker. Whether the channel stays cached or closes depends on cache size, channel type, state, and factory configuration.

Accordingly:

- Do not omit `close()` just because "the channel is cached".
- Do not assume calling `close()` immediately reduces the broker's channel count by one.
- Do not manually close a channel that a higher-level API is still using.
- Do not hold onto a borrowed channel long-term just to avoid retrieving one from the cache.

### 3.1. Channel Cache Size and Concurrency

`channelCacheSize` normally controls how many idle channels are **retained** for reuse. Unless checkout-timeout limiting is enabled, it is not inherently a hard cap on concurrently active channels.

Illustrative configuration example:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: demo
    password: demo-local-only
    cache:
      channel:
        size: 20
        checkout-timeout: 2000
```

When checkout timeout is positive and `CachingConnectionFactory` operates under the corresponding mechanism, `channelCacheSize` also acts as a channel checkout limit; threads needing channels may wait and fail after timeout if none become free. Hence, do not scale publish threads or listeners unboundedly while keeping channel limits too low.

If requirements include multiple TCP connections, connection caching mode and connection strategy must be evaluated separately. Exact property names depend on Spring Boot/Spring AMQP versions; always verify active config and real metrics.

## 4. Who Owns the Channel and Who Must Close It?

A straightforward resource design principle is that **the party directly creating/borrowing a resource must ensure its release per the API contract**. However, in Spring AMQP, higher-level APIs can borrow on your behalf. Thus, objects of the same `Channel` type have different closing responsibilities depending on origin.

| How the Channel Was Obtained | Who Manages the Lifecycle? | Should the Handler/Callback Call `close()`? |
|---|---|---|
| Calling `RabbitTemplate.convertAndSend(...)` | `RabbitTemplate` / Spring infrastructure | **No:** application never holds the channel |
| `RabbitTemplate.execute(channel -> ...)` | `RabbitTemplate` borrows and releases when callback ends | **No:** use only inside the callback |
| `Channel` parameter injected into `@RabbitListener` | Listener container | **No:** do not close the container's active channel |
| `ConnectionFactory.createConnection()` then `connection.createChannel(false)` | Code that explicitly acquired the resources, unless contracted otherwise | **Yes:** close channel in `finally` and release connection per API |
| Manually using RabbitMQ Java client `com.rabbitmq.client.ConnectionFactory` | Self-managed code | **Yes:** close channel, then close connection when done |
| Long-lived consumer callback using raw Java client | Component that registered the consumer | **Yes**, but only after stopping the consumer and completing its lifecycle; do not close right after registering |

**Identification rule:** ask "Which API granted this channel?" before deciding to close it. A channel received in `@RabbitListener` and a channel explicitly created from a connection share the same Java type, yet **do not share the same ownership**.

## 5. Preferred Approach: RabbitTemplate.execute(ChannelCallback)

If you need a low-level AMQP operation lacking a suitable `RabbitTemplate`-level method, use `execute(...)` with a `ChannelCallback`. The template borrows a channel, invokes the callback, and releases the channel per its lifecycle when the callback finishes.

Example fetching ready message count of a queue via passive declare:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class QueueInspectionService {
    private final RabbitTemplate rabbitTemplate;

    public QueueInspectionService(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public int getReadyMessageCount(String queueName) {
        return rabbitTemplate.execute(
                channel -> channel.queueDeclarePassive(queueName)
                        .getMessageCount()
        );
    }
}
```

**Step-by-step meaning:**

1. Application code calls `rabbitTemplate.execute(...)`.
2. Spring AMQP selects a channel based on the connection factory and transaction context (if any).
3. The callback uses the channel to call `queueDeclarePassive(...)`.
4. The callback returns the result; the template releases the channel even if an exception occurs per its lifecycle mechanism.

You **do not call `channel.close()` inside the callback**. Doing so leaves the template still managing lifecycle after the callback, risking an unexpectedly closed channel or premature cache return.

### 5.1. What Not to Do Inside the Callback

Anti-pattern:

```java
// DO NOT DO THIS: retaining a channel the template only lent temporarily.
private com.rabbitmq.client.Channel leakedChannel;

public void unsafe(RabbitTemplate template) {
    template.execute(channel -> {
        leakedChannel = channel;
        return null;
    });

    // The channel may already have been returned to the pool/cache by the template.
    // Never continue operating on or closing leakedChannel here.
}
```

Similarly, do not use `execute(...)` to register a long-lived consumer with `basicConsume(...)` and exit the callback while expecting to keep the channel alive for the consumer. A temporary channel borrow contract is incompatible with a consumer that must own a channel across many deliveries.

If an operation genuinely needs to hold one channel across several related commands, use a Spring AMQP API designed for that scope, such as `RabbitTemplate.invoke(...)` when compatible with publisher confirms and library version. Never assume multiple independent `convertAndSend(...)` calls always run on the same channel.

### 5.2. Passive Declare Can Close the Channel When the Queue Does Not Exist

`queueDeclarePassive(queueName)` checks whether a queue exists without creating a new queue. RabbitMQ can return a channel-level exception and close the channel if the queue does not exist. In that case, Spring must discard the broken channel and the application must handle the exception; never cache a reference to that channel for reuse.

When you only need ready message counts, consider `AmqpAdmin.getQueueProperties(...)` or appropriate metrics/Management APIs. Passive declare is a good example for understanding channel scope, not the only way to inspect queues.

## 6. Manually Borrowing Channels from Spring ConnectionFactory: Must Release

When explicitly accessing connections and channels, you are responsible for closing the usage scope whether execution succeeds or throws an exception.

Example using Spring AMQP `ConnectionFactory`:

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.rabbit.connection.Connection;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.stereotype.Service;

@Service
public class DirectChannelInspectionService {
    private final ConnectionFactory connectionFactory;

    public DirectChannelInspectionService(ConnectionFactory connectionFactory) {
        this.connectionFactory = connectionFactory;
    }

    public int getReadyMessageCount(String queueName) throws Exception {
        Connection connection = connectionFactory.createConnection();
        try {
            Channel channel = connection.createChannel(false);
            try {
                return channel.queueDeclarePassive(queueName)
                        .getMessageCount();
            } finally {
                channel.close();
            }
        } finally {
            connection.close();
        }
    }
}
```

Here:

- `connectionFactory.createConnection()` returns `org.springframework.amqp.rabbit.connection.Connection`, **not** `com.rabbitmq.client.Connection`.
- `connection.createChannel(false)` obtains a channel not declared transactional at this step.
- `channel.close()` in `finally` releases the channel **your code directly acquired**.
- `connection.close()` in `finally` releases the connection per Spring Connection's contract; with `CachingConnectionFactory` in the common cache mode, this may not physically close the shared connection.

This example intentionally uses low-level APIs to teach ownership. In everyday application code, `RabbitTemplate.execute(...)` from section 5 is simpler because it avoids manually handling lifecycles and interacting with Spring's resource contexts.

**Exception note when closing:** `Channel.close()` can throw a checked exception. The `finally` pattern still ensures cleanup, though in production code decide how to log close failures without masking the primary operation's original exception, using clean resource-handling and logging structures.

### 6.1. Manually Creating Connections with RabbitMQ Java Client

If an application does not use Spring abstractions and creates `com.rabbitmq.client.Connection` directly via `com.rabbitmq.client.ConnectionFactory`, code must manage both connection and channel:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

ConnectionFactory factory = new ConnectionFactory();
factory.setHost("localhost");
factory.setUsername("demo");
factory.setPassword("demo-local-only");

Connection connection = factory.newConnection();
try {
    Channel channel = connection.createChannel();
    try {
        channel.queueDeclarePassive("orders.processing.q");
        // Operations on this thread/scope's own channel.
    } finally {
        channel.close();
    }
} finally {
    connection.close();
}
```

This snippet is for illustration inside a method declaring `throws Exception` or suitable exception handling; the credentials are strictly for a learning environment. In Spring Boot products, never create a raw connection per request when a Spring-managed `ConnectionFactory` already exists.

### 6.2. Closing a Channel Is Not Always a Physical Close

With the raw Java client, `channel.close()` closes that channel on the connection. With Spring's caching proxy, `close()` can return the channel to the cache for reuse. Thus, checking for leaks should rely on **open, active, and cached channel counts**, rather than assuming calling `close()` immediately drops total channels to 0.

**Common mistakes:** storing channels in static fields, skipping close on exception paths, or creating a channel inside each background task and forgetting to close it. Over long runs, channel/connection counts grow, the broker hits limits, and new operations begin failing.

## 7. Channels Received by @RabbitListener Belong to the Listener Container

In Spring AMQP, `@RabbitListener` can accept a `com.rabbitmq.client.Channel` parameter when manual ACK/NACK control is needed. That channel **is supplied by the framework for the delivery being processed**; the application does not own it as a self-opened resource.

Normal example letting the listener container manage ACKs:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderWorker {
    @RabbitListener(queues = "orders.processing.q")
    public void handle(String orderId) {
        processOrder(orderId);
    }

    private void processOrder(String orderId) {
        System.out.println("Processing " + orderId);
    }
}
```

With Spring's `AcknowledgeMode.AUTO` commonly used for listeners, the container sends ACK after the handler completes normally. If the handler throws an exception, the container's retry/requeue/reject policy determines the next step. This is **not** RabbitMQ broker auto-ack/no-ack.

Never call `channel.close()` in a handler to "clean up". Closing a container-owned channel can break the consumer, trigger redelivery of unacked messages, and force the listener container to recover the connection/channel.

### 7.1. Manual Acknowledgement: Using the Right Delivery Tag

When you genuinely need acknowledgment control, configure the listener in `MANUAL` mode and accept the channel as a listener parameter:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualAckOrderWorker {
    @RabbitListener(
            queues = "orders.processing.q",
            ackMode = "MANUAL")
    public void handle(Message message, Channel channel) throws IOException {
        long deliveryTag = message.getMessageProperties().getDeliveryTag();

        try {
            String orderId = new String(
                    message.getBody(), StandardCharsets.UTF_8);
            processOrder(orderId);
            channel.basicAck(deliveryTag, false);
        } catch (RuntimeException failure) {
            // requeue=false: dead-letters if queue has a matching DLX;
            // otherwise, the message may be dropped.
            channel.basicNack(deliveryTag, false, false);
        }
    }

    private void processOrder(String orderId) {
        System.out.println("Processed " + orderId);
    }
}
```

This example shows both success and business-error paths. In real apps, log the root cause, classify transient vs. permanent errors, and apply appropriate retry/DLQ strategies. If `basicAck`/`basicNack` throws `IOException`, the listener cannot conclude the broker received the ack; the message may be redelivered after channel/connection loss.

**Three mandatory rules:**

1. **Delivery tags are scoped to a channel**, not global message IDs. Taking a tag from one channel and ACKing on another causes protocol errors.
2. For each delivery, **never ACK/NACK twice**. Calling basicAck/basicReject with an invalid or duplicate tag can close the channel with `PRECONDITION_FAILED - unknown delivery tag`.
3. Use `multiple=false` to ACK/NACK **one specific delivery**, unless you thoroughly understand ordering and every unacknowledged delivery on that same channel.

### 7.2. Do Not Let Multiple Listeners Compete Over Closing Channels

When a listener container has concurrency greater than one, it may manage multiple consumers/channels. Each delivery is tied to the specific channel the container uses. You do not need to and must not:

- Store a channel from listener A in a singleton so listener B shares it.
- Close the channel at the end of a handler.
- Manually call `basicConsume(...)` on a channel currently used by a listener container.
- Use a delivery tag from listener A to ACK a different delivery on channel B.
- Allow background tasks to arbitrarily manipulate/close the channel while the container remains responsible for it.

Having multiple consumers on a queue means they compete for deliveries from that queue; it does **not** mean consumers share an application-controlled channel.

## 8. Asynchronous Processing and ACKing from Another Thread

A common requirement is receiving a message in a handler and handing slow work off to a thread pool:

```java
// Anti-pattern: avoid "fire and forget" without an ACK management mechanism.
@RabbitListener(queues = "orders.processing.q")
public void unsafe(String orderId) {
    executor.submit(() -> processOrder(orderId));
    // Handler already returned before the work actually finished.
}
```

If the listener is in `AUTO` mode, the container may ACK as soon as `unsafe(...)` returns normally, even though the background task has not finished. If the task fails later, the broker no longer has the delivery to retry as you expected.

### 8.1. Can You ACK from Another Thread?

The RabbitMQ Java client may permit acknowledging **a single delivery** from another thread under controlled conditions, yet the standout danger is **batch acknowledgement**:

- `basicAck(tag, true)` acknowledges all unacked deliveries up to that tag on **the same channel**. If tasks finish out of order and multiple threads issue range ACKs, you can double-ACK or ACK unfinished messages.
- If an ACK is sent on a channel already closed/replaced by the container, or the tag belonged to an old channel, acknowledgment fails.
- Sharing a channel across arbitrary operations remains a dangerous design even if single-message ACK from another thread works in some cases.

Safer approaches in Spring AMQP:

1. Process synchronously on the listener thread when processing time permits and let the container manage ACKs.
2. When genuine async processing is needed, use an **asynchronous return type supported by your Spring AMQP version** (such as `CompletableFuture` in supporting releases) and configure the listener per that mechanism's ACK contract.
3. If cross-thread manual ACK is unavoidable, strictly coordinate the exact channel, tag, lifecycle, and task outcome, always using `multiple=false` per delivery; test failover, timeouts, and redelivery thoroughly.

Never retain a channel reference across listener restarts or reconnects. A new channel has its own delivery tag space.

### 8.2. Consumer Concurrency Is Not Ad-Hoc Thread Pools

Raising listener container concurrency is the right mechanism when the goal is simply processing independent messages in parallel. Example with simple listener container:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 10
        acknowledge-mode: auto
```

Each consumer/container and its channel are managed by the framework. `prefetch` affects how many messages are delivered but unacked, so balance it against processing duration, payload size, and consumer count; setting concurrency/prefetch too high can overload the database.

If using the direct listener container, inspect properties under `spring.rabbitmq.listener.direct.*` rather than mechanically copying `simple.*` properties.

## 9. Hands-on Spring Boot Example: Multi-Threaded Publishing, Container-Managed ACK

The following lab demonstrates **a singleton RabbitTemplate serving multiple threads** without storing or closing channels manually.

### 9.1. Preparing the Broker

You can run RabbitMQ Management locally:

```bash
docker run -d --rm --name rabbitmq-channel-lab -p 5672:5672 -p 15672:15672 -e RABBITMQ_DEFAULT_USER=demo -e RABBITMQ_DEFAULT_PASS=demo-local-only rabbitmq:4-management
```

- AMQP: `localhost:5672`.
- Management UI: `http://localhost:15672`.
- Username/password: `demo` / `demo-local-only`.

Demo credentials are for a personal machine only. Production needs securely managed credentials, proper permissions, and TLS when required.

Add dependencies to Spring Boot:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
```

Configure `application.yml`:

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
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 10
        acknowledge-mode: auto
```

Publisher confirms/returns are configured so send verification can be extended; to inspect concrete outcomes, the application must still handle callbacks/futures per the chosen Spring AMQP mechanism.

### 9.2. Declaring Exchange, Queue, and Binding

Create `OrdersTopology.java`:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.processing.q";
    public static final String KEY = "order.created";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue processingQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding processingBinding(
            Queue processingQueue,
            DirectExchange ordersExchange) {
        return BindingBuilder.bind(processingQueue)
                .to(ordersExchange)
                .with(KEY);
    }
}
```

Spring Boot AMQP normally configures `RabbitAdmin` to declare topology beans on the broker when eligible. If a queue with this name already exists with conflicting attributes, the broker may reject redeclaration; use a dedicated queue name for the lab if needed.

### 9.3. Producer Using One Template

Create the publisher service:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrdersPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrdersPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId) {
        rabbitTemplate.convertAndSend(
                OrdersTopology.EXCHANGE,
                OrdersTopology.KEY,
                orderId
        );
    }
}
```

There is no `Channel` field and no `close()` because the template manages channels per operation scope.

To trigger concurrent publishes, create a demo endpoint:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ConcurrentPublishController {
    private final OrdersPublisher publisher;

    public ConcurrentPublishController(OrdersPublisher publisher) {
        this.publisher = publisher;
    }

    @PostMapping("/demo/publish-batch")
    public ResponseEntity<Void> publishBatch() {
        ExecutorService executor = Executors.newFixedThreadPool(4);
        try {
            List<CompletableFuture<Void>> tasks = new ArrayList<>();

            for (int i = 0; i < 40; i++) {
                final String orderId = "order-" + i;
                tasks.add(CompletableFuture.runAsync(
                        () -> publisher.publish(orderId),
                        executor
                ));
            }

            CompletableFuture.allOf(
                    tasks.toArray(new CompletableFuture[0])
            ).join();

            return ResponseEntity.accepted().build();
        } finally {
            executor.shutdown();
        }
    }
}
```

This is a small lab demonstrating one service/template called from multiple threads. In production, **do not create a new thread pool on every HTTP request** as in the example: use a Spring-managed executor with proper lifecycle, load limits, error tracking, and backpressure.

### 9.4. Consumer Letting Spring Manage Channels

Create the listener in a separate bean:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersWorker {
    @RabbitListener(queues = OrdersTopology.QUEUE)
    public void handle(String orderId) {
        System.out.printf(
                "[%s] order=%s%n",
                Thread.currentThread().getName(),
                orderId
        );
    }
}
```

Run the application, then call:

```bash
curl -X POST http://localhost:8080/demo/publish-batch
```

Expected: the listener prints `order-0` ... `order-39` across one or more consumer threads. Log order may differ from publish order due to concurrency, prefetch, and delivery distribution.

In the RabbitMQ Management UI, inspect the **Connections** and **Channels** pages. Channel count may be greater than one despite having a single `RabbitTemplate` singleton, because concurrent publish threads and listeners need separate channels. Once the batch ends, some channels may remain open due to caching; that is not automatically a leak.

**Lab limitation:** `CompletableFuture.allOf(...).join()` only waits for application-side `publish(...)` calls to finish. It **does not wait for consumers to finish processing** and does not wait for publisher confirms unless code handles confirmation outcomes. HTTP 202 is not an end-to-end guarantee.

## 10. How Does Closing the Wrong Channel Affect Confirms and Transactions?

A channel is not just a payload pipe. Many states are **channel-scoped**:

| Mechanism | What Depends on the Channel |
|---|---|
| Publisher confirms | Confirm state and publish sequence on the channel |
| Consumer delivery tags | Tags are numbered within the channel's scope |
| Consumer acknowledgement | ACK/NACK must reference a tag belonging to the delivering channel |
| Channel transactions | `txSelect/txCommit/txRollback` belong to the transaction on that channel |
| Consumer registration | Consumer is bound to the channel receiving deliveries |
| QoS/prefetch | Takes effect in AMQP scope as applied by broker/client |
| Channel errors | A protocol error can cause the broker to close that channel |

Thus, closing a channel manually before receiving confirm outcomes or before ACKing can strip the application of exact message state. On reconnect, a new channel **does not inherit** the old channel's delivery tags, transactions, or confirm sequence.

### 10.1. Publisher Confirms and Returns

For reliable producers, you typically need:

- Publisher confirm: broker returns publish acceptance status via the confirms mechanism.
- Publisher return when `mandatory` is enabled: detects messages that have no destination queue on the exchange per routing rules.
- Correlation ID/event ID: ties publish requests to responses and supports retries.
- Logic handling missing confirms: outcome may be indeterminate; resending can create duplicates.

When using `RabbitTemplate`, use Spring AMQP's confirm/return features instead of borrowing a raw channel, calling `confirmSelect()` manually, and sharing that channel across all threads. Never equate "no exception thrown" with "durably persisted and processed by consumers".

### 10.2. Channel Transactions Do Not Replace Database Transactions

A channel can participate in AMQP transactions, yet that transaction **does not automatically make RabbitMQ and the application database commit atomically together**.

Suppose Order Service saves an order and then publishes `order.created`. If the database commit succeeds but publishing fails, the message may never exist in the broker. When business data demands high reliability, use the **transactional outbox**: write the order and event record in the same database transaction; another process publishes the event with confirms and updates outbox status.

Channel policies/caching do not bridge the gap between database and broker. Consumers must still be idempotent because events can be replayed.

## 11. Retries, Dead-Lettering, and Channel Lifecycle Errors

When a listener throws an exception, the listener container can apply retries, NACK/requeue, or reject per configuration. If a channel closes abruptly before ACK, unacknowledged deliveries may be redelivered by the broker, even if business processing already completed.

This has two consequences:

1. **Never manually close a listener's channel to simulate retry.** That is a resource lifecycle bug and can disrupt other deliveries on the same channel.
2. **Consumers need idempotency.** Attach a stable `eventId` to messages, persist processed markers alongside database changes in an appropriate transaction, and use unique constraints to prevent double execution.

Example failure flow:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant C as Listener container
    participant DB as Database
    Q->>C: Deliver(event-42, tag=7)
    C->>DB: Commit business work
    Note over C,Q: Channel/connection lost before ACK
    Q-->>C: Redeliver(event-42) after recovery
    C->>DB: Check eventId, skip duplicate execution
    C-->>Q: ACK on channel receiving new delivery
```

When a message fails permanently, configure DLX/DLQ and bounded retries for investigation. With `basicNack(tag, false, false)`, if the queue has a matching dead-letter configuration, the message routes to the DLX; otherwise it may be discarded. Never treat closing a channel as a substitute for proper dead-lettering.

## 12. How to Observe and Detect Channel Leaks

RabbitMQ Management UI displays open connections/channels, consumer status, queues, deliver/ACK rates, and other statistics. Every open channel consumes resources, though a steady number of cached open channels is normal.

### 12.1. Metrics to Monitor

| Signal | What to Infer |
|---|---|
| Connections count | Is TCP connection count climbing continuously, or is there a reconnect storm? |
| Channels count | Are channels growing unboundedly with request/task count? |
| Consumer count | Are there duplicate consumers or consumers restarting constantly? |
| Unacknowledged messages | Are delivered messages held too long or are listeners stalled? |
| Channel-level exceptions | Any `unknown delivery tag`, mismatched queue declarations, or channel closed errors? |
| Publisher confirm latency/timeouts | Is the producer stalled or is the broker having issues? |
| Queue ready/deliver/ACK rate | Is the problem routing, slow consumers, or backlog? |
| Retry/redelivery/DLQ depth | Are messages being reprocessed or are business failures rising? |

With `CachingConnectionFactory`, you can use application-layer cache info and metrics where supported by the library version. RabbitMQ metrics/Management UI show actual channels on the broker; comparing both sides distinguishes **cached idle channels** from **channels held permanently by tasks**.

### 12.2. Common Leak Symptoms

- Code calls `connection.createChannel(false)` and misses `close()` when an exception occurs.
- Registering a consumer on a raw channel without managing its lifecycle.
- Storing channels in singletons or `ThreadLocal` inside thread pools without cleanup.
- Creating a new connection/channel per message instead of reusing template/factory.
- Closing a container-owned channel, causing constant restarts and rising redelivery errors.
- Setting a bounded `channelCheckoutTimeout` while concurrency exceeds channel capacity; many tasks wait or time out.

**Investigation path:** read app stack traces and broker logs → check Connections/Channels in Management UI → locate the code path creating channels → check resource release branches → review cache/concurrency settings and publisher/consumer state. Never raise `channelCacheSize` indefinitely to mask a leak.

## 13. Decision Table: Which API for Which Scenario?

| Scenario | Right Choice | Who Closes the Channel? |
|---|---|---|
| Sending a message by exchange/routing key | `RabbitTemplate.convertAndSend(...)` | Spring |
| Concurrent sends from many HTTP requests | Singleton `RabbitTemplate`, concurrency capped at app layer | Spring |
| Receiving and processing messages | `@RabbitListener` with listener container | Spring |
| Manual ACK inside a listener | Accept `Channel` parameter + message tag | Listener container |
| One short low-level AMQP command | `RabbitTemplate.execute(channel -> ...)` | Spring / template |
| Multiple commands on one channel within a supported scope | Scoped API such as `RabbitTemplate.invoke(...)` when appropriate | Spring / template |
| Code manually calling `createConnection().createChannel(...)` | Explicit `try/finally` scope | Application code |
| Using raw RabbitMQ Java client without Spring | Manage `Connection` and `Channel` directly | Application code |
| Running a long-lived consumer with native client | Design dedicated consumer/channel/connection lifecycle | Raw consumer owner |

There is no rule saying "whenever you see a `Channel`, call `close()`". The central question is always **who supplied that channel and which scope owns it**.

## 14. Hands-on Exercises

### Exercise 1 — Classifying Closing Responsibility

Given four cases:

1. `RabbitTemplate.execute(channel -> ...)` callback.
2. `@RabbitListener(..., ackMode = "MANUAL")` handler receiving `Channel`.
3. A service manually calling `connectionFactory.createConnection().createChannel(false)`.
4. A component manually calling `com.rabbitmq.client.ConnectionFactory.newConnection().createChannel()`.

Who must close the channel? Must the connection be closed? In `CachingConnectionFactory`, is `close()` always equivalent to a physical close?

### Exercise 2 — Multithreading Anti-Pattern

A singleton bean stores `Channel channel` and calls `channel.basicPublish(...)` from 20 concurrent requests. Explain what problems can occur. Rewrite it with `RabbitTemplate` and list what needs configuration if you want publisher confirm results.

### Exercise 3 — Finding the ACK Bug

A consumer receives delivery tag `12` on channel A, then a background thread calls `basicAck(12, true)` on channel B. What is wrong? If the background thread uses channel A instead while multiple tasks finish out of order, what is the risk of `multiple=true`?

### Exercise 4 — Verifying Caching

Run the section 9 lab and observe Connections/Channels before and after concurrent publishing. Explain why some channels remain open after the batch finishes. Try altering cache settings in the lab environment and watch peak channels, wait time, or timeouts if any.

### Exercise 5 — Consequences of Closing a Listener's Channel

In an isolated test environment, describe what can happen if a handler calls `channel.close()` before ACKing. Why might the message be redelivered and why is this not a reliable retry mechanism?

### Exercise 6 — Transactions and Idempotency

A producer committed an order to the database yet has not received the publisher confirm. A consumer received the order event, saved data, yet lost its channel before ACKing. What is uncertain on each side? Design an outbox + event ID + processed-events table to mitigate message loss and duplicate processing.

### Exercise 7 — Distinguishing Leaks from Caching

Scaling up a system handling 30 requests/second; the broker shows a steady 15 channels after high load. Is this a leak? If channel count climbs steadily to thousands and only drops when restarting the app, which code paths should you inspect?

## 15. Core Takeaways

- **Connection** is the link to RabbitMQ, capable of serving many **channels**; channels are lighter, not free.
- **Never share a `com.rabbitmq.client.Channel` for arbitrary multi-threaded publishing.** Use a Spring-managed `RabbitTemplate` for concurrent calls.
- **`CachingConnectionFactory` manages channel reuse.** Channels manually borrowed by application code still need `close()` to return them to management; closing a proxy does not necessarily close the physical channel on the broker.
- **`RabbitTemplate.execute(...)` owns channel lifecycle within the callback; `@RabbitListener` receives a channel owned by the listener container.** Never close or retain references to framework-provided channels.
- **When explicitly creating channels**, use `try/finally` or equivalent resource management to close the channel and release the connection per API contract.
- **ACK/NACK using delivery tags on the right channel.** Be cautious with `multiple=true`, cross-thread processing, reconnects, and channel close errors.
- **Channel safety alone is not enough for a reliable system.** You also need publisher confirms/returns, consumer ACKs, retries/DLQs, idempotency, transactional outbox, and metrics.

When channel ownership boundaries are kept crystal clear, a Spring AMQP application can handle many concurrent send/receive flows without leaking resources or corrupting AMQP state, forming a solid foundation for reliable asynchronous processing.

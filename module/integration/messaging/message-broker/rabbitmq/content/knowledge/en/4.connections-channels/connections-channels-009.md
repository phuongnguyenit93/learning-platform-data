# Reusing Connections and Splitting Channels Across Execution Threads

**Chapter:** Connections and Channels  
**Module:** RabbitMQ — designing asynchronous messaging systems with exchanges, queues, bindings, and routing; publishing/consuming with Java/Spring AMQP and reliability mechanisms such as publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load control, security, and cluster operations.

In an application sending thousands of messages per second, opening a new TCP connection for every message wastes handshake, authentication, TLS, and resource capacity on both client and broker. Yet using **a single channel across all threads** is also dangerous: the RabbitMQ Java client does not guarantee thread-safety for all concurrent channel operations, and mixing publisher confirms with consumer acknowledgements complicates tracking outcomes.

The pragmatic approach is to **reuse long-lived connections, allocate channels per execution thread/worker, and explicitly manage each channel's lifecycle**. This lesson explains when to share a single connection, when to split connections, how to structure the Java client and Spring AMQP, and how to test and tune under load.

> **Technical scope:** direct examples use RabbitMQ **AMQP 0-9-1** and Java client `com.rabbitmq:amqp-client`. The AMQP 0-9-1 `Channel` concept differs from AMQP 1.0 `Session/Link` and Stream APIs.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the difference between a **Connection** (TCP link to the broker) and a **Channel** (logical communication session multiplexed over a connection).
- Determine appropriate connection/channel lifecycles for publishers, consumers, topology managers, and parallel workers.
- Distinguish **sharing a connection** from **sharing a channel**, especially with multiple Java threads.
- Understand why publisher confirms and delivery acknowledgements must be handled within the scope of their respective channels.
- Write a Java example with one shared connection and dedicated channels per publisher worker and consumer.
- Use Spring AMQP's `CachingConnectionFactory`, `RabbitTemplate`, and `@RabbitListener` as intended.
- Recognize `max_channels_per_connection` limits, channel churn/leaks, connection flow control, and how to observe them on the broker.
- Decide when to separate connections to isolate producers and consumers, or when to bound channel/worker counts.

## 2. Connections and Channels Have Different Roles

### 2.1. A Connection Is a TCP Connection

When the Java client calls `ConnectionFactory.newConnection()`, the application establishes a network connection to RabbitMQ, negotiates protocol parameters, authenticates, and optionally performs a TLS handshake. The connection maintains host/node, vhost, user, heartbeat, connection state, and the physical transport channel.

Per [RabbitMQ Connections](https://www.rabbitmq.com/docs/connections), the protocol is optimized for **long-lived connections**. Do not create a connection per HTTP request, per message, or per consumer callback.

### 2.2. A Channel Is a Logical Stream Inside a Connection

After opening a connection, the application calls `connection.createChannel()` to obtain an AMQP 0-9-1 channel. On a channel, you can:

- Declare exchanges, queues, and bindings.
- Publish messages and enable publisher confirms.
- Register consumers and receive deliveries.
- Send consumer ack/nack/reject.
- Set `basicQos` to limit unacked deliveries.

Multiple channels are **multiplexed** over the same TCP connection, so creating a channel is generally lighter than creating a connection. Even so, channels are not free: each channel consumes broker resources and counts toward the total open limit.

```mermaid
flowchart TB
    APP["Java Application"]
    APP --> CF["ConnectionFactory: host, TLS, credentials config"]
    CF --> C["Connection: 1 TCP socket / heartbeat"]
    subgraph CH["Channels on the same connection"]
      P1["Channel 1: Publisher worker A"]
      P2["Channel 2: Publisher worker B"]
      R1["Channel 3: Consumer worker A"]
      R2["Channel 4: Consumer worker B"]
    end
    C --> P1
    C --> P2
    C --> R1
    C --> R2
    P1 --> X["RabbitMQ broker"]
    P2 --> X
    X --> R1
    X --> R2
```

In the diagram, four channels share one socket. Operations remain scoped per channel—such as delivery tags, confirm sequences, and protocol errors—while **sharing the lifecycle and transport capacity of a single connection**.

### 2.3. Comparing the Two Resource Levels

| Criterion | Connection | Channel |
|---|---|---|
| Nature | TCP connection to a RabbitMQ node | Logical AMQP stream over a connection |
| Creation cost | Higher: network, auth, TLS/heartbeat | Lower, yet still involves protocol exchange and broker resources |
| Purpose | Maintain communication with the broker | Execute publish, consume, topology declarations, ack |
| Sharing level | Safe to share across application threads | **Avoid concurrent use from multiple threads** |
| On failure | Connection loss affects **every** channel on it | Many protocol errors close **only the offending channel** |
| On close | All child channels become unusable | Connection can keep other channels active |
| Limits | Connection limits, sockets, file descriptors, node resources | `max_channels_per_connection` and node channel resources |
| Isolation | Connections can be split by publisher/consumer or workload | Channels can be split by worker/role while sharing one socket |

Example: a publisher sending to a nonexistent exchange may receive `404 NOT_FOUND` and have its channel closed. The connection can stay open, so another consumer's channel does not necessarily close. Conversely, when the TCP connection drops, all channels on it are lost and the client must recover.

## 3. Why Reuse Connections?

Suppose every request to an Order API must publish an `OrderCreated` event.

**Unsuitable design:**

```java
public void publishOneMessage(ConnectionFactory factory, byte[] body)
        throws Exception {
    try (Connection connection = factory.newConnection();
         Channel channel = connection.createChannel()) {
        channel.basicPublish(
                "orders.events", "order.created", null, body);
    }
}
```

If this method runs for every order, the application constantly opens and closes TCP connections. As order volume grows, handshake, heartbeat, socket resource, and connection churn log costs spike sharply. Closing the connection immediately after sending without checking publisher confirms also leaves the app with no reliable proof that the broker accepted the message.

**Better design:**

1. At application startup, create a long-lived connection for the appropriate workload group.
2. Create a channel per **long-lived worker** or check out channels from a managed cache/pool.
3. Send multiple messages over the worker-owned channel; track publisher confirms on that channel.
4. Create dedicated channels for long-lived consumers.
5. During graceful shutdown, stop accepting new tasks, finish in-flight processing and await required confirms, then close channels and connections.

```mermaid
sequenceDiagram
    participant APP as Application
    participant C as Connection
    participant P as Publisher channel
    participant R as Consumer channel
    participant B as RabbitMQ

    APP->>B: Open TCP/TLS, authenticate
    B-->>APP: Connection established
    APP->>C: Reuse connection
    C->>P: Open publisher channel
    C->>R: Open consumer channel
    loop Multiple tasks
        P->>B: basicPublish(...)
        B-->>P: Publisher confirm
        B->>R: basicDeliver(...)
        R-->>B: basicAck(...)
    end
    APP->>P: Finish tasks and close
    APP->>R: Cancel consumer and close
    APP->>C: Close connection
```

Reusing connections also simplifies tracking connection names, heartbeats, recovery state, and connection limits from one place. That does not mean **fewer connections are always better in every case**: if producers can hit flow control or the system requires workload isolation, splitting connections can be sensible (Section 6).

## 4. Most Important Rule: Do Not Share Channels Concurrently Across Threads

According to the [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide), a `Connection` can be used by multiple threads to create channels, but **you should not let multiple threads concurrently use the same `Channel`**.

### 4.1. Risks When Multiple Publishers Share One Channel

A single AMQP 0-9-1 publish consists of multiple frames (method, content header, and body). If multiple threads call `basicPublish` concurrently on the same channel, frames can interleave out of order, triggering a protocol exception and causing the broker to close the connection. Even if publishing is synchronized, publishers would still have to coordinate confirm/sequence mapping on the same channel—unnecessary complexity.

**Anti-pattern:**

```java
// DO NOT use this way: multiple threads publishing concurrently via one Channel.
Channel sharedChannel = connection.createChannel();
ExecutorService pool = Executors.newFixedThreadPool(8);

for (int i = 0; i < 8; i++) {
    pool.submit(() ->
            sharedChannel.basicPublish("orders.events",
                    "order.created", null, "{}".getBytes()));
}
```

Beyond contention, the snippet omits resource closing, checked exception handling, and publisher confirms; it deliberately illustrates a **broken pattern**, not a complete runnable program.

**Safe approach:** give each active publisher worker its own channel, or let `RabbitTemplate` and its connection factory/cache allocate channels per invocation. A channel can change ownership by design as long as concurrent access is prevented; the easiest pattern to reason about is binding a channel to a long-lived worker.

### 4.2. Consumers Should Not Arbitrarily Share Channels Either

One channel can register multiple consumers, but callbacks on the same channel share dispatching and ordering constraints. With slow consumer processing, sharing channels also reduces observability. For parallel consumers, **one dedicated channel per independently processing consumer** is easier to manage.

Suppose a consumer receives `deliveryTag = 42` on channel A. That delivery tag is valid **only on channel A**. Calling:

```java
channelB.basicAck(42L, false);
```

will not acknowledge the delivery on A; the broker can return `PRECONDITION_FAILED - unknown delivery tag` and close channel B. When offloading work to another thread, keep track of the receiving channel to send the ack.

### 4.3. Caution with `multiple=true` and Multi-Threaded Callbacks

`channel.basicAck(tag, true)` acks **all unacked deliveries with tags up to and including `tag` on the same channel**. If you dispatch multiple deliveries from one channel to independent worker threads, a thread finishing later might not hold the highest tag in a safe order; acking with `multiple=true` could prematurely confirm unfinished messages or cause duplicate acks.

For multi-threaded consumer processing, safer patterns are:

- Consumer channels bound to deterministic coordinator/worker threads.
- Only acking via **the exact channel** that received the delivery.
- When acking from another worker, using `multiple=false` and designing clear ordering, channel lifecycle, and error handling.
- Never sharing channels across publisher threads or passing a channel around as a global variable for arbitrary handlers to invoke.

Corresponding code for a single delivery:

```java
long tag = delivery.getEnvelope().getDeliveryTag();

try {
    processIdempotently(delivery.getBody());  // application-implemented logic
    receivingChannel.basicAck(tag, false);   // ack only this delivery
} catch (BusinessException error) {
    receivingChannel.basicNack(tag, false, false);
    // If the queue has a DLX, the message may be dead-lettered per config.
}
```

This is an **illustration**, not a full handler: retry/DLQ policies, transient errors, and `basicAck`/`basicNack` failures must be designed explicitly. `nack(requeue=false)` on a queue without a matching DLX can drop the message.

## 5. Splitting Channels Across Execution Threads

Here "execution thread" covers Java workers, queue consumers, publisher pipelines, or topology management components. It does not necessarily map 1:1 to an HTTP request.

| Execution Flow | Who Owns the Channel? | Recommended Lifecycle | Why Split? |
|---|---|---|---|
| Publisher worker A | Worker A or channel borrowed from pool | Long-lived/per work session, then returned to pool | Avoids concurrent publishes on worker B's channel |
| Publisher worker B | Worker B | Same | Independent confirm sequences and operations for B |
| Order consumer | Consumer/listener container A | Follows consumer lifecycle | Ack right delivery tags and isolate backpressure |
| Email consumer | Consumer/listener container B | Follows consumer lifecycle | Slow emails do not directly stall order callbacks |
| Topology/admin declaration | Setup component or managed temp channel | At declaration; can close when done | Declaration errors should not kill long-lived consumer channels |
| One-off maintenance task | Dedicated channel, properly closed | Short-lived per operation | Avoids interfering with active production channels |

### 5.1. When to Use One Channel per Worker vs. a Pool?

**One channel per long-lived worker** is straightforward when the worker count is fixed or modest. For example, 4 continuous publisher threads and 6 active consumers: roughly 10 active channels, distributed across suitable connections. This is a **layout example**, not a universal performance benchmark.

A **channel pool/cache** works well when many short requests need to publish without keeping a channel for the entire request lifecycle. Threads borrow a channel, perform the operation, and return it. The strict requirement is that **one channel must never be lent to two callers simultaneously**. Channels must be returned even if a callback throws.

**Avoid opening and closing a channel per message** when reuse is possible; creating a channel still incurs resource allocation and a round trip.

### 5.2. More Channels Do Not Automatically Mean More Workers or Speed

Creating 100 channels does not automatically make an application 10x faster. Throughput depends on actual consumer count, business logic speed, prefetch, CPU, databases, network limits, broker flow control, and topology. Too many idle channels simply add management overhead.

### 5.3. Prefetch and Bounding In-Flight Messages

When consumers use manual acknowledgement, `basicQos(n)` caps the number of unacked deliveries pushed by the broker within its scope. RabbitMQ typically applies prefetch **per consumer** in AMQP 0-9-1 per RabbitMQ semantics, so understand exact configuration when placing multiple consumers on one channel.

Example:

```java
Channel consumerChannel = connection.createChannel();
consumerChannel.basicQos(10); // Limit deliveries awaiting ack.
consumerChannel.basicConsume("orders.work", false, callback, cancelCallback);
```

With 4 consumers at prefetch 10, unacked deliveries max out around **40** for that group absent other limits, which does not mean 40 messages run concurrently on CPU. Factor in processing power and downstream capacity before raising concurrency/prefetch.

## 6. Choosing Connection Count: Share by Default or Split Publisher/Consumer?

RabbitMQ supports many channels on one connection; small apps can start with **one long-lived connection**. However, all channels on that connection share the TCP socket, heartbeat, and connection state.

### 6.1. Pattern A — One Connection, Multiple Channels

```mermaid
flowchart LR
    subgraph APP["Simple Application"]
        CP["Publisher channel"]
        CC["Consumer channel"]
        CA["Admin channel"]
    end
    CP --> CN["1 TCP connection"]
    CC --> CN
    CA --> CN
    CN <--> R["RabbitMQ node"]
```

Pros: fewer sockets, simpler lifecycle management, suited for labs or light/steady workloads.

Limitations: connection loss forces both producers and consumers on it to recover; flow control triggered by publishers can impact other operations sharing the same connection.

### 6.2. Pattern B — Separate Connections for Publisher and Consumer

```mermaid
flowchart LR
    subgraph APP["Medium / Loaded Application"]
        P1["Publisher channel A"]
        P2["Publisher channel B"]
        C1["Consumer channel A"]
        C2["Consumer channel B"]
    end
    P1 --> PC["Publisher connection"]
    P2 --> PC
    C1 --> CC["Consumer connection"]
    C2 --> CC
    PC --> R["RabbitMQ broker/cluster"]
    CC --> R
```

Per [RabbitMQ Connections — Flow Control](https://www.rabbitmq.com/docs/connections), when publishers drive high load, the broker can apply flow control to the sending connection. Separating publisher and consumer connections reduces the risk of publishing backpressure interfering with receiving/acking on the consumer connection.

Pros: isolates traffic sources, simplifies observability and naming, permits separate recovery/circuit-breaker settings, and mitigates cross-impact from flow control.

Trade-off: more sockets, TLS sessions, file descriptors, memory, and callback threads. Do not open thousands of connections just chasing throughput when the real bottleneck is the database or queue.

### 6.3. Pattern C — Multiple Connection Groups for Specialized Workloads

Large systems may split connections for bulk publishers, transactional/strict-confirm publishers, low-latency consumers, and batch consumers. Do this only with **operational evidence** such as flow control, confirm latency, ack latency, resource limits, or isolation requirements.

Do not arbitrarily combine traffic with differing SLAs and access permissions. When separate credentials/vhosts are needed, use connections configured with the matching credentials/vhost, since each connection binds to one vhost.

**Decision rule:**

1. Start with long-lived connections and dedicated channels per execution flow.
2. Measure channel counts, channel open/close rates, publisher confirm latency, consumer lag, `unacked`, and flow control state.
3. Split publisher/consumer connections if contention appears or send/receive isolation is needed; tune concurrency and caching from measurements.
4. Keep connection/channel counts sufficient yet bounded; extra channels never fix under-provisioned consumers.

## 7. Complete Java Example: One Connection, Dedicated Channels per Publisher Worker

This example spawns **two publisher workers**, each using one channel for a batch of **three messages**, plus a consumer receiving on its own channel. A total of six messages are sent and received over one TCP connection.

### 7.1. Quick Lab Setup

Requires a compatible JDK, the `com.rabbitmq:amqp-client` dependency, and RabbitMQ AMQP 0-9-1 running at `localhost:5672`. If you do not have a lab broker yet, you can start **a dedicated RabbitMQ container for this lesson**:

```shell
docker run -d --name rabbitmq-channels-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=labuser -e RABBITMQ_DEFAULT_PASS=labpass rabbitmq:4.4.1-management
```

Ports may need adjustment if another broker already occupies them; update client host ports accordingly. The credentials above are strictly for isolated labs, never real environments. The official Docker image includes Erlang; selecting and verifying compatible RabbitMQ/Erlang versions is covered in the lab environment setup lesson.

Maven dependency for plain Java (e.g., a 5.x Java client version at the time of writing):

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

### 7.2. Demo Program

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class ChannelsPerWorkerLab {
    private static final String QUEUE = "lab.channels.work";
    private static final int PUBLISHERS = 2;
    private static final int MESSAGES_PER_PUBLISHER = 3;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(
                System.getenv().getOrDefault("RABBITMQ_USER", "labuser"));
        factory.setPassword(
                System.getenv().getOrDefault("RABBITMQ_PASSWORD", "labpass"));

        // One shared TCP connection, named for visibility in Management UI.
        try (Connection connection = factory.newConnection("lab-channels-app");
             Channel consumerChannel = connection.createChannel()) {

            consumerChannel.queueDeclare(QUEUE, true, false, false, null);
            consumerChannel.basicQos(10);

            CountDownLatch received =
                    new CountDownLatch(PUBLISHERS * MESSAGES_PER_PUBLISHER);

            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                String text = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);
                System.out.println("Received: " + text);

                // Callback uses the exact channel that received the message.
                consumerChannel.basicAck(
                        delivery.getEnvelope().getDeliveryTag(), false);
                received.countDown();
            };

            // autoAck=false: consumer acknowledges after processing.
            consumerChannel.basicConsume(
                    QUEUE, false, onDelivery, consumerTag -> { });

            ExecutorService workers =
                    Executors.newFixedThreadPool(PUBLISHERS);
            try {
                List<Future<?>> jobs = new ArrayList<>();

                for (int workerId = 1; workerId <= PUBLISHERS; workerId++) {
                    final int id = workerId;

                    jobs.add(workers.submit(() -> {
                        // This channel is used solely by the current worker.
                        try (Channel publisherChannel =
                                     connection.createChannel()) {

                            publisherChannel.confirmSelect();

                            for (int n = 1; n <= MESSAGES_PER_PUBLISHER; n++) {
                                String text = "worker-" + id + "/task-" + n;
                                publisherChannel.basicPublish(
                                        "", QUEUE,
                                        MessageProperties.PERSISTENT_TEXT_PLAIN,
                                        text.getBytes(StandardCharsets.UTF_8));
                            }

                            // Each worker tracks confirms on its own channel.
                            publisherChannel.waitForConfirmsOrDie(5000);
                        } catch (Exception error) {
                            throw new IllegalStateException(
                                    "Publish worker " + id + " failed", error);
                        }
                    }));
                }

                // Propagate publisher errors back to main thread.
                for (Future<?> job : jobs) {
                    job.get(10, TimeUnit.SECONDS);
                }

                if (!received.await(15, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "Consumer did not receive all 6 messages within 15 seconds");
                }
                System.out.println("DONE: published and acknowledged 6");
            } finally {
                workers.shutdown();
            }
        }
    }
}
```

Expected output is six lines of `Received: worker-X/task-Y` (order may vary) followed by:

```text
DONE: published and acknowledged 6
```

**Why is this design safer than sharing one channel?**

- `connection` is created **once** and shared across the entire lab.
- Each publisher task opens **one channel for the entire batch of three messages**, not one per message; no two threads publish on the same channel.
- Publisher confirms are enabled and awaited **on the exact channel** that published. Confirm does not mean the consumer finished processing.
- The consumer receives on its own channel; the callback calls `basicAck(tag, false)` on that same receiving channel.
- `CountDownLatch` only facilitates the lesson check; in real apps, consumer lifecycles persist until application shutdown.
- The snippet omits retry, dead-letter, idempotency, and callback error handling; it is not yet a complete production template.

**Note:** the example uses a fast consumer that simply prints logs. When replacing it with real DB/HTTP work, wrap processing errors, ack only after required business updates commit, and plan for poison messages. If the consumer callback throws an exception, the latch will not count down and the lab will time out—an explicit failure signal to inspect.

### 7.3. What If There Are 20 Publisher Workers?

With a 20-worker pool, the same layout can open roughly 20 concurrent publisher channels plus consumer/admin channels. If tasks only send small batches and exit, use a pool/cache to reuse channels across tasks. If workers continuously emit events, keeping long-lived channels can be more efficient.

You do not necessarily need 20 TCP connections. Measure channel churn and publisher confirm latency before changing the model.

## 8. Spring AMQP: Letting the Framework Manage Connections and Channels

In Spring Boot, applications typically use `RabbitTemplate` to publish and `@RabbitListener` to consume. Spring AMQP uses a `ConnectionFactory`, usually `CachingConnectionFactory`, to manage connections and cache channels. This lets concurrent requests share a single `RabbitTemplate` bean without holding a global `Channel` yourself.

### 8.1. How Does `CachingConnectionFactory` Work?

Per [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html):

- The default `CacheMode.CHANNEL` shares one connection and manages a channel cache.
- Channels are checked out by the framework for operations and returned to the cache; listener containers retain channels for the consumer lifecycle.
- `channelCacheSize` by default sets **the number of idle channels cached**, not a **hard limit on active channels in use**.
- If `channelCheckoutTimeout` is configured greater than 0, the limit/wait behavior for available channels changes; review carefully before setting thresholds.
- With `CacheMode.CONNECTION`, the framework can cache multiple connections; connection counts and limits must be planned explicitly.

Hence, seeing `channelCacheSize=25` **does not mean the broker can never have more than 25 channels**. An application running 40 concurrent tasks can still open more than 25 active channels unless bounded via a supported mechanism.

### 8.2. Configuring a Spring Boot Application

Example `application.yml` for a Spring Rabbit/AMQP 0.9.1 lab:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Password supplied from SPRING_RABBITMQ_PASSWORD environment variable
    cache:
      channel:
        size: 25
    listener:
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 10
        acknowledge-mode: auto
```

In this example, the password is not stored in source code; set `SPRING_RABBITMQ_PASSWORD` to match the lab account before running. Spring Boot maps that environment variable to `spring.rabbitmq.password`.

**Meaning:**

- `listener.simple.concurrency=2`: starts with two concurrent consumers in `SimpleRabbitListenerContainerFactory` when properly configured.
- `max-concurrency=4`: can scale up to four consumers per listener container rules; does not default to always running four.
- `prefetch=10`: limits unacked deliveries pushed by the broker before consumer completion, per container scope.
- `acknowledge-mode=auto`: **Spring container acks after the listener finishes successfully**. This is **not** broker `autoAck=true`; if the listener throws, reject/requeue/dead-letter behavior depends on container settings.

Choose the right starter for your Spring Boot version. For Spring Boot 3.x it is typically `spring-boot-starter-amqp`; for Spring Boot 4.2 with RabbitMQ AMQP 0.9.1, use `spring-boot-starter-rabbitmq` per version docs. Do not swap an AMQP 0.9.1 starter for an AMQP 1.0 starter just because both contain "AMQP."

### 8.3. Sending and Receiving with Spring

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;

@Configuration
class WorkQueueConfiguration {
    @Bean
    Queue workQueue() {
        return QueueBuilder.durable("lab.channels.work").build();
    }
}

@Service
class WorkPublisher {
    private final RabbitTemplate template;

    WorkPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String payload) {
        template.convertAndSend("", "lab.channels.work", payload);
    }
}

@Component
class WorkConsumer {
    @RabbitListener(queues = "lab.channels.work")
    public void receive(String payload) {
        // Return only after business processing succeeds.
        System.out.println("Spring received: " + payload);
    }
}
```

If two HTTP requests concurrently call `WorkPublisher.publish(...)`, `RabbitTemplate` uses channels allocated/managed by the factory for each call; the application should never create a `static Channel` shared across requests. On the consumer side, the listener container manages consumers and channels, letting developers focus on business logic and concurrency/prefetch settings.

In production, if you need to know whether the broker accepted a publish and routed it to a queue, configure **correlated publisher confirms** and **publisher returns**, rather than inferring success merely because `convertAndSend(...)` did not throw.

### 8.4. Should You Create a `CachingConnectionFactory` per Thread?

Usually **no**. One factory with managed caching handles connection sharing and channel allocation. Creating a factory/connection per request or per thread wastes resources and defeats reuse.

When needing to separate publisher connections from consumer connections, Spring AMQP supports a dedicated publisher connection factory model; configure it via official framework support rather than duplicating `ConnectionFactory` instances arbitrarily inside services.

### 8.5. Notes on Channels and Transactions

To increase reliability, some systems use RabbitMQ publisher confirms, AMQP transactions, or Spring transaction integration. These mechanisms differ; note that a channel can be configured in **confirm mode or transactional mode**, not mixed arbitrarily. When offloading work to other threads or using transaction synchronization, channel lifecycles also depend on transaction and listener container scopes. Never pass a framework-managed channel outside to hold past the callback scope.

## 9. Publisher Confirms and Consumer Acks Must Belong to the Right Channel

Both mechanisms use "ack," yet on opposite ends:

| Mechanism | Origin | Scope | What Does It Confirm? |
|---|---|---|---|
| **Publisher confirm** | Sent by broker to publisher | Publishing channel, using publish sequence/confirm delivery tag | Broker received/processed the publish per queue and broker semantics |
| **Consumer acknowledgement** | Sent by consumer to broker | Delivery-receiving channel, using message delivery tag | Broker may mark the delivery processed per consumer confirmation |

Example:

```mermaid
sequenceDiagram
    participant P as Publisher channel P
    participant B as RabbitMQ
    participant C as Consumer channel C
    P->>B: publish(seq=1, message M)
    B-->>P: confirm ack(seq=1)
    Note over P,B: Milestone: broker confirmed publish
    B->>C: deliver(tag=7, message M)
    C->>C: Write business data
    C-->>B: basicAck(tag=7, multiple=false)
    Note over B,C: Milestone: consumer confirmed processing
```

Publisher confirm `seq=1` and consumer `tag=7` are in **two separate domains**, even though both are numbers. Never use a publisher sequence to ack a consumer or vice versa.

Losing connection before receiving a publisher confirm leaves **uncertainty over whether the broker stored the message**. The application may need to republish, causing duplicate deliveries; thus idempotent consumers and transactional outboxes are often necessary. You cannot obtain "business exactly-once guarantees" simply by opening more channels.

## 10. Errors, Recovery, and Connection/Channel Lifecycles

### 10.1. Channel Errors

Operations that can close a channel include:

- Redeclaring an existing queue with incompatible `durable` or argument values (`406 PRECONDITION_FAILED`).
- Consuming from a nonexistent queue (`404 NOT_FOUND`).
- Lacking permission to access a resource (`403 ACCESS_REFUSED`).
- Acking a delivery tag that does not exist on that channel (`406 PRECONDITION_FAILED`).

After a channel closes due to a protocol error, **stop using that channel**. Fix the root cause, create a new channel, and re-establish consumers/confirms/topology as needed. Never repeatedly retry the same failing command on new channels while the configuration remains broken.

### 10.2. Connection Errors

Network loss, broker restarts, heartbeat timeouts, TLS/certificate errors, or node outages can drop a connection along with all its channels.

The RabbitMQ Java client provides **automatic connection/topology recovery** when appropriately configured, though applications must understand its limits: in-flight operations may fail, confirms may be lost, and initial connect or protocol errors are not automatically resolved. Consumers may also receive redeliveries after reconnecting.

Design must handle:

1. Detecting closed connections/channels and logging the root cause.
2. Stopping publish/ack calls on invalidated channels.
3. Recovering connections and channels per the agreed client/framework mechanism.
4. Redeclaring topology and re-registering consumers as needed.
5. Reconciling unconfirmed publishes and unacked deliveries; tolerating duplicates.
6. Monitoring recovery duration and backlogs instead of merely checking process liveness.

### 10.3. Graceful Application Shutdown

General workflow:

```mermaid
flowchart TD
    A["Receive shutdown signal"] --> B["Stop accepting new publish tasks"]
    B --> C["Cancel or stop consumers per active mechanism"]
    C --> D["Finish in-flight business work and ack/nack properly"]
    D --> E["Wait for needed publisher confirms within shutdown timeout"]
    E --> F["Close channels"]
    F --> G["Close connection"]
```

Not every application must execute each step manually; Spring listener containers and connection factories have their own shutdown lifecycles. The common rule is **never close the connection while workers are still actively using channels**, or you risk lost confirms and unnecessary redeliveries.

## 11. Channel Limits, Caching, and Backpressure

### 11.1. Negotiated Channel Limits

RabbitMQ provides `max_channels_per_connection` (some versions/docs also reference `channel_max`). Server and client negotiate the channel ceiling per connection. Depending on version, the server default is high (e.g., 2047), yet operationally you should **set sensible limits matching needs and resources**.

Example broker config for a controlled lab:

```ini
# rabbitmq.conf — illustrative only; do not apply blindly to all workloads
max_channels_per_connection = 64
```

The Java client can also request a lower limit:

```java
ConnectionFactory factory = new ConnectionFactory();
factory.setRequestedChannelMax(32);
```

The effective ceiling depends on two-way negotiation; the client cannot demand more channels than the server permits. Exceeding the limit can cause protocol errors and connection closure, so never raise limits just to mask a **channel leak**.

### 11.2. Channel Cache Is Not Always a Hard Limit

With Spring's `CachingConnectionFactory`:

- `channelCacheSize` controls how many idle channels are retained for reuse.
- With the default `channelCheckoutTimeout=0`, the application can create additional channels when active demand grows.
- Setting a positive `channelCheckoutTimeout` turns cache size into a limit on checked-out channels per factory rules, making callers wait or time out when none are free.
- Listener containers retain channels for their consumers throughout their lifecycle; include those channels when choosing cache size and concurrency.

**Illustrative example:** 8 long-lived consumers + 16 concurrent publish requests may require more channels than an idle cache size of 10. Setting a hard limit smaller than real demand without designing timeouts and load limits can stall the application or throw errors even while RabbitMQ is healthy.

### 11.3. Distinguishing Channel Exhaustion from Broker Load

| Symptom | Possible Cause | What to Measure |
|---|---|---|
| Channel count grows steadily per request and never drops when idle | Channels not closed/returned; channels created in loops | Channel count and churn rate over time |
| TCP connection count grows with message count | Opening a connection per publish or HTTP request | Connection opens/closes, sockets/file descriptors |
| Channel count stable, yet publishing is slow | Broker flow control, slow target queue, high confirm latency | Connection state=`flow`/`blocked`, queue depth, confirm latency |
| Queue `ready` grows, `unacked` high | Slow consumer processing, inappropriate prefetch/concurrency | Ready/unacked, consumer count, processing time |
| Many consumers yet throughput does not rise | Downstream DB/API bottleneck, locks, or strict ordering | CPU, DB pool, business latency, consumer utilization |
| `unknown delivery tag` error, channel closes | Acked on wrong channel / double ack / misused `multiple=true` | Exception logs, delivery tags, and channel numbers |
| Duplicate messages appear after reconnection | Ambiguous publish confirm or lost consumer ack | `eventId`, idempotency logs, redelivery flag |

When the broker applies **publisher flow control** due to resources or queue ingestion speed, adding more publish channels on the same connection will not necessarily speed things up. Instead, you may need to throttle publishing, optimize consumers, or separate producer/consumer connections.

## 12. Observing Connections and Channels in RabbitMQ

### 12.1. Management UI

Open RabbitMQ Management UI under **Connections** and **Channels** to inspect:

- Connection count, user/vhost, client-provided name, connected node.
- Channels attached to each connection and channel state.
- Consumer counts, unacknowledged message counts, and publisher confirms when enabled.
- Message rates, connection `flow`/`blocked` state, and sudden spikes in connection opens/closes.

A healthy pattern when running the Section 7 code: **one connection named `lab-channels-app`**, holding a long-lived consumer channel plus publisher channels opened while the two workers send; once workers finish, publisher channels close. Live UI snapshots can miss short-lived channels, so rely on time-series metrics when needed.

### 12.2. Read-Only CLI

On a host with a compatible RabbitMQ CLI:

```shell
rabbitmqctl list_connections name user vhost state channels
rabbitmqctl list_channels connection number consumer_count messages_unacknowledged
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
```

If RabbitMQ runs in a container, prepend `docker exec <container-name>`. For example:

```shell
docker exec rabbitmq-channels-lab rabbitmqctl list_connections name user vhost state channels
```

These commands only query broker state. Name connections after the application/pod/role to correlate RabbitMQ metrics with application logs and metrics.

### 12.3. Four Metrics to Track Together

| Metric | Question to Answer |
|---|---|
| **Open connections** | Are too many TCP connections open relative to instance count and roles? |
| **Open channels + churn rate** | Is there a channel leak or per-message/per-request open/close churn? |
| **Publisher confirm latency and connection flow** | Is the publisher being throttled by the broker or downstream queues? |
| **Ready, unacked, consumers, processing latency** | Is consumer capacity keeping pace with publish rate? |

There is no universal "best channel count" for every system. Channel counts should reflect real worker needs and be validated via metrics.

## 13. Anti-Patterns to Avoid

### 13.1. Connection per HTTP Request

```text
HTTP request 1 → new TCP connection → new channel → publish → close
HTTP request 2 → new TCP connection → new channel → publish → close
HTTP request 3 → new TCP connection → new channel → publish → close
```

Produces high connection churn, heavy TLS/auth handshakes, and resource waste. Replace with shared connections and worker/pooled channels or `RabbitTemplate`.

### 13.2. One Static Channel for All Multi-Threaded Publishers

```java
// Unsafe for multiple publisher threads:
static Channel publisherChannel;
```

Concurrent `basicPublish` calls corrupt frame ordering and scramble confirm tracking. Use dedicated channels per publisher worker; only share a properly managed `Connection`.

### 13.3. One New Channel per Message

```text
Shared Connection
  ├─ create channel → publish message A → close
  ├─ create channel → publish message B → close
  └─ create channel → publish message C → close
```

Better than opening a TCP connection per message, yet still creates unnecessary channel churn. Reuse channels inside workers or caches.

### 13.4. Consumer Ack on a Different Channel

Delivery tags are scoped to the receiving channel. Passing a tag to another channel can trigger `unknown delivery tag`, close the channel, and cause redelivery. Never use a global channel variable to ack all messages.

### 13.5. Raising Concurrency/Prefetch Without Bounds to "Drain the Queue"

Too many consumers/channels inflate unacked counts and overload databases, external APIs, and memory. Design for sustainable throughput, retry/backoff, resource bounds, and SLAs rather than blindly adding workers.

### 13.6. Relying on Automatic Recovery to Ignore Business Failures

Reconnecting and reopening channels cannot tell whether a message finished business processing. You still need idempotency, properly scoped confirms/acks, and retry/outbox strategies where needed.

## 14. Hands-On Lab: Comparing Three Resource Allocation Models

**Context:** a service receives order requests, publishes `OrderCreated`, and runs a consumer recording events. The goal is to observe resource behavior, not run a final production benchmark.

### Experiment A — One Connection and Dedicated Channel per Worker

1. Start the lab RabbitMQ instance and the Java program from Section 7.
2. Observe connection and channel counts via Management UI/CLI.
3. Verify all six messages are sent, confirmed, and acked successfully.
4. Repeat a few times; record connection/channel counts during and after runs.

**Expected result:** in one run, the program uses one connection with multiple channels. Publisher channels close upon completion while the consumer channel stays open while the app runs.

### Experiment B — Creating a Channel per Message

On a **separate lab branch**, modify the publisher to open/close a channel per message while keeping the same connection. Run the same message count, measure elapsed time, and watch channel open/close rates.

**Prediction:** the broker records higher channel open/close activity. With very few messages, timing differences may be negligible; increase counts in a controlled lab setting to observe trends without running unbounded load.

**After the experiment:** revert to the per-worker channel design and explain why it produces lower channel churn.

### Experiment C — Separating Publisher and Consumer Connections

Update the program to create two long-lived connections: `publisherConnection` and `consumerConnection`. Publisher workers still own individual channels under `publisherConnection`; the consumer channel lives under `consumerConnection`.

```java
try (Connection publisherConnection =
             factory.newConnection("lab-publisher");
     Connection consumerConnection =
             factory.newConnection("lab-consumer")) {

    // Publisher workers create channels from publisherConnection.
    // Consumer creates its channel from consumerConnection.
}
```

**Expected result:** the broker displays two distinctly named connections. Splitting establishes resource boundaries between roles, though it does not speed up processing if the consumer or database is the bottleneck.

### Experiment D — Observing Acks and Channel Errors

1. Use `basicAck(deliveryTag, false)` properly on the consumer channel and confirm `unacked` drops to 0.
2. On a **dedicated test queue**, safely reproduce a wrong-channel ack: receive a delivery on channel A, send the ack for that tag on channel B, and observe the broker closing B and logging the error. Perform this only in the lab, never on real business queues.
3. Reopen channel B if needed; explain why switching channels cannot fix a delivery tag belonging to A.
4. Using the test queue, verify that disconnecting a consumer before acking causes redelivery; observe the `redelivered` flag and note the need for idempotency.

**Deliverable:** comparison table:

| Model | TCP Connections | Active Channels | Channel Churn | Observed Pros/Limits |
|---|---:|---:|---|---|
| A: 1 connection, 1 channel/worker | ... | ... | ... | ... |
| B: 1 connection, 1 channel/message | ... | ... | ... | ... |
| C: 2 connections, channels/worker | ... | ... | ... | ... |

Record measured numbers, RabbitMQ/Java client versions, message counts, worker counts, and lab conditions. Do not draw conclusions from a single run or fabricated numbers.

## 15. Self-Check Questions

1. Why is opening a new connection per message more expensive than keeping a long-lived connection?
2. Does having multiple channels on one connection guarantee that a publisher on channel 1 cannot affect a consumer on channel 2? Why?
3. What is the risk if 10 publisher threads share a single `Channel`?
4. Why cannot `basicAck(42, false)` on channel B acknowledge delivery 42 received on channel A?
5. When using Spring `CachingConnectionFactory` with `channelCacheSize=25`, can the broker still have more than 25 active channels?
6. When is separating publisher and consumer into two TCP connections beneficial?
7. If a publisher hits a timeout waiting for confirm, can you conclude the message never reached the broker?
8. If a channel closes due to `406 PRECONDITION_FAILED`, should you keep publishing on that channel?
9. Why do extra channels not automatically boost throughput if the database is the bottleneck?
10. Which metrics help distinguish channel leaks, connection churn, and flow control?

**Hint:** to answer accurately, reason from **lifecycles, channel scope, and actual load sources** rather than merely counting connections/channels.

## 16. Production Design Checklist

- [ ] Maintain long-lived connections; never open a connection per request/message.
- [ ] Enforce a clear policy for sharing `Connection` and owning `Channel`.
- [ ] Never publish concurrently from multiple threads on the same `Channel` without proven synchronization.
- [ ] Manage publisher confirms scoped to the publishing channel.
- [ ] Send consumer ack/nack with the delivery tag on the exact receiving channel; watch `multiple=true`.
- [ ] Measure and bound consumer concurrency, prefetch, and downstream processing capacity.
- [ ] In Spring, rely on `RabbitTemplate`/listener containers and channel caching per framework lifecycle.
- [ ] Understand how `channelCacheSize` differs from a hard limit when checkout timeout is unset.
- [ ] Implement channel error handling, connection recovery, and graceful shutdown.
- [ ] Consider separating publisher/consumer connections if publishers experience flow control.
- [ ] Monitor connection/channel counts, churn, confirm latency, queue backlog, and unacked counts.
- [ ] Implement idempotency, retry/DLQ, publisher confirms, and connection security per requirements.

## 17. Summary and Further Reading

**Core takeaways:**

- **A connection is a long-lived TCP socket; a channel is a logical protocol stream running inside it.**
- **Sharing a connection is safe; avoid concurrent multi-thread use of a single channel.** Prefer per-worker channels or a cache/pool managing exclusive usage.
- **Publisher confirms and consumer acknowledgements are scoped to their own channels**, are not interchangeable, and must not mix delivery tags.
- **Separate producer/consumer connections** when isolating flow control and processing responsibilities; a shared connection remains fine for simple workloads.
- **Scale channels and concurrency based on measurements**, because brokers, databases, queues, and consumers all have limits; opening more channels alone creates neither reliability nor throughput guarantees.

Official documentation:

1. [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections): TCP connection lifecycle, multiplexing, and flow control.
2. [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel cost, limits, and channel-level errors.
3. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): connection/channel lifespan, thread safety, automatic recovery.
4. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): per-channel delivery tags and confirms.
5. [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle and prefetch.
6. [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): `max_channels_per_connection` and broker limits.
7. [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, cache mode, publisher connections.
8. [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, `@RabbitListener`, listener containers, confirmations.
9. [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): metrics and how to observe the broker.

Mastering **connection reuse** and **channel ownership** gives you the foundation to design RabbitMQ flows that conserve resources while handling publisher confirms, acknowledgements, retries, dead-lettering, and controlled consumer scaling.

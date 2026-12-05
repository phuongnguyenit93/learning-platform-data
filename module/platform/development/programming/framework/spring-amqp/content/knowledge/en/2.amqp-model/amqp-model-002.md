# Connection, Channel, and Broker Connection Lifecycle

## 1. Lesson Objectives

In a system using **RabbitMQ** and **Spring AMQP**, an application does not send a message directly to a queue over a new TCP connection for each send. Instead, the application establishes a **connection** to the broker, opens one or more **channels** on that connection, and uses channels to declare resources, publish, consume, and acknowledge messages. Understanding these two resource levels properly helps you configure applications sensibly, explain connection drop errors, and avoid duplicate processing when the broker or network experiences issues.

After this lesson, you will be able to:

- Distinguish between a TCP connection, an AMQP connection, a channel, and a consumer; explain why a channel is lighter than a connection.
- Describe the process of opening, using, closing, and recreating connections/channels in the AMQP 0-9-1 protocol.
- Understand the roles of `ConnectionFactory`, `CachingConnectionFactory`, `RabbitTemplate`, and `@RabbitListener` in Spring AMQP.
- Configure connections, heartbeats, channel caching, and concurrency at a basic level in Spring Boot.
- Analyze the impact of connection drops on publishing, consumers, unacknowledged messages, and recovery mechanisms.
- Distinguish network failures from protocol errors that only close a single channel; know which metrics to monitor.

> Scope: this lesson focuses on the **AMQP model and connection lifecycle**. Publisher confirms, retries, dead-lettering, and transactions are mentioned only to the extent needed to understand connection/channel behavior; each of these mechanisms should be studied separately when building reliable asynchronous processing.

## 2. How Do Connection, Channel, and Consumer Differ?

Suppose an ordering system has an API that publishes `orders.created` events, while a billing service receives this event via a queue. The resource relationship typically looks like this:

```mermaid
flowchart LR
    A["Spring Boot Application"] --> CF["CachingConnectionFactory"]
    CF --> C["AMQP connection<br/>TCP socket to RabbitMQ"]
    C --> CH1["Channel 1<br/>RabbitTemplate publish"]
    C --> CH2["Channel 2<br/>Listener consumer A"]
    C --> CH3["Channel 3<br/>Listener consumer B"]
    CH1 --> B["RabbitMQ broker"]
    CH2 --> B
    CH3 --> B
```

| Component | Nature | Role | Scope when an error occurs |
| --- | --- | --- | --- |
| **TCP connection** | Network connection between client and broker | Bidirectional byte transport; may use TLS | Losing TCP renders all AMQP channels on it unusable |
| **AMQP connection** | Protocol session running over TCP, authenticated with an open virtual host | Manages connection state, heartbeats, and channels | A connection error usually affects all channels in that session |
| **AMQP channel** | Logical session multiplexed over an AMQP connection | Performs `basic.publish`, `basic.consume`, `basic.ack`, declaring exchanges/queues/bindings, etc. | Many protocol errors only close the affected channel |
| **Consumer** | Subscription to receive messages on a channel, identified by a `consumer tag` | Broker pushes deliveries to the application | A consumer can be canceled and re-registered; not identical to a connection |

**One connection can contain multiple channels.** Each AMQP frame carries a channel number so the broker and client can multiplex operations over the same TCP socket. Opening a channel is generally cheaper than performing a TCP/TLS handshake, authenticating, and initializing a new connection. Conversely, too many channels still consume memory, broker resources, and scheduling overhead; therefore, they should be reused appropriately.

A channel maintains its own state, such as delivery tags, publisher confirm or transaction mode, and consumer information. **Delivery tags are scoped to a channel**: a `basic.ack` must be sent on the exact channel that received that delivery. Using a tag from channel A to ack on channel B violates the protocol and can cause the broker to close the channel.

### Common Misconceptions

- **A channel is not a thread.** A thread may borrow a channel when publishing, but multiple threads should not operate concurrently on the same `com.rabbitmq.client.Channel`. Spring AMQP manages appropriate channel allocation and usage through its abstractions.
- **A channel is not a queue.** One channel can interact with multiple exchanges/queues; one queue can have multiple consumers using different channels.
- **An alive connection does not mean every channel is alive.** Declaring a queue with mismatched properties can close a channel while the TCP connection remains active.
- **You do not need to open a new connection per message.** `RabbitTemplate` uses resources managed by `ConnectionFactory` and can reuse connections/channels.

## 3. Connection and Channel Establishment Process

AMQP 0-9-1 has explicit handshake steps. Conceptual sequence:

```mermaid
sequenceDiagram
    participant App as Spring AMQP client
    participant Broker as RabbitMQ broker
    Note over App,Broker: Create TCP socket (and TLS handshake if TLS is configured)
    App->>Broker: AMQP protocol header
    Broker-->>App: connection.start
    App->>Broker: connection.start-ok (authentication mechanism)
    Broker-->>App: connection.tune (channel_max, frame_max, heartbeat)
    App->>Broker: connection.tune-ok
    App->>Broker: connection.open (virtual host)
    Broker-->>App: connection.open-ok
    App->>Broker: channel.open
    Broker-->>App: channel.open-ok
    App->>Broker: basic.publish / basic.consume / queue.declare ...
    Note over App,Broker: Heartbeats are exchanged on the connection when needed
```

Main steps:

1. **Establish transport:** the client resolves the broker address and opens a TCP connection to the AMQP port (typically `5672`) or AMQPS port (typically `5671`). With TLS, both sides also perform certificate verification and key exchange.
2. **Protocol negotiation and authentication:** client and broker exchange `connection.start`, `start-ok` and agree on limits via `connection.tune`/`tune-ok` (e.g., `channel_max`, `frame_max`, heartbeat). The effective values are the result of negotiation, not necessarily equal to the values proposed by the client.
3. **Open virtual host:** `connection.open` selects a vhost; the broker checks permissions and confirms via `connection.open-ok`. A vhost is a logical namespace containing exchanges, queues, bindings, and corresponding access permissions.
4. **Open channel:** the client sends `channel.open` and waits for `channel.open-ok`. From here, the channel can declare topology, publish, or register a consumer.
5. **Exchange messages:** data travels via AMQP frames over the connection. Publishing, consuming, or acking are operations **on a channel**, while heartbeats are a mechanism for detecting broken communication **at the connection level**.

**Connections can be created on demand.** Creating a `ConnectionFactory` bean in Spring Boot does not necessarily open a socket immediately. The first operation that needs the broker, such as a listener starting up or a call to send a message, can trigger the actual connection.

### How Do Heartbeats Work?

AMQP heartbeats help detect an unresponsive connection when TCP has not yet reported a clear error, such as a one-way network partition. Both ends negotiate a heartbeat interval; when there is no other protocol traffic on the wire, they exchange heartbeat frames. If the broker or client receives no activity within the appropriate timeframe, either side may consider the connection lost.

Heartbeats do **not** confirm that a message has been written to a queue, do not replace publisher confirms, and do not guarantee that business processing succeeded. Setting a heartbeat interval that is too short in high-latency, intermittent, or high-load environments can lead to false disconnects; setting it too long delays failure detection.

## 4. How Does Spring AMQP Manage Connections and Channels?

Spring AMQP provides the `org.springframework.amqp.rabbit.connection.ConnectionFactory` abstraction. For Spring Boot applications using `spring-boot-starter-amqp`, auto-configuration typically provides `CachingConnectionFactory` along with `RabbitTemplate` and the infrastructure for `@RabbitListener`. Do not confuse Spring's `ConnectionFactory` with `com.rabbitmq.client.ConnectionFactory` from the RabbitMQ Java client: the two classes live at different API layers.

| Spring Component | Primary Responsibility |
| --- | --- |
| `CachingConnectionFactory` | Manages creation and reuse of connections/channels; monitors and recreates resources when needed |
| `RabbitTemplate` | API for publishing, RPC, and AMQP operations; obtains a channel from the connection factory for each operation |
| `RabbitAdmin` / `AmqpAdmin` | Declares exchanges, queues, and bindings from beans when a suitable connection is available and auto-declaration is enabled |
| Listener container | Maintains consumers, receiving channels, and consumer recovery/re-registration cycles |
| `@RabbitListener` | Defines the message handling method; holding the connection and channel is handled by the container |

### Channel Caching and Resource Limits

With `CachingConnectionFactory` in `CacheMode.CHANNEL` (the common and default mode), an application typically reuses one shared connection and **multiple channels**. When a publish operation finishes, Spring can return the channel to the cache rather than physically closing it. Listener containers also keep channels for the consumer's lifetime rather than opening/closing a channel on every receive.

Key points about `channelCacheSize`:

- It is the number of **idle channels that can be kept** in the cache per connection in the default configuration.
- When `channelCheckoutTimeout = 0` (the default), this is **not a hard limit** on the total number of channels in concurrent use; high load can open more channels than the cache size.
- When `channelCheckoutTimeout > 0` is configured, the cache size also acts as a limit on allocated channels; operations must wait for an available channel and may time out.
- Therefore, simply increasing `channelCacheSize` does not fix all connection/channel issues and must be evaluated alongside concurrency, instance count, broker limits, and load pressure.

`CacheMode.CONNECTION` allows caching multiple connections, which is useful in special cases, but increases the number of TCP connections and has different auto-declaration behavior that must be configured carefully. Most applications only need `CHANNEL` mode and tune the cache size according to measured load.

### RabbitTemplate: Borrow Channel, Send, Return Resource

Conceptual execution flow:

```mermaid
flowchart TD
    P["rabbitTemplate.convertAndSend(...)"] --> F["Request channel from CachingConnectionFactory"]
    F --> E{"Suitable channel in cache?"}
    E -->|Yes| R["Reuse channel"]
    E -->|No| N["Open channel on an available connection"]
    R --> S["Send basic.publish"]
    N --> S
    S --> D["Finish operation"]
    D --> C["Return channel to cache or close per policy"]
```

This diagram illustrates the normal cycle conceptually; when using publisher confirms, transactions, or callbacks, the timing of operation completion and channel return has additional conditions. You should not manually store a `Channel` obtained from the client and share it across threads to "optimize." Use `RabbitTemplate`, as it coordinates resource access.

### @RabbitListener: Channel Lives with the Consumer

A listener container creates one or more consumers according to its configuration. Each consumer needs a channel to register `basic.consume`, receive deliveries, and acknowledge them. A consumer's channel typically persists across many messages until the consumer stops, is canceled, or encounters an error. When container concurrency is increased, the number of consumers/channels can grow accordingly; this does **not automatically** mean a new TCP connection is needed for every consumer.

Spring AMQP has multiple container types, commonly `SimpleRabbitListenerContainerFactory` (SMLC) and `DirectRabbitListenerContainerFactory` (DMLC). They differ in how they organize threads/concurrency and manage consumers, so you must inspect the specific container type in use when analyzing connection/channel counts.

## 5. Spring Boot Example: From Connecting to Publishing and Consuming

Suppose an application needs to publish order events to a topic exchange and receive them on a processing queue.

### 5.1. Connection Configuration

With the `spring-boot-starter-amqp` dependency and a running RabbitMQ broker, an illustrative configuration in `application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
    connection-timeout: 5s
    requested-heartbeat: 30s
    cache:
      channel:
        size: 32
    listener:
      simple:
        concurrency: 2
        max-concurrency: 6
        prefetch: 20
        acknowledge-mode: auto
```

Meaning:

- `host`, `port`, `username`, `password`, and `virtual-host` specify where to connect and the access identity. The `guest` account is typically restricted by RabbitMQ from logging in remotely; use a dedicated account and vhost in deployed environments.
- `connection-timeout` controls the wait time to establish a TCP connection, **not** the wait time for a publish to be confirmed by the broker.
- `requested-heartbeat` is the value proposed by the client when negotiating the AMQP heartbeat.
- `cache.channel.size` allows keeping up to 32 idle channels in the corresponding cache; by default this is not a hard cap on active channels.
- `listener.simple.concurrency` and `max-concurrency` affect the number of consumers in the Simple listener container; `prefetch` limits unacknowledged deliveries to avoid overwhelming a consumer.
- `acknowledge-mode: auto` means the **Spring container** automatically acks after successful processing, or applies error handling according to configuration. It is **not** `autoAck=true` mode (RabbitMQ `noAck`), which treats a message as acknowledged immediately upon delivery.

In production, pass credentials via environment variables or a secret management system; configure TLS and network policies for the environment.

### 5.2. Topology Declaration

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderMessagingConfig {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "billing.requests";
    public static final String ROUTING_KEY = "orders.created";

    @Bean
    public TopicExchange orderExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue billingQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding billingBinding(
            Queue billingQueue, TopicExchange orderExchange) {
        return BindingBuilder.bind(billingQueue)
                .to(orderExchange)
                .with(ROUTING_KEY);
    }
}
```

With auto-declaring `RabbitAdmin` configured by Spring Boot and sufficient permissions for the application, these exchange/queue/binding beans can be declared on the broker when the connection is established. Opening a connection and declaring resources are two distinct operations; if the broker already has a queue with the same name but different properties, declaration may fail and **close the channel**.

### 5.3. Publishing and Consuming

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
                OrderMessagingConfig.EXCHANGE,
                OrderMessagingConfig.ROUTING_KEY,
                orderId);
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingConsumer {
    @RabbitListener(queues = OrderMessagingConfig.QUEUE)
    public void onOrderCreated(String orderId) {
        // Replace with idempotent business logic, e.g., creating a payment request.
        System.out.println("Received order: " + orderId);
    }
}
```

Here:

1. When `publishCreated` runs, `RabbitTemplate` uses a connection/channel managed by Spring to publish the message to the exchange. The exchange routes based on the routing key and bindings.
2. When `BillingConsumer` starts, the listener container obtains a connection to the broker, opens a channel, and registers a consumer on the queue.
3. The broker sends a delivery to the consumer's channel; the container invokes `onOrderCreated`.
4. With `AUTO` acknowledge mode, when the handler succeeds, the container sends an ack over the exact channel that received the delivery.

**Key reminder:** a normal return from `convertAndSend` does not by itself prove that the message is durably stored in a queue. If you need to detect whether the broker has processed a publish, design publisher confirms; if you need to know when a message cannot find a destination queue, combine mandatory publishing with publisher returns. These two signals have different meanings.

## 6. Lifecycle from Application Startup to Shutdown

### 6.1. Startup

1. Spring configures the connection factory, template, and listener containers.
2. When a component needs to communicate with the broker, the connection factory creates or retrieves an existing connection.
3. The client performs the handshake, authenticates, and opens the vhost; `RabbitAdmin` may declare topology if enabled and configured.
4. The listener container opens a channel, sets QoS/prefetch if applicable, registers the consumer, and starts receiving messages.
5. The publisher acquires a channel when a send command occurs. If no idle channel is available, the factory opens an additional one according to policy.

If the broker is unavailable at startup, the listener container may attempt to restart via its recovery mechanism, or the application may fail immediately on required operations depending on configuration and active components. Do not assume that all startup connection errors are hidden or retried indefinitely.

### 6.2. Normal Operation

The connection maintains the TCP socket, negotiates heartbeats, and carries frames for multiple channels. Publishers use channels briefly per operation; consumers hold channels for the duration of their subscription. The broker may proactively send connection blocked/unblocked events when resources are constrained, such as memory or disk alarms. The blocked state can pause or slow publishing; it is different from losing the physical connection.

### 6.3. Controlled Application Shutdown

When `ApplicationContext` closes, Spring stops listener containers, cancels consumers and cleans up resources per policy, and closes channels and connections managed by the factory. Graceful shutdown can allow time for running listener tasks to finish, though the duration and outcome depend on shutdown configuration, the broker, and the process. If the process is killed abruptly, the broker detects the lost TCP connection and reclaims associated channels and consumers.

### 6.4. Sudden Connection Drop

```mermaid
flowchart TD
    L["Active TCP/AMQP connection"] --> X["Network drop, broker restart, or heartbeat timeout"]
    X --> Y["Connection and all dependent channels become invalid"]
    Y --> U["Unacked deliveries: broker may requeue for redelivery"]
    Y --> P["In-flight publish: outcome may be indeterminate"]
    Y --> R["Spring listener container/factory attempts to reconnect"]
    R --> S{"Broker and config ready?"}
    S -->|No| R
    S -->|Yes| T["Create new connection/channel, re-register consumers"]
    T --> D["Resume receiving messages; application must guard against duplicate processing"]
```

Spring AMQP actively manages connection and listener recovery. Do not manually enable the RabbitMQ Java client's automatic recovery underneath a `CachingConnectionFactory` hoping for "two layers" of self-healing: overlapping recovery mechanisms can make state hard to control. For `RabbitTemplate`, **a failed publish is not automatically replayed safely** just because the connection later recovers; operation retries require their own policy.

In particular, when a connection drops mid-processing:

- **Unacked** messages on the lost channel may be requeued by the broker and delivered to another consumer or to the same consumer after reconnecting.
- Business logic may have already committed to the database before the ack reached the broker. Redelivery creates a **duplicate delivery**; you need an idempotency key, unique constraint, or suitable deduplication mechanism.
- The publisher may not know whether a message reached the broker if the socket drops at a sensitive moment. Blindly retrying publishes can create duplicate messages; not retrying can lose events. Publisher confirms, the outbox pattern, and message identifiers help build a reliable strategy.
- A delivery tag is only valid on the old channel; after reconnecting, you must not use an old delivery tag to ack on a new channel.

Distinguish **connection recovery** from **business state recovery**: a new connection allows sending and receiving to continue, but it does not prove that an operation completed exactly once.

## 7. Channel Errors vs. Connection Errors: Recognizing and Handling Properly

| Situation | Typical Impact | What to Check or Do |
| --- | --- | --- |
| Broker restart, TCP reset, network loss, heartbeat timeout | Connection closes; all channels on that connection become invalid | Broker/network status, heartbeats, reconnect logs; re-evaluate publish outcomes and unacked messages |
| Wrong username/password, no permission for vhost | Unable to open AMQP connection | Credentials, vhost, permissions; fix configuration before retrying |
| Declaring an existing queue with different `durable`/arguments | Broker returns `PRECONDITION_FAILED` (typically code `406`) and closes the executing channel | Align topology configuration; avoid infinite retry loops while configuration mismatch remains unresolved |
| Consuming a non-existent queue via an operation requiring it to exist | Broker may return `NOT_FOUND` (typically code `404`) and close the channel | Check queue name, vhost, creation order, and permissions |
| Acking an invalid delivery tag or acking twice | Protocol error on the channel, possibly `PRECONDITION_FAILED` | Ack on the right channel, with the right tag, and exactly once; inspect async handling |
| Broker reports `connection.blocked` due to memory/disk alarm | Connection may still exist, but publishers are throttled | Monitor broker resources; avoid misdiagnosing as an auth or TCP error |
| Too many connections/channels or resource exhaustion | Broker/client experience higher memory, scheduler, and FD pressure; operations may fail | Instance count, listener concurrency, cache size, channel/connection opening policy |

A channel closed due to a protocol error **cannot continue to be used like the old channel**. The factory/container may open another channel, yet the root error such as a misdeclared queue will keep repeating until the configuration is fixed. Automatic reconnection does not solve bad permissions or topology mismatches.

## 8. Practical Observation and Diagnostics

In the **RabbitMQ Management UI** (if the management plugin is enabled), the *Connections*, *Channels*, and *Queues* tabs help cross-check physical connections, channels, and consumers. In a multi-instance system, inspect per application/pod rather than looking only at cluster-wide totals.

A short diagnostic workflow:

1. **Identify the error level:** do the logs say `connection closed`/`connection refused`/`authentication failed` or `channel shutdown`/`PRECONDITION_FAILED`? This determines whether to check network/broker health or topology declarations.
2. **Measure resource counts:** track connections, channels, consumers, blocked connections, and unacked messages. Compare against instance counts and concurrency settings to spot abnormal channel/connection growth.
3. **Check the receiving side:** many queued messages with consumer = 0 suggests the listener is not registered; consumer > 0 while unacked grows suggests processing speed or acking issues.
4. **Check the sending side:** inspect publisher confirms, returned messages, and connection errors. The number of `convertAndSend` calls returning normally in code is not a sufficient metric for messages arriving at the right queue.
5. **Correlate timestamps:** align Spring logs, RabbitMQ logs, restart events, alarms, latency, network events, new deployments, and topology changes.

Example commands on a machine with RabbitMQ administrative access:

```bash
# Open connections and the channel count for each connection
rabbitmqctl list_connections name state channels

# Channels and their corresponding consumer / unacked message counts
rabbitmqctl list_channels name connection consumer_count messages_unacknowledged

# Consumer, ready, and unacked counts per queue
rabbitmqctl list_queues name consumers messages_ready messages_unacknowledged
```

Available column names depend on the RabbitMQ version and CLI permissions; `rabbitmqctl help list_connections`, `help list_channels`, and `help list_queues` verify them in your specific environment.

When Spring Boot Actuator and appropriate health configuration are present, RabbitMQ health/metrics can verify connectivity at the application level. However, an "UP" health check does not confirm that every binding is correct, that every message reaches the right queue, or that no consumer is double-processing. You should also monitor business metrics, latency, unacked message counts, and publisher confirm results.

### Practical Scenario: 5 Instances, 4 Consumers Each

Suppose an application has 5 Spring Boot instances, each running 4 consumers for one listener and using `CachingConnectionFactory` in `CHANNEL` mode with one shared connection per instance.

- There may be **approximately 5 TCP connections** for this workload (one connection per instance), not necessarily 20 connections.
- There are at least **20 corresponding channels/consumers** serving the 20 consumers, excluding temporary channels for publishers, topology management, or other listeners.
- Setting `cache.channel.size: 10` does not mean the system-wide total of consumers is capped at 10. Channel cache size and listener concurrency are two distinct quantities.
- When one instance loses its connection, that instance's consumer group is interrupted and then recovers according to policy, while the other instances can continue receiving messages.

These numbers are illustrative: actual connection/channel counts also depend on container type, connection factories, separate publisher connections, health checks, and application configuration.

## 9. Hands-On Verification of the Connection Lifecycle

You can use the example application from section 5 and the RabbitMQ Management UI to verify this yourself:

1. **Observe startup:** start the broker first, open the UI, start Spring Boot, and record the counts of connections, channels, and consumers. Identify the application's connection via client properties or name if configured.
2. **Publish repeatedly:** call `publishCreated` with many `orderId` values; observe whether the connection count stays stable and whether the channel count rises and then stabilizes thanks to caching.
3. **Increase listener concurrency:** change `concurrency`/`max-concurrency`, restart, and compare consumer and channel counts. Explain why the connection count does not necessarily grow proportionally.
4. **Temporarily stop the broker:** stop RabbitMQ in your development environment, observe connection/consumer recovery logs, and then restart the broker. Re-send messages after recovery; do not assume messages sent during the outage were received by the broker.
5. **Intentionally trigger a declaration error in a test environment:** create a queue with the same name but different properties from the `Queue` bean, and observe the `PRECONDITION_FAILED` error. Restore the matching topology after testing and distinguish this from a TCP error.
6. **Test processed-but-unacked behavior:** force a connection drop while a listener is performing a long-running operation; observe that the delivery may arrive again. Use a unique business key to demonstrate duplicate-processing protection.

Do not perform broker shutdowns, topology alterations, or forced channel error experiments on a shared production broker.

## 10. Design Checklist

| Question to Answer | Principle to Apply |
| --- | --- |
| Does each publish create a new TCP connection? | Normally no; `RabbitTemplate` uses managed and cached connections/channels |
| Does a small cache size cap concurrency? | By default it only limits idle channels; it limits allocated channels when a positive `channelCheckoutTimeout` is set |
| What does increasing listener concurrency affect? | Usually increases consumer/channel counts; must balance CPU, prefetch, downstream capacity, and broker limits |
| What happens to in-flight messages on connection loss? | Unacked deliveries may be redelivered; business processing must be idempotent |
| Does reconnecting guarantee publish success? | No; you need confirmation mechanisms and an appropriate retry/outbox strategy |
| Is a channel error a network error? | Not necessarily; protocol/topology errors typically only close the channel |
| What does a heartbeat do? | Detects dead connections; does not confirm successful publish or consume |
| What should be monitored? | Connections, channels, consumers, unacked counts, broker alarms, recovery, and publish outcomes |

## 11. Self-Check Questions

1. A TCP connection currently has 8 channels. If one channel receives a `PRECONDITION_FAILED` error while declaring a queue, what typically happens to the remaining 7 channels? Why?
2. Does setting `cache.channel.size: 5` in Spring AMQP always cap active concurrent channels at 5? What setting changes that behavior?
3. Why does increasing the number of `@RabbitListener` consumers not necessarily mean the number of TCP connections increases at the same ratio?
4. After a listener has successfully written data to the database, the connection drops before the ack is sent. What can happen when the application reconnects? What design mitigates the damage?
5. Why can heartbeats not replace publisher confirms?

**Key takeaway:** a connection is the transport/AMQP session to the broker; a channel is the logical session for executing AMQP commands; a consumer uses a channel to receive deliveries. Spring AMQP manages and recreates these resources, while business correctness during connection drops still requires acknowledgements, idempotency, and a reliable publishing strategy.

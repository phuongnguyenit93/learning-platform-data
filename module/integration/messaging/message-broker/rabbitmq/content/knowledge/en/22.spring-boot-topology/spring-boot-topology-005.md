# CachingConnectionFactory and Connection/Channel Reuse in Spring Boot

In an asynchronous messaging system using RabbitMQ, a Spring Boot application can send and receive thousands of messages without opening a new TCP connection for every single send. The component that enables this is Spring AMQP's **`CachingConnectionFactory`**: it allows connections and AMQP channels to be reused, reducing the cost of opening and closing resources on both the application and the broker.

This lesson belongs to the **Spring Boot and topology** chapter, focusing on the difference between connections and channels, how `RabbitTemplate` and `@RabbitListener` use them, the two cache modes, limit parameters, and how to diagnose issues under load. The content uses Spring AMQP for the **AMQP 0-9-1** protocol and does not directly apply to the separate connection mechanism of RabbitMQ Streams.

## 1. Objectives

After this lesson, you will be able to:

- Describe the role of connections, channels, and `CachingConnectionFactory` in Spring Boot.
- Distinguish `CacheMode.CHANNEL` from `CacheMode.CONNECTION`.
- Accurately explain `channelCacheSize`, `channelCheckoutTimeout`, `connectionCacheSize`, and `connectionLimit`.
- Configure caching in `application.yml` and use `RabbitTemplate` and `@RabbitListener` with the right lifecycle.
- Create topology with Spring AMQP and understand its relationship to `RabbitAdmin`.
- Read cache statistics and detect channel churn, channel exhaustion, or excessive connections.
- Distinguish connection/channel optimization from publisher confirms, consumer acknowledgements, and failure recovery.

## 2. Connections, Channels, and Connection Factories

RabbitMQ uses a **connection** for a TCP/AMQP session between the application and the broker. Multiple **channels** can be opened over a connection: each channel is a logical session used to declare exchanges/queues/bindings, publish, or consume.

| Concept | Role | Common mistake |
| --- | --- | --- |
| **Connection** | Network connection, authentication, heartbeat, and AMQP session | Opening a new connection for every HTTP request or message |
| **Channel** | Unit for executing AMQP operations over a connection | Casually using the same channel across multiple threads concurrently |
| **Spring ConnectionFactory** | Interface supplying connections/channels for Spring AMQP | Confusing it with the native `com.rabbitmq.client.ConnectionFactory` |
| **CachingConnectionFactory** | Spring factory that keeps channels/connections for reuse | Treating the cache size as always being a hard channel cap |

`org.springframework.amqp.rabbit.connection.ConnectionFactory` is Spring's abstraction; it wraps objects from the RabbitMQ Java Client such as `com.rabbitmq.client.Connection` and `com.rabbitmq.client.Channel`. With the default `CacheMode.CHANNEL`, one connection proxy can be shared across the application while operations use separate channels as appropriate.

`RabbitTemplate` is designed so multiple application threads can use it; Spring manages the required resources for each operation. That **does not mean** a raw `Channel` from the RabbitMQ Java Client is safe when multiple threads publish on it concurrently.

```mermaid
flowchart TB
    APP["Spring Boot application"] --> PUB["RabbitTemplate<br/>Publisher"]
    APP --> CON["@RabbitListener<br/>Consumers"]
    PUB --> CCF["CachingConnectionFactory<br/>CacheMode.CHANNEL"]
    CON --> CCF
    CCF --> TCP["Connection proxy<br/>AMQP/TCP"]
    TCP --> CH1["Channel A<br/>publish"]
    TCP --> CH2["Channel B<br/>consumer 1"]
    TCP --> CH3["Channel C<br/>consumer 2"]
    CH1 --> MQ["RabbitMQ broker"]
    CH2 --> MQ
    CH3 --> MQ
```

The diagram depicts the common case. Some publisher configurations may use a separate publisher connection; in that case, even in `CHANNEL` mode, the total number of physical connections may be greater than one.

## 3. How Are Channels Borrowed and Returned?

Suppose `OrderService` calls `rabbitTemplate.convertAndSend(...)`:

1. `RabbitTemplate` asks the connection factory for a channel.
2. If an appropriate idle channel is available in the cache, Spring reuses it; otherwise, the factory can open a new channel subject to configured limits.
3. `RabbitTemplate` publishes the message over that channel.
4. When the operation finishes and relevant conditions are satisfied, Spring performs a **logical close** to return the channel.
5. If the channel is still valid and the cache has room, the factory retains it for future use; if the cache size is exceeded, an excess channel may be physically closed.

```mermaid
sequenceDiagram
    participant A as OrderService
    participant T as RabbitTemplate
    participant F as CachingConnectionFactory
    participant B as RabbitMQ
    A->>T: convertAndSend(...)
    T->>F: Borrow channel
    alt Idle channel available
        F-->>T: Return channel from cache
    else No suitable channel cached
        F->>B: Open channel on connection
        F-->>T: New channel
    end
    T->>B: basic.publish(...)
    T->>F: Return channel (logical close)
    Note over F: Keep idle channel if valid and cache has capacity
    A->>T: Next convertAndSend(...)
    T->>F: Borrow channel again
```

**Key point:** On a channel proxy provided by `CachingConnectionFactory`, `channel.close()` does not necessarily close the physical channel; it typically notifies Spring that the channel is no longer in use and can be returned to the cache. If you borrow a channel directly and forget to call `close()`, the system can hold onto the channel indefinitely, and if a checkout limit is configured, other threads will block waiting.

A channel closed by RabbitMQ due to a protocol error—such as `404 NOT_FOUND` or `406 PRECONDITION_FAILED`—is not a healthy resource to reuse. Caching does not cure invalid topology declarations.

## 4. Two Cache Modes

`CachingConnectionFactory` supports two `CacheMode` values:

| Criterion | `CacheMode.CHANNEL` | `CacheMode.CONNECTION` |
| --- | --- | --- |
| Connection | One shared connection proxy for most operations in the factory | Each `createConnection()` may return a dedicated connection or take one from the cache |
| Channel | Caches idle channels on the connection | Caches channels per connection |
| Primary properties | `channelCacheSize`, `channelCheckoutTimeout` | Also `connectionCacheSize`, `connectionLimit` |
| When suitable | Most Spring Boot apps using `RabbitTemplate`, `@RabbitListener`, and `RabbitAdmin` | Need for multiple connections, such as connecting through a load balancer to different brokers |
| Auto-declaring topology via `RabbitAdmin` | **Supported** | **Does not support** the same auto-declare mechanism as `CHANNEL` mode |
| Operational cost | Usually simpler | Requires monitoring additional TCP connections, threads, and broker resources |

**Default recommendation:** Use `CacheMode.CHANNEL` when the application relies on Spring Boot auto-configuration and `RabbitAdmin` to declare topology from `Queue`, `Exchange`, and `Binding` beans.

In `CacheMode.CONNECTION`, `connectionCacheSize` denotes the number of **idle** connections retained; it **does not set an upper bound on total open connections**. If you need to cap active connections, configure `connectionLimit` accordingly. When that limit is reached, the factory can wait for an idle connection up to the configured timeout.

## 5. `channelCacheSize` Is Not Always a Channel Limit

Spring AMQP defaults to `channelCacheSize=25` and `channelCheckoutTimeout=0`. Understand the relationship between these two parameters before tuning them.

### 5.1. Checkout Timeout Equal to 0: Only Limits Cached Idle Channels

When `channelCheckoutTimeout=0`, `channelCacheSize` limits the number of **idle cached channels**, not the number of concurrently active channels. For example:

- Set `channelCacheSize=10`, `channelCheckoutTimeout=0`.
- 30 operations need channels simultaneously; the factory can open up to 30 channels if the broker and resources allow.
- When channels are returned, at most 10 suitable idle channels are retained; excess channels may be physically closed.
- In the next traffic burst, some channels have to be created anew, increasing channel creation/closure overhead.

Thus, setting `channelCacheSize=10` **does not guarantee** RabbitMQ only sees 10 open channels. The broker can still enforce `channel_max` or its own resource limits.

### 5.2. Checkout Timeout Greater Than 0: Enforces a Channel Limit

When `channelCheckoutTimeout > 0`, `channelCacheSize` becomes **the limit on channels leased per connection**. If all of those channels are in use, subsequent threads wait until a channel is returned or the timeout expires, at which point an `AmqpTimeoutException` may be thrown.

- `channelCacheSize=10`, `channelCheckoutTimeout=2_000 ms`.
- 30 concurrent tasks attempt to borrow channels on that connection.
- At most 10 channels are granted under the limit; the remaining tasks must wait, or fail with a timeout after 2 seconds.

| Configuration | Scenario with 30 concurrent operations | Trade-off |
| --- | --- | --- |
| `size=10`, `timeout=0` | Can open more than 10 channels; retains at most 10 idle channels | Less waiting, but prone to constant channel creation/closure |
| `size=10`, `timeout=2s` | At most 10 channels on the connection; remaining tasks wait | Prevents channel explosion, but can increase latency |
| `size=40`, `timeout=2s` | Room for more concurrent tasks | Higher broker and JVM resource consumption |

Spring AMQP maintains separate caches for **transactional** and **non-transactional** channels. Do not estimate demand solely from the number of HTTP threads; also account for listener concurrency, transaction requirements, request/reply, and outstanding publisher confirms.

## 6. Spring Boot Configuration via `application.yml`

When `spring-boot-starter-amqp` is added, Spring Boot usually creates `CachingConnectionFactory`, `RabbitTemplate`, and the appropriate listener components. In typical cases, **setting properties** is sufficient:

```yaml
spring:
  application:
    name: orders-service

  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /
    # Use SPRING_RABBITMQ_USERNAME/PASSWORD in real environments.

    cache:
      connection:
        mode: channel
      channel:
        size: 32
        checkout-timeout: 3s

    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 6
        prefetch: 20
```

| Property | Meaning |
| --- | --- |
| `spring.rabbitmq.cache.connection.mode` | `channel`/`connection` mode; keep `channel` if using `RabbitAdmin` auto-declare |
| `spring.rabbitmq.cache.channel.size` | Number of idle channels retained, or max channels per connection when `timeout > 0` |
| `spring.rabbitmq.cache.channel.checkout-timeout` | Wait duration when no idle channel is available; `0s` disables capping active channels by cache size |
| `spring.rabbitmq.publisher-confirm-type` | `correlated` to correlate publisher confirms with individual sends |
| `spring.rabbitmq.publisher-returns` | Enables callbacks for unroutable messages |
| `spring.rabbitmq.template.mandatory` | Instructs RabbitMQ to return unroutable messages |
| `spring.rabbitmq.listener.simple.concurrency` | Starting number of consumers for the simple listener container |
| `spring.rabbitmq.listener.simple.max-concurrency` | Maximum number of consumers when the container scales up |
| `spring.rabbitmq.listener.simple.prefetch` | Limit on unacked deliveries issued to a consumer |

Values like cache 32, 3 seconds, and concurrency 2–6 are illustrative only; tune them with metrics. Never commit passwords to Git. In deployed environments, use `SPRING_RABBITMQ_USERNAME` and `SPRING_RABBITMQ_PASSWORD`.

**Distinguishing `acknowledge-mode: auto`:** For a **Spring AMQP listener container**, `AUTO` means the container automatically acks **after the handler finishes without error** (and handles errors per policy). It does not mean the same thing as `autoAck=true` in the native RabbitMQ Java Client.

## 7. Self-Contained Example: Topology, Publisher, and Consumer

An ordering system has a topic exchange `orders.events` and a quorum queue `billing.orders`. Define them as Spring beans so `RabbitAdmin` auto-declares them when a connection becomes ready.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTopologyConfig {

    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable("billing.orders")
                .quorum()
                .build();
    }

    @Bean
    Binding billingBinding(Queue billingQueue,
                           TopicExchange ordersExchange) {
        return BindingBuilder.bind(billingQueue)
                .to(ordersExchange)
                .with("orders.created");
    }
}
```

These three beans are **topology definitions**, not three connections. Spring Boot supports creating an `AmqpAdmin`/`RabbitAdmin` bean to declare them once connected; the `spring.rabbitmq.dynamic` property controls automatic admin creation (enabled by default when auto-configuration conditions are met).

If the `billing.orders` queue already exists as a `classic` queue, redeclaring it as `quorum` can cause `406 PRECONDITION_FAILED`. Caching cannot convert an existing queue to a new type; use a dedicated vhost for experiments.

### 7.1. Publisher Using `RabbitTemplate`

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.events",
                "orders.created",
                "orderId=" + orderId);
    }
}
```

`RabbitTemplate` obtains channels from the Spring-managed connection factory; there is no need to call `new ConnectionFactory()`, `newConnection()`, or `createChannel()` on every publish. The example payload is a plain string; in real systems, define a consistent event format and message converter.

### 7.2. Consumer Using `@RabbitListener`

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {

    @RabbitListener(queues = "billing.orders")
    public void onOrderCreated(String payload) {
        // Synchronous demo processing. Production requires transactions and idempotency.
        System.out.println("Billing received: " + payload);
    }
}
```

A listener container typically holds channels for the **lifetime of the consumers**, rather than borrowing and returning them per message like a short-lived publish operation. With `concurrency=2`, two consumers typically require two channels. If the listener scales up to six consumers, channel demand grows accordingly.

Therefore, when checkout timeout is enabled, account for channels held by **running listeners** plus channels needed by **publishers**, request/reply, and other AMQP tasks. Never call `channel.close()` from a handler to close a channel owned by a listener container.

## 8. Java Configuration Without Spring Boot Auto-Configuration

When using the Spring Framework directly without relying on Spring Boot auto-configuration, you can declare the factory explicitly:

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class StandaloneRabbitConfig {

    @Bean
    CachingConnectionFactory connectionFactory() {
        CachingConnectionFactory factory =
                new CachingConnectionFactory("localhost");
        factory.setPort(5672);
        factory.setUsername("app-user");
        factory.setPassword("replace-with-secret");
        factory.setChannelCacheSize(32);
        factory.setChannelCheckoutTimeout(3_000); // milliseconds
        return factory;
    }
}
```

This is an **alternative approach**, not configuration to add on top of a Spring Boot setup that already uses auto-configuration. Once you define a custom `CachingConnectionFactory` bean in Spring Boot, the framework may skip creating the default factory, and `spring.rabbitmq.*` properties will no longer bind to the factory the same way. You must ensure security, connection settings, and bean lifecycle yourself.

Do not create a new factory for each HTTP request or each message. The factory must be managed as a long-lived singleton bean in the `ApplicationContext`.

## 9. Sizing the Cache Based on Load

Suppose a service has:

- Two listeners, scaling up to six consumers under higher load.
- Twelve concurrent requests needing to publish.
- Several pending publisher confirms, preventing publish channels from being immediately returned for reuse.

With `channelCacheSize=8` and `channelCheckoutTimeout=3s`, the per-connection channel limit is easily hit, forcing publish requests to wait or time out. Increasing cache size helps if channel starvation is the real cause; however, channels still consume broker and JVM resources, so do not increase it indefinitely.

Tuning procedure:

1. Measure consumer count, concurrent publish operations, channel hold duration, and outstanding publisher confirms.
2. Check whether checkout timeout is greater than 0: `0` mainly affects the idle cache; `>0` also caps active leased channels.
3. Observe channel open/close rates on RabbitMQ and publish latency.
4. Increase the size moderately, then re-measure latency, throughput, timeouts, and broker resources.
5. If performance remains low, check network, resource alarms, handler speed, prefetch, and routing; do not blame every bottleneck on the channel cache.

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Channels continuously created/closed | Idle cache too small or channels failing | `channelCacheSize`, error logs, concurrent publishes |
| `AmqpTimeoutException` when borrowing a channel | Checkout timeout enabled and channel limit exhausted | Listener concurrency, pending publisher confirms |
| Many TCP connections | Using `CONNECTION` mode, separate publisher connection, or many replicas | Cache mode, connection names, instance count |
| Broker reports too many channels | High concurrency or manual channel leaks | `channel_max`, manual `createChannel()` calls |
| Listeners don't receive messages after restart | Broker not ready, incomplete recovery/topology | Logs, `RabbitAdmin`, user permissions, vhost |

## 10. Observing the Cache at Runtime

`CachingConnectionFactory#getCacheProperties()` exposes metrics to diagnose channel churn. In `CHANNEL` mode, common keys include:

| Key | Meaning |
| --- | --- |
| `cacheMode` | Current cache mode |
| `connectionName` | Connection name to match in RabbitMQ Management UI |
| `localPort` | Local port of the connection when available |
| `channelCacheSize` | Configured cache size |
| `idleChannelsNotTx` | Number of idle non-transactional channels |
| `idleChannelsTx` | Number of idle transactional channels |
| `idleChannelsNotTxHighWater` | Peak number of idle non-transactional channels |
| `idleChannelsTxHighWater` | Peak number of idle transactional channels |

Example inspecting the cache in Spring Boot:

```java
import java.util.Properties;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

@Component
public class RabbitCacheInspector implements ApplicationRunner {
    private final CachingConnectionFactory connectionFactory;

    public RabbitCacheInspector(CachingConnectionFactory connectionFactory) {
        this.connectionFactory = connectionFactory;
    }

    @Override
    public void run(ApplicationArguments args) {
        Properties cache = connectionFactory.getCacheProperties();
        System.out.println("RabbitMQ channel cache: " + cache);
    }
}
```

The example prints state at startup; it does not reflect peak load. In production, collect metrics periodically via your monitoring system and correlate them with the **Connections** and **Channels** tabs in the RabbitMQ Management UI. When using multiple factories, set connection names to tell them apart.

Do not conclude there is a channel shortage solely because `idleChannelsNotTx=0`: the application may never have needed a channel yet, or all channels may currently be busy. Look simultaneously at active channels, open/close rates, and checkout errors.

## 11. Publisher Confirms and Consumer Acknowledgements

Caching only optimizes **connection and channel usage**. It does not guarantee a message is processed once, nor does it replace publisher confirms or consumer acknowledgements.

### 11.1. Publisher Confirms and Returns

With `publisher-confirm-type: correlated`, Spring AMQP wraps channels with confirm tracking and correlates confirms back to publish calls. Channels with **outstanding confirms** cannot be freely reused before results are handled. Consequently, high publisher load with pending confirms can push channel usage higher than the instantaneous number of in-flight publish calls.

If `publisher-returns: true` and `template.mandatory: true` are enabled, the application can receive messages that could not be routed to any queue. A **publisher confirm** indicates the broker accepted the publish under its confirm semantics; it does not by itself prove the message landed in the expected destination queue.

For critical data, combine an outbox, controlled retries, and idempotency. A disconnect between sending and receiving the confirm can leave the producer uncertain whether the broker persisted the message.

### 11.2. Consumer Ack

A `@RabbitListener` with `acknowledge-mode: auto` is acked by the container after the handler method succeeds. If the connection drops before the ack is recorded, the broker can redeliver the message. Business state-changing operations should be idempotent using an `eventId` or a durable key.

Consumer channels are normally held long-term by the listener container over the consumer lifecycle. If manual ack is desired, configure `AcknowledgeMode.MANUAL` and ack/nack on the exact channel and exact `deliveryTag` of the current delivery.

### 11.3. When to Separate Producer and Consumer Connections?

When RabbitMQ triggers memory/disk alarms, the broker can block connections to throttle publishing. If the same connection is shared by producers and consumers, blocking can disrupt consumer activity. Spring AMQP supports using a **separate publisher connection**, e.g. via `RabbitTemplate.setUsePublisherConnection(true)` in supported versions.

Carefully consider cases where producers participate in the same transaction/channel as consumers. Splitting connections is an operational choice based on measurements, not a mandatory setting for every application.

## 12. Connection Recovery, Topology, and Errors Caching Cannot Fix

Spring AMQP provides its own recovery mechanism when the broker connection drops. `CachingConnectionFactory` and listener containers manage re-establishing connections/channels; `RabbitAdmin` can redeclare eligible topology beans once connected again.

The native Java Client also has **automatic recovery**, but Spring AMQP normally **disables this feature on the native client** to prevent two recovery layers from competing. Do not manually re-enable native `setAutomaticRecoveryEnabled(true)` in Spring Boot assuming two recovery mechanisms running simultaneously will be safer.

In `CHANNEL` mode, `RabbitAdmin` supports redeclaring `Queue`, `Exchange`, and `Binding` beans when the connection is re-established. The same auto-declaration mechanism is not supported identically in `CONNECTION` mode.

Errors that still require real fixes:

- `404 NOT_FOUND`: queue/exchange does not exist, wrong name, or wrong vhost.
- `406 PRECONDITION_FAILED`: resource already exists with incompatible properties; requires topology adjustment/migration.
- `403 ACCESS_REFUSED`: account lacks permission for the operation.
- Messages published during a connection failure or lost confirm: require handling uncertain state, retries, and idempotency.

Increasing cache size will not fix a queue declared with the wrong type, grant missing vhost permissions, or make the broker recover a message that never arrived.

## 13. Common Mistakes

| Mistake | Consequence | Solution |
| --- | --- | --- |
| Assuming `channelCacheSize=5` always means at most 5 channels | With timeout 0, more than 5 can still be opened | Check `channelCheckoutTimeout` as well |
| Enabling timeout with cache smaller than concurrency demand | Operations wait, `AmqpTimeoutException` | Count listeners, publishers, and pending confirms |
| Choosing `CacheMode.CONNECTION` while relying on `RabbitAdmin` auto-declare | Topology is not declared as expected | Keep `CHANNEL` or change bootstrap approach |
| Creating a factory per request | Loses all reuse benefits | Use a singleton bean |
| Forgetting to close a directly borrowed channel | Channel leaks and may exhaust the pool when capped | Use `finally`/try-with-resources on the channel proxy |
| Sharing a native `Channel` across multiple publisher threads | Risk of protocol errors or inconsistent state | Use `RabbitTemplate` or separate channels |
| Assuming caching guarantees exactly-once delivery | Lost confirms and redeliveries can still happen | Use confirms, acks, retries, outbox, and idempotency |
| Deleting a queue to clear `406` | Risk of losing messages | Investigate mismatch and perform controlled migration |

## 14. Hands-On Lab: Observing Channel Reuse

**Preparation:** A test RabbitMQ broker at `localhost:5672`, Spring Boot with `spring-boot-starter-amqp`, an account with permissions in a test vhost, and RabbitMQ Management UI for observation. Use test queue names and never perform error-inducing operations on production queues.

### Part A — Observing `CHANNEL` Mode

1. Run Spring Boot in `channel` mode with default cache size or `size: 25`, `checkout-timeout: 0s`.
2. Declare the topology from Section 7; verify the exchange, queue, and binding appear in the Management UI.
3. Send about 100 events via `OrderPublisher.publishCreated(...)`.
4. Watch connection/channel counts and channel creation rate. Explain why 100 publishes do not translate into 100 TCP connections.

### Part B — Cache Size With and Without Timeout

1. Send messages from multiple concurrent threads; record channel counts and latency.
2. Set `size: 2`, `checkout-timeout: 0s`; verify open channels can exceed 2 while the idle cache remains small.
3. Change to `size: 2`, `checkout-timeout: 2s`; increase load and observe latency or `AmqpTimeoutException` if held channels exceed capacity.
4. Gradually raise `size` based on consumer/publisher counts, and re-measure throughput, latency, and broker resources.

### Part C — Listener Concurrency and Recovery

1. Enable `@RabbitListener` with two consumers; observe the channels held while consumers are active.
2. Increase concurrency when there is a large enough backlog and observe the effect on channel usage.
3. In a **test vhost**, explore `CONNECTION` mode and observe the TCP connection count; explain why you should not rely on `RabbitAdmin` auto-declare in this mode.
4. Restart the test broker and verify connections and listeners recover; confirm unacked messages may be redelivered.

**Passing criteria:** You distinguish connections from channels, demonstrate `channelCacheSize` is not a hard limit when timeout is 0, explain why listeners hold channels long-term, and understand how caching relates to `RabbitAdmin` and recovery.

## 15. Self-Check Questions

1. Why is creating a TCP connection for every `convertAndSend(...)` call inefficient?
2. Why can an application have few connections yet many channels?
3. Do `channelCacheSize=10` and `checkout-timeout=0` block the 11th concurrent publisher from obtaining a channel?
4. When `channelCheckoutTimeout=2s` and no idle channel is available, what error can the application encounter?
5. Why does the number of `@RabbitListener` consumers affect channel capacity calculations?
6. Is `connectionCacheSize` in `CONNECTION` mode a cap on total connections?
7. Why should a Spring Boot app relying on `RabbitAdmin` keep `CHANNEL` mode?
8. After a `406 PRECONDITION_FAILED` error, does increasing cache size fix it?
9. What is the difference between publisher confirms, consumer acks, and channel caching?
10. Which metrics should be watched when the broker exhibits channel churn?

## References

- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, the two cache modes, cache size/timeout, statistics, and publisher connections.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): property names for connection and channel caching.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin` and automatic topology declaration.
- [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `RabbitTemplate`, confirms/returns, and channel lifecycle.
- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): reconnection, topology redeclaration, and listener recovery.

**Remember:** `CachingConnectionFactory` lets Spring Boot **reuse connections and channels**, cutting resource allocation overhead. In `CHANNEL` mode with a timeout of 0, `channelCacheSize` is the maximum number of idle channels retained, not a cap on active channels. Tune according to real load, keep topology consistent, and use confirms, acknowledgements, and idempotency to protect data.

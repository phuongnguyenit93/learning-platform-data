# Spring ConnectionFactory and RabbitMQ Java Client ConnectionFactory

When programming with Spring AMQP, you will encounter **two types named `ConnectionFactory`**: a class from RabbitMQ's official Java library and an interface from Spring AMQP. Both participate in connecting to the broker, but they are **not in the same package, not the same data type, and cannot be swapped directly for each other**. Distinguishing the two classes helps avoid import errors, misconfiguring `RabbitTemplate` or `@RabbitListener`, creating too many connections, and conflicting recovery mechanisms.

This lesson belongs to the **Connections and Channels** chapter of the **SPRING_AMQP** module. The topic lays the foundation for sending messages with `RabbitTemplate`, receiving via `@RabbitListener`, declaring exchanges/queues/bindings, and building asynchronous flows with publisher confirms, consumer acknowledgements, retries, dead-lettering, transactions, and system observability.

## 1. Two ConnectionFactories at Two Layers

| Criterion | RabbitMQ Java Client | Spring AMQP |
|---|---|---|
| Full name | `com.rabbitmq.client.ConnectionFactory` | `org.springframework.amqp.rabbit.connection.ConnectionFactory` |
| Kind | Class from the `amqp-client` library | Interface from the `spring-rabbit` module |
| Responsibility | Creates actual AMQP 0-9-1 connections; configures host/port, vhost, credentials, TLS, timeouts, heartbeat, and native options. | Provides connections for Spring components; concrete implementations also manage/cache connections, channels, and their lifecycle. |
| Acquiring a connection | `newConnection()` | `createConnection()` |
| Returned connection type | `com.rabbitmq.client.Connection` | `org.springframework.amqp.rabbit.connection.Connection` (wrapper around native connection) |
| Underlying channel used | `com.rabbitmq.client.Channel` | `createChannel(boolean transactional)` returns `com.rabbitmq.client.Channel` |
| Where is it used? | Plain Java Client applications, or lower-level configuration for Spring. | `RabbitTemplate`, `RabbitAdmin`, listener containers, Spring integrations. |
| Common choices | `com.rabbitmq.client.ConnectionFactory` | `CachingConnectionFactory`, as well as `PooledChannelConnectionFactory`, `ThreadChannelConnectionFactory` |

**Key takeaway:** `RabbitTemplate`'s constructor accepts a **Spring `ConnectionFactory`**, such as `CachingConnectionFactory`. Passing `com.rabbitmq.client.ConnectionFactory` directly causes a type mismatch error. If you need to customize the native client, **wrap the native factory** inside a Spring factory.

```mermaid
flowchart TB
    APP["Spring Boot application"] --> T["RabbitTemplate"]
    APP --> L["@RabbitListener / listener container"]
    APP --> A["RabbitAdmin"]
    T --> F["Spring ConnectionFactory"]
    L --> F
    A --> F
    F --> C["CachingConnectionFactory"]
    C --> N["RabbitMQ Java Client ConnectionFactory"]
    N --> TCP["Native Connection (TCP / AMQP 0-9-1)"]
    TCP --> CH1["Channel #1"]
    TCP --> CH2["Channel #2"]
    CH1 --> MQ["RabbitMQ broker"]
    CH2 --> MQ
```

A `CachingConnectionFactory` actually relies on the RabbitMQ Java Client under the hood to open connections to the broker. Spring adds lifecycle management, channel management/caching, support for Spring components, and framework recovery mechanisms. Conversely, the native factory **does not automatically create Spring beans, `RabbitTemplate`, or listener containers**.

## 2. Connections and Channels: Understanding Before Choosing a Factory

An **AMQP connection** is a long-lived TCP connection to the broker with authentication, virtual host, heartbeat, and I/O processors. An **AMQP channel** is a logical communication session running over a connection; publishing, consuming, ACK/NACK, publisher confirms, and many topology operations are performed on a channel.

| Connection | Channel |
|---|---|
| Opened via `ConnectionFactory.newConnection()` in Java Client or managed by Spring. | Opened from a connection via `createChannel()` / `createChannel(false)`. |
| Carries TCP/TLS, authentication, socket, and I/O thread overhead. | Lighter than a TCP connection, yet still consumes resources on both client and RabbitMQ. |
| One connection can serve multiple channels. | Delivery tags, publisher confirm sequence numbers, and transaction state are scoped to a channel. |
| Losing a connection typically renders all channels on it unusable. | A channel-level error can close the channel without necessarily closing the entire connection. |

```mermaid
flowchart LR
    S["Application"] --> C["1 TCP / AMQP connection"]
    C --> C1["Channel 1: publish"]
    C --> C2["Channel 2: consumer A"]
    C --> C3["Channel 3: consumer B"]
    C1 --> B["Broker"]
    C2 --> B
    C3 --> B
```

**Do not open a new connection for every message.** Doing so increases socket count, handshake overhead, broker load, and latency. Also **do not share a single `com.rabbitmq.client.Channel` instance for multiple threads to publish concurrently** without proper synchronization: the RabbitMQ Java Client recommends avoiding sharing channels across multiple threads because frames can interleave, causing protocol errors or skewed publisher confirms. `RabbitTemplate` combined with a Spring connection factory typically handles borrowing/returning channels for normal call flows.

## 3. Spring Boot: In Most Cases Only One Factory Needs Configuration

For a single broker or a single virtual host, Spring Boot typically auto-configures a `CachingConnectionFactory` when the RabbitMQ AMQP 0-9-1 starter is present. In Spring Boot 3.x, the typical starter is `spring-boot-starter-amqp`; in Spring Boot 4.x, it is `spring-boot-starter-rabbitmq`. Use the starter that matches the Boot version in your project.

Example Maven dependency for **Spring Boot 3.x**:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Configuration for RabbitMQ running locally:

```yaml
# src/main/resources/application.yml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    requested-heartbeat: 30s
    connection-timeout: 5s
    cache:
      channel:
        size: 25
```

`spring.rabbitmq.requested-heartbeat` is the suggested heartbeat interval for the connection; `connection-timeout` is the limit for establishing the TCP connection, **not** the time allowed for a consumer to process a message. By default, RabbitMQ typically allows the `guest` account to log in only over loopback, so this configuration is intended for development environments.

Publisher using the Spring-managed `RabbitTemplate`:

```java
package com.example.orders;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String payload) {
        rabbitTemplate.convertAndSend(
                "orders.events", "order.created", payload);
    }
}
```

Consumer receiving from a queue:

```java
package com.example.orders;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventConsumer {

    @RabbitListener(queues = "orders.created.q")
    public void consume(String payload) {
        System.out.println("Received: " + payload);
    }
}
```

For both snippets to work, the `orders.events` exchange, the `orders.created.q` queue, and the `order.created` binding key must exist in the connected virtual host. You can declare them using `DirectExchange`, `Queue`, and `Binding` beans so `RabbitAdmin` declares them on the broker. **Merely configuring a connection factory does not create any topology automatically.**

## 4. Creating a Spring CachingConnectionFactory Manually

When you need to manage the Spring factory bean yourself instead of relying on auto-configuration, you can configure it directly:

```java
package com.example.orders.config;

import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RabbitConnectionsConfig {

    @Bean
    public CachingConnectionFactory connectionFactory() {
        CachingConnectionFactory factory =
                new CachingConnectionFactory("localhost", 5672);
        factory.setUsername("guest");
        factory.setPassword("guest");
        factory.setVirtualHost("/");
        factory.setChannelCacheSize(25);
        factory.setConnectionNameStrategy(cf -> "orders-service");
        return factory;
    }
}
```

The return type is an implementation of **Spring `ConnectionFactory`**. The connection name from `setConnectionNameStrategy(...)` can appear in the RabbitMQ Management UI to distinguish applications and environments; this name is for monitoring, not a unique technical ID for the HTTP API.

When an application provides its own Spring factory bean, Spring Boot generally skips creating the default factory. Properties under `spring.rabbitmq.*` might not automatically apply to a bean created manually as in the example above; configure credentials, vhost, TLS, timeouts, and caching completely through properties in a real application.

**Do not hardcode passwords in production deployments.** Use Spring configuration properties, environment variables, or a secret manager. Also, do not enable multiple `connectionFactory` beans with the same name from multiple sample configuration classes; each example in this lesson is an **alternative configuration approach**.

## 5. Customizing the RabbitMQ Java Client and Wrapping It with Spring

Some requirements call for fine-grained tuning of the native client, such as connection timeout, heartbeat, TLS, sockets, or client properties. In that case, **create `com.rabbitmq.client.ConnectionFactory` first**, then pass it to the `CachingConnectionFactory` constructor. Use the fully qualified name of the native class to avoid import conflicts.

```java
package com.example.orders.config;

import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class NativeRabbitBridgeConfig {

    @Bean
    public CachingConnectionFactory connectionFactory() {
        // Native: com.rabbitmq.client.ConnectionFactory.
        com.rabbitmq.client.ConnectionFactory nativeFactory =
                new com.rabbitmq.client.ConnectionFactory();
        nativeFactory.setHost("localhost");
        nativeFactory.setPort(5672);
        nativeFactory.setUsername("guest");
        nativeFactory.setPassword("guest");
        nativeFactory.setVirtualHost("/");
        nativeFactory.setRequestedHeartbeat(30);  // unit: seconds
        nativeFactory.setConnectionTimeout(5_000); // unit: milliseconds
        nativeFactory.setAutomaticRecoveryEnabled(false);

        // Spring: org.springframework.amqp.rabbit.connection.ConnectionFactory.
        CachingConnectionFactory springFactory =
                new CachingConnectionFactory(nativeFactory);
        springFactory.setChannelCacheSize(25);
        springFactory.setConnectionNameStrategy(cf -> "orders-native-bridge");
        return springFactory;
    }
}
```

This is an **alternative configuration** to section 4—do not place both sample classes into the same application with the same bean name. From here, Spring has a valid factory to inject into `RabbitTemplate`, listener containers, or `RabbitAdmin`. Those components remain managed by Spring, even though physical connections are opened by the Java Client factory underneath.

Calling `setAutomaticRecoveryEnabled(false)` is written explicitly so learners understand that **Spring owns recovery** for these connections. Modern Spring AMQP versions automatically disable native auto-recovery in `CachingConnectionFactory`, yet you should not re-enable it manually because doing so can create two overlapping recovery mechanisms. If you actually use the Java Client **outside Spring**, native recovery follows its own rules as described in section 8.

A special scenario involves multiple vhosts or brokers: you can create two Spring factories from two different native factories, but you must attach the right `@Qualifier` to each `RabbitTemplate`, `RabbitAdmin`, and listener container. **Choosing a connection factory does not automatically select the admin that declares resources**; topology configuration must also be bound to the right broker/vhost.

## 6. How Using Plain RabbitMQ Java Client Differs

For plain Java applications without Spring, `com.rabbitmq.client.ConnectionFactory` is the primary object. You must open/close connections and channels yourself and orchestrate publishers, consumers, acknowledgements, publisher confirms, and recovery:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class PlainRabbitPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setUsername("guest");
        factory.setPassword("guest");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Only used to create topology in a test environment.
            channel.exchangeDeclare("orders.events", "direct", true);
            channel.queueDeclare(
                    "orders.created.q", true, false, false, null);
            channel.queueBind(
                    "orders.created.q", "orders.events", "order.created");

            byte[] body = "order-created:1001"
                    .getBytes(StandardCharsets.UTF_8);
            channel.basicPublish(
                    "orders.events", "order.created",
                    MessageProperties.PERSISTENT_TEXT_PLAIN, body);
        }
    }
}
```

In the plain Java example, `newConnection()` returns `com.rabbitmq.client.Connection`, `createChannel()` returns `com.rabbitmq.client.Channel`, and `try-with-resources` closes the **physical** resources after execution finishes. The example only simulates **a short-lived program**; you should not use this same pattern of opening a new connection/channel for **every message** in a long-lived service.

In Spring, you normally **do not need** to call those APIs in business logic: `RabbitTemplate` and listener containers borrow connections/channels from the Spring factory. If you need to operate on a native `Channel` in special situations, use Spring's supported channel management mechanism and return it properly rather than creating connections via the native factory inside a business method.

**A successful send call does not mean the broker has confirmed the message.** Both `basicPublish(...)` and `RabbitTemplate.convertAndSend(...)` require an appropriate publisher confirm/returns strategy if the business logic needs to know message delivery status. Persistent messages also do not replace the need for durable queues, proper bindings, and failure handling.

## 7. Spring Connection/Channel Caching: Understanding Parameters Accurately

`CachingConnectionFactory` has two main modes:

| Mode | Behavior | Recommendation |
|---|---|---|
| `CacheMode.CHANNEL` (default) | Usually maintains **one shared connection**; borrows and returns channels to the cache. Transactional and non-transactional channels have separate caches. | Suitable for most `RabbitTemplate` and listener container usages. |
| `CacheMode.CONNECTION` | Each `createConnection()` call may use a different connection or take an idle connection from the cache; channels are also cached. | Intended for special connection needs. Not suitable for `RabbitAdmin` auto-declaring topology via the default mechanism. |

### 7.1. `channelCacheSize` Is the Number of Idle Channels Retained

By default, `setChannelCacheSize(25)` only sets the number of **idle channels that can be retained in the cache**; it **does not inherently cap the number of concurrently open channels**. When load increases, Spring can open additional channels beyond the cache, then close excess channels that exceed the available cache slots when returned.

If you need to cap the number of concurrently borrowed channels, set `setChannelCheckoutTimeout(...)` **greater than 0**. Once all allowed channels are in use and none are idle, requests may wait up to the timeout. Exceeding the timeout can throw `AmqpTimeoutException`. Setting the timeout too small can cause errors under traffic spikes; measure concurrency and actual processing time.

```java
CachingConnectionFactory factory =
        new CachingConnectionFactory("localhost");
factory.setChannelCacheSize(25);           // cache size
factory.setChannelCheckoutTimeout(2_000);  // milliseconds
```

In `CacheMode.CONNECTION`, `setConnectionCacheSize(...)` only adjusts the number of **idle connections** retained and does not automatically cap total connections. If you need to limit active connections in this mode, see `setConnectionLimit(...)`. Do not enable this mode just to "speed things up" without performance evidence.

### 7.2. Who Is Responsible for Closing Channels?

When using `RabbitTemplate` and listener containers, Spring manages borrowing and returning channels; you do not need to call `close()` in each business method. When borrowing a channel manually from `CachingConnectionFactory`, you still must close/return it according to Spring's contract so it is returned to the cache if space permits. `Channel.close()` on a Spring-provided wrapper can be a **logical close**; it differs from immediately closing the physical Java Client channel.

Several signs to monitor when tuning:

- Number of open connections and channels in the RabbitMQ Management UI.
- Idle channels and high-water mark in `CachingConnectionFactory.getCacheProperties()` or via appropriate metrics/JMX mechanisms.
- `AmqpResourceNotAvailableException` when the broker has reached its channel limit, or `AmqpTimeoutException` when waiting for a channel times out.
- Connection blocked/unblocked events when the broker runs low on memory or disk space; blocking can affect publishers and consumers sharing the connection.

With publishers and consumers in the same application, there are cases where a **separate publisher connection** is needed to reduce the impact of broker resource alarms on consumers. This is an architectural choice made after operational measurement; also consider transactions and how publisher confirms are used.

## 8. Recovery: Do Not Enable Two Self-Recovery Layers Simultaneously

The RabbitMQ Java Client has built-in automatic recovery for connections, channels, consumers, and topology when used **directly**. However, this mechanism is not a silver bullet for all errors: initial connection failures must be handled by the application, misconfigured credentials cannot fix themselves, and channels closed due to protocol/semantic errors also cannot recover simply by reconnecting.

Spring AMQP has its own recovery mechanism for connections/channels managed by the framework. `RabbitAdmin` can **re-declare** `Queue`, `Exchange`, and `Binding` beans when a new connection is established after an outage. Therefore, in `CachingConnectionFactory`, you should not re-enable native `automaticRecoveryEnabled=true`: Spring and the client can compete for control of the same connection and produce errors during state transitions.

```mermaid
sequenceDiagram
    participant APP as RabbitTemplate / listener
    participant SPR as CachingConnectionFactory
    participant JAVA as RabbitMQ Java Client
    participant MQ as RabbitMQ broker
    APP->>SPR: Borrow connection / channel
    SPR->>JAVA: Request native connection
    JAVA->>MQ: Open TCP + AMQP
    MQ--xJAVA: Broker restart / network loss
    JAVA-->>SPR: I/O error / connection closed
    SPR->>JAVA: Recreate native connection when needed
    JAVA->>MQ: Reconnect
    Note over SPR,MQ: RabbitAdmin can re-declare topology beans
```

The connection recovery path **does not guarantee exactly-once processing**:

1. Publisher sent a message but lost the connection before receiving the publisher confirm: it is unknown whether the broker received it; resending may create duplicate messages.
2. Consumer committed to the DB but lost the connection before `basicAck`: the broker may redeliver the message when the consumer recovers.
3. Re-declaring a queue/exchange/binding does not mean previously published messages were durably persisted; that also depends on queue type, durability, persistence, and broker state.

For a reliable system, combine publisher confirms, returns for unroutable messages, consumer ACK/NACK, bounded retries, DLX/DLQ, transactions, and **idempotency** (for example, storing `eventId` with a unique constraint). When DB updates and message publishing must be consistent, consider the transactional outbox pattern.

If using the plain Java Client **without Spring**, you can use the client's automatic recovery mechanism following RabbitMQ's guide. However, you must also handle publisher confirms, indeterminate message states, and avoid implementing duplicate topology recovery alongside native recovery.

## 9. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `RabbitTemplate` does not accept `ConnectionFactory` in its constructor | Importing `com.rabbitmq.client.ConnectionFactory` instead of the Spring interface. | Use `org.springframework.amqp.rabbit.connection.ConnectionFactory` or `CachingConnectionFactory`. |
| IDE reports `ConnectionFactory` is ambiguous | Importing both classes/interfaces with the same name. | Keep one import and use the fully qualified name for the other. |
| Every message send opens a new TCP connection | Creating a native `ConnectionFactory` and calling `newConnection()` on every request. | Reuse the Spring factory and `RabbitTemplate`; do not open connections manually in business methods. |
| Unusual channel errors when multiple threads publish | Sharing a native `Channel` unsafely across threads. | Use `RabbitTemplate`/channel cache or a channel per thread with proper lifecycle management. |
| Out-of-channels error or `AmqpTimeoutException` | Exceeded broker limits, checkout timeout, high load, or channel leak. | Monitor cache stats, open channel count, and processing time; return channels properly and tune based on evidence. |
| `@RabbitListener` cannot find the queue | Wrong virtual host, wrong queue name, or topology not declared on the broker. | Check vhost, `RabbitAdmin`, exchanges/queues/bindings, and account permissions. |
| Queue declaration results in `PRECONDITION_FAILED` | A queue with the same name already exists with different attributes (durable, arguments, queue type, etc.). | Compare topology on the broker; perform a planned migration—do not arbitrarily delete queues with real data. |
| Unstable connections after broker restart | Both native client recovery and Spring recovery enabled simultaneously, or inappropriate backoff/timeout settings. | Let Spring manage recovery on `CachingConnectionFactory`; inspect connection and listener container logs. |
| RabbitMQ returns `ACCESS_REFUSED` | Incorrect username, password, vhost, or configure/write/read permissions. | Check credentials, permissions, and broker security policies. |
| Publisher is blocked, consumer appears stuck | Broker raised a resource alarm; parties sharing the connection may be affected. | Monitor blocked connections, memory/disk, and consider separating publisher/consumer connections appropriately. |

### Observing Reality in the RabbitMQ Management UI

When running the application with the default `CachingConnectionFactory`, open the RabbitMQ Management UI (e.g., `http://localhost:15672` when the Management plugin and port are enabled), then inspect **Connections** and **Channels**. Connection names generated by `setConnectionNameStrategy` help match connections to application instances. Channel counts can grow as workload increases, but typically you do not need a separate physical connection for every publish.

You can check on a machine with permission to execute `rabbitmqctl`:

```bash
rabbitmqctl list_connections name user vhost channels state
rabbitmqctl list_channels connection number consumer_count messages_unacknowledged
```

Supported field names can vary by RabbitMQ version; if a command reports a non-existent field, run `rabbitmqctl help list_connections` or `rabbitmqctl help list_channels` to view the corresponding fields. Channel/connection metrics should be read alongside publish, consume, confirm, ACK/NACK rates, and resource alarm indicators—do not infer reliability solely from a low connection count.

## 10. Hands-on Exercises

**Exercise 1 — Distinguish imports.** Create a variable of type `com.rabbitmq.client.ConnectionFactory` and try passing it directly into `new RabbitTemplate(...)`. Explain the type incompatibility error. Then wrap it with `new CachingConnectionFactory(nativeFactory)` and observe why it can be passed into `RabbitTemplate`.

**Exercise 2 — Java Client vs. Spring.** Use the plain Java program in section 6 to send an `order.created` message. Use `RabbitTemplate` to send a similar message to the same exchange. Verify both reach the target queue when the binding exists, then compare who owns connection/channel lifecycle in the two approaches.

**Exercise 3 — Inspect connection reuse.** Run the Spring application to send 100 messages in a test environment and observe the **Connections** and **Channels** tabs. Predict why the number of connections does not grow 100-fold. Try increasing concurrent publishers; explain why channel count may increase while the connection remains shared.

**Exercise 4 — Cache and limits.** Configure `channelCacheSize=2`, then test multiple concurrent publish operations; observe the channel count. Set `channelCheckoutTimeout > 0`, retry, and explain the condition under which a timeout occurs. Do not generate heavy load on a shared/production broker.

**Exercise 5 — Recovery on connection loss.** Run a listener on a durable queue and restart RabbitMQ in a test environment. Observe Spring reconnecting and `RabbitAdmin` re-declaring the required topology beans. Simulate disconnecting before a publisher confirm or consumer ACK; verify why idempotency is needed instead of assuming a message is processed only once.

**Exercise 6 — Changing the virtual host.** Change only the `virtual-host` of the Spring factory to another vhost. Check which exchanges, queues, and bindings exist in that vhost; explain why connecting to the new vhost **does not automatically migrate data** from the old vhost.

## 11. Self-Check

1. **Do the two `ConnectionFactory` types share the same type?** No. One is a native RabbitMQ class, the other is a Spring interface; `CachingConnectionFactory` wraps the native client.
2. **Which factory does `RabbitTemplate` accept?** Spring `ConnectionFactory`, usually `CachingConnectionFactory`.
3. **What does Spring's `createConnection()` return?** `org.springframework.amqp.rabbit.connection.Connection`, a wrapper managing the native connection.
4. **Can one TCP connection have multiple channels?** Yes. A channel is a logical communication stream running over a connection.
5. **Does `channelCacheSize=25` always cap total channels in use at 25?** No. By default it manages the number of idle channels retained; capping borrowed channels relates to `channelCheckoutTimeout > 0`.
6. **Should native recovery be enabled on a factory managed by Spring?** No. Spring has its own recovery mechanism and `RabbitAdmin` can re-declare resources.
7. **Does creating a `ConnectionFactory` mean exchanges, queues, and bindings already exist?** No. Topology must be declared via `RabbitAdmin`/appropriate APIs.
8. **Does connection recovery guarantee every message is processed exactly once?** No. Publisher confirms, consumer acknowledgements, bounded retries, and idempotent consumers are required.

**Remember:** `com.rabbitmq.client.ConnectionFactory` is the **protocol-layer factory** that creates actual AMQP connections; `org.springframework.amqp.rabbit.connection.ConnectionFactory` is **Spring's connection contract**; `CachingConnectionFactory` is the common implementation that manages connections and reuses channels. When writing Spring AMQP applications, let `RabbitTemplate`, `@RabbitListener`, and `RabbitAdmin` use the **Spring factory**, and configure the native factory underneath only when you genuinely need fine-grained client customization.

### References

- Spring AMQP — [Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html).
- Spring AMQP — [RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html).
- RabbitMQ — [Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide).
- Spring Boot — [Common Application Properties](https://docs.spring.io/spring-boot/reference/appendix/application-properties/index.html).

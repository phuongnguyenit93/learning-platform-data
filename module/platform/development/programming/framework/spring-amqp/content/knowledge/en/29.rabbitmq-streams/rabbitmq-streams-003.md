# spring-rabbit-stream and Environment Configuration

> **Chapter:** RabbitMQ Streams. In the **SPRING_AMQP** module, we have worked with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, and delivery confirmations. This lesson dives into **RabbitMQ Streams** integration using `spring-rabbit-stream` and `com.rabbitmq.stream.Environment`: connection configuration, stream declaration, producers, consumers, offsets, security, and application lifecycle.

## 1. Why Do We Need RabbitMQ Streams?

Suppose a system stores `OrderCreated`, `OrderPaid`, and `OrderCancelled` events. The inventory service needs to process new events, the analytics service needs to read the same data, and an audit job must **re-read** events from the past seven days. If you only use a standard work queue, ACKed messages normally disappear from the queue, making replay and multiple independent reader groups harder.

A **RabbitMQ Stream** is an **append-only** log where messages are written sequentially and retained until **retention** purges older segments. Consumers track an **offset** (read position) and can replay retained history. Streams fit event logs, replay, multiple consumer groups, and high throughput—they do not replace every use case of classic queues.

```mermaid
flowchart LR
    P[Order Producer] --> S[(orders.history Stream)]
    S --> A[Inventory Consumer<br/>offset A]
    S --> B[Analytics Consumer<br/>offset B]
    S --> C[Audit Reader<br/>replay from old offset]
```

| Characteristic | Traditional classic/quorum queue | RabbitMQ Stream |
| --- | --- | --- |
| Data model | Work queue | Append-only log, ordered within each stream |
| After successful processing | ACK typically removes the message from the queue | Message remains in the stream until retention purges it |
| Multiple independent reader groups | Typically requires multiple queues/bindings | Each group manages its own read position |
| Replay | Not a built-in queue capability | Re-read from retained offset/timestamp/`first` |
| Progress tracking | ACK/NACK/reject | Offset tracking |
| DLX, TTL, message priority | Available depending on queue type | **Does not support queue-style DLX/TTL/priority** |
| Protocol port | AMQP 0-9-1 typically 5672 | Stream protocol typically **5552**, TLS typically **5551** |

**Note:** a stream can also be declared as a `stream` queue type over AMQP 0-9-1 and bound to an exchange. However, the `spring-rabbit-stream` examples in this lesson use the **native Stream Java Client**, which has its own connection/protocol and offset API rather than standard queue consumer ACK/reject semantics.

## 2. Component Diagram and Dependencies

| Component | Role in integration |
| --- | --- |
| Broker plugin `rabbitmq_stream` | Enables the stream protocol and stream storage |
| `com.rabbitmq.stream.Environment` | Native client entry point: connections/metadata/TLS; creates producers, consumers, and stream creators |
| `RabbitStreamTemplate` | Spring API for sending messages to **one stream**; returns asynchronous results |
| `StreamListenerContainer` | Manages stream consumers and their lifecycle |
| `StreamRabbitListenerContainerFactory` | Creates containers for stream-backed `@RabbitListener`s |
| `StreamAdmin` | Provisions streams via native `StreamCreator`, ideal for stream-only apps |
| `RabbitTemplate` and `RabbitAdmin` | Traditional AMQP 0-9-1 tools operating over separate connections |

The `spring-rabbit-stream` library was introduced in **Spring AMQP 2.4**. With Maven and the matching dependency management/BOM:

```xml
<dependency>
    <groupId>org.springframework.amqp</groupId>
    <artifactId>spring-rabbit-stream</artifactId>
</dependency>
```

With Gradle:

```groovy
implementation 'org.springframework.amqp:spring-rabbit-stream'
```

Choose a `spring-rabbit-stream` version **from the same release line** as your other Spring AMQP artifacts. With Spring Boot, prefer the BOM-managed version. If your app uses both classic/quorum queues and Streams, you also need `spring-rabbit` and standard AMQP configuration. Spring Boot 3.x typically uses `spring-boot-starter-amqp`; RabbitMQ starter names changed in Spring Boot 4.x, so check your project's exact version.

### Enabling the Plugin on a Test Broker

```bash
rabbitmq-plugins enable rabbitmq_stream rabbitmq_stream_management
```

`rabbitmq_stream_management` adds management/observability UI features; `rabbitmq_stream` is the required plugin for the stream protocol. Ensure **5552/TCP** is reachable from the application; you can also open 5672 for `RabbitTemplate` and 15672 for the Management UI while practicing. A successful AMQP connection on 5672 **does not** prove the stream protocol on 5552 is ready.

```bash
# For isolated lab practice only.
docker run --rm --name rabbit-stream-lab \
  -p 5552:5552 -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management

# Second terminal:
docker exec rabbit-stream-lab rabbitmq-plugins enable \
  rabbitmq_stream rabbitmq_stream_management
```

When using a Docker bridge network, apps outside the container may need configured advertised hostnames/ports for the Stream listener because the client receives **metadata about which node hosts the leader/replica** and opens connections to that node. Port mapping alone may not suffice for all topologies. The default `guest/guest` account should only be used in local labs.

## 3. Understanding `Environment`

Here `Environment` is **`com.rabbitmq.stream.Environment`**, completely distinct from Spring Framework's `org.springframework.core.env.Environment` (which reads configuration properties). The Stream Environment manages **locator/metadata connections, producer/consumer connections, heartbeats, Netty resources, reconnection, and TLS configuration**.

```mermaid
flowchart TB
    E["Stream Environment Bean<br/>application lifetime"]
    E --> M[Metadata / Locator]
    E --> P[Producer]
    E --> C[Consumer]
    M --> R[RabbitMQ cluster metadata]
    P --> R
    C --> R
    E --> X[close on Spring shutdown]
```

Per RabbitMQ guidance, an application typically creates **one long-lived Environment** per connection target and closes it with `close()` on shutdown. Never create a new environment per HTTP request or per message: that spawns unnecessary connections, threads, buffers, and overhead.

### 3.1. Manual Bean Declaration

To take full control of configuration, you can define custom properties such as `demo.rabbit.stream.*`. These are **application-defined** properties, not recognized automatically by Spring Boot:

```yaml
demo:
  rabbit:
    stream:
      host: ${RABBIT_STREAM_HOST:localhost}
      port: ${RABBIT_STREAM_PORT:5552}
      username: ${RABBIT_STREAM_USER:guest}
      password: ${RABBIT_STREAM_PASSWORD:guest}
      virtual-host: ${RABBIT_STREAM_VHOST:/}
```

```java
import com.rabbitmq.stream.Environment;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class StreamEnvironmentConfig {
    @Bean(destroyMethod = "close")
    Environment streamEnvironment(
            @Value("${demo.rabbit.stream.host}") String host,
            @Value("${demo.rabbit.stream.port}") int port,
            @Value("${demo.rabbit.stream.username}") String username,
            @Value("${demo.rabbit.stream.password}") String password,
            @Value("${demo.rabbit.stream.virtual-host}") String virtualHost) {
        return Environment.builder()
            .host(host)
            .port(port)
            .username(username)
            .password(password)
            .virtualHost(virtualHost)
            .build();
    }
}
```

`@Bean(destroyMethod = "close")` ensures Spring closes the `Environment` when the ApplicationContext shuts down. If connecting to multiple clusters/vhosts with multiple Environments, distinguish them using bean names and `@Qualifier`. Never keep real secrets in source code or logs.

**Why not `CachingConnectionFactory`?** `org.springframework.amqp.rabbit.connection.CachingConnectionFactory` is for AMQP 0-9-1. The native Stream Client has its own connection/metadata model; Spring's stream templates and listeners must receive `com.rabbitmq.stream.Environment`.

### 3.2. Using Spring Boot Auto-Configuration

If your Spring Boot version provides Stream auto-configuration and `spring-rabbit-stream` is on the classpath, you can use these standard properties to let Boot create the Environment and template:

```yaml
spring:
  rabbitmq:
    stream:
      host: ${RABBIT_STREAM_HOST:localhost}
      port: ${RABBIT_STREAM_PORT:5552}
      username: ${RABBIT_STREAM_USER:guest}
      password: ${RABBIT_STREAM_PASSWORD:guest}
      virtual-host: ${RABBIT_STREAM_VHOST:/}
      name: orders.history
```

`spring.rabbitmq.stream.name` sets the default stream for Boot's auto-configured `RabbitStreamTemplate`. Some versions support `spring.rabbitmq.stream.ssl.enabled` and SSL bundles. If you need deeper customization (multiple URIs, resolvers, connection limits), define a custom Environment bean or use the builder customizers provided by your Boot version.

**Sections 3.1 and 3.2 are mutually exclusive alternatives.** Once you declare your own Environment and `RabbitStreamTemplate` beans, do not simultaneously copy auto-configuration snippets with unclear precedence. From section 5 onward, the code examples use the **manual bean approach**.

## 4. Key Options on `Environment.builder()`

| Option | Purpose | Notes |
| --- | --- | --- |
| `host`, `port` | Client entry node | Defaults to `localhost:5552` |
| `username`, `password`, `virtualHost` | Authentication and scope | Permissions must cover the vhost |
| `uri(...)` | Protocol/credential/host/vhost URI | `rabbitmq-stream://...` or TLS |
| `uris(...)` | Multiple entry nodes in one cluster | Supports failover; not multiple independent clusters |
| `addressResolver(...)` | Maps addresses returned in cluster metadata | Crucial in Kubernetes, NAT, proxy/LB setups |
| `rpcTimeout` | Wait time for metadata/management RPCs | Avoid setting too short when the broker is busy |
| `requestedHeartbeat` | Detects dead connections | Depends on network/GC; defaults around 60 seconds |
| `recoveryBackOffDelayPolicy` | Wait interval for connection recovery | Use backoff/jitter with multiple replicas |
| `topologyUpdateBackOffDelayPolicy` | Wait for topology updates when leader/replicas change | Not a business-message retry mechanism |
| `locatorConnectionCount` | Connections for metadata | Balance against URI count and load balancers |
| `maxProducersByConnection`, `maxConsumersByConnection` | Cap producers/consumers per connection | Not a cluster-wide total limit |
| `tls()`, `netty()` | TLS, certificates, Netty resources | If supplying custom executors/event loops, manage their lifecycle |

### Multiple Entry Nodes in a Cluster

```java
import com.rabbitmq.stream.Environment;
import java.util.List;

// URI only illustrates structure; never store real secrets in source.
Environment environment = Environment.builder()
    .uris(List.of(
        "rabbitmq-stream://service:secret@rabbit-1.internal:5552/%2f",
        "rabbitmq-stream://service:secret@rabbit-2.internal:5552/%2f",
        "rabbitmq-stream://service:secret@rabbit-3.internal:5552/%2f"))
    .build();
```

Virtual host `/` is percent-encoded as `%2f` in URIs. The client picks an entry node, queries metadata, and can redirect connections to the leader/replica. If the broker advertises hostnames that the client cannot resolve, simply adding more URIs will not fix it; configure `stream.advertised_host`/`stream.advertised_port` and DNS/networking properly.

### Address Mapping Behind a Load Balancer

```java
import com.rabbitmq.stream.Address;
import com.rabbitmq.stream.Environment;

Address gateway = new Address("rabbit-stream-gateway.internal", 5552);
Environment environment = Environment.builder()
    .host(gateway.host())
    .port(gateway.port())
    .addressResolver(originalAddress -> gateway)
    .build();
```

`addressResolver` only works if the gateway/proxy actually routes to the required stream leader/replica. Prefer configuring broker advertised addresses and DNS properly; mapping every node blindly to an arbitrary gateway can send producers/consumers to the wrong node.

### TLS and Security

TLS URIs use the `rabbitmq-stream+tls://` scheme with default port 5551. When configuring `Environment` manually, supply a Netty `SslContext` via `builder.tls().sslContext(...)`; trust a valid CA and verify hostnames against the addresses returned in broker metadata. `trustEverything()` is strictly for isolated development, never production.

With Spring Boot auto-config, check `spring.rabbitmq.stream.ssl.enabled` or SSL bundle support for your version. Enabling TLS under `spring.rabbitmq` for AMQP 0-9-1 **does not automatically** enable TLS for a manually created Stream `Environment`.

## 5. Provisioning Streams with `StreamAdmin`

Before publishing or consuming, the stream must exist. With the native Stream API, stream-only applications should declare streams via `StreamAdmin`, which can configure retention at creation time:

```java
import com.rabbitmq.stream.Environment;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.support.StreamAdmin;

@Configuration(proxyBeanMethods = false)
class StreamProvisioningConfig {
    @Bean
    StreamAdmin ordersStreamAdmin(Environment environment) {
        return new StreamAdmin(environment, creator -> {
            creator.stream("orders.history")
                .maxAge(Duration.ofDays(7))
                .create();
        });
    }
}
```

`StreamAdmin` uses the native `StreamCreator` instead of relying on an AMQP 0-9-1 connection. This matters: in an application with **only stream components**, declaring `Queue` beans for `RabbitAdmin` may **never trigger** because no AMQP connection is opened. Using `StreamAdmin` or provisioning streams via infrastructure/CLI is cleaner.

If your application also uses AMQP 0-9-1, you can declare the stream queue the traditional way:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;

@Bean
Queue ordersHistoryQueue() {
    return QueueBuilder.durable("orders.history")
        .stream() // x-queue-type=stream
        .build();
}
```

These two approaches are **alternatives** for creating the same stream—you do not need both simultaneously. With `RabbitAdmin`, ensure it is initialized and an AMQP connection triggers declaration; with `StreamAdmin`, ensure the broker has the Stream plugin/port 5552 enabled. In production, infrastructure can own provisioning while applications only publish/consume.

**Retention is not ACK:** `maxAge(Duration.ofDays(7))` means the broker retains the stream using **segment-level** cleanup, not deleting individual messages as consumers finish. A consumer stopped for more than seven days may **no longer** be able to replay the full history because older data was purged. To guarantee full replay, monitor consumer lag against your retention policy; you can also combine `maxLengthBytes`.

### Exchanges, Bindings, and Native Stream Publishers

A stream is still a `stream`-type queue in RabbitMQ and can be bound to exchanges just like a normal queue. For instance, an **AMQP 0-9-1** producer can send via `RabbitTemplate.convertAndSend("orders.events", "created", payload)` if the exchange binds to `orders.history`. However, **`RabbitStreamTemplate` sends directly to the stream name given in its constructor**, without taking an exchange or routing key on each `convertAndSend`.

In practice, for an event bus with many routing keys, you can use `RabbitTemplate` with exchanges/bindings, or design dedicated native stream producers per stream or super stream. Do not confuse the two APIs when migrating from queues to streams.

## 6. Producer: `RabbitStreamTemplate`

Create the template using the Spring-managed `Environment` and the provisioned stream:

```java
import com.rabbitmq.stream.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;

@Configuration(proxyBeanMethods = false)
class StreamPublisherConfiguration {
    @Bean("ordersStreamTemplate")
    RabbitStreamTemplate ordersStreamTemplate(Environment environment) {
        return new RabbitStreamTemplate(environment, "orders.history");
    }
}
```

`RabbitStreamTemplate` exposes `send(...)` and `convertAndSend(...)` methods returning `CompletableFuture<Boolean>`. Never assume calling the method means the broker accepted the message; observe the future and handle failures:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import org.springframework.stereotype.Service;

@Service
class OrderStreamPublisher {
    private final RabbitStreamTemplate template;

    OrderStreamPublisher(
            @Qualifier("ordersStreamTemplate")
            RabbitStreamTemplate template) {
        this.template = template;
    }

    CompletableFuture<Void> publishOrderEvent(String json) {
        return template.convertAndSend(json)
            .orTimeout(10, TimeUnit.SECONDS)
            .thenApply(confirmed -> {
                if (!Boolean.TRUE.equals(confirmed)) {
                    throw new IllegalStateException(
                        "Stream publish not confirmed");
                }
                return null;
            });
    }
}
```

`orTimeout(...)` only bounds how long the **application waits for a result**—on timeout, it does not prove the broker failed to persist the message. Uncertain publisher outcomes after timeouts or disconnects must be handled with **stable event IDs, backoff retries, an outbox if needed**, and idempotent consumers. A successfully completed `CompletableFuture<Boolean>` reflects the Stream API publish confirmation, **not** that a `@RabbitListener` has finished processing it.

`RabbitStreamTemplate` uses two conversion layers:

1. `MessageConverter` turns a Java object into a Spring AMQP `Message` on `convertAndSend`.
2. `StreamMessageConverter` turns a Spring AMQP `Message` into a native `com.rabbitmq.stream.Message` for the Stream protocol.

Applications can customize converters via `setMessageConverter(...)`, `setStreamConverter(...)`, or build native messages via `template.messageBuilder()`. For business payloads, align schema, content type, and encoding with consumers. Do not assume an arbitrary Java object automatically serializes to JSON without configuring a converter.

### Native Messages and Producer Customizer

Example sending a UTF-8 payload using the native builder:

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;

CompletableFuture<Boolean> sent = template.send(
    template.messageBuilder()
        .addData("OrderCreated:42".getBytes(StandardCharsets.UTF_8))
        .build());
```

`RabbitStreamTemplate.setProducerCustomizer(...)` lets you configure `ProducerBuilder` before the producer is built—for example, setting a producer name for deduplication or tuning native options. **Never assign the same producer name to independent producers with conflicting publishing ID sequences**: broker-side Stream deduplication requires disciplined management of producer names and publishing IDs. Producer names and consumer names serve different purposes.

When publishing thousands of messages concurrently, bound the number of in-flight futures; accumulating unbounded futures in memory and checking them only at shutdown leads to loss of error control and resource pressure. When declaring `RabbitStreamTemplate` as a bean, Spring manages its lifecycle; the template also provides `close()`. Never close the `Environment` before the templates and containers using it have stopped.

## 7. Consumer with `StreamRabbitListenerContainerFactory` and `@RabbitListener`

### 7.1. Listener Receiving a Spring AMQP Message

Define a **dedicated stream container factory**. Use a clear bean name so you do not accidentally pick up the classic `SimpleRabbitListenerContainerFactory`:

```java
import com.rabbitmq.stream.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;

@Configuration(proxyBeanMethods = false)
class StreamConsumerConfiguration {
    @Bean("ordersStreamListenerFactory")
    StreamRabbitListenerContainerFactory ordersStreamListenerFactory(
            Environment environment) {
        StreamRabbitListenerContainerFactory factory =
            new StreamRabbitListenerContainerFactory(environment);

        factory.setConsumerCustomizer((listenerId, builder) ->
            builder.name("orders-inventory-reader"));
        return factory;
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrderStreamListener {
    private final OrderProjectionService projectionService;

    OrderStreamListener(OrderProjectionService projectionService) {
        this.projectionService = projectionService;
    }

    @RabbitListener(
        id = "ordersInventoryStreamListener",
        queues = "orders.history",
        containerFactory = "ordersStreamListenerFactory")
    public void onEvent(String eventText) {
        projectionService.apply(eventText);
    }
}
```

`OrderProjectionService` is an application-implemented business service—for example, parsing event JSON and updating an inventory read model. In Spring Boot, `@RabbitListener` processing is auto-configured; in plain Spring, enable annotation processing with `@EnableRabbit`.

**Major difference from queues:** with a stream container, `@RabbitListener` only supports a relevant subset of attributes such as `id`, `queues`, `autoStartup`, and `containerFactory`. A listener binds to **one stream name**; many other attributes (including `concurrency` on the annotation) are ignored. Do not set `@RabbitListener(concurrency="10")` expecting 10 stream consumers.

Depending on offset and naming configuration, a consumer may read messages written before the listener started. Setting `name("orders-inventory-reader")` tells the native client to use this name for default server-side offset tracking. Never reuse the same name carelessly across two replicas: **sharing a name does not turn two instances into queue-style competing consumers/consumer groups**; server-side offsets can overwrite each other out of order. For true scale-out, look at **super streams with partitions and single active consumer**.

### 7.2. Native Listener for Explicit Offset Control

`StreamRabbitListenerContainerFactory` offers `setNativeListener(true)`. The listener method then receives a native `com.rabbitmq.stream.Message` and `MessageHandler.Context`, allowing explicit offset storage after processing:

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;

@Configuration(proxyBeanMethods = false)
class NativeStreamListenerConfiguration {
    @Bean("nativeOrdersStreamFactory")
    StreamRabbitListenerContainerFactory nativeOrdersStreamFactory(
            Environment environment) {
        StreamRabbitListenerContainerFactory factory =
            new StreamRabbitListenerContainerFactory(environment);
        factory.setNativeListener(true);
        factory.setConsumerCustomizer((listenerId, builder) ->
            builder.name("orders-audit-reader")
                .offset(OffsetSpecification.first())
                .manualTrackingStrategy());
        return factory;
    }
}
```

```java
import com.rabbitmq.stream.Message;
import com.rabbitmq.stream.MessageHandler.Context;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class NativeOrderAuditListener {
    private final AuditService auditService;

    NativeOrderAuditListener(AuditService auditService) {
        this.auditService = auditService;
    }

    @RabbitListener(
        id = "nativeOrdersAudit",
        queues = "orders.history",
        containerFactory = "nativeOrdersStreamFactory")
    public void onStreamEvent(Message message, Context context) {
        String eventText = new String(
            message.getBodyAsBinary(), StandardCharsets.UTF_8);

        auditService.record(eventText); // Complete business commit first.
        context.storeOffset();          // Then save the processed offset.
    }
}
```

`AuditService` is a placeholder business service that might persist data inside a database transaction. Calling `context.storeOffset()` after every message is shown **purely to make ordering clear in the lab**; at high traffic, consider storing offsets in batches or intervals, since offset tracking itself writes metadata to the stream. If the saved offset lags behind the latest processed result when the app crashes, the consumer may re-read messages; business consumers must be **idempotent**.

**Listeners 7.1 and 7.2 are alternatives demonstrating the two modes.** When experimenting, run them one at a time or point them at distinct streams/consumer names so you do not mistake both receiving all events for queue competing consumers.

## 8. Offset Tracking: What Determines Consumer Correctness

A stream does not delete a message once a consumer processes it. Instead, the consumer picks a **starting position** and persists its **processed position** using one of the strategies offered by the Stream Java Client.

| `OffsetSpecification` | Starting read point | Use case |
| --- | --- | --- |
| `first()` | Earliest message still in retention | Replay all retained history |
| `next()` | New messages arriving after subscription starts | Follow events from the moment the consumer comes online |
| `last()` | From the stream's final chunk, which may include older messages | Read near the tail, **different from `next()`** |
| `offset(n)` | From a specific offset | Resume/replay from a known checkpoint |
| `timestamp(instantMillis)` | Locate position by timestamp | Time-based replay, subject to retained data |

**Note:** offsets are not guaranteed to increment by 1 without gaps. Streams also store metadata such as checkpoints; never use `offset % 1000 == 0` to assume “exactly 1,000 messages processed.” Count actual received messages if batching by count.

### 8.1. Unnamed Consumer

When neither `name` nor an explicit offset is set, the consumer defaults to `next()`, reading only new data after subscribing. That is a frequent cause of “the producer sent before the listener started—why didn't the listener see the message?”

To read from the start in a lab:

```java
factory.setConsumerCustomizer((listenerId, builder) ->
    builder.offset(OffsetSpecification.first()));
```

### 8.2. Named Consumer with Broker-Stored Offsets

When `builder.name("orders-inventory-reader")` is set, the Stream Java Client enables **automatic server-side offset tracking** by default. The client flushes offsets by processed message count and time interval; current client documentation cites defaults of around **10,000 messages** or **5 seconds**. This cuts overhead compared to checkpointing every single message.

Crucially, once a consumer **already has a stored offset on the broker**, that stored offset can **take precedence** over `.offset(OffsetSpecification.first())` on startup. Seeing it resume from an older stored position despite specifying `first()` is expected behavior. For a standalone one-off replay, use a **different consumer name** or an explicit offset management/reset mechanism so you do not overwrite production checkpoints.

### 8.3. Manual Offset Tracking and Consistency

`manualTrackingStrategy()` lets you call `Context.storeOffset()` after processing succeeds. Still, **storing an offset on the broker does not form an atomic transaction with your database**:

```mermaid
sequenceDiagram
    participant S as Stream
    participant C as Consumer
    participant DB as Database
    S->>C: Event E42
    C->>DB: Commit business update E42
    C--xS: Crash before storing offset
    Note over S,C: Consumer restarts from older stored offset
    S->>C: Redeliver E42
    C->>DB: Dedup by eventId
    C->>S: Store new offset
```

Rule: **commit side effects first, then store the offset**; use an inbox/dedup table or idempotent downstream operations. Storing the offset before processing succeeds risks skipping unapplied messages on restart.

When processing multiple messages concurrently, never store the offset of a **later** message while an **earlier** message is still failing, or a restart may skip the failed gap. Track the **contiguous committed offset** or process sequentially per stream/partition when strict order is required.

### 8.4. Retries and Poison Messages

Do not copy `basicReject(requeue=true)` or classic/quorum DLX/DLQ patterns and expect a stream to behave identically. With Streams, producers/consumers control retries **before checkpointing**—for example, using `StreamRetryOperationsInterceptorFactoryBean` for stateless retries (supported since Spring AMQP 2.4.5), or explicitly forwarding failed messages to a dedicated investigation queue/sink.

Unrecoverable errors (bad payload schema, invalid ID) need an explicit **quarantine/parking** policy before advancing the offset past them. For transient errors, retry with backoff and bounded resources; if the event stream must keep moving, persist failed events durably so they can be replayed later. **The stream listener container does not support stateful retries like standard queue containers**, per the Spring AMQP reference.

## 9. Configuring Environment for Clusters and Multiple Replicas

### 9.1. Broker Address Metadata and Connection Endpoints

The Stream client may connect in two steps: first to a **locator/entry node** for metadata, then to the **leader or replica** for producers/consumers. Making one host in `uris(...)` reachable is therefore not enough: the node addresses returned in metadata must also be reachable.

| Symptom | Common cause | How to verify |
| --- | --- | --- |
| TCP 5552 refused | Plugin disabled, port unexposed, firewall | Check stream listener on broker and network routing |
| Environment builds, producer fails to open | Advertised hostname unresolvable or wrong metadata port | Check broker advertised host/port, DNS, NAT |
| Client in Docker connects to wrong `localhost` | `localhost` refers to the container itself or local dev fallback kicks in | Use proper network hostnames and resolver/advertised host |
| TLS handshake fails | CA, hostname, SNI, or certificate mismatches metadata | Verify trust chain and advertised addresses |
| `ACCESS_REFUSED` or vhost error | Wrong username/password/permissions | Verify credentials, vhost, user permissions |
| Client reports stream does not exist | Not provisioned, wrong vhost, misspelled stream | Confirm `StreamAdmin`/CLI created the right stream |
| Consumer misses older data | Starts at `next()` or stored offset is near the tail | Check name, offset specification, and retention |
| Consumer receives duplicate data | Stored offset lags behind committed processing | Implement idempotency, balance checkpoint frequency |
| Another replica overwrites offset | Multiple consumers share one `name` without coordination | Use distinct names, or super stream single active consumer |

### 9.2. Resource Protection

`Environment` holds connections and background resources across many producers/consumers. `maxProducersByConnection`, `maxConsumersByConnection`, and `locatorConnectionCount` govern actual connection counts; spawning too many consumers can overload both broker and client. Monitor:

- **Connections** broken down by locator/producer/consumer, reconnect rate, and recovery time after node failover.
- **Publishing confirm latency** and in-flight publish future count; on timeout, treat state as unknown and avoid hot retry loops.
- **Consumer lag** over time and whether replay remains inside the retention window.
- **Disk/stream segments**: streams retain logs over time, so size retention to disk capacity and audit requirements.
- **JVM memory, Netty buffers, threads, schedulers**; ensure `close()` runs on shutdown.

One stream can serve multiple independent consumers, which does not mean multiple consumers split work like competing queue consumers. If you need horizontal scaling across instances, consider **super streams (multiple partitions)** with **single active consumer** and well-defined consumer groups. On a standard stream `@RabbitListener`, the `concurrency` attribute does not magically partition the stream.

### 9.3. Distinguishing Publish Errors from Listener Errors

`RabbitStreamTemplate.convertAndSend` returns a future indicating publish status; as with AMQP publisher confirms, a disconnect after sending leaves the outcome **unknown**. Never commit a DB side effect tied to an uncompleted future and assume the publish succeeded. For critical workflows, use a transactional outbox or durable event source paired with stable event IDs and idempotent consumers.

On the consumer side, **offset tracking does not replace a business transaction**. Committing to the database without storing the offset causes replays; advancing the offset when business logic fails loses data. Address this through business transactions, explicit retries, deduplication, and observability.

## 10. Observing Streams with Spring AMQP and RabbitMQ

Spring AMQP supports Micrometer Observation for `RabbitStreamTemplate` and stream listener containers since **Spring AMQP 3.0.5**. Enable it on the bean/factory when an observation registry is present:

```java
@Bean
StreamRabbitListenerContainerFactory observedStreamListenerFactory(
        Environment environment) {
    StreamRabbitListenerContainerFactory factory =
        new StreamRabbitListenerContainerFactory(environment);
    factory.setObservationEnabled(true);
    return factory;
}
```

Similarly, `RabbitStreamTemplate` has `setObservationEnabled(true)`; exact observation behavior depends on Spring AMQP and Micrometer versions. When `observationEnabled=true`, standalone timers may be replaced by observation-derived metrics; check your dashboards before assuming both emit.

| Metric source | What to observe | Meaning |
| --- | --- | --- |
| RabbitMQ stream | Stream size, segments/retention, publish/deliver rates | Is the broker storing and serving data properly? |
| Producer | Future true/false/exception, publish latency, in-flight count | Is the broker accepting publishes or is the client backed up? |
| Consumer | Read offset, stored offset, lag, processing errors | Is it keeping up ahead of retention? |
| JVM/Netty | Heap/direct memory, threads, connection count | Are Environment and consumers overusing resources? |
| Business DB | Duplicate rate, transaction errors | Are replays causing repeated side effects? |

Avoid putting `eventId` in metric labels due to high cardinality; use it in traces and structured logs for tracing instead. With multiple replicas, name each `Environment` per instance to ease connection debugging, but do not confuse **Environment ID** (mainly for connection naming) with **consumer name** (used for offset tracking).

## 11. End-to-End Hands-On Lab

**Goal:** set up an `Environment`, create a stream, send/receive events, test offsets and replay, then simulate network errors and duplicates.

### Prerequisites

1. A test RabbitMQ instance with `rabbitmq_stream` enabled, port 5552 reachable, and a virtual host with appropriate permissions.
2. A Spring Boot application containing `spring-rabbit-stream` matching `spring-rabbit`, with Spring Rabbit listener infrastructure.
3. Use the manual bean setup from section 3.1 along with `StreamAdmin`, `RabbitStreamTemplate`, and `StreamRabbitListenerContainerFactory` from sections 5–7; do not copy section 3.2's auto-config at the same time.
4. Placeholder `OrderProjectionService` and `AuditService` implementations; in the lab you can back them with logs/collections, though production requires real storage and idempotency.

### Experiment A — Create Stream and Publish

- Start the application and verify `orders.history` exists in the Management UI with queue type **stream**.
- Send three distinct events via `OrderStreamPublisher.publishOrderEvent(...)` and observe `CompletableFuture` completing successfully.
- Verify the messages appear in the stream and the listener receives them. Do not equate a completed publish future with completed consumer processing.
- Stop the consumer and keep publishing: messages **remain stored in the stream** until retention purges older segments.

### Experiment B — Default Offsets and Replay

| Run | Consumer configuration | Expectation |
| --- | --- | --- |
| 1 | **Unnamed** consumer, no offset set | Defaults to `next()`, receives only messages sent after subscribing |
| 2 | Unnamed consumer with `OffsetSpecification.first()` | Reads all data still within retention |
| 3 | Named consumer `orders-audit-reader`, manual tracking, `first()` | First run reads from start and stores offset after business work succeeds |
| 4 | Restart the same named consumer from step 3 | Typically resumes from stored offset; may replay messages after latest checkpoint |
| 5 | Switch to a new consumer name for an audit run | Replays independently without altering the original group's checkpoint |

**Note:** once a consumer name has a stored offset, that offset can override `first()`; do not assume `first()` always starts at offset 0 on every restart. If retention has already deleted older logs, expired history cannot be replayed.

### Experiment C — Business and Network Failures

| Scenario | How to simulate | What to observe |
| --- | --- | --- |
| Consumer fails before side effect | Throw exception in service before DB commit | Offset is not recorded as a successful completion; explicit retry/quarantine needed |
| DB commits then consumer crashes before storing offset | Drop connection or kill process | Consumer may re-read the event; dedup prevents duplicate effect |
| Producer times out after sending | Block confirmation path or use a test double | Never assume the broker missed it; retry with same event ID if needed |
| Stream plugin/port 5552 unreachable | Disable plugin or block port in lab | Specific connection error, distinct from AMQP 5672 |
| Client outside Docker/Kubernetes | Intentionally configure an unreachable advertised host | Environment reaches entry node, but producer/consumer fails metadata routing |
| Consumer paused past retention | Reduce retention in lab and pause consumer long enough | Head of log gets purged; replay misses expired history |

For the duplicate test, attach `eventId` to the payload and insert into `processed_events(consumer_name, event_id)` with a unique key **in the same transaction** as the business side effect. The expected result can be **message delivered twice, side effect applied once**.

### Self-Check Questions

1. What does `com.rabbitmq.stream.Environment` manage? Why can't you replace it with `org.springframework.core.env.Environment` or `CachingConnectionFactory`?
2. When an app has only Stream consumers and opens no AMQP 0-9-1 connection, what problem can occur with `QueueBuilder.stream()` relying on `RabbitAdmin`?
3. Does `RabbitStreamTemplate.convertAndSend(...)` take exchange/routing key arguments like `RabbitTemplate.convertAndSend(...)`?
4. When using `@RabbitListener` with a Stream container, why doesn't `concurrency="5"` spawn five stream consumers?
5. Does an unnamed consumer receive messages published before startup? What does `first()` change?
6. Why might a consumer with `name("audit")` and `first()` still resume from the middle of a stream after restarting?
7. What bug can occur if `context.storeOffset()` runs before committing the database transaction?
8. Can you use `basicReject(requeue=false)` to send a failing stream message to a DLX like a quorum queue?
9. Why is `localhost:5552` being reachable not enough to prove a producer can connect to a stream leader in Kubernetes?
10. When should you choose a stream vs. a classic/quorum queue?

## 12. Production Configuration Checklist

| Item | Decision / Verification |
| --- | --- |
| Workload | Need replay/event log, or just a work queue? |
| Dependencies | `spring-rabbit-stream` and `spring-rabbit` on the same version line? |
| Plugin | `rabbitmq_stream` enabled, ports 5552/5551 open on the right networks? |
| Bean lifecycle | Single long-lived `Environment` closed cleanly on shutdown? |
| Configuration owner | Boot auto-config vs. custom `Environment`, avoiding duplicate/ambiguous beans? |
| Secrets/TLS | Externalized secrets, verified CA, hostname, vhost/permissions? |
| Cluster connectivity | Entry URIs, advertised host/port, and `addressResolver` accurate? |
| Provisioning | `StreamAdmin`/infra created streams; retention sized for replay and lag? |
| Publishing | Future checked, in-flight bounded, retries and idempotency for unknown outcomes? |
| Consuming | Initial offset, consumer name, auto/manual tracking chosen; replay accounted for? |
| Business correctness | Idempotent side effects, no premature checkpoints, controlled quarantine for failures? |
| Scaling | Partitioning/super streams used where horizontal scale is needed; not confusing consumer name with work sharing? |
| Observability | Publish latency, consumer lag, stored offset, stream size, broker/client reconnects, JVM resources? |

## 13. Official References

- [Spring AMQP — Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html): `spring-rabbit-stream`, `RabbitStreamTemplate`, `StreamListenerContainer`, `StreamAdmin`, and factories.
- [Spring AMQP — Stream Support v3.2](https://docs.spring.io/spring-amqp/reference/3.2/stream.html): API reference for Spring AMQP 3.x.
- [RabbitMQ Stream Java Client — Reference Guide](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/): `Environment.builder()`, cluster connections, offsets, producers/consumers, TLS, metadata.
- [RabbitMQ Stream Java Client — EnvironmentBuilder API](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/api/com/rabbitmq/stream/EnvironmentBuilder.html): builder properties and address resolvers.
- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): stream traits, retention, `stream` queue type, and differences from queues.
- [RabbitMQ — Stream Client Connections](https://www.rabbitmq.com/docs/stream-connections): advertised addresses, direct connections, and load balancers.
- [RabbitMQ — Stream Java Client, Hello World](https://www.rabbitmq.com/tutorials/tutorial-one-java-stream): enabling the plugin, creating streams, publishing, and consuming.
- [RabbitMQ — Stream Java Client, Offset Tracking](https://www.rabbitmq.com/tutorials/tutorial-two-java-stream): consumer names, `first()`, manual tracking, and replay.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): `spring.rabbitmq.stream.*`, template auto-configuration, and SSL by Boot version.

**Key Takeaway:** `spring-rabbit-stream` integrates the native RabbitMQ Stream Java Client into Spring. `Environment` is a **long-lived connection resource** shared across producers/consumers; `RabbitStreamTemplate` publishes by stream name; `StreamListenerContainer`/`@RabbitListener` reads by **offset**. For a reliable system, configure the plugin, ports, metadata, and TLS accurately, store offsets only after business commits, size retention carefully, and design for **replay and duplicates** instead of mechanically copying classic or quorum queue ACK/requeue/DLQ patterns.

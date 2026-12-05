# Distinguishing Stream Access via AMQP vs. Native Stream Protocol

RabbitMQ Streams store messages in a durable **append-only log** with read semantics that **do not delete messages after consumer processing**. Multiple consumers can re-read the same data from different positions as long as the data remains within the retention window. What often trips newcomers up is that **the same stream can be accessed through two paths**:

1. **AMQP 0-9-1**: uses familiar Spring AMQP components such as `RabbitTemplate`, exchanges, bindings, and AMQP consumers; the stream is declared as a queue with `x-queue-type=stream`.
2. **Native RabbitMQ Stream protocol**: uses the Stream Java client library or the `spring-rabbit-stream` integration with `RabbitStreamTemplate` and `StreamListenerContainer`; this protocol is optimized for logs, offset tracking, and high throughput.

Both paths access **the same RabbitMQ stream data type**, yet they **do not share the same API, acknowledgment semantics, features, or network port**. Choosing the wrong path often leads to false assumptions: thinking `basicAck` deletes messages from the stream, assuming every AMQP consumer has durable checkpointing, or expecting AMQP 0-9-1 to natively support publishing deduplication and super streams like the native client.

This lesson belongs to the **RabbitMQ Streams** chapter of the `SPRING_AMQP` module. The goal is to place your knowledge of `RabbitTemplate`, `@RabbitListener`, exchanges/queues/bindings, retry patterns, delivery guarantees, and observability into the proper stream context.

## 1. One Stream, Two Access Paths

```mermaid
flowchart TB
    A["Spring AMQP Producer<br/>RabbitTemplate"] -->|"AMQP 0-9-1 · TCP 5672"| X["Exchange orders.events"]
    X -->|"binding: order.created"| S[("Stream orders.history<br/>append-only log")]
    N["Native producer<br/>RabbitStreamTemplate"] -->|"Stream protocol · TCP 5552"| S
    S -->|"AMQP basic.consume<br/>x-stream-offset + basicAck"| C["AMQP consumer"]
    S -->|"Native subscription<br/>OffsetSpecification + tracking"| D["StreamListenerContainer"]
    C --> E["Projection A / DB"]
    D --> F["Analytics B / DB"]
```

In the diagram, ports `5672` and `5552` are the **default non-TLS TCP ports**; actual deployment configurations may differ. The native plugin must be enabled and the network must permit connections to the stream port. There is no requirement that producer and consumer use the same protocol: an AMQP producer can write to a stream read by a native consumer, or vice versa.

Running example throughout this lesson:

- The producer sends `OrderCreated` to the `orders.events` exchange with routing key `order.created`.
- The `orders.history` stream continuously stores order events.
- The **projection** service reads events to update the order display view.
- The **analytics** service re-reads the same log to compute reports, even starting from an earlier day.

There is no need to create duplicate queues so each service gets its own stream of data as with classic queue fan-out. **Each consumer can choose its own read offset**, within the bounds of data that has not yet expired under retention.

## 2. Core Difference: A Stream Does Not Behave Like a Standard Queue

| Characteristic | Classic/quorum standard queue | RabbitMQ stream |
| --- | --- | --- |
| Storage model | Queue oriented toward task processing; tends toward empty once ACKed | Append-only log; older records are retained until retention expires |
| When consumer acknowledges | Delivery is removed from pending work; message eventually leaves the queue | Consumer acknowledges or tracks progress; **messages are not deleted by ACK** |
| Re-reading processed data | Usually must republish from another source | Can subscribe from an older offset still in retention |
| Multiple independent reader groups | Typically requires separate queues/bindings per group | Can run multiple consumers at independent read positions on one stream |
| Data limits | Per-queue TTL, max-length, dead-lettering | Age/size retention applied at the segment level |
| Durability | Depends on queue type and delivery mode | Streams are always durable and persisted on disk |
| Ordering | Depends on queue, competing consumers, requeues | Ordered within **one stream/partition**; completion order still depends on the application |

**Retention is not standard per-message TTL.** When a stream reaches its age or size limit, RabbitMQ may drop **old segments** even if a slow consumer has not finished processing them. Therefore, you must monitor **consumer lag** and size retention generously enough for recovery and replay windows.

**An offset is not a delivery tag.** An offset marks a position in the log; an AMQP delivery tag identifies a delivery within **one channel** for `basicAck`. Never use a delivery tag to checkpoint application progress across connections.

## 3. Comparing AMQP 0-9-1 and Native Stream Protocol

| Criterion | Stream via AMQP 0-9-1 | Stream via native protocol |
| --- | --- | --- |
| Connection | AMQP connection/channel, default `5672` | Stream `Environment`/producer/consumer, default `5552` |
| Spring API | `RabbitTemplate`, AMQP consumer/listener container | `RabbitStreamTemplate`, `StreamListenerContainer`, `StreamRabbitListenerContainerFactory` |
| Publishing | Usually sent to **exchange + routing key**, routed to the stream | Usually specifies the **stream name** directly; super streams route by partition |
| Publish confirmation | AMQP publisher confirms; returns if `mandatory` and unroutable | Confirmation/status via Stream client; `RabbitStreamTemplate` returns `CompletableFuture<Boolean>` |
| Choosing start read point | Consumer argument `x-stream-offset`: `first`, `last`, `next`, numeric offset, timestamp, etc. | `OffsetSpecification` and client consumer configuration |
| Read acknowledgment | Consumer must use manual ACK and QoS; ACK replenishes credit, **does not delete the log** | Native offset tracking/checkpointing strategy; `Context.storeOffset()` with manual tracking |
| Broker-stored per-consumer offset | Lacks Stream plugin's dedicated server-side offset tracking; app must store position externally if needed | Built-in server-side offset tracking by consumer name, or external storage |
| Publisher deduplication by publishing ID | Does not support this native dedup mechanism | Supported via **producer name + publishing ID** |
| Super streams, native SAC | No equivalent native API/feature over core AMQP 0-9-1 | Supports dedicated stream features |
| Best fit | Leveraging existing AMQP/Spring AMQP infrastructure; basic stream needs | High throughput, replay, consumer tracking, super streams, and specialized optimizations |

This compares **two access protocols to a stream**, not AMQP 0-9-1 against RabbitMQ Streams as two separate brokers. The data still lives in RabbitMQ and can be read from either side.

### Which One Should You Choose?

Choose **AMQP 0-9-1** if your application already uses `RabbitTemplate`/exchanges/bindings, only needs to publish to a stream or consume from an explicitly specified offset, and meets your SLAs at its throughput level.

Choose the **native Stream protocol** if your workload needs high-volume reading, broker-managed checkpoints, native deduplication, super streams, Single Active Consumer on streams, or specialized streaming optimizations.

Do not introduce streams into a design just to replace a classic queue handling simple tasks: the retention/replay model, lag monitoring, offsets, and failure recovery carry different operational costs.

## 4. Preparing the Stream and Shared Topology

A stream is declared in RabbitMQ over AMQP using the queue argument **`x-queue-type=stream`**. The queue type must be set at **declaration time**; you cannot use a policy to convert an existing classic queue into a stream.

With Spring AMQP, you can declare a stream `Queue`, a direct exchange, and a binding:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersStreamTopology {

    @Bean
    DirectExchange ordersEventsExchange() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue ordersHistoryStream() {
        return QueueBuilder.durable("orders.history")
                .stream() // x-queue-type = stream
                .withArgument("x-max-age", "7D")
                .build();
    }

    @Bean
    Binding ordersHistoryBinding(Queue ordersHistoryStream,
                                 DirectExchange ordersEventsExchange) {
        return BindingBuilder.bind(ordersHistoryStream)
                .to(ordersEventsExchange)
                .with("order.created");
    }
}
```

`RabbitAdmin` can automatically declare these beans when the application opens an **AMQP connection**, provided Spring Boot/admin is configured accordingly. **If your application uses only the native Stream protocol**, do not assume creating a `Queue` bean will trigger `RabbitAdmin`: pre-provision via IaC/management or configure `StreamAdmin`.

Later examples assume the `orders.history` stream already exists or was created by the configuration above. When using both access paths concurrently, maintain **one clear source of topology declaration** to avoid two services declaring the same queue with differing arguments and causing `PRECONDITION_FAILED`.

### Retention Configuration

| Parameter | Role | Notes |
| --- | --- | --- |
| `x-max-age` / `max-age` policy | Retains data up to a maximum age, e.g., `7D` | Precision depends on segment cleanup, not per-message TTL |
| `x-max-length-bytes` / `max-length-bytes` policy | Limits retained storage size | The stream may still hold data from remaining segments |
| `x-stream-max-segment-size-bytes` | Tunes segment size, affecting storage and retention | Should be decided at creation time per broker documentation |
| `x-initial-cluster-size` | Initial replica count when declaring the stream | Must match cluster size and fault-tolerance goals |

Too short a retention window will leave slow consumers **without older offsets to replay**. When changing retention or replication, monitor recovery capability and disk usage, not just throughput.

## 5. AMQP Path: Publishing with RabbitTemplate

Once the stream has the `orders.events`/`order.created` binding, the publisher needs no dedicated Stream API:

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class AmqpOrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public AmqpOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String eventId, String body) {
        rabbitTemplate.convertAndSend(
            "orders.events", "order.created", body,
            message -> {
                message.getMessageProperties().setMessageId(eventId);
                message.getMessageProperties()
                        .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                return message;
            });
    }
}
```

`MessageDeliveryMode.PERSISTENT` here matches standard AMQP conventions, though streams **are always persisted durably**; delivery mode neither turns a stream into a classic queue nor affects whether ACKs delete messages.

To confirm the broker accepted the publish, enable publisher confirms. To detect messages that fail to route to the stream due to a missing binding, combine returns with `mandatory=true`:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
```

```java
// When configuring a dedicated RabbitTemplate for publishing events:
rabbitTemplate.setMandatory(true);
// Register ConfirmCallback/ReturnsCallback or use CorrelationData
// to handle ACK, NACK, RETURN, and UNKNOWN states per publish.
```

Distinction: **a confirm `ack=true` alone does not prove the message routed to the stream**; a `NO_ROUTE` publish can still receive a confirm ACK. If the broker accepts the message but the producer's connection drops before the confirm arrives, the outcome can also be **UNKNOWN**; retries must carry a stable event ID and be processed idempotently on the read side.

**Native publishing deduplication by producer name/publishing ID is not activated merely by setting `messageId` or `CorrelationData` on an AMQP `RabbitTemplate`.** This is a key practical difference between the two publishing paths.

## 6. AMQP Path: Consuming with x-stream-offset

Unlike classic queues that fetch ready messages, an AMQP consumer reading a stream must specify its **starting position** via the `x-stream-offset` consumer argument if it needs to read older data.

| `x-stream-offset` value | Expected behavior |
| --- | --- |
| `first` | Starts at the first message **still retained** in the stream |
| `last` | Starts at the last written **chunk**; not necessarily strictly the single last message |
| `next` or omitted | Receives only messages arriving after the subscription starts |
| Numeric offset, e.g., `5000` | Starts at that offset if still within retention; if out of bounds, the broker clamps to an available boundary |
| Timestamp or duration | Starts near the broker-determined timestamp; chunk boundaries may deliver a few earlier messages |

**Testing pitfall:** if you subscribe to a stream that already holds 10 messages without configuring `x-stream-offset`, the consumer may read none of those 10 existing messages because the default position is `next`. This is not a routing bug.

### RabbitMQ Java AMQP Client Example

Spring AMQP wraps the RabbitMQ Java client underneath. The following Java AMQP 0-9-1 snippet explicitly shows consumer arguments, QoS, and ACKs:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Map;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class AmqpStreamReader {
    public void run() throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        // In a real app, manage connection/channel across the service
        // lifecycle and close them on shutdown.
        Connection connection = factory.newConnection();
        Channel channel = connection.createChannel();
        channel.basicQos(100); // AMQP stream consumers require prefetch > 0.

        channel.basicConsume(
            "orders.history",
            false, // manual ACK is required for AMQP stream consumers
            Map.of("x-stream-offset", "first"),
            (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                String payload = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);

                processIdempotently(payload); // Commit business state before ACK.
                channel.basicAck(tag, false);
            },
            consumerTag -> {
                // Log/warn and handle subscription lifecycle.
            }
        );
    }

    private void processIdempotently(String payload) throws IOException {
        // Replace with a DB transaction + application unique event ID.
        System.out.println(payload);
    }
}
```

This example clarifies the **AMQP protocol mechanics** and does not replace Spring's managed consumer lifecycle. In real applications, use a Spring AMQP–managed container where appropriate and configure consumer arguments on the container if you need a non-default starting offset. Do not mix raw Java client recovery loops with a Spring listener container without explicit control.

**Important distinction:** on a stream, `basicAck` acts as **credit/flow control** so the broker keeps delivering messages up to prefetch; it **does not delete records from the log**, nor does it **create a durable per-consumer-name checkpoint** via the native Stream plugin. If your application needs to resume from an exact position after a restart, persist the offset/progress externally and pass it when re-subscribing, or use the native Stream protocol.

**Do not confuse ordering:** a channel delivery ACK is distinct from a message offset. If an AMQP consumer crashes after committing to the DB but before ACKing, a chunk of messages may be reprocessed when re-subscribing from a checkpointed offset. Enforce **idempotency by event ID**, never using the delivery tag as a business identity.

## 7. Native Path: Client, Port, and Spring AMQP Components

The RabbitMQ Stream protocol is a dedicated binary protocol for streams, provided by the `rabbitmq_stream` plugin. Its default port is `5552` (non-TLS); if your environment uses TLS, configure the corresponding endpoint and authentication settings.

Spring AMQP integrates the Stream Java client through the **`spring-rabbit-stream`** module, providing:

- `RabbitStreamTemplate` for publishing to a stream with a native producer.
- `StreamListenerContainer` and `StreamRabbitListenerContainerFactory` for consumers, usable with `@RabbitListener`.
- `StreamAdmin` for provisioning streams in native-only applications or when stream administrative features are needed.
- `ProducerCustomizer` and `ConsumerCustomizer` for configuring names, starting read positions, tracking strategies, and Stream Java client–specific options.

This is a **different API** from `RabbitTemplate`/`SimpleRabbitListenerContainerFactory`. You cannot simply change the port in `spring.rabbitmq.host` and expect `RabbitTemplate` to speak the Stream protocol.

### Dependency and Environment

With Maven, declare the stream module at a **version compatible with your Spring AMQP/Spring Boot** version (omit the explicit version if dependency management is active):

```xml
<dependency>
    <groupId>org.springframework.amqp</groupId>
    <artifactId>spring-rabbit-stream</artifactId>
</dependency>
```

A basic Java configuration for a native `Environment`:

```java
import com.rabbitmq.stream.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class NativeStreamConnectionConfig {
    @Bean(destroyMethod = "close")
    Environment streamEnvironment() {
        return Environment.builder()
                .host("localhost")
                .port(5552)
                .build();
    }
}
```

In Spring Boot, depending on the starter version and auto-configuration, you can configure `Environment` through `spring.rabbitmq.stream.*` properties rather than defining a manual bean. The snippet above highlights the **separate endpoint**. In production, also configure credentials, TLS, node/leader/replica selection, and connection limits for your deployment environment.

## 8. Native Publishing: RabbitStreamTemplate and Confirmations

A native producer binds directly to a stream name without passing an exchange or routing key on every call:

```java
import com.rabbitmq.stream.Environment;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class NativeStreamPublisherConfig {
    @Bean
    RabbitStreamTemplate ordersStreamTemplate(Environment environment) {
        RabbitStreamTemplate template =
                new RabbitStreamTemplate(environment, "orders.history");
        template.setProducerCustomizer((name, builder) ->
                builder.name("orders-service-producer"));
        return template;
    }
}
```

Then publish and handle the result **asynchronously**:

```java
import java.util.concurrent.CompletableFuture;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;

public class NativeOrderPublisher {
    private final RabbitStreamTemplate template;

    public NativeOrderPublisher(RabbitStreamTemplate template) {
        this.template = template;
    }

    public CompletableFuture<Boolean> publish(String payload) {
        return template.convertAndSend(payload);
    }
}
```

`CompletableFuture<Boolean>` reflects the confirmation outcome on the native stream producer side. Production code must handle `false` as well as future completion failures, timeouts, disconnections, and uncertain send states. **A successfully completed future does not mean the analytics consumer has updated its DB.**

### Native Publishing Deduplication

The Stream plugin can deduplicate repeated publishes based on **producer name** and **publishing ID**. The producer must use a stable name and manage publishing IDs consistently across retries and restarts; generating a fresh random UUID on every retry **does not** let the broker recognize it as the same publish.

Setting the producer name in the example is only the first step toward configuring this feature; **calling `builder.name(...)` alone is not enough to consider the deduplication workflow safe**. You must determine who assigns IDs, how ID progress is persisted, how recovery works, and the exact guarantee boundaries for your client/plugin versions.

This deduplication applies to the **producer → stream** hop; it does not eliminate duplicate consumer processing when checkpoints are lost or manual replays occur. Idempotent consumers remain mandatory.

## 9. Native Consumption: OffsetSpecification and storeOffset()

With a native stream consumer, the application selects the starting offset using `OffsetSpecification`, such as `first()`, `last()`, `next()`, or `offset(long)`. Unlike AMQP 0-9-1, the native client can **store offset tracking on the broker** when a consumer name and tracking strategy are configured.

Spring AMQP example using a native stream listener:

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import org.springframework.amqp.rabbit.listener.RabbitListenerContainerFactory;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class NativeStreamListenerConfig {
    @Bean("nativeOrdersFactory")
    RabbitListenerContainerFactory<StreamListenerContainer>
            nativeOrdersFactory(Environment environment) {
        StreamRabbitListenerContainerFactory factory =
                new StreamRabbitListenerContainerFactory(environment);
        factory.setNativeListener(true);
        factory.setConsumerCustomizer((id, builder) ->
                builder.name("analytics-orders-consumer")
                        .offset(OffsetSpecification.first())
                        .manualTrackingStrategy());
        return factory;
    }
}
```

The listener receives `Message` from the **Stream Java client**, not `org.springframework.amqp.core.Message`:

```java
import com.rabbitmq.stream.Message;
import com.rabbitmq.stream.MessageHandler.Context;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class NativeOrdersAnalyticsListener {
    private final AnalyticsService analytics;

    public NativeOrdersAnalyticsListener(AnalyticsService analytics) {
        this.analytics = analytics;
    }

    @RabbitListener(id = "analytics-orders",
                    queues = "orders.history",
                    containerFactory = "nativeOrdersFactory")
    public void onMessage(Message message, Context context) {
        // AnalyticsService is implemented by the application.
        // Must commit + deduplicate before storing the checkpoint.
        analytics.processOnce(message);
        context.storeOffset();
    }
}
```

`AnalyticsService` is a business component you must implement (transaction, event ID, logging, retries). This example uses **manual tracking**, calling `storeOffset()` **after business processing succeeds**. Storing the offset **before committing to the DB** risks skipping an unfinished message on restart. Crashing after DB commit but before `storeOffset()` may cause the message to be re-read; rely on idempotency.

**Restart warning:** configuring `OffsetSpecification.first()` above intentionally illustrates replaying from the beginning. For continuous production services, choose how to **resume from the stored offset** using the consumer name and native client tracking strategy (or an external store's offset), and decide whether to start at that offset or the next one according to actual semantics. Do not assume that merely calling `storeOffset()` automatically overrides every `first()` setting on future subscriptions.

In `StreamRabbitListenerContainerFactory`, most `@RabbitListener` annotation attributes familiar from AMQP containers—such as `concurrency`—**do not have the same effect**. The primary annotation attributes supported for stream listeners are `id`, `queues`, `autoStartup`, and `containerFactory`; one native stream listener attaches to **one stream name**. For partitioning and parallelism, use native/super stream configuration rather than assuming `@RabbitListener(concurrency = "...")` suffices.

## 10. Offset Tracking, ACK, and Idempotency: Guarantee Boundaries

Consider a consumer reading an event at offset 100:

```mermaid
sequenceDiagram
    participant S as RabbitMQ stream
    participant C as Consumer
    participant D as Database
    S->>C: Deliver offset 100
    C->>D: Commit business write eventId=E100
    D-->>C: Success
    Note over C,S: Crash before checkpointing offset 100
    C->>S: Resubscribe from older offset
    S->>C: May redeliver E100
    C->>D: Check eventId, skip duplicate side effect
    C->>S: Save checkpoint after confirming safety
```

**Checkpointing does not form a distributed transaction with the database.** Whether using `basicAck` over AMQP or `storeOffset()` natively, a window always exists:

1. Business state committed, read progress not yet saved → **duplicate on replay**.
2. Read progress saved before commit → **lost work after crash**.

The pragmatic solution is to commit business data together with a dedup marker (`eventId`) in one database transaction, and only then update progress/offset. When exact recovery is critical, you can store **business state + last applied offset** in the same database transaction; on consumer startup, subscribe from that stored offset while still handling duplicates safely.

For two independent consumers (**analytics** and **projection**), store progress per **consumer identity** or business group. Never share a checkpoint between two systems that need to process the same events for different purposes.

### How Do AMQP ACK and Native Checkpoints Differ?

| Scenario | AMQP on stream | Native stream |
| --- | --- | --- |
| Processed a message | `basicAck` grants more credit to consumer | Depending on tracking strategy, can call `storeOffset()` |
| Is the record deleted from the stream? | **No** | **No** |
| Does the broker durably remember consumer progress? | Not via `basicAck`; requires external tracking | Supported via Stream plugin offset tracking |
| Consumer restart | Re-pass `x-stream-offset` or restore progress externally | Use consumer identity + appropriate offset restore strategy |
| Reprocessing to build a projection | Create subscription from older retained offset | Set appropriate `OffsetSpecification` |

Do not call `basicNack(requeue=false)` expecting a stream to route to a **dead-letter exchange** like a classic/quorum queue. **Streams do not support traditional queue DLX/poison-message routing.** Design retry, skip, or quarantine flows at the application level or into another topic/stream and advance progress intentionally.

## 11. Native Features Worth Knowing Before Choosing a Protocol

### 11.1. Super Streams and Partitioning

A **super stream** is a logical stream partitioned across multiple underlying stream partitions to scale publishing and consumption while preserving order **within each partition**. The native client supports routing, reading, and features such as Single Active Consumer per group/partition depending on configuration. AMQP 0-9-1 can publish into a super stream's exchange/binding topology, but `RabbitTemplate` alone is **not equivalent** to the native client's super stream coordination.

Example where events sharing an `orderId` must stay ordered:

```text
partition = stableHash(orderId) % N
orders.super.stream
  ├─ orders.partition-0
  ├─ orders.partition-1
  └─ orders.partition-2

All events for one orderId go to the same partition.
Different orderIds can be read in parallel.
```

**There is no global ordering across all partitions.** When changing the partition count or routing strategy, plan a migration so newer events for an `orderId` do not overtake older events still pending in another partition.

### 11.2. Single Active Consumer on Streams

The native Stream protocol supports Single Active Consumer (scoped by consumer group/name per the API) so only one consumer actively reads a partition at a time while standby consumers can take over. This still does not guarantee every event commits exactly once; checkpointing and idempotency remain required.

Do not take the **`x-single-active-consumer` argument from classic/quorum queues** and assume identical behavior for a stream read over core AMQP. Verify exact capabilities by **queue type, protocol, and version**.

### 11.3. Throughput Optimizations

The native Stream protocol reduces overhead compared to AMQP 0-9-1 for heavy log workloads, supporting batching, sub-entry batching, and compression depending on client capabilities. In return, you must manage a separate stream endpoint, replication/leader locality, producer/consumer names, and offset tracking.

**No single throughput number applies to every cluster.** Results depend on message size, replica count, disk I/O, retention, network, batching, consumer count, and which node connections target. Benchmark against your actual setup.

## 12. Both Access Paths Must Still Enforce End-to-End Reliability

| Failure gap | AMQP 0-9-1 path | Native path | Safeguard |
| --- | --- | --- | --- |
| Producer DB commits without publishing | `RabbitTemplate` not called or fails beforehand | Native producer also has not sent | Transactional outbox |
| Connection drops before publish confirm | Confirm never arrives, status UNKNOWN | Confirmation future/callback uncertain | Controlled retries; stable event ID |
| Unrouted message due to bad binding | `mandatory` + returns catch common misroutes | Native producer targets stream directly; stream/metadata errors per native client | Topology verification and monitoring |
| Consumer processes then crashes before saving progress | Can replay from earlier offset | Can replay from earlier checkpoint | Idempotent transaction |
| Consumer offline longer than retention | Old offset may no longer exist | Old offset may no longer exist | Size retention to SLAs and alert on lag |
| Permanent business-logic error | Cannot rely on stream DLX | Cannot rely on stream DLX | App-level quarantine/retry, logging, and replay procedure |
| Two instances process the same event | Can produce duplicate side effects | Can also happen | Unique event ID/consumer identity, idempotency |

**Streams do not equal exactly-once processing.** Native producer deduplication and native offset tracking mitigate certain failure classes, but database transactions, external side effects, and checkpoints must still be coordinated. For payment or email APIs, enforce idempotency keys on the target system or run reconciliation processes.

## 13. Observability and Operations

Beyond standard broker metrics (connections, publisher confirms, memory/disk), streams require tracking additional indicators:

- **Producer latency:** send → confirmation; error/timeout/unknown rates, retry/dedup effectiveness, and pending outbox row count.
- **Consumer progress:** highest offset currently in the stream, processed offset per consumer, **lag = head offset − progress offset**, and age of unprocessed messages.
- **Retention and storage:** stream size, log growth rate, segments, `max-age`/`max-length-bytes`, and hours remaining before a consumer falls behind the retention window.
- **Replicas/leaders:** replica health, quorum, leader placement, connectivity to the native `5552` endpoint, and failover delay.
- **Business metrics:** events applied successfully, duplicates blocked, exceptions, retries/quarantines, and projection freshness.

Do not treat a stream's `messages_ready` as a backlog waiting to be ACKed down to zero. Because the log does not delete messages on ACK, track **per-consumer offset progress/lag** to tell whether each subscriber is keeping up.

When running the native protocol in a cluster, routing connections to the right node can significantly impact throughput. Check **Stream Client Connections** for guidance on metadata, leader/replica locality, and load balancers. Simply opening the stream port does not guarantee an optimal data path.

## 14. Hands-On Comparison of Both Protocols

Use a test RabbitMQ environment containing the `orders.history` stream. Ensure AMQP port `5672` and native Stream port `5552` are reachable per your configuration. None of these steps require deleting production data.

1. **Create topology:** declare stream `orders.history` with `x-queue-type=stream`, exchange `orders.events`, and binding `order.created`. Verify the queue type in the Management UI.
2. **Send via AMQP:** use `RabbitTemplate.convertAndSend(...)` to send 10 events carrying `eventId`. Observe publisher confirms and check routing; intentionally alter the routing key in test to see `NO_ROUTE` when returns/mandatory are enabled.
3. **Read via AMQP from start:** create an AMQP consumer with `x-stream-offset=first`, `basicQos(100)`, and `basicAck`. Verify it reads all 10 existing events and that ACKs do not delete the log.
4. **Read via AMQP from next:** create a new subscription with `x-stream-offset=next`. Verify it only receives events published **after** subscribing.
5. **Read natively:** use `StreamRabbitListenerContainerFactory` to read the 10 events again from `OffsetSpecification.first()`. This is an independent consumer and does not remove data from the AMQP consumer.
6. **Checkpoint/crash:** have analytics commit a business write, then stop it before `storeOffset()`. Restart from the old checkpoint; verify idempotency prevents repeating the side effect.
7. **Retention:** lower retention on the test stream and observe older data being removed by segment. Verify that an overly slow consumer can no longer replay from purged offsets.
8. **Evaluate throughput:** send payloads of identical size across both paths, recording confirmation latency, throughput, CPU/disk/network usage, and consumer lag. Compare under equal durability/replica settings for a fair conclusion.

### Expected Results

| Test | Reasonable observed outcome |
| --- | --- |
| Send via `RabbitTemplate`, read natively | Receives the same retained events after appropriate format conversion |
| Send natively, read via AMQP | Readable by an AMQP stream consumer when stream and encoding are compatible |
| AMQP ACKs all events | Log remains intact until retention expires |
| AMQP omits `x-stream-offset` | Defaults to `next`, does not automatically read older backlog |
| Native `storeOffset()` after commit | Native checkpoint recorded; crash between commit and checkpoint still risks replay |
| Consumer lags past retention | No guarantee of re-reading purged data |

## 15. Protocol Selection Checklist

| Question | If the answer is “yes” |
| --- | --- |
| App already uses exchanges/bindings and only needs to append events to a log? | Starting with AMQP `RabbitTemplate` is viable |
| Consumer only needs simple offset/timestamp replay? | AMQP `x-stream-offset` may suffice if progress is managed externally |
| Need broker-managed checkpoints by consumer name? | Prefer the native Stream protocol |
| Need publisher dedup by producer name/publishing ID? | Requires native client and proper publishing ID management |
| Need super streams and partitioned parallelism? | Prefer the native Stream protocol |
| Want a simple task queue with traditional retries/DLX? | Consider a classic/quorum queue instead of a stream |
| Have multiple consumers re-reading events concurrently? | Streams fit well; design separate progress per consumer |
| Cannot tolerate losing events to short retention? | Set appropriate retention/SLAs/alerts or store in another durable source |

## 16. Self-Check Questions

1. Why can a stream still be declared like a queue and bound to an exchange, yet not behave with message-deletion-after-ACK semantics like a classic queue?
2. Does `basicAck` on an AMQP stream consumer delete records from the stream? If not, what is its role?
3. If a stream already holds 10,000 messages and an AMQP consumer does not pass `x-stream-offset`, will the consumer read those 10,000 old messages?
4. Why should `x-stream-offset=last` not be understood simply as “strictly the single final message”?
5. What is the difference between `RabbitTemplate`'s `CorrelationData` and native stream dedup's producer name/publishing ID?
6. Why does a successful future returned by `RabbitStreamTemplate.convertAndSend` not prove the analytics database has committed?
7. When should you use `StreamAdmin` instead of relying on `RabbitAdmin` to auto-declare queue beans?
8. If a native consumer has committed data at offset 100 but crashes before `storeOffset()`, what must be prevented on restart?
9. Why must an application wanting 90 days of history replay choose matching retention and lag monitoring?
10. If an event requires a DLQ and retries for business errors, what should you do when the data source is a stream?

## References

- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): declaring `x-queue-type=stream`, `x-stream-offset`, QoS/ACK, retention, ordering, and stream limitations.
- [RabbitMQ — Stream Plugin](https://www.rabbitmq.com/docs/stream): native protocol, plugin, and supported clients.
- [RabbitMQ — RabbitMQ Core vs Stream Plugin](https://www.rabbitmq.com/docs/stream-core-plugin-comparison): comparing offset tracking, deduplication, super streams, throughput, and connection ports.
- [RabbitMQ — Stream Client Connections](https://www.rabbitmq.com/docs/stream-connections): connecting to optimal nodes/replicas and data path optimization.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): scope of publish confirmations and delivery handling.
- [Spring AMQP — Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html): `RabbitStreamTemplate`, `StreamListenerContainer`, `StreamAdmin`, and stream listeners with `@RabbitListener`.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): auto-configuration support and stream properties in Spring Boot.

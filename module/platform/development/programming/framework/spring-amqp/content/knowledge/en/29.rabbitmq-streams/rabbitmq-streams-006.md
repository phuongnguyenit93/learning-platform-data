# StreamListenerContainer and StreamRabbitListenerContainerFactory

## 1. Why Does Spring AMQP Have a Dedicated Listener Container for RabbitMQ Streams?

RabbitMQ is commonly known for exchanges, queues, bindings, `RabbitTemplate`, and `@RabbitListener`. With **traditional queues**, consumers receive messages, process them, and ACK/NACK; ACKed messages are normally removed from the queue. RabbitMQ also offers **Streams**, a durable message log (*append-only log*) governed by retention. Multiple independent consumers can read the same data, replay history, and track their read positions using **offsets**.

Spring AMQP integrates the RabbitMQ Stream Java Client via the `spring-rabbit-stream` module. The two key classes on the receiving side are:

- **`StreamListenerContainer`:** creates and manages stream consumers programmatically, without requiring annotations.
- **`StreamRabbitListenerContainerFactory`:** a factory that creates `StreamListenerContainer` instances for `@RabbitListener` methods, letting you use the familiar annotation-driven programming model.

Both build on the native stream client's `com.rabbitmq.stream.Environment`. They share the same stream consumption foundation while differing in how listeners are registered and configured.

For example, a Reporting service reads from the `orders.audit.stream` stream. On startup, the service can read from the beginning of the stream to rebuild a projection, or resume from a stored offset to process only new events. You cannot mechanically apply AMQP 0-9-1 `basicAck(deliveryTag)` logic to a consumer running over the stream protocol.

This lesson belongs to the **RabbitMQ Streams** chapter of the **SPRING_AMQP** module, helping you combine stream listeners with publishers, routing, transactions, retries, error management, and observability to build resilient asynchronous processing.

### Objectives

After this lesson, you will be able to:

1. Distinguish **streams** from classic/quorum queues in terms of retention, replay, and progress tracking.
2. Configure `Environment`, provision streams, and manage `StreamListenerContainer`.
3. Create a `StreamRabbitListenerContainerFactory` for standard `@RabbitListener`s and native listeners.
4. Distinguish a **Spring AMQP `Message`** from a **native stream `Message` + `Context`**.
5. Choose starting read positions and appropriate **offset tracking** strategies.
6. Design retries, poison message handling, idempotency, single active consumer, super streams, and system observability.

## 2. Where Do Streams Differ from Traditional Queues?

```mermaid
flowchart TB
    P["Producer / RabbitStreamTemplate"]
    S["RabbitMQ Stream<br/>append-only log and retention"]
    C1["Consumer A<br/>projection offset=105"]
    C2["Consumer B<br/>analytics offset=48"]
    C3["Consumer C<br/>replay from start"]
    P --> S
    S --> C1
    S --> C2
    S --> C3
```

| Criterion | Standard classic/quorum queue | RabbitMQ Stream |
|---|---|---|
| Storage | Queue delivers messages to consumers; ACKed messages leave the queue per queue semantics | Append-only log; messages are retained until retention deletes old data |
| Re-reading messages | Often requires redelivery or external copies | Can re-subscribe from any offset still within retention |
| Progress tracking | Delivery tags and consumer ACK/NACK | Offsets, consumer names, and offset tracking |
| Multiple apps reading one event | Usually uses separate queues/bindings per subscriber | Independent consumers can read the same stream |
| Error handling | Queue-level reject/requeue and DLX/DLQ | App manages retries/offsets/error store; does not use `basicNack` directly on stream consumers |
| Spring receiving API | `SimpleMessageListenerContainer` / `DirectMessageListenerContainer` | `StreamListenerContainer` |
| Spring sending API | `RabbitTemplate` | `RabbitStreamTemplate` or AMQP producer when topology permits |
| Performance and replay | Workload-dependent | Optimized for sequential reads, high throughput, and repeated replays |

**Retention is different from acknowledgment.** A consumer finishing the record at offset `100` does not cause the stream to immediately delete that record. Streams retain data according to age/size policies. Conversely, storing offset `100` does not prove a database transaction committed unless the application checkpoints at the right moment.

Another difference: a stream can serve **multiple subscribers at independent read positions**. The projection consumer reaching offset `105` has no impact on the analytics consumer at offset `48`.

> Version scope: the examples below follow the Spring AMQP `spring-rabbit-stream` 3.2.x API and concepts documented in current Spring AMQP references. Use the `spring-rabbit-stream` version compatible with your project's Spring Boot BOM and verify the API if using a different major version.

## 3. Environment and Dependencies

Using the native stream client via Spring AMQP requires:

- RabbitMQ with the **Stream plugin** and stream protocol endpoint available (commonly port `5552`, distinct from AMQP 0-9-1's typical `5672`).
- The `spring-rabbit-stream` dependency at a version compatible with your Spring AMQP modules; with Spring Boot, prefer BOM-managed versions.
- `com.rabbitmq.stream.Environment` to create consumers, producers, and stream administration.
- The stream declared before listeners subscribe, or provisioned via an appropriate admin.

Maven example when a compatible Spring Boot dependency management BOM is imported:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.amqp</groupId>
    <artifactId>spring-rabbit-stream</artifactId>
</dependency>
```

`spring-boot-starter-amqp` provides standard RabbitMQ/Spring AMQP components; `spring-rabbit-stream` provides stream integration. For stream-only projects, starters can be adjusted; the example includes both queue and stream support for easy comparison.

### 3.1. Configuring the Stream Protocol Connection

Spring Boot supports `spring.rabbitmq.stream.*` properties in versions providing matching auto-configuration. Example:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: streamuser
    password: "change-in-secret-manager"
    stream:
      host: localhost
      port: 5552
      username: streamuser
      password: "change-in-secret-manager"
      name: orders.audit.stream
```

`stream.name` tells Spring Boot the default stream when auto-configuring `RabbitStreamTemplate`; `StreamRabbitListenerContainerFactory` must still be declared and wired to `Environment` if using `@RabbitListener` as shown here.

In real environments, load credentials from environment variables or a secret manager, and configure TLS, vhost, and broker addresses per environment. **Do not confuse the stream protocol port with the AMQP port**: a working AMQP 5672 connection does not prove the stream client can open a session on 5552.

If you are not using Spring Boot auto-configuration for streams, create `Environment` directly:

```java
import com.rabbitmq.stream.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ExplicitStreamEnvironmentConfig {

    @Bean(destroyMethod = "close")
    Environment streamEnvironment() {
        return Environment.builder()
                .host("localhost")
                .port(5552)
                .username("streamuser")
                .password("from-external-configuration")
                .build();
    }
}
```

This is an **alternative** to Boot auto-configuration—do not accidentally register two `Environment` beans at the same time. In production, externalize `host`, `password`, and TLS settings; this snippet focuses on the `Environment.builder()` API.

### 3.2. Declaring the Stream: RabbitAdmin or StreamAdmin

A stream in RabbitMQ can also be declared as a queue with a stream type argument:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;

@Bean
Queue orderAuditStreamQueue() {
    return QueueBuilder.durable("orders.audit.stream")
            .stream()
            .build();
}
```

However, `RabbitAdmin` auto-declares `Queue` beans when a **traditional AMQP connection** opens. If your app uses only stream APIs, do not assume declaring a `Queue` bean will create the stream. Use `StreamAdmin` instead:

```java
import com.rabbitmq.stream.Environment;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.rabbit.stream.support.StreamAdmin;

@Bean
StreamAdmin streamAdmin(Environment environment) {
    return new StreamAdmin(environment, creator -> {
        creator.stream("orders.audit.stream")
                .maxAge(Duration.ofDays(3))
                .create();
    });
}
```

These two snippets are **mutually exclusive provisioning alternatives**. If the stream is already provisioned via IaC or RabbitMQ Management, let your provisioning system own topology to avoid conflicting declarations. Note that `3 days` retention here is illustrative; longer replay needs require greater duration and disk capacity.

## 4. StreamListenerContainer: Creating Listeners Programmatically

`StreamListenerContainer` is a Spring listener container that manages a native stream consumer. It accepts an `Environment`, a stream name, a message listener, and consumer customization. It fits cases where you want programmatic listener creation, custom lifecycle control, or integration without `@RabbitListener`.

### 4.1. Receiving Spring AMQP Messages

```java
import com.rabbitmq.stream.Environment;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.MessageListener;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;

@Configuration
public class ProgrammaticStreamListenerConfig {

    @Bean
    StreamListenerContainer orderAuditContainer(Environment environment,
                                               AuditService auditService) {
        StreamListenerContainer container =
                new StreamListenerContainer(environment);

        container.setQueueNames("orders.audit.stream");
        container.setConsumerCustomizer((id, builder) ->
                builder.name("audit-projection-v1"));

        MessageListener listener = message -> {
            String orderId = new String(
                    message.getBody(), StandardCharsets.UTF_8);
            auditService.persistOnce(orderId);
        };

        container.setupMessageListener(listener);
        return container;
    }
}
```

This is a **Spring AMQP `Message`** listener: the callback receives `org.springframework.amqp.core.Message` (via `MessageListener`) and does not receive the stream `Context` directly. When managed as a Spring `@Bean`, the container participates in the application lifecycle. You must implement `persistOnce` in the service layer with transactions and idempotency.

What each step does:

- `new StreamListenerContainer(environment)`: creates the container bound to a specific stream environment.
- `setQueueNames("orders.audit.stream")`: targets **one** stream. Do not pass multiple queues to a stream container as you might with some traditional AMQP containers.
- `setConsumerCustomizer(...)`: customizes the native `ConsumerBuilder` before the consumer is built, e.g., setting a name and offset strategy.
- `setupMessageListener(listener)`: registers the message-handling callback.
- `start()` / `stop()` lifecycle is managed by the container/Spring; never spin up duplicate containers on each incoming request.

### 4.2. Customizing the Starting Offset

In the native stream client, a consumer can default to **`OffsetSpecification.next()`** when no stored offset exists, reading only new events. To build a projection from history, specify it explicitly:

```java
container.setConsumerCustomizer((id, builder) ->
        builder.name("audit-rebuild-v1")
               .offset(com.rabbitmq.stream.OffsetSpecification.first()));
```

`first()` starts from the **oldest record still retained**, not necessarily the very first event ever emitted by the system. When a named consumer already has a broker-stored offset, that stored offset can take precedence on restart. For an independent replay, use a new consumer name or actively manage tracking/replay; do not assume setting `first()` always ignores an existing checkpoint.

### 4.3. Managing Lifecycle Manually

If you construct a container inside a service rather than registering a Spring bean, explicitly call `start()`, `stop()`, and close `Environment` on shutdown. When registered via `@Bean` and managed by Spring, avoid redundant `start()` calls.

For monitoring, you can inspect `isRunning()`, consumer status, and stream metrics. `isRunning()` reflects lifecycle state—it **does not prove** the consumer is keeping up with broker offsets or that database projections are current.

## 5. StreamRabbitListenerContainerFactory: Integrating @RabbitListener

With annotations, Spring uses `StreamRabbitListenerContainerFactory` to build the container for each endpoint. Each `@RabbitListener` method can select a named factory. Underneath, the container is still a `StreamListenerContainer`.

### 5.1. Factory Receiving Spring AMQP Messages or Converted Payloads

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.listener.RabbitListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;

@Configuration
@EnableRabbit
public class AnnotatedStreamConfig {

    @Bean("streamListenerFactory")
    RabbitListenerContainerFactory<StreamListenerContainer>
    streamListenerFactory(Environment environment) {

        StreamRabbitListenerContainerFactory factory =
                new StreamRabbitListenerContainerFactory(environment);

        factory.setConsumerCustomizer((listenerId, builder) ->
                builder.name("orders-audit-reader-v1")
                       .offset(OffsetSpecification.first()));
        return factory;
    }
}
```

`@EnableRabbit` enables `@RabbitListener` detection; many Spring Boot AMQP projects already enable it via auto-configuration, but including it here keeps the example self-contained.

Listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderAuditStreamListener {
    private final AuditService auditService;

    public OrderAuditStreamListener(AuditService auditService) {
        this.auditService = auditService;
    }

    @RabbitListener(
            id = "ordersAuditReader",
            queues = "orders.audit.stream",
            containerFactory = "streamListenerFactory")
    public void onEvent(String orderId) {
        auditService.persistOnce(orderId);
    }
}
```

With the default `setNativeListener(false)`, the adapter converts the native stream message into a Spring AMQP `Message` and applies Spring's listener binding to populate `String` or DTO parameters via `MessageConverter`. `AuditService` represents your business service; for JSON DTOs, configure a matching converter and govern schemas/versions.

### 5.2. Which Annotation Attributes Are Supported?

With `StreamRabbitListenerContainerFactory`, per the Spring AMQP documentation, supported `@RabbitListener` attributes mainly include:

| Attribute | With Stream factory | Notes |
|---|---|---|
| `id` | Yes | Endpoint identifier; useful for operations |
| `queues` | Yes, **one stream name** | Do not list multiple streams in one listener |
| `containerFactory` | Yes | Selects the stream factory instead of the default AMQP factory |
| `autoStartup` | Yes | Controls automatic container startup |
| `concurrency` | **Does not apply like SMLC/DMLC** | Configure stream consumers via the native client and stream/super-stream architecture |
| Other AMQP attributes | May be ignored | Do not assume `ackMode`, exclusive, priority, or queue error handling share identical semantics |

Common mistake:

```java
@RabbitListener(
        queues = "orders.audit.stream",
        concurrency = "8",
        containerFactory = "streamListenerFactory")
public void onEvent(String body) {
    // You cannot rely on concurrency=8 to create 8 stream consumers.
}
```

To scale, run multiple consumers according to the right stream pattern, or use a **super stream** with partitions and single active consumer. Understand distribution/replay semantics for each case; do not force `SimpleRabbitListenerContainerFactory` `prefetch` or `concurrentConsumers` tuning onto stream listeners.

### 5.3. Naming Factories to Avoid Accidental Selection

If an application consumes both classic queues and streams, define two distinct factories:

- `rabbitListenerContainerFactory` for regular AMQP 0-9-1 listeners (when needed).
- `streamListenerFactory` for streams.

A `@RabbitListener` that omits `containerFactory` may pick up the application's default factory and use the wrong listener mechanism. Explicit naming prevents hard-to-diagnose bugs.

## 6. Native Stream Listener: Accessing Context and Storing Offsets Yourself

For direct access to stream-specific metadata and offsets, the factory supports `setNativeListener(true)`. The method can then accept:

- `com.rabbitmq.stream.Message`: the native RabbitMQ Stream Java Client message.
- `com.rabbitmq.stream.MessageHandler.Context`: context carrying offset info and the `storeOffset()` API.

### 6.1. Configuring a Native Factory

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import org.springframework.amqp.rabbit.listener.RabbitListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;

@Configuration
public class NativeStreamListenerConfig {

    @Bean("nativeStreamFactory")
    RabbitListenerContainerFactory<StreamListenerContainer>
    nativeStreamFactory(Environment environment) {

        StreamRabbitListenerContainerFactory factory =
                new StreamRabbitListenerContainerFactory(environment);

        factory.setNativeListener(true);
        factory.setConsumerCustomizer((listenerId, builder) -> {
            builder.name("orders-audit-native-v1")
                   .offset(OffsetSpecification.first())
                   .manualTrackingStrategy();
        });
        return factory;
    }
}
```

`manualTrackingStrategy()` requires the **application** to choose when to save offsets; it is not consumer `basicAck`. Keep the consumer name stable if you want to resume from the previous run's checkpoint.

### 6.2. Process Then Checkpoint

```java
import com.rabbitmq.stream.Message;
import com.rabbitmq.stream.MessageHandler.Context;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class NativeOrderAuditListener {
    private final AuditService auditService;

    public NativeOrderAuditListener(AuditService auditService) {
        this.auditService = auditService;
    }

    @RabbitListener(
            id = "nativeOrdersAudit",
            queues = "orders.audit.stream",
            containerFactory = "nativeStreamFactory")
    public void onStreamMessage(Message message, Context context) {

        String orderId = new String(
                message.getBodyAsBinary(), StandardCharsets.UTF_8);

        // Service must finish its transaction before returning.
        auditService.persistOnce(orderId);

        // Checkpoint the stream after business writes are durable.
        context.storeOffset();
    }
}
```

This is an instructional example favoring clarity. **Storing the offset after every single message creates heavy metadata writes and lowers throughput.** Under high load, checkpoint every N messages or time interval, persist checkpoints externally in the same transaction where suitable, or pick a tracking strategy aligned with your RPO/RTO targets.

**If `persistOnce(...)` fails, never call `storeOffset()` as if processing succeeded.** Advancing the offset past a failed record can cause restarts from that checkpoint to skip the message. Build retries and durable error persistence before advancing the checkpoint.

### 6.3. Comparing Standard and Native Listeners

| Aspect | Spring AMQP style | Native stream style |
|---|---|---|
| Factory | Default `StreamRabbitListenerContainerFactory` | Same factory with `setNativeListener(true)` |
| Parameters | `String`, DTO, or `org.springframework.amqp.core.Message` | `com.rabbitmq.stream.Message`, `MessageHandler.Context` |
| Converter | Spring AMQP converters/adapters | Native message and suitable codecs/converters |
| Offset access | Less direct in method signature | `context.offset()`, `context.storeOffset()` |
| When to use | Simple consumers, business payloads | Checkpointed replay, offset tracing, fine-grained control |
| Main risk | Confusing queue semantics, wrong converter | Checkpointing too early/too often, skipping business errors |

Do not share one factory across both native and Spring listener modes when endpoints require different method signatures. Define separate beans to keep configuration readable and testable.

## 7. RabbitStreamTemplate for Generating Test Data

The stream producer side typically uses `RabbitStreamTemplate`, echoing parts of `RabbitTemplate`'s API while publishing via the RabbitMQ Stream Java Client.

```java
import com.rabbitmq.stream.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;

@Configuration
public class StreamProducerConfig {
    @Bean
    RabbitStreamTemplate orderAuditStreamTemplate(Environment environment) {
        RabbitStreamTemplate template =
                new RabbitStreamTemplate(environment, "orders.audit.stream");
        template.setProducerCustomizer((stream, builder) ->
                builder.name("orders-audit-publisher"));
        return template;
    }
}
```

Sending example:

```java
import java.util.concurrent.CompletableFuture;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import org.springframework.stereotype.Service;

@Service
public class AuditEventPublisher {
    private final RabbitStreamTemplate template;

    public AuditEventPublisher(RabbitStreamTemplate template) {
        this.template = template;
    }

    public CompletableFuture<Boolean> publish(String orderId) {
        return template.convertAndSend(orderId);
    }
}
```

`convertAndSend(...)` returns a `CompletableFuture<Boolean>`. Applications must observe completion, Boolean status, and exceptions per the stream publisher contract—**never** equate “method invoked” with “broker confirmed successful publish.” When connection errors leave the outcome unknown, the same event may be resent; design durable event IDs, deduplication, and producer recovery.

The RabbitMQ Stream Java Client supports **producer deduplication** based on producer name and publishing ID when configured properly. It does not replace consumer idempotency or guarding against duplicate side effects in the database.

## 8. Offsets, Consumer Names, and Replay: The Core of Stream Processing

The RabbitMQ Stream Java Client supports several starting positions:

| Offset specification | Practical meaning |
|---|---|
| `OffsetSpecification.first()` | Starts at the first record **still within retention** |
| `OffsetSpecification.last()` | Starts near the end of the stream, potentially receiving the latest available chunk |
| `OffsetSpecification.next()` | Receives only messages written **after subscription starts** |
| `OffsetSpecification.offset(n)` | Requests starting from a specific stream offset |
| `OffsetSpecification.timestamp(...)` | Picks a starting position by timestamp when supported by the native client |

Note that **offsets are not necessarily contiguous per message**. Streams also store internal entries such as offset-tracking records; never use `(offset + 1) % 1000` to assume exactly 1,000 messages have passed.

### 8.1. Why Does the Consumer Name Matter?

Server-side offset tracking requires a **consumer name**. This name represents the read position of a logical group managed by the application.

Example:

```text
orders.audit.stream
    ├─ consumer name = "audit-projection-v1": last stored offset 600
    └─ consumer name = "finance-report-v1": last stored offset 220
```

Both read the stream without **competing to delete each other's data**. Accidentally reusing the same consumer name across two uncoordinated instances can interleave stored offsets and corrupt the resume point. When scaling across instances, define group semantics/single active consumer or use explicit partitions.

### 8.2. Automatic Tracking

For a **named consumer**, the native client enables an automatic tracking strategy by default (unless disabled). It periodically stores offsets based on message count or time thresholds. This is simple, though crashing before the latest flush can replay a recently processed slice. Business handlers must therefore be idempotent.

Automatic tracking is typically configured via `ConsumerBuilder` inside `setConsumerCustomizer`. Explicit example for clarity:

```java
factory.setConsumerCustomizer((id, builder) ->
        builder.name("analytics-v1")
               .offset(OffsetSpecification.first())
               .autoTrackingStrategy()
               .messageCountBeforeStorage(500)
               .flushInterval(java.time.Duration.ofSeconds(5)));
```

**500 and 5 seconds are illustrative values** that should be tuned for throughput and acceptable replay bounds. When a consumer with the same name restarts, a previously stored offset can take precedence instead of always restarting from `first()`.

### 8.3. Manual Tracking and When to Checkpoint

With manual tracking, the application calls `context.storeOffset()` **after** the work represented by that offset succeeds. Suppose a consumer processes sequentially:

```text
offset 100 -> DB commit succeeded
offset 101 -> DB commit succeeded
offset 102 -> DB error
offset 103 -> received, not yet safe to checkpoint
```

The application must not save checkpoint `103` while `102` has neither been processed nor durably recorded as failed per contract. Checkpointing is not a “fail only item 102 and move on to 103” mechanism like NACK requeue. To skip a poison message, persist an error record durably and define explicit replay and reconciliation rules.

### 8.4. Checkpoints Can Lag Behind or Duplicate DB Commits

**DB commit** and **stream offset storage** do not share an atomic transaction:

```mermaid
sequenceDiagram
    autonumber
    participant S as RabbitMQ Stream
    participant C as Stream consumer
    participant DB as Projection DB
    S->>C: Message offset 50
    C->>DB: Insert projection with eventId
    DB-->>C: Commit OK
    Note over C,S: Crash before storeOffset
    C--xS: Connection lost
    S->>C: Resume from old stored offset
    C->>DB: Check whether eventId was processed
    DB-->>C: Duplicate, skip side effect
    C->>S: Store offset when safe
```

Hence **at-least-once processing + idempotency** is the practical design. If you want checkpoints stored inside the business database for exact recovery, use an external offset store updated in the same transaction as the projection. You must then configure native subscription/resubscription to read from that DB-saved checkpoint rather than merely swapping out `storeOffset()`.

## 9. Error Handling, Retries, and “Dead-Lettering” with Streams

Streams do not use the same per-message `basicAck`/`basicNack` model as AMQP 0-9-1 queues. Because data stays in the log, a processing error does not automatically make the broker delete or requeue that single record like a queue. You need **offset-aware error handling**.

### 9.1. Three Common Strategies

| Option | Best when | Notes |
|---|---|---|
| Bounded in-place retries | Transient infrastructure errors, idempotent operations | Use backoff, cap attempts, avoid blocking the consumer too long |
| Write failed event to **error store/queue** then checkpoint | Poison messages; pipeline must keep moving | Must persist error **durably before** checkpointing; separate replay/recovery |
| Halt or isolate consumer/partition | Strict ordering required; cannot skip records | Alert, fix upstream/root cause, adjust offset deliberately |

If `eventId=E-102` is a failing record, merely logging and calling `storeOffset()` will cause restarts to skip past it without preserving the record for repair and replay. That creates **silent business data loss**, even though the record remains in the stream until retention expires.

### 9.2. Retries in StreamListenerContainer

Spring AMQP lets you configure an **advice chain** on stream listener containers. For **native stream listeners**, `StreamRetryOperationsInterceptorFactoryBean` supports **stateless retry** paired with an appropriate `StreamMessageRecoverer`.

Key distinctions:

- Stateless retry **re-invokes the callback** after failure, so side effects executed in an earlier attempt may repeat.
- Spring AMQP documentation notes that **stateful retry is not supported** on stream containers within this API scope.
- A `MessageRecoverer` built for standard queues should not be blindly attached to a native stream listener.
- A stream recoverer is not equivalent to a broker DLX: moving a failed event to an error stream or queue requires **explicitly publishing it and verifying the result**.

Pseudocode illustrating the flow:

```text
handle(nativeMessage, context):
    try:
        validate(payload)
        updateProjectionIdempotently(payload)
        storeOffsetWhenSafe(context)
    catch temporaryError:
        retryWithBoundedBackoff()
    catch permanentError:
        persistErrorEventAndConfirm()
        storeOffsetWhenSafe(context)
```

When processing multiple messages concurrently, **never checkpoint past unfinished offsets**. Completing offset 105 does not mean offset 103 succeeded. Track contiguous completed offsets or process sequentially per partition and offset.

### 9.3. Stream Retention Caps Replay

If retention is 3 days and a consumer is down for 5 days, old offsets may already be purged from the stream. Having a checkpoint cannot restore data already removed by retention. For long-term audit or rebuild needs, configure sufficient retention, archive events to an event store/cold storage, or maintain snapshots.

Factor in disk capacity, replication factor, replay latency, and consumer speed. Time/size retention drops **segments**, so cutoffs do not align exactly to individual message timestamps.

## 10. Super Streams and Scaling Consumer Count

A **super stream** is a logical stream composed of multiple **partition streams**, enabling key-based routing to scale throughput. Pick a stable partition key such as `customerId` or `aggregateId` when per-key ordering is needed.

```mermaid
flowchart LR
    P["Order producer"]
    SS["Super stream<br/>orders.super"]
    S0["Partition 0"]
    S1["Partition 1"]
    S2["Partition 2"]
    C0["Consumer partition 0"]
    C1["Consumer partition 1"]
    C2["Consumer partition 2"]
    P --> SS
    SS --> S0 --> C0
    SS --> S1 --> C1
    SS --> S2 --> C2
```

`StreamListenerContainer` provides `superStream(...)` to configure consumers for a super stream, including **single active consumer** support.

Programmatic example, separate from the single-stream listener in section 4:

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import org.springframework.amqp.core.MessageListener;
import org.springframework.context.annotation.Bean;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;

@Bean
StreamListenerContainer ordersSuperStreamContainer(
        Environment environment, AuditService auditService) {

    StreamListenerContainer container =
            new StreamListenerContainer(environment);

    container.superStream("orders.super", "orders-projection-v1", 3);

    MessageListener listener = message ->
            auditService.persistOnce(
                new String(message.getBody(),
                        java.nio.charset.StandardCharsets.UTF_8));

    container.setupMessageListener(listener);
    container.setConsumerCustomizer((id, builder) ->
            builder.offset(OffsetSpecification.first()));
    return container;
}
```

This illustrates a setup **assuming super stream `orders.super` is already provisioned** with at least three partitions. Consumers and partitions must match your native client version; actual concurrency also depends on `Environment` and connection limits. Spring AMQP documentation notes that when concurrency exceeds one, `Environment.maxConsumersByConnection` affects actual consumer count; setting it to `1` may be necessary to achieve the desired concurrency.

**Super streams do not provide global ordering.** Expect only per-partition/per-key ordering when producers route consistently and consumers process in order. When repartitioning or changing partition counts, plan routing transitions, offset reconciliation, and version/idempotency guards.

## 11. Observability, Operations, and Container Lifecycle

### 11.1. Recommended Metrics

| Category | Metrics to monitor |
|---|---|
| Stream storage | Disk usage, retention, segment count, replication/leader status |
| Consumer progress | Read offset, stored offset, distance from latest data (lag) |
| Business processing | Events/s, latency, error rate, duplicates, transaction commits |
| Reliability | Retries, events in error store, replay count, checkpoint failures |
| Lifecycle | `isRunning()`, reconnects, consumer recovery, listener restarts |
| Tracing | Consumer name, stream name, offset, event ID, trace ID |

Since Spring AMQP 3.0.5, stream templates and containers integrate **Micrometer Observation**. Enable it via `setObservationEnabled(true)` on the factory/container to record traces/timings and custom observation conventions. Enable according to your version and instrumentation stack; avoid enabling two overlapping timing mechanisms that double-count metrics.

Example:

```java
factory.setObservationEnabled(true);
```

Traces and logs should include `eventId` along with consumer name/stream/offset to correlate producer and consumer execution. **Offsets do not replace event IDs** because offsets are scoped to a stream/partition, whereas event IDs enforce business-level deduplication.

### 11.2. Performance Tuning

- Use the native stream protocol when you need high throughput, replay, and offset tracking.
- Avoid checkpointing **too frequently** if recovering recent progress suffices; balance offset metadata overhead against acceptable replay volume.
- If consumers perform slow DB/API calls, use bounded batch processing while keeping commits and checkpoints safe.
- Control the number of consumers sharing one `Environment`, executor queue depths, and broker I/O load.
- Size retention to cover maximum consumer downtime, replay needs, disk capacity, and replication.
- With super streams, choose partition keys and counts based on real throughput; a hot key can still create a bottleneck.
- When transactional processing is needed, combine idempotency, bounded retries, and state stores rather than assuming offset tracking provides end-to-end exactly-once semantics.

## 12. Common Issues and Troubleshooting

| Symptom | Possible cause | What to check |
|---|---|---|
| App connects to AMQP, stream listener does not run | Stream plugin/port 5552 unavailable | Stream protocol listener, credentials, firewall |
| `@RabbitListener` does not receive from stream | Wrong standard AMQP factory selected | `containerFactory="streamListenerFactory"` |
| Listener reads new messages, misses history | Consumer defaults to `next()` | `OffsetSpecification.first()` and existing stored offsets |
| Changed to `first()`, still resumes at old spot | Named consumer has a broker-stored offset | Consumer name, server-side stored offset |
| Restart reprocesses a few messages | Latest offset not flushed/stored before crash | Tracking strategy and idempotency |
| Native listener does not receive `Context` | `setNativeListener(true)` not enabled | Native factory and method signature |
| Calling `basicAck` has no effect | Native streams do not use queue-style delivery ACKs | Use tracking strategy and checkpoints |
| Offset advances, DB is missing records | Checkpointed before commit or swallowed error | Transaction boundaries and `storeOffset()` placement |
| One bad event stalls replay | Poison message with unbounded retries | Bounded retry, error store, checkpoint decision |
| Scaling with `concurrency="8"` has no effect | Annotation attribute does not scale stream containers like SMLC | Partitions/super streams and native client config |
| Lag grows even while `isRunning()` is true | Slow handler/downstream or too few consumers | Offset lag, throughput, DB/API latency |
| Old data missing during replay | Retention already purged segments | Retention config, archives, snapshots |

## 13. Hands-On Exercises

### Exercise 1 — Create a Stream and Consume via @RabbitListener

Create `orders.audit.stream` using `StreamAdmin`, declare `streamListenerFactory`, and add a listener accepting `String`. Publish 5 order IDs using `RabbitStreamTemplate`. Verify the listener receives the payloads and contrast the stream protocol with an AMQP queue.

### Exercise 2 — Consuming Directly with StreamListenerContainer

Replace the annotated listener with `StreamListenerContainer` from section 4. Create the bean, register a `MessageListener`, and test starting/stopping the container. Explain how a programmatically managed container differs from a factory creating listeners for `@RabbitListener`.

### Exercise 3 — First, Next, and Stored Offsets

Use a stream containing 10 records. Create a new consumer name with `first()` to read from the start of retained data; restart with the same name after storing an offset to observe resuming. Compare with a new consumer using `next()`.

### Exercise 4 — Native Listener and Manual Tracking

Enable `setNativeListener(true)`, accept `Message` and `Context`, process 10 records, and call `storeOffset()` at a safe checkpoint. Stop the process before checkpointing and restart to observe replay behavior.

### Exercise 5 — Crash After DB Commit but Before Checkpoint

Simulate processing event `E-1001` where the DB commits and the app crashes before `storeOffset()`. On restart, the event may arrive again. Add a unique constraint on `eventId` to ensure side effects do not duplicate.

### Exercise 6 — Permanent Error and Error Store

Send a malformed payload as the 3rd message. Do not checkpoint past it until writing it to a durable error store. After recording the error successfully, advance the checkpoint per contract and test replaying the fixed error event individually.

### Exercise 7 — Super Stream

Provision a three-partition super stream. Use `StreamListenerContainer.superStream(...)` with three consumers and publish events keyed by `orderId`. Observe message distribution across partitions and verify consistent routing when sending the same key repeatedly.

### Exercise 8 — Retention and Replay

Configure short retention in a test environment, publish data, and wait for segment retention cleanup. Start an older consumer to see which data remains replayable. Propose retention, archiving, and alerting settings aligned with recovery SLAs.

## 14. Self-Check Questions

1. How do `StreamListenerContainer` and `StreamRabbitListenerContainerFactory` differ in responsibility?
2. Why can't you use `SimpleRabbitListenerContainerFactory` directly to configure native stream offset tracking?
3. On a stream, is `storeOffset()` equivalent to `basicAck(deliveryTag)` deleting a message?
4. Does switching to `OffsetSpecification.first()` guarantee reading from the beginning if an existing consumer name already has a stored offset?
5. Why does a crash between DB commit and checkpointing cause duplicates, and how do you handle it safely?
6. When using `@RabbitListener` with a stream factory, does `concurrency` behave the same as on SMLC?
7. What configuration is required for a native listener to receive `com.rabbitmq.stream.Message` and `Context`?
8. Does a consumer checkpointing offset 200 cause the stream to immediately delete records 1–200?
9. If a stream has 3-day retention and a consumer is offline for 5 days, can a stored offset recover the full history?
10. Why does a super stream not automatically provide global ordering across all partitions?
11. If an event fails permanently, why can merely logging it and advancing the checkpoint lose business data?
12. Which metric tells a running listener apart from a listener actually keeping up with producers?

## Key Takeaways

- **`StreamListenerContainer`** manages programmatically configured stream consumers; **`StreamRabbitListenerContainerFactory`** creates stream containers for `@RabbitListener`.
- Both rely on `com.rabbitmq.stream.Environment` and the RabbitMQ Stream Java Client rather than operating like standard AMQP queue containers.
- **Streams keep messages according to retention; consumers track offsets.** Never assume ACKs delete messages as in classic/quorum queues.
- When you need `Context` and explicit checkpointing, use a **native listener** with `setNativeListener(true)` and `manualTrackingStrategy()`.
- **Checkpoint only after durable processing**; DB commits and offset stores are not atomic, so retries, idempotency, and error stores remain essential.
- For multiple consumers, use **partition/super stream** strategies, consumer names, and appropriate offset tracking. Monitor lag, errors, and retention to keep Spring AMQP systems reliable.

## References

- [Spring AMQP — Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html)
- [Spring AMQP — StreamRabbitListenerContainerFactory API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/rabbit/stream/config/StreamRabbitListenerContainerFactory.html)
- [Spring AMQP — StreamListenerContainer API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/rabbit/stream/listener/StreamListenerContainer.html)
- [RabbitMQ — Streams and Super Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ Stream Java Client — Consumer, Offset Tracking and Super Streams](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/)
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)

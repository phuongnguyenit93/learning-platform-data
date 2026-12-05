# Reading Spring Messages or Native Stream Messages

When integrating **RabbitMQ Streams** into **Spring AMQP**, the same record in a stream can arrive in your application in two different forms: a converted **Spring AMQP `Message`** or a **native `com.rabbitmq.stream.Message`** from the RabbitMQ Stream Java Client. Choosing the right message type makes business handling cleaner, or preserves direct access to native properties and the stream **offset**.

This lesson belongs to the **RabbitMQ Streams** chapter of the **SPRING_AMQP** module. Building on `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, ACK/NACK, retries, and dead-lettering, we move to the append-only log model and clarify similarities and differences with AMQP 0-9-1 queues. The focus is on **reading Spring Messages or native stream messages**, declaring `StreamRabbitListenerContainerFactory`, converting payloads, handling `MessageHandler.Context`, and safely saving processed positions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `org.springframework.amqp.core.Message`, `org.springframework.messaging.Message<?>`, and `com.rabbitmq.stream.Message`.
2. Explain why `StreamListenerContainer` and `StreamRabbitListenerContainerFactory` differ from `SimpleMessageListenerContainer` / `DirectMessageListenerContainer`.
3. Configure a listener to receive a **Spring AMQP `Message`** or `String` payload using default conversion.
4. Configure `setNativeListener(true)` so a method receives a **native stream `Message`** alongside `MessageHandler.Context`.
5. Read bodies, application properties, offsets, and stream names, and choose starting positions with `OffsetSpecification`.
6. Understand that `context.storeOffset()` **saves the processed position** rather than acting like `basicAck()` deleting a message from a queue.
7. Handle errors, replay, duplicates, and retention when applications persist durable state.
8. Experiment with both listener modes on the same stream and diagnose common configuration mistakes.

## 2. First: Streams Differ from Traditional Work Queues

RabbitMQ Streams use an **append-only log** storing messages by offset. Consumers can re-read data still within retention by choosing a starting position. Messages are normally **not deleted just because a consumer read them or stored an offset**.

By contrast, traditional queue flows over AMQP 0-9-1 receive deliveries and use consumer ACK/NACK so the broker knows when a message is handled and can remove it from the queue.

| Criterion | Work queue (classic/quorum, AMQP 0-9-1) | RabbitMQ Streams via Stream Java Client |
| --- | --- | --- |
| Primary model | Distributes tasks to consumers; messages are processed/ACKed per delivery. | Sequential log; multiple consumers can read independently. |
| Read position | Broker dispatches ready messages; per-channel delivery tags. | Consumer picks **offset**: first, next, last, numeric offset, or timestamp per client. |
| After processing | ACK relates to broker delivery tracking in the queue. | **Store offset** records consumer progress; message stays in the stream until retention removes it. |
| Re-reading history | Cannot automatically replay deliveries already ACKed and removed from a normal queue. | Can replay from any offset still retained in the log. |
| Duplicate handling | Can happen when ACKs drop or producers resend. | Can happen on replay/restart, lagging checkpoints, or duplicate producer sends. |
| Data guarantees | Queue durability, message persistence, ACKs, and replication. | Retention, stream replication, producer confirms, and consumer offset tracking. |
| Typical Spring consumer | SMLC/DMLC and `@RabbitListener`. | `StreamListenerContainer`, `StreamRabbitListenerContainerFactory`, and `@RabbitListener`. |

**Protocol distinction:** RabbitMQ Stream Java Client uses the **RabbitMQ Stream protocol** typically on port **5552**, not the AMQP 0-9-1 channel on port **5672**. Streams use an AMQP 1.0–compatible message format internally, while consumption and offset management follow the stream protocol.

RabbitMQ also allows accessing a *stream queue* over AMQP 0-9-1 in some scenarios. This lesson chooses the **Spring Rabbit Stream integration**, as that is where `StreamRabbitListenerContainerFactory`'s Spring Message vs. native Message modes live.

```mermaid
flowchart LR
    P["RabbitStreamTemplate<br/>or Stream producer"] --> S[("RabbitMQ Stream<br/>append-only log")]
    S --> CON["StreamListenerContainer"]
    CON --> SW{"nativeListener?"}
    SW -- "false (default)" --> CV["StreamMessageConverter"]
    CV --> SM["Spring AMQP Message<br/>or String payload"]
    SW -- "true" --> RM["com.rabbitmq.stream.Message<br/>+ Context"]
    RM --> O["Process & store offset"]
    SM --> B["Business processing"]
```

Both branches read the same *stream infrastructure type*. The `nativeListener` toggle controls **which message representation your app receives**—it does not turn a stream into a queue or automatically enable exactly-once semantics.

## 3. Three Classes Named `Message`: Do Not Import the Wrong One

“Spring Message” can refer to two classes in the Spring ecosystem. When working with RabbitMQ Streams, always verify the **fully qualified name**:

| Type | Package / interface | Contents and usage |
| --- | --- | --- |
| **Spring AMQP Message** | `org.springframework.amqp.core.Message` | Holds `byte[] body` and `MessageProperties`; converted from a native stream message by `StreamMessageConverter`. |
| **Spring Messaging Message** | `org.springframework.messaging.Message<T>` | Holds a typed `T` payload and headers map; appears in annotated methods after adapter/conversion layers. |
| **RabbitMQ native Stream Message** | `com.rabbitmq.stream.Message` | Stream Java Client message type; exposes `getBodyAsBinary()`, `getProperties()`, `getApplicationProperties()`, and AMQP 1.0–style properties. |

**Important:** use `import org.springframework.amqp.core.Message;` in Spring message listeners, and `import com.rabbitmq.stream.Message;` in native listeners. Letting an IDE auto-import the wrong one and casting manually can break argument conversion or lose access to the native context.

Offset information lives on **`com.rabbitmq.stream.MessageHandler.Context`**, not in `getPublishingId()`. Publishing ID is used for stream publisher deduplication; it is **not the consumer offset** and not an implicit business identifier.

### How Does a Spring AMQP Message Retain Stream Metadata?

For stream integration, Spring provides `org.springframework.rabbit.stream.support.StreamMessageProperties`, extending `MessageProperties`. It preserves relevant message properties and can provide the stream `getContext()` when the message was converted from a delivery.

```java
import org.springframework.amqp.core.Message;
import org.springframework.rabbit.stream.support.StreamMessageProperties;

void inspect(Message springMessage) {
    byte[] body = springMessage.getBody();

    if (springMessage.getMessageProperties()
            instanceof StreamMessageProperties streamProps) {
        var context = streamProps.getContext();
        if (context != null) {
            System.out.printf(
                "stream=%s offset=%d bytes=%d%n",
                context.stream(), context.offset(), body.length);
        }
    }
}
```

`getContext()` can return `null`—for instance, when a `StreamMessageProperties` is constructed outside a consumer callback. Therefore, **check for null** before reading or storing the offset. This API comes from **Spring AMQP 2.4+ stream support**, not standard AMQP messages in general.

## 4. Preparing RabbitMQ Streams and Dependencies

Using the stream integration requires:

- A RabbitMQ broker with the **stream plugin** enabled and stream protocol port reachable, typically **5552**, plus the provisioned stream or topology.
- The **`org.springframework.amqp:spring-rabbit-stream`** library matching your other Spring AMQP modules (usually managed by a BOM or Spring Boot).
- A `com.rabbitmq.stream.Environment` bean for creating native producers/consumers, or Spring Boot auto-configuration if supported by your Boot version and starter.
- An actual stream with matching permissions; in stream-protocol-only apps, provision via `StreamAdmin` rather than assuming `RabbitAdmin` will run over an AMQP 0-9-1 connection.

Gradle example **omitting explicit versions when using an appropriate BOM**:

```gradle
dependencies {
    implementation "org.springframework.amqp:spring-rabbit-stream"
    // May also require Spring Boot starter / AMQP modules aligned
    // with your application's version line.
}
```

**Version compatibility:** Spring AMQP introduced RabbitMQ Stream Java Client integration in **2.4**. Examples and API references here primarily target **Spring AMQP 3.2.x** and stream APIs retained in newer releases. Starting with Spring AMQP **3.0**, `RabbitStreamTemplate`'s async publish methods return `CompletableFuture<Boolean>` instead of 2.4.x's `ListenableFuture`; do not copy future snippets verbatim onto older versions.

### 4.1 Creating a Stream with StreamAdmin

If the app uses only the stream protocol, `StreamAdmin` is the natural choice to create the stream on startup. Configuration example:

```java
import java.time.Duration;
import com.rabbitmq.stream.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.support.StreamAdmin;

@Configuration
public class AuditStreamTopology {
    public static final String STREAM = "audit.events.stream";

    @Bean
    StreamAdmin auditStreamAdmin(Environment environment) {
        return new StreamAdmin(environment, creator -> {
            creator.stream(STREAM)
                    .maxAge(Duration.ofHours(6))
                    .create();
        });
    }
}
```

Prerequisite: an `Environment` bean exists. `StreamAdmin` uses the stream client to provision streams; `RabbitAdmin` uses a traditional AMQP connection to declare queues, exchanges, and bindings.

Alternatively, you can declare `QueueBuilder.durable("audit.events.stream").stream().build()` with `RabbitAdmin`, though Spring docs note **AMQP-connection admin declaration typically triggers when an AMQP connection opens**. If an app contains only stream components with no SMLC/DMLC or AMQP 0-9-1 connection, a `Queue` bean may not declare on time. `StreamAdmin` avoids that dependency.

**Retention:** `maxAge(6 hours)` above is purely an experimental limit. Once retention purges older segments, consumers cannot replay deleted records. In production, size retention to cover acceptable backlogs and maximum downtime, combined with storage size caps.

### 4.2 Notes on Address Configuration

`Environment` is typically auto-configured by Spring Boot when using a compatible integration. If creating it directly with the Stream Java Client, supply valid host, port, and credentials and manage its lifecycle cleanly; never create a new `Environment` per message.

**Conceptual illustration** (use only when managing the bean manually):

```java
import com.rabbitmq.stream.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class StreamEnvironmentConfig {
    @Bean(destroyMethod = "close")
    Environment streamEnvironment() {
        return Environment.builder()
                .host("localhost")
                .port(5552)
                .username("guest")
                .password("guest")
                .build();
    }
}
```

Do not declare this bean if Spring Boot already provides an `Environment`, or two beans of the same type will create ambiguous injection. RabbitMQ restricts `guest` to local connections by default; in real environments use proper accounts/secrets and TLS per policy. If stream nodes advertise internal addresses unreachable from clients, configure appropriate broker/cluster advertised addresses.

## 5. Configuring a Spring Message Listener (Default Mode)

This is the right fit when business logic only needs familiar Spring message bodies and metadata. By default, `StreamRabbitListenerContainerFactory` **does not enable native listener mode**; the container converts native messages into Spring AMQP `Message` instances before passing them to the `@RabbitListener` adapter.

```java
import com.rabbitmq.stream.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.amqp.rabbit.listener.RabbitListenerContainerFactory;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;

@Configuration
public class SpringStreamListenerConfig {

    @Bean
    RabbitListenerContainerFactory<StreamListenerContainer> springStreamFactory(
            Environment environment) {
        return new StreamRabbitListenerContainerFactory(environment);
    }
}
```

**Reading a raw Spring AMQP `Message`**:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SpringAuditListener {

    @RabbitListener(
        id = "audit-spring",
        queues = AuditStreamTopology.STREAM,
        containerFactory = "springStreamFactory")
    public void handle(Message message) {
        String payload = new String(
            message.getBody(), StandardCharsets.UTF_8);

        String messageId = message.getMessageProperties().getMessageId();
        String contentType = message.getMessageProperties().getContentType();

        System.out.printf(
            "Spring AMQP Message: id=%s type=%s body=%s%n",
            messageId, contentType, payload);

        // Call service to process business data.
    }
}
```

This parameter is **`org.springframework.amqp.core.Message`**. It exposes `getBody()` and `getMessageProperties()` just as in Spring AMQP queue integrations, even though **deliveries arrive over the stream protocol**.

You can also choose a simpler payload signature:

```java
@RabbitListener(
    id = "audit-text",
    queues = AuditStreamTopology.STREAM,
    containerFactory = "springStreamFactory")
public void handleText(String payload) {
    System.out.println(payload);
}
```

**Do not enable both `SpringAuditListener` and `handleText` simultaneously when testing a single consumer.** If both run with separate offset/consumer configs, they may read different positions in the stream or both replay history; they do not act like two competing consumers splitting work on a work queue.

### 5.1 What About `org.springframework.messaging.Message<T>`?

In Spring's annotation-driven model, the adapter can also inject `org.springframework.messaging.Message<T>` for both the converted payload and mapped headers:

```java
@RabbitListener(
    id = "audit-spring-messaging",
    queues = AuditStreamTopology.STREAM,
    containerFactory = "springStreamFactory")
public void handleMessaging(
        org.springframework.messaging.Message<String> message) {

    String body = message.getPayload();
    Object idHeader = message.getHeaders().get("amqp_messageId");
    System.out.printf("payload=%s idHeader=%s%n", body, idHeader);
}
```

This is a **different type** from `org.springframework.amqp.core.Message`. Exact mapped header names depend on converters and adapters; `"amqp_messageId"` is just a common example—never rely on it without checking your project's converter contract. To read raw AMQP metadata with minimal assumptions, use `org.springframework.amqp.core.Message` as shown earlier.

### 5.2 Data Conversion Chain

```text
RabbitMQ Stream native Message
    -> StreamMessageConverter (e.g., DefaultStreamMessageConverter)
    -> Spring AMQP Message + StreamMessageProperties
    -> @RabbitListener adapter / argument conversion
    -> String, DTO, Spring AMQP Message, or Spring Messaging Message
```

The two converter layers are distinct: `StreamMessageConverter` maps **native stream ↔ Spring AMQP Message**, while Spring's `MessageConverter`/argument converters can further turn the body into a `String`, JSON DTO, or another type.

In this lesson, using `byte[]` or UTF-8 `String` avoids default JSON converter quirks. If payloads are JSON and the listener expects `OrderEvent`, configure consistent converters across publisher/consumer and handle schema/versioning rather than assuming arbitrary JSON bytes automatically bind to DTOs.

## 6. Configuring a Native Listener with `setNativeListener(true)`

When you need message annotations, application properties, native bodies, **stream offsets**, or explicit control over when offsets are stored, enable native mode:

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

    @Bean
    RabbitListenerContainerFactory<StreamListenerContainer> nativeStreamFactory(
            Environment environment) {

        var factory = new StreamRabbitListenerContainerFactory(environment);
        factory.setNativeListener(true);

        factory.setConsumerCustomizer((id, builder) -> {
            builder.name("audit-native-consumer-v1")
                    .offset(OffsetSpecification.first())
                    .manualTrackingStrategy();
        });

        return factory;
    }
}
```

Explanation:

- `setNativeListener(true)` creates an adapter capable of invoking methods with **`com.rabbitmq.stream.Message`** and **`MessageHandler.Context`**.
- `name(...)` assigns the consumer name used for offset tracking; keep it stable if the application should resume from previously stored offsets.
- `offset(OffsetSpecification.first())` sets the initial position when no stored offset exists; it does not mean every restart replays from the beginning once tracking state exists.
- `manualTrackingStrategy()` requires the app to explicitly call `context.storeOffset()`, useful when guaranteeing business commits succeed before marking progress.

With multiple consumers/replicas reading the same stream, define an explicit consumer-naming and work-partitioning policy; running two parallel consumers under one tracking name does not automatically form a safe **consumer group**. When single-active or partitioned/super-stream behavior is needed, configure the dedicated Stream Java Client and Spring mechanisms for it.

### 6.1 Listener Reading Native Messages

```java
import java.nio.charset.StandardCharsets;
import com.rabbitmq.stream.Message;
import com.rabbitmq.stream.MessageHandler.Context;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class NativeAuditListener {
    private final AuditService auditService;

    public NativeAuditListener(AuditService auditService) {
        this.auditService = auditService;
    }

    @RabbitListener(
        id = "audit-native",
        queues = AuditStreamTopology.STREAM,
        containerFactory = "nativeStreamFactory")
    public void onEvent(Message message, Context context) {

        String text = new String(
            message.getBodyAsBinary(), StandardCharsets.UTF_8);

        var properties = message.getProperties();
        var applicationProperties = message.getApplicationProperties();

        System.out.printf(
            "native: stream=%s offset=%d body=%s props=%s app=%s%n",
            context.stream(),
            context.offset(),
            text,
            properties,
            applicationProperties);

        // Business effect must complete durably or idempotently
        // before storing the offset.
        auditService.processIdempotently(context.stream(),
                                         context.offset(), text);

        context.storeOffset();
    }
}
```

`AuditService` is an illustrative business service. `processIdempotently(...)` should ensure its transaction commits before returning. If it throws an exception, `storeOffset()` is skipped; subsequent retry/replay depends on stream client tracking and your error-handling strategy.

Two crucial APIs:

- `message.getBodyAsBinary()` returns the raw payload bytes; `getBody()` may return a codec-dependent object and **is not guaranteed to be `byte[]`**.
- `context.offset()` and `context.stream()` identify the delivery's **position** in the stream. They live on the context, not on AMQP 0-9-1's `MessageProperties.getDeliveryTag()`.

**Never call `channel.basicAck(...)`** inside a native listener: the stream client exposes no AMQP 0-9-1 channel or delivery tag on this path. Storing offsets via context is a distinct mechanism from queue ACKs.

### 6.2 What If You Want Spring AMQP Message While Still Calling storeOffset()?

You can access `StreamMessageProperties.getContext()` in Spring message mode, provided the factory uses a matching tracking configuration:

```java
import org.springframework.amqp.core.Message;
import org.springframework.rabbit.stream.support.StreamMessageProperties;

void onSpringMessageWithOffset(Message message) {
    if (!(message.getMessageProperties()
            instanceof StreamMessageProperties props)) {
        throw new IllegalStateException("Not a stream message");
    }

    var context = props.getContext();
    if (context == null) {
        throw new IllegalStateException("Missing stream context");
    }

    // Store only after the business transaction commits.
    processIdempotently(message.getBody());
    context.storeOffset();
}
```

In this case, you still configure the **consumer builder** for manual tracking just like in the native branch. Choosing Spring `Message` does not lock you out of stream features, though **native mode is cleaner** when working directly with `MessageHandler.Context` and native messages.

## 7. Comparing Spring Message and Native Message in Projects

| Criterion | Spring Message (converted) | Native `com.rabbitmq.stream.Message` |
| --- | --- | --- |
| Factory | `StreamRabbitListenerContainerFactory` with `native=false` (default). | Factory with `setNativeListener(true)`. |
| Listener signature | Spring `Message`, `String`, or converter-supported payload. | Stream Java Client `Message` and `MessageHandler.Context`. |
| Reading body | `getBody()` returns `byte[]`; or listener receives converted payload. | `getBodyAsBinary()`; `getBody()` depends on codec. |
| Reading metadata | `MessageProperties`/`StreamMessageProperties`. | `getProperties()`, `getApplicationProperties()`, `getMessageAnnotations()`. |
| Reading offset | Via `StreamMessageProperties.getContext()` if present. | Directly via `context.offset()`. |
| Storing offset | Via context if present and tracking configured. | Explicit `context.storeOffset()` in the method. |
| Business DTO integration | Convenient with Spring message conversion. | Deserialize manually or with chosen codec; more flexible. |
| Library coupling | Business code stays on Spring AMQP abstractions. | Callback/business code touches Stream Java Client API. |
| Best fit | Consumers using Spring layers wanting uniform payloads/headers. | Consumers needing offset control, native properties, or tuned stream pipelines. |

### Practical Selection Guidance

For an audit-log service that simply persists a JSON event to a database, **Spring AMQP `Message`** is usually more concise. When you need offset-driven replay, manual checkpointing after DB commits, codec annotations/application properties, or partition handling, **native `Message` + `Context`** gives direct access to the Stream Java Client.

Neither choice automatically guarantees an exactly-once business effect. You must still design **idempotency**, **offset tracking**, **retention**, and publish/DB transaction coordination.

## 8. Offset Tracking: Where to Start Reading, Where to Save?

A stream's offset grows along the log. When registering a consumer, you choose its starting position:

| Offset specification | Meaning |
| --- | --- |
| `OffsetSpecification.first()` | Reads from the earliest record **still retained** in the stream. |
| `OffsetSpecification.next()` | Waits for new data arriving after attach; skips retained history. |
| `OffsetSpecification.last()` | Starts from the **last written chunk**, not necessarily a single final message. |
| `OffsetSpecification.offset(123L)` | Requests reading from a specific offset if still within retention. |
| Timestamp-based offset | Starts near a given timestamp, subject to API/client support and chunk layout. |

**Do not confuse `last()` with “read only the single newest message”**; RabbitMQ Streams group messages into chunks, so it can deliver multiple messages from the final chunk.

### 8.1 Consumer Name and Stored Offsets

With server-side offset tracking, saved positions are keyed by **consumer name** and stream. Keep that name **stable across restarts** so the consumer resumes near where it stopped. Changing the consumer name on every deployment loses tracking state and falls back to initial offset behavior.

```text
Consumer name = audit-native-consumer-v1

First run, no stored offset yet:
  attach at first
  process offsets 100, 101, 102
  store offset 102

After restart, stored offset = 102:
  application resumes around offset 103
  (per client tracking/initialization rules)
```

Automatically resuming from the stored offset even when `OffsetSpecification.first()` is configured is documented behavior in the RabbitMQ Stream Java Client offset-tracking guide. To replay from the start for a new projection, use a **different consumer name or an explicit offset reset process**; changing `first()` alone may have no effect while a stored offset exists.

### 8.2 Saving Offsets After Business Commits

Wrong order:

```text
storeOffset(102)
    -> DB transaction fails / process dies
    -> restart reads from 103
    -> risks skipping business logic for 102
```

Correct order for at-least-once + idempotency:

```text
Receive offset 102
    -> begin DB transaction
    -> write business effect + dedup marker
    -> DB COMMIT succeeds
    -> context.storeOffset()
    -> if connection drops before/during storeOffset:
         102 may replay
         dedup marker makes business effect a no-op
```

**Storing an offset and committing the DB still do not form one distributed transaction.** When the DB commits but the offset is not saved yet, the record can be re-read. Solve this with a unique key such as `(consumerName, streamName, eventId)` or a stable business identifier inside the DB transaction to keep updates idempotent.

When processing multiple offsets concurrently, never store offset 105 just because item 105 finished while 103 and 104 are still in flight. Resuming at 106 could skip 103/104. If parallelism is needed, track the **highest contiguous processed offset** per stream/partition or serialize offset commits.

### 8.3 Store Offsets Per Message or in Batches?

Calling `storeOffset()` on every message is easy to reason about but generates more metadata traffic. Storing in batches (e.g., every 100 or 1,000 messages) is usually more efficient, at the cost of a larger replay window if the consumer crashes. Balance throughput, recovery time, idempotency, and acceptable duplicate reprocessing.

| Strategy | Pros | Risks / trade-offs |
| --- | --- | --- |
| Store after every message | Minimal replay on restart; easy to follow. | Higher offset-tracking overhead. |
| Store every 100 messages | Fewer tracking writes. | May replay up to ~100 processed messages on crash. |
| Client auto-tracking | Minimal boilerplate; fits simple flows. | Must understand flush timing; does not replace DB commit safety. |
| Store offset in DB with business transaction | Atomically ties business effect and position in the **same database**. | Must manage attach/restart offsets, retention, and concurrency manually; higher complexity. |

## 9. Retries, Processing Errors, and Retention

Streams are not standard queues. When a listener fails, never assume `basicNack(requeue=false)` routes to a DLX as in SMLC/DMLC. Under the stream protocol, messages remain in the log per retention; recovery may involve listener-side retries, offset replay, forwarding failed events to a separate stream/queue, or recording failure state in a DB.

In Spring AMQP, `StreamListenerContainer` supports an advice chain (since **2.4.5**) and stateless retry interceptors for native stream messages with a compatible `StreamMessageRecoverer`, depending on version. **Stateful retry as in standard queue containers is not supported** in stream integration docs. Retry policies must still be bounded and observable.

| Scenario | Appropriate handling |
| --- | --- |
| Invalid JSON | Record the error and quarantine per contract; decide whether to store the offset so the stream doesn't stall. |
| DB temporarily down | Retry with backoff; never store the offset before business commit succeeds. |
| Permanent error on one event | Enforce retry limits, parking/error stream, or error table before deciding to mark processed/skip. |
| Consumer restart | May replay after the last stored offset; handlers must be idempotent. |
| Record purged by retention | Cannot replay deleted records merely by setting `OffsetSpecification.first()`. |
| Concurrent readers on one stream | Account for per-stream offsets/partitions, ordering, and avoiding tracking-state races. |

**Never treat `context.storeOffset()` as an “ACK and delete message” button.** It saves consumption progress; another consumer can still read the data while it remains in the stream.

### Deduplication Identifier

Suppose an audit payload carries `eventId=evt-1001`. Even though RabbitMQ Streams assign specific offsets, the publisher's event ID remains the proper business key when the same logical event might be republished at a **new offset**. A `(stream, offset)` key identifies a replayed log record, **not** a second logical publish of the same event at a different offset. For effectively-once business effects, use a stable event ID with a database unique constraint or inbox table.

## 10. Publishing to Practice Both Consumption Modes

Use `RabbitStreamTemplate` instead of `RabbitTemplate` when publishing directly over the stream protocol. In Spring AMQP **3.0+**, the API returns `CompletableFuture<Boolean>`:

```java
import com.rabbitmq.stream.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;

@Configuration
public class AuditStreamPublisherConfig {

    @Bean
    RabbitStreamTemplate auditStreamTemplate(Environment environment) {
        return new RabbitStreamTemplate(
                environment, AuditStreamTopology.STREAM);
    }
}
```

Sending a simple payload:

```java
import java.util.concurrent.CompletableFuture;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import org.springframework.stereotype.Service;

@Service
public class AuditStreamPublisher {
    private final RabbitStreamTemplate template;

    public AuditStreamPublisher(RabbitStreamTemplate template) {
        this.template = template;
    }

    public CompletableFuture<Boolean> publish(String value) {
        return template.convertAndSend(value);
    }
}
```

On the caller side, **inspect the asynchronous result**: handle future exceptions or `Boolean.FALSE` according to publisher policy. In production, uncertain confirm outcomes may require retries; since retries can create duplicate records, pair them with stable event IDs and publisher deduplication where appropriate.

`RabbitStreamTemplate` also provides `send(org.springframework.amqp.core.Message)`, `send(com.rabbitmq.stream.Message)`, and `messageBuilder()` for native producer messages. Both send paths work with either consumption mode and **do not have to match one-for-one**: messages are stored in stream wire format, and consumers choose converters or native adapters.

**Version difference:** Spring AMQP 2.4.x used `ListenableFuture<Boolean>` in its publish API. If copying the snippet above into an older app produces type errors, check your Spring AMQP version before altering stream logic.

## 11. Limits of `@RabbitListener` on StreamListenerContainer

When configuring `containerFactory = "springStreamFactory"` or `"nativeStreamFactory"`, the created container is a `StreamListenerContainer`. It has a different contract from SMLC/DMLC. Spring AMQP documentation notes that **most other `@RabbitListener` attributes are ignored**, primarily supporting:

- `id`;
- `queues` — **only one stream name** per listener container;
- `autoStartup`;
- `containerFactory`.

Do not copy attributes like the following expecting queue-consumer behavior:

```java
// Misconception with a stream container:
@RabbitListener(
    queues = "audit.events.stream",
    containerFactory = "springStreamFactory",
    concurrency = "2-8" // Does NOT scale a stream like SMLC.
)
void listen(String payload) {}
```

To scale streams, look at the **Stream Java Client**, consumer customizers, super streams/partitions, consumer groups, or Single Active Consumer depending on requirements. Those mechanisms differ from `concurrentConsumers`, `maxConcurrentConsumers`, or `consumersPerQueue`.

### StreamAdmin vs RabbitAdmin

Likewise, a stream-only app should not rely on the side effect of “opening an AMQP connection so `RabbitAdmin` declares the queue” when only creating an `Environment`. If the stream does not exist, errors from the native consumer will not be cured by `autoStartup=true`. Provision the stream with the right type, retention, and permissions.

### Do Not Confuse Container Type with Message Type

- `StreamListenerContainer` + default factory → **Spring AMQP `Message` / converted payload**.
- `StreamListenerContainer` + `nativeListener=true` → **native `Message` + `Context`**.
- `SimpleMessageListenerContainer` / `DirectMessageListenerContainer` on standard queues → AMQP 0-9-1 deliveries, ACK/NACK, and queue DLX.

The annotation is still `@RabbitListener`, but the container determines actual runtime semantics.

## 12. Observability and Diagnostics

To verify you are reading the right message representation and offset, log these fields (avoid logging full payloads if they contain sensitive data):

| Group | Suggested fields | Why needed |
| --- | --- | --- |
| Source | `streamName`, partition if super stream, `offset` | Identifies replayable position and lag correlation. |
| Logical event | `eventId`, schema version, correlation ID | Detects duplicates even if publisher uses a new offset. |
| Conversion | runtime class, content type, payload bytes | Diagnoses wrong `Message` import or codec mismatch. |
| Consumer | consumer name, instance ID, offset tracking strategy | Verifies resume position across restarts. |
| Processing | start/end time, duration, business commit status | Separates message read from completed business work. |
| Failure | exception, retry count, quarantine outcome | Prevents permanent stalling on one bad record. |
| Stream retention | age/size policy, earliest available offset | Detects slow consumers falling behind the replay window. |

Common mistakes:

1. **Expecting `com.rabbitmq.stream.Message` without `setNativeListener(true)`:** the method will not receive the native type as expected.
2. **Enabling native mode while importing `org.springframework.amqp.core.Message`:** code targets the wrong class API.
3. **Using `getPublishingId()` as the read position:** publishing ID is not the consumer offset; use `context.offset()`.
4. **Storing the offset before DB COMMIT:** crashing risks skipping uncommitted messages.
5. **Never storing offsets in manual mode:** restarts may replay massive backlogs; define a tracking strategy.
6. **Treating `storeOffset()` as broker ACK/message deletion:** stream retention operates independently.
7. **Changing the consumer name on every deployment:** causes the consumer to fall back to initial offset behavior.
8. **Sharing one consumer name arbitrarily across replicas on the same stream:** causes tracking-state races; choose an explicit consumer/partition model.
9. **Using only `RabbitAdmin` without opening an AMQP connection and without provisioning the stream:** stream never gets created, so listeners fail.
10. **Setting `@RabbitListener(concurrency="5")` expecting five stream consumers:** most annotation attributes do not apply to stream containers.
11. **Setting retention shorter than backlog duration:** older records may be purged before consumers read them.
12. **Assuming native retries automatically move messages to a DLQ:** streams do not use queue-style NACK/DLX routing.

## 13. Hands-On Lab

Prepare a RabbitMQ broker with the stream plugin enabled, stream port 5552 accessible, permissions to create/read/write streams, and a Spring Boot app with `spring-rabbit-stream`. Examples assume `audit.events.stream` is provisioned with ample retention.

### Experiment A — Reading as Spring Message

1. Register `springStreamFactory` and `SpringAuditListener` **without enabling native listener mode**.
2. Publish the string `audit:event-001` via `RabbitStreamTemplate.convertAndSend(...)`.
3. Observe `org.springframework.amqp.core.Message`, its UTF-8 body, `getContentType()`, and message properties.
4. Add `StreamMessageProperties.getContext()` inspection to log stream/offset when context is present.
5. Stop and restart the consumer; observe whether it replays or reads only new messages depending on offset/tracking strategy.

**Question:** Why might logging `message.getBody()` show bytes that differ from native `message.getBodyAsBinary()` even when payload content appears equivalent?

### Experiment B — Reading Native Message + Context

1. Disable Experiment A's listener; enable `nativeStreamFactory` and `NativeAuditListener`.
2. Publish `audit:event-002`.
3. Inspect `message.getBodyAsBinary()`, `message.getApplicationProperties()`, `context.stream()`, and `context.offset()`.
4. Verify the code calls `context.storeOffset()` only after the service finishes.
5. Stop/restart the consumer and compare the first offset after restart against the previously stored offset.

**Question:** Why does storing an offset in a native listener not make the message disappear from the stream?

### Experiment C — Changing Starting Position

In a test environment, use a fresh consumer name so prior stored offsets do not interfere. Compare:

- `OffsetSpecification.first()`: reads from retained history.
- `OffsetSpecification.next()`: reads only messages arriving after attach.
- `OffsetSpecification.last()`: reads from the last chunk; may deliver more than one historical message.

Record the first/last observed offsets and explain the difference between `last` and `next`.

### Experiment D — Simulating a Crash Between DB and Offset

Have the service write a record with unique key `eventId` and COMMIT. Intentionally stop the consumer **before calling `storeOffset()`** in test; on restart, the message may be redelivered. Verify that the unique constraint prevents writing business effects twice.

Test the reverse in an isolated environment (store offset before business commit, then fail the DB) to illustrate the risk of **skipping** an unprocessed event.

### Experiment E — Changing Retention

In a test broker, shorten retention and build up a backlog exceeding the limit for a slow consumer. Observe the earliest available offset shifting forward; try replaying from `first` and notice missing older records. Explain why even good offset tracking cannot recover data purged by retention.

### Self-Check

1. How do the three Java classes containing `Message` differ, and when is each used?
2. Does `setNativeListener(true)` affect the received payload representation or stream retention?
3. Which API retrieves the exact offset in a native listener?
4. Why cannot `message.getPublishingId()` replace `context.offset()`?
5. Why must `storeOffset()` run after commit even though duplicates can still happen?
6. When should you use `StreamAdmin` instead of declaring `QueueBuilder.stream()` via `RabbitAdmin`?
7. Why doesn't `@RabbitListener(concurrency="2-8")` configure scaling for `StreamListenerContainer`?
8. Why can a brand-new `last()` consumer still see multiple messages from before attach time?

## 14. Key Takeaways

- Reading streams in Spring AMQP takes **two forms**: **Spring AMQP `Message`** and **native `com.rabbitmq.stream.Message`**; the annotation looks similar, while the adapter differs.
- **`StreamRabbitListenerContainerFactory.setNativeListener(true)`** switches listeners to native mode and injects **`MessageHandler.Context`** directly.
- **Spring AMQP `Message`** exposes body and `MessageProperties`; `StreamMessageProperties.getContext()` provides offset access where available.
- **`context.storeOffset()` saves consumption position**—it is not `basicAck()` and does not delete messages. Store after business commits to avoid skipping, and build idempotency to survive replays.
- **`StreamListenerContainer` does not share the concurrency/ACK/DLX contract** of SMLC/DMLC; unsupported `@RabbitListener` attributes may be ignored.
- **Retention bounds the replay window**; offset tracking and consumer restarts cannot restore records already purged from the stream.

## References

- [Spring AMQP — Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/3.2/stream.html): factory, native listeners, `Context` callback, `StreamAdmin`, and producer API.
- [Spring AMQP — StreamRabbitListenerContainerFactory API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/rabbit/stream/config/StreamRabbitListenerContainerFactory.html): `setNativeListener` and `setConsumerCustomizer`.
- [Spring AMQP — StreamMessageProperties API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/rabbit/stream/support/StreamMessageProperties.html): Spring metadata and `getContext()`.
- [Spring AMQP — DefaultStreamMessageConverter API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/rabbit/stream/support/converter/DefaultStreamMessageConverter.html): conversion between Spring AMQP Message and native Stream Message.
- [RabbitMQ Streams and Super Streams](https://www.rabbitmq.com/docs/streams): append-only log, retention, offsets, and stream types.
- [RabbitMQ Stream Java Client](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/): `Environment`, consumer builder, offset tracking, and native APIs.
- [RabbitMQ Stream Java Client — Message API](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/api/com/rabbitmq/stream/Message.html): body, properties, application properties, and publishing ID.
- [RabbitMQ — Offset Tracking with Streams](https://www.rabbitmq.com/blog/2021/09/13/rabbitmq-streams-offset-tracking): resuming, manual tracking, and consumer names.

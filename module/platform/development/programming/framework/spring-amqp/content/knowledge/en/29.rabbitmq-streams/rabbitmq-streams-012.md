# Annotation, Retry, and Feature Limits Compared to AMQP 0-9-1 Containers

> **Chapter:** RabbitMQ Streams  
> **Module:** SPRING_AMQP — learn RabbitMQ integration via `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; practice delivery confirmations, retries, dead-lettering, transactions, and observability to build reliable asynchronous processing systems.
>
> **Focus:** Compare `StreamListenerContainer` / `StreamRabbitListenerContainerFactory` against AMQP 0-9-1's `SimpleMessageListenerContainer` and `DirectMessageListenerContainer`; understand **what `@RabbitListener` supports**, how **retries and offset tracking** differ from ACK/NACK/requeue, and which queue features must not be ported mechanically to streams.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a RabbitMQ **stream (append-only log)** from a classic/quorum **work queue**, and distinguish the **native Stream Java client** from consuming a stream queue over AMQP 0-9-1.
2. Select the right dependencies, `Environment`, `RabbitStreamTemplate`, `StreamListenerContainer`, and `StreamRabbitListenerContainerFactory` for a Spring AMQP application.
3. Explain why `@RabbitListener` still works for streams while supporting only a subset of attributes—never configure `concurrency`, `ackMode`, batching, or multiple queues out of SMLC/DMLC habit.
4. Use named consumers, starting offsets, **manual offset tracking**, and idempotency for message processing, replay, and crash recovery.
5. Design **stateless retries**, error classification, quarantine/parking, and controlled poison-event skipping policies; recognize that **AMQP container stateful retry is not available on `StreamListenerContainer`**.
6. Compare publisher confirmations, dead-lettering, request/reply, AMQP transactions, prefetch, concurrency, ordering, and observability between the two models.
7. Plan testing and migration so broker offsets are never mistaken for committed business state.

## 2. Two Messaging Models Inside the Same RabbitMQ

RabbitMQ can operate both as a **work queue** and as a **retained stream**. Spring AMQP provides distinct components for each model:

```mermaid
flowchart TD
    A["Spring Boot / Spring AMQP"]
    A --> C["AMQP 0-9-1 path"]
    A --> S["Native Stream path"]
    C --> T["RabbitTemplate"]
    C --> L["Simple / Direct Listener Container"]
    L --> Q["Classic / quorum / AMQP queue"]
    S --> ST["RabbitStreamTemplate"]
    S --> SL["StreamListenerContainer"]
    SL --> R["RabbitMQ stream (retained log)"]
    T --> Q
    ST --> R
```

### 2.1. How Do Work Queues and Streams Differ?

| Aspect | Classic/quorum queue via AMQP 0-9-1 | Stream via native stream protocol |
|---|---|---|
| Data after processing | Delivery is ACKed and no longer stays as a ready message in the queue | Message stays in the append-only log **until retention deletes it**; not lost just because one consumer finished |
| Receivers | Typically competing consumers splitting deliveries | Multiple consumers can read the same log at different positions |
| “Processed” state | Per-delivery and per-channel ACK/NACK/reject | **Offset tracking/checkpoint** for read position; must be distinguished from business transactions |
| Re-reading history | Normally cannot replay ACKed messages without another source | Can attach from `first`, `last`, `next`, an offset, or a timestamp per client capability |
| Error retries | Requeue, retry interceptors, retry queues, TTL/DLX, DLQ | Stateless retry in callback, offset replay/reposition; no equivalent “NACK back onto queue” |
| Ordering | Can shift with concurrency, prefetch, priority, and redelivery | Ordered by offset **within each stream/partition**; side-effect order still depends on the consumer |
| Storage | Depends on queue type and delivery lifecycle | Disk/segments, `max-age`, `max-length-bytes`; requires retention management |
| Typical use cases | Commands/jobs processed once under at-least-once | Event history, audit, analytics, multiple independent consumers, replay |

**Never conclude “Stream = exactly-once.”** Keeping messages longer on the broker does not mean HTTP/DB side effects execute only once. Consumers can re-read the same offset after a crash or replay; idempotency and well-timed checkpoints remain mandatory.

### 2.2. “Stream Queue over AMQP 0-9-1” vs. “Native StreamListenerContainer”

RabbitMQ provides a `stream` queue type and permits some interaction over AMQP 0-9-1. However, binding `@RabbitListener` to `SimpleRabbitListenerContainerFactory` or `DirectRabbitListenerContainerFactory` keeps the app on the **AMQP 0-9-1 path** rather than turning it into a native stream consumer.

To access native capabilities such as `com.rabbitmq.stream.Environment`, stream offsets, and `MessageHandler.Context`, use **`spring-rabbit-stream` and `StreamRabbitListenerContainerFactory`**. This distinction is critical when code shares the `@RabbitListener` annotation while two different factories drive very different behavior.

## 3. Checking Versions and Components

Spring AMQP began supporting the RabbitMQ Stream Java client in **Spring AMQP 2.4**. `adviceChain` on `StreamListenerContainer` and the stateless retry factory were added in **2.4.5**. The examples below target the **Spring AMQP 3.x** API with Spring Boot 3.x; for Spring AMQP 4.x/Boot 4.x, check starter names, packages, and dependency management for your version.

### 3.1. Maven Dependencies (Spring Boot 3.x Example)

```xml
<dependencies>
    <!-- Classic RabbitMQ AMQP 0-9-1 infrastructure -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>

    <!-- Native RabbitMQ Streams integration for Spring AMQP -->
    <dependency>
        <groupId>org.springframework.amqp</groupId>
        <artifactId>spring-rabbit-stream</artifactId>
    </dependency>

    <!-- Bounded retry implementation -->
    <dependency>
        <groupId>org.springframework.retry</groupId>
        <artifactId>spring-retry</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Choose a BOM/dependency management alignment so `spring-rabbit-stream` matches `spring-rabbit`/`spring-amqp`. Never mix major versions arbitrarily. This is the RabbitMQ **Stream** module—not “just use `spring-webflux`” or dropping in a class with `RabbitTemplate`'s exact API.

### 3.2. Broker Must Listen on the Right Protocol

- **AMQP 0-9-1:** typically port `5672` via Spring Rabbit `ConnectionFactory` implementations.
- **RabbitMQ native Streams:** typically port `5552`, requiring the stream plugin/listener and proper network routing (especially broker-advertised addresses for clients).
- **Management:** typically port `15672` when the management plugin is enabled.

These ports are typical defaults, not fixed across every deployment. In a cluster, load balancers/NAT and broker-advertised addresses must let the stream client connect to the node hosting the stream leader/replica per client mechanics. Never pass an `amqp://host:5672` URL as the native stream environment URL.

## 4. Annotations: `@RabbitListener` Is Only Partially Supported

**Crucial fact:** Spring AMQP still supports `@RabbitListener` for native streams **when backed by `StreamRabbitListenerContainerFactory`**. Yet Spring AMQP docs state clearly that most annotation attributes are not applied the way AMQP containers apply them.

For the Stream listener factory, the `@RabbitListener` attributes documented as supported are:

| Attribute | Meaning in a Stream listener |
|---|---|
| `id` | Identifies the listener endpoint/container for management and observability |
| `queues` | Name of **a single stream** for the endpoint |
| `autoStartup` | Controls whether the container starts automatically |
| `containerFactory` | Points to the factory bean creating `StreamListenerContainer` |

**Never assume other attributes have any effect**—notably `concurrency`, listing multiple queues, and options tied to AMQP queue ACK/requeue mechanics. Some may be accepted by the annotation parser and silently ignored, letting the app boot cleanly while behaving unexpectedly.

### 4.1. Recommended Pattern

```java
@RabbitListener(
    id = "orders-audit-reader",
    queues = "orders.audit.stream",
    containerFactory = "streamListenerFactory",
    autoStartup = "true"
)
public void read(String event) {
    // handle event; semantics depend on the stream factory and offset policy
}
```

### 4.2. Easy Pitfall When Copying from SMLC/DMLC

```java
// DO NOT use this expecting native streams to act like classic listeners:
@RabbitListener(
    queues = {"orders.audit.stream", "payments.audit.stream"},
    concurrency = "4",
    ackMode = "MANUAL",
    containerFactory = "streamListenerFactory"
)
public void misleadingListener(String body) {
    // ...
}
```

The snippet above is shown as an **anti-pattern**, not valid working code. The stream factory supports only **one stream name** per annotated listener; `concurrency` does not work like `SimpleRabbitListenerContainerFactory`; and AMQP 0-9-1 `ackMode = "MANUAL"` **does not become offset tracking**. To read multiple streams, declare separate listeners/containers or an appropriate super-stream architecture.

### 4.3. Annotation and Container Comparison Table

| Expectation from classic AMQP apps | SMLC/DMLC | Native StreamListenerContainer |
|---|---|---|
| `@RabbitListener(queues={A,B})` reads multiple queues | Configurable per container | **One** stream name per endpoint |
| `@RabbitListener(concurrency="N")` | Applies on supporting containers | Not used with classic semantics; configure consumer builder/super stream |
| `ackMode="MANUAL"` + `Channel.basicAck` | Valid with channel/delivery tag | No per-message ACK over AMQP channel inside native callbacks |
| `@RabbitListener(id=...)` | Supported | Supported |
| `@RabbitListener(autoStartup=...)` | Supported | Supported |
| `@RabbitListener(containerFactory=...)` | Supported | Supported, selects stream factory |
| `@RabbitListener(bindings=...)` to auto-declare topology | Fits AMQP queues | Not a native stream setup pattern; use `StreamAdmin`/stream creator |
| `@RabbitListener` + JSON DTO converter | Supported with matching converter | Needs matching converter/adapter; schema/serializer not automatic |
| Scaling concurrency via one annotation attribute | Usually works within container limits | Design consumers/partitions/super streams and size `Environment` capacity |

If `@RabbitListener` is placed on a bean while Spring Boot picks the **default classic `rabbitListenerContainerFactory`**, you can end up creating a **classic consumer** over a stream-type queue instead of a native consumer. Always specify the factory explicitly and verify runtime container types.

## 5. Initializing Native Streams Properly

### 5.1. Choosing Provisioning: `QueueBuilder.stream()` or `StreamAdmin`

Spring AMQP supports declaring a `stream`-type queue over AMQP 0-9-1:

```java
@Bean
org.springframework.amqp.core.Queue auditStreamQueue() {
    return org.springframework.amqp.core.QueueBuilder
        .durable("orders.audit.stream")
        .stream()
        .build();
}
```

However, `RabbitAdmin` declares Spring `Declarable` beans when **an AMQP connection opens**. If your app **runs only native stream components**, no AMQP 0-9-1 connection may open and `RabbitAdmin` will not trigger automatically. For stream-only apps or when setting native retention/stream properties, declare `StreamAdmin`/stream creator instead.

Example per Spring AMQP documentation:

```java
import java.time.Duration;
import com.rabbitmq.stream.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.config.StreamAdmin;

@Configuration
class AuditStreamProvisioning {
    @Bean
    StreamAdmin auditStreamAdmin(Environment environment) {
        return new StreamAdmin(environment, streamCreator -> {
            streamCreator.stream("orders.audit.stream")
                .maxAge(Duration.ofDays(3))
                .create();
        });
    }
}
```

Keep topology creation consistent via IaC or `StreamAdmin`, avoiding redeclaring the same stream with incompatible properties. Retention `maxAge` is log storage duration, **not a retry TTL**; segments purge according to retention rules, so verify actual retained duration on the broker.

### 5.2. Environment Bean and Listener Factory

```java
import com.rabbitmq.stream.Environment;
import org.springframework.amqp.rabbit.listener.RabbitListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;

@Configuration
class AuditStreamConfiguration {
    @Bean(destroyMethod = "close")
    Environment streamEnvironment() {
        return Environment.builder()
            .host("localhost")
            .port(5552)
            .username("guest") // ONLY for localhost examples
            .password("guest")
            .build();
    }

    @Bean("streamListenerFactory")
    RabbitListenerContainerFactory<StreamListenerContainer> streamListenerFactory(
        Environment environment
    ) {
        return new StreamRabbitListenerContainerFactory(environment);
    }
}
```

In real environments, load credentials, host, and port from a secret manager and externalized configuration. Spring Boot may auto-configure `Environment` and stream templates/factories depending on version; when declaring beans manually, check default beans to avoid duplicates or overrides. To receive native `com.rabbitmq.stream.Message` and `Context`, call **`setNativeListener(true)`**.

### 5.3. Listener Using Spring AMQP Message Conversion

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AuditTextReader {
    @RabbitListener(
        id = "audit-text-reader",
        queues = "orders.audit.stream",
        containerFactory = "streamListenerFactory"
    )
    public void handle(String body) {
        System.out.println("AUDIT: " + body);
    }
}
```

This example simply *receives payload content* through the adapter. It **does not prove the message committed to a database** or was checkpointed. When you need exact offset control and poison-event handling, use a native listener as shown in section 6. Never apply AMQP 0-9-1 `basicAck`/`basicNack` semantics to this handler.

## 6. Native Messages and Manual Offset Tracking

In the RabbitMQ Stream Java client, each stream message has an **offset in the log**, and the callback receives `MessageHandler.Context` so it can save that offset. Saving an offset is a **read-progress checkpoint**, not an ACK deleting a message from a queue.

### 6.1. Configuring a Factory for Native Listeners

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import org.springframework.amqp.rabbit.listener.RabbitListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;

@Configuration
class NativeAuditConfiguration {
    @Bean("nativeAuditStreamFactory")
    RabbitListenerContainerFactory<StreamListenerContainer> nativeAuditStreamFactory(
        Environment environment
    ) {
        var factory = new StreamRabbitListenerContainerFactory(environment);
        factory.setNativeListener(true);
        factory.setConsumerCustomizer((id, builder) -> {
            builder.name("orders-audit-projection-v1")
                .offset(OffsetSpecification.first())
                .manualTrackingStrategy();
        });
        return factory;
    }
}
```

Here `OffsetSpecification.first()` is chosen intentionally for a **replay lab**, starting at the oldest retained offset. For production services, define clear **fresh-start** and **stored-offset recovery** rules rather than blindly restarting from the head on every deploy or from the tail and missing older data.

The consumer name used for broker offset tracking must stay stable across restarts to resume from the right position. When multiple instances/partitions share a name, design subscription ownership and partition assignment per stream client rules so processes never overwrite each other's checkpoints.

### 6.2. Handler Saving the Offset Only After Processing Succeeds

```java
import com.rabbitmq.stream.Message;
import com.rabbitmq.stream.MessageHandler.Context;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class NativeAuditReader {
    private final AuditProjectionService service;

    public NativeAuditReader(AuditProjectionService service) {
        this.service = service;
    }

    @RabbitListener(
        id = "native-audit-reader",
        queues = "orders.audit.stream",
        containerFactory = "nativeAuditStreamFactory"
    )
    public void handle(Message message, Context context) {
        String payload = new String(
            message.getBodyAsBinary(), StandardCharsets.UTF_8
        );
        service.applyIdempotently(payload);

        // Request checkpoint only once business work has succeeded.
        context.storeOffset();
    }
}
```

`AuditProjectionService` is a business service you must implement: validate schemas, deduplicate by `eventId`, commit to the DB before returning, and throw on failure. `storeOffset()` is not a JDBC commit; if the database commits and the consumer crashes before the offset persists durably, the same event can be re-read.

**Critical boundary:** `context.storeOffset()` stores the consumer's checkpoint via the stream client; there is no atomic distributed transaction spanning PostgreSQL and broker offset tracking. Under heavy traffic, you can batch offset stores once every message before the checkpoint has actually completed, understanding the replay window and risk of skipping failed items.

### 6.3. Why Is There No `Channel.basicAck`?

```text
AMQP 0-9-1 classic listener
  delivery(tag=17) -> process -> basicAck(tag=17)
                              or basicNack(tag=17, requeue=true/false)

Native Stream listener
  message(offset=205) -> process -> storeOffset(205) per consumer
                        message stays in log until retention purges it
                        another consumer can read offset=205 independently
```

RabbitMQ streams do not use `basic.ack` to delete individual events from the append-only log. Consequently, setting `ackMode="MANUAL"` on an annotated AMQP listener **does not enable manual offset tracking** on a stream. You must configure `manualTrackingStrategy()` on the consumer builder and explicitly invoke `Context.storeOffset()`, or use another controlled tracking strategy.

### 6.4. Never Checkpoint Past a Failing Message

Suppose offset 300 succeeded, offset 301 failed validation, and offset 302 succeeded. Saving checkpoint 302 as if “everything up to 302 succeeded” causes a restarted consumer to **skip 301**. A still-running listener does not prove business state is consistent.

Common strategies:

1. **Halt/park the partition at the failing offset** and reprocess after fixing, when strict ordering is mandatory.
2. **Persist the poison event to a durable quarantine**, confirm that persistence succeeded, and only then advance the checkpoint so the stream stays unblocked.
3. **Bounded retries with backoff** inside the callback; once exhausted, raise alerts and follow an explicit continue/stop policy.
4. **Idempotency/inbox** so events whose business logic committed before checkpointing can replay safely.

Never place `context.storeOffset()` inside a blanket `finally` block; doing so destroys your chance to retry failed events.

## 7. Retries: Different Targets and Semantics

### 7.1. Traditional AMQP Container Retries

With `SimpleMessageListenerContainer`/`DirectMessageListenerContainer`, applications can use:

- `RetryOperationsInterceptor`/Spring Retry—**stateless** or **stateful** depending on transactions and message identity.
- `defaultRequeueRejected`, `AmqpRejectAndDontRequeueException`, and `ImmediateRequeueException` to control broker requeue/reject.
- DLX, retry queues, TTL, and dead-lettering to delay and isolate messages.
- `AcknowledgeMode.AUTO/MANUAL/NONE` and `Channel.basicAck/basicNack` on the AMQP channel.

This represents AMQP 0-9-1 **delivery settlement semantics**.

### 7.2. Retries in Native `StreamListenerContainer`

Spring AMQP 2.4.5+ supports `adviceChain` on `StreamListenerContainer` and provides `StreamRetryOperationsInterceptorFactoryBean` for **stateless retry** with an optional `StreamMessageRecoverer` for **native stream messages**.

**Stateful retry is not supported** by this container per official docs. Furthermore, `StreamMessageRecoverer` does not cause RabbitMQ to automatically DLQ a failing message; you must implement concrete recovery behavior, govern checkpointing, and persist failure evidence.

| Concern | Classic AMQP container | Native Stream container |
|---|---|---|
| Retrying one callback invocation | Stateless retry interceptor | Stateless retry advice supported |
| Stateful retry tied to message identity/rollback | Configurable when needed | **Not supported** in `StreamListenerContainer` |
| Requeue via `basicNack(requeue=true)` | Yes | No ACK/NACK equivalent on native streams |
| Dead-letter on `requeue=false` | Broker can route to DLX/DLQ | No auto-DLQ simply from native callback exceptions |
| Retry after restart | Broker redelivery or retry queue | Re-reads from offset/checkpoint per policy |
| Malformed messages | DLQ/recoverer via AMQP routing | Custom quarantine/recoverer; never advance offset without a decision |
| Loop bounding | Retry budget + DLQ | Retry budget + poison-event policy + checkpoint discipline |

### 7.3. Defining Bounded Stateless Retries

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.retry.StreamRetryOperationsInterceptorFactoryBean;
import org.springframework.retry.support.RetryTemplate;

@Configuration
class StreamRetryAdviceConfiguration {
    @Bean("streamRetryAdvice")
    StreamRetryOperationsInterceptorFactoryBean streamRetryAdvice() {
        RetryTemplate retry = RetryTemplate.builder()
            .maxAttempts(3)  // 3 total attempts, including the first
            .exponentialBackoff(200, 2.0, 2_000)
            .build();

        var advice = new StreamRetryOperationsInterceptorFactoryBean();
        advice.setRetryOperations(retry);
        advice.setStreamMessageRecoverer((message, context, failure) -> {
            // REPLACE WITH confirmed durable quarantine / alert.
            // Never auto-checkpoint here.
            throw new IllegalStateException(
                "Stream event failed after retries", failure
            );
        });
        return advice;
    }
}
```

`maxAttempts(3)` here means **three total attempts** inside `RetryTemplate`, not three broker deliveries; AMQP's `x-death` header does not increment either. The recoverer intentionally **avoids marking the message processed**, forcing operators/developers to build quarantine or pause logic. In production, classify retryable exceptions (I/O timeouts) vs. non-retryable ones (invalid schema) to avoid pointless retries.

Once the advice bean (a Spring `FactoryBean<Advice>`) is built, a stream factory can attach it:

```java
import com.rabbitmq.stream.Environment;
import org.aopalliance.aop.Advice;
import org.springframework.amqp.rabbit.listener.RabbitListenerContainerFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;

@Configuration
class RetryEnabledStreamFactory {
    @Bean("retryingNativeStreamFactory")
    RabbitListenerContainerFactory<StreamListenerContainer> retryingFactory(
        Environment environment,
        @Qualifier("streamRetryAdvice") Advice retryAdvice
    ) {
        var factory = new StreamRabbitListenerContainerFactory(environment);
        factory.setNativeListener(true);
        factory.setAdviceChain(retryAdvice);
        // Depending on scenario, add ConsumerCustomizer with manual tracking,
        // consumer name, and offset policy as in section 6.
        return factory;
    }
}
```

**Never run two stream listeners** reading the same messages with unclear offset names/scopes just to test retries. The snippet above is an **alternative** factory to section 6 when retries are desired; add matching offset policies and idempotency before deploying.

### 7.4. Exhausting Retries Must Not Be Treated as ACK/DLQ

Once retries are exhausted, choose an explicit business decision:

| Decision | Required action | Risk |
|---|---|---|
| Halt consumer/partition without advancing checkpoint | Alert; hold failing offset for source/fix reprocessing | Lag grows; trailing events are delayed |
| Quarantine then continue | Write failed copy + metadata to quarantine DB/stream/queue, **confirm durable write**, decide checkpoint | Checkpointing after a failed quarantine write loses data |
| Intentional skip | Record policy-approved decision, audit reason, checkpoint | Business effect for that event is dropped; requires authorization and audit trail |
| Restart from an earlier offset | Run dedicated consumer/replay job from checkpoint | Can reprocess earlier succeeded events; must be idempotent |

If the app publishes a poison event to an AMQP queue with `RabbitTemplate`, never assume that send is atomic with stream offset storage or DB transactions. Use publisher confirms/returns where needed and keep it duplicate-safe. **Quarantining is not an automatic broker DLX triggered by rejection.**

## 8. Offset Tracking, Replay, and Retention

### 8.1. Three Concepts You Cannot Conflate

- **Log offset:** the message's position in a stream/partition.
- **Stored consumer offset:** a checkpoint for a named consumer, used to resume after restarts.
- **Business progress:** actual business state in the database or downstream systems. It may be committed before checkpointing, or vice versa if code is buggy.

```mermaid
sequenceDiagram
    participant R as RabbitMQ Stream
    participant C as Named Consumer
    participant DB as Database
    R->>C: offset=510
    C->>DB: BEGIN + apply business
    DB-->>C: COMMIT SUCCESS
    Note over C,R: Process crashes before storeOffset
    C--xR: Connection lost
    R->>C: Retry/replay offset=510 after restart
    C->>DB: Check eventId (duplicate)
    DB-->>C: Already processed
    C->>R: storeOffset()
```

This is the natural **at-least-once** behavior of stream pipelines. To ensure business effects occur only once, consumers need a transactional inbox/deduplication key or idempotent operations on the target system.

### 8.2. Start Offsets, Tail Offsets, and Purposeful Replay

Native stream consumers can start at:

- `OffsetSpecification.first()`: oldest retained offset (ideal for rebuilding projections).
- `OffsetSpecification.last()`: tail region per client chunk/offset semantics; **does not implicitly mean only future messages**.
- `OffsetSpecification.next()`: messages arriving after the consumer attaches, per client semantics.
- A specific offset or timestamp when supported by the API.

When using a **named consumer + broker offset tracking**, the client can resume from its stored position; verify your client version's rules for *stored offset vs. configured initial offset* and naming conventions. For an independent replay that leaves production checkpoints untouched, use a **separate consumer name** or dedicated replay job with its own checkpoint.

### 8.3. Retention Does Not Keep Data Forever

Streams are append-only logs, yet older data is deleted per retention policies. `max-age` and `max-length-bytes` apply at the segment level, so never assume a message survives for an exact count of seconds or bytes. Specifically:

- If consumer lag exceeds retention, older offsets may no longer exist for replay.
- Storing a broker offset does not protect expired or over-quota segments from deletion.
- Bulk replays can spike CPU, disk I/O, and downstream load; apply rate limits, checkpointing, and reconciliation.
- For super streams, offsets and retention are tracked **per partition**, with no single global offset.

Configure alerts on **consumer lag relative to the oldest available offset/retention boundary**, rather than relying solely on classic AMQP queue-depth alerts.

## 9. Publisher: RabbitStreamTemplate Is Not RabbitTemplate

`RabbitStreamTemplate` provides a **stream-oriented subset** of `RabbitTemplate` for RabbitMQ native streams. Its publish methods return `CompletableFuture<Boolean>` in modern Spring AMQP 3.x, reflecting broker-level stream producer confirmations.

```java
import com.rabbitmq.stream.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;

@Configuration
class AuditStreamPublisherConfig {
    @Bean
    RabbitStreamTemplate auditStreamTemplate(Environment env) {
        return new RabbitStreamTemplate(env, "orders.audit.stream");
    }
}
```

```java
import java.util.concurrent.TimeUnit;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import org.springframework.stereotype.Service;

@Service
public class StreamAuditPublisher {
    private final RabbitStreamTemplate stream;

    public StreamAuditPublisher(RabbitStreamTemplate stream) {
        this.stream = stream;
    }

    public void publish(String payload) throws Exception {
        Boolean confirmed = stream.convertAndSend(payload)
            .get(10, TimeUnit.SECONDS);
        if (!Boolean.TRUE.equals(confirmed)) {
            throw new IllegalStateException("Stream publish not confirmed");
        }
    }
}
```

Synchronous waiting above is purely for clarity; high-throughput pipelines use completion callbacks or asynchronous future handling with **bounded in-flight** sends. If a future times out or the connection drops, the outcome can be **UNKNOWN**: the broker may have persisted the event without the client receiving confirmation. Use stable `eventId`s, idempotency, and a transactional outbox when events originate from DB transactions.

**Never carry `RabbitTemplate.convertSendAndReceive` / `replyTo` / `channelTransacted` directly over to `RabbitStreamTemplate`.** The native stream template focuses on publishing to a specific stream; AMQP request/reply/RPC and AMQP channel transactions are different mechanisms. Nor does `Boolean.TRUE` prove a consumer has completed business processing.

### 9.1. Two-Step Message Conversion

`RabbitStreamTemplate` uses:

1. `MessageConverter` to convert domain objects into a Spring AMQP `Message`.
2. `StreamMessageConverter` to convert the Spring AMQP `Message` into a native `com.rabbitmq.stream.Message`.

If producer and consumer disagree on content-type, serializer, or schema, deserialization can fail even though the broker stored the message cleanly. Govern schema versions, compatibility rules, header metadata, and poison-event handling before migrating to streams.

## 10. Classic AMQP Features That Do Not Port Directly to Streams

| Familiar feature | AMQP 0-9-1 SMLC/DMLC | Native Streams in Spring AMQP |
|---|---|---|
| `basicAck/basicNack/basicReject` | Yes; per-channel delivery tag | No; uses offset tracking/checkpoints |
| `AcknowledgeMode.MANUAL/AUTO` | Governs delivery settlement | Not used as an offset strategy |
| `defaultRequeueRejected` | Controls AMQP requeue on listener error | Cannot be interpreted as “replay offset” |
| `AmqpRejectAndDontRequeueException` | Triggers reject and DLQ if configured | Does not trigger broker DLX on native callbacks |
| TTL retry queue + DLX | Standard work-queue pattern | Not built-in retry; build explicit retry/quarantine/replay |
| `RabbitTransactionManager`, `channelTransacted` | AMQP channel transactions | Does not transfer directly to native stream producers/consumers |
| AMQP request/reply `ReplyTo` | Supported via `RabbitTemplate` | No identical API on `RabbitStreamTemplate` |
| Consumer prefetch `basic.qos` | Yes | No equivalent native stream throttle; manage client credits/resources via Stream API |
| `concurrency` on `@RabbitListener` | Effective on supporting containers | Ignored per stream annotation limits |
| Multiple queues on one annotated listener | Configurable | One stream per annotated endpoint |
| `RabbitAdmin` auto-declare queues/bindings | Runs when AMQP connection opens and admin runs | Stream-only apps typically use `StreamAdmin` |
| Stateful retry | Available in suitable cases | **Not supported** in `StreamListenerContainer` |
| Replaying after processing | Hard once messages are ACKed | Core capability of retained logs, within retention |
| Tracking completion | ACK counts, unacked, DLQ | Offset/lag, checkpoint age, processing success/fail |

Some RabbitMQ stream queues allow AMQP 0-9-1 interaction via classic clients, yet this table **strictly compares native stream listeners against classic AMQP listeners**. Never assume every AMQP feature exists on the Stream API merely because both share the “RabbitMQ” name.

## 11. Super Streams and Concurrency: Shifting the Parallelism Model

A super stream partitions a log into multiple stream partitions, typically routed by routing key/hash. Each partition has its own offsets, with no **total order** guarantee across all partitions. Spring AMQP provides `SuperStream` for provisioning and dedicated native container APIs for consumption.

```mermaid
flowchart LR
    P["Producer (aggregateId)"]
    ROUTE["Partition routing"]
    S0["Partition 0"]
    S1["Partition 1"]
    S2["Partition 2"]
    C0["Consumer for partition 0"]
    C1["Consumer for partition 1"]
    C2["Consumer for partition 2"]
    P --> ROUTE
    ROUTE --> S0 --> C0
    ROUTE --> S1 --> C1
    ROUTE --> S2 --> C2
```

For `OrderCreated/OrderPaid/OrderShipped`, route events sharing an `orderId` to the same partition via stable routing when per-order ordering is required. Even then, consumers must enforce version checks and idempotency if replays, retries, or downstream transactions can fail.

### 11.1. Never Use `@RabbitListener(concurrency="3")` to Configure a Super Stream

Spring AMQP exposes a direct API on `StreamListenerContainer` for super streams, e.g.:

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;

@Configuration
class PartitionedStreamExample {
    @Bean
    StreamListenerContainer superStreamContainer(Environment env) {
        StreamListenerContainer container = new StreamListenerContainer(env);
        container.superStream("orders.audit.super", "audit-projection", 3);
        container.setupMessageListener(message -> {
            // DEMO only: implement idempotency and checkpointing before production.
            System.out.println(message);
        });
        container.setConsumerCustomizer(
            (id, builder) -> builder.offset(OffsetSpecification.last())
        );
        return container;
    }
}
```

Per Spring AMQP documentation, effective concurrency greater than 1 also depends on capacity/`maxConsumersByConnection` on the native `Environment`; never assume simply changing `3` gives three concurrent callbacks. When configuring consumers via the direct container API, avoid accidentally registering another annotated listener on the same stream and plan for multiple instances when scaling.

### 11.2. When Do You Not Need a Super Stream?

If a single consumer builds a read model sequentially and throughput is modest, one stream with a named consumer suffices. Add partitions only when justified by throughput, workload isolation, and a stable partition-key design. Increasing partition counts later can alter key → partition mappings, requiring migration and versioning plans.

## 12. Observability: Offsets and Lag Are Central

For AMQP queues, dashboards typically watch `messages_ready`, `messages_unacknowledged`, ACKs/NACKs, and DLQ depth. For native Streams, dashboards should also track:

| Metric | Meaning and alerts |
|---|---|
| **Producer confirm success/failure/timeout** | Whether the broker accepted publishes or outcomes are unknown |
| **Consumer offset / stored offset** | Where the consumer is reading and its latest durable checkpoint |
| **Per-partition/per-consumer lag** | Distance from log tail; risk of exceeding retention |
| **Offset checkpoint age** | Last time a checkpoint updated; detects stalled consumers |
| **Retry attempts and poison-event count** | Events repeatedly failing callbacks needing quarantine/halt |
| **Quarantine backlog** | Isolated events awaiting investigation |
| **Duplicate suppression rate** | Impact of replays/crashes and idempotency effectiveness |
| **Retention/oldest available offset/segment size** | Data nearing eviction while consumers lag |
| **Partition skew** | One partition receiving far more traffic than others |
| **Business commit latency / errors** | Whether the app applied data correctly, not just read fast |

Exact metric names vary across RabbitMQ Management/Prometheus, the Stream Java client, and Micrometer. Spring AMQP supports **Micrometer Observation** on `RabbitStreamTemplate` and stream listeners since 3.0.5; enable `observationEnabled` on templates/factories per docs. When Observation is enabled, standalone container Micrometer Timers may be replaced by observation metrics, so check dashboards before deploying.

Never use `eventId` or full `aggregateId` as metric tags due to high cardinality; put them in structured logs and traces. A system with low lag that persists corrupted business state is still broken.

## 13. Controlled Selection and Migration Process

### 13.1. Model Selection Rules

Choose **SMLC/DMLC + AMQP 0-9-1** when:

- Messages are **jobs/commands** handled by one worker at a time.
- You want familiar ACK/NACK/requeue, retry queues, DLQs, request/reply, or channel transactions.
- You do not need retained history for multiple consumers to replay.

Choose **StreamListenerContainer + RabbitStreamTemplate** when:

- You need a **retained event log**, multiple read-model/analytics consumers, or projection replay/rebuilds.
- You accept designing application-level checkpointing and retry/quarantine.
- You can manage retention, lag, partitioning, and idempotency.

Never pick streams just because “stream” sounds newer; evaluate throughput, data history, replay windows, failure models, and operational cost.

### 13.2. Checklist for Migrating from Classic Listeners to Streams

1. **Define the contract:** events carry `eventId`, `aggregateId`, schema version, timestamp, and backward compatibility rules.
2. **Provision:** create the stream via `StreamAdmin` or your topology tool, setting retention and permissions.
3. **Clients:** use matching `spring-rabbit-stream`, native `Environment`, and `RabbitStreamTemplate`/`StreamRabbitListenerContainerFactory`.
4. **Annotations:** one stream per annotated endpoint; use only supported attributes, never copying `ackMode`/`concurrency` from SMLC.
5. **Replay start:** pick consumer name, initial offset, and stored-checkpoint policy. Never overwrite production checkpoints during replay tests.
6. **DB/inbox:** block duplicates and apply business state in order within required transactions.
7. **Failures:** design stateless retries, poison-event classification, quarantine, and failure checkpoint rules.
8. **Producers:** await/monitor publisher confirmations, enforce retry budgets, and use an outbox when emitting from DB transactions.
9. **Observability:** dashboards for offset/lag/retention, retries, poison events, publish confirms, and DB commits.
10. **Testing:** consumer restarts, broker disconnects, replay from old offsets, malformed events, expired retention, and partition rebalances.

### 13.3. Common Post-Migration Bugs

| Symptom | Likely cause | Fix |
|---|---|---|
| `@RabbitListener` runs without offset API access | Still using the classic listener factory | Attach `StreamRabbitListenerContainerFactory` and `setNativeListener(true)` |
| Set `concurrency=5` yet only one reader runs | Attribute does not apply to streams | Configure consumer builder/super stream and measure capacity |
| Reprocesses many old events on restart | Missing/unset checkpoint, wrong consumer name, or explicit `first` | Check stored offsets and idempotency |
| Skips events on restart | Inappropriate `next`, premature auto-checkpoint, or retention loss | Fix offset policy; never checkpoint when logic fails |
| Handler throws exception, nothing lands in DLQ | Native streams do not auto-reject-to-DLX like classic queues | Implement explicit quarantine/retry policy |
| `@Retryable` present, retries behave oddly | Retry wired to another bean or not via stream advice chain | Use stream-specific stateless advice and test real failures |
| Trying to enable stateful retry on a stream | Not supported by the container | Combine offset replay with bounded stateless retry |
| `RabbitAdmin` fails to create stream in stream-only app | No AMQP connection triggers the admin | Use `StreamAdmin` or separate IaC provisioning |
| Publisher Future times out | Missed confirmation; outcome may be unknown | Audit `eventId`, outbox/idempotency, inspect network/broker |
| Consumer lag grows when DB slows down | Consumer reads faster than DB commits or lacks backpressure | Bound in-flight work, tune DB, partition intentionally |

## 14. Hands-On Verification of Limits

Create an `orders.audit.stream` stream on a test broker with native stream protocol enabled (typically port 5552). Use two projectors with **different** names/checkpoints so they do not overwrite each other's offsets. Log `eventId`, offset, attempt count, database state, and checkpoints across these tests.

| Test | Action | What to verify |
|---|---|---|
| **T1 — Supported annotations** | Set `id`, single-stream `queues`, `autoStartup`, `containerFactory` | Consumer starts with stream factory and receives messages |
| **T2 — Unsupported annotations** | Set `concurrency` or multiple stream names in an isolated test | Do not assume SMLC semantics; verify actual runtime config |
| **T3 — Starting from `first`** | Publish A, B, C first, then attach a new consumer | Reads from the earliest retained data |
| **T4 — Starting from `next`** | Attach consumer first, then publish D | Starts on new messages per client semantics |
| **T5 — Store offset after DB commit** | Commit then call `storeOffset` | Checkpoint advances only after business logic succeeds |
| **T6 — Crash between DB commit and checkpoint** | Kill test consumer right after DB transaction | Event may replay; idempotency blocks duplicate side effects |
| **T7 — Poison JSON** | Publish invalid payload; enable 3-attempt retry | 3 callback attempts occur, no auto-DLQ; quarantine/halt per policy |
| **T8 — Lag and retention** | Keep consumer stopped past test stream retention | Loses ability to replay purged offsets; lag/retention alerts fire |
| **T9 — Two independent consumers** | Two named consumers read the same stream | Each keeps its own offset/projection |
| **T10 — Super stream** | Partition by `orderId` | Per-partition offset/order; no global order assumption |
| **T11 — Publisher confirms** | Publish and drop connection before confirm | Outcome unknown; do not assume broker missed it |
| **T12 — Contrast with classic queue** | Same business failure on DLX-backed SMLC vs. native StLC | SMLC uses broker reject/DLQ; native needs custom quarantine/offset policy |

### 14.1. Practice Scenario

An audit system has events `E100` at offset 100, `E101` at offset 101, and `E102` at offset 102. The consumer writes `E100` to the DB and stores offset 100. For `E101`, the DB transaction commits successfully, but the app crashes before `storeOffset()`. On restart, the system re-reads `E101`, with `E102` arriving next.

Answer these questions:

1. Why can `E101` be reprocessed even though this is a RabbitMQ Stream without `basicNack`?
2. Why shouldn't you checkpoint 102 merely because `E102` arrived?
3. What unique key should the database idempotency table enforce?
4. If `E101` has a permanently broken schema, would you halt the partition or quarantine and advance? What evidence would you require?
5. If operations asks to replay a full week of audit events while retention is 3 days, what happens?
6. Does adding `@RabbitListener(concurrency="8")` automatically spin up eight stream consumers?

**Solution outline:** Separate checkpoints from DB transactions, record processed `eventId` alongside side effects, and checkpoint after commit; define clear policies for gaps and poison events. Retention is a hard data boundary—to replay one week, size retention and archival storage before an incident happens.

## 15. Takeaways and References

**Native RabbitMQ Streams and AMQP 0-9-1 containers are two distinct paths.** `StreamRabbitListenerContainerFactory` lets you use `@RabbitListener`, but supports only a subset of annotation attributes, one stream per endpoint, and a **retained log + offset tracking** model. It does not bring `Channel.basicAck/basicNack`, listener-failure requeue/DLX, or AMQP container stateful retries.

Spring AMQP has provided **stateless retry advice** for streams since 2.4.5+, though exhausted retries still demand explicit **quarantine/halt/replay policies**. For reliable asynchronous processing, monitor more than receive throughput: verify **business commits, idempotency, checkpoints, retention, publisher confirmations, and consumer lag**. Swapping annotations or factories without updating the fault model leaves a migration incomplete.

**Official references:**

- Spring AMQP — Using the RabbitMQ Stream Plugin: https://docs.spring.io/spring-amqp/reference/stream.html
- Spring AMQP — Message Listener Container Configuration: https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html
- Spring AMQP — Annotation-driven Listener Endpoints: https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html
- RabbitMQ — Streams and Superstreams: https://www.rabbitmq.com/docs/streams
- RabbitMQ — Stream Tutorial, Java: https://www.rabbitmq.com/tutorials/tutorial-one-java-stream
- RabbitMQ — Stream Offset Tracking Tutorial, Java: https://www.rabbitmq.com/tutorials/tutorial-two-java-stream
- RabbitMQ Stream Java Client — API and Consumer Offsets: https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/
- Spring Boot — AMQP/RabbitMQ and Stream Configuration: https://docs.spring.io/spring-boot/reference/messaging/amqp.html

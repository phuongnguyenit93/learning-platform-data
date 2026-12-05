# RabbitStreamTemplate and Asynchronous Message Publishing

## 1. Why Does RabbitMQ Streams Have Its Own RabbitStreamTemplate?

In the **SPRING_AMQP** module, we are accustomed to sending messages with `RabbitTemplate` using **exchanges, routing keys, queues, and bindings**, and receiving them with `@RabbitListener`. RabbitMQ also provides **Streams**: an **append-only log** storage model optimized for high message volumes, governed by **retention**, and allowing consumers to re-read data from an **offset**. Spring AMQP provides `RabbitStreamTemplate` so producers can send directly over the **RabbitMQ Stream protocol**.

For example, an e-commerce system wants to store a sequence of `OrderCreated`, `OrderPaid`, and `OrderShipped` events for analytics, replay, or building projections. The producer needs to send quickly without blocking threads while waiting for broker confirmation. `RabbitStreamTemplate.convertAndSend(...)` returns a `CompletableFuture<Boolean>` so the application can observe publish outcomes **asynchronously**.

This lesson focuses on **asynchronous message publishing**. By the end, you should be able to:

- Distinguish streams from traditional AMQP queues and understand why `RabbitStreamTemplate` needs a stream client `Environment`.
- Provision a stream, configure `RabbitStreamTemplate`, and publish payloads via `convertAndSend`, `send`, and native stream `Message`.
- Use `CompletableFuture<Boolean>` to handle **confirm true**, **confirm false**, exceptions, and unknown publish outcomes.
- Distinguish broker publish confirmation from successful consumer business processing.
- Design backpressure, idempotency, retries, durable publish state, and observability for reliable asynchronous publishing.

## 2. How Does the Streams Model Differ from Standard Queues?

A RabbitMQ stream retains messages in a log until its **retention policy** purges old segments. Consumers track an **offset** to resume reading or replay; reading a message **does not delete** it from the stream. This is a major departure from classic queues, where ACKed messages no longer remain in the queue.

| Characteristic | Traditional queue via AMQP 0-9-1 | RabbitMQ Stream |
|---|---|---|
| Primary consumption model | Consumer receives delivery, processes, and ACKs/NACKs | Consumer reads records from the log by offset |
| Data after reading | Message leaves queue on ACK per queue semantics | Record stays until retention removes it |
| Re-reading past data | Not default behavior for ACKed queues | Supports replay from retained offsets |
| Sending in Spring | `RabbitTemplate.send/convertAndSend` | `RabbitStreamTemplate.send/convertAndSend` |
| Send outcome | Can track publisher confirms/returns if configured | Send methods return `CompletableFuture<Boolean>` |
| Typical protocol & port | AMQP 0-9-1: `5672` | RabbitMQ Stream protocol: `5552` |
| Routing | Exchange + routing key + binding | Template binds to one target stream; super streams have their own partitioning |
| Consumer state | Broker delivery/ACK state | Offset and offset-tracking strategy |

A stream is a RabbitMQ queue type and can receive messages over AMQP in some architectures, but **`RabbitStreamTemplate` in this lesson uses the Stream protocol and stream name**, rather than `convertAndSend(exchange, routingKey, payload)` like `RabbitTemplate`. To publish to a super stream by partition key, configure the corresponding routing; routing is not automatically inferred from a JSON field.

### 2.1. Asynchronous Send Flow

```mermaid
sequenceDiagram
    autonumber
    participant S as Business service
    participant T as RabbitStreamTemplate
    participant C as Stream Java Client
    participant R as RabbitMQ Stream
    participant L as Stream Consumer
    S->>T: convertAndSend(payload)
    T->>C: Encode + publish
    T-->>S: CompletableFuture Boolean
    Note over S: Can do other work
    C->>R: Send record to stream
    R-->>C: Publish confirmation
    C-->>T: Complete future
    T-->>S: whenComplete(ack, error)
    R-->>L: Consumer reads from offset
    Note over L: Business processing is an independent step
```

From the caller's perspective, **asynchronous** means you do not have to call `Future.get()` right after `convertAndSend(...)`. However, `send` may still perform local work such as payload conversion, validation, or producer initialization before returning the future. It **does not promise** constant-time return in every situation.

## 3. Preparing the Environment and Dependencies

### 3.1. Broker Supporting the Stream Protocol

RabbitMQ must support RabbitMQ Streams, enable the stream plugin where required by your version/deployment, and allow clients to reach the stream port (typically `5552`). For local practice, for example:

```bash
# Run in a test environment with RabbitMQ CLI.
rabbitmq-plugins enable rabbitmq_stream
```

Port `5552` differs from AMQP port `5672`; reaching `5672` does not prove the stream client can connect. In a cluster, the Stream Java client also needs to reach nodes matching leader/replica topology; verify DNS, advertised hosts, TLS, and firewalls in container/Kubernetes environments.

### 3.2. Adding the Spring AMQP Stream Library

For a Maven project, add the dedicated Streams module:

```xml
<dependency>
    <groupId>org.springframework.amqp</groupId>
    <artifactId>spring-rabbit-stream</artifactId>
</dependency>
```

The version must match your project's Spring AMQP/Spring Boot BOM; if not using a BOM, declare a compatible version explicitly. Spring AMQP 3.x and later return `CompletableFuture<Boolean>` from `RabbitStreamTemplate`; older Spring AMQP 2.4 docs used `ListenableFuture<Boolean>`, so do not copy old API snippets verbatim into newer projects.

If the application also uses traditional AMQP queues, configure `spring-rabbit`/the appropriate RabbitMQ starter for your Spring Boot version. **`spring-rabbit-stream` is the required API module** for `RabbitStreamTemplate` and `StreamListenerContainer`.

## 4. Creating the Stream and RabbitStreamTemplate

The example uses a stream named `orders.events.stream` with string payloads to avoid JSON converter dependencies. Local configuration with a stream client `Environment`:

```java
import com.rabbitmq.stream.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;

@Configuration
public class OrderStreamConfiguration {
    public static final String STREAM = "orders.events.stream";

    @Bean(destroyMethod = "close")
    Environment streamEnvironment() {
        return Environment.builder()
                .host("localhost")
                .port(5552)
                .username("guest")
                .password("guest")
                .build();
    }

    @Bean(destroyMethod = "close")
    RabbitStreamTemplate orderStreamTemplate(Environment streamEnvironment) {
        return new RabbitStreamTemplate(streamEnvironment, STREAM);
    }
}
```

`Environment` is a long-lived object managing stream connections, producers, and consumers; never create one `Environment` per message. `RabbitStreamTemplate` binds to one stream name; an application can declare multiple templates for multiple streams as needed. On shutdown, close templates/producers and the environment per lifecycle rules. Host, port, and credentials above are **local examples only**; production should use externalized config, secrets, and TLS.

### 4.1. Provisioning the Stream Before Publishing

The stream must exist before publishing. In tests or local setups, you can create it with the Java stream client:

```java
import java.time.Duration;
import com.rabbitmq.stream.Environment;

void provisionForLocalTest(Environment env) {
    env.streamCreator()
            .stream(OrderStreamConfiguration.STREAM)
            .maxAge(Duration.ofDays(7))
            .create();
}
```

This code runs during **initialization/provisioning**, not on every publish. `maxAge` illustrates time-based retention, which can be combined with size limits as needed. Streams keep messages until retention cleans up segments—**they do not store forever**. If a stream already exists with different attributes, re-creating it can fail; manage infrastructure changes as migrations.

Spring AMQP also supports `StreamAdmin` to declare streams via the Java client. When using only stream components, do not expect `RabbitAdmin` to run `QueueBuilder.stream()` when **no standard AMQP connection** is opened. Use `StreamAdmin` or infrastructure provisioning per Spring AMQP docs. To prevent startup ordering races, finish creating the stream **before the application starts publishing/consuming**.

## 5. RabbitStreamTemplate Send API

Do not confuse `RabbitStreamTemplate` with `AsyncRabbitTemplate`. `AsyncRabbitTemplate` handles asynchronous request–reply over AMQP; `RabbitStreamTemplate` **publishes records to a stream** and reports publish outcomes.

Common methods on `RabbitStreamOperations`:

| Method | Payload | Return value |
|---|---|---|
| `convertAndSend(Object message)` | `String` or object converted by `MessageConverter` | `CompletableFuture<Boolean>` |
| `convertAndSend(Object, MessagePostProcessor)` | Allows editing Spring AMQP message properties before sending | `CompletableFuture<Boolean>` |
| `send(org.springframework.amqp.core.Message)` | Spring AMQP `Message` with existing body/headers | `CompletableFuture<Boolean>` |
| `send(com.rabbitmq.stream.Message)` | Native stream `Message` | `CompletableFuture<Boolean>` |
| `messageBuilder()` | Returns native builder bound to producer | Used to build native messages before calling `send` |

`MessageConverter` converts objects into a Spring AMQP message; `StreamMessageConverter` converts a Spring AMQP `Message` into a native stream message. When sending DTOs, choose compatible converters and align schemas/versions between producer and consumer. For `String`, the examples below use the default converter.

### 5.1. Simplest Send Example

```java
import java.util.concurrent.CompletableFuture;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderStreamPublisher {
    private final RabbitStreamTemplate template;

    public OrderStreamPublisher(RabbitStreamTemplate template) {
        this.template = template;
    }

    public CompletableFuture<Boolean> publish(String eventText) {
        if (eventText == null || eventText.isBlank()) {
            return CompletableFuture.failedFuture(
                    new IllegalArgumentException("eventText is required"));
        }
        return template.convertAndSend(eventText);
    }
}
```

Usage:

```java
CompletableFuture<Boolean> result =
        orderStreamPublisher.publish("evt-1001|order-42|CREATED");

result.whenComplete((confirmed, error) -> {
    if (error != null) {
        System.err.println("Stream publish error: " + error);
    } else if (Boolean.TRUE.equals(confirmed)) {
        System.out.println("Broker confirmed stream record");
    } else {
        System.err.println("Stream publish not confirmed");
    }
});
```

The callback above is a learning snippet; production systems need loggers, metrics, and durable state updates. **`true` is only the stream client/broker publish confirmation, not confirmation that a consumer has finished business processing**. `false` indicates the publisher did not receive a successful confirmation per the API, while an exception indicates the send failed with that future error state.

### 5.2. Attaching eventId with MessagePostProcessor

Every event should carry an `eventId` that stays stable across retries. One simple way is placing the ID in both payload and metadata:

```java
import java.util.concurrent.CompletableFuture;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;

record OrderEvent(String eventId, String orderId, String status) {
    String encode() {
        return eventId + "|" + orderId + "|" + status;
    }
}

public CompletableFuture<Boolean> publishEvent(
        RabbitStreamTemplate template, OrderEvent event) {

    return template.convertAndSend(event.encode(), message -> {
        MessageProperties properties = message.getMessageProperties();
        properties.setMessageId(event.eventId());
        properties.setHeader("eventId", event.eventId());
        properties.setHeader("eventType", "OrderStatusChanged");
        return message;
    });
}
```

This snippet illustrates a method placed inside a service class, not standalone top-level Java. In production, validate `eventId`, `orderId`, and `status` and use a JSON schema or properly escaped format rather than joining with `|`.

### 5.3. Sending a Native Stream Message

When you need direct access to native stream client features:

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import com.rabbitmq.stream.Message;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;

public CompletableFuture<Boolean> publishNative(
        RabbitStreamTemplate template, String payload) {

    Message nativeMessage = template.messageBuilder()
            .addData(payload.getBytes(StandardCharsets.UTF_8))
            .build();

    return template.send(nativeMessage);
}
```

With native messages, your application is responsible for encoding and setting required properties. Do not mix `org.springframework.amqp.core.Message` and `com.rabbitmq.stream.Message` without keeping imports distinct; both are named `Message` but belong to different APIs.

## 6. Interpreting CompletableFuture Correctly

### 6.1. Three Main Outcomes

```mermaid
flowchart TD
    A["template.convertAndSend(event)"] --> B["CompletableFuture<Boolean>"]
    B --> C{"How did the future complete?"}
    C -->|true| D["Broker confirmed publish"]
    C -->|false| E["Publish not confirmed successfully"]
    C -->|exception| F["Publish or client error"]
    D --> G["Mark event as published"]
    E --> H["Record failure / controlled retry"]
    F --> H
    G --> I["Wait for independent consumer processing"]
```

Key point: if the future has not completed due to network issues or a slow broker, the caller **lacks proof** of whether the record arrived or not. An application-side timeout must never be interpreted as **“the record was definitely not stored.”**

| Symptom | Interpretation | Action |
|---|---|---|
| Future completes `true` | Publish confirmed by broker/client | Record `CONFIRMED` in outbox; do not infer business completion |
| Future completes `false` | Confirmation was not successful | Log reason/metrics, check connectivity and retry policy |
| Future completes exceptionally | Error occurred during publish | Classify retryable errors; verify stream existence, auth, and networking |
| Deadline exceeded | Outcome is currently `UNKNOWN` | Reconcile or retry with the same event ID; never create a new event |

### 6.2. Avoiding Turning Async Sends into Blocking Sends

The following code **loses asynchronous benefits** when run on a request thread:

```java
// Avoid blocking immediately on a latency-sensitive request path.
Boolean ack = template.convertAndSend(payload).get(5, TimeUnit.SECONDS);
```

Preferred pattern:

```java
return template.convertAndSend(payload)
        .whenComplete((ack, error) -> {
            // Record outcome, update metrics, trigger retry workflow.
            // Do not execute heavy DB queries or blocking I/O directly in the callback.
        });
```

`whenComplete` registers a callback that may execute on the library's future-completion thread. If the callback performs slow work, offload it to a dedicated executor or durable processing channel. If you must wait in tests, use `get(timeout, unit)` to avoid hanging indefinitely, keeping in mind that timing out does not cancel a record already sent.

### 6.3. Never Ignore the Future

This looks like “fire-and-forget”:

```java
template.convertAndSend(payload);
// Completely ignores success/failure.
```

Here the caller loses every signal of failed publishes. For important events, persist `eventId`, tie the future to application state, and alert on failures. If a use case intentionally skips guarantees by design, you must accept data loss and harder reconciliation.

## 7. Reliable Publishing Guarantees: Outbox, Confirms, and Idempotency

Suppose an HTTP API saves an order to the database and then calls `RabbitStreamTemplate` to publish `OrderCreated`:

```text
DB commits OrderCreated
      |
      +--> publish to stream
                 |
                 +--> network drops before future completes
                            |
                            +--> app does not know if publish succeeded
```

A single database transaction cannot **atomically** commit both the database and a stream publisher confirmation. A **transactional outbox** prevents committed events from being forgotten:

1. In **one DB transaction**, persist the order changes and an outbox row with a unique `eventId`, payload, and `PENDING` status.
2. An outbox relay reads unconfirmed rows and calls `RabbitStreamTemplate.convertAndSend(...)`.
3. When the future completes `true`, the relay marks `CONFIRMED`. On `false`, exception, or timeout, mark for handling and retry per policy.
4. If the relay crashes after the broker stores the record but before updating the outbox, the next run may publish again: **consumers must be idempotent** by `eventId`.
5. If broker retention is too short or the relay is offline too long, verify retention against recovery targets.

```mermaid
sequenceDiagram
    autonumber
    participant API as Order API
    participant DB as Database
    participant O as Outbox relay
    participant S as RabbitStreamTemplate
    participant R as RabbitMQ Stream
    API->>DB: Commit order + eventId in outbox
    O->>DB: Read PENDING
    O->>S: convertAndSend(eventId, payload)
    S-->>O: Future
    S->>R: Publish record
    R-->>S: Confirmation
    S-->>O: Future true
    O->>DB: Mark CONFIRMED
    Note over O,DB: Crash before mark can cause duplicate publish
```

### 7.1. Stream-Side Deduplication Does Not Replace Consumer Idempotency

RabbitMQ Streams support **publisher deduplication** when using a **stable producer name** alongside **monotonically increasing publishing IDs** per stream client rules. The broker tracks the **highest publishing ID** for that producer and can drop sends with IDs no higher than what was already recorded.

Important rules:

- Producer names are scoped per stream and must stay stable across restarts; never share one name across concurrent producers interleaving IDs.
- Publishing IDs must **increase monotonically in publish order**; sending ID 10 and then ID 4 may cause the broker to discard 4 even if 4 was never stored.
- When configured properly, this prevents **duplicate publishes inside the log**. It does not stop consumers from reprocessing records on offset replay, nor does it cover side effects outside the stream.
- When using `ProducerCustomizer` to set a producer name, design consistent ID allocation/recovery matching the stream client contract and multi-replica architecture. Never assume setting an arbitrary name gives system-wide exactly-once semantics.

To keep things clear, separate the IDs:

| ID | Scope | Purpose |
|---|---|---|
| `eventId`/`operationId` | Business domain | Deduplicate when applying downstream effects, including replays/producer retries |
| Named producer's `publishingId` | Publisher + one stream | Allows the stream broker to filter duplicate publishes by sequence |
| Stream offset | Record position in log | Consumer resume/replay; never use as a business `eventId` |

### 7.2. Timed-Out Outcomes Remain Uncertain

`orTimeout(...)` or `completeOnTimeout(...)` on a future only changes how the **application waits for a result**—it does not tell RabbitMQ to delete a record. Resending the same `eventId` after a timeout can leave a duplicate in the stream if stream dedup is not configured properly; consumers must process idempotently. Likewise, a successful publish callback does not mean consumers have committed business state.

## 8. Protecting Producers Under High-Throughput Publishing

A loop spawning millions of unbounded `CompletableFuture`s can exhaust memory and overwhelm the stream client, broker, and application tracking structures.

Combine these safeguards:

- **Bound unconfirmed publishes** (*in-flight*): use a semaphore, counter, or bounded send queue; when full, reject or shed load per contract.
- **Respect broker confirmation pace**: if publishing faster than disk persist/confirms, the future backlog grows; adding threads alone will not remove the bottleneck.
- **Bound payload sizes**: use sensible schemas and sizes; store very large payloads in object storage and send references when appropriate.
- **Budgeted timeouts and retries**: exponential backoff, jitter, max attempts, business deadlines; distinguish transient blips from prolonged outages.
- **Avoid blocking work in callbacks**: if DB updates are needed, dispatch to a separate executor/worker with fault handling and durable state.
- **Controlled shutdown**: stop accepting new work, await in-flight publishes up to a deadline, and leave unresolved `eventId`s for the relay to retry.

### 8.1. Example: Bounding In-Flight Sends with a Semaphore

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;

public class BoundedStreamSender {
    private final RabbitStreamTemplate template;
    private final Semaphore slots = new Semaphore(500);

    public BoundedStreamSender(RabbitStreamTemplate template) {
        this.template = template;
    }

    public CompletableFuture<Boolean> send(String payload) {
        if (!slots.tryAcquire()) {
            return CompletableFuture.failedFuture(
                    new RejectedExecutionException("Too many in-flight sends"));
        }

        try {
            return template.convertAndSend(payload)
                    .whenComplete((ack, error) -> slots.release());
        } catch (RuntimeException failureBeforeFuture) {
            slots.release();
            return CompletableFuture.failedFuture(failureBeforeFuture);
        }
    }
}
```

This example caps **500 pending futures** as an illustration, not a universal recommendation. If a future hangs, a slot can remain held for a long time; real systems need deadlines, `UNKNOWN` outcome handling, circuit breakers on broker outages, and a durable outbox for retries. Timing out a future and releasing the slot **does not cancel** an already-dispatched publish. Optimal limits depend on message size, confirmation speed, and available resources.

## 9. Connecting to @RabbitListener and Consumption Offsets

Although this lesson focuses on producers, note that the receiving side uses a **stream-specific listener container**, not a traditional queue container expecting automatic offset semantics.

```java
import com.rabbitmq.stream.Environment;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.listener.RabbitListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;
import org.springframework.stereotype.Component;

@Configuration
public class OrderStreamConsumerConfiguration {
    @Bean("orderStreamListenerFactory")
    RabbitListenerContainerFactory<StreamListenerContainer> listenerFactory(
            Environment env) {
        return new StreamRabbitListenerContainerFactory(env);
    }
}

@Component
class OrderStreamConsumer {
    @RabbitListener(
            id = "orderStreamConsumer",
            queues = OrderStreamConfiguration.STREAM,
            containerFactory = "orderStreamListenerFactory")
    public void listen(String payload) {
        // Process event; must be idempotent in production.
        System.out.println("received=" + payload);
    }
}
```

This is a **basic consumer** example; starting offset, consumer name, and tracking strategy must be configured to match replay requirements. When using `@RabbitListener` with a stream factory, Spring AMQP only supports specific attributes such as `id`, `queues`, `autoStartup`, and `containerFactory`; `queues` must declare **one stream**. Do not assume AMQP queue listener attributes like concurrency or prefetch behave identically on streams.

For exact offset control, use a **native listener**:

```java
import com.rabbitmq.stream.OffsetSpecification;
import com.rabbitmq.stream.Environment;
import org.springframework.amqp.rabbit.listener.RabbitListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;

@Bean("nativeOrderStreamListenerFactory")
RabbitListenerContainerFactory<StreamListenerContainer> nativeFactory(
        Environment env) {
    StreamRabbitListenerContainerFactory factory =
            new StreamRabbitListenerContainerFactory(env);
    factory.setNativeListener(true);
    factory.setConsumerCustomizer((id, builder) -> builder
            .name("orders-projector-v1")
            .offset(OffsetSpecification.first())
            .manualTrackingStrategy());
    return factory;
}
```

With a native listener, the handler can accept a native `com.rabbitmq.stream.Message` and `Context` and call `context.storeOffset()` **after committing business work**. The snippet above is an **alternative configuration** to the basic factory and illustrates starting offsets; do not automatically conclude it replays from the start on every restart, since consumer names and stored offsets affect where consumption resumes. When persisting results to a database, offset storage and data commits still require idempotency.

**Unlike traditional queue ACKs:** reading a record from a stream does not delete it. Offsets track consumption progress, while retention governs when records are removed from the log. Consumers can re-read on restart, so side effects must tolerate replay.

## 10. Monitoring and Verifying Asynchronous Publishing

### 10.1. Recommended Metrics

| Category | Metric/Log | Benefit |
|---|---|---|
| Publish | Total attempts, `true`/`false` confirmations, exceptions | Measures delivery quality to the broker |
| Latency | Time from `convertAndSend` → future completion (p50/p95/p99) | Detects slow broker/channels/I/O |
| In-flight | Uncompleted futures, queue size, rejections | Prevents overload and memory leaks |
| Retry | Attempts per `eventId`, backoff, `UNKNOWN` outcomes | Distinguishes lost confirms from hard failures |
| Stream | Publish rate, throughput, segment/disk usage, retention, replica health | Controls storage and SLAs |
| Downstream | Consumer offset, lag, replay count, duplicate `eventId`s | Prevents conflating publish confirms with business commits |
| Outbox | Pending/confirmed/failed/unknown counts, age of unconfirmed events | Catches forgotten records |

Spring AMQP supports Micrometer Observation for `RabbitStreamTemplate` in compatible versions via `setObservationEnabled(true)`. When enabled, configure registries/metrics/tracing suitable for your project and understand what each metric measures; never infer consumer business outcomes from a publish span alone.

### 10.2. Hands-On Verification Scenarios

1. **Send one message:** create the stream and send `evt-1001|order-42|CREATED`. Observe the future returning `true` and the record appearing in the stream; these are expected outcomes, not measurements run inside this text.
2. **Async callback:** register `whenComplete`, perform other work, and verify the callback fires. Confirm your code does not call `get()` right after sending.
3. **Missing stream:** publish to an unprovisioned stream name in a test environment. Observe the error and future state; add configuration-error detection rather than infinite retries.
4. **Lost confirm:** disrupt the network after publishing but before the callback runs; mark `UNKNOWN`, keep `eventId` intact, and reconcile before resending.
5. **Burst load:** send 10,000 messages in staging; record in-flight futures, `false`/exception rates, p99 latency, and memory with and without bounds.
6. **Outbox retry:** simulate a crash after broker confirmation but before saving `CONFIRMED` in the DB. On recovery, republish and verify consumer deduplication.
7. **Retention and replay:** set a short retention only in test, re-read records by offset while present, and explain when replay lacks sufficient history.
8. **Multi-replica publisher:** plan producer names and publishing IDs; enable stream-side dedup only when sequence coordination is designed, never sharing producer names casually.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `RabbitStreamTemplate.convertAndSend(exchange, key, payload)` | Does not match stream template API | Instantiate template with stream name and call `convertAndSend(payload)` |
| Treating `CompletableFuture<Boolean>` `true` as consumer completion | Reports business success prematurely | Track business state or consumer offset/DB state independently |
| Ignoring the returned future | No visibility into failed or uncertain publishes | Observe via `whenComplete`, logs, and outbox |
| Calling `get()` immediately | Blocks threads, forfeiting async benefits | Use callbacks or track state in a dedicated worker |
| Retrying after timeout with a new `eventId` | Can produce duplicate business events | Keep the original `eventId` and deduplicate downstream |
| Sharing one producer name across replicas with conflicting IDs | Stream dedup may drop valid records | Plan producer ownership and sequence allocation |
| Expecting streams to keep messages forever | Retention may purge unread records | Size retention to SLAs and monitor lag |
| Running heavy blocking work in completion callbacks | Slows completion of other futures | Offload slow I/O to an appropriate executor/worker |
| Creating an `Environment` per send | Wastes connections and resources | Reuse long-lived `Environment`/producer beans |
| Confusing queue ACKs with stream offsets | Broken replay or skipped records | Design consumer tracking and idempotency for streams |

## 12. Review Questions

1. Why does `RabbitStreamTemplate` take `streamName` at construction time instead of offering a `convertAndSend(exchange, routingKey, payload)` overload like `RabbitTemplate`?
2. What does `CompletableFuture<Boolean> = true` confirm? What does it **not** confirm?
3. If the caller times out before confirmation arrives, why can't you conclude the record definitely never entered the stream?
4. Compare `convertAndSend`, `send(Spring Message)`, and `send(native Message)` when customizing metadata.
5. If an app dispatches 100,000 messages without waiting for confirms, what risks arise? How do you design an in-flight bound?
6. A publisher crashes after the broker stores a record but before marking the outbox `CONFIRMED`. What happens on retry, and what must the consumer do?
7. How do producer name and publishing ID differ from `eventId`? Why shouldn't two replicas casually share one named producer?
8. A consumer has read offset 500, and after restarting re-reads offset 480. Is this valid, and how do you prevent duplicate side effects?
9. Why can retention shorter than consumer downtime prevent full replay?

## 13. Official References

- [Spring AMQP — Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html): `RabbitStreamTemplate`, `RabbitStreamOperations`, `StreamAdmin`, and `StreamListenerContainer`.
- [Spring AMQP — RabbitStreamTemplate API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/rabbit/stream/producer/RabbitStreamTemplate.html): send overloads, message converters, and futures.
- [Spring AMQP — Changes in 3.0 Since 2.4](https://docs.spring.io/spring-amqp/reference/4.0/appendix/previous-whats-new/changes-in-3-0-since-2-4.html): migration from `ListenableFuture` to `CompletableFuture`.
- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): stream semantics, retention, replay, and publisher deduplication.
- [RabbitMQ Stream Java Client — Reference](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/): environment, producers, publish confirmations, IDs, and consumer offsets.

**Key Takeaway:** `RabbitStreamTemplate` provides **asynchronous publishing to RabbitMQ Streams** backed by `CompletableFuture<Boolean>`. A successful future tells you **the broker confirmed the record**, while consumer processing, replay, and business side effects remain independent. For a reliable system, combine future monitoring, in-flight bounds, durable publish state, stable `eventId`s, idempotency, and well-sized retention and offset strategies.

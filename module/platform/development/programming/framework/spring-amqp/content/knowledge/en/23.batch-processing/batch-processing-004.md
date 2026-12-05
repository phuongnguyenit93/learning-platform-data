# Automatic De-batching and the deBatchingEnabled Property

## 1. Problem: One Delivery from RabbitMQ, Multiple Records to Process

In **Spring AMQP**, a producer can use `BatchingRabbitTemplate` to pack multiple small messages into a single message sent through RabbitMQ. Batching reduces publish counts and some network/broker overhead, yet the consumer may still want to process **each record individually** with `@RabbitListener`.

Example: an analytics system receives `page-view` events. The producer packs 3 events into one package; the consumer wants to validate, record, and identify each event separately. **De-batching** is the process of splitting a producer-created package into logical messages before invoking the listener.

The `deBatchingEnabled` property controls **whether the listener container automatically unpacks producer-created batches**. When enabled and the listener handles single messages, the application can continue writing `@RabbitListener` accepting a `String` or a DTO just as if the producer were sending normal messages.

After this lesson, you will be able to:

- Distinguish **producer batching**, **de-batching**, and **consumer-side batching**.
- Explain the `springBatchFormat` header and how `SimpleBatchingStrategy` packs `lengthHeader4`.
- Configure `SimpleRabbitListenerContainerFactory.setDeBatchingEnabled(true)` and verify the listener is invoked multiple times for one AMQP delivery.
- Understand the relationship among `deBatchingEnabled`, `batchListener`, and `consumerBatchEnabled`.
- Evaluate the impact on acks, retries, dead-lettering, idempotency, memory, and latency to run reliable asynchronous processing.

## 2. Distinguishing Three Easily Confused Concepts

| Mechanism | Who packs or splits? | Data on the broker | Typical listener shape |
|---|---|---|---|
| **Producer batching** | Producer packs multiple payloads via `BatchingRabbitTemplate` | One AMQP message containing multiple logical elements | Undetermined; depends on consumer |
| **Producer de-batching** | Listener container or listener adapter unpacks the producer package | Broker still delivers only one original AMQP message | `@RabbitListener` receives **one element at a time** or receives `List<?>` if batch listener is enabled |
| **Consumer-side batching** | `SimpleMessageListenerContainer` aggregates messages **already received from the broker** | May consist of multiple independent AMQP messages | `@RabbitListener` receives `List<?>` when configured as a batch listener |

**Key distinction:** De-batching does not create extra messages in RabbitMQ. A single physical message received from a queue is merely **split into multiple elements inside the application**. Thus, the number of times listener code executes can exceed the number of messages the broker delivered.

### 2.1. Example: One Physical Message Containing Three Elements

Suppose the producer sends in order:

```text
event-101
event-102
event-103
```

With `batchSize = 3` and without exceeding the buffer limit, the producer emits **one** AMQP message whose body looks like:

```text
[4-byte length][event-101]
[4-byte length][event-102]
[4-byte length][event-103]
```

On the original message, Spring AMQP sets the header `springBatchFormat = lengthHeader4`. On the receiving side, the default `SimpleDebatchingStrategy` recognizes this packing format, reads the lengths, and splits it into three fragments.

```mermaid
flowchart LR
    P["Producer: 3 events"] --> B["BatchingRabbitTemplate"]
    B --> E["Direct exchange"]
    E --> Q["Queue: 1 AMQP message"]
    Q --> C["Listener container: deBatchingEnabled=true"]
    C --> L1["@RabbitListener: event-101"]
    C --> L2["@RabbitListener: event-102"]
    C --> L3["@RabbitListener: event-103"]
```

The diagram shows **three listener invocations** but **one broker message**. Do not infer that the broker issued three delivery tags or that the three fragments can be acked individually.

### 2.2. Batch Recognition Mechanism

Spring AMQP's `SimpleBatchingStrategy` wraps each element with a 4-byte length prefix and marks the batch type in the `springBatchFormat` header. When `deBatchingEnabled=true`, the container uses the appropriate de-batching strategy to produce each fragment.

Systems writing custom producers **cannot just add the header and join strings with commas**: the body must strictly conform to the wire format the de-batcher understands. Across different technologies or formats, agree on a wire format contract or create a suitable `BatchingStrategy`/converter. Each record payload should carry an identifier for deduplication and reconciliation.

With `SimpleBatchingStrategy`, batch message metadata is primarily taken from the first message. Do not assume per-element AMQP properties (such as message ID, custom headers, or correlation) are preserved as if they were independent broker messages. If needed, embed identifying data inside each record's payload.

## 3. Where Does the deBatchingEnabled Property Operate?

`deBatchingEnabled` is a **listener container** property; with `@RabbitListener`, you typically configure it via `SimpleRabbitListenerContainerFactory` or `DirectRabbitListenerContainerFactory` as appropriate. The default value for producer-created batch de-batching is **`true`** in standard Spring AMQP containers.

| Setting | Result with a producer-created batch |
|---|---|
| `deBatchingEnabled = true`, single-element listener | The container unpacks automatically; each fragment invokes the listener separately. |
| `deBatchingEnabled = false`, single-element listener | The container does not unpack; the listener may receive the packed binary body and cannot treat it as a normal payload. |
| `batchListener = true`, `consumerBatchEnabled = false` | The container factory typically delegates de-batching to the listener adapter, placing fragments into `List<?>` for the listener to process in one call. |
| `consumerBatchEnabled = true` | The container further aggregates messages received from the broker; **`deBatchingEnabled` must be `true`** and the listener must support receiving batches. |

### Why can enabling batchListener set deBatchingEnabled to false on the container?

This **does not mean data stops being de-batched**. When `setBatchListener(true)` is set without consumer-side batching, Spring AMQP may set `deBatchingEnabled=false` on the container so the **listener adapter** receives the original message, unpacks the fragments, and builds a `List<?>` for the `@RabbitListener`-annotated method.

There are two valid ways to invoke the listener:

```text
Container de-batches automatically:
  1 broker message -> container splits -> listen(item1), listen(item2), listen(item3)

Batch listener:
  1 broker message -> adapter splits -> listen(List.of(item1, item2, item3))
```

If you are learning `deBatchingEnabled`, **start with a single-element listener**, because the outcome is easiest to observe. Only when you need to process multiple fragments in one method should you move to `batchListener` and study whole-batch ack/retry policies.

## 4. Spring Boot Example: Sending a Batch and Auto-Splitting into Individual Callbacks

The example below uses **Spring AMQP with RabbitMQ**, setting up the exchange, queue, binding, a producer sending batches via the dedicated `RabbitTemplate`, and a consumer receiving via `@RabbitListener`.

Add the starter whose version is managed by the Spring Boot BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Example broker configuration in a development environment:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
```

The `guest` account is only for local testing under RabbitMQ's default configuration. Production requires dedicated accounts, virtual hosts, permissions, and connection security.

### 4.1. Topology: Direct Exchange, Queue, Binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EventBatchTopology {
    public static final String EXCHANGE = "events.batch.exchange";
    public static final String QUEUE = "events.batch.queue";
    public static final String ROUTING_KEY = "events.batch";

    @Bean
    DirectExchange eventBatchExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue eventBatchQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding eventBatchBinding(Queue eventBatchQueue,
                              DirectExchange eventBatchExchange) {
        return BindingBuilder.bind(eventBatchQueue)
                .to(eventBatchExchange).with(ROUTING_KEY);
    }
}
```

A `direct` exchange routes messages based on a routing key matching the binding. `QueueBuilder.durable(...)` preserves the queue definition across broker restarts, but **does not guarantee every published message is persisted**: that still depends on delivery mode, confirms, and broker configuration.

### 4.2. Producer: Batch of 3 Messages, Emitted on Count or Timeout

```java
import org.springframework.amqp.rabbit.batch.SimpleBatchingStrategy;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.BatchingRabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Configuration
public class EventBatchProducerConfig {
    @Bean
    ThreadPoolTaskScheduler eventBatchScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(1);
        scheduler.setThreadNamePrefix("event-batch-");
        return scheduler;
    }

    @Bean
    BatchingRabbitTemplate eventBatchingRabbitTemplate(
            ConnectionFactory connectionFactory,
            ThreadPoolTaskScheduler eventBatchScheduler) {

        int batchSize = 3;
        int bufferLimit = 64 * 1024; // bytes, a larger batch may be emitted early
        long timeoutMs = 500L;      // emit a partial batch after waiting

        SimpleBatchingStrategy strategy =
                new SimpleBatchingStrategy(batchSize, bufferLimit, timeoutMs);

        return new BatchingRabbitTemplate(
                connectionFactory, strategy, eventBatchScheduler);
    }
}
```

`BatchingRabbitTemplate` extends `RabbitTemplate` and buffers payloads before publishing. It does not activate automatically just because the queue/consumer uses Spring AMQP; you must create a template with a `BatchingStrategy` and send through that template.

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.BatchingRabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class EventBatchPublisher {
    private final BatchingRabbitTemplate template;

    public EventBatchPublisher(BatchingRabbitTemplate template) {
        this.template = template;
    }

    public void publish(String eventId) {
        Message message = MessageBuilder
                .withBody(eventId.getBytes(StandardCharsets.UTF_8))
                .setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN)
                .build();

        template.send(EventBatchTopology.EXCHANGE,
                EventBatchTopology.ROUTING_KEY, message);
    }

    public void publishThree() {
        publish("event-101");
        publish("event-102");
        publish("event-103"); // reached 3 elements: strategy emits a batch
    }
}
```

The three parameters of `SimpleBatchingStrategy` have distinct effects:

- **`batchSize`:** element count threshold to emit a batch.
- **`bufferLimit`:** batch size threshold; when about to exceed the limit, the strategy can emit a **partial batch**. This limit does not necessarily block a single oversized payload.
- **`timeout`:** time limit for holding a partial batch; optimizes throughput at the cost of batching wait latency.

**Data-loss note:** Unemitted elements remain in producer memory. If the process dies before flushing/publishing, waiting elements can be lost. For critical workloads, design an outbox, persistence, and publish confirmations; do not treat calling `send(...)` on a batching template as confirmation that RabbitMQ received the message.

### 4.3. Consumer: Enable deBatchingEnabled, Process One Event at a Time

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EventBatchConsumerConfig {

    @Bean
    SimpleRabbitListenerContainerFactory debatchingFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setDeBatchingEnabled(true);
        factory.setBatchListener(false);  // listener receives each element individually
        return factory;
    }
}
```

In Spring Boot, `@RabbitListener` support is usually auto-configured; if configuring Spring AMQP manually and the annotation is not activated, add `@EnableRabbit` to the appropriate configuration class.

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class SingleEventListener {

    @RabbitListener(
            queues = EventBatchTopology.QUEUE,
            containerFactory = "debatchingFactory")
    public void handle(String eventId,
            @Header(AmqpHeaders.BATCH_SIZE) Integer batchSize,
            @Header(AmqpHeaders.LAST_IN_BATCH) boolean lastInBatch) {

        System.out.printf("event=%s, batchSize=%d, last=%s%n",
                eventId, batchSize, lastInBatch);
        // In real production: record eventId in DB idempotently.
    }
}
```

In current Spring AMQP versions, producer-batch fragments carry additional metadata:

- `AmqpHeaders.BATCH_SIZE`: size of the producer batch.
- `AmqpHeaders.LAST_IN_BATCH`: `true` when this is the final element of the batch, `false` for preceding elements.

**Expected output** when calling `publishThree()` with only this listener consuming the queue:

```text
event=event-101, batchSize=3, last=false
event=event-102, batchSize=3, last=false
event=event-103, batchSize=3, last=true
```

These lines are illustrative logs; exact timing depends on the scheduler, broker, consumer count, and runtime settings. When testing multiple batches concurrently with multiple consumers, overall ordering across batches is not necessarily preserved.

## 5. What Happens If deBatchingEnabled Is Disabled?

When you set `factory.setDeBatchingEnabled(false)` **without** configuring a batch listener, the container does not unpack the producer batch's body before invoking the listener. Instead of three separate payloads, the listener can see the **binary-packed combined body** along with the `springBatchFormat` header.

To observe this without misdecoding it as a UTF-8 string:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

// Illustration: use another factory with deBatchingEnabled=false;
// do not run this listener concurrently with SingleEventListener on the same queue.
public class RawBatchListener {
    @RabbitListener(
            queues = EventBatchTopology.QUEUE,
            containerFactory = "rawBatchFactory")
    public void handle(Message envelope) {
        byte[] rawBody = envelope.getBody();
        Object format = envelope.getMessageProperties()
                .getHeaders().get("springBatchFormat");
        System.out.printf("rawBytes=%d, batchFormat=%s%n",
                rawBody.length, format);
    }
}
```

Here `rawBatchFactory` is an **illustrative factory name** that you must declare with `setDeBatchingEnabled(false)` if you want to run this case. Do not enable both listeners on the **same queue** simultaneously to compare output, because they become competing consumers and each message is delivered to only one consumer.

Disabling this property is not a default performance optimization. If you want the entire list of payloads, usually use a Spring AMQP **batch listener** instead of manually parsing byte streams and handling headers at the application layer.

## 6. To Receive `List<?>`, Use batchListener, Not Only deBatchingEnabled

In batch listener mode, one invocation receives multiple elements:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;

@Bean
SimpleRabbitListenerContainerFactory producerBatchListFactory(
        ConnectionFactory connectionFactory) {
    SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setBatchListener(true);
    return factory;
}
```

```java
import java.util.List;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(
        queues = EventBatchTopology.QUEUE,
        containerFactory = "producerBatchListFactory")
public void handleBatch(List<String> events) {
    for (String eventId : events) {
        // Process each event inside a single invocation.
    }
}
```

These two snippets are an **alternative** to the single-element listener in section 4, not beans/methods to paste into the same file and run concurrently. With `batchListener=true` and without `consumerBatchEnabled`, producer de-batching typically happens inside the listener adapter; the list is built from fragments of a single producer batch. If the broker receives regular messages, `batchListener` **alone does not create a mechanism to aggregate multiple independent deliveries** into a larger batch.

To make the **consumer automatically aggregate independent broker messages**, use `SimpleRabbitListenerContainerFactory`:

```java
@Bean
SimpleRabbitListenerContainerFactory consumerBatchFactory(
        ConnectionFactory connectionFactory) {
    SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setBatchListener(true);
    factory.setConsumerBatchEnabled(true);
    factory.setDeBatchingEnabled(true); // required for consumer-side batching
    factory.setBatchSize(10);
    factory.setReceiveTimeout(1_000L);
    return factory;
}
```

Here the container collects up to about 10 **deliveries from the broker** before invoking the batch listener; upon timeout expiration it may pass a partial batch to the listener. If one delivery happens to be a **producer batch** containing 20 fragments, the resulting `List<?>` can be **larger than `batchSize=10`** because the container counts messages from the broker, not fragments after de-batching.

Across Spring AMQP versions there are minor differences in automatic batch listener configuration: from Spring AMQP 3.0 onward, `consumerBatchEnabled=true` on the factory automatically sets `batchListener=true`. Writing both properties explicitly keeps the example's intent clear and makes reading documentation across versions easier.

### Configuration Selection Table

| Goal | Core settings | Listener method |
|---|---|---|
| Process each fragment of a producer batch | `deBatchingEnabled=true`, `batchListener=false` | `handle(String event)` |
| Process an entire producer batch in one invocation | `batchListener=true`, consumer-side batching disabled | `handle(List<String> events)` |
| Aggregate independent broker messages into a batch for processing | `consumerBatchEnabled=true`, `deBatchingEnabled=true`, `batchListener=true` | `handle(List<String> events)` |
| Inspect the raw packed binary body | `deBatchingEnabled=false`, listener receives raw `Message` | `handle(Message envelope)` |

## 7. Ack, Reject, Retry, and DLQ: The Boundary Remains the Physical Message

This is the most important consequence when building reliable asynchronous systems: **unpacking one delivery into three callbacks does not turn them into three independent ack units in RabbitMQ**.

Suppose a producer batch contains `A`, `B`, `C`. The listener processes `A` and `B` successfully but throws an exception while processing `C`:

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Spring AMQP container
    participant L as @RabbitListener
    B->>C: 1 AMQP delivery = [A,B,C]
    C->>L: handle(A)
    L-->>C: Success
    C->>L: handle(B)
    L-->>C: Success
    C->>L: handle(C)
    L--xC: Exception
    Note over B,C: Ack/reject applies to the original delivery
    C-->>B: Reject / requeue per error handler
    B->>C: May redeliver [A,B,C]
```

If requeue/redelivery is configured, **A and B may run again** even though they succeeded on the prior attempt. If configured to reject without requeue and a dead-letter exchange exists, typically **the entire original message** goes to the DLQ, not just fragment `C`.

Points to keep in mind:

- `AcknowledgeMode.AUTO` defaults to letting the container ack on success; when the listener throws an exception, nack/requeue/reject behavior depends on the error policy, retries, and configuration. Do not assume each fragment is acked individually.
- `AcknowledgeMode.MANUAL` must operate on the **broker message's delivery tag**, not a "per-fragment delivery tag" invented by Spring. Never call `basicAck` repeatedly for each fragment with the same delivery tag; duplicate acknowledgments can break the channel.
- **Listener-level retries** can re-run a fragment/logic block; **broker redelivery** can re-emit the entire physical message. Distinguish these two retry layers when counting processing attempts.
- **DLQ** isolates failing messages, but to handle individual bad fragments separately, the application must implement its own unpacking, logging, or per-record republishing workflow with stable identifiers.
- **Idempotency** is the practical safeguard: every record has an `eventId`; the database uses a unique constraint or inbox table to skip already-committed records, even when the entire batch is redelivered.

### Idempotent Replay Example

Suppose the listener writes to an event table:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

The worker should bind **writing the business side effect** and **recording the processed `eventId`** inside the same appropriate transaction. Simply checking `exists(eventId)` before inserting is prone to race conditions with multiple consumers. Use a unique constraint and transaction to guard against concurrent duplicate writes. If side effects occur in external systems outside the database (HTTP, payments, email), you need that system's idempotency/outbox/reconciliation mechanism; local DB transactions do not cover external side effects.

## 8. Impact on Throughput, Memory, and System Observability

De-batching reduces the number of **broker deliveries**, but does not eliminate the cost of **processing each record** inside the application. De-batching itself also consumes CPU and memory to read the byte stream, create fragments, convert payloads, and invoke the listener.

Illustrative example: a producer has 30,000 small events; packing 100 elements per bundle theoretically yields around **300 broker deliveries**, while a single-element listener still executes **30,000 times**. Actual counts may vary due to `bufferLimit`, timeouts, and partial batches.

| Parameter or metric | If set too low | If set too high |
|---|---|---|
| Producer `batchSize` | Little overhead reduction | Large batches, wide error blast radius, higher pre-publish latency |
| `bufferLimit` | Sends many short batches | Large messages, higher memory/bandwidth and retry cost |
| Producer `timeout` | Partial batches emitted early, lower throughput | Messages sit in memory longer, slower response, higher pre-publish loss risk |
| Consumer `prefetch` | May starve for messages to process continuously | Many unacked messages, high memory usage and redelivery volume on error |
| `consumer concurrency` | Backlog builds easily under load | CPU/DB contention; harder to preserve inter-batch ordering |

Monitor both **broker metrics** (publish/deliver/ack, queue ready/unacked, redeliveries, DLQ, bytes/message size) and **business metrics** (processed fragments, errors/fragment, duplicate `eventId`, processing time, and lag). Looking solely at broker message counts might lead you to think the system processed 300 "jobs" when it actually ran 30,000 records.

At minimum, log at the business level with `eventId`, `batchId` if self-defined, and processing duration; avoid logging full sensitive payloads. With tracing, one AMQP delivery can spawn multiple item-processing spans: observability tooling should distinguish the **envelope** from the **fragments**.

## 9. Common Errors and How to Diagnose Them

| Symptom | Common cause | How to verify |
|---|---|---|
| Listener only receives an unreadable binary string | `deBatchingEnabled=false` or batch data is not unpacked | Check the selected factory, `springBatchFormat` header, body format |
| Listener invoked once instead of three times | Producer did not actually pack three elements, or a batch listener is active | Check `BatchingRabbitTemplate`, `batchSize`, `setBatchListener(true)` |
| Listener receives `List<?>` but only one item each time | Only `batchListener` is enabled; producer sends independent messages; `consumerBatchEnabled` not enabled | Distinguish producer batch from consumer-side batching |
| Consumer throws error when `consumerBatchEnabled` is enabled with `deBatchingEnabled` disabled | Incompatible settings | Enable de-batching and use the matching batch listener type |
| One bad item causes already-processed items to re-run | Nack/requeue applies to the original broker message | Check retries and acks; add idempotency by `eventId` |
| Broker queue has few deliveries but listener logs are huge | Container is de-batching | Compare envelope count against fragment count from headers/metrics |
| Events lost when producer crashes before sending | Incomplete batch still sitting in memory | Review persistence/outbox, flush, confirms, and timeout strategy |
| DLQ holds the whole batch instead of one bad record | Broker dead-letters the physical message | Decide whether a replay/per-record split mechanism is needed |

## 10. Hands-On Exercises

1. Configure `SimpleBatchingStrategy(3, 64 * 1024, 500)` and send three events with `publishThree()`. Observe the number of `@RabbitListener` invocations, `BATCH_SIZE`, and `LAST_IN_BATCH`. Explain why there may be only one broker message.
2. Send two events and stop sending. Predict when the producer will emit the partial batch. Measure latency when increasing timeout from 500 ms to 5,000 ms.
3. Temporarily switch the consumer to `deBatchingEnabled=false` and receive a raw `Message`. Explain why you should not call `new String(rawBody)` and treat it as two or three independent events.
4. Try switching the listener to `batchListener=true`. Compare one callback receiving `List<String>` against multiple callbacks receiving `String`. Identify which responsibility moved from the container to the adapter.
5. Make the third callback throw an exception and configure bounded requeuing. Test whether items one and two repeat; propose a `processed_events` table and an idempotent commit approach.
6. Enable `consumerBatchEnabled=true`, set `batchSize=2`, and send a producer batch containing three fragments. Explain why the fragment count in `List<?>` can exceed `batchSize`.
7. Propose how to handle an invalid record so it does not cause the entire batch to loop infinitely, and how to preserve full context when routing it to a DLQ or a dedicated error channel.

## 11. References

- [Spring AMQP Reference — Batched Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/de-batching.html): automatic de-batching, rejection boundaries, and consumer-side batching.
- [Spring AMQP Reference — @RabbitListener with Batching](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/batch.html): batch listener, `LAST_IN_BATCH`, `BATCH_SIZE`, and relationships among properties.
- [Spring AMQP Reference — Sending Messages, Batching section](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `BatchingRabbitTemplate`, `SimpleBatchingStrategy`, `lengthHeader4` format.
- [Spring AMQP API — SimpleBatchingStrategy](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/batch/SimpleBatchingStrategy.html): constructor semantics, buffer limits, and packing strategy.

**Takeaway:** `deBatchingEnabled=true` allows the listener container to automatically unpack a **producer-created batch** into fragments for convenient processing in `@RabbitListener`. However, every batch still originates from one or more **physical deliveries**; during error handling, ack/reject and redelivery must be evaluated at RabbitMQ's message boundary. Properly combining batching with idempotency, bounded retries, dead-lettering, and separate envelope/fragment metrics is the foundation for reliable asynchronous processing.

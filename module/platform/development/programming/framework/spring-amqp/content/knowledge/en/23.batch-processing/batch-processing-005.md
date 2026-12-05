# `consumerBatchEnabled`, `batchListener`, and Listener Parameter Types in Spring AMQP

In Spring AMQP, a standard `@RabbitListener` receives **one message per invocation**. When storing logs, synchronizing data, computing statistics, or writing many records to a database, processing each message individually can increase service calls and transaction overhead. A **batch listener** allows grouping messages into a list and processing them in a single method invocation.

The two most easily confused configurations are `consumerBatchEnabled` and `batchListener`. They are related, yet solve **two different tasks**:

- `consumerBatchEnabled`: tells the **consumer container to proactively aggregate** multiple messages received from RabbitMQ into a batch.
- `batchListener`: tells the **listener adapter** that the `@RabbitListener` method expects a batch, typically `List<...>`, instead of a single payload.

The **Batch Processing** chapter of **SPRING_AMQP** focuses on the meaning of these two options, how to declare listener parameter types, impacts on ack/retry/dead-lettering, and how to test against a real RabbitMQ broker.

## 1. What Types of Batches Exist?

RabbitMQ normally still transmits individual deliveries. Having your application receive a `List` does not mean the broker automatically turns a group of messages into a single transactional message.

| Mechanism | Who creates the batch? | What goes through the broker? | Listener's role |
|---|---|---|---|
| Standard consumption | No batch | Individual messages | Method receives one payload/message at a time |
| **Producer-side batching** | Producer, e.g., `BatchingRabbitTemplate` | One AMQP message may hold multiple packed logical messages | Container may de-batch; batch listener may receive a list |
| **Consumer-side batching** | `SimpleMessageListenerContainer` | Individual AMQP messages | Container aggregates received deliveries and invokes listener with a list |
| Combined producer + consumer batching | Both sides | Both packed AMQP messages and individual messages | De-batched list may contain more elements than the target size |

Example of consumer-side batching with `batchSize = 3`:

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as RabbitMQ
    participant C as SimpleMessageListenerContainer
    participant L as @RabbitListener
    P->>B: message A
    P->>B: message B
    P->>B: message C
    B->>C: delivery A
    B->>C: delivery B
    B->>C: delivery C
    C->>L: List[A, B, C]
    L-->>C: Processing complete
    C-->>B: Acknowledge messages per ack mode
```

A batch is the unit of **method invocation on the consumer side**. Every delivery remains subject to RabbitMQ's rules for prefetch, acknowledgments (ack), redelivery, and dead-lettering.

## 2. `consumerBatchEnabled`: Enabling Batch Aggregation on the Consumer

`consumerBatchEnabled` is a setting on **`SimpleRabbitListenerContainerFactory` / `SimpleMessageListenerContainer`**. When enabled, the container attempts to aggregate multiple messages before invoking the listener; **do not use `DirectMessageListenerContainer`** for this consumer-side batch aggregation feature.

Related properties:

| Property | Function | Notes |
|---|---|---|
| `consumerBatchEnabled = true` | Enables message aggregation on the consumer | Also enables `batchListener` |
| `batchSize` | Target message count per batch on the consumer | It is a target, not a guarantee that every batch is full |
| `receiveTimeout` | Max wait time on a receive attempt | When messages are scarce, a smaller batch may be delivered |
| `batchReceiveTimeout` | Caps total batch collection time in versions supporting this property | Check your Spring AMQP version |
| `prefetchCount` | Unacked deliveries the broker may push to one consumer | Ensure it is at least `batchSize` when using consumer batching |
| `concurrentConsumers` | Number of consumers running in parallel | Each consumer builds its own batches; there is no single global batch across all consumers |

Example: setting `batchSize = 10` when the queue only holds 4 messages. The container can invoke the listener with a 4-element list after the wait period expires rather than waiting forever for 10. Batches can be smaller due to timeouts, low queue volume, or interrupted consumption.

**Distinguishing `batchSize` and `prefetchCount`:** `batchSize` relates to container batching and acknowledgment policy; `prefetchCount` controls how many unacked messages the broker grants. Setting `prefetchCount` too low relative to `batchSize` can hinder effective batch collection.

## 3. `batchListener`: Defining the `@RabbitListener` Method Contract

`batchListener = true` lets the listener adapter invoke the method with a **list of elements**. A batch listener configuration can process producer-packed batches (after container de-batching) even without enabling consumer-side aggregation of separate deliveries.

Key points:

1. Setting only `batchListener = true` **does not mean** the container will proactively wait to aggregate multiple independent deliveries into one call.
2. Setting `consumerBatchEnabled = true` on `SimpleRabbitListenerContainerFactory` **automatically enables `batchListener`**; you do not have to repeat the other setter.
3. The listener method signature must match how the framework converts batches, e.g., `List<String>`, `List<OrderEvent>`, or `List<org.springframework.amqp.core.Message>`.
4. Do not reuse the same batch factory for every `@RabbitListener` in the application if other listeners are still written to accept single messages.

Example configuration scoped to one listener group:

```java
@RabbitListener(
        queues = BatchAmqpConfig.QUEUE,
        containerFactory = "consumerBatchFactory")
public void onBatch(List<String> events) {
    // events is the list of payloads in the batch
}
```

If batching is not enabled and the method accepts `String`, the container calls the method per message instead of creating a `List` as above.

## 4. Complete Spring Boot Example: Aggregating Events for Batch Processing

This example uses a direct exchange, queue `demo.audit.events`, and routing key `audit.created`. The producer sends 12 independent Strings; the listener receives them in batches with a target size of 5.

### 4.1. Dependencies and Connection

Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
```

Example `application.yml` for a local RabbitMQ instance:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
```

`guest/guest` is only suitable for local development with default broker settings; real deployments require dedicated credentials and connection management.

### 4.2. Declaring Topology and Factory

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class BatchAmqpConfig {
    public static final String EXCHANGE = "demo.audit.exchange";
    public static final String QUEUE = "demo.audit.events";
    public static final String ROUTING_KEY = "audit.created";

    @Bean
    public DirectExchange auditExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    public Queue auditQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding auditBinding(
            @Qualifier("auditQueue") Queue queue,
            @Qualifier("auditExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(ROUTING_KEY);
    }

    @Bean("consumerBatchFactory")
    public SimpleRabbitListenerContainerFactory consumerBatchFactory(
            ConnectionFactory connectionFactory,
            SimpleRabbitListenerContainerFactoryConfigurer configurer) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setConsumerBatchEnabled(true); // Automatically enables batchListener
        factory.setBatchSize(5);               // Target element count
        factory.setReceiveTimeout(1_000L);     // Wait when batch is not yet full
        factory.setPrefetchCount(10);          // Room for multiple in-flight messages
        factory.setConcurrentConsumers(1);     // Easy to observe in the example
        return factory;
    }
}
```

Here `configurer.configure(...)` lets the factory inherit RabbitMQ settings managed by Spring Boot. `consumerBatchFactory` has its own name so it only attaches to listeners that need batches.

If you test with `batchSize = 5` and publish 12 messages consecutively, you may observe batches of 5, 5, and 2 elements. That is **not a guaranteed partition**: consumer arrival timing, gaps between messages, timeouts, and concurrency all affect actual batch sizes.

### 4.3. Producer Sending Individual Messages

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class AuditPublisher {
    private final RabbitTemplate rabbitTemplate;

    public AuditPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishSample() {
        for (int i = 1; i <= 12; i++) {
            rabbitTemplate.convertAndSend(
                    BatchAmqpConfig.EXCHANGE,
                    BatchAmqpConfig.ROUTING_KEY,
                    "created-" + i
            );
        }
    }
}
```

Each `convertAndSend()` call here sends **one** message. They are not packed into a producer-side batch. The consumer container is the side that aggregates deliveries into a list.

### 4.4. Listener Receiving `List<String>`

```java
import java.util.List;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AuditBatchListener {

    @RabbitListener(
            queues = BatchAmqpConfig.QUEUE,
            containerFactory = "consumerBatchFactory")
    public void handle(List<String> events) {
        System.out.println("Batch size = " + events.size());

        for (String event : events) {
            if (event == null || event.isBlank()) {
                throw new IllegalArgumentException("Empty event");
            }
            System.out.println("Processing " + event);
        }
    }
}
```

With String payloads and the default `SimpleMessageConverter`, Spring AMQP can convert each payload into a String when the adapter builds the list. The example uses `System.out` for visibility; in production systems, replace the loop with a batch persistence call and structured logging.

**A single listener invocation receives a batch; that does not automatically turn operations inside the loop into an atomic transaction.** If four records are written successfully and the fifth fails, reprocessing requires duplicate prevention.

## 5. Three Listener Parameter Types You Need to Know

The common types below are typically used when `batchListener` is enabled. Choose a type based on metadata access needs and your message converter setup.

### 5.1. `List<org.springframework.amqp.core.Message>` — raw AMQP messages

When you need to read `byte[]`, content type, message ID, or AMQP headers, receive raw messages:

```java
import java.nio.charset.StandardCharsets;
import java.util.List;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(
        queues = BatchAmqpConfig.QUEUE,
        containerFactory = "consumerBatchFactory")
public void handleRaw(List<Message> messages) {
    for (Message message : messages) {
        String body = new String(
                message.getBody(), StandardCharsets.UTF_8);
        Object source = message.getMessageProperties()
                .getHeaders().get("source");
        System.out.println(body + ", source=" + source);
    }
}
```

This is an **alternative** to the `handle(List<String>)` method above, not a second listener to attach simultaneously to the same example queue. If both are registered, RabbitMQ distributes messages as competing consumers; each consumer receives only a subset of messages.

The advantage of `List<Message>` is retaining full access to AMQP properties. In return, the developer must decode the body according to the agreed `contentType`, `contentEncoding`, and payload contract; do not assume all bytes are UTF-8 if the application handles multiple formats.

### 5.2. `List<org.springframework.messaging.Message<?>>` — payloads with mapped headers

`org.springframework.messaging.Message<?>` belongs to Spring Messaging's abstraction, distinct from `org.springframework.amqp.core.Message`:

```java
import java.util.List;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.Message;

@RabbitListener(
        queues = BatchAmqpConfig.QUEUE,
        containerFactory = "consumerBatchFactory")
public void handleSpringMessages(List<Message<?>> messages) {
    for (Message<?> message : messages) {
        Object payload = message.getPayload();
        Object source = message.getHeaders().get("source");
        System.out.println(payload + ", source=" + source);
    }
}
```

This is also an **alternative method signature**—run only one listener on the queue during the example. The Spring Messaging type is convenient when working with converter-processed payloads **and** per-message headers. AMQP headers are mapped into Spring Messaging according to the header mapper's rules; do not assume every metadata field stays identical.

### 5.3. `List<T>` — business payloads only

`List<String>` in the main example is a form of `List<T>`. When using a DTO:

```java
public record AuditEvent(String eventId, String action) {}

@RabbitListener(
        queues = "demo.audit.dto.events",
        containerFactory = "consumerBatchFactory")
public void handleDtos(List<AuditEvent> events) {
    for (AuditEvent event : events) {
        auditService.storeIfAbsent(event.eventId(), event.action());
    }
}
```

The DTO example **assumes** you have declared queue `demo.audit.dto.events`, the `auditService` bean, and a matching JSON converter. The default `SimpleMessageConverter` **will not automatically convert an arbitrary JSON body into a DTO** just because the method declares `List<AuditEvent>`. To run in practice, the producer must send JSON and the client/listener must align on `MessageConverter`, content type, type mapping, and schema version. Across different Spring AMQP versions, JSON converter class names may vary; use the API matching your project's dependency.

**Quick comparison:**

| Method parameter | Accessible content | When to choose |
|---|---|---|
| `List<org.springframework.amqp.core.Message>` | Raw bytes and AMQP properties per message | Need raw AMQP metadata or multi-format payloads |
| `List<org.springframework.messaging.Message<?>>` | Converted payload and Spring Messaging headers | Need both payload and headers via Spring's abstraction |
| `List<String>` or `List<AuditEvent>` | Converted business payloads | Want to focus on business logic with a properly configured converter |

Do not confuse the two classes named `Message`. If you must use both in the same Java file, use fully qualified names to avoid import conflicts.

## 6. Producer Batches and Consumer Batches Can Combine

Suppose the producer uses `BatchingRabbitTemplate` to send a **physical AMQP message containing 8 logical messages**. If the container has both de-batching and consumer batching enabled, when reading this AMQP message the container can split it into 8 logical elements and place them into the listener's list.

Consequences:

- `batchSize` is the target count of **deliveries/messages aggregated** on the consumer side, not necessarily a hard ceiling on elements after de-batching.
- A listener can receive a list **larger than `batchSize`** when producer batching and consumer batching are both active.
- Logical elements from a producer batch share the same broker-level delivery; you cannot infer the number of independent delivery tags from the `List` size.
- To estimate memory, DB write batch sizes, or downstream request limits, account for both element count **and total byte size**.

To avoid confusion while debugging, distinguish the number of AMQP messages delivered by the broker, logical messages after de-batching, and actual `List` elements received by the listener.

## 7. Ack, Retry, Transactions, and Dead-Lettering in Batch Processing

### 7.1. Succeeding a batch does not mean each element is acked individually

With standard `AcknowledgeMode.AUTO`, the container is responsible for acknowledging messages after the listener completes successfully. When a listener processes a batch, do not assume the framework inspects each element's result and acks only valid elements.

Suppose:

```text
Batch: [A, B, C, D, E]

Save A succeeded
Save B succeeded
Save C -> failed
D and E have not run yet
```

If the listener throws an exception, the container's error policy may requeue/redeliver messages in the batch. On reprocessing, **A and B may appear again**, even though their business operations already succeeded. Therefore, DB write logic should be idempotent, e.g., via a unique key on `eventId` or an appropriate upsert.

In certain Spring AMQP versions, `BatchListenerFailedException` supports pinpointing the failing message/index for some batch processing paths; do not assume every listener style, producer-sourced batch, and acknowledge mode handles the remaining items identically. Check your version's docs and write integration tests before relying on per-element ack/reject behavior.

### 7.2. Be Careful with `AcknowledgeMode.MANUAL`

When choosing manual ack, the application is responsible for using the `Channel` and delivery tags properly. RabbitMQ ack/nack operates **by delivery tag on a channel**, which differs from an element's index in a converted or de-batched `List`.

Avoid reflexively calling:

```java
channel.basicAck(lastDeliveryTag, true);
```

without proving for certain which deliveries are on that same channel and belong in the acknowledgment scope. The `multiple = true` parameter acknowledges every unacked delivery **up to** that delivery tag on the channel, which can affect unrelated deliveries if misused.

When learning basic batch listeners, start with `AUTO` and idempotent logic. Only use `MANUAL` when you have clear ack/nack requirements and have tested partial batch failure behavior.

### 7.3. Retries and Dead-Lettering

- Listener-level retries can cause **the entire batch or part of the batch** to be reprocessed depending on the retry mechanism and error reporting. Business code must tolerate message replay.
- For messages that cannot be processed after allowed attempts, configure a dead-letter exchange/queue (DLX/DLQ) to isolate and investigate them. Throwing a regular exception does not create a DLQ automatically; the broker needs the right topology and dead-letter rules.
- Never put poison messages into an infinite requeue loop. Design bounded retry counts, backoff, and an explicit recovery path.
- A batch of multiple DB writes is not automatically wrapped in a single transaction just because the listener receives a `List`. If atomicity is needed, design database transaction boundaries, understand the independence between DB transactions and AMQP acks, and accept the possibility of redelivery.

### 7.4. When Part of a Batch Fails

There are three common design patterns:

1. **All-or-nothing batch:** report success only when every element is valid; rely on idempotency to avoid duplicating previously processed elements after retry.
2. **Per-element error recording:** persist failed records and success states separately; complete the batch only after every item has a recorded outcome or reliable error handoff, avoiding silent drops.
3. **Use smaller batches:** reduces failure blast radius and unacked hold time, at the cost of more calls to the storage system.

In every approach, **never swallow exceptions and return normally** if required messages remain unpersisted or unhanded to a reliable recovery mechanism; doing so can make the container ack unfinished deliveries.

## 8. Tuning Performance and Observability

Batching reduces overhead when downstream operations support handling multiple records at once, such as bulk inserts. However, overly large batches increase latency, memory usage, and the scope of reprocessing on error.

| When tuning | Typical impact | What to monitor |
|---|---|---|
| Increase `batchSize` | Can improve throughput when downstream supports bulk ops | Wait latency for full batches, RAM, DB call duration |
| Decrease `receiveTimeout` | Small batches are delivered faster at low load | Average elements per batch, DB call frequency |
| Increase `prefetchCount` | Broker can supply more deliveries awaiting ack | Unacked count, fairness across consumers, memory |
| Increase `concurrentConsumers` | More consumers processing in parallel | DB pressure, ordering, connection/thread counts |
| Enable producer batching + consumer batching | Reduces publish cost in some scenarios | `List` size exceeding target, bytes per batch |

Latency and throughput must be measured under realistic workloads. If a batch has 100 items yet downstream still fires 100 single requests, gains may be small while retry complexity grows.

Metrics to collect: actual `batch.size`, batch collection and processing times, message throughput, unacked deliveries, queue depth, batch failures, retries/redeliveries, dead-letters, and downstream latency. Attach appropriate correlation/message IDs to trace single-element failures; avoid logging sensitive payload contents.

Ordering note: multiple consumers can receive and finish different batches out of publish order. If business logic strictly requires per-key ordering, design a dedicated partitioning/routing and concurrency strategy; `batchListener` does not guarantee global ordering.

## 9. Testing Against a Real RabbitMQ Broker

Writing a unit test that invokes `handle(List<String>)` directly only tests the loop logic. It **does not verify** container aggregation, timeouts, prefetch, ack/requeue, or de-batching behavior.

| Case | Outcome to verify |
|---|---|
| Send multiple separate messages consecutively | Listener receives a `List`, not individual Strings |
| Send fewer than `batchSize` then stop | After wait timeout, listener still receives a batch smaller than target |
| Combine producer-side batching and consumer batching | `List` size can exceed `batchSize`, and contents remain accurate |
| Choose `List<Message>` | Can read AMQP headers and body for each element |
| Choose `List<AuditEvent>` | JSON converter produces typed DTOs; invalid content types are caught |
| Error on a mid-batch element | Observe ack/requeue/redelivery; already-processed elements are not duplicated |
| Configured DLQ | Messages exceeding retry policy are routed to error handling |
| Increase consumer count | Do not assume a single shared batch aggregates across all consumers |

Run each listener style individually on the test queue, or swap the method when comparing signatures. If multiple methods listen to the same queue simultaneously, RabbitMQ treats them as **competing consumers** rather than delivering the same messages to every method.

## 10. Configuration Selection Guide

- Want the consumer to aggregate received RabbitMQ messages: use **`SimpleRabbitListenerContainerFactory` with `consumerBatchEnabled(true)`**; tune `batchSize`, `receiveTimeout`, and `prefetchCount` to actual load.
- Want the listener to handle producer-packed batches without necessarily aggregating independent deliveries: configure **`batchListener(true)`** according to the corresponding batch model.
- Need raw bytes and AMQP metadata: choose **`List<org.springframework.amqp.core.Message>`**.
- Need each payload paired with Spring Messaging headers: choose **`List<org.springframework.messaging.Message<?>>`**.
- Want to focus on business logic: choose **`List<String>` or `List<DTO>`** and manage the `MessageConverter`.

### Self-Check Questions

1. Why does enabling `batchListener` not necessarily make the container aggregate separately published messages?
2. When `consumerBatchEnabled` is enabled, do you still need to call `setBatchListener(true)`?
3. How does `List<org.springframework.amqp.core.Message>` differ from `List<org.springframework.messaging.Message<?>>`?
4. Why does `batchSize = 5` not guarantee the listener always receives exactly 5 elements?
5. If processing the third element fails after writing the first two, what must be designed to avoid duplicate data on redelivery?

**Takeaway:** `consumerBatchEnabled` determines **whether the container proactively aggregates deliveries into batches**; `batchListener` determines **whether the listener follows the batch method contract**. The `List<...>` type determines access to payloads and headers. Reliable batch processing requires designing converters, prefetch, delivery acknowledgments, retries, dead-lettering, and idempotency together.

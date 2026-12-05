# BatchingRabbitTemplate and BatchingStrategy

## 1. Why send messages in batches?

In an application using **Spring AMQP** and **RabbitMQ**, the familiar sending approach is to call `RabbitTemplate.convertAndSend(...)` for each message. Each call can produce a separate AMQP message for the broker to route via an **exchange**, **binding**, and **queue**, after which one or more `@RabbitListener`s process it on the receiving side.

For streams with many small records such as audit logs, device telemetry, statistical events, or metric updates, sending individual messages can generate many publish operations and increase processing overhead across connections, the broker, and consumers. **BatchingRabbitTemplate** helps group multiple small *logical messages* into one *physical AMQP message* to send together. This approach generally improves transport efficiency in exchange for some latency and batch-level error handling requirements.

Example: a system collects 1,000 temperature readings per second. If each record is only a few dozen bytes long, sending many small messages can increase overhead. We can group up to 50 records or wait up to 200 ms before sending a batch to the processing queue.

**Lesson Objectives:**

- Understand what **BatchingRabbitTemplate** does and how **BatchingStrategy** decides when to form a batch.
- Declare producer batching, exchange, queue, binding, and `@RabbitListener` in Spring AMQP.
- Distinguish **producer-side batching**, **de-batching**, and **consumer-side batching**.
- Design batch size, buffer limit, timeout, delivery confirmation, retries, dead-lettering, and system observability for reliable asynchronous processing.

> BatchingRabbitTemplate is Spring AMQP's **publish-time message grouping** mechanism. It is not Spring Batch, does not create distributed transactions, and does not guarantee that all records in a batch will be processed successfully by business logic.

## 2. Three Concepts You Must Distinguish

| Concept | Where it happens | What occurs |
| --- | --- | --- |
| **Producer batching** | Sending application, via `BatchingRabbitTemplate` | Combines multiple logical messages into one physical AMQP message before publishing. |
| **De-batching** | Receiving listener container | Splits a batch-formatted AMQP message into logical messages for the listener to process. |
| **Consumer batching** | Receiving listener container | Groups multiple messages received from the broker into a single listener invocation; does not require the producer to use `BatchingRabbitTemplate`. |

A physical message containing a batch may hold multiple logical payloads, but **the broker routes, queues, and acknowledges at the physical message level**. A consumer may see individual elements after de-batching, yet that does not turn each element into an independent message inside a RabbitMQ queue.

### Illustrative Flow

~~~text
Spring AMQP Producer
  send(E1) -----------┐
  send(E2) -----------┼--> BatchingRabbitTemplate
  send(E3) -----------┘          |
                                | SimpleBatchingStrategy
                                | batchSize / bufferLimit / timeout
                                v
                         Physical AMQP message
                           [E1 | E2 | E3]
                                |
                                v
                       exchange -- binding
                                |
                                v
                             queue
                                |
                   listener container de-batch
                                |
                 +--------------+--------------+
                 v              v              v
                E1             E2             E3
                                |
                      @RabbitListener processes
~~~

With `SimpleBatchingStrategy`, the physical message body consists of payloads concatenated in a format with a **4-byte length prefix** for each payload. Spring AMQP uses the batch format information to split them on the receiving side. Non-Spring AMQP consumers wanting to read this format must implement a compatible decoder themselves; do not assume the body is a JSON array or a comma-separated string.

## 3. BatchingStrategy: When Is a Batch Sent?

**BatchingStrategy** is the interface that defines how messages are grouped and decides when a batch is ready to be emitted. The commonly used built-in strategy is **SimpleBatchingStrategy**:

~~~java
import org.springframework.amqp.rabbit.batch.BatchingStrategy;
import org.springframework.amqp.rabbit.batch.SimpleBatchingStrategy;

BatchingStrategy batchingStrategy =
        new SimpleBatchingStrategy(
                50,       // batchSize: up to 50 logical messages per batch
                128_000,  // bufferLimit: buffer threshold in bytes
                200       // timeout: wait time in milliseconds
        );
~~~

These parameters are not three conditions that must be met simultaneously. When the batch reaches a threshold or hits the time limit, the strategy can complete the batch and the template publishes it.

| Parameter | Meaning | Impact if set too high |
| --- | --- | --- |
| `batchSize` | Maximum number of logical messages to pack into a batch. | Large batches increase latency and the blast radius when handling batch errors. |
| `bufferLimit` | Buffer limit in bytes to avoid accumulating too much data. | Increases memory used to hold unsent messages. |
| `timeout` | Maximum time to wait for a batch when count/size thresholds are not yet met. | Low-traffic messages sit buffered for a long time before being emitted. |

**Example with batchSize = 4 and timeout = 1,000 ms:**

~~~text
10:00:00.000   send(E1)   buffer: [E1]
10:00:00.100   send(E2)   buffer: [E1, E2]
10:00:00.200   send(E3)   buffer: [E1, E2, E3]
10:00:00.300   send(E4)   reached batchSize -> publish [E1, E2, E3, E4]

10:00:05.000   send(E5)   buffer: [E5]
10:00:06.xxx              timeout reached -> publish [E5]
~~~

Actual timing depends on `TaskScheduler`, system load, and the network. **Timeout is not an exact delivery SLA**. A message might not yet be published when the producer's `send(...)` method returns.

**Routing note:** one physical AMQP message only has **one exchange, one routing key, and one outer envelope property set**. Do not use batching to mix messages requiring routing to different destinations in the same batch. Configure the publisher for a consistent routing stream; if the application needs multiple exchanges/routing keys, separate templates or route appropriately and verify batch-creation behavior for your version.

## 4. Configuring BatchingRabbitTemplate in Spring Boot

### 4.1. Dependencies and Infrastructure

With Maven, add Spring AMQP via the starter:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

The application needs to connect to RabbitMQ via `spring.rabbitmq.*` per environment. The example uses direct exchange `telemetry.events.x`, routing key `telemetry.reading`, and queue `telemetry.reading.q`.

### 4.2. Exchange, Queue, and Binding

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.ExchangeBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TelemetryTopology {
    public static final String EXCHANGE = "telemetry.events.x";
    public static final String QUEUE = "telemetry.reading.q";
    public static final String ROUTING_KEY = "telemetry.reading";

    @Bean
    DirectExchange telemetryExchange() {
        return ExchangeBuilder.directExchange(EXCHANGE)
                .durable(true)
                .build();
    }

    @Bean
    Queue telemetryQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding telemetryBinding(Queue telemetryQueue,
                             DirectExchange telemetryExchange) {
        return BindingBuilder.bind(telemetryQueue)
                .to(telemetryExchange)
                .with(ROUTING_KEY);
    }
}
~~~

Routing from the exchange to the queue does not change because of batching. RabbitMQ sees **one physical message per batch**; Spring AMQP handles the message body structure inside the application.

### 4.3. Creating BatchingStrategy, Scheduler, and Template

~~~java
import org.springframework.amqp.rabbit.batch.BatchingStrategy;
import org.springframework.amqp.rabbit.batch.SimpleBatchingStrategy;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.BatchingRabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.beans.factory.annotation.Qualifier;

@Configuration
public class TelemetryBatchingConfig {

    @Bean("amqpBatchScheduler")
    ThreadPoolTaskScheduler amqpBatchScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(1);
        scheduler.setThreadNamePrefix("amqp-batch-");
        return scheduler;
    }

    @Bean("telemetryBatchingTemplate")
    BatchingRabbitTemplate telemetryBatchingTemplate(
            ConnectionFactory connectionFactory,
            @Qualifier("amqpBatchScheduler") TaskScheduler scheduler) {

        BatchingStrategy strategy =
                new SimpleBatchingStrategy(
                        50,       // 50 logical payloads
                        128_000,  // total size threshold
                        200       // up to 200 ms waiting for batch
                );

        return new BatchingRabbitTemplate(
                connectionFactory, strategy, scheduler);
    }
}
~~~

`ThreadPoolTaskScheduler` triggers batch emission when the wait period expires, even when the message count is below `batchSize`. When managed as a Spring bean, the scheduler has a Spring-managed lifecycle.

`BatchingRabbitTemplate` **extends `RabbitTemplate`**, but its purpose is batch sending. If the application also uses a regular `RabbitTemplate` to publish critical messages requiring immediate sending behavior, inject the right bean with `@Qualifier` to avoid accidentally going through the buffer. Spring Boot may adjust `RabbitTemplate` auto-configuration when the application defines its own bean of the same type; check your application's dependency injection.

> This example uses Spring AMQP batching APIs. Some APIs and lifecycle options may change between version lines. Use compatible Spring Boot/Spring AMQP versions and test against a real broker before taking a configuration to production.

## 5. Sending Data with BatchingRabbitTemplate

The publisher simply calls the familiar send methods. The difference lies in the bean the publisher uses.

~~~java
import org.springframework.amqp.rabbit.core.BatchingRabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class TelemetryPublisher {
    private final BatchingRabbitTemplate template;

    public TelemetryPublisher(
            @Qualifier("telemetryBatchingTemplate")
            BatchingRabbitTemplate template) {
        this.template = template;
    }

    public void publishReading(String deviceId, int temperature) {
        // String payload to use the default MessageConverter.
        // Production should have an explicit schema/version and event identifier.
        String payload = deviceId + "," + temperature;

        template.convertAndSend(
                TelemetryTopology.EXCHANGE,
                TelemetryTopology.ROUTING_KEY,
                payload
        );
    }
}
~~~

Test call:

~~~java
for (int i = 0; i < 120; i++) {
    telemetryPublisher.publishReading("sensor-A", 25 + (i % 3));
}
~~~

Assuming small messages and no intervening scheduler flushes, a 50-message threshold can produce two full batches of 50 and one remaining batch of 20 sent when the timeout expires. **This is only an illustration of batch splitting**: the actual number of physical messages also depends on body size, publish timing, scheduler, and publisher state. Never assert that there will always be exactly three physical messages in every run.

Returning from `publishReading()` **does not prove the message has reached RabbitMQ**: it may have only been added to the producer's buffer. This is an important operational distinction compared to treating `convertAndSend()` as an immediate completed send.

### Payload Format Stability

The `deviceId,temperature` payload is easy to understand but insufficient for production because a device ID may contain the delimiter, and there is no deduplication identifier. In a real system, JSON can be used with fields such as:

~~~json
{
  "eventId": "evt-001",
  "schemaVersion": 1,
  "deviceId": "sensor-A",
  "temperature": 26,
  "recordedAt": "2026-11-26T03:00:00Z"
}
~~~

In that case, configure a compatible JSON message converter on **both producer and consumer**. Ensure each logical message contains its own **eventId**: the batch's outer AMQP properties do not necessarily preserve every piece of metadata as when each message is published independently.

## 6. Consumer Receiving De-batched Messages

### 6.1. Listener processing each logical message

With a Spring AMQP listener container that has **de-batching** enabled (the commonly used default configuration), it receives an AMQP message with batch metadata, splits the elements, and invokes the listener with each logical message. The listener keeps its normal signature:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class TelemetryListener {

    @RabbitListener(queues = TelemetryTopology.QUEUE)
    public void handle(String reading) {
        // Example: "sensor-A,26"
        // Real business logic should parse safely, validate schema,
        // and record eventId to avoid duplicate processing.
        System.out.println("Received: " + reading);
    }
}
~~~

If a physical batch has 50 elements, the listener can be invoked 50 times; the broker still only delivers **one physical delivery** for that batch. The container must manage de-batching and the corresponding ACK for the physical delivery.

### 6.2. Receiving a List in a single listener invocation

If the problem suits processing multiple records together on the consumer side, configure a **batch listener**. An example using `SimpleRabbitListenerContainerFactory`:

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TelemetryConsumerConfig {
    @Bean("telemetryBatchListenerFactory")
    SimpleRabbitListenerContainerFactory telemetryBatchListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setBatchListener(true);
        factory.setDeBatchingEnabled(true);
        return factory;
    }
}
~~~

And the listener:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.List;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class TelemetryBatchListener {
    @RabbitListener(
            queues = TelemetryTopology.QUEUE,
            containerFactory = "telemetryBatchListenerFactory"
    )
    public void handleBatch(List<Message> messages) {
        for (Message message : messages) {
            String reading = new String(
                    message.getBody(), StandardCharsets.UTF_8);
            System.out.println("Received in batch: " + reading);
        }
    }
}
~~~

**Deploy only one of the two listeners** for the same queue in your test; if both listeners are active, they will compete for deliveries and yield inconsistent observations. `setBatchListener(true)` changes how the listener is invoked, while `setDeBatchingEnabled(true)` ensures the container recognizes/splits producer-batched messages. General consumer batching mode can further aggregate multiple independent deliveries depending on configuration; do not confuse the number of elements in the List with the number of physical deliveries.

In production environments, standardize the listener style, converter, prefetch, ACK mode, and retry mechanism. If you only need to process each event independently, the simple listener in section 6.1 usually isolates errors more easily.

## 7. Delivery Acknowledgment, Single-Element Failure, and Dead-Letter

Batching brings efficiency but introduces a constraint: **RabbitMQ ACKs/NACKs at the physical AMQP delivery level**. For example, a batch contains E1–E5, the consumer wrote E1–E3 to the database, and processing E4 fails:

~~~text
Physical AMQP message: [ E1, E2, E3, E4, E5 ]
                                 ^
                                 | E4 fails after E1-E3 were written to DB

NACK/requeue physical delivery
            |
            v
Batch may be redelivered -> E1, E2, E3 risk being reprocessed
~~~

There is no broker-level ACK specifically for E1 followed by a NACK specifically for E4 within the same physical message. Having the listener container invoke callbacks per element does not create per-element acknowledgment capability at the broker either. Depending on listener type, ACK mode, and batch error handling, retry/redelivery outcomes can affect the entire batch.

Therefore:

1. **Per-element idempotency:** use `eventId` or a stable business key to avoid duplicate writes when a batch is redelivered.
2. **Bounded retries:** for transient errors, use appropriate retry/backoff; avoid infinite requeuing of the same failing batch.
3. **DLQ and error handling:** configure a dead-letter exchange/queue to analyze failed deliveries; understand that the broker may dead-letter the **physical batch message**, not just element E4.
4. **Partial failure policy:** if business requirements demand saving E1–E3 successfully and isolating E4, manage per-element state and business-level replay/recovery mechanisms yourself rather than relying solely on NACK.
5. **Business transactions:** database writes and RabbitMQ ACKs are usually not in the same atomic transaction. Design duplicate-safe processing, outbox/inbox, or task state tracking if high reliability is required.

For critical messages requiring independent error isolation per event, consider **not packing multiple events into one physical delivery**, or move to batch processing that persists separate state per event.

### Publisher Confirms and Returns

Publisher confirms/returns are mechanisms for tracking whether the broker received and routed a **physical publish**. With `BatchingRabbitTemplate`, the actual publish time may happen after the `send()` call, and a single batch can contain multiple logical messages. Therefore:

- Do not treat `convertAndSend()` returning as a confirmation for each event.
- A confirmation for a batch publish does not prove each event has been processed by business logic.
- Standard template callback/correlation APIs do not necessarily map one-to-one to each logical message when batching. Verify confirms/returns support and failure behavior for the **exact Spring AMQP version** you deploy; do not attach a callback and assume you get a separate confirmation per element.

For business events that must not be lost, persist events durably before sending (e.g., **transactional outbox**) and delete/mark them as published in a retryable workflow; do not treat the Batch template's RAM buffer as durable storage.

## 8. Producer-Side Buffer and Application Lifecycle

**An often-overlooked risk:** messages sitting in `BatchingRabbitTemplate`'s buffer **have not reached the broker yet**. If the process stops abruptly, loses power, or is killed before the batch is published, messages still in RAM can be lost.

Design the lifecycle explicitly:

- Avoid overly long timeouts for important data; when traffic is low, the timeout must be short enough for batches to be sent promptly.
- During a graceful shutdown, ensure the event-emitting flow stops accepting new data, waits for remaining batches to flush using the appropriate mechanism for your library version, and only then closes connections. Do not assume JVM exit automatically flushes all buffers.
- Measure both the number of events **queued into the buffer** and the number of batches actually **published**, rather than conflating the two metrics.
- If data loss on producer crash cannot be tolerated, use a durable pre-send storage mechanism such as an outbox, durable log, or state table.

**Batching does not create transactions across logical messages.** With buffered publishing, the physical send boundary may differ from when a calling service starts/commits its transaction. If the application uses RabbitMQ transactions or needs database–message transaction synchronization, test the specific interaction and choose a suitable guarantee architecture; do not assume `convertAndSend()` calls become a single transaction.

## 9. Choosing batchSize, bufferLimit, and timeout

There is no single optimal configuration for every stream. Three goals often conflict:

- **High throughput:** larger batches can reduce per-event overhead.
- **Low latency:** smaller batches and shorter timeouts get events into the queue sooner.
- **Fault recovery:** smaller batches limit how many events must be reprocessed when a delivery fails.

Reference examples to **start benchmarking**, not mandatory numbers:

| Traffic pattern | batchSize | bufferLimit | timeout | What to measure |
| --- | ---: | ---: | ---: | --- |
| Small events, high throughput | 50 | 128 KB | 200 ms | Messages/s, batch size, broker CPU, wait time. |
| Small events, bursty traffic | 20 | 64 KB | 100 ms | Ratio of very small batches, P95/P99 latency. |
| Immediate business response needed | 1 or regular RabbitTemplate | Depends on payload | No batch wait | End-to-end latency and reliability. |

With `batchSize = 50`, if there are only 2 events per second and a 200 ms timeout, most batches will be sent due to **timeout** rather than reaching 50 elements. Conversely, with thousands of events per second, batches usually fill up before timeout. Widely varying element sizes also make `bufferLimit` a more important threshold.

A basic benchmarking method:

1. Set load levels and payload sizes close to production.
2. Run a baseline using a regular `RabbitTemplate`.
3. Run each batching configuration sequentially with the same exchange, queue, and consumer count.
4. Measure **actual received throughput**, latency from event creation to processing, P95/P99, physical message count, logical event count, producer RAM, and broker load.
5. Repeat under slow consumers, network interruptions, broker restarts, and publisher shutdowns to test reliability boundaries.

Do not look solely at queue depth: some events may be **waiting in the producer buffer** and thus not yet visible in RabbitMQ's queue.

## 10. Observability and Troubleshooting

| Symptom | Possible cause | Investigation steps |
| --- | --- | --- |
| Listener does not see messages even though producer called send | `batchSize`/`bufferLimit` not reached, timeout not expired; batch still buffered. | Wait past timeout, check scheduler, measure actual physical publish timestamps. |
| Consumer sees unreadable or malformed data | Not de-batched, incompatible converter, consumer unaware of `lengthHeader4` format. | Check container, batch headers, raw payload, and decoding strategy. |
| Queue has very few messages but listener processes many events | Multiple logical events packed inside one physical message. | Measure delivery count and logical event count separately. |
| One failing event causes many events to be reprocessed | They share one physical delivery; entire batch is NACKed/requeued. | Add idempotency, retry/DLQ policy, and partial failure handling. |
| Latency rises when message volume is low | High timeout, batches rarely fill up. | Lower timeout or use a regular RabbitTemplate. |
| Events lost on producer crash | Batch still in RAM, unpublished. | Design outbox or durable persistence before publishing. |
| `RabbitTemplate` bean behaves unexpectedly | `BatchingRabbitTemplate` extends `RabbitTemplate`, causing injection/autoconfiguration ambiguity. | Use `@Qualifier`, separate publishers by responsibility. |
| Memory grows under high load | Producer generates too many pending events without upstream throttling; slow consumer/broker. | Control send rate, batch size, backpressure, and connection health. |

At minimum, have metrics for **logical event created**, **logical event buffered**, **physical batch published**, **batch size distribution**, **publish error**, **consumer processing success/failure**, **redelivery**, **DLQ count**, and **end-to-end latency**. Attach a trace or `eventId` from event creation through processing to investigate losses/duplicates without relying solely on AMQP delivery tags.

## 11. Complete Hands-On Exercise

**Scenario:** Each sensor sends temperature readings. The application needs to group records before publishing to reduce overhead, then split batches and store each record safely.

**Requirements:**

1. Start RabbitMQ and configure `spring-boot-starter-amqp`. Create the direct exchange, durable queue, and binding as in section 4.
2. Declare `BatchingRabbitTemplate` with `SimpleBatchingStrategy(10, 16_384, 1_000)` and `ThreadPoolTaskScheduler`.
3. Send 7 String messages, wait more than 1 second, and verify the listener receives all 7 records. Log creation and receipt timestamps to observe the timeout effect.
4. Send 25 small messages consecutively. Observe total logical events received, physical batch count, and the conditions that triggered batch flushes.
5. Enable the regular listener to process element by element; then **disable this listener** and try the listener receiving `List<Message>` with `batchListener = true`.
6. Add an `eventId` to each record, simulate an exception on the 4th record, and observe retry/redelivery with appropriate retry/ACK configuration. Ensure previously saved events are not duplicated.
7. Abruptly stop the producer right after sending just 1 message with a long timeout. Explain why the event may not appear on the broker and propose an outbox if zero loss must be guaranteed.

**Thought check:** The producer called `convertAndSend()` 8 times successfully with `batchSize = 10` and `timeout = 5 seconds`. The broker currently shows 0 new messages in the queue. Is this necessarily a RabbitMQ bug?

**Answer:** No. The eight logical messages may still be sitting in the template's buffer. Only when the timeout expires (or another threshold forces the batch to flush) will a physical AMQP message travel to the exchange and queue. A send method returning does not mean the broker has received 8 messages.

**Second check:** The consumer successfully processed the first 9 elements of a 10-element batch and failed on the last element. Can it send a NACK only for the last element?

**Answer:** Not via the broker's ACK/NACK mechanism for a physical batch: RabbitMQ sees a single delivery. Handling per-record failures independently requires idempotency and application-level state persistence/replay, or reducing batching so events become separate deliveries.

## 12. Summary

**BatchingRabbitTemplate** reduces physical publish count by grouping multiple logical messages; a **BatchingStrategy** such as **SimpleBatchingStrategy** decides when to form a batch based on element count, buffer size, and timeout. On the receiving side, you can **de-batch** into a per-message listener or use a **batch listener** to receive a list. To use this effectively in Spring AMQP, design **exchange–queue–binding** together with latency bounds, producer buffer management, distinguishing physical confirmation from business success, and ensuring **idempotency**, **retries**, **DLQ**, and system observability.

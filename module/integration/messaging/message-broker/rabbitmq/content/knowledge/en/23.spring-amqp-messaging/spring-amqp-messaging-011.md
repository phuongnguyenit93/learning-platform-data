# Batch Receiving and Distinguishing Producer-Created vs. Consumer-Created Batches

> **Chapter:** Messaging with Spring AMQP  
> **Scope:** RabbitMQ over AMQP 0-9-1, Spring AMQP/Spring Boot, `@RabbitListener`, and `BatchingRabbitTemplate`.

## 1. Why Are There Two Types of Batches?

An order-processing service receives thousands of events per second. Persisting each event individually to a data store incurs high transaction and I/O overhead, so we want to group events for batch writes. However, the word "batch" can refer to **two operations on opposite sides of RabbitMQ**:

1. **Producer-created batch:** the sender packs multiple logical messages into **a single physical AMQP message** before publishing to RabbitMQ.
2. **Consumer-created batch:** the sender publishes **separate physical AMQP messages**; the listener container collects multiple deliveries and invokes a method accepting `List<...>` once.

Both can result in a `@RabbitListener` call receiving a `List`, yet broker behavior, error handling, and data durability differ significantly.

After this lesson, you can:

- Accurately distinguish producer-created batches, consumer-collected batches, and batching used solely for ack/transaction grouping.
- Configure `BatchingRabbitTemplate`, `SimpleBatchingStrategy`, `SimpleRabbitListenerContainerFactory`, `batchListener`, `consumerBatchEnabled`, and `batchSize`.
- Write listeners accepting `List<String>`, `List<Message>`, or `List<org.springframework.messaging.Message<T>>`.
- Predict partial batches, oversized lists, timeouts, retries, redeliveries, and `prefetch` interactions.
- Select error-handling and idempotency strategies for batch operations.

## 2. Physical Messages vs. Logical Messages

A **logical message** is a business event, such as `OrderCreated(orderId)`. A **physical message** is a delivery placed into a RabbitMQ queue and transmitted to a consumer over AMQP. The two concepts coincide only when each event is published as its own separate AMQP message.

| Criterion | Producer-Created Batch | Consumer-Created Batch |
| --- | --- | --- |
| Who aggregates? | `BatchingRabbitTemplate` on the publisher | `SimpleMessageListenerContainer` on the consumer |
| AMQP messages on broker | Typically **1** physical message holding **N** logical payloads | **N** independent physical messages |
| Does queue see individual records? | No; queue stores the packed payload | Yes; each record is its own message |
| How the list is reconstructed | Spring reads `springBatchFormat` metadata and splits body | Container collects multiple deliveries into a `List` |
| Key config components | `SimpleBatchingStrategy`, `BatchingRabbitTemplate` | `consumerBatchEnabled`, `batchSize`, `receiveTimeout` |
| When one record fails | Broker sees only the physical message carrying the whole batch | Can design per-delivery settlement; batch callbacks require care |
| Best suited for | Cutting publish calls when sender and receiver share the batch format | Optimizing batch DB/API writes while keeping messages independent in the queue |

```mermaid
flowchart TB
    subgraph P["Producer-created batch"]
      P1["Event A"] --> PB["BatchingRabbitTemplate"]
      P2["Event B"] --> PB
      P3["Event C"] --> PB
      PB -->|"1 AMQP message with 3 parts"| PQ["RabbitMQ queue"]
      PQ --> PD["Debatching"]
      PD --> PL["List: A, B, C"]
    end
    subgraph C["Consumer-created batch"]
      C1["AMQP message A"] --> CQ["RabbitMQ queue"]
      C2["AMQP message B"] --> CQ
      C3["AMQP message C"] --> CQ
      CQ -->|"3 deliveries"| CC["Consumer container"]
      CC --> CL["List: A, B, C"]
    end
```

**Takeaway:** `List<T>` in a listener signature describes how the application **receives** data; it is not enough to conclude messages were published to the broker in batches.

## 3. Setup: Two Queues for Independent Testing

This lesson demonstrates with `RabbitTemplate`, `BatchingRabbitTemplate`, and `@RabbitListener` in a Spring Boot app configured for **RabbitMQ AMQP 0-9-1**. Use `spring-boot-starter-amqp` for Spring Boot 3.x and 4.0/4.1; for Boot 4.2+, check `spring-boot-starter-rabbitmq` per version documentation.

Run a local RabbitMQ and configure the connection as usual. The code below focuses purely on batching, using string payloads to avoid JSON converter dependencies.

Declare a direct exchange with two queues so listeners do not compete on the same queue:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class BatchTopology {
    public static final String EXCHANGE = "demo.batch.events";
    public static final String PRODUCER_QUEUE = "demo.batch.producer";
    public static final String CONSUMER_QUEUE = "demo.batch.consumer";
    public static final String PRODUCER_KEY = "producer.batched";
    public static final String CONSUMER_KEY = "consumer.discrete";

    @Bean
    DirectExchange demoBatchExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue producerBatchQueue() {
        return QueueBuilder.durable(PRODUCER_QUEUE).build();
    }

    @Bean
    Queue consumerBatchQueue() {
        return QueueBuilder.durable(CONSUMER_QUEUE).build();
    }

    @Bean
    Binding producerBinding(
            @Qualifier("producerBatchQueue") Queue producerQueue,
            DirectExchange demoBatchExchange) {
        return BindingBuilder.bind(producerQueue)
                .to(demoBatchExchange).with(PRODUCER_KEY);
    }

    @Bean
    Binding consumerBinding(
            @Qualifier("consumerBatchQueue") Queue consumerQueue,
            DirectExchange demoBatchExchange) {
        return BindingBuilder.bind(consumerQueue)
                .to(demoBatchExchange).with(CONSUMER_KEY);
    }
}
```

Spring Boot normally creates `ConnectionFactory` and declares topology beans on the broker upon connecting. If topology is managed externally, ensure the exchanges/queues/bindings already exist before testing.

## 4. Case A — Producer Creates Batches Before Sending

### 4.1. How Does `BatchingRabbitTemplate` Work?

`BatchingRabbitTemplate` is a subclass of `RabbitTemplate`. On `send`/`convertAndSend`, it buffers messages under a `BatchingStrategy`. Once the batch reaches its size limit, exceeds the byte buffer limit, hits a timeout, or is explicitly flushed via `flush()`, the template publishes the combined payload to RabbitMQ.

`SimpleBatchingStrategy(batchSize, bufferLimit, timeout)` takes three thresholds:

| Parameter | Meaning |
| --- | --- |
| `batchSize` | Maximum logical messages expected to be packed into one send |
| `bufferLimit` | Byte cap preventing oversized combined payloads; can trigger early flush |
| `timeout` | Maximum wait before releasing a partially filled batch per strategy |
| `flush()` | Explicitly pushes buffered batches out to the broker |

`SimpleBatchingStrategy` uses the `lengthHeader4` format: the body packs fragments, each prefixed with a 4-byte binary length header. Metadata `springBatchFormat=lengthHeader4` tells receiving Spring AMQP to debatch the body. This is a **Spring AMQP batch format**, not native RabbitMQ understanding multiple logical messages inside one delivery.

This simple strategy groups messages sharing the **same exchange and routing key**; if sending across multiple routes, choose an appropriate model/template rather than assuming one batch mixes arbitrary destinations.

### 4.2. Configuring One Plain Template and One Batching Template

```java
import org.springframework.amqp.rabbit.batch.SimpleBatchingStrategy;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.BatchingRabbitTemplate;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Configuration(proxyBeanMethods = false)
public class BatchSenderConfig {
    @Bean
    ThreadPoolTaskScheduler batchTaskScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(1);
        scheduler.setThreadNamePrefix("rabbit-batch-");
        return scheduler;
    }

    @Bean("plainRabbitTemplate")
    RabbitTemplate plainRabbitTemplate(ConnectionFactory connectionFactory) {
        return new RabbitTemplate(connectionFactory);
    }

    @Bean("batchingRabbitTemplate")
    BatchingRabbitTemplate batchingRabbitTemplate(
            ConnectionFactory connectionFactory,
            ThreadPoolTaskScheduler batchTaskScheduler) {
        return new BatchingRabbitTemplate(
                connectionFactory,
                new SimpleBatchingStrategy(5, 64 * 1024, 1_000),
                batchTaskScheduler
        );
    }
}
```

Separate bean names allow comparing individual sends against batched sends cleanly. `batchSize=5`, `bufferLimit=64 KiB`, and `timeout=1000 ms` are practice values, not production defaults or recommendations. `ThreadPoolTaskScheduler` flushes incomplete batches when the timeout expires.

Publishing 5 logical events:

```java
import org.springframework.amqp.rabbit.core.BatchingRabbitTemplate;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class BatchDemoPublisher {
    private final RabbitTemplate plainTemplate;
    private final BatchingRabbitTemplate batchingTemplate;

    public BatchDemoPublisher(
            @Qualifier("plainRabbitTemplate") RabbitTemplate plainTemplate,
            @Qualifier("batchingRabbitTemplate") BatchingRabbitTemplate batchingTemplate) {
        this.plainTemplate = plainTemplate;
        this.batchingTemplate = batchingTemplate;
    }

    public void sendProducerBatch() {
        for (int i = 1; i <= 5; i++) {
            batchingTemplate.convertAndSend(
                    BatchTopology.EXCHANGE,
                    BatchTopology.PRODUCER_KEY,
                    "P-" + i
            );
        }
        // Flush any remaining buffered entries at the end of a send burst.
        batchingTemplate.flush();
    }

    public void sendFiveIndependentMessages() {
        for (int i = 1; i <= 5; i++) {
            plainTemplate.convertAndSend(
                    BatchTopology.EXCHANGE,
                    BatchTopology.CONSUMER_KEY,
                    "C-" + i
            );
        }
    }
}
```

In `sendProducerBatch()`, 5 `convertAndSend` calls typically produce **one physical AMQP message** containing 5 logical strings. If messages exceed the buffer limit or timeout/flush triggers early, multiple smaller batches are sent. `sendFiveIndependentMessages()` produces **5 distinct physical AMQP messages**.

**Critical risk:** messages sitting in producer RAM can be lost if the process crashes prior to publishing. Batching does not replace publisher confirms, durable queues, source persistence, or a transactional outbox. Publisher confirms acknowledge the **physical message** sent, not each logical fragment independently.

## 5. Receiving Producer-Created Batches

### 5.1. Receiving Fragment by Fragment Like a Regular Listener

By default, the container can automatically debatch messages carrying `springBatchFormat` and invoke the listener method **once per logical fragment**:

```java
@RabbitListener(queues = BatchTopology.PRODUCER_QUEUE)
public void onSinglePart(String payload) {
    System.out.println("Received part: " + payload);
}
```

With the 5-part example, the method is invoked 5 times even though the broker delivered one physical message. Do not run this listener concurrently on the same queue as the `List` listener below during tests, or they will compete for messages.

### 5.2. Receiving the Full List via `batchListener`

To invoke the method once with the entire producer-sent batch, configure a container factory with `batchListener` enabled while leaving `consumerBatchEnabled` **disabled**:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ProducerBatchReceiverConfig {
    @Bean("producerBatchListenerFactory")
    SimpleRabbitListenerContainerFactory producerBatchListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setBatchListener(true);
        // Do NOT setConsumerBatchEnabled(true) in this scenario.
        return factory;
    }
}
```

```java
import java.util.List;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ProducerBatchReceiver {
    @RabbitListener(
            queues = BatchTopology.PRODUCER_QUEUE,
            containerFactory = "producerBatchListenerFactory"
    )
    public void handleProducerBatch(List<String> payloads) {
        System.out.println("Producer batch: " + payloads);
    }
}
```

Expected output: `Producer batch: [P-1, P-2, P-3, P-4, P-5]`.

In this mode, the receiver/adapter builds the `List` by debatching the fragments inside the producer's physical message. It **does not wait to aggregate multiple separate physical messages**. When `batchListener=true` and `consumerBatchEnabled=false`, Spring delegates debatching to the listener adapter rather than invoking fragment by fragment.

If per-fragment properties are needed, declare `List<org.springframework.amqp.core.Message>` for raw bytes, or `List<org.springframework.messaging.Message<T>>` for converted payloads alongside headers.

## 6. Case B — Consumer Aggregates Discrete Messages

### 6.1. Flags That Must Be Enabled Properly

This is true "receive-side batching":

- `consumerBatchEnabled=true`: permits the container to collect multiple deliveries from the broker.
- `batchListener=true`: listener takes a `List` instead of individual messages; Spring AMQP 3.0+ enables batch listener mode automatically when `consumerBatchEnabled` is set, though setting it explicitly aids clarity.
- `deBatchingEnabled=true`: required when consumer batching is enabled so any producer-batched messages encountered are unpacked into logical fragments before populating the list.
- `batchSize=N`: threshold count of **physical messages** collected from the broker before dispatching a batch to the listener.
- `receiveTimeout` and (since Spring AMQP 3.1.2) `batchReceiveTimeout`: cap wait times for a single message or total collection window so low-traffic streams still get processed.

Use `SimpleRabbitListenerContainerFactory` and `SimpleMessageListenerContainer`. `DirectRabbitListenerContainerFactory` does not provide SMLC-style consumer-side batching; it can only debatch producer-created batches.

### 6.2. Configuring the Factory

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ConsumerBatchReceiverConfig {
    @Bean("consumerBatchListenerFactory")
    SimpleRabbitListenerContainerFactory consumerBatchListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setConsumerBatchEnabled(true);
        factory.setBatchListener(true);
        factory.setDeBatchingEnabled(true);
        factory.setBatchSize(4);
        factory.setReceiveTimeout(1_000L);
        factory.setBatchReceiveTimeout(1_500L); // Spring AMQP >= 3.1.2
        factory.setPrefetchCount(8);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false); // demo: avoid infinite requeue

        return factory;
    }
}
```

`batchReceiveTimeout` caps the **total collection time** for a batch; `receiveTimeout` governs waiting for the next individual receive. When only 2 messages arrive, the listener does not wait forever for 4; a partial batch is delivered once the wait condition expires. Raising `batchSize` improves batch I/O efficiency at the cost of higher latency for the earliest messages during sparse traffic.

Listener example:

```java
import java.util.List;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ConsumerBatchReceiver {
    @RabbitListener(
            queues = BatchTopology.CONSUMER_QUEUE,
            containerFactory = "consumerBatchListenerFactory"
    )
    public void persist(List<String> payloads) {
        System.out.printf("Consumer collected %d records: %s%n",
                payloads.size(), payloads);

        // Real app: persist batch to DB with idempotency controls.
        // Return normally so container settles ACKs under AUTO mode.
    }
}
```

Publishing 5 independent messages with `batchSize=4` may yield one callback of 4 items and one of 1 item; exact grouping depends on arrival timing, timeouts, concurrency, and traffic. Never treat callback batch boundaries as fixed business segments.

### 6.3. Using `application.yml` for Spring Boot Config

Depending on Boot version, you can enable consumer batching for the **default simple listener**:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        consumer-batch-enabled: true
        batch-size: 4
        receive-timeout: 1s
        prefetch: 8
```

`consumer-batch-enabled` and `batch-size` configure physical message collection; for a given listener method, still ensure its factory enables batch listening. When different listeners need distinct settings, dedicated factories as shown above are easier to reason about. `batchReceiveTimeout` can also be set on the factory directly; in Spring AMQP 4.2+, `batchSize`/`batchReceiveTimeout` can be overridden per `@RabbitListener`, though **overrides do not enable consumer batching by themselves**.

## 7. Why Can a List Exceed `batchSize`?

This is the easiest nuance to overlook when both producer and consumer batching are active.

Suppose the producer sends:

- Physical message M1 containing 5 logical events `A1...A5`.
- Physical message M2 containing 1 event `B1`.
- Physical message M3 containing 1 event `C1`.

The consumer configures `consumerBatchEnabled=true`, `batchSize=3`, `deBatchingEnabled=true`. The container collects **3 physical messages**, debatches them, and delivers **7 logical elements** in a single listener invocation.

```text
RabbitMQ queue:
  M1 = [A1,A2,A3,A4,A5]   (1 physical delivery)
  M2 = B1                (1 physical delivery)
  M3 = C1                (1 physical delivery)

Consumer batchSize = 3 physical messages
  -> receives M1, M2, M3
  -> debatches M1
  -> listener(List) = [A1,A2,A3,A4,A5,B1,C1]
  -> list.size() = 7 > batchSize (3)
```

**`batchSize` in consumer-side batching counts physical messages**, not a hard ceiling on `List.size()`. Therefore, you cannot rely on `batchSize` alone to guarantee a list uses less than a fixed amount of RAM. Account for producer payload limits and consumer memory headroom.

## 8. `batchSize` Does Not Always Mean "Listener Receives a Batch"

In `SimpleMessageListenerContainer`, `batchSize` also serves roles beyond collecting records into a `List`:

| Configuration | Behavior |
| --- | --- |
| `batchSize=10`, `consumerBatchEnabled=false`, listener takes `String` | Listener is still invoked **message by message**; `batchSize` governs ack frequency or messages per transaction |
| `batchListener=true`, `consumerBatchEnabled=false` | Receives `List` for **producer-created batches**; does not collect discrete deliveries |
| `consumerBatchEnabled=true`, `batchListener=true` | Collects physical deliveries from broker and delivers `List`; auto-debatches producer batches encountered |
| `prefetchCount=10` | Broker can pre-deliver up to ~10 unacked deliveries; does not imply callbacks carry 10 elements |

Under `AcknowledgeMode.AUTO`, the framework sends acknowledgements after the listener succeeds per container policy; this does not turn persisting the entire batch into an atomic transaction spanning RabbitMQ and the database. When `batchSize` exceeds `prefetchCount` on `SimpleMessageListenerContainer`, the framework may raise prefetch to prevent stalling before collecting a full batch.

A batch listener cannot be combined with multi-method `@RabbitListener` (`@RabbitHandler` overload dispatch) and does not support RPC-style direct replies matching one response per item in the batch.

## 9. Listener Signatures: Which List Type Should You Use?

```java
// 1) Only need business payloads, no message properties:
@RabbitListener(
        queues = BatchTopology.CONSUMER_QUEUE,
        containerFactory = "consumerBatchListenerFactory"
)
public void values(List<String> values) {
    // ...
}

// 2) Need raw byte payloads + Spring AMQP MessageProperties:
@RabbitListener(
        queues = BatchTopology.CONSUMER_QUEUE,
        containerFactory = "consumerBatchListenerFactory"
)
public void raw(List<org.springframework.amqp.core.Message> messages) {
    // Message#getBody(), getMessageProperties()
}

// 3) Converted payloads and Spring Messaging headers:
@RabbitListener(
        queues = BatchTopology.CONSUMER_QUEUE,
        containerFactory = "consumerBatchListenerFactory"
)
public void typed(
        List<org.springframework.messaging.Message<String>> messages) {
    // Message#getPayload(), getHeaders()
}
```

**Note:** These three methods show **three alternative signatures**; when testing, enable **only one listener per queue** to avoid competing distribution. If using a DTO `OrderEvent` instead of `String`, configure a JSON `MessageConverter` compatible with your Spring AMQP version and align schemas across producer and consumer.

When needing to detect the end of a **producer batch** while still processing fragment by fragment, Spring AMQP provides `AmqpHeaders.LAST_IN_BATCH` and `AmqpHeaders.BATCH_SIZE`. These describe logical fragments after debatching, not a new transaction boundary.

## 10. Acknowledgements, Mid-Batch Errors, and Redelivery

### 10.1. Producer Batch: Broker Sees Only One Delivery

A producer batch holding `A`, `B`, `C` travels as one physical AMQP message. If the listener processes `A` cleanly and fails on `B`, the container must handle failure at the **physical delivery level containing the entire batch**. RabbitMQ cannot `nack` `B` alone inside the packed payload. If requeued, the whole physical batch can redeliver—meaning `A` may run again.

When dead-lettered, the broker dead-letters the **entire packed physical message**; if you want individual failed logical records dead-lettered separately, the application must split, persist, and re-publish failing events under controlled logic.

### 10.2. Consumer Batch: Independent Deliveries, Single Callback

In consumer batching, RabbitMQ still tracks each physical delivery separately. However, if the `List`-accepting method throws an exception, the framework can apply ack/reject/requeue across **the batch's pending deliveries**; do not assume it detects which individual record failed to retry only that record.

If implementing "try batch insert, fall back to record-by-record," carefully design per-message settlement and avoid acking before durability is guaranteed. Under `AcknowledgeMode.MANUAL`, the listener must track delivery tags/channels accurately and settle deliveries explicitly; misusing `multiple=true` can acknowledge unprocessed deliveries. Never manually call `basicAck` inside an `AUTO`-mode listener.

Spring AMQP advises **caution when pairing retry interceptors with consumer-created batches**: after a batch failure, the framework cannot tell which element failed in order to recover individual messages. If business requirements demand per-event retries/DLQs, prefer per-message listeners or workflows tracking per-record status.

### 10.3. Ensuring Idempotency and Transactions

Suppose a listener receives `[evt-1, evt-2, evt-3]`, finishes `evt-1` and `evt-2`, and loses connectivity before acking. When RabbitMQ redelivers, already-completed events reappear.

A reliable approach assigns an immutable `eventId` to each event and records completion in the database via a unique constraint inside the same transaction as the business change:

```text
for each event in delivered batch:
    begin database transaction
      if eventId already processed: skip safely
      else:
        apply business change
        insert processed_event(eventId)
    commit

return success only after all required records are durable
```

This pseudocode illustrates the principle; real transaction boundaries may span the whole batch or commit per record. When isolating failing records, persist outcomes by `eventId` so redeliveries never duplicate side effects.

## 11. Performance and Load Limits

Batching lowers per-publish or per-DB-call overhead, trading off added wait latency, memory footprint, and error-handling complexity.

| Option | Increasing It Helps | Trade-Offs to Control |
| --- | --- | --- |
| Producer `batchSize` | Fewer publish calls | Wait to fill batch; more buffered data at risk on process crash |
| Producer `bufferLimit` | Larger packed batches | Higher memory use and larger AMQP message sizes |
| Producer `timeout` | Higher chance of filling batches | Higher publish latency for the first event |
| Consumer `batchSize` | Fewer processing/DB round-trips | Latency, unacked counts, `List` size |
| `batchReceiveTimeout` | Collects fuller batches at low traffic | Maximum collection delay |
| `prefetchCount` | Keeps enough deliveries ready | More unacked messages per consumer, higher memory |
| `concurrency` | More parallel execution | More connections/channels, resource contention, changed order |

Measure **logical throughput (msg/s)**, **p50/p95/p99 publish-to-process latency**, **queue depth**, **unacked count**, **batch-size distribution**, **retry/DLQ rates**, **CPU, RAM**, and DB commit time. Avoid comparing solely by message rates shown in RabbitMQ Management UI because producer batching makes **physical** counts lower than **logical** event counts.

For low latency, smaller batches and short timeouts are easier to bound. When strict per-event consistency and error isolation matter, prefer publishing discrete messages on the producer and batching on the consumer for DB writes, backed by idempotency and appropriate ack settings.

## 12. Three Hands-On Experiments to See the Difference

### Experiment A — Producer Sends One Physical Batch

1. Run the broker with Section 3 topology, `BatchSenderConfig`, and `ProducerBatchReceiver` using `producerBatchListenerFactory`.
2. Call `sendProducerBatch()` from a `CommandLineRunner`, test, or internal controller.
3. Observe the listener receiving a list of 5 elements: `[P-1, P-2, P-3, P-4, P-5]`.
4. Temporarily stop the listener, send another batch, and inspect **ready** count on the queue; once all 5 pack together, you typically see **1 physical message**.

Change `SimpleBatchingStrategy`'s `batchSize` to `10`, send only 3 items, and wait past the timeout; verify the partial batch flushes without reaching 10.

### Experiment B — Consumer Collects Discrete Messages

1. Run `ConsumerBatchReceiver` with `consumerBatchListenerFactory`, `batchSize=4`.
2. Call `sendFiveIndependentMessages()`.
3. Observe callbacks containing `C-...` groups. Group sizes may be 4 then 1, or smaller depending on timing.
4. Temporarily stop the listener, send 5 more messages, and inspect the queue; observe **5 separate physical messages**.

Send 1 message and wait past the collection timeout; verify the listener processes the partial batch rather than stalling for 4.

### Experiment C — Combining Both Mechanisms

In an isolated test environment, route one 5-fragment producer-created batch plus two individual messages into the **same queue** consumed by a factory with `consumerBatchEnabled=true`, `batchSize=3`. Once all 3 deliveries are collected, the logical element count reaches 7; print both `messages.size()` and physical delivery count to prove `batchSize` does not cap the logical list.

**Completion criteria:** learners can explain why 5 records may correspond to 1 or 5 messages in a queue, why `batchSize=3` can yield a 7-element `List`, and why a failure on one element in a producer batch cannot be individually `nack`ed by the broker.

## 13. Common Configuration Errors

| Symptom | Cause | What to Check |
| --- | --- | --- |
| Listener receives only one `String` at a time | Batch listener not enabled or using regular factory | Check `containerFactory` and `batchListener` |
| Set `batchSize=10` yet callback doesn't get `List` | `consumerBatchEnabled` is still `false` | Distinguish ack batching from consumer batching |
| Enabled `batchListener` yet discrete messages aren't collected | Only activates producer-batch adapter | Enable `consumerBatchEnabled=true` on simple factory |
| `List.size()` exceeds `batchSize` | Producer batch was debatched | Count physical deliveries vs. logical records |
| Listener invoked below `batchSize` | Timeout released a partial batch | Check `receiveTimeout`/`batchReceiveTimeout` |
| Duplicate DB writes | Requeue/redelivery after failure or lost ack | Use `eventId`, unique constraints, and idempotency |
| DLQ holds one huge payload instead of failed record | Producer batch is a single AMQP message | Split and recover failing logical records in application code |
| Throughput doesn't rise when increasing batch size | Bottleneck in DB, CPU, network, converter, or contention | Measure end-to-end metrics instead of counting callbacks |

## 14. Self-Check Questions

1. A producer publishes 20 events through `BatchingRabbitTemplate` with `batchSize=10`. Without hitting buffer limits or timeouts, how many physical messages does RabbitMQ receive?
2. Those same 20 events are published individually via `RabbitTemplate`; the consumer sets `batchSize=5`, `consumerBatchEnabled=true`. How many physical messages enter the queue, and how many times might the listener be invoked?
3. Does `batchListener=true` with `consumerBatchEnabled=false` aggregate 5 discrete messages into one callback? Why or why not?
4. Why doesn't an 8-fragment producer batch combined with consumer batch `batchSize=3` guarantee `List.size() <= 3`?
5. If the third fragment in a producer batch fails, can the broker dead-letter only that fragment without application-level splitting?
6. What safeguard prevents processed records from being written twice when a consumer batch retries?
7. When a system wants bulk-insert optimization yet needs per-event retries, which model should it prefer and what are the trade-offs?

## References

- [Spring AMQP — Sending Messages: Batching](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP — Batched Messages / Debatching](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/de-batching.html)
- [Spring AMQP — @RabbitListener with Batching](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/batch.html)
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Resilience, Retry with Batch Listeners](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)

# Distinguishing Producer-Created Batches from Consumer-Aggregated Deliveries

> **Chapter:** Batch Processing  
> **Technology:** Spring AMQP, RabbitMQ  
> **Focus:** Distinguishing between **packing multiple messages into a single message before publishing** and **aggregating multiple independent AMQP deliveries into a single listener invocation**.

## 1. Why are both called "batch" yet behave differently?

An order processing system needs to send thousands of `order-created` events per second to RabbitMQ. The consuming service wants to write multiple events to the database in batches to save transaction overhead. With **Spring AMQP**, both the sender using `RabbitTemplate` and the receiver using `@RabbitListener` support batch processing. However, a **producer-created batch** and a **consumer-created batch** have completely different boundaries.

Key point to remember right from the start:

- **Producer-created batch:** the sending application packs multiple payloads into **one physical AMQP message** before RabbitMQ receives it. The broker sees one message; Spring AMQP can split it back into logical elements upon consumption.
- **Consumer-created batch:** the producer publishes **each AMQP message separately**. RabbitMQ stores, routes, and delivers each message independently; the listener container on the receiving side aggregates multiple deliveries into **a single `List` passed to the listener**.

Both approaches can produce the same Java method signature in code: `List<Message>` or `List<String>`. **The listener parameter type does not tell you how many messages the broker actually received.** This distinction directly impacts publisher confirms, routing, TTL, dead-lettering, retries, acknowledgments, throughput calculations, and acceptable data loss levels.

### Learning Objectives

After this lesson, you will be able to explain the two "batch" layers on the producer and consumer sides; configure them with `BatchingRabbitTemplate`, `SimpleBatchingStrategy`, `SimpleRabbitListenerContainerFactory`, and `@RabbitListener`; identify differences in ack/requeue behavior; and decide which approach fits your business requirements to operate reliable asynchronous systems.

## 2. Two Flows Through RabbitMQ

### 2.1. Producer packs before publishing

Suppose the producer needs to send four events: `E1`, `E2`, `E3`, `E4`.

```text
Producer                                  RabbitMQ                 Consumer

E1 --+ 
E2 --+--> BatchingRabbitTemplate --> [ E1 | E2 | E3 | E4 ] --> Queue --> de-batch
E3 --+       buffer/pack             1 AMQP message       (1)        |
E4 --+                                                              +--> E1
                                                                    +--> E2
                                                                    +--> E3
                                                                    +--> E4
```

`BatchingRabbitTemplate` buffers messages in memory while waiting for the batch flush condition to be met. `SimpleBatchingStrategy` encodes each element with a **4-byte** binary length prefix before its body and marks the outer message with the property `springBatchFormat=lengthHeader4`. This is a **Spring AMQP-specific batch format**, not an automatic RabbitMQ message-packing feature.

When the batch is sent, RabbitMQ receives **one publish**, routes it through the exchange and binding to the queue, stores, and delivers **one AMQP message**. A listener container that understands `springBatchFormat` can split the content into E1–E4. Even though you may see four listener invocations after de-batching, the broker still processes **one original message**.

### 2.2. Consumer aggregates separate deliveries after receiving

```text
Producer                        RabbitMQ                    Consumer

E1 --> 1 AMQP publish ------> +------+                   +-------------------+
E2 --> 1 AMQP publish ------> |  E1  | -- delivery 1 --+  | listener container|
E3 --> 1 AMQP publish ------> |  E2  | -- delivery 2 --+->| aggregates List   |--> @RabbitListener
E4 --> 1 AMQP publish ------> |  E3  | -- delivery 3 --+  | [E1, E2, E3, E4] |    receives once
                              |  E4  | -- delivery 4 --+  +-------------------+
                              +------+ 
                              4 AMQP messages
```

The producer still uses a normal `RabbitTemplate`. The broker receives **four publishes** and can route and dead-letter them individually. On the consumer side, `SimpleMessageListenerContainer`, when `consumerBatchEnabled` is enabled, collects available deliveries and invokes the listener with a `List`. Aggregation happens **after RabbitMQ has delivered independent messages**.

Thus, the standard question to tell them apart is: **Did RabbitMQ receive one message containing multiple internal elements, or did it receive multiple separate messages?**

## 3. Key Comparison Table

| Criterion | Producer-created batch | Consumer-created batch |
| --- | --- | --- |
| Where the batch is formed | On the sender side, before publishing to the broker. | In the listener container, after receiving from the broker. |
| Physical message count for 4 logical elements | **1** AMQP message containing 4 elements. | **4** independent AMQP messages. |
| Spring AMQP tools | `BatchingRabbitTemplate` + `BatchingStrategy`, typically `SimpleBatchingStrategy`. | `SimpleRabbitListenerContainerFactory`/`SimpleMessageListenerContainer` with `consumerBatchEnabled=true`. |
| Broker's view | One combined body, one outer set of message properties. | Each message has its own body and properties. |
| Exchange/routing key | Elements in the same batch share a single publish destination; `SimpleBatchingStrategy` handles one exchange/routing key at a time. | Each message is routed separately before the consumer aggregates them. |
| TTL, priority, dead-letter | Applies to the **packed physical message**; does not automatically apply individually to each inner element. | The broker applies them **per message**. |
| Publisher confirm | Pertains to the publish of the **combined message**; not a separate confirm for each element. | Can track confirms for **each publish** if the producer is configured and assigns appropriate correlations. |
| Delivery tag / ack | De-batched elements originate from the **same delivery**; you cannot `basicAck` one element and `basicNack` another as two separate broker messages. | Deliveries have independent tags on the same channel; capable of individual ack handling depending on listener/ack mode design. |
| When the listener encounters an error | Rejecting one element of a producer batch can cause the **entire physical message** to be rejected/requeued. | The broker still has separate messages; however, the listener receives a `List` and AUTO/retry modes may handle errors at the batch level. |
| Queue depth metrics | Typically counts **1 message** for the entire physical batch. | Counts **4 messages** before the consumer receives them. |
| Cost / risk | Reduces publish count, but buffers before the broker; crashing before flush can lose unsent messages. | Preserves independence at the broker; increases publish/delivery overhead, but offers flexibility in routing and recovery. |

**Do not equate `batchSize` in the two cases:** `SimpleBatchingStrategy(batchSize=4, ...)` means the producer tries to send four elements in one publish; `consumerBatchEnabled=true` and `batchSize=4` means the container aggregates up to four **physical deliveries** to invoke the listener (except when receiving a producer-packed message that gets de-batched).

## 4. Shared Example: Exchange, Queue, and Binding

We create two independent processing paths for comparison. Both use a `DirectExchange`, but with different routing keys and queues, making it easy to observe the physical message counts:

```mermaid
flowchart LR
    A["BatchingRabbitTemplate"] -->|"key: packed"| X["demo.batch.exchange"]
    B["Normal RabbitTemplate"] -->|"key: separate"| X
    X -->|"packed"| PQ[("demo.batch.packed.queue")]
    X -->|"separate"| SQ[("demo.batch.separate.queue")]
    PQ --> P["@RabbitListener: auto de-batches producer batch"]
    SQ --> C["@RabbitListener: container aggregates deliveries"]
```

The Spring Boot application has the `spring-boot-starter-amqp` dependency and connects to RabbitMQ. The following Java configuration declares the exchange, queues, bindings, and both sending templates:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.batch.SimpleBatchingStrategy;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.BatchingRabbitTemplate;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Configuration
@EnableRabbit
public class BatchDemoConfig {
    public static final String EXCHANGE = "demo.batch.exchange";
    public static final String PACKED_QUEUE = "demo.batch.packed.queue";
    public static final String SEPARATE_QUEUE = "demo.batch.separate.queue";

    @Bean
    DirectExchange batchExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    Queue packedQueue() {
        return QueueBuilder.durable(PACKED_QUEUE).build();
    }

    @Bean
    Queue separateQueue() {
        return QueueBuilder.durable(SEPARATE_QUEUE).build();
    }

    @Bean
    Binding packedBinding() {
        return BindingBuilder.bind(packedQueue())
                .to(batchExchange()).with("packed");
    }

    @Bean
    Binding separateBinding() {
        return BindingBuilder.bind(separateQueue())
                .to(batchExchange()).with("separate");
    }

    @Bean("producerBatchScheduler")
    TaskScheduler producerBatchScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(1);
        scheduler.setThreadNamePrefix("amqp-batch-flush-");
        return scheduler;
    }

    @Bean("packedTemplate")
    BatchingRabbitTemplate packedTemplate(
            ConnectionFactory connectionFactory,
            @Qualifier("producerBatchScheduler") TaskScheduler scheduler) {
        // Up to 4 elements; 64 KiB; flush the remainder after 2 seconds.
        SimpleBatchingStrategy strategy =
                new SimpleBatchingStrategy(4, 64 * 1024, 2_000L);
        return new BatchingRabbitTemplate(connectionFactory, strategy, scheduler);
    }

    @Bean("separateTemplate")
    RabbitTemplate separateTemplate(ConnectionFactory connectionFactory) {
        return new RabbitTemplate(connectionFactory);
    }

    @Bean("consumerBatchFactory")
    SimpleRabbitListenerContainerFactory consumerBatchFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setBatchListener(true);
        factory.setConsumerBatchEnabled(true);
        factory.setBatchSize(4);
        factory.setReceiveTimeout(1_500L);
        return factory;
    }
}
```

We name the two `RabbitTemplate` beans and inject them with `@Qualifier` in the example so that the batching template is not confused with the per-message template. `SimpleRabbitListenerContainerFactory` used in the example creates a **SimpleMessageListenerContainer**, which is the container that supports aggregating deliveries into a consumer batch. Do not use `DirectMessageListenerContainer` when the goal is to aggregate separate deliveries via `consumerBatchEnabled`.

## 5. Practice A: Batch Formed on the Producer

### 5.1. Sending four events with `BatchingRabbitTemplate`

```java
import org.springframework.amqp.rabbit.core.BatchingRabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
public class PackedPublisher {
    private final BatchingRabbitTemplate template;

    public PackedPublisher(@Qualifier("packedTemplate") BatchingRabbitTemplate template) {
        this.template = template;
    }

    public void publishFour() {
        for (int i = 1; i <= 4; i++) {
            template.convertAndSend(
                    BatchDemoConfig.EXCHANGE,
                    "packed",
                    "P-" + i
            );
        }
    }
}
```

Four `convertAndSend` calls **do not necessarily correspond to four broker message receives**. `BatchingRabbitTemplate` keeps the contents in a buffer; when `batchSize=4` is reached, it packs them into one AMQP message and publishes it. If only two elements are sent, the `timeout=2,000 ms` timer can flush a partial batch of fewer than four. If the total size exceeds `bufferLimit`, the strategy can also flush a short batch to avoid holding too many bytes.

**Important limitation:** `SimpleBatchingStrategy` handles elements with the same exchange/routing key in a batch; the message properties of the **first element** are used to create the properties for the combined message. Therefore, you should not expect the broker to apply TTL, priority, routing, or other headers independently to E1–E4 inside the same physical message. Batch contents are held **in the producer's RAM** prior to flushing; an abrupt producer stop can lose unflushed elements. You must consider an outbox pattern or persistent storage before batching if the business requires zero data loss.

### 5.2. Standard listener automatically receives each logical element

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PackedBatchListener {
    @RabbitListener(queues = BatchDemoConfig.PACKED_QUEUE)
    public void onFragment(String payload) {
        System.out.println("Producer batch fragment: " + payload);
    }
}
```

With default de-batching, the listener container receives **one physical message** with the `springBatchFormat=lengthHeader4` header, splits the body, and can invoke the listener **four times** with `P-1` through `P-4`. Those independent Java invocations **do not create four independent delivery tags in RabbitMQ**. If you want to receive a `List` in **one** invocation instead of element by element, you can configure a separate `SimpleRabbitListenerContainerFactory` with `setBatchListener(true)`; doing so changes the adapter/listener, **it does not turn the physical message into multiple broker messages**.

When a fragment fails, treat the physical batch as the minimum unit for the broker to reject/requeue/dead-letter; retrying only `P-3` requires the application to extract and re-send it as a new message or perform controlled compensation.

## 6. Practice B: Multiple Separate Deliveries Aggregated at the Consumer

### 6.1. Sending each message normally

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
public class SeparatePublisher {
    private final RabbitTemplate template;

    public SeparatePublisher(@Qualifier("separateTemplate") RabbitTemplate template) {
        this.template = template;
    }

    public void publishFour() {
        for (int i = 1; i <= 4; i++) {
            template.convertAndSend(
                    BatchDemoConfig.EXCHANGE,
                    "separate",
                    "C-" + i
            );
        }
    }
}
```

Each `convertAndSend` call is a regular publish. The broker receives four AMQP messages; each message has its own lifecycle, properties, and delivery tag (when delivered on a channel). The producer does not know whether the receiving listener aggregates them or not.

### 6.2. Aggregating deliveries in the container and passing them to `@RabbitListener`

```java
import java.util.List;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SeparateBatchListener {
    @RabbitListener(
            queues = BatchDemoConfig.SEPARATE_QUEUE,
            containerFactory = "consumerBatchFactory")
    public void onBatch(List<String> payloads) {
        System.out.println("Consumer batch size: " + payloads.size());
        for (String payload : payloads) {
            System.out.println("  Processing: " + payload);
        }
    }
}
```

`consumerBatchEnabled=true` requires the container to be able to **de-batch** producer-created batches, because a single physical delivery can contain multiple logical fragments. The factory above satisfies this automatically; we also enable `batchListener=true` so the adapter passes the entire batch to a method accepting `List<String>`.

When four separate messages arrive quickly enough, the container typically invokes the listener once with `[C-1, C-2, C-3, C-4]`. If not enough arrive and `receiveTimeout` expires, the container can emit a smaller batch: a single invocation may contain 1, 2, or 3 elements. `batchSize` is an **aggregation limit**, not a guarantee that the listener always receives exactly four elements.

If you need to read metadata, replace `List<String>` with `List<org.springframework.amqp.core.Message>`; if manual ack is needed, add a `com.rabbitmq.client.Channel` parameter, use `AcknowledgeMode.MANUAL`, and calculate acks per physical delivery. Do not use `List<String>` to decide individual acks because it does not carry delivery tags. This example uses the default automatic ack mechanism, suitable for learning how deliveries are aggregated.

### 6.3. Why is `setBatchListener(true)` not enough?

The following two configurations are not equivalent:

```java
factory.setBatchListener(true);          // Listener receives a List when the adapter has a batch.

factory.setConsumerBatchEnabled(true);   // Container proactively aggregates independent deliveries.
factory.setBatchSize(4);                 // Target number of physical deliveries.
```

Enabling only `batchListener` lets the listener receive a **producer-created batch** as a `List`, but **does not automatically aggregate** four messages that the producer published separately. To aggregate separate deliveries, you must also enable `consumerBatchEnabled`. Since Spring AMQP 3.0, enabling `consumerBatchEnabled` on the factory also sets `batchListener`, but declaring both explicitly makes the example's intent clearer.

Do not confuse the container's `batchSize` when `consumerBatchEnabled` is **not** enabled: in that case, it controls the ack/transaction frequency of `SimpleMessageListenerContainer`, and does not mean a four-element `List` is passed to the listener.

## 7. When Both Techniques Are Enabled Together

Real-world systems may **simultaneously** receive producer-created batches and enable consumer batching. For example, the producer sends:

```text
Publish A: [A1 | A2 | A3]  --> 1 AMQP delivery
Publish B: [B1 | B2]       --> 1 AMQP delivery
Publish C: C1              --> 1 AMQP delivery
```

A container configured with `batchSize=3` can receive three **physical deliveries**, de-batch them, and pass **six logical elements** `[A1, A2, A3, B1, B2, C1]` into a single listener invocation. Therefore:

> The consumer container's `batchSize` targets the **number of messages received from the broker**; the number of elements in the `List` can be **larger** when producer batches are de-batched.

Consequence: do not assume `payloads.size() <= batchSize` when both producer batching and consumer batching are enabled. Database batch processing must have its own record/byte limits and internal chunking policy to avoid out-of-memory errors or overly large transactions.

## 8. Acknowledgment, Retry, and Dead-Letter: Which Unit Actually Fails?

A failure while processing `E3` exposes the most important difference between the two models.

### 8.1. Producer-created batch: one physical message

```text
RabbitMQ delivery #17
└── [E1, E2, E3, E4] (de-batched by Spring)

E1 succeeds, E2 succeeds, E3 fails.
The broker still manages delivery #17 as a single unit.
```

`basicAck(17, ...)` acknowledges **the entire physical message**. If that delivery is rejected/requeued or dead-lettered, the broker handles **the whole packed batch**; it cannot send only E3 to the DLQ via `basicNack` on a single fragment. If the business logic already processed E1 and E2 before failing at E3, redelivering the batch risks re-executing E1/E2. You need to design idempotency by **each logical element's ID** and potentially split a failed fragment into a new message before acking the original batch.

### 8.2. Consumer-created batch: multiple physical deliveries

```text
RabbitMQ delivery #31 --> E1
RabbitMQ delivery #32 --> E2
RabbitMQ delivery #33 --> E3 (fails)
RabbitMQ delivery #34 --> E4

The container aggregates [E1, E2, E3, E4] for a single listener invocation.
```

At the broker level, each delivery can be individually acknowledged or rejected when the application uses **manual acknowledgments** and properly manages delivery tags/channels. However, a `@RabbitListener` receiving a `List` in AUTO mode typically represents **a single batch execution**; if an exception is thrown mid-loop, do not assume Spring will automatically pinpoint E3 and retry only E3. For granular control, track each message's state and design appropriate ack/nack/retry logic; if you still want to leverage consumer batching for database writes, you can process the entire batch idempotently and acknowledge once the transaction commits.

**Note on retry interceptors:** Spring AMQP does not recommend automatically retrying a batch listener aggregated from multiple separate deliveries when precise per-message recovery is needed, because the framework cannot always determine which element caused the error. For a producer-created batch, recovery is performed on a single physical message (the whole batch). When recovery at the batch listener level is required, consider `MessageBatchRecoverer` and design your business logic accordingly.

**Operational warning:** batch listeners are not suitable for synchronous request/reply models that return one response per request, because a batch contains multiple different correlation/reply destinations. Use a per-message listener or design a dedicated response protocol if RPC is required.

## 9. Observing and Testing Behavior

To observe directly, create a Spring Boot application with the beans above and invoke `PackedPublisher.publishFour()` and `SeparatePublisher.publishFour()` in sequence. You can call them in an experimental `CommandLineRunner` (for demo environments only):

```java
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BatchDemoRunner {
    @Bean
    CommandLineRunner sendSamples(PackedPublisher packed, SeparatePublisher separate) {
        return args -> {
            packed.publishFour();
            separate.publishFour();
        };
    }
}
```

To measure **the number of messages in the queue** before the consumer pulls them, pause the listeners or run the sender and receiver as separate applications. If the consumer is running, the queue may empty immediately, so you cannot infer how many messages the broker received just from a current queue snapshot.

| What to observe | Packed queue | Separate queue |
| --- | --- | --- |
| Physical message count after publishing four elements, before consuming | Expected **1** | Expected **4** |
| Demo listener logs | Four `onFragment(String)` calls due to default de-batching. | One `onBatch(List<String>)` call if aggregated quickly enough. |
| Characteristic headers/properties | Physical message has `springBatchFormat=lengthHeader4`. | No producer batch header by default. |
| Ack/reject from the broker's perspective | One combined message. | Four separate messages (even though the listener may process them together). |

The observed listener invocation counts depend on configuration and load. `receiveTimeout` can produce consumer batches with fewer than four items; if running multiple concurrent consumers, each consumer may aggregate its own share of messages. You can temporarily set concurrency = 1 during experiments for easier observation.

### Metrics to Monitor in Operations

- **Producer:** number of logical elements created, number of physical publishes, batch size, time spent in buffer, number of batches flushed due to timeout/bufferLimit, publisher confirms/returns, and publish errors.
- **Broker:** `messages_ready`, `messages_unacknowledged`, publish/deliver/ack rates, DLX, message sizes, memory/disk pressure. With producer batching, queue depth counts physical messages and cannot replace a logical element counter.
- **Consumer:** number of physical deliveries, number of de-batched logical elements, listener invocation count, `List` size, batch processing duration, end-to-end latency, failed/retried element count.

**Do not optimize solely for throughput.** Increasing `batchSize` can improve publish/database write costs, but it also increases latency waiting for a full batch, temporary memory usage, and the blast radius to reprocess on error. For producer batching, `bufferLimit` and timeout bounds are needed to avoid holding data in RAM for too long. For consumer batching, consider `prefetchCount`, concurrency level, and processing time to bound the number of unacked deliveries. Newer Spring AMQP versions also provide `batchReceiveTimeout` to cap the total batch collection time, in addition to `receiveTimeout` between receives.

## 10. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "`List<String>` in `@RabbitListener` means the producer sent an AMQP batch." | `List` can come from producer batching, consumer batching, or both. You must check container configuration and physical publish counts. |
| "Four `convertAndSend` calls with `BatchingRabbitTemplate` equal four messages in the queue." | When the batch meets the flush condition, the strategy typically packs them into **one physical message**. |
| "`setBatchListener(true)` will aggregate all separate deliveries." | Not enough; `consumerBatchEnabled=true` is needed for the container to proactively aggregate independent messages. |
| "`batchSize=4` guarantees the listener always receives exactly four items." | You can receive smaller batches on timeout, or **more than four logical items** if receiving a producer-created batch with multiple fragments. |
| "Each de-batched fragment has its own delivery tag to ack independently." | Fragments of a producer batch still share the same physical message and broker ack boundary. |
| "Consumer batching makes RabbitMQ route/TTL the whole batch as one message." | The broker already routed, applied TTL, and dead-lettered them **individually** before the consumer aggregated the deliveries. |
| "A producer batch is safely published immediately after calling `convertAndSend`." | The batch may still be in RAM, waiting to reach the threshold or timeout before being published. |
| "Just enable a retry interceptor to automatically retry only the failed item in `List`." | With consumer batches, identifying the failed item and performing exact recovery requires explicit business handling; do not assume the framework knows which item failed. |

## 11. Which Technique Should You Choose?

| Practical goal | Suitable direction | Accompanying design requirements |
| --- | --- | --- |
| Reduce AMQP publish count when there are many small messages on the same route | **Producer-created batching** | Flush policy, buffer capacity, publisher confirms for the combined message, ensuring no loss of unpublished elements. |
| Still need independent routing/TTL/DLQ while wanting batch database `INSERT`/transactions | **Consumer-created batching** | Batch size, receive timeout, ack/retry/idempotency per delivery, controlling unacked message count. |
| Optimize both network and batch processing at the consumer | **Combine both** if complexity is acceptable | Distinguish physical delivery count from logical element count; internal batch limits, tag each element's ID, and handle batch-wide errors. |
| Each message needs its own transaction, TTL, or RPC response with clear reliability boundaries | **Independent send/receive** is easier to control | Only enable batching at the data-processing layer when required semantics are preserved. |

## 12. Summary

In the **Batch Processing** chapter of **Spring AMQP**, it is essential to distinguish between two layers: **pre-broker batching** and **post-broker batching**. `BatchingRabbitTemplate` combines multiple logical elements into **one AMQP message**, so RabbitMQ only sees a single unit for routing, TTL, confirms, acks, and dead-lettering; the listener can de-batch it to process each element. `consumerBatchEnabled` on `SimpleMessageListenerContainer`, by contrast, collects **multiple independent AMQP deliveries** into a single `@RabbitListener` invocation, optimizing processing while keeping messages separate at the broker. This difference shapes how you design retries, idempotency, observability, and delivery guarantees in asynchronous systems.

### References

- [Spring AMQP — Sending Messages, Batching](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `BatchingRabbitTemplate`, `SimpleBatchingStrategy`, `springBatchFormat`, and flush mechanics.
- [Spring AMQP — Batched Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/de-batching.html): automatic de-batching and rejection boundaries of producer batches.
- [Spring AMQP — `@RabbitListener` with Batching](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/batch.html): `batchListener`, `consumerBatchEnabled`, `List` parameter types, and limits when aggregating deliveries.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `batchSize`, `receiveTimeout`, prefetch, and acknowledgment.
- [Spring AMQP — Resilience: Retry with Batch Listeners](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): recovery limitations when a batch consists of multiple separate deliveries.

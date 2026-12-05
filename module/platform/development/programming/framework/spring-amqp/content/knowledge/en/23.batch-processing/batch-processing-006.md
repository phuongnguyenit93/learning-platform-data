# batchSize, receiveTimeout, and Version-Specific Batching Options

In **Spring AMQP**, receiving each message and writing one database record per `@RabbitListener` invocation is easy to understand, but it can incur excessive I/O round trips. When an application needs to aggregate logs, telemetry, or persist data in batches, you can collect messages to process multiple elements in a single listener invocation. However, **`batchSize=10` does not mean the listener automatically receives a `List<Message>` of 10 elements**: the meaning of the configuration depends on the batching mechanism, the listener container type, and the Spring AMQP version.

This lesson belongs to the **Batch Processing** chapter in the **SPRING_AMQP** module, applying knowledge of `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, ACK/NACK, retries, and dead-lettering to design consumer batches with controlled latency, throughput, and error handling.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **producer batching**, **consumer batching**, and **batch ACK/transaction**.
2. Explain the roles of `batchSize` on `SimpleMessageListenerContainer`.
3. Distinguish `receiveTimeout` from `batchReceiveTimeout` when deciding when to deliver a partial batch to the listener.
4. Configure `SimpleRabbitListenerContainerFactory` so `@RabbitListener` receives a `List<Message>` of multiple independent messages.
5. Identify the exact version milestones **2.2**, **3.0**, **3.1.2**, and **4.2** for related features.
6. Recognize risks in ACK/NACK, retries, dead-lettering, transactions, and partial batch failures.

## 2. The Word "Batch" Has Three Different Meanings

| Mechanism | Where does grouping happen? | Physical messages on the broker | What does the listener receive? |
| --- | --- | --- | --- |
| **Producer-created batch** | `BatchingRabbitTemplate` packs payloads on the sender side. | Can be **one** physical message containing multiple logical payloads. | The container typically de-batches into logical messages; it can invoke the listener element by element or with a list. |
| **Consumer-created batch** | `SimpleMessageListenerContainer` (SMLC) aggregates received deliveries. | Multiple independent physical messages. | One `@RabbitListener` invocation with `List<?>` when properly configured. |
| **Batch ACK / transaction** | SMLC batches acknowledgments/commits on the channel. | Multiple independent physical messages. | **Can still** invoke the listener message by message; does not automatically pass `List<?>`. |

```mermaid
flowchart TB
  subgraph P["Producer batching"]
    P1[Payload A] --> PT[BatchingRabbitTemplate]
    P2[Payload B] --> PT
    PT --> PM["1 physical AMQP message<br/>containing A and B"]
  end
  subgraph C["Consumer batching"]
    C1[AMQP Message A] --> LC[SimpleMessageListenerContainer]
    C2[AMQP Message B] --> LC
    LC --> CL["@RabbitListener<br/>List of A and B"]
  end
```

**Key distinction:** when `consumerBatchEnabled` is enabled, SMLC can aggregate messages that the producer sent individually. This differs from `BatchingRabbitTemplate` packing multiple payloads into one physical message. Both types can appear at the same time, so the list size passed to the listener does not always equal `batchSize`.

## 3. `batchSize` Affects More Than Just the `List` Size

For **SMLC**, `batchSize` has these primary meanings:

- When `consumerBatchEnabled=true`, it is the target number of **physical messages** the container aggregates before calling the batch listener.
- When `acknowledgeMode=AUTO`, it affects how often the container sends ACKs—meaning multiple messages may be processed before a single acknowledgment.
- When `channelTransacted=true`, it affects how many messages are processed before a channel commit.
- If `prefetchCount` is smaller than `batchSize`, SMLC may raise prefetch to support the batching/ACK mechanism.

The default value of `batchSize` is **1**. Setting `batchSize=20` **without enabling** `consumerBatchEnabled` can still change ACK/transaction behavior, but it **does not turn** `public void consume(String event)` into `public void consume(List<String> events)`.

| Case | Listener | What is observed |
| --- | --- | --- |
| `batchSize=5`, `consumerBatchEnabled=false` | `consume(String event)` | With 5 separately sent messages, the listener is typically invoked **5 times**. |
| `batchSize=5`, `consumerBatchEnabled=true` and batch adapter | `consume(List<String> events)` | If enough messages arrive quickly, the listener is invoked **once** with a 5-element list. |
| `batchSize=5` with batching enabled, only 2 messages arrive then stop | `consume(List<String> events)` | May receive a **partial batch** of 2 elements upon timeout. |

Actual behavior also depends on message distribution across consumers, prefetch, receive timing, and whether messages were already packed by the producer. `batchSize` is an operational target, not a strict contract that every list will always have N elements.

## 4. `receiveTimeout`: Waiting for the Next Message

On SMLC, `receiveTimeout` is measured in **milliseconds**; the default is typically **1,000 ms**. It bounds the **wait duration for a single message receive attempt**, not necessarily the total collection time measured from the first message.

When consumer batching is enabled, if a batch has not reached `batchSize` and no new message arrives during the next receive wait window, the container can pass a **partial batch** to the listener.

Example:

```java
factory.setConsumerBatchEnabled(true);
factory.setBatchListener(true);
factory.setBatchSize(5);
factory.setReceiveTimeout(500L); // unit: milliseconds
```

Suppose the broker delivers A, B, C sequentially:

```text
t=0 ms       receive A
t=80 ms      receive B
t=120 ms     receive C
t=120..620   no new messages
after timeout  listener may receive [A, B, C]
```

This is an **illustrative** timeline, not millisecond-accurate timing. Consumer scheduling, buffering, and broker delivery can alter observed timestamps.

Easy pitfall: if messages keep arriving 400 ms apart, each receive turn still finishes before `receiveTimeout=500ms`. The container can keep collecting until `batchSize` is reached, even though total wait time has exceeded 500 ms. To cap **total collection time**, you need `batchReceiveTimeout` in supported versions.

**Do not confuse with `RabbitTemplate.receiveTimeout`:** that is the timeout for a synchronous polling call on the template, which has a different scope from `setReceiveTimeout` on an asynchronous listener container.

## 5. `batchReceiveTimeout`: Capping Total Batch Collection Time

Starting from **Spring AMQP 3.1.2**, SMLC/factory provides the `batchReceiveTimeout` property in milliseconds. The default **0** means no extra total-time cap is added; `receiveTimeout` can still cause partial batches to be delivered.

| Parameter | What it measures | When does it take effect? |
| --- | --- | --- |
| `receiveTimeout` | Max wait for **one next message**. | No new message arrives, so a partial batch is emitted. |
| `batchReceiveTimeout` | Duration of the **entire collection process** toward `batchSize`. | Even if messages keep arriving steadily, total elapsed time hits the cap so a partial batch can be emitted. |

```java
factory.setBatchSize(10);
factory.setReceiveTimeout(500L);        // wait limit for next receive turn
factory.setBatchReceiveTimeout(2_000L); // from 3.1.2, cap for whole batch collection
```

Suppose one message arrives every 400 ms: the 400 ms interval is shorter than `receiveTimeout=500ms`, yet collecting 10 messages would take over 2 seconds. With `batchReceiveTimeout=2_000ms`, the container can hand over a **partial batch of fewer than 10 elements** to the listener once the total cap is hit.

Timeouts are **operational mechanisms**, not millisecond-exact SLA guarantees. `batchReceiveTimeout=0` does **not** mean immediate batch delivery.

## 6. Spring AMQP Example: Aggregating Independent Messages

We design an application receiving metric events. The publisher uses `RabbitTemplate` to send individual messages; the broker routes them via exchange and binding; SMLC aggregates received messages to write them in a batch.

### 6.1 Topology

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricTopology {
    public static final String EXCHANGE = "metrics.events.x";
    public static final String QUEUE = "metrics.events.q";
    public static final String ROUTING_KEY = "metrics.event";

    @Bean
    DirectExchange metricExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    Queue metricQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding metricBinding(DirectExchange metricExchange, Queue metricQueue) {
        return BindingBuilder.bind(metricQueue)
                .to(metricExchange)
                .with(ROUTING_KEY);
    }
}
```

### 6.2 Batch Processing Factory

The example below uses **Spring AMQP 3.1.2 or newer** APIs, which include `setBatchReceiveTimeout(...)`:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricConsumerConfig {

    @Bean
    SimpleRabbitListenerContainerFactory metricBatchFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        factory.setBatchListener(true);
        factory.setConsumerBatchEnabled(true);

        factory.setBatchSize(10);
        factory.setReceiveTimeout(500L);
        factory.setBatchReceiveTimeout(2_000L);

        factory.setPrefetchCount(20);
        factory.setConcurrentConsumers(1);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        return factory;
    }
}
```

Distinguish each line:

- `setBatchListener(true)` configures the **listener adapter** so `@RabbitListener` accepts `List<?>`.
- `setConsumerBatchEnabled(true)` configures SMLC to **aggregate multiple independent deliveries**. This mode requires compatible de-batching; the factory enforces `deBatchingEnabled=true` when consumer batching is enabled.
- `setBatchSize(10)` targets **10 physical messages per consumer**.
- `setReceiveTimeout(500L)` is the wait for the next receive turn; `setBatchReceiveTimeout(2_000L)` caps total collection time.
- `setPrefetchCount(20)` increases how many unacked messages the broker can deliver ahead; it does **not** make the list contain 20 elements.
- `setConcurrentConsumers(1)` aids observation in the exercise; raising consumer count can produce smaller batches by splitting load.

Spring Boot can manage several parameters via properties, yet you should **not** assume configuring `batchSize` in Boot automatically enables `batchListener`. The explicit Java factory bean above clarifies each mechanism.

### 6.3 Listener Receiving `List<Message>`

```java
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class MetricBatchListener {
    private final MetricStore metricStore;

    public MetricBatchListener(MetricStore metricStore) {
        this.metricStore = metricStore;
    }

    @RabbitListener(
            queues = MetricTopology.QUEUE,
            containerFactory = "metricBatchFactory")
    public void onBatch(List<Message> messages) {
        List<String> metrics = new ArrayList<>(messages.size());
        for (Message message : messages) {
            metrics.add(new String(
                    message.getBody(), StandardCharsets.UTF_8));
        }

        // MetricStore is an application-implemented business component.
        // Only return normally if the batch has been processed successfully.
        metricStore.saveAll(metrics);

        System.out.println("Received batch size=" + messages.size());
    }
}
```

The example uses `List<org.springframework.amqp.core.Message>` to preserve raw bodies and metadata. With an appropriate message converter, you can replace it with `List<MyMetric>` or `List<org.springframework.messaging.Message<MyMetric>>`.

| Parameter type | Data provided |
| --- | --- |
| `List<org.springframework.amqp.core.Message>` | Raw body and AMQP `MessageProperties` of each element. |
| `List<org.springframework.messaging.Message<MyMetric>>` | Converted payload and corresponding headers. |
| `List<MyMetric>` | Converted business payloads only; simpler, but lacks per-message metadata. |

Note that `MetricStore.saveAll(...)` is custom-implemented. If it partially persists data and then throws an error, messages may be redelivered; use storage-layer transactions and/or idempotency by `eventId` to avoid duplicate inserts.

### 6.4 Publisher Using Normal `RabbitTemplate`

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class MetricPublisher {
    private final RabbitTemplate rabbitTemplate;

    public MetricPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void send(String metric) {
        rabbitTemplate.convertAndSend(
                MetricTopology.EXCHANGE,
                MetricTopology.ROUTING_KEY,
                metric);
    }
}
```

Each `convertAndSend` above publishes an independent message. Aggregation occurs on the **consumer**, so `BatchingRabbitTemplate` is unnecessary for this example.

## 7. Why Do Partial Batches and Larger-Than-Expected Batches Occur?

Suppose there is one consumer with `batchSize=5`, `receiveTimeout=500ms`, and `batchReceiveTimeout=2_000ms`.

| Incoming messages | Listener may receive | Explanation |
| --- | --- | --- |
| 5 messages quickly within 100 ms | Batch of 5 elements. | Batch size reached. |
| 2 messages then silence >500 ms | Batch of 2 elements. | Receive timeout expired between receive turns. |
| 1 message every 400 ms, very large batch size | Partial batch after total time cap. | Batch receive timeout stops overly long collection. |
| No messages at all | Listener is not invoked with an empty batch just because of timeout. | No deliveries to aggregate. |
| Multiple consumers sharing the queue | Multiple smaller batches. | Each consumer aggregates independently. |
| 1 physical producer-created batch containing 8 logical payloads | List may contain 8 elements even though `batchSize=5`. | One physical message was **de-batched** into multiple logical elements. |

**Batch size counts physical messages** that the container receives to aggregate, rather than strictly bounding total payloads after unpacking producer-created batches. RabbitMQ Management UI sees physical message counts; the application may see a different logical payload count.

## 8. Options Commonly Paired with Batching

| Property | Role | Notes |
| --- | --- | --- |
| `batchListener` | Switches listener adapter to receive a list. | Does not enable aggregating separate broker-sent messages. |
| `consumerBatchEnabled` | Enables consumer-created batching on SMLC. | Requires a batch-capable listener; `deBatchingEnabled` must be compatible. |
| `deBatchingEnabled` | Splits producer-created batches into logical elements. | Consumer batching requires it enabled; the factory enforces this constraint automatically. |
| `batchSize` | Target number of physical deliveries; also affects ACK/transaction on SMLC. | Does not guarantee every listener call has exactly N elements. |
| `receiveTimeout` | Wait per message receive attempt. | May emit a partial batch when no new messages arrive. |
| `batchReceiveTimeout` | Total batch collection time cap (3.1.2+). | 0 means no additional cap. |
| `prefetchCount` | Max unacked in-flight messages per QoS configuration. | Too high increases memory/unacked; too low hinders batching. |
| `concurrentConsumers` | Number of consumers running in parallel. | Each consumer aggregates separately; more consumers can yield smaller batches. |
| `acknowledgeMode` | Container ACK/NACK rules. | AUTO, MANUAL, and NONE carry very different responsibilities. |
| `channelTransacted` | AMQP channel transactions. | Does not replace database transactions. |

### SMLC vs. DMLC

**`SimpleMessageListenerContainer`** provides the mechanism to aggregate independently received messages when `consumerBatchEnabled` is enabled. **`DirectMessageListenerContainer`** uses a different delivery model and does not support the full set of independent-delivery aggregation parameters like SMLC.

Starting from Spring AMQP **2.2.7**, both SMLC and DMLC can receive de-batched producer-created batches as a list when configured accordingly. **Do not infer** that DMLC supports aggregating N independent physical messages just because it supports `List<Message>` for producer batches.

For the requirement "aggregate 10 normal messages sent separately by a producer," choosing **SMLC** in the example is appropriate.

## 9. Change Table Across Spring AMQP Versions

The milestones below are **Spring AMQP / Spring Rabbit versions**, not RabbitMQ broker versions. Check the actual version managed by Spring Boot dependency management.

| Version | Notable features | What to watch when configuring |
| --- | --- | --- |
| **1.4.2+** | `BatchingRabbitTemplate` can pack payloads at publish time. | This is **producer batching**; the producer strategy's counters and timeouts differ from SMLC. |
| **2.2+** | Introduces batch listener and SMLC's `consumerBatchEnabled`. | On branches prior to 3.0, explicitly set both `setBatchListener(true)` and `setConsumerBatchEnabled(true)`. |
| **2.2.7+** | SMLC and DMLC support de-batching producer-created batches into `List<Message>`. | Does not mean both containers aggregate independent messages. |
| **3.0+** | `@RabbitListener(batch = "true")` overrides adapter mode per listener; `consumerBatchEnabled=true` on factory auto-enables `batchListener`. | `batch = "true"` **does not auto-enable** consumer-created batching. |
| **3.1.2+** | `setBatchReceiveTimeout(...)` caps total collection time on SMLC/factory. | Older versions lack this API; rely on `receiveTimeout` or upgrade. |
| **4.2+** | `@RabbitListener` adds `batchSize` and `batchReceiveTimeout` for per-listener overrides. | Only overrides values; **does not auto-enable** `consumerBatchEnabled`. |

### 9.1 Pattern for Spring AMQP 2.2 up to before 3.1.2

```java
SimpleRabbitListenerContainerFactory factory =
        new SimpleRabbitListenerContainerFactory();
factory.setConnectionFactory(connectionFactory);
factory.setBatchListener(true);
factory.setConsumerBatchEnabled(true);
factory.setBatchSize(10);
factory.setReceiveTimeout(500L);
// Do not call setBatchReceiveTimeout(...) if version < 3.1.2.
```

The configuration above has two separate switches because the batch adapter and independent-message aggregation are two distinct mechanisms. In versions without `batchReceiveTimeout`, choose `batchSize` and `receiveTimeout` carefully to avoid excessive collection latency.

### 9.2 Spring AMQP 3.0+: `@RabbitListener(batch = "true")`

```java
@RabbitListener(
        queues = "metrics.events.q",
        containerFactory = "metricBatchFactory",
        batch = "true")
public void onMetrics(List<String> events) {
    // Method configured as a batch listener.
}
```

`batch = "true"` only selects the batch listener adapter. To aggregate separately sent physical messages, the factory must still enable `consumerBatchEnabled=true`. If the factory has not enabled that, adding the annotation alone does not form batches from multiple independent deliveries.

### 9.3 Spring AMQP 4.2+: Per-Listener Overrides

```java
// Only compiles with Spring AMQP 4.2 or higher.
@RabbitListener(
        queues = "metrics.events.q",
        containerFactory = "metricBatchFactory",
        batchSize = "25",
        batchReceiveTimeout = "1500")
public void onMetrics(List<String> events) {
    // Size and timeout overrides for this listener.
}
```

In Spring AMQP 4.2+, these two attributes also support SpEL and property placeholders. The illustrative configuration uses literal numbers for readability. Keep in mind:

- These attributes **only override the factory's values**; they do not automatically enable consumer batching.
- If using a factory without these properties, such as `DirectRabbitListenerContainerFactory`, the overrides are ignored.
- `batchListener` handles multiple messages and thus does not fit standard request–reply where a single result cannot be clearly correlated back to each request in the batch.
- In Spring AMQP 4.2's AMQP 1.0 stack, `RabbitAmqpListenerContainerFactory` has its own batch rules; do not blindly copy AMQP 0-9-1 SMLC settings to that container.

If your application is on **3.2**, **4.0**, or **4.1**, configure `batchSize`/`batchReceiveTimeout` on the factory/container; these annotation attributes do not exist yet.

## 10. ACK, Retry, and Partial Batch Failure

Batching tends to make error-handling risks more visible. Suppose the listener receives batch `[A, B, C]`:

```text
save(A) -> succeeded
save(B) -> succeeded
save(C) -> exception
listener throws exception
container applies retry/requeue/reject per policy
```

If A and B were already durably written and the messages are redelivered, those two records may be processed again. Therefore, define a batch-wide error policy:

- **Idempotency:** attach a unique `eventId` and use unique constraints/upserts to make replay safe.
- **Database transactions:** if all-or-nothing writes are needed, use DB-layer transactions. AMQP channel transactions do not automatically make the DB and broker atomic together.
- **Retry/DLQ:** separate transient errors from permanent errors; avoid endlessly requeuing a batch containing a bad message.
- **Observability:** log batch ID, list of event IDs, processed element count, and error type.

### Batch ACK vs. Per-Message ACK

With `AcknowledgeMode.AUTO`, the container decides ACK/NACK based on the listener result and batching settings. `batchSize` can affect ACK timing; it does not ACK one message after each successful line of processing.

If using `AcknowledgeMode.MANUAL`, the listener author must handle delivery tags and channels carefully. `basicAck(deliveryTag, true)` acknowledges **all unacked deliveries up to that tag on the same channel**, which can mistakenly ACK failing messages if applied carelessly. Do not grab the last tag of a batch and bulk-ACK unless you have clearly verified delivery boundaries and processing states.

**Producer-created batches** require extra caution: the broker only manages **one physical message** for multiple logical payloads; rejecting one element can cause the **entire physical batch** to be rejected. Consumer-created batches aggregate separate physical messages, yet the listener and container still apply batch-level ACK/retry rules that must be verified against your actual mode and error handler.

### Prefetch and Concurrency

With `prefetchCount` lower than `batchSize`, SMLC may raise prefetch. Overly high prefetch increases unacked messages held at the consumer and causes large redelivery spikes if the consumer stops. Overly high concurrency under light load splits messages across many consumers, leaving each consumer fewer chances to fill a batch.

Do not tune `batchSize`, `prefetchCount`, and `concurrentConsumers` in isolation; together they govern throughput, memory, fairness, and latency.

## 11. Measuring When Choosing Parameters

Start with an observable configuration:

```text
batchListener        = true
consumerBatchEnabled = true
batchSize            = 10
receiveTimeout       = 500 ms
batchReceiveTimeout  = 2000 ms  (Spring AMQP 3.1.2+)
prefetchCount        = 20
concurrentConsumers  = 1
```

Track:

| Metric | What it helps you understand |
| --- | --- |
| Messages/sec received and processed | Actual throughput. |
| Actual batch size (p50, p95, max) | Are batches usually full, or do producer batches push the list past target? |
| Batch collection time and batch processing time | Distinguish wait time from business I/O time. |
| End-to-end latency p95/p99 | Does batching make users or downstream wait too long? |
| Queue depth, unacked, redeliveries, DLQ | Detect backlogs, retry loops, and batch failures. |
| CPU, heap, consumer count | Resource trade-offs when raising batch size/concurrency. |

Tuning procedure: measure a non-batched baseline; enable batching with `batchSize=10`; gradually raise batch size if traffic warrants it; tune `receiveTimeout` and `batchReceiveTimeout` within your latency budget; only then increase concurrency/prefetch. Change one parameter group per iteration so you can isolate cause and effect.

## 12. Self-Verification Exercises

### Experiment 1 — `batchSize` does not automatically create a `List`

Leave `consumerBatchEnabled=false`, `batchSize=5`, and have the listener accept `String`. Send 10 separate messages via `RabbitTemplate`. Observe the listener invocation count. Explain why the listener still runs message by message despite having a batch size.

### Experiment 2 — Enable consumer batching

Enable `batchListener=true` and `consumerBatchEnabled=true`, set `batchSize=5`, and keep one consumer. Send 5 messages nearly simultaneously. Observe a `List<Message>` invocation with roughly 5 elements.

### Experiment 3 — `receiveTimeout` emits a partial batch

Set `batchSize=5`, `receiveTimeout=500ms`. Send 2 messages and stop sending. Observe a 2-element list when the next wait turn expires.

### Experiment 4 — `batchReceiveTimeout` caps total collection

On Spring AMQP **3.1.2+**, set `batchSize=20`, `receiveTimeout=500ms`, `batchReceiveTimeout=2000ms`. Send messages spaced ~400 ms apart for several seconds; compare with `batchReceiveTimeout=0`. Explain why the gap between messages stays under 500 ms yet overall collection hits the cap.

### Experiment 5 — Increase concurrency

Keep message count and `batchSize` constant, and raise consumers from 1 to 3. Observe message distribution across consumers and batch sizes. Why can you not assume each consumer receives full batches?

### Experiment 6 — Error on the last element

Have `MetricStore.saveAll` throw an exception after part of the data has been persisted. Observe redelivery, add a unique `eventId` with idempotency, and configure retry/DLQ limits. Verify no business data is duplicated after retries.

Run failure experiments on a test broker or virtual host; configure retry bounds so you do not trigger infinite loops.

### Review Questions

1. What is the most important difference between `batchListener=true` and `consumerBatchEnabled=true`?
2. Why can a listener's list contain more than `batchSize` payloads?
3. Why does `receiveTimeout=500ms` not guarantee every batch is delivered at most 500 ms after the first message?
4. From which Spring AMQP version can `batchReceiveTimeout` be configured?
5. Which milestone introduced `@RabbitListener(batchSize="...")`, and does it automatically enable consumer batching?
6. With multiple competing consumers, why does batch size typically drop at low load?
7. When part of a batch has already written to the DB and the listener throws an exception, what must the application guarantee before retrying?

## 13. Key Takeaways

- **`batchSize` does not automatically enable batching.** To have SMLC aggregate independent messages, enable `consumerBatchEnabled` together with the batch listener adapter.
- **`receiveTimeout`** applies to one wait turn for the next message; **`batchReceiveTimeout`** (from **3.1.2**) caps total collection time.
- Producer-created batches and consumer-created batches are two distinct mechanisms. After de-batching, the listener's list can hold **more logical payloads than `batchSize`**.
- From **4.2**, `@RabbitListener` offers `batchSize` and `batchReceiveTimeout` for per-method overrides; these two values **do not automatically enable `consumerBatchEnabled`**.
- Increasing batch size must be paired with ACK, prefetch, retry, dead-letter, transaction, and **idempotency** strategies to prevent data duplication.

## References

- [Spring AMQP — @RabbitListener with Batching](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/batch.html): batch listeners, `consumerBatchEnabled`, `List<?>`, and version-specific options.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `batchSize`, `receiveTimeout`, `batchReceiveTimeout`, ACK, QoS, and concurrency.
- [Spring AMQP — Batched Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/de-batching.html): producer de-batching and consumer batching.
- [Spring AMQP — Sending Messages: Batching](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html#batching): `BatchingRabbitTemplate`, `SimpleBatchingStrategy`, and risks of buffering unpublished batches in memory.
- [Spring AMQP 3.2 API — SimpleMessageListenerContainer](https://docs.spring.io/spring-amqp/docs/3.2.5/api/org/springframework/amqp/rabbit/listener/SimpleMessageListenerContainer.html): Java API and the addition of `setBatchReceiveTimeout`.

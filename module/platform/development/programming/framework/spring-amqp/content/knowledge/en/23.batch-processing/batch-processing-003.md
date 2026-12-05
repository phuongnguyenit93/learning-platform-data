# Limiting Batch Count, Size, and Wait Time

When a Spring AMQP application must process thousands of order events, sending or writing one message at a time can create many network calls and database transactions. **Batch processing** groups multiple messages into a single unit for sending or processing to reduce fixed overhead. In return, messages may have to wait, memory is held longer, and the blast radius of a single error can be larger.

Therefore, a well-designed batch must simultaneously consider three limits:

- **Count**: how many messages or records at most are grouped before processing?
- **Size**: what total byte count is appropriate for a single send or write?
- **Wait time**: when traffic is low, how long should we wait before processing a partial batch?

This lesson belongs to the **Batch Processing** chapter of the **SPRING_AMQP** module, focusing on RabbitMQ, `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, and delivery acknowledgment mechanisms. The goal is to choose verifiable thresholds, avoid holding batches indefinitely, limit memory spikes, and preserve retry, dead-letter, and monitoring capabilities in asynchronous systems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **producer batching** from **consumer batching** in Spring AMQP.
2. Explain the meaning and relationship of `batchSize`, `bufferLimit`, `timeout`, `receiveTimeout`, `batchReceiveTimeout`, and `prefetchCount`.
3. Use `SimpleBatchingStrategy` and `BatchingRabbitTemplate` to group outbound messages by count, bytes, and idle time.
4. Configure `SimpleRabbitListenerContainerFactory` so consumers receive `List<Message>` by count and wait time.
5. Add an extra byte limit at the business processing layer, understanding that this limit **does not** prevent an oversized message from reaching the broker/consumer.
6. Evaluate performance, memory, acks, retries, DLQs, and build test scenarios for each batch flush condition.

## 2. Two Grouping Approaches with Different Meanings

The term "batch" can be confusing because a Spring AMQP application can form batches at **two places**:

| Characteristic | Batching at the producer | Batching at the consumer |
| --- | --- | --- |
| Typical components | `BatchingRabbitTemplate` + `SimpleBatchingStrategy` | `SimpleRabbitListenerContainerFactory` + `@RabbitListener` |
| Data source | Multiple individual messages from the sending application | Multiple deliveries from RabbitMQ |
| What gets grouped? | Multiple logical messages into **one physical AMQP message** | Multiple messages received from the broker into **one listener invocation** |
| Count limit | Batching strategy's `batchSize` | Listener container's `batchSize` |
| Size limit | Strategy's `bufferLimit` | No equivalent total-byte threshold in basic consumer batching configuration |
| Time condition | `timeout` to flush a partial batch when no further messages arrive | `receiveTimeout` when waiting for the next message; `batchReceiveTimeout` to bound total aggregation time |
| ACK / DLX boundary | The broker sees the combined physical message | The broker can still see individual deliveries if the producer did not pack them |
| Main risks | Data stays in producer memory prior to publish; retrying the whole physical batch | Increased memory/latency and a single item error can affect the whole batch execution |

**Do not conflate the two batch types.** For instance, a producer packs 100 records into one AMQP message, while the consumer sets `batchSize=100` to aggregate 100 AMQP messages. When both mechanisms combine, the listener can see **more than 100 logical records**. Consumer-side `batchSize` counts **physical** messages received from the broker, not a guarantee of element count after de-batching producer batches.

~~~mermaid
flowchart LR
    subgraph P["Producer batching"]
        P1["Event 1"]
        P2["Event 2"]
        P3["Event 3"]
        BP["BatchingRabbitTemplate"]
        P1 --> BP
        P2 --> BP
        P3 --> BP
    end
    BP -->|"One AMQP message containing multiple events"| Q1["RabbitMQ queue"]
    Q1 --> DB["De-batching"]
    DB --> C1["Listener receives list of events"]

    subgraph C["Consumer batching (separate path)"]
        M1["AMQP Message 1"] --> Q2["RabbitMQ queue"]
        M2["AMQP Message 2"] --> Q2
        M3["AMQP Message 3"] --> Q2
        Q2 --> BC["Container aggregates deliveries"]
        BC --> C2["Listener receives list of messages"]
    end
~~~

If your goal is to reduce network **publish** calls, consider producer batching. If you want to process **multiple records at once** in a database or consumer-side API, consider consumer batching. They can be combined, but you must track physical message counts, logical record counts, and total bytes separately.

## 3. Three Limits: Count N, Size B, Time T

Suppose we choose initial targets:

- `N = 100` messages/batch.
- `B = 256 KiB` of packed data/batch.
- `T = 2,000 ms` waiting for a partial batch according to the timeout semantics of the chosen mechanism.

In design terms, a batch aggregator should flush data when **any one of the trigger conditions** is reached:

~~~text
N messages reached
    OR B byte threshold hit
    OR timeout condition T satisfied
             ↓
     Dispatch batch for processing
~~~

This is general design thinking; do not assume **every** Spring AMQP API natively provides all three limits identically. Producer-side `SimpleBatchingStrategy` has all three parameters, whereas standard consumer batching focuses on count and wait time. To cap total bytes at the consumer processing layer, you must add application logic or enforce limits upstream.

### 3.1. Count: bounding work in a single batch

- **N too small**: little savings in round trips, transactions, and fixed overhead.
- **N too large**: increases processing time per batch, unacknowledged data volume, and the blast radius on retry.
- **N is a threshold, not a target to wait for at all costs**: at low traffic, a partial batch should still be processed when the timeout condition is met.

For example, the system receives an average of `400 messages/second` and sets `N=100`. If messages arrive steadily, the time to collect 100 messages is roughly `100 / 400 = 0.25 seconds`. However, real traffic can be bursty, so this formula only helps choose a starting value.

### 3.2. Size: bounding bytes, not just record count

100 messages at 1 KiB each is completely different from 100 messages at 100 KiB each. `batchSize` alone does not protect memory if message sizes vary widely.

With `SimpleBatchingStrategy`, `bufferLimit` applies to the **packed batch message** (including batch framing overhead), not total application heap. The strategy prepends a 4-byte length prefix before each logical body. Thus you can approximate:

`packed size ≈ sum of body lengths + 4 × message count`

This estimate excludes all AMQP/network overhead, headers, or Java heap objects. When sizing capacity, leave headroom and validate **individual message sizes** before adding to a batch. A single oversized item cannot be fixed merely by lowering the batch flush threshold.

### 3.3. Time: know when a timeout starts and ends

**Not every timeout is a hard deadline measured from the first message.**

- **Producer `SimpleBatchingStrategy.timeout`**: aims to flush a partial batch when there is **no additional message activity** within the specified interval. If new messages keep arriving, an idle-style timer does not necessarily impose an absolute deadline for the first message; the batch still relies on count/byte conditions.
- **Consumer `receiveTimeout`**: how long to wait for the next message receive. When aggregating a batch and no new message arrives within this window, the container can deliver a **partial batch** to the listener.
- **Consumer `batchReceiveTimeout`**: caps the total time spent collecting a batch, helping prevent prolonged waits when messages trickle in slowly. This API is available in Spring AMQP starting from **3.1.2**.

Timeouts are latency-shaping tools, not strict real-time deadlines: thread scheduling, scheduler lag, broker/network delays, and application processing all affect observed timing.

### 3.4. Examples Across Practical Scenarios

| Scenario | Condition that should flush | Meaning |
| --- | --- | --- |
| 100 small messages arrive very quickly | Hits `N` | Prioritizes throughput |
| 10 large messages approach 256 KiB | Hits `B` before `N` | Protects publish size |
| Only 3 messages arrive, then silence | Relevant timeout expires | Prevents messages from waiting indefinitely |
| 30 messages arrive evenly, slowly | Depends on timeout semantics: producer idle timeout can reset; consumer batch receive timeout caps collection time | Do not loosely call every `timeout` "max latency" |
| A single message larger than B | Validate or handle separately per policy | Flushing the batch does not shrink a single message |

## 4. Producer Batching: `BatchingRabbitTemplate` and Three Limits

Spring AMQP provides `SimpleBatchingStrategy(batchSize, bufferLimit, timeout)` to pack multiple logical messages and publish via `BatchingRabbitTemplate`. With producer batching, the broker receives **one physical AMQP message** containing multiple elements, with batch format metadata so the Spring AMQP listener can split them.

Suppose we send order update events to exchange `orders.events.exchange` with routing key `orders.import`. The snippets below illustrate Spring Boot with `spring-boot-starter-amqp`. Always check your actual Spring AMQP version to select matching APIs.

### 4.1. Declaring RabbitMQ Topology

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BatchTopology {

    public static final String EXCHANGE = "orders.events.exchange";
    public static final String ROUTING_KEY = "orders.import";
    public static final String QUEUE = "orders.import.queue";

    public static final String DLX = "orders.events.dlx";
    public static final String DEAD_KEY = "orders.import.failed";
    public static final String DLQ = "orders.import.dlq";

    @Bean
    DirectExchange ordersEventsExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersImportQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    Binding ordersImportBinding() {
        return BindingBuilder.bind(ordersImportQueue())
                .to(ordersEventsExchange())
                .with(ROUTING_KEY);
    }

    @Bean
    DirectExchange ordersEventsDlx() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue ordersImportDlq() {
        // Terminal point: do not declare a DLX routing back to the working queue.
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding ordersImportDeadBinding() {
        return BindingBuilder.bind(ordersImportDlq())
                .to(ordersEventsDlx())
                .with(DEAD_KEY);
    }
}
~~~

This topology illustrates both batching approaches. During experiments, pick **one producer style and one matching consumer style** per scenario to avoid accidentally stacking two batching layers without accounting for final element counts.

### 4.2. Configuring Count, Bytes, and Timeout on the Producer

~~~java
import org.springframework.amqp.rabbit.batch.SimpleBatchingStrategy;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.BatchingRabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Configuration
public class ProducerBatchConfiguration {

    @Bean
    ThreadPoolTaskScheduler batchTaskScheduler() {
        var scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(1);
        scheduler.setThreadNamePrefix("amqp-batch-");
        return scheduler;
    }

    @Bean
    BatchingRabbitTemplate batchingRabbitTemplate(
            ConnectionFactory connectionFactory,
            ThreadPoolTaskScheduler batchTaskScheduler) {

        int maxMessages = 100;
        int maxBufferBytes = 256 * 1024; // 256 KiB
        long idleTimeoutMs = 2_000L;

        var batchingStrategy = new SimpleBatchingStrategy(
                maxMessages, maxBufferBytes, idleTimeoutMs);

        return new BatchingRabbitTemplate(
                connectionFactory, batchingStrategy, batchTaskScheduler);
    }
}
~~~

Meaning of the three parameters:

| Parameter | Example value | Key takeaway |
| --- | --- | --- |
| `batchSize` | 100 | When the message count is reached, the batch is emitted |
| `bufferLimit` | 256 KiB | When adding a message would exceed the byte budget, a partial batch may be flushed; oversized items must be validated separately |
| `timeout` | 2 seconds | Flushes a partial batch after the corresponding idle interval; requires an active scheduler |

By default, `SimpleBatchingStrategy` only supports grouping messages sent to the same **exchange/routing key** in one batch. Do not rely on a single strategy to treat arbitrary different destinations as records in the same batch. The physical message's headers/properties are taken from the first message; if each event needs distinct headers (such as correlation ID, tenant ID, TTL), do not assume every per-element header will remain independent after packing.

### 4.3. Publishing Messages with `send`

~~~java
import java.nio.charset.StandardCharsets;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.BatchingRabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderBatchPublisher {

    private static final int MAX_EVENT_BODY_BYTES = 64 * 1024;

    private final BatchingRabbitTemplate template;

    public OrderBatchPublisher(BatchingRabbitTemplate template) {
        this.template = template;
    }

    public void publishJson(String jsonEvent) {
        byte[] body = jsonEvent.getBytes(StandardCharsets.UTF_8);

        if (body.length == 0 || body.length > MAX_EVENT_BODY_BYTES) {
            throw new IllegalArgumentException(
                    "Event is empty or exceeds 64 KiB");
        }

        Message message = MessageBuilder.withBody(body)
                .setContentType(MessageProperties.CONTENT_TYPE_JSON)
                .build();

        template.send(
                BatchTopology.EXCHANGE,
                BatchTopology.ROUTING_KEY,
                message);
    }
}
~~~

In this example, `send(exchange, routingKey, message)` is the right call for the batching strategy to accumulate data. **Be careful with overloads taking `CorrelationData`**: on `BatchingRabbitTemplate`, calling `send(exchange, routingKey, message, correlationData)` does not follow the same batching path; do not assume every `RabbitTemplate` overload gets batched.

### 4.4. What Happens Inside the Producer Aggregator?

Suppose events have body sizes:

~~~text
event A: 90 KiB
event B: 80 KiB
event C: 100 KiB
event D:  2 KiB
...
~~~

When packing A and B, total body is about 170 KiB. If adding C would make the packed size exceed 256 KiB, the strategy can flush batch A+B first, then start the next batch with C. It does not need to wait for 100 messages.

When only 5 events arrive and no new events follow, the timeout flushes the partial batch. If the application terminates abruptly **before publishing**, messages still in producer memory can be lost. `BatchingRabbitTemplate.flush()` can proactively flush a partial batch at task completion or during a controlled shutdown:

~~~java
batchingRabbitTemplate.flush();
~~~

However, `flush()` **does not by itself guarantee** that the broker has persisted the data. When publish confirmation is required, design and verify publisher confirms/returns at the physical message level alongside a data recovery plan. Do not infer per-event success solely from calling `send()` or `flush()`.

### 4.5. Splitting Producer-Batched Messages at the Consumer

Spring AMQP uses the `springBatchFormat=lengthHeader4` header to recognize the batch structure from `SimpleBatchingStrategy`. The listener container can split the elements or pass them as a `List` to a batch listener.

If you only want to receive **producer-created batches** without aggregating multiple AMQP deliveries at the consumer, you can use a dedicated factory:

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ProducerBatchListenerConfiguration {

    @Bean
    SimpleRabbitListenerContainerFactory producerBatchListenerFactory(
            ConnectionFactory connectionFactory) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setBatchListener(true);

        // Do not enable consumerBatchEnabled on this factory:
        // listener receives producer-sent batches, without aggregating
        // multiple RabbitMQ deliveries into a larger batch.
        return factory;
    }
}
~~~

A listener using this factory can accept `List<org.springframework.amqp.core.Message>`. Note that a producer batch is still **one physical AMQP message**: the broker ACKs/requeues/DLXs that physical message; a single failing element can cause the entire batch to be rejected and redelivered.

## 5. Consumer Batching: Limiting Count and Receive Wait Time

In this approach, a regular producer uses `RabbitTemplate` to send individual messages. The Spring AMQP container aggregates deliveries into a `List` and invokes the listener once.

To enable **consumer-created batching** with `SimpleRabbitListenerContainerFactory`, you need:

- `setConsumerBatchEnabled(true)`: the container forms batches from separate deliveries.
- `setBatchListener(true)`: the listener is invoked with a list; since Spring AMQP 3.0, enabling consumer batching automatically enables batch listener, though explicit declaration remains clear.
- `setBatchSize(N)`: target number of **physical messages** per batch delivered to the listener.
- `setReceiveTimeout(ms)` and, in supported versions, `setBatchReceiveTimeout(ms)`: caps batch wait time.
- `setPrefetchCount(...)`: controls how many unacknowledged messages the broker can deliver ahead.

### 5.1. Configuring a Consumer Batch

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConsumerBatchConfiguration {

    @Bean
    SimpleRabbitListenerContainerFactory consumerBatchFactory(
            ConnectionFactory connectionFactory) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        factory.setBatchListener(true);
        factory.setConsumerBatchEnabled(true);

        factory.setBatchSize(50);
        factory.setReceiveTimeout(300L);
        factory.setBatchReceiveTimeout(1_500L); // Spring AMQP >= 3.1.2
        factory.setPrefetchCount(100);

        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false); // Requires DLX/DLQ configuration
        return factory;
    }
}
~~~

The configuration above means:

1. Once about 50 physical deliveries are collected, the container can pass the batch to the listener.
2. If no new message arrives during a `receiveTimeout=300 ms` wait turn, a partial batch can be delivered early.
3. If collection drags on, `batchReceiveTimeout=1,500 ms` bounds the collection duration; this prevents trickling messages from endlessly delaying an "idle" state.
4. `prefetchCount=100` lets the broker pre-deliver multiple unacknowledged messages; this is **not** a byte threshold.
5. With `AcknowledgeMode.AUTO`, the container manages ACK/reject based on execution outcome; throwing an exception is not a successful ACK.

**Version note:** `setBatchReceiveTimeout(Long)` was introduced in Spring AMQP **3.1.2**. If you are on an older version, do not copy this snippet verbatim; check your deployed version's API. Without that option, `receiveTimeout` can still finish a partial batch when no new messages arrive, though it does not represent the same overall collection time cap.

### 5.2. Listener Processing the Entire Batch

~~~java
import java.util.List;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderImportBatchListener {

    private final IdempotentBatchWriter batchWriter;

    public OrderImportBatchListener(IdempotentBatchWriter batchWriter) {
        this.batchWriter = batchWriter;
    }

    @RabbitListener(
            queues = BatchTopology.QUEUE,
            containerFactory = "consumerBatchFactory")
    public void receive(List<Message> messages) {
        batchWriter.writeAllIdempotently(messages);
    }
}
~~~

~~~java
import java.util.List;
import org.springframework.amqp.core.Message;

// Data persistence layer contract. Production implementation must include
// transaction control and duplicate prevention by eventId.
public interface IdempotentBatchWriter {
    void writeAllIdempotently(List<Message> messages);
}
~~~

In a real system, `IdempotentBatchWriter` might batch INSERTs/UPSERTs, update a search index, or call a bulk API. Having the listener accept `List<Message>` exposes the raw `byte[]` and metadata when needed. If a converter is configured, you can also use `List<OrderEvent>` for cleaner business code, though you will then need another way to inspect encoded body sizes.

**Do not combine** producer batching and consumer batching from the examples above and assume the listener receives at most 50 **logical events**. If the broker delivers 50 physical messages and each is a batch of 100 events, the de-batched list can be far larger than 50.

### 5.3. `batchSize` Also Affects ACK, Transactions, and Prefetch

For `SimpleMessageListenerContainer`, `batchSize` is not just a number for `List`:

- In auto-ACK mode, it relates to ACK sending frequency.
- With channel transactions, it affects commit scope/cadence.
- If `prefetchCount` is smaller than `batchSize`, the container may automatically raise prefetch to match the batch size.

Thus increasing `batchSize` not only increases how many records are processed together, it can also increase messages held in memory and messages unacknowledged at the broker. `DirectMessageListenerContainer` has a different configuration model; do not copy Simple container setters to Direct container without checking the API.

## 6. What If You Must Enforce a Byte Limit on the Consumer?

**`consumerBatchEnabled` has no `bufferLimit` like `SimpleBatchingStrategy`.** The container counts deliveries, while actual byte size depends on incoming messages. There are three distinct layers of protection:

1. **Before publishing:** validate and cap each message's body size; restrict huge payloads and avoid stuffing stack traces or large files into headers.
2. **At the broker/topology:** apply message and resource limits suited to your RabbitMQ setup; configure queues, prefetch, memory alarms, and concurrency.
3. **At the listener:** split `List<Message>` into smaller chunks by **both count and body bytes** before invoking bulk operations.

The third layer only bounds the **internal application processing unit**. It neither shrinks an already-received message nor fully prevents memory growth once the container has already handed a large batch to the listener.

### 6.1. Chunking Function by Both Count and Bytes

The following example caps **each bulk write call** at 25 messages and 128 KiB total body size:

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.amqp.core.Message;

public final class BoundedBatchChunks {

    private BoundedBatchChunks() {
    }

    public static List<List<Message>> split(
            List<Message> input, int maxItems, long maxBodyBytes) {

        if (maxItems <= 0 || maxBodyBytes <= 0) {
            throw new IllegalArgumentException("Limits must be > 0");
        }

        List<List<Message>> chunks = new ArrayList<>();
        List<Message> current = new ArrayList<>();
        long currentBytes = 0L;

        for (Message message : input) {
            long bodyBytes = message.getBody().length;

            if (bodyBytes > maxBodyBytes) {
                throw new IllegalArgumentException(
                        "A single message exceeds the chunk body threshold");
            }

            boolean exceedsCount = current.size() >= maxItems;
            boolean exceedsBytes =
                    currentBytes + bodyBytes > maxBodyBytes;

            if (!current.isEmpty() && (exceedsCount || exceedsBytes)) {
                chunks.add(List.copyOf(current));
                current.clear();
                currentBytes = 0L;
            }

            current.add(message);
            currentBytes += bodyBytes;
        }

        if (!current.isEmpty()) {
            chunks.add(List.copyOf(current));
        }

        return chunks;
    }
}
~~~

In the listener:

~~~java
@RabbitListener(
        queues = BatchTopology.QUEUE,
        containerFactory = "consumerBatchFactory")
public void receive(List<org.springframework.amqp.core.Message> messages) {
    var chunks = BoundedBatchChunks.split(
            messages, 25, 128L * 1024);

    for (var chunk : chunks) {
        batchWriter.writeAllIdempotently(chunk);
    }
}
~~~

This **replaces** the `receive()` body in section 5.2 rather than creating a second listener on the same queue. `split()` ensures each **processing chunk** obeys item count and body bytes, but does not account for object overhead, headers, deserialized structures, or repository buffers. If tighter bounds are required, measure actual data size and apply limits prior to receiving/publishing.

### 6.2. When a Single Message Exceeds the Limit

Do not silently drop or truncate the body. Define an explicit policy: reject at the ingress API, store large objects in object storage and send only a reference, or route the invalid message to an investigation/DLQ path.

In the example, if `split()` throws an exception, the **entire batch listener invocation** fails. With `defaultRequeueRejected(false)` and a queue configured with a DLX, messages in the failed batch can be dead-lettered according to how the container handles rejection. Do not treat throwing an exception mid-way as "discarding only the single offending item."

### 6.3. Why Idempotency Is Mandatory When Splitting into Multiple Chunks

Suppose the listener receives 50 messages and splits them into 2 chunks. Chunk 1 writes successfully; chunk 2 hits a database error. If Spring AMQP redelivers the whole batch or moves the whole batch to the DLQ, subsequent processing may see chunk 1's data again.

Therefore, the bulk writer must handle duplicate records safely, such as using a unique key on `eventId` and constrained UPSERTs. When side effects must be atomic, design transactions and ACK scopes explicitly. Splitting into chunks **does not automatically** make ACKs independent per item.

## 7. Choosing Parameters by Load and Latency

There is no universal optimal `N/B/T` tuple for every system. Starting points depend at minimum on message size, arrival rate, maximum acceptable latency, consumer count, bulk write duration, and memory.

### 7.1. Estimating Fill Time by Count

If the average arrival rate is `λ` messages/second, then:

\[
t_{\text{fill}} \approx \frac{N}{\lambda}
\]

Example:

| Average traffic | N | Expected time to receive N items |
| --- | ---: | ---: |
| 500 messages/second | 100 | 0.2 seconds |
| 50 messages/second | 100 | 2 seconds |
| 5 messages/second | 100 | 20 seconds |

These figures are only **estimates under steady arrival rates**. If an event must be processed within ~2 seconds at 5 messages/second, do not wait for 100 records. Use an appropriate timeout or reduce `N`.

### 7.2. Estimating Count by Size

With an average body of `2 KiB`, a `256 KiB` budget holds about 128 bodies before overhead; a batch of `N=100` will typically flush by count first. If the average body is `16 KiB`, a 256 KiB buffer holds only about 16 bodies, so the byte condition triggers sooner.

Relying on **averages** is not safe enough: also measure message size percentiles (`p95`, `p99`) and maximum allowed size. A few abnormally large messages can flush batches very early or trigger broker size limits.

### 7.3. Estimating Consumer Memory

An approximate formula to visualize risk is:

\[
\text{unacked body bytes} \lesssim
\text{consumer concurrency} \times
\text{prefetch} \times
\text{max body size}
\]

For example, 4 consumers, prefetch 100, and max body size 32 KiB gives roughly `12.5 MiB` **for bodies alone**. In reality, add Java/AMQP overhead, copies, headers, lists, deserialized objects, and database buffers. This is not a hard heap quota, but a way to see why raising concurrency, prefetch, and message size simultaneously can trigger memory spikes.

### 7.4. Trade-Off Selection Matrix

| Goal | Configuration direction | Trade-offs to measure |
| --- | --- | --- |
| Lower latency | Lower `N`, lower timeout | More small batches, higher network/DB overhead |
| Higher throughput | Moderately raise `N`, improve bulk write efficiency | Higher wait latency and per-batch processing time |
| Lower memory | Lower `B` on producer, cap item size, lower prefetch | More publish calls or lower concurrent message count |
| Limit one failure's impact on other events | Smaller batches, idempotent processing, error classification | Less batch processing cost savings |
| Absorb bursts | Controlled prefetch and concurrency, monitor queue depth | Can increase unacked messages and DB pressure |

**Pragmatic starting point:** lock down per-item size limits and latency targets first, then raise `N` based on real benchmarks. Never max out all parameters just because a short throughput test looked good.

## 8. ACK, Retry, DLQ, and Reliability per Batch Type

### 8.1. Producer Batch: One Physical Frame, Multiple Logical Events

`SimpleBatchingStrategy` packs multiple events into one physical AMQP message using its own framing format. The broker cannot ACK or dead-letter individual logical events inside a physical message the way it handles normal messages.

Consequences:

- The broker confirms receipt of the **physical message** once the batch is published; that is not 100 separate confirmations for 100 events.
- If the physical message is rejected and routed to a DLQ, the entire batch payload is moved via the dead-letter mechanism.
- If one logical fragment fails, retrying may drag healthy fragments along with it.
- To replay individual events, you must unpack the batch in the application, identify the failed event, and republish in a controlled manner.

Additionally, messages in the producer buffer prior to flushing **are not in RabbitMQ yet**. If the application crashes, RabbitMQ cannot recover unpublished events. Where zero data loss is required, consider a transactional outbox or durable persistence before feeding the aggregator, then confirm publication at the actual physical unit.

### 8.2. Consumer Batch: Multiple Deliveries, One Listener Invocation

In consumer batching, invoking the listener with a list **does not turn** source messages into a single physical message. However, in batch processing, an error from one element typically causes the **entire batch listener invocation** to fail. Exact broker ACK/reject/requeue behavior depends on the container, acknowledgment mode, transactions, and error handler.

With `AcknowledgeMode.AUTO`, processing is only considered successful when the listener finishes without throwing an exception. If a batch contains one invalid event, possible approaches include:

1. Fail and route the batch into the designed retry/DLQ pipeline, then use inspection tools to triage.
2. If events can be processed independently, record per-event outcomes/idempotency, persist failed items to durable storage, and finish the batch successfully **only after** every item has a recorded outcome or reliable error record.
3. For workflows requiring per-item ACK/reject, evaluate per-message processing or design a verified manual ACK mechanism instead of assuming default batch listeners support it.

In particular, `defaultRequeueRejected(false)` is unsafe if the queue has **no DLX/DLQ** or final error-handling policy. The topology example in section 4 declared a terminal DLQ to prevent failed messages from being dropped without a trace.

### 8.3. Do Not Turn Batching into Synchronous Request–Reply

Batch listeners do not usually have a 1:1 relationship between **one listener invocation** and **one reply** per input message. Do not assume a `@RabbitListener` accepting `List<...>` can return an object and have RabbitMQ automatically fan it out into corresponding replies. For request–reply requiring per-message correlation, design an explicit contract and reply path.

## 9. Monitoring to Verify Threshold Suitability

Setting fixed numbers without measurement allows latency, memory, or DLQs to creep upward unnoticed. Track:

| Metric | Why it matters |
| --- | --- |
| `batch_items_count` at p50/p95/p99 | Do batches usually fill by count or flush early? |
| `batch_body_bytes` at p50/p95/p99 | Is B too small, too large, or seeing outliers? |
| `batch_wait_ms`, `batch_processing_ms` | Distinguish collection wait time from bulk write time |
| `flush_reason=count/bytes/timeout/manual` (if instrumented at producer) | Identify which threshold triggers most often |
| `queue_depth`, `messages_unacked`, `redelivered` | Detect slow consumers or retry loops |
| `consumer_heap`, GC pauses, scheduler backlog | Spot memory pressure or delayed flushes |
| `publish_confirm_failures`, `publisher_returns` | Catch physical message send/routing failures |
| `dlq_count`, DLQ message age | Spot poison batches and unhandled replays |
| Duplicate event count by `eventId` | Verify idempotency when batches are redelivered |

Every measurement should distinguish **RabbitMQ physical messages** from **logical events**. For example, a metric reading "5 messages published" might actually be 5 physical batches containing 500 logical events. Never compare two counts without converting to the same unit.

## 10. Scenarios to Test Count, Byte, and Time Limits

You do not need massive load tests right away. Test each batch flush mechanism in an isolated environment while watching both logs and RabbitMQ metrics.

### Scenario 1 — Producer Flushes on Count

Set `SimpleBatchingStrategy(5, 256 * 1024, 10_000)`. Publish 5 small messages with the same exchange/routing key in a short span. Expect one physical batch to appear without waiting 10 seconds. Verify at the listener that the logical element count is 5 when receiving in batch mode.

### Scenario 2 — Producer Flushes Near Byte Threshold

Set `batchSize=100`, `bufferLimit=16 KiB` and send messages around 6 KiB/body. When adding a new message would exceed the budget, a partial batch flushes even before reaching 100 items. Measure actual payload bytes; do not assume JSON size equals Java object size.

### Scenario 3 — Producer Flushes on Timeout

Set `batchSize=100` and `timeout=1,000 ms`, send 3 messages, then stop sending. Expect the partial batch to be emitted after the corresponding idle period, subject to scheduling jitter. Next, try a trickling stream with gaps shorter than the timeout to see how idle timeout differs from a "deadline from the first message."

### Scenario 4 — Consumer Flushes a Partial Batch

Use a regular producer and configure the consumer with `batchSize=10`, `receiveTimeout=300 ms`, `batchReceiveTimeout=1,500 ms`. Send 3 messages and stop. Expect the listener to be invoked with a batch **smaller than 10** instead of waiting forever. Then send a stream spaced 100–200 ms apart to observe the overall collection time cap in action.

### Scenario 5 — Byte Limit at the Bulk Write Layer

Have the listener receive messages with varying body sizes, then split them via `BoundedBatchChunks.split(batch, 25, 128 * 1024)`. Verify every chunk has at most 25 items and total body bytes at most 128 KiB. Send a message whose body exceeds 128 KiB to verify the error policy, DLQ, and logging.

### Scenario 6 — Mid-Batch Error and Redelivery

Have the bulk writer persist the first chunk successfully but throw an exception on a subsequent chunk. Observe ACK/requeue/DLQ on the active container. Replay the data to verify that unique keys or UPSERTs prevent duplicate side effects. This test is mandatory whenever each event has business side effects.

### Scenario 7 — Stopping the Application with a Partial Producer Batch

Send fewer items than count/bytes and stop the process before timeout. Test both a graceful shutdown with `flush()` and an abrupt crash; distinguish data that reached the broker from data left only in heap. If data loss is unacceptable, add durable persistence rather than relying on timers.

### Scenario 8 — Combining Producer Batching with Consumer Batching

Intentionally produce 4 physical messages, each containing 10 fragments; use a container that aggregates multiple deliveries. Measure the `List` size at the listener and confirm you cannot treat `batchSize=4` as "at most 4 events." Choose one batching approach or apply an extra processing limit on the de-batched list.

## 11. Common Configuration Mistakes

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Setting only `batchSize`, ignoring individual message sizes | A batch with few items can still be huge | Cap per-body size, set `bufferLimit` on producer batching, and check broker limits |
| Treating producer `timeout` as an absolute deadline | Messages can wait longer than expected under steady arrivals | Understand idle timeout, measure actual age, design explicit deadlines for strict SLAs |
| Omitting `batchReceiveTimeout` when a consumer collection deadline is needed | Trickling message streams can drag out batch collection | Use a supported version and set an appropriate cap |
| Setting `prefetchCount` too high | Memory/unacked count scales with consumer count | Estimate resources and benchmark |
| Using producer batching and consumer batching together while only measuring `batchSize` | Unexpectedly large logical event counts at the listener | Measure fragment count after de-batching; separate limits across layers |
| Assuming each fragment has its own ACK | Batch-wide retry/DLQ causes duplicates | Design idempotency and know physical message boundaries |
| Calling `flush()` and assuming durable persistence | Crashes/network errors can still lose events | Use publisher confirms/returns and a durable source/outbox when needed |
| No DLQ when rejecting batches | Messages can be discarded without investigation | Configure a terminal DLQ and monitor it |
| Splitting chunks with a non-idempotent writer | Retries can double-write earlier chunks | Use idempotency keys/unique constraints |
| Stuffing entire payloads/metadata into headers | Bloated headers and poor observability | Keep payloads in the body; keep only small necessary metadata in headers |

## 12. Checklist for Applying in a Spring AMQP System

Before deploying, confirm:

- [ ] Identified whether batching happens at producer, consumer, or both; tracked **physical message** and **logical event** counts.
- [ ] Selected `N` based on throughput and an acceptable retry batch size.
- [ ] Enforced **per-message size limits** and an appropriate total-byte limit at the chosen layer.
- [ ] Understood producer `timeout` as an idle condition; understood consumer `receiveTimeout`/`batchReceiveTimeout` and Spring AMQP version support.
- [ ] Producer has a scheduler for flush timeouts and shutdown/crash handling aligned with data-loss requirements.
- [ ] Did not assume per-fragment headers remain independent inside a producer batch.
- [ ] Estimated and tested `prefetch`, concurrency, heap, and unacked message count.
- [ ] Bulk writer is idempotent; a single failing record neither causes infinite retries nor silently loses the whole batch.
- [ ] DLX/DLQ, retry budget, and publisher confirms/returns are aligned with physical message boundaries.
- [ ] Metrics exist for item count, bytes, wait time, processing time, flush reason, redeliveries, and DLQ age.

## 13. Conclusion

In **SPRING_AMQP**, batch limits are a balance among **throughput, latency, memory, and error blast radius**. On the producer, `SimpleBatchingStrategy` flushes when reaching item count, exceeding the byte budget, or expiring an idle interval; remember that data prior to publishing still resides in application memory. On the consumer, `SimpleRabbitListenerContainerFactory` aggregates deliveries using `batchSize`, `receiveTimeout`, and `batchReceiveTimeout`; byte limits for the bulk-write step must be designed separately.

A reliable configuration always answers four questions: *Where is the batch formed? When is it flushed? How many messages does one failure affect? And how do we prove no data is lost or duplicated?* When those questions have clear answers, batching truly enables RabbitMQ and Spring AMQP to process asynchronous workloads efficiently while remaining safe to operate, retry, and observe.

### Reference Documentation

- [Spring AMQP — Sending Messages, Batching](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP — @RabbitListener with Batching](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/batch.html)
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)

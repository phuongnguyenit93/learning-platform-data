# Evaluating Batching, Payload Compression, and JSON Conversion Cost

## 1. Why Evaluate All Three Techniques Together?

In a **Spring AMQP + RabbitMQ** system, producers publish events to an exchange via `RabbitTemplate`, the broker routes them to queues via bindings, and `@RabbitListener` processes them asynchronously. As traffic grows, three suggestions routinely come up: **message batching**, **payload compression**, or **optimizing JSON serialization**. None of them is automatically faster in every situation:

- Batching reduces **AMQP publishes/physical deliveries** and per-event overhead, but adds producer-side waiting time and widens failure blast radius.
- Gzip compression shrinks transmitted/stored bytes when payloads are large enough and repetitive, yet costs CPU and memory allocations for compression/decompression.
- JSON offers cross-language integration and schema flexibility, yet encoding/decoding, object allocations, and type mapping have overhead; swapping converters may improve only a small slice of total processing time.

The real goal is not "largest batch" or "highest compression", but **meeting target throughput and latency within CPU, RAM, network, reliability, and operational budgets**.

Consider a shipping service consuming `shipment.requested` events:

~~~text
Order Service
   |
   | Java DTO -> JSON byte[]
   |      -> (optional) batch
   |      -> (optional) gzip
   v
RabbitTemplate / BatchingRabbitTemplate
   |
   v
RabbitMQ exchange -- binding --> queue
                                  |
                                  v
                         (optional) gunzip
                                  |
                             de-batching
                                  |
                              JSON parse
                                  |
                             @RabbitListener
                                  |
                                  v
                        Database / business task
~~~

**After this lesson**, you will be able to:

1. Distinguish **producer batching**, **consumer batching**, and **batch ACK** in Spring AMQP.
2. Explain the order **JSON → batching → gzip** and **gunzip → de-batching → JSON**.
3. Configure `BatchingRabbitTemplate`, `SimpleBatchingStrategy`, `GZipPostProcessor`, `GUnzipPostProcessor`, and version-appropriate JSON converters.
4. Build controlled benchmarks with warm-up, adequate sample sizes, and trustworthy end-to-end measurements.
5. Interpret throughput, p95/p99 latency, CPU, GC, heap, network, and backlog metrics; find the break-even point for compression.
6. Make optimization decisions while keeping publisher confirms, retries, DLQ, idempotency, and recovery intact.

> Any numbers in this lesson are **illustrative inputs for designing experiments**, not measured benchmark results. Never claim "batching speeds up by x" or "gzip saves y%" without measuring on your real broker, payloads, and infrastructure.

## 2. Three Types of Batching That Are Easily Confused

### 2.1. Producer Batching: Many Events into One Delivery

`BatchingRabbitTemplate` subclasses `RabbitTemplate`. It buffers messages per a `BatchingStrategy` and sends when a batch fills or times out. `SimpleBatchingStrategy` takes:

| Parameter | Meaning | Impact |
| --- | --- | --- |
| `batchSize` | Max logical messages before emitting a full batch. | Higher values usually cut physical publishes under heavy load, but can increase wait time under light load. |
| `bufferLimit` | Byte limit of the batch; emits a partial batch before adding a message that would exceed it. | Prevents buffers from growing too large; **not a hard cap for a single oversized message**. |
| `timeout` | Wait interval to release a partial batch when too few messages arrive. | Caps wait latency under normal operation; schedulers and infrastructure faults can still affect it. |

`SimpleBatchingStrategy` supports **one exchange/routing-key pair at a time**. Do not treat it as an arbitrary aggregator for events targeting many different routing keys; multi-destination batching requires a dedicated strategy/producer design and testing.

A batch is packed as:

~~~text
Logical event #1 (JSON) -> [4-byte length][JSON bytes #1]
Logical event #2 (JSON) -> [4-byte length][JSON bytes #2]
Logical event #3 (JSON) -> [4-byte length][JSON bytes #3]

AMQP physical message body:
[len1][json1][len2][json2][len3][json3]
header: springBatchFormat = lengthHeader4
~~~

On receipt, the Spring container uses this header to **de-batch**, typically invoking the listener once per logical event. The broker **does not know** three logical events sit inside; RabbitMQ sees only **one physical delivery**.

**Costs and trade-offs:**

- Fewer physical publishes, at the cost of a **4-byte length prefix** per fragment, the batch header, and assembly/splitting overhead.
- Unflushed batches sit in producer RAM; if the process dies **before flush/publish**, unsent events can be lost without an outbox.
- If one fragment triggers an error/rejection, **the entire physical batch** may be rejected/requeued/dead-lettered, causing valid events to be reprocessed.
- Publisher confirms (when enabled) apply to the **physical batch** publish, not independently per logical event.
- Physical message metadata may be drawn from **the first element in the batch**. Do not rely on each fragment's `messageId` or header surviving as an independent contract; put `eventId` in the logical payload or envelope.

### 2.2. Consumer Batching: Grouping Physical Deliveries for Combined Processing

`SimpleMessageListenerContainer` offers `consumerBatchEnabled=true`, `batchSize`, and `batchReceiveTimeout`/`receiveTimeout` to group **individually broker-delivered messages** into a consumer-side batch. This differs from producer batching.

Example:

~~~text
Producer publish: msg A, msg B, msg C (3 AMQP deliveries)
Broker stores:     A | B | C
Consumer batch:    [A, B, C] -> one @RabbitListener(List<...>) call
~~~

Consumer batching does not reduce publishes received by the broker, yet it can reduce method invocations, transaction counts/DB round-trips, or downstream overhead. When a consumer receives a producer-created batch, it can de-batch into logical events and feed them into a consumer batch; **the List size can exceed `batchSize`**, which counts collected physical deliveries.

### 2.3. Batch ACK Differs from a Batch Listener

`SimpleMessageListenerContainer.setBatchSize(...)` also affects how ACKs/transactions are batched when using `AcknowledgeMode.AUTO` and matching container settings. That is a separate optimization axis—it does not automatically turn `@RabbitListener(String payload)` into `@RabbitListener(List<...>)` and does not alter producer publish counts.

| Technique | Cuts Physical Publishes? | Cuts Listener Calls? | ACK/Retry Scope |
| --- | --- | --- | --- |
| Producer batching | **Yes**, when batches accumulate multiple events. | Not by default: the container may unpack and invoke per event. | Can apply to the whole physical batch. |
| Consumer batching | No. | Yes, passes multiple deliveries into one `List` call. | Applies to collected deliveries per container/ACK mode. |
| Batch ACK / container transaction | No. | Not necessarily. | Defers ACK/commit across a group of deliveries; must weigh duplicates/redeliveries. |

**Never compare a "producer batch" benchmark against a "consumer batch" benchmark and call both the same optimization.**

## 3. Compression: Where Does Gzip Run?

Spring AMQP provides `MessagePostProcessor`, notably:

- `GZipPostProcessor` compresses the body and sets/updates `contentEncoding` and related metadata.
- `GUnzipPostProcessor` decompresses the body on the receiving side.
- `RabbitTemplate.setBeforePublishPostProcessors(...)` runs **right before publishing**.
- Listener containers provide `addAfterReceivePostProcessors(...)` or equivalent setters to run **after receiving**, prior to listener invocation.

**Crucial point:** with `BatchingRabbitTemplate`, `beforePublishPostProcessors` runs **after the batch is assembled**. Therefore:

~~~text
Producer batching + gzip (proper order):
  DTO1 --> JSON1 --+
  DTO2 --> JSON2 --+--> [len1][JSON1][len2][JSON2] --> gzip --> publish
  DTO3 --> JSON3 --+

Consumer:
  RabbitMQ delivery --> gunzip --> de-batching --> JSON decode --> listener
~~~

This differs from "compress each JSON then concatenate". For a batch sharing many identical JSON keys, **gzipping the whole batch exploits cross-event repetition** better than per-event gzip. Conversely, it allocates/decompresses the entire physical batch at once and a compression error affects the whole batch.

**Do not misapply `RabbitTemplate.setAfterReceivePostProcessors` to handle `@RabbitListener` decompression:** the template setter applies to receiving **through `RabbitTemplate` itself** (polling/receive). For asynchronous listeners, attach the decompressor to the **listener container**.

### 3.1. Content Encoding Is Part of the Producer–Consumer Protocol

If the producer compresses while the consumer skips decompression, the JSON converter receives binary gzip bytes and throws a parse error. If the consumer tries to decompress **twice**, that fails too. Every producer and consumer on a queue must agree on:

- Compression algorithm: gzip or uncompressed.
- `contentEncoding`, `contentType`, converter, and post-processor ordering.
- Spring AMQP version differences in `contentEncoding` delimiters when multiple encodings are chained.
- Maximum **decompressed** message size limits to guard against oversized payloads and decompression bombs.

Since Spring AMQP 2.2.12, the default delimiter between `contentEncoding` tokens is `", "` rather than `":"` in 2.2.11 and earlier. If a newer producer talks to a very old consumer, configure a compatible delimiter or upgrade the consumer; never benchmark a broken decompression pipeline.

By default `GZipPostProcessor` may **reuse and mutate `MessageProperties`** to reduce allocation cost; if you keep a reference to the original message for comparison/correlation, consider `copyProperties=true` (available since 2.1.5).

### 3.2. When Is Gzip Typically Helpful?

| Payload | Potential Byte Savings | Cost / Risk |
| --- | --- | --- |
| Short JSON 100–300 B | Usually minimal; gzip headers/CPU can make total size larger. | Higher latency and allocations. |
| Medium JSON a few KB, repeated field names/text | Often compresses reasonably well. | Measure CPU and p99. |
| Large JSON tens of KB, repetitive structured text | Can reduce network traffic substantially. | RAM/GC/decompression cost, queue/memory limits. |
| Already compressed bytes (JPEG, PNG, ZIP, MP4) | Usually negligible savings. | Almost pure CPU and framing overhead. |
| AEAD-encrypted ciphertext | Typically incompressible. | Do not compress after encryption; evaluate size-leakage risks before compressing prior to encryption. |
| High-entropy random/binary data | Low or negative benefit. | Skip gzip or enforce a measured threshold. |

**Never proclaim a universal rule like "gzip above 1 KB is always better".** The break-even point shifts with CPU speed, payload shape, bandwidth, network latency, instance type, and Java allocation behavior.

## 4. JSON Conversion: Measuring the Converter's Real Work

In Spring AMQP, `MessageConverter` turns Java objects into AMQP `Message`s and back. For JSON this usually follows:

~~~text
Producer Java object
   |
   v
Jackson serialize -> UTF-8 bytes
   |
   v
MessageProperties + JSON metadata
   |
   v
RabbitTemplate -> RabbitMQ

Consumer
   |
   v
bytes -> Jackson deserialize -> Java DTO
   |
   v
@RabbitListener(DTO)
~~~

Costs can include: object graph traversal, UTF-8 encoding/decoding, byte array/string/collection allocations, annotation/type mapping, metadata lookups, validation, and GC. If a consumer only needs a couple of fields from a huge payload, materializing the entire object graph can be wasteful.

### 4.1. Converter Version Notes

| Spring AMQP Line | Common JSON Converter | Notes |
| --- | --- | --- |
| **3.2.x** | `Jackson2JsonMessageConverter` (Jackson 2). | Common with Spring Boot 3.x; ensure trusted type mapping / inferred types. |
| **4.x** | `JacksonJsonMessageConverter` (Jackson 3). | Legacy `Jackson2JsonMessageConverter` deprecated in 4.0 along the migration path. |

Never compare two converters across **two different Spring Boot/JVM/broker stacks** and credit the converter change alone. Library and runtime differences also skew results.

**Security:** never enable Java native deserialization on untrusted data "for performance". For JSON, govern type headers, class mappings, and allowlists; never instantiate arbitrary classes from a sender-controlled header.

### 4.2. Three Milestones to Measure Independently

1. **Serialize cost:** `DTO -> byte[]` via Jackson inside one JVM, without touching RabbitMQ.
2. **Deserialize cost:** `byte[] -> DTO` using the consumer's exact configuration.
3. **End-to-end message cost:** from business event creation through publish, broker, listener, and database completion.

If JSON serialization accounts for only 3% of total pipeline CPU while the database takes 40 ms/message, making JSON twice as fast will barely move throughput. Use **profiling** (JFR, async-profiler, Micrometer tracing) to locate actual hotspots rather than guessing from JSON size.

## 5. Experiment Design: What to Measure and What to Hold Constant

### 5.1. Define Targets Before Benchmarking

A useful performance report should answer:

| Question | Metric | Unit |
| --- | --- | --- |
| How much business work is completed? | Logical events processed / second | events/s |
| How many publishes must the broker handle? | Physical AMQP publishes / second | publishes/s |
| How long does one event wait? | End-to-end p50/p95/p99 | ms |
| Is the producer bottlenecked? | Publisher confirm latency, pending confirms, batch waiting time | ms, count |
| Where is CPU spent? | CPU utilization, process CPU, JFR stack samples | %, core-ms/event |
| Does compression cut bytes? | Before/after gzip sizes, broker network I/O | bytes/event, bytes/s |
| Is the app generating heavy garbage? | Allocation rate, heap usage, GC pauses | bytes/event, ms |
| Are broker and consumers keeping up? | Queue ready/unacked, oldest message age, listener processing time | count, s, ms |
| Are failures amplified? | Requeues, DLQ, duplicates, retry attempts | count/rate |

**Throughput** must measure **completed logical business events**, not `convertAndSend()` calls or physical deliveries. A 50-event batch received by the broker is **one physical publish** containing **50 logical events**.

In a database-backed pipeline, track at least three latency intervals:

~~~text
T0 = business event created before JSON encoding
T1 = physical publish sent to broker (possibly after batch wait)
T2 = listener completes and writes business task
T3 = DB commit/ACK per processing contract

Producer-side   = T1 - T0
Broker+consumer = T2 - T1
Business E2E    = T3 - T0
~~~

Across separate processes/hosts, never subtract producer `System.nanoTime()` from consumer `System.nanoTime()`: separate JVMs have unrelated monotonic origins. Use synchronized clocks with reported skew, or distributed tracing/a benchmark controller measuring from one trusted clock; inside a **single JVM**, `System.nanoTime()` is right for elapsed durations.

### 5.2. A 2 × 2 Matrix for Batching and Gzip

Keep the JSON serializer, broker, concurrency, payloads, and ACK mode constant:

| Scenario | Producer Batching | Gzip | Purpose |
| --- | --- | --- | --- |
| A — baseline | No | No | Baseline cost of JSON + broker + consumer. |
| B — gzip | No | Yes | Isolated effect of per-message compression. |
| C — batch | Yes | No | Isolated effect of batching. |
| D — batch + gzip | Yes | Yes | Interaction between batching and whole-batch compression. |

Then pick one stable baseline (typically A or C) to **measure JSON conversion variants independently**: Spring Jackson converter, pre-serialized JSON `byte[]`, streaming parsers, or alternative serializers when contracts permit.

**Never claim "JSON converter X is faster" if payload schema, compression, queue type, and concurrency changed at the same time.** Each experiment must vary one factor deliberately or use an explicit factorial design.

### 5.3. Representative Datasets

Build payloads approximating production distributions rather than repeating one tiny string:

| Bucket | Illustrative Data | What It Tests |
| --- | --- | --- |
| Small | ~200 B, id/status/timestamp fields. | Gzip overhead, batching wait, and fixed costs. |
| Medium | ~2 KB, JSON with repeated keys and descriptions. | Network–CPU break-even point. |
| Large | ~32 KB, detailed line-item arrays. | Bandwidth, heap, GC, and queue memory. |
| Incompressible | High-entropy random/pre-compressed body bytes. | Worst case where gzip hurts. |
| Skewed | 90% small, 9% medium, 1% large (hypothetical mix). | Tail latency and `bufferLimit` behavior under outliers. |

These percentages are **hypothetical learning scenarios**, not real-world distributions. In your own system, extract a size histogram from production metrics **without storing sensitive data** and synthesize matching test datasets.

Give every event an independent `eventId`, timestamp, and checksum/expected outcome to verify **zero drops or duplicates**. With producer batching, never put a unique ID only in the physical message's AMQP header expecting the container to preserve it per fragment; keep IDs inside each logical event's JSON.

### 5.4. Rules for Fair Benchmarking

1. **Warm up the JVM** before recording (JIT, class loading, connection setup, consumer startup, JSON metadata caches).
2. **Identical hardware/broker/network** across variants. Log Java, Spring Boot, Spring AMQP, RabbitMQ versions, queue type, CPU/RAM, TLS, topology, and container limits.
3. Run **multiple iterations**, alternating or randomizing scenario order to cancel thermal drift, autoscaling, GC, or cache bias.
4. Use **sufficient measurement windows**, separating warm-up and cooldown; drain queues before each run or isolate per-run queues.
5. Compare both **open-loop workloads** (fixed arrival rate) and **closed-loop workloads** (send upon completion) if both capacity and latency matter. Closed-loop hides latency spikes when the system slows down.
6. Disable or record noise sources: debuggers, per-message console logging, shared CI load, heavy management polling, TCP resets, autoscaling.
7. Verify **zero data loss**: total sent events, committed events, duplicates, and DLQ counts must reconcile by `eventId`.
8. Keep persistence/ACK/confirm settings identical; never "speed up" by disabling durability in one variant and comparing it to a durable baseline.

If incoming load exceeds processing capacity, apparent ingress throughput can look high while the queue builds backlog. **An experiment is incomplete** until queue drain is measured and every logical event is accounted for as completed or failed.

## 6. Spring AMQP Setup: Comparing Four Scenarios

This example uses **Java 17**, **Spring Boot 3.x + Spring AMQP 3.2.x** (Jackson 2). On Spring AMQP 4.x, replace `Jackson2JsonMessageConverter` with `JacksonJsonMessageConverter` (Jackson 3) and check matching starters/dependencies.

### 6.1. Maven Dependencies

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

To export Prometheus metrics, add the compatible Prometheus registry and secure actuator endpoints properly. For Java Flight Recorder (JFR), the JDK provides built-in support without extra Spring dependencies.

### 6.2. Topology: Four Isolated Queues

Use a **direct exchange** so each scenario has **its own queue**, preventing listeners from competing for the same messages:

~~~java
// PerformanceTopology.java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class PerformanceTopology {
    public static final String EXCHANGE = "perf.events.x";
    public static final String PLAIN = "perf.plain.q";
    public static final String GZIP = "perf.gzip.q";
    public static final String BATCH = "perf.batch.q";
    public static final String BATCH_GZIP = "perf.batch.gzip.q";

    @Bean
    Declarables performanceDeclarables() {
        DirectExchange exchange =
                new DirectExchange(EXCHANGE, true, false);

        Queue plain = QueueBuilder.durable(PLAIN).build();
        Queue gzip = QueueBuilder.durable(GZIP).build();
        Queue batch = QueueBuilder.durable(BATCH).build();
        Queue batchGzip = QueueBuilder.durable(BATCH_GZIP).build();

        Binding p = BindingBuilder.bind(plain).to(exchange).with("plain");
        Binding g = BindingBuilder.bind(gzip).to(exchange).with("gzip");
        Binding b = BindingBuilder.bind(batch).to(exchange).with("batch");
        Binding bg = BindingBuilder.bind(batchGzip)
                .to(exchange).with("batch.gzip");

        return new Declarables(exchange,
                plain, gzip, batch, batchGzip, p, g, b, bg);
    }
}
~~~

In production, manage topology and queue lifecycles via standard operational practices. In benchmarks, ensure all four queues start in identical states; if testing persistence, keep quorum/classic queue types identical across scenarios.

### 6.3. JSON Event Type

~~~java
// PerfEvent.java
public record PerfEvent(
        String eventId,
        String customerGroup,
        String description,
        long createdEpochMillis) {
}
~~~

`eventId` serves as the logical event ID; `customerGroup` should take values from a small non-sensitive set rather than putting raw customer IDs in metric tags. Timestamps alone cannot measure cross-host latency accurately if clocks drift; add tracing if needed.

### 6.4. Configuring RabbitTemplate, Batching, and Gzip

~~~java
// PerformanceProducerConfig.java
import org.springframework.amqp.rabbit.batch.SimpleBatchingStrategy;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.BatchingRabbitTemplate;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.postprocessor.GZipPostProcessor;
import org.springframework.beans.factory.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Configuration(proxyBeanMethods = false)
public class PerformanceProducerConfig {

    @Bean
    Jackson2JsonMessageConverter perfJsonConverter() {
        return new Jackson2JsonMessageConverter();
    }

    @Bean("perfBatchScheduler")
    ThreadPoolTaskScheduler perfBatchScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(1);
        scheduler.setThreadNamePrefix("perf-batch-");
        // Spring initializes and shuts down the scheduler with the bean lifecycle.
        return scheduler;
    }

    @Bean("perfPlainPublisher")
    RabbitTemplate plain(ConnectionFactory connectionFactory,
                         Jackson2JsonMessageConverter perfJsonConverter) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMessageConverter(perfJsonConverter);
        return template;
    }

    @Bean("perfGzipPublisher")
    RabbitTemplate gzip(ConnectionFactory connectionFactory,
                        Jackson2JsonMessageConverter perfJsonConverter) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMessageConverter(perfJsonConverter);
        template.setBeforePublishPostProcessors(new GZipPostProcessor());
        return template;
    }

    @Bean("perfBatchPublisher")
    BatchingRabbitTemplate batch(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter perfJsonConverter,
            ThreadPoolTaskScheduler perfBatchScheduler) {
        var strategy = new SimpleBatchingStrategy(
                20,          // max 20 events/physical batch
                128 * 1024,  // 128 KiB bufferLimit
                50);         // timeout 50 ms

        var template = new BatchingRabbitTemplate(
                connectionFactory, strategy, perfBatchScheduler);
        template.setMessageConverter(perfJsonConverter);
        return template;
    }

    @Bean("perfBatchGzipPublisher")
    BatchingRabbitTemplate batchGzip(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter perfJsonConverter,
            ThreadPoolTaskScheduler perfBatchScheduler) {
        var strategy = new SimpleBatchingStrategy(20, 128 * 1024, 50);
        var template = new BatchingRabbitTemplate(
                connectionFactory, strategy, perfBatchScheduler);
        template.setMessageConverter(perfJsonConverter);

        // Important: runs on the PHYSICAL batch after assembly.
        template.setBeforePublishPostProcessors(new GZipPostProcessor());
        return template;
    }
}
~~~

`batchSize=20`, `bufferLimit=128 KiB`, and `timeout=50 ms` are **initial experimental values**, not production recommendations. Vary each parameter and also track p95/p99 latency and producer memory.

**Routing note:** each `BatchingRabbitTemplate` above targets a single exchange/routing-key pair during the benchmark. To avoid contention and mixups, **do not share one `BatchingRabbitTemplate` across threads constantly changing routing keys** without verifying batching strategy and serialization behavior.

**Unfinished send warning:** `BatchingRabbitTemplate.convertAndSend()` may return as soon as the event enters the **in-memory buffer**, before reaching the broker. At the end of each test, call `flush()` on batching templates, then **wait for consumers to process every logical event** and reconcile results.

### 6.5. Scenario-Selecting Publisher

~~~java
// PerfPublisher.java
import org.springframework.amqp.rabbit.core.BatchingRabbitTemplate;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class PerfPublisher {
    private final RabbitTemplate plain;
    private final RabbitTemplate gzip;
    private final BatchingRabbitTemplate batch;
    private final BatchingRabbitTemplate batchGzip;

    public PerfPublisher(
            @Qualifier("perfPlainPublisher") RabbitTemplate plain,
            @Qualifier("perfGzipPublisher") RabbitTemplate gzip,
            @Qualifier("perfBatchPublisher") BatchingRabbitTemplate batch,
            @Qualifier("perfBatchGzipPublisher")
            BatchingRabbitTemplate batchGzip) {
        this.plain = plain;
        this.gzip = gzip;
        this.batch = batch;
        this.batchGzip = batchGzip;
    }

    public void send(String scenario, PerfEvent event) {
        switch (scenario) {
            case "A" -> plain.convertAndSend(
                    PerformanceTopology.EXCHANGE, "plain", event);
            case "B" -> gzip.convertAndSend(
                    PerformanceTopology.EXCHANGE, "gzip", event);
            case "C" -> batch.convertAndSend(
                    PerformanceTopology.EXCHANGE, "batch", event);
            case "D" -> batchGzip.convertAndSend(
                    PerformanceTopology.EXCHANGE, "batch.gzip", event);
            default -> throw new IllegalArgumentException(
                    "Unknown scenario: " + scenario);
        }
    }

    public void flushBatches() {
        batch.flush();
        batchGzip.flush();
    }
}
~~~

During benchmarks, send to **one scenario at a time** or isolate resources/track total load to prevent cross-interference. Calling `flushBatches()` mid-measurement alters batch sizes and hides normal scheduler behavior; flush **only at the end of a test run** or in dedicated flush tests.

### 6.6. Listener Factory: Decompress Before De-Batching and JSON Decode

Queues A/C carry uncompressed bodies; B/D carry gzipped bodies. We use two distinct factories so **uncompressed messages never hit gunzip**:

~~~java
// PerformanceConsumerConfig.java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.postprocessor.GUnzipPostProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class PerformanceConsumerConfig {

    @Bean("perfPlainListenerFactory")
    SimpleRabbitListenerContainerFactory plainListenerFactory(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter perfJsonConverter) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(perfJsonConverter);
        factory.setConcurrentConsumers(2);
        // deBatchingEnabled defaults to true:
        // producer batch -> individual PerfEvents are delivered separately to the listener.
        return factory;
    }

    @Bean("perfGzipListenerFactory")
    SimpleRabbitListenerContainerFactory gzipListenerFactory(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter perfJsonConverter) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(perfJsonConverter);
        factory.setConcurrentConsumers(2);

        // GUnzip after receiving the physical delivery, before listener handling.
        // Uses Spring AMQP 3.x container customizer API.
        factory.setContainerCustomizer(container ->
                container.addAfterReceivePostProcessors(
                        new GUnzipPostProcessor()));

        return factory;
    }
}
~~~

**Why attach the decompressor to the container?** `@RabbitListener` receives messages via the **listener container**, not `RabbitTemplate.receive()`. Putting `setAfterReceivePostProcessors` only on the producer `RabbitTemplate` will not decompress listener messages.

Spring AMQP supports de-batching via `springBatchFormat=lengthHeader4`. On queue D, the container **decompresses** the physical delivery and splits the logical JSON fragments so the converter turns each into a `PerfEvent`. Verify this pipeline with real integration tests, especially when upgrading Spring AMQP or customizing `MessagePostProcessor`s.

### 6.7. Four Listeners Measuring the Same Event Type

~~~java
// PerformanceListeners.java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PerformanceListeners {
    private final MeterRegistry metrics;

    public PerformanceListeners(MeterRegistry metrics) {
        this.metrics = metrics;
    }

    @RabbitListener(
        queues = PerformanceTopology.PLAIN,
        containerFactory = "perfPlainListenerFactory"
    )
    public void onPlain(PerfEvent event) {
        received("A");
    }

    @RabbitListener(
        queues = PerformanceTopology.GZIP,
        containerFactory = "perfGzipListenerFactory"
    )
    public void onGzip(PerfEvent event) {
        received("B");
    }

    @RabbitListener(
        queues = PerformanceTopology.BATCH,
        containerFactory = "perfPlainListenerFactory"
    )
    public void onBatch(PerfEvent event) {
        received("C");
    }

    @RabbitListener(
        queues = PerformanceTopology.BATCH_GZIP,
        containerFactory = "perfGzipListenerFactory"
    )
    public void onBatchGzip(PerfEvent event) {
        received("D");
    }

    private void received(String scenario) {
        Counter.builder("perf.logical.listener.invocations")
                .tag("scenario", scenario)
                .register(metrics)
                .increment();
    }
}
~~~

In this example, the methods omit database/HTTP calls to **isolate messaging overhead** rather than representing real order processing. `perf.logical.listener.invocations` counts **method calls**, **not committed events**; retries can count a single event multiple times. In reliability tests, persist `eventId` into a durable sink/inbox and assert business side effects. Never add `eventId` as a Micrometer tag due to high cardinality.

If one scenario performs different work than another (e.g., A writes to a DB while D only increments a counter), throughput numbers are no longer comparable.

### 6.8. Enabling Batch Listeners to Evaluate Fewer Method Invocations

Scenarios A–D above vary only **producer batching and gzip**, while listeners still receive **one `PerfEvent` at a time**. To evaluate **consumer batching**, run an **independent** experiment:

~~~java
// Inside @Configuration, using a new benchmark queue.
@Bean("perfConsumerBatchFactory")
SimpleRabbitListenerContainerFactory consumerBatchFactory(
        ConnectionFactory connectionFactory,
        Jackson2JsonMessageConverter converter) {

    SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setMessageConverter(converter);
    factory.setBatchListener(true);
    factory.setConsumerBatchEnabled(true);
    factory.setBatchSize(20);
    return factory;
}
~~~

~~~java
@RabbitListener(
    queues = "perf.consumer.batch.q",
    containerFactory = "perfConsumerBatchFactory"
)
public void onMany(java.util.List<PerfEvent> events) {
    // Example: single database batch insert.
    // If an event fails, design explicit partial-failure/idempotency handling.
}
~~~

**Prerequisite:** `perf.consumer.batch.q` must be provisioned in tests before running this snippet; it is an **extension**, separate from queues A–D. In Spring AMQP 3.x, `consumerBatchEnabled=true` requires the listener to accept a `List`. The container manages de-batching accordingly; do not force `setDeBatchingEnabled(false)` in consumer-batch configs because producer batches must be unpacked to assemble logical records.

**Distinction:** to receive a single producer-created batch as a `List`, you can set `batchListener=true` **without** enabling `consumerBatchEnabled`. With `consumerBatchEnabled=true`, the container also aggregates **multiple individual physical deliveries**. Batch listeners should not be used directly for request–reply with a single ambiguous reply lacking per-event correlation.

## 7. Measuring JSON Cost Separately with JMH

In end-to-end benchmarks, network and broker overhead can mask codec cost. Use **JMH** to measure `DTO -> JSON bytes` and `JSON bytes -> DTO` inside the JVM on realistic payload structures.

### 7.1. Avoiding Classic Microbenchmark Pitfalls

- Do not write a manual `for` loop with `System.nanoTime()` and report ns/op: JIT dead-code elimination, GC, and warm-up skew numbers.
- Do not instantiate a new `ObjectMapper` on every serialize if production uses a singleton; that benchmarks initialization rather than steady-state codec speed.
- Do not run JMH concurrently with RabbitMQ load tests on a CPU-constrained host, as they contend for resources.
- Use **multiple JVM forks**, warm-up, and measurement iterations; track **allocation rate** to understand GC impact.
- Test diverse DTOs: flat records, nested objects, long lists, optional/null fields, and Unicode-heavy strings.

### 7.2. JMH Example

Declare `jmh-core` and annotation processor `jmh-generator-annprocess` (matching versions) in a **dedicated benchmark module**. Annotation processing setup differs across build tools; do not drop a JMH class into `src/main/java` expecting it to run seamlessly inside Spring Boot.

~~~java
// JsonCodecBenchmark.java - separate JMH module, using Jackson 2.
import com.fasterxml.jackson.databind.ObjectMapper;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class JsonCodecBenchmark {
    private final ObjectMapper mapper = new ObjectMapper();
    private final PerfEvent event = new PerfEvent(
            "event-42", "enterprise",
            "A representative shipment description with repeated fields",
            1_700_000_000_000L);
    private byte[] encoded;

    @Setup(Level.Trial)
    public void prepare() throws Exception {
        encoded = mapper.writeValueAsBytes(event);
    }

    @Benchmark
    public byte[] serialize() throws Exception {
        // Return value is consumed by JMH to prevent dead-code elimination.
        return mapper.writeValueAsBytes(event);
    }

    @Benchmark
    public PerfEvent deserialize() throws Exception {
        return mapper.readValue(encoded, PerfEvent.class);
    }
}
~~~

**Note:** the JMH benchmark above measures **Jackson `ObjectMapper` directly**, excluding Spring `MessageConverter`, `MessageProperties`, header type mapping, and `RabbitTemplate` overhead. To measure the converter itself, add a benchmark calling `toMessage(...)` and `fromMessage(...)` with realistic properties and type inference. Do not equate raw `ObjectMapper` numbers with "total Spring converter cost".

For streaming JSON parsers, check whether you actually need the **entire DTO** or only a subset of fields. If switching to a tree model or manual streaming parser, preserve identical validation and schema rules for a fair comparison.

### 7.3. When Does Changing Converters Pay Off?

If profiling reveals JSON consumes a major share of **producer/consumer CPU**, consider:

1. Reusing the configured `ObjectMapper` / `JacksonJsonMessageConverter` as a thread-safe singleton.
2. Avoiding intermediate JSON `String` creation followed by `getBytes`; serialize directly to UTF-8 bytes when possible.
3. Trimming redundant fields; measure both wire bytes and CPU.
4. Keeping DTOs/schemas lean with explicit type mappings; avoid complex polymorphic type resolution.
5. Extracting only required fields via streaming projection **while keeping data contracts intact**.
6. Evaluating alternative formats (Avro, Protobuf, etc.) **only when all producers/consumers support them**, factoring in migration/versioning and operational cost.

Do not blindly enable Afterburner/Blackbird or exotic Jackson modules based on hearsay; Java/Jackson/module accessibility compatibility varies by version. Benchmark and test with your real DTOs.

## 8. Analyzing Measurements: Throughput, Bytes, and Latency

### 8.1. Counting Logical vs. Physical Units

Let:

- `N` = completed **logical events**.
- `P` = **physical AMQP publishes**.
- `W` = body bytes sent through the broker during measurement.
- `T` = effective measurement duration (excluding warm-up, explicitly noting whether drain is included).

Metrics:

\[
\text{Logical throughput} = \frac{N}{T}
\]

\[
\text{Mean logical events per publish} = \frac{N}{P}
\]

\[
\text{AMQP body bytes per logical event} = \frac{W}{N}
\]

With batching, `N/P` approaches `batchSize` under heavy load, but stays lower if `timeout` or `bufferLimit` frequently flushes partial batches. With retries enabled, record `publish attempts`, `successful physical batches`, and `completed logical events` separately so retries are never conflated with completions.

### 8.2. Compression Ratio

For a single physical message:

\[
\text{Compression ratio} = \frac{\text{uncompressed bytes}}
                                  {\text{compressed bytes}}
\]

\[
\text{Size reduction} =
1-\frac{\text{compressed bytes}}{\text{uncompressed bytes}}
\]

**Structural illustration only** (not measured data): 20 JSON payloads of 2 KiB each packed with `lengthHeader4` produce roughly `20 × 2 KiB + 20 × 4 B` **before gzip**, excluding AMQP framing and metadata. Gzip can shrink this substantially if the 20 JSON objects share repeated keys/values; on random bytes, gzipped size can actually grow.

Note `W` counts only **body bytes** measured before publishing. **Real network bytes** include AMQP frame headers, heartbeats, confirms, TLS overhead, reconnects, and protocol traffic. Never label `W` as exact "bytes on the wire" without measuring at the network layer.

### 8.3. Batch Wait Latency

When arrival rates are low, a batch waiting to hit `batchSize` can stall nearly up to `timeout`. Example:

~~~text
batchSize = 20
timeout   = 50 ms

Message 1 enters buffer ---- waits 50 ms (if batch stays partial)
Messages 2, 3 ...       ---- wait less
Final batch             ---- emits on timeout or full condition
~~~

Even with zero broker delay, a message can suffer higher p99 solely from **waiting in the batch buffer**. Under steady high traffic, batches fill before the deadline; under bursty or sparse traffic, `timeout` often dominates tail latency.

**Never optimize on average latency alone:** p99 can degrade sharply even as throughput rises. Express SLOs as "99% of business events complete within X ms" or your domain-appropriate metric.

### 8.4. Gzip Break-Even Point

An approximate mental model:

\[
T_{\text{saved by network}}\approx
\frac{S_{\text{plain}}-S_{\text{gzip}}}
     {B_{\text{effective}}}
\]

\[
T_{\text{extra CPU}}=
T_{\text{compress}}+T_{\text{decompress}}+
T_{\text{additional allocation/GC}}
\]

If network savings are smaller than extra CPU time on a CPU-bound system, gzip slows the pipeline down. If network or broker I/O is the choke point, cutting bytes can raise throughput despite higher CPU. Because stages **overlap** in an asynchronous pipeline, treat these formulas as intuition only—base final decisions on end-to-end measurements.

## 9. Variables to Sweep During Tuning

### 9.1. BatchingStrategy

For sufficiently high-throughput workloads, sweep ranges rather than picking a single textbook number:

| Variable | Illustrative Sweep Range | What to Watch |
| --- | --- | --- |
| `batchSize` | 1, 5, 20, 50, 100 | Physical publishes/s, wait latency, broker CPU, reprocessed fragments on failure. |
| `bufferLimit` | 32 KiB, 128 KiB, 512 KiB | Actual batch sizes, peak heap, GC, broker frame sizes. |
| `timeout` | 5, 20, 50, 100 ms | p95/p99 under low or bursty traffic. |
| Producer threads | 1, 2, 4, 8 | Template/strategy contention, buffered message counts, publish rate. |
| Listener consumers | 1, 2, 4, 8 | Queue drain rate, processing order, DB contention. |
| `prefetch` | 10, 50, 200 | Unacked count, client memory, fairness, ACK speed. |

These values are **illustrative sweep points**, not default recommendations. High `prefetch` can raise throughput yet lets one consumer hoard unacked messages and widens duplicate replay on crash. Large `batchSize` can exceed broker frame/size policies if `bufferLimit` is misconfigured.

**Note:** `SimpleBatchingStrategy.bufferLimit` caps bytes of the **uncompressed batch**, and the Javadoc states this limit **does not apply to a single standalone message**. Reject or guard oversized single payloads with dedicated producer validation/size caps—do not rely on `bufferLimit` for protection.

### 9.2. Compression Threshold

Compare two policies:

**Policy X:** gzip every physical message. Simple, though potentially CPU-wasteful for tiny messages.

**Policy Y:** gzip only when the uncompressed physical body exceeds a tested threshold (e.g., 2 KiB, 4 KiB, or 8 KiB) with measured byte savings. This requires custom application logic—**it is not built into `GZipPostProcessor` automatically**.

Illustrative `MessagePostProcessor`:

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessagePostProcessor;
import org.springframework.amqp.support.postprocessor.GZipPostProcessor;

public final class LargeMessageGzipPostProcessor
        implements MessagePostProcessor {
    private final int minimumBytes;
    private final GZipPostProcessor compressor = new GZipPostProcessor();

    public LargeMessageGzipPostProcessor(int minimumBytes) {
        this.minimumBytes = minimumBytes;
    }

    @Override
    public Message postProcessMessage(Message message) {
        if (message.getBody().length < minimumBytes) {
            return message; // Do not alter contentEncoding.
        }
        return compressor.postProcessMessage(message);
    }
}
~~~

**Important detail to finish yourself:** if one queue carries both gzipped and uncompressed messages, the consumer must **inspect `contentEncoding`** and decompress only gzipped messages. Do not attach `GUnzipPostProcessor` unconditionally to mixed traffic without verifying your Spring AMQP version's exact behavior. Scenarios A–D above avoid this branch by separating queues.

Track how many messages were compressed, total bytes before/after, and CPU. Some payloads are large uncompressed yet shrink very little. If needed, profile compression ratios by event type rather than trial-compressing every message only to discard the compressed result.

### 9.3. JSON Converter and DTO Footprint

Compare three shapes:

1. **Typed DTO:** `@RabbitListener(PerfEvent)` via Spring's JSON converter.
2. **Raw bytes + ObjectMapper:** `@RabbitListener(org.springframework.amqp.core.Message)` calling `mapper.readValue(message.getBody(), PerfEvent.class)` inside the method.
3. **Projection/streaming:** parsing only needed fields while still enforcing schema validation.

With raw messages, conversion cost does not vanish—it merely shifts from Spring's converter into application code. **Never claim "raw bytes are faster" if you skipped JSON parsing or dropped validation.** Use identical DTOs, validation, and business sinks for valid comparisons.

When handling multiple event types, use controlled type mappings; never allow arbitrary class instantiation from headers just to save a few conversion lines.

## 10. Reliability: High Performance Must Never Mean Lost Data

### 10.1. Unsent Batches in RAM

Suppose `batchSize=100` and the producer has received 40 events so far. If the process is killed before scheduler timeout/flush, buffered events **can be lost** because the batch lives only in RAM. An HTTP 200 returned merely because `convertAndSend()` returned **does not confirm the message reached the broker**.

Safe design for critical workflows:

~~~text
DB transaction:
   update business row + insert outbox event(eventId)
                     |
                   COMMIT
                     |
             Outbox dispatcher
                     |
              JSON conversion
                     |
        BatchingRabbitTemplate (RAM buffer)
                     |
                  publish
                     |
              publisher confirm
                     |
             mark outbox success
~~~

If the dispatcher crashes at any point after DB commit, the event remains in the outbox. On restart, retries may publish duplicates if the prior confirm state was unknown. **Consumers need idempotency** keyed on `eventId`. Batching does not replace an outbox.

### 10.2. Confirms at the Physical Batch Level

One physical AMQP message carries multiple logical events. Broker publisher confirms report the status of the **physical batch publish**:

~~~text
Physical batch publish #41
  - evt-301
  - evt-302
  - evt-303
          |
          v
  publisher confirm ACK / NACK / timeout
~~~

**Do not** mark `evt-301`, `evt-302`, and `evt-303` as **business-processed** just because a confirm ACK arrived. In an outbox, track exact `eventId → physical batch` mappings and publisher confirm status; upon confirm ACK, events are only **broker accepted/published** per contract and still await consumer execution.

With `BatchingRabbitTemplate`, verify exact correlation/publisher confirm behavior for your **Spring AMQP version**: never assume every initial `convertAndSend` call produces an isolated per-event confirm callback immediately. Batching decouples the **physical confirmation unit** from individual logical events.

### 10.3. Rejecting One Fragment Can Affect the Entire Batch

Suppose a batch holds 19 valid events and 1 schema-invalid payload. After de-batching, the listener might process several fragments successfully before failing on the last one. **The broker only tracks the physical delivery**, so one NACK/reject for the batch can requeue or dead-letter all 20 events.

When the batch retries:

- Events already committed to the DB may be delivered again.
- Non-idempotent consumers trigger duplicate tasks, payments, or emails.
- With `defaultRequeueRejected=true`, a single poison record can trap the whole batch in an infinite requeue loop.
- Without requeue, **the entire physical batch**—including valid events—can land in the DLQ.

**Choose policies suited to your business:**

1. Use an inbox unique `eventId`, business operation ID, or database constraint to absorb duplicates.
2. Separate transient vs. permanent errors; enforce bounded retries and backoff.
3. When strict per-event failure isolation is required, consider **skipping producer batching** or routing individual bad records to a dedicated failure store/queue safely.
4. For batch listeners needing "partial success", persist per-event completion explicitly; do not assume broker ACKs can selectively acknowledge individual fragments of one physical message.
5. Measure the **duplicate amplification factor** on faults: logical events reprocessed per physical batch failure.

### 10.4. Compression and the DLQ

A DLQ can contain **gzipped physical message bodies** with batch metadata. Redrive and replay tools must decompress and de-batch in the exact right order before inspecting broken fragments.

If an operations script decompresses a message and republishes it **while keeping `contentEncoding=gzip`**, consumers may try to gunzip it again and fail. When changing routing keys, check header/routing rules as well. Never edit bodies or headers ad-hoc without testing against real consumers.

Enforce a **decompressed size cap** so a small compressed payload cannot expand into gigabytes of memory. Encrypting sensitive payloads and compressing are distinct concerns; never compress already-encrypted payloads expecting meaningful savings.

## 11. Observing Bottlenecks and Avoiding Misleading Metrics

### 11.1. Application Metrics

Illustrative custom metrics (application-defined names, not built-in RabbitMQ names):

| Metric | Suggested Dimensions | What to Understand |
| --- | --- | --- |
| `perf.logical.events.sent` | scenario, event_type | Events submitted for sending; not necessarily broker-accepted. |
| `perf.physical.batches.published` | scenario | Physical publishes actually executed (requires proper hook). |
| `perf.batch.fill_ratio` | scenario | Mean actual fragments per batch / `batchSize`. |
| `perf.batch.wait.duration` | scenario | Time a fragment sits in the producer buffer. |
| `perf.gzip.input_bytes`, `output_bytes` | scenario | Body byte reduction before vs. after gzip. |
| `perf.json.serialize.duration` | serializer, payload_size_group | CPU/latency of JSON encoding. |
| `perf.json.deserialize.duration` | serializer, payload_size_group | Decoding and allocation cost. |
| `perf.logical.events.completed` | scenario | Events completing work per business contract. |
| `perf.e2e.latency` | scenario, payload_size_group | p50/p95/p99 from event creation to completion. |
| `perf.duplicates.detected` | scenario | Times consumers encounter an already-processed `eventId`. |

**Never put high-cardinality `eventId`, `orderId`, raw payloads, or customer IDs into metric tags.** Those belong in logs/traces or reconciliation tables with proper access controls.

### 11.2. RabbitMQ and Host Metrics

When the producer speeds up while `messages_ready` climbs steadily, **ingress throughput is not end-to-end throughput**. Monitor:

- RabbitMQ publish/deliver/ACK rates, physical queue depth, and consumer count.
- `messages_unacknowledged`, prefetch, and listener processing latency.
- RAM, disk usage, resource alarms, and connection blocked / flow control.
- Network RX/TX, TCP retransmissions, and TLS overhead if enabled.
- Producer/consumer CPU, GC pauses, heap allocation, thread contention, and DB waits.

Because batching shrinks physical message counts, RabbitMQ's `deliver/get` rate may **drop** even as logical events/s **increase**. Never read deliveries/s alone as proof the system is doing less work.

### 11.3. Interpreting Common Signals

| Observed Signal | Hypothesis | Next Check |
| --- | --- | --- |
| Batching raises throughput, but p99 spikes | Flush/timeout wait, buffer contention, oversized batches. | Measure per-event batch wait; lower `batchSize`/`timeout`. |
| Gzip cuts network bytes, but producer CPU hits ~100% | Compression is CPU-bound. | Test payload threshold, lower compression level, scale CPU. |
| Gzip saves very few bytes | Small/high-entropy/already-compressed payloads. | Measure size histogram by message type; disable gzip for those groups. |
| Jackson parsing dominates CPU | Huge DTOs, converter config, heavy allocations. | JFR/JMH, trim payload, inspect inferred types/mappings. |
| Queue depth climbs as batch size increases | Consumer bottlenecked or slow ACKs/DB. | Measure consumer service time, prefetch, and unacked. |
| Occasional long GC pauses | Batch buffers, gzip byte arrays, DTO allocations. | Allocation profiling, heap, batch size, GC logs. |
| Producer "finished sending", listener missing events | Unflushed batch, scheduler delay, broker/consumer lag. | Flush at run end, wait for drain, check confirms. |
| After one error, processed event count jumps sharply | Whole physical batch requeued, duplicate processing. | Track by `eventId`, retry counts, and DLQ. |

If your environment lacks separate JSON/gzip instrumentation, **never assume** all CPU growth comes from gzip. Profile or run a controlled comparison under identical load.

## 12. End-to-End Practical Benchmark Procedure

**Context:** a delivery service consumes `shipment.requested` events via RabbitMQ. Illustrative SLA: 99% of events accepted and processed within a target deadline; zero lost events and zero duplicate business effects.

### Step 1: Standardize the Environment

Record experiment metadata:

~~~text
JDK / JVM flags:
Spring Boot / Spring AMQP:
RabbitMQ / Erlang:
Queue type: classic / quorum, durable / transient:
Broker nodes / resources:
Producer CPU/RAM limits:
Consumer CPU/RAM limits:
Database: enabled / disabled:
Network RTT / bandwidth:
Publisher confirms: enabled / disabled:
TLS: enabled / disabled:
Consumer ACK mode / prefetch / concurrency:
Retry/DLX policies:
~~~

For realistic performance comparisons, keep durable queues, persistent messages, ACKs, and confirms aligned with production if required by your system. Never manufacture "pretty" benchmarks by silently disabling required reliability mechanisms.

### Step 2: Functional Verification Before Speed Testing

First send a handful of events through **each scenario A/B/C/D**:

1. Verify exchange, bindings, and all four queues.
2. Confirm listeners receive the **exact `eventId` and content**.
3. For B/D, verify `GUnzipPostProcessor` actually decompresses and the JSON converter decodes into `PerfEvent`.
4. For C/D, send **fewer events than `batchSize`**, wait for timeout or call `flush()` at test end; verify zero missing events.
5. Send an event near `bufferLimit` followed by several small events; verify partial batches flush cleanly.
6. Intentionally inject one malformed event, observe requeue/DLQ policy, and verify sibling events in the physical batch do not trigger duplicate side effects.

Do not start load tests until functional checks PASS. If queue D throws parse errors due to mismatched compression/de-batching order, throughput = 0 teaches nothing about tuning.

### Step 3: Run A/B/C/D Under Identical Workloads

For each scenario:

~~~text
Phase 1: warm-up              30–60 s (environment-dependent)
Phase 2: measurement          2–5 min or sufficient samples
Phase 3: stop accepting work  halt new event generation
Phase 4: flush pending batch  for C/D only at end of run
Phase 5: wait for drain       reconcile eventIds and business state
Phase 6: cooldown/reset       queues and heap/CPU return to baseline
~~~

Durations are an **illustrative test schedule**. For stronger confidence on tail latency and JVM GC, run longer per SLO/load conditions; warm up until metrics stabilize.

Test at least two load profiles:

- **Low/bursty:** idle gaps and short bursts; exposes batch timeout latency.
- **Sustained/high:** steady rate near target capacity; exposes CPU/network/broker limits.

At each load level, keep **total logical events** and size distributions identical. Run multiple repetitions and report spread across runs rather than cherry-picking a single peak.

### Step 4: Reconcile Outcomes

A run is valid and complete only when:

\[
N_{\mathrm{logical\ sent}} =
N_{\mathrm{unique\ completed}} +
N_{\mathrm{terminal\ failed}} +
N_{\mathrm{pending\ at\ cutoff}}
\]

Define "terminal failed" (e.g., reconciled DLQ/failure records) and "pending" (outbox or queued/in-flight tasks) unambiguously. **Never count retry invocations as new logical events**. For throughput runs, the goal after drain is typically `pending=0` and `terminal failed=0`, unless testing fault injection intentionally.

**Practice tip:** a test database with a unique constraint on `eventId` or a `received_event_ids` table verifies exactly which logical events completed. Never rely on a single `LongAdder` alone to prove "no duplicates", since it retains no ID history.

### Step 5: Record Results in a Table—Never Fabricate Numbers

| Scenario | Logical Events/s | p95 (ms) | p99 (ms) | Producer CPU (%) | Consumer CPU (%) | Body Bytes/Event | GC Alloc/Event | Retry/DLQ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A — plain | *measured* | *measured* | *measured* | *measured* | *measured* | *measured* | *measured* | *measured* |
| B — gzip | *measured* | *measured* | *measured* | *measured* | *measured* | *measured* | *measured* | *measured* |
| C — batch | *measured* | *measured* | *measured* | *measured* | *measured* | *measured* | *measured* | *measured* |
| D — batch+gzip | *measured* | *measured* | *measured* | *measured* | *measured* | *measured* | *measured* | *measured* |

Add columns/tables for `batchSize / actualAvgBatchSize / batchWaitP99 / physicalPublishesPerSecond` on C and D. Across multiple runs, report medians and spread (or appropriate confidence intervals), never comparing the fastest run of one option against the slowest run of another.

### Step 6: Decide Using Explicit Criteria

**Example priority order (not a universal rule):**

1. **Zero lost data and zero duplicate side effects:** outbox/inbox, ACK/retry/DLQ as required.
2. **p99 within SLO** across both bursty and sustained workloads.
3. **Throughput meets peak load** with operational headroom.
4. **CPU/RAM/network within budget**.
5. **Operability and recovery:** metrics, logs, runbooks, backward compatibility.

If C boosts throughput yet pushes p99 past the business deadline, lower `timeout`/`batchSize` or drop batching. If D saves network traffic yet pushes producer CPU near saturation during bursts, gzip may be the wrong fit for that environment.

## 13. Mistakes That Invalidate Benchmarks

| Mistake | Why Conclusions Are Wrong | How to Fix |
| --- | --- | --- |
| Treating `convertAndSend()` return as "delivered". | Batches may still sit in producer RAM. | Flush at run end, await confirms/drain, reconcile `eventId`. |
| Comparing physical publishes/s against logical events/s. | Different units; batching decouples them. | Report both plus actual batch fill ratio. |
| Repeating one identical JSON payload. | Gzip over-performs on artificial repetition; caches/JIT look unrealistically fast. | Use varied payloads/entropy and realistic distributions. |
| Skipping JVM warm-up. | Class loading/JIT skew initial runs. | Warm up before steady-state measurement. |
| Using `Thread.sleep` to wait for consumers. | Too short loses results, too long slows tests. | Await counters/eventIds/DB state with finite timeouts. |
| Sharing one queue across all four scenarios. | Consumers compete; gzip and plain configs clash. | Separate queues/consumers or clean resets/configs. |
| Measuring only p50 and throughput. | p99 from batch wait/GC may still violate SLA. | Measure p95/p99/p99.9 with adequate samples. |
| Changing `batchSize` and concurrency together untracked. | Cannot isolate root cause. | Use variable matrices and record all parameters. |
| Benchmarking JSON by creating `ObjectMapper` every iteration. | Measures metadata init instead of real usage. | Reuse mapper as in production; use JMH. |
| Reporting "0 errors" from listener invocations alone. | One failed physical batch can replay many events. | Track `eventId`, DLQ, retry counts, and DB assertions. |
| No cap on decompressed payload size. | Gzip bombs or huge batches exhaust heap. | Enforce max size, input validation, and memory budgets. |
| Compressing encrypted payloads expecting savings. | Ciphertext lacks patterns for gzip to compress. | Only consider compress-before-encrypt after threat modeling. |
| Testing on a live production broker carrying traffic. | Noisy numbers and risk to business operations. | Benchmark on isolated production-like test environments. |

## 14. Practice Exercises and Self-Check Questions

**Exercise 1 — Finding Gzip's Break-Even Point.** Create three JSON groups around 200 B, 2 KiB, and 32 KiB, plus an incompressible JSON group. Measure encode, gzip, gunzip, decode times, bytes before/after, and end-to-end p99. Decide which groups justify enabling gzip from your environment's data.

**Exercise 2 — Tuning Batching for Variable Traffic.** Using setup C, sweep `batchSize` 5/20/50 and `timeout` 10/50/100 ms under both sustained and bursty traffic. Record `actualAvgBatchSize`, `batchWaitP99`, throughput, and duplicate amplification when an exception is injected.

**Exercise 3 — Measuring JSON Independently.** Use JMH to benchmark serialize/deserialize on `PerfEvent` and a DTO with nested lists; use JFR to inspect CPU/allocations during broker-backed runs. Report JSON's share of total application CPU and whether codec tuning improves p99.

**Exercise 4 — Verifying Reliability.** Add outbox/inbox; kill the producer before batch flush, kill a consumer after DB commit but before ACK, and inject one schema-invalid fragment. Prove zero lost events, zero duplicate side effects, and proper DLQ/failure tracking.

### Questions

**Q1.** Why don't 100 calls to `BatchingRabbitTemplate.convertAndSend()` prove the broker received 100 events?

**Answer:** The calls may only buffer events in producer RAM. You must wait for flush, publish/confirm, and consumer execution, reconciling via `eventId`.

**Q2.** Why can `setBeforePublishPostProcessors(new GZipPostProcessor())` compress better on `BatchingRabbitTemplate`?

**Answer:** The processor runs after the batch is assembled, letting gzip exploit repeated JSON structures **across multiple logical events** inside one physical message—at the trade-off of higher CPU/latency and a larger failure unit.

**Q3.** Does enabling `consumerBatchEnabled` reduce producer publish counts?

**Answer:** No. It only groups deliveries already reaching the container to invoke the listener with a `List`. Only producer batching cuts physical publishes.

**Q4.** A producer batch holds 20 events and the listener fails on the last event. Can ACK/NACK selectively confirm the first 19 events?

**Answer:** The broker only tracks the **physical delivery** of the batch, with no independent ACK per fragment. You need idempotency/partial-failure handling in the DB, or avoid batching when per-event isolation is mandatory.

**Q5.** A system uses gzip and cuts body bytes by 40%, yet throughput doesn't increase. Is that contradictory?

**Answer:** No. The bottleneck may be compression/decompression CPU, JSON, database, or business logic rather than network bandwidth. Measure CPU, GC, broker network, and p99 to pinpoint it.

**Q6.** Should `Jackson2JsonMessageConverter` in Spring AMQP 3.x and `JacksonJsonMessageConverter` in Spring AMQP 4.x be compared directly across two different deployments?

**Answer:** No. Keep comparison environments equivalent; differences in JVM, Spring Boot, Jackson, topology, payloads, and hardware all skew measurements.

**Q7.** Can RabbitMQ's `deliver/s` metric serve as business throughput when producer batching is active?

**Answer:** Not directly. One physical delivery can carry many logical events. Count `logical events completed/s` independently.

**Q8.** Why can batch waiting time hurt p99 much more than p50 under low traffic?

**Answer:** Early events entering a partial batch wait for the batch to fill or time out, whereas later events wait less. Latency distributes unevenly, especially under bursty traffic.

## 15. Implementation Checklist

- [ ] Confirmed the real bottleneck is broker/network/JSON CPU/DB rather than guessing.
- [ ] Experiments A/B/C/D keep **identical payloads, SLAs, ACKs, confirms, queue types, and concurrency**.
- [ ] Reporting both **logical events/s** and **physical publishes/s**.
- [ ] Measuring p95/p99, GC, CPU, RAM, network, queue ready/unacked, and retries/DLQ.
- [ ] `SimpleBatchingStrategy` `batchSize`, `bufferLimit`, and `timeout` tested under both high and low traffic.
- [ ] Understood that `SimpleBatchingStrategy` handles one exchange/routing key at a time.
- [ ] Enforced single-payload limits; never rely on `bufferLimit` to reject oversized individual events.
- [ ] Gzip runs on the physical message; listeners decompress before de-batching/JSON decoding.
- [ ] Content encoding and converters match across producers, consumers, and Spring AMQP versions.
- [ ] If using conditional gzip, receivers properly detect compressed vs. uncompressed messages.
- [ ] JSON converter fits the Spring/Jackson line with safe type mapping.
- [ ] Measured JSON via JMH/profiling rather than flawed manual loop microbenchmarks.
- [ ] Flushed pending batches at benchmark end, awaited queue drain, and reconciled `eventId`s.
- [ ] Backed critical events with a **transactional outbox** (or equivalent durable store) in case the producer crashes before flush.
- [ ] Consumers implement **idempotency**, bounded retries, and a DLQ because physical batches can be requeued whole.
- [ ] Benchmark results report multiple iterations, distributions, and reproducible environment metadata.

## 16. Summary

In **Spring AMQP**, tuning batching, gzip, and JSON conversion is a **resource trade-off problem**:

- **Producer batching** via `BatchingRabbitTemplate`/`SimpleBatchingStrategy` cuts physical publishes, at the cost of batch wait latency, producer RAM buffering, and physical-delivery-wide failure scope.
- **Gzip** shrinks bytes on large or repetitive payloads—especially when applied after batch assembly—while spending CPU, allocating memory, and requiring matching decompression order.
- **JSON conversion** incurs serialization/deserialization and allocation overhead; optimize it only after profiling proves it is a bottleneck, and never weaken validation or type-mapping safety for speed.

Base optimization choices on **controlled benchmarks, logical throughput, end-to-end p99, CPU/GC/network, and reconciled business state**. Most importantly, never trade away **publisher confirms, ACKs, retries/DLQ, transactions, outbox, and idempotency** just to get a pretty throughput chart at the cost of lost or duplicated data.

### Official References

- [Spring AMQP – Sending Messages: Batching](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `BatchingRabbitTemplate`, `SimpleBatchingStrategy`, `lengthHeader4`, and RAM buffer warnings.
- [Spring AMQP – @RabbitListener with Batching](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/batch.html): `batchListener`, `consumerBatchEnabled`, `List` payloads, and de-batching.
- [Spring AMQP – Batched Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/de-batching.html): handling producer batches, whole-batch rejections, consumer batching.
- [Spring AMQP – Modifying Messages: Compression and More](https://docs.spring.io/spring-amqp/reference/amqp/post-processing.html): `GZipPostProcessor`, `GUnzipPostProcessor`, content encoding, and post-processor placement.
- [Spring AMQP – Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): `JacksonJsonMessageConverter` and Jackson version differences.
- [Spring AMQP 3.2 – Sending Messages](https://docs.spring.io/spring-amqp/reference/3.2/amqp/sending-messages.html): API matching Spring 3.x examples.
- [Spring AMQP – SimpleBatchingStrategy Javadoc 3.2](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/batch/SimpleBatchingStrategy.html): `bufferLimit`/`batchSize`/`timeout` semantics.
- [OpenJDK JMH Project](https://github.com/openjdk/jmh): standard Java microbenchmarking with warm-up/forks/annotation processing.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): how ACKs and confirms differ; impact of redeliveries.
- [RabbitMQ – Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): backpressure and broker behavior under resource exhaustion.

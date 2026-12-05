# Measuring Throughput vs. Latency and Memory When Using Batching

## 1. Why Must Batching Be Measured Across Multiple Dimensions?

In the **Batch Processing** chapter of the **SPRING_AMQP** module, we use RabbitMQ with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings to process messages asynchronously. **Batching** reduces the frequency of operations with fixed overhead, such as database calls, network frames, callbacks, or log writes. However, **waiting to fill a batch** and **holding multiple messages in memory** can increase response times and even create GC, heap, or broker pressure.

Example: a system receives loyalty-point update events:

- Each message contains one event, typically 1–4 KiB.
- Processing one message at a time hits the database repeatedly.
- Grouping 50 events into a single bulk insert cuts database round trips.
- When event volume drops to a few messages per second, waiting for 50 elements forces the first event to wait a long time before processing.
- When the producer sends very fast, the consumer may hold hundreds or thousands of unacked messages, driving up memory usage.

Therefore, **you cannot pick `batchSize` simply because messages/second rises**. You must trade off at least three goals:

1. **Throughput:** how many business messages complete processing per second?
2. **Latency:** how long does each message wait from creation/sending until business processing finishes, especially p95 and p99?
3. **Memory:** how much heap/RSS is needed on the producer, consumer, and RAM on the broker under steady state or overload?

This lesson shows how to set up a **repeatable** benchmark, how to configure Spring AMQP, and how to interpret results. All illustrative numbers are explicitly **hypothetical**, not executed benchmarks.

## 2. Understanding Batching Types in Spring AMQP Correctly

The word "batching" can refer to very different mechanisms; before benchmarking, specify exactly which mechanism is under test.

| Mechanism | How it works | Potential benefit | Cost / risk |
| --- | --- | --- | --- |
| **Producer batching** | `BatchingRabbitTemplate` packs multiple logical messages into one physical AMQP message before publishing | Cuts publish count and protocol overhead | Buffered in producer memory; unsent batches can be lost if the process crashes; one physical message holds multiple elements |
| **Consumer-side batching** | `SimpleMessageListenerContainer` aggregates separate deliveries into `List<Message>` for the listener | Calls downstream database or API in bulk | Adds batch collection wait time; leaves multiple messages unacked; errors can affect the whole batch |
| **Batch acknowledgment** | Container can batch sending acks or commit transactions per `batchSize` | Fewer ack/transaction operations | Delayed acks hold messages in-flight; different from passing payloads as a `List` |
| **Business/DB batching** | Listener handles multiple messages with one bulk insert/update | Reduces database-side overhead | Longer transactions, longer DB locks, harder partial error handling |

**Note:** merely setting `batchSize = 50` on the container **does not mean** `@RabbitListener` will automatically receive a 50-element `List`. For consumer-side batching, enable `consumerBatchEnabled` and configure a batch listener. When changing only `batchSize` without enabling message aggregation, the parameter relates to ack/transaction frequency in `SimpleMessageListenerContainer`; that is a different experiment.

### Data Flow and Where Latency Originates

```mermaid
flowchart LR
    P["Producer<br/>creates message"] --> PB["Producer buffer<br/>(if batching at source)"]
    PB --> X["RabbitMQ<br/>exchange + queue"]
    X --> Q["Prefetch / unacked<br/>consumer"]
    Q --> CB["Consumer buffer<br/>gathers batch N"]
    CB --> DB["DB / API<br/>batch processing"]
    DB --> A["Ack via<br/>listener container"]
```

End-to-end latency can be decomposed into:

\[
L_{e2e} \approx L_{producer\_buffer} + L_{publish/routing} +
L_{queue} + L_{consumer\_gather} + L_{business} + L_{ack}
\]

This is a model for root-cause analysis. Component sums are only accurate when sharing consistent measurement boundaries without double counting. Recording timestamps only when `@RabbitListener` starts **ignores** wait times in the producer, broker, and consumer batch buffer.

### When Combining Both Producer and Consumer Batching

`BatchingRabbitTemplate` builds physical batches using Spring's format: each payload has a 4-byte length prefix; `springBatchFormat=lengthHeader4` metadata enables the receiver to *de-batch*. When `consumerBatchEnabled=true`, a producer-packed physical delivery can be unpacked into multiple logical elements and added to the consumer batch. Consequently, **the element count in the `List` passed to the listener can exceed `batchSize`**, because `batchSize` counts physical deliveries from the broker in that scenario.

For clean results, benchmark **consumer-side batching with per-message producer publishes** first, and only afterward run experiments for producer batching and the two-sided combination.

## 3. Defining Measurable Metrics

### 3.1. Throughput: count completed business messages, not just batches

Over a steady-state measurement window from `t0` to `t1`:

\[
T_{msg} = \frac{N_{completed\_logical\_messages}}{t_1 - t_0}
\quad \text{(messages/s)}
\]

Where `N_completed_logical_messages` is the **number of logical messages whose business work succeeded**. If a 50-element batch finishes, count **50**, not **1**. Also separate:

- `T_publish`: logical messages the publisher emits/finishes sending per second.
- `T_consume_success`: logical messages completing business processing per second.
- `T_batch`: batch listener invocations or bulk DB operations per second.
- `T_physical`: physical AMQP messages received/dispatched by the broker per second, which can differ from `T_msg` under producer batching.

A system that only increases publish rate while the queue grows steadily **has not** increased processing capacity. Measure true processing rate at the business completion boundary alongside queue depth.

**Throughput speedup** over baseline:

\[
\mathrm{Speedup} =
\frac{T_{\mathrm{batching}}}{T_{\mathrm{baseline}}}
\]

### 3.2. Latency: at minimum report p50, p95, p99

Capture `sentAt` on the producer **before entering the pipeline** and `businessCompletedAt` after business mutations finish, then compute:

\[
L_i = t_{completed,i} - t_{sent,i}
\]

From the set of `L_i`, report at least **p50, p95, p99, and max**. Averages remain useful, yet can hide a small tail of messages suffering huge delays while waiting to fill a batch.

Latency types to distinguish:

| Metric | Start → End | What it answers |
| --- | --- | --- |
| `L_producer_buffer` | Event created → actual publish call to broker | How much wait time does producer batching add? |
| `L_queue_and_delivery` | Publish/confirm → first receipt at listener | Do broker queue and prefetch pressure create backlog? |
| `L_consumer_gather` | Consumer receives first element → batch listener invoked | How long does it take to hit `batchSize` or timeout? |
| `L_business` | Listener starts processing batch → commit/completion | Is the bulk operation genuinely faster than single calls? |
| `L_e2e` | Event created/sent → business completion | How long do users/downstream wait? |

**Do not call the moment `@RabbitListener` exits "broker ack confirmed time"**: Spring typically sends acks after the listener returns per configuration. To measure latency *all the way to exact broker ack*, add instrumentation at the container/channel layer or tracing; business completion metrics only approximate it.

Across multiple machines, wall-clock timestamps like `System.currentTimeMillis()` require **clock synchronization** (NTP or equivalent). Use `System.nanoTime()` for **durations within the same JVM**, never comparing `nanoTime` timestamps across hosts.

### 3.3. Memory: distinguish peak, steady-state, and in-flight volume

Monitor simultaneously:

- **Producer JVM:** heap used/committed, GC pauses, bytes buffered in `BatchingRabbitTemplate`; process RSS.
- **Consumer JVM:** heap used, heap after GC, RSS, allocation rate, GC count/pauses, actual batch sizes, unacked delivery count.
- **RabbitMQ node:** memory used, queue ready/unacked, disk activity or memory alarms, flow control.
- **Backend:** connection pool usage, transactions/sec, database heap/cache if applicable.

Point-in-time `used heap` depends heavily on GC cycles. Report **peak heap/RSS and steady-state trends** alongside GC pauses. Having "free heap remaining" does not guarantee immunity from off-heap OOMs (native buffers, threads, direct memory).

Rough estimate of in-flight payload memory held on the consumer:

\[
M_{inflight,payload} \lesssim C \times P \times \bar{S}
\]

Here `C` is consumer count, `P` is prefetch per consumer, and `\bar{S}` is average payload size; excluding object/header overhead, copies, batch lists, decode buffers, and active processing state. This formula serves for **capacity sizing and risk alerts**, not a strict upper bound on total RAM.

A complementary lens is **Little's Law** in steady state:

\[
N_{inflight} \approx \lambda \times W
\]

If completion throughput is `\lambda=2,000` messages/s and average residence time in the system is `W=0.2` s, roughly `400` messages are in flight. Apply this approximation only within well-defined system boundaries under steady state; never use it to mask unbounded queue growth.

## 4. Setting Up a Fair and Repeatable Benchmark

### 4.1. Preparing the System

Use a fixed topology:

```text
[Load Generator] -- RabbitTemplate --> [direct exchange: bench.x]
                                             |
                                   routing key: bench.job
                                             |
                                          [bench.jobs]
                                             |
                 [@RabbitListener single] OR [@RabbitListener batch]
                                             |
                                     [BenchStore / DB]
```

Enable **only one listener mode per run**. If two listeners subscribe to the same queue simultaneously, RabbitMQ distributes messages competitively between them; results no longer reflect pure single or batch mode.

Hold RabbitMQ/Spring AMQP versions, CPU, heap limits, GC, network, database, and message payloads constant. For each run, record listener/container settings as well as connection, consumer, and executor thread counts.

### 4.2. Workload Suite

Include multiple arrival-rate profiles to reveal both benefits and drawbacks of batching:

| Workload | Description | What to observe |
| --- | --- | --- |
| Low load | Few messages/s, intermittent | Partial batches; timeouts increase latency |
| Steady moderate load | Publisher emits steadily near processing capacity | Throughput vs. p95 latency balance |
| Sustained high load | Publisher emits faster than or right at capacity | Does batching raise capacity and keep queue stable? |
| Burst | Many messages arrive in a short spike then pause | Peak heap, p99, queue drain speed |
| Large/skewed payloads | Small p50 but occasional huge messages | Buffer limits, allocation, and GC |

With realistic event payloads, also test error rates, record sizes, and downstream work (I/O, DB locks, index maintenance). A benchmark that just receives messages and increments a counter mostly measures container overhead rather than a real business pipeline.

### 4.3. Configuration Matrix

Example minimal matrix for **consumer-side batching**:

| Run | batchSize | batchReceiveTimeout | concurrentConsumers | prefetch | Notes |
| --- | ---: | ---: | ---: | ---: | --- |
| S1 | 1 | Unused | 4 | 200 | Single-message baseline |
| B10 | 10 | 50 ms | 4 | 200 | Small batch |
| B50 | 50 | 50 ms | 4 | 200 | Medium batch |
| B100 | 100 | 50 ms | 4 | 200 | Large batch |
| B100-T | 100 | 200 ms | 4 | 200 | Isolates timeout impact |
| B100-P | 100 | 50 ms | 4 | 400 | Isolates prefetch impact |

Values are **suggested experimental parameters**, not defaults or universal optima. When `batchSize` exceeds prefetch, the container may adjust prefetch to accommodate it; the benchmark must record **effective prefetch**, not just the declared setting.

Avoid changing `batchSize`, `concurrency`, `prefetch`, and backend settings simultaneously: if multiple variables shift together, you cannot isolate what caused the difference. For formal benchmarking, repeat each configuration multiple times and report medians/spread rather than relying on one run.

### 4.4. Per-Run Procedure

1. **Warm up** JIT, connection pools, caches, and database; discard metrics from this phase.
2. Ensure queues and DLQs are clean per test protocol, or use a fresh queue per run; never measure over leftover backlog from an earlier run.
3. Drive load with identical **arrival rate** profiles and payloads; record publish throughput.
4. Measure steady state over a fixed window; capture completion throughput, p50/p95/p99, RSS/heap/GC, queue ready/unacked.
5. After stopping the publisher, keep measuring until the system **drains** all messages; record drain time and error/requeue counts.
6. Repeat and compare configurations under both **fixed load** (fixed arrival rate) and **max capacity** (ramp load until backlog or latency breaches thresholds).

If measuring throughput as "time to process N messages," be sure to include **drain time**. Otherwise, configurations with large buffers look artificially fast because unprocessed messages are omitted from the sample.

## 5. Configuring Spring AMQP to Benchmark Consumer Batching

The illustrative example uses Spring Boot + `spring-boot-starter-amqp`, Spring AMQP **3.1.2+** for `setBatchReceiveTimeout` on `SimpleRabbitListenerContainerFactory`. Add `spring-boot-starter-actuator` and a Micrometer/Prometheus registry if scraping metrics via Prometheus.

### 5.1. Declaring Routing

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class BenchRabbitTopology {
    @Bean
    DirectExchange benchExchange() {
        return new DirectExchange("bench.x", true, false);
    }

    @Bean
    Queue benchJobsQueue() {
        return QueueBuilder.durable("bench.jobs").build();
    }

    @Bean
    Binding benchBinding(Queue benchJobsQueue, DirectExchange benchExchange) {
        return BindingBuilder.bind(benchJobsQueue)
                .to(benchExchange).with("bench.job");
    }
}
```

Durable queues and persistent messages help prevent message loss across broker restarts; they do not make business processing exactly-once. For fair comparisons, keep publisher confirms/returns identical across runs.

### 5.2. Two Container Factories, Two Measurement Modes

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class BenchListenerFactories {

    private SimpleRabbitListenerContainerFactory common(ConnectionFactory cf) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(cf);
        factory.setConcurrentConsumers(4);
        factory.setPrefetchCount(200);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        return factory;
    }

    @Bean("benchSingleFactory")
    SimpleRabbitListenerContainerFactory singleFactory(ConnectionFactory cf) {
        var factory = common(cf);
        factory.setBatchSize(1);
        return factory;
    }

    @Bean("benchBatchFactory")
    SimpleRabbitListenerContainerFactory batchFactory(ConnectionFactory cf) {
        var factory = common(cf);
        factory.setBatchListener(true);
        factory.setConsumerBatchEnabled(true);
        factory.setBatchSize(50);
        factory.setReceiveTimeout(100L);
        factory.setBatchReceiveTimeout(50L); // Spring AMQP 3.1.2+
        return factory;
    }
}
```

**Meaning of each parameter:**

- `setBatchListener(true)`: passes a `List` to the listener instead of calling once per message.
- `setConsumerBatchEnabled(true)`: container proactively aggregates **separate deliveries** into batches; also requires `deBatchingEnabled=true`, which the factory enforces.
- `setBatchSize(50)`: targets 50 physical deliveries before invoking the listener.
- `setReceiveTimeout(100L)`: wait timeout for receiving a message; when a batch is incomplete, a partial batch may be emitted.
- `setBatchReceiveTimeout(50L)`: caps total batch collection time; added in **Spring AMQP 3.1.2**, default `0` means no separate cap. On older versions, omit this line and measure the effect of `receiveTimeout`.
- `setPrefetchCount(200)`: caps unacked deliveries per consumer (broker-enforced); raising prefetch generally keeps more messages in client memory.

**Version note:** `SimpleMessageListenerContainer` consumer-side batching appeared in Spring AMQP **2.2**. In 3.x, `consumerBatchEnabled=true` on the factory also auto-enables batch listener mode; the example still sets both for clarity and compatibility.

### 5.3. Sending Individual Messages with Timestamps

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class BenchPublisher {
    private final RabbitTemplate template;

    BenchPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String eventId) {
        template.convertAndSend(
                "bench.x",
                "bench.job",
                eventId,
                message -> {
                    message.getMessageProperties()
                            .setHeader("bench.sentAtEpochMs",
                                       System.currentTimeMillis());
                    return message;
                }
        );
    }
}
```

This pre-publish timestamp gives an approximate **producer → business completion** latency for **consumer-side batching** when producer/consumer clocks are synchronized. If you want to include event creation time prior to calling `publish()`, capture the timestamp at that earlier point.

### 5.4. Listener Receiving Batches and Measuring Actual Batch Size

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

interface BenchStore {
    void saveOne(String eventId);
    void saveBatch(List<String> eventIds);
}

// Activate the "batch" profile during the batching run.
// BenchStore is an adapter to a real DB/API, implemented per workload.
@Component
@Profile("batch")
class BatchBenchListener {
    private final BenchStore store;
    private final Timer e2e;
    private final Timer business;
    private final DistributionSummary batchSize;

    BatchBenchListener(BenchStore store, MeterRegistry registry) {
        this.store = store;
        this.e2e = Timer.builder("bench.message.e2e")
                .publishPercentileHistogram()
                .register(registry);
        this.business = Timer.builder("bench.batch.business")
                .publishPercentileHistogram()
                .register(registry);
        this.batchSize = DistributionSummary.builder("bench.batch.actual.size")
                .register(registry);
    }

    @RabbitListener(queues = "bench.jobs",
                    containerFactory = "benchBatchFactory")
    public void handle(List<Message> messages) {
        List<String> ids = new ArrayList<>(messages.size());
        for (Message message : messages) {
            ids.add(new String(message.getBody(), StandardCharsets.UTF_8));
        }

        long start = System.nanoTime();
        store.saveBatch(ids); // Only return after business operation completes
        business.record(System.nanoTime() - start, TimeUnit.NANOSECONDS);

        batchSize.record(messages.size()); // Actual batch size, may be < 50
        long completedAtMs = System.currentTimeMillis();
        for (Message message : messages) {
            Object header = message.getMessageProperties()
                    .getHeaders().get("bench.sentAtEpochMs");
            if (header instanceof Number sentAtMs) {
                e2e.record(Math.max(0,
                        completedAtMs - sentAtMs.longValue()),
                        TimeUnit.MILLISECONDS);
            }
        }
    }
}
```

How the example records metrics:

- `business` records **batch processing duration** for one business call, not per-message latency.
- `batchSize` records the **actual number of elements** received by the listener; it can differ from 50 on timeout or when combined with producer batching.
- `e2e` records **one observation per logical message** once `BenchStore.saveBatch` finishes.
- When `BenchStore.saveBatch` throws an exception, the listener fails, and the Spring container handles the error per its ack/requeue policy. Unsuccessful messages **must not be counted in successful throughput**. Measure errors/redeliveries separately rather than reading only the success histogram and ignoring stuck messages.
- The example treats a completed `saveBatch` call as success for every element. In systems allowing partial success, track per-item status and pair it with an appropriate retry/idempotency strategy.

To avoid skew, structure single mode symmetrically:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("single")
class SingleBenchListener {
    private final BenchStore store;
    private final BenchMetrics metrics; // Same measurement approach as batch listener

    SingleBenchListener(BenchStore store, BenchMetrics metrics) {
        this.store = store;
        this.metrics = metrics;
    }

    @RabbitListener(queues = "bench.jobs",
                    containerFactory = "benchSingleFactory")
    public void handle(Message message) {
        String id = new String(message.getBody(), StandardCharsets.UTF_8);
        store.saveOne(id);
        metrics.recordBusinessCompletion(message);
    }
}
```

Here `BenchMetrics` is a **shared measurement service implemented by the project**, with `recordBusinessCompletion(Message)` matching the `e2e` logic above. Do not replace `saveOne` with `saveBatch(List.of(id))` if the goal is comparing bulk vs. single database calls; if you do, state that difference explicitly in your report.

> **Execution rule:** `single` and `batch` profiles are **two separate benchmark runs** sharing the same queue topology and workload; never enable both competing listeners on `bench.jobs`. Between runs, ensure the queue contains no leftover messages from the prior run.

## 6. If You Want to Benchmark Producer Batching

This is **a separate experiment**, because the physical mechanics differ from consumer-side batching.

Spring AMQP provides `BatchingRabbitTemplate` and `SimpleBatchingStrategy`. Example:

```java
import org.springframework.amqp.rabbit.batch.SimpleBatchingStrategy;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.BatchingRabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Configuration
class ProducerBatchConfig {

    @Bean
    TaskScheduler producerBatchScheduler() {
        var scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(1);
        scheduler.setThreadNamePrefix("rabbit-producer-batch-");
        return scheduler;
    }

    @Bean
    BatchingRabbitTemplate producerBatchTemplate(
            ConnectionFactory connectionFactory,
            TaskScheduler producerBatchScheduler) {
        var strategy = new SimpleBatchingStrategy(
                50,          // up to 50 logical messages
                256 * 1024,  // batch buffer limit: 256 KiB
                50L          // flush partial batch after 50 ms timeout
        );
        return new BatchingRabbitTemplate(
                connectionFactory, strategy, producerBatchScheduler);
    }
}
```

Calling `producerBatchTemplate.convertAndSend("bench.x", "bench.job", payload)` inserts the payload into a batch per strategy; batches are only published when size/count/timeout thresholds fire. You can call `producerBatchTemplate.flush()` to dispatch pending batches, e.g., at the end of a run when draining.

**Two critical risks:**

1. Unpublished batches reside **in producer memory**, so they can be lost if the process dies abruptly. Publisher confirms only apply to messages actually published; never treat `convertAndSend` into a buffer as broker-confirmed.
2. `SimpleBatchingStrategy` uses one set of message properties for the physical batch, and does not guarantee preserving every individual logical message's headers after de-batching. To measure per-message `L_e2e` in a producer batching test, embed **`eventId` + `sentAt` inside each event's own payload** or use dedicated tracing; do not assume independent timestamp headers survive batch packing intact.

On the consumer side, Spring AMQP can automatically de-batch producer-created messages using `springBatchFormat` metadata. A failure/rejection on one fragment can cause the **entire producer batch** to be rejected; therefore, monitor "logical messages completed" and duplicate handling closely.

## 7. Reading Results: How Much Throughput Gain Is Worth It?

### 7.1. Sample Results Table (**hypothetical** numbers, solely to illustrate analysis)

Suppose each configuration processes the same payload while load ramps up to a steady ceiling. The table below is **not** from an actual run:

| Configuration | Successful throughput (msg/s) | E2E p95 | E2E p99 | Consumer RSS peak | GC pause p99 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Single, `batchSize=1` | 1,800 | 45 ms | 80 ms | 420 MiB | 8 ms |
| Batch 10, timeout 50 ms | 2,800 | 55 ms | 110 ms | 455 MiB | 9 ms |
| Batch 50, timeout 50 ms | 3,400 | 95 ms | 210 ms | 530 MiB | 15 ms |
| Batch 100, timeout 50 ms | 3,450 | 170 ms | 430 ms | 680 MiB | 32 ms |

With the **hypothetical figures** above:

- Batch 50 vs. single: speedup `3400/1800 ≈ 1.89×`, yet p99 rises from 80 ms to 210 ms.
- Batch 100 vs. batch 50: throughput increases by only about **1.5%**, while p99 more than doubles and peak RSS jumps sharply.
- If the SLA requires **p99 ≤ 150 ms**, this table favors batch 10 over batch 50/100 despite not having the highest throughput.
- If the workload is non-interactive ETL batching and the SLA tolerates longer waits, batch 50 may make sense; the decision depends on RAM budgets and drain speed during bursts.

**There is no workload-independent "optimal batchSize."** Pick a **Pareto** point: where further throughput gains cannot be achieved without degrading latency, memory, or reliability.

### 7.2. A Simple Model of Batching Gains

Suppose each database call incurs fixed cost `a` and each element adds `b`; batch processing duration is roughly:

\[
S(N) = a + N b
\]

Average processing time per item:

\[
S_{item}(N) = \frac{a}{N} + b
\]

As `N` grows, `a/N` shrinks, yet the time spent waiting to collect `N` elements **is excluded from the formula above**. At an average steady arrival rate `\lambda` messages/s, batch collection wait for the first item can be around `(N-1)/\lambda` without early flushing. That is only an intuitive estimate; real systems also have timeouts, bursts, concurrency, and queue backlogs.

Hence you must measure **both batch gather wait and full E2E latency**, not just `saveBatch` execution time.

### 7.3. When Benchmarks Lie, Conclusions Lie

| Symptom | Common cause | How to verify |
| --- | --- | --- |
| Publish throughput rises while completion stays flat | Queue is accumulating backlog | Compare publish/completion rates and `messages_ready` |
| Unusually high p99 at low traffic | Waiting to fill batch or overly long timeout | Inspect actual batch size and batch gather wait |
| Heap grows as `prefetch` increases | More unacked/buffered messages held | Compare `unacked`, heap, allocation rate |
| Abnormally high batch throughput | Counting one batch as one message or skipping drain wait | Count logical completions and wait for full drain |
| Abnormally low p99 | Measuring only DB time, omitting queue/wait | Measure from producer timestamp |
| Many messages execute repeatedly | Whole-batch rejections, pre-ack crashes, non-idempotent retries | Track redeliveries, retries, idempotency keys |
| Batches larger than configured `batchSize` | Producer-created batches unpacked into consumer batch | Compare physical deliveries vs. logical item count |
| Broker memory grows even with stable consumer heap | Producer outpaces consumer or publisher hits flow control | Queue depth, RabbitMQ memory/disk, connection blocked |

## 8. Reliability and the Impact of Ack/Retry on Benchmarks

In Spring AMQP, `AcknowledgeMode.AUTO` means the **listener container acks after the listener succeeds**. It is **not** RabbitMQ auto-ack (`NONE`). With a listener taking `List`, the method processes a batch and the container decides ack/nack based on invocation outcome. This is a **larger failure boundary** than per-message processing:

- If one element causes the whole batch to throw an exception, the container may reject/nack the associated deliveries; some previously persisted items may re-execute.
- With **producer-created batches**, rejecting one fragment can reject the entire physical batch.
- When `defaultRequeueRejected=true`, recurring errors can create tight requeue loops, artificially inflating "send/receive" counters while business completions stall.
- To route failed messages to a DLQ, configure a matching dead-letter exchange/binding alongside a non-requeue rejection policy or bounded retries. Batch size does not create a DLQ by itself.
- Database `@Transactional` does not put the database transaction and RabbitMQ ack inside one distributed transaction. Between DB commit and ack, the consumer can still crash and receive the message again. **Idempotency** is required.
- When using publisher confirms, track confirmed/returned publishes so messages "placed into a batch buffer" are not mistaken for "accepted by the broker."

In benchmarks, separate `processed_attempts`, `successful_unique_events`, `redelivered_messages`, and `dead_lettered_messages`. Primary throughput should reflect **unique business successes** where correctness matters; also report reprocessing attempts because they still consume CPU, RAM, and bandwidth.

### Prefetch and Memory Are Directly Coupled

RabbitMQ limits how many unacked deliveries a consumer can hold via **prefetch**. Once hit, the broker pauses sending to that consumer until acks arrive. Raising prefetch often helps fill batches and reduces idle stalls, but yields diminishing returns past a point; setting it too high holds excessive messages in RAM and can worsen p99. Good values must be measured against **message size, consumer count, processing duration, and RAM limits**.

### Test Under Steady Load Before Concluding

Run two test types:

- **Capacity test:** step up publish rate to find the maximum completion throughput where queue depth stays bounded, memory pressure does not build, and SLOs still hold.
- **Fixed-load test:** hold a constant arrival rate (e.g., 1,000 msg/s) across configurations to compare p95/p99, memory, and resource efficiency.

Measuring only max capacity can make huge batches win on msg/s while failing on real-world workloads with slower arrival rates and tight latency budgets.

## 9. Reporting Checklist and Configuration Decisions

After each run, record metrics using a consistent report template:

| Group | Required fields |
| --- | --- |
| Environment | Spring AMQP/RabbitMQ, Java, heap limit, CPU, GC, queue type, broker nodes, network |
| Workload | Event count, payload p50/p99, arrival rate, warm-up/steady/drain durations, injected errors |
| Batch | Producer batching on/off, `batchSize`, `bufferLimit`, `timeout`, consumer batching on/off, `batchReceiveTimeout`, `receiveTimeout` |
| Consumer | `concurrentConsumers`, effective `prefetch`, ack mode, retry/DLX/DLQ, worker thread count |
| Performance | Unique successful msg/s, physical deliveries/s, batch calls/s, actual batch size p50/p95 |
| Latency | E2E p50/p95/p99/max, gather time, business time, drain time |
| Memory | Producer/consumer heap peak, RSS peak, allocation, GC pauses, broker RAM, `messages_ready`/`messages_unacknowledged` |
| Reliability | Failed attempts, retries/redeliveries, DLQ, duplicates prevented, confirmed/returned publishes |

Decision workflow:

1. Set **minimum floors** for throughput and **maximum ceilings** for p95/p99 latency, memory, drain time, and error rate.
2. Eliminate configurations violating those ceilings, even if their throughput is high.
3. Among remaining candidates, favor simpler setups or ones with better **headroom** under bursts, large messages, or slow backends.
4. Record the chosen configuration and re-run benchmarks after upgrading Spring AMQP, RabbitMQ, DB, or shifting workload profiles.

Batching succeeds when it **completes more business messages on the same resources while honoring latency, memory, and error bounds**. Only measuring throughput, latency, and memory in parallel reveals the true benefits and costs of a given `batchSize`.

## References

- [Spring AMQP — @RabbitListener with Batching](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/batch.html): using `batchListener`, `consumerBatchEnabled`, receiving `List<Message>`, and producer/consumer batching interactions.
- [Spring AMQP — Sending Messages: Batching](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `BatchingRabbitTemplate`, `SimpleBatchingStrategy`, `batchSize`, `bufferLimit`, `timeout`, and in-memory buffering.
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `batchSize`, `prefetchCount`, `receiveTimeout`, `batchReceiveTimeout`, acknowledgments, and consumer concurrency.
- [Spring AMQP 3.2 — SimpleRabbitListenerContainerFactory API](https://docs.spring.io/spring-amqp/docs/3.2.3/api/org/springframework/amqp/rabbit/config/SimpleRabbitListenerContainerFactory.html): `setBatchReceiveTimeout` since 3.1.2.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): prefetch, acks, redeliveries, and effects on throughput/memory.

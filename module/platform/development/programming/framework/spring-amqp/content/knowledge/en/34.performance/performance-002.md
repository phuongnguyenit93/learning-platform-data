# Choosing Prefetch Based on Processing Time and Memory Capacity in Spring AMQP

A Spring AMQP application may process messages very quickly when a queue has few messages, yet become slow, unfair, or run out of memory as load rises. One of the parameters that heavily influences this situation is **consumer prefetch**: the number of unacknowledged deliveries RabbitMQ can send ahead to a consumer.

For example, suppose an image-processing worker takes 400 ms per message. If prefetch is set to 250, the broker can pre-deliver a large amount of work to the worker even though it only processes one image at a time sequentially. Messages sit in the *unacknowledged* state, other workers may be starved of work, and the application takes on additional memory pressure. Conversely, for very small messages processed in a few milliseconds, too low a prefetch can leave the consumer frequently waiting for the next delivery.

In the **Performance** chapter of **SPRING_AMQP**, this lesson shows how to choose prefetch based on **processing time, actual consumer count, message size, memory budget, and fairness**. The examples use `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, and `SimpleRabbitListenerContainerFactory` configuration. The lesson also examines the impact on acknowledgements, retries, dead-lettering, and system observability so performance tuning never compromises delivery reliability.

## 1. What Is Prefetch?

In AMQP 0-9-1, consumers use the QoS mechanism (`basic.qos`) to limit **the number of unacknowledged deliveries** the broker can dispatch. In RabbitMQ, with the commonly used QoS setting (`global=false`), the prefetch limit applies **per consumer**; this differs from treating all deliveries on a channel as always sharing a single limit.

If prefetch is 10, RabbitMQ can send up to roughly **10 unacknowledged deliveries to that consumer** within the applicable QoS scope. When the consumer ACKs one or more deliveries, the broker can send more to keep the pipeline flowing.

```mermaid
flowchart LR
    Q["RabbitMQ queue: 1,000 waiting messages"]
    C1["Consumer A: prefetch = 3"]
    C2["Consumer B: prefetch = 3"]
    A1["1 message currently processing"]
    A2["2 messages delivered, waiting for processing/ACK"]
    B1["1 message currently processing"]
    B2["2 messages delivered, waiting for processing/ACK"]
    Q -->|"Up to 3 unacked"| C1
    Q -->|"Up to 3 unacked"| C2
    C1 --> A1
    C1 --> A2
    C2 --> B1
    C2 --> B2
```

In the diagram, the queue may have many `ready` messages while the two consumers hold at most six unacknowledged deliveries combined under the illustrative configuration. On a real system, observed counts also depend on sampling timing, connection state, receive/ACK mechanics, and other QoS limits.

### Distinguishing Three States

| Concept | Meaning | Relation to Prefetch |
|---|---|---|
| **Ready** | Messages still in the queue, ready to deliver | May grow if consumers cannot keep up |
| **Unacknowledged (unacked)** | Messages delivered but not yet confirmed complete by the broker | Bounded by prefetch and the applicable QoS configuration |
| **Currently executing business logic** | Messages the listener code is actively processing right now | Can be far fewer than unacked, especially when the listener processes sequentially |

**Unacked does not mean running in parallel.** With a synchronous consumer, only one message might be calling the database while dozens of other pre-delivered messages wait their turn.

## 2. How Prefetch Differs from Concurrency and Batch Size

Spring AMQP has several knobs that are frequently confused:

| Parameter | Controls | Does Not Automatically Guarantee |
|---|---|---|
| `prefetchCount` | Unacknowledged deliveries pre-allocated by the broker per QoS | Number of Java tasks executing concurrently |
| `concurrentConsumers` | Number of long-lived consumers in `SimpleMessageListenerContainer` | Each consumer processing multiple messages in parallel |
| `maxConcurrentConsumers` | Dynamic consumer scaling ceiling of the simple container | Higher throughput if CPU/DB/API is already saturated |
| `batchSize` | Batch size used in certain simple container mechanisms, notably ACKs/transactions | Changing business logic from single-item to batched |
| `messagesPerAck` | Grouping ACKs across multiple messages in supported configurations | Business processing or zero duplicate messages |
| `AcknowledgeMode` | How messages are acknowledged: `AUTO`, `MANUAL`, `NONE` | Ordering and business correctness |

With **C consumers**, each with prefetch **P**, the approximate ceiling for total unacknowledged deliveries they can hold is:

\[
U_{\max} \approx C \times P
\]

This is a **planning upper bound**, not a guarantee that `C × P` messages sit in the JVM at every instant. With multiple channels, `globalQos=true`, message batching, heterogeneous consumers, or special broker settings, verify the actual QoS semantics.

Example with 8 consumers and prefetch 50:

\[
U_{\max} \approx 8 \times 50 = 400\;\text{deliveries}
\]

Many deliveries may wait in client buffers/pipelines, but **raising prefetch from 50 to 500 does not turn eight synchronous consumers into 800 concurrent processing tasks**.

### About Default Values

Modern versions of Spring AMQP use a default prefetch of **250** for common listener containers, unlike older defaults. Do not assume 250 is optimal for your application; when performance or memory control matters, **set the value explicitly and verify on the running version**.

In RabbitMQ, `prefetch=0` can mean **unlimited unacked deliveries** within the applied QoS scope. Never use 0 as a way to say "deliver only one message" or as a memory-safe setting.

## 3. Processing Time Determines Consumption Capacity

Suppose a listener processes messages **synchronously and sequentially**, with each consumer completing one message in **T seconds** on average. Ignoring other overhead, the ideal capacity of a single consumer is approximately:

\[
\mu_1 \approx \frac{1}{T}
\]

With **C consumers** of similar speed:

\[
\mu_{\mathrm{total}} \lesssim \frac{C}{T}
\]

Where `μ` is in messages/second. The real limit can be lower due to CPU, I/O, locks, network, database pools, API rate limits, and ACK cost.

### Example: Slow-Processing Messages

A thumbnail generation task takes 400 ms (= 0.4 seconds) on average. One sequential consumer processes at most roughly:

\[
\mu_1 \approx 1/0{,}4 = 2{,}5\;\text{message/s}
\]

With 8 consumers:

\[
\mu_{\mathrm{total}} \lesssim 8/0{,}4 = 20\;\text{message/s}
\]

If the producer sends a steady **50 message/s**, the backlog will tend to grow over time. **Raising prefetch from 10 to 250 cannot increase CPU/DB capacity from 20 to 50 message/s.**

In that case, consider:

- Optimizing or caching the expensive processing step.
- Increasing concurrency/replicas **if** CPU, DB pool, and downstream APIs still have headroom.
- Splitting the work or offloading long I/O tasks to a separate pipeline if business rules allow.
- Throttling or pacing the producer; applying backpressure/quotas per system requirements.

**Prefetch mainly governs how much work is pre-delivered**, whereas concurrency and processing time directly limit completion capacity for synchronous consumers.

## 4. When Does Prefetch > 1 Improve Throughput?

A consumer with prefetch 1 typically needs an ACK before the broker dispatches the next delivery. When processing is very fast, delivery/ACK round-trip latency and scheduling delays can leave the consumer idle between messages.

```text
Prefetch = 1, very fast processing:

Broker --delivery #1--> Consumer --process--> ACK -->
       (waiting for next delivery)
Broker --delivery #2--> Consumer --process--> ACK -->

Prefetch = 10:

Broker --delivery #1..#10--> Consumer
Consumer processes #1, #2, #3... with data already waiting
ACKs replenish credit so the broker dispatches more
```

Thus, an appropriate prefetch can **hide part of the network latency** by keeping the next messages ready for processing. The effect is clearer when:

- Each message is processed quickly.
- The broker and application sit across hosts/networks with non-trivial latency.
- The consumer receives a continuous stream of small messages.
- Moving to the next message can happen immediately after finishing the current one.

A heuristic for **picking a starting point**, not a standard QoS formula, is:

\[
P_{\text{initial}} \approx
\max\left(1,\left\lceil 1+\frac{L_{\text{delivery/ack}}}{T_{\text{process}}}\right\rceil\right)
\]

Where `L` represents the effective latency from needing another delivery until it becomes usable, and `Tprocess` is the processing time of one message. Measure `L` in practice because the broker can replenish deliveries via credit and processing does not behave like a strict "one ACK for one delivery" exchange.

For example, with `Tprocess` around 5 ms and effective latency around 20 ms: test prefetch 5–10 first, then measure throughput/latency. **Do not assume** setting 1,000 is always faster than 10. When a task takes hundreds of milliseconds, the latency-hiding benefit is small relative to processing time, while the cost of holding many messages rises.

## 5. Memory Budget: How Much Can Prefetch Cost?

Prefetch is counted in **messages**, not bytes. Two queues both configured with prefetch 50 can exert vastly different memory pressure if one carries 2 KiB messages and the other carries 2 MiB messages.

A conservative estimate for the footprint of unacknowledged deliveries is:

\[
M_{\mathrm{inflight}} \approx
C \times P \times S_{\mathrm{peak}} \times K
\]

Where:

- **C**: active consumer count, accounting for scaling up to `maxConcurrentConsumers`.
- **P**: prefetch per consumer.
- **Speak**: message size representing the **peak load to protect against**, not merely the average.
- **K**: an empirically measured factor reflecting byte arrays, envelopes, converters, Java objects, parsed payloads, buffers, and related memory. No single constant K holds for every application.

This is a **budgeting model**, not an exact JVM memory formula: unacknowledged messages may be managed across multiple client and broker layers, and not all `C × P` payloads necessarily reside in the heap simultaneously. Always measure with a profiler/heap/RSS monitor under load.

### Example 1: Medium-Sized Messages

Suppose:

- 12 active consumers.
- Prefetch = 30.
- Message size used for budgeting = 128 KiB.
- Measured/initial footprint factor K = 3.

Then:

\[
M_{\mathrm{inflight}}
\approx 12 \times 30 \times 128\;\mathrm{KiB}\times3
=135\;\mathrm{MiB}
\]

If the application allocates at most 256 MiB **specifically for in-flight messages**, the estimated prefetch cap is:

\[
P_{\mathrm{memory}}
\lesssim \left\lfloor
\frac{256\;\mathrm{MiB}}{12\times128\;\mathrm{KiB}\times3}
\right\rfloor = 56
\]

56 is a **preliminary calculated ceiling**, not a production choice. Prefetch 30 leaves headroom under these assumptions, but heap must still accommodate business objects, caches, thread stacks, libraries, GC, connections, and other peak loads.

### Example 2: Heavy-Tailed Message Sizes

Suppose the average message is only 20 KiB, yet occasional messages reach 2 MiB. With 8 consumers, prefetch 20, and factor K = 2.5:

\[
M_{\mathrm{inflight,peak}}
\approx 8 \times 20 \times 2\;\mathrm{MiB}\times2{,}5
=800\;\mathrm{MiB}
\]

Even if not all messages are 2 MiB at once, this extreme case shows that **sizing from average payload underestimates risk**. To keep it under control:

- Enforce an accepted message size limit.
- Use an object storage reference instead of stuffing very large files into RabbitMQ where appropriate.
- Set separate prefetch values for large-message queues vs. small-message queues.
- Measure heap used, allocation rate, GC pauses, RSS, and OOM behavior under a representative workload.
- Leave headroom for `maxConcurrentConsumers` scale-up or multiple replicas running together.

## 6. Consumer Fairness and the Risk of "Hoarding" Messages

With competing consumers on the same queue, the broker distributes deliveries based on readiness and QoS credits. A very high prefetch can allow one consumer to pull many messages before other consumers get a chance.

```mermaid
flowchart TB
    Q["Queue holding 600 messages"]
    A["Worker A: slow processing"]
    B["Worker B: fast processing"]
    QA["Many pre-delivered messages sitting unacked"]
    QB["Broker has fewer ready messages left for B"]
    Q -->|"Prefetch 250"| A
    Q --> B
    A --> QA
    QA --> QB
```

Potential consequences:

1. Worker A is slow yet already holds a large batch of unacknowledged messages.
2. Faster Worker B may run out of ready messages to process while A still has a backlog of unfinished work.
3. If A crashes, unacknowledged messages are returned to a deliverable state by the broker per its mechanism, triggering a wave of redeliveries.
4. Ordering, tail latency, and business execution counts can all be affected.

**Prefetch 1** usually distributes work more cleanly according to each consumer's completion speed, especially for slow tasks or highly variable processing times. The trade-off is potentially higher overhead when messages are very fast and network latency is significant.

If you need fairness, low latency, or tight bounds on held work, try **1–10** first and increase only with measured justification. Do not try to satisfy strict ordering rules by raising prefetch: multiple consumers or requeues can still scramble processing order relative to publish order.

## 7. Choosing Prefetch Using Two Constraints

You can approach the problem from two independent sides:

1. **Large enough not to create delivery wait gaps** under steady-state load.
2. **Small enough to respect memory limits, in-flight work, fairness, and recovery behavior.**

Let:

\[
P_{\mathrm{candidate}} =
\min(P_{\mathrm{pipeline}},\,P_{\mathrm{memory}},\,P_{\mathrm{fairness}})
\]

This is a **reasoning framework**, not a standard RabbitMQ algorithm. `Ppipeline` is the measured candidate that prevents delivery starvation; `Pmemory` is the memory-budget cap; `Pfairness` is the cap imposed by latency/fairness requirements. If the goals conflict, adjust concurrency, message size, processing speed, or infrastructure; a single value of P cannot solve everything.

### Suggested Starting Matrix for Experiments

| Workload | Priority | Initial Test Range (Not a Default Optimum) |
|---|---|---|
| Long tasks 0.5–5 s, expensive DB/API calls | Minimize pre-held messages, fairness, downstream control | **1, 2, 5, 10** |
| Medium tasks 20–200 ms, small–medium payloads | Balance latency hiding with memory | **5, 10, 20, 50** |
| Very fast tasks 1–5 ms, small messages | Reduce delivery wait and protocol overhead | **10, 25, 50, 100** |
| Large messages (hundreds of KiB to MiB) | Cap footprint / prevent OOM | **1, 2, 5**, budget upfront |
| Multiple consumers with highly skewed durations | Avoid trapping messages on slow consumers | **1, 2, 5** |
| Tasks requiring strict order or external QPS limits | Correctness/rate limit over throughput | **1 or small**, paired with dedicated concurrency design |

These ranges are merely **benchmark scenarios to find a starting point**. Do not apply one number across all queues. Use measurements from your own broker, queue type, network, payload size, and business logic.

## 8. Configuring Prefetch in Spring Boot with YAML

With `spring-boot-starter-amqp` and listeners using the **default simple container factory** configured by Spring Boot, you can declare:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 4
        max-concurrency: 8
        default-requeue-rejected: false
```

Meaning:

- `prefetch: 10`: expected unacked limit per consumer under the corresponding QoS.
- `concurrency: 4`: maintains four consumers, each processing messages according to its listener behavior.
- `max-concurrency: 8`: the simple container can scale up consumers when its scaling conditions are met; it does not mean eight consumers are always active.
- `acknowledge-mode: auto`: the container ACKs after the listener completes successfully; exceptions follow the error-handling mechanism.
- `default-requeue-rejected: false`: a message rejected due to a processing error is not requeued infinitely by default; using a DLQ requires a matching DLX, queue, and binding.

`guest/guest` is only for local RabbitMQ illustration; production must use dedicated accounts, secure credentials, TLS, and vhost permissions. If you declare a listener factory in Java as shown next, use **one clear configuration source** to avoid accidentally creating two factories with different prefetch values.

### If Using Direct Listener Containers

Spring AMQP also provides `DirectMessageListenerContainer` and `DirectRabbitListenerContainerFactory`, which organize consumers differently from the simple container. In Spring Boot, related settings live under `spring.rabbitmq.listener.direct.*`, and you must set `listener.type: direct` to use it.

**Do not set `simple.concurrency` or `simple.prefetch` and assume they apply to a direct container.** Verify the actual listener container type, consumers per queue, and property binding for your application version.

## 9. Java Example: Image Processing Consumer with Bounded Prefetch

This example uses **Spring Boot 3.x, Java 17+, and Spring AMQP**. The producer uses `RabbitTemplate` to send events to a direct exchange; the worker uses `@RabbitListener` to consume from a durable queue. Since this lesson focuses on QoS, actual image-processing logic is separated so you can benchmark with a service that has a representative workload.

### 9.1. Dependencies and Topology

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
```

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ResizeTopology {
    public static final String EXCHANGE = "image.events";
    public static final String QUEUE = "image.resize.requests";
    public static final String ROUTING_KEY = "image.resize";
    public static final String DEAD_EXCHANGE = "image.dead";
    public static final String DEAD_QUEUE = "image.resize.dlq";
    public static final String DEAD_KEY = "image.failed";

    @Bean
    public DirectExchange imageExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    public DirectExchange imageDeadExchange() {
        return new DirectExchange(DEAD_EXCHANGE);
    }

    @Bean
    public Queue resizeQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DEAD_EXCHANGE)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    public Queue resizeDeadQueue() {
        return QueueBuilder.durable(DEAD_QUEUE).build();
    }

    @Bean
    public Binding resizeBinding() {
        return BindingBuilder.bind(resizeQueue())
                .to(imageExchange()).with(ROUTING_KEY);
    }

    @Bean
    public Binding resizeDeadBinding() {
        return BindingBuilder.bind(resizeDeadQueue())
                .to(imageDeadExchange()).with(DEAD_KEY);
    }
}
```

Because the queue has a DLX configured, rejected messages without requeue can route to `image.resize.dlq`. This **does not mean** every consumer failure is properly handled by a DLQ alone: you still need monitoring, error classification, bounded retries, and a safe replay process.

### 9.2. Listener Factory with Explicit Prefetch, Concurrency, and ACK

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class ResizeWorkerConfiguration {
    @Bean("resizeListenerFactory")
    public SimpleRabbitListenerContainerFactory resizeListenerFactory(
            ConnectionFactory connectionFactory,
            SimpleRabbitListenerContainerFactoryConfigurer configurer) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);

        factory.setConcurrentConsumers(4);
        factory.setMaxConcurrentConsumers(8);
        factory.setPrefetchCount(10);
        factory.setBatchSize(1);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

With four active consumers, the preliminary unacked budget is `4 × 10 = 40` messages. When the container actually scales to eight consumers, the maximum budget grows to `8 × 10 = 80`. Therefore, **size memory for the peak consumer count that can be reached**, not just the minimum configuration.

`batchSize=1` illustrates a listener receiving one message at a time where the container does not buffer multiple messages for a single ACK. Certain batch/ACK features in Spring AMQP can automatically raise prefetch to accommodate `batchSize` or `messagesPerAck`. If batching is enabled, check the **effective prefetch** on the consumer rather than only reading a single setter.

### 9.3. Producer and Listener

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;

@Service
public class ResizePublisher {
    private final RabbitTemplate template;

    public ResizePublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void submit(String imageId) {
        if (imageId == null || imageId.isBlank()) {
            throw new IllegalArgumentException("imageId is blank");
        }
        template.convertAndSend(
                ResizeTopology.EXCHANGE,
                ResizeTopology.ROUTING_KEY,
                imageId);
    }
}

@Component
public class ResizeListener {
    @RabbitListener(
            id = "resize-worker",
            queues = ResizeTopology.QUEUE,
            containerFactory = "resizeListenerFactory")
    public void handle(String imageId) {
        if (imageId == null || imageId.isBlank()) {
            throw new IllegalArgumentException("imageId is blank");
        }
        // Demo: replace with real image processing, with timing and idempotency.
        System.out.println("Resizing image " + imageId);
    }
}
```

The two `public` classes in the producer/listener example belong in **two separate Java files** when implemented. This minimal code lacks a slow task and therefore **cannot be used to draw prefetch conclusions for real image processing**; replace it with a representative workload and measure under load.

If the producer sends large image files in the body instead of just `imageId`, memory consumption will be completely different. Benchmarks must use the exact payload type expected in production.

## 10. Measuring Processing Time Yourself to Choose Prefetch

Guessing processing time by intuition ("each task probably takes ~100 ms") easily leads to errors. With Micrometer and Spring Boot Actuator, you can time a specific business operation independently:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class TimedResizeService {
    private final Timer timer;

    public TimedResizeService(MeterRegistry registry) {
        this.timer = Timer.builder("app.image.resize")
                .description("Duration to process a resize job")
                .tag("operation", "resize")
                .register(registry);
    }

    public void process(String imageId) {
        timer.record(() -> {
            // Replace this with the actual resize task.
            if (imageId == null || imageId.isBlank()) {
                throw new IllegalArgumentException("imageId is blank");
            }
            System.out.println("Processed " + imageId);
        });
    }
}
```

When deploying, have the listener invoke `timedResizeService.process(imageId)` instead of processing inline; ensure you measure **the actual operation duration**, not just logging time. Never attach `imageId` or `eventId` as a Timer tag because cardinality can grow without bound.

Numbers to capture from the benchmark:

- **Median/P50** and **P95/P99** processing times: long tails affect fairness and latency.
- **Successful throughput** in messages/second, separated from retries.
- **Publish-to-completion latency** if an end-to-end SLO exists.
- **Queue ready/unacked**, active consumer count, and work distribution across consumers.
- **Heap, RSS, allocation rate, GC pauses**, CPU, network, DB connection pool, and external system rate limits.

Built-in `spring.rabbitmq.listener` timers can help measure listener invocations; `RabbitTemplate` metrics measure send duration, **not queue waiting time or broker publish confirmation time**. Combine broker metrics with business timers for a complete analysis.

## 11. Impact of ACK, Retry, Requeue, and Dead-Lettering

Choosing prefetch purely for throughput while forgetting acknowledgements can make the system unreliable.

### 11.1. Differences Between `AUTO` and `MANUAL`

- With `AcknowledgeMode.AUTO`, the container handles ACK/reject based on listener invocation outcome and the error policy. In the `batchSize=1` example, completing a message frees the corresponding QoS credit after ACK.
- With `AcknowledgeMode.MANUAL`, the application must ACK/NACK the exact delivery tag on the channel. If code forgets to ACK, the message continues occupying a prefetch slot; once full, the consumer can stop receiving more messages even though CPU is idle.
- With `AcknowledgeMode.NONE`, the broker uses auto-ack mode; the concept of "how many deliveries await application ACK" does not apply the same way as the other two modes. Do not raise prefetch to work around issues caused by `NONE`.

Illustrative manual ACK example:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(
    queues = "image.resize.requests",
    containerFactory = "manualAckListenerFactory")
public void processManually(Message message, Channel channel)
        throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();
    try {
        // Only ACK after business processing completes successfully and durably.
        doBusinessWork(message);
        channel.basicAck(tag, false);
    } catch (RuntimeException ex) {
        // Example: discard from queue; only appropriate if a DLX and error policy are configured.
        channel.basicNack(tag, false, false);
    }
}
```

**This is a standalone illustration**, requiring a `manualAckListenerFactory` with `AcknowledgeMode.MANUAL` and an implementation of `doBusinessWork(...)`. Do not enable both `AUTO` and `MANUAL` listeners on the same queue in a simple test. Production code must also handle ACK/NACK failures, retry policies, and unknown outcomes; never silently swallow business exceptions just to keep a consumer running.

### 11.2. High Prefetch Increases the Redelivery "Blast Radius"

A consumer holding 200 unacknowledged deliveries may lose its connection mid-flight. The broker can redeliver unconfirmed deliveries depending on persistence state and queue behavior. Applications must be idempotent if side effects already completed before the ACK reached the broker.

Low prefetch **reduces the amount of work in flight when a failure happens**, but does not provide an exactly-once guarantee; you still need `eventId`, unique constraints/inbox tables, and idempotency keys when calling external APIs.

### 11.3. Retry and DLQ Are Not Solved by Prefetch

Prefetch only bounds outstanding deliveries. It does not decide:

- How many times to retry when a listener throws an exception.
- How long to wait before retrying (backoff, delayed retry).
- Under what conditions to route a message to the DLQ.
- Whether a failing message can stall a worker or cause an infinite requeue loop.

To prevent poison messages from hurting throughput, configure bounded retries, a dead-letter topology, and an investigation/replay workflow. During benchmarks, **track retries, redeliveries, and DLQ counts separately**: if throughput goes up only because failing messages are discarded quickly, that is not a real improvement in successful business throughput.

## 12. Implications for Async Processing, Batching, and Downstream Systems

### Listeners Returning `CompletableFuture` or `Mono`

With listeners supporting asynchronous results, an invocation may return from Java before the work actually finishes; ACK can happen when the async result completes depending on the Spring AMQP mechanism. In that case, in-flight work count **differs** from synchronous listener thread count. You must measure:

- Incomplete asynchronous tasks.
- How acknowledgements tie to completion and error handling.
- Actual concurrency of the executor/reactive pipeline.
- Prefetched messages waiting because they cannot yet be processed.

Do not use the synchronous `C/T` formula to estimate throughput of a highly parallel async pipeline. Executor limits, connection pools, or downstream limits may determine throughput instead.

### Batch Listeners and Batch Acknowledgements

When `consumerBatchEnabled` or `batchListener` is enabled, the container can accumulate multiple messages and pass a list/batch to the listener. `batchSize` and batch wait time affect held message count, latency, and memory. Some configurations can cause effective prefetch to increase to satisfy the desired batch size.

Load-test with **production-like batch sizes**, because each element in the list may hold payloads and converted objects, creating a different footprint than single-message handling.

### Downstream Systems Are Often the Bottleneck

Suppose an application has eight consumers while the database only has four available connections. Raising prefetch to 250 does not create more database connections; it only increases waiting deliveries. If an external API caps requests at 30/second, raising concurrency above that limit can increase `429` errors, timeouts, retries, and mean processing duration.

Therefore, choose jointly:

- Concurrency suited to CPU and downstream capacity.
- Prefetch large enough to avoid pipeline starvation without holding excessive messages.
- Timeouts, rate limiting, and bounded circuit breakers/retries where needed.
- Memory budget calculated from real payloads and maximum worker count.

## 13. Controlled Benchmarks: How to Find a Good Prefetch

An "optimal" value only makes sense for a **specific workload and success criteria**. Use real RabbitMQ rather than invoking `@RabbitListener` methods directly or relying solely on `TestRabbitTemplate`: brokerless setups do not create QoS credits, unacked deliveries, or real prefetch distribution.

### 13.1. Preparation

1. Choose the queue type matching your system: classic/quorum queue, durability, routing, DLX, and ACK policy.
2. Use representative payloads: mix of small/large messages, size distribution, and processing duration.
3. Document producer count, consumer count, replicas, network, JVM settings, and DB/API pool sizes.
4. Define SLOs: completion throughput, end-to-end P95/P99, max heap/RSS, backlog recovery time, and error rate.
5. Include a warm-up period before measuring; keep all other variables fixed when changing one parameter.
6. Run long enough to observe steady state and at least one burst phase; separate metrics when the queue has a backlog vs. when it is nearly empty.

### 13.2. Suggested Trial Runs

For example, keeping four synchronous consumers fixed with a 50 ms/message workload:

| Run | Prefetch | Unacked Ceiling (4 Consumers) | What to Observe |
|---|---:|---:|---|
| A | 1 | 4 | Is speed limited by delivery wait gaps? |
| B | 5 | 20 | How much does throughput improve over A? |
| C | 10 | 40 | Does it reach the logic's maximum throughput? |
| D | 25 | 100 | Do latency/heap/fairness degrade? |
| E | 50 | 200 | Any meaningful gain, or just more in-flight messages? |
| F | 100 | 400 | Do backlog/unacked or GC increase needlessly? |

If runs B and C yield nearly identical throughput while D–F add no throughput and increase memory, lag, or unacked counts, **prefer the lowest value that stably meets the target**. Never pick the highest number just because it looks "stronger".

### 13.3. Separating Concurrency Effects from Prefetch

Once you have a candidate prefetch, test consumer counts **2, 4, 8**. If throughput scales nearly linearly as consumers increase and downstream systems remain healthy, the system was likely limited by per-consumer capacity. If it stops scaling, inspect CPU, DB pools, locks, and API rate limits rather than continuing to raise prefetch.

Note specifically: the Spring simple container can scale consumers dynamically under load. During benchmarks, either pin concurrency while tuning prefetch or at least record **actual consumer count over time** so you do not misattribute concurrency scaling gains to a prefetch change.

### 13.4. Testing Failure Paths

Do not measure only when broker and workers are healthy:

- Kill a consumer holding many unacked messages to measure redelivery volume and backlog recovery time.
- Suddenly slow down downstream dependencies; measure heap, unacked, queue ready, and timeouts.
- Inject 1% failing messages to check whether retries/DLQ stall consumers.
- Verify idempotency when crashing after DB writes but before the broker receives the ACK.
- Start an additional replica while the queue has a large backlog; observe fairness across consumers.
- For large messages, test bursts following a heavy-tailed size distribution to expose GC/OOM pressure.

## 14. Observing Performance and Locating Bottlenecks

In the RabbitMQ Management UI/API or exporter, key signals include:

| Metric | Symptom | Investigation Direction |
|---|---|---|
| `messages_ready` | Climbing continuously | Producer faster than consumers, or consumers disconnected |
| `messages_unacknowledged` | Approaching `C × P` | Consumers holding full prefetch; inspect processing/ACK |
| `consumers` | Fewer than expected | Connection recovery, permissions, container startup |
| Deliver rate | High while ACK rate is low | Unacked growing, slow processing or missing ACKs |
| ACK rate | Lower than publish rate long-term | Backlog trending upward |
| Redelivery rate | Spikes on worker crash/requeue | Check retries, idempotency, and business errors |
| Listener P50/P95/P99 | Long processing tail | DB/API/GC/locks, uneven workload |
| JVM heap/RSS/GC | Grows with prefetch, long pauses | Payloads, buffering, object allocation |
| DLQ depth | Grows with load | Business/schema/downstream errors, not just QoS |

Example RabbitMQ CLI command (run with an administrative account in an appropriate environment):

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers
```

To inspect prefetch per consumer, use the RabbitMQ Management UI or `rabbitmqctl list_consumers` with the fields supported by your running version. Do not assume `prefetch: 10` is active if a listener uses a different container factory.

### Diagnostic Checklist

**Case A — Queue ready grows, unacked very low:** there may be too few consumers or consumers are not receiving messages due to connections/bindings/permissions. Raising prefetch will not help if no consumers are active.

**Case B — Unacked near `C × P`, CPU/DB saturated:** the limit is in processing. Raising prefetch only holds more messages; prioritize cutting processing time or tuning concurrency.

**Case C — Prefetch 1, idle CPU, noticeable network latency:** try 5 or 10; measure throughput and p95 before deciding.

**Case D — Heap/GC rises sharply as prefetch grows:** lower P and bound payloads; inspect large messages, converters, and actual consumer count.

**Case E — One slow worker holds many messages while fast workers sit idle:** lower P to improve distribution, and review timeouts and task skew.

## 15. Common Misconceptions

**"Prefetch 100 means one consumer runs 100 tasks in parallel."** No. It limits pre-delivered unacknowledged messages; code concurrency is a separate matter.

**"Higher prefetch always means higher throughput."** Only until delivery wait gaps are eliminated. Beyond that, raising P brings little benefit while increasing footprint, unfairness, and redeliveries.

**"Prefetch 0 means just one message."** False. In RabbitMQ, 0 can mean unlimited under the applicable QoS; it is a risky choice for memory.

**"Average message size is enough to pick prefetch."** Insufficient. You must factor in peak sizes, payload parsing, max consumers, heap/RSS, and GC.

**"Raising prefetch lets logic handle 50 msg/s even if its capacity is 20 msg/s."** No. The gap between arrival and service rates still causes backlog accumulation.

**"Small prefetch guarantees zero duplicates."** No. Crashing after business side effects complete but before ACK still causes redelivery; idempotency is mandatory.

**"Once a batch listener is enabled, the prefetch setter is always the final cap."** Not necessarily. Some `batchSize`/`messagesPerAck` settings raise effective prefetch; inspect the running container.

**"Unacked equals 0 means the system has no work."** No. The queue may have many ready messages with no consumers, or the listener may use a different ACK mode/logic.

## 16. Quick Decision Workflow and Self-Check

For an initial choice, determine **T** (actual processing time, including P95/P99), **C** (current and maximum consumer count), **S** (peak payload size), memory budget **M** for in-flight work, and **fairness/SLO** requirements. Pick a few small prefetch levels to benchmark, eliminate any exceeding the memory budget, then keep **the smallest value that meets target throughput and latency** under load and fault conditions.

### Self-Check Questions

1. How does prefetch differ from `concurrentConsumers`? Does a consumer with prefetch 50 process 50 messages in parallel?
2. With 6 consumers and prefetch 20, what is the preliminary unacked ceiling? What makes the observed number lower?
3. If each message takes 250 ms and there are 4 synchronous consumers, roughly what is the ideal maximum throughput in messages/second?
4. Why do 1 MiB messages need a different prefetch than 1 KiB messages even at the same processing speed?
5. Why can raising prefetch cause fast consumers to get less work when a slow consumer already holds many unacked messages?
6. When a manual ACK is forgotten, what symptoms appear on the queue and in the application?
7. In what cases should you prioritize raising concurrency or optimizing downstream systems over increasing prefetch?
8. Why can't a benchmark using only `TestRabbitTemplate` prove RabbitMQ QoS limits?

**Key Takeaway:** **Prefetch is an unacknowledged delivery budget, not a count of parallel processing threads.** Choosing prefetch requires weighing processing time, delivery/ACK latency, consumer count, peak payload size, memory, and fairness together. Use `SimpleRabbitListenerContainerFactory.setPrefetchCount(...)` or the corresponding Spring Boot settings, measure against real RabbitMQ, and monitor ready/unacked, throughput, P95/P99, GC, retries, and DLQ. The goal is **the smallest prefetch that keeps the pipeline busy while staying memory-safe and reliable during failures**.

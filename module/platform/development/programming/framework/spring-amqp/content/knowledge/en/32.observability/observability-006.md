# Distinguishing Queue Wait Time from Processing Time

Users of a **Spring AMQP** system may report that "an order took 12 seconds to update", while `@RabbitListener` logs show processing took only 80 ms. Those two numbers do not necessarily contradict each other: the event may have **waited in RabbitMQ**, sat in a **client prefetch buffer**, or undergone **retries** before succeeding.

For reliable observability of asynchronous systems, distinguish at least three quantities:

- **Queue waiting time** (*queue residence time*): the interval from when a message enters a **specific queue** until the broker delivers it to a consumer.
- **Processing time** (*handler duration*): the time application code actually executes once the listener runs; this can include database calls, HTTP requests, business transformations, and transactions.
- **End-to-end latency** (*event latency*): the interval from a defined business or publish milestone until business results finish committing on the consumer. It can be far larger than either interval above.

This lesson belongs to the **Observability** chapter of the **SPRING_AMQP** module: combining `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, ACK/NACK, retries, dead-lettering, metrics, and distributed tracing to pinpoint where delays occur across layers. The emphasis is on **measuring the right quantity before optimizing**, rather than staring at a single "latency" chart and guessing the cause.

## 1. Timeline of a Message: Where Does It Wait, Where Is It Processed?

Suppose the Orders service saves an order, emits `OrderCreated`, RabbitMQ routes it to `billing.order-created`, and the Billing listener updates its database:

```text
Orders service         RabbitMQ broker                 Billing consumer
     |                      |                                |
t0   |  DB commit           |                                |
     |                      |                                |
t1   |-- publish ---------->|                                |
     |                      |                                |
t2   |                 enqueued into queue                   |
     |                      |                                |
     |                [WAITING: ready]                       |
     |                      |                                |
t3   |                      |------ delivery --------------->|
     |                      |                                |
     |                      |                  [client prefetch / dispatch]
t4   |                      |                         @RabbitListener starts
     |                      |                                |
     |                      |                         [BUSINESS PROCESSING]
     |                      |                                |
t5   |                      |                         DB commit succeeded
     |                      |                                |
     |                      |<--------- ACK -----------------|
t6   |                  broker records ACK                   |
     |                      |                                |
```

Define the milestones:

| Milestone | Meaning | Who can observe it? |
|---|---|---|
| `t0` | Source business transaction commits | Orders service or outbox source |
| `t1` | Publisher begins sending the message | `RabbitTemplate` / producer instrumentation |
| `t2` | Message is enqueued into the **target queue** | Primarily the broker; no standard per-message enqueue timestamp via `RabbitTemplate` |
| `t3` | Broker delivers message to connection/consumer | Broker and client at different observability layers |
| `t4` | `@RabbitListener` method begins handling | Application listener |
| `t5` | Business side effect / DB commit succeeds | Business service / DB |
| `t6` | Broker accepts the delivery ACK | Broker; does not coincide exactly with method return |

From this we get distinct intervals:

```text
Producer/outbox delay       = t1 - t0
Publish/routing overhead    = t2 - t1        (approximate, broker-dependent)
TRUE queue waiting          = t3 - t2
Consumer dispatch/prefetch  = t4 - t3
Business processing         = t5 - t4
ACK completion interval     = t6 - t5
End-to-end business latency = t5 - t0
Publish-to-handler latency  = t4 - t1
```

**Key distinction:** With instrumentation only on publisher and listener, we normally measure `t4 - t1`, **not directly** `t3 - t2`. The publish-to-handler span includes network transit, routing, waiting ready in the queue, consumer prefetch, dispatch, and clock skew if two hosts are involved.

If one exchange routes a message to **multiple queues**, each queue has its own `t2`, `t3`, and waiting time; there is no single universal "queue waiting time" across all subscribers.

## 2. How Does Queue Waiting Time Differ from Processing Time?

### 2.1. Queue Waiting Time

**Definition:** The message sits in the queue before the broker delivers it to a consumer. Wait time usually rises when publish rate exceeds consumer drain rate, consumers lack resources, or the broker is under pressure.

Example: a RabbitMQ queue has 20.000 `ready` messages, and consumers drain steadily at 200 messages/second. A newly arriving message may wait a long time even though each message processes quickly. However, **you cannot treat 20.000/200 = 100 seconds as an exact per-message measurement**: that is only an estimate under simple, steady conditions with no rate changes, priorities, requeues, or multiple routing paths.

### 2.2. Processing Time

**Definition:** Execution time of the listener/business handler logic; for example:

```java
@RabbitListener(queues = "billing.order-created")
public void process(String orderId) {
    billingService.createInvoice(orderId);
}
```

If instrumentation wraps `billingService.createInvoice`, the measured duration covers that code. If a timer wraps the listener method end-to-end, it includes method logic but **excludes** time waiting inside the broker, broker-to-client delivery transit, and the ACK round-trip after the listener returns under `AcknowledgeMode.AUTO`.

High handler duration can stem from database locks, slow queries, HTTP timeouts, CPU, GC, thread contention, or synchronous retries inside the method. Do not immediately blame RabbitMQ.

### 2.3. Publish-to-Consume Age Is a Proxy, Not Pure Queue Waiting

The publisher can attach `publishedAtEpochMs` in a header and the listener computes `now - publishedAtEpochMs` on entry. This is **message age upon listener entry**, useful for backlog alerts; however, it includes parts outside the broker queue:

- Publisher encoding/sending and network transit to the broker.
- Broker routing/persistence time, especially with durability or cluster replication.
- Time spent `ready` waiting for a consumer.
- Time after delivery while buffered in client prefetch.
- Clock skew between producer and consumer.
- On retry/requeue: age from the original publish may include time in retry queues, TTLs, dead-lettering, and earlier attempts.

Thus naming this `app.rabbit.receive.age` or `publish_to_listener_latency` reflects reality much better than calling it `queue_wait_ms`.

## 3. Reading RabbitMQ Queue Metrics Properly

The RabbitMQ Management API/Prometheus plugin provides signals about **counts and rates**, rather than directly returning a standard per-message wait-time histogram for every queue.

| Common metric / field | Correct interpretation | What **cannot** be inferred directly |
|---|---|---|
| `messages_ready` | Messages in the queue ready to be delivered to consumers | Not wait milliseconds |
| `messages_unacknowledged` / `messages_unacked` | Delivered messages not yet ACKed | Does not mean all are actively executing inside a listener |
| `messages` | Total ready + unacked | Cannot separate broker wait from client wait |
| Publish rate | Rate of messages arriving at broker/exchange/queue | Not successful business processing throughput |
| Deliver/get rate | Rate of broker deliveries or app `basic.get` | Not DB commit throughput |
| Ack rate | Rate of consumer acknowledgments | Does not necessarily equal successful business side effects |
| Redelivery rate | Frequency of messages delivered again | Does not tell exact message age or per-ID retry count |
| DLQ depth | Messages currently sitting in the dead-letter queue | Does not reveal root cause or completion latency |
| Consumers / channel count | Consumer count and resources | Does not by itself prove consumers are healthy/effective |

**`ready` vs. `unacked` is diagnostic:**

- `ready` rising while `unacked` stays low: missing consumers, insufficient drain capacity, or routing to a queue with no active receiver.
- `unacked` rising high: broker delivered messages, yet ACKs are slow; causes include slow handlers, unfinished transactions, **oversized prefetch**, hung consumers, or stalled connections.
- Both high: incoming load exceeds processing capacity—consumers have both a queue backlog and many unacked deliveries in flight.
- Both low yet users still see slowness: delay before publish (outbox), retries on another queue, consumer in-memory backlog, network latency, or downstream system delays.

**Remember:** `unacked` is not synonymous with `currently executing`. With `prefetchCount=50` on a sequential consumer, the broker may hold dozens of unacked deliveries for that client while only a single message runs business code.

## 4. Role of Prefetch, Concurrency, and ACK

### 4.1. Prefetch Shifts Waiting from Broker to Client

Suppose a sequential consumer has `prefetch=20`:

```text
RabbitMQ queue                       Consumer process
 ready: 100                             |
   |                                    |
   +---- broker delivers 20 ----------->| buffered/unacked: 20
                                        |
                                        +--> handler M1 running
                                        |    M2..M20 awaiting callback
                                        |
 broker ready: 80                       |
 broker unacked: 20                     |
```

For M20, broker wait ended when the broker delivered it (`t3`), **yet its handler has not started (`t4`)**. Looking only at `messages_ready` makes the backlog look smaller; looking only at the handler timer hides the time M20 spent inside the prefetch buffer.

Raising `prefetch` from 20 to 200 may drop `ready` faster while latency to actual processing **does not improve proportionally**; it can even worsen if one consumer hoards too many unacked deliveries.

### 4.2. Concurrency and Throughput Ceiling

Suppose a handler has p95 = 120 ms across 4 independent consumers; maximum messages/second depends on the full latency distribution, CPU, DB, threads, batching, and redeliveries. Never compute an exact `4 / 0.12` from p95 alone, because **p95 is not the mean**.

Commonly tuned parameters:

```java
@Bean("billingListenerFactory")
SimpleRabbitListenerContainerFactory billingListenerFactory(
        ConnectionFactory connectionFactory) {

    SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();

    factory.setConnectionFactory(connectionFactory);
    factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
    factory.setConcurrentConsumers(2);
    factory.setMaxConcurrentConsumers(8);
    factory.setPrefetchCount(10);
    factory.setDefaultRequeueRejected(false);
    return factory;
}
```

Classes come from `org.springframework.amqp.rabbit.config`, `org.springframework.amqp.rabbit.connection`, `org.springframework.amqp.core`, and `org.springframework.context.annotation`. Setting `defaultRequeueRejected(false)` here is suitable only when the queue has a valid DLX and dedicated retry/backoff policy; do not copy to production if default requeue behavior is intended.

**Measure before raising concurrency:** more consumers can worsen DB lock contention, downstream HTTP rate limits, and processing p99. If a workload requires per-aggregate ordering, higher concurrency also increases out-of-order risk.

### 4.3. ACK Does Not Coincide with Business Completion

In `AcknowledgeMode.AUTO`, the framework normally ACKs when the listener returns normally; if the listener throws, the container rejects/requeues per policy. However, **measuring duration up to the `return` line does not necessarily include broker ACK round-trip latency**.

If the DB commits and the connection drops before ACK, the message can be redelivered. A fast handler **does not guarantee** end-to-end exactly-once completion; idempotency and redelivery-rate tracking remain essential.

## 5. Designing the Metric Set: Separate at Least Three Timers

Design metrics whose **names explicitly state boundaries**, units, and timestamp sources:

| Suggested application metric | Start → end boundary | Interpretation |
|---|---|---|
| `app.rabbit.producer.send.duration` | Enter send method → send method returns | Execution time of publisher call; confirm may not have arrived |
| `app.rabbit.publisher.confirm.duration` | Publish → broker confirm received | Broker confirm round-trip/commitment, not business processing |
| `app.rabbit.receive.age` | `publishedAtEpochMs` → listener callback entry | Publish-to-listener latency (**wait proxy**, not pure queue residence) |
| `app.rabbit.handler.duration` | Listener entry → business logic returns/throws | Application-side processing duration |
| `app.rabbit.business.commit.duration` | DB transaction start → commit | DB portion of handling; may differ from handler duration |
| `app.rabbit.business.end_to_end.duration` | Source domain event commit → consumer DB commit | End-to-end business latency; may span outbox and multiple queues |
| `app.rabbit.retry.age` | Original publish → current retry attempt | Event age during retries; distinguish queue hopping |
| `app.rabbit.dlq.oldest.age` | Chosen origin milestone → measurement time in DLQ | Tracks unresolved failed events |

Not every system can measure every timer. An application with only publisher and listener **cannot know exact `t2` enqueue and `t3` delivery** without broker-provided signals. When exact queue residence is required, you need broker-level tracing/instrumentation or a supported, verified broker timestamping extension; producer-attached fields provide only an **approximation**.

### 5.1. Same Label "Latency", Hundreds of Times Apart

Example for one message:

| Interval | Illustrative value |
|---|---:|
| Domain commit → outbox relay publish | 900 ms |
| Publish → broker enqueue | 20 ms |
| Waiting ready in queue | 6.000 ms |
| Delivered → listener starts (prefetch/dispatch) | 1.500 ms |
| Handler / DB | 80 ms |
| Broker records ACK | 5 ms |
| **Total until consumer DB commit** | **8.500 ms** |

A dashboard showing only `handler p95=80ms` can fool the team into thinking the app is fast while business events actually take 8,5 seconds to take effect. Conversely, seeing a 7.520 ms message age and shouting "DB is slow" leads engineering to optimize the wrong layer.

## 6. Measuring Publish-to-Listener Age and Handler Duration with Micrometer

This section uses **Spring Boot 3.x, Spring AMQP 3.x, Micrometer**, Java 17+. These are **application-side** instrumentation examples; they do not directly measure broker enqueue/dequeue. Real projects should include Actuator and an appropriate Prometheus/OpenTelemetry Micrometer registry.

### 6.1. Attaching a Timestamp When Sending with RabbitTemplate

The producer attaches a timestamp at publish time; **do not treat RabbitMQ's default timestamp property as an enqueue clock**, because RabbitMQ AMQP 0-9-1 does not automatically supply a standard per-message enqueue timestamp through `RabbitTemplate`.

```java
@Service
public class OrderEventPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String eventId, String jsonPayload) {
        rabbitTemplate.convertAndSend(
                "orders.events",
                "orders.created",
                jsonPayload,
                message -> {
                    MessageProperties props = message.getMessageProperties();
                    props.setHeader(
                            "publishedAtEpochMs", System.currentTimeMillis());
                    props.setMessageId(eventId);
                    props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
                    props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                });
    }
}
```

Required imports: `org.springframework.amqp.rabbit.core.RabbitTemplate`, `org.springframework.amqp.core.MessageProperties`, `org.springframework.amqp.core.MessageDeliveryMode`, `org.springframework.stereotype.Service`.

`publishedAtEpochMs` is generated by the producer. It estimates message age at the consumer when clocks are reasonably synchronized; **it is not the broker enqueue timestamp**. When a message is requeued or dead-lettered, the original publish timestamp may remain, so observed age includes prior waits and retries.

When using a **transactional outbox**, also separate `occurredAt` (domain event time) from `publishedAtEpochMs` (relay publish time). An event can sit in the outbox long before the broker ever sees it. To measure *from intent to send*, record the outbox commit/creation time using the database clock and track **outbox lag** separately.

### 6.2. Consumer Measures Two Separate Quantities

```java
@Component
public class BillingListener {

    private final BillingService billingService;
    private final Timer successTimer;
    private final Timer failureTimer;
    private final Timer receiveAgeTimer;
    private final Counter invalidTimestampCounter;

    public BillingListener(
            BillingService billingService, MeterRegistry registry) {
        this.billingService = billingService;

        this.successTimer = Timer.builder("app.rabbit.handler.duration")
                .tag("queue", "billing.order-created")
                .tag("result", "success")
                .publishPercentileHistogram()
                .register(registry);

        this.failureTimer = Timer.builder("app.rabbit.handler.duration")
                .tag("queue", "billing.order-created")
                .tag("result", "failure")
                .publishPercentileHistogram()
                .register(registry);

        this.receiveAgeTimer = Timer.builder("app.rabbit.receive.age")
                .description("Publisher timestamp to listener entry")
                .tag("queue", "billing.order-created")
                .publishPercentileHistogram()
                .register(registry);

        this.invalidTimestampCounter = Counter.builder(
                        "app.rabbit.receive.timestamp.invalid")
                .tag("queue", "billing.order-created")
                .register(registry);
    }

    @RabbitListener(queues = "billing.order-created")
    public void onMessage(Message message) {
        // Capture timestamp immediately when callback starts, before business code.
        long entryEpochMs = System.currentTimeMillis();
        long startNanos = System.nanoTime();
        boolean success = false;

        recordMessageAge(message, entryEpochMs);

        try {
            billingService.handle(message.getBody());
            success = true;
        } finally {
            long nanos = System.nanoTime() - startNanos;
            (success ? successTimer : failureTimer)
                    .record(nanos, TimeUnit.NANOSECONDS);
        }
    }

    private void recordMessageAge(Message message, long entryEpochMs) {
        Object raw = message.getMessageProperties()
                .getHeaders().get("publishedAtEpochMs");

        if (!(raw instanceof Number number)) {
            invalidTimestampCounter.increment();
            return;
        }

        long ageMs = entryEpochMs - number.longValue();

        // Illustrative 7-day threshold; exclude clock skew/invalid values.
        if (ageMs < 0 || ageMs > Duration.ofDays(7).toMillis()) {
            invalidTimestampCounter.increment();
            return;
        }

        receiveAgeTimer.record(ageMs, TimeUnit.MILLISECONDS);
    }
}
```

Typical imports:

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;
```

What the example records:

- `app.rabbit.receive.age` **once on handler entry**, before processing; records `now - publishedAtEpochMs`.
- `app.rabbit.handler.duration` using the **monotonic clock** `System.nanoTime()` within the **same process** to avoid anomalies from wall-clock adjustments.
- `result=success/failure` based on whether the business method returns or throws. If the method swallows exceptions and returns normally, instrumentation records success too; business code must propagate errors properly.
- When `BillingService.handle` wraps a DB transaction, measuring around the call includes transaction proxy completion when invoked through another Spring bean.

**Limitation:** This Timer measures the listener method body, **not broker ACK/NACK completion**, and excludes wait time from prefetch dispatch to callback entry. Broker metrics and traces are still needed for the remaining segments.

### 6.3. Distinguishing Time Sources and Clock Skew

Two distinct measurement approaches exist:

| Measurement approach | Clock | Properties |
|---|---|---|
| `System.nanoTime()` around code inside the same JVM | Monotonic elapsed clock | Ideal for handler duration; never compare directly across two machines |
| Epoch timestamps at producer and listener | Cross-machine wall clock | Useful for event age **when NTP/chrony is synchronized**, still has drift |
| Broker-recorded enqueue/deliver timestamps | Broker/observability extension | Closer to true queue wait, but requires specific support |
| JSON `occurredAt` timestamp | Domain clock / DB time | Measures age since business occurrence, not publish/queue wait |

A message produced on a host whose clock runs 5 seconds ahead of the consumer can yield a **negative age**. Do not silently clamp negative ages to 0 and distort the histogram; increment `invalid_timestamp` and check clock sync and parsing.

**Never compare `System.nanoTime()` across two JVMs/processes**, because values are only meaningful as differences within the same monotonic clock domain.

## 7. Micrometer Observation, Tracing, and Built-In Spring AMQP Timing

Spring AMQP integrates with Micrometer in two ways.

### 7.1. Legacy Listener Timer

In Spring AMQP versions with Micrometer support (2.2+), listener containers can record an automatic timer when a suitable `MeterRegistry` is present. The typical name is `spring.rabbitmq.listener` with tags such as `listenerId`, `queue`, `result`, and `exception`.

This timer measures **application-side listener execution** and does not become a per-message queue-wait histogram. With multiple consumers or prefetch, time spent in client buffers or the broker cannot be deduced from this timer alone.

### 7.2. Observation/Tracing (Spring AMQP 3.0+)

Since Spring AMQP 3.0, `RabbitTemplate` and listener containers support **Micrometer Observation**. When `observationEnabled` is enabled, Observation manages timers/traces and **replaces the basic legacy Micrometer listener timers on that container**; do not treat them as two independent measurements.

Illustrative configuration:

```java
@Configuration
public class RabbitObservationConfiguration {

    @Bean
    RabbitTemplate observedRabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setObservationEnabled(true);
        return template;
    }

    @Bean("observedListenerFactory")
    SimpleRabbitListenerContainerFactory observedListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setObservationEnabled(true);
        return factory;
    }
}
```

If `@RabbitListener` uses the factory above, specify `containerFactory="observedListenerFactory"`. With Spring Boot auto-configuring a default template/container, use the corresponding properties/customizers; do not create extra beans solely for instrumentation and accidentally drop earlier settings such as converters, concurrency, retries, or `RabbitAdmin`.

Spring AMQP 3.x documentation lists Observation metrics such as `spring.rabbit.listener`, `spring.rabbit.template`, and related long-task timers. Exact names/labels depend on version and backend; **do not equate `spring.rabbitmq.listener` (legacy timer) with `spring.rabbit.listener` (Observation)**.

With Micrometer Tracing/OpenTelemetry/Zipkin or another tracing backend and proper propagation, a trace links publish and receive spans, letting you inspect a message's path across services. **Span lifetime covers only instrumented execution**, not idle time sitting inside the broker unless broker-side instrumentation exists. Tracing is also sampled, so individual sample traces cannot replace full-traffic latency distributions.

### 7.3. Never Put `eventId` in Metric Labels

Sensible tags: `service`, `queue`, `listener`, `result`, `exception.category`, `environment` from a bounded set. Never use `eventId`, `orderId`, timestamps, or correlation IDs as metric tags: unbounded cardinality strains Prometheus and the metrics backend.

Put message IDs/correlation IDs in **structured logs/traces** with proper access controls and without sensitive payload content. Dashboards rely on aggregated metrics; drill down into traces/logs when investigating a specific message.

## 8. Dashboards: Placing Charts Side by Side

A useful dashboard for every critical queue should include:

| Chart group | What to show | Diagnostic question |
|---|---|---|
| Queue depth | Ready, unacked, total messages | Are messages stuck in the broker or already delivered? |
| Throughput | Publish, deliver, ACK, redelivery per second | Does ingress exceed drain rate? |
| Latency histograms | Receive age p50/p95/p99; handler duration p50/p95/p99 | Is slowness due to backlog or per-message execution? |
| Downstream | DB query/transaction time, HTTP dependency time | Which resource is slowing down the handler? |
| Errors | Listener failures, retries, NACK/reject, DLQ count | Are there retry loops or poison messages? |
| Capacity | Consumer count, prefetch, thread pools, CPU/GC, DB pool | Is parallelism missing or downstream overloaded? |
| End-to-end | Domain event commit → consumer DB commit | Are actual business SLAs being met? |

The RabbitMQ Prometheus plugin exposes detailed metrics such as `rabbitmq_detailed_queue_messages_ready` and `rabbitmq_detailed_queue_messages_unacked` when scraping **the right detailed endpoint and metric families**. Never assume every installation exposes those series on default `/metrics`. Metric names, labels, endpoints, and data availability must be verified in your deployed environment.

**Illustrative** PromQL queries when histograms are exported by Micrometer/Prometheus under these names:

```promql
# p95 publish-to-listener age, in seconds
histogram_quantile(
  0.95,
  sum by (le, queue) (
    rate(app_rabbit_receive_age_seconds_bucket[5m])
  )
)

# p95 handler duration, in seconds
histogram_quantile(
  0.95,
  sum by (le, queue) (
    rate(app_rabbit_handler_duration_seconds_bucket[5m])
  )
)
```

`*_bucket` series appear only when timers are configured to publish histograms and the registry/backend supports them. Because Prometheus `Timer` exports typically use **seconds**, never compare a seconds chart directly against a millisecond SLO without unit conversion.

**Never add p95 queue age to p95 handler duration and call it p95 end-to-end.** Percentiles are not linearly additive: the two messages defining each p95 can be completely different messages. To get end-to-end p95, measure end-to-end latency directly per event.

## 9. Symptom Patterns and Root-Cause Analysis

| Symptom | First hypothesis to test | Verification action |
|---|---|---|
| `ready` rising; receive age rising; handler p95 steady and low | Consumer throughput cannot keep up with publish rate | Check rates, consumer count, CPU, missing listeners |
| `unacked` rising; handler duration high | Slow business processing / DB / HTTP | Compare DB traces/spans, pool usage, downstream latency |
| `ready` dropping; `unacked` high; handler still fast | Prefetch too large, deliveries buffered on client, stuck ACKs, or incomplete timing | Try lowering prefetch; check consumer utilization, connections/ACKs |
| `ready` low; receive age high | Slow outbox, network/routing, prefetch buffer, clock skew, retry queue | Measure producer/outbox lag, NTP, retry path, and timestamps |
| Handler p99 high, CPU low | DB locks, I/O, HTTP timeouts, or thread pool waits | Inspect dependency metrics, traces, and thread dumps |
| Redeliveries rising, DLQ rising | NACK/requeue loop, poison messages, unstable downstream | Classify exceptions, retry delays, and limits |
| Publish confirm latency high while consumer processing normal | Broker/network/durability or publisher path slow | Check publisher confirm timer, disk alarms, cluster health |
| Only one event type has high receive age | Dedicated queue/partition routing, oversized payloads, or specialized handler | Group by bounded queue/event type |
| p50 healthy, p99 terrible | Long-tail dependencies, retries, GC, lock contention | Inspect histograms and slow traces, not just averages |

This table lists **hypotheses**, not certain conclusions from a single metric. Every operational decision should rest on **at least one queue-depth signal, one latency signal, and one rate/processing signal**.

### 9.1. Example 1: Mistaking Capacity Backlog for Slow Processing

- Publisher rate: 500 messages/second.
- Steady ACK rate: 300 messages/second.
- `messages_ready` climbing steadily.
- Handler p95: 35 ms, virtually unchanged.
- `receive.age` p95: climbs from 0,5 seconds to 45 seconds.

**Interpretation:** Individual handlers have not slowed down, yet total processing capacity is below ingress, so backlog accumulates. Prioritize checking consumer count, downstream capacity, concurrency/partitioning, and burst handling; micro-optimizing per-message SQL alone may not meet throughput demand without sizing it first.

### 9.2. Example 2: Database Bottleneck

- `messages_unacknowledged` climbs.
- Handler p95 jumps from 80 ms to 2.800 ms.
- DB connection pool hits max; query lock wait climbs.
- `messages_ready` may climb shortly afterward because consumers take longer.

**Interpretation:** The bottleneck sits in processing resources. Scaling consumers indefinitely will worsen DB contention. Optimize transactions/queries, control concurrency, apply backpressure, or split workloads.

### 9.3. Example 3: Prefetch Hiding the Backlog

- `prefetchCount` raised from 10 to 200.
- `messages_ready` drops quickly, `messages_unacknowledged` rises.
- Handler duration stays unchanged.
- `receive.age` stays high because received messages sit waiting before dispatch.

**Interpretation:** The broker queue looks "lighter", yet waiting merely moved into the consumer buffer. Combine ready/unacked/receive age to avoid misleading optimizations.

## 10. Wait Estimation Formula and Its Limits

Under **fairly steady-state** conditions, Little's Law states:

\[
L = \lambda W
\]

Where `L` is the average number of messages inside a **defined measurement boundary**, `λ` is steady throughput, and `W` is the average time a message spends inside that boundary.

An idealized example:

- Average `messages_ready = 1.000`.
- Steady drain rate around `100 messages/second`.
- No priorities, bursts, significant retries/requeues, and long-term arrival/departure balance.

When these assumptions hold, `W_ready ≈ 1.000 / 100 = 10 seconds` estimates **average time in the ready state**, not p95/p99. On a **continuously growing** queue, stationarity/steady-state breaks down, so using this division to report "actual queue wait" is invalid.

Also distinguish **time-averaged ready count** from a **point-in-time ready snapshot**: one anomalous instant does not represent average `L`. If ACK rate differs from delivery rate due to batching, retries, or redeliveries, carefully match the rate to the measurement boundary.

**Conclusion:** Queue depth and rates are valuable for **forecasting and confirming trends**, but never replace timestamp/latency instrumentation at exact boundaries.

## 11. Retries, Dead-Lettering, and the Meaning of "Message Age"

A message can traverse multiple queues:

```text
orders.events -> orders.work
                     |
                     | failure
                     v
                 orders.retry (TTL 30s)
                     |
                     | dead-lettered back
                     v
                 orders.work
                     |
                     | retries exhausted
                     v
                 orders.dead
```

When a message is routed back:

- **Event age** from `occurredAt` keeps climbing; useful for business SLOs and stale-event alerts.
- **Age since initial publish** also keeps climbing if `publishedAtEpochMs` is preserved, including the 30 seconds in the retry queue.
- **Time in the current queue** starts when the message enters that queue; distinct from multi-queue event age.
- An application republish may stamp a new timestamp; then `publishedAtEpochMs` measures age since the **new publish**, unless `originalPublishedAt` is also preserved.
- RabbitMQ's `x-death` header on dead-lettered messages helps trace dead-letter history, **not as a universal latency clock**; messages can be requeued/redelivered without carrying identical `x-death` traces.

If a dashboard mixes fresh first-attempt messages with messages retried 10 minutes ago, `receive.age` p99 can spike even while wait time **in the current work queue** remains low. Segment appropriately by **delivery attempt, retry path, or event age**, while keeping an overall end-to-end business metric.

**"Message entered the DLQ" does not mean processing is complete.** It was only quarantined for investigation/replay. Business completion SLOs must define explicit rules for permanently failed events.

## 12. SLOs and Alerting: Tracking Actual Business Experience

A useful SLO clearly specifies **subject**, **start boundary**, **completion boundary**, and **percentile target**:

| Example SLO | Measurement boundary | Alerting / analysis note |
|---|---|---|
| 95% of `OrderCreated` reach listener within 2 seconds | Producer publish → listener callback | Watch for proxies and clock skew |
| 99% of handlers finish within 500 ms | Handler entry → transaction commit/throw | Evaluates DB/HTTP latency |
| 99% of invoices created within 10 seconds of order DB commit | Domain commit → billing DB commit | Includes outbox, broker, retries, and processing |
| No outbox event pending longer than 1 minute | Outbox created/committed → relay publish confirmed | Catches delays **before** the broker queue |
| Critical DLQ events resolved within 30 minutes | Event enters DLQ → triage/replay completes | Requires separate operational state tracking |

These are **illustrative thresholds**, not fixed RabbitMQ standards. Set thresholds from real SLAs, traffic distributions, peak hours, and recovery requirements.

Suggested layered alerting:

1. **End-to-end latency** breaches SLO: impacts users; trigger business-level alert.
2. **Receive age and queue ready** climb together: investigate processing capacity and backlog.
3. **Handler duration and unacked** climb together: investigate downstream/DB/prefetch/ACK.
4. **Redeliveries, retries, or DLQ** climb abnormally: investigate poison messages and retry policies.
5. **Invalid timestamp counter** rises: clock drift or mapping/serialization bug; temporarily distrust receive-age charts.
6. **Queue has zero consumers** or listener stopped: alert independently—never wait for p95 latency alerts when zero messages are being processed to record latency.

**Survivorship bias:** When a queue backs up severely, messages that have not reached the listener **do not appear in the receive-age histogram**. Processed-message latency can look pristine while thousands of unseen messages pile up. Always pair application histograms with `messages_ready`, backlog age (where measurable), and consumer health.

## 13. Hands-On Lab: Simulating and Isolating Root Causes

Prepare RabbitMQ with `orders.events`, durable queue `billing.order-created`, proper binding, a `RabbitTemplate` producer, and a `@RabbitListener` consumer. Enable RabbitMQ Management or the Prometheus plugin, Micrometer/Actuator, and the instrumentation from Section 6.

### Experiment 1 — Steady-State Baseline

Publish 100 events/second with 2 consumers, each handling messages in ~10–20 ms (simulated in a test handler). Record ready/unacked, publish/ACK rates, handler p50/p95/p99, and receive-age p50/p95/p99. Verify differences over time, not from a single snapshot.

### Experiment 2 — Slowing Down the Handler

Add a slow database call or an illustrative 300 ms sleep inside the handler **in a test environment only**. Observe the handler timer rising first, followed by unacked/ready climbing if ingress exceeds capacity. Use traces to identify the exact slow DB/HTTP segment.

### Experiment 3 — Increasing Publish Rate

Keep handler latency nearly constant while raising publish rate beyond processing capacity. Observe `ready` and `receive.age` climb even though handler duration barely changes. Explain via throughput/bottlenecks.

### Experiment 4 — Changing Prefetch

With a sequential handler, test `prefetch=1`, `prefetch=10`, then `prefetch=100`. Watch how `ready` shifts into `unacked`, whether `receive.age` improves, and whether fairness across consumers skews.

### Experiment 5 — Losing All Consumers

Stop all consumers while continuing to publish. `Ready` climbs, and **the handler histogram produces no new samples**. When consumers restart, `receive.age` spikes for the backlogged messages. This demonstrates why system health cannot be judged from listener timers alone.

### Experiment 6 — Retry Queue

Have a specific event type always throw an exception so it cycles through a TTL retry queue and back to the work queue. Compare `event age` from original publish against wait time in the current queue. Observe redelivery/DLQ and never mistake a 30-second retry delay for a 30-second handler.

### Experiment 7 — Slow Outbox

If the producer uses a transactional outbox, pause the relay after DB commit. RabbitMQ queues may show zero backlog, yet latency from `occurredAt` to consumer still grows. Measure outbox pending age separately from producer publish-to-listener age.

### Experiment 8 — Clock Skew

In test, simulate a producer timestamp 5 seconds ahead of the consumer (edit **the header value** rather than changing the host clock). Verify `invalid_timestamp` increments instead of clamping negative age to 0. Fix timestamp/clock sync and re-verify.

### Experiment 9 — Consumer Crash Before ACK

Let the business DB commit, then drop the channel/consumer connection before ACK (fault injection test). The message may redeliver. Track duplicate/redelivery rates and prove the idempotent handler does not create two invoices; never treat a handler success timer as proof the ACK reached the broker.

### Experiment 10 — SLOs and Multi-Signal Alerting

Set lab-appropriate SLOs for publish-to-listener p95 and handler p95. Trigger three scenarios: queue backlog, slow handler, and oversized prefetch. Confirm alerts distinguish the cause via ready/unacked/latency instead of emitting one generic "RabbitMQ slow" alert.

**Pass criteria:** Learners distinguish true queue residence from the publish-to-listener proxy; interpret ready/unacked properly; measure handlers with a monotonic clock; recognize prefetch/retry/outbox effects; and design dashboards/SLOs immune to missing samples or clock skew.

## 14. Common Misconceptions

| Misconception | Accurate fact to remember |
|---|---|
| "`@RabbitListener` ran in 50 ms, so end-to-end latency is 50 ms." | Messages may have waited seconds in the broker, client buffer, or outbox. |
| "`messages_ready=0` means the system has no backlog." | Messages may be unacked/prefetched or waiting in retry/outbox. |
| "`messages_unacked` are all actively executing in Java code." | Many may be sitting in the consumer prefetch buffer. |
| "The producer timestamp header is when the broker enqueued the message." | It is when the producer stamped it; network transit and routing came later. |
| "`now - publishedAt` is exact queue waiting time." | It is publish-to-listener age, subject to clock skew and extra hops. |
| "Lowering `ready` by raising prefetch definitely cuts latency." | It may just move wait time to the client while raising unacked. |
| "Micrometer listener timer measures how long a message sat in the queue." | The timer measures listener execution, not queue residence. |
| "p95 queue + p95 handler = p95 end-to-end." | Percentiles do not add simply; measure end-to-end directly. |
| "If the age histogram looks good, there is no backlog." | Unconsumed messages emit no samples; always check queue depth. |
| "High age on a retried message means the work queue is slow." | Age may include time spent in retry queues and prior attempts. |
| "`System.currentTimeMillis` is accurate enough across any host." | Clocks drift; use NTP sync and sanity checks. |
| "Adding consumers always reduces processing time." | It can raise DB contention, break ordering, and worsen p99. |

## 15. Self-Check Questions

1. What is the difference between `t3 - t2` and `t5 - t4` on the timeline?
2. If `messages_ready` rises while handler p95 stays flat, which hypothesis fits better: slower individual handlers or insufficient overall throughput?
3. Why can a message that moved from `ready` to `unacked` still not have entered the handler?
4. Why is `nowConsumer - timestampProducer` not exact queue waiting time?
5. With `defaultRequeueRejected=true` and repeated requeues, how does the original timestamp affect the age chart?
6. A queue has 0 ready messages and its listener is stopped; can handler timers alone alert you to the outage?
7. Why is `System.nanoTime()` better than `currentTimeMillis()` for measuring duration **inside a single JVM**?
8. Can you sum two p95 values to get the p95 of total latency?
9. If the DB commits successfully but the broker ACK is lost, what does the handler success metric prove and what does it fail to prove?
10. Why must `messages_ready`/`unacked` be viewed alongside latency histograms instead of histograms alone?

**Answer hints:** (1) queue waiting vs. business processing; (2) insufficient throughput/capacity; (3) prefetch/consumer buffer/dispatch; (4) includes publish, network, routing, broker wait, client wait, and clock skew; (5) age climbs across attempts; (6) no, need health/consumer count; (7) monotonic elapsed time; (8) no; (9) handler finished, yet ACK may not have reached the broker; (10) avoids survivorship bias and separates waiting from processing.

## 16. Summary

**Queue waiting time** is time spent in a broker queue before delivery; **processing time** is business code execution time; **end-to-end latency** can span outbox, publish, routing, queue waiting, prefetch, processing, and ACK. Never call `publishedAt → @RabbitListener` pure queue residence: it is **publish-to-listener age**, a helpful proxy that blends multiple segments and depends on clocks.

With Spring AMQP, measure handler duration using Micrometer/Observation, stamp timestamps with clear provenance for message age, watch `messages_ready` and `messages_unacknowledged` on RabbitMQ alongside publish/ACK rates, redeliveries, retries, and DLQs. Only when **count, rate, and latency metrics** are placed side by side can a team separate queue backlog, client buffering, slow business logic, and downstream failures—and optimize the right part of an asynchronous system.

### References

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue metrics `messages_ready`, `messages_unacknowledged`, and publish/deliver rates.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): Prometheus metrics and detailed queue metrics.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): unacknowledged messages and prefetch impact.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK, redelivery, and publisher confirms.
- [Spring AMQP — Micrometer Integration](https://docs.spring.io/spring-amqp/reference/3.2/amqp/receiving-messages/micrometer.html): listener timers and tags.
- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/3.2/amqp/receiving-messages/micrometer-observation.html): observation for `RabbitTemplate`/listener containers.
- [Spring AMQP — Observability Metrics](https://docs.spring.io/spring-amqp/reference/3.2/appendix/micrometer.html): observation metric names and conventions.

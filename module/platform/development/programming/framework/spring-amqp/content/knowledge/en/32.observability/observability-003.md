# Micrometer Timer for `RabbitTemplate` and `@RabbitListener` in Spring AMQP

A RabbitMQ system may still be sending and receiving messages while growing steadily slower. Looking only at the number of messages in a queue does not tell you where time is being spent: when the application publishes, inside the broker, when the listener runs business logic, or while calling an external system. A **Micrometer Timer** measures **execution duration and invocation count** for an operation, providing a foundation for analyzing latency, throughput, and error rates.

In the **Observability** chapter of **SPRING_AMQP**, this lesson focuses on Timers at two points:

1. **`RabbitTemplate`:** execution duration of send operations through the Spring AMQP API.
2. **Listener container / `@RabbitListener`:** duration of processing a single listener invocation.

In addition, the article shows how to configure Micrometer with Spring Boot Actuator, inspect metrics with Prometheus, build custom business Timers, and avoid common misinterpretations around publisher confirms, acknowledgements, retries, and dead-lettering. Timing metrics are only meaningful when operators understand **exactly where a measurement begins and ends**.

## 1. What Does a Timer Measure and What Does It Not?

A Micrometer `Timer` records:

- **Invocation count** (`count`): how many operations the Timer has recorded.
- **Total time** (`total time`): the sum of durations across recorded operations.
- **Time distribution**: depending on registry configuration, histogram buckets, percentiles, or sliding-window max values may be available.

If a Timer records four executions lasting 10 ms, 20 ms, 30 ms, and 40 ms:

```text
count                 = 4
total                 = 100 ms
average               = 100 ms / 4 = 25 ms
```

**A Timer does not automatically measure "time a message spends in the queue"**. To know how long a message waited before a consumer received it, measure publish/receive timestamps separately, track queue delay, or use data from the broker or an appropriate tracing setup.

**A Timer also does not prove that a message was processed successfully exactly once.** One event may be retried three times and the Timer counts three listener invocations, even though there is only one logical business event. Metrics must be read alongside ack, retry, redelivery, and idempotency semantics.

### Timing Milestones in an Asynchronous Flow

```mermaid
sequenceDiagram
    participant P as Producer
    participant T as RabbitTemplate
    participant B as RabbitMQ
    participant L as @RabbitListener
    participant D as Database / External API
    P->>T: convertAndSend(event)
    T->>B: basic.publish
    T-->>P: Send call returns
    Note over P,T: Template Timer typically ends here
    B-->>P: Publisher confirm (if enabled; may arrive later)
    Note over B: Message may wait in the queue
    B->>L: Delivery
    L->>D: Business processing
    D-->>L: Result
    Note over L,D: Listener Timer measures the instrumented execution
    L-->>B: Consumer ack per configuration
```

When an application needs an **end-to-end latency** metric from event creation to successful completion, it must design an additional measurement correlated by `eventId`. Simply adding the template Timer and listener Timer **does not yield** end-to-end latency, because transport time, queue waiting, scheduling, retries, and possibly asynchronous broker confirms are not covered.

## 2. Micrometer and Observation Levels in Spring AMQP

Spring AMQP integrates with Micrometer to measure listeners and `RabbitTemplate`. In versions supporting Timer instrumentation, the framework can register Timers automatically when Micrometer is on the classpath and the corresponding instrumentation is enabled. Common metric names:

| Subject | Common Micrometer meter name | What is observed |
|---|---|---|
| `RabbitTemplate` | `spring.rabbitmq.template` | Duration of instrumented template operation calls |
| Listener container | `spring.rabbitmq.listener` | Execution duration of instrumented listener invocations |
| Custom business work | e.g., `app.order.processing` | Duration of application logic you explicitly choose to measure |

**Version note:** meter names, default tag sets, enabled/disabled defaults, and how they interact with Micrometer Observation can vary across Spring AMQP and Spring Boot versions. When upgrading, inspect the actual registered meters via `/actuator/metrics` or `MeterRegistry` instead of assuming every version produces the exact same metric series.

### Legacy Timers and Observation Are Not Two Layers to Sum Together

Modern Spring AMQP supports **Micrometer Observation** for templates and listeners. Observation can generate metrics and traces/spans through configured handlers. On code paths where Observation is enabled, the corresponding legacy Micrometer Timers are typically **disabled to avoid double-measuring**.

So choose deliberately:

- **Only need Timers/Prometheus:** use Spring AMQP's Timer instrumentation plus custom business metrics.
- **Need metrics combined with tracing:** use Observation with `ObservationRegistry`, an appropriate exporter/handler, and verify the resulting metric names.

Do not enable multiple mechanisms and assume two appearances of `spring.rabbitmq.listener` represent two distinct stages. The goal is **one clearly defined measurement**, not as many similar metrics as possible.

## 3. Setting Up Spring Boot Actuator and Micrometer

This example uses **Spring Boot 3.x, Java 17+, Spring AMQP**, and a local RabbitMQ instance.

### 3.1. Dependencies

Using Gradle with Spring Boot dependency management:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

`spring-boot-starter-actuator` provides Micrometer integration and monitoring endpoints; the Prometheus registry exposes data in Prometheus scrape format. In systems not using Prometheus, another registry can be used, though **exported metric names/formats** will differ.

### 3.2. Sample Configuration

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        spring.rabbitmq.listener: true
        spring.rabbitmq.template: true
      slo:
        spring.rabbitmq.listener: 50ms,100ms,500ms,1s
        spring.rabbitmq.template: 10ms,50ms,100ms,500ms
```

This is a **learning** configuration; `guest/guest` suits a default local RabbitMQ setup and is not for production. When enabling `/actuator/prometheus`, protect the endpoint with appropriate network policies and authentication; metrics can reveal queue names, listeners, or internal components.

The `slo` values in this example are **histogram bucket boundaries for statistics**, not real SLO commitments. Choose buckets based on your actual latency budget and workload to avoid generating excessive unnecessary time series.

### 3.3. Creating Topology to Generate Measurement Data

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TelemetryTopology {
    public static final String EXCHANGE = "demo.telemetry.exchange";
    public static final String QUEUE = "demo.telemetry.orders";
    public static final String ROUTING_KEY = "order.created";

    @Bean
    public DirectExchange telemetryExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    public Queue telemetryQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding telemetryBinding() {
        return BindingBuilder.bind(telemetryQueue())
                .to(telemetryExchange()).with(ROUTING_KEY);
    }
}
```

When using `RabbitAdmin` auto-declaration, the runtime needs permissions to declare topology on the target vhost; if topology is pre-provisioned, application permissions can be tighter. The examples below send String messages so no custom JSON converter is needed.

## 4. Automatic Timer for `RabbitTemplate`

Spring AMQP supports recording a Timer for send operations on `RabbitTemplate`, usually via the `micrometerEnabled` option. In versions using legacy Timers with a `MeterRegistry` present, these Timers are often enabled by default; to make intent explicit, you can enable it on the bean:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TelemetryRabbitTemplateConfig {

    @Bean("telemetryRabbitTemplate")
    public RabbitTemplate telemetryRabbitTemplate(
            ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMicrometerEnabled(true);
        return template;
    }
}
```

This snippet uses **Timer mode**; if the application has Observation enabled for the template, stick to one consistent strategy instead of assuming both operate together. You can add stable custom tags using the Spring AMQP API of your version.

Producer sending events:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class TelemetryOrderPublisher {
    private final RabbitTemplate template;

    public TelemetryOrderPublisher(
            @Qualifier("telemetryRabbitTemplate") RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String eventId) {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("eventId is blank");
        }
        template.convertAndSend(
                TelemetryTopology.EXCHANGE,
                TelemetryTopology.ROUTING_KEY,
                eventId);
    }
}
```

After several publishes, query the version-appropriate meter names:

```bash
curl -s http://localhost:8080/actuator/metrics
curl -s http://localhost:8080/actuator/metrics/spring.rabbitmq.template
curl -s http://localhost:8080/actuator/prometheus
```

`/actuator/metrics/spring.rabbitmq.template` returns summary statistics and available tags once the meter is registered. If the meter does not appear, confirm that `RabbitTemplate` was actually invoked, a Micrometer registry exists, and Timer/Observation mode and Actuator exposure are properly configured.

### `RabbitTemplate` Timer Is Not Publisher Confirm Latency

This is the most common misinterpretation. The measurement on `convertAndSend(...)` focuses on the **local execution path of the template call**. When using asynchronous publisher confirms, the broker may confirm the publish **after** the method has returned.

Example:

```text
0 ms   : RabbitTemplate.convertAndSend() starts
7 ms   : convertAndSend() returns
50 ms  : broker sends publisher confirm ack
90 ms  : consumer starts processing
135 ms : consumer completes

Template call duration ≈ 7 ms
Publisher confirm latency ≈ 50 ms
Queue wait / consumer latency: must be measured separately
```

Do not take a 7 ms template Timer as proof that the message is durable on the broker or that the consumer finished in 7 ms. If you need **publish-to-confirm latency**, build a dedicated measurement starting before publish and ending when the confirm callback/future arrives by `CorrelationData`, while handling `nack` and indeterminate states on timeout.

A publisher confirm `ack` also **does not guarantee the message was routed to any queue**. When unroutable publishes must be detected, combine `mandatory`/returns or an equivalent routing check. Dedicated metrics should track confirm `ack`, `nack`, returned messages, and confirm wait time rather than relying only on the template Timer.

## 5. Automatic Timer for the Listener Container

With `@RabbitListener`, the listener container is where the framework receives deliveries and invokes the handler method. The container's Micrometer Timer feature can produce a metric typically named `spring.rabbitmq.listener`.

Example using a dedicated factory:

```java
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class TelemetryListenerConfiguration {

    @Bean("telemetryListenerFactory")
    public SimpleRabbitListenerContainerFactory telemetryListenerFactory(
            ConnectionFactory connectionFactory,
            SimpleRabbitListenerContainerFactoryConfigurer configurer) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setMicrometerEnabled(true);
        factory.setConcurrentConsumers(2);
        factory.setPrefetchCount(10);
        return factory;
    }
}
```

`configurer.configure(...)` preserves Spring Boot-managed defaults on the factory; subsequent setters express choices specific to this listener. If Observation mode is used for listeners, do not try to enable legacy Timers concurrently just to get an extra duplicate metric.

Simple listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class TelemetryOrderListener {

    @RabbitListener(
            id = "telemetry-order-listener",
            queues = TelemetryTopology.QUEUE,
            containerFactory = "telemetryListenerFactory")
    public void receive(String eventId) {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("eventId is blank");
        }

        // In a real application: write to DB or call an idempotent business service.
        System.out.println("Received " + eventId);
    }
}
```

When the listener runs, the framework Timer can record call duration and outcome. Tags typically distinguish listener, queue, outcome, and exception, but **exact tag names and values must be verified against the meters emitted by your running version**.

Example query:

```bash
curl -s http://localhost:8080/actuator/metrics/spring.rabbitmq.listener
```

### What Is Included in the Listener Measurement Window?

Listener duration typically reflects the code instrumented by the container when invoking the listener, including synchronous work executed during that call. It **does not include** the time the message waited in RabbitMQ before delivery to the consumer.

When the listener:

- **Calls a database synchronously:** database wait time contributes to listener duration.
- **Throws an exception:** the measurement may still be recorded with an outcome/failure tag depending on instrumentation.
- **Retries inside listener advice:** total attempt count and Timer scope depend on where the invocation is instrumented in the advice chain; verify with integration tests.
- **Returns `CompletableFuture`, `Mono`, or processes asynchronously:** when the Java method returns and when async business work actually completes may differ. **Never assume a built-in Timer measures until async completion** without verifying your version/adapter semantics.
- **Uses MANUAL ack:** a fast method return does not prove the ack reached the broker. The listener Timer does not replace delivery acknowledgment metrics.

If you need to measure an asynchronous business task accurately from start to finish, create a custom measurement tied to the final completion signal rather than relying on the duration of the method that kicks off the work.

## 6. Creating Custom Timers for Key Business Steps

The framework Timer usually tells you "how long the listener ran". In practice you also need to know which step is slow: payload validation, database queries, state writes, external HTTP API calls, or business confirmation.

The example below creates a **dedicated Timer for order processing logic** using `MeterRegistry`. It is separate from the automatic listener Timer and therefore **the two totals should not be added** as sequential phases: their measurement windows overlap.

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class MeasuredOrderListener {
    private final MeterRegistry registry;
    private final Timer successTimer;
    private final Timer failureTimer;

    public MeasuredOrderListener(MeterRegistry registry) {
        this.registry = registry;

        this.successTimer = Timer.builder("app.orders.processing")
                .description("Business processing duration per invocation")
                .tag("result", "success")
                .register(registry);

        this.failureTimer = Timer.builder("app.orders.processing")
                .description("Business processing duration per invocation")
                .tag("result", "failure")
                .register(registry);
    }

    @RabbitListener(
            id = "measured-order-listener",
            queues = "demo.measure.orders")
    public void onEvent(String eventId) {
        Timer.Sample sample = Timer.start(registry);
        try {
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException("eventId is blank");
            }

            // Minimal example: replace with actual business logic call.
            System.out.println("Processing " + eventId);
            sample.stop(successTimer);
        } catch (RuntimeException ex) {
            sample.stop(failureTimer);
            throw ex; // Preserve the listener's retry/reject/DLQ policy.
        }
    }
}
```

**Note when testing:** `onEvent` above is an **alternative listener example** separate from `TelemetryOrderListener` in Section 5, using queue `demo.measure.orders` which is not declared in the sample topology. To run it standalone, declare that queue or switch to `TelemetryTopology.QUEUE` and run only **one** corresponding consumer when comparing. If both listeners listen on the same queue, they act as *competing consumers*: each message is delivered to one of the consumers, not copied to both.

### Why Use `Timer.Sample`?

`Timer.Sample` captures the start timestamp before the outcome is known. Once finished, you choose the Timer tagged `result=success` or `result=failure`. This avoids creating meters dynamically from arbitrary payload values.

In the code above, each branch calls `sample.stop(...)` once; the exception is rethrown so the container still applies its retry/ack/dead-letter policy. Do not catch an exception and return normally **just to make metrics look cleaner**: doing so can cause the container to ack an unprocessed message.

In production workloads, separate Timers with clear business meaning:

| Suggested name | Measured scope | Why it helps |
|---|---|---|
| `app.orders.validation` | Business data validation/deserialization | Spots abnormal payload parsing errors |
| `app.orders.database` | Database read/write transactions | Detects slow downstream DB operations |
| `app.orders.partner_call` | External HTTP API calls | Identifies partner latency and timeouts |
| `app.orders.processing` | Overall business processing | Tracks listener performance targets |

These Timers can be **nested**. For example, `processing` encompasses both `database` and `partner_call`; do not sum their durations as if they were disjoint segments. To measure queue-to-processing wait time, add a separate metric for event/message age.

## 7. Reading Metrics with Actuator and Prometheus

Micrometer uses a logical meter name like `spring.rabbitmq.listener`. The Prometheus registry typically converts it to Prometheus-compatible names such as:

```text
spring_rabbitmq_listener_seconds_count
spring_rabbitmq_listener_seconds_sum
spring_rabbitmq_listener_seconds_bucket   (when histogram is enabled)

spring_rabbitmq_template_seconds_count
spring_rabbitmq_template_seconds_sum
spring_rabbitmq_template_seconds_bucket   (when histogram is enabled)
```

Exact suffixes and full metric names must be **verified by scraping your actual endpoint**, because Micrometer/Prometheus client versions and Observation settings affect the output. `seconds_count` counts measurements, while `seconds_sum` sums durations converted to seconds; buckets appear when distribution statistics are configured.

### 7.1. Processing Throughput from Timer Count

Example PromQL for instrumented listener invocations per second:

```promql
sum(rate(spring_rabbitmq_listener_seconds_count[5m]))
```

This is the **rate of measured invocations**, not necessarily the number of **unique logical events** processed successfully. When retries/redeliveries happen, one event can produce multiple measurements. For successful business throughput, filter by actual outcome tags or add an idempotent counter for completed events.

### 7.2. Average Duration

```promql
sum(rate(spring_rabbitmq_listener_seconds_sum[5m]))
/
sum(rate(spring_rabbitmq_listener_seconds_count[5m]))
```

The result is in **seconds per measurement**. Interpret it only when sample counts are sufficient; when count rate is 0, division is unhelpful on dashboards.

### 7.3. P95 from Histogram

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(spring_rabbitmq_listener_seconds_bucket[5m])
  )
)
```

This is a **quantile estimate** from histogram buckets. For it to work, appropriate buckets must actually exist in Prometheus data. You cannot compute accurate p95 from `count` and `sum` alone. Also avoid merging listeners with very different profiles into one p95 chart if your goal is diagnosing specific task types.

### 7.4. Inspecting an Individual Listener

In practice, listener Timers usually include tags identifying the listener/queue. After checking tag names at `/actuator/metrics/spring.rabbitmq.listener` or in Prometheus, filter using **real tag values** instead of guessing.

Illustrative syntax if the registry emits a `listener_id` label:

```promql
sum(
  rate(
    spring_rabbitmq_listener_seconds_count{
      listener_id="telemetry-order-listener"
    }[5m]
  )
)
```

**`listener_id` is an illustrative label name only.** The actual exported label name may differ, e.g., normalized from the original Micrometer tag. Inspect a sample series in `/actuator/prometheus` before putting filters onto dashboards.

## 8. Tag Design: Enough Detail Without Exploding Cardinality

Micrometer identifies a time series by **meter name + tag set**. If a tag takes millions of distinct values, the backend may have to store millions of series.

| Tag | Should you use it? | Reason |
|---|---|---|
| Stable `listener` or `listenerId` | Yes | Distinguishes a small set of declared listeners |
| Known `queue` | Yes, with bounded queue count | Helps pinpoint slow queues |
| Bounded `operation`: `publish`/`consume` | Yes | Separates operation types |
| `result`: `success`/`failure` | Yes | Calculates failure ratios |
| Bounded `exception_category` | Possibly | e.g., `validation`/`downstream`/`timeout` |
| `eventId`, `messageId`, `orderId` | **No** | Virtually unbounded values, explodes time series |
| `correlationId` or `traceId` | **No** | Belongs in tracing/logs, not metric labels |
| `exception.getMessage()` | **No** | High cardinality, may contain sensitive data |
| `tenantId` with tens of thousands of tenants | Weigh very carefully | Can create massive cardinality; prefer bounded tiers/groups |

A metric with 10 listeners × 5 queues × 3 outcomes × 4 environments already creates hundreds of series before adding histogram buckets. With many buckets, series counts grow rapidly. Enable histograms selectively only on Timers where p95/p99 is truly needed.

**Never use emails, tokens, secrets, user IDs, or dynamic routing keys as tags.** That data belongs in scrubbed logs/traces, not metric labels.

## 9. Combining Timers with Broker Metrics and Tracing

Application Timers do not show RabbitMQ's side of the picture. To diagnose bottlenecks, combine:

| Data source | Signal / observation | Example conclusion |
|---|---|---|
| `RabbitTemplate` Timer | Publish call duration | Producer is slow calling the client API |
| Publisher confirm metric | Confirm latency, `ack`/`nack`, timeouts | Broker/network is slow confirming publishes |
| RabbitMQ broker | Queue ready, unacked, consumer count | Backlog growing due to missing consumers or prefetch/ack congestion |
| Listener Timer | Listener execution duration | A specific worker/event type is slow |
| Downstream Timer | DB/HTTP latency | Root cause is database or partner API |
| Retry/DLQ | Retry rate, redelivery, dead-letter depth | System has recurring errors or poison messages |
| Trace + logs by `eventId` | Specific event journey | Isolates an outlier slow case |

Example interpretation:

```text
RabbitTemplate p95:       8 ms
Listener p95:           120 ms
Queue ready:            rising rapidly
Consumer count:         1
External API p95:       110 ms

Initial assessment:
Producer sends quickly, listener waits on external API,
queue accumulates because the single consumer cannot keep up.
```

Do not deduce root cause merely by adding p95 numbers together: those are percentiles of different sample sets and **do not add linearly**. For specific investigations, use tracing to inspect spans within the same event alongside timestamps recorded at proper points.

### Measuring Queue Wait and End-to-End Latency

One approach is for the producer to attach an event-creation timestamp and the consumer to measure elapsed time until receive/completion. Watch out for:

- Host clocks can drift; cross-host timestamp math suffers from clock skew.
- An event may wait in a producer outbox before publish, or be retried minutes later.
- The broker may redeliver an event; the same event produces multiple observed latencies.
- If an event is old due to batching/backfill, age since creation no longer represents queue latency.

To define SLIs accurately, distinguish **publish-to-receive**, **receive-to-done**, and **event-created-to-done**. Do not label a Timer "latency" without stating its measurement boundaries.

## 10. Timers, Errors, and Delivery Guarantees

When a listener throws an exception, Spring AMQP may retry, requeue, or dead-letter depending on configuration. Impact on metrics:

1. **Validation errors:** Timer may record a short duration yet still represent a failure; track outcome/error classification metrics.
2. **Downstream errors:** Timer is long when HTTP/database calls stall; monitor timeouts and retry counts.
3. **Redelivery:** the same `eventId` is invoked again, incrementing Timer count; metric count does not equal unique events.
4. **MANUAL ack:** method returning and recording a Timer does not prove ack succeeded; watch channel/requeue/unacked.
5. **Async publisher confirms:** template Timer finishes before broker confirmation; measure confirms separately.
6. **DLQ:** messages reaching DLQ signal business/operational failures that cannot be inferred from Timer latency.

When tracking retries and outcomes, structure metrics so **per-attempt outcomes** and **final logical event outcomes** stay distinct. For example:

```text
eventId = evt-9001

attempt #1 -> listener failure, 150 ms
attempt #2 -> listener failure, 220 ms
attempt #3 -> listener success,  90 ms

Listener Timer count = 3 measurements (when each attempt is measured)
Unique completed business events = 1
```

Even counting three attempts depends on how retries are instrumented; this illustration underscores that **a Timer does not uniquely identify a business event**.

## 11. How to Test Instrumentation

To be sure metrics mean what you think they mean, test both success and failure paths. Finding a meter name alone does not prove the whole flow is observed accurately.

### 11.1. Asserting with `MeterRegistry` in Tests

Illustrative test pattern (given a Spring test context, broker, and matching instrumentation):

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

import static org.assertj.core.api.Assertions.assertThat;

class RabbitMetricsIntegrationTest {
    @Autowired
    MeterRegistry registry;

    @Test
    void templateAndListenerMetersExistAfterTraffic() {
        // The integration test must send a message and wait for the listener to process it first.
        List<Timer> templateTimers =
                registry.find("spring.rabbitmq.template").timers();
        List<Timer> listenerTimers =
                registry.find("spring.rabbitmq.listener").timers();

        assertThat(templateTimers).isNotEmpty();
        assertThat(listenerTimers).isNotEmpty();
        assertThat(listenerTimers.stream()
                .mapToLong(Timer::count).sum()).isGreaterThan(0L);
    }
}
```

**This is the metric assertion portion, not a standalone runnable test:** it requires test dependencies, a test context, a real broker or Testcontainers, a publish, and a latch/wait for listener completion; without traffic, meters may not exist yet. In Observation mode, verify the exact meter names/registry and adjust assertions accordingly.

### 11.2. Test Matrix to Execute

| Scenario | What to verify |
|---|---|
| Successful String message send | Template Timer count increases with valid duration |
| Listener finishes processing | Listener Timer appears, identifying the right listener |
| Listener throws exception | Failure outcome metric is recorded and ack/retry behaves as configured |
| Message requeued/redelivered | Timer reflects invocation count per scope, distinct from unique events |
| Temporary broker disconnect | Template send failures/timeouts are reflected; consumer recovery tracked separately if needed |
| Observation enabled | Legacy Timer and Observation metrics are not double-counted |
| Using `CompletableFuture` or `Mono` in listener | Verify when measurement stops relative to real async completion |
| Histogram SLO buckets configured | Prometheus endpoint exposes `_bucket` for expected meters |
| Multiple queues/listeners | Tags differentiate cleanly; cardinality stays bounded |
| Retries and DLQ | Dashboards show errors alongside broker metrics; not just p95 |

Test against a real RabbitMQ instance to verify listener container instrumentation. Calling a Java method directly outside the container can trigger custom metrics but **will not trigger the built-in `spring.rabbitmq.listener` meter**.

## 12. Runbook When Timers Are Missing or Charts Look Wrong

1. **Check dependencies:** are Actuator, the right Micrometer registry, and the expected Spring AMQP version present?
2. **Generate real traffic:** has `RabbitTemplate` been called and has a listener received at least one message?
3. **Verify meter names:** inspect `/actuator/metrics` or `MeterRegistry.getMeters()`; do not assume every version exports identical names.
4. **Check instrumentation mode:** are legacy Timers disabled or is Observation enabled? Was the same path accidentally instrumented twice?
5. **Check exposure:** are `/actuator/metrics` and `/actuator/prometheus` exposed in the test environment?
6. **Check tags/filters:** is a `MeterFilter` or cardinality policy dropping meters? Is the dashboard using the wrong normalized label name?
7. **Check histograms:** are `_count`/`_sum` present without `_bucket` because distribution config wasn't enabled?
8. **Check broker and app:** is queue backlog rising because consumers vanished, or because handler logic is slow?
9. **Check outcome semantics:** is the Timer counting attempts or events? Are `success`/`failure` filters wrong or unrelated listeners merged?
10. **Check security:** metrics endpoints belong only to authorized observability systems, never exposed openly to the Internet for debugging.

## 13. A Minimal Dashboard for Spring AMQP

A practical dashboard should answer: can producers send, are consumers keeping up, are errors rising, and where is processing time going?

| Chart | Source | Purpose |
|---|---|---|
| Publish call rate | `spring.rabbitmq.template` count/rate | Detects anomalies on the producer side |
| Publish call p95 | Template Timer histogram | Tracks send call performance |
| Confirm ack/nack and wait time | Custom confirm metrics | Shows how the broker responds to publishes |
| Listener success/failure rate | Listener Timer tags or business counters | Evaluates processing health |
| Listener p95/p99 | Listener Timer histogram | Spots slow processing |
| Queue ready/unacked + consumer count | RabbitMQ metrics | Separates backlog, missing consumers, and in-flight work |
| Retry/redelivery/DLQ | App + broker metrics | Assesses error rates and duplicate-processing risk |
| Downstream DB/HTTP p95 | Custom Timers or HTTP client metrics | Finds root causes inside business dependencies |

Tie alerts to **user/business impact** rather than a single Timer threshold. For example, rising listener p95 while throughput still meets requirements may be less urgent than a continuously growing backlog with zero consumers and thousands of overdue messages.

### Self-Check Questions

1. Why doesn't `RabbitTemplate`'s Timer automatically measure until publisher confirm arrives?
2. Does the listener Timer measure how long a message waited in the queue? What data do you need to know that?
3. What is the difference between Timer `count` and unique business events processed when retries occur?
4. Why shouldn't `eventId` or `orderId` be used as Micrometer tags?
5. When only `_count` and `_sum` exist, can you compute a reliable p95?
6. When enabling Micrometer Observation, why should you check the status of legacy Timers to avoid double-counting?
7. Why must queue depth, publisher confirms, and DLQ be monitored alongside template/listener Timers?

**Takeaway:** Micrometer Timers measure **operation duration and execution count**. For Spring AMQP, distinguish the `RabbitTemplate` Timer from publisher confirm latency, and the `@RabbitListener` Timer from queue wait time and end-to-end latency. Combine application metrics, broker metrics, tracing, and idempotency; keep tag cardinality low, enable histograms selectively, and validate behavior with real traffic before making operational decisions from metrics.

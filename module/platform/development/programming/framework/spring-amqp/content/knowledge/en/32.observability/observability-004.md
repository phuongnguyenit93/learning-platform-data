# Micrometer Observation and Tracing by Supported Version

Applications processing messages with Spring AMQP typically follow the path **HTTP/API → `RabbitTemplate` → exchange → queue → `@RabbitListener` → database**. When latency spikes or a message fails, looking only at a `"Received order"` log cannot answer: was publishing slow, how long did the listener take, was the event redelivered, and which segment of the same request failed?

**Micrometer Observation** describes an operation as an *observation* and turns it into a **metric**, a **trace/span**, or both, depending on the handlers and libraries configured in the application. In Spring AMQP, enabling Observation on the **publisher** and **listener container** lets you trace both ends of a RabbitMQ exchange without writing manual span-creation code for every message.

This lesson belongs to the **Observability** chapter of the **SPRING_AMQP** module and focuses on Micrometer integration, distributed tracing, and correlation across `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, ACK/NACK, retries, and dead-lettering. One crucial point is that **capabilities change across Spring AMQP and Spring Boot versions**: modern Observation APIs do not exist on older releases, and metric names also differ from legacy Timers.

> **Scope:** The main text covers Spring AMQP **3.0+** with RabbitMQ **AMQP 0-9-1** and non-batch `@RabbitListener`. Sections on Streams, replies, and Spring Boot 4.x state exact version milestones. Reference code targets Spring AMQP 3.2 / Spring Boot 3.5, Java 17+, unless noted otherwise.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **legacy Micrometer Timers**, **Micrometer Observation**, **metrics**, **distributed tracing**, and **RabbitMQ broker metrics**.
2. Identify the Spring AMQP **2.2**, **3.0**, **3.0.5**, and **4.2** milestones related to observability.
3. Enable `observationEnabled` in the right places on `RabbitTemplate` and `SimpleRabbitListenerContainerFactory` / `DirectRabbitListenerContainerFactory`.
4. Configure Spring Boot to send observations to Prometheus and traces to an OpenTelemetry/Zipkin backend.
5. Explain context propagation: context is written into **message headers** on publish and restored when the listener receives the message.
6. Read `spring.rabbit.listener` and `spring.rabbit.template` metrics properly and distinguish them from legacy `spring.rabbitmq.listener`.
7. Add tags via `RabbitListenerObservationConvention` / `RabbitTemplateObservationConvention` without causing a series explosion.
8. Understand the limits of batch listeners, asynchronous processing, retries, dead-lettering, and request–reply.
9. Design dashboards and test scenarios to isolate failure or latency root causes across multiple services.

## 2. Four Observability Layers to Distinguish

| Layer | Typical tools | What question does it answer? |
| --- | --- | --- |
| **Application logs** | SLF4J, Logback, MDC | Which event was processed, business IDs, exceptions, retry decisions? |
| **Application metrics** | Micrometer, Prometheus, Grafana | How long do listeners take, error rates, throughput, and p95/p99 trends? |
| **Distributed traces** | Micrometer Tracing, OpenTelemetry/Brave, Jaeger/Tempo/Zipkin | How did a request flow through publisher, RabbitMQ, consumer, and database? |
| **Broker metrics** | RabbitMQ Management / Prometheus plugin | Queue depth, messages ready/unacked, consumer count, publish/deliver/ACK rates, channels/connections? |

**Observation** is an integration API. When started and stopped, it can emit a timer for the metrics system and a span for tracing. **An Observation is not automatically an exported distributed trace**: you must have an `ObservationRegistry`, observation handlers, a tracer bridge, an exporter, sampling, and an actual backend.

**Broker metrics are not automatically covered by Spring Observation.** For example, a trace tells you a listener processed a message in 180 ms; it **does not** tell you that the message waited 30 seconds in the queue before broker delivery. Analyzing end-to-end latency requires combining business timestamps, queue metrics, and traces.

```mermaid
flowchart LR
    API["HTTP request"] --> PUB["RabbitTemplate<br/>PRODUCER observation"]
    PUB --> X["RabbitMQ exchange"]
    X --> Q["Queue<br/>ready / unacked metrics"]
    Q --> CONS["@RabbitListener<br/>CONSUMER observation"]
    CONS --> DB["Database / downstream"]

    PUB -. "Inject trace context" .-> Q
    Q -. "Extract trace context" .-> CONS
```

Producer and consumer can live in two separate JVMs. **Trace context** links them even though listener code runs on a different thread or host; however, the broker still handles delivery independently of trace recording.

## 3. Version Milestones to Remember

| Spring AMQP version | Relevant capability | Implementation impact |
| --- | --- | --- |
| **Before 2.2** | No automatic Micrometer listener Timer like later versions. | Observability relies mainly on logging, listener events, and custom instrumentation. |
| **2.2+** | Listener containers provide a **legacy Micrometer Timer** when Micrometer and a suitable `MeterRegistry` are present. | Main metric is `spring.rabbitmq.listener`. This is **not** the 3.0 Observation/trace propagation mechanism. |
| **3.0+** | **Micrometer Observation** for `RabbitTemplate` and AMQP 0-9-1 listener containers. | Enable `observationEnabled` on template and container/factory; supports both metrics and tracing when fully configured. |
| **3.0.5+** | Observation for `RabbitStreamTemplate` and stream listener containers. | Uses dedicated `spring.rabbit.stream.*` conventions/metrics; does not share the exact `RabbitTemplate` switches. |
| **3.2+** | Sender context cleanly separates **exchange** and **routingKey** in conventions/semantic attributes. | Do not guess tags from old 3.0 examples; check Javadoc/metrics of your running version. |
| **4.0 / 4.1** | Continues Micrometer Observation for supported Rabbit modules; introduces separate AMQP 1.0 modules. | Do not assume `RabbitAmqpTemplate` or generic `AmqpClient` uses the exact AMQP 0-9-1 `RabbitTemplate` Observation APIs/config. |
| **4.2+** | **Listener reply messages** get their own PRODUCER observation when Observation is enabled. | The reply span is a child of the listener CONSUMER span; trace context (e.g., `traceparent`) is propagated onto the reply. |

**Distinguish two versioning schemes:** the table above is **Spring AMQP**, not RabbitMQ broker versions. Spring Boot manages the Spring AMQP version via its BOM; a Boot 3.x app and a Boot 4.x app have different tracing dependencies and properties.

### 3.1 Legacy Micrometer Timer Since 2.2

When a `MeterRegistry` is selected (for instance a single registry bean or a `@Primary` bean), a listener container can register a legacy Timer automatically:

```text
spring.rabbitmq.listener
  listenerId = ...
  queue      = ...
  result     = success | failure
  exception  = none | ...
```

For standard listeners, Timers typically record success/failure outcomes. To disable this Timer in supported versions, set `micrometerEnabled=false` on the container/factory.

**Do not confuse:** the legacy name has `rabbitmq` in the middle, whereas modern Observation uses `spring.rabbit.listener`. Upgrading and enabling `observationEnabled` can leave dashboards querying the old metric with no new data.

### 3.2 Observation Since 3.0 Is Not Enabled Automatically

Spring AMQP 3.0+ provides the API, yet **Observation is not turned on by default** merely by adding `spring-boot-starter-actuator`. On each component, `observationEnabled` must be set to `true` or configured via compatible Spring Boot properties.

Spring AMQP documentation states explicitly: when Observation is enabled, **the component's legacy Micrometer Timer is disabled**, because metrics/timers are now managed through Observation. Do not expect both a legacy Timer and Observation simultaneously for the same listener.

### 3.3 Special Cases

- **RabbitMQ Streams:** Stream template/container Observation starts in **3.0.5**, with its own classes and conventions.
- **Batch listener containers:** Spring AMQP documentation currently notes that **Observations are not created for batch listener containers**, because associating multiple messages/traces with one batch is ambiguous. Even if `observationEnabled=true`, do not assume one span per message in `List<Message>`.
- **Request–reply:** Automatic PRODUCER observation for listener replies is documented starting in **4.2**. On earlier versions, custom instrumentation may be needed for a separate reply span.
- **AMQP 1.0 modules:** Spring AMQP 4.x includes separate RabbitMQ-specific and generic branches. Verify the Micrometer API of your chosen client/container instead of treating AMQP 0-9-1 examples as universal guarantees.

## 4. Enabling Observation on RabbitTemplate and @RabbitListener

In a manually configured Java application, enable Observation separately on the **publish side** and the **consume side**.

### 4.1 Example Topology: orders

Use direct exchange `orders.events.x`, routing key `orders.created`, and queue `orders.created.q`:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTopology {
    public static final String EXCHANGE = "orders.events.x";
    public static final String QUEUE = "orders.created.q";
    public static final String ROUTING_KEY = "orders.created";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding ordersBinding(
            @Qualifier("ordersQueue") Queue queue,
            @Qualifier("ordersExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(ROUTING_KEY);
    }
}
```

A durable queue preserves topology across restarts; data reliability still requires persistent messages, publisher confirms, and proper ACK/idempotency strategies. **Enabling tracing does not make delivery durable.**

### 4.2 Creating an Observed RabbitTemplate

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ObservedPublisherConfig {

    @Bean
    RabbitTemplate observedRabbitTemplate(
            ConnectionFactory connectionFactory) {

        var template = new RabbitTemplate(connectionFactory);
        template.setObservationEnabled(true);
        return template;
    }
}
```

Starting in Spring AMQP **3.0**, `RabbitTemplate.setObservationEnabled(true)` lets the framework create an observation for send operations. When a tracing bridge and propagator are configured, instrumentation injects tracing context into published message headers.

**Note:** this is a user-defined bean—**do not use it alongside** an un-observed auto-configured `RabbitTemplate` if you might accidentally inject the other bean. With Spring Boot, it is simpler to enable the properties in Section 5 rather than replacing the bean wholesale.

### 4.3 Enabling on SimpleRabbitListenerContainerFactory

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ObservedConsumerConfig {

    @Bean
    SimpleRabbitListenerContainerFactory observedListenerFactory(
            ConnectionFactory connectionFactory) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        factory.setObservationEnabled(true);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(2);
        factory.setPrefetchCount(10);

        return factory;
    }
}
```

When using `@RabbitListener`, you must call `setObservationEnabled(true)` on **the exact factory referenced by the annotation**. Enabling it on another container does not create Observations for this listener.

Example listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersListener {
    private final OrdersService ordersService;

    public OrdersListener(OrdersService ordersService) {
        this.ordersService = ordersService;
    }

    @RabbitListener(
        id = "orders-created-consumer",
        queues = OrderTopology.QUEUE,
        containerFactory = "observedListenerFactory")
    public void handle(String json) {
        ordersService.processIdempotently(json);
    }
}
```

`OrdersService` is an application-implemented business service that accepts JSON and processes it idempotently. A `String` listener is used for illustration rather than assuming a JSON-to-DTO converter. Under `AcknowledgeMode.AUTO`, listener completion triggers container ACK by contract, whereas errors follow the container's retry/reject policy.

### 4.4 DirectRabbitListenerContainerFactory Is Supported Too

If using **DMLC**, set the same switch on `DirectRabbitListenerContainerFactory`:

```java
import org.springframework.amqp.rabbit.config.DirectRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;

@Bean
DirectRabbitListenerContainerFactory observedDirectFactory(
        ConnectionFactory connectionFactory) {

    var factory = new DirectRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setConsumersPerQueue(2);
    factory.setObservationEnabled(true);
    return factory;
}
```

SMLC uses `concurrentConsumers` while DMLC uses `consumersPerQueue`, but **both support Observation starting in Spring AMQP 3.0**. The two examples are alternatives; do not attach two competing listeners to the same queue just to get traces.

## 5. Spring Boot Configuration Without Replacing Beans

For Spring Boot **3.2–3.5** and compatible AMQP releases, direct properties exist for templates and containers. Example:

```yaml
spring:
  application:
    name: orders-service
  rabbitmq:
    template:
      observation-enabled: true
    listener:
      type: simple
      simple:
        observation-enabled: true

management:
  tracing:
    sampling:
      probability: 1.0
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
```

Explanation:

- `spring.rabbitmq.template.observation-enabled=true` enables Observation on the **Boot auto-configured `RabbitTemplate`**.
- `spring.rabbitmq.listener.simple.observation-enabled=true` enables Observation on the Boot-configured SMLC factory. If `listener.type=direct`, use `spring.rabbitmq.listener.direct.observation-enabled=true`.
- The property documented for stream listeners is `spring.rabbitmq.listener.stream.observation-enabled` on Boot releases with Streams integration.
- `management.tracing.sampling.probability=1.0` is for **test environments** so every trace is visible. In production, choose a sampling rate suited to load, cost, and investigation needs.
- `/actuator/prometheus` is only active when the Prometheus registry library is installed and the endpoint is exposed; this configuration does **not** install metrics export libraries automatically.

If you define a **custom factory** and reference `containerFactory="observedListenerFactory"`, Boot properties targeting the **default factory** do not automatically reconfigure every custom factory. Ensure the custom factory enables Observation itself and uses the `ObservationRegistry` provided by the application context.

### 5.1 Dependencies for Spring Boot 3.5 and OpenTelemetry/OTLP

A Gradle example with dependency versions managed by the Spring Boot BOM:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    // Metrics to Prometheus:
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")

    // Tracing Micrometer -> OpenTelemetry:
    implementation("io.micrometer:micrometer-tracing-bridge-otel")

    // Export traces via OTLP to a compatible Collector/Tempo/Jaeger:
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
```

Configure the OTLP endpoint matching your backend; on Boot 3.5, see `management.otlp.tracing.*` properties. Without a running Collector or if the exporter fails, instrumentation may still create Observations locally, yet **traces will not appear in your observability UI**.

**On Spring Boot 4.0+**, starter and tracing auto-configuration names change. Boot 4 documentation introduces **`org.springframework.boot:spring-boot-starter-opentelemetry`** for streamlined OpenTelemetry + OTLP setup, with properties under `management.opentelemetry.tracing.export.otlp.*`. Do not blindly mix Boot 3.5 and Boot 4 artifacts and property names in the same configuration.

### 5.2 How `ObservationRegistry` Works

Spring Boot Actuator typically auto-configures an `ObservationRegistry` along with the required handlers. The framework uses that registry to capture and process Observations.

In plain Spring applications without Boot, you can create an `ObservationRegistry` via the Micrometer API, but **an empty registry alone does not produce tracing**. To record metrics/traces you must register `MeterObservationHandler`, `TracingObservationHandler`, or use proper auto-configuration and an exporter. Therefore, in practice, prefer configuring Actuator and a tracing bridge rather than assembling handlers manually.

## 6. How Does Distributed Tracing Travel Through RabbitMQ?

A trace can cross multiple JVMs thanks to a **propagator** writing and reading context via message headers. With publisher/consumer Observation enabled and a compatible tracer bridge:

1. The API receives an HTTP request with an active observation/span.
2. `RabbitTemplate` creates a **send/producer observation**, reads the active context, and injects propagation values into message headers before publishing.
3. RabbitMQ routes the message; the broker **does not need to understand trace IDs**.
4. The listener container receives the message, extracts context from headers, and creates a **receive/consumer observation**, linking it into the trace or establishing relationships per the tracing bridge conventions.
5. The business service can create child observations/spans when executing DB or downstream HTTP calls.
6. When the listener finishes, the span closes and ACK is handled per the listener/container contract.

```mermaid
sequenceDiagram
    participant API as HTTP/API service
    participant PUB as RabbitTemplate
    participant RMQ as RabbitMQ
    participant CON as @RabbitListener
    participant DB as Database
    API->>PUB: Publish order-created
    Note over PUB: PRODUCER span / inject context
    PUB->>RMQ: AMQP message + propagation headers
    RMQ->>CON: Delivery + headers
    Note over CON: CONSUMER span / extract context
    CON->>DB: Business transaction
    DB-->>CON: Commit result
    CON->>RMQ: ACK when listener finishes
```

**Do not assume the header must always be named `traceparent`.** With W3C Trace Context, a header is typically `traceparent`; with B3 or another propagator, the header may be `b3` or a different header group. Configuration on both producer and consumer must match. Standardize on one propagation format across the system and verify with a test message.

### 6.1 Trace ID Differs from Event ID and Correlation ID

| ID | Primary purpose | Should it be used as an idempotency key? |
| --- | --- | --- |
| **Trace ID** | Joins multiple spans into one distributed journey. | **No.** One trace can span multiple events, with differing sampling/replay behavior. |
| **Span ID** | Identifies a single timed operation within a trace. | **No.** Each retry/replay can generate a new span. |
| **Event ID** | Identifies a business event stably across redelivery/republish. | **Yes**, if the producer guarantees a stable ID and business contract. |
| **Correlation ID** | Correlates request/reply or business flows. | Depends on contract; not guaranteed stable enough as a dedup key by default. |
| **Delivery tag** | Acknowledges a message on a single AMQP channel. | **No.** Does not exist as a global business ID. |

If an event is retried twice, you may see **multiple consumer spans**. That is expected under at-least-once delivery; do not infer two successful business effects. To confirm idempotency worked, inspect DB markers or your application's `duplicate_skipped_total` metric.

### 6.2 When You See Only the Producer Span or Only the Consumer Span

Common causes:

- Publisher enabled Observation while the listener factory **did not**, or vice versa.
- One service has a bridge/exporter configured while the other does not.
- Tracer/sampling dropped a span; sampling probability is below 100%.
- The consumer received a message from a non-Spring-AMQP publisher **without** tracing headers or using a different propagator.
- A custom message post-processor, retry/DLX tool, or bridge modified/stripped propagation headers.
- The listener is actually running on a different factory from the one with Observation enabled.
- Execution hopped to an executor/reactive pipeline where **context was not propagated**, splitting the trace.
- The exporter/Collector endpoint is failing, so spans are created locally but never exported.

When investigating, check **actual headers of a test message**, runtime bean configurations, sampling values, tracing exporter logs, and the trace backend before altering business code.

## 7. Reading Metrics Properly: Legacy Timers vs. Observation Metrics

When Observation is enabled on the AMQP 0-9-1 branch, Spring AMQP exposes these instrument names:

| Instrument | Name | Type | How to read it |
| --- | --- | --- | --- |
| **Listener Observation timer** | `spring.rabbit.listener` | Timer | Duration of an observed listener receive/process cycle. |
| **Listener active** | `spring.rabbit.listener.active` | Long task timer | Tracks currently active operations. |
| **Template Observation timer** | `spring.rabbit.template` | Timer | Duration of instrumented `RabbitTemplate` operations. |
| **Template active** | `spring.rabbit.template.active` | Long task timer | Tracks currently active template operations. |
| **Legacy listener Timer** | `spring.rabbitmq.listener` | Timer | Listener metric when using legacy Micrometer Timers, not Observation. |

Micrometer code names use dots; **Prometheus typically converts them to time series such as `spring_rabbit_listener_seconds_count`, `spring_rabbit_listener_seconds_sum`** (exact names depend on registry and distribution config). Do not mistakenly query `spring_rabbitmq_listener...` once you have switched to Observation.

Default low-cardinality keys from Micrometer semantic documentation:

| Observation | Typical low-cardinality tags |
| --- | --- |
| `spring.rabbit.listener` | `messaging.destination.name` (queue), `spring.rabbit.listener.id`. |
| `spring.rabbit.template` | `messaging.destination.name` (exchange), `messaging.rabbitmq.destination.routing_key`, `spring.rabbit.template.name`. |
| `spring.rabbit.stream.listener` | `spring.rabbit.stream.listener.id`. |
| `spring.rabbit.stream.template` | `spring.rabbit.stream.template.name`. |

**Be careful:** these names and keys depend on versioned documentation. Newer AMQP 1.0 integrations may follow different instrument conventions. Always verify against `/actuator/metrics` or an actual Prometheus scrape before building dashboards.

### 7.1 Timer Metrics Do Not Replace Business SLIs

A `RabbitTemplate` observation ends when the publish call finishes; it **does not prove** the broker persisted a durable message or that a consumer processed it. You still need:

- Publisher confirms (ACK/NACK from broker to producer) and returns for unroutable messages.
- Business-level consumer success/failure counts, not just listener invocation counts.
- Queue ready/unacked, age of oldest message, DLQ depth, and broker redeliveries.
- End-to-end business latency based on timestamps/event IDs and completion status.

For example, `spring.rabbit.template` p95 = 5 ms does not mean orders are processed in 5 ms if messages sit in the queue for 40 seconds.

### 7.2 Illustrative Prometheus Queries

When timers are exported in Prometheus format (and the app has sufficient traffic):

```promql
# Approximate listener invocation rate (calls/second):
sum(rate(spring_rabbit_listener_seconds_count[5m]))

# Average listener duration over a 5-minute window:
sum(rate(spring_rabbit_listener_seconds_sum[5m]))
/
sum(rate(spring_rabbit_listener_seconds_count[5m]))
```

These are **aggregate metrics**, not the latency of a specific event. Computing p95 requires proper histogram/percentile config and real `_bucket` series names; never derive p95 from `_sum / _count`. Note that Micrometer instrument names may be normalized differently by the Prometheus registry depending on version/export configuration.

## 8. Customizing RabbitListenerObservationConvention Without Causing Cardinality Explosions

Since Spring AMQP 3.0, you can supply custom conventions for templates or listeners:

- `RabbitTemplateObservationConvention` for producer/template.
- `RabbitListenerObservationConvention` for consumer/listener.
- Default convention classes are provided in package `org.springframework.amqp.rabbit.support.micrometer`.

To add a **bounded-value** tag, such as a domain operation name, extend the default listener convention:

```java
import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import org.springframework.amqp.rabbit.support.micrometer.RabbitListenerObservation;
import org.springframework.amqp.rabbit.support.micrometer.RabbitMessageReceiverContext;

public class OrdersObservationConvention extends
        RabbitListenerObservation.DefaultRabbitListenerObservationConvention {

    @Override
    public KeyValues getLowCardinalityKeyValues(
            RabbitMessageReceiverContext context) {
        return super.getLowCardinalityKeyValues(context)
                .and(KeyValue.of("business.operation", "order-created"));
    }
}
```

Apply it on the factory:

```java
factory.setObservationEnabled(true);
factory.setObservationConvention(new OrdersObservationConvention());
```

If you only label by `operation` with **a few stable values**, a low-cardinality tag works well for both metrics and tracing. Every distinct tag combination multiplies time series, so:

**Never put `eventId`, `orderId`, user ID, email, full URL, timestamp, or message payload into low-cardinality metric tags.** One million distinct event IDs can generate millions of time series, consuming heavy RAM in Prometheus/the registry and driving up costs.

Per-event identifying details, when genuinely needed for investigations, belong in **structured logs, controlled high-cardinality span attributes, or a business audit table**, following privacy and retention policies. Never send sensitive data to a tracing backend that is not authorized to store it.

### 8.1 Using High-Cardinality Tags Conditionally

Observation separates **low-cardinality key values** (typically used in metrics and spans) from **high-cardinality key values** (typically kept on spans only). Still, "high-cardinality" does not mean adding everything is safe: tracing still has payload size limits, sampling, retention, and data-protection rules. Event IDs can be attached to logs/traces when needed, but avoid logging entire payloads by default.

### 8.2 Customizing the Template

Similarly, you can implement `RabbitTemplateObservationConvention` or extend `RabbitTemplateObservation.DefaultRabbitTemplateObservationConvention`, then call `template.setObservationConvention(customConvention)`. If your Spring Boot application already registers a convention bean that Boot auto-wires onto the template, do not apply it twice.

## 9. Instrumenting Additional Business Steps with ObservationRegistry

Built-in Observation tracks publishing and listener execution, yet many systems want to separate data validation time, downstream API calls, or database writes. You can create a **child observation** inside the listener flow:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class OrdersService {

    private final ObservationRegistry observationRegistry;
    private final OrderRepository repository;

    public OrdersService(
            ObservationRegistry observationRegistry,
            OrderRepository repository) {
        this.observationRegistry = observationRegistry;
        this.repository = repository;
    }

    public void processIdempotently(String orderJson) {
        Observation.createNotStarted(
                    "orders.persist", observationRegistry)
                .lowCardinalityKeyValue("operation", "persist")
                .observe(() -> repository.saveIfNew(orderJson));
    }
}
```

`OrderRepository.saveIfNew(...)` is an **illustrative** business method that must be backed by a unique constraint/inbox/transaction. This code creates a child observation by sharing the same `ObservationRegistry`; when a consumer observation is currently active as parent, the tracer handler records `orders.persist` in the same trace.

An observation measuring code **does not make SQL idempotent** or atomic. To also measure queue wait time, record a publish timestamp in event metadata and compute delay upon receipt, accounting for clock skew between producer and consumer hosts.

## 10. Retries, ACK/NACK, Dead-Lettering, and Trace Limits

### 10.1 When a Message Is Redelivered

Suppose a consumer processes event E-100, commits the database, but the ACK never reaches RabbitMQ because the connection drops. The broker may redeliver the message:

```text
Delivery 1: eventId=E-100 -> consumer span A
    DB COMMIT succeeded
    connection lost before ACK

Delivery 2: eventId=E-100 -> consumer span B
    idempotency marker already exists -> no-op
    normal ACK
```

You may observe **two spans** for two deliveries. That is normal behavior for at-least-once transport and does not prove the business effect committed twice. Determining duplicate business effects must rely on event IDs, DB markers, and invariants.

When using Spring Retry inside the same listener invocation (retry advice), attempts may fall **within a single consumer observation**; when the broker requeues/redelivers, it usually becomes a **new consume observation**. Do not treat span count as an exact business attempt count.

### 10.2 NACK and DLQ Do Not Automatically Form One Continuous Trace

Messages rejected without requeue may be dead-lettered by RabbitMQ to a DLQ; that step is executed by the **broker**. Spring AMQP listener observation does not always emit a separate producer span for the broker's internal dead-letter move.

When a DLQ listener exists, it can create an observation for deliveries from the DLQ. Trace context headers may still ride along on the message, though exact linkage depends on broker republishing, header policies, tracer propagators, and retry implementations. Avoid claiming that every DLX path preserves an unbroken parent-child chain.

**Add dedicated metrics** for `dead_lettered_total`/DLQ depth and error categories alongside traces for case-by-case investigation.

### 10.3 Data Errors Need Logs, Not Infinite Retries

For instance, the listener fails to parse JSON. Observation typically records an exception outcome; however, if the handler keeps `defaultRequeueRejected=true` and continuously requeues, the queue can spin in a hot error loop. Tracing is not an error-handling policy. Choose bounded retries/backoff, reject to DLQ or quarantine, and add metrics such as:

| Business metric | Purpose |
| --- | --- |
| `events_processed_total` | Count of successfully completed events, not raw deliveries. |
| `events_duplicate_skipped_total` | Replays safely deduplicated. |
| `events_failed_total{reason=...}` | Failures grouped by bounded categories; never put exception text in tags. |
| `events_dead_lettered_total` | Messages quarantined / out of retries; cross-check with broker. |
| `events_processing_lag_seconds` | Time difference from publish to business commit, when timestamps are trustworthy. |

These are **suggested application-defined metrics**, not default metrics created by Spring AMQP.

## 11. Batch Listeners: Limitations That Must Be Stated Clearly

Here is a critical exception:

> Per Spring AMQP documentation, **Observations are not created for Batch Listener Containers** because it is unclear how to associate trace relationships for a batch containing multiple messages.

Example:

```java
factory.setBatchListener(true);
factory.setConsumerBatchEnabled(true);
factory.setBatchSize(20);
factory.setObservationEnabled(true);

@RabbitListener(
    queues = "orders.created.q",
    containerFactory = "batchListenerFactory")
public void onBatch(java.util.List<String> batch) {
    // Do not assume the framework will create 20 consumer spans.
}
```

A batch of 20 messages can carry **20 distinct trace contexts**. Creating a single span with one parent for all messages is causally inaccurate; picking only the first message's parent can mislead investigations of all other messages.

### Controlled Ways to Observe Batches

1. Record **batch-level metrics** such as `batch_size`, `batch_duration`, and batch/partial-batch errors using bounded tags like listener name or queue.
2. Write **structured logs with each item's event ID** when audit/troubleshooting is needed.
3. If per-item tracing is essential, consider processing messages one by one with a standard listener, or building custom tracing with **span links** (where your tracing library supports them) to represent multiple input contexts instead of assigning one wrong parent.
4. Do not assume setting `observationEnabled=true` eliminates this tracing gap.
5. For de-batched producer-created batch messages, verify how many physical messages vs. logical payloads entered before interpreting span counts.

## 12. RabbitMQ Streams Have Dedicated Observation Since 3.0.5

For **`RabbitStreamTemplate`** and **StreamListenerContainer** in `spring-rabbit-stream`, Spring AMQP supports Observation **starting in 3.0.5**. Enable `observationEnabled` on both the stream template and the stream listener container/factory.

Dedicated instruments:

| Component | Timer | Long task timer |
| --- | --- | --- |
| Stream listener | `spring.rabbit.stream.listener` | `spring.rabbit.stream.listener.active` |
| Stream template | `spring.rabbit.stream.template` | `spring.rabbit.stream.template.active` |

Customize conventions via `RabbitStreamTemplateObservationConvention` and `RabbitStreamListenerObservationConvention`.

**Do not treat stream offsets like AMQP 0-9-1 delivery tags.** Streams use read/replay and offset tracking; a successful span does not mean the offset was durably stored or the message was removed from the stream. Replaying an offset can create new consumer observations for the same business record; idempotency is still required.

If you are on **Spring AMQP 3.0.0–3.0.4**, `RabbitTemplate`/AMQP listeners already have Observation, whereas **stream-specific Observation** was not released until **3.0.5**. That is why checking the **patch version**, not only major/minor, matters.

## 13. Request–Reply: Important Change Since 4.2

In RPC via `RabbitTemplate.convertSendAndReceive(...)`, a request is sent and a reply is returned. The listener side can create a **CONSUMER observation**. Before Spring AMQP 4.2, however, you should not assume the framework creates a separate **reply PRODUCER span**.

**Since Spring AMQP 4.2**, listener reply messages are observed using `RabbitTemplateObservation.TEMPLATE_OBSERVATION` when Observation is enabled. The reply PRODUCER observation is a **child of the listener CONSUMER observation**; tracing context such as `traceparent` is propagated onto the reply.

```mermaid
flowchart TD
    A["Caller: request PRODUCER"] --> B["Responder: listener CONSUMER"]
    B --> C["Business processing"]
    B --> D["Responder: reply PRODUCER<br/>Spring AMQP 4.2+"]
    D --> E["Caller: receives reply"]
```

This is a **version-specific** improvement, not a guarantee that every release or RPC listener style emits the exact same span hierarchy. When testing:

- Enable Observation on both the request publisher and responder listener factory.
- Use a compatible tracer bridge/propagator.
- Verify reply headers, traces in the backend, and timeout/late-reply cases.
- Do not confuse the RPC `correlationId` with `traceId`.
- Do not treat tracing as a substitute for timeouts, idempotency, or reply-queue controls.

## 14. Logging Correlation and Context Across Thread Hops

In a simple synchronous flow, Micrometer Tracing can populate trace ID/span ID into MDC/log patterns via framework integration. This lets you filter logs across services by trace ID.

However, **trace context is usually bound to the current scope/thread**. If a listener hands work off to a manually spawned thread, an `ExecutorService`, or an async callback without context propagation, logs and spans inside the new task can lose their parent context.

Antipattern example:

```java
@RabbitListener(queues = "orders.created.q")
public void receive(String event) {
    new Thread(() -> process(event)).start();
    // Listener has returned; AUTO ACK may occur before process finishes.
}
```

The flaw here has **two layers**, not just tracing:

- Context/span can be lost across the thread boundary.
- `AcknowledgeMode.AUTO` can ACK as soon as the listener returns while the async task has not persisted business state yet.

The solution must guarantee both **propagation** and **ACK strictly after durable completion**. Consider framework-supported async listener mechanisms, `ContextSnapshot`/Micrometer Context Propagation, or an instrumented executor alongside transactions and idempotency. Do not simply wrap a `Runnable` in a trace scope and assume ACKs are safe.

In reactive pipelines, verify Reactor context propagation and how Observation scopes open and close in your version. Do not rely on imperative `ThreadLocal` assumptions across a reactive pipeline.

## 15. Dashboards and SLIs Needed in Operations

A useful dashboard does more than plot timers. It connects the **broker system** with the **business system**:

| Perspective | Metrics to watch | Action when degrading |
| --- | --- | --- |
| Producer | Publish rate, publish errors, confirm latency, returns/unroutable | Check broker, retry/outbox, routing keys. |
| Queue | `messages_ready`, `messages_unacknowledged`, consumer count | Distinguish backlog from high load, missing consumers, or slow processing. |
| Listener | `spring.rabbit.listener` count/latency/errors, active tasks | Find slow listeners/features, exceptions, and downstream bottlenecks. |
| Retry/DLQ | Redelivery rate, DLQ depth, age of oldest DLQ | Separate permanent vs. transient errors; stop loops. |
| Business | Successful event count, processing lag, duplicate skipped | Verify end-to-end SLOs and at-least-once business effects. |
| Tracing | Traces across API → publisher → consumer → DB, missing parent links | Detect missing instrumentation, context propagation, or exporter issues. |
| Resources | CPU, JVM heap, GC, DB pool, network, consumer concurrency | Identify why throughput stopped scaling. |

Example interpretations:

- **Queue ready rising, listener p95 normal, low consumer count:** check for missing consumers or low concurrency.
- **Queue unacked rising, listener p95 spiking:** downstream/DB or ACK is slow; adding consumers may not help.
- **Template p95 normal while confirm latency rises:** the publish API call does not reflect full broker durability; inspect confirms.
- **Multiple consumer spans for the same event ID without matching business count increases:** the system may be redelivering/retrying; check dedup markers.
- **Traces missing the consumer segment even though the broker delivered messages:** inspect factory Observation, propagation headers, and sampling.

Never expose queues or payloads containing sensitive data on public dashboards or logs. Retention for metrics/traces and access control on the tracing backend are also part of operations.

## 16. Hands-On Verification Layer by Layer

### Experiment A — Legacy Timer Baseline vs. Observation

1. Run a Spring AMQP **3.2** application with Micrometer and `MeterRegistry`, without enabling Observation yet.
2. Send 20 messages; check the legacy `spring.rabbitmq.listener` metric if Timer instrumentation is active under your configuration.
3. Enable `spring.rabbitmq.template.observation-enabled=true` and `spring.rabbitmq.listener.simple.observation-enabled=true`.
4. Inspect `spring.rabbit.template`, `spring.rabbit.listener`, and their tags.
5. Compare with legacy: explain why the old Timer no longer appears for the same component once switched to Observation.

**Expected result:** Observation instrument names appear without double-counting legacy Timers; the listener actually uses the enabled factory.

### Experiment B — Cross-Service Trace

1. Service A receives an HTTP request and publishes to `orders.events.x` via an Observation-enabled `RabbitTemplate`.
2. Service B consumes the message via `@RabbitListener` using a factory with `observationEnabled=true`.
3. Add Micrometer Tracing + OpenTelemetry bridge and exporter per your Boot version, and run a compatible Collector/Tempo/Jaeger backend.
4. Set `management.tracing.sampling.probability=1.0` **in test only**.
5. Send one request and verify the trace shows linked producer and consumer spans.
6. Inspect message headers for propagation context; compare `traceId` with `eventId`.

### Experiment C — Disable One Side of Instrumentation

Turn off Observation on either the publisher or the consumer alone. Resend the request and observe whether a span disappears or splits into disconnected traces. Re-enable it and verify. Also test a non-Spring publisher that omits tracing headers to see how the consumer starts a trace when no parent exists.

### Experiment D — Redelivery and Idempotency

Intentionally have the listener throw an exception on a test event with bounded retry/backoff and a DLQ configured. Observe consumer span counts and retry logs. Next, simulate a crash after DB commit but before ACK in an isolated environment, verifying that event ID and unique constraints prevent duplicate business effects.

**Explanation:** per-delivery traces differ from the count of durably recorded business events.

### Experiment E — Batch Listener

Enable `consumerBatchEnabled=true` and `batchListener=true` on a listener accepting a list. Observe metrics/tracing and compare against the batch Observation limitation in the documentation. Record `batch_size` and `batch_processing_duration` in application metrics rather than expecting framework-generated per-record spans.

### Experiment F — Stream Versions 3.0.4 vs. 3.0.5+

In a separate test project, compare stream Observation docs/APIs between **3.0.4** and **3.0.5**. When upgraded, enable Observation on `RabbitStreamTemplate` and the stream listener container, and verify `spring.rabbit.stream.*` names. Do not mistakenly apply queue metric `spring.rabbit.listener` to the stream protocol.

### Experiment G — Reply Tracing in 4.2

With Spring AMQP 4.2+, perform request–reply via `RabbitTemplate`/`@RabbitListener`. Observe the reply PRODUCER span as a child of the listener CONSUMER span, and inspect reply propagation headers. On earlier versions, note the difference rather than guessing.

## 17. Common Pitfalls

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Actuator present but no AMQP traces | `observationEnabled` is still false on template/listener. | Enable both on the actual beans/factories in use. |
| Observation timers exist but no traces in backend | Missing Micrometer Tracing bridge, exporter, sampling, or backend not receiving data. | Check dependencies, endpoints, and exporter logs. |
| Only `spring.rabbitmq.listener` appears | Using legacy Micrometer Timer. | Check version; enable Observation on 3.0+ to get `spring.rabbit.listener`. |
| Old metric dashboards empty after upgrade | Names/tags changed from legacy Timer to Observation. | Update queries/dashboards; verify against `/actuator/metrics`. |
| Producer and consumer traces disconnected | Missing propagation headers or mismatched propagator configuration. | Check W3C/B3 headers, converters/post-processors, and auto-config. |
| Custom listener has no trace | Listener references a different factory than the observed one. | Match `containerFactory` to the running observed bean. |
| Batch listener does not emit expected per-item spans | Spring AMQP does not create Observations for Batch Listener Containers. | Use batch metrics/logs or instrumentation with span links. |
| Higher metric granularity overloads Prometheus | Tags contain eventId/orderId/user ID. | Use bounded low-cardinality tags; keep IDs in controlled logs/traces. |
| Multiple spans for one event | Message was replayed/requeued/republished. | Rely on event ID and idempotency; inspect delivery/retry history. |
| Clean traces yet events still go missing | Tracing does not replace publisher confirms, ACK, or durable queues. | Configure delivery reliability separately. |
| Missing child spans during async work | Context not propagated across thread/reactive boundary. | Use context propagation and ACK upon completion. |
| No `spring.rabbit.stream.*` on AMQP 3.0.4 | Stream Observation was introduced in 3.0.5. | Upgrade version if needed. |
| Reply lacks PRODUCER span on older versions | Automatic reply observation is documented starting in 4.2. | Check version or add custom instrumentation. |
| Boot 3.5 properties have no effect on Boot 4 | Tracing starter/export properties changed. | Check the matching Boot BOM and reference docs. |

## 18. Core Takeaways

- **Spring AMQP 2.2** introduced the **legacy Micrometer listener Timer**; **3.0** added **Micrometer Observation** for `RabbitTemplate` and listeners, requiring `observationEnabled`.
- **When Observation is enabled, the component's legacy Timer is no longer emitted as before.** New metric names are `spring.rabbit.listener` and `spring.rabbit.template`; do not confuse them with `spring.rabbitmq.listener`.
- **Turning Observation into distributed tracing requires a Micrometer Tracing bridge, context propagation, a sampler, and an exporter/backend.** Adding Actuator or calling `setObservationEnabled(true)` alone does not guarantee exported traces.
- **RabbitMQ Streams gained Observation in 3.0.5** with `spring.rabbit.stream.*`; **reply PRODUCER observation arrived in 4.2** when enabled.
- **Batch Listener Containers do not create automatic Observations** per Spring AMQP documentation. Measure batches explicitly with metrics; multi-parent tracing requires careful design.
- **Trace ID does not replace Event ID.** Tracing does not guarantee exactly-once processing, verify publish durability, or replace queue/ACK/DLQ metrics.
- **Build dashboards linking application + broker + business:** queue lag, consumer timing, retry/DLQ, publisher confirms, and business completion must be viewed together.

## References

- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/4.2/amqp/receiving-messages/micrometer-observation.html): enabling Observation since 3.0, conventions, batch limitation, and 4.2 reply tracing.
- [Spring AMQP — Micrometer Integration](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer.html): legacy Micrometer Timer since 2.2, `spring.rabbitmq.listener` name, and tags.
- [Spring AMQP — Micrometer Observation Documentation](https://docs.spring.io/spring-amqp/reference/appendix/micrometer.html): metric/span names, timers, and low-cardinality key values.
- [Spring AMQP — Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html): Streams Observation since 3.0.5 and dedicated conventions.
- [Spring AMQP — Changes in 3.0 Since 2.4](https://docs.spring.io/spring-amqp/reference/4.0/appendix/previous-whats-new/changes-in-3-0-since-2-4.html): Micrometer Observation 3.0 milestone.
- [Spring AMQP — RabbitTemplate API 3.0](https://docs.spring.io/spring-amqp/docs/3.0.14/api/org/springframework/amqp/rabbit/core/RabbitTemplate.html): `setObservationEnabled` and `setObservationConvention`.
- [Spring AMQP — DefaultRabbitListenerObservationConvention API](https://docs.spring.io/spring-amqp/docs/3.1.x/api/org/springframework/amqp/rabbit/support/micrometer/RabbitListenerObservation.DefaultRabbitListenerObservationConvention.html): custom low-cardinality tags.
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): Micrometer Tracing + OpenTelemetry/OTLP on Boot 3.5.
- [Spring Boot 4 — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Boot 4 OpenTelemetry starter and exporter properties.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.*.observation-enabled` properties.
- [Micrometer — Observation Documentation](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): registry, handlers, key values, and observation scopes.
- [RabbitMQ — Prometheus Metrics](https://www.rabbitmq.com/docs/prometheus): broker queue metrics and the Prometheus plugin.

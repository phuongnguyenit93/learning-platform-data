# Monitoring Spring Listeners with Micrometer and Appropriate Observation

## 1. Objectives and Real-World Scenario

In the **Observability** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module, we learn how to build asynchronous messaging with exchanges, queues, bindings, and routing, sending and receiving via Java/Spring AMQP; handling publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

In production, **a message entering RabbitMQ** does not mean **a Java listener processed it successfully**. A queue can grow in depth while the broker is completely healthy; a listener can remain registered as a consumer while its threads block on the database; failures can retry and move to a DLQ; or a message can be ACKed even though the business side effect went wrong.

Consider the `order-worker` service:

- Exchange `shop.events` routes to quorum queue `shop.orders.work`.
- Spring Boot runs `@RabbitListener(id="orders-handler", queues="shop.orders.work")`.
- The listener validates JSON, checks idempotency, writes to the database, calls a secondary service, and succeeds only once the business transaction commits.
- Retries/backoff can cause a message to run multiple times; RabbitMQ connections can drop and the listener container auto-recovers.
- Operations needs visibility into **processing rate, duration, errors, retries, backlogs, unacked deliveries, redeliveries, and traces flowing producer → broker → consumer**.

This lesson uses **Micrometer metrics**, **Micrometer Observation**, and **Micrometer Tracing** to observe Spring listener behavior and correlate it with RabbitMQ broker metrics. Never confuse instrumenting Java methods with directly measuring queue contents.

### 1.1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish Spring AMQP's **legacy Micrometer Timer** from modern **Micrometer Observation** covering both metrics and traces.
2. Recognize exact metric names and tags: `spring.rabbitmq.listener` (legacy) vs. `spring.rabbit.listener` (Observation).
3. Enable Observation on `SimpleRabbitListenerContainerFactory`, `DirectRabbitListenerContainerFactory`, and `RabbitTemplate` via Spring Boot properties or Java configuration.
4. Expose the Prometheus endpoint via Actuator and read `count`, `rate`, mean duration, and p95/p99 when histograms are enabled.
5. Understand why stable `@RabbitListener` IDs and low-cardinality tags matter for metric costs.
6. Configure `RabbitListenerObservationConvention` to add fixed tags while keeping dynamic message IDs, order IDs, or tenant IDs from exploding cardinality.
7. Follow distributed traces between `RabbitTemplate` publishers and `@RabbitListener` consumers while understanding sampling and context-propagation limits.
8. Combine **broker queue depth/Unacked/redelivery/consumer count** with **listener duration/errors** to isolate bottlenecks.
9. Measure retries, DLQs, idempotency, publisher confirms, and business throughput with custom counters/timers whenever built-in observation falls short.
10. Test instrumentation, handle batch listeners, avoid double-counting, and write actionable alerts and runbooks.

> **Scope:** Spring AMQP 3.0+ provides Observation for `RabbitTemplate` and listener containers. Configuration details depend on Spring Boot 3.x/4.x and AMQP 0-9-1; do not mix with Generic AMQP 1.0 or the newer RabbitMQ AMQP 1.0 client. This lesson references current Spring AMQP 4.x and Spring Boot documentation; always pin and verify against your deployed version.

## 2. Observability Draws from Multiple Data Sources

### 2.1. Three Signals and Two Vantage Points

**Metrics** are numeric aggregations over time (calls/second, latency, errors, queue depth).

**Traces** are linked spans tracking a request or event across services, showing the producer → messaging → consumer → DB path.

**Logs** capture detailed events and exceptions, helping inspect `eventId`, retry causes, and outcomes. Logs must be redacted and include trace IDs to link with traces where available.

RabbitMQ has two vantage points:

```mermaid
flowchart LR
    P["Order API / RabbitTemplate"] -->|"AMQP publish"| B["RabbitMQ broker / quorum queue"]
    B -->|"AMQP deliver"| L["@RabbitListener"]
    L --> DB["Business DB / API"]
    P -.-> M1["Micrometer template observation"]
    L -.-> M2["Micrometer listener observation"]
    B -.-> M3["rabbitmq_prometheus broker metrics"]
    M1 --> O["Prometheus / Tracing backend"]
    M2 --> O
    M3 --> O
    DB -.-> M4["DB / application metrics"]
    M4 --> O
```

- **Micrometer in the Spring app:** listener invocation duration, call counts, trace context, and custom business metrics.
- **RabbitMQ broker Prometheus plugin:** Ready/Unacked counts, publishes, deliveries, acknowledgements, redeliveries, connections, queue/cluster state, and resource alarms.
- **Application/DB:** transaction duration, actual completed orders, retries/backoff, blocked duplicates, and downstream outcomes.

**No single metric captures full end-to-end delivery.**

### 2.2. Why "Fast Listener Processing" Does Not Guarantee a Healthy Queue

Example:

```text
Publisher:             120 messages/second
Spring listeners:       80 invocations/second
Mean listener duration: 0.12 second
Broker ready:           growing +40 messages/second
Broker unacked:         up to prefetch x consumers
Consumer redelivery:    low
```

Listener latency looks "great," yet **total throughput trails input**, so backlog grows continuously. Conversely, a spiking listener invocation rate could signal a **requeue loop** rather than more orders succeeding.

### 2.3. Quick Diagnostic Table

| Signal | Where to Read? | Correct Interpretation |
| --- | --- | --- |
| Listener duration p95 | Micrometer in Spring | Per-invocation listener duration per instrumentation |
| Listener invocation rate | Timer count/rate | **Invocation count**, not unique event IDs |
| Business completed count | App-defined counter | Successful business outcomes, guarded against double-counting |
| Queue `messages_ready` | RabbitMQ broker | Messages ready for delivery, excluding Unacked |
| Queue `messages_unacked` | RabbitMQ broker | Messages delivered to consumers awaiting ACK |
| Queue total depth | RabbitMQ broker | Ready + Unacked per queue semantics |
| Redelivered messages rate | RabbitMQ broker | Messages delivered again (timeout/crash/requeue) |
| DLQ depth | RabbitMQ broker | Backlog of failed payloads requiring business review |
| Publisher confirms/returns | `RabbitTemplate`/Java Client + app counters | Separates broker acceptance from unroutable messages |
| Producer → consumer trace | Micrometer Tracing + collector | Sampled path visibility, not a complete delivery ledger |

## 3. Two Spring AMQP Modes: Micrometer Timer vs. Micrometer Observation

### 3.1. Legacy Micrometer Timer (`spring.rabbitmq.listener`)

Since Spring AMQP 2.2, listener containers automatically record a Micrometer `Timer` when Micrometer is on the classpath and the `ApplicationContext` contains a suitable `MeterRegistry`.

**Legacy** meter name:

```text
spring.rabbitmq.listener
```

Typical tags:

| Key | Example | Meaning |
| --- | --- | --- |
| `listenerId` | `orders-handler` | ID or bean name of the listener container |
| `queue` | `shop.orders.work` | Queue name (or queue list for batch consumers) |
| `result` | `success`, `failure` | Outcome of the listener invocation |
| `exception` | `none`, `ListenerExecutionFailedException` | Container-recorded exception tag |

Spring AMQP tracks timers for successful/failed listener invocations. You can disable them via `micrometerEnabled=false` on the container and add tags via `micrometerTags`.

**Limitation:** this mode emits **metrics** only and does not drive the full distributed tracing/span context pipeline of Micrometer Observation.

### 3.2. Micrometer Observation (`spring.rabbit.listener`)

Spring AMQP 3.0+ supports Observation for `RabbitTemplate` and listener containers. When `observationEnabled=true`:

- The framework creates an Observation wrapping publish/listener execution.
- Observations feed both **metric handlers** (Timers) and **tracing handlers** (spans) when `ObservationRegistry` is configured.
- **Legacy container Micrometer Timers are disabled** so two timers do not measure the same invocation twice.
- You can supply `RabbitListenerObservationConvention` for custom key-values and contextual names.
- For annotated listeners, enable Observation on the **container factory** (or matching Boot properties).

**Observation** metric/span names for listeners:

```text
spring.rabbit.listener
spring.rabbit.listener.active   # long task timer
```

Low-cardinality keys in current Spring AMQP docs:

| Key | Value | Notes |
| --- | --- | --- |
| `messaging.destination.name` | Queue name bound to the listener | Fixed/managed queue name |
| `spring.rabbit.listener.id` | Listener ID | Should remain stable across deployments |

Default trace spans can also carry high-cardinality attributes like delivery tag `messaging.rabbitmq.message.delivery_tag`; **never copy delivery tags into metric labels**.

### 3.3. Comparison Table to Remember

| Aspect | Legacy Micrometer Timer | Micrometer Observation |
| --- | --- | --- |
| Introduced | Spring AMQP 2.2 | Spring AMQP 3.0 |
| Enabled when | Micrometer + `MeterRegistry` present, container timers enabled | `observationEnabled=true` on template/container factory |
| Listener meter | `spring.rabbitmq.listener` | `spring.rabbit.listener` |
| Default tags | `listenerId`, `queue`, `result`, `exception` | `messaging.destination.name`, `spring.rabbit.listener.id`; custom tags via convention |
| Traces | Not emitted directly by Timer | Emits spans via tracing handlers |
| Interaction | Enabling Observation turns off legacy container timers | Never sum both metric families as if they were identical |
| Customization | `micrometerTags`/`micrometerEnabled` | `RabbitListenerObservationConvention` |
| Best suited for | Existing legacy dashboards needing listener timers only | Unified metrics + tracing and context propagation |

**Common mistake:** turning on `spring.rabbitmq.listener.simple.observation-enabled=true` while dashboards still query `spring_rabbitmq_listener_seconds_count`, then concluding listeners stopped working. In reality, the metric switched to `spring_rabbit_listener_seconds_count`.

### 3.4. Do Not Mix Both in Reports

During migration:

1. Record current RabbitMQ/Spring AMQP/Boot versions.
2. Inventory existing dashboard metric names and labels.
3. Enable Observation in staging or a canary group.
4. Build queries for `spring.rabbit.listener` rather than mechanically copying legacy tag names.
5. Confirm the app exporter emits the new timer and pair with business counters so error visibility is never lost.
6. Update Grafana dashboards and alert rules before rolling out fleet-wide.

**Never add `_count` across both meter families** for total throughput during mixed rollouts; pods in different modes emit different schemas, distorting sums.

## 4. Spring Boot Dependencies: Metrics, Tracing, and Exporter Are Distinct Pieces

### 4.1. Choosing the Right Starter for Your Spring Boot/AMQP Version

Example for **Spring Boot 3.x with RabbitMQ AMQP 0-9-1**:

```xml
<!-- pom.xml: versions managed by Spring Boot BOM -->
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
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
  </dependency>
</dependencies>
```

On **Spring Boot 4.x**, the RabbitMQ AMQP **0-9-1** starter is `spring-boot-starter-rabbitmq`; `spring-boot-starter-amqp` in Boot 4 can refer to generic **AMQP 1.0**, so never swap starters blindly by name alone. Verify against the matching Boot documentation.

**Avoid confusing ecosystems:**

| Protocol / Integration | Typical Listener | Configuration Prefix |
| --- | --- | --- |
| RabbitMQ AMQP 0-9-1, Spring Rabbit | `@RabbitListener` | `spring.rabbitmq.*` |
| RabbitMQ Streams via Spring Rabbit stream | Stream listener container | `spring.rabbitmq.listener.stream.*` and stream client |
| Generic AMQP 1.0 (Boot 4) | `@AmqpListener` | `spring.amqp.*` |
| RabbitMQ-specific AMQP 1.0 (Boot 4) | Separate API/containers | `spring.amqp.rabbitmq.*` |

Examples in this lesson target Spring AMQP **0-9-1** unless explicitly marked for streams.

### 4.2. Adding Distributed Tracing

Add a **Micrometer Tracing** bridge and exporter matching your stack (Boot 3.x example):

```xml
<!-- Add when exporting spans to an OpenTelemetry Collector -->
<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-tracing-bridge-otel</artifactId>
</dependency>
<dependency>
  <groupId>io.opentelemetry</groupId>
  <artifactId>opentelemetry-exporter-otlp</artifactId>
</dependency>
```

Use versions managed by the Boot BOM. Configure the OTLP endpoint, auth, and truststore per deployment without hardcoding tokens. Having Micrometer Observation **does not automatically mean** a collector/exporter is running or spans are being shipped.

### 4.3. Observability Deployment Architecture

```mermaid
flowchart TB
    A["Spring Rabbit application"]
    A --> T["@RabbitListener + observationEnabled"]
    A --> P["RabbitTemplate + observationEnabled"]
    T --> REG["Micrometer ObservationRegistry"]
    P --> REG
    REG --> MET["MeterRegistry / Actuator Prometheus"]
    REG --> TR["Micrometer Tracing Bridge"]
    TR --> OT["OpenTelemetry Collector / Tempo / Jaeger"]
    MET --> PROM["Prometheus"]
    B["RabbitMQ Broker"] --> PLG["rabbitmq_prometheus /metrics"]
    PLG --> PROM
    PROM --> GRAF["Grafana + alerting"]
    OT --> GRAF
```

App metrics and broker metrics are **two separate scrape targets** with distinct names and labels, never a single exporter.

## 5. Enabling Observation via `application.yml`

### 5.1. Spring Boot Sample Using `SimpleMessageListenerContainer`

```yaml
spring:
  application:
    name: orders-worker
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    virtual-host: /shop

    listener:
      type: simple
      simple:
        observation-enabled: true
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 6
        prefetch: 16

    template:
      observation-enabled: true
      mandatory: true
    publisher-confirm-type: correlated
    publisher-returns: true

management:
  endpoints:
    web:
      exposure:
        # Lab only. Production restricts via network + Spring Security.
        include: health,info,metrics,prometheus
  metrics:
    tags:
      application: orders-worker
  tracing:
    sampling:
      probability: 0.1
```

**Explanation:**

- `spring.rabbitmq.listener.simple.observation-enabled=true`: enables Observation on the Boot auto-configured simple listener factory.
- `spring.rabbitmq.template.observation-enabled=true`: observes `RabbitTemplate` publishes.
- Spring container `acknowledge-mode=auto` is **not** broker `autoAck`: the container ACKs after successful listener completion per configuration.
- `management.endpoints.web.exposure.include` exposes appropriate Actuator endpoints; **never** expose `/actuator/metrics` or `/actuator/prometheus` openly on the public Internet.
- `management.tracing.sampling.probability` controls span sampling, **not** metric collection frequency.
- `publisher-confirm-type`/`publisher-returns` support reliability without automatically producing business-level confirmed/returned counters sufficient to detect message loss.

Host/port above omit TLS for lab simplicity; production needs AMQPS, truststore/SAN verification, secrets, and least-privilege credentials.

### 5.2. When Using `DirectMessageListenerContainer`

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        observation-enabled: true
        acknowledge-mode: auto
        consumers-per-queue: 2
        prefetch: 16
    template:
      observation-enabled: true
```

Do not set `listener.type=direct` and then enable only `listener.simple.observation-enabled=true`; that property applies only to the **simple factory**. Always check the active container type when using custom factories or `@RabbitListener(containerFactory=...)`.

### 5.3. Stream Listeners Have Their Own Path

With Spring Rabbit Stream integration, `spring.rabbitmq.listener.stream.observation-enabled` configures stream listeners (when auto-configured with matching dependencies). Default stream listener metric names **differ**:

```text
spring.rabbit.stream.listener
spring.rabbit.stream.listener.active
```

Never lump `spring.rabbit.stream.listener` together with `spring.rabbit.listener` as identical semantics: streams use offsets and retention rather than AMQP 0-9-1 work-queue acknowledgements.

### 5.4. Boot Properties Do Not Automatically Govern Every Custom Factory

When defining a custom `SimpleRabbitListenerContainerFactory`/`DirectRabbitListenerContainerFactory` or multiple factories per queue:

- Custom factories do not automatically inherit all Boot auto-configured properties.
- To preserve Boot defaults, apply your Boot version's *factory configurer* before calling `setObservationEnabled(true)`.
- Enable Observation explicitly on each factory.
- Reference exact bean names in `@RabbitListener(containerFactory="...")`.
- Verify `ObservationRegistry` is wired into the context.

## 6. Java Configuration: An Intentionally Observed Listener

### 6.1. Creating a Listener Factory via the Spring AMQP API

```java
package example.observability;

import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ListenerObservationConfig {

    @Bean
    public SimpleRabbitListenerContainerFactory observedListenerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(6);
        factory.setPrefetchCount(16);
        factory.setObservationEnabled(true);

        return factory;
    }
}
```

When replacing Boot's default factory with this custom bean, **it does not automatically inherit Boot settings for retries, error handlers, converters, or advice chains**. Re-apply those explicitly or pass them through a version-compatible Boot configurer.

### 6.2. Stable Listener ID

```java
package example.observability;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderMessageListener {

    private final OrderProcessingService service;

    public OrderMessageListener(OrderProcessingService service) {
        this.service = service;
    }

    @RabbitListener(
        id = "orders-handler",
        queues = "shop.orders.work",
        containerFactory = "observedListenerFactory"
    )
    public void receive(String json) {
        // Validate JSON, deduplicate, and commit DB transaction.
        service.processIdempotently(json);
    }
}
```

`OrderProcessingService` is an idempotent application bean (declared separately). Leaving exceptions **uncaught** in the listener allows Spring's error handler/retry/DLX to handle failures per policy. Catching and swallowing errors causes Observation to record a successful invocation even though business work failed.

**Never attach raw JSON, `orderId`, email, `customerId`, or `messageId` to metric tags.** Use access-controlled traces/logs instead of inflating metric cardinality.

### 6.3. Why `id="orders-handler"` Matters

If the framework auto-generates IDs or registers dynamic listeners with UUIDs, every deployment mints fresh label values and bloats time series.

```text
Good:
  spring.rabbit.listener.id=orders-handler
  messaging.destination.name=shop.orders.work

Bad:
  spring.rabbit.listener.id=orders-handler-6f5aee08-...
  orderId=84a10fd7-...        # NOT a metric label
  eventId=E-2026-000001 ...   # NOT a metric label
```

Auto-generated/broker-named or tenant-specific queue names can also drive `messaging.destination.name` cardinality skyward. Standardize namespaces and avoid rotating ephemeral queue names needlessly.

## 7. Proper Custom Observation Conventions

### 7.1. Why Use a Convention?

Default Observation conventions emit library-standard tags. Operations teams often want **one fixed, low-cardinality tag**—such as `business.flow=order_ingestion` or `app.component=order-worker`—to group dashboards by domain.

Never use a convention to turn message headers, payloads, dynamic routing keys, or request IDs into low-cardinality metric labels.

### 7.2. Adding a Constant Low-Cardinality Tag

```java
package example.observability;

import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import org.springframework.amqp.rabbit.support.micrometer.RabbitListenerObservation;
import org.springframework.amqp.rabbit.support.micrometer.RabbitMessageReceiverContext;
import org.springframework.amqp.rabbit.support.micrometer.RabbitListenerObservationConvention;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RabbitObservationConventionConfig {

    @Bean
    public RabbitListenerObservationConvention listenerObservationConvention() {
        return new RabbitListenerObservation.DefaultRabbitListenerObservationConvention() {
            @Override
            public KeyValues getLowCardinalityKeyValues(
                    RabbitMessageReceiverContext context) {

                return super.getLowCardinalityKeyValues(context)
                    .and(KeyValue.of("business.flow", "order_ingestion"));
            }
        };
    }
}
```

**Under Spring Boot auto-configuration**, a `RabbitListenerObservationConvention` bean wires into the **default factory** where supported. When using the custom `observedListenerFactory` from Section 6.1, you must **wire the convention into the factory explicitly**:

```java
@Bean
SimpleRabbitListenerContainerFactory observedListenerFactory(
        ConnectionFactory connectionFactory,
        RabbitListenerObservationConvention convention) {

    SimpleRabbitListenerContainerFactory factory =
        new SimpleRabbitListenerContainerFactory();

    factory.setConnectionFactory(connectionFactory);
    factory.setObservationEnabled(true);
    factory.setObservationConvention(convention);
    return factory;
}
```

This is an **alternative definition** for `observedListenerFactory` in Section 6.1—do not register two beans with the same name simultaneously. When using a Boot configurer, apply your custom convention after the configurer applies defaults.

### 7.3. Low-Cardinality vs. High-Cardinality

| Data Type | Where Should It Go? | Example |
| --- | --- | --- |
| Stable listener name | Metric tag + span | `orders-handler` |
| Fixed queue name | Metric tag + span | `shop.orders.work` |
| Bounded service/env | Common metric tags/spans | `orders-worker`, `production` |
| Bounded business category | Optional metric tag | `order_ingestion` |
| Event/message ID | Traces/logs, never metric labels | `E-7cd...` |
| Dynamic customer/tenant/user ID | Controlled logs, avoid automatic span tags | Sensitive / high-cardinality data |
| JSON payload or stack trace | Scrubbed structured logs/error tracking | Never a metric tag |
| Delivery tag | Default trace span per docs, never low-cardinality metric | Dynamic per-channel number |

In Prometheus, total series grow roughly as the **Cartesian product of label cardinalities**. For example, 20 listener IDs × 100 queues × 2 results × 5 envs = **20,000 series** even before histogram buckets and instance labels. Adding `orderId` with millions of values breaks the design.

### 7.4. Conventions and Business Errors Are Different Concerns

`RabbitListenerObservationConvention` controls **names/key-values** for observations; it cannot know a business flow "failed" if application code catches exceptions and returns normally. For business errors:

- Let exceptions propagate to the container error handler when retry/NACK/DLX is desired.
- Or emit a dedicated **business outcome counter** when the policy is "handle-and-ack."
- Attach trace error status/exceptions through supported Observation/Tracing APIs.
- Never put dynamic exception class names blindly into low-cardinality tags.

## 8. Observation, Traces, and Trace Context Over AMQP

### 8.1. Expected Flow

```mermaid
sequenceDiagram
    participant HTTP as Order API
    participant TM as RabbitTemplate publisher
    participant MQ as RabbitMQ exchange/queue
    participant LI as @RabbitListener consumer
    participant DB as Database
    HTTP->>TM: HTTP request / parent trace
    TM->>MQ: Publish message + trace context headers
    Note over TM: Producer observation/span
    MQ->>LI: Delivery with properties/headers
    Note over LI: Consumer observation/span
    LI->>DB: Idempotent transaction
    DB-->>LI: Commit result
    LI-->>MQ: Ack or error/retry handling
```

When Observation is enabled on both `RabbitTemplate` and the listener container, Micrometer Tracing handlers inject/extract trace context in AMQP headers, linking spans across services. Actual export still depends on tracing bridges, propagators, collectors, and sampling.

### 8.2. Distinct Time Intervals

| Interval | Measured By | Do Not Confuse With |
| --- | --- | --- |
| API → broker publish | `RabbitTemplate` Observation + separate confirms | Consumer DB time |
| Broker queue wait time | Custom enqueue timestamp or compatible broker metrics | Listener duration normally **excludes** Ready wait time |
| Broker → listener dispatch | Broker delivery metrics or instrumentation | Processing duration |
| Listener invocation | `spring.rabbit.listener` Timer | Does not include minutes sitting in Ready |
| Listener → DB/HTTP | Child spans, DB/HTTP metrics | May include internal retries/timeouts |
| Consumer ACK completion | App/container state + broker ACK counters | No per-ACK broker response like publisher confirms |
| End-to-end business request | Custom event timestamp/histogram + tracing | Traces may not be sampled for every event |

**A connected trace does not prove exactly-once delivery.** Under at-least-once delivery, an event can redeliver and create multiple consumer spans. Correlate logs via event ID rather than turning event IDs into Prometheus labels.

### 8.3. Propagation Across Retry/DLX/DLQ

In RabbitMQ:

- Requeue redeliveries preserve existing headers, though the new attempt starts a fresh consumer Observation.
- Republish retries, delay queues, or DLX hops can alter headers or create fresh messages; propagation depends on republishing logic and converters/clients.
- `x-death` and routing metadata aid dead-letter debugging—they do not replace `traceparent`.
- If a bridge uses raw Java Client or Shovel/Federation, do not assume every hop shares identical propagators and header rules.
- Constructing a fresh message without copying headers drops trace context.
- Consumers must tolerate **missing parents**: open a root span when publishers omit context or traces are unsampled.

### 8.4. Protecting Trace/Baggage Data

Never place `customerId`, bearer tokens, passwords, payment details, or raw bodies into default span tags or baggage. Baggage propagates widely and requires strict privacy/retention policies. Use proper MDC integration to log trace IDs—**never dump all AMQP headers into logs**.

### 8.5. Instrumentation Across Async/Thread Boundaries

`@RabbitListener` runs on container threads where Observation scopes wrap invocations automatically. If a listener spawns a `CompletableFuture` or offloads to a custom executor, active observations/traces **do not cross threads** without explicit context propagation.

For asynchronous handoffs:

- Use `ContextSnapshot`/context propagation or instrumented executors.
- Never assume thread-local trace IDs exist inside async callbacks.
- Close Observations cleanly on completion to avoid leaked scopes or runaway long-task spans.
- Align acknowledgement mode with async lifecycle and channel thread safety; never ACK early while business work still runs in the background.

## 9. Measuring Business Success, Retries, and DLQs: Default Metrics Are Not Enough

### 9.1. Timers Do Not Guarantee "Orders Processed Successfully"

Micrometer listener timers measure **invocations**; product/business monitoring also needs:

- How many **distinct event IDs** committed?
- How many delivery attempts failed validation, database, or downstream calls?
- How many retries ran before routing to DLQ?
- How many redelivered messages **skipped side effects** via idempotency?
- How much time elapsed from event creation/publish to business DB commit?
- How many events sit pending in the outbox, and how old is the oldest?

One event can trigger a listener **multiple times** across redeliveries. Therefore `spring.rabbit.listener` count **does not equal** unique created orders.

### 9.2. Custom Counters with Bounded Tags

```java
package example.observability;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class MeasuredOrderListener {

    private final OrderService service;
    private final Counter success;
    private final Counter failure;

    public MeasuredOrderListener(OrderService service, MeterRegistry registry) {
        this.service = service;

        this.success = Counter.builder("orders.listener.outcomes")
            .description("Order processing outcomes")
            .tag("result", "success")
            .register(registry);

        this.failure = Counter.builder("orders.listener.outcomes")
            .description("Order processing outcomes")
            .tag("result", "failure")
            .register(registry);
    }

    @RabbitListener(
        id = "orders-outcome-handler",
        queues = "shop.orders.work"
    )
    public void onMessage(String json) {
        try {
            service.processIdempotently(json);
            success.increment();
        }
        catch (RuntimeException ex) {
            failure.increment();
            // Let Spring AMQP retry/error handler decide
            // reject/nack/DLX per policy.
            throw ex;
        }
    }
}
```

`OrderService` is a business Spring bean, e.g.:

```java
package example.observability;

public interface OrderService {
    /** Commit transaction idempotently; do not double-apply duplicate events. */
    void processIdempotently(String json);
}
```

**When to increment?** Only after the transaction commits or the business outcome is durable. Incrementing before committing miscounts when transactions roll back. In-memory counters also never replace a financial ledger: when pods crash, they do not replace the DB/inbox.

### 9.3. Bounded Failure Classification

| `failure.kind` Tag | Meaning |
| --- | --- |
| `validation` | Invalid schema or field values |
| `database` | DB timeout, deadlock, pool exhaustion |
| `downstream` | Dependent HTTP/gRPC failure |
| `conversion` | JSON deserialization failure |
| `security` | Business authorization rejection |
| `unknown` | Controlled fallback |

Never put `exception.getMessage()` or dynamic class names into tags—messages can leak SQL, PII, and order IDs. Messages routed to a DLQ by a recoverer after exhausting retries bypass the listener's final exception catch; instrument at the **recoverer/republish boundary** and monitor the DLQ directly.

### 9.4. Retries Span Multiple Layers

1. Spring Retry advice inside a single listener invocation;
2. NACK/requeue causing broker **redelivery** (new invocation);
3. TTL/delay queues + DLX creating delayed deliveries;
4. Outbox retries on the publisher;
5. Internal HTTP/DB retries inside service calls.

Each layer has distinct semantics that a single timer count blurs together. Define custom metrics with low-cardinality tags:

```text
orders.listener.outcomes{result=success|failure|duplicate_skipped}
orders.listener.retry.attempts{failure_kind=database|downstream|...}
orders.dlq.published{reason=validation|retry_exhausted|...}
orders.outbox.pending                     # Gauge backed by business DB
orders.processing.end_to_end.duration     # Timer with explicit event timestamp
```

These are **application-designed metrics**, not built-in Spring AMQP meters. When exported as Prometheus Counters, `_total` may be appended automatically.

## 10. Spring Actuator: Verifying Metrics Actually Exist

### 10.1. Useful Endpoints

After sending a test message through `@RabbitListener`:

```bash
# Lab only; endpoint access must be restricted.
curl --fail --silent --show-error \
  http://localhost:8080/actuator/metrics

# Observation timer (canonical Micrometer name):
curl --fail --silent --show-error \
  http://localhost:8080/actuator/metrics/spring.rabbit.listener

# Legacy listener timer if Observation is off:
curl --fail --silent --show-error \
  http://localhost:8080/actuator/metrics/spring.rabbitmq.listener

# Prometheus exposition:
curl --fail --silent --show-error \
  http://localhost:8080/actuator/prometheus
```

If a meter is **absent** before any message arrives, Micrometer may simply register series lazily on the first invocation; do not conclude `observationEnabled` is broken while the queue is empty. Send one test delivery, wait for the recorder/exporter, and re-check.

### 10.2. Timer Names in Prometheus

Canonical Micrometer meter `spring.rabbit.listener` is a Timer. In many Spring Boot/Micrometer Prometheus setups it exports as:

```text
spring_rabbit_listener_seconds_count
spring_rabbit_listener_seconds_sum
spring_rabbit_listener_seconds_max
spring_rabbit_listener_seconds_bucket  # only if histograms are enabled
```

Verify exact names, suffixes, and labels **directly on the live endpoint**; Prometheus client versions, Micrometer versions, and meter filters affect output.

`spring.rabbit.listener.active` is a **long-task timer**, not a standard Timer. Inspect its live series names in the exporter rather than assuming `_seconds_count`/`_sum`.

### 10.3. Computing p95/p99 Requires Histograms

Default Timers export count and total sum; `histogram_quantile` needs `_bucket` series with `le`. Enable histograms selectively per meter:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        "spring.rabbit.listener": true
```

Histograms multiply series count and scrape cost. Enable them only on SLO-critical meters/labels and benchmark overhead in staging first—never blanket-enable histograms across dynamic IDs.

### 10.4. PromQL: Throughput, Mean, p95

**Invocations per second by listener ID** (using labels verified in your exporter):

```promql
sum by (spring_rabbit_listener_id) (
  rate(spring_rabbit_listener_seconds_count[5m])
)
```

**Mean processing time in seconds:**

```promql
sum(rate(spring_rabbit_listener_seconds_sum[5m]))
/
clamp_min(sum(rate(spring_rabbit_listener_seconds_count[5m])), 1e-9)
```

**p95 by listener ID (only when `_bucket` exists):**

```promql
histogram_quantile(
  0.95,
  sum by (le, spring_rabbit_listener_id) (
    rate(spring_rabbit_listener_seconds_bucket[5m])
  )
)
```

Dots in Micrometer tags typically convert to underscores in Prometheus labels. Always verify actual label names on `/actuator/prometheus`. With legacy meters, the name contains `rabbitmq` and labels use `listenerId`/`queue`/`result`/`exception`, requiring different queries.

### 10.5. `RabbitTemplate` Has Its Own Meters

Spring AMQP `RabbitTemplate` Observation emits:

```text
spring.rabbit.template
spring.rabbit.template.active
```

Documented key-values can include `messaging.destination.name` (exchange), `messaging.rabbitmq.destination.routing_key`, and `spring.rabbit.template.name`. If routing keys embed order IDs or user IDs, evaluate cardinality carefully before enabling broadly.

**The `RabbitTemplate` invocation timer does not measure broker publisher-confirm latency.** Confirm/NACK/return callbacks and outbox state need dedicated instrumentation for publish reliability.

## 11. RabbitMQ Prometheus Plugin: The Broker Perspective

### 11.1. App Actuator and Broker Exporter Are Independent Sources

The Spring app's `/actuator/prometheus` reflects Micrometer measurements inside the JVM. It is **not a complete view** of RabbitMQ queue metrics.

RabbitMQ ships `rabbitmq_prometheus`, typically on port `15692`:

```bash
# Lab / approved deployment only; never change production plugins ad hoc.
rabbitmq-plugins enable rabbitmq_prometheus

# Broker metrics endpoint:
curl --fail --silent --show-error \
  http://rabbitmq-node-a:15692/metrics

# Detailed queue metrics by family where supported:
curl --fail --silent --show-error \
  "http://rabbitmq-node-a:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics"
```

In production, manage plugins via Operator/IaC and scrape each broker node per approved configs. Never open metrics ports publicly without firewalls/network policies. `/metrics/detailed` selects requested families, though huge numbers of queues/tags still produce large scrape payloads.

### 11.2. Queue-Side Metrics to Know

| RabbitMQ Broker Metric | Meaning |
| --- | --- |
| `rabbitmq_queue_messages_ready` or `rabbitmq_detailed_queue_messages_ready` | Ready message count |
| `rabbitmq_queue_messages_unacked` or `rabbitmq_detailed_queue_messages_unacked` | Dispatched deliveries awaiting ACK |
| `rabbitmq_queue_messages` or `rabbitmq_detailed_queue_messages` | Total queue depth (Ready + Unacked) |
| `rabbitmq_queue_consumers` | Registered consumers |
| `rabbitmq_detailed_queue_messages_acked_total` | Acknowledged deliveries in detailed queue-delivery family |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Redelivery counter in detailed queue-delivery family |
| Queue-level publish/deliver counters | Arrival/dispatch rates per enabled metric family |
| Connection/channel/alarm/cluster metrics | Broker availability and resource pressure |

**Exact metric names and scopes depend on endpoint, version, and family.** `/metrics` holds coarse/aggregated series while `/metrics/detailed` holds per-queue metrics for requested families. Never assume `queue`/`vhost` labels exist on every scraped metric.

### 11.3. Combining Broker and Listener Signals

| Broker | Spring Listener | Possible Interpretation | Check Next |
| --- | --- | --- | --- |
| Ready rising; Consumers=0 | Invocation rate=0 | Listener not subscribed, auth/topology error | Connection/container logs, `@RabbitListener` |
| Ready rising; Consumers>0 | Listener p95 rising | Slow DB/API or insufficient capacity | Child spans, DB pool, JVM |
| Unacked rising; Ready near 0 | Active listeners busy long | Processing/ACK stalled | Prefetch, DB locks, async handoff |
| Redelivery rising | Invocation rate high; business commits flat | Requeue loop / retry storm | NACKs, retry backoff, DLX |
| DLQ Ready rising | Failure counters rising | Poison messages or downstream outage | DLQ reasons, error classification |
| Publisher confirms healthy | Low listener rate, Ready rising | Producer faster than consumer | Scaling, rate limits |
| App metrics clean yet customer latency high | Listener p95 low | Long queue wait invisible to listener Timer | End-to-end event age |
| Queue Ready/Unacked low | API errors rising | Fault upstream/outside RabbitMQ | HTTP/DB/SLO |
| Quorum queue lacks leader | Listener invocation=0 | Broker availability issue, not app instrumentation | Quorum status, node alarms |

### 11.4. Ready=0 Does Not Mean Backlog Is Cleared

If `messages_ready=0` yet `messages_unacked=500`, the queue still has 500 deliveries awaiting ACK. This can result from high `prefetch × consumers`, slow DB calls, or hung handlers. Always inspect **both Ready and Unacked**, consumer count, and ACK rate.

Even `Unacked=0` does not guarantee health: there might be zero registered consumers. Correlate with business counters, outbox state, and input rates.

## 12. Batch Listeners: Per-Message Observation Is Not Emitted Automatically

### 12.1. Limitation Documented by Spring AMQP

Because distributed trace semantics across multi-message batches are ambiguous, Spring AMQP docs explicitly state that **Observations are not created for Batch Listener Containers**.

- Setting `observationEnabled=true` **does not emit** per-message Observations/spans inside a batch.
- Legacy Micrometer timers (if present) measure **one listener invocation/batch**, not N individual messages.
- Do not blindly pick the first message's `traceparent` as parent for the entire batch without an explicit design.
- RabbitMQ Streams instrumentation/metrics also differ from AMQP work queues—never merge their series.

### 12.2. Two Strategies for Instrumenting Batches

**Measure per batch:**

```text
orders.batch.process.duration
orders.batch.size
orders.batch.result
orders.batch.messages.processed
```

Use a Timer per batch, a `DistributionSummary` for batch size, and a Counter for actually committed messages with clear partial-failure semantics.

**Measure per message:**

Instrument inside the loop using bounded `eventType` tags and record business outcomes. When tracing per message, control sampling and overhead; avoid emitting one span per message in high-throughput streams without quotas.

### 12.3. Batch Metrics Example (Pseudocode)

```java
@RabbitListener(
    id = "orders-batch-handler",
    queues = "shop.orders.work",
    containerFactory = "batchListenerFactory"
)
public void handleBatch(java.util.List<String> batch) {
    // metrics/orderService are application-defined dependencies.
    metrics.recordBatchSize(batch.size());
    int committedCount = orderService.processBatchIdempotently(batch);
    metrics.recordSuccessCount(committedCount);
}
```

This is pseudocode, not a standalone compilable snippet. When a batch succeeds partially before failing, align ACKs/retries with transactions and actual committed counts.

## 13. SLOs and Alerting: Measure Experience Rather Than One Timer

### 13.1. Defining End-to-End Objectives

Example order SLO:

- 99% of broker-confirmed events complete business processing successfully within the agreed time bound.
- Zero duplicate business side effects when events redeliver.
- DLQ items triaged within SLA.
- Node maintenance never breaks quorum on critical queues.

Measuring "event creation → business commit" requires **trusted enqueue/event timestamps**, synchronized clocks, and custom histograms/timers; the listener Timer does not include time spent waiting in Ready.

### 13.2. Alerts Should Combine Multiple Signals

| Alert | Illustrative Condition (Tune to Baseline) | Impact |
| --- | --- | --- |
| Queue backlog rising | Ready rising 10–15 min and publish rate > ack rate | Listener under-provisioned or failing |
| No consumers | Consumers=0 on critical queue > a few minutes | App down / connection lost |
| Listener stalled | Ready>0 and processing rate≈0 | Listener hung or unsubscribed |
| Listener slow | p95 > SLO across multiple windows | DB/HTTP/concurrency bottleneck |
| Failures spike | Business failure counter rising | Business/infra errors |
| Redelivery storm | Redeliver/acked ratio rising | Requeue loop |
| DLQ oldest age | Age/depth exceeds SLA | Unprocessed poison messages |
| Outbox overdue | Oldest pending event age high | Publish/confirm stuck |
| Telemetry missing | Scrape failed or series vanished despite traffic | Exporter/app/dashboard issue |
| Quorum unavailable | Online members < majority | Broker data availability |

Thresholds are **illustrative**, not universal defaults. A listener rate of 0 when Ready=0 can simply be normal idle state, **not a service outage**.

### 13.3. Trace Sampling Differs from Metric Counts

Sampling at 10% reduces span volume and exporter costs; it is **not the fraction of messages actually processed**. Metric handlers record every invocation regardless of trace sampling. Never use Jaeger/Tempo span counts as total throughput or proof of exactly-once execution.

## 14. Observability Testing Matrix

### 14.1. Cases to Verify

| Test | Scenario | What to Observe |
| --- | --- | --- |
| OBS-01 | Simple listener, observation enabled | `spring.rabbit.listener` meter exists after invocation |
| OBS-02 | Direct listener, observation enabled | Metrics appear on direct container |
| OBS-03 | Observation disabled, legacy timer enabled | `spring.rabbitmq.listener` appears given classpath/registry |
| OBS-04 | Both template and listener enable Observation | Producer/consumer spans connect in tracing pipeline |
| OBS-05 | Stable listener `id` | `spring.rabbit.listener.id` tag stays constant across deploys |
| OBS-06 | Custom convention `business.flow` | Bounded tag values on the target factory |
| OBS-07 | Custom factory forgot to enable Observation | Missing metrics/spans caught even when Boot property is set |
| OBS-08 | Listener catches exception and returns | Framework sees success while business counter records failure |
| OBS-09 | Listener throws exception | Retry/error handler runs; invocation still measured |
| OBS-10 | NACK/requeue, redelivery | Invocation count > unique event IDs |
| OBS-11 | DB commits then ACK lost | Redelivers while business side effect applies once |
| OBS-12 | Poison message routed to DLQ | DLQ depth and recoverer counters reflect move |
| OBS-13 | Batch listener container | Do not expect automatic per-message Observations |
| OBS-14 | Empty queue, zero invocations yet | Meter not yet created; idle is not treated as outage |
| OBS-15 | Histogram disabled | Do not expect `_bucket` or p95 queries |
| OBS-16 | Histogram enabled on target meter | Bucket series appear in live exporter |
| OBS-17 | Legacy dashboard queries Observation app | Mismatched meter names/labels detected |
| OBS-18 | Dynamic `messageId` added as metric label | Unit/security test rejects high cardinality |
| OBS-19 | Trace sampling 0.1 | Spans reflect 10% sample while metric counts remain 100% |
| OBS-20 | High broker Ready while listener rate=0 | Stalled listener alerted when traffic is present |
| OBS-21 | High broker Unacked and slow DB | Correlate listener p95, DB metrics, and prefetch |
| OBS-22 | High broker redelivery | Never confuse high invocation rate with useful throughput |
| OBS-23 | Consumer registrations=0 | Topology/auth/connection error detected |
| OBS-24 | Outbox confirm UNKNOWN | Business metric tracks pending retry rather than marking definitely failed |
| OBS-25 | Spring AMQP Stream container | Stream metric names and semantics used separately |
| OBS-26 | Async task on separate executor | Trace context propagation preserved |
| OBS-27 | Boot 3→4 upgrade | AMQP 0-9-1 starter, factory/properties, and labels verified |
| OBS-28 | Metrics endpoint publicly exposed | Security test fails; access must be restricted |
| OBS-29 | Broker scrape timeout | Missing telemetry separated from empty queue |
| OBS-30 | Consumer client healthy, business DB failing | App metrics and logs isolate the right layer |

**Never test only that `/actuator/prometheus` returns HTTP 200.** The endpoint can respond 200 while omitting listener meters due to wrong factory wiring, wrong properties, or zero processed messages.

### 14.2. Unit Testing Custom Business Counters

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

class OutcomeCounterTest {

    @Test
    void meterHasStableTags() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            registry.counter(
                "orders.listener.outcomes", "result", "success"
            ).increment();

            double count = registry.get("orders.listener.outcomes")
                .tag("result", "success")
                .counter()
                .count();

            assertThat(count).isEqualTo(1.0);
        }
    }
}
```

This tests **one custom Counter**, not whether the listener container emits Observations. Testing built-in listener meters requires a real Spring AMQP container, an `ObservationRegistry` with meter handlers, and at least one invocation.

### 14.3. Integration Testing with RabbitMQ Testcontainers

1. Start a test RabbitMQ instance/cluster; never touch production queues.
2. Provision test exchange, queue, and binding; enable Observation on the actual simple/direct listener factory.
3. Wire Spring Boot Actuator registry/`ObservationRegistry`.
4. Publish test message `E-101` to the queue and wait via `Awaitility`/latch with a finite timeout for listener completion.
5. Verify `/actuator/metrics/spring.rabbit.listener` or `MeterRegistry` contains the meter and expected listener ID tag.
6. Send a deterministically failing message; verify error handler/retry policy and custom outcome counter.
7. Trigger requeue and redelivery; assert processing attempts exceed business commits.
8. Verify DLQ and idempotency using event IDs rather than raw message counts alone.
9. Assert metric labels contain zero event IDs or raw payloads.
10. For trace context assertions, use `TestObservationRegistry` or a test trace exporter instead of requiring an external backend.
11. Clean up queues, registries, and worker/containers afterward so leftover retries never pollute subsequent tests.

**Avoid flaky tests** caused by `Thread.sleep(1000)` followed by asserting Timer counts. Await observable conditions with timeouts and verify async meters/traces properly.

### 14.4. Reply / Request-Reply Listeners

Spring AMQP 4.2 also improves instrumentation for **reply messages** when Observation is enabled, creating a child producer Observation from the consumer Observation to propagate tracing context onto replies. Earlier releases may behave differently. If your system uses RPC/`replyTo`, test the full producer→consumer→reply chain on **your exact release** rather than assuming automatic reply spans everywhere.

## 15. Four Case Studies to Analyze

### 15.1. Case A — Good Listener p95 Yet Orders Arrive Late

```text
RabbitMQ publish rate:           100 messages/s
Listener invocations:             60 /s
Listener p95:                     80 ms
Queue messages_ready:            rising +40 messages/s
End-to-end order age p95:         25 seconds
```

**Diagnosis:** each listener invocation runs fast, yet **aggregate throughput falls behind input**. Likely causes are too few instances, low concurrency, or DB connection limits; check consumer count, prefetch, CPU/DB, and queue age. Never call consumers "healthy" just because p95 is low.

**Remediation:** scale conservatively, tune concurrency/prefetch, apply backpressure if needed, and verify queue age drops.

### 15.2. Case B — Ready=0 Yet Many Messages Remain Incomplete

```text
RabbitMQ Ready     = 0
RabbitMQ Unacked   = 600
Consumers          = 30
Prefetch           = 20
Listener p95       = 12 seconds
Database pool wait = high
```

**Diagnosis:** messages were dispatched to consumers and await ACK. 30 consumers × prefetch 20 allows up to 600 Unacked. The DB pool is bottlenecked—the backlog is not gone.

**Remediation:** inspect child spans/DB metrics and transaction locks, lower concurrent in-flight load if downstream cannot cope, and avoid blindly adding concurrency.

### 15.3. Case C — Listener Invocations Spike While Business Completions Stay Flat

```text
Listener invocations in 5m:          12,000
Unique events committed in 5m:          100
Broker redelivered messages:           high
DLQ growth:                               0
```

**Diagnosis:** likely a retry/requeue loop—for example, continuous `basicNack(requeue=true)` or infinite Spring error-handler requeues. Timer count **measures attempts**, not useful throughput.

**Remediation:** add bounded retries/backoff + DLX/DLQ, custom retry counters, and idempotency. Check logs/traces for the root exception.

### 15.4. Case D — "Listener Success" Panel Goes Blank After Upgrade

```text
Before enabling Observation:
  spring.rabbitmq.listener
  labels: listenerId, queue, result, exception

After enabling Observation:
  spring.rabbit.listener
  labels: messaging.destination.name, spring.rabbit.listener.id

Old dashboard:
  spring_rabbitmq_listener_seconds_count
=> Empty series, while the app is still processing messages.
```

**Diagnosis:** the dashboard still queries the **legacy metric name and tag schema**.

**Remediation:** inspect the live exporter, update queries/alerts, and use custom business outcome counters for success/failure. Never interpret an empty panel as lost messages.

## 16. Runbook When Metrics or Traces Are Missing

### 16.1. Check from Easiest to Deepest

1. **Separate functional failure from telemetry failure.** Does the queue have consumers and ACKs?
2. **Check Spring Boot/AMQP versions.** Is Observation supported, and is the AMQP 0-9-1 starter used?
3. **Identify listener type.** Simple, Direct, or Stream? Which bean does `@RabbitListener(containerFactory=...)` reference?
4. **Verify active properties.** `simple.observation-enabled`, `direct.observation-enabled`, or programmatic `setObservationEnabled(true)`?
5. **Verify Actuator registries.** Are `MeterRegistry`, `ObservationRegistry`, and the Prometheus registry present?
6. **Send one test message.** Meters may not register until the first invocation.
7. **Query `/actuator/metrics` and `/actuator/prometheus` directly.** Never start debugging from a Grafana panel.
8. **Distinguish metric names.** Legacy `spring.rabbitmq.listener` or Observation `spring.rabbit.listener`?
9. **Inspect actual labels.** Observation does not mirror legacy `result` or `exception` tags identically.
10. **If only tracing is missing:** check tracing bridge, exporter, propagation, sampling, and header preservation.
11. **If using batch listeners:** do not expect automatic per-message Observations.
12. **If queue backlog grows:** inspect Ready/Unacked/redelivery/consumer count, not just listener timers.
13. **If errors remain elusive:** add DB/HTTP child spans and custom outcome counters without tagging payloads/PII.
14. **If time series explode:** audit listener IDs, queue names, routing keys, and custom tags.
15. **Close out:** fix code/config/dashboards, add regression tests, and document the metric schema contract.

### 16.2. Common Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| `/actuator/prometheus` 404 | Missing Prometheus registry or endpoint not exposed | Add dependency and expose/secure endpoint properly |
| `/metrics` present, no listener meter | Zero traffic, Observation disabled, or wrong factory | Send test publish and verify config |
| Legacy meter present, Observation meter missing | `observationEnabled` not set on active factory | Enable on right Simple/Direct/Stream factory |
| Observation meter present, legacy meter gone | **Expected behavior** | Update dashboards |
| New metric exists, p95 query empty | Histograms disabled or wrong labels | Check `_bucket`/`le` |
| Producer span exists, consumer span missing | Receiver factory disabled, missing bridge, or sampled | Check both apps |
| Trace context lost after republish | Headers stripped or mismatched bridge propagators | Preserve/translate headers safely |
| Batch listener lacks per-message spans | Observation limitation on batch containers | Custom batch instrumentation |
| Listener fails yet timer shows success | Code swallowed exception | Add business counters and propagate/handle errors |
| Redelivery rising while success flat | Retry loop or poison message | Bounded NACK/requeue, DLQ, idempotency |
| Low listener rate off-hours | No incoming messages | Check Ready/input rate before alerting |
| Prometheus scrape size balloons | High-cardinality tags or overly broad histograms | Fix labels and trim histograms |
| RabbitMQ broker `/metrics` lacks queue labels | Scraping coarse aggregated endpoint | Use `/metrics/detailed` with families |
| Unacked high while Ready low | Prefetch/consumers holding deliveries | Inspect DB/CPU/listener duration |
| Actuator exposed publicly on Internet | Missing network/security controls | Lock down endpoint immediately |

## 17. Security, Performance, and Cost of Observability

### 17.1. Metric Tags Are Part of User Data Governance

Never place into metric labels:

- Order IDs, customer IDs, emails, phone numbers, addresses, or tenant IDs spanning millions of values;
- Full dynamic `routing_key` strings containing user/customer IDs;
- RabbitMQ credentials, tokens, or unapproved private key fingerprints;
- Message bodies, raw exception messages, SQL text, or HTTP authorization headers.

Even in traces, high-cardinality tags add cost and PII risk; retain only diagnostic fields under sampling, retention, and access controls. In logs, emit trace IDs and privacy-safe event IDs rather than dumping raw headers.

### 17.2. Managing Cardinality

For example, 12 listeners × 40 queues × 4 environments × 3 result labels = **5,760 series** before instance labels and histogram buckets. Making every `eventId` a label explodes series into millions, breaking scrapes and storage.

Solutions:

1. Use fixed, owned listener IDs and queue names;
2. Add only tags with pre-defined bounded value sets;
3. Strip `eventId`/`userId`/dynamic URLs from tags;
4. Restrict histograms to critical meters;
5. Monitor active time series, scrape bytes, scrape duration, and TSDB disk retention;
6. Test dashboards before and after every schema migration.

### 17.3. Restricting Endpoint Access

- Restrict `/actuator/metrics` and `/actuator/prometheus` to monitoring networks or authenticated RBAC.
- Isolate `rabbitmq_prometheus` port 15692 at the network layer.
- Never forward full raw AMQP headers to untrusted trace collectors.
- Send trace exports over HTTPS with credentials and valid CA verification.
- Guard dashboard query access and span/log access containing internal metadata.

## 18. Production Checklist

- [ ] Spring AMQP/Boot versions and AMQP protocol variant confirmed.
- [ ] Legacy Timer vs. Observation chosen, with a metric-schema migration plan if upgrading.
- [ ] `@RabbitListener` has stable `id`; queue names are managed.
- [ ] `observationEnabled` enabled on the **exact active factory** (Simple/Direct/Stream).
- [ ] `RabbitTemplate` Observation enabled when producer spans/metrics are needed.
- [ ] Valid Micrometer `MeterRegistry`, `ObservationRegistry`, and Actuator configured.
- [ ] Tracing bridge/exporter wired if using distributed traces, with controlled sampling.
- [ ] Default and custom low-cardinality labels exclude event IDs and PII.
- [ ] Business counters accurately separate success, failure, duplicate, retry, and DLQ.
- [ ] Histograms enabled only where p95/p99 is needed and within series budgets.
- [ ] Prometheus meter/label names verified directly against live endpoints.
- [ ] App metrics and RabbitMQ broker metrics scraped as **separate jobs**.
- [ ] Dashboards cover Ready, Unacked, consumer count, redeliveries, DLQ, and outbox.
- [ ] Alerts combine multiple signals and SLOs rather than firing on timer rate=0 alone.
- [ ] Listener duration distinguished from queue wait and end-to-end latency.
- [ ] Publisher confirm/return instrumentation built separately.
- [ ] Consumer ACK and idempotent DB commit tested for failure and recovery.
- [ ] Batch listeners instrumented explicitly without expecting per-message traces.
- [ ] Async executor/tracing propagation verified.
- [ ] Metrics/traces/logs endpoints enforce access controls and retention limits.
- [ ] Integration tests validate metrics/tracing across Boot/Spring AMQP upgrades.
- [ ] Runbook exists for rising queue backlog when listener metrics look normal.

## 19. Self-Check Questions

1. **What is the legacy listener Timer metric name?** — `spring.rabbitmq.listener`.
2. **What is the Observation Timer metric name?** — `spring.rabbit.listener`.
3. **Does enabling Observation still emit the legacy listener Timer alongside it by default?** — No; legacy container timers are disabled.
4. **Boot property for simple listener observation?** — `spring.rabbitmq.listener.simple.observation-enabled=true`.
5. **Boot property for direct listener observation?** — `spring.rabbitmq.listener.direct.observation-enabled=true`.
6. **Enabling publisher Observation?** — `spring.rabbitmq.template.observation-enabled=true`.
7. **Two default low-cardinality tags on listener Observation?** — `messaging.destination.name` and `spring.rabbit.listener.id`.
8. **Why set `@RabbitListener(id="...")`?** — Stabilizes labels and identifies the listener in metrics.
9. **Why keep `orderId` out of metric labels?** — High cardinality, cost, and potential data exposure.
10. **Does an invocation Timer measure queue wait time?** — Not by default.
11. **Does Timer count equal unique events?** — No; retries and redeliveries trigger multiple attempts.
12. **Can a listener catching an exception and returning be recorded as success?** — Yes, if instrumentation only sees normal method return.
13. **Why add a business outcome counter?** — Measures DB/business commit separately from listener execution.
14. **Does Observation send spans to a collector without an exporter?** — No.
15. **Can 10% trace sampling be used to count total events?** — No.
16. **Where must Observation be enabled for a producer→consumer trace?** — Producer template and receiver container, plus tracing bridge/propagation.
17. **Should baggage hold passwords or customer PII?** — No.
18. **Do Batch Listener Containers automatically create per-message Observations per docs?** — No.
19. **Does a stream listener use `spring.rabbit.listener`?** — No; it uses `spring.rabbit.stream.listener`.
20. **Are RabbitMQ Ready/Unacked counts fully available inside Actuator app metrics?** — No; a broker exporter is required.
21. **Does Ready=0 mean every message is finished?** — No; Unacked deliveries may remain.
22. **Is a sharp rise in redeliveries alongside listener count a good sign?** — Likely a retry loop.
23. **Which metric feature does PromQL p95 require?** — Histogram buckets and the `le` label.
24. **Does the `RabbitTemplate` timer measure publisher confirm latency?** — Not by default.
25. **With zero traffic, does a missing metric prove a broken config?** — No; generate test traffic first.
26. **Does a custom factory inherit every Boot property automatically?** — Not reliably; apply a Boot configurer or configure explicitly.
27. **When should you alert on an idle listener?** — When Ready>0 and processing≈0, not when the queue is empty.
28. **When legacy Prometheus queries return empty after enabling Observation, what should you check?** — New metric family and tag schema.
29. **Is an idempotent DB still needed with replicated quorum queues?** — Yes; ACK loss and retries still cause redeliveries.
30. **How many spans/invocations can an event redelivered multiple times produce?** — Potentially one per attempt, depending on sampling and batch config.

## 20. Conclusion

Observing Spring RabbitMQ listeners requires more than adding a Micrometer dependency. You must **pick the right instrumentation mode**:

- **Legacy Micrometer Timers**: meter `spring.rabbitmq.listener`, tags `listenerId`/`queue`/`result`/`exception`, suited for existing performance dashboards.
- **Micrometer Observation**: meter/span `spring.rabbit.listener`, default tags `messaging.destination.name` and `spring.rabbit.listener.id`, producing both metrics and distributed traces when registries/handlers are wired; pair with `RabbitTemplate` for trace context propagation.
- **RabbitMQ broker exporter**: measures queue Ready/Unacked, consumers, redeliveries, and alarms—never redundant with listener invocation latency.

A clean p95 metric does not prove events finish within SLA; a successful listener invocation does not prove the DB is free of duplicates; and a producer span does not prove the broker routed the message. Combine **Observation + custom business counters + broker metrics + publisher confirms/returns + consumer ACKs + outbox/idempotency**, and ground SLOs and alerts in verified evidence.

## References

- [Spring AMQP — Micrometer Integration](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer.html): legacy timers, names, and tags.
- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer-observation.html): enabling on templates and listeners, conventions, and batch limitations.
- [Spring AMQP — Observation Documentation](https://docs.spring.io/spring-amqp/reference/appendix/micrometer.html): meter/span names and default key-values.
- [Spring AMQP — Annotation-Driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): factories and `@RabbitListener`.
- [Spring AMQP — Rabbit Streams Support](https://docs.spring.io/spring-amqp/reference/stream.html): stream listener observation and offset semantics.
- [Spring Boot — AMQP Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): AMQP 0-9-1 starter, factory auto-configurer, and conventions.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): Observation flags and Actuator properties.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `MeterRegistry`, histograms, and Prometheus.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, context propagation, and sampling.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): `ObservationRegistry`, handlers, and conventions.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): counts, timings, and histograms/percentiles.
- [RabbitMQ — Monitoring with Prometheus](https://www.rabbitmq.com/docs/prometheus): broker `/metrics`, queue metrics, and detailed families.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirm/ack semantics.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): recoveries, duplicate deliveries, and application responsibilities.

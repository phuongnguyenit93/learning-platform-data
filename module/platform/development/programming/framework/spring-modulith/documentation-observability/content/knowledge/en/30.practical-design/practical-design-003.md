# Choosing Aggregate Metrics for Domain Events

In a modular Spring Boot application, **domain events** allow application modules to exchange information without calling directly into each other's implementation details. For example, the `orders` module publishes `OrderPlaced`, the `inventory` module reserves stock, and the `notifications` module sends a notice. When the system runs in production, the operational questions are not just "how many events were published?" but also "how many events were processed successfully, how long did they take, how many times were they retried, and how many are still pending?".

The lesson **Choosing Aggregate Metrics for Domain Events** belongs to the **Practical Design** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. The scope covers using Spring Modulith to verify application module boundaries, generate the module graph, and observe interactions across parts of a Spring Boot application using Actuator, event metrics, tracing, and context propagation. We design a business-aligned set of event metrics, choose low-cardinality aggregation dimensions, write examples with Micrometer, build dashboard queries, and verify the meaning of the numbers when listeners are asynchronous or retried.

> Package, event, metric, chart, and address names in this lesson are illustrative examples. Spring Modulith may provide its own event publication metrics and observability depending on version, dependencies, and registry. The example code creates **custom metrics with application-managed names** to explain the design; do not assume those names exist out of the box in every Spring Modulith version.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Describe the stages of a domain event and identify what to measure at each stage.
2. Distinguish **publish call** counts, durably recorded publications, **handling attempts**, successful executions, and unique completed business events.
3. Choose Counters, Timers, Gauges, histograms, and labels based on real monitoring needs.
4. Avoid metric cardinality explosion caused by attaching `orderId`, `eventId`, user IDs, or trace IDs as tags.
5. Create metrics that aggregate cleanly by `source_module`, `consumer_module`, `event_type`, and `outcome` without losing business meaning.
6. Write PromQL queries for throughput, attempt failure ratio, processing duration distribution, and backlog; avoid pitfalls under low traffic or missing samples.
7. Cross-check metrics against the module graph, Actuator, traces, and listener behavior to confirm the dashboard accurately reflects the system.

## 2. Running Business Model

Suppose the `com.example.shop` application has the following application modules:

```text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderPlaced.java                # public domain event
│   ├── OrderOperations.java            # public API
│   └── internal/
│       └── OrderService.java
├── inventory/
│   ├── InventoryOperations.java
│   └── internal/
│       └── InventoryReservationListener.java
├── notifications/
│   └── internal/
│       └── OrderNotificationListener.java
└── observability/
    ├── DomainEventMetrics.java         # shared observability API
    └── internal/
        └── ...                         # additional implementation if any
```

When an order is placed, `orders` publishes `OrderPlaced`. There are two independent listeners: `inventory` reserves stock and `notifications` sends an email. Later, the application might add `PaymentCaptured` or `ShipmentDispatched`.

```mermaid
flowchart LR
    O["orders<br/>publish OrderPlaced"] --> P["ApplicationEventPublisher"]
    P --> I["inventory<br/>reserve stock"]
    P --> N["notifications<br/>send notice"]
    P -. "publication metrics" .-> M["Micrometer<br/>metrics registry"]
    I -. "attempt/outcome/duration" .-> M
    N -. "attempt/outcome/duration" .-> M
    M --> B["Metrics backend<br/>Prometheus / OTLP"]
    B --> D["Dashboards and alerts"]
```

**Design question:** if a single `OrderPlaced` event is dispatched to two listeners, `inventory` succeeds on its first attempt, while `notifications` fails once and then succeeds on retry, what must the system report?

- **One publish call** from `orders`.
- **Two distinct consumers** expected to handle the event.
- **Three handling attempts** if `notifications` tried twice and `inventory` tried once.
- **Two successful per-consumer executions** once both finish.
- **One failed attempt** in `notifications`, even though the business outcome ultimately succeeded.

A single counter cannot answer all five questions at once. Metrics must be defined in terms of **counting unit**, **observation point**, and **aggregation dimensions**.

## 3. What States Does a Domain Event Pass Through?

An event flow can pass through the following stages:

```mermaid
flowchart TD
    A["Business logic creates event"] --> B["Call publishEvent"]
    B --> C{"Configured<br/>publication mechanism"}
    C --> D["In-process dispatch"]
    C --> E["Persist publication for replay<br/>if using Event Publication Registry"]
    D --> F["Listener receives an attempt"]
    E --> F
    F --> G{"Succeeded?"}
    G -- "Yes" --> H["Consumer completes"]
    G -- "No" --> I["Record failure / retry or manual handling"]
    I --> F
```

Not every Spring Modulith application enables a durable publication registry; for example, synchronous flows using only standard Spring Application Events will not have "outstanding publications" data. When using the **Spring Modulith Event Publication Registry**, you must install and configure a compatible persistence mechanism; this capability is distinct from publishing to an external broker such as Kafka or RabbitMQ.

Comparison table of **counting units**:

| Milestone | Unit to Count | Exact Meaning |
|---|---|---|
| Publisher call succeeds at the API | *publish call* | The publish method returned without throwing an exception; does not implicitly prove the transaction committed |
| Publication persisted durably | *durable publication* | A publication record exists in the chosen persistence store |
| A listener is invoked | *handling attempt* | One execution of the handler, including retries |
| Handler finishes without error | *successful attempt* | One successful execution, possibly a retry |
| Handler throws an error | *failed attempt* | One failed execution, not necessarily the final outcome of the event |
| Publication completes per consumer | *completed publication* | According to the verified registry/handler state |
| Publication not yet completed | *outstanding publication* | Work not yet marked completed at the moment of measurement |
| Unique business event processed | *unique business event* | Counted only once per event/consumer via idempotency or business state |

**Core insight:** **the success of an attempt does not necessarily equal one unique business event completed**. With retries, crashes, or redelivery, the same event can be processed multiple times. If a dashboard shows "number of orders processed," pull it from business state or reliable deduplication logic, not by summing raw listener callbacks.

## 4. Select Aggregate Metric Groups by Operational Question

A small set of metrics with clear semantics is far more effective than dozens of meters with ambiguous units.

| Question | Proposed Logical Metric | Type | Appropriate Aggregation Dimensions |
|---|---|---|---|
| How often does the app call the publisher? | `business.domain.events.publish.calls` | Counter | `source_module`, `event_type` |
| How many times do listeners attempt processing and with what result? | `business.domain.events.handler.attempts` | Counter | `consumer_module`, `event_type`, `outcome` |
| How long does each handler attempt take? | `business.domain.events.handler.duration` | Timer | `consumer_module`, `event_type`, optionally `outcome` |
| How many publications are still incomplete? | `business.domain.events.outstanding` | Gauge | `consumer_module`, `event_type` if the data source supports it |
| How long has the oldest publication been waiting? | `business.domain.events.oldest.age` | Gauge (duration) | Module/consumer or whole application |
| How many business events actually completed? | Business metric from state source | Counter or query over business data | Per data contract; must be deduplicated |

These are **illustrative custom metric names**. If your project already uses metrics emitted by Spring Modulith, inspect their actual names, meanings, and labels before creating a meter with overlapping semantics. Having two differently named counters both counting a single publish call easily causes dashboards to double-count.

### 4.1. Minimal Metrics to Start With

For an application without deep analytics needs yet, you can start with:

1. `handler.attempts` by `outcome` to track error rates and retry frequency.
2. `handler.duration` to track processing time and per-attempt latency.
3. `outstanding` or another pending-work indicator backed by a reliable data source if using durable event handling.
4. `publish.calls` if you need to measure emission volume or detect interruptions in the event stream.

Without a publication registry, **do not fabricate an `outstanding` gauge using fake data or `published - successes`**: multiple consumers per event, retries, and separate transactions make that subtraction wrong. Instead, explicitly note "publication backlog measurement not supported" and design the backing data source first.

### 4.2. Distinguish Counter, Timer, and Gauge

A **Counter** only increases monotonically over time. It is suited for computing rates/increases of publish calls, handler attempts, or errors. Restarts can reset counter values; in Prometheus, `rate()` and `increase()` handle counter resets better than manually subtracting two data points.

A **Timer** measures the duration distribution of an operation. Micrometer typically records count and total time; histograms can be enabled if P95/P99 is needed. A Timer does not report how many publications are currently pending.

A **Gauge** reflects state at a point in time, such as the number of incomplete publications or the age of the oldest record. A Gauge must be backed by a real state source and may be absent if that source is unavailable; do not interpret `0` in all cases as a healthy system.

A **Long-task timer** can help for long-running tasks, but requires a clearly designed start/stop lifecycle. It does not automatically replace a gauge of queued publications in a registry.

## 5. Define the Metric Contract Before Writing Code

Each metric should have a brief observability contract (*metric contract*):

| Property | Example for Handler Attempts |
|---|---|
| Logical name | `business.domain.events.handler.attempts` |
| Type | Monotonic Counter |
| Increment point | After a single handler execution returns or throws an error |
| Unit | Handling attempts |
| Tags | `consumer_module`, `event_type`, `outcome` |
| Allowed `outcome` values | Only `success` or `failure`; standardized vocabulary |
| Excluded | Event ID, order ID, exception message, request ID |
| Calculation style | `rate()` / `increase()`, failure ratio over attempts |
| Limitation | May count the same event multiple times on retry |
| Owner | Observability team and consumer module team |
| Verification | Integration test covering one success and one failure case |

The contract must clarify **what action corresponds to an increment of one unit**. A metric named `events.successful` without stating whether it means "one callback finished" or "one unique business event completed" is ambiguous. Clearer metric names and descriptions reduce misinterpretation on dashboards.

Time units must also be stated; for example, Micrometer Timers are typically exposed by Prometheus backends in seconds. Never title a panel "milliseconds" and plot a seconds series without conversion.

## 6. Choosing Labels: Useful Dimensions and Cardinality

The most valuable dimensions for domain events are typically:

| Tag | Example | Reason to Use |
|---|---|---|
| `source_module` | `orders` | Identifies the module publishing the event |
| `consumer_module` | `inventory` | Identifies the module handling the event |
| `event_type` | `order_placed` | Distinguishes bounded event types |
| `outcome` | `success` / `failure` | Computes failure ratio over attempts |
| `application` or `service` | `shop-api` | Distinguishes apps/processes sharing a backend |
| `environment` | `prod` | Separates environments when labels are standardized in the pipeline |

Not every metric needs all of these tags. The publisher does not need `consumer_module` because one event can have multiple consumers; a handler attempt should include `consumer_module` but does not automatically know the exact source module if multiple modules can emit the same event type.

**Never use high-cardinality tags** in metrics:

- `eventId`, `orderId`, `customerId`, `userId`, `traceId`, `spanId`.
- URLs containing specific IDs, emails, phone numbers, exception messages, or stack traces.
- Dynamic values copied directly from payloads without an allowlist.

To look up a specific event, use access-controlled logs or traces with an appropriate **correlation ID**. Aggregate metrics answer trend questions; they are not a per-transaction history store.

### 6.1. Estimating Cardinality

Suppose there are 4 consumer modules, 8 event types, and 2 outcomes. That tag combination alone yields at most:

\[
4 \times 8 \times 2 = 64
\]

series for a single metric if every combination occurs. Adding 3 environments and 10 instances raises the upper bound to:

\[
64 \times 3 \times 10 = 1\,920
\]

Adding `orderId` with millions of values can push series counts past storage limits. Also review tags added by targets/exporters such as `job`, `instance`, `pod`, and `region`; inspecting only tags declared in code is not enough.

**Rule:** keep tag value sets fixed or tightly bounded, publish naming standards for modules/events/outcomes, and maintain a series budget. Avoid turning errors into an `exceptionMessage` tag; use outcome `failure` and keep detailed causes in logs/traces.

### 6.2. Consistent Event Type Naming

You can normalize event types into a bounded vocabulary such as `order_placed`, `payment_captured`, `shipment_dispatched`. Avoid using `event.getClass().getName()` directly as a tag across environments if refactoring frequently renames classes or packages. If class names are still used, define a metric schema migration plan for refactors.

Example:

```java
package com.example.shop.observability;

public enum EventKind {
    ORDER_PLACED("order_placed"),
    PAYMENT_CAPTURED("payment_captured");

    private final String metricName;

    EventKind(String metricName) {
        this.metricName = metricName;
    }

    public String metricName() {
        return metricName;
    }
}
```

An enum managing the tag set helps control cardinality, though it does not replace contract reviews when introducing new event types.

## 7. Implementing a Metric Wrapper with Micrometer

We use Micrometer to build **custom metrics** that can be measured independently of meters automatically emitted by Spring Modulith. The following Java examples belong in a Spring Boot application with a compatible Micrometer dependency.

### 7.1. API for Recording Publish Calls and Handler Attempts

```java
package com.example.shop.observability;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class DomainEventMetrics {

    private final MeterRegistry registry;

    public DomainEventMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    /**
     * Counts publishEvent calls that returned without error.
     * Does NOT guarantee the transaction has committed.
     */
    public void publishCall(String sourceModule, EventKind kind) {
        Counter.builder("business.domain.events.publish.calls")
                .description("Completed calls to the event publisher API")
                .tag("source_module", sourceModule)
                .tag("event_type", kind.metricName())
                .register(registry)
                .increment();
    }

    /**
     * Measures exactly one handling attempt. If the handler fails,
     * rethrows the exception so retry/registry mechanisms can handle it.
     */
    public void observeHandling(
            String consumerModule,
            EventKind kind,
            Runnable handler) {

        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            handler.run();
        } catch (RuntimeException | Error ex) {
            outcome = "failure";
            throw ex;
        } finally {
            Counter.builder("business.domain.events.handler.attempts")
                    .description("Handling attempts by outcome")
                    .tag("consumer_module", consumerModule)
                    .tag("event_type", kind.metricName())
                    .tag("outcome", outcome)
                    .register(registry)
                    .increment();

            sample.stop(
                    Timer.builder("business.domain.events.handler.duration")
                            .description("Duration of one handling attempt")
                            .tag("consumer_module", consumerModule)
                            .tag("event_type", kind.metricName())
                            .tag("outcome", outcome)
                            .register(registry)
            );
        }
    }
}
```

**Meaning:** each call to `observeHandling(…)` records exactly one attempt count and duration. If `handler.run()` fails, the exception still propagates outward so transaction/retry mechanisms receive the failure. On retry, attempt counts increase with each listener execution—this is the intended behavior of the metric.

The example intentionally **does not** attach event IDs to tags. In a real application, avoid instrumenting the same handler at multiple layers or summing custom counters together with Spring Modulith's automatic counters as if they were one metric. Designate a single owner responsible for standardizing metric names and semantics.

### 7.2. Using It in the Publishing Module

Place the event type in the `orders` API so other modules are permitted to reference it:

```java
// File: com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(UUID orderId, Instant occurredAt) {}
```

Event-publishing service:

```java
// File: com/example/shop/orders/internal/OrderService.java
package com.example.shop.orders.internal;

import com.example.shop.observability.DomainEventMetrics;
import com.example.shop.observability.EventKind;
import com.example.shop.orders.OrderPlaced;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final ApplicationEventPublisher publisher;
    private final DomainEventMetrics metrics;

    public OrderService(
            ApplicationEventPublisher publisher,
            DomainEventMetrics metrics) {
        this.publisher = publisher;
        this.metrics = metrics;
    }

    @Transactional
    public UUID placeOrder() {
        UUID id = UUID.randomUUID();
        // Illustrative: real code must validate and persist the order.
        publisher.publishEvent(new OrderPlaced(id, Instant.now()));
        metrics.publishCall("orders", EventKind.ORDER_PLACED);
        return id;
    }
}
```

**Measurement boundary:** when `publishEvent(…)` returns, the counter increments; the transaction enclosing `placeOrder()` can still roll back afterward. Therefore, the metric is named **publish calls**, not "committed events" or "successfully delivered events."

If you need to count committed events or durably stored publications, derive the data from **transaction completion boundaries or a publication repository** with verified semantics. Guessing when to increment a counter does not make an in-memory registry atomic with a database transaction.

### 7.3. Using It in a Consumer Module

Example listener in the `notifications` module:

```java
// File: com/example/shop/notifications/internal/OrderNotificationListener.java
package com.example.shop.notifications.internal;

import com.example.shop.observability.DomainEventMetrics;
import com.example.shop.observability.EventKind;
import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    private final DomainEventMetrics metrics;
    private final NotificationService notificationService;

    OrderNotificationListener(
            DomainEventMetrics metrics,
            NotificationService notificationService) {
        this.metrics = metrics;
        this.notificationService = notificationService;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        metrics.observeHandling(
                "notifications",
                EventKind.ORDER_PLACED,
                () -> notificationService.sendForOrder(event.orderId())
        );
    }
}
```

`NotificationService` is an illustrative application service implemented by the developer. Spring Modulith's `@ApplicationModuleListener` annotation targets transactional event listeners, typically executed asynchronously depending on framework configuration; verify dependencies, dispatch behavior, and transactions in your exact version. When enabling the **Event Publication Registry**, persistence and publication resubmission require supporting registry integration; the annotation alone does not configure storage/recovery.

**One successful execution** in the example only means `notificationService.sendForOrder(…)` returned without throwing an exception. If the service sends mail via an external API, decide explicitly whether "success" means **request accepted**, **handed off to provider**, or **delivered to recipient**. A metric cannot infer third-party final outcomes on its own.

### 7.4. Is Putting the Metric Wrapper in Its Own Module Appropriate?

In the example, `DomainEventMetrics` sits in the base package `com.example.shop.observability` and is called by other modules through its public API. Run `ApplicationModules.verify()` to confirm all dependencies are valid.

If your organization prefers not to have a shared observability application module, each module can use Micrometer directly while standardizing metrics via a library or shared conventions. Either way, avoid creating a cyclic dependency `orders → observability → orders`: the instrumentation layer should know **event/module names**, not depend on the business logic of event-publishing modules.

## 8. Verify Module Boundaries and Documentation with Spring Modulith

Per-module metrics are only meaningful if module names and boundaries stay consistent across code, configuration, and runtime. Verify in tests:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void checkBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Use `Documenter` to generate the module graph and canvases:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class DocumentationTests {

    @Test
    void generateModulesDocumentation() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.verify();

        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeIndividualModulesAsPlantUml()
                .writeModuleCanvases();
    }
}
```

After generating the documentation, check which event types `orders` publishes, which APIs `notifications`/`inventory` depend on, and which modules own which listeners. The module graph is a **static dependency graph**, not a map of events processed per minute. An event declared in code that is never emitted at runtime will naturally have zero throughput.

At runtime, Spring Modulith Actuator can expose `/actuator/modulith` when the corresponding dependency and exposure config are present. This endpoint helps cross-check module names/base packages against metric conventions, though it does **not** confirm how many events were handled:

```bash
# Only from an authorized environment:
curl --fail --silent http://127.0.0.1:8080/actuator/modulith
```

If module identifiers or event names change during refactoring, update the **metric contract, dashboard variables, and alert selectors** together. Avoid silent tag renames that mix pre-upgrade and post-upgrade data.

## 9. Spring Modulith's Built-In Metrics: Use or Build New?

Spring Modulith provides observability features for module interactions and event publications, typically built on Micrometer. Depending on version and active libraries, you may see event publication meters with logical names like `module.events.published` or variants containing module/event-type details.

**Selection workflow:**

1. Inspect active observability dependencies and the exact metric names registered in `MeterRegistry`.
2. Check how your framework version defines a "publication": publisher call, listener invocation, or publication registry; read the docs for your **exact version**.
3. Inspect available tags (module identifier, event type, outcome if supported), aggregation capabilities, and cardinality limits.
4. If a built-in metric already answers the question accurately, prefer using it and build dashboards on the verified contract.
5. If business signals are missing—such as "failed notification attempts" or "oldest unfinished publication"—add custom metrics **only for the missing piece**, using unambiguous names.

Metric names exported by Micrometer to Prometheus may be normalized from dots to underscores and given meter-type suffixes. Do not hardcode what `business.domain.events.handler.attempts` exports as without inspecting actual scrape/backend output. Queries in later sections use names **assumed to be verified** in a sample Prometheus pipeline.

## 10. Configure Metric Export and Inspection

A Spring Boot application can use Spring Boot Actuator and the Prometheus registry to expose metrics over HTTP with a lab configuration:

```yaml
spring:
  application:
    name: shop-api

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus,modulith
```

Exposure settings alone do not install Actuator, the Prometheus registry, or Spring Modulith Actuator. Include the matching Spring Boot/Spring Modulith dependencies in your project. The `modulith` and `prometheus` endpoints are only available when their underlying modules are present and permitted for exposure.

Inspect available meters:

```bash
curl --fail --silent http://127.0.0.1:8080/actuator/metrics

# After triggering a business action that emits metrics:
curl --fail --silent http://127.0.0.1:8080/actuator/prometheus
```

Production environments must enforce authentication, network access controls, and endpoint permissions; the `127.0.0.1` example is intended for authorized local/container verification. When using OTLP/collector pipelines, the transport differs from Prometheus scraping, but **metric and label semantics must remain consistent** in the target backend.

### 10.1. Prometheus Representation Names

Suppose the backend confirms the following example metric names and labels:

```text
business_domain_events_publish_calls_total{
  application="shop-api",
  source_module="orders",
  event_type="order_placed"
}

business_domain_events_handler_attempts_total{
  application="shop-api",
  consumer_module="notifications",
  event_type="order_placed",
  outcome="failure"
}

business_domain_events_handler_duration_seconds_count{...}
business_domain_events_handler_duration_seconds_sum{...}
```

These illustrate how Prometheus typically names Micrometer Counters/Timers. Exact names and labels must be verified against actual output; for instance, an `application` label **does not appear automatically** unless added via registry common tags, exporter, or pipeline configuration.

For Timers with histograms enabled, the backend can also include `business_domain_events_handler_duration_seconds_bucket` series. Without histograms enabled, you cannot compute reliable P95 values from nonexistent buckets.

## 11. Design PromQL Queries from the Metric Contract

The queries below **assume** the Prometheus backend uses the metric names from Section 10. Do not apply them verbatim if your backend uses a different schema.

### 11.1. Publish-Call Throughput by Source Module

```promql
sum by (source_module, event_type) (
  rate(business_domain_events_publish_calls_total[5m])
)
```

The unit is **publish calls per second**. It does not prove those events committed, reached every consumer, or processed successfully.

To estimate total publish calls over one hour:

```promql
sum by (source_module, event_type) (
  increase(business_domain_events_publish_calls_total[1h])
)
```

Under sparse traffic, `increase()` estimates from samples within the range rather than providing an exact audit count; it can return fractional values due to interpolation/extrapolation. For exact transaction-level event reconciliation, query the appropriate business data source or registry.

### 11.2. Handling Attempts by Outcome

```promql
sum by (consumer_module, event_type, outcome) (
  rate(business_domain_events_handler_attempts_total[5m])
)
```

A stacked chart splitting `outcome="success"` and `outcome="failure"` reveals failure levels per attempt. If an event is retried, both series can increment for the same event.

### 11.3. Failure Ratio per Handling Attempt

```promql
100 *
sum by (consumer_module, event_type) (
  rate(business_domain_events_handler_attempts_total{
    outcome="failure"
  }[5m])
)
/
on (consumer_module, event_type)
sum by (consumer_module, event_type) (
  rate(business_domain_events_handler_attempts_total[5m])
)
```

This is the **failure-attempt ratio**, not the "permanently failed orders" rate. With retries, an event that ultimately succeeds still contributed a failed attempt. When samples are sparse or traffic is zero, the denominator may be 0 or absent, yielding empty or undefined results; dashboards should display **No traffic / Insufficient data** rather than turning it into an absolute 0% failure or 100% success indicator.

When charting, display percentages and compute the ratio only when attempt volume is sufficient to avoid false alarms.

### 11.4. Average Handling Duration by Consumer

With a Timer exporting count and sum:

```promql
sum by (consumer_module, event_type) (
  rate(business_domain_events_handler_duration_seconds_sum[5m])
)
/
on (consumer_module, event_type)
sum by (consumer_module, event_type) (
  rate(business_domain_events_handler_duration_seconds_count[5m])
)
```

The unit is **seconds per attempt**. Do not confuse this with the duration **from when the event was published until all consumers finished**. Measuring end-to-end latency requires appropriate timestamps/event lifecycle tracking, such as via a verified registry or business state, especially when queues or retries exist.

### 11.5. P95 Attempt Duration

Use only after enabling and verifying histogram buckets:

```promql
histogram_quantile(
  0.95,
  sum by (le, consumer_module, event_type) (
    rate(business_domain_events_handler_duration_seconds_bucket[5m])
  )
)
```

If buckets are missing or the backend does not support the required histogram type, rely on average latency and count; never assume every Timer automatically exposes P95. To compute aggregated P95 across multiple instances, you need **histograms with consistent bucket boundaries**. Never sum or average pre-computed per-instance percentiles.

### 11.6. Backlog and Age of Outstanding Records

If the system exposes gauges populated from a publication registry/repository with agreed names:

```promql
sum by (consumer_module) (
  business_domain_events_outstanding
)
```

The unit is **incomplete publications at measurement time**. If one publication targets multiple consumers, the system may store multiple records; this sum counts per-consumer work items, not unique domain events.

To inspect the oldest waiting event (assuming the gauge is in seconds):

```promql
max by (consumer_module) (
  business_domain_events_oldest_age_seconds
)
```

Do not infer backlog using `publish_calls - success_attempts`, because the two counters have different units. For real backlog visibility, measure incomplete state directly from the registry, broker, or queue. Exact configuration and APIs depend on the persistence or event infrastructure used.

## 12. Histograms, SLAs, and Alerting

### 12.1. Measure Latency According to the Right Definition

There are at least three distinct latency types:

| Latency Metric | Start | End | Decision Supported |
|---|---|---|---|
| Handler execution | When attempt begins | When attempt returns/throws | Whether the handler itself is fast or slow |
| Publication-to-first-attempt | When event is ready for processing | When consumer begins | Whether queueing/dispatch delay exists |
| Publication-to-completion | When valid publication is created | When consumer actually finishes | Whether end-to-end SLA is met |

Handler duration can be very low while an event sits queued for 20 minutes before running, leaving customers waiting. Looking only at handler P95 duration misses backlog and queueing delays.

If measuring end-to-end latency from `Instant occurredAt` in the payload, clocks across processes and event-creation timing must be aligned; clarify whether the timestamp marks "when the business action occurred," "commit time," or "dispatch time." Depending on the system, those instants can differ significantly.

### 12.2. When to Enable Histograms?

Enable histograms when you need P95/P99 analysis or bucket-based SLOs and your backend can absorb the extra series count. Do not turn on histograms across every label combination by default: bucket counts multiply across label combinations and can sharply inflate storage costs.

In Micrometer code, you can configure a histogram on the attempt Timer:

```java
Timer.builder("business.domain.events.handler.duration")
    .tag("consumer_module", consumerModule)
    .tag("event_type", kind.metricName())
    .tag("outcome", outcome)
    .publishPercentileHistogram()
    .register(registry);
```

This is a condensed snippet showing meter configuration; in a real project, keep it consistent with `Timer.Sample.stop(…)` and inspect the exported histogram format. If you have many consumers/event types, benchmark cardinality cost before rolling histograms out broadly.

### 12.3. Alerting on Business Impact

An example alert set:

- **Sustained high attempt failures** with sufficient traffic: investigate the consumer, external dependencies, or payload errors.
- **Growing backlog or oldest pending age** over multiple intervals: risk of missing event completion SLAs.
- **Zero events during periods when traffic is expected**: the publisher may have stalled or telemetry may be lost; cross-check against request/order signals.
- **Handler P95 duration exceeds threshold** with sufficient samples: check database, network, thread pools, or downstream services.
- **Missing telemetry signal**: request/transaction activity exists, yet metric instruments are not being exported, scrape targets are down, or the collector is failing.

Do not set a single global threshold for all event types. `OrderPlaced` processed near real time has a different SLA than `MonthlyInvoiceGenerated` running on a schedule. Thresholds and evaluation windows must reflect each flow's business behavior, frequency, and volume.

## 13. How Do Metrics and Tracing Complement Each Other?

**Metrics answer "how many, how fast or slow, and at what error rate?"; tracing answers "which steps did a specific request or publication go through?"** Both are essential when validating a modular architecture in production.

```mermaid
sequenceDiagram
    participant U as HTTP Client
    participant O as orders
    participant R as Event Registry/Dispatcher
    participant N as notifications
    participant B as Metrics/Trace Backend
    U->>O: placeOrder()
    O->>R: publish OrderPlaced
    O-->>B: publish-call counter
    R->>N: listener attempt #1
    N-->>B: failure attempt + duration
    R->>N: listener retry #2
    N-->>B: success attempt + duration
    N-->>B: span / correlation info
```

When a dashboard shows rising error rates, use traces and logs to pinpoint which consumer, dependency, or retry is failing. Conversely, a single trace cannot show whole-system health when sampling is low.

### 13.1. Context Propagation for Asynchronous Events

If a listener switches to another thread, trace context may break unless the executor uses a compatible propagation mechanism. Spring Framework provides `ContextPropagatingTaskDecorator` in supported versions, for example:

```java
package com.example.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class AsyncExecutionConfiguration {

    @Bean("moduleEventsExecutor")
    ThreadPoolTaskExecutor moduleEventsExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.setThreadNamePrefix("module-event-");
        executor.initialize();
        return executor;
    }
}
```

The snippet above **only declares the executor**. Ensure the listener/dispatcher actually uses this executor, and that Micrometer Context Propagation/Tracing and the required exporter are present. For Spring Modulith event publication/replay or external out-of-process brokers, verify context propagation across each hop; a `TaskDecorator` inside one JVM cannot carry trace context across an external broker on its own.

Counter metrics must not carry trace IDs as labels. You can place correlation IDs in logs/traces under security policies while keeping metric labels bounded. If using exemplars to link metrics to traces, exemplar support must be provided by your registry/backend; never invent a `traceId` tag to fake exemplars.

### 13.2. Using Actuator to Separate Metric Bugs from Module Bugs

- `/actuator/modulith`: verify the currently discovered module model.
- `/actuator/metrics`: inspect registered meter names and local values.
- `/actuator/prometheus`: verify scraped metric output when using the Prometheus registry.
- Backend metrics query: confirm scraping/export delivered data to storage.
- Trace backend: verify spans, module attributes, and context propagation.

If a module appears in Actuator but has no event metrics, ask whether events were actually published and whether instrumentation is enabled. If metrics appear in the JVM but are missing on dashboards, check export, data source, labels, and time range before modifying the module graph.

## 14. Testing Metrics with Known Outcomes

A unit test for the wrapper can use Micrometer's `SimpleMeterRegistry` to verify attempt semantics:

```java
package com.example.shop.observability;

import static org.assertj.core.api.Assertions.assertThat;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class DomainEventMetricsTests {

    @Test
    void countsSuccessAndFailureAttemptsSeparately() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            DomainEventMetrics metrics = new DomainEventMetrics(registry);

            metrics.observeHandling(
                    "notifications", EventKind.ORDER_PLACED, () -> {});

            try {
                metrics.observeHandling(
                        "notifications", EventKind.ORDER_PLACED,
                        () -> { throw new IllegalStateException("failed"); });
            } catch (IllegalStateException expected) {
                // A failed attempt must still be recorded.
            }

            double success = registry
                    .get("business.domain.events.handler.attempts")
                    .tags(
                        "consumer_module", "notifications",
                        "event_type", "order_placed",
                        "outcome", "success")
                    .counter().count();

            double failure = registry
                    .get("business.domain.events.handler.attempts")
                    .tags(
                        "consumer_module", "notifications",
                        "event_type", "order_placed",
                        "outcome", "failure")
                    .counter().count();

            assertThat(success).isEqualTo(1.0);
            assertThat(failure).isEqualTo(1.0);
        }
    }
}
```

This test verifies the custom counter's Java semantics. It **does not replace** integration tests for Spring Modulith event listeners, transaction boundaries, or the metrics export pipeline. In a real deployment, test at least one successful event flow and one failure/retry flow, then inspect the meters after execution.

### 14.1. Recommended Integration Test Suite

| Test | Expected Result | What It Does Not Yet Prove |
|---|---|---|
| Publish one event, one consumer succeeds | Publish calls +1, success attempts +1 | That the transaction committed if only measuring the call |
| Consumer throws exception | Failure attempts +1, exception still propagates | That the publication permanently failed |
| Retry once then succeed | Failure attempts +1, success attempts +1 | That the business event took effect only once if idempotency is absent |
| Two consumers for one event | Each consumer has its own attempt metrics | That total attempts equal unique event count |
| Listener runs async | Spans/correlation follow configured tracing setup | That a counter creates trace context links |
| Incomplete publication | Backlog gauge reflects registry state | That recovery works if recovery wasn't tested |
| Scrape/export | Backend contains defined metric names and labels | That dashboards automatically query them correctly |
| Dashboard | Panels render with right data source/time range/labels | That all business events succeeded |

If integration tests involve the Event Publication Registry, configure test-appropriate persistence and assert publication status **through real APIs/repositories**. Do not hardcode table names or field names guessed from another version.

## 15. Worked Case: One Event, Multiple Listeners, and Retries

Consider a 15-minute window:

- `orders` calls publish `OrderPlaced` **100 times**.
- `inventory` processes 100 attempts and all succeed.
- `notifications` receives 100 events: 90 succeed on the first attempt, 10 fail on the first attempt; later, 8 of those 10 succeed on retry, and 2 remain pending.
- Assume each retry is recorded as a new handling attempt and no other events are re-emitted.

From these assumptions, we get:

| Metric | inventory | notifications |
|---|---:|---:|
| Handler attempts | 100 | 108 |
| Success attempts | 100 | 98 |
| Failure attempts | 0 | 10 |
| Failure-attempt ratio | 0% | ~9.26% |
| Incomplete publications per consumer (assuming registry) | 0 | 2 |

Calculation for `notifications`: 90 successful first attempts + 10 failed first attempts + 8 successful retries = **108 attempts**. Success attempts = 90 + 8 = **98**. Failure ratio = 10 / 108 ≈ **9.26%**.

Also note:

- Publish calls total **100**, not 208 or 108.
- Total attempts across both consumers is **208**, exceeding the event count.
- `notifications` has **98 successfully handled events** under this simple retry/idempotency assumption, but summing success attempts does not always equal unique business events. If an event is re-processed successfully a second time, attempt metrics count it again.
- The 2 remaining pending publications cannot be accurately derived by subtracting publish calls/attempts in general. The table lists pending counts only because the scenario assumes a per-consumer registry.

**Choose sensible dashboard panels:** attempt and outcome charts to assess processing quality; backlog/oldest-pending panels to see remaining work; duration charts to track handler performance. If management asks "how many orders were delivered," read delivery state rather than an attempt counter.

## 16. Pragmatic Dashboard Design

A domain event dashboard can be organized into zones while maintaining **consistent filtering** by application, environment, module, and event type if the backend carries those labels.

| Dashboard Zone | Signals | Question Supported |
|---|---|---|
| Overview | Publish-call throughput, handling-attempt throughput | Is there event traffic and are consumers running? |
| Processing quality | Failure-attempt ratio by consumer and event type | Which consumer is failing most, and are errors rising? |
| Performance | Handler duration P50/P95 (if histogram enabled), throughput | Where is latency occurring, and is it load-driven or handler-driven? |
| Backlog | Outstanding publications, oldest pending age (if backed by source) | Are events stuck or risking SLA breaches? |
| Investigation | Links to traces/logs filtered by consumer/module | Why did a group of attempts fail? |
| Telemetry health | Scrape/OTLP exporter/collector errors, series count | Are we losing visibility rather than business traffic? |

### 16.1. Checking "No Data" and Low Traffic

An empty panel can have several causes:

1. No events were published in the selected time window.
2. A newly created counter has too few samples for `rate()` to compute.
3. The exported metric name differs from the Micrometer logical name.
4. The selector filters `module="orders"` while the backend uses `source_module="orders"`.
5. Wrong data source, tenant, or environment.
6. The collector/registry is not exporting that signal.
7. A histogram query references `_bucket`, but histograms are not enabled.

Therefore, when a panel is empty, start with a **raw query without optional label selectors** in the right backend, verify the time range and actual labels, then add filters incrementally. Never assume "No data" means every business flow succeeded with zero pending events.

### 16.2. Versioning Names and Labels

When renaming module packages, event names, framework versions, or exporters, compare:

- Module IDs in `ApplicationModules`/Actuator and the module graph.
- Logical metric names in `MeterRegistry`.
- Exported metric names/labels in the backend.
- Queries, dashboard variables, and alerts referencing those names.
- Contracts for units, outcomes, and event types.

If a metric schema must change, choose a migration strategy: let panels accept both schemas during a transition window, or version the metric name and roll out updated dashboards deliberately. Avoid silent renames that break historical continuity unnoticed.

## 17. Event Semantics, Transactions, and Metric Accuracy

### 17.1. Transaction Commit

In `OrderService`, publishing occurs inside `@Transactional`. A Spring transaction may commit after the method returns. If a counter increments before commit and the transaction rolls back, the metric still increments. This is not necessarily a bug if the metric is named "publish calls"; it becomes a bug when a dashboard interprets it as "orders successfully saved."

For a strict post-commit metric, design around transaction-completion hooks or read from committed state. There is no mechanism that makes an in-memory Micrometer counter atomic with a database transaction.

### 17.2. Retries, Idempotency, and Lost Events

During retries, the same event may run multiple times. Ensure consumers are idempotent or implement business-appropriate deduplication. At the aggregate metric level, keep these separate:

- **Attempts**: measures activity and processing friction.
- **Completed publications**: processing status in the event publication registry if present.
- **Unique business outcomes**: confirmed business state, usually not derivable directly from attempt counts.

If a broker, queue, or outbox is involved, "pending" must be defined relative to where records live. A message acknowledged at the broker before a business transaction commits can cause broker counts and business counts to diverge.

### 17.3. Restarts and In-Memory State

Micrometer Counters live in process memory and reset on application restart. A gauge reading from registry persistence can recover pending counts after restart, whereas Counters rely on the time-series backend to handle resets. Never treat in-process counter totals as a business ledger; for auditable unique event counts, persist business state or durable publication logs.

### 17.4. Privacy and Data Safety

Domain events can contain sensitive data. When instrumenting, record event types and processing states; avoid logging full payloads or putting personal names/transaction details into tags. If incident investigation requires lookup by ID, use access-controlled logs/traces with defined retention, separated from broadly shared metrics.

## 18. Step-by-Step Implementation Workflow

1. **Inventory domain events and consumers:** document `event_type`, source module, each consumer module, SLA requirements, and retry conditions.
2. **Select questions to answer:** throughput, attempts/outcomes, latency, backlog, and unique business outcomes; flag any question unmeasurable with current infrastructure.
3. **Write the metric contract:** logical name, meter type, observation point, unit, tags, and limitations. Explicitly separate attempts from unique events.
4. **Audit built-in metrics:** inspect `MeterRegistry` and Spring Modulith observability; add custom metrics only for genuine gaps.
5. **Instrument the right layer:** avoid double-counting across publisher, dispatcher, and handler. Ensure handlers do not swallow exceptions.
6. **Verify architecture:** run `ApplicationModules.verify()` and generate the module graph/canvas; confirm event API boundaries.
7. **Test real flows:** run success, failure, retry, multi-consumer, and inspect meters/transactions/event state.
8. **Verify export path:** Actuator metrics/Prometheus or OTLP/collector/backend; capture actual metric names and labels.
9. **Design dashboards:** write queries from the metric contract, validating rate windows, units, label filters, data sources, and histograms.
10. **Set traffic-guarded alerts:** align SLIs/SLOs per event; avoid alerts caused by zero denominators or sparse traffic.
11. **Monitor post-deploy:** check throughput, latency, backlog, trace context, and series count; measure ingest lag if needed.
12. **Manage schema changes:** when modules/events/exporters are renamed, update tests, documentation, and dashboards in the same release.

## 19. Exercises and Applied Questions

**Exercise 1 — Choosing Meters:** An application sends `PaymentCaptured` to two consumers. One consumer can retry up to 5 times. Propose one Counter, one Timer, and one Gauge (if a state source exists), specifying units and increment/read points.

**Exercise 2 — Cardinality:** A team plans to add a `customerId` label for 200,000 customers. Explain why this threatens the TSDB and propose how to look up a specific order without inflating metric series.

**Exercise 3 — Choosing SLIs:** The `notifications` failure-attempt ratio is 12%, yet every event succeeds on retry within 30 seconds. Is the KPI "processed successfully within 1 minute" necessarily 88%? Explain the difference between attempt quality and end-to-end outcome.

**Exercise 4 — Querying:** A Counter has only 1 sample in 5 minutes. A `rate(metric[5m])` panel is empty. Explain why and propose inspecting the raw metric or adjusting the window relative to the scrape interval.

**Exercise 5 — Module Design:** `orders` directly imports `notifications.internal.NotificationService` to time email sending. Identify the boundary violation, propose how to instrument inside `notifications`, and verify with `ApplicationModules.verify()`.

**Exercise 6 — Recovery After Failure:** A listener fails and the publication registry records an incomplete state. When a retry succeeds, which metrics must change? Which data confirms that outstanding work decreased?

## 20. Handoff Checklist

- [ ] Every domain event type and consumer list is identified.
- [ ] The metric contract clearly specifies **units**, increment/read points, and outcome semantics.
- [ ] Publish calls, handling attempts, completed publications, and unique business outcomes are distinguished.
- [ ] Tags use only bounded dimensions and contain no personal/transaction/trace IDs.
- [ ] Built-in Spring Modulith metrics and custom metrics are not double-counted.
- [ ] Counters cover attempts/outcomes, Timers cover handler duration, and backlog Gauges exist only with a reliable backing source.
- [ ] Cardinality cost and histogram/P95 needs have been evaluated.
- [ ] `ApplicationModules.verify()` passes, and domain event types reside in accessible module APIs.
- [ ] Success, failure, retry, multi-consumer, transaction rollback, and recovery flows are tested per app scope.
- [ ] Actuator/backend actually contains the metric names and labels used by dashboards.
- [ ] PromQL handles counter resets, low traffic, time units, and histogram buckets properly.
- [ ] Tracing and context propagation are verified for asynchronous listeners.
- [ ] Alerts are configured around SLAs, backlog/oldest pending, and telemetry health.
- [ ] A rename/migration process exists for metrics/tags/modules during upgrades or refactors.

## References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module observability and event publication metrics.
- [Spring Modulith — Event Publication Registry](https://docs.spring.io/spring-modulith/reference/events.html): publication management, listeners, and completion/recovery mechanisms when configured.
- [Spring Modulith — Verification](https://docs.spring.io/spring-modulith/reference/verification.html): verifying dependencies between application modules.
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): module graph, module canvases, and architectural documentation.
- [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html): Counter, Timer, Gauge, and naming conventions.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `MeterRegistry`, Actuator, and registry export.
- [Prometheus — Querying Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, and `histogram_quantile`.

**Remember:** a good aggregate metric must answer a specific question with an unambiguous unit. For domain events in Spring Modulith, **publish calls**, **handling attempts**, **latency**, **outstanding publications**, and **unique business outcomes** are distinct facts. Measure at the right point in the event lifecycle, keep tags low-cardinality, reconcile the module graph with runtime behavior, and validate dashboard queries against real exported data.

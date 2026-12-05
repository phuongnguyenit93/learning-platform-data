# Reading metrics via Micrometer MeterRegistry

## 1. Why read event metrics in Spring Modulith?

In the **Event metrics** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, we explore how Spring Modulith helps observe interactions between application modules in a Spring Boot application. The module graph and Actuator show boundaries and dependencies inferred from code; **event metrics** reveal **business event publishing activity** recorded by the system at runtime.

For example, the `order` module publishes `OrderPlaced` after creating an order. The `inventory` module has a listener to deduct stock. When order volume surges, engineers want to know whether the application is publishing `OrderPlaced` at a normal rate. Spring Modulith provides Micrometer-managed counters; the application can read these counters directly from **`MeterRegistry`** without requiring Prometheus or a tracing backend.

However, you must ask the right questions:

- **Event publish counter:** how many times was the event published across recorded series?
- **Successful listeners:** how many times did a listener actually finish processing?
- **Pending or retried events:** are any publications incomplete in the Event Publication Registry?
- **Execution flow:** where was the event published, which thread did the listener run on, and are traces connected?

This lesson focuses on the **first question** and walks through reading data with `MeterRegistry`. The other three questions require Event Publication Registry state, logs, module spans, tracing, or custom listener metrics.

### Learning objectives

After this lesson, you can:

1. Distinguish the two meters Spring Modulith creates for events and their key tags.
2. Explain `MeterRegistry`, `Counter`, `Meter.Id`, meter names, and tags.
3. Read counters with `registry.find(...).counter()` or `registry.find(...).counters()`, handling cases where the meter does not exist yet.
4. Avoid confusing **meter reading** APIs with **meter registration/creation** APIs.
5. Cross-check direct reads against `/actuator/metrics` and Prometheus.
6. Diagnose missing counts, non-incrementing counters, or mismatches with listener states.

## 2. Data flow: event → Counter → MeterRegistry

Micrometer defines `MeterRegistry` as the central manager for meters recorded inside an application. A `Counter` is a meter type storing a monotonically increasing count; `count()` returns the counter's current total in that registry.

```mermaid
flowchart TD
    O["order: OrderService"] -->|"publish OrderPlaced"| E["Spring ApplicationEventPublisher"]
    E --> M["Spring Modulith event observability"]
    M --> A["Aggregated counter<br/>module.events.published"]
    M --> B["Dedicated counter<br/>module.events.published.order.OrderPlaced"]
    A --> R["Micrometer MeterRegistry"]
    B --> R
    R --> C["Java: find/get Counter"]
    R --> D["Spring Boot Actuator: /actuator/metrics"]
    R --> P["Prometheus MeterRegistry → /actuator/prometheus"]
    E --> L["inventory: event listener"]
    L --> S["Event Publication Registry / logs / traces<br/>to verify processing outcome"]
```

Common pitfalls:

- `MeterRegistry` manages **in-process meters**, not a database permanently storing order counts.
- `Counter` **never decreases**; after a restart or registry replacement, observed values can return to their initial baseline.
- `Counter#count()` measures **recorded increments**, which should not be interpreted as committed transactions or successful listener runs.
- `ApplicationEventPublisher.publishEvent(...)` dispatches an event into the application infrastructure; listeners may run synchronously or asynchronously. Publishing an event and completing a listener are **two distinct milestones**.

## 3. Which event metrics does Spring Modulith register?

Spring Modulith 2.2 documentation describes two counter forms for domain events tracked by observability infrastructure:

| Micrometer meter name | Characteristics | When to use |
| --- | --- | --- |
| **`module.events.published`** | Aggregated counter, sliceable by module and event type tags | Comparing event volume across modules/event types |
| **`module.events.published.$moduleIdentifier.$simpleEventTypeName`** | Counter for a specific event type in a module, e.g., `module.events.published.order.OrderPlaced` | Tracking an individual event type, extendable with safe business tags |

In the second name, `$moduleIdentifier` and `$simpleEventTypeName` are documentation placeholders, not literal `$` characters to type verbatim. If a module has ID `order` and an event has simple class name `OrderPlaced`, the example name is `module.events.published.order.OrderPlaced`.

### Standard tags

**Aggregated counter `module.events.published`** carries low-cardinality keys:

| Tag | Meaning |
| --- | --- |
| `module.event.type` | Published event type; read the actual value from the meter rather than guessing simple vs. fully qualified name |
| `module.identifier` | Technical ID of the module publishing the event |
| `module.name` | Display name of the module |

**Per-event-type dedicated counters** carry `module.identifier` and `module.name`. Custom tags may be added if their value set is small and controlled.

Both counters can increment together when a matching event is published. **Do not add their counts together**: they are two representations of the same publishing activity at aggregated and per-event-type levels.

### Distinguishing a metric ID from a metric series

Suppose there are two events:

```text
name = module.events.published
tags = {module.identifier=order, module.name=Order, module.event.type=OrderPlaced}
count = 12

name = module.events.published
tags = {module.identifier=order, module.name=Order, module.event.type=OrderCancelled}
count = 3
```

These are **two distinct meter series** because their tags differ, despite sharing the name `module.events.published`. Filtering by name alone can return **multiple Counters**. Filtering further by `module.identifier` or `module.event.type` narrows matching series. Values and counts above are illustrative only.

## 4. Enabling observability and registry in Spring Boot

### 4.1. Required dependencies

With Spring Boot compatible with Spring Modulith **2.2.x**, a convenient way to enable Modulith Actuator and observability is `spring-modulith-starter-insight`.

```groovy
// build.gradle (Groovy DSL), example with Spring Modulith 2.2.0
dependencies {
    implementation platform('org.springframework.modulith:spring-modulith-bom:2.2.0')

    // Includes Modulith Actuator and observability support.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Needed only when exporting metrics via /actuator/prometheus.
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

If the application does not need Modulith Actuator, you can use `spring-modulith-observability-core` alongside compatible Spring Boot Actuator/Micrometer. When **writing custom event metric code** with `ModulithEventMetricsCustomizer`, you need `spring-modulith-observability-api` on the compile classpath:

```groovy
dependencies {
    implementation 'org.springframework.modulith:spring-modulith-observability-api'
}
```

**Version note:** Examples above use Spring Modulith 2.2.0. Projects on other Spring Boot or Modulith versions must pick a compatible dependency set; several artifact names changed across release lines. Do not redundantly declare artifacts already pulled in by the starter.

When Spring Boot Actuator and Micrometer are properly configured, the application can directly inject a `MeterRegistry` bean. A Prometheus exporter is **not required** to read counts in Java. `SimpleMeterRegistry` is an in-memory registry handy for small examples; real monitoring registries have their own storage and export mechanisms.

### 4.2. Configuring endpoints for external inspection

Exposing `metrics` or `prometheus` is needed only when accessing over HTTP:

```yaml
# src/main/resources/application.yml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
```

Then you can reach:

```text
GET http://localhost:8080/actuator/metrics
GET http://localhost:8080/actuator/metrics/module.events.published
GET http://localhost:8080/actuator/prometheus
```

`/actuator/prometheus` requires the Prometheus registry at runtime; `/actuator/metrics` is strictly for diagnosing registered meters inside the application. Both endpoints require proper access policies, especially in production. Enabling `/actuator/modulith` is **not a prerequisite** for reading `module.events.published` via `MeterRegistry`.

## 5. Sample domain event to generate data

A shop application has an `order` module defining a public business event:

```java
// com/acme/shop/order/OrderPlaced.java
package com.acme.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId, SalesChannel channel) {}
```

```java
// com/acme/shop/order/SalesChannel.java
package com.acme.shop.order;

public enum SalesChannel {
    WEB, STORE
}
```

The application publishes the event after handling order placement:

```java
// com/acme/shop/order/OrderService.java
package com.acme.shop.order;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher publisher;

    public OrderService(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public void place(UUID orderId, SalesChannel channel) {
        // Minimal example: real applications need order persistence and transaction logic.
        publisher.publishEvent(new OrderPlaced(orderId, channel));
    }
}
```

If Spring Modulith event observability is active and `OrderPlaced` is recognized as a domain event emitted by the `order` module, you can inspect these meters:

```text
module.events.published
module.events.published.order.OrderPlaced
```

A successful `publishEvent(...)` call on the publisher side does not prove the `inventory` listener handled it, nor confirm order data committed. Inspect transactions and event publication state through dedicated mechanisms when analyzing business consistency.

## 6. Reading counters properly via MeterRegistry

Three common APIs are easy to confuse:

| API | Behavior | When to use |
| --- | --- | --- |
| `registry.find(name)` | Searches existing meters by name, with optional tag filters | **Reading/inspecting** and handling meters that do not exist yet |
| `registry.get(name)` | Retrieves an existing meter; throws an error if missing or ambiguous | When certain the metric is already registered |
| `registry.counter(name, tags...)` | Retrieves **or registers** a Counter with that ID | When **actively recording** to a counter; avoid using merely to “probe” |

**Never use `registry.counter("module.events.published")` to check whether a metric exists**. Because this API can **register a new meter** with the same name and missing tags, you risk creating misleading zero data and complicating diagnostics.

### 6.1. Retrieving a single Counter by name and tags

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

// Assume registry is a bean injected by Spring Boot.
Counter counter = registry.find("module.events.published")
        .tag("module.identifier", "order")
        .tag("module.event.type", "OrderPlaced")
        .counter();

if (counter == null) {
    System.out.println("No matching series yet in MeterRegistry");
} else {
    System.out.println("Recorded event count: " + counter.count());
}
```

In this example, `OrderPlaced` is only an **assumed tag value**. If `module.event.type` actually holds the fully qualified class name, searching for `OrderPlaced` returns `null` even though the metric exists. Always **list the meter's tags first**, then query with the exact value.

`find(...).counter()` can return `null` when no matching meter exists yet. Distinguish clearly:

- **No series:** matching metric not yet observed or instrumentation preconditions unmet.
- **Series exists, count is 0:** meter exists but has recorded zero increments in that registry.
- **Series exists, count > 0:** registry has recorded increments; cross-check uptime and instance scope.

### 6.2. Listing all series of the aggregated counter

When tag values are not yet known, read all `Counter`s sharing the name:

```java
// com/acme/shop/observability/PublishedEventMetricReader.java
package com.acme.shop.observability;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.List;
import java.util.OptionalDouble;
import org.springframework.stereotype.Component;

@Component
public class PublishedEventMetricReader {

    private static final String METER = "module.events.published";

    private final MeterRegistry registry;

    public PublishedEventMetricReader(MeterRegistry registry) {
        this.registry = registry;
    }

    public record EventSeries(
            String moduleId,
            String moduleName,
            String eventType,
            double count) {}

    // Read only existing meters without registering new ones.
    public List<EventSeries> listAllPublishedEventSeries() {
        return registry.find(METER).counters().stream()
                .map(counter -> new EventSeries(
                        counter.getId().getTag("module.identifier"),
                        counter.getId().getTag("module.name"),
                        counter.getId().getTag("module.event.type"),
                        counter.count()))
                .toList();
    }

    // Aggregate event series belonging to a module.
    public double countForModule(String moduleId) {
        return registry.find(METER)
                .tag("module.identifier", moduleId)
                .counters()
                .stream()
                .mapToDouble(Counter::count)
                .sum();
    }

    // Read a specific event type. Empty differs from an existing meter with count=0.
    public OptionalDouble findCount(String moduleId, String eventTypeTag) {
        Counter counter = registry.find(METER)
                .tag("module.identifier", moduleId)
                .tag("module.event.type", eventTypeTag)
                .counter();

        return counter == null
                ? OptionalDouble.empty()
                : OptionalDouble.of(counter.count());
    }
}
```

Usage at a secured diagnostic point:

```java
List<PublishedEventMetricReader.EventSeries> series =
        metricReader.listAllPublishedEventSeries();

series.forEach(System.out::println);

double orderEvents = metricReader.countForModule("order");
System.out.println("Order published events: " + orderEvents);
```

`metricReader` in this snippet refers to the `PublishedEventMetricReader` bean, injected into the caller. You can invoke these methods from an admin command, internal service, or integration test. Avoid logging counters on every single event to prevent unnecessary log volume.

**Why is `listAllPublishedEventSeries()` useful?** It returns module names and the **actual values** of `module.event.type`. You can feed those exact values into `findCount(...)` rather than guessing class name formatting.

### 6.3. Reading the dedicated counter for a single event

When you already know module ID `order` and simple event type `OrderPlaced`:

```java
String meterName = "module.events.published.order.OrderPlaced";

Counter orderPlaced = registry.find(meterName)
        .tag("module.identifier", "order")
        .counter();

if (orderPlaced != null) {
    System.out.println("OrderPlaced total = " + orderPlaced.count());
}
```

Dedicated counters can carry extra application-customized tags. When **multiple series share the same name** (such as splitting by `channel=WEB/STORE`), filtering only `module.identifier=order` may not narrow to a single Counter. In that case, read **all matching series** and sum their counts, or also filter by the `channel` tag:

```java
double allChannels = registry.find(meterName)
        .tag("module.identifier", "order")
        .counters()
        .stream()
        .mapToDouble(Counter::count)
        .sum();
```

This read code does not replace a real-time analytics backend: it returns a **snapshot** at call time on the current registry/instance.

## 7. Illustrating Micrometer with SimpleMeterRegistry

To understand metric-reading APIs independently of Spring Modulith configuration, you can build an in-memory registry and **register simulated meters yourself**:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

SimpleMeterRegistry registry = new SimpleMeterRegistry();

Counter placed = Counter.builder("module.events.published")
        .tag("module.identifier", "order")
        .tag("module.name", "Order")
        .tag("module.event.type", "OrderPlaced")
        .register(registry);

Counter cancelled = Counter.builder("module.events.published")
        .tag("module.identifier", "order")
        .tag("module.name", "Order")
        .tag("module.event.type", "OrderCancelled")
        .register(registry);

placed.increment();
placed.increment(2.0);
cancelled.increment();

// Read by specific tag set:
double placedTotal = registry.find("module.events.published")
        .tag("module.identifier", "order")
        .tag("module.event.type", "OrderPlaced")
        .counter()
        .count(); // 3.0

// Read all event series for the order module:
double orderTotal = registry.find("module.events.published")
        .tag("module.identifier", "order")
        .counters()
        .stream()
        .mapToDouble(Counter::count)
        .sum(); // 4.0
```

**This is a pure Micrometer example** and does not prove Spring Modulith automatically counts those events. Its purpose is showing that **same name + different tag set → different meter series**, and how `Counter#count()` reads values. In real applications, event meters are created and incremented by Spring Modulith when matching events are published.

Counter values are `double` because Micrometer's API returns floating-point values; unit increments may display as `3.0` or `4.0`. Do not cast to `int` unnecessarily: totals can grow large and the API contract remains `double`.

## 8. Cross-checking with Spring Boot Actuator

When `metrics` is enabled and exposed, the endpoint supplies metric names, values, and active tags.

### 8.1. Listing metric names

```bash
curl -s http://localhost:8080/actuator/metrics
```

The `names` list includes `module.events.published` **if the corresponding meter has been registered**. If the app has not published any domain events yet, dynamic meters may not appear yet.

### 8.2. Viewing aggregated values

```bash
curl -s http://localhost:8080/actuator/metrics/module.events.published
```

Illustrative JSON:

```json
{
  "name": "module.events.published",
  "measurements": [
    { "statistic": "COUNT", "value": 15.0 }
  ],
  "availableTags": [
    { "tag": "module.identifier", "values": ["order"] },
    { "tag": "module.event.type", "values": ["OrderPlaced", "OrderCancelled"] },
    { "tag": "module.name", "values": ["Order"] }
  ]
}
```

`COUNT = 15` here is the sum of series matching the meter name. It is **not the number of series**, nor by default a lifetime system-wide total across multiple instances.

### 8.3. Filtering by module or event type

```bash
# One module; Actuator returns the sum of series matching the filter.
curl -s 'http://localhost:8080/actuator/metrics/module.events.published?tag=module.identifier:order'

# Filter further by event type tag value read from availableTags.
curl -s 'http://localhost:8080/actuator/metrics/module.events.published?tag=module.identifier:order&tag=module.event.type:OrderPlaced'
```

`OrderPlaced` in the URL is illustrative. If `availableTags` shows another value, use **the exact string returned**. Actuator `metrics` is a diagnostic tool, not a historical data store or an endpoint meant for continuous monitoring scrapes.

**Comparing with Java APIs:** `/actuator/metrics` generally sums meters with matching names and filters; `registry.find(name).counter()` looks up one specific meter; `registry.find(name).counters()` lets you iterate multiple series and aggregate as needed.

## 9. Observing the same metric via Prometheus

When `micrometer-registry-prometheus` is present and the endpoint is exposed:

```bash
curl -s http://localhost:8080/actuator/prometheus
```

Prometheus applies **naming normalization rules**. For instance, dots in Micrometer meter/tag names usually become underscores, and counters receive a `_total` suffix per the exporter. **Illustrative** output shape:

```text
# TYPE module_events_published_total counter
module_events_published_total{module_identifier="order",module_name="Order",module_event_type="OrderPlaced"} 12.0
```

Take actual metric names, labels, and values from the live endpoint because exporter versions, naming conventions, or customizations affect output format.

A common PromQL query to track **publish rate** (assuming the live metric is `module_events_published_total`):

```promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
)
```

This query means counter increments **per second** over a 5-minute window, aggregated across series matching the label group. Unlike `Counter#count()`, which is the **current cumulative value** of one series at an instant. Use rates/increases when tracking instances that can restart, rather than plotting raw absolute counters.

**Operational practice:** Never expose `/actuator/prometheus` or `/actuator/metrics` openly to the public Internet. Configure authentication, management networks, and appropriate scraping controls.

## 10. Safely customizing per-event metrics

With `ModulithEventMetricsCustomizer`, an application can attach domain tags to the **per-event-type dedicated counter**. For example, `OrderPlaced` has a `SalesChannel` with two fixed values `WEB` and `STORE`:

```java
// com/acme/shop/observability/EventMetricsConfiguration.java
package com.acme.shop.observability;

import com.acme.shop.order.OrderPlaced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration(proxyBeanMethods = false)
class EventMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer orderPlacedMetricsCustomizer() {
        return metrics -> metrics.customize(
                OrderPlaced.class,
                (event, builder) ->
                        builder.tag("channel", event.channel().name()));
    }
}
```

This example requires `spring-modulith-observability-api` on the compile classpath and observability support at runtime. Because `channel` is a finite enum, cardinality stays small and predictable. Adding `channel` allows the dedicated counter `module.events.published.order.OrderPlaced` to produce two series, one for `WEB` and one for `STORE`.

**Never** place `orderId`, `userId`, email, session ID, trace ID, or arbitrary UUIDs into metric tags: nearly unbounded values cause **cardinality explosion**, exhausting memory and slowing down monitoring backends. To link to a specific event, use structured logs, traces, or event metadata under security policies.

| Extra tag | Suitable? | Reason |
| --- | --- | --- |
| `channel=WEB/STORE` | Yes, if value set is fixed | Low cardinality |
| `paymentMethod=CARD/BANK_TRANSFER/CASH` | Yes, if controlled | Few classification groups |
| `orderId=<UUID>` | No | Every order can create a new series |
| `userEmail=<email>` | No | High cardinality, sensitive data |
| `eventStatus=SUCCESS/FAILURE` | Only if defining a metric that actually measures that state | **Do not attach processing outcome labels onto a publish-only counter** |

A better extension is creating a **dedicated counter/timer** measuring listener successes, failures, and latency with bounded tags, rather than overloading the meaning of `module.events.published`.

## 11. Published does not mean processed

Suppose over 10 minutes:

- Module `order` records **100** `OrderPlaced` publications.
- The `inventory` listener succeeds **96** times.
- **4** publications are pending, retrying, or failed.

The publish counter reflects only **100** on the source side (assuming 100 publishes were instrumented and recorded). It contains no information distinguishing `96` from `4`. To know completion status, inspect the **Event Publication Registry** if using transactional event publication infrastructure, or metrics/logs emitted by listeners.

Spring Modulith manages publication lifecycles; in the 2.x line, states such as `PUBLISHED`, `PROCESSING`, `COMPLETED`, `FAILED`, and `RESUBMITTED` distinguish pending, in-flight, succeeded, and failed publications. The registry and status inspection tools must be configured per project; **never infer status from `Counter#count()`**.

```mermaid
sequenceDiagram
    participant O as order
    participant M as MeterRegistry
    participant R as Event Publication Registry
    participant I as inventory listener
    O->>M: OrderPlaced publish recorded
    Note over M: Counter increments on event publication
    O->>R: persist publication (if configured)
    R->>I: deliver event to listener
    alt Listener succeeds
      I-->>R: COMPLETED
    else Error or retry
      I-->>R: FAILED / awaiting retry
    end
    Note over M,R: Publish counter value says nothing about listener outcome
```

If a listener runs asynchronously, traces may detach from the original request when context propagation is missing; yet the publish counter remains a metric of the publish point. Hence **reading meters** and **reading traces/module entry spans** complement one another.

## 12. Common mistakes when reading MeterRegistry

| Symptom | Common cause | How to check |
| --- | --- | --- |
| `find("module.events.published").counter() == null` | No matching meter yet or no tracked events published yet | Use `counters()` to list, trigger a test event, verify dependencies |
| `find("module.events.published").counter()` returns only one series | Multiple series share the name with different tags | Use `counters()` and filter/sum by tags to avoid missing series |
| Meter exists with `count() == 0` | Meter registered without increments, or registry freshly initialized | Check read timing relative to publish timing |
| Querying `OrderPlaced` returns `null` | `module.event.type` value differs from assumption | Inspect `counter.getId().getTags()` or `availableTags` in Actuator |
| Count drops or resets to 0 after restart | Registry counters follow process lifecycle | Use monitoring backend and `rate`/`increase` queries handling counter resets |
| Java reads non-zero, Prometheus shows nothing | Missing Prometheus registry, unexposed endpoint, or wrong scrape URL | Check dependencies, HTTP exposure, management port, and `/actuator/prometheus` |
| `/actuator/metrics` value exceeds one Java Counter | Actuator sums multiple series sharing the meter name | Filter more tags or sum `counters()` by the matching group |
| `module.events.published` exists, specific event missing | Wrong dedicated meter name or module/event type | Read actual names from `registry.getMeters()` or Actuator `names` |
| Publish metric rises, business data unchanged | Listener error, async delay, transaction rollback, or retry | Check Event Publication Registry, logs, listener spans, and persisted data |
| Both counters exist and get summed together | Aggregated and dedicated counters both represent publish activity | Pick **one** meter form per reporting goal |
| Accidental zero-value meter created | Used `registry.counter(name)` to “probe” | Switch to `registry.find(name)` |

### Suggested diagnostic workflow

1. Identify the **exact application module publishing the event** and confirm the event actually goes through `ApplicationEventPublisher`.
2. Verify compatible `spring-modulith-starter-insight` or `spring-modulith-observability-core` is on the runtime classpath.
3. Call `registry.find("module.events.published").counters()` to see which series exist.
4. Print **`counter.getId().getName()`**, **`getTags()`**, and `count()`; cross-check module ID, event type, and runtime timing.
5. If HTTP Actuator is enabled, inspect `/actuator/metrics/module.events.published` and filter by tags.
6. If Prometheus is enabled, verify normalized metric and label names while comparing matching instances and time windows.
7. When confirming business success, inspect publication/listener status and traces separately; never rely on the event publish counter alone.

## 13. Practice exercise: reading events by module and type

Suppose an application has:

```text
order:
  OrderPlaced       -> published 8 times
  OrderCancelled    -> published 2 times
payment:
  PaymentCompleted  -> published 5 times
```

**Tasks:**

1. How many `module.events.published` series exist if each module/event-type pair forms one series with no extra tags?
2. Given a `MeterRegistry` recording those values, determine `countForModule("order")`.
3. Write code using `registry.find("module.events.published")` to read series belonging to the `payment` module.
4. If `OrderPlaced` gains a `channel=WEB/STORE` tag, how must reading its dedicated counter change?
5. If only `4/5` `PaymentCompleted` events were handled successfully by listeners, does `module.events.published` reveal that gap?
6. Propose a PromQL query to view publish rate per module over 5 minutes if the exporter emits `module_events_published_total`.

**Reference answers:**

1. **3 series**: `order/OrderPlaced`, `order/OrderCancelled`, and `payment/PaymentCompleted`.
2. `countForModule("order") = 8 + 2 = 10.0`.
3. `registry.find("module.events.published").tag("module.identifier", "payment").counters()` returns `payment`'s series list; sum `Counter#count()` if aggregating.
4. Use `counters()` and sum across `channel` series, or filter by the specific `channel` needed; never call `counter()` when tags do not uniquely identify one series.
5. **No**; you need dedicated listener metrics or the Event Publication Registry and logs/traces.
6. `sum by (module_identifier) (rate(module_events_published_total[5m]))` after confirming actual metric and label names in Prometheus.

## 14. Takeaways

**`MeterRegistry` is the application-level access point for Micrometer meters.** Spring Modulith registers `module.events.published` to aggregate event publications and dedicated counters `module.events.published.$moduleIdentifier.$simpleEventTypeName` to track individual event types. To read existing data, prefer `registry.find(...)`, use `Counter#count()` for values, and filter by **tags actually present in the registry**.

To gain full visibility into modular behavior, combine **module graph/Actuator** (structure and boundaries), **event metrics** (publish activity), **Event Publication Registry** (processing state), **module spans and tracing** (execution path), and **context propagation** when execution crosses threads or retries. Never treat event publish counters as a business-success metric without corroborating signals.

## References

1. [Spring Modulith 2.2 – Production-ready Features, Observability Metrics](https://docs.spring.io/spring-modulith/reference/production-ready.html): the two counter forms, tags, and insight starter.
2. [Spring Modulith – ModulithEventMetrics](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetrics.html): API for customizing `Counter.Builder` per event type.
3. [Spring Modulith – ModulithEventMetricsCustomizer](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html): customizer for cross-module event metrics.
4. [Micrometer – Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html): `MeterRegistry`, `SimpleMeterRegistry`, and composite registries.
5. [Micrometer – Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): `Counter#increment()`, `count()`, and why rates should be analyzed.
6. [Spring Boot – Metrics endpoint](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `/actuator/metrics`, `availableTags`, and `tag=KEY:VALUE` filtering.
7. [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): listeners, Event Publication Registry, and publication lifecycle.

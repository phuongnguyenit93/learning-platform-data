# Low-cardinality tags of event metrics

## 1. Why understand tag cardinality when observing events?

In a Spring Boot system split into **application modules**, development teams often want to answer questions such as: which module is publishing the most events, which domain event type is spiking suddenly, and did a new deployment alter event traffic?

Spring Modulith provides **event publication metrics** to track domain event publications. Micrometer allows attaching **tags** to metrics, enabling the same counter to be analyzed by module or event type. However, a tag with too many distinct values creates huge numbers of distinct time series, increasing resource usage on metric collectors and making dashboards hard to use.

This is the **“Low-cardinality tags of event metrics”** lesson in the **Event metrics** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. The module uses Spring Modulith to generate application module boundary documentation, cross-check the module graph with Spring Boot Actuator, and observe interactions using event metrics, tracing, and context propagation. This lesson focuses on **designing, reading, and verifying low-cardinality tags** on event metrics.

After studying this lesson, you should be able to:

1. Explain the cardinality of a **tag** and of an **entire meter**.
2. Correctly identify the default low-cardinality tags of **both event counter types** in Spring Modulith.
3. Use Actuator Metrics and Prometheus to filter events by module and event type without confusing meter names.
4. Safely add business tags using `ModulithEventMetricsCustomizer`.
5. Avoid attaching order IDs, user IDs, trace IDs, and arbitrary data to metrics.
6. Distinguish **published events** from **successfully processed events**, avoiding false inferences from counters.
7. Verify cardinality and detect tag explosion after application changes.

> **Scope:** Metrics and JSON payloads in this lesson are illustrative examples. Default tag names and metric types follow [Spring Modulith Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html). Exact tag values and exporter-normalized names must be verified against your actual running application version.

## 2. Concepts: metric, tag, cardinality, and time series

### 2.1. A meter is a measurement; a tag is a classification dimension

Suppose a system has two modules, `orders` and `payments`. When each module publishes domain events, a **Counter** can increment. With only an overall total, we know how many events the application published, but not where they came from. Attaching module tags helps distinguish them:

```text
module.events.published{module.identifier="orders"}    120
module.events.published{module.identifier="payments"}   40
```

This syntax illustrates the concept and is **not the exact format** of the Prometheus exporter. Each distinct set of tag values combined with the metric name produces a different measurement series.

**Metric name** describes *what is being measured*; **tag key** describes *by which criterion it is classified*; **tag value** is *the value of that criterion when recorded*.

For example, an event publication may contain:

| Component | Illustrative value | How to interpret |
| --- | --- | --- |
| Meter name | `module.events.published` | Aggregation of event publications |
| Tag key | `module.identifier` | Classification dimension by technical module identifier |
| Tag value | `orders` | Module recorded as event source per Modulith metadata |
| Tag key | `module.event.type` | Classification dimension by event type |
| Tag value | `com.example.shop.orders.OrderPlaced` | An **example** event type value; obtain the actual format from the endpoint |
| Measurement | `COUNT = 120` | Counter value at observation time |

A question like **“Over the last 5 minutes, how many events did the orders module publish?”** requires a counter metric, a module classification dimension, and time-series data in a monitoring backend. A snapshot from `/actuator/metrics` only reflects the measurement at the instant of the query.

### 2.2. Low vs. high cardinality differs in value set size

**Tag cardinality** is the number of distinct values a tag can take within the monitored scope.

- **Low cardinality:** a controlled number of values with a practical upper bound that stays relatively stable. For example, `module.identifier` draws from defined modules; `sales.channel` takes `WEB`, `MOBILE`, `POS`.
- **High cardinality:** the number of values grows with individual entities or events, potentially without practical bound. Examples: `orderId`, `customerId`, `userId`, `traceId`, `transactionId`, URIs containing real IDs, timestamps.
- **Bucketed values:** collapsing diverse data into a small set of categories, such as `small`, `medium`, `large` instead of exact monetary amounts for every order.

A tag named `country` or `status` is not automatically safe: you must examine how values are produced. `status=success/failure` typically has a small set; `status=<dynamic error message>` can become unbounded. Likewise, an `eventType` tag stays stable when drawn from defined Java classes, yet becomes risky if a team builds dynamic event names concatenated with runtime IDs.

### 2.3. Meter cardinality is the number of tag combinations

For a given metric name, each **distinct combination of tag keys and values** typically produces a distinct meter/series.

Suppose a counter is broken down by:

- 4 module identifiers;
- 6 event types;
- 3 sales channels;
- 2 environments (`staging` and `production`).

A simple upper bound on the number of combinations is:

\[
4 \times 6 \times 3 \times 2 = 144
\]

In practice, many combinations never occur (an event type is typically published by only one module), so series counts are usually **lower than the Cartesian product of value sets**. Adding `orderId` with 200,000 values causes the theoretical upper bound to explode and new series to appear continuously.

Keep two things in mind:

1. **The cardinality of an individual tag key is not the total number of time series.** Cost depends primarily on distinct combinations, number of meters, exporters, instances, and retention.
2. **A tag with few values today is not guaranteed to stay stable long term.** `buildId`, `podName`, parameterized error messages, or job IDs can drive series churn across deployments.

### 2.4. The problem is not just RAM

Excessively high cardinality can cause:

- Many meter objects in the JVM and many series in Prometheus/backends.
- High scraping, ingestion, indexing, query, and storage costs.
- Slow dashboards, unreadable charts, and hard-to-aggregate alerts.
- Series churn: label sets appearing once and vanishing, fragmenting data.
- Personal data exposure risks if tags contain emails, customer IDs, or sensitive identifiers.

Therefore, choosing low-cardinality tags is an **observability design decision**, not merely an optimization after hitting performance issues.

## 3. Two families of Spring Modulith event metrics

Per Spring Modulith documentation, when observability support is active and domain events are recorded, the library provides two counter groups:

| Metric | Purpose | Default low-cardinality tags |
| --- | --- | --- |
| `module.events.published` | Aggregated counter of all **recorded domain event publications** | `module.event.type`, `module.identifier`, `module.name` |
| `module.events.published.<moduleIdentifier>.<simpleEventTypeName>` | Dedicated counter for a specific event type of a module | `module.identifier`, `module.name` |

**Important detail:** `module.event.type` appears on the **aggregated counter** but is **not listed in the documented default low-cardinality tags for the per-event-type counter**. On the dedicated counter, the event type is already distinguished by the **metric name**.

Do not merge both counter types into one single list of default tags.

### 3.1. Aggregated counter: `module.events.published`

Suppose the shop application publishes two event types:

- `com.example.shop.orders.OrderPlaced` from `orders`.
- `com.example.shop.orders.OrderCancelled` from `orders`.

Each time an event is published, the aggregated counter can be sliced by:

```text
metric name: module.events.published
  tags:
    module.identifier = orders
    module.name       = Orders
    module.event.type = <actual type value of OrderPlaced>

metric name: module.events.published
  tags:
    module.identifier = orders
    module.name       = Orders
    module.event.type = <actual type value of OrderCancelled>
```

The example uses placeholders for `module.event.type` because the exact string format must be verified via `availableTags` in your running version; do not assume it is always a simple class name or fully qualified class name.

The advantage of the aggregated counter is that you can query:

- Total of all published events.
- Total per `module.identifier`.
- Total per `module.event.type`.
- Total per **module–event type combination**.

The sets of modules and event classes are normally defined in source code, so these dimensions align well with the low-cardinality philosophy.

### 3.2. Dedicated counter per event type

For `OrderPlaced` published by module `orders`, the illustrative name is:

```text
module.events.published.orders.OrderPlaced
```

The dedicated counter is useful when viewing one specific event without always filtering `module.event.type` on the aggregated counter. It is also the extension point for adding **a few controlled business tags**.

Example:

```text
metric name: module.events.published.orders.OrderPlaced
  tags:
    module.identifier = orders
    module.name       = Orders
```

Because the event type already appears in the metric name, **do not assume `module.event.type` belongs in the default tag table of the dedicated counter**. If your system uses a customizer or common tags, actual results may contain extra tags beyond the standard list.

**Note:** Both the aggregated counter and dedicated counters count publications. When analyzing total event counts, do not add values from both metrics together as if they were two independent event streams, because the same event can be represented in both counter families.

### 3.3. Diagram splitting a single publish

```mermaid
flowchart LR
    APP["orders: publish OrderPlaced"] --> EVT["Spring application event"]
    EVT --> INS["Spring Modulith event instrumentation"]
    INS --> ALL["Aggregated counter: module.events.published"]
    INS --> ONE["Dedicated counter: module.events.published.orders.OrderPlaced"]
    ALL --> TAGS["Tags: module.event.type + module.identifier + module.name"]
    ONE --> CORE["Tags: module.identifier + module.name"]
```

The diagram only illustrates **two ways of representing the count** and their associated tags. It does not assert that the event reached every listener, was processed successfully, or completed a business transaction.

## 4. Meaning of each default low-cardinality tag

### 4.1. `module.identifier` — technical key of the module

This is the technical identifier of the application module used by Spring Modulith in its module model.

Example:

```text
module.identifier=orders
module.identifier=inventory
module.identifier=payments
```

This value usually comes from module/package detection and metadata/module customization. It is **not** the ID of a business order.

Because the number of application modules in a build is finite, `module.identifier` is typically a good aggregation dimension. When a module is renamed or package structure changes, dashboard queries and alerts using the identifier may need updating.

### 4.2. `module.name` — display name

This is the module's display name, such as `Orders` or `Payments`. It helps with readable reports and business clarity, while `module.identifier` is more convenient for stable queries.

These two tags can correlate one-to-one. Thus, if a system has 10 modules, having both `identifier` and `name` **does not necessarily produce 10 × 10 series**: only pairs that actually occur create series. Still, watch out for naming changes and how customizers set values.

Avoid using `module.name` to store customer names or labels generated dynamically per request. A module name must reflect **system structure**, not individual business instances.

### 4.3. `module.event.type` — event classification

This tag appears on the **aggregated counter** `module.events.published` and indicates the published event type.

Examples of shop event types:

```text
OrderPlaced
OrderCancelled
PaymentAuthorized
StockReserved
```

This list shows **illustrative class names**; **the exact string value in the tag** may follow the conventions of your Spring Modulith version. When writing Actuator or PromQL filters, take the actual value from live measurements.

If the system has only a few dozen domain event types defined in code, `module.event.type` generally has low cardinality. **Never pass event payloads, order IDs, emails, or dynamically generated per-request event names into this field**.

### 4.4. Comparison table of tags between event metrics and module spans

| Key name | Aggregated event counter | Dedicated event counter | Module-entry span/tracing |
| --- | --- | --- | --- |
| `module.identifier` | Present by default | Present by default | Present per instrumentation |
| `module.name` | Present by default | Present by default | Present per instrumentation |
| `module.event.type` | Present by default | Not listed by default | Not a general module-entry tag |
| `module.invocation-type` | Not listed by default | Not listed by default | Present per instrumentation |
| `module.method` | Not listed by default | Not listed by default | Present per instrumentation |

Never take an attribute seen in a **trace/span** and assume it is also a tag on **event counters**. Spring Modulith uses different metadata sets for observing module invocations versus observing domain event publications.

## 5. Enabling and reading event metrics with Spring Boot Actuator

### 5.1. Required dependencies

Gradle Groovy DSL example in an app already managing compatible Spring Boot/Spring Modulith versions:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

`spring-modulith-starter-insight` bundles Spring Modulith's Actuator and observability support. If the project declares sub-artifacts manually, ensure matching observability support and `spring-boot-starter-actuator` are included.

To export metrics to Prometheus:

```groovy
dependencies {
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

These examples omit version numbers because the project should use a consistently managed set of versions. When connecting external dashboards/tracing, you must also configure the appropriate registry/exporter for that backend.

### 5.2. Exposing management endpoints for the lab

In a local environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,modulith,prometheus"
```

This configuration only enables HTTP exposure for endpoints that **actually exist** in the application. `prometheus` requires the registry dependency; `modulith` requires Modulith Actuator. If the app uses Spring Security or serves management on a different port, use the right authentication, port, and base path.

In production, expose endpoints selectively on a secured management network; metrics endpoints can reveal module structure and internal operational figures.

### 5.3. Producing a recorded domain event

Example classes belonging to the `orders` module:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {
}
```

```java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher publisher;

    public OrderService(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public void placeOrder(UUID id) {
        // Persistence/transaction checks omitted.
        publisher.publishEvent(new OrderPlaced(id));
    }
}
```

To verify metrics, **actually invoke** `placeOrder(...)` through an appropriate business flow. In a test environment, count how many times `publishEvent(...)` was really called and check how Spring Modulith instrumentation records the event.

**Key point:** Across different configuration variants, not every internal `ApplicationEvent` is necessarily surfaced as a domain event for your problem; verify directly on the running build which event types are instrumented and what metrics appear.

### 5.4. Reading meter names and tags from `/actuator/metrics`

First:

```bash
curl -s http://localhost:8080/actuator/metrics
```

Look for `module.events.published` and dedicated names shaped like `module.events.published.<module>.<event>`. Then:

```bash
curl -s http://localhost:8080/actuator/metrics/module.events.published
```

A response **illustrating structure**, not captured from a live app:

```json
{
  "name": "module.events.published",
  "measurements": [
    { "statistic": "COUNT", "value": 7.0 }
  ],
  "availableTags": [
    { "tag": "module.identifier", "values": ["orders", "payments"] },
    { "tag": "module.name", "values": ["Orders", "Payments"] },
    {
      "tag": "module.event.type",
      "values": ["com.example.shop.orders.OrderPlaced"]
    }
  ]
}
```

Read three things carefully:

1. `measurements[].value` is the current measurement across meters matching the query; `7.0` here is illustrative only.
2. `availableTags` tells you **the keys and values present across currently matched meters**, useful for determining actual filter values.
3. If no meter has been registered yet, the individual endpoint may return `404`; generate test activity and inspect dependencies/configuration before concluding events were not published.

When no `tag=...` is passed, Actuator can aggregate all series sharing the meter name. To split them apart, pass one or more tag parameters.

### 5.5. Filtering by module and event type

Filter by module:

```bash
curl -s "http://localhost:8080/actuator/metrics/module.events.published?tag=module.identifier:orders"
```

Filter simultaneously by module and event type, **replacing the value string below with the actual string from `availableTags`**:

```bash
curl -s "http://localhost:8080/actuator/metrics/module.events.published?tag=module.identifier:orders&tag=module.event.type:com.example.shop.orders.OrderPlaced"
```

Once URL-decoded, both `tag=...` parameters form a combined filter. This selects tags on the **same aggregated counter**; it is unrelated to how many listeners received the event.

To view the dedicated counter for `OrderPlaced`, look up **the meter name in the live list**; for example:

```bash
curl -s http://localhost:8080/actuator/metrics/module.events.published.orders.OrderPlaced
```

You can use `jq` for easier reading:

```bash
curl -s http://localhost:8080/actuator/metrics/module.events.published \
  | jq '{name, measurements, availableTags}'
```

Exact value sets and normalization must come from runtime output, not guesses based on Java class names in examples.

## 6. Using Prometheus: meter and label names may change

### 6.1. Micrometer name differs from exported backend name

In the Actuator Metrics API, use the **Micrometer meter name**: `module.events.published`. When exported to Prometheus, names and tag keys may be normalized according to registry conventions.

**Illustrative** representation:

```text
module_events_published_total{
  module_identifier="orders",
  module_name="Orders",
  module_event_type="com.example.shop.orders.OrderPlaced"
} 7
```

Do not assume every exporter version emits the exact example above. Before writing PromQL, run:

```bash
curl -s http://localhost:8080/actuator/prometheus
```

and inspect the **actual metric name, counter suffix, and label names**. Dots in Micrometer tag keys typically convert to underscores in Prometheus, though final names still depend on conventions and configuration.

### 6.2. Two common query patterns

Assuming the Prometheus endpoint actually emits metrics/labels matching the example, a query for total **event publication rate per second** over a 5-minute window:

```promql
sum by (module_identifier) (
  rate(module_events_published_total[5m])
)
```

Break down rate by module and event type:

```promql
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
)
```

These are **conditional example queries**. If actual names differ, adjust the query to match exporter output. `rate(...)` suits monotonically increasing counters and handles resets when processes restart. To estimate event counts over an interval, use `increase(...[1h])` and aggregate by desired labels.

Do not directly compare cumulative counter values of two instances with different uptimes while ignoring resets/restarts.

### 6.3. Do not double count

If the same event increments both:

- `module.events.published`, and
- `module.events.published.orders.OrderPlaced`,

then a dashboard counting “total published events” should pick **only one of the two count sources**, then apply appropriate grouping/filtering. Summing both distorts event counts.

In multi-instance deployments, each instance has its own counter. Backend queries must aggregate across instances according to the analysis goal. When debugging a single instance, reading `/actuator/metrics` reflects only what that instance holds in its `MeterRegistry`.

## 7. Safely adding low-cardinality business tags

### 7.1. Why use a customizer?

The three default tags on the aggregated counter suffice to answer: which module and which event type. Occasionally, operators also want a low-value-set business breakdown, such as:

- Order intake channel `WEB`, `MOBILE`, `POS`.
- Transaction origin `MANUAL`, `SCHEDULED`.
- Payment type `CARD`, `BANK_TRANSFER`, `CASH`.

Spring Modulith provides `ModulithEventMetricsCustomizer` to add tags to a **dedicated counter for a specific event type**. It must not be used to attach identifiers that carry a unique value per event.

### 7.2. Example event containing a finite enum

Suppose the `orders` module declares:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId, SalesChannel channel) {

    public enum SalesChannel {
        WEB, MOBILE, POS
    }
}
```

`OrderPlaced.channel()` returns only **three** defined values. Conversely, `OrderPlaced.orderId()` returns a nearly unique UUID per order and is **unsuitable as a metric tag**.

To use the customizer API in compiled code alongside the runtime Insight starter, declare the observability API artifact in compile scope per Spring Modulith documentation:

```groovy
dependencies {
    implementation 'org.springframework.modulith:spring-modulith-observability-api'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

### 7.3. Registering `ModulithEventMetricsCustomizer`

```java
package com.example.shop.orders;

import java.util.Locale;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration(proxyBeanMethods = false)
public class OrderEventMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer orderPlacedMetricsCustomizer() {
        return metrics -> {
            metrics.customize(OrderPlaced.class, (event, builder) -> {
                builder.tag(
                    "sales.channel",
                    event.channel().name().toLowerCase(Locale.ROOT)
                );
            });
        };
    }
}
```

In this example:

- `OrderPlaced.class` specifies the **event type** handled by the customizer.
- `builder` is the `Counter.Builder` for that event type's dedicated metric.
- `sales.channel` is the new business tag taking values `web`, `mobile`, `pos`.
- `orderId` is omitted; the example still keeps `orderId` in the event payload for business handling, yet **never puts it into metric tags**.

This customizer pattern fits only when events always carry a valid channel; production code must guard input data and behavior when a channel is absent. Also verify the exact Spring Modulith version set in use, as the API must match module versions.

**Scope limitation:** The customizer above adds a tag to the **dedicated `OrderPlaced` counter** per the API mechanism; it does not automatically add `sales.channel` to the **aggregated counter `module.events.published`** or to all module-entry spans.

### 7.4. Why prefer enums over user-entered strings?

Compare:

| Data source | Value set | Use as metric tag? | Reason |
| --- | --- | --- | --- |
| `SalesChannel.WEB/MOBILE/POS` | 3 fixed values | Yes | Bounded, easy to aggregate |
| `PaymentMethod.CARD/CASH/TRANSFER` | Fixed count | Yes | Small business classification |
| `orderId` UUID | Grows per order | No | One new series for many events |
| `customerEmail` | Grows per user | No | High cardinality, also sensitive data |
| `traceId` | Nearly unique per trace | No | Belongs in tracing/log correlation |
| `errorMessage` | May hold dynamic parameters | No | Hard to control values and data safety |
| Exact `paymentAmount` | Arbitrary many values | No | Unsuitable as a classification dimension |
| `amountBucket=small/medium/large` | 3 values | Yes | Finite value set, though bucket boundaries must be defined |

Look at **actual runtime-generated values**, not just variable names. A `partner` tag may sound like a finite catalog yet grow from a handful of values to tens of thousands as the business scales.

### 7.5. Rules for adding tags

Before adding a tag, answer:

1. Which **specific operational question** does this tag help answer?
2. Can you enumerate **the entire permitted value set**?
3. Could new events generate unbounded new values?
4. Does the tag contain personally identifiable information or secrets?
5. Does the tag duplicate the meaning of an existing tag?
6. Is this tag genuinely needed across **all metrics** or only on one event's dedicated counter?
7. What impact will adding/removing/renaming the tag have on dashboards/alerts?
8. Are series limits or alerts configured for the new tag?

If you cannot answer these, keep the details in logs/traces or business storage rather than metric labels.

## 8. Low cardinality in Micrometer Observation vs. Counter

### 8.1. Two similarly named APIs used in two different places

In Micrometer Observation:

```java
Observation.createNotStarted("shop.checkout", observationRegistry)
        .lowCardinalityKeyValue("channel", "web")
        .highCardinalityKeyValue("order.id", "a-unique-order-id")
        .observe(this::checkout);
```

This snippet illustrates syntax only; `observationRegistry` and `checkout()` must be defined in actual code context. An Observation can be converted into metrics and traces via corresponding handlers. **Low-cardinality key-values** are appropriate as metric tags; **high-cardinality key-values** are excluded from meter tags by default metrics observation handlers due to cardinality explosion risk.

In a **Spring Modulith event metric customizer**, however, you use `Counter.Builder.tag(...)`:

```java
metrics.customize(OrderPlaced.class, (event, builder) -> {
    builder.tag("sales.channel", event.channel().name());
});
```

Here, the developer attaches tags **directly to the counter builder**; the API does not automatically classify “this is high-cardinality because it came from an event”. Therefore, writing `builder.tag("order.id", event.orderId().toString())` **directly introduces risk**, even if elsewhere in a custom observation the same data was marked `highCardinalityKeyValue`.

### 8.2. Observation tags, event counter tags, and span tags are not interchangeable

| Context | Typical API | Goal |
| --- | --- | --- |
| Observing an operation | `Observation.lowCardinalityKeyValue(...)` | Supply low-value-count metadata for observation handlers |
| Detailed per-trace tracking | `Observation.highCardinalityKeyValue(...)` | Supply high-value-count metadata for tracing when appropriate |
| Customizing an event counter | `Counter.Builder.tag(...)` via `ModulithEventMetricsCustomizer` | Classify event metrics by controlled values |
| Shaping the metric registry | `MeterFilter` | Limit, transform, or deny meters per system policy |
| Inspecting metrics | `/actuator/metrics/{name}?tag=key:value` | Query a group of registered meters |

**Do not use `ModulithObservationConvention` as a default substitute for `ModulithEventMetricsCustomizer`.** The convention governs how module observations are described, whereas the customizer is designed to extend event publication metrics.

## 9. Monitoring cardinality in practice

### 9.1. Inspect directly via Actuator

After running a few test events, call:

```bash
curl -s http://localhost:8080/actuator/metrics/module.events.published \
  | jq -r '.availableTags[] | "\(.tag): \(.values | join(", "))"'
```

For the dedicated `OrderPlaced` counter:

```bash
curl -s http://localhost:8080/actuator/metrics/module.events.published.orders.OrderPlaced \
  | jq -r '.availableTags[] | "\(.tag): \(.values | join(", "))"'
```

Tag order is not guaranteed. Use live output to confirm `sales.channel` contains only permitted values once the customizer is active.

When the endpoint returns `404`, check whether the event has been published, whether the meter was created, whether the metric name is right, and whether the registry/Actuator endpoint is properly configured.

### 9.2. Counting tag values is one step, not the whole picture

A manual check is inspecting the count of `availableTags[].values` per key. This is a helpful sanity check on a single instance, though it does not represent **total time series over time across multiple instances**, because:

- Different pods/instances may hold slightly different tag sets.
- New meters can appear when an event occurs for the first time.
- Frequent instance replacement causes churn.
- Registries/exporters/backends may attach common tags like `instance`, `region`, `environment`.
- Correlated tags do not produce the full Cartesian product, so multiplying cardinalities gives an **upper bound**, not the exact count.

For long-term control, measure series counts across **the entire metric family** in your backend, compare before/after changes, and monitor new series creation over time.

### 9.3. Series limits policy and MeterFilter

Micrometer supports `MeterFilter` to deny meters or cap distinct tag values. Example safeguard for `sales.channel` on dedicated metrics:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class EventMetricsLimits {

    @Bean
    MeterFilter limitSalesChannelValues() {
        return MeterFilter.maximumAllowableTags(
            "module.events.published.",
            "sales.channel",
            4,
            MeterFilter.deny()
        );
    }
}
```

This is a **defensive guardrail**: once the limit is exceeded, new meters may be dropped, reducing the data visible in dashboards. It **does not fix the root cause** of uncontrolled tag values. Therefore, prioritize normalizing values at metric creation, alert on meter denials, and test thoroughly before enforcing policies in production.

When using `MeterFilter`, register it against the appropriate **Spring-managed MeterRegistry**; do not instantiate a standalone `new SimpleMeterRegistry()` and expect Actuator/Prometheus to see those meters.

### 9.4. Observing growth across deployments

One way to assess capacity impact:

1. Record series counts before introducing a new tag.
2. Determine expected tag values from code and product specs.
3. Deploy to staging and exercise events across common business branches.
4. Observe all related series, not just one metric on one instance.
5. Check series growth during rollbacks or restarts.
6. Set limits/alerts for series counts and ingestion if supported by your backend.
7. Document tag usage decisions in operational runbooks.

`module.identifier` and `module.name` help clarify module boundaries; custom business tags must have a similarly **controlled value contract**.

## 10. What can and cannot event metrics prove?

### 10.1. Publication counter differs from listener outcome

Suppose `orders` publishes `OrderPlaced` and `payments` has a listener handling the transaction.

```mermaid
flowchart LR
    O["orders"] -->|"publish OrderPlaced"| B["Spring event mechanism"]
    B -->|"dispatch"| P["payments listener"]
    O -. "Increment event publication counter" .-> C["module.events.published"]
    P -. "Track execution state separately" .-> R["Logs / publication registry / business state"]
```

When the counter increments, it indicates **instrumentation recorded a publish**, not guaranteeing that:

- The listener successfully received the event.
- The listener finished processing.
- The payment transaction committed.
- The event was processed exactly once.
- No retry or redelivery occurred.

To verify outcomes, inspect business state, logs, event publication status, and appropriate traces. Never attach `listener.status=success` onto a **publication counter** if that outcome is unknown at publish time.

### 10.2. Do not treat module graph metadata as event rate data

`/actuator/modulith` exposes **module structure**, including boundaries and dependency relationships. Event counters reflect **event publishing activity**. The existence of an `EVENT_LISTENER` edge `payments → orders` does not prove any `OrderPlaced` event was published in the last 5 minutes.

Conversely, a counter increasing without the expected graph edge could indicate the event did not create the assumed dependency, module detection differs, or code runs outside the expected location. Verify exact packages/APIs and build versions before concluding an architectural violation.

### 10.3. Tracing provides a different level of detail

A sampled trace can include **spans for a specific execution**, complete with trace ID and timing. That is the right place to investigate a single request or listener. Aggregated counters reveal **frequency** and **trends**; traces reveal **path and duration of one execution sample**. Do not put trace IDs into metric tags solely to link the two data types.

Context propagation matters when event listeners run asynchronously: missing propagation can split traces while event counters keep incrementing normally.

## 11. Lab: designing tags for an order placement event

### 11.1. Context

A Spring Boot application has three application modules:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   └── OrderPlaced.java
├── inventory
│   └── InventoryService.java
└── payments
    └── PaymentListener.java
```

`orders` emits `OrderPlaced` after recording an order. Operations wants to track event volume by **module**, **event type**, and **sales channel**. An initial proposal suggests adding `orderId` and `customerId` as tags to look up individual orders.

The requirement is to **keep series counts under control** while supporting dashboards.

### Step 1 — Choose the right metric for each question

- Need **total events by module/event type**: use `module.events.published`.
- Need **OrderPlaced specifically by sales channel**: use the dedicated counter `module.events.published.orders.OrderPlaced` extended via a customizer.
- Need to know **which order failed and why**: use logs/traces/business state; do not add per-order IDs to metrics.

### Step 2 — Classify tags

| Proposed tag | Decision | Reason |
| --- | --- | --- |
| `module.identifier` | Keep default | Small module set |
| `module.name` | Keep default | Module display name |
| `module.event.type` | Keep on aggregated counter | Defined set of event classes |
| `sales.channel` | Safe to add for OrderPlaced | Only `web/mobile/pos` |
| `orderId` | Exclude from metrics | UUID nearly unique per event |
| `customerId` | Exclude from metrics | High cardinality, identifying data |
| `requestTimestamp` | Exclude from metrics | Nearly unique value |
| `eventOutcome` | Use only if source/meaning is clearly defined | Publication outcome differs from listener outcome |

### Step 3 — Estimate combination count

Suppose there are 3 modules, 4 event types, 3 channels, and 2 instances. Simple upper bound:

\[
3 \times 4 \times 3 \times 2 = 72
\]

In this lab, `sales.channel` is attached only to `OrderPlaced`'s dedicated counter; thus **do not multiply 3 channels across the entire aggregated counter** when estimating real series count. For `OrderPlaced`'s dedicated counter, with one source module and 3 channels across 2 instances, expect up to about `1 × 3 × 2 = 6` combinations (excluding other common tags).

### Step 4 — Test events on staging

Send three requests sequentially corresponding to `WEB`, `MOBILE`, `POS`. After each request:

```bash
curl -s http://localhost:8080/actuator/metrics/module.events.published
curl -s http://localhost:8080/actuator/metrics/module.events.published.orders.OrderPlaced
```

Verify the module identifier, event type, and `sales.channel`; observe increments on the same instance. If one request produces multiple publishes due to retries, the counter can increment with each recorded publish, not the count of “successful orders”.

### Step 5 — Check two design-flaw scenarios

**Scenario A:** A developer replaces `sales.channel` with `orderId` in `builder.tag(...)`. After thousands of orders, series count balloons rapidly. The fix is restoring a finite classification tag and using logs/traces to investigate individual orders.

**Scenario B:** A dashboard sums the aggregated counter and dedicated counter together. Total event volume appears abnormally high. The fix is picking a single source per calculation and grouping by the proper labels.

### Step 6 — Cross-check with architecture and traces

Check `/actuator/modulith` to confirm `orders` is detected accurately. To see how one `OrderPlaced` execution flows through `payments`'s listener, inspect traces and context propagation. Do not put `module.method` or trace IDs into default event publication counter tags.

### Step 7 — Document decisions

Record in operational documentation: metric names, tag keys, permitted value sets, owners, counter scope, sample queries, series limits, and verification steps for anomalies. This prevents event renames or module splits from silently breaking dashboards.

## 12. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| “Low-cardinality tag means short values.” | Cardinality depends on **the number of distinct values**, not character length |
| “3 tags means only 3 series.” | Series count depends on **combinations** of tag values and metric names |
| “Dedicated and aggregated counters share identical default tags.” | Aggregated counter has `module.event.type`; dedicated counter has two module tags by default |
| “`module.event.type` is always the simple class name.” | Check the actual value format in `availableTags` |
| “`module.name` is a user's name.” | It is the **application module's display name** |
| “`orderId` is needed to filter per order, so it's a good tag.” | Per-event IDs cause high cardinality; use traces/logs or business data queries |
| “Publish counter incremented = payment succeeded.” | The counter reflects only **a publish recorded by instrumentation** |
| “Prometheus keeps dots verbatim in metric and tag names.” | Exporters apply naming conventions; inspect live output |
| “Sum aggregated and dedicated counters to get event volume.” | Both families may represent **the same publish**; summing double-counts |
| “A tag marked high-cardinality in Observation is automatically safe in Counter.Builder.” | `Counter.Builder` registers tags directly; you must control value count yourself |
| “An enum tag stays safe forever.” | Monitor enum growth over time and its interaction with other tags |
| “Turning on `MeterFilter.deny()` fixed the issue.” | The filter can drop data; fix the tag source and monitor series growth |

## 13. Self-check questions

1. How does the cardinality of one tag differ from the actual number of series of a meter?
2. What are the three default low-cardinality tags of `module.events.published`?
3. Why does `module.events.published.orders.OrderPlaced` not need `module.event.type` as a default tag?
4. When querying `/actuator/metrics/module.events.published`, which field shows the **actual event type values** for filtering?
5. With 4 modules, 6 event types, and 3 channels, what does `4 × 6 × 3` tell you and what does it **not** tell you?
6. Why is `module.identifier` generally suitable as a tag while `orderId` generally is not?
7. Which counter family does `ModulithEventMetricsCustomizer` affect in typical usage?
8. To add `sales.channel=web/mobile/pos`, should you derive it from an enum or raw user-input text? Why?
9. What is the difference between `Observation.highCardinalityKeyValue(...)` and `Counter.Builder.tag(...)`?
10. When `module.events.published` increases, what have you proven about event listeners? What additional evidence is needed?
11. To compute publish rate per module in Prometheus, why use `rate(...)` instead of comparing two absolute counter values?
12. If backend series count jumps 100× after deployment, which tags and customizers should you inspect first?

## 14. Official references

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): the two event metric families, default low-cardinality keys, and `ModulithEventMetricsCustomizer`.
- [Spring Modulith — ModulithEventMetricsCustomizer API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html): extension point for customizing event metrics.
- [Spring Modulith — ModulithEventMetrics API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetrics.html): `customize(Class<T>, BiConsumer<T, Counter.Builder>)`.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): MeterRegistry, common tags, MeterFilter, Metrics endpoint, and `tag=KEY:VALUE` filtering.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): endpoint exposure, access, and security.
- [Micrometer — Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): low/high-cardinality key-values and observation lifecycle.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): handlers, conventions, filtering, and using tags with metrics.
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): capping tag cardinality and denying meters.
- [Prometheus — Querying Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): reading counters over time with `rate` and `increase`.

> **Takeaway:** Event metrics need tags detailed enough for analysis yet with a **controlled value set**. With Spring Modulith, the aggregated counter `module.events.published` has three default low-cardinality keys: `module.event.type`, `module.identifier`, and `module.name`; per-event counters have two module tags by default and can be extended via a customizer. Use tags for **event groups**, use traces/logs for **individual events**, and always verify actual exported data with Actuator and your monitoring backend.

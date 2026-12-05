# What Is Cardinality in Telemetry

## 1. Why Does Cardinality Matter for Spring Modulith?

In the **Cardinality** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, we learn how to use Spring Modulith to document **application module** boundaries and observe internal interactions within a Spring Boot application. The module graph and Actuator show how modules depend on one another; module spans, event metrics, and tracing provide visibility into runtime behavior. When collecting telemetry at scale, a key design question is: **how many kinds of information should be attached to metrics, traces, and logs?**

For example, the `order` module publishes `OrderPlaced`. Attaching `module.identifier=order` and `module.event.type=OrderPlaced` to a metric is generally useful, because the number of modules and event types in the codebase is bounded. However, if you attach `orderId=<UUID>` to a metric for every order, the number of distinct measurement series can grow with the total number of orders processed by the instance. This phenomenon is directly tied to **cardinality**.

**Learning Objectives**

1. Define cardinality for tags/labels, metrics, and time series.
2. Calculate or estimate the number of time series when combining multiple classification dimensions.
3. Distinguish low cardinality from high cardinality; understand why the same data may fit tracing but not metrics.
4. Identify the tags of Spring Modulith event metrics and module entry observations.
5. Use Micrometer `Observation`, `MeterRegistry`, `MeterFilter`, and Prometheus queries to prevent and diagnose cardinality growth.
6. Design a tag set that supports module architecture verification while keeping resource usage and data sensitivity under control.

## 2. What Is Cardinality?

In telemetry, **cardinality** is the number of **distinct values** that can appear in a field, or the number of distinct combinations used to identify measurement records. Its exact meaning depends on the observability signal.

For time-series **metrics**, each pair of **metric name + set of labels/tags and label values** defines a separate series. For example:

```text
shop_orders_total{module="order", channel="WEB"}   120
shop_orders_total{module="order", channel="STORE"}  35
shop_orders_total{module="payment", channel="WEB"}  90
```

These are **3 different time series**, even though all three share the metric name `shop_orders_total`. In a Prometheus system, each series also contains data samples over time.

### 2.1. Distinguishing Key, Value, Label Set, and Series

| Concept | Example | Related Cardinality |
| --- | --- | --- |
| **Metric name** | `module.events.published` | How many metric names are registered |
| **Tag/label key** | `module.identifier` | Name of a classification dimension |
| **Tag/label value** | `order`, `inventory`, `payment` | Distinct values of a key |
| **Label set** | `module=order, event=OrderPlaced` | A specific key-value combination |
| **Time series** | `module_events_published_total{module_identifier="order", ...}` | A distinct measurement series for one metric name and one label set |

The **cardinality of a tag** usually refers to its number of distinct values. For example, if `channel` only has `WEB`, `STORE`, `MOBILE`, then the cardinality of the `channel` tag is **3**. If `orderId` changes with every order, the cardinality of the `orderId` tag can grow without bound alongside business activity.

The **cardinality of a metric group** refers to the number of label set combinations actually created within the metric name or metric group under consideration. The two concepts are related but not identical: a `region` tag with 4 values and a `channel` tag with 3 values **do not guarantee** all 12 combinations exist; they only indicate the theoretical maximum if every combination occurs.

### 2.2. Counting Events vs. Counting Time Series

Suppose `module.events.published` has:

```text
{module.identifier="order", module.event.type="OrderPlaced"}     count=1000
{module.identifier="order", module.event.type="OrderCancelled"}  count=40
```

Here:

- There are **2 time series** of the aggregate counter (within the label set scope considered).
- The counter increment counts are **1,000** and **40**.
- The total number of publishes across both series is **1,040**, yet their cardinality remains **2**.

**Do not confuse `Counter.count()` with the number of series.** A counter can be incremented a million times and still be **one series** if its tag set never changes.

## 3. Why Do Multiple Tags Cause Exponential Series Growth?

Suppose the metric `http_server_requests_seconds_count` is categorized by:

| Tag | Hypothetical Number of Values |
| --- | ---: |
| `method` | 2: GET, POST |
| `status` | 3 groups |
| `uri` | 5 route patterns |
| `region` | 4 regions |

If every combination occurs, the number of series for **one time series family** is:

\[
2 \times 3 \times 5 \times 4 = 120
\]

If you add `customerId` with 10,000 distinct values and every combination occurs, the upper bound of combinations increases to:

\[
120 \times 10,000 = 1,200,000
\]

**The 1.2 million figure is an illustrative upper bound**, not an exact prediction: many customers may only use a single method/route/region. However, even if only a small fraction of combinations appear, a tag with nearly unique values per request can still generate a huge number of series.

```mermaid
flowchart LR
    A["method<br/>2 values"] --> E["Label set combinations"]
    B["status<br/>3 values"] --> E
    C["uri template<br/>5 values"] --> E
    D["region<br/>4 values"] --> E
    E --> F["Up to 120 series"]
    G["Add customerId<br/>10,000 values"] --> H["Up to 1,200,000 series"]
    F --> H
```

The general formula, when dimensions have value counts `c₁, c₂, ..., cₙ` respectively:

\[
\text{Max combinations} = \prod_{i=1}^{n} c_i
\]

The actual number of series depends on which combinations have been registered and still exist in the registry/backend. In multi-instance systems, there are also infrastructure labels such as `instance`, `job`, and `pod`; these further subdivide series. A **Histogram** also typically emits multiple additional series for bucket/count/sum, making the series count larger than the number of logical meters in the application.

### Distinguishing Cardinality from Sample Volume

Increasing the scrape frequency from 30 seconds to 10 seconds can increase **the number of data points over time**, without necessarily increasing **the number of distinct series**. Conversely, adding an `orderId` tag can sharply increase the number of series even when the scrape interval stays the same.

These are two different sources of cost: **many series** consume metadata/index/memory; **many samples** increase data ingestion and processing load. When analyzing a monitoring incident, both must be checked.

## 4. Low Cardinality and High Cardinality

A dimension is **low cardinality** when the number of values is controlled and relatively small compared to the system's telemetry budget. A dimension is **high cardinality** when there are very many values or the value set grows continuously with an unpredictable bound.

| Attribute | Example Values | Assessment |
| --- | --- | --- |
| `module.identifier` | `order`, `payment`, `inventory` | Usually low; finite number of modules |
| `module.event.type` | `OrderPlaced`, `PaymentCaptured` | Usually low if event types are managed in code |
| `channel` | `WEB`, `STORE`, `APP` | Low if backed by a finite enum |
| `payment.outcome` | `SUCCESS`, `DECLINED`, `FAILED` | Low if state set is fixed |
| `http.method` | `GET`, `POST`, `PUT`... | Low |
| `http.route` | `/orders/{orderId}` | Low if using a **route template**, not an expanded URL |
| `uri` with actual ID | `/orders/4e5...`, `/orders/8a1...` | High; each order can produce a new value |
| `orderId`, `userId` | Real UUID/ID | High; grows per entity/request |
| `traceId` or `requestId` | Nearly unique ID | Very high |
| `error.message` | Error string with dynamic values | Can be very high and risks leaking data |
| `tenantId` | Depends on the system | Can be low if few tenants, high if thousands of tenants |

**There is no absolute number** guaranteeing that any tag below a fixed threshold is safe. You must evaluate overall system scale, instance count, meter types, churn rate, and the budget your backend can sustain. A tag with 20 values might be fine for a counter; that same tag combined with several other dimensions and multiple histograms can create far more series than expected.

### Route Template vs. Raw URI

Compare:

```text
Avoid using as a metric label:
uri="/orders/3fda0a31-..."
uri="/orders/871b4c55-..."
uri="/orders/b6297ad1-..."

Use instead:
uri="/orders/{orderId}"
```

A route template preserves the information needed to measure latency per endpoint without creating a new series for every order. When an application has many dynamic routes that cannot be fully normalized, consider grouping them under `UNKNOWN` or another bounded value per framework conventions.

## 5. Cardinality Affects Metrics, Traces, and Logs Differently

Telemetry consists of multiple signal types. You should not apply the exact same tagging rule to all of them:

| Signal | Primary Observation Unit | How Does High Cardinality Affect It? |
| --- | --- | --- |
| **Metrics** | One time series per metric name + label set | Extra series consume memory, scrape/ingest/index resources, and increase query latency and storage cost |
| **Traces** | Spans and attributes of individual executions | Many-valued attributes can usually be recorded per span, though they still consume data volume, query/index cost, and require sensitive-data controls |
| **Logs** | Event records and structured fields | Can store specific IDs for investigation, though volume, indexing, access control, and personal data still require governance |

In **Micrometer Observation**, the framework distinguishes between `lowCardinalityKeyValue(...)` and `highCardinalityKeyValue(...)`. The standard meter handler **only converts low-cardinality key-values into metric tags**; high-cardinality key-values are intended for backends capable of handling per-record attributes, typically tracing.

That **does not mean tracing is free or should store everything**. A `traceId` or order ID can be useful for correlation, but you should not send secrets, personal data, or raw payloads to a trace backend without access controls and retention policies.

### Cost Also Includes Series Churn

A metric tagged with `requestId` can create a new series on every request, after which the old series stops receiving data. Not only the number of concurrently active series, but also **the rate at which new series are created** (churn) puts pressure on backend memory, indexing, and ingestion. Looking solely at active series count at a single point in time can miss this issue.

## 6. Low/High Cardinality in the Micrometer Observation API

Consider this Java snippet:

```java
package com.acme.shop.observability;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class OrderTiming {

    private final ObservationRegistry registry;

    public OrderTiming(ObservationRegistry registry) {
        this.registry = registry;
    }

    public void measure(String channel, String correlationRef, Runnable action) {
        // channel must be normalized to a finite set of values.
        String normalizedChannel = switch (channel) {
            case "WEB", "STORE", "APP" -> channel;
            default -> "OTHER";
        };

        Observation observation = Observation.createNotStarted(
                "shop.order.process", registry)
                .lowCardinalityKeyValue("channel", normalizedChannel)
                .highCardinalityKeyValue("correlation.ref", correlationRef);

        observation.observe(action);
    }
}
```

Explanation:

- The observation name `shop.order.process` is **fixed**, without appending `orderId` or user info.
- `channel` is whitelisted to `WEB`, `STORE`, `APP`, or `OTHER`, at most **4** values, making it suitable for metric grouping.
- `correlation.ref` is a technical value that can vary per request. Marking it high cardinality ensures the standard meter handler **does not turn it into a metric tag**. When an appropriate tracing handler is configured, this attribute can appear in span metadata.
- `observation.observe(action)` manages the Micrometer start/scope/error/stop lifecycle. Action code should carry its own business semantics, while instrumentation only observes.

**Caution with `correlationRef`:** Only pass non-sensitive identifiers that are approved for traces; using a random technical ID does not make it public data. Do not pass emails, access tokens, or payment payloads in this key.

### Why Not Use `lowCardinalityKeyValue("orderId", orderId)`?

Because Micrometer will treat it as a valid metric dimension when the meter handler converts the observation into a timer/counter. With every new order, the label set changes:

```text
shop_order_process_seconds_count{channel="WEB",orderId="order-001"} ...
shop_order_process_seconds_count{channel="WEB",orderId="order-002"} ...
shop_order_process_seconds_count{channel="WEB",orderId="order-003"} ...
...
```

A tag named `orderId` is not inherently bad; the problem lies in its **virtually unbounded set of values**. The right way to inspect a specific order is to look it up via logs or traces with proper access control, and use metrics to evaluate load/latency across normalized groups.

## 7. Cardinality in Spring Modulith Event Metrics

Spring Modulith provides counters to observe domain events:

1. `module.events.published` — aggregate counter for published events.
2. `module.events.published.$moduleIdentifier.$simpleEventTypeName` — per-event-type counter within each module.

Tags on the aggregate counter include `module.event.type`, `module.identifier`, and `module.name`. Per-event counters include module tags and can be enriched with business tags via `ModulithEventMetricsCustomizer`.

### 7.1. Example Series Count in an Application

Suppose there are three modules and the following events:

| Module | Event Types |
| --- | --- |
| `order` | `OrderPlaced`, `OrderCancelled` |
| `payment` | `PaymentAuthorized`, `PaymentFailed` |
| `inventory` | `StockReserved` |

If each module/event type creates exactly one `module.identifier` / `module.event.type` tag set with no other dimensions, the aggregate counter has **5 series**. Having 10, 1,000, or 1 million event publications **does not increase the series count** as long as the tags for each series remain unchanged.

The two different counters should not be summed directly to calculate total publishes: the aggregate counter and the per-event counter can both reflect the same publications at two levels of granularity.

### 7.2. Customizing with Bounded Business Tags

Suppose `OrderPlaced` has a `SalesChannel` enum:

```java
package com.acme.shop.order;

import java.util.UUID;

public enum SalesChannel { WEB, STORE, APP }

public record OrderPlaced(UUID orderId, SalesChannel channel) {}
```

In real Java code, each top-level `public` type must reside in its own `.java` file. The snippet above combines them to illustrate the data model.

If you want to analyze event volume by sales channel, you can add a tag **only for the dedicated `OrderPlaced` metric**:

```java
// com/acme/shop/observability/EventMetricConfiguration.java
package com.acme.shop.observability;

import com.acme.shop.order.OrderPlaced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration(proxyBeanMethods = false)
class EventMetricConfiguration {

    @Bean
    ModulithEventMetricsCustomizer orderPlacedCustomizer() {
        return metrics -> metrics.customize(
                OrderPlaced.class,
                (event, builder) ->
                        builder.tag("channel", event.channel().name()));
    }
}
```

The `channel` tag has exactly 3 values when the enum is controlled. Thus, the dedicated counter for `OrderPlaced` can have at most **3 series by channel** for each set of other module tags. `OrderPlaced` contains `orderId`, but `orderId` is not attached as a metric tag.

This customization requires Spring Modulith's observability API on the compile classpath and appropriate runtime instrumentation. The example is solely to illustrate tag selection; **it does not imply a listener processed the event successfully**. The `module.events.published` counter measures publication time, whereas processing status requires checking listeners, the Event Publication Registry, or dedicated metrics.

### 7.3. When Adding Unsafe Tags

Do not write:

```java
// ANTI-PATTERN — strictly avoid in production metrics.
(event, builder) ->
        builder.tag("orderId", event.orderId().toString())
```

If each `OrderPlaced` carries a new `orderId`, nearly every ID creates a new meter series. After one million orders, the number of registered series can become massive even when the application has only **one event type**.

**Alternative design:** Keep `channel`, `payment.method`, `outcome`, or other bounded business dimensions. If you need to look up a specific order, record `orderId` securely in logs/traces or query business data stores rather than putting it into metric labels.

## 8. Module Spans: Why Is `module.method` High Cardinality?

Spring Modulith attaches metadata to module entry observations/spans, notably:

| Attribute | Role | Cardinality by Convention |
| --- | --- | --- |
| `module.identifier` | Application module ID | Low |
| `module.name` | Display name of the module | Low |
| `module.invocation-type` | Invocation kind, e.g., bean/event listener | Low |
| `module.method` | Method executed at module entry | **High** |

`module.method` is a **high-cardinality observation key** per Modulith's convention. A module can expose many API methods, and across time and application versions, many distinct method values can appear. Therefore, method-level attributes should be inspected in **traces** to investigate calls, rather than turning them into metric tags for every operation by default.

Example:

```text
trace A:
  module.identifier = "payment"
  module.invocation-type = "bean"
  module.method = "PaymentOperations.authorize"

trace B:
  module.identifier = "payment"
  module.invocation-type = "bean"
  module.method = "PaymentOperations.capture"
```

In the module graph, both methods still belong to the `payment` module. On aggregate metrics, prefer `module.identifier=payment` to track module health/throughput. In traces, `module.method` helps pinpoint the specific slow entry point.

**Do not assume** that the `module.method` value will always be formatted exactly like the example: it depends on the observation convention and Spring Modulith version. To query accurately, inspect the actual span attributes in your backend.

## 9. Inspecting Cardinality in MeterRegistry

Micrometer `MeterRegistry` manages meters with their names and corresponding tag sets. To diagnose cardinality, **count meters by name**, do not sum `Counter.count()`.

```java
package com.acme.shop.observability;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import org.springframework.stereotype.Component;

@Component
public class MetricCardinalityInspector {

    private final MeterRegistry registry;

    public MetricCardinalityInspector(MeterRegistry registry) {
        this.registry = registry;
    }

    // Each Meter ID is a meter name + corresponding tag set in the registry.
    public Map<String, Long> metersPerName() {
        return registry.getMeters().stream()
                .collect(Collectors.groupingBy(
                        meter -> meter.getId().getName(),
                        Collectors.counting()));
    }

    // List of metrics currently having the most Meter IDs.
    public List<Map.Entry<String, Long>> largestMeterFamilies(int limit) {
        return metersPerName().entrySet().stream()
                .sorted(Map.Entry.<String, Long>comparingByValue(
                        Comparator.reverseOrder()))
                .limit(limit)
                .toList();
    }

    // Count series of the Modulith aggregate counter in the current registry.
    public int countPublishedEventSeries() {
        return registry.find("module.events.published")
                .counters()
                .size();
    }

    // Inspect actual tags of each series instead of guessing names/values.
    public List<Meter.Id> publishedEventMeterIds() {
        return registry.find("module.events.published")
                .counters()
                .stream()
                .map(Counter::getId)
                .toList();
    }
}
```

Points to keep in mind when reading the results:

- `registry.getMeters()` lists the **registered meter IDs** in the registry used by the application, not every historical series that has ever existed in Prometheus.
- `countPublishedEventSeries()` counts existing `Counter` instances named `module.events.published`, **not the number of publishes**.
- `Counter#count()` is the measured counter value, typically incremented each time the metric is recorded.
- For a `Timer` or `DistributionSummary` configured with histograms, **one logical meter** can emit multiple series in the backend (bucket, sum, count, etc.). Thus, the meter ID count **does not always equal** the Prometheus time series count.
- If a `CompositeMeterRegistry` or multiple registries/backends are present, the observed meter count depends on the injected registry and export configuration.

This is a **read-only diagnostic** tool. Do not create meters with `registry.counter(name)` just to check existence, as that call can register a new meter with wrong or missing tags.

### Reading Counter Values Separately

To verify the difference between cardinality and value:

```java
var counters = registry.find("module.events.published").counters();

int numberOfSeries = counters.size();
double totalPublished = counters.stream()
        .mapToDouble(Counter::count)
        .sum();
```

`numberOfSeries` is the number of counter series in the current registry. `totalPublished` is the **sum of Counter values** across those series, describing how many publications were recorded within their scope. The two measurements answer two different questions.

## 10. Reading Cardinality from Actuator and Prometheus

If Spring Boot Actuator is enabled, you can expose endpoints for diagnostics in a **secured environment**:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
```

`/actuator/prometheus` requires `micrometer-registry-prometheus` at runtime. Depending on operational requirements, protect endpoints with authentication/authorization and network restrictions.

### 10.1. Actuator

```bash
curl -s http://localhost:8080/actuator/metrics
curl -s http://localhost:8080/actuator/metrics/module.events.published
```

The `/actuator/metrics` endpoint displays metric names, measurements, and `availableTags`. This is how you identify which tags/values are appearing. However, an aggregated response may **sum across multiple series of the same name**, so do not use a metric's `COUNT` to deduce how many series exist.

### 10.2. Prometheus

Micrometer/Prometheus typically normalizes dot-separated meter names to underscores and appends `_total` to counters. Illustrative output:

```text
module_events_published_total{module_identifier="order",module_event_type="OrderPlaced",module_name="Order"} 120
module_events_published_total{module_identifier="order",module_event_type="OrderCancelled",module_name="Order"} 6
```

With a series name **verified on the backend**, you can run:

```promql
# Number of matching series at the time of the query.
count(module_events_published_total)
```

```promql
# Count series by application module.
count by (module_identifier) (module_events_published_total)
```

```promql
# This is the publish rate per module, NOT cardinality.
sum by (module_identifier) (
  rate(module_events_published_total[5m])
)
```

**Explanation:**

- `count(metric)` counts the number of series in an instant vector that exist and match the query at that moment.
- `count by (...)` groups series counts by label.
- `rate(counter[5m])` measures the counter's rate of increase per second; it does not count label sets.
- An instant vector does not reveal all series that have ever existed or churned over multiple days. To investigate churn/historical series, also consult storage metrics or Prometheus/backend TSDB diagnostics.

Do not copy `module_events_published_total` verbatim if your exporter/version outputs a different name. Check `/actuator/prometheus` or the metric explorer first and adjust the PromQL accordingly.

### 10.3. Why Might Series Count Be Higher Than Calculated at the Source?

Suppose each Spring Boot instance has 5 event counter series. When Prometheus scrapes 8 different instances, the `instance` label distinguishes each source, so that alone can produce **40 series**. If the backend also attaches `environment`, `cluster`, `namespace`, or other infrastructure labels, each extra dimension must be factored in. Histogram metrics also emit multiple buckets and `_count`/`_sum` series, making it even more important to distinguish meter ID count from exported series count.

## 11. Preventing Cardinality Explosion by Design and with MeterFilter

The best remedy is to **reduce dimensions that lack meaningful aggregation** right where telemetry is created:

1. Only add tags that answer a real operational question (by module, outcome, channel, route template).
2. Use enums/whitelists/mappings for uncontrolled values, such as `OTHER` or `UNKNOWN`.
3. Use route templates instead of full URLs; record exception types rather than messages containing dynamic data.
4. Put specific IDs into access-controlled traces/logs, not into metric tags.
5. Control series growth when adding each new tag by maintaining a **cardinality budget** for critical metrics.

### 11.1. Safe Counter Example

```java
package com.acme.shop.observability;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderOutcomeMetrics {

    private final MeterRegistry registry;

    public OrderOutcomeMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(String outcome) {
        String safeOutcome = switch (outcome) {
            case "SUCCESS", "REJECTED", "FAILED" -> outcome;
            default -> "OTHER";
        };

        Counter.builder("shop.order.outcomes")
                .description("Number of recorded order processing outcomes")
                .tag("module", "order")
                .tag("outcome", safeOutcome)
                .register(registry)
                .increment();
    }
}
```

In this example, `outcome` has at most **4** values. `register(registry)` retrieves the existing meter with the same ID rather than creating a new series when `outcome` matches a previous value. This counter measures **the point where the code calls `record`**, so it must be invoked at the right business step (after the outcome is known) for `SUCCESS/FAILED` semantics to be reliable. It **does not replace** Spring Modulith's `module.events.published`.

### 11.2. MeterFilter for Defensive Limits

Micrometer supports `MeterFilter.maximumAllowableTags(...)`. This serves as a guardrail **when tag sources cannot be fully controlled**, not as a fix for poorly designed telemetry semantics.

```java
package com.acme.shop.observability;

import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class MeterCardinalityGuardConfiguration {

    @Bean
    MeterFilter limitOrderOutcomeValues() {
        return MeterFilter.maximumAllowableTags(
                "shop.order.",        // Meter name prefix to protect.
                "outcome",            // Tag key being capped.
                8,                    // Maximum of 8 distinct values.
                MeterFilter.deny()); // Deny registration of meters exceeding the threshold.
    }
}
```

When Spring Boot picks up the `MeterFilter` bean and applies it to the registry, new meters exceeding the limit may be **denied registration**. As a result, **metric data may be lost** for subsequent values, even though the business application continues running. Therefore, monitor denied signals and fix the tag source; do not treat this as a standalone solution.

Note: `maximumAllowableTags` limits **the number of values for one tag across meters matching the prefix**, not the total capacity of the backend. It does not evict already existing series, and it does not guard against code injecting dynamic IDs into the **metric name** instead of a tag.

### 11.3. HighCardinalityTagsDetector

Micrometer also provides `HighCardinalityTagsDetector` to detect signs that a meter name has **too many Meter IDs**. The detector is useful for alerting on issues at runtime, but its output must be interpreted carefully:

- Many meters sharing a name **may** indicate high tag cardinality.
- The detector does not directly prove which tag is the cause.
- If the application creates **different metric names per request ID**, counting meters per shared name may **fail to detect** the problem.

Combine the detector with per-name meter counts in `MeterRegistry`, inspection of tag keys/values, and backend TSDB metrics.

## 12. Workflow for Handling Abnormal Metric Growth

Suppose that after a deployment, series count in the backend spikes rapidly, Prometheus memory grows, and the `order` module dashboard becomes slow.

| Step | How to Check | What to Look For |
| --- | --- | --- |
| 1 | Compare series count per metric name before/after deploy | Which metric has an abnormal series growth rate |
| 2 | Inspect tag keys and a sample of actual tag values | `orderId`, `userId`, expanded `uri`, `error.message`, or dynamic IDs |
| 3 | Review instrumentation changes | Newly added tags in `ModulithEventMetricsCustomizer`, `ObservationConvention`, or manual `Counter.builder(...)` |
| 4 | Use `MeterRegistry` to count meter IDs by name | Whether the issue originates in the app registry or multiplies via instances/buckets |
| 5 | Recalculate cardinality per dimension | Theoretical combination ceiling and actual observed scale |
| 6 | Normalize tags or remove unnecessary dimensions | Move IDs to traces/logs, use enums/route templates |
| 7 | Set alert thresholds and fallback filters | Prevent regressions after future deployments |
| 8 | Re-verify dashboards and alerts | Whether they still meet observability goals without losing critical signals |

**Be careful when fixing:** Renaming tags or collapsing tag values affects existing PromQL queries, dashboards, and alerts. Related queries must be updated; schema changes in a measurement system usually require a proper migration plan.

### Quick Reasoning Example

A system has:

```text
module.events.published.order.OrderPlaced{channel="WEB"}     150
module.events.published.order.OrderPlaced{channel="STORE"}    25
```

These two series can remain stable across one million publishes. If you add `orderId` to each series, you can create a new series per order — that is a cardinality problem; **having many orders is not a bug**, rather **improper tag design** makes the observability system hard to scale.

## 13. Common Misconceptions

| Statement | True/False | Explanation |
| --- | --- | --- |
| “A counter reaching one million means there are one million series.” | **False** | Counter value and series count are independent quantities |
| “Only the number of tag keys determines cardinality.” | **False** | The set of **values** and value combinations determine the number of series |
| “A tag with only 10 values is always safe.” | **Not necessarily** | It also depends on other tags, instance count, and metric type |
| “Cardinality is only a Prometheus issue.” | **False** | It also affects the JVM registry, other metric backends, and index/query costs |
| “High-cardinality metadata cannot be used anywhere.” | **False** | It can be appropriate in traces/logs when properly governed |
| “Making an ID a high-cardinality key on Observation still grows metrics.” | **Usually false with the standard meter handler** | The Micrometer meter handler uses low-cardinality keys; high keys are not added to metric tags |
| “You can use `orderId` as the metric name instead of a tag.” | **Bad design** | Creates uncontrolled numbers of meter names; name-based detectors may miss it |
| “Having 5 modules in the module graph means only 5 metric series.” | **False** | Event types, tags, instances, and meter families create additional series |
| “`module.method` must be a low-cardinality tag to find slow methods.” | **False** | Per Modulith it is a high-cardinality observation key; find slow methods via traces, while metrics need dedicated conventions |
| “MeterFilter completely solves every cardinality explosion.” | **False** | Filters are fallback limits that can drop metrics and do not fix the underlying source design |

## 14. Practice Exercises

### Exercise 1 — Calculate Cardinality

An application has a metric `shop_checkout_duration` with the tags:

- `module`: 4 values.
- `outcome`: 3 values.
- `channel`: 2 values.
- `region`: 3 values.

**Question:** If every combination occurs, what is the maximum number of label sets for one series family? If `orderId` with 20,000 distinct values is added, what does the theoretical combination upper bound become?

**Answer:** `4 × 3 × 2 × 3 = 72` combinations; adding the ID: `72 × 20,000 = 1,440,000` maximum combinations. The actual count is lower when not all combinations occur.

### Exercise 2 — Choose Where to Store Information

The system publishes `OrderPlaced(orderId, channel)`. You want to (a) view throughput by channel, (b) trace a specific failed order, (c) see which module calls `payment`.

**Suggested Answer:** (a) `module.events.published` metric / custom metric with a bounded `channel` tag; (b) secured trace/log or business data query to correlate `orderId`; (c) module graph for static dependencies and module entry spans to identify actual invocations.

### Exercise 3 — Read MeterRegistry

Suppose `registry.find("module.events.published").counters()` returns three counters with `count()` equal to 10, 200, and 30 respectively.

**Question:** What is the cardinality of this counter family in this registry? What is the total counter value?

**Answer:** **3 meter series** and **240** counter increments across those series, assuming each relevant publication increments by one unit.

### Exercise 4 — Diagnose a Tag Causing Series Explosion

After a deployment, you see:

```text
shop_payment_requests_total{status="SUCCESS",paymentId="p-00001"} 1
shop_payment_requests_total{status="SUCCESS",paymentId="p-00002"} 1
shop_payment_requests_total{status="SUCCESS",paymentId="p-00003"} 1
...
```

**Task:** Identify the risk, a remediation design, and a post-fix verification check.

**Suggested Answer:** `paymentId` has nearly unique values → series count grows with the number of payments. Remove this tag and keep `status` within an enum set; move `paymentId` into access-controlled traces/logs. After the fix, re-measure `count(shop_payment_requests_total)` and verify that `rate(...[5m])` queries by status remain useful.

## 15. Takeaways

**Cardinality in metrics is the number of metric-name and tag-value set combinations that produce distinct time series.** Pay close attention to **the number of distinct values per tag** and the multiplicative effect when combining dimensions. A counter can increment millions of times while remaining a single series; conversely, a single metric carrying a per-request ID can generate an enormous number of series.

With Spring Modulith, use `module.identifier`, `module.name`, `module.event.type`, and **bounded** business tags for event metrics. Use `module.method` and detailed metadata in traces to inspect execution; use secured logs/traces for order identifiers and correlation. Micrometer `Observation` separates low/high cardinality, `MeterRegistry` helps inspect meter IDs, and `MeterFilter` plus detectors help guard and alert when limits are exceeded. Combining signals properly preserves architecture verification value without turning the monitoring stack into a new bottleneck.

## References

1. [Micrometer – Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): low/high cardinality, Observation lifecycle, and attaching key-values.
2. [Micrometer – Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): meter handler using low-cardinality tags, handling Observation.Context.
3. [Micrometer – High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html): cardinality explosion, detecting abnormal meter families, and `MeterFilter.maximumAllowableTags`.
4. [Micrometer – Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): limiting/transforming meter names and tags.
5. [Spring Modulith – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module entry span tags, event metrics, and `ModulithEventMetricsCustomizer`.
6. [Prometheus – Data Model](https://prometheus.io/docs/concepts/data_model/): metric names, labels, and how series are identified.
7. [Prometheus – Metric and Label Naming](https://prometheus.io/docs/practices/naming/): label guidelines and warnings on high-cardinality label values.
8. [Prometheus – Instrumentation](https://prometheus.io/docs/practices/instrumentation/): label set costs and cardinality control.

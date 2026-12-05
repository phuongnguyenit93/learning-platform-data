# High Cardinality and Limits in Metrics

## 1. Why Is Cardinality an Observability Architecture Problem?

In a Spring Boot system organized with **Spring Modulith**, suppose the `order` module publishes `OrderPlaced` and the `inventory` module handles that event. Operations wants to know how many events are published per minute, the listener failure rate, and which module causes latency. These questions are a great fit for **metrics**.

A developer adds an `order_id` label to a counter to “make it easy to filter by order.” When hundreds of thousands of new orders arrive each day, the number of time series can grow nearly linearly with order volume, even though the application defines only **one** counter name. This can fill registry memory, increase data collection overhead, and cause the metrics backend to consume excessive resources.

This problem is called **high cardinality**: a label dimension has too many distinct values or a value set that is not bounded in a controlled way. In the **Cardinality** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**, we learn how to keep metrics lean enough for long-term monitoring while using tracing, logs, and context propagation when investigating a specific transaction.

After this lesson, you will be able to:

- Explain the cardinality of a tag and the time series count of a metric, including the impact of combining multiple labels.
- Distinguish low-cardinality labels from high-cardinality data in Micrometer Observation.
- Choose safe labels for Spring Modulith module spans, event metrics, and listener metrics.
- Estimate a time series budget; understand the difference between a Micrometer `Meter` and the Prometheus series it exports.
- Normalize label values in the application, use `MeterFilter` as a defensive layer, and check cardinality growth after deployment.

## 2. Key Concepts to Know

### 2.1. Metric, Tag, and Time Series

A Micrometer meter has a name and a set of `key=value` pairs called **tags**. For example:

```text
Metric name:  shop.inventory.reservation
Tags:         module=inventory, outcome=success, region=ap-southeast-1
```

When exported to Prometheus, names and tags are converted into registry-compatible names/labels. A counter might appear as:

```promql
shop_inventory_reservation_total{
  module="inventory",
  outcome="success",
  region="ap-southeast-1",
  job="shop",
  instance="shop-1"
}
```

In Prometheus, **a time series is identified by the metric name and the complete set of label values**. Changing `outcome` or `instance` creates a different series. In Micrometer, meters are registered by `Meter.Id`, consisting of name and tags, before being exported into specific series types.

Do not confuse “one counter in code” with “only one time series.” The same `Counter.builder(...)` call can create many meters if each invocation registers it with a different tag set.

### 2.2. Cardinality Is the Number of Distinct Values in a Dimension

| Label or Data | Expected Cardinality | Should It Be a Metric Tag? | Reason |
| --- | --- | --- | --- |
| `module.identifier` | Finite number of modules | Yes | Convenient for aggregating along application boundaries |
| `module.event.type` | Number of domain event types in code | Usually yes | Event types are fixed by the application model |
| `outcome=success/failure/duplicate` | 3 | Yes | Small enum set |
| `region` | A few deployment regions | Yes, after normalization | Value count is bounded |
| `http.method` | A handful of HTTP methods | Yes | Finite value set |
| `http.route=/orders/{id}` | Number of route templates | Yes | Does not carry actual ID values |
| `order_id`, `event_id`, `request_id` | Nearly equal to transaction/request volume | No | Value set grows with traffic |
| `trace_id`, `span_id` | Very large | No | Every trace/span has a distinct identifier |
| Email, user ID, token | Very large, potentially sensitive | No | Performance and personal data risks |
| Full URL `/orders/4f7...` | Grows per resource | No | Must be replaced by a route template if used |
| Exception message, SQL, event payload | Virtually unbounded | No | Easily contains IDs, variable text, and sensitive info |

**Low cardinality** does not mean the value count must equal a fixed constant. It means the value set is **small, predictable, and practically bounded** relative to the metrics budget. A label with a thousand values can still be too large when multiplied across other dimensions. Even a label that looks like a “status” becomes high cardinality if it contains raw error text or free-form input.

## 3. Why Can Cardinality Grow Exponentially?

For a metric name with relatively independent dimensions, the maximum number of combinations is approximately:

\[
S_{\mathrm{meter}} \le \prod_{i=1}^{n} c_i
\]

where `c_i` is the number of possible values for the `i`-th label dimension. The “less than or equal to” sign reflects the fact that **not every combination necessarily occurs**.

Suppose a listener metric has:

| Dimension | Hypothetical Value Count |
| --- | ---: |
| `module` | 12 |
| `event_type` | 20 |
| `outcome` | 3 |
| `region` | 4 |
| **Max combinations per deployment group** | **2,880** |

If Prometheus scrapes **6 instances** with distinct `instance` labels, the maximum number of series for a single counter can reach around **17,280** before accounting for additional labels. This is an illustrative figure, not a default threshold of Prometheus or Spring Modulith.

If `region` (4 values) is replaced by `order_id` with 100,000 values, the theoretical limit becomes:

\[
12 \times 20 \times 3 \times 100{.}000
=72{.}000{.}000
\]

Not all of these combinations will exist; yet simply having each `order_id` spawn a new series is already enough to cause trouble.

### 3.1. Meters and Time Series Are Not Necessarily One-to-One

A **counter** typically exports one value series per label combination per instance. A **timer** can emit multiple series from the same meter:

- Call count (`_count`).
- Total duration (`_sum`).
- Histogram `_bucket` series if histograms are enabled.
- Other auxiliary series, depending on meter type, registry, and configuration.

For example, if a Prometheus histogram is configured with **12 finite bucket boundaries**, each label combination can emit **13 bucket series** (including the `+Inf` bucket), plus at least `_sum` and `_count`, i.e. roughly **15 series**. Multiplied by the 17,280 combinations in the example above, the histogram alone could reach around **259,200 series**. The actual count depends on the histogram setup, additional labels, observed values, and exporter implementation.

**Engineering conclusion:** a series budget must factor in dimensions, instance count, and metric type; simply counting lines of code declaring `Timer` or `Counter` is insufficient.

### 3.2. Load Increases Appear Across Multiple Layers

```mermaid
flowchart LR
    A["Unbounded tag values"] --> B["Many Meter.Id instances in JVM"]
    B --> C["Higher memory / registry overhead"]
    B --> D["More series at scrape endpoint"]
    D --> E["Higher ingestion and storage volume"]
    E --> F["Heavier queries, dashboards, alerts"]
```

Depending on the registry and metrics backend, consequences can include:

1. The JVM retains many meters, consuming memory and CPU for registry lookups/iteration.
2. Larger scrape responses increase bandwidth and scrape duration.
3. The TSDB must store more label sets and samples, expanding index size.
4. PromQL group-by or regex matches over large series sets become heavy.
5. Unstable alerts or higher observability platform quotas/costs.

These issues can occur even when each counter only increments **once** over an instance's lifetime: meters are still created for each distinct tag set. When the application stops emitting a value, the meter does not immediately vanish from the registry or from historical backend data.

## 4. Cardinality in Spring Modulith

Spring Modulith provides observability for application modules, including module invocation spans and domain event publication counters. You must distinguish **framework-provided tags** from **custom business tags**.

### 4.1. Event Publication Counters

Spring Modulith documentation describes:

| Meter | Meaning |
| --- | --- |
| `module.events.published` | Aggregate counter of domain event publications |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Per-module and per-event-type counter |

The **low-cardinality keys** on the aggregate meter are:

- `module.identifier`: module identifier.
- `module.name`: module name.
- `module.event.type`: event type.

Per-event meters carry `module.identifier` and `module.name`. The number of modules and event types is usually determined by source code and therefore relatively bounded; this works well for dashboards.

**Warning:** Spring Modulith provides `ModulithEventMetricsCustomizer` to add tags to per-event counters. If you customize using `event.getOrderId().toString()` or `event.getUserEmail()`, you introduce high-cardinality data into metrics even though the default tags are safe.

An example customization idea to avoid:

```java
// DO NOT DO THIS: every distinct orderId can create a new meter/series.
metrics.customize(OrderPlaced.class, (event, counter) -> {
    counter.tags("order_id", event.orderId().toString());
});
```

Assume this snippet sits inside a configuration using a customizer API compatible with the project's Spring Modulith version. Its purpose is solely to show a **cardinality mistake**, not a recommended configuration.

Replace it with labels that have bounded value sets, such as `channel=web/partner/other`, `priority=normal/urgent`, or `event_schema=v1/v2`. Even those tags still need budget management.

### 4.2. Module Spans Are Not Per-Request Metrics

Spring Modulith can instrument calls crossing Spring components in a module's API. Module spans carry attributes such as:

| Attribute | Example |
| --- | --- |
| `module.identifier` | `inventory` |
| `module.name` | `Inventory` |
| `module.invocation-type` | `bean` or `event listener` |
| `module.method` | Invoked method |

The set of modules/methods is finite per codebase, yet that **does not mean every span attribute should become a metric label**. Module spans let you inspect an individual interaction when tracing is enabled; an aggregate metric suite should only carry enough dimensions to monitor overall system health.

The **module graph** describes static dependencies; `module.events.published` describes event emission behavior; traces describe observed calls in a single transaction. Do not add UUIDs to metrics just to bridge these three data sources.

## 5. Low and High Cardinality in the Micrometer Observation API

Micrometer Observation supports separate declarations:

```java
Observation.createNotStarted("shop.order.place", observationRegistry)
    .lowCardinalityKeyValue("channel", "web")
    .highCardinalityKeyValue("order.id", orderId.toString())
    .observe(() -> placeOrder(orderId));
```

Where:

- `shop.order.place` is a **stable observation name** for the entire operation type.
- `channel=web` has a small value set so it is a low-cardinality key-value; the meter handler uses it as a metric tag.
- `order.id` has very many values so it is declared high cardinality; **the default meter handler does not add it to metric tags**.
- When a tracing handler is configured, high-cardinality key-values **may** be recorded as span attributes, depending on instrumentation and exporter settings.

Classifying something as high cardinality in the Observation API **does not make IDs unconditionally safe**. Trace storage also incurs costs, privacy considerations, and retention constraints. If an order ID can link to sensitive data, apply appropriate data policies or omit it.

### 5.1. Difference Between Metrics and Traces

| Question | Appropriate Data Source | Labels/Attributes |
| --- | --- | --- |
| “Has the inventory error rate increased over the last 5 minutes?” | Metrics | `module=inventory`, `outcome=failure` |
| “Which event type is firing the most?” | Event metrics | `module.event.type` |
| “Which modules did this specific request pass through?” | Trace | Trace ID, span ID, module spans |
| “Why was order X slow?” | Trace + correlated logs | Correlation/order ID may be used where permitted |
| “Which dependency between modules is invalid?” | Module graph + `ApplicationModules.verify()` | Static dependency analysis from code |

A trace dropped by sampling can still contribute to aggregate metrics. Do not add `trace_id` to Prometheus just because a trace for a single request was sampled out.

### 5.2. Avoid Putting IDs Directly in Metric Names

Even with no tags at all, the following naming pattern still causes an explosion:

```java
// DO NOT DO THIS:
Counter.builder("shop.order.placed." + orderId)
    .register(registry)
    .increment();
```

A new metric name is created for every new order ID. Limits on the number of **tag** values do not automatically catch cardinality bugs embedded in the **metric name**. Use a stable name:

```java
Counter.builder("shop.order.placed")
    .tag("channel", "web")
    .register(registry)
    .increment();
```

Once names and tags are used in dashboards and alerts, treat them as a **data contract** requiring change management.

## 6. Designing Metrics with Enums and Value Normalization

An effective strategy is defining tag value sets directly in code and never accepting free-form text from requests.

Suppose `inventory` needs to count **listener processing attempts** and categorize outcomes. Example:

```java
package com.example.shop.inventory;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.Locale;
import org.springframework.stereotype.Component;

@Component
public class InventoryEventMetrics {

    public enum EventKind {
        ORDER_PLACED,
        PAYMENT_CAPTURED
    }

    public enum Outcome {
        SUCCESS,
        FAILURE,
        DUPLICATE
    }

    private final MeterRegistry registry;

    public InventoryEventMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(EventKind event, Outcome outcome) {
        Counter.builder("shop.inventory.listener.attempts")
            .description("Number of listener processing attempts")
            .tag("event_type", event.name().toLowerCase(Locale.ROOT))
            .tag("outcome", outcome.name().toLowerCase(Locale.ROOT))
            .register(registry)
            .increment();
    }
}
```

In this example:

- `event_type` has at most 2 values.
- `outcome` has at most 3 values.
- With no other tags, a single instance needs at most **6 combinations** for this counter name.
- `eventId`, `orderId`, and `traceId` never enter tags.

These enums are intentionally **not dynamically generated from payloads**. For externally supplied event names, map unknown values to `other` or reject the request at the validation layer before recording metrics. Calling `Counter.builder(...)` on each invocation does not necessarily create a new meter if name/tags match: the registry normally returns the already-registered meter. However, if a tag contains a new ID, each distinct tag set becomes a new meter.

### 6.1. Which Operational Signals Need Dedicated Metrics?

For retried events, you can measure:

| Proposed Metric | Allowed Labels | Proper Interpretation |
| --- | --- | --- |
| `shop.inventory.listener.attempts` | `event_type`, `outcome` | Counts handler invocations, including retries |
| `shop.inventory.listener.duration` | `event_type`, `outcome` | Timer for processing duration |
| `shop.inventory.publication.backlog` | `state` with finite state set | Gauge read from publication registry if the app exposes a reader |
| `shop.order.placed` | `channel` | Business-defined counter, not inherently identical to DB commit success |

Do not use `event_id` as a label to distinguish retries. When you need to investigate a specific event, store its ID in logs/traces or query the Event Publication Registry; metrics express **aggregate trends**.

## 7. Preventing Risk with MeterFilter

Micrometer provides `MeterFilter` to transform, accept, or deny meters at registration time. Two notable utilities:

- `MeterFilter.maximumAllowableTags(meterNamePrefix, tagKey, maximumTagValues, onMaxReached)`: caps the number of distinct values for **one tag** on matching metric names.
- `MeterFilter.maximumAllowableMetrics(maximumTimeSeries)`: blocks registering additional meters beyond a registry-wide threshold, without distinguishing critical from non-critical business meters.

In Spring Boot, you can declare `MeterFilter` instances as Spring beans to apply them to the Boot-managed registry:

```java
package com.example.shop.config;

import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class MetricsCardinalityGuard {

    @Bean
    MeterFilter limitInventoryEventTypes() {
        return MeterFilter.maximumAllowableTags(
            "shop.inventory.listener.attempts",
            "event_type",
            10,
            MeterFilter.deny()
        );
    }

    @Bean
    MeterFilter denyIdentifiersAsTags() {
        return MeterFilter.deny(id ->
            id.getTag("order_id") != null
                || id.getTag("event_id") != null
                || id.getTag("trace_id") != null
        );
    }
}
```

Note the scope and limitations of this defensive layer:

1. The threshold **10** is an **example**, not a universal recommendation for every project. It must align with allowed event types and your budget.
2. `maximumAllowableTags` limits the number of distinct values of a key on metrics matching the prefix **within that specific registry**. It does not enforce a cluster-wide limit across multiple instances.
3. `MeterFilter.deny()` rejects meters past the threshold; that can cause **lost measurement data**, and does not automatically bucket excess values into `other`.
4. The example key-name filter only blocks those exact three names and does not catch variants like `order.id`, `session_id`, or raw URLs. Naming conventions and reviews are needed to catch similar patterns.
5. Filters must be registered **before meters are created**. Adding a filter after the system has already created many meters will not automatically clean up existing registrations.

**First priority is always normalizing right where metrics are recorded.** `MeterFilter` is a fallback measure to prevent cardinality blowups, not a substitute for tag design and validation.

## 8. Detecting High Cardinality in the Application

### 8.1. HighCardinalityTagsDetector

Micrometer includes the **`HighCardinalityTagsDetector`** utility, which flags suspicious cases by counting meters sharing the **same name** in a registry and alerting when a configured threshold is exceeded.

It is helpful for identifying metric names getting registered with many different tag sets. However:

- It is a **heuristic** signal: many meters with the same name do not automatically prove all tags are wrong; you must inspect the tag set.
- It focuses on **meters sharing a name**, so it **does not directly detect** dynamic IDs embedded into metric names, where each new name may only have one meter.
- It inspects the current application registry and does not replace monitoring total time series in Prometheus across all instances.
- Alert thresholds should be calibrated against the metric's budget and legitimate growth patterns.

When adopting the detector, consult the official documentation for your Micrometer version; class/factory names and lifecycle details may vary across release lines.

### 8.2. Checking Actuator Endpoints

When Spring Boot Actuator and the Prometheus registry are enabled, you can expose:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus,modulith"
```

From an authorized environment:

```powershell
curl.exe http://localhost:8080/actuator/metrics
curl.exe http://localhost:8080/actuator/metrics/shop.inventory.listener.attempts
curl.exe http://localhost:8080/actuator/prometheus
```

In `/actuator/metrics/<meter-name>`, inspect the tags present and their available values. This lets you discover **registered meters**, rather than providing a full report of historical series or all backend data. If no event has been recorded yet, the meter may not appear.

**Security:** restrict access to detailed Actuator endpoints; metrics and the module graph can reveal internal component names. Do not expose management endpoints to the public Internet without proper access policies.

## 9. Measuring Cardinality Directly in Prometheus

Suppose the counter metric is exported as `shop_inventory_listener_attempts_total`; check actual label names in `/actuator/prometheus` because the Micrometer registry applies name and tag normalization rules.

Count the **current number of series** for the counter:

```promql
count(shop_inventory_listener_attempts_total)
```

Count series grouped by `event_type` value:

```promql
count by (event_type) (
  shop_inventory_listener_attempts_total
)
```

Count the number of distinct `event_type` values currently appearing:

```promql
count(
  count by (event_type) (
    shop_inventory_listener_attempts_total
  )
)
```

Compare across instances when the metric carries an `instance` label:

```promql
count by (job, instance) (
  shop_inventory_listener_attempts_total
)
```

These queries inspect series **present at query time**. They do not report total historical series over several months, nor do they directly measure TSDB memory. For long-term investigation, examine internal Prometheus/provider metrics, ingestion history, and retention settings.

When checking **series count**, do not use `rate()`. When checking **event frequency**, use `rate()` or `increase()` on the counter:

```promql
sum by (event_type, outcome) (
  rate(shop_inventory_listener_attempts_total[5m])
)
```

A high-cardinality metric that increments rarely still incurs storage and registration costs. Conversely, a low-cardinality counter can increment millions of times and remain ideal for aggregate monitoring. **Event emission rate is distinct from time series count.**

## 10. Building a Cardinality Budget

There is no single “safe” threshold that applies uniformly to all systems. Budgets depend on application memory and CPU, scrape topology, retention, storage costs, meter types, and instance counts.

For each important metric, maintain an inventory table:

| Property | Example for Inventory Listener |
| --- | --- |
| Metric name | `shop.inventory.listener.attempts` |
| Type | Counter |
| Owner | `inventory` module |
| Labels | `event_type`, `outcome` |
| Value set per label | 2 event types, 3 outcomes |
| Max combinations per instance | 6 |
| Expected instance count | 8 |
| Approximate series in Prometheus | 48, before additional labels |
| Growth policy | New event types require updating enum, review, and budget |
| Monitoring check | Alert when series count exceeds the metric's allowed threshold |

If you need a latency histogram for the listener, calculate bucket series and `_sum`/`_count` separately. If you need latency breakdown for an individual order, use traces/logs with controlled IDs rather than creating a histogram tagged with `order_id`.

### A Review Checklist When Adding a Tag

1. **Define purpose**: which operational decision does the new tag support, and which dashboard uses it?
2. **Enumerate values**: is the enum finite? Could values come from user input, URLs, error messages, or free-form payloads?
3. **Estimate combinations**: multiply across existing tags, instance count, and per-meter series expansion.
4. **Load test with diverse data**: do not test only one request with a single ID.
5. **Inspect registry and backend**: measure meter and series counts before and after.
6. **Prepare limits/rollback**: if cardinality spikes unexpectedly, be ready to disable the tag or drop unnecessary dimensions.

Budgets should be revisited when adding modules, event types, environments/regions, or histograms. Even a bounded tag value set needs re-evaluation when combinations with other dimensions grow significantly.

## 11. Investigation Scenario: Slow Dashboard After Adding Order ID

Suppose before a deployment, the `shop.order.processing` timer has 3 tags: `channel` (3 values), `outcome` (2), and `region` (2). Each instance has at most **12** tag combinations. After deployment, a developer adds `order_id`, and tens of thousands of orders are processed.

| Step | Evidence to Look For | Meaning |
| --- | --- | --- |
| 1 | Code diff shows `.tag("order_id", orderId)` | A tag dimension grows with order count |
| 2 | Meters sharing the same name surge in the registry | The application is registering many new combinations |
| 3 | Corresponding series count climbs in Prometheus | The backend must ingest and store more label sets |
| 4 | Scrape duration/payload grows | The metrics endpoint becomes heavier |
| 5 | Inspect dashboards and alerts | Only queries that actually rely on the new tag are functionally affected |
| 6 | Remove dynamic tag from instrumentation, move ID to traces/logs | Stops creating new series |
| 7 | Monitor post-deployment | Active series drop as instances/scrapes cycle; historical data follows retention |

**Easy-to-miss detail:** Fixing code to stop creating new series does not make all historical series vanish instantly. The Micrometer registry may retain old meters until the instance restarts or registry eviction runs; Prometheus retains historical data until retention expires.

If the metric name itself also includes dynamic IDs, searching only for meters with the same name will miss the issue. Review both **name patterns** and **tag values**.

## 12. Common Mistakes

| Misconception | Correct Understanding |
| --- | --- |
| “One Counter in code equals one time series.” | Each combination of name and tags can become a meter/series; a histogram timer produces many series. |
| “Few tag keys means low cardinality.” | The number of **values** per key and their combinations are the primary factors. |
| “A rarely updated metric is cheap even with orderId.” | Meters/series still exist and consume resources even with a single sample or few increments. |
| “`module.event.type` is always safe.” | Usually finite because it reflects event types in code, yet type growth and custom tags must still be managed. |
| “Observation high-cardinality key-values are exported to Prometheus.” | The default meter handler uses low-cardinality key-values; high-cardinality keys are mainly for tracing/logging. |
| “`MeterFilter.maximumAllowableTags` automatically groups overflow values into `other`.” | It can deny new meters; grouping requires normalizing values before recording. |
| “A per-JVM limit equals the cluster-wide limit.” | The backend may receive more series due to multiple instances and infrastructure labels. |
| “Putting UUIDs into traces carries zero risk.” | Traces still have cost, privacy, retention, and data-governance requirements. |
| “Removing a tag from code makes old data disappear immediately.” | Already-created meters and historical series follow their own lifecycles. |
| “Higher publish rate always increases series count.” | Higher rates with the same tags do not increase cardinality; new tag combinations create new series. |

## 13. Hands-On Lab

**Goal:** Compare right vs. wrong instrumentation when counting how many times the `inventory` listener processes events.

1. Create a `shop.inventory.listener.attempts` counter with the two enum dimensions `event_type` and `outcome` as in Section 6. Emit 1,000 random events while keeping the enum set fixed. Confirm that meter count does not grow with event count.
2. In a test environment, temporarily add `event_id` to tags with a UUID per event. Compare meter/series counts and the response size of `/actuator/prometheus`. Do not deploy this version to shared environments.
3. Remove `event_id` from the metric. If correlation is needed, try `Observation.highCardinalityKeyValue("event.id", ...)` in traces with appropriate sampling and access permissions.
4. Enable `MeterFilter.maximumAllowableTags(...)` on a tag intentionally emitting many values. Observe series denied past the threshold; note that this **drops data** rather than merging it automatically.
5. Create a budget table for a counter and a histogram timer. Calculate label combinations, instance count, and bucket series, then compare with observed numbers.
6. Inspect `module.events.published` to confirm Spring Modulith's default tags; audit any custom tags added in your project.

Self-assessment checklist:

- [ ] Can distinguish high/low cardinality, metric name, Meter.Id, and time series.
- [ ] Can calculate tag combination bounds across dimensions, instances, and meter types.
- [ ] Avoids using order ID, event ID, trace ID, email, full URL, or error text as metric tags.
- [ ] Understands why `module.identifier` and `module.event.type` fit Spring Modulith metrics better than event IDs.
- [ ] Uses enums/validation/`other` buckets to bound tag input data.
- [ ] Knows high-cardinality Observation key-values are generally for traces, not meter tags.
- [ ] Uses MeterFilter and HighCardinalityTagsDetector appropriately and knows each tool's limits.
- [ ] Can measure current series count with PromQL and separate it from counter increment rate.
- [ ] Has a budget review process when adding new metrics, tags, or histograms.

## 14. References

- [Micrometer — High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html): why high cardinality consumes resources, detector behavior, and capping with MeterFilter.
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): `maximumAllowableTags`, `maximumAllowableMetrics`, and accept/deny behavior.
- [Micrometer — Observation Introduction](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): low/high-cardinality key-values of the Observation API.
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): meter handler using only low-cardinality tags.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): `module.events.published`, default tags, and `ModulithEventMetricsCustomizer`.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): exporting Micrometer metrics, registries, and the Prometheus endpoint.
- [Prometheus — Data Model](https://prometheus.io/docs/concepts/data_model/): how series are identified by metric name and labels.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): buckets, counts, sums, and histogram cost/semantics.

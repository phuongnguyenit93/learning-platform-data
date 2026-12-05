# How Can Event Types Create Many Values?

## 1. Context: A System with Few Modules but Many Events

In a **Spring Boot** application using **Spring Modulith**, teams often divide source code into application modules such as `ordering`, `payment`, `inventory`, and `notification`. Modules communicate through Spring application events, while Spring Modulith supports **event metrics** to track published event volume at runtime.

Suppose the `ordering` module publishes:

- `OrderPlaced` when an order is received.
- `OrderCancelled` when a user cancels an order.
- `OrderShipped` when an order moves to delivery.
- `OrderReturned` when goods are returned.

Just **four event classes** already create four distinct classification values. If the application grows to 30 more modules, each with many event types and custom tags added by each team, the number of **time series** in the monitoring backend can grow substantially.

The topic **“How Can Event Types Create Many Values?”** poses three main questions:

1. Where does `module.event.type` get its values?
2. Do **many event instances** increase series count, or only increment the counter?
3. How does combining event types with modules, custom tags, and multiple replicas drive up **cardinality**?

> **Key idea:** Event types are typically a finite set of class names in a build, yet the number of types can still be large; when combined with multi-valued tags, series count can grow by the **product of distinct values**, not just by the number of event publications.

## 2. What Does Cardinality Mean in Metrics?

**Metric cardinality** is the number of distinct time series identifiers in a metric registry or monitoring backend. A series is typically distinguished by:

- **Metric name** (meter name).
- **Set of tag keys and tag values** (labels).
- Infrastructure labels added during storage/querying, such as `instance`, `pod`, `job`, or `cluster`.

For example, the following series have the **same metric name** but **different tag values**:

```text
module.events.published{module.identifier="ordering", module.event.type="OrderPlaced"}
module.events.published{module.identifier="ordering", module.event.type="OrderCancelled"}
module.events.published{module.identifier="payment",  module.event.type="PaymentAuthorized"}
```

These three lines represent three **distinct label sets**, making them three separate logical time series. This is an illustrative notation, not Actuator's JSON format or a guarantee about exporter names/values.

Publishing 1,000 more `OrderPlaced` events from the same module with the same label set **increments the value** of that counter; it **does not create 1,000 new series**. Conversely, introducing `OrderReturned` — a new event type — adds another event classification value and potentially an additional series.

### 2.1. An Approximation Model

If a metric has `k` independent labels and label `i` has at most `n_i` distinct values, the potential number of combinations is estimated by:

\[
S_{\text{max}} \approx \prod_{i=1}^{k} n_i
\]

This is a **Cartesian product upper bound** assuming every combination can occur; the **actual** series count depends on which combinations have been recorded and the registry's meter creation/retention policies.

For example, a single metric has:

| Label | Hypothetical Distinct Value Count |
| --- | ---: |
| `module.identifier` | 6 modules |
| `module.event.type` | 12 event types per module |
| `channel` | 3 values (`web`, `mobile`, `other`) |
| `region` | 4 regions |
| `instance` in monitoring backend | 5 replicas |

The illustrative upper bound is `6 × 12 × 3 × 4 × 5 = 4,320` series for one metric name, **if** all 12 event types can occur in every module and every label combination actually appears. If each event type exists in only one module, the series count will be smaller than a careless “6 modules × 72 event types” product because module–type pairs are not independent.

**Note:** the series count at the backend may differ from the live meters inside **one JVM instance** because the backend adds infrastructure labels, retains historical data, and aggregates multiple instances.

## 3. How Does Spring Modulith Attach Event Types to Metrics?

According to official documentation, Spring Modulith registers **two counter forms** for published domain events:

| Micrometer Meter | How Event Types Are Distinguished |
| --- | --- |
| `module.events.published` | Aggregate counter using the **low-cardinality key** `module.event.type` along with `module.identifier` and `module.name` |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | **Per-event-type/module** counter where the event type is embedded in the **meter name**; default low-cardinality keys include `module.identifier` and `module.name` |

Example event owned by the `ordering` module:

```java
package com.example.shop.ordering;

public record OrderPlaced(String orderId, String channel) {}
```

Java distinguishes:

```java
OrderPlaced.class.getName();        // com.example.shop.ordering.OrderPlaced
OrderPlaced.class.getSimpleName();  // OrderPlaced
```

With module identifier `ordering`, the documented logical name of the dedicated counter is:

```text
module.events.published.ordering.OrderPlaced
```

The dedicated counter name for another event is:

```text
module.events.published.ordering.OrderCancelled
```

**Important for accuracy:** Spring Modulith documentation describes `module.event.type` as the **type of the published event**, while the exact formatting of the **tag value** should be verified in `/actuator/metrics` on your running version. Do not assume it is always the simple name, fully qualified name, or another fixed string without inspecting real metric output.

Hence there are two mechanisms creating multiple series to distinguish:

1. For the **aggregate** counter, many `module.event.type` values create many **tag combinations** under the single name `module.events.published`.
2. For **dedicated** counters, many event types create many **different meter names**, even when the attached tag set is small.

Do not sum both counter groups to compute total event publications; both forms can measure **the same publication** under two identification schemes.

### 3.1. Event Type Is Not Event Instance

`OrderPlaced("o-001", "web")` and `OrderPlaced("o-002", "mobile")` are **two instances of the same class**. With only the default event-type/module tags, they generally fall into **one group**.

```mermaid
flowchart TD
    A["OrderPlaced(o-001, web)"] --> C["Java type: OrderPlaced"]
    B["OrderPlaced(o-002, mobile)"] --> C
    C --> D["module.event.type:<br/>same event type value"]
    D --> E["Same default series<br/>Counter increments twice"]
    F["OrderCancelled(o-003)"] --> G["Java type: OrderCancelled"]
    G --> H["Different event type value"]
    H --> I["Separate series/metric for the other type"]
```

Payload fields such as `orderId`, `channel`, and `amount` **do not automatically become tags** merely by existing in an event instance. Payload-driven cardinality only happens when code **explicitly pushes data into metric tags**, for instance via `ModulithEventMetricsCustomizer`.

## 4. Factors That Increase the Number of Event Type Values

Event types derive their value set from the **actual Java types instrumented**. The following changes can expand or churn the set of types:

| Situation | Impact | How to Evaluate |
| --- | --- | --- |
| Adding new event classes/records | Increases possible type values | Review domain event catalog and dashboards |
| One module defines overly granular events | Can multiply event type values within that module | Check whether business events are modeled sensibly; do not merge blindly just for metrics |
| Many modules each have many event types | Number of `module–event type` pairs grows | Count across module graph/model and metric registry |
| Renaming classes or moving packages/modules | Metric names/labels may change across releases | Plan query and alert migrations |
| Multiple application versions running concurrently | Backend sees both old and new names/values simultaneously | Break down by revision/instance |
| Dynamically generated events or unexpected proxy/wrapper types | Type values may differ from expectations | Inspect runtime class and actual registry output; do not mechanically infer names from source |
| Two classes in different packages share the same simple name | Dedicated counters using simple name pattern may be hard to tell apart if in the same module | Avoid duplicate names within a module and verify collisions/labels on your version |

Note: event classes are normally fixed at **build time**, so `module.event.type` alone within a bounded build is **not necessarily** the largest source of cardinality. More severe risks typically arise when putting **per-request variable values** into tags, such as `orderId` or `customerId`.

### 4.1. Avoid Confusing with Module Spans

In **module invocation observations**, Spring Modulith uses keys like `module.identifier`, `module.name`, `module.invocation-type`, and `module.method`; `module.method` is classified as **high-cardinality** observation metadata. By contrast, `module.event.type` in the **all-events counter** is documented as a **low-cardinality key**.

“Low cardinality” here expresses **instrumentation design intent**, not a guarantee that every application only has a handful of event types. If a project has hundreds or thousands of event types, that volume still requires management and monitoring.

## 5. Quick Calculation: How Event Types Differ from Payload Tags

Consider 1 module `ordering` with 4 event types. Each event is published 10,000 times:

| Tag Design | Potential Series Count | What Changes on Repeated Publications |
| --- | ---: | --- |
| Only `module.identifier` + `module.event.type` | 4 | Each type's counter increments; series count does not grow across 40,000 calls |
| Add `channel` with 3 values | Up to 4 × 3 = 12 | Each publish increments the series for its channel |
| Add `region` with 5 values | Up to 4 × 3 × 5 = 60 | New combinations appear only when new data arrives |
| Add `orderId` with 40,000 unique values | Can grow to tens of thousands of combinations | **Cardinality explosion** per event ID |

The table illustrates logical counting; when implementing `ModulithEventMetricsCustomizer` in Spring Modulith, business tags are typically added to the **per-event-type counter**, so actual series counts must be computed **per meter name**, without assuming the customizer automatically tags the aggregate counter.

Avoid “mixing two layers” in math: if there are 4 **separate meter names** for 4 event types, each with at most 3 `channel` values and 5 `region` values, the total series across that group of dedicated meters has an upper bound of `4 × 3 × 5 = 60`, **not** 60 series **per meter**.

### 5.1. Bad Example: Attaching a Per-Order ID

```java
@Bean
ModulithEventMetricsCustomizer unsafeCustomizer() {
    return metrics -> metrics.customize(
            OrderPlaced.class,
            (event, builder) -> builder.tag("orderId", event.orderId()));
}
```

With 100,000 different orders, `orderId` can produce nearly 100,000 distinct series **for one metric type on one instance** unless capped or normalized elsewhere. This inflates registry, exporter, and storage load and slows down dashboard queries.

Beyond cardinality, order IDs can also expose business details. **Do not use transaction IDs, user IDs, emails, phone numbers, tokens, timestamps, or concrete URLs as metric tags.**

### 5.2. Good Example: Normalizing Channel into a Finite Set

You can use a customizer on the per-event-type counter:

```java
package com.example.shop.observability;

import com.example.shop.ordering.OrderPlaced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration(proxyBeanMethods = false)
class OrderEventMetricConfiguration {

    @Bean
    ModulithEventMetricsCustomizer orderPlacedTags() {
        return metrics -> metrics.customize(
                OrderPlaced.class,
                (event, counter) ->
                        counter.tag("channel", normalizeChannel(event.channel()))
        );
    }

    private static String normalizeChannel(String value) {
        return "web".equals(value) || "mobile".equals(value)
                ? value
                : "other";
    }
}
```

Every `OrderPlaced` event receives exactly **one `channel` tag key** whose value always stays within `{web, mobile, other}`. This caps series expansion caused by `channel` at **at most 3 per combination of remaining tags**.

Note: when source code uses `ModulithEventMetricsCustomizer`, you must add `spring-modulith-observability-api` to the **compile classpath**. Meanwhile, the runtime starter/observability core supplies runtime instrumentation.

Gradle Kotlin DSL example, assuming the Spring Modulith BOM is already configured:

```kotlin
dependencies {
    implementation("org.springframework.modulith:spring-modulith-observability-api")
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
}
```

Do not install multiple overlapping starters/features simultaneously just to multiply metrics.

## 6. How to Inspect Actual Event Type Value Counts

### 6.1. Enable Actuator Metrics

Example learning-environment configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health, metrics, modulith
```

After the application starts and has actually published events in the test environment:

```bash
# List registered meter names
curl -sS http://localhost:8080/actuator/metrics

# Read aggregate counter to see measurements and availableTags
curl -sS http://localhost:8080/actuator/metrics/module.events.published

# Read per-module/simple-event-type-name counter
curl -sS \
  http://localhost:8080/actuator/metrics/module.events.published.ordering.OrderPlaced
```

`/actuator/metrics` does not return a full table of all series like a time-series database; it returns data for a **meter name** including measurements and available tag values for filtering. If no meter exists yet, the endpoint may return 404; that **does not prove** zero publications happened.

### 6.2. Retrieve `module.event.type` Values

An **illustrative** Actuator response:

```json
{
  "name": "module.events.published",
  "measurements": [
    {
      "statistic": "COUNT",
      "value": 42.0
    }
  ],
  "availableTags": [
    {
      "tag": "module.event.type",
      "values": ["type-A", "type-B", "type-C"]
    },
    {
      "tag": "module.identifier",
      "values": ["ordering", "payment"]
    }
  ]
}
```

The strings `type-A`, `type-B`, `type-C` here are **placeholders representing three distinct values**, not literal names Spring Modulith is guaranteed to emit. Actual runtime output may include `module.name` or other metadata fields depending on Spring Boot/registry versions.

With `jq`, list **currently observed event type values**:

```bash
curl -fsS http://localhost:8080/actuator/metrics/module.events.published |
  jq -r '.availableTags[]? |
    select(.tag == "module.event.type") |
    .values[]' | sort -u
```

If you want to **count distinct values** in the same response:

```bash
curl -fsS http://localhost:8080/actuator/metrics/module.events.published |
  jq '[.availableTags[]? |
        select(.tag == "module.event.type") |
        .values[]] | unique | length'
```

This number counts **values of one tag on the existing meter**, **not the actual total series count**. Combinations of `module.identifier × module.event.type` may not fill the full Cartesian product, while extra tags/instances can push total series higher.

### 6.3. Filter the Counter by Observed Tag Values

After confirming an actual `module.event.type` value from `availableTags`:

```bash
curl -G \
  --data-urlencode "tag=module.event.type:<actual-event-type-value>" \
  --data-urlencode "tag=module.identifier:ordering" \
  http://localhost:8080/actuator/metrics/module.events.published
```

The placeholder `<actual-event-type-value>` in this example **must be replaced with the application's real value**, without keeping angle brackets. If the event type is formatted differently from what you predicted from the class name, always use the value shown in the response rather than guessing.

### 6.4. Counting in Multi-Replica Systems

Reading `/actuator/metrics` on one pod gives you the view of **that pod's registry**. To understand cluster-wide cardinality:

- Check **active series** in the monitoring backend, grouped by metric name, label key, and application.
- Distinguish **currently active series** from **historical series** still retained by the backend after restarts/rolling deployments.
- Compare infrastructure labels `instance`, `pod`, `namespace` to see why the same event type produces multiple series.
- Inspect active `module.event.type` values across versions; do not infer cluster-wide event type counts from a single instance.

With Prometheus, metric names and label keys typically undergo **naming convention** normalization converting dots to underscores and possibly appending `_total` to counters. Do not assume PromQL names match Micrometer names verbatim; check `/actuator/prometheus` or ingested metric names before querying.

## 7. Observing Series Count and Event Rate in Prometheus

Two questions are easily confused:

1. “How many **event types/combinations** are being measured?” → a question about **cardinality/series**.
2. “How many **times** were events published in 5 minutes?” → a question about **counter throughput**.

Once a Prometheus metric name is confirmed, you can run queries such as (replace `ACTUAL_EVENT_COUNTER` with the real name):

```promql
# Publishes per second over a 5-minute window, summed across replicas
sum(rate(ACTUAL_EVENT_COUNTER[5m]))

# Estimated publishes over 1 hour, handling counter resets
sum(increase(ACTUAL_EVENT_COUNTER[1h]))

# Number of series present for that meter at query time
count(ACTUAL_EVENT_COUNTER)
```

These are **query templates** that cannot run verbatim before replacing the placeholder. `rate`/`increase` evaluate counter values over time; `count` counts series present at query time matching the selector, **not publication counts**.

To inspect how event types affect cardinality, use `count by (<actual_event_type_label>)(ACTUAL_EVENT_COUNTER)` with the actual exported label name. Canonical label names on the backend must be verified because conversion rules differ across Micrometer versions and exporters.

Do not interpret “counted 20 series” as “20 event types” if each type can span multiple `instance`, `channel`, or `region` values.

## 8. Designing Label Sets for Controlled Cardinality Growth

### 8.1. Safe vs. Unsafe Groupings

| Tag/Label | Example | Assessment |
| --- | --- | --- |
| `module.identifier` | `ordering`, `inventory` | Usually bounded by architecture |
| `module.event.type` | `OrderPlaced`, `OrderCancelled` | Finite per event model, though still requires watching as types grow |
| `channel` | `web`, `mobile`, `other` | Usually safe **if** normalized with an allowlist |
| `status` | `success`, `failed` | Useful when semantics are well-defined; do not attach “listener success” to publish counters |
| `region` | A bounded set of deployment regions | Must account for region count and replicas |
| `orderId` | A distinct ID per order | **Unsuitable as a metric tag** |
| `customerId`, email, token | Per-user / secret values | **Unsuitable**: both high cardinality and security risk |
| `exception.message` | Per-request varying error text | Avoid as tag; use bounded error codes or access-controlled traces/logs |

Even “seemingly small” tags multiply together: 50 event types × 6 modules × 3 channels × 5 regions × 10 replicas has an upper bound of `45,000` series if all combinations exist. What needs reducing is not **actual business events**, but **unnecessary classification dimensions per meter**.

### 8.2. Using Stable Event Representations

- Name event classes clearly and plan migrations before renaming; dashboards tracking simple event type names may break.
- Do not create new event classes per tenant, workflow instance, or request.
- Keep business values inside the payload of a single event type; **do not** turn payload IDs into metric labels.
- Use normalized tags only for dimensions with genuine operational value.
- When multiple customizers apply to one event, coordinate **one consistent contract** for tag keys, normalized values, and event names.

This is observability model governance, **not** a mandate to merge distinct domain events when they represent genuinely different business occurrences.

### 8.3. `MeterFilter`: The Last Line of Defense

Micrometer provides `MeterFilter.maximumAllowableTags(...)` to cap accepted tag value counts for a metric prefix. Example **supplemental guardrail**:

```java
package com.example.shop.observability;

import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class MetricCardinalityLimits {

    @Bean
    MeterFilter limitEventChannels() {
        return MeterFilter.maximumAllowableTags(
                "module.events.published.",
                "channel",
                10,
                MeterFilter.deny()
        );
    }
}
```

This limit applies to meter names starting with the given prefix and the `channel` tag key. If the number of **distinct tag values** exceeds the threshold, meters past the cap are **denied registration**, **not** automatically moved into an `other` bucket. As a result, **measurements may be lost**, making `MeterFilter` a **risk-containment barrier** — not a replacement for normalizing data before tagging.

This example intentionally uses a trailing-dot prefix to target **per-event counters** per the documentation; verify actual meter names on your Spring Modulith version before applying in production. If you want to limit the aggregate counter, design a different prefix/filter rather than copying mechanically.

Micrometer also provides `maximumAllowableMetrics(...)`, capping total meter identities in the registry. Thresholds and actions must be chosen per system; overly tight caps can drop critical metrics.

## 9. Event Metrics Do Not Answer Every Runtime Question

Publish counters measure **publication occurrences** recorded by instrumentation:

| Question | Appropriate Source | Limitation |
| --- | --- | --- |
| How many **event type values** are currently active in the meter? | `availableTags` or time-series backend | Does not include Java classes that exist but have never been published |
| How many times was `OrderPlaced` published? | `module.events.published` filtered by tags, or dedicated counter | Does not automatically deduplicate events with duplicate IDs |
| Did the `OrderPlaced` listener finish processing? | Event Publication Registry, listener logs/metrics | Publish count does not prove completion |
| Which modules did a specific request traverse? | Module spans/traces with proper context propagation | Cannot be inferred from series count or event type count |
| Are there invalid dependencies between modules? | `ApplicationModules.verify()`, module graph, tests | Event metrics do not replace architectural tests |
| Why does the system have many time series? | Metrics backend, meter/tag audit, deployment labels | Do not look only at `module.event.type`; inspect all label combinations |

`GET /actuator/modulith` describes **module structure** at runtime, whereas event counters describe **publication activity**. If an event is published by code in one module while an asynchronous listener in another fails, the publish counter still does not certify successful processing.

When you need to trace a request's path across modules, use traces/spans and check `traceparent`/context propagation across `@Async`, executors, or message brokers. The number of event type values does not tell you whether a trace is broken.

## 10. Practical Workflow for Auditing Cardinality

For an application with module `ordering` and events `OrderPlaced`/`OrderCancelled`:

1. **Verify instrumentation and meter names.** Confirm Spring Modulith observability, Spring Boot Actuator, and registry are present; call `/actuator/metrics` to see actually registered meters.
2. **Send a small batch of test events.** Publish multiple `OrderPlaced` events with distinct order IDs; verify COUNT rises while `module.event.type` value count does not grow as IDs vary.
3. **Add another event type.** Publish `OrderCancelled` and confirm a new type value / dedicated counter appears accordingly.
4. **Test a safe custom tag.** Add `channel` normalized to `web`, `mobile`, `other`; inspect series count on the dedicated counter.
5. **Count tag values.** Use `availableTags` and the backend to measure actual growth against expected limits.
6. **Check across multiple replicas.** Separate by instance/pod and version, especially during rolling deployments.
7. **Set cardinality alerts.** Monitor series count, rate of new label appearances, and meter registration denials; review when growth accelerates.
8. **Cross-check other interactions.** Use the module graph, traces, and publication status to avoid drawing wrong conclusions solely from counters.

### 10.1. Diagnostic Table

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| Series count increases after adding an event class | New `module.event.type` value and/or dedicated meter name | Confirm it is an approved business change; update metric budget |
| Series count spikes sharply with unchanged event types | Dynamic tags like `orderId`, `tenantId`, `url`, or more replicas | Audit new tags and normalize; remove high-cardinality labels |
| Expected type value missing in Actuator | No event published/recorded yet or different formatting than expected | Check `/actuator/metrics`, emit test event, compare runtime type |
| Count rises without adding series | Publishes share the same metric name + labels | Normal Counter behavior |
| Prometheus shows more series than JVM Actuator | Backend adds instance/pod/cluster labels or retains history | Compare by instance and timestamp; check retention/staleness |
| Metrics disappear after applying `MeterFilter` | Cap exceeded, new meters denied | Remove dynamic tag, adjust cap carefully, monitor dropped data |
| Dashboard event count drops after refactoring | Class, module identifier, or metric series renamed | Compare old/new names and deployment versions |
| Per-event counter has extra tags but aggregate counter does not | Customizer only targets per-event meters | Do not assume custom tags apply uniformly to both counters |
| Metrics exist but traces are missing | Trace bridge/exporter/sampling/context not configured properly | Investigate tracing separately; metrics and spans are separate signals |

## 11. Self-Check Exercises

**Exercise 1.** The `ordering` module has three event types: `OrderPlaced`, `OrderCancelled`, and `OrderShipped`. Each is published 500 times in a single instance, with no dynamic tags. Under the simplified model, how many **event type values** and how many **publications** are there?

**Answer:** **3 event types/classification values** and **1,500 publications**. Do not infer that there are 1,500 series.

**Exercise 2.** The dedicated counter `module.events.published.ordering.OrderPlaced` has a `channel` tag with three values and a `region` tag with four values. What is the upper bound across these two tags?

**Answer:** At most **3 × 4 = 12** tag combinations for the same metric name with remaining tags fixed. Actual count may be lower if not all channel–region pairs occur.

**Exercise 3.** There are three replicas, each having an `OrderPlaced` counter with three `channel` values. Considering only these labels and the `instance` label, what is the maximum number of series for **one metric name**?

**Answer:** At most **3 × 3 = 9** series. If the backend adds region, environment, tenant, etc., include those too; the full product may not be reached if combinations are absent.

**Exercise 4.** A developer adds `builder.tag("orderId", event.orderId())` to a per-event metric. Even though there is only one event type, why can the system create hundreds of thousands of series?

**Answer:** Because `orderId` has very many distinct values; each value can produce a distinct meter/series identity. This is **payload-driven cardinality**, not event-class-count cardinality.

**Exercise 5.** Does `maximumAllowableTags(..., 10, MeterFilter.deny())` automatically map the 11th value of `channel` to `other`?

**Answer:** **No.** The filter can reject new meters above the threshold and drop measurements. Normalizing to `other` must be coded before creating the tag.

## 12. Conclusion

**Event types can generate many values** because each class/domain event recognized by Spring Modulith for publication metrics can become a **`module.event.type` value** on the aggregate counter and part of the **per-event counter** name. As the system adds modules, event classes, or concurrent application versions, the number of types and meter names can grow.

However, distinguish three quantities:

1. **Publication count**: how many times events are published, incrementing the `Counter`.
2. **Event type value count**: how many distinct event types have appeared in the metric.
3. **Time series count**: the number of **metric name + label set** combinations, which can grow rapidly when combined with dynamic tags or infrastructure labels.

In Spring Modulith operations, prioritize **well-defined event types**, **bounded-value tags**, **verification via Actuator and the monitoring backend**, and `MeterFilter` as a backup guardrail. Never attach business IDs to metric tags. Combine event metrics with the module graph, tracing, and context propagation for end-to-end visibility without confusing each signal's purpose.

### References

- [Spring Modulith — Production-ready Features, Observability Metrics](https://docs.spring.io/spring-modulith/reference/production-ready.html): the two publication counters, `module.event.type`, and default tag keys.
- [Spring Modulith — `ModulithEventMetricsCustomizer` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html): mechanism for customizing metrics per event type.
- [Spring Modulith — `ModulithEventMetrics` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetrics.html): customizing `Counter.Builder` for an event type.
- [Micrometer — High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html): tag cardinality, low/high cardinality, and mitigation.
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): `maximumAllowableTags`, `maximumAllowableMetrics`, and filtering behavior.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator metrics endpoint, registries, and tags.

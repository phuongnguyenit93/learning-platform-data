# Why User ID Is Unsuitable as a Metric Tag

## 1. Context: Observing a Running Modular Architecture

In a Spring Boot application using **Spring Modulith**, application modules such as `orders`, `inventory`, and `notifications` perform distinct responsibilities. The `orders` module may publish `OrderPlaced`; the `inventory` module receives the event and reserves stock; the `notifications` module handles notifications. Operations needs to measure event publication counts, processing rate, error rate, and cross-module interaction duration.

Spring Modulith integrates with Micrometer to emit **event metrics** and observations/spans at module boundaries. An engineering team wants to add a `userId` tag to the `OrderPlaced` counter to “filter all orders by a single user later.” The idea seems convenient, yet it breaks the purpose of a **metrics** system.

The lesson **“Why User ID Is Unsuitable as a Metric Tag”** belongs to the **Cardinality** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. The goal is to understand through mechanisms, numbers, and concrete examples why user IDs do not belong in metric tags, how to replace them with bounded dimensions, and how to combine the **module graph, Actuator, event metrics, tracing, and context propagation** to investigate individual requests while keeping the monitoring stack stable.

After studying this lesson, you will be able to:

- Explain *metric identity*, *tag*, *time series*, and *cardinality*.
- Estimate series counts when tags contain `userId`, `requestId`, or `orderId`.
- Analyze the impact on Micrometer memory, metrics collection infrastructure, and privacy.
- Write a Spring Modulith event metric customizer using bounded-value tags.
- Distinguish **module/event aggregate measurement** from looking up **one user or one request**.
- Verify cardinality and add guardrails before deployment.

## 2. What Are Metric Tags and Time Series?

A metric typically has a **name**, a **numeric value**, and key-value **tags**. For example, a counter recording published events:

```text
module.events.published
  module.identifier = orders
  module.event.type = OrderPlaced
  module.name = Orders
```

In Micrometer, a **meter ID** is identified by its name and tags. For a time series backend like Prometheus, each combination of metric name and label set can create a **separate time series**. The counter value increments over time on that specific series.

For example, adding a `channel` tag from a bounded enum creates three meaningful groups:

```text
orders.order.placed{channel="web"}      120
orders.order.placed{channel="mobile"}    80
orders.order.placed{channel="store"}     15
```

These three series answer “which channel produces more orders?”, while the total is 215. The names and numbers above are purely illustrative; they are **not** default counters or measurements from a specific application.

### 2.1. Cardinality Is the Number of Possible Value Combinations

*Cardinality* in metrics refers to the number of distinct series produced when combining tag values. For one metric:

\[
N_{\text{series}} \leq \prod_{i=1}^{k} V_i
\]

Where `V_i` is the number of distinct values for the `i`-th tag. This is an **upper bound** considering all theoretical combinations. The actual count may be lower because not every combination occurs.

For example, a system has 4 modules, 5 event types, and 3 channels. The theoretical limit is `4 × 5 × 3 = 60` combinations, before factoring in labels like instance, environment, or outcome. In practice, one event type usually belongs to one module, so the series count can be lower.

If `userId` is added with 100,000 values, the upper bound becomes `4 × 5 × 3 × 100,000 = 6,000,000` combinations. Not all of those combinations will be created, yet there is **no longer a small, stable bound** on series count; adding more users continues driving the count up.

| Tag | Typical Value Set | Assessment |
| --- | --- | --- |
| `module.identifier` | Application module names | Usually small and controlled |
| `module.event.type` | Event classes declared in code | Usually small and controlled |
| `channel` | `web`, `mobile`, `store` | Small when backed by an enum/allowlist |
| `outcome` | `success`, `failure` | Small when defined as a fixed set |
| `userId` | Distinct value per user | Large; grows with customer base |
| `requestId` or `traceId` | Typically changes on every request | Very large; grows with traffic |
| `orderId` | Each order usually gets a new ID | Large; grows with transaction volume |
| URL with dynamic IDs | `/orders/123`, `/orders/124`... | Large unless normalized to a route template |

A label with “few values today” can still become high-cardinality in the future. For instance, `tenantId` may have 5 values now but grow to thousands as the product scales. Cardinality assessment should be based on **allowed value sets and growth trends**, not only on sample test data.

## 3. Why Does User ID Cause Specific Problems?

### 3.1. Each New User ID Can Create Another Meter/Time Series

Consider a counter tracking how many times a user places an order. Two events from the **same user** can increment the same series; however, each **different user** requires a separate label set:

```text
orders.order.placed{userId="u-00001"}  4
orders.order.placed{userId="u-00002"}  1
orders.order.placed{userId="u-00003"}  2
...
orders.order.placed{userId="u-75000"}  1
```

Instead of one shared counter or a few counters per channel, the application may have to manage tens of thousands of meters with the same name but different `userId` values. Micrometer explicitly warns: unbounded tags such as user IDs, emails, request IDs, or trace IDs can create too many meters/time series, degrading both application and metrics backend performance.

This remains true whether `userId` is a UUID, auto-increment integer, random string, or pseudonymous code. **Value diversity** is the direct cause of cardinality; encoding or obfuscating the ID does not automatically reduce the number of groups.

### 3.2. Costs Rise in Both the Application and Monitoring Infrastructure

```mermaid
flowchart LR
    A["Many distinct userIds"] --> B["Many tag combinations"]
    B --> C["Micrometer holds more meters"]
    C --> D["Exporter publishes many time series"]
    D --> E["Collector/backend must ingest and store more samples"]
    E --> F["Queries and dashboards become costlier"]
```

An illustrative calculation: if a target consistently has **20,000 active time series** and Prometheus scrapes every **15 seconds**, then in one day:

\[
20,000 \times \frac{86,400}{15}=115,200,000\ \text{samples/day}
\]

This is only an **estimate of raw sample count** if all 20,000 series stay active all day; it is not a byte-size storage estimate or actual monetary cost. Retention period, compression, label count, replication, histograms, replica count, and backend rules also affect results. The number highlights the effect of **series count multiplied by scrape frequency**, even before counting JVM, HTTP, and module metrics.

If the deployment has multiple instances, each with its own instance label, system-wide series count is even higher. An instance restart also does not make all old series disappear immediately from storage.

### 3.3. User ID in a Metric Tag Does Not Solve Investigation Well

Metrics are effective for answering:

- How many `OrderPlaced` events are published per minute?
- After a deploy, did the `notifications` listener error rate increase?
- Is P95 call latency into the `inventory` module abnormal?

However, to answer “which orders did user U place?” or “why did request R fail?”, you must **query business data and concrete execution traces**. A counter only holds an aggregate number; it does not store full order state, per-listener outcomes, or exception causes.

Even with `userId` attached to a counter, a value of “3” **cannot tell you which three orders**, exact timestamps, or whether the transaction committed.

### 3.4. Privacy Risks and Data Lifecycle

A User ID can be a direct identifier or re-linkable to a person when joined with other systems. If placed into metrics:

- Labels may appear at `/actuator/prometheus`, in the monitoring backend, on dashboards, and in data exports.
- Readers with metrics access might inadvertently see identifiers outside operational need.
- Monitoring copies and retention policies may differ from business data governance policies.
- Removing the tag from code **does not immediately delete historical data** already stored or cached in other components.

Even when hashing or internally “anonymizing” values, re-identification risks still need review. Hashing does not cure cardinality: if each user has a unique hash, there is still one series per user.

## 4. Differences Among Metrics, Logs, Tracing, and Business Data

Before choosing a tag, clarify the **question to answer** and the appropriate data source:

| Question | Suitable Tool | Why? |
| --- | --- | --- |
| “Which module emitted more events after deploy?” | Spring Modulith event metrics | Aggregates by module/event, allowing rate comparisons over time |
| “How many events were published in 5 minutes?” | Counter + `rate()`/`increase()` on backend | Analyzes growth over a window; avoid reading a raw counter as a 5-minute count |
| “Which modules did this request pass through?” | Tracing with `traceId` and module spans | Links instrumented processing steps across a single execution path |
| “What exception failed the listener?” | Logs correlated with trace, span, and error context | Provides useful messages and stack traces when logged appropriately |
| “Which orders belong to this user?” | Access-controlled business database/API | Authoritative source of orders and business state |
| “Which modules depend on which in the architecture?” | Module graph, Modulith Actuator/Documenter | Inspects static dependency structure rather than inferring from event counts |

**Metrics are not a per-user lookup database.** Nor should you blindly dump all user IDs into logs/traces: if an identifier must be stored in a signal, only do so with a clear purpose, access controls, and proper retention/redaction policies.

### 4.1. Trace ID Should Not Be a Metric Tag Either

In systems with Micrometer Tracing, `traceId` and `spanId` link logs with traces. They are suited to **finding a sampled execution**, not serving as labels on a time series because their values change on nearly every request.

A sound observability workflow:

```mermaid
flowchart TD
    M["Dashboard: orders publication rate increases"] --> T["Open trace of a related request"]
    T --> S["Inspect module entry spans"]
    S --> L["Search logs with matching traceId/spanId if needed"]
    L --> D["Verify order state in access-controlled business data"]
```

Connecting module spans across threads or services also requires proper **context propagation**. Missing a span may be due to sampling, missing instrumentation, or lost context—not enough on its own to conclude a listener never ran.

## 5. Default Spring Modulith Metrics and Customizer Traps

Spring Modulith 2.2 provides two counter forms for domain event publication:

| Micrometer Meter | Usage | Default Tags |
| --- | --- | --- |
| `module.events.published` | Aggregate count of domain event publications | `module.event.type`, `module.identifier`, `module.name` |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Dedicated counter for one module event type | `module.identifier`, `module.name`; extra tags possible via customizer |

The default tags describe **the module and event type**, dimensions whose value sets are bounded by the architecture/program. They help dashboards answer: which event is `orders` publishing more often?

Spring Modulith offers `ModulithEventMetricsCustomizer` to add metadata to **per-event-type counters**. This API receives the event and a `Counter.Builder`. If you attach `event.userId()` as a tag here, the user ID goes straight into the **meter identity**: there is no automatic mechanism treating it as a “high-cardinality tag” to shield the registry.

### 5.1. Anti-Pattern: Turning Every User into a Series

```java
// ANTI-PATTERN, DO NOT USE IN APPLICATIONS.
@Bean
ModulithEventMetricsCustomizer unsafeCustomizer() {
    return metrics -> metrics.customize(OrderPlaced.class,
        (event, counter) ->
            counter.tag("userId", event.userId().toString()));
}
```

Suppose `OrderPlaced` contains `userId`. Every distinct user ID can create a new meter. Adding `requestId` is even worse, since each request usually has its own ID. Also avoid putting dynamic IDs in the **meter name** (such as `order.published.user-123`) to “avoid tags”: dynamic metric names make backend management just as difficult.

### 5.2. Right Approach: Group by a Business Enum

If you want to count `OrderPlaced` by sales channel, define a known set of values:

```java
// com/example/shop/orders/SalesChannel.java
package com.example.shop.orders;

public enum SalesChannel {
    WEB, MOBILE, STORE
}
```

```java
// com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId, SalesChannel channel) {}
```

Customize the counter:

```java
// com/example/shop/observability/SafeEventMetricConfiguration.java
package com.example.shop.observability;

import java.util.Locale;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;
import com.example.shop.orders.OrderPlaced;

@Configuration(proxyBeanMethods = false)
class SafeEventMetricConfiguration {

    @Bean
    ModulithEventMetricsCustomizer channelMetricCustomizer() {
        return metrics -> metrics.customize(OrderPlaced.class,
            (event, counter) -> counter.tag(
                "channel",
                event.channel().name().toLowerCase(Locale.ROOT)
            ));
    }
}
```

Conditions of this example:

- `event.channel()` must be checked against `null` or normalized to a fixed value before publishing the event.
- Use an enum or allowlist to guarantee **only three values** (`web`, `mobile`, `store`) are attached to the metric.
- `orderId` is present in the event for business logic but **must not be put in a tag**.
- The customizer bean must be discovered by Spring; because the code references the API at compile time, it needs the matching `spring-modulith-observability-api`, while core handles runtime instrumentation.
- The per-event counter is affected by this customizer. The aggregate `module.events.published` counter does not receive the `channel` tag by default.

Gradle Groovy DSL example for a Spring Boot project using Spring Modulith **2.x** and a compatible BOM:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'org.springframework.modulith:spring-modulith-observability-api'
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'
    // Add the corresponding metrics registry/exporter when external observation is needed.
}
```

If `spring-modulith-starter-insight` is already used, core/Actuator are pulled in transitively. When source code uses the customizer API, confirm the API is actually on the compile classpath. For Spring Modulith 1.x, artifacts/versions may differ, so follow the documentation for that release line.

### 5.3. Do Not Double-Count Both Counter Types

A single event publication may be recorded in both the **all-events counter** and the **per-event counter**. They are two views of the same publication activity; do not sum both values to get a total, as that will **double-count**.

Likewise, do not treat a publication counter as the count of completed consumers. One event may be published once and received by two listeners; a listener may retry or fail. To measure processing outcomes, add consumer-side metrics and cross-check logs/traces or the Event Publication Registry if used.

## 6. Reading Metrics via Actuator and Spotting Abnormal Tags

In a development environment with Spring Boot Actuator and a registry, expose the necessary endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
```

`/actuator/prometheus` is only available when the Prometheus registry is present and the endpoint is exposed. In production, enforce access controls, management network restrictions, and expose only required endpoints; never publicly expose all of Actuator.

After the application emits at least one matching event:

```bash
# Currently registered meters.
curl -s http://localhost:8080/actuator/metrics

# Aggregate counter by module/event.
curl -s http://localhost:8080/actuator/metrics/module.events.published

# Per-event counter for OrderPlaced if named by this convention.
curl -s http://localhost:8080/actuator/metrics/module.events.published.orders.OrderPlaced
```

The per-event metric name follows the documentation's convention as an example. Before scripting against a name, **verify the actual meter name from `/actuator/metrics`**. Responses usually contain `measurements` and `availableTags`:

```json
{
  "name": "module.events.published.orders.OrderPlaced",
  "measurements": [
    { "statistic": "COUNT", "value": 34.0 }
  ],
  "availableTags": [
    { "tag": "module.identifier", "values": ["orders"] },
    { "tag": "channel", "values": ["web", "mobile", "store"] }
  ]
}
```

This is a **shortened illustrative JSON**, not actual output. Real results may include `description`, `baseUnit`, `module.name`, and other fields. In the good example, `channel` has only three values; if a `userId` tag appears with thousands of values, treat it as a signal to fix instrumentation.

### 6.1. Observing Time Series Count in Prometheus

With a Prometheus registry, the Micrometer name `module.events.published` is typically normalized (dots to underscores, counter suffix appended). Do not guess exact series names without checking `/actuator/prometheus`, as names and labels depend on registry/version.

Assuming the exporter exposes `module_events_published_total`, you can inspect series counts:

```promql
# How many series currently exist for this counter?
count(module_events_published_total)

# Series count by module (if module_identifier label exists).
count by (module_identifier) (module_events_published_total)

# Cluster-wide publication rate; compute rate before summing.
sum(rate(module_events_published_total[5m]))
```

Here `count(...)` counts the number of series returned by Prometheus at query time, **not the number of events**. `sum(rate(...))` reflects the total counter increment rate across matching series. Do not compare series count with successful order count.

### 6.2. Observing Impact Over Time

In a lab exercise with simulated data, you can try:

1. Publish 100 `OrderPlaced` events with the same `channel=WEB` but different `orderId`s. The web counter increments; the number of `channel` tag values does not grow.
2. Publish additional events with `MOBILE` and `STORE`. There are at most three `channel` values in the example model.
3. For the `userId` anti-pattern (conceptual illustration only; **do not deploy to shared environments**), each new user can create an additional meter with the same name. Compare that with grouping by an enum.
4. Inspect metric names, tag sets, meter count, and series count before/after; note the difference between **counter value** and **time series count**.

A small demo dataset does not prove a configuration is safe in production. What must be controlled is **the maximum value set possible as traffic and user counts grow**, not a handful of current test records.

## 7. Protecting the Application with MeterFilter and Detectors

**Fixing the tag source** is the top priority. Micrometer-level tools help detect or limit damage when flawed instrumentation reaches runtime.

### 7.1. Blocking Registration of Metrics with User-Identifying Tags

Micrometer provides `MeterFilter.ignoreTags(...)` to strip tags by key name before a meter is registered. Example guard configuration applied to the configured registry:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class MetricTagGuardConfiguration {

    @Bean
    MeterFilter ignoreIdentityTags() {
        // Strip unwanted tags if instrumentation still attaches them.
        return MeterFilter.ignoreTags("userId", "requestId", "traceId");
    }
}
```

In Spring Boot with `MeterRegistry` integration, `MeterFilter` beans can be applied to the Boot-managed registry. This is an illustrative example: key names must match the actual bad tags (including `user_id` or other variants), and a global filter can also affect meters outside Modulith's scope. Thus, **fix the customizer at the source**, then use filters as an extra defensive layer.

### 7.2. Capping Accepted Tag Value Counts

If a tag is supposed to have only a few values, you can cap its value count with `MeterFilter.maximumAllowableTags(...)`:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class ChannelCardinalityGuard {

    @Bean
    MeterFilter limitChannels() {
        return MeterFilter.maximumAllowableTags(
            "module.events.published.",
            "channel",
            4,
            MeterFilter.deny()
        );
    }
}
```

The `module.events.published.` prefix in this example targets per-event meters per the convention above, allowing up to four channel values (three channels plus one fallback such as `unknown` if designed). Once the limit is exceeded, new meters with unaccepted tag values may be denied **and corresponding measurements will be dropped**. Therefore, guardrails do not replace input validation, and related warnings must be monitored.

Thresholds are not a “safe default” for every application. Choose them based on business model, module/event counts, system scale, and monitoring goals.

### 7.3. HighCardinalityTagsDetector

Micrometer versions supporting `HighCardinalityTagsDetector` can detect **many meters sharing the same name** beyond a threshold. Example detector API published by Micrometer:

```java
// Example for Micrometer versions providing this API.
registry.config().withHighCardinalityTagsDetector();
```

The detector can emit alerts for investigation, yet it **does not block** adding meters and cannot detect cases where the application generates **dynamic meter names**. Some stacks also configure series-count thresholds/alerts in Prometheus or the monitoring backend. Combining code reviews with live monitoring is more effective than relying on any single signal.

## 8. If the System Has Already Emitted Metrics with User IDs

When you discover a counter carrying dynamic IDs, address both the **emission source** and **stored data copies**:

1. **Locate the tag source:** `ModulithEventMetricsCustomizer`, custom `ObservationConvention`, HTTP URI instrumentation, or custom `Counter.Builder` code. Also audit **dynamic metric names**.
2. **Fix the code:** remove `userId`/`requestId` or normalize to a bounded enum/group; deploy the fixed version.
3. **Verify in the application:** check `/actuator/metrics` and exported output; confirm no new tag values are emitted after the fix.
4. **Measure impact:** inspect registry meter counts, ingested series counts, quota alerts, or scrape errors; check if any instances still run the old version.
5. **Audit old data:** identify backends, retention, exports/dashboards, and handle according to internal data policies. Removing a tag in code does not automatically delete already-recorded series.
6. **Prevent recurrence:** add reviews for new tags, cardinality tests simulating many requests/users, and registry/backend guardrails where appropriate.

If you need to analyze user segments, consider **well-defined, governed cohorts** (such as `customer_tier=free|standard|premium`), after evaluating sensitivity and business need. Do not put `userId` or a unique per-user hash into tags just for lookup convenience.

## 9. Connection to the Module Graph, Actuator, and Tracing

A sound mental model of observability in Spring Modulith:

```mermaid
flowchart TB
    G["Module graph / /actuator/modulith"] --> Q["Architecture: modules and dependencies"]
    E["module.events.published"] --> A["Event emission counts by module / type"]
    S["Module entry spans"] --> R["Actual calls crossing module boundaries"]
    L["Logs / business audit"] --> X["Specific execution flow and state"]
    Q --> C["Compare design against runtime"]
    A --> C
    R --> C
    X --> C
```

For example, `orders` publishes `OrderPlaced` and `inventory` processes it:

- The publication counter can carry `module.identifier=orders` because `orders` **published the event**.
- The listener's module entry span can carry `module.identifier=inventory` because `inventory` **processed the event**.
- The module graph shows structural dependencies between modules.
- Traces/logs provide details on a specific request's journey, provided instrumentation, sampling, and context propagation are properly configured.

These are distinct questions. Do not add `userId` to a publication metric to try turning it into a trace, and do not use published event counts to assert that listeners succeeded. In asynchronous flows, span data can split across traces if context propagation is missing.

## 10. Metric Tag Design Checklist

| Question | Passes When |
| --- | --- |
| What aggregate question does this tag answer? | Has a clear operational, alerting, or statistical purpose |
| Is the value set bounded? | Backed by an enum, allowlist, or controllable value set |
| Can combinations grow with users/requests? | Does not use user ID, request ID, trace ID, or order ID as a tag |
| Can values be normalized or grouped instead of raw? | Uses route templates, outcome buckets, or valid event types |
| Is there a risk of exposing personal identifiers? | No identity or sensitive data placed in labels |
| Was the metric name checked too? | Does not generate distinct names per user/request |
| Was it verified via Actuator and the live registry? | Tag set, meter count, and series count match expectations |
| Are guardrails and cardinality monitoring in place? | Code review, detector, or filters configured as needed |
| Need to investigate a specific user? | Uses business data or controlled logs/traces instead of metric labels |

## 11. Key Points to Remember

**`userId` is unsuitable as a metric tag because its value set is large and grows with users.** Attaching it to a counter lets Micrometer create a separate meter for each combination of ID and other labels; collection/storage systems must handle many time series, while operators still do not get full per-user business history.

In Spring Modulith, keep bounded architectural tags like `module.identifier`, `module.event.type`, and `module.name`; when customizing per-event counters, only add business dimensions with controlled value sets like `channel`. Metrics reveal trends; the module graph clarifies boundaries; traces and logs help investigate individual executions; access-controlled business data supports per-user reconciliation.

**Removing user IDs from metric tags** both keeps the observability stack manageable and avoids replicating personal identifiers into monitoring systems.

## References

- [Spring Modulith 2.2 — Production-ready Features](https://docs.spring.io/spring-modulith/reference/2.2/production-ready.html): all-events metric, per-event counters, and `ModulithEventMetricsCustomizer`.
- [Spring Modulith — ModulithEventMetricsCustomizer API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html): contract for customizing domain event counters.
- [Micrometer — High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html): risks from user/request/trace IDs, detection, and remediation.
- [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): `ignoreTags(...)` and `maximumAllowableTags(...)`.
- [Micrometer — Meter Concepts](https://docs.micrometer.io/micrometer/reference/concepts/meters.html): meter IDs and principles for using tags.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): MeterRegistry, Actuator metrics endpoint, and exporting metrics.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): correlation, sampling, and trace context.
- [Prometheus — Data Model](https://prometheus.io/docs/concepts/data_model/): time series identified by metric name and label sets.

> **Note:** Java examples, endpoints, and series names are written for learning purposes. Artifacts and APIs may differ across Spring Boot, Spring Modulith, and Micrometer versions; verify dependency management and actual output in your real project. STEP 4 creates content, while technical review and refactoring are performed in the subsequent QA step.

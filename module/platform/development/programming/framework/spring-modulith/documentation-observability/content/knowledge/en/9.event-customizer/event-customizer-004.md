# Turning Event Attributes into Tags

In a Spring Boot application organized with **Spring Modulith**, a module can publish many domain events for other modules to react to. For example, the `order` module publishes `OrderPlaced` when an order is placed, while `notification` receives the event to send notifications. Knowing the **count** of `OrderPlaced` events published is useful, yet operations teams often also want to know whether those orders came from **web, mobile app, or physical store**.

Spring Modulith's **event metrics customizer** feature lets you convert a **bounded-value attribute** of an event into a **tag (label)** on the Micrometer Counter corresponding to that event type. Prometheus/Grafana can then calculate event publication rates by channel without manually creating a separate metric for each value.

This lesson belongs to the **Event customizer** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. The module uses Spring Modulith to generate application module boundary documentation, combining the module graph, Actuator, event metrics, tracing, and context propagation to verify how modules interact when a Spring Boot application runs. Here, we focus on **converting event attributes into tags in a controlled, verifiable way**.

After this lesson, you will be able to:

- Explain the relationship between an **event**, **`Counter`**, **tag key/value**, and **time series**.
- Distinguish the aggregate `module.events.published` counter from the individual counter for each event type.
- Register a `ModulithEventMetricsCustomizer` bean and attach tags to `Counter.Builder` based on data from an event class.
- Select, normalize, and constrain tag values to prevent **high cardinality** and data leaks.
- Inspect tags through Spring Boot Actuator and Prometheus/Grafana.
- Correctly evaluate limitations: counters measure **event publications**, not whether listeners processed them successfully.

> **Example scope:** Spring Modulith **1.4.x**, where `ModulithEventMetricsCustomizer` and `ModulithEventMetrics` provide the API for attaching tags to event counters. Examples use Java and Spring Boot versions compatible with the chosen Modulith release line. Spring Modulith 2.x may split observability API artifacts differently from 1.4.x; always verify against the matching BOM and Javadoc before copying dependencies.

## 1. From Event in Code to Metric on Dashboard

Suppose `OrderPlaced` carries two kinds of information:

1. `orderId` to identify **a specific order**.
2. `channel` as the order creation channel with three values: `WEB`, `MOBILE`, and `POS`.

The event is published from the `order` module:

```text
OrderPlaced(
  orderId = "f0c3...9a17",
  channel = WEB
)
```

When tracking metrics by channel, we want series such as:

```text
order.channel=web
order.channel=mobile
order.channel=pos
```

These are three fixed values, convenient for grouping and aggregating data. Conversely, if you use `orderId` as a tag, every order creates a new label combination; across millions of orders, the series count grows sharply and drives up costs.

```mermaid
flowchart LR
    EVENT["OrderPlaced(orderId, channel)"]
    CUT{"Choose attribute for tag"}
    OK["channel: WEB/MOBILE/POS"]
    BAD["orderId: distinct UUIDs"]
    CUSTOM["ModulithEventMetricsCustomizer"]
    TAG["order.channel=web"]
    METER["Individual counter for OrderPlaced"]
    QUERY["Prometheus/Grafana"]
    EVENT --> CUT
    CUT -->|"Small value set"| OK --> CUSTOM --> TAG --> METER --> QUERY
    CUT -->|"Unbounded values"| BAD
```

Tag customization operates at the **observability layer**. It does not alter the payload of the published event and does not automatically turn the event into a broker message. Event consumers still process the domain object via the existing event mechanism.

## 2. Two Event Metric Types and Where the Customizer Applies

Spring Modulith documentation describes two counter forms created to record domain events:

| Metric | Purpose | Customizer-Related Characteristics |
| --- | --- | --- |
| `module.events.published` | Aggregates event publications, carrying module/event type tags | Has default tags created by Spring Modulith |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Individual counter for an event type published by a module | **Target of `ModulithEventMetricsCustomizer` for adding business tags** |

In the individual counter naming pattern, `$moduleIdentifier` and `$simpleEventTypeName` are **dynamic name components**, not literal strings. For a module with identifier `order` and class `OrderPlaced`, the expected Micrometer name following the pattern is:

```text
module.events.published.order.OrderPlaced
```

Confirm the exact name at runtime, especially if module detection or event naming differs from your assumptions.

Common default tags:

| Counter | Base Tag | Meaning |
| --- | --- | --- |
| Aggregate | `module.event.type` | Published event type |
| Aggregate | `module.identifier` | Technical name / module identifier |
| Aggregate | `module.name` | Module display name |
| Individual counter | `module.identifier` | Publishing module |
| Individual counter | `module.name` | Module name |
| Individual counter after customizer | `order.channel` (user-declared) | Normalized value from the event attribute |

**Common point of confusion:** `ModulithEventMetricsCustomizer` is documented as the way to add tags to **individual event metrics**. Do not assume adding `order.channel` causes the aggregate `module.events.published` counter to carry that tag as well. To build a channel-level dashboard, query the specific tagged counter or intentionally design a separate custom metric when truly needed.

A single counter can split into multiple **time series**, each corresponding to a distinct tag combination. Consequently, increasing the number of tags or tag values directly affects monitoring costs.

## 3. Designing Events with Tag-Friendly Attributes

For example, the `order` module has a record:

```java
package com.example.shop.order;

import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(UUID orderId, Channel channel) {

    public OrderPlaced {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(channel, "channel");
    }

    public enum Channel {
        WEB,
        MOBILE,
        POS
    }
}
```

Here, `Channel` uses an enum so it can only accept the three defined values. A single event can carry both business identifiers and statistical attributes, yet **not every attribute makes a good metric tag**.

| Attribute | Good as a Tag? | Explanation |
| --- | --- | --- |
| `channel` = `WEB/MOBILE/POS` | Yes | Three bounded groups, easy to aggregate |
| `paymentMethod` = `CARD/CASH/TRANSFER` | Maybe | Needs stable definitions; avoid sensitive payment details |
| `priority` = `NORMAL/EXPRESS` | Maybe | Few values and operationally meaningful |
| `orderId` | No | Nearly every event has a new ID |
| `customerId` / email | No | High cardinality, plus security and privacy risks |
| Exact `totalAmount` | No | Creates too many series; if grouping is needed, use well-defined price tiers |
| `freeTextNote` / error message | No | Uncontrolled values that may contain sensitive data |
| `country` | Consider | If restricted to a finite list of codes, may fit; evaluate goals and group count |

An event may pass through multiple modules or retries. **A metric tag must reflect the attribute of the instrumented publication**, without assuming that value remains uniform in historical event logs or across event schema changes.

## 4. Declaring `ModulithEventMetricsCustomizer`

Spring Modulith's official extension mechanism is registering a Spring bean of type `ModulithEventMetricsCustomizer`. This interface receives a `ModulithEventMetrics` instance, allowing rules to be registered for **a specific event class**.

Java configuration example:

```java
package com.example.shop.configuration;

import com.example.shop.order.OrderPlaced;
import java.util.Locale;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration(proxyBeanMethods = false)
class EventMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer orderPlacedMetricsCustomizer() {
        return metrics -> metrics.customize(
            OrderPlaced.class,
            (event, builder) -> {
                String value = event.channel()
                    .name()
                    .toLowerCase(Locale.ROOT);

                builder.tag("order.channel", value);
            }
        );
    }
}
```

In this snippet:

1. `@Bean` registers the customizer in the Spring ApplicationContext.
2. `metrics.customize(OrderPlaced.class, ...)` scopes the rule to the **`OrderPlaced` event type**; it does not alter counters for all events.
3. The lambda receives the **event instance** and the **`Counter.Builder`** created by Modulith.
4. `event.channel().name().toLowerCase(Locale.ROOT)` converts the enum into one of three normalized values: `web`, `mobile`, or `pos`.
5. `builder.tag("order.channel", value)` appends the key/value pair to the event's individual counter, which the framework then registers and increments along the instrumentation path.

This code uses the overload:

```java
<T> ModulithEventMetrics customize(
    Class<T> type,
    BiConsumer<T, Counter.Builder> consumer
);
```

This is an **illustrative API signature** to explain the generic parameters; in your application, you only need the bean from the previous example. In Java, the lambda block makes it clear this is a `BiConsumer` mutating the builder rather than a function returning a new builder.

### What Does the Customizer Not Do?

- It does not create events or call `ApplicationEventPublisher.publishEvent()` on its own.
- It does not decide which module listens to the event or listener execution order.
- It does not measure listener execution duration; latency requires an appropriate timer/span.
- It does not produce Prometheus data when an exporter/registry has not been configured.
- It does not turn a publication counter into the count of events **successfully received**.

An event that was published while its listener failed can still increment the publication counter. When you need to detect processing failures, also inspect the Event Publication Registry, listener metrics/logs/traces, and retry mechanisms.

## 5. Setting Up Dependencies for Your Version Scope

For **Spring Modulith 1.4.x**, the customizer resides in `org.springframework.modulith.observability`. If you only declare `spring-modulith-starter-insight` in **runtime scope**, Java source files importing `ModulithEventMetricsCustomizer` will need the artifact containing that API on the **compile classpath**.

Maven example for the **1.4.x** line, assuming the Spring Modulith BOM and Spring Boot dependency management are already configured:

```xml
<dependencies>
    <!-- Customizer API required on the compile classpath in Modulith 1.4.x. -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-observability</artifactId>
    </dependency>

    <!-- Starter providing Actuator and Insight integrations. -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
        <scope>runtime</scope>
    </dependency>

    <!-- Needed only if scraping metrics with Prometheus. -->
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

The BOM manages **versions**, while dependency declarations control which artifacts appear at compile vs. runtime. Check the actual resolved version and compatible Spring Boot version. In **Spring Modulith 2.x**, current documentation instructs declaring `spring-modulith-observability-api` in compile scope when using customizers; therefore, **do not force 1.4.x artifact names onto all version lines**.

If using Gradle, ensure the customizer API artifact is in `implementation` and the Insight/registry artifacts needed at runtime are on the appropriate classpath. Gradle platform/BOM support must be configured before omitting individual dependency versions.

### Enabling Actuator for Inspection

Example for **local**:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus,modulith"
```

Spring Boot Actuator lets you query meters inside the process; `/actuator/prometheus` is only available when the Prometheus registry is present. In production, expose only minimal endpoints and enforce access controls/network restrictions on management endpoints. Simply adding tags in code does not require exposing Actuator publicly.

## 6. How `Counter.Builder` Creates Tagged Series

Suppose we publish three events:

```text
OrderPlaced(orderId=A, channel=WEB)
OrderPlaced(orderId=B, channel=MOBILE)
OrderPlaced(orderId=C, channel=WEB)
```

Instrumentation creates/uses counters with the matching tags, so conceptually the series look like this:

| Individual Meter for OrderPlaced | `order.channel` | Illustrative Increment Count |
| --- | --- | ---: |
| `module.events.published.order.OrderPlaced` | `web` | 2 |
| `module.events.published.order.OrderPlaced` | `mobile` | 1 |
| `module.events.published.order.OrderPlaced` | `pos` | 0 or series not yet created |

If no event from the POS channel has occurred yet, **the POS series may not exist**. Do not assume a POS counter is pre-registered at 0 before any data is observed.

Beyond `order.channel`, series may also carry default tags such as `module.identifier` and `module.name`. Two series sharing a metric name but differing in tag values are stored and queried by the backend as two separate time series.

### Calculating Cardinality

Suppose metrics involve 5 event types, 4 modules, and 3 valid channels. If every combination actually occurs, a rough upper bound on distinct series for these labels is:

```text
5 event types × 4 modules × 3 channels = at most 60 combinations
```

This is only a simplified model to understand label impact; individual counter names already embed event type and module, so real series calculations must consider each metric name along with other labels like instance, job, and environment. Adding `orderId` with 100,000 values pushes potential combinations into hundreds of thousands or more. Therefore, tag choices should be **reviewed like a monitoring API design change**.

## 7. Reading Tags via Actuator

When the app runs locally and `OrderPlaced` events have been published, list meters:

```bash
curl -s http://localhost:8080/actuator/metrics
```

Look up the individual counter by the name recognized by the framework:

```bash
curl -s \
  http://localhost:8080/actuator/metrics/module.events.published.order.OrderPlaced
```

**Illustrative** output:

```json
{
  "name": "module.events.published.order.OrderPlaced",
  "measurements": [
    { "statistic": "COUNT", "value": 3.0 }
  ],
  "availableTags": [
    { "tag": "order.channel", "values": ["web", "mobile"] },
    { "tag": "module.identifier", "values": ["order"] }
  ]
}
```

Actual output may also include `description`, `baseUnit`, `module.name`, or other tags. Here `COUNT=3.0` is an illustrative total across matching series. **Take metric and tag names directly from the real response** to avoid mistakes when naming conventions or versions differ.

You can filter by tag:

```bash
curl -s \
  'http://localhost:8080/actuator/metrics/module.events.published.order.OrderPlaced?tag=order.channel:web'
```

When the filter is active, `COUNT` reflects only the series matching `order.channel=web` in the queried **instance**. With multiple Spring Boot instances, you need a metrics backend scraping all instances to calculate a system-wide total.

### Checking the Aggregate Counter Separately

In parallel, inspect:

```bash
curl -s http://localhost:8080/actuator/metrics/module.events.published
```

Because the customizer adds tags to the **individual event metric**, do not assume the aggregate counter also shows `order.channel`. When analyzing by channel, query the tagged individual counter or intentionally design a separate custom metric. Trying to force non-documented customization onto every counter can make dashboards inconsistent.

## 8. Viewing Labels in Prometheus/Grafana

When the Prometheus registry is present and the endpoint is exposed on an authorized network:

```bash
curl -s http://localhost:8080/actuator/prometheus
```

Micrometer converts names/tags into Prometheus format. For example, `module.events.published.order.OrderPlaced` **may** be normalized into something like:

```text
module_events_published_order_OrderPlaced_total
```

And the `order.channel` tag may become `order_channel`. **These are illustrative names**, not a normalization guarantee across all Micrometer/Prometheus versions. Always check actual metric/label names from the raw output or Prometheus series explorer before writing queries.

Assuming the real series name is confirmed, common PromQL queries include:

```promql
# OrderPlaced publication rate by channel, in events/second:
sum by (order_channel) (
  rate(module_events_published_order_OrderPlaced_total[5m])
)
```

```promql
# Publications in the last 30 minutes by channel:
sum by (order_channel) (
  increase(module_events_published_order_OrderPlaced_total[30m])
)
```

These examples carry prerequisites: metric and label names must be exact, Prometheus must scrape the relevant instances, and the query window must contain enough samples. `rate()` and `increase()` are standard for counters because they handle counter resets when a process restarts.

### Dashboard Insights

A dashboard can answer questions such as:

- Over the past 15 minutes, which channel published the most `OrderPlaced` events?
- Did the event rate from `mobile` drop abnormally compared to mobile checkout HTTP traffic?
- After a deploy, did any unexpected tag values appear outside `web`, `mobile`, and `pos`?
- Did channel ratios shift due to user behavior or a bug in tag naming/mapping?

To diagnose accurately, cross-check numbers against HTTP metrics, logs, and traces. **Event counters do not confirm how many valid orders were committed**, nor whether notification emails were actually delivered.

## 9. Normalizing Tag Values Before Recording Metrics

Good label selection rules typically include:

1. **Few values with clear bounds:** enums or system-controlled business categories.
2. **Stability:** avoid renaming values like `mobile` → `app` across releases because historical data splits across series.
3. **No sensitive data:** avoid customer IDs, emails, phone numbers, access tokens, addresses, or free-form text.
4. **No uncontrolled external input:** values from client headers/query strings can be unbounded or deliberately noisy.
5. **Fallback for unknown values:** map unrecognizable inputs to `other` or `unknown` instead of minting new labels indefinitely.
6. **Separate technical keys from display labels:** e.g., key `order.channel`, value `web`; dashboards can display "Ordered from Website" without changing stored labels.

In the enum example in Section 3, the record checks non-null upon construction, so the customizer does not need null handling itself. If your system reads event data from an unconstrained message schema, normalize and validate values **before publishing the event** or inside an explicit classifier function. Never return an event-specific ID from a fallback mapping on invalid input.

### If You Must Group Amounts

Never put exact monetary amounts into labels, such as `order.amount=985432.18`. If operational needs genuinely demand it, design **finite** buckets with clear, consistent rules (e.g., `small`, `medium`, `large`) and evaluate the impact of threshold changes. Choosing buckets is a business and operational decision, not a built-in Spring Modulith feature.

### Multiple Customizers Modifying the Same Event

If multiple customizer beans add tags to the same event type, agree on tag-name ownership and avoid colliding keys or conflicting values. Prefer keeping tag rules for an event centralized where they are easy to review. Never rely on accidental bean execution order to determine the final value of the same tag.

## 10. Differences Between Event Tags, Span Attributes, and Log Context

The event metrics customizer adds labels to a **Micrometer Counter**. It does not automatically attach the same labels to **tracing spans**, nor does it alter log MDC or fields on the event itself.

| Component | Added Data | Best Used For |
| --- | --- | --- |
| Counter tag `order.channel=web` | Low-cardinality label for time series | Dashboards, rate/frequency statistics by group |
| Span attribute `order.channel` | Metadata on a single instrumented execution | Investigating a specific trace |
| Log field `orderId` | Business value for looking up an event/order | Correlating errors, retries, processing history |
| Module graph | Module boundary relationships at source level | Verifying valid dependencies and module responsibilities |

When `OrderPlaced` is handled by `@ApplicationModuleListener` on another thread, tracing context may need propagation across executors/messages; sometimes the listener runs under a new trace. The publication counter can still increment when the event is published even if the listener span is not in the same trace. Thus, for full cross-module observability, combine:

- **Module graph / `ApplicationModules.verify()`** to check module structure.
- **Event metrics** to see event publication rates grouped by tags.
- **Tracing** to investigate sampled execution paths.
- **Event Publication Registry and logs** to track listener successes, failures, or retries.

Never use a counter's `order.channel` tag to infer which module hosts the listener. Consumer modules must be verified through listeners, the registry, the dependency graph, or listener-side observability signals.

## 11. Common Mistakes When Turning Attributes into Tags

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Cannot compile import of `ModulithEventMetricsCustomizer` | Observability API missing from compile classpath | Check the API artifact matching your Modulith version |
| Missing `module.events.published.order.OrderPlaced` | No valid event published, module unrecognized, or instrumentation missing | Check event path, starter/observability, and meter list |
| Aggregate counter exists, `order.channel` missing | Customizer targets the individual counter, not the aggregate by default | Query the exact individual event metric |
| Individual counter exists without the new tag | Bean not scanned, or event class in customizer differs from actual runtime class | Check package scan, event type, bean, runtime meter tags |
| Counter only has `web`, missing `pos` | No POS publication yet or data not yet recorded in registry | Publish a test POS event and inspect |
| One channel has multiple spellings | Unnormalized mapping, e.g., `WEB`, `web`, `Website` | Normalize with an enum or explicit converter |
| Dashboard suddenly has thousands of series | Tag carries dynamic values like UUIDs/IDs | Remove dynamic tags, check series count/cost |
| PromQL returns no data | Metric/tag name changed after normalization | Inspect raw `/actuator/prometheus`, verify labels |
| Tag exists on metric but missing in trace | Counter tags and span attributes are separate mechanisms | Configure tracing/observation separately if needed |
| Metric increments while notification never sends | Counter measures publication; listener may be failing | Inspect listener status, registry, logs, and retries |
| Renaming `OrderPlaced` breaks old charts | Individual counter name is tied to event type | Assess dashboard/alert impact during refactors |

An event schema change or naming convention change can **split historical and current data into two separate series**. When upgrading, update dashboards and record the cutover timestamp so operators do not mistake a sudden drop for a business outage.

## 12. Hands-on Exercise and Verification

**Scenario:** A Spring Boot application has an `order` module publishing `OrderPlaced` and a `notification` module consuming it. The event carries `orderId` and `channel`. The goal is to track publication counts across three channels: `web`, `mobile`, `pos`.

**Step 1 — Design the event.** Create `OrderPlaced(UUID orderId, Channel channel)` with a three-value enum and null checks. Explain why only `channel` should become a metric tag.

**Step 2 — Configure dependencies.** Pick the right Spring Modulith release line, add Insight/observability and the customizer API to the appropriate compile classpath. For Prometheus, add the registry and Actuator per project setup.

**Step 3 — Register the customizer.** Create a `ModulithEventMetricsCustomizer` bean for `OrderPlaced.class`, calling `builder.tag("order.channel", ...)` and normalizing values to lowercase.

**Step 4 — Publish targeted events.** Trigger two `WEB` events, one `MOBILE` event, and one `POS` event, confirming all four actually invoke `publishEvent()`. If transactions are used, ensure the test path commits or reaches publication as configured.

**Step 5 — Check Actuator.** List meters, locate the individual counter name, inspect `availableTags`, and use `?tag=order.channel:web` to filter series. The expected count for `web` is 2 if exactly those four publications were recorded and no other test events ran on the same instance.

**Step 6 — Check Prometheus.** Read the raw endpoint and note the actual metric and label names. Write a PromQL `rate()` or `increase()` query grouped by the channel label. Remember that a 5-minute window needs sufficient scrapes for meaningful results.

**Step 7 — Intentionally try a bad tag.** On a practice branch, temporarily switch the tag to `orderId` to see why each new ID creates a new series. **Never deploy this change to production or environments with customer data**; after observing the concept, revert to `channel`.

**Step 8 — Verify interpretation accuracy.** Cause the notification listener to fail in a controlled way; verify the publication counter still does not prove listener success. Cross-check the Event Publication Registry, logs, and traces as configured.

**Step 9 — Compare with the module graph.** Generate boundary documentation with Spring Modulith, distinguish publisher `order` from consumer `notification`, and explain the limits of a metric tag for identifying module dependencies.

**Expected outcome:** metrics data contains the `order.channel` label with the exact allowed values; dashboards can group `OrderPlaced` publications by channel; series count stays bounded; and learners do not confuse event publication with delivery/processing.

## Version-Specific References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): describes aggregate and individual event counters plus customizer examples.
- [Spring Modulith 1.4 — `ModulithEventMetrics` API](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/observability/ModulithEventMetrics.html): the two `customize(Class, BiConsumer)` and `customize(Class, Function)` overloads.
- [Spring Modulith — `ModulithEventMetricsCustomizer` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html): customizer interface and functional scope.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): Counter semantics and the importance of rates.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator metrics endpoint and Prometheus registry.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()` and `increase()` when aggregating counters.

**Takeaway:** turning event attributes into tags is an **observability data design** decision. Choose attributes with bounded values, normalize them consistently, verify real metrics, and combine multiple signals when evaluating behavior across application modules.

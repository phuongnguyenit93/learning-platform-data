# Choosing Low-Cardinality Tags

Spring Modulith can record **published domain events** using Micrometer counters. With `ModulithEventMetricsCustomizer`, development teams can also attach information from each event to the metric: order channel, customer segment, or outcome category. This lets dashboards answer business questions such as "are mobile orders rising or falling?" while keeping the architectural view by **application module**.

However, a tag taken directly from an event can also cause an operational incident. If you attach `orderId` or `eventId` to a counter, every new order can create **a new meter/time series**. After one day, the number of time series can grow linearly with order volume even though every event has the same type. That is the **high cardinality** problem.

This lesson belongs to the **Event customizer** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` topic. The goal is to select appropriate **low-cardinality tags** when observing cross-module events in Spring Boot, understand Spring Modulith's customizer API accurately, and verify metrics with Actuator/Prometheus. Selected labels should aid behavioral analysis without causing uncontrolled series growth.

> **Scope:** Examples use the `ModulithEventMetricsCustomizer` API available in Spring Modulith versions supporting this feature (the API was introduced in 1.4). Check your project's BOM, dependency tree, and version documentation before applying. Default metric names below follow Spring Modulith documentation; series names exported to Prometheus may be normalized differently.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain `tag`, `meter`, `time series`, and **cardinality** in Micrometer/Prometheus.
2. Distinguish **low-cardinality** labels (bounded values, few variants) from **high-cardinality** labels (values growing per request, user, or event).
3. List the default tags in Spring Modulith event metrics and the scope of `ModulithEventMetricsCustomizer`.
4. Write a customizer using enums/bounded value sets instead of passing business IDs to `Counter.Builder`.
5. Estimate how many series can arise when combining multiple tags, even when each tag has bounded values.
6. Verify created meters and tag-value counts after publishing events, distinguishing **publish** from **consume**.
7. Decide when to use metrics versus traces, logs, and correlation IDs.

## 2. How Does Cardinality Relate to Application Events?

In Micrometer, a meter is distinguished by its **name** and its **set of tag keys/values**. Two counters with the same name but differing by one tag value are two distinct meters. When exported to a metrics backend, they typically appear as separate **time series**.

For example, an event publication metric with the `order.channel` tag:

~~~text
module.events.published.order.OrderPlaced{order.channel="web"}
module.events.published.order.OrderPlaced{order.channel="mobile"}
module.events.published.order.OrderPlaced{order.channel="partner"}
~~~

These lines illustrate the **concept of meters and tags**, not verbatim text from a Prometheus endpoint. Metric names in the backend may transform dots, letter casing, and counter suffixes.

If `order.channel` only takes one of three values—`web`, `mobile`, and `partner`—it has **low cardinality**. Even across millions of orders, the number of distinct values stays at three. Conversely, if the tag is `order.id`, every new order introduces a new ID and value counts grow with traffic.

| Tag | Example Values | Assessment | Reason |
| --- | --- | --- | --- |
| `module.identifier` | `order`, `inventory` | Usually low | Application module list is bounded by design. |
| `module.event.type` | `OrderPlaced`, `PaymentAuthorized` | Usually low | Set of event types is defined in code. |
| `order.channel` | `web`, `mobile`, `partner` | Low | Enum or fixed lookup table. |
| `customer.segment` | `retail`, `business` | Low | Controlled grouping values. |
| `outcome` | `success`, `failure` | Low when normalized | Must use only a predefined set of outcomes. |
| `region` | `north`, `central`, `south` | Low if well-defined | Do not use arbitrary customer address strings. |
| `order.id` | UUID per order | Very high | A new value appears for nearly every event. |
| `event.id` | UUID per publication | Very high | Variant count grows with publication volume. |
| `user.id`, `email` | User ID or email | Very high | Causes series explosion and privacy risks. |
| `trace.id` | Trace ID per request | Very high | Used for trace correlation, not as a metric tag. |
| `error.message` | Arbitrary exception text | High/unstable | Error text may include IDs or variable data. |
| `amount` | Exact monetary amount | High | Nearly continuous values; bucket only if genuinely needed. |

**Low cardinality does not just mean a tag "looks short."** Strings like `1`, `2`, `3` look very short, yet if they are order IDs, the value space is unbounded. Cardinality is determined by **how many distinct values can arise in production**, not string length.

## 3. Why Can Series Count Grow Multiplicatively?

Suppose an event type has two tags:

- `order.channel`: three values `web`, `mobile`, `partner`.
- `customer.segment`: two values `retail`, `business`.

The maximum number of tag combinations for a single meter name is:

\[
N_{\text{series}} \leq 3 \times 2 = 6
\]

If you add `payment.method` with four values, potential combinations become:

\[
N_{\text{series}} \leq 3 \times 2 \times 4 = 24
\]

With multiple modules, event types, instances, and environments, total series grow further. Spring Modulith counters also create a dedicated metric per event type, so the **number of meter names** is part of your storage budget too. In a Prometheus backend, instance/job labels and extra series from meter/registry types can make actual series counts differ from a simple estimate.

As a high-level example, with 4 distinct metric names, 3 channels and 2 customer segments per metric, and 3 instances, up to `4 × 3 × 2 × 3 = 72` series combinations can exist for those labels. This is a **theoretical ceiling**, not a guaranteed count: only combinations actually recorded and exported will exist.

~~~mermaid
flowchart LR
    A["One event type"] --> C["channel: 3 values"]
    C --> S["segment: 2 values"]
    S --> R["Up to 6 tag combinations"]
    R --> I["3 instances"]
    I --> N["Up to 18 series for that metric"]
~~~

**Design rule:** count not just each tag's individual cardinality, but the **product across dimensions**. A tag with seven values may be acceptable alone, yet unsuitable when combined with ten other dimensions.

## 4. Event Metrics Provided by Spring Modulith

According to Spring Modulith documentation, when event observability is enabled for a supported version, publications are recorded via two counter groups:

| Logical Meter | Content | Available Tags per Documentation |
| --- | --- | --- |
| `module.events.published` | Aggregate counter of published events | `module.event.type`, `module.identifier`, `module.name` |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Individual counter for an event type in a module; can add domain tags | `module.identifier`, `module.name` |

The second name is a **name pattern**: `$moduleIdentifier` and `$simpleEventTypeName` are substituted with the actual module and event, e.g. conceptually `module.events.published.order.OrderPlaced`.

`ModulithEventMetricsCustomizer` lets you customize the counter **specifically for each event type** by accessing `Counter.Builder`. This is the right place to add meaningful grouping tags such as sales channel or customer segment. The customizer is not a mechanism to dump every event field onto metrics, nor does every event need extra tags.

### Publication vs. Consumption

Distinguish the execution moments:

~~~mermaid
sequenceDiagram
    participant HTTP as HTTP / order service
    participant Pub as ApplicationEventPublisher
    participant Metric as Event publication counter
    participant Listener as inventory listener
    participant DB as Database

    HTTP->>DB: Save order
    HTTP->>Pub: publish OrderPlaced
    Pub->>Metric: Record publication if instrumentation is active
    Pub-->>Listener: Listener receives event (possibly async)
    Listener->>DB: Reserve stock
    Note over Listener,DB: Consumer may fail or be retried
~~~

The `module.events.published` counter reports **published events**, not how many listeners succeeded. One event may be received by multiple consumers; a listener may fail, retry, or be skipped depending on configuration. Measuring consumer latency/errors requires separate listener instrumentation or system-level signals.

The Event Publication Registry (when configured with an appropriate backing store) can track incomplete publications and support reprocessing mechanisms. Nor does the registry **turn a publish counter into a metric counting successful processing**.

## 5. How to Choose Tags Before Writing a Customizer

For each tag you plan to add to an event metric, answer four questions:

1. **What is the operational question?** For example, distinguishing published orders between web and mobile channels to track a campaign or verify an integration.
2. **What is the maximum value set?** A three-element enum has a clear bound. A client-submitted string usually does not.
3. **Which other dimensions does it combine with?** Event type, module, instance, region, outcome, and infrastructure labels all multiply series counts.
4. **Are values stable, consistent, and safe?** If the same concept is recorded as `MOBILE`, `mobile`, and `m-app`, it creates three unnecessary series.

For our shop example:

| Question | Candidate Tag | How to Normalize |
| --- | --- | --- |
| Which channel did the order come from? | `order.channel` | Enum: `web` / `mobile` / `partner` |
| Which customer segment does the order belong to? | `customer.segment` | `retail` / `business` |
| Which module published the event? | Use built-in `module.identifier` | Do not add a semantically duplicate tag. |
| How many publications of `OrderPlaced`? | Use the individual metric per event type | Do not add an event ID to count individual publications. |
| Which specific order failed? | Do not add a metric tag | Use logs/traces/correlation or authorized business records. |
| Which user triggered the event? | Do not add a user ID | Check authorized business audit sources. |
| What is the order amount? | Use a few value buckets only if needed | E.g., `small` / `medium` / `large`, not exact amounts. |

**Do not add a tag just because the event has that field.** A field useful on a domain object is not necessarily useful for grouping time-series metrics.

## 6. Event Example with Controlled Values

Suppose the `order` module publishes an `OrderPlaced` record containing an ID for business reconciliation, sales channel, and customer segment:

~~~java
// com.example.shop.order.OrderPlaced
package com.example.shop.order;

import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        SalesChannel channel,
        CustomerSegment segment) {

    public OrderPlaced {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(channel, "channel");
        Objects.requireNonNull(segment, "segment");
    }

    public enum SalesChannel {
        WEB, MOBILE, PARTNER
    }

    public enum CustomerSegment {
        RETAIL, BUSINESS
    }
}
~~~

This is Java 17+ code. `orderId` exists to identify the order in business logic, yet **will not be placed into metric tags**. `channel` has only three cases and `segment` has only two, making them suitable as aggregation labels.

A service in the `order` module can publish the event using `ApplicationEventPublisher`:

~~~java
package com.example.shop.order;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
public class OrderService {

    private final ApplicationEventPublisher publisher;

    public OrderService(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public void place(UUID orderId) {
        // In real code, persist the order and manage transactions properly.
        publisher.publishEvent(new OrderPlaced(
                orderId,
                OrderPlaced.SalesChannel.MOBILE,
                OrderPlaced.CustomerSegment.RETAIL));
    }
}
~~~

This snippet illustrates the publication point and does not fully depict transactions, persistence, idempotency, and event reliability. Do not treat it as a complete production business template.

## 7. Configuring `ModulithEventMetricsCustomizer` with Bounded Tags

Spring Modulith provides the interface:

~~~text
org.springframework.modulith.observability.ModulithEventMetricsCustomizer
~~~

The customizer receives a `ModulithEventMetrics` object, on which you call `customize(Class<T>, BiConsumer<T, Counter.Builder>)` to adjust the builder when handling events of that matching type.

Configuration example:

~~~java
package com.example.shop;

import com.example.shop.order.OrderPlaced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration(proxyBeanMethods = false)
public class EventObservabilityConfiguration {

    @Bean
    ModulithEventMetricsCustomizer orderEventTags() {
        return metrics -> metrics.customize(
                OrderPlaced.class,
                (event, counter) -> {
                    counter.tag(
                            "order.channel",
                            switch (event.channel()) {
                                case WEB -> "web";
                                case MOBILE -> "mobile";
                                case PARTNER -> "partner";
                            });

                    counter.tag(
                            "customer.segment",
                            switch (event.segment()) {
                                case RETAIL -> "retail";
                                case BUSINESS -> "business";
                            });
                });
    }
}
~~~

This is the core of the lesson:

- **Right extension point:** the `ModulithEventMetricsCustomizer` bean customizes counter creation for the `OrderPlaced` event type; it is not called manually on each publish.
- **Right API:** the callback receives `event` and `Counter.Builder`. Calling `tag(key, value)` adds a label to the builder.
- **Right cardinality:** `order.channel` has at most 3 values and `customer.segment` has at most 2, yielding at most 6 combinations for one metric name before other dimensions.
- **No ID exposure:** `orderId` remains on the event for business logic, while the callback never reads that ID to add a tag.
- **Right purpose:** the counter tracks publications by channel/segment, not listener success counts.

If an event arrives with an unknown channel, **normalize it into a bounded category** such as `other` or reject invalid input at the domain boundary. In the enum example above, all values are enumerated, so the `switch` needs no arbitrary string branch.

### Dependencies to Note

Per Spring Modulith documentation, you can enable Insight/observability support with the appropriate runtime dependency. When **writing code referencing the customizer interface**, the API artifact is needed in **compile scope**:

~~~xml
<dependencies>
    <!-- Use a version compatible with your project's Spring Modulith BOM. -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-observability-api</artifactId>
    </dependency>

    <!-- Runtime instrumentation: use the starter providing observability support. -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-starter-insight</artifactId>
        <scope>runtime</scope>
    </dependency>

    <!-- Expose Actuator metrics and/or Prometheus as needed. -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
~~~

The snippet above **omits fixed versions** because projects should rely on a compatible BOM/parent. The starter may already pull in several dependencies; inspect the dependency tree before declaring extras. Even if an application only needs to customize event metrics, confirm that instrumentation records counters in your running version. A tracing backend is a separate system; exporting metrics to Prometheus does not require installing OTLP tracing.

## 8. Bad Example: Putting IDs into Tags

The following snippet is an **anti-pattern—do not use it in an application**:

~~~java
// DO NOT DO THIS:
metrics.customize(OrderPlaced.class, (event, counter) -> {
    counter.tag("order.id", event.orderId().toString());
});
~~~

If 100,000 distinct orders are published, `order.id` can generate up to 100,000 label combinations for a single metric (before adding other dimensions), causing meter/series counts to grow with traffic. Problems can strike inside the application itself when the registry creates meters, **even before Prometheus scrapes**.

Switching from `order.id` to `event.id` or `trace.id` does not solve the issue. Nor should you embed UUIDs in **metric names** such as `module.events.published.order.ABC-123`: renaming merely shifts the explosion from tags to meter names.

### What If You Actually Need to Look Up a Specific Event?

Pick the tool matching the question:

| Question | Appropriate Data | Why |
| --- | --- | --- |
| How many `OrderPlaced` events/minute? | Counter and `rate`/`increase` | Aggregated data by event type. |
| What is the breakdown by channel? | Counter with `order.channel` | Channel is a bounded label. |
| Was event ID `E123` published? | Structured application logs, publication/business table (if any) | Needs lookup of one specific record. |
| Listener received the event, why did it fail? | Correlated traces/logs, consumer metrics, business data | Publish counter does not reflect processing results. |
| Which module causes latency on a request? | Module spans and HTTP spans with context | Needs execution path, not just event counts. |

With Micrometer Observation, high-cardinality data can be placed into **high-cardinality key values** meant for tracing when appropriate, rather than low-cardinality metric tags. Even then, do not blindly push personal IDs or sensitive data into traces: enforce security, sampling, retention, and access-control policies.

## 9. Event Customizer and Tracing: Two Different Extensions

The name "event customizer" can mislead people into thinking adding a tag automatically produces matching traces. In reality:

- `ModulithEventMetricsCustomizer` customizes **event publication counters** via Micrometer `Counter.Builder`.
- `ModulithObservationConvention` handles **observation conventions** for module interactions; its scope and tag keys are a separate concern.
- Spring Boot/Micrometer Tracing can emit **spans** when tracing handlers and exporters are configured; a counter customizer **does not create spans**.
- Asynchronous event listeners may require **context propagation** to link telemetry back to the originating request; adding a metric tag will not repair a broken trace ID.

~~~mermaid
flowchart TB
    Event["Publisher sends OrderPlaced"] --> Modulith["Spring Modulith event observability"]
    Modulith --> C["Publication counter"]
    C --> Custom["ModulithEventMetricsCustomizer"]
    Custom --> Meter["Counter + channel/segment tags"]
    Meter --> Prom["Micrometer registry → Actuator/Prometheus"]
    Event -. "If instrumented + context propagated" .-> Listener["Asynchronous listener"]
    Listener --> Span["Observation/Trace if configured"]
    Listener --> ErrorMetric["Processing success/failure metric if instrumented"]
~~~

Key distinction: **publication counters** measure emissions; **listener processing** measures consumption attempts and outcomes. Never use a publication chart to conclude "every listener processed cleanly once."

## 10. Measuring Consumer Errors While Keeping Cardinality Low

If you want to analyze listeners, create a **separate metric for processing attempts** with a name that cannot be confused with the publication counter:

~~~java
package com.example.shop.inventory;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public class InventoryEventMetrics {

    private final MeterRegistry meters;

    public InventoryEventMetrics(MeterRegistry meters) {
        this.meters = meters;
    }

    public void record(String outcome) {
        String normalized = switch (outcome) {
            case "success" -> "success";
            case "business_rejected" -> "business_rejected";
            case "retryable_failure" -> "retryable_failure";
            default -> "other";
        };

        Counter.builder("shop.event.consumer.attempts")
                .tag("consumer.module", "inventory")
                .tag("event.type", "OrderPlaced")
                .tag("outcome", normalized)
                .register(meters)
                .increment();
    }
}
~~~

This snippet illustrates **a custom application convention**, not a default Spring Modulith metric. In a real project, prefer an enum for `outcome` instead of strings where possible and record at the listener boundary so exceptions are not missed.

A listener can be retried, so `shop.event.consumer.attempts` measures **processing attempts**, not unique events. To measure unique completed events, combine this with business status records or the publication registry and appropriate idempotency rules.

## 11. Protecting the System with a Cardinality Budget

Even when every tag has a small value set, combining too many tags can still produce thousands of series. Before rolling out, establish a **cardinality budget** for each metric:

| Item | Review Question |
| --- | --- |
| Metric name | How many metric names are generated per module/event type? Are dynamic values embedded in names? |
| Tag keys | How many grouping dimensions exist? Which ones are genuinely needed for dashboards/alerts? |
| Tag values | At most how many values per dimension, and is there an explicit `other` branch? |
| Max combinations | Does the product of value counts fit within the budget? |
| Instance count | After multiplying by instance/job/environment, do series stay within budget? |
| Scrape interval | Will larger metric payloads inflate CPU, network, or storage? |
| Tag lifecycle | Will renaming an enum/group create both old and new series during rollout? |

For new tags, **test scaling under load**: if you run 10,000 events across the same set of valid categories, the number of distinct meters by tag **must not scale with 10,000**. Counter values increase, while the number of series combinations stabilizes once all categories appear.

### Guardrail with Micrometer MeterFilter

Micrometer supports `MeterFilter` policies such as `maximumAllowableTags` to prevent excessive tag values when a metric family exceeds a threshold. Illustrative example for an app already using Micrometer:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class MetricSafetyConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> limitChannelTags() {
        return registry -> registry.config().meterFilter(
                MeterFilter.maximumAllowableTags(
                        "module.events.published.",
                        "order.channel",
                        4,
                        MeterFilter.deny()));
    }
}
~~~

Here the prefix targets per-event individual metric names; capping `order.channel` at four values is a **safety net**, not a design goal. Once the cap is exceeded and `deny()` triggers, **new meters may be dropped**, causing missing metrics; never use this as a crutch to mask an unbounded tag set. Log/alert on it and fix the unnormalized tag source immediately.

Capabilities and APIs of `MeterFilter` can vary across Micrometer versions; verify docs and actual meter lists before enabling guardrails in production.

## 12. Verifying Tags After Running the Application

To verify the customizer works, observe at least two events with different channels and know the exact publication count emitted. Example Actuator configuration for a development environment:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
~~~

The Prometheus registry must be included in dependencies to use `/actuator/prometheus`; exposure alone does not install the registry.

### Step 1 — Start Up and Check Endpoints

~~~bash
curl -i http://localhost:8080/actuator
curl -i http://localhost:8080/actuator/metrics
curl -i http://localhost:8080/actuator/prometheus
~~~

If port or base path differs from the default, adjust the URL accordingly. HTTP `404` can mean a missing dependency, unexposed endpoint, or wrong path; `401/403` indicates authentication/authorization is required.

### Step 2 — Publish Events Across Multiple Bounded Groups

In a local/test environment, trigger at least one `OrderPlaced` with `channel=WEB` and one with `channel=MOBILE`, then inspect the counters. If the application has no order-creation endpoint yet, trigger events via tests or existing business flows rather than adding debug APIs to production.

Expected logical example:

~~~text
OrderPlaced(order-1, WEB, RETAIL)
OrderPlaced(order-2, WEB, RETAIL)
OrderPlaced(order-3, MOBILE, BUSINESS)

Publication counter by channel/segment:
  web + retail       → count increments by 2
  mobile + business  → count increments by 1
~~~

Strings like `order-1`, `order-2` are merely illustrative business IDs; **they do not appear as tags**.

### Step 3 — Check Metrics via Actuator

First list meters at `/actuator/metrics`. With the default meter names described in documentation, try:

~~~bash
curl -i http://localhost:8080/actuator/metrics/module.events.published
curl -i http://localhost:8080/actuator/metrics/module.events.published.order.OrderPlaced
~~~

The second path assumes the module identifier is `order` and the simple event class name is `OrderPlaced`. If your project assigns a different module ID, retrieve the exact metric name from Actuator. In the response, check `availableTags`, counter measurements, and the combinations of `order.channel` and `customer.segment`.

Do not verify the customizer by checking only the aggregate `module.events.published` counter: the customizer applies to the **individual event counter**, so domain tags may not appear on the aggregate counter.

### Step 4 — Check Prometheus Exposition

~~~bash
curl -i http://localhost:8080/actuator/prometheus
~~~

Look for series matching the event publication metric root name and normalized labels. Dot-separated meter names in Micrometer may become underscore-separated with a `_total` suffix in Prometheus; read the exact names from the output. Tag keys containing dots may also be converted according to backend rules.

With Prometheus scraping active, publish more events across several scrape intervals and verify that **counter values increase** while **the number of tag values stays within the allowed set**. If event publishing grows and series count grows alongside each event, search for tags holding IDs or dynamic metric names.

### Step 5 — Estimate Active Meter Count

In a test environment, you can inspect the registry for the actual meter name:

~~~java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.MeterRegistry;

// Place inside a test or local diagnostic snippet with MeterRegistry injected.
String eventMeterName = "module.events.published.order.OrderPlaced";

long uniqueMeters = registry.getMeters().stream()
        .map(Meter::getId)
        .filter(id -> id.getName().equals(eventMeterName))
        .count();

System.out.println("Meters for OrderPlaced: " + uniqueMeters);
~~~

Here `registry` is an injected `MeterRegistry` variable in a test/diagnostic block; this snippet is not a standalone Java program. Once all channel/segment combinations have been published, the meter count for this event type should plateau at the number of combinations seen. This count may differ from Prometheus series counts because backends add infrastructure labels or secondary series.

## 13. Handling Tricky Cases

### Client Field Is a Free-Form String

Suppose a client sends `channel="ios-app-v27-beta"` or arbitrary values. Passing it verbatim into a tag makes labels unbounded. Map it to one of the allowed categories or reject invalid input at the domain layer:

~~~java
static String normalizeChannel(String raw) {
    if (raw == null) {
        return "other";
    }

    return switch (raw.trim().toLowerCase(java.util.Locale.ROOT)) {
        case "web" -> "web";
        case "mobile", "ios", "android" -> "mobile";
        case "partner" -> "partner";
        default -> "other";
    };
}
~~~

This helper is for inputs not modeled as an enum. If the `other` bucket grows too large, add data-quality checks—never automatically turn each `other` value into a new tag.

### A Bounded Dimension Still Has Too Many Values

For instance, country codes are technically bounded, yet hundreds of countries combined with several other dimensions still produce large series counts. Consider grouping into predefined regions if dashboards only need regional granularity.

### Dynamic Event Names or Package Moves

Spring Modulith names individual counters using the module identifier and simple event type name. Renaming a module or event class can change the metric name. Refactoring plans must account for old vs. new dashboards and alerts; never try to "stabilize" names by embedding UUIDs or user strings into metric names.

### Diverse Error Types

Never use exception messages as `failure.reason`. Define a bounded grouping enum such as `validation`, `stock_unavailable`, `upstream_failure`, and `other`. When operators need stack traces or detailed error codes for a specific run, inspect logs and traces instead.

### Metrics Track Publication, Not Final Transaction State

Counters only reflect **the event/moment observed by instrumentation**. Never infer from them that a transaction committed according to business rules, that consumers finished, or that data is synchronized everywhere. Answering those questions requires publication state, logs/traces, and real business data evidence.

## 14. Incident Investigation: Dashboard Suddenly Shows Thousands of Series

One day, Prometheus begins reporting continuously growing series for `OrderPlaced` even though event volume has barely changed. After checking `/actuator/metrics`, operations discovers a newly deployed customizer added `customer.id` to every individual event counter.

Remediation steps:

1. Identify the metric name and tag key driving series growth. Compare unique values of `customer.id` over time.
2. Inspect the customizer, metric conventions, and recent commits. Confirm an ID field is being passed directly to `Counter.Builder`.
3. Remove that tag or replace it with a small group that dashboards actually need, such as `customer.segment`.
4. Verify the fresh registry after the fix; confirm the meter count for that event type stabilizes as traffic grows.
5. Monitor memory/series usage and old data retention in the backend; removing the tag at the source **does not immediately delete previously stored series**.
6. Update dashboards/alerts to use the new label and annotate the change so operators do not misinterpret the before/after transition.

In emergencies, `MeterFilter` can cap tag values at the risk of dropping metrics. The durable fix remains **correcting the instrumentation design**.

## 15. Hands-On Exercise

Using a Spring Boot/Spring Modulith application with an `order` module and an `OrderPlaced` flow in a test environment:

1. **Verify the module graph.** Confirm the `order` module is detected properly and the event class sits in the designed API package.
2. **Enable event observability.** Check dependencies, startup logs, and event publication metric names in `/actuator/metrics`.
3. **Add the customizer.** Use `ModulithEventMetricsCustomizer` to attach `order.channel` and `customer.segment` as shown.
4. **Publish multiple events.** Exercise three channels, two customer segments, and varying order IDs; predict at most six tag combinations for the meter name.
5. **Inspect metrics.** Compare counter values with publication counts, checking `availableTags` and Prometheus series.
6. **Intentionally test the anti-pattern in an isolated test.** Add `order.id` as a tag and publish many IDs; observe how meters/series grow, then restore the safe design.
7. **Examine the consumer side.** If an `inventory` listener exists, trigger a controlled failure and explain why the publication counter neither decrements nor flips to "failure" based on listener results.
8. **Document the design decision.** Every tag must have a description, maximum value set, dashboard consumer, and handling rule for out-of-set values.

Recording template:

| Metric/Tag | Expected Value Set | Observed Distinct Values | Scales with Event Count? | Decision |
| --- | --- | --- | --- | --- |
| `module.identifier` | Fixed modules | … | … | Keep default tag |
| `order.channel` | web/mobile/partner | … | … | … |
| `customer.segment` | retail/business | … | … | … |
| `order.id` (bad test) | Nearly one ID per event | … | … | Remove |

### Self-Check Questions

1. Why are both short and long UUIDs unsuitable as metric tags per order ID?
2. How does the `module.events.published` counter differ from the individual counter for `OrderPlaced`?
3. Is `ModulithEventMetricsCustomizer` used to customize `Counter.Builder` or to create tracing spans?
4. Why can adding two tags with three and two values create up to six series for one metric?
5. Why can even a tag with just 200 values cause pressure when combined with multiple other dimensions?
6. When a publish counter increments yet the listener fails, which signals should you check?
7. If `MeterFilter.maximumAllowableTags` starts denying new meters, is dashboard data still complete?
8. A request has a `traceId` and an event has an `eventId`: which should be a metric tag, and which should be used for detailed lookups?
9. The customizer adds a label to the individual event metric, yet you check the aggregate counter and do not see it. Why might that happen?
10. After renaming an event class, why might previous Prometheus queries stop returning new data?

## 16. Summary

Choosing low-cardinality tags is essential when **customizing event metrics in Spring Modulith**. The `ModulithEventMetricsCustomizer` API lets you enrich individual publication counters with information from domain events, provided you choose **small, bounded, operationally meaningful value sets**. Module identifier, event type, channel, and customer segment are far better suited than order ID, event ID, user ID, or exception messages.

Remember: **publication metrics** answer "how many publications occurred per group?", whereas **traces/logs, event publication state, and business data** reveal per-case root causes and consumer outcomes. Verifying tags through Actuator, Prometheus, and actual meter counts keeps modular interactions observable without runaway series costs.

## References

- [Spring Modulith — Production-ready Features, Observability Metrics, and Event Metrics Customizer](https://docs.spring.io/spring-modulith/reference/production-ready.html).
- [Spring Modulith API — ModulithEventMetricsCustomizer](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html).
- [Spring Modulith API — ModulithEventMetrics](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetrics.html).
- [Micrometer — Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html).
- [Micrometer — High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html).

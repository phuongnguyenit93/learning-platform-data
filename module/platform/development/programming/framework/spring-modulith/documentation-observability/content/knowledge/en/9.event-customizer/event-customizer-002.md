# When to Add Tags Based on Event Content

> **Chapter:** Event customizer  
> **Learning Module:** `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`  
> **Direction:** Use Spring Modulith to generate documentation for application module boundaries and observe interactions between parts of a Spring Boot application. Learn the module graph, Actuator, event metrics, tracing, and context propagation to verify modular architecture in production.
>
> **Core Question:** When measuring a domain event with Spring Modulith, when should you extract part of the event content as a **metric tag**, and when should that data stay in **logs/traces** or a dedicated business metric?

## 1. Opening Scenario: Same Event, Multiple Business Segments

Suppose a sales system has an application module `order` that publishes `OrderCompleted`. The event carries information: whether the order was created from `WEB`, `MOBILE`, or `PARTNER`, the fulfillment type `SHIP` or `PICKUP`, the order ID, the amount, and the completion timestamp.

Spring Modulith can already record how many times `OrderCompleted` is published. However, the operations team wants to answer: **"Over the past 15 minutes, has the publication rate of completed order events from the PARTNER channel dropped unusually?"**

With only the total event count for `order`, dashboards struggle to distinguish each channel. Attaching a tag `sales.channel=WEB|MOBILE|PARTNER` to the **individual counter for `OrderCompleted`** helps the team test that exact hypothesis.

Conversely, if you need to answer **"Which listeners did order ID 8c41… go through and where did it fail?"**, you should not add `orderId` as a metric tag. Order IDs are nearly unique per event, creating excessive time series. Use **traces, logs with a correlation ID, and event processing records** instead.

The difference lies in the purpose:

- **Metric tag:** groups large volumes of events by a small set of meaningful values to compare trends, rates, and alerts.
- **Trace/log:** investigates a specific event, order, or execution flow.
- **Event Publication Registry:** tracks publication status to transactional listeners within the configured scope.
- **Business data verification:** confirms the final effect is correct, such as inventory deducted or an invoice issued.

### Learning Objectives

After this lesson, learners will be able to:

1. Decide **whether** a tag derived from a domain event's payload is needed, based on a concrete operational question.
2. Distinguish low-cardinality tags from high-cardinality identifiers/values and estimate time-series cost.
3. Use `ModulithEventMetricsCustomizer` to add tags to the individual counter for an event type.
4. Read customized metric values using Spring Boot Actuator by the exact registered metric/tag names.
5. Avoid confusing **event published** with **listener processed**, **business outcome**, or **transaction committed**.
6. Establish a workflow for reviewing, testing, and governing tag changes in a Spring Boot system using Spring Modulith.

## 2. Metrics Available Out of the Box Before Customization

As part of its observability support, Spring Modulith publishes two types of **Micrometer Counters** for instrumented domain event publications:

| Meter Name (Logical Form) | Purpose | Default Tags Described in Documentation |
|---|---|---|
| `module.events.published` | Aggregate counter for domain event publications | `module.event.type`, `module.identifier`, `module.name` |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Individual counter for a single event type of a module | `module.identifier`, `module.name`; business tags can be added |

For example, if the module identifier is `order` and the event type is `OrderCompleted`:

```text
module.events.published
module.events.published.order.OrderCompleted
```

**Do not add these two counters together** to compute the total publication count. They represent the same activity at two different levels of granularity. The `COUNT` value is the number of increments recorded within the registry/process scope and observation window.

Spring Modulith provides the `ModulithEventMetricsCustomizer` mechanism to **customize the individual counter for each event type**. Therefore, before adding a tag, check whether the default metrics/tags already answer your question. If you only need to know which module published which event, `module.identifier` and `module.event.type` are usually enough.

### Boundary Between Structure and Runtime

`ApplicationModules`, `Documenter`, and `/actuator/modulith` expose the **module architecture** and recognized dependency relationships; the metrics above show **observed event publications**. An edge `inventory → order` in the module graph may exist because the consumer references the publisher's `OrderCompleted` type; an increment in the `OrderCompleted` counter indicates an instrumented publication, yet still does not prove that the inventory listener completed.

## 3. Decision Rules: When Is It Worth Adding a Tag?

A tag derived from event content is only genuinely useful when it satisfies **all** of the following conditions:

1. **There is a concrete operational question.** For example, comparing `OrderCompleted` rates between `WEB` and `PARTNER` to detect faults or evaluate operations.
2. **Values extracted from the event belong to a bounded, stable set.** For example, an enum with three sales channels; the number of groups must be small enough for the metrics backend to handle.
3. **The value exists and is meaningful at publication time.** Do not use a tag like `consumer.success=true` if listener success is only known later.
4. **It does not duplicate existing dimensions.** If you can already filter by `module.identifier=order`, you do not need a second tag `source.module=order`.
5. **The series cost is acceptable** when combined with existing tags and backend labels (instance, environment, cluster, etc.).
6. **It contains no sensitive data or individual identifiers.** Avoid placing customer information or free-form content into metric labels.
7. **There is an owner and a usage policy.** Tag names, allowed values, dashboards, and alerts should be documented to prevent silent changes.

Without a clear operational purpose, do not add a tag simply because the event happens to carry that field.

### Decision Flow

```mermaid
flowchart TD
    Q["What question needs answering?"] --> I{"Tracking a specific event / ID?"}
    I -- "Yes" --> L["Use traces, logs, registry, and business data"]
    I -- "No" --> G{"Need to group publication counts / rates?"}
    G -- "No" --> K["Keep default metrics"]
    G -- "Yes" --> D{"Are default tags sufficient?"}
    D -- "Yes" --> K
    D -- "No" --> B{"Does payload have a bounded, stable, safe group?"}
    B -- "No" --> O["Regroup or choose another observability signal"]
    B -- "Yes" --> P{"Are expected series count and publish-time semantics sound?"}
    P -- "No" --> O
    P -- "Yes" --> T["Add tag with ModulithEventMetricsCustomizer"]
    T --> V["Verify metrics / dashboards / business impact"]
```

### Do and Don't Scenarios

| Data from Event | Add Metric Tag? | Explanation |
|---|---|---|
| `channel=WEB/MOBILE/PARTNER` | **Likely yes** | Small, stable set; fits channel-based operational dashboards |
| `fulfillment=SHIP/PICKUP` | **Likely yes** | Bounded set; helps isolate issues by fulfillment type |
| `region=APAC/EMEA/AMER` | **Depends on need** | Useful if dashboards must distinguish regions; omit if a reliable region tag already exists |
| `orderId` (UUID) | **No** | Each order creates a unique value, growing series linearly with orders |
| `customerId`, email, phone number | **No** | High cardinality and privacy concerns |
| `orderAmount=109.95` | **Do not use raw values** | Unbounded values; consider fixed buckets if price-band questions truly exist |
| `productSku` with millions of items | **Usually no** | Large set that changes with the catalog |
| `errorMessage` or free-form URL | **No** | Unbounded values and may contain sensitive data |
| `eventType=OrderCompleted` | **Usually unnecessary** | The individual counter name already includes the event type; the aggregate counter has the event type tag |
| `listenerStatus=SUCCESS` at publish time | **No** | Listener status is not yet known when the event is published |
| `paymentMethod=CARD/CASH/BANK_TRANSFER` | **Possibly** | Only when the event already carries a determined payment type and dashboards genuinely need it |

**Core condition:** the tag value must represent *an attribute of the event at the time it is recorded*, from a controlled set of values. It must never pretend to report the outcome of a downstream processing step.

## 4. Cardinality: Why You Must Limit Tags

Micrometer identifies a meter by **name + tag set**. Two counters with the same name but different tags are two distinct measurement series. When exported to Prometheus or a similar system, each label combination creates an additional time series.

Suppose you want to attach three attributes to `OrderCompleted`:

| Tag | Valid Values |
|---|---:|
| `sales.channel` | 3 |
| `sales.fulfillment` | 2 |
| `sales.region` | 5 |
| **Maximum combinations for one meter/event type** | **3 × 2 × 5 = 30** |

The number **30** is the *theoretical combinatorial limit* if every combination occurs. In practice, it may be lower. However, backends also attach labels such as instance/pod, job, and environment; for example, those same 30 combinations across **8 instances** create up to around **240 series** for a single metric within the same scrape scope, before counting any other labels.

If you also add `orderId` with roughly 200,000 values, potential combinations skyrocket. The system can suffer from:

- Higher memory/CPU usage and meter count in the application.
- Higher storage, network, and query costs in the backend.
- Slow dashboards or queries returning too many series.
- Difficulty writing stable alerts when labels constantly churn.

**Cardinality is not just the value count of each individual tag.** You must consider the **Cartesian product** across all existing tags and monitoring-system labels.

### Normalizing Instead of Using Raw Values

If the business needs to view order value tiers, use fixed, meaningful buckets:

```text
Raw data: 17.50, 85.00, 356.00, 928.00, ...
Candidate tag: amount.band=LOW|MID|HIGH
```

Define bucket boundaries according to business needs, versioning, and explicit currency units. Custom buckets lose granularity; if your goal is **value distribution**, consider `DistributionSummary` or a semantically appropriate histogram rather than merely counting events per bucket.

For data that does not come from an enum, a normalization layer is mandatory:

```java
static String normalizeChannel(String raw) {
    if (raw == null) {
        return "UNKNOWN";
    }

    return switch (raw.trim().toUpperCase(java.util.Locale.ROOT)) {
        case "WEB" -> "WEB";
        case "MOBILE" -> "MOBILE";
        case "PARTNER" -> "PARTNER";
        default -> "OTHER";
    };
}
```

This function caps the tag at a maximum of five values, including `UNKNOWN` and `OTHER`. **Never** fall back to `raw` on unexpected input, because that breaks the cardinality constraint.

## 5. Event Example: Modeling Groupable Attributes

For example, in the `order` application module, the `OrderCompleted` event carries an ID for correlation, a sales channel, and a fulfillment type:

```java
// src/main/java/com/acme/shop/order/OrderCompleted.java
package com.acme.shop.order;

import java.util.Objects;
import java.util.UUID;

public record OrderCompleted(
        UUID orderId,
        Channel channel,
        Fulfillment fulfillment) {

    public OrderCompleted {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(channel, "channel");
        Objects.requireNonNull(fulfillment, "fulfillment");
    }

    public enum Channel {
        WEB, MOBILE, PARTNER
    }

    public enum Fulfillment {
        SHIP, PICKUP
    }
}
```

The two fields `channel` and `fulfillment` are low-cardinality enums attached to the event at publication time. `orderId` remains on the event for business logic and correlation, but is not converted into a metric tag.

Example publisher:

```java
// src/main/java/com/acme/shop/order/OrderManagement.java
package com.acme.shop.order;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
public class OrderManagement {

    private final ApplicationEventPublisher publisher;

    public OrderManagement(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public void complete(
            UUID orderId,
            OrderCompleted.Channel channel,
            OrderCompleted.Fulfillment fulfillment) {

        // In a real application: validate and persist the order state.
        publisher.publishEvent(new OrderCompleted(
                orderId, channel, fulfillment));
    }
}
```

This snippet is a **minimal illustration**. Transactional event publication, database commits, and real order handling must be designed separately. The publication metric count does not prove that a transaction succeeded or that listeners finished.

## 6. Implementing `ModulithEventMetricsCustomizer` Within Scope

### 6.1. Required Dependencies

Assuming the project manages Spring Modulith versions using a BOM compatible with Spring Boot, Gradle can be configured as follows:

```groovy
dependencies {
    // Actuator + observability for the application at runtime.
    runtimeOnly "org.springframework.modulith:spring-modulith-starter-insight"

    // Required so application Java code can compile against the Customizer SPI.
    implementation "org.springframework.modulith:spring-modulith-observability-api"
}
```

`spring-modulith-starter-insight` places observability support on the runtime classpath. `spring-modulith-observability-api` is required on the compile classpath **if your source code directly imports** `ModulithEventMetricsCustomizer`. If your project declares dependencies differently, verify the exact versions and resolved artifacts.

Not every Spring Modulith version splits artifacts identically. The current Javadoc documents this API since the **1.4** line; the code guidance below aligns with the **2.2.0** Javadoc line. If using a different version, consult the documentation for that specific version.

### 6.2. Registering the Configuration Bean

```java
// src/main/java/com/acme/shop/config/EventMetricConfiguration.java
package com.acme.shop.config;

import com.acme.shop.order.OrderCompleted;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration
class EventMetricConfiguration {

    @Bean
    ModulithEventMetricsCustomizer orderCompletedMetricTags() {

        return metrics -> metrics.customize(
                OrderCompleted.class,
                (event, builder) -> {
                    builder.tags(
                            "sales.channel",
                            event.channel().name());

                    builder.tags(
                            "sales.fulfillment",
                            event.fulfillment().name());
                }
        );
    }
}
```

Explanation:

- `@Bean` registers the customizer into the Spring ApplicationContext so Spring Modulith picks up the configuration when initializing metric instrumentation.
- `metrics.customize(OrderCompleted.class, ...)` targets only the **individual counter for the event type** `OrderCompleted`.
- The lambda receives the actual event and `io.micrometer.core.instrument.Counter.Builder`; it appends tags to the builder before the metric is recorded.
- `event.channel().name()` produces only one of three values: `WEB`, `MOBILE`, `PARTNER`.
- `event.fulfillment().name()` produces only one of two values: `SHIP`, `PICKUP`.
- Combining both tags creates at most **3 × 2 = 6** groups for this event counter, before other labels.

**Keep the customization function lightweight, pure, and predictable:** read values already present on the event; do not call databases, REST APIs, or heavy computations to build tags. Telemetry collection must avoid side effects and failures on the business execution path.

### 6.3. Why Does the Customizer Target an Event Class Instead of a Metric Name?

The `ModulithEventMetricsCustomizer` API accepts a `ModulithEventMetrics` instance; from there, `customize(Class<T>, BiConsumer<T, Counter.Builder>)` binds configuration to a **Java event type**. As a result, the code clearly expresses grouping logic directly from that event's payload without manually reconstructing counter names.

The Javadoc also defines an overload:

```java
<T> ModulithEventMetrics customize(
        Class<T> type,
        java.util.function.Function<
                T, io.micrometer.core.instrument.Counter.Builder> factory);
```

The `Function` overload lets you customize how the **`Counter.Builder` is created**; the `BiConsumer` overload modifies an already-created builder. If you only need to **add tags**, `BiConsumer` is sufficient and simpler. There is no need to manually build a separate `Counter` with the same name or replace the existing instrumentation.

### 6.4. Do Not Confuse with `ModulithObservationConvention`

`ModulithObservationConvention` is the extension point for **module invocation observations**, such as describing the name/context of a call crossing a module boundary. It serves a different purpose from `ModulithEventMetricsCustomizer`.

| What You Need to Do | Appropriate Tool |
|---|---|
| Add `sales.channel` from `OrderCompleted` payload to the individual event counter | `ModulithEventMetricsCustomizer` |
| Customize how observations are described when entering an application module | `ModulithObservationConvention` |
| Count business outcomes after a listener successfully updates inventory | A measurement at **processing completion** or appropriate registry data |
| Track a specific event ID | Logs/traces with correlation and controlled data scope |

In particular, the event metrics customizer **does not create individual spans per event**; it configures counters. Do not use it as a substitute for tracing or context propagation.

## 7. Reading Metrics After Tagging via Actuator

### 7.1. Exposing the Endpoint in a Test Environment

In a Spring Boot web application with Actuator enabled, configure exposure appropriately:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,modulith"
```

By default, many Spring Boot versions only expose `health` over HTTP. To view `metrics`, you must configure exposure while ensuring the endpoint is enabled, access permissions are allowed, the web server is running, and the management port/base path is correct.

Invoke:

```bash
curl -i http://localhost:8080/actuator/metrics
```

If the individual counter has been registered from an actual event and the module identifier is `order`, the `names` list may contain:

```json
{
  "names": [
    "module.events.published",
    "module.events.published.order.OrderCompleted"
  ]
}
```

This is an **abbreviated illustrative payload**; a real application contains many other meters. Immediately after startup before any instrumented event occurs, the counter may not appear yet.

### 7.2. Inspecting the Counter by Event Type

```bash
curl -s http://localhost:8080/actuator/metrics/module.events.published.order.OrderCompleted
```

Example after firing several events:

```json
{
  "name": "module.events.published.order.OrderCompleted",
  "measurements": [
    { "statistic": "COUNT", "value": 9.0 }
  ],
  "availableTags": [
    {
      "tag": "sales.channel",
      "values": ["WEB", "MOBILE", "PARTNER"]
    },
    {
      "tag": "sales.fulfillment",
      "values": ["SHIP", "PICKUP"]
    },
    {
      "tag": "module.identifier",
      "values": ["order"]
    }
  ]
}
```

**Do not treat this example as a mandatory schema across all versions.** Fields such as `description`, `baseUnit`, and `module.name` may also appear; `COUNT` and `availableTags` reflect the series actually recorded.

### 7.3. Filtering by Tag

For example, to inspect only events from the `PARTNER` channel:

```bash
curl -G \
  --data-urlencode "tag=sales.channel:PARTNER" \
  "http://localhost:8080/actuator/metrics/module.events.published.order.OrderCompleted"
```

Filtering by two tags simultaneously:

```bash
curl -G \
  --data-urlencode "tag=sales.channel:PARTNER" \
  --data-urlencode "tag=sales.fulfillment:SHIP" \
  "http://localhost:8080/actuator/metrics/module.events.published.order.OrderCompleted"
```

The Actuator endpoint accepts `tag=key:value` parameters, which may be repeated; the returned value is the aggregated result across matching meters. If the query returns empty, check the **metric name, availableTags, tag values, whether the event has been published, and endpoint access permissions**.

**Do not convert meter names into Prometheus naming conventions** when querying `/actuator/metrics`; this API uses Micrometer's logical meter names. Converting dots to underscores and adding suffixes such as `_total` applies only in the corresponding exporter/backend.

## 8. Experiment: Proving the Tag Answers the Original Question

Suppose in a low-traffic test environment, the team publishes 10 `OrderCompleted` events:

| Channel | SHIP | PICKUP | Total |
|---|---:|---:|---:|
| WEB | 3 | 2 | 5 |
| MOBILE | 1 | 2 | 3 |
| PARTNER | 2 | 0 | 2 |
| **Total** | **6** | **4** | **10** |

Provided **all 10 events are recorded by instrumentation, no other publications occur, and the application does not restart**, the deltas of the individual counter per tag should reflect the distribution above.

Execution steps:

1. Start the application with the observability dependency, customizer bean, `metrics` endpoint, and appropriate access configuration.
2. Record the baseline of `module.events.published.order.OrderCompleted` before publishing the batch; if the meter does not exist yet, treat the test baseline as 0.
3. Publish events with controlled test data: 5 WEB, 3 MOBILE, 2 PARTNER; record the exact `channel/fulfillment` pairs.
4. Query the total metric, then filter by `sales.channel` and the combination `sales.channel + sales.fulfillment`.
5. Compare the **deltas**, not just absolute numbers, because the registry may hold data from earlier runs.
6. Trigger a controlled error inside a listener; confirm the publish counter still reflects only publications, not consumer success status.
7. When multiple instances exist, note the specific instance and time window; if using a shared backend, check whether queries sum multi-pod series properly.

### What Must Be Demonstrated?

- **Correct semantics:** 10 instrumented publications sum to 10 across groups within the test scope; they do not multiply by listener count.
- **Correct tag count:** with two enums, potential combinations are bounded at 6.
- **Correct behavior:** events are still published and listeners still operate just as they did before adding telemetry.
- **Meets operational need:** answers "what is the `OrderCompleted` rate from PARTNER?" without creating a separate series per order ID.

## 9. Event Tags Do Not Indicate Consumer Success

Consider an `OrderCompleted(channel=PARTNER, fulfillment=SHIP)` published by the `order` module. There are two listeners: `inventory` and `notification`.

```mermaid
flowchart LR
    O["order: publish OrderCompleted"] --> C["Counter published\\nsales.channel=PARTNER"]
    O --> I["inventory listener"]
    O --> N["notification listener"]
    I --> S["Update inventory"]
    N --> M["Send notification"]
```

A single publication may increment the individual counter for `PARTNER` once, while:

- The `inventory` listener runs successfully.
- The `notification` listener may run later, fail, or retry.
- Event publication to listeners can be tracked by the Event Publication Registry **if a backing registry and appropriate listeners are configured**.
- Final outcomes such as "inventory was updated" require business data to verify.

**Do not add a `processed=SUCCESS` tag to the `published` counter by assumption.** Success status can only be determined **after** the event is processed; putting it on the publish metric is the wrong point in time and invites misinterpretation.

If the requirement is **"How many listeners processed successfully per channel?"**, measure it where the listener actually completes, using the registry or a dedicated business metric. Even then, distinguish listener completion from final side effects on external systems.

### Retries and Multiple Listeners

| Runtime Event | Instrumented Publish Counter | What Else to Check |
|---|---|---|
| One event, three listeners | May increment for one publication | Did all three listeners run/complete? |
| Listener fails then retries without republishing | Does not inherently increment again on retry | Publication state, retry logs |
| Business request is retried and publishes a new event | May increment for the new publication | Idempotency, correlation, transaction |
| Transaction rolls back after calling publish | Publish counter alone cannot confirm commit | DB state, transaction logs |
| An event of a different type is published | The `OrderCompleted` individual counter does not represent it | Correct meter name and event type |

Observability configuration and domain event scope can vary across versions, so always tie conclusions to the actual build, instance, and time window.

## 10. When to Choose Another Solution Instead of Adding a Tag?

### 10.1. Need to Inspect a Specific Order or User

Use a correlation ID in traces/logs (with access controls) and look up database/registry state. Do not create metric series by `orderId`, `customerId`, or email.

### 10.2. Need Amount Ranges, Processing Duration, or Percentiles

Counters with tags are suited for **counting** across a few categories, not measuring continuous distributions. If you want p95 checkout latency, use a `Timer`; if you need value distributions, consider a `DistributionSummary`/histogram. Avoid adding a `latencyMs=...` tag per request.

### 10.3. Need Outcomes After an Asynchronous Step

Take measurements at **listener completion**, in the publication registry, or at the business step that determines the outcome. You cannot attach a nonexistent `listenerStatus` to an event at publication time.

### 10.4. Only Need Event Type or Module

Use the aggregate metric with default tags or the existing individual counter. Avoid duplicating `module` or `eventType` under new custom tag names.

### 10.5. Need Categorization When an Event Field Has Unbounded Values

Apply standardized buckets/enums, drop fine-grained values, or use logs/traces. Add tags only after normalization rules and tests are in place.

### 10.6. Need to Change Names, Descriptions, or Tags of Module Invocation Spans

That falls under observation conventions, not the event counter customizer. Those two mechanisms solve different problems.

## 11. Principles for Sustainable Tag Design

### 11.1. Names Must Reflect True Meaning

`sales.channel` is the sales channel when `OrderCompleted` is published. Do not name a tag `source=ok` or `result=success` without specifying *success at which stage*. Ambiguous names lead dashboard authors to misuse them.

### 11.2. Values Must Stay Stable Across Versions

If `WEB` changes to `ONLINE` in a new version, dashboards filtering on `WEB` lose data even though business behavior has not changed. Maintain a contract for tag names and supported values; when changing them, update queries/alerts together and account for historical data.

### 11.3. Use Enums or Bounded Mappings

If payload values come directly from external requests, `web`, `Web`, `WEB`, and junk strings may become separate labels. Normalize before recording metrics; handle `UNKNOWN` and `OTHER` with consistent rules.

### 11.4. Avoid Personal Information or Secrets

Even a low-cardinality tag can be sensitive if it exposes a personal attribute unnecessary for monitoring. Only send the minimum data required for operational goals to metrics systems, and review access permissions and retention.

### 11.5. Limit the Number of Tags per Meter

Adding even one bounded tag multiplies combinations with all other tags. During code review, require stating the **maximum cardinality**, instance count, and which dashboards will use the label.

### 11.6. Keep Publish Semantics Consistent

If an event has `sales.channel=PARTNER`, the counter only tells you how many instrumented publications occurred for that channel. Do not relabel it as "PARTNER orders processed successfully" on a dashboard without a corresponding completion measurement.

### 11.7. Do Not Create Duplicate Observations

When Spring Modulith already instruments publication, do not manually increment another counter with equivalent name/tags at the same call site just to add `sales.channel`. Use the customizer SPI properly, then verify increment counts.

## 12. Controlling Series Explosion Risk

Several Micrometer mechanisms can help detect or guard against accidental tag explosion:

- **Monitor meter/series counts** by critical metric names and groups; check after deployments.
- **`HighCardinalityTagsDetector`** can help detect meter names with too many tag combinations. It spots high-cardinality symptoms via meter counts; it does not prove which tag caused it or catch every case such as random suffixes inside **metric names**.
- **`MeterFilter.replaceTagValues`** can collapse values into a bounded set when the instrumentation site cannot be fixed immediately.
- **`MeterFilter.maximumAllowableTags`** can enforce a defensive cap until the emitting source is fixed.

These measures are **additional safeguards**, not a replacement for proper tag design in the event/customizer. For instance, the riskiest pattern is adding an `orderId` tag and hoping a filter rescues backend costs; measuring by ID is fundamentally unsuitable for metrics.

### Reviewing Tag Changes Before Merge

| Review Question | Example Passing Answer |
|---|---|
| Which dashboard needs the new tag? | `OrderCompleted` rate by sales channel |
| Where does the tag value come from? | `OrderCompleted.Channel` enum already present at publish time |
| How many values exist? | 3 fixed values |
| How many series does combining with other tags add? | At most 3 × 2 groups per event counter, before backend labels |
| Does it contain IDs, personal data, or secrets? | No |
| Does it distort published semantics? | No; only groups publications |
| Is there a test and post-deploy monitoring plan? | Yes; compare baseline/deltas per group |
| Which team owns the tag and queries? | Observability / orders team |

## 13. Common Errors and Troubleshooting

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| `/actuator/metrics` returns 404 | Metrics not exposed, Actuator missing, wrong port/base path | Check dependencies, exposure, management access |
| `module.events.published.order.OrderCompleted` missing | Event not instrumented or module identifier differs from example | Publish a controlled event, read `/actuator/metrics`, check module detection |
| Counter exists but `sales.channel` is missing | Customizer bean not scanned, missing API/observability runtime, event type mismatch | Check startup config, bean, and the exact individual counter |
| `sales.channel` has both `web` and `WEB` | Unstable payload/normalizer | Normalize enum/mapping before recording |
| Too many series | Tag contains IDs or unbounded values, or too many tags combined | Remove IDs, bucket values, and review all label dimensions |
| `COUNT` does not match request count | A request may publish 0, 1, or multiple events; counter is cumulative | Publish logs, baseline/delta, and proper event filtering |
| Metric resets after deployment | Counter lives in a new process | Use `rate`/`increase` in the backend with instance labels |
| Trace misses listener while metric increments | Sampling, exporter, instrumentation, context propagation, or listener never actually ran | Cross-check logs, registry, and tracing config |
| Publish counter increments while inventory is unchanged | Publication ≠ successful processing | Check Event Publication Registry, listener logs, DB |
| Alert stops firing after enum value change | Dashboard/query still filters on old label | Update tag contract and adjust alerts |
| Metric has a different name in Prometheus | Exporter normalizes meter/tag names | Inspect actual Prometheus output and distinguish from Actuator names |
| Compilation error after adding customizer | `spring-modulith-observability-api` missing on compile classpath or wrong API version | Check dependencies and Javadoc for the matching version |

A working endpoint still does not prove the business flow is right; every diagnosis must be tied to a specific build, time window, scenario, and observation scope.

## 14. Practice Exercises

**Exercise A — Choosing an appropriate tag.** The `payment` module publishes `PaymentCaptured` containing `paymentId`, `provider` (`BANK_A`, `BANK_B`, `OTHER`), `amount`, and `customerEmail`. The team wants to track drops in payments through `BANK_B`.

*Hint:* `provider` can be a suitable tag **if** the counter measures the exact event you want to track. Do not use `paymentId`, email, or raw amount. If the team asks for "successfully processed payments", make sure `PaymentCaptured` genuinely means captured rather than measuring a pre-processing event.

**Exercise B — Estimating cardinality.** An event counter already has `channel` with 4 values and `region` with 6 values, and you want to add `tier` with 5 values. What is the maximum number of combinations?

*Hint:* `4 × 6 × 5 = 120` event-tag combinations for one metric name if all occur. Next, factor in backend instance/env labels to estimate total series.

**Exercise C — Analyzing semantic mismatch.** `OrderCompleted` is published at 10:00, and the listener updates inventory at 10:01. The team wants to attach `stock.updated=true` to the publish metric at 10:00.

*Hint:* You cannot record an outcome that has not happened yet at publication time. Measure/observe at listener completion or inspect the registry/corresponding data.

**Exercise D — Reading Actuator.** After a customizer adds `sales.channel`, `GET /actuator/metrics/module.events.published.order.OrderCompleted` returns `COUNT=30` and `availableTags.sales.channel=[WEB,MOBILE,PARTNER]`. Querying with `tag=sales.channel:PARTNER` returns `COUNT=8`.

*Hint:* Within that registry and observation window, 8 instrumented publications carried the PARTNER label. Do not infer that 8 orders were committed or 8 listeners completed.

**Exercise E — Reviewing a request.** Someone proposes adding `productSku` with 80,000 values to see which SKU gets refunded most often.

*Hint:* For per-SKU analysis, a metric tag is usually inappropriate. Use business reports/OLAP or finite product-category buckets; keep traces/logs for investigating individual transactions.

### Self-Check Questions

**1.** When `module.identifier` and `module.event.type` are already present, should you add `eventClass` with the same information?

**Answer:** Usually no; redundant tags increase complexity and can multiply series without adding analytical value.

**2.** Does `ModulithEventMetricsCustomizer` modify the aggregate `module.events.published` counter in the same way as individual counters?

**Answer:** Spring Modulith documentation describes it as an SPI for adding tags to **individual event metrics**. Do not assume that bean customizes the aggregate counter as well.

**3.** Why is a `channel` tag better than `orderId`?

**Answer:** Channel has a few stable values and supports trend analysis; `orderId` is nearly unique per order, has high cardinality, and is better suited for correlation.

**4.** If an event is published but the listener fails, does the counter with `sales.channel=PARTNER` still increment?

**Answer:** It can increment if the publication was instrumented. Listener status belongs to a later stage and is not reflected by the published metric.

**5.** Why does a low-cardinality enum tag still need review?

**Answer:** When combined with other tags and instance labels, combinations multiply; you also need to verify semantics, stability, privacy, and operational value.

## 15. Practical Summary

**Only extract event content into metric tags when you want to group publication counts using bounded, stable, safe labels that genuinely inform operational decisions.**

In Spring Modulith:

- The aggregate counter already includes module and event type; individual counters can be enriched with tags via `ModulithEventMetricsCustomizer`.
- Use `customize(OrderCompleted.class, (event, builder) -> { ... })` with enums/normalizers to avoid uncontrolled values.
- Keep `orderId`, `customerId`, and fine-grained details in appropriate correlation tools; never put them in meter tags.
- Calculate cardinality using the **product** of tags and backend labels, not each tag in isolation.
- Distinguish **published**, **listener completed**, **transaction committed**, and **business outcome correct**.
- Read `/actuator/metrics` before and after a controlled test scenario; compare deltas and `availableTags` to verify the tag works.

## References

1. [Spring Modulith Reference — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html) — Two event counters, default tags, and `ModulithEventMetricsCustomizer` example.
2. [Spring Modulith Javadoc — ModulithEventMetricsCustomizer](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetricsCustomizer.html) — SPI for metrics customization.
3. [Spring Modulith Javadoc — ModulithEventMetrics](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithEventMetrics.html) — Two `customize(Class<T>, ...)` overloads.
4. [Spring Boot Reference — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — Micrometer and `/actuator/metrics`.
5. [Micrometer — High Cardinality Tags Detector](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html) — Risks and tool for detecting high-cardinality labels.
6. [Micrometer — Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html) — Normalizing/limiting tags in MeterRegistry.
7. [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html) — Counter semantics and viewing rates instead of absolute totals.
8. [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html) — Event publication, listeners, Event Publication Registry.

# Low Cardinality and Suitability for Metrics

In a **Spring Boot** application using **Spring Modulith**, we want to answer questions such as “which module is publishing the most events?”, “is the error rate of the `inventory` module rising?”, and “how many requests go through `orders`?”. The typical approach is to create **metrics** and attach **tags/labels** such as `module.identifier=orders`, `event.type=OrderPlaced`, or `outcome=failed`. However, if you add `orderId` or `traceId` as a tag, even a few thousand requests can produce a massive number of distinct time series.

This lesson belongs to the **Cardinality** chapter, focusing directly on **Low cardinality and suitability for metrics**. Within the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** learning module, it connects application module boundary design with the **module graph**, **Actuator**, **event metrics**, **tracing**, and **context propagation**: knowing which metadata can be used for metric aggregation, which belongs in traces/logs, and how to validate the label set at runtime.

> The examples use Micrometer and Spring Modulith terminology from the official documentation of current release lines, especially Spring Modulith **2.2**. Metric names exported to Prometheus and dependency coordinates may vary by version or naming convention; verify against your actual application output.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **cardinality**, **low cardinality**, **high cardinality**, and **time series** as used by Prometheus/Micrometer.
2. Estimate metric series counts from per-tag value counts and understand why the number of label combinations is the deciding factor.
3. Choose appropriate low-cardinality tags for Spring Modulith **event publication metrics**.
4. Distinguish `Observation.lowCardinalityKeyValue(...)` from `Observation.highCardinalityKeyValue(...)` and understand what gets exported to metrics/tracing.
5. Write Java code using Micrometer Observation or `MeterRegistry` with controlled tags.
6. Use Actuator, Prometheus, and Micrometer detectors to spot signs of cardinality explosion.
7. Design stable labels for dashboards without turning per-transaction identifiers into metric labels.

## 2. What Is Cardinality?

**The cardinality of a label** is the number of **distinct values** that the label can take within the time window, metric, and dataset under consideration.

For example:

| Tag / label | Possible values | Notes |
| --- | --- | --- |
| `module.identifier` | `orders`, `payments`, `inventory`, `shipping` | Typically has a small value set governed by module structure |
| `module.invocation-type` | `bean`, `event listener` | Bounded value set |
| `outcome` | `success`, `failed`, `cancelled` | Low cardinality when standardized by an enum |
| `deployment.environment` | `dev`, `staging`, `prod` | Usually finite |
| `http.method` | `GET`, `POST`, `PUT`, ... | Finite |
| `http.route` | `/orders/{id}`, `/orders` | Can be finite when using a **route template** |
| `order.id` | A new UUID per order | High cardinality |
| `trace.id` | A nearly unique value per trace | High cardinality |
| `user.email` | Can grow with the number of users | High cardinality, and also sensitive |
| `http.target` / URL containing real ID | `/orders/1`, `/orders/2`, ... | Can be high cardinality |
| `exception.message` | Message with per-error dynamic details | Usually unsuitable as a metric label |

**Low cardinality** has no universal absolute threshold like “under N values” for every system. Essentially, the number of values is **bounded, relatively small, and predictable**, fitting within a realistic time series budget.

**High cardinality** means a very large value set that grows with users/requests or has no practical upper bound. A label with 500 values may be acceptable on one metric yet cause overload when combined with several other labels and histograms. Therefore, calling a tag “low” still requires calculating the **total number of combinations**.

## 3. Tag Combinations Create Time Series

In Prometheus, a **time series** is identified by a **metric name and a label set with concrete values**. Each distinct combination of label values forms a separate series.

Example of two label sets:

~~~text
module_events_published_total{module_identifier="orders",event_type="OrderPlaced"}
module_events_published_total{module_identifier="orders",event_type="OrderCancelled"}
~~~

Despite sharing the same metric name, these are **two time series** because `event_type` differs.

### 3.1. Approximation Rule

If a metric has `k` independent tags and tag `i` has at most `nᵢ` values, then the **maximum number of combinations per instance** can be estimated as:

\[
N_{\text{series}} \leq \prod_{i=1}^{k} n_i
\]

This is a **theoretical upper bound**: not every combination necessarily occurs in the application. Some modules do not publish every event; some outcomes only occur in certain modules. Still, during design, the upper bound helps surface risks before real traffic arrives.

Example: an application has 6 modules, 5 event types, 3 outcomes, and 2 environments (assuming every combination can exist):

\[
6 \times 5 \times 3 \times 2 = 180\text{ combinations}
\]

If `order.id` is added with 100,000 distinct values:

\[
180 \times 100\,000 = 18\,000\,000\text{ potential combinations}
\]

The 18 million figure is an **upper bound**, not the exact number of series the application is guaranteed to create. In practice, a given order ID may only appear with specific labels, yet `order.id` alone risks creating tens or hundreds of thousands of series with traffic.

### 3.2. Even “Small” Labels Multiply

Suppose a `Timer` is tagged with:

| Dimension | Number of Values |
| --- | ---: |
| `module` | 8 |
| `operation` | 12 |
| `outcome` | 4 |
| `region` | 3 |
| `instance` | 10 |

Maximum number of tag sets:

\[
8 \times 12 \times 4 \times 3 \times 10 = 11\,520
\]

**All five labels individually have relatively small value sets**, yet together they can still yield 11,520 tag sets. If the timer is exported as multiple sub-series such as `_count`, `_sum`, and histogram `_bucket` series, the **actual backend time series count** is even larger than the number of tag sets.

Do not use that formula to claim exact series counts for every exporter: the total also depends on **the number of metric names**, histogram/SLO buckets, replicas, stale series, resource labels, relabeling, retention, and dimensions added by the backend.

### 3.3. Diagram: From One Metric to Many Series

~~~mermaid
flowchart TD
    M["Metric: shop.order.created"]
    M --> A["module=orders<br/>channel=web<br/>outcome=success"]
    M --> B["module=orders<br/>channel=mobile<br/>outcome=success"]
    M --> C["module=orders<br/>channel=web<br/>outcome=failed"]
    M --> D["... remaining combinations"]
    A --> P["Prometheus: each combination<br/>is a time series"]
    B --> P
    C --> P
    D --> P
~~~

## 4. Why Do Metrics Prefer Low-Cardinality Labels?

Metrics are typically collected continuously across **many instances**, retained over **days/months**, and queried by dashboards/alerts. Too many time series introduce risks:

- **Memory:** Micrometer holds a meter per ID consisting of name and tags; some registries/backends must maintain additional internal structures per series.
- **Storage:** each series accumulates samples over time; many series produce many chunks and large indexes.
- **CPU/network:** scraping, ingestion, compaction, remote write, and queries must process far more series.
- **Dashboards:** broad group-by queries become slow, and results can be hard to interpret.
- **Operations:** systems may hit active series or ingestion limits and drop new data.

For example, a counter `shop.payment.attempts{transaction_id="..."}` gives **each transaction its own series**. It ceases to be useful for reading “payments per minute” while forcing the metrics infrastructure to carry per-item detail better suited to **traces/logs/databases**.

**Principle:** In metrics, labels should represent **stable analytical groups**, such as module, operation, outcome, event type, or fixed channel. Never use labels to store individual entity history.

## 5. Two APIs in Micrometer: Low and High Cardinality

The Micrometer Observation API separates two groups of key-values:

~~~java
Observation observation = Observation.createNotStarted(
        "shop.order.place", observationRegistry);

observation.lowCardinalityKeyValue("module", "orders");
observation.lowCardinalityKeyValue("channel", "web");
observation.highCardinalityKeyValue("operation.run.id", "run-12345");
~~~

### 5.1. Low-Cardinality Key-Values

With `DefaultMeterObservationHandler`, `lowCardinalityKeyValue(...)` entries are used as **meter tags**. They are appropriate for:

- `module=orders`: module name from a fixed set.
- `operation=place-order`: business operation defined in code.
- `outcome=success/failed`: status from a small enum.
- `event_type=OrderPlaced`: finite domain event type name in source code.

When a metric handler is configured, the observation can produce corresponding timers/counters. That does **not mean every observation creates every meter type**: which meters are created depends on the lifecycle and configured handlers.

### 5.2. High-Cardinality Key-Values

`highCardinalityKeyValue(...)` is meant for many-valued data, and **`DefaultMeterObservationHandler` does not add them to meter tags**. A tracing handler can record them as span attributes when the tracer/exporter permits.

However, **do not record sensitive data into tracing by default**. Instead of emails, phone numbers, tokens, or order details, prefer trace IDs and log correlation aligned with data policies.

### 5.3. `Observation.Context.put(...)` Is Different

`Observation.Context` can hold internal data for handlers:

~~~java
Observation.Context context = new Observation.Context()
        .put("reservation.stage", "inventory-check");
~~~

A value added via `put(...)` does not automatically become a meter tag or span attribute. To export data, you must use the key-value API, a convention, filter, or appropriate handler.

### 5.4. No Automatic “Shield” for Direct MeterRegistry Calls

When calling directly:

~~~java
registry.counter(
        "shop.order.created",
        "order.id", orderId.toString()
).increment();
~~~

Micrometer can create **a new meter for every order ID**. The Observation API's separation of low/high **does not prevent code using `MeterRegistry` directly from adding high-cardinality tags**.

Therefore, tag selection in code, conventions, customizers, and registry filters remains the **responsibility of the instrumentation author**.

## 6. Built-In Low-Cardinality Metadata in Spring Modulith

Spring Modulith provides observability for module interactions and domain event publications. According to the **Production-ready Features** documentation, two built-in event publication metric groups are:

| Micrometer Metric | Description | Documented Low-Cardinality Keys |
| --- | --- | --- |
| `module.events.published` | Aggregate counter of published events | `module.event.type`, `module.identifier`, `module.name` |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Per-event-type counter | `module.identifier`, `module.name` |

### 6.1. Why Is `module.identifier` Usually Safe?

`module.identifier` draws values from a **finite set of application modules** such as `orders`, `catalog`, and `payments`. When the team adds or removes a module, the list changes in a controlled way in the codebase.

For example, with 12 modules, grouping metrics by module is far more sensible than grouping by 5 million order IDs.

**However**, if an application generates dynamic module names per tenant or uses custom module detection with unbounded variations, you must check reality; the word “module” in a tag name does not automatically make it low cardinality.

### 6.2. Why Is `module.event.type` Usually Suitable Too?

An event type is a **type in code**, such as `OrderPlaced`, `OrderCancelled`, or `PaymentCompleted`. The number of event types is usually finite. It lets dashboards:

- Compare `OrderPlaced` emission rates across modules.
- Detect sudden spikes in an unusual event type.
- Track publication volume by module and event type.
- Set alerts on stable module/event type groups.

**Do not confuse event type with event ID.** `OrderPlaced` is an event type; `OrderPlaced(orderId=...)` is an instance. Putting an instance ID into a tag causes cardinality to grow with every event emission.

### 6.3. `module.name` May Overlap in Purpose with `module.identifier`

Spring Modulith emits both the technical ID and the display name of a module in event metrics. The two tags often correlate nearly one-to-one, so the actual combination count is lower than the independent-product upper bound.

Still, be mindful: if a team changes `displayName` frequently, dashboards and alerts keyed on the display name tag can fragment data across time. Prefer the **stable technical identifier** for queries and use the display name only for presentation when needed.

### 6.4. Module Span Tags Differ from Event Metric Tags

Spring Modulith also provides **module entry spans** with attributes such as:

| Span Attribute | Meaning |
| --- | --- |
| `module.identifier` | Module being entered |
| `module.name` | Display name |
| `module.invocation-type` | `bean` or `event listener` |
| `module.method` | Entry method invoked |

Do not assume **every span attribute automatically becomes a metric label**. For example, `module.method` appears in documented **span tags**; to use it in a dedicated metric, you must evaluate cardinality, conventions, and actual exporter behavior. A list of methods may appear finite, yet adding many methods to a timer alongside module/operation/outcome can substantially increase series count.

## 7. Spring Modulith Example: Custom Metric Tag from an Event

Suppose a retail system publishes `OrderPlaced` with an order channel from a fixed enum:

~~~java
// com/example/shop/orders/OrderChannel.java
package com.example.shop.orders;

public enum OrderChannel {
    WEB, MOBILE, PARTNER
}
~~~

~~~java
// com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId, OrderChannel channel) {}
~~~

**Safe design:** `channel` has only three values `WEB/MOBILE/PARTNER`. Meanwhile, `orderId` is a fresh UUID for each order.

Spring Modulith allows customizing tags on **per-event-type metrics** using `ModulithEventMetricsCustomizer` (the example below targets Modulith lines that provide this API):

~~~java
// com/example/shop/config/EventMetricsConfiguration.java
package com.example.shop.config;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.observability.ModulithEventMetricsCustomizer;

@Configuration
class EventMetricsConfiguration {

    @Bean
    ModulithEventMetricsCustomizer modulithEventMetricsCustomizer() {
        return metrics -> metrics.customize(OrderPlaced.class, (event, builder) -> {
            builder.tags("order.channel", event.channel().name());
        });
    }
}
~~~

This code attaches a small-value-set tag to the **per-`OrderPlaced` metric**. It **does not** attach `orderId`.

For customizers or conventions **written in source code**, Spring Modulith 2.2 documentation requires the `spring-modulith-observability-api` artifact in compile scope. Runtime instrumentation/Actuator support can be provided by `spring-modulith-starter-insight`:

~~~gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'

    implementation 'org.springframework.modulith:spring-modulith-observability-api'
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Needed only if you want Prometheus to scrape metrics.
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
~~~

This snippet assumes the project manages dependency versions via a compatible Spring Boot/Spring Modulith BOM. Do not copy artifact names from another branch without checking your application version's documentation.

### 7.1. A Dangerous Customizer

**Do not write:**

~~~java
// Bad idea: a new value per event, exploding time series.
builder.tags("order.id", event.orderId().toString());
~~~

A single `OrderPlaced` event type may be emitted for millions of orders; using `order.id` as a tag turns metrics into per-order storage and consumes massive resources.

**Replace with:** `order.channel`, an enum `outcome`, or `module.identifier`. When you need to look up a specific order, use structured logs/traces or an access-controlled business store.

### 7.2. When `channel` Comes from Uncontrolled Input

If `channel` is an arbitrary string sent by a user, **do not use it directly** as a tag. Normalize it into finite buckets:

~~~java
static String metricChannel(String rawChannel) {
    if (rawChannel == null) {
        return "OTHER";
    }

    return switch (rawChannel.trim().toUpperCase(java.util.Locale.ROOT)) {
        case "WEB" -> "WEB";
        case "MOBILE" -> "MOBILE";
        case "PARTNER" -> "PARTNER";
        default -> "OTHER";
    };
}
~~~

This is a normalization example. The enum list should fit business semantics, while including an `OTHER` label for unrecognized values to prevent an unbounded value set.

## 8. Java Example: Creating Aggregate Metrics with the Observation API

A service wants to measure order placement duration and outcome by module/channel.

~~~java
// com/example/shop/orders/OrderProcessingMetrics.java
package com.example.shop.orders;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
public class OrderProcessingMetrics {

    private final ObservationRegistry registry;

    public OrderProcessingMetrics(ObservationRegistry registry) {
        this.registry = registry;
    }

    public void record(UUID orderId, OrderChannel channel, Runnable action) {
        Observation observation = Observation.createNotStarted(
                "shop.orders.processing", registry);

        observation.lowCardinalityKeyValue("module", "orders");
        observation.lowCardinalityKeyValue("order.channel", channel.name());

        // High-cardinality: technical illustration, not placed in metric labels.
        observation.highCardinalityKeyValue(
                "order.id", orderId.toString());

        observation.observe(() -> {
            try {
                action.run();
                observation.lowCardinalityKeyValue("outcome", "success");
            } catch (RuntimeException ex) {
                observation.lowCardinalityKeyValue("outcome", "failed");
                throw ex; // observe(...) records the error and stops per lifecycle.
            }
        });
    }
}
~~~

**Intended usage:**

~~~java
metrics.record(orderId, channel, () -> orderService.placeOrder(orderId));
~~~

If the application has an appropriate metrics observation handler, an observation like this can create a **Timer** named `shop.orders.processing` with low-cardinality tags `module`, `order.channel`, and `outcome`. `order.id` is attached as a high-cardinality key-value and **does not become a meter tag** in `DefaultMeterObservationHandler`.

In this example, `outcome` is added inside the lambda before the observation stops, so **a Timer recorded at stop time** can see the tag. Handlers that run at start time (such as a long-task timer if configured) might not receive this tag because it did not exist when the operation started. When consistent tagging from start is required, design the context/convention accordingly.

**Security note:** `order.id` only illustrates high cardinality. In real applications, avoid automatically recording customer/order IDs onto spans without a clear need, access policy, and retention period. A Trace ID may be sufficient to correlate logs.

### 8.1. Direct `Counter` Calls Must Also Protect Tags

Example counting outcomes by channel:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

// Inside a service with injected MeterRegistry registry:
Counter.builder("shop.orders.completed")
        .tag("module", "orders")
        .tag("channel", channel.name())   // channel is a finite enum.
        .tag("outcome", outcome)          // outcome must be an enum/normalized value.
        .register(registry)
        .increment();
~~~

This `Counter` means “an operation completion counted by application rules.” It is neither Spring Modulith's default publication metric nor proof that a domain event listener has finished processing.

### 8.2. Why One Low-Cardinality Label Is Not Enough

Suppose `module` has 8 values, while `outcome` is a raw error string:

~~~text
outcome="Payment gateway timeout order 101"
outcome="Payment gateway timeout order 102"
...
~~~

Label combinations still explode because of `outcome`. Errors must be normalized:

~~~text
outcome="success"
outcome="validation_failed"
outcome="timeout"
outcome="dependency_unavailable"
outcome="other"
~~~

To investigate a specific exception, keep the details in appropriate traces/logs rather than turning the message into a tag.

## 9. Enabling Metrics and Observing Tags on Spring Boot Actuator

Example `application.yml` configuration for a lab with Actuator and Prometheus:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus,modulith"
~~~

Once the application is running, publish a few `OrderPlaced` events and exercise the metered code:

~~~bash
# List metric names registered by the application.
curl -fsS http://localhost:8080/actuator/metrics

# Inspect Spring Modulith's built-in metric.
curl -fsS http://localhost:8080/actuator/metrics/module.events.published

# Inspect a custom meter once the code has run.
curl -fsS http://localhost:8080/actuator/metrics/shop.orders.processing

# Inspect scrape output; tag names may be normalized.
curl -fsS http://localhost:8080/actuator/prometheus | grep "module_events_published"
~~~

These endpoints require **matching dependencies, web exposure, and access permissions**. `/actuator/metrics` can be used to explore metrics directly on the application; `/actuator/prometheus` requires the Prometheus registry. `/actuator/modulith` reports **module architecture**, not metric samples.

### 9.1. How to Read `/actuator/metrics` Output

An **illustrative** diagnostic response for a metric is:

~~~json
{
  "name": "shop.orders.processing",
  "description": null,
  "baseUnit": "seconds",
  "measurements": [
    { "statistic": "COUNT", "value": 24.0 },
    { "statistic": "TOTAL_TIME", "value": 1.87 },
    { "statistic": "MAX", "value": 0.18 }
  ],
  "availableTags": [
    { "tag": "module", "values": ["orders"] },
    { "tag": "order.channel", "values": ["WEB", "MOBILE", "PARTNER"] },
    { "tag": "outcome", "values": ["success", "failed"] }
  ]
}
~~~

The structure above only shows **an example output** and does not promise that these values or the MAX statistic will appear in every version/registry. When verifying in practice, check that `availableTags` contains only finite groups and **no `order.id`**.

You can filter by tag value when querying Actuator:

~~~bash
# Example: filter samples with module=orders.
curl -fsS "http://localhost:8080/actuator/metrics/shop.orders.processing?tag=module:orders"
~~~

An Actuator query filter differs from tag creation: it only selects among already-instrumented and registered time series, and does not reduce their cardinality.

### 9.2. How Does Prometheus Use Low-Cardinality Labels?

In Prometheus, each label combination creates a time series. Dashboards should aggregate over finite dimensions.

**Illustrative** PromQL examples (actual exporter names must be verified from `/actuator/prometheus`):

~~~promql
# Total event publications increase over 5 minutes, by module.
sum by (module_identifier) (
  increase(module_events_published_total[5m])
)
~~~

~~~promql
# Event publication rate by event type over 5 minutes.
sum by (module_identifier, module_event_type) (
  rate(module_events_published_total[5m])
)
~~~

Label names may convert dots to underscores per exporter naming conventions. If a metric is exposed under a different name, adjust the query to match the actual output.

**Do not run `sum by (order_id)`**, even if the query returns data, because its presence usually indicates an unsuitable label was designed in instrumentation from the start.

## 10. Observing and Controlling Cardinality

### 10.1. Check Right at the Source

When adding a new metric or tag:

1. List metric names via `/actuator/metrics`.
2. For the target metric, inspect `availableTags` and actual value counts.
3. Compare values against the **allowed** lists in the design: modules, event types, outcomes, channels.
4. Query `/actuator/prometheus` output to inspect normalized names/labels.
5. Budget total series when multiplying by environments, replicas, and histogram buckets.
6. Monitor meter count growth after emitting all event types and handling many requests with distinct IDs.

A classic mistake: in a test environment with only one order, an `order.id` tag looks like it has just one value. In production with thousands of orders, it grows without bound. Therefore, you must **evaluate the nature of the field**, not merely count values in a small test.

### 10.2. Micrometer HighCardinalityTagsDetector

Micrometer provides **`HighCardinalityTagsDetector`** to detect situations where too many meters share the same name. Current documentation describes the API as:

~~~java
// Registry auto-configured by Spring Boot.
registry.config().withHighCardinalityTagsDetector();
~~~

Depending on the version, the detector can be configured with thresholds, check intervals, and an alert consumer. It helps flag metric names whose meter count grows abnormally.

**Limitations:** the detector counts meters sharing a name and detects **suspected** high cardinality; it cannot catch every case, such as code embedding a UUID into the **metric name** instead of tags. Nor does it replace label reviews, testing, or backend limits.

When deploying, check the API of your Micrometer version and manage detector lifecycle according to the guide. Do not create a new detector per request.

### 10.3. Guarding with MeterFilter

If a third-party library emits a `uri` tag with too many values that cannot be fixed immediately, Micrometer provides `MeterFilter.maximumAllowableTags(...)`:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;

// Example capping registrations for the "uri" tag on the specified metric prefix.
registry.config().meterFilter(
        MeterFilter.maximumAllowableTags(
                "http.client.requests", "uri", 100, MeterFilter.deny()
        )
);
~~~

This is a **registration guardrail for additional meters**, not a way to make `uri` values finite automatically. Once the threshold is exceeded, new meters may be denied, risking **missing observability data**. Monitor warnings and fix the tag source, such as using route templates, URI grouping, or dropping unneeded labels.

**Prioritize fixing label design at the source**, and only then use filters/limits as a defensive measure.

### 10.4. Do Not Let Arbitrary Data Leak into Metric Names

Wrong:

~~~java
registry.counter("shop.orders." + orderId + ".created").increment();
~~~

This is high cardinality **in the meter name** instead of a tag. Change it to:

~~~java
registry.counter("shop.orders.created", "module", "orders").increment();
~~~

Stable metric names enable identification and aggregation. If you need to distinguish channel or outcome, add tags with small value sets. Do not “fix” it by moving `orderId` from the metric name into a tag, because cardinality remains high.

## 11. Connection to Tracing and Context Propagation

**Metrics** and **tracing** can both be produced from Micrometer Observation, yet they answer different questions:

| Data | Goal | Appropriate Dimensions |
| --- | --- | --- |
| **Event publication metric** | Count events by module and event type | `module.identifier`, `module.event.type` |
| **Custom business timer/counter** | Measure rate, duration, outcomes | Finite `module`, `operation`, `outcome`, `channel` |
| **Module entry span** | Inspect a single crossing of a module boundary | `module.identifier`, `module.invocation-type`, `module.method`, duration/error |
| **Trace context** | Link spans into traces across threads/services | `traceId`, `spanId`, parent context |
| **Logs / Event Publication Registry** | Investigate a specific publication, retry, and completion | Event/status identifiers governed by data rules and access control |

`traceId` can be a useful correlation key in logs/traces, but **should not be a metric label**. Nearly every trace has its own ID; using `traceId` to group series defeats the purpose of metrics.

With asynchronous `@ApplicationModuleListener` listeners, context propagation determines the trace relationship between publisher and listener. It **does not turn `module.identifier` into high cardinality**, nor does it turn a metric counter into a trace. If a listener loses trace continuity, event publication metrics can still increment; you must investigate the executor/context propagation separately.

### 11.1. Do Not Infer Event Processing Status from Publication Metrics

The `module.events.published` counter counts publications instrumented on the publishing side; **it does not guarantee a listener processed the event successfully**. If you need to count attempts/failures/completions, use well-defined custom metrics or data from the Event Publication Registry and logs.

When creating custom processing metrics, you can use `listener` (fixed name), `outcome` (finite enum), and `module`. **Do not put publication IDs or retry attempt IDs** into metric labels.

## 12. Common Designs: Good and Bad

| Need | Recommended Tag | Tag to Avoid |
| --- | --- | --- |
| Published event count by module | `module.identifier` | `event.instance.id` |
| Event count by type | `module.event.type` | Contents of `event.payload` |
| Track listener success/failure | `listener=inventory.order-placed`, `outcome=success/failed` | `order.id`, exception message containing an ID |
| Analyze request duration by endpoint | `http.route=/orders/{id}`, `method=POST` | `url=/orders/123456` |
| Compare runtime environments | `environment=dev/staging/prod` | Arbitrary build/job names with continuous timestamps |
| Evaluate call volume by channel | `channel=WEB/MOBILE/PARTNER` | Free-form customer input |
| Investigate an individual request | Trace ID in tracing/log correlation | `traceId` as a metric label |
| Verify architectural dependencies | Module graph/Actuator | Assuming a metric with a module tag equals the full graph |

### 12.1. When a Label Looks Finite but Remains Risky

- **`tenant`:** 10 tenants today does not guarantee 10 tenants next year; if the business scales to tens of thousands of tenants, the label becomes high cardinality.
- **`error.code`:** fine if it is a small enum; very risky if it concatenates error codes, resource IDs, and timestamps.
- **`http.route`:** route templates are usually safe; actual URLs after path variable substitution are not.
- **`module.method`:** finite within one code version, yet potentially many times larger than the number of modules; must be weighed alongside other tags and histogram costs.
- **`module.name`:** if backed by a display name that changes often, data fragments across deployments.
- **`exception.type`:** acceptable for a low-dimensional metric, though the list of exception classes from libraries can be broad; prefer grouping into business/technical error categories if the goal is solely alerting.

## 13. Practice Exercises

### Exercise 1 — Classify Tags

Mark which of the following values are suitable as low-cardinality metric labels in a typical Spring Modulith application:

~~~text
module.identifier = orders
module.event.type = OrderPlaced
module.invocation-type = bean
order.id = 9a3e... (UUID)
outcome = success
trace.id = 8f4b...
http.route = /orders/{id}
http.url = /orders/123456
payment.gateway = STRIPE
customer.email = customer@example.com
~~~

**Hint:** Module ID, event type, invocation type, outcome, route template, and a stable gateway enum can generally be low cardinality. Order ID, trace ID, raw URLs containing IDs, and emails are unsuitable for metric labels. Beyond cardinality, email also raises security concerns.

### Exercise 2 — Calculate the Upper Bound

A service has 10 modules, 7 event types, 4 outcomes, and 3 regions. Estimate the maximum number of label combinations if all values are independent. If `orderId` with 200,000 values is added, what is the new upper bound?

**Guiding Answer:**

\[
10 \times 7 \times 4 \times 3 = 840
\]

\[
840 \times 200\,000 = 168\,000\,000
\]

This is a **theoretical upper bound**, not a forecast of guaranteed series count. Discuss why instance count and metric families must also be considered.

### Exercise 3 — Spot the Tag Bug in a Customizer

Consider two ways to customize metrics for `OrderPlaced`:

~~~java
// A
builder.tags("channel", event.channel().name());

// B
builder.tags("orderId", event.orderId().toString());
~~~

Choose the approach suitable for metrics; explain the difference in value count. If querying by order ID is strictly required, propose how to use traces/logs or a business store instead.

### Exercise 4 — Observe on Actuator

Start a lab application with Spring Modulith observability and the Prometheus registry, and publish a few `OrderPlaced` events across multiple channels:

1. Call `/actuator/metrics/module.events.published` and verify the module/event type label set.
2. Find the per-event-type metric; check that `order.channel` only has finite values if the customizer was added.
3. Inspect `/actuator/prometheus` to find the actual normalized metric/label names.
4. Confirm neither `order.id` nor `trace.id` appears in the tag list.
5. Use `rate(...)` or `increase(...)` by module/channel labels if a Prometheus backend is storing the data.

### Exercise 5 — Decide Whether to Use a Histogram

A timer has 500 tag sets and a histogram configured with 15 finite buckets. Approximate at least how many `_bucket` series exist per tag set (if the exporter adds a `+Inf` bucket, the actual bucket count may be higher) plus `_sum` and `_count`. Why does adding a histogram increase metric cardinality even though **the tags do not change**?

**Hint:** Distinguish among tag set count, JVM meter count, and time series count after the exporter expands a histogram into multiple child series.

### Exercise 6 — Design an Alert

The operations team wants to alert when `inventory` event-processing failures spike. Design a metric with a stable name and tags such as `module=inventory`, `listener=on-order-placed`, `outcome=success/failed`. Explain why `orderId`/`publicationId` should not be in tags, and note that a custom processing metric requires appropriate instrumentation/registry wiring.

### Exercise 7 — Test Detector and Filters

Create a lab with a `MeterRegistry`, register 15 counters with the same name but different `uid` values (1..15), and use `HighCardinalityTagsDetector` per its JavaDoc to detect multiple meter creation. Then replace `uid` with `role=admin/user` and observe the meter count drop. Explain why this verifies cardinality rather than business behavior.

## 14. Review Questions

1. Is low cardinality judged by the nature of the value set or only by the tag name?
2. Why does each label combination on a metric create a separate time series?
3. What is the formula for the approximate upper bound on label combinations?
4. Why can adding a 10-value tag to a metric that already has 100 combinations multiply the maximum combinations by 10?
5. Why are `orderId` and `traceId` generally not used as metric labels?
6. How does `Observation.lowCardinalityKeyValue` differ from `highCardinalityKeyValue` in metric handling?
7. Does `Observation.Context.put(...)` automatically create a meter tag?
8. Does `MeterRegistry.counter(...)` automatically classify high/low cardinality to protect the application?
9. What are the three low-cardinality keys of `module.events.published` in Spring Modulith?
10. Why doesn't `module.events.published` answer whether a listener processed an event successfully?
11. Does the `module.method` tag on a span automatically appear on every metric?
12. Why do histograms increase series count even when tag cardinality is unchanged?
13. What does `HighCardinalityTagsDetector` detect, and what is its key limitation?
14. Why is `MeterFilter.maximumAllowableTags(...)` only a last line of defense?
15. When a tag contains user input, what must be done before putting it into a metric?

## 15. Takeaways

**Low cardinality means a small, finite, and controlled label value set**, allowing metrics to aggregate by group instead of creating time series per request or per user. Even multiple low-cardinality tags can still produce many combinations; budget capacity using **metric name × label combinations × exported series × instances**.

In Spring Modulith, metadata such as **`module.identifier`**, **`module.name`**, and **`module.event.type`** are documented examples of low-cardinality keys for event publication metrics. Use them to track event publication trends by module/type. Identifiers like **order ID, trace ID, and user ID** should be handled via tracing/logs/appropriate databases rather than metric tags.

The **Micrometer Observation API** clearly separates `lowCardinalityKeyValue(...)` for meter tags from `highCardinalityKeyValue(...)` for finer-grained tracing details. However, when using `MeterRegistry` directly or customizers, you remain responsible for keeping tags finite. Finally, use Actuator, Prometheus, and detectors/filters to verify label design on the running application.

### Official References

- [Spring Modulith 2.2 — Production-ready Features: Observability Metrics and Low Cardinality Keys](https://docs.spring.io/spring-modulith/reference/production-ready.html).
- [Spring Modulith JavaDoc — ModulithMetrics.LowKeys](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithMetrics.LowKeys.html).
- [Micrometer — Observation Components: DefaultMeterObservationHandler and key-values](https://docs.micrometer.io/micrometer/reference/observation/components.html).
- [Micrometer — Observation Introduction: low/high cardinality](https://docs.micrometer.io/micrometer/reference/observation/introduction.html).
- [Micrometer — High Cardinality Tags Detector and MeterFilter limits](https://docs.micrometer.io/micrometer/reference/concepts/high-cardinality-tags-detector.html).
- [Prometheus — Metric and Label Naming: label combinations and time series](https://prometheus.io/docs/practices/naming/).
- [Spring Boot — Metrics and Prometheus registry](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).

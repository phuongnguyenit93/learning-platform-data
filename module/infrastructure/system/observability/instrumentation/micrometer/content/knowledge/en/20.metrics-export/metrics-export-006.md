# Differences in Names, Units, Time, and Tags Across Systems

A Micrometer meter can be exported to Prometheus, an OpenTelemetry Collector via OTLP, or another monitoring backend. Even though it originates from a single measurement in Java code, the data seen in each system may differ in metric name, unit, time representation, and labeling.

These differences stem from registry/exporter conventions and each backend's data model. Therefore, you should not assume a meter name in Java will appear unchanged on a dashboard, or that a duration value always has the same unit and semantics across systems. To migrate backends or compare data across sources, you need to understand each transformation layer and inspect actual exported data.

## 1. Separating the Application Meter from Backend Time Series

In the application, Micrometer provides a unified API:

- `Counter` records monotonically increasing event totals.
- `Gauge` provides a state value at the time of reading.
- `Timer` records the count and duration of operations.
- `DistributionSummary` records the distribution of a numeric quantity such as bytes or item counts.

Business code registers meters via `MeterRegistry`. The concrete registry converts meters into formats and conventions understood by the backend.

```mermaid
flowchart LR
    A[Application code] --> B[Micrometer Meter and Tags]
    B --> C[MeterRegistry]
    C --> D[Backend naming and unit mapping]
    D --> E[Export protocol]
    E --> F[Monitoring backend]
    F --> G[Queries and dashboards]
```

You should distinguish four layers:

1. **Business meaning**: the quantity the application intends to measure, such as order processing time.
2. **Micrometer identity**: the meter name plus tag set; this is how the registry identifies the meter inside the application.
3. **Export representation**: name, unit, labels/attributes, data type, and temporality converted by the registry.
4. **Backend storage and querying**: naming rules, target labels, timestamps, rates, histograms, and how dashboards display them.

When a dashboard shows a different name than the Java builder name, the application did not necessarily register the wrong meter. The registry may have normalized the name or appended a unit suffix according to the backend.

## 2. Differences in Metric Names

Meter names in Micrometer should describe the quantity in a stable, backend-independent manner. For example:

```java
Counter.builder("shop.orders.created")
        .description("Number of successfully created orders")
        .register(registry);
```

`shop.orders.created` is the name at the Micrometer layer. Upon export, the registry may convert dots, change letter casing, replace invalid characters, or append suffixes based on metric type and unit.

### 2.1. Name Examples by Backend

| System/format | Common representation | Points to watch |
| --- | --- | --- |
| Micrometer | `shop.orders.created` | Name in application code, before the registry's naming convention is applied. |
| Prometheus | `shop_orders_created_total` | Typically uses underscores; counters may get a `_total` suffix; timers may get a unit suffix. |
| OTLP | Metric name in OTLP with a separate unit field | Name may retain the exporter's format; unit and resource/attributes are transmitted separately. |
| StatsD/Datadog | Usually hierarchical names like `shop.orders.created` with transport tag syntax | Exact convention depends on registry, StatsD flavor, and receiving agent. |
| Graphite | Usually a hierarchical path like `shop.orders.created` | Tags may be converted into path segments or use backend tag support. |

These examples are common conventions, not a guarantee that every registry version outputs that exact string. Naming conventions, registry type, and library version determine the final result.

### 2.2. Prometheus Typically Normalizes Names

Prometheus requires metric and label names to conform to its character rules. The Micrometer Prometheus registry applies a naming convention to convert names from Micrometer format into a compliant format. For example, `shop.orders.created` usually becomes underscore-separated; counters may be exported with a `_total` suffix.

A Timer is typically represented by a group of related series, such as count, sum, max, and potentially histogram buckets. Thus, one Timer meter in Java code does not necessarily correspond to a single sample name in Prometheus.

Read the `/actuator/prometheus` endpoint to confirm actual names before writing PromQL. Do not guess names by replacing dots with underscores and assuming the result is accurate.

### 2.3. OTLP Separates Name and Unit

OTLP Metrics has a metric name field and a separate unit field. A duration metric can be transmitted with unit `s`, instead of embedding the unit in the name the same way Prometheus does. An OTLP-receiving backend may display or transform the name according to its own conventions.

When migrating from Prometheus to OTLP, check both the name and the unit. Do not simply replace underscores with dots in dashboards because the exporter may have normalized them differently.

### 2.4. Do Not Encode the Backend into Business Names

Avoid naming metrics in code like `prometheus_shop_orders_created_total` or `datadog_shop_orders_created`. That couples business code to a single backend and makes switching registries difficult.

Use neutral, business-meaningful names, then let the registry handle export conventions. If a backend has special naming restrictions, configure a naming convention or mapping at the export layer when supported by the registry; do not scatter renaming logic across individual services.

## 3. Differences in Measurement Units

Units are part of a metric's meaning. Two numeric values can only be compared or summed when they represent the same quantity and the same unit.

Examples:

- Duration: seconds, milliseconds, or microseconds.
- Size: bytes, kilobytes, or mebibytes.
- Rate: bytes/second or requests/second.
- Count: items, requests, connections, or orders.

Micrometer lets you pass a unit when recording a Timer and lets you declare a `baseUnit` for applicable meters. The registry decides how to normalize or export units according to the backend.

### 3.1. Timers Normalize Durations

When recording to a Timer, pass the unit explicitly:

```java
import java.util.concurrent.TimeUnit;

timer.record(250, TimeUnit.MILLISECONDS);
```

There is no need to manually divide 250 by 1,000 before recording. Micrometer accepts the input unit and converts it to the base time unit used by the registry when reading or exporting. With Prometheus, timers are typically exported in seconds; thus 250 ms corresponds to 0.25 seconds.

When reading from the API, also request the unit explicitly:

```java
double seconds = timer.totalTime(TimeUnit.SECONDS);
double millis = timer.max(TimeUnit.MILLISECONDS);
```

These two variables describe the same system but in different units. If a dashboard displays seconds while an alert threshold is entered in milliseconds, a factor-of-1,000 discrepancy can lead to false or missed alerts.

### 3.2. Base Unit of DistributionSummary

For non-time quantities, declare a consistent base unit:

```java
DistributionSummary payloadSize = DistributionSummary.builder("app.payload.size")
        .baseUnit("bytes")
        .description("Payload size in bytes")
        .register(registry);

payloadSize.record(4096);
```

If one instance records bytes while another records kilobytes under the same metric name and tag set, the aggregated data loses meaning. Standardize units before recording, such as having all instances record bytes.

### 3.3. Units in Names vs. Unit Metadata

Some backends require or encourage embedding units in the metric name; some systems transmit units separately. Prometheus conventions typically place units in name suffixes like `_seconds` or `_bytes`, whereas OTLP has a separate unit field.

Do not manually append a unit suffix to the meter name and also let the registry append it again if that produces duplicated names like `duration_seconds_seconds`. Pick a consistent convention, declare the unit in the right place, and verify registry output.

## 4. Differences in Time: Duration, Timestamp, Step, and Temporality

The word "time" can refer to several distinct concepts. Separate them before comparing metrics across backends.

| Concept | Meaning | Example |
| --- | --- | --- |
| Duration | How long an operation takes | Request took 250 ms |
| Sample timestamp | Point in time when a sample is recorded or collected | Prometheus scraped at 10:01:15 |
| Export step/interval | Cadence at which the registry sends or publishes measurements | OTLP registry exports every 30 seconds |
| Temporality | How data points represent accumulation over time | Cumulative or delta |
| Statistical window | Sample window used for statistics like max | Timer max with expiry × bufferLength |

You cannot infer one concept from another. For example, a Timer recording duration in seconds does not mean the registry exports every second; a 30-second step does not mean requests were measured over a 30-second window.

### 4.1. Pull and Push Affect When Data Is Received

With Prometheus, the server scrapes the endpoint periodically. A sample's timestamp is usually tied to when Prometheus collected it. If the scrape interval is 15 seconds, the backend receives snapshots at that scrape cadence.

With OTLP push, the registry exports per step. The application actively sends metrics batches to the Collector; export timing and how data is accumulated depend on the registry/exporter.

Consequently, the same counter may appear on dashboards with different resolution and update cadences. When comparing two backends, align scrape interval, export step, batch timeout, and query range.

### 4.2. Cumulative and Delta Temporality

Some protocols/backends distinguish two ways of representing cumulative measurements:

- **Cumulative**: data points contain the total from the start or last reset up to the current time.
- **Delta**: data points contain the increment added over a single time interval.

Example of a counter with cumulative totals of 100, 135, and 160:

| Export interval | Cumulative | Delta |
| --- | ---: | ---: |
| Period 1 | 100 | 100 |
| Period 2 | 135 | 35 |
| Period 3 | 160 | 25 |

If a backend misinterprets temporality, it may repeatedly sum cumulative values or drop delta data. When switching backends or changing OTLP configuration, verify that the exporter, Collector, and backend agree on interpretation.

### 4.3. Rate and Increase Are Not Original Units

A Counter is a cumulative total; `rate()` or `increase()` are calculations at the query layer. For example, `rate(counter[5m])` produces the average per-second rate of increase over 5 minutes, typically in units of events/second.

Do not place a raw counter value on a dashboard and label it "requests per second". Use the corresponding rate calculation and check the query window. When comparing across backends, ensure the same time range, same reset handling, and same time units.

### 4.4. Time-Window Max Is Not Lifetime Max

Timer max in Micrometer can be computed over a bounded time window. As old samples expire and no new samples arrive, max can decrease or return to 0. Another backend may store max differently or recompute it from histograms within a query window.

Therefore, do not directly compare Micrometer's `Timer.max()` against a long-lived max retained by a backend without verifying the window and statistical semantics.

## 5. Differences in Tags, Labels, and Attributes

Micrometer uses key-value tags to categorize meters. Upon export, tags can become Prometheus labels, OTLP attributes, or tags following another backend's conventions.

Example:

```java
Counter.builder("shop.orders.created")
        .tag("channel", "web")
        .tag("result", "success")
        .register(registry);
```

The metric has two classification dimensions: `channel=web` and `result=success`. The same metric name with a different value creates a different meter identity in the registry.

### 5.1. Tag Keys Can Be Normalized

Backends may restrict valid characters or normalize label names. A tag key like `http.method` may be converted to another form on export. Avoid tag keys containing spaces, special characters, or inconsistent casing.

Use short, stable, meaningful names such as `method`, `route`, `status`, `result`, `region`. When a backend has reserved keywords or specific label constraints, check the registry's naming conventions and mapping rules.

### 5.2. Tags and Resource Attributes Are Not the Same

In OTLP, resource attributes describe the service/process emitting metrics, while metric attributes describe individual data groups. For example:

| Information | Appropriate location |
| --- | --- |
| `service.name=order-service` | Resource attribute |
| `deployment.environment=production` | Resource attribute |
| `service.version=2.4.1` | Resource attribute |
| `channel=web` | Metric attribute |
| `result=success` | Metric attribute |
| `route=/orders/{id}` | Metric attribute |

Prometheus typically attaches `job` and `instance` from target/scrape configuration. There is no need to manually add `instance` to each meter if Prometheus already provides that label. With OTLP, resource attributes can be attached at the resource level; do not duplicate them into every metric attribute unless there is a clear need.

### 5.3. Missing Tags, Empty Values, and Fallback Values

An absent tag, a tag with an empty value, and a tag with value `unknown` may be treated as distinct time series by a backend. Standardize rules for handling `null`, empty strings, and out-of-list values.

Example normalizing sales channel into a fixed set:

```java
import java.util.Locale;

private String normalizeChannel(String raw) {
    if (raw == null) {
        return "other";
    }

    String normalized = raw.trim().toLowerCase(Locale.ROOT);
    switch (normalized) {
        case "web":
        case "mobile":
        case "partner":
            return normalized;
        default:
            return "other";
    }
}
```

As a result, the tag has at most four values: `web`, `mobile`, `partner`, and `other`. Apply the same rule at every call site so backends receive the exact same classification dimensions.

### 5.4. Cardinality Can Multiply on Export

Each tag combination can create a separate time series. If a metric has 4 `method` values, 8 `route` values, and 4 `status` values, the upper bound is 4 × 8 × 4 = 128 combinations. Adding `user_id` with hundreds of thousands of values can cause the series count to explode.

Do not put values that vary per request or per user into tags:

- user ID, order ID, session ID;
- request ID, trace ID;
- full URLs with path variables or query strings;
- email, exception messages, or free-form data.

Metrics are for aggregating trends; logs and traces are better suited for investigating a specific request or entity.

## 6. Comparison Table of Common Differences

| Aspect | Prometheus | OTLP/OpenTelemetry | StatsD/Datadog | Graphite |
| --- | --- | --- | --- | --- |
| Name | Naming convention usually uses snake_case; counters may have `_total` | Metric name and unit transmitted as separate fields | Usually hierarchical names; rules depend on StatsD flavor and registry | Usually a hierarchical path with segments separated by dots |
| Time unit | Timers typically exported in seconds and may append `_seconds` | Unit can be transmitted separately, e.g., `s` | Registry/backend decides scaling, suffixes, and interpretation | Usually requires agreeing on unit conventions in the path or external metadata |
| Receipt timing | Pull via scrape interval | Push per export step or pipeline | Usually push per flush interval | Usually push per registry schedule |
| Accumulation | Counters usually stored as cumulative series; queries use `rate`/`increase` | Supports cumulative or delta temporality | Semantics depend on metric type, StatsD flavor, and agent | Semantics depend on metric type and roll-up/storage setup |
| Tags | Labels | Metric attributes; resource attributes at the resource level | DogStatsD supports key-value tags; other StatsD flavors may have different limits | Can be encoded in path or use tagged-series support depending on backend |
| Distribution | Classic/native histograms depending on configuration and support | OTLP Histogram data points | Distribution/histogram depends on registry, protocol, and backend | Often needs series conventions or backend extensions to represent distributions |
| Migration risks | Names, suffixes, labels, and buckets | Units, resource, temporality, attributes | Tag encoding, metric type, and flush semantics | Path mapping, roll-up, and tagged-series limits |

This table describes common architectural differences. Specific registries may support different feature sets; consult the configuration and documentation for your exact version before committing to behavior.

## 7. Example Preserving Meaning When Exporting to Multiple Backends

Start from a clear business definition:

- Metric: `shop.checkout.duration`.
- Meaning: checkout processing time.
- Logical unit: seconds when reading/exporting.
- Tags: `channel` and `result`, each with a bounded set of values.
- Recording point: wraps the entire checkout operation being measured.

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {
    private final Timer checkoutDuration;

    public CheckoutMetrics(MeterRegistry registry) {
        this.checkoutDuration = Timer.builder("shop.checkout.duration")
                .description("Time spent completing checkout")
                .tag("channel", "web")
                .tag("result", "success")
                .register(registry);
    }

    public void record(long duration, TimeUnit unit) {
        checkoutDuration.record(duration, unit);
    }
}
```

When using the Prometheus registry, exported names and units may be normalized to Prometheus conventions; when using the OTLP registry, units and attributes are represented in the OTLP model. Business code still records the same quantity and same input unit.

Conditions for comparing results between two backends:

1. The exact same business boundary is measured.
2. The same tag keys and value sets after normalization.
3. The same logical unit and conversion rules.
4. The same query time range or equivalent export windows.
5. The same histogram/percentile semantics if comparing distributions.

If one backend receives locally computed p95 while another computes p95 from a cluster-wide aggregated histogram, the two values can differ despite sharing the same metric name. You must compare the same data scope and calculation method.

## 8. Verification Process When Adding or Changing a Registry

Do not rely solely on names in code or dashboards. Verify layer by layer:

1. **Inspect meters in Micrometer**: verify name, type, description, base unit, and tags via `Meter.Id`.
2. **Inspect the registry**: use the exposition endpoint, `scrape()`, or an appropriate test exporter to check actual names and units.
3. **Inspect transport**: verify scrape target or OTLP endpoint, interval, content type, and authentication.
4. **Inspect Collector/agent**: check resource attributes, metric attributes, units, and temporality upon receipt.
5. **Inspect backend**: query a sample metric and compare values against known input data.
6. **Inspect dashboards/alerts**: verify queries use the correct names, units, labels, and time windows.

### 8.1. Inspecting Meter.Id in Java

```java
import io.micrometer.core.instrument.Meter;

Meter.Id id = checkoutDuration.getId();

String name = id.getName();
String channel = id.getTag("channel");
String unit = id.getBaseUnit();
Meter.Type type = id.getType();
```

This is information at the Micrometer layer. It does not reveal the full final name stored by Prometheus or another backend. You still need to inspect the registry's output.

### 8.2. Inspecting Prometheus Exposition

With Spring Boot, read `/actuator/prometheus` and verify:

- Metric name and suffixes.
- Unit in the name or description.
- Label keys/values.
- Metric type and buckets if histograms are enabled.
- Count, sum, and max values consistent with performed operations.

### 8.3. Inspecting OTLP

With OTLP, inspect payloads at the Collector or use a test receiver to verify:

- Resource attributes such as `service.name` and `deployment.environment`.
- Metric name, unit, and metric attributes.
- Data point type such as Sum, Gauge, or Histogram.
- Cumulative/delta temporality.
- Timestamp and time interval of data points.

### 8.4. Testing Unit Conversion

Pick a sample with an easy-to-verify value, such as recording 250 ms. Confirm backend output corresponds to 0.25 seconds if the backend represents seconds. For a 4,096-byte payload, confirm every instance records bytes before the backend converts to KiB/MiB for display.

Do not merely change a dashboard label from `ms` to `s` without performing the corresponding division. A unit label does not change the underlying data values.

## 9. Common Pitfalls When Comparing Multiple Systems

- **Different metric names:** the registry normalizes dots, letter casing, or adds suffixes; queries using the Micrometer-layer name fail to find backend series.
- **Inconsistent units:** one instance records ms, another records s, or bytes/kilobytes are mixed in the same metric.
- **Confusing duration with export interval:** request duration is operation length; step is the metrics send interval.
- **Confusing timestamp with event occurrence time:** pull scrapes typically attach collection time, not necessarily business event time.
- **Confusing cumulative with delta:** backend repeatedly sums cumulative values or treats deltas as long-term totals.
- **Changed tag keys/values:** naming conventions or normalization produce labels differing from queries/dashboards.
- **Resource attributes duplicated as metric tags:** increases cardinality and creates unnecessary dimensions.
- **Inconsistent missing tags:** missing tag, empty value, and `unknown` create separate groups.
- **Comparing percentiles of different scopes:** per-instance p95 is not equivalent to service-wide p95.
- **Overlooking histogram buckets:** a single timer meter can generate multiple time series in the backend.
- **Testing only SimpleMeterRegistry:** that test does not verify naming conventions, transport, or payloads of production registries.

## 10. Checklist for Keeping Semantics Consistent Across Backends

- [ ] Name meters neutrally to describe the business quantity.
- [ ] Explicitly document the logical unit of each metric.
- [ ] Use Timer APIs with explicit `TimeUnit` and standardize base units.
- [ ] Use an appropriate `baseUnit` for DistributionSummary.
- [ ] Distinguish duration, timestamp, scrape interval, export step, and temporality.
- [ ] Verify metric names after the registry applies naming conventions.
- [ ] Distinguish resource attributes from metric tags/labels.
- [ ] Normalize tag keys/values and bound cardinality.
- [ ] Do not put IDs or free-form data into tags.
- [ ] Compare identical data scopes, time windows, and percentile methods.
- [ ] Inspect actual payloads at the endpoint, Collector, or agent.
- [ ] Update queries, dashboards, and alerts when names/units/labels change.

When transitioning between systems, the goal is to preserve the meaning of measurements even when representations differ. Treat names, units, time, and tags as a data contract: define them clearly at the instrumentation layer, understand how the registry maps them to the backend, and verify actual payloads before updating dashboards or alerts. This approach keeps numbers comparable and prevents silent discrepancies when changing monitoring systems.

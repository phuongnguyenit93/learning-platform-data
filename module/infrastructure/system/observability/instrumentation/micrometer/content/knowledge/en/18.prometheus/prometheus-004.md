# Converting Micrometer names, units, and tags into Prometheus series

Micrometer lets Java applications name meters using business semantics, such as `orders.created` or `checkout.payment.duration`. When using the Prometheus registry, meter names and tags are converted to Prometheus naming conventions before being exported to the exposition endpoint. Units can also be reflected in the metric name, while tags become labels that distinguish time series.

Therefore, the name seen in Java code is not necessarily identical to the name queried in PromQL. To read the data accurately, you need to understand three steps: Micrometer identifies a meter by name and tags; the Prometheus naming convention normalizes the name and tag keys; the registry exports one or more metric series depending on the meter type and distribution configuration.

## From Meter.Id to time series

`Meter.Id` carries the name, tag set, meter type, and metadata such as description or base unit. The core part used to distinguish a meter in a registry is the name together with the tag set; the meter type must also be compatible when multiple places register the same identifier. Example:

```java
Counter.builder("orders.created")
        .tag("channel", "web")
        .register(registry);
```

The meter has name `orders.created` and tag `channel=web`. In Prometheus, a time series is identified by the metric name together with the complete set of labels. If the same metric is exported with `channel="web"` and `channel="mobile"`, Prometheus stores two distinct series.

```mermaid
flowchart TD
    A[Meter.Id in Micrometer] --> B[Name: orders.created]
    A --> C[Tag: channel = web]
    B --> D[Prometheus naming convention]
    C --> E[Convert tag key to label name]
    D --> F[orders_created_total]
    E --> G[channel="web"]
    F --> H[Prometheus time series]
    G --> H
```

Conversion rules are the responsibility of the Prometheus registry. Business code should use meaningful names and stable tags; do not manually rename meters into Prometheus form directly in the service just to anticipate what the exporter will output.

## Metric name normalization

Prometheus requires metric names to conform to identifier syntax. Micrometer's Prometheus naming convention converts meter names according to rules compatible with that format. Under common naming behavior:

- Dots separating parts of a Micrometer name are converted to underscores.
- Characters incompatible with Prometheus metric names are normalized, typically to underscores.
- Metric names get unit suffixes or metric type suffixes added when the registry needs to express them.
- Counters are typically exported with the `_total` suffix to indicate a cumulative value.

Common conversion examples:

| Micrometer meter name | Illustrative Prometheus metric name | Notes |
|---|---|---|
| `orders.created` | `orders_created_total` | Counter is represented as a cumulative total |
| `worker.queue.depth` | `worker_queue_depth` | Gauge reflects the current value |
| `http.server.requests` (Timer) | `http_server_requests_seconds_count`, `http_server_requests_seconds_sum` | Timer exports count and total duration in seconds |
| `http.request.payload.size` (base unit `bytes`) | `http_request_payload_size_bytes_count`, `http_request_payload_size_bytes_sum` | DistributionSummary exports count and total amount in bytes |

These are illustrative names following Micrometer's common Prometheus convention. The final name also depends on the registry version, meter type, base unit, and histogram configuration. Inspect the application's actual exposition before writing queries or alerts.

### Avoid manually adding suffixes to meter names

Name the meter after the quantity, such as `checkout.payment.duration`, then declare or let the registry determine the unit. For a Timer, the registry knows the quantity is time and exports the standard unit according to its convention. If you manually include `_seconds` in the name and the registry adds the unit again, the metric can end up with duplicated suffixes or confusing names.

Similarly, a Counter should have a name describing the event such as `orders.created`; the registry will export the appropriate counter suffix. There is no need to name the source `orders_created_total` and expect all registries to handle it identically.

## Units and base unit

Units tell readers what quantity a value represents and help backends apply appropriate display or querying behavior. Micrometer can obtain units from the meter type, such as a Timer measuring time, or from `baseUnit(...)` declared by the application for custom meters.

### Timer normalizes time

Timer accepts durations via Java APIs and manages unit conversion. Example:

```java
import java.time.Duration;

Timer requestDuration = Timer.builder("http.server.request.duration")
        .description("HTTP request processing duration")
        .register(registry);

requestDuration.record(Duration.ofMillis(250));
```

With the Prometheus registry, durations are typically exported in seconds and the unit is reflected in the metric name, e.g., `http_server_request_duration_seconds_count` and `http_server_request_duration_seconds_sum`. If 250 ms is recorded, the exported total time corresponds to 0.25 seconds. Do not multiply or divide further in PromQL just because the Java code used `Duration.ofMillis(...)`.

### DistributionSummary uses baseUnit

For non-time quantities, declare `baseUnit` to clarify the unit:

```java
DistributionSummary payloadSize = DistributionSummary.builder(
                "http.request.payload.size")
        .description("Request payload size")
        .baseUnit("bytes")
        .register(registry);

payloadSize.record(8_192);
```

With the Prometheus convention, the `bytes` unit is typically appended to the metric name, producing names like `http_request_payload_size_bytes_count` and `http_request_payload_size_bytes_sum`. `baseUnit("bytes")` describes the exported unit; it does not automatically convert values passed to `record(...)`. Code must ensure the number `8_192` is actually in bytes.

If the data source is in KiB, convert it to bytes before recording or choose another standard unit and stay consistent. Do not record bytes and another unit into the same DistributionSummary.

### Counter and Gauge do not have automatic units

Counters typically count event occurrences. Gauges typically reflect a current value. If the quantity needs a unit such as bytes, connections, or items, describe it clearly in the name, description, or base unit as supported by the builder and registry. Do not assume the registry can infer units from the business meaning of the name.

## Micrometer tags become Prometheus labels

Tag keys in Micrometer are converted to label names. Label names must conform to Prometheus syntax, so invalid characters in keys may be normalized. Example:

```java
registry.counter(
        "http.server.requests",
        "http.method", "GET",
        "status.code", "200")
        .increment();
```

Exported label names can be `http_method` and `status_code`. Label values such as `GET` or `200` are exported as string values of labels; they are not concatenated into the metric name. In exposition, the data has an illustrative form:

```text
http_server_requests_total{http_method="GET",status_code="200"} 1.0
```

The registry escapes special characters needed in label values according to the exposition format. Nevertheless, do not use free-form values or sensitive data as labels. Values such as user IDs, emails, request IDs, tokens, or full URLs both risk leaking data and create massive cardinality.

### A label set identifies a series

Two samples with the same metric name but differing by one label value are two time series:

```text
orders_created_total{channel="web"} 12
orders_created_total{channel="mobile"} 8
```

A sample with an added or missing label is also a different series. Label order in exposition does not alter series identity; what matters is the metric name and the complete label set.

If there are 3 values for `channel`, 5 values for `status`, and 4 values for `region`, the maximum combinations for a metric family is:

\[
3 \times 5 \times 4 = 60
\]

This is the combination limit before factoring in instance count and the series created by histograms. Only choose labels genuinely needed to group dashboards or alerts.

## Common tags become shared labels

Micrometer allows adding common tags to meters in a registry:

```java
registry.config().commonTags(
        "service", "checkout",
        "environment", "production",
        "region", "ap-southeast-1");
```

These common tags are added to meters when the registry exports data. An exposition line might look like:

```text
orders_created_total{channel="web",service="checkout",environment="production",region="ap-southeast-1"} 12
```

Common tags are useful for filtering by service, environment, or deployment region. They also increase label dimensions and series counts when values differ across processes. Configure common tags before meters are registered to ensure all meters have the same set of dimensions.

Prometheus typically attaches target labels such as `job` and `instance` when scraping. These labels come from scrape configuration and service discovery, not necessarily from Micrometer-created tags. When analyzing system-wide cardinality, account for both application tags and target labels added by Prometheus.

Avoid creating an `instance` common tag if Prometheus already attaches a target label of the same name. Name collisions between common tags and target labels can lead to conflicts or overwrite behavior depending on scrape configuration. Choose a single source of ownership for each data dimension.

## One meter can export into multiple series

Names and tags are not the whole story. The meter type determines how many measurements are exported:

| Meter | Commonly seen Prometheus data | Notes |
|---|---|---|
| Counter | One cumulative total series, typically suffixed with `_total` | Each label combination creates one series |
| Gauge | One current value series | Does not represent history of changes between scrapes |
| Timer | `_count`, `_sum`, typically `_max` | Time unit is typically normalized to seconds |
| DistributionSummary | `_count`, `_sum`, possibly `_max` | Unit depends on declared base unit |
| Timer or DistributionSummary with histogram enabled | Adds `_bucket` series with label `le` | Each bucket boundary increases series count |
| Client-side percentiles | Percentile values exported per registry rules | Cannot sum each instance's p95 to get cluster-wide p95 |

Example Timer with histogram enabled:

```java
Timer requestTimer = Timer.builder("http.server.request.duration")
        .publishPercentileHistogram()
        .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(500),
                Duration.ofSeconds(2))
        .tag("route", "/orders/{orderId}")
        .register(registry);
```

A Prometheus classic histogram may export series such as:

```text
http_server_request_duration_seconds_bucket{le="0.1",route="/orders/{orderId}"} 120
http_server_request_duration_seconds_bucket{le="0.5",route="/orders/{orderId}"} 190
http_server_request_duration_seconds_bucket{le="2.0",route="/orders/{orderId}"} 199
http_server_request_duration_seconds_bucket{le="+Inf",route="/orders/{orderId}"} 200
http_server_request_duration_seconds_count{route="/orders/{orderId}"} 200
http_server_request_duration_seconds_sum{route="/orders/{orderId}"} 31.4
```

Prometheus buckets are cumulative buckets: the `le="0.5"` bucket contains all observations less than or equal to 0.5 seconds, including observations already in the 0.1-second bucket. This is an illustrative example; actual bucket count, labels, and metric names depend on configuration and registry.

Histograms allow the backend to sum corresponding buckets across multiple instances and then estimate percentiles. If only client-calculated percentiles are exported, each instance has its own percentile and cannot be aggregated via simple addition or averaging.

## Checking actual names and labels via the endpoint

With Spring Boot, add Actuator and the Prometheus registry:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Expose the Prometheus endpoint in `application.properties`:

```properties
management.endpoints.web.exposure.include=health,prometheus
```

Once the application starts, call the endpoint:

```text
GET /actuator/prometheus
```

In the returned content, inspect:

1. `# HELP` lines to see metric descriptions and family names.
2. `# TYPE` lines to see the metric type published by the exporter.
3. Actual metric names and suffixes such as `_total`, `_seconds`, `_bytes`, `_count`, `_sum`, `_max`, or `_bucket`.
4. The set of label names and label values after common tags are applied.
5. The histogram `le` label and configured bucket boundaries.

Do not rely solely on meter names in code when writing PromQL. The exposition endpoint is the direct evidence of how the current registry converts metrics.

## Querying PromQL with converted names

After confirming names at the endpoint, use the Prometheus names in queries. Example counting order creation rate:

```promql
sum by (service) (
  rate(orders_created_total[5m])
)
```

Calculating mean processing duration from a Timer:

```promql
sum by (service) (
  rate(http_server_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_server_request_duration_seconds_count[5m])
)
```

Estimating p95 from a histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
```

The metric names in the examples are illustrative names corresponding to the described meters. In a real application, replace them with names obtained from the exposition endpoint. In particular, do not apply `rate()` to a metric already exported by the exporter as delta or rate; verify temporality and metric type before querying.

## Avoiding name collisions after normalization

Two different meter names can become the same Prometheus name after normalization. For example, `orders.created` and `orders_created` may both convert to `orders_created`. If they have different meanings or meter types, name collision can cause metric family conflicts or make data hard to interpret.

Similarly, tag keys like `http.method` and `http_method` can normalize to the same label name. Before standardizing naming conventions in a project, inspect converted metric names and tag keys to avoid conflicts.

Principles to apply:

- Use a consistent naming convention, typically lowercase dot-separated components at the Micrometer layer.
- Do not simultaneously use multiple spellings that differ only by dots, underscores, or special characters.
- Do not create two meters of different types with the same metric name after normalization.
- Name tag keys consistently across modules.
- When renaming meters or tags, review dashboards, alerts, and recording rules that depend on old names.

`MeterFilter` can rename meters or tags before registration, but mappings must be consistently designed and tested. Do not use filters to mask name collisions without clearly determining which metric is the canonical source.

## Cardinality after conversion to labels

Each combination of metric name and label set creates a time series. If a Timer has 4 `method` values, 5 `status` groups, 20 route templates, and 8 instances, the base series combinations can reach:

\[
4 \times 5 \times 20 \times 8 = 3.200
\]

If the Timer enables a histogram with 15 buckets, the number of bucket series can reach around:

\[
3.200 \times 15 = 48.000
\]

This is an estimate for buckets alone, before adding `_count`, `_sum`, `_max`, the `+Inf` bucket, or other target dimensions. Therefore, tags and histograms must be chosen based on real operational questions.

Do not attach unbounded values such as `userId`, `orderId`, `requestId`, email, token, or URLs containing IDs as labels. For HTTP, use route templates such as `/orders/{orderId}` instead of `/orders/12345`. Use logs or traces to investigate individual requests.

## Common pitfalls

| Symptom | Common cause | How to check or fix |
|---|---|---|
| PromQL reports metric not found | Used Micrometer name instead of normalized name | Read `/actuator/prometheus` and use the exact exported name |
| Metric has a different unit suffix than expected | Registry added base unit or normalized by meter type | Check Timer, `baseUnit`, and exposition name |
| Label name differs from tag key in code | Naming convention normalized characters | Inspect label names in exposition |
| Duplicate metric family | Two source names normalize to the same name or meter type conflict | Standardize naming conventions and check rename filters |
| Series count spikes | High-cardinality tag or histogram with too many buckets | Reduce cardinality, normalize routes, and only enable needed histograms |
| Missing `le` | Histogram not enabled or registry uses a different export style | Check histogram config and Prometheus client/registry type |
| Time values have wrong unit | Interpreted seconds as milliseconds or converted twice | Timers usually export seconds; check suffix and unit in exposition |
| `instance` or `job` label present even though not declared in code | Prometheus attaches target labels during scrape | Distinguish app-exported labels from labels added by scrape config |

## Implementation checklist

- [ ] Meter names follow a consistent convention at the Micrometer layer.
- [ ] Checked metric names after Prometheus naming convention conversion.
- [ ] Not manually adding unit suffixes or `_total` when the registry manages that part.
- [ ] Timers are understood in exported units, typically seconds.
- [ ] DistributionSummary declares the correct `baseUnit` and recorded values use the same unit.
- [ ] Tag keys are checked after normalization to label names.
- [ ] Label values have a finite set and contain no identifiers or sensitive data.
- [ ] Common tags do not conflict with target labels like `job` and `instance`.
- [ ] Histogram buckets and expanded measurements are accounted for in cardinality.
- [ ] Verified `# HELP`, `# TYPE`, metric names, and labels directly at the exposition endpoint.
- [ ] PromQL, dashboards, and alerts use verified metric names.

Micrometer keeps the meter API independent of the backend; the Prometheus registry translates names, units, and tags into metric names and labels following Prometheus conventions. One meter can create multiple series when it has multiple tags or when a Timer/DistributionSummary exports a histogram. Use the exposition endpoint as the final source of confirmation, keep names and labels stable, normalize units before recording, and control cardinality so data can be queried reliably.

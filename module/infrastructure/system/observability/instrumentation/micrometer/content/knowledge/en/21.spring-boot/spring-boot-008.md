# Distinguishing Meter Names in Actuator from Names Exported to Prometheus

In a Spring Boot application using Micrometer, the same meter can appear under two different names depending on which endpoint is accessed. The Actuator Metrics endpoint displays the meter name using the Micrometer identity registered by the application. The Prometheus endpoint displays a name converted according to Prometheus naming conventions, and may also add units and suffixes based on the metric type.

For example, application code registers **orders.created**. Actuator looks up the meter by the name **orders.created**, while Prometheus typically receives a counter named **orders_created_total**. These are the same measurement at two different representation layers, not two separate business meters.

## 1. Two Endpoints, Two Purposes

Spring Boot Actuator and Micrometer provide two endpoints commonly used when inspecting metrics:

| Endpoint | Purpose | Data format |
| --- | --- | --- |
| `/actuator/metrics` | List meters managed by the application | List of Micrometer meter names |
| `/actuator/metrics/{name}` | View measurements and tags of a meter | JSON by Meter.Id |
| `/actuator/prometheus` | Provide data for Prometheus to scrape | Prometheus exposition format |

The `/actuator/metrics` endpoint helps developers inspect instrumentation inside the application. The `/actuator/prometheus` endpoint serves Prometheus data collection. Both endpoints read the same registry, yet present data under two different contracts.

~~~mermaid
flowchart TD
    A["Application code"] --> B["MeterRegistry"]
    B --> C["Meter.Id<br/>orders.created"]
    B --> D["Actuator Metrics endpoint"]
    B --> E["PrometheusMeterRegistry"]
    D --> F["/actuator/metrics/orders.created<br/>JSON, Micrometer name"]
    E --> G["Prometheus NamingConvention"]
    G --> H["/actuator/prometheus<br/>orders_created_total"]
~~~

Do not use Prometheus-normalized names to query the Actuator Metrics endpoint. Conversely, do not assume a dot-separated canonical name in code will appear unchanged in Prometheus.

## 2. Canonical Meter Names in Micrometer

When registering a meter, the application provides a name and tags to MeterRegistry:

~~~java
Counter created = registry.counter(
    "orders.created",
    "channel", "web"
);
created.increment();
~~~

The name `orders.created` is the canonical name used by instrumentation. It is part of `Meter.Id`, along with tags and other metadata. In Actuator Metrics, this name is used to locate the meter:

~~~text
GET /actuator/metrics/orders.created
~~~

You can filter by tag:

~~~text
GET /actuator/metrics/orders.created?tag=channel:web
~~~

The JSON response may have a structure similar to:

~~~json
{
  "name": "orders.created",
  "measurements": [
    {
      "statistic": "COUNT",
      "value": 12.0
    }
  ],
  "availableTags": [
    {
      "tag": "channel",
      "values": ["web", "mobile"]
    }
  ]
}
~~~

Actual responses also depend on the meter, tags, description, base unit, and Spring Boot version. For a Timer, the measurements list may include `COUNT`, `TOTAL_TIME`, and `MAX`. This endpoint shows which meters the registry manages and the statistics Micrometer provides; it does not simulate the Prometheus scrape format.

### Naming Rules in Code

- Use meaningful canonical names, usually hierarchical with dots, such as `orders.create.duration`.
- Keep names stable across application versions.
- Use tags to categorize along dimensions with finite value sets.
- Do not encode channel, user ID, or request ID into meter names.
- Set `baseUnit` and `description` when they help readers understand the quantity.

The canonical name is the contract at the instrumentation layer. It does not have to follow the exact character rules of every backend because the registry handles conversion upon export.

## 3. How Does Prometheus NamingConvention Convert Names?

Prometheus has its own metric and label naming conventions. The Prometheus registry applies a NamingConvention to convert Micrometer names into valid names matching Prometheus semantics.

Common transformations include:

- Dots or hyphens in canonical names are converted to underscores.
- Characters incompatible with metric naming rules are normalized.
- Units are appended to names when consistent with Prometheus conventions.
- Counters are represented with the `_total` suffix.
- Timers are represented with seconds as the base unit and expose `count`, `sum`, and `max` series; histograms add buckets if enabled.

General examples:

| Meter in Micrometer code | Typical name seen in Prometheus |
| --- | --- |
| `orders.created` (Counter) | `orders_created_total` |
| `orders.queue.depth` (Gauge) | `orders_queue_depth` |
| `orders.create.duration` (Timer) | `orders_create_duration_seconds_count`, `_sum`, `_max` |
| `uploads.payload.size` (DistributionSummary, base unit bytes) | `uploads_payload_size_bytes_count`, `_sum`, `_max` |

Exact names also depend on meter type, base unit, histogram/percentile configuration, naming convention, and registry/client version. Therefore, inspect the actual exposition when writing queries.

## 4. Counter: The `_total` Suffix in Prometheus

A Micrometer Counter represents a cumulative, monotonically increasing value over the meter's lifetime. Prometheus represents this metric type as a counter and typically exports the series name with a `_total` suffix.

Instrumentation code:

~~~java
registry.counter(
    "orders.created",
    "channel", "web"
).increment();
~~~

Prometheus exposition may look like:

~~~text
# HELP orders_created_total
# TYPE orders_created_total counter
orders_created_total{channel="web"} 12.0
~~~

Actuator Metrics still looks up `orders.created`, while Prometheus queries use `orders_created_total`. When writing PromQL, use the exported name:

~~~promql
sum(rate(orders_created_total[5m]))
~~~

Do not manually add a `_total` suffix to the canonical name when registering a Counter just because you see it in Prometheus. The registry already handles representing counters according to the backend's convention. If a canonical name already includes a suffix or uses special configuration, check the exposition to avoid duplicate suffixes or conflicts.

## 5. Timer: Seconds Unit and Component Series

Timer records execution count and duration. Micrometer allows recording in various units, whereas Prometheus standardizes time in seconds. The registry converts values during export.

~~~java
Timer timer = Timer.builder("orders.create.duration")
    .description("Time to create an order")
    .tag("channel", "web")
    .register(registry);

timer.record(() -> orderService.create(command));
~~~

In Prometheus, common series include:

~~~text
orders_create_duration_seconds_count{channel="web"} 12
orders_create_duration_seconds_sum{channel="web"} 1.84
orders_create_duration_seconds_max{channel="web"} 0.42
~~~

Meaning:

- `_count`: number of recordings.
- `_sum`: total duration of recordings, in seconds.
- `_max`: maximum value according to Timer statistical semantics and the window maintained by the registry.

If histograms are enabled, Prometheus also receives buckets:

~~~text
orders_create_duration_seconds_bucket{channel="web",le="0.1"} 4
orders_create_duration_seconds_bucket{channel="web",le="0.3"} 9
orders_create_duration_seconds_bucket{channel="web",le="+Inf"} 12
~~~

Buckets are cumulative counts of observations less than or equal to the `le` threshold. The canonical metric name remains `orders.create.duration` in Micrometer and Actuator; the `_seconds_count`, `_seconds_sum`, and `_seconds_bucket` suffixes belong to Prometheus's representation.

Querying p95 on the histogram can use:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(orders_create_duration_seconds_bucket[5m])
  )
)
~~~

This query requires histograms to be enabled and buckets to be exported. If only `count`/`sum`/`max` exist without buckets, histogram quantiles cannot be computed with the query above.

## 6. DistributionSummary and Base Unit

DistributionSummary records the distribution of a quantity that is not necessarily time, such as payload size. Base unit helps the registry convert and name the metric appropriately for the backend.

~~~java
DistributionSummary payloadSize = DistributionSummary
    .builder("uploads.payload.size")
    .description("Received payload size")
    .baseUnit("bytes")
    .register(registry);

payloadSize.record(64 * 1024);
~~~

Prometheus may export series like:

~~~text
uploads_payload_size_bytes_count 1
uploads_payload_size_bytes_sum 65536
uploads_payload_size_bytes_max 65536
~~~

If no base unit is declared, the exported name may omit the unit segment. Do not include the unit in the canonical name while also declaring `baseUnit` if doing so duplicates the unit in the exported name. Choose a consistent convention and inspect the final name.

## 7. Tags in Actuator Become Labels in Prometheus

Micrometer calls classification dimensions "tags". Prometheus calls these dimensions "labels". Values usually preserve their semantic content, while keys may be normalized to fit Prometheus naming rules.

Code:

~~~java
registry.counter(
    "orders.created",
    "channel", "web",
    "result", "success"
).increment();
~~~

Actuator JSON may display:

~~~json
{
  "name": "orders.created",
  "availableTags": [
    {"tag": "channel", "values": ["web"]},
    {"tag": "result", "values": ["success"]}
  ]
}
~~~

Prometheus exposition may display:

~~~text
orders_created_total{channel="web",result="success"} 1.0
~~~

Tags do not change the canonical name of a meter; they create dimensions that distinguish meters or series. In Prometheus, each combination of label values can create a separate time series.

### Common Tags

Common tags are added at the registry level, such as `service` and `environment`. They typically appear in both the Actuator endpoint and Prometheus labels, still subject to the registry's label name conversion rules.

~~~java
registry.config().commonTags(
    "service", "order-service",
    "environment", "production"
);
~~~

Do not put request ID, user ID, email, or order ID into tags. High cardinality increases time series count, storage footprint, and query cost.

## 8. Configuring Endpoints in Spring Boot

To use both endpoints, the application needs Actuator and the Prometheus registry:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

To expose both the metrics endpoint and the Prometheus scrape endpoint:

~~~properties
management.endpoints.web.exposure.include=health,metrics,prometheus
~~~

Once the application is running:

~~~bash
curl http://localhost:8080/actuator/metrics
curl http://localhost:8080/actuator/metrics/orders.created
curl "http://localhost:8080/actuator/metrics/orders.created?tag=channel:web"
curl http://localhost:8080/actuator/prometheus
~~~

The second command uses Micrometer's canonical name. The last command returns the exposition for Prometheus scraping, where names are normalized. If only `prometheus` is exposed, the `metrics` endpoint may be inaccessible; conversely, exposing `metrics` does not automatically create a Prometheus registry if the corresponding dependency is missing.

In production, configure security for Actuator endpoints. Do not expose all management endpoints to public networks merely for debugging convenience.

## 9. Reading the Same Meter via Both Endpoints

Suppose a service registers:

~~~java
Counter counter = registry.counter(
    "orders.created",
    "channel", "web"
);

counter.increment(3);
~~~

Actuator lookup:

~~~text
GET /actuator/metrics/orders.created?tag=channel:web
~~~

Prometheus exposition:

~~~text
orders_created_total{channel="web"} 3.0
~~~

Both results refer to the exact same meter:

| Attribute | Actuator Metrics | Prometheus |
| --- | --- | --- |
| Name | `orders.created` | `orders_created_total` |
| Tag/label | `channel=web` | `channel="web"` |
| Data format | JSON measurements | Text exposition |
| Primary user | Developers, operators debugging the app | Prometheus scraper and PromQL |
| Unit/suffix convention | Per `Meter.Id` and measurements | Per Prometheus `NamingConvention` |

When debugging, start from the canonical name in Actuator to confirm instrumentation registered the meter. Then check the exposition to confirm the registry converted and exported the meter as intended.

## 10. Name Collisions After Normalization

Two distinct canonical names can become the exact same name after conversion to Prometheus format. For example:

~~~text
cache.hit-rate
cache.hit_rate
~~~

Both can be normalized to:

~~~text
cache_hit_rate
~~~

In addition, rules adding units or suffixes by meter type can make two different canonical names indistinguishable on the backend. The registry may reject the meter, log warnings, or handle it according to the implementation when a conflict is detected.

To avoid this:

- Use a consistent canonical naming convention.
- Do not mix dots, underscores, and hyphens arbitrarily for the same concept.
- Do not create two meters with the same purpose but different types using names that normalize to the same string.
- Set a clear base unit and do not repeat the unit in the name.
- Check exposition after adding new meters.

If Actuator shows two distinct names but Prometheus shows only one series or encounters a registration error, inspect the normalized output and suffixes added by the registry.

## 11. NamingConvention and Registry Versions

Micrometer uses the registry's `NamingConvention` to convert meter names and tag keys to backend conventions. The Prometheus registry provides its own convention; naming conventions can differ from other registries like StatsD or OTLP.

Therefore:

- Do not assume names exported by Prometheus match names exported by OTLP or StatsD.
- Do not write PromQL queries based on canonical names in code without verifying the exported exposition name.
- When upgrading Micrometer or the Prometheus Java Client, re-verify names, units, suffixes, and histogram exposition.
- If the application customizes `NamingConvention`, treat the change as part of the metrics contract since dashboards and alerts may depend on exported names.

A registry upgrade may leave instrumentation code untouched while changing exposition details. This is why an integration test for `/actuator/prometheus` is needed rather than testing Counter/Timer solely with `SimpleMeterRegistry`.

## 12. Testing and Diagnostics

### Checking Instrumentation via Actuator

After invoking the business operation, access:

~~~text
/actuator/metrics/orders.created
~~~

If the meter does not appear, check:

- Whether code actually calls `registry.counter(...)` or registers the meter.
- Whether the meter was denied by a `MeterFilter`.
- Whether the Spring Boot-managed registry is being injected.
- Whether the canonical name and tags are accurate.

### Checking Export via Prometheus

Access:

~~~text
/actuator/prometheus
~~~

Look for the normalized name, such as `orders_created_total`. If Actuator shows the meter but Prometheus exposition does not, check:

- Prometheus registry dependency and auto-configuration.
- MeterFilters or export configuration.
- Name collisions after `NamingConvention`.
- Whether the endpoint is exposed and the registry has the right scrape format.

### Integration Testing with PrometheusMeterRegistry

You can test exposition directly using the real registry:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class PrometheusNamingTest {

    @Test
    void exportsCounterUsingPrometheusName() {
        PrometheusMeterRegistry registry =
            new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);

        Counter counter = registry.counter(
            "orders.created",
            "channel", "web"
        );
        counter.increment();

        String exposition = registry.scrape();

        assertThat(exposition)
            .contains("orders_created_total")
            .contains("channel=\"web\"");

        registry.close();
    }
}
~~~

The `io.micrometer.prometheusmetrics` package applies to the Prometheus registry using client 1.x in corresponding Micrometer versions. If the project uses the legacy `simpleclient` artifact, package imports will differ. Use the exact registry artifact selected by the project's dependency management.

This test verifies the name in the registry's exposition. A Spring Boot integration test can add an HTTP call to `/actuator/prometheus` to check both endpoint mapping and exposure.

## 13. Metric Name Reconciliation Checklist

- [ ] Identify the canonical name registered by code.
- [ ] Use the canonical name to query `/actuator/metrics/{name}`.
- [ ] Enable and expose the `metrics` endpoint if debugging via Actuator is needed.
- [ ] Add the Prometheus registry dependency at the right version.
- [ ] Use actual exposition to confirm Prometheus metric names.
- [ ] Verify the `_total` suffix on Counters.
- [ ] Verify the seconds unit and suffixes on Timers.
- [ ] Verify the `baseUnit` on DistributionSummaries.
- [ ] Reconcile tags in Actuator with labels in Prometheus.
- [ ] Check for collisions after name normalization.
- [ ] Verify histogram buckets if querying percentiles/SLOs.
- [ ] Have an integration test for Prometheus exposition.

Meter names in Actuator reflect the Micrometer identity registered by the application. Names in Prometheus are the result of `NamingConvention` along with metric type and unit representation rules. Use canonical names to debug instrumentation via Actuator, and use exported names when writing PromQL. Inspecting both endpoints helps separate meter registration errors from conversion or export errors.

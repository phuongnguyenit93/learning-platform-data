# Comparing Data Across Instances, Versions, and Environments

Metrics can only be compared when they describe the same quantity using the same conventions. Two instances may run the same service yet use different histogram configurations; two versions may rename meters or tags; staging and production environments may have different units, loads, or scrape intervals. Without standardizing these factors, dashboards easily lead to wrong conclusions even when every instance's data is valid.

Comparing metrics requires three layers of identity: the service being measured, the specific instance, and the deployment environment/version. Next, ensure the metric schema, units, tags, temporality, and aggregation methods share the same semantics. Micrometer provides meters and tags; the registry/exporter and collection system determine how that information is represented and stored.

## 1. Three Levels to Distinguish

| Level | Meaning | Example identifiers |
| --- | --- | --- |
| Service | A logical capability or application | `service=order-service` |
| Instance | A specific running process/container of the service | `instance=10.0.4.21:8080` |
| Deployment context | Environment, version, region, or deployment cluster | `environment=production, version=2.8.1, region=ap-southeast-1` |

A service can have multiple instances and multiple versions coexisting during a rolling deployment. When comparing performance across instances, keep the `instance` dimension. When viewing the whole service, aggregate across instances while keeping the `service`, `environment`, and `version` dimensions needed for analysis.

~~~mermaid
flowchart TD
    A["Service: order-service"] --> B["Environment: production"]
    B --> C["Version: 2.8.1"]
    C --> D["Instance A"]
    C --> E["Instance B"]
    B --> F["Version: 2.9.0"]
    F --> G["Instance C"]
    D --> H["Metrics series"]
    E --> H
    G --> H
~~~

During a new version rollout, data from `2.8.1` and `2.9.0` can coexist. This is necessary to compare behavior before and after release. If only `service` is labeled without `version`, dashboards cannot separate the two data groups during the rollout window.

## 2. Define a Stable Identity Label Set

A commonly useful label set for service metrics:

| Key | Example | Rule |
| --- | --- | --- |
| service | `order-service` | Stable logical name of the service |
| environment | `production`, `staging` | Bounded value set per environment |
| version | `2.9.0` | Meaningful release version for comparison |
| region | `ap-southeast-1` | Deployment region, if geographic comparison is needed |
| instance | `pod-7f9d` or target address | Instance identifier, usually added by the scrape/collector system |

Key names should be consistent across services and environments. Do not let Service A use `env`, Service B use `environment`, and Service C use `deployment` for the same concept if the backend needs unified queries.

### Service, Version, and Environment in Micrometer

You can add common tags to the registry using `MeterRegistryCustomizer` in Spring Boot:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration
class MetricsIdentityConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> commonMetricTags(
        Environment environment
    ) {
        return registry -> registry.config().commonTags(
            "service", environment.getRequiredProperty("app.identity.service"),
            "environment", environment.getRequiredProperty("app.identity.environment"),
            "version", environment.getRequiredProperty("app.identity.version")
        );
    }
}
~~~

Corresponding configuration:

~~~yaml
app:
  identity:
    service: order-service
    environment: production
    version: 2.9.0
~~~

Values must come from deployment configuration or trusted build metadata. Do not hard-code `production` in code, because the same artifact must run in staging and test environments.

`MeterRegistryCustomizer` applies common tags to meters in the configured registry. If the application has multiple registries, verify the customizer is applied to every registry that needs exporting.

### Where Should the Instance Label Be Managed?

In the Prometheus pull model, Prometheus typically attaches the `instance` label automatically from the scrape target. This differentiates targets without adding an instance ID to every meter in code. `service`, `environment`, and `version` can be common tags or target labels depending on discovery architecture.

In push/OTLP systems, instance identity is typically passed as a resource attribute such as `service.instance.id`. Choose one authoritative source and avoid attaching two different instance values to the same data.

Do not use request ID, user ID, order ID, or job ID as shared metric identifiers. These values change per event and cause unbounded time-series growth.

## 3. Metric Schemas Must Preserve Semantics

To compare two sets of metrics, verify the following properties:

- Meter name and business meaning.
- Meter type: `Counter`, `Gauge`, `Timer`, or `DistributionSummary`.
- Unit of measurement and conversion rules.
- Tag names, value types, and possible value sets.
- Histogram bucket/SLO boundaries if distributions must be aggregated.
- How the exporter represents cumulative or delta values.
- Scrape/flush intervals and retention policies.

For example, `orders.created` is the number of orders successfully created. If a new version renames it to `orders.accepted` with the same semantics, dashboards need a transition period or conversion expression. If the semantics changed, do not merge the two metrics as if they were identical.

### Units Must Be Consistent

A Micrometer `Timer` records duration using `Duration` or supported time units, yet registries may export in the backend's standard unit. Prometheus typically represents `Timer` in seconds with the `_seconds` suffix. `DistributionSummary` can declare a base unit such as `bytes`.

Do not compare directly:

- Milliseconds with seconds.
- Bytes with kilobytes without conversion.
- Request counts with business operation counts if their counting scopes differ.
- A `Timer` measuring an entire use case with a `Timer` measuring only a single dependency.

When changing units or measurement scope, treat it as a metric contract change and update dashboards/queries in a controlled manner.

## 4. Comparing Counters Across Instances and Versions

A `Counter` represents a cumulative total and typically resets when a process restarts. Therefore, raw counter values from two instances do not directly reflect processing rate.

Example:

| Instance | Current counter |
| --- | ---: |
| A | 1,200,000 |
| B | 80,000 |

You cannot conclude A processes faster than B from these two numbers alone. Instance A may simply have been running much longer. Use the rate of increase over time or the increase within an observation window.

With Prometheus:

~~~promql
sum by (service, environment, version) (
  rate(orders_created_total[5m])
)
~~~

This query computes the average rate of increase over a 5-minute window and sums across instances, keeping `service`, `environment`, and `version` for comparison.

To inspect each instance:

~~~promql
sum by (service, environment, version, instance) (
  rate(orders_created_total[5m])
)
~~~

`rate()` handles counter resets under Prometheus semantics. Do not compare raw counter values across processes with different uptimes. If you want total events over a time range, use `increase()`:

~~~promql
sum by (environment, version) (
  increase(orders_created_total[1h])
)
~~~

During a rollout, compare rates over the same window and workload group. A new version may receive less traffic and therefore have fewer total requests even with better latency.

## 5. Comparing Latency Using Compatible Histograms

A `Timer` can export count, sum, max, and histogram buckets depending on registry configuration. Histograms allow aggregating observations from multiple instances and computing quantiles over the combined distribution.

Example `Timer` configuration:

~~~java
Timer checkout = Timer.builder("business.checkout.duration")
    .description("Duration to complete checkout")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofSeconds(1)
    )
    .register(registry);
~~~

These buckets/SLOs are only examples. Choose boundaries based on product requirements and keep configurations compatible across instances/versions being compared.

With Prometheus classic histograms, buckets are cumulative counters under the `le` label. You can compute service-wide p95 by version:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, environment, version) (
    rate(business_checkout_duration_seconds_bucket[5m])
  )
)
~~~

The query aggregates buckets across instances sharing the same schema before computing the quantile. To inspect per instance, add `instance` to `by (...)`.

### Bucket Boundaries Must Be Compatible

If an old version has buckets `100 ms, 300 ms, 1 s` while a new version uses `200 ms, 500 ms, 2 s`, do not treat the two histograms as sharing the same schema. You may compare during a rollout if the backend retains shared compatible buckets, but accuracy and interpretation must be verified.

Changing buckets can break percentile dashboards or SLOs while multiple versions coexist. Roll out schema changes carefully, keep necessary shared buckets, or split queries by schema/version.

### Do Not Aggregate Pre-Computed Per-Instance Percentiles

Client-side percentiles computed individually on each instance generally cannot be summed or averaged to produce a service-wide percentile. For example, the average of A's p95 and B's p95 is not the p95 of all requests across A+B.

When a service-wide percentile is needed, prefer aggregatable histogram buckets with `histogram_quantile`. Compare per-instance percentiles only when the goal is specifically to spot outlier instances.

## 6. Compare Throughput, Latency, and Error Rate Together

A version with lower latency is not necessarily better if it handles fewer requests or returns more errors. When evaluating a release, inspect multiple signals:

| Metric | Question |
| --- | --- |
| Throughput | How many requests/operations per second does the version process? |
| p50/p95/p99 latency | How long do users wait, especially in the distribution tail? |
| Error rate | Did the error request ratio increase? |
| Saturation | Are CPU, memory, thread pools, or connection pools near limits? |
| Instance count | How many instances are running and how much traffic does each version receive? |

Example HTTP throughput by version:

~~~promql
sum by (service, environment, version) (
  rate(http_server_requests_seconds_count[5m])
)
~~~

Example 5xx response ratio:

~~~promql
sum by (service, environment, version) (
  rate(http_server_requests_seconds_count{status=~"5.."}[5m])
)
/
sum by (service, environment, version) (
  rate(http_server_requests_seconds_count[5m])
)
~~~

Metric names and the `status` tag here are common Prometheus naming examples from the HTTP server `Timer`; verify your application's actual exposition before using these queries. Handle zero denominators and missing series appropriately.

## 7. Comparing Across Environments

Production, staging, test, and development normally differ in load, resources, and configuration. Comparing raw metrics across them can lead to false conclusions.

Before comparing, note:

- Container CPU/memory requests and limits.
- Instance counts and autoscaling strategies.
- JDK, framework, Micrometer, and exporter versions.
- Databases, caches, connection pools, and dependency endpoints.
- Traffic volume, request mix, payload sizes, and concurrency.
- Sampling, scrape intervals, step/flush intervals, and retention.
- Feature flags or business configurations affecting processing time.

For example, staging having a p95 of 40 ms while production has a p95 of 180 ms does not prove production code is slower. Production may have larger payloads, more tenants, cross-region dependencies, or higher contention.

### Normalize by Workload

Whenever possible, compare equivalent request groups:

- Same route or operation.
- Same HTTP method and status/outcome.
- Same workload type or payload size.
- Same time window and geographic region.
- Same load level or throughput range.

Do not lump all requests into a single p95 if traffic composition differs significantly across environments. An environment with many cache-hit requests can show lower latency even when the cache-miss path is unchanged.

## 8. Multi-Version Rollouts and Compatibility Checks

During a rolling deployment, data from multiple versions coexists. Attach `version` to metrics from process startup so every sample is classified consistently.

Rollout procedure:

1. Confirm current and new versions emit the same metric names or have migration queries.
2. Compare common labels and metric units.
3. Compare histogram boundaries and tag dimensions.
4. Route a portion of traffic to the new version.
5. Compare throughput, latency, errors, and saturation by version.
6. Check instance counts and traffic share to avoid comparing overly small sample groups.
7. Increase traffic if signals meet release criteria.
8. After rollout, remove temporary compatibility queries once old-version data expires from retention.

Do not change the meaning of a metric name across versions. If a new metric measures a different concept, use a new name. If only the naming style changes while semantics stay identical, you can emit both during a transition period and normalize in dashboards/recording rules.

### Tag Schema Changes

Adding a new tag increases series counts and can cause legacy queries to miss data if they group or filter by a fixed schema. Renaming a tag key—for example from `env` to `environment`—creates two separate series groups.

When changing schemas:

- Prefer adding new labels in a compatible way before removing old labels.
- Do not change tag value formats mid-stream if dashboards depend on the values.
- Update recording rules, alerts, and dashboards.
- Monitor cardinality after rollout.
- Document the exact version where the new schema starts.

## 9. Temporality and Sampling Intervals Must Be Compatible

Not every backend represents counters and distributions the same way:

| Mechanism | Characteristics | When comparing |
| --- | --- | --- |
| Prometheus scrape | Periodic snapshot collection; counters are usually cumulative | Use `rate()`/`increase()` and matching scrape intervals |
| Micrometer step registry | Can export statistics per step window | Align step intervals and observation timing |
| OTLP cumulative temporality | Cumulative value since the series start time | Handle resets and resource identity |
| OTLP delta temporality | Value covering only the elapsed interval | Sum deltas over aligned windows; do not treat as cumulative |
| StatsD aggregation | Agent may aggregate data per flush interval | Align flush intervals and per-metric-type semantics |

Do not directly compare a delta sample with a cumulative counter. Exporters or collectors may convert temporality, so verify configuration and post-conversion semantics.

Scrape intervals, step intervals, and flush intervals also affect data granularity. If staging scrapes every 15 seconds while production scrapes every 60 seconds, short spikes will look different. Use aligned query windows and understand data resolution before drawing conclusions.

## 10. Gauges, Max Values, and Point-in-Time Data

A `Gauge` typically represents state at the moment it is read, such as active connections or queue depth. It does not have cumulative semantics like a `Counter`.

When comparing gauges:

- Same unit and same state source.
- Same timestamp or same sampling window.
- Same update-timing definition.
- Distinguish current, average, and max values within a window.

`Timer` max values may be tracked over a rolling window or implementation-specific registry decay. Do not assume `max` from two backends shares the same statistical window. When comparing tail latency, histograms usually provide clearer semantics.

If a `Gauge` has no sample at a given moment, that does not necessarily mean zero. The meter may not be registered yet, the instance may be unscrapeable, or the data may be stale.

## 11. Distinguishing Zero, Missing, and Stale Series

These three states have different meanings:

- Zero: the series exists and its recorded value is 0.
- Missing: no series appears in query results, possibly because the meter was not created, labels do not match, or no samples exist.
- Stale: the series previously existed, but the target or meter is no longer being collected; the backend may mark it stale per its own mechanism.

Do not intentionally replace missing with zero on dashboards without good reason. If a new version stops emitting a metric due to a rename, queries may return empty; displaying 0 hides the schema bug.

When querying by version, use inventory/deployment metrics to verify that the version actually has running instances. If instances exist without the metric, inspect instrumentation and the exporter.

## 12. PromQL for Multi-Dimensional Comparison

The following examples assume Prometheus exposition with illustrative names and labels. Always verify actual names at `/actuator/prometheus`.

### Throughput by Version, Ignoring Instance

~~~promql
sum by (service, environment, version) (
  rate(orders_created_total[5m])
)
~~~

### Throughput per Instance

~~~promql
sum by (service, environment, version, instance) (
  rate(orders_created_total[5m])
)
~~~

### p95 by Version from Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, environment, version) (
    rate(business_checkout_duration_seconds_bucket[5m])
  )
)
~~~

### Comparing Error Rate Across Environments

~~~promql
sum by (service, environment, version) (
  rate(http_server_requests_seconds_count{status=~"5.."}[5m])
)
/
sum by (service, environment, version) (
  rate(http_server_requests_seconds_count[5m])
)
~~~

### Number of Instances Emitting Data

~~~promql
count by (service, environment, version) (
  up{job="order-service"}
)
~~~

The `up` query depends on Prometheus scrape job configuration and labels. It tells you whether scrape targets are responding, not whether individual business meters are being created.

## 13. Avoiding Bad Comparisons from Label Aggregation

Aggregation must preserve dimensions being compared and drop dimensions that are not needed.

| Goal | Keep | Usually drop |
| --- | --- | --- |
| Whole service by version | `service`, `environment`, `version` | `instance` |
| Comparing instances within a version | `service`, `environment`, `version`, `instance` | Do not drop `instance` |
| Comparing regions | `service`, `environment`, `region` | `instance` when aggregating by region |
| Comparing routes | `service`, `environment`, `version`, `uri`/`route` | `instance` when viewing whole service |

Dropping `version` during aggregation mixes old- and new-version data. Keeping `instance` when you want service-wide p95 produces separate per-instance p95s instead of the p95 across all traffic.

For histograms, aggregate buckets before computing quantiles. For counters, compute rates before aggregating so resets are handled accurately per instance. Never average raw counters or average per-instance p95s to approximate a service-level value.

## 14. Controlling Cardinality of Identity Labels

Labels such as `service`, `environment`, `version`, and `region` typically have bounded value sets and are suitable for analysis. The `instance` label scales with autoscaling and reflects scraped targets; monitor series count and retention.

Avoid labels whose values change per request or record:

- user ID, customer ID, order ID.
- request ID, trace ID, span ID.
- raw URLs with path parameters.
- exception messages or dynamic SQL queries.
- timestamps, UUIDs, or a new build UUID per process.

The `version` label should represent an operationally meaningful release, not a random string that changes on every process restart. If using commit SHAs, consider retention and how many concurrent releases coexist.

Every additional label multiplies series count by its number of values. For example, 4 environments × 5 versions × 3 regions × 20 instances already create up to 1,200 combinations per metric/tag combination before counting other business tags.

## 15. Security When Comparing Across Environments

Metrics from production and non-production can contain metadata about service topology, versions, dependencies, load, and errors. Grant dashboard/query access strictly by role.

Principles:

- Do not put tokens, passwords, emails, or personal data into tags/labels.
- Do not expose `/actuator/prometheus` publicly if the endpoint contains internal information.
- Use authentication/network policies for scrape endpoints or collectors.
- Restrict access across environments if production data must be isolated.
- Do not send sensitive baggage or high-cardinality attributes into shared telemetry systems.
- Do not use metrics as a channel for transmitting detailed business data.

If sharing a Prometheus/collector instance across multiple environments, labels must clearly distinguish `environment` and access controls must be enforced at a supporting backend or gateway layer.

## 16. Testing the Metric Contract Before Release

When changing code, dependencies, or Micrometer versions, verify the metric contract at both the registry layer and the export layer:

1. Verify meter name and type.
2. Verify base unit.
3. Verify tag keys and representative values.
4. Verify `service`/`environment`/`version` common tags.
5. Verify histogram boundaries if percentiles/SLOs are used.
6. Verify exposition names after `NamingConvention`.
7. Verify no collisions occur after normalization.
8. Verify queries/recording rules can still read the new schema.

Example verifying common tags in the registry:

~~~java
Counter counter = registry.counter(
    "orders.created",
    "channel", "web"
);

assertThat(counter.getId().getTag("service"))
    .isEqualTo("order-service");
assertThat(counter.getId().getTag("environment"))
    .isEqualTo("staging");
assertThat(counter.getId().getTag("version"))
    .isEqualTo("2.9.0");
~~~

With Prometheus, verify exposition:

~~~java
String exposition = prometheusRegistry.scrape();

assertThat(exposition)
    .contains("orders_created_total")
    .contains("service=\"order-service\"")
    .contains("environment=\"staging\"")
    .contains("version=\"2.9.0\"");
~~~

Tests should use explicit fixture values and verify the actual registry/exporter in use. A `SimpleMeterRegistry` test does not verify Prometheus naming or bucket exposition.

## 17. Comparison Workflow When Releasing a New Version

When determining whether a new version changed service quality:

1. Select the same service, environment, and comparison window.
2. Confirm both versions have healthy instances receiving traffic.
3. Verify metric names, units, tags, and histogram schemas are compatible.
4. Compare throughput by version using `rate`/`increase`.
5. Compare p50/p95/p99 from compatible histograms.
6. Compare error rates and outcome distributions.
7. Check CPU, memory, thread pools, connection pools, and queue depth.
8. Normalize for route/workload mix and traffic volume.
9. Check for scrape gaps, counter resets, stale series, and sampling.
10. Draw conclusions only with sufficient samples and equivalent traffic groups.
11. Document schema changes if the new version alters semantics.

If the new version receives too little traffic or runs on only one instance, percentiles may be unstable. Inspect sample counts and traffic share before concluding.

## 18. Checklist

- [ ] Every metric has a defined name, type, unit, and semantics.
- [ ] Service identity is consistent across instances.
- [ ] Environment and version are attached from trusted configuration sources.
- [ ] Instance identity is managed consistently by scrape targets or resource attributes.
- [ ] No request IDs/user IDs/order IDs in metric labels.
- [ ] Counters are compared using `rate`/`increase`, accounting for resets.
- [ ] Histogram buckets are verified compatible before aggregating quantiles.
- [ ] Percentiles are computed from aggregated histograms, never averaged from instance percentiles.
- [ ] Temporality, scrape intervals, and step/flush intervals have been aligned.
- [ ] Workload mix and instance counts are considered when comparing environments/versions.
- [ ] Missing, zero, and stale series are distinguished.
- [ ] Dashboards, alerts, and recording rules are updated when schemas change.
- [ ] Endpoints and metrics data are protected per environment.
- [ ] Integration tests verify the metric contract and exposition.

Comparing metrics is meaningful when all data groups refer to the same quantity, same unit, and same label conventions. Keep service, instance, environment, and version identities clear; compare counters with rates, percentiles with compatible histograms, and always account for workload and sampling intervals. When metric schemas are managed like a contract across releases, dashboards can compare instances, versions, and environments without mixing data with different semantics.

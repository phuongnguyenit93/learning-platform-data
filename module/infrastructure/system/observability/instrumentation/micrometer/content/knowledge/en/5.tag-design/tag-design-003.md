# Distinguishing JVM Meter Count from Time Series Count at the Ingestion Backend

When adding Micrometer instrumentation to an application, the number of meters registered by the application inside the JVM does not necessarily equal the number of time series stored by the monitoring system. A `Counter` typically produces one series per name-and-tag combination on each instance; a `Timer` can be exported as multiple series such as count, total time, maximum value, and histogram buckets. The ingestion backend may also attach target labels such as `instance`, `job`, or `pod`, causing the same meter in source code to appear as multiple series across the cluster.

Distinguishing these two counts helps evaluate cardinality accurately, identify root causes of storage cost increases, and choose appropriate limiting measures. Counting meters in the JVM is useful for checking instrumentation inside a single process; counting series at the backend reveals the actual data volume the monitoring system processes.

## What is a meter in the JVM?

A meter is a Micrometer object used to record a quantity, such as completed orders, request processing duration, or current queue depth. A meter is registered in a `MeterRegistry` and has an identity (`Meter.Id`). This identity is primarily determined by the meter name and its set of tags.

For example, two registry accesses with the same name and tags share the same meter:

```java
Counter webOrders = registry.counter(
        "orders.created",
        "channel", "web");

Counter webOrdersAgain = registry.counter(
        "orders.created",
        "channel", "web");

Counter mobileOrders = registry.counter(
        "orders.created",
        "channel", "mobile");
```

`webOrders` and `webOrdersAgain` reference the same meter in that registry. `mobileOrders` has a different tag value, so it is a meter with a separate identity. If application code creates a new `Counter` per `orderId`, each order ID can create a separate meter and cause the meter count in the process to grow continuously.

You can inspect the meters managed by a registry using `getMeters()`:

```java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.MeterRegistry;

public void inspectRegistry(MeterRegistry registry) {
    System.out.println("Registered meters = " + registry.getMeters().size());

    for (Meter meter : registry.getMeters()) {
        Meter.Id id = meter.getId();
        System.out.println(
                id.getName() + " " + id.getType() + " " + id.getTags());
    }
}
```

This number is the meter count managed by the registry in the current process. It is useful for detecting code that creates meters from dynamic data, but it does not directly tell you how many series the backend will store. With `CompositeMeterRegistry`, be clear about whether you are inspecting the composite registry or a child registry; child registries may export data according to their own rules.

## What is a time series at the ingestion backend?

In a Prometheus-style backend, a time series is identified by the metric name and the complete label set of the sample. Two samples with the same metric name but differing by one label, such as `instance`, are two distinct series. Two samples with identical labels but different metric names are also two distinct series.

For example, a Micrometer counter named `orders.created` with tag `channel=web` may be exported by the Prometheus registry as a metric like `orders_created_total` with label `channel="web"`. If Prometheus scrapes two instances of the same service, it typically adds target labels such as `job` and `instance`:

```text
orders_created_total{channel="web", job="checkout", instance="10.0.0.11:8080"}
orders_created_total{channel="web", job="checkout", instance="10.0.0.12:8080"}
```

Two processes share the exact same meter definition in source code, yet the backend stores two series because the `instance` label differs. With six instances, the same application meter and tag combination typically produces six corresponding counter series in Prometheus.

The actual metric format depends on the registry and backend. Meter names may be normalized, suffixed with units or measurement types, and certain meter types expand into multiple metrics on export.

## Why can one meter generate multiple series?

The expansion factor depends on the meter type, distribution configuration, and registry format. With Prometheus, common cases include:

| Micrometer meter | Data typically exported | Series potentially generated per tag combination and per target |
|---|---|---|
| `Counter` | Total event count | Usually one counter series |
| `Gauge` | Current value | Usually one gauge series |
| `Timer` | Count, total duration, optionally max | Usually multiple metric series such as `_count`, `_sum`, `_max` |
| `DistributionSummary` | Count, total amount, optionally max | Usually multiple metric series such as `_count`, `_sum`, `_max` |
| `Timer` or `DistributionSummary` with histogram enabled | Buckets, count, and sum; optionally max | One series per bucket plus accompanying summary series |
| Meter exporting client-side percentiles | Percentiles computed in-process | Potentially one series per exported percentile |

The counts in this table are illustrative, not fixed guarantees across every backend. A registry may rename or omit certain measurements; a backend may represent histograms with different structures. Inspect the actual exposition or ingested data of the registry you are using.

### Timers and histograms increase series count

A basic `Timer` already holds at least two key statistics: execution count and total duration. With Prometheus, these typically export as metrics with `_count` and `_sum` suffixes; some configurations also include `_max`.

When `publishPercentileHistogram()` is enabled, Micrometer exports additional buckets so the backend can aggregate distributions across multiple instances. Each bucket boundary produces a series with a distinct `le` label; the infinity bucket `+Inf` is also represented. Consequently, a single timer can generate dozens of series for one tag combination on a single target, even though inside the JVM it remains a single `Timer` meter.

For example, a histogram with 12 finite buckets and the `+Inf` bucket can produce 13 bucket series, plus `_count`, `_sum`, and potentially `_max`. The actual bucket configuration, additional SLO thresholds, and registry determine the final count.

```java
Timer requestTimer = Timer.builder("http.server.request")
        .publishPercentileHistogram()
        .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(300),
                Duration.ofSeconds(1))
        .register(registry);
```

SLO thresholds add boundary buckets aligned with operational targets. Every new bucket can increase the exported series count. Therefore, only enable histograms on metrics that genuinely require backend distribution or percentile analysis.

### Client-side percentiles also carry their own cost

Micrometer can compute percentiles in-process and export values such as p50, p95, or p99. In Prometheus format, these are typically represented with a `quantile` label. Each configured percentile can create an additional series per tag combination and target.

Client-side percentiles are computed independently in each JVM. The backend cannot sum or average per-instance p95 values to produce a service-wide p95. If the goal is cross-instance aggregatable percentiles, histogram buckets are usually the better choice. Avoid enabling multiple distribution modes simultaneously if dashboards and alerts do not use them.

## Cardinality depends on tag combinations

Cardinality is the number of distinct identity combinations the observability system must manage. For a meter name, each recorded tag-value combination is a distinct meter identity in the registry. When exported to the backend, each identity can generate one or more series depending on the meter type.

Suppose `http.server.requests` has three tags:

- `method`: 4 values (`GET`, `POST`, `PUT`, `DELETE`).
- `status`: 5 groups (`2xx`, `3xx`, `4xx`, `5xx`, `other`).
- `uri`: 20 route templates.

The maximum combinations by Cartesian product is:

\[
4 \times 5 \times 20 = 400
\]

This is the upper bound if all combinations occur. Actual combinations may be lower if certain methods are unused for certain routes or statuses. If the service runs 8 instances, the backend scrapes each instance, and each combination is emitted by every instance, the corresponding number of series groups can reach:

\[
400 \times 8 = 3.200
\]

If each of those combinations is a histogram-enabled `Timer` emitting roughly 16 series, the total scale can be approximately:

\[
3.200 \times 16 = 51.200\text{ series}
\]

This calculation is for estimating scale. The actual count depends on buckets, target tags, filters, registry, export behavior, and how the backend represents histograms. Target labels like `instance` do not necessarily create extra meters inside the JVM, but they distinguish series at the backend.

### A single dynamic tag can cause cardinality to spiral out of control

Values like `userId`, `orderId`, `sessionId`, email, IP address, or URLs containing IDs typically have huge cardinality. Attaching `userId` to a request counter allows each user to create a new tag combination. When a JVM serves requests from a very large user base, a simple meter can turn into millions of meters in that process and many millions of series in the backend.

For HTTP, do not attach full URLs containing resource IDs as the `uri` tag. Use route templates:

| Value to avoid | Normalized value |
|---|---|
| `/orders/10001` | `/orders/{orderId}` |
| `/orders/10002` | `/orders/{orderId}` |
| `/customers/abc-123/profile` | `/customers/{customerId}/profile` |

Similarly, replace free-form exception messages with finite error categories such as `validation`, `timeout`, `dependency`, or `unknown`. If you need to analyze individual requests or individual users, use logs or traces with appropriate sampling and data controls; metrics should retain dimensions with small, stable value sets.

## Factors that make meter count and series count differ

Tags created by business code are not the only thing affecting cardinality. Also consider transformation layers along the export path:

1. **Common tags:** shared tags like `application`, `region`, or `environment` are applied across many meters. They help filter and group data, but if values vary across processes or environments, the backend gets additional label combinations.
2. **MeterFilter:** filters can deny meters, rename them, modify tags, or limit tag counts. Filters alter the registered meter set or exported identities; configure them before meters are created.
3. **Meter type and distribution config:** histograms, SLO buckets, and percentiles can expand a single meter into many series.
4. **Instance count:** the same meter exported from multiple JVMs creates separate series when the backend distinguishes targets by `instance`, `pod`, or similar labels.
5. **Exporter and backend:** registries have their own naming and unit conversion rules; backends may add target labels, relabel, or drop certain series before storage.
6. **Data lifecycle:** the JVM registry reflects currently registered meters; the backend may still retain old series for its retention period after a meter or instance stops emitting data.

Thus, you cannot deduce the exact stored series count solely from `registry.getMeters().size()`. That number is an application-layer signal that must be paired with exporter and backend statistics.

## Controlling cardinality at the application

### Choose tags with finite value sets

Before adding a tag, identify the values that can appear and why that analytical dimension is needed. `method`, status class, region name, or route template generally have finite value sets. User IDs, order IDs, request IDs, or free-form values are generally unsuitable as metric tags.

### Normalize routes and outcomes

Normalize paths to route templates instead of actual request paths. Normalize error states into operationally meaningful groups. Normalization must happen before registering the meter so equivalent requests share the same identity.

### Use MeterFilter to set limits

Micrometer lets you configure filters to deny meters when a tag's value count exceeds a limit. The following example caps `uri` values at 100 for `http.server.requests`:

```java
registry.config().meterFilter(
        MeterFilter.maximumAllowableTags(
                "http.server.requests",
                "uri",
                100,
                MeterFilter.deny()));
```

Register filters during registry configuration, before business meters are created. Filters are a secondary safeguard; proper tag design from the start remains the primary measure. When a filter denies a meter, the corresponding metric may not appear, so monitor logs and test threshold-hitting behavior.

You can use `MeterFilter.maximumAllowableMetrics(...)` to set a cap on total accepted meters in the registry. This cap protects the process against excessive meter creation, but it does not replace calculating per-metric-family cardinality at the backend.

### Enable histograms selectively by need

Histograms are useful when you need aggregatable percentiles or want to count observations crossing SLO thresholds. Identify in advance which buckets dashboards and alerts require, then enable histograms on only the necessary meters. A histogram with many buckets multiplies by tag combinations and instance count, so applying wide bucket configs to every meter can significantly inflate time series volume.

## Where to measure both layers?

To investigate cardinality, collect numbers from both the registry and the backend:

| Question | Where to check | Meaning |
|---|---|---|
| How many meters is a JVM managing? | `registry.getMeters().size()` | Number of meters registered in the inspected registry |
| Which meter is creating many identities? | Iterate `Meter.Id` and aggregate by name/tag | Find meters with dynamic tags or large combination counts |
| Which metrics is a meter exported as? | Scrape endpoint or exporter exposition | Identify suffixes, buckets, quantiles, and units |
| How many series is the backend storing for a metric? | Backend cardinality stats or queries | Series scale after target labels and ingest rules are applied |
| Are series growing by instance or by tag? | Group by `instance`, `pod`, `uri`, `status`, or relevant labels | Isolate the dimension driving combination growth |

With Prometheus, you can count active series in the vector for a metric group using PromQL:

```promql
count({__name__=~"http_server_requests_seconds_.*"})
```

To inspect series count by metric name:

```promql
count by (__name__) ({__name__=~"http_server_requests_seconds_.*"})
```

These queries count selected series within the data currently present at query time. They do not necessarily equal total series ever stored across the entire retention window. Metric names must match the actual format exported by the Prometheus registry.

## Example of investigating a discrepancy

Suppose a checkout application reports `registry.getMeters().size()` as 120 per JVM. The backend shows roughly 7,000 series starting with `http_server_requests`. You should not conclude there are 7,000 meters in each process.

Check in sequence:

1. Iterate `Meter.Id` entries in the registry to find request meters and current `method`, `status`, and `uri` combinations.
2. Inspect the Prometheus registry exposition to see whether the timer has `_count`, `_sum`, `_max`, and how many `_bucket` series.
3. Group series in Prometheus by `instance` to see how many targets are being scraped.
4. Group further by `uri` and `status` to find high-cardinality tag values.
5. Cross-check against histogram configuration, common tags, and filters in the application.

For example, if each JVM has 120 meters across 8 instances emitting data, a timer with 15 buckets and summary series can generate hundreds of series in the backend. This discrepancy is a natural consequence of export expansion and backend ingestion; it does not necessarily indicate a meter leak in the registry.

Conversely, if `registry.getMeters().size()` grows steadily over time within a single JVM, look for code registering meters with dynamic tag values. If the JVM meter count is stable while backend series grow, examine instance count, buckets, percentiles, scrape labels, and retention.

## Confusions to avoid

- **One meter does not mean one series:** timers and histograms can produce multiple metric series for a single meter identity.
- **One meter name does not mean one meter:** each distinct tag combination creates a separate identity.
- **Meter count in one JVM is not cluster-wide meter count:** each instance has its own registry and lifecycle.
- **Target labels are not necessarily Micrometer tags:** Prometheus can add `instance`, `job`, or `pod` during scraping.
- **Current series count is not all historical series:** the backend keeps data per retention policy and may still hold series that stopped updating.
- **Capping meter count does not guarantee capped series count:** a single histogram timer can emit many series while occupying only one meter ID.

## Design and operations checklist

- [ ] Distinguished registered meter count per JVM from backend-stored series count.
- [ ] Each meter's tags have finite value sets and clear analytical purposes.
- [ ] Routes, statuses, and error types are normalized before recording.
- [ ] IDs, emails, tokens, IP addresses, or URLs with identifying data are not used as tags.
- [ ] Histograms and percentiles are enabled only for metrics with specific operational needs.
- [ ] Common tags and target labels are included in cluster-wide cardinality estimates.
- [ ] `MeterFilter` is configured before meters are created and tested at threshold limits.
- [ ] Exporter exposition and backend series statistics have been verified.
- [ ] Trends of JVM meter count and backend series count are monitored over time.

Tag design determines how many meter identities the application creates; meter type and exporter determine how many series are represented; instance count and target labels determine cluster-wide data scale. Tracking all three layers pinpoints the true source of cardinality and keeps observability costs within operational limits.
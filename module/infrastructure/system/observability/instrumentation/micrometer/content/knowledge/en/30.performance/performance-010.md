# Setting CPU, Memory, and Series Budgets per Metric Group

Instrumentation has a cost. Every `Counter` or `Timer` recording executes work inside the application; every meter requires objects and state in memory; every tag combination can create one or more time series in the backend. Histograms multiply series by bucket count, and scrape intervals determine how frequently data is collected.

Therefore, do not enable every meter, tag, and histogram upfront and wait until load increases to address costs. Set budgets per metric group, define limits for both the application and the backend, and re-measure under a representative workload.

A sound budget separates at least four resource dimensions:

- **Instrumentation CPU:** CPU time spent creating, looking up, and updating meters.
- **Application memory:** meter objects, tag identities, histograms, and distribution buffers.
- **Active time series:** number of series currently retained in the metrics backend.
- **Ingestion and churn:** scraped samples, storage volume, and the rate at which series appear and disappear.

These cost dimensions are related yet non-interchangeable. Lowering scrape frequency reduces samples per second, yet does not reduce meter count or active series. Reducing trace sampling does not cut `Counter`/`Timer` costs. Capping meter count in the registry does not strictly bound series count if one meter emits many buckets.

## 1. Budgets Must Map to Metric Groups

Start by dividing instrumentation into groups with distinct purposes and criticality levels.

| Group | Examples | Priority | Typical Appropriate Policy |
|---|---|---|---|
| Core platform | JVM memory, GC, process, request count | Always required for operations | Few tags, avoid broad histograms |
| Critical requests & dependencies | HTTP server, HTTP client, database calls | High | `Timer`s; histograms on flows needing percentiles/SLOs |
| Core business | Payments, orders, checkout | High | `Counter`/`Timer` with finite dimensions |
| Resources & backlogs | Queue depth, executors, connection pools | High when corresponding components exist | Controlled `Gauge`s and binders |
| Deep diagnostics | Rare operation details, extra histograms | On demand | Selectively enabled with expiration and owner |
| Temporary troubleshooting | Experimental meters or new tags | Temporary | Track cost, plan removal |

Not every service needs every group. A service without a cache needs no budget for cache binders; an API without long-running workflows may not need `LongTaskTimer`.

For each group, document:

- The operational question the metric group answers.
- Meter names and meter types.
- Tag keys and expected maximum value counts.
- Whether histograms or percentiles are enabled.
- Dashboard/alert owner.
- CPU, heap, active series, and ingestion budgets.
- Criteria for disabling or reviewing the instrumentation.

## 2. Distinguish JVM Costs from Metrics Backend Costs

Micrometer runs inside the application, while Prometheus or another metrics system may run on separate infrastructure. Measure both sides.

| Cost Type | Where It Occurs | Influencing Factors |
|---|---|---|
| Meter recording CPU | Application JVM | Recording rate, meter lookups, tags, histogram updates, contention |
| Meter heap | Application JVM | Meter count, tag combinations, distribution statistics, buffers |
| Scrape/export CPU | Application and collector | Series count, exposition size, scrape interval, serialization |
| Active series | Metrics backend | Metric families, label combinations, histogram buckets, instance count |
| Ingestion | Metrics backend | Active series divided by scrape interval |
| Storage | Metrics backend | Sample count, retention, compression, and churn |
| Network | App/collector/backend | Scrape or push payloads, frequency, and series count |

A `MeterRegistry` might hold only a few thousand meters while each `Timer` histogram exports many series. Conversely, a metric family with few buckets yet many tag combinations still generates huge series counts.

Also distinguish meter count from time-series count. Meter count is the number of meter identities inside the registry; time-series count is the number of series seen by the backend after tags, naming conventions, and export rules are applied.

## 3. Setting an Instrumentation CPU Budget

CPU overhead arises when the application registers meters, looks up meters by identity, and updates values. A simple `Counter` increment is lightweight, yet total cost grows with recording frequency, tag combinations, histograms, and concurrent writers.

Common cost drivers:

- Continuously creating new meters instead of registering once and reusing references.
- Using dynamic tags that force the registry to allocate new meter identities.
- Recording many `Timer` or `DistributionSummary` instances within a hot request.
- Enabling histograms across every route or every tag combination.
- Using custom handlers or filters performing heavy work on every `Observation`.
- Scrape endpoints exposing too many series, driving up serialization and CPU.

No single fixed CPU figure applies to all `Counter`s or `Timer`s. Results depend on JDK, CPU, registry, Micrometer version, workload, concurrency, and tag usage. Establish budgets via benchmarks on the real application.

### Measuring Incremental Cost

A comparison workflow:

1. Run a representative workload with minimal instrumentation as a baseline.
2. Enable the core platform group and re-measure.
3. Enable request `Timer`s and re-measure.
4. Enable histograms on critical paths and re-measure.
5. Enable each business or binder group incrementally and re-measure.
6. Compare throughput, CPU, allocation rate, p50/p95 latency, and heap after warm-up.

Hold request rate, payloads, concurrency, data, and run duration consistent. Run long enough for JVM warm-up and repeat multiple trials. Never conclude from a single short run.

JMH suits measuring micro-operation overhead like `Counter.increment()` or `Timer.record()`. Load tests or end-to-end benchmarks reveal actual impact on request latency and throughput when the registry, exporters, scrapes, and concurrency interact together.

### Computing CPU Cost per Operation

You can estimate incremental cost:

```text
CPU seconds per operation
    = delta CPU cores / operations per second
```

Illustrative example: workload holds steady at 20,000 operations/second. After enabling an instrumentation group, CPU rises from 0.80 cores to 0.82 cores. The delta is 0.02 cores:

```text
0.02 CPU-seconds/second / 20,000 operations/second
= 0.000001 CPU-seconds/operation
= 1 microsecond CPU/operation
```

This is solely a conversion for comparing two equivalent runs. Check measurement noise, background work, and workload stability before attributing the entire increase to instrumentation.

## 4. Setting an Application Memory Budget

Each meter stores identity, name, type, tags, and measurement state. Meters with histograms or percentiles require additional distribution storage structures. As tag cardinality grows, meter identities grow alongside it.

Factors driving heap growth:

- Many distinct meter names created dynamically.
- Many tag combinations under the same meter name.
- Histograms or percentiles enabled across too many meters.
- Overly large distribution buffers.
- Obsolete meters no longer updated yet retained in the registry.
- Registries or custom instrumentation recreated repeatedly per request or context.

Do not take a fixed bytes-per-meter number from online examples to budget heap. Concrete layouts vary by meter type, registry, JDK, and configuration. Measure heap after warm-up as meter and tag combination counts scale under workload.

### Measuring Heap Delta

Compare:

- Heap after application startup, prior to traffic.
- Heap after warm-up with basic instrumentation.
- Heap after populating expected meters and tag combinations.
- Heap when enabling histograms on percentile-critical groups.
- Heap as traffic rises while meter identity counts stay constant.

Use heap histograms, Java Flight Recorder, or a profiler to inspect how much memory Micrometer objects and related structures occupy. Monitor heap used, allocation rate, and garbage collection; committed heap alone does not reveal live metrics object volume.

If heap grows steadily with request count, check whether tag values or meter names vary per request. A properly designed registry reaches a stable meter count once the finite set of tag values has appeared.

## 5. Calculating Tag Combinations Before Creating Meters

Every combination of tag values forms a distinct meter identity. When a meter has multiple tags, potential combinations multiply across the value counts of each tag.

Estimation formula:

```text
C = V1 * V2 * ... * Vn
```

Where:

- `C` is the maximum number of tag combinations.
- `Vi` is the expected number of values for tag `i`.
- `n` is the number of tag keys.

For example, an HTTP `Timer` with:

- 20 route templates.
- 4 HTTP methods.
- 5 status groups.
- 3 outcomes.

Maximum combinations per instance:

```text
20 * 4 * 5 * 3 = 1,200
```

Across 6 instances, the backend may observe roughly:

```text
1,200 * 6 = 7,200
```

label sets. This is a theoretical bound given assumed values; actual combinations may be lower if not every pairing occurs.

Not every tag needs to exist. For example, `outcome` can often be inferred from status group; retain both only if dashboards require separate slicing and the added cost is accepted.

## 6. How Do Histograms Multiply Series Counts?

A `Counter` or `Gauge` typically emits one series per label set. Classic Prometheus histograms emit buckets alongside `_sum` and `_count`.

With \(B\) bucket boundaries where \(B\) already includes the `+Inf` bucket, the baseline series count per label set is approximately:

```text
S_histogram = B + 2
```

The two extra series are `_sum` and `_count`. Specific registries or settings may export additional series; verify the actual exposition.

Continuing the example above, if the histogram has 10 boundaries including `+Inf`:

```text
7,200 * (10 + 2) = 86,400
```

A single HTTP `Timer` can generate roughly 86,400 active series in this example, rather than 7,200 series if emitting a single value per label set. That figure excludes other meters and auxiliary registry series.

This is why buckets must be calculated alongside tag combinations before enabling histograms. A 10-bucket histogram on a low-cardinality meter can be reasonable; the same setup on a meter carrying a `tenant` tag or dynamic URLs can turn into massive overhead.

## 7. Dynamic Tags Can Blow Up Budgets

Suppose you add a `tenant` tag with 1,000 values to the previous example:

```text
7,200 * 1,000 = 7,200,000
```

label sets. At 12 series per histogram label set:

```text
7,200,000 * 12 = 86,400,000
```

That estimates 86.4 million series for one histogram group if all combinations materialize. A single high-cardinality tag multiplies budgets exponentially when combined with other dimensions.

Never use the following as metric tags unless backed by a controlled finite set:

- Request IDs, trace IDs, order IDs, customer IDs.
- Full URLs containing path variables.
- Emails, phone numbers, or personal identifiers.
- Exception messages or dynamic SQL.
- File names, object names, or arbitrary request strings.

Use route templates instead of dynamic URLs, group exceptions into error categories, and use logs/traces to investigate individual IDs. If tenant analysis is needed, consider a finite set of tenant tiers or a dedicated analytics system instead of creating series per tenant.

## 8. Setting Active Series Budgets per Service

An active series budget caps the number of metric series a service is permitted to produce in the backend. The budget must account for:

- JVM and process metrics.
- HTTP server/client metrics.
- Database, cache, executor, and messaging metrics.
- Business metrics.
- Histogram buckets and auxiliary series.
- Common tags, instance labels, and replica counts.

Budgets can be structured at three levels:

1. **Service-wide:** maximum total active series.
2. **Metric group:** requests, JVM, database, business, diagnostics.
3. **Meter family:** specific tag combination and histogram limits for key meters.

Do not allocate budgets solely by meter count. A single histogram meter can emit more series than dozens of simple `Counter`s.

Illustrative budget example for a service:

| Group | Hypothetical Active Series Budget | Notes |
|---|---:|---|
| JVM/process | 1,000 | Built-in metrics and pool tags |
| HTTP requests | 8,000 | Histograms only on critical routes |
| Database/cache/executor | 2,000 | Scaled to actual pools and resources |
| Business metrics | 2,000 | Tagged by channel, provider, outcome |
| Diagnostics | 1,000 | Enabled only when needed |
| Reserve | 2,000 | Headroom for controlled changes |
| **Total** | **16,000** | Example budget, not a universal default |

These numbers merely illustrate budget allocation. Real budgets must reflect the capacity of your Prometheus/metrics backend, service count, replica count, retention, scrape interval, and infrastructure cost.

If a group exceeds its budget, first identify the tag or histogram driving growth. Do not rush to raise the service-wide limit, as that can mask uncontrolled cardinality.

## 9. Distinguishing Active Series, Samples, and Series Churn

These three quantities answer different questions:

- **Active series:** how many label sets exist concurrently at a point in time?
- **Samples ingested:** how many data points does the backend receive per unit of time?
- **Series churn:** how many new series appear or old ones vanish within a time interval?

Given scrape interval \(T\) seconds and \(S\) active series, the approximate ingestion rate is:

```text
R_samples = S / T
```

For example, 86,400 active series scraped every 15 seconds:

```text
86,400 / 15 = 5,760
```

The backend ingests roughly 5,760 samples/second from that metrics group, assuming every series is present in every scrape.

Increasing the scrape interval from 15 seconds to 30 seconds roughly halves the sample rate under equivalent conditions, yet active series remain 86,400. Dashboards lose resolution and alerts may detect changes more slowly.

Series churn rises when tag values change continuously—such as URLs with IDs, request IDs, or file names. Even if active series at a single instant are moderate, daily distinct series can be huge, driving up index, compaction, and storage costs. Budgets must therefore track both active series and churn.

## 10. Calculating Ingestion and Retention

Theoretical samples per day:

```text
N_samples_per_day = S * (86,400 / T)
```

With 10,000 active series and a 15-second scrape interval:

```text
10,000 * 5,760 = 57,600,000
```

That is roughly 57.6 million samples per day before accounting for intermittent series or other operational factors.

Storage size cannot be derived accurately from sample count alone. It depends on encoding, compression, label indexes, churn, retention, and backend implementation. Obtain actual bytes/sample figures from your metrics backend or platform capacity reports.

Do not widen scrape intervals to treat cardinality issues. If there are too many active series, reduce meter identities, tag combinations, or histogram buckets. Scrape intervals primarily govern sampling frequency and observability resolution.

## 11. Allocating Histograms by Operational Value

Histograms are valuable when you need percentiles aggregable across instances or SLO compliance ratios at bucket boundaries. However, every bucket increases series counts and update costs.

Prioritize histograms for:

- Critical HTTP endpoints with latency SLOs.
- Payment/provider calls directly impacting transactions.
- Business workflows where p95/p99 guides decisions.
- Operations with enough volume for stable percentiles.

Consider keeping histograms disabled for:

- Meters used solely for total counts.
- Rare operations with no percentile requirements.
- Metrics with large tag cardinalities.
- Every dynamic route or tag combination lacking a specific operational question.

Pick buckets around SLO thresholds and key distribution regions. Overly coarse buckets degrade percentile accuracy; too many buckets inflate series. SLO boundaries can add critical thresholds, yet also increase exported bucket counts.

### Client-Side Percentiles vs. Histograms

| Measurement Approach | Pros | Cost / Limitations |
|---|---|---|
| `publishPercentiles(...)` | Publishes quantiles computed per instance | Cannot aggregate local quantiles into service-wide quantiles; requires calculation buffers |
| `publishPercentileHistogram()` | Backend can aggregate buckets across instances | Multiplies series across buckets and tag combinations |
| SLO buckets | Exact buckets for business thresholds | Each extra boundary adds series |

Do not enable both approaches without a clear need. Choose based on dashboard questions and backend capabilities.

## 12. Enforcing Cardinality Caps with MeterFilter

You can use `MeterFilter` to enforce limits at the registry level. Spring configuration example:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricsBudgetConfiguration {

    @Bean
    MeterFilter limitTotalMeters() {
        return MeterFilter.maximumAllowableMetrics(10_000);
    }

    @Bean
    MeterFilter limitHttpUriValues() {
        return MeterFilter.maximumAllowableTags(
            "http.server.requests",
            "uri",
            100,
            MeterFilter.deny()
        );
    }
}
```

This example caps total meters and caps `uri` tag values on the HTTP request meter. Once exceeded, new meters may be rejected per the configured filter. This protects the registry yet can drop data for new meters; monitor logs and inspect the backend to see whether caps have triggered.

These caps do not replace tag design. If every URL contains an ID, the filter only blocks after hitting the cap; data is still lost and the cardinality root cause remains unfixed. Normalize routes before attaching tags.

Filters apply at the registry. If an application uses multiple registries, confirm filter configuration applies to every target registry. Also verify canonical meter names before writing filters; exported names may differ from Micrometer names.

## 13. Normalizing Tags Directly at Instrumentation

The best practice is mapping inputs into a finite set before calling `tag()`.

```java
enum Channel {
    WEB,
    MOBILE,
    STORE,
    OTHER
}

static Channel normalizeChannel(String raw) {
    if (raw == null) {
        return Channel.OTHER;
    }

    switch (raw.toLowerCase(java.util.Locale.ROOT)) {
        case "web":
            return Channel.WEB;
        case "mobile":
            return Channel.MOBILE;
        case "store":
            return Channel.STORE;
        default:
            return Channel.OTHER;
    }
}
```

Then pass only the normalized enum value:

```java
registry.counter(
    "business.orders.paid",
    "channel",
    normalizeChannel(request.channel()).name().toLowerCase()
).increment();
```

This ensures unexpected values collapse into `other`, rather than creating a new meter per raw string. Use an `other` bucket only when grouping remains meaningful; when raw values must be investigated, record them in controlled logs.

## 14. Budgeting by Instrumentation Tier

A practical approach is defining instrumentation tiers:

| Tier | Goal | Example Configuration | Enablement Condition |
|---|---|---|---|
| Tier 0 — Core | Always track health and throughput | Basic `Counter`, `Gauge`, `Timer`, minimal tags | Default |
| Tier 1 — SLO | Track latency and threshold compliance | Histogram/SLO buckets for critical meters | When SLOs/dashboards need percentiles |
| Tier 2 — Diagnostic | Investigate a specific operation group | Extra meters or bounded dimensions | Requires owner, expiration, and budget |
| Tier 3 — Temporary | Short-term incident analysis | Experimental instrumentation | Controlled enablement, removed post-investigation |

Do not apply arbitrary sampling to business `Counter`s when exact counts are required. To reduce metrics cost, thoughtfully reduce meter/tag/bucket counts or scrape frequency. Trace sampling is a separate mechanism and does not substitute for metrics budgets.

Each tier needs promotion/demotion criteria. For example, a `Timer` in Tier 2 can be promoted to Tier 1 if it becomes a critical dependency with an SLO.

## 15. Budget Thresholds Are Examples and Must Be Measured and Tuned

No single number fits every system. You can start with an internal target table like the one below and replace numbers with measured data:

| Resource | Example Starting Threshold | How to Verify |
|---|---|---|
| Instrumentation CPU overhead | Under 1% CPU at target workload | Compare baseline vs. instrumented load tests |
| Incremental heap | Under 50 MiB after warm-up | Heap histogram / JFR |
| Active series per service | Under 20,000 | Prometheus active series by service |
| Series churn | Track new series/minute; set platform limits | TSDB / cardinality reports |
| Samples per second | Within backend ingestion quota | Scrape / ingestion metrics |
| Scrape payload | Below scraper timeout and response size limits | Exposition size and scrape duration |

The numbers above illustrate how to express a budget, not universal recommendations or Micrometer limits. Services with many replicas or endpoints may require different limits. Budgets should be agreed upon with platform operations teams and validated via benchmarks.

Define both warning thresholds and hard limits:

- **Warning:** approaching budget, requiring owner review.
- **Limit:** configured cap protecting the registry/backend.
- **Review:** periodic audits of unused meters or low-value tags.

Do not set hard caps so low that critical meters are silently dropped. Alert whenever filter caps trigger and document which metrics could be affected.

## 16. Budget Benchmarking Workflow

A repeatable evaluation workflow after every instrumentation change:

1. **Select workload:** production-like request mix, concurrency, payloads, and throughput.
2. **Measure baseline:** CPU, heap, allocation rate, latency, and throughput before enabling the group under evaluation.
3. **Enable Tier 0:** re-measure and record deltas.
4. **Enable one group at a time:** HTTP `Timer`, business metrics, datasource, histograms; never all at once.
5. **Scale cardinality intentionally:** test production-expected route/tag combinations.
6. **Measure scrapes:** scrape duration, payload bytes, samples/s, and scrape errors.
7. **Measure backend:** active series, churn, ingestion, and storage.
8. **Compare against budget:** pinpoint which group consumes the bulk of resources.
9. **Optimize:** drop redundant tags, normalize values, trim buckets, or disable low-value histograms.
10. **Repeat:** re-verify latency and dashboard accuracy after optimizations.

Use identical JDK, Micrometer, registry, and configuration versions when comparing. When upgrading dependencies, re-benchmark because implementations and costs may change.

## 17. Inspecting Cost and Cardinality at Runtime

On the application side, inspect meter counts to audit registry inventory:

```java
import io.micrometer.core.instrument.MeterRegistry;
import java.util.Map;
import java.util.stream.Collectors;

void inspect(MeterRegistry registry) {
    long meterCount = registry.getMeters().size();

    Map<String, Long> metersByName = registry.getMeters().stream()
        .collect(Collectors.groupingBy(
            meter -> meter.getId().getName(),
            Collectors.counting()
        ));
}
```

This snippet reports total meter identities in the registry and identity counts by name. It does not directly report Prometheus series count because a single histogram meter can export many series.

On the Prometheus side, count series per service if a `service` label is exported:

```promql
count({
  service="order-service"
})
```

This query counts existing series matching the selector at query time; exact labels and selectors depend on relabeling and configuration. You can use Prometheus cardinality/status APIs or TSDB status to investigate series and churn in finer detail.

Inspect the `/actuator/prometheus` endpoint to see actual exported names and labels. Never rely solely on registry meter counts to assume the backend holds the same number of series.

## 18. Common Budgeting Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Capping only meter count | Histograms still emit many series per meter | Count buckets and tag combinations |
| Using dynamic URLs as tags | Series grow per request or entity ID | Use route templates |
| Lowering scrape interval to fix cardinality | Active series stay unchanged while resolution drops | Reduce tag combinations or buckets |
| Enabling histograms on every `Timer` | Inflates series, heap, and scrape payloads | Enable only for meters needing percentiles/SLOs |
| Sharing one budget across the whole module | Essential groups get crowded out by diagnostics | Allocate per group and priority |
| Assuming fixed bytes/meter | Differs by registry and configuration | Measure actual heap after warm-up |
| Measuring CPU only locally | Misses production contention and scrape/export overhead | Benchmark with realistic concurrency and real registries |
| Ignoring series churn | Active series look steady while storage/indexes grow | Track new series and label churn |
| Filters denying meters silently | Dashboards lose data without clear alerts | Monitor filter caps and log rejected meters |
| Never reviewing old meters | Budget gets consumed by obsolete instrumentation | Run periodic inventory and reviews |

## 19. Pre-Release Instrumentation Checklist

- [ ] Every metric group has a clear purpose, owner, and dashboard/alert.
- [ ] CPU, heap, active series, ingestion, and churn budgets are separated.
- [ ] Tag combinations are calculated as the product of each key's cardinality.
- [ ] Histogram bucket counts and auxiliary series are factored in.
- [ ] Multiplied appropriately by instance/replica counts and common labels.
- [ ] No IDs, dynamic URLs, or personal data are placed into metric tags.
- [ ] Histograms are enabled only for meters needing percentiles or SLOs.
- [ ] Scrape interval is chosen to balance resolution and ingestion budget.
- [ ] `MeterFilter`s enforce protective limits without replacing tag normalization.
- [ ] Benchmarked CPU, heap, allocations, and request latency.
- [ ] Verified scrape duration, payloads, active series, and churn.
- [ ] Confirmed filter caps do not reject essential meters.
- [ ] A review and teardown process exists for temporary instrumentation.
- [ ] Documented budgets and measured baselines for post-upgrade comparisons.

Instrumentation budgets must reflect costs across both the JVM and the metrics backend. Compute meter identities from tag combinations, multiply by histogram buckets, instance counts, and scrape frequencies to estimate series and ingestion. Then benchmark CPU and heap under representative workloads, monitor active series and churn at the backend, and allocate caps per metric group. This keeps vital metrics reliably available while more expensive measurements are enabled only when answering specific operational questions.

## References

- [Micrometer Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html) — meter limits, tag value limits, and registry configuration.
- [Micrometer Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html) — histogram/percentile costs and configuration.
- [Micrometer Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — `Timer` semantics and distribution statistics.
- [Prometheus Instrumentation Practices](https://prometheus.io/docs/practices/instrumentation/) — cardinality and metric design.
- [Prometheus Storage](https://prometheus.io/docs/prometheus/latest/storage/) — ingestion, retention, and storage engine.

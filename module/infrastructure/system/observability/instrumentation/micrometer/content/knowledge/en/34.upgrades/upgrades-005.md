# Maintaining Dashboard and Alert Compatibility When Changing Measurements

Metrics are a data contract between the application and the observability system. Dashboards, PromQL queries, recording rules, alert rules, and operational runbooks all rely on metric names, meter types, units, tags, semantics, and distribution settings. Consequently, an instrumentation change may pass compilation and runtime without errors yet still leave dashboards blank, silence alerts, skew thresholds, or fragment time series into incomparable groups.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, treat every exported metric as an interface consumed by external systems. Before modifying a measurement, identify which consumers rely on it, whether the change is compatible, and what transition period is needed. Do not change names, units, or tags merely because new code looks cleaner without a plan to update dashboards and alerts.

## 1. The Metric Schema Is an Operational Contract

A metric contract should document at least the following elements:

| Element | Question to answer | Example |
| --- | --- | --- |
| Name | What is the name in Micrometer and after export? | `shop.orders.created` → Prometheus name per convention. |
| Type | Counter, Gauge, Timer, or DistributionSummary? | Counter for total orders created. |
| Unit | Is the value measured in seconds, bytes, items, or another unit? | Timer exported in seconds for Prometheus. |
| Tags/labels | What keys exist and what value sets does each key allow? | service, route, outcome. |
| Semantics | Monotonically increasing value, current state, or distribution? | Cumulative Counter; Gauge can rise and fall. |
| Aggregation | Can it be summed, rated, maxed, or queried for histogram quantiles? | Rate of counter; p95 from histogram buckets. |
| Distribution config | Which histograms, SLO boundaries, or percentiles are exported? | Buckets at 100 ms, 300 ms, and 1 s. |
| Ownership | Which team/service owns maintaining the metric? | Order service team. |
| Consumers | Which dashboards, alerts, recording rules, or SLOs use the metric? | Checkout latency dashboard. |

A solid metric contract also states the business meaning and update conditions. Two metrics with the same name and type—where one counts created orders and the other counts orders accepted after risk checks—cannot replace each other if dashboards or alerts depend on the original meaning.

## 2. Changes That Can Break Compatibility

Not all changes carry the same risk. Assess impacts on names, label sets, units, types, and semantics.

| Change | Risk | Why |
| --- | --- | --- |
| Rename metric | Breaking | Old queries no longer find the previous series. |
| Rename tag key | Breaking | Selectors and groupings on the old key no longer match. |
| Change tag values or value conventions | Potentially breaking | Dashboards may filter on the old value set or group incorrectly. |
| Change unit while keeping name | Breaking | Alert thresholds and dashboard axes misinterpret the scale. |
| Change Counter to Gauge or vice versa | Breaking | PromQL functions and data semantics differ. |
| Change Timer to DistributionSummary | Breaking | Exported samples, units, and histogram queries may change. |
| Change semantics while keeping name/type | Very dangerous | Queries still run but answer a different question. |
| Add a new tag | Conditional | Series identity and grouping change; cardinality increases. |
| Remove a tag | Conditional | Multiple series may merge or lose granularity. |
| Change histogram buckets | Conditional | Quantiles, SLO calculations, and series counts may shift. |
| Change description/help text | Usually low query impact | May still affect documentation and exposition checks. |

Safe rule: if an external consumer can observe a difference and must alter queries, dashboards, alerts, or interpretations, treat it as a contract change and prepare a migration plan.

## 3. Keep Metric Names and Semantics Stable

Metric names should reflect the measured quantity rather than implementation details that change frequently. Use consistent namespaces and conventions, for example:

- `shop.orders.created`: total orders created.
- `shop.orders.rejected`: total orders rejected.
- `shop.checkout.duration`: checkout processing duration.
- `shop.payload.size`: payload size distribution.

Do not repurpose `shop.orders.created` as `shop.orders.accepted` if the recording point moved from "created" to "accepted." Those are two distinct events. Creating a new metric lets dashboards distinguish the business change.

Likewise, never reuse one metric name for two quantities with different units or semantics across service versions. Queries might still return numbers, yet aggregated results become meaningless.

## 4. Units Are Part of the Contract

Units must stay stable and be declared consistently. With `Timer`, Micrometer accepts a duration with a `TimeUnit` and the registry converts it to the backend's base unit. With Prometheus, durations are typically exported in seconds. With `DistributionSummary`, the unit depends on the recorded quantity and configured base unit.

Example of recording a Timer with the right unit:

```java
Timer checkout = Timer.builder("shop.checkout.duration")
        .description("Checkout processing duration")
        .register(registry);

checkout.record(250, TimeUnit.MILLISECONDS);
```

When exported to Prometheus, duration values are normalized to seconds per the registry's convention. Do not multiply or divide values again in queries if the registry has already converted the unit.

Switching from milliseconds to seconds while keeping the metric name and forgetting to update alert thresholds can cause severe errors. For instance, an alert previously set to 500 ms may need to become 0.5 s if the query reads the metric in seconds. Check code, exposition output, queries, and thresholds together.

For custom `Gauge` or `FunctionCounter` meters, names and base units must accurately describe the returned value. Do not attach a `_seconds` suffix if the callback actually returns milliseconds.

## 5. Type and Semantics Dictate How to Query

| Micrometer type | Common semantics | Common query pattern |
| --- | --- | --- |
| Counter | Monotonically increasing cumulative total | `rate(counter_total[5m])` or `increase(counter_total[1h])`. |
| Gauge | Current value that can go up or down | Read directly, aggregate according to state semantics. |
| Timer | Count and total time, optionally with histograms | Rate of count; histogram quantile if buckets are exported. |
| DistributionSummary | Count, sum, and distribution of a quantity | Histogram query or sum/count per use case. |
| LongTaskTimer | Active task count and duration of open tasks | Used for long-running in-progress operations. |

Do not convert a `Counter` into a `Gauge` while keeping `rate(...)` queries. A Gauge does not have monotonic counter semantics, and running `rate` on a Gauge does not reliably answer "events per second."

Do not switch a `Timer` to a `DistributionSummary` merely to change display formatting. A Timer carries dedicated time semantics and base unit handling; a DistributionSummary measures general numeric quantities.

## 6. Tag Keys and Tag Values Are Also Schema

Dashboards frequently filter by tag keys such as `service`, `method`, `route`, or `outcome`. Renaming `route` to `uri` breaks existing selectors. Changing values from `success` to `SUCCESS` can prevent alerts from matching the old group.

Enforce clear rules:

- Tag keys have stable names and unambiguous meanings.
- Tag values follow normalized, consistent casing rules.
- Routes use URI templates rather than paths containing dynamic IDs.
- Outcome/status tags have a finite set of values.
- Never place trace IDs, span IDs, request IDs, user IDs, or exception messages into metric tags.
- Adding/removing tags must be evaluated for cardinality and query grouping effects.

### 6.1. Adding a Tag Can Alter Queries Even When Selectors Still Match

A query selecting `service="order-service"` may continue matching after a `region` tag is added. However, a query using `sum by (service)` changes its input series count while still aggregating; a query using `sum by (service, route)` ignores the new dimension; and dashboard legends or variables may display differently.

More dangerously, queries relying on exact label matching or alerts keyed on a specific label set can break. Therefore, adding a tag is not automatically non-breaking in all cases; check consumers whose grouping or alert identity depends on the label set.

### 6.2. Removing a Tag Can Collapse Series

If the `region` tag is removed, series previously separated by region collapse together in aggregate queries. Dashboards lose per-region breakdowns, and alert grouping may produce fewer alert instances. This changes queryable information even though the metric name stays unchanged.

## 7. Histogram Buckets Are Part of the SLO Contract

For `Timer` or `DistributionSummary`, histogram bucket boundaries govern how the backend computes quantiles and SLO thresholds. If a dashboard uses `histogram_quantile(0.95, ...)`, changing bucket configuration can alter both accuracy and quantile values.

Example Timer configuration with histograms and SLO boundaries:

```java
Timer.builder("shop.checkout.duration")
        .publishPercentileHistogram()
        .serviceLevelObjectives(
                Duration.ofMillis(100),
                Duration.ofMillis(300),
                Duration.ofSeconds(1))
        .register(registry);
```

Before modifying buckets:

1. Check whether dashboards use histogram quantiles or only count/sum.
2. Identify which bucket boundaries alerts and SLO thresholds rely on.
3. Compare old and new buckets under identical test load.
4. Estimate the increase or decrease in series count.
5. Verify the exporter and backend retain all required buckets.

Do not remove a bucket used by an alert before updating the alert. If the new bucket set lacks a boundary at the SLO threshold, you may need to recalculate the SLO or retain that boundary in the new configuration.

## 8. Query Examples and Dependencies to Preserve

Request counter:

```promql
sum by (service) (
  rate(shop_orders_created_total[5m])
)
```

This query depends on the exported metric name and Counter semantics. If the metric name or type changes, update the query.

P95 latency from histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(shop_checkout_duration_seconds_bucket[5m])
  )
)
```

This query depends on:

- The histogram bucket metric name.
- The `le` label used by Prometheus histograms.
- The presence of the `service` label.
- The Timer being exported as histogram buckets.
- Bucket boundaries dense enough to estimate p95.
- Units in seconds if the dashboard displays seconds.

A syntactically valid query can still be operationally wrong if the metric changed units or semantics. Tests must validate both exported data and query meaning.

## 9. Alert Rules Must Be Upgraded Alongside Metrics

Alert rules are the most critical consumers because metric changes can silence alerts or trigger false positives. Example rule based on error ratio:

```yaml
groups:
  - name: order-service
    rules:
      - alert: OrderCreationErrorRateHigh
        expr: |
          (
            sum(rate(shop_orders_failed_total[5m]))
            /
            sum(rate(shop_orders_created_total[5m]))
          ) > 0.05
          and
          sum(rate(shop_orders_created_total[5m])) > 0
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: Order creation error rate is above 5 percent
```

If either Counter is renamed, failed/created semantics change, or outcome classification changes, update the rule and re-verify the denominator. The second condition in the example evaluates the ratio only when traffic exists; when there is no traffic, the error-rate alert does not fire. If you need separate alerting for missing data or an unscrapeable service, create a dedicated alert using `absent()` or `up` instead of clamping the denominator to a constant that skews the ratio at low traffic.

Keep alerts stable across:

- Trigger condition and business meaning.
- Comparison units and thresholds.
- Labels used for alert grouping.
- `for` duration and severity.
- Behavior when data is absent.
- Annotations and runbook links.

Do not only edit the metric name inside `expr`; also verify alert instance labels and routing after tag changes.

## 10. Recording Rules and Dashboard Queries Are Separate Consumers

Recording rules often persist query results under a new metric name. If the input metric changes, the recording rule stops updating while dashboards continue displaying stale historical data until retention expires.

Example:

```yaml
groups:
  - name: order-recording
    rules:
      - record: shop:orders_created:rate5m
        expr: sum by (service) (rate(shop_orders_created_total[5m]))
```

When changing a source metric, update the recording rule before or alongside deploying the new metric. Check for rule evaluation errors and verify the new output series is present.

Recording rules can provide a compatibility layer for derived queries. However, you cannot arbitrarily reconstruct a raw Counter from an already-aggregated rate: data types and semantics differ. Name recording rules clearly to indicate whether they represent rates, ratios, quantiles, or aggregates.

Dashboards can also depend on:

- Metric names and label selectors.
- Template variable queries such as `label_values(...)`.
- Legend formats and panel transformations.
- Units, axis min/max bounds, and thresholds.
- Recording rules instead of raw metrics.
- Annotations or links to traces/logs.

Inspect every panel, variable, and alert rather than searching only for a metric name in one dashboard.

## 11. Migration Strategy: Time-Bounded Dual-Publish

When a change is breaking, a safe approach is to emit both the old and new metrics in parallel for a period. Both are recorded from the same business event, but under separate metric names so consumers can migrate gradually.

Example renaming a Counter:

```java
@Component
public class OrderMetrics {
    private final Counter createdV1;
    private final Counter acceptedV2;

    public OrderMetrics(MeterRegistry registry) {
        this.createdV1 = Counter.builder("shop.orders.created")
                .register(registry);
        this.acceptedV2 = Counter.builder("shop.orders.accepted")
                .register(registry);
    }

    public void recordAccepted() {
        createdV1.increment();   // Compatibility metric during migration
        acceptedV2.increment();  // New metric contract
    }
}
```

This example is valid only if each call still preserves semantics compatible with the old metric. If the new metric measures a different business event, never increment both from the same call site just to keep a dashboard alive; record each metric at its proper event.

During dual-publish:

1. Confirm the new metric has the right name, type, unit, tags, and semantics.
2. Deploy code emitting both the new and old metrics.
3. Verify both appear in scrapes/exports.
4. Update dashboards, recording rules, and alerts to the new metric.
5. Compare both metrics over the same window and population.
6. Monitor consumers still querying the old metric.
7. Remove the old metric only after consumers have migrated and the deprecation window has ended.

Warning: never sum the old and new metrics in the same query if they represent the same event. During dual-publish, dashboards must select one version or compare them separately; summing both doubles the numbers.

## 12. When to Use Recording Rules Instead of Dual-Publish?

If code cannot be changed immediately or many consumers need time to migrate, a recording rule can synthesize a derived series compatible with older dashboards. For instance, an old dashboard expects a per-service rate; a new recording rule can preserve the old output name while reading the new source metric.

However, a recording rule is suitable only when the new expression can faithfully reproduce the old semantics. It cannot recover lost information such as a removed tag, a missing bucket boundary, or lower resolution.

Choose dual-publish when:

- Instrumentation can be updated and code deployed.
- Raw metric data must be preserved for old consumers.
- Direct comparison between old and new metrics is required.

Choose a recording rule or query compatibility layer when:

- The change resides in query/aggregation.
- The old output can be accurately reconstructed from the new data.
- You want to transition dashboards without updating all of them simultaneously.

If the new metric lacks enough information to build the old output, update the consumers rather than faking a misleading compatible series.

## 13. Manage the Deprecation Window and Old Metric Removal

Do not remove the old metric as soon as new code is deployed. A deprecation process should document:

- Metric owner and deprecation start date.
- Replacement metric name and tag/unit mapping.
- List of dashboards, alerts, recording rules, and consumer services.
- Parallel-run duration.
- Migration completion criteria.
- Planned removal date for the old metric.
- Runbook for consumers that have not migrated yet.

You can emit warnings or logs when the old metric is still queried if the platform supports query auditing. If query auditing is unavailable, search dashboard/rule repositories, alert configs, and coordinate with consumer owners.

Backend retention means old series can remain visible after export stops. That does not mean the metric is still being updated. Distinguish stored historical data from actively scraped metrics.

## 14. Test the Metric Contract via Exposition

Tests that only read `registry.get(...).counter().count()` do not verify exported names, units, labels, or buckets. With Prometheus, assert against the contents of `PrometheusMeterRegistry.scrape()`:

```java
@Test
void exportsTheExpectedMetricContract() {
    try (PrometheusMeterRegistry registry =
                 new PrometheusMeterRegistry(PrometheusConfig.DEFAULT)) {
        Counter.builder("shop.orders.created")
                .tag("channel", "web")
                .register(registry)
                .increment();

        String scrape = registry.scrape();

        assertThat(scrape)
                .contains("# TYPE shop_orders_created_total counter")
                .contains("channel=\"web\"");
    }
}
```

The Prometheus registry package varies across Micrometer versions; use the package matching your project's Spring Boot/Micrometer version. Assertions should target the contract elements that must hold, rather than snapshotting the entire exposition output if sample order or comments are not part of the contract.

For Timers/histograms, verify:

- Sample names after naming conventions.
- Units and scaling.
- Count and sum.
- Buckets needed for SLOs.
- Tag keys and values.
- Absence of dynamic tags such as trace IDs or order IDs.

## 15. Test PromQL and Alert Rules

Metric exposition tests do not prove PromQL and alert rules still produce valid results. Write rule tests using `promtool test rules` covering:

- Error rate exceeding the threshold.
- Zero traffic.
- Counter resets on process restart.
- Missing series or dropped metrics.
- New tags appearing or old tags removed.
- Histograms with new bucket boundaries.
- Alerts honoring `for` duration and expected grouping.

Rule tests should construct input series with representative label sets, then verify alerts fire at the expected times. If a label key changes, tests catch selectors or groupings that no longer match.

For dashboards, manage dashboard JSON/provisioning in version control and validate critical queries via tests or checklist reviews. If dashboards are managed manually in a UI, include a post-migration verification step and save a rollback version.

## 16. Check Compatibility When Adding Tags

Adding a new tag does not necessarily cause old queries to lose data, but it can raise cardinality and alter grouping. Before adding one, calculate the maximum number of values and combinations with existing tags.

Suppose you currently have:

- `service`: 4 values.
- `route`: 20 values.
- `outcome`: 3 values.

The maximum potential series count is 4 × 20 × 3 = 240 for one metric family. Adding `region` with 10 values raises that to 2,400.

Never put tags whose values are nearly unique per request into metrics. When granular dimensions are needed, use log fields, span attributes, or trace context.

When adding a tag, check dashboards:

- Are new variables or filters needed?
- Will legends render too many series?
- Do queries need updated `sum by` or `without` clauses?
- Will alert grouping spawn too many alert instances?
- Does it affect registry or backend cardinality limits?

## 17. Check Alert Units and Thresholds

An alert threshold must use the same unit as the expression being compared. For example, p95 latency in seconds:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(shop_checkout_duration_seconds_bucket[5m])
  )
) > 0.5
```

Here, the threshold `0.5` represents 0.5 seconds. If the old metric was in milliseconds with a threshold of `500`, switching to seconds while keeping threshold `500` breaks alert behavior.

When changing units, update all of the following together:

- Metric description and base unit.
- Dashboard axis and unit settings.
- Query conversions, if any.
- Alert thresholds.
- SLO calculations and error budgets.
- Runbooks and operational documentation.

Do not rely on metric name suffixes alone; verify actual samples and registry conventions.

## 18. Rollout and Rollback

Treat a metrics migration like an API change:

1. **Inventory:** list affected metrics and active consumers.
2. **Contract review:** define the new name/type/unit/tags/semantics/buckets.
3. **Test:** add exposition tests and rule tests for the new schema.
4. **Dual-publish:** emit old and new metrics if compatibility is required.
5. **Deploy:** roll out instrumentation before or alongside consumer migration in the planned order.
6. **Switch consumers:** migrate dashboards, recording rules, and alerts.
7. **Observe:** compare samples, rates, histograms, and alert behavior.
8. **Deprecate:** announce upcoming removal of the old metric.
9. **Remove:** retire the old metric once no consumers remain.
10. **Rollback:** keep the ability to re-enable the old metric or revert consumers if new output is wrong.

If consumers are deployed before producers, queries may return no data during the interim. If producers drop old metrics before consumers migrate, old dashboards and alerts break immediately. Order deployments based on dual-publish capability and backward compatibility.

## 19. Post-Change Symptom Lookup Table

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Dashboards blank after deploy | Metric name or tag key changed | Compare raw exposition with query selectors. |
| Dashboards show abnormally large/small values | Unit or scale changed | Inspect samples and threshold conversions. |
| Error rate drops to 0 or shows no data | Counter semantics or outcome labels changed | Check numerator, denominator, and no-data behavior. |
| P95 jumps unexpectedly | Histogram buckets or unit changed | Compare buckets, count, sum, and quantile queries. |
| Alerts stop firing | Selector mismatch or rule not updated | Run rule tests and inspect alert expressions. |
| Alerts create more instances | New tag/grouping increased label combinations | Inspect group labels and cardinality. |
| Total requests double | Query sums both old and new metrics during dual-publish | Select a single metric version in queries. |
| Recording rule stops producing new samples | Input metric name or tag changed | Check rule evaluation and raw series. |
| Old dashboard still shows data but frozen | Backend retains history after producer stopped exporting | Check timestamp of the latest sample. |

## 20. Checklist for Preserving Dashboard and Alert Compatibility

- [ ] Documented the metric contract including name, type, unit, tags, semantics, and distribution config.
- [ ] Listed all affected dashboards, alerts, recording rules, SLOs, and consumers.
- [ ] Evaluated which changes are breaking.
- [ ] Kept names and semantics stable unless a clear need for change exists.
- [ ] Created a versioned metric or compatible migration when changing name/type/unit/tags.
- [ ] Dual-published during transition when older consumers must be supported.
- [ ] Ensured old and new metrics are never summed if measuring the same event.
- [ ] Verified histogram buckets and SLO boundaries before changing them.
- [ ] Updated PromQL queries, dashboard units/legends/thresholds, and alert groupings.
- [ ] Ran exposition tests and Prometheus rule tests.
- [ ] Monitored new output before deleting old metrics.
- [ ] Recorded deprecation timeframe and responsible owner.
- [ ] Prepared a rollback plan in case queries or alerts behave incorrectly.
- [ ] Controlled cardinality and kept dynamic IDs out of metric labels.

Maintaining dashboard and alert compatibility starts by treating metrics as a contract with consumers. Names, types, units, tags, semantics, and histograms can all affect queries or thresholds. For breaking changes, establish an observable transition path: emit the new metric in parallel, migrate dashboards and alerts, verify data and rule behavior, and only then retire the old metric. This approach keeps operational metrics meaningful throughout instrumentation upgrades rather than merely ensuring new code runs without crashing.

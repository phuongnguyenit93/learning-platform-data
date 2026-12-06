# Handling counter resets, label churn, and scrape gaps

A metrics line suddenly dropping, breaking into gaps, or multiplying into many series does not necessarily reflect a business change. The cause could be a process restart, changing labels, failed scrapes, a target dropped from discovery, or query settings masking missing data.

In the **Prometheus Integration** chapter of Spring Boot Actuator, this lesson builds a framework for separating those cases. The goal is reading Micrometer data accurately, picking proper PromQL, and recognizing the limits of what can be inferred from collected samples.

## 1. Three questions to separate

When seeing an anomalous graph, start with three questions:

1. **Did the value of the same series change unusually?**
2. **Did the series identity stay the same as before?**
3. **Did Prometheus keep receiving samples?**

Three corresponding incident categories:

| Category | Example | What to check first |
|---|---|---|
| Counter reset | Value 120 drops to 5 | Meter type, restarts, number of drops within one series |
| Unstable labels | Every request creates a new `requestId` value | Full label set and series count |
| Scrape gaps | No samples for several minutes | Target, scrape health, discovery, and storage pipeline |

A single deployment can trigger all three: old pods stop, new pods carry new labels, and a brief transition gap misses scrapes. Never force every symptom into a single cause.

## 2. Counters are cumulative totals for one measurement lifecycle

Counters count events and normally only increase within a process lifetime. With Micrometer, counters accept positive increments. Absolute totals depend on both event rate and application uptime, so rate of increase usually carries more operational value than lifetime totals since startup. See [Micrometer: Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html).

Example business counter:

```text
orders_processed_total{job="orders-service",instance="orders-1:8081",outcome="accepted"} 120
```

Data typically behaving like counters in this context:

- Business counters ending in `_total`.
- Timer counts, such as `http_server_requests_seconds_count`.
- Classic histogram cumulative buckets.
- Timer sums recording non-negative durations.

Do not apply the same rules to gauges like memory used, active task count, or pool usage. A decreasing gauge is not a counter reset.

A `Timer` already includes a count. Never create an extra counter just to count the exact same events the timer already counts, unless the new metric measures a distinct business concept.

## 3. What does a counter reset look like?

Suppose Prometheus collects samples for the **same metric name and same label set**:

| Timestamp | Counter |
|---|---:|
| 10:00:00 | 110 |
| 10:00:15 | 120 |
| 10:00:30 | 5 |
| 10:00:45 | 20 |

Endpoint difference:

```text
20 - 110 = -90
```

A negative number does not mean the system "processed negative 90 orders." There was a drop between 120 and 5. A plausible hypothesis is that the process restarted and the new counter started from 0.

Increments inferred from observed samples:

```text
(120 - 110) + 5 + (20 - 5) = 30
```

This is only the increase inferable from seen samples. If ten more events happened after sample 120 before the process died prior to the next scrape, those ten events cannot be recovered from this data.

Hand math also excludes boundary extrapolation performed by `rate`/`increase`. Do not treat 30 above as a guarantee that every `increase` query over an arbitrary range selector returns exactly 30.

### A drop alone does not prove a process restart

Other causes can create similar shapes:

- An exporter reads a source count that was reset.
- A misimplemented counter can actually decrement.
- The same target alternates metrics from different processes through a load balancer.
- A registry or meter is recreated with an improper lifecycle.
- Label configuration merges two independent sources into one identity.

Cross-check deployment logs, startup logs, container status, and process metrics if available.

## 4. Using `rate`, `increase`, and `resets` properly

### 4.1. Rate of increase

```promql
rate(orders_processed_total{job="orders-service"}[5m])
```

`rate` estimates average per-second increase over the window and accounts for drops identified as resets. It does not require counters to start at 0 within the viewed window.

To sum rates across replicas:

```promql
sum by (job, outcome) (
  rate(orders_processed_total{job="orders-service"}[5m])
)
```

**Compute `rate` per series before summing.** If you sum counters first, one instance resetting can be masked by another instance's growth.

### 4.2. Increase over a window

```promql
sum by (outcome) (
  increase(orders_processed_total{job="orders-service"}[1h])
)
```

`increase` fits questions like "roughly how many events were observed via telemetry over an hour?" Results can be fractional because of boundary extrapolation; it is not an exact transactional business ledger.

### 4.3. Count of detected drops

```promql
resets(orders_processed_total{job="orders-service"}[1h])
```

For float counters, `resets` counts decreases between consecutive samples within each series. It does not directly count every restart of a service. Native histogram rules also involve structural reset cases.

These functions are described in [Prometheus query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/). Queries covering fewer than two samples cannot compute a meaningful rate; `resets` equal to 0 also does not prove a process never restarted.

### Approaches to avoid

- Subtracting current counter from an earlier counter while ignoring resets.
- Using `delta` or `deriv` by default to compute counter rates.
- Using `rate` on gauges and interpreting every gauge drop as a reset.
- Using `sum(counter)` as a permanent lifetime business total of the entire system.
- Wrapping negative differences in `abs`; flipping signs does not repair lost reset context.

## 5. Additional signals on process lifecycle

If the application exports `process_start_time_seconds`, you can inspect startup time:

```promql
process_start_time_seconds{job="orders-service"}
```

Or check how many times start time changed within a series:

```promql
changes(process_start_time_seconds{job="orders-service"}[1h])
```

This is a gauge holding a start timestamp, so use `changes` to observe shifts, not `resets` as with counters.

Limitations:

- Metric names may differ or be disabled depending on binders and runtime.
- If a new pod gets new labels, it forms a new series; `changes` per series does not link two pods together.
- Multiple restarts between scrapes can go unobserved.
- Application uptime metrics are not a strict substitute for orchestrator restart events.

Combine metrics with logs, deployment history, and platform status. Spring Boot Actuator auto-configures metric groups, yet always check actual meters in your application. See [Spring Boot: Metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html).

## 6. Series identity lives in the entire label set

Prometheus identifies a time series by metric name plus its full label set. Changing one label value, adding a label, or dropping a meaningful label creates a different identity. See [Prometheus data model](https://prometheus.io/docs/concepts/data_model/).

These two lines are two distinct series:

```text
orders_processed_total{instance="orders-1:8081",outcome="accepted",version="1.2"} 900
orders_processed_total{instance="orders-1:8081",outcome="accepted",version="1.3"} 10
```

This is not a reset within one series merely because a dashboard groups them under one chart title.

### When restarts accompany label changes

- Same `instance` and unchanged labels: counter drop appears inside the same series.
- New pod with new `instance` or `pod`: old series ends and a new series starts.
- Adding a release `version` common tag: every meter carrying that tag spawns new series on release.

`resets` can be 0 on both series in the second and third cases. That is not a function bug; input data holds two separate identities.

### Never force every instance into one name

Service-level labels should stay stable for aggregation. Process-level labels must still distinguish independent processes.

If you overwrite `instance` on every replica to `orders-service`, sources collide. Never sacrifice proper identity just to make a graph look continuous. Use `sum(rate(...))` to build the service-wide view.

## 7. Spotting unstable labels and series churn

Series churn occurs when numerous series are continuously created and soon vanish. Some churn from pod lifecycles is normal, yet dynamic per-event tags can expand series counts uncontrollably.

Semantically broken example:

```java
registry.counter(
        "orders.processed",
        "requestId", requestId,
        "customerId", customerId
).increment();
```

Every new `requestId` or `customerId` creates another label combination. Many series will hold just `1` and never accumulate enough samples for `rate` before going unused.

Labels carrying similar risk:

- Raw URLs containing IDs or query parameters.
- Timestamps.
- Error text or exception messages.
- Session IDs.
- Random values.
- Version strings changed per request instead of per release.

Not every changing tag is wrong. `outcome` with `accepted`/`rejected` is finite and meaningful. Templated URIs like `/orders/{id}` fit far better than individual `/orders/12345` URLs.

See [Prometheus naming and labeling best practices](https://prometheus.io/docs/practices/naming/).

### Diagnostic queries to isolate churn

Active series count for a metric:

```promql
count(orders_processed_total{job="orders-service"})
```

Series with samples seen over one hour:

```promql
count(
  count_over_time(orders_processed_total{job="orders-service"}[1h])
)
```

If series seen over an hour far exceed current active series, that signals churn to cross-check against deployment cycles; by itself it does not prove a tag is wrong.

Counting distinct `uri` values currently present:

```promql
count(
  count by (uri) (
    http_server_requests_seconds_count{job="orders-service"}
  )
)
```

You can watch `scrape_series_added` per target to spot bursts of new series. It is an approximate signal for newly added series per scrape, not an exact lifetime inventory of every label.

## 8. Designing stable metrics in the application

Example registering a finite set of counters at startup:

```java
package com.example.orders;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {

    private final Counter accepted;
    private final Counter rejected;

    public OrderMetrics(MeterRegistry registry) {
        this.accepted = Counter.builder("orders.processed")
                .tag("outcome", "accepted")
                .description("Number of processed orders")
                .register(registry);

        this.rejected = Counter.builder("orders.processed")
                .tag("outcome", "rejected")
                .description("Number of processed orders")
                .register(registry);
    }

    public void recordAccepted() {
        accepted.increment();
    }

    public void recordRejected() {
        rejected.increment();
    }
}
```

This makes clear:

- Which business event the metric measures.
- That there are two valid outcomes.
- That no personal identifiers or request IDs appear in tags.
- That finite categories are registered before the first event arrives.

With registries that export registered zero counters, pre-registration distinguishes "no events yet" from "meter never created." Still verify actual exported output and application filters.

Never persist counters in static globals or databases just to mask restarts. When exact durable business totals are needed, use durable business data or an event stream built for that requirement; process-local metrics are observability telemetry.

### Do not fix cardinality by blindly dropping labels

If series differ only by `requestId` and that label is dropped via metric relabeling, those series collide onto the same label set. Dropping a label does not automatically sum values together.

Prioritize fixing instrumentation so bad dimensions are never emitted. When changing a metric schema, plan migrations and audit dependent queries, filters, and recording rules.

## 9. Distinguishing zero, NaN, and missing series

| State | Example | Possible meaning |
|---|---|---|
| Value 0 | Counter unchanged, rate is 0 | Data exists, zero events in window |
| NaN | `0/0` ratio | Expression undefined on current data |
| No result | Series absent or too few samples | Missing data, wrong filter, or meter not yet created |
| `up` equals 0 | Target scrape failed | Scrape attempted but failed to collect data |
| No `up` | Target no longer monitored or pipeline stalled | Check discovery and Prometheus itself |

Do not collapse all of these into 0 on dashboards.

For example, an error ratio with zero requests can yield `NaN`. That does not mean 100% reliability with zero errors; it means there is no denominator to evaluate a ratio.

`rate` returning nothing right after a new series appears differs from `rate` returning 0 after many scrapes with no new events.

## 10. `up` and scrape process metrics

Check:

```promql
up{job="orders-service"}
```

Prometheus generates `up` per scrape target. While a target remains managed yet scraping fails, `up` reports 0. This differs from application health/readiness: an application can report health `UP` while Prometheus fails to read the endpoint due to an expired token.

Related signals:

```promql
scrape_duration_seconds{job="orders-service"}
```

```promql
scrape_samples_scraped{job="orders-service"}
```

```promql
scrape_samples_post_metric_relabeling{job="orders-service"}
```

- Duration nearing timeout: check endpoint, load, and network.
- Scraped samples dropping: check instrumentation or exported output.
- Samples dropping only post-relabeling: check filter rules.
- `up` stays 1 yet business metric vanishes: check meter, labels, and filters before blaming the scraper.

Meanings of these metrics are documented in [Prometheus: Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/).

## 11. Staleness and lookback are not zero-filling mechanisms

Instant queries pick a valid sample near the evaluation timestamp. Prometheus uses a lookback delta, defaulting to 5 minutes and configurable. However, series marked stale stop returning once marked even while older samples remain within lookback.

A series becomes stale when the exporter stops emitting it or the target disappears. Exact timing also ties into collection paths and explicit timestamps. See [Prometheus: Staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/#staleness).

Consequences:

- Do not assume every vanished metric holds its old value for exactly 5 minutes.
- Do not assume every scrape failure immediately writes a 0 for application metrics.
- A range query can still see historical samples inside its window even when an instant query returns no series.
- Dashboard line interpolation across gaps does not invent observations during outages.

When diagnosing, inspect raw samples, scrape timestamps, target states, and query step. A smooth-looking chart line can be visual interpolation or aggregation over remaining healthy sources.

## 12. Gaps can preserve totals while losing timing detail

### Scenario A: missed scrapes while process stays alive

```text
10:00:00   counter = 100
10:00:15   no sample
10:00:30   no sample
10:00:45   counter = 160
```

You know the counter rose by 60 between the two samples assuming no reset. You cannot tell which seconds inside that span those 60 events happened.

`rate` can estimate across remaining samples in a wide-enough window. That does not prove the collection network stayed healthy or per-second throughput stayed flat as plotted.

### Scenario B: process reset during a sample gap

```text
10:00:00   counter = 100
10:00:15   no sample
10:00:30   no sample
10:00:45   counter = 20
```

A drop is visible, yet you cannot tell how high the counter climbed before restarting. Events never scraped before process termination cannot be recovered by `rate`.

### Scenario C: reset where the new value already surpassed the old sample

If the old counter was 100, the process reset, and it handled 150 events before the next scrape, samples 100 and 150 contain no decrease. You cannot reliably detect that reset from those two samples alone.

These examples explain why pull metrics are sampled observations, not a complete event log.

## 13. Detecting missing data over the right scope

No `up` samples at all for a job over 5 minutes:

```promql
absent_over_time(up{job="orders-service"}[5m])
```

This query checks the **entire selector**. As long as one target in the job still has samples, it does not alert when other targets vanish.

For a specific expected static target:

```promql
absent_over_time(
  up{
    job="orders-service",
    instance="orders-1.internal:8081"
  }[5m]
)
```

Do not treat an ephemeral pod identity as a target required forever. For dynamic fleets, you need a source describing expected targets or replicas, then compare against collected telemetry. `absent` does not inherently know the expected inventory.

Check `up` sample count over an interval:

```promql
count_over_time(up{job="orders-service"}[15m])
```

With 15-second scrapes, expect near 60 samples if the target existed throughout the span; do not hardcode 60 as an absolute constant due to window edges and jitter.

Note that `up = 0` is still an `up` sample. Thus `count_over_time(up)` measures presence of scrape evaluations, not successful scrapes.

## 14. Alerting on scrape failures vs. missing data

A simple rule for sustained scrape failure:

```yaml
groups:
  - name: orders-telemetry
    rules:
      - alert: OrdersScrapeFailed
        expr: up{job="orders-service"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Failed to scrape target {{ $labels.instance }}"
```

This rule does not cover every case where targets vanish from discovery. Add separate rules for expected target counts or job-wide absence depending on architecture.

The `for` clause avoids paging on transient blips, though 2 minutes is illustrative. Choose based on required sensitivity and normal system recovery times.

Do not page unconditionally on `resets > 0` as an error: planned restarts are normal. Use it for correlation or alert when reset frequency violates operational policy.

Evaluation rules and pending/firing states are documented in [Prometheus: Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).

## 15. Investigation workflow for an anomalous chart

1. **Pin down window and timestamps.** Record anomaly range, timezone, and related releases.
2. **Inspect raw counters per instance.** Temporarily remove `sum` to avoid masking a single bad source.
3. **Compare label sets.** Spot newly changed `pod`, `instance`, `version`, `uri`, or tags.
4. **Run `resets`.** Cross-check against logs and restart events.
5. **Check `up`.** Separate scrape failures from absent targets.
6. **Inspect target status and `lastError`.** Look for timeouts, DNS, TLS, 401, 403, or format errors.
7. **Check the endpoint directly.** Use granted access paths from the scraper's network environment.
8. **Check series and sample counts.** Hunt for churn, filters, or unstable labels.
9. **Audit the query.** Ensure `rate` runs before `sum` and windows hold enough samples.
10. **Check post-scrape storage.** If local Prometheus has data yet a remote backend lacks it, debug remote write or pipelines rather than modifying instrumentation.

Never open extra sensitive Actuator endpoints to investigate. Stick to appropriate metrics, logs, and existing access controls.

## 16. Quick fixes that destroy evidence

| Hasty fix | Problem | Better approach |
|---|---|---|
| Fill every gap with 0 | Turns missing data into zero events | Preserve no-data states and monitor collection |
| Take `abs` of counter deltas | Flipping signs does not fix resets | Use `rate`/`increase` matching meter type |
| Sum counters before `rate` | Masks individual source resets | Run `rate` per series, then aggregate |
| Strip `instance` across all replicas | Collapses distinct processes onto one identity | Keep distinct sources, aggregate in queries |
| Drop dynamic tags late in pipeline | Causes identity collisions without summing values | Fix instrumentation schema |
| Stretch windows very wide | Smooths graphs while hiding short outages | Use balanced windows and watch scrapes |
| Persist counters across restarts at all costs | Hides process lifecycle, adds complexity | Separate telemetry from durable business totals |
| Treat `up = 1` as healthy business logic | Only confirms scraping | Monitor SLIs and health per purpose |

## 17. Hands-on exercise

Practice in a test environment:

1. Create counter `orders.processed` with two finite outcomes.
2. Send steady traffic and inspect raw counters alongside `rate`.
3. Restart the application while keeping target and tags identical; observe `resets`.
4. Restart with a new `version` label and compare series identities.
5. Break the scrape path briefly while keeping the app running, then restore it.
6. Repeat the scrape outage while restarting the application, and explain which data cannot be recovered.
7. Briefly add `requestId` to a practice metric, watch series counts climb, then remove that anti-pattern.
8. Verify the difference between `up = 0`, `absent_over_time`, and `rate = 0`.

Make sure you can explain:

- Why `resets` equal to 0 does not prove no restart occurred?
- Why a new version can create a new series instead of resetting the old series?
- Why missing a scrape can preserve total increase while losing timing detail?
- Why `count_over_time(up)` is not the count of successful scrapes?
- Why dropping a label does not automatically sum counters?
- When 0 is a valid conclusion versus when no-data must be preserved?

Reading metrics accurately starts with knowing whether the data source is continuous, identity is stable, and meter types fit the question. With Spring Boot Actuator and Prometheus, combining these checks separates real business shifts from artifacts of the collection pipeline itself.

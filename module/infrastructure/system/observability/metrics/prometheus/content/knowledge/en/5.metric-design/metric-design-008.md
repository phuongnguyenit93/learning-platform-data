# Zero-Initializing Series and Handling Unobserved Measurements

## 1. The Problem: "No Events Yet" Is Not the Same as "Measured Value Is 0"

In Prometheus, every time series is identified by its **metric name and full label set**. When an application has not yet created a series for a specific label set, Prometheus has no sample to scrape. Querying that series usually returns **no data**, rather than automatically generating a `0`.

This matters especially when designing metrics for low-traffic services, rare errors, or scheduled jobs. Suppose an API just started up and has never returned HTTP 500. When Grafana runs:

```promql
api_http_requests_total{job="orders-api",outcome="error"}
```

The outcome falls into one of two very different cases:

- The application **initialized the `outcome="error"` Counter** at `0` and Prometheus scraped it successfully: one series exists with value `0`.
- The application **never created the `outcome="error"` series**: the expression returns an empty result, even though zero errors occurred.

If a dashboard treats an empty result as "the system is healthy," it can hide **broken instrumentation or disconnected targets**. If an alerting rule only compares error counts against a threshold, the missing series can keep the rule from evaluating and firing.

This lesson belongs to the **Metric Design** section of the `OBSERVABILITY_METRICS_PROMETHEUS` module. We will design metric contracts for applications/exporters, trace series across scrape → TSDB → PromQL, build recording/alerting rules and Grafana dashboards, and avoid pre-initializing too many label combinations that explode cardinality.

## 2. Four States That Must Be Distinguished

| State | Example | Typical PromQL Result | Proper Interpretation |
|---|---|---|---|
| **Sample exists with value 0** | Counter initialized for `outcome="error"` at 0 | Series present, value `0` | Measurement observed/initialized at 0 |
| **Series never existed** | `labels(...)` never called for error combination | Selector returns empty set | No data for this combination; unclear whether no events occurred or instrumentation is missing |
| **Old series no longer valid** | Target stopped, label set changed, or metric dropped | Instant query may stop returning the series | Past data does not confirm current state |
| **Scrape failed** | Timeout, connection failure, malformed metrics | `up=0` for tracked target; business metrics stop updating | Collection path failed; never infer metric value 0 |

**Practical rule:** treat **0** as a meaningful measurement only when the metric is designed and exposed for that state. Never turn every empty result into 0 without verifying **whether the target is scraping successfully** and **whether the metric is expected to exist continuously**.

```mermaid
flowchart TD
    A["Query does not see expected series"] --> B{"Is target still discovered?"}
    B -->|No| C["Check service discovery<br/>and target relabeling"]
    B -->|Yes| D{"up == 1?"}
    D -->|No| E["Check scrape endpoint,<br/>timeout, network, parser"]
    D -->|Yes| F{"Must metric always be<br/>initialized per contract?"}
    F -->|Yes| G["Debug instrumentation,<br/>labels, or metric relabeling"]
    F -->|No| H["No events yet may be valid:<br/>decide whether to pre-initialize"]
```

## 3. Why Do Labeled Counters Often Fail to Appear at 0?

Suppose an API has a Counter `api_http_requests_total` with labels `route` and `outcome`. Each combination like `route="/orders",outcome="error"` is a **separate series**.

In many client libraries, declaring a **labeled metric vector** does not pre-create every value combination. The library knows only the **label keys**, not **which label values are valid**. A child series is created only when the app explicitly selects those labels (e.g., `labels(...)`, `WithLabelValues(...)`) or updates it.

Example before any error occurs:

```text
# TYPE api_http_requests_total counter
api_http_requests_total{route="/orders",outcome="success"} 256

# Not necessarily emitted:
# api_http_requests_total{route="/orders",outcome="error"} 0
```

Prometheus cannot guess which routes should get `outcome="error"` created, because an application might have hundreds of routes, error codes, or business statuses. Series absent from `/metrics` are not fabricated automatically inside the TSDB.

For **unlabeled** metrics, some libraries initialize 0 upon Counter registration. For **labeled** metrics, verify the exact client library behavior. This is a property of **instrumentation**, not an implicit guarantee that Prometheus always creates Counters at 0.

### Pre-Initialization Does Not Mean an Event Occurred

If an app calls `labels(route="/orders", outcome="error")` without incrementing the Counter, the child series is registered at 0. Across consecutive successful scrapes:

```text
10:00:00 api_http_requests_total{route="/orders",outcome="error"} 0
10:00:15 api_http_requests_total{route="/orders",outcome="error"} 0
10:00:30 api_http_requests_total{route="/orders",outcome="error"} 0
```

That is **one series with three samples of 0**. When the first failed request arrives at 10:00:37, the Counter increments to 1; on the next scrape, Prometheus records a sample of `1` for the **same series identity**.

During the first few seconds, even with the Counter initialized at 0, `rate(counter[5m])` still needs **at least two samples in the window** to compute a rate. Zero-initialization does not guarantee `rate()` returns a value immediately after the very first scrape.

## 4. Python Example: Pre-Initializing Finite Label Combinations

Suppose an API has two valid routes and classifies outcomes solely into `success` and `error`. We can declare the fixed route list and pre-create all **four** Counter children at startup.

```python
from prometheus_client import Counter, start_http_server

REQUESTS = Counter(
    "api_http_requests_total",
    "Completed HTTP requests",
    ["route", "outcome"],
)

ROUTES = ("/orders", "/health")
OUTCOMES = ("success", "error")

def initialize_metrics():
    for route in ROUTES:
        for outcome in OUTCOMES:
            # Select child with valid label set to initialize at 0.
            # Do not call inc(): no requests have occurred yet.
            REQUESTS.labels(route=route, outcome=outcome)

def record_request(route, success):
    # route must be the route template returned by the router.
    # Never pass paths with IDs, query strings, or raw user input.
    if route not in ROUTES:
        raise ValueError("Unknown route template")
    outcome = "success" if success else "error"
    REQUESTS.labels(route=route, outcome=outcome).inc()

if __name__ == "__main__":
    initialize_metrics()
    start_http_server(8000)
    # Start the application HTTP server and call record_request()
    # from middleware/router once each request completes.
```

After initialization, `/metrics` outputs (alongside default library metrics):

```text
# TYPE api_http_requests_total counter
api_http_requests_total{route="/orders",outcome="success"} 0
api_http_requests_total{route="/orders",outcome="error"} 0
api_http_requests_total{route="/health",outcome="success"} 0
api_http_requests_total{route="/health",outcome="error"} 0
```

In this snippet, `initialize_metrics()` creates four child series **without recording fake requests**. With Python's Counter client, exposition names and metadata may undergo library normalization/suffix handling; always inspect `/metrics` directly instead of guessing from code variable names.

### Equivalent Approach in Go

This pattern is not Python-specific. In the Go client, calling `WithLabelValues(...)` on a `CounterVec` with a valid label tuple typically creates and registers the child even before `Inc()` is called:

```go
// Assume requests is a *prometheus.CounterVec already created and registered.
for _, route := range []string{"/orders", "/health"} {
    for _, outcome := range []string{"success", "error"} {
        requests.WithLabelValues(route, outcome) // initialize child at 0
    }
}
```

In either language, initialize **before or as the metrics endpoint becomes ready**, and verify behavior on your exact library/version. In multi-process systems, each worker may hold its own Counters and require an appropriate multiprocess export strategy.

## 5. Which Metrics Should Be Zero-Initialized, and Which Should Not?

The decision hinges on **measurement semantics**, not merely wanting Grafana to draw a continuous line.

| Metric / Situation | Should It Emit `0` from Startup? | Rationale |
| --- | --- | --- |
| Total requests, errors, retries Counter with finite labels | **Usually yes** | With zero events, cumulative count is 0; easy to tell apart from broken emission |
| Completed jobs Counter for a valid job type | **Usually yes** | Zero completed jobs is 0 once the worker is ready to measure |
| In-progress jobs Gauge | **Yes if determinable** | Once the worker initializes with no active jobs, 0 is accurate |
| Queue depth Gauge | **Only once an empty queue is actually measured** | If disconnected from the queue, emitting 0 hides source failures |
| RAM usage Gauge | **Do not default to 0 before measuring** | 0 bytes of RAM is wrong or nonsensical |
| Last-success timestamp Gauge | **Never default to 0** | Unix epoch 0 does not mean "never succeeded"; breaks event-age math |
| Latency Histogram with fixed buckets | **Can initialize series with count=0** | Reflects zero observations; does not mean measured p95=0 ms |
| Summary with client-side quantiles | **Do not assume quantile equals 0** | With zero observations, quantiles are undefined; only `_count` can be 0 |

### Be Careful with Timestamps Before the First Event

Suppose a pipeline only runs when input data arrives. To track the **last successful time**, the app emits:

```text
pipeline_last_success_timestamp_seconds{pipeline="invoice-import"} 1765000000
```

If it has never succeeded yet, **never emit timestamp `0`** just to make Grafana show a series. Querying:

```promql
time() - pipeline_last_success_timestamp_seconds{pipeline="invoice-import"}
```

with value 0 returns seconds elapsed since 1970, not "no runs yet." A clearer design uses:

- `pipeline_runs_total{result="success"}` zero-initialized to show **no successful runs yet**.
- `pipeline_last_success_timestamp_seconds` created/updated only after an actual success occurs.
- `up` plus pipeline health metrics to confirm monitoring is collecting data.

Remember process restarts: Counters can reset, while in-memory timestamp gauges can vanish unless restored from persistent state. For infrequent batch jobs, do not rely on a single process staying alive indefinitely to infer long-term history.

## 6. Histograms: Count = 0 Does Not Mean Percentile = 0

Before any requests arrive, a pre-initialized **classic histogram** can expose `_bucket`, `_sum`, and `_count` all at 0:

```text
# TYPE api_request_duration_seconds histogram
api_request_duration_seconds_bucket{route="/orders",le="0.1"} 0
api_request_duration_seconds_bucket{route="/orders",le="0.3"} 0
api_request_duration_seconds_bucket{route="/orders",le="1"} 0
api_request_duration_seconds_bucket{route="/orders",le="+Inf"} 0
api_request_duration_seconds_sum{route="/orders"} 0
api_request_duration_seconds_count{route="/orders"} 0
```

Those zeros mean **no latency observations yet**, not that requests completed in 0 seconds. Running:

```promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(api_request_duration_seconds_bucket{job="orders-api"}[5m])
  )
)
```

over a window with zero observations gives **no statistically meaningful p95**; depending on data and query structure, the result may be `NaN` or empty. Never conclude "p95 = 0 ms" when sample count is 0.

You can check observation throughput with:

```promql
sum by (route) (
  rate(api_request_duration_seconds_count{job="orders-api"}[5m])
)
```

Then display or alert on p95 only for groups with meaningful observation volume. For **native histograms**, the same rule applies: a histogram sample with count 0 has no defined quantile. Native histograms do not emit separate float series per `le`; exact PromQL functions and support depend on the stored histogram type.

## 7. Why Initializing in the Application Alone Is Still Not Enough

Data path:

```mermaid
flowchart LR
    A["Application<br/>initializes child 0"] --> B["/metrics"]
    C["Discovery + target labels"] --> D["Scrape"]
    B --> D
    D --> E["metric_relabel_configs"]
    E --> F["TSDB: name + labels + samples"]
    F --> G["PromQL / recording rules"]
    G --> H["Grafana and alerting"]
```

**Source initialization** only ensures the child can be exposed. A series enters the TSDB only after Prometheus **scrapes successfully and stores samples**. Reasons it can still be absent:

1. The target is missing from service discovery or dropped by `relabel_configs` before scraping.
2. HTTP scrape timed out, failed network connection, returned endpoint errors, or failed exposition parsing.
3. `metric_relabel_configs` dropped the metric or renamed/stripped labels so old selectors no longer match.
4. The app initialized one set of routes, yet traffic hit an unregistered route.
5. Prometheus has not yet scraped two samples in the window, so `rate()` cannot evaluate.
6. The target/metric stopped exporting and old series became **stale**; instant queries no longer treat stale samples as current.

Whenever a target exists in the scrape list, Prometheus generates the health metric:

```promql
up{job="orders-api"}
```

`up=1` means **the scrape succeeded**, not that every business metric was emitted. `up=0` means **the scrape failed**, not that the API stopped serving requests. If a target disappears from service discovery, even its `up` series can vanish from instant queries; in that case check target lists and missing-target detection.

## 8. PromQL: Querying Absent Series vs. Zero-Valued Series

Suppose every instance of job `orders-api` is **required** to emit Counter `api_http_requests_total` for at least one label combination.

### Selecting Samples and Distinguishing Empty from Zero

```promql
# Selector: existing series with value 0 are still returned
api_http_requests_total{job="orders-api",outcome="error"}

# Keep only existing series whose current value equals 0
api_http_requests_total{job="orders-api",outcome="error"} == 0

# Is any series present for this outcome?
absent(api_http_requests_total{job="orders-api",outcome="error"})
```

The `== 0` comparison **filters** existing series; it never synthesizes series from empty results. `absent(...)` returns a special vector with value `1` when **zero elements match**, and an empty vector whenever at least one element exists. Hence `absent` checks **presence**, not whether a counter equals zero.

### Checking Missing Data Over a Time Range

```promql
# Were there zero samples for this metric over the past 10 minutes?
absent_over_time(
  api_http_requests_total{job="orders-api",outcome="error"}[10m]
)
```

`absent_over_time` returns `1` if **zero samples exist across the entire window**, unlike `absent` which checks presence at the current evaluation timestamp. Note that this check applies to the **entire selector**: if one instance still emits the metric, it will not notice a second instance missing it. To monitor **per target**, join presence checks on `job,instance`.

### Catching Scrapable Targets Missing a Required Metric

```promql
(
  up{job="orders-api"} == 1
)
unless on (job, instance)
api_http_requests_total{job="orders-api"}
```

`unless` performs set difference: it returns `up` series equal to 1 that **lack any matching Counter series** on `job,instance`. This query works well when the instrumentation contract requires every instance to emit the Counter even before the first request.

Understand its limits: it does not report targets with `up=0` (the left side filters for healthy scrapes) nor targets missing completely from discovery. Those failure modes need separate alerts.

## 9. Zero-Filling in PromQL: When Is It Valid, and When Does It Hide Failures?

A common pattern to force a graph to display 0 is:

```promql
sum(rate(api_http_requests_total{outcome="error"}[5m]))
or vector(0)
```

This can make a single-stat or total chart show `0` when the left expression is empty. Yet `vector(0)` **carries no `job`, `instance`, or `route` labels**. It cannot reconstruct a series per route; worse, it can **hide scrape or instrumentation outages** by drawing 0 when data is actually missing.

### Preferred Approach: Initialize at the Source

For finite error classes, initializing Counters at 0 lets normal queries return values as soon as Prometheus collects enough samples. No fallback hacks are needed on every dashboard.

### If Fallback Is Needed, Anchor It to a Live Baseline Metric

Suppose `api_http_requests_total` has `outcome="success"` and `outcome="error"`, and at least one outcome is actively emitted. To compute **error rate by job**, you can write:

```promql
sum by (job) (
  rate(api_http_requests_total{job="orders-api",outcome="error"}[5m])
)
or on (job)
(
  0 * sum by (job) (
    rate(api_http_requests_total{job="orders-api"}[5m])
  )
)
```

The right-hand side uses the rate of **total requests that genuinely have data** as its baseline label set; multiplying by 0 creates a `0` series for every `job` with an active total rate. `or on(job)` falls back to that baseline only when no matching error series exists on the left for that `job`.

Advantage over `or vector(0)`: it **never invents a job that has zero Counter samples**. Still, limitations apply:

- If the entire Counter lacks data or lacks two samples for `rate()`, both sides remain empty: usually the desired behavior.
- If instrumentation breaks and only `outcome="error"` disappears even though it **was supposed to always exist**, the fallback can still render error rate as 0. Always run a **mandatory-metric presence check** alongside it.
- This example aggregates **by job**. To fall back by route or instance, both sides must share the **same grouping keys**, and the baseline metric must exist for every key you expect to display. A single label-less `vector(0)` cannot generate hundreds of distinct routes.

**Note on `clamp_min(expr, 0)`:** this function only clamps **existing samples**; it **cannot create data from an empty set**. Therefore `clamp_min` does not solve missing series.

## 10. Computing Error Ratios: Account for Zero Denominators and Missing Data

Suppose an API received zero requests over 5 minutes. With initialized Counters, `rate(total[5m])` can evaluate to 0 once enough samples exist. Computing:

```promql
sum(rate(api_http_requests_total{outcome="error"}[5m]))
/
sum(rate(api_http_requests_total[5m]))
```

can hit **0/0**, yielding `NaN`; that is not a 0% error rate. Define a **clear policy for "zero traffic."** Usually it is better for charts to show "N/A" or omit points, and only evaluate SLO/error ratios when traffic is positive.

Example error ratio by job with numerator fallback and positive-traffic guard:

```promql
(
  (
    sum by (job) (
      rate(api_http_requests_total{job="orders-api",outcome="error"}[5m])
    )
    or on (job)
    (
      0 * sum by (job) (
        rate(api_http_requests_total{job="orders-api"}[5m])
      )
    )
  )
  /
  sum by (job) (
    rate(api_http_requests_total{job="orders-api"}[5m])
  )
)
and on (job)
(
  sum by (job) (
    rate(api_http_requests_total{job="orders-api"}[5m])
  ) > 0
)
```

Here:

1. When **requests exist with zero errors** and baseline data is valid, the ratio evaluates cleanly to 0.
2. When **zero requests occurred** (denominator is 0), `> 0` filters out the result instead of treating idle time as a meaningful error ratio.
3. When **Counter data is missing**, the expression does not fabricate fake values.

For production alerts, add a **minimum traffic threshold** (such as total requests/sec above a meaningful floor) to avoid noisy alerts on tiny sample sizes. Also keep `up` and missing-Counter alerts active so error-ratio queries never mask blind spots.

## 11. Recording Rules and Alerting Rules Aligned with the Data Contract

Metric design must answer upfront: **Which series must always exist from the moment the application is ready?** Once specified, write rules to catch missing series.

### Illustrative Ruleset

```yaml
groups:
  - name: orders-api-metrics
    interval: 30s
    rules:
      - record: job:api_http_requests:rate5m
        expr: |
          sum by (job) (
            rate(api_http_requests_total{job="orders-api"}[5m])
          )

      - alert: OrdersApiScrapeFailed
        expr: up{job="orders-api"} == 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Failed to scrape {{ $labels.instance }}"

      - alert: OrdersApiCounterMissing
        expr: |
          (up{job="orders-api"} == 1)
          unless on (job, instance)
          api_http_requests_total{job="orders-api"}
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Target {{ $labels.instance }} scraped cleanly but missing Counter"

      - alert: OrdersApiNoTargets
        expr: absent(up{job="orders-api"})
        for: 10m
        labels:
          severity: critical
        annotations:
          summary: "No targets discovered for orders-api"
```

This is **rule file content**, which Prometheus must load via `rule_files` alongside Alertmanager to send notifications. `OrdersApiCounterMissing` only verifies **presence of at least one Counter series per target**. If the contract mandates specific `route,outcome` combinations, add explicit checks for those combinations rather than assuming this rule covers them.

`OrdersApiNoTargets` detects when **the entire job has zero visible `up` targets**. If a job should have 6 replicas and drops to 5, `absent(up{job="orders-api"})` **will not fire**; monitor expected replica counts from your orchestrator or alert on target count thresholds.

**Never persist a recording rule that "defaults to 0" without a real baseline metric.** Evaluated periodically, such a rule keeps writing 0 series even after monitoring inputs fail, leaving misleading zeros in the TSDB.

## 12. Visualizing in Grafana Without Confusing "No Data" with "0"

An operational dashboard should place these side by side:

| Panel | Query / Representation | Purpose |
| --- | --- | --- |
| Scrape availability | `up{job="orders-api"}` | Catch targets failing collection |
| Total requests/sec | `sum by(job)(rate(api_http_requests_total{job="orders-api"}[5m]))` | Distinguish idle load from missing telemetry |
| Errors/sec | `sum by(job)(rate(api_http_requests_total{job="orders-api",outcome="error"}[5m]))` | Show actual errors; optional conditional fallback |
| Error ratio | Numerator / denominator, only when traffic > 0 | Avoid `NaN` and misleading ratios during idle periods |
| Missing mandatory Counter | `(up == 1) unless on(job,instance) api_http_requests_total` with job selector | Isolate instrumentation failures from scrape failures |

Grafana handles **null/no data** differently depending on panel type and settings. Never enable **"null as zero" globally across a dashboard** without verifying each metric's semantics; it can paint a flat zero line whenever Prometheus loses data.

Right after startup, check **dashboard time range**, `scrape_interval`, `rate()` window, and `job/instance/route` labels. A Counter initialized at 0 immediately appears in instant selectors, while `rate()` graphs wait until enough scrape samples accumulate.

## 13. How Many Combinations Should You Pre-Initialize Without Exploding Cardinality?

Pre-initialization solves "no events yet, still need 0," yet applying it to **every conceivable combination** drives up cost sharply.

Suppose an API has:

| Label | Value Count |
| --- | ---: |
| `route` | 20 |
| `outcome` | 2 |
| `instance` | 12 |

If every route/outcome is initialized across all 12 instances:

```text
20 routes × 2 outcomes × 12 instances = 480 Counter series
```

This is an acceptable footprint when routes are **stable templates**, every instance actually serves them, and route-level error ratios are needed. Yet adding `user_id` with 100,000 values jumps to:

```text
20 × 2 × 12 × 100,000 = 48,000,000 series (theoretical ceiling)
```

That is completely unviable. Even without pre-initialization, `user_id` generates severe **series churn** as requests arrive. For classic histograms with `le`, series multiply further by bucket count; weigh carefully before pre-initializing every combination.

### Rules for Selecting Initialization Label Sets

1. **Initialize only business-meaningful combinations with finite value sets.** E.g., template `route` and `outcome` in `success/error`.
2. **Never initialize impossible combinations.** If a route supports only GET, do not pre-create a POST combination when `method` is a label.
3. **Never pre-create or emit children per `request_id`, `session_id`, `trace_id`, or dynamic URL.** Single-request investigation belongs in logs/traces.
4. **Pre-initialize only series governed by an "always present" contract.** For rare events or unstarted business workflows, leaving series absent can be more accurate.
5. **Measure series count and scraped samples post-deployment.** Use `prometheus_tsdb_head_series`, `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling`, and `scrape_series_added` to monitor load and churn.

To reduce series at the source, keep one **total Counter by outcome** always initialized, while leaving rare granular breakdowns to logs/traces. For example, `api_http_requests_total{outcome="error"}` with minimal labels suits service-wide alerts; add `route` only when per-route alerting/analysis is genuinely required.

## 14. Common Pitfalls and How to Fix Them

| Symptom | Possible Cause | How to Verify and Fix |
| --- | --- | --- |
| Error Counter missing before first error | Child for `error` label never created | Pre-initialize valid children via `labels(...)` or equivalent |
| Counter initialized, yet `rate()` still empty | Fewer than two samples in window | Check `up`, instant selector, widen window, or wait for more scrapes |
| `up=1` yet metric absent | Wrong name, unregistered, uninitialized, or dropped by metric relabeling | Inspect `/metrics` output and relabel rules |
| `up=0` yet error graph shows 0 | Unconditional `vector(0)` fallback or "null as zero" masking failure | Add dedicated availability panel; never force missing data to 0 |
| `up` missing for a target | Target dropped by discovery/relabeling or no longer tracked | Inspect Targets page, Service Discovery, and orchestrator |
| Error ratio shows `NaN` when idle | Dividing `0/0` | Compute only when denominator > 0; show N/A when idle |
| p95 latency shows 0 ms before first request | Interpreting histogram `count=0` as 0 percentile | Check `_count`/traffic before displaying p95 |
| TSDB series surge after pre-initialization | Created invalid label combinations or high-cardinality labels | Restrict static label set, initialize valid combinations only, measure load |
| "Last success" timestamp shows 1970 | Initialized timestamp to `0` before any run | Keep timestamp absent until success occurs; use a separate Counter for run counts |
| Recording rule keeps writing 0 when exporter dies | Fallback not anchored to live baseline metric | Anchor conditionally to live data and alert separately on missing metrics |

## 15. Practice Exercises

### Exercise A: Error Counter Never Incremented Yet

An application has 3 route templates (`/health`, `/orders`, `/payments`) and label `outcome="success"|"error"`. Prometheus scrapes every 15 seconds. Zero errors have occurred on `/payments`.

**Question:** When does `api_http_requests_total{route="/payments",outcome="error"}` return `0`, and when does it return empty?

**Answer:** If the app pre-created the child with those exact labels and Prometheus scraped cleanly, the selector returns a sample equal to 0. If the child was not initialized, was dropped by relabeling, or the target failed to scrape/went stale, the selector returns empty. An empty result alone never proves "zero errors."

### Exercise B: Monitoring a Nightly Batch Job

A newly deployed batch job has never succeeded yet. The team wants to display "successful runs = 0" and "last success timestamp."

**Sound design:** zero-initialize `batch_runs_total{result="success"}` (with valid labels); create `batch_last_success_timestamp_seconds` only once the batch actually succeeds. Before the first success, the timestamp remains "no data," never Unix epoch 0. Add separate rules monitoring schedule adherence and scrape health.

### Exercise C: Estimating Pre-Initialized Series

An API has 8 routes, two outcomes, and 4 instances, assuming every route/outcome is valid on every instance. How many Counter series exist before the first request if all combinations are pre-initialized?

**Answer:** `8 × 2 × 4 = 64 series`. If a `method` label with three methods is added yet each route supports only one method, the count stays 64 under that assumption—**it does not automatically become 192**. Count valid combinations, not products of independent label counts.

### Exercise D: Does the Fallback Hide Failures?

An error rate chart uses `sum(rate(errors_total[5m])) or vector(0)`. The target disconnects and `up=0` for 10 minutes, yet the error rate chart still reads 0.

**Answer:** Yes, it masks a collection failure. A `0` produced by `vector(0)` does not prove errors are zero. Separate scrape-failure alerting and avoid unconditional fallbacks; when a zero baseline is needed, anchor it to a business metric **that genuinely still has live data**.

### Exercise E: Does Initializing a Histogram Make p95 Valid?

A histogram already exports all bucket series, `count=0`, and `sum=0`, yet zero observations have occurred.

**Answer:** No. You can report count = 0, yet p95 is a quantile of **observations** and has no meaning with zero observed samples. Dashboards should display "No data/N/A" for p95 until observations arrive.

## 16. Metric Design Review Checklist

1. Is it documented **which metrics emit from startup** vs. **only after the first event**?
2. Does every `0` carry genuine business meaning rather than merely hiding "No data"?
3. Are finite-label Counters pre-initialized for required children at the source?
4. Have invalid label combinations, dynamic IDs, and high-cardinality values been excluded before pre-initialization?
5. For unmeasured Gauges and unoccurred event timestamps, are they left absent instead of emitting a fake 0?
6. For Histograms/Summaries, is `_count=0` clearly distinguished from "p95=0"?
7. Do `rate()` queries accumulate enough samples across the startup window?
8. Do dashboards and rules distinguish **0, absent, stale, scrape error, and missing target**?
9. If using an `or` fallback, does it borrow **labels from a valid baseline metric** without masking collection failures?
10. Are `up`, missing mandatory metric, and missing target alerts aligned with operational contracts?
11. Have zero-request, first-request, app restart, label change, and disconnect scenarios all been tested?
12. Have cardinality, scraped samples, scrape duration, and TSDB load been measured after initializing series?

In Prometheus operations, **initializing a Counter at 0 declares a known state**: "I am measuring this quantity and the current event count is 0." When the source cannot yet observe, has no meaningful measurement, or is failing, keep the signal **missing** and monitor the root cause separately. That distinction is what keeps PromQL, Grafana, and alerting rules truthful about system health.

### Official References

- [Prometheus – Metric types](https://prometheus.io/docs/concepts/metric_types/)
- [Prometheus – Instrumentation](https://prometheus.io/docs/practices/instrumentation/)
- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus – Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – Functions: absent and absent_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)

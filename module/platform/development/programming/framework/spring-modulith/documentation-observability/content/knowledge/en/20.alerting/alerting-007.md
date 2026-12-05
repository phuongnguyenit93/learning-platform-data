# Alerting on Rapid Metric Series Growth

> **Chapter:** Alerting  
> **Context:** Spring Modulith Documentation & Observability — detecting early time-series growth caused by high-cardinality metric labels, tracking metrics per application module, and alerting before Prometheus or the metrics backend becomes overloaded.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how a time series is uniquely identified by metric name and label set.
2. Distinguish **active series**, **series churn**, and **sample ingestion rate**.
3. Monitor Prometheus's current series count using `prometheus_tsdb_head_series` and TSDB statistics.
4. Use `scrape_series_added`, series-created counters, and PromQL to spot abnormal growth.
5. Create alerts for total series, growth rate, churn, and specific metrics.
6. Use module identifiers to scope investigations in a Spring Modulith application.
7. Recognize dangerous labels such as request ID, order ID, trace ID, dynamic URLs, and exception messages.
8. Reduce cardinality in instrumentation, metric relabeling, and scrape configs while preserving essential operational signals.

## 2. What Are Time Series and Cardinality?

Prometheus stores data as time series. Each series is identified by:

- A metric name, e.g., `module_invocations_seconds_count`.
- A set of label key-value pairs, e.g., `module_identifier="payments"` and `instance="shop-1:8080"`.

Two samples with the same metric name but a different label value belong to two distinct time series:

~~~text
http_requests_total{method="GET", route="/orders"}
http_requests_total{method="POST", route="/orders"}
http_requests_total{method="GET", route="/payments"}
~~~

**Cardinality** is the number of distinct series combinations created by a metric name and its label values. Changing even a single label creates a new series in Prometheus.

For example:

~~~text
http_requests_total{route="/orders/{id}", status="200"}
http_requests_total{route="/orders/{id}", status="500"}
~~~

If routes are normalized to `/orders/{id}`, the number of route values remains bounded. However, if raw URLs are recorded:

~~~text
http_requests_total{route="/orders/10001", status="200"}
http_requests_total{route="/orders/10002", status="200"}
http_requests_total{route="/orders/10003", status="200"}
~~~

then every order ID can create another series. In a system with many orders, series count grows continuously with traffic and time.

## 3. Why Does Rapid Series Growth Pose a Risk?

Every time series requires metadata, index entries, and storage structures. As cardinality grows:

- Prometheus needs more RAM to manage head series and indexes.
- WAL, head chunks, and block storage expand.
- Queries must scan more series, slowing down dashboards and alerts.
- Scraping, remote write, and metrics backends consume extra CPU and bandwidth.
- Metrics services may hit soft/hard limits or incur higher ingestion/active-series costs.

A dashboard may still render normally while cardinality is already rising rapidly. Therefore, alert on **series count and growth rate**, rather than waiting until queries time out or scrapes fail.

### 3.1. Cardinality Can Grow as the Product of Labels

Suppose a metric has:

- 5 modules.
- 4 HTTP methods.
- 6 status codes.
- 20 instances.

The maximum combinations across these dimensions is:

~~~text
5 × 4 × 6 × 20 = 2,400 series
~~~

If you add `order_id` with 100,000 values, the theoretical upper bound jumps into the hundreds of millions of combinations. In practice not every combination occurs, yet any unbounded label can still drive rapid series expansion.

With classic histograms, every label combination also spawns multiple bucket series plus `_sum` and `_count`. Thus histograms paired with high-cardinality labels multiply storage cost.

## 4. Distinguishing Active Series, Churn, and Sample Rate

These three signals are related, not interchangeable:

| Signal | What Does It Measure? | Common Metric/Source | What It Can Miss |
| --- | --- | --- | --- |
| **Active series** | Series currently tracked in the head block | `prometheus_tsdb_head_series` | Does not show how fast new series are created |
| **Series churn** | Rate of series creation and removal | `prometheus_tsdb_head_series_created_total`, `prometheus_tsdb_head_series_removed_total`, `scrape_series_added` | Total active series may look steady even during high churn |
| **Sample ingestion rate** | Samples ingested per second | `rate(prometheus_tsdb_head_samples_appended_total[5m])` | Many samples do not necessarily mean many new series |

For example, a `request_id` label constantly changes. Old series stop receiving samples while new series are created. Active series may hover around a steady level, while series churn is very high.

Conversely, a histogram with many buckets and label combinations can maintain many steady active series despite low churn.

## 5. Metrics to Monitor on Prometheus

Prometheus exposes helpful self-metrics:

| Metric | Type | Meaning |
| --- | --- | --- |
| `prometheus_tsdb_head_series` | Gauge | Number of series in the head block of a Prometheus instance |
| `prometheus_tsdb_head_series_created_total` | Counter | Total series created in the head |
| `prometheus_tsdb_head_series_removed_total` | Counter | Total series removed from the head |
| `prometheus_tsdb_head_samples_appended_total` | Counter | Total samples appended; may include a `type` label |
| `scrape_series_added` | Per-target Gauge | Estimated new series added during the latest scrape |
| `scrape_samples_scraped` | Per-target Gauge | Number of samples exposed by the target in the scrape |
| `scrape_samples_post_metric_relabeling` | Per-target Gauge | Samples remaining after metric relabeling |

`prometheus_tsdb_head_series` counts series in the head block of **a single Prometheus instance**. A series can remain counted in the head for some time after it stops receiving samples; do not interpret this gauge as the exact number of series receiving samples right now.

`scrape_series_added` estimates new series added for a target's scrape; it is helpful for finding a job/instance suddenly spawning many series. `scrape_samples_post_metric_relabeling` is the number of samples remaining after relabeling, **not the count of unique time series**.

Exact names and availability of self-metrics depend on Prometheus version and scrape setup. Check Prometheus's `/metrics` endpoint before putting them into alert rules.

## 6. Inspecting Cardinality Details via the TSDB Status API

When an alert fires, you need to know which metrics and labels contribute the most series. Prometheus provides an endpoint:

~~~bash
curl -G "http://localhost:9090/api/v1/status/tsdb" \
  --data-urlencode "limit=20"
~~~

The response may contain:

| Field | Meaning |
| --- | --- |
| `headStats.numSeries` | Total series in the head block |
| `seriesCountByMetricName` | Series count per metric name |
| `labelValueCountByLabelName` | Distinct value count per label name |
| `memoryInBytesByLabelName` | Total byte length of label values per label name |
| `seriesCountByLabelPair` | Series count per label key-value pair |

The `limit` parameter caps the number of items returned per stat group; by default the API returns a small initial subset. This endpoint is very effective for finding suspect metrics or labels after an alert.

This is a Prometheus administrative API. Do not expose status endpoints to the public internet; permit access only from operations networks or authorized administrators. Response schemas can vary by version, so check the API docs for your running Prometheus version.

## 7. PromQL for Viewing Totals and Growth Rates

### 7.1. Total Active Series

~~~promql
prometheus_tsdb_head_series
~~~

If scraping multiple Prometheus instances, display per instance:

~~~promql
prometheus_tsdb_head_series
~~~

Or aggregate by cluster if a `cluster` label is applied consistently:

~~~promql
sum by (cluster) (prometheus_tsdb_head_series)
~~~

Do not sum HA Prometheus replicas and compare the sum against a single-replica limit; clarify whether each threshold applies per instance or cluster-wide.

### 7.2. Series Added Over 10 Minutes

~~~promql
delta(prometheus_tsdb_head_series[10m])
~~~

`delta()` compares gauge values at the start and end of the window. A large positive result indicates active series grew during that window; negative results can appear when head series are evicted.

### 7.3. New Series Creation Rate

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

The unit is new series per second. This is the TSDB-side churn signal; if it spikes, inspect `scrape_series_added` to identify which target contributes many new series.

### 7.4. New Series by Scrape Target

~~~promql
max by (job, instance) (
  scrape_series_added
)
~~~

This expression reveals which target introduced the most new series in the latest scrape. You can use `topk(10, ...)` to list the top 10 targets:

~~~promql
topk(10, max by (job, instance) (scrape_series_added))
~~~

### 7.5. Sample Ingestion Rate

~~~promql
sum by (type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
~~~

This is the sample append rate, not the series creation rate. Use this panel to assess ingest load alongside active-series and churn panels.

## 8. Finding Metrics Creating Many Series

To count series by metric name:

~~~promql
topk(
  20,
  count by (__name__) ({__name__=~"module_.*"})
)
~~~

Replace the regex with the scope to inspect, such as `http_.*`, `jvm_.*`, or `.*` for all metrics. Querying the entire TSDB can be expensive because it scans the index; avoid running broad queries on every high-frequency dashboard refresh.

For frequently used queries, create a recording rule:

~~~yaml
groups:
  - name: metrics-cardinality
    interval: 1m
    rules:
      - record: active_series_per_metric:module
        expr: |
          label_replace(
            count by (__name__) ({__name__=~"module_.*"}),
            "metric", "$1", "__name__", "(.*)"
          )
~~~

The recording rule copies the metric name into a `metric` label, making per-metric alerting and dashboards easy. The `module_.*` scope is illustrative; adjust the regex to match actual series names after Micrometer normalizes meter names.

Then query:

~~~promql
active_series_per_metric:module
~~~

## 9. Finding Labels with Too Many Values

If you suspect a metric carries a dynamic label, count distinct values for that label:

~~~promql
count(
  count by (order_id) (
    http_server_requests_seconds_count
  )
)
~~~

The result is the number of distinct `order_id` values present in the selected metric. Replace `order_id` with the actual suspect label, such as `request_id`, `trace_id`, `customer_id`, or `uri`.

To see series count per label value:

~~~promql
topk(
  20,
  count by (order_id) (
    http_server_requests_seconds_count
  )
)
~~~

This query is only meaningful if the metric carries that label. On large TSDBs, prefer the TSDB Status API or a cardinality explorer for overall discovery; run per-metric PromQL only once you have narrowed the scope.

## 10. Alerting on Total Active Series

Example rule alerting when the Prometheus head exceeds 1.5 million series:

~~~yaml
groups:
  - name: prometheus-cardinality
    rules:
      - alert: PrometheusHeadSeriesHigh
        expr: prometheus_tsdb_head_series > 1500000
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus head series count is high"
          description: "Instance {{ $labels.instance }} currently has {{ $value }} active series."
~~~

The 1.5 million threshold is an example. No single active-series limit fits every Prometheus host: capacity depends on RAM, CPU, scrape interval, label counts, histogram buckets, retention, and query workload. Establish baselines and load-test to set warning/critical thresholds matching real capacity.

If your backend is Mimir or a managed metrics service, use that backend's active-series metrics and quotas/limits. `prometheus_tsdb_head_series` only describes the head block of the Prometheus instance exporting this metric; it does not automatically represent an entire remote backend.

## 11. Alerting on Sudden Growth and Series Churn

Even before total series breaches a limit, a deployment may trigger an abnormal surge. Add rate-based alerts:

~~~yaml
groups:
  - name: prometheus-cardinality-growth
    rules:
      - alert: PrometheusHeadSeriesGrowingFast
        expr: delta(prometheus_tsdb_head_series[10m]) > 10000
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Active series count is growing rapidly"
          description: "Head series increased by more than 10,000 in a 10-minute window."

      - alert: PrometheusSeriesChurnHigh
        expr: increase(prometheus_tsdb_head_series_created_total[10m]) > 20000
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus is creating many new series"
          description: "TSDB created more than 20,000 series in 10 minutes."

      - alert: ScrapeSeriesAddedHigh
        expr: max by (job, instance) (scrape_series_added) > 500
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "A scrape target is creating many new series"
          description: "Target {{ $labels.job }}/{{ $labels.instance }} added many series per scrape."
~~~

The thresholds of 10,000, 20,000, and 500 are illustrative values. Base them on your environment baseline and scrape interval. For systems where normal deployments temporarily create new series, use a longer `for` duration or exclude known rollout windows.

`PrometheusSeriesChurnHigh` is especially helpful when active series barely climbs while new series are continuously created—a classic sign of labels containing IDs or dynamic values.

## 12. Dedicated Alerts for Spring Modulith Metrics

In Spring Modulith, the default module entry observation uses the name `module.invocations`. Appropriate low-cardinality grouping keys are:

- `module.identifier`: technical identifier of the application module.
- `module.name`: display name of the module.
- `module.invocation-type`: invocation type, e.g., bean or event listener.

`module.method` is high-cardinality metadata. It is useful on spans to pinpoint specific methods, but should not be promoted to a metric tag.

Event publication metrics like `module.events.published` can also be grouped by module and event type. However, if a customizer attaches `orderId`, `customerId`, or per-event business values as metric tags, series count will scale with data volume.

### 12.1. Counting Series by Module

If Modulith series carry a `module_identifier` label, you can inspect series per module:

~~~promql
count by (module_identifier) (
  {__name__=~"module_.*", module_identifier!=""}
)
~~~

This query counts series belonging to metric names starting with `module_.*` by module identifier. It helps detect a module whose series count jumps abnormally after adding custom conventions or event metrics.

### 12.2. Alerting per Modulith Metric

After creating the `active_series_per_metric:module` recording rule from section 8:

~~~yaml
groups:
  - name: modulith-cardinality
    rules:
      - alert: ModulithMetricSeriesHigh
        expr: active_series_per_metric:module > 1000
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Modulith metric has many series"
          description: "Metric {{ $labels.metric }} currently has {{ $value }} series."
~~~

The 1,000 threshold is illustrative. A Timer histogram with multiple buckets across many modules and instances can legitimately have more series than a simple counter. Set separate budgets per metric family and expected module count.

## 13. Designing a Cardinality Dashboard

A dedicated cardinality monitoring dashboard should include these panels:

| Panel | Query/Source | Question |
| --- | --- | --- |
| Active head series | `prometheus_tsdb_head_series` | Is current total series approaching the limit? |
| Series growth 10m | `delta(prometheus_tsdb_head_series[10m])` | Is series count rising or falling? |
| Series created/sec | `rate(prometheus_tsdb_head_series_created_total[5m])` | Is churn increasing? |
| New series by target | `scrape_series_added` by job/instance | Which target is creating new series? |
| Series by metric | `active_series_per_metric:module` | Which metric contributes the most series? |
| Series by module | Query `count by (module_identifier)` | Which module's series count grew? |
| Samples/sec | `rate(prometheus_tsdb_head_samples_appended_total[5m])` | Is ingestion load increasing? |
| Label cardinality | `/api/v1/status/tsdb` | Which label name/value pairs look suspicious? |

Show both current values and trends over time. A top-metrics panel helps isolate the metric driving growth; a new-series-by-target panel isolates the recently changed exporter or application instance.

## 14. Preventing Cardinality Explosion in Instrumentation

The most durable solution is designing metric labels with finite value sets right at metric creation time.

| Avoid Putting in Metric Labels | Use Stable Dimensions Instead |
| --- | --- |
| `order_id` | Operation type or processing status |
| `customer_id`, email, user ID | `customer_tier` with a finite value set if truly needed |
| `trace_id`, `span_id`, request ID | Use trace/log correlation |
| Full URL with path parameters | Route template such as `/orders/{id}` |
| Exception message | Error category or bounded exception class set |
| Verbatim SQL query | Stable operation/repository name or query name |
| Timestamp, UUID, token | Do not use as labels |
| `module.method` | Use `module.identifier` and inspect methods in traces |

With Spring Modulith:

- Keep `module.identifier` as the primary dimension.
- Use `module.name` and `module.invocation-type` when grouping is needed.
- Do not customize observation conventions to inject methods, order IDs, or request data into low-cardinality tags.
- With `ModulithEventMetricsCustomizer`, add only tags with finite value domains; never turn per-event unique values directly into labels.
- If enabling histograms for `module.invocations`, calculate bucket count times label combinations to forecast series count.

## 15. Reducing Series in Prometheus via Metric Relabeling

If you must block an overly expensive metric family before ingestion, use `metric_relabel_configs`.

Example dropping unnecessary debug metrics:

~~~yaml
scrape_configs:
  - job_name: "shop-service"
    metrics_path: "/actuator/prometheus"
    static_configs:
      - targets: ["shop-service:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "debug_.*"
        action: drop
~~~

Metric relabeling applies at the final step before samples are ingested. It avoids storing unwanted series in Prometheus, but does not stop the exporter from creating the metrics or reduce network bytes transferred in the scrape response.

### 15.1. Be Careful with `labeldrop`

You can drop specific labels:

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: "request_id|trace_id|order_id"
~~~

Only do this after confirming series remain uniquely identified. Dropping a label can collapse two distinct series into the exact same label set, causing sample collisions or losing essential dimensions.

Prefer fixing instrumentation so inappropriate labels are never emitted. Metric relabeling is an ingest-layer safeguard, not a replacement for proper metric design.

## 16. Using Scrape Limits as Guardrails

Prometheus supports several per-scrape limits:

~~~yaml
scrape_configs:
  - job_name: "shop-service"
    metrics_path: "/actuator/prometheus"
    sample_limit: 50000
    label_limit: 30
    static_configs:
      - targets: ["shop-service:8080"]
~~~

- `sample_limit`: maximum samples accepted per scrape after metric relabeling.
- `label_limit`: maximum labels per sample.
- Label name/value length limits can also be configured depending on version.

**If `sample_limit` is exceeded, the entire scrape fails**; Prometheus does not merely drop the excess samples. Therefore monitor `up`, scrape errors, and `scrape_samples_post_metric_relabeling` whenever limits are enabled.

Sample limits and label limits act as circuit breakers when a target emits abnormal data. They do not reduce legitimate cardinality on their own and can cause target metrics to vanish if set too low.

## 17. Runbook When a Cardinality Alert Fires

When receiving an alert, follow this sequence:

1. **Determine scope:** is the alert on one Prometheus instance, the whole cluster, or a remote metrics backend?
2. **Identify growth type:** is active series rising, churn rising, or sample ingestion rate rising?
3. **Find the target:** check `scrape_series_added` by `job` and `instance`.
4. **Find the metric:** check `seriesCountByMetricName` in the TSDB Status API or per-metric recording rules.
5. **Find the label:** inspect `labelValueCountByLabelName`, `memoryInBytesByLabelName`, and `seriesCountByLabelPair`.
6. **Correlate changes:** inspect recent deployments, instrumentation edits, exporter versions, histogram buckets, or metric relabeling changes.
7. **Spot dynamic values:** look for request IDs, full URLs, trace IDs, customer IDs, exception messages, or event-specific values.
8. **Fix at the source:** normalize routes, remove unbounded labels, cap value sets, or trim unnecessary buckets/dimensions.
9. **Apply temporary ingest safeguards if needed:** tested metric relabeling, avoiding label drops that collide series.
10. **Verify:** monitor active series, series creation rate, scrape health, and query latency after the fix.

Do not merely add RAM or raise quotas to absorb a poorly designed label. If every request spawns a new series, larger resources only delay the inevitable overload.

## 18. Practice Lab: Simulating Label Explosion in Module Metrics

**Scenario:** A Spring Modulith application has `orders`, `payments`, and `inventory` modules. An instrumentation change accidentally adds `order_id` to the `orders` module Timer metric.

Steps:

1. Run Prometheus scraping the application and record the baseline `prometheus_tsdb_head_series`.
2. Send steady requests and observe `module.invocations` along with `module_identifier`, `module_name`, and `module_invocation_type` labels.
3. In a test environment, create an illustrative metric carrying an `order_id` label receiving a new value per request.
4. Send many requests with distinct order IDs; watch `scrape_series_added` and `prometheus_tsdb_head_series_created_total`.
5. Use `/api/v1/status/tsdb?limit=20` to pinpoint the metric and label with rising cardinality.
6. Compare active series against series churn; observe continuous series creation and eviction.
7. Remove `order_id` from metric labels, keeping the ID in logs or traces for per-order investigation.
8. Re-check active series count and series creation rate after the fix.
9. Create alert rules for total active series, growth, and per-metric series.
10. Test `sample_limit` in the lab environment and verify scrape failure alerts; remove the test limit afterward if unsuitable.

Sample results table:

| Indicator | Before Change | With `order_id` Label | After Fix |
| --- | --- | --- | --- |
| Active series | Baseline recorded | Grows with requests or churn | Returns to steady level |
| Series created rate | Low/steady | Rapidly increases | Drops |
| `scrape_series_added` | Low | Spikes on orders target | Drops |
| Series by metric | Baseline recorded | Orders Timer metric grows | Drops |
| Module dimensions | Finite identifiers | Unbounded order ID added | Only finite dimensions remain |
| Scrape health | Normal | Risk of hitting limit | Normal |

**Completion criteria:** distinguish active series, churn, and sample rate; identify the offending metric/label; configure both global and per-metric alerts; fix instrumentation to keep module dimensions bounded.

## 19. Key Takeaways

A cardinality alerting workflow should monitor three layers:

~~~text
ACTIVE SERIES
  prometheus_tsdb_head_series
  → Total series currently held in head

SERIES GROWTH / CHURN
  head_series_created_total
  scrape_series_added
  → Where are new series created and how fast?

METRIC / LABEL BREAKDOWN
  /api/v1/status/tsdb
  recording rules + PromQL
  → Which metric or label is driving growth?
~~~

With Spring Modulith, `module.identifier`, `module.name`, and `module.invocation-type` are appropriate low-cardinality dimensions for grouping metrics. `module.method` and per-request identifiers belong in traces and logs. When series grow rapidly, locate the generating metric and label before increasing resources or quotas.

### References

- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/) — metric names, labels, and time-series identity.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/) — avoiding high-cardinality labels like user IDs/emails.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/) — `scrape_series_added`, `scrape_samples_scraped`, and `scrape_samples_post_metric_relabeling`.
- [Prometheus — HTTP API: TSDB Stats](https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-stats) — head series, series by metric, label value counts, and memory by label.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `metric_relabel_configs`, `sample_limit`, and `label_limit`.
- [Grafana — Examples of high-cardinality alerts](https://grafana.com/docs/grafana/latest/alerting/examples/high-cardinality-alerts/) — active series, series growth, and high ingestion rate alerts.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html) — module observation keys and event publication metrics.
- [Spring Modulith — ModulithObservations.LowKeys API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.LowKeys.html) — low-cardinality keys of module entry observations.
- [Spring Modulith — ModulithObservations.HighKeys API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/observability/ModulithObservations.HighKeys.html) — high-cardinality metadata such as `module.method`.

> **Version Note:** Prometheus self-metrics, the TSDB Status API, and scrape limits can vary across versions. Normalized series names also depend on the Micrometer registry. Inspect `/metrics`, `/api/v1/status/tsdb`, and `/actuator/prometheus` on your actual system before deploying alert rules. This lesson was authored in STEP 4; technical Content QA belongs to a separate step.

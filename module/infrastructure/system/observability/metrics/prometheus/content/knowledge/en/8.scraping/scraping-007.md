# Reading up, scrape_duration_seconds, and Sample Counts per Scrape

## Lesson Objectives

A `/metrics` endpoint can return HTTP 200 while Prometheus still marks the scrape as failed due to an invalid payload or exceeding ingestion limits. Conversely, Prometheus can scrape successfully while all business metrics have been dropped by a relabeling rule. To tell these situations apart, operators must inspect the **self-generated scrape metrics** produced by Prometheus.

This lesson belongs to the **Scraping** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module: spanning the scrape model, discovery, relabeling, PromQL, alerting, TSDB storage, and Grafana. The core signals are:

- `up`: whether the target scrape succeeded (`1`) or failed (`0`).
- `scrape_duration_seconds`: duration of a scrape, measured in seconds.
- `scrape_samples_scraped`: number of samples exposed by the target in the scrape.
- `scrape_samples_post_metric_relabeling`: number of samples remaining after metric relabeling.
- `scrape_series_added`: approximate number of new series added in the scrape.

After this lesson, you will be able to read these five signals by `job` and `instance`; identify scrapes approaching timeout, drops in sample counts, data loss caused by metric relabeling, targets disappearing from discovery, and cardinality growth risks; and build dashboards and alerts to monitor the **telemetry collection path**.

## 1. Where Do Scrape Metrics Originate?

Prometheus organizes targets by **job** and **instance**. For example, job `payment-api` has two replicas `payment-api-a:8080` and `payment-api-b:8080`. After discovery and target relabeling, Prometheus runs a scrape loop for each target. In each scrape, the server sends an HTTP request, receives metrics, parses them, applies metric relabeling, and ingests accepted samples into the TSDB.

~~~mermaid
flowchart LR
    SD["Discovery / static_configs"] --> TR["Target relabeling"]
    TR --> SC["HTTP scrape /metrics"]
    SC --> PARSE["Parse and validate samples"]
    PARSE --> MR["Metric relabeling"]
    MR --> TSDB["Application metrics TSDB"]
    PARSE --> META["Scrape process statistics"]
    MR --> META
    META --> TSDB
    TSDB --> Q["PromQL → Grafana / Alert rules"]
~~~

**Important:** metrics such as `up`, `scrape_duration_seconds`, and `scrape_samples_scraped` are **generated automatically by Prometheus**—the application does not need to instrument them. They belong to series identified by target labels. Example of a successful scrape:

~~~text
up{job="payment-api",instance="payment-api-a:8080"} 1
scrape_duration_seconds{job="payment-api",instance="payment-api-a:8080"} 0.42
scrape_samples_scraped{job="payment-api",instance="payment-api-a:8080"} 2400
scrape_samples_post_metric_relabeling{job="payment-api",instance="payment-api-a:8080"} 1700
scrape_series_added{job="payment-api",instance="payment-api-a:8080"} 18
~~~

These are **hypothetical numbers**, not output from a specific system. A metric sample **does not equal** one HTTP request, one event, or one transaction. A counter can increment thousands of times between two scrapes and still be emitted as a single sample.

| Label | Meaning | Example |
|---|---|---|
| `job` | Scrape job name defined by `job_name` | `payment-api` |
| `instance` | Target identifier label, by default usually the `host:port` address | `payment-api-a:8080` |
| `service`, `environment`, `region` | Labels added via configuration, discovery, or relabeling | `payment-api`, `prod`, `ap-southeast-1` |

The `instance` label can be rewritten by relabeling, so when investigating, always check the actual target URL on the **Targets** page rather than assuming this label is always a real hostname.

## 2. Reading `up`: Did the Scrape Succeed?

### 2.1. Distinguishing `1`, `0`, and No Data

`up` is a binary gauge:

| Status | Interpretation | What not to infer |
|---|---|---|
| `up=1` | Prometheus scraped and processed the target's data **successfully** | The business API is definitely healthy with no 5xx errors or high latency |
| `up=0` | The scrape **failed** | The whole service is down or the issue is definitely at the network layer |
| **No `up` series** | No series matches the selector at query time | Equivalent to `up=0` |

Scrape failures can stem from DNS, TCP, TLS, authentication, HTTP response codes, `Content-Type`, payload parsing, timeouts, duplicate series, or sample/label limits. An HTTP 200 does not guarantee success if Prometheus fails to parse or ingest the data as required.

Conversely, `up=1` can still accompany zero samples after metric relabeling. That means the scrape succeeded, while the application samples were filtered out.

### 2.2. PromQL by Target and Job

~~~promql
# Inspect target status.
up{job="payment-api"}
~~~

~~~promql
# Keep only failing targets.
up{job="payment-api"} == 0
~~~

~~~promql
# Number of targets with up=1 at query time.
sum by (job) (up{job="payment-api"})
~~~

~~~promql
# Number of targets currently having an up series.
count by (job) (up{job="payment-api"})
~~~

Proportion of targets scraping successfully:

~~~promql
sum by (job) (up{job="payment-api"})
/
count by (job) (up{job="payment-api"})
~~~

For example, with 4 targets, 3 UP and 1 DOWN, the ratio is `3/4 = 75%`. However, if the DOWN target **disappears from discovery**, the counted target denominator drops from 4 to 3 and the ratio suddenly becomes 100%. Therefore, this ratio **does not replace** comparing against the expected replica/target count from inventory.

### 2.3. Target DOWN and Disappeared Target Are Two Different Situations

~~~promql
# Target exists in the scrape loop, but the scrape failed.
up{job="payment-api"} == 0
~~~

~~~promql
# No up series exists for the job at all.
absent(up{job="payment-api"})
~~~

`absent()` helps detect **the entire job having no series**; it does not tell you a single instance vanished while other instances remain. Use a full selector for a fixed instance, or an inventory/reconciliation source to compare expected targets against discovered targets.

A target dropped by `relabel_configs` **before scraping** will not have a scrape loop continually emitting `up=0` for it. When a target vanishes from service discovery, old data can become stale and disappear from instant queries. Having no series is different from having a value of `0`.

### 2.4. Scrape Success History

~~~promql
avg_over_time(up{job="payment-api"}[30m])
~~~

Since `up` takes values 0 or 1, its time average approximates the proportion of **recorded scrapes that succeeded** within the 30-minute window. This metric **does not** directly represent application availability:

- It does not count times when **no samples exist**, such as failed scrapes if absent or stopped.
- If Prometheus itself stops, it cannot write `up=0` for its own downtime.
- A target returning metrics cleanly does not prove business requests succeed.

For user-facing availability, supplement with blackbox probes or application error/latency metrics.

## 3. Reading `scrape_duration_seconds`: How Long Did a Scrape Take?

`scrape_duration_seconds` is a gauge measuring **the duration of a single scrape** in **seconds**. It is distinct from business API response latency. A value of `0.42` means the scrape took around **420 ms**; `8.5` means it took **8.5 seconds**.

Example configuration:

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
~~~

`scrape_interval` is the scrape scheduling period; `scrape_timeout` is the deadline for each scrape and must not exceed the interval. When scrapes frequently approach the timeout, slow networks, expensive exporter metric computations, or oversized payloads can cause failures.

### 3.1. Querying Duration

~~~promql
scrape_duration_seconds{job="payment-api"}
~~~

~~~promql
max_over_time(scrape_duration_seconds{job="payment-api"}[15m])
~~~

~~~promql
avg_over_time(scrape_duration_seconds{job="payment-api"}[15m])
~~~

~~~promql
max by (job) (scrape_duration_seconds{job="payment-api"})
~~~

These queries return, respectively, the latest duration, maximum duration over 15 minutes, 15-minute average, and the highest duration among targets in the job (after aggregation). Never use `rate(scrape_duration_seconds[5m])` to compute "average scrape time": duration fluctuates up and down across scrapes and is not a counter.

### 3.2. Comparing Against `scrape_timeout_seconds`

When `extra_scrape_metrics: true` is enabled on supporting Prometheus versions, the server also emits the `scrape_timeout_seconds` gauge and related limit metrics:

~~~yaml
scrape_configs:
  - job_name: payment-api
    scrape_interval: 15s
    scrape_timeout: 10s
    extra_scrape_metrics: true
    static_configs:
      - targets: ["payment-api-a:8080"]
~~~

Timeout budget utilization ratio:

~~~promql
scrape_duration_seconds{job="payment-api"}
/
scrape_timeout_seconds{job="payment-api"}
~~~

If duration = 8.5 seconds and timeout = 10 seconds, the ratio is `0.85`, or **85%**. Query to find targets that succeeded yet came close to timing out:

~~~promql
(
  scrape_duration_seconds{job="payment-api"}
  /
  scrape_timeout_seconds{job="payment-api"}
) > 0.8
and on (job, instance)
  (up{job="payment-api"} == 1)
~~~

The `up==1` condition keeps only successful scrapes. Keep a separate `up==0` alert because targets that already timed out may not match or may need separate alerting. `extra_scrape_metrics` is an optional setting: if `scrape_timeout_seconds` is missing, check version and config rather than interpreting it as a 0-second timeout.

## 4. Reading Sample Counts Before and After Metric Relabeling

### 4.1. `scrape_samples_scraped`: Exposed Samples

`scrape_samples_scraped` reports how many samples the target exposed during a scrape. A sample is a metric value at scrape time, **not a request or business transaction**.

~~~text
scrape_samples_scraped{job="payment-api",instance="payment-api-a:8080"} 2400
~~~

How to read it: the endpoint emitted 2,400 samples on the recorded scrape. This number can change when the application adds metrics, histogram buckets, new label sets, or upgrades exporter/client libraries. A request counter may increment thousands of times between scrapes yet still contribute a single sample per scrape.

### 4.2. `scrape_samples_post_metric_relabeling`: Remaining Samples

`scrape_samples_post_metric_relabeling` counts samples remaining after executing `metric_relabel_configs`. For example:

~~~text
scrape_samples_scraped{job="payment-api",instance="payment-api-a:8080"} 2400
scrape_samples_post_metric_relabeling{job="payment-api",instance="payment-api-a:8080"} 1700
~~~

You can deduce roughly **700 samples were dropped**, leaving a retention ratio of **1,700/2,400 ≈ 70.8%**. A 70.8% ratio is not automatically an error: debug metrics might be dropped intentionally. However, if the ratio plunges after a deploy, inspect changes to drop rules.

These two metrics describe the scrape stage before/after relabeling. They **do not by themselves prove all samples were durably written to the TSDB** or delivered to remote storage. Ingestion errors, sample limits, and remote write errors must be checked separately.

### 4.3. PromQL Comparison Queries

~~~promql
scrape_samples_scraped{job="payment-api"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="payment-api"}
~~~

Difference per target:

~~~promql
scrape_samples_scraped{job="payment-api"}
-
scrape_samples_post_metric_relabeling{job="payment-api"}
~~~

Retention ratio, only for targets that scraped cleanly with positive input samples:

~~~promql
(
  scrape_samples_post_metric_relabeling{job="payment-api"}
  /
  scrape_samples_scraped{job="payment-api"}
)
and on (job, instance)
  (scrape_samples_scraped{job="payment-api"} > 0)
and on (job, instance)
  (up{job="payment-api"} == 1)
~~~

Checking input samples > 0 avoids dividing by 0, which yields `NaN`. Checking `up==1` avoids treating statistics from a failed scrape as complete results.

Total post-relabeling samples across active targets in the job:

~~~promql
sum by (job) (
  scrape_samples_post_metric_relabeling{job="payment-api"}
)
~~~

This is a **snapshot sum of the latest scrape**, not a cumulative counter of ingested data. If the target count drops, the sum decreases even if remaining targets did not change. Check it alongside `count by(job)(up)` so you do not mistake replica scaling for metric count changes.

### 4.4. Example Effect of Metric Relabeling

~~~yaml
scrape_configs:
  - job_name: payment-api
    scrape_interval: 15s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - "payment-api-a:8080"
          - "payment-api-b:8080"
        labels:
          service: payment-api
          environment: staging

    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "payment_debug_.*"
        action: drop
~~~

With the earlier example of 2,400 samples before and 1,700 after, **there could be** 700 samples matching `payment_debug_.*` that got dropped. Counts alone do not reveal which metric names were dropped; inspect the running configuration.

| Mechanism | When applied | Effect |
|---|---|---|
| `relabel_configs` | After discovery, before scrape | Alters labels/address or drops the target completely |
| `metric_relabel_configs` | After scrape, before ingest | Alters labels or drops samples from the endpoint |
| Instrumentation/exporter | Before serving `/metrics` | Determines which samples are emitted |
| `sample_limit` | On sample count after metric relabeling | If exceeded, **the entire scrape fails** |

Metric relabeling happens **after downloading the payload**, so dropping 700 samples lowers ingested volume yet **does not reduce application metric-generation work or response bandwidth**. To cut source overhead, update instrumentation or the exporter. Self-generated Prometheus metrics such as `up` are not filtered by `metric_relabel_configs` like endpoint-emitted samples.

### 4.5. When Are Sample Count Changes Normal?

- Releases adding/removing metrics or changing histogram buckets.
- Replica scale-up/scale-down, shifting job totals even while per-target counts stay stable.
- Traffic exercising new label combinations for the first time.
- Exporters enabling/disabling collectors, upgrading versions, or changing relabel configs.
- Scrape failures causing counts not to reflect normal valid payloads.

`up=1` with `scrape_samples_post_metric_relabeling=0` warrants investigation: the endpoint may have emitted samples that were all dropped. Yet `up=1` with `scrape_samples_scraped=0` can also be valid if an endpoint intentionally has no active metrics yet.

## 5. Reading `scrape_series_added` and Cardinality

`scrape_series_added` is the **approximate number of new series added in a single scrape**, not total active series.

~~~text
scrape_series_added{job="payment-api",instance="payment-api-a:8080"} 18
~~~

If this number stays persistently high, the application may be creating distinct label sets per event. Example to avoid:

~~~text
http_requests_total{route="/pay",request_id="req-001"} 1
http_requests_total{route="/pay",request_id="req-002"} 1
~~~

Each `request_id` creates a separate series. Never put `request_id`, `transaction_id`, `user_id`, emails, URLs with raw IDs, or dynamic error messages into labels. Instead, use bounded dimensions such as `method`, `provider`, `status_code`, and route templates.

~~~promql
scrape_series_added{job="payment-api"}
~~~

~~~promql
max_over_time(scrape_series_added{job="payment-api"}[30m])
~~~

This metric **is not an increasing counter**; never use `rate(scrape_series_added[5m])` to compute new series/second. When investigating TSDB pressure, inspect `prometheus_tsdb_head_series`, head series created/removed metrics, label sets, target counts, and bucket counts together.

## 6. Extra Metrics on Scrape Limits

With `extra_scrape_metrics: true`, supporting Prometheus versions can generate:

| Metric | Meaning | Things to watch |
|---|---|---|
| `scrape_timeout_seconds` | Target timeout threshold in seconds | Compare with duration |
| `scrape_sample_limit` | Sample threshold after metric relabeling | `0` means no limit is set |
| `scrape_body_size_bytes` | Uncompressed response byte size | Special sentinel values on errors |

Example:

~~~yaml
scrape_configs:
  - job_name: payment-api
    scrape_interval: 15s
    scrape_timeout: 10s
    sample_limit: 4000
    extra_scrape_metrics: true
    static_configs:
      - targets: ["payment-api-a:8080"]
~~~

Sample limit utilization only for targets **with a positive limit configured**:

~~~promql
scrape_samples_post_metric_relabeling{job="payment-api"}
/
(scrape_sample_limit{job="payment-api"} > 0)
~~~

If the sample limit is 4,000 and post-relabel samples are 3,600, utilization is **90%**. Avoid dividing directly by 0 because unlimited targets would produce `+Inf`/`NaN`, making charts confusing.

When post-relabel samples **exceed `sample_limit`**, the entire scrape is marked **failed**, even if the HTTP endpoint returned 200. Other limits such as `body_size_limit`, `label_limit`, or label length limits can also force `up=0`.

According to Prometheus documentation, `scrape_body_size_bytes` shows the uncompressed response size on success. If a scrape fails due to `body_size_limit`, the value may be **-1**; for other scrape failures, it may be **0**. Do not interpret every `0` or `-1` as a small valid response.

**Version compatibility:** Older docs may describe an `extra-scrape-metrics` CLI flag, whereas newer configs offer the `extra_scrape_metrics` option globally or per job. Verify with `promtool check config` for **the exact version running** before deploying.

## 7. Reading an Actual Scrape: Putting the Metrics Together

Suppose job `payment-api` has two targets, 15s interval, 10s timeout. The table shows **illustrative figures** at one point in time:

| Metric | Instance A | Instance B |
|---|---:|---:|
| `up` | 1 | 0 |
| `scrape_duration_seconds` | 0.42 | 10.00 |
| `scrape_samples_scraped` | 2,400 | 0 |
| `scrape_samples_post_metric_relabeling` | 1,700 | 0 |
| `scrape_series_added` | 18 | 0 |
| `scrape_timeout_seconds` | 10 | 10 |

**Instance A:** Scrape succeeded in 420 ms, with 2,400 input samples and 1,700 post-relabel samples (difference of 700). Estimated 18 new series; check the time series over time to tell whether that was startup warm-up or continuous churn.

**Instance B:** `up=0` and a 10-second duration suggest a timeout, though that alone is not conclusive. Sample counts of 0 here **do not prove the exporter truly has no metrics**: the scrape failed. Open **Targets → Last Error** and check networking and the exporter.

Nor can this table prove the service handled 1,700 requests or that API availability is 50%. These are **collection pipeline** metrics, not end-user application metrics.

### 7.1. Symptom Matrix

| Symptom | Hypothesis to check | Next evidence |
|---|---|---|
| `up=0`, duration near timeout | Slow exporter, network timeout, huge response | Target `Last Error`, logs, response generation time |
| `up=0`, very short duration | DNS, connection refused, TLS, auth, HTTP status, parse error | HTTP code, headers, parser/transport error |
| `up=1`, scraped > 0, post = 0 | Metric relabeling dropped all samples | `metric_relabel_configs` rules and `/metrics` output |
| `up=1`, scraped = 0 | Valid endpoint with no metrics yet or specialized exporter design | Response content and metric contract |
| Post-relabeled drops sharply | Drop rule changed, metrics removed, target changed | Deployment diff, raw samples, target count |
| `scrape_series_added` persistently high | Dynamic labels, series churn, cardinality growth | Label sets and TSDB head series |
| `up` series disappears | Discovery changed, target dropped, or Prometheus/query issue | Target discovery, relabeling, Prometheus status |
| `up=1` yet SLO alert has no data | Metric renamed, missing labels, dropped by relabeling | Query raw metric and rules |

### 7.2. Why Does HTTP 200 Not Prove Scrape Success?

The HTTP connection may succeed while the metrics payload is invalid, lacks a required `Content-Type`, contains duplicate series, or violates `sample_limit`/label limits. Prometheus must finish parsing and processing per configuration before `up` becomes 1.

When investigating, open **Status → Targets**, check **Last Scrape**, **Scrape Duration**, and **Last Error**, then fetch the endpoint from **Prometheus's network environment**. A `curl` from a laptop may work while the Prometheus container/Pod fails to reach the target due to DNS, firewalls, or network policies.

## 8. Designing a PromQL Dashboard for Scrape Health

An effective Grafana dashboard should include these panels:

| Panel | PromQL | Unit / interpretation |
|---|---|---|
| Scrape health | `up{job="payment-api"}` | 0/1 per target |
| Present targets | `count(up{job="payment-api"})` | Target count |
| Healthy scraped targets | `sum(up{job="payment-api"})` | Target count |
| Current duration | `scrape_duration_seconds{job="payment-api"}` | Seconds |
| 15m max duration | `max_over_time(scrape_duration_seconds{job="payment-api"}[15m])` | Seconds |
| Exposed samples | `scrape_samples_scraped{job="payment-api"}` | Samples/scrape |
| Post-relabeling samples | `scrape_samples_post_metric_relabeling{job="payment-api"}` | Samples/scrape |
| Estimated new series | `scrape_series_added{job="payment-api"}` | New series/scrape |

Configuring legends such as `{{job}} / {{instance}}` identifies each target. Display duration in seconds (or convert to milliseconds in the panel) and sample counts as **samples per scrape**. Do not label the unit as samples/s unless you have actually converted it into a rate.

If Grafana allows mapping `No data` to `0`, use that carefully. **Missing series** differs from `up=0`; turning both into 0 hides discovery failures or a stopped monitoring server.

### 8.1. Estimating Daily Data Volume

Suppose one target produces roughly **1,700 samples after metric relabeling** every **15 seconds** and always scrapes cleanly. The theoretical daily sample volume for **application metrics** is:

\[
N_{\mathrm{day}}
\approx 1700\times \frac{86\,400}{15}
=9\,792\,000\ \mathrm{samples/day/target}.
\]

This figure **excludes self-generated metrics**, missed scrapes, staleness markers, series count fluctuations, retention, or TSDB compression. Yet it illustrates how adding a few hundred samples per scrape adds millions of samples per day once multiplied across targets and operating time.

## 9. Alerting Rules for Scrape Health and Data Quality

The rules below are **reference templates** for job `payment-api`. Adjust `for` durations and thresholds to match your real baseline.

~~~yaml
groups:
  - name: payment-scrape-health
    interval: 30s
    rules:
      - alert: PaymentAPIScrapeFailed
        expr: up{job="payment-api"} == 0
        for: 2m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Cannot scrape {{ $labels.instance }}"
          description: "Check DNS, HTTP/TLS, timeout, parser, and scrape limits."

      - alert: PaymentAPIScrapeNearTimeout
        expr: |
          (
            scrape_duration_seconds{job="payment-api"}
            /
            scrape_timeout_seconds{job="payment-api"}
          ) > 0.8
          and on (job, instance)
          (up{job="payment-api"} == 1)
        for: 5m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Scrape for {{ $labels.instance }} is using >80% of timeout"

      - alert: PaymentAPIMetricsFilteredToZero
        expr: |
          (scrape_samples_post_metric_relabeling{job="payment-api"} == 0)
          and on (job, instance)
          (scrape_samples_scraped{job="payment-api"} > 0)
          and on (job, instance)
          (up{job="payment-api"} == 1)
        for: 5m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Scrape succeeded but zero samples remained after relabeling"
~~~

How to interpret them:

- `PaymentAPIScrapeNearTimeout` requires `extra_scrape_metrics: true` so `scrape_timeout_seconds` exists.
- `PaymentAPIMetricsFilteredToZero` should only be enabled for jobs **expected to always keep samples** after relabeling.
- `for: 2m` requires the condition to persist continuously long enough before firing.
- Scrape failure alerts do not catch **all cases where a target disappears** from service discovery.

Alerting when an entire job has no series left:

~~~yaml
# Place this snippet under groups[].rules in an actual rule file.
- alert: PaymentAPIJobAbsent
  expr: absent(up{job="payment-api"})
  for: 5m
  labels:
    severity: critical
    team: platform
  annotations:
    summary: "No targets visible for job payment-api"
~~~

Note: `absent(up{job="payment-api"})` only catches **the entire job being absent**. If 1 out of 3 replicas disappears, you need an expected replica/target count source or an instance-specific selector.

Validate syntax:

~~~bash
promtool check config prometheus.yml
promtool check rules payment-scrape-health.rules.yml
~~~

After loading rules, check `/api/v1/rules`, `/api/v1/alerts`, live data, and Alertmanager routing. Clean rule parsing does not guarantee alerts evaluate as expected in every edge case.

## 10. Workflow for Investigating Missing or Wrong Data

When a Prometheus/Grafana dashboard suddenly shows gaps, follow these steps in order:

1. **Does the target exist?** Check `up{job="...",instance="..."}`. If no series exists, check discovery and target relabeling. If `up=0`, move to the next step.
2. **What error did Prometheus record?** Open the Targets page or `/api/v1/targets`, read `lastError`, `lastScrape`, and logs. Never guess the cause from `up` alone.
3. **Check connectivity from where Prometheus runs.** Verify hostname, port, `metrics_path`, HTTP scheme, auth, TLS, `Content-Type`, and parse errors; run requests from the container/Pod or equivalent network environment.
4. **Is duration near timeout?** Check `scrape_duration_seconds` and `scrape_timeout_seconds`; measure response size and exporter processing time.
5. **How many samples were filtered?** Compare `scrape_samples_scraped` and `scrape_samples_post_metric_relabeling`; review the metric contract and `metric_relabel_configs`.
6. **Are series growing abnormally?** Check `scrape_series_added`, head series, dynamic labels, histogram buckets, and target counts.
7. **Are the query/rule/panel right?** Check raw metrics, PromQL selectors, recording/alerting rules, Grafana datasource, and time range. Separate collection issues from dashboard issues.

Common failure scenarios:

| Failure | Symptom | Remediation |
|---|---|---|
| Misused `localhost` across containers | `up=0`, connection refused | Use service DNS and the appropriate network |
| Exporter computes metrics too slowly | Duration near timeout | Optimize exporter, cache heavy queries, review scrape interval and timeout |
| Drop regex too broad | `up=1` yet post count is low or 0 | Review and fix metric relabeling |
| Exceeded sample limit | HTTP may be 200 yet `up=0` | Reduce series/labels; adjust limit based on capacity budget |
| Target disappeared | `up` series vanished from instant queries | Check discovery/relabeling and inventory |
| Rapid TSDB growth | `scrape_series_added` persistently high | Remove labels containing IDs or dynamic values |
| Panel shows green with no data | No data mapped to 0 | Separate absent, 0, and `NaN` in dashboards |
| `up=1`, 5xx requests rising | Scraping works while app fails | Add error/latency metrics and blackbox/SLO checks |

## 11. Self-Check Exercises

### Exercise A — Calculate Dropped Samples

~~~text
up{job="checkout",instance="a:8080"} 1
scrape_duration_seconds{job="checkout",instance="a:8080"} 0.25
scrape_samples_scraped{job="checkout",instance="a:8080"} 1200
scrape_samples_post_metric_relabeling{job="checkout",instance="a:8080"} 900
scrape_series_added{job="checkout",instance="a:8080"} 3
~~~

**Task:** Calculate dropped samples, retention ratio, and explain whether processed request count can be inferred.

**Solution:** 1,200 − 900 = **300 samples**, retention ratio 900/1,200 = **75%**. Request count cannot be inferred. `scrape_series_added=3` is the approximate count of new series, not request count.

### Exercise B — Two Targets with `up=0`

Target A has `scrape_duration_seconds=9.98`, target B has duration `0.03`; both have a 10-second timeout.

**Solution:** A is a likely timeout suspect, whereas B likely hit a fast error such as DNS, connection refused, TLS, or parse failure; duration alone is not proof. Check **Last Error** on each target to confirm the cause.

### Exercise C — UP Target Ratio Rises When a Replica Vanishes

Before deploy: `sum(up)=3` and `count(up)=4`. After deploy: one DOWN target was removed from discovery, so `sum(up)=3` and `count(up)=3`.

**Solution:** The ratio jumped from 75% to 100% because **the denominator shrank**. Check expected replica count and target discovery—do not conclude the incident resolved itself.

### Exercise D — Approaching Timeout

A target has `scrape_duration_seconds=8.3` and `scrape_timeout_seconds=10`. Compute the ratio and write an expression matching targets above 80%.

~~~promql
(
  scrape_duration_seconds{job="checkout"}
  /
  scrape_timeout_seconds{job="checkout"}
) > 0.8
~~~

**Solution:** 8.3/10 = **0.83**, so the target matches. `scrape_timeout_seconds` must be enabled via `extra_scrape_metrics` on supporting versions.

### Exercise E — Label Causing Churn

After a release, `scrape_series_added` stays high and TSDB head series grow. A counter carries a `transaction_id` label.

**Solution:** Change instrumentation to keep bounded labels like `provider`, `result`, and `method`. Use access-controlled logs/traces to look up individual transaction IDs. Re-check series added and head series afterward.

## 12. Pre-Production Checklist

- [ ] Dashboards broken down by `job`/`instance` for `up`, duration, pre/post-relabeling sample counts, and `scrape_series_added`.
- [ ] Alerts for `up=0` and absent targets/jobs designed against expected inventory.
- [ ] Not confusing `up=1` with healthy applications; dedicated error/latency SLO metrics exist.
- [ ] `scrape_interval`/`scrape_timeout` match exporter cost and monitoring sensitivity.
- [ ] Divisions by `scrape_sample_limit` exclude cases where limit equals 0.
- [ ] When sample counts drop, target counts, relabeling, and metric contracts are checked.
- [ ] Clear distinction between samples per scrape and application events or requests.
- [ ] Cardinality checked; no dynamic IDs inside metric labels.
- [ ] Scrape failures investigated from `Last Error`, not guessed solely from duration.
- [ ] Grafana distinguishes no data, `0`, and `NaN` to avoid false green states.
- [ ] `promtool check config` and `promtool check rules` pass on the live version.
- [ ] Alerts include `for` clauses, clear scope, and data conditions to minimize noise.

**Key takeaway:** Read collection status in the order **target exists → `up` is 0 or 1 → duration near timeout → pre/post-relabeling sample counts → churn in `scrape_series_added`**. This sequence locates telemetry issues quickly, avoids losing visibility into targets or metrics, and keeps Prometheus TSDB costs under control.

## References

1. [Prometheus — Jobs and instances: self-generated metrics](https://prometheus.io/docs/concepts/jobs_instances/)
2. [Prometheus — Configuration: scrape, limits, and relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
3. [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
4. [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
5. [Prometheus — Querying basics, staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
6. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
7. [Prometheus — Writing exporters](https://prometheus.io/docs/instrumenting/writing_exporters/)

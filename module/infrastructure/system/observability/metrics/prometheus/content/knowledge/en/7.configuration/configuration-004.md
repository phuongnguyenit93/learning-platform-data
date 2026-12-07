# Relationship Between scrape_interval, scrape_timeout, and evaluation_interval in Prometheus

## 1. Three Time Parameters, Three Different Operational Questions

When configuring Prometheus to collect metrics from an application, operators commonly encounter three parameters:

- `scrape_interval`: **how often does Prometheus start a collection** from a target?
- `scrape_timeout`: **how long is a single collection allowed to wait at most** before being considered failed?
- `evaluation_interval`: **how often does Prometheus evaluate recording/alerting rules**?

All three parameters use time units, yet they control distinct activities. Setting them carelessly can lead to sparse data points, frequent `DOWN` targets, slow-reacting rules, or CPU, network, and TSDB overload.

For example, suppose a payment system has 200 instances. You need to detect unscrapable instances within a few minutes, calculate the request rate over the last five minutes, and alert when the error ratio increases. A starting choice could be scraping every 15 seconds, capping each scrape at 10 seconds, and evaluating rules every 30 seconds. These numbers are **design examples**, not mandatory values for every system.

This lesson belongs to the **Configuration** chapter of the Prometheus operations module. It connects timing parameters to the time-series data pipeline, PromQL, recording/alerting rules, TSDB, Grafana, and performance/cardinality concerns.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the meaning and scope of each parameter.
2. Distinguish scrape interval, scrape execution deadline, and rule evaluation cycle.
3. Write `global` settings and override individual `scrape_config` and `rule group` entries.
4. Detect invalid configurations when `scrape_timeout` exceeds `scrape_interval`.
5. Analyze the impact of the three parameters on `up`, `rate()`, `histogram_quantile()`, and alert `for` state.
6. Estimate scrape load and choose timings aligned with operational needs.
7. Verify in practice using `promtool`, the Targets page, PromQL, and self-monitoring metrics.

## 2. Overview: Scrape and Evaluation Are Two Separate Schedules

```mermaid
flowchart LR
    A["Exporter /metrics endpoint"] -->|"HTTP scrape every scrape_interval"| B["Prometheus scrape loop"]
    C["scrape_timeout"] -->|"Time limit for one scrape"| B
    B --> D["Time series in TSDB"]
    D --> E["PromQL"]
    F["evaluation_interval"] -->|"Schedules rule evaluation"| G["Recording / Alerting Rules"]
    E --> G
    G --> H["Recording series / alert states"]
    E --> I["Grafana and API queries"]
```

Summary table:

| Parameter | Controlled Object | Configuration Scope | Example |
| --- | --- | --- | --- |
| `scrape_interval` | Expected time between scrapes of a target | `global`, overridable per `scrape_configs` entry | `15s` |
| `scrape_timeout` | Time limit for **a single** scrape | `global`, overridable per `scrape_configs` entry | `10s` |
| `evaluation_interval` | Default cycle for evaluating rule groups | `global`; each rule group can set its own `interval` | `30s` |

**Key point:** Prometheus does not wait for an evaluation tick before scraping, nor is it forced to evaluate rules immediately after a scrape. The two schedules run independently. Thus, when a rule evaluates, it uses samples already present in the TSDB according to PromQL semantics, which may come from the previous scrape.

`evaluation_interval` also **does not control** Grafana's auto-refresh rate or the `step` parameter of an HTTP API range query; those have separate mechanisms.

## 3. Default Values and Global-Scope Configuration

A minimal configuration can set all three values explicitly:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

Meaning:

- Prometheus expects to scrape `127.0.0.1:9090/metrics` roughly every **15 seconds**.
- Each scrape has a maximum deadline of **10 seconds**.
- Rule groups without their own `interval` are evaluated on a **30-second** cycle.
- If the configuration has no `rule_files` or rules yet, `evaluation_interval` does not generate actual rule work yet.

In core Prometheus configuration, typical defaults when omitted are:

| Property | Default |
| --- | --- |
| `scrape_interval` | `1m` |
| `scrape_timeout` | `10s` |
| `evaluation_interval` | `1m` |

When precise control of system behavior or environment reproducibility is needed, declare chosen values explicitly. YAML files can use duration units supported by Prometheus configuration such as `s` (seconds), `m` (minutes), `h` (hours). In the examples that follow, we use `15s`, `30s`, `1m`, and `2m`.

### 3.1. Scope Precedence Order

For scrape interval and timeout:

1. Values in `global` are defaults.
2. A job's `scrape_interval` and `scrape_timeout`, if present, **override** global values for that job.
3. Targets belonging to a job inherit the job's scrape policy. When different intervals are needed, an easy-to-understand approach is splitting them into appropriate jobs.

For rule evaluation:

1. `global.evaluation_interval` is the default.
2. A **rule group** can declare its own `interval` to override the default.
3. Rules in the same group are evaluated on that **group's** cycle; there is no separate `scrape_interval` per rule.

There is no `evaluation_interval` inside a `scrape_config` to control rules for just that scrape job.

## 4. scrape_interval: Data Point Collection Frequency

`scrape_interval: 15s` means Prometheus schedules target collection roughly every 15 seconds. It does **not** mean an application updates metrics only every 15 seconds: a counter may increment thousands of times per second, the exporter accumulates changes, and Prometheus reads the state at each scrape.

Example of a counter from an application:

```text
t=00s: http_requests_total = 100
t=15s: http_requests_total = 130
t=30s: http_requests_total = 174
t=45s: http_requests_total = 196
```

These four points are observations spaced 15 seconds apart, not one sample per request. PromQL uses multiple points to estimate the rate of increase:

```promql
rate(http_requests_total{job="checkout-api"}[5m])
```

`rate` on a counter uses samples within the 5-minute window, handles counter resets, and estimates the per-second rate. Actual sample count depends on scrape interval, scrape success/failure, query time, and target lifetime.

### 4.1. What Are the Benefits of Faster Scraping?

- More observation points to see rapid changes.
- Earlier detection of `up=0` targets when scrapes execute.
- More points for `rate`, `increase`, and histogram distribution expressions.
- Easier event analysis in shorter windows if traffic and sample stability are sufficient.

However, fast scraping does not turn metrics into a per-request logging system. A spike occurring between two scrapes may not appear directly on a gauge if it returns to normal before the next measurement. Cumulative counters normally still capture total increments, though without revealing the exact timestamp of each request.

### 4.2. What Does Faster Scraping Cost?

Reducing `scrape_interval` typically increases:

- HTTP requests between Prometheus and exporters.
- Metric exposition work at the application and network traffic.
- Samples ingested into head/WAL/TSDB per unit time.
- Remote write cost if data is forwarded.
- Data volume processed for some long-range queries.

With the same number of targets and series per target, changing from `60s` to `15s` theoretically **quadruples** the scrape count. This is a practical trade-off to measure after applying.

## 5. scrape_timeout: Wait Limit for Each Scrape

`scrape_timeout` is neither a periodic interval nor business-logic latency measured by a histogram. It is the **deadline for a metrics collection request** from a target.

Example:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s
```

If the exporter returns metrics and Prometheus finishes processing the scrape within the deadline, the scrape succeeds. If the scrape exceeds the deadline, Prometheus considers the scrape failed; the target's auto-generated `up` series is typically recorded as `0` for that scrape.

Duration of a single scrape is also affected by DNS, connection setup, TLS, data transfer, response size, exporter metric generation time, and Prometheus processing. Therefore, an exporter that responds quickly during manual testing may not be fast on every scrape during peak hours.

### 5.1. Critical Configuration Constraint

For every job, **`scrape_timeout` must not be greater than `scrape_interval`**. Prometheus enforces this constraint when loading configuration.

Invalid example:

```yaml
scrape_configs:
  - job_name: api
    scrape_interval: 15s
    scrape_timeout: 20s    # WRONG: timeout > interval
    static_configs:
      - targets: ["api.internal:8080"]
```

Fix by redesigning the interval and deadline:

```yaml
scrape_configs:
  - job_name: api
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets: ["api.internal:8080"]
```

To catch errors before reloading:

```bash
promtool check config /etc/prometheus/prometheus.yml
```

In environments running from an extracted binary archive, use `./promtool` instead of `promtool` if the binary is not in `PATH`.

### 5.2. Timeout Too Short vs. Too Long

| Configuration/Symptom | Risk | How to Evaluate |
| --- | --- | --- |
| Timeout too short relative to actual scrape duration | Frequent failed scrapes, intermittent `up=0`, missing samples | Observe `scrape_duration_seconds` distribution, check network path and exporter |
| Timeout close to interval | Slow scrapes hold resources for nearly the entire cycle; concurrency pressure risk with many targets | Optimize exporter and reduce response size before increasing timeout |
| Raising timeout only to hide an overloaded exporter | Long waits, delayed failure detection, potential load increase | Find root cause in instrumentation, cardinality, CPU, network, TLS |
| Timeout ≤ interval yet frequently hits deadline | Valid configuration, unhealthy operation | Track `up`, scrape logs, and processing time, then adjust appropriately |

There is no single "best" value for every exporter. A lightweight node exporter may reply quickly, whereas an endpoint collecting data from multiple complex collectors may need dedicated tuning. Still, a scrape endpoint should be designed to return metrics quickly without doing expensive business work.

### 5.3. How Timeouts and Scrape Errors Affect Data

Cases:

1. **Scrape succeeds:** `up=1`, samples ingested per configuration.
2. **Scrape fails due to timeout, HTTP error, or parse error:** `up=0` and no exporter metric batch succeeds for that scrape. Historical data does not vanish from the TSDB immediately, but instant/range PromQL queries may be affected by staleness and sample gaps.
3. **Target disappears from discovery:** no longer scraped and eventually has no active `up` series; this **does not automatically produce `up=0`**.

This is why `up == 0` alerts and "missing expected target" alerts must be designed separately when operations require detecting both conditions.

## 6. evaluation_interval: Recording and Alerting Rule Cadence

Unlike the two scrape parameters, `evaluation_interval` controls the **evaluation schedule of rule groups**. When evaluation triggers, Prometheus executes the PromQL expressions in the rule group, then writes recording rule results or updates alerting rule states.

Example:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/availability.yml
```

Suppose `availability.yml` contains:

```yaml
groups:
  - name: availability
    rules:
      - record: job:up:ratio
        expr: avg by (job) (up)

      - alert: PrometheusTargetDown
        expr: up == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: 'Cannot scrape {{ $labels.job }} / {{ $labels.instance }}'
```

By default, the `availability` group evaluates roughly every **30 seconds**. Notes on the example:

- `record: job:up:ratio` creates a new series representing the ratio of targets with a successful latest scrape in each job that has data.
- `alert: PrometheusTargetDown` monitors targets that were scraped but returned `up=0`.
- `for: 2m` requires the condition to remain true for that duration before transitioning to firing.
- `for` does not set scrape frequency and does not replace `evaluation_interval`.

Create the actual rule file and ensure Prometheus can read the specified path. If that file does not exist yet, do not include `rule_files` in a minimal exercise configuration, because referencing a nonexistent file causes a configuration load failure.

### 6.1. Overriding the Cycle in a Rule Group

An important rule group may need to evaluate faster than other groups:

```yaml
groups:
  - name: fast-target-alerts
    interval: 15s
    rules:
      - alert: ScrapeFailed
        expr: up{job="checkout-api"} == 0
        for: 1m

  - name: long-window-recordings
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total[5m])
          )
```

`interval` inside each group overrides `global.evaluation_interval`. Group configuration allows grouping rules with similar latency and cost requirements, though you should monitor total execution time to prevent overlapping or delayed evaluations.

### 6.2. Does Evaluating Multiple Times Over the Same Sample Matter?

Suppose a job scrapes every `60s` while a rule group evaluates every `15s`. Across several evaluations, an instant-vector query may continue seeing the same latest sample until a new scrape arrives or the sample becomes stale under PromQL rules.

This does not mean 4 evaluations produce 4 new **scrape** samples. It is simply 4 expression runs over existing samples. Recording rules may write new values at each evaluation tick, but input data is not observed more frequently as a result.

To reduce detection time for a scrape-measured condition, examine both `scrape_interval` **and** `evaluation_interval`, rather than lowering only one parameter.

## 7. Illustrative Timeline: Why Can Rule Results Be Delayed?

Suppose:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
```

For clarity, imagine the schedules are aligned as follows; actual schedules are managed by Prometheus and **ticks are not guaranteed to land on these exact marks**:

```text
Relative time:
      0s      15s      30s      45s      60s      75s

Scrape:  S0-------S1-------S2-------S3-------S4-------S5---
         |< max 10s deadline per scrape >|

Eval:    E0----------------E1----------------E2---------
```

A scrape starts at `30s` but takes 8 seconds to complete. If a rule evaluates right at `30s`, that evaluation may only see data already stored from the previous scrape, e.g., `S1`. Once `S2` finishes, the new data becomes visible to a subsequent evaluation.

This leads to several conclusions:

- Do not assume "scrape at second 30 → rule at second 30 uses that scrape".
- Change detection latency can include waiting for the next scrape, scrape execution duration, and waiting for the next rule evaluation.
- Historically, time series carry their own timestamps; PromQL expressions select samples according to evaluation time and lookback/staleness rules.
- Rules combining multiple series may combine the latest samples of targets scraped at different times.

A system with `scrape_interval=15s` and `evaluation_interval=30s` can work completely fine. There is no general technical requirement to set the two values equal or keep them phase-aligned on time boundaries.

## 8. Interaction With Alerts Having `for: 2m`

Consider the rule:

```yaml
- alert: ExporterDown
  expr: up{job="node-exporter"} == 0
  for: 2m
```

Suppose the rule group evaluates every `30s`. When `up==0` first appears in an evaluation, the alert enters **pending** state. If the condition remains true across subsequent evaluations for a full 2 minutes from when it first entered pending, the alert transitions to **firing** on a suitable evaluation tick.

| Illustrative Time | Expression Result | State |
| --- | --- | --- |
| `t=0s` | First observation of `up==0` | Pending |
| `t=30s` | Still true | Pending |
| `t=60s` | Still true | Pending |
| `t=90s` | Still true | Pending |
| `t=120s` | Still true | Firing, assuming evaluations run on schedule |
| Afterward | Expression no longer returns alert series | Typically becomes inactive, depending on rule options |

This table assumes regular evaluation ticks with no failures or delays. In practice, firing can arrive later because the change must first be observed by a scrape and evaluation ticks are not phase-aligned. If the condition recovers while waiting and an evaluation sees it is no longer true, the pending timer may reset.

**Do not interpret `for: 2m` as "two minutes after the exporter actually stopped serving".** It is the duration the condition persists as **observed across evaluations**.

### 8.1. Why Does a Large `evaluation_interval` Delay Alerts?

If rules only evaluate every 5 minutes, a scrape failure occurring right after an evaluation may go unseen by the rule until the next evaluation. Setting `for: 2m` here will not make the alert fire two minutes after the incident.

Conversely, lowering `evaluation_interval` to 1 second while scraping every 60 seconds can cause repeated evaluations over the same data, consuming CPU without speeding up detection of **new data**.

Tune the evaluation cycle based on incident detection targets, new-data arrival rate, rule execution time, and compute cost.

## 9. Connection to PromQL: `rate()`, `increase()`, and Observation Windows

`scrape_interval` is not the range window of `rate()`. Example:

```promql
rate(http_requests_total{job="checkout-api"}[5m])
```

- `scrape_interval=15s`: a 5-minute window normally contains around 20 sample points if scraping is stable.
- `scrape_interval=60s`: the same window contains only around 5 sample points.
- `evaluation_interval=30s`: if this expression is in the default rule group, Prometheus recomputes `rate` every 30 seconds.
- `scrape_timeout=10s`: if some scrapes fail, the window may have fewer actual samples.

These sample counts are estimates because window start/end alignment and scrape outcomes affect the actual point count.

### 9.1. At Least Two Samples, Though Practically More

`rate()` needs enough counter samples in the range to estimate the slope. If the window is too short relative to the scrape interval or samples are frequently missing, the query may return no result or erratic results.

Example that should not be considered a stable setup for computing rates:

```yaml
global:
  scrape_interval: 1m
```

```promql
rate(http_requests_total[30s])
```

With 1-minute scraping, a 30-second window typically holds at most one sample, which is insufficient for `rate`.

A common practical rule is starting with a range of **at least four times the scrape interval** for counter rates, then tuning for traffic, noise level, fast-detection needs, and potential missed scrapes. This is a design guideline, not a PromQL syntax constraint.

### 9.2. `evaluation_interval` Does Not Control the `rate` Window

A recording rule has:

```yaml
- record: job:http_requests:rate5m
  expr: sum by (job) (rate(http_requests_total[5m]))
```

If the rule runs every 30 seconds, each run still computes `rate` over a **5-minute window**, only shifting the window end time. Changing `evaluation_interval` from `30s` to `1m` changes how often **recording results are written**, not `[5m]` into `[1m]`.

### 9.3. Histograms Follow the Same Rule

For a classic histogram, p95 across instances:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

If scrapes time out or are too sparse, fewer bucket data points exist in the range; quantile estimates can become noisy or empty. Making rule evaluation faster will not recover bucket samples that were never scraped.

## 10. Lookback, Staleness, and Distinguishing Missing Data From Failing Targets

In instant-vector queries, Prometheus typically picks the latest sample not exceeding the query timestamp and within the lookback limit (about 5 minutes by default), while applying staleness handling. Thus, when a rule evaluates before a new sample arrives, it may read the prior sample.

However, distinguish carefully:

| Situation | Typical Sign | Meaning |
| --- | --- | --- |
| Target active, latest scrape succeeded | `up=1` | Endpoint was scraped successfully last time |
| Target active, scrape timed out/errored | `up=0` | Scrape failed; exporter samples may be missing |
| Target removed from discovery or no longer scraped | `up` series may go stale and disappear from instant queries | Does not automatically generate `up=0` for a vanished target |
| Too few samples in range to compute rate | `rate(...)` empty for some series | Window too short, recently started, or sample gap |

An alert:

```promql
up == 0
```

only detects existing `up` series whose value is `0`. It does not detect targets **expected to exist** that have disappeared.

To detect an entire job missing:

```promql
absent(up{job="checkout-api"})
```

The `absent` expression only detects when **no** series at all match that job. If the job still has some targets but lost a critical replica, compare target count/identities against an expected inventory source or appropriate independent signal.

This connects to the three parameters: fast scraping cannot measure a target dropped by discovery; fast evaluation cannot report an error if the expression has no signal for missing objects.

## 11. Approximating Cost When Changing Scrape Interval

Suppose a Prometheus instance scrapes:

- `T = 600` targets.
- Each target returns on average `M = 300` samples per scrape.
- Ignoring series churn, dropped samples, scrape errors, auto-generated scrape metrics, and compaction.

Approximate per-second load formulas:

```text
scrapes_per_second ≈ T / scrape_interval_seconds

samples_per_second ≈
    (T × samples_per_scrape) / scrape_interval_seconds
```

With `scrape_interval=15s`:

```text
600 / 15 = 40 scrapes/second
40 × 300 = 12,000 samples/second
```

With `scrape_interval=60s`:

```text
600 / 60 = 10 scrapes/second
10 × 300 = 3,000 samples/second
```

These are **time averages**, not a requirement that requests fire simultaneously every second. Prometheus can spread execution phases across targets.

| Scrape Interval | Estimated Scrapes/Min | Estimated Samples/Min | Remarks |
| --- | ---: | ---: | --- |
| `15s` | 2,400 | 720,000 | Higher resolution, higher ingestion |
| `30s` | 1,200 | 360,000 | Moderate balance |
| `60s` | 600 | 180,000 | Lower load, sparser data |

TSDB retention, series count, and labels remain crucial. `scrape_interval` reduces **samples over time**, but does not by itself reduce labelsets/cardinality if exporters still emit series with `request_id`, `user_id`, or dynamic URLs.

### 11.1. Separate Cost of `evaluation_interval`

Suppose there are 40 rule groups, each taking roughly 200 ms CPU wall-time to evaluate, though actual cost varies with queries, series counts, and parallelism.

- If all groups evaluate every 60 seconds, total evaluations per minute is about 40.
- If they evaluate every 15 seconds, total evaluations per minute is about 160.

Increasing evaluation frequency does not increase scraped samples, but it can raise **CPU/query load** and the number of recording-rule samples written. For rules with expensive queries over hundreds of thousands of series, this load can be significant even if `scrape_interval` stays unchanged.

### 11.2. Timeout and Concurrency Capacity

A slow-responding target holds scrape resources longer. If many targets are slow simultaneously, in-flight HTTP requests can rise. `scrape_timeout` caps each scrape, yet setting a very long timeout does not fix an overloaded exporter. Inspect endpoint size, series count, request processing speed, and network path.

## 12. Choosing Parameters by Workload Type

There is no single optimal triple for every target. The table below provides **starting points for testing**, not standard thresholds:

| Workload | Scrape | Timeout | Rule Evaluation | Rationale |
| --- | --- | --- | --- | --- |
| Infrastructure needing fast detection | `15s` | `5s–10s` | `15s–30s` | More sample points and frequent health checks |
| Typical API applications | `15s–30s` | `10s` if exporter supports it | `30s` | Suits latency/throughput dashboards and alerting |
| Low-churn jobs with many targets | `60s` or longer as needed | `10s–20s`, ≤ interval | `1m` or per-rule | Reduces scrape load when high resolution is unnecessary |
| Long-term aggregation recording rules | Depends on input data | Depends on target | `1m–5m` as needed | Avoids recomputing expensive aggregations too often |

When choosing, ask in order:

1. **What detection latency is acceptable?** Incident → scrape observes → next evaluation → `for` if configured.
2. **How fast do metrics change?** Transient gauge changes may be missed if scraped too infrequently; counters allow rate computation over sensible windows.
3. **How long does the exporter actually take to scrape?** Measure before choosing a timeout.
4. **How many targets/series exist?** Estimate ingestion load and remote-write impact.
5. **Which rules must be fast vs. which are expensive?** Use `group.interval` for groups with differing needs.
6. **Do PromQL windows have enough samples?** Choose ranges like `[5m]`, `[1h]` suitable for the scrape interval and stability.
7. **Are there signs of high cardinality?** Optimize labels and samples per target before merely slowing scrape cadence to mask overload.

## 13. Example Configuration With Multiple Jobs and Different Schedules

Suppose one Prometheus scrapes itself, a web application, and a slow-changing batch exporter:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    scrape_interval: 15s
    scrape_timeout: 5s
    static_configs:
      - targets: ["127.0.0.1:9090"]

  - job_name: checkout-api
    # Inherits scrape_interval=30s, scrape_timeout=10s.
    static_configs:
      - targets:
          - "checkout-01.internal:8080"
          - "checkout-02.internal:8080"

  - job_name: batch-exporter
    scrape_interval: 2m
    scrape_timeout: 20s
    static_configs:
      - targets: ["batch.internal:9101"]
```

Result:

| Job | Effective Scrape Interval | Effective Timeout |
| --- | --- | --- |
| `prometheus` | `15s` | `5s` |
| `checkout-api` | `30s` (global) | `10s` (global) |
| `batch-exporter` | `2m` | `20s` |

`evaluation_interval=30s` remains the configuration **for Prometheus's default rule groups**, and does not automatically become the scrape time of any job.

If no exporters exist at these illustrative addresses, they will fail to scrape; to test a real setup, replace them with `/metrics` endpoints reachable from the Prometheus host. When configuring `checkout-api` targets over HTTPS or a path other than `/metrics`, add `scheme`, `metrics_path`, and appropriate auth/TLS.

### 13.1. A Dedicated Rule Group for Batch

If batch signals only need checking every two minutes, create a group:

```yaml
groups:
  - name: batch-checks
    interval: 2m
    rules:
      - alert: BatchScrapeDown
        expr: up{job="batch-exporter"} == 0
        for: 4m
```

This group checks periodically every `2m`, though each evaluation still sees only already-scraped data. A batch exporter scraped every `2m` with rules evaluated every `2m` can significantly delay failure detection. If this job needs early alerting, redesign the scrape interval, group interval, and `for` together to meet requirements.

## 14. Validating Configuration and Monitoring Real Operations

### 14.1. Validating Before Applying

After saving `prometheus.yml`:

```bash
promtool check config /etc/prometheus/prometheus.yml
```

If rule files are outside the main config and need separate checking:

```bash
promtool check rules /etc/prometheus/rules/availability.yml
```

If `scrape_timeout` exceeds `scrape_interval` in a job, Prometheus rejects the invalid configuration. Checking before reloading prevents errors and quickly verifies paths, YAML syntax, job names, and rules.

After verifying, reload through a managed mechanism (such as `SIGHUP` or HTTP `POST /-/reload` when `--web.enable-lifecycle` is enabled and access-controlled), then inspect reload logs and actual runtime status. Do not assume merely editing the file causes the process to pick up the new configuration.

### 14.2. Inspecting Targets and Querying Scrape Metrics

Open **Status → Targets** (page/menu names may vary by version). Select the job under investigation and inspect:

- Scrape URL, `job` and `instance` labels.
- `UP` / `DOWN` status and last scrape time.
- Last error, such as timeout or parse/HTTP error.
- Scrape duration and sample count, depending on the UI.

Queries:

```promql
up{job="checkout-api"}
```

```promql
scrape_duration_seconds{job="checkout-api"}
```

```promql
scrape_samples_scraped{job="checkout-api"}
```

```promql
max_over_time(scrape_duration_seconds{job="checkout-api"}[10m])
```

Meaning: `up` indicates the latest scrape outcome; `scrape_duration_seconds` tracks scrape time; `scrape_samples_scraped` helps spot endpoints growing in response size. `max_over_time` finds the largest scrape duration in a 10-minute window per series, useful before choosing a timeout.

If scrapes fail continuously, inspect logs and specific errors in Targets; do not conclude all `up=0` errors are timeouts.

### 14.3. Monitoring the Rule Evaluation Schedule

Prometheus exposes self-monitoring metrics for execution time and rule group status; exact names and details may vary by version. Commonly useful metrics include:

- `prometheus_rule_group_last_duration_seconds`: execution time of the most recent evaluation of a rule group.
- `prometheus_rule_group_interval_seconds`: configured interval for the group.
- `prometheus_rule_evaluation_failures_total`: rule evaluation errors.

Example ratio check comparing execution duration to scheduled interval:

```promql
prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
```

If the ratio approaches or exceeds `1` for extended periods, the rule group risks falling behind schedule. Further inspect logs, source series counts, expensive queries, and concurrency. Actual metric names and labels depend on the running version; verify against the self-monitoring endpoint before using them for official alerts.

### 14.4. Grafana Query Latency Is a Separate Concern

A dashboard can refresh every 10 seconds even though Prometheus scrapes every 30 seconds and rules evaluate every 1 minute. In that case, the dashboard may display the same scrape point or the same recording rule value across multiple refreshes.

Lowering the Grafana refresh interval does not make Prometheus collect more samples. If a dashboard needs nearer-real-time data, re-evaluate actual requirements and scrape/rule parameters while weighing Grafana query cost.

## 15. Analyzing Typical Misconfigurations

| Symptom | Cause or Mechanism | Remediation |
| --- | --- | --- |
| `promtool` reports timeout exceeds interval | `scrape_timeout` > effective `scrape_interval` | Adjust timeout/interval at the proper `global` or job level |
| Targets frequently `DOWN` with `context deadline exceeded` | Insufficient timeout, slow exporter, or network issue | Check Targets errors, `scrape_duration_seconds`, optimize exporter/network |
| `rate(counter[30s])` returns no result | Scraping every `1m`, window too short | Increase range or shorten scrape interval when genuinely needed |
| Alert with `for: 1m` still fires late | Rule group evaluates too infrequently or scrape notices incident late | Review scrape interval, rule group interval, and `for` |
| Prometheus CPU rises after lowering evaluation | Expensive rules recomputed too frequently | Optimize PromQL, recording rules, and group interval |
| TSDB/remote write grows after lowering scrape | Samples per unit time increased | Estimate cost, raise interval if suitable, optimize metrics/labels |
| Dashboard repeats old values | Refreshing faster than scrape/rule cadence | Adjust expectations, refresh rate, or data cadence |
| `up==0` misses a vanished replica | Target gone from discovery, no `up=0` series exists | Add expected target count/identity checks |
| Rules evaluate on older samples than expected | Independent scrape and evaluation schedules; scrapes take time | Inspect sample timestamps, scrape duration, and rule schedule |
| Long timeout still fails | Root cause is exporter/metric cardinality/network | Find why it is slow instead of just raising timeout |

### 15.1. A Short Diagnostic Procedure

When an alert reports a scrape failure while dashboards still show older data points:

1. Check `up` and error messages in Targets.
2. Compare the job's effective `scrape_interval` and `scrape_timeout`.
3. Inspect `scrape_duration_seconds` and response size/series count exported.
4. Check what range the PromQL expression uses and whether it has enough samples.
5. Check the alert's `evaluation_interval` or `group.interval` along with `for`.
6. Verify rule evaluation runs on schedule without errors.
7. If missing targets are suspected, inspect the active targets list and discovery rather than relying solely on `up==0`.

## 16. Hands-On Exercise: Observing the Three "Clocks" Independently

This exercise can run on a local Prometheus scraping itself at `127.0.0.1:9090/metrics`.

### 16.1. Starting Configuration

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

Run `promtool check config` and start/reload Prometheus using your setup. Wait for several successful scrapes, then inspect:

```promql
up{job="prometheus"}
```

```promql
scrape_duration_seconds{job="prometheus"}
```

```promql
count_over_time(up{job="prometheus"}[2m])
```

Over a sufficiently long window, the last query shows how many `up` samples exist in the last two minutes. With stable `15s` scraping, you may see roughly eight samples, though the exact count depends on evaluation timing and actual scrapes.

### 16.2. Experiment by Changing One Parameter at a Time

Perform this in a practice environment without disrupting production monitoring:

1. Keep timeout and evaluation unchanged; change `scrape_interval` from `15s` to `30s`. Check the number of `up` samples over two minutes and scrape request rate.
2. Keep `30s` scraping; change `evaluation_interval` from `30s` to `15s`. Without rules yet, you will not see a direct effect on the `up` series; add a valid recording rule in your test environment to observe recording output frequency.
3. Test `scrape_interval=15s`, `scrape_timeout=20s` with `promtool check config` **without reloading** the broken config. Observe the check output and restore a valid configuration.
4. With a test exporter whose response time you can control, observe a case where metric response time exceeds `scrape_timeout` and correlate `up` with the error message.
5. If using an alert with `for`, measure the elapsed time from the first true evaluation to the firing state, while noting `group.interval`.

After each edit, re-run `promtool` and load the configuration before evaluating actual behavior. Changing the config file on disk alone does not mean Prometheus is using the new values.

### 16.3. Self-Assessment Questions

**Question 1.** With `scrape_interval=30s` and `scrape_timeout=40s`, is the configuration valid?

*Answer:* No. The timeout exceeds the job's effective interval.

**Question 2.** Prometheus scrapes a target every 60 seconds, while a rule group evaluates every 10 seconds. Does that create six scrape points per minute?

*Answer:* No. Rules only query existing data; scraping still occurs every 60 seconds.

**Question 3.** `rate(http_requests_total[20s])` returns unstable or empty results when scraping every `30s`. What should be checked?

*Answer:* The range is too short and often lacks two samples; use a longer window, check for missed scrapes, and consider collection cadence as needed.

**Question 4.** An `up==0` alert has `for: 3m` and 1-minute evaluation. Why can't we promise it will fire exactly 3 minutes after a real outage?

*Answer:* A scrape must first detect the error, an evaluation must observe the condition, and the condition must hold for `for` across ticks; schedules are out of phase and subject to latency.

**Question 5.** With the same targets and series, if `scrape_interval` is lowered from `60s` to `15s`, how does the theoretical ingestion rate change?

*Answer:* It increases roughly fourfold, assuming other factors and samples per scrape stay constant.

**Question 6.** To reduce cardinality caused by a `request_id` label, is merely increasing `scrape_interval` enough?

*Answer:* No. It may reduce sample rate, but it does not eliminate distinct labelsets and churn from instrumentation; fix the metric/label design.

## 17. Key Takeaways

- **`scrape_interval`** determines how often collection starts; **`scrape_timeout`** limits a single collection's duration; **`evaluation_interval`** determines the default frequency of rule group evaluation.
- **`scrape_timeout ≤ scrape_interval`** is a mandatory constraint for each job's effective configuration. Use `promtool check config` to catch violations before applying.
- Scrape and evaluation schedules run independently. A rule may see an older sample if a new scrape has not completed yet.
- **An alert's `for` is the evaluated condition persistence duration**, not a fixed delay measured from a real-world failure.
- The range `[5m]` in `rate()` defines the calculation window; changing evaluation interval does not automatically alter that window.
- Faster scraping increases resolution but also raises sample volume and load on exporters, Prometheus, TSDB, and remote write. Faster evaluation increases query/rule runs, sometimes over the same data.
- When tuning, measure **scrape rate, duration, sample count, series creation rate, rule evaluation duration, and alerting goals**. Label/cardinality design remains a separate and critical decision.
- Targets disappearing from discovery require presence checks; `up==0` alone does not cover all cases.

### References

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `global` fields, `scrape_config`, timeouts, and scrape intervals.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule groups and the `interval` field.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, and alert states.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range queries, lookback, and staleness.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `count_over_time`, and related functions.
- [Prometheus — Best practices: Instrumentation](https://prometheus.io/docs/practices/instrumentation/): metric design and label considerations.

# Global Settings and Per-Job Overrides

## 1. Why Distinguish Global Configuration From Per-Job Configuration?

In Prometheus, metric sources (applications, exporters, system services) have different characteristics. An API serving thousands of requests per second may need frequent collection to monitor latency and error rates; an exporter reporting database status may change more slowly or need extra time to respond. If every source used the same scrape interval and timeout, the system could both miss critical signals and waste resources unnecessarily.

Prometheus solves this problem with two configuration scopes:

- **`global`:** sets default values applying across multiple parts of Prometheus configuration, notably scrape interval, scrape timeout, and rule evaluation interval.
- **`scrape_configs`:** defines each *scrape job*, including targets to collect metrics from and job-specific options. Several options here can **override** defaults from `global`.

This lesson belongs to the **Configuration** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, aimed at operating Prometheus from scraping, discovery, relabeling, PromQL, and recording/alerting rules to TSDB and Grafana integration. The focus here is determining the **effective configuration value** for each job; understanding this properly is the prerequisite for tuning data granularity and collection volume as target counts grow.

After this lesson, you will be able to read a `prometheus.yml` file, determine whether jobs use defaults or overrides, spot invalid configurations between interval and timeout, edit safely, and verify actual runtime results.

## 2. Three Scopes to Distinguish

A common Prometheus configuration looks like this:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ['localhost:9090']

  - job_name: checkout-api
    scrape_interval: 10s
    scrape_timeout: 5s
    static_configs:
      - targets: ['checkout-1:8080', 'checkout-2:8080']
```

Reading the example from top to bottom:

1. `global.scrape_interval: 30s` sets the default cadence to **30 seconds**.
2. The `prometheus` job does not declare `scrape_interval` or `scrape_timeout`, so it uses **30 seconds / 10 seconds** from `global`.
3. The `checkout-api` job declares both fields, so it uses **10 seconds / 5 seconds**, replacing the defaults.
4. `evaluation_interval: 30s` controls how often Prometheus evaluates recording rules and alerting rules; it **does not mean every job scrapes every 30 seconds**.

```mermaid
flowchart TD
    G[global<br/>scrape_interval: 30s<br/>scrape_timeout: 10s<br/>evaluation_interval: 30s]
    G -->|default if job omits| P[job: prometheus<br/>scrape: 30s<br/>timeout: 10s]
    G -->|job declares override| A[job: checkout-api<br/>scrape: 10s<br/>timeout: 5s]
    G -->|rule evaluation| R[Recording / Alerting rules<br/>default cycle 30s]
    P --> T1[localhost:9090]
    A --> T2[checkout-1:8080]
    A --> T3[checkout-2:8080]
```

**Distinguishing job and target:** a job is a group of targets sharing the job's scrape parameters. In this example, `checkout-api` is one job with two targets. By default, both targets receive the same interval and timeout. The `labels` fields in `static_configs` are data/target labels, **not** syntax for replacing a job's `scrape_interval`.

### 2.1. Precedence Order

For fields that can be overridden in `scrape_configs`:

```text
Value declared directly in the scrape job
    ↓ if absent
Value declared in global
    ↓ if absent
Built-in Prometheus default value
```

This applies **per field**, not to the entire configuration block. For example, a job declaring only `scrape_interval: 15s` still inherits `scrape_timeout` from `global` if it does not declare its own timeout.

One advanced exception to know: Prometheus supports internal labels like `__scrape_interval__` and `__scrape_timeout__` modified via **target relabeling** to customize per target. This mechanism is for special needs; the rest of the lesson focuses on the explicit, most common approach using `global` and `scrape_configs`.

## 3. Important Settings in `global`

| Field | Meaning | Built-in Default If Omitted | Can Be Overridden in `scrape_configs`? |
| --- | --- | --- | --- |
| `scrape_interval` | Default interval between scrapes of a target | `1m` | **Yes**, same field name |
| `scrape_timeout` | Maximum wait time for a single scrape | `10s` | **Yes**, same field name |
| `evaluation_interval` | Default interval for evaluating recording/alerting rules | `1m` | **No**; this is not a scrape job property |
| `external_labels` | Additional labels when communicating with external systems like federation, remote storage, or Alertmanager | No fixed label set | **No** as a job override; has a different scope from target labels |
| `scrape_protocols` | Order of formats/protocols negotiated during scraping | Depends on version and histogram options | **Yes**, when the job declares its own list |

The defaults above describe common Prometheus configuration per official documentation; when running a specific version, check the documentation corresponding to that version.

### 3.1. `scrape_interval`: Collection Frequency

`scrape_interval: 30s` means Prometheus schedules scraping of each target on a 30-second cycle. It is **not** a command telling the application to generate a new event every 30 seconds, nor the number of seconds data is retained in the TSDB.

For counters like `http_requests_total`, the exporter returns the cumulative value present at scrape time. PromQL can use `rate(http_requests_total[5m])` to estimate the rate of increase. Shorter intervals provide more data points, but increase HTTP requests and samples written to the TSDB. Longer intervals save resources at the expense of lower resolution.

### 3.2. `scrape_timeout`: Wait Time Limit

`scrape_timeout` is how long Prometheus waits for a single scrape before considering it failed. Key constraint:

**Effective timeout must not exceed effective scrape interval.**

The following configuration example is **invalid**:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 20s

scrape_configs:
  - job_name: fast-api
    scrape_interval: 10s
    static_configs:
      - targets: ['fast-api:8080']
```

The `fast-api` job inherits a **20-second** timeout while scraping every **10 seconds**. Fix this by setting `scrape_timeout: 5s` inside the job, or adjusting the global configuration so every job is valid. Do not simply increase timeout to mask an exporter that is consistently too slow; inspect `scrape_duration_seconds`, system load, and how the exporter queries its data sources.

### 3.3. `evaluation_interval`: Rule Evaluation Cadence

Recording rules and alerting rules are normally evaluated periodically according to `global.evaluation_interval`. This interval does not determine how often individual targets are scraped. A **rule group** can also declare its own `interval` in the rule group definition; that is a rule mechanism, not an override via `scrape_configs`.

Example: an API scrapes every 10 seconds while rules evaluate by default every 30 seconds. New samples may be collected several times between two rule evaluations. Conversely, if rules evaluate faster than scrapes, multiple evaluations may reuse the same latest samples. Both intervals must be chosen based on monitoring objectives and acceptable alert latency.

### 3.4. `external_labels`: Different Scope From Target Labels

```yaml
global:
  external_labels:
    cluster: prod-a
    replica: prometheus-1
```

These labels help external systems distinguish data/alerts from different Prometheus instances, especially when aggregating across clusters or replicas. They are **not automatically attached as local labels to every series in local PromQL queries**. To categorize targets by business group in scraped data, use labels from service discovery, `static_configs.labels`, or `relabel_configs`.

## 4. Complete Configuration Example With Three Scrape Jobs

Suppose a system needs to monitor Prometheus, two `checkout` instances, and one database exporter. Illustrative `prometheus.yml`:

```yaml
global:
  # Defaults for jobs that do not declare their own
  scrape_interval: 30s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: prod-a
    replica: prom-1

scrape_configs:
  # Job 1: uses global defaults
  - job_name: prometheus
    static_configs:
      - targets: ['localhost:9090']

  # Job 2: API needing higher resolution
  - job_name: checkout-api
    scrape_interval: 10s
    scrape_timeout: 5s
    metrics_path: /metrics
    scheme: http
    static_configs:
      - targets: ['checkout-1:8080', 'checkout-2:8080']
        labels:
          service: checkout
          environment: production

  # Job 3: exporter needing longer response time
  - job_name: database-exporter
    scrape_interval: 1m
    scrape_timeout: 20s
    static_configs:
      - targets: ['db-exporter:9104']
```

Hostnames and ports are illustrative only; a real environment must have metric endpoints and appropriate network connectivity. When `scheme` and `metrics_path` are omitted, a scrape job defaults to **`http`** and **`/metrics`**, respectively.

### 4.1. Computing Effective Values

| Job | Target Count | Effective Interval | Effective Timeout | Value Source |
| --- | ---: | --- | --- | --- |
| `prometheus` | 1 | `30s` | `10s` | Inherits both fields from `global` |
| `checkout-api` | 2 | `10s` | `5s` | Job overrides both fields |
| `database-exporter` | 1 | `1m` | `20s` | Job overrides both fields |

All three jobs belong to a single Prometheus instance whose default rule evaluation cadence is **30 seconds**. `external_labels` is used in outbound communication paths per its role; it does not make a job scrape faster or slower.

### 4.2. Partial Overrides

The configuration below is valid when the global timeout equals 10 seconds:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s

scrape_configs:
  - job_name: inventory-api
    scrape_interval: 15s
    static_configs:
      - targets: ['inventory:8080']
```

The `inventory-api` job scrapes every **15 seconds** and inherits a **10-second** timeout. Adding `scrape_interval` to a job **does not automatically adjust** `scrape_timeout`. Therefore, always verify both values after changing an interval.

### 4.3. Job-Specific Options

Besides interval and timeout, a `scrape_config` can set fields such as:

| Field | Role in Scrape Job | Notes |
| --- | --- | --- |
| `job_name` | Job identifier, typically becomes the metric's `job` label | Job names should be distinct; avoid duplicate declarations |
| `static_configs` | Fixed list of targets and extra labels | Suitable for demos or rarely changing infrastructure |
| `metrics_path`, `scheme` | HTTP path and protocol to fetch metrics | Defaults `/metrics`, `http`; these are not default fields in `global` |
| `relabel_configs` | Modifies/filters labels and targets **before** scrape | Can rewrite address, job label, or drop targets |
| `metric_relabel_configs` | Modifies/filters series **after** scrape and before storage | Does not stop the exporter from generating or returning filtered metrics |
| `sample_limit`, `target_limit` | Protective collection limits | Choose values and handle errors based on actual setup |

Setting `metrics_path: /actuator/prometheus` for a Spring Boot application is an example of configuring a **job-specific path**; this endpoint only exists if the app has enabled the corresponding exporter/Actuator. Other jobs can still use `/metrics`.

## 5. Choosing Interval and Timeout by Workload Characteristics

There is no single optimal interval for every system. Decisions should reflect how fast indicators change, SLO/alerting requirements, exporter response times, and resource budgets.

| Workload Type (Illustrative) | Intervals to Consider | What to Verify Before Applying |
| --- | --- | --- |
| APIs with sensitive latency and error-rate SLOs | `10s`–`30s` | Increased samples/s, series counts, and ability to detect short spikes |
| General infrastructure exporters | `15s`–`60s` | Load on exporters and granularity needed for dashboards |
| Exporters querying slow sources or slowly changing stats | `1m`–`5m` | Whether important changes are missed; timeout does not exceed interval |

These values are **illustrative starting points**, not defaults or mandatory standards. For example, an exporter taking 12 seconds per run does not fit a 5-second timeout regardless of how critical its API is. Measure scrape duration and optimize exporters before increasing frequency aggressively.

### 5.1. Estimating Scrape Load

If a job has `N` targets, each scrape produces about `S` stored samples, and the interval is `T` seconds, the approximate sample rate is:

```text
samples_per_second ≈ N × S / T
```

For example, `checkout-api` has 100 targets, each returning 3,000 samples per scrape:

- Scrape every `30s` → roughly `100 × 3,000 / 30 = 10,000` samples/second.
- Scrape every `10s` → roughly `100 × 3,000 / 10 = 30,000` samples/second.

**Cutting the interval to one-third can roughly triple the sample write rate**, assuming targets and series stay nearly constant. This simple formula ignores series churn, failed scrapes, internal scrape metrics, and compression/indexing overhead, yet is helpful for estimating TSDB, memory, CPU, and remote-write impact.

Cardinality depends on label combinations, not directly on the interval. However, short intervals cause those series to be sampled more often. In particular, dynamic-value labels such as `request_id` or `user_id` cause series explosions, making the problem vastly worse.

### 5.2. Choosing Appropriate PromQL Windows

Suppose `checkout-api` scrapes every 10 seconds and `database-exporter` scrapes every 1 minute. Expressions using range vectors need enough samples for meaningful calculations. For example:

```promql
sum by (job) (rate(http_requests_total[5m]))
```

`rate()` needs counter samples within the window to estimate the rate, handling detected counter resets. Windows that are too short relative to the interval can yield empty results or high jitter. A common rule of thumb is choosing a window **at least roughly four times the interval** for `rate()` graphs, then balancing smoothness and response time against SLOs. This is a dashboard design guideline, not a PromQL syntax requirement.

For alerts, you must also account for rule evaluation interval, any `for` duration in the alerting rule, and data latency. An alert does not fire immediately just because an endpoint has one anomalous scrape.

## 6. Validating Configuration and Applying Changes

### 6.1. Checking Syntax and Validity

Before applying the configuration file:

```bash
promtool check config prometheus.yml
```

This command checks configuration using Prometheus's `promtool` utility. Run a tool version compatible with the deployed Prometheus. Errors such as `scrape_timeout` exceeding `scrape_interval`, duplicate job names, or invalid fields can cause configuration rejection. If the file references rule files or other resources, this check may also validate those related files.

**Example fixing a timeout inheritance error:**

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 20s

scrape_configs:
  - job_name: fast-api
    scrape_interval: 10s
    scrape_timeout: 5s  # Fix: override timeout so it does not exceed interval
    static_configs:
      - targets: ['fast-api:8080']
```

### 6.2. Reload Instead of Restart When Appropriate

Prometheus can reload configuration at runtime. Two common methods:

```bash
# Send SIGHUP to the Prometheus process (environments supporting Unix signals)
kill -HUP <prometheus-pid>

# Or send POST if Prometheus was started with --web.enable-lifecycle
curl -X POST http://localhost:9090/-/reload
```

Only send reload requests to a Prometheus address with proper access controls; the lifecycle endpoint must not be exposed to public networks. When a new file is invalid, Prometheus **does not apply the broken configuration**, and the valid running configuration continues in use. On some platforms or deployment styles, signal delivery or reload management may differ. Immutable fields controlled by command-line flags, such as the TSDB data directory path, cannot be changed merely by reloading YAML.

### 6.3. Verifying the Configuration Took Effect

After reloading, check in sequence:

1. Check Prometheus logs and reload status. The internal metric `prometheus_config_last_reload_successful` indicates whether the most recent reload succeeded (`1` means success).
2. Open **Status → Configuration** or the `/api/v1/status/config` API endpoint to inspect the configuration Prometheus is actively using, rather than just reading the local file you edited. Do not share configurations containing sensitive information.
3. Open **Status → Targets** to confirm targets belong to the right job, scrape status is successful, and scrape durations look normal.
4. Query scrape metrics in PromQL to spot failures or exporters running close to timeout.

```promql
# 1: last scrape succeeded; 0: failed
up{job="checkout-api"}
```

```promql
# Most recent scrape duration, in seconds
scrape_duration_seconds{job="checkout-api"}
```

```promql
# Number of samples observed in the scrape, per target
scrape_samples_scraped{job="checkout-api"}
```

```promql
# Number of samples remaining after metric relabeling
scrape_samples_post_metric_relabeling{job="checkout-api"}
```

In the expression UI, enter PromQL expressions **without comment lines** if the input tool does not support that comment syntax. The `up`, duration, and sample count values help evaluate whether the scraper is working; they **do not by themselves prove the exact interval a target is running at**. Combine them with the loaded configuration and sample timestamps.

A target disappearing from service discovery may cease to have an active `up` series; this differs from a target that remains registered but reports `up=0` due to scrape failure.

## 7. Common Configuration Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Changed `global.scrape_interval` but API cadence unchanged | API job has its own `scrape_interval` | Check the full job `scrape_configs` and final effective value |
| `promtool check config` reports invalid interval/timeout | Job interval is shorter than inherited timeout | Set an appropriate job timeout or adjust global |
| Rules evaluate slower than expected despite fast API scraping | Confused `evaluation_interval` with scrape interval | Check `global.evaluation_interval` and rule group interval |
| One job fails scrapes while others succeed | Different timeout, endpoint, auth, or network setup | Check `up`, scrape duration, target URL, and error logs |
| Samples/CPU/disk rise after increasing frequency | More frequent scrapes across many targets, especially multi-bucket histograms | Measure samples/s, series counts, and optimize intervals, labels, exporters |
| Metric missing despite `up=1` | Exporter does not emit expected metric or metric was filtered out | Check raw endpoint and `metric_relabel_configs` |
| `external_labels` not found in local PromQL queries | Misunderstood scope of external communication labels | Use target/series labels for local queries |

**Note when changing dynamic configurations:** if a system uses service discovery and target relabeling, targets can be dropped or have `job`/`instance` labels rewritten before scraping. In addition, Prometheus internal labels can affect how targets are constructed. When checking inheritance in such environments, inspect relabeling rules as well rather than inferring from job name alone.

## 8. Hands-On Exercise: Determining Effective Values

Given the configuration:

```yaml
global:
  scrape_interval: 45s
  scrape_timeout: 12s
  evaluation_interval: 1m

scrape_configs:
  - job_name: frontend
    static_configs:
      - targets: ['frontend:8080']

  - job_name: payments
    scrape_interval: 10s
    scrape_timeout: 4s
    static_configs:
      - targets: ['payments-1:8080', 'payments-2:8080']

  - job_name: reports-exporter
    scrape_interval: 2m
    static_configs:
      - targets: ['reports-exporter:9110']
```

Answer these before viewing the solutions:

1. What are the effective interval and timeout for each job?
2. How many targets are configured? What is the approximate average total scrapes/second if all targets are active?
3. Does `evaluation_interval` change for the `payments` job?
4. What happens if you delete only the `scrape_timeout: 4s` line in the `payments` job?

### Answers and Explanations

| Job | Effective Interval | Effective Timeout | Target Count |
| --- | --- | --- | ---: |
| `frontend` | `45s` (inherited) | `12s` (inherited) | 1 |
| `payments` | `10s` (override) | `4s` (override) | 2 |
| `reports-exporter` | `2m` (override) | `12s` (inherited) | 1 |

Total of **4 targets**. Scheduled average scrape rate is approximately `1/45 + 2/10 + 1/120 ≈ 0.231` scrapes/second (about 13.8 scrapes/minute), excluding actual scheduling jitter, disconnected targets, or reloads. Rules still keep a default interval of **1 minute**, unless a rule group declares a different interval.

If `scrape_timeout: 4s` is removed from `payments`, the job inherits a **12-second** timeout from global while having only a **10-second** interval. The configuration becomes **invalid** because timeout exceeds interval; keep the job timeout at most 10 seconds or adjust the related values.

## 9. Operational Takeaways

`global` maintains consistent defaults; `scrape_configs` enables selective tuning for targets with differing characteristics. Effective values are resolved **per field**, so always check the `scrape_interval`/`scrape_timeout` pair and keep it separate from rule `evaluation_interval`. Every collection frequency change affects sample volume, TSDB resources, and graph/alert granularity. Conclude every configuration change with **validate → reload → verify active config and targets**.

### Official References

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `global` structure, `scrape_config` fields, defaults, and reload mechanisms.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check config` and validation options.
- [Prometheus — Getting started](https://prometheus.io/docs/prometheus/latest/getting_started/): `global`, `scrape_configs`, and per-job override examples.

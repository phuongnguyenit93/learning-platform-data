# Rule Group Structure and Derived Series Expressions

## 1. Why Do We Need a Clear Recording Rules Structure?

In the **Recording Rules** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, a Prometheus system frequently has to run expensive aggregation queries repeatedly: request rates across hundreds of instances, error ratios by route, p95 latency by service, or resource utilization by cluster. If every Grafana dashboard and every alert simultaneously runs long expressions over raw data, Prometheus consumes significant CPU, memory, and query time, especially as query range and cardinality grow.

A **recording rule** allows Prometheus to **evaluate a PromQL expression periodically** and write the results as **new time series** in the TSDB. These derived series have their own metric names and labels and are read by dashboards, alerting rules, or other queries like regular metrics.

For example, instead of Grafana continuously computing:

```promql
sum by (job, route) (
  rate(demo_http_requests_total{job="checkout"}[5m])
)
```

you can create a recording rule:

```yaml
- record: job_route:http_requests:rate5m
  expr: |
    sum by (job, route) (
      rate(demo_http_requests_total{job="checkout"}[5m])
    )
```

Once the rule is actually loaded and evaluated, the dashboard only needs:

```promql
job_route:http_requests:rate5m{job="checkout"}
```

However, **naming and writing an expression is not enough**. A recording rule must belong to a **group** inside a rule file, be referenced from the Prometheus configuration, be evaluated on a schedule, and must not corrupt labels, units, or data semantics.

### What You Will Learn

- Write the correct structure for `rule_files`, `groups`, `name`, `interval`, `rules`, `record`, `expr`, and `labels`.
- Distinguish **recording rules** from **alerting rules**, scrapes, exporters, and direct queries.
- Understand evaluation timestamps, **rule ordering within the same group**, dependencies, and lag of a derived series.
- Predict the output **metric name, labels, series count, timestamp, value, and unit** from a PromQL expression.
- Design `rate → sum → ratio/quantile` rules without mismatching labels or masking No data.
- Build a Docker Compose lab and `promtool test rules` unit tests, and inspect results through the Prometheus API.
- Organize rules safely with respect to resources, avoiding high cardinality, label-override bugs, and cross-group dependencies.

## 2. A Recording Rule Is Not an Alerting Rule or a Scrape Job

Three layers have distinct responsibilities:

| Component | Input | Action | Output |
| --- | --- | --- | --- |
| **Scrape job** | Targets from static/discovery and `/metrics` endpoint | Periodically calls exporter, ingests samples | Raw metrics such as `up`, `http_requests_total` |
| **Recording rule** | An **instant-vector PromQL expression** evaluated at the rule's timestamp | Computes and writes samples as a new metric | `job_route:http_requests:rate5m`, `service:http_error_ratio:rate5m` |
| **Alerting rule** | PromQL returning series that satisfy a condition | Tracks pending/firing with `for`, sends alerts to Alertmanager when configured | Alert states; related `ALERTS` series |

A recording rule **does not send alerts on its own** and does not alter how an exporter emits data. An alerting rule can read a **derived metric** produced by a recording rule, but you must still understand that metric's semantics, evaluation lag, and missing-data cases.

### Data Flow Diagram

```mermaid
flowchart LR
    SD["Discovery / relabeling"] --> S["Scrape exporter"]
    S --> RAW["TSDB: raw metrics"]
    RAW --> E["Evaluation: recording rules"]
    E --> D["TSDB: derived metrics"]
    D --> G["Grafana dashboards"]
    D --> A["Alerting rules"]
    RAW --> A
    RAW --> G
    A --> AM["Alertmanager"]
```

Derived series remain subject to **retention** policies, TSDB resource limits, labels, staleness, and query permissions just like other metrics. Having recording rules does not mean Prometheus maintains a SQL materialized view recomputed instantaneously whenever raw data changes; rules run only on their **evaluation schedule**.

## 3. From `prometheus.yml` to the Rule File

Prometheus only knows about a rule file when the main configuration declares `rule_files` matching its path.

Example `/etc/prometheus/prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/*.rules.yml

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout-exporter:8000"]
```

The properties serve different roles:

- `scrape_interval: 15s`: interval at which Prometheus attempts to collect raw samples from a target.
- `evaluation_interval: 30s`: **global default** rule evaluation schedule when a group does not declare its own interval.
- `rule_files`: paths/globs pointing to YAML/YML rule files; without a valid path, Prometheus will not load the desired rule groups.
- `scrape_configs`: target configuration; a recording rule **does not need a scrape job with the same name** as the rule file, though the data source must exist in TSDB so the expression has input.

> **Important distinction:** a path appearing in `rule_files` does not prove by itself that every rule was loaded successfully by Prometheus. After saving the file, run `promtool`, reload/restart via the proper procedure, and verify `/api/v1/rules` along with evaluation metrics.

### Suggested Directory Layout

```text
/etc/prometheus/
├── prometheus.yml
└── rules/
    ├── checkout.rules.yml
    ├── node-capacity.rules.yml
    └── platform-alerts.rules.yml
```

This is a **deployment pattern**, not a rigid Prometheus requirement. In Docker/Kubernetes Operator, charts or custom resources may create and mount rule files at different paths. What matters is **the path actually visible to the Prometheus process**.

## 4. Minimal and Complete YAML Structure of a Group

A recording rule is **not** a standalone YAML document containing only `record` and `expr`. It lives inside `groups[].rules[]`:

```yaml
groups:
  - name: checkout-http-rates
    interval: 30s
    rules:
      - record: job_route:http_requests:rate5m
        expr: |
          sum by (job, route) (
            rate(demo_http_requests_total{job="checkout"}[5m])
          )

      - record: job_route:http_errors:rate5m
        expr: |
          sum by (job, route) (
            rate(demo_http_requests_total{
              job="checkout",
              code=~"5.."
            }[5m])
          )

      - record: job_route:http_error_ratio:rate5m
        expr: |
          job_route:http_errors:rate5m
          /
          job_route:http_requests:rate5m
        labels:
          team: platform
```

This is **a structurally valid rule file**. Prometheus reads the `groups` list; each group has a `name`, an optional `interval` schedule, and a list of `rules`. Each element with `record` creates a derived series; `expr` defines how to compute it from source data.

**Example assumptions:** the exporter emits `demo_http_requests_total` series with `job`, `route`, and `code` labels; the source has been scraped successfully. If the numerator has no series for a route, the division may return an **empty vector** rather than creating an error ratio of 0.

### YAML Anatomy

| Location | Field | Required? | Meaning |
| --- | --- | --- | --- |
| File level | `groups:` | Yes | List of rule groups |
| Inside group | `name:` | Yes | Group identifier, used for scheduling and evaluation status |
| Inside group | `interval:` | No | Custom evaluation period; if omitted, uses global `evaluation_interval` |
| Inside group | `rules:` | Yes | List of recording and/or alerting rules |
| Inside recording rule | `record:` | Yes | **Output metric name**, must be valid |
| Inside recording rule | `expr:` | Yes | **PromQL expression** evaluated at each cycle |
| Inside recording rule | `labels:` | No | Labels added/overridden on output samples |

### A Rule File Can Contain Multiple Groups

```yaml
groups:
  - name: checkout-http
    interval: 30s
    rules:
      - record: job_route:http_requests:rate5m
        expr: sum by (job, route) (rate(demo_http_requests_total[5m]))

  - name: node-capacity
    interval: 1m
    rules:
      - record: instance:filesystem_avail_bytes:sum
        expr: sum by (instance) (node_filesystem_avail_bytes)
```

The two groups have independent schedules. Rules **within the same group** run in the order defined; different groups may be evaluated **independently/concurrently**, with no guarantee that the first group always finishes before the second.

## 5. Meaning of Fields in `groups[]`

### `name`: Operational Identity of the Group

```yaml
groups:
  - name: checkout-http-rates
```

A group name should:

- Express its scope, such as `checkout-http-rates`, `node-filesystem-capacity`, or `service-latency`.
- Be easy to find on **Status → Rules** and the `/api/v1/rules` API.
- Not be confused with other groups; when managing multiple files, avoid unintentional duplicate names.
- Have a clear purpose for deliberately choosing interval, limit, ownership, and file splitting.

The group name does **not** automatically become a `group` label on the derived metric. If you want the output to have a specific label, the expression must preserve that label or the rule must use appropriate `labels`.

### `interval`: Periodic Execution Cadence

```yaml
groups:
  - name: checkout-http-rates
    interval: 30s
```

This group evaluates roughly every **30 seconds** according to Prometheus's scheduler. It does not mean raw data is scraped every 30 seconds; sources may be scraped every 15 seconds or at another interval.

When a group omits `interval`, it uses `global.evaluation_interval`.

**Evaluation time ≠ scrape time.** A rule reads samples **already ingested and eligible** at the evaluation timestamp. If a scraper is slow, the output will not magically include "future samples" the scraper has not collected yet. Processing strategy must consider scrape timing, ingestion delay, and query windows.

### Advanced Fields to Check by Version

Some Prometheus versions support additional group options such as:

- `limit`: caps the number of series a recording rule can produce or alerts in an alerting rule; `0` usually means no limit.
- `query_offset`: shifts the evaluation timestamp of rule queries into the past to wait for delayed data sources, with semantics and support depending on version.

Do not insert these fields mechanically into every config; check the **official documentation for the running version** and actual impact. `query_offset` is not a fix for failed scrapes; it only shifts the evaluation timestamp and can make derived data **older**.

## 6. Meaning of `record`, `expr`, and `labels` in Each Rule

A rule:

```yaml
- record: job_route:http_requests:rate5m
  expr: |
    sum by (job, route) (
      rate(demo_http_requests_total{job="checkout"}[5m])
    )
  labels:
    owner: observability
```

is interpreted as follows:

1. Prometheus runs `expr` at the group's evaluation timestamp.
2. The expression returns an **instant vector**; each element has labels and a value.
3. For each valid element, Prometheus creates a sample carrying **metric name** equal to `record`, e.g., `job_route:http_requests:rate5m`.
4. Labels from the expression result are preserved, unless rule-level `labels` add or overwrite them.
5. The derived sample is written into TSDB at the evaluation timestamp corresponding to the rule's schedule.

For example, if the expression returns:

```text
{job="checkout",route="/checkout"} 30
{job="checkout",route="/orders"} 15
```

then with `labels: {owner: observability}`, the resulting time series may be:

```text
job_route:http_requests:rate5m{job="checkout",route="/checkout",owner="observability"} 30
job_route:http_requests:rate5m{job="checkout",route="/orders",owner="observability"} 15
```

**One rule can generate multiple series.** Output count depends on **the cardinality of the returned instant vector**, not one series per rule.

### `labels` Is Not `relabel_configs`

Recording rule `labels` operate **on the result after PromQL**. It does not alter labels of raw scraped metrics, does not change target discovery, and is not synonymous with `metric_relabel_configs` before ingestion.

For example:

```yaml
labels:
  env: production
```

will add or **overwrite the `env` label on the rule result**. If the expression mixes `staging` and `production` due to missing `env` in `sum by`, stamping `production` **does not turn a wrong aggregation into a right one**. Scope and labels must be defined **before** aggregating.

### Do Not Put Both `record` and `alert` on the Same Rule

A `rules:` element must have one clear behavior type. A recording rule uses `record`; an alerting rule uses `alert` (and may have `for`, labels, annotations). The examples below focus on **recording rules** and bring in alerting rules only in the usage section.

## 7. A Group Is an Evaluation Schedule Unit, Not Just a Logical Folder

Within the same group, Prometheus evaluates **rules sequentially in the order they appear**, with **the same evaluation timestamp assigned to the group**.

```yaml
groups:
  - name: checkout-derived-pipeline
    interval: 30s
    rules:
      - record: job_route:http_requests:rate5m
        expr: sum by (job, route) (rate(demo_http_requests_total[5m]))

      - record: job_route:http_errors:rate5m
        expr: |
          sum by (job, route) (
            rate(demo_http_requests_total{code=~"5.."}[5m])
          )

      - record: job_route:http_error_ratio:rate5m
        expr: |
          job_route:http_errors:rate5m
          /
          job_route:http_requests:rate5m
```

The order here is **intentional**: the first two recording rules create `rate5m` metrics, and then the third rule uses them to compute the ratio.

### What to Understand About Dependencies

- **Within the same group:** a later rule can reference samples just written by an earlier rule in the same evaluation cycle. Place producer rules before dependent rules.
- **Between two groups:** evaluation schedules and completion order are **not guaranteed**. If group B reads a metric created by group A, B may see the value from the **previous evaluation** or No data during startup cycles.
- **Between Prometheus servers:** if metrics arrive via federation/remote write, there is also transport lag, staleness, and external labels. Do not treat multi-server pipelines as instant transactions.
- **Do not create cycles:** rule A depending on B while B depends on A, or a rule referencing its own output metric, rarely has valid semantics and easily creates wrong feedback data; organize dependencies as a DAG and test.

### Single-Group Dependency Diagram

```mermaid
flowchart TD
  RAW["demo_http_requests_total"] --> R["job_route:http_requests:rate5m"]
  RAW --> E["job_route:http_errors:rate5m"]
  R --> Q["job_route:http_error_ratio:rate5m"]
  E --> Q
  Q --> G["Grafana / alerting"]
```

A group with too many heavy rules lengthens the completion time of each evaluation. Because rules run sequentially, an early heavy rule can delay all subsequent rules and contribute to missed iterations. Splitting groups by schedule/load is reasonable **provided** it does not break dependency constraints.

## 8. Evaluation Timestamp, PromQL Window, and Data Availability Time

Suppose:

```text
scrape_interval     = 15s
evaluation_interval = 30s

10:00:00  scrape succeeds
10:00:15  scrape succeeds
10:00:30  rule group evaluates at t=10:00:30
10:00:45  scrape succeeds
10:01:00  rule group evaluates at t=10:01:00
```

Expression:

```promql
sum by (job, route) (
  rate(demo_http_requests_total{job="checkout"}[5m])
)
```

reads samples in the 5-minute window up to the run's **evaluation timestamp**. The `job_route:http_requests:rate5m` result is written as a **new sample** at the time the rule runs, even though the input samples have their own scrape timestamps.

### What 5 Minutes Is and Is Not

- `[5m]` is `rate`'s **historical data window**.
- `interval: 30s` is the **rule evaluation cadence**.
- `scrape_interval: 15s` is the **raw collection cadence**.
- `--query.lookback-delta` relates to instant sample selection, not changing `[5m]`.
- `for: 2m` is an **alerting rule** property, not a recording rule property; it does not mean "record after 2 minutes" if placed by mistake.

These intervals must be designed together. For instance, a `rate[30s]` window over a 30-second scrape interval can frequently lack at least two samples due to scheduler jitter or a missed scrape; do not treat "setting equal intervals" as a guarantee of complete data.

### First Rule Run and Startup

Right after Prometheus starts, an exporter might only have one scraped sample. `rate(Counter[5m])` normally needs **at least two samples** in the window to produce a result; the recording rule may not emit series immediately. That is a valid result of insufficient data, not necessarily a YAML file error.

## 9. `expr` Must Produce Elements Usable as Derived Series

Prometheus recording rules work with **instant vector results** at an evaluation timestamp. An expression:

```promql
sum by (job, route) (
  rate(demo_http_requests_total[5m])
)
```

returns a vector that may contain:

```text
{job="checkout",route="/checkout"} 30
{job="checkout",route="/orders"} 15
```

When recorded under `job_route:http_requests:rate5m`, these are **two distinct time series**, distinguished by `route`. On the next cycle, if both continue producing output, Prometheus appends new samples to each series with the same identity.

### What If an Expression Returns Only a Scalar?

In PromQL, `scalar(3)` or a pure numeric operation can return a scalar result rather than an instant vector with labels for a recording rule to store as series. If the goal is to emit a constant sample, use a **valid vector**:

```yaml
groups:
  - name: illustrative-constant
    rules:
      - record: demo_constant
        expr: vector(1)
```

`vector(1)` produces one instant vector element with value 1 and no extra labels. **This is only an example to distinguish result types**, not a practical metric to write continuously in production. Converting a scalar result into a vector can be used deliberately, but there is little reason to record arbitrary constants if dashboards can render them directly.

### What Do `rate` and `increase` Output?

```promql
rate(demo_http_requests_total{job="checkout"}[5m])
```

gives each Counter series a value in **events/second**. Meanwhile:

```promql
increase(demo_http_requests_total{job="checkout"}[5m])
```

gives the **extrapolated increase over 5 minutes**. The two functions do not share the same unit, even though `increase(C[5m])` is algebraically close to `rate(C[5m]) * 300` under extrapolation semantics.

If you record:

```yaml
- record: job_route:http_requests:rate5m
  expr: |
    sum by (job, route) (
      rate(demo_http_requests_total[5m])
    )
```

then `rate5m` indicates the **input window**, and does **not** mean "the output is total requests in 5 minutes". This derived metric has values in **requests/second**.

### A Missing Sample Value Is Not a Sample with Value 0

If `rate(Counter[5m])` returns no series because the target disappeared, the Counter went stale, or only one sample exists, the recording rule does not fabricate a series equal to 0. This rule is crucial when using derived metrics for availability, error budget, and SLO calculations.

## 10. Series Identity: Metric Name, Label Set, and the `labels` Field

Each sample is stored under an identity:

```text
__name__="job_route:http_requests:rate5m"
job="checkout"
route="/checkout"
owner="observability"
```

Prometheus treats **metric name + label set** as the time series identity. If a rule runs repeatedly and produces the same identity, samples continue appending to that series at subsequent timestamps.

### Sources of Output Labels

| Source | Example | Notes |
| --- | --- | --- |
| `expr` preserving labels | `rate(metric[5m])` preserves many source labels | Can be high cardinality |
| `expr` aggregating labels | `sum by(job,route)(...)` | Keeps only labels in `by` |
| `expr` modifying labels | `label_replace(...)` | Must verify matching/collisions |
| Rule-level `labels` | `owner: observability` | Adds/overwrites after expression evaluates |
| Recording-rule `record` | `job_route:http_requests:rate5m` | Becomes the **new metric name**, not a business label |

### Avoid Overwriting Labels to Hide a Wrong Scope

Dangerous example:

```yaml
- record: service:http_requests:rate5m
  expr: |
    sum by (service) (
      rate(demo_http_requests_total[5m])
    )
  labels:
    cluster: production-eu
```

If raw data contains both `cluster=production-eu` and `cluster=staging-apac`, `sum by(service)` has already merged the two clusters into one. Stamping `cluster: production-eu` onto the result **cannot fix the wrong aggregation** — it even attaches a production label to a mixed non-production sum.

Better, preserve `cluster` when aggregating:

```promql
sum by (cluster, service) (
  rate(demo_http_requests_total[5m])
)
```

Afterward, if `labels: owner: observability` is genuinely needed as stable metadata, it can be added without altering cluster semantics.

### Label Collision

If two distinct elements from `expr` differ only by the `region` label, and rule-level `labels` overwrites both to the same `region="all"`, they can produce **the same output labelset**, breaking identity uniqueness or causing write/evaluation errors. Do not use `labels` as a way to sum series; to aggregate across regions, use proper `sum by(...)` **before** recording.

## 11. Naming Recording Metrics So They Read Clearly from the Expression

A helpful convention in the Prometheus ecosystem is:

```text
<label-level>:<transformed-metric-name>:<operations/window>
```

Examples:

| Recording metric name | Meaning |
| --- | --- |
| `job_route:http_requests:rate5m` | Total requests/s by job+route, rate computed from 5m window |
| `job_route:http_errors:rate5m` | Total errors/s by job+route, 5m rate window |
| `job_route:http_error_ratio:rate5m` | Errors/requests by job+route, fraction |
| `job_route:http_latency_bucket:rate5m` | Cumulative bucket rates by job+route+le |
| `job_route:http_latency_seconds:p95_5m` | p95 latency computed from 5m histogram, in seconds |
| `instance:filesystem_avail_bytes:sum` | Sum of available bytes by instance; only valid when summing makes sense |

This is a **readability convention**, not the sole required syntax. The `record` name must be a **valid metric name**; colons are permitted in Prometheus metric names and are commonly used to identify **derived/recorded** metrics.

### Do Not Turn Names Into Lies

- If the expression changes from `rate(C[5m])` to `rate(C[30m])`, the name `rate5m` becomes false.
- If `sum by(job,route)` is changed to `sum by(job)`, the `job_route` prefix is no longer accurate.
- If the output is a **fraction** `errors/requests`, appending `_percent` without multiplying by 100 misleads readers.
- If the output is **bytes/second**, do not name it as if it were total bytes.
- For histogram quantiles, `p95` does not imply **exact ground-truth precision**; it is an estimate from buckets.

A clear name does not replace documentation covering labels, source Counters, units, window, scope, and owner.

### Avoid Overwriting the Raw Metric Name

Do not write:

```yaml
- record: demo_http_requests_total
  expr: sum by(job) (rate(demo_http_requests_total[5m]))
```

because you are reusing the **raw Counter name** for a derived **rate**, causing data ambiguity and risking identity/source conflicts. Recording metrics should have **new names**, semantically accurate and easily distinguished from exporter metrics.

## 12. Designing Rules from Counters: `rate` Before `sum`

Suppose an exporter emits:

```text
demo_http_requests_total{job="checkout",instance="a",route="/checkout",code="200"} 1000
demo_http_requests_total{job="checkout",instance="a",route="/checkout",code="500"}   50
demo_http_requests_total{job="checkout",instance="b",route="/checkout",code="200"}  500
demo_http_requests_total{job="checkout",instance="b",route="/checkout",code="500"}   25
```

Two instances can restart at different times, causing Counters to reset independently. Therefore:

```promql
sum by (job, route) (
  rate(demo_http_requests_total{job="checkout"}[5m])
)
```

is the standard way to **`rate` each Counter series first**, and only then aggregate across `instance` and `code` by `job+route`.

### Why Not Aggregate Counters First?

An expression based on summing raw Counters first and then computing rate can mask resets when only one instance restarts. Moreover, the syntax `rate(sum(...)[5m])` is invalid if a range selector is placed directly after an aggregation without a subquery.

```promql
# DO NOT use as a standard pattern for Counter resets.
rate(
  (sum by (job, route) (demo_http_requests_total))[5m:30s]
)
```

This is a **syntactically valid subquery**, but not the recommended way to measure total requests/s across independent Counter resets. A sum can mask instance A's reset behind instance B's growth and produce wrong rates.

### Retained Labels Determine the Cardinality of the Recording Metric

| Expression | Resulting cardinality |
| --- | --- |
| `rate(Counter[5m])` | Across all source labels, potentially huge |
| `sum by(job,route)(rate(Counter[5m]))` | One series per job+route pair |
| `sum by(job)(rate(Counter[5m]))` | One series per job; loses route breakdown |
| `sum(rate(Counter[5m]))` | One total series across the entire selector scope if data exists |

Choose dimensions according to operational questions. If the checkout service runs in two clusters `prod-eu` and `prod-apac` with the same `job="checkout"`, keeping only `job,route` merges traffic from both clusters. If alerts have separate per-cluster owners, preserve `cluster` in the aggregation.

## 13. Building Multi-Stage Derived Series: Ratios Must Match Labels

Suppose the first two rules:

```yaml
- record: job_route:http_requests:rate5m
  expr: |
    sum by (job, route) (
      rate(demo_http_requests_total{job="checkout"}[5m])
    )

- record: job_route:http_errors:rate5m
  expr: |
    sum by (job, route) (
      rate(demo_http_requests_total{
        job="checkout",code=~"5.."
      }[5m])
    )
```

then the third rule:

```yaml
- record: job_route:http_error_ratio:rate5m
  expr: |
    job_route:http_errors:rate5m
    /
    job_route:http_requests:rate5m
```

performs **default one-to-one vector matching** on `job` and `route`. Because both source rules use `sum by(job,route)`, they share compatible label structures.

### When the Numerator Is Missing, the Ratio Does Not Automatically Become 0

Suppose an exporter only emits `code="500"` after an error has occurred at least once. Route `/orders` has never had any 5xx error series, yet it still has total requests. In that case:

```promql
job_route:http_errors:rate5m
/
job_route:http_requests:rate5m
```

may **produce no output for `/orders`**, not 0%. Never rely on a silent dashboard with no alert to conclude "there are no errors". You can initialize error Counter series at 0 in instrumentation or design a fallback **only when there is evidence of a healthy denominator and telemetry**.

### When the Denominator Equals 0

If both numerator and denominator exist and both equal 0, float division can yield `NaN`. If the denominator is 0 while the numerator is positive, the result can be `+Inf`. That is a **different state** from an empty vector caused by missing series.

For error-rate alerts, define how to handle **zero traffic**, **missing telemetry**, and Counter resets explicitly rather than blindly forcing everything to 0.

### A Small Label Change Can Break the Entire Pipeline

If the `errors` recording rule gets `labels: scope: "edge"` added before `ratio` runs, while `requests` has no `scope` label, default matching between the two recorded vectors **will fail to match**. To compute accurately, keep label sets consistent across all sources or intentionally choose `on(job,route)` after verifying uniqueness.

**Do not blindly fix vector-matching bugs with `ignoring(scope)`**; with multiple scopes, it can create duplicate matching keys and lead to many-to-one errors.

## 14. Histogram Recording Rules: Keep `le` When Computing Classic Quantiles

Classic latency histogram example:

```text
demo_http_request_duration_seconds_bucket{job="checkout",route="/checkout",le="0.1",...}
demo_http_request_duration_seconds_bucket{job="checkout",route="/checkout",le="0.3",...}
demo_http_request_duration_seconds_bucket{job="checkout",route="/checkout",le="1",...}
demo_http_request_duration_seconds_bucket{job="checkout",route="/checkout",le="+Inf",...}
```

A recording rule storing **aggregated bucket rates**:

```yaml
- record: job_route:http_latency_bucket:rate5m
  expr: |
    sum by (job, route, le) (
      rate(
        demo_http_request_duration_seconds_bucket{
          job="checkout"
        }[5m]
      )
    )
```

Because classic histograms encode bucket boundaries using the `le` label, **do not drop `le`** before computing `histogram_quantile`.

Downstream rule:

```yaml
- record: job_route:http_latency_seconds:p95_5m
  expr: |
    histogram_quantile(
      0.95,
      job_route:http_latency_bucket:rate5m
    )
```

The output is a float **estimated p95 in seconds**, potentially keeping `job`, `route` labels without `le`. It is not a Counter or a raw histogram, and it does not recover exact observations inside a bucket.

### Native Histograms Are Different

If the source is a **native histogram**, buckets live inside a single histogram sample instead of multiple float `_bucket{le=...}` series. An appropriate query might be:

```promql
histogram_quantile(
  0.95,
  sum by (job, route) (
    rate(demo_http_request_duration_seconds{job="checkout"}[5m])
  )
)
```

This expression **only makes sense when the source metric actually contains native histogram samples** and the server/storage supports them. Do not rename `_bucket` to the base name expecting Prometheus to emit native histograms.

### Why Avoid Recording Too Many Quantile Metrics?

Once you have recorded bucket rates, dashboards can compute p50/p95/p99 relatively cheaply over a reduced-cardinality series set. Separately recording dozens of percentiles × routes × clusters × windows multiplies TSDB series and management overhead. Only pre-record quantiles that are genuinely consumed by many callers or require consistent evaluation timing.

## 15. Put Dependent Rules in One Group or Split Into Multiple Groups?

### Option A — Same Group, Explicit Order

```yaml
groups:
  - name: checkout-pipeline
    interval: 30s
    rules:
      - record: job_route:http_requests:rate5m
        expr: sum by (job, route) (rate(demo_http_requests_total[5m]))

      - record: job_route:http_errors:rate5m
        expr: |
          sum by (job, route) (
            rate(demo_http_requests_total{code=~"5.."}[5m])
          )

      - record: job_route:http_error_ratio:rate5m
        expr: |
          job_route:http_errors:rate5m
          /
          job_route:http_requests:rate5m
```

**Pros:** clear dependency, single evaluation schedule, later rules read results already written by earlier rules in the same group. **Cons:** all rules share one schedule; one slow rule affects the rest.

### Option B — Two Groups, Suited for Independent Needs

```yaml
groups:
  - name: checkout-rates
    interval: 30s
    rules:
      - record: job_route:http_requests:rate5m
        expr: sum by (job, route) (rate(demo_http_requests_total[5m]))

  - name: node-capacity
    interval: 2m
    rules:
      - record: instance:filesystem_avail_bytes:sum
        expr: sum by (instance) (node_filesystem_avail_bytes)
```

The two groups are independent, so splitting them allows separate intervals and workload management. That is a much better split than separating `checkout-rates` and `checkout-ratios` into two groups when the goal is for ratios to read rates from **the current cycle**.

### When Cross-Group Dependencies Are Unavoidable

A large system might want a rates group every 30s and an SLO group every 1m. In that case, accept that the SLO group may use the recording rule's most recent evaluated sample rather than a snapshot updated at the exact same timestamp. Design thresholds, query windows, and latency budgets accordingly, and avoid documenting it as if global group ordering exists.

## 16. Controlled Cardinality Reduction with Recording Rules

A rule can **reduce series count** via aggregation, but it can also **bloat TSDB** by writing duplicate copies of data with many labels.

Suppose a raw HTTP metric has dimensions:

```text
instances = 20
routes    = 12
methods   = 4
codes     = 6

Up to 20 × 12 × 4 × 6 = 5,760 raw series
```

If you record:

```yaml
- record: demo:http_requests:rate5m
  expr: rate(demo_http_requests_total[5m])
```

then the output can still generate up to **5,760 derived series** (not counting other labels), differing only in metric name. Recording multiple windows multiplies cardinality further.

Instead:

```yaml
- record: job_route:http_requests:rate5m
  expr: |
    sum by (job, route) (
      rate(demo_http_requests_total[5m])
    )
```

if it answers the business question, reduces this to roughly **12 series/job** for 12 routes in a single-job assumption. This cost reduction is not free: Prometheus still has to read the raw series to **evaluate the rule**, and still keeps raw data until retention expires; the main win is lighter downstream queries and a low-cardinality recording metric.

### Three Other Risk Patterns

1. **Dynamic labels** like `user_id`, `request_id`, raw URLs containing order IDs, or trace IDs: each label combination creates a separate identity and can explode series in both raw and recorded output.
2. **Duplicate source streams**: two jobs scrape the same exporter, or two HA Prometheus replicas are queried through a backend without deduplication; `sum` can double-count before recording.
3. **Aggregating the wrong scope**: reducing cardinality with `sum by(service)` can mix production/staging or multiple clusters sharing a service name. "Fewer series" does not mean a correct metric.

### Use `limit` as a Safety Guardrail, Not a Data Filter

A group on supported Prometheus versions can set:

```yaml
groups:
  - name: checkout-cardinality-guard
    interval: 30s
    limit: 2000
    rules:
      - record: job_route:http_requests:rate5m
        expr: |
          sum by (job, route) (
            rate(demo_http_requests_total[5m])
          )
```

`limit` caps the number of series/alerts a rule can generate under the supported version's semantics; if exceeded, the rule may **fail evaluation** rather than "taking the first 2,000 series". Do not treat it as a fair sampling mechanism or a substitute for label/cardinality design. Alert on rule evaluation failures.

## 17. No Data, Zero, NaN, and Staleness of Derived Series

Suppose the recording rule:

```yaml
- record: service:http_error_ratio:rate5m
  expr: |
    sum by (service) (
      rate(demo_http_requests_total{code=~"5.."}[5m])
    )
    /
    sum by (service) (
      rate(demo_http_requests_total[5m])
    )
```

Consider the states:

| Raw data state | Expression result | Recording rule behavior to understand |
| --- | --- | --- |
| Errors and requests exist | A float ratio | Writes corresponding sample |
| Error Counter has a valid 0 series | Numerator has rate=0 | May write ratio=0 if denominator is positive |
| No error series for the service | Empty numerator | Ratio may be empty; **does not write 0 automatically** |
| Requests exist but total rate=0 | Denominator 0 | May yield `NaN`/`Inf`, not a trustworthy ratio |
| Target scrape fails or target removed | Instant metric may be stale | Rule output may disappear; range rate still reads old samples briefly |
| Query has parse/execution error | Evaluation fails | Do not treat rule as healthy; inspect health/error metrics |

### A Recording Metric Stops Receiving New Samples

When a rule previously emitted a series but later evaluations stop returning it, Prometheus handles staleness per recording rule semantics. **Historical old samples can still be read** by range queries within retention, though instant queries may no longer return an active series. Do not use `last_over_time(recorded_metric[1h])` and claim the metric is still actively updating.

### Relationship with Alerting Rules

An alert:

```promql
service:http_error_ratio:rate5m > 0.05
```

will not fire if there are no input series. Therefore, you need **separate source-data/scrape/inventory alerts** rather than treating the absence of error alerts as a healthy service.

### Recording Rules Do Not "Backfill" History

When you add a recording rule today, Prometheus **does not retroactively rerun all historical evaluations** for the past month and populate past time series. Rules generate samples from evaluations after they are loaded. Historical backfilling, if truly needed, is a separate administrative workflow requiring TSDB compatibility and data verification, not default `rule_files` behavior.

## 18. Self-Contained Lab: HTTP Metrics Source and a Multi-Stage Recording Rule Group

The lab uses Docker Compose to run:

1. A custom **Python exporter** emitting HTTP Counters and a classic latency histogram.
2. A **Prometheus** instance scraping the exporter and evaluating recording rules.
3. A rule file with `rate → aggregate → ratio/p95` calculations and an alert referencing a derived metric.
4. A `promtool` unit-test file to verify outputs without waiting to accumulate real traffic.

To keep the math easy to explain, the exporter simulates two workers `a`/`b` inside **the same HTTP endpoint**. The workers are **simulated labels** in metrics; they are not two separate Docker containers, Pods, or active targets.

### Expected Counter Rate Distribution

| Route | Worker | HTTP code | Requests/second |
| --- | --- | --- | ---: |
| `/checkout` | a | 200 | 18 |
| `/checkout` | a | 500 | 2 |
| `/checkout` | b | 200 | 9 |
| `/checkout` | b | 500 | 1 |
| `/orders` | a | 200 | 10 |
| `/orders` | a | 500 | 0 |
| `/orders` | b | 200 | 5 |
| `/orders` | b | 500 | 0 |

Thus:

```text
/checkout:
  total rate = 18 + 2 + 9 + 1 = 30 requests/s
  5xx rate  = 2 + 1          =  3 errors/s
  ratio     = 3 / 30         =  0.10 (10%)

/orders:
  total rate = 10 + 0 + 5 + 0 = 15 requests/s
  5xx rate  = 0
  ratio     = 0 / 15          = 0 (0%)
```

Notably, the lab **emits a 500 error Counter with value 0** for `/orders`. As a result, this route has a **valid numerator of 0** rather than a missing 5xx series. That is part of the simulated data contract; many production client libraries only create a series after the first event occurs, so always check the real source's initialization logic.

### 18.1. Directory Tree in the Practice Environment

On Linux/macOS or a POSIX terminal with Docker Compose:

```bash
mkdir -p prometheus-recording-lab/config
mkdir -p prometheus-recording-lab/exporter
mkdir -p prometheus-recording-lab/rules
mkdir -p prometheus-recording-lab/tests
cd prometheus-recording-lab
```

File tree:

```text
prometheus-recording-lab/
├── compose.yaml
├── config/
│   └── prometheus.yml
├── exporter/
│   └── exporter.py
├── rules/
│   └── checkout.rules.yml
└── tests/
    └── checkout.test.yml
```

In this lesson, all of the above files are **examples for learners to create in a separate lab directory**. The worker does not create them on your machine; only the assigned lesson Markdown file is modified.

### 18.2. Python Exporter Generating Counters and Classic Histogram

Create `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from math import inf, isinf
from time import monotonic

STARTED = monotonic()

# (route, worker, code, requests per second)
HTTP_RATES = [
    ("/checkout", "a", "200", 18),
    ("/checkout", "a", "500", 2),
    ("/checkout", "b", "200", 9),
    ("/checkout", "b", "500", 1),
    ("/orders", "a", "200", 10),
    ("/orders", "a", "500", 0),
    ("/orders", "b", "200", 5),
    ("/orders", "b", "500", 0),
]

# Each row represents duration and observations per second.
# Total histogram observations must match HTTP_RATES for that route/worker.
LATENCIES = {
    ("/checkout", "a"): [(0.08, 12), (0.25, 7), (0.85, 1)],
    ("/checkout", "b"): [(0.08, 5), (0.25, 4), (0.85, 1)],
    ("/orders", "a"): [(0.08, 7), (0.25, 3)],
    ("/orders", "b"): [(0.08, 4), (0.25, 1)],
}

BUCKETS = [0.1, 0.3, 0.5, 1.0, inf]


def http_counter_lines(elapsed: float):
    name = "demo_http_requests_total"
    out = [
        "# HELP demo_http_requests_total Synthetic HTTP request count.",
        "# TYPE demo_http_requests_total counter",
    ]
    for route, worker, code, per_second in HTTP_RATES:
        labels = (
            f'service="checkout",route="{route}",'
            f'worker="{worker}",code="{code}"'
        )
        value = int(elapsed * per_second)
        out.append(f"{name}{{{labels}}} {value}")
    return out


def latency_histogram_lines(elapsed: float):
    name = "demo_http_request_duration_seconds"
    out = [
        "# HELP demo_http_request_duration_seconds Synthetic latency in seconds.",
        "# TYPE demo_http_request_duration_seconds histogram",
    ]
    for (route, worker), distribution in LATENCIES.items():
        labels = f'service="checkout",route="{route}",worker="{worker}"'
        count = sum(weight for _, weight in distribution)
        duration_sum = sum(
            duration * weight for duration, weight in distribution
        )

        for upper in BUCKETS:
            inclusive = sum(
                weight for duration, weight in distribution
                if duration <= upper
            )
            bound = "+Inf" if isinf(upper) else f"{upper:g}"
            out.append(
                f'{name}_bucket{{{labels},le="{bound}"}} '
                f"{int(elapsed * inclusive)}"
            )

        out.append(f"{name}_sum{{{labels}}} {elapsed * duration_sum:.6f}")
        out.append(f"{name}_count{{{labels}}} {int(elapsed * count)}")
    return out


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Unknown endpoint")
            return

        elapsed = max(0, monotonic() - STARTED)
        lines = http_counter_lines(elapsed)
        lines += latency_histogram_lines(elapsed)
        data = ("\n".join(lines) + "\n").encode("utf-8")

        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

In the code:

- Counters grow with **elapsed seconds**, then are emitted as integers. Hence rates are expected to approximate the table numbers once enough samples accumulate.
- `_bucket` counters are **cumulative by `le`**; `_count` equals the `+Inf` bucket for each route/worker.
- `_sum` has units of accumulated seconds of durations, not p95.
- The `worker` label is a simulated dimension with controlled cardinality; the recording rule deliberately **drops** it to bring metrics to route level.
- When the exporter process restarts, Counters reset; `rate` over each raw series can handle resets provided enough samples exist in the window.

**Warning:** this is a lab program without TLS, authentication, production readiness, or control-plane policy. Do not expose it to the Internet and do not treat synthetic figures as real traffic.

### 18.3. Prometheus Config and Rule File Path

Create `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/*.rules.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: checkout
    metrics_path: /metrics
    scrape_interval: 10s
    static_configs:
      - targets: ["checkout-exporter:8000"]
        labels:
          env: lab
```

The `checkout` job automatically attaches `job="checkout"` and `instance="checkout-exporter:8000"` to raw metrics, while `env="lab"` comes from static target labels. Raw metrics also carry `service/route/worker/code` from the exporter.

The lab rules deliberately aggregate by **`job,route`**, so the output **does not automatically keep** `instance,env,service,worker,code` unless those fields are added in rule-level labels. This choice keeps the focus on per-route semantics for a single job.

### 18.4. Docker Compose

Create `compose.yaml`:

```yaml
services:
  checkout-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./rules:/etc/prometheus/rules:ro
      - ./tests:/etc/prometheus/tests:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - checkout-exporter

volumes:
  prometheus-data:
```

Image tags are **version-pinned lab examples**, not claims of the latest release or guarantees of indefinite security support. For production, consult release notes, registry security patches, and digest-pinning policies.

The Prometheus port binds only to the host loopback; the exporter publishes no host port. On the Compose network, Prometheus reaches the exporter via the service name `checkout-exporter`. `depends_on` only orders container creation; it **does not guarantee the application is ready**.

## 19. Lab Rule File: From Raw Counter to Ratio and p95

Create `rules/checkout.rules.yml`:

```yaml
groups:
  - name: checkout-recording-and-alerts
    interval: 30s
    rules:
      # 1. Requests per second, per job and route.
      - record: job_route:http_requests:rate5m
        expr: |
          sum by (job, route) (
            rate(
              demo_http_requests_total{job="checkout"}[5m]
            )
          )

      # 2. 5xx events per second, same output labels as requests.
      - record: job_route:http_errors:rate5m
        expr: |
          sum by (job, route) (
            rate(
              demo_http_requests_total{
                job="checkout",code=~"5.."
              }[5m]
            )
          )

      # 3. Ratio depends on the first two rules in the same group.
      - record: job_route:http_error_ratio:rate5m
        expr: |
          job_route:http_errors:rate5m
          /
          job_route:http_requests:rate5m
        labels:
          team: platform

      # 4. Classic histogram bucket rates; preserve le.
      - record: job_route:http_latency_bucket:rate5m
        expr: |
          sum by (job, route, le) (
            rate(
              demo_http_request_duration_seconds_bucket{
                job="checkout"
              }[5m]
            )
          )

      # 5. Estimate p95 from the previously recorded bucket rates.
      - record: job_route:http_latency_seconds:p95_5m
        expr: |
          histogram_quantile(
            0.95,
            job_route:http_latency_bucket:rate5m
          )
        labels:
          team: platform

      # 6. Alerting rule consumes the derived ratio.
      - alert: CheckoutErrorRatioTooHigh
        expr: |
          job_route:http_error_ratio:rate5m{
            job="checkout",
            route="/checkout"
          } > 0.05
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Checkout error ratio exceeded 5% in lab"
          description: "Inspect raw Counters and group evaluation."
```

### Reading the Structure Top to Bottom

| Order | Rule | Input | Output |
| ---: | --- | --- | --- |
| 1 | `job_route:http_requests:rate5m` | Raw Counter across workers/codes | Requests/second by job+route |
| 2 | `job_route:http_errors:rate5m` | Raw Counter with code 5xx only | 5xx/second by job+route |
| 3 | `job_route:http_error_ratio:rate5m` | Two recorded rates above | Fraction 0–1 by job+route, adding team label |
| 4 | `job_route:http_latency_bucket:rate5m` | Raw classic buckets | Bucket rate by job+route+le |
| 5 | `job_route:http_latency_seconds:p95_5m` | Recorded bucket rates | Estimated p95, unit seconds, adding team label |
| 6 | `CheckoutErrorRatioTooHigh` | Recorded error ratio | Pending/firing alert state |

**Key takeaway:** the group **executes sequentially**, so the ratio rule comes **after** the rates and the p95 rule comes **after** the recorded buckets. Rule-level `labels: team: platform` is added only to **ratio/p95 outputs**, avoiding breaking vector matching on the first two rate rules.

### Predicting Quantitative Results

Once enough samples exist and the scheduler has run:

```text
job_route:http_requests:rate5m{job="checkout",route="/checkout"}  ~30
job_route:http_requests:rate5m{job="checkout",route="/orders"}    ~15

job_route:http_errors:rate5m{job="checkout",route="/checkout"}    ~3
job_route:http_errors:rate5m{job="checkout",route="/orders"}      0

job_route:http_error_ratio:rate5m{
  job="checkout",route="/checkout",team="platform"
}  ~0.10

job_route:http_error_ratio:rate5m{
  job="checkout",route="/orders",team="platform"
}  0
```

`rate` figures may deviate slightly from integers due to scrape timing, integer Counter truncation, extrapolation, and startup. `p95` is an **estimate from buckets**, not the exact duration of any specific request. In the simulated histogram, the `/checkout` route has 30 observations/second; cumulative buckets have ≤0.3s = 28/s, ≤0.5s = 28/s, and ≤1s = 30/s, so interpolated p95 is around **0.625s** with that bucket layout.

### Why Do `worker`, `code`, or `instance` Disappear from Output?

The rate rules use `sum by(job,route)`, aggregating all workers/codes/instances within the selector scope. That is intentional for a route-level metric. If you want to isolate failures per worker, you need another rule or must keep `worker` in `by`, along with a cardinality evaluation.

## 20. Starting the Lab and Verifying Rule Loading

From the `prometheus-recording-lab` directory containing all created files:

```bash
# Validate Compose model.
docker compose config

# Validate Prometheus config AND referenced rule files.
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

# Validate the specific rule file.
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules/checkout.rules.yml

# Start exporter and Prometheus.
docker compose up -d
docker compose ps
docker compose logs --tail=100 prometheus
```

Open `http://127.0.0.1:9090`:

- **Status → Targets:** job `checkout` reaches UP once the exporter is ready.
- **Status → Rules:** shows group `checkout-recording-and-alerts`, 5 recording rules, and 1 alert.
- **Query UI:** run the raw metric first, then search for the new recording metrics.

Check via HTTP API:

```bash
curl -fsS 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=record'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=alert'
```

Inspect the API output by `status` and `data.groups`, rather than reading HTTP status 200 alone and claiming rules ran successfully. Immediately after startup, some recording metrics may not appear yet because `rate[5m]` needs **two samples in the window** plus at least one subsequent group evaluation.

### Querying Outputs After Stabilization

```promql
up{job="checkout"}
```

```promql
job_route:http_requests:rate5m{job="checkout"}
```

```promql
job_route:http_errors:rate5m{job="checkout"}
```

```promql
job_route:http_error_ratio:rate5m{job="checkout",team="platform"}
```

```promql
job_route:http_latency_bucket:rate5m{job="checkout",le="+Inf"}
```

```promql
job_route:http_latency_seconds:p95_5m{job="checkout"}
```

Expect `/checkout` error ratio around 10% and `/orders` equal to 0%; alert `CheckoutErrorRatioTooHigh` can transition from **pending** to **firing** if subsequent evaluations continue returning ratio >5% for `for: 1m`.

**Note:** a firing alert in Prometheus does **not** mean a notification was sent. Receiving notifications requires configuring Alertmanager, receivers, routing, and testing delivery; this lab intentionally focuses on rule evaluation.

## 21. Unit Testing Recording Rules with `promtool test rules`

`promtool check rules` validates **syntax/formatting** but does not prove error ratios, units, labels, or dependency ordering are right. To test semantics against **known data**, use `promtool test rules` with synthetic series and expected outcomes.

### 21.1. Create `tests/checkout.test.yml`

```yaml
rule_files:
  - /etc/prometheus/rules/checkout.rules.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      # /checkout worker a: 18 successful + 2 failed requests/s.
      - series: 'demo_http_requests_total{job="checkout",route="/checkout",worker="a",code="200"}'
        values: '0 1080 2160 3240 4320 5400 6480'
      - series: 'demo_http_requests_total{job="checkout",route="/checkout",worker="a",code="500"}'
        values: '0 120 240 360 480 600 720'

      # /checkout worker b: 9 successful + 1 failed requests/s.
      - series: 'demo_http_requests_total{job="checkout",route="/checkout",worker="b",code="200"}'
        values: '0 540 1080 1620 2160 2700 3240'
      - series: 'demo_http_requests_total{job="checkout",route="/checkout",worker="b",code="500"}'
        values: '0 60 120 180 240 300 360'

      # /orders deliberately has an initialized zero-error Counter.
      - series: 'demo_http_requests_total{job="checkout",route="/orders",worker="a",code="200"}'
        values: '0 600 1200 1800 2400 3000 3600'
      - series: 'demo_http_requests_total{job="checkout",route="/orders",worker="a",code="500"}'
        values: '0 0 0 0 0 0 0'
      - series: 'demo_http_requests_total{job="checkout",route="/orders",worker="b",code="200"}'
        values: '0 300 600 900 1200 1500 1800'
      - series: 'demo_http_requests_total{job="checkout",route="/orders",worker="b",code="500"}'
        values: '0 0 0 0 0 0 0'

    promql_expr_test:
      - expr: 'job_route:http_requests:rate5m{job="checkout",route="/checkout"}'
        eval_time: 6m
        exp_samples:
          - labels: 'job_route:http_requests:rate5m{job="checkout",route="/checkout"}'
            value: 30

      - expr: 'job_route:http_requests:rate5m{job="checkout",route="/orders"}'
        eval_time: 6m
        exp_samples:
          - labels: 'job_route:http_requests:rate5m{job="checkout",route="/orders"}'
            value: 15

      - expr: 'job_route:http_errors:rate5m{job="checkout",route="/checkout"}'
        eval_time: 6m
        exp_samples:
          - labels: 'job_route:http_errors:rate5m{job="checkout",route="/checkout"}'
            value: 3

      - expr: 'job_route:http_errors:rate5m{job="checkout",route="/orders"}'
        eval_time: 6m
        exp_samples:
          - labels: 'job_route:http_errors:rate5m{job="checkout",route="/orders"}'
            value: 0

      - expr: 'job_route:http_error_ratio:rate5m{job="checkout",route="/checkout"}'
        eval_time: 6m
        exp_samples:
          - labels: 'job_route:http_error_ratio:rate5m{job="checkout",route="/checkout",team="platform"}'
            value: 0.1

      - expr: 'job_route:http_error_ratio:rate5m{job="checkout",route="/orders"}'
        eval_time: 6m
        exp_samples:
          - labels: 'job_route:http_error_ratio:rate5m{job="checkout",route="/orders",team="platform"}'
            value: 0
```

**Key point:** input series increase steadily at each 1-minute step. At 6 minutes, `rate(...[5m])` has enough samples for each Counter. The `ratio` rule in the same group is evaluated after the two recorded rates, so the test verifies **both the calculation and the dependency relationship**.

### 21.2. Run the Test in the Right Container/Mount

```bash
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  test rules /etc/prometheus/tests/checkout.test.yml
```

When it PASSES, `promtool` confirms the declared outputs match the test data under the Prometheus semantics in that image. If it FAILS, inspect the **diff between expected and actual samples**, especially `team` labels, rate values, series counts, and recording rule order.

**Unit test limitations:** it does not test target discovery, network, scrape path, Docker ports, or production performance. For the p95 rule, the test file above **does not provide histogram input series yet**, so it does not verify p95 latency. To test histogram rules, add classic bucket `input_series` with `le` and expected quantiles; do not claim the entire pipeline is mathematically verified just because ratio tests PASS.

### 21.3. Intentionally Reorder Rules to Test

In a copy of the lab file, place `job_route:http_error_ratio:rate5m` **before** the two rates, then rerun `promtool test rules`. Expect the unit test at the evaluation time to potentially stop matching expected results because the dependency is ordered wrongly within the same group.

**Do not make this broken edit in production.** Restore rates before ratio after finishing the experiment. In subsequent cycles, the ratio might see rate samples from the **previous** evaluation; that makes it even more important for tests to check exact timestamps and dependencies rather than just seeing "some number".

### 21.4. Add Alert Tests When Needed

Besides `promql_expr_test`, `promtool test rules` supports `alert_rule_test` with `eval_time` and expected alerts/labels/annotations per the installed version's syntax. Even if a module has separate Quiz/Case Study steps, maintain **recording rule unit tests** in your team's ops repo rather than relying on theoretical answers to verify a pipeline.

## 22. Reloading Rule Files Safely: Validate → Reload → Verify

When changing `rule_files` or rule file contents, distinguish:

- **File saved** on host or in Git.
- **Prometheus container sees the right file** via mount/bundle/operator.
- **Config/rules passed validation**.
- **Prometheus reloaded/restarted successfully**.
- **Group evaluated** and created new series with expected labels/values.

Only when all steps are complete should a recording rule change be considered active.

### 22.1. Pre-Apply Checks

In the lab:

```bash
docker compose config

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules/checkout.rules.yml

docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  test rules /etc/prometheus/tests/checkout.test.yml
```

These commands do not **guarantee** real targets are up or that PromQL has data in production. They only check configuration aspects and defined test logic.

### 22.2. Reload Mechanisms

Prometheus supports configuration reload requests via appropriate operational mechanisms:

- **SIGHUP** to the Prometheus process on systems with proper signal handling.
- **HTTP POST `/-/reload`** if the server has `--web.enable-lifecycle` enabled and the endpoint is restricted within allowed boundaries.
- **Restart/rollout** via deployment tooling (systemd, Docker Compose, Prometheus Operator, or GitOps) when appropriate.

The Compose lab in Section 18 **does not enable `--web.enable-lifecycle`**, so do not run an HTTP reload expecting it to work. In an isolated lab environment, when adding a new config/mount you can recreate the service:

```bash
docker compose up -d --force-recreate prometheus
```

In production, never expose the HTTP lifecycle endpoint publicly or restart without accounting for HA availability, rule evaluation continuity, Alertmanager notifications, and query impact. All reloads must follow team policy.

### 22.3. Post-Load Verification

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=record'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=alert'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
```

`/api/v1/status/config` helps verify the loaded Prometheus configuration (API access permissions may be required in organizational environments). To confirm specific rule contents, use `/api/v1/rules` and check group name, recording/alert rule names, `query`, health, and evaluation timestamp/duration when returned by the API.

Next query the output:

```promql
job_route:http_error_ratio:rate5m{job="checkout",team="platform"}
```

A rule appearing in the API does not prove it **has ever written a sample**. It could be waiting for its first tick, missing inputs, failing evaluation, or producing an empty output vector.

### 22.4. Rollback

If a change increases rule evaluation failures, creates too many series, or emits wrong labels:

1. Keep the previously working config/rules revision under version control.
2. Restore the exact revision and mounts, and revalidate.
3. Reload/roll out safely, verifying rule groups and outputs.
4. Note that new/bad derived series remain stored in TSDB history until retention expires; rolling back **does not delete** samples already written during the broken config window.
5. Inspect affected dashboards/alerts and add regression tests.

Do not try to "fix a query error" by deleting the WAL or the entire TSDB. That is a high-risk operation unrelated to fixing group/rule YAML.

## 23. Monitoring Rule Evaluation Health and Cost

The rule engine itself must be monitored like a workload. A group with a 30s interval that takes 35s to finish can **miss evaluation cycles**, creating lag and impacting dashboards/alerts.

Commonly used Prometheus self-monitoring metrics:

```promql
# Were there rule evaluation failures in the last 10 minutes?
increase(prometheus_rule_evaluation_failures_total[10m])
```

```promql
# Were any rule group evaluations missed?
increase(prometheus_rule_group_iterations_missed_total[10m])
```

```promql
# How long did the group take on its most recent evaluation?
prometheus_rule_group_last_duration_seconds
```

```promql
# Configured interval for the group (if metric exists in version).
prometheus_rule_group_interval_seconds
```

You can compare:

```promql
prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
```

**Condition:** both metrics have matching labels on the running Prometheus instance, and group metrics are exposed by that version. If they do not match, an empty query does not prove the group is pressure-free; inspect raw metrics/labels first.

### Warning Signs to Watch For

| Symptom | Risk | Investigation |
| --- | --- | --- |
| Rule `health=bad` in API | Query error, duplicate series, limit exceeded | Error message, query labels, PromQL semantics |
| Evaluation failures rising | Derived metric not generated consistently | `prometheus_rule_evaluation_failures_total`, logs |
| Missed iterations rising | Group too heavy or scheduler overloaded | Group duration, interval, engine load |
| Duration close to interval | Little headroom for scrape/query workload | Optimize aggregation, split independent groups, recording pipeline |
| Derived cardinality growing fast | New labels/dynamic routes/owner changes | `count`, `count by`, TSDB series, top labels |
| Derived output stale | Input missing or rule stopped returning series | `up`, raw metric, instant/range query |
| Dashboard shows old numbers | Rule interval, Grafana reducer, stale data | Series timestamp, rule last evaluation |
| Rules present but no samples | Not enough `rate` samples or empty selector | `count_over_time`, raw sources, range query |

### Be Careful When Measuring "Freshness" of a Recorded Metric

```promql
time() - timestamp(
  job_route:http_requests:rate5m{job="checkout"}
)
```

This expression measures the age of **the recorded sample still selected by an instant vector**; if the series is already stale or does not exist, it returns an empty vector rather than generating a huge number. Combine it with expected inventory/`absent` checks for mandatory metrics.

Furthermore, a recent recorded sample timestamp **does not guarantee fresh underlying source data** if `expr` intentionally uses `offset` or range functions still evaluating over historical samples. Source evaluation also requires checking scrape health and raw metric freshness.

## 24. Using Recording Rules from Grafana and Alerting Rules

### Can Grafana Use a Recording Metric Like a Raw Metric?

Yes, because outputs are **real time series in TSDB**. A Grafana panel can query:

```promql
job_route:http_requests:rate5m{job="checkout"}
```

and another panel:

```promql
job_route:http_error_ratio:rate5m{job="checkout",team="platform"}
```

However, units must be clearly documented:

| Recorded metric | Unit | Appropriate panel |
| --- | --- | --- |
| `job_route:http_requests:rate5m` | requests/s | Throughput time series |
| `job_route:http_errors:rate5m` | errors/s | Error throughput time series |
| `job_route:http_error_ratio:rate5m` | fraction (0–1) | Error ratio, formatted as % |
| `job_route:http_latency_bucket:rate5m` | cumulative observations/s by `le` | Source for quantiles, SLO fraction |
| `job_route:http_latency_seconds:p95_5m` | seconds | Latency p95 |

### Do Not Apply `rate` Again to a Metric That Is Already a Rate

**Wrong:**

```promql
rate(job_route:http_requests:rate5m[5m])
```

A recorded metric is a **gauge-like float rate estimate** written at each rule evaluation, not a raw Counter. `rate` on it computes the rate of change of a rate (units are no longer requests/s) and is semantically wrong if you want request throughput. Use the recorded rate directly or `avg_over_time(recorded_rate[W])` when smoothing throughput under appropriate assumptions.

### Alerts from Derived Metrics

```yaml
groups:
  - name: checkout-error-ratio-alert
    interval: 30s
    rules:
      - alert: CheckoutErrorRatioTooHigh
        expr: |
          job_route:http_error_ratio:rate5m{
            job="checkout"
          } > 0.05
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Checkout error ratio exceeds 5%"
```

This is **an alternative group for illustration**; do not load it concurrently with the same-named alert in the lab without checking for duplicates. `for: 5m` requires the expression to stay true across multiple evaluations; it does **not** alter the `rate[5m]` window used by the source recording rule.

### Do Not Treat Derived Metrics as the Sole Source of Truth

When error ratio is empty due to missing numerator, an alert on recorded ratio may **stop firing**. You need checks such as:

```promql
up{job="checkout"} == 0
```

```promql
# For mandatory metrics, UP targets must still have raw Counters.
(up{job="checkout"} == 1)
unless on (job, instance)
demo_http_requests_total{job="checkout"}
```

With autoscaling or targets dropped from discovery, you also need expected inventory to detect targets **missing `up`**. For raw metrics only emitted after the first event, design metric initialization/data contracts before enabling missing-metric alerts.

## 25. Good Recording Rule Design Patterns and Anti-Patterns

| Need | Good pattern | Anti-pattern / risk |
| --- | --- | --- |
| Total requests/s | `sum by(job,route)(rate(C[5m]))` | `rate(sum(C)[5m:])` easily masks resets |
| Error ratio | Total error rate / total request rate **with same labels** | Dividing two vectors differing by `code`, empty result |
| p95 classic histogram | `histogram_quantile(0.95,sum by(le,job,route)(rate(B[5m])))` | Dropping `le`, losing boundaries |
| p95 from recorded buckets | `histogram_quantile(0.95,job_route:http_latency_bucket:rate5m)` | Calling `rate` again on recorded rate |
| Resource sum by service | Aggregate on exact `cluster,namespace,service` | `sum by(service)` alone mixes clusters |
| Derived series with owner | Rule `labels: team: platform` after valid expression | Overwriting `env` to mask staging data |
| Prevent cardinality explosion | Aggregate away unneeded dimensions | Recording per `request_id`/raw path |
| Pipeline dependencies | Rates before ratio in the same group | Ratio before rates or uncontrolled group split |
| Handling missing metrics | Independent scrape/presence alerts | `or vector(0)` hiding telemetry outages |
| Rule verification | `promtool check rules` + `test rules` + API | Looking only at YAML and assuming it runs |

### Three Criteria Before Adding a New Recording Metric

**1. Who consumes it?** Which dashboards/alerts/queries run repeatedly; does pre-recording genuinely cut query cost or just duplicate series?

**2. What is the data contract?** Are metric name, units, labels, window, aggregation level, and missing/zero/NaN handling clearly defined?

**3. What are the cost and lifecycle?** How many output series, how long does the group take, is retention suitable, and is there a migration/rollback plan for schema changes?

If these three questions cannot be answered, **keeping a direct PromQL query** is often easier to maintain than adding another recording rule.

## 26. Runbook: Recording Rule Exists, Yet Derived Metric Is Wrong or Missing

### Symptom-Based Diagnostic Table

| Symptom | Common cause | How to check |
| --- | --- | --- |
| `promtool check rules` reports error | Malformed YAML, PromQL parse error, invalid metric name | File/line in output, `groups[].rules[]` structure |
| Group missing from API | File does not match `rule_files`, wrong mount, failed reload | `/api/v1/status/config`, `/api/v1/rules`, logs |
| Group exists but no output yet | Just started, fewer than two samples for `rate`, empty selector | Raw metrics, `count_over_time`, time range |
| Group has output but values are off | Wrong unit, wrong label aggregation, Counter reset | Run `expr` directly and compare with source |
| Derived ratio empty while both sources have data | Mismatched labels, rule-level label added to one side only | Inspect raw labels of each recorded rate |
| Ratio equals `NaN`/`Inf` | Denominator 0 or broken data | Measure raw numerator/denominator, missing vs zero |
| Output missing one route | 5xx metric uninitialized, stale target, or route label changed | Raw Counter by route and code |
| p95 query empty or `NaN` | Classic `le` dropped, missing `+Inf`, histogram has no observations | Raw buckets, `sum by(le)`, count rate |
| Two output series collide in identity | Rule labels overwrite causing label collapse, source duplicates | Check labelset before/after `labels` |
| Dependent rule sees delayed data | Placed in different group or wrong order in group | Check groups, evaluation interval, sample timestamps |
| Prometheus reports rule evaluation failed | Query execution error, limit exceeded, duplicate labelsets | `prometheus_rule_evaluation_failures_total`, API health |
| Missed group iterations rising | Heavy rule query, high TSDB load, interval too short | Group duration vs interval, query/cardinality |
| Grafana shows stale data | Recorded samples stale, last non-null reducer, large step | Instant query and `timestamp(recorded_metric)` |
| File edits show no changes | Not reloaded/restarted or wrong container mount | Mounted file, reload logs, and rules API |
| Last month backfill empty | New rule only just began evaluating | Rule creation date, TSDB retention |
| Output has numbers belonging to wrong cluster | `sum by` dropped `cluster` or rule stamped wrong label | Inspect raw series and aggregation scope |
| Too many new series | Rule retains unneeded `user_id`/path/instance dimensions | `count(recorded_metric)` and `count by(...)` |
| Ratio-based alert stops firing when exporter drops | Ratio input lost, not healthy ratio | `up`, raw metric presence, expected inventory |

### Step 1 — Verify File and Loaded Configuration

Ensure `rule_files` in the **active** config points to the right rule files **inside the container**. Do not check only the host file. On Prometheus:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=record'
```

If the group is absent, check paths, globs, mounts, reload logs, and server status before querying the derived metric.

### Step 2 — Verify Evaluation Schedule

Check the group's `interval`, last run timestamp, `health`, and evaluation errors via API/metrics. If newly started, wait for sufficient Counter samples and one group evaluation before expecting output. Do not replace `rate[5m]` with `rate[1s]` just to see metrics sooner: overly short sampling windows may lack sufficient samples or amplify noise.

### Step 3 — Query the Source Expression Directly

```promql
sum by (job, route) (
  rate(demo_http_requests_total{job="checkout"}[5m])
)
```

Compare with:

```promql
job_route:http_requests:rate5m{job="checkout"}
```

A brief offset due to **evaluation interval** is normal, but if labels/units differ noticeably, check `expr`, `labels`, and selector scope. Query at the exact same timestamp when a precise quantitative comparison is needed.

### Step 4 — If a Downstream Rule Is Wrong, Check Each Dependency

```promql
job_route:http_requests:rate5m{job="checkout"}
```

```promql
job_route:http_errors:rate5m{job="checkout"}
```

```promql
job_route:http_error_ratio:rate5m{job="checkout"}
```

If two rate sources have mismatched labels, default vector matching can return empty. Check labelsets, group order, and rule-level label overrides. Do not force-fix with `group_left` without proving the relationship is truly many-to-one.

### Step 5 — Distinguish Business Errors from Telemetry Failures

```promql
up{job="checkout"}
```

```promql
demo_http_requests_total{job="checkout"}
```

```promql
count_over_time(demo_http_requests_total{job="checkout"}[5m])
```

`up=0` means the target is active but scraping failed; empty `up` may mean the target was dropped from discovery; `up=1` with missing Counter points to the exporter/metric relabeling. Historical presence in `count_over_time` does not prove samples are still current.

### Step 6 — Inspect Rule Engine Errors and Load

```promql
increase(prometheus_rule_evaluation_failures_total[10m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[10m])
```

```promql
prometheus_rule_group_last_duration_seconds
```

If queries are too heavy, review cardinality, label contracts, windows, rule aggregation, and splitting independent groups. Increasing the interval can lower load at the cost of increased derived-data lag; coordinate changes with Grafana/alerting needs.

### Step 7 — Roll Back with Verification

Restore a known-working revision of the rule file/Prometheus config; run `promtool check config`, `check rules`, `test rules`; reload/roll out per policy; compare raw and derived outputs; inspect alert pending/firing states and Grafana. Save a new unit test reproducing the exact bug encountered to prevent regressions.

## 27. Practice Exercises with Suggested Answers

### Exercise 1 — Which Field Declares Rule Files?

In `prometheus.yml`, do you use `rule_files` or `scrape_configs` to list recording rule files?

**Answer:** use **`rule_files`**. `scrape_configs` manages target scraping; a rule file has its own `groups[].rules[]` structure.

### Exercise 2 — YAML That Can Record a Rule

Find the structural error in the snippet below:

```yaml
record: job_route:http_requests:rate5m
expr: sum by (job, route) (rate(demo_http_requests_total[5m]))
```

**Answer:** this is only **a rule fragment**. For Prometheus to load it as a rule file, wrap it in:

```yaml
groups:
  - name: checkout-http
    rules:
      - record: job_route:http_requests:rate5m
        expr: |
          sum by (job, route) (
            rate(demo_http_requests_total[5m])
          )
```

and reference the file via `rule_files`.

### Exercise 3 — Distinguish `scrape_interval` and `evaluation_interval`

Exporter scrapes every 15 seconds; recording group evaluates every 30 seconds. Are there guaranteed to be exactly two derived samples per minute?

**Answer:** **usually around two evaluations**, but two samples *per series* are not guaranteed: the query may return empty, evaluation may fail, the group may miss an iteration, or raw samples may still be insufficient. Scrape interval governs inputs; group interval governs evaluation.

### Exercise 4 — Group with Its Own `interval`

`global.evaluation_interval=1m`, while a group declares `interval: 30s`. Which interval does the group use?

**Answer:** **30 seconds**, because the group-level interval overrides the global default for that group.

### Exercise 5 — Dependency Order

A group has rule A producing request rate, rule B producing error rate, and rule C computing their ratio from A/B. Should C be placed before or after the other two rules?

**Answer:** **after** A and B. Rules within a group are evaluated sequentially; placing producers before consumers lets the same cycle read updated data.

### Exercise 6 — Two Different Groups

Group X computes request rate every 30 seconds; group Y computes ratio from that request rate every 30 seconds. Is Y guaranteed to read the new value from the same cycle?

**Answer:** **no**. Groups have no global dependency ordering; Y may read X's sample from the previous cycle. If strict ordering is needed, put dependent rules in the same group.

### Exercise 7 — Single or Multiple Output Series?

`sum by(job,route)(rate(Counter[5m]))` returns 12 routes. How many time series does a recording rule saving this expression create if data is available?

**Answer:** **12 time series** — each job+route label set is a distinct identity. A recording rule does not default to creating only one series.

### Exercise 8 — Can Rule `labels` Be Used to Merge Series?

An expression produces two series differing only by `region`. If you set rule `labels: {region: all}`, does it merge them into one sum?

**Answer:** **no**. Rule-level labels add/overwrite labels rather than aggregating; doing this can cause collisions/duplicate output identities. To sum, write `sum by(...)` keeping only the desired labels.

### Exercise 9 — Metric Name After Recording Rule

`expr` returns `{job="checkout",route="/checkout"} 30` and `record: job_route:http_requests:rate5m`. Under what name is the new metric queried?

**Answer:** `job_route:http_requests:rate5m{job="checkout",route="/checkout"}` (plus any rule-level labels added). The original metric name inside the expression is not kept as the output `__name__`.

### Exercise 10 — Output Unit

Does `sum by(job,route)(rate(http_requests_total[5m]))` have units of requests or requests/s?

**Answer:** **requests/second**. `[5m]` is the window width for computing rate; it does not turn the result into total requests over 5 minutes.

### Exercise 11 — `rate` Before `sum`

Two instances restart independently. Why is `sum by(service)(rate(http_requests_total[5m]))` better than taking `rate` over the sum of raw Counters?

**Answer:** per-series `rate` detects resets independently; aggregating first can mask instance A's reset behind instance B's increase. Putting a range selector directly on an aggregation is also invalid syntax without a subquery.

### Exercise 12 — Missing Numerator

A service has `job_route:http_requests:rate5m=100` but no `job_route:http_errors:rate5m`. Does `errors/requests` automatically record a 0 error ratio?

**Answer:** not automatically. **Vector matching missing one side** can yield an empty ratio, distinct from an error rate with an actual 0 sample. Series initialization or an explicit missing-data policy backed by full telemetry evidence is needed.

### Exercise 13 — Rule for Classic Histogram p95

Write the correct `sum by` for a bucket-rate recording rule by `job,route` that remains usable by `histogram_quantile`.

**Answer:**

```promql
sum by (job, route, le) (
  rate(http_request_duration_seconds_bucket[5m])
)
```

**`le` is mandatory** to retain classic histogram upper bounds.

### Exercise 14 — Do Not Apply `rate` Twice

A dashboard writes `rate(job_route:http_requests:rate5m[5m])` to get throughput. Is that right?

**Answer:** wrong for that question. `job_route:http_requests:rate5m` is already a **rate estimate**. Taking `rate` again changes units and semantics, and hits non-monotonic Gauge issues. Query the recording metric directly or use an appropriate over-time average.

### Exercise 15 — Alert Using Recorded Ratio

Ratio `job_route:http_error_ratio:rate5m` has `team="platform"`; what does an alert `ratio > 0.05` need to notify the on-call engineer?

**Answer:** firing expression, evaluation schedule and `for` if set, **a configured Alertmanager**, valid receivers/routing, notification delivery permissions, and tested delivery paths. Recording rules **do not send** alerts themselves, and a firing alert inside Prometheus does not guarantee a notification arrives.

### Exercise 16 — Unit Tests vs. Syntax Checks

`promtool check rules` PASSES. Can we conclude the lab's 10% error ratio is accurate?

**Answer:** not yet. `check rules` mainly validates syntax/structure. You need `promtool test rules` with synthetic series and expected outputs, then compare raw vs. recorded outputs on Prometheus after loading.

### Exercise 17 — New Rules Have No History

Today we add a new p95 recording rule. Why does querying the past 30 days return no data for the recording metric even though the raw histogram is still in TSDB?

**Answer:** recording rules do **not automatically backfill**. They only write samples when evaluated from the time the rule becomes active. Historical backfill is a separate verified workflow, not default `rule_files` behavior.

### Exercise 18 — Recording Rule Cardinality Explosion

A raw metric has 20 instances, 12 routes, 4 methods, 6 status codes. If you record `rate(Counter[5m])` keeping all labels, up to how many series can be created?

**Answer:** up to **20×12×4×6 = 5,760** derived series assuming every combination appears, excluding other labels. Determine which dimensions consumers actually need and aggregate deliberately.

### Exercise 19 — Group Evaluation Too Slow

`interval: 30s`, group duration metric is near 35s, and missed iterations are rising. How should this be handled?

**Answer:** check query cost, series count, labels, aggregation, and scheduling. Optimize/avoid duplicate queries, split **independent** groups, or adjust the interval per freshness requirements. Do not blindly increase the interval if dashboards/alerts require 30s freshness.

### Exercise 20 — Relabeling and Context Mistakes

A team sums requests from prod and staging via `sum by(service)`, then sets `labels: {env: production}`. Does the metric accurately represent production traffic?

**Answer:** **no**. The input was aggregated across the wrong scope. Filter `env="production"` or keep `env` in the aggregation; rule-level labels only alter output labels, not data logic.

## 28. Completion Checklist and Reference Documentation

### A. YAML Structure and Governance Checks

- [ ] `prometheus.yml` has `rule_files` pointing to the exact path **inside the container/host where Prometheus runs**.
- [ ] Rule file begins with a `groups` list, each group having appropriate `name` and `rules`.
- [ ] Every recording rule has a **valid metric name** in `record` and a valid PromQL expression in `expr`.
- [ ] `record` is not used to overwrite a raw metric name or use a name misrepresenting units/windows.
- [ ] Group `interval` matches freshness needs, scrape interval, and evaluation cost.
- [ ] Advanced fields like `limit`/`query_offset` are used only after confirming server version support and semantics.
- [ ] Rule `labels` add only controlled metadata; never used to disguise improperly scoped aggregations.
- [ ] File/group ownership, Git revision, review workflow, reload, and rollback are clearly defined.

### B. Expression and Derived Series Checks

- [ ] `expr` returns an **instant vector** with expected label sets and series count.
- [ ] Source metric type (Gauge, Counter, classic bucket, or native histogram) is identified and matching PromQL functions chosen.
- [ ] For Counters, `rate` is applied to **each raw series before aggregation** to handle resets.
- [ ] For classic histograms, `le` is kept in recorded bucket rates; do not misrepresent results as "exact ground-truth p95".
- [ ] Recorded metric name accurately reflects **units**: requests/s, fraction, bytes, seconds, or bucket rate.
- [ ] `job/route/cluster/namespace/service` labels match business scope without mixing production/staging.
- [ ] Understand one rule can write **multiple series**, each with a distinct metric name + labelset.
- [ ] No dynamic labels like `request_id`, `user_id`, raw URLs, or trace IDs are written onto recorded metrics.
- [ ] Full source cardinality is not inadvertently retained across multiple windows/rule variants.
- [ ] Pairs of recorded rates used for ratios have **compatible matching keys**.
- [ ] Distinguish **missing numerator**, value **0**, denominator **0**, `NaN/Inf`, and query execution errors.
- [ ] Rules exist to check no-data/staleness/metric presence rather than interpreting empty vectors as 0%.

### C. Evaluation Schedule and Dependency Checks

- [ ] Dependent recording rules are placed in the **correct order** within the same group when same-cycle consistency is required.
- [ ] Do not assume different groups evaluate in a global order.
- [ ] No cyclic dependencies or writing derived metrics onto their own source names.
- [ ] Effects of `scrape_interval`, `evaluation_interval`, group `interval`, and `rate[W]` window are understood.
- [ ] Understand recorded sample timestamps match evaluation time; source data can lag or be queried with `offset`.
- [ ] Do not assume newly created rules automatically **backfill** historical periods.
- [ ] Migration plans exist before changing intervals, metric names, labels, or aggregations to avoid breaking charts/alerts.

### D. Deployment and Performance Checks

- [ ] Ran `promtool check config` and `promtool check rules` against the actual config/mounts.
- [ ] Have at least one `promtool test rules` verifying values, labels, zero cases, and key dependencies.
- [ ] Reloaded/rolled out safely and verified `/api/v1/rules`.
- [ ] Queried actual recording metrics after sufficient input samples and one evaluation cycle.
- [ ] Monitored `prometheus_rule_evaluation_failures_total`, missed iterations, and group duration.
- [ ] Group duration has headroom below interval; alerts exist for rising load/failed evaluations.
- [ ] Output series count and TSDB, WAL, remote write, and retention costs fit within budget.
- [ ] Grafana displays accurate units/labels/windows; never calls `rate` again on a recorded rate.
- [ ] Alerting rules on derived metrics are tested for pending/firing **and** missing telemetry states.
- [ ] Alertmanager routing is tested if notifications are needed; recording rules do not notify on their own.
- [ ] Runbooks exist for unloaded files, missing series, label mismatches, heavy queries, and rollbacks.

### Official Prometheus Documentation

- **Recording rules and naming conventions:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Rule files, group fields, and configuration:** https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- **Unit testing rules with promtool:** https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/
- **PromQL querying basics:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **PromQL operators/vector matching:** https://prometheus.io/docs/prometheus/latest/querying/operators/
- **PromQL functions:** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Prometheus HTTP API, rules/status/config:** https://prometheus.io/docs/prometheus/latest/querying/api/
- **Alerting rules:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Metric and label naming:** https://prometheus.io/docs/practices/naming/
- **Instrumentation best practices, histograms/summaries:** https://prometheus.io/docs/practices/histograms/

**Version verification:** `latest` documentation may describe fields or behaviors newer than your running server. For your specific Prometheus/Prometheus Operator version, verify group fields `limit`/`query_offset`, native histogram functions, self-monitoring metric labels, and reload methods. Valid syntax on one Prometheus version does not guarantee identical behavior across all federated/remote-write backends.

**Conclusion:** recording rules are a mechanism to **evaluate PromQL on a schedule and write results as new time series**, not just a way to shorten queries. The structure `rule_files → groups → rules → record/expr/labels` dictates what runs, when it runs, and how data is named and labeled. For a reliable pipeline, design **dependency order**, choose the right `rate → sum → ratio/quantile` scope, preserve label/unit meaning, test no-data cases, and control cardinality. Combining `promtool check/test rules`, API verification, and rule evaluation monitoring helps Prometheus, Grafana, and alerting rely on **explainable, operable derived series** rather than plausible-looking aggregates stripped of context.

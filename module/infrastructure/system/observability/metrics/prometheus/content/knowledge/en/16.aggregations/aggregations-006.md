# Standard Deviation, Variance, and Their Scope in Analysis

Two application clusters can both show an average CPU usage of 35%, yet one distributes load evenly while the other has one overloaded replica and several nearly idle ones. Using `avg()` alone hides that difference. **Standard deviation** and **variance** quantify how spread out values are around the mean, complementing `sum`, `avg`, `min`, and `max` in PromQL.

In the **Aggregations** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, we use `stddev`, `stdvar`, `stddev_over_time`, and `stdvar_over_time` to analyze skew across replicas, metric volatility over time, load balancing quality, and resource stability. This connects directly to metric collection from scrape/discovery/relabeling, label selection in PromQL queries, recording/alerting rule design, Grafana visualization, and load/cardinality control in Prometheus TSDB.

**Distinguish from the start:** `stddev` and `stdvar` are **aggregation operators across elements of an instant vector at the same evaluation timestamp**; `stddev_over_time` and `stdvar_over_time` are **functions computed over time-series samples of each series in a range vector**. Despite similar names, they answer different questions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the statistical meaning of **population variance** and **population standard deviation**, including formulas and units.
2. Write `stddev(v)`, `stdvar(v)`, and `by(...)` / `without(...)` clauses to define the group of series being compared.
3. Distinguish spread **across instances/pods** from variation **over time** of a single instance.
4. Use `stddev_over_time(metric[30m])` and subqueries like `stddev_over_time(rate(counter[5m])[1h:1m])` with valid data types.
5. Know when to normalize with the **coefficient of variation (CV)**, and when to check element counts and missing labels.
6. Identify common mistakes involving Counters, histograms, traffic weighting, outliers, mixed float–native histograms, and stale data.
7. Apply these techniques in Grafana dashboards, alerting/recording rules, and replica-imbalance investigation runbooks.

## 2. From Mean to Variance and Standard Deviation

Consider **four replicas** of a service whose CPU usage at the same timestamp is:

```text
replica-a: 0.20 CPU core
replica-b: 0.30 CPU core
replica-c: 0.30 CPU core
replica-d: 0.60 CPU core
```

These are **hypothetical measurements** in CPU cores. If each replica has a 1-core limit, they correspond to 20%, 30%, 30%, and 60% of one core. If replicas have different CPU quotas, **never call 0.60 core "60% of quota"** without dividing by the actual limit.

### 2.1. Mean

For \(N\) observations \(x_1,\ldots,x_N\), the mean is:

\[
\mu = \frac{1}{N}\sum_{i=1}^{N}x_i
\]

For the four replicas above:

\[
\mu = \frac{0.20+0.30+0.30+0.60}{4} = 0.35\ \text{core}
\]

### 2.2. Population Variance

Variance measures the **average squared distance from the mean**:

\[
\sigma^2 = \frac{1}{N}\sum_{i=1}^{N}(x_i-\mu)^2
\]

| Replica | Value \(x_i\) | \(x_i-\mu\) | \((x_i-\mu)^2\) |
|---|---:|---:|---:|
| A | 0.20 | -0.15 | 0.0225 |
| B | 0.30 | -0.05 | 0.0025 |
| C | 0.30 | -0.05 | 0.0025 |
| D | 0.60 | +0.25 | 0.0625 |
| **Sum** | **1.40** | **0** | **0.0900** |

\[
\sigma^2 = \frac{0.0900}{4} = 0.0225\ \text{core}^2
\]

Variance has **squared units**: if the metric is in seconds, variance is in seconds²; if CPU cores, core². Thus variance is useful in statistical calculations, though often awkward for on-call operators to read directly.

### 2.3. Population Standard Deviation

Standard deviation is the square root of variance:

\[
\sigma = \sqrt{\sigma^2} = \sqrt{0.0225} = 0.15\ \text{core}
\]

**Standard deviation shares the exact same unit as the underlying metric.** Here, dispersion is 0.15 CPU cores (relative to a 1-core quota, **15 percentage points**). Do not confuse "15 percentage points" with "CPU increased by 15% relatively".

### 2.4. Why Divide by \(N\) Rather Than \(N-1\)?

Prometheus `stddev` and `stdvar` use the **population formula**, dividing by **the number of values actually present in the group at evaluation time** \(N\), rather than sample statistics with Bessel's correction \(N-1\).

| Calculation | Denominator | On the four example values |
|---|---:|---:|
| Population variance, PromQL `stdvar` | \(N=4\) | 0.0225 core² |
| Population standard deviation, PromQL `stddev` | \(\sqrt{\sigma^2}\) | 0.15 core |
| Sample variance used in some statistical tools | \(N-1=3\) | 0.0300 core² |
| Sample standard deviation | \(\sqrt{0.0300}\) | approx. 0.1732 core |

When cross-checking PromQL against Excel/Pandas/R, select the **population formula**; otherwise you might wrongly conclude Prometheus miscalculated.

## 3. stddev and stdvar: Aggregating **Across Series**

PromQL aggregation operators:

```promql
stddev(process_resident_memory_bytes{job="api"})
```

```promql
stdvar(process_resident_memory_bytes{job="api"})
```

At each evaluation timestamp, Prometheus takes **one current float value from each series** in the input instant vector and computes variance/standard deviation across those elements. There is no implicit 5-minute historical lookback here.

### 3.1. Data Types and Syntax

```text
stddev(<instant-vector-expression>)
stdvar(<instant-vector-expression>)

stddev by (<label_list>) (<instant-vector-expression>)
stdvar by (<label_list>) (<instant-vector-expression>)

stddev without (<label_list>) (<instant-vector-expression>)
stdvar without (<label_list>) (<instant-vector-expression>)
```

Examples:

```promql
# Standard deviation of RSS memory across processes in each job.
stddev by (job) (
  process_resident_memory_bytes{job=~"api|worker"}
)
```

```promql
# Variance of RSS memory across processes in each job.
stdvar by (job) (
  process_resident_memory_bytes{job=~"api|worker"}
)
```

**Do not confuse:** one `process_resident_memory_bytes` series measures resident RAM of one process; if each target represents multiple processes or metrics are duplicated by multiple scrape sources, every element still carries weight **one** in the calculation. Clarify whether "one data point" represents a process, instance, pod, or node before interpreting dispersion.

### 3.2. Do Not Use a Cumulative Counter Directly to Compare Throughput

**Wrong goal:**

```promql
stddev by (job) (
  http_requests_total{job="api"}
)
```

This measures dispersion of **cumulative Counter values**, heavily skewed by uptime/restarts and total requests since reset. It does **not** measure **current** load skew across instances.

**Right approach for throughput:**

```promql
stddev by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

However, this compares "across instances" only if each instance has a **single Counter series**. When a Counter carries `status`, `method`, and `route` labels, each element is a label combination, so `stddev by(job)` compares **all status/method/route/instance series**, not each instance's total load.

**To compare total load per instance**, compute `rate` per series and **sum per instance first**:

```promql
stddev by (job) (
  sum by (job, instance) (
    rate(http_requests_total{job="api"}[5m])
  )
)
```

Now the input to `stddev by(job)` contains **one total rate per instance**, the proper comparison unit.

## 4. by and without Determine Comparison Groups

Suppose:

```text
process_resident_memory_bytes{job="api",environment="production",instance="api-a"} 400000000
process_resident_memory_bytes{job="api",environment="production",instance="api-b"} 450000000
process_resident_memory_bytes{job="api",environment="staging",instance="api-stg"} 300000000
process_resident_memory_bytes{job="worker",environment="production",instance="worker-a"} 270000000
process_resident_memory_bytes{job="worker",environment="production",instance="worker-b"} 300000000
```

Grouping is a **semantic** decision, not just syntax:

| Expression | Values compared inside each group |
|---|---|
| `stddev(process_resident_memory_bytes)` | All processes across every selected job and environment mixed together |
| `stddev by(job)(...)` | Processes sharing `job`, **potentially mixing production with staging** |
| `stddev by(job, environment)(...)` | Processes sharing both `job` **and** `environment` |
| `stddev without(instance)(...)` | Grouped by **all remaining labels** except `instance` (and metric name); inspect other dimensions |
| `stddev by(environment)(...)` | Processes sharing `environment`, **potentially mixing api and worker** |

**Common form:**

```promql
stddev by (job, environment) (
  process_resident_memory_bytes{job=~"api|worker"}
)
```

Equivalent in grouping intent *only if inputs have strictly `job`, `environment`, and `instance`*:

```promql
stddev without (instance) (
  process_resident_memory_bytes{job=~"api|worker"}
)
```

If `zone`, `pod`, or `team` labels are added later, the two forms **diverge**: `without(instance)` retains those extra labels and creates finer groups, whereas `by(job,environment)` drops them. For production dashboards with clear grouping goals, `by(...)` keeps semantics more stable under label schema changes.

### A Result Cross-Check Example

On the hypothetical dataset:

- `api/production` has 400 MB and 450 MB, so mean is 425 MB, standard deviation **25 MB**, variance **625 MB²**.
- `worker/production` has 270 MB and 300 MB, so mean is 285 MB, standard deviation **15 MB**.
- `api/staging` has only one value of 300 MB, so standard deviation is **0** for this single-element group.

**Interpretation:** a standard deviation of 0 in staging **does not prove the service is load-balanced**; there is only **one observation**, leaving nothing to compare against. Dashboards and alerts should display the **count of valid series in the group** alongside mean and standard deviation.

## 5. Each Group Has N Elements: n=1, n=0, and Missing Values

| Float values present in group | Typical `stddev`/`stdvar` outcome | Valid conclusion |
|---|---|---|
| \(N \ge 2\) | Computes population variance/stddev | Measures spread of **present values**; does not itself guarantee all replicas exist |
| \(N=1\) | `stddev=0`, `stdvar=0` (for finite values) | **Insufficient** to evaluate balance across a multi-replica cluster |
| \(N=0\) | **No result element for that group** | Empty vector differs from value 0 |
| Contains `NaN`, `+Inf`, or `-Inf` | May yield non-finite results per IEEE 754 | Investigate source values; never force NaN to 0 |
| Contains native histogram samples | `stddev/stdvar` **ignore histogram samples**, with an info annotation | Never treat a histogram like an ordinary float |

Example counting **present processes** per job:

```promql
count by (job) (
  process_resident_memory_bytes{job=~"api|worker"}
)
```

If a job expects four replicas yet only two series remain, standard deviation is computed over the **two visible series**, without counting vanished replicas as 0. A dangerous failure mode: an overloaded replica stops scraping and disappears, causing standard deviation to drop and making the dashboard look "more balanced" right when the system is degraded.

**Never use `count by(job)(...)` alone as expected inventory**: it counts only current series. Compare against replica counts from deployment/Service Discovery or another source of truth to detect lost targets.

## 6. stddev_over_time and stdvar_over_time: Variation **Within Each Series**

These two functions take a **range vector** and return an **instant vector**:

```promql
# Standard deviation of memory usage for each instance over 30 minutes.
stddev_over_time(
  process_resident_memory_bytes{job="api"}[30m]
)
```

```promql
# Variance of the same memory series over 30 minutes.
stdvar_over_time(
  process_resident_memory_bytes{job="api"}[30m]
)
```

There is no direct `by(...)` clause on `stddev_over_time` because it is a **per-series function**, not a cross-series grouping aggregation. Outputs keep each series's distinguishing labels; if needed, wrap with another aggregation that has clear meaning.

| Question | Right tool |
|---|---|
| Right now, how much does RAM vary across `api` replicas? | `stddev by(job)(process_resident_memory_bytes)` |
| How much did **replica api-a's** RAM fluctuate over the past 30 minutes? | `stddev_over_time(process_resident_memory_bytes{instance="api-a"}[30m])` |
| Does CPU load swing wildly over time on each node? | `stddev_over_time(node_load1[1h])` |
| Does the whole job's request rate vary over time? | **Subquery** over aggregated rate, then `stddev_over_time` |

### 6.1. An Illustrative Time Series

Suppose a worker's `queue_depth` receives four evenly spaced samples:

```text
11:00  2 jobs
11:05  2 jobs
11:10  6 jobs
11:15  10 jobs
```

Mean is \((2+2+6+10)/4=5\) jobs; population variance:

\[
\frac{(2-5)^2+(2-5)^2+(6-5)^2+(10-5)^2}{4}
=\frac{44}{4}=11\ \text{jobs}^2
\]

Standard deviation is \(\sqrt{11}\approx3.317\) jobs. With exactly those four samples:

```promql
stdvar_over_time(queue_depth{job="worker",instance="worker-a"}[20m])
```

```promql
stddev_over_time(queue_depth{job="worker",instance="worker-a"}[20m])
```

return roughly 11 and 3.317 if the actual window captures **all four samples**. Check sample timestamps and window boundaries (left-open, right-closed); gaining or losing a boundary sample changes the result.

### 6.2. `_over_time` Functions Weight **Samples** Equally, Not Time Duration

Prometheus gives every selected sample **equal weight**, even when intervals between samples are uneven. If an exporter is scraped frequently during the first 10 minutes and sparsely during the last 10 minutes, `stddev_over_time` computes over all present samples without re-weighting per minute.

When measuring stability over time, check `scrape_interval`, scrape gaps, stale markers, and actual samples present. A gap with missing samples does not mean the metric equaled 0 during that gap.

## 7. Subquery: Measuring Standard Deviation of **Rate Over Time**

Cumulative Counters almost always increase, so:

```promql
# Misleading if you want "how much traffic fluctuates":
stddev_over_time(http_requests_total{job="api"}[1h])
```

merely reflects the spread of **cumulative Counter values** over an hour; it rises with traffic/uptime and is distorted by resets. To measure **how much request rate fluctuates over an hour**, create a series of `rate` values using a subquery:

```promql
stddev_over_time(
  rate(http_requests_total{job="api"}[5m])[1h:1m]
)
```

Read from inside out:

1. `[5m]` reads Counter samples to compute **5-minute average rate** in requests/s.
2. `rate(...)` returns an **instant vector** at each inner evaluation timestamp.
3. `[1h:1m]` evaluates the rate expression at 1-minute steps across one hour, forming a **range vector** of rate values.
4. `stddev_over_time(...)` computes standard deviation across that sequence of rates **for each Counter series**.

To get the variation of **total job rate** rather than each instance/method/status series, aggregate in the proper order:

```promql
stddev_over_time(
  (
    sum by (job) (
      rate(http_requests_total{job="api"}[5m])
    )
  )[1h:1m]
)
```

The result is the **time-based** standard deviation of **total `api` job request rate**. It differs completely from:

```promql
stddev by (job) (
  sum by (job, instance) (
    rate(http_requests_total{job="api"}[5m])
  )
)
```

The latter measures dispersion **across instances at the same timestamp**. Never place both on a panel generically titled "request stddev" without clarifying axes and meaning.

### 7.1. A `query_range` Is Not a Subquery

Grafana calling `/api/v1/query_range` across many outer evaluation steps draws a **timeline** of `stddev by(job)(...)`, yet **each point on that curve** still measures dispersion **across instances** at that timestamp. That does not turn `stddev` into `stddev_over_time`.

Conversely, `stddev_over_time(rate(...)[1h:1m])` in a single instant query already inspects **one hour of history** internally, even though the outer output is **one point**. Distinguishing these two layers is especially vital when a dashboard step is 5m while a subquery step is 1m.

## 8. Use Case 1 — Load Balancing Across Replicas

A request-serving application typically benefits from balanced traffic so no single replica overloads while others sit underutilized.

### 8.1. First Compute One Rate per Instance

```promql
sum by (job, instance) (
  rate(http_requests_total{job="api",environment="production"}[5m])
)
```

In many systems, `http_requests_total` carries `method`, `status`, and `route` labels. `sum by(job,instance)` collapses those dimensions to give **total requests/sec per instance**. If a request is instrumented in multiple metrics/places, verify you are **not double-counting**.

### 8.2. Inspect All Three Statistics Together

```promql
# Mean request rate per instance.
avg by (job) (
  sum by (job, instance) (
    rate(http_requests_total{job="api",environment="production"}[5m])
  )
)
```

```promql
# Stddev of request rate across instances.
stddev by (job) (
  sum by (job, instance) (
    rate(http_requests_total{job="api",environment="production"}[5m])
  )
)
```

```promql
# Number of instances with valid rates at query time.
count by (job) (
  sum by (job, instance) (
    rate(http_requests_total{job="api",environment="production"}[5m])
  )
)
```

When mean holds steady while stddev jumps, possible causes include uneven request routing, sticky sessions, load balancer behavior, cache warm-up, or slow instances. Yet **rising stddev does not automatically prove a bug**: traffic can be intentionally partitioned by shard, zone, workload, or heterogeneous instance capacities.

### 8.3. Normalize When Replicas Differ in Size

A 4-CPU-core replica and a 1-CPU-core replica **should not be expected to serve identical requests/sec**. If the goal is checking resource usage relative to capacity, use **quota/capacity-normalized values** (with proper label matching):

```promql
# Conceptual example: cpu_usage_cores and cpu_limit_cores series
# must match strictly 1-to-1 on job, instance; metric names depend on your environment.
stddev by (job) (
  cpu_usage_cores{job="api"}
  /
  on (job, instance)
  cpu_limit_cores{job="api"}
)
```

`cpu_usage_cores` and `cpu_limit_cores` here are **illustrative metrics** that must exist and be verified before querying. Never assume every cluster exports them. If a limit is 0, missing, or one side lacks series, division can produce invalid numbers or drop series. To confirm genuine imbalance, compare peers of **equal capacity**, or group by `instance_type`/`node_pool`.

## 9. Use Case 2 — Dispersion of CPU, RAM, and Queues

### 9.1. CPU Utilization per Pod

`container_cpu_usage_seconds_total` is a Counter of CPU seconds consumed; `rate()` is required before measuring dispersion. A cAdvisor/Kubernetes deployment might use:

```promql
stddev by (namespace) (
  sum by (namespace, pod) (
    rate(
      container_cpu_usage_seconds_total{
        namespace="payments",
        container!="",
        container!="POD"
      }[5m]
    )
  )
)
```

The output unit is **CPU cores** (CPU seconds per second) compared across Pods in the namespace. **Do not call this "CPU %"** without dividing by capacity. Label conventions (`container`), metric names, and whether synthetic aggregate series exist depend on the collector; inspect live data to avoid double-counting.

### 9.2. Resident RAM per Instance

```promql
stddev by (job) (
  process_resident_memory_bytes{job="api"}
)
```

Standard deviation is in **bytes**; convert for display:

```promql
stddev by (job) (
  process_resident_memory_bytes{job="api"}
)
/
1024
/
1024
```

The result is in MiB (mebibytes). **Variance** of bytes has units of bytes², so dividing variance by `1024*1024` performs only **half** the conversion and does not yield MiB². For MiB², divide by \((1024^2)^2=1024^4\); in operational dashboards, `stddev` is much easier to read.

### 9.3. Queues (Gauge) per Consumer

```promql
stddev by (queue) (
  worker_queue_depth{job="queue-consumer"}
)
```

Meaningful only if each series represents an **independent queue shard/consumer**, rather than every instance **reporting the same global queue depth**. If multiple exporters publish the exact same global queue length, stddev near 0 reflects duplicate reporting rather than balanced consumers.

A Gauge metric fits `stddev_over_time` well when tracking backlog volatility:

```promql
stddev_over_time(
  worker_queue_depth{job="queue-consumer"}[30m]
)
```

This measures fluctuation **within each `queue_depth` series over 30 minutes**, not instantaneous differences across consumers.

## 10. Use Case 3 — Stability Over Time and Volatility Detection

An instance averaging 800 MiB RAM while swinging wildly between 300 MiB and 1.3 GiB has a much higher `stddev_over_time` than one steady around 800 MiB. This helps to:

- Spot erratic memory usage caused by batch jobs, GC cycles, or workload lifecycles.
- Detect hourly or deploy-driven traffic shifts (after converting Counters via `rate`).
- Compare stability of queue lengths, active sessions, or in-flight requests across workers.
- Flag operational anomalies before hitting hard thresholds.

Example:

```promql
stddev_over_time(
  process_resident_memory_bytes{job="api"}[1h]
)
```

Across many instances, you can grab the highest per-instance stddev:

```promql
max by (job) (
  stddev_over_time(
    process_resident_memory_bytes{job="api"}[1h]
  )
)
```

Read carefully: the second query finds the **highest time-based standard deviation of any instance in the job**, yet its output keeps only `job`, hiding which instance caused it. To identify the culprit, inspect `stddev_over_time(...)` per `instance` or wrap it in `topk()`.

### 10.1. Standard Deviation Does Not Indicate Trend Direction

Two series with identical `stddev` can have completely different shapes:

- Oscillating around a stable average.
- Climbing steadily every minute (a linear trend).
- Mostly flat with occasional sharp spikes.

Stddev measures **dispersion**, not whether a series is rising, falling, periodic, or time-ordered. A steady memory leak can produce a noticeable stddev, yet confirming it requires `deriv()`/trend queries, min/max, logs, and profiles rather than concluding from stddev alone.

## 11. Use Case 4 — Coefficient of Variation (CV) for Relative Comparison

Absolute standard deviation cannot fairly compare groups with vastly different means. For example:

| Group | Mean request rate | Stddev | CV = stddev / mean |
|---|---:|---:|---:|
| Checkout | 100 req/s | 20 req/s | 0.20 = 20% |
| Catalog | 10 req/s | 5 req/s | 0.50 = 50% |

Checkout has a larger absolute stddev (20 vs. 5), yet Catalog has **higher relative dispersion** compared to its own mean.

\[
\mathrm{CV} = \frac{\sigma}{\mu}
\]

CV is **dimensionless** when numerator and denominator share units. When the mean is near 0, CV can blow up or become meaningless; never rely on it as an absolute indicator during near-zero traffic or when positive/negative values cancel out.

### 11.1. CV Across Instances

```promql
stddev by (job) (
  sum by (job, instance) (
    rate(http_requests_total{job=~"api|worker"}[5m])
  )
)
/
avg by (job) (
  sum by (job, instance) (
    rate(http_requests_total{job=~"api|worker"}[5m])
  )
)
```

Notice both sides group `by(job)`, so division aligns cleanly per job. If the mean is 0, CV is unhelpful; check the mean before setting thresholds. To display as a percentage, multiply by 100:

```promql
100 *
(
  stddev by (job) (
    sum by (job, instance) (
      rate(http_requests_total{job=~"api|worker"}[5m])
    )
  )
  /
  avg by (job) (
    sum by (job, instance) (
      rate(http_requests_total{job=~"api|worker"}[5m])
    )
  )
)
```

**Do not assume CV > 0.5 is always an incident.** A key-sharded queue, sticky-session architecture, or heterogeneous instance pool can legitimately have a high CV. Calibrate thresholds against your workload's baseline during peak/off-peak hours and across replica changes.

### 11.2. CV Over Time

For a Gauge with a stable positive mean:

```promql
stddev_over_time(worker_queue_depth{job="worker"}[1h])
/
avg_over_time(worker_queue_depth{job="worker"}[1h])
```

This is **relative variation over time for each series**, not across consumers. If the mean is 0 or data is missing, verify inputs before interpreting.

## 12. Do Not Confuse stddev with p95, Percentiles, or Request Latency Spread

The standard deviation of **per-instance p95 values** is not the standard deviation of **all request latencies**. Likewise, the variance of `_bucket` series is the variance of **bucket counts**, not the variance of individual request durations.

### 12.1. An Easy Mistake with Classic Histograms

```promql
# DOES NOT mean "standard deviation of request latencies".
stddev by (job) (
  http_request_duration_seconds_bucket{job="api"}
)
```

This compares **cumulative bucket Counter values** across different series (spanning multiple `le` bounds, instances, and routes), not individual latency observations.

To compute **overall service p95**, use the histogram with its proper semantics:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

To see how much p95 **differs across instances**:

```promql
stddev by (job) (
  histogram_quantile(
    0.95,
    sum by (job, instance, le) (
      rate(http_request_duration_seconds_bucket{job="api"}[5m])
    )
  )
)
```

Here `histogram_quantile` estimates **one p95 per instance**, and `stddev by(job)` measures standard deviation **across those per-instance p95s**. **It is still neither the stddev of the request latency distribution** nor a global p95. Two instances with identical p95 can have completely different latency distributions elsewhere in the histogram.

### 12.2. Native Histograms: stddev/stdvar Do Not Operate Directly on Histogram Samples

Prometheus supports both float and native histogram samples. `stddev` and `stdvar` operate only on **float samples**; histogram samples in an instant vector are **ignored with an info-level annotation**. `stddev_over_time`/`stdvar_over_time` likewise compute over **float samples**, following version-specific histogram handling rules.

**Never do this to "measure histogram stddev":**

```promql
stddev(http_request_duration_seconds{job="api"})
```

If that metric emits native histogram samples, this does not measure latency spread inside the histograms. To compare **request rates of native histograms**, extract a float value first:

```promql
stddev by (job) (
  histogram_count(
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

For each native histogram series, `rate` produces a rate histogram, `histogram_count` returns float **observations/sec**, and `stddev` compares those rates across series. Yet this measures **traffic spread across series**, not request duration spread.

For global p95 from compatible native histograms, use:

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

Do not mix classic `_bucket/le` formulas with native histogram metric names assuming universal equivalence. Before writing rules, verify actual series types, histogram schema compatibility, and Prometheus warnings.

## 13. Spread Across Instances Is Not Spread Across Individual Requests

When computing `stddev by(job)(rate(...))` over **one rate per instance**, every instance receives equal weight. For example:

```text
instance-a: 1000 requests/s
instance-b:   10 requests/s
instance-c:   10 requests/s
```

`stddev` measures the spread **among those three numbers**, not the dispersion of a quantity measured on a randomly picked HTTP request. `instance-a` still carries **weight 1**, not 1,000 times the weight of `instance-b`.

This has two consequences:

1. **Standard deviation across replicas** works well for evaluating load distribution, yet **does not** represent per-request distributions when replicas handle unequal traffic.
2. **Mean of per-instance p95s** or stddev of p95s never replaces histograms **aggregated over observations** when global SLOs/p95 are needed.

If the goal is analyzing request experience, instrument histograms with appropriate buckets/resolution. If comparing instance load, confirm each series maps to one instance and check whether instances share equal capacity.

## 14. Missing Data, Staleness, and Changing Replica Counts

At evaluation time, an instant selector returns only series still **valid within lookback/staleness**. If a target fails scrapes, is dropped by relabeling, or stops exporting a metric, it can **disappear from the aggregation group**.

### 14.1. When Series Vanish, stddev Can Drop Artificially

Suppose three instances report CPU cores:

```text
api-a = 0.20
api-b = 0.25
api-c = 0.90
```

Stddev is fairly high because `api-c` is busy. If `api-c` crashes and disappears from the selector, only 0.20 and 0.25 remain; standard deviation **drops sharply**. Dashboards look "better balanced" at the exact moment a replica died.

Always monitor alongside it:

```promql
# Count of present CPU series per job.
count by (job) (
  process_cpu_seconds_total{job="api"}
)
```

```promql
# Targets still active whose last scrape failed.
up{job="api"} == 0
```

Because `process_cpu_seconds_total` is a Counter, `count` only counts present series and **does not measure CPU usage**. Measuring CPU usage requires `rate(process_cpu_seconds_total[5m])`. Also, `up==0` cannot catch targets that **vanished completely** from discovery; detecting missing replicas requires comparing against deployment/Service Discovery or expected target counts.

### 14.2. When a Group Shrinks to One Series

`stddev` returns 0 for a group with a single finite float value. Never write an alert like:

```promql
# RISKY: low stddev may occur because only one replica remains.
stddev by (job) (process_resident_memory_bytes{job="api"}) < 10000000
```

to infer "the cluster is balanced" without guarding on replica count. Guard with `count` and expected inventory. To detect loss of an entire job, consider `absent(up{job="api"})`; note that it does not catch losing **one** replica in a multi-replica job.

### 14.3. NaN, Inf, and Invalid Values

PromQL uses IEEE 754 floats; `NaN`/`Inf` samples can affect aggregation operators and yield non-finite results. Never "fix" every `NaN` with `or vector(0)`, which hides both missing metrics and broken exporter values.

When seeing non-finite stddev, check raw metrics, division by zero in normalized expressions, histogram types, series counts per group, and warnings/annotations from the query API.

## 15. Coefficient of Variation and Alerting: Never Use a Blind Absolute Threshold

Example alert detecting traffic skew across instances. First assume a recording rule provides **one rate per instance**, in requests/s:

```yaml
groups:
  - name: traffic-by-instance
    interval: 1m
    rules:
      - record: job_instance:http_requests:rate5m
        expr: |
          sum by (job, instance) (
            rate(http_requests_total{job="api",environment="production"}[5m])
          )
```

From that, compute mean, stddev, and CV:

```promql
avg by (job) (job_instance:http_requests:rate5m)
```

```promql
stddev by (job) (job_instance:http_requests:rate5m)
```

```promql
stddev by (job) (job_instance:http_requests:rate5m)
/
avg by (job) (job_instance:http_requests:rate5m)
```

An **illustrative** alert—tune thresholds only after establishing a baseline:

```yaml
groups:
  - name: traffic-balance
    interval: 1m
    rules:
      - alert: ApiTrafficDistributionSkew
        expr: |
          (
            stddev by (job) (job_instance:http_requests:rate5m{job="api"})
            /
            avg by (job) (job_instance:http_requests:rate5m{job="api"})
          ) > 0.50
          and on (job)
          count by (job) (job_instance:http_requests:rate5m{job="api"}) >= 3
          and on (job)
          avg by (job) (job_instance:http_requests:rate5m{job="api"}) > 10
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "High relative traffic skew in job {{ $labels.job }}"
          description: "CV > 0.50 for 10m, with at least 3 instances and mean > 10 req/s."
```

**Why two gating conditions?**

- `count >= 3` avoids concluding skew from too few elements; you **still need** to verify against expected replica count outside PromQL.
- `avg > 10` suppresses high-CV alerts during ultra-low traffic when mean approaches 0 or only a trickle of requests arrive.
- `for: 10m` reduces transient alerts during rollout rebalancing; this is not a universal threshold for all services.

**PromQL logic note:** `> 0.50` produces an instant vector containing only breaching groups; `and on(job)` retains groups simultaneously passing the `count` and `mean` checks. Because all sides are aggregated `by(job)`, matching on `job` is unambiguous.

If traffic is partitioned by zone/shard or replicas have unequal capacity, high CV may be **by design**. Pair alerts with `topk`/`bottomk` breakdown, replica counts, and deployment/scaling events.

## 16. When **Not** to Use stddev/stdvar?

| Business question | Better tool | Why |
|---|---|---|
| Total service requests/s | `sum(rate(counter[5m]))` | Stddev does not return a sum |
| Request error ratio | `sum(rate(errors)) / sum(rate(all))` | That is a **ratio**, not dispersion |
| P95 latency across all requests | `histogram_quantile()` on aggregated buckets/histograms | Cross-series stddev does not describe request distribution |
| Highest-CPU replica | `max by(job)(...)` / `topk()` | Stddev does not identify the top replica |
| Total queue backlog | `sum(queue_depth)` if each series is a distinct shard | Stddev does not return total backlog |
| Check whether outliers exist | Pair `max`, `min`, `topk`, `quantile`, distribution charts | Stddev is sensitive to outliers yet hides identity |
| Steady RAM growth over time | `deriv(gauge[1h])` or trend query | Stddev does not show trend direction |
| Missing replica/target | Expected inventory, `up`, `absent`, Service Discovery | Stddev can **drop** when a series vanishes |
| Requests in 30 minutes | `increase(counter[30m])` | Stddev does not return counts |
| Alert when any process RSS exceeds 2 GiB | Threshold `process_resident_memory_bytes > ...` | Absolute limit matters more than spread |

In most dashboards, showing **mean, stddev, and count** together beats stddev alone. Pair them with min/max, quantiles, and raw series plots to see the true shape of variation.

## 17. Common PromQL Errors

| Symptom | Cause | Fix |
|---|---|---|
| `stddev(metric[5m])` throws type error | `stddev` aggregation expects **instant vector**, `metric[5m]` is range vector | Use `stddev(metric)` or `stddev_over_time(metric[5m])` per question |
| `stddev_over_time(metric)` throws type error | `_over_time` function expects **range vector** | Add `[5m]` or use a subquery over an instant expression |
| Counter query gives huge stddev | Comparing cumulative Counters with different uptimes | Compute `rate(counter[5m])` first, then compare rates |
| `stddev by(job)(rate(counter[5m]))` looks odd | Multiple method/status/route series per instance | Run `sum by(job,instance)` before `stddev by(job)` |
| Stddev = 0 in a multi-replica cluster | Only one series remains, all values match, or duplicated data | Check `count by(job)`, inventory, selector, and labels |
| Stddev drops as pods die | Failing series vanished from instant vector | Check `up`, staleness, Service Discovery, and expected replicas |
| `stdvar` is hard to interpret | Units are squared | Use `stddev` in original units or explain variance explicitly |
| CV spikes during low traffic | Mean near 0 | Gate on minimum mean and minimum count |
| `stddev_over_time` hides scrape gaps | Computes only over present samples | Inspect `count_over_time` and `up`/missing data |
| NaN/Inf in results | Non-finite samples or division by zero | Inspect raw metric, mean, and API warnings |
| `stddev` on native histogram returns empty | Aggregator ignores histogram samples | Extract meaningful float (e.g. `histogram_count(rate(...))`) for throughput |
| P95 latency and p95 stddev differ | Two distinct statistical concepts | Clarify global p95 vs. cross-instance dispersion of p95 |
| Two dashboards show different numbers | Differing `by`/`without`, datasource, step, or time range | Compare full queries and selected labels |
| Slow dashboard | Overly broad selector, high-cardinality labels, nested subqueries | Filter early, group precisely, increase step, consider recording rules |

### 17.1. Useful Debugging Order

1. Query the **raw metric**, verifying values, units, and labels:

   ```promql
   process_resident_memory_bytes{job="api"}
   ```

2. Count present elements:

   ```promql
   count by (job) (process_resident_memory_bytes{job="api"})
   ```

3. Inspect mean, min, and max:

   ```promql
   avg by (job) (process_resident_memory_bytes{job="api"})
   ```

   ```promql
   min by (job) (process_resident_memory_bytes{job="api"})
   ```

   ```promql
   max by (job) (process_resident_memory_bytes{job="api"})
   ```

4. Compute `stddev`/`stdvar` with `by(job)`, checking units and outlier series.
5. For variation over time, use `stddev_over_time(metric[30m])`; never swap the function name while keeping the wrong input type.
6. Verify time scale, scrape interval, missing samples, Counter resets, rollouts, capacity, and traffic weighting.
7. Check warnings/annotations in the HTTP API or Grafana Query Inspector if native histograms or mixed types are involved.

## 18. Practice 1 — Hand Calculation and Verification with PromQL

### Part A: Four CPU Replicas

Use the four hypothetical values from Section 2: **0.20, 0.30, 0.30, 0.60 core**. Compute by hand, then verify:

| Quantity | Result |
|---|---:|
| Element count | 4 |
| Mean | 0.35 core |
| Population variance | 0.0225 core² |
| Population stddev | 0.15 core |
| Minimum / Maximum | 0.20 / 0.60 core |
| CV | \(0.15/0.35\approx0.4286\) or about 42.86% |

If you have access to a Prometheus server for querying, you can construct a **pure PromQL** expression with no exporter or stored data:

```promql
# Synthetic instant vector built from vector();
# each branch carries a distinct replica label.
label_replace(vector(0.2), "replica", "a", "__name__", ".*")
or
label_replace(vector(0.3), "replica", "b", "__name__", ".*")
or
label_replace(vector(0.3), "replica", "c", "__name__", ".*")
or
label_replace(vector(0.6), "replica", "d", "__name__", ".*")
```

**Compatibility note:** `vector()` creates a sample without `__name__`; `label_replace` with regex `".*"` matches the empty string and attaches `replica`. However, some versions/tools handle the special `__name__` label differently; for a more portable lab, use four real Gauges or work on paper. Never put synthetic `label_replace` hacks into production recording rules.

Wrap the expression above in `stddev(...)` and `stdvar(...)` to verify 0.15 and 0.0225. If results differ, check which branches entered the instant vector and verify all carry distinct `replica` labels.

### Part B: Checking Grouping

On a live system:

```promql
stddev by (job, environment) (
  process_resident_memory_bytes{job=~"api|worker"}
)
```

Compare against:

```promql
stddev without (instance) (
  process_resident_memory_bytes{job=~"api|worker"}
)
```

If labels other than `job`/`environment`/`instance` exist, note why the two query results differ; check `count` per group to avoid drawing conclusions from single-element groups.

## 19. Practice 2 — Replica Load Balance and Time Variation

### Part A: Build One Rate per Instance

1. Pick a real multi-label Counter, such as `http_requests_total` or an equivalent request count metric.
2. Run `rate(metric[5m])` and check how many series each instance has due to `method`/`status` labels.
3. Aggregate:

   ```promql
   sum by (job, instance) (
     rate(http_requests_total{job="api"}[5m])
   )
   ```

4. Compute `avg by(job)`, `stddev by(job)`, `stdvar by(job)`, and `count by(job)` over the aggregated expression.
5. Verify that `stddev` output has units of req/s while `stdvar` has units of (req/s)².

### Part B: Measure Rate Variation Over Time

```promql
stddev_over_time(
  (
    sum by (job) (
      rate(http_requests_total{job="api"}[5m])
    )
  )[1h:1m]
)
```

Compare against stddev **across instances**:

```promql
stddev by (job) (
  sum by (job, instance) (
    rate(http_requests_total{job="api"}[5m])
  )
)
```

Note clearly: the first expression measures fluctuation of **total traffic over time**; the second measures **traffic skew across instances at the same timestamp**. If traffic climbs steadily over the hour while two instances stay perfectly balanced, their outputs will differ dramatically.

### Part C: Observe the Coefficient of Variation

1. Compute CV by job from Section 11.
2. Build Grafana panels for `avg`, `stddev`, CV, and `count`, labeling units explicitly.
3. Observe during a rollout, scale up/down, or traffic surge. Always interpret stddev changes alongside replica count changes.
4. Compare with `min`/`max` and top instances; determine when high CV is expected versus worth investigating.

### Self-Assessment Questions

1. **Does `stddev` use the sample formula dividing by \(N-1\)?** No, it uses the population formula dividing by \(N\).
2. **If input data is in bytes, what unit does `stdvar` return?** Bytes².
3. **Does `stddev by(job)(metric)` measure across time or across series?** Across series at one evaluation timestamp, per job.
4. **What does `stddev_over_time(metric[1h])` measure?** The spread of float samples within each series over one hour.
5. **Does `stddev by(job)(http_requests_total)` measure req/s imbalance properly?** No; you must `rate` the Counter and usually aggregate to one rate per instance first.
6. **Does a group with one series and stddev=0 mean load is balanced?** No, there is only one observation.
7. **Can a vanished target cause stddev to decrease?** Yes, because the group evaluates only over remaining present series.
8. **Is the stddev across per-instance p95 values the global p95?** No.
9. **Does `stddev` directly on native histogram samples give latency variance?** No; the aggregator processes floats only.
10. **Is a high CV reliable when the mean is close to 0?** Usually no; gate on mean/traffic and assess business context.

## 20. Checklist for Taking Analysis to Production

| Check | Acceptance criterion |
|---|---|
| Statistical question | Clearly separated spread **across series** from variation **over time** |
| Comparison groups | `by(job,environment)`/`without(...)` matches ownership without mixing staging |
| Observation set | Defined whether each element is a process, instance, pod, queue, or request |
| Metric type | Counters use `rate` first; Gauges use current or range values meaningfully |
| Units | Stddev shares source units; variance has squared units |
| Sampling | Accounts for population formula and equal weighting across series/samples |
| Cardinality | Selectors are scoped; method/status collapsed before comparing instances |
| Replica count | Checks `count` and expected inventory to avoid single-element illusions |
| Missing data | Monitors `up`, staleness, scrape gaps, and target relabeling |
| Mean near 0 | CV guarded against division by zero and ultra-low traffic |
| Histograms | Never applies `stddev` directly to native histograms or classic bucket counts to infer latency SD |
| Alerting | Thresholds calibrated to baseline, with `for` duration and runbook |
| Grafana | Axes and units labeled accurately; `mean`/`stddev`/`count` compared over same range |
| Performance | Subquery resolution/window sized reasonably; recording rules used for repeated heavy queries |
| Verification | Tested on both illustrative and live data; API warnings/annotations inspected |

## 21. Official References

- [Prometheus — Aggregation operators](https://prometheus.io/docs/prometheus/latest/querying/operators/#aggregation-operators): syntax for `stddev`, `stdvar`, `by`, `without`, population standard deviation/variance, and native histogram behavior.
- [Prometheus — Query functions / over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/#_aggregation_over_time): `stddev_over_time`, `stdvar_over_time`, sample weighting in ranges, and histogram handling.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, staleness, lookback, and `[range:resolution]` subqueries.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `increase()`, `histogram_count()`, `histogram_quantile()`, `deriv()`.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): why buckets must be aggregated properly before computing latency quantiles.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precomputing heavy expressions, rule group structure, and output labels.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): writing alert `expr`, `for`, labels, and annotations.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): checking instant queries, warnings/annotations, and query status.

**Key takeaway:** `stddev/stdvar` answer **"how much do present series differ from each other right now?"**; `stddev_over_time/stdvar_over_time` answer **"how much did a single series fluctuate over the historical window?"**. Choose the right unit of observation, remember the **population formula**, run `rate` before comparing Counters, inspect `count`/`mean` alongside `stddev`, and never mistake dispersion across replicas for individual request latency distribution. A low stddev is trustworthy only once you confirm **enough expected targets are present**.

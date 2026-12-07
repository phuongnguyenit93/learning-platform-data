# Subquery: Outer Window, Inner Evaluation Step, and Execution Cost

In PromQL, many problems require viewing **the progression of a computed result**, not just raw samples. For instance, to find the **peak request rate over one hour**, we can compute `rate(http_requests_total[5m])` multiple times across an hour and take the maximum. Writing just `rate(http_requests_total[1h])` yields **the average rate over the whole hour**, not the traffic peak. A **subquery** lets you embed that sequence of evaluations inside a single PromQL expression.

This lesson belongs to the **Query Time Semantics** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. When operating Prometheus from scrape/discovery/relabeling through PromQL, recording/alerting rules, TSDB, and Grafana, subqueries are powerful yet easily misunderstood regarding **time windows, resolution, and execution cost**. A syntactically valid subquery can still make dashboards very slow, hit query limits, or return numbers that diverge from business intent.

## 1. Learning objectives

After this lesson, you can:

1. Recognize the `<instant_query>[<range>:<resolution>]` syntax and explain why a subquery returns a **range vector**.
2. Distinguish **the inner function window** (e.g., `[5m]` of `rate`), **the outer subquery window** (`[1h:1m]`), and **the graph query step** (`query_range`).
3. Describe the evaluation timestamps of the inner expression, **independent step alignment**, default resolution calculation, and effects of missing data/staleness.
4. Write queries to find **maximum/average/p95 of a rate series**, without confusing them with a one-hour average rate or request latency p95.
5. Use `offset`, `@`, and nested subqueries when genuinely needed; determine how far back historical data must be read.
6. Estimate cost by series count, range, resolution, and outer evaluation count; understand the role of recording rules and filtering labels before aggregating.
7. Verify results via Prometheus Expression Browser/HTTP API, use Grafana appropriately, and diagnose "no data", query timeouts, or `too many samples` errors.

## 2. Reviewing instant vectors, range vectors, and evaluation time

Prometheus stores samples of each time series by timestamp. For an evaluation timestamp `T`, different expression forms yield different data types:

| Expression | Result type | Meaning at `T` |
|---|---|---|
| `http_requests_total{job="api"}` | Instant vector | One qualifying sample near `T` for each still-current series, within lookback/staleness limits |
| `http_requests_total{job="api"}[5m]` | Range vector | Raw samples of each series in the window from `T−5m` to `T` |
| `rate(http_requests_total{job="api"}[5m])` | Instant vector | One Counter increase rate/second **estimated over 5 minutes** per series at `T` |
| `rate(http_requests_total{job="api"}[5m])[1h:1m]` | Range vector | **A sequence of rate values** computed at multiple timestamps over the past hour, 1 minute apart |
| `max_over_time(rate(http_requests_total{job="api"}[5m])[1h:1m])` | Instant vector | Maximum rate value across subquery timestamps that produced results |

**Distinguish immediately:** range selector `metric[5m]` fetches **pre-stored samples**, whereas subquery `expression[1h:1m]` must **execute the expression repeatedly** across internal timestamps. Both produce a range vector, yet their data sources and costs can differ dramatically.

An instant query at `T` produces a result at one timestamp. An outer `query_range` asks to compute an expression at multiple timestamps `T₀, T₀+step, ..., T₁`. If the expression contains a subquery, each outer timestamp can require an entire **historical window of inner results**.

## 3. Exact syntax of a subquery

General pattern:

```text
<instant_query>[<range>:<resolution>]
```

Time modifiers may follow a subquery:

```text
<instant_query>[<range>:<resolution>] [@ <timestamp>] [offset <duration>]
```

Common example from official documentation:

```promql
rate(http_requests_total[5m])[30m:1m]
```

Read from **inside out**:

1. `http_requests_total[5m]`: at each internal timestamp, fetches **the preceding 5 minutes of Counter samples**.
2. `rate(...)`: computes **rate/sec** per series at that internal timestamp; each output is an **instant vector**.
3. `[30m:1m]`: evaluates `rate(...)` at timestamps aligned **1 minute apart** over the **past 30-minute** window, producing a **range vector** of rate values.

| Component | Meaning | Example |
|---|---|---|
| `<instant_query>` | Valid expression returning an instant vector; may be `rate`, `sum`, operators, or nested functions | `sum by(job)(rate(...[5m]))` |
| `<range>` | Historical length of **inner expression outputs** to collect | `30m`, `1h`, `7d` |
| `<resolution>` | Evaluation step of the **inner expression** across history | `15s`, `1m`, `5m` |
| `@ <timestamp>` | Pins subquery evaluation time at a specific timestamp | `@ 1700000000` |
| `offset <duration>` | Shifts subquery window into the past (or negative offset if appropriate) | `offset 1d` |

**Mind the colon `:`:** `rate(metric[5m])[1h]` is **not** valid subquery syntax. A subquery requires a colon `:`:

```promql
# Valid, specifies a 1-minute step explicitly.
rate(http_requests_total[5m])[1h:1m]
```

```promql
# Valid, resolution omitted.
rate(http_requests_total[5m])[1h:]
```

If `<resolution>` is left blank, Prometheus uses the configured **global evaluation interval**, **not defaulting to `scrape_interval` and not automatically using the Grafana panel step**. Typically `global.evaluation_interval` defaults to 1 minute in Prometheus config, yet always verify the actual config.

### 3.1. Why are parentheses sometimes needed?

When the inner expression is an aggregation or combines multiple operators, use parentheses to clarify that the **entire expression** is evaluated across the subquery:

```promql
(
  sum by (job) (
    rate(http_requests_total[5m])
  )
)[1h:1m]
```

This is a range vector of **job-aggregated request rate per minute**, not raw Counters. Typically this range vector is passed into `max_over_time`, `avg_over_time`, or `quantile_over_time`.

## 4. Three "windows/steps" not to confuse

Consider the expression:

```promql
max_over_time(
  rate(http_requests_total{job="api"}[5m])[1h:1m]
)
```

| Factor | Location | What does it control? |
|---|---|---|
| **Rate window** | `[5m]` inside `rate` | Each rate value uses **Counter samples from 5 minutes prior to the internal timestamp** |
| **Subquery window** | `[1h:1m]`, the `1h` part | Collects **the sequence of rate values over one hour** prior to the outer evaluation time |
| **Inner step** | `[1h:1m]`, the `1m` part | Computes one rate value on a roughly one-minute time grid |
| **Outer graph step** | `step` of `/api/v1/query_range` or Grafana | Evaluates **the entire `max_over_time(...)` expression** how many times across the chart range |

There is no `1h / 5m` formula to derive the subquery step. `5m` is the rate window, whereas `1m` is the rate evaluation cadence. For an instant query, `max_over_time` looks at the results of the rate runs over the past hour and picks the maximum value.

```mermaid
flowchart TB
    A["Outer query timestamp T"] --> B["Subquery: [1h:1m]<br/>tau timestamps over 1 hour"]
    B --> C["Each tau: rate(counter[5m])<br/>reads raw samples in tau-5m..tau"]
    C --> D["Range vector<br/>of rate values"]
    D --> E["max_over_time<br/>one result at T"]
```

## 5. Illustrative timeline: 5-minute rate over one hour

Suppose an instant query evaluates at **12:00 UTC**, with a 1-minute internal interval and minute-aligned timestamps:

```text
Raw Counter scraped over time: 11:25 ... 11:40 ... 11:55 ... 12:00

Subquery  [1h:1m]                 11:00 ─────────────────────── 12:00
Rate value at 11:01                   [10:56 ...... 11:01]
Rate value at 11:02                    [10:57 ...... 11:02]
 ...
Rate value at 11:58                                          [11:53 .. 11:58]
Rate value at 11:59                                           [11:54 .. 11:59]
Rate value at 12:00                                            [11:55 .. 12:00]

max_over_time → takes MAX of the rate values present in the range vector.
```

The subquery window spans roughly `(11:00,12:00]` in this illustration. Because PromQL range selectors have an **open** left boundary and a **closed** right boundary, the timestamp right at 11:00 does not appear in the final range vector when boundaries align exactly. With a 1-minute grid, there are roughly **60 points** `11:01 ... 12:00` per series if every evaluation returns data; not necessarily 61.

**Deeper historical read:** the rate computed at 11:01 needs Counter samples from 5 minutes earlier, i.e., starting around 10:56. Therefore, even though the subquery asks for **one hour of rate values**, **raw** data must be available starting roughly **an extra five minutes** before the one-hour boundary (depending on alignment and sample presence).

Internal timestamps **do not have to match scrape timestamps exactly**. For instance, a target scrapes every 15 seconds while the subquery step is 1 minute: one rate value uses **multiple scrape samples**, while the subquery keeps **one rate result per minute**. If samples are missing in a window, `rate()` may return no value at that timestamp.

### 5.1. Subquery grid is aligned independently

Prometheus documentation explicitly states that subquery steps are **aligned independently of the parent query evaluation time**. If the outer query runs at **12:00:17**, the 1-minute internal timestamps are not necessarily 11:01:17, 11:02:17...; they follow an independent minute grid. There may be **no internal sample right at 12:00:17**, with the latest nearby point being 12:00:00 if minute-aligned.

Consequently, changing `resolution` from `1m` to `37s` or shifting the query time by a few seconds can change the evaluated timestamp set and alter `max_over_time`/`quantile_over_time` outputs, especially with brief spikes. **Higher resolution does not create new raw data**; it only re-evaluates the expression more densely.

## 6. Four business questions easily confused

Suppose `http_requests_total` is a request-count Counter with some traffic bursts.

### 6.1. "Average request rate over one hour"

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[1h])
)
```

Each instance has its rate computed over the full hour, then summed by job. Output unit is **requests/second**, smoothed over a one-hour window. This is not the peak.

### 6.2. "Peak 5-minute request rate within one hour"

```promql
max_over_time(
  (
    sum by (job) (
      rate(http_requests_total{job="api"}[5m])
    )
  )[1h:1m]
)
```

At each internal timestamp, `rate(...[5m])` computes per-instance requests/s, `sum by(job)` sums requests/s across the job, and then `max_over_time` finds the maximum value within one hour. **The final unit remains requests/second**, not total requests.

**Important:** do not use `sum by(job)(max_over_time(rate(metric[5m])[1h:1m]))` if the requirement is **peak total job traffic**. That way takes each instance's max **individually at potentially different timestamps** and sums them, which can exceed the true peak of simultaneous total traffic.

### 6.3. "Average of 5-minute rate values over one hour"

```promql
avg_over_time(
  (
    sum by (job) (
      rate(http_requests_total{job="api"}[5m])
    )
  )[1h:1m]
)
```

This is the average **across internal timestamps** of the total 5-minute rate. It **does not necessarily equal** `sum(rate(metric[1h]))` due to `rate` extrapolation, overlapping windows, missing data, and alignment. If the goal is simply total/average requests over one hour, a direct `rate`/`increase` query is usually clearer.

### 6.4. "Number of requests increased in one hour"

```promql
sum by (job) (
  increase(http_requests_total{job="api"}[1h])
)
```

The result has **unit requests**, not requests/second. **Do not** use `sum_over_time(rate(metric[5m])[1h:1m])` to "count requests": summing rate values sampled per minute still has unit **requests/second** and depends on step, rather than integrating over time.

| Question | Conceptual expression | Unit |
|---|---|---|
| Long-term average rate | `rate(counter[1h])` | requests/s |
| Peak short-term rate in 1h | `max_over_time(rate(counter[5m])[1h:1m])` | requests/s |
| Average of short-term rates | `avg_over_time(rate(counter[5m])[1h:1m])` | requests/s |
| Request increase in 1h | `increase(counter[1h])` | requests |

## 7. Why must you `rate` before `sum`ming a Counter?

A Counter can **reset** when an instance restarts. `rate` and `increase` detect resets on **each individual Counter series**. Summing Counters first and computing rate afterward allows one instance's reset to be masked by other instances, corrupting the rate.

**Correct pattern:**

```promql
max_over_time(
  (
    sum by (job) (
      rate(http_requests_total{job="api"}[5m])
    )
  )[1h:1m]
)
```

**Pattern to avoid semantically:**

```promql
rate(
  (
    sum by (job) (http_requests_total{job="api"})
  )[5m:1m]
)
```

The second pattern **may be syntactically valid** because a subquery builds a range vector from an aggregated expression, yet `rate` then sees a **summed Counter with resets mixed across instances**. Valid syntax to run does not mean the calculation is right.

For classic histograms, compute `rate` per `_bucket` series first, then `sum by(le,job)` and `histogram_quantile()`; if you want to track p95 fluctuations over one hour, you can wrap **the entire p95 instant-vector expression** in a subquery for `max_over_time` or `quantile_over_time`, while understanding the different statistical meanings.

## 8. Subqueries with histograms, quantiles, and SLOs

Suppose a classic histogram metric `http_request_duration_seconds_bucket` is emitted with labels `le`, `job`, and `route`. To find the **(estimated) maximum p95 latency within one hour** for the checkout route:

```promql
max_over_time(
  (
    histogram_quantile(
      0.95,
      sum by (le, route) (
        rate(
          http_request_duration_seconds_bucket{
            job="api",
            route="/checkout"
          }[5m]
        )
      )
    )
  )[1h:1m]
)
```

Meaning: at each 1-minute timestamp, estimate p95 latency from 5-minute bucket rates; then pick the **highest p95 among evaluated timestamps** over one hour. The result unit is **seconds**, assuming the source histogram measures seconds.

**Do not confuse with p95 across all requests in one hour**. The following pattern asks a different question:

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(
      http_request_duration_seconds_bucket{
        job="api",
        route="/checkout"
      }[1h]
    )
  )
)
```

The second expression estimates **a single p95** from the request distribution over a one-hour window; it can differ substantially from "the highest p95 of five-minute windows within one hour". Both are useful, yet answer **two distinct questions**.

### 8.1. P95 of a rate series is not p95 of request latency

```promql
quantile_over_time(
  0.95,
  rate(http_requests_total{job="api"}[5m])[1h:1m]
)
```

This expression gives the **95th percentile of step-sampled rate values** over one hour, per Counter series. It does **not** give HTTP request latency p95; for latency distributions, use an appropriately instrumented histogram/summary.

### 8.2. Native histograms

In Prometheus versions supporting native histograms, subqueries can carry **histogram samples**, not only floats. However, `*_over_time` functions vary in histogram support: for example, `avg_over_time` and `sum_over_time` handle histograms per specific rules, whereas many functions like `quantile_over_time` primarily handle float samples and may drop histogram samples with an annotation.

During classic → native migration, check **sample types** and query warnings instead of assuming all `*_over_time` calls behave identically. For native latency quantiles, typically use `histogram_quantile(0.95, sum by (...)(rate(native_histogram[5m])))` to turn the histogram into a **float p95** at each timestamp, and only then feed it into a subquery if you need to track p95 fluctuations.

## 9. Default resolution, scrape interval, and Grafana step

Three settings all mention "interval/step", yet **belong to three separate layers**:

| Setting | Example | Actual effect |
|---|---|---|
| `global.scrape_interval` | `15s` | Cadence for collecting raw samples from targets |
| `global.evaluation_interval` | `1m` | Default cadence for rule evaluation and **default subquery resolution when omitted after `:`** |
| `[1h:1m]` | `1m` | **Explicitly specified internal resolution** for a specific subquery |
| `query_range.step` | `5m` | Evaluation step of the **entire expression** in a range API query |
| Grafana panel Min step/interval | `1m`, `5m` | Affects `query_range` step or Grafana-constructed time variables; does not rewrite a hardcoded `:1m` |

Example configuration:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m
```

With:

```promql
max_over_time(rate(http_requests_total[5m])[1h:])
```

the subquery resolution takes **1m from evaluation interval** in this example, not 15s. However, with:

```promql
max_over_time(rate(http_requests_total[5m])[1h:15s])
```

resolution **15s** is specified directly and **does not depend on the 1m default**. This increases internal rate evaluations roughly fourfold, even when scrape interval stays unchanged.

**When using Grafana:** `$__interval` or `$__rate_interval` variables can scale with time range width and panel pixels, yet they are **Grafana-interpolated variables**. If you intentionally insert a variable into a subquery, actual resolution changes after interpolation; if the expression hardcodes `[1h:1m]`, Grafana does not turn 1m into 5m merely because outer point count shrinks.

## 10. Instant queries vs `query_range` containing a subquery

### 10.1. An instant query

```promql
max_over_time(rate(http_requests_total[5m])[1h:1m])
```

Evaluates **once** at the requested timestamp (e.g., `T=12:00`). Internally it still performs multiple `rate` evaluations at 1m timestamps over the preceding hour.

### 10.2. A `query_range` on a dashboard

Grafana or the HTTP API can request the entire expression above from 00:00 to 12:00, step 5m:

```bash
curl --fail --silent --show-error --get \
  --data-urlencode 'query=max_over_time(rate(http_requests_total[5m])[1h:1m])' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-01T12:00:00Z' \
  --data-urlencode 'step=300s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

With an outer 5-minute step, there are about **145 outer evaluation timestamps** over 12 hours (both ends inclusive if aligned). At each timestamp, the output requires a **1h** window of rates at **1m** internal resolution. Prometheus can optimize and reuse intermediate data within a single query; you should not multiply `145 × 60` and claim that is the exact number of backend data reads, yet **two time layers** still make the query heavier than a simple rate.

The raw historical span the query may require is not just the 12 hours on the chart axis: the first outer point at 00:00 still needs rates from **one hour prior**, and the earliest rates also need **5 minutes of Counter data** before their internal timestamps. Thus plotting a complete 00:00–12:00 chart may require reading data starting around **22:55 the previous day**.

### Distinguishing four result types

| API call | Expression | Primary result shape |
|---|---|---|
| `/api/v1/query` | `rate(metric[5m])` | Instant vector |
| `/api/v1/query` | `rate(metric[5m])[1h:1m]` | Range vector (matrix) of rate values |
| `/api/v1/query` | `max_over_time(rate(metric[5m])[1h:1m])` | Instant vector |
| `/api/v1/query_range` | `max_over_time(rate(metric[5m])[1h:1m])` | Matrix of full-expression results across outer steps |

In the Prometheus Expression Browser, a **standalone range vector** can be viewed in Table/console or via the HTTP API, yet cannot always be graphed directly like an instant vector. Use `*_over_time` to turn a subquery's range vector into an instant vector when you need one value per chart step.

## 11. `offset` and `@` on subqueries: shifting or pinning time

### 11.1. Shifting the entire subquery window into the past

```promql
max_over_time(
  rate(http_requests_total{job="api"}[5m])[1h:1m] offset 1d
)
```

When evaluated externally at `T`, the subquery queries **the corresponding hour yesterday** (`T−1d−1h` to `T−1d`) instead of the hour immediately preceding `T`. Each past `rate` evaluation still fetches **5 minutes of Counter data before its internal timestamp**.

Comparing "peak rate in the past hour" against "peak rate in the same hour yesterday":

```promql
max_over_time(rate(http_requests_total{job="api"}[5m])[1h:1m])
/
max_over_time(rate(http_requests_total{job="api"}[5m])[1h:1m] offset 1d)
```

This is a **ratio of two peaks** across two spans, not a ratio of total requests or average traffic. Handle zero denominators or missing series per dashboard requirements.

### 11.2. Pinning timestamp with `@`

```promql
max_over_time(
  rate(http_requests_total{job="api"}[5m])[1h:1m] @ 1700000000
)
```

`1700000000` is an **illustrative** Unix timestamp, not "the current time". When pinning a subquery with `@`, every outer query evaluation looks at the **same pinned time span** at that timestamp. This supports comparing against a fixed historical baseline, though it can confuse dashboard viewers because the chart may appear as a constant line across `T`.

Per PromQL documentation, `@` and `offset` can be used on selectors or subqueries in supported syntax; place them **immediately after the relevant selector/subquery**, not attached arbitrarily to `max_over_time(...)`. Verify modifier order and Prometheus version via `promtool`/Expression Browser.

## 12. Staleness, lookback, and missing data during inner evaluations

A subquery **does not automatically fill all grid timestamps with valid data**. Each inner expression evaluation follows PromQL semantics at its internal timestamp:

- Instant vector selectors pick the latest sample within **lookback delta** (typically 5 minutes default), while **stale markers** can make series vanish sooner.
- Range selectors like `counter[5m]` select actual samples inside the range with left-open/right-closed rules; `rate()` needs enough samples to compute.
- When scrapes fail, targets are dropped by relabeling, or exporters omit metrics, some internal timestamps may **produce no value**.
- `max_over_time` and `avg_over_time` compute only over **samples present in their range vector**. They do not treat missing timestamps as 0 or outage.
- If a metric name disappears and returns, changes labels, or switches type from float to native histogram, some timestamps may lack results or emit annotations/warnings.

### Illustrating skew from missing data

Suppose subquery `rate(counter[5m])[1h:1m]` expects around 60 evaluations, yet the exporter stopped being scraped for 20 minutes. Only a subset of points may be computed successfully. Then:

```promql
avg_over_time(rate(http_requests_total[5m])[1h:1m])
```

gives the **average of remaining present values**, not "a representative whole-hour average including 20 minutes of lost data". If missing timestamps cluster during peak load, the average can be artificially low. `max_over_time` can also miss spikes occurring between evaluation timestamps or during missing-sample periods.

**Do not patch every case with `or vector(0)`:** zero-filling can erase the boundary between "service genuinely received zero requests" and "unable to observe". For critical SLOs, track `up`, coverage, sample freshness, and expected target counts separately.

### 12.1. Evaluation timestamps and accuracy

If `scrape_interval` is 15s while subquery resolution is 5m, a short request-rate spike may **not be sampled at a grid timestamp**. Conversely, shrinking resolution to 1s **does not increase scrape frequency**; multiple `rate` runs will reuse nearly the same raw sample set, making the query heavier without necessarily adding useful information.

Choose resolution based on the phenomenon to detect, scrape cadence, inner function window, aliasing risk, and query budget. Too coarse a resolution drops peaks; too fine causes redundant computation.

## 13. Execution cost: time span × timestamp count × series count

Subqueries typically cost more than an instant expression because they re-evaluate the expression at many timestamps.

### 13.1. Order-of-magnitude estimation

For subquery `expr[R:S]`:

```text
R = subquery window length, e.g., 2h
S = internal resolution, e.g., 10s
N = number of time series returned by expr, e.g., 5,000

Internal timestamps per window lookback ≈ R / S
Intermediate result points ≈ N × R / S
```

Example:

```text
R = 2 hours = 7,200 seconds
S = 10 seconds
N = 5,000 series

R / S ≈ 720 timestamps/series
N × R / S ≈ 3,600,000 intermediate points
```

The **3.6 million** figure is only an **estimate of intermediate result sequence size**, not raw samples read from TSDB, exact bytes, or total engine operations. One float point holds value and timestamp, plus labels, memory structures, raw samples, and overhead; actual cost can be substantially higher. If `expr` contains `rate(metric[5m])`, each internal timestamp must also inspect **samples over its preceding 5 minutes**.

| Change | Qualitative impact |
|---|---|
| Increase `R` from 1h to 24h | More internal timestamps and deeper historical reads |
| Decrease `S` from 1m to 5s | Multiplies timestamp count by roughly **12×** |
| Increase `N` from 100 to 10,000 series | Multiplies intermediate result series by roughly **100×** |
| Multiple outer evaluations in `query_range` | Adds evaluation layer; historical windows can overlap and engine may reuse work |
| Nesting a subquery inside a subquery | Adds timestamp layers and computations; each layer must be controlled |
| Inner `expr` with heavy `join`, `label_replace`, `histogram_quantile` | Increases CPU and series/matching operations |

**Note on `query_range`:** do not always multiply `outer steps × inner steps` naively to deduce exact TSDB reads, because Prometheus can execute inner ranges over a **combined span** and reuse results. However, for a multi-day dashboard, **each outer result needs enough history for the subquery**, so total points and evaluation cost can still be huge.

### 13.2. A disproportionate-cost example

```promql
max_over_time(
  rate(container_cpu_usage_seconds_total{namespace=~".+"}[5m])[7d:1s]
)
```

One week has `604,800` seconds. A 1-second resolution generates roughly **604,800 timestamps per series**. Across 2,000 container series, the estimate can exceed **1.2 billion internal points** for a weekly span, before counting other overhead. This is an example **to avoid**, not a recommended way to monitor CPU.

Replace with a range/resolution matching requirements:

```promql
max_over_time(
  (
    sum by (namespace) (
      rate(container_cpu_usage_seconds_total{namespace="payments"}[5m])
    )
  )[1h:1m]
)
```

**Filtering `namespace`**, **computing `rate` per Counter first**, and **aggregating along the needed dimension before the subquery** shrinks intermediate series count and narrows history. It does not eliminate the cost of reading raw samples from containers, yet substantially cuts the data carried through the subquery window.

## 14. Query optimization: solve the right problem before adding resources

### 14.1. Choose sensible windows and steps

- Use a subquery only when you need **historical analysis of a computed expression** (e.g., peak 5m rate in an hour).
- If you need **total requests in an hour**, use `increase(counter[1h])`, not a multi-layer subquery.
- Start with resolution sufficient for the goal: e.g., 1m for 15s/30s scrapes; evaluate whether 1m spikes must be caught before lowering to 5s.
- Do not reflexively set resolution smaller than scrape interval: extra `rate` runs do not invent new raw measurements.
- Make the inner `rate` window just wide enough to retain samples across scrape jitter/misses; too small yields empty or noisy results.

### 14.2. Reduce series early while preserving semantics

```promql
# Filter targets early by job/namespace, rate first, aggregate before subquery.
max_over_time(
  (
    sum by (service) (
      rate(
        http_requests_total{
          namespace="payments",
          job=~"api|worker"
        }[5m]
      )
    )
  )[1h:1m]
)
```

The series set entering `max_over_time` shrinks to one series per `service` instead of every `instance`/`pod`/`status`. However, decide **whether dropping `status`/`method` labels is acceptable**: to find peaks per method, keep `method` in `sum by(service,method)`.

Do not do `sum(counter)` before `rate`; reducing series in the wrong order breaks Counter reset handling. Optimization is only valid when it **does not change the business question**.

### 14.3. Recording rules for reused expressions

If multiple dashboards and alerts repeat an aggregated rate expression, use a recording rule precomputed on a cadence:

```yaml
groups:
  - name: api-request-rates
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total{job=~"api|worker"}[5m])
          )
```

Once the rule runs and accumulates sufficient history, query:

```promql
max_over_time(job:http_requests:rate5m{job="api"}[1h])
```

Compared to a subquery:

```promql
max_over_time(
  (
    sum by (job) (
      rate(http_requests_total{job="api"}[5m])
    )
  )[1h:1m]
)
```

A recording rule **pays the rate computation cost periodically** once and reuses results across dashboards. It adds stored series in TSDB, so manage naming/labels, retention, rule evaluation interval, and rule manager load. The two expressions can differ slightly due to **rule evaluation timestamps, sample availability, resets, and time alignment**; never promise bit-for-bit equality.

**Do not replace every subquery with a recording rule:** for ad-hoc analysis on old data, subqueries let you query immediately without waiting for a rule to accumulate history. Recording rules fit stable, frequently queried expressions needing efficiency.

## 15. Nested subqueries and multi-layer cost

PromQL allows a subquery **inside another subquery** when the outer expression needs to track history of an intermediate result.

```promql
max_over_time(
  (
    avg_over_time(
      rate(http_requests_total{job="api"}[5m])[10m:1m]
    )
  )[1h:5m]
)
```

Read from inside out:

1. Compute 5m `rate` at 1m timestamps over 10m.
2. `avg_over_time` averages rates over 10m — producing an **instant vector** at each timestamp of the next layer.
3. Subquery `[1h:5m]` evaluates that instant vector at timestamps spaced 5m apart over one hour.
4. `max_over_time` finds the peak of those 10m averages within one hour.

This result differs from `max_over_time(rate(counter[5m])[1h:1m])`: taking the **peak of 10m averages** applies stronger smoothing and may miss brief spikes. Nested subqueries also demand deeper history: 1h outer, 10m inner, 5m rate window, plus alignment/missing-sample effects.

For simpler questions, **one subquery or direct range selector** is usually easier to reason about. When multiple layers are unavoidable, document **units, series counts, windows, resolutions, and purpose of each layer**, and estimate cost.

## 16. Diagnosing common errors

| Symptom | Cause | How to inspect/fix |
|---|---|---|
| Parser error on `rate(metric[5m])[1h]` | Missing `:` of subquery | Write `rate(metric[5m])[1h:1m]` or `[1h:]` |
| Direct query `rate(metric[5m])[1h:1m]` hard to plot in Graph | Output is a **range vector**, not an instant vector | Wrap in `max_over_time`, `avg_over_time`, `quantile_over_time` per goal |
| Output shifts when changing `:1m` to `:10s` | Denser internal evaluation grid catches different fluctuations | Compare timestamps, scrape interval, spikes, and metric gaps |
| `[1h:]` point count differs from 15s scrapes | Default step is **global evaluation interval** | Check `global.evaluation_interval`; specify `:15s` if genuinely needed |
| Query with `rate(...[1m])` returns empty | Insufficient samples in window, scrape jitter/gaps | Check `up`, `scrape_interval`, timestamps, and widen window reasonably |
| `avg_over_time` still has output when exporter is down | Function computes only over present points, does not insert 0 | Monitor coverage and `up` separately |
| `max_over_time` misses a 1-minute spike | Inner resolution too coarse or rate window smooths it | Adjust step/window to match the phenomenon to observe |
| `max_over_time` runs very slowly | Range too long, resolution too small, too many series | Narrow labels, aggregate in right order, raise step, or use recording rule |
| `query_range` far more expensive than instant query | Multiple outer evaluations plus subquery history | Shrink time span, raise outer step; check union history, recording rules |
| Query reports `too many samples` or timeout | Exceeded query engine limits/resources | Reduce dimensions/range/resolution, benchmark query, do not raise limits blindly |
| Job total peak higher than expected | Computed `sum(max(instance rate))` instead of `max(sum(rate))` | Aggregate instances **at the same timestamp** before taking max |
| Counter rate wrong after restart | `sum(counter)` before `rate` masked reset | `rate` per series first, then `sum` |
| p95 too high/low when wrapped in subquery | Taking max of per-window p95 instead of hourly p95 | Re-verify the question and order of `histogram_quantile`/`*_over_time` |
| Grafana output differs from Expression Browser | `query_range.step`, evaluation timestamp, interpolated variables, or different backend | Compare post-interpolation query, start/end/step, datasource, and subquery resolution |
| Beginning of chart is empty | Lacks raw history before `start` for both windows | Check when ingestion began and retention |

### Ordered debugging workflow

1. **Check raw metric:** does `http_requests_total{job="api"}` exist, with valid Counter values and labels?
2. **Check single rate:** does `rate(http_requests_total{job="api"}[5m])` return stable results; do scrapes have enough samples?
3. **Check bare subquery:** does `rate(http_requests_total{job="api"}[5m])[1h:1m]` have the expected sequence of points and timestamps?
4. **Wrap required function:** `max_over_time(...)`, `avg_over_time(...)`, or `quantile_over_time(...)` per business question.
5. **Isolate outer `query_range`:** test an instant query first, then pick a small graph span and explicit step.
6. **Measure cost:** query duration, query engine logs, series count, and raw samples; test raising resolution or scoping labels without altering meaning.
7. **Check data span:** budget history for `outer range + rate window + nested layers`, checking gaps and staleness.
8. **Check rules/Grafana:** do recording rules and raw queries share windows, cadence, metric labels, and datasource?

## 17. Hands-on practice: measuring peak rate and cost when changing resolution

**Prerequisites:** a Prometheus Server with at least one steadily increasing Counter such as `http_requests_total`; permission to run instant/`query_range` and view `/targets`. If that sample metric does not exist, substitute an existing Counter like `prometheus_http_requests_total` (with matching labels). Run cost experiments only in a **lab environment or narrow query span**, avoiding multi-day 1-second queries on production.

### Part A — Inspect each time layer

1. Query `http_requests_total{job="api"}` to view labels and values at the current time.
2. Run `rate(http_requests_total{job="api"}[5m])`.
3. Run `rate(http_requests_total{job="api"}[5m])[30m:1m]` in console/instant API. Inspect result timestamps.
4. Run `max_over_time(rate(http_requests_total{job="api"}[5m])[30m:1m])`.
5. Compare against `rate(http_requests_total{job="api"}[30m])` and explain why one is the **peak 5m rate** and the other is the **30m average rate**.

### Part B — Hand calculation on a sample dataset

Suppose subquery `rate(counter[5m])[15m:5m]` produces three aligned rate samples in the window:

| Subquery timestamp | Rate (requests/s) |
|---|---:|
| 11:50 | 10 |
| 11:55 | 25 |
| 12:00 | 15 |

For these exact three points, `max_over_time(...)` = **25 requests/s**, `avg_over_time(...)` = **(10 + 25 + 15)/3 ≈ 16.67 requests/s**, and `quantile_over_time(0.95, ...)` is a **quantile of the three rate values**. Do not conclude total requests over 15 minutes equal `10+25+15=50`, because the values are rates, not counts.

The three-point set is **hypothetical for calculation practice**; actual timestamp counts depend on window boundaries, resolution alignment, and evaluation time. At `T=12:00` with a 15m range and open left boundary, a 5m grid can include 11:50, 11:55, 12:00 while excluding 11:45.

### Part C — Changing resolution and estimating cost

Run sequentially with the same Counter and same 30m window:

```promql
max_over_time(rate(http_requests_total{job="api"}[5m])[30m:5m])
```

```promql
max_over_time(rate(http_requests_total{job="api"}[5m])[30m:1m])
```

```promql
max_over_time(rate(http_requests_total{job="api"}[5m])[30m:15s])
```

Record the estimated timestamp count for one series (roughly **6, 30, and 120** respectively), query duration, and max value. Do not expect the three outputs to always differ, yet understand why they **can** differ when brief spikes occur between sparse timestamps.

### Part D — Comparing outer query step and subquery resolution

In HTTP API or Grafana, plot:

```promql
max_over_time(rate(http_requests_total{job="api"}[5m])[1h:1m])
```

over a 6-hour span sequentially with **outer step** 1m and 5m, while keeping inner resolution `:1m`. Compare returned point counts and query duration. Goal: recognize that **outer step changes how many times the whole expression is evaluated**, while internally it still uses 1-minute resolution. Do not conflate the two concepts.

### Part E — Aggregation and recording rule

1. With a multi-instance metric, test `max_over_time(rate(metric[5m])[1h:1m])` and `max_over_time((sum by(job)(rate(metric[5m])))[1h:1m])`.
2. Describe how they answer different questions: **per-instance** peak vs **job-total** peak.
3. In the lab, create the recording rule `job:http_requests:rate5m` from section 14 if permitted, to accumulate data for a while.
4. Compare `max_over_time(job:http_requests:rate5m[1h])` against the subquery version over the same range/timestamp; explain differences due to cadence/alignment/samples.
5. Record the series count of the recording rule, reuse benefits, and TSDB storage impact.

### Self-check questions

1. **Does `[1h:1m]` in a subquery mean scraping every minute?** No; it only sets the **evaluation cadence of the inner expression**.
2. **Does `[1h:]` take its default step from `scrape_interval`?** No; it uses **global evaluation interval**.
3. **Does `rate(counter[5m])[1h:1m]` return an instant vector or a range vector?** Range vector.
4. **Does `rate(counter[1h])` equal `max_over_time(rate(counter[5m])[1h:1m])`?** No; one is the hourly rate, the other is the peak of 5m rates.
5. **Should you do `rate(sum(counter))` to reduce series?** No; individual Counter resets can be masked.
6. **If part of a subquery window lacks data, does `avg_over_time` automatically treat those timestamps as 0?** No.
7. **Does decreasing `step` from 1m to 5s make the exporter send data more frequently?** No.
8. **When is a recording rule needed?** When an expensive expression is reused frequently, needs precomputation, and extra stored series are acceptable.

## 18. Production operational checklist

| Question | Criterion |
|---|---|
| Business question | Clear whether seeking average, peak, percentiles of rate, or histogram quantile |
| Data type | `rate` applied only to Counters/valid histogram counters; output vector type known |
| Inner window | `[5m]`/`[10m]` chosen per scrape cadence, sufficient samples, right smoothing |
| Outer window | `[1h:...]` matches the historical span to analyze |
| Resolution | Explicitly specified or default `evaluation_interval` understood; not overly dense |
| Outer step | Checked `query_range`/Grafana step and required historical span |
| Alignment | Accounted for independent inner alignment and left-open boundary behavior |
| Missing data | Checked staleness, `up`, scrape gaps, and missing values |
| Cardinality | Scoped label selectors and aggregated in the right order before subquery |
| Cost | Estimated N series × range/step; never run weekly 1s windows on prod |
| Rules | Expensive repeated expressions evaluated for recording rules and sensible cadence |
| Grafana | Do not confuse Grafana interval with subquery `:resolution` |
| Validation | Tested query on small span, inspected annotations/warnings and runtime |
| Rollback | Simpler fallback query or precomputed rule available if subquery exceeds resources |

## 19. Official references

- [Prometheus — Querying basics / Subquery](https://prometheus.io/docs/prometheus/latest/querying/basics/#subquery): `[range:resolution]` syntax, range vector result, default resolution, `@`, and `offset`.
- [Prometheus — Subquery Support (official blog)](https://prometheus.io/blog/2019/01/28/subquery-support/): motivation, `min_over_time(rate(...)[30m:1m])` example, independent alignment, and performance implications.
- [Prometheus — Query examples](https://prometheus.io/docs/prometheus/latest/querying/examples/#subquery): subquery and nested subquery examples.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `max_over_time`, `avg_over_time`, `quantile_over_time`, `histogram_quantile`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/api/v1/query_range`, `start`, `end`, `step`, and limit parameters.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): pre-recording multi-step expressions for reuse.
- [Prometheus — Query optimization guidance](https://prometheus.io/docs/prometheus/latest/querying/basics/#avoiding-slow-queries-and-overloads): reducing series count, testing table view first, and recording rules.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): query range/step, panel variables, and high-cardinality optimization advice.

**Key reminder:** `rate(counter[5m])[1h:1m]` does not re-scrape the exporter; it **re-evaluates the 5-minute rate** at **1-minute** timestamps over a **one-hour window**, returning a **range vector**. `max_over_time`, `avg_over_time`, or `quantile_over_time` decides how that sequence is aggregated. Always distinguish **inner window, subquery range/resolution, and `query_range` outer step**, and constrain series/windows sensibly so a useful expression does not turn into a TSDB-overloading query.

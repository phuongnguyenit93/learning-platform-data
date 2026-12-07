# Differences Between Periodic Precomputation and Direct Queries on Raw Data

## Objectives and Context

In Prometheus, a Grafana chart can directly run the expression `sum by(job)(rate(http_requests_total[5m]))` over scraped counters. Another option is a **recording rule** that precomputes that expression every 30 seconds or every minute, stores it as a **new time series**, and has the dashboard simply read the precomputed metric name.

The two approaches can return similar values at a high level, yet they are **not equivalent at every point in time**. A recording rule has its own computation schedule, captures values at fixed evaluation points, depends on data ingested by evaluation time, and adds series to TSDB. A direct query evaluates at the timestamps Grafana requests, with freshly edited windows/labels/logic, at the cost of running PromQL over raw data on every read.

This lesson belongs to the **Recording Rules** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. It connects scraping, time series, PromQL, recording/alerting rules, TSDB, Grafana, and cardinality, latency, and performance trade-offs.

After this lesson, you will be able to:

1. Describe the data paths of **direct querying** and **periodic precomputation**.
2. Distinguish **scrape** timestamps, **rule evaluation** timestamps, and **query_range/Grafana** timestamps.
3. Explain why direct values and recorded values can differ even when the underlying PromQL is identical.
4. Design recording rules properly, including `interval`, `query_offset`, labels, metric names, and evaluation order.
5. Understand trade-offs among **CPU/query cost**, **freshness**, **resolution**, **storage**, and **cardinality**.
6. Avoid mistakes when computing `rate`, aggregating across series, averaging ratios, and consuming recorded ratios.
7. Handle slow rules, missed evaluations, stale series, configuration changes, and missing history.
8. Verify behavior using `promtool`, HTTP API, PromQL, dashboards, experiments, and operational checklists.

**Core thesis:** A recording rule is a **periodically computed record of a PromQL result**, not a "shortcut" that is always identical to running the raw PromQL at every timestamp.

## 1. Two Paths for Processing the Same Metric

### 1.1. Direct Query on Raw Data (*on-demand query*)

Suppose a service exposes:

~~~text
http_requests_total{job="checkout-api",instance="a:8080",code="200"} 12400
http_requests_total{job="checkout-api",instance="a:8080",code="500"} 250
http_requests_total{job="checkout-api",instance="b:8080",code="200"} 15700
~~~

Prometheus scrapes metrics into TSDB, and Grafana sends the query:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

Whenever a panel refreshes or a user changes the time range:

- Grafana sends an instant query or `query_range` with evaluation timestamps.
- The PromQL engine reads matching raw counters across each `[5m]` window.
- `rate()` computes the per-second rate of **each counter**, handling resets and extrapolating from samples.
- `sum by(job)` aggregates instances/statuses into one request/second rate per job.
- Results return via the API; **no new time series are automatically created in TSDB** just because someone queried.

If 50 dashboards reuse that expression, it may be recomputed many times from raw data, unless a specific cache layer or backend optimizes it. Never assume a query cache is always present.

### 1.2. Periodic Precomputation (*recording rule*)

In a rule file:

~~~yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total{job="checkout-api"}[5m])
          )
~~~

Prometheus uses the **rule manager** to evaluate `expr` every 30 seconds (when the rule group is loaded and running normally), then writes result elements as series named `job:http_requests:rate5m`.

Grafana can read:

~~~promql
job:http_requests:rate5m{job="checkout-api"}
~~~

At this point Grafana does not trigger re-execution of `rate(http_requests_total[5m])` when reading the recorded metric. It simply queries a stored result series; PromQL still looks up data and may do extra math if the dashboard applies functions or aggregations on top of that series.

### 1.3. Data Flow Diagram

~~~mermaid
flowchart TB
  E["Application / Exporter"] --> S["Scrape / ingest into Prometheus"]
  S --> R["Raw series in TSDB<br/>http_requests_total"]

  R --> Q["Query engine<br/>sum(rate(raw[5m]))"]
  Q --> D["Grafana queries directly<br/>at dashboard T"]

  R --> G["Rule manager<br/>evaluates periodically at T_rule"]
  G --> N["Recorded series in TSDB<br/>job:http_requests:rate5m"]
  N --> F["Grafana reads recorded metric<br/>at dashboard T"]

  G --> A["Alerting rule can<br/>consume recorded metric"]
~~~

Both paths rely on PromQL/TSDB, yet **where CPU is spent** and **when results are frozen** differ.

## 2. Comparison Table: Differences That Drive the Choice

| Criterion | Direct query on raw data | Precomputation via recording rule |
|---|---|---|
| When is it computed? | On every query, at timestamps T requested by the API | At the rule group's evaluation cycles |
| Who determines T? | Grafana, user, API `time`/`start/end/step` | Rule scheduler and `query_offset` if set |
| What data is read? | Raw series/windows at T | Result series written at past `T_rule` points |
| Value between two rule cycles | Computed fresh from raw samples | Usually selects the latest recorded sample within lookback, or absent |
| Cost per dashboard read | Can be high with broad selectors/ranges/aggregations | Usually lower when heavy expressions are already recorded |
| Server cost when nobody views | No dedicated cost for that expression | Rule still evaluates continuously, even with zero viewers |
| Storage cost | Generates no extra recorded series | Creates extra time series, samples, index, and churn |
| Usable source resolution | Can choose `step`/T per available raw data | Recorded resolution is capped by rule cadence, even with small Grafana steps |
| Ease of changing logic/labels | Edit query and re-read retained raw data | Editing a rule affects only subsequent writes, unless backfilled |
| History after creating query | Can compute backward across raw retention | Recorded metric has no automatic history before rule activation |
| When a rule fails/lags | Independent of this rule | Recorded samples may be missing |
| When raw data expires via retention | Cannot compute directly from expired raw data | Recorded results may remain if retention/storage backend keeps them |
| Best fit | Exploration, ad hoc, debugging, rarely used metrics, high flexibility | Frequently repeated dashboards/alerts, heavy math, standardized SLIs |

**Do not choose a recording rule merely because an expression is long.** If an expression reads only a few dozen series, is rarely used, or constantly needs custom parameters, running a rule 24/7 can cost more than it saves.

## 3. Three Clocks: Scrape, Rule, and Dashboard

Many discrepancies stem from confusing three types of timestamps:

| Clock | Config/example | Role |
|---|---|---|
| **Scrape** | `scrape_interval: 15s` | Collects samples from targets |
| **Rule evaluation** | `interval: 1m` | Evaluates expression and writes recorded sample |
| **Dashboard/query_range** | `step=10s` | Chooses timestamps T to read/evaluate expressions on charts |

The three clocks **do not need to match**. A rule group's `interval` does not alter `scrape_interval`. A Grafana `step` smaller than the rule `interval` does not create additional recorded samples.

### 3.1. An Illustrative Timeline

Suppose counters are scraped every 15 seconds and the recording rule runs every minute:

~~~text
Raw counter samples:
12:04:00, 12:04:15, 12:04:30, 12:04:45, 12:05:00, ...

Rule evaluations:
12:04:00, 12:05:00, 12:06:00, ...

Grafana query_range with step 15s:
12:04:00, 12:04:15, 12:04:30, 12:04:45, 12:05:00, ...
~~~

At `T=12:04:30`:

- **Direct query:** evaluates `sum(rate(raw[5m]))` at 12:04:30, reading roughly `(11:59:30,12:04:30]`.
- **Recorded query:** reads `job:http_requests:rate5m` at 12:04:30; the latest recorded sample may be **12:04:00** (if not stale and within lookback).
- **No recalculation occurs at 12:04:30** just because a user queries the recorded metric name.

If an event happens from 12:04:10 to 12:04:50, a direct query at 12:04:30 can reflect data ingested up to that moment. A recorded query at 12:04:30 still reads the prior result; the 12:05:00 rule cycle is the first chance to reflect the shift.

### 3.2. Evaluating at a Timestamp Is Not "Querying Real-Time State"

An instant vector selector such as:

~~~promql
job:http_requests:rate5m{job="checkout-api"}
~~~

can pick up a sample written before T thanks to the **lookback delta**, commonly 5 minutes by default. It does not interpolate from raw counters or re-run `rate` on every Grafana refresh.

To view the timestamp of the currently selected recorded sample:

~~~promql
timestamp(job:http_requests:rate5m{job="checkout-api"})
~~~

To measure sample age (seconds):

~~~promql
time()
-
timestamp(job:http_requests:rate5m{job="checkout-api"})
~~~

Values around 40–60 seconds can be completely normal if the rule group runs every minute and the query lands between writes. If age grows too large or the series is absent, check rule evaluation health and storage rather than concluding the app has zero traffic.

### 3.3. Rules in the Same Group Run Sequentially at the Same T

Rules within **one rule group** are evaluated **sequentially** and share **the same evaluation timestamp**. For instance, rule B can consume rule A's result within the same group once A succeeds:

~~~yaml
groups:
  - name: checkout-same-group
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))

      - record: job:http_requests:rate5m:positive
        expr: job:http_requests:rate5m > 0
~~~

This lets you construct ordered steps **inside a single group**. However:

- Never assume **ordering across different rule groups**; separate groups can evaluate independently/concurrently.
- A dependent rule in another group may read the previous cycle's data rather than the value computed in the same second.
- If you change `query_offset`, interval, or split groups, re-check when dependent data becomes available.
- When rule A fails or returns zero elements, rule B may lack data rather than receiving 0 automatically.

## 4. Numerical Experiments: Why Results Can Differ

### 4.1. Gauge Fluctuating Between Two Periodic Evaluations

Suppose these samples were ingested:

| UTC Time | `queue_depth{job="checkout-api"}` |
|---|---:|
| 12:04:00 | 3 |
| 12:04:15 | 10 |
| 12:04:30 | 80 |
| 12:04:45 | 2 |
| 12:05:00 | 2 |

Recording rule running **every 1 minute**:

~~~yaml
- record: job:queue_depth:sum
  expr: sum by (job) (queue_depth)
~~~

Assume the rule cycles at 12:04:00 and 12:05:00 succeed, with no `query_offset`, and corresponding samples are ingested. The recorded time series will hold:

~~~text
job:queue_depth:sum{job="checkout-api"} @12:04:00 = 3
job:queue_depth:sum{job="checkout-api"} @12:05:00 = 2
~~~

| Grafana query tick | Direct `sum by(job)(queue_depth)` | Recorded `job:queue_depth:sum` |
|---|---:|---:|
| 12:04:00 | 3 | 3 |
| 12:04:15 | 10 | 3 |
| 12:04:30 | **80** | **3** |
| 12:04:45 | 2 | 3 |
| 12:05:00 | 2 | 2 |

At 12:04:30, direct = 80 whereas recorded = 3. There is no PromQL bug: the direct expression reads the gauge sample at the requested timestamp, while the recorded selector fetches the latest result from the rule schedule.

After 12:05, the recorded gauge still **contains no 80** because the spike ended before the next evaluation cycle. Raw sample 80 may remain in TSDB. This type of recording rule **resamples** instantaneous values on its own schedule and can miss short spikes.

### 4.2. A Rule Using `max_over_time` Can Catch the Peak

Change the rule:

~~~yaml
- record: job:queue_depth:max5m
  expr: |
    max by (job) (
      max_over_time(queue_depth[5m])
    )
~~~

At the 12:05:00 cycle, `[5m]` includes the 80 sample from 12:04:30, so max can equal 80, **provided the raw sample arrived and the rule cycle succeeded**.

Distinguish three cases:

- `sum(queue_depth)` at each cycle can miss spikes between runs.
- `max_over_time(queue_depth[5m])` preserves spikes **that were scraped** while still inside the window.
- If a spike happens entirely between two **scrapes**, neither direct queries nor rules have a sample to see.

Choosing the right **statistical function** matters as much as choosing `interval`.

### 4.3. Counter Rate: Sliding Window at T

Suppose `sum by(job)(rate(http_requests_total[5m]))` yields **illustrative** results:

| Timestamp T | Direct | Rule running every minute |
|---|---:|---:|
| 12:04:00 | 8 req/s | Writes 8 req/s |
| 12:04:30 | 13 req/s | No rule cycle |
| 12:05:00 | 20 req/s | Writes 20 req/s |

When queried at 12:04:30, direct evaluates over `(11:59:30,12:04:30]` and yields 13 req/s. The recorded query typically picks the 12:04:00 sample = 8 req/s. A small Grafana `step` **does not trigger extra rule writes**.

`rate(...[5m])` with `interval: 1m` remains a **5-minute rate**, updated once per minute; it does not turn into a 1-minute rate. Setting `interval: 30s` keeps the 5-minute rate window while recording it more densely.

## 5. Lab: Configuring Precomputation for Total Rate and Error Ratio

### 5.1. `prometheus.yml`

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/checkout.rules.yml

scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets:
          - checkout-api:8080
~~~

`checkout-api:8080` is an illustrative endpoint; replace it with an address actually reachable from Prometheus. This example does not imply the service already exists on the reader's machine.

- `scrape_interval`: source collection cadence.
- `evaluation_interval`: default cadence for rule groups.
- Group `interval` can override the global default.
- `rule_files`: paths containing YAML rules, not where TSDB stores data.

### 5.2. `checkout.rules.yml`

~~~yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total{job="checkout-api"}[5m])
          )

      - record: job:http_errors:rate5m
        expr: |
          sum by (job) (
            rate(
              http_requests_total{
                job="checkout-api",
                code=~"5.."
              }[5m]
            )
          )

      - record: job:http_errors_per_requests:ratio_rate5m
        expr: |
          (
            (
              job:http_errors:rate5m
              or on (job)
              (0 * job:http_requests:rate5m)
            )
            /
            job:http_requests:rate5m
          )
          and on (job)
          (job:http_requests:rate5m > 0)
~~~

The rules execute sequentially in the same group at the same evaluation point:

1. Write total requests/second to `job:http_requests:rate5m`.
2. Write 5xx/second to `job:http_errors:rate5m`; error series may be absent if 5xx labels were never emitted.
3. Divide recorded rates and store error ratio when denominator is positive. `or on(job) (0*total)` is a fallback **only** for jobs with a total rate; it does not turn missing telemetry into 0.

This assumes instrumentation provides `http_requests_total` as a counter and `code` as the HTTP status label. If the real label is `status_code` or a gateway counts requests differently from the app, align the metric contract before trusting the ratio. At `T=0 request/s`, error ratio is mathematically undefined; the query above filters out that value.

**Recorded metric names** with colons are operator-defined naming conventions, not special names auto-generated by Prometheus.

### 5.3. Comparing Same Units at the Same Timestamp

Direct:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

Recorded:

~~~promql
job:http_requests:rate5m{job="checkout-api"}
~~~

Both share **requests/second** units and the `job` label set if the rule works properly. Yet they can align closely only when **evaluated at the same T, with matching raw samples, no `query_offset` skewing T**, and a successful rule evaluation at that timestamp.

Difference at the same query timestamp:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
-
on (job)
job:http_requests:rate5m{job="checkout-api"}
~~~

If one side is **absent**, subtraction returns no element for that job; that is **not** a zero error difference. Inspect both sides and sample presence separately.

### 5.4. Alert Reading the Recorded Ratio

~~~yaml
groups:
  - name: checkout-alerts
    interval: 30s
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: job:http_errors_per_requests:ratio_rate5m{job="checkout-api"} > 0.05
        for: 5m
        labels:
          severity: warning
          team: payments
        annotations:
          summary: "5xx error ratio of {{ $labels.job }} exceeds 5%"
~~~

This alert cuts the cost of computing the ratio each cycle, yet depends on the **upstream recording path**. Two groups sharing the same `interval` do not guarantee the **recorded group runs before the alert group** at the same T. When same-cycle dependency is critical, place rules in the same group in order; if split across groups, handle the lag and accept/test the difference.

`for: 5m` is how long the alert condition must stay true across evaluation cycles; it **does not turn `rate(...[5m])` into a 10-minute window**.

### 5.5. Checking Files and Loading Rules

After creating the corresponding lab files:

~~~bash
promtool check config prometheus.yml
promtool check rules checkout.rules.yml
~~~

Prometheus can reload via `SIGHUP`. If the process started with `--web.enable-lifecycle` and the endpoint is properly secured, you can use:

~~~bash
curl -X POST http://127.0.0.1:9090/-/reload
~~~

Do not expose the lifecycle API to the Internet. Both `promtool check` commands check syntax/configuration; they **do not prove** the rule has input samples, runs fast enough, or records accurate ratios. These are sample operations for a lab environment, not commands executed on the user's system.

## 6. Recording Rules Do Not Turn a Wrong Formula Into a Right One

A recording rule merely **saves the result of an expression**. It does not fix broken metric contracts, counter resets, ratio math, or dropped labels.

### 6.1. `rate` First, Aggregate Second

Right:

~~~promql
sum by (job) (
  rate(http_requests_total[5m])
)
~~~

Semantically wrong for counters when summing raw counters first and taking rate afterward:

~~~promql
rate(
  (sum by (job) (http_requests_total))[5m:30s]
)
~~~

One replica restarting can reset its counter while another keeps climbing; summing raw counters first can mask the reset. `rate` must process **each counter series** first, then `sum`. This rule applies to both direct queries and recording rules.

### 6.2. Record Numerator and Denominator to Aggregate Ratios Accurately

Example:

| Replica | Requests/5m | Errors/5m | Individual ratio |
|---|---:|---:|---:|
| a | 10 | 5 | 50% |
| b | 990 | 5 | ≈0.505% |

Service-wide error ratio:

\[
(5+5)/(10+990)=1\%.
\]

Unweighted average of the two ratios is ≈**25.25%**, severely wrong. Never use `avg by(job)(instance:error_ratio)` as a shortcut for the whole job. Record **total rate** and **error rate** at sufficiently detailed labels, aggregate numerators/denominators separately, and divide last.

For histogram latencies, similarly do not sum/average per-replica p95 quantiles to infer service-wide p95; aggregate distributions or compatible buckets/counts before computing quantiles.

### 6.3. A Recorded Rate Is Not a New Counter

`job:http_requests:rate5m` has units of **requests/second**, rising and falling with load; it is not a cumulative counter.

Wrong if trying to get requests/second again:

~~~promql
rate(job:http_requests:rate5m[5m])
~~~

Wrong if trying to get total requests over one hour:

~~~promql
increase(job:http_requests:rate5m[1h])
~~~

`rate/increase` apply counter/reset logic to a series that is already a rate, corrupting the quantity. If raw counters remain retained:

~~~promql
sum by (job) (
  increase(http_requests_total[1h])
)
~~~

If only the recorded rate remains, estimating total requests via **time-domain approximate integration** requires assumptions about cadence and missing intervals; you cannot reconstruct every exact raw counter change/reset from recorded rate snapshots.

### 6.4. Recorded p95/Average Cannot Automatically Aggregate Over Time

Suppose a rule produces:

~~~promql
job:http_request_duration_seconds:p95_5m
~~~

And a dashboard uses:

~~~promql
avg_over_time(job:http_request_duration_seconds:p95_5m[1h])
~~~

The result is the **average of 5-minute p95 values** at rule timestamps, **not the p95 across all requests in the hour**. Likewise, `max_over_time(recorded_gauge[1h])` only takes the maximum among **recorded samples**, potentially missing spikes between cycles.

To compute p95 over all requests in an hour, you need properly handled histogram buckets/counts or native histograms, followed by `histogram_quantile`; you cannot average precomputed p95 values.

### 6.5. Recording Rules Are Like Lossy Materialized Views

When creating a recorded metric, you "freeze" the view's design: expression, `[5m]` range, `by/without` labels, write timestamps, and aggregation level.

If `sum by(job)` dropped `route`/`instance`, a later query:

~~~promql
job:http_requests:rate5m{route="/checkout"}
~~~

cannot restore the dropped dimensions. Direct queries over raw data (if still within retention and having those labels) can still slice by route. That is why you should avoid overly coarse pre-recording when dashboards/alerts still need granular breakdowns.

## 7. Two Sampling Tiers and Historical Query Semantics

### 7.1. Query Timestamp and Rule Timestamp Are Not Identical

In Prometheus 3.x, `rate(counter[5m])` at T reads raw data in `(T−5m,T]`. A rule evaluates only at `T_rule`. When querying the recorded metric at `T_query`, Prometheus **does not re-read the raw counter**; it selects the latest recorded sample at or before `T_query` within lookback, if valid.

This produces distinct states:

- `T_query` matches `T_rule`: the two results can be close given the same raw snapshot and offset.
- `T_query` between two cycles: recorded query may hold the older value.
- `T_query` after a missed cycle: recorded sample may be noticeably older.
- `T_query` too far past the last sample or series stale: recorded metric is **absent**, not 0.
- `T_query` before the rule was created: recorded metric has no history yet, even though raw data exists.

### 7.2. `query_range` Step Does Not Create Extra Recorded Samples

If one hour has 60 recorded samples (one per minute), a Grafana `query_range` with `step=10s` evaluates roughly 361 steps. Many steps simply re-read **the same recorded sample** via lookback. Grafana gets more plotted points, yet Prometheus does not generate additional recorded snapshots.

Very small steps can also raise API cost without adding real information. For long-range charts, match `step` sensibly to the recorded rule's cadence.

### 7.3. `last_over_time` Can Mask Old Data

~~~promql
last_over_time(job:http_requests:rate5m[15m])
~~~

can return a recorded sample from 10 minutes ago. That is the last historical value in the window, **not proof that the rule is still running**.

Check the age of the sample selected by an instant selector:

~~~promql
time()
-
timestamp(job:http_requests:rate5m)
~~~

The value is in **seconds**. If `query_offset` is used, recorded timestamps are intentionally shifted into the past; compare sample age against **expected lag**, rather than demanding near-real-time age.

### 7.4. Staleness and Full-Cycle Evaluation Failures

When a rule evaluation succeeds yet stops returning a previously emitted element (e.g., input disappeared), the recorded series may be marked stale. Instant selectors will not carry the value before a stale marker forward indefinitely.

If **an entire evaluation cycle fails**, gap/staleness behavior can differ. Per Prometheus docs, when a rule exceeds `limit`, results are discarded and **no stale markers are written** for that cycle. Within lookback, dashboards may continue displaying the old recorded sample thinking it is current.

Therefore, do not only check `absent(recorded_metric)`. Monitor rule health, missed evaluations, sample age, and raw sources.

### 7.5. Late-Arriving Raw Data Does Not Retroactively Fix Recorded History

Example:

~~~text
12:05:00  rule evaluates at T=12:05, raw data present only up to 12:04:45
12:05:08  source sample timestamped 12:05:00 is ingested
12:06:00  rule runs next cycle
~~~

If a backend allows late sample ingestion, a historical direct query for T=12:05 run after 12:05:08 can read that sample. The recorded output written during the 12:05 cycle retains its earlier result and **is not automatically recomputed**.

Check both **evaluation timestamp** and **when data was ingested** whenever historical direct queries and recorded metrics disagree, especially in remote-write or collector pipelines with lag.

## 8. `query_offset`: Intentionally Trading Freshness for Data Completeness

Prometheus supports `query_offset` per rule group (or default via `global.rule_query_offset`), which **shifts the rule evaluation timestamp into the past**:

~~~yaml
groups:
  - name: checkout-delayed
    interval: 30s
    query_offset: 1m
    rules:
      - record: job:http_requests:rate5m_delayed
        expr: |
          sum by (job) (
            rate(http_requests_total[5m])
          )
~~~

If the scheduler runs the cycle at wall-clock **12:06:00**, a group with `query_offset: 1m` evaluates at **12:05:00**; `[5m]` reads `(12:00,12:05]`, and the recorded output carries the shifted evaluation timestamp.

### 8.1. When Should You Use It?

- Scrapes occasionally lag due to exporter/network.
- Prometheus receives data from collectors or remote write with ingestion lag.
- Rules use `smoothed` in supported versions, needing a sample **after the right boundary** for interpolation.
- Evaluation interval is very short relative to when raw samples actually settle.

Prometheus docs recommend using enough query offset with `smoothed` in rules to capture a trailing sample; for critical alerts, consider at least one scrape interval.

### 8.2. Trade-offs

| No offset | `query_offset: 1m` |
|---|---|
| Output closer to wall-clock time | Output shifted back one minute |
| May miss just-occurred samples | Gives extra ingestion window |
| Alerts/charts react earlier | Typically reacts later |
| Easier to compare direct at current T | Must compare direct at the **shifted T** |

Do not compare direct at 12:06 against a recorded sample **evaluated at 12:05** and conclude the rule is wrong. Use `timestamp(recorded_metric)` to find the recorded T, then run the direct query at that exact timestamp.

### 8.3. Offset Cannot Fix Broken Source Data

`query_offset` does not scrape missing samples, recover metrics dropped by relabeling, repair invalid counter resets, guarantee completeness if data lags indefinitely, or backfill history before rule deployment.

Also do not confuse group-wide `query_offset` with `metric offset 1m`, which shifts **a single selector** inside an expression. Base offset on measured ingestion lag and incident detection goals, rather than raising it blindly to mask pipeline failures.

## 9. Performance: Saving CPU on Read, Paying on Write

### 9.1. Illustrative Cost Model

Suppose a heavy expression scans thousands of series and is reused across 20 Grafana panels. Each panel refreshes every **30 seconds**, and each `query_range` has roughly **720 steps** to render 12 hours at 1-minute step.

Without assuming caching, direct root expression evaluations in **one minute** are roughly:

\[
20\times2\times720=28,800\ \text{evaluation points/minute}.
\]

Replaced by a recording rule running every 30 seconds, the heavy expression runs about **2 times/minute**. However, all 20 panels still query and plot the recorded samples. Recorded reads can still be numerous, yet each point is typically much lighter than scanning raw counters/ranges/aggregations.

These figures are a **scale-intuition model**, not a benchmark. Caching, remote queries, query planners, concurrency, TSDB layout, and post-aggregation series count alter actual costs.

### 9.2. When Recording Rules Usually Pay Off

- Many dashboards/alerts compute the same `sum(rate(...))` or histogram aggregation.
- Heavy queries across many series and long historical ranges.
- Standardized results shared by many teams with identical semantics.
- Recording rule drastically reduces output series, e.g., from hundreds of thousands of method/route/instance series down to a few hundred job/cluster groups.
- Lowering panel/alert latency justifies background compute cost.

### 9.3. When Precomputation Is Rarely Worth It

- Ad hoc queries used occasionally for debugging.
- Small raw selectors where direct queries are already fast.
- Users need to vary windows/labels freely.
- Rule runs all day while almost nobody views its output.
- Charts need higher resolution than the rule interval.
- Output has huge cardinality and dynamic labels.
- Backend already uses query caching/pre-aggregation that limits extra benefit from recording rules.

Do not enforce rules like "expressions over 10 lines must be recorded" or "every panel gets its own rule". Measure **read frequency**, query duration, samples touched, output series count, and storage overhead.

### 9.4. Qualitative Trade-off Model

\[
C_{\rm direct}\approx Q\times C_{\rm heavy}
\]

\[
C_{\rm recording}\approx E\times C_{\rm heavy}
+Q\times C_{\rm cheap\_read}+C_{\rm TSDB\_write/storage}.
\]

`Q` is the number of dashboard evaluations/reads, and `E` is the number of rule runs. When `Q` is high, `E` is much smaller, and `C_heavy` is large, recording tends to win. When `Q` is low, running `E` continuously can be wasteful.

This is a **decision model**, not an exact CPU forecasting formula.

### 9.5. Historical Queries and Remote Backend Costs

Direct queries over long historical spans can be expensive because they read raw samples. Recorded time series can be lighter once accumulated continuously; however:

- History prior to rule creation may be absent.
- Storage holds both raw and recorded metrics.
- Rules retaining many labels can still incur heavy series costs.
- With Thanos/Mimir/remote read, measure on the real backend rather than extrapolating from local Prometheus.

## 10. Cardinality and Storage: Not Every Rule Saves Resources

### 10.1. A Low-Series Rule vs. a High-Series Rule

Compare:

~~~promql
sum by (job) (
  rate(http_requests_total[5m])
)
~~~

and:

~~~promql
rate(http_requests_total[5m])
~~~

Suppose raw data has **100,000 series** across `instance, route, method, code`:

- The first rule may write only a few dozen series by job.
- The second rule can write nearly **100,000 recorded series**, adding a parallel sample stream with every source label.

Both "precompute", yet the second substantially expands index/TSDB footprint without shrinking series counts returned to dashboards.

### 10.2. Estimating Additional Samples Written

A rule producing `S` steady series running every `I` seconds for `D` days writes:

\[
N_{\rm samples}\approx S\times\frac{86400}{I}\times D.
\]

For example, `S=2,000`, `I=30s`, and `D=30`:

\[
N_{\rm samples}=2,000\times2,880\times30=172,800,000.
\]

This is a **sample count estimate**, not byte count. Compression, chunks, index, native histograms, series churn, and backend retention determine actual disk usage. With only 20 output series at the same interval and retention, sample volume drops 100-fold.

### 10.3. Added/Overwritten Labels Alter Time Series Identity

Rules can declare labels:

~~~yaml
groups:
  - name: checkout-rules
    labels:
      team: payments
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))
        labels:
          environment: prod
~~~

Group/rule labels are added or overwritten on the output; rule labels win if keys overlap with group labels. When `team` or `environment` changes, output series acquire a **new identity**, raising churn and impacting alerts/Grafana.

Never put request IDs, user IDs, full URLs containing IDs, trace IDs, or constantly changing deployment hashes into recorded labels unless truly necessary.

### 10.4. Naming Convention Documents the Calculation

Prometheus recommends:

~~~text
level:metric:operations
~~~

Examples:

~~~text
job:http_requests:rate5m
job:http_errors:rate5m
job:http_errors_per_requests:ratio_rate5m
~~~

- `level`: aggregation level and retained labels (`job`, `cluster`, `instance`, ...).
- `metric`: underlying quantity; omit `_total` once converted to a rate.
- `operations`: calculation and window such as `rate5m`, `ratio_rate5m`.

A good name **does not replace verifying actual labels**. A metric named `job:...` whose output still contains `instance`/`code` misleads consumers about aggregation level.

### 10.5. Recording Rules Do Not Set Separate Retention

Recording rules **do not delete raw data**. In standard Prometheus, both raw and recorded series obey the active TSDB retention policy. Retaining aggregates longer than raw metrics requires dedicated storage/downsampling/remote retention design. With federation, HA replicas, Thanos/Mimir, or remote write, verify **where rules run, where they write, and where queries execute** to assess true costs.

## 11. Slow Cycles, Failures, and Gaps in Recorded Data

### 11.1. Missed Iterations When Run Time Exceeds Interval

If a rule group has not finished before its next scheduled run, the new cycle may be **skipped**. Subsequent cycles keep being skipped until the running cycle finishes or times out.

Example `interval: 30s`:

~~~text
12:00:00  Evaluation A starts
12:00:30  A still running: scheduled cycle skipped
12:01:00  A still running: skipped again
12:01:10  A finishes
12:01:30  Next cycle can run
~~~

The timeline is illustrative; actual scheduler phase may differ. The key point is **no recorded sample exists for skipped timestamps**, as Prometheus does not retroactively run missed evaluations.

### 11.2. Rule Manager Self-Monitoring Metrics

Prometheus commonly exposes metrics such as:

~~~promql
prometheus_rule_group_iterations_missed_total
~~~

Counts group iterations skipped because the prior iteration ran too long. To check increases over 10 minutes:

~~~promql
increase(prometheus_rule_group_iterations_missed_total[10m]) > 0
~~~

Inspect last cycle duration:

~~~promql
prometheus_rule_group_last_duration_seconds
~~~

Inspect rule evaluation failures:

~~~promql
prometheus_rule_evaluation_failures_total
~~~

Labels on these metrics depend on server version. Query raw metrics to see `rule_group`, `file`, or the exact labels present before copying specific alert queries into production.

### 11.3. Comparing Duration Against Interval

If `interval=30s` and a group takes 29s, safety margin is already razor-thin; 35s will trigger misses. Illustrative condition:

~~~promql
prometheus_rule_group_last_duration_seconds > 25
~~~

The **25-second** threshold only fits groups expected to run every 30s, not a universal threshold across all groups. With multiple groups at different intervals, compare against each group's threshold. Investigating duration also requires looking at query latency, CPU, memory, storage, and remote backends.

### 11.4. `limit` Protects Resources Yet Can Cause Rule Failures

~~~yaml
groups:
  - name: checkout-limited
    interval: 30s
    limit: 1000
    rules:
      - record: instance_path:http_requests:rate5m
        expr: rate(http_requests_total[5m])
~~~

`limit` caps the series a recording rule creates (or alerts an alerting rule creates). When exceeded, rule results are **discarded** and evaluation reports an error; it does **not truncate to the first 1,000 series and save them**. Thus `limit` is a protective guardrail, not a substitute for cardinality design.

Identify which label grows unboundedly, fix aggregation/selectors, or scope intentionally. Never raise `limit` indefinitely when a rule carries unbounded labels.

### 11.5. No Data Has Multiple Causes

When a recorded metric is absent at T, at least four possibilities exist:

1. Raw counter lacks enough samples for `rate()`.
2. Rule expression validly returned an empty vector.
3. Rule group missed, failed, or was not loaded.
4. Metric name/labels changed, breaking the dashboard selector.

Each cause must be investigated separately. **Never zero-fill "No data"** if the recorded metric feeds critical alerts.

## 12. Splitting Rule Groups: Concurrency and Dependency Order

### 12.1. Within One Group, Order Matters

~~~yaml
groups:
  - name: checkout-dependent
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))

      - record: job:http_requests:rate5m:positive
        expr: job:http_requests:rate5m > 0
~~~

The second rule can read results just written by the first because rules in the same group evaluate **sequentially at the same timestamp**. Do not reorder rules arbitrarily when dependencies exist.

### 12.2. Between Two Groups, There Is No "Same-Cycle" Guarantee

~~~yaml
groups:
  - name: raw-aggregation
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))

  - name: derived-indicators
    interval: 30s
    rules:
      - record: job:http_requests:rate5m:positive
        expr: job:http_requests:rate5m > 0
~~~

The two groups can run independently or concurrently. The second group may read the recorded sample from the **previous cycle**; sharing `interval: 30s` does not guarantee the downstream group always sees values computed at the same T.

### 12.3. When Should You Split?

- Heavy **independent** rules needing separate execution.
- Groups needing different intervals or `query_offset`.
- Critical alerts needing isolation from very heavy dashboard aggregations.
- Histogram groups having distinct `limit` or load compared to simple rules.

For dependencies, draw a diagram:

~~~mermaid
flowchart LR
  A["Raw http_requests_total"] --> B["job:http_requests:rate5m"]
  A --> C["job:http_errors:rate5m"]
  B --> D["job:error_ratio"]
  C --> D
  D --> E["Alert: HighErrorRatio"]
~~~

Prefer keeping required dependencies **in the same group in proper order** whenever possible. If split, measure lag and check which timestamps downstream groups read.

## 13. Rule Changes, History, and Backfill

### 13.1. New Rules Have No History Before Deployment Date

You create `job:http_requests:rate5m` today. Raw `http_requests_total` may have 14 days stored, yet the recorded metric only has samples from when the group first evaluated successfully. Querying the recorded metric for last week may show **No data**, while a direct query on raw data still returns results.

Prometheus does not automatically travel backward in time to compute rule history.

### 13.2. Changing the Expression While Keeping the Name Mixes Historical Semantics

Before rollout:

~~~promql
sum by (job) (rate(http_requests_total[5m]))
~~~

After rollout:

~~~promql
sum by (job) (rate(http_requests_total[10m]))
~~~

If both still write under `job:http_requests:rate5m`, metric history mixes **5-minute** results pre-deploy with **10-minute** results post-deploy, while the name hides the change.

Manage **versions/contracts of recorded metrics**:

1. Rename when semantics change (e.g., `job:http_requests:rate10m`).
2. Run old/new rules in parallel during transition if helpful.
3. Update dashboards and alerts with testing.
4. Watch the storage cost of duplicate series.
5. Retire the old rule only after downstream consumers migrate.

### 13.3. Changing Labels Also Changes Identity

Switching `sum by(job)` to `sum by(job,cluster)` creates new series by label set. Panels may show an old series without `cluster` alongside new series with `cluster`, and alert routing can shift. This is a **data contract change**, not a cosmetic tweak.

### 13.4. Backfilling Is Possible, Yet Not Safe by Default

Prometheus provides `promtool tsdb create-blocks-from rules` to build historical TSDB blocks from rule files. It can help when recorded data is required prior to rule deployment.

Keep in mind:

- Backfill reads historical data and can consume heavy resources.
- Running over overlapping ranges risks overlapping blocks/duplicate data.
- Importing blocks into the storage directory and backend/version compatibility must be managed carefully.
- Alerting rules are not backfilled like recording rules via that tool.
- Prometheus docs explicitly note that during backfilling, **rules in the same group cannot directly depend on results written by earlier rules within the same backfill pass**. Dependent data passes must be staged appropriately.
- Have backups and a rollback plan before touching production TSDB.

Never run backfill in production merely because a recorded panel has an empty pre-deployment span. Explicitly weigh the **business value of historical data** against operational risk.

### 13.5. Raw and Recorded Retention Are Separate Decisions

Recording rules **do not delete raw data** or create a separate long-term retention policy automatically. In standard Prometheus, raw and recorded series follow shared storage retention. Keeping aggregates longer than raw data requires dedicated storage/remote retention/downsampling design.

Once raw data ages past retention, historical direct queries can no longer evaluate it. Recorded metrics survive only if the backend retains them accordingly; never treat this as automatic.

## 14. Comparing Direct and Recorded at the Exact Same Timestamp

### 14.1. Three Expressions to Run Side by Side

Pick a timestamp T where the recorded rule has already written a sample successfully.

**Direct query:**

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
~~~

**Recorded query:**

~~~promql
job:http_requests:rate5m{job="checkout-api"}
~~~

**Recorded sample age:**

~~~promql
time()
-
timestamp(job:http_requests:rate5m{job="checkout-api"})
~~~

If the two sides differ, do not immediately blame the formula. First verify **the actual timestamp of the recorded sample**, whether `query_offset` is set, and whether raw samples were ingested before the rule cycle.

### 14.2. HTTP API at a Fixed T

Assume Prometheus is at `127.0.0.1:9090`, and data exists at `2026-12-06T02:00:00Z`:

~~~bash
curl -G -fsS \
  --data-urlencode 'query=sum by(job)(rate(http_requests_total{job="checkout-api"}[5m]))' \
  --data-urlencode 'time=2026-12-06T02:00:00Z' \
  http://127.0.0.1:9090/api/v1/query
~~~

~~~bash
curl -G -fsS \
  --data-urlencode 'query=job:http_requests:rate5m{job="checkout-api"}' \
  --data-urlencode 'time=2026-12-06T02:00:00Z' \
  http://127.0.0.1:9090/api/v1/query
~~~

The UTC timestamp above is an **example**; there is no guarantee the learner's server holds data at that timestamp. Substitute your actual URL, job name, and timestamp.

Check `status`, `data.resultType`, `data.result`, labels/values, and `warnings`/`infos` if present in the JSON. A successful Query API call returning `result=[]` is **not** a value of 0.

### 14.3. Computing Difference When Both Sides Have Data

~~~promql
abs(
  sum by (job) (
    rate(http_requests_total{job="checkout-api"}[5m])
  )
  -
  on (job)
  job:http_requests:rate5m{job="checkout-api"}
)
~~~

The output is the absolute difference in **requests/second**. If either side is absent, the vector operation can return an empty vector, which **does not** mean zero difference. To find jobs present directly yet missing from recorded series:

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout-api"}[5m])
)
unless on (job)
job:http_requests:rate5m{job="checkout-api"}
~~~

This query is an **unmatched check**, not a replacement for rule-health monitoring.

### 14.4. Checklist to Reproduce Discrepancies

1. Are you querying the same **Prometheus/backend**? Grafana sometimes queries Thanos/Mimir instead of a local instance.
2. Same timestamp T? Compare `time=...`, not two panels opened at different times.
3. What timestamp does the recorded sample carry? Inspect `timestamp(recorded_metric)`.
4. Is `query_offset` set? Direct must be evaluated at the shifted timestamp.
5. When did raw data reach TSDB? Did any samples arrive after the rule cycle?
6. Were there skipped/failed group iterations?
7. Did rule name/expression/labels change mid-history?
8. Were there resets, staleness, a series with too few samples, or differing aggregation labels?
9. Did caching/downsampling/HA dedup/external labels alter queried data?
10. After ruling out the above, is the remaining delta within acceptable sampling/latency tolerance?

## 15. Testing and Verification Before Using a Recording Rule

### 15.1. Syntax Checking Is Not Enough

~~~bash
promtool check config prometheus.yml
promtool check rules checkout.rules.yml
~~~

These commands detect YAML/PromQL errors checkable statically, yet cannot guarantee real counters have enough samples, ratios match SLOs, rules never miss cycles, or labels stay bounded.

For rules feeding alerts, write **unit tests** with controlled input data, then test on staging and compare outputs against direct queries.

### 15.2. Small, Hand-Calculable Unit Test Example

Suppose `queue.rules.yml` contains:

~~~yaml
groups:
  - name: queue-summaries
    interval: 1m
    rules:
      - record: job:queue_depth:sum
        expr: sum by (job) (queue_depth)
~~~

Test file `queue.test.yml`:

~~~yaml
rule_files:
  - queue.rules.yml

evaluation_interval: 1m

tests:
  - name: two-replicas-summed
    interval: 1m
    input_series:
      - series: 'queue_depth{job="api",instance="a"}'
        values: '5 7 9 11'
      - series: 'queue_depth{job="api",instance="b"}'
        values: '1 2 3 4'

    promql_expr_test:
      - expr: 'job:queue_depth:sum{job="api"}'
        eval_time: 2m
        exp_samples:
          - labels: 'job:queue_depth:sum{job="api"}'
            value: 12
~~~

At `T=2m`, the raw gauges are 9 (a) and 3 (b), summing to 12. `promql_expr_test` verifies **the recorded metric output** at the test's evaluation timestamp.

Run in a test environment containing both files:

~~~bash
promtool test rules queue.test.yml
~~~

This is a **sample for learners to practice**, not a test executed in the repo or on a live server. In real projects, use `promtool` matching the target Prometheus version.

### 15.3. Test Cases You Should Include

| Case | Input | Expected |
|---|---|---|
| Two instances present | Raw gauges/counters on both | Aggregation by labels is exact |
| One counter resets | Counter drops to 0 on one instance | `rate` before `sum` handles reset properly |
| No error series | Total rate > 0, 5xx absent | Error ratio fallback follows metric contract |
| Zero requests | Total rate = 0 | Ratio does not become 0/0=0 |
| Raw metric lost | Empty/stale selector | Rule does not emit fake zeros |
| Label change | Add cluster or route | Output retains right labels / does not mis-merge |
| Wrong histogram type | Mixed float/histogram samples | Inspect warnings; do not treat missing as zero |
| Duplicate group/metric name | Two rules writing same name/labels | Caught and fixed before production |
| Slow rule | Eval exceeds interval | Monitor missed iterations/gaps |
| Changed `query_offset` | Delayed raw arrival | Compare at shifted timestamp, accept latency trade-off |

### 15.4. Inspecting Rule Health After Reload

Prometheus exposes the **Rules** page and HTTP API:

~~~text
GET /api/v1/rules
~~~

The API returns metadata on rule groups/rules, health status, evaluation timestamps, and durations per fields supported by that version. Exact fields can vary; inspect actual responses before writing automation.

From a host with access:

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/rules
~~~

Combine with PromQL:

~~~promql
increase(prometheus_rule_group_iterations_missed_total[10m])
~~~

~~~promql
increase(prometheus_rule_evaluation_failures_total[10m])
~~~

~~~promql
prometheus_rule_group_last_duration_seconds
~~~

And check the real recorded series:

~~~promql
job:http_requests:rate5m{job="checkout-api"}
~~~

A rule appearing in the list **does not** prove recorded samples exist if inputs are empty or evaluation has not run yet.

## 16. When to Precompute vs. Keep Direct Queries?

### 16.1. A Practical Decision Tree

~~~mermaid
flowchart TD
  A["Operational query needed"] --> B{"Repeated in many places<br/>with same expression?"}
  B -- "No" --> D["Direct on raw"]
  B -- "Yes" --> C{"Expensive or slow<br/>query?"}
  C -- "No" --> D
  C -- "Yes" --> E{"Can tolerate lag<br/>from rule schedule?"}
  E -- "No" --> F["Optimize direct/caching/backend"]
  E -- "Yes" --> G{"Few output series,<br/>stable labels?"}
  G -- "No" --> H["Reduce cardinality first"]
  G -- "Yes" --> I["Recording rule + monitoring<br/>keep raw for debugging"]
~~~

This is a **qualitative** decision flow, not an optimization algorithm for every backend. Large systems may combine recording rules, query caches, remote storage, and other pre-aggregation tiers.

### 16.2. Typical Cases

| Goal | Usually appropriate approach | Why |
|---|---|---|
| Developer exploring new metrics | Direct query | Quick selector/label changes |
| Incident debugging needing second-by-second detail | Direct on raw | Pick arbitrary T and windows |
| 30 dashboards querying total request rate | Recording rule | Compute once on schedule, reuse widely |
| Job-level error ratio SLI reused widely | Record numerator/denominator then divide | Preserves semantics when re-aggregating |
| Critical alert needing ultra-fast detection | Evaluate end-to-end; maybe direct | A recording layer can add lag |
| 90-day history while raw only keeps 15 days | Design remote retention/downsampling | A rule alone does not extend retention |
| Metric with many high-cardinality labels | Aggregate to needed labels before writing | Avoid creating huge derived series counts |
| Ad hoc query changing `[5m]` to `[1h]` | Direct or dedicated rules | Recorded rate5m is not equivalent to rate1h |

### 16.3. Document the Metric Contract for Recorded Results

A recorded metric should be documented:

~~~text
Name:        job:http_requests:rate5m
Source:      http_requests_total
Expression:  sum by(job)(rate(http_requests_total[5m]))
Unit:        requests/second
Labels:      job
Window:      5 minutes
Cadence:     every 30 seconds
Offset:      none
Owner:       Platform Observability (example)
~~~

`Owner` is an illustrative role, not a specific team name. Whenever changing window, interval, labels, `query_offset`, or engine version, document the change and test downstream consumers.

## 17. Troubleshooting Table

| Symptom | Possible cause | What to inspect |
|---|---|---|
| Direct has data, recorded has none | New rule, error, or empty output | `/api/v1/rules`, raw, recorded, health metrics |
| Direct at 12:04:30 differs from recorded | Recorded picked latest from prior cycle | `timestamp(recorded_metric)` |
| Recorded graph looks stepped | `step` smaller than rule interval | Pick sensible step, inspect cadence |
| Raw gauge spiked yet recorded missed it | Spike fell between rule cycles | Consider `max_over_time` if peaks matter |
| Gaps between recorded samples | Missed/failed evaluations | `prometheus_rule_group_iterations_missed_total`, duration |
| Alert using recorded reacts slowly | Rule interval, offset, group schedule, `for` | Calculate end-to-end detection latency |
| Recorded ratio contains NaN | Denominator 0 or broken contract | Guard denominator, check idle/missing |
| Averaged recorded ratios are wrong | Unweighted mean of ratios | Sum numerators/denominators separately then divide |
| `rate(recorded_rate[5m])` is wrong | Recorded rate is not a counter | Use raw counter or valid formula |
| History prior to rollout is empty | No automatic recorded backfill | Query raw or run controlled backfill |
| Changed `[5m]` to `[10m]` keeping same name | Mixed two metric contracts | Rename/version, roll out cleanly |
| Changed labels spiked series count | Altered time series identity/churn | Compare labels, cardinality |
| Rule errors when output grows | Group limit or query resource limit | Optimize aggregation, inspect errors |
| Downstream group lags by one cycle | Dependency split across two groups | Inspect evaluation order and dependencies |
| Direct and recorded differ at same T | Query offset or late sample ingestion | Compare actual recorded T and raw data present at rule time |
| Dashboard shows old values | Lookback or `last_over_time` | Sample age, staleness/health |
| Recorded metrics consume too much storage | Rule preserves too many labels | Compute series count and samples/day |
| Recorded p95 mismatches raw p95 | Averaging p95 != overall quantile | Record buckets/histograms properly |
| Remote backend differs from local | HA dedup, external labels, query version | Compare same source, timestamp, and labels |

### 17.1. On-Call Investigation Sequence

1. Check **raw metrics** and `up`.
2. Query the recorded metric and the selected sample's timestamp.
3. Inspect the Rules group, health status, last evaluation, and duration.
4. Check missed iterations and errors.
5. Run the direct query **at the exact `T_rule`**, accounting for `query_offset`.
6. Compare labels, units, and output series counts.
7. Check resets, sample age, scrape/relabeling, and ingestion lag.
8. If alerts depend on the recorded metric, evaluate no-data handling/routing.
9. Adjust interval/aggregation/offset based on root cause.
10. Re-verify **accuracy, freshness, and cost** after changes.

## 18. Practice Exercises with Answers

### Exercise A — Direct and Recorded Between Two Cycles

A gauge is scraped at 12:04:00=3, 12:04:30=80, 12:05:00=2. Rule `job:queue_depth:sum` computes `sum(queue_depth)` every minute at 12:04 and 12:05. What will queries at 12:04:30 see?

**Answer:** The direct query can see **80**; the recorded query typically sees **3** from the 12:04 rule sample. The rule did not evaluate at 12:04:30. Precomputed and direct measurements need not match at that timestamp.

### Exercise B — Does Increasing Grafana Step Improve Recorded Data?

A recording rule runs every minute, while Grafana runs `query_range` with a 5-second step. Does that add 12 recorded samples per minute?

**Answer:** No. The API creates more **evaluation timestamps**, usually reusing the same recorded sample via lookback. To raise recorded sample density, adjust the rule's `interval`; to observe raw fluctuations at arbitrary timestamps, use direct queries.

### Exercise C — 5-Minute Window and 1-Minute Rule Cadence

Rule:

~~~yaml
interval: 1m
rules:
  - record: job:http_requests:rate5m
    expr: sum by(job)(rate(http_requests_total[5m]))
~~~

On each run, over how long is Prometheus measuring the rate?

**Answer:** **5 minutes** before each rule timestamp, not 1 minute. `interval` is the result-writing cadence; `[5m]` is the raw sample window for computing `rate`.

### Exercise D — Effect of `query_offset`

The scheduler runs at 12:06:00, and the group has `query_offset: 1m`. Which window does `rate(counter[5m])` examine?

**Answer:** The shifted evaluation timestamp is **12:05:00**; in Prometheus 3.x the window is `(12:00,12:05]`. Compared with direct at 12:06, results may differ despite identical expressions.

### Exercise E — When Can a Spike Be Missed?

A gauge jumps from 2 to 90 and back to 2 within 20 seconds; scrape interval is 5 seconds, yet recording rule `sum(gauge)` runs every minute. Is the recorded metric guaranteed to store 90?

**Answer:** No. Even though raw data contains sample 90, the instant rule may not run during that 20-second spike. `max_over_time(gauge[5m])` in the rule can capture the scraped peak while the spike remains inside the window at rule execution time.

### Exercise F — Aggregating Ratios Across Replicas

Replica A has 5 errors/10 requests, replica B has 5 errors/990 requests. What is the service-wide error ratio? Can you average the two recorded ratios?

**Answer:** `(5+5)/(10+990)=1%`. Averaging the two individual ratios gives ≈25.25%, **wrong**. You must aggregate errors and total requests separately before dividing.

### Exercise G — Is a Recorded Rate a Counter or a Gauge?

A rule writes `sum(rate(requests_total[5m]))`. Is it valid to use `increase(recorded_rate[1h])` afterward to get request count?

**Answer:** No. The recorded output is requests/second, rising and falling, not a cumulative counter. Use raw `increase(requests_total[1h])` if retained, or conditional approximate integration if only the recorded rate remains.

### Exercise H — Write Cost

A rule produces 2,000 output series, running every 30 seconds for 30 days. Estimate how many samples are generated.

**Answer:** `2,000×(86,400/30)×30 = 172,800,000` samples. This is not bytes. TSDB compression and index determine disk space.

### Exercise I — Rule Outputs 1,500 Series, Limit 1,000

A rule group sets `limit: 1000`. Will the first 1,000 series be saved and the last 500 dropped?

**Answer:** **No.** When exceeding the limit, the rule's output is discarded and evaluation errors. Reduce cardinality or raise limits according to real capacity.

### Exercise J — Are Two Groups with the Same Interval Always Synchronized?

One group writes `job:http_requests:rate5m`, and another group immediately consumes it. Both have 30-second intervals. Is the downstream group guaranteed to read the newly written sample at the same T?

**Answer:** No. Groups can run independently/concurrently. For guaranteed single-cycle ordering, put dependent rules **in the same group in order**, or accept and test the lag.

### Exercise K — New Rule and 14-Day Dashboard

Raw counters have 14 days of history; a new recording rule was created at 10:00 today. Querying the recorded metric 7 days back returns No data. Why?

**Answer:** Rules do not retroactively compute history prior to deployment. If raw remains, query raw directly; if recorded history is required, consider a controlled backfill.

### Exercise L — Changing Window While Keeping Metric Name

Old rule recorded `rate5m`; new rule uses `rate(counter[10m])` while keeping `job:http_requests:rate5m`. What is the risk?

**Answer:** A single recorded time series mixes two semantics in its history; dashboards, SLOs, and alerts can become wrong. Rename/version the metric, dual-run when needed, and migrate consumers.

### Exercise M — Recorded Metric Disappears

A recorded rate disappears for 8 minutes. Can you conclude the job has zero traffic?

**Answer:** No. Inputs may be absent, the rule may be failing, iterations skipped, rule renamed, or query labels wrong. Check raw traffic, `up`, rule health, timestamps, and missed evaluations. Never turn No data into 0.

### Exercise N — Can Direct and Recorded Differ Even at the Same T?

A rule evaluates at 12:05 before the latest sample is ingested. Later a source sample timestamped 12:05 arrives in TSDB. A user runs a historical direct query at 12:05 and sees a different number from the 12:05 recorded sample. Can this happen?

**Answer:** Yes, in pipelines/backends permitting late samples. Recorded outputs are generally not recomputed when raw arrives after the rule cycle. `query_offset` lowers that risk at the cost of added lag.

### Exercise O — Choosing an Approach for Infrequent Queries

A query reads 20 series, completes in milliseconds, and is used once a month for investigation. Should you create a recording rule running every 15 seconds?

**Answer:** Usually **no**. The rule creates continuous background CPU/write cost for very few queries. Keeping a direct query is simpler and more flexible.

## 19. Checklist for Putting a Recording Rule into Production

- [ ] Identified the **operational question**, value of precomputing, and consumers reading the result.
- [ ] Evidence exists that the direct query is slow/expensive or reused frequently.
- [ ] Know whether the source metric is a **counter, gauge, classic/native histogram** and its distinguishing labels.
- [ ] `rate()` on counters is applied **before** `sum()`.
- [ ] For ratios, sum numerators/denominators separately before dividing; do not compute unweighted averages of ratios.
- [ ] Never apply `rate()/increase()` to a recorded rate as if it were a raw counter.
- [ ] Name `level:metric:operations` accurately reflects units, aggregation level, and window.
- [ ] Rule group `interval` is frequent enough for display/alert goals without overloading the server.
- [ ] Clearly distinguish `scrape_interval`, `evaluation_interval`, and `query_range step`.
- [ ] When `query_offset` is set, documented lag, recorded T, and SLO/alert impact.
- [ ] If using `smoothed`, verified trailing boundary samples and required offset.
- [ ] Dependent rules are ordered **in the same group in sequence** when same-cycle data is needed.
- [ ] No implicit reliance on execution order across independent groups.
- [ ] Output labels follow the contract; no labels required by dashboards/alerts are dropped.
- [ ] No unnecessary dynamic/high-cardinality labels included in output.
- [ ] Estimated new series/samples count, index cost, retention, and remote write.
- [ ] Group `limit` configured intentionally; team knows exceeding limit errors out evaluation.
- [ ] Tested no-data, counter resets, label changes, and ingestion lag.
- [ ] Validated with `promtool check config`, `promtool check rules`, and `promtool test rules` as appropriate.
- [ ] Monitoring in place for `prometheus_rule_group_iterations_missed_total` and duration/failures.
- [ ] Method exists to check **recorded sample age** and separate stale from 0.
- [ ] Compared direct and recorded at **the same evaluation timestamp** before rollout.
- [ ] Alerts consuming recorded data tested for end-to-end latency and no-data handling.
- [ ] Plan exists to rename/version when changing expressions, windows, or labels.
- [ ] Team understands new recording rules lack history prior to deployment.
- [ ] Backfilling and long-term retention executed only under backed-up/rollbackable procedures.
- [ ] Grafana dashboards can read recorded metrics for speed while keeping raw queries for incidents/debugging.

**Key takeaway:** Direct queries evaluate an expression **at timestamps T chosen by the caller** over retained raw samples. Recording rules evaluate that expression **at periodic `T_rule` ticks** and store the output as **a separate time series**. The trade-off is lower CPU/query latency on repeated reads in exchange for background evaluation cost, storage, lag, fixed resolution, and risk of missing recorded samples. Good design typically **pre-records common, stable metrics** while **preserving raw queries for verification and investigation**.

## References

1. [Prometheus — Defining recording rules: interval, limit, query_offset, reload, missed evaluations](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
2. [Prometheus — Best practices for recording rule names and aggregation](https://prometheus.io/docs/practices/rules/)
3. [Prometheus — Configuration: scrape_interval, evaluation_interval, rule_query_offset](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
4. [Prometheus — Querying basics: evaluation time, range selectors, lookback and staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
5. [Prometheus — Query functions: rate, increase, over_time and histogram functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
6. [Prometheus — Query operators: aggregation, vector matching, comparison](https://prometheus.io/docs/prometheus/latest/querying/operators/)
7. [Prometheus — HTTP API: instant/range queries and rules endpoint](https://prometheus.io/docs/prometheus/latest/querying/api/)
8. [Prometheus — Unit testing for rules with promtool](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
9. [Prometheus — TSDB storage and backfilling for recording rules](https://prometheus.io/docs/prometheus/latest/storage/)
10. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
11. [Prometheus — promtool command-line reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
12. [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/)

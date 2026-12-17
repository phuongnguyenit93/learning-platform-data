# Defining Source, Unit, and Interpretation Limits for Every Indicator in a Grafana Dashboard

## 1. Why Describe Each Indicator Before Designing Panels?

A dashboard can show smooth lines, bold numbers, and crisp color thresholds yet still steer viewers to the wrong conclusion. For example, **0.8** on a CPU panel might mean **0.8 CPU cores used**, **80% of one core**, or **0.8%** if expression and unit are unspecified. Likewise, a panel labeled "Error rate" might measure **HTTP 5xx requests / all requests**, **ERROR log lines per second**, or **ratio of errored traces among discovered traces**. These three measurements are not equivalent.

In the **Dashboard Design Thinking** section of module `OBSERVABILITY_VISUALIZATION_GRAFANA`, learners must specify three attributes for **each indicator** before picking Time series, Stat, Gauge, or Table:

1. **Source / provenance:** Who emits the data, through which pipeline, where is it stored, and which query produces this value?
2. **Unit:** Is the value a count, rate, ratio, duration, size, or quantile? Do the raw value and display unit match?
3. **Interpretation limits:** Which cohort does the value apply to, over what time window, via what aggregation, and what **cannot be concluded** from it?

These three attributes form the **indicator's semantic contract**: any operator opening the dashboard can trace back to the measurement, explain the calculation, and recognize when results lose validity.

> **Principle:** Panel title, query, unit, filter scope, and description must say the same thing. Missing even one component leaves a dashboard technically valid yet operationally misleading.

## 2. Identifying Source: Tracing from Measurement Agent to Panel

In Grafana, a **data source** is a backend connection configuration, not necessarily where data originates. Tracing an indicator's provenance requires looking beyond the panel's data source dropdown.

```mermaid
flowchart LR
    A[App / host / exporter<br/>emits telemetry]
    B[Agent / collector / scrape<br/>collects, filters, labels]
    C[(Backend<br/>Prometheus / Loki / Tempo)]
    D[Grafana data source<br/>endpoint, permissions, UID]
    E[Query<br/>filter, aggregate, window]
    F[Panel<br/>transformation, unit]
    G[Dashboard<br/>time range, variables]
    A --> B --> C
    C <--> D
    D --> E --> F --> G
```

For example, a "Checkout p95 latency" panel may originate from **HTTP server instrumentation** → metrics exporter/endpoint → Prometheus scrape → Prometheus data source `prom-prod` → PromQL `histogram_quantile(...)` → Time series in seconds. **The name `prom-prod` alone does not explain provenance**: the author also needs to know whether metrics measure server or client, cover all requests, which labels represent the service, and whether histogram buckets fit.

### Minimal Source-Trace Sheet

| Item | Verification question | Illustrative example |
|---|---|---|
| **Measured subject** | Which service, pod, host, ingress, or dependency is measured? | HTTP server of `checkout`, environment `prod` |
| **Emission point** | Which app, proxy, collector, or exporter produces the metric? | Server-side HTTP instrumentation |
| **Collection path** | Pull/scrape or push? Any filtering, renaming, relabeling, or sampling? | Prometheus scrape every 15 seconds |
| **Backend and data source** | Where is data stored, which UID/endpoint does Grafana point to? | Prometheus, data source `prom-prod` |
| **Actual names and labels** | Do metric/labels exist and stay consistent across instances? | `http_requests_total{service="checkout",environment="prod"}` |
| **Query and variables** | Which query computes the value and how do filter variables interpolate? | `sum(rate(...[$__rate_interval]))` |
| **Panel transformations** | Are there joins, reduces, math, or field filters post-query? | Reduce to last value for Stat display |
| **Freshness and coverage** | Timestamp of newest sample, scrape failures, missing data? | One pod stopped scraping, dropping traffic |

For critical metrics, store these answers in panel descriptions, operational docs, or the team's metric catalog. This is especially valuable when multiple dashboards share a query or when collectors, label names, and data sources change.

### Three Signal Sources Do Not Share One Denominator by Default

| Signal | Common source in Grafana | Recorded data | Baseline limits to ask about |
|---|---|---|---|
| **Metrics** | Prometheus or compatible backend | Time-series samples from counters, gauges, histograms | Complete scraping? Which layer measures requests? Do labels exclude any instances? |
| **Logs** | Loki | Log lines and stream labels | Any dropped, duplicated, or filtered logs? How many logs per request? |
| **Traces** | Tempo | Traces/spans for instrumented requests | Head/tail sampling, missing spans, or lost trace context? Do stored traces represent all requests? |

**Never substitute error log counts or error trace counts for HTTP request denominators without proving collection completeness and representativeness.** They help explain *why* metrics shifted, but do not by themselves establish system-wide request error ratios.

## 3. Identify Measurement Type Before Choosing Units

Raw metrics generally fall into these types; metric type dictates how queries and interpretations work.

| Data type | Raw value meaning | Suitable query / display | Common interpretation errors |
|---|---|---|---|
| **Counter** | Cumulative total, usually rises and may reset on process restart | `rate()` for per-second speed; `increase()` for window delta estimate | Treating cumulative count as current traffic; `rate(sum(counter))` mishandling resets |
| **Gauge** | Point-in-time measurement, can go up or down | Last, mean, max/min per goal | Applying `rate()` to every gauge; treating stale values as current |
| **Classic histogram** | Multiple `*_bucket` counters plus `_sum`, `_count` for distributions | `histogram_quantile()` on bucket rates; rate of `_sum/_count` for mean | Averaging p95s, merging incompatible histograms, or reading p95 as max latency |
| **Summary** | Count, sum, and possibly client-computed quantiles | Rate `_sum/_count` for mean; per-instance quantiles when appropriate | Averaging/aggregating per-instance quantiles and calling it service p95 |
| **Log event** | Timestamped log line/event with payload | LogQL filter, count, or log-line rate | Equating one `ERROR` line with one HTTP 5xx |
| **Trace/span** | Execution path of one request and per-span durations | Lookup by trace ID or TraceQL, view waterfall | Extrapolating one selected trace into system-wide quantiles/ratios |

Grafana can apply **transformations** such as Reduce, Join, and Organize fields, yet transformations cannot fix fundamental mismatches between counters, gauges, and histograms. If a metric definition is invalid at the backend, changing panel styles does not make the measurement accurate.

### Three Concepts Often Lumped Together as "Rate"

Suppose an application handled 30,000 requests in 5 minutes and 600 returned HTTP 5xx:

- **Error count:** 600 failed requests in 5 minutes, unit **requests**.
- **Average error rate (speed):** `600 / 300 = 2` failed requests/sec, unit **requests/s**.
- **Error ratio:** `600 / 30,000 = 0.02 = 2%`, a **dimensionless ratio** expressed as a percentage.

These three metrics mean different things. "Error rate" in a panel title is often ambiguous; write **HTTP 5xx ratio (%)** or **5xx requests/s** matching the formula. If request and error counts do not share **the exact same scope** and **time window**, dividing them produces nonsense even if Grafana draws a line cleanly.

## 4. Choosing Display Units: Keep Consistency from Query to Axis

Grafana lets you set a field unit at the panel layer. Units mostly **format** numbers, scales, and prefixes; they do not alter the backend measurement semantics. Some units auto-scale across magnitudes, so first understand what unit the query outputs.

| Query output | True unit | Suggested Grafana unit | Warning |
|---|---|---|---|
| `rate(http_requests_total[5m])` | requests/second | `req/s` or custom rate unit | Never label "requests" without time integration |
| `increase(http_requests_total[5m])` | requests in 5m window (estimated) | `requests` / count | `increase()` may be fractional due to window boundary extrapolation |
| `failed / total = 0.023` | 0–1 ratio | **Percent (0.0–1.0)** → 2.3% | Do not multiply by 100 when using this unit |
| `100 * failed / total = 2.3` | 0–100 percentage | **Percent (0–100)** → 2.3% | Picking the wrong percent unit scales values 100x up or down |
| Histogram duration `_seconds` | seconds | `seconds (s)` or convert query and pick milliseconds | Never convert units twice |
| `*_bytes` | bytes | `bytes (IEC)` or `bytes (SI)` per convention | 1 MiB = 1,048,576 B; 1 MB = 1,000,000 B |
| `rate(container_cpu_usage_seconds_total[5m])` | **CPU cores**, i.e., CPU-seconds/second | `cores` | 0.8 cores is not necessarily 80% CPU; requires explicit capacity/quota denominator |
| Queue depth, active requests | items at a point in time | `items`, `requests`, or `none` with clear name | Gauges do not represent total processed in the window |
| p95 latency | duration at 95th percentile | `seconds (s)` | p95 is neither max nor "95% of requests succeeded" |

**Unit mismatches break comparisons.** For example, `0.8 cores` is roughly 80% utilization of **one core** yet 20% of **four cores** when the denominator is four available cores; under container quotas, the denominator must match the workload's quota/limit and measurement basis. Applying `%` directly to core counts produces an ungrounded percentage.

For latency, an app may emit `duration_seconds` while logs print `ms`. A query returning `0.25` from a seconds metric equals **250 ms**; if Grafana's unit is seconds, it can format conveniently. If the query already multiplies by `1000` to output ms, set the panel unit to match. Note units in titles/descriptions whenever viewers compare multiple systems.

## 5. Interpretation Limits Begin with Denominator and Observation Scope

An indicator is meaningful only when we know **who is counted**, **who is excluded**, **the time window**, and **the aggregation method**.

### 5.1. Population and Filter Labels

Suppose an error-ratio panel uses:

```promql
sum(rate(http_requests_total{service="checkout",environment="prod",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout",environment="prod"}[5m]))
```

The measurement applies solely to **requests counted in `http_requests_total`** matching `service=checkout` and `environment=prod` over a 5-minute rate window. It **does not automatically cover** failures occurring before the instrumentation point (e.g., ingress errors), dropped requests prior to recording, or unscraped instances. If series lack `status`, numerator/denominator filtering also needs verification.

Changing `service` or `environment` on a panel or dashboard changes the **population**. When comparing pre/post deployment, ensure both periods cover the same subject set and measurement point, or explicitly note differences.

### 5.2. Time Windows and Sampling Steps

- `rate(counter[5m])` estimates the average per-second rate over a **5-minute sliding window**; each chart point is a new estimate.
- `increase(counter[1h])` estimates total growth over **one hour**; do not attach unit `req/s`.
- **Dashboard time range** (e.g., 6 hours) controls the displayed interval; it does not have to equal the **statistical window** (5 minutes) inside each query.
- **Query step/resolution**, scrape interval, and refresh interval affect smoothness, display latency, and query cost. They do not turn a 5-minute average into an instantaneous reading.

In Prometheus dashboards, `$__rate_interval` is usually the practical choice for `rate()` because it adapts to resolution and scrape interval; when documenting the indicator, note that this window **varies with configuration**. For strict cross-dashboard comparisons, lock a common window rule and document it.

### 5.3. Aggregation Can Change What an Indicator Means

| Aggregation | Valid when | Avoid |
|---|---|---|
| `sum(rate(request_counter[5m]))` | Summing traffic across instances in the same service slice | Summing both ingress and backend if each request is counted twice |
| `sum(error_rate) / sum(request_rate)` | Computing traffic-weighted error ratio across the full population | Taking `avg(error_ratio_per_pod)` when pods receive vastly different traffic |
| `histogram_quantile(0.95, sum by (le) (rate(bucket[5m])))` | Merging classic histograms **compatible** in units and bucket boundaries | Averaging per-pod/per-endpoint p95s and calling it service-wide p95 |
| `avg_over_time(gauge[1h])` | Seeking hourly average of an adequately sampled gauge | Calling it "current value" or ignoring missing-data gaps |

**False-averaging example:** pod A serves 1,000 requests at a 1% error ratio, while pod B serves 10 requests at a 50% error ratio. Simple average of the two ratios is **25.5%**. The true combined ratio from total errors and total requests is `(10 + 5) / (1000 + 10) ≈ 1.49%`. To design the panel right, decide whether you are reporting **average pod health** or **overall service request error ratio**.

### 5.4. Missing Data, Zeros, and Representativeness

**`No data` is not `0`.** Missing series can result from zero traffic, scrape failures, wrong label filters, retention limits, permissions, or ingestion interruptions. Queries dividing by zero traffic can return `NaN`, `No data`, or unhelpful results depending on expression handling. Never use `or vector(0)` or `clamp_min()` to mask all empty cases if doing so tricks viewers into seeing a healthy system.

Additionally, a "steady" latency line might reflect **only successful requests** if instrumentation skips failures; selected traces can suffer **sampling bias**; error log volume can drop because Loki pipelines dropped lines. These caveats belong in interpretation notes and source-verification steps.

## 6. Dashboard Design Example for the Checkout Service

Assume `checkout` emits server-side HTTP metrics to Prometheus, JSON logs to Loki, and traces to Tempo. Metric and label names below **are illustrative**: before applying, use **Grafana Explore** to check real names, telemetry formats, cardinality, and coverage across each source. Never assume every system ships these exact metrics/labels.

### 6.1. Panel Definition Table Before Building

| Planned panel | Data source / signal | Core query or formula | Unit / display | Valid conclusions | Cannot conclude alone |
|---|---|---|---|---|---|
| **Checkout throughput** | Prometheus, counter `http_requests_total` | Sum `rate(counter)` by `service`, `environment` | requests/s; Time series | **Instrumented** request rate in window | Total traffic outside measurement point |
| **Checkout 5xx ratio** | Prometheus, same counter | `sum(rate(5xx)) / sum(rate(all))` | percent 0–1; Time series | 5xx response share among counted requests | "End-to-end system availability" excluding upstream/ingress drops |
| **Checkout p95 duration** | Prometheus, classic histogram `http_request_duration_seconds_bucket` | `histogram_quantile(0.95, sum by(le)(rate(bucket)))` | seconds; Time series | 95th percentile of duration distribution in measured scope | Maximum latency or latency of excluded request paths |
| **Checkout queue depth** | Prometheus, hypothetical gauge `checkout_queue_depth` | `sum(gauge)` if shards do not overlap | items; Stat/Time series | Items waiting at measurement instants | Processing throughput or total completed requests |
| **Error log lines/s** | Loki, JSON logs | `sum(rate({selector} | json | level="error" [5m]))` | lines/s; Time series | Ingested rate of `error`-level **log lines** | HTTP 5xx request ratio |
| **Example trace** | Tempo, `checkout` spans | Search trace by service/time or trace ID | span/trace duration; Trace view/link | Path of **discovered traces** | System-wide p95 or error rate under sampling |

Every panel needs a specific title, brief on-call description, and Explore link for query verification. Grouping these panels on one dashboard aligns **time and service context** without forcing disparate measurements into one denominator.

### 6.2. Metric Queries and Unit Labeling

**Request rate** from counter (returns requests per second):

```promql
sum(
  rate(http_requests_total{service="checkout",environment="prod"}[$__rate_interval])
)
```

Set unit to **requests/s** and note scope `checkout`/`prod`. The curve carries statistical smoothing over `$__rate_interval`, rather than exact instantaneous counts in a sub-second slice.

**HTTP 5xx ratio** (returns 0–1 ratio):

```promql
sum(
  rate(http_requests_total{service="checkout",environment="prod",status=~"5.."}[$__rate_interval])
)
/
sum(
  rate(http_requests_total{service="checkout",environment="prod"}[$__rate_interval])
)
```

Set unit to **Percent (0.0–1.0)**. The query cannot reveal gateway errors, DNS failures, or client timeouts that never reached the server. Denominator must be positive and metrics consistently instrumented. Never call this "end-to-end request error ratio" without checking measurement boundaries.

**p95 latency** with classic histogram label `le` (output in **seconds**):

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout", environment="prod"
    }[$__rate_interval])
  )
)
```

The result is a **quantile estimate** shaped by buckets and distribution inside the window, not a single request's response time. To split by route, retain `route` in `sum by (le, route)` and plot each series rather than averaging per-route p95s. This formula applies to **classic histograms**; native histograms or summaries require queries suited to the actual data type.

### 6.3. Log and Trace Queries: Explanatory Signals, Not Traffic Substitutes

**Error log line rate** when JSON logs carry a `level` field and streams have `service`/`environment` labels:

```logql
sum(
  rate(
    {service="checkout",environment="prod"}
      | json
      | level="error" [5m]
  )
)
```

This is **log lines/s** in Loki, not error requests/s. One request can emit several error lines or none, and `ERROR` logs need not correspond directly to 5xx responses. The `json` parser and `level` filter work only if logs match that format; test in Explore and watch for parse errors.

**Trace lookup** in Tempo by service (illustrative TraceQL):

```traceql
{ resource.service.name = "checkout" }
```

Traces reveal which spans consume time, which calls error, and which dependencies participate. Yet you cannot count returned traces as a request denominator without accounting for sampling, retention, search limits, and instrumentation. If logs include `trace_id`, configure a Loki derived field linking to Tempo; if metrics carry exemplars and the stack supports them, link from metric points to specific traces.

### 6.4. Why Panels Can Show Mismatched Signals

Within the same 5 minutes, **5xx ratio** jumps to 2% while **Error log lines/s** stays flat. Possible reasons to inspect: the app does not log every HTTP error, the log pipeline filters lines, logs use `level="ERROR"` instead of `level="error"`, metrics and logs emit from different layers, or time windows and filter variables differ. Never declare one source broken solely because two curves have different shapes.

Similarly, one slow 8-second trace does not contradict a 300 ms histogram p95: that trace can sit in the upper tail or be preferentially sampled. To verify, align dashboard time ranges, check labels/filters per data source, and trace the specific request's trace ID.

## 7. Writing an "Indicator Passport" So Others Read Dashboards Correctly

Before promoting a panel to a production dashboard, record at least these fields in governance docs or the panel description.

| Field | What to record | Example for `Checkout 5xx ratio` |
|---|---|---|
| **Title & operational question** | Unambiguous name and monitoring purpose | "What is the HTTP 5xx ratio on the checkout server?" |
| **Owner / measurement point** | Responsible team, instrumentation location | Checkout team; HTTP server |
| **Source and pipeline** | Backend, data source UID, ingest/scrape path | Prometheus `prom-prod`; server metrics scrape |
| **Formula** | Reproducible expression; numerator, denominator | `sum(rate(5xx)) / sum(rate(all))` with identical selector |
| **Scope** | Service, environment, region, route, request types | `service=checkout`, `environment=prod`, all counted statuses |
| **Units and conventions** | Raw value scale, unit, any conversions | 0–1 ratio; Grafana formats as `%` |
| **Timing** | Query window, time range, freshness, refresh | `$__rate_interval` window; 1-hour dashboard |
| **Assumptions and gaps** | Sampling, labels, excluded requests, no data | Excludes 5xx before HTTP server; missed scrapes skew ratio |
| **Thresholds and actions** | Grounded threshold, runbook link | Check against SLO; inspect logs and traces in same window |

Concise panel titles support fast scanning, while the **description** records definitions and limits. When managing dashboards via provisioning, keep descriptions, units, and queries in version-controlled configs so UI and docs never drift apart. Folder, dashboard, and data source permissions should allow operators to view numbers and open Explore without inadvertently granting excessive privileges.

## 8. Workflow for Verifying an Indicator in Grafana

```mermaid
flowchart TD
    A[Read panel title and formula] --> B{Know source and measurement point?}
    B -- No --> C[Locate owner / exporter / collector / data source]
    C --> B
    B -- Yes --> D[Run raw query in Explore]
    D --> E{Metric, labels, time range right?}
    E -- No --> F[Fix selector / pipeline / time window]
    F --> D
    E -- Yes --> G[Check math and units]
    G --> H[Check scope, coverage, sampling]
    H --> I[Reconcile panel with query, note limits]
```

Hands-on steps:

1. **Open the panel editor and queries.** Record data source, query, all `$service`/`$environment` variables, and transformations. Check field unit/thresholds, secondary axes, and any panel relative time override.
2. **Run queries in Explore.** Test a simple query to confirm metrics/streams exist; build back up piece by piece instead of trusting the final chart blindly. For ratios, run **numerator and denominator separately**.
3. **Check origin and ingestion.** Match labels and measurement points against instrumentation; check scrape/ingest health when series disappear. For Loki, distinguish stream labels from JSON fields; for Tempo, check sampling and trace IDs.
4. **Sanity-check by hand.** Pick a small window, compute value and unit manually, and compare against a known panel or raw series where feasible. Confirm `rate()` runs before `sum()`, and verify 0–1 to %, seconds to ms, and bytes to MiB conversions.
5. **Document interpretation limits.** Specify included/excluded request types, instances, regions, and intervals; avoid turning `No data` into 0 without justification.
6. **Check descriptions and interactive behavior.** Test single/multi-value variables and time-range changes; evaluate data freshness and error states so stale data is not mistaken for live status.
7. **Verify links and permissions.** Jump from an anomaly to Explore/logs/traces where configured; confirm links preserve timestamps and identifiers without leaking secrets in URLs or dashboard JSON.

### Quick Diagnostic Table

| Dashboard symptom | Hypothesis to verify | Priority action |
|---|---|---|
| CPU displays 350% | `rate(cpu_seconds_total)` returns **3.5 cores**, `%` unit applied without capacity denominator | Find CPU limit/quota and conversion formula before using `%` |
| p95 "improves" when traffic plunges | Too few samples or population shift | Check requests/s, histogram counts, labels, and window |
| Error rate shows 200% | Wrong unit or mismatched numerator/denominator population; possible double-counting | Inspect raw query, check `* 100` and Percent format |
| `No data` from one pod | Pod unscraped, bad filter, vanished service, or unemitted metric | Check series and scrape status; do not default to 0 |
| Error logs spike while 5xx is 0 | Error logs emitted for retries, background jobs, or handled errors | Read logs, match service/time and emission layer; do not infer SLO errors |
| One trace very slow while p95 is low | Outlier sits outside 95%; sampling bias | Inspect trace individually and check histogram for same window; do not average p95 |

## 9. Practice Exercise: Approving a Dashboard Before Release

**Scenario:** a dashboard for `checkout` has five panels: `Requests`, `Error rate`, `Latency`, `CPU`, `Error logs`. The author set unit `%` on Error rate and CPU; the Error rate query divides ERROR log count by request count; the Latency query takes `avg` of per-pod p95s. During an on-call shift, the system throws many errors yet the Error rate panel stays near 0.

**Tasks:**

1. Rewrite **title, data source, query/formula, unit, population, window, and interpretation limits** for `Error rate`, `Latency`, and `CPU`.
2. Give **two independent reasons** why "ERROR log count / request count" fails to measure HTTP 5xx rate reliably.
3. Fix the latency formula if data is a **classic histogram** across multiple pods. Explain why `avg(p95_pod)` is wrong.
4. Given `rate(container_cpu_usage_seconds_total[5m]) = 1.2`, state the output unit and what additional fact is needed to display percentage of CPU limit.
5. If the 5xx panel shows `No data` after selecting another environment, outline the verification sequence and explain why 0% error rate cannot yet be claimed.

**Self-check hints:** Error rate must come from failed request counters and total request counters at the **same measurement point** and scope, using `%` aligned to ratio scale; p95 latency must aggregate buckets properly **before** computing quantiles; CPU from CPU-seconds/second outputs **cores**; a `No data` panel requires checking source, labels, time range, and pipeline. In all cases, missing information must be added or documented before using the dashboard for decisions.

## 10. Key Takeaways for Real Dashboards

An indicator is trustworthy only when viewers can answer **where it is measured, how it is calculated, what unit it uses, which requests/instances it covers, over what window, and what data may be missing**. In Grafana, verification runs from instrumentation/collectors through Prometheus, Loki, or Tempo to queries, transformations, panels, and dashboards. **Accurate units** enable fair comparison, **matched denominators and scope** ensure valid math, and **explicit interpretation limits** prevent overclaiming from charts. Together they form the foundation for dashboards usable in incident analysis, SLO tracking, metrics–logs–traces correlation, and provisioning-managed operations.

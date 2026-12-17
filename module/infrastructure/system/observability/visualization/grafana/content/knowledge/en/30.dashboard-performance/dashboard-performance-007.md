# Verifying the Effectiveness of Recording Rules and Aggregated Data

## 1. Why Must an Optimized Dashboard Be Verified?

Within the **Dashboard Performance** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners use Grafana to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Application dashboards often feature multiple panels for request rate, error ratio, CPU, p95/p99, and `service`/`environment` variables. As series counts grow, a PromQL query may read, process, and aggregate huge numbers of samples on every dashboard open or refresh.

A common optimization uses **Prometheus recording rules** to evaluate PromQL expressions periodically and store results as new metrics. Dashboards then query pre-aggregated series instead of recomputing heavy expressions on every query. However, seeing chart lines render faster is **not enough** to conclude optimization succeeded:

- Rules may produce **wrong** numbers by dropping labels needed to separate groups.
- Rules may precompute **per-pod p95** and then sum/average them wrongly, distorting latency distributions.
- Rules can increase stored time series counts and evaluation overhead on Prometheus/rulers.
- A dashboard might appear faster on one query merely due to caching, altered time range, or fewer returned points.
- Slow, failing, stale, or delayed rule evaluations can cause dashboards to display outdated data without viewers noticing.
- A Grafana dashboard containing Loki/Tempo queries may remain slow even after metric panels are optimized.

**Goal of this lesson:** design a controlled before–after experiment; prove that **queries run faster while semantics stay accurate**, and document operational costs shifted from dashboard query time to rule evaluation time.

After this lesson, learners can:

1. Explain recording rules, evaluation intervals, output series, and the role of aggregated data.
2. Choose which calculations to record and which label sets to retain; avoid storing wrongly divided or wrongly aggregated values.
3. Author rules for request rate, 5xx rate, and classic-histogram bucket rates.
4. Update dashboard PromQL from on-demand expressions to recorded series under the proper datasource UID.
5. Measure query wall time, backend execution time where available, series/sample counts, and rendering latency.
6. Cross-check raw and recorded outputs with identical service, environment, time range, query step, and calculation window.
7. Analyze staleness, missing series, rule failures, cardinality, retention, and storage cost.
8. Report PASS/FAIL grounded in **accuracy**, **performance**, **freshness**, and **cost**.

> **Key Message:** Recording rules do not eliminate the underlying query; they shift computation from every dashboard open to every ruler evaluation. Effectiveness must be measured on both sides.

## 2. How Do Recording Rules Work?

### 2.1. Path Without Recording Rules

A panel may query directly:

~~~promql
sum by (environment, service) (
  rate(http_requests_total[5m])
)
~~~

When many users open dashboards, change variables, or dashboards auto-refresh, Prometheus must evaluate the expression repeatedly per time range, query step, and matching series count. Actual workload depends on series count, samples inside range vectors, time range, step, aggregation type, memory, indexes, caches, and the query engine.

### 2.2. Path With Recording Rules

The ruler evaluates the expression periodically, e.g., every 30 seconds, and writes results as metric `service:http_requests:rate5m`. The panel simply queries:

~~~promql
service:http_requests:rate5m
~~~

With a rule such as:

~~~yaml
groups:
  - name: dashboard-service-rollups
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (environment, service) (
            rate(http_requests_total[5m])
          )
~~~

This is **a rule group snippet**, not a complete Prometheus server configuration. Colon-separated metric names follow recording rule conventions; the `rate5m` suffix describes the source window, yet the name **does not guarantee** the query actually uses 5 minutes if someone edits the expression without renaming the metric.

### 2.3. Flow Diagram

~~~mermaid
flowchart LR
  A[Application metrics] --> B[Prometheus scrape/ingest]
  B --> C[Raw time series]
  C --> D[Rule group: evaluate every 30s]
  D --> E[Recorded time series in TSDB]
  C --> F[Grafana: raw PromQL during benchmark]
  E --> G[Grafana: optimized PromQL]
  F --> H[Compare values and latency]
  G --> H
~~~

In standalone Prometheus, rules evaluate and write into that same Prometheus TSDB. In Mimir/Thanos/Cortex or standalone remote-write/ruler architectures, evaluation, storage, and querying paths may differ. Never assume **a rule defined in Prometheus A** automatically becomes visible if Grafana's datasource points to Prometheus B or a different tenant.

### 2.4. Evaluation Interval and Query Step Differ

- **Scrape interval:** how often Prometheus pulls samples from targets, e.g., 15 seconds.
- **Rule evaluation interval:** how often the ruler evaluates rules, e.g., 30 seconds.
- **Query step:** spacing between points on a Time series chosen by Grafana/backend, e.g., 15s, 30s, 1m...
- **Rate window:** lookback span inside `rate(...[5m])`; independent of the three intervals above.
- **Dashboard refresh interval:** how often the browser requests fresh queries.

If a rule evaluates every 30 seconds while the dashboard queries at a 5-second step, the count of distinct new values does not rise: queries simply look up the same recorded sample across multiple evaluation timestamps within lookback rules. Do not expect 5-second granularity on a recorded line when the rule generates samples once every 30 seconds.

### 2.5. Recording Rules Are Not Arbitrary Materialized Views

Recording rules generate time series shaped as PromQL vector outputs. They do not retain full request logs, act as trace sampling policies, replace Grafana transformations, export data to Loki/Tempo, or change application instrumentation.

Every metric name + label set pair creates a series; if a rule keeps high-cardinality labels, recorded series can still be huge and fail to deliver expected benefits.

## 3. Why Can a Dashboard Be Slow?

### 3.1. Common Cost Sources

| Component | Example Heavy Workload | Improvable via Recording Rules? |
| --- | --- | --- |
| PromQL range vector | `rate(metric[5m])` over huge series sets | Yes, if pre-aggregated at the right scope |
| Repeated expressions | Ten panels repeating identical rate + sum | Yes, share recorded metric |
| Histogram bucket aggregation | `sum by (le,service)(rate(bucket[5m]))` | Yes, record bucket rates then compute quantile on demand |
| Long range / small step | 30 days at 15s step across many series | Can help, though output points stay high |
| High-cardinality labels | `pod`, `instance`, `path`, `user_id` | Only if aggregation drops unneeded dimensions |
| Grafana transformations | Joining/merging large frames in browser | Not directly; review panel design |
| Grafana variables | Queries fetching thousands of options | Not necessarily; may need variable query optimization |
| Loki LogQL | Scanning many log streams, heavy parsers | Prometheus recording rules do not solve this |
| Tempo TraceQL | Searching traces across many blocks | Prometheus recording rules do not solve this |
| Backend/network/browser | Datasource timeouts, proxy, JS rendering | Helps only when raw queries are the real cause |

Identify the actual bottleneck before implementing. A dashboard with 20 Prometheus panels and 5 Loki panels will not speed up overall if Loki accounts for most loading time.

### 3.2. Series Count vs. Returned Point Count

Two important yet distinct quantities:

- **Input series/sample scan:** data read/processed by the backend during query execution.
- **Output series/datapoints:** data Grafana receives and renders.

For instance, a raw query reads 10,000 pod-level series, while `sum by (service)` returns 50 series. A recording rule returning those 50 recorded series cuts repeated calculation work. Still, displaying 30 days at a 5s step produces large output point counts, requiring separate tuning of `Max data points`/`Min interval`.

### 3.3. Cardinality: Aggregating the Wrong Dimensions Is Costly

A hypothetical metric has these dimensions:

| Label | Value Count |
| --- | ---: |
| service | 50 |
| route | 10 |
| method | 5 |
| region | 3 |
| pod | 20 |

Theoretical combinations reach `50 × 10 × 5 × 3 × 20 = 150,000` series if all combinations exist. If the dashboard needs only `service` and `region`, recording `sum by (service, region)` caps output groups at `50 × 3 = 150` (in a simplified theoretical scenario). That does **not** promise a 1,000× TSDB storage drop, because raw series usually stay retained alongside the cost of writing new recorded series.

Never keep `request_id`, `user_id`, unnormalized paths, or trace IDs as labels on recorded metrics. Such values explode cardinality and inflate memory, storage, and query cost.

### 3.4. Losing Analytical Dimensions Is Also a Bug

If `sum by (service)` drops `environment` or `version`, dashboards cannot split production/staging or canary/stable from that recorded metric. A fast chart mixing all environments **fails requirements**. Design label keys from drilldown, tenant, and security needs before choosing aggregations.

## 4. Correctness of Aggregated Data

### 4.1. Rate First, Aggregate Second

Counters can reset when processes restart. PromQL `rate()` handles counter resets per series; hence the standard pattern is:

~~~promql
sum by (environment, service) (
  rate(http_requests_total[5m])
)
~~~

Do not replace it with `rate(sum(http_requests_total)[5m])` based on naive algebraic intuition. Beyond syntax/subquery nuances, summing raw counters before per-series reset handling introduces errors. In this lesson, **rate per counter first, then sum** stays invariant across raw and recorded queries.

### 4.2. Error Ratios Require Identical Populations

Suppose over 5 minutes:

| Data | Count | Average per second |
| --- | ---: | ---: |
| HTTP requests | 600 | 2.0 |
| HTTP 5xx | 30 | 0.1 |
| Non-5xx HTTP | 570 | 1.9 |

Error ratio:

\[
\frac{30}{600}=\frac{0.1}{2.0}=0.05=5\%.
\]

Keep two recorded metrics sharing identical labels `environment,service`:

- `service:http_requests:rate5m` for denominator.
- `service:http_requests_5xx:rate5m` for numerator.

Divide both metrics in Grafana to obtain raw ratio `0.05`; format as **Percent (0.0–1.0)** to display `5%`. Choosing `Percent (0–100)` for raw `0.05` wrongly renders `0.05%`.

### 4.3. Do Not Sum or Average Percentiles

For classic histogram `http_request_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by (environment, service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

The proper rule enabling flexible p95/p99 queries records **aggregated bucket rates**, preserving `le`:

~~~promql
sum by (environment, service, le) (
  rate(http_request_duration_seconds_bucket[5m])
)
~~~

The dashboard then computes:

~~~promql
histogram_quantile(
  0.95,
  service:http_request_duration_seconds_bucket:rate5m
)
~~~

The same recorded bucket rate also serves `histogram_quantile(0.99, ...)`, avoiding redundant percentile rules.

**Statistically invalid:** averaging per-pod p95 values, or `avg by(service)(pod_p95)`, **does not** equal the p95 across all service requests. Quantiles do not aggregate linearly by averaging. Nor should bucket rates be summed unless series share identical histogram schemas, units/labels, and metric populations.

### 4.4. Be Careful with Native Histograms

Native histograms are supported by Prometheus depending on version/configuration and differ from classic `_bucket{le="..."}` series. Queries and rules written for classic histograms do not apply verbatim to native histograms. Identify histogram types before optimizing; consult documentation for your exact Prometheus/ruler backend version.

### 4.5. Missing Data Does Not Equal Zero

When a service has no traffic, recorded series may vanish if raw series do not exist or queries emit no output. Dividing numerator by denominator can also return No Data/NaN on zero denominators or missing series. Never blindly convert all missing values into `0%` error, because causes include down scrape targets, failing rule evaluations, or datasources pointing to the wrong tenant.

Panels must show No data/Query errors cleanly alongside health telemetry for `up`, failed rules, and recorded sample age.

## 5. Designing Recording Rules for Application Dashboards

### 5.1. Separating Rule Groups and Configuring Prometheus Server

Example Prometheus config referencing a rule file:

~~~yaml
# Excerpt from lab prometheus.yml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/application-dashboard.yml
~~~

And `/etc/prometheus/rules/application-dashboard.yml`:

~~~yaml
groups:
  - name: app-dashboard-rollups
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (environment, service) (
            rate(http_requests_total[5m])
          )

      - record: service:http_requests_5xx:rate5m
        expr: |
          sum by (environment, service) (
            rate(http_requests_total{code=~"5.."}[5m])
          )

      - record: service:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (environment, service, le) (
            rate(http_request_duration_seconds_bucket[5m])
          )
~~~

This is an example configuration, applicable only if your system **actually emits** those metrics and labels. If your environment uses `status_code` instead of `code`, or `http_server_request_duration_seconds_bucket` instead of the example name, align both the rule expressions **and** dashboards consistently. Do not hardcode `environment="production"` into output if the source spans multiple environments; the rule above preserves existing `environment` labels.

### 5.2. Designing Auditable Metric Names

Example naming convention:

| Recorded Metric | Meaning | Unit |
| --- | --- | --- |
| `service:http_requests:rate5m` | Request attempts/second over a 5-minute window | req/s |
| `service:http_requests_5xx:rate5m` | HTTP 5xx attempts/second | errors/s |
| `service:http_request_duration_seconds_bucket:rate5m` | Rate of cumulative histogram buckets by `le` | observations/s |
| Query-time ratio | `5xx_rate / all_request_rate` | ratio 0–1 |
| Query-time quantile | `histogram_quantile(0.95, bucket_rate)` | seconds |

Recorded metric names **do not** automatically set Grafana units; configure Unit in field options. Including aggregation level and rate window in names avoids mixing up series of identical meaning across differing windows, e.g., `rate1m` vs. `rate5m`.

### 5.3. When Should `route` or `version` Be Preserved?

If an on-call dashboard compares canary vs. stable or diagnoses a single route, `sum by (environment,service)` drops `version` and `route`. Two options exist:

1. Retain needed investigative labels, e.g., `sum by (environment,service,version,route)`, then aggregate recorded rates further at query time.
2. Create rules at distinct aggregation levels, such as `service:http_requests:rate5m` and `service_route:http_requests:rate5m`, with clear naming, owners, and cardinality caps.

Do not keep every label “just in case.” Each extra dimension adds recorded series; base choices on actual panels, incident workflows, projected series count, and retention.

### 5.4. Rule Levels and Metric Population Conditions

For an error ratio by `environment,service`, numerator 5xx and denominator all-requests must match selectors. If the denominator metric includes both gRPC and HTTP requests while numerator counts only HTTP 5xx, populations mismatch and division yields wrong values. Every rule must document input series, preserved/dropped labels, window, and unit.

When running multiple clusters/tenants on one Prometheus, `environment` alone may not isolate data. Prior to aggregating, retain `cluster`/`tenant` per usage and authorization boundaries; never let aggregation merge two tenants into a dashboard presented as single-tenant data.

### 5.5. Syntax Validation and Rule Reloading

In a lab environment with `promtool` matching your Prometheus version, **reference commands to run after creating rule files**:

~~~bash
promtool check rules /etc/prometheus/rules/application-dashboard.yml
promtool check config /etc/prometheus/prometheus.yml
~~~

`promtool check rules` validates structure/syntax, **not** whether input metrics exist or units match. Upon deployment, reload rule configs via Prometheus-supported mechanisms (authorized reload endpoint or appropriate signal) or controlled restart; never assume disk edits took effect automatically.

Verify the rule group under Prometheus **Status / Rules** or `/api/v1/rules` per version, checking state/health, last evaluation, and last error if displayed. Then query the new metric directly, e.g., `service:http_requests:rate5m`, in Prometheus Explore/Grafana Explore.

### 5.6. Rule Unit Tests with Known Fixtures

Prometheus provides `promtool test rules` using YAML test cases declaring input series and expected outputs. For new rules, add tests covering:

- Steady counter growth across multiple pods.
- Counter resets in one pod.
- No 5xx traffic, zero traffic, and missing inputs.
- Grouping across service/environment/region.
- Monotonic histogram buckets and post-aggregation p95/p99.
- Exact output labels after `sum by`.

Unit tests verify logic against fixtures; **runtime validation** is still required before production rollout. This lesson guides verification rather than claiming `promtool` was already executed on a live system.

## 6. Verifying Recording Rule Data Exists and Is Fresh

### 6.1. Conditions for Recorded Series to Appear

After loading the rule:

1. Input series must exist in the target Prometheus/ruler tenant.
2. The expression must yield a non-empty output vector.
3. The rule must complete at least one successful evaluation.
4. Output must be written as time series visible to the queried datasource.
5. Output labels must match dashboard query selectors.

If the expression returns an empty vector, the rule may **emit no series** for that service. If the expression errors, the rule may retain prior samples briefly or become stale depending on backend semantics. Distinguish “no traffic” from “no output due to rule error.”

### 6.2. Inspecting Timestamps and Sample Age

In Grafana Explore, query:

~~~promql
service:http_requests:rate5m{environment="staging", service="checkout"}
~~~

On PromQL backends supporting the function, you can inspect:

~~~promql
time()
-
timestamp(
  service:http_requests:rate5m{
    environment="staging",
    service="checkout"
  }
)
~~~

This gives **sample age** in seconds at query evaluation time. When rules run periodically, this age typically hovers near the lag since the latest evaluation plus ingest/query latency. It does not directly measure network latency or timely application scraping.

Verify sample timestamps instead of trusting a Stat panel showing “Last not null.” If a rule stops producing samples, Grafana may continue displaying an old value via reducers/transforms, misleading viewers into thinking the system is stable.

### 6.3. Rate Windows and Evaluation Cadence

Example:

- Scrape interval: 15s.
- Rule interval: 30s.
- Rate range: 5m.
- Dashboard query step: 30s.
- Dashboard refresh: 60s.

A rule point at `10:05:30` reflects `rate(...[5m])` evaluated at that exact moment. If a raw dashboard query evaluates at `10:05:45`, it looks at a source window shifted 15 seconds forward. The two series can differ slightly even when logic matches. To verify accuracy cleanly, compare at the **exact evaluation timestamp** of the recorded sample.

### 6.4. Are Rule and Datasource on the Same Backend?

A Grafana dashboard pointing to Prometheus datasource A while rules run inside Mimir tenant B can return No Data even when both connections succeed. Check:

- Grafana datasource UID and URL.
- Prometheus/ruler instance or tenant hosting the rule.
- Remote write/remote read paths if used.
- Metric names, labels, and timestamps of recorded samples.
- Permissions for the tenant/namespace.

In clusters with multiple Prometheus replicas, never assume every replica loaded identical rules; mismatched state makes dashboards hard to reproduce.

## 7. Updating Dashboards from Raw Queries to Recorded Metrics

### 7.1. Keep a Raw Panel as Control

Before editing production panels, make a **test dashboard copy** or control panel retaining the raw query. Record datasource UID, selectors, variables, time range, step, Min interval, Max data points, and field units.

Example raw request-rate query:

~~~promql
sum by (environment, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[5m]
  )
)
~~~

Corresponding recorded query:

~~~promql
service:http_requests:rate5m{
  environment=~"${environment:regex}",
  service=~"${service:regex}"
}
~~~

Variables in both queries must resolve identically. When multi-value/All is enabled, confirm `:regex` formatting interpolates properly per Grafana Prometheus datasource rules.

### 7.2. Raw vs. Recorded Error Ratio

Raw:

~~~promql
sum by (environment, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}",
      code=~"5.."
    }[5m]
  )
)
/
sum by (environment, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[5m]
  )
)
~~~

Recorded:

~~~promql
service:http_requests_5xx:rate5m{
  environment=~"${environment:regex}",
  service=~"${service:regex}"
}
/
service:http_requests:rate5m{
  environment=~"${environment:regex}",
  service=~"${service:regex}"
}
~~~

Both return a **0–1 ratio** (given complete numerator/denominator). Use Grafana Unit **Percent (0.0–1.0)** so raw `0.05` shows `5%`. If the raw panel multiplied by `* 100` while recorded does not, align both units and thresholds before comparing; never judge purely by matching curve shapes instead of raw values.

### 7.3. Raw vs. Recorded p95 Latency

Raw classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (environment, service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment=~"${environment:regex}",
        service=~"${service:regex}"
      }[5m]
    )
  )
)
~~~

Recorded buckets:

~~~promql
histogram_quantile(
  0.95,
  service:http_request_duration_seconds_bucket:rate5m{
    environment=~"${environment:regex}",
    service=~"${service:regex}"
  }
)
~~~

For this dashboard, recorded bucket rates are already aggregated by `environment,service,le`. Do not apply `sum by (le,service)` again if you want to retain `environment` without merging services. To aggregate to a higher level, verify whether combining bucket rates stays valid under histogram schema/units and analytical goals.

### 7.4. Why Verify Rule Version After Edits?

If you change a rule's input window from 5m to 1m while keeping the name `...:rate5m`, dashboards show sharper spikes and viewers may mistake it for an application change. Store rule files and dashboard JSON/YAML in Git, review releases together, tag versions/commits, and keep test results for rollback.

### 7.5. Do Not Swap Panels Immediately Just Because One Run Was Faster

Before promoting the official dashboard:

- Check output label sets, units, and No Data behavior.
- Cross-check raw/recorded across baseline, fluctuations, peaks, and no-traffic windows.
- Check fresh sample cadence and rule evaluation health.
- Compare latency at identical time range and step.
- Verify storage and rule-evaluation headroom.
- Check whether other dashboards/alerts still rely on old metrics or raw queries.

Rules fit frequently viewed dashboards well, yet not every ad hoc query needs a recording rule.

## 8. Controlled Performance Benchmarking Methodology

### 8.1. State Hypothesis and Scope Before Measuring

A clear test plan:

> “On the checkout/staging dashboard with 6 Prometheus panels over a 6-hour range at 30s step, replacing heavy raw expressions with recorded metrics will cut median query wall time by at least 50%, without altering labels/units/values beyond defined tolerances, and without pushing rule evaluation past operational limits.”

This is a **self-chosen test target**, not a mandatory Grafana or Prometheus standard.

### 8.2. Variables That Must Stay Fixed

| Variable | How to Control |
| --- | --- |
| Grafana datasource | Same UID, endpoint, tenant, and credentials |
| Metric population | Same service/environment/version/cluster |
| Time range | Absolute start/end, e.g., fixed 6 hours |
| Query step | Same `Min interval`, `Max data points`, or step from Query Inspector |
| Query range | Both use 5m window; never compare 1m against 5m |
| Panel type | Same Time series or query-only to avoid render noise |
| Refresh/concurrency | Same rate; avoid viewer spikes during one trial |
| Backend load | Record CPU, queues, concurrent queries, and compaction during tests |
| Caching | Repeat under documented cold/warm strategy; never mix modes |
| Rule evaluation | Rule running steadily with data; do not count warm-up as optimization |

If raw and recorded run on differently sized backends, differences reflect hardware rather than recording rules. Document any environmental differences.

### 8.3. A/B Procedure in Grafana

1. Duplicate the dashboard into a **benchmark** copy so users are unaffected.
2. Build equivalent panels A and B matching visualization, labels, time range, and units.
3. Panel A runs raw PromQL; Panel B runs the recorded metric.
4. Disable unneeded transformations or keep them identical across both.
5. Open **Query Inspector** on each panel to capture final query, datasource, step, query result, and observed timing.
6. Repeat multiple times, e.g., 20 trials in the same scope; alternate A/B order to minimize caching and load bias.
7. Record backend execution time/query statistics if exposed by backend/version; never assume Grafana response time equals PromQL execution time.
8. Compare median (p50), p95, min/max, and query error/timeout counts; never cherry-pick the single fastest run.
9. Measure dashboard-level load separately, as parallel panels, variable queries, and frontend work interact.
10. If differences are unclear, test 1h/6h/24h ranges and higher-cardinality selectors.

### 8.4. What Does Query Inspector Measure?

Grafana Query Inspector lets you inspect requests, responses, final queries, returned data, and network/query timings depending on version/plugin. A layer's “Duration” may include proxy, network, response serialization, and backend execution; **never assume it equals Prometheus CPU time**.

To quantify backend work, use Prometheus query logs/metrics, query statistics/APIs if supported, server profiling, or query-path tracing. Record **field name, unit, and measurement source** in reports; never sum measurements from different layers as if they were identical.

### 8.5. Hypothetical Benchmark Results Table

The following is **hypothetical data**, not an actual measurement run:

| Metric (20 runs, 6h range) | Raw query A | Recorded query B |
| --- | ---: | ---: |
| Median client-observed query time | 900 ms | 180 ms |
| p95 client-observed query time | 1,400 ms | 280 ms |
| Errors/timeouts | 0 | 0 |
| Output series | 40 | 40 |
| Query step | 30s | 30s |
| Time range | 6h | 6h |
| Data differences within tolerance | Pending check | Verify per series |
| Rule group evaluation health | N/A | Pending check |

Under identical scope and measurement, median drops from 900 ms to 180 ms—a **5× speedup** or **80% reduction**. Yet you still cannot mark PASS if recorded data drops labels, goes stale, or overloads rule evaluation. A proper benchmark reports both correctness and cost.

## 9. Evaluating Whether Speedup Justifies the Cost

### 9.1. Distinguish Three Types of Time

- **Query latency:** time to execute/receive a dashboard query result.
- **Rule evaluation duration:** time the engine spends periodically computing the expression, competing with other query workloads.
- **Data freshness lag:** delay across event, scrape, rule evaluation, and visible panel point.

You can improve query latency while hurting freshness or overloading a rule group. Never optimize one KPI by breaking another.

### 9.2. Estimating Additional Sample Storage

Suppose a group emits **60 recorded series** with a **30-second** evaluation interval. Each series receives about `24 × 60 × 2 = 2,880` samples/day if output stays present. Total:

\[
60\times2{,}880=172{,}800\text{ samples/day}.
\]

This counts **added ingested samples**, not exact steady-state bytes. Actual storage depends on encoding, compaction, labels/index, retention, replication, remote-write, and object storage. Switching the group from 30s to 15s with unchanged series count roughly doubles daily sample cost.

### 9.3. When Recorded Series Help Many Readers

If a heavy raw expression is opened/refreshed frequently by 100 users, computing every 30s cuts redundant query work. Conversely, an ad hoc panel opened a few times weekly rarely justifies continuous rule evaluation. Balance:

\[
\text{Saved query benefit}
\quad \text{vs.}\quad
\text{evaluation + storage + operational cost}.
\]

Never convert everything to milliseconds and claim infrastructure savings without checking CPU/memory/IO, sample ingestion, and total query load.

### 9.4. Four-Dimensional Quality Criteria

| Evaluation Axis | PASS Question |
| --- | --- |
| Correctness | Do raw and recorded share identical population, labels, units, and values within tolerance? |
| Performance | Did query p50/p95 and dashboard load time meet targets? |
| Freshness/reliability | Do rules evaluate steadily without staleness/failures or hiding missing data? |
| Resource cost | Are evaluation duration, series count, sample ingest, and RAM/CPU/retention within budget? |

Report “recording rules effective” only when all four dimensions hold. If faster yet wrong or missing labels, the verdict is **FAIL**.

## 10. Monitoring Recording Rules as an Operational Component

### 10.1. Why Monitor Rules?

Recording rules shift cost from dashboard queries to rule evaluators. If a group evaluates slower than its interval, errors out, overloads, or stops emitting output, optimized dashboards can **display incomplete or frozen data**. Monitor the pipeline producing recorded metrics directly.

Key signals:

| Signal | Meaning | Action When Abnormal |
| --- | --- | --- |
| Rule group last evaluation duration | How long one group evaluation took | Compare against evaluation interval and CPU usage |
| Rule evaluations failed | Failed evaluation count | Inspect query errors, backend timeouts, syntax, OOM |
| Last successful evaluation timestamp | Is the rule evaluating on schedule? | Check scheduler, process, configuration |
| Recorded series timestamp | Is the dashboard getting fresh samples? | Check datasource/tenant, rule output, raw input |
| Backend samples/series/ingest rate | Is the rule adding storage pressure? | Inspect cardinality, retention, remote write |
| Query CPU/memory/queue | Is the rule saturating query engines? | Reassess interval, expression complexity, capacity |
| Error/no-data in Grafana | Do users see missing-data warnings? | Check reducers, stale values, and rule health panels |

Some Prometheus versions expose internal metrics like `prometheus_rule_group_last_duration_seconds` or `prometheus_rule_evaluation_failures_total`. **Do not assume every distribution or Mimir/Thanos ruler uses identical metric names or labels**; before building a rule-health dashboard, inspect `/metrics`, the Rules page, and docs for your running version. Where group duration metrics exist, compare against the group's `30s` interval using label selectors matching real metrics.

### 10.2. Evaluation Duration Approaching Interval

For example, a group with a 30s interval averages 28s evaluation duration and occasionally exceeds 30s. Headroom is gone, risking missed evaluations, delayed samples, and resource contention. Never simply bump `evaluation_interval` to 5 minutes and declare victory, because that degrades freshness and rapid incident visibility.

Consider:

- Trimming input series via tighter selectors and labels.
- Simplifying expressions or splitting groups by workload/clear rule dependencies.
- Scaling query/ruler capacity appropriately.
- Separating dashboard rules from critical alerting rules if supported by backend.
- Adjusting evaluation interval only alongside freshness requirements and benchmarks.

### 10.3. Evaluating Errors and Missing Rules

If a recorded query returns empty:

1. Check if raw source metrics still exist.
2. Check if the rule group is loaded without health errors.
3. Run the raw expression directly in Prometheus Explore when source data exists.
4. Inspect missing labels causing selector mismatches.
5. Verify tenant/datasource UID and backend source.
6. Check sample timestamps for stale outputs.
7. Check scrape gaps, process restarts, and series staleness.

**Never** blindly append `or vector(0)` or `fill(null,0)` to cover up rule failures. Real zero traffic and missing telemetry must stay distinguishable.

### 10.4. Rules Run Even When Nobody Views the Dashboard

Rules evaluate on schedule regardless of active viewers. For rarely opened dashboards, fixed periodic evaluation can cost more than on-demand raw queries. Reuse pays off when dashboards are queried frequently and multiple panels share the same aggregate.

Evaluate total rule groups/rules across the deployment, not just your new group. One individually “fast” rule can still push scheduler load over capacity when hundreds of groups evaluate together.

## 11. Verifying Accuracy Against a Known Synthetic Fixture

### 11.1. Three-Pod Fixture for Checkout Service

Assume three `checkout` pods in `staging` emit 600 HTTP requests over 5 minutes, 200 requests per pod. No scrape gaps or counter resets occur in the fixture; all samples align on evaluation boundaries.

| Pod | Requests/5m | HTTP 5xx/5m | Req/s | 5xx/s |
| --- | ---: | ---: | ---: | ---: |
| checkout-a | 200 | 2 | 0.6667 | 0.0067 |
| checkout-b | 200 | 8 | 0.6667 | 0.0267 |
| checkout-c | 200 | 20 | 0.6667 | 0.0667 |
| **Total** | **600** | **30** | **2.0000** | **0.1000** |

**Known** expected results for the service:

\[
\text{request rate}=\frac{600}{300}=2\ \text{requests/s}
\]

\[
\text{5xx rate}=\frac{30}{300}=0.1\ \text{errors/s}
\]

\[
\text{error ratio}=\frac{30}{600}=0.05=5\%.
\]

A proper rule must emit **one** series for `environment="staging",service="checkout"` with request rate ~2.0, and one 5xx series ~0.1. A raw dashboard ratio of `0.05` must format as `5%`.

### 11.2. Histogram Fixture for the Same Population

Suppose each completed request records duration in **seconds** into a histogram. Cumulative counts summed across the three pods:

| Bucket `le` | Aggregated observations in 5m |
| --- | ---: |
| 0.1 | 180 |
| 0.3 | 450 |
| 0.5 | 540 |
| 1.0 | 588 |
| 2.0 | 600 |
| +Inf | 600 |

Total observations equal 600; buckets must be non-decreasing as `le` grows.

**p95:** rank `0.95 × 600 = 570` lies in the 0.5 to 1.0 second bucket (cumulative 540 → 588).

\[
p95 \approx 0.5 +
\frac{570-540}{588-540}\times(1.0-0.5)
=0.8125\ \text{seconds}.
\]

**p99:** rank `0.99 × 600 = 594` lies in the 1.0 to 2.0 second bucket (588 → 600).

\[
p99 \approx 1.0+
\frac{594-588}{600-588}\times(2.0-1.0)
=1.5\ \text{seconds}.
\]

When bucket rates aggregate properly (each bucket's cumulative count divided by the same 300 seconds in the fixture), `histogram_quantile(0.95, ...)` and `histogram_quantile(0.99, ...)` yield ~0.8125s and 1.5s. **Never** compute p95/p99 per pod and take their average.

### 11.3. Why Compare at the Exact Rule Evaluation Timestamp?

A raw PromQL `rate(...[5m])` at `10:05:30` can differ from a recorded metric evaluated at `10:05:00` if request rates shift during those 30 seconds. That is a **time alignment** difference, not automatically a rule bug.

Verification steps:

1. Look up a sample timestamp `t` of the recorded metric.
2. Query the raw expression at that exact evaluation timestamp `t` on the same datasource/tenant.
3. Query the recorded metric at `t`, confirming the value comes from the sample evaluated at `t`.
4. Compare label sets and raw values, not rounded UI numbers.
5. Repeat across steady state, spike, and recovery periods.
6. If caching/resampling/lookback applies, note whether values came from nearest sample or exact instant.

Deviations at unaligned points must be understood before widening tolerances excessively.

### 11.4. Checking for Missing or Extra Labels

Expected output example:

~~~text
service:http_requests:rate5m{
  environment="staging",
  service="checkout"
} 2.0
~~~

If output still contains `pod`, the rule failed to aggregate out pod-level dimensions; dashboard queries will pull three series, inflating cost and cluttering legends. If output loses `environment`, the rule merged environments and broke staging isolation. Both cases can plot plausible-looking lines yet **fail design requirements**.

### 11.5. Checking Zero Traffic and Missing Series

A test with only successful traffic may emit `http_requests_total{code="200"}` while having **no** `code="500"` series if the exporter has never observed 5xx. The numerator rule `sum(rate(...{code=~"5.."}[5m]))` returns an empty vector, causing error ratio to show No Data instead of `0%`.

If `0%` must appear when errors are genuinely zero while denominator traffic exists, design explicit zero-series initialization or safe vector matching in instrumentation/PromQL **without hiding scrape/rule failures**. Serious dashboards distinguish three states: 0 errors with traffic, 0 traffic, and missing telemetry.

## 12. Multi-Level Aggregations and Time Ranges

### 12.1. Pick Aggregation Level per Question

| Need | Labels to Keep | Considerations |
| --- | --- | --- |
| Overall service health | environment, service | Few series; no route/version drilldown |
| Canary vs. stable | environment, service, version | May raise cardinality as versions churn |
| Failing routes | environment, service, route | Routes must be normalized, no free IDs |
| Regional outage | environment, service, region | Avoid burying local region errors in global totals |
| Tenant isolation | tenant + permitted labels | Never aggregate across tenants unintentionally |
| Histogram latency | environment, service, le (+ needed dimensions) | Mandatory `le` for classic histograms |

Service-level rollups work great for overviews without replacing raw metrics when debugging a specific pod. Dashboards can use **recorded metrics for overviews** and raw queries strictly for drilldown/Explore.

### 12.2. Fixed Rate Windows vs. Zoom Needs

Rule `service:http_requests:rate5m` always reflects a 5-minute window regardless of whether the user zooms to 30 seconds or 30 days. Meanwhile, a raw panel using `$__rate_interval` dynamically adapts its rate window to query resolution/scrape interval.

For fair comparison, benchmark raw queries using **fixed `[5m]`**. Then consider:

- A `rate1m` rule for spotting brief spikes if load and freshness targets allow.
- A `rate5m` rule for general operations dashboards.
- A `rate30m` rule or downsampled backend for long ranges if needed.
- Raw data when inspecting fine detail smoothed out by recorded metrics.

Never swap a raw `$__rate_interval` panel to recorded `rate5m` and claim both must match across every zoom level. That alters **window semantics**, which viewers must understand.

### 12.3. Recording Rules vs. Downsampling and Remote Storage Rollups

- **Recording rule:** evaluates a PromQL expression on schedule and writes new series.
- **Downsampling:** reduces time-resolution points via backend storage mechanisms, usually for long historical queries.
- **Grafana Min interval/Max data points:** tunes query resolution and plotted data volume.
- **Dashboard transformations:** post-query processing inside Grafana.
- **Loki/Tempo query acceleration:** mechanisms for logs/traces; cannot be substituted with Prometheus recording rules.

A stack may use both recording rules and downsampling, yet must clearly label whether displayed data is raw, recorded, or downsampled. Resolution matters heavily when reading SLOs, p95/p99, and brief incidents.

### 12.4. Retention and History Prior to Rule Creation

If you add a recording rule today, **most systems do not automatically backfill recorded series for last month's raw data**. A 30-day recorded query will have an empty prefix even while raw metrics remain in retention. Achieving full history requires a backend-supported, cost-controlled backfill workflow, or falling back to raw queries while documenting the gap.

Never “backfill” by arbitrarily altering timestamps or copying samples outside controlled workflows; that risks duplicate series, corrupted states, or TSDB policy violations.

### 12.5. Queries Using Recorded Metrics Beyond Retention

A Grafana datasource may query long-term storage, while recorded series live only in short local Prometheus retention if not remote-written. Switching the dashboard to 90 days leaves gaps beyond recorded retention. Verify remote-write data flows and retention policies for recorded series before relying on them for historical dashboards.

## 13. Prometheus Recording Rules Do Not Optimize Every Signal

### 13.1. When a Dashboard Combines Prometheus, Loki, and Tempo

A single dashboard often mixes:

- Prometheus: request rate, error ratio, latency quantiles, saturation.
- Loki: error logs, log rate, text search, structured fields.
- Tempo: trace search, waterfalls, trace links, service graphs.
- Grafana transformations: joining metrics/labels with frames or reshaping multi-target results.

Prometheus recording rules cut **PromQL** cost. They do not speed up LogQL log scans, accelerate TraceQL searches, or shorten trace waterfall rendering.

### 13.2. Check Bottlenecks per Datasource

In Query Inspector, inspect every panel target and datasource UID. When most latency comes from Loki or Tempo:

- For Loki: optimize stream labels, time range, filters/parsers, and log volumes using Loki techniques.
- For Tempo: narrow TraceQL time/selectors, use direct trace ID lookups when known, and check limits/indexes/ingest/retention in the backend.
- For Grafana transformations: cut high-cardinality frames and avoid large frontend joins.

Never add Prometheus rules hoping to fix a dashboard where Prometheus already responds fast.

### 13.3. Correlation Must Also Remain Intact

After switching PromQL to recorded metrics:

- Exemplar links may not carry over automatically as on raw metrics depending on recording/ingestion setup. **Never assume** recorded series preserve exemplars or trace IDs.
- Data links to logs/traces must still pass exact datasource UID, service, environment, and labels.
- If a rule drops `version` or `region`, context-filtered trace drilldown loses precision.
- A metric showing “5% errors” without exemplars can still pivot to Loki logs/Tempo via trace ID or request ID if instrumented.

Include **link/correlation behavior** in acceptance criteria, not just numbers and speed.

## 14. Controlled Rule Rollout and Rollback Plan

### 14.1. Risk-Reducing Rollout Sequence

1. **Define owner/SLI:** verify metric semantics, label scope, retention, and current queries.
2. **Design rule:** choose naming, labels, group interval, rate window, and expected cardinality.
3. **Static checks:** validate YAML/PromQL with matching tools; review against secret/tenant leakage.
4. **Staging:** load rules, wait for output, and monitor rule evaluation health.
5. **Correctness test:** compare raw/recorded at sample timestamps across baseline, spikes, and no-data.
6. **Performance test:** A/B benchmark plus dashboard-level load measurement.
7. **Resource test:** confirm rule evaluation, series/sample ingest, and storage/CPU fit budget.
8. **Canary dashboard rollout:** point a subset of users/panels to recorded metrics first.
9. **Production promotion:** ship dashboards/recording rules in coordinated commits or ordered releases.
10. **Post-deploy verification:** verify rule version and panel queries, freshness, no-data, and query p95.
11. **Rollback:** keep raw queries or feature switches ready; never delete a rule while dashboards still depend on it.

### 14.2. Avoid Confusing Dependency Chains

If rule `A` consumes rule `B`'s output, values depend on evaluation order and sample timing; separate rule groups run on independent schedules. Avoid unnecessary deep rule dependency chains. Where used, document ordering, evaluation intervals, freshness budgets, and test on your exact backend/version.

Error-ratio recording rules can sometimes derive from two base recorded rates, yet chaining dependent rules requires care to avoid stale samples or missing numerators. On typical dashboards, dividing two recorded rates directly at query time is fast and easy to follow.

### 14.3. Rolling Back Dashboards Differs from Rolling Back Rules

If a recorded query produces wrong results, switch the panel back to verified raw PromQL first, then fix and re-test the rule. Deleting a recorded metric or stopping a rule while dashboards still reference it turns panels into No Data. Reverting rule YAML does not delete historical recorded samples or restore expired raw metrics.

Document before–after configs/versions, approvers, cutover timestamps, and benchmark results so ineffective changes are not repeated.

## 15. Lab Exercise A — Verifying Rules Against a Known Fixture

### 15.1. Context

Staging runs three `checkout` pods emitting counter and classic histogram metrics; test window is 5 minutes, totaling 600 HTTP requests and 30 5xx responses. Dashboards use a Prometheus datasource whose backend/ruler reads both raw and recorded series.

Expected numbers independent of Grafana:

| Metric | Expected |
| --- | ---: |
| Total requests in 300s | 600 |
| Total 5xx in 300s | 30 |
| Request rate | 2.0000 req/s |
| 5xx rate | 0.1000 errors/s |
| Raw error ratio | 0.0500 |
| Formatted error ratio | 5.00% |
| Classic histogram p95 | 0.8125s |
| Classic histogram p99 | 1.5000s |
| Output label keys | environment, service |
| Histogram output label keys | environment, service, le |

Expected numbers apply strictly to the **fixture** described in Section 11, not mandatory production targets. If input data lacks or mismatches 600 observations, fix the input/test dataset first rather than tweaking panels to match the table.

### 15.2. Tasks

1. Create the rule group in staging from Section 5 using the fixture's exact metric names/labels.
2. Validate YAML/PromQL and confirm the rule group is loaded.
3. Query `service:http_requests:rate5m{environment="staging",service="checkout"}`.
4. Query `service:http_requests_5xx:rate5m{environment="staging",service="checkout"}`.
5. Build two panels comparing raw/recorded error ratio with Unit Percent (0.0–1.0).
6. Build two panels comparing raw/recorded p95 from the classic histogram.
7. Compare queries at the exact rule evaluation timestamp to minimize window-shift skew.
8. Verify output label sets omit `pod` and `route` if design retains only `environment`/`service`.
9. Verify series freshness and zero rule evaluation errors.
10. Write a PASS/FAIL report stating tolerances and actual sample counts.

### 15.3. Direct PromQL Cross-Check

On time-aligned data from the same backend, test absolute difference:

~~~promql
abs(
  service:http_requests:rate5m{
    environment="staging",
    service="checkout"
  }
  -
  sum by (environment, service) (
    rate(
      http_requests_total{
        environment="staging",
        service="checkout"
      }[5m]
    )
  )
)
~~~

When evaluated at timestamps **not aligned** with rule runs, differences appear because recorded queries use the latest stored sample; never assume non-zero difference automatically means a bug. For exact verification, record the rule evaluation timestamp and compare both values at that exact timestamp using instant queries if appropriate.

### 15.4. Suggested Answers

- Recorded request rate ~ **2 req/s**.
- Recorded 5xx rate ~ **0.1 errors/s**.
- Ratio ~ **0.05**, displayed as **5%** with Unit Percent (0.0–1.0).
- Bucket rates retain `le`, yielding p95 ~ **0.8125s** and p99 ~ **1.5s**.
- If three `pod` series remain, aggregation failed its goal.
- If `environment` vanished, the recorded metric is unsafe for multi-environment dashboards.
- If outputs show 0 or No Data, check raw counters and rule health rather than marking PASS.

**Pass Criterion:** Values match within tolerance, label scope is right, samples are fresh, and rule evaluation has no errors. Explicitly state that precomputation alone does not prove speedup without benchmarking.

## 16. Lab Exercise B — Benchmarking Raw vs. Recorded Dashboards

### 16.1. Hypothetical Query Latency Dataset

Two panels alternate on the same datasource, same 6-hour range, 30s step, 40 output series, and identical visualization. After warm-up, 10 runs each are timed:

| Run | Raw (ms) | Recorded (ms) |
| --- | ---: | ---: |
| 1 | 820 | 140 |
| 2 | 870 | 150 |
| 3 | 900 | 160 |
| 4 | 920 | 170 |
| 5 | 950 | 180 |
| 6 | 980 | 190 |
| 7 | 1,010 | 200 |
| 8 | 1,040 | 220 |
| 9 | 1,100 | 240 |
| 10 | 1,200 | 300 |

These are **hypothetical numbers for the exercise**, not real Grafana measurements. For trustworthy production benchmarks, gather more iterations, alternate execution order in real time, and control caching and backend load.

### 16.2. Requirements

1. Compute median raw query time and median recorded query time.
2. Compute speedup factor and percentage time reduction based on medians.
3. Explain whether p95 from 10 runs is reliable, and why.
4. If recorded output drops `version` while the dashboard requires canary/stable comparison, can it PASS?
5. If group evaluation takes 25s on a 30s interval, should optimization immediately be declared successful?
6. If the recorded query runs over 1h instead of 6h, is the benchmark fair?
7. If query latency drops yet total Grafana page-load time stays unchanged, what is the next step?
8. Propose a production measurement table covering query p50/p95, dashboard load, rule health, sample freshness, series count, and error rates.

### 16.3. Answers

Median raw is the average of the two middle values (950 and 980 ms): **965 ms**.

Median recorded is the average of 180 and 190 ms: **185 ms**.

Approximate speedup:

\[
\frac{965}{185}\approx5.22\ \text{times}.
\]

Median time reduction:

\[
\frac{965-185}{965}\times100\%\approx80.83\%.
\]

This is a major gain **within the hypothetical dataset**, yet insufficient alone to prove a live experiment. With only 10 samples, p95 estimates are unstable; gather more runs/load and apply a consistent quantile definition. Missing the `version` label or nearly exhausting evaluation intervals signals correctness/reliability failures: the dashboard **fails** for canary use cases even with faster queries.

If dashboard load stays flat, measure variable queries, Loki/Tempo targets, network, browser rendering, and panel concurrency rather than endlessly tuning PromQL alone.

### 16.4. Benchmark Record Template

| Field | What to Record |
| --- | --- |
| Dashboard UID / panel ID | Actual IDs |
| Grafana datasource UID | Actual UID |
| Prometheus/ruler backend | Instance, tenant, and version |
| Git commit of rules | Deployed commit |
| Metric population | Service/environment/version/cluster |
| Raw query | Final PromQL post-interpolation |
| Recorded query | Final PromQL post-interpolation |
| Time range / step | Absolute start-end / step |
| Caching | Cold/warm and method |
| Query p50/p95 | Raw and recorded, sufficient n |
| Dashboard load time | User-observed timing |
| Input/output series | Labels, cardinality, point counts |
| Correctness error | Absolute/relative delta, units, missing labels |
| Freshness | Sample age, rule interval |
| Rule health / cost | Evaluation failures/duration, CPU/ingest |
| Verdict | PASS, FAIL, or NOT TESTED with evidence |

**Pass Criterion:** Conclusions state conditions clearly, never cherry-pick a single run, and never sacrifice accuracy or freshness for lower query latency.

## 17. Test Case Matrix and Acceptance Criteria

### 17.1. Suggested Test Matrix

| ID | Scenario | Expected | Category |
| --- | --- | --- | --- |
| RR-01 | Valid rule file | Valid syntax/structure; group loads cleanly | Correctness |
| RR-02 | Checkout service has traffic | Rule produces accurate labels and values | Correctness |
| RR-03 | Multi-pod counter reset | `rate` handles resets per series before aggregating | Correctness |
| RR-04 | HTTP 5xx ratio | Matching numerator/denominator population; raw ratio 0–1 | Correctness |
| RR-05 | Classic histogram | `le` preserved; p95/p99 calculated from bucket rates | Correctness |
| RR-06 | Canary vs. stable | `version` retained if dashboard requires it | Correctness |
| RR-07 | Multi-environment | Staging never merged into production | Correctness/security |
| RR-08 | Missing 5xx series | Distinguishes 0 errors from No Data | Correctness |
| RR-09 | Scrape target down | Rules/panels do not hide missing telemetry | Reliability |
| RR-10 | Rule evaluation failed | Rule health alerts; stale data not presented as fresh | Reliability |
| RR-11 | Rule interval | Samples appear within expected cadence/tolerance | Freshness |
| RR-12 | Raw vs. recorded query | Controlled time range, step, labels, and window | Benchmark |
| RR-13 | Query duration | p50/p95 meet target improvement | Performance |
| RR-14 | Dashboard load | Improvement verified at user level | Performance |
| RR-15 | Storage/cardinality | Recorded series and sample ingest stay within budget | Cost |
| RR-16 | Long time range | No unexpected empty prefix in recorded history | Correctness |
| RR-17 | Variable multi-value/All | Filtering stays accurate, no unintended services | Correctness |
| RR-18 | Loki/Tempo panels | Not falsely marked “optimized” when bottleneck lies elsewhere | Scope |
| RR-19 | Exemplar/data links | Investigation paths preserved or gaps documented | Correlation |
| RR-20 | Rollback | Clean revert to raw queries and dashboard recovery | Recovery |

### 17.2. Sample Pilot Thresholds (Not Universal Standards)

Teams may define internal pilot gates, for example:

- **Correctness:** median delta between raw and recorded at aligned timestamps ≤1% for steady rates with outliers explained; labels/units must match strictly. For histogram quantiles, set separate tolerances per bucket and fixture.
- **Performance:** query p50 cut by ≥50%; query p95 does not regress on critical services.
- **Freshness:** most recorded samples stay within observability age budgets, e.g., <60s for a 30s rule interval, while tracking missing data separately.
- **Reliability:** zero failures during the test window; rule group duration keeps ample headroom below interval.
- **Cost:** added series/samples, CPU/memory, and remote-write stay within approved budget.

These figures are **team-defined pilot targets**, not Grafana/Prometheus defaults. Under rapidly fluctuating traffic, even a >1% raw/recorded difference outside exact evaluation timestamps can be normal; analyze deviations against rule sample times and semantics before scoring.

### 17.3. PASS/FAIL Rules

**PASS** only when: (a) rules load and evaluate reliably, (b) outputs preserve scope/labels/units and comparable values, (c) query/dashboard speed improves under consistent measurement, (d) freshness/cost stay within budget, and (e) logs/traces investigation paths remain intact.

**FAIL** if: queries speed up while metrics are wrong, rules hide stale data, tenants/environments mix, or rulers overload.

**NOT TESTED** if: no runtime environment exists to query, only YAML linting ran, or only documentation was reviewed. Never cite hypothetical lab numbers as evidence that a real dashboard passed.

## 18. Troubleshooting Raw–Recorded Mismatches

| Symptom | Possible Cause | Priority Check |
| --- | --- | --- |
| Recorded query returns No Data | Rule unloaded, empty output, wrong tenant/UID, missing source metric | Check Rules page, raw expression, datasource, timestamps |
| Recorded metric still has `pod` | Grouping did not drop `pod`, or updated rule not deployed | Compare `sum by` and output label set |
| Recorded metric lost `environment` | Rule merged environments | Check label preservation and tenant boundaries |
| Similar shape yet shifted points | Rule interval differs from query step/eval time | Compare at exact rule sample timestamp |
| Short spikes missing in recorded | Fixed rate window too wide, evaluation too sparse | Consider `rate1m`/step/freshness; keep raw drilldown |
| Error ratio shows 0.05% instead of 5% | Used Percent (0–100) for raw ratio 0.05 | Set Percent (0.0–1.0) or align query and Unit |
| Error ratio >100% | Numerator/denominator scope or label sets mismatch | Compare label sets, windows, and raw values |
| Error ratio No Data at 0 errors | 5xx series does not exist in input yet | Check instrumentation and zero-series semantics |
| Recorded p95 differs widely from raw p95 | Dropped `le`, summed/averaged p95, mismatched histogram schema | Compare bucket rates and label sets |
| New query still slow | Recorded series still high-cardinality, many output points, or network bottleneck | Check Query Inspector, backend stats, labels, step |
| Grafana page-load unchanged | Variable queries, Loki/Tempo, or rendering dominate | Measure per panel/datasource and frontend |
| Rule evaluation failed | Bad expression, backend timeout, resource pressure | Rules UI, logs, internal metrics |
| Rule group close to interval | Query/ruler lacks headroom | Cut expression cost/cardinality, capacity planning |
| Rule emits series yet samples are old | Group stopped running, stale samples, query holds old value | Check `timestamp()`, rule health, refresh behavior |
| 90-day range missing start | Newly created rule, unbackfilled, or shorter retention | Check rule start time, long-term storage |
| Grafana sees metric yet wrong tenant | Pointed to wrong datasource/backend/tenant | Check datasource UID, URL, credentials, labels |
| Exemplars vanished post-optimization | Recorded series do not carry raw exemplar metadata | Check links; keep raw panel or direct trace lookup |
| Storage climbs post-rollout | Rule added many series/samples at short interval | Measure cardinality, ingest/retention, remote write |
| Pod restart spikes rate | Wrong aggregation/reset order | Inspect raw per-pod counters and rate-before-sum rule |
| Dashboard rollback shows No Data | Rule/datasource deleted before panels reverted | Restore raw queries/datasource references first |

**Diagnostic order:** check source/labels → rule expression → rule evaluation health → timestamps/freshness → Grafana query parameters → units/visualization → backend performance → overall dashboard load. Never tweak thresholds, swap units, or wipe TSDB data to “make charts look right” before finding the root cause.

## 19. Pre-Cutover Checklist for Official Dashboards

- [ ] Performance baseline measured via Query Inspector/backend stats before edits.
- [ ] Proven that raw queries are the actual bottleneck, not Loki/Tempo/frontend.
- [ ] Input metrics verified as counter/gauge/histogram with right types and units.
- [ ] `rate` computed per-series before aggregating counters.
- [ ] Rule group, evaluation interval, and rate window documented clearly.
- [ ] Output labels sufficient for required service/environment/version/region/tenant.
- [ ] No unneeded high-cardinality labels (user ID, trace ID, raw path).
- [ ] Classic histograms keep `le` and bucket rates; never average per-pod p95/p99.
- [ ] Error ratio numerator/denominator share identical population/labels.
- [ ] Percent 0–1, seconds, and req/s units match raw values.
- [ ] Tested no-traffic, no-error, target-down, missing series, and counter resets.
- [ ] Rule file validated, group loaded cleanly, zero runtime errors.
- [ ] Grafana datasource UID/tenant points to the backend holding recorded metrics.
- [ ] Rule evaluation duration has headroom below interval.
- [ ] Recorded samples have fresh timestamps within budget.
- [ ] Raw and recorded compared at exact rule evaluation timestamps for correctness.
- [ ] Benchmark preserves identical absolute range, step, selectors, and cache strategy.
- [ ] Multiple runs collected with p50/p95 query duration and dashboard page-load evidence.
- [ ] Added recorded series/samples, CPU/memory, and retention/remote-write accounted for.
- [ ] History prior to rule creation not misread as zero metric.
- [ ] Raw drilldown/links to Loki/Tempo/exemplars still work or alternatives exist.
- [ ] Multi-value/All variables and environment boundaries tested.
- [ ] Git commit, owner, rollout, monitoring, and rollback plans exist.
- [ ] Report separates real experimental results from illustrative data.
- [ ] Docs/CI never claim runtime PASS without running in a real environment.

**Conclusion:** Recording rules can make Grafana dashboards load metrics faster by precomputing Prometheus aggregates, yet they represent a **cost shift**, not a free optimization. Verify **accurate math and label sets, aligned evaluation timing, matching query steps, measured performance gains, and ruler health** before switching official dashboards.

## 20. Official References

- Prometheus — Recording rules: https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- Prometheus — Rule group configuration: https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/#configuring-rules
- Prometheus — PromQL basics: https://prometheus.io/docs/prometheus/latest/querying/basics/
- Prometheus — PromQL functions: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — PromQL operators/vector matching: https://prometheus.io/docs/prometheus/latest/querying/operators/
- Prometheus — Histograms and summaries: https://prometheus.io/docs/practices/histograms/
- Prometheus — Unit testing rules: https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/
- Prometheus — Management API / Rules API: https://prometheus.io/docs/prometheus/latest/querying/api/
- Prometheus — Storage: https://prometheus.io/docs/prometheus/latest/storage/
- Grafana — Prometheus data source: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana — Prometheus query editor: https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/
- Grafana — Query Inspector and inspect data: https://grafana.com/docs/grafana/latest/panels-visualizations/panel-inspector/
- Grafana — Performance considerations: https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/
- Grafana — Loki datasource: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana — Tempo datasource: https://grafana.com/docs/grafana/latest/datasources/tempo/

Documentation on `latest` branches may differ in APIs, metric names, schemas, or UI from your deployed Prometheus, Mimir/ruler, or Grafana version. Consult docs for your **exact version**, and verify real metric labels and rule outputs. All fixture numbers, benchmark timings, and pilot thresholds in this lesson are **illustrative**; creating this Markdown in STEP 4 does not mean benchmarks, rule tests, production rollouts, or STEP 6 NEW technical QA were executed.

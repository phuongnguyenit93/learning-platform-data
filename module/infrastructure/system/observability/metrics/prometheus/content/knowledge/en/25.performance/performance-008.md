# Choosing Recording Rules to Eliminate Repeated Computation

## 1. Problem: One PromQL Expression Evaluated Hundreds of Times

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus scrapes metrics from targets, stores time-series data in the TSDB, queries via PromQL, and serves Grafana, alerting rules, and operational tooling. At high series counts, an expression like `sum by(service)(rate(http_requests_total[5m]))` may read and compute over tens of thousands of series.

Suppose 20 dashboards all display the same HTTP 5xx error ratio, each with multiple panels refreshing every 30 seconds. If every panel runs the raw expression directly, Prometheus executes **the same heavy computation repeatedly**. A **recording rule** precomputes the result on a schedule and stores it as a new time series, letting dashboards and alerts read that compact series instead.

**Yet not every heavy query belongs in a recording rule.** Rules still consume CPU, RAM, and I/O and write extra series to the TSDB, even when nobody is viewing any dashboard. Over-precomputing or aggregating away the wrong labels raises cost and breaks metric meaning.

### Lesson Objectives

1. Explain accurately how recording rules execute, create metrics, and are queried afterward.
2. Select candidates by **repetition frequency, raw query cost, consumer count, semantic stability, and output cardinality**.
3. Measure before/after query baselines, separating **latency**, **samples read**, **periodic evaluation cost**, and **storage cost**.
4. Write rules with proper `rate`-before-`sum` ordering, retained labels, and accurate ratio/histogram aggregation.
5. Choose `evaluation_interval`/group `interval`, `[5m]` windows, and appropriate freshness.
6. Validate with `promtool check rules`, unit-test with `promtool test rules`, and monitor rule health after loading.
7. Roll out and migrate safely with output comparison, rollback plans, and safeguards against unchecked metric growth.

## 2. How Recording Rules Work

Per Prometheus, **recording rules periodically evaluate a PromQL expression and save the result as a new metric name**. The output is a standard time series queryable like any metric. See the [official recording rules specification](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/).

```mermaid
flowchart LR
    E["Exporters / applications"] --> S["Prometheus scrape and TSDB"]
    S --> P["Heavy PromQL<br/>rate + sum + filter"]
    P --> R["Recording rule<br/>evaluates every 30s"]
    R --> M["Precomputed metric<br/>service:http_requests:rate5m"]
    M --> G["Grafana dashboards"]
    M --> A["Alerting rules"]
    M --> Q["API queries / automation"]
```

### Short Example

Direct query:

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api"}[5m])
)
```

Rule:

```yaml
groups:
  - name: api-precompute
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{job="api"}[5m])
          )
```

Once Prometheus loads and evaluates the rule, the simple query:

```promql
service:http_requests:rate5m{cluster="prod",service="orders"}
```

returns the latest **requests/second** computed at the evaluation cycle instead of every panel running `rate` on raw Counters and summing thousands of series.

### Distinguishing from Alerting Rules

| Rule type | YAML field | Behavior |
| --- | --- | --- |
| **Recording rule** | `record: <metric_name>` | Writes a new metric time series into TSDB |
| **Alerting rule** | `alert: <alert_name>` | Creates/tracks alert instances (Pending/Firing) and sends to Alertmanager |

A recording rule **does not page anyone** and has no `for` clause. Alerting rules can **consume recording rule outputs** when deciding whether to fire.

## 3. Conditions That Actually Make Recording Rules Worthwhile

Evaluate candidates by **current load** and **reusability**:

| Property | Good candidate | Poor candidate |
| --- | --- | --- |
| Query frequency | Many dashboards/panels/APIs call repeatedly | One person runs manually once a month |
| Query cost | Scans many series/long ranges, big aggregations | Simple selector returning a few samples |
| Stability | Stable metric contract and query filters | Ad-hoc queries constantly changing filters |
| Output shape | Aggregation shrinks cardinality sharply while keeping useful labels | Output cardinality nearly matches raw input |
| Multiple consumers | Shared across Grafana, alerts, and automation | Single low-CPU panel |
| Freshness | Can tolerate values from the latest evaluation tick | Needs updates every second or every scrape |
| Reliability | Clear rule ownership, validation, and monitoring | Nobody owns failures when the rule breaks |
| Semantics | Precomputable without corrupting meaning | Needs dynamic/user-specific labels stripped by aggregation |

**Practical heuristic:** the strongest candidate is an **expensive, heavily reused expression with high cardinality reduction**, tolerant of the rule's evaluation interval.

Never pick candidates by rules like "query over 100 characters" or "three nested parentheses." Syntax length differs from **execution cost**.

## 4. Four Cost Categories You Must Separate

| Cost | Measures what? | Effect of recording rule |
| --- | --- | --- |
| **Query latency** | Time until caller receives response | Can drop when reading precomputed series |
| **CPU/memory/engine work** | Series/samples processed per query | Drops for consumers, shifts to evaluator |
| **Periodic evaluation cost** | Rule runs even when nobody views dashboards | **Increases** because Prometheus runs every interval |
| **TSDB storage/series/cardinality** | Persisted derived series across retention | **Increases** series, WAL, head, and blocks |

**Key point:** shaving 100 ms of *wall-clock latency* does not equal saving 100 ms of **CPU**. A query could have been waiting on I/O, queue slots, or a remote backend. Measure latency and samples-read separately; use CPU profiling/self-metrics to quantify compute.

### Preliminary Evaluation Model

Let:

- `Q`: query requests per minute using that expression.
- `L_raw`: average latency of the raw query.
- `L_recorded`: latency of querying the recorded metric.
- `f_eval`: rule evaluations per minute.
- `C_eval`: execution cost per rule evaluation.

**Caller-observed latency** benefit:

\[
\Delta L_{\mathrm{caller}}=Q\,(L_{\mathrm{raw}}-L_{\mathrm{recorded}}).
\]

Estimating **query work shifted away from callers** must also subtract `f_eval × C_eval` measured in the **same resource unit**. Even then, that omits TSDB writes, WAL, retention, storage I/O, and concurrency effects.

**Never add storage bytes directly to milliseconds.** Instead track separate constraints: CPU budget, query p95 latency, TSDB series budget, freshness SLA, and rule-evaluation SLO.

## 5. Illustrative Example: Why Reuse Frequency Determines ROI

Suppose a heavy query has:

```text
200 panel-calls per 30s refresh cycle
=> 400 query requests/minute
Avg raw query latency        = 150 ms/request
Avg recorded query latency   = 15 ms/request
Rule evaluation interval     = 30s => 2 runs/minute
Assumed rule eval wall time  = 150 ms
```

Using **cumulative query time** solely for illustration (not CPU):

```text
Cumulative caller latency before = 400 × 0.150s = 60s/min
Cumulative caller latency after  = 400 × 0.015s = 6s/min
Periodic rule eval               =   2 × 0.150s = 0.3s/min
Illustrative combined total after ≈ 6.3s/min
```

**54 seconds of cumulative latency** does not mean wall-clock time sped up 54 seconds every minute—requests run concurrently. It simply illustrates that at **high reuse**, evaluating twice a minute pays off easily.

### What If There Is Only 1 Query Every 10 Minutes?

```text
Raw query:  0.1 req/min × 150ms = 0.015s/min
Recording:  2 eval/min × 150ms  = 0.300s/min
```

Precomputing forces the engine to do **far more work** even before counting writes and storage. In that case you usually **should not create a recording rule** unless availability/consistency requires it.

### Never Treat Hypothetical Numbers as Production Benchmarks

This example assumes independent calls and omits caches, concurrency, result sizes, remote read, scheduling, and engine optimizations. Decisions require measuring before/after on identical workloads, time ranges, steps, and label scopes.

## 6. Finding Candidates from Real Queries, Not Guesswork

Evidence sources:

1. **Grafana Query Inspector**: resolved expression, HTTP request, response time, series count, time range, and step.
2. **Prometheus HTTP API `stats=all`**: query timings and engine sample counters (where supported by version/flags).
3. **Prometheus query log** when enabled by policy, recording execution details; analyze after **redacting sensitive data**.
4. **Prometheus self-metrics**: query concurrency/latency, rule evaluation durations, TSDB series/samples.
5. **Rule inventory**: how many consumers repeat the expression? Which dashboards refresh aggressively?

### Calling the API to Measure

```bash
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (cluster,service) (rate(http_requests_total{job="api"}[5m]))' \
  --data-urlencode 'stats=all'
```

`stats=all` can return `data.stats.timings` and `data.stats.samples`. On some versions, per-step stats require a dedicated flag; inspect actual responses and **do not assume identical schemas across releases**.

### Reading Stats with Exact Semantics

- `timings.evalTotalTime`: engine-reported evaluation duration; not automatically CPU time.
- `timings.execQueueTime`: queue wait time if returned.
- `samples.totalQueryableSamples`: logical sample consumption, which recounts overlapping windows.
- `samples.samplesRead`: samples read by the evaluator per API rules; **not** physical disk I/O bytes.

**Measure the same query across multiple timestamps and load levels.** Query caches, WAL/head state, block caches, tenants, warm/cold data, and time ranges all influence measurements.

## 7. Prioritizing Candidates with a Scorecard

For each suspected heavy expression, score 0 to 2 using **real measurements** (exact precision isn't needed):

| Criterion | 0 points | 1 point | 2 points |
| --- | --- | --- | --- |
| Queries/day | Rare | Tens | Hundreds/thousands |
| Latency / samples read | Cheap | Moderate | Among the most expensive |
| Consumer count | One person | One dashboard | Many dashboards/alerts |
| Cardinality reduction | Almost none | ~2–10× | Greater than ~10× |
| Expression stability | Ad-hoc | Relatively versioned | Standard SLI/metric contract |
| Acceptable freshness | No wait | Minimal wait | Easily tolerates one interval |
| Testability | Lacks expected values | Some tests | Tests + owner + rollback |

**Scores 12–14** merit benchmarking first; **low scores** usually stay direct queries. This is an **illustrative decision aid**, not an official Prometheus rule. An ultra-expensive query run once may still not justify precomputation; a critical SLO rule requires dedicated reliability review.

### Watch Costs Hidden by the Scorecard

Even on high-scoring rules, verify:

- Does output series count spike with `route`/`pod`/`tenant`?
- Do consumers need sub-second freshness or exact timestamps right after scraping?
- Will multiple Prometheus replicas emit duplicate metrics over remote write?
- Does the rule touch poorly supported types (native histograms or mixed samples)?

**A scorecard only triages candidates—it never replaces PromQL testing and resource assessment.**

## 8. A Consistent Metric Contract Throughout This Lesson

Suppose an API gateway/backend exports Counter:

```text
http_requests_total{
  job="api",
  cluster="prod-hcm",
  service="orders",
  instance="api-1:8080",
  route="/v1/orders/{id}",
  method="GET",
  code="200"
}

http_requests_total{
  job="api",
  cluster="prod-hcm",
  service="orders",
  instance="api-1:8080",
  route="/v1/orders/{id}",
  method="GET",
  code="503"
}
```

This metric is **hypothetical for teaching**, not guaranteed in every exporter or Spring Boot setup.

| Label | Role | Risk |
| --- | --- | --- |
| `job` | Selects target group | Mixes unrelated jobs if omitted |
| `cluster` | Prevents merging clusters | May differ from `external_labels` |
| `service` | Dashboard/SLO unit | Inconsistent naming across services |
| `instance` | Distinguishes replicas | Churns on scale/restarts |
| `route` | Request route template | Raw ID paths blow up cardinality |
| `method` | GET/POST/PUT... | Useful yet multiplies series |
| `code` | HTTP status | Group `5xx`, `4xx` per contract |

### Estimating Input Series Count

Assume **one cluster**, 10 services; each service has 20 replicas, 50 routes, 5 methods, and 6 `code` values:

\[
N_{\mathrm{raw,max}}=10\times20\times50\times5\times6
=300000\text{ series}.
\]

This is a **hypothetical maximum if all combinations occur**, not real measured cardinality. Actual count may be lower; adding histogram buckets or extra labels pushes it higher.

Aggregating down to `(cluster,service)`, each recording rule produces at most **10 series** in this scenario. Yet dropping `route`, `instance`, `method`, and `code` means **those lost dimensions cannot be queried from the aggregated metric**.

## 9. Base Expression: Total Request Rate Across Instances

Common dashboard query:

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api"}[5m])
)
```

Interpretation:

1. `{job="api"}` selects matching Counters.
2. `rate(...[5m])` computes increase rate **independently per Counter series**.
3. `sum by(cluster,service)` sums across `instance/route/method/code` for each service.
4. Result is **requests/second** with only `cluster/service` labels.

**Always apply `rate` before `sum`** because each replica's Counter resets independently. `rate(sum(http_requests_total)[5m])` is invalid PromQL syntax as a direct range selector on an expression; even using a subquery to do "sum then rate" loses per-Counter reset tracking and can emit false spikes.

### Reset Example

```text
Replica A: Counter 1000 -> restart -> 20
Replica B: Counter 3000 -> 3040
```

`rate(A[5m])` adjusts for A's reset; `rate(B[5m])` keeps B's rate. Summing raw Counters first can make the total drop look like a fleet-wide reset or be masked by B's growth.

## 10. Recording Rules YAML Reusable for Both Dashboards and Alerts

Illustrative `api-rates.rules.yml`:

```yaml
groups:
  - name: api-service-rate5m
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{job="api"}[5m])
          )

      - record: service:http_requests_5xx:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{job="api",code=~"5.."}[5m])
          )

      - record: service:http_requests_5xx_per_requests:ratio_rate5m
        expr: |
          service:http_requests_5xx:rate5m
          /
          service:http_requests:rate5m
```

**Three distinct outputs:**

| Recorded metric | Unit | Purpose |
| --- | --- | --- |
| `service:http_requests:rate5m` | requests/s | Total throughput |
| `service:http_requests_5xx:rate5m` | 5xx requests/s | Error ratio numerator |
| `service:http_requests_5xx_per_requests:ratio_rate5m` | 0–1 ratio | 5xx/total per cluster+service |

**Metric contract warning:** if no `code=~"5.."` series existed prior to the first error, the numerator recording rule may be **absent** instead of 0. The `numerator/denominator` ratio is then absent too. Pre-initialize outcome Counters or add a zero fallback **only after proving the denominator exists and missing telemetry is not masked**; see Section 17.

### Must Clean Setups Keep All Three Metrics?

Not necessarily. If only the ratio is queried continuously, you could record just the ratio; yet if consumers want **request counts** or need to roll up to higher tiers, keeping **numerator/denominator** components is far more valuable. This is a storage vs. reusability trade-off, not a mandate to store every intermediate.

## 11. Why Must Division Happen After Summing Numerator and Denominator?

Consider two replicas:

| Replica | Requests/s | 5xx/s | Error ratio |
| --- | ---: | ---: | ---: |
| A | 100 | 1 | 1% |
| B | 10 | 2 | 20% |
| **Total** | **110** | **3** | **2.727%** |

True service error ratio:

\[
\mathrm{ErrorRatio}_{service}=\frac{1+2}{100+10}
=\frac{3}{110}\approx2.727\%.
\]

**Wrong:**

\[
\frac{1\%+20\%}{2}=10.5\%.
\]

Because replicas A and B carry unequal traffic, unweighted averaging of ratios misrepresents total requests.

### Right PromQL

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api",code=~"5.."}[5m])
)
/
sum by (cluster, service) (
  rate(http_requests_total{job="api"}[5m])
)
```

### PromQL Not to Use for Service Ratios

```promql
# NOT a traffic-weighted error ratio:
avg by (cluster, service) (
  rate(http_requests_total{job="api",code=~"5.."}[5m])
  /
  rate(http_requests_total{job="api"}[5m])
)
```

Here division will also **fail to match series** because the numerator and denominator `code` labels differ—before even reaching the averaging mistake. **General rule:** aggregate numerator and denominator separately to the same level, then divide. See [Prometheus: recording rules and aggregating ratios](https://prometheus.io/docs/practices/rules/).

## 12. Choosing Output Labels: Cutting Cost Without Breaking Investigation

When precomputing, **dropped labels cannot be recovered from the aggregated metric**. Ask consumers what granularity they need:

| Output labelset | Used for | Series in Section 8 scenario |
| --- | --- | ---: |
| `cluster,service` | SLOs/alerts/service overview | 10 |
| `cluster,service,route` | Dashboards spotting failing routes | Up to 500 |
| `cluster,service,route,method` | Endpoint investigation by HTTP method | Up to 2,500 |
| `cluster,service,instance` | Isolating replicas | Up to 200 |
| Keep `cluster,service,instance,route,method,code` | Nearly raw | Up to 300,000 |

A **service-level** rule yields massive ROI when most consumers only need service totals. Yet if a dashboard needs `route`, never point it to `service:http_requests:rate5m` and try filtering `route="..."`—that label **no longer exists**.

### Two-Tier Recording Rules When Genuinely Needed

```yaml
groups:
  - name: api-route-and-service
    interval: 30s
    rules:
      - record: service_route:http_requests:rate5m
        expr: |
          sum by (cluster, service, route) (
            rate(http_requests_total{job="api"}[5m])
          )

      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            service_route:http_requests:rate5m
          )
```

**By default**, rules in the same group run **sequentially** at the same evaluation timestamp, so the service tier can consume the output just recorded by the route tier. When enabling `--enable-feature=concurrent-rule-eval` on supported versions, **independent** rules can run concurrently while dependencies are respected by the engine. Still, this adds **500 + 10 series** in the example—not free. **This is an alternative to the standalone service-level rule in Section 10**; never load both producing the same metric name and labelsets simultaneously.

### Choosing `by` vs. `without`

- `sum by(cluster,service)`: **keeps only** those two labels, enforcing a crisp contract for a service metric.
- `sum without(instance,route,method,code)`: strips listed dimensions while **retaining remaining labels** such as `job`, `namespace`, or `tenant`. Prometheus recording-rule best practices often recommend `without` to avoid accidentally merging new labels.

Which to pick depends on **permitted labels** and acceptable cardinality. `without` can accidentally keep a newly introduced high-cardinality label; `by` can accidentally merge distinct tenants or jobs. **Inspect actual output labelsets** rather than blindly following one style.

## 13. Naming Metrics to Reflect Aggregation Level and Operations

Prometheus recommends the convention:

```text
level:metric:operations
```

where `level` describes output dimensions, `metric` names the source metric, and `operations` lists applied operations in logical order.

| Example | Interpretation |
| --- | --- |
| `service:http_requests:rate5m` | Requests/second by service, 5m window |
| `service:http_requests_5xx:rate5m` | 5xx rate by service, 5m window |
| `service:http_requests_5xx_per_requests:ratio_rate5m` | 5xx/total error ratio |
| `service_route:http_requests:rate5m` | Request rate by service and route |
| `service:http_request_duration_seconds_bucket:rate5m` | Aggregated bucket rates by service, keeping `le` |

**Rules of thumb:**

1. A recording metric name is a **contract**; dashboards and alerts may depend on it long-term.
2. Using `:` to mark precomputed metrics is a standard Prometheus convention; still keep names valid under your compatibility layer.
3. Keep suffix `:rate5m` accurate to `[5m]`; never name it `:rate1m` if the expression uses 5m.
4. Never bake cluster/service/instance names into the **metric name**; those belong in labels.
5. Never collide with a raw exporter metric name or another recording rule emitting the **same labelset/timestamp**.
6. Never rename widely consumed metrics without migration and versioning.

### Naming Is a Convention, Not Strict Syntax

`service:http_requests:rate5m` is not forced by Prometheus syntax; organizations may choose another convention. What matters is that names **clearly convey computation, unit, and aggregation level**, preventing confusion between rates and raw Counters.

## 14. Choosing the `[5m]` Window vs. 30-Second Interval: Two Independent Choices

In a rule:

```yaml
groups:
  - name: api-rates
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: sum by (cluster,service) (rate(http_requests_total[5m]))
```

- `[5m]`: span of **past raw data** used for each `rate` calculation.
- `interval: 30s`: how often Prometheus **evaluates and writes the metric**.
- `scrape_interval: 15s`: how often **source Counters** are scraped.
- `Grafana query_range step`: display resolution on dashboards, independent of all three above.

```mermaid
flowchart TD
    A["Scrape source Counter<br/>every 15s"] --> B["rate(...[5m])<br/>calculation window"]
    B --> C["Recording evaluator<br/>every 30s"]
    C --> D["Recorded series<br/>1 sample every 30s"]
    D --> E["Grafana query<br/>step 30s, 1m, 5m..."]
```

### What If `interval` Is Too Long?

A 5-minute rule writes fewer samples, yet viewers may see **precomputed points up to 5 minutes stale**. Dependent alerting rules also react slower. Never use a 5m rule interval for signals requiring 30s detection.

### What If `interval` Is Too Short?

Evaluating every 5s when the source scrapes every 30s re-computes nearly identical data repeatedly, burning CPU and TSDB writes for zero extra information. If each evaluation takes 7s, the group will **miss subsequent 5s ticks**.

**Principle:** match `interval` to **scrape resolution, freshness requirements, rule cost, and consumers**, not an arbitrary default.

## 15. A Recording Metric Is a Materialized View with Lag

Querying raw data at 12:00:20:

```promql
sum by (service) (rate(http_requests_total[5m]))
```

reads samples scraped right up to 12:00:20. Yet if the recording rule last wrote at 12:00:00:

```promql
service:http_requests:rate5m
```

querying it at 12:00:20 returns **what was computed at 12:00:00**, without the final 20 seconds. That difference matters when an outage just began.

### Measuring Staleness of a Recorded Sample

```promql
time() - timestamp(service:http_requests:rate5m)
```

This measures **age of the recorded sample timestamp**, not whether **the underlying raw Counter is actually fresh**. If the source went stale yet the expression emits a zero fallback, the recording output keeps getting fresh timestamps and masks the upstream failure.

### Missed Evaluations?

An instant query picking the latest sample within lookback continues returning the stale value until staleness/lookback expires. Range queries show **gaps** or flat repeated points during missed evaluations. Never blindly wrap `last_over_time(...)` to "fill gaps" just to keep charts smooth while hiding failures.

## 16. Using Recording Rules for Grafana Range Queries

Suppose a dashboard displays 6 hours at a 30s step:

```text
Evaluation timestamps
  = floor((6 × 3600)/30) + 1
  = 721 points
```

With the raw query `sum(rate(http_requests_total[5m]))`, the engine evaluates at **721 timestamps**, each scanning a 5m Counter window. With a 30s precomputed recording metric, the dashboard mainly reads stored results.

### Three Important Limitations

1. `query_range step=5s` over a metric recorded every 30s displays **stepped repeated values between samples** via instant lookback; it creates no extra source resolution.
2. A recording rule created today **does not have 6 months of history** even if raw Counters have 6-month retention. Historical queries prior to rule creation return empty unless a dedicated backfill is run.
3. `avg_over_time(service:http_requests:rate5m[1h])` **is not strictly equal** to `rate(http_requests_total[1h])`; it averages overlapping 5m rates, sensitive to gaps, sampling alignment, and weighting.

**Never "upgrade" missing history by stretching step or lookback.** Keep time definitions accurate.

## 17. Missing Metrics and Zero Denominator Cases

Example recorded error ratio:

```promql
service:http_requests_5xx:rate5m
/
service:http_requests:rate5m
```

Three scenarios:

| Scenario | Observed result | Interpretation |
| --- | --- | --- |
| 100 req/s, zero 5xx, bad Counter pre-initialized | Ratio 0 | Valid data; observed zero 5xx |
| Zero traffic, total Counter present with rate=0 | `0/0 = NaN` | **No requests observed to compute a ratio** |
| Missing target/`bad` metric or rule failure | Empty ratio | **Never assume 0% errors** |

**Best option:** instrument required Counters so they initialize at startup and every request is counted consistently at the SLI boundary.

### Zero Fallback Only with an Explicit Metric Contract

```promql
(
  service:http_requests_5xx:rate5m
  or on (cluster, service)
  (0 * service:http_requests:rate5m)
)
/
service:http_requests:rate5m
```

This inserts 0 for a `cluster/service` when the denominator exists while the numerator is missing. It **can mask a dropped `5xx` metric**; use only when you have proven an absent numerator strictly means **zero measured errors**, alongside independent telemetry-health monitoring. Never use `clamp_min(denominator,1)` to invent a ratio at zero traffic.

### Alerts Consuming Recording Metrics Still Need No-Data Protection

```yaml
- alert: ApiHigh5xxRatio
  expr: service:http_requests_5xx_per_requests:ratio_rate5m > 0.05
  for: 10m
  labels:
    severity: page
```

If the recorded ratio series is absent, this alert stays silent. Pair it with an independent rule detecting **Prometheus, rule evaluator, or target data loss**; never equate alert silence with a healthy service.

## 18. When to Record Rates vs. Ratios?

| What to precompute? | Pros | Cons |
| --- | --- | --- |
| **Ratio only** | Fewest series, simplest query | Cannot traffic-weight roll-ups or read request counts |
| **Total & 5xx rates only** | Preserves additive components for higher-level roll-ups and alerts | Consumers must divide when querying |
| **Both rates and ratio** | Easy to consume, standardized contract | Stores/evaluates extra series |
| **Per-route rates** | Enables route troubleshooting | Larger cardinality than service-level |
| **Per-instance rates** | Isolates replicas | Replica churn leaves many historical series |

Do not store ratios across 20 labels plus all intermediate metrics if only one service-level alert uses them. **Pick the smallest layer serving multiple consumers** within an explicit series budget.

### Never Average Ratios at Higher Aggregation Levels

Suppose you have:

```promql
service:http_requests_5xx_per_requests:ratio_rate5m
```

To compute the cluster-wide error ratio:

```promql
# WRONG when services carry unequal traffic:
avg by (cluster) (service:http_requests_5xx_per_requests:ratio_rate5m)
```

Use the recorded components instead:

```promql
sum by (cluster) (service:http_requests_5xx:rate5m)
/
sum by (cluster) (service:http_requests:rate5m)
```

**Recording design lesson:** record **additive quantities** at the right level whenever consumers roll up; record final ratios alone only when no further aggregation is needed or components are kept alongside.

## 19. Classic Histograms: Record Bucket Rates, Not Standalone p95s for Roll-Ups

A classic latency histogram produces `http_request_duration_seconds_bucket{le="..."}`, `_sum`, and `_count`.

### Raw p95 Query

```promql
histogram_quantile(
  0.95,
  sum by (cluster, service, le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

### Recording Bucket Rates

```yaml
groups:
  - name: api-latency-precompute
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (cluster, service, le) (
            rate(http_request_duration_seconds_bucket{job="api"}[5m])
          )
```

Then Grafana runs:

```promql
histogram_quantile(
  0.95,
  service:http_request_duration_seconds_bucket:rate5m
)
```

**Why keep the `le` label?** Classic `histogram_quantile` needs bucket boundaries, so aggregation must retain `le`. Writing `sum by(cluster,service)` on `_bucket` without `le` merges all buckets together and **makes valid p95 impossible**.

### Never Average p95s

```promql
# WRONG for cluster-wide p95:
avg by (cluster) (service:http_latency_p95:seconds)
```

Cluster p95 across services/instances cannot be computed by averaging component p95s. Sum bucket rates by `(cluster,le)` first, then call `histogram_quantile`. Individual p95 values **do not retain the distribution** needed to re-aggregate.

## 20. Native Histograms: Record Histogram Rates While Checking Sample Types

With a native histogram named `http_request_duration_seconds`:

```yaml
groups:
  - name: api-native-latency
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_request_duration_seconds{job="api"}[5m])
          )
```

Then compute:

```promql
histogram_quantile(
  0.95,
  service:http_request_duration_seconds:rate5m
)
```

The output after `rate`/`sum` is a **native histogram sample**, not a float Counter. Depending on version, bucket schemas, and sample types, the engine may emit warnings or drop series when mixing incompatible float/histogram samples. **Verify Prometheus version, native histogram support, query annotations, and per-sample size** before adopting.

### Choosing Classic vs. Native

| Criterion | Classic histogram | Native histogram |
| --- | --- | --- |
| Series pre-aggregation | One series per bucket/labelset | Typically one series per histogram |
| Typical recording rule | `sum by(...,le)(rate(_bucket[5m]))` | `sum by(...)(rate(native_metric[5m]))` |
| p95 computation | `histogram_quantile` over `le` buckets | `histogram_quantile` over histograms |
| Storage footprint | Many float series, fixed bucket count | Composite samples; measure bytes/sample |
| Compatibility | Ubiquitous, easy bucket inspection | Depends on version/backends/tooling |

**Never claim "native histograms are always cheaper."** They cut series cardinality, yet each sample holds many buckets with distinct decode and storage costs. Benchmark your actual workload.

## 21. Summary Quantiles and Average Latency: Record Aggregatable Components

**Never record per-instance p99 and `avg` it into a service p99.** Summary quantiles are computed client-side and cannot be combined like histogram bucket distributions.

For Summaries exposing `_sum` and `_count`, precompute **total duration rate** and **total count rate**:

```yaml
groups:
  - name: api-latency-mean
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds_sum:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_request_duration_seconds_sum{job="api"}[5m])
          )

      - record: service:http_request_duration_seconds_count:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_request_duration_seconds_count{job="api"}[5m])
          )
```

Then compute **mean latency**:

```promql
service:http_request_duration_seconds_sum:rate5m
/
service:http_request_duration_seconds_count:rate5m
```

Output is in **seconds/request** when observations are instrumented consistently. If count rate is 0, result can be `NaN`/`Inf`; never coerce it to 0 ms. Dividing summed `_sum` by summed `_count` is properly traffic-weighted, unlike averaging per-instance means.

## 22. Recording Rules for SLOs: Retaining Error-Budget Components

Suppose a `99.9%` request-based SLO clearly tracks **eligible** and **bad** requests via Counter `slo_requests_total{result="good|bad"}`:

```yaml
groups:
  - name: api-slo-components
    interval: 30s
    rules:
      - record: service:slo_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(slo_requests_total{result=~"good|bad"}[5m])
          )

      - record: service:slo_requests_bad:rate5m
        expr: |
          sum by (cluster, service) (
            rate(slo_requests_total{result="bad"}[5m])
          )
```

Compute current burn rate:

```promql
(
  service:slo_requests_bad:rate5m
  /
  service:slo_requests:rate5m
) / 0.001
```

**This is the 5-minute burn rate**, not total percentage of the 30-day error budget consumed. Never take `avg_over_time(burn_rate_5m[30d])` as "exact budget used"; request-based SLOs must use **total bad and eligible counts over the full period**.

### Should You Record Burn Rate Directly?

If multiple SLO alerts, Grafana panels, and incident tools share the same burn windows, recording `service:slo_burn:rate5m` can help. Still, **1h, 6h, and 30m** windows have distinct semantics; never smooth a `rate5m` and call it exact `rate1h`.

**Trade-off:** recording multiple windows spares dashboards from heavy queries yet adds rule evaluation and storage load. Record only windows actually consumed.

## 23. When Should You NOT Create a Recording Rule?

### 23.1. Cheap, Infrequently Run Queries

```promql
up{job="prometheus"}
```

A query returning a few samples run rarely does not justify adding a `record` rule.

### 23.2. Filtering on Arbitrary User-Provided Values

Ad-hoc queries like `{tenant_id=...}` across thousands of tenants cannot use an aggregated metric that stripped `tenant_id`. Recording **all tenants** inflates series/cardinality and increases data-leak risk across shared metrics.

### 23.3. Immediate Real-Time Data Required

During deployment debugging when operators watch freshly scraped samples within seconds, a 1m recording interval makes dashboards feel "slower" than raw queries.

### 23.4. Output Does Not Reduce Cardinality

`rate(http_requests_total[5m])` across 300,000 raw series still writes ~300,000 derived series every evaluation. That can cost more in TSDB/WAL/remote write than querying directly unless many consumers reuse it.

### 23.5. Transformation Destroys Re-Aggregation

Precomputing per-instance `p95` or per-service `ratio` when cluster-wide p95/ratio is later needed loses required traffic weights and bucket distributions.

### 23.6. One-Off Incident Debugging Queries

An exploratory `topk(20, ...)` used during one incident shouldn't be persisted permanently—and its top-20 membership keeps changing, generating churn.

### 23.7. Unowned Ops or Overloaded Evaluator

If Prometheus is already missing rule evaluations or running low on disk, adding recording rules makes things worse. Fix the underlying bottleneck first.

**In summary:** a recording rule **is not a free cache**. It is a new compute and ingestion pipeline with its own schedule, owner, and storage cost.

## 24. Rule Groups: Scheduling, Ordering, and Dependencies

Recording rules are grouped under `groups`:

```yaml
groups:
  - name: api-raw-to-service
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{job="api"}[5m])
          )
      - record: service:http_requests_5xx:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{job="api",code=~"5.."}[5m])
          )
      - record: service:http_requests_5xx_per_requests:ratio_rate5m
        expr: |
          service:http_requests_5xx:rate5m
          /
          service:http_requests:rate5m
```

Per Prometheus, **by default, rules within one group execute sequentially and share the same evaluation timestamp**. Thus the ratio at the end reads both outputs computed right above it. On versions enabling `--enable-feature=concurrent-rule-eval`, the engine can run **independent rules** concurrently while respecting dependencies. When using that flag, verify behavior and concurrent evaluation limits for your deployed version.

### What If Placed in Two Separate Groups?

```text
Group A (every 30s): computes service:requests and service:errors
Group B (every 30s): computes ratio from Group A's outputs
```

Across separate groups, **execution order is not guaranteed to align**. Group B may run before Group A writes samples for that slot, reading the previous slot's samples instead. When same-timestamp dependency matters, prefer **sequential ordering in one group**, or explicitly account for cross-group lag and validate.

### Overly Large Groups Have Drawbacks Too

In default sequential mode, rules in a group run back-to-back; one slow query stalls all trailing rules. Splitting independent sets into separate groups reduces coupling, balanced against dependency ordering. Enabling concurrent rule evaluation can cut latency for independent rules at the cost of **higher concurrent query load**; never turn it on blindly without sizing engine and TSDB capacity.

## 25. Choosing `interval` and Measuring Missed Evaluations

Suppose a group runs every `30s`. If one evaluation takes `45s`, the next scheduled 30s tick may be **skipped**. Official docs note subsequent ticks keep getting skipped until the running evaluation finishes or times out, leaving **gaps** in recorded output.

### Self-Metrics to Monitor

```promql
# Most recent duration of the rule group, in seconds.
prometheus_rule_group_last_duration_seconds

# Group interval, in seconds.
prometheus_rule_group_interval_seconds

# Missed evaluation iterations (Counter), use increase.
increase(prometheus_rule_group_iterations_missed_total[15m])

# Rule evaluation failures.
increase(prometheus_rule_evaluation_failures_total[15m])
```

Verify exact metric names/labels against your **Prometheus version/mode**, as remote ruler implementations may differ. Empty results do not prove "zero errors."

### Suggested Warning Signals

| Signal | Meaning | Action needed |
| --- | --- | --- |
| Duration approaching interval | Group near saturation | Check heavy rules, series counts, sample reads |
| Missed evaluations rising | Ticks skipped, output may gap | Cut rule cost or raise interval if SLO permits |
| Failures rising | Some rule query/append failed | Inspect Rules UI/logs, expressions, TSDB errors |
| Recorded series suddenly vanish | Rule stopped producing output | Check source data, label shifts, evaluation health |
| Rule output creates too many series | Cardinality expanded | Check `limit` and output labels |

**Never blindly change `interval` from 30s to 5m just to hide missed evaluations**: evaluate data freshness impact on dashboards and alerts.

## 26. Group `limit`: Preventing Series Explosions, Not Pagination

Prometheus supports a group-level `limit`:

```yaml
groups:
  - name: service-slo-rates
    interval: 30s
    limit: 1000
    rules:
      - record: service:http_requests:rate5m
        expr: sum by (cluster, service) (rate(http_requests_total{job="api"}[5m]))
```

`limit: 1000` caps **series generated by a single recording rule** inside the group. If a rule exceeds the limit, Prometheus docs state **all output from that rule is discarded** and the evaluation fails—**it does not keep the first 1,000 series**.

### Why Understand This Behavior?

A rule like `sum by(cluster,service,user_id)` can spawn millions of series during a label explosion. `limit` does not fix high-cardinality design, and tripping it can cause **every output series of that rule to vanish** on that cycle, silencing dependent alerts too.

**Workflow:** project output cardinality, alert on rule failures/output counts, and treat `limit` strictly as a **last-resort guardrail**, not a performance strategy.

## 27. `query_offset` When Source Metrics Arrive Late

In setups with scrape or remote-ingestion lag, evaluating right at `now` can miss the newest sample. Supporting Prometheus versions offer:

```yaml
groups:
  - name: delayed-metrics
    interval: 30s
    query_offset: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{job="api"}[5m])
          )
```

`query_offset: 1m` shifts the evaluation timestamp back into the past so delayed samples arrive in time, useful on remote-write/ingester paths with known lag. It **trades freshness for completeness**, not free query speedup.

### Three Questions to Answer Before Using

1. Is source lag consistently ~1 minute, or caused by intermittent failures? Masking ingest failures with an offset hides broken pipelines.
2. Can dashboards and alerts tolerate the extra delay from the offset?
3. Do dependent rule groups use consistent offsets so timestamps are not compared out of phase?

**Never apply `query_offset` by default to alerts needing immediate detection.** Measure actual ingestion lag first.

## 28. Wrong Labels in a Rule Can Cause Collisions or Scope Leaks

Suppose inputs are:

```text
http_requests_total{cluster="prod-hcm",service="orders",tenant="a",instance="x"}
http_requests_total{cluster="prod-hcm",service="orders",tenant="b",instance="y"}
```

If a rule writes:

```promql
sum by (cluster, service) (rate(http_requests_total[5m]))
```

tenants A and B **get mixed into one metric**. If multi-tenant dashboards enforce access control on `tenant`, the recorded output is no longer safe for tenant-scoped queries.

### Tenant-Aware Design

```promql
sum by (cluster, tenant, service) (
  rate(http_requests_total[5m])
)
```

preserves tenant isolation, at the cost of more output series.

### Group Labels and Rule Label Overrides

```yaml
groups:
  - name: tenant-api-rates
    labels:
      team: observability
    rules:
      - record: tenant_service:http_requests:rate5m
        expr: |
          sum by (cluster, tenant, service) (
            rate(http_requests_total[5m])
          )
        labels:
          team: api
```

Rule-level `team: api` overrides the group's `team`. Never overwrite `tenant` or `service` with a static string if doing so causes distinct series to collide onto **the same output labelset**. Overwriting identifying labels causes append errors or corrupted series.

### External Labels

Prometheus `external_labels` are not automatically attached to **internal samples** during local PromQL evaluation. If you write `sum by(cluster)` while `cluster` exists only in `external_labels` for remote write/Alertmanager, attach the label at ingestion or handle it in the cluster model—never rely on a label absent locally.

## 29. HA and Remote Write: Precomputation Can Duplicate Writes

In HA setups, two Prometheus replicas scrape and evaluate recording rules independently:

```text
Prometheus A -> service:http_requests:rate5m{cluster="prod"} -> remote storage
Prometheus B -> service:http_requests:rate5m{cluster="prod"} -> remote storage
```

If the remote backend lacks proper deduplication, samples/series can **double** or conflict depending on labels and timestamps. If `replica` labels differ, the remote backend stores two distinct series unless query-side dedup merges them.

### Special Considerations for Recorded Outputs

- Both replicas evaluate slightly differently due to scrape timing jitter.
- Local Grafana may query one replica, while a global dashboard querying the backend sees both.
- Recorded outputs also ship via **remote_write** like regular metrics, adding backend ingest and retention cost.
- Running the same rule in both **Prometheus and a remote ruler (e.g., Mimir ruler)** risks colliding series with identical names, labels, and timestamps.

**Assign a clear single owner:** do recording rules run on local Prometheus or on a remote ruler? Each has trade-offs in data availability, latency, and HA. Never evaluate identical semantics in multiple rulers without dedup and distinct labels/prefixes.

## 30. Recording Rules Do Not Replace Fixing the Query Plan

Before creating a permanent rule, optimize PromQL first:

1. **Filter early with exact labels**: `{job="api",cluster="prod-hcm"}` instead of scanning all jobs.
2. **Keep windows sized to sampling**: `rate(...[5m])` instead of `[1h]` when fast signals suffice.
3. **Drop unnecessary regexes** and confirm remaining regexes are selective.
4. **Aggregate at the right level**: drop `instance/request_id` when unused.
5. **Fix instrumentation cardinality**: use route templates instead of raw IDs, cap bucket/label combinations.
6. **Increase `step`** on long-range charts when fine density is unneeded.
7. **Verify with `stats=all` / query logs** that optimizations actually reduced work.
8. **Use `max-series`/`max-samples` caps** where supported to guard the server—not as automatic accelerators.

### Example: Same Meaning vs. Changed Scope

```promql
# Reads every series across the cluster
sum(rate(http_requests_total[5m]))

# Only the service and cluster of interest
sum(
  rate(http_requests_total{job="api",cluster="prod-hcm",service="orders"}[5m])
)
```

These two queries **do not share the same scope**, so only compare latency once the optimized query answers the intended business question. Never change a "whole-cluster" requirement into "one service" just to make a benchmark look good.

## 31. Validating Rule Files Before Deployment

A production recording rule needs at least:

```bash
# Check syntax of the rules file.
promtool check rules ./api-rates.rules.yml

# Check Prometheus config referencing rule_files properly.
promtool check config ./prometheus.yml
```

In `prometheus.yml` (illustrative fragment):

```yaml
global:
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/api-rates.rules.yml
```

**These two paths need not match literally:** local test `./api-rates.rules.yml` and in-container `/etc/prometheus/rules/...` must stay synced via deployment/mounts. If the file isn't deployed to the right path, the Rules API won't load it.

### What Does `promtool check rules` Verify?

- YAML schema and PromQL expression parsing.
- Basic record-name and argument validity checks.
- Yet it **does not prove input data exists**, labelsets match reality, cost is low, or outputs match expected production values.

Always pair it with **semantic unit tests**, staging runs, and post-deploy A/B query checks.

## 32. Unit-Testing Recording Rules with `promtool test rules`

Using `api-rates.rules.yml` from Section 10, create a test fixture in your **lab directory** (this lesson creates no external files beyond your workspace setup):

```yaml
# api-rates.test.yml
rule_files:
  - api-rates.rules.yml

evaluation_interval: 1m
fuzzy_compare: true

tests:
  - name: service-rate-and-5xx-ratio
    interval: 1m
    input_series:
      # Replica A: 60 successful requests/minute.
      - series: 'http_requests_total{job="api",cluster="prod",service="orders",instance="a",code="200"}'
        values: '0+60x10'
      # Replica A: 6 bad requests/minute.
      - series: 'http_requests_total{job="api",cluster="prod",service="orders",instance="a",code="500"}'
        values: '0+6x10'
      # Replica B: 30 successful requests/minute.
      - series: 'http_requests_total{job="api",cluster="prod",service="orders",instance="b",code="200"}'
        values: '0+30x10'

    promql_expr_test:
      - expr: 'service:http_requests:rate5m'
        eval_time: 6m
        exp_samples:
          - labels: 'service:http_requests:rate5m{cluster="prod",service="orders"}'
            value: 1.6

      - expr: 'service:http_requests_5xx:rate5m'
        eval_time: 6m
        exp_samples:
          - labels: 'service:http_requests_5xx:rate5m{cluster="prod",service="orders"}'
            value: 0.1

      - expr: 'service:http_requests_5xx_per_requests:ratio_rate5m'
        eval_time: 6m
        exp_samples:
          - labels: 'service:http_requests_5xx_per_requests:ratio_rate5m{cluster="prod",service="orders"}'
            value: 0.0625
```

Fixture samples increment every **1 minute**:

```text
Requests A-good: 60/min = 1.0 request/s
Requests A-bad:   6/min = 0.1 request/s
Requests B-good: 30/min = 0.5 request/s
Total = 1.0 + 0.1 + 0.5 = 1.6 requests/s
Bad   = 0.1 requests/s
Ratio = 0.1 / 1.6 = 0.0625 = 6.25%
```

Run inside the lab directory holding both rules and test files:

```bash
promtool check rules api-rates.rules.yml
promtool test rules api-rates.test.yml
```

**QA note:** unit tests prove the formula, output names, and labels on synthetic data. They do not benchmark runtime cost, concurrency, or ingestion lag. Real test suites should also cover Counter resets, zero traffic, missing numerators, missing targets, multiple clusters, and sudden traffic spikes.

### Watch Out When Changing Group Interval

Illustrative `api-rates.rules.yml` sets group interval `30s`, while test fixture inputs step every 1 minute. Prometheus may evaluate intermediate slots; at `eval_time=6m` sufficient samples exist in the 5-minute window. Never write unit tests assuming rules only execute at input-sample timestamps.

## 33. A/B Benchmarking Before Switching Dashboards

### A. Raw Baseline

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="api"}[5m])
)
```

### B. Recorded Query

```promql
service:http_requests:rate5m
```

Compare through the Prometheus HTTP API at the **exact same evaluation timestamp** aligned with a recording cycle:

```bash
# Replace time=... with a timestamp where the rule wrote a sample and raw data is retained.
curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (cluster,service) (rate(http_requests_total{job="api"}[5m]))' \
  --data-urlencode 'time=2026-12-06T00:00:00Z' \
  --data-urlencode 'stats=all'

curl -fsSG 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=service:http_requests:rate5m' \
  --data-urlencode 'time=2026-12-06T00:00:00Z' \
  --data-urlencode 'stats=all'
```

**This timestamp is illustrative** and does not guarantee lab/production samples exist at that moment. Pick a timestamp where the recording rule ran, and compare identical labelsets and output types. Small differences from late scrapes, slot alignment, or rule offsets can be normal.

### Track at Least Five Metric Groups

| Indicator | Before | After | Evaluation question |
| --- | --- | --- | --- |
| Query response p50/p95 | Measure | Measure | Did caller latency drop? |
| Samples read / query | Measure | Measure | Did evaluator input shrink? |
| Returned series count | Measure | Measure | Are scope and labels preserved? |
| Rule group eval duration + missed | N/A | Measure | Did precomputation overload rules? |
| TSDB head series/WAL/disk | Baseline | Measure across cycles | What is the new storage cost? |

### Do Not Test Only One Timestamp

Test across multiple scenarios: normal load, peak traffic, deploys/Counter resets, idle/zero traffic, and network/scrape gaps. Warm up both paths rather than comparing a cold raw query against a warm recorded query.

## 34. Semantic Output Diff Instead of Latency Alone

At an aligned timestamp, run:

```promql
abs(
  sum by (cluster, service) (
    rate(http_requests_total{job="api"}[5m])
  )
  -
  service:http_requests:rate5m
)
```

The result is the **absolute deviation** at query time where both vectors match on `cluster/service`. Non-zero values can happen if the recorded output is slightly older than the raw evaluation timestamp.

### When Is Deviation Alarming?

- A service present in raw data disappears from recorded output.
- Recording output carries wrong labels or merges tenants/clusters.
- Recorded output reads 0 while raw stays high due to source/counter bugs.
- Deviation persists across multiple intervals rather than one transient spike.
- Raw ratio and recorded ratio diverge beyond tolerance during steady traffic.

### Guard Against Accidental Division by Zero

```promql
# Apply only where raw rate > 0 to compute relative %.
(
  abs(
    sum by (cluster,service) (rate(http_requests_total{job="api"}[5m]))
    - service:http_requests:rate5m
  )
  /
  sum by (cluster,service) (rate(http_requests_total{job="api"}[5m]))
)
and on (cluster, service)
(
  sum by (cluster,service) (rate(http_requests_total{job="api"}[5m])) > 0
)
```

Never rely on relative error alone at very low traffic. When the denominator nears 0, tiny absolute differences turn into huge percentages. Inspect **request counts, absolute diff, timestamps, and label coverage** together.

## 35. Staged Rollout with Rollback Capability

```mermaid
flowchart TD
    A["Inventory repeated queries and cost baselines"] --> B["Design contract: output labels, unit, window"]
    B --> C["promtool check rules + unit tests"]
    C --> D["Deploy rule to staging / canary"]
    D --> E["Check rule health and measure TSDB/cardinality"]
    E --> F["Compare raw vs. recorded across timestamps + scenarios"]
    F --> G{"Semantics and cost meet criteria?"}
    G -->|No| H["Roll back rule/consumers to source of truth"]
    G -->|Yes| I["Gradually switch Grafana/alerts to recorded metric"]
    I --> J["Monitor freshness/evaluation + record owner"]
```

### Step 1 — Design Before Coding

Document: source expression, consumers, expected labels, units, error thresholds, max output series, group interval, and Prometheus instance owner.

### Step 2 — Static and Semantic Testing

Run `promtool check rules` and `promtool test rules`, not just YAML linting. Test Counter resets and label aggregation explicitly.

### Step 3 — Staging / Canary

Deploy where production paging is unaffected; measure query cost, rule group duration, and TSDB output.

### Step 4 — Controlled Load / Reload

Reference the rule file in `rule_files`. Reload via **SIGHUP** or HTTP `POST /-/reload` when `--web.enable-lifecycle` is enabled and admin access is authorized. Never turn on lifecycle endpoints just for a lab, and never reload production without authorization.

### Step 5 — Migrate Consumers Incrementally

Switch one panel and compare results; then switch panel groups; finally evaluate alerts. Availability/SLO alerts need careful QA for detection delay and missing data.

### Step 6 — Maintain Runbook and Rollback

If the rule breaks, consumers can temporarily revert to the raw query; yet if the raw query is extremely heavy, falling back can **overload Prometheus**. Design rollbacks with concurrency/step/range guards prioritizing critical consumers.

## 36. Monitoring Rules in Prometheus UI and API

### Checking Definitions and Status

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules'
```

In Prometheus UI, open **Status → Rules**: inspect rule group, last evaluation, health/errors, duration, and outputs. Exact API JSON fields can vary by version, so verify client schema parsing.

### Checking Output Metrics

```promql
service:http_requests:rate5m

count by (cluster) (service:http_requests:rate5m)

time() - timestamp(service:http_requests:rate5m)
```

If `count by (cluster)` jumps from 10 to 10,000 series after a deploy, suspect unexpected service/tenant labels or altered group aggregation. Never assume every new output series is benign.

### Monitor the Rule Evaluator Externally Where Possible

If Prometheus goes down, **self-monitoring rules stop evaluating too**. For critical alerts, maintain independent HA/meta-monitoring to detect evaluator loss rather than waiting for recorded output to go stale inside a dead server.

## 37. Performance Issues After Adding Rules

| Symptom | Possible cause | How to diagnose |
| --- | --- | --- |
| Dashboards faster, yet Prometheus CPU rises | Evaluation runs too often or too many rules added | Compare query traffic vs. rule eval durations |
| Rule eval duration exceeds interval | Expr scans too many series or heavy subqueries | `stats=all`, rule groups, missed iterations |
| TSDB head series jumps | Derived series nearly match input, kept too many labels | `count(recorded_metric)`, label cardinality |
| WAL/disk grows post-rollout | Writing thousands of derived series every interval | Head/WAL storage and ingest metrics |
| Strange labels on a metric | Group labels overwritten or `without` kept new label | Inspect output labelset |
| SLO alert stays silent | Recorded ratio empty/NaN or rules failing | Test numerator, denominator, rule health |
| Cluster error ratio wrong on roll-up | `avg(ratio)` instead of total bad / total requests | Compare against raw truth |
| Cluster p95 wrong | Averaged p95s or dropped `le` | Record bucket rates/histograms properly |
| Dashboard lacks historical data | New rule has no backfill | Adjust panel across cutover or plan backfill |
| Recorded data lags 1–2 minutes | Interval/offset or eval delay | Inspect timestamps, group schedule, source lag |
| Rule output vanishes due to `limit` | Series exceeded `limit`, output discarded | Rules API, evaluation failures, cardinality |
| Duplicate alerts under HA | Two recording evaluators / Alertmanagers lacking dedup | External labels, recording owner, routing |
| Rule exists in Grafana yet missing in Prometheus | Likely a Grafana-managed rule, not a Prometheus recording rule | Check rule type / source of truth |

### Do Not Equate Grafana-Managed Rules with Prometheus Recording Rules

Grafana can consume recording metrics produced by Prometheus, and also features its own alerting/recording system in some versions. In this lesson, **the Prometheus rule manager is the owner and outputs are Prometheus TSDB time series**. Never assume creating a rule in Grafana automatically runs Prometheus `rule_files`.

## 38. Rule Selection Scenario: Service Overview vs. Route Drilldown

A team has:

```text
10 services × 20 instances × 50 routes × 5 methods × 6 codes
= 300,000 raw Counter labelsets (hypothetical maximum)

6 Grafana dashboards, 8 panels each
=> 48 panels needing total requests/s and 5xx ratio

Refresh every 30s
=> up to 96 panel requests/minute for those 48 panels
   (excluding time-range queries, retries, and alerts)
```

### Option A: Record All 300,000 `rate5m` Series

Pros: preserves every dimension for drilldown. Cons: every evaluation writes ~300,000 derived samples, inflating WAL/TSDB, retention, and CPU even when no dashboard is open. **Usually unsuitable** when consumers only need service totals.

### Option B: Record Service-Level Total + 5xx Numerator

```text
10 total-rate series
10 5xx-rate series (when error series exist)
= ~20 derived series per cluster in this scenario
```

Pros: ideal for overviews/SLOs, tiny series count, fast dashboards. Cons: `route` and `instance` are absent from output.

### Option C: Add Per-Route Rates Only If Needed

```text
10 services × 50 routes = 500 series for one per-route calculation
```

Fits if many drilldown panels truly repeat the same expression. For occasional route debugging, querying raw data filtered to one `route` is cheaper than writing 500 series every 30s continuously.

### Evidence-Based Choice

Start with **Option B** and benchmark. If route-level dashboards genuinely drive heavy load, evaluate **Option C**. Never pick **Option A** just to precompute everything. **This is a scenario-based recommendation**, not an absolute rule for all Prometheus deployments.

## 39. Practice Exercises and Answers

### Exercise 1 — Why Can Recording Rules Speed Up Dashboards?

**Problem:** Five panels all run the same aggregate expression across many Counter series.

**Answer:** A rule periodically saves the precomputed result as a new time series. Panels query the compact output instead of recalculating `rate/sum` repeatedly. However, the rule still incurs evaluation and storage costs.

### Exercise 2 — Query Run Once a Month

**Problem:** A query takes 200ms and runs once a month. Should you create a 30s recording rule?

**Answer:** Usually no; the rule evaluates ~2,880 times/day with zero viewers. Run it directly on demand instead.

### Exercise 3 — `rate` and `sum`

**Problem:** Why is `sum(rate(counter[5m]))` safer than "sum Counters then take rate"?

**Answer:** `rate` must detect resets per individual Counter instance before summing. Aggregating first can mask resets.

### Exercise 4 — Example Cardinality

**Problem:** 10 services, 20 replicas, 50 routes, 5 methods, 6 codes. Maximum combinations?

**Answer:** `10×20×50×5×6 = 300,000` series if all combinations occur.

### Exercise 5 — How Many Series Does Service-Level Recording Produce?

**Problem:** Same scenario, aggregated by `cluster,service` for one cluster.

**Answer:** At most ~**10 derived series per recording metric**, assuming all 10 services have populated samples.

### Exercise 6 — Filtering Route After Aggregating?

**Problem:** Output keeps only `cluster,service`. Can you query `{route="/orders"}`?

**Answer:** No; `route` was dropped from output. Keep `route` in a separate recording tier or query raw data.

### Exercise 7 — Correct Error Ratio

**Problem:** Replica A has 1/100 errors; replica B has 2/10 errors. Service error ratio?

**Answer:** `(1+2)/(100+10) = 3/110 ≈ 2.727%`, not `(1%+20%)/2`.

### Exercise 8 — Rate/s vs. Counter Total

**Problem:** `service:http_requests:rate5m = 120`. Does that mean 120 requests in 5 minutes?

**Answer:** No. Unit is **average requests/second** over the 5-minute window. For a 5-minute count, use `increase` on the raw Counter (noting extrapolation) rather than blindly multiplying everywhere.

### Exercise 9 — Why Not `rate(recording_rate[5m])`?

**Answer:** A recorded rate is a **gauge-like derived metric**, not a monotonically increasing Counter. Applying `rate` to it does not mean requests/s and can return negative numbers or spikes when traffic falls.

### Exercise 10 — Two Dependent Groups

**Problem:** Group A writes numerator/denominator; Group B reads and divides them at the same interval.

**Answer:** Evaluation order across groups is not guaranteed. For same-slot dependencies, place rules sequentially inside one group or explicitly manage offsets/lag.

### Exercise 11 — Evaluation Interval 5s, Rule Duration 8s

**Answer:** The group can miss scheduled evaluations and leave gaps. Measure missed iterations and optimize or lengthen the interval as freshness permits.

### Exercise 12 — Classic Histograms

**Problem:** You want to record buckets so Grafana can compute p95. Which label must remain?

**Answer:** **`le`** along with desired grouping dimensions, e.g. `sum by(cluster,service,le)(rate(_bucket[5m]))`. Never average p95s.

### Exercise 13 — Native Histograms

**Problem:** Can you run `sum(rate(native_histogram[5m]))` and record the output?

**Answer:** Yes on supporting versions with compatible histogram samples. Check query warnings, sample types, and storage cost; recording does not turn it into a float.

### Exercise 14 — Querying `now` vs. Recorded Time

**Problem:** Rule wrote at 12:00:00; dashboard queries at 12:00:20.

**Answer:** Recorded output reflects data computed at 12:00:00 and thus differs slightly from a raw query at 12:00:20. Compare at aligned evaluation timestamps.

### Exercise 15 — `limit: 1000`

**Problem:** A rule generates 1,200 series.

**Answer:** Prometheus can discard **all output from that rule** and record an evaluation error instead of keeping the first 1,000 series like pagination.

### Exercise 16 — No Data Numerator

**Problem:** Denominator has series, while `5xx` numerator is absent. Ratio is empty.

**Answer:** The error Counter may not be pre-initialized or the metric was dropped. Never assume a 0 error rate; verify instrumentation and monitor missing data before considering a zero fallback.

### Exercise 17 — SLO Burn Rate

**Problem:** 99.9% SLO, 0.6% bad ratio over 5m. Burn rate?

**Answer:** `0.006/0.001 = 6x`. This does not mean 6% of the entire period's error budget is gone.

### Exercise 18 — Prometheus HA

**Problem:** Two Prometheus replicas both evaluate recording rules and remote write the same metric.

**Answer:** Review labels, deduplication, and backend query semantics. It can produce duplicate series/outputs or collisions; define single ownership/evaluator and an HA dedup strategy.

### Exercise 19 — Unit-Test Rate Calculation

**Problem:** A-good=60/min, A-bad=6/min, B-good=30/min for the same service. Compute total, bad, and ratio.

**Answer:** Total `1.6 req/s`, bad `0.1 req/s`, ratio `0.0625 = 6.25%`.

### Exercise 20 — Evaluating ROI

**Problem:** Recording cut p95 query latency yet doubled TSDB cardinality and increased missed evaluations.

**Answer:** Not yet a success. Re-examine benefiting consumers, redesign labels/interval, review TSDB and alert reliability, and consider rolling back.

## 40. Checklist Before Adopting a Recording Rule

1. Is the candidate query run **repeatedly**, not ad hoc?
2. Do you have **baseline latency and samples-read measurements**, not guesses based on expression length?
3. Are all consumers identified: panels, alerts, APIs, SLOs?
4. Have you already tried optimizing the raw query before materializing a new metric?
5. Does it substantially cut series/aggregation work, or does output nearly equal raw input?
6. Is the output unit explicit (requests/s, seconds, 0–1 ratio, bytes, etc.)?
7. Does the metric name follow conventions reflecting level, source, and operations?
8. Are `cluster,service,tenant,route` retained/dropped under an **intentional contract**?
9. Is there any risk of wrongly merging data across jobs, clusters, or tenants?
10. Do Counters apply `rate` **before** `sum` to handle resets?
11. Are ratios computed by summing numerator and denominator before dividing, never `avg(ratios)`?
12. When roll-ups are needed, are additive components preserved rather than only a ratio?
13. Do classic histograms keep `le` and record bucket rates instead of averaging p95s?
14. Are native histograms supported by Prometheus, backends, and clients, with warnings checked?
15. Are Summary quantiles handled within their aggregation limits?
16. Have you kept `[5m]` distinct from recording `interval` and dashboard `step`?
17. Do freshness requirements tolerate one rule-evaluation interval of lag?
18. Can you distinguish a fresh recorded timestamp from **whether raw source data is actually fresh**?
19. Have you checked No Data, zero traffic, and missing-numerator behavior?
20. Avoided zero fallbacks that mask exporter/scrape/relabel failures?
21. Are dependencies between rules ordered sequentially inside the same group?
22. Does group duration stay comfortably below `interval` under peak load?
23. Are `prometheus_rule_group_iterations_missed_total` and evaluation failures monitored?
24. Is `limit` sized safely, understanding exceeding it discards all output?
25. Is `query_offset` used only when justified by measured ingest lag and acceptable delay?
26. Avoided duplicate series/HA collisions across local and remote rulers?
27. Measured TSDB series/WAL/block/remote-write costs post-rollout?
28. Accounted for the fact that recorded output only has **history from rule creation onward**?
29. Ran `promtool check rules` and `promtool test rules`?
30. Do unit tests cover Counter resets, label scopes, zero traffic, gaps, and sample types?
31. Benchmarked with identical query, time range, step, cache warmth, and label comparisons?
32. Performed A/B comparison of raw vs. recorded **values**, not just speed?
33. Canary-deployed before switching production alerts?
34. Checked alert behavior if recorded output goes empty or the evaluator goes down?
35. Assigned owner, source of truth, review, rollback, and change record?
36. When retiring a recording rule, identified every dependent consumer?
37. Avoided having both Grafana and Prometheus manage rules without clear ownership?
38. Verified query stats and feature flags against your exact **Prometheus version**?
39. Maintained an external meta-monitoring dashboard **outside** the primary Prometheus?
40. Verified **net positive benefit** factoring in evaluation, storage, freshness, and reliability?

## 41. Summary: Choosing Recording Rules by Net Benefit

A recording rule is **a scheduled calculation saved as a new metric**. It shines when many Grafana dashboards or alerts repeat the same expensive PromQL across large series counts. Yet cost does not vanish: Prometheus shifts work into **periodic evaluation and additional TSDB sample writes**.

Prefer expressions with high reuse, large input cardinality but compact output, clear units/labels, and tolerance for **one evaluation interval of lag**. Preserve **`rate` before `sum`**, **sum numerator/denominator before dividing**, **preserve histogram buckets/native histograms for quantiles**, and **never merge away tenant isolation or key investigation dimensions**.

Validate deployments via **before–after measurements**: query latency, samples read, rule duration, missed evaluations, TSDB overhead, data completeness, and semantic correctness. Only when all of these pass together is a recording rule a true performance win rather than a hidden cost center.

### Official References

- [Prometheus — Defining recording rules: group, interval, record, expr, limit, query_offset, and missed evaluations](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Best practices: recording rule naming and aggregation](https://prometheus.io/docs/practices/rules/)
- [Prometheus — Query functions: rate, increase, histogram_quantile, histogram_sum/count](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — Native histogram specifications](https://prometheus.io/docs/specs/native_histograms/)
- [Prometheus — Querying basics: evaluation time, staleness, subqueries](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Operators: by/without aggregations and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — HTTP API: instant/range query and stats=all](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
- [Prometheus — Promtool commands and flags](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus — TSDB storage, retention, and recording output cost](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Configuration and rule_files](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Feature flags: concurrent rule evaluation](https://prometheus.io/docs/prometheus/latest/feature_flags/)
- [Prometheus — Management API and lifecycle reload](https://prometheus.io/docs/prometheus/latest/management_api/)

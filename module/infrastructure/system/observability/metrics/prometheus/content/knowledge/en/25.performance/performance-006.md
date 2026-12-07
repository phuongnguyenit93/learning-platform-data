# Cost of Long-Window Queries, Broad Matchers, and Nested Subqueries

A Prometheus dashboard runs fine at **15 minutes**, yet begins timing out when switched to **30 days**. At the same time, an engineer runs an expression with selector **{job=~".+"}**, another team tests **nested subqueries** to get a p95 of rates, and an alerting rule starts missing iterations. All three issues can force the query engine to evaluate far more **time series, samples, and evaluation steps** than expected, even if the final output returns a single number.

This lesson belongs to the **Performance** chapter in the **OBSERVABILITY_METRICS_PROMETHEUS** module: operating Prometheus from scrape/discovery/relabeling, label design, PromQL, recording/alerting rules, and TSDB through Grafana and cardinality management. The focus here is **the cost of long-window queries, broad label matchers, and nested subqueries**—how to estimate, measure with real data, and optimize **without changing metric semantics**.

**Learning Objectives**

1. Distinguish **input series count**, **raw samples in range**, **evaluation steps**, **peak samples in memory**, and **response size**.
2. Estimate workload magnitude for **range selectors [5m]**, **[1d]**, **[30d]**, along with **query_range step=15s/1m**.
3. Understand why broad, negative, or regex matchers pull in many series even when the final result is just **sum(...)**.
4. Analyze subqueries **[range:resolution]** and nested subqueries; distinguish rough estimation models from actual measured engine costs.
5. Optimize by narrowing labels/metric names/time windows/steps, removing unnecessary subqueries, considering recording rules, and using query frontend/caching.
6. Safely use **/api/v1/query**, **/api/v1/query_range**, query logs, query statistics, and (when enabled in supported versions) query-cost estimation.
7. Build runbooks, monitor query/rule failures, and manage timeouts, concurrency, and sample limits.
8. Solve cost-calculation exercises and select fixes that preserve correctness, SLOs, Counter resets, and tenant isolation labels.

## 1. Mental Model: From Selector to CPU, Memory, and I/O

### 1.1. What Steps Must the Query Engine Execute?

Consider:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
~~~

A conceptual execution flow:

~~~mermaid
flowchart TD
  A["API / Grafana: PromQL and time/step"] --> B["Parse + type-check + build execution plan"]
  B --> C["Index: locate series matching metric + label matchers"]
  C --> D["TSDB blocks / head / remote: fetch required samples"]
  D --> E["rate: compute per Counter series at evaluation timestamps"]
  E --> F["sum by(service): aggregate results"]
  F --> G["Vector/Matrix returned via HTTP API"]
  G --> H["Grafana transforms + render"]
~~~

An expression can **return a single series** yet still have to read hundreds of thousands of Counter series to sum them. A dashboard with many fast-refreshing panels multiplies **call frequency**, making the query engine contend for CPU/I/O against scraping, rule evaluation, and other users.

### 1.2. Six Quantities Not to Conflate

| Quantity | Symbol | Example | Primary impact |
|---|---|---|---|
| Series matching selector | **S** | 50,000 Counter series | Index expansion, storage reads, RAM |
| Duration in range selector | **W** | [5m] or [1d] | Potential raw samples per series |
| Actual scrape interval | **s** | 15 seconds | Raw sample density |
| Range query evaluation timestamps | **E** | 721 steps/6h, step=30s | Number of times expression produces values |
| Inner resolution of subquery | **r** | [1h:15s] | Child evaluations, intermediate points |
| Output size | **O** | `sum by service` → 20 series | Response size, network/render |

**S does not equal O.** Summing 50,000 input series can yield O=1; the engine still evaluates those input elements. Conversely, grouping down to every pod can make O approach S.

### 1.3. Sample Count Model for One Window

Assume metrics are scraped steadily **every s seconds** with no missing samples, and the query has range **W seconds**. Approximate sample positions per series in one window:

\[
P(W,s)\approx W/s
\]

Potential raw sample positions across **S** series:

\[
N_{\text{window}}\approx S\times W/s
\]

This is an **order-of-magnitude estimate**: PromQL range selector boundaries, scrape/query offsets, scrape jitter, missed scrapes, native histograms, chunk boundaries, and retention alter the exact number. Start/end alignment alone can shift counts by one sample per series. Never use this formula to promise exact CPU or RAM levels.

### 1.4. An Instant Query Can Still Be Very Expensive

~~~promql
sum(rate(http_requests_total{environment="production"}[30d]))
~~~

is an **instant-vector expression**, yet at evaluation timestamp T, each matched Counter may supply samples across **30 days**. "Instant" only means the expression evaluates at **one timestamp**, not that the engine reads a single sample.

A broad query:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

is cheaper than `[30d]` per series, yet still heavy if matched series S is huge. Control **both S and W**, not just one parameter.

### 1.5. `query_range` Adds Another Evaluation Dimension

HTTP API:

~~~text
GET /api/v1/query_range
start = 12:00
end   = 18:00
step  = 30s
~~~

produces an ideal timestamp count:

\[
E=\left\lfloor\frac{end-start}{step}\right\rfloor+1
\]

For **6 hours** with **step 30 seconds**:

~~~text
E = floor(21600/30)+1 = 721
~~~

A range query evaluates the expression at 721 timestamps rather than evaluating once and plotting 720 copies. Still, adjacent windows typically **overlap**, and Prometheus can reuse fetched data/chunks; **never claim I/O or wall time equals 721× an independent Instant query**.

### 1.6. Distinguishing "Logical Samples" from Storage Reads

Across many evaluation steps, one raw sample can participate in **many `rate()` windows**. For example, `step=15s` with `window=5m` causes consecutive windows to overlap almost entirely.

Distinguish these terms:

- **Logical sample consumption**: samples referenced in each evaluation/window; a single sample can be counted multiple times.
- **Samples read by evaluator**: new samples read while scanning; subsequent steps may only fetch the newly entered tail of the window.
- **Physical TSDB I/O**: actual bytes/chunks read from disk or remote backend; differs from samples read due to caches, mmap, compression, and chunk decoding.
- **Peak samples in memory**: peak samples held in memory during engine execution, tied to limits and query plan.

These figures **are not interchangeable**. Current Prometheus query statistics separate several of these metrics; exact availability depends on feature flags and version.

### 1.7. Native Histograms Do Not Have Float-Sample Cost

Classic Histograms use multiple float series (`_bucket{le=...}`, `_sum`, `_count`). A native histogram can be a single series, yet each sample holds buckets and metadata far more complex than a float.

Thus **fewer series does not guarantee linearly lower CPU/sample cost**. Measure query stats/peak memory and verify whether the backend supports native histograms. The `S×W/s` formulas in this lesson primarily give rough estimates for **float samples**, not histogram benchmarks.

### 1.8. Small JSON Output Does Not Mean a Cheap Query

A response:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {"metric": {}, "value": [1735732800, "1234"]}
    ]
  }
}
~~~

contains **one output sample**, yet computing `1234` requests/s may have forced the engine to scan millions of raw Counter samples. Passing **limit=1** to the API does not make an aggregate evaluate only 1 input series either; it caps response series, not scan budget.

## 2. Long Windows: Where Does Cost Escalate?

### 2.1. Estimating One Instant Rate Across Window Sizes

Assume:

~~~text
S = 50,000 matched Counter series
s = 15s scrape interval
No missing samples, no schema churn
~~~

Estimated table (counting each sample slot as one float sample):

| Range selector | W (seconds) | Approx. samples/series | Total sample positions across 50k series |
|---|---:|---:|---:|
| **[1m]** | 60 | 4 | **200,000** |
| **[5m]** | 300 | 20 | **1,000,000** |
| **[1h]** | 3,600 | 240 | **12 million** |
| **[1d]** | 86,400 | 5,760 | **288 million** |
| **[7d]** | 604,800 | 40,320 | **2.016 billion** |
| **[30d]** | 2,592,000 | 172,800 | **8.64 billion** |

These are **potential sample positions** before considering retention, uptime, index selectivity, caches, chunks, or query engine optimizations. They are **not** a prediction of simultaneous memory usage, physical bytes read, or CPU seconds.

Even if the final **sum(rate(...))** returns a single scalar-like vector, `[30d]` still spans a massive input dataset when S=50,000.

### 2.2. `[30d]` Differs from "Graphing 30 Days"

Two queries answer two different questions:

~~~promql
sum(rate(http_requests_total[30d]))
~~~

computes the **30-day average rate at a single T**, which can be very expensive.

~~~promql
sum(rate(http_requests_total[5m]))
~~~

called via **query_range over 30 days, step=1h**, yields a series of **5-minute rates sampled every hour**. It is not a full 30-day average, and the 5-minute windows leave unmeasured gaps between hours. Still, per-evaluation rate work is lighter than `[30d]`, in exchange for evaluating many T points.

**Never swap these two queries** just to reduce CPU; confirm whether the business needs a full-period rate or trend points.

### 2.3. Historical Data May Span Many Blocks

Prometheus TSDB keeps recent data in head/WAL and older data in compacted blocks. A recent 5-minute query hits hot memory/recent data, whereas 30 days touches many blocks, indexes, postings, and chunks—increasing lookup, decompression, and I/O/cache pressure.

With remote read or long-term storage, long queries can trigger **network fanout** and latency from object storage, networking, and replication. Never assume local Prometheus performance matches Thanos, Mimir, or managed services.

### 2.4. Retention Does Not Guarantee Complete Samples

A `[30d]` query under 15-day retention can still return numbers from the surviving 15 days (if functions find enough samples), **without proving it represents a full 30 days**. If selectors find no valid samples, the result is empty; if metric labels changed across deploys, historical series sets shift as well.

For monthly reports and long-term SLOs, verify retention sufficiency, Counter resets, missing data, and schema changes before optimizing query cost.

### 2.5. `rate` and `increase` Over Very Long Windows

~~~promql
sum by (service) (
  rate(http_requests_total[30d])
)
~~~

returns **average rate/second** across a long span, smoothing out short incidents.

~~~promql
sum by (service) (
  increase(http_requests_total[30d])
)
~~~

returns **estimated Counter increase** over 30 days (with reset/extrapolation handling), yet does not magically make the query cheaper; it still needs Counter series across the full long window.

Prometheus recommends **rate before sum** on Counters so each series reset is detected independently:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

Never compute `rate` of an aggregated Counter sum if that hides per-instance restarts. **Performance optimization must never break reset semantics.**

### 2.6. Full-Period Ratio vs. Average of Short Ratios

Example:

~~~text
Hour A: 10 requests, 2 errors -> 20%
Hour B: 990 requests, 9 errors -> 0.91%
~~~

Unweighted average of the two ratios:

~~~text
(20% + 0.91%)/2 ≈ 10.45%
~~~

True error ratio across all 1,000 requests:

~~~text
(2+9)/(10+990) = 11/1000 = 1.1%
~~~

Never "optimize" a monthly SLO query into **avg_over_time(error_ratio_recorded[30d])** when the SLO is defined as total bad/total requests and traffic varies across windows. Record numerator/denominator Counter rates or increases so they can be weighted properly, or design recording rules preserving components for weighted ratios.

### 2.7. 30-Day `query_range` with a Very Fine Step

Over a 30-day span from **start** to **end**:

| Step | Approx. evaluation instants |
|---|---:|
| **15s** | **172,801** |
| **1m** | **43,201** |
| **5m** | **8,641** |
| **1h** | **721** |

Values include both endpoints when evenly divisible. On the same expression, `step=15s` produces **240×** as many timestamps as `step=1h` (`172,801 / 721 ≈ 239.7`). Cost does not scale strictly linearly due to caches, overlap, engine planning, and data shapes, yet that difference in point counts **matters greatly** for CPU, network, and rendering.

### 2.8. Do Not Choose `step` Just to Make a Graph Pretty

`step=1h` on a 30-day panel works for capacity trends, yet cannot diagnose a 2-minute spike when each hour only samples a 5-minute rate. Changing `step` trades **cost** against **the temporal resolution required by the question**.

Proper workflow:

1. State the goal: long-term reporting or minute-level incident debugging?
2. Pick the appropriate time range.
3. Pick the largest step that preserves required resolution.
4. Pick a rate window fitting the scrape interval and acceptable smoothing.
5. Verify data accuracy and quality, then measure stats/cost.

### 2.9. Prefer True Totals Over Fetching an Entire Graph

If you need **total requests in one day**, an instant query:

~~~promql
sum(increase(http_requests_total{
  service="checkout", environment="production"
}[1d]))
~~~

answers "estimated requests in the 24h ending at T" (assuming accurate Counters and complete data). There is no need to call `query_range` every 15 seconds for 24 hours and sum rates client-side without proper unit/time scaling.

If you need **requests for a fixed calendar day**, set **evaluation timestamp T at the end of that day in the target timezone**, accounting for boundaries, offsets, and late data; do not loosely treat "1d before now" as local yesterday.

### 2.10. When Long Windows Cannot Be Avoided

Tasks like 30-day reports, retention audits, capacity planning, and SLO error budgets genuinely need long history. Instead of corrupting semantics:

- Narrow **job/service/tenant/cluster** labels.
- Choose sensible query steps and time ranges.
- Use historical storage/aggregation backends built for that workload.
- Consider recording rules keeping **numerator/denominator and labels sufficient for re-aggregation**, with a backfill plan if needed.
- Schedule heavy reports off-peak with explicit timeouts/budgets and cost tracking.
- Never run ad hoc multi-GB queries against shared production Prometheus unvetted.

## 3. Broad Matchers: Few PromQL Characters, Many Series

### 3.1. Label Matcher Operators

PromQL supports:

| Operator | Meaning | Example |
|---|---|---|
| **=** | Exact equality | `job="checkout"` |
| **!=** | Inequality | `environment!="staging"` |
| **=~** | Full-string regex match | `job=~"checkout|payments"` |
| **!~** | Negative regex match | `route!~"/health|/ready"` |

PromQL regex label matchers are **full-string anchored** (behaving as if wrapped in `^` and `$`) and use Prometheus/RE2 syntax. To match a substring, use e.g. **service=~".*pay.*"**, noting this can match more broadly than expected.

A regex is not always slower than equality in every case: the engine/index optimizes simple matchers. **Actual matched cardinality and query stats** matter more than a blanket "regex is always slow" rule.

### 3.2. Specifying Exact Metric Names Helps Narrow the Index

A selector with an explicit metric name:

~~~promql
http_requests_total{
  job="checkout",
  environment="production"
}
~~~

usually matches far fewer series than a generic selector:

~~~promql
{__name__=~".+",environment="production"}
~~~

The second selector can hit **every non-empty metric name** in production. In environments running node exporter, kube-state-metrics, apps, databases, and Prometheus self-monitoring, matched series can explode.

**Never use a broad `__name__` matcher to grab "metrics I care about" when you already know the metric name.**

### 3.3. Regex `.*` Can Make a Matcher Filter Nothing

Example:

~~~promql
http_requests_total{
  job=~".*"
}
~~~

Regex **.\*** matches the empty string; thus the matcher also selects series **lacking a `job` label** (since missing labels evaluate as empty string during matching). In effect it does not narrow `job` at all.

~~~promql
http_requests_total{
  environment!="staging"
}
~~~

negative matchers also match series **missing the `environment` label**. To target production explicitly, use:

~~~promql
http_requests_total{
  environment="production"
}
~~~

or a regex enumerating verified values.

### 3.4. PromQL Rejects Selectors Composed Solely of Empty-Matching Regexes

A selector like:

~~~promql
{job=~".*"}
~~~

is rejected when every matcher can match an empty string and no metric name or non-empty matcher is specified. PromQL requires vector selectors to specify a metric name or at least one matcher **that cannot match the empty string**, preventing syntactically unbounded scans.

However:

~~~promql
http_requests_total{job=~".*"}
~~~

is syntactically valid due to the metric name, yet can still match massive series counts. **"Syntactically valid" does not mean "efficient or properly scoped."**

### 3.5. Adding Exact Equality Labels Can Shrink Series by Orders of Magnitude

Suppose **http_requests_total** has:

~~~text
environment: 3 values
cluster:     10 values
service:     200 values
instance:    5000 values total
route:       100 possible values
status:      5 values
~~~

Not every combination exists. A bare query:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

may have to read every series of the metric. When you only need production checkout in one cluster:

~~~promql
sum(rate(http_requests_total{
  environment="production",
  cluster="vn-a",
  service="checkout"
}[5m]))
~~~

the matched set can shrink dramatically. Verify with **count** and actual index statistics rather than assuming the Cartesian product gives exact series counts.

### 3.6. Counting Selector Output Before Running Expensive Queries

A lighter check than a multi-day rate (still requiring index/series evaluation):

~~~promql
count(
  http_requests_total{
    environment="production",
    service="checkout"
  }
)
~~~

And grouped:

~~~promql
count by (job, service) (
  http_requests_total{
    environment="production"
  }
)
~~~

This counts **series present at evaluation time**, not all series that ever existed across 30 days. Under churn, changing pod labels, or stale series, historical series count can be much higher. `count` over an overly wide selector still has cost; test on narrow scopes and use index/cardinality tooling when needed.

### 3.7. Regexes on `route` Labels Are Hard to Control

Risky:

~~~promql
http_requests_total{
  route=~".*/.*"
}
~~~

can match almost every HTTP route, including unnormalized or high-cardinality labels. Design `route` labels using **bounded templates** like **/users/{id}** rather than raw URLs/user IDs. When targeting specific endpoints:

~~~promql
http_requests_total{
  service="checkout",
  route=~"/cart|/payment"
}
~~~

or use exact equality for a single route.

**Do not add matchers just to speed up queries if doing so drops traffic included in an SLI.** For service-wide SLOs, preserve the full population and optimize via grouping or backend architecture.

### 3.8. Negative Matchers Can Be Very Broad

~~~promql
http_requests_total{
  namespace!="sandbox"
}
~~~

matches every namespace other than `sandbox`, **including series without a `namespace` label**. Whenever a new namespace is added, the query automatically expands its scope, raising S, CPU, and shifting numbers.

An explicit allowlist is easier to govern when business scope is fixed:

~~~promql
http_requests_total{
  namespace=~"prod-a|prod-b"
}
~~~

You do not have to ban negative matchers entirely, yet you must understand their impact on semantics, cardinality, and schema drift over time.

### 3.9. Metric-Name Regexes Mix Incompatible Metric Families

Example:

~~~promql
{__name__=~"http_.*"}
~~~

can match Counters, Gauges, Histogram buckets/counts/sums, and unrelated metrics with incompatible units and semantics. Summing them:

~~~promql
sum({__name__=~"http_.*"})
~~~

can add request Counters together with duration metrics or cumulative buckets in different units. Such queries are both **resource-heavy** and **physically nonsensical**.

Specify exact metric names even when multiple expressions are required for distinct quantities.

### 3.10. Small Final Output Does Not Justify a Broad Matcher

~~~promql
sum(
  rate({__name__=~"http_.*_total",environment="production"}[5m])
)
~~~

may return one number yet scan huge numbers of Counter series across many metric families. If those Counters differ in units or meaning, the sum is meaningless too.

Use:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="production",
    service="checkout"
  }[5m])
)
~~~

when that metric specifically represents the requests to measure. A precise selector improves **both performance and correctness**.

### 3.11. Regex/Limit Does Not "Fetch Only the First 100 Series"

Via HTTP API:

~~~text
/api/v1/query?query=...&limit=100
~~~

**limit=100** caps **output series count**; the engine may still scan massive input series before truncating output. It is not an optimizer hint to "stop scanning after 100 matched series."

**topk(100, ...)** must also evaluate candidates to find the top N; it shrinks output series without substantially cutting input scan cost. Only precise filtering and proper data modeling directly shrink the input set.

### 3.12. Do Not Use Unbounded Raw PromQL for Discovery/Cardinality Checks

To inspect available metrics or label values, prefer the metadata API, **/api/v1/series**, or **/api/v1/status/tsdb** on supported Prometheus versions, with tight permissions, label filters, and time bounds. Those endpoints can still be heavy if queried too broadly.

Never run a query matching all metric names in production just to "see what metrics exist" when a catalog or safe metadata explorer exists.


## 4. Subqueries: Multiple Evaluations Inside One Expression

### 4.1. Syntax and Meaning

~~~text
<instant-vector-expression>[<range>:<resolution>]
~~~

A subquery returns a **range vector** by evaluating an instant-vector expression at timestamps spaced by `resolution`:

~~~promql
max_over_time(
  rate(http_requests_total{job="checkout"}[5m])[1h:1m]
)
~~~

Inside out: compute **Counter `rate` `[5m]`** at every child step across 1 hour spaced by 1 minute, then take the **peak rate among those sampled points** for each labelset. This is neither total requests in the hour nor p95 latency.

### 4.2. Magnitude of Child Evaluations

Assuming 15-second scrapes, 10,000 series, and subquery `[1h:1m]`:

~~~text
Child timestamps/hour ≈ 61
Samples/series/rate[5m] ≈ 300/15 = 20
Intermediate rate values ≈ 10,000 × 61 = 610,000
Logical window positions ≈ 10,000 × 61 × 20 = 12,200,000
~~~

**12.2 million is neither disk reads nor peak RAM.** Rate windows overlap and the engine can reuse data. Use query statistics to measure logical sample consumption, `samplesRead`, `seriesTouched`, and `peakSamples`.

### 4.3. Default Resolution

~~~promql
max_over_time(rate(http_requests_total[5m])[1h:])
~~~

Omitting resolution makes Prometheus use the **global evaluation interval**, not Grafana's `step`. When global `evaluation_interval=15s`, `[1h:]` evaluates roughly 241 child timestamps instead of 61 under `[1h:1m]`. Subquery timestamps align independently of the outer query; exact counts depend on alignment.

### 4.4. Lowering Resolution Does Not Always Preserve Results

| Subquery | Approx. child timestamps/hour | Trade-off |
|---|---:|---|
| [1h:15s] | 241 | Sensitive to short spikes, higher cost |
| [1h:30s] | 121 | Intermediate |
| [1h:1m] | 61 | Fewer points |
| [1h:5m] | 13 | Can miss peaks between steps |

**max_over_time** and **quantile_over_time** results can shift when evaluation timestamps are thinned. Do not lower resolution solely to speed up queries if alerts/SLOs rely on catching spikes.

### 4.5. Aggregating Before vs. After a Subquery Produces Different Results

Peak total throughput at the same moment:

~~~promql
max_over_time(
  (sum by (service) (
    rate(http_requests_total{environment="production"}[5m])
  ))[1h:1m]
)
~~~

Differs from the sum of per-instance peaks:

~~~promql
sum by (service) (
  max_over_time(
    rate(http_requests_total{environment="production"}[5m])[1h:1m]
  )
)
~~~

Instances can hit their peaks at **different timestamps**. Never swap **max(sum(...))** and **sum(max(...))** as an optimization without accounting for the semantic difference.

### 4.6. Counter Resets

~~~promql
sum by (service) (rate(http_requests_total[5m]))
~~~

computes rate per Counter first, then sums. Never replace it with:

~~~promql
rate((sum by (service) (http_requests_total))[5m:1m])
~~~

just because the sum output has fewer series. Taking the rate of a summed Counter loses reset detection when individual instances restart.

### 4.7. Even Broad Subqueries Can Be Very Expensive

~~~promql
max_over_time(
  (sum by (service) (
    rate(http_requests_total{environment="production"}[5m])
  ))[1d:15s]
)
~~~

Over one day, a 15s resolution produces nearly **5,761 child evaluation timestamps**. If the selector matches 100,000 raw Counter series, outputting just a few dozen services does not make the calculation cheap. Narrow labels, choose appropriate resolutions, inspect query stats, and consider precomputation.


## 5. Nested Subqueries: Multi-Layer Evaluation Cost

### 5.1. Two-Level Expression Example

A query finding the peak of an **hourly moving average throughput** over one day:

~~~promql
max_over_time(
  avg_over_time(
    (
      sum by (service) (
        rate(http_requests_total{
          environment="production"
        }[5m])
      )
    )[1h:1m]
  )[1d:5m]
)
~~~

Interpretation:

1. Compute `[5m]` rate on each raw Counter series, then sum by service at every inner timestamp.
2. Inner `[1h:1m]` creates a 1-hour series of service rates spaced 1 minute apart.
3. **avg_over_time** averages that inner sequence, returning an instant value per service.
4. Outer `[1d:5m]` evaluates the hourly moving average every 5 minutes over one day.
5. **max_over_time** picks the largest hourly moving average.

It is **not equivalent** to the max raw 5m rate of the day, nor requests/day, nor p95 latency.

### 5.2. Counting Logical Intermediate Positions

When boundaries align evenly:

~~~text
Inner [1h:1m] ≈ 61 timestamps
Outer [1d:5m] ≈ 289 timestamps
Product of child positions ≈ 61 × 289 = 17,629
~~~

If the inner expression after `sum` yields **200 service series**:

~~~text
Intermediate values / outer step ≈ 200 × 61 = 12,200
Logical uses across outer steps ≈ 12,200 × 289 = 3,525,800
~~~

**Do not call 3.5258 million "samples read from disk" or "unique intermediate series stored."** Sliding windows overlap, the engine can materialize/reuse child results, and the same sample participates in multiple evaluations. This is solely a logical work count to highlight risk.

### 5.3. An Outer `query_range` Adds Another Layer of Timestamps

If Grafana queries this nested expression through **/api/v1/query_range** over 6 hours at step 1m, it adds **361 outer evaluation timestamps**.

Do not multiply `361 × 17,629` and claim exact disk reads: the PromQL engine executes across steps within one query and reuses child windows. Even so, **investigators must inspect query stats/peak memory** whenever multiple time-step layers stack up.

### 5.4. Rewrites That Corrupt Business Semantics

| "Optimization" proposal | Problem |
|---|---|
| max hourly average → max raw 5m rate | Removes smoothing, changes peak |
| max(sum instance rates) → sum(max each instance) | Peaks occur at different timestamps |
| avg of 5m ratios → good/total across full day | Window traffic differs |
| rate(sum Counters) → sum(rate per Counter) | Can break reset detection |
| resolution 1m → 10m | Misses peaks or alters quantiles |
| range [30d] → [5m] | Changes business window |
| rate(recorded rate metric) → rate(raw Counter) | A recorded rate metric is not a Counter |

Never declare a rewritten query equivalent just because **the Grafana chart looks similar**. Test on datasets with resets, spikes, missing scrapes, and label churn, and verify against the SLO definition.

### 5.5. Precomputing the Shared Part with Recording Rules

Reference recording rule:

~~~yaml
groups:
  - name: checkout-throughput
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, environment, service) (
            rate(http_requests_total{
              environment="production"
            }[5m])
          )
~~~

Querying the recorded series:

~~~promql
max_over_time(
  service:http_requests:rate5m{
    service="checkout",environment="production"
  }[1d]
)
~~~

can dramatically reduce repeated raw series reads since rate+sum is materialized. However, the rule:

- Still runs periodically **even when no dashboards are open**.
- Creates samples/series in TSDB, WAL, and potentially remote write.
- Only records samples at the **1m interval**, lacking history prior to creation.
- Drops `instance/route` labels, making lost dimensions unqueryable.
- Can miss evaluations and shift peak measurements if cadence is coarse.

Never run **rate(service:http_requests:rate5m[1h])** to count requests: a recorded rate can go down and is not a Counter. For request counts over a span, use **increase(raw Counter[...])** or recorded numerator/denominator data with proper units.

### 5.6. When Is Materializing Worth It Over a Subquery?

Decision model:

~~~text
Benefit ≈ avoided direct heavy queries × cost per query
          - periodic rule evaluation CPU
          - extra TSDB/remote-write series + samples
          - operational overhead, staleness/correctness impact
~~~

A subquery run once an hour by an ad hoc report is cheaper than a rule running every 15 seconds all day. A company-wide dashboard refreshed thousands of times daily with the same heavy expression may justify precomputation.

There is no fixed break-even point for all systems; measure query latency/stats, query volume, output cardinality, storage, HA dedup, and backend billing.

### 5.7. Nested Subquery Review Checklist

1. Read the expression tree from raw selectors outward through functions.
2. Document units and the question answered at each layer (rate, average, peak, total).
3. Count matched raw series S and output series after each aggregation.
4. Make range/resolution explicit on **every** subquery; never leave defaults implicit.
5. Record the outer API range and step.
6. Estimate child positions without confusing them with physical I/O.
7. Measure query stats on a small canary scope.
8. Check the effect of larger steps and peak-loss risks.
9. If introducing recording rules, measure storage, alert freshness, and HA impact.
10. Re-verify before/after outputs at identical T, labels, and reset cases.


## 6. Measuring Real Cost: Query Statistics, Query Log, and Query-Cost

### 6.1. Looking Only at Wall-Clock Latency Is Not Enough

A query can be slow because:

- Matchers must expand many series in the TSDB index.
- Many float/native histogram samples must be decompressed and rate-computed.
- Cold disk/cache or heavy remote-read fanout.
- Query waited in the **execution queue** due to concurrency limits.
- Many subquery steps and intermediate samples filled memory.
- Response holds huge series/point counts, slowing network/Grafana rendering.

**Wall-clock duration does not equal CPU seconds.** Combine timings, samples, peak memory, and matched series counts.

### 6.2. Adding `stats=all` to API Queries

In an **authorized lab environment**, run:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum(rate(http_requests_total{job="checkout"}[5m]))' \
  --data-urlencode 'stats=all' \
  --data-urlencode 'timeout=10s'
~~~

For Range queries:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=sum(rate(http_requests_total{job="checkout"}[5m]))' \
  --data-urlencode 'start=2025-01-01T12:00:00Z' \
  --data-urlencode 'end=2025-01-01T12:10:00Z' \
  --data-urlencode 'step=1m' \
  --data-urlencode 'stats=all'
~~~

The 2025 timestamps illustrate syntax, not current time. If lab retention no longer holds that range, results will be empty; pick a T inside retention and hold T constant across benchmarks.

### 6.3. Key Statistics Fields

| Field | Meaning | What NOT to misunderstand |
|---|---|---|
| **timings.evalTotalTime** | Engine evaluation time | Not directly CPU seconds |
| **timings.execQueueTime** | Time spent waiting for a query slot | Not pure PromQL computation time |
| **samples.totalQueryableSamples** | Logical underlying sample consumption across windows; overlaps recount | Not disk bytes read |
| **samples.samplesRead** | Sample units read by evaluator; usually counts deltas across overlapping windows | Not equivalent to physical I/O |
| **samples.seriesTouched** | Series consumed summed across selectors; can count same series multiple times | Not distinct TSDB-wide cardinality |
| **samples.peakSamples** | Peak sample units in evaluator memory | Not total samples over 30 days |
| **Per-step stats** | Sample distribution per evaluation timestamp | Only present when supported and enabled |

Per current docs, a float sample counts as one unit, while native histograms are weighted by memory size. Never use **1 histogram sample = 1 float sample** to estimate RAM or query cost.

### 6.4. Per-Step Stats Require Specific Capability

Prometheus has feature flag **promql-per-step-stats**. On supported configs/versions, **stats=all** can return arrays like **totalQueryableSamplesPerStep** and **samplesReadPerStep**.

If an instance omits these fields, do not conclude the query consumes zero samples; inspect version and feature flags. Enabling features in production must follow change management—never restart production just for a stats array.

### 6.5. Query Log: Seeing Who Generates Load

Prometheus supports query logging in managed environments:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s
  query_log_file: /prometheus/query.log

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

Once loaded/reloaded via an approved method, the query log records **query params, start/end/step, timings, completion timestamp**, and HTTP request or rule group metadata.

Abbreviated illustrative JSON log entry:

~~~json
{
  "params": {
    "query": "sum(rate(http_requests_total[5m]))",
    "start": "2025-01-01T12:00:00Z",
    "end": "2025-01-01T12:10:00Z",
    "step": 60
  },
  "stats": {
    "timings": {
      "evalTotalTime": 0.125,
      "execQueueTime": 0.007
    }
  },
  "ts": "2025-01-01T12:10:01Z"
}
~~~

**Data is purely illustrative, not live telemetry.** Query logs can expose internal labels/metrics/addresses and add disk I/O; enforce read permissions, retention, and log rotation. Prometheus docs note the server does not rotate the query log file itself; configure external rotation.

### 6.6. Self-Metrics for Query Log and Samples

Check when exposed by your running version:

~~~promql
prometheus_engine_query_log_enabled
~~~

~~~promql
increase(prometheus_engine_query_log_failures_total[1h])
~~~

Current Prometheus versions also expose:

~~~promql
rate(prometheus_engine_query_samples_total[5m])
~~~

~~~promql
rate(prometheus_engine_query_samples_read_total[5m])
~~~

These track engine sample consumption/reads per version definitions, **not disk read bytes/s**. If a metric is absent, check version/features/backend and live `/metrics` rather than interpreting absence as 0.

### 6.7. `query-cost` Is a Conditional Feature

Recent Prometheus documentation includes the feature flag:

~~~text
--enable-feature=query-cost
~~~

When **supported by the version and enabled**, the API can expose:

~~~text
GET/POST /api/v1/query_cost
GET/POST /api/v1/query_range_cost
~~~

and **cost=true** on `query`/`query_range` returning estimated vs. actual cost. **Do not assume every Prometheus 2.x/3.x or PromQL-compatible backend supports this feature.**

Enabling `query-cost` requires review: estimation performs index enumeration and chunk sampling, consuming time and a concurrency slot without being exact.

### 6.8. Estimating Cost Before Running a Query

Example **only when the feature is enabled**:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query_cost' \
  --data-urlencode 'query=sum(rate(http_requests_total{job="checkout"}[5m]))' \
  --data-urlencode 'timeout=10s'
~~~

Illustrative response:

~~~json
{
  "status": "success",
  "data": {
    "estimate": {
      "seriesTouched": 42,
      "samplesRead": 5040
    }
  }
}
~~~

**42 and 5040 are hypothetical**, not benchmark results. Estimates can overshoot or undershoot actuals due to sample density, churn, native histogram sizes, remote reads, and selector reuse. It **does not automatically block a query** just because the estimate is high.

### 6.9. Comparing Estimated and Actual Cost on an Executed Query

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'cost=true'
~~~

Response snippet per current schema:

~~~json
{
  "cost": {
    "estimated": {
      "seriesTouched": 42,
      "samplesRead": 5040
    },
    "actual": {
      "seriesTouched": 40,
      "samplesRead": 4980,
      "peakSamples": 320
    }
  }
}
~~~

This is an **illustrative fragment** inside **data.cost**, not the full JSON response. Estimation carries overhead; enable and use it selectively where authorized.

### 6.10. Query Engine Resource Limits

When `query-cost` is enabled on a supported version, `global:` can configure:

~~~yaml
global:
  query_max_series: 100000
  query_max_samples_read: 10000000
  query_max_duration: 30s
~~~

Values above **illustrate syntax** for lab/review, not production defaults to copy. These limits have no effect when `query-cost` is off. They enforce cost **during execution**, not by rejecting based on the pre-run estimate.

Crucially, query limits can also affect **recording rules and alerting rules**, so lowering limits to "protect Prometheus" without testing can break recordings and alerts.

### 6.11. Per-Request Limits vs. API `limit`

With the feature supported, a request can tighten its own ceilings:

~~~text
max_series=50000
max_samples_read=5000000
max_query_duration=10s
~~~

A request cannot raise limits above operator ceilings. Meanwhile, the regular HTTP API **limit=100** parameter only truncates **output series count**, without capping how much raw input the evaluator scans.

Distinguish:

- **--query.max-samples**: caps peak sample units in PromQL engine memory.
- **--query.timeout**: general query deadline, overridable by `query_max_duration` when `query-cost` is active.
- **--query.max-concurrency**: caps concurrent query executions, creating queue wait when saturated.
- **query_max_series/query_max_samples_read/query_max_duration**: `query-cost` limits when enabled on supported versions.
- **API `limit`**: caps response series, not CPU budget.

Verify exact flag names and behavior against your deployed version.

### 6.12. Cost-Limit Errors vs. Timeouts

Under current `query-cost` enforcement:

| Error type | Common symptom | Handling |
|---|---|---|
| Exceeded actual series/samples-read limit | HTTP 422, errorType **cost_limit** | Reduce S/W/E, optimize selectors/subqueries |
| Exceeded duration | Typically HTTP 503, **timeout** | Check queue/CPU/IO/backend |
| Deadline during remote/index expansion | May return execution error 422 | Check remote/index, not just PromQL |
| Request ceiling exceeds operator ceiling | HTTP 400 `bad_data` | Fix request parameter; do not retry verbatim |

**Never infer that the checkout target is down because Prometheus queries timed out.** Separate query service health from application health and use independent Prometheus monitoring.

### 6.13. Record Complete Metadata When Benchmarking

A comparison table should record:

~~~text
Prometheus/backend version and feature flags
Exact PromQL + selectors + labels
Instant T or Range start/end/step
Input/output cardinality
Timings + queue wait
Logical samples / samplesRead / peakSamples
Cache/remote backend state
CPU/RAM/IO and concurrency
Warnings/infos, errors, timeouts/limits
~~~

Never declare an optimization from **a single warm-cache run**, or from "fewer returned series" without measuring CPU and peak memory.


## 7. Optimizing Queries Without Changing Semantics

### 7.1. Narrow Input Sets with Exact Labels

Before:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

If the question strictly concerns production checkout in cluster `vn-a`:

~~~promql
sum(rate(http_requests_total{
  environment="production",
  cluster="vn-a",
  service="checkout"
}[5m]))
~~~

This shrinks input series sharply **provided those labels actually exist on the metric**. If the data lacks `environment`, the tightened query returns empty; check label coverage before optimizing.

### 7.2. Avoid Regexes Matching Unneeded Data

More specific:

~~~promql
http_requests_total{service="checkout"}
~~~

compared to:

~~~promql
http_requests_total{service=~".*checkout.*"}
~~~

The second regex also matches `precheckout` or `checkout-worker`. When targeting several fixed values:

~~~promql
http_requests_total{service=~"checkout|payments"}
~~~

is valid and can be optimized by the engine/index. Never claim every regex is slower than equality; **matched cardinality and measured query stats** decide.

### 7.3. Avoid Merging Metric Families with Incompatible Units

~~~promql
sum(rate({__name__=~".*_total"}[5m]))
~~~

can add HTTP requests, CPU seconds, network bytes, and countless other Counters together—selecting huge series counts and producing a meaningless sum.

Better:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
~~~

### 7.4. Output Limits Do Not Shrink Input Workload

HTTP API **limit=10** caps returned series. PromQL:

~~~promql
topk(10, rate(http_requests_total[5m]))
~~~

must likewise evaluate matching candidates before selecting the top 10. If the goal is top services by throughput, write:

~~~promql
topk(
  10,
  sum by (service) (
    rate(http_requests_total{
      environment="production"
    }[5m])
  )
)
~~~

Still, never replace top instances with top services unless the **business requirement** actually asks for services.

### 7.5. Balance Time Range and Step

A 30-day report at `step=15s` produces **172,801 evaluation points**; `step=1h` produces roughly **721 points**. Larger steps usually cut response size and work yet can hide short spikes.

When debugging an incident from 12:00–12:20, do not scan 30 days. When computing a 30-day SLO, do not shrink it to 20 minutes just for speed. Choose window/step based on **event resolution and statistical requirements**.

### 7.6. Do Not Confuse Rate Window, Range, and Step

~~~promql
rate(http_requests_total[5m])
~~~

has a **5-minute rate window**.

~~~text
query_range start=12:00 end=13:00 step=1m
~~~

spaces evaluation timestamps one minute apart. Pairing **rate([5m])** with **step=1m** is completely valid. Changing `[5m]` to `[30m]` increases smoothing and alters values; changing `step` shifts sampling timestamps without altering the formula at each T.

### 7.7. `irate` Is Not Equivalent to `rate`

~~~promql
irate(http_requests_total[5m])
~~~

uses only the **last two Counter samples**, making it far more sensitive to instant fluctuations than `rate()`. Resource behavior can differ, and semantics differ too. Never swap **rate** for **irate** in SLOs or alerts without verifying detection behavior.

### 7.8. Preserve Counter Resets and Weighted Ratios

Proper service error ratio:

~~~promql
sum by (service) (
  rate(http_requests_total{status_class="5xx"}[5m])
)
/
on(service)
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Never take a simple average of **per-instance error ratios** when traffic differs across instances. Nor sum raw Counters before taking `rate` just to "do fewer operations," as that breaks reset detection.

### 7.9. Recording Rules Pay Off Only with Reuse

On a 500,000-series raw metric, a recording rule aggregating down to 100 services reduces work when many dashboards query it. Yet the rule runs continuously, writes extra TSDB/WAL/remote samples, and drops fine-grained labels after aggregation.

Estimate:

~~~text
recorded_samples/day = output_series × 86400 / rule_interval_seconds
~~~

Weigh **avoided queries** against periodic evaluation CPU, storage, remote write, HA dedup, alert freshness, and correctness. Do not materialize every grouping and every rate window just because you can.

### 7.10. Query Frontend/Caching Does Not Replace Proper Selectors

Thanos, Mimir, or other backends can cache, split ranges, and shard queries. Cache hits behave very differently from uncached local Prometheus queries; always measure against **the exact datasource path Grafana uses**.

Even with caching, broad selectors remain expensive on cold cache, and rolling "now" queries have lower cache hit rates. Optimize **S/W/E** first, then evaluate caching and precomputation.

### 7.11. Separate On-Call Dashboards from Long-Term Reporting

- On-call dashboards: relatively short windows, steps fine enough to inspect incidents.
- Alerting: concise expressions, clear rate windows/coverage, preserving reset semantics.
- Monthly reporting: adequate retention, business-period aggregation, off-peak scheduling.
- Forensics: narrow raw queries by cluster/service/time first, widening step by step.

A deeply nested subquery across all services refreshing every 15 seconds rarely fits both real-time dashboards and monthly reports.


## 8. Costs of Dashboards, Rules, and Remote Backends

### 8.1. Grafana Can Alter the Request Even When Editor PromQL Looks Identical

Example Grafana editor expression:

~~~promql
sum(rate(http_requests_total[$__rate_interval]))
~~~

Before sending, Grafana substitutes **$__rate_interval** with an explicit duration derived from `step` and configured scrape interval. For Range panels, Grafana also picks **start/end/step** from time range, pixel width, Max data points, and Min step.

To measure actual query cost, open **Query inspector** to grab:

~~~text
Resolved PromQL, with $__rate_interval expanded
Query Type: Range, Instant, or Both
Actual start/end/step or Instant timestamp
Datasource UID/backend/tenant
Response timings, warnings/infos if present
~~~

Two panels sharing identical editor PromQL where one resolves to `rate([1m])` and the other to `rate([10m])` **are not running the same query**. `Type: Both` can also fire more requests than a single Instant query.

### 8.2. Refresh Cadence Multiplies Query Volume

Hypothetical model:

~~~text
30 open dashboards
12 panels/dashboard
Refresh every 30s
30 × 12 = 360 panel queries/refresh
360 × 2 = 720 panel query attempts/minute
720 × 60 = 43,200 attempts/hour
~~~

This is an **idealized estimate**, excluding batching, cache hits, hidden panels, errors, and multi-query panels. Even so, it shows why a 300ms query can create substantial load when fired continuously.

If a trend chart does not need 10-second refreshes, slow the refresh interval and remove duplicate queries. Never alter rate windows or drop tenant labels for speed when simply slowing refresh solves the problem.

### 8.3. Rule Evaluations Also Use the Query Engine

Recording and alerting rules evaluate PromQL on their **evaluation interval**, even with zero dashboards open. A heavy subquery in a rule repeats steadily and can delay other rules.

Useful self-metrics (version-dependent):

~~~promql
prometheus_rule_group_last_duration_seconds
~~~

~~~promql
prometheus_rule_group_interval_seconds
~~~

~~~promql
increase(prometheus_rule_group_iterations_missed_total[1h])
~~~

~~~promql
increase(prometheus_rule_evaluation_failures_total[1h])
~~~

When group duration approaches its interval, investigate expression cost and contention. Never shorten the interval of a rule already missing iterations hoping to "get more samples"; that worsens scheduling pressure.

### 8.4. Concurrency Limits Are Safeguards, Not Query Optimizations

**--query.max-concurrency** caps parallel executions, curbing peak pressure while potentially raising queue wait. When **execQueueTime** is high, the root issue is often request volume rather than one slow expression in isolation.

Raising concurrency indefinitely to cut queue wait can saturate CPU, memory, or disk I/O. Measure arrivals, query duration, peak samples, and capacity before adjusting.

### 8.5. Remote Read, Object Storage, and HA

With local TSDB, queries read internal head and blocks. With distributed backends:

- Queries fan out across shards, nodes, and blocks.
- Cache misses trigger I/O or network/object-storage reads.
- Long time ranges hit cold data tiers.
- Multi-tenant/replica labels alter series counts.
- HA dedup trims duplicates in output while still incurring upstream cost.

Never assume local Prometheus benchmarks predict Mimir/Thanos or managed service query costs. Keep **datasource, retention tier, tenant, and time window** identical in before/after comparisons.

### 8.6. Current Cardinality Differs from Historical Series

~~~promql
prometheus_tsdb_head_series
~~~

reports series in the head, not **all labelsets that existed over 30 days**. A `[30d]` query can touch stale pod/version labels accumulated across hundreds of deploys.

Similarly:

~~~promql
count(http_requests_total)
~~~

at the current timestamp counts output series valid within lookback, not **distinct historical series** across retention. Inspect TSDB status/cardinality metrics and query cost over the target time range.

### 8.7. Fix Instrumentation Cardinality When Needed

If an exporter emits raw URLs, session IDs, request IDs, or user IDs in labels, series counts grow nearly unbounded. Query tuning and recording rules do not lighten raw TSDB ingestion.

Review label design, route templates, controlled metric relabeling, and diagnostic data impacts before changing anything. Never drop environment/tenant or critical status classes just to make queries faster.

### 8.8. Query Cost Does Not Stop at the Server

A `query_range` returning 5,000 series × 10,000 points yields 50 million output points; even if the server has enough CPU, transferring JSON and rendering in Grafana's browser tab can stall or run out of RAM.

Proper aggregation level, sensible step, and bounded output series help both server and client. Dropping output series arbitrarily via API `limit` without business rules is **unreliable** for reporting.

## 9. Runbook: Query Timeouts, Slow Dashboards, or Missed Rule Iterations

### 9.1. Symptom Matrix

| Symptom | Possible cause | Check |
|---|---|---|
| Instant `sum(rate(metric[30d]))` very slow | Extremely long raw window | S, W, sample density, stats |
| `query_range` 30d `step=15s` times out | Too many outer evaluation steps | E and payload points |
| `sum(...)` outputs one series yet CPU is high | Very broad input selectors | `seriesTouched` and raw count |
| Regex `job=~".*"` creates heavy load | Matcher barely filters | Exact `job/service/environment` |
| Subquery `[1d:15s]` is slow | Thousands of child timestamps | Resolution, output groups |
| Nested subquery slowed after rollout | Label cardinality grew | Head/historical labels, matched S |
| Slow in Grafana, fast via local `curl` | Different backend/tenant/cache/Query Type | Inspector and actual API route |
| Query returns HTTP 422 `cost_limit` | Exceeded actual cost limits (when enabled) | `samplesRead`/series budget |
| Query returns HTTP 503 timeout | Queue wait/CPU/IO/remote fanout | Timings, concurrency |
| Rule evaluation failures rising | Rule query too expensive or data error | Rule UI, self-metrics |
| Query returns fewer points than expected | Step/retention/stale/missing data | Actual timestamps and sample age |
| Chart "loses spikes" after raising step | Coarser resolution | Compare raw data around incident |
| Raising output `limit` still runs slow | `limit` does not stop scanning | Narrow selectors |
| Remote query behaves differently from local | Replica/tenant/lag/cold blocks | Backend, HA, retention |
| Mean ratio shifts after optimization | Different weights/aggregation | Numerator/denominator and scope |

### 9.2. Step 1 — Pin Down the Query and Output Definition

Record:

~~~text
Business question and unit
Exact PromQL expression
Datasource/backend/tenant/version
T or start/end/step
Scrape interval and rule cadence
Required matched labels
Output labels / aggregation definition
Query concurrency / cache state
~~~

Never benchmark a query at "now" and compare it against an older run at another timestamp. For Counter rates, identical T and window are mandatory for numeric comparison.

### 9.3. Step 2 — Narrow Scope Before Measuring in Production

If an expression selects all namespaces/clusters over one month, do not re-run it repeatedly "just to see how slow it is." Isolate one service/cluster and a shorter window **strictly to check syntax and cost behavior**; never present narrowed numbers as full business results.

To measure full-scope cost, use a canary or reviewed capacity with proper timeout and concurrency budgets.

### 9.4. Step 3 — Count Input and Output Series

~~~promql
count(http_requests_total{
  environment="production",
  service="checkout"
})
~~~

~~~promql
count(
  sum by (service, route) (
    rate(http_requests_total{
      environment="production",
      service="checkout"
    }[5m])
  )
)
~~~

Selector counts reflect cardinality **at that timestamp**, not necessarily all historical series. For multi-month queries, inspect churn/TSDB stats and estimate density separately.

### 9.5. Step 4 — Break Down Range and Steps

Compute:

~~~text
Outer steps E ≈ floor((end-start)/step)+1
Raw samples/series/window ≈ window_seconds/scrape_seconds
Subquery child positions ≈ range/resolution
~~~

Flag where expressions are **nested**, where input S is high, and where output O is high. Do not add estimates into a fake "peak RAM"; rely on query stats for real evaluation cost.

### 9.6. Step 5 — Measure Query Statistics and Logs

Where authorized, pass **stats=all** within a controlled scope. Check:

- High `execQueueTime` → query pressure/concurrency.
- High `seriesTouched` → matcher/index cardinality.
- High `totalQueryableSamples` → many logical windows/steps.
- High `samplesRead` → evaluator reading many sample units.
- High `peakSamples` → memory/sample-limit risk.
- High `evalTotalTime` → expression/input/backend optimization needed.

Query logs show **who ran what and for how long**. When `query-cost` is enabled, estimates provide helpful hints without replacing actual measurement.

### 9.7. Step 6 — Optimize One Factor at a Time

Try sequentially where business requirements allow:

1. Exact metric name and equality/tight selectors over broad regexes.
2. Narrow `cluster/service/environment` when scope permits.
3. Larger outer `step` on trend dashboards.
4. Rate window matching scrape cadence and SLO.
5. Explicit subquery resolution, lowering child steps if critical peaks remain visible.
6. Remove redundant subqueries calculating the same metric.
7. Precompute via recording rules when reused widely and within budget.
8. Use backends/query frontends suited to retention and fanout.

Across every change, **hold T and label population constant** when comparing outputs; if changing smoothing/resolution alters semantics, document and get explicit sign-off.

### 9.8. Step 7 — Verify Correctness

Test edge cases most likely to expose discrepancies:

- Per-instance Counter resets.
- Traffic spikes shorter than the new resolution.
- Down targets or stale series.
- New deploys changing instance/pod labels.
- Multi-tenant/multi-cluster services sharing names.
- Zero traffic causing denominator = 0.
- Classic histograms missing an `le` bucket on one target.
- Native histogram schema/float-mix warnings.

A query 10× faster that reports the wrong SLO is a failure.

### 9.9. Step 8 — Confirm Gains Along the Real Query Path

Benchmark repeatedly in canary via **the exact datasource path**, testing both cold and warm caches where feasible, at controlled concurrency and intervals. Compare p50/p95 latency, sample stats, peak memory, CPU, response size, and errors.

Separate **server execution time** from **browser rendering time**. A panel lagging over millions of JSON points needs smaller output or lighter transforms, not just more Prometheus CPU.

### 9.10. Step 9 — Protect Alerts and Rule Health

After changes, monitor query timeouts, sample-limit rejections, missed rule evaluations, and recording rule gaps. Whenever changing timeout/concurrency/query-cost limits, test critical rules in the same environment because rules are bound by engine limits too.

### 9.11. Step 10 — Summarize and Prepare Rollback

Minimal report:

~~~text
Bottleneck: input series / long W / outer E / subquery / backend / output
Before: S, W, E, query stats, latency, correctness baseline
After: same scope/time/metrics, stats, and latency
Semantics: preserved or approved behavior change
Resource protection: timeout, concurrency, query-cost feature
Rule/dashboard health: no missed evaluations
Rollback: prior expression/config and trigger conditions
~~~

Never simply widen system limits to let a mis-scoped query finish; fix the root cause and keep rollback ready.


## 10. Controlled Lab: Hand-Calculating Before Benchmarking

### 10.1. Conditions and Goal

This lab uses **hypothetical numbers** to practice hand-calculating cost; if testing against a live Prometheus, use an authorized environment, a single small service, and strict timeouts. This lesson **neither runs live queries nor creates external files**.

Assume **2,000 Counter series**, a **15-second** scrape interval, continuous data, and no resets inside the window.

### 10.2. Exercise A — Window Length

| Window | Approx. samples/series | Sample positions across 2,000 series |
|---|---:|---:|
| [5m] | 300/15 = 20 | 40,000 |
| [1h] | 3,600/15 = 240 | 480,000 |
| [1d] | 86,400/15 = 5,760 | 11,520,000 |

Ratio `[1d]/[5m]` = **288×** in **potential sample positions**, not a guaranteed 288× jump in CPU, I/O, or disk reads. Missing data, caching, engine optimizations, chunk layout, and native histograms alter real cost.

### 10.3. Exercise B — Outer `query_range` Steps

Over **6 hours** (21,600 seconds):

| Step | Formula | Evaluation timestamps |
|---|---|---:|
| 15s | 21,600/15 + 1 | **1,441** |
| 30s | 21,600/30 + 1 | **721** |
| 1m | 21,600/60 + 1 | **361** |
| 5m | 21,600/300 + 1 | **73** |

If the query returns 2,000 series at every step, `step=15s` produces **2,882,000 potential output points**, vs. **722,000 points** at `step=1m`. Yet if `sum by(service)` outputs only 20 series, the response is far smaller even though raw `rate` still processes the inputs.

### 10.4. Exercise C — Properly Scoped Matchers

Suppose one Counter metric has:

~~~text
Total series system-wide: 120,000
Production series: 80,000
Production checkout in cluster vn-a: 8,000
~~~

Three selectors:

~~~promql
http_requests_total
~~~

~~~promql
http_requests_total{environment="production"}
~~~

~~~promql
http_requests_total{
  environment="production",
  service="checkout",
  cluster="vn-a"
}
~~~

Under these assumptions, they match 120,000, 80,000, and 8,000 series. The last selector is cheaper for a report strictly covering `checkout` in `vn-a`, **yet cannot substitute for production-wide totals**. Optimization and correctness must be evaluated together.

### 10.5. Exercise D — Subquery Resolution

Two expressions:

~~~promql
max_over_time(rate(http_requests_total[5m])[1h:15s])
~~~

~~~promql
max_over_time(rate(http_requests_total[5m])[1h:1m])
~~~

have roughly **241** and **61** child timestamps when boundary-aligned. If a spike occurs strictly between 1-minute marks, the coarser query can miss it and return a lower max. Lower cost does not guarantee preserved alerting accuracy.

### 10.6. Exercise E — Stats on a Lab Prometheus

On an authorized backend:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum(rate(http_requests_total{service="checkout"}[5m]))' \
  --data-urlencode 'stats=all' \
  --data-urlencode 'timeout=10s'
~~~

Once verified safe and populated, test the exact same scope with `[1h]` to compare **seriesTouched, totalQueryableSamples, samplesRead, peakSamples, timings**.

Never run one query cold-cache and the other warm-cache and claim CPU scaled by a theoretical ratio.

### 10.7. Exercise F — `query-cost` Only If Feature Is Enabled

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query_cost' \
  --data-urlencode 'query=up{job="prometheus"}'
~~~

Run only if Prometheus supports **query-cost** and it was enabled through proper procedures. Estimates can differ from actuals; still enforce timeouts and query access controls. Never enable the feature in production just to run a lab command.

### 10.8. Comparison Record Template

~~~text
Business question:
Datasource/backend/version:
Exact PromQL and selectors:
Instant T or Range start/end/step:
Subquery ranges and resolutions:
Input series S / output series O:
Logical samples / samplesRead / peakSamples:
Query queue time / evaluation time:
Cache/remote storage context:
Correctness baseline / changed output:
Warnings/errors:
Conclusion / rollback:
~~~

You pass when you can compute orders of magnitude, cross-check real stats, and **never turn a performance tweak into wrong SLO numbers**.


## 11. Practice Exercises and Scenario Questions with Answers

### 11.1. Exercise 1 — Estimating Input of One Window

**Problem:** 50,000 Counter series, 15s scrape, `[5m]` rate window. Calculate potential raw sample positions.

**Answer:** `300/15 ≈ 20` samples/series. Total ≈ `50,000 × 20 = 1,000,000 sample positions`. Does not mean the engine reads exactly 1 million samples from disk; boundaries, gaps, and caches create differences.

### 11.2. Exercise 2 — Widening Window from 5m to 1d

**Problem:** Still 50,000 series, 15s scrape. Calculate sample positions for `[1d]` and growth ratio.

**Answer:** `86,400/15 = 5,760` samples/series; `50,000 × 5,760 = 288,000,000 sample positions`. Ratio vs. `[5m]` is **288×**. This approximates input density, not CPU ratio.

### 11.3. Exercise 3 — Instant Query `[30d]`

**Problem:** `sum(rate(http_requests_total[30d]))` via `/api/v1/query` returns one sample. Can it be called lightweight because output O=1?

**Answer:** No. Inputs may still span massive raw Counter series across 30 days, hitting many TSDB blocks or remote storage. Output cardinality does not represent input work.

### 11.4. Exercise 4 — Step Count Over 6 Hours

**Problem:** `query_range` 6h with `step=30s` produces how many evaluation timestamps if evenly divisible and inclusive?

**Answer:** `floor(21,600/30) + 1 = 721`.

### 11.5. Exercise 5 — Changing Step from 15s to 1m

**Problem:** 6h `query_range`: `step=15s` has 1,441 points, `step=1m` has 361 points. Ratio?

**Answer:** `1,441 / 361 ≈ 3.99x` fewer timestamps. Do not claim CPU/disk drops by exactly 3.99× due to engine reuse and caching; spike resolution also changes.

### 11.6. Exercise 6 — Regex Matching Missing Labels

**Problem:** Can selector:

~~~promql
http_requests_total{job=~".*"}
~~~

match series missing the `job` label?

**Answer:** Yes. Regex **.\*** matches the empty value; this matcher may not narrow scope as intended. Target a specific job with **job="checkout"** when known.

### 11.7. Exercise 7 — Negative Matcher

**Problem:** Can `namespace!="sandbox"` include series lacking a `namespace` label?

**Answer:** Yes. If targeting only production, filter an explicit value set rather than letting negative matchers silently widen S into new environments.

### 11.8. Exercise 8 — Metric Name Regex

**Problem:** Should **sum({__name__=~"http_.*"})** be used to count HTTP requests?

**Answer:** No. It mixes Counters, Gauges, and Histogram buckets/sums across incompatible units, widening the query and returning a nonsense sum. Use the exact request Counter name and `rate` before `sum`.

### 11.9. Exercise 9 — `topk` and Output Limit

**Problem:** Does **topk(10, expensive_expression)** or API **limit=10** scan at most 10 source series?

**Answer:** No. `topk` must evaluate candidates before picking the top 10. API `limit` truncates output series rather than stopping scans after 10 input series.

### 11.10. Exercise 10 — Subquery Resolution Calculation

**Problem:** Roughly how many child timestamps do `[1h:15s]` and `[1h:1m]` have?

**Answer:** 241 and 61 when evenly boundary-aligned; ratio ≈ **3.95×**. Actual timestamps depend on alignment, and CPU cannot be inferred from that exact ratio.

### 11.11. Exercise 11 — Omitted Subquery Resolution

**Problem:** Writing `rate(metric[5m])[1h:]` when global `evaluation_interval=15s`—does it default to Grafana's `step=5m`?

**Answer:** No. Default subquery resolution uses the **global evaluation interval** (~15s); Grafana's outer step does not alter that default. Specify resolution explicitly to control it.

### 11.12. Exercise 12 — `max(sum)` vs. `sum(max)`

**Problem:** At minute 1, instance A=10 req/s, B=0; at minute 2, A=0, B=10. Compute maximum total rate across both minutes vs. sum of per-instance maxima.

**Answer:**

~~~text
max(total at min 1 and 2) = max(10,10) = 10 req/s
sum(max A, max B)         = 10 + 10    = 20 req/s
~~~

The two are not equivalent because peaks are not simultaneous. Never move `sum` past `max` as an optimization if it changes meaning.

### 11.13. Exercise 13 — Nested Subquery

**Problem:** Inner `[1h:1m]` has ~61 timestamps, outer `[1d:5m]` has ~289 timestamps. Raw child-position product and interpretation limits?

**Answer:** `61 × 289 = 17,629` logical position pairs. Do not claim 17,629 disk reads; windows overlap and the engine can materialize/reuse intermediate results.

### 11.14. Exercise 14 — Output Series of a Nested Query

**Problem:** Inner expression after `sum by(service)` returns 200 service series; each outer step has 61 inner timestamps across 289 outer timestamps. Count intermediate positions without reuse.

**Answer:**

~~~text
200 × 61 = 12,200 output values/outer step
12,200 × 289 = 3,525,800 logical repeated uses
~~~

This is neither unique raw samples nor true peak RAM.

### 11.15. Exercise 15 — `rate` Before `sum`

**Problem:** Two Counter instances reset independently. Can `sum(rate(counter[5m]))` be replaced with `rate` of the summed Counter to cut work?

**Answer:** Not an equivalent rewrite. Per-Counter `rate` detects individual resets; taking `rate` after summing Counters blurs drops and rises and yields wrong values.

### 11.16. Exercise 16 — Weighted SLO Ratio

**Problem:** Hour A: 10 requests, 2 errors; Hour B: 990 requests, 9 errors. Overall error ratio?

**Answer:** `(2+9)/(10+990) = 1.1%`. Unweighted average `(20% + 0.909...%)/2 ≈ 10.45%` is a different quantity. Never use `avg_of_ratios` to "optimize" a 30-day SLO.

### 11.17. Exercise 17 — Logical Stats vs. Disk I/O

**Problem:** `totalQueryableSamples=8 million`, `samplesRead=2 million` in query stats. Can we state the disk read exactly 2 million samples?

**Answer:** No. `samplesRead` counts sample units read by the evaluator per stats rules, not physical disk I/O; caches, chunk decoding, mmap, and remote reads all intervene.

### 11.18. Exercise 18 — `query-cost` Estimate

**Problem:** `query_cost` reports `estimate.samplesRead=2 million`. Are actuals guaranteed not to exceed 2 million so timeouts can be removed?

**Answer:** No. Estimates can over- or underestimate; they are informational only. Keep timeouts, concurrency/resource budgets, and measure actuals as needed.

### 11.19. Exercise 19 — Per-Request Limits vs. API `limit`

**Problem:** To prevent a query from scanning too many samples, use **limit=100** or **max_samples_read**?

**Answer:** **limit** only trims output series. **max_samples_read** enforces actual samples read **only on versions supporting `query-cost` when enabled**, and can only tighten the operator ceiling. Otherwise rely on engine limits/timeouts and expression optimization.

### 11.20. Exercise 20 — `query-cost` Limits and Alerting

**Problem:** Operator sets `query_max_samples_read` very low to block heavy Grafana queries. Can alerting/recording rules be affected?

**Answer:** Potentially yes when `query-cost` is enabled: rules exceeding the limit **fail to evaluate**. Test all rule workloads including alerting/recording rules before changing production limits.

### 11.21. Exercise 21 — Grafana `$__rate_interval`

**Problem:** Same editor PromQL, yet panel A resolves to `rate([1m])` and panel B to `rate([5m])`, both at T=12:00. Must they return identical requests/s?

**Answer:** No. Different Counter windows produce different smoothing and underlying data ranges. Benchmark using the exact resolved PromQL from Query inspector.

### 11.22. Exercise 22 — Is Rule Materialization Free?

**Problem:** A heavy query runs once a week. Should a recording rule run every 15 seconds to "optimize CPU"?

**Answer:** Unjustified and usually fails to break even on CPU. Rules run constantly even with zero viewers, writing extra series/samples and possibly remote write. Measure reuse, eval cost, storage, and correctness first.

### 11.23. Exercise 23 — Native Histograms

**Problem:** Two queries match 1,000 series and 100 samples/series—one floats, one native histogram samples. Can we assume identical RAM usage?

**Answer:** No. Native histogram samples carry buckets/metadata and are weighted by memory size in query stats; series and sample counts alone are insufficient.

### 11.24. Completion Criteria

You succeed when you can calculate `S×W/s`, `query_range` E, subquery resolutions, and nested logical positions; pinpoint when broad matchers widen or break queries; interpret query stats accurately; explain `query-cost` nuances; and pick optimizations **that preserve resets, SLIs, labels, units, and spike detection**.


## 12. Implementation Checklist and References

### 12.1. Checklist When a PromQL Query Is Slow

**Define Requirements**

- [ ] Clearly documented business metric, units, labels, and target population?
- [ ] Clarified whether request asks for **instant value**, trend, or full-period total?
- [ ] Held time range and evaluation timestamps fixed for before/after comparisons?
- [ ] Verified identical datasource/backend/tenant/HA dedup when measuring?

**Control Inputs**

- [ ] Selector specifies exact metric name rather than matching multiple families by regex?
- [ ] Exact `job/service/environment/cluster` labels applied to match scope?
- [ ] Checked impact of **job=~".*"**, negative matchers, and missing labels?
- [ ] Measured active series and accounted for historical churn on long windows?
- [ ] Verified source metrics avoid unbounded labels like `request_id`/raw URL?
- [ ] Checked float vs. native histogram sample types?

**Control Time Dimensions**

- [ ] Range selector W fits statistics without being unnecessarily long?
- [ ] Outer `query_range` `start/end/step` matches required visual/analytical resolution?
- [ ] Explicit **[range:resolution]** specified on every subquery?
- [ ] Avoided accidentally inheriting an overly fine global evaluation interval as subquery resolution?
- [ ] Counted child steps and recognized multiplicative expansion in nested subqueries?
- [ ] Checked whether coarsening resolution hides peaks or shifts quantiles?
- [ ] Avoided conflating `step`, scrape interval, rate window, and rule interval?

**Preserve Correctness**

- [ ] Counters apply **rate before sum**?
- [ ] Never swapped `max(sum())` with `sum(max())` when peaks are asynchronous?
- [ ] Preserved weighted numerator/denominator components for SLOs?
- [ ] Handled missing data, staleness, denominator=0, and Counter resets?
- [ ] Never fed a recorded rate metric as a raw Counter?
- [ ] Preserved `cluster/environment/tenant` isolation labels?
- [ ] Confirmed retention suffices for long-term reports?
- [ ] Validated against data containing spikes, deployment churn, and missed scrapes?

**Measure and Protect Infrastructure**

- [ ] Captured baselines for query duration, queue wait, matched S, and output O?
- [ ] Collected **stats=all** and checked `totalQueryableSamples`/`samplesRead`/`peakSamples` where supported?
- [ ] Never equated logical samples or `samplesRead` with physical disk I/O bytes?
- [ ] Protected sensitive data and log rotation when enabling query logs?
- [ ] Verified **version and feature flag** before relying on `query-cost`?
- [ ] Understood estimates are not actual costs and estimation carries overhead?
- [ ] Configured sensible timeout/concurrency/sample budgets?
- [ ] Tested impact of resource limits on recording and alerting rules?
- [ ] Never used API **limit** or PromQL **topk** expecting fewer raw samples scanned?
- [ ] Measured through Grafana's actual backend, accounting for cold/warm caches and remote fanout?
- [ ] Monitored query errors, HTTP 422 `cost_limit`, 503 timeouts, and missed rules?
- [ ] Prepared rollback and verified numeric correctness post-optimization?

### 12.2. Summary of Cost Factors, Symptoms, and Priorities

| Factor driving query cost | Symptom | Priority action | Risk when tuning |
|---|---|---|---|
| **Long window W** | `[30d]` on high-series Counters | Shorten W if business allows; long-term backend/precompute | Shifts SLO/trend meaning |
| **Broad matcher S** | `__name__` regex, negative labels, missing cluster | Exact selectors, fix instrumentation cardinality | Drops part of population |
| **Outer evaluation steps E** | Very long `query_range` with small `step` | Increase step to match needed resolution | Misses short spikes |
| **Subquery resolution r** | `[1d:15s]` or overly fine default | Specify explicit resolution and measure | Shifts max/quantiles |
| **Nested subquery** | Stacked `range:resolution` clauses | Simplify safely, precompute shared base | Wrongly swaps aggregations |
| **Large output O** | Many series × points | Aggregate at proper level, cap panel data | Loses debug labels |
| **Remote fanout** | High latency/network, cache misses | Inspect datasource, caching/retention tiers | Cross-backend/tenant differences |
| **High concurrency** | Rising `execQueueTime` | Tune refresh/query cadence, concurrency budgets | Increases queue latency |
| **Rule load** | Rising evaluation duration/missed iterations | Optimize expressions and cadence carefully | Delayed or broken alerts |
| **Query-cost limits** | HTTP 422 `cost_limit` | Reduce S/W/E, use tested headroom | Blocks rules too |

### 12.3. Key Formulas to Remember

**Potential raw sample positions of one window (float estimate):**

\[
N_{\text{window}}\approx S\cdot \frac{W}{s}
\]

**Outer range query evaluation timestamps when evenly spaced:**

\[
E=\left\lfloor \frac{end-start}{step}\right\rfloor+1
\]

**Subquery positions inside one range (approximate model):**

\[
K\approx \frac{range}{resolution}
\]

**New recording rule samples written per day (when continuous):**

\[
N_{\text{recorded/day}}\approx
N_{\text{output series}}\cdot \frac{86400}{evaluation\ interval}
\]

**Caveat:** these are initial sizing equations, **not exact CPU/RAM/disk I/O models**. Window overlap, caching, histograms, series churn, block/index layout, backend networking, and engine optimizations strongly affect measured numbers.

### 12.4. Official Prometheus Documentation

1. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): matchers, lookback/staleness, `query_range` vs. instant, subquery syntax/resolution, slow query warnings.
2. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `query`/`query_range`, timeout, limit, `stats=all`, `query-cost` estimate/actual, and `cost_limit` errors on supported versions.
3. [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `irate`, `avg/max/quantile_over_time`, histogram-specific behavior.
4. [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by/without`, vector matching, aggregation, `topk`.
5. [Prometheus — Query log guide](https://prometheus.io/docs/guides/query-log/): `query_log_file`, query timings, log format, rotation, self-monitoring.
6. [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): `promql-per-step-stats`, `query-cost`, scope, and version dependencies.
7. [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape/evaluation intervals, `query_log_file`, and `query_max_series`/`query_max_samples_read`/`query_max_duration` where supported.
8. [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB head/WAL/chunks/index, retention, block compaction, historical query context.
9. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): cadence, recording rule evaluation, output limits.
10. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert expressions, `for`, stability requirements.
11. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): metric name, labels, time series identity.
12. [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): metric units and cardinality-safe label design.
13. [Prometheus — Subquery Support (official blog)](https://prometheus.io/blog/2019/01/28/subquery-support/): subquery motivation, syntax, nested examples, independent alignment, performance notes.
14. [Prometheus — Query examples](https://prometheus.io/docs/prometheus/latest/querying/examples/): practical PromQL aggregations and `topk`.

### 12.5. Related Grafana Documentation

15. [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): Range/Instant/Both, Min step, Query inspector.
16. [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__interval` and `$__rate_interval`, link to scrape interval.
17. [Grafana — Panel inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): retrieving resolved queries, timings, and pre/post-transform data on supported versions.

**Version note:** **/api/v1/query_cost**, **/api/v1/query_range_cost**, and **query_max_series/query_max_samples_read/query_max_duration** in recent documentation require the **query-cost feature flag** and a supporting Prometheus version. Depending on your backend, they may not exist or may expose a different schema. Always verify version support for subqueries and query functions, especially with native histograms or experimental features.

**Conclusion:** PromQL performance cannot be deduced from output series counts or a single latency measurement. Heavy queries stem from **oversized S via broad matchers, overly long W, overly dense E, or stacked subquery layers**, compounded by I/O, caches, remote fanout, and concurrency. Reliable optimization means **narrowing to the right population, choosing intentional windows and resolutions, measuring real stats/cost, and preserving Counter resets and SLO semantics** before materializing or swapping backends. A faster query that drops vital data, hides spikes, or double-counts traffic is not a successful optimization.

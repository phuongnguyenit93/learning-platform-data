# Estimating Series Count from Realistic Label Combinations

## 1. Why Does Multiplying All Labels Usually Skew Forecasts?

In Prometheus, **a time series is identified by the metric name and the complete set of labels**. Each new label or distinct label value can create an additional series. Prometheus samples these series on each scrape interval, stores them in the TSDB, and serves PromQL queries, recording/alerting rules, and Grafana.

When designing metrics, a common quick calculation is:

```text
Max series count ≈ values of label A × B × C × ... × instance count
```

That multiplication only yields an **upper bound when every combination is possible and actually exported**. In practice, many label dimensions are **dependent** or **mutually exclusive**. For example, the `/orders` route only accepts `POST`, whereas `/health` only accepts `GET`; HTTP status `201` does not occur on every route. Multiplying total counts of `method × route × status` often counts impossible combinations.

Conversely, naive multiplication can also **underestimate** if it omits labels attached by Prometheus (`job`, `instance`, `cluster`), replica counts, classic histogram buckets, extra metrics emitted by instrumentation, or labels that change on every request.

This lesson belongs to the **Metric Design** section of the `OBSERVABILITY_METRICS_PROMETHEUS` module: the goal is to forecast series counts **from combinations that can genuinely exist**, measure them back with PromQL, and use those estimates to select labels, scrape intervals, metric types, retention, and operational thresholds appropriately.

### Distinguishing Four Quantities

| Quantity | Unit | Operational Meaning |
| --- | --- | --- |
| **Unique series** | series | One metric name + full set of label pairs; a new combination creates a new series |
| **Currently queryable series** | series at evaluation time | Set of series returned by a PromQL selector; may exclude stale series |
| **Collected samples** | samples/s, samples/day | Each series can be sampled repeatedly; depends on `scrape_interval` |
| **Series churn** | new series/s, new/day | Rate of generating new identities; can be high even when active series count is small |

**100 series scraped 1,000 times are still 100 identities, yet they can generate around 100,000 samples.** Both series count and sample volume must be estimated because they put different pressures on RAM, WAL, index, TSDB blocks, remote write, and query cost.

## 2. The Right Formula: Counting Valid Combination Sets

For a metric `m` on a target `t`, let:

- `L(m,t)` be **the set of label value combinations that can actually be exported** on that target.
- `|L(m,t)|` be the number of distinct elements in that set.
- `T` be the set of targets scraped by Prometheus.

If target labels distinguish sources and no identity collisions occur, the expected series count for that metric is:

\[
N_m = \sum_{t \in T} |L(m,t)|
\]

If all targets export **the exact same set** of `K_m` combinations and all are distinctly labeled, the formula simplifies to:

\[
N_m = |T| \times K_m
\]

Only when labels are genuinely independent and every combination is emitted do we have:

\[
K_m \leq \prod_{i=1}^{n} |V_i|
\]

Where `V_i` is the set of possible values for the `i`-th label. The **≤** sign reminds us that **the Cartesian product is an upper bound**, not automatically the number of existing series.

Two critical conditions:

1. **Count the labels actually stored after scraping and relabeling.** Labels dropped before TSDB ingestion are not part of the identity; labels added by Prometheus must also be counted.
2. **Calculate per metric and sum them.** Counters, gauges, histograms, info metrics, or recording rules create separate series; do not apply one multiplication of all labels across the entire job.

### Diagrammatic View

```mermaid
flowchart TD
    A["Quantity to measure"] --> B["Metric name and metric type"]
    B --> C["Valid business label combinations"]
    C --> D["Coverage by target / replica"]
    D --> E["Labels after scrape & relabeling"]
    E --> F["Series count for metric"]
    F --> G["Sum across metrics in job"]
    G --> H["Samples/sec by scrape_interval"]
    G --> I["New series over time (churn)"]
    H --> J["TSDB capacity & performance"]
    I --> J
```

## 3. Realistic Example: An API with Non-Independent Routes and Statuses

Suppose the `checkout-api` system is deployed across **two clusters**, with **three instances** per cluster. The total target count is `2 × 3 = 6`. All targets belong to one scrape job and carry the corresponding `cluster` and `instance` labels.

The application has four valid `method/route` pairs, producing HTTP statuses as follows:

| Method | Route Template | Statuses Actually Generated | `(method,route,code)` Combinations |
| --- | --- | --- | ---: |
| GET | `/orders/:id` | 200, 404, 500 | 3 |
| GET | `/health` | 200 | 1 |
| POST | `/orders` | 201, 400, 500 | 3 |
| PATCH | `/orders/:id` | 200, 409, 500 | 3 |
| **Total** | **3 distinct routes** | **6 distinct status codes** | **10 combinations** |

Result:

```text
Actual combination list per instance: 3 + 1 + 3 + 3 = 10
Target count: 2 clusters × 3 instances/cluster = 6

Counter estimate:
10 combinations/target × 6 targets = 60 series

Naive Cartesian multiplication:
3 methods × 3 routes × 6 codes × 6 targets = 324 series

324 is the theoretical ceiling from value sets; 60 is the forecast
if all 10 valid combinations are actually exported on every target.
```

Thus, **naive multiplication overestimates by 5.4x** in this scenario. Still, `60` is not guaranteed to be the exact number of series present at observation time:

- Labeled Counters typically only create series once that combination **is initialized** or receives at least one request, depending on the client library. Before then, the actual count may be **less than 60**.
- Some instances may never serve `PATCH` requests; in that case they do not create the corresponding three PATCH combinations.
- The application might emit additional error codes (502, 503), expanding the combination set beyond initial assumptions.
- If a new **target label** such as `version` exists, series identities change per deployed version and generate new identities; even if active series count stays similar, churn can increase.

### Why Not Multiply Further by `cluster=2`?

In this example, `instance` already represents the six endpoints located across the two clusters; each instance belongs to **exactly one cluster**. The set of `(cluster,instance)` pairs has only six elements:

```text
(cluster-a, api-a1)  (cluster-a, api-a2)  (cluster-a, api-a3)
(cluster-b, api-b1)  (cluster-b, api-b2)  (cluster-b, api-b3)
```

Multiplying `6 instances × 2 clusters = 12` would count pairs that **do not exist**. If both clusters happen to reuse the instance name `api-1`, you must count **six unique `(cluster,instance)` pairs**, rather than relying on the count of `instance` values alone. That is why you need to list the **actual target key** and dependency relationships before multiplying.

## 4. Estimating Separately by Metric Type

The example system needs to monitor three questions: how many requests have been processed, how many requests are currently running, and what the latency distribution is.

| Metric | Type | Business Labels | Combinations/Target |
| --- | --- | --- | ---: |
| `checkout_http_requests_total` | Counter | `method`, `route`, `code` | 10 |
| `checkout_requests_in_flight` | Gauge | `method`, `route` | 4 |
| `checkout_request_duration_seconds` | Classic Histogram | `method`, `route` | 4 before counting component series |

Suppose the histogram has **5 finite buckets** with thresholds `0.1`, `0.3`, `0.5`, `1`, and `2.5` seconds. A classic histogram emits:

- 5 `_bucket` series corresponding to the finite boundaries.
- 1 `_bucket{le="+Inf"}` series.
- 1 `_sum` series and 1 `_count` series.

Therefore **each `(method,route)` combination has `5 + 1 + 1 + 1 = 8` series**, assuming full initialization/export.

```text
Counter    = 10 combinations × 6 targets            =  60 series
Gauge      =  4 combinations × 6 targets            =  24 series
Histogram  =  4 combinations × 8 series × 6 targets = 192 series
                                                      ----------
Total for these application metrics                 = 276 series
```

**276 series** is the forecast under the assumption that all required combinations are exported across all six targets with no extra labels. This number **excludes** `up`, auto-generated `scrape_*` metrics, process/runtime metrics, other exporters, or recording rules.

### What If We Add the `code` Label to the Histogram?

The histogram originally had 4 `method/route` pairs. When adding `code`, instead of blindly multiplying by 6 status codes for every pair, use the **10 valid triples**:

```text
Before adding code:  4 × 8 × 6 = 192 series
After adding code:  10 × 8 × 6 = 480 series
Difference:                     +288 series
```

You may need `code` to compare latency between successful and failed requests, but that must be a deliberate decision driven by an operational question. If you only need latency by route, adding `code` increases storage and PromQL cost without adding much analytical value.

### Classic Histograms, Native Histograms, and Summaries Have Different Multipliers

| Type | Series per Exported Label Combination | Notes |
| --- | --- | --- |
| Counter | 1 | Label sets may appear only after the first event |
| Gauge | 1 | Can be initialized as soon as a worker starts |
| Classic histogram | `B + 3`, with `B` finite buckets plus `+Inf` | One base metric generates `_bucket`, `_sum`, and `_count` series |
| Native histogram | Typically **1 native histogram series** | Each sample holds its own bucket structure; sample size differs from a float |
| Summary with `_sum`, `_count` only | 2 | Some client libraries do not emit quantiles |
| Summary with `Q` configured quantiles | `Q + 2` | Each `quantile` label value creates a series; quantiles cannot be aggregated across instances |

If a client/exporter emits **both native and classic histograms concurrently** for compatibility, you must sum **both branches** in your plan. Even though native histograms usually reduce **series count** compared to classic histograms, you cannot infer the reduction ratio in **bytes/second** directly from series count, because native samples contain richer bucket structures.

## 5. From Series Count to Sample Volume by Scrape Interval

If all **276 series** in the example produce one sample per successful scrape on a 15-second interval running 24 hours continuously:

```text
Scrapes per day         = 86,400 / 15 = 5,760 times/target
Average total samples/s = 276 / 15    = 18.4 samples/s
Samples/day             = 276 × 5,760 = 1,589,760 samples
Samples/15 days         = 1,589,760 × 15 = 23,846,400 samples
```

This is a **sample volume forecast for the three application metrics** assuming they are always exported; it is not an exact disk size. If a series has not yet been created, is dropped via relabeling, becomes stale, or fails to scrape, actual sample counts change. Conversely, auto-generated metrics, process metrics, rules, and additional jobs push total ingestion higher than this forecast.

Bytes per sample is **not constant**: label count, value length, chunk compression, WAL, index, churn, native histograms, retention, compaction, and remote write all play a role. To translate into RAM/disk or backend cost, benchmark directly on the system under representative load rather than applying a fixed constant to every workload.

### How Series and Samples Change on Scale-Out

If scaling from six to nine targets with the same 46 series/target as in the example:

```text
Series/target = 10 Counter + 4 Gauge + 4×8 Histogram = 46

6 targets => 276 series
9 targets => 414 series
Difference => +138 series

Daily sample increase from 3 added targets:
138 × 5,760 = 794,880 samples/day (15s scrape)
```

Scale-out is only roughly linear when targets have nearly identical combination coverage. If sharding by tenant or route, each target may export only **a subset** of the label set, and the formula must fall back to **summing the combination sets across individual targets**.

## 6. Three Types of Label Dependencies to Identify

### A. Functional Dependency

`route` can determine the valid `method` set; `method + route` determines the `code` set. The condition can be written as:

```text
Valid(method, route, code)
  = requests with this triple can occur and are instrumented

Combinations/target
  = count distinct (method, route, code) satisfying Valid
```

Do not count `POST /health` if the route does not support POST. Nor should you count every status code for every route.

### B. Hierarchical Dependency

`cluster → namespace → instance` or `region → cluster → pod` can form a tree relationship. An instance belongs to only one cluster at a time, so you must not multiply the cluster count by the **total instances already counted**. When combining data from multiple environments, count **targets with distinct full keys** such as `(environment,cluster,instance)`.

### C. Uneven Coverage

Some label combinations exist only on specific targets. For instance, one instance only serves `GET /health`, while another serves all routes; the series count is:

```text
Instance A: 1 combination
Instance B: 10 combinations
Instance C: 7 combinations
...
Total = sum of combinations across each instance
```

Here, using `N_m = Σ |L(m,t)|` is much more accurate than taking "10 combinations/target × target count." In heavily sharded systems, counting **per-shard combination sets** is a mandatory step.

## 7. Measuring Existing Combinations with PromQL

Forecasts from API specs should be compared against live data. On a Prometheus scraping job `checkout-api`, you can start with the following expressions.

### Counting Current Series by Metric Name

```promql
# Count counter series currently selectable at query time
count(checkout_http_requests_total{job="checkout-api"})

# Count by (cluster, instance) pair to see which targets emit many labels
count by (cluster, instance) (
  checkout_http_requests_total{job="checkout-api"}
)

# Count by route to spot routes with many methods/codes
count by (route) (
  checkout_http_requests_total{job="checkout-api"}
)

# Count series by metric name across the checkout group
count by (__name__) (
  {job="checkout-api",__name__=~"checkout_.*"}
)
```

`count by (route)` returns the **series count**, not total requests. For instance, `/orders/:id` with 2 methods, multiple codes, and six instances can have many series even while serving very few requests.

### Counting Distinct Business Combinations

```promql
# Which (method, route, code) triples are currently appearing?
count by (method, route, code) (
  checkout_http_requests_total{job="checkout-api"}
)

# How many distinct business triples exist after dropping instance/cluster dimensions?
count(
  count by (method, route, code) (
    checkout_http_requests_total{job="checkout-api"}
  )
)
```

The inner expression counts **the set of triples** present on at least one target; the outer expression counts how many triples there are. Assuming all targets export all combinations, the result is `10`. This does not prove that **every target** has all 10 triples; cross-check by `cluster,instance` to verify coverage.

### Counting Classic Histograms Separately

```promql
# How many bucket series are currently visible?
count(checkout_request_duration_seconds_bucket{job="checkout-api"})

# Across how many combinations does each le value appear?
count by (le) (
  checkout_request_duration_seconds_bucket{job="checkout-api"}
)

# _sum and _count series must be added separately to the forecast
count(checkout_request_duration_seconds_sum{job="checkout-api"})
count(checkout_request_duration_seconds_count{job="checkout-api"})
```

If you observe `count(_bucket)=144`, `count(_sum)=24`, and `count(_count)=24`, the histogram total is `192`. Do not interpret each line in `_bucket` as "one request," because bucket values are cumulative counts; `count()` only counts the **series identities** returned.

### Counting Multiple Series Created Over a Time Window

```promql
# Number of counter series with at least one sample in the last 24 hours
count(
  count_over_time(checkout_http_requests_total{job="checkout-api"}[24h])
)
```

The result can exceed `count(checkout_http_requests_total{...})` at the same instant because range queries also see series that **had samples previously but have since disappeared**. This is a simple way to spot churn, though wide range queries over many series can be heavy; narrow the job/metric scope, shrink the range, and prefer TSDB statistics on high-cardinality systems.

**Measurement limitation:** instant PromQL only counts series selectable at evaluation time; it cannot count combinations that may appear in the future. Not seeing a `code="500"` series may simply mean **no errors have occurred yet** or the labelset is uninitialized—it does not prove that combination cannot exist.

## 8. Reconciling Series Count Against Scrape Samples and TSDB Metrics

Prometheus emits metrics that track collection and storage. They help validate your estimation model:

```promql
# Samples Prometheus received from each target before metric relabeling
scrape_samples_scraped{job="checkout-api"}

# Samples remaining after metric relabeling from each target
scrape_samples_post_metric_relabeling{job="checkout-api"}

# New series in a scrape, useful for detecting target churn
scrape_series_added{job="checkout-api"}

# Series currently in the TSDB head of the Prometheus server itself
prometheus_tsdb_head_series

# Rate of new series creation in the TSDB head, when Prometheus scrapes itself
rate(prometheus_tsdb_head_series_created_total[5m])
```

| Source | What Does It Count? | Why Might It Differ from Your Calculation? |
| --- | --- | --- |
| `count(metric)` | Metric series matching the selector at query time | Excludes old stale series or combinations never emitted |
| `scrape_samples_scraped` | Samples from endpoint in one scrape | Includes every metric returned by the exporter before metric relabeling |
| `scrape_samples_post_metric_relabeling` | Samples remaining after metric relabeling | Can be lower when `drop` is configured; some auto-generated scrape metrics are handled separately |
| `scrape_series_added` | New series added by a single scrape | Signals series churn, not the target's total series count |
| `prometheus_tsdb_head_series` | Series in the server's TSDB head | May contain series no longer visible to instant queries |

You can also inspect **Status → TSDB Status** in the Prometheus UI or the **`/api/v1/status/tsdb`** endpoint. This page/API helps find metrics with the most series, labels with the most values, and frequently occurring label/value pairs. Those stats are a snapshot of TSDB state, not a map of combinations that *will* appear later.

Reconciliation workflow:

1. Use `count()` to see **how many series currently exist** for the target metric.
2. Use `count by (cluster,instance)` to spot differences across targets.
3. Use `count by (method,route,code)` to find **the valid combinations that have actually appeared**.
4. Use `scrape_samples_*` to check total samples per scrape, including metrics outside your immediate focus.
5. Use TSDB head stats, `series_created`, and historical data to check **churn and growth**.

## 9. Series Churn: Low Active Series Can Still Be Very Expensive

Consider this dangerous design:

```text
checkout_http_requests_total{route="/orders/:id",request_id="req-0001"} 1
checkout_http_requests_total{route="/orders/:id",request_id="req-0002"} 1
checkout_http_requests_total{route="/orders/:id",request_id="req-0003"} 1
```

If each request carries a unique `request_id`, **each request spawns a different series identity**. Suppose the system receives an average of 300 requests/second:

```text
New series/sec ≈ 300
New series/min ≈ 300 × 60 = 18,000
New series/day ≈ 300 × 86,400 = 25,920,000
```

This is the **potential number of identities generated** if every request actually creates and retains/exports a series; it does not guarantee Prometheus will scrape every single one. If the application evicts labels rapidly before the next scrape, many series may **never be sampled**, yet instrumentation still creates load at the source. If the application retains them, exposition and scrape payloads can explode.

Similarly, using `user_id`, `order_id`, `session_id`, full URLs with query strings, or raw error message strings typically creates very high cardinality. Even when targets restart often and the "currently active" series count looks modest, **continuous creation/eviction of identities** still increases work for the head, WAL, index, and remote write.

### Discovery Metadata Labels Can Also Cause Churn

Labels like `pod_uid`, `container_id`, commit SHA, or Pod names with dynamic suffixes can be reasonable for lookup when needed, yet every Pod recreation can **change series identities**, even when `job` and functionality stay identical.

Not all dynamic labels should be removed: `instance` helps distinguish sources when scraping multiple replicas. Instead, decide **which labels must exist for debugging** and **which labels belong only in logs/traces**, while tracking the series created per rollout.

## 10. Accounting for Relabeling, Rules, and External Storage Systems

The series identities stored in the TSDB are determined after the following stages:

```mermaid
flowchart LR
    A["Instrumentation<br/>application labels"] --> C["HTTP /metrics"]
    B["Discovery + relabel_configs<br/>target labels"] --> D["Scrape"]
    C --> D
    D --> E["metric_relabel_configs<br/>filter or relabel samples"]
    E --> F["Local TSDB"]
    F --> G["PromQL + recording rules"]
    G -->|result series| F
    F --> H["Optional remote_write"]
```

- **`relabel_configs`** processes targets *before scraping*: if a target is dropped, none of its series are scraped. Target labels added here can increase distinct identities across targets.
- **`metric_relabel_configs`** processes samples after scraping, before ingestion: it can **drop unneeded series**, reducing stored series count, though it does not shrink the samples generated and sent over HTTP by the exporter for that scrape.
- **Never drop a distinguishing label and expect Prometheus to sum values automatically.** Two series with different labels forced into the same identity can produce **duplicate samples at the same timestamp** or ingestion errors. To aggregate, use `sum by (...)` in PromQL or change instrumentation at the source.
- **Recording rules** create **new series** from expression results. For example, `job:checkout_http_requests:rate5m` with the `job` label creates one additional series per valid job, without automatically deleting the source Counters.
- **`external_labels`** primarily attach labels when Prometheus communicates with external systems (such as remote write or Alertmanager) and do not increase series inside the local TSDB by default. When sizing a **remote backend**, account for its labels and its own deduplication behavior separately.

In architectures with federation, remote write, or multiple Prometheus servers scraping the same source, distinguish **"series per TSDB"** from **"series seen by the centralized store."** A backend receiving data from two Prometheus servers with different source labels may see two identities even when monitoring the same target.

## 11. Choosing Label Granularity to Reduce Cardinality While Still Answering Questions

For an API, pick labels along the **dimensions genuinely needed for filtering, aggregation, or alerting**:

| Need | Usable Design | Design to Avoid |
| --- | --- | --- |
| Error rate by route | `route="/orders/:id"` and `code="500"` | `route="/orders/87123"` |
| Throughput by method | `method="POST"` | Creating a new metric name for every raw URL |
| p95 latency by route | Histogram with template `route` | Attaching `request_id` to the histogram |
| Track deployment groups | `environment`, `cluster`, `service` | Commit SHA label on all series when per-build breakdown isn't needed |
| Look up a specific failed request | Use traces/logs with request ID | Putting request ID in metric labels |
| SLO ≤ 300 ms | Classic histogram with `le="0.3"` bucket | Creating excessive buckets that serve no analysis |

Practical measures:

1. **Normalize routes** into stable templates; never put transaction IDs or HTTP query values into labels.
2. **Limit dimensions on histograms**; each added dimension multiplies by the bucket count when using classic histograms.
3. **Count valid combinations instead of multiplying isolated label counts** to avoid wrong estimates when dimensions depend on each other.
4. **Control metric sources** and label boundaries; if labels have unbounded values, fix instrumentation or operational design.
5. **Load-test and observe the real TSDB** to tune series budgets, sample rates, and retention.

Prometheus offers the `sample_limit` parameter in `scrape_configs` to cap accepted samples after metric relabeling for a scrape; exceeding it can **fail the entire scrape**, so it is a safeguard, not an automatic cardinality reduction mechanism:

```yaml
scrape_configs:
  - job_name: checkout-api
    scrape_interval: 15s
    sample_limit: 5000  # example limit; evaluate against actual load
    static_configs:
      - targets: ["checkout-1:8080", "checkout-2:8080"]
```

Do not blindly set `sample_limit: 5000` everywhere out of habit. If a healthy target emits 6,000 samples, that limit breaks monitoring for the target. Measure `scrape_samples_post_metric_relabeling`, factor in expected growth, and set alerts/thresholds accordingly.

## 12. Estimation and Monitoring Workflow Before Moving Metrics to Production

### Step 1 — Build a Metric Identity Table

For each metric, document:

| Property | Example |
| --- | --- |
| Metric name | `checkout_http_requests_total` |
| Metric type | Counter |
| Unit, semantics | Completed requests since last reset |
| Declared labels | `method`, `route`, `code` |
| Target labels | `job`, `instance`, `cluster` |
| Valid combination set | 10 triples per the route/method/code table |
| Target count, coverage | 6 targets; assuming all 10 triples per target |
| Series forecast | 60 |
| Scrape interval | 15 seconds |

### Step 2 — Count Valid Business Value Tuples

For `(method,route,code)`, enumerate each valid method/route pair and the response codes it can produce. If automation is helpful, use logs/test traffic or application schemas to list **distinct tuples**; never treat `distinct(method) × distinct(route) × distinct(code)` as the actual series count.

### Step 3 — Multiply by Per-Target Coverage

If sharded, record the combination count per target. If all replicas export the full set, multiply by target count. Ensure target labels uniquely distinguish each source in the TSDB.

### Step 4 — Add Per-Metric-Type Multipliers

For classic histograms, count finite buckets + `+Inf` + `_sum` + `_count`. For summaries, count quantiles actually emitted by the client. For native histograms, also check whether classic histograms are dual-emitted.

### Step 5 — Forecast Ingestion and Growth

Estimate `samples/s ≈ total scraped series / scrape_interval`, and evaluate scenarios for scale-out, new routes, added labels, and higher scrape frequencies. Sample forecasts are only an input for **measuring** RAM, WAL, disk, query latency, and remote-write load.

### Step 6 — Measure, Compare, and Update the Forecast

When running in staging or production, cross-check `count()`, `count by (...)`, `scrape_samples_*`, `scrape_series_added`, and `prometheus_tsdb_head_series`. If major discrepancies appear, look for omitted combinations, target-added labels, series-generating rules, and churn.

## 13. Calculation Exercises

### Exercise A — Dependent Labels

A worker has two job types:

- `email` only has statuses `success` and `retry`.
- `payment` has statuses `success`, `retry`, and `failed`.

Each job type exposes `worker_jobs_total{type,status}` across **4 instances**, with every combination exported.

**Question:** How many series are there? Is multiplying `2 types × 3 statuses × 4 instances` correct?

**Answer:** `2 + 3 = 5` valid combinations per instance; `5 × 4 = 20` series. Naive multiplication yields `24` because it counts the non-existent `email,failed` combination.

### Exercise B — Histograms and Daily Samples

An API has **6 valid `(method,route)` combinations**, **3 instances**, a classic histogram with **7 finite buckets**, and a 30-second scrape interval. Assume all series are continuously exported.

**Question:** How many histogram series exist? How many samples/day does this histogram metric generate?

**Answer:**

```text
Per combination: 7 finite buckets + 1 +Inf + 1 sum + 1 count = 10 series
Series count: 6 × 3 × 10 = 180
Scrapes/day/target: 86,400 / 30 = 2,880
Samples/day: 180 × 2,880 = 518,400
```

### Exercise C — Cardinality When Adding a Tenant Label

A metric currently has 60 series across the fleet. The team wants to add `tenant_id` with 2,000 tenants; suppose **every tenant appears on every existing combination**.

**Question:** What is the new series ceiling, and should this label be added?

**Answer:** `60 × 2,000 = 120,000 series` for this metric alone assuming full coverage; actual combinations may be fewer. That jump is still massive compared to 60 series, so only consider it when there is a clear requirement to aggregate/alert by tenant, coverage has been measured, and capacity can support it. Per-tenant details are often better suited to business analytics systems.

### Exercise D — Difference Between Series and Samples

A service has 2,000 stable series scraped every 10 seconds. No new series are created over one hour.

**Question:** After one hour, how many series identities exist, and roughly how many samples?

**Answer:** Still **2,000 series identities**. Sample count is roughly `2,000 × (3,600/10) = 720,000` if all series are exported on every successful scrape. Series count is not sample count.

## 14. Checklist When Reviewing Metric Designs

1. Do you know the **final label set in the TSDB**, including both application labels and target labels?
2. Have you listed **valid** combinations by route/method/status instead of multiplying unconditionally?
3. Are there **hierarchical label dependencies** (cluster/instance/namespace) or uneven sharding?
4. Have you multiplied accurately by the **component series count** of classic histograms or summaries?
5. Have you included **Counters/Gauges/info metrics**, scrape metadata, and recording rules?
6. Have you estimated **samples/s** for the scrape interval and scale-out scenarios?
7. Are there high-variance labels generated per request/tenant/pod that cause **series churn**?
8. Have you distinguished **series that never existed, stale series, head series**, and series currently returned by PromQL?
9. Have you measured with `count by(...)`, `scrape_samples_*`, and TSDB stats before locking the budget?
10. Have you tested label changes, route additions, instance changes, and retention to understand **growth headroom**?

The key takeaway: **series count is the number of identities actually exported and stored**, not the number of isolated label values. Compute it from **valid combinations per target**, add the series generated by each metric type, and verify against Prometheus measurements. Doing so keeps labels aligned with PromQL and Grafana needs while making TSDB performance, cardinality, and costs predictable.

### Official References

- [Prometheus – Data model](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus – Instrumentation](https://prometheus.io/docs/practices/instrumentation/)
- [Prometheus – Metric types](https://prometheus.io/docs/concepts/metric_types/)
- [Prometheus – PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Storage](https://prometheus.io/docs/prometheus/latest/storage/)

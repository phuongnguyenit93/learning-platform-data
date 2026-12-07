# Label-Set Churn Rate and the Cost of Creating New Series

## Lesson Objectives

In Prometheus, a time series does not have just a *metric name*: it is identified by the **metric name and the full set of label–value pairs**. If the label set changes continuously, Prometheus has to ingest many distinct series, even when all of them describe the exact same kind of business event.

For example, an application exposes a counter measuring HTTP requests:

~~~text
http_requests_total{job="checkout-api",route="/orders/{id}",code="200"} 100
~~~

If every request attaches a unique `request_id`:

~~~text
http_requests_total{job="checkout-api",route="/orders/{id}",code="200",request_id="req-000001"} 1
http_requests_total{job="checkout-api",route="/orders/{id}",code="200",request_id="req-000002"} 1
http_requests_total{job="checkout-api",route="/orders/{id}",code="200",request_id="req-000003"} 1
~~~

then each `request_id` value creates **a new time series**. A dashboard that only needs request rate by route can inadvertently force the TSDB to manage hundreds of thousands of transient series.

This lesson belongs to the **Performance** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, connecting label design to scraping, discovery/relabeling, TSDB/WAL, PromQL, recording rules, Grafana, and operational cost.

After this lesson, you will be able to:

1. Distinguish **cardinality**, **churn (rate of series creation and removal)**, ingested samples, and target count.
2. Explain why low current cardinality can still accompany high churn and heavy TSDB load.
3. Identify sources of dynamic labels: request IDs, raw paths, session IDs, pod UIDs, container/task IDs, rollout hashes, and self-changing exporter labels.
4. Monitor `prometheus_tsdb_head_series_created_total`, `...removed_total`, `...head_series`, and `scrape_series_added` with accurate semantics.
5. Estimate cost by **new series created/second, samples/series, label-set size, scrape cadence**, and retention.
6. Distinguish impacts on RAM, CPU, inverted index/postings, WAL, compaction, remote write, and queries.
7. Investigate churn sources by job/instance using scrape metrics and TSDB cardinality analysis.
8. Fix instrumentation with bounded, stable labels and explicit metric contracts; use controlled relabeling when the source cannot yet be modified.
9. Design alerts, safety limits, and rollout plans that avoid losing critical telemetry.
10. Practice scenario analysis, read PromQL, and complete a production checklist.

**Key message:** **Having many existing series** and **creating too many new series every second** are two different problems. You must measure and control both **count** and **label-set churn rate**.

## 1. Concepts You Must Distinguish

### 1.1. Time Series Identity Is the Entire Label Set

Under the Prometheus data model, a time series is identified by its metric name and labels:

~~~text
http_requests_total{job="api",instance="a:8080",method="GET",route="/orders",code="200"}
~~~

Changing one label pair changes the identity:

~~~text
http_requests_total{job="api",instance="a:8080",method="GET",route="/orders",code="500"}
~~~

The two samples above belong to **two different series** because `code` differs. If only the **sample value** changes on the same label set, that is a **new sample of the same series**, not a new series.

The metric name actually participates in identity as the special `__name__` label. External, target, and metric labels after relabeling stages affect the actual stored label set.

### 1.2. Cardinality: How Many Identities Must Be Managed?

In this lesson, let:

\[
C_{\text{head}}(t)=\text{number of time series currently in the TSDB head at time }t.
\]

Common observation signal:

~~~promql
prometheus_tsdb_head_series
~~~

This is the **series count in the head**, not active targets, requests/second, or total distinct series ever seen across the entire retention period. A series that stopped emitting samples can remain in the head until GC/truncation removes it; therefore do not call `head_series` "series actively sending samples right now."

### 1.3. Churn: How Many New Series per Unit of Time?

Let:

\[
\lambda_{\text{create}} =
\frac{\text{number of new series creations in an interval}}{\text{interval length in seconds}}.
\]

The unit is **series/second**. Inside a Prometheus server, it can be estimated from:

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

This metric is a **counter of series creation events in the head**, not an HTTP request counter. Note that when a process restarts, counters reset and series can be rebuilt: correlate `up`, `process_start_time_seconds`, deployments, and external monitoring data when analyzing churn around restarts.

Removal rate from the head, usually tied to head truncation/garbage collection:

~~~promql
rate(prometheus_tsdb_head_series_removed_total[5m])
~~~

**Do not equate** "series removed from head" with "the application just stopped emitting that label on the current scrape." Removal depends on how the TSDB retains series and compaction/truncation cycles.

### 1.4. Comparing Four Quantities

| Indicator | Question | Unit | Read via |
|---|---|---|---|
| Head cardinality | How many series are currently in the head? | series | `prometheus_tsdb_head_series` |
| Creation churn | How many new identities must the head create per second? | series/s | `rate(...series_created_total[5m])` |
| Removal | How many identities are removed from the head per second? | series/s | `rate(...series_removed_total[5m])` |
| Sample ingest | How many new samples are appended per second? | samples/s | `rate(...head_samples_appended_total[5m])` |
| Scrape-target churn | How many new identities does one target produce per scrape? | series/scrape | `scrape_series_added` |

For `head_samples_appended_total`, newer Prometheus releases may include a `type` label such as float/histogram; when aggregating across sample types, intentionally keep or exclude `type`.

### 1.5. "Low Churn" Does Not Mean "Low Cardinality"

Two hypothetical systems with the same current series count:

| | System A | System B |
|---|---:|---:|
| Recent `head_series` | 100,000 | 100,000 |
| Average new series created | 2/s | 100/s |
| Series created in 1 hour | 7,200 | 360,000 |
| Context | Many stable per-job counters | Labels changing per task/session |
| Main risk | Cost of holding many series | Cost of identity creation/churn, WAL/index/GC |

Numbers merely illustrate two workload shapes, not benchmarks. **The same 100,000-series snapshot** reveals nothing about churn over the past hour. Churn can also drive significant cost even if head series count barely grows because older series age out along their lifecycle.

## 2. How Do Label Sets Change?

### 2.1. Changing Sample Value, Keeping Labels: No New Identity

~~~text
queue_depth{job="checkout",instance="a:8080"} 10
queue_depth{job="checkout",instance="a:8080"} 11
queue_depth{job="checkout",instance="a:8080"} 12
~~~

If these lines correspond to scrapes at different timestamps, they all belong to **one series**. Prometheus appends more samples to the same identity.

Counter resets do not create new series either when labels stay unchanged:

~~~text
requests_total{job="checkout",instance="a:8080"} 1500
requests_total{job="checkout",instance="a:8080"} 1
~~~

`rate()` handles resets across samples of the same series; a **value reset** is different from **identity churn**.

### 2.2. Changing One Label Value: New Series

~~~text
queue_depth{job="checkout",instance="a:8080",deployment="blue"} 10
queue_depth{job="checkout",instance="a:8080",deployment="green"} 11
~~~

Two distinct series. The old series does not vanish from the TSDB immediately just because a new label appeared.

Common situations:

- New pods/containers carry different `pod`, `container_id`, or `pod_uid` labels.
- Relabeling copies deployment hashes or rollout revisions onto metrics.
- Exporters attach timestamps, random tokens, or task-run IDs to labels.
- Routers/SDKs emit `route="/orders/109381"` instead of `route="/orders/{id}"`.

### 2.3. Particularly Dangerous Dynamic Labels

| Label | Good values (bounded) | Risky values |
|---|---|---|
| `route` | `/users/{id}`, `/orders/{id}` | `/users/8432` |
| `method` | GET, POST, PUT, DELETE | Randomly generated strings |
| `code` | 200, 404, 500 or 2xx/5xx class | Text containing per-request detail IDs |
| `region` | ap-southeast-1, eu-west-1 | Frequently changing full hostnames |
| `tenant_tier` | free, standard, enterprise | Unbounded `tenant_id` |
| `task_type` | import, export, reconcile | Unique `task_id` per run |
| `exception_class` | TimeoutError, ValidationError | Full exception message containing IDs |
| `pod` | Pod name when drilldown is needed | Pod UID across too many long-lived metrics |
| `build_version` | Slow-changing release version | Build timestamp changing every minute |

A label **whose value stays stable for 10 minutes** can still generate heavy churn if its value changes on every deployment and multiplies across thousands of metrics.

### 2.4. Cardinality Across Multiple Dimensions Is Multiplicative

Suppose a metric has labels with maximum value counts:

~~~text
method = 4
route  = 100
code   = 8
region = 3
instance = 50
~~~

If every combination occurs, the combinatorial maximum number of identities is:

\[
4\times100\times8\times3\times50=480{,}000.
\]

A system rarely generates all 480,000: many combinations never happen. Yet this represents the **explosion potential** when dimensions multiply.

Adding `user_id` with 100,000 values can multiply that theoretical ceiling by 100,000× if enough combinations are observed. Never judge a new label solely by saying "it only has a few values per minute."

### 2.5. Kubernetes Labels: Reasonable Churn vs. Avoidable Churn

Pod replacement creating some new identities is **normal behavior** when metrics retain `pod` or `instance`; it enables inspecting individual replicas. Problems arise when:

- Pod churn spikes abnormally due to `CrashLoopBackOff`.
- An expensive metric adds `pod_uid`, `container_id`, and `image_id` even though dashboards only need `service`.
- Prometheus scrapes the same endpoint across multiple jobs/sd configs, duplicating telemetry.
- Each series lives far shorter than the time it is kept in head/retention.

Do not blindly delete `pod` from every metric: labels are needed for per-pod CPU/memory troubleshooting. **Pick dimensions based on operational needs and cardinality budget**, varying by metric and data product.

## 3. Why Does Creating a New Series Cost More Than Appending Another Sample?

### 3.1. Path from Metric to TSDB

~~~mermaid
flowchart TB
  A["Exporter generates metric + labels"] --> B["Prometheus scrape"]
  B --> C["Target/metric relabeling"]
  C --> D{"Time series identity<br/>already in head?"}
  D -- "Yes" --> E["Append sample to existing series"]
  D -- "No" --> F["Initialize series identity<br/>labels, reference, metadata"]
  F --> G["Update index/postings in head"]
  G --> H["Write related WAL records<br/>series/samples"]
  H --> E
  E --> I["TSDB head, chunks, query"]
  I --> J["Block compaction/retention"]
  H --> K["Remote-write WAL reader<br/>and series label cache"]
~~~

This diagram is a **conceptual model**; exact call ordering, WAL/chunk/commit writes, and record formats depend on version and append implementation. The crux is that **a new series must build identity and lookup structures**, whereas subsequent samples on an existing identity reuse most existing structures.

### 3.2. Types of Cost Incurred

| Layer | When a new series appears |
|---|---|
| Parser/scrape | Must read and canonicalize metric/labels |
| Identity lookup | Hash/find label set, check collisions, allocate series reference if absent |
| Head memory | Retain metadata, label set, objects, and chunk state for the series |
| Index/postings | Update label→series mappings for fast query filtering |
| WAL | Write series metadata and samples for crash recovery; churn swells WAL data |
| CPU/GC | Allocate/reclaim memory and process many series identities |
| Compaction | Flush many short series into block index/chunks; incurs per-series overhead |
| Query | Matchers/grouping may scan many series or long postings lists |
| Remote write | Cache series-reference→labels and serialize payloads for new identities |

There is no fixed constant like "each series costs exactly 2 KB of RAM" across all versions. Actual cost depends on label lengths, label count, samples-per-series ratio, histograms, head chunks, Go runtime, concurrent queries, remote write, and retention.

### 3.3. A Series with Few Samples Still Has Fixed Overhead

For example, every request spawns a new identity:

~~~text
http_requests_total{request_id="a1"} 1
http_requests_total{request_id="a2"} 1
http_requests_total{request_id="a3"} 1
~~~

If identities receive only one sample in their lifetime, metadata, index, WAL, and setup structures can **dominate cost** compared to the compressed bytes of the sample itself.

Conversely, a stable counter by `job,instance,code` scraped every 15 seconds for days stores subsequent samples far more efficiently because its identity is reused.

### 3.4. TSDB Head vs. Persisted Blocks

Prometheus maintains local blocks with index/chunks/metadata; the head holds recent data and is backed by the WAL. A series that stops appearing **is not immediately deleted** from the head. Truncation, compaction, and GC follow the TSDB lifecycle, so high churn can keep the head managing many old identities.

When using remote storage or downsampling, each backend prices cost differently. **Do not look only at compressed chunk size in blocks** to estimate total churn cost.

## 4. Estimation Formulas and Quantitative Examples

### 4.1. Four Variables to Track

Let:

\[
C = \text{stable series or series in head},\quad
\lambda = \text{new series/second},
\]

\[
f = \text{scrapes/second/active series},\quad
T = \text{observation duration}.
\]

Two systems with the same `C` and `f` can still differ substantially in `\lambda`.

**Note:** For very short-lived series, you cannot compute samples/s accurately from `C×f` alone because `C_head` also holds old unremoved series. Use **measured appended samples/s** instead of assuming every head series is actively scraped.

### 4.2. Series Identities Created in One Day

\[
N_{\text{created/day}}\approx\lambda\times 86400.
\]

Assume:

- `\lambda=0.5` series/s → **43,200** creation events/day.
- `\lambda=100` series/s → **8,640,000** creation events/day.
- `\lambda=1000` series/s → **86,400,000** creation events/day.

That represents **head identity creation events** under the assumed rate, not necessarily **distinct label sets across total retention**. Once a series is evicted from the head and reappears later, the same label set counts as another creation event.

### 4.3. Creation Cadence and Series Lifetime

Suppose 50 new task IDs arrive every second, each task lasts 20 seconds, and the exporter emits a separate gauge:

~~~text
task_duration_seconds{task_id="t000001"} 0.12
task_duration_seconds{task_id="t000002"} 0.35
...
~~~

At steady state, roughly:

\[
50\text{ tasks/s}\times20\text{ s}=1000
\]

tasks are running concurrently, yet counting **created identities** in one hour yields:

\[
50\times3600=180{,}000.
\]

The concurrent active count of **1,000** hides the **180,000 identities/hour** the TSDB must ingest. Actual head series also depends on GC/compaction cycles and will not necessarily equal 1,000.

A better metric design is usually:

~~~text
task_completed_total{task_type="import",result="success"} 103822
task_duration_seconds_bucket{task_type="import",le="0.5"} 4000
task_duration_seconds_sum{task_type="import"} 9130
task_duration_seconds_count{task_type="import"} 4120
~~~

Specific task IDs belong in logs, traces, or event stores—not metric labels.

### 4.4. Disk Capacity: Why Samples/s Is Not Enough

Prometheus local storage docs cite a block sizing estimate around **1–2 bytes per sample** for suitable data, yet that covers only the **compressed sample payload**, omitting series identity overhead, index, WAL, head, chunk metadata, retention/compaction, and remote write.

A qualitative capacity model:

\[
D_{\text{total}}\approx D_{\text{samples/chunks}}
+D_{\text{index/labels}}
+D_{\text{WAL/head}}
+D_{\text{compaction buffer}}.
\]

Under high churn, `D_index/labels` and `D_WAL/head` can grow much larger than predicted by `samples/s × bytes/sample` alone.

### 4.5. Per-Minute Cost Still Needs Context

| Hypothetical workload | New series/second | Samples/second | Main warning |
|---|---:|---:|---|
| Many stable counters | 1 | 50,000 | Head cardinality / ingest scale |
| Short-lived task ID label | 200 | 10,000 | High series churn, WAL/GC, index |
| Metric per request ID | 2,000 | 2,500 | Nearly one sample per identity, very inefficient |
| Heavy pod churn | 100 during rollout, ~0 normal | 40,000 | Post-deploy spike; compare against baseline |
| Duplicate scrape across jobs | Can be low if stable | 100,000 | Sample ingest and duplication even when churn is low |

These numbers are **hypothetical for analysis**, not official thresholds. Never set `series_created_total > 100` on every Prometheus without measuring that instance's load and baseline.


## 5. Measuring TSDB Churn with PromQL

### 5.1. Self-Metrics to Monitor

| Metric | Type | Meaning |
|---|---|---|
| `prometheus_tsdb_head_series` | Gauge | Series currently in the head |
| `prometheus_tsdb_head_series_created_total` | Counter | Series creation events in the head |
| `prometheus_tsdb_head_series_removed_total` | Counter | Series removals from the head |
| `prometheus_tsdb_head_samples_appended_total` | CounterVec | Appended samples; may carry `type` label |
| `prometheus_tsdb_head_chunks` | Gauge | Chunks in the head |
| `prometheus_tsdb_head_chunks_created_total` | Counter | New chunks created |
| `prometheus_tsdb_head_gc_duration_seconds` | Summary | Head garbage collection duration |
| `prometheus_tsdb_wal_truncate_duration_seconds` | Summary | WAL truncation duration |

Names and labels match TSDB instrumentation, though some metrics can differ across versions and modes. If Prometheus does not self-scrape, PromQL on that instance **will not automatically contain** samples for these metrics.

### 5.2. Current Series Count and Creation/Removal Rates

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

~~~promql
rate(prometheus_tsdb_head_series_removed_total[5m])
~~~

Units are **series**, **series/second**, and **series/second**, respectively. Both counters measure head activity; removals relate to head lifecycle/GC, **not targets disappearing from service discovery at that exact second**.

To estimate creations in one hour:

~~~promql
increase(prometheus_tsdb_head_series_created_total[1h])
~~~

`increase` extrapolates across range boundaries and can return fractional numbers rather than an exact event count. Inspect both `[5m]` and `[1h]` windows to separate short spikes from baseline levels.

### 5.3. Created Minus Removed Is Not Churn

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
-
rate(prometheus_tsdb_head_series_removed_total[5m])
~~~

This difference is the **net creation vs. truncation rate**, not total new series to manage. Creating 100 series/s while removing 100 series/s gives a net difference near 0 even though the TSDB still absorbs **100 creations every second**.

To detect churn, inspect creation rate **independently**. Removal rate provides supporting context about the head lifecycle.

### 5.4. Comparing Against Ingested Samples/Second

~~~promql
sum without (type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
~~~

If the `type` label exists, this expression sums across sample types while preserving instance/job labels. For example, 20,000 samples/s with a created rate of 200 series/s indicates roughly **one new identity per 100 appended samples** during the window (strictly an exploratory volume ratio).

You can compute:

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
/
sum without (type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
~~~

This expression can produce empty, `NaN`, or `+Inf` when the denominator is missing or 0. Do not coerce those cases to "0% churn." Interpret it only when both counters are present on the same Prometheus instance with a positive denominator.

A native histogram is a **structured sample** carrying multiple internal buckets; memory cost cannot be inferred at float parity from sample count alone. This is an **observational ratio about data shape**, not a standard SLI.

### 5.5. Restarts and Head Replay

`series_created_total` is scoped to the current process lifetime. After a restart or WAL replay, rebuilding series in the head plus the counter reset can produce graph spikes unrelated to application request IDs.

When created rate jumps unexpectedly:

- Correlate `process_start_time_seconds`, logs, and rollout timelines.
- Check whether `up` or self-scraping has gaps.
- Compare per-target `scrape_series_added` after stabilization.
- Do not blame instrumentation solely on a spike immediately after startup.

Never take `sum(rate(...))` across HA replicas and call it one TSDB's churn: each replica has its own head and counters; their sum is multi-process cost, **not deduplicated unique business series**.

### 5.6. Missing Metric Differs from Zero Metric

~~~promql
absent(prometheus_tsdb_head_series_created_total)
~~~

Returns an absence signal for that selector; it does not prove churn=0. A downed process or missing self-scrape leaves no time series to query. Avoid arbitrarily configuring "No data as 0" on TSDB health panels.


## 6. Isolating Target Churn with Scrape Metrics

### 6.1. What Does `scrape_series_added` Measure?

Prometheus generates a per-target metric:

~~~promql
scrape_series_added{job="api",instance="app-1:8080"}
~~~

This is the **approximate count of new series in that scrape**, not a cumulative counter. A newly discovered target or freshly initialized scrape cache can report a large number on its first scrape even when all labels are stable.

Do not use:

~~~promql
rate(scrape_series_added[5m])
~~~

to measure creation churn, because `rate()` is for counters; `scrape_series_added` is a per-scrape gauge.

### 6.2. Which Target Just Created Many Series?

~~~promql
topk(10, scrape_series_added)
~~~

This shows the top 10 from the **most recent scrape**. To estimate total observed additions across scrapes in an hour:

~~~promql
topk(
  10,
  sum_over_time(scrape_series_added[1h])
)
~~~

`sum_over_time` sums the gauge values **that Prometheus recorded** in the window, unlike counter `increase`. If the metric is self-scraped or collected by another backend at a lower frequency than the original target scrape, **intermediate gauge values can be missed**; the result is only an approximation.

To sum by job:

~~~promql
sum by (job) (
  sum_over_time(scrape_series_added[1h])
)
~~~

If multiple Prometheus HA replicas scrape overlapping targets, select a single source instance; never sum across HA and call it "system-wide unique series."

### 6.3. Reading Alongside Scrape Samples and `up`

~~~promql
scrape_samples_scraped{job="api"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="api"}
~~~

~~~promql
up{job="api"}
~~~

- `scrape_samples_scraped`: total samples returned by the target in the scrape.
- `scrape_samples_post_metric_relabeling`: samples remaining after metric relabeling.
- `scrape_series_added`: **estimated** new series in the scrape cache.

Example:

| Target | Samples/scrape | New series/scrape | Meaning |
|---|---:|---:|---|
| A | 10,000 | 0 after startup | High ingest, low churn |
| B | 200 | 180 | Low ingest, very high churn |
| C | 5,000 | 5,000 on first scrape | New target; may be normal |
| D | 3,000 | 3,000 every time | Likely labels changing on every scrape |
| E | 0 due to scrape error | 0 or absent | Cannot conclude "healthy churn" |

`scrape_series_added` does **not match identically** the series created in the TSDB head; the scrape cache and ingestion layer have different boundaries. After restarts, config reloads, or failed scrapes, the number can be noisy.

### 6.4. An Exploratory Per-Target Ratio

~~~promql
scrape_series_added{job="api"}
/
scrape_samples_post_metric_relabeling{job="api"}
~~~

Interpret only when the denominator is positive, both metrics share labels from the same scrape, and the target is healthy. Because the numerator is an estimate, this is **not** an exact percentage. For histograms, exemplars, or mixed sample types, one new series does not equal one request.

A safer practice is displaying **three panels**: additions, post-relabel samples, and `up`. When the denominator is 0 or absent, display **No data** instead of forcing 0%.

## 7. TSDB Status API: Finding Which Metric and Label Cause Churn

### 7.1. HTTP Snapshot of Head Cardinality

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb?limit=20'
~~~

Notable fields:

- `headStats.numSeries`: head series count at snapshot time.
- `seriesCountByMetricName`: metric names with the most head series.
- `labelValueCountByLabelName`: labels with the most distinct values.
- `memoryInBytesByLabelName`: byte statistic of label values per API definition, **not total heap/RSS**.
- `seriesCountByLabelValuePair`: series counts carrying a specific `label=value` pair.

`limit` bounds the number of items returned in the summary tables, not actual cardinality. This is a **read-only** API, yet metrics/labels can reveal internal topology or metadata; restrict access to authorized networks and roles.

### 7.2. Fetching Top Metrics and Label Names

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb?limit=20' \
  | jq -r '.data.seriesCountByMetricName[] | [.name,.value] | @tsv'
~~~

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb?limit=20' \
  | jq -r '.data.labelValueCountByLabelName[] | [.name,.value] | @tsv'
~~~

Hypothetical example output:

~~~text
http_requests_total       360000
process_cpu_seconds_total   10000

route                     300000
pod                         5000
~~~

If `route` has 300,000 distinct values, that is a serious indicator to check whether the SDK emits raw HTTP paths containing IDs. Still, a snapshot **does not tell you creation velocity**; pair it with created rate and scrape additions over time.

### 7.3. Adding Label Pair Counts Does Not Yield Unique Series

If `seriesCountByLabelValuePair` reports:

~~~text
job=api                   300000
namespace=payments        200000
~~~

do not sum them into 500,000 distinct series: a single series can carry both labels simultaneously. To get total head series, read `headStats.numSeries`; to find the exact impact of a label within a metric, sample bounded series or analyze the TSDB.

### 7.4. Workflow Combining Three Evidence Sources

1. **Over time:** when did `rate(prometheus_tsdb_head_series_created_total[5m])` rise?
2. **By scrape target:** which target do `topk(10,scrape_series_added)` or 1-hour sums point to?
3. **By TSDB head:** which metric/label tops `seriesCountByMetricName` and `labelValueCountByLabelName`?
4. **By application:** which deployment, SDK, or relabeling change altered labels?
5. **By storage:** did CPU, memory, WAL, query latency, or remote write backlog climb at the same mark?
6. **By verification:** fix labels in staging and verify churn returns to baseline while alerts still receive required data.

`/api/v1/status/tsdb` is a snapshot, not an event log of creations. Never take one snapshot after an incident ends and claim you have proven the origin of the churn.


## 8. Where Does Churn Impact Prometheus Performance?

### 8.1. CPU During Scraping and Identity Creation

With many new label sets, Prometheus must parse the scrape payload, apply relabeling, normalize labels, check if the series exists, and allocate series metadata if missing. In the TSDB head, new series must also update index/postings structures for querying.

Do not inspect only `prometheus_engine_query_duration_seconds` and conclude all CPU growth came from churn: CPU can also rise from **too many queries, higher scrape frequency, remote write serialization, or GC**. Compare multiple signals.

### 8.2. RAM and the Go Garbage Collector

The head must hold more objects and metadata. Even series with few samples still require identities/labels to remain queryable. High churn allocates many transient objects, which can cause:

- Higher Go heap allocation rate and GC pressure.
- Higher resident memory or oscillations tied to head truncation.
- Unpredictable matched series counts in queries.
- Remote-write series cache growth while many identities remain referenced.

Suggested metrics:

~~~promql
process_resident_memory_bytes
~~~

~~~promql
go_memstats_heap_alloc_bytes
~~~

Go/runtime self-metric names can differ by exporter/runtime version; query raw `/metrics` to check presence. **Rising RAM alone does not prove churn**: native histograms, query memory, chunk caches, remote write queues, and sample retention in head can all contribute.

### 8.3. WAL and TSDB Blocks/Index

Prometheus stores recent data in the head and WAL, then compacts it into local blocks. With continuously arriving new label sets:

- The WAL must persist additional series identity records and samples for recovery.
- Head index/postings must handle many distinct label values.
- Blocks can end up holding many very short series where per-series index/metadata outweighs sample bytes.
- Compaction and head garbage collection must manage many identities.
- When a volume nears capacity, compaction may require extra temporary space; do not budget only compressed sample bytes.

Per Prometheus docs, the WAL is split into segments (typically 128 MB) and persisted blocks maintain their own index/chunks/metadata. Never treat a large WAL as justification to "just delete the WAL to save space"; it holds TSDB recovery data.

### 8.4. Queries, Grafana, and Overlapping Labels

A query like:

~~~promql
sum by (job) (
  rate(http_requests_total[5m])
)
~~~

may still have to **read many raw series** before aggregating into one line in Grafana. A chart displaying just `1` line for `job="api"` does not prove the query engine processed only one series.

If `http_requests_total` carries `request_id`, scanned and matched series can be huge even when `sum by(job)` drops that label from output. Recording rules can cut **repeated read** costs for dashboards, yet **do not remove the ingest/TSDB head cost** of the raw input series.

### 8.5. Remote Write: Series Cache and Network

Prometheus remote-write tuning docs note that the remote writer keeps a **series ID → labels mapping** for series read from the WAL. High churn makes that mapping/cache and serialization path heavier, raising memory/CPU footprint even at moderate samples/s.

Useful self-metrics when using remote write:

~~~promql
prometheus_remote_storage_samples_pending
~~~

~~~promql
rate(prometheus_remote_storage_samples_failed_total[5m])
~~~

When backlog grows, inspect the receiver, network, queue shards, and remote write retries; **do not** try to fix it by deleting `wal/`. Depending on the backend, billing/cost may depend on active series, retained samples, ingested bytes, index size, or a combination—measure against your backend's contract.

### 8.6. Head Series Can Stay High Even After the Source Is Fixed

Suppose an exporter previously created 1 million series by `session_id`, and the SDK is fixed to drop the dynamic label. After rollout:

- Target `scrape_series_added` may drop sharply.
- `rate(head_series_created_total[5m])` may return to baseline.
- `head_series` **will not necessarily drop immediately** because old metadata/series remain in the head until GC/truncation.
- Disk usage does not drop immediately either since older blocks/retention still keep historical data.

Do not judge a fix unsuccessful simply because head cardinality has not fallen within minutes. Monitor **new churn, sample counts, head lifecycle, blocks, and retention**.

### 8.7. Alert Noise and Analysis Efficiency

Unstable labels also degrade observability quality:

- Alerting rules spawn a fresh alert identity whenever `pod_uid` changes.
- Dashboard legends explode; `topk` becomes hard to read.
- `rate()` lacks enough samples on overly short-lived series.
- Service-level SLIs can flicker when instance/route labels shift mid-scrape.
- Remote backends struggle to deduplicate when external labels are inconsistent.

The cost of churn is therefore not only money/CPU; it also **hinders incident detection and investigation**.

## 9. Sources of New Series by Operational Layer

### 9.1. Instrumentation Using Per-Request Variable IDs

Suspicious examples:

~~~text
http_requests_total{request_id="b6d..."} 1
user_login_total{email="someone@example.com"} 1
payment_attempts_total{transaction_id="txn-0091291"} 1
api_latency_seconds{path="/orders/874230"} 0.13
~~~

Even if an application handles only 100 requests/s, if each request emits a new ID, **in one hour** roughly 360,000 new label values can appear on one metric before multiplying across other dimensions.

IDs belong in **logs, traces, and audit/event storage**. Metrics should represent bounded dimensions like route patterns, operations, outcomes, status classes, or tenant tiers.

### 9.2. Service Discovery and Kubernetes Churn

Target lifecycles naturally produce `instance`, `pod`, `namespace`, and `container` labels. Some churn is expected during autoscaling or rolling updates. Be suspicious if:

- Crash-looping pods produce new identities every minute.
- A scrape job copies per-deployment changing metadata onto every metric.
- Discovered targets are repeatedly added and dropped due to broken discovery config.
- Multiple discovery rules scrape the same pod via identical endpoints.
- An exporter ties metrics to fresh PIDs or worker IDs on each cycle.

Compare together:

~~~promql
sum by (job) (scrape_series_added)
~~~

~~~promql
sum by (job) (scrape_samples_scraped)
~~~

~~~promql
count by (job) (up)
~~~

`count by(job)(up)` returns target series currently present at T (including `up=0`), not target turnover over an hour. For true target churn, inspect orchestration events/discovery history and metadata.

### 9.3. Labels Added by Relabeling

Prometheus has multiple stages:

| Stage | Scope | Cost example |
|---|---|---|
| `relabel_configs` | Targets before scrape | Copying pod UID/deployment hash from service discovery into a target label applied to all metrics |
| Exporter instrumentation | Per metric at source | Emitting request/session IDs or raw paths on metrics |
| `metric_relabel_configs` | Samples post-scrape, pre-ingest | Keeping/dropping/modifying label values; can reduce or create new identities |
| Recording rules | **New** series written from PromQL | Output retains high-cardinality labels or redundant rules duplicate meaning |
| Remote `write_relabel_configs` | Samples sent per remote destination | Only trims remote egress; does **not** undo local TSDB ingestion cost |

An overly broad `labelmap` rule can copy unneeded metadata labels. Yet some labels ensure isolation/routing: only drop labels after verifying series uniqueness and downstream consumers.

### 9.4. Classic Histograms and High Bucket Counts

A classic histogram exposes series such as:

~~~text
http_request_duration_seconds_bucket{route="/orders",le="0.1"} 100
http_request_duration_seconds_bucket{route="/orders",le="0.5"} 400
http_request_duration_seconds_bucket{route="/orders",le="+Inf"} 500
http_request_duration_seconds_sum{route="/orders"} 67.4
http_request_duration_seconds_count{route="/orders"} 500
~~~

Each `le` bucket is a separate series, and `_sum`/`_count` are separate series too. A histogram with 12 buckets, 100 routes, and 10 instances creates roughly **14 × 100 × 10 = 14,000** series when all combinations exist.

If `route` takes per-request raw paths, total series explodes dramatically.

Native histograms represent a distribution in **one structured sample** instead of one float series per classic bucket; however, native histograms carry their own per-sample/encoding/compatibility costs. Do not claim switching to native histograms **always** saves RAM/disk across all workloads—benchmark with your version, bucket schema, and actual distribution.

### 9.5. Recording Rules That "Store Less" May Still Not Save Resources

~~~yaml
groups:
  - name: costly-recording
    rules:
      - record: instance:request_rate5m
        expr: rate(http_requests_total[5m])
~~~

This expression preserves nearly the entire input label set; it can **multiply stored series**. If the dashboard goal is job-level rate, a better choice is:

~~~yaml
groups:
  - name: service-aggregation
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total[5m])
          )
~~~

This typically cuts recorded output series, yet **raw series are still scraped and ingested**. Thus recording rules reduce repeated query cost rather than fixing high-churn instrumentation at the source.


## 10. Fixing from Instrumentation: Sustainable Label Design

### 10.1. Separating "Useful Dimensions" from "Per-Event Identifiers"

Metrics are built for aggregation, rate computation, and alerting, so prefer dimensions with **bounded value sets and reusability**.

Example HTTP server:

~~~text
# Good: normalized route pattern
http_requests_total{method="GET",route="/orders/{id}",code="200"} 1000

# Risky: raw path creates identity per order ID
http_requests_total{method="GET",path="/orders/90212",code="200"} 1
http_requests_total{method="GET",path="/orders/90213",code="200"} 1
~~~

Raw paths help inspect individual requests yet are unsuitable metric dimensions. To inspect order 90213, use logs/traces with appropriate access controls and sampling.

### 10.2. Go Client Example with Stable Labels

Assume the app uses an HTTP router aware of route templates:

~~~go
var httpRequests = prometheus.NewCounterVec(
    prometheus.CounterOpts{
        Name: "http_requests_total",
        Help: "Number of handled HTTP requests by route and status.",
    },
    []string{"method", "route", "code"},
)

// When a request finishes:
// routePattern comes from the HTTP router (e.g., "/orders/{id}").
// Do NOT pass raw req.URL.Path as a label.
httpRequests.WithLabelValues(
    method,
    routePattern,
    statusCodeString,
).Inc()
~~~

This is an **instrumentation snippet**, not a complete program; you must import the Prometheus Go client, register the metric with a registry, define variables, and handle unmatched routes safely.

Key requirements:

- `routePattern` must be a stable template, not a path containing IDs.
- `method` and `code` come from reasonably bounded sets.
- Never place request bodies, auth tokens, emails, account IDs, or raw exception messages into metric labels.
- For unmatched routes, use a bounded bucket like `route="unmatched"`, not the raw path.
- Tenant labels should only be added when tenant counts are clearly bounded and tied to distinct SLOs; never add tenant ID to every metric by default.

### 10.3. Histograms Measure Distributions, Not Individual Events

Instead of:

~~~text
request_duration_seconds{request_id="req001"} 0.101
request_duration_seconds{request_id="req002"} 0.143
~~~

use a histogram with bounded dimensions:

~~~text
request_duration_seconds_bucket{route="/orders/{id}",le="0.1"} 100
request_duration_seconds_bucket{route="/orders/{id}",le="0.5"} 220
request_duration_seconds_bucket{route="/orders/{id}",le="+Inf"} 250
request_duration_seconds_sum{route="/orders/{id}"} 63.5
request_duration_seconds_count{route="/orders/{id}"} 250
~~~

Each request updates histogram count/sum/buckets per client configuration without creating a **new time series per request**. To trace a specific slow request, use exemplars or trace links where supported, with controlled volume/retention/cost.

### 10.4. Zero-Initializing Bounded Label Sets

Some client libraries do not emit child metrics like `code="500"` until the first error happens. For **known bounded combinations**, you can zero-initialize at startup to avoid confusing absences:

~~~go
httpRequests.WithLabelValues("GET", "/orders/{id}", "500").Add(0)
~~~

However, never pre-initialize millions of imagined route/user combinations. Calling `Add(0)` creates identities immediately; restrict it to **bounded label contracts**.

### 10.5. Designing a Metric Contract

A minimal specification:

~~~text
Metric: http_requests_total
Type: Counter
Unit: requests
Labels:
  method: GET,POST,PUT,DELETE
  route: versioned list of route templates
  code: actual HTTP codes 100..599 used or status classes
Prohibited: user_id, request_id, email, raw_path, trace_id
Owner: service team (illustrative)
Cardinality budget: bounded and reviewed before rollout
Retention/downstream: dashboards, recording/alert rules, remote write
~~~

`Owner` and budget are template fields to fill in, not a fixed policy for any specific organization.

A PR changing `route` from a template to a raw path is a **data contract change** that must pass performance review and testing even if application behavior remains correct.

## 11. Relabeling: Controlling Churn When the Source Cannot Be Fixed Yet

### 11.1. Choosing the Right Stage

- `relabel_configs`: modifies **target** labels prior to scraping (can drop targets/copy metadata).
- `metric_relabel_configs`: modifies/drops **scraped samples prior to ingestion** into the local TSDB.
- `write_relabel_configs` in `remote_write`: filters/modifies labels **prior to remote sending**; generally does not reduce **local TSDB ingestion cost**.
- Recording rules: create derived series from already ingested data; do not undo raw written series costs.

A common mistake is adding `write_relabel_configs` expecting `prometheus_tsdb_head_series_created_total` on the local Prometheus to fall. While local TSDB still ingests raw metrics, that metric may not drop.

### 11.2. Short-Term Mitigation: Dropping an Unneeded Metric

Suppose an exporter emits a per-request-ID debug metric:

~~~text
debug_request_by_id_total{request_id="..."} 1
~~~

Once verified that this metric **serves no critical alerts/SLIs**, a scrape job can configure:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets: ["checkout-api:8080"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_request_by_id_total'
        action: drop
~~~

`action: drop` discards **samples of the debug metric** before TSDB ingestion. It does not remove exporter CPU or network/parse work for the scrape body, yet it cuts local ingestion/cardinality and downstream remote volume.

`checkout-api:8080` is illustrative; substitute real targets. Before loading, run `promtool check config` and verify no alerting metrics are dropped.

### 11.3. Why `labeldrop` Is Not Aggregation

This is a **dangerous approach** if applied carelessly:

~~~yaml
metric_relabel_configs:
  - action: labeldrop
    regex: 'request_id'
~~~

Suppose the exporter outputs:

~~~text
requests_total{request_id="a"} 1
requests_total{request_id="b"} 1
~~~

After `labeldrop`, both share the same identity:

~~~text
requests_total{} 1
requests_total{} 1
~~~

**Metric relabeling has no sum operator** to turn two counters into `requests_total{} 2`. Colliding identities with samples at the same timestamp trigger duplicate-sample handling/rejections or silently corrupt data. This is not a valid way to "merge 2 requests into a total counter."

The proper fix is updating instrumentation at the source to increment **one counter** over bounded labels, or dropping the unused debug metric altogether. Only use `labeldrop` when you have proven every remaining sample still has a unique identity and preserved metric semantics.

### 11.4. Preserving Uniqueness When Dropping Target Metadata

For instance, `pod_uid` appears on every series while `instance` and `job` already uniquely distinguish targets within the scrape scope. Dropping `pod_uid` from target labels can be considered if unused, only after verifying:

- Can two targets share `job,instance`?
- Do multiple clusters/namespaces share the same `host:port`?
- Do alert routing or dashboards rely on `pod_uid`?
- Might dropping it erase the distinction between HA replicas or duplicate targets?

Dropping a label that uniquely identifies two sources causes sample collisions or mixes target data. **Metric labels are part of correctness**, not just storage cost.

### 11.5. `sample_limit` and `label_limit` Are Not "Cardinality Compressors"

Prometheus supports per-scrape limits:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    sample_limit: 20000
    label_limit: 40
    static_configs:
      - targets: ["checkout-api:8080"]
~~~

Per current docs:

- `sample_limit` caps **post-metric-relabeling samples in a single scrape**; exceeding it marks **the whole scrape failed**, rather than saving the first 20,000 samples.
- `label_limit` caps **labels per sample post-metric-relabeling**; exceeding on one sample fails the scrape.
- Neither **directly bounds distinct label values over time**. A target emitting 100 samples per scrape with 100 fresh request IDs stays under `sample_limit=20000` while causing severe churn.

The thresholds 20,000 and 40 are **lab examples**; production limits must reflect real sources, SLIs, and scrape capacity. If a limit triggers `up=0`, do not assume the exporter stopped responding: Prometheus may be failing the scrape for exceeding the limit.

### 11.6. Defense in Depth

1. **Prioritize SDK/Exporter fixes**: remove unbounded dimensions and reduce volume at the source.
2. Establish metric contracts, route pattern tests, and CI linting where available.
3. Use `metric_relabel_configs` to drop truly unused metrics during transition periods.
4. Use per-scrape limits as **safety guards**; test alerts when entire scrapes fail.
5. Monitor churn, samples, and target health before and after rollouts.
6. Plan to remove workarounds once instrumentation is fixed.

Do not just raise `scrape_interval` to "fix" high-cardinality label sets. That lowers scrape frequency and usually reduces sample throughput, yet an exporter can still produce **fresh identities on every scrape**. Churn rate still depends on label change frequency and series lifetimes.


## 12. Setting Cardinality and Churn Budgets per Service

### 12.1. Why Two Separate Budgets Are Needed

One service may maintain 200,000 stable series and ingest 200,000 samples every 30 seconds. Another has only 10,000 active series yet continually creates 1,000 new identities per second. Capping only "current series count" misses the second workload completely.

Track at least:

| Budget | Unit | Question |
|---|---|---|
| Active/Head cardinality | series | How many series must TSDB retain simultaneously? |
| Creation churn | series/s or creations/h | How many new identities must be initialized per hour? |
| Sample ingest rate | samples/s | How fast are samples appended to storage? |
| Label value cardinality | distinct values/label | Which labels have high distinct-value counts? |
| Series per metric | series/metric | Is one metric family dominating the head? |
| Remote write pending | samples | Is remote shipping building a backlog? |
| Query latency/memory | s/bytes | Are dashboards/rules being impacted? |

### 12.2. An Illustrative Budget Proposal Sheet

~~~text
Service: checkout-api
Metric: http_requests_total
Required labels:
  method: max 6 values
  route: ~120 approved templates
  code: max ~20 codes returned by app
  instance: currently ~20 replicas
Estimated upper bound: 6 x 120 x 20 x 20 = 288000 series
Expected observed: much lower since not every combination occurs
Prohibited: request_id, user_id, raw_path
Expected churn: mainly when routes are added or pods roll
Owner: checkout team (example)
Change control: SDK/router label contract reviewed before rollout
~~~

This is a **discussion template**, not a default Prometheus target. Worst-case estimates can be too high or too low when additional metrics, histogram buckets, tenants, methods, and HA labels are not yet included.

### 12.3. Distinguishing Hard Limits from Alert Thresholds

- **Warning threshold:** early alert when sustained churn exceeds stable baseline.
- **Escalation threshold:** triggers deep investigation when paired with rising CPU, RSS, query latency, or remote backlog.
- **Hard safety limit:** prevents oversized scrapes or overly long labels; can cause **scrape failures**, so weigh impact on vital telemetry.

Never configure a hard limit expecting it to "pick the best 20,000 series": `sample_limit` does not pick good samples—it can fail **the entire scrape**.

### 12.4. Sizing Thresholds to Real Load

Suppose Prometheus X sits stably at:

~~~text
Created series baseline: 3–5/s
Head series baseline:   120000–140000
Samples appended:       30000/s
CPU steady-state:       30% node allocation
~~~

If creation rate jumps to **150/s** for 20 minutes after a rollout, that warrants investigation even if head count has not crossed an absolute cap.

By contrast, on Prometheus Y dedicated to scraping thousands of ephemeral batch workers, 150/s might be normal budgeted load. Thresholds depend on **architecture, baseline, time of day, deploy schedules, and resources**.

### 12.5. Do Not Forget Identity Lifetime

A `task_id` label can generate 100 series/s, each living 10 seconds. A live workload snapshot shows only ~1,000 concurrent tasks, yet the TSDB must store far more identities across head and retention. Place current cardinality charts next to **creation events/hour** to catch this pattern.

## 13. Recording Rules and Alerting for Churn

### 13.1. Recording Rules Summarizing Self-Metrics

If multiple dashboards share the same queries, you can define recording rules:

~~~yaml
groups:
  - name: prometheus-tsdb-performance
    interval: 1m
    rules:
      - record: instance:tsdb_series_created:rate5m
        expr: |
          rate(prometheus_tsdb_head_series_created_total[5m])

      - record: instance:tsdb_series_removed:rate5m
        expr: |
          rate(prometheus_tsdb_head_series_removed_total[5m])

      - record: instance:tsdb_samples_appended:rate5m
        expr: |
          sum without (type) (
            rate(prometheus_tsdb_head_samples_appended_total[5m])
          )
~~~

Names follow an illustrative convention. The `instance:` level makes sense when query output retains the **Prometheus server's** `instance`. If data from multiple Prometheus instances shares an `instance` across federation, keep `cluster/prometheus` labels as needed.

Recording rules are unnecessary for a single small dashboard whose direct queries are already cheap; writing extra series has TSDB cost. Remember **recording rules only optimize reads**—they do not stop raw series churn.

### 13.2. Alerting on Sustained High Churn

Example rule:

~~~yaml
groups:
  - name: prometheus-tsdb-churn-alerts
    interval: 1m
    rules:
      - alert: PrometheusHighSeriesCreationRate
        expr: |
          rate(
            prometheus_tsdb_head_series_created_total[10m]
          ) > 50
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "TSDB {{ $labels.instance }} has a high series creation rate"
          description: "Inspect target scrape_series_added, labels, rollouts, and TSDB resources."
~~~

The **50 series/second** threshold and `for:10m` are purely illustrative. Choose real values using historical data, target growth, and storage capacity. `for` does not automatically suppress restart spikes; alerts may need uptime guards or routing logic to avoid noise.

A downed Prometheus **cannot send its own alerts**. Use external/HA monitoring to watch process health.

### 13.3. Detecting Targets with Sustained High Additions

~~~yaml
groups:
  - name: scrape-series-alerts
    rules:
      - alert: TargetCreatesTooManySeriesPerScrape
        expr: |
          (scrape_series_added > 500)
          and on (job, instance)
          (up == 1)
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Target {{ $labels.job }}/{{ $labels.instance }} creates many new series per scrape"
~~~

This is merely a guard to investigate sustained churn; `scrape_series_added` is an **estimate** that can spike on first scrape or cache reset. With very long scrape intervals, `for:10m` also does not guarantee "at least 10 scrapes"; interpret it against evaluation interval and target cadence.

A target returning 1,000 samples/scrape while adding 600 new series each time is suspicious; a new target exposing 10,000 series on its initial scrape and then staying flat can be completely valid.

### 13.4. Alerting on Missing Telemetry Is Equally Important

~~~promql
up{job="prometheus"} == 0
~~~

or target scrape failures:

~~~promql
up{job="checkout-api"} == 0
~~~

Churn alerts only work while Prometheus still collects self-metrics. An exporter rejected by `sample_limit` may report `up=0`, leaving `scrape_series_added` and sample gauges unreliable for claiming churn just dropped.

### 13.5. Sample On-Call Dashboard

| Panel | Query | Purpose |
|---|---|---|
| Head series | `prometheus_tsdb_head_series` | Cardinality snapshot |
| 5m Churn | `rate(prometheus_tsdb_head_series_created_total[5m])` | Catch spikes |
| 1h Churn | `rate(prometheus_tsdb_head_series_created_total[1h])` | Baseline |
| Head removals | `rate(prometheus_tsdb_head_series_removed_total[5m])` | Understand head GC |
| Sample ingest | `sum without(type)(rate(prometheus_tsdb_head_samples_appended_total[5m]))` | Separate ingest vs. churn |
| Top target additions | `topk(10,scrape_series_added)` | Isolate source |
| Top 1h additions | `topk(10,sum_over_time(scrape_series_added[1h]))` | Total new series observed across scrapes |
| Current scrape samples | `scrape_samples_post_metric_relabeling` | Ingest volume per target |
| Scrape health | `up` | See failing targets |
| Memory | `process_resident_memory_bytes` | Process impact |
| Remote backlog | `prometheus_remote_storage_samples_pending` | Remote writer impact |

Lead the dashboard by **Prometheus instance**, then drill down to targets. Never render tens of thousands of label values simultaneously in Grafana; use `topk` and filters to lower load and protect sensitive data.

## 14. Investigation Workflow When Churn Spikes

### 14.1. Step 1 — Lock Down Evidence and Timestamps

Record:

~~~text
Prometheus build/revision:
Prometheus instance/cluster:
UTC timestamp when spike began:
head_series_created rate before/after:
head_series before/after:
samples_appended rate before/after:
CPU/RSS/GC/WAL disk:
Recent deploy/SDK/scrape-config changes:
~~~

Do not mix pre-deploy metrics from HA replica A with post-deploy metrics from replica B without explicitly stating the source.

### 14.2. Step 2 — Rule Out Measurement Artifacts

Check:

- Did the Prometheus process just restart or replay the WAL?
- Did the scrape cache just reset due to a reload/reconfigure?
- Was a target just added for the first time or did replicas scale out?
- Did a scrape interval change alter sample counts?
- Do `up` and self-scraping have enough samples inside the `rate` window?
- Did datasource, remote read, or HA dedup settings change in Grafana?

Only when **churn persists after startup/warm-up** should you firmly attribute it to a metric contract issue.

### 14.3. Step 3 — Identify the Suspect Target

~~~promql
topk(20, scrape_series_added)
~~~

~~~promql
topk(20, sum_over_time(scrape_series_added[1h]))
~~~

Inspect `job`, `instance`, `up`, and timestamps. A newly discovered target can top the list on its first scrape; a true churn offender **keeps reporting additions** across multiple scrapes.

### 14.4. Step 4 — Find the Metric and Label

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb?limit=20' \
  | jq '.data | {headStats, seriesCountByMetricName, labelValueCountByLabelName}'
~~~

Determine:

- Does one metric dominate total series?
- Did `route` distinct values jump after an SDK change?
- Do `pod_uid` or `container_id` dominate due to a rollout?
- Does a histogram have too many buckets/routes?
- Is a recording rule copying all labels instead of aggregating?

If you need `/api/v1/series` to inspect labels, always narrow the scope/time range and watch returned payload size. Never dump raw high-cardinality metadata into CI logs.

### 14.5. Step 5 — Correlate Source Changes

Review code/configs provided by the owning team:

- Is the HTTP router returning templates or raw paths?
- Is a collector adding a fresh label on every scrape?
- Is K8s relabeling copying `__meta_kubernetes_*` labels too broadly?
- Is an exporter adding task IDs or timestamps?
- Is a scrape job duplicating targets?
- Did recording rules or remote write configs change?

Never modify production relabeling before verifying which SLIs, alerts, and downstream systems rely on those labels.

### 14.6. Step 6 — Reduce Cost in a Controlled Manner

Priority order:

1. Fix instrumentation to emit stable label values.
2. Test with staging or representative traffic samples.
3. If the source cannot be patched right away, drop **unneeded debug metrics** pre-ingest in a controlled manner.
4. Roll out incrementally while watching `up`, sample counts, and SLO metrics.
5. Verify churn, CPU/RSS, and remote backlog drop over a sufficiently long window.
6. Once the fix stabilizes, review temporary workarounds/limits and contract docs.

Do not reflexively lengthen scrape frequency or raise memory limits to mask the problem; that may only postpone resource exhaustion.

### 14.7. Step 7 — Close the Incident with Proper Checks

A fix is verified effective when:

- Creation rate returns to expected levels after rollout/restart.
- `scrape_series_added` on the suspect target stops climbing abnormally.
- New labels adhere to bounded value sets.
- `up` and sample data are not lost to drops/limits.
- Queries, recording/alerting rules, and Grafana still return accurate results.
- Resource trends stabilize or decline; note that head cardinality/disk can take longer to reflect cleanup.

Document the timeline and metric contract changes to prevent churn from recurring.


## 15. Read-Only Lab for Observing Churn

### 15.1. Prerequisites

This lab assumes a Prometheus server at `127.0.0.1:9090` or an equivalent internal endpoint, with **read-only** HTTP API and PromQL access, self-scraping enabled, and at least one application job. Commands are illustrative examples **not executed** against live infrastructure here.

**Never generate millions of random labels in production** just to create a demo spike. If benchmarking is needed, use an isolated environment with CPU/RAM/disk caps and disposable data.

### 15.2. Step A — Verify Self-Metrics

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
prometheus_tsdb_head_series_created_total
~~~

~~~promql
prometheus_tsdb_head_series_removed_total
~~~

If results are empty, verify `up{job="prometheus"}`, datasource, and metric names/version. Never treat metric absence as zero churn.

### 15.3. Step B — Churn vs. Cardinality

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

~~~promql
increase(prometheus_tsdb_head_series_created_total[1h])
~~~

~~~promql
prometheus_tsdb_head_series
~~~

Plot all three panels from the same source, recording current creation rate, head series count, creation events in the past hour, and last restart timestamp. When the rate fluctuates, do not substitute a single `rate5m × 3600` snapshot for `increase[1h]`.

### 15.4. Step C — Find Suspect Targets

~~~promql
topk(10, scrape_series_added)
~~~

~~~promql
topk(10, sum_over_time(scrape_series_added[1h]))
~~~

~~~promql
scrape_samples_post_metric_relabeling
~~~

Combine `job`/`instance`, `up`, and deployment history. A new target appearing in `topk` on its first scrape can be normal; a target continually reporting additions across multiple scrapes is suspect.

### 15.5. Step D — Inspect Metrics and Labels via HTTP API

~~~bash
BASE='http://127.0.0.1:9090'

curl -fsS "$BASE/api/v1/status/tsdb?limit=20" \
  | jq '.data.headStats'

curl -fsS "$BASE/api/v1/status/tsdb?limit=20" \
  | jq -r '.data.seriesCountByMetricName[] | [.name,.value] | @tsv'

curl -fsS "$BASE/api/v1/status/tsdb?limit=20" \
  | jq -r '.data.labelValueCountByLabelName[] | [.name,.value] | @tsv'
~~~

These endpoints are GET/read-only. Adjust `BASE` to match allowed network/TLS settings. Never post full internal label values or metadata to public tickets or CI logs.

### 15.6. Step E — Write a Falsifiable Hypothesis

Example: "After the SDK rollout, churn jumped from 3→200 series/s. `scrape_series_added` on `checkout-api` climbs on every scrape and `route` has 100,000 distinct values. Hypothesis: the exporter emits raw paths instead of route templates."

Verify via router/config code, a few **redacted** metric lines, and staging traffic. If the fix works, created rate and scrape additions must fall while request count, error ratio, and `up` remain valid.

### 15.7. Step F — Compare Before and After

| Signal | Before fix | After fix once stabilized |
|---|---|---|
| Created rate | High | Near baseline |
| `scrape_series_added` | High every scrape | Low except valid new series |
| `head_series` | Potentially high | May decrease with head lifecycle |
| `up` | 1 | Remains 1 |
| Request/error SLI | Populated | Not lost |
| CPU/RSS/WAL/remote pending | Possibly elevated | Stabilizing trend |
| Label values | Unbounded | Bounded |

Do not demand head series drop immediately on the first scrape post-rollout: older series remain in head and blocks until GC/truncation/retention.

## 16. Designing Around Observability Goals

### 16.1. When Per-Tenant SLOs Are Required

Not every `tenant_id` is forbidden: a system with a few dozen enterprise tenants, stable dimensions, and explicit per-tenant SLOs may allow per-tenant metrics **with clear budgets and owners**. By contrast, a service with millions of tenants or session IDs should not add that dimension across all metrics.

A balanced approach: aggregate service metrics by `tenant_tier` or `region`; keep per-tenant metrics only for the subset with explicit SLOs; use logs/traces/events for per-request detail. Prometheus is not a transactional event store for billing or financial ledgers.

### 16.2. When You Need to Know Which Task Failed

Replace:

~~~text
job_failed_total{task_id="task-018392"} 1
~~~

with:

~~~text
job_failed_total{task_type="invoice-import",reason="timeout"} 98
job_completed_total{task_type="invoice-import",result="success"} 2300
~~~

Specific task IDs and stack traces belong in logs/traces. For running task counts, use a gauge by bounded `task_type`. For duration distributions, use a histogram by `task_type`/`outcome`.

### 16.3. When Per-Pod Drilldown Is Still Required

Keep `pod`/`instance` on metrics needed for diagnosing failing replicas, while avoiding carrying `pod_uid`, `container_id`, and `image_digest` onto every series unnecessarily. Service-level recording rules by `job,namespace,service` serve overview dashboards; raw per-pod metrics remain available for deep dives.

Never drop `cluster` if multiple clusters share `job/instance` identities; aggregation and uniqueness would break.

### 16.4. Before Adding Buckets to a Histogram

Before adding buckets or labels to a classic histogram:

1. Calculate max possible series from `buckets × routes × instances`.
2. Keep only resolution needed for SLOs/dashboards.
3. Consider native histograms if client/backend support them, benchmarking real memory/query/storage costs.
4. Monitor sample throughput, churn, head series, and remote write after rollout.

### 16.5. When the Goal Is Strictly Reducing Remote Storage Cost

`write_relabel_configs` filters before remote shipping, yet **does not stop local TSDB ingestion**. If you need to cut head creation churn, fix instrumentation or filter pre-local-ingest; if only remote volume needs trimming, remote filtering can fit.

### 16.6. When Considering Lowering Retention

Lowering `storage.tsdb.retention.time` keeps fewer historical blocks, yet **does not eliminate identity creation cost in the head at ingest time**. If CPU/RAM climb from high churn, short retention is no substitute for a clean label contract.


## 17. Quick Troubleshooting Table

| Symptom | Possible cause | Appropriate check |
|---|---|---|
| `head_series` persistently high | Many stable series or old series still in head | Check created rate, removed rate, TSDB status |
| `head_series` flat yet CPU/GC high | New series continuously created as old ones are GC'd | Check created rate, head GC, sample rate |
| `created_total` spikes right after restart | Head reinitialization/WAL replay and counter reset | Correlate `process_start_time_seconds`, logs, scrape cache |
| `scrape_series_added` spikes on new target | Target newly discovered | Observe for several scrapes once target stabilizes |
| `scrape_series_added` high every scrape | Unbounded labels or many new series emitted each scrape | Inspect raw metric contract / TSDB top labels |
| `scrape_samples_scraped` high, additions low | High ingest volume with stable identities | Check scrape interval / sample volume |
| `scrape_samples_scraped` small, additions nearly equal | Nearly every sample creates a new identity | Check for request/session/task IDs |
| `route` has huge distinct value count | Raw HTTP paths containing IDs | Switch to router path templates |
| `pod_uid` or `container_id` climbs sharply | Crash loops, rapid churn, broad relabel metadata | Check K8s events/rollouts and target relabeling |
| `head_series_created_total` jumps after adding histogram buckets | Added `le` bounds and dimensions | Compute `buckets × label combinations` |
| Memory rises while created rate stays flat | Query load, samples/chunks, histograms, queues | Compare RSS, head chunks, query/remote metrics |
| WAL/disk grows abnormally | High churn, high ingest, compaction, WAL truncation | Check created rate, appends, disk, logs |
| Remote backlog rises after churn | Remote series cache/queue overhead or receiver/network error | `prometheus_remote_storage_samples_pending` and receiver health |
| `scrape_samples_post_metric_relabeling` drops, `up=1` | Metric filtering active | Verify downstream metrics/alerts remain complete |
| `up=0` after enabling `sample_limit` | Whole scrape failed on exceeding cap | Check scrape error/config and output volume |
| Dropped `request_id` yet ingest still errors | Sample identities collided after `labeldrop` | Fix counter at source; metric relabeling does not sum |
| Dropping `pod_uid` corrupts numbers | Two sources collided in identity after drop | Restore distinguishing label, fix relabel logic |
| Recording rule speeds up query yet RAM keeps rising | High-churn raw series still ingested | Fix instrumentation / metric relabeling pre-TSDB |
| Added `write_relabel_configs` yet head churn unchanged | Only filters remote write | Apply upstream/local-ingest fix if local is the target |
| Retention reduced yet churn still high | Retention does not cut live series creation work | Fix label dimensions rather than only cutting history |
| Panel shows "0 churn" while Prometheus is down | No-data filled as zero | Add self-scrape/`up`/external health monitoring |
| Churn alert noisy during deployments | Valid new series during rollouts | Use baselines/`for`, correlate deploys, tune thresholds |
| Churn alert does not identify offending target | `created_total` only measures overall TSDB | Use `scrape_series_added` and TSDB status |
| Alert using `avg(instance:error_ratio)` is wrong | Unweighted average of ratios | Sum numerator/denominator separately, keep proper grouping |
| Metric has low-cardinality labels yet many series | Many dimensions multiplying together | Check combinations, histogram buckets, instances |
| `sum by(job)` query slow despite single line | Must scan many raw series before aggregating | Fix ingest shape, use selective recording rules |
| Head series doesn't drop after fix | Old series haven't passed GC/truncation/retention yet | Watch created rate first, head/disk over time |

### 17.1. Short Checklist of Questions for On-Call

1. Are we looking at the **exact Prometheus instance** and datasource?
2. What is actual churn in creations/s, not just head cardinality?
3. Did the spike coincide with a restart, rollout, or new targets?
4. Which target reports continuous additions?
5. Which metric and label have the largest distinct counts?
6. Were there any SDK, routing, discovery, or relabeling changes?
7. Will critical SLI data be lost if we drop, filter, or cap?
8. Are CPU, RAM, WAL, queries, or remote writer measurably impacted?
9. Has the source fix been tested and its rollout monitored?
10. How long before old head/blocks finish aging out?

## 18. Exercises with Answers

### Exercise A — Does a New Sample Value Create a Series?

Two samples:

~~~text
requests_total{job="api",route="/orders",code="200"} 123
requests_total{job="api",route="/orders",code="200"} 124
~~~

How many series?

**Answer:** One, because the metric name and all labels are identical; changing the sample value does not create a new identity.

### Exercise B — Adding Request ID

Every request gets a unique `request_id` at 500 requests/s, all exported as a metric label. Maximum new identities created in one minute from that dimension alone?

**Answer:** Around **30,000 identities/minute** if one request creates one new label set and all are exported/scraped. This is an upper bound assuming one series per request, not measured real data.

### Exercise C — Multiplying Cardinality

4 methods, 100 route templates, 8 status codes, 3 regions, 50 instances. If all combinations appear, maximum total?

**Answer:** `4×100×8×3×50=480,000` series for one metric; actual count may be lower when some combinations never occur.

### Exercise D — Churn vs. Head Size

A and B both have 100,000 head series. A creates 2 series/s; B creates 100 series/s. How many identity creation events does B generate in one hour?

**Answer:** `100×3600=360,000` creation events, compared to A's ~7,200. Identical head snapshots do not imply identical churn costs.

### Exercise E — Distinguishing Gauge and Counter

Which query is valid?

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

or

~~~promql
rate(scrape_series_added[5m])
~~~

**Answer:** The first properly uses the `created_total` counter to obtain series/s. `scrape_series_added` is a gauge of approximate new series **per scrape**, so do not apply `rate` to it like a counter.

### Exercise F — Summing One Hour of Per-Target Churn

Which PromQL gets total per-target additions reported across scrapes in one hour?

**Answer:**

~~~promql
sum_over_time(scrape_series_added[1h])
~~~

This sums **observed gauge samples**, which is only an approximation; it may miss values between scrapes when self-monitoring Prometheus or get noisy on scrape cache resets.

### Exercise G — Does `created - removed = 0` Mean Zero Churn?

Created 80/s, removed 80/s. Does the system have churn?

**Answer:** **Yes**—gross creation churn is still 80/s. A zero net difference does not prove zero series-creation cost.

### Exercise H — Does `count_over_time` Count New Series?

~~~promql
count_over_time(http_requests_total[5m])
~~~

returns 20. Were 20 new series created?

**Answer:** No. The function counts **20 samples in the range for each series**, not identity creations. Use the TSDB creation counter and scrape additions to investigate churn.

### Exercise I — Classic Histograms Increasing Series Count

A histogram has 10 bucket boundaries (including `+Inf`) plus `_sum`/`_count`, 100 routes, and 10 instances. When all combinations exist, how many series?

**Answer:** `(10+2)×100×10=12,000` series, before counting other dimensions such as method or code.

### Exercise J — Does `labeldrop` Merge Counters?

Exporter outputs:

~~~text
requests_total{request_id="a"} 1
requests_total{request_id="b"} 1
~~~

After dropping `request_id`, does Prometheus automatically produce `requests_total{} 2`?

**Answer:** No. Metric relabeling does not aggregate by addition; both collide in identity and trigger duplicate-sample handling. Fix instrumentation so one counter accumulates properly, or drop the unneeded debug metric.

### Exercise K — Exceeding `sample_limit`

A job sets `sample_limit: 20000`. After metric relabeling, a scrape still has 21,000 samples. Does Prometheus ingest the first 20,000 and drop 1,000?

**Answer:** No. By Prometheus configuration, **the entire scrape is treated as failed**; inspect `up` and scrape errors. `sample_limit` also does not stop distinct label values from growing across multiple scrapes.

### Exercise L — Remote Write Filtering

`write_relabel_configs` drops a debug metric before remote shipping. Is local `prometheus_tsdb_head_series_created_total` guaranteed to fall?

**Answer:** No. The local TSDB already ingested those samples before remote write filtering. To cut local churn, fix the source or filter before local ingestion.

### Exercise M — Do Recording Rules Remove Raw Cost?

The rule `sum by(job)(rate(http_requests_total[5m]))` produces a single line in Grafana. If raw input has 1 million request-ID series, must the local TSDB still store them?

**Answer:** Yes, if still scraped and ingested. A recording rule cuts repeated dashboard query cost, not raw high-churn labels.

### Exercise N — Head Doesn't Drop Immediately After Fix

Creation rate fell from 1,000/s to 2/s after fixing the exporter, yet `head_series` stays high for 10 minutes. Did the fix fail?

**Answer:** Too early to conclude that. Old series remain in the head until GC/truncation cycles. Check created rate/scrape additions, then watch head trend, index/blocks, and storage over time.

### Exercise O — Churn After Prometheus Restart

`created_total` spiked right when the process restarted, and `scrape_series_added` spiked on the first scrape. Can we confirm the SDK just added dynamic labels?

**Answer:** No. Head replay and scrape cache initialization cause spikes too. Check `process_start_time_seconds`, logs, target lifecycle, and churn once stabilized.

### Exercise P — Comparing Sample Ingest and Churn

Target A scrapes 10,000 samples every 15 seconds and adds no series after startup. Target B scrapes 200 samples yet adds 180 new series every scrape. Which target has higher churn?

**Answer:** **B** has high per-scrape churn; A has high sample ingest volume with stable label sets. Monitor both load dimensions instead of relying on a single metric.

### Exercise Q — Choosing Dimensions for Business Goals

The team wants error rates by **enterprise/free** and lookup for individual requests. Should `user_id` and `request_id` be added as Prometheus labels?

**Answer:** Use bounded labels like `tenant_tier="enterprise|free"` or outcome/status for metrics; put `request_id` into logs/traces for drilldown. Do not put per-request or per-user IDs onto every series.

### Exercise R — When Can a Label Limit Drop Telemetry?

A scrape has one sample with 45 labels while `label_limit: 40`. Result?

**Answer:** The whole scrape can be marked failed because a sample exceeded the post-relabeling label limit. It is a guardrail, not an automatic trimmer of 5 extra labels. Fix instrumentation or label configuration before adjusting the limit.


## 19. Production Checklist: Controlling New Series Creation Rate

### 19.1. Metric and Label Contracts

- [ ] Every key metric has an owner and clear semantic/unit description.
- [ ] **Event identities** are separated from **aggregatable dimensions**.
- [ ] `request_id`, `trace_id`, `user_id`, email, session ID, and raw exception messages are excluded from regular labels.
- [ ] `route` uses a route template (`/orders/{id}`), never a raw URL path.
- [ ] Labels are checked for growth per request, job run, pod restart, or deployment.
- [ ] Dimensions have bounded value sets or an approved cardinality budget.
- [ ] Not all Kubernetes discovery metadata is copied blindly onto every metric.
- [ ] Multiplicative impact of labels and classic histogram buckets has been estimated.
- [ ] Labels preserving uniqueness across instance/cluster/tenant are retained.
- [ ] Controlled zero-initialization is considered for metrics with small bounded label sets.
- [ ] Logs/traces/events handle per-ID detail instead of forcing Prometheus labels.
- [ ] Exporter/SDK label edits go through telemetry contract review and tests.

### 19.2. Measuring Churn, Not Just Cardinality

- [ ] Dashboard includes `prometheus_tsdb_head_series` per Prometheus instance.
- [ ] Dashboard includes `rate(prometheus_tsdb_head_series_created_total[5m])` and a longer window for baseline.
- [ ] Dashboard includes `rate(prometheus_tsdb_head_series_removed_total[5m])` for head lifecycle without confusing it with target removal.
- [ ] Never subtract removed from created to claim zero gross churn.
- [ ] Appended samples/s is tracked to separate high ingest from high churn.
- [ ] `scrape_series_added` and `scrape_samples_post_metric_relabeling` are tracked to pinpoint addition sources.
- [ ] `rate(scrape_series_added[5m])` is never used as if it were a counter.
- [ ] When using `sum_over_time(scrape_series_added[1h])`, understand it approximates observed gauge samples only.
- [ ] `up` and self-metric absence are checked; no-data is not filled with zero.
- [ ] Process restarts/replays and initial target discoveries are correlated to filter normal spikes.
- [ ] Under HA, clarify whether measuring one TSDB instance or combined multi-replica cost.
- [ ] `created_total` is read in context of counter resets/replays, not as an absolute count of distinct identities.

### 19.3. Cost and Root-Cause Analysis

- [ ] Snapshot `/api/v1/status/tsdb` captured with a reasonable `limit`.
- [ ] Checked `seriesCountByMetricName` and `labelValueCountByLabelName`, not just `headStats.numSeries`.
- [ ] Never sum label-pair counts into total unique series.
- [ ] Never confuse `memoryInBytesByLabelName` with total process RAM.
- [ ] Checked CPU/RSS/GC, head chunks, disk/WAL, query latency, and remote write backlog.
- [ ] Checked for duplicate scrapes across multiple jobs and Kubernetes target churn.
- [ ] Distinguished retaining old series in head from actively creating new series.
- [ ] Never took a single-line Grafana chart as proof that the raw query touched few series.
- [ ] Verified recording rules reduce output labels rather than mirroring raw cardinality.
- [ ] Capacity estimated from creations/s, samples/s, label bytes, retention, and storage capacity.

### 19.4. Remediation and Safety Limits

- [ ] Instrumentation fixes at the source are prioritized over Prometheus workarounds.
- [ ] If dropping metrics via `metric_relabel_configs`, verified no required alerts/SLIs/dashboards are lost.
- [ ] Never used `labeldrop` as a sum; verified against collisions and duplicate identities.
- [ ] Never treated `write_relabel_configs` as a way to reduce local TSDB ingestion.
- [ ] Understand `sample_limit` and `label_limit` can fail **the entire scrape**.
- [ ] Never treated lowering `scrape_interval` or retention as a cure-all for churn.
- [ ] Never delete WAL or TSDB blocks hastily to fix label costs.
- [ ] Creation-rate alert thresholds are set from baseline and capacity, handling rollout noise.
- [ ] Independent monitoring covers Prometheus itself if self-monitoring fails.
- [ ] Telemetry fixes roll out incrementally with `up` and downstream SLI checks.
- [ ] When per-tenant/per-pod drilldown is needed, explicit owner, quota, retention, and cost sign-off exist.

### 19.5. Confirming Improvement

- [ ] Churn rate and scrape additions return to baseline after startup/rollout stabilization.
- [ ] New label values are bounded, with zero raw IDs in metric labels.
- [ ] Head cardinality/blocks stabilize or fall along the TSDB lifecycle without expecting instant drops.
- [ ] Sample ingestion and request/error/latency SLIs remain complete without unintended filtering.
- [ ] `up` stays healthy with zero limit-triggered scrape failures.
- [ ] Remote write queue, query latency, and resource footprint show measurable improvement.
- [ ] Decisions are documented in metric contracts/runbooks and enforced via CI/reviews.
- [ ] Incident report records UTC timestamps, Prometheus instance, label changes, and before/after metrics.

**Key point to remember:** Prometheus performance depends not only on **how many series sit in the head**, but also on **how rapidly new series are spawned by changing labels**. Every new identity incurs metadata/index/WAL/head/GC cost and can inflate remote-write memory, while a stable series appends samples far more efficiently. Measure **created rate + scrape additions + head cardinality + sample ingest + resource health**, then fix **dynamic labels at the source**; relabeling is only a conditional supporting tool.

## References

1. [Prometheus — Metric and label naming: every label combination creates a new time series](https://prometheus.io/docs/practices/naming/)
2. [Prometheus — The Zen of Prometheus: cardinality and design conventions](https://prometheus.io/docs/practices/the_zen/)
3. [Prometheus — Data model: identity by metric name and label set](https://prometheus.io/docs/concepts/data_model/)
4. [Prometheus — Jobs and instances: up, scrape samples, scrape_series_added](https://prometheus.io/docs/concepts/jobs_instances/)
5. [Prometheus — Local storage: head, WAL, blocks, retention, and compaction](https://prometheus.io/docs/prometheus/latest/storage/)
6. [Prometheus — HTTP API: TSDB head status and top cardinality statistics](https://prometheus.io/docs/prometheus/latest/querying/api/)
7. [Prometheus — Configuration: target relabeling, metric relabeling, scrape limits](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
8. [Prometheus — Query functions: rate, increase, sum_over_time, absent](https://prometheus.io/docs/prometheus/latest/querying/functions/)
9. [Prometheus — Query operators: sum by, topk, vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
10. [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
11. [Prometheus — Remote write tuning: WAL reader, series cache, memory, and backlog](https://prometheus.io/docs/practices/remote_write/)
12. [Prometheus — Recording rules: groups and evaluation](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
13. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
14. [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
15. [Prometheus TSDB — Head instrumentation in project source](https://github.com/prometheus/prometheus/blob/main/tsdb/head.go)
16. [Robust Perception — Finding churning targets with scrape_series_added](https://www.robustperception.io/finding-churning-targets-in-prometheus-with-scrape_series_added/)

**Version note:** Self-metric names and HTTP API fields are described based on public Prometheus documentation as of 06/12/2026. Exact names/labels, cache behavior, and feature flags can change across releases. In production, verify the **build version, actual `/metrics` exposition, loaded config, and API schema of your running process**; all workload thresholds/numbers in this lesson are illustrative examples, not official limits.

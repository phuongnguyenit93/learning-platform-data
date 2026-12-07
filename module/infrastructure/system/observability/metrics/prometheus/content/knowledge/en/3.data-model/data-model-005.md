# Distinguishing Float Samples from Native Histogram Samples

In Prometheus, a time series is identified by **its metric name and label set**. At each point in time, the series holds a **sample**: either a **float sample** or a **native histogram sample**. The two sample types differ in the very type of value stored, queried, and aggregated. Confusing a histogram that has “many buckets” with “many time series” leads to wrong PromQL, empty dashboards, or miscalculated cardinality.

This lesson belongs to the **Data Model** chapter of **OBSERVABILITY_METRICS_PROMETHEUS**. This knowledge underpins operating scraping/discovery/relabeling, designing labels, writing PromQL, recording and alerting rules, visualizing data in Grafana, managing TSDB, and handling performance as series counts grow. **The goal** is to read a sample, recognize its value type, and choose the right operations.

## 1. A Sample in the Prometheus Data Model

Picture a time series as follows:

~~~text
metric name + labels
       |
       v
http_requests_total{job="api",instance="api-1",status="200"}
       |
       +---- 12:00:00 ---- 100
       +---- 12:00:15 ---- 125
       +---- 12:00:30 ---- 139
~~~

Each data entry at a point in time consists of:

1. **Timestamp:** point in time with millisecond precision in the data model.
2. **Value:** either a **float64** number or a **native histogram** object.

The metric name and label set identify the **time series**, not the sample type. Changing a label, such as from **instance="api-1"** to **instance="api-2"**, creates a different time series. The same series can contain float samples during one period and native histogram samples during another if the system changes how it emits or ingests data; this is a real-world migration consideration.

~~~mermaid
flowchart TD
    A["Time series: metric name + label set"] --> B["Samples by timestamp"]
    B --> C["Float sample: one float64 number"]
    B --> D["Native histogram sample: count + sum + bucket distribution"]
    C --> E["TSDB stores samples, PromQL computes"]
    D --> E
~~~

**Do not confuse three concepts:**

- **Float sample** and **native histogram sample** are **sample value types**.
- **Counter, Gauge, Histogram** describe **metric semantics**; counter/gauge do not equate to separate storage value types in TSDB.
- **Scalar, instant vector, range vector, string** are **PromQL expression result types**. An instant vector can contain float samples, native histogram samples, or a mix across different series. A range vector can hold multiple timestamps per series.

For example, **up{job="api"}** typically returns an instant vector of float samples equal to 0 or 1. Directly selecting a native histogram also returns an instant vector, but each element's value can be a histogram rather than a single number.

## 2. What Is a Float Sample?

A float sample has **a single float64 numeric value at a timestamp**. This is the familiar sample format when scraping counters, gauges, and all component series of a classic histogram.

Examples:

~~~text
# Text exposition examples, illustrative values:
up{job="api",instance="api-1:8000"} 1
http_requests_total{job="api",status="200"} 1250
process_resident_memory_bytes{job="api"} 268435456
node_load1{instance="node-1:9100"} 0.82
~~~

Although these metrics convey different meanings, each line carries one number. A single Counter sample **1250** does not itself embed the “monotonically increasing” rule; interpretation comes from metric type/metadata, naming conventions, and instrumentation semantics. Both a Counter and a Gauge can be represented using float samples.

| Metric | Typically | What Does the Value Represent? | Common Query Approach |
|---|---|---|---|
| **http_requests_total** | Float Counter | Cumulative requests up to scrape time | **rate()**, **increase()** |
| **queue_depth** | Float Gauge | Number of items currently in the queue | Threshold comparisons, **avg_over_time()** |
| **up** | Float Gauge | Whether Prometheus scraped the target (1) or failed (0) | **== 0**, **min_over_time()** |
| **http_request_duration_seconds_bucket** | Classic histogram float Counter | Observation count not exceeding **le** | **rate()** then **histogram_quantile()** |

IEEE 754 float values can include **NaN**, **+Inf**, and **-Inf** in supported cases, which does not turn them into histograms. Seeing a decimal point does not imply a metric is a Gauge; a Counter also uses float64.

### 2.1. Interpreting Changes in Float Samples

Suppose an instance's Counter scraped at 12:00, 12:01, and 12:02 reads **100**, **160**, and **220**. Over two minutes it increased by 120, averaging 1 request/second. Standard PromQL syntax is:

~~~promql
rate(http_requests_total{instance="api-1:8000"}[5m])
~~~

**rate()** estimates the per-second rate of increase while handling Counter resets and scrape timing jitter. Manually subtracting **220 - 100** to trigger alerts fails when targets restart or lack sufficient samples.

For a Gauge like **queue_depth**, **rate(queue_depth[5m])** generally does not answer how many items are queued; query it directly or use **avg_over_time()**, **max_over_time()** depending on the question.

## 3. What Is a Native Histogram Sample?

A native histogram sample stores **a distribution of observations in a single composite value**. One sample typically carries:

- **Count:** number of observations.
- **Sum:** sum of observed values.
- **Buckets:** observation counts falling within value intervals; native histograms can use standard exponential bucket schemas or custom bucket boundaries depending on the data source.
- **Bucket schema, zero bucket width, negative/positive buckets as applicable:** metadata needed to interpret the distribution.
- **Counter or gauge flavor:** unlike float samples, native histogram samples can carry information about the histogram's counter/gauge semantics.

The key point is that **buckets are fields inside one sample**, rather than each bucket necessarily being a separate time series. When Prometheus scrapes an endpoint exposing native histograms over a supported protocol, it can receive one histogram sample per label set at a given timestamp.

### 3.1. Request Duration Distribution Example

An application observes 5 requests with processing times:

~~~text
0.05 s, 0.08 s, 0.12 s, 0.35 s, 0.60 s
~~~

Then:

- Count = **5**.
- Sum = **1.20 seconds**.
- Mean = **1.20 / 5 = 0.24 seconds**.
- The bucketed distribution lets us estimate where most request latencies fall.

The diagram below is a **conceptual learning model**, not the actual text exposition payload or JSON of a native histogram. Boundaries below are simplified; real native histograms have specific schemas and bucket encodings:

~~~text
http_request_duration_seconds{job="api",instance="api-1"}
  timestamp: 12:00:00
  native_histogram_value:
    count: 5
    sum: 1.20
    buckets (simplified):
      (0,    0.1] : 2
      (0.1,  0.5] : 2
      (0.5,  1.0] : 1
~~~

At 12:00:15, the same series may receive **another native histogram sample**, e.g., cumulative count rising to 30 and bucket counts increasing accordingly if it is a **counter histogram**. This does not mean Prometheus stores 30 separate per-request records. It stores a statistical summary of observations aggregated by instrumentation.

Native histograms can achieve higher bucket resolution than classic histograms without configuring a long list of fixed boundaries per metric. Exponential-schema buckets typically have relative-width scaling, a dedicated zero bucket, and support for negative values. Sample size depends on active bucket count, schema, and encoding properties; **one native histogram sample is larger than one float sample** in terms of information carried, though one native histogram metric can require far fewer time series than many classic **_bucket** series.

### 3.2. Counter Histograms and Gauge Histograms

A histogram tracking request latency since process startup typically has **counter flavor**: count and buckets accumulate as more observations occur. A histogram describing a point-in-time distribution, such as the age distribution of tasks currently sitting in a queue, may carry **gauge flavor**.

Distinguish between **an accumulating histogram** and **a histogram after rate()**:

- For a counter histogram, **rate(metric[5m])** produces a histogram representing per-second observation rates across buckets, count, and sum. That result behaves like a gauge histogram inside the PromQL expression.
- For a gauge histogram, **rate()** does not express “cumulative event rate” as usually expected and may trigger a flavor warning. Depending on the goal, use the current distribution directly or delta functions designed for gauge histograms.

Because native histograms carry flavor, Prometheus can emit warnings when mismatched operations are used. Float samples **do not store flavor**, so query authors must know each metric's semantics.

## 4. Is a Classic Histogram a Native Histogram?

**No.** A classic histogram is a **family of multiple time series containing float samples**. For example, a classic histogram with base name **http_request_duration_seconds** can expose:

~~~text
http_request_duration_seconds_bucket{job="api",le="0.1"} 20
http_request_duration_seconds_bucket{job="api",le="0.3"} 55
http_request_duration_seconds_bucket{job="api",le="1"} 90
http_request_duration_seconds_bucket{job="api",le="+Inf"} 100
http_request_duration_seconds_sum{job="api"} 25.0
http_request_duration_seconds_count{job="api"} 100
~~~

These are **six float-sample series**, because the metric names and/or **le** labels differ. Classic buckets are **cumulative**: bucket **le="0.3"** counts all observations up to 0.3 seconds, including those already counted in **le="0.1"**. The **+Inf** bucket gives the total observation count and should equal **_count** for the same timestamp and label set.

By contrast, a native histogram normally emits one sample tied to the base name **http_request_duration_seconds** for that label set; count, sum, and buckets reside inside the sample. With native histograms, querying **http_request_duration_seconds_bucket** may return nothing unless the application also emits classic histograms.

~~~mermaid
flowchart LR
    O["100 request latency observations"] --> C["Classic histogram"]
    O --> N["Native histogram"]
    C --> C1["_bucket{le=...}: multiple float series"]
    C --> C2["_sum: float series"]
    C --> C3["_count: float series"]
    N --> N1["One series; each sample is a histogram<br/>containing count, sum, buckets"]
~~~

### 4.1. Comparison Table of the Three Common Forms

| Characteristic | Regular Float Sample | Classic Histogram | Native Histogram |
|---|---|---|---|
| **Value of a single sample** | One float64 number | Each sample is still a float64 number | A structure with count, sum, buckets... |
| **Series per base label set** | Usually one | Many series (**_bucket** per **le**, **_sum**, **_count**) | Usually one for the histogram metric |
| **Metric name in queries** | Direct metric name | **_bucket**, **_sum**, **_count** | Base histogram name |
| **Buckets** | Not inside sample | Series count scales with **le** bounds | Stored inside the sample |
| **Bucket boundaries** | Not applicable | Usually pre-configured in instrumentation | Can use standard exponential schemas or custom boundaries |
| **Atomicity of count/sum/buckets** | Not applicable | Component series can be processed separately | Components travel together in one sample |
| **Common PromQL for p95** | Not directly applicable | **histogram_quantile()** on **rate(_bucket)** | **histogram_quantile()** on **rate(base metric)** |
| **Cardinality** | Driven by label set | Multiplied by bucket count and auxiliary series | Does not multiply series count by internal buckets |

**Note:** Both classic and native histograms can be exposed for the same metric family in some setups to aid migration. Seeing both **_bucket** series and native samples does not make them the same sample type.

### 4.2. Common Terminology Mistakes

- “Histogram is a distinct sample type” is only accurate when referring to **native histogram samples**. Classic histograms do not produce PromQL histogram sample types.
- “A metric ending in **_bucket** must be a native histogram” is wrong; in standard design, that suffix belongs to **classic histograms**.
- “Native histograms have no buckets” is wrong; native histograms **do have buckets**, stored inside the sample itself.
- “Renaming the metric to strip **_bucket** suffices to migrate to native” is wrong; the data source must actually emit or convert to native histograms and the ingestion pipeline must support them.

## 5. How Does PromQL Differ by Sample Type?

PromQL functions do not necessarily treat floats and histograms identically. The examples below assume a request duration metric with base name **http_request_duration_seconds**, targets scraped every 15s, and cumulative Counter or counter-histogram metrics.

### 5.1. Computing p95 Latency Across Multiple Instances

**Classic histogram:** take the rate of each bucket series, then aggregate by **job** and **le** to preserve bucket boundaries:

~~~promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

**Native histogram:** take the rate of histogram samples, aggregate by **job**, then compute the quantile. There is no need to keep an **le** label, because native histograms do not represent buckets as separate **le**-labeled series:

~~~promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

**histogram_quantile()** estimates the quantile from the bucket distribution rather than retrieving individual request latencies. Accuracy depends on histogram resolution and intra-bucket interpolation.

**Order matters:** apply **rate() before sum()** so each instance's Counter resets are handled individually. Summing cumulative values across replicas before taking a rate breaks when one replica restarts.

### 5.2. Total Requests/Second

When an independent float Counter **http_requests_total** exists, request rate is:

~~~promql
sum by (job) (rate(http_requests_total[5m]))
~~~

With a **classic histogram**, **_count** is an ordinary float Counter:

~~~promql
sum by (job) (rate(http_request_duration_seconds_count[5m]))
~~~

With a **native histogram**, you must **extract the count from the histogram** after taking the rate:

~~~promql
sum by (job) (
  histogram_count(rate(http_request_duration_seconds[5m]))
)
~~~

Which can be equivalent in intent to:

~~~promql
histogram_count(
  sum by (job) (rate(http_request_duration_seconds[5m]))
)
~~~

**histogram_count()** returns **float samples** representing the count; the result is no longer a histogram value after this step. Depending on label grouping, the two forms yield numerically equivalent results when aggregated histograms are compatible.

### 5.3. Average Processing Duration

With classic histograms, use **_sum** and **_count**, take rates of both, and divide:

~~~promql
sum by (job) (rate(http_request_duration_seconds_sum[5m]))
/
sum by (job) (rate(http_request_duration_seconds_count[5m]))
~~~

With native histograms, extract the sum/count ratio from the aggregated histogram rate:

~~~promql
histogram_avg(
  sum by (job) (rate(http_request_duration_seconds[5m]))
)
~~~

Or explicitly:

~~~promql
histogram_sum(sum by (job) (rate(http_request_duration_seconds[5m])))
/
histogram_count(sum by (job) (rate(http_request_duration_seconds[5m])))
~~~

**histogram_avg()** is a dedicated function extracting the mean of **observations inside a histogram**. It differs from **avg()** (the aggregation operator) applied to histograms: **avg()** averages **across histogram samples**, yielding another histogram.

Never take a simple average of per-instance averages when instances handle different request volumes; aggregate sums and counts first to get a properly weighted mean.

### 5.4. Fraction of Requests Below an SLO Threshold

Another native histogram example estimates the fraction of requests with latency from **0 to 0.3 seconds**:

~~~promql
histogram_fraction(
  0,
  0.3,
  sum by (job) (rate(http_request_duration_seconds[5m]))
)
~~~

**histogram_fraction()** returns a float, typically between 0 and 1 for valid data. This is a **bucket-based estimate**, not an exact per-request count. For data that can include negative values, choose an appropriate lower bound (e.g., **-Inf**). Typical request latencies are non-negative.

Classic histograms computing the fraction meeting/exceeding a threshold typically take the ratio of an **le** bucket to the **+Inf** bucket or **_count**; bucket boundaries must align with the target threshold for accurate cumulative interpretation.

### 5.5. Summary of Native Histogram Functions

| Function / Operator | Useful Input Type | Primary Output Type | Notes |
|---|---|---|---|
| **rate(native_histogram[5m])** | Counter histogram range vector | Histogram samples | Per-second rates for count/sum/buckets |
| **increase(native_histogram[5m])** | Counter histogram range vector | Histogram samples | Increase over query window, with extrapolation |
| **histogram_count()** | Instant vector of native histograms | Float samples | Extracts count |
| **histogram_sum()** | Instant vector of native histograms | Float samples | Extracts sum |
| **histogram_avg()** | Instant vector of native histograms | Float samples | Observation mean = sum / count |
| **histogram_quantile()** | Classic float buckets or native histograms | Float samples | Quantile estimation |
| **histogram_fraction()** | Compatible histogram distribution | Float samples | Estimated share of observations within bounds |
| **sum by (...) (histogram)** | Instant vector of compatible histograms | Histogram samples | Merges distributions; distinct from averaging observations |
| **min()**, **max()** | Float samples | Float samples | Ignores native histogram samples, possibly with annotation |

**histogram_count()**, **histogram_sum()**, and **histogram_avg()** cannot be used directly on classic histogram **_bucket** or **_count** series: they expect native histogram samples and ignore float samples.

## 6. Operations That Can Drop Samples When Both Types Mix

### 6.1. A Series Changes Type Over Time

When a system emitting **http_request_duration_seconds** as floats switches to native histograms with the **same metric name and labels**, that series may contain:

~~~text
12:00:00 : float sample
12:00:15 : float sample
12:00:30 : native histogram sample
12:00:45 : native histogram sample
~~~

Within a **[5m]** window spanning both float and native histogram samples, **rate()**, **increase()**, and **delta()** produce no output for that range-vector element; PromQL drops the element and emits a **warn-level annotation**. Inspect query warnings if dashboard gaps appear during a migration.

Other functions follow different rules. For example, **changes()** may count a float ↔ histogram type transition as a change; **resets()** also treats a type transition as a reset. Do not assume functions automatically convert floats into histograms or vice versa.

### 6.2. Aggregating Floats and Histograms in the Same Group

Suppose an expression forms a **job="api"** group containing a float sample from instance A and a native histogram sample from instance B. The query:

~~~promql
sum by (job) (http_request_duration_seconds)
~~~

cannot meaningfully “add a single number” directly to “an entire distribution”. Prometheus **drops the affected result group** and returns a **warn-level annotation**. The same applies to **avg()** when a group mixes types. Operators like **min()**, **max()**, and **topk()** are designed for floats and therefore **ignore histogram samples**, typically with an info-level annotation.

Even when all inputs are native histograms, **bucket layouts** are not always compatible. Prometheus reconciles compatible schemas during aggregation; if reconciliation fails, the resulting element is dropped with a warning. During migrations, always inspect annotations returned by the PromQL API rather than checking only whether a chart still draws numbers.

### 6.3. A Single Query Returning Both Sample Types

An instant vector can hold float samples on some series and native histogram samples on others. When querying the HTTP API **/api/v1/query** directly, float data uses the **value** field, whereas native histograms use the **histogram** field. For range queries, a series can have **values** (float), **histograms** (native), or both across a type-transition period. This provides direct evidence for identifying sample types when Grafana or UI abstractions hide underlying values.

Do not infer raw sample type purely from how a UI plots a chart. A panel displaying a float p95 line after **histogram_quantile()** may still be backed by native histogram inputs.

## 7. From Scrape to TSDB: Separating Cardinality from Sample Size

In operation, Prometheus scrapes endpoints, applies discovery/relabeling, writes samples to TSDB, and executes PromQL. The difference lies in series count and bytes per sample:

~~~mermaid
flowchart TB
    I["Instrumentation or exporter"] --> S["Scrape / receive data"]
    S --> L["Create series by metric name + labels"]
    L --> F["Float sample: 1 value"]
    L --> H["Native histogram sample: count + sum + buckets"]
    F --> T["TSDB: chunks, WAL, blocks"]
    H --> T
    T --> P["PromQL / recording rules / alerts"]
    P --> G["Grafana"]
~~~

Suppose a service has **50 instances**, each breaking down latency by **5 routes** and **3 statuses**. That yields up to **50 × 5 × 3 = 750** label combinations if every combination is observed.

- **Classic histogram** with 12 buckets (including **+Inf**) and two auxiliary series **_sum**, **_count**: up to **750 × 14 = 10,500 time series**.
- **Native histogram** normally has one series per combination: up to **750 time series**, though each sample can carry many internal buckets.

These figures are **cardinality math examples only**, not empirical benchmarks, and do not guarantee native histograms are cheaper for every workload. Bucket count, resolution, scrape interval, observation density, remote write traffic, and storage encoding still drive RAM/CPU/disk usage. Native histograms eliminate opening a separate series per bucket, yet **do not solve high label cardinality**: adding **user_id** or **request_id** as a label explodes series count in both models.

Prometheus exposes metrics like **prometheus_tsdb_head_series** to observe active series in the TSDB head, and **scrape_duration_seconds** to monitor scrape duration. Distinguish **series count** from **bytes or complexity per sample**; cost estimates based solely on series count can underestimate high-resolution native histograms.

## 8. Controlled Rollout and Migration to Native Histograms

### 8.1. Export and Ingestion Readiness

Storing native histograms requires all of the following simultaneously:

1. **Metric sources** (client libraries, exporters, or OpenTelemetry components) supporting emitting native histogram formats or converting histogram data into them.
2. **Prometheus ingestion/scraping** configured to support native histograms according to the running version.
3. **Remote write receivers, long-term storage, UIs, and query rules** aligned with this data type.

Simply changing a word in a metric name does not convert float samples into histogram samples. In Prometheus **3.8 and later**, there is the **scrape_native_histograms** configuration option; starting in **3.9**, the older **native-histograms** feature flag is no longer required to enable the capability. Example config for a supporting version:

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: api
    scrape_native_histograms: true
    static_configs:
      - targets:
          - api-1:8000
          - api-2:8000
~~~

This is an **ingestion** example; it does not imply every application on port 8000 automatically emits native histograms. When upgrading from 2.x or operating mixed-version ecosystems, consult the exact documentation for your deployed version. Some client libraries can expose both classic and native histograms; when collecting both concurrently is needed, check current version options such as **always_scrape_classic_histograms**. Additionally, some setups can convert classic histograms into **native histograms with custom buckets (NHCB)** at ingestion; this is convenient, though resolution and bucket characteristics differ from exponential-schema native histograms.

### 8.2. Safe Migration Path

- **Inventory** dashboards, recording rules, and alerting rules referencing **_bucket**, **_sum**, and **_count**; confirm whether they target classic histograms or similarly named metrics.
- **Test in a small environment** with sources and Prometheus supporting native histograms; verify scrape targets, labels, query API responses, and PromQL results.
- **Compare over identical windows** for p95, request rate, mean latency, and SLO fraction to understand differences from bucket resolution/interpolation rather than expecting identical numbers.
- **Migrate source by source and rule by rule**, watching out for groups mixing float/native samples and **rate()** windows spanning type-transition timestamps. You may use distinct metric names during transition to avoid changing value types within a series, depending on architecture and compatibility commitments.
- **Monitor RAM, TSDB, PromQL CPU, and remote write** after expanding rollout; evaluate both bytes/sample and series count.
- **Update Grafana dashboards** to consume PromQL expressions producing numeric outputs (p95, SLO attainment, mean). Do not assume every panel/plugin renders raw histogram objects natively.

Recording rules can store histograms after **rate/sum**, or store derived float metrics. Example:

~~~yaml
groups:
  - name: api_latency
    interval: 30s
    rules:
      - record: job:http_request_duration_seconds:rate5m
        expr: |
          sum by (job) (
            rate(http_request_duration_seconds[5m])
          )
      - record: job:http_request_duration_seconds:p95
        expr: |
          histogram_quantile(
            0.95,
            job:http_request_duration_seconds:rate5m
          )
~~~

The first rule outputs **native histogram samples** when fed compatible native histograms; the second rule outputs **float samples** because **histogram_quantile()** reduces the distribution to a number. Alerting rules can use the float p95 metric, preferably adding a minimum traffic guard to prevent noise during very low traffic or missing samples.

## 9. Common Data-Reading Errors and Troubleshooting

| Symptom | Cause to Check | Diagnostic Action |
|---|---|---|
| Query for **..._bucket** returns no data after migration | Source now emits only native histograms | Query base metric and update expression to **histogram_quantile(rate(...))** |
| **histogram_count(metric)** returns empty | **metric** is float or classic histogram | Use **..._count** for classic; verify native histogram samples actually exist |
| P95 drops out during a deploy window | Both float and native histograms exist in the rate window | Check query warnings, naming strategy, and type-switch timeline |
| **sum by (job)** drops a group | Group mixes floats and histograms or irreconcilable layouts | Inspect per-series type, labels, instrumentation version, and query annotations |
| **min()**/**topk()** excludes histograms | Operator applies to float samples | Extract numbers via **histogram_count()**, **histogram_avg()**, or **histogram_quantile()** first |
| Dashboard reports “non-numeric” value | Panel received raw histogram instead of a float output | Use PromQL to extract p95/mean/count or a compatible visualization panel |
| Fewer TSDB series yet higher CPU | Native histogram has high bucket resolution or heavy distribution queries | Tune resolution if appropriate, optimize rules, and monitor resources |
| Counter “drops” after deploy | Process restart, reset, or label change | Use **rate()**, check resets and instance labels |
| SLO metrics differ between classic and native | Different bucket boundaries and interpolation | Compare resolution, SLO thresholds, and histogram configuration |

Diagnostic workflow: **confirm target exists**, verify scrape succeeds, check metric name and label set, **inspect sample type**, test PromQL matching that type, read warnings/annotations, and only then adjust recording rules or Grafana. If a native histogram query returns a float, that may be the expected output of functions like **histogram_sum()** or **histogram_quantile()**.

## 10. Self-Check Exercise

**Context:** an operations team manages a 2-instance API. Initially the application exposed classic histograms, and then began testing native histograms to reduce series counts from dozens of buckets.

### 10.1. Classify the Data

Examine four descriptive sample groups below:

~~~text
(A) up{job="api",instance="api-1"} 1

(B) http_request_duration_seconds_bucket{job="api",le="0.5"} 700
    http_request_duration_seconds_count{job="api"} 900

(C) http_request_duration_seconds{job="api",instance="api-1"}
    @ 12:00:00 -> native_histogram{count=900, sum=135.0, buckets=...}
    (conceptual notation, not actual text exposition)

(D) histogram_quantile(0.95, rate(http_request_duration_seconds[5m]))
    -> {job="api",instance="api-1"} 0.36
~~~

Answer: **(1)** Which groups contain float samples? **(2)** Which group contains a native histogram sample? **(3)** Which group is a result that converted a histogram into a float? **(4)** Can **histogram_count()** be applied directly to group B?

**Answers:** A and the series in B are float samples. C is a native histogram sample (conceptual representation). D is a float sample resulting from the quantile calculation. Do not use **histogram_count()** on B; for classic histograms, read **_count** directly or use **rate(_count[5m])** depending on the question.

### 10.2. Write Queries for the Scenarios

1. **Compute overall API p95 with classic histogram:** apply **rate(http_request_duration_seconds_bucket[5m])**, sum by **le**, call **histogram_quantile(0.95, ...)**.
2. **Compute overall API p95 with native histogram:** apply **sum(rate(http_request_duration_seconds[5m]))** then **histogram_quantile(0.95, ...)**.
3. **Compute requests/second from native histogram:** apply **histogram_count(rate(http_request_duration_seconds[5m]))**, then aggregate by job if needed.
4. **Compute overall API mean latency from native histogram:** aggregate histograms by job after **rate()**, then apply **histogram_avg()**.
5. **When a query returns no data during a 5-minute transition:** inspect sample types and annotations before deciding to raise scrape intervals or rewrite PromQL.

Sample overall API p95 answers:

~~~promql
# Classic:
histogram_quantile(0.95, sum by (le) (
  rate(http_request_duration_seconds_bucket[5m])
))

# Native:
histogram_quantile(0.95, sum(
  rate(http_request_duration_seconds[5m])
))
~~~

These are **two independent queries**; do not paste both together into a PromQL input if your runner does not support comments or multiple expressions. To test, run each expression separately, compare over the same time range, and select series actually present in your system.

### 10.3. Completion Criteria

Learners complete the lesson when they can:

- Identify **timestamp and value type** of a sample and distinguish it from series identity.
- Explain why a classic histogram consists of **multiple float-sample series**, whereas a native histogram holds the distribution in **one sample**.
- Write correct PromQL for **count, mean, and p95** in each format and understand why **rate() must precede sum()**.
- Recognize **mixed float/native** cases that cause queries to drop results, along with bucket schema compatibility risks.
- Estimate cardinality across labels/buckets and design a migration plan aligned with TSDB storage, rules, and dashboards.

## Quick Takeaways

- **Float sample = timestamp + one float64 value.** Counters, Gauges, and classic histogram series all produce float samples.
- **Native histogram sample = timestamp + a distribution of count, sum, buckets, and required metadata.** One sample is not a single scalar number.
- **Classic histograms are not native histograms:** classic consists of multiple float series suffixed **_bucket**, **_sum**, and **_count**; native uses histogram samples under the base metric name.
- **Sample type can change over time within the same series**, causing issues for range-vector operations like **rate()**.
- **histogram_count()**, **histogram_sum()**, and **histogram_avg()** reduce native histograms to floats; **histogram_quantile()** also returns floats, calculated from the distribution with bucket-dependent accuracy.
- **Native histograms reduce series explosion caused by classic buckets**, yet still require controlling labels, resolution, storage cost, query rules, and end-to-end system compatibility.

## References

- [Prometheus – Data model](https://prometheus.io/docs/concepts/data_model/): time series, sample values, labels.
- [Prometheus – Metric types](https://prometheus.io/docs/concepts/metric_types/): Counter, Gauge, classic/native histogram.
- [Prometheus – PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): sample types, instant/range vectors, mixed samples.
- [Prometheus – PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, histogram_quantile, histogram_avg, histogram_count, histogram_sum.
- [Prometheus – Native histograms specification](https://prometheus.io/docs/specs/native_histograms/): bucket distribution, schema reconciliation, operations, and mixed-type warnings.
- [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/): measuring latency and choosing the right histogram.

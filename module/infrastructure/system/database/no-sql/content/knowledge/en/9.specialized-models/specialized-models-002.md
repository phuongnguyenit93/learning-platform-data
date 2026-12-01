# Label Cardinality, Data Retention, and Time-Based Aggregation

In a monitoring system, even a simple question like “what percentage of CPU is in use?” can generate tens of thousands of data series. CPU is measured per host, deployment region, environment, core, and timestamp; each attribute combination has its own history. If you attach **userId**, **requestId**, or raw URL paths as labels, the number of series can grow rapidly and exhaust system memory long before sample value storage on disk becomes the main issue.

That is why three decisions must be designed together in specialized NoSQL systems for time-ordered data:

1. **Label cardinality:** how many distinct time series exist and how fast do new series appear?
2. **Data retention:** how long is each resolution kept, in which storage tier, and by what mechanism is it deleted?
3. **Time-based aggregation (aggregation, rollup, downsampling):** how are fine-grained measurements turned into per-minute, per-hour, and per-day data while still answering business questions accurately?

These three factors are tightly bound to **query patterns** and **infrastructure cost**. Shortening retention does not fix active cardinality; aggregating points by the hour does not reduce label count; and a seemingly harmless average can hide a spike of errors lasting a few dozen seconds.

## 1. Context: The Time-Series Data Model

A measurement typically consists of a metric name, a set of labels, a timestamp, and a value:

~~~text
Metric:   http_requests_total
Labels:   service=checkout, env=prod, region=ap-southeast
Time:     2026-11-14T08:00:00Z
Value:    201389
~~~

Terminology varies across products: **metric name / measurement**, **label / tag / dimension**, **sample / point**, **series**, **field**. The underlying idea is that **a time series** is identified by **the metric name plus a label combination**, and contains samples over time.

Example in a Prometheus-like presentation format:

~~~text
http_requests_total{service="checkout",env="prod",region="asia"} 201389
http_requests_total{service="catalog",env="prod",region="asia"} 812004
http_requests_total{service="checkout",env="staging",region="asia"} 1346
~~~

These are **three series**, even though they share the name **http_requests_total**. When the value increases from 201389 to 201390 at the next timestamp, that is **a new sample of the first series**, not a fourth series.

An environmental measurement example:

| Metric | Labels | Timestamp | Value |
| --- | --- | --- | ---: |
| temperature_celsius | device=42, room=A | 10:00:00 | 24.3 |
| temperature_celsius | device=42, room=A | 10:00:15 | 24.4 |
| temperature_celsius | device=43, room=A | 10:00:00 | 26.1 |
| temperature_celsius | device=42, room=B | 10:00:00 | 22.0 |

Under the series identity rule above, these four rows represent **three series**. Device 42 in room A has two samples. Device 42 in room B is a different series even if the business views it as “the same device moved to a different room.”

Time-series databases such as **Prometheus, VictoriaMetrics, InfluxDB, OpenTSDB**, or tag-indexed solutions all have different internal mechanics. Product-specific examples and semantics should not be assumed to apply verbatim to every system. This lesson focuses on shared architectural decisions.

## 2. What Is Label Cardinality?

The **cardinality** of a label is **the number of distinct values** that label can take within the scope of the data under consideration.

For example:

~~~text
env     = {dev, staging, prod}             → cardinality = 3
region  = {asia, eu, us}                  → cardinality = 3
service = {catalog, checkout, payment...} → cardinality = 20
userId  = {1, 2, 3, ..., 10000000}        → cardinality = 10,000,000
~~~

**Series cardinality** is the number of distinct **metric name + label value set** combinations actually present in the data. When every combination exists, the series count can equal the product of label cardinalities:

\[
N_{\text{series,max}} \approx
N_{\text{metric}}\times \prod_{i=1}^{k}|L_i|
\]

Where **|Lᵢ|** is the number of values of the *i*-th label. The **approximately** sign emphasizes that this is an upper-bound model when all combinations can appear; actual cardinality depends on which combinations are truly written and each metric's label set.

For example, a metric has:

- 20 services.
- 3 environments.
- 4 regions.
- 10 instances per service/environment/region group.
- 6 statuses or outcome categories recorded as a label.

If all combinations exist, the series count is:

\[
20 \times 3 \times 4 \times 10 \times 6 = 14,400\text{ series.}
\]

Adding a **customerId** label with 100,000 values can raise the theoretical combinatorial space to **1.44 billion series**. In practice, every customer rarely hits every instance, yet the example illustrates how a single label with a large value domain **can** increase series count by multiple orders of magnitude.

### 2.1. Per-Label Cardinality Differs from Whole-Metric Cardinality

Two labels with 10 values each do not necessarily produce 100 series. If **region** has 10 values and each **datacenter** belongs to exactly one region, the actual number of region–datacenter pairs may be only 10 or 20, not 100.

Distinguish between:

| Concept | Meaning | Why measure it |
| --- | --- | --- |
| **Label cardinality** | Number of distinct values of a single label | Detects labels carrying IDs or excessively wide value domains |
| **Series cardinality** | Number of distinct metric + label combinations | Directly tied to management, index, and series lookup cost |
| **Active series** | Number of series considered active within the engine's measurement window | Closely tracks memory pressure in a TSDB ingesting continuously |
| **Historical series** | Series that previously existed and remain stored within retention | Affects index size, historical queries, and storage |
| **Series churn** | Rate at which new series appear and old series stop sending samples | Even if active series stay flat, high churn still incurs ingest/index cost |

A metric with 200,000 active but stable series differs from a metric with 200,000 active series that continuously **replace all their labels every 10 minutes**. The second case creates far more historical series identities and adds work for the head/index, compaction, or memory reclamation depending on the engine.

### 2.2. Examples of Safe and Dangerous Labels

| Label | Expected cardinality | Suitable as a metric label? | Notes |
| --- | --- | --- | --- |
| env=prod/staging | Low | Usually suitable | Used to filter/aggregate by environment |
| region=asia/eu/us | Low | Usually suitable | Stable label, useful for SLOs |
| service=checkout/catalog | Low or moderate | Usually suitable | Depends on service count |
| method=GET/POST/... | Low | Usually suitable | Values should be normalized |
| status_class=2xx/4xx/5xx | Low | Usually suitable | Specific codes can be used if bounded and needed |
| route=/orders/{id} | Moderate if using route templates | Usually suitable | **Never use raw paths containing IDs** |
| pod/instance_id | Can be high and change frequently | Use only when instance-level queries are needed | Monitor churn in containerized environments |
| user_id, session_id | Very high | Usually unsuitable | Record in logs/traces or an appropriate analytics store |
| request_id, trace_id | Nearly one value per request | Unsuitable as a general metric label | Use traces/spans or exemplars per engine capabilities |
| raw_url, sql_query | Potentially unbounded | Unsuitable | Normalize route/query class; avoid placing sensitive data in labels |

**“High cardinality” is not a fixed numeric threshold.** A system with 500,000 stable series and sufficient resources may run smoothly; a much smaller system can still overload if churn is high, index count is large, query fan-out is wide, or infrastructure is constrained.

## 3. Why Is High Cardinality Expensive?

A sample might carry only a timestamp and a number. Yet to store and query that sample, the system must also:

- Identify the series by metric name and label set.
- Maintain metadata/indexes to locate series matching filters.
- Manage state for actively written series in the hot region (*head* or equivalent structure).
- Encode, compress, and write samples over time.
- Serve queries that look up matching series and read their samples.
- Manage series lifecycle and expire historical data.

Therefore, there are **two distinct forms of growth to measure**:

~~~text
A. Sample volume growth:
   100,000 series, sampled every 15 seconds for 24 hours
   → 100,000 × 5,760 = 576,000,000 samples/day

B. Series identity growth:
   Each request carries a new requestId as a label
   → Can create nearly one new series per request
      even though each series holds only 1 sample
~~~

In case A, the main cost lies in sample volume and retention. In case B, indexes/metadata and series lifecycle can become the bottleneck. The two cases require different remedies.

### 3.1. Cardinality Is the Cost of “Data Dimensions”

Suppose a user asks:

> What was the HTTP 5xx error rate of the checkout service over the last 5 minutes in production?

The labels **service**, **env**, and **status_class** are useful because the query needs to group/filter by them. Meanwhile, **requestId** does not help compute the aggregate error rate, yet it fragments the data into millions of tiny series.

Values that do not serve an aggregate query dimension should not arbitrarily become labels. A practical rule is:

**Only put an attribute into a label when there is a clear query use case that filters or groups by it, its value set and rate of change are manageable, and the cost is acceptable.**

For investigating an individual request, use **tracing/logging** or an appropriately indexed event store. Depending on the product, an **exemplar** can link a measurement point to a specific trace without turning trace IDs into labels on every series.

### 3.2. Churn: A Load Multiplier Even When Current Series Count Is Moderate

In Kubernetes environments, attaching a **pod UID** or ephemeral pod name to every metric means each deployment can create thousands of new series. Old series stop receiving samples yet remain within retention or inside structures awaiting engine cleanup.

~~~text
Deploy 1: pod-a1, pod-b1 → many series
Deploy 2: pod-a2, pod-b2 → different series
Deploy 3: pod-a3, pod-b3 → yet more new series
~~~

When observing at the service level, you can **aggregate by service, route, and status** instead of keeping every pod identity in long-term reports. However, pod-level incident debugging still needs fine-grained data for a short window. You can maintain two tiers: high-resolution raw data for short-term investigation and service-level aggregates for long-term trends.

Do not solve churn by stripping all instance labels if operations still need to pinpoint a misbehaving node; weigh which query capabilities must be preserved.

## 4. Design Labels Before Emitting Data

Collecting a metric should start from **its intended query paths**:

~~~text
Question: Is the production checkout API experiencing elevated errors?
Group by: service, env, route, status_class
Time ranges: 5 minutes, 1 hour, 30 days
Required resolution: 15 seconds short-term; 5 minutes long-term
Not needed in metric labels: request_id, user_id, session_id
~~~

An example of poor instrumentation:

~~~text
http_request_duration_seconds{
  service="checkout",
  path="/orders/482719/payment",
  user_id="user-900287",
  trace_id="a93ef..."
} 0.142
~~~

Every new order/user/trace can create a new series. A better design for aggregate metrics:

~~~text
http_request_duration_seconds{
  service="checkout",
  route="/orders/{orderId}/payment",
  method="POST",
  status_class="2xx"
} 0.142
~~~

The example above illustrates **reducing the label value domain**. In practice, latency metrics usually use specialized histograms or summaries rather than a single gauge holding the most recent request's latency.

### 4.1. Labels Should Not Replace High-Cardinality Data Columns

Suppose we need to store temperatures for 2 million devices:

~~~text
temperature_celsius{device_id="D-001"} 24.3
temperature_celsius{device_id="D-002"} 25.1
...
~~~

At the conceptual model level, **device_id** may be a required dimension to inspect individual device history. However, before picking a metric-label TSDB for all that data, calculate:

- How many series will 2 million devices × multiple sensor types × other labels generate?
- How many devices are active concurrently?
- Do queries frequently look up one specific device, or only aggregate by region?
- Can the system partition by device/time and use a **time-series event store** instead of putting every device into the label index of a Prometheus-style metric engine?

**There is no rule that “deviceId is always forbidden.”** Whether a label value is sensible depends on the product, scale, query patterns, and infrastructure cost. What must be avoided is adding a high-cardinality dimension without estimating its cost.

### 4.2. Cardinality Reduction Techniques

| Technique | Example | Trade-off |
| --- | --- | --- |
| Normalize labels | raw path → route template | Loses per-concrete-path metric queries; compensated by traces/logs |
| Drop unused labels | Omit requestId | Reduces cardinality but loses that filter dimension in metrics |
| Coarsen value granularity | status_code → status_class | Loses 404 vs. 429 distinction if only the class is kept |
| Restrict allowed label values | Env/service/region from a controlled allowlist | Must handle unexpected values and maintain the list |
| Separate raw and aggregate | Keep instance short-term, service-level long-term | Adds a pipeline, requiring reconciliation and lag monitoring |
| Drop metrics/labels at ingest | Drop unused metrics or dynamic labels | Loses data past the filter; impact on dashboards/alerts must be known |
| Choose another storage engine | Event logs for requestId, TSDB for metrics | More system components, but better aligned with query models |

Merely renaming a label **does not reduce cardinality** if its values still have millions of variants. Likewise, naming userId a **tag** instead of a **label** does not eliminate the problem if the engine indexes tags.

## 5. Estimating Sample Volume, Storage, and Cost

With **S active series**, sampled at interval **Δ seconds**, daily sample volume (assuming every series emits steadily with no loss) is:

\[
N_{\text{samples/day}}=S \times \frac{86,400}{\Delta}
\]

Example:

~~~text
S = 100,000 active series
Δ = 15 seconds

Samples/series/day = 86,400 / 15 = 5,760
Total samples/day  = 100,000 × 5,760 = 576,000,000
~~~

Assuming **16 bytes/raw sample** as an illustrative estimate, sample data size is:

\[
576,000,000 \times 16
= 9,216,000,000\ \text{bytes/day}
\]

That is roughly **9.216 GB in decimal**, excluding indexes, metadata, compression, replication, WAL, block overhead, and other data tiers. Many TSDBs compress timestamps and values so actual bytes/sample differ significantly from this assumption. **Do not treat 16 bytes/sample as a universal constant across products.**

With 30-day retention at that steady rate, raw samples alone under this assumption total roughly **276.48 GB**. This is not final disk usage, nor does it account for **the cost of retaining millions of sparse historical series**.

### 5.1. Do Not Confuse the Three Control Knobs

| Change | Daily sample volume | Series count | Retained historical data |
| --- | --- | --- | --- |
| Increase sampling interval from 15s to 60s | Drops by ~4x all else equal | Does not necessarily drop | Resolution decreases |
| Drop the requestId label | Can drop dramatically if each request previously created its own series | Drops dramatically | Loses ability to filter metrics by requestId |
| Shorten retention from 90 days to 30 days | Does not alter current ingest rate | Does not alter active series | Reduces volume of retained historical data |
| 1-minute rollup replacing 15-second data in long-term tier | Reduces point count of rolled-up data | Unchanged if all labels are kept | Loses sub-minute detail |
| Rollup dropping the instance label | May decrease | Can reduce series significantly | Loses instance-level drill-down in aggregated data |

**Retention is not a cure for active high cardinality.** If a metric creates 500,000 new series per minute, even 1-day retention can overwhelm ingest due to series creation and indexing overhead.

## 6. Data Retention: Retention Is a Lifecycle Policy

A **retention policy** specifies which resolution is kept, where it is stored, and for how long. A system may keep full-resolution samples for 7 days for incident debugging while still needing hourly trends for 1 year.

Example:

| Data tier | Resolution | Illustrative retention | Questions supported |
| --- | --- | --- | --- |
| **Raw/hot** | 15 seconds | 7 days | Which instance experienced a brief incident minutes ago? |
| **Short rollup** | 1 minute | 30 days | How did load and errors vary over the month? |
| **Long rollup** | 1 hour | 365 days | Quarterly/annual growth trends and seasonality? |
| **Event archive** | Original format or daily-partitioned files | Per business need | Investigations, reprocessing, or analytics needing detailed events |

This is **a proposed policy**, not an automatic built-in capability of every TSDB. Some systems configure retention per bucket/database, some use separate time rules, and some require pipelines or remote storage to generate and keep rollups. **Standalone Prometheus**, for instance, has retention for its own TSDB data but **does not automatically generate multi-tier long-term downsampling as in the table above**. Recording rules or long-term storage systems can be used to create and retain aggregated series, depending on the chosen architecture.

### 6.1. TTL/Retention Is Not Immediate Physical Deletion

Many engines delete by block, partition, or background job. When retention expires:

- Data may **no longer be queryable** per contract even if files/blocks are not reclaimed immediately.
- Disk space may only shrink after compaction or block deletion.
- Backups, snapshots, replicas, and remote-write targets may retain data under **separate policies**.
- Late writes carrying timestamps outside retention may be rejected, ignored, or follow special lifecycle rules depending on the engine.

Therefore, check **accepted timestamp bounds, when data stops appearing in queries, when disk space is reclaimed, and backup policies**. Do not rely on retention alone to prove personal data has been purged from every copy.

### 6.2. Decisions Required Before Setting Retention

1. **Business need:** how far back do dashboards need to look, and at what minimum resolution?
2. **Investigation need:** when an error occurs, for how long do operators need per-instance/per-second visibility?
3. **Compliance need:** are there data retention/deletion mandates, access controls, or data classifications?
4. **Late data and corrections:** are late samples accepted? If a rollup was already computed, is it recomputed?
5. **Rebuildability:** is raw data stored elsewhere for reprocessing after TSDB retention expires?
6. **Cost:** how many bytes per tier, how many replicas, and how much data is scanned at query time?

A policy of “keep 30 days” is incomplete: it must state **what is kept** (raw, rollups, indexes, original events), **where**, and **what the application sees once data expires**.

## 7. What Are Downsampling and Rollup?

**Downsampling** turns a dense sequence of measurements into a sparser set of points. **Rollup** typically computes summary statistics over fixed intervals (*time buckets*), such as every 1 minute or every 1 hour.

Suppose temperature is sampled every 15 seconds:

~~~text
10:00:00 → 23.8°C
10:00:15 → 24.0°C
10:00:30 → 24.1°C
10:00:45 → 24.9°C
~~~

A rollup for the 10:00 minute might store:

~~~json
{
  "bucketStart": "2026-11-14T10:00:00Z",
  "count": 4,
  "sum": 96.8,
  "avg": 24.2,
  "min": 23.8,
  "max": 24.9
}
~~~

If you only store **avg=24.2**, you lose the peak of 24.9 and the sample count. Storing **min, max, sum, and count** uses more space than a single average, yet answers more questions and enables exact multi-bucket averages later.

### 7.1. Correct Average Formula When Merging Multiple Buckets

Suppose bucket A has average 10 from 2 samples, and bucket B has average 40 from 8 samples.

**Average of the two averages**:

\[
\frac{10+40}{2}=25
\]

But the **true average of the 10 samples**:

\[
\frac{10\times2+40\times8}{2+8}=34
\]

Hence, when rolling up from minutes to hours, keep **sum and count** (or sufficient statistics to recompute), then compute:

\[
\operatorname{avg}_{combined}=
\frac{\sum_i sum_i}{\sum_i count_i}
\]

Never compute a simple average of bucket averages when sample counts differ across buckets.

### 7.2. Sample-Weighted Differs from Time-Weighted

For sensors reporting at irregular intervals, a sample average can diverge from a time-weighted average.

Example:

~~~text
10:00 → temperature 20°C, holds for nearly 50 minutes
10:50 → temperature 40°C, emits 10 consecutive samples
~~~

The simple average of the 11 samples is near 38°C, even though 20°C lasted for most of the hour. To represent **the average temperature over the hour**, you may need a **time-weighted average**, integrating or weighting by observed duration alongside gap-handling rules.

Choosing sample mean versus time-weighted mean must come from **the meaning of the measurement**. No arbitrary downsampling engine will automatically infer the right business definition.

### 7.3. Time Aggregation Can Hide Spikes

Suppose 1 minute consists of 59 seconds at 20 ms latency and 1 second at 5,000 ms latency. Averaged per second, the minute's average is roughly:

\[
\frac{59\times20 + 1\times5,000}{60}
\approx 103\ \text{ms}
\]

A 5-second latency spike gets “smoothed” down to 103 ms. If the goal is detecting sudden latency regressions, store or query **max, latency distributions, histograms, or p99 computed from suitable data**. Otherwise, rollups can make historical dashboards look healthy while users actually suffered major outages.

## 8. Aggregations Must Match the Metric Type

No single **hourly AVG** fits all data. First, identify the metric type and how samples are interpreted.

| Data type | Example | Useful aggregations | Common mistake |
| --- | --- | --- | --- |
| **Gauge** | CPU usage, temperature, queue depth | min/max/avg, sum/count, last; time-weighted when needed | Summing all temperatures to mean “total temperature” |
| **Cumulative counter** | Total requests, total errors, bytes sent | delta/rate/increase over an interval, with reset handling | Taking AVG of raw counter values to measure requests/s |
| **Classic histogram** | Request counts in latency buckets | Sum matching bucket counts then compute quantiles/rates | Averaging per-instance p95 values |
| **Ratio** | Error rate, success ratio | Aggregate **numerator/denominator** before dividing | Unweighted average of ratios from differently sized groups |
| **Event occurrence** | A transaction or device alarm triggered | Windowed count, distinct count if defined | Double-counting duplicate events or treating missing events as 0 |
| **Last value** | Current status, inventory | Last with timestamp and freshness semantics | Summing/averaging discrete states |
| **Precomputed percentile** | Per-minute p95 latency | Requires mergeable distributions/histograms/sketches | Averaging per-minute p95s into an hourly p95 |

### 8.1. Counters and Reset Handling

A cumulative counter increases over time:

~~~text
10:00:00 → 100 requests
10:01:00 → 190 requests
10:02:00 →   5 requests  (process restarts, counter resets)
10:03:00 →  25 requests
~~~

Subtracting first from last yields **25 − 100 = −75**, clearly not the number of requests served. You must use a **reset-aware rate/increase** function supported by the TSDB, while recognizing that when a reset occurs between two scrapes, exact requests generated right before the reset may be unobserved in stored samples.

PromQL example:

~~~promql
sum by (service) (
  rate(http_requests_total{env="prod"}[5m])
)
~~~

Here, rate is computed **per series first**, and only then summed by service. This allows reset detection to apply to each underlying counter. Summing raw counter values across instances before computing rate can mask or misinterpret a single instance's reset.

When storing long-term rollups, store the incremental request count per bucket and valid duration metadata, or store rates with appropriate weights. Never sum end-of-minute cumulative counter values and call the result “total hourly requests.”

### 8.2. Error Rates Must Aggregate Numerator and Denominator

Suppose:

~~~text
Service A: 1 error / 10 requests    → 10% error rate
Service B: 10 errors / 1,000 requests → 1% error rate
~~~

The simple average of the two rates is **5.5%**. The true system-wide error rate is:

\[
\frac{1+10}{10+1000}=\frac{11}{1010}\approx 1.09\%
\]

To roll up and aggregate by region/service, keep **error_count** and **request_count** or equivalent statistics. Storing only standalone **error_rate_percent** makes accurate rollups difficult or impossible.

### 8.3. You Cannot Merge p95 by Averaging p95s

Two instances have p95 latencies of 100 ms and 300 ms. The system-wide p95 **is not** 200 ms, nor is it necessarily a weighted average of those two numbers. Percentiles depend on **the full sample distribution**.

To compute p95 across multiple instances or intervals, retain a mergeable distribution representation such as **histogram buckets** or an engine-supported sketch structure whose error bounds are understood. In a **Prometheus classic histogram**, each **le** (*less than or equal*) is a bucket label; you must preserve identical bucket boundaries and compute quantiles from properly summed counts.

Illustrative PromQL example:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{env="prod"}[5m])
  )
)
~~~

This example is for a **classic histogram**. Other histogram types, sketches, or summaries have different aggregation rules; do not apply the same formula mechanically.

## 9. Organizing Multi-Tier Rollups

An architecture can follow this flow:

~~~mermaid
flowchart TD
    A["Metric / sensor sources"] --> I["Ingest: parse, normalize labels, validate timestamp"]
    I --> R[("Raw series, 15s\n7-day retention")]
    I --> P["Windowed aggregation pipeline"]
    P --> M[("1-minute rollup\n30-day retention")]
    M --> H["Further rollup, preserving sum/count/min/max"]
    H --> Y[("1-hour rollup\n365-day retention")]
    Q["API / Dashboard"] --> R
    Q --> M
    Q --> Y
~~~

The diagram shows **one design option**; not every system comes with three built-in data tiers. You can use streaming pipelines, batch jobs, recording rules, or continuous aggregate features in a suitable product.

A minimal rollup table:

~~~text
Key:
  metric_name
  label_set_or_selected_dimensions
  bucket_start
  resolution

Values:
  sum
  count
  min
  max
  last
  quality_flags
~~~

For counters or histograms, the schema must differ: store deltas/bucket counts or mergeable components. Do not force every metric type into the same sum/count/min/max format when its semantics do not fit.

### 9.1. Queries Should Select the Tier by Time Range and Resolution

A dashboard:

- Viewing the **last 2 hours**: can read 15-second raw data to investigate spikes.
- Viewing **14 days**: can read the 1-minute rollup to reduce point count and cost.
- Viewing **1 year**: can read the 1-hour rollup to show trends.

Resolution must also match **pixel count and analytical purpose**. A 1,000-pixel-wide chart spanning one year cannot meaningfully display every 15-second sample; conversely, investigating a 20-second outage cannot rely solely on hourly data.

Applications should clearly indicate which tier is displayed, what resolution it uses, which labels were dropped, and what detail was lost. Avoid misleading viewers into thinking an aggregated point is an exact reading at the representative timestamp.

### 9.2. Multi-Tier Merging Requires Associativity

When rolling up 15 seconds → 1 minute → 1 hour:

- **sum:** add sums of matching meaning.
- **count:** add valid sample or event counts.
- **min/max:** take the min of mins or max of maxes.
- **average:** compute **total sum / total count**, never average of averages.
- **ratio:** merge numerator and denominator components, then divide.
- **histogram:** sum counts across compatible buckets, then compute quantiles.
- **last:** pick the record with the newest valid timestamp, not an arbitrary arrival order.

If a tier fails to preserve components sufficient for proper aggregation, upper tiers **cannot reconstruct them from a single average or p95 value**. Decide which queries are needed before discarding raw data.

## 10. Choosing Rollup Labels Is Also a Cardinality Decision

Suppose raw metrics have:

~~~text
cpu_usage{service="checkout", env="prod", region="asia", instance="pod-1"}
cpu_usage{service="checkout", env="prod", region="asia", instance="pod-2"}
...
~~~

If the 1-hour rollup keeps **instance**, the number of aggregated series may remain nearly equal to raw series; only sample count drops. If long-term reports only need **service + env + region**, we can aggregate away instance to cut both **series count** and **sample count**:

~~~text
Raw:
  (service, env, region, instance) × 15 seconds

Rollup:
  (service, env, region) × 1 hour
~~~

However, aggregation must preserve metric meaning:

- **Total requests/s** across instances can sum rates.
- **Average CPU percentage** across instances may need weighting by CPU capacity; do not blindly sum percentages and treat the result as cluster-wide utilization.
- **Latency p95** must be derived from merged distributions, not averaged from per-instance p95s.
- **Latency of a specific pod** will no longer be queryable once instance is dropped from the rollup.

This shows that **dropping a label changes the query contract**, not merely memory consumption.

## 11. Time Windows and Late-Arriving Events

A rollup typically groups data into windows such as:

~~~text
[10:00:00, 10:01:00)
[10:01:00, 10:02:00)
[10:02:00, 10:03:00)
~~~

The half-open interval **[start, end)** includes start and excludes end so a sample at exactly 10:01:00 does not fall into two adjacent windows.

Time concepts to keep separate:

| Timestamp | Meaning |
| --- | --- |
| **Event time** | When the event was measured/generated at the source |
| **Ingestion time** | When the storage system received and processed the sample |
| **Processing time** | When the aggregation pipeline ran |
| **Bucket start/end** | Logical bounds used to place samples into a window |
| **Watermark/allowed lateness** | Stream-engine policy estimating event-time progress and accepting late data |

For example, a sensor measures at **10:00:50**, but network congestion delays arrival until **10:03:20**. If the 10:00 rollup already finalized at 10:01, what happens?

Several policies exist:

1. **Accept and update the old bucket:** aggregated data may change after dashboards already displayed it.
2. **Keep the window open for a grace period:** improves accuracy at the cost of higher result publication latency.
3. **Drop excessively late data:** simpler, but reports must tolerate missing data.
4. **Periodic backfill:** re-read raw data from durable storage and recompute affected buckets.

Each policy impacts time-based reporting, checkpointing, and queries. **Never assume every TSDB allows arbitrary overwrites of historical data or automatically recomputes all existing rollups.**

### 11.1. Duplicate Events Can Corrupt Aggregations

If a source resends the same event three times, a naive **count** pipeline may increment by three. To count unique events, you need a **stable event ID** and an appropriate idempotency/deduplication mechanism.

In periodically scraped system metrics, the same timestamp and label set can have different overwrite/duplicate semantics than an event stream. Understand your product's and pipeline's deduplication behavior; do not treat one engine's duplicate handling as a universal NoSQL guarantee.

## 12. Sample Gaps Are Not Zero Values

A very common aggregation error is treating **no sample** as equivalent to **a sample with value 0**.

~~~text
10:00 → cpu_usage = 40%
10:01 → no sample (agent disconnected)
10:02 → cpu_usage = 45%
~~~

Filling 0 at 10:01 gives a three-minute average of (40 + 0 + 45)/3 ≈ **28.3%**, whereas the average across the two observed samples is **42.5%**. Those two numbers answer **two different questions**.

Rules must specify:

- Does missing mean source failure, network outage, or powered-off device?
- Are linear interpolation or carry-forward of the previous value allowed?
- How long can carry-forward last before a dead machine still shows normal CPU on dashboards?
- Should a “missing data” alert be separate rather than interpreted as zero load?
- When computing sum/count/average, do missing samples increment count?

For counters, computing rates requires enough samples and reset handling; a long gap without measurements should not automatically be treated as zero activity. For SLOs or financial reports, record **data coverage/completeness** separately.

## 13. Labels Changing Over Time: Correctness During Rollup

Suppose device D-42 was labeled **region=asia** last week, but moved today to **region=eu**. If metrics embed region as a label, the TSDB sees:

~~~text
temperature{device="D-42",region="asia"} ...
temperature{device="D-42",region="eu"} ...
~~~

Those are **two series**. A report on “average temperature by region over 12 months” must define:

- Is it grouped by **region at measurement time** or the device's current region?
- Must historical metadata changes rewrite old data/rollups?
- Can one device contribute to two regions across different time spans?

Series cardinality growth from changing labels is a natural component of **churn**. However, if the business wants to query history for a stable entity whose attributes fluctuate, store **device_id + timestamp** in an event store and join against an effective-dated attribute history table (*slowly changing dimension* or equivalent mechanism). Not every mutable attribute belongs hardcoded as a label on every metric.

## 14. Label and Retention Policies Related to Privacy

Label values commonly surface in:

- TSDB indexes and metadata.
- Dashboards and query results.
- Query URL parameters, query logs, alert messages, and backups.
- Remote-write targets or secondary metric stores.

Putting **email**, **token**, **sessionId**, or user details into labels is not just a cardinality problem; it creates data exposure risks and makes enforcing deletion policies across every system difficult. Design labels around **observability needs and permitted data scope**, applying appropriate access controls and redaction.

A TSDB's retention does not automatically purge copies in logs, traces, dashboard snapshots, or remote storage. If time-bound deletion is required, inventory the entire data path and each replica's retention contract, then verify end-to-end.

## 15. Observing the Time-Series Storage System Itself

To manage cardinality and retention, monitor the observability/TSDB platform itself, not only the application.

| Metric | Question to answer | Action on anomaly |
| --- | --- | --- |
| **Active series** | Are active series growing rapidly? | Identify which new metric/label caused the spike |
| **Series created/removed rate** | Did churn jump after a deploy? | Check pod UID, URL, tenant/user labels |
| **Distinct label values** | Which label has the largest value set? | Review instrumentation contracts |
| **Samples ingested/s** | Did ingest rise due to more series or faster sampling? | Check scrape intervals and new emitters |
| **Rejected samples** | Are writes rejected due to timestamp bounds, label errors, or quotas? | Inspect configuration and emitting sources |
| **Index/head memory** | Is memory pressure coming from series metadata? | Reduce cardinality/churn or scale the actual bottleneck |
| **Storage growth** | Are retention and compression staying within budget? | Recalculate storage tiers, samples/series, and replicas |
| **Compaction/retention lag** | Is expired data being cleaned up on time? | Investigate background jobs and capacity |
| **Query fan-out/scanned series** | Are dashboards scanning too many series? | Reduce query dimensions, use recording rules or rollups |
| **Rollup freshness/completeness** | Are aggregations keeping up with sources and complete? | Check backlog, late data, retries/backfills |
| **Query p95/p99, errors** | Are dashboard queries completing within SLO? | Tune indexes, time bounds, resolution, or capacity |

When a deploy triggers a spike in TSDB memory, check:

1. Which metric gained the most new series?
2. Which label shows the most distinct values?
3. Did any label accidentally capture a URL/path or request ID?
4. Did **series creation rate** rise while samples/s did not grow proportionally?
5. Did scrape targets, instance counts, retention, or remote-write change?

Do not treat the problem by **continuously adding RAM** when the root cause is a label generating nearly unbounded values.

## 16. Designing Pre-Deployment Experiments

A meaningful test must reproduce **cardinality, sampling rate, churn, and query patterns together**. A benchmark writing one metric with one label set will not expose real-world index costs.

### 16.1. Sample Workload Specification

~~~yaml
scenario: metrics-retention-rollup
series:
  active: 100000
  churnNewPerHour: 20000
scrape:
  intervalSeconds: 15
labels:
  serviceValues: 20
  envValues: 3
  regionValues: 4
  instanceValues: variable
retention:
  rawDays: 7
  rollup1mDays: 30
  rollup1hDays: 365
queries:
  - "error rate by service for last 5 minutes"
  - "p95 latency by route for last 24 hours"
  - "request volume by region for last 30 days"
  - "CPU min/max of an instance for last 2 hours"
measure:
  - "ingested samples per second"
  - "active and historical series"
  - "series creation/churn rate"
  - "index/head memory"
  - "storage growth, compaction lag"
  - "query p95/p99 and scan volume"
  - "rollup freshness and accuracy"
~~~

This is a **scenario template**, not a runnable config for any specific TSDB. Substitute your system's actual data and SLOs. If using Prometheus for this example, distinguish local retention configuration from external systems generating/storing rollups.

### 16.2. Verification Matrix

| Scenario | Variable changed | What to learn |
| --- | --- | --- |
| Baseline | Stable series and sampling | Capacity/latency under expected load |
| Higher label cardinality | Add simulated service/tenant/user values | Impact on head/index and queries |
| High churn | Rotate instance labels frequently | Cost of creating/expiring series |
| Shorter interval | 15s → 5s | Sample volume, ingest CPU, storage, and query impact |
| Longer retention | 7 days → 30 days raw | Disk usage and historical query cost |
| Multi-tier rollup | Raw vs. 1m/1h | Storage savings vs. detail loss |
| Burst and spike | Brief traffic surge | Do alerts/dashboards miss the peak? |
| Counter reset | Restart subset of instances | Are rate/increase calculations still right? |
| Missing samples | Disconnect subset of sources | Do aggregations flag missing data? |
| Late arrival | Events arrive after bucket closes | Does rollup update, drop, or backfill? |
| Failover/recovery | Node failure/prolonged compaction in staging | Correctness, backlog, and recovery time |

In particular, run the same workload across **at least two label designs** (raw URL vs. normalized route, or instance-level vs. service-level) and across different resolutions. Track **cost per meaningful query** rather than comparing disk usage alone.

### 16.3. Verifying Rollup Correctness

Construct a small dataset with known answers:

~~~text
Gauge metric:   10, 20, 40, 50
Counter metric: 100, 120, 5(reset), 15
Missing:        omit samples for one interval
Late sample:    emit a sample belonging to a closed bucket
Duplicate:      emit one event twice with the same eventId
~~~

Then verify:

- Sum, count, min, max, and average are computed accurately.
- Counter resets do not produce spurious negative rates.
- Missing intervals do not turn into 0 unless required by contract.
- Duplicates do not inflate counts when unique counting is required.
- Late samples follow the chosen policy and reflect revision indicators.
- A 1-hour rollup built from sixty 1-minute buckets matches raw-data results for **associative aggregations with sufficient statistics**.

This validates **data semantics**, beyond throughput and latency tests.

## 17. Integrated Example: E-Commerce API Monitoring

A system has 25 services, 3 environments, 4 regions, and hundreds of instances churning throughout the day. Each service exposes:

~~~text
http_requests_total
http_request_duration_seconds_bucket
http_request_duration_seconds_sum
http_request_duration_seconds_count
process_cpu_seconds_total
queue_depth
~~~

### 17.1. Step 1: Define Allowed Labels

Approved labels:

~~~text
env, service, region, route, method, status_class
~~~

Certain instance-level metrics may add **instance**. Do not put **userId, orderId, requestId, traceId** into general metric labels. With classic histograms, the **le** label multiplies series count by the number of buckets, so explicitly include bucket count when forecasting cardinality.

For example, if a classic histogram metric has 10 finite buckets plus the +Inf bucket, each service/env/region/route/method/status combination can create **11 bucket series**, alongside the histogram's sum and count series. Exact layout depends on instrumentation and bucket configuration.

### 17.2. Step 2: Identify Queries to Preserve

**Detecting elevated errors over 5 minutes**:

~~~promql
sum by (service) (
  rate(http_requests_total{env="prod",status_class="5xx"}[5m])
)
/
sum by (service) (
  rate(http_requests_total{env="prod"}[5m])
)
~~~

This expression is a PromQL example; when the denominator is 0 or data is absent, dashboards/alerts must define how to display it rather than defaulting all cases to 0% error.

**p95 latency from a classic histogram**:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{env="prod"}[5m])
  )
)
~~~

For 365-day trends, preserve reusable aggregate components or suitable histograms to recompute quantiles, instead of keeping only one p95 number per hour and summing/averaging it.

### 17.3. Step 3: Purpose-Driven Retention

A proposed design:

- **15-second raw for 7 days** for instance-level incident debugging.
- **1-minute rollup for 30 days** retaining total requests/errors and histogram buckets per service/route.
- **1-hour rollup for 365 days** retaining request/error counts, ratio components, and suitable latency statistics; drop the instance label if long-term reports do not need it.

When a request fails, logs/traces can hold **requestId** for lookup. Metric dashboards keep label cardinality bounded while linking to detailed investigation systems. This divides labor by query pattern: metrics answer “how is the system trending?”, while traces/logs answer “what happened to this specific request?”

### 17.4. Step 4: Monitor Effectiveness and Risks

- Did any metric generate hundreds of thousands of new series after a deploy?
- Is instance churn within system capacity?
- Do 1-minute or 1-hour rollups hide spikes critical to SLOs?
- Does long-term storage need route detail, or only service/region?
- During sample loss and counter resets, do error rate reports behave correctly?
- When remote-write or rollup pipelines lag, do dashboards show data freshness?

Adjust labels, sampling intervals, resolution, and retention based on **questions to answer and measured evidence**, rather than applying a blanket TTL to every metric.

## 18. Common Misconceptions

1. **“A metric is just one number, so it is tiny.”** Series metadata, indexes, labels, and churn costs can far exceed expectations.
2. **“Cutting retention from 90 days to 7 days fixes cardinality errors.”** Not necessarily; active series and current churn can still overload the system.
3. **“10 values per label always gives 100 series for two labels.”** False if only a subset of combinations occurs, or the labels belong to different metrics.
4. **“Scraping every minute instead of 15 seconds reduces label count.”** No: that primarily reduces sample count, not the series set itself.
5. **“Storing hourly averages is enough for every query.”** No: spikes, min/max, error percentages, histograms, and counters require appropriate statistics.
6. **“Averaging the p95 of two regions yields system-wide p95.”** False: percentiles cannot be merged by averaging.
7. **“Counters are cumulative, so just subtract first from last.”** Wrong when counters reset or samples are missing.
8. **“Missing samples mean the value is 0.”** Unsubstantiated; the agent or network may simply have failed.
9. **“Downsampling always reduces cardinality.”** Not if the rollup keeps all labels; it may only reduce sample count.
10. **“Retention immediately deletes data across all copies.”** No: blocks, snapshots, backups, remote stores, and separate cleanup jobs still exist.
11. **“Putting userId in a label helps debug requests.”** It can explode cardinality; logs/traces are usually more appropriate.
12. **“A finalized rollup can never change.”** Depends on late-arrival policy and recomputation capabilities; the contract must state it clearly.

## 19. Practice Exercise

An IoT device monitoring platform has:

- 200,000 devices, each sending three metrics: **temperature**, **humidity**, and **battery_level**.
- A 30-second measurement interval, though 5% of devices can deliver data up to 10 minutes late.
- Current labels: **deviceId, siteId, region, firmwareVersion, userId**.
- Operations needs **per-device data for 48 hours**, **per-site trends for 90 days**, and **per-region reports for 2 years**.
- Some devices lose data during network disconnects; firmware can change across updates.

### Part A — Estimate Cardinality and Sample Volume

Compute the theoretical series count considering only **three metrics × 200,000 devices** where each device has one label combination at any point in time. With 600,000 active series and a 30-second interval, expected daily samples are:

\[
600,000\times\frac{86,400}{30}
=1,728,000,000\text{ samples/day.}
\]

Next, explain why **userId** and **firmwareVersion** can push historical series past 600,000, even though a single device never sends two temperature readings simultaneously. Distinguish label changes over time from creating multiple simultaneous series.

### Part B — Label Design

Select which labels are needed to query by device, by site, and by region. Which labels can move to device metadata instead of being attached to every metric? If firmwareVersion is needed for diagnostics, should it be kept in the 48-hour raw tier and omitted from the 90-day rollup?

### Part C — Retention and Rollups

Propose:

- Raw resolution/retention for single-device debugging.
- Whether 90-day site-level data should store **sum, count, min, max**, or other statistics.
- Which labels should be aggregated away in 2-year region-level data.
- When a site's device count changes, how to compute **site-wide average temperature** from those buckets without falling into the average-of-averages trap.

### Part D — Missing and Late Data

A sensor measures temperature at 10:00:30 but arrives at 10:08. The rollup job finalized minute 10:00 at 10:02. Choose among updating the bucket, waiting longer, dropping the sample, or backfilling. State the display latency operations will accept.

Should a device sending no data for 20 minutes be represented as **missing/offline** or **temperature = 0°C**? What happens to average statistics if 0 is filled in?

### Part E — Experiment and Decide

Design a comparison scenario:

| Option | Raw labels | 90-day rollup | 2-year rollup | What to evaluate |
| --- | --- | --- | --- | --- |
| A | device, site, region, firmware, user | Keep all labels | Keep all labels | Risk of series explosion and churn |
| B | device, site, region | Aggregate by site | Aggregate by region | Resource savings and accuracy |
| C | device and reference metadata | Aggregate by site effective at event time | Aggregate by region | Join/transformation cost and historical metadata handling |

For each option, measure active series, series creation rate, samples/s, index/head memory, projected storage, p99 query latency at 48 hours / 90 days / 2 years, rollup freshness, late-data handling, and statistical error. Only choose after stating **query paths, history retention requirements, and acceptable limits**.

**Key takeaway:** In time-based NoSQL systems, **cardinality determines how many series must be managed**, **sampling interval determines how many samples are generated**, **retention determines how much history is kept**, and **rollups determine what information remains as resolution drops**. These four decisions are tightly coupled yet do not substitute for one another. A sound design preserves the dimensions needed for queries, the statistics required for accurate math, and the detail suited to both short-term debugging and long-term analysis.

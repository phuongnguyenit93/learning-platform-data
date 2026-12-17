# Why Percentiles Must Not Be Arbitrarily Summed or Averaged

> **Chapter:** Data Correctness  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — organizing and querying time-series data for metrics, sensors, and events; distinguishing tags, fields, timestamps, and InfluxDB generations; practicing collection, retention, alerting, and operational optimization.

## 1. Percentiles Answer a Question About Distribution

In monitoring systems, p50, p90, p95, and p99 are commonly used to describe latency, processing time, payload size, or resource consumption. For example, p95 latency = 240 ms means approximately 95% of observations in the dataset do not exceed the 95th percentile threshold (per the percentile calculation convention used); the remaining ~5% lie in the higher tail.

A percentile is a position in the **sorted distribution of observations**. It is not a sum, not an average, and not an independent component that can be summed together like request counts or byte counts.

Given sorted data:

\[
x_{(1)} \le x_{(2)} \le \ldots \le x_{(N)}
\]

The p-th percentile selects a position near \(p \times 100\%\) in the sequence. Determining exact position and interpolating between two values depends on the percentile algorithm/method. Therefore, when comparing p95 across systems, maintain the same definition, units, filters, and observation scope.

**Core rule:** never sum the p95 values of multiple groups to infer overall p95; nor take the average of p95 values across hosts, shards, days, or buckets and call it the p95 of the entire dataset.

## 2. Why Are Percentiles Not Additive?

A statistic is mergeable when we have enough information to reconstruct the result after combining groups. Sums are additive:

\[
\operatorname{SUM}(A \cup B)=\operatorname{SUM}(A)+\operatorname{SUM}(B)
\]

Averages can be combined if both sum and count are retained:

\[
\operatorname{AVG}(A \cup B)=
\frac{\operatorname{SUM}(A)+\operatorname{SUM}(B)}
{|A|+|B|}
\]

However, percentiles share no such property:

\[
P95(A \cup B) \ne
\frac{P95(A)+P95(B)}{2}
\]

and in general:

\[
P95(A \cup B) \ne P95(A)+P95(B)
\]

Reason: a single p95 does not fully describe the distribution. It reveals nothing about sample count, density around p95, tail shape, or the portion of data below and above the threshold. Keeping only p95 discards the information required to re-sort all observations.

### 2.1. Counterexample: Averaging Two Hosts' p95 Yields Large Error

Suppose within the same hour:

| Host | Request Count | Latency Distribution | Host p95 |
| --- | ---: | --- | ---: |
| app01 | 1,000 | All 1,000 requests are 10 ms | 10 ms |
| app02 | 10 | All 10 requests are 100 ms | 100 ms |

Taking the unweighted mean of the two p95 values:

\[
\frac{10+100}{2}=55\text{ ms}
\]

Yet the combined dataset has 1,010 requests: 1,000 requests at 10 ms and only 10 requests at 100 ms. The p95 of the combined set remains in the 10 ms group, since more than 95% of observations have 10 ms latency.

| Calculation | Result |
| --- | ---: |
| p95 app01 | 10 ms |
| p95 app02 | 100 ms |
| Mean of two p95s | 55 ms |
| p95 across all 1,010 requests | 10 ms |

The value 55 ms does not represent the p95 of combined traffic. It is merely the arithmetic mean of two p95 numbers, weighting each host equally despite a 100x difference in request volume.

### 2.2. Weighted Average of p95 Still Does Not Solve It

If request counts are used as weights:

\[
\frac{1000 \times 10 + 10 \times 100}{1010}
\approx 10.89\text{ ms}
\]

The result 10.89 ms is still not the global p95 (10 ms in this example). Weighting only adjusts for differing sample counts between the two hosts; it does not restore the internal distribution shape within each host.

This is a key distinction:

- Group averages can be merged using sum and count.
- Group percentiles cannot be merged using only percentiles and counts.
- To aggregate percentiles, retain the observed data or a properly mergeable distribution representation.

## 3. Why Not Sum p95 of Components in a Single Request?

Suppose a request passes through two services A and B. Each service has a p95 latency of 100 ms. You cannot conclude the end-to-end p95 latency is 200 ms.

The total outcome depends on whether slow requests in A coincide with slow requests in B:

| Scenario | Service A | Service B | End-to-End Latency |
| --- | --- | --- | --- |
| Slow tails overlap | 10% of requests slow at 100 ms in both A and B | Same group of requests | 200 ms for the 10% slow requests |
| Slow tails disjoint | 10% of requests slow in A | Different 10% of requests slow in B | 100 ms for 20% of requests |

In both scenarios, the individual p95s of A and B are both 100 ms. Yet the overall p95 differs because the correlation between the two components differs. Summing p95s to 200 ms holds only in special cases, not as a general rule.

To calculate end-to-end p95, measure end-to-end latency per request (or retain enough data to reconstruct the total distribution). Do not sum individual service percentiles.

## 4. Percentiles by Host, Time, and Shard

In InfluxDB, a query can compute p95 per host or per time bucket. Each returned result is the percentile of the observations belonging to that group:

```sql
SELECT
  host,
  approx_percentile_cont(0.95)
    WITHIN GROUP (ORDER BY latency_ms) AS p95_latency_ms,
  COUNT(*) AS request_count
FROM http_requests
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY host
ORDER BY host;
```

This query returns a separate p95 for each host. `request_count` helps understand sample scale, but does not make p95 additive or averageable.

### 4.1. P95 by Time Bucket

Example partitioning into 5-minute buckets:

```sql
SELECT
  DATE_BIN(
    INTERVAL '5 minutes',
    time,
    '2026-01-01T00:00:00Z'
  ) AS window_start,
  approx_percentile_cont(0.95)
    WITHIN GROUP (ORDER BY latency_ms) AS p95_latency_ms,
  COUNT(*) AS request_count
FROM http_requests
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY window_start
ORDER BY window_start;
```

Each row is the p95 of requests falling in that 5-minute bucket. If you want the p95 for the entire 6 hours, do not take `AVG(p95_latency_ms)` of the 72 buckets. Re-run the percentile over the raw requests across all 6 hours, or merge compatible histograms/sketches before reading the percentile.

### 4.2. Do Not Sum p95 Across Shards

If data is partitioned by host, partition, region, or shard, each shard's p95 is a local statistic. Aggregating shard p95s using SUM/AVG will not produce the system-wide p95. A global query must compute over the combined population:

```sql
SELECT
  approx_percentile_cont(0.95)
    WITHIN GROUP (ORDER BY latency_ms) AS global_p95_latency_ms,
  COUNT(*) AS total_requests
FROM http_requests
WHERE time >= now() - INTERVAL '1 hour';
```

Here, the engine receives all latency values within the filter scope to compute the combined population's percentile. There is no need to compute per-host p95s and stitch those numbers together.

## 5. Histograms: Preserving Distribution Instead of Only p95

A histogram divides the value domain into buckets. Each bucket has boundaries and a count of observations falling into it (or a cumulative count up to that boundary). When groups share **identical bucket boundaries, identical units, and identical semantics**, corresponding counts can be summed to build a combined histogram.

Example of two hosts emitting latency histograms with thresholds 50, 100, 200, 500 ms, and +Inf. After summing cumulative counts:

| Bucket upper bound | app01 cumulative count | app02 cumulative count | Combined cumulative count |
| --- | ---: | ---: | ---: |
| 50 ms | 1,000 | 1,000 | 2,000 |
| 100 ms | 3,000 | 4,000 | 7,000 |
| 200 ms | 4,500 | 5,000 | 9,500 |
| 500 ms | 4,900 | 5,000 | 9,900 |
| +Inf | 5,000 | 5,000 | 10,000 |

Total is 10,000 requests; the p95 position corresponds to 9,500 cumulative requests. P95 lies at the 200 ms bucket boundary (under this histogram reading). Histograms only tell you which interval the percentile falls in; finer estimates require interpolating within the bucket and accepting assumptions about the distribution inside that bucket.

### 5.1. Conditions for Summing Histograms

- Bucket boundaries must match completely, in the same order and same unit.
- You must know whether bucket counts are **cumulative** or **per-bucket non-cumulative**; never sum across mixed formats.
- Groups must measure the same quantity with the same request filtering.
- If the histogram is cumulative, sum counts at each matching boundary.
- If the histogram is non-cumulative, sum per-bucket counts first and then compute cumulative counts.
- Keep the +Inf bucket or total observation count to verify total counts.

If one host uses buckets 50/100/200 ms and another uses 40/80/160 ms, you cannot sum rows directly by index. You must convert to a common bucket scheme using sufficiently granular data or re-collect uniform histograms.

### 5.2. A Histogram Is Not a List of Percentiles

A histogram retains observation counts per value range; it carries more information than standalone p50/p95/p99 scalars. However, a histogram still loses detail inside each bucket. Percentiles derived from a histogram are bucket-based estimates and do not necessarily match percentiles computed from raw observations.

You cannot reconstruct a histogram from p95 alone. Nor can you accurately recover other percentiles from a few saved scalar percentiles.

## 6. Quantile Sketches and t-digest

At large data scales, storing all raw samples to compute percentiles can be costly in storage and processing. An alternative is a mergeable distribution summary structure (mergeable quantile sketch), such as t-digest.

A sketch retains approximate distribution information, enabling multiple compatible sketches to be merged before querying percentiles on the combined distribution. That is mergeable state; a precomputed p95 scalar number is not a sketch.

### 6.1. InfluxDB 3 SQL Uses approx_percentile_cont

InfluxDB 3 Core provides `approx_percentile_cont` to compute approximate percentiles using the t-digest algorithm:

```sql
SELECT
  host,
  approx_percentile_cont(0.95)
    WITHIN GROUP (ORDER BY latency_ms) AS p95_latency_ms
FROM http_requests
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY host;
```

The percentile parameter ranges from 0 to 1; `0.95` means p95. You can specify the number of centroids:

```sql
SELECT
  approx_percentile_cont(0.95, 200)
    WITHIN GROUP (ORDER BY latency_ms) AS p95_latency_ms
FROM http_requests
WHERE time >= now() - INTERVAL '1 hour';
```

According to InfluxDB 3 Core documentation, the default number of centroids is 100. Increasing centroids can improve approximation accuracy at the cost of extra memory. This is a trade-off; measure error and resource usage on real distributions, especially at tail percentiles like p99/p99.9.

### 6.2. Do Not Merge Scalar p95s as If They Were t-digests

The `approx_percentile_cont` query returns a **percentile value**, such as 240 ms. That value does not carry the full t-digest state for merging. If you store only a `p95_latency_ms` column each hour, next month's query cannot take 24 hourly p95 values and average them to get the daily p95.

To aggregate across multiple hours/hosts:

1. Retain raw observations and recompute the percentile over the full reporting span; or
2. Retain histograms with compatible bucket schemes and sum bucket counts; or
3. Collect/store a mergeable sketch in a compatible format and version, then merge sketches before reading the percentile.

Do not assume InfluxDB SQL scalar outputs are automatically storable, mergeable sketches. If a pipeline writes only scalar p95 into a rollup measurement, distribution information has already been lost.

## 7. Weighted Percentiles: Weights Must Describe Observations

InfluxDB 3 Core provides `approx_percentile_cont_with_weight` to compute weighted approximate percentiles. Ordered-set syntax:

```sql
approx_percentile_cont_with_weight(weight, percentile [, centroids])
  WITHIN GROUP (ORDER BY expression)
```

Weights are meaningful when each row represents multiple observations sharing the exact same expression value and weight is the corresponding frequency count. Example:

```sql
SELECT
  approx_percentile_cont_with_weight(
    observation_count,
    0.95
  ) WITHIN GROUP (ORDER BY representative_latency_ms) AS weighted_p95
FROM latency_value_counts;
```

This query is valid only if each row actually represents `observation_count` observations at exactly `representative_latency_ms`. If each row is a bucket mean, a local p95, or an arbitrary representative sample, weighting does not reconstruct the original distribution.

### 7.1. Weighted Percentile Is Not a Weighted Average of Percentiles

Two different calculations:

- `approx_percentile_cont_with_weight(value_count, 0.95) WITHIN GROUP (ORDER BY value)` computes the percentile over values whose frequencies are given by weight.
- `SUM(local_p95 * request_count) / SUM(request_count)` is merely a weighted average of local p95s; it is not the overall p95.

Do not pass a `local_p95` column into a weighted percentile function and treat the output as the percentile of raw requests. Inputs must be latency values representing individual observations or suitable histograms/sketches, not pre-summarized statistics that have already lost distribution info.

## 8. How to Design Accurate Percentile Reporting

Before building dashboards or rollups, clarify the exact question:

1. **Per-host percentile:** compute separately per host to identify nodes with high tail latency.
2. **Service-wide percentile:** compute across all requests belonging to the service in the same time range.
3. **Per-time-bucket percentile:** compute over raw observations within each bucket; do not average bucket p95s to create long-term p95s.
4. **End-to-end percentile:** measure on completed requests, never sum individual component p95s.

### 8.1. Store Enough Information for Reporting Needs

If a dashboard only needs to display per-host p95, storing scalar p95 alongside count, time range, and filter criteria suffices to explain scope. However, if future requirements demand regional or daily p95, hourly per-host p95 alone is insufficient.

A rollup can choose one of these structures:

| Storage Structure | What Can It Do? | Limitations |
| --- | --- | --- |
| Scalar p50/p95/p99 + count | Display precomputed local percentiles | Cannot reconstruct percentiles of larger supersets |
| Raw observations | Recompute percentiles for any remaining group/range | Higher storage and query cost |
| Histogram with shared bucket boundaries + counts | Sum buckets across hosts/time buckets and estimate percentiles | Accuracy bounded by bucket width |
| Mergeable quantile sketch | Merge distribution state and query percentiles | Requires compatible format, version, and config |

Do not name a field `p95_global` for the average of host p95s. If it is a custom metric, name it to reflect the calculation, such as `mean_of_host_p95`, and document its meaning clearly.

### 8.2. Store Metadata for Fair Comparisons

Two percentiles can be meaningfully compared only if they share:

- Quantity and unit, e.g., `latency_ms`, never mixing seconds with milliseconds.
- Percentile definition and algorithm (exact vs. approximate).
- Time interval and bucket boundary rules.
- Traffic filters, request types, status codes, and outlier exclusion rules.
- Population: same set of hosts, regions, endpoints, or tenants.
- Handling of retries, timeouts, canceled requests, and null values.

If this month's p95 is computed from successful requests while last month's included timeouts, the two numbers do not describe the same population.

## 9. Common Interpretation Errors

| Wrong Practice | Why It Is Wrong | Correct Practice |
| --- | --- | --- |
| `AVG(p95_host)` called service-wide p95 | Each p95 is a summary point lacking the host's distribution | Compute percentile on combined raw observations or merge histograms/sketches |
| `SUM(p95_host)` | Percentiles are not additive | Never sum percentiles; measure total metric directly if meaningful |
| Weighted `AVG(p95_host, request_count)` | Counts do not restore the distribution inside each host | Use weighted percentile on properly weighted observed values or distribution data |
| `AVG(p95_5m)` called `p95_1h` | Per-bucket p95 lacks info to build the hourly distribution | Recompute p95 from 1h raw data or merge compatible representations |
| Summing p95 of service A and B for end-to-end p95 | Tail latencies of two services may overlap or be disjoint | Record end-to-end latency per request |
| Merging histograms with different buckets by index | Each index represents a different range | Standardize bucket boundaries before summing |
| Taking percentiles from each bucket's mean | Bucket means eliminate intra-bucket variance | Keep raw values or sufficiently detailed histograms/sketches |
| Treating approximate p95 as exact ground truth | t-digest is an approximation algorithm | Evaluate error, centroids, and stability for the workload |

## 10. Hands-On Example: Comparing Correct and Incorrect p95

### 10.1. Computing Per-Host p95 and All-Request p95

```sql
-- Separate p95 per host
SELECT
  host,
  approx_percentile_cont(0.95)
    WITHIN GROUP (ORDER BY latency_ms) AS host_p95,
  COUNT(*) AS request_count
FROM http_requests
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY host
ORDER BY host;

-- Population-wide p95 in the same time range
SELECT
  approx_percentile_cont(0.95)
    WITHIN GROUP (ORDER BY latency_ms) AS service_p95,
  COUNT(*) AS request_count
FROM http_requests
WHERE time >= now() - INTERVAL '1 hour';
```

The second query does not average the `host_p95` values; it recomputes the percentile across the latency values of all requests.

### 10.2. Computing p95 by Endpoint

```sql
SELECT
  endpoint,
  approx_percentile_cont(0.95)
    WITHIN GROUP (ORDER BY latency_ms) AS p95_latency_ms,
  COUNT(*) AS request_count
FROM http_requests
WHERE time >= now() - INTERVAL '30 minutes'
GROUP BY endpoint
HAVING COUNT(*) >= 100
ORDER BY p95_latency_ms DESC;
```

The minimum sample count condition helps avoid interpreting percentiles over tiny populations. A threshold of 100 is only an example; real thresholds depend on traffic frequency and confidence requirements. At low traffic, p95 can effectively equal one of just a couple of largest observations.

### 10.3. Interpreting Approximate Results

```sql
SELECT
  approx_percentile_cont(0.95, 200)
    WITHIN GROUP (ORDER BY latency_ms) AS p95_latency_ms
FROM http_requests
WHERE time >= now() - INTERVAL '1 hour';
```

A higher centroids parameter can increase t-digest accuracy but also requires more memory. Do not tune centroids just to make a number look steadier on a single run; compare results against a raw sample set or reference method, measure tail percentile error, and check query cost.

## 11. Self-Check Exercises with Answers

**Q1.** Two hosts have p95s of 10 ms and 100 ms respectively. Is the average of the two p95s the service-wide p95?  
**Answer:** No. Service-wide p95 must be computed over the combined request population or from mergeable histograms/sketches. The average of two p95s is merely an operation on two scalars.

**Q2.** Why can averages be merged using count and sum, whereas percentiles cannot?  
**Answer:** A mean is fully determined by sum and count. A percentile depends on order and the shape of the entire distribution; one p95 retains no information about the remaining values.

**Q3.** If only p95 is stored each hour, can you compute the 24-hour p95 by taking AVG of those 24 values?  
**Answer:** No. You need raw observations across the 24 hours or a mergeable distribution representation.

**Q4.** Can weighted percentile use `request_count` as the weight for each `p95_host`?  
**Answer:** No. Request count does not turn a scalar p95 into the host's distribution. Weight must describe the frequency of the input expression value itself.

**Q5.** When can histograms from two hosts be summed?  
**Answer:** When bucket boundaries, units, cumulative/non-cumulative representation, and measurement semantics are compatible.

**Q6.** The p95 latencies of services A and B are both 100 ms. Is the end-to-end p95 guaranteed to be 200 ms?  
**Answer:** No. The combined percentile depends on correlation between A's and B's latencies on the same requests. End-to-end latency must be measured per request.

**Q7.** What algorithm does InfluxDB 3 Core use in `approx_percentile_cont`?  
**Answer:** t-digest; the function returns an approximate percentile scalar, not mergeable sketch state.

**Q8.** How does the centroids parameter affect results?  
**Answer:** More centroids can improve approximation accuracy but require additional memory.

**Q9.** Why can't 5-minute bucket p95s be averaged to produce a one-hour p95?  
**Answer:** Each p95 captures only one position in its bucket's distribution; it lacks the sample counts and distribution shape needed to construct the one-hour population.

**Q10.** If only scalar p50, p95, p99, and count are saved, can an arbitrary p90 of the original dataset be recovered?  
**Answer:** No. A few percentiles and a count are insufficient to describe the whole distribution; raw values or suitable histograms/sketches are required.

## 12. Checklist Before Aggregating Percentiles

- [ ] Clarified the population: host, service, endpoint, region, or whole system.
- [ ] Kept consistent units, time range, filters, and data-exclusion rules.
- [ ] Did not SUM or AVG p50/p95/p99 values to derive an overall percentile.
- [ ] Did not sum component percentiles to derive an end-to-end percentile.
- [ ] Recomputed percentiles over raw observations if data is still available.
- [ ] If using histograms, verified compatible bucket boundaries and semantics before summing.
- [ ] If using sketches, merged compatible sketch state; never merged scalar percentiles.
- [ ] Used weighted percentile only when weight accurately represents multiplicity of the input value.
- [ ] Recorded `request_count` alongside percentiles to understand sample size, without treating count as sufficient to reconstruct the distribution.
- [ ] Distinguished exact vs. approximate percentiles; evaluated tail p95/p99 error on real workloads.
- [ ] Checked centroids and memory/query cost when using t-digest.
- [ ] Clearly named custom metrics like `mean_of_host_p95`; never labeled `global_p95` unless computed over the shared population.

### Official References

1. [InfluxDB 3 Core — SQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/aggregate/): approx_median, approx_percentile_cont, t-digest, centroids, and weighted approximate percentile.
2. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/): list of SQL functions and supported approximate functions.
3. [Apache DataFusion — Aggregate functions](https://datafusion.apache.org/user-guide/sql/aggregate_functions.html): ordered-set aggregates, percentile_cont, approx_percentile_cont, and weighted percentile.
4. [Apache DataFusion — SQL window functions](https://datafusion.apache.org/user-guide/sql/window_functions.html): distinguishing window functions from ordered-set aggregates using WITHIN GROUP.

**Remember:** A percentile is a position in a distribution, not a number that can be summed or averaged. To obtain an overall p95, compute over the original population or merge compatible histograms/sketches. A scalar p95 and sample count are insufficient to reconstruct a distribution; weighted percentiles are valid only when weights reflect the frequency of each observed value.

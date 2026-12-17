# MOVING_AVERAGE, PERCENTILE, and CUMULATIVE_SUM by Support Scope

> **Chapter:** InfluxQL  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Understanding and using three InfluxQL functions to smooth sample series, analyze percentiles, and compute running totals on metrics, sensors, and events. This lesson distinguishes basic syntax, advanced syntax with GROUP BY time(), window semantics, and support levels across InfluxDB OSS 1.x, OSS 2.x, and InfluxDB 3 Core.

## 1. Three Different Analytical Questions

A press monitoring system reports temperature every minute, an API emits per-request latency, and an electric meter emits incremental electricity usage per measurement interval. All three are time-series datasets, yet the analytical questions differ:

- Is temperature fluctuating briefly or genuinely trending upward? Use **MOVING_AVERAGE()** to smooth consecutive samples.
- Within what time do 95% of requests finish, and is the slow tail degrading? Use **PERCENTILE()** to get a quantile such as p95.
- How much total electricity has been consumed from the start of the shift until now? Use **CUMULATIVE_SUM()** on incremental consumption values per interval.

The three functions perform three distinct transformations. Do not substitute one for another:

| Function | InfluxQL group | Output | Appropriate question |
| --- | --- | --- | --- |
| **MOVING_AVERAGE(field, N)** | Transformation | Rolling mean of N consecutive values | How has the recent trend shifted? |
| **PERCENTILE(field, N)** | Selector | Value at the Nth percentile of the sample set | What threshold do N% of samples fall at or below? |
| **CUMULATIVE_SUM(field)** | Transformation | Running cumulative sum across values | What is the total increment since the start of the query range? |

After this lesson, you will be able to write queries with all three functions, select the right grouping mode, explain the effects of time ranges and time buckets, read results per tag group, and verify support differences across InfluxDB generations.

## 2. Before Using the Functions: Which Groups Does InfluxQL Process?

InfluxQL does not compute over arbitrary relational tables. A query typically selects a measurement, field, tag filter, time range, and output groups.

Example sensor line protocol:

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=20.0 1796630400000000000
sensor_readings,device=s-17,site=plant-a temperature_c=22.0 1796630460000000000
sensor_readings,device=s-17,site=plant-a temperature_c=24.0 1796630520000000000
sensor_readings,device=s-17,site=plant-a temperature_c=27.0 1796630580000000000
sensor_readings,device=s-17,site=plant-a temperature_c=25.0 1796630640000000000
sensor_readings,device=s-17,site=plant-a temperature_c=23.0 1796630700000000000
~~~

These timestamps are UTC nanoseconds corresponding to consecutive minutes from 2026-12-07T08:00:00Z to 08:05:00Z. When writing via the HTTP API, specify precision matching the timestamp scale.

Reading the data chronologically:

| UTC time | device | temperature_c |
| --- | --- | ---: |
| 08:00 | s-17 | 20.0 |
| 08:01 | s-17 | 22.0 |
| 08:02 | s-17 | 24.0 |
| 08:03 | s-17 | 27.0 |
| 08:04 | s-17 | 25.0 |
| 08:05 | s-17 | 23.0 |

In the examples below:

- **sensor_readings** is the measurement.
- **temperature_c** is a numeric field.
- **device** and **site** are tags for filtering or grouping.
- **time** is the point timestamp.
- Functions run on field values after InfluxQL resolves the query scope and groups.

**Rule:** filter the right time range and tag groups before interpreting output. The same function can return different results if query scope or grouping changes.

## 3. MOVING_AVERAGE(): Rolling Average of Consecutive Samples

### 3.1. Meaning and Basic Syntax

**MOVING_AVERAGE()** returns the mean of a window of N consecutive field values. As each new value arrives, the window shifts by one sample and recomputes the average.

~~~sql
SELECT MOVING_AVERAGE("temperature_c", 3)
FROM "sensor_readings"
WHERE "device" = 's-17'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:06:00Z'
~~~

With values 20, 22, 24, 27, 25, 23 and N = 3:

| Sample window | Calculation | Moving average |
| --- | --- | ---: |
| 20, 22, 24 | (20 + 22 + 24) / 3 | 22.000 |
| 22, 24, 27 | (22 + 24 + 27) / 3 | 24.333 |
| 24, 27, 25 | (24 + 27 + 25) / 3 | 25.333 |
| 27, 25, 23 | (27 + 25 + 23) / 3 | 25.000 |

Results start at the Nth sample because fewer than N values cannot form the first full window. With N = 3, the first two samples have no complete moving average.

### 3.2. N Is a Sample Count, Not a Time Duration

In the query:

~~~sql
SELECT MOVING_AVERAGE("temperature_c", 5)
FROM "sensor_readings"
WHERE "device" = 's-17'
  AND time >= now() - 1h
~~~

N = 5 means **5 consecutive values**. The function does not interpret 5 as 5 minutes.

If the sensor emits strictly one sample per minute, a 5-value window roughly matches 5 minutes. If the sensor emits irregularly, five samples might span 20 seconds or 12 minutes. Therefore:

- Use sample-count N when collection cadence is steady.
- To smooth time-bucketed results, use advanced syntax with GROUP BY time().
- Check for data gaps before calling an N-sample window "N minutes."

### 3.3. Grouping by Tags

You can compute separately per device:

~~~sql
SELECT MOVING_AVERAGE("temperature_c", 3)
FROM "sensor_readings"
WHERE time >= now() - 1h
GROUP BY "device"
~~~

Each device group has its own sample series. Moving averages for s-17 never mix in values from s-18.

In InfluxQL OSS 1.x/2.x, basic syntax supports grouping by tags but cannot combine directly with GROUP BY time(). To compute moving averages over time buckets, use advanced syntax.

### 3.4. Use Moving Averages to Smooth Trends, Not to Hide Spikes

Moving averages dampen short-term noise and highlight trends. In exchange, they delay response to sudden changes and can hide brief spikes.

In operational dashboards, display alongside each other:
- Raw series to observe true readings and catch spikes.
- Moving average to see the underlying trend.
- Alert thresholds or operational limits on a separate layer.

Never replace raw data with a moving average during incident investigation or safety-critical calculations.

## 4. MOVING_AVERAGE() with GROUP BY time(): Advanced Syntax

### 4.1. Why Must Functions Be Nested?

When using GROUP BY time(), InfluxQL must first compute one representative value per time bucket. MOVING_AVERAGE() then runs over that sequence of bucket results.

General syntax:

~~~sql
SELECT MOVING_AVERAGE(<aggregate_or_selector>(<field_key>), N)
FROM <measurement>
WHERE <time_and_tag_filters>
GROUP BY time(<interval>), <tag_keys>
~~~

Example computing average temperature per minute, then taking a three-minute moving average:

~~~sql
SELECT MOVING_AVERAGE(MEAN("temperature_c"), 3)
FROM "sensor_readings"
WHERE "device" = 's-17'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY time(1m)
~~~

Processing order:

1. Select points inside the time range.
2. Partition data into 1-minute buckets.
3. Compute MEAN(temperature_c) inside each bucket.
4. Take three consecutive bucket results to compute the moving average.
5. Return the rolling mean series over time.

With 1-minute buckets and N = 3, each output window spans three consecutive buckets. If you change the bucket size to 5 minutes, N = 3 spans three 5-minute bucket results, not three raw samples.

### 4.2. Functions Supported for Nesting

According to InfluxQL docs for OSS 1.x/2.x, MOVING_AVERAGE() supports nesting these functions:

- COUNT()
- MEAN()
- MEDIAN()
- MODE()
- SUM()
- FIRST()
- LAST()
- MIN()
- MAX()
- PERCENTILE()

Example moving average of p95 latency over 5-minute buckets:

~~~sql
SELECT MOVING_AVERAGE(PERCENTILE("latency_ms", 95), 3)
FROM "api_requests"
WHERE time >= now() - 6h
GROUP BY time(5m), "service"
~~~

The query performs two computations: p95 for each 5-minute bucket, then a moving average across three consecutive p95 results. This smooths tail latency trends while retaining per-window percentile meaning.

### 4.3. Do Not Mix Basic and Advanced Syntax

The following is not the right form for averaging over time buckets on OSS TSM:

~~~sql
SELECT MOVING_AVERAGE("temperature_c", 3)
FROM "sensor_readings"
WHERE time >= now() - 1h
GROUP BY time(1m)
~~~

When GROUP BY time() is needed, nest an aggregate or selector:

~~~sql
SELECT MOVING_AVERAGE(MEAN("temperature_c"), 3)
FROM "sensor_readings"
WHERE time >= now() - 1h
GROUP BY time(1m)
~~~

InfluxDB 3 Core also requires an aggregate or selector when grouping by time with MOVING_AVERAGE(). Always verify against the docs for your exact product and version.

## 5. PERCENTILE(): Reading Quantiles and Distribution Tails

### 5.1. Meaning

**PERCENTILE(field, N)** returns the value at the Nth percentile of field values within the query scope or within each time group.

- **PERCENTILE(field, 50):** 50th percentile, close to the median.
- **PERCENTILE(field, 90):** p90; roughly 90% of values lie at or below this threshold per percentile definition.
- **PERCENTILE(field, 95):** p95, commonly used to evaluate tail latency.
- **PERCENTILE(field, 99):** p99, sensitive to the slowest fraction of requests.
- **PERCENTILE(field, 100):** maximum value per Core docs.

P95 is neither the average of 95% of samples nor the maximum value. It is a quantile threshold describing the tail of a distribution.

### 5.2. P95 Latency Across the Entire Query Range

~~~sql
SELECT PERCENTILE("latency_ms", 95)
FROM "api_requests"
WHERE "service" = 'checkout'
  AND time >= now() - 1h
~~~

The output is a single p95 value across checkout requests over one hour. Use it to compare tail latency across time periods, services, or regions.

P95 is valuable when mean latency looks normal yet a subset of requests is severely slow. For instance, an 80 ms mean can coexist with a 450 ms p95 if a subset of requests is bottlenecked.

### 5.3. P95 by Time Buckets and Tag Group

~~~sql
SELECT PERCENTILE("latency_ms", 95)
FROM "api_requests"
WHERE time >= now() - 6h
GROUP BY time(5m), "service"
~~~

The output is a p95 series per service across 5-minute buckets. How to read it:

- Time axis represents bucket timestamps.
- Each service has its own result group.
- A spike in p95 indicates the slow tail worsened in that bucket.
- Buckets with few requests yield unstable percentiles; monitor sample counts alongside p95.

### 5.4. Valid N and Version Differences

| Version/docs | Parameter N | Notes |
| --- | --- | --- |
| InfluxDB OSS 1.x | Integer or float from 0 to 100, inclusive | Field must be numeric int64 or float64 |
| InfluxDB OSS 2.x InfluxQL compatibility | From 0 to 100 per 2.x InfluxQL docs | Queried via v1 compatibility API |
| Current InfluxDB 3 Core | Greater than 0 and less than or equal to 100 | Core docs note N = 0 returns null |

Because of the difference at the N = 0 boundary, use **0 < N <= 100** for portable cross-generation queries. In practice, p50, p90, p95, and p99 are far more useful than the 0th percentile.

### 5.5. PERCENTILE Is a Selector, Not a Time-Weighted Statistic

PERCENTILE selects a quantile value from the set of field values. It does not automatically weight by elapsed intervals between samples.

If a sensor sends 100 samples in one minute and then stays silent for 20 minutes, that dense burst dominates the distribution of the time range. When time-balanced analysis is needed, use GROUP BY time() to create explicit windows and inspect sample counts per bucket.

PERCENTILE supports numeric fields. Do not apply it directly to string fields such as status `"running"` or `"offline"`.

## 6. CUMULATIVE_SUM(): Running Cumulative Total

### 6.1. Meaning and Basic Syntax

**CUMULATIVE_SUM(field)** returns the sum of the current value and all preceding values in each group's result series.

~~~sql
SELECT CUMULATIVE_SUM("energy_delta_kwh")
FROM "meter_intervals"
WHERE "meter" = 'm-01'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:05:00Z'
~~~

Suppose the meter emits incremental consumption each minute:

| Timestamp | energy_delta_kwh | cumulative_sum |
| --- | ---: | ---: |
| 08:00 | 0.4 | 0.4 |
| 08:01 | 0.5 | 0.9 |
| 08:02 | 0.3 | 1.2 |
| 08:03 | 0.6 | 1.8 |
| 08:04 | 0.2 | 2.0 |

Cumulative sum answers "what is the total increment since the start of the queried range?". It does not persist a permanent counter into storage.

### 6.2. Cumulative Sum Over Time Buckets

When you need hourly totals accumulated hour by hour:

~~~sql
SELECT CUMULATIVE_SUM(SUM("energy_delta_kwh"))
FROM "meter_intervals"
WHERE "meter" = 'm-01'
  AND time >= now() - 24h
GROUP BY time(1h)
~~~

InfluxQL computes SUM inside each 1-hour bucket, then computes CUMULATIVE_SUM across the sequence of hourly sums. Advanced syntax requires the inner function to be a supported aggregate or selector.

You can group separately per meter:

~~~sql
SELECT CUMULATIVE_SUM(SUM("energy_delta_kwh"))
FROM "meter_intervals"
WHERE time >= now() - 24h
GROUP BY time(1h), "meter"
~~~

Each meter gets an independent running total.

### 6.3. Choose the Right Field to Avoid Double-Counting

Cumulative sum fits **incremental values** such as:
- Electrical energy consumed per interval.
- New requests per minute.
- Additional bytes transferred in a cycle.
- New errors occurring in an interval.

Do not directly sum a field that is already a cumulative counter. For example, if an electric meter emits cumulative readings 100.2, 100.7, 101.0 kWh, cumulative_sum produces 100.2, 200.9, 301.9—not true total consumption. For cumulative counters, compute per-interval deltas or use an appropriate counter query pattern before accumulating.

### 6.4. Cumulative Sum Depends on WHERE's Start Point

If a query starts at 08:00, accumulation starts from values selected at 08:00. If the query starts at 12:00, the running total restarts from 12:00 data.

Consequently:
- For a shift total, set WHERE time from the shift start.
- For a daily total, set WHERE from the start of day in the business timezone.
- For a monthly total, bound from the start of the month.
- For lifetime totals, read from the beginning of history or maintain a managed baseline/counter in the application layer.

Never interpret the first values of CUMULATIVE_SUM as a lifetime total when the query covers only a recent window.

## 7. Combining All Three Functions in One Analytical Workflow

An analytical pipeline can follow this flow:

~~~mermaid
flowchart TD
    A["Raw time-series points"] --> B["WHERE: time range + tag filters"]
    B --> C["GROUP BY tags / time buckets"]
    C --> D["PERCENTILE: distribution analysis"]
    C --> E["MEAN/SUM: per-bucket aggregation"]
    E --> F["MOVING_AVERAGE: trend smoothing"]
    E --> G["CUMULATIVE_SUM: running total"]
    D --> H["Dashboard / report"]
    F --> H
    G --> H
~~~

API example:
1. PERCENTILE(latency_ms, 95) gives p95 per service every 5 minutes.
2. MOVING_AVERAGE(PERCENTILE(latency_ms, 95), 3) smooths the p95 series across three 5-minute buckets.
3. If an incremental `request_count_delta` field exists, CUMULATIVE_SUM(SUM(request_count_delta)) shows total requests since the start of the queried span.

You do not need to cram all three functions into one SELECT statement. Separating queries by goal makes verification easier and avoids misreading chained transformations.

## 8. Syntax, Grouping, and Window Limits

### 8.1. Basic Syntax vs. Advanced Syntax

| Function | Basic syntax | With GROUP BY time() |
| --- | --- | --- |
| MOVING_AVERAGE | MOVING_AVERAGE(field, N) | Nest aggregate/selector, e.g., MOVING_AVERAGE(MEAN(field), N) |
| PERCENTILE | PERCENTILE(field, N) | Computes percentile independently per time bucket |
| CUMULATIVE_SUM | CUMULATIVE_SUM(field) | Nest aggregate/selector, e.g., CUMULATIVE_SUM(SUM(field)) |

For MOVING_AVERAGE and CUMULATIVE_SUM, basic syntax can group by tags but cannot group directly by time in TSM versions. When time grouping is needed, use advanced syntax.

### 8.2. Supported Nested Function List

InfluxQL OSS 1.x/2.x docs list the supported functions inside MOVING_AVERAGE and CUMULATIVE_SUM:

- COUNT()
- MEAN()
- MEDIAN()
- MODE()
- SUM()
- FIRST()
- LAST()
- MIN()
- MAX()
- PERCENTILE()

Do not assume every function can be nested. If a function is absent from your version's documented list, test in a lab or use a subquery/query sequence if supported by the product.

### 8.3. Missing Samples, Empty Buckets, and fill()

When data arrives irregularly:
- Basic MOVING_AVERAGE runs over present values, so N samples can span a variable duration.
- GROUP BY time() creates buckets by time interval.
- Empty buckets may hold no value; applying fill() changes the sequence seen by outer functions.
- fill(0) turns empty buckets into 0, which can drag down moving averages or skew cumulative sums.
- fill(previous) repeats prior values, which may suit some states but is wrong for incremental consumption data.

Use fill() only when data semantics allow it. An empty bucket does not automatically mean zero temperature or zero power usage.

### 8.4. Output Timestamps

With GROUP BY time(), aggregate/selector results typically carry the bucket boundary timestamp. Hence timestamps in result rows are not necessarily raw point timestamps.

When combining outputs in dashboards or downstream queries, verify whether each result represents:
- a raw point value;
- a bucket aggregate;
- or a transformation over an aggregate sequence.

Never treat a bucket timestamp as the exact instant an API request or sensor emitted a reading.

### 8.5. Time Range and Initial Sample Count

Moving average requires N values. If a dashboard displays from 08:00 and the query also starts right at 08:00, initial points may be missing because N-1 preceding values are absent.

You can shift the query start earlier to fetch enough warm-up data, then trim the display range in the dashboard. With 1-minute buckets and N = 5, at least four preceding buckets are needed before the first desired output timestamp.

## 9. Support Scope Across InfluxDB Generations

InfluxQL has a long history in OSS 1.x. OSS 2.x uses Flux as its native query language while retaining InfluxQL via the v1 compatibility API. InfluxDB 3 Core implements InfluxQL on the new storage engine and continues expanding its support matrix.

| Product | How InfluxQL is used | MOVING_AVERAGE | PERCENTILE | CUMULATIVE_SUM |
| --- | --- | --- | --- | --- |
| InfluxDB OSS 1.x | Native InfluxQL | Yes | Yes | Yes |
| InfluxDB OSS 2.x | V1 compatibility query API; requires DBRP mapping to bucket | Yes in InfluxQL compatibility docs | Yes in InfluxQL compatibility docs | Yes in InfluxQL compatibility docs |
| InfluxDB 3 Core | Core InfluxQL query support | Listed as supported | Listed as supported | Listed as supported |

**Important notes:**

- OSS 2.x still uses Flux for native queries; InfluxQL is called through the v1 compatibility endpoint and DBRP mappings.
- InfluxDB 3 Core is re-architecting InfluxQL for the new storage engine. Having these three functions on the supported list does not guarantee every legacy InfluxQL statement, clause, or metaquery is supported.
- Core doc pages evolve with new releases; check the support matrix of your exact installed release before migrating workloads.
- For queries intended to run across multiple generations, prefer numeric fields, basic/advanced syntax confirmed in each version's docs, and test against the same dataset on each engine.

### 9.1. OSS 2.x: DBRP Mapping Is a Prerequisite for InfluxQL

InfluxQL uses the database and retention policy model; OSS 2.x stores data in buckets. A DBRP mapping maps a database/retention policy pair to a bucket so the v1 compatibility endpoint can route queries.

If an InfluxQL query finds no data in OSS 2.x:
1. Check that the bucket has data.
2. Check that the DBRP mapping points to the right bucket.
3. Check the database and retention policy in the FROM clause.
4. Check that the token has query permissions on the bucket.
5. Only then inspect functions and time ranges.

### 9.2. InfluxDB 3 Core: Check the Support Matrix, Not Just Function Names

Core docs currently list MOVING_AVERAGE(), PERCENTILE(), and CUMULATIVE_SUM() among supported functions. However, Core's InfluxQL is not yet 100% identical to every OSS 1.x release; some clauses or metaqueries are still under development.

When migrating queries:
- Confirm each function appears in the support matrix.
- Confirm GROUP BY time() and nested function syntax are supported.
- Test both basic queries and tag-grouped queries.
- Compare edge behavior at N = 0 for PERCENTILE; Core currently returns null for N = 0.
- Do not treat successful parsing as proof of identical business semantics.

## 10. Optimization and Troubleshooting

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| MOVING_AVERAGE returns no rows at start of range | Fewer than N values available | Extend query start earlier by N-1 samples |
| Moving average does not match expected minutes | Irregular sample cadence | Use GROUP BY time() and nested aggregate |
| MOVING_AVERAGE errors with GROUP BY time() | Using basic syntax | Nest MEAN(), SUM(), MAX(), or another supported function |
| PERCENTILE returns unexpected results | Wrong N, non-numeric field, too few samples, or different range | Check field type, N, sample count, and WHERE |
| P95 swings wildly in low-traffic buckets | Sample size too small | Display COUNT() alongside or widen bucket size |
| CUMULATIVE_SUM starts at 0.4 instead of daily total | WHERE starts at a recent timestamp | Widen time range to the start of the target period |
| Cumulative sum grows way too large | Summing a field that is already a cumulative counter | Compute per-interval deltas before accumulating |
| Cumulative sum has unexpected jumps | fill(0), fill(previous), duplicates, or missing data | Check buckets, fill, and metric source |
| Core output differs from OSS 1.x | Engine or support/version differences | Check support matrix and test dataset |
| Query runs slow | Wide time range, missing tag filters, too many groups | Bound time and filter target groups |

### 10.1. Query Optimization

- Always set time bounds narrow enough for the analytical goal.
- Filter required tags before computing functions, e.g., device, site, or service.
- Choose bucket intervals suited to data resolution; overly small buckets inflate group counts, overly large ones hide fluctuations.
- Avoid wildcards (*) when a measurement contains many unrelated numeric fields.
- Pair COUNT() to verify sample size when reading percentiles.
- For moving averages, pick N based on desired smoothing and sample cadence.
- For cumulative sums, define clear reset periods by day, shift, or month.

### 10.2. Verify Using a Baseline Query

When function output looks wrong, run a baseline raw query first:

~~~sql
SELECT "temperature_c"
FROM "sensor_readings"
WHERE "device" = 's-17'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:06:00Z'
~~~

Then apply the function:

~~~sql
SELECT MOVING_AVERAGE("temperature_c", 3)
FROM "sensor_readings"
WHERE "device" = 's-17'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:06:00Z'
~~~

Comparing raw samples with transformed outputs quickly exposes wrong fields, wrong tags, missing samples, or bad time ranges.

## 11. Comprehensive Practice

### 11.1. Smoothing Temperature

Sensor s-17 has samples:

| Minute | Temperature |
| --- | ---: |
| 08:00 | 20.0 |
| 08:01 | 22.0 |
| 08:02 | 24.0 |
| 08:03 | 27.0 |
| 08:04 | 25.0 |
| 08:05 | 23.0 |

Query:

~~~sql
SELECT MOVING_AVERAGE("temperature_c", 3)
FROM "sensor_readings"
WHERE "device" = 's-17'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:06:00Z'
~~~

Expected 3-sample window outputs: 22.0, 24.333, 25.333, and 25.0 at window-end timestamps 08:02, 08:03, 08:04, and 08:05. Use this curve to observe trend while keeping the raw series to spot the 27.0 spike.

### 11.2. Analyzing Tail Latency

~~~sql
SELECT
  PERCENTILE("latency_ms", 95)
FROM "api_requests"
WHERE time >= now() - 6h
GROUP BY time(5m), "service"
~~~

Each service gets a 5-minute p95 series. If p95 climbs while MEAN stays flat, the slow request tail may be degrading. Pair COUNT() to verify whether buckets contain enough requests.

### 11.3. Smoothing P95

~~~sql
SELECT
  MOVING_AVERAGE(PERCENTILE("latency_ms", 95), 3)
FROM "api_requests"
WHERE time >= now() - 6h
GROUP BY time(5m), "service"
~~~

This uses advanced syntax: percentile is computed inside each bucket, then moving average runs across three consecutive p95 buckets. With 5-minute buckets, the smoothing window covers three bucket outputs, spanning roughly 15 minutes when no buckets are missing.

### 11.4. Computing Total Energy During a Shift

~~~sql
SELECT CUMULATIVE_SUM("energy_delta_kwh")
FROM "meter_intervals"
WHERE "meter" = 'm-01'
  AND time >= '2026-12-07T06:00:00Z'
  AND time <  '2026-12-07T14:00:00Z'
~~~

The query starts at 06:00, so cumulative sum reflects total incremental consumption since shift start. Changing the start timestamp to 12:00 resets accumulation from 12:00 data.

### 11.5. Hourly Totals Accumulated

~~~sql
SELECT CUMULATIVE_SUM(SUM("energy_delta_kwh"))
FROM "meter_intervals"
WHERE "meter" = 'm-01'
  AND time >= '2026-12-07T06:00:00Z'
  AND time <  '2026-12-07T14:00:00Z'
GROUP BY time(1h)
~~~

Each output point is the running sum of hourly totals. Use this when dashboards need an hourly cumulative curve rather than raw sensor sample resolution.

## 12. Self-Check Exercises with Answers

**Exercise 1 — N in MOVING_AVERAGE.** Does MOVING_AVERAGE(field, 5) mean the average over five minutes?

**Answer:** Not necessarily. N = 5 means five consecutive field values. It approximates five minutes only if samples arrive regularly once per minute.

**Exercise 2 — Missing Initial Points.** A series has six samples and moving average N = 3. How many complete outputs are produced?

**Answer:** Four outputs, because three samples are required for the first window and the first two samples do not complete a full window.

**Exercise 3 — P95.** Is PERCENTILE(latency_ms, 95) the average latency of 95% of requests?

**Answer:** No. It is the 95th percentile threshold of the latency distribution within the query scope; roughly 95% of values fall at or below that threshold per percentile definition.

**Exercise 4 — PERCENTILE Over Time.** Which clause is needed to get p95 separately every 5 minutes?

**Answer:** GROUP BY time(5m). You can add tag keys like service to get separate p95 series per service.

**Exercise 5 — CUMULATIVE_SUM.** Incremental energy values are 0.4, 0.5, 0.3 kWh. What is the cumulative sum output?

**Answer:** 0.4, 0.9, 1.2 kWh.

**Exercise 6 — Already-Cumulative Counter.** A meter reports cumulative totals 100, 101, 103 kWh. Does running cumulative sum directly on these values yield 103 kWh?

**Answer:** No. Cumulative sum produces 100, 201, 304. You must take deltas between readings first, then accumulate the deltas.

**Exercise 7 — GROUP BY time with Moving Average.** Why is MOVING_AVERAGE(field, 3) GROUP BY time(1m) not valid basic syntax on TSM?

**Answer:** Advanced syntax requires nesting an aggregate/selector, such as MOVING_AVERAGE(MEAN(field), 3), to compute each bucket's value first.

**Exercise 8 — Query Range of Cumulative Sum.** Why can the same field yield different cumulative sum results when changing WHERE time?

**Answer:** Cumulative sum starts from values selected inside the query range. Shifting the start time changes the set of values accumulated.

**Exercise 9 — InfluxDB 3 Core Difference.** Does PERCENTILE(field, 0) behave the same as OSS 1.x?

**Answer:** Do not assume parity. OSS 1.x/2.x docs allow N from 0 to 100; current InfluxDB 3 Core docs state N must be greater than 0 and N = 0 returns null. For portability, use N greater than 0.

## 13. Checklist Before Putting Queries into Dashboards

| Item | Question | Pass criteria |
| --- | --- | --- |
| Field | Is the field an appropriate numeric type? | Function accepts the field cleanly |
| Group | Are device/service/site filtered and grouped properly? | Independent series are never mixed |
| Time range | Does the query span cover enough input samples? | No lost initial windows or wrong cumulative resets |
| Moving average | Is N counting samples or buckets? | Window meaning is clearly explained |
| Percentile | Is sample count per bucket large enough? | P95/P99 are not over-interpreted |
| Cumulative sum | Is the field an increment or an already-cumulative counter? | No double-counting cumulative readings |
| GROUP BY time | Did you use nested aggregate/selector for moving/cumulative? | Query matches version syntax |
| fill | How are empty buckets handled? | No misleading synthetic zeros |
| Version | Checked the InfluxQL support matrix? | Query runs on the target engine |
| Dashboard | Is a raw series available for comparison? | Transformed curves can be explained |

## 14. Official References

1. [InfluxDB OSS 1.x — InfluxQL functions](https://docs.influxdata.com/influxdb/v1/query_language/functions/) — function catalog, syntax, and examples for OSS 1.x.
2. [InfluxDB OSS 1.x — MOVING_AVERAGE()](https://docs.influxdata.com/influxdb/v1/query_language/functions/transformations/#moving_average) — N-value windows and advanced syntax with GROUP BY time().
3. [InfluxDB OSS 1.x — PERCENTILE()](https://docs.influxdata.com/influxdb/v1/query_language/functions/selectors/#percentile) — percentile argument and selector semantics.
4. [InfluxDB OSS 1.x — CUMULATIVE_SUM()](https://docs.influxdata.com/influxdb/v1/query_language/functions/transformations/#cumulative_sum) — running cumulative totals and nested functions.
5. [InfluxDB OSS 2.x — Query with InfluxQL](https://docs.influxdata.com/influxdb/v2/query-data/influxql/) — v1 compatibility endpoint, DBRP mappings, and query limits.
6. [InfluxDB OSS 2.x — MOVING_AVERAGE()](https://docs.influxdata.com/influxdb/v2/query-data/influxql/functions/transformations/#moving_average) — basic/advanced syntax.
7. [InfluxDB OSS 2.x — PERCENTILE()](https://docs.influxdata.com/influxdb/v2/query-data/influxql/functions/selectors/#percentile) — selector and Nth percentile.
8. [InfluxDB OSS 2.x — CUMULATIVE_SUM()](https://docs.influxdata.com/influxdb/v2/query-data/influxql/functions/transformations/#cumulative_sum) — cumulative transformation.
9. [InfluxDB 3 Core — InfluxQL functions](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/) — functions published in Core documentation.
10. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/) — support matrix by feature and function.
11. [InfluxDB 3 Core — MOVING_AVERAGE() and CUMULATIVE_SUM()](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/transformations/) — behavior and syntax on the Core storage engine.
12. [InfluxDB 3 Core — PERCENTILE()](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/selectors/) — N limits, data types, and time grouping.

> **Function selection rule:** MOVING_AVERAGE smooths consecutive values; PERCENTILE describes distribution position; CUMULATIVE_SUM accumulates incremental amounts chronologically. Always identify the group, time range, bucket interval, and InfluxDB version before interpreting results.

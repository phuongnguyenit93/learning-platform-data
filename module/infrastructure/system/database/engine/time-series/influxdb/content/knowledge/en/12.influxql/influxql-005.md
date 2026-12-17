# Aggregations: COUNT, SUM, MEAN, MIN, and MAX

> **Chapter:** InfluxQL. **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. This lesson guides you through using five common functions to count, sum, average, and find minimum and maximum values on time-series data. Examples use CPU metrics, but the same reasoning applies to sensors, request latency, network traffic, and event counts.

A monitoring dashboard may need to answer: how many samples did a host send, what is the total request count, what is the average CPU utilization, and what were the lowest/highest temperatures during a shift? InfluxQL provides `COUNT()`, `SUM()`, `MEAN()`, `MIN()`, and `MAX()` to perform those computations directly in the query.

There is an important distinction: `COUNT`, `SUM`, and `MEAN` are **aggregate functions**; `MIN` and `MAX` are **selector functions**. MIN/MAX select an extreme value and can carry the timestamp of the chosen point. Therefore, you should not treat all five functions as returning results in the exact same way.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain which field values each function operates on and which data it skips.
2. Distinguish field value counts from point counts or series counts.
3. Choose the right function for sample count, total volume, average, minimum, and maximum.
4. Combine functions with `WHERE`, tag `GROUP BY`, and `GROUP BY time()`.
5. Read timestamps in aggregate and selector outputs.
6. Handle empty time windows with `fill()` without producing misleading numbers.
7. Check support scope on InfluxDB 1.x, InfluxDB 2.x using InfluxQL, and InfluxDB 3 Core.

## 2. Five Functions and Two Semantic Groups

### 2.1. Quick Selection Table

| Function | Group | Output | Primary field types |
| --- | --- | --- | --- |
| `COUNT(field)` | Aggregate | Number of non-null field values | Any field type |
| `SUM(field)` | Aggregate | Sum of values | Integer and float |
| `MEAN(field)` | Aggregate | Arithmetic mean | Integer and float |
| `MIN(field)` | Selector | Smallest value, with selected-point timestamp semantics | Integer and float |
| `MAX(field)` | Selector | Largest value, with selected-point timestamp semantics | Integer and float |

An **aggregate** computes one value from a set of values. For example, `SUM` does not pick a single point; it adds values within the filtered scope. For an aggregate query without `GROUP BY time()`, InfluxQL needs a representative timestamp for the aggregated result; that timestamp is not the time of one specific sample.

A **selector** chooses a value from the input data. `MIN` and `MAX` find the point with the smallest/largest field value. When a query does not group by time windows, the resulting timestamp can indicate when the selected point occurred. When using `GROUP BY time()`, InfluxQL returns a representative timestamp for the window according to the version's rules.

### 2.2. COUNT Counts Field Values, Not Points by Default

`COUNT("usage_pct")` counts the number of non-null values of the `usage_pct` field. If one point has both `usage_pct` and `requests` fields, it holds two field observations, yet `COUNT("usage_pct")` counts only one value.

`COUNT(*)` returns a **separate count for each field key** present in the measurement, rather than summing all fields into one total row count. If the measurement has `usage_pct` and `requests`, the output can contain columns `count_usage_pct` and `count_requests`.

Therefore, to count CPU measurements, specify the field representing each measurement, such as `COUNT("usage_pct")`. Do not run `COUNT(*)` and interpret an arbitrary column as the total point count.

### 2.3. SUM and MEAN Do Not Sum or Average Across Fields

`SUM("usage_pct")` sums only the `usage_pct` field. `SUM(*)` produces a separate result for each numeric field. It does not add temperature to humidity or CPU to request counts into a single total.

`MEAN` also operates per field key independently. When comparing averages, make sure values share the same unit and meaning. Average CPU percentage cannot be added to average requests per second to produce a meaningful metric.

### 2.4. MIN and MAX Are Selectors, Not Ordinary Aggregates

`MIN` and `MAX` are categorized as selectors in InfluxQL documentation. Beyond the extreme value, they tie the result to the selected point's timestamp when the query does not group by time. If you need to know "what was the highest temperature and when did it happen?", `MAX` is the natural choice.

If you query multiple selectors with different timestamps at the same time, do not assume a single shared timestamp represents all values. InfluxQL has distinct timestamp rules for selectors and aggregates; Section 7 analyzes this.


## 3. Practice Dataset: CPU Metrics from Two Hosts

Use measurement `cpu` with tag `host` and two fields `usage_pct`, `requests`. Three samples were recorded at three timestamps; host `web01` is missing the `requests` field on the second sample.

~~~text
cpu,host=web01 usage_pct=10.0,requests=5i 1735689600000000000
cpu,host=web01 usage_pct=20.0 1735689900000000000
cpu,host=web01 usage_pct=30.0,requests=7i 1735690200000000000
cpu,host=web02 usage_pct=50.0,requests=4i 1735689600000000000
cpu,host=web02 usage_pct=40.0,requests=6i 1735689900000000000
cpu,host=web02 usage_pct=60.0,requests=8i 1735690200000000000
~~~

The example timestamps are UTC nanoseconds:

| Timestamp | UTC time | Meaning |
| --- | --- | --- |
| `1735689600000000000` | 2025-01-01 00:00:00 | First sample |
| `1735689900000000000` | 2025-01-01 00:05:00 | Second sample |
| `1735690200000000000` | 2025-01-01 00:10:00 | Third sample |

The dataset has 6 points: 3 points per host. However, the field value counts differ:

- `usage_pct` has 6 values.
- `requests` has 5 values because web01 lacks this field on the second sample.
- In total there are 11 field observations, not 6.

Expected calculations across the entire dataset:

| Field | COUNT | SUM | MEAN | MIN | MAX |
| --- | ---: | ---: | ---: | ---: | ---: |
| `usage_pct` | 6 | 210 | 35 | 10 (web01, 00:00) | 60 (web02, 00:10) |
| `requests` | 5 | 30 | 6 | 4 (web02, 00:00) | 8 (web02, 00:10) |

The table above shows the calculated results from the six sample points. The queries below use the same dataset to verify results in InfluxQL.

## 4. COUNT(): Counting Non-Null Field Values

### 4.1. Basic Syntax

~~~sql
SELECT COUNT("field_key")
FROM "measurement"
WHERE <condition>;
~~~

Count CPU samples containing the `usage_pct` field:

~~~sql
SELECT COUNT("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z';
~~~

Expected result:

| time | count |
| --- | ---: |
| 2025-01-01T00:00:00Z | 6 |

Because the query has a lower time bound, the representative timestamp for the aggregate result is `2025-01-01T00:00:00Z`. If an aggregate has no time range, InfluxQL uses epoch 0 as a null-equivalent timestamp (see Section 9). The number 6 is the count of non-null `usage_pct` values, not series count or cardinality.

### 4.2. Counting per Host

~~~sql
SELECT COUNT("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY "host";
~~~

Expected result:

| host | count |
| --- | ---: |
| `web01` | 3 |
| `web02` | 3 |

Count field `requests` per host:

~~~sql
SELECT COUNT("requests")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY "host";
~~~

| host | count |
| --- | ---: |
| `web01` | 2 |
| `web02` | 3 |

This is how you detect a source sending missing fields. If a dashboard only counts points or `usage_pct`, it fails to notice `requests` was missing from some samples.

### 4.3. COUNT(*) and Multiple Field Keys

~~~sql
SELECT COUNT(*)
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z';
~~~

The result contains one count column per field key:

| time | count_requests | count_usage_pct |
| --- | ---: | ---: |
| 2025-01-01T00:00:00Z | 5 | 6 |

Column ordering depends on engine/client rendering; read the output field names. `COUNT(*)` is useful for inspecting completeness across multiple fields, but you should not sum the columns to infer point count because one point can carry multiple field values.

### 4.4. Counting Distinct Values

InfluxQL allows nesting `DISTINCT()` inside `COUNT()`:

~~~sql
SELECT COUNT(DISTINCT("status_code"))
FROM "http_requests"
WHERE time >= now() - 1h;
~~~

The query counts how many distinct status code values appear in the `status_code` field. It differs from `COUNT("status_code")`: one counts non-null observations, the other counts distinct values. Use it only when you need field value cardinality, not as a substitute for request count.

### 4.5. COUNT and Missing Data

- A field absent from a point is not counted as 0.
- String or boolean fields can still be counted with `COUNT`.
- `WHERE` filters points before calculation; tag conditions like `host='web01'` scope by source.
- `COUNT` does not count tag values and is not a measure of series count.

For periodic metrics, comparing `COUNT(field)` against expected sample counts helps detect disconnected agents, stalled sensors, or pipelines dropping data.


## 5. SUM(): Summing Values Within the Query Scope

### 5.1. Syntax and Examples

~~~sql
SELECT SUM("field_key")
FROM "measurement"
WHERE <condition>;
~~~

Total CPU usage values in the dataset:

~~~sql
SELECT SUM("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z';
~~~

Result: `210` (10 + 20 + 30 + 50 + 40 + 60).

Sum of request counters per host:

~~~sql
SELECT SUM("requests")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY "host";
~~~

| host | sum |
| --- | ---: |
| `web01` | 12 |
| `web02` | 18 |

### 5.2. Whether SUM Is Meaningful Depends on Units and Collection Method

`SUM` adds observations; it does not understand business units on its own:

- Summing requests over a time range makes sense if each field value is an incremental request count for one batch/interval.
- If `requests_total` is a **cumulative counter** of a process sampled periodically, summing counter readings double-counts previously accumulated totals. In that case, use counter differences or an appropriate rate calculation rather than direct SUM.
- Summing CPU percentages across samples is not "total CPU utilization" over time; use MEAN or analyze per time window.
- Never sum fields with different units simply because both are numeric.

Cumulative counter example:

| Timestamp | `requests_total` |
| --- | ---: |
| 00:00 | 100 |
| 00:05 | 150 |
| 00:10 | 210 |

`SUM(requests_total) = 460` is not the total requests generated over 10 minutes. The incremental request count is 110 (210 − 100), assuming no counter reset. That is why you must understand field semantics before picking a function.

### 5.3. SUM(*) Does Not Sum All Fields into One Column

~~~sql
SELECT SUM(*)
FROM "cpu"
WHERE time >= now() - 1h;
~~~

InfluxQL creates separate output fields for each numeric field. For example, `sum_usage_pct` and `sum_requests` are two independent additions. Do not use `SUM(*)` to combine metrics with different units.

## 6. MEAN(): Arithmetic Mean of Field Values

### 6.1. Syntax and Calculation

~~~sql
SELECT MEAN("field_key")
FROM "measurement"
WHERE <condition>;
~~~

For `usage_pct`, the mean of the six values is:

~~~text
MEAN = (10 + 20 + 30 + 50 + 40 + 60) / 6 = 35
~~~

Query:

~~~sql
SELECT MEAN("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z';
~~~

Expected result: `35`.

### 6.2. Mean per Host

~~~sql
SELECT MEAN("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY "host";
~~~

| host | mean |
| --- | ---: |
| `web01` | 20 |
| `web02` | 50 |

Each host has three samples in the dataset. If hosts have different sample counts, each mean is still calculated from the actual values present in that group; missing samples are not padded.

### 6.3. Mean Is Not Necessarily a Time-Weighted Average

`MEAN` computes the arithmetic mean of observed points, giving every value equal weight. If a sensor emits irregularly:

| Timestamp | Temperature |
| --- | ---: |
| 00:00 | 20 |
| 00:01 | 30 |
| 00:59 | 90 |

`MEAN` is roughly 46.67, but that is not the duration-weighted average over one hour. Assuming each reading holds until the next measurement, the time-weighted average is about 30.83: the value 30 persisted for 58 minutes, while 20 and 90 persisted for only one minute each. Computing a time-weighted average requires defining an interpolation/hold model and integrating the area under the curve.

For regularly sampled metrics, MEAN is straightforward to interpret. For event-driven data or change-threshold sensors, check sampling cadence and timestamp gaps before calling the output a "time-weighted average."

### 6.4. MEAN Requires Numeric Fields

`MEAN` supports integer and float fields. Do not apply it directly to string fields like `status` or boolean fields like `healthy`. To summarize states, count events/values appropriately or map states to numeric fields with an explicit convention in the write pipeline.

## 7. MIN() and MAX(): Finding Extrema and Understanding Timestamps

### 7.1. Basic Syntax

~~~sql
SELECT MIN("field_key")
FROM "measurement"
WHERE <condition>;

SELECT MAX("field_key")
FROM "measurement"
WHERE <condition>;
~~~

Find the lowest and highest CPU usage:

~~~sql
SELECT MIN("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z';

SELECT MAX("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z';
~~~

The results are `10` and `60`. In InfluxQL, `MIN`/`MAX` are selector functions: when queried individually, the timestamp can be the time of the point holding the extreme value. In this dataset, min 10 occurred on web01 at 00:00; max 60 occurred on web02 at 00:10.

### 7.2. Extrema per Host

~~~sql
SELECT MIN("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY "host";

SELECT MAX("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY "host";
~~~

| host | MIN | Timestamp | MAX | Timestamp |
| --- | ---: | --- | ---: | --- |
| `web01` | 10 | 00:00 | 30 | 00:10 |
| `web02` | 40 | 00:05 | 60 | 00:10 |

Tag `host` splits the input into two groups; MIN/MAX are computed independently per group. When you need tags/fields associated with the extreme value in the output, InfluxQL lets you select related tag keys or field keys alongside the selector according to the syntax supported by your version. Test queries on the actual engine, especially when multiple tags or ties exist.

### 7.3. MIN and MAX Accept Numeric Fields Only

`MIN` and `MAX` in InfluxQL support integer and float fields. They are not string comparison functions for finding host names alphabetically, nor are they a way to pick the smallest/largest tag. To filter or group by tags, use `WHERE` and `GROUP BY`.

### 7.4. When Multiple Points Tie on the Extreme Value

If multiple points share the same minimum/maximum value, do not assume the selector uniquely represents one specific event when business logic requires distinguishing tied records. Check your version's tie-breaking behavior and design additional queries/identifiers. MIN/MAX answer "what is the extreme value?"; do not rely on them as a pagination mechanism or to uniquely pick one event.


## 8. Combining Aggregates with GROUP BY time()

### 8.1. Partitioning Data into Time Windows

`GROUP BY time(interval)` splits data into time windows and applies the function to each window:

~~~sql
SELECT MEAN("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY time(10m), "host";
~~~

With the sample dataset, the first 10-minute window contains points at 00:00 and 00:05; the next window starts at 00:10:

| host | Window start | Values | MEAN |
| --- | --- | --- | ---: |
| `web01` | 00:00 | 10, 20 | 15 |
| `web01` | 00:10 | 30 | 30 |
| `web02` | 00:00 | 50, 40 | 45 |
| `web02` | 00:10 | 60 | 60 |

Likewise, replace MEAN with COUNT, SUM, MIN, or MAX to compute sample counts, sums, and extrema in each window.

### 8.2. Windows Do Not Necessarily Start at WHERE time

`GROUP BY time()` window boundaries are aligned to the engine's preset time boundaries, rather than taking the start timestamp from `WHERE` as the first boundary. Thus, if a query starts at 00:03 with `time(10m)`, the window may still be labeled 00:00 depending on boundary alignment and offset. You can pass an offset in `time(interval, offset)` to shift boundaries when business logic requires shifts or non-standard cycles.

Always include an explicit time range in `WHERE` to bound input data; `GROUP BY time()` governs how filtered points are grouped into windows.

### 8.3. COUNT, SUM, MEAN, MIN, and MAX per Window

Example counting CPU samples per host every 5 minutes:

~~~sql
SELECT COUNT("usage_pct")
FROM "cpu"
WHERE time >= now() - 1h
GROUP BY time(5m), "host";
~~~

Sum of field values in each window:

~~~sql
SELECT SUM("usage_pct")
FROM "cpu"
WHERE time >= now() - 1h
GROUP BY time(5m), "host";
~~~

Average value:

~~~sql
SELECT MEAN("usage_pct")
FROM "cpu"
WHERE time >= now() - 1h
GROUP BY time(5m), "host";
~~~

Extrema:

~~~sql
SELECT MIN("usage_pct"), MAX("usage_pct")
FROM "cpu"
WHERE time >= now() - 1h
GROUP BY time(5m), "host";
~~~

Do not pick a window too small relative to ingest frequency. If each host sends one sample per minute and you group by 1 second, most windows will be empty and dashboards will generate many empty or null rows. Conversely, overly large windows hide short spikes.

## 9. Timestamps and Empty Time Intervals

### 9.1. An Aggregate's Timestamp Is Not a Point's Timestamp

Distinguish three cases:

| Case | Typical result timestamp | Meaning |
| --- | --- | --- |
| Aggregate like COUNT/SUM/MEAN, no time range | Epoch 0 (`1970-01-01T00:00:00Z`) in InfluxQL v1/TSM | Null-equivalent timestamp for an aggregate spanning multiple times |
| Aggregate with time range condition, no time grouping | InfluxQL v1/TSM returns the query's lower time bound | Representative mark for the aggregated span, not a sample's time; verify on target InfluxDB 3 edition/release |
| With `GROUP BY time()` | Start boundary of the window | Time label of the result bucket |
| MIN/MAX selector without time grouping | Timestamp of the selected point in InfluxQL v1/TSM | Time when the extreme occurred |
| MIN/MAX selector with `GROUP BY time()` | Window boundary per selector behavior in InfluxQL | Not always the original timestamp of the extreme point |

Example aggregate with a time range on InfluxDB 1.x:

~~~sql
SELECT SUM("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z';
~~~

Per InfluxQL v1 behavior, the result timestamp is the lower bound `2025-01-01T00:00:00Z`; it does not mean the total 210 was measured at exactly 00:00. When running on InfluxDB 3 Core or other editions, verify the returned timestamp with a test query rather than assuming every legacy timestamp detail is identical.

### 9.2. When Multiple Functions Appear in SELECT

Multiple functions can be placed in the same SELECT separated by commas. However, when combining selectors with different timestamps or mixing aggregates with selectors, do not assume the row's timestamp indicates when each individual value occurred.

For example, in InfluxDB 1.x, querying both `MIN` and `MAX` over the whole measurement can return epoch 0 because the two extremes may come from different timestamps. If you need the exact times of the minimum and maximum, run separate selectors or check how your engine returns timestamps per group.

### 9.3. Using fill for Windows Without Data

When `GROUP BY time()` produces a window with no points, the result may be null or a default value depending on the function/engine. `fill()` lets you change how gaps are represented:

~~~sql
SELECT COUNT("usage_pct")
FROM "cpu"
WHERE time >= now() - 1h
GROUP BY time(5m), "host" fill(0);
~~~

Common options:

| fill option | Meaning | When to consider |
| --- | --- | --- |
| `fill(null)` | Keeps null and the window timestamp | Clearly shows missing data |
| `fill(none)` | Omits empty windows | When you only want intervals with data |
| `fill(0)` or another number | Fills a constant value | Event COUNT when "no records" genuinely means count 0 |
| `fill(previous)` | Uses the previous value | States whose semantics hold until the next update |
| `fill(linear)` | Linear interpolation | Only when domain logic permits estimating between points |

Do not mechanically fill 0 for MEAN, MIN, or MAX. Missing measurements do not mean temperature is 0 or CPU is 0. For a disconnected sensor, fill(0) can mask a source outage by turning a gap into a plausible-looking value.

**Version differences:** InfluxDB 1.x documents that COUNT returns 0 for empty windows by default, whereas many other functions return null; `fill()` can replace that 0. InfluxDB 3 Core documentation describes empty windows returning a row with timestamp and null value, which `fill()` then replaces. During migration, test COUNT/fill on the exact target version rather than assuming identical v1 behavior.

## 10. Writing Readable, Well-Scoped, Resource-Efficient Queries

### 10.1. Filter Before Aggregating

Make the time range as specific as possible and filter on needed tags:

~~~sql
SELECT MEAN("usage_pct")
FROM "cpu"
WHERE "site" = 'hcm'
  AND "host" = 'web01'
  AND time >= now() - 30m
GROUP BY time(1m);
~~~

This ensures the query processes only the needed scope. A dashboard that does not need 30 days of history should not scan an entire month on every refresh.

### 10.2. Alias Your Results

~~~sql
SELECT
  COUNT("usage_pct") AS "sample_count",
  SUM("usage_pct") AS "usage_sum",
  MEAN("usage_pct") AS "usage_mean"
FROM "cpu"
WHERE time >= now() - 1h
GROUP BY "host";
~~~

Aliases help dashboards, API consumers, and readers identify column meanings. When selecting multiple functions on the same field, default output names may be `count`, `sum`, `mean`; use `AS` to provide stable names for applications.

### 10.3. Do Not Mix Analytical Purposes

- Use COUNT to inspect observation volume/data completeness.
- Use SUM for per-interval totals when the field is genuinely an incremental quantity.
- Use MEAN for the average of observations, paying attention to sampling cadence.
- Use MIN/MAX to detect extrema; when extreme timestamps are needed, read timestamps per selector semantics.
- Use WHERE/GROUP BY to explicitly define source and time span.

### 10.4. Do Not Treat a Working v1 Query as Guaranteed on Every InfluxDB

InfluxQL exists in InfluxDB 1.x; InfluxDB 2.x supports InfluxQL via DBRP mappings for buckets; InfluxDB 3 Core provides InfluxQL while re-implementing parts to fit the new storage engine.

In current InfluxDB 3 Core documentation, `COUNT()`, `MEAN()`, and `SUM()` are listed among supported aggregate functions; `MIN()` and `MAX()` are listed among supported selector functions. That confirms the five functions in this lesson are available on Core, but does not guarantee every legacy syntax, metaquery, or behavior matches InfluxDB 1.x. Check the feature support matrix for your specific edition and release before deploying queries to production.


## 11. Lab: Computing CPU Statistics via the HTTP API

This lab assumes an InfluxDB 1.x/2.x InfluxQL-compatible endpoint with database `metrics` and measurement `cpu` containing the dataset from Section 3. On InfluxDB 3 Core, use Core's InfluxQL API/native query against a test database.

### Step 1: Inspect Raw Data

~~~sql
SELECT "usage_pct", "requests"
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
ORDER BY time ASC;
~~~

Verify point counts, tags, and missing fields before aggregating. If your actual source has extra hosts or different timestamps, results will differ from the expected tables.

### Step 2: Run COUNT and Check Completeness

~~~sql
SELECT COUNT("usage_pct"), COUNT("requests")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY "host";
~~~

Expect web01 to have `3` usage values and `2` requests values; web02 has `3` values for both fields.

### Step 3: Run SUM and MEAN

~~~sql
SELECT SUM("usage_pct"), MEAN("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY "host";
~~~

Expect web01 `sum=60, mean=20`; web02 `sum=150, mean=50`.

### Step 4: Run MIN and MAX

~~~sql
SELECT MIN("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY "host";

SELECT MAX("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY "host";
~~~

Expect web01 min 10/max 30; web02 min 40/max 60. Read selector timestamps to see when the extrema occurred when the engine returns original timestamps.

### Step 5: Compare with Time Windows

~~~sql
SELECT MEAN("usage_pct"), COUNT("usage_pct")
FROM "cpu"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z'
GROUP BY time(10m), "host";
~~~

Expect four groups with means: web01 15 and 30; web02 45 and 60. COUNT in each window is 2 and 1 per host, respectively. If time window boundaries in your live environment differ from the example, check engine offsets and preset time boundaries.

## 12. Common Errors and Troubleshooting

| Symptom | Possible cause | How to check/fix |
| --- | --- | --- |
| COUNT is smaller than point count | Field missing on some points; WHERE excluded data | Count specific field, inspect raw data and filter predicates |
| COUNT(*) returns multiple columns | Each field key gets its own count column | Read exact output names; use COUNT(field) if only one field matters |
| SUM is unusually large | Summing cumulative counter instead of delta; time range too wide | Verify counter semantics and bound the time range |
| MEAN is unusually low/high | Irregular sampling, bad values, or mixed units | Compare count, min/max, and sampling cadence |
| MIN/MAX does not return expected timestamp | Mixing aggregate/selector together or GROUP BY time alters timestamp | Run selector separately; verify version and time grouping |
| Empty windows show null | No points in bucket or default fill | Choose fill per business semantics; do not replace null with 0 blindly |
| Query is slow | Overly wide time range, too many tag groups/windows | Narrow WHERE, coarsen window size, filter tags |
| InfluxDB 3 reports unsupported query | Legacy syntax not yet ported or different edition | Check InfluxQL feature support for the exact edition |

## 13. Self-Check Exercises

### Exercise 1 — Counting Missing Values

There are 10 points in measurement `sensor`. Field `temp_c` is present on all 10 points, while `humidity_pct` is present on only 7 points. What are the results of `COUNT("temp_c")` and `COUNT("humidity_pct")`?

**Answer:** 10 and 7. COUNT counts non-null field values of the specified field, not total points in the measurement.

### Exercise 2 — Does COUNT(*) Count Points?

A measurement has 4 points, each containing two fields `temp_c` and `humidity_pct`. Does `COUNT(*)` return a single column equal to 8?

**Answer:** No. COUNT(*) returns separate counts per field key: two columns, each equal to 4. The total field observations is 8, while the point count is 4.

### Exercise 3 — Summing a Counter

A cumulative counter has values 100, 150, 210. `SUM` returns 460. Why is 460 not the number of requests in the interval?

**Answer:** Each value already includes prior totals; summing them double-counts. Assuming no counter reset, requests generated between the first and last sample is 210 − 100 = 110.

### Exercise 4 — MEAN and Irregular Sampling

A sensor records 20°C at 00:00, 30°C at 00:01, and 40°C at 00:59. What does MEAN return? Can you call that the one-hour duration-weighted average?

**Answer:** MEAN sums the three values and divides by three, giving 30°C. This is the arithmetic mean of the observations, not a time-weighted average; irregular sampling makes the two concepts differ.

### Exercise 5 — MIN and MAX per Host

Host A has CPU values 12, 18, 25; host B has 30, 22, 35. What are the MIN/MAX results with `GROUP BY host`?

**Answer:** Host A min 12, max 25; host B min 22, max 35. Each tag group is computed independently.

### Exercise 6 — Fill for Missing Data

A dashboard plots 5-minute MEAN temperature. One window has no samples because the sensor lost connectivity. What is the risk of using `fill(0)`?

**Answer:** The dashboard displays 0°C as if it were a measurement, when in reality no data arrived. Keep null or use a missing/stale state to distinguish a silent sensor from a 0°C reading.

### Exercise 7 — Timestamp of an Aggregate Result

A `SUM("requests")` query over the entire time range returns epoch 0. Does that mean the data was written in 1970?

**Answer:** No. Epoch 0 is a null-equivalent timestamp representing an aggregate without a single point timestamp. Read the time range in WHERE to understand the computed scope.

## 14. Key Takeaways

- `COUNT(field)` counts non-null field values; `COUNT(*)` returns separate counts per field key, not total points.
- `SUM(field)` adds numeric values. Before using it, verify whether the field is a delta or cumulative counter and check units.
- `MEAN(field)` is the arithmetic mean of observations; under irregular sampling, it does not automatically equal a time-weighted average.
- `MIN(field)` and `MAX(field)` are selector functions that pick extreme values and have distinct timestamp semantics.
- `GROUP BY tag` computes per group independently; `GROUP BY time()` partitions data into windows aligned to engine boundaries.
- `fill()` changes how empty windows are represented; never fill 0 for metrics where 0 is not an actual measurement.
- InfluxDB 3 Core currently supports COUNT, SUM, MEAN, MIN, and MAX in InfluxQL; still verify the exact edition/release and compatibility behavior before migrating.

## Official References

1. [InfluxDB 1 OSS — InfluxQL functions: COUNT, SUM, MEAN, MIN, MAX, and output timestamps](https://docs.influxdata.com/influxdb/v1/query_language/functions/)
2. [InfluxDB 3 Core — InfluxQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/aggregates/)
3. [InfluxDB 3 Core — InfluxQL selector functions](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/selectors/)
4. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/)
5. [InfluxDB 3 Core — GROUP BY clause and time windows](https://docs.influxdata.com/influxdb3/core/reference/influxql/group-by/)
6. [InfluxDB 3 Core — Query data with InfluxQL](https://docs.influxdata.com/influxdb3/core/query-data/influxql/)
7. [InfluxDB 1 OSS — Explore data: GROUP BY time intervals and fill()](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/)

*Content regarding InfluxDB 3 Core is based on current feature support and function references. InfluxQL 1.x examples are explicitly noted when describing legacy timestamp/fill behavior. Run verification tests on your exact version/edition before applying to production. This article has not yet undergone STEP 6 NEW subject-matter Content QA.*

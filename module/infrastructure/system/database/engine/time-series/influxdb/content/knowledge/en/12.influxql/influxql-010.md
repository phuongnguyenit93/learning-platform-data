# DIFFERENCE, DERIVATIVE, and NON_NEGATIVE_DERIVATIVE

> **Chapter:** InfluxQL  
> **Scope:** Analyzing the change between consecutive samples and the rate of change over time using three InfluxQL functions: `DIFFERENCE()`, `DERIVATIVE()`, and `NON_NEGATIVE_DERIVATIVE()`. This lesson focuses on semantics, units, series grouping, handling counter resets, and querying over time windows.

## 1. Choosing the Function by Question

Suppose a sensor emits temperature readings:

| Timestamp | temperature_c |
| --- | ---: |
| 10:00:00 | 24.0 |
| 10:00:10 | 24.5 |
| 10:00:20 | 25.2 |
| 10:00:30 | 24.8 |

- **How much did it change since the previous sample?** `DIFFERENCE()`.
- **How fast or slowly is it changing over time?** `DERIVATIVE()`.
- **What is the non-negative growth rate of a counter?** `NON_NEGATIVE_DERIVATIVE()`.

~~~mermaid
flowchart TD
    A["Field values over time"] --> B{"What do you need?"}
    B -->|"Amount of change"| C["DIFFERENCE()"]
    B -->|"Signed rate"| D["DERIVATIVE()"]
    B -->|"Non-negative rate"| E["NON_NEGATIVE_DERIVATIVE()"]
    C --> F["Delta keeps negative, positive, 0"]
    D --> G["Rate keeps negative, positive, 0"]
    E --> H["Drops steps with negative rate"]
~~~

### 1.1. Gauges and Counters

A **gauge** can naturally rise or fall: temperature, humidity, pressure, CPU utilization, memory usage, queue depth, and water level. Negative deltas on a gauge are usually meaningful.

A **counter** is a cumulative accumulator that typically increases over a lifecycle: total requests, total bytes, total packets, or total energy. A counter can return to 0 on process/device restart or wrap around upon reaching its maximum limit.

| Data type | Generally appropriate function | Reason |
| --- | --- | --- |
| Temperature, pressure, CPU usage | DIFFERENCE or DERIVATIVE | Both increases and decreases are meaningful |
| Total requests, total bytes | NON_NEGATIVE_DERIVATIVE | Interested in counter growth rate |
| Total electrical energy kWh | DIFFERENCE or NON_NEGATIVE_DERIVATIVE | Delta is consumption between two readings |
| Water level | DIFFERENCE or DERIVATIVE | Must not drop negative changes |

---

## 2. DIFFERENCE(): Delta Between Two Consecutive Values

`DIFFERENCE()` returns the subtraction between the current value and its immediately preceding value within the same series:

**Delta = later value − earlier value.**

The function does not divide by time, so the output preserves the field's original unit.

### 2.1. Syntax

~~~sql
SELECT DIFFERENCE("field_key")
FROM "measurement"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-01T01:00:00Z';
~~~

You can select all fields with a wildcard or field keys by regular expression:

~~~sql
SELECT DIFFERENCE(*) FROM "sensor_reading" WHERE time >= now() - 1h;
SELECT DIFFERENCE(/_total$/) FROM "http_metrics" WHERE time >= now() - 1h;
~~~

`DIFFERENCE()` supports signed integer and float fields per InfluxDB 1.x/2.x documentation. Do not apply it directly to tags, booleans, or string fields.

### 2.2. Example: Temperature Difference

| Timestamp | temperature_c |
| --- | ---: |
| 10:00:00 | 24.0 |
| 10:00:10 | 24.5 |
| 10:00:20 | 25.2 |
| 10:00:30 | 24.8 |

The deltas are +0.5 °C, +0.7 °C, and −0.4 °C, respectively.

~~~sql
SELECT DIFFERENCE("temperature_c")
FROM "sensor_reading"
WHERE "device_id" = 's01'
  AND time >= '2026-12-01T10:00:00Z'
  AND time <  '2026-12-01T10:01:00Z';
~~~

| Timestamp of later sample | difference |
| --- | ---: |
| 10:00:10 | +0.5 |
| 10:00:20 | +0.7 |
| 10:00:30 | −0.4 |

The result timestamp is attached to the later sample in the compared pair. Given N consecutive values, there are typically N−1 results because the first sample has no preceding sample inside the result set.

### 2.3. Example: Energy Consumed Between Two Readings

| Timestamp | energy_total_kwh |
| --- | ---: |
| 08:00:00 | 120.0 |
| 08:15:00 | 121.4 |
| 08:30:00 | 123.1 |
| 08:45:00 | 124.0 |

~~~sql
SELECT DIFFERENCE("energy_total_kwh")
FROM "power_meter"
WHERE "meter_id" = 'm01'
  AND time >= '2026-12-01T08:00:00Z'
  AND time <  '2026-12-01T09:00:00Z';
~~~

The results are 1.4, 1.7, and 0.9 kWh. This is the incremental energy consumed between readings, not power. To convert to consumption rate, use `DERIVATIVE()`.

### 2.4. Counter Resets Produce Negative Deltas

| Timestamp | requests_total |
| --- | ---: |
| 12:00:00 | 1,000 |
| 12:02:00 | 1,120 |
| 12:05:00 | 1,270 |
| 12:07:00 | 20 |
| 12:08:00 | 80 |

`DIFFERENCE()` returns +120, +150, −1,250, and +60. The negative delta at 12:07 could stem from a process restart, or from a genuine decrease if the metric were a gauge. You must know the metric type and source lifecycle before concluding.

---

## 3. DERIVATIVE(): Rate of Change Over Time

`DERIVATIVE()` takes the delta between two consecutive samples and normalizes it by the elapsed time interval. The result has units **field unit / time unit**.

**Rate = value delta / actual elapsed time between samples × unit.**

In the basic syntax, omitting unit defaults to 1 second.

### 3.1. Syntax and unit

~~~sql
SELECT DERIVATIVE("field_key")
FROM "measurement";
~~~

~~~sql
SELECT DERIVATIVE("field_key", 1m)
FROM "measurement";
~~~

`unit` is a duration literal such as 1s, 1m, 5m, or 1h. Unit is the rate normalization scale, not a requirement that data be sampled on that exact cadence.

If two samples are 10 seconds apart and the field increases by 0.5 °C:

- DERIVATIVE(field, 1s) = 0.05 °C/second.
- DERIVATIVE(field, 1m) = 3.0 °C/minute.

### 3.2. Example: Temperature Rate of Increase

From the data in Section 2.2:

- 0.5 °C in 10 seconds = 3.0 °C/minute.
- 0.7 °C in 10 seconds = 4.2 °C/minute.
- −0.4 °C in 10 seconds = −2.4 °C/minute.

~~~sql
SELECT DERIVATIVE("temperature_c", 1m)
FROM "sensor_reading"
WHERE "device_id" = 's01'
  AND time >= '2026-12-01T10:00:00Z'
  AND time <  '2026-12-01T10:01:00Z';
~~~

| Timestamp | derivative |
| --- | ---: |
| 10:00:10 | +3.0 °C/min |
| 10:00:20 | +4.2 °C/min |
| 10:00:30 | −2.4 °C/min |

### 3.3. Spacing Between Samples Can Vary

Suppose a counter increases by 100 requests:

- 1,000 at 10:00:00.
- 1,100 at 10:00:10: rate is 10 requests/second.
- 1,200 at 10:01:00: rate is roughly 1.667 requests/second.

The delta is identical, yet the rates differ because actual elapsed time differs. `DERIVATIVE()` relies on the actual timestamps between consecutive points; do not divide deltas by an assumed nominal interval when samples may be dropped or delayed.

### 3.4. Example: Request Throughput per Host

~~~sql
SELECT DERIVATIVE("requests_total", 1s)
FROM "http_metrics"
WHERE "service" = 'checkout'
  AND time >= now() - 30m
GROUP BY "host";
~~~

Each host is computed as its own series. Results are in requests/second. To express per minute, change unit to 1m.

### 3.5. Comparing DIFFERENCE and DERIVATIVE

| Property | DIFFERENCE() | DERIVATIVE() |
| --- | --- | --- |
| Formula | Later value − earlier value | Delta divided by elapsed time, scaled by unit |
| unit parameter | None | Yes, optional |
| Result unit | Same as field unit | Field unit / time unit |
| Negative values | Preserved | Preserved |
| Used for | Amount of change between two samples | Rate of increase/decrease |

Energy rises by 0.5 kWh in 10 seconds: DIFFERENCE is 0.5 kWh; DERIVATIVE(..., 1m) is 3 kWh/minute. Do not call the 0.5 kWh delta power without accounting for elapsed time.

---

## 4. NON_NEGATIVE_DERIVATIVE(): Keeping Only Non-Negative Rates

`NON_NEGATIVE_DERIVATIVE()` computes rates like `DERIVATIVE()` but returns only non-negative rates (positive or 0). Steps with negative rates are omitted or represented as null depending on version/output format.

### 4.1. Syntax

~~~sql
SELECT NON_NEGATIVE_DERIVATIVE("field_key")
FROM "measurement";
~~~

~~~sql
SELECT NON_NEGATIVE_DERIVATIVE("field_key", 1s)
FROM "measurement";
~~~

In basic syntax, the default unit is 1s. It supports numeric fields; do not use on string or boolean fields.

### 4.2. Example: Non-Negative Counter Rate

| Timestamp | requests_total |
| --- | ---: |
| 12:00:00 | 1,000 |
| 12:02:00 | 1,120 |
| 12:05:00 | 1,270 |
| 12:07:00 | 20 |
| 12:08:00 | 80 |

Per-second rates between samples are +1.000, +0.833, −10.417, and +1.000 requests/s. The non-negative function drops the negative step at 12:07.

~~~sql
SELECT NON_NEGATIVE_DERIVATIVE("requests_total", 1s)
FROM "http_metrics"
WHERE "service" = 'checkout'
  AND time >= '2026-12-01T12:00:00Z'
  AND time <  '2026-12-01T13:00:00Z'
GROUP BY "host";
~~~

This function fits when the field is genuinely a monotonically non-decreasing counter within a lifecycle. It drops negative rates, yet **does not automatically recover requests lost during the reset interval**.

### 4.3. Do Not Use on Gauges That Can Decrease

| Timestamp | temperature_c |
| --- | ---: |
| 10:00:00 | 26.0 |
| 10:05:00 | 27.2 |
| 10:10:00 | 26.4 |

DERIVATIVE(..., 1m) yields +0.24 and −0.16 °C/minute. NON_NEGATIVE_DERIVATIVE drops the −0.16 step. If a dashboard uses that output to depict temperature trends, the chart hides cooling periods.

Only use the non-negative variant when a negative sign represents an invalid transition under the metric model, not a valid physical decrease.

### 4.4. Reset and Rollover Are Not the Same

- **Reset:** process restarts and the counter returns to 0.
- **Rollover:** a finite counter reaches its maximum value and wraps around to 0.

`NON_NEGATIVE_DERIVATIVE()` merely drops negative steps; it does not know whether a drop was a reset or a rollover, and does not add pre-rollover counts to post-rollover counts.

Example unsigned 32-bit counter:

- Maximum value: 4,294,967,295.
- Value before rollover: 4,294,967,290.
- Value after rollover: 12.
- If the modulus is known to be 2^32, the true delta across rollover is (4,294,967,295 − 4,294,967,290) + 1 + 12 = **18**.

`NON_NEGATIVE_DERIVATIVE()` does not compute 18; it simply drops the step with the negative delta. To compute accurate increments across rollovers, handle it in the source/processor or emit a corrected field with explicit modulus rules.

If a reset occurs between two samples, the before/after points alone do not reveal when the reset happened or how many events were missed. Record restart events, process start time, boot ID, or reset markers.

---

## 5. Keeping Each Series Independent via Tags

These functions compare values **within each individual series**. A series is defined by measurement and tag set. You should never compute differences between two distinct devices.

| Timestamp | device_id | temperature_c |
| --- | --- | ---: |
| 10:00:00 | s01 | 24.0 |
| 10:00:00 | s02 | 30.0 |
| 10:00:10 | s01 | 24.5 |
| 10:00:10 | s02 | 29.5 |

~~~sql
SELECT DIFFERENCE("temperature_c")
FROM "sensor_reading"
WHERE time >= now() - 1h
GROUP BY "device_id";
~~~

Results are computed separately: s01 is +0.5; s02 is −0.5.

You can filter by site and group by host/interface:

~~~sql
SELECT NON_NEGATIVE_DERIVATIVE("bytes_sent_total", 1s)
FROM "network_metrics"
WHERE "site" = 'hcm'
  AND time >= now() - 15m
GROUP BY "host", "interface";
~~~

Each host/interface combination forms one output group. Choose tag grouping based on the operational question; adding unnecessary tags inflates group counts and output size.

---

## 6. Combining GROUP BY time(): Computing Over Aggregated Windows

Basic syntax for these three functions can group by tags, but cannot be applied directly with `GROUP BY time()`. To compute changes between time windows, use advanced syntax: nest an aggregate or selector inside the transformation function.

Processing order:

1. Partition data into windows with `GROUP BY time()`.
2. Compute the aggregate/selector inside each window.
3. Compute the difference or derivative between consecutive window results.

~~~mermaid
flowchart LR
    A["Raw points"] --> B["GROUP BY time(5m)"]
    B --> C["MEAN / SUM / LAST"]
    C --> D["DIFFERENCE / DERIVATIVE / NON_NEGATIVE_DERIVATIVE"]
    D --> E["Delta or rate between windows"]
~~~

### 6.1. DIFFERENCE of Windowed Means

~~~sql
SELECT DIFFERENCE(MEAN("temperature_c"))
FROM "sensor_reading"
WHERE time >= now() - 6h
GROUP BY time(5m), "device_id";
~~~

The query computes each device's average temperature per 5-minute window, then subtracts the prior window's mean from the subsequent window's mean. Output units remain °C, not °C/minute.

| Window | mean temperature_c |
| --- | ---: |
| 10:00–10:05 | 24.0 |
| 10:05–10:10 | 24.8 |
| 10:10–10:15 | 25.1 |

The difference results are +0.8 and +0.3 °C.

### 6.2. DERIVATIVE of Windowed Means

~~~sql
SELECT DERIVATIVE(MEAN("temperature_c"), 1m)
FROM "sensor_reading"
WHERE time >= now() - 6h
GROUP BY time(5m), "device_id";
~~~

If the mean rises by 0.8 °C between two 5-minute windows, the rate is 0.8 × 1/5 = **0.16 °C/minute**.

If you omit unit in advanced syntax, the default unit is the `GROUP BY time()` interval. With time(5m), the output defaults to per-5-minute normalization, differing from basic syntax which defaults to 1 second. Explicitly specify unit in dashboard/alert queries to prevent confusion.

### 6.3. NON_NEGATIVE_DERIVATIVE of an Aggregated Counter

~~~sql
SELECT NON_NEGATIVE_DERIVATIVE(LAST("requests_total"), 1m)
FROM "http_metrics"
WHERE time >= now() - 6h
GROUP BY time(1m), "service", "host";
~~~

Each window picks the last counter value, then computes non-negative rates across windows. If a counter resets during a window or a window has no data, outputs may be missing or dropped. Do not interpret an empty series as the system having zero requests.

### 6.4. Supported Nested Functions

InfluxDB 1.x documentation lists the aggregate/selector functions supported in advanced syntax:

- Aggregates: `COUNT()`, `MEAN()`, `MEDIAN()`, `MODE()`, `SUM()`.
- Selectors: `FIRST()`, `LAST()`, `MIN()`, `MAX()`, `PERCENTILE()`.

~~~sql
SELECT DIFFERENCE(MAX("queue_depth"))
FROM "queue_metrics"
WHERE time >= now() - 1h
GROUP BY time(5m), "queue";
~~~

~~~sql
SELECT DERIVATIVE(SUM("bytes_sent"), 1m)
FROM "network_metrics"
WHERE time >= now() - 1h
GROUP BY time(5m), "host";
~~~

Do not pass a bare field expression into a transformation function and then add GROUP BY time() as if using basic syntax. With time grouping, nest an aggregate/selector inside using advanced syntax.

---

## 7. Data Gaps, fill, and the First Window

### 7.1. The First Result Typically Has No Delta

Because the function needs two consecutive values, the very first sample in the queried dataset has no preceding value to compare against. If a query starts at 10:00:00, the first sample is at 10:00:00 and the first output attaches to the next sample at 10:00:10.

If a dashboard needs a rate right at the 10:00:00 boundary, fetch an extra sample prior to that boundary so the function has a complete pair. Then trim the displayed range in the appropriate query/client layer.

### 7.2. Dropped Samples Alter Rates

| Timestamp | temperature_c |
| --- | ---: |
| 10:00:00 | 24.0 |
| 10:00:10 | 24.2 |
| 10:00:40 | 25.0 |

DIFFERENCE at the final sample is +0.8 °C. DERIVATIVE(..., 1m) is 0.8 × 60 / 30 = **1.6 °C/minute**. Mistaking the gap for 10 seconds would yield 4.8 °C/minute, wrong by a factor of three. Always rely on actual timestamps.

### 7.3. Do Not Arbitrarily Use fill(0) to Mask Gaps

With time-grouped queries, buckets without data may return null or no points depending on function/response. You can specify `fill(null)`:

~~~sql
SELECT DERIVATIVE(MEAN("temperature_c"), 1m)
FROM "sensor_reading"
WHERE time >= now() - 6h
GROUP BY time(5m), "device_id" fill(null);
~~~

- `fill(0)` injects fake zeros; subsequent derivatives may produce artificial spikes or negative drops.
- `fill(previous)` repeats stale values; derivatives may become 0 even when the sensor stopped sending data.
- `fill(linear)` inserts interpolated values; resulting rates are no longer pure calculations on observed data.

Use fill only when domain semantics permit. In monitoring, preserving null is usually better than concealing missing telemetry.

---

## 8. Units, Timestamps, and Precision

### 8.1. Output Units

| Input field | DIFFERENCE | DERIVATIVE(..., 1s) | DERIVATIVE(..., 1m) |
| --- | --- | --- | --- |
| temperature_c | °C | °C/sec | °C/min |
| energy_total_kwh | kWh | kWh/sec | kWh/min |
| requests_total | requests | requests/sec | requests/min |
| bytes_total | bytes | bytes/sec | bytes/min |
| queue_depth | jobs | jobs/sec | jobs/min |

To display MB/s, bytes/s must be divided by 1,000,000 (decimal MB) or 1,048,576 (MiB). These functions do not perform physical unit conversions automatically.

### 8.2. Result Timestamps Belong to the Later Sample

A difference/derivative output represents the change from the earlier sample's time to the later sample's time, and is typically stamped with the later point's timestamp. A rate point at 10:00:10 describes the 10:00:00–10:00:10 interval, not an instantaneous measurement at 10:00:10.

### 8.3. Write Precision and Query Time Must Match

If a writer uses the wrong precision, timestamps may land in 1970 or the distant future; derivatives then become meaningless. When results look wrong, verify timezones, write-endpoint precision, point order, sample spacing, and time range.

---

## 9. Common Query Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| No output at the first point | No preceding sample to form a pair | Include an earlier sample in the time range |
| DIFFERENCE returns negative numbers | Value decreased between samples | Keep if field is a gauge; check for reset if counter |
| DERIVATIVE shows huge spikes | Abnormally wide/narrow timestamps, outliers, or resets | Inspect raw points and actual time deltas |
| NON_NEGATIVE_DERIVATIVE drops some intervals | Negative-change step removed/nullified | Check for reset, rollover, or valid decrease |
| Rate has wrong units | Default 1s unit or wrong unit parameter passed | Explicitly specify 1s, 1m, 1h |
| Error when adding GROUP BY time() | Used basic syntax with transformation | Nest an aggregate/selector such as MEAN(), SUM(), LAST() |
| Rates mix across devices | Missing tag grouping per device | GROUP BY identifying tag |
| Rate equals 0 in empty windows | Used fill(previous) or fill(0) | Inspect missing buckets and choose fill(null) |
| Unsupported field error | Field is string/boolean or unsupported type | Use a numeric field with consistent type |
| Query differs across v1, v2, and 3 | Different compatibility API or feature coverage | Confirm product/version and feature support |

### 9.1. Do Not Confuse InfluxQL with Flux

InfluxDB 2.x can run InfluxQL via the v1 compatibility API and DBRP mappings; the default v2 API query language remains Flux. Identical function names across the two languages do not imply identical syntax or semantics.

Flux has a `difference()` function with its own parameters such as `nonNegative` and `initialZero`. Do not copy Flux syntax into InfluxQL queries.

### 9.2. Check Support by Product and Version

- **InfluxDB 1.x OSS/Enterprise:** InfluxQL docs cover both basic and advanced syntax of all three functions.
- **InfluxDB 2.x OSS/Cloud TSM:** InfluxQL runs through the v1-compatible query API and DBRP mappings, not the Flux `/api/v2/query` endpoint.
- **InfluxDB 3 Core:** has dedicated docs for transformation functions; InfluxQL is being re-architected for the new storage engine, so check feature support for your exact release.
- **InfluxDB 3 Enterprise/Clustered/Cloud:** verify product-specific docs rather than assuming every Core InfluxQL capability applies identically across all editions.

Current InfluxDB 3 Core documentation lists these three functions while noting some InfluxQL features are still under development. Check the feature support page before putting queries into production.

---

## 10. Comprehensive Practice

Assume a database has measurements `sensor_reading` and `http_metrics`.

~~~text
sensor_reading,device_id=s01,site=hcm temperature_c=24.0 1796119200000000000
sensor_reading,device_id=s01,site=hcm temperature_c=24.5 1796119210000000000
sensor_reading,device_id=s01,site=hcm temperature_c=25.2 1796119220000000000
sensor_reading,device_id=s01,site=hcm temperature_c=24.8 1796119230000000000

http_metrics,host=edge-01,service=checkout requests_total=1000i 1796126400000000000
http_metrics,host=edge-01,service=checkout requests_total=1120i 1796126520000000000
http_metrics,host=edge-01,service=checkout requests_total=1270i 1796126700000000000
http_metrics,host=edge-01,service=checkout requests_total=20i 1796126820000000000
http_metrics,host=edge-01,service=checkout requests_total=80i 1796126880000000000
~~~

### 10.1. How Much Did Temperature Change?

~~~sql
SELECT DIFFERENCE("temperature_c")
FROM "sensor_reading"
WHERE "device_id" = 's01'
  AND time >= '2026-12-01T10:00:00Z'
  AND time <  '2026-12-01T10:01:00Z';
~~~

Expected results: +0.5, +0.7, −0.4 °C.

### 10.2. How Fast Did Temperature Change per Minute?

~~~sql
SELECT DERIVATIVE("temperature_c", 1m)
FROM "sensor_reading"
WHERE "device_id" = 's01'
  AND time >= '2026-12-01T10:00:00Z'
  AND time <  '2026-12-01T10:01:00Z';
~~~

Expected results: +3.0, +4.2, −2.4 °C/minute.

### 10.3. Non-Negative Request Rate per Host

~~~sql
SELECT NON_NEGATIVE_DERIVATIVE("requests_total", 1s)
FROM "http_metrics"
WHERE time >= '2026-12-01T12:00:00Z'
  AND time <  '2026-12-01T13:00:00Z'
GROUP BY "host", "service";
~~~

For the sample counter sequence:

- 1000 → 1120 in 120 seconds: 1 request/s.
- 1120 → 1270 in 180 seconds: ~0.833 requests/s.
- 1270 → 20: negative step from assumed reset, dropped/null.
- 20 → 80 in 60 seconds: 1 request/s.

To confirm an actual reset, correlate with restart events or process start time. The query merely filters negative rates; it does not prove root cause.

### 10.4. Average Rate Between 5-Minute Windows

~~~sql
SELECT DERIVATIVE(MEAN("temperature_c"), 1m)
FROM "sensor_reading"
WHERE time >= now() - 2h
GROUP BY time(5m), "device_id";
~~~

Output describes the rate of change between consecutive window means in °C/minute, not a direct derivative between individual raw points.

---

## 11. Function Selection Workflow and Checklist

1. **Identify metric type:** gauge or counter; can resets/rollovers occur?
2. **Identify the question:** need delta, signed rate, or non-negative rate?
3. **Check timestamps:** does data have consecutive samples and sensible spacing?
4. **Pick unit:** explicitly declare the output rate unit.
5. **Preserve tag grouping:** compute each device, host, interface, or service separately when series are independent.
6. **If grouping by time:** nest an aggregate/selector inside the transformation.
7. **Check missing/resets:** never convert null to zero carelessly.
8. **Check product:** confirm version, compatibility API, and function support.
9. **Verify against raw points:** hand-calculate a few pairs to validate.
10. **Set alert thresholds:** match the exact delta/rate units.

- [ ] Input field is numeric with a consistent type.
- [ ] DIFFERENCE is used when delta is needed without time division.
- [ ] DERIVATIVE is used when rate over time is needed.
- [ ] NON_NEGATIVE_DERIVATIVE is used only when negative rates should be dropped.
- [ ] Unit is explicitly declared, especially with GROUP BY time().
- [ ] Query covers a preceding sample within the read time span.
- [ ] Tag grouping keeps series independent.
- [ ] fill(0) is not used to mask missing data.
- [ ] Counter resets and rollovers are handled per source semantics.
- [ ] Results verified against raw data on the exact target InfluxDB version.

**Key takeaway:** `DIFFERENCE()` answers "how much did it change"; `DERIVATIVE()` answers "how fast did it change"; `NON_NEGATIVE_DERIVATIVE()` answers "what is the non-negative growth rate." The third function does not automatically fix counter resets or rollovers. Choose functions based on metric meaning, actual elapsed time, and collection mechanics.

## Official References

1. [InfluxDB 1.x — DIFFERENCE()](https://docs.influxdata.com/influxdb/v1/query_language/functions/#difference) — subtraction between consecutive field values and advanced syntax.
2. [InfluxDB 1.x — DERIVATIVE()](https://docs.influxdata.com/influxdb/v1/query_language/functions/#derivative) — rate of change, default unit, and nested aggregates.
3. [InfluxDB 1.x — NON_NEGATIVE_DERIVATIVE()](https://docs.influxdata.com/influxdb/v1/query_language/functions/#non_negative_derivative) — filtering negative rates and basic/advanced syntax.
4. [InfluxDB OSS 2.x — InfluxQL transformation functions](https://docs.influxdata.com/influxdb/v2/query-data/influxql/functions/transformations/) — syntax and examples of transformation functions in InfluxQL.
5. [InfluxDB OSS 2.x — Query data with InfluxQL](https://docs.influxdata.com/influxdb/v2/query-data/influxql/) — v1 compatibility API, DBRP mappings, and querying.
6. [InfluxDB 3 Core — InfluxQL transformation functions](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/transformations/) — function behavior, units, and GROUP BY time.
7. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/) — InfluxQL support status by engine/release.
8. [InfluxDB 3 Core — Query with InfluxQL](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v1-api/) — querying via v1-compatible /query.

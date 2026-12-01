# Time Series: Timestamps, Labels, and Windowed Queries

**Time-series** data consists of measurements or events recorded over time: temperature from sensors, CPU utilization, API call counts, trade prices, or order volume per minute. What distinguishes it from an ordinary document is not merely the presence of a time field. Applications typically need to **read a time range**, **filter by emitter metadata**, **compute aggregate values over each window**, and **track how a quantity changes**.

For example, a business question might be:

> Over the past 15 minutes, how did the average temperature of sensor **sensor-01** in factory **factory-a** change in each 5-minute interval? If an interval has no data, how should it be displayed?

To answer correctly, we must know which timestamp represents the measurement time, which labels identify the series, which value is the measurement, where windows start and end, and how the system handles late-arriving events. Simply storing all records in one collection and taking **AVG** across the entire set loses the progression over time that the user wants to observe.

This lesson uses a sensor example and a **MongoDB time-series collection** to illustrate a NoSQL model capable of storing time series. It also compares this with **InfluxDB line protocol** and **Prometheus/PromQL** to clarify the concepts of measurement, tag/label, field, and range queries. Each product has its own API and semantics; you cannot take one system's syntax and apply it verbatim to another.

## 1. What Makes Up a Time-Series Data Point?

Conceptually, a measurement can be represented as:

\[
\text{Point}=(\text{timestamp},\ \text{series identity},\ \text{value/fields})
\]

For example:

~~~text
Measurement time:  2026-11-14T09:03:10Z
Organization:      factory-a
Device:            sensor-01
Metric:            temperature
Value:             23.0
Unit:              °C
~~~

The three most important parts:

| Component | Meaning | Example |
|---|---|---|
| **Timestamp** | The time at which the measurement/event is meaningful to the business | 2026-11-14T09:03:10Z |
| **Tag/label/metadata** | Attributes that identify, select, and group series | factory-a, sensor-01, temperature |
| **Field/value** | The measured quantity or data that varies per point | temperatureC = 23.0 |

A **series** is typically the set of points sharing the same metric/label identity and changing over time. Each system has different rules for which fields participate in series identity. You should not treat every field as a label or every label as a measured value.

For example, two sensors can both measure temperature:

~~~text
Series A: tenant=factory-a, device=sensor-01, metric=temperature
  09:00:10 -> 20.0 °C
  09:01:10 -> 21.0 °C
  09:03:10 -> 23.0 °C

Series B: tenant=factory-a, device=sensor-02, metric=temperature
  09:02:10 -> 30.0 °C
  09:06:10 -> 32.0 °C
~~~

The points from the two sensors belong to two distinct series. If you fail to filter by **device** or fail to group properly by series, the averaged result can mix data from both sensors and no longer answer the original question.

## 2. Three Types of Time That Often Coexist

**Event time (observed time)** is when the device actually recorded the temperature. **Ingestion time** is when the server received the data. **Processing time** is when a job or query consumes the record.

~~~mermaid
flowchart LR
    A["Device measures at 09:03:10"] -->|"Network outage for 2 minutes"| B["Server receives at 09:05:10"]
    B -->|"Queue processing 20 seconds"| C["Job processes at 09:05:30"]
    C --> D["Query 09:00–09:05 window by event time"]
~~~

The three timestamps in the example:

| Field | Value | Used for |
|---|---|---|
| **observedAt** | 09:03:10 UTC | Determining which window the temperature actually belongs to |
| **ingestedAt** | 09:05:10 UTC | Measuring data transmission delay and detecting offline devices |
| **processedAt** | 09:05:30 UTC | Measuring processing pipeline latency |

If the requirement is “average temperature from **09:00 to before 09:05**,” the point measured at **09:03:10** belongs to this window even though it reached the server after 09:05. If you accidentally group by **ingestedAt**, the measurement gets pushed into a different window and the result can be wrong.

In system monitoring, sometimes the server reception time is the most meaningful time because the source does not provide a reliable timestamp. Therefore, **which time column serves as the source of truth must be decided by business requirements**, not inferred from field names.

### UTC, Time Zones, and Precision

Absolute points in time should be stored as timestamps with an explicit convention, typically **UTC**. When displaying or grouping by business day in a locality, the application converts according to the business time zone.

- **09:00 UTC** is an absolute point in time; **09:00 local time** is under-specified without a time zone and date.
- A window “from 09:00 to 10:00” requires knowing whether it is evaluated in UTC or the factory's local time zone.
- A “local day” across a daylight saving transition may not be exactly 24 hours long; you should not compute all calendar days by adding a fixed 86,400 seconds.
- Devices with skewed clocks may send data in the future or the past; you need policies to validate, flag, or adjust them rather than silently accepting every timestamp.
- Milli/micro/nanosecond precision depends on the device, protocol, and database; during conversion, avoid rounding that shifts a point across window boundaries.

## 3. Labels (Tags) Are for Selecting Series, Not Holding All Data

A measurement point might carry these labels:

~~~text
tenantId     = factory-a
deviceId     = sensor-01
metric       = temperature
building     = A
floor        = 2
~~~

These labels help answer “temperatures of sensors on floor 2,” “compare two factories,” or “query a single device.”

The value **temperatureC** is a field/value because it typically changes at every point and is used to compute averages, minimums, maximums, or threshold detections.

| Information | Usually should be | Reason |
|---|---|---|
| tenantId | Label/metadata | Needed for organization-level filtering and access control |
| deviceId | Label/metadata | Needed to select the exact device series |
| metric | Measurement name or label | Distinguishes temperature, humidity, pressure |
| temperatureC | Field/value | Used in arithmetic calculations; changes continuously |
| observedAt | Timestamp | Used for time queries and window assignment |
| Unique requestId per measurement | Usually a field or event identifier, not a default label | If included in series identity, it causes cardinality to spike |
| firmwareVersion | Metadata depending on queries | Should only be a label if filtering/grouping is needed and the impact of value changes is understood |

**Labels do not create free query indexes.** Each product decides how to store, index, and trade off label usage. In particular, in some TSDBs, each distinct label combination creates a separate series, increasing index storage or memory cost.

### Cardinality: Many Labels Can Create Many Series

**Cardinality** is the number of distinct series/label combinations to manage. Suppose a system has:

- 20 tenants.
- 5,000 devices per tenant.
- 3 metric types recorded per device.

The maximum number of series along those dimensions, when every combination exists:

\[
20 \times 5000 \times 3 = 300\,000\ \text{series}
\]

If you add a label with **4 independent region values** per series, the theoretical upper bound could rise to **1,200,000** combinations. In practice, each device usually belongs to only one region at a time, so you cannot simply multiply label cardinalities and claim that is the real series count; you must measure **combinations that actually exist**.

If you put a unique **requestId** per measurement into the labels that form series identity, the series count can grow almost linearly with the number of written points. That is a common pitfall on engines optimized for a stable set of series.

Conversely, **deviceId** also has high cardinality yet remains a necessary label if the core query path always queries by device. It is not that “high-cardinality labels are always wrong”; you must weigh query benefit, series count, retention, and deployment engine limits.

## 4. From Business Requirements to a Query Contract

Suppose a dashboard needs:

> Display the average temperature of **sensor-01** belonging to **factory-a**, from **09:00 to before 09:15 UTC**, divided into fixed **5-minute** windows. Each window must include sample count, average, minimum, and maximum. If there is no data, the UI must distinguish “no samples yet” from “temperature is 0.”

We obtain the contract:

~~~yaml
# Illustrative contract, not an automatic database configuration
tenantId: factory-a
deviceId: sensor-01
metric: temperature
timeField: observedAt
startInclusive: 2026-11-14T09:00:00Z
endExclusive: 2026-11-14T09:15:00Z
windowType: tumbling
windowSize: 5m
timezone: UTC
aggregations: [count, avg, min, max]
emptyWindow: no_data
~~~

The two bounds **startInclusive** and **endExclusive** intentionally form a half-open interval:

\[
[09{:}00,\ 09{:}15)
\]

A record at exactly **09:15:00** is not in this range. Using **[start, end)** allows consecutive windows to abut without overlapping at boundaries:

~~~text
W1 = [09:00, 09:05)
W2 = [09:05, 09:10)
W3 = [09:10, 09:15)
~~~

A point at **09:05:00** belongs only to **W2**, not W1. This is especially important when aggregating event counts or monetary totals, where double counting alters business results.

## 5. Sample Dataset: With Gaps and Boundary Points

To inspect results visually, we use simulated samples:

| ID | Tenant | Device | observedAt (UTC) | temperatureC |
|---|---|---|---|---:|
| t01 | factory-a | sensor-01 | 09:00:10 | 20 |
| t02 | factory-a | sensor-01 | 09:01:10 | 21 |
| t03 | factory-a | sensor-01 | 09:03:10 | 23 |
| t04 | factory-a | sensor-01 | 09:05:10 | 22 |
| t05 | factory-a | sensor-01 | 09:08:10 | 26 |
| t06 | factory-a | sensor-01 | 09:10:10 | 24 |
| t07 | factory-a | sensor-01 | 09:12:10 | 25 |
| t08 | factory-a | sensor-01 | 09:15:00 | 27 |
| other01 | factory-a | sensor-02 | 09:02:10 | 30 |
| other02 | factory-a | sensor-02 | 09:06:10 | 32 |
| other03 | factory-b | sensor-01 | 09:01:10 | 99 |

For the question under consideration, only points **t01 through t07** belong to the query set. **t08** is excluded because it equals the end boundary; the **other** points are excluded because they belong to a different sensor or organization.

The samples are not evenly spaced: from 09:01:10 to 09:03:10 is 2 minutes, whereas other points are 1–3 minutes apart. Therefore, the arithmetic mean of **the received samples** is not necessarily equal to the **time-weighted average temperature**. How the average is interpreted must be defined according to the measurement need.

## 6. Modeling in a MongoDB Time-Series Collection

MongoDB supports **time-series collections** with a **timeField** and an optional **metaField**. We choose:

- **observedAt**: the time when the measurement took place.
- **meta**: attributes identifying the source/type of measurement, relatively stable across points of a series.
- **temperatureC**: the measured value that changes over time.
- **ingestedAt**: the time the system ingested the point, for observing latency.
- **eventId**: a stable event identifier to support retry handling and duplicate detection per ingestion design.

Create the collection:

~~~javascript
db.createCollection("sensorReadings", {
  timeseries: {
    timeField: "observedAt",
    metaField: "meta",
    granularity: "seconds"
  }
});
~~~

**granularity: "seconds"** is a hint about data resolution and how internal buckets are optimized; it does not mean the database automatically rounds timestamps to seconds or allows only one point per second. Capabilities and rules for changing granularity depend on the MongoDB version.

Insert data for one sensor:

~~~javascript
const sensor = {
  tenantId: "factory-a",
  deviceId: "sensor-01",
  metric: "temperature"
};

const readings = [
  ["t01", "2026-11-14T09:00:10Z", 20],
  ["t02", "2026-11-14T09:01:10Z", 21],
  ["t03", "2026-11-14T09:03:10Z", 23],
  ["t04", "2026-11-14T09:05:10Z", 22],
  ["t05", "2026-11-14T09:08:10Z", 26],
  ["t06", "2026-11-14T09:10:10Z", 24],
  ["t07", "2026-11-14T09:12:10Z", 25],
  ["t08", "2026-11-14T09:15:00Z", 27]
];

db.sensorReadings.insertMany(
  readings.map(([eventId, time, temperatureC]) => ({
    eventId,
    meta: sensor,
    observedAt: ISODate(time),
    ingestedAt: ISODate("2026-11-14T09:20:00Z"),
    temperatureC
  }))
);

db.sensorReadings.insertMany([
  {
    eventId: "other01",
    meta: { tenantId: "factory-a", deviceId: "sensor-02", metric: "temperature" },
    observedAt: ISODate("2026-11-14T09:02:10Z"),
    ingestedAt: ISODate("2026-11-14T09:20:00Z"),
    temperatureC: 30
  },
  {
    eventId: "other02",
    meta: { tenantId: "factory-a", deviceId: "sensor-02", metric: "temperature" },
    observedAt: ISODate("2026-11-14T09:06:10Z"),
    ingestedAt: ISODate("2026-11-14T09:20:00Z"),
    temperatureC: 32
  },
  {
    eventId: "other03",
    meta: { tenantId: "factory-b", deviceId: "sensor-01", metric: "temperature" },
    observedAt: ISODate("2026-11-14T09:01:10Z"),
    ingestedAt: ISODate("2026-11-14T09:20:00Z"),
    temperatureC: 99
  }
]);
~~~

Here, **ingestedAt = 09:20** for all records is an illustrative late-batch scenario; it does not represent timely arrival. By storing both timestamps, the dashboard can still group by measurement time while operations can observe ingestion lag.

**Note on uniqueness:** the **eventId** field in the example is a business identifier; it does not automatically turn a time-series collection into a deduplicating store. MongoDB time-series collections have specific restrictions on unique indexes; if the ingestion protocol retries, you need an appropriate deduplication/idempotency strategy, such as tracking event IDs in the ingestion layer or a separate key store. Do not assume that re-inserting the same eventId will be rejected.

## 7. Raw Queries by Time and Labels

To fetch the samples of one sensor in the 15-minute window:

~~~javascript
db.sensorReadings.find(
  {
    "meta.tenantId": "factory-a",
    "meta.deviceId": "sensor-01",
    "meta.metric": "temperature",
    observedAt: {
      $gte: ISODate("2026-11-14T09:00:00Z"),
      $lt: ISODate("2026-11-14T09:15:00Z")
    }
  },
  {
    _id: 0,
    eventId: 1,
    observedAt: 1,
    temperatureC: 1
  }
).sort({ observedAt: 1, eventId: 1 });
~~~

The result has **7 points t01–t07**, in ascending chronological order.

Key points in the query:

1. **Labels identify the series**: tenant, device, and metric.
2. **Time range bounds how many points must be read**: only from 09:00 to before 09:15.
3. **Projection limits returned data**: no need to load full metadata when only plotting a chart.
4. **Sort ensures deterministic order**: measurement time, with eventId as a tie-breaker when timestamps match.

Depending on workload and MongoDB version, you can consider an index on the meta fields together with timeField:

~~~javascript
db.sensorReadings.createIndex({
  "meta.tenantId": 1,
  "meta.deviceId": 1,
  "meta.metric": 1,
  observedAt: 1
});
~~~

Whether this index is needed depends on default indexes in that version, actual queries, data volume, and execution plans. Indexes consume storage and write overhead; do not create many indexes just because a field appears in an example.

If a screen only needs 5-minute aggregations, pulling millions of points to the application to compute averages is an inefficient design. When the database supports it, push windowed grouping closer to the data.

## 8. Tumbling Windows and Aggregations

A **tumbling window** partitions the timeline into **non-overlapping** intervals:

~~~text
09:00                     09:05                     09:10                     09:15
 |--------------------------|--------------------------|--------------------------|
          W1                           W2                         W3
 [09:00,09:05)                [09:05,09:10)                [09:10,09:15)
 t01 t02   t03                 t04      t05                 t06   t07
~~~

With **sensor-01** values:

| Window | Values in window | Sample count | Min | Max | Sample average |
|---|---|---:|---:|---:|---:|
| [09:00, 09:05) | 20, 21, 23 | 3 | 20 | 23 | 21.333… |
| [09:05, 09:10) | 22, 26 | 2 | 22 | 26 | 24 |
| [09:10, 09:15) | 24, 25 | 2 | 24 | 25 | 24.5 |

The average of W1 is \((20+21+23)/3 = 21.333\ldots\). Data from sensor-02 or factory-b is not mixed into the result. Point t08 at exactly 09:15 does not belong to W3.

MongoDB aggregation uses **$dateTrunc** to determine the start timestamp of each 5-minute window:

~~~javascript
db.sensorReadings.aggregate([
  {
    $match: {
      "meta.tenantId": "factory-a",
      "meta.deviceId": "sensor-01",
      "meta.metric": "temperature",
      observedAt: {
        $gte: ISODate("2026-11-14T09:00:00Z"),
        $lt: ISODate("2026-11-14T09:15:00Z")
      }
    }
  },
  {
    $group: {
      _id: {
        $dateTrunc: {
          date: "$observedAt",
          unit: "minute",
          binSize: 5,
          timezone: "UTC"
        }
      },
      sampleCount: { $sum: 1 },
      averageC: { $avg: "$temperatureC" },
      minC: { $min: "$temperatureC" },
      maxC: { $max: "$temperatureC" }
    }
  },
  { $sort: { _id: 1 } },
  {
    $project: {
      _id: 0,
      windowStart: "$_id",
      sampleCount: 1,
      averageC: 1,
      minC: 1,
      maxC: 1
    }
  }
]);
~~~

In the pipeline:

- **$match** filters the series and time range before grouping.
- **$dateTrunc** snaps timestamps to the start of each 5-minute interval in UTC.
- **$group** calculates count, avg, min, and max for each window.
- **$sort** orders windows chronologically.
- **$project** returns the shape needed by the dashboard.

If the application needs results for multiple devices at once, grouping only by **windowStart** will mix multiple series. In that case, you must also group by the series identity, for example:

~~~javascript
{
  $group: {
    _id: {
      tenant: "$meta.tenantId",
      device: "$meta.deviceId",
      metric: "$meta.metric",
      windowStart: {
        $dateTrunc: { date: "$observedAt", unit: "minute", binSize: 5 }
      }
    },
    sampleCount: { $sum: 1 },
    averageValue: { $avg: "$temperatureC" }
  }
}
~~~

Forgetting to group by labels often produces charts that are “mathematically right” yet completely wrong in business meaning.

## 9. How Does a Sliding Window Differ from a Tumbling Window?

A **sliding window** has a duration **W**, while results are recomputed every step **S**. If **S is smaller than W**, windows overlap and a single point can appear in multiple results.

Example of a **10-minute** window sliding every **5 minutes**:

~~~text
W1 = [09:00, 09:10)
W2 = [09:05, 09:15)
W3 = [09:10, 09:20)

Timeline:
09:00    09:05    09:10    09:15    09:20
  |--------- W1 ---------|
           |--------- W2 ---------|
                    |--------- W3 ---------|
~~~

From the sensor-01 dataset:

| Window | Samples in window | Count | Sample average |
|---|---|---:|---:|
| [09:00, 09:10) | 20, 21, 23, 22, 26 | 5 | 22.4 |
| [09:05, 09:15) | 22, 26, 24, 25 | 4 | 24.25 |
| [09:10, 09:20) | 24, 25, 27 | 3 | 25.333… |

Note: W3 includes point **t08 at 09:15** because window W3 extends up to before 09:20. If the API still keeps **endExclusive = 09:15**, it cannot compute W3 completely; the source data range must align with the windows to be emitted.

**A sliding window cannot be implemented merely by changing binSize in $dateTrunc.** $dateTrunc assigns points to fixed non-overlapping buckets, whereas a sliding window requires computing over overlapping buckets. It can be implemented via window functions, specialized pipelines, stream processing tools, or application logic, depending on the engine and scale.

For example, monitoring **“the last 10-minute average, updated every minute”** is a sliding window with W = 10 minutes and S = 1 minute. It yields a smoother chart than non-overlapping buckets, but requires producing more output points and defining how to handle late arrivals.

## 10. Session Windows and Calendar Windows

Not every business case fits fixed 5- or 10-minute intervals.

A **session window** groups nearby events, splitting sessions when a period of inactivity exceeds a threshold. For example, a user's active session is defined as consecutive events spaced **no more than 30 minutes apart**. A late-arriving event can bridge two prior sessions, changing the grouping result; therefore, session windows require rules on finalization time and acceptable lateness.

A **calendar window** groups by the calendar: hour, business day, week, or month in a business time zone. The concept of a “day” here differs from a window of fixed physical length:

~~~text
A 24-hour window:
  [2026-11-14T00:00Z, 2026-11-15T00:00Z)

A calendar day in a time zone:
  From 00:00 local time on day X to before 00:00 local time on day X+1
  The corresponding UTC interval depends on the time zone and specific date.
~~~

| Window type | Characteristics | Example |
|---|---|---|
| Tumbling | Non-overlapping; each point belongs to one bucket per the defined partition | Total requests every 5 minutes |
| Sliding/hopping | Overlapping if step size is smaller than window size | 10-minute average, updated every minute |
| Session | Boundaries depend on inactivity gaps between events | Website visit session |
| Calendar | Boundaries follow calendar and time zone | Revenue by local day |

Window selection is part of the **reporting contract**, not merely a display choice. Two teams both saying “daily total orders” while using UTC versus Vietnam time can obtain different results around midnight.

## 11. Missing Samples, Zero Values, and Late-Arriving Data

A crucial rule: **“no data” does not mean “value is 0.”**

Suppose a device sends no measurements during [09:20, 09:25). There are at least three ways to represent this:

| Representation | Meaning | When appropriate |
|---|---|---|
| **No point** | No measurements were observed for this bucket | Preserving raw fidelity of the data |
| **NULL / no_data** | Explicitly indicates the bucket is missing data | Dashboards, alerts for disconnected sensors |
| **Fill with 0** | Treats an empty bucket as value 0 | Only when the domain truly defines zero events as 0, such as certain counters |
| **Carry last value** | Estimates a constant signal until the next sample | Some gauges, if step-function interpolation is acceptable |
| **Linear interpolation** | Estimates values between two points | Continuous data with an appropriate interpolation assumption |

A temperature chart that automatically fills 0 °C when a sensor loses connectivity can trigger false alarms. By contrast, a bucket counting **number of clicks** with no events can be represented as 0 if the system is confident collection was complete and the business wants to count that way.

MongoDB aggregation **$group** only emits buckets that have matching data. If a dashboard wants a continuous X-axis, you can generate the timeline of timestamps in the application or use the deployed engine's densify/fill capabilities when appropriate. Even when generating all timestamps, preserve **no_data** semantics instead of turning missing buckets into 0.

### Late-Arriving Events (Late Arrival)

A measurement from **09:03:10** might reach the pipeline at **09:20**. If the system already published “W1 = 21 °C” when it had only received the two points 20 and 21, then when 23 arrives late, the new average must be **21.333… °C** if policy permits updating historical data.

Possible options include:

1. **Allow updating already-published window results** within a bounded lateness period; the dashboard may re-render.
2. **Wait for a grace period before finalizing a window**, reducing result revisions at the cost of higher user-visible latency.
3. **Record excessively late data in an audit/backfill stream**, if finalized reports cannot be updated directly.
4. **Drop or flag as invalid** per business rules, when source timestamps are untrusted or data is past its cutoff.

In stream processing, a **watermark** is a concept used to estimate event-time progress and decide which windows can be considered complete according to policy. A watermark **does not provide an absolute guarantee** that no more late events will arrive; it expresses an operational commitment about tolerated lateness.

## 12. Two Common Metric Types: Gauge and Counter

Not every measurement can use AVG or SUM directly.

A **gauge** is a value at a point in time that can go up or down: temperature, memory in use, queue length. For gauges, **min**, **max**, and **avg** over time are usually meaningful if sampling rules are properly understood.

A **counter** typically accumulates event counts since startup or the last reset: total HTTP requests handled, total bytes transferred, completed jobs. A counter can **reset to 0** when a process restarts.

Example:

~~~text
Time    http_requests_total
09:00   1000
09:01   1060
09:02   1120
09:03     10   <- process restart / reset
09:04     70
~~~

Taking **AVG** over 1000, 1060, 1120, 10, 70 does not return “average requests per minute” in any business sense. Taking **1120 - 1000** also only reflects growth during 09:00–09:02 and misses the reset afterward.

For counters, we typically care about:

- **Increase**: how many events occurred in the interval, accounting for resets according to the system's rules.
- **Rate**: rate of increase per unit of time.
- **Error ratio**: ratio between error rate and total request rate, ensuring matching intervals and grouping labels.

Prometheus/PromQL illustrates computing request rate over a 5-minute window:

~~~promql
rate(http_requests_total{service="checkout"}[5m])
~~~

This expression returns the **per-second** rate for each matching counter series based on samples in the range, handling counter resets according to PromQL semantics. If you want to sum by service after computing each series' rate:

~~~promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

This is a PromQL example, **not MongoDB syntax**. The expression **[5m]** selects a range of samples prior to the evaluation timestamp and differs from a pipeline grouping into fixed 5-minute buckets. Results also depend on scrape interval, missing data gaps, and Prometheus evaluation rules.

### Sample Average Differs from Time-Weighted Average

Suppose temperature has two samples:

~~~text
09:00 -> 20 °C
09:09 -> 30 °C
~~~

The sample average is **25 °C**, yet we cannot conclude the average temperature across all 10 minutes was 25 °C without knowing what happened between the two readings. If temperature is assumed to hold constant from one sample until the next (sample-and-hold), roughly the first 9 minutes may be treated as 20 °C; with linear interpolation, the result differs. You must explicitly define the interpolation model or time weight representing each sample.

## 13. Downsampling: Keeping Trends as Data Grows

Time-series data is typically written continuously. Suppose **1,000 devices**, each sending **1 sample/10 seconds**:

\[
1000 \times \frac{86\,400}{10}
= 8\,640\,000\ \text{samples/day}
\]

If average payload size is **60 bytes/sample** before indexes, metadata, replication, and compression:

\[
8\,640\,000 \times 60
= 518\,400\,000\ \text{bytes/day}
\approx 518.4\ \text{MB/day}
\]

Keeping 90 days of raw data at that rate corresponds to roughly **46.656 GB of raw payload data**, excluding overhead and replicas.

A common strategy:

| Storage tier | Example retention | Retained data |
|---|---|---|
| Raw, high resolution | 7 days | Every 10-second point |
| 1-minute rollup | 90 days | Count, sum, min, max, and required metadata |
| 1-hour rollup | 1 year | Summary trends for long-term viewing |

These retention periods are only **illustrative study assumptions**. Actual retention depends on investigation needs, reporting, policy, and cost.

**Downsampling** reduces resolution by creating representative points per interval. In exchange, you lose the ability to inspect the exact trajectory of individual original points once raw data is deleted.

### Pitfall of Multi-Level Aggregation

If one bucket has 2 samples with average 10, and another bucket has 8 samples with average 20, the true average of all 10 samples is:

\[
\frac{2 \times 10 + 8 \times 20}{2+8}=18
\]

Taking a simple average of the two bucket averages:

\[
\frac{10+20}{2}=15
\]

produces the wrong result. Therefore, an aggregate used for further rollups should store **sum** and **count**, or the pair **avg + count**, rather than avg alone.

Similarly:

- **Min across multiple buckets** can be computed from each bucket's min.
- **Max** can be computed from each bucket's max.
- **Sum** can sum individual sums if windows do not overlap and the metric is additive.
- **Count** can sum individual counts if duplicate points are avoided.
- **Percentile/median** generally cannot be merged accurately from bucket percentiles alone; it requires raw data or specialized summary structures such as mergeable histograms/sketches.

Downsampling must document **resolution, sample count, duplicate rules, late-data handling, and gaps**, so historical charts do not convey false precision beyond what the underlying data supports.

## 14. Retention and TTL in Time-Series Data

Retention policies for time-series data must distinguish:

- **Hot retention**: keeping raw data for interactive queries at high resolution.
- **Archive/rollup retention**: keeping aggregated data or long-term archives.
- **Deletion policy**: when and where expired data is removed.
- **Data-subject deletion requests**: if data is tied to personal identifiers, how to delete it across raw, rollup, cache, archive, and backups per policy.

MongoDB time-series collections can configure automatic expiration via **expireAfterSeconds**, with cleanup semantics driven by time and internal buckets. Example for a new collection:

~~~javascript
db.createCollection("ephemeralReadings", {
  timeseries: {
    timeField: "observedAt",
    metaField: "meta",
    granularity: "seconds"
  },
  expireAfterSeconds: 604800  // 7 days
});
~~~

**TTL is a background cleanup operation; it does not guarantee a record disappears at the exact second it expires.** For time-series collections, actual deletion is affected by buckets holding multiple points and when a bucket becomes eligible for removal. If the application must never return expired data immediately, it still needs a **time range** constraint on the read path.

If rollups or archives must be created before deleting raw data, do not simply enable TTL without guaranteeing the aggregation pipeline has processed all required data. Rollup jobs need checkpointing, idempotency, backfill capability, and appropriate count/integrity verification.

## 15. Irregular Arrivals, Duplicates, and Measurement Quality

Real-world time series are rarely clean:

| Phenomenon | Example | What must be defined |
|---|---|---|
| **Out-of-order** | Point 09:03 arrives after point 09:05 | How to sort by event time and update prior windows? |
| **Duplicate** | Device retries with the same eventId | Should average/count double-count it? |
| **Missing samples** | Sensor offline for 15 minutes | Display no_data, interpolate, or alert? |
| **Clock skew** | Sensor clock is 7 minutes fast | How far should source timestamps be trusted? |
| **Outlier** | Temperature jumps to 999 °C | Valid measurement or sensor fault? Keep original? |
| **Unit mismatch** | Device sends °F instead of °C | How to normalize and record units? |
| **Schema evolution** | New firmware adds humidity | How are older records without that field read? |
| **Counter reset** | HTTP counter drops to 0 after restart | Do rate/increase functions handle resets? |

Example of two records with the same **eventId** but different **ingestedAt**:

~~~text
eventId=t03, observedAt=09:03:10, temperatureC=23, ingestedAt=09:05:10
eventId=t03, observedAt=09:03:10, temperatureC=23, ingestedAt=09:06:00
~~~

If both are stored as independent points, **sampleCount** from MongoDB aggregation can inflate erroneously and **avg** will skew if duplicates differ from remaining points. Therefore, the ingestion strategy must define record identity and retry policy:

1. Accept **at-least-once delivery** while deduplicating before writing to the series.
2. Use a stable identifier / idempotency key at the source or ingestion tier.
3. If duplicates already exist in the raw store, define how queries or repair jobs handle them.
4. When applying data corrections, version the results/rollups so stale inaccurate aggregations are not retained.

It is also important to distinguish **invalid values** from a valid value of 0. An unparseable temperature, such as **"unknown"**, must not be silently replaced with 0 and fed into AVG.

## 16. Windowed Data in Batch and Streaming

Historical queries are usually **batch-style**: the database already holds the measurements, and the user asks to fetch a past range and group by window. The MongoDB pipeline with **$match → $group → $dateTrunc** is an example.

In **streaming** systems, data arrives continuously and window results must update in near real time. Additional concepts apply:

- **Window assignment**: which window does an event belong to based on event time or processing time?
- **Trigger**: when does the system emit intermediate results?
- **Watermark / allowed lateness**: when is a window considered complete enough to close?
- **State**: where and for how long does the system keep count/sum/min/max for open windows?
- **Correction/retraction**: if a late point alters an already-emitted result, how is the previous output updated?
- **Checkpoint/recovery**: if a job crashes, are results duplicated, dropped, or miscounted?

~~~mermaid
flowchart TD
    A["Device generates event"] --> B["Ingestion / message queue"]
    B --> C["Validate timestamp, labels, ID, and unit"]
    C --> D["Raw time-series store"]
    C --> E["Window processor"]
    E --> F["5-minute rollup"]
    F --> G["Dashboard/alert"]
    D --> H["Historical query or backfill"]
    H --> F
~~~

Processing branches must share the same rules for duplicates, windows, and lateness. If the online pipeline groups by system clock while the backfill job groups by UTC event time, the two aggregations can contradict each other on the exact same raw data.

### When Should Both Raw and Rollups Be Kept?

If reports need to render a year of data quickly, hourly rollups reduce the number of points read. If anomaly investigation requires inspecting a 2-second spike, raw data is essential. Deciding to keep both depends on **the business resolution that must remain recoverable**, not storage size alone.

## 17. Comparing Time-Series Products

### InfluxDB: Measurement, Tag, Field, Timestamp

A common representation is **InfluxDB line protocol**:

~~~text
temperature,tenant=factory-a,device=sensor-01 value=23.0 1700000000000000000
~~~

In this example:

- **temperature** is the measurement.
- **tenant** and **device** are tags.
- **value=23.0** is a floating-point field.
- The final number is a Unix timestamp; **the example uses nanosecond precision** when the client/endpoint is configured accordingly.

This timestamp only illustrates the format; it is **not** the 09:03:10 time in the MongoDB dataset above. InfluxDB has differences in engines, schemas, query languages, and feature support across product lines/versions; consult the exact documentation for the version in use before choosing how to write queries.

### Prometheus: Labels and Range Vectors

A metric sample can be identified by a metric name and a set of labels:

~~~text
http_requests_total{service="checkout",instance="api-1",status="500"} 1234
~~~

**http_requests_total** is typically used as a counter; **service**, **instance**, and **status** are labels identifying the series. The PromQL expression:

~~~promql
sum by (service) (
  rate(http_requests_total{status="500"}[5m])
)
~~~

computes the per-second error rate from matching counter series over a 5-minute range and sums by service. This expresses the query differently from MongoDB grouping into fixed buckets. Labels with very large numbers of combinations, such as a unique request ID, can cause Prometheus series counts to surge excessively.

### MongoDB: Documents and Time-Series Collections

MongoDB stores measurements as documents with a **timeField**, **metaField**, and measurement fields. The advantage is flexible integration with the document ecosystem and aggregation pipeline. Attention must be paid to time-series collection constraints, bucket configuration, supported index types, query latency, and mutation/upsert capabilities per version.

| Aspect | InfluxDB | Prometheus | MongoDB time series |
|---|---|---|---|
| Point representation | Measurement, tags, fields, timestamp | Metric name, labels, sample value, timestamp | Document with timeField, metaField, value fields |
| Common query path | Filter tags/time, aggregate over time | PromQL by labels and range | Find/aggregation by metadata and time |
| Cardinality concern | Series/tag combinations, engine-dependent | Label combinations per metric | Number of meta series, bucket size, and indexes |
| Windowing capabilities | Version/query-language dependent | Range vector, rate, aggregation | $dateTrunc, $group, window pipelines where appropriate |
| Operational profile | Depends on version and storage configuration | Commonly used for monitoring/metrics | Integrates time-series use cases within a document database |

No single product is always best: the choice depends on acceptable latency, series count, query patterns, retention, cost, deletion requirements, and the existing ecosystem.

## 18. Windowed Query Performance Depends on Both Time and Labels

A query to “compute 5-minute averages” can be very cheap when reading **one sensor over 15 minutes**, yet expensive when computing across **all devices over 2 years**.

Factors to quantify:

| Factor | Measurable question |
|---|---|
| **Matching series count** | How many devices does the tag/label filter narrow down to? |
| **Time range width** | Reading 15 minutes, 7 days, or 1 year? |
| **Write frequency** | How many points/second per series? |
| **Window count** | How many buckets does the range split into? |
| **Point size** | Does each record have a large payload and metadata? |
| **Label cardinality** | Does a label combination continuously create new series? |
| **Missing/late/duplicate** | How many times must results be revised? |
| **Index/bucket pruning** | Can the engine skip regions not matching time/labels? |
| **Downsampling** | Can rollups be read instead of all raw data? |

Example calculation of points to scan:

~~~text
1000 devices
1 point every 10 seconds
24-hour query

1000 × (86400 / 10) = 8,640,000 points
~~~

If a dashboard only needs a 24-hour chart with 1 point/minute/device, a 1-minute rollup can reduce the point count to **1,440,000** for the same 1,000 devices before further grouping. However, whether using a rollup is appropriate depends on whether the aggregation merges cleanly, accuracy requirements, and late-arriving data.

### Metrics Worth Observing

- Query latency at **p50/p95/p99** by time range and series count.
- Points/buckets read versus points returned.
- Index size, internal bucket count, and storage growth rate.
- New series created per day, and abnormal spikes caused by high-cardinality labels.
- Volume of late-arriving data, ingestion lag, duplicate rate, or parse errors.
- Rollup synchronization lag and how often published windows are revised.
- Storage cost across raw/rollup/archive and deletion policy effectiveness.

Running an aggregation on an 11-point sample dataset only verifies the calculation on that example. To evaluate a production system, you must test with realistic series counts, write rates, network delays, and query frequencies.

## 19. Common Mistakes

| Mistake | Why it causes errors or wastes resources | Proper design approach |
|---|---|---|
| Using ingestion time instead of event time | Late points fall into the wrong window | Fix the business time field; store both observedAt/ingestedAt when needed |
| Using **$lte** end bounds for every window | Boundary points can be double-counted | Use half-open intervals **[start, end)** |
| Grouping only by time when querying multiple devices | Mixes distinct series together | Group by both timestamp bucket and series identity |
| Turning missing data into 0 by default | Creates synthetic measurements and false alerts | Distinguish no_data, zero, and interpolation |
| Putting requestId into every point's labels | Cardinality grows nearly linearly with event count | Put requestId in a field or an appropriate tracing mechanism |
| Averaging bucket averages without counts | Rollup results are wrong when buckets have different sample counts | Store sum + count with clear merge rules |
| Taking AVG on a cumulative counter | Fails to reflect event rate or occurrences | Use rate/increase with reset handling |
| Treating sample average as time-weighted average | Wrong when intervals between samples are uneven | Specify interpolation or time weighting |
| Querying a full year of raw data for a 100-pixel chart | Reads and transfers far too many points | Use appropriate rollups/downsampling |
| Enabling TTL without considering rollups/backups | May delete raw data before full aggregation or leave unintended copies | Manage retention by tier and verify pipelines |
| Ignoring duplicate/out-of-order points | Corrupts counts, averages, alerts, or window states | Use event IDs, deduplication, and lateness policies |
| Treating SQL, PromQL, and line protocol as the same query model | Confuses semantics across engines | Check each system's API, version, and windowing behavior |

## 20. Design Workflow from Requirements to Verifiable Results

~~~mermaid
flowchart TD
    A["Requirement: what quantity is measured, for whom?"] --> B["Choose event time, precision, timezone"]
    B --> C["Choose tags/labels and series identity"]
    C --> D["Choose fields, units, and gauge/counter type"]
    D --> E["Define time range and window type"]
    E --> F["Model raw data, indexes, and retention"]
    F --> G["Query/streaming aggregation"]
    G --> H["Fill gaps, handle late/duplicate points, and rollup"]
    H --> I["Compare results against expected samples and measure performance"]
    I -->|Not met| B
    I -->|Met| J["Monitor as series count and data volume grow"]
~~~

For any new requirement, write down answers to these questions before choosing a database:

1. **What quantity is being measured?** Temperature, CPU, counter, or discrete events?
2. **Which labels identify a series?** Do any labels change too frequently or create uncontrolled cardinality?
3. **What does a record's timestamp mean?** Device time, server ingest time, or processing time?
4. **What are a window's boundaries?** Per minute, per local day, non-overlapping or sliding?
5. **What is computed inside each window?** Count, sum, avg, min, max, percentile, rate, or a business function?
6. **What happens when data is missing?** Keep no_data, write 0, interpolate, or raise an error?
7. **How are late/duplicate points handled?** Within what horizon can published results be revised?
8. **At what resolution and for how long is data retained?** Is raw needed for investigation or only trends?
9. **How is it verified?** Which input samples, per-bucket outputs, and load/latency metrics prove correctness?

## 21. Practice Exercises

### Exercise 1 — Fixed Window Partitioning

Given sensor-01 points at **09:00:10 (20)**, **09:01:10 (21)**, **09:03:10 (23)**, **09:05:10 (22)**, **09:08:10 (26)**, **09:10:10 (24)**, **09:12:10 (25)**, and **09:15:00 (27)**. Build a table of **count, min, max, avg** for the three windows **[09:00,09:05)**, **[09:05,09:10)**, and **[09:10,09:15)**, and explain which window the 09:15 point belongs to.

### Exercise 2 — Labels and Cardinality

A system has 200,000 devices, each recording temperature and humidity. The development team proposes adding a unique **requestId** per sample into the TSDB labels. Analyze the impact on cardinality and propose how to preserve requestId for tracing while keeping device queries efficient.

### Exercise 3 — Sliding Windows

Compute the average for a **10-minute** window sliding every **5 minutes** over **[09:00,09:10)**, **[09:05,09:15)**, and **[09:10,09:20)**. Explain why you cannot simply partition data into fixed buckets using **$dateTrunc** to produce all of these windows.

### Exercise 4 — Late-Arriving Data

A dashboard has finalized a 5-minute average of **20.5 °C** from two samples, 20 and 21. Ten minutes later, it receives an additional measurement of **23 °C** whose event time falls in the same window. Present the options for updating/finalizing, the new value if the late point is accepted, and how to let users know a result was revised.

### Exercise 5 — Uneven Samples

A device measures 20 °C at 09:00 and 30 °C at 09:09, with no other samples. Compare the **sample average** against the **time-weighted average** assuming the value holds constant from the first reading until the next. State the conditions required before interpreting the average as the “actual average temperature over 10 minutes.”

### Exercise 6 — Counters and Resets

A service has a counter sequence **1000 → 1060 → 1120 → 10 → 70** across minutes. Explain the difference between total counter value, request rate, average of counter points, and a reset-aware rate calculation. Propose a PromQL query to compute total rate per service.

### Exercise 7 — Proper Downsampling

A 1-minute bucket has **count = 2, sum = 20**; the next bucket has **count = 8, sum = 160**. Compute the combined 2-minute average and explain why taking the simple average of the two avg values is incorrect.

### Exercise 8 — Production System Design

A factory has 10,000 sensors recording every 5 seconds. A dashboard needs detailed views of the last 24 hours and hourly average trends for the past 2 years. Propose:

- Time field, metadata, and measurement fields.
- Detailed read path versus historical read path.
- Raw retention plan, rollups, merge rules, and storage.
- Handling offline devices, retries, and late arrivals.
- Metrics to monitor as series count, write volume, and query latency grow.

When working through these exercises, follow the chain **timestamp → series-identifying labels → measured value → window range and type → aggregation function → missing/late data → verifiable result**. This mindset enables a NoSQL model specialized for time series to answer business questions accurately while keeping costs under control as data grows continuously.

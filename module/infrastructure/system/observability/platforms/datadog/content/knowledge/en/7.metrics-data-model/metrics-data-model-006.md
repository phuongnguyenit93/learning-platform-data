# Units, metadata, and metric meaning

A graph named "latency" with a value of 250 is still not enough to take action. You need to know whether it is 250 milliseconds or seconds, a single request or an average across many requests, measured on the application side or the client side, and whether retry time is included.

Units and metadata help describe a metric, while the measurement contract explains the meaning of the numbers. All three elements must align with the emission source and the query. If they diverge, a dashboard may look clean while alert thresholds or operational conclusions repeatedly miss the mark.

## 1. Read a metric in one complete sentence

Instead of saying:

```text
The metric has a value of 250.
```

describe it as:

```text
Server-side processing time of completed registration requests,
recorded in milliseconds, in production, within the selected query scope.
```

Then add the aggregation: average, maximum, percentile, or another calculation.

A complete sentence must answer:

| Component | Question |
|---|---|
| Quantity | What is being measured? |
| Unit | What scale does the number use? |
| Subject | Which request, host, queue, or service? |
| Point in time or interval | When was it measured and how long does it span? |
| Scope | Which environment, version, or source? |
| Aggregation | How are multiple samples combined? |
| Limits | What is excluded from the measurement? |

The metric name is only a clue, not a substitute for this full description.

## 2. Metadata in Datadog

Metadata can include description, type, primary unit, denominator unit, short name, related integration, and StatsD interval when applicable. The metadata API distinguishes `unit` from `per_unit`, such as byte and second for bytes per second. [Get Metric Metadata](https://docs.datadoghq.com/api/latest/metrics/get-metric-metadata/)

| Field | Role |
|---|---|
| description | Describes the quantity and necessary context |
| type | How the metric is represented, such as gauge or rate |
| unit | Primary unit of the value |
| per_unit | Denominator unit when present |
| short_name | Concise readable name |
| integration | Integration source when corresponding info exists |
| statsd_interval | StatsD flush interval when applicable |

Not every field has a value for every metric. A missing description does not prove the numbers are wrong, yet it forces users to gather additional evidence for its meaning.

### 2.1. Metadata differs from tags

- Metadata describes the kind of quantity of the metric.
- Tags classify the source or scope of data series.
- Timestamps identify the time of the measurement point.
- Values are the numbers emitted and processed.

Adding a tag `unit:ms` does not automatically convert a value from seconds to milliseconds. Similarly, `env:production` does not explain whether a metric measures a count or a rate.

### 2.2. Metadata does not change instrumentation

A description saying "end-to-end duration" does not make source code start measuring earlier. If the application only times one query, metadata must accurately describe that scope.

You must cross-check against where and how the measurement is produced.

## 3. Raw value, source unit, and display unit

Suppose a source sends:

```text
Value: 0.25
Source unit: second
```

A UI might present:

```text
250 ms
```

Two ways to describe the same quantity.

Datadog uses unit metadata to format values onto human-readable scales on graphs or widgets. If there is no unit, the UI may use generic magnitude notation. [Metrics Units](https://docs.datadoghq.com/metrics/units/)

### 3.1. Formatting is not fixing the source

If the raw value 0.25 is truly seconds, yet you declare `unit` as millisecond, you are describing 0.25 milliseconds instead of 250 milliseconds.

Changing the unit label does not prove the data was multiplied by 1000 at the source.

Keep separate:

1. In which unit is the value emitted?
2. Which unit does metadata declare?
3. Does the query multiply or divide anything?
4. Is the widget auto-scaling or applying a unit override?

### 3.2. Conversion can happen twice

For example:

- The application already converted seconds to milliseconds.
- The query multiplies by 1000 again.
- The widget still says milliseconds.

The result is 1000 times larger than reality.

The reverse can also happen when both the collector and query divide. Trace the conversion steps instead of tweaking labels until the number looks plausible.

## 4. Easily confused unit groups

### 4.1. Seconds, milliseconds, microseconds

```text
1 second = 1000 milliseconds
1 millisecond = 1000 microseconds
```

For example:

| Value | Equivalent |
|---:|---:|
| 0.2 seconds | 200 milliseconds |
| 2 milliseconds | 2000 microseconds |
| 500 microseconds | 0.5 milliseconds |

Getting the time scale wrong can cause a 300 ms threshold to be interpreted as 300 seconds or 0.3 ms.

Do not pick a scale based on pretty digit counts. Choose a consistent source unit and let presentation serve the reader.

### 4.2. Bytes and bits

```text
1 byte = 8 bits
```

One network source may use bits/second while another uses bytes/second. Before comparing two graphs, normalize to the same quantity and unit.

A factor-of-8 difference is a clue about units, not conclusive proof that one source is mismeasuring.

### 4.3. Decimal and binary scales

```text
1 MB = 1,000,000 bytes
1 MiB = 1,048,576 bytes
```

For example, 100 MiB equals 104,857,600 bytes, which is also 104.8576 MB on the decimal scale.

When comparing OS tools and dashboards, check the actual units of both. Do not rely on the word "mega" alone to conclude they must match identically.

The examples above show unit relationships, not a guarantee that every widget uses the same display prefix rule.

### 4.4. Fraction and percent

```text
0.025 as a fraction = 2.5%
```

This is a ratio, distinct from a count of 0.025 or a rate.

If a query returns an untransformed fraction, a threshold of 0.02 corresponds to 2%. If the query multiplies by 100, the threshold must be understood on the new scale.

Inspect the calculation and how monitor thresholds are entered rather than inferring solely from a percent sign on a widget.

## 5. Unit and type are two independent dimensions

| Quantity | Potentially suitable type by meaning | Unit |
|---|---|---|
| Waiting jobs | Gauge | Job or item |
| Jobs completed in interval | Count | Job |
| Completion rate | Rate or collector-processed rate value | Job/second |
| A temperature state | Gauge | Temperature unit |
| Processing time distribution | Distribution or suitable measurement type | Second or millisecond |

Setting unit to `request` does not turn a gauge into a count. Setting `per_unit` to `second` does not automatically compute the delta of a cumulative counter.

Submission method and type partially govern aggregation behavior. Modifiers like `as_count` or `as_rate` have meaning according to the corresponding type and metadata. [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/)

### One number with the same unit can still mean different things

"Number of requests" can mean:

- In-flight requests.
- Newly received requests in the interval.
- Total requests since startup.
- Completed requests.

Sharing the unit `request` does not make these four quantities equivalent.

## 6. Metric descriptions need sufficient semantics

A description containing only "request latency" usually lacks what investigators need.

A better description should clarify:

- Where measurement starts and ends.
- Whether queue wait time is included.
- Whether retries are included.
- Whether failed requests are recorded.
- Which side measures: client, proxy, or application.
- Source unit.
- Important tags and applicable scope.
- Behavior during inactivity.

Example description proposed by this lesson:

```text
Server-side processing time from when the handler receives a registration request
until returning the response, including synchronous dependency wait time.
Records both successful and failed requests in seconds.
Excludes network time from browser to server.
```

This description prevents directly comparing against a browser-side measurement and concluding one of the two sources is broken.

### 6.1. Short names must preserve meaning

A readable `short_name` is helpful, yet should not strip away necessary units or scope. "Latency" across multiple widgets easily causes confusion if one widget measures an API and another measures a query.

Dashboard titles should add scope, such as service, percentile, and display unit.

## 7. Finding and reading metadata in the UI

Metrics Catalog lets you search metrics, inspect metadata, tags, sources, and resources using the metric per your environment's capabilities. This is the right starting point to cross-check an unclear metric. [Metrics Catalog](https://docs.datadoghq.com/metrics/summary/)

Recommended workflow:

1. Find the exact metric name.
2. Inspect type, description, and unit.
3. Inspect actual tags.
4. Identify the integration source or emission code when available.
5. Open a minimal query.
6. Verify values, units, and scope.
7. Check dependent dashboards or monitors before editing metadata.

For integration metrics, the Data Collected documentation may state the unit via "Shown as". Use that information as a clue and cross-check with live data.

### 7.1. A sample metadata object to read

Hypothetical example for a lab gauge measuring the duration of a probe in seconds:

```json
{
  "description": "Duration of the most recent lab probe, in seconds.",
  "short_name": "lab probe duration",
  "type": "gauge",
  "unit": "second"
}
```

This is an illustrative object, not a request to edit a production metric. The description "most recent" aligns with gauge; it does not claim to store the entire distribution of requests.

## 8. Query scope also changes meaning

Even when metadata is accurate, a query can still answer a different question.

### 8.1. Aggregation across sources

Average CPU across multiple hosts is not the CPU of a specific host. If hosts have different capacities, consider the question when picking how to combine them.

### 8.2. Aggregation over time

A one-hour average value can hide a short spike. The unit remains percent or seconds, yet the meaning has become an interval aggregate.

### 8.3. Percentiles

A unit of seconds does not turn an average into p95. To speak about percentiles, you need the appropriate data type and calculation.

Do not average p95s across multiple groups and treat it as the p95 of all requests. This is a statistical issue that cannot be fixed by a unit label.

### 8.4. Missing data

`N/A`, a gap, and a value of 0 do not share the same meaning. Metadata does not explain why a source lacks new samples; you need to understand source and query behavior.

## 9. Scenario: two replicas emit two units

Suppose the same metric `learning.registration.duration` is emitted as follows:

| Replica | Value | Source meaning |
|---|---:|---|
| A | 0.24 | Seconds |
| B | 240 | Milliseconds |

Both values describe the same duration yet are not on the same numeric scale.

If shared metadata declares `second`, B's data will be read as 240 seconds. If switched to `millisecond`, A's data will be read as 0.24 ms.

One metadata entry for the same metric name cannot resolve two conflicting source contracts.

### Recommended resolution steps

1. Confirm the actual unit at each source.
2. Choose one unified source unit.
3. Fix the emitter or collector according to the source of truth.
4. Record the timestamp when the new contract takes effect.
5. Evaluate whether a new metric name is needed to keep history clear.
6. Update related queries and monitors.
7. Emit known test samples and verify both replicas.

Do not simply divide the entire query by 1000, because source A was already accurate in seconds.

## 10. Changing metadata is a shared change

Datadog allows editing metadata via UI or API given appropriate permissions. The metadata edit API includes fields such as `description`, `unit`, `per_unit`, and `type`. [Edit Metric Metadata](https://docs.datadoghq.com/api/latest/metrics/edit-metric-metadata/)

Distinguish two cases:

### 10.1. Data is right, description is wrong

For example, the source always emits bytes, yet metadata has no `unit` declared. You may want to update metadata after confirming the contract.

You should still check charts using unit overrides or custom formulas to avoid double conversion.

### 10.2. Data is wrong or inconsistent

If the source uses the wrong scale or two sources use different units, fix the source and data plan. Editing the description does not fix numbers already sent.

If changing `type`, the impact also extends to how queries and monitors evaluate. Do not treat it as a mere text edit.

### 10.3. Submission interval is not an aesthetic option

Interval metadata can relate to how rate data is interpreted per submission mechanism. Do not alter an interval just to give a graph a desired shape.

Verify the actual interval from the source or collector and check behavior after changes.

## 11. Use dimensional analysis

Dimensional analysis checks whether the arithmetic produces the right unit for the question.

| Calculation | Result unit |
|---|---|
| Error count / total requests in same scope | Dimensionless ratio |
| Bytes / second | Data throughput |
| Total processing time / request count | Time per request |
| Jobs / second | Processing rate |
| Waiting jobs / steady processing rate | Estimated time, with stated assumptions |

The final example is not automatically an accurate forecast: processing rate can vary, new jobs continue arriving, and job sizes differ. Correct units are a necessary condition, not sufficient for a valid model.

### Calculations that look valid yet miss the target

- Adding two metrics both in seconds that measure two different sets of requests and calling it end-to-end latency.
- Dividing production errors by total requests across all environments.
- Summing backlogs measured by three collectors from the same queue.
- Dividing a value that is already requests/second by the time interval again.

Check both dimensional units and source scope.

## 12. A handoff-ready metric contract

Proposed template:

```text
Metric name:
Business or technical quantity:
Source and measurement location:
Original unit:
Type and submission path:
Submission interval:
Measurement start / end points:
Included / excluded subjects:
Tags and scope:
Behavior during inactivity:
Behavior when source is lost:
Meaningful aggregations:
Metadata and owner:
Related dashboards / monitors:
```

A complete contract does not need to be long, yet must enable someone new to explain a value without guessing.

This documentation can live near the emission source or configuration source so it stays updated alongside changes. Metadata in Datadog should align with that contract.

## 13. Exercise: inspecting a metric

### Step 1: Pick an assigned metric

Prefer a metric whose source and test values can be verified. Do not alter production metric metadata just for the exercise.

### Step 2: Record current metadata

Record `description`, `type`, `unit`, and `per_unit` when present, along with the associated source.

### Step 3: Cross-check the source

Find where the metric is emitted or the official integration description. Identify snapshot, delta, cumulative, or distribution sample.

### Step 4: Calculate a known example

For example, a test operation takes 0.2 seconds. Record the expected source value and how it may display.

If exact duration cannot be controlled, use provided test data rather than guessing from operator perception.

### Step 5: Inspect the query

Record filters, aggregations, formulas, and unit overrides. Determine whether double conversion or mixed sources occur.

### Step 6: Propose a fix

Categorize fixes at metadata, emission source, collector, or query. State impact on history and dependent resources.

### Step 7: Verify within the assigned scope

After the change, inspect new samples and record evidence. Do not claim the source is fixed if you only changed a label on one widget.

## 14. Knowledge self-check

1. What information does a value of 250 need before it can be interpreted?
2. What three distinct responsibilities do unit, type, and tags have?
3. How can 0.25 seconds display as 250 ms?
4. Why does changing `unit` not automatically fix a source emitting the wrong scale?
5. By what factor do bytes and bits differ?
6. What percentage does a fraction of 0.025 correspond to?
7. Why cannot two replicas emitting different units be fixed by a single shared metadata entry?
8. How should a good description specify measurement start and end points?
9. Why can a query with the right unit still be wrong in scope?
10. What should be checked before editing metadata of a metric used by multiple monitors?

A metric is meaningful when its value, unit, source, and aggregation consistently describe the same quantity. Metadata communicates that contract; verifying the source and query ensures the contract is actually upheld.
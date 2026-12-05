# Reading converted metric names, labels, units, and suffixes

A timer named `http.server.requests` in Micrometer usually does not appear under that exact name in Prometheus. You may encounter series such as `http_server_requests_seconds_count`, `http_server_requests_seconds_sum`, or `http_server_requests_seconds_bucket`. They stem from the same source measurement yet carry distinct meanings.

In Spring Boot Actuator, understanding this conversion helps you locate the right data, write accurate queries, and avoid mistaking a total duration sum for average latency. This skill is also vital when diagnosing empty dashboards, controlling series count, or protecting information exposed via metrics endpoints.

This lesson uses naming and structures common to the Micrometer Prometheus registry. `_bucket` examples focus on **classic histograms**. Registry versions, exposition formats, configuration, and collection pipelines can influence final names; actual output is always the source of truth.

## 1. Three naming layers to distinguish

A metric passes through at least three layers:

```text
Meter name and tags in Micrometer
          |
          v
Name and labels exported by the Prometheus registry
          |
          v
Series stored by Prometheus after adding or rewriting target labels
```

Example:

| Layer | Illustrative form |
|---|---|
| In-app meter | `http.server.requests`, tags `method=GET`, `uri=/orders/{id}` |
| Registry export data | `http_server_requests_seconds_count{method="GET",uri="/orders/{id}",...}` |
| Series in Prometheus | May add `job="orders-api"`, `instance="10.0.1.7:8080"`, and labels from discovery or relabeling |

`...` in the table denotes omitted labels for readability, not valid data syntax to copy verbatim.

The `/actuator/metrics` endpoint works with Micrometer meter names. The `/actuator/prometheus` endpoint returns the format exported by the Prometheus registry. Thus, to inspect the HTTP meter in Actuator, you normally use:

```text
/actuator/metrics/http.server.requests
```

Do not rename it to `http_server_requests_seconds_count` expecting it to act as a standalone meter in `/actuator/metrics`. Conversely, in PromQL you must use the series name stored by Prometheus, not the dotted source meter name directly.

## 2. What is in a sample line?

Consider an illustrative sample from exported output:

```text
http_server_requests_seconds_count{method="GET",uri="/orders/{id}",status="200"} 1250.0
```

Reading left to right:

| Component | Meaning |
|---|---|
| `http_server_requests_seconds_count` | Series name of the count component of the HTTP timer. |
| `method="GET"` | HTTP method for this observation set. |
| `uri="/orders/{id}"` | Templated route for this observation set. |
| `status="200"` | HTTP status code. |
| `1250.0` | Current sample value: 1,250 recordings in this series. |

The format can represent counts as floating-point numbers like `1250.0`; that does not turn it into latency or an average. Always interpret values according to metric type and component.

A time series is identified by its **metric name and entire label set**. Two samples with the same name but different `status` values are two distinct series. Label order in text does not create a new series; the set of label names and values is what matters.

In Prometheus, the metric name can also be referenced via the special `__name__` label. However, in normal queries, writing the metric name directly is usually clearer.

## 3. From Micrometer names to Prometheus names

### 3.1. Normalizing separators

Micrometer encourages naming meters following its convention, typically dot-separated components:

```text
orders.created
payments.processing
jvm.memory.used
```

The Prometheus registry applies naming conventions suited to the backend. A common transformation turns dots into underscores:

```text
orders.created       -> orders_created...
payments.processing  -> payments_processing...
jvm.memory.used      -> jvm_memory_used...
```

Ellipses here indicate that units or suffixes may be appended depending on meter type. Do not treat "replace every dot with an underscore" as the entire naming algorithm.

### 3.2. Meter type affects names and series count

Starting from a source name, different meter types do not necessarily export the same final name or component count:

| Illustrative source meter | Meter type | Typical form in Prometheus |
|---|---|---|
| `orders.created` | Counter | `orders_created_total` |
| `payments.processing` | Timer | `payments_processing_seconds_count`, `_sum`, possibly `_max`, `_bucket` |
| `jvm.memory.used` | Gauge in bytes | `jvm_memory_used_bytes` |
| `process.uptime` | Time gauge | `process_uptime_seconds` |
| `orders.payload.size` | DistributionSummary with base unit `bytes` | Family `orders_payload_size_bytes...` with corresponding distribution components |

This table is a reading model, not a promise every registry exports all components. For example, `_bucket` requires an enabled histogram; `_max` may be exported as a separate gauge; `_created` may appear depending on client or configuration.

### 3.3. Do not manually add backend suffixes to source names

For an order counter, prefer a source name describing the quantity like `orders.created`. Avoid manually appending `_total` or `_seconds` just because you saw them on dashboards, unless your project's instrumentation standard explicitly intends it.

The registry handles normalizing or appending special suffixes. Adding suffixes manually does not guarantee simple string concatenation, and can produce confusing names, collisions after normalization, or differences across client versions.

Likewise, two source names differing only in separators can become identical after conversion. Do not use close names like `orders.created` and `orders_created` trying to define two independent metrics. Name source meters consistently and inspect exported data whenever adding new meters.

## 4. Units are part of the metric contract

### 4.1. Timers are typically exported in seconds

A Java application may record timers using `Duration` or various time units. The Prometheus registry typically exports timers in base unit seconds. Therefore:

```text
payments_processing_seconds_sum 12.5
```

means recorded total duration is 12.5 seconds, not 12.5 milliseconds and not 12.5 requests.

If the timer has:

```text
payments_processing_seconds_count 100
payments_processing_seconds_sum   12.5
```

then the cumulative average over that set is:

```text
12.5 seconds / 100 calls = 0.125 seconds/call = 125 ms/call
```

This only illustrates reading units. To measure average over a recent interval in Prometheus, normally divide the increase of `_sum` by the increase of `_count`, rather than dividing lifetime cumulative totals directly.

### 4.2. Do not confuse a unit suffix with every component's unit

The name `http_server_requests_seconds_count` contains the word `seconds`, yet the value of `_count` is a request count, not a number of seconds. The metric family describes a latency distribution in seconds; each suffix describes a different component of that distribution.

| Timer component | Value unit |
|---|---|
| `_count` | Number of recordings. |
| `_sum` | Accumulated seconds. |
| `_max` | Seconds, with window semantics depending on registry. |
| `_bucket` | Count of recordings in the cumulative bucket; `le` bounds are in seconds. |
| Sample with `quantile` | Seconds at the percentile threshold. |

This is why you should never guess a unit solely from the last word or the stem before `_count`.

### 4.3. Other units

Memory gauges ending in `_bytes` normally represent byte counts. If a dashboard prefers MiB, convert at display time:

```promql
jvm_memory_used_bytes / 1024 / 1024
```

For a ratio-style gauge, verify whether values live in `[0,1]` or `[0,100]` before setting a percentage unit. Words like `usage` or `ratio` give hints, while metric descriptions and instrumentation code confirm the full contract.

For custom metrics, set the proper base unit and record values consistently. Declaring `.baseUnit("bytes")` does not automatically convert passed kilobytes into bytes. If code records `10` meaning 10 KiB into a summary declaring bytes, the data is already wrong at the source.

## 5. Reading common suffixes

### 5.1. `_total`: cumulative counter

Illustrative sample:

```text
orders_created_total{channel="web"} 2400.0
```

When properly declared as a counter, it represents total events recorded over that series' lifecycle. Normally values do not decrease except on resets or data lifecycle changes.

"How many new orders per second" requires an increase rate:

```promql
rate(orders_created_total{job="orders-api"}[5m])
```

"Roughly how many orders were created in one hour" uses:

```promql
increase(orders_created_total{job="orders-api"}[1h])
```

`increase()` can return non-integer values due to window boundary extrapolation. It is not a transactional audit log for exact financial reconciliation.

Do not read the current counter value as a rate. `2400` is the cumulative total for the series, not 2,400 orders per second.

### 5.2. `_count`: observation count of a distribution

On a timer or summary:

```text
payments_processing_seconds_count{operation="authorize"} 800.0
```

means there have been 800 observations for this series. `_count` can serve throughput calculations without needing a separate HTTP counter, provided instrumentation records the exact task set you want to track.

In the standard cumulative model, `_count` increments with observations and can reset when the process or meter is recreated. Do not confuse it with concurrently executing requests.

### 5.3. `_sum`: total observed quantity

On a timer:

```text
payments_processing_seconds_sum{operation="authorize"} 64.0
```

is a total of 64 seconds across all observations in the series. It is neither the slowest request nor average latency.

On a distribution summary measuring bytes, `_sum` represents total recorded bytes. The meaning of sum depends on source unit and quantity. Do not apply "seconds" interpretation blindly to every metric ending in `_sum`.

Using `rate()` on sums must fit the data type. Timers measuring non-negative durations have cumulatively increasing sums in this model; do not assume every general metric containing `sum` is a monotonically increasing counter.

### 5.4. `_max`: maximum, requiring window awareness

When the registry exports:

```text
payments_processing_seconds_max{operation="authorize"} 1.8
```

the value 1.8 is in seconds. For Micrometer meters using time-window max, this is the maximum retained in the local window, not necessarily the peak since JVM startup.

Without sufficiently recent slow observations, max can return to 0 as window data expires. Do not apply `rate()` to a max gauge and do not use it as a count of slow requests.

### 5.5. `_bucket`: observation counts per boundary

Classic histograms produce samples like:

```text
payments_processing_seconds_bucket{operation="authorize",le="0.1"} 600.0
payments_processing_seconds_bucket{operation="authorize",le="0.3"} 760.0
payments_processing_seconds_bucket{operation="authorize",le="1.0"} 795.0
payments_processing_seconds_bucket{operation="authorize",le="+Inf"} 800.0
```

The `le` label stands for "less than or equal": at or below the boundary. Because timers use seconds:

- `le="0.1"`: at most 100 ms.
- `le="0.3"`: at most 300 ms.
- `le="1.0"`: at most 1 second.
- `le="+Inf"`: all observations in the series.

Buckets are cumulative across bounds. In the example, the 600 observations in the 100 ms bucket are already included in the 300 ms bucket. Do not add 600, 760, 795, and 800 to find total requests.

To find observations falling above 100 ms up to 300 ms in the same snapshot, subtract:

```text
760 - 600 = 160
```

To inspect distributions over a time window, use the increase of each bucket over that window. Do not take a process-lifetime cumulative counter to describe traffic over just the last five minutes.

### 5.6. `_created`: creation timestamp, if exported

Some clients or formats export an additional series related to counter or histogram creation time. If you see a `_created` suffix, do not read it as a count of newly created objects. It typically conveys series creation timestamp per the corresponding format specification.

This component does not always appear. Its presence depends on client, registry, format, and configuration. Never include `_created` in sums alongside `_total` or `_count`.

## 6. Labels are analysis dimensions, not decoration

### 6.1. From Micrometer tags to Prometheus labels

Example creating a source counter:

```java
Counter.builder("orders.created")
        .description("Number of created orders")
        .tag("channel", "web")
        .tag("result", "success")
        .register(meterRegistry)
        .increment();
```

Common sample form:

```text
orders_created_total{channel="web",result="success"} 1.0
```

Tag keys may be normalized per registry conventions. Avoid relying on tag keys with special punctuation or unpredictable casing; use clear, consistent keys and verify exported labels. Label values are strings, so `status="200"` is not a numeric field you can sum directly.

### 6.2. Target labels may not come from the application

Prometheus commonly adds labels such as `job` and `instance` during scraping. Discovery, relabeling, or deployment platforms may also add `cluster`, `namespace`, `pod`, and others.

Therefore:

- Not seeing `job` in raw `/actuator/prometheus` output does not mean scraping failed.
- `job` does not automatically equal `spring.application.name`.
- `instance` is not necessarily a pod name; it may be a target address or relabeled value.
- Final labels on the backend may be renamed or dropped relative to application output.

If you need a shared application label, configure an appropriately named common tag while guarding against conflicts with collector-added labels. Never use the same label name for two conflicting meanings.

### 6.3. Templated URIs and cardinality

These two values carry vastly different costs and semantics:

```text
uri="/orders/{id}"
uri="/orders/843927"
```

The first is a route template with a bounded value set. The second can spawn a new series per order if used directly as a label. Even a clean metric name can explode series counts if a label has unbounded values.

Never put user IDs, request IDs, access tokens, email addresses, or URLs containing private data into labels. Beyond storage cost, metrics endpoints can turn into data leaks. Use logs or traces with proper governance when per-request tracking is needed.

### 6.4. Same metric name requires a consistent label contract

For custom metrics, keep a uniform set of label keys across series belonging to the same metric family. Avoid registering `orders.created` sometimes with only `channel` and other times with `channel` and `campaign` without a unified design.

Different registry and client versions handle this differently, including rejecting registration. The safe approach is designing a clear label schema, bounded value sets, and verifying exported metrics after deployment.

## 7. Two special labels in distribution data

### 7.1. `le` belongs to classic histograms

`le` is a bucket boundary, not a business label. When aggregating classic histograms to compute percentiles, preserve `le`:

```promql
histogram_quantile(
  0.95,
  sum by (le, operation) (
    rate(payments_processing_seconds_bucket{job="payments-api"}[5m])
  )
)
```

The query sums matching buckets across instances before estimating p95. Dropping `le` discards boundary information.

Do not filter down to a single `le` value and feed it into `histogram_quantile` as a complete histogram. A single bucket only answers counts below one threshold, lacking the full distribution needed for general percentiles.

### 7.2. `quantile` belongs to directly exported percentiles

When percentiles are computed inside the application and exported in that form by the registry, you may encounter samples like:

```text
payments_processing_seconds{operation="authorize",quantile="0.95"} 0.24
```

Read this as local p95 of that observation set estimated at 0.24 seconds, or 240 ms. The `0.95` value is not latency; it marks the quantile position.

Points to remember:

- Do not apply `rate()` to percentile values.
- Do not sum p95 values across instances to form a service-wide p95.
- Do not average p95 values and relabel the result as service-wide p95.
- To aggregate distributions, use histograms with compatible buckets or another appropriately aggregable representation.

`le` and `quantile` describe two different mechanisms. One tracks counts across intervals, while the other reports an already-computed percentile threshold. Never swap `le` and `quantile` in queries as if they were interchangeable labels.

## 8. Reading metadata before guessing meaning

Exposition output can include metadata lines:

```text
# HELP jvm_memory_used_bytes The amount of used memory
# TYPE jvm_memory_used_bytes gauge
jvm_memory_used_bytes{area="heap",id="G1 Eden Space"} 2.68435456E8
```

In this example:

- `HELP` describes the quantity.
- `TYPE` declares the data type as gauge.
- The name contains `_bytes`, matching the memory description.
- `area` and `id` partition memory regions or pools.
- `E8` is scientific notation, not a new unit.

For histograms, metadata may declare the whole metric family as `histogram`, while concrete samples live under `_bucket`, `_sum`, and `_count`. For summaries, `_sum`, `_count`, and optional quantiles may appear. Merely seeing `_count` and `_sum` does not guarantee a histogram: check the metric type and buckets.

Metadata names and sample names can differ in suffixes per format conventions. This is especially common with counters and differences between Prometheus text format and OpenMetrics. Read both metadata and samples; do not jump to conclusions just because the `TYPE` line does not match a chosen sample name character for character.

Some formats also include unit metadata or dedicated end markers. Formatting differences do not automatically mean numbers are wrong. When upgrading registries or clients, verify the name, label, unit, and type contract instead of doing raw text diffs on whole responses.

## 9. From reading names to writing accurate queries

The examples below assume Prometheus stores cumulative HTTP timers under the stated names and labels. Replace `job` and filters with your system's actual values.

### 9.1. Request rate per route

```promql
sum by (uri, method) (
  rate(http_server_requests_seconds_count{job="orders-api"}[5m])
)
```

The result is in requests/second. The word `seconds` in the metric family does not make the output seconds/second, because we are taking the rate of the count component.

Running `rate()` on each series before summing handles per-instance counter resets prior to aggregation.

### 9.2. Average latency per route

```promql
sum by (uri, method) (
  rate(http_server_requests_seconds_sum{job="orders-api"}[5m])
)
/
sum by (uri, method) (
  rate(http_server_requests_seconds_count{job="orders-api"}[5m])
)
```

Units:

```text
(measured seconds / wall-clock second)
/
(requests / wall-clock second)
=
seconds / request
```

The result is average latency in seconds. To display milliseconds, multiply the whole result by 1,000 or configure unit conversion on the dashboard panel. Do not both multiply by 1,000 and leave the panel thinking input is still in seconds for a second conversion.

When there are no requests, the denominator can be 0 and the result is no longer a meaningful latency. Display a no-observations state instead of defaulting to 0 latency.

### 9.3. HTTP 5xx error ratio

```promql
sum(
  rate(http_server_requests_seconds_count{
    job="orders-api",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{job="orders-api"}[5m])
)
```

The result is a ratio in `[0,1]` when matching data exists. For percentages, multiply by 100 or set the proper dashboard format.

The metric name is not a dedicated error metric; we use the `status` label to select the error subset from the same count component. If your application's instrumentation uses different labels or non-standard HTTP status values, adjust the query contract accordingly.

### 9.4. Ratio of requests completing within 300 ms

If the histogram actually has a 300 ms bucket, e.g., exported as `le="0.3"`:

```promql
sum(
  rate(http_server_requests_seconds_bucket{
    job="orders-api",
    le="0.3"
  }[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{job="orders-api"}[5m])
)
```

Numerator and denominator must cover the same request set. If you only want successful requests, apply the success filter on both sides. String formatting of bucket boundaries can depend on client or backend normalization; always verify the actual label value before hardcoding it in a query.

If only a 500 ms bucket exists, do not use it and title the chart "ratio under 300 ms." Chart titles must match the boundary actually measured by the data.

## 10. A repeatable metric-discovery workflow

When asked to "chart the latency of the create-order endpoint," follow this order:

1. **Identify the source quantity:** HTTP timer or custom business timer? Full-request latency differs from an internal dependency call duration.
2. **Locate the meter in Actuator:** inspect source name, description, base unit, and available tags if that endpoint is permitted in the environment.
3. **Inspect Prometheus export output:** find the normalized stem, then read metadata and related samples.
4. **Verify labels:** route, method, status, and which labels come from the target rather than the app.
5. **Verify units:** seconds, bytes, counts, or ratios; inspect each suffix's meaning separately.
6. **Pick components:** `_count` for traffic, `_sum / _count` over increases for average, histograms for aggregable percentiles, `_max` for window-defined maxima.
7. **Inspect series in Prometheus:** verify labels after discovery and relabeling; do not rely solely on raw application responses.
8. **Title accurately:** state scope, unit, and window, e.g., "P95 of GET /orders/{id}, all replicas, 5m, ms."

You do not need to open every Actuator endpoint to follow this workflow. Grant only necessary observability and protect endpoints that could reveal operational details.

## 11. Diagnosing missing data or unexpected results

| Symptom | Possible cause | How to verify |
|---|---|---|
| Querying `http.server.requests` returns empty in Prometheus | Used Micrometer name instead of exported series name | Look for `http_server_requests_seconds...` family in scrape output. |
| Metric exists in Actuator, no `_bucket` | Histogram not enabled or registry does not export that format | Check distribution config, meter type, and actual metadata. |
| Using `_count` name in `/actuator/metrics` returns 404 | Confused exported component with source meter | Use Micrometer meter name and matching tags. |
| Raw response lacks `job`, yet query has `job` | Label added by Prometheus during scraping | Check target config and stored series labels. |
| Dashboard is off by a factor of a thousand | Confused seconds with milliseconds | Inspect base unit, exported name, and panel unit conversion. |
| High counter yet low rate | Large lifetime total, low recent traffic | Distinguish cumulative snapshots from windowed rates. |
| Sum exceeds expected single-request latency | Viewing total duration across many requests | Divide increase in sum by increase in count for average. |
| Max is 0 while count is non-zero | Max is windowed, count is cumulative | Check expiry, buffers, and recent traffic. |
| Every order ID spawns a series | Label uses high-cardinality value | Switch to templated routes or bounded value sets in instrumentation. |
| After registry upgrade, old queries go blank | Name, type, or label contract changed | Compare exported output and live series before editing dashboards. |

Additionally, missing series can simply mean that tag combination has never been created or observed yet. A meter created lazily on first event will not emit every `status` variant at startup.

## 12. Hands-on exercise: reading a timer family

Suppose Prometheus stored these samples at a point in time:

```text
http_server_requests_seconds_count{job="orders-api",instance="app-a:8080",method="GET",uri="/orders/{id}",status="200"} 1000
http_server_requests_seconds_sum{job="orders-api",instance="app-a:8080",method="GET",uri="/orders/{id}",status="200"} 120
http_server_requests_seconds_max{job="orders-api",instance="app-a:8080",method="GET",uri="/orders/{id}",status="200"} 0.8
http_server_requests_seconds_bucket{job="orders-api",instance="app-a:8080",method="GET",uri="/orders/{id}",status="200",le="0.3"} 950
http_server_requests_seconds_bucket{job="orders-api",instance="app-a:8080",method="GET",uri="/orders/{id}",status="200",le="+Inf"} 1000
```

You can conclude:

- The selected series covers `GET /orders/{id}` returning HTTP 200 on one instance of job `orders-api`.
- There have been 1,000 observations under count's cumulative semantics.
- Total duration is 120 seconds; the cumulative average for that set is 120 ms.
- There are 950 observations at or below 300 ms in that cumulative data.
- Current exported max is 800 ms, though you need the max window to state its exact timeframe.

You **cannot yet** conclude:

- Current throughput is 1,000 requests/second.
- The last five-minute average is definitely 120 ms.
- Exact p95 is always 300 ms solely from the single presented bucket.
- All replicas share instance A's performance.
- There are zero error requests, because the example filtered to `status="200"`.

Separating what is directly measured from what lacks evidence to infer is critical to reading metrics. Valid samples can still yield wrong conclusions if scope, units, or timing are misunderstood.

## 13. Check your understanding

**Is `orders_created_total` a gauge or a counter?**

The `_total` suffix suggests a counter by convention, while metadata and instrumentation confirm the type. For a true counter, use rate or increase when windowed numbers are needed.

**`http_server_requests_seconds_bucket{le="0.5"}` has value 900. Is that 900 seconds or 900 requests?**

It is the number of observations at or below 0.5 seconds in that cumulative bucket. The bound is in seconds; the bucket value is a count.

**Why does `_sum` divided by `_count` give latency, yet `_max` divided by `_count` cannot be used similarly?**

Sum is total duration across observations, so dividing by count gives the average. Max is a single extreme, not an additive total across observations; dividing it by count yields no meaningful average latency.

**Can you always look up the `instance` label in application `.tag(...)` code to explain every instance value?**

Not necessarily. `instance` is usually attached by the collector per target and may be relabeled. Trace the label path from application to backend.

**If a metric family carries `quantile="0.99"`, can you average it across all pods to get service p99?**

No. Those are local quantile results. To compute percentiles across an aggregated request set, use aggregable distribution data such as histograms with compatible boundaries.

When reading Spring Boot Actuator data in Prometheus, always connect four elements: source meter name, exported component, label set, and unit. When all four are clear, picking queries, naming charts, and diagnosing discrepancies rests on solid evidence.

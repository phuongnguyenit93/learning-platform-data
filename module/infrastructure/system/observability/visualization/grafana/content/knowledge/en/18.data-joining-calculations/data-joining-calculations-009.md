# Aligning Timestamps and Units Before Performing Calculations

A Grafana panel reports **HTTP 5xx ratio = 8%** while another panel reports **5xx/s = 4** and **requests/s = 100**. If all three numbers refer to the same service, time, and event set, the ratio must be 4/100 = **4%**, not 8%. Yet the cause is not necessarily a division bug: the first panel may use a 1-minute window while the second uses 5 minutes; one query may filter production while the other filters staging; or the value `0.08` is being formatted as a percentage on a 0–100 scale rather than 0–1.

In observability joins and calculations, **arithmetic correctness is not enough**. Quantities must align in **timestamp, calculation window, entity scope, units, and statistical meaning** before adding, subtracting, multiplying, dividing, or comparing against thresholds.

This lesson belongs to the **Data Joining and Calculations** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches how to design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; and use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. The focus here is **aligning timestamps and normalizing units prior to calculation**, both when computing directly at the source and when combining data frames inside Grafana.

After this lesson, you will be able to:

- Distinguish **event time, ingest time, scrape time, evaluation timestamp, dashboard range, query step, calculation window, and bucket boundary**.
- Align series on the **exact timestamp and matching key set** instead of misjoining two samples merely because service names match.
- Recognize when to compute via a single source query, perform intentional resampling/bucketing, or avoid direct joining altogether.
- Distinguish **count**, **counter**, **rate/second**, **duration seconds–milliseconds–nanoseconds**, **bytes–bits**, and **0–1 / 0–100** ratios.
- Inspect the behavior of `rate`, `increase`, `count_over_time`, `histogram_quantile`, and statistical calculations as time windows change.
- Preserve clear distinctions between **valid 0, null, No data, late data, NaN, and stale samples**.
- Build a verified error-ratio/latency pipeline, attach data links to Loki/Tempo carrying accurate time bounds, and document errors and limits.

## 1. Prerequisites Before a Calculation

Every telemetry value needs a “measurement contract” covering at least:

| Component | Verification Question | Example |
| --- | --- | --- |
| **Quantity** | What does this number measure? | Total requests, requests/s, p95 latency |
| **Physical unit** | Seconds, milliseconds, bytes, requests, or %? | `0.8 seconds`, `800 ms` |
| **Value scale** | 0–1, 0–100, or absolute value? | `0.04` ratio = 4% |
| **Entity/grain** | A service, pod, route, or request? | `prod/checkout` |
| **Label/key set** | Are filter dimensions consistent? | environment + service + region |
| **Timestamp** | Which point in time does the value represent? | 10:05:00 UTC |
| **Calculation window** | Over how long was it aggregated? | `rate(counter[5m])` |
| **Source and freshness** | Which data source, and is ingest/scrape lagging? | Prometheus scraped every 30 s |
| **Coverage** | Full or sampled? | Traces sampled at 10% |

Two numbers should only be joined or calculated together once the required rows in this table are verified. **Grafana does not infer these conditions from Units, colors, or panel titles.**

### 1.1. Overall Mental Model

```mermaid
flowchart TD
    A["Prometheus metrics"] --> D["Verify timestamps + labels + units"]
    B["Loki log events"] --> D
    C["Tempo traces/spans"] --> D
    D --> E{"Same grain and time semantics?"}
    E -->|No| F["Normalize at source / bucket / resample / drilldown"]
    E -->|Yes| G["Select key by service + Time/ID"]
    F --> G
    G --> H["Check sample counts, nulls, units, scale"]
    H --> I["Calculate: rate/ratio/delta/latency"]
    I --> J["Units, thresholds, labels, and dashboard"]
```

Suppose two fields are both named “Latency,” yet one holds duration `0.9` **seconds** and the other holds `900` **milliseconds**. Computing `0.9 / 900` without unit conversion yields `0.001`, a misleading comparison ratio; in reality the two durations are equal.

### 1.2. Same Timestamp Does Not Guarantee Same Semantics

A point at 10:05 could be:

- `rate(...[5m])`: estimated rate over samples in the window immediately preceding 10:05.
- `increase(...[1h])`: counter increase over roughly one hour before the evaluation point.
- `histogram_quantile(0.95, rate(bucket[5m]))`: estimated p95 from a distribution over a ~5-minute window.
- A log line with event time 10:05 ingested at 10:06.
- A trace starting at 10:05, finishing later, and recorded only after sampling.

Joining values sharing `Time=10:05` **does not convert them into the same measurement**. Preserve both **window and unit** context.

## 2. Seven Time Concepts to Keep Separate

### 2.1. Dashboard Time Range (From–To)

The interval on the time picker, e.g., **10:00–10:30 UTC**, is the span the responder wants to view. Range queries typically evaluate multiple points across this span. With relative ranges like “Last 30 minutes,” reopening an hour later shifts the bounds; when sharing past incidents, capture **absolute From–To bounds with timezone**.

### 2.2. Evaluation Timestamp

The instant at which an expression is evaluated, e.g., 10:05:00 UTC. In a Prometheus range query, each point has an evaluation timestamp. `rate(counter[5m])` at 10:05 looks backward over eligible samples before that timestamp; the resulting value is stamped at the **evaluation timestamp**, rather than claiming all requests occurred at second 10:05:00.

### 2.3. Query Step / Resolution

**Step** is the spacing between consecutive evaluation points in a range query, e.g., 15 s or 1 min. It depends on dashboard time range, panel width, Max data points, Min interval/Min step, and data source settings. Changing step returns more or fewer points; **step is not automatically the rate window length**.

### 2.4. Scrape Interval

Prometheus scrapes a target periodically, e.g., every **30 s**. Counter rates need enough samples to estimate growth over time. A window too short relative to scrape cadence, or missed scrapes, can leave `rate` empty or spiky.

### 2.5. Calculation Window

The historical span over which a metric is computed, such as `[5m]` in `rate` or `count_over_time`. It **does not necessarily equal** dashboard range or step. For example, a dashboard may display 24 hours while `rate` computes a 5-minute sliding window at every timestamp.

### 2.6. Time Bucket

The interval grouping events in SQL, Loki, or rollup sources, e.g., per minute 10:00:00–10:00:59.999... . Two sources may define **bucket boundaries**, timezones, or “stamp at bucket start vs. bucket end” differently. To join on bucket time, unify definitions first.

### 2.7. Event, Scrape, and Ingest Times

| Time Type | Meaning | Example |
| --- | --- | --- |
| **Event time** | When the event happened or was stamped by the app | Timeout logged at 10:05:02 |
| **Scrape/collection time** | When a collector reads the metric | Prometheus scrapes counter at 10:05:30 |
| **Ingest time** | When data arrives at and is accepted by the backend | Loki ingests log at 10:06:15 |
| **Evaluation time** | When a query computes the result | PromQL evaluates at 10:07:00 |
| **Display time** | GUI axis/time presentation | Dashboard renders in viewer's timezone |

If logs arrive late, querying an earlier window again later can yield different numbers once ingestion catches up. This is not automatically “Grafana miscalculating”; first verify whether **queries use event timestamp or ingest time** and check pipeline limits.

## 3. Concrete Example: Why Joining Solely on Time Can Fail

Suppose Query A measures request rate and Query B measures 5xx rate across services:

**Query A**

| Time UTC | service | requests/s |
| --- | --- | ---: |
| 10:05:00 | checkout | 120 |
| 10:05:00 | inventory | 80 |
| 10:06:00 | checkout | 100 |
| 10:06:00 | inventory | 90 |

**Query B**

| Time UTC | service | errors/s |
| --- | --- | ---: |
| 10:05:00 | checkout | 6 |
| 10:05:00 | inventory | 2 |
| 10:06:00 | checkout | 3 |
| 10:06:00 | inventory | 9 |

The exact key for each point is **`(service, Time)`** within a fixed environment/cluster scope. Joining solely on `Time` yields two rows from A and two rows from B at each timestamp; a relational many-to-many join creates **2 × 2 = 4 pairs** per timestamp, cross-mixing checkout and inventory.

| Timestamp | service | requests/s | errors/s | Right Ratio |
| --- | --- | ---: | ---: | ---: |
| 10:05 | checkout | 120 | 6 | 5% |
| 10:05 | inventory | 80 | 2 | 2.5% |
| 10:06 | checkout | 100 | 3 | 3% |
| 10:06 | inventory | 90 | 9 | 10% |

Thus, “aligning Time” is **necessary but insufficient**. With multiple series, both sides must also match **entity labels/keys**. For a current-state table (one value/service), use **Instant queries** and Join by service after fixing scope and evaluation time.

## 4. Timestamp Offset: Same Service Still Fails to Join

Suppose both queries measure checkout, but their evaluation timestamps differ.

| Query A — requests/s | Value | Query B — errors/s | Value |
| --- | ---: | --- | ---: |
| 10:00:00 | 100 | 10:00:30 | 5 |
| 10:01:00 | 120 | 10:01:30 | 6 |
| 10:02:00 | 80 | 10:02:30 | 2 |

Joining on **exact Time equality** matches zero pairs. Switching to Join by `service` while retaining all timestamps leaves multiple rows per service on each side, multiplying rows or pairing different timestamps.

### 4.1. Handling Options

| Approach | When Appropriate | Risk to Document |
| --- | --- | --- |
| Compute A/B together in **PromQL** | Two counters in the same Prometheus, same evaluation time | Label vector matching must be accurate |
| Configure identical query range/step | Two queries on the same source and evaluation mode | A series can still miss samples |
| Group into **identical time buckets** at source | Logs/SQL events needing per-minute correlation | Bucket origin/timezone and late-data policy |
| **Resample** with supported functions | Two series with differing timestamps needing a shared grid | Fill/upsampling can fabricate interpolated points |
| **Instant** and join by ID/labels | Current-state snapshot table | Must verify freshness of each metric |
| Do not join; use two panels and links | No reliable way to align timestamps | Do not compute ratios across independent values |

**There is no universal “shift 30 seconds” rule valid for all data.** Shifting or interpolating requires knowing whether events are stamped at interval start or end, lag characteristics, and statistical meaning. In particular, relabeling a point's timestamp cannot replace aggregating raw events into matching windows.

### 4.2. Resampling Does Not Create Source Telemetry

You can use **Grafana server-side Expressions Resample** to place series onto common grid timestamps where Math/Reduce/Resample are supported. Fill choices like carrying the last value or interpolating (where offered) can aid comparison, yet:

- Interpolated values **are not real source samples**.
- Carrying old values forward can hide intervals when collectors were down.
- Interpolating rates across outages creates an illusion of continuous traffic despite zero observations.
- Counters must be processed with counter-aware logic; never interpolate raw counter numbers to derive rates without verification.

For critical error ratios, computing in the **same data source and evaluation time** carries far less alignment risk than joining two independent queries with offset timestamps.

### 4.3. Sample Freshness Matters More Than Displayed Timestamp

A Stat using **Last not null** can pick a 10:00 sample even when the time picker extends to 10:15. At 10:15, that is the **last value available in the range**, not necessarily the current value. Placing it next to another Stat whose sample is from 10:15 and subtracting them misleads on-call responders.

Verify last sample age, scrape status, and freshness before comparing. Dashboard time variables or No value formatters cannot fix a source that stopped recording.

## 5. Normalize Units Before Every Calculation

Even with matching timestamps and services, differing units still corrupt calculations. In dashboards, separate the **actual unit of query output** from **Unit/Decimals used purely for display**.

### 5.1. Common Unit Conversion Reference

| Raw Value | Quantity | Right Conversion | Common Mistake |
| --- | --- | --- | --- |
| `1.2 s` | Duration | `1.2 × 1000 = 1200 ms` | Reading 1.2 as milliseconds |
| `750 ms` | Duration | `750 / 1000 = 0.75 s` | Comparing directly to a 1-second threshold without dividing |
| `250000000 ns` | Duration | `250000000 / 10^9 = 0.25 s` | Dividing by `10^6` when converting ns → s |
| `4 req/s` | Rate | Over 5 minutes estimates ~1200 requests **if average rate holds** | Equating 4 req/s with 4 requests |
| `600 requests / 5m` | Windowed count | `600 / 300 = 2 req/s` if count and window match | Dividing 600 by 5 instead of 300 seconds |
| `0.075` | 0–1 ratio | `0.075 × 100 = 7.5%` | Displaying `0.075%` |
| `7.5` | 0–100 percent | `7.5 / 100 = 0.075` | Treating as 750% under a 0–1 unit |
| `1024 bytes` | Size | `1024 × 8 = 8192 bits` | Comparing bytes/s directly against bits/s |
| `8 MiB` | Binary size | `8 × 2^20 bytes` | Confusing MiB with MB (`10^6` bytes) |
| `1,000,000 µs` | Duration | `1,000,000 / 10^6 = 1 s` | Mistaking microseconds for milliseconds |

Numbers in this table are for unit practice. On real data, never guess units from numeric magnitude: inspect **metric names, instrumentation docs, field metadata, and raw queries**.

### 5.2. Dimensional Analysis: Which Operations Make Sense?

Useful rules:

\[
\frac{\text{errors}/\text{s}}{\text{requests}/\text{s}}
=\frac{\text{errors}}{\text{requests}}
\quad\text{(ratio, if from the same event set)}.
\]

\[
\frac{\text{requests}}{\text{s}}\times\text{s}
=\text{requests}
\quad\text{(when rate appropriately represents the interval)}.
\]

\[
\frac{\text{bytes}}{\text{s}}\times 8
=\frac{\text{bits}}{\text{s}}.
\]

Meanwhile:

- **p95 milliseconds + requests/s** has no sensible operational unit.
- **Averaging p95 across services** does not produce system-wide p95.
- **Error ratio at minute 1 + error ratio at minute 2** is not the two-minute error ratio.
- **Sum of edge requests/s** in a service graph does not equal ingress requests/s when one request triggers multiple downstream calls.

Running a quick **dimensional check** before calculating catches many errors a chart would never flag.

### 5.3. Grafana Units Are Usually Presentation Only

Field Standard options offer formatters such as **seconds, milliseconds, bytes, bits, Percent (0.0–1.0), and Percent (0–100)**. They render values according to unit rules, yet changing the Unit label must never be used to repair a broken upstream formula.

Example:

```text
Query returns 0.08 (0–1 ratio)
→ Pick Percent (0.0–1.0) to display 8%
→ For ratio Gauge: Min = 0, Max = 1
→ 5% error threshold on raw scale is 0.05

Query returns 8 (already multiplied by 100)
→ Pick Percent (0–100) to display 8%
→ For percent Gauge: Min = 0, Max = 100
→ 5% error threshold on raw scale is 5
```

**Never change Unit while leaving Min/Max and thresholds untouched** after rescaling the underlying field. Depending on version, some units may format specially; always cross-check *raw values in Inspect Data* against *rendered numbers*, never treating `%` as a math operator.

## 6. Prometheus: Aligning Time via Single Queries and Shared Evaluation

When both numerator and denominator live in the same Prometheus, computing at the source with PromQL helps guarantee **a single set of evaluation timestamps**. Still, vector matching and labels must be right.

Assume counter `http_requests_total{environment,service,status}` actually exists in the lab environment.

### 6.1. Error Ratio Computed in One PromQL Expression

```promql
sum by (environment, service) (
  rate(
    http_requests_total{
      environment="lab",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
on (environment, service)
sum by (environment, service) (
  rate(
    http_requests_total{
      environment="lab"
    }[$__rate_interval]
  )
)
```

Both sides evaluate at the exact same expression timestamps, using the same `$__rate_interval` window macro; `on(environment,service)` matches groups cleanly. Output is a **0–1** ratio when both sides exist and denominator is positive.

**Distinctions to preserve:**

- A service **lacking a 5xx series** may produce no ratio output when vectors fail to match—**not automatically 0**.
- Requests/s = 0 leaves `0/0` undefined when numerator is also 0.
- If the counter uses a different error label such as `code` instead of `status`, adjust the selector to the real metric.
- If one side filters `route` while the other does not equivalently, division mixes populations.
- If queries run across a sampling or instrumentation change, re-verify numerator/denominator definitions.

### 6.2. Shared Evaluation Time Does Not Fix Mismatched Labels

An expression where side A retains `instance` while side B has only `service` can fail to match or require different vector matching rules. The reliable way to get service-level ratios is aggregating both to the **same grain**:

```promql
sum by (service) (
  rate(http_requests_total{environment="lab",status=~"5.."}[5m])
)
/
on (service)
sum by (service) (
  rate(http_requests_total{environment="lab"}[5m])
)
```

Because environment is fixed on both sides, `on(service)` is valid here; to compare lab and prod together, keep `environment` in both `sum by` clauses and match on both labels.

Never add `group_left`/`group_right` merely to bypass a cardinality error before clarifying 1-to-1 vs. 1-to-many semantics: fix **grain and keys** first.

### 6.3. `rate` and `increase`: Rate/Second Differs from Event Count

For the same counter `http_requests_total`:

```promql
sum by (service) (
  rate(http_requests_total{environment="lab"}[5m])
)
```

returns `requests/second`, whereas:

```promql
sum by (service) (
  increase(http_requests_total{environment="lab"}[5m])
)
```

returns the **estimated counter increase over 5 minutes**. `rate` and `increase` are closely related in PromQL over the same window, yet both involve sample-interval extrapolation, counter resets, and missing samples; avoid taking a rounded Gauge rate × 300 as a blanket substitute for source-computed counter increases.

Specifically:

| Question | Usually Appropriate Query/Unit |
| --- | --- |
| What is current HTTP throughput? | `rate(counter[5m])` → requests/s |
| Roughly how many requests in 30 minutes? | `increase(counter[30m])` → requests in window |
| Error ratio over an entire range? | `increase(errors[range]) / increase(total[range])` with consistent semantics |
| Error ratio at each point on a Time series? | `rate(errors[window]) / rate(total[window])` |

A ratio computed from counter increases over **30 minutes** differs from a **5-minute** rate ratio at one point, even though both render as percentages on a dashboard.

### 6.4. `$__rate_interval` and `$__interval` Windows

In the Prometheus data source, Grafana provides built-in variables such as:

- `$__interval`: query interval determined from time range and resolution/Min interval.
- `$__rate_interval`: rate window accounting for scrape interval and plugin rules, designed to keep `rate` more stable than using `$__interval` directly.
- `$__range`, `$__range_s`: dashboard time range duration in context-appropriate formats.
- `$__from` and `$__to`: absolute dashboard bounds, formatted according to interpolation context.

Do not swap `$__rate_interval` for `$__interval` across all rate queries; zooming in can shrink `$__interval` below enough scrape samples, leaving `rate` empty or noisy. Conversely, do not switch all windows to `$__range` when wanting a **sliding rate curve over time**, because at 10:05 the window spans the entire dashboard range and smooths away fluctuations.

### 6.5. Classic Histogram: Bucket Rate and p95 in the Same Window

Example latency histogram `http_request_duration_seconds_bucket{service,le}`:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="lab"
      }[$__rate_interval]
    )
  )
)
```

If the underlying metric is in **seconds**, output `1.4` is **1.4 s**, equal to 1400 ms. Comparing against a 500 ms latency threshold requires normalizing to **0.5 s** or converting p95 to ms explicitly.

Never average per-pod p95s to obtain service p95. With classic histograms, aggregate cumulative buckets properly by `le` and needed labels before calling `histogram_quantile`. **Native histograms** have syntax and format differences; inspect your actual metric and Prometheus/Grafana behavior.

### 6.6. CPU and Network Examples: Units Can Exceed 100%

A multi-core CPU query that **sums consumed cores** can return `2.5` (meaning 2.5 cores), **not 250% utilization of one core** unless normalized against capacity. For network metric `rate(node_network_receive_bytes_total[5m])`, output is **bytes/s**; if the target panel expects bits/s, multiply by **8** before comparing against link capacity in bit/s.

CPU, memory, and network metrics reinforce the rule: **never use a percentage or bps label to guess the scale of an unverified expression**.

## 7. Aligning Windows of Metrics and Logs in Loki

Loki holds **log lines** with timestamps, while LogQL metric queries count log lines or compute log-entry rates over windows. When comparing LogQL and PromQL, align **units and calculation windows**, and remember **log counts do not automatically equal request counts**.

### 7.1. Windowed Count vs. Log Line Rate

Suppose Loki has labels `service_name` and `environment`:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="lab"} |= "timeout" [5m]
  )
)
```

This query measures **log lines containing timeout over a 5-minute window**, not requests/s. A log-line rate variant:

```logql
sum(
  rate(
    {service_name="checkout", environment="lab"} |= "timeout" [5m]
  )
)
```

In **LogQL log range aggregation**, `rate` measures **log entries/second** in the window. Do not confuse it with PromQL `rate` over **counter samples**; despite sharing “per second” units, data generation and coverage differ.

### 7.2. When Is `count_over_time` Meaningful?

Suppose an application writes 50 timeout logs in 5 minutes. The number 50 **does not automatically mean 50 timed-out HTTP requests** if one request writes multiple logs, logs are sampled, retries occur, or collectors drop events.

Comparing 50 log lines/5m against 200 requests/s:

- 50 is **log lines in the window**.
- 200 is **requests per second** averaged over its calculation window.
- Dividing `50/200` has units **seconds × log/request**, not an error ratio.

Only with a proven 1:1 mapping and matching windows can you consider computing ratios between compatible quantities.

### 7.3. Event Timestamp vs. Late-Arriving Logs

A log occurring at 10:04:58 but delivered to Loki at 10:07 can appear when re-querying the past window later. Comparing dashboard snapshots at 10:05 and 10:10 may show log count shifts caused by **late ingestion**, rather than a real change in event counts.

Document ingest lag, source timestamps, and retention in post-incident reports. Never use **Connect null values** or **No value** to fill in events that have not reached the backend yet.

## 8. Traces from Tempo: Duration, Timestamps, and Sampling

Traces carry request/span durations, yet **a trace is an individual observation**; it is not automatically a service-wide rate.

Illustrative TraceQL search:

```traceql
{ resource.service.name = "checkout" }
```

If a trace shows duration 850 ms, verify what the metric/panel you compare against measures:

- p95 of **all measured requests** in 5 minutes?
- Duration of **one sampled trace**?
- Duration of **one span inside a trace**, rather than end-to-end request?
- Duration in **ns, µs, ms, or seconds** in the API/result frame?

Both numbers can be accurate yet **cannot be subtracted directly to conclude the system got faster or slower** because grains and units differ.

### 8.1. Converting Duration Units on Export

Suppose an API returns duration in **nanoseconds**:

```text
trace duration = 950_000_000 ns
               = 950 ms
               = 0.95 s
```

Never assume every Tempo `duration` field shares the same unit: UI/plugins may convert units, and different trace/span sources use different schemas. Inspect field metadata or instrumentation docs and verify against a known trace.

### 8.2. Start Time, End Time, and Span Nesting

A trace can start at 10:00:00.000 and end at 10:00:01.200. A downstream span starts at 10:00:00.250 with duration 700 ms. Subtracting trace start from span start yields **pre-span offset latency**, not p95 or total system latency.

Spans can **overlap in time** during parallel execution. Summing all span durations can exceed end-to-end duration; computing p95 from sampled durations also differs from histogram p95 over all requests.

### 8.3. Open Traces Instead of Forcing Metrics onto Every Span

An effective Grafana workflow:

1. Spot an anomalous error ratio or p95 Time series around 10:05–10:10.
2. Use Explore Loki to find logs for the same service/environment/time range.
3. If logs carry a valid `trace_id`, follow a data link to Tempo with matching UID/tenant.
4. Inspect span durations, statuses, and hypothesized causal chain on the **specific trace**.
5. Return to aggregated metrics before concluding blast radius across all requests.

Do not join a service's p95 onto every Tempo span and call it span duration. Cross-signal correlation works better **via context-preserving drilldown**.

## 9. Aligning Time Buckets from SQL and Tabular Sources

SQL can return events at arbitrary timestamps; to join with per-minute metrics, first define **bucket start**, timezone, bucket length, and output quantity. A dashboard Time variable or `Time` data type does not automatically aggregate events into per-minute buckets.

### 9.1. Same Window Size, Different Bucket Origin

Suppose two systems aggregate events every minute with offset boundaries:

| Source A: UTC bucket start | Covered Interval | Source B: UTC bucket start | Covered Interval |
| --- | --- | --- | --- |
| 10:00:00 | 10:00:00–10:00:59.999… | 10:00:30 | 10:00:30–10:01:29.999… |
| 10:01:00 | 10:01:00–10:01:59.999… | 10:01:30 | 10:01:30–10:02:29.999… |

Both series have `interval = 1m`, yet **different bucket origins**; equality joins on timestamp return empty. Rounding to the same minute after aggregation pairs **two genuinely different intervals**—you cannot accurately reconstruct misaligned pre-aggregated data.

**Right approach:** unify origin and timezone **before aggregating**, or re-read raw events to re-bucket.

### 9.2. PostgreSQL SQL Example with Time Buckets

Suppose table `request_events` has a timezone-aware `event_time` column alongside `service` and `http_status`. To count requests/5xx per service in UTC minutes aligned to a unified origin, an illustrative PostgreSQL query (using `date_bin` where supported by the version) is:

```sql
SELECT
  date_bin(
    INTERVAL '1 minute',
    event_time,
    TIMESTAMPTZ '1970-01-01 00:00:00+00'
  ) AS bucket_start,
  service,
  COUNT(*) AS requests_in_bucket,
  COUNT(*) FILTER (WHERE http_status BETWEEN 500 AND 599)
    AS errors_in_bucket
FROM request_events
WHERE event_time >= TIMESTAMPTZ '2026-12-01 10:00:00+00'
  AND event_time <  TIMESTAMPTZ '2026-12-01 10:30:00+00'
  AND environment = 'lab'
GROUP BY bucket_start, service
ORDER BY bucket_start, service;
```

This SQL is **illustrative**: tables and columns must exist, `date_bin` depends on PostgreSQL version, and other databases use different functions. Filtering with half-open bounds **[from, to)** avoids double-counting events on boundaries when stitching adjacent ranges.

`requests_in_bucket` is **requests per minute**, not requests/s. To convert to average rate over a complete bucket:

\[
\operatorname{requests\_per\_second}
=\frac{\operatorname{requests\_in\_bucket}}{60}.
\]

For ratios, the natural expression is:

\[
\operatorname{error\_ratio\_bucket}
=\frac{\operatorname{errors\_in\_bucket}}{\operatorname{requests\_in\_bucket}}
\quad\text{if denominator}>0.
\]

No need to divide both counts by 60 prior to taking the ratio; the seconds units cancel within the same bucket. However, dividing SQL `requests_in_bucket` by Prometheus `requests_per_sec` is **not** a valid error ratio.

### 9.3. Grafana SQL Macros Do Not Automatically Fix Timezones/Buckets

Some SQL data source plugins offer macros like `$__timeFilter(column)` and `$__timeGroup(column,'1m')` or variants. These helpers substitute time conditions per plugin, yet:

- Exact syntax and output types **depend on database/plugin**.
- Using the same macro name does not guarantee all queries use the **same bucket origin**.
- Input columns can be timestamps, epoch seconds, or milliseconds; verify the data type.
- Calling a column `Time` in a Table does not prove it is normalized to UTC.
- Daylight saving time and offsets can shift “local-day” buckets relative to UTC buckets.

To prevent post-provisioning bugs, standardize timestamp and bucket conventions in the source or query, then verify directly in the final data frame.

### 9.4. Beware Late Events and Bucket Updates

If a 10:03 log/event arrives in the database at 10:08, a report run at 10:04 **misses the event** despite identical bucket start times. For daily/hourly reporting totals, enforce a pipeline-defined **late-arrival window** or watermark. Real-time dashboards should not present just-closed buckets as **100% complete** when ingestion lags by minutes.

## 10. Grafana Workflow: Query → Join → Calculation → Format

In Grafana, **Transformations** operate on data frames returned by queries. They can organize columns, join, rescale via calculations, Reduce, Sort, or Filter. However, a technically successful Join **does not prove** two columns align in time and unit.

### 10.1. Instant Service Health Table

When A and B are both Prometheus Instant queries at the same timestamp and environment:

```text
Query A:
  service, requests_per_sec
Query B:
  service, errors_per_sec
↓
Expose labels as fields (if needed)
↓
Join by field: service
↓
Add field from calculation:
  error_ratio = errors_per_sec / requests_per_sec
↓
Organize fields + Unit Percent (0–1)
↓
Table
```

Input requirements:

- Each query already aggregates to **one value/service**.
- Same environment/cluster/tenant, or logical key includes all dimensions.
- Same rate window and evaluation semantics.
- Both values carry **events/s** over the same dataset.
- Do not treat one query's Instant timestamp as proof the other query's source is fresh when scraping/ingestion breaks.

### 10.2. Minute-by-Minute Time-Series Table

When A and B are Range queries, the logical key is usually **`(service, Time)`**, not Time alone. Never Join solely on service when each query returns multiple timestamps per service; that pairs points from different timestamps.

A strategy:

1. At the source, aggregate by **service** while keeping the time series.
2. Align evaluation timestamps using the same data source/range/step or an explicitly defined resample.
3. Verify each side has at most one point per `(service, Time)`, or apply a valid rule for duplicates.
4. Promote labels to fields if needed and join at the right grain (or compute at the source if Grafana Join modes cannot express the composite key).
5. Compute the ratio from properly matched fields.
6. Check missing/null values during sample drops; never default-fill 0.

Some Grafana **Join by field** versions offer Inner/Outer modes for tabular/time series; multi-key selection can be limited. When composite keys cannot be guaranteed in the panel, **compute/join at the source**, build a canonical key, or adjust the visualization approach.

### 10.3. Field Types Are Also a Pre-Calculation Requirement

A CSV/SQL/JSON plugin may return:

| service | duration_ms | bytes_sent |
| --- | --- | --- |
| checkout | `"800"` | `"1048576"` |

Quotes denote **String** data despite looking numeric. Before division/delta:

1. Inspect Data to check Number vs. String types.
2. Use **Convert field type** if appropriate and supported in your version.
3. Confirm unparseable strings do not silently become 0.
4. Normalize durations to seconds or ms **before** addition/subtraction/thresholds.
5. Use **Organize fields/field options** for final labels and units.

If one query returns `0.8 seconds` and another returns `800 milliseconds`, convert both to the same real unit before Calculating. Renaming Display name from “seconds” to “ms” does not multiply values by 1000.

### 10.4. Server-Side Expressions vs. Transformations

| Layer | Role | Examples | Crucial Limit |
|---|---|---|---|
| **Prometheus/SQL/LogQL query** | Compute close to source data | `rate`, `increase`, SQL `GROUP BY` | Must understand source semantics/units |
| **Grafana server-side expression** | Server-side processing where supported | Math, Reduce, Resample | Requires aligned series/timestamps; never fixes source data |
| **Panel transformation** | Transform frames for visualization | Join, Convert type, Add field, Organize | Does not automatically become alert rule logic |
| **Field standard options** | Format output | Unit, Min/Max, No value | Does not alter upstream measurements/queries |

The word “Reduce” appears in both expressions and panel transformations, yet **they do not share the same execution path**. Grafana-managed alerting uses independently configured rule queries/expressions; converting milliseconds to seconds inside a panel transformation **does not update the alert formula**.

### 10.5. Transformation Order Can Strip Required Information

Good order:

```text
Join on service (aligned timestamp/window)
→ Convert calculated fields to Number
→ Convert units
→ Add field: error_ratio = errors_per_sec/requests_per_sec
→ Organize field names / Units
→ Sort descending by error_ratio
→ Limit Top N
```

Opposite pitfalls:

- Placing **Organize/Filter** to drop `Time` or `service` before Join deletes the key.
- Placing **Limit before Sort** causes Top N tables to miss high-error items.
- Taking **Mean(error_ratio)** before deciding whether weighted ratio is required.
- Applying **Reduce Last not null** before checking freshness makes stale values look current.
- Setting **No value=0** post-Join masks cases where Query B lacked data.

Step selection and order are **part of the result definition**, not merely UI polish.

## 11. Missing Data, NaN, and Zero: Do Not “Align” by Assumption

Suppose at 10:05, requests/s measures 120 while the errors/s query has no series.

| State of Data B | Division / Right Interpretation | Careful Display |
| --- | --- | --- |
| Valid measured `errors/s = 0` | `0/120 = 0%` | 0% errors in window |
| No errors/s series | Unknown whether 0 errors or missing instrumentation | “No error data” |
| Field `errors/s = null` after outer join | No matching row/measurement | “Insufficient data” |
| `requests/s = 0`, `errors/s = 0` | `0/0` undefined | “Undefined” |
| `requests/s` is NaN/Inf | Not a finite arithmetic denominator | Show error/unknown status after checking |
| Prometheus query timeout | True value in window unknown | “Query error,” never display 0% |
| Last value from 15 minutes ago | Stale value exists, no current measurement | Display data age / freshness |

### 11.1. Inner Join Can Hide Missing Data

Suppose a Table receives:

**A — requests/s:** checkout 120, inventory 80, catalog 200.

**B — errors/s:** checkout 6, inventory 2, **no catalog**.

Using **inner join** on service drops catalog. With an appropriate **outer join**, catalog stays in the table with `errors/s = null`. This aids monitoring **missing telemetry**, though outer join **does not** turn null into 0 and cannot restore a service absent from both sources.

### 11.2. Do Not Treat `or vector(0)` as a Universal Fix

In PromQL, people sometimes append `or vector(0)` to get 0 on empty results. Applied without understanding labels and semantics, it can:

- Emit a `0` series **missing required service/environment labels**.
- Turn “unknown” into “no errors.”
- Break downstream Join/label matching during division.
- Mask broken target scrapes or filters returning nothing.

Use zero fallbacks only when **business definitions and instrumentation properties** prove an absent series equates to zero, and independent telemetry-coverage checks exist.

### 11.3. Never Connect Lines Across Gaps and Call It Measured Data

Time series panels offer display options such as **Connect null values** depending on panel/version. Connecting across gaps can help visualize trends, yet **adds zero real samples**. When measuring SLOs or detecting outages, an interval lacking telemetry must be treated as **missing data**, not 0.

### 11.4. Check Freshness to Prevent Using Stale Samples

When monitoring current health, add panels/queries checking:

- `up` metric or target scrape status (if available).
- Timestamp of the newest sample per data source capabilities.
- Ingest lag of log/trace pipelines.
- Query Inspector outputs and response errors.
- Deploy, restart, and instrumentation change annotations.

A KPI may be interpreted as “current” only with **evidence of fresh data**; `Last not null` never guarantees freshness on its own.

## 12. Whole-Period Ratios: Avoid Averaging Percentages Incorrectly

Ratio calculations often fail **not because of seconds/ms units**, but due to **time aggregation level**.

Two minutes with vastly different traffic:

| Minute | Requests | 5xx errors | Error ratio |
| --- | ---: | ---: | ---: |
| 10:00–10:01 | 10 | 1 | 10% |
| 10:01–10:02 | 1000 | 20 | 2% |

Arithmetic mean of the two ratios:

\[
\frac{10\%+2\%}{2}=6\%.
\]

5xx ratio **across all requests over both minutes**:

\[
\frac{1+20}{10+1000}
=\frac{21}{1010}
\approx 2.08\%.
\]

The two results answer **different questions**. If a dashboard is titled “5xx ratio over 2 minutes,” you usually want **total 5xx / total requests** in the same window; avoid Mean of per-minute percentages when traffic fluctuates heavily.

### 12.1. PromQL Example for Whole-Dashboard-Range Ratio

A formula using `increase` over the dashboard duration:

```promql
sum by (service) (
  increase(
    http_requests_total{
      environment="lab",
      status=~"5.."
    }[$__range]
  )
)
/
on (service)
sum by (service) (
  increase(
    http_requests_total{
      environment="lab"
    }[$__range]
  )
)
```

When used in a **Stat/Instant** panel where the data source/macro supports it, this expresses the **counter-increase ratio across the dashboard range** at the evaluation timestamp—not a rolling 5-minute ratio at each Time series point.

If executed as a **range query** with `[$__range]`, each point evaluates a window equal to the entire dashboard range looking backward from that point; do not mistake that for “a single whole-dashboard ratio.” Also note `increase` extrapolates from samples, so direct values need not be exact integers.

### 12.2. Quantiles Cannot Be Summed or Averaged

p95 latency of 300 ms in 10:00–10:01 and 800 ms in 10:01–10:02 **does not mean** overall two-minute p95 is 550 ms. Computing overall p95 requires **distribution/histogram samples across the entire period** with matching buckets/units, then evaluating the quantile over the combined distribution.

Likewise, summing span durations **is not end-to-end latency** when spans run concurrently or overlap. Never force values to “align” merely by converting durations to the same unit and adding them if their **statistical meanings** differ.

## 13. Investigation Scenario: Dashboard Reports 8% While Metrics Show 4%

**Hypothetical scenario:** at 10:10 UTC, a checkout dashboard displays:

| Panel | Value | Actual Measurement |
| --- | ---: | --- |
| Checkout request rate | 100 req/s | `rate(total[5m])` at 10:10 |
| Checkout 5xx rate | 4 errors/s | `rate(5xx[5m])` at 10:10 |
| Checkout error ratio | 8% | Another panel's query uses `rate(5xx[1m])/rate(total[1m])` |
| Checkout p95 | 900 ms | Histogram query returns `0.9 seconds` |
| Loki timeout count | 36 | `count_over_time(...[5m])` |

These are **illustrative figures**, not real telemetry. Since 4/100 = 4%, responders must determine whether the dashboard is buggy or simply comparing **different windows**.

### 13.1. Check Time Alignment

1. Record absolute From–To across all three metric panels.
2. Open Query Inspector to view actual interpolated queries, `step`, `$__rate_interval`, and hardcoded windows.
3. Check whether each number sits at 10:10 or is a **Last not null** from 10:07.
4. Standardize on the same 5-minute window if comparing the same timeframe.
5. Check whether deployments, restarts, or scrape gaps changed sample quality inside the window.

### 13.2. Check Scope and Labels

Confirm all queries filter **`environment="prod"`, `service="checkout"`**, and the same region/route when measuring the same request set. A query using `service=~".*"` yields a larger total; dividing when only the numerator is scoped to checkout is wrong even at matching timestamps.

### 13.3. Check Units

- 100 and 4 are both `events/s` from counter rates sharing the same request/error definitions, so dividing them for a ratio makes sense for the same event set.
- `0.9 seconds` displayed as `900 ms` is a valid conversion; if a panel prints `0.9 ms` due to selecting the wrong Unit, fix it.
- 36 Loki log lines/5 minutes **does not equal 36 errors/s** and must not enter an HTTP 5xx ratio numerator directly.

### 13.4. Cross-Check with One Unified Query

Compute 5xx ratio in a single PromQL expression sharing rate windows and vector matching:

```promql
sum(
  rate(
    http_requests_total{
      environment="prod",
      service="checkout",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

If the result at 10:10 is `0.04`, that is 4% for the 5-minute window per the metric. That **does not** mean the 8% figure over a 1-minute window is wrong; the two quantities use different windows. Panel titles, descriptions, and comparisons must state active windows explicitly.

### 13.5. Open Logs/Traces to Test Hypotheses

Around the spike window, open Loki Explore filtered by service/environment and matching From–To. Use a valid log `trace_id` to open Tempo; inspect span durations, retries, and statuses on the **specific request**. A single 900 ms trace does not prove service-wide p95, yet illuminates that request's path.

### 13.6. Grounded Conclusion

Valid statement: “At 10:10, 5-minute rates give a ~4% 5xx ratio; the 8% panel uses a 1-minute window, so this is not an arithmetic contradiction. Compare over matching windows and environments before assessing trend.”

Unproven statement: “The error rate just dropped from 8% to 4% because the deployment fixed the incident.” Drawing that conclusion requires comparing two time series with identical units, windows, and grain over time alongside deployment metadata and reliable telemetry.

## 14. Time and Unit Diagnostic Checklist

| Symptom | Possible Cause | Verification Step |
| --- | --- | --- |
| Two queries fail to Join on Time | Offset step or evaluation timestamps | Inspect exact timestamps of both frames |
| Join returns more rows than expected | Time only, missing service/region; 1–n / n–n grain | Count duplicate keys by `(service,Time)` |
| Matching timestamp yet wrong ratio | Differing windows, status/route/environment | Check interpolated queries and labels |
| Panel ratio reads 0.04% instead of 4% | Wrong 0–1 vs. 0–100 unit/scale | Inspect raw `0.04`, pick right percent unit |
| p95 is 800 yet displays as 800 s | Field is actually milliseconds while unit is seconds | Check metric schema / convert unit |
| p95 `0.8` read as `0.8 ms` | Histogram metric measures seconds | Match duration unit and thresholds to same scale |
| Network looks 8× slower | Bytes/s compared against bits/s | Convert `bits/s = bytes/s × 8` |
| SQL and metric series look 1 minute off | Differing bucket origin, event vs. ingest time | Compare bucket start/end and timezones |
| 5xx ratio changes on zoom | Query step or rate window changed | Check `$__interval`, `$__rate_interval`, and Min step |
| Stat looks normal while collector is down | Last not null holds stale sample | Check sample age and `up`/ingest lag |
| Service vanishes after Join | Inner join or missing series | Check both sources and test an appropriate outer join |
| No data turns into 0% | Fill zero, Value mapping, or PromQL fallback | Separate 0, null, No data, query error |
| Loki “errors/s” exceeds HTTP error/s | Comparing log-line rate to HTTP requests | Verify 1:1 mapping and units |
| Many traces yet low RPS | Sampled traces, mismatched range, or retries | Check sampling, trace semantics, labels |
| Summing per-pod p95s blows past SLO | Percentiles are not additive | Aggregate histograms/distributions first |
| Alert differs from dashboard number | Alert rule uses different window, query, or expression | Inspect server-side rule independently |
| Dashboard imported to prod shows wrong numbers | Data source UID, timezone, query macros, field types | Verify each step post-provisioning |

### Minimum Check Sequence

1. **Quantity:** does the raw field measure count, rate, gauge, duration, percentile, or ratio?
2. **Unit:** seconds, ms, ns, bytes/s, bits/s, count, requests/s, 0–1 or 0–100?
3. **Time:** From–To, evaluation timestamp, step, calculation window, bucket origin, event/ingest lag?
4. **Entity:** same service, environment, region, route, tenant, and grain?
5. **Source result:** are queries in Explore and data before Transformations accurate?
6. **Alignment:** matching timestamps/keys, or justified resampling/aggregation?
7. **Calculation:** compatible numerator/denominator and valid denominator; no row multiplication from Join?
8. **Display:** do Unit, decimals, thresholds, Min/Max, and No value match the raw value?
9. **Freshness/permissions:** real data, no query errors, no stale samples/retention/sampling gaps?
10. **Reproducibility:** record queries, Ref IDs, data source UIDs, and absolute From–To bounds.

## 15. Performance and Reusability

Aligning timestamps and units should not bloat every panel with heavy transformation chains. Sensible decisions:

- **Compute close to the source** when possible: PromQL for counters in the same Prometheus; SQL aggregation for large event tables with clear keys/time buckets.
- **Do not pull millions of raw log lines** into Grafana just to count or bucket them; use LogQL metric queries or backend aggregation.
- **Limit cardinality deliberately:** aggregate by `service` if the dashboard only needs service-level views instead of returning every pod/route.
- **Document raw values and units** so viewers can cross-check when field formatters change.
- **Version query/time policies** when provisioning dashboards; a scrape interval, source unit, or histogram schema change can break charts even when JSON imports cleanly.
- **Verify alerts separately:** panel-only transformations never become Grafana-managed alert rule evaluations automatically.
- **Enforce data permissions:** never cross-join tenants merely because timestamps and service names match; enforce authorization at the data source/backend.

Joining across many series on Time without a service key can generate massive intermediate frames. When a dashboard slows down after an edit, check **frame counts, row counts, and duplicate keys** before merely raising timeouts or lowering Max data points.

## 16. Hands-On Lab: Aligning Timestamps and Normalizing Units

### Objectives and Data

In lab Grafana, build a Table or panel set displaying **checkout 5xx ratio over time** and **p95 latency**. Prove fields share scope/time semantics and accurate units. Never alter production to generate missing samples. If illustrative metrics are unavailable, use controlled sample data, label it `SIMULATED`, and do not claim live backend verification.

### Part A — Clarify Time Concepts

1. In Explore, inspect `http_requests_total` or an actual request counter: labels, type, and data source UID.
2. Pick an absolute time range **10:00–10:30 UTC** on a day with valid data; record the date instead of fabricating dates without data.
3. Build Query A with `rate(total[5m])`, Query B with `rate(5xx[5m])`, and matching service/environment selectors.
4. Record **evaluation timestamps**, query step, scrape interval, and rate windows for A and B.
5. Switch Query B to `[1m]` in an environment with sufficient scrape samples; explain why A and B no longer share the same window.
6. Revert both to `[5m]`; compare with a direct ratio expression computed in PromQL at the source.

### Part B — Test Joining Frames with Time and Service

7. Use two series `checkout` and `inventory` sharing timestamps; document why Joining solely on Time is not unique.
8. When using Grafana Join by field, inspect output from query format / Labels to fields and the logical key `(service,Time)`.
9. Test a Query B with timestamps offset by 30 s using simulated data. Observe exact Time equality finds zero matches.
10. Perform environment-supported re-bucketing/resampling, documenting fill/rounding rules; **never** treat interpolated values as real measurements.
11. For a current one-row-per-service Table, test Instant queries joined by service after fixing environment; inspect sample freshness.

### Part C — Test Units

12. Give one duration field `0.95 seconds` and another `950 milliseconds`. Normalize to the same unit before subtracting or comparing.
13. Test a field in `950_000_000 ns`; convert to `0.95 s` and compare all three.
14. Compute error ratio from `errors_per_sec=4` and `requests_per_sec=100`: raw ratio is `0.04`, displayed as 4%.
15. Test another field pre-multiplied by 100 returning `4`; configure Unit/Min/Max/thresholds to see how 0–1 and 0–100 scales differ.
16. Convert `1 MiB` to bytes and then bits; explain the difference between bytes/s and bits/s for throughput.

### Part D — Time in Loki/SQL/Tempo

17. In lab Loki, compare `count_over_time(...[5m])` against `rate(...[5m])` on the same stream; record log lines/window and log lines/s units.
18. If logs experience ingest lag, pick an event time and query time; note how late events can alter bucket results.
19. In lab SQL if available, bucket events by minute using **identical bucket origin and timezone**; test a source offset by 30 s and explain the error.
20. In Tempo if available, open a real trace, verify duration unit and start/end times, and compare against service p95 **without** calling a single trace the overall p95.

### Part E — Nulls, Whole-Range Ratios, and Handover

21. Test `requests/s = 0`, `errors/s = 0`: confirm `0/0` does not render as 0%.
22. Test missing error series, outer join, and No value rendering; never auto-fill zero.
23. Compute whole-interval ratio using matching-window `increase` or bucketed count sums; compare against **Mean of per-minute ratios** on data 10/1 and 1000/20.
24. Open Query Inspector, record interpolated queries and Ref IDs; verify Number, Time, Unit fields, and transforms.
25. Build a data link to Explore Loki/Tempo carrying **service, environment, From–To, and UID**; never fabricate trace IDs.
26. Save/reload the lab dashboard and re-verify both populated and missing-data cases.
27. Record verification status in the results sheet below.

### Results Sheet

| Check | Record |
| --- | --- |
| Grafana version / Prometheus/Loki/Tempo UIDs | … |
| Date, absolute From–To, timezone | … |
| Grain and entity label/key set | … |
| Queries A/B/C and Ref IDs | … |
| Step, scrape interval, calculation windows | … |
| Evaluation timestamps and time bucket origin | … |
| Event timestamp vs. ingest timestamp | … |
| Raw field values, data types, and units | … |
| Seconds/ms/ns, bytes/bits conversions | … |
| 0–1 or 0–100 ratio and thresholds | … |
| Frame/row counts before and after Join | … |
| Resampling/fill policy (if used) | … |
| How 0, null, No data, query error are handled | … |
| Does whole-range ratio use proper weighted counts? | … |
| Data link preserves service/environment/time range | PASS / FAIL / NOT_VERIFIED |
| Lab result | PASS / FAIL / NOT_VERIFIED |

**Passing criteria:** the learner demonstrates a specific calculation sharing **keys, evaluation time, calculation window, and units**, reproduces raw ratio `0.04 = 4%`, explains the differences between `rate` and `increase`, LogQL Count vs. rate, and **0, missing, and late data**, and demonstrates at least one misjoin caused by offset timestamps or incompatible units.

## 17. Self-Check Questions

**1. Two series share timestamp 10:05; can you Join solely on Time?**  
No, if each side contains multiple services. You need matching service/region/environment or another logical key set; timestamp alone does not identify entities.

**2. A dashboard views 24 hours; does `rate(counter[5m])` mean a 24-hour figure?**  
No. It is a 5-minute rate at each evaluation timestamp across 24 hours; time range and calculation window differ.

**3. Does Step = 1 minute automatically calculate rate over 1 minute?**  
No. Step is the spacing between evaluation points; the rate window is governed by selectors such as `[5m]` or `$__rate_interval`.

**4. Are 0.8 seconds and 800 milliseconds equal?**  
Yes. Convert to the same unit before subtracting or comparing: `0.8 s = 800 ms`.

**5. Raw error ratio = 0.06. Which display unit fits?**  
Percent (0.0–1.0) to show 6%, with Gauge Min=0 Max=1 if using a full scale. A 5% threshold on the raw scale is `0.05`.

**6. `count_over_time` returns 60 and `rate` returns 0.2 for the same logs over 5 minutes; can they represent the same underlying activity?**  
Yes, corresponding to **60 log lines in 300 s** and **0.2 log lines/s** when evaluated over the exact same dataset/window. Their units differ and cannot be summed directly.

**7. Does one trace with 900 ms duration prove service p95 is 900 ms?**  
No. An individual trace is not a percentile across all requests, especially when traces are sampled.

**8. Is having the same 1-minute bucket size enough to Join two sources?**  
Not yet. They must also share **bucket origin, timezone, boundaries**, event definitions, and entity keys.

**9. Why does the Mean of 10% and 2% not necessarily equal the two-minute error ratio?**  
Because request volumes per minute differ; whole-period ratios require dividing total errors by total requests when asking for the per-event ratio.

**10. Errors query is empty and requests/s = 100. Can you return 0%?**  
Not yet. Absent series can stem from instrumentation, selectors, or telemetry issues; verify before treating as 0.

**11. Last not null picks a 10:00 sample when the dashboard runs up to 10:15. Is it current?**  
Not necessarily. Check sample age and collector/ingest health.

**12. Should you sum p95 durations of all spans to get end-to-end latency?**  
No. Spans can run in parallel or overlap; use end-to-end measurements or true trace duration, and distributions when p95 is needed.

**13. Does selecting Grafana Unit milliseconds guarantee raw seconds fields convert into ms numbers for downstream calculations?**  
No. Units primarily govern presentation; verify raw data and perform explicit conversions in valid queries or transforms prior to Calculating.

**14. PromQL computes a ratio at evaluation time while Loki still has late-arriving logs. Must both sources always show matching numbers in real time?**  
No. Instrumentation, ingest/event semantics, units, and coverage differ; account for lag before comparing.

**15. Does a panel transformation converting units automatically update an alert rule?**  
No. Grafana-managed alerting uses independent queries and server-side expressions; verify units and time windows inside the rule itself.

## Key Takeaways

**Aligning before calculating** means numbers describe the **same entity, aligned evaluation point, compatible windows, sufficiently fresh data, and comparable units**. Time range, step, scrape interval, calculation window, and time bucket are distinct concepts; matching timestamps do not guarantee matching measurement intervals. Normalize **seconds/ms/ns, bytes/bits, rate/count, and 0–1/0–100 ratios** prior to calculations rather than just relabeling panels. When facing missing values, NaNs, stale samples, or late ingestion, preserve an **unknown** state instead of forcing 0. Use PromQL/SQL at the source when formulas can be unified, apply transformations/expressions with verified inputs and outputs, and rely on Explore–Loki–Tempo to trace incidents. **A calculation is trustworthy only when the time, unit, and source of every operand are clear.**

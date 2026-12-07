# timestamp, time, and calendar functions to evaluate data age

## 1. The problem: "how old is this data?" has more than one answer

In **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus periodically scrapes `/metrics` from applications, exporters, and infrastructure and stores **sample value + timestamp + labels** in TSDB. When querying with PromQL, we frequently need to know not just "what is the current value?", but also:

- When was the latest sample Prometheus **is using** recorded?
- How long ago did the last business event—such as a successful batch job—occur?
- Is a collector, exporter, or measurement pipeline sending **stale data**?
- Is a dashboard blank because **the metric is missing**, or because existing data has gone stale?
- How does evaluating at a historical point differ from querying the present?
- Which PromQL functions inspect hour, weekday, or day of month of a timestamp?

Three foundational concepts must be separated:

1. **Evaluation time**: the timestamp at which the PromQL expression is evaluated, set by the HTTP API, Grafana, or rule schedule.
2. **Sample timestamp**: the timestamp of the sample selected by a PromQL selector in TSDB, not necessarily equal to evaluation time.
3. **Event timestamp**: the **business** timestamp published by the application, usually the **value of a Gauge suffixed with `_timestamp_seconds`**.

`time()` returns the evaluation time; `timestamp(v)` extracts the sample timestamp of each element in an instant vector; meanwhile a metric like `job_last_success_timestamp_seconds` stores the event timestamp in the **sample value**. Confusing these three timestamps leads to broken alerts, misleading dashboards, and hidden scrape problems. <small>This lesson is scoped to the **PromQL Functions** chapter and techniques for assessing data age in Prometheus/PromQL; alert, Grafana, and TSDB examples are direct applications of those functions.</small>

### Learning outcomes

After this lesson, readers can:

1. Explain inputs, outputs, and units of `time()`, `timestamp()`, and `vector()`.
2. Write semantically accurate formulas for **sample age** and **event age**.
3. Use the calendar functions `year`, `month`, `day_of_month`, `day_of_week`, `day_of_year`, `days_in_month`, `hour`, and `minute`.
4. Identify and explain limitations of "high sample age" alerts, especially when metrics **disappear**.
5. Understand how `lookback`, staleness, `offset`, `@`, and `query_range` affect outputs.
6. Build practical examples for Node Exporter, batch jobs, service discovery, recording/alerting rules, and dashboards.

## 2. Time model: measurement time, collection time, query time

Suppose a job completes at **10:00:05 UTC**, the application exposes the metric over HTTP at **10:00:20**, Prometheus scrapes and writes TSDB around **10:00:21**, and an operator runs a query at **10:00:30**.

```mermaid
flowchart LR
    A["Event time<br/>10:00:05"] --> B["Exporter publishes gauge<br/>10:00:20"]
    B --> C["Prometheus scrape<br/>sample timestamp ~10:00:20"]
    C --> D[("TSDB ingest<br/>~10:00:21")]
    D --> E["PromQL evaluation<br/>10:00:30"]
    A -. "Value of timestamp_seconds gauge" .-> E
    C -. "timestamp(metric)" .-> E
    E -. "time()" .-> E
```

Example exporter output:

```text
# HELP batch_last_success_timestamp_seconds Unix seconds of the last successful batch
# TYPE batch_last_success_timestamp_seconds gauge
batch_last_success_timestamp_seconds{job_name="nightly"} 1704103205
```

The number `1704103205` illustrates a **Gauge value** representing event time; it is **not** the optional third timestamp field on an exposition line. In real systems, the application should emit the Unix seconds of the **actual completed event**, not a hardcoded constant.

| Question | Expression | Result type |
| --- | --- | --- |
| At what time is PromQL evaluating? | `time()` | Scalar, Unix seconds |
| What timestamp did the newest selected sample have? | `timestamp(batch_last_success_timestamp_seconds)` | Instant vector of Unix seconds |
| When did the last successful event occur? | `batch_last_success_timestamp_seconds` | Instant vector of Unix seconds as **values** |
| How old is that event? | `time() - batch_last_success_timestamp_seconds` | Instant vector, in seconds |
| How old is that **sample**? | `time() - timestamp(batch_last_success_timestamp_seconds)` | Instant vector, in seconds |

**The last two subtractions can diverge sharply.** If a job stops running for eight hours while the exporter continues scraping smoothly, sample age is a few seconds while event age is eight hours. Conversely, if the exporter loses connectivity, event age disappears once the sample becomes stale—which does not prove the job is healthy.

## 3. `time()`: timestamp of the evaluation

Signature:

```text
time() -> scalar
```

`time()` returns the **Unix timestamp in seconds** since **1970-01-01 00:00:00 UTC**. It is the **timestamp at which the expression is evaluated**, not automatically "the newest sample's timestamp" nor necessarily wall-clock time when the user sent the HTTP request.

```promql
time()

# Still scalar: evaluation timestamp plus 60 seconds
time() + 60

# Convert scalar to an unlabeled single-element instant vector
vector(time())
```

### Why is `time()` not always "right now"?

- With `/api/v1/query` **omitting `time`**, Prometheus evaluates at the server's current time.
- With `/api/v1/query?time=...`, `time()` returns the specified historical timestamp.
- With `/api/v1/query_range`, `time()` **advances across each step** `start + n × step` of the range query.
- With **recording/alerting rules**, expressions evaluate at rule evaluation timestamps, potentially shifted if a rule query offset is configured.

Example pinned HTTP instant query:

```bash
curl -fsSG \
  --data-urlencode 'query=time()' \
  --data-urlencode 'time=2024-01-01T00:00:00Z' \
  'http://127.0.0.1:9090/api/v1/query'
```

Expected output is **`1704067200`**, regardless of whether TSDB holds any 2024 data. This timestamp is UTC. Where Prometheus does not listen on loopback `:9090`, substitute the permitted URL.

### `time()` does not read from the exporter's clock

If an exporter's clock runs ten minutes fast, `time()` still reflects Prometheus's evaluation time. That makes it great for comparing timestamps, yet diagnostic conclusions require that **Prometheus's own clock** is properly synced via NTP/chrony or equivalent.

## 4. `timestamp(v)`: timestamp of each selected sample

Signature:

```text
timestamp(v instant-vector) -> instant-vector
```

For each input element, `timestamp()` returns a **float value equal to that sample's timestamp in Unix seconds**, preserving labels. It works on both **float samples and native histogram samples** with identical timestamp-extraction semantics. The output remains an **instant vector**, never a scalar, even if the selector matches a single series.

```promql
# Timestamp of the latest selected up sample per target
timestamp(up{job="api"})

# Timestamp of the selected host RAM sample
timestamp(node_memory_MemAvailable_bytes{job="node"})

# Timestamp of the selected Counter sample (NOT the time of the last request)
timestamp(http_requests_total{job="api"})
```

For example, at evaluation time **10:00:30**, the last successful scrape of `up{instance="api-1:9090"}` has timestamp **10:00:22**:

```text
time()                         = 10:00:30 (Unix seconds)
timestamp(up{instance="..."})  = 10:00:22 (Unix seconds)
Sample age = 8 seconds
```

`timestamp()` **does not search full history** and does not return the latest business update time. It inspects only elements **present in the instant vector returned by its argument**.

### Distinguish from derived/aggregated expressions

```promql
sum by (job) (up{job="api"})
```

This builds a **new evaluated result sample**. Wrapping an aggregation with `timestamp(...)` no longer reflects source scrape times for individual targets. To monitor freshness **per instance**, apply `timestamp(metric{...})` directly to the source selector **before aggregating**.

### What if the metric does not exist?

```promql
timestamp(nonexistent_metric{job="api"})
```

The output is an **empty instant vector**, not zero and not a default timestamp. Hence an expression checking only "age > threshold" can **fail to alert when a metric disappears completely**.

## 5. Fundamental formulas: sample age and event age

### A. Sample age: is the source still delivering fresh measurements?

```promql
# In seconds, per instance with a currently selected sample
time() - timestamp(up{job="api"})

# Converted to minutes
(time() - timestamp(up{job="api"})) / 60
```

With `scrape_interval=15s` and healthy targets, `up` sample age normally fluctuates between 0 and 15 seconds, plus scheduling, processing, and query timing. When Prometheus misses scrapes, sample age climbs **while the series stays selectable**, or vanishes due to staleness/lookback.

**Never use "fresh `up`" to prove the app received new orders**: `up` only reports recent scrape status. Use business meters for business questions.

### B. Event age: how long since the last successful operation?

Suppose an exporter publishes Gauge `batch_last_success_timestamp_seconds` holding the Unix **seconds** of the last successful run:

```promql
# Seconds since last successful batch
time() - batch_last_success_timestamp_seconds{job="batch"}

# In minutes
(time() - batch_last_success_timestamp_seconds{job="batch"}) / 60

# Find jobs overdue past 15 minutes
(time() - batch_last_success_timestamp_seconds{job="batch"}) > 900
```

This checks **event freshness**, not **sample freshness**. If a batch runs daily, a 15-minute threshold makes no business sense; derive thresholds from **actual schedules and SLOs**, not chart aesthetics.

### C. Cross-check both to avoid wrong conclusions

| Scenario | Sample age | Event age | Valid conclusion |
| --- | --- | --- | --- |
| Exporter healthy, batch just succeeded | Small | Small | Collection and recent business run are healthy |
| Exporter healthy, batch overdue | Small | Large | Suspect batch missed run or failed |
| Exporter stopped being scraped | May become empty (stale) | Also may become empty | **Insufficient data** to claim batch is healthy |
| Exporter healthy but event clock wrong | Small | Negative or absurdly huge | Check business timestamp and clock sync |
| Exporter resets event timestamp to "now" on every scrape | Small | Artificially tiny | Broken instrumentation: must keep actual completion time |

### D. Do not confuse sample timestamp with an epoch-valued Gauge

If `batch_last_success_timestamp_seconds` has value `1704067200`, while its **sample** was scraped at `1704070800`, then:

```promql
timestamp(batch_last_success_timestamp_seconds)
```

returns ~`1704070800`, whereas:

```promql
batch_last_success_timestamp_seconds
```

returns `1704067200`. Both are correct; they answer **two different questions**.

## 6. Lookback window and staleness bound age calculations

PromQL instant selectors do not require a sample at the **exact evaluation timestamp**. They pick the **newest sample at or before that timestamp** as long as it sits within the **lookback window** and is not marked stale.

Prometheus normally uses a **default lookback of ~5 minutes** (configurable via flags and query options). When a target leaves discovery or an exporter stops emitting a metric, Prometheus can record a **stale marker**, dropping the series from instant queries **earlier than lookback expiration**.

```mermaid
flowchart TD
    Q["At evaluation time T,<br/>instant query metric{...}"] --> S{"Valid newest sample<br/>within lookback?"}
    S -->|No| E["Empty vector: no value"]
    S -->|Yes| ST{"Is sample stale?"}
    ST -->|Yes| E
    ST -->|No| V["Sample selected"]
    V --> X["timestamp(metric) = t_sample"]
    X --> AGE["time() - timestamp(metric) = T - t_sample"]
```

Simple example, assuming **no stale marker yet**:

```text
10:00:00  sensor_temperature_celsius = 23
10:00:15  sensor_temperature_celsius = 24
10:00:30  last sample = 24

10:01:00  instant query picks sample 10:00:30
10:01:00  age = 30 seconds

10:07:00  sample 10:00:30 is outside 5-minute lookback
10:07:00  instant selector -> no elements
```

**Major pitfall:**

```promql
(time() - timestamp(sensor_temperature_celsius)) > 300
```

is not a reliable absence detector when lookback is also 5 minutes. Once a sample exceeds 5 minutes old, the selector turns **empty**, so `> 300` **returns no series**. With stale markers, it empties even sooner. Separate **stale/absent** detection into its own check.

## 7. From "old sample" to "missing sample": which function?

### `absent()` for instant vectors

```promql
absent(up{job="critical-api"})
```

Returns a single element equal to `1` when the selector is **completely empty at evaluation time**; if any element exists, returns an empty vector. This checks **the entire selector**, so it will not catch one missing replica out of ten while nine remain.

### `absent_over_time()` for range vectors

```promql
absent_over_time(up{job="critical-api"}[10m])
```

Returns one element equal to `1` if **zero samples** match the selector across the **entire 10-minute window**. A single sample from 9 minutes ago keeps it from treating the series as absent over 10 minutes.

### `present_over_time()` does not prove data is "live"

```promql
present_over_time(up{job="critical-api"}[10m])
```

Returns `1` for every series with at least one sample in the window. A target removed 8 minutes ago can still yield 1 in `present_over_time(...[10m])` because historical samples remain. It proves **a sample existed**, not that **it is currently being scraped**.

### `count_over_time()` and `last_over_time()`

```promql
# Sample count per series in 10 minutes
count_over_time(up{job="critical-api"}[10m])

# Value of last sample in window, not its timestamp
last_over_time(up{job="critical-api"}[10m])
```

`count_over_time` counts `up=0` samples too, so it is **not the number of successful scrapes**. To count observed `up=1` samples when `up` is 0/1, use:

```promql
sum_over_time(up{job="critical-api"}[10m])
```

Ordinary over-time functions process **range vectors**, meaning they can read historical samples inside the window even after the instant selector has gone stale. This underscores why you must understand **time semantics** before declaring current health.

## 8. Age of the last sample inside a window: safe approaches

Requirement: "Did the metric have a sample within the last **30 minutes**, even if the instant selector is gone; how old is that sample relative to evaluation time?"

### Standard approach without experimental features

```promql
# Read timestamp of sample still visible to instant selector
timestamp(api_requests_total{job="api"})
```

However, this **cannot reach samples past lookback**, because the instant selector is already empty. Never assume wrapping `last_over_time` makes `timestamp` recover the raw sample's time:

```promql
# DO NOT use as "timestamp of the last raw sample".
timestamp(last_over_time(api_requests_total{job="api"}[30m]))
```

`last_over_time` returns the **value** of the last sample in range as a newly evaluated instant vector **stamped at evaluation time**. Thus an outer `timestamp(...)` reflects the timestamp of the **expression output sample**, not guaranteed to be the **source raw sample's timestamp**.

### Range-timestamp functions — when enabled

Some Prometheus builds provide **experimental** functions:

```promql
# Available only when promql-experimental-functions is enabled on supported versions.
ts_of_last_over_time(api_requests_total{job="api"}[30m])
ts_of_first_over_time(api_requests_total{job="api"}[30m])
ts_of_max_over_time(node_load1{job="node"}[30m])
ts_of_min_over_time(node_load1{job="node"}[30m])
```

These return the **Unix seconds timestamp value** of the corresponding sample in the window: last, first, last reaching max, or last reaching min (for float samples per docs). To compute age of the last raw sample:

```promql
# Experimental; verify feature flag and version before using.
time() - ts_of_last_over_time(api_requests_total{job="api"}[30m])
```

Use only if Prometheus runs with `--enable-feature=promql-experimental-functions` and supports these names. They are **not guaranteed across all deployments**, and experimental behavior can change. Where disabled, prefer `up`/`absent`, source timestamps, and scrape metrics. Never turn on experimental flags in production just for one dashboard number.

## 9. `vector()`, data types, and arithmetic with time

| Expression | Type |
| --- | --- |
| `time()` | **Scalar** |
| `vector(time())` | Unlabeled single-element **instant vector** |
| `timestamp(up{job="api"})` | **Instant vector** per target |
| `time()-timestamp(up{job="api"})` | **Instant vector** per target |
| `time()-job_last_success_timestamp_seconds` | **Instant vector** with job/instance labels |
| `hour()` | Unlabeled single-element **instant vector** |
| `hour(job_last_success_timestamp_seconds)` | **Instant vector** matching source series |
| `count_over_time(up[5m])` | **Instant vector** matching source series |
| `up[5m]` | **Range vector** of source samples |

`time()` is a **scalar**, so subtracting an instant vector from it operates **element-wise** while preserving labels cleanly:

```promql
time() - timestamp(up{job="api"})
```

That is why you **do not** need `vector(time())` for sample-age subtraction. In fact:

```promql
vector(time()) - timestamp(up{job="api"})
```

is a binary operation **between two instant vectors** and will return **empty** due to vector matching mismatch (one side unlabeled, the other carrying `job/instance`). Using the scalar directly is simpler and right.

### Caution with `scalar(v)`

`scalar(v)` converts to a scalar only when `v` has **exactly one float element**. Example:

```promql
scalar(vector(1704067200))
```

returns a scalar. Meanwhile `scalar(up{job="api"})` returns `NaN` when multiple targets exist or none exist. Do not treat `scalar()` as a way to collapse multiple instances into a single timestamp.

## 10. Calendar functions: hour, day, month, weekday of a timestamp

The functions `year`, `month`, `day_of_month`, `day_of_week`, `day_of_year`, `days_in_month`, `hour`, and `minute` **interpret float values in an instant vector as Unix seconds** and return date/time components **in UTC**.

| Function | Return values | Meaning |
| --- | --- | --- |
| `year(v)` | Year, e.g., 2024 | UTC year |
| `month(v)` | 1–12 | UTC month |
| `day_of_month(v)` | 1–31 | UTC day of month |
| `day_of_week(v)` | 0–6 | **0 = Sunday**, 1 = Monday, ... |
| `day_of_year(v)` | 1–365/366 | UTC day of year |
| `days_in_month(v)` | 28–31 | Number of days in that timestamp's month |
| `hour(v)` | 0–23 | UTC hour |
| `minute(v)` | 0–59 | UTC minute |

If the argument is omitted, they default to `vector(time())`:

```promql
year()
month()
day_of_week()
hour()
minute()
```

These return an **unlabeled single-element instant vector**, since the default input is `vector(time())`. Unlike `time()`, they do not return scalars.

### Extracting event hours, not scrape hours

```promql
# UTC hour of last successful batch run
hour(batch_last_success_timestamp_seconds{job="batch"})

# UTC weekday of last successful event
day_of_week(batch_last_success_timestamp_seconds{job="batch"})

# Event day/month/year
day_of_month(batch_last_success_timestamp_seconds{job="batch"})
month(batch_last_success_timestamp_seconds{job="batch"})
year(batch_last_success_timestamp_seconds{job="batch"})
```

These interpret the **Gauge value**, since the Gauge stores the event's Unix timestamp.

To inspect the **UTC hour of the sample chosen by PromQL**:

```promql
hour(timestamp(up{job="api"}))
```

Here `timestamp(up)` produces an instant vector of **float timestamps**, matching `hour()`'s input contract. **`hour(up)` is semantically wrong**: `up` holds 0 or 1, which would be parsed as seconds near the 1970 Unix epoch rather than target scrape hours.

### Verifiable UTC example

```promql
# 2024-02-01 00:00:00 UTC
year(vector(1706745600))
month(vector(1706745600))
day_of_month(vector(1706745600))
days_in_month(vector(1706745600))
day_of_week(vector(1706745600))
hour(vector(1706745600))
```

Respectively returns: **2024**, **2**, **1**, **29** (leap year), **4** (Thursday with Sunday = 0), **0**.

### Do calendar functions work on native histograms?

Calendar functions treat **float sample values** as timestamps and **ignore histogram samples**. If a metric is a native histogram, call `timestamp(metric)` first to get the **float timestamp of the sample**, then pass it to `hour(...)` when checking sample hour:

```promql
hour(timestamp(native_histogram_metric{job="api"}))
```

Never pass a native histogram sample straight into `hour()` expecting bucket dates or hours.

## 11. UTC and local timezones: limits of calendar functions

All PromQL date/time functions listed above compute in **UTC**, never automatically reading the browser's timezone or the operator's geographic location.

For example, an event occurring at **2024-01-01 00:30 in Vietnam (UTC+7)** equals **2023-12-31 17:30 UTC**. Therefore:

```text
Local Vietnam time: 2024-01-01 00:30
Event UTC time:     2023-12-31 17:30

hour(event_timestamp)         -> 17
day_of_month(event_timestamp) -> 31
month(event_timestamp)        -> 12
year(event_timestamp)         -> 2023
```

**Do not mistake this for Prometheus clock skew.** It is accurate UTC conversion. Grafana may render axes in browser local time while `hour()` still evaluates **UTC hours**.

### Limited fixed-offset shifts

For a **fixed non-DST offset** like UTC+7, an illustrative expression:

```promql
hour(vector(time() + 7 * 3600))
```

gives the +7 offset hour of the **evaluation timestamp**, by adding seven hours to epoch seconds before applying the UTC function. This is a **fixed-offset trick**, not a timezone library.

For timezones with **daylight saving time (DST)** or historical rules, adding a constant hour offset is **insufficient**. Handle timezone conversion in the dashboard layer, application/ETL, or a real timezone library rather than encoding DST logic in PromQL.

## 12. How `time()` in an instant query differs from `time()` on a Graph

The HTTP API has two evaluation modes:

- `/api/v1/query`: evaluates once at parameter `time`; if omitted, uses server current time.
- `/api/v1/query_range`: evaluates repeatedly at `start`, `start+step`, ... through `end`.

For `time()`, an instant query returns a scalar; a range query returns a series of points stepping upward:

```bash
# Timestamp 2024-01-01 00:00:00 UTC -> scalar 1704067200
curl -fsSG \
  --data-urlencode 'query=time()' \
  --data-urlencode 'time=2024-01-01T00:00:00Z' \
  'http://127.0.0.1:9090/api/v1/query'

# Three steps: 00:00:00, 00:00:30, 00:01:00 UTC
curl -fsSG \
  --data-urlencode 'query=time()' \
  --data-urlencode 'start=2024-01-01T00:00:00Z' \
  --data-urlencode 'end=2024-01-01T00:01:00Z' \
  --data-urlencode 'step=30s' \
  'http://127.0.0.1:9090/api/v1/query_range'
```

`time()` values at the three steps are **1704067200**, **1704067230**, **1704067260**. It tracks evaluation time and **does not require TSDB to hold any metrics from 2024**.

### Freshness pattern on a Graph

```promql
time() - timestamp(up{job="api"})
```

At each Graph step, `time()` advances by `step`. While `up` remains on the previous sample within lookback, age climbs steadily; once a new scrape arrives, age drops back down. Thus a **sawtooth** pattern for sample age is completely normal.

When a scrape fails, Prometheus still normally records a new `up=0` sample: `up` sample age **stays small**, even though the target is down. To monitor availability, check **`up==0`**, not `up` sample age alone.

## 13. `offset`, `@`, and timestamp: never confuse query time with data time

`offset` and `@` alter **the lookup timestamp used to select samples**, without changing `time()`'s Unix-seconds units.

```promql
# Currently selected value per target
up{job="api"}

# Value selected 1 hour before evaluation time
up{job="api"} offset 1h

# Value at a pinned Unix timestamp
up{job="api"} @ 1704067200
```

In an instant query at 10:00, `up offset 1h` looks around 09:00; in a range query from 10:00–11:00, every step looks **one hour behind its own step timestamp**.

### Why be careful computing age with `offset`?

```promql
time() - timestamp(up{job="api"} offset 1h)
```

This intentionally fetches a **historical sample**, making it wrong for asking "is the target sending fresh data right now?". Depending on offset and timestamp semantics in the running version, the result reflects time-shifted lookup; operationally, the target shifted to **past data**, not current health.

To check freshness **now**, use a selector without `offset`:

```promql
time() - timestamp(up{job="api"})
```

To compare against yesterday, use a separate clearly labeled panel or historical query; **never mix historical queries into production "current freshness" alerts**.

### Do `time()` and `timestamp()` share the same type?

No: `time()` returns a **scalar**, while `timestamp(v)` returns an **instant vector** per series. In `query_range`, both are evaluated **at each step**, yet only `timestamp` depends on selector matches and sample timestamps.

## 14. Diagnosing clock skew using Node Exporter time

Node Exporter on Linux commonly exposes `node_time_seconds` (a Gauge showing host time in Unix seconds). Compare:

```promql
# Prometheus evaluation clock minus host clock reported by exporter
time() - node_time_seconds{job="node"}

# Scrape sample timestamp minus host clock reported by exporter
timestamp(node_time_seconds{job="node"})
-
node_time_seconds{job="node"}
```

The first includes **sample age**; if Prometheus selects a 14-second-old sample, even perfectly synced clocks show ~14 seconds.

The second cancels out **sample-to-evaluation delay**, making it much better for **estimating** skew, though collector execution, network latency, and timestamp assignment remain. It is not an exact NTP measurement.

If the host clock runs ahead of the scrape timestamp, the difference can be **negative**; if behind, **positive**. Cross-check with OS tools:

```bash
date -u
timedatectl status
chronyc tracking
```

`chronyc` applies only on hosts running chrony. Inside containers, clocks come from the **host node**; verify NTP on the underlying node, not merely timezone formatting inside a container.

### Mixing seconds and milliseconds

| Data | Unit |
| --- | --- |
| `time()`, `timestamp(v)` | Unix **seconds** |
| Metric values named `*_timestamp_seconds` by convention | Unix **seconds** |
| Explicit timestamps in classic Prometheus text exposition | Unix **milliseconds** |
| `Date.now()` in JavaScript | Unix **milliseconds** |
| `System.currentTimeMillis()` in Java | Unix **milliseconds** |

If a Java app writes `System.currentTimeMillis()` straight into a Gauge named `job_last_success_timestamp_seconds`, `time()-metric` becomes massively negative. **Divide by 1,000** when setting the metric (or use an API returning epoch seconds). Avoid scattering `/ 1000` workarounds across dashboards, which hides broken source metric contracts.

## 15. Reading business event age for schedulers/batches

Suppose a system runs three scheduled jobs:

| Job | Expected cadence | When is metric updated? |
| --- | --- | --- |
| `import_orders` | Every 5 minutes | On import success |
| `archive_logs` | Every 24 hours | On archive completion |
| `refresh_cache` | Every 30 minutes | On cache refresh success |

Application exposes:

```text
batch_last_success_timestamp_seconds{task="import_orders"} 1704067200
batch_last_success_timestamp_seconds{task="archive_logs"} 1704000000
batch_last_success_timestamp_seconds{task="refresh_cache"} 1704065400
```

Evaluated at `2024-01-01T01:00:00Z`, `time()=1704070800`. Compare:

```promql
# Age (seconds) since last success per task
time() - batch_last_success_timestamp_seconds{job="batch"}

# Tasks overdue > 15 minutes
time() - batch_last_success_timestamp_seconds{job="batch"} > 15 * 60

# Tasks overdue > 25 hours
time() - batch_last_success_timestamp_seconds{job="batch"} > 25 * 3600
```

**Never apply one threshold across all three tasks.** A daily archive job must not alert after 15 minutes without running. Define each task's **expected cadence, max runtime, buffer, and SLA**.

### A metric that has never succeeded yet

If `batch_last_success_timestamp_seconds{task="new_job"}` **has never existed**, age subtraction yields an empty vector. That **does not mean** "not overdue". Instrument an explicit status/run signal:

```text
batch_runs_total{task="new_job",result="success"} 0
batch_runs_total{task="new_job",result="failed"} 0
batch_started_timestamp_seconds{task="new_job"} 1704067200
```

Bounded-label Counters can be pre-initialized at startup, while keeping `batch_last_success_timestamp_seconds` **absent** until an actual success occurs. Then "never succeeded for too long" alerts can use `batch_started_timestamp_seconds` and the job's schedule contract. Never arbitrarily initialize last-success timestamps to 0, which yields bogus "overdue since 1970" messages.

## 16. Distinguishing scrape failures, lost targets, missing metrics, and overdue events

For target `job="batch"`, distinguish four failure modes:

| Situation | Appropriate signal |
| --- | --- |
| Target in discovery, scrape failing | `up{job="batch"} == 0` |
| Zero targets left for job | `absent(up{job="batch"})` |
| Target UP, required metric missing | `up unless on(job,instance) metric` |
| Event timestamp present, event overdue | `time() - last_success_timestamp_seconds > threshold` |

Examples:

```promql
# 1. Scrape failure (target still exists)
up{job="batch"} == 0

# 2. No targets matched at all
absent(up{job="batch"})

# 3. Required metric absent on UP targets
(up{job="batch"} == 1)
unless on (job, instance)
batch_runs_total{job="batch"}

# 4. Event timestamp sample present, event older than 20 minutes
time() - batch_last_success_timestamp_seconds{job="batch"} > 1200
```

**Note:** Rule 3 is valid only when instrumentation guarantees every UP target always exposes `batch_runs_total` and `job,instance` matches across `up` and the metric. If a Counter initializes lazily on first batch run, "missing metric" may be normal; add pre-initialization or tailor metric design.

### Fewer targets than expected, yet `absent` stays quiet

If a job requires at least **3 replicas** and 1 survives, `absent(up{job="batch"})` stays empty because one series remains. Consider:

```promql
(count(up{job="batch"}) or vector(0)) < 3
```

This alerts on **monitored target count**, not healthy target ratio. Use fixed counts only when replica count is fixed; with autoscaling, compare against desired replicas from the orchestrator.

### Do not use `or vector(0)` to hide missing business metrics

```promql
time() - batch_last_success_timestamp_seconds or vector(0)
```

This injects an **unlabeled 0** when all series vanish. Dashboards can misread it as "job age = 0, just succeeded". Instead, keep **No data** and alert on missing metrics separately.

## 17. Alerting rules: ensuring missing data is never masked

Example rules file for an API cluster and batch job:

```yaml
groups:
  - name: metrics-freshness
    interval: 30s
    rules:
      - alert: ApiMetricsScrapeFailed
        expr: up{job="api"} == 0
        for: 3m
        labels:
          severity: critical
        annotations:
          summary: "Scrape failed on {{ $labels.instance }}"

      - alert: ApiTargetsMissing
        expr: absent(up{job="api"})
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "No targets remaining for job api"

      - alert: ApiRequiredMetricMissing
        expr: |
          (up{job="api"} == 1)
          unless on (job, instance)
          api_requests_total{job="api"}
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Missing api_requests_total metric: {{ $labels.instance }}"

      - alert: BatchLastSuccessTooOld
        expr: |
          time() -
          batch_last_success_timestamp_seconds{job="batch",task="import_orders"}
          > 900
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Batch import_orders has not succeeded for over 15 minutes"
```

The `for` durations and thresholds are **illustrative**; set them per business schedule and incident SLA. If `batch_last_success_timestamp_seconds` **does not exist**, the last alert **never fires**; add a "never succeeded" check using an initialized startup metric.

### Behavior of `for` when an expression turns empty

An alert with `for: 5m` requires the expression to return a firing element across evaluations. If metrics vanish and the vector empties, the alert series disappears and the pending timer resets; **`for` does not turn No data into an active fault**. For full coverage, run external monitoring on Prometheus/rule evaluation and configure appropriate HA.

### Computing age via recording rules

```yaml
groups:
  - name: metric-age-recording
    interval: 30s
    rules:
      - record: instance:up_sample_age_seconds
        expr: |
          time() - timestamp(up{job="api"})

      - record: task:batch_success_age_seconds
        expr: |
          max by (task) (
            time() -
            batch_last_success_timestamp_seconds{job="batch"}
          )
```

Note that a recording rule emits a **new sample stamped with the rule evaluation time**. `timestamp(instance:up_sample_age_seconds)` will be the timestamp of the **recording rule output**, **not** the raw `up` sample timestamp. The stored value `instance:up_sample_age_seconds` itself represents the age computed at rule evaluation time.

With `max by(task)`, verify taking the oldest age across replicas matches business semantics. If a task has multiple producers and needs **any** producer to succeed recently, you may need the **maximum** timestamp across producers before subtracting from `time()`, rather than `max(age)`.

## 18. Grafana: graphing data age without misleading viewers

| Panel | Suggested query | Display |
| --- | --- | --- |
| Sample age per API target | `time()-timestamp(up{job="api"})` | Time series/Stat, unit **seconds** |
| Scrape status per target | `up{job="api"}` | State timeline: 0/1 |
| Last-success event age of job | `time()-batch_last_success_timestamp_seconds{job="batch"}` | Stat/Graph, unit **seconds** |
| Target group absent | `absent(up{job="api"})` | Supporting alert/Stat, not replacing target count |
| Samples in window | `count_over_time(up{job="api"}[10m])` | Sample count/target |
| UTC hour of last event | `hour(batch_last_success_timestamp_seconds{job="batch"})` | Table by task label, **UTC** |

### Sawtooth graphs for sample age are normal

When Prometheus scrapes every 15 seconds, `time()-timestamp(up)` climbs steadily across steps and **drops back** after each new scrape. That is accurate timing data. Never smooth it by accumulating or calling `sum_over_time(timestamp(...))`.

### No data differs from 0 seconds

When a selector goes stale or a metric is absent, `time()-timestamp(metric)` returns **empty**. Never enable "null as zero" just to make graphs look continuous: zero seconds means **a sample arrived right now**, the opposite of "unknown".

Display **No data** or an explicit status, paired with separate panels/alerts for `up`, missing targets, and missing required metrics.

### Panel timezones

Grafana displays timestamps on axes in local timezones. Yet PromQL's `hour()`/`day_of_week()` **always evaluate in UTC**. If a panel requires local scheduling across complex DST rules, handle timezones in the presentation/application layer rather than hardcoding constant offsets in PromQL.

## 19. Inspecting delayed data and clock skew across three layers

### Layer 1: source/exporter

Check `/metrics` to confirm the metric, labels, and timestamp match the contract. If an event timestamp is stale, check whether the batch/job actually succeeded recently rather than refreshing the timestamp on every scrape.

```bash
curl -fsS 'http://exporter.internal:9100/metrics' \
  | grep -E 'batch_last_success_timestamp_seconds|node_time_seconds'
```

Addresses are internal examples; use permitted host/ports. Reaching an endpoint via `curl` from a laptop does not prove Prometheus in another container/pod can reach it.

### Layer 2: Prometheus scrape/TSDB

```promql
up{job="batch"}
scrape_duration_seconds{job="batch"}
scrape_samples_scraped{job="batch"}

time() - timestamp(up{job="batch"})
time() - timestamp(batch_last_success_timestamp_seconds{job="batch"})
```

If `up=1` yet business metrics are missing, inspect instrumentation, target/metric relabeling, labels, and explicit timestamps. If `up=0`, check Target `lastError`, DNS, TLS, auth, and timeouts.

**When a metric vanishes from TSDB instant queries**, its last value did not become 0. Historical samples stay until retention expires, while current instant selectors return empty due to lookback/staleness.

### Layer 3: rules/backend dashboards

- If local Prometheus has fresh samples while Grafana's remote backend lacks recent points, check remote-write queues, receiver lag, and which datasource Grafana queries.
- If a recording rule has gaps, inspect rule evaluations, missed iterations, and ingest timing.
- If a Grafana Stat disagrees with Prometheus Table, compare instant vs range query mode, evaluation time, panel reduction, and timezone.
- When metrics arrive late over remote write, **raising `lookback_delta` alone will not make the receiver ingest samples faster**.

## 20. Hands-on practice: self-verifying without business metrics

This lab requires a running Prometheus accessible via UI or API. The `time()`/`vector()` queries below **do not depend on any metrics in TSDB**, making them ideal for checking types and UTC behavior.

### Step 1 — Inspect evaluation time

In the Prometheus UI, run:

```promql
time()
```

Output is Unix seconds. Switch to a historical instant query:

```bash
curl -fsSG \
  --data-urlencode 'query=time()' \
  --data-urlencode 'time=2024-02-01T00:00:00Z' \
  'http://127.0.0.1:9090/api/v1/query'
```

**Expected:** `1706745600`.

### Step 2 — Test calendar functions standalone

```promql
year(vector(1706745600))
month(vector(1706745600))
day_of_week(vector(1706745600))
days_in_month(vector(1706745600))
hour(vector(1706745600))
```

**Expected:** 2024, 2, 4 (Thursday), 29, 0. If a dashboard renders another date/hour due to local timezone, that **does not alter** PromQL's UTC semantics.

### Step 3 — Distinguish scalar from vector

```promql
time()
vector(time())
hour()
```

**Expected:** `time()` is a scalar; `vector(time())` and `hour()` are unlabeled single-element instant vectors.

### Step 4 — Inspect a live target

```promql
up
timestamp(up)
time() - timestamp(up)
```

Compare `job`/`instance` labels and age in seconds. For a down target, `up=0` can still have a very fresh sample, so never read sample age as health.

### Step 5 — Observe on Graph

Plot `time() - timestamp(up)` over 30 minutes. With `scrape_interval=15s` and a fine enough step, you can see the sawtooth pattern. Plot `up` alongside it to compare scrape health; never stop production exporters intentionally just to test.

### Step 6 — Test absence detection

```promql
absent(up{job="a-job-that-certainly-does-not-exist"})
absent_over_time(up{job="a-job-that-certainly-does-not-exist"}[10m])
```

**Expected:** absent functions return a single element equal to 1 with labels inferred from the selector, rather than synthesizing a fake `up=0`. Swap in an active job name to see the output become empty.

### Step 7 — Verify event age with live data

Only when your environment exposes a `*_last_success_timestamp_seconds` Gauge:

```promql
time() - batch_last_success_timestamp_seconds
time() - timestamp(batch_last_success_timestamp_seconds)
```

Compare both values. If your environment lacks this metric, an empty result is expected; **do not invent timestamps for nonexistent jobs**.

## 21. Scenario exercises and answers

### Exercise 1 — Compute sample age

**Prompt:** PromQL evaluates at Unix time `1704067260`, and the latest selected `up` sample has timestamp `1704067242`. What is the sample age?

**Answer:** `1704067260 - 1704067242 = 18` seconds. Use `time()-timestamp(up)` when a valid sample exists.

### Exercise 2 — Old event, recent exporter scrape

**Prompt:** A batch last succeeded 6 hours ago. The exporter was scraped 5 seconds before the query. Are the two "ages" equal?

**Answer:** No. `time()-timestamp(last_success_metric)` is roughly **5 seconds**; `time()-last_success_metric` is roughly **21,600 seconds**, assuming the Gauge stores event Unix seconds accurately.

### Exercise 3 — Why didn't the sample-age alert fire?

**Prompt:** Alert `time()-timestamp(metric)>600` stayed silent when the metric vanished 20 minutes ago.

**Answer:** The instant selector likely became stale or passed lookback, turning **the entire expression empty**. Add dedicated missing-data rules (`absent`/`absent_over_time` or `up unless metric`) instead of relying solely on age comparisons.

### Exercise 4 — Can `hour(up)` tell scrape hour?

**Answer:** No. `up` values are just 0/1, not Unix timestamps. Use `hour(timestamp(up))` to see the UTC hour of the selected sample.

### Exercise 5 — `time()` in a query for yesterday

**Prompt:** Today you send HTTP `/query` with `time=2024-01-01T00:00:00Z`. Does `time()` return today or the 2024 timestamp?

**Answer:** Returns **1704067200** (the 2024 evaluation timestamp), not current wall time.

### Exercise 6 — Extracting Vietnam local hour

**Prompt:** An event happens at 00:30 on Jan 01 in UTC+7. Does `hour(event_timestamp)` return 0 or 17?

**Answer:** **17**, corresponding to **17:30 UTC of the previous day**. PromQL calendar functions use UTC.

### Exercise 7 — Counter has fresh timestamps but no new requests

**Prompt:** `http_requests_total` keeps exposing 100 across every scrape. `timestamp(http_requests_total)` updates steadily. Can you conclude new requests keep arriving?

**Answer:** No. Fresh sample timestamps only confirm the Counter was scraped; an unchanged Counter means no additional requests were observed on that series during those scrapes. Use `rate(http_requests_total[5m])` for rate and `up` for scrape status.

### Exercise 8 — Why does `timestamp(last_over_time(metric[1h]))` miss the mark?

**Answer:** Because `last_over_time` yields an instant-vector result stamped at evaluation time; the outer `timestamp` is not guaranteed to return the raw sample's original timestamp in the window. If you need the final raw timestamp, consider `ts_of_last_over_time` **when experimental features are enabled**, or inspect source metrics/windows directly.

### Exercise 9 — Detecting a fast Node Exporter clock

**Prompt:** Why might `time()-node_time_seconds` not equal exact clock skew?

**Answer:** Because it includes **sample age** relative to evaluation time. `timestamp(node_time_seconds)-node_time_seconds` isolates the offset between scrape timestamp and host clock more closely, though NTP/chrony and collection latency still need verification.

### Exercise 10 — Three replicas, only one left

**Prompt:** Does `absent(up{job="api"})` alert when two replicas vanish?

**Answer:** No. As long as one `up` series remains, `absent` returns empty. Use an expected count such as `(count(up{job="api"}) or vector(0)) < 3` under a fixed three-replica contract, or compare with orchestrator desired replicas.

### Exercise 11 — Why does `day_of_week()` return an instant vector?

**Answer:** Its default argument is `vector(time())`. The function returns 0–6 for each element of the instant vector, so the result is a single-element instant vector, not a scalar.

### Exercise 12 — Job that has never run

**Prompt:** `time()-job_last_success_timestamp_seconds` returns empty for a newly deployed job. Should you initialize the last-success Gauge to 0?

**Answer:** Do not default it to 0. Expose an initialized status/run counter (`job_runs_total`) plus a start timestamp/schedule contract to alert on "never succeeded". Keep last-success absent until an actual success if that matches your instrumentation contract.

## 22. Common mistakes when designing data-age queries

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `timestamp(metric)` for last business success | Reads **sample** timestamp, not event time | Expose `*_last_success_timestamp_seconds` Gauge and compute `time()-gauge` |
| Relying on `time()-timestamp(metric)>5m` alone | Vector turns empty when stale | Add `absent`, `up unless metric`, or target checks |
| Writing `time()-timestamp(metric[5m])` | `timestamp()` expects instant vector, got range vector | Use instant selector or supported range-timestamp function |
| Writing `hour(time())` | `hour()` expects instant vector, `time()` is scalar | Use `hour()` or `hour(vector(time()))` |
| Writing `hour(up)` | Treats 0/1 as Unix timestamps | Use `hour(timestamp(up))` for sample hour |
| Using `vector(time()) - timestamp(metric)` | Matching failure drops series | Use `time()-timestamp(metric)` |
| Wrapping `last_over_time` in `timestamp` for raw timestamps | Gets expression result timestamp, not guaranteed raw sample time | Use `ts_of_last_over_time` if enabled, or dedicated metric |
| Equating `up=0` with "old sample" | `up=0` can be a brand-new sample | Monitor both `up` and freshness separately |
| Enabling "null as zero" for event age | Displays vanished metrics as "event just happened" | Keep No data and alert on missing metrics |
| Using `hour()` for local DST schedules | Returns UTC while local time shifts | Convert timezones in dashboards/apps |
| Storing epoch milliseconds in `*_timestamp_seconds` | Ages off by thousands of times | Emit epoch seconds in instrumentation |
| Aggregating with `max(age)` when only one fresh producer is needed | Reports age of slowest producer | Match business logic, e.g., `time()-max(timestamp_value)` |
| Using `absent(metric)` to monitor per-replica presence | Surviving replica keeps absent empty | Join with `up` on `job,instance` or inventory |
| Enabling experimental functions without checking flags | Works in dev, breaks in prod | Keep stable fallbacks and test against target versions |

## 23. Dashboard and alerting implementation checklist

1. Clarified whether you need **sample age**, **event age**, **rule output age**, or **remote ingest lag**?
2. Used `time()` for evaluation time, `timestamp(v)` for sample time, and **Gauge value** for event time?
3. Do all timestamps use **Unix seconds** consistently, without millisecond mix-ups?
4. Is `time()` evaluated at "now" or a historical timestamp, with `offset`/`@` accounted for?
5. Distinguished scalar `time()` from instant-vector `timestamp()`?
6. Checked **No data** separately when targets/metrics become stale or vanish?
7. Checked whether `absent` monitors the whole selector or needs per-replica coverage?
8. Remembered `up=0` can still be a **fresh sample** representing a failed scrape?
9. Used `count_over_time`/`present_over_time` strictly for "samples exist in window", not "currently live"?
10. If needing final raw timestamps in a range, verified `last_over_time` limits and experimental status of `ts_of_last_over_time`?
11. Accounted for `hour`, `month`, and `day_of_week` being **UTC** while dashboards may need local timezones?
12. For event age, defined per-batch/task schedules, SLOs, and never-run states?
13. For exporters/hosts, checked NTP, direct timestamps, and `node_time_seconds` when suspecting skew?
14. Avoided high-cardinality labels like `request_id`/`user_id` on last-success timestamps?
15. Separated alerts for scrape error, missing targets, and missing required metrics from overdue events?
16. Verified recording rules for sample age do not obscure tracing back to raw timestamps?
17. Configured Grafana to show No data as No data instead of faking 0 for missing measurements?
18. When using remote write or separate Grafana backends, checked **identical series/timestamps** locally and remotely?
19. Checked exact Prometheus version, feature flags, and PromQL warnings/infos?
20. Tested missed batch runs, down exporters, removed targets, stale samples, and controlled clock skew?

**Conclusion:** `time()` returns **evaluation time**, `timestamp(metric)` returns the **timestamp of the selected sample**, and `*_last_success_timestamp_seconds` metrics should store the **business event timestamp** as the Gauge value. This distinction drives how data age is calculated, how Grafana is read, and how overdue jobs or silent exporters are alerted cleanly. Because instant selectors can **become empty vectors due to lookback and staleness**, never rely solely on `time()-timestamp(metric)>threshold` to catch every data loss scenario. Combining **freshness, availability, inventory, and event age** produces trustworthy observability.

### Official references

- [Prometheus – Querying functions: time, timestamp, vector, and calendar functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Querying basics: instant/range selectors, lookback, and staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – HTTP API: time, query_range, and lookback_delta](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus – Operators: scalar/vector arithmetic and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – Alerting rules: for and missing data cases](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus – Recording rules and evaluation interval](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Configuration: scrape interval, timestamps, and relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)

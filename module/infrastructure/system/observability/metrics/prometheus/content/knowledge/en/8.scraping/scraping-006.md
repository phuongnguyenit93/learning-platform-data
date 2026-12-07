# Target-Provided Timestamps and the honor_timestamps Option in Prometheus

## 1. Why Must Timestamps Be Designed Properly?

Prometheus periodically fetches metrics endpoints using a **pull** model. Each data point stored in the TSDB needs three key components: metric name, label set, and **timestamp**. When rendering Grafana charts, computing `rate()` in PromQL, or evaluating alerting rules, the timestamp determines where a data point sits on the timeline.

Most exporters only emit metric names, labels, and values; Prometheus attaches the timestamp at scrape time. Certain exporters or intermediate systems, however, **provide explicit timestamps** right inside the metrics payload. In that case, the `honor_timestamps` option controls whether Prometheus **keeps the target-provided timestamp** or **records the scrape timestamp**.

Choosing wrongly can cause confusing symptoms:

- The Targets page shows `UP`, yet PromQL returns no new values.
- Charts "freeze," show gaps, or display data in the past.
- Counters suffer duplicate-timestamp errors, out-of-order samples, or fail to compute `rate()` as expected.
- Alerts evaluate stale data as evidence of current status while `up=1` continues reporting successful scrapes.
- A configuration change makes historical data and semantics inconsistent.

This lesson belongs to the **Scraping** chapter of the Prometheus operations module. It connects timestamps to scraping, exporter design, the TSDB, PromQL queries, recording/alerting rules, Grafana, and diagnosing time-series issues.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **scrape time**, **sample timestamp**, **event time**, and **PromQL evaluation time**.
2. Understand the syntax and units of explicit timestamps in Prometheus text exposition format.
3. Explain the effect, default value, and scope of `honor_timestamps`.
4. Predict the impact of `true` vs. `false` on TSDB data.
5. Recognize stale data, clock-skewed timestamps, out-of-order errors, duplicate timestamps, and staleness.
6. Write configurations and PromQL expressions to inspect timestamp health.
7. Choose how to represent event age or batch outcomes while keeping data semantics intact.

## 2. Four Commonly Confused Timestamps

| Concept | Source | Example | Effect |
| --- | --- | --- | --- |
| **Scrape time** | Prometheus performs a collection | `09:00:00` | Timestamp used for samples when the target omits timestamps, or when target timestamps are not honored |
| **Sample timestamp** | Timestamp attached to the sample stored in the TSDB | `08:59:40` or `09:00:00` | Actual position of the sample on the time axis |
| **Event time** | Time when a business event occurred | `08:58:12` | Can be encoded as **the value of a gauge** instead of the sample's timestamp |
| **Evaluation time** | Time when PromQL/rule is evaluated | `09:00:15` | Determines the query window and which available samples are selected |

These timestamps can coincide, though they do not have to.

Example: at `09:00:00` Prometheus scrapes an exporter. The exporter reports the status of a batch job that finished at `08:58:12`. There are at least two ways to represent this:

**Approach A — A metric whose value is the event timestamp, while the sample carries the scrape timestamp:**

```text
# TYPE batch_last_success_timestamp_seconds gauge
batch_last_success_timestamp_seconds 1796518692
```

Here, `1796518692` merely **illustrates the Unix seconds value** the exporter recorded from the success time; it is not a trailing timestamp appended after the sample. Prometheus assigns the sample timestamp from scrape time. To compute event age, use:

```promql
time() - batch_last_success_timestamp_seconds
```

**Approach B — The sample itself carries an explicit timestamp from the exporter:**

```text
# TYPE batch_last_success gauge
batch_last_success 1 1796518692000
```

The number at the end of the line is interpreted as the **sample's** timestamp, not the measured value. With `honor_timestamps: true`, the sample can be written into the TSDB at that timestamp; the value `1` will sit at the specified past timestamp.

For many use cases like "when did the batch job last succeed?", **Approach A is usually much easier to monitor**. Prometheus still scrapes current liveness and can alert on event age directly, without data vanishing from instant queries just because the sample carries an old timestamp.

## 3. Timestamps in Text Metrics Format

In traditional Prometheus text exposition format, each sample has the general form:

```text
metric_name{label_name="label_value"} value [timestamp]
```

Where:

- `metric_name` is a valid metric name.
- The `{...}` label section may be omitted.
- `value` is the float value of the sample.
- `[timestamp]` is an **optional** trailing field representing a Unix timestamp in **milliseconds** for traditional text exposition (Prometheus text 0.0.4).

Two text sample examples:

```text
# HELP queue_depth Number of queued items
# TYPE queue_depth gauge
queue_depth{queue="payments"} 12
queue_depth{queue="refunds"} 7 1796518800000
```

The first sample has no explicit timestamp. The second has a trailing timestamp of `1796518800000` (milliseconds since Unix epoch).

**Distinguish formats:** other exposition protocols and versions, especially OpenMetrics, may specify different timestamp syntax or units. Never paste Unix seconds into the text format's timestamp field expecting Prometheus to treat it as milliseconds. When building exporters, use compatible instrumentation libraries and encoders rather than hand-crafting text payloads when possible.

### 3.1. Unix Seconds and Unix Milliseconds Differ by a Factor of 1,000

```text
Unix seconds       : 1796518800
Unix milliseconds  : 1796518800000
```

Some language libraries return `time.time()` in seconds while some APIs return milliseconds. If the unit is wrong, samples may land very far from the present time. The system will exhibit overly old data, future timestamps, or ingestion rejections.

### 3.2. A Sample Timestamp Is Not a Label

Example to **avoid**:

```text
queue_depth{queue="payments",timestamp="1796518800000"} 12
```

In this case, `timestamp` is just a **string label**. If its value changes on every scrape, Prometheus creates new label sets, risking cardinality growth and series churn. It does not replace the actual TSDB sample timestamp field.

To record "when a task last succeeded," use a **gauge whose value is Unix seconds**, conventionally named `*_timestamp_seconds`, and let Prometheus attach normal scrape timestamps.

## 4. What Does Prometheus Do by Default When the Target Omits Timestamps?

For most application exporters, the payload looks like:

```text
# TYPE http_requests_total counter
http_requests_total{method="GET",status="200"} 5284
```

There is no timestamp field after the value. Prometheus chooses the sample timestamp based on scrape time. Depending on completion timing and internal scrape handling, do not assume it matches the exact wall-clock time of an external `curl` command.

Basic flow:

```mermaid
flowchart TD
    A["Prometheus starts scraping target"] --> B["HTTP GET /metrics"]
    B --> C{"Does sample have an explicit timestamp?"}
    C -->|"No"| D["Use scrape timestamp"]
    C -->|"Yes"| E{"honor_timestamps?"}
    E -->|"true"| F["Keep target-provided timestamp"]
    E -->|"false"| D
    D --> G["Validate, ingest into TSDB"]
    F --> G
    G --> H["PromQL, Rules, Grafana"]
```

When an exporter does not emit explicit timestamps, `honor_timestamps: true` and `false` produce the same **timestamp source**: Prometheus attaches the scrape timestamp itself.

Therefore, most web applications and common exporters do not need `honor_timestamps` set explicitly. Understanding how explicit timestamps behave is more valuable than blindly setting this option on every job out of habit.

## 5. How Do `honor_timestamps: true` and `false` Differ?

`honor_timestamps` is an option in a **job's scrape config**. Prometheus's default value is **`true`**.

| Situation | `honor_timestamps: true` | `honor_timestamps: false` |
| --- | --- | --- |
| Target **does not** attach explicit timestamps | Uses scrape timestamp | Uses scrape timestamp |
| Target provides valid explicit timestamps | **Keeps** target-provided timestamp | **Ignores** target timestamp, uses scrape timestamp |
| Target repeats the exact same timestamp repeatedly | Does not synthesize new time points merely from re-scraping | Each scrape records a new sample at the new scrape timestamp |
| Exporter has clock-skewed timestamps | May store past/future data, be rejected, or be hard to query depending on skew | Places samples at scrape time, though this can mask event-time skew |
| Data intentionally reports state at a past time | Preserves original timestamp semantics if accepted by TSDB | Interprets old value as if measured at the current scrape time |

Example configuration keeping the default:

```yaml
scrape_configs:
  - job_name: checkout-api
    honor_timestamps: true
    scrape_interval: 15s
    static_configs:
      - targets: ["checkout.internal:8080"]
```

To ignore target timestamps:

```yaml
scrape_configs:
  - job_name: checkout-api
    honor_timestamps: false
    scrape_interval: 15s
    static_configs:
      - targets: ["checkout.internal:8080"]
```

With multiple jobs, each job can choose independently; there is no need to disable `honor_timestamps` across all of Prometheus just because one exporter misbehaves.

### 5.1. Timeline Example

Suppose an exporter outputs:

```text
payment_batch_size 42 1796518780000
```

While Prometheus scrapes the target at timestamp `1796518800000` (20 seconds later).

- With `honor_timestamps: true`, the TSDB receives the sample at timestamp **`1796518780000`** if it passes active ingestion checks.
- With `honor_timestamps: false`, the TSDB writes the sample at the scrape timestamp, here **`1796518800000`**.
- The metric value remains `42`. The option changes **when the sample is recorded**, not the `value` or the label set.

Remember that Prometheus can enforce timestamp validity checks on write. `honor_timestamps: true` does not guarantee arbitrary timestamps will be stored successfully.

### 5.2. Do Not Confuse with `honor_labels`

`honor_timestamps` and `honor_labels` solve two separate problems:

| Option | Controls | Example |
| --- | --- | --- |
| `honor_timestamps` | Keep or discard explicit timestamps in target samples | Sample carries a timestamp from 20 seconds ago |
| `honor_labels` | How to resolve collisions between exporter labels and target labels | Exporter emits `job`/`instance` itself |

Setting `honor_labels: true` **does not** mean exporter timestamps take precedence. Likewise, setting `honor_timestamps: false` does not change how `job` or `instance` labels are resolved.

## 6. When Should Exporter Timestamps Be Kept?

Keeping explicit timestamps can make sense when **the actual measurement time differs significantly from when Prometheus scrapes**, and preserving that original timestamp is a data requirement.

Examples:

- A sensor generates periodic readings at exact times, and a gateway relays delayed data to an exporter.
- An external source collects in batches and provides values alongside original measurement timestamps.
- A bridge/adapter defines clear timestamp semantics with controlled latency and guaranteed ordering.

In these cases, operators must first verify:

1. Do target timestamps use the right **unit and UTC epoch alignment**?
2. Are source clocks synchronized?
3. Are samples emitted in non-decreasing timestamp order per series?
4. Is the delay larger than the **lookback** window of instant queries?
5. Does delayed data handling match current TSDB ingestion capabilities and policies?
6. When the source stops updating yet the exporter keeps returning the same data, how should dashboards and alerts interpret that?

Test delays, duplicates, network loss, and clock changes before adopting target timestamps in production monitoring design.

### 6.1. Batch Data with Old Event Times: Which Metric to Choose?

For "when did the batch last finish successfully?", the following pattern is usually simpler and easier to monitor:

```text
# TYPE batch_last_success_timestamp_seconds gauge
batch_last_success_timestamp_seconds 1796518692
```

Prometheus stores the **value** `1796518692` as Unix seconds inside a gauge metric, while the sample timestamp is assigned at scrape time. An alert checking age:

```promql
time() - batch_last_success_timestamp_seconds > 600
```

This separates two meanings:

- The exporter is still **alive and scrapeable**.
- The **most recent success** happened more than 10 minutes ago.

If you instead put the old event timestamp at the end of the sample, instant queries may stop seeing the sample once it falls outside the lookback window; the age alert may fail to fire as intended.

### 6.2. Why Should Ordinary Exporters Avoid Explicit Timestamps?

Most request counters, latency histograms, RAM/CPU gauges, and connection states should be scraped as **snapshots of current state**. Embedding manual timestamps in every sample adds clock-sync overhead and ingestion failure modes with little operational benefit.

Standard Prometheus client libraries normally emit metrics in the right format and let Prometheus attach scrape timestamps. Leverage this rather than generating Unix timestamps for every metric.

## 7. When Should `honor_timestamps: false` Be Considered?

`honor_timestamps: false` is a deliberate choice when Prometheus needs to treat data as **state observed at scrape time**, regardless of the timestamp declared by the target. For example:

- A legacy exporter that cannot be updated immediately always attaches badly formatted or clock-skewed timestamps.
- An endpoint intended as a snapshot of current state emits unnecessary, constantly repeated timestamps.
- You need to isolate a job with abnormal timestamps while investigating the root cause.

Still, this **is not the right fix for every source**. If a measurement was genuinely taken at `08:00` and only exposed at `09:00`, recording it at `09:00` makes charts look as though it was freshly measured then. That can mislead readers about data freshness, shift change points, and distort rate queries.

**Decision rule:** fix or clarify timestamp semantics at the exporter first. Change `honor_timestamps` only after confirming the data source and consumer expectations.

## 8. Successful Scrape Does Not Mean Sample Timestamps Are Fresh

The `up` metric is a scrape indicator generated by Prometheus:

```promql
up{job="checkout-api"}
```

- `1`: the most recent scrape of the target succeeded.
- `0`: the most recent scrape failed.
- No active `up` series: the target may have been dropped by discovery, not yet appeared, or the query does not match.

When an exporter returns HTTP 200 yet keeps emitting **the exact same samples with old timestamps**, `up` can still be `1`. That proves only that the scrape path works; **it does not confirm business metric data is up to date**.

Example:

```text
# Every 15 seconds the exporter returns the exact same line:
queue_backlog 25 1796518800000
```

With `honor_timestamps: true`, new scrapes do not change the timestamp `1796518800000`. Instant queries later stop seeing this value once it moves beyond lookback. With `honor_timestamps: false`, Prometheus writes new samples at scrape time, making backlog `25` continue looking fresh—even though the exporter has not actually updated the value.

Therefore, if a metric must reflect **measurement freshness**, add a dedicated freshness signal (such as a `last_update_timestamp_seconds` gauge) and check it separately.

## 9. Lookback, Staleness, and Metrics with Explicit Timestamps

In an instant-vector query, Prometheus searches for the latest sample at or before the query evaluation time within a **lookback window**. The default is commonly around **5 minutes**, though it can vary by configuration or query context.

If the current scrape returns a sample with a timestamp from 20 minutes ago, an instant query at the current time **will not automatically display that sample** just because the HTTP scrape succeeded. With `honor_timestamps: true`, the sample still carries the 20-minute-old timestamp, so it can fall outside lookback.

### 9.1. Staleness Markers Are Not the Value 0

Prometheus marks series that are no longer active (*staleness*). These markers are not `0` and normally do not show up as numeric samples in PromQL.

Distinguish clearly:

| Situation | Observable result | Interpretation |
| --- | --- | --- |
| Target active, scrape OK, exporter emits samples without timestamps | Fresh sample at scrape timestamp | Current state is sampled |
| Target active, scrape OK, exporter emits old explicit timestamps | Sample may be missing in instant queries | Data timestamp is too old for lookback |
| Target active, scrape fails | `up=0`; exporter series may be marked stale | Collection path failure, different from an old measurement |
| Target no longer active after discovery | Target series may become stale and vanish | Does not automatically generate `up=0` for a removed target |
| Exporter repeats stale values with scrape timestamps | Chart keeps plotting regular points | Does not prove the business source is updating |

### 9.2. The `track_timestamps_staleness` Option

Some Prometheus versions support `track_timestamps_staleness` in `scrape_config`, intended to track staleness for series with explicit timestamps when targets stop emitting them. On supporting configurations, the default is typically `false`.

Illustrative example when your environment's version supports it:

```yaml
scrape_configs:
  - job_name: delayed-measurements
    honor_timestamps: true
    track_timestamps_staleness: true
    static_configs:
      - targets: ["gateway.internal:9200"]
```

**Do not equate the two options:**

- `honor_timestamps` decides which timestamp is used for samples the target actually emits.
- `track_timestamps_staleness` concerns marking staleness for explicit-timestamp series when they disappear from the response.

Before enabling it, check the configuration documentation for **the exact Prometheus version running** and verify with `promtool check config`. Staleness behavior and timestamp handling can have version-specific details; do not assume this option fixes every delayed-data problem.

### 9.3. Do Not Use `up` to Measure Business Measurement Age

If the requirement is "the batch job must have a fresh result within 10 minutes," use a metric representing the last success timestamp:

```promql
time() - batch_last_success_timestamp_seconds > 600
```

And separate the scrape availability alert:

```promql
up{job="batch-exporter"} == 0
```

When a timestamp-value metric disappears, the first expression will also return no series; to detect **missing data altogether**, add a dedicated missing-data condition (such as `absent()` scoped as expected) alongside clear inventory/target rules.

## 10. Old, Duplicate, and Out-of-Order Timestamps: Why Does the TSDB Reject Samples?

For each series, the Prometheus TSDB enforces rules on timestamp validity and sample ordering. Common situations include:

1. **Out-of-order sample:** a sample arrives later with a timestamp smaller than an already-stored sample for the same series, outside the system's out-of-order acceptance policy/window.
2. **Duplicate sample for timestamp:** two samples for the same series at the exact same timestamp carry different values.
3. **Out-of-bounds/too-old sample:** the timestamp lies outside the range accepted by the TSDB, e.g., older than retention or the active ingestion window.
4. **Sample too far in the future:** the timestamp violates current time bounds and system limits.
5. **Invalid timestamp/wrong unit:** an exporter puts Unix seconds where milliseconds are required, or malformed formatting.

Example of an exporter emitting for the same series:

```text
temperature_celsius{sensor="a"} 25 1796518800000
temperature_celsius{sensor="a"} 28 1796518740000
```

If these two samples are fed into the TSDB in that order and the TSDB is not configured to accept out-of-order samples, the second sample with an earlier timestamp than the first can be rejected.

**Important note:** exact ingestion behavior on error, out-of-order ingestion support, and related metrics/logs depend on the Prometheus version, TSDB configuration, and specific pipeline. Inspect logs, self-metrics, and query results rather than assuming an entire scrape was rejected or all samples were lost.

### 10.1. Duplicate Timestamps Are Not Always Errors

If two scrapes return **the same timestamp and the same value**, Prometheus can treat them as a repeated data point at the same time rather than creating a new point. However, if the timestamp matches while the value differs, the data may be rejected because a single series cannot have two different values at the exact same timestamp.

Do not work around this by adding a request ID as a metric label: that only avoids collisions through **high cardinality**, breaking metric design.

### 10.2. Unsynchronized Clocks

An exporter might read timestamps from a host, gateway, or data source with clock skew. If the host clock lags 8 minutes behind Prometheus, a gauge with explicit timestamps may fail to appear in current instant queries. If the host clock runs fast, the TSDB may receive future samples or enforce bounds, causing hard-to-explain behavior.

Check source host time synchronization (such as NTP), UTC alignment, timestamp units, and the offset between measurement time and scrape time. Setting `honor_timestamps: false` can mask ingestion symptoms, yet loses the original measurement time semantics.

## 11. PromQL to Inspect Timestamps and Data Age

### 11.1. Inspecting Actual Sample Timestamps

PromQL provides the function:

```promql
timestamp(queue_backlog{job="queue-exporter"})
```

`timestamp()` returns the timestamp of **the selected sample** in **seconds** since Unix epoch. This is not a label named `timestamp` and not the gauge's value.

Example checking sample age:

```promql
time() - timestamp(queue_backlog{job="queue-exporter"})
```

- `time()` returns the PromQL evaluation time in Unix seconds.
- `timestamp(...)` returns the stored sample timestamp for the instant vector.
- Their difference shows the sample's age at query time.

When `honor_timestamps: true` and the exporter emits a 2-minute-old sample, the result can be near `120` seconds. When `honor_timestamps: false` and a scrape occurred recently, the result will be near the elapsed time since the latest scrape.

**Limitation:** if the sample is too old so the instant vector no longer appears within lookback, the expression above returns no series either. Thus, it does not automatically catch all cases of "data missing for too long."

### 11.2. Distinguishing Sample Age from Event Age

Compare two expressions:

```promql
time() - timestamp(batch_last_success_timestamp_seconds)
```

```promql
time() - batch_last_success_timestamp_seconds
```

They are **completely different**.

The first measures seconds since the **scraped/ingested sample's timestamp**. The second measures seconds since the **event time stored in the gauge's value**. For example, if the exporter scrapes cleanly yet the batch has not run for an hour:

- `time() - timestamp(batch_last_success_timestamp_seconds)` might be around 10 seconds.
- `time() - batch_last_success_timestamp_seconds` will be close to 3,600 seconds.

For monitoring periodic jobs, the second expression answers "how long has it been since the batch last completed?".

### 11.3. Range Queries and `rate()`

Example:

```promql
rate(http_requests_total{job="checkout-api"}[5m])
```

`rate()` selects samples whose timestamps fall inside the 5-minute window, not based on HTTP scrape time if the target attached different explicit timestamps. If samples are old, duplicated, or missing after ingestion, the calculation may lack enough samples, return empty results, or become unstable.

For HTTP counters, the standard practice is letting Prometheus assign scrape timestamps rather than emitting custom timestamps on every counter increment.

For classic histograms:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket{job="checkout-api"}[5m])
  )
)
```

Buckets are likewise affected by sample timestamps. Attaching old timestamps can push histogram samples outside the `[5m]` window even when the target scrapes cleanly.

### 11.4. Checking for Missing Series

To check whether no `queue_backlog` samples arrived over a 10-minute period:

```promql
absent_over_time(queue_backlog{job="queue-exporter"}[10m])
```

This expression helps detect missing samples over a range, though you must choose the right matcher and remember it only signals **no matching series** in that range. If the job has many queues and one expected queue is missing, you need an expected queue list or identifier check to catch it accurately.

## 12. Lab: Scraping the Same Endpoint with Different `honor_timestamps` Settings

We will create a tiny test exporter that intentionally emits a **fixed timestamp**. Two Prometheus jobs scrape the same endpoint: one honors timestamps, and the other ignores them.

This exercise is **for local environments only**. It uses Python's standard library to create an HTTP endpoint without external packages; never run this experiment on a production Prometheus instance.

### 12.1. Create an Exporter with a Fixed Timestamp

Save the example below as `fixed_timestamp_exporter.py` in a local lab folder:

```python
from http.server import BaseHTTPRequestHandler, HTTPServer
import time

# Intentionally fixed at process startup time.
FIXED_TIMESTAMP_MS = int(time.time() * 1000)

class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_response(404)
            self.end_headers()
            return

        body = (
            "# HELP lab_measurement A gauge with explicit fixed timestamp\n"
            "# TYPE lab_measurement gauge\n"
            f"lab_measurement{{source=\"demo\"}} 42 {FIXED_TIMESTAMP_MS}\n"
        ).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

HTTPServer(("127.0.0.1", 8008), MetricsHandler).serve_forever()
```

Run it:

```bash
python3 fixed_timestamp_exporter.py
```

Open another terminal to verify:

```bash
curl -fsS http://127.0.0.1:8008/metrics
```

Every time you query the endpoint, the value is `42` and the trailing timestamp **stays unchanged** until the exporter restarts. This simulates a source repeatedly returning an old measurement.

### 12.2. Configure Two Scrape Jobs

If Prometheus runs locally on port `9090`, add two jobs under `scrape_configs` in your lab config file:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: honor-true
    honor_timestamps: true
    static_configs:
      - targets: ["127.0.0.1:8008"]

  - job_name: honor-false
    honor_timestamps: false
    static_configs:
      - targets: ["127.0.0.1:8008"]
```

These are two separate jobs hitting the same endpoint for comparison. The two series are distinguished by the `job` label so they do not collide as the same series. Scraping the same endpoint twice like this is strictly for lab demonstration, not recommended for production.

Validate:

```bash
promtool check config prometheus.yml
```

Then reload or restart Prometheus according to your environment's mechanism. Check the Targets page to verify both jobs are scraping cleanly.

### 12.3. Compare Immediately After Startup

Run:

```promql
up{job=~"honor-true|honor-false"}
```

When the endpoint is running, both jobs should show `up=1`.

Next, query:

```promql
timestamp(lab_measurement{job="honor-true"})
```

```promql
timestamp(lab_measurement{job="honor-false"})
```

Expected:

- For `honor-true`, the sample timestamp is when the exporter started.
- For `honor-false`, the sample timestamp is the most recent scrape time.
- Because the exporter always emits the same timestamp and value, the `honor-true` job does not advance along the timeline just because new scrapes occur.

You can check sample age:

```promql
time() - timestamp(lab_measurement{job="honor-true"})
```

```promql
time() - timestamp(lab_measurement{job="honor-false"})
```

### 12.4. Observe After the Timestamp Becomes Stale

Leave the exporter running across multiple scrape cycles. Once the fixed timestamp ages past the typical lookback window (default ~5 minutes), the instant query `lab_measurement{job="honor-true"}` **may stop returning results** even though `up{job="honor-true"}` remains `1`.

Meanwhile, `lab_measurement{job="honor-false"}` continues receiving samples with fresh timestamps on every successful scrape.

Key takeaway: **"the target scraped successfully" and "the business metric has samples with fresh timestamps" are two different things**.

To view the history of the job honoring timestamps, use a range selector covering the old sample timestamp, e.g., a sufficiently long window:

```promql
lab_measurement{job="honor-true"}[15m]
```

15 minutes is illustrative; choose a range that covers the emitted timestamp. If the timestamp was too old and rejected, or already expired from retention, the query will not find it either.

### 12.5. Lab Cleanup

Stop the exporter with Ctrl+C; restore your test Prometheus configuration as needed, run `promtool check config`, and reload/restart. Once the jobs are removed from configuration, their series gradually drop out of instant queries via staleness, while historical data remains subject to retention.

## 13. Diagnosing Timestamp Issues in Operations

| Symptom | Possible explanation | What to check |
| --- | --- | --- |
| Targets `UP` yet metric disappears from instant queries | Exporter returns explicit timestamps older than lookback | Inspect `/metrics` text, `honor_timestamps`, range queries, and source timestamps |
| Grafana shows a point in the past despite continuous scraping | Client keeps emitting the same sample timestamp | Compare `timestamp(metric)` with `time()`, inspect exporter |
| Counter `rate()` is empty | Not enough ingested samples with distinct timestamps in the window | Check scrape interval, explicit timestamps, out-of-order errors, and `rate` window |
| TSDB reports out-of-order samples | Timestamps for the same series go backward or multiple sources write the same label set | Check clocks, emission order, label sets, and ingestion logs |
| Duplicate timestamp errors | Same series/timestamp sent with differing values | Audit exporters emitting repeated timestamps with changing values |
| Samples rejected as too old/too far in future | Timestamp outside ingestion window or clock skew | Check Unix unit, NTP, retention, and TSDB config |
| "Stale batch" alert does not fire | Sample already fell outside lookback so expression returns no series | Use a `*_last_success_timestamp_seconds` gauge storing event time in **value**, add absent checks |
| Data "recovers" when setting `honor_timestamps: false` | Prometheus discards old timestamps and uses scrape time | Re-evaluate data semantics; fix exporter if source really stopped updating |
| Some series vanish while job remains active | Exporter stopped emitting a metric subset or metric relabeling dropped them | Compare payload, labels, metric relabeling, staleness, and dashboards |

### 13.1. Ordered Investigation Procedure

1. Open **Status → Targets**: is the target active, what are `up` and the current scrape error?
2. Query the `/metrics` endpoint directly from an environment reachable by Prometheus; check whether lines end with explicit timestamps.
3. Check the job's effective config: is `honor_timestamps` `true`, `false`, or default?
4. Use `timestamp(metric)` and `time() - timestamp(metric)` if the instant vector is still present.
5. Use an appropriate range query to locate samples with past timestamps.
6. Check ingestion logs, rejected-sample metrics, system clocks, and Unix timestamp units.
7. Clarify the business requirement: do you need **sample age** or **event age**? If event age, consider `*_timestamp_seconds`.
8. After fixing, compare `up`, series counts, sample counts, Grafana panels, and recording/alerting rule results.

### 13.2. Scrape Metrics That Help Isolate the Failure Layer

Prometheus automatically generates metrics such as:

```promql
up{job="checkout-api"}
```

```promql
scrape_duration_seconds{job="checkout-api"}
```

```promql
scrape_samples_scraped{job="checkout-api"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
```

- `up` shows scrape outcome.
- `scrape_duration_seconds` spots slow scrapes.
- `scrape_samples_scraped` shows samples read from the target before metric relabeling.
- `scrape_samples_post_metric_relabeling` shows samples remaining after metric relabeling.

These help distinguish empty/unreachable targets from targets returning metric payloads. However, these metrics **do not by themselves guarantee** every sample in the payload was ingested cleanly with a valid timestamp. When suspecting timestamp issues, always inspect logs and TSDB signals.

## 14. Impact on Rules, Dashboards, and Cardinality

### 14.1. Recording Rules Process Samples by TSDB Time

Recording rule:

```yaml
groups:
  - name: checkout-rates
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total[5m])
          )
```

The rule runs on its evaluation schedule, yet `rate` reads **already-stored points** with their timestamps. If an exporter emits past timestamps and `honor_timestamps: true`, changing `evaluation_interval` does not make old points fresher.

Similarly, a Grafana dashboard refreshing every 5 seconds cannot create fresh points in the TSDB when an exporter keeps sending the same stale timestamp.

### 14.2. Alerts Can Go Silent When Series Vanish

Consider:

```promql
time() - timestamp(batch_result{job="batch-exporter"}) > 300
```

If `batch_result` is no longer present in the instant vector because it is too old, the expression may generate no alert instances at all. Data-quality monitoring should distinguish:

- Whether scraping works: `up`.
- Whether business values are updating: `last_update_timestamp_seconds` or an appropriate counter/gauge.
- Whether expected series exist: `absent()`/`absent_over_time()` combined with expected target identities.

A sound strategy is **using a currently scraped snapshot gauge storing the event's Unix seconds in its value**. The alert `time() - last_update_timestamp_seconds` continues having data until the exporter becomes unscrapeable or stops emitting the metric.

### 14.3. Never Solve Timestamps with Dynamic Labels

Do not add labels such as:

```text
measurement_timestamp="1796518800000"
request_id="req-unique-123"
```

to force Prometheus to accept data into separate series. That is an anti-pattern that multiplies **cardinality**, increases churn, pressures RAM/TSDB, and renders aggregate queries meaningless.

Timestamps should be expressed via **the sample timestamp** or via **a metric value storing the business event time** depending on the goal—never via a label changing on every measurement.

## 15. `honor_timestamps` Decision Matrix

| Source type | Initial recommendation | Rationale and conditions |
| --- | --- | --- |
| Standard exporters for HTTP apps, hosts, JVMs | No override needed; use default behavior and ideally omit explicit timestamps | Prometheus attaches scrape time; simple for `rate` and current monitoring |
| Batch exporter reporting only last completion time | Use a `*_timestamp_seconds` gauge storing event time; avoid forcing sample timestamp to event time | Easy to alert on data age in PromQL even when batch jobs sit idle |
| Gateway legitimately storing delayed readings with original timestamps | Consider `honor_timestamps: true` after verifying timestamps and TSDB behavior | Preserves true measurement time; accepts lookback and ingestion complexity |
| Legacy exporter emitting wrong timestamps while data is actually current state | Consider temporarily setting `honor_timestamps: false` on the job | Re-anchors samples to scrape time; fix source to avoid semantic loss |
| Exporter returns stale timestamps because upstream stopped updating | Do not hastily disable `honor_timestamps` to hide symptoms | Alert on stale source and fix the pipeline; ensure dashboards show truth |
| Future timestamps or clock skew | Fix time units and clock synchronization first | Toggling the option does not replace fixing the root cause |

Unless there is a clear requirement for backdated historical data, **letting Prometheus assign timestamps at scrape time and exposing a dedicated metric for event time** is usually the easiest design to operate.

## 16. Self-Assessment Exercises

**Exercise 1 — Determine Sample Time**

A target is scraped at 10:00:00 and emits:

```text
queue_depth 18 1796518790000
```

If `1796518790000` corresponds to a time before the scrape:

1. What will the sample's timestamp be with `honor_timestamps: true`?
2. What changes with `honor_timestamps: false`?
3. Does `queue_depth`'s value change?

*Hint:* With `true`, it uses the explicit timestamp if accepted by the TSDB; with `false`, it uses the scrape timestamp; the value remains `18`.

**Exercise 2 — Two Questions About Time**

An exporter emits:

```text
batch_last_success_timestamp_seconds 1796518500
```

Explain the difference between:

```promql
time() - timestamp(batch_last_success_timestamp_seconds)
```

and:

```promql
time() - batch_last_success_timestamp_seconds
```

*Hint:* The first measures the age of the data point in the TSDB; the second measures the age of the batch event.

**Exercise 3 — `up=1` Yet Metric Missing**

An exporter repeatedly returns `lab_measurement 42 <fixed timestamp>`. After more than 5 minutes, `up=1` yet an instant query `lab_measurement` returns nothing under default lookback. List at least three checks to run.

*Hint:* Inspect payload, `honor_timestamps`, sample timestamp, and range queries; also check ingestion logs and source clocks.

**Exercise 4 — Counter `rate`**

Why does a steadily increasing counter yield no result for `rate(counter[5m])` when the exporter attaches overly old sample timestamps?

*Hint:* Range vectors select samples by their stored timestamps, not by the count of successful HTTP scrapes.

**Exercise 5 — Modeling Choice for Batch Jobs**

Requirement: alert if a batch job has not succeeded in 15 minutes while the exporter stays running. You choose:

A. Add a different `batch_run_id` label on every run.

B. Set the sample timestamp of `batch_success=1` to the batch run time and keep scraping it forever.

C. Emit a gauge `batch_last_success_timestamp_seconds` whose **value** is Unix seconds of the last successful run and let Prometheus attach scrape timestamps.

*Answer:* C. Use `time() - batch_last_success_timestamp_seconds > 900`, adding checks for missing targets/metrics as needed.

**Exercise 6 — Duplicate Timestamp Error**

Two submissions send the same series with the same timestamp but different values. Why might the TSDB reject this?

*Hint:* A time series cannot hold two inconsistent values at the exact same timestamp in the standard data model.

## 17. Key Takeaways

- During scraping, Prometheus receives samples with or without explicit timestamps. Timestamps determine **where samples sit on the timeline** in the TSDB and PromQL.
- **`honor_timestamps: true` is the default**: samples with explicit timestamps use the target-provided timestamp; samples without one use scrape time. With `false`, Prometheus ignores target timestamps.
- `honor_timestamps` handles **time**, completely separate from `honor_labels`, which handles **label** collisions.
- `up=1` proves a scrape succeeded, not that business metrics carry **fresh sample timestamps**.
- Overly old samples can drop out of instant vectors due to lookback; backward timestamps, inconsistent duplicates, or clock skew can trigger ingestion errors.
- Distinguish **sample timestamp** from **a gauge value representing an event timestamp**. For "last batch completion time," a `*_timestamp_seconds` gauge is usually much easier to query and alert on.
- Never use `user_id`, `request_id`, or changing timestamps as labels to dodge ingestion errors: they cause high cardinality and severe series churn.
- When choosing `honor_timestamps`, evaluate measurement semantics, practical timestamp storage, lookback/staleness rules, PromQL/rule consequences, and dashboard accuracy.

### Official References

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `honor_timestamps`, `track_timestamps_staleness`, and scrape configuration.
- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/) — metric sample structure and timestamp field in text format.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/) — metric names, labels, timestamps, and time series.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — lookback and staleness in instant/range queries.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `timestamp()`, `time()`, `rate()`, and `absent_over_time()`.

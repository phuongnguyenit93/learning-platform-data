# Recognizing Misused Metric Types When Measuring Requests, Queues, or Latency

A system can **scrape successfully and render Grafana charts, yet yield completely wrong operational conclusions**. The root cause sometimes lies in picking the wrong metric type during application instrumentation: counting requests with a Gauge, measuring pending jobs with a Counter, or recording latency as a single average value. Prometheus stores whatever data the application exposes; it cannot recover information lost by the measurement type.

This lesson belongs to the **Metric Types** chapter of module `OBSERVABILITY_METRICS_PROMETHEUS`. To effectively operate the pipeline of time-series collection, scrape/discovery/relabeling, PromQL, recording/alerting rules, Grafana, and TSDB, you must distinguish **cumulative events**, **current state**, and **measurement distributions**. That also governs SLO accuracy, alerting, cardinality cost, and troubleshooting when dashboards display anomalous numbers.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Select the right **Counter, Gauge, Histogram, or Summary** for request counts, in-flight requests, queue length, completed jobs, and latency.
2. Spot common symptoms of a poorly chosen metric: Counters dropping without resets, Gauges queried with `rate()`, mean latency masking long tails, and p95 summed or averaged across replicas.
3. Correctly read `_total`, `_bucket`, `_sum`, `_count` series and `le` labels; compute request rate, backlog, p95 latency, and SLO compliance ratio in PromQL.
4. Distinguish **classic histograms**, **native histograms**, and **summaries** by aggregability, time-window selection, error characteristics, and series count.
5. Design verifiable instrumentation, dashboard, and alerting examples while controlling TSDB and cardinality impact.

## 2. Rules for Selecting Metric Type by Quantity Semantics

| Question to Answer | Suitable Metric Type | Example Metric Name | Correct Way to Read |
|---|---|---|---|
| How many total requests have been processed since process start? | **Counter** | `checkout_http_requests_total` | `rate()` for requests/s, `increase()` to estimate requests in an interval |
| How many requests are **currently processing right now**? | **Gauge** | `checkout_http_requests_in_flight` | Current value; `max_over_time()` if needing peak among scraped samples |
| How many jobs are currently in the queue? | **Gauge** | `checkout_queue_depth` | Current value per queue; do not use `rate()` to infer throughput |
| Total jobs enqueued / processed / failed? | **Separate Counters** | `checkout_queue_enqueued_total`, `checkout_queue_processed_total` | `rate()` or `increase()` per event stream |
| How long has the oldest job in the queue been waiting? | **Gauge** | `checkout_queue_oldest_job_age_seconds` | Seconds at scrape time; measures backlog state |
| How long does each job wait from enqueue until processing starts? | **Histogram** (preferred for distribution/aggregation) | `checkout_queue_wait_duration_seconds` | Quantiles, mean, ratio below threshold |
| What is the API p95 latency across all 10 replicas? | **Histogram** | `checkout_http_request_duration_seconds` | Merge distributions, then compute p95 |
| Need a quantile computed directly in one process without merging instances? | **Summary** with configured quantiles | `checkout_batch_duration_seconds` | Read client quantile, understand calculation window and limits |

**Core rule:** a quantity that only **increases or resets** when a Counter lifecycle restarts → Counter; can rise and fall as a **current state** → Gauge; need the **distribution of many observations** → Histogram (or Summary under suitable conditions).

### Metric Type and Time Series Are Not the Same Concept

Prometheus stores time series with metric name, label set, timestamp, and value. Text exposition typically includes `# TYPE` metadata, for example:

```text
# HELP checkout_http_requests_total Total HTTP requests handled.
# TYPE checkout_http_requests_total counter
checkout_http_requests_total{route="/checkout",status="200"} 18520

# HELP checkout_queue_depth Jobs waiting in queue.
# TYPE checkout_queue_depth gauge
checkout_queue_depth{queue="payments"} 37
```

For ordinary **float samples**, the PromQL engine does not strictly enforce Counter/Gauge types on every operation. You can write `rate(checkout_queue_depth[5m])` and get a number, yet **that number does not become throughput** merely because the query runs. **Native histogram samples** carry explicit counter/gauge flavor info; operations on them can catch some misuses. Therefore, always inspect the **meaning and update behavior at the source**, rather than inferring solely from dashboards.

## 3. Measuring Requests: Counter, Not a Resetting Gauge

### 3.1. Requests That Happened Are Cumulative Events

Each time an HTTP request to be counted arrives, the application **increments a Counter by 1** (or by actual event count) and does not decrement it when the response finishes:

```text
# TYPE checkout_http_requests_total counter
checkout_http_requests_total{route="/checkout",status="200"} 1000
```

After 15 seconds, the value might be `1060`. The difference shows more requests occurred; it does not mean the application **is handling 1,060 concurrent requests**. When the process restarts, the Counter can start over at 0; Prometheus handles normal resets when using appropriate functions.

PromQL for **average requests per second** over a 5-minute window:

```promql
sum by (route) (
  rate(checkout_http_requests_total{job="checkout"}[5m])
)
```

To estimate total requests over 30 minutes:

```promql
sum by (route) (
  increase(checkout_http_requests_total{job="checkout"}[30m])
)
```

`increase()` relies on extrapolation between scrape samples, so its result **may not be an integer**. It is useful for observing trends and SLOs, not for replacing a ledger/audit log that cannot drop events. With overly short intervals or targets that rarely produce samples, queries can lack data or fluctuate; pick a window suited to your scrape interval and traffic.

### 3.2. Counter Resets Are Not Decreasing Requests

Illustrative sample sequence:

| Timestamp | Counter Value | Interpretation |
|---|---:|---|
| 10:00:00 | 500 | Process has handled 500 requests |
| 10:00:15 | 545 | 45 more requests |
| 10:00:30 | 12 | Process just restarted, Counter started over |
| 10:00:45 | 31 | 19 more requests after restart |

Taking `31 - 500` and dividing by time is **wrong**. `rate()` and `increase()` handle Counter resets within the observation window. If you want to see how many drops look like resets:

```promql
resets(checkout_http_requests_total{job="checkout"}[1h])
```

`resets()` only counts drops detected between samples in the window; for float counters, it **does not automatically distinguish** legitimate restart resets from instrumentation bugs that decrement values. Cross-check uptime and logs when suspicious.

### 3.3. How Does Using a Gauge for Total Requests Cause Harm?

A common bug occurs when the application updates a Gauge from a counter that can be **cleared or redefined** on each scrape:

```text
# TYPE checkout_http_requests gauge
checkout_http_requests 120
# After an internal reset unrelated to process restart:
checkout_http_requests 0
```

If you call `rate(checkout_http_requests[5m])`, Prometheus treats the drop as a **Counter reset** even though it is a Gauge, producing wrong throughput numbers. If an app designs a Gauge representing "requests in the current minute," it will **jump back to 0 every minute**; running `increase()` on that Gauge is even worse.

**How to fix:** instrument a Counter `checkout_http_requests_total` that only increments per request; use `rate()` or `increase()` in PromQL to calculate over time windows. If you need **in-flight** requests, create a separate Gauge instead of altering the Counter's meaning.

### 3.4. In-Flight Requests Are a Gauge

Suppose a request enters the system, concurrency rises from 8 to 9, and when it finishes concurrency drops back to 8. The right metric is:

```text
# TYPE checkout_http_requests_in_flight gauge
checkout_http_requests_in_flight{route="/checkout"} 8
```

A Counter `checkout_http_requests_in_flight_total` incremented when requests start measures **how many requests started**, not how many are currently running. Trying to alert on concurrency with it yields a graph that just climbs with process uptime.

Querying the snapshot and peak across observations:

```promql
checkout_http_requests_in_flight{job="checkout"}
```

```promql
max_over_time(checkout_http_requests_in_flight{job="checkout"}[10m])
```

`max_over_time()` only examines scraped samples; if a concurrency spike occurs and clears between two scrapes, that peak may not appear. When exact per-event peaks are required, instrument an appropriate additional measurement.

## 4. Measuring Queues: Distinguish Depth, Throughput, and Wait Time

A queue has three different viewpoints:

1. **Current length (backlog):** pending jobs → **Gauge** `checkout_queue_depth`.
2. **Event counts over time:** enqueued, succeeded, failed, canceled jobs → **Counters**.
3. **Wait/processing time distribution:** how long each job waited or ran → **Histogram** (or Summary when truly appropriate).

```mermaid
flowchart LR
    P["Producer"] -->|"enqueue event<br/>Counter increments"| Q["Queue<br/>depth = Gauge"]
    Q -->|"dequeue event"| W["Worker<br/>in-flight = Gauge"]
    W -->|"success/failure<br/>Counter increments"| F["Outcome"]
    Q -. "wait time per job" .-> H["Histogram<br/>queue_wait_seconds"]
    W -. "processing time" .-> HP["Histogram<br/>processing_seconds"]
```

### 4.1. Gauge Is Right for Queue Depth

A queue can rise or fall:

| Measurement Time | New Jobs In | Jobs Taken Out | Queue Depth |
|---|---:|---:|---:|
| Start | — | — | 20 |
| Minute 1 | 50 | 30 | 40 |
| Minute 2 | 10 | 35 | 15 |
| Minute 3 | 4 | 19 | 0 |

`checkout_queue_depth` must return **20, 40, 15, 0**. A Counter is not allowed to drop like this, so storing queue depth directly in a Counter breaks metric type semantics.

Querying aggregated queue depth **only when sources do not double-count**:

```promql
sum by (queue) (checkout_queue_depth{job="queue-worker"})
```

**Watch ownership:** if three workers all report **the depth of one shared queue** (all three see `depth=40`), summing returns **120, which is wrong**. In that case, use one authoritative exporter for the queue, pick a unified measurement source, or use another aggregation matching your architecture. Only when each worker has **its own queue** is summing meaningful.

### 4.2. Counters Are Right for Enqueue/Dequeue Streams

Metrics like these represent cumulative events:

```text
# TYPE checkout_queue_enqueued_total counter
checkout_queue_enqueued_total{queue="payments"} 350000

# TYPE checkout_queue_dequeued_total counter
checkout_queue_dequeued_total{queue="payments"} 349700

# TYPE checkout_queue_failed_total counter
checkout_queue_failed_total{queue="payments"} 36
```

Arrival rate and dequeue rate:

```promql
sum by (queue) (rate(checkout_queue_enqueued_total[5m]))
```

```promql
sum by (queue) (rate(checkout_queue_dequeued_total[5m]))
```

The value `rate(enqueued) - rate(dequeued)` describes the **rate differential** in a window; it is not queue depth and does not automatically replace a Gauge. The formula `enqueued_total - dequeued_total` is also **unreliable when Counters reset at different times, events are lost, retries/requeues occur, multiple producers/consumers exist, or job states change**. The queue source itself is best suited to report current depth.

### 4.3. An Empty Queue Does Not Guarantee a Healthy System

Queue depth can be 0 while workers are stuck processing huge slow requests. Conversely, queue depth may only climb slightly while the **oldest job** has been waiting 20 minutes because one partition is wedged. Combine:

| Metric | Type | Additional Insight |
|---|---|---|
| `checkout_queue_depth` | Gauge | Current backlog |
| `checkout_queue_oldest_job_age_seconds` | Gauge | Age of oldest waiting job, measured by queue clock |
| `checkout_queue_in_flight` | Gauge | Jobs dequeued but not yet finished |
| `checkout_queue_enqueued_total` | Counter | Job arrival rate |
| `checkout_queue_processed_total` | Counter | Job completion rate |
| `checkout_queue_wait_duration_seconds` | Histogram | Distribution of actual wait time for dequeued jobs |
| `checkout_job_processing_duration_seconds` | Histogram | Distribution of job processing time |

If you need an **SLO of 95% of jobs starting within 2 seconds**, a histogram of **per-job wait time** fits better than a Gauge holding "wait time of the last job." If you need to alert on "oldest waiting job stuck too long," an oldest-job-age Gauge answers more directly than a histogram that only observes **jobs once they leave the queue**.

## 5. Measuring Latency: Why an Average Gauge Often Misleads

Latency is a **distribution of many observations**, not merely a single state number. For instance, out of 100 requests, 99 take `0.05s` and 1 takes `5s`. The mean latency is approximately:

\[
\overline{x} = \frac{99 \times 0.05 + 5}{100} = 0.0995\ \text{seconds}
\]

The average is near `100ms`, yet one request took **5 seconds**. A Gauge updated with the duration of **the last request** can switch from `5` back to `0.05` right before a scrape, hiding the slow request. A Gauge updated as a **running average since startup** can mask a brand-new incident.

### 5.1. Classic Histogram: Storing Cumulative Buckets

With a histogram named `checkout_http_request_duration_seconds`, the application observes **each completed request** with a duration value (in seconds). Illustrative exposition output:

```text
# HELP checkout_http_request_duration_seconds Duration of checkout requests.
# TYPE checkout_http_request_duration_seconds histogram
checkout_http_request_duration_seconds_bucket{route="/checkout",le="0.1"} 1
checkout_http_request_duration_seconds_bucket{route="/checkout",le="0.3"} 3
checkout_http_request_duration_seconds_bucket{route="/checkout",le="1"} 4
checkout_http_request_duration_seconds_bucket{route="/checkout",le="+Inf"} 4
checkout_http_request_duration_seconds_sum{route="/checkout"} 1.32
checkout_http_request_duration_seconds_count{route="/checkout"} 4
```

Four observations could be `0.05s`, `0.15s`, `0.22s`, `0.9s` (sum `1.32s`). Bucket `le="0.3"` contains **3 of 4** observations not exceeding 300ms; bucket `le="+Inf"` contains **all** observations and equals `_count`. Buckets are **cumulative**, so do not sum the four bucket values together to get request count.

| Component | Meaning | Nature of Classic Series |
|---|---|---|
| `_bucket{le="0.3"}` | Total observations ≤ 0.3 seconds, cumulative | Counter, can reset |
| `_bucket{le="+Inf"}` | Total observations of all durations | Counter, can reset |
| `_count` | Total observation count | Counter, can reset |
| `_sum` | Total duration of observations | Counter-like if observations are non-negative |

Request latencies are normally non-negative, so `_sum` can use `rate()`. For observations that can be **negative**, `_sum` of a classic histogram/summary can decrease; `rate()` can then mistake that for a counter reset. Choose a different instrumentation approach for such observations.

### 5.2. Computing Throughput, Mean, p95, and SLO Compliance Ratio

The following examples assume a **classic histogram** with a `0.3` bucket. Each PromQL expression is **an independent query**.

**Requests/second** can be taken directly from the observation counter:

```promql
sum by (route) (
  rate(checkout_http_request_duration_seconds_count[5m])
)
```

**Mean duration by route**, computed as a **weighted mean over actual requests**:

```promql
sum by (route) (
  rate(checkout_http_request_duration_seconds_sum[5m])
)
/
sum by (route) (
  rate(checkout_http_request_duration_seconds_count[5m])
)
```

**p95 by route**, merging buckets across replicas before computing the quantile:

```promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(checkout_http_request_duration_seconds_bucket[5m])
  )
)
```

**Ratio of requests finishing within 300ms**, using the bucket at the exact 0.3-second threshold:

```promql
sum by (route) (
  rate(checkout_http_request_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (route) (
  rate(checkout_http_request_duration_seconds_count[5m])
)
```

The final result is a **ratio from 0 to 1**, which can be multiplied by `100` to display percent. Without a `le="0.3"` bucket, the expression cannot accurately count requests under 300ms via bucket selection; pick appropriate buckets **during instrumentation**. A bucket too wide around the SLO threshold also makes estimated p95 inaccurate.

**Two conditions for valid calculation:** enough samples exist in the window (in practice usually more than two) and requests actually occurred in the window. When denominator = 0, the ratio is undefined; Grafana/alerts must handle zero-traffic cases rather than treating them as 0% or 100%.

### 5.3. How Do Native Histograms and Summaries Differ?

| Feature | Classic Histogram | Native Histogram | Summary with Quantiles |
|---|---|---|---|
| Observed data | `_bucket`, `_sum`, `_count` series | One composite histogram sample holding buckets/count/sum | Client-computed quantiles plus `_sum`/`_count` |
| System-wide p95 across replicas | **Yes**, sum buckets then call `histogram_quantile()` | **Yes**, sum histograms then call `histogram_quantile()` | **No**, never average or sum p95s across replicas |
| Re-pick p90/p99 post-ingest | Yes, if buckets have sufficient resolution | Yes, depending on histogram resolution | No if client didn't configure that quantile |
| Change window from 5m to 30m | Yes via `rate(...[30m])` | Yes via `rate(...[30m])` | Quantile window fixed at client; cannot change arbitrarily |
| Accuracy | Depends on bucket boundaries | Depends on resolution/schema | Depends on client quantile algorithm and error |
| Storage/transfer cost | One series per bucket plus `_sum`/`_count` | Compact series count but complex histogram samples | Quantile, `_sum`, and `_count` series |

Native Histograms are worth considering when **client libraries, Prometheus, `remote_write`, and remote backends all support them compatibly**. In PromQL:

```promql
# With native histogram (no _bucket suffix in selector):
histogram_quantile(
  0.95,
  sum by (route) (
    rate(checkout_http_request_duration_seconds[5m])
  )
)
```

```promql
# Mean request duration from native histogram:
sum by (route) (
  histogram_sum(rate(checkout_http_request_duration_seconds[5m]))
)
/
sum by (route) (
  histogram_count(rate(checkout_http_request_duration_seconds[5m]))
)
```

Do not assume a dashboard using native histogram PromQL can immediately query a classic histogram; expressions and sample types differ. Also verify whether transport and backends accept native histograms, otherwise data may be missing or remain classic-only.

**Summary** publishes quantiles computed at the source:

```text
# TYPE checkout_http_request_duration_seconds summary
checkout_http_request_duration_seconds{route="/checkout",quantile="0.5"} 0.09
checkout_http_request_duration_seconds{route="/checkout",quantile="0.95"} 0.72
checkout_http_request_duration_seconds_sum{route="/checkout"} 198
checkout_http_request_duration_seconds_count{route="/checkout"} 1000
```

This is an **alternative example**; do not configure both a Histogram and a Summary with **the same name** on one endpoint simultaneously. Summaries compute quantiles using a client-configured window and algorithm; total observation count and value sum are still exported via `_count`/`_sum`. Some clients support Summaries **without exporting quantiles**, emitting only sum/count, so verify actual library capabilities.

A common mistake is computing service-wide p95 like this:

```promql
# WRONG: the average of per-instance p95s is not the p95 of all requests.
avg by (route) (
  checkout_http_request_duration_seconds{quantile="0.95"}
)
```

Two replicas have different request counts and distributions; p95 was computed locally and cannot be merged accurately by averaging or summing. If multi-instance p95 is needed, use a Histogram and aggregate **distributions before computing quantiles**.

## 6. Six Metric-Type Misuses and Diagnostic Signs

| Instrumentation / Query Error | Observed Symptom | Why It Is Wrong | Fix |
|---|---|---|---|
| Using a **Gauge** for total requests but resetting to 0 every minute | `rate()` shows weird spikes, easily breaks on reset | Gauges lack cumulative Counter conventions | Use a Counter incrementing per request; window in PromQL |
| Using a **Counter** for queue depth or in-flight | Queue is empty yet value keeps climbing | Pending/in-flight counts must be able to drop | Use a Gauge from source state, or balanced inc/dec |
| Using `rate(queue_depth[5m])` and calling it jobs/s | Goes negative when queue drains | Derivative of backlog is not throughput | Measure enqueue/dequeue with independent Counters |
| Exposing only a **Gauge of the last request** as latency | Chart looks fine despite occasional timeouts | Scrapes can miss slow events, no distribution | Observe each request with a Histogram |
| Using **Summary quantiles**, then `avg(p95)` across replicas | "System-wide" p95 makes no sense | Quantiles cannot be summed/merged by averaging | Histogram, merge buckets/samples, then compute p95 |
| Configuring Histogram buckets misaligned with SLO | p95 jumps or interpolates coarsely; cannot compute ratio below threshold | Lacks proper bucket boundaries and resolution near target | Design buckets around real latency/SLO or pick suitable native histogram |

### A Sign That Does Not Automatically Prove a Wrong Metric Type

A **Counter resetting** or a **Gauge fluctuating** is not always a bug. A Counter legitimately resets when a process restarts; a Gauge rising and falling is normal behavior. To conclude an error, inspect **whether the measured quantity is cumulative or state**, the update code, `# TYPE`, metric name, labels, restart timestamps, and the PromQL used.

## 7. Applicable Instrumentation Example

Python example with `prometheus_client` illustrating **four distinct quantities**. The code below is intended for reading and adapting into an application, not a complete production service:

```python
import time
from prometheus_client import Counter, Gauge, Histogram

REQUESTS = Counter(
    "checkout_http_requests_total",
    "Completed HTTP requests.",
    ["route", "status"],
)

IN_FLIGHT = Gauge(
    "checkout_http_requests_in_flight",
    "HTTP requests currently being handled.",
    ["route"],
)

QUEUE_DEPTH = Gauge(
    "checkout_queue_depth",
    "Jobs waiting in the authoritative queue.",
    ["queue"],
)

QUEUE_WAIT = Histogram(
    "checkout_queue_wait_duration_seconds",
    "Time from enqueue until dequeue.",
    ["queue"],
    buckets=(0.05, 0.1, 0.3, 0.5, 1, 2, 5, 10),
)

REQUEST_DURATION = Histogram(
    "checkout_http_request_duration_seconds",
    "Time spent processing HTTP requests.",
    ["route"],
    buckets=(0.05, 0.1, 0.2, 0.3, 0.5, 1, 2, 5),
)


def handle_checkout(route, handler):
    """handler() returns HTTP status or raises an exception."""
    with IN_FLIGHT.labels(route=route).track_inprogress():
        with REQUEST_DURATION.labels(route=route).time():
            try:
                status_code = handler()
            except Exception:
                REQUESTS.labels(route=route, status="500").inc()
                raise
            else:
                REQUESTS.labels(route=route, status=str(status_code)).inc()
                return status_code


def observe_queue(queue_name, queue_client, enqueued_at):
    """Called on dequeue; enqueued_at uses the same clock standard for elapsed time."""
    QUEUE_DEPTH.labels(queue=queue_name).set(queue_client.current_depth())
    waited_seconds = max(0.0, time.time() - enqueued_at)
    QUEUE_WAIT.labels(queue=queue_name).observe(waited_seconds)
```

Points to adjust before applying:

- `route` must be a **normalized** template like `/orders/{id}`, not a URL with real IDs. `status` should be an HTTP status or bounded status class.
- `REQUESTS` increments once when the request **finishes**; depending on intent you may count at request start, as long as logic and metric stay consistent.
- The `track_inprogress()` context manager increments the Gauge on entry and decrements on exit, even if the handler throws; this prevents missing decrements across multiple exit branches.
- `REQUEST_DURATION.time()` observes duration on exit, including exceptions; buckets are in **seconds** and merely illustrate an API with an SLO near 300ms.
- `QUEUE_DEPTH.set(...)` relies on an authoritative queue source. Calling `current_depth()` may be approximate depending on the broker; document clearly in dashboards, especially for distributed queues.
- Using `time.time()` to subtract an enqueue timestamp from the same time standard can suffer from clock synchronization and clock skew. When measuring elapsed time wholly inside one process, use a monotonic clock. For jobs sent across hosts, align timestamps and account for clock skew.
- Integrate an exporter/HTTP `/metrics` endpoint for Prometheus to scrape. The example only shows how to **update metrics**, without defining an HTTP server or full application lifecycle.

### Avoiding Counting Discrepancies Across Multiple Workers

If jobs are added to a queue by producers and pulled by workers, enqueue/dequeue Counters must update **at the exact place the event happens**, avoiding having all replicas increment for one event. For queue depth Gauge, read from **one authoritative source** so aggregating does not multiply backlog. When workers run across multiple processes, use a multiprocess/exporter pattern suitable for the client library and topology, rather than assuming a Gauge variable in one process represents the whole cluster.

## 8. Quick Diagnostic PromQL by Symptom

### 8.1. "Traffic Dashboard Reports 0 Yet API Still Receives Requests"

Check in order:

1. Is the target still `UP`? `up{job="checkout"}`.
2. Does the source Counter appear? `checkout_http_requests_total{job="checkout"}`.
3. Does the metric increase over time? `rate(checkout_http_requests_total[5m])`.
4. Was the metric renamed, dropped by `metric_relabel_configs`, or did `job`/`instance` labels change?
5. Is the app updating a Gauge per minute instead of a continuous Counter?

With a 30-second scrape interval, `rate(...[30s])` may lack enough samples for stable calculation. Choose a longer window, such as 5 minutes, and check actual traffic volume.

### 8.2. "Queue Keeps Growing Yet Throughput Displays Negative"

Do not use `rate(checkout_queue_depth[5m])` as jobs/s. Check the two Counters:

```promql
# Producer: incoming jobs/second.
sum by (queue) (rate(checkout_queue_enqueued_total[5m]))
```

```promql
# Consumer: dequeued jobs/second.
sum by (queue) (rate(checkout_queue_dequeued_total[5m]))
```

Watch `checkout_queue_depth` separately for backlog. A negative sign in the difference between enqueue and dequeue rates can be **completely normal** when a queue is draining. Distinguish enqueue/dequeue/ack/retry to avoid miscounting when brokers requeue or fail jobs.

### 8.3. "Mean Latency Is Fine Yet Users Complain"

Check p95/p99 from the histogram and the ratio of requests violating the SLO:

```promql
# Classic histogram: route-wide p99 after merging instances.
histogram_quantile(
  0.99,
  sum by (route, le) (
    rate(checkout_http_request_duration_seconds_bucket[5m])
  )
)
```

```promql
# With 0.3s bucket: percentage of requests > 300ms.
100 * (
  1 -
  sum by (route) (
    rate(checkout_http_request_duration_seconds_bucket{le="0.3"}[5m])
  )
  /
  sum by (route) (
    rate(checkout_http_request_duration_seconds_count[5m])
  )
)
```

If your data only has a Gauge `last_request_duration_seconds` or per-instance Summary quantiles, you may **lack enough information** to accurately compute system-wide p99 over an arbitrary window. Add a Histogram at the source.

## 9. Alerting Rules: Must Alert on the Right Quantity

Example rules file for an application exposing the metrics in this lesson. Thresholds are **practice assumptions** and must be replaced to match real SLOs/load:

```yaml
groups:
  - name: checkout-metrics
    interval: 30s
    rules:
      - alert: CheckoutQueueBacklogHigh
        expr: max by (queue) (checkout_queue_depth) > 250
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Queue {{ $labels.queue }} has a large job backlog"
          description: "Queue depth exceeded 250 for at least 10 minutes."

      - alert: CheckoutOldestJobWaitHigh
        expr: max by (queue) (checkout_queue_oldest_job_age_seconds) > 120
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Oldest job has waited over 120 seconds"

      - alert: CheckoutLatencyP95High
        expr: |
          histogram_quantile(
            0.95,
            sum by (route, le) (
              rate(checkout_http_request_duration_seconds_bucket[5m])
            )
          ) > 0.5
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "P95 latency exceeded 500ms on route {{ $labels.route }}"
```

**Reading the logic properly:**

- Queue backlog is a **Gauge**, so compare directly against a threshold; do not use `rate(queue_depth)`.
- Oldest job age is a Gauge; if the queue is empty, the measurement source must explicitly define whether to return 0 or omit the series, and the alert must handle missing data as intended.
- P95 is computed from Histogram **Counter buckets** via `rate()` before applying the threshold. Set window and `for` according to detection goals; low traffic can make p95 unstable or leave series empty.
- `up=1` only confirms scraping succeeded, not that metrics have enough series/traffic. Design missing-metric or lost-target alerts separately.
- Rules only execute in Prometheus **Server mode** or a compatible rule engine; Prometheus Agent mode does not evaluate recording/alerting rules locally.

During practice, validate the YAML file with:

```bash
promtool check rules checkout-rules.yml
```

`promtool` validates syntax/rules, yet cannot confirm whether thresholds make sense or whether metrics exist in production. To verify expressions, run each query in the Prometheus UI and cross-check labels and traffic.

## 10. Metric Type Cost, Labels, and Cardinality

A semantically right choice can still waste resources if label dimensionality is too high.

Suppose a classic latency Histogram is instrumented across **10 instances × 20 routes**, with **10 bucket series** per label set (including `+Inf`), plus `_sum` and `_count`:

\[
10 \times 20 \times (10 + 1 + 1) = 2{,}400\ \text{time series}
\]

Adding a `user_id` label with 5,000 users to the same Histogram could grow potential series to **12 million** (if all combinations appear). That is why user IDs, request IDs, tokens, raw paths with IDs, and timestamps must be kept out of labels.

**Note:** Native Histograms use a different representation that reduces series counts compared to classic histograms, yet **do not eliminate label-set cardinality**, and each sample can be larger than a float sample. Summaries with client-side quantiles also add series per label set and quantile. Bucket/quantile counts must balance accuracy, aggregability, scrape speed, WAL/TSDB, and `remote_write` bandwidth.

### Cost-Control Principles

- **Counter:** avoid creating separate counters per URL or request ID; use normalized route labels or meaningful status groups.
- **Gauge:** avoid "counting everything across every dimension"; keep only dimensions needed by dashboards/alerts. For shared queues, pick an authoritative source to avoid multiplying values.
- **Classic Histogram:** place buckets around SLO targets and key latency regions; too many buckets inflate series count.
- **Native Histogram:** consider when the pipeline supports it; configure appropriate resolution and benchmark query/remote-backend performance.
- **Summary:** per-instance quantiles do not aggregate; do not add many quantiles or client windows merely to substitute for service-wide p95 needs.

## 11. Practice Lab: Fixing a Misinterpreted Dashboard

**Context:** the ops team runs a checkout service with three replicas, a shared queue, and an API SLO of **95% of requests ≤ 300ms**. The current dashboard uses:

```text
checkout_requests_per_minute     gauge    (resets every minute)
checkout_queue_jobs_total       counter  (increments on enqueue, never decreases)
checkout_last_latency_seconds   gauge    (latency of last request)
checkout_latency_seconds        summary  (quantile=0.95 per replica)
```

You need to investigate and migrate to the metric set:

```text
checkout_http_requests_total             counter
checkout_http_requests_in_flight         gauge
checkout_queue_depth                    gauge
checkout_queue_enqueued_total           counter
checkout_queue_dequeued_total           counter
checkout_queue_oldest_job_age_seconds   gauge
checkout_queue_wait_duration_seconds    histogram
checkout_http_request_duration_seconds  histogram
```

**Execution steps:**

1. **Inspect sources:** check `/metrics` endpoints and `# TYPE` lines. Cross-check instrumentation code to learn which events update each metric, when it can drop, and whether it resets periodically.
2. **Fix request counting:** replace the "requests/minute" Gauge with a Counter incrementing on request completion; use `sum(rate(checkout_http_requests_total[5m]))` for requests/second and `increase()` for windowed totals.
3. **Fix queue metrics:** pull queue depth from the authoritative queue system into a Gauge; use separate Counters for enqueue/dequeue. Plot 3 lines: queue depth, enqueue rate, and dequeue rate to separate backlog from throughput.
4. **Fix latency:** replace the "last request latency" Gauge with a Histogram observing every request; include a `le="0.3"` bucket and sufficient resolution around 300ms. With multiple replicas, merge buckets via `sum by (le)` or `sum by (route, le)` **before** computing p95.
5. **Verify in practice:** generate normal load plus a batch of slow requests, then verify `rate(requests_total)` behaves sensibly, queue depth moves up and down, and the ratio under 300ms/p95 reflects the slow batch.
6. **Check migration:** renaming metrics creates new series; update Grafana, recording/alerting rules, and dashboard variables. If temporarily emitting both versions, avoid summing them (which doubles request totals) and set a sunset date to drop legacy metrics.
7. **Assess resources:** check new series counts by route/instance/bucket; avoid request ID labels and pick a scrape interval adequate for visibility. Use `scrape_samples_scraped`, `prometheus_tsdb_head_series`, and existing limits to monitor impact.

### Self-Check Questions and Short Answers

1. *Can "total requests handled" drop from 10,000 to 9,000 if traffic drops?* — **No**; a Counter only increases or resets with its lifecycle, while lower traffic means **the rate of increase slows down**.
2. *Which type fits a queue length that goes from 3 to 80 and back to 0?* — **Gauge**, because it is a state that can decrease.
3. *Is `rate(queue_depth[5m])` the consumer's jobs/s?* — **No**; that is the rate of change of a Gauge, not specifically dequeue throughput.
4. *To get overall p95 across 10 replicas, should we average the 10 Summary p95 values?* — **No**; quantiles do not aggregate that way. Use a Histogram, merge distributions, then compute p95.
5. *Does bucket `le="0.3"` in a classic histogram count only requests between 0.2 and 0.3 seconds?* — **No**; it is a **cumulative** bucket counting all observations **≤ 0.3s**.
6. *If the queue drains between two scrapes, does `max_over_time(queue_depth[5m])` guarantee catching the exact peak?* — **No**; it only reflects the peak among scraped samples.
7. *Is a Histogram with many buckets and a `request_id` label cheap because it has only one metric name?* — **No**; every label combination and classic bucket creates a distinct series, risking cardinality explosion.

## 12. Official References

- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/): Counter, Gauge, Histogram, Summary, and native histograms.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): computing means, quantiles, SLO ratios; classic/native/Summary differences and aggregation limits.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): choosing Counter/Gauge and designing operable metrics.
- [Prometheus — Understanding metric types](https://prometheus.io/docs/tutorials/understanding_metric_types/): exposition examples and basic queries.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `increase()`, `resets()`, `histogram_quantile()`, and over-time functions.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): metric names, units, suffixes, and cardinality.

**Takeaway:** **Counter** measures total events that occurred, **Gauge** measures current state that can rise/fall, **Histogram** measures distributions for latency/SLOs and multi-source aggregation, and **Summary** computes quantiles client-side without merging quantiles across replicas. When numbers look suspicious, trace **source update semantics → metric type → query method → aggregability → labels/cardinality**; a chart showing data does not by itself prove the measurement is right.

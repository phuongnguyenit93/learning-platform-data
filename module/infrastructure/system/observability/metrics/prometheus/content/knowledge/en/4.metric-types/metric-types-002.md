# Gauge: Up-and-Down Quantities Reflecting Current State

## 1. What Is a Gauge and What Question Does It Answer?

In the **Metric Types** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, a **Gauge** is a metric type representing the **point-in-time value** of a quantity that can **increase, decrease, or remain constant** over time. A Gauge value is not constrained to only increase. A Gauge can take negative values if the measured quantity has a meaningful negative value, such as temperature in degrees Celsius or a delta relative to a baseline.

Examples:

- Number of requests currently being processed (*in-flight requests*): increases when processing starts and decreases when it finishes.
- Queue depth (*queue depth*): increases when jobs arrive and decreases when jobs are processed.
- Memory currently used or available: can rise or fall.
- Number of open connections: increases when connections are opened and decreases when closed.
- Device temperature: varies according to operating conditions.
- Number of currently ready replicas: changes during deployments, autoscaling, or failures.

With a Gauge, typical questions are **"How many right now?"**, **"How did the state just change?"**, or **"What is the highest/lowest level observed over a period of time?"**. If the question is **"How many events have occurred since the process started?"**, a **Counter** should normally be used.

### Lesson Objectives

1. Determine accurately when a quantity should be instrumented as a Gauge.
2. Explain the difference between a Gauge and a Counter, especially when choosing PromQL functions.
3. Create a Gauge with a clear name, unit, labels, and semantics.
4. Query the current value, average, maximum, minimum, and change of a Gauge.
5. Properly interpret the impact of scrape interval, missing data, labels, and cardinality on Gauge interpretation.
6. Know how to use Gauges in Grafana, recording/alerting rules, and incident investigation.

## 2. Time Model: Instantaneous Measurements Sampled Periodically

Suppose the checkout application has jobs waiting in a queue:

| Time | Queue Value | Possible Event |
| --- | ---: | --- |
| 10:00:00 | 3 | System operating normally |
| 10:00:15 | 12 | Many new jobs added |
| 10:00:30 | 24 | Ingestion rate exceeds processing rate |
| 10:00:45 | 9 | Workers drain most of the queue |
| 10:01:00 | 0 | Queue is empty |

If the application exposes the metric:

```text
# HELP checkout_queue_depth Current number of jobs waiting in the checkout queue.
# TYPE checkout_queue_depth gauge
checkout_queue_depth{service="checkout",queue="payments"} 3
```

then at subsequent scrapes, the values can be `12`, `24`, `9`, `0` for **the same time series** as long as the metric name and all labels remain unchanged.

```mermaid
flowchart LR
    A["App measures queue depth<br/>value can increase/decrease"] --> B["/metrics<br/># TYPE ... gauge"]
    B --> C["Prometheus scrape<br/>every 15 seconds"]
    C --> D["TSDB<br/>timestamp + value"]
    D --> E["PromQL<br/>instant / range"]
    E --> F["Grafana / rules"]
```

**Distinguishing two frequencies:** The application may change queue state hundreds of times per second, while Prometheus only takes one sample per scrape (for example, every 15 seconds). Prometheus does not automatically know all states between scrapes. If the queue spikes to 1,000 and drops back to 0 within 5 seconds between two scrapes, the Gauge stored in Prometheus may **not record the peak of 1,000**.

Therefore, `max_over_time` for a Gauge reports the maximum value **among the collected samples**, not a guarantee of the continuous true peak. When you need event counts or detailed latency distributions over time, add an appropriate Counter or Histogram.

## 3. Comparing Gauge with Other Metric Types

| Criterion | Gauge | Counter | Histogram |
| --- | --- | --- | --- |
| Measured quantity | State at observation time | Cumulative event count / volume | Distribution of many observations across buckets or histogram structure |
| Direction of change | Increases, decreases, zero, or negative when valid | Usually increases, can reset on process restart | Cumulative bucket counts/sum/count for recorded observations |
| Examples | `queue_depth`, `memory_bytes`, `active_connections` | `requests_total`, `errors_total` | `request_duration_seconds` |
| Common PromQL functions | `avg_over_time`, `max_over_time`, `min_over_time`, `delta`, `deriv` | `rate`, `increase` | `histogram_quantile`, `rate`, and aggregations depending on histogram type |
| Used to measure requests/second? | Do not use a Gauge for total completed requests | Yes, via `rate(counter[5m])` | Can compute observation rate from the corresponding count |
| Common pitfalls | Using `rate` like a Counter; missing short spikes | Taking raw differences ignoring resets | Averaging independent p95s or summing buckets incorrectly |

**Example of choosing metric types:**

```text
checkout_inflight_requests{service="checkout"} 17   # Gauge: 17 requests currently processing
checkout_requests_total{service="checkout"} 87231    # Counter: 87,231 requests processed
```

If 5 requests finish, the Gauge `checkout_inflight_requests` can drop from 17 to 12, while the Counter `checkout_requests_total` increases by 5 (if the application defines the Counter as completed requests). Using both metrics together reveals both **current load** and **processing rate**.

Names and units must be consistent: memory should use `_bytes`, duration `_seconds`, and temperature can use `_celsius`. Gauge does not mean "percentage": you can emit a ratio `0..1` or percentage `0..100`, but pick one clearly and name and display the unit accordingly.

## 4. Gauge in the Metrics Format and Data Model

A valid endpoint response in the text exposition format could look like:

```text
# HELP checkout_queue_depth Number of queued jobs for the checkout service.
# TYPE checkout_queue_depth gauge
checkout_queue_depth{service="checkout",queue="payments",env="prod"} 26
checkout_queue_depth{service="checkout",queue="refunds",env="prod"} 4

# HELP checkout_inflight_requests Number of checkout requests being processed.
# TYPE checkout_inflight_requests gauge
checkout_inflight_requests{service="checkout",env="prod"} 8
```

Explanation:

- `# HELP` describes the **measurement meaning**; clearly state whether it is currently waiting or total processed.
- `# TYPE ... gauge` declares the metric type so collectors and related tools understand the metadata.
- `checkout_queue_depth` is the metric name; the two combinations `queue="payments"` and `queue="refunds"` are **two series**.
- `26` and `4` are values at measurement time; they do not create new series as they change over time.
- `service`, `queue`, `env` are labels for filtering and aggregation; avoid attaching `request_id`, `session_id`, or per-order IDs.

Prometheus stores data by **metric name + label set + samples (timestamp, value)**. Gauges do not alter this identity rule. If you change `env="prod"` to `env="staging"`, you create a different series, even if the value at both times is 26. Old data does not automatically change labels.

### Zero, Negative Values, and Missing Data Are Three Different Situations

```text
checkout_queue_depth{queue="payments"} 0     # Queue is empty: meaningful value
temperature_celsius{sensor="rack-1"} -2.5   # Valid negative value for the quantity
                                            # Missing metric line: not necessarily 0
```

When a Gauge is not exported or the target can no longer be scraped, Prometheus may have no current sample for that series. A **"No data"** state in Grafana does not mean the Gauge is 0; you must check `up`, targets, selectors, and the query time range. Shortly after samples stop arriving, staleness/lookback rules can affect how an instant query displays old values.

## 5. How to Instrument a Gauge: `set`, `inc`, `dec`, and Measurement Lifecycle

Two common strategies:

**Strategy A — Set value from a source of truth (`set`).** For queue depth, periodically read the number of pending jobs from the queue manager and `set` it on the Gauge. The Gauge reflects the latest measurement. If the measurement has not completed or the source API fails, there must be a way to signal error/staleness; do not blindly write 0 as if the queue were definitely empty.

**Strategy B — Track changes (`inc`/`dec`).** For in-flight requests, increment when a request starts and decrement when it finishes. You must handle error paths, timeouts, and exceptions; otherwise the Gauge easily gets "stuck" at an artificially high value.

Python example using the `prometheus_client` library:

```python
from prometheus_client import Gauge, Counter, start_http_server
import time

# A queue with a stable identity: payments
QUEUE_DEPTH = Gauge(
    "checkout_queue_depth",
    "Number of jobs currently waiting to be processed.",
    ["queue"],
)

# Requests currently processing (Gauge); total completed (Counter).
INFLIGHT = Gauge(
    "checkout_inflight_requests",
    "Number of checkout requests currently being processed.",
)
COMPLETED = Counter(
    "checkout_requests_completed_total",
    "Total number of checkout requests completed.",
)

def process_checkout(job):
    with INFLIGHT.track_inprogress():
        # Replace with real business logic; if an exception occurs,
        # the context manager still decrements the in-flight Gauge.
        handle_checkout(job)
    COMPLETED.inc()

def refresh_queue_depth(queue_client):
    # The real source must return the number of pending jobs.
    depth = queue_client.pending_count("payments")
    QUEUE_DEPTH.labels(queue="payments").set(depth)
```

This is an **instrumentation snippet to integrate into an application**, so `handle_checkout` and `queue_client` are business components that must be implemented. When using a Prometheus client library, the application must expose metrics over an HTTP endpoint in a way compatible with the framework in use. For a simple app, you can call `start_http_server(8000)` and have Prometheus scrape `:8000/metrics`.

If `handle_checkout` fails, the in-flight Gauge is still decremented thanks to `track_inprogress`; the Counter `COMPLETED` in the example above only increments when the call succeeds. In practice, the definition of "completed" must be consistent: if you want to count **failures as well**, use a separate Counter or an `outcome` label with a bounded set of values and increment inside a `finally` block based on the outcome.

With `inc/dec`-based Gauges, keep in mind:

- Every `inc()` must pair with exactly one `dec()` when the work finishes; avoid leaking values after exceptions.
- Per-process counting is only valid within that process. When an application runs multiple workers/processes, use an appropriate collection/routing mechanism; do not assume processes share the same in-memory Gauge automatically.
- If the system can restart, an in-memory Gauge returns to its initial state. If true state is needed after restart, re-measure from the source of truth.
- Do not sum Gauge values across replicas when each replica reports **the same global total**; the sum will double-count. Only sum when each replica measures a non-overlapping portion.

## 6. Lab: Create a Fluctuating Gauge and Scrape It with Prometheus

The following example creates a **simulated** metrics source for learning. You need Python and the `prometheus-client` library in a test environment, along with a Prometheus instance already installed or runnable separately. Do not use simulated values to make real on-call decisions.

### Step 1 — Create a Minimal Gauge Endpoint

Save as `gauge_demo.py` in your lab directory:

```python
import time
from prometheus_client import Gauge, Counter, start_http_server

QUEUE = Gauge(
    "demo_checkout_queue_depth",
    "Current number of checkout jobs waiting in the demo queue.",
    ["queue"],
)
PROCESSED = Counter(
    "demo_checkout_jobs_processed_total",
    "Total number of processed demo jobs.",
    ["queue"],
)

# A low phase, then a sustained backlog, and finally recovery.
observations = [2, 5, 11, 9] + [25] * 16 + [10, 6, 1, 0]

start_http_server(8000)
queue = QUEUE.labels(queue="payments")
processed = PROCESSED.labels(queue="payments")

while True:
    for depth in observations:
        queue.set(depth)       # Gauge can go up or down.
        processed.inc(1)      # Counter only goes up.
        time.sleep(5)
```

Install and run in the lab environment:

```bash
python -m pip install prometheus-client
python gauge_demo.py
```

In another terminal, verify:

```bash
curl -fsS http://127.0.0.1:8000/metrics
```

You will see both `demo_checkout_queue_depth` (type Gauge) and `demo_checkout_jobs_processed_total` (type Counter). Every 5 seconds, the Gauge changes according to the observation list. The `25` phase lasts about 80 seconds so you can practice a `for: 30s` alert; actual alert timing depends on scrape and evaluation schedules.

### Step 2 — Configure Prometheus to Scrape the Endpoint

In the **lab** `prometheus.yml`, add a job to the `scrape_configs` list:

```yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

scrape_configs:
  - job_name: gauge-demo
    static_configs:
      - targets: ["127.0.0.1:8000"]
        labels:
          env: lab
          service: checkout
```

This is a **minimal example** configuration for Prometheus running directly on the same host as Python. If Prometheus runs inside Docker, `127.0.0.1:8000` points to the **Prometheus container**, so replace it with a hostname/IP reachable from the container (such as `host.docker.internal:8000` on Docker Desktop when applicable). If adding to an existing configuration, only append the job; do not overwrite other jobs.

Validate the configuration with `promtool check config prometheus.yml` if `promtool` is available, reload/restart Prometheus per your current workflow, and open the `/targets` page to confirm the `gauge-demo` job is **UP**.

### Step 3 — Observe the Difference Between Gauge and Counter

Run **each query separately** on the Prometheus Query page:

```promql
demo_checkout_queue_depth{job="gauge-demo",queue="payments"}
```

```promql
demo_checkout_jobs_processed_total{job="gauge-demo",queue="payments"}
```

Expected: the Gauge rises from 2 to 25, then drops to 0, and repeats; the Counter steadily climbs, unless the demo process restarts. If the Gauge does not vary as expected, check that the application is still running and the scrape interval is set correctly.

### Step 4 — Use Range Queries to Interpret State

```promql
# Minimum value observed in 2 minutes
min_over_time(demo_checkout_queue_depth{queue="payments"}[2m])

# Maximum value observed in 2 minutes
max_over_time(demo_checkout_queue_depth{queue="payments"}[2m])

# Average of scraped values in 2 minutes
avg_over_time(demo_checkout_queue_depth{queue="payments"}[2m])

# Estimated change in 2 minutes
delta(demo_checkout_queue_depth{queue="payments"}[2m])

# Number of times observed value changed in 2 minutes
changes(demo_checkout_queue_depth{queue="payments"}[2m])

# Job processing rate from the Counter, in jobs/second
rate(demo_checkout_jobs_processed_total{queue="payments"}[2m])
```

The `#` lines are explanatory comments; in the Query UI, run each expression individually. `delta` and `deriv` are appropriate for **quantifying Gauge change/trend**; `rate` and `increase` are designed for Counters, handle resets, and **are not used to calculate Gauge rate of change with the same semantics**. Here `avg_over_time` is the average of **collected samples**, not necessarily a continuous time-weighted average if sample spacing is uneven.

### Step 5 — A Test Alert for Backlog

Create a separate rule in your lab rules file and ensure Prometheus has `rule_files` configured accordingly:

```yaml
groups:
  - name: demo-gauge
    interval: 5s
    rules:
      - alert: DemoQueueBacklog
        expr: demo_checkout_queue_depth{job="gauge-demo",queue="payments"} > 20
        for: 30s
        labels:
          severity: warning
        annotations:
          summary: "Demo queue remained above 20 jobs"
          description: "Check processing rate and worker count for the payments queue."
```

Watch the `/alerts` page: the alert can transition **inactive → pending → firing** when the Gauge stays above 20 continuously for `for: 30s`, then return to inactive when the Gauge drops. Prometheus evaluates the rule itself; to **deliver** notifications to on-call responders, Alertmanager must be connected with appropriate receiver/routing configuration.

If the rule does not fire, check when the observation sequence started, the expression result, target `UP` status, and whether the rule file was loaded. A no-data state should not be implicitly treated as the Gauge having dropped to 0.

## 7. PromQL for Gauges: Which Queries Are Right, Which Easily Mislead?

### 7.1. Current Value and Sum Across Instances

Read queue status:

```promql
demo_checkout_queue_depth{job="gauge-demo",queue="payments"}
```

For a real application where each instance only measures **requests on that specific instance**, you can aggregate:

```promql
sum by (service) (
  checkout_inflight_requests{env="prod"}
)
```

The prerequisite is that the metric exists, `service`/`env` labels are real, and instances do not overlap in the work being counted. If every instance publishes the same backlog count of **one global queue**, `sum` will double/multiply the total and fail to reflect the true job count.

### 7.2. Maximum, Minimum, and Average Over a Window

```promql
max_over_time(demo_checkout_queue_depth{queue="payments"}[5m])
min_over_time(demo_checkout_queue_depth{queue="payments"}[5m])
avg_over_time(demo_checkout_queue_depth{queue="payments"}[5m])
last_over_time(demo_checkout_queue_depth{queue="payments"}[5m])
```

| Expression | Question Answered | Limitation |
| --- | --- | --- |
| Instant value `gauge` | "Near the query time, what is the value?" | Uses the latest valid sample according to lookback/staleness rules |
| `max_over_time(gauge[5m])` | "What was the highest peak **scraped** in 5 minutes?" | Not guaranteed to catch short spikes between scrapes |
| `min_over_time(gauge[5m])` | "What was the lowest level observed?" | Watch out for missing data |
| `avg_over_time(gauge[5m])` | "What is the average of observed samples?" | Does not automatically weight unevenly spaced samples |
| `last_over_time(gauge[5m])` | "What was the last sample in the window?" | May be an old sample if the source just stopped emitting |

Operational example: if queue depth occasionally spikes to 500 for only 2 seconds each time, Grafana may only display 10–30 with a 15-second scrape interval. Do not conclude the system has no burst load; adjust your instrumentation method or add metrics reflecting events/latency.

### 7.3. `delta`, `deriv`, and `predict_linear`

Rate-of-change functions help inspect Gauges:

```promql
# Estimated change of queue depth over 5 minutes
delta(demo_checkout_queue_depth{queue="payments"}[5m])

# Linear regression slope per second of queue depth over 5 minutes
deriv(demo_checkout_queue_depth{queue="payments"}[5m])

# Extrapolate value 15 minutes ahead from the previous 30 minutes of observations
predict_linear(demo_checkout_queue_depth{queue="payments"}[30m], 15 * 60)
```

`delta` is the difference **extrapolated across the query window**, not simply subtracting the two most recent samples in every case. `deriv` uses linear regression over samples in the window and returns results in Gauge units/second. `predict_linear` also uses a linear trend; it is only worth considering when the quantity genuinely follows a fairly steady trend. Queues, traffic, and application memory can change abruptly due to batch jobs, GC, autoscaling, or rollouts, so linear forecasts can have large errors.

For free memory, a trend-based alert can help identify exhaustion speed; however, require sufficient samples and verify the metric source before relying on it as an on-call signal.

### 7.4. Do Not Use `rate` and `increase` Like a Counter

Example **that should not be used to interpret a Gauge**:

```promql
rate(demo_checkout_queue_depth[5m])
increase(demo_checkout_queue_depth[5m])
```

PromQL can execute those expressions because data is processed as floating-point samples, but `rate`/`increase` assume a Counter that can reset. When a Gauge legitimately decreases, those functions can interpret the drop as a Counter reset, causing the computed "rate of increase" to not reflect reality. If you need the change in pending jobs, use `delta`/`deriv` with clear unit interpretation; if you need the arrival and departure rates of jobs, instrument two separate Counters, such as `jobs_enqueued_total` and `jobs_completed_total`, and use `rate`.

## 8. Designing Gauges with Clear Semantics and Labels

Choose the name before writing queries. A good design clearly distinguishes:

| Example Metric Name | Type | Interpretation | Update Rule |
| --- | --- | --- | --- |
| `checkout_queue_depth` | Gauge | Number of jobs currently waiting | `set` from queue or accurately updated on enqueue/dequeue |
| `checkout_inflight_requests` | Gauge | Requests currently being processed | Increment on entry, decrement on exit (including errors) |
| `checkout_worker_threads` | Gauge | Allocated worker threads | Take snapshot from runtime |
| `process_resident_memory_bytes` | Gauge | Process resident memory, in bytes | Measured periodically by runtime/exporter |
| `node_memory_MemAvailable_bytes` | Gauge | Kernel-estimated available Linux memory, bytes | Measured by Node Exporter from the OS |
| `checkout_jobs_processed_total` | Counter | Total jobs processed | `inc` per event |
| `checkout_job_duration_seconds` | Histogram | Latency distribution per job | Call `observe` on each completion |

**Choosing labels based on observability needs:**

- `service="checkout"` and `env="prod"` are useful for filtering environments.
- `queue="payments"` and `queue="refunds"` are useful if the number of queues is bounded and managed.
- `instance` is appropriate when each process measures its own state.
- Do not use `job_id`, `request_id`, `user_id`, or dynamic URLs as Gauge labels; every new value creates a new series, increasing cardinality and TSDB churn.
- Changing a label name or value causes Prometheus to treat it as a new series, which can leave gaps on dashboards and cause recording/alerting rules pinned to old labels to lose data.

### One Global Gauge or Per-Worker Gauges?

Suppose three workers handle three separate partitions of a queue:

```text
checkout_queue_depth{worker="w1"} 4
checkout_queue_depth{worker="w2"} 7
checkout_queue_depth{worker="w3"} 2
```

If these three partitions **do not overlap**, the total backlog is 13:

```promql
sum(checkout_queue_depth)
```

But if all three workers query a central API and all report **global backlog = 13**, summing them returns 39, which is wrong. When designing labels and aggregations, explicitly determine whether the metric is **global state**, **per-instance state**, or **per-shard state**.

### Gauge Label Cardinality

A Gauge with 10 services, 4 environments, 5 queue types, and 20 instances can create up to `10 × 4 × 5 × 20 = 4,000` label combinations if all combinations exist. If a unique `request_id` is added per measurement, new series can grow with every request. Even though a Gauge only stores one value per series, high cardinality still consumes head memory, WAL, TSDB index, disk space, and query cost.

Each label needs **consistent semantics and a controllable number of values**. Adding a label solely for debugging a single request is rarely worth thousands of new series; request IDs belong in logs/traces.

## 9. Alerting and Grafana with Gauges

### 9.1. Sustained-State Alerting

Gauges fit threshold alerts for sustained states:

```yaml
groups:
  - name: checkout-gauge
    rules:
      - alert: CheckoutQueueTooDeep
        expr: checkout_queue_depth{service="checkout",env="prod"} > 100
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Checkout queue has a sustained large backlog"
          description: "Check worker count, job arrival/completion rate, and queue latency."
```

`for: 10m` means the expression must remain true across evaluations long enough before transitioning to **firing**. If the metric disappears (no series left), a plain comparison expression is not guaranteed to return "0" or a violation; you need separate alert design for missing data / target down. Depending on operational needs, you can use `up`, `absent`, expected target counts, or pipeline liveness checks.

When checking host resources, for example with Node Exporter on Linux:

```promql
node_memory_MemAvailable_bytes
/
node_memory_MemTotal_bytes
< 0.10
```

This expression detects available memory below 10% on targets that have both metrics. Before turning it into a production alert, consider hold duration, deployment events, baseline load, and whether memory is actually causing service degradation.

### 9.2. How Should Dashboards Display Gauges?

A simple operational dashboard includes:

| Panel | Suggested PromQL | Unit / Display Type |
| --- | --- | --- |
| Current backlog | `checkout_queue_depth{service="checkout"}` | Jobs count, Stat or Time series |
| 15m backlog peak | `max_over_time(checkout_queue_depth{service="checkout"}[15m])` | Jobs count |
| In-flight requests by instance | `checkout_inflight_requests{service="checkout"}` | Request count, Time series |
| Process memory | `process_resident_memory_bytes` | Bytes or MiB (convert unit in Grafana) |
| Processing rate | `sum by (service) (rate(checkout_jobs_processed_total[5m]))` | Jobs/sec; Counter, not Gauge |

Use `service`, `queue`, and `instance` labels as template variables when needed. On a Stat panel, a "last value" indicator should have a clear policy for missing data; do not default to showing 0 when the datasource returns no result. For critical alerts, link panels to runbooks and scrape health metrics.

### 9.3. Recording Rules for Repeated Gauge Queries

If the same Gauge expression is used by multiple dashboards, it can be precomputed:

```yaml
groups:
  - name: checkout-recording
    interval: 30s
    rules:
      - record: checkout_queue_depth:avg5m
        expr: avg_over_time(checkout_queue_depth{service="checkout"}[5m])
```

This rule creates a new series containing the 5-minute average of Gauge samples for each resulting label set. This is not the current Gauge value, so the `:avg5m` name should reflect its meaning. Pay attention to evaluation interval and sample count in the window; a recording rule cannot recover spikes that scrapes missed.

## 10. Common Troubleshooting

| Symptom | Possible Cause | Check / Fix |
| --- | --- | --- |
| Gauge is always 0 | `set` not updated, reading wrong source, initialized at 0 but never measured | Compare `/metrics` endpoint with source state; add proper measurement |
| Gauge only increases, never drops | Missing `dec` on exception/timeout paths, unbalanced lifecycle | Wrap with `try/finally` or `track_inprogress`; check for leaked tasks |
| Value drops suddenly after restart | Gauge kept in process memory and reinitialized | Check process restarts; re-measure from source of truth, do not apply Counter logic |
| Query has no data | Target down, wrong label selector, metric stopped emitting, stale data | Check `/targets`, `up`, endpoint, and query time range |
| Grafana value differs from app | Wrong unit, scrape lag, panel time range, wrong aggregation | Compare raw `/metrics`, PromQL, and panel at the same timestamp |
| Load spikes do not appear | Spike shorter than scrape interval, missed by sampling | Review scrape interval, add Counter/Histogram/event metrics |
| Summed Gauge is multiples of real value | Multiple replicas reporting the same global quantity | Remove incorrect `sum`; pick one source or non-overlapping per-shard model |
| Prometheus uses too much RAM | Gauge labels have too many values, churning continuously | Check series count and labels; fix instrumentation, normalize labels |
| Alert does not fire despite service error | Wrong labels, condition only uses missing Gauge, `for` not yet met | Check expression, evaluation interval, target health, and missing-data alerts |
| `rate(gauge[5m])` gives strange results | Using Counter logic on an up-and-down Gauge | Use `delta`/`deriv` or instrument an event Counter |

An immediately applicable troubleshooting workflow:

1. **Source:** what is the actual value from the queue manager, runtime, or OS?
2. **Exposition:** does the Gauge line at `/metrics` have the right type, unit, and labels?
3. **Scrape:** is the target `UP`, and are there timeouts or HTTP/TLS errors?
4. **Ingestion:** is the metric dropped or relabeled by `metric_relabel_configs`?
5. **Query:** is the instant selector right, are there enough samples in range, and is aggregation duplicating data?
6. **Dashboard/alert:** does the panel have the right unit and time range, and does the alert have `for` and a "No data" handling path?

Tracing from source to display prevents fixing the wrong layer. For example, a backlog Gauge stuck at 0 may be due to a stopped polling loop rather than a healthy service; if `up == 1` while application code stops calling `set`, Prometheus will keep scraping a stale value without knowing its semantics are wrong.

## 11. Practice Exercises

### Exercise 1 — Choose the Right Metric Type

Classify the following quantities and state why:

1. Number of currently open TCP connections.
2. Total HTTP 500 errors recorded.
3. Current bytes of available memory.
4. Processing duration of each request and p95 latency.
5. Number of pending jobs.
6. Total times jobs were enqueued since the application started.

**Suggested answers:** (1), (3), (5) are **Gauges**; (2), (6) are **Counters**; (4) typically uses a **Histogram** to observe distribution and estimate quantiles. A complete system can use both Counters and Gauges on the same workflow to capture both state and rate.

### Exercise 2 — Analyze Gauge Values

A Gauge `queue_depth` is scraped every 15 seconds and takes the values `5, 12, 30, 10, 4`. Answer:

- Is it valid for the Gauge to drop from 30 to 10?
- Is `max_over_time(queue_depth[1m])` guaranteed to be the true peak of the queue in that minute?
- Is `increase(queue_depth[1m])` the number of new jobs arriving in that minute?
- When the dashboard shows "No data", can you conclude the queue is empty?

**Suggested answers:** Dropping is valid; the observed max is 30 but a peak between scrapes could be missed; `increase` does not measure arriving jobs because the Gauge also decreases as jobs are processed; "No data" is not equivalent to 0.

### Exercise 3 — Write PromQL for a Dashboard

Suppose the application exposes `checkout_queue_depth{service,queue,env}` and `checkout_jobs_processed_total{service,queue,env}`. Write queries:

```promql
# Current queue depth of payments in production
checkout_queue_depth{queue="payments",env="prod"}

# 15m peak backlog per queue
max_over_time(checkout_queue_depth{env="prod"}[15m])

# Total job completion rate of checkout by queue
sum by (queue) (
  rate(checkout_jobs_processed_total{service="checkout",env="prod"}[5m])
)
```

Explain why `rate` is placed on the Counter in the last query, while `max_over_time` is placed on the Gauge in the second query. When aggregating across multiple instances, check whether instances count independent partitions of data.

### Exercise 4 — From Metrics to Actionable Alerts

Propose an alert when the backlog of `queue="payments"` exceeds 100 for at least 10 minutes. Include a plan to detect **the endpoint no longer providing metrics**, since `gauge > 100` alone does not cover missing data. A runbook should begin by checking `/targets`, worker health, job arrival/completion rates, and actual backlog in the queue.

A good solution does not just have a syntactically valid expression, but also **defines measurement meaning, source of truth, labels, and response to missing data**.

## 12. Takeaways for Operating Prometheus Correctly

A Gauge is a **snapshot of an existing quantity**: its value can go up, down, and stay still. Prometheus scrapes snapshots periodically, so interpretation must account for sampling, labels, and data freshness. For Gauges, start with the current value and `min_over_time`, `max_over_time`, `avg_over_time`; use `delta` or `deriv` when analyzing trends. Use Counters and `rate`/`increase` to measure events or processing rates; use Histograms when you need latency distributions.

The Gauge lifecycle runs across the pipeline **instrumentation → scrape/discovery/relabeling → TSDB → PromQL → recording/alerting rules → Grafana**. A well-designed metric has clear semantics, accurate updates, stable labels, controlled cardinality, and missing-data detection. Those are the conditions for Gauges to accurately reflect current state and support effective incident response.

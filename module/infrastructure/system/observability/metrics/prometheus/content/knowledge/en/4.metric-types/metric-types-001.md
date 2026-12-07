# Counter: Cumulative Quantities and Resetting on Process Restart

## 1. What Question Does a Counter Answer?

To monitor a system, we often need to know the **total number of events that have occurred**: how many requests an API has received, how many errors it has handled, how many bytes it has sent, or how many times it has retried a dependency. A **Counter** is a Prometheus metric type representing a **cumulative** quantity: its value normally only increases or stays the same within a counter's lifecycle and can **reset** when the process restarts.

In the `OBSERVABILITY_METRICS_PROMETHEUS` module, understanding Counters is the foundation for scrape operations, label selection, PromQL queries, designing recording/alerting rules, TSDB storage, Grafana visualization, and diagnosing anomalous fluctuations. This lesson is part of the **Metric Types** chapter and focuses on how Counters work, especially **resetting on process restart**.

After this lesson, you will be able to:

- Explain why a cumulative Counter value differs from a rate or the number of events over a time interval.
- Distinguish drops caused by resets, missing samples, and time series changes.
- Use `rate()`, `increase()`, `irate()`, and `resets()` while accounting for resets.
- Design metric names, labels, recording rules, and alerting rules that do not introduce errors when multiple instances restart.
- Practice instrumenting a Counter, scraping it, and observing restarts with Prometheus/Grafana.

## 2. Characteristics of a Counter

### 2.1. Cumulative Value Per Series

A typical Counter has the following properties:

1. **Cumulative quantity:** each event increases the value by one unit; it can also increase by a non-negative amount such as the number of bytes just sent.
2. **Monotonic within one lifecycle:** it does not decrease like a Gauge; operations like `inc()` or `inc(n)` are meaningful when `n` is non-negative.
3. **Has an initialization point and resets:** a process-local Counter usually starts at 0; when the process restarts, the new counter usually starts from 0 again.
4. **Each label set is a distinct series:** the metric name together with all label pairs identifies a time series. Do not mistakenly sum series with different units or meanings.

For example, the metric `checkout_requests_total` has two different series:

~~~text
# HELP checkout_requests_total Total checkout requests processed.
# TYPE checkout_requests_total counter
checkout_requests_total{service="checkout",instance="api-1:8080",result="success"} 1240
checkout_requests_total{service="checkout",instance="api-1:8080",result="error"} 28
~~~

`1240` and `28` are the total number of requests since the most recent initialization/reset of **each series**, not requests/second. To calculate requests/second, PromQL needs multiple samples over time.

### 2.2. Timestamps and Observed Values

Consider a series `checkout_requests_total{instance="api-1:8080",result="success"}`:

| Time (UTC) | Value | Interpretation |
| --- | ---: | --- |
| 02:00:00 | 120 | The counter has accumulated 120 requests |
| 02:00:15 | 127 | Increased by 7 in 15 seconds |
| 02:00:30 | 135 | Increased by 8 in 15 seconds |
| 02:00:45 | 135 | Did not increase between two scrapes |

From the start to 02:00:30, the increase is `135 - 120 = 15` over 30 seconds, equivalent to **0.5 requests/second** if there is no reset. This is an illustrative calculation based on two samples; the `rate()` algorithm also handles resets and extrapolates at window boundaries, so it does not always return exactly the difference between two points divided by the interval.

~~~mermaid
flowchart LR
    A["Application / exporter: increments Counter"] --> B["HTTP /metrics endpoint"]
    P["Prometheus scraper"] -->|"Periodic GET"| B
    B -->|"timestamp + value, labels"| P
    P --> D[("TSDB")]
    D --> E["PromQL: rate, increase, resets"]
    E --> F["Grafana / recording and alerting rules"]
    F --> G["Alertmanager receives alerts from Prometheus"]
~~~

The application or exporter provides the current value; **Prometheus actively scrapes**, attaches a timestamp when the endpoint does not provide one, and stores samples in TSDB. Grafana only queries and displays; Alertmanager receives alerts sent by Prometheus rather than computing directly on raw Counters.

### 2.3. How Counter Differs Semantically from Gauge

| Quantity to Monitor | Counter or Gauge? | Example Metric Name |
| --- | --- | --- |
| Total HTTP requests processed | **Counter** | `http_requests_total` |
| Total DB reconnection attempts | **Counter** | `db_reconnect_attempts_total` |
| Total bytes transmitted | **Counter** | `network_transmit_bytes_total` |
| Requests currently in progress | **Gauge** | `http_requests_in_flight` |
| Open DB connections | **Gauge** | `db_connections_active` |
| Current queue depth | **Gauge** | `queue_depth` |

A Counter can also accumulate **CPU time** (for example `process_cpu_seconds_total`). Taking `rate()` on a CPU time Counter produces CPU-seconds/second; this is a measure of resource consumption. You should not infer the metric type merely from whether the word "count" appears in the name.

## 3. Counter Resetting on Process Restart

### 3.1. Observable Phenomenon

Counters usually reside in process memory. After stopping an application and starting it again, the Counter is recreated from 0; subsequent scrapes may record a value **smaller** than the value before the restart.

| Time | Value | Event |
| --- | ---: | --- |
| 02:00:00 | 100 | Application operating normally |
| 02:00:15 | 109 | Increased by 9 requests |
| 02:00:30 | 119 | Increased by 10 requests |
| Between 02:00:30 and 02:00:45 | — | Process restarts and Counter reinitializes |
| 02:00:45 | 4 | New process has handled 4 requests |
| 02:01:00 | 10 | Continued increasing by 6 requests |

~~~text
Value
119 |              ●   before restart
109 |         ●
100 |    ●
 10 |                                 ●  after restart
  4 |                         ●
    +---------+-------+-------+-------+------> time
      02:00  02:00:15  02:00:30  02:00:45  02:01
                              reset ↗
~~~

Taking `10 - 100 = -90` directly and concluding "-90 requests" is **wrong**. The **observed** increases are `9 + 10 + 4 + 6 = 29`. However, the actual number of requests may be **higher than 29** if events occurred after the last sample before the restart and before the process stopped; Prometheus cannot recover data that was never observed. PromQL functions therefore only **estimate** the increase within the window from the available samples.

> A Counter **usually** resets when the process owning it restarts, but not every exporter Counter behaves this way. A restarted exporter may still read Counters from the kernel or an external system with persistent state; the source counter does not necessarily reset.

### 3.2. How Does Prometheus Detect Resets?

PromQL Counter functions detect drops between consecutive samples **within the same time series**. With the float sequence `100 → 109 → 119 → 4 → 10`, the step `119 → 4` is a reset signal. The rate calculation engine does not treat that drop as negative work.

Limitations to understand clearly:

- Prometheus sees **samples**, and does not inherently know the exact moment a process restarted.
- If a Counter resets and grows back above its old value **before the next scrape**, the reset may not show up in the data and will not be detected.
- If a target reappears with different `instance` or `pod` labels, it may be a **new series**. In that case, the old series ends and a new series begins; `resets()` per series will not necessarily detect the restart event.
- A decreasing Counter can be caused by instrumentation reinitialization, changing the data source behind the endpoint, or a monotonicity violation, not just a restart.
- When several samples are lost due to scrape errors, the accuracy of all rate estimations may also decrease.

To determine the root cause, correlate `resets()` with application logs, rollout/restart events, `process_start_time_seconds` (if exported by the app/exporter), and Prometheus `up`.

### 3.3. Reset vs. "No Data"

| Observation | Meaning |
| --- | --- |
| `120 → 120` | No Counter increase observed |
| `120 → 125` | Observed an increase of 5 |
| `120 → 3` | Sign of a Counter reset or inconsistent data |
| No new sample for the metric | Cannot conclude the Counter is 0; could be scrape error, metric disappeared, or filtered out |
| `up == 0` for a monitored target | Target scrape failed; not a 0-value sample of the application Counter |
| Target disappears from service discovery | Series may stop appearing instead of remaining `up = 0` |

Do not manually fill missing samples with `0` and run `rate()`, as this creates artificial drops that corrupt rate calculations.

## 4. PromQL Functions Used with Counters

The queries below assume the metric `checkout_requests_total` has labels `service`, `instance`, and `result`. Check the exporter's actual labels before using them.

### 4.1. `rate()`: Per-Second Average Rate

~~~promql
# Requests/second rate of each time series over 5 minutes
rate(checkout_requests_total[5m])

# Total requests/second rate by service
sum by (service) (rate(checkout_requests_total[5m]))
~~~

`rate(counter[5m])` examines multiple samples within the 5-minute window, handles detected resets, and extrapolates at window boundaries. If the Counter counts requests, the result is requests/second; if the Counter counts bytes, the result is bytes/second.

**At least two matching samples** are needed in the query range to compute a rate; a window too short relative to `scrape_interval` can easily produce empty results or fluctuate due to jitter. For alerts, `rate()` with a sufficiently long window is usually more stable than `irate()`.

### 4.2. `increase()`: Estimated Increase Over a Window

~~~promql
# Estimated number of requests occurring in 10 minutes
increase(checkout_requests_total[10m])

# Estimated total requests in 10 minutes by service
sum by (service) (increase(checkout_requests_total[10m]))
~~~

`increase()` also handles resets and extrapolation. Semantically, it corresponds to `rate()` multiplied by the window duration in seconds. The result **can be a decimal number**, even when the application only increments the Counter by integers. Do not use `increase()` as an exact event count source for accounting/billing; sampling can miss events between scrapes, especially when processes restart.

### 4.3. `irate()`: Instantaneous Recent Rate

~~~promql
# Based only on the last two samples in the window
irate(checkout_requests_total[5m])
~~~

`irate()` uses the two most recent points and handles a reset between them; it is useful when you want to see fast spikes on a dashboard, though it can be noisy. For alerts requiring a condition to hold across multiple evaluations, prefer `rate()`.

### 4.4. `resets()`: Number of Resets Detected from Data

~~~promql
# Number of drops detected per series over 1 hour
resets(checkout_requests_total[1h])

# View by instance, avoiding counting each result label as a separate restart
max by (service, instance) (resets(checkout_requests_total[1h]))
~~~

`resets()` counts the number of drops **observed** within the window for each series. When the same restart causes multiple `result` series to drop, `sum(resets(...))` can double-count; `max by (service, instance)` is a way to view the signal per instance, **without** turning it into an exact restart count.

### 4.5. Important Rule: Compute `rate()` First, `sum()` After

~~~promql
# Standard: handle resets per instance/series first, then sum
sum by (service) (
  rate(checkout_requests_total[5m])
)
~~~

If you sum raw Counters across multiple instances before computing the rate, instance A restarting while B is increasing can cause the total value to drop or jump abnormally and mask individual Counter resets. An expression like `rate((sum by (service) (checkout_requests_total))[5m:])` may be accepted by PromQL via subquery, but **should not be used** to compute the rate of distributed Counters.

### 4.6. Computing Error Ratio from the Rates of Two Counter Groups

~~~promql
# Error ratio (0 to 1) over total requests in a 5-minute window
sum(rate(checkout_requests_total{result="error"}[5m]))
/
sum(rate(checkout_requests_total[5m]))
~~~

**Do not** take the ratio of raw Counters across instances, because each instance has different initialization and reset times. When total traffic is 0 or there is no data, division may return `NaN`/a special value or no useful result depending on the expression. Alerts should include a sufficient traffic condition before concluding that the error ratio has increased.

## 5. Instrumenting a Counter Properly

### 5.1. Runnable Python Example for a Lab

This example uses the `prometheus_client` library. The program emits one simulated checkout event per second, marking every fifth event as an error.

~~~bash
python -m pip install prometheus-client
~~~

Create the demonstration file `counter_demo.py` in a separate lab directory:

~~~python
import time
from prometheus_client import Counter, start_http_server

CHECKOUT_REQUESTS = Counter(
    "checkout_requests",
    "Total simulated checkout requests by result.",
    ["result"],
)

# Ensure both series appear starting at 0 before the first event.
CHECKOUT_REQUESTS.labels(result="success")
CHECKOUT_REQUESTS.labels(result="error")

start_http_server(8000)

i = 0
while True:
    i += 1
    result = "error" if i % 5 == 0 else "success"
    CHECKOUT_REQUESTS.labels(result=result).inc()
    time.sleep(1)
~~~

Run:

~~~bash
python counter_demo.py
~~~

Open `http://localhost:8000/metrics` and look for lines like:

~~~text
# TYPE checkout_requests_total counter
checkout_requests_total{result="success"} 8.0
checkout_requests_total{result="error"} 2.0
~~~

Actual values will change over time. The Python library takes the base name `checkout_requests` and exports the Counter with the `_total` suffix. Some clients also export `*_created` for the Counter creation timestamp; that metric has a different meaning and is not a request-counting Counter.

Press Ctrl+C to stop and then restart the program: the local counter is recreated from `0`. Whether the reset is observable in Prometheus depends on scrape timing and the values before/after the restart.

### 5.2. Scrape Configuration

If Prometheus runs **on the same machine** as the Python program, an example job in `prometheus.yml` is:

~~~yaml
scrape_configs:
  - job_name: "checkout-demo"
    scrape_interval: 5s
    static_configs:
      - targets: ["localhost:8000"]
        labels:
          service: "checkout"
          environment: "lab"
~~~

This is a **standalone configuration snippet**. When merging into an existing Prometheus configuration, keep the other jobs and insert the entry into the appropriate `scrape_configs` list. If Prometheus runs **inside a container**, `localhost:8000` points to that container itself, so you need to use a host or service address reachable from the container.

After reloading the configuration and seeing the `checkout-demo` job in the `UP` state on the `/targets` page, run:

~~~promql
checkout_requests_total
sum(rate(checkout_requests_total[1m]))
sum(increase(checkout_requests_total[5m]))
resets(checkout_requests_total[10m])
~~~

Wait for enough samples in the window to get results. Then restart the Python program and observe the raw Counter, `rate()`, `increase()`, and `resets()`. `scrape_interval: 5s` is suitable for a lab; in production, choose the interval and PromQL window based on required resolution, resources, and incident detection latency.

### 5.3. Naming and Labels

| Component | Recommendation | Reason |
| --- | --- | --- |
| Metric | `checkout_requests_total` | `_total` suffix for cumulative totals |
| Unit | `bytes_total`, `seconds_total`, `_total` | Distinguishes the type of cumulative quantity and the rate after `rate()` |
| Useful labels | `service`, normalized `route`, `method`, `result` | Break down by dimensions with a controlled number of values |
| Labels to avoid | `request_id`, `user_id`, `session_id`, URLs with dynamic IDs | Every new value creates a new time series |
| When to increment | When the event actually happens and the result is known | Avoid double counting or marking success too early |
| Increment value | `inc()` or `inc(n)` with non-negative, meaningful n | Preserves monotonicity |

The exact convention for "processed request" should be defined: is the request **received**, **completed**, or **returned a successful response**? These meanings differ. You should increment the Counter at a single clear place in code, avoiding duplicate recording across multiple middleware layers.

## 6. Counters in the Metric Ecosystem

### 6.1. Counter and Classic Histogram

A classic histogram typically emits the following Counter series:

~~~text
http_request_duration_seconds_bucket{le="0.1"} 200
http_request_duration_seconds_bucket{le="0.5"} 480
http_request_duration_seconds_bucket{le="+Inf"} 500
http_request_duration_seconds_count 500
http_request_duration_seconds_sum 83.7
~~~

Classic histogram buckets are cumulative over **time** and by the `le` threshold: the `le="0.5"` bucket already includes observations belonging to the `le="0.1"` bucket. Do not directly sum buckets as if they were disjoint groups. `*_count` is a Counter. `*_sum` also normally increases if observations are non-negative; if negative observations occur, `*_sum` can decrease **without being a reset**.

~~~promql
# p95 latency from a classic histogram (seconds)
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

**Native histograms** use a structured histogram sample value, with their own PromQL rules; do not assume every sample is a float Counter. The example here applies to classic histograms.

### 6.2. Recording Rule: Storing Computed Rate Results

~~~yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: "service:checkout_requests:rate5m"
        expr: |
          sum by (service, result) (
            rate(checkout_requests_total[5m])
          )
~~~

A recording rule creates **new series** containing rate results, evaluated periodically. It does not modify the source Counter. Using recording rules prevents dashboards and alerts from repeatedly running expensive queries; you still need to control the number of generated series.

### 6.3. Alerting Rule: Error Ratio with a Sufficient Traffic Condition

Example alert if the checkout error ratio exceeds 5%, average traffic is greater than 1 request/second, and the condition persists for 10 minutes:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutErrorRateHigh
        expr: |
          (
            sum(rate(checkout_requests_total{result="error"}[5m]))
            /
            sum(rate(checkout_requests_total[5m]))
          ) > 0.05
          and
          sum(rate(checkout_requests_total[5m])) > 1
        for: 10m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Checkout error ratio exceeds 5% with sufficient traffic"
          description: "Check the application, dependencies, and logs around the error time."
~~~

The `and` operator here requires both conditions to be true simultaneously. Because `sum` does not preserve labels, the example calculates the ratio across **all instances**; for environments with multiple services, clusters, or environments, group consistently by the relevant labels so alerts have clear scope.

Prometheus **evaluates alerting rules**; once firing, Alertmanager **receives, groups, routes, and sends notifications**. Grafana can visualize traffic and errors, or has its own alerting mechanism; clearly define alert ownership to avoid duplicate notifications.

### 6.4. Service Discovery, Labels, and Cardinality

In Kubernetes or autoscaling environments, replacement Pods may carry new `instance`/`pod` labels; their counters are new series. Service discovery and relabeling help Prometheus find targets and normalize labels, but do not merge raw Counters from all instances into a single persistent Counter.

For example, 20 instances × 50 routes × 5 status classes: up to **5,000 series** for a single Counter name if every combination exists. Scraping every 15 seconds, sample volume can be around **20,000 samples/minute** if all series exist and are continuously emitted. Adding a unique `request_id` per request can grow the number of series to a level that severely impacts RAM, TSDB, and queries.

## 7. Troubleshooting Real-World Scenarios

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Counter drops suddenly | Restart, metric reinitialization, backend change | `resets()`, logs, `process_start_time_seconds`, deploy history |
| `rate()` is empty | Fewer than 2 samples, window too short, scrape error, or stale series | Raw metric, `/targets` page, adjust window appropriately |
| `rate()` has abnormal spike | Unrecognized reset, labels changed, faulty instrumentation | Compare raw samples by `instance` and restart times |
| Raw sum drops during scale-down | Instance series removed from total | `sum(rate(...))` instead of taking rate of summed Counters |
| Counter stays at 0 for a long time | No events, code path not incrementing, or requests routed elsewhere | Send test traffic and inspect instrumentation |
| Counter missing while `up=1` | Labelset not yet initialized, exporter dropped metric, or metric relabel dropped it | `/metrics` endpoint, `metric_relabel_configs` |
| `resets()` high despite single restart | Multiple labelsets reset together | Group by `instance` and avoid `sum` across all labels |
| `increase()` returns a decimal | Extrapolation at window boundaries | Interpret as an estimated increase |
| Counter rises but API is very slow | Counter measures volume, not latency | Instrument a Histogram for latency and saturation metrics |

Mistakes to avoid:

- **Using a Gauge instead of a Counter for easier-to-read values:** the metric type must reflect semantics; traffic/second should be derived from a Counter using `rate()`.
- **Manually adding negative offsets to a Counter on restart:** breaks cumulative semantics; let the Counter reset and use appropriate PromQL.
- **Assigning 0 to nonexistent samples:** creates fake resets and corrupts charts/alerts.
- **Treating `resets()` as a guaranteed restart count:** the engine only sees drops between samples of the same series.
- **Using `increase()` as an exact audit event count:** it involves extrapolation and risks missing events between scrapes.
- **Creating labels per user or per request:** leads to excessive cardinality.

## 8. Verification Lab and Self-Assessment Questions

### 8.1. Observable Restart Scenario

1. Run the Python demo in section 5, open `/metrics`, and record the raw Counter for `result="success"`/`result="error"`.
2. In Prometheus, run `checkout_requests_total`; observe `job`, `instance`, `service`, and `result`.
3. Run `sum(rate(checkout_requests_total[1m]))` and `sum(increase(checkout_requests_total[5m]))`; interpret the unit of each expression.
4. Run `resets(checkout_requests_total[10m])` before restarting; save the result if there are enough samples.
5. Stop and restart the Python program; wait a few scrape cycles, then compare the raw Counter with `rate()` and `resets()`.
6. In Grafana, create a raw Counter panel by `instance`/`result` and a panel for `sum(rate(checkout_requests_total[5m]))`. Explain why the raw Counter line can drop while the rate remains meaningful when sampling is adequate.

**Expected result:** the local Counter can drop after a restart; `rate()` does not treat that drop as "negative requests"; `resets()` increases when samples show a reset. If the reset occurs between scrapes and the Counter already exceeds its previous value, `resets()` may not increase.

### 8.2. Questions

1. A Counter has samples `(t=0s, 50)`, `(t=15s, 65)`, `(t=30s, 3)`, and `(t=45s, 9)`. Why is `(9 - 50) / 45` wrong? What increases can be observed?
2. Two instances serve an API together; instance A restarts, instance B runs normally. Why must we use `sum(rate(requests_total[5m]))`?
3. A metric `active_sessions` drops from 100 to 80 even though the process did not restart. Should this metric be a Counter or a Gauge?
4. A Pod is removed from service discovery and `resets()` does not increase. Can we conclude the Pod did not restart?
5. To alert on an increasing 5xx error ratio, which Counters do you need and why must sufficient traffic be considered?

**Suggested answers:** (1) A reset occurred; the minimum observed increase is `15 + 3 + 6 = 24`, though events before the restart could still be missed. (2) `rate()` needs to handle resets separately per series before aggregating. (3) Gauge, because the number of active sessions naturally rises and falls. (4) No; series disappearance or resets occurring between scrapes can hide the event. (5) Total requests Counter and error requests Counter, dividing the two corresponding `rate()` sums; low traffic easily makes the ratio volatile and causes noisy alerts.

## 9. Operational Takeaways

**A Counter measures the cumulative total since the most recent initialization or reset.** Do not use raw values as requests/second; use `rate()` or `increase()` to analyze over a window, and use `resets()` to assist investigations. When multiple instances run concurrently, **compute the rate per series first, then aggregate**.

Restarts are normal behavior in service operations; scrape configuration, labels, PromQL, recording/alerting rules, and Grafana must account for Counter resets or series changes. You also need to control cardinality, sample quality, and TSDB retention limits so observability data remains meaningful and efficient.

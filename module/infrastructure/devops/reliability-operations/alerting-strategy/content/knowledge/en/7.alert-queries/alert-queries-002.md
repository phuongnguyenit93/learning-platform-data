# Calculating Counter Rates and Handling Counter Resets

In monitoring systems, many metrics are exported as counters: total requests received, total errors, bytes transmitted, or retry counts. A counter only increases during a process's lifetime and can return to its initial value when the process restarts. Therefore, the current value of a counter generally does not indicate the rate of activity. To build meaningful alerts, you must calculate the increase over time and properly handle counter resets.

In the DEVOPS_ALERTING_STRATEGY operational alerting strategy, counter queries are the foundation for alerts on traffic, error rates, retries, throughput, and SLOs. Using the wrong function or aggregating in the wrong order can lose reset information, produce negative rates, or misjudge service health. This lesson focuses on reading counters, choosing between `rate`, `increase`, or `irate`, handling resets per time series, and testing queries before putting them on-call.

After this lesson, you will be able to:

- Recognize a counter and distinguish it from a gauge.
- Explain how Prometheus handles counter resets in `rate()` and `increase()`.
- Choose `rate()`, `increase()`, `irate()`, and `resets()` according to the goal.
- Write counter aggregation queries in the right order so individual instance resets are not masked.
- Analyze the impact of restarts, label changes, and missing scrape samples.
- Design alerts from request rates, error rates, and reset counts.
- Test queries and alert rules with increasing, resetting, and missing counter data.

## 1. What is a counter?

A counter is a metric representing a cumulative total. Its value only increases or stays constant during a process's lifetime; when the process restarts, the counter may start again from 0 or a new initial value.

Examples:

- Total HTTP requests received.
- Total 5xx responses.
- Total bytes sent over the network.
- Total retries.
- Total completed jobs.
- Total read/write errors recorded by a process.

A counter might have samples over time as follows:

| Timestamp | Counter value | Interpretation |
|---|---:|---|
| 10:00 | 120 | Cumulative total at start time |
| 10:01 | 180 | Increased by 60 |
| 10:02 | 245 | Increased by 65 |
| 10:03 | 310 | Increased by 65 |
| 10:04 | 18 | Process restarted, counter restarted |
| 10:05 | 72 | After restart, increased by 54 |

If you subtract the first sample from the last sample across the entire range, you get 72 - 120 = -48. A negative result does not mean the system processed a negative number of requests. It shows that direct subtraction ignored the reset.

Prometheus provides functions like `rate()`, `increase()`, `irate()`, and `resets()` to analyze counters over a range vector. These functions assume the input data has counter semantics. PromQL cannot turn a gauge into a counter just because the metric name ends in `_total`.

### How do counters and gauges differ?

| Characteristic | Counter | Gauge |
|---|---|---|
| Meaning | Cumulative total since startup | Current value at measurement time |
| Direction of change | Never decreases, except on reset | Can increase or decrease |
| Examples | Total requests, total errors, total bytes | Queue depth, CPU utilization, temperature |
| Common functions | rate(), increase(), irate(), resets() | avg_over_time(), max_over_time(), deriv(), delta() |
| How to read | Rate or amount of increase over an interval | Current level, fluctuation, or trend |

Queue depth is a gauge because the message count increases when messages arrive and decreases when workers process them. Total messages received is a counter. Two metrics can describe the same queue while answering two different questions.

## 2. Why not read counter values directly?

A counter's value typically grows with process uptime. A long-running instance can have a higher counter than a newly started instance, even if the new instance has a higher current processing rate.

For example:

- Instance A has 10 million requests since startup.
- Instance B has 100 thousand requests since startup.
- A is currently handling 20 requests/second.
- B is currently handling 200 requests/second.

Comparing current values would make A look more active, whereas B actually has the higher rate. To measure activity over a period, you need to compute the counter's increase over time.

With a counter increasing steadily from 1,000 to 1,600 over 5 minutes, the increase is 600 requests. The average rate is:

\[
\text{Rate}=\frac{1,600-1,000}{300}=2\text{ requests/second}
\]

Querying the rate makes it possible to compare instances with different lifetimes and detect changes in recent activity.

## 3. rate(): average rate and reset handling

`rate()` calculates the average per-second rate of increase of a counter over a time window. The function adjusts for counter decreases treated as resets and extrapolates the result to the window boundaries to estimate the rate across the full interval.

Example:

    rate(http_requests_total[5m])

The result is the average per-second request rate over a 5-minute window. If the counter drops between two samples, Prometheus assumes the counter has reset and counts the increase after the reset rather than treating the drop as a negative value.

### Counter reset example

Suppose counter samples are collected as follows:

| Timestamp | Counter |
|---|---:|
| 10:00 | 950 |
| 10:01 | 980 |
| 10:02 | 4 |
| 10:03 | 34 |

At 10:02, the counter drops from 980 to 4. Prometheus recognizes this drop as a reset. The increase after the reset from 0 to 4 is counted as 4, and then from 4 to 34 is 30. The result is not a negative increase of -976.

However, Prometheus cannot recover the exact number of requests that occurred after the last scrape before the process restarted and before the counter was scraped again. If requests occurred during the unobserved gap, that information can be lost. An appropriate scrape interval and restart monitoring help reduce this blind spot.

Example query for total request rate by service:

    sum by (service) (
      rate(http_requests_total{job="checkout"}[5m])
    )

The query computes the rate for each time series individually first, and then sums by service. This ordering is critical when there are multiple instances and each instance can restart independently.

### Choosing the window for rate()

A window that is too short may lack at least two samples or be overly sensitive to scrape latency. A window that is too long smooths the signal but delays change detection.

A practical guideline is to choose a range window larger than several scrape intervals; roughly four times the scrape interval is often used as a starting point. This is a rule of thumb, not a hard limit. You should check the evaluation interval, scrape interval, target stability, and desired detection time.

For example:

- Scraping every 15 seconds: a 1–5 minute window can be a starting point to test.
- Scraping every 30 seconds: a 2–5 minute window usually provides more samples.
- Scraping every 60 seconds: a 5-minute or longer window may be more suitable.

Verify that real data has enough samples inside the window. Do not copy a fixed window across every job without checking.

## 4. increase(): total increase over a window

`increase()` calculates the total amount a counter increased within the selected window, with reset adjustment and extrapolation similar to `rate()`. This function is useful when the question is "how many requests or errors occurred in this interval?" rather than "how many per second?".

Example for total requests in 1 hour:

    sum by (service) (
      increase(http_requests_total{job="checkout"}[1h])
    )

Example for 5xx responses in 5 minutes:

    sum by (service) (
      increase(http_requests_total{
        job="checkout",
        code=~"5.."
      }[5m])
    )

The result of `increase()` can be a decimal number even though the counter only increments by integers. This happens because Prometheus extrapolates to the window boundaries, since scrape samples do not necessarily align exactly with the start and end timestamps of the range.

Semantically, `increase()` is equivalent to `rate()` multiplied by the number of seconds in the window. You can use `increase()` to set conditions based on total errors in an interval, such as more than 100 errors in 5 minutes. However, if traffic varies widely across services, an error ratio is usually more appropriate than an absolute error count.

## 5. irate(): instantaneous rate from the last two samples

`irate()` calculates the rate from the two most recent samples in the range vector. This function is useful for observing changes very close to the current time, such as a dashboard that needs to reflect a sharp spike.

Example:

    irate(http_requests_total{job="checkout"}[5m])

Although the window is 5 minutes, `irate()` uses only the last two samples available within the window. As a result, the value can swing sharply after every scrape.

You should not default to `irate()` for every alert. A brief burst or scrape delay can cause the value to fluctuate wildly, making the alert flap continuously. For most operational alerts, `rate()` over an appropriate window is more stable and easier to interpret. `irate()` can be useful for dashboards or investigating short-lived spikes.

### Comparing the functions

| Function | Result | Handles resets | Common use case |
|---|---|---|---|
| rate(v[5m]) | Average per-second rate | Yes | Alerts and recording rules |
| increase(v[1h]) | Estimated total increase in the window | Yes | Total requests, errors, or bytes in an interval |
| irate(v[5m]) | Rate from the last two samples | Yes | Dashboards and investigating instantaneous spikes |
| resets(v[1h]) | Number of resets in the window | Detects counter decreases | Diagnosing restarts or process lifecycle |

These functions require a range vector with enough samples. If the range lacks at least two valid samples, no result may be returned. Do not interpret an empty result as a rate of 0.

## 6. resets(): detecting counter resets

`resets()` counts how many times a counter reset within the window. For standard float counters, Prometheus treats a sample lower than the immediately preceding sample as a reset.

Example:

    resets(http_requests_total{job="checkout"}[1h])

The result is the reset count for each time series over one hour. You can group by service and instance to find processes restarting repeatedly:

    sum by (service, instance) (
      resets(http_requests_total{job="checkout"}[1h])
    )

A reset is not necessarily an error. A deployment with planned rolling restarts can produce normal resets. What matters is an abnormal number of restarts, multiple instances resetting simultaneously, or resets coinciding with elevated errors and latency.

You can build a diagnostic alert when a process resets multiple times in an interval:

    sum by (service, instance) (
      resets(http_requests_total{job="checkout"}[15m])
    ) > 3

The threshold of 3 times in 15 minutes is only an example. It must be tuned based on deployment frequency, autoscaling, and how processes are replaced. Reset alerts should typically be accompanied by process start time, container restart count, logs, and deployment events to find the root cause.

### Resets can go unobserved

Prometheus detects a reset when it sees the counter decrease between two consecutive samples. If a process restarts and the counter already increases past its previous value before the next scrape, the decrease may not appear in the observed data and the reset may go undetected.

For example, a counter is at 980, the process restarts to 0, and then increments to 1,100 before the next scrape. Prometheus only sees 980 followed by 1,100. From those two samples, a restart cannot be inferred.

To improve visibility into process lifecycles, combine:

- A process start time metric if provided by the application or exporter.
- Container restart counts or pod status from the orchestration platform.
- Deployment events and startup logs.
- A scrape interval suited to the rate of activity.
- `resets()` on key counters.

`resets()` only counts resets visible in the time series; it does not replace process lifecycle monitoring.

## 7. Calculate rate before aggregating

This is a critical rule when there are multiple instances: apply `rate()` to each time series first, then sum or aggregate by service.

Correct approach:

    sum by (service) (
      rate(http_requests_total[5m])
    )

Because each instance has its own lifecycle, one instance may reset while another continues increasing normally. If raw counters are summed before handling resets, increases on healthy instances can mask the decrease on a restarted instance. In that case, calculating `rate` on the sum can miss the reset or produce an incorrect rate.

Example:

| Sample | Instance A | Instance B | Total |
|---|---:|---:|---:|
| T0 | 1,000 | 2,000 | 3,000 |
| T1 | 1,100 | 2,100 | 3,200 |
| T2 | 10 (reset) | 2,200 | 2,210 |
| T3 | 60 | 2,300 | 2,360 |

If you calculate the rate per instance and then sum, Prometheus handles A's reset independently of B's growth. If you sum counter values first, the total drops from 3,200 to 2,210 and accurately identifying each instance's reset becomes difficult; with many instances, increases can completely hide decreases.

Apply the same principle to error rate:

    sum by (service) (
      rate(http_requests_total{code=~"5.."}[5m])
    )
    /
    sum by (service) (
      rate(http_requests_total[5m])
    )

Calculate the rates separately for the error group and total requests first, then divide the two aggregated results sharing the same labels. Do not compute per-instance ratios and take a simple average, because instances with different traffic volumes would be weighted incorrectly. The service ratio must be the total error rate divided by the total request rate.

## 8. Counter resets, labels, and time series lifecycle

A time series is uniquely identified by its metric name and full set of labels. If a label changes, Prometheus treats it as a different series.

For example, when a new pod has a different name, the new pod's counter does not continue the old counter. The old series stops updating and a new series starts from its initial value. This is not a reset within the same series; it is a change in series identity.

Points to keep in mind:

- Keep labels stable according to the metric's semantics, such as `service`, `route`, `method`, or `instance`.
- Do not use request ID, user ID, or session ID as labels because cardinality grows rapidly.
- For pods whose names change on deployment, aggregate rates by `service` after calculating the rate per series.
- Do not rely on absolute counter values to compare two pods with different lifetimes.
- When tracking restarts is required, use process lifecycle metrics or data from the orchestrator.

If a label is changed during a rollout, there may be a period where old and new data coexist. Inspect dashboards by service and instance to understand how traffic is being distributed.

## 9. Common alerting queries

### Request rate by service

    sum by (service) (
      rate(http_requests_total{job="checkout"}[5m])
    )

Used to observe request rates and detect abnormal traffic surges or drops.

### 5xx error rate

    sum by (service) (
      rate(http_requests_total{
        job="checkout",
        code=~"5.."
      }[5m])
    )

Used to measure the absolute error rate. Can be combined with error ratio and SLOs to determine severity.

### Error ratio with volume guard

    (
      sum by (service) (
        rate(http_requests_total{
          job="checkout",
          code=~"5.."
        }[5m])
      )
      /
      sum by (service) (
        rate(http_requests_total{job="checkout"}[5m])
      )
    ) > 0.03
    and on (service)
    sum by (service) (
      rate(http_requests_total{job="checkout"}[5m])
    ) > 5

The query requires the 5xx ratio to exceed 3% and the request rate to exceed 5 requests per second. Thresholds must be based on SLOs and actual traffic characteristics.

### Total requests in 1 hour

    sum by (service) (
      increase(http_requests_total{job="checkout"}[1h])
    )

Used for request volume reporting or conditions based on total events in an interval.

### Tracking abnormal resets

    sum by (service, instance) (
      resets(http_requests_total{job="checkout"}[15m])
    ) > 3

Used to detect instances with frequent counter resets. Cross-reference with deployments and restart counts to distinguish planned restarts from crash loops.

### Alerting on missing data

An empty `rate` query does not mean the rate is 0. You can monitor scrape targets:

    up{job="checkout"} == 0

And check whether an important target has disappeared from the series set:

    absent(up{job="checkout"})

Configure labels and service discovery appropriately. Do not replace empty values with 0 if doing so removes the ability to distinguish no data from genuine zero activity.

## 10. Recording rules for query reuse

If multiple dashboards and alerts need the same calculation, recording rules standardize the query and reduce duplication. Example:

    groups:
      - name: checkout-recording
        interval: 30s
        rules:
          - record: service:http_requests:rate5m
            expr: |
              sum by (service) (
                rate(http_requests_total{job="checkout"}[5m])
              )

          - record: service:http_request_errors:rate5m
            expr: |
              sum by (service) (
                rate(http_requests_total{
                  job="checkout",
                  code=~"5.."
                }[5m])
              )

          - record: service:http_error_ratio:rate5m
            expr: |
              service:http_request_errors:rate5m
              /
              service:http_requests:rate5m

These recording rules are evaluated in the same group. In real deployments, verify that output labels of the rules are compatible and handle cases where the denominator is 0 or series do not exist. If a volume guard is needed, add a separate condition in the alert expression.

Example alert using recording rules:

    groups:
      - name: checkout-alerts
        rules:
          - alert: CheckoutHighErrorRatio
            expr: |
              service:http_error_ratio:rate5m > 0.03
              and on (service)
              service:http_requests:rate5m > 5
            for: 5m
            labels:
              severity: page
              team: checkout-oncall
            annotations:
              summary: Checkout error ratio is high
              description: Check request rate, 5xx responses and dependencies.

Follow a consistent naming convention for recording rules that specifies the source metric, transformation, and window. When changing counter definitions or labels, update shared rules, dashboards, and alerts.

## 11. Testing queries and reset handling

A query can be syntactically valid yet semantically wrong. Test the following scenarios:

| Scenario | Test data | Expected result |
|---|---|---|
| Steadily increasing counter | 100, 160, 220, 280 | Positive and stable rate |
| Constant counter | 100, 100, 100, 100 | Rate equals 0 when enough samples exist |
| Counter reset | 100, 160, 15, 45 | Non-negative rate counting the post-reset increase |
| Two instances, one resets | A drops, B keeps increasing | Total rate handles each series' reset before summing |
| New counter after pod replacement | Old series stops, new series appears | Service-level total rate continues reflecting active series |
| Missing scrape samples | Gap with no samples | Do not conclude rate is 0 |
| Low traffic | Only a few requests in the window | Volume guard or low-traffic policy handles appropriately |
| Repeated resets | Counter drops multiple times in the window | `resets()` shows the observed reset count |
| High label cardinality | Add a dynamic label to a test metric | Detect series growth and remove inappropriate labels |

Prometheus provides a tool to validate rules:

    promtool check rules alerting-rules.yml

To test behavior against sample series, use rule unit tests:

    promtool test rules alerting-rules_test.yml

The test suite should include normal increasing counter series, mid-window counter resets, multiple instances with non-simultaneous resets, error ratios above threshold, low traffic, and missing series. Verify both pending, firing, and resolved alert timing. Do not just confirm that the expression returns a number.

## 12. Common mistakes

- **Using the current counter value as a rate.** Cumulative values depend on process uptime; use `rate` or `increase`.
- **Manually subtracting two samples.** This easily produces negative values on counter resets and misses resets inside the window.
- **Summing counters before calling rate.** One instance's reset can be masked by another instance's increase.
- **Using irate for every alert.** The last two samples are sensitive to spikes and scrape latency, causing alert flapping.
- **Using rate on gauges.** Queue depth or CPU utilization can go up and down; use gauge-appropriate functions.
- **Choosing too short a range window.** Not enough samples or heavily fluctuating signal.
- **Assuming every restart is a failure.** Rolling deployments and autoscaling can cause expected resets.
- **Assuming every reset is detected.** A restart between scrapes may not leave an observable decrease in samples.
- **Using dynamic labels.** High cardinality increases cost and makes queries harder to aggregate.
- **Turning no data into zero.** Can mask scrape failures or missing targets.
- **Testing queries only with steadily increasing counters.** Must test resets, multiple instances, missing samples, and label churn.

## 13. Self-check

1. Why should you not use the current value of a counter to compare rates between two instances?
2. How do `rate()` and `increase()` differ in units and the questions they answer?
3. How does Prometheus handle a counter decrease between two samples?
4. Why must you calculate `rate` per time series before summing by service?
5. In what situations is `irate()` suited for dashboards vs. alerts?
6. What can `resets()` help detect, and what are its limitations?
7. What can happen if a counter resets and then increases past its old value before the next scrape?
8. Why should you not convert an empty query result to 0 without checking telemetry?

**Suggested answers:** A counter is a cumulative total and therefore depends on uptime; `rate()` returns the average per-second rate while `increase()` estimates the total increase over the window. When seeing a counter decrease, Prometheus adjusts it as a reset and counts the increase after the reset; it cannot recover events not scraped while the process was down. Calculate rate per series before summing so resets across instances are not hidden. `irate()` uses the last two samples so it suits observing rapid changes, but is usually too sensitive for alerts. `resets()` counts observed drops but does not detect every restart if the reset occurred between scrapes and the counter already exceeded its previous value. An empty query can mean missing data or no series, not a rate of zero.

Counters are the foundational data source for traffic, error, and SLO queries. By understanding counter lifecycles, choosing `rate` or `increase` for the intended question, handling resets per time series before aggregating, and testing against abnormal data, operations teams can build accurate and reliable alerts.

# Distinguishing Counter, Gauge, and Histogram When Building Conditions

In Prometheus, the metric type determines how data is interpreted and which operations are appropriate when writing alert queries. A counter represents a cumulative total that only increases; a gauge represents a value that can go up or down; a histogram distributes observations into buckets to describe latency, size, or another continuous quantity. Using the wrong operation can trigger false alerts, miss incidents, or invalidate the statistical meaning of the data.

When building an alert rule, start by asking what the metric is measuring and what its changes mean. Only then should you choose the PromQL function, evaluation window, aggregation method, and threshold. A syntactically valid query can still be operationally wrong if it treats a counter like a gauge, adds histogram quantiles together, or aggregates away labels needed for routing.

After this lesson, you will be able to:

- Identify counters, gauges, and histograms from metric names, HELP/TYPE metadata, and how values change.
- Choose `rate()`, `increase()`, `over_time()` functions, and `histogram_quantile()` appropriate to the metric type.
- Write alert conditions for error rates, resource utilization, latency, and the ratio of requests meeting a threshold.
- Aggregate data while preserving the labels required for service, cluster, region, and routing.
- Avoid common mistakes such as applying rate after sum, averaging p95 across instances, or mistaking histogram buckets for gauge values.
- Test queries with realistic data and edge cases before deploying to production.

## 1. Identify the metric type before writing a query

Prometheus stores time series consisting of a metric name, a label set, and timestamped samples. The metric type describes how to interpret the sequence of values; it is not merely a decorative label.

| Type | Meaning | Typical value shape | Operational question |
|---|---|---|---|
| Counter | Cumulative total; only increases or resets to 0 when the process restarts. | 120, 145, 190, 0, 8, 17. | How many events occurred in an interval, or what is the event rate? |
| Gauge | Current value; can increase or decrease. | 12, 15, 9, 21, 7. | How much resource, work, or utilization is there right now? |
| Histogram | Distribution of observations across buckets; also includes sum and observation count. | Cumulative buckets, sum, and count. | How are latency or size distributed; how many observations fall below a limit? |

With Prometheus client libraries, metrics endpoints typically expose TYPE metadata. You can inspect it via the metrics endpoint or Prometheus metadata query APIs. Metric names also provide hints, though they do not replace verifying the definition.

For example:

- http_requests_total is usually a counter because each new request increments the total request count.
- process_resident_memory_bytes is usually a gauge because current RAM usage can increase or decrease.
- http_request_duration_seconds is usually a histogram because each request produces a response time observation.

A metric name ending with the `_total` suffix often suggests a counter, but you should read HELP/TYPE metadata and instrumentation documentation. Never infer the type solely from the name.

## 2. Counter: querying event rates and counts

A counter accumulates the number of times an event has occurred since the process or exporter started. A counter value is not a rate. If `http_requests_total` equals 50,000, that only indicates the total requests recorded since the last reset within the scope of that series.

For alerting, you typically need to know how fast the counter is increasing or how much it increased over a time period.

### rate(): average per-second rate

`rate()` calculates the average per-second rate of increase of a counter within a range vector. For example:

~~~promql
rate(http_requests_total[5m])
~~~

The result is the per-second request rate over a 5-minute window, for each series. `rate()` handles counter resets by detecting decreases in value between samples. It also extrapolates to the window boundaries, so the result is a rate estimate based on observed samples.

To calculate the 5xx error ratio:

~~~promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
~~~

The numerator is the 5xx request rate; the denominator is the rate of all requests in the same scope. The result is the error ratio within the window, not a percentage unless multiplied by 100. When comparing against a 2% threshold, you can compare directly against `0.02`.

### increase(): number of events increased in the window

`increase()` estimates how much a counter has increased over the interval:

~~~promql
increase(http_requests_total[1h])
~~~

The result approximates the number of requests recorded in one hour. Due to Prometheus extrapolation, the result can be a floating-point number even though the underlying counter only increments by integers. Use `increase()` when the question is "how many events occurred in this interval"; use `rate()` when the question is "what is the per-second rate".

### Always apply rate before aggregating

When there are multiple instances, compute the rate on each series first before summing:

~~~promql
sum by (service, cluster) (
  rate(http_requests_total[5m])
)
~~~

This ordering allows Prometheus to detect resets on each individual counter before adding them together. If you sum counters first and then apply rate:

~~~promql
rate(
  (sum by (service, cluster) (http_requests_total))[5m:]
)
~~~

a reset on one instance can be masked by increases on other instances, producing an inaccurate rate. This is a key reason to apply `rate()` or `increase()` to each series before aggregation.

### Choosing the rate window

- Short windows react quickly but are sensitive to low traffic, scrape intervals, and brief fluctuations.
- Long windows are more stable but can delay detection or retain the tail of an error spike that has already ended.
- The range typically needs enough scrape samples to compute a reliable slope. A window that is too short relative to the scrape interval may lack sufficient data.

For alerting, `rate()` is usually more appropriate than `irate()`. `irate()` uses the two most recent samples and reacts very quickly to instantaneous changes, which is useful for some graphs but prone to noise if used as a paging condition. Choose the window based on traffic, scrape interval, and required response time.

### Example: error rate alert

~~~promql
(
  sum by (service, cluster) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  /
  sum by (service, cluster) (
    rate(http_requests_total[5m])
  )
) > 0.02
~~~

This condition detects an error ratio exceeding 2% per service and cluster. In a real rule, you need to account for minimum traffic, pending duration, owner labels, and cases where the denominator is 0. If there are no requests, division may produce no result; that does not mean the error ratio is 0.

## 3. Gauge: querying current values and trends

A gauge represents a value that can increase or decrease. Common examples:

- Number of in-flight requests.
- Current queue depth.
- Memory currently in use.
- Number of open connections.
- Temperature or CPU utilization at the time of measurement.

With gauges, you typically query the current value directly:

~~~promql
process_resident_memory_bytes
~~~

Example alert for memory usage exceeding 90% of the container limit, assuming both metrics have matching `container` and `pod` labels:

~~~promql
container_memory_working_set_bytes
/
container_spec_memory_limit_bytes
> 0.9
~~~

In a real environment, you need to filter out containers without a memory limit or with a denominator equal to 0, exclude series that do not represent monitored workloads, and preserve labels needed for routing. If the limit metric is unavailable in the kubelet/cAdvisor version in use, choose an equivalent capacity source and verify units.

### Time-window functions for gauges

The `over_time()` functions summarize gauge values over a window:

| Function | Meaning | Usage example |
|---|---|---|
| avg_over_time() | Average of samples in the window. | 10-minute average CPU utilization. |
| max_over_time() | Maximum value in the window. | Detecting memory spikes or peak queue depth. |
| min_over_time() | Minimum value in the window. | Detecting available workers dropping too low. |
| last_over_time() | Most recent sample in the window. | Getting the last value still present in the range. |
| deriv() | Linear per-second slope from gauge samples. | Estimating whether memory is rising or falling rapidly. |
| predict_linear() | Linear extrapolation from the gauge trend. | Estimating whether disk space may run out in the near future. |

Example of detecting persistently high queue depth:

~~~promql
min_over_time(checkout_queue_depth[10m]) > 1000
~~~

This condition is only true if every sample in the 10-minute window is greater than 1000. It is stricter than checking only the current value, but it may miss a brief, high-impact spike. If the goal is to detect peaks, use `max_over_time()`; if you need to confirm a condition is sustained, `min_over_time()` can be appropriate.

Example of forecasting filesystem capacity:

~~~promql
predict_linear(node_filesystem_avail_bytes[6h], 4 * 3600) < 0
~~~

This expression forecasts that available capacity will drop below 0 within the next 4 hours if the linear trend over the past 6 hours continues. This is an estimate, not a guaranteed prediction. You should exclude virtual filesystems, tmpfs, or irrelevant mounts; consider periodic write patterns; and combine it with a remaining capacity threshold to avoid false alerts when a trend has just shifted.

### Do not use rate() on gauges

`rate()` and `increase()` are designed for counters. Applying them to a gauge can produce hard-to-interpret results, especially when the gauge decreases. For gauges, use the direct value, `over_time()`, `deriv()`, or `predict_linear()` depending on the question.

For example, the number of open connections is a gauge. A reasonable alert might be:

~~~promql
max by (service, instance) (db_connections_active)
/
max by (service, instance) (db_connections_limit)
> 0.85
~~~

If you want to alert on a sustained condition, you can use `avg_over_time()` or `min_over_time()` depending on the condition you want to verify. Avoid mechanically aggregating numerator and denominator with `max` if the series do not share the same scope or labels.

## 4. Histogram: understanding distributions instead of a single value

A histogram records multiple observations, such as request duration, payload size, or job processing time. With a classic histogram in Prometheus, the client typically exposes three metric families:

- `metric_bucket`: number of observations less than or equal to the bucket upper bound.
- `metric_sum`: sum of all observed values.
- `metric_count`: total number of observations.

For example, with `http_request_duration_seconds`:

- `http_request_duration_seconds_bucket{le="0.1"}` is the number of requests taking no more than 0.1 seconds.
- `http_request_duration_seconds_bucket{le="0.5"}` is the number of requests taking no more than 0.5 seconds.
- `http_request_duration_seconds_bucket{le="+Inf"}` is the total number of observations.
- `http_request_duration_seconds_sum` is the total duration of the requests.
- `http_request_duration_seconds_count` is the number of observed requests.

Classic buckets are cumulative. The `le="0.5"` bucket already includes the observations in the `le="0.1"` bucket. Do not add buckets together to compute the total number of requests.

### Calculating the average from sum and count

Average response time over a 5-minute window:

~~~promql
sum by (service, cluster) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service, cluster) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

This is the average of observations within the window. Averages can hide distribution tails: a majority of very fast requests can keep the average low even when a small group of requests is extremely slow.

### Calculating quantiles with histogram_quantile()

With a classic histogram, `histogram_quantile()` requires rate-calculated buckets with the `le` label preserved:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, cluster, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

The query estimates the p95 request duration by service and cluster. Do not drop the `le` label before calling `histogram_quantile()`, because the function needs bucket boundaries to interpolate the quantile. Buckets must be configured appropriately for the latency range the organization cares about; if buckets are too sparse, quantile estimation accuracy degrades.

Do not calculate p95 per instance and then average them to get a service-wide p95. Quantiles are not additive; aggregate bucket counts first and then calculate the quantile on the combined distribution. Similarly, do not directly sum per-pod p95 values.

### Using histograms to check SLO thresholds

If an SLI requires 99% of requests to complete within 300 ms, you can calculate the ratio of requests falling in the bucket at or below 0.3 seconds:

~~~promql
sum by (service, cluster) (
  rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (service, cluster) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

The result is the ratio of requests with duration <= 0.3 seconds, provided the histogram has a `le="0.3"` bucket and the same event definition. If the target is at least 99% of requests under 300 ms, the degradation condition can be this ratio being less than 0.99. This is a direct way to evaluate a latency threshold; it often aligns with an SLO more clearly than a standalone p95.

The ratio of requests exceeding 300 ms can be calculated as 1 minus the ratio in the bucket, as long as the numerator and denominator share the same scope and complete data.

### Native histograms

Prometheus also supports native histograms in compatible versions and configurations. A native histogram stores the distribution structure within a single sample instead of exposing multiple classic bucket series. When native histograms are supported, PromQL can use `histogram_quantile()` on the rate of the histogram metric:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, cluster) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Syntax and support depend on Prometheus version, sample type, and ingestion configuration. Do not use native histogram syntax on classic metrics that only expose `_bucket`, `_sum`, and `_count` series. Verify the actual histogram type before putting rules into production.

## 5. Choosing operations by operational question

| Question | Common metric type | Starting operation |
|---|---|---|
| How many error requests per second? | Counter | `rate()` then `sum` by labels to keep. |
| How many jobs failed in 1 hour? | Counter | `increase()` then `sum`. |
| How many jobs are waiting right now? | Gauge | Direct query or `max`/`avg` by scope. |
| Is the queue continuously high? | Gauge | `min_over_time()` over the confirmation window. |
| Is memory increasing rapidly? | Gauge | `deriv()` or `predict_linear()` with a suitable window. |
| What is the current p95 latency? | Histogram | `rate()` on buckets then `histogram_quantile()`. |
| How many requests completed under 300 ms? | Histogram | Rate of `le="0.3"` bucket divided by rate of count. |
| What is the average latency? | Histogram | `rate(_sum)` divided by `rate(_count)`. |

Write out the question before writing PromQL. The same metric can support multiple queries, but each query must serve a specific decision.

## 6. Preserving the right labels during aggregation

Aggregation reduces the number of series, but it can strip away information needed for routing, impact scope analysis, or inhibition.

For example:

~~~promql
sum by (service, cluster, region) (
  rate(http_requests_total[5m])
)
~~~

Keep `service`, `cluster`, and `region` labels so alerts can be routed and grouped by the appropriate scope. If you drop all labels:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

only a single global value remains. An outage in a small region can be masked by normal traffic in other regions.

Do not mechanically keep every label. High-cardinality labels such as `user_id`, `request_id`, or full URLs can create massive numbers of alert instances and increase storage costs. Keep operationally meaningful dimensions and put trace details into logs or traces.

With classic histograms, the `le` label must be preserved in the aggregation step before `histogram_quantile()`. After calculating the quantile, you can keep `service`, `cluster`, and `region` as needed.

## 7. Alert rule examples by metric type

### Counter: high error rate

~~~yaml
groups:
  - name: checkout-counter-alerts
    rules:
      - alert: CheckoutHigh5xxRate
        expr: |
          (
            sum by (service, cluster) (
              rate(http_requests_total{service="checkout", status=~"5.."}[5m])
            )
            /
            sum by (service, cluster) (
              rate(http_requests_total{service="checkout"}[5m])
            )
          ) > 0.02
        for: 5m
        labels:
          team: checkout
          severity: page
        annotations:
          summary: "Checkout 5xx error rate exceeds 2%"
          description: "Check error ratio, traffic, dependencies, and cluster scope."
~~~

This is an illustrative rule. You need to verify that the metric has the assumed `service` and `status` labels, add a low-traffic/no-data policy, and ensure owner labels are standardized.

### Gauge: sustained queue backlog

~~~yaml
groups:
  - name: checkout-gauge-alerts
    rules:
      - alert: CheckoutQueueBacklogHigh
        expr: min_over_time(checkout_queue_depth[10m]) > 1000
        for: 2m
        labels:
          team: checkout
          severity: ticket
        annotations:
          summary: "Checkout queue has a sustained high backlog"
          description: "Queue depth exceeded 1000 across the entire 10-minute window."
~~~

This rule is only appropriate if the queue depth metric is a continuously updated gauge and the threshold of 1000 is meaningful relative to throughput, queue age, and business deadlines. If queue depth spikes rapidly without yet lasting 10 minutes, this rule may be slow to detect it; consider a rule based on growth rate or message age.

### Histogram: high p95 latency

~~~yaml
groups:
  - name: checkout-histogram-alerts
    rules:
      - alert: CheckoutP95LatencyHigh
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, cluster, le) (
              rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
            )
          ) > 0.5
        for: 10m
        labels:
          team: checkout
          severity: page
        annotations:
          summary: "Checkout p95 latency exceeds 500 ms"
          description: "Check latency distribution, traffic volume, and dependencies by cluster."
~~~

This rule assumes a classic histogram with `le` buckets and a duration metric in seconds. If you need to alert on an SLO such as "99% under 300 ms", the ratio of the bucket below the threshold may be more appropriate than p95 because it directly measures the defined proportion of good events.

## 8. Common PromQL mistakes

- **Using a raw counter as a threshold:** cumulative totals grow with process uptime and do not reflect event rates.
- **Rate after aggregation:** can mask individual instance counter resets. Apply rate to each series before summing.
- **Using rate on gauges:** the result does not answer questions about the current value.
- **Adding histogram buckets together:** classic buckets are cumulative, so adding them double-counts observations.
- **Dropping the `le` label too early:** `histogram_quantile()` loses the bucket data needed to compute the quantile.
- **Averaging quantiles:** per-instance p95 values cannot be summed or averaged to produce an aggregate p95.
- **Forgetting units:** comparing a metric in seconds against a millisecond threshold introduces a 1,000x discrepancy.
- **Zero denominator or disappearing series:** division may yield no result; a separate no-data policy is required.
- **Keeping high-cardinality labels:** creates unnecessary series and alert instances.
- **Inappropriate windows:** overly short ranges have too few samples; overly long ranges delay detection.

## 9. Workflow for validating queries before alerting

1. **Verify the metric:** check TYPE, HELP, labels, units, and how instrumentation updates it.
2. **Run the query in parts:** inspect the numerator, denominator, rate, or buckets separately before combining them.
3. **Check labels:** confirm that aggregation preserves the required `service`, `cluster`, `region`, and `team` labels.
4. **Check normal data:** observe values during off-peak hours, peak hours, and known cycles.
5. **Check failure scenarios:** use historical data or staging to verify that the query crosses the threshold when an issue occurs.
6. **Check resets and missing samples:** test counter resets, disappearing targets, zero denominators, and delayed telemetry.
7. **Check detection delay:** determine how long the window, `for` duration, and scrape interval take before the alert fires.
8. **Check recovery state:** confirm the rule resolves when the condition clears and does not flap around the threshold.
9. **Check notifications:** confirm labels and annotations reach the right receiver with a summary and runbook.
10. **Post-operation review:** adjust thresholds and windows based on false positives, missed detections, and actual actions taken.

Prometheus provides the PromQL expression browser to explore series and step-by-step results. In CI, `promtool check rules` validates rule structure; `promtool test rules` allows testing expressions and alert states against sample data. Syntax checks do not replace verifying that a metric has the right semantics and sufficient data.

## 10. Checklist before deploying alert queries to production

- [ ] Metric type and business definition have been verified.
- [ ] Counters are converted via `rate` or `increase` before aggregation.
- [ ] Gauges use direct values or appropriate time-window functions.
- [ ] Histograms are handled using buckets, sum/count, or native histograms according to their actual type.
- [ ] Cumulative buckets are not summed, and quantiles are not averaged across instances.
- [ ] Metric units and thresholds are consistent.
- [ ] Query window has enough samples and fits the response time requirement.
- [ ] Aggregation preserves labels needed for routing and impact scope.
- [ ] Unnecessary high-cardinality labels are not retained.
- [ ] Explicit handling exists for no data, zero denominators, and targets disappearing from discovery.
- [ ] Counter resets, low traffic, and missing data have been tested.
- [ ] Rule has appropriate severity, owner, summary, and runbook.
- [ ] Firing, resolved states, and notification paths have been tested.

## Conclusion

Counters answer questions about event counts and rates; gauges show the current value or trend of a state; histograms describe the distribution of observations. Use `rate()` or `increase()` for counters, comparisons and `over_time()` functions for gauges, and aggregate histogram buckets properly before calculating quantiles or threshold compliance ratios. When you preserve the right semantics, units, labels, and evaluation windows, PromQL queries accurately reflect the signal that alerts are meant to protect.

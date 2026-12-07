# Reading Counters with rate and average latency from Timer data

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, Micrometer records events and durations through meters such as `Counter` and `Timer`. When exported to Prometheus, these meters become labeled time series. PromQL converts cumulative values into rates over a time range, and calculates average latency from a Timer's total duration and recording count.

The key is understanding that the data is stored as cumulative counters. `rate()` calculates the per-second rate of increase and automatically handles counter resets; a Timer provides `_count` and `_sum`, from which we calculate the average duration of completed measurements. Queries must keep the right labels and aggregation order so results are not skewed when a service runs multiple instances.

## 1. Counter and Timer exported as time series

A `Counter` in Micrometer counts monotonically increasing events. For example, an application counts created orders:

```java
Counter ordersCreated = Counter.builder("orders.created")
    .description("Number of orders created")
    .tag("channel", "web")
    .register(registry);

ordersCreated.increment();
```

With the Prometheus registry, a counter is typically normalized to a name with the `_total` suffix, such as `orders_created_total`, with label `channel="web"`. Exact names can vary by naming rules and registry version; inspect the application's exposition endpoint before writing queries.

A `Timer` records the duration and count of completed operations:

```java
Timer createOrder = Timer.builder("orders.create.duration")
    .description("Time spent creating an order")
    .tag("result", "success")
    .register(registry);

createOrder.record(() -> orderService.create(command));
```

With the Prometheus registry, a timer typically exports at least two important measurement series:

- `<timer_name>_seconds_count`: number of completed recordings.
- `<timer_name>_seconds_sum`: total duration of recordings, in seconds.

If histograms are enabled, the registry also exports `_bucket` buckets; depending on configuration, `_max` or other statistics may also be present. For the example above, the normalized names may be `orders_create_duration_seconds_count` and `orders_create_duration_seconds_sum`.

A Timer only updates count and sum when a measurement finishes. An operation still in progress is not yet counted in `_count` or `_sum` until `record(...)` or the sample is stopped.

## 2. Why is rate() needed?

A Counter stores a cumulative total since the meter started. For instance, a time series might increase from 100 to 160 and then to 250. Looking only at 250 does not tell you how many events per second the system is currently processing.

Prometheus `rate()` computes the per-second average rate of increase in a range vector:

```promql
rate(orders_created_total[5m])
```

This query returns the counter's rate of increase over a 5-minute window, in events per second. Prometheus estimates the slope from samples inside the window and adjusts for counter resets. Because the calculation is extrapolated to the window boundaries, the result can be a decimal number even when events are counted as integers.

`rate()` fits dashboards and alerts needing a relatively smooth rate. Longer windows yield smoother lines but react slower; shorter windows react faster but are sensitive to fluctuations and sparse scrapes.

## 3. Choosing the rate window based on scrape interval

The range vector in `rate(metric[5m])` specifies the time range Prometheus uses to compute the rate. The window must contain enough scrape samples for the calculation to be stable. A common rule of thumb is to pick at least roughly four times the scrape interval.

Examples:

| Scrape interval | Common starting rate window |
| --- | --- |
| 10 seconds | 1 minute |
| 15 seconds | 1 minute or 5 minutes |
| 30 seconds | 2 minutes or 5 minutes |
| 60 seconds | 5 minutes |

This is a starting point, not a rigid formula. Consider desired latency, traffic volume, and how the dashboard is displayed. If the window is too short, there may not be two valid samples after a restart or scrape gap; if too long, brief incidents can be smoothed away.

## 4. Calculating throughput from a Counter

**Orders created per second:**

```promql
rate(orders_created_total[5m])
```

If there are multiple instances, Prometheus stores one time series per instance. To get service-wide throughput, calculate rate for each series first and then sum:

```promql
sum(rate(orders_created_total[5m]))
```

To view by channel:

```promql
sum by (channel) (
  rate(orders_created_total[5m])
)
```

The result is still in events per second. To display estimated orders per minute, multiply the result by 60:

```promql
sum by (channel) (
  rate(orders_created_total[5m])
) * 60
```

Keep only meaningful, low-cardinality labels. If `channel` has a finite set of values such as `web`, `mobile`, and `partner`, grouping by channel is useful for dashboards.

## 5. Using increase() to calculate event count in a window

`increase()` returns the estimated counter increase over the entire specified interval:

```promql
increase(orders_created_total[1h])
```

This query gives the estimated number of orders created in the last hour. The result can be a decimal because Prometheus extrapolates at range boundaries; do not assume it is always an integer.

When aggregating across multiple instances:

```promql
sum by (channel) (
  increase(orders_created_total[1h])
)
```

`increase()` is useful for summarizing event volume over a window, whereas `rate()` is usually more suitable for plotting continuous throughput or building alerts. Under the hood, `increase()` is essentially `rate()` multiplied by the window length in seconds, using the same reset handling and extrapolation.

## 6. Counter resets on application restart

Micrometer Counters typically live in process memory. When the JVM or container restarts, the counter starts over from the beginning. For instance, a time series might grow from 500 to 530, drop to 0 when the instance restarts, and then rise to 12.

This is a counter reset, not necessarily corrupted data. Prometheus `rate()` and `increase()` detect counter decreases and adjust the calculation to estimate the increase in the window. This works properly when each instance has an identifying label, such as `instance`, `pod`, or `instance_id`.

When aggregating across multiple instances, you must calculate rate for each time series first before summing:

```promql
sum by (service) (
  rate(orders_created_total[5m])
)
```

Do not sum raw counters across instances first and then compute rate. If one instance resets, the summed total can mask the reset or create an uninterpretable drop. `rate()` needs to see each individual series to handle resets properly.

## 7. Timer provides count and sum

A Timer accumulates the two quantities required to compute average latency:

- `count`: number of recorded operations.
- `sum`: total duration of all recordings.

For example, three requests complete in 0.1 seconds, 0.2 seconds, and 0.3 seconds respectively. Then count is 3, sum is 0.6 seconds, and the mean is 0.2 seconds per request.

In Prometheus, metric names typically have `_seconds_count` and `_seconds_sum` suffixes. These are cumulative values; to compute the average over a 5-minute window, calculate the rate of increase of each quantity and divide:

```promql
sum(rate(http_server_requests_seconds_sum[5m]))
/
sum(rate(http_server_requests_seconds_count[5m]))
```

The numerator has units of seconds per second, i.e., seconds of duration recorded per real second. The denominator has units of requests per second. Dividing them produces seconds per request, which is the average latency of requests completed in the window.

Do not use `_sum / _count` directly if your goal is the average over 5 minutes. Dividing raw counters yields the average since the meter started, not just over the 5-minute window.

## 8. Average latency by route or method

Spring Boot typically records HTTP server requests automatically with the `http.server.requests` meter when Actuator and web instrumentation are configured. The Prometheus registry normalizes names to forms such as `http_server_requests_seconds_count` and `http_server_requests_seconds_sum`.

To calculate average by route:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_sum[5m])
)
/
sum by (uri) (
  rate(http_server_requests_seconds_count[5m])
)
```

To view by method and route:

```promql
sum by (method, uri) (
  rate(http_server_requests_seconds_sum[5m])
)
/
sum by (method, uri) (
  rate(http_server_requests_seconds_count[5m])
)
```

Both sides must be aggregated by the exact same label set so Prometheus pairs the matching series when dividing. You can add `status` or `outcome` if the dashboard needs to distinguish HTTP results. Default tag names can vary by Spring Boot or instrumentation version; verify actual labels before using them.

For the `uri` tag, use route templates such as `/api/orders/{id}`. Do not put paths containing real IDs into labels, because each ID can create a separate time series and rapidly inflate cardinality.

## 9. Why rate must come before sum

When a service runs multiple replicas, each instance has its own counter. Prometheus needs to detect resets on each counter before values are summed into a total.

**Correct way:**

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count[5m])
)
```

`rate()` processes each time series by its full label set, including instance. Then `sum by(uri)` adds rates across instances while keeping the route dimension.

**Error-prone way:**

```promql
rate(
  (sum by (uri) (http_server_requests_seconds_count))[5m:]
)
```

The second expression computes a sum before taking the rate. If one instance resets while other instances keep increasing, the aggregation step can hide the restarted instance's reset. The rule of thumb is to apply `rate()` or `increase()` to individual counter series before aggregating.

## 10. Weighted average differs from the average of instance averages

You should not compute service-wide average latency by taking the arithmetic mean of each instance's average latency. Each instance may handle a very different number of requests.

Example:

| Instance | Request count | Average latency |
| --- | ---: | ---: |
| A | 100 | 100 ms |
| B | 900 | 300 ms |

The arithmetic average of the two instances is 200 ms, whereas the average of all 1,000 requests is:

\[
\frac{100\times100 + 900\times300}{100+900}=280\text{ ms}
\]

The query `sum(rate(_sum)) / sum(rate(_count))` naturally computes the request-weighted average, because both numerator and denominator are summed from the underlying observations. Avoid `avg()` over per-instance averages if you want the service-wide average latency.

## 11. Filtering errors and calculating error rate from Timer count

An HTTP Timer can carry `status` or `outcome` tags. To calculate the 5xx response rate, divide the count rate of the error group by the count rate of all requests:

```promql
sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))
/
sum(rate(http_server_requests_seconds_count[5m]))
```

The result is a ratio between 0 and 1 when traffic exists. Multiply by 100 to display as a percentage. If breaking down by route, add `uri` to both sides and keep the same label set.

If the application does not have a `status` tag, use the actual tag such as `outcome` or add suitable instrumentation. Do not guess label names from another dashboard.

## 12. Averages do not replace p95 or p99

The mean shows total time divided by completion count. It can hide a small group of very slow requests. For example, 99 requests taking 50 ms and one request taking 5 seconds can produce a relatively low mean, while the user experiencing the slow request has a terrible experience.

If you need p95 or p99, enable histograms on the Timer and query buckets. With Prometheus classic histograms:

```promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

`histogram_quantile()` estimates percentiles from aggregated buckets. With only `_sum` and `_count`, you can compute the mean, but you cannot reconstruct p95/p99. Histograms increase the number of time series, so choose buckets and tags with appropriate cardinality.

## 13. No requests in the window means no average latency

If no requests completed in 5 minutes, the rate of `_count` is 0 or no series appear in the window. In that case, there are no samples to calculate a meaningful average. Division may return `NaN`, infinity, or an empty result depending on the data and expression.

Dashboards should show a "No data" state or hide the average value when the denominator is 0. Do not replace the result with 0 ms, because 0 ms means requests arrived and completed instantaneously, which is completely different from having no requests.

When a service has low traffic, increasing the window from 1 minute to 5 or 10 minutes can make queries more stable. However, a longer window also slows down response to changes.

## 14. Verifying data before writing PromQL

With Spring Boot, you can add Actuator and the Prometheus registry:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Expose the Prometheus endpoint in `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
```

Once the application runs, inspect `/actuator/prometheus` to confirm:

- What actual names and suffixes Counters have.
- Whether Timers have `_seconds_count` and `_seconds_sum`.
- Whether labels match `uri`, `method`, `status`, `outcome` as expected by queries.
- Whether histogram `_bucket` series appear if percentiles are needed.
- Whether instances have distinguishing labels so Prometheus recognizes each counter series.

Then generate some test requests, wait for at least a few scrapes, and observe the counters increasing. For Timers, compare count and sum before and after requests complete. Do not expect an in-flight request to already be added to count.

## 15. Common errors

| Symptom | Causes to check |
| --- | --- |
| `rate()` returns empty | Range window lacks enough scrape samples or metric name/label is wrong |
| Sudden spike in rate after restart | Counter reset, instance label changed, or query aggregated before rate |
| Service-wide throughput lower than sum of instances | A filter or grouping label dropped series; check selector and `sum by` |
| Average latency has wrong unit | Divided metrics with mismatched units or timer metric lacks expected `_seconds` suffix |
| Average changes even though per-instance latency is stable | Traffic shifted across instances; use ratio of total sum over total count |
| Average equals 0 when there are no requests | Dashboard replaced no-data with 0; with no observations there is no average latency |
| p95 is missing | Histogram not enabled or query lacks `_bucket` and `le` label |
| Service-wide p95 is wrong | Averaging client-side quantiles instead of aggregating histogram buckets |
| Timer count is lower than active requests | Timer only records when operations finish |

When a query produces wrong results, confirm metric names and labels from exposition first, check resets and scrape sample counts next, and verify the `rate` before `sum` order. For latency, inspect `_sum`, `_count`, and units individually before evaluating the average expression.

## 16. Guiding principles

Use `rate()` to turn cumulative counters into per-second rates and `increase()` to estimate event volume over a window. When there are multiple instances, apply these functions to each time series first before aggregating. Prometheus handles counter resets better when labels identifying each instance are still visible.

For a Timer, compute average latency in a window as the rate of increase of `_sum` divided by the rate of increase of `_count`. Keep the same label set on both sides, interpret the result in seconds per request, and handle the zero-request case separately. The average describes general trends; to observe distribution tails, enable histograms and query p95/p99 from buckets.

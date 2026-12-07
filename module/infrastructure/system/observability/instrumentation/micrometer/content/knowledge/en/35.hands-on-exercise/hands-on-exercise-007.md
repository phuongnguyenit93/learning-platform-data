# Write Queries to Inspect Traffic, Errors, and Latency from Micrometer Data

## Practice Objectives

In this hands-on exercise, you will use metrics produced by Spring Boot and Micrometer to answer three operational questions:

1. How many requests per second is the application receiving?
2. What percentage of requests return errors?
3. What are the average latency and 95th percentile latency of requests?

You will enable the Prometheus endpoint, verify scraped data, configure histograms for the HTTP Timer, and write PromQL for traffic, error rate, latency, and SLOs. At the end of the exercise, you will test the queries against a stream of successful and failing requests.

After completing this exercise, you will be able to:

- Read Micrometer metric names after conversion by the Prometheus exporter.
- Use `rate()` and `increase()` to analyze traffic over a time window.
- Compute error ratios from status codes or outcomes.
- Compute average latency from Timer count and sum.
- Compute p95 using `histogram_quantile()` when histograms are enabled.
- Measure the percentage of requests completing within an SLO threshold.
- Recognize when data or histogram configuration is insufficient to answer a question.

## Context and Data Used

Suppose you have a Spring Boot application serving an orders API. The application uses Spring MVC or WebFlux and Micrometer via Spring Boot Actuator. Spring Boot automatically instruments HTTP server requests and records a Timer with the logical name `http.server.requests`.

When using the Prometheus registry, the Timer metric is typically exported as the following series:

| Series | Meaning |
|---|---|
| http_server_requests_seconds_count | Number of recorded requests |
| http_server_requests_seconds_sum | Total processing duration, in seconds |
| http_server_requests_seconds_max | Maximum value within the tracked max window; not a cumulative counter and may drop to 0 after the window expires |
| http_server_requests_seconds_bucket | Histogram buckets, if histograms are enabled |

Actual names may vary depending on naming conventions and exporter versions. Always open `/actuator/prometheus` to verify the exact names and labels your application exports.

Common HTTP tags include `method`, `uri`, `status`, `outcome`, and `exception`. Spring Boot's `uri` tag is usually a route template such as `/api/orders/{id}`; inspect your application's actual output before writing queries.

## Prepare the Application

### Add Dependencies

With Maven, add Actuator and the Prometheus registry. Let Spring Boot dependency management handle the versions:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
~~~

If the project already includes Actuator or the Prometheus registry, you do not need to add the dependencies again. Start the application and verify the dependency tree uses the right registry.

### Configure Endpoint and Histograms

Add to `application.properties`:

~~~properties
management.endpoints.web.exposure.include=health,prometheus
management.metrics.distribution.percentiles-histogram.http.server.requests=true
management.metrics.distribution.slo.http.server.requests=100ms,250ms,500ms,1s
~~~

The two distribution properties enable histograms and add SLO boundaries for the HTTP Timer. Histograms are a prerequisite for Prometheus to have `_bucket` series for percentile and threshold-compliance queries.

The Prometheus endpoint contains all metrics exported by the registry. Only expose the endpoint over an internal network or behind appropriate security mechanisms; do not expose unnecessary Actuator endpoints publicly on the Internet.

### Verify Scraped Data

Start the application and open:

~~~text
http://localhost:8080/actuator/prometheus
~~~

Look for lines starting with `http_server_requests_seconds`. You should see at least count and sum after making requests. When histograms are enabled, the output must include bucket lines with the `le` label.

Illustrative example:

~~~text
# TYPE http_server_requests_seconds histogram
http_server_requests_seconds_bucket{method="GET",uri="/api/orders",status="200",outcome="SUCCESS",le="0.1"} 37
http_server_requests_seconds_bucket{method="GET",uri="/api/orders",status="200",outcome="SUCCESS",le="0.25"} 82
http_server_requests_seconds_bucket{method="GET",uri="/api/orders",status="200",outcome="SUCCESS",le="0.5"} 96
http_server_requests_seconds_bucket{method="GET",uri="/api/orders",status="200",outcome="SUCCESS",le="1.0"} 100
http_server_requests_seconds_bucket{method="GET",uri="/api/orders",status="200",outcome="SUCCESS",le="+Inf"} 100
http_server_requests_seconds_count{method="GET",uri="/api/orders",status="200",outcome="SUCCESS"} 100
http_server_requests_seconds_sum{method="GET",uri="/api/orders",status="200",outcome="SUCCESS"} 18.4
~~~

This is illustrative data for reading the structure. Buckets are cumulative counters: bucket `le="0.5"` includes all requests with duration less than or equal to 0.5 seconds. The `+Inf` bucket must equal count.

## Connect Prometheus

Add a scrape job to `prometheus.yml`:

~~~yaml
scrape_configs:
  - job_name: orders-api
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    static_configs:
      - targets:
          - localhost:8080
~~~

Start or reload Prometheus according to your deployment method. In the Prometheus UI, open Status → Targets and confirm the `orders-api` target has state `UP`.

If Prometheus runs inside a container, `localhost` inside the container refers to the container itself. Use a hostname or network address reachable from the container to the application.

## Generate Traffic to Produce Data

Send requests to existing success and error endpoints in the application. For example:

- `GET /api/orders` returns 2xx.
- `GET /api/orders/fail` intentionally returns 5xx in the lab environment.
- `GET /api/orders/slow` performs a controlled slow operation, if your application has this endpoint.

Do not create error or slow endpoints in a production environment just to run this exercise. If your API uses different routes, substitute the URLs in the steps below with your real routes.

On Windows PowerShell, you can generate a sample burst of requests:

~~~powershell
$base = "http://localhost:8080"

1..100 | ForEach-Object {
    try {
        Invoke-WebRequest -Uri "$base/api/orders" -UseBasicParsing -TimeoutSec 5 | Out-Null
    } catch {
    }
}

1..10 | ForEach-Object {
    try {
        Invoke-WebRequest -Uri "$base/api/orders/fail" -UseBasicParsing -TimeoutSec 5 | Out-Null
    } catch {
    }
}
~~~

The commands above assume both routes exist and the fail route actually returns 5xx; check status codes before running error queries. The `catch` block only ignores client-side HTTP errors so the loop continues; the server must still receive and process the requests. After generating load, wait at least two scrape intervals before evaluating `rate` queries.

## Understand Timer Data Before Writing Queries

Prometheus stores counters cumulatively. Therefore, `_count` increases over time, while `rate()` calculates the per-second rate of increase within a window:

- `count`: total observations since process start or the most recent reset.
- `rate(count[5m])`: average observations per second over the last 5 minutes.
- `increase(count[5m])`: estimated observations over the last 5 minutes.
- `sum`: total duration of all observations, in seconds.
- `rate(sum[5m])`: average processing seconds added per second over the window.
- `bucket`: number of observations with duration less than or equal to the `le` boundary.

Always apply `rate()` before `sum()` across multiple instances. This allows Prometheus to handle counter resets per instance before summing totals.

## Query 1: Inspect Traffic

### Requests per Second Across the Application

~~~promql
sum(
  rate(http_server_requests_seconds_count[5m])
)
~~~

The result is the average requests per second (RPS) over the last 5 minutes. Use this query to observe total service load.

### Requests per Second by Route and HTTP Method

~~~promql
sum by (method, uri) (
  rate(http_server_requests_seconds_count[5m])
)
~~~

This query shows which routes receive the most load. If there are multiple instances, `sum()` aggregates across instances while keeping `method` and `uri`.

### Request Count in the Last 5 Minutes

~~~promql
sum by (uri) (
  increase(http_server_requests_seconds_count[5m])
)
~~~

`increase()` returns the estimated number of requests within the 5-minute window. It fits questions asking how many requests occurred over a period, whereas `rate()` fits rate charts.

### Top 5 Highest-Traffic Routes

~~~promql
topk(
  5,
  sum by (uri) (
    rate(http_server_requests_seconds_count[5m])
  )
)
~~~

If `uri` has values like `UNKNOWN` or `NOT_FOUND`, inspect requests not mapped to a route template. Do not replace `uri` with raw URLs or request IDs to make queries more detailed; doing so causes high cardinality.

## Query 2: Inspect Errors

### 5xx Request Rate

~~~promql
sum by (uri) (
  rate(http_server_requests_seconds_count{status=~"5.."}[5m])
)
~~~

`status=~"5.."` selects HTTP statuses in the 5xx group. The query returns server errors per second by route.

### 5xx Error Percentage by Route

~~~promql
100 *
sum by (uri) (
  rate(http_server_requests_seconds_count{status=~"5.."}[5m])
)
/
sum by (uri) (
  rate(http_server_requests_seconds_count[5m])
)
~~~

The result is the percentage of 5xx requests out of total requests per route. If there are no requests in the window, division can produce `NaN` when both numerator and denominator are 0; if there are no matching series, the result is `No data`. Handle zero-traffic states separately rather than interpreting them as a 0% error rate.

### Distinguish 4xx and 5xx

~~~promql
sum by (status) (
  rate(http_server_requests_seconds_count{status=~"4.."}[5m])
)
~~~

~~~promql
sum by (status) (
  rate(http_server_requests_seconds_count{status=~"5.."}[5m])
)
~~~

4xx typically represents invalid, unauthorized, or not-found requests; 5xx typically represents server or dependency failures. However, classify using your system's API semantics, as some applications use specific status codes for business cases.

### Service-Wide Error Rate

~~~promql
100 *
sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))
/
sum(rate(http_server_requests_seconds_count[5m]))
~~~

This query fits a service-wide stat panel. If you need to separate failures by dependency, timeout, or validation, instrument a business-layer error category with a bounded value set; HTTP status codes do not always reveal root causes.

## Query 3: Inspect Latency

### Average Latency

~~~promql
sum by (uri) (
  rate(http_server_requests_seconds_sum[5m])
)
/
sum by (uri) (
  rate(http_server_requests_seconds_count[5m])
)
~~~

The numerator is total processing seconds recorded per second; the denominator is requests per second. The ratio is average processing time in seconds. Multiply by 1000 to display milliseconds.

Averages can hide a group of very slow requests. For example, most requests taking 20 ms while a few take several seconds can still cause poor user experience that the mean does not clearly show.

### 95th Percentile

~~~promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

This is p95 by route: 95% of requests in the estimated distribution have duration not exceeding the returned value. The result unit is seconds.

If you need to view by method and route:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, method, uri) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
~~~

`histogram_quantile()` requires histogram buckets and the `le` label. If `_bucket` series are missing, check that `percentiles-histogram` or SLO boundaries were enabled before the meter was created and that Prometheus has scraped fresh data.

### Do Not Confuse Client-Side Percentiles with Histograms

Micrometer can compute percentiles on each instance, but client-computed percentiles cannot be accurately aggregated across multiple instances using PromQL. To compute service-wide p95, enable percentile histograms and query buckets. Histograms are aggregatable distribution data; per-instance percentiles are not.

### Check 500 ms SLO Compliance Rate

Because we configured a 500 ms SLO boundary, Prometheus has an `le="0.5"` bucket. Query:

~~~promql
100 *
sum by (uri) (
  rate(http_server_requests_seconds_bucket{le="0.5"}[5m])
)
/
sum by (uri) (
  rate(http_server_requests_seconds_count[5m])
)
~~~

The result is the percentage of requests completing in at most 500 ms. If the SLO target is 95%, the panel must stay at least 95 over the agreed evaluation window.

The `le="0.5"` boundary is in seconds because Timer metrics are exported in seconds. If you change SLO boundaries, inspect the `le` labels in the scrape output to use the exact values.

## Build a Minimal Dashboard

Create five panels in Grafana or the Prometheus UI:

| Panel | Query | How to read |
|---|---|---|
| Request rate | Total rate of `_count` | Service-wide RPS |
| 5xx rate | Rate of `_count` with 5xx status | Server errors per second |
| 5xx percentage | Ratio of 5xx over total requests | Error percentage |
| p95 latency | `histogram_quantile` on `_bucket` | Latency of slow requests |
| SLO 500 ms | Bucket `le=0.5` divided by count | Percentage of requests within threshold |

Pick the same 5-minute window for the initial panels to make comparison easy. For low-traffic systems, longer windows such as 10 or 15 minutes may be steadier; for fast alerting, weigh both scrape delay and rate window sensitivity.

## Interpret an Example Result

Suppose over a 5-minute window, route `/api/orders` records:

| Result | Count |
|---|---:|
| Total requests | 252 |
| HTTP 2xx | 240 |
| HTTP 5xx | 12 |
| Requests completing within 500 ms | 235 |
| p95 latency | 420 ms |

5xx error percentage:

\[
\frac{12}{252}\times 100 \approx 4.76\%
\]

500 ms threshold compliance percentage:

\[
\frac{235}{252}\times 100 \approx 93.25\%
\]

If the SLO requires 95% of requests under 500 ms, this route fails to meet the SLO even though p95 (420 ms) is less than 500 ms. The two metrics answer two different questions: p95 is a quantile, whereas the SLO ratio is the proportion of observations falling within the chosen boundary.

The numbers above only illustrate interpretation; actual query results are calculated from the application's Prometheus data.

## Hands-On Exercises

Perform the steps in order and save your queries into a dashboard file or lab notes:

1. Generate successful traffic and confirm `http_server_requests_seconds_count` increases.
2. Generate a burst of 5xx requests in the lab environment.
3. Write queries for service-wide RPS and RPS by `uri`.
4. Write an `increase()` query to count requests over 5 minutes.
5. Write queries for 5xx ratio by `uri` and service-wide.
6. Write a separate 4xx query to distinguish client errors from server errors.
7. Enable histograms and SLO boundaries of 100 ms, 250 ms, 500 ms, and 1 second.
8. Write queries for mean latency and p95 latency by `uri`.
9. Write a query for the percentage of requests completing within 500 ms.
10. Create a dashboard containing traffic, error percentage, p95, and SLO compliance.

### Check Questions

- Why should `rate()` be applied to each series before `sum()`?
- Why can `_count` keep increasing while `rate(_count[5m])` decreases?
- Why cannot p95 be computed by averaging the p95 values of individual instances?
- Under what conditions does `histogram_quantile()` return no result?
- If an error ratio displays `No data`, does that mean there are no errors?
- Why is a route template safer than a raw URL when used as a tag?

## Completion Criteria

| Criterion | Expected result |
|---|---|
| Prometheus target | `UP` |
| Scrape endpoint | Contains `http_server_requests_seconds_count` and `_sum` |
| Histogram | Contains `_bucket` series and `le` label |
| Traffic query | Has service-wide RPS and RPS by route |
| Error query | Distinguishes 4xx, 5xx and calculates error percentage |
| Latency query | Calculates mean and p95 by route |
| SLO query | Calculates percentage of requests under 500 ms |
| Cardinality | Uses route template, not IDs or raw URLs |

## Troubleshooting When Queries Return No Data

### Missing `http_server_requests_seconds_count`

- Confirm Actuator and the Prometheus registry are in the dependency tree.
- Check that `/actuator/prometheus` is exposed.
- Send requests to the application before searching for the metric.
- Check that the Prometheus target is `UP` and scraping the right port/path.
- Verify the application is using the right `MeterRegistry`.

### Count Exists Without Buckets

- Enable `management.metrics.distribution.percentiles-histogram.http.server.requests`.
- Configure SLO boundaries for the exact metric name.
- Restart the application if configuration was changed at startup.
- Generate new requests and wait for Prometheus to scrape.
- Inspect `/actuator/prometheus` output directly for `_bucket`.

### p95 Is 0 or Unreasonable

- Confirm the query uses `_bucket` and keeps the `le` label inside `sum`.
- Use `rate()` with a window sufficiently longer than the scrape interval.
- Do not drop the `le` label before `histogram_quantile()`.
- Do not combine metrics with different units or semantics.
- Check that the histogram has enough requests in the window.

### Error Percentage Does Not Match Logs

- Check the `status` label and 5xx filter.
- Distinguish HTTP 4xx, HTTP 5xx, and exceptions handled into 2xx responses.
- Check retries: one business operation may generate multiple HTTP requests.
- Ensure numerator and denominator use the same window and route grouping.
- Check that metrics are not filtered or re-tagged by a `MeterFilter`.

### Missing Expected `uri` Label

- Check the route template provided by Spring MVC/WebFlux.
- Requests not mapped to a handler may be grouped under a special value.
- Do not add raw paths or IDs to tags as a replacement.
- If a business operation is needed, create a separate metric with an `operation` tag having a bounded set of values.

## Production Query Notes

- Use a rate window several times larger than the scrape interval to avoid overly noisy charts.
- Use identical labels between numerator and denominator in ratios.
- Avoid `sum` before `rate` when aggregating counters across multiple instances.
- Do not use client-side p95 to represent service-wide percentiles.
- Enable histograms selectively because each bucket and tag combination creates additional time series.
- Keep tag keys stable and values low-cardinality.
- Use route templates instead of dynamic URLs.
- Alert based on SLOs and sufficient traffic; do not alert on a single slow request.
- Protect the Prometheus scrape endpoint and restrict dashboard access.

## Conclusion

From Micrometer Timers, Prometheus provides counts, sums, and histogram buckets to analyze traffic, errors, and latency. Use `rate()` for rates, `increase()` to estimate request counts over a window, 5xx ratio to track errors, `sum/count` for mean, and `histogram_quantile()` for p95. With SLO buckets, you can also measure the proportion of requests falling under a specific duration threshold. The essential condition is verifying metric names, labels, and histograms directly from scrape output before trusting dashboards.

## References

- [Spring Boot - Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): HTTP server request metrics and distribution configuration.
- [Spring Boot - Prometheus Endpoint](https://docs.spring.io/spring-boot/reference/actuator/metrics.html#actuator.metrics.export.prometheus): exposing the Prometheus scrape endpoint.
- [Micrometer - Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): Timer count, total time, max, and histograms.
- [Micrometer - Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): percentile histograms, SLO boundaries, and aggregatable quantiles.
- [Prometheus - Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `increase()`, `histogram_quantile()`, and `topk()`.
- [Prometheus - Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): how to read histograms and aggregate quantiles across multiple instances.

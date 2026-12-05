# Computing request rates and error ratios from counters with rate()

A counter rising from `10,000` to `11,200` only tells you that more events were recorded between two timestamps. To evaluate how many requests per second the application is serving or what percentage of requests failed over the last five minutes, you must compute the rate of increase over a time window.

In Spring Boot Actuator, the HTTP timer typically exports the `http_server_requests_seconds_count` component through the Prometheus registry. Although part of a timer, this count component has counter semantics: it counts recorded requests and increases cumulatively over the instance's lifetime. It is an appropriate source for computing traffic rate and error ratio when the required labels are exported properly.

This lesson uses common names and labels for illustration. When applying them, always verify the actual output of `/actuator/prometheus`, because instrumentation configuration and observability conventions can alter names or label sets.

## 1. Choose the right quantity before writing queries

Some illustrative lines:

```text
http_server_requests_seconds_count{method="GET",status="200",uri="/orders"} 12000
http_server_requests_seconds_count{method="GET",status="500",uri="/orders"} 30
```

Each label set identifies a separate series. Prometheus may also attach target labels such as `job` and `instance` when scraping.

Distinguish the questions:

| Question | Quantity to compute |
|---|---|
| How many requests has the app handled since meter creation? | Cumulative count value over the selected scope |
| How many requests per second arrived recently? | `rate` of count |
| Roughly how many requests arrived in five minutes? | `increase` of count |
| How many errors per second occurred recently? | `rate` of count after error filtering |
| What percentage of requests were errors? | Error rate divided by total rate |

Do not use `_sum` of a timer as a request count: `_sum` is total duration. Do not divide current `_count` by uptime as a substitute for recent throughput; that only gives a long-term average and masks recent fluctuations.

HTTP timers typically record a request when the observed activity completes. Consequently, RPS derived from count primarily reflects the completion rate of recorded requests, not necessarily requests hitting the socket or requests currently in flight.

## 2. Counters are cumulative and can reset

Within a single instance, a counter normally only rises, yet when the process restarts, its value can drop back near `0`:

| Timestamp | Instance count |
|---|---:|
| 10:00:00 | 1,000 |
| 10:00:15 | 1,300 |
| 10:00:30 | 10 after restart |
| 10:00:45 | 310 |

Manually subtracting two points across a restart produces a large negative number, even though the application never handled negative requests.

Prometheus `rate` and `increase` handle decreases detected as resets on a per-series basis. However, they cannot recover events the system never had a chance to scrape. If multiple restarts occur between two scrapes, lost data cannot be reconstructed solely from observed counters.

Hence these functions fit operational monitoring and analysis, not as an exact transaction ledger for reconciliation or billing.

## 3. Computing request rate with rate

Example across all targets belonging to job `checkout-service`:

```promql
sum(
  rate(http_server_requests_seconds_count{
    job="checkout-service"
  }[5m])
)
```

`rate(...[5m])` estimates the average per-second rate of increase over a five-minute window. `sum` adds the rates of the series within the desired scope.

The result unit is requests/second, commonly called RPS. If the result is `25`, the application completed an average of roughly `25` recorded requests per second over that window.

Intuitive example: when count rises steadily by `300` every `15 s`, the rate is:

```text
300 requests / 15 s = 20 requests/s
```

To display requests/minute from that rate:

```promql
60 * sum(
  rate(http_server_requests_seconds_count{
    job="checkout-service"
  }[5m])
)
```

This is a per-minute rate scaled from a five-minute window. It differs from the estimated request count that occurred in the last single minute.

## 4. For request count in a window, use increase

Example estimated request count over five minutes:

```promql
sum(
  increase(http_server_requests_seconds_count{
    job="checkout-service"
  }[5m])
)
```

`increase` relies on increase deltas with reset handling and window extrapolation. Therefore, results can be fractional numbers even though each request is an integer event.

Do not rush to round and treat the result as an exact audit count. Discrete scrapes, sample placement near window boundaries, and outages affect the estimate.

| Function | Common meaning | Note |
|---|---|---|
| `rate(counter[5m])` | Average rate per second | Fits dashboards and many alert rules |
| `increase(counter[5m])` | Estimated increase over the window | Can return fractional values |
| `irate(counter[5m])` | Rate from the last two samples in range | Sensitive to spikes; does not represent a full five-minute average |

Do not apply `rate` to gauges just to "smooth" them. Counter functions assume reset behavior; applying them to naturally rising and falling quantities can yield meaningless results.

## 5. Always compute rate before aggregating counters

Correct approach for total RPS:

```promql
sum by (job) (
  rate(http_server_requests_seconds_count{
    job="checkout-service"
  }[5m])
)
```

Each series can reset independently. Computing `rate` per series lets Prometheus detect resets before summing.

If you sum raw counters across multiple instances first and then compute rate, one instance's reset can be masked by another instance's growth. The combined sum still rises, so the counter function no longer sees that individual reset.

Nor can you write `rate(sum(metric)[5m])` directly as if `[5m]` were a range selector on an arbitrary expression. Subqueries have their own syntax, yet even with a subquery, aggregating counters before handling resets is the wrong order for this goal.

Order to remember:

```text
Select series → rate per counter → sum across desired scope
```

## 6. Error definitions must be explicit

In this example, HTTP `5xx` responses are treated as server errors:

```promql
sum by (job) (
  rate(http_server_requests_seconds_count{
    job="checkout-service",
    status=~"5[0-9][0-9]"
  }[5m])
)
```

The result is errors/second, not yet an error ratio.

This definition does not automatically cover:

- Requests rejected before reaching the application.
- Network errors between client and gateway.
- A timeout observed only on the client side.
- HTTP `200` responses containing a business error in the payload.
- `4xx` responses, which an organization may treat as errors or valid behavior depending on context.

If an SLO measures end-to-end user experience, application-server metrics alone may be insufficient. Choose measurement points such as a gateway, client, or synthetic checks aligned with the SLO scope.

Check actual label values for exception, status, and outcome. Do not assume every error carries an `error="true"` label unless instrumentation actually supplies it.

## 7. Computing error ratio by dividing two rates

Formula:

```text
Error ratio = error request rate / total request rate
```

Query per job:

```promql
sum by (job) (
  rate(http_server_requests_seconds_count{
    job="checkout-service",
    status=~"5[0-9][0-9]"
  }[5m])
)
/
sum by (job) (
  rate(http_server_requests_seconds_count{
    job="checkout-service"
  }[5m])
)
```

The result is a ratio from `0` to `1` when data and scope match. Multiply by `100` to display percentages:

```promql
100 * (
  sum by (job) (
    rate(http_server_requests_seconds_count{
      job="checkout-service", status=~"5[0-9][0-9]"
    }[5m])
  )
  /
  sum by (job) (
    rate(http_server_requests_seconds_count{
      job="checkout-service"
    }[5m])
  )
)
```

For example, in a window with total rate `20 requests/s` and error rate `0.4 errors/s`:

```text
0.4 / 20 = 0.02 = 2%
```

When setting thresholds, keep units consistent: compare the ratio against `0.02`, or compare the `100`-multiplied value against `2`. Mixing the two can create alerts off by a factor of one hundred.

## 8. Numerator and denominator must share the same scope

Both sides must use:

- The same time window.
- The same service, environment, and target group.
- The same eligible request set.
- The same aggregation dimensions, aside from the error filter in the numerator.

For example, error ratio per route and method:

```promql
sum by (job, uri, method) (
  rate(http_server_requests_seconds_count{
    job="checkout-service", status=~"5[0-9][0-9]"
  }[5m])
)
/
sum by (job, uri, method) (
  rate(http_server_requests_seconds_count{
    job="checkout-service"
  }[5m])
)
```

If you only want business requests, apply the same exclusion for health checks or management endpoints on both sides. A regex on `uri` must match the instrumentation's actual route values, not just URLs seen by users.

Never use `uri` labels containing arbitrary order IDs for per-request breakdown. Prefer normalized routes such as `/orders/{id}` to keep cardinality bounded.

If the numerator groups by `status` while the denominator lacks `status`, vector division will not match as intended. For a group-wide error ratio, typically aggregate away `status` on both sides while keeping identical grouping labels.

## 9. Do not average per-instance error ratios

Suppose over a time interval:

| Instance | Total requests | Error requests | Error ratio |
|---|---:|---:|---:|
| A | 1,000 | 10 | 1% |
| B | 100 | 10 | 10% |

Cluster-wide error ratio:

```text
(10 + 10) / (1,000 + 100)
= 20 / 1,100
≈ 1.82%
```

A simple average `(1% + 10%) / 2 = 5.5%` is wrong because the two instances handled different request volumes.

Summing error rates first, summing total rates first, and then dividing preserves traffic weighting. Compute per-instance ratios only when hunting for an anomalous instance; that is a different view from the service-wide ratio.

## 10. Distinguishing zero errors, missing series, and no traffic

Three states must be separated:

1. Requests exist, error series exist, and the error rate equals `0`.
2. Requests exist, yet a `5xx` series has never been created, so the numerator may return no elements.
3. No requests or insufficient scrape samples exist, so the ratio is undefined or data is missing.

In the second state, plain division may return no series rather than `0%`. If a dashboard needs to show zero for groups that have total traffic yet no error series, synthesize zeros based on the denominator's own groups:

```promql
(
  sum by (job) (
    rate(http_server_requests_seconds_count{
      job="checkout-service", status=~"5[0-9][0-9]"
    }[5m])
  )
  or on (job)
  (
    0 * sum by (job) (
      rate(http_server_requests_seconds_count{
        job="checkout-service"
      }[5m])
    )
  )
)
/
sum by (job) (
  rate(http_server_requests_seconds_count{
    job="checkout-service"
  }[5m])
)
```

The `0 * ...` part generates zeros carrying the exact job labels present in the denominator. When grouping by `job, uri, method`, update both the grouping list and the `on (...)` matching clause accordingly.

This does not turn an unscraped target into a healthy one. When there is no total data, it does not fabricate a good ratio for that target. If traffic equals `0`, dividing `0/0` still has no meaning as an error ratio.

Do not use a constant `vector(0)` assuming it safely substitutes for every label group. Nor should you pad the denominator with an arbitrary constant just to avoid division by zero, as that distorts ratios, especially at low traffic.

## 11. Choosing time windows by purpose

With a `15 s` scrape interval, a `5m` window holds roughly twenty samples when collection is steady. A window equal to only one scrape interval may lack enough samples to compute a rate.

| Illustrative window | Advantage | Limitation |
|---|---|---|
| `1m` | Reacts quickly to changes | More volatile, sensitive to missing samples and low load |
| `5m` | Balances responsiveness and stability across many dashboards | Can smooth over a very brief error burst |
| `30m` | Clearer trends and ratios across more requests | Slow to react, masks newly started incidents |

The values above are illustrative choices, not fixed standards for every service. Consider scrape interval, request rate, and incident detection goals.

`rate(...[5m])` is a sliding window at each evaluation step, not disjoint five-minute blocks. Adjacent points on a chart share most of their underlying input samples.

If a dashboard uses dynamic windows, verify that the minimum window still holds enough scrape samples. Do not change numerator and denominator windows independently when computing the same error ratio.

`irate` uses the last two samples, making it useful for spotting instantaneous jitter on high-volume counters. For error-ratio alerts, overly sensitive rates can cause rules to flap; `rate` with a stable window is usually easier to reason about.

## 12. Low traffic requires minimum-volume thresholds

One error out of one request yields `100%`. One error out of a million requests yields a tiny ratio. Percentages alone do not convey impact scale.

Inspect alongside:

- Total requests/s.
- Errors/s or estimated errors in the window.
- Error ratio.
- Scrape status and target count.

If a ratio alert targets services with substantial traffic, add a minimum total traffic condition. For low-traffic services, consider longer windows, absolute error count thresholds, or synthetic checks rather than relying solely on short-window ratios.

Illustrative alert example: `5xx` ratio exceeds `2%`, total traffic is at least `1 request/s`, and the condition persists across evaluations for `10m`:

```yaml
groups:
  - name: checkout-http
    rules:
      - alert: CheckoutHttpErrorRatioHigh
        expr: |
          (
            sum by (job) (
              rate(http_server_requests_seconds_count{
                job="checkout-service", status=~"5[0-9][0-9]"
              }[5m])
            )
            /
            sum by (job) (
              rate(http_server_requests_seconds_count{
                job="checkout-service"
              }[5m])
            )
            > 0.02
          )
          and on (job)
          (
            sum by (job) (
              rate(http_server_requests_seconds_count{
                job="checkout-service"
              }[5m])
            ) >= 1
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Checkout HTTP 5xx ratio exceeded threshold"
```

`for: 10m` does not turn the `rate` window into ten minutes. It requires the condition evaluated over the five-minute sliding window to remain true across evaluations for that duration.

The thresholds `1 request/s`, `2%`, and `10m` illustrate structure only. Choose thresholds from your SLOs, impact severity, traffic volume, and service response expectations.

## 13. Monitoring collection quality separately

Missing points on an error ratio chart can result from failed target scrapes, insufficient samples, absent series, or zero traffic. It does not automatically prove the error ratio is zero.

Check:

```promql
up{job="checkout-service"}
```

`up = 1` indicates the corresponding scrape succeeded, not that all business functions are healthy. `up = 0` indicates scrape failure for a target still under monitoring.

If a target vanishes from service discovery, it may stop appearing as an `up = 0` series. Detecting an entire missing job or missing expected instance requires dedicated policies based on expected replica counts, service discovery, and deployment inventory.

Before debugging queries, also verify Prometheus scrapes `/actuator/prometheus`, not `/actuator/metrics` JSON. Check endpoint permissions, DNS, port, and TLS from Prometheus's network location.

## 14. Common query mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using raw counter as RPS | Chart only grows over instance lifetime | Use windowed `rate` |
| Using `_sum` as request count | Confuses total duration with event count | Use `_count` |
| Aggregating counters before `rate` | Individual instance resets can be masked | Compute `rate` per series before `sum` |
| Averaging per-instance error ratios | Wrong traffic weighting | Divide total error rate by total request rate |
| Numerator `[1m]`, denominator `[5m]` | Ratio no longer covers the same time span | Use matching windows |
| Filtering management endpoints on only one side | Inconsistent numerator/denominator ratio | Apply identical eligible-request filters |
| Treating non-existent error series as broken scrape | Misdiagnosed state | Cross-check total traffic and `up` |
| Turning all missing data into `0%` | Masks collection outages | Separate no-data states from scrape failures |
| Threshold `2` on unmultiplied `0–1` ratio | Alert off by 100x | Use `0.02` or multiply by `100` consistently |
| Using server error ratio to assert full client experience | Misses errors before app or on network | Pick measurement points matching the SLO |

## 15. Hands-on exercise

Using a Spring Boot application exporting HTTP metrics to Prometheus:

1. Verify the exact count metric name and actual `status`, `method`, and `uri` labels.
2. Generate steady successful traffic and observe RPS across `1m` and `5m` windows.
3. Trigger a portion of requests returning `5xx` in a controlled test environment.
4. Compute errors/s, total requests/s, and error ratio over the same window.
5. Compare the service-wide ratio against per-route ratios.
6. Stop generating requests and observe how charts handle a zero denominator.
7. Restart one instance and compare raw counters against `rate` queries.
8. Inspect a route that has never errored to see the difference between an absent error series and a series equal to zero.
9. Evaluate alert thresholds both under high traffic and with only a handful of requests.

Document target scope, filters, windows, units, error definition, and no-data policy. During testing, avoid using production services or accounts to deliberately trigger unplanned errors.

## 16. Completion criteria

After this lesson, you should be able to:

- Select the right request-count counter and understand when events are recorded.
- Use `rate` for RPS and `increase` for estimated increases over a window.
- Compute `rate` before aggregating and explain reset effects.
- Compute traffic-weighted error ratios with matching numerator and denominator scope.
- Distinguish ratios, percentages, errors/s, and total error counts.
- Choose appropriate windows and intentionally handle low traffic and missing series.
- Monitor scrape quality separately so missing data is never mistaken for zero errors.

A meaningful error-ratio chart requires an explicit error definition, a time window, and total traffic alongside it. When these three elements are clear, cumulative counters become reliable signals for detecting changes and assessing incident impact.

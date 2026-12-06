# Calculating Ratios from Appropriate Numerator and Denominator Sums

A ratio-based alert is trustworthy only when the numerator and denominator describe the same set of events, over the same time window, and within the same service scope. A common mistake is computing a ratio per pod and taking the average, or dividing the error count of one group by the request count of a different group. The result may look plausible while misrepresenting actual user experience and leading to incorrect paging decisions.

In `DEVOPS_ALERTING_STRATEGY`, alert queries must translate SLI definitions into verifiable calculations. This lesson explains how to define good and eligible events, how to sum numerators and denominators before dividing, how to keep label scope consistent in PromQL, and how to test zero-data or low-traffic cases.

## 1. Understand the numerator and denominator properly

For a ratio-based SLI, the general formula is:

\[
SLI = \frac{N_{good}}{N_{eligible}}
\]

Where:

- **Numerator (`N_good`):** the number of eligible events that achieved the outcome defined as good.
- **Denominator (`N_eligible`):** the total number of events within the evaluation scope, including both good and bad events according to the SLI definition.

For example, with request-based availability, the numerator may be valid requests handled successfully; the denominator is the total valid requests sent to the service. An error ratio can be calculated as failed valid requests divided by the same total valid requests.

Before writing the query, answer clearly:

1. What unit counts as one event: an HTTP request, business transaction, message, job, or scheduled run?
2. Which events are eligible for the denominator? Are malformed requests, health checks, synthetic probes, or out-of-scope operations excluded?
3. What condition makes an event count as good? Only HTTP 2xx, or must business completion and a latency bound also be met?
4. Are retries counted as separate requests or consolidated into a single logical transaction? Counting must be consistent between numerator and denominator.
5. Which service, region, cohort, and time window does the SLI apply to?

An unclear definition leads to queries that cannot be fixed by syntax. For example, if the numerator counts completed payment transactions while the denominator counts all API calls, that ratio may not reflect the payment success rate the product commits to.

## 2. Sum counts first, then divide

When calculating a ratio across multiple instances, pods, or partitions, sum the total good events and total eligible events within the desired scope first, and only then divide:

\[
SLI_{aggregate}=\frac{\sum_i N_{good,i}}{\sum_i N_{eligible,i}}
\]

Do not take an arithmetic average of individual ratios if components have different traffic volumes. Averaging ratios gives every instance equal weight, whereas a service-wide SLI must be weighted by event count.

Consider two instances:

| Instance | Good requests | Total requests | Success ratio |
| --- | ---: | ---: | ---: |
| A | 1 | 1 | 100% |
| B | 90 | 100 | 90% |

The arithmetic mean of the two ratios is 95%. However, the whole service had 91 good requests out of 101 requests, so the actual ratio is:

\[
\frac{1+90}{1+100}=\frac{91}{101}\approx90.10\%
\]

95% is wrong for the service-wide SLI because the instance with only one request was given the same weight as the instance with 100 requests. Summing the numerator and denominator before dividing preserves traffic weighting.

## 3. Keep the same scope between numerator and denominator

The numerator and denominator must be computed over the same:

- Time window.
- Service and environment.
- Region or zone if the SLI is analyzed by region.
- Cohort or transaction type if the SLI segments users.
- Event definition and exclusion rules.

If you want an SLI by `service` and `region`, both numerator and denominator must be aggregated by those exact two labels. If the numerator is grouped by `service, region` while the denominator is grouped only by `service`, division may fail to match vectors or produce wrong results if an inappropriate matching modifier is used.

In PromQL, `sum by (...)` retains exactly the listed labels and sums across all others. Use the same label list on both sides:

```promql
sum by (service, region) (
  rate(http_requests_total{outcome="success"}[5m])
)
/
sum by (service, region) (
  rate(http_requests_total[5m])
)
```

This query illustrates the ratio of successful requests by service and region. The metric assumes an `http_requests_total` counter where `outcome="success"` identifies good requests and remaining outcomes are included in the total denominator. Ensure every eligible request is recorded exactly once.

If you need an error ratio, you can use `outcome="error"` in the numerator and the same total counter in the denominator. Do not use total 5xx as the numerator if the SLI definition also treats timeouts, connection failures, or certain business errors as failures.

## 4. Use `rate` and `increase` properly with counters

A Prometheus counter is a cumulative value that normally only increases and can reset when a process restarts. When computing event rates, apply `rate()` to each counter series before summing:

```promql
sum by (service, region) (
  rate(http_requests_total{outcome="success"}[5m])
)
```

`rate()` estimates events per second over the window. When calculating a ratio, the numerator and denominator must use the same window and transformation. Do not sum counters across multiple instances first and then apply `rate()`, because a reset on one instance can be masked by increases on other instances.

If you need the event count within a window, use `increase()`:

```promql
sum by (service, region) (
  increase(http_requests_total{outcome="success"}[30m])
)
/
sum by (service, region) (
  increase(http_requests_total[30m])
)
```

`increase()` estimates the amount of increase in the time range and can return a floating-point value due to Prometheus extrapolating at window boundaries. That is normal for counter analysis. If exact business integer counts are required, rely on event sources with proper boundary definitions and handling.

Do not mix `rate()` on one side with `increase()` on the other. Although the time factor might appear to cancel out in a specific case, inconsistent expressions easily cause errors when changing windows or adding conditions.

## 5. Example error ratio query and minimum sample threshold

Suppose `checkout` uses the counter `http_requests_total`, with `outcome="error"` for failed requests and all valid requests recorded in the counter. The operations team wants to alert when the error ratio exceeds 5% over 5 minutes, but only evaluate the ratio when there are at least 100 requests:

```promql
(
  sum by (service, region) (
    rate(http_requests_total{
      service="checkout",
      outcome="error"
    }[5m])
  )
  /
  sum by (service, region) (
    rate(http_requests_total{service="checkout"}[5m])
  )
) > 0.05
and on (service, region)
sum by (service, region) (
  increase(http_requests_total{service="checkout"}[5m])
) >= 100
```

The left condition computes the error ratio for each service-region pair. The right condition checks the request count in the same window. `and on (service, region)` retains the ratio result only for pairs with sufficient samples. The thresholds of 5%, 5 minutes, and 100 requests are illustrative; tune them according to the SLO, traffic volume, and user impact.

Minimum sample thresholds help prevent a single request from spiking the error ratio to 100% and triggering a page. However, if a single transaction is business-critical, do not let a minimum sample threshold suppress that alert. Maintain separate rules for critical absolute errors, synthetic probes, or business-impact conditions.

`for: 5m` in an alerting rule is a different mechanism: it requires the expression to evaluate true continuously for 5 minutes before the alert fires. It does not replace minimum sample gating. An expression with enough samples that crosses the threshold briefly may still not fire if the condition does not persist long enough.

## 6. Handling zero denominators or missing data series

When there are no requests, the denominator is 0 and the ratio is undefined. In PromQL, division can produce `NaN`, infinity, or no matching vector if one side has no series. Never interpret an empty result as 0% error or 100% success.

Distinguish these cases:

| Case | Meaning | Handling |
| --- | --- | --- |
| Denominator greater than 0 | Eligible events exist | Calculate ratio normally |
| Denominator equals 0 | No events in the window | Return no-sample state; use no-traffic logic if demand is expected |
| Denominator below minimum sample | Data exists but is not yet representative | Do not draw conclusions from ratio; monitor samples, probes, or absolute errors |
| Denominator has no series | Metric not created, lost telemetry, or selector mismatch | Check instrumentation, scrape, labels, and pipeline |
| Numerator has no series while denominator has data | Possibly no good/bad events for that label, or missing instrumentation | Confirm semantics; use fully initialized metrics or complementary queries |

Do not use `clamp_min(denominator, 1)` to mask a zero denominator in an SLI. That turns a lack of data into a seemingly valid ratio. If you need to filter out windows without samples, filter with a denominator > 0 or minimum sample condition and alert separately on missing data or no traffic.

Example filtering for groups with at least a positive request rate before displaying the ratio:

```promql
(
  sum by (service, region) (
    rate(http_requests_total{outcome="success"}[5m])
  )
  /
  sum by (service, region) (
    rate(http_requests_total[5m])
  )
)
and on (service, region)
sum by (service, region) (
  rate(http_requests_total[5m])
) > 0
```

This condition keeps the ratio only for groups with positive traffic. It does not prove excluded groups are healthy. Separate alerts are needed if traffic drops to 0 when the service is expected to operate, and when metrics disappear.

## 7. Choosing the right label scope and avoiding unnecessary cardinality

Labels used to group an SLI must reflect where the operations team can make decisions. Typically you can group by `service`, `region`, `environment`, or `cohort` if each dimension is meaningful for the SLO.

Do not keep `pod`, `instance`, `request_id`, `user_id`, or session IDs in an overall SLI query when the goal is service-wide measurement. These labels fragment results, increase cardinality, and create thousands of alert series. You can use them in separate investigative queries, but SLO alerts should aggregate at the level of operational ownership.

If you want an SLI by cohort, keep `cohort` on both sides:

```promql
sum by (service, region, cohort) (
  rate(http_requests_total{outcome="success"}[5m])
)
/
sum by (service, region, cohort) (
  rate(http_requests_total[5m])
)
```

Avoid comparing a per-`cohort` numerator against a service-wide denominator. Avoid using `ignoring()` or `group_left` to force vectors to match unless you clearly understand the cardinality relationship; broad matching can duplicate or mis-pair results. When vector matching fails, inspect labels and align both aggregations to use the same key.

## 8. Calculating the ratio meeting a latency threshold

Not every ratio SLI is an error ratio. With a classic Prometheus histogram, you can compute the ratio of requests with latency not exceeding a limit by dividing observations in the cumulative bucket by total observations.

Example ratio of checkout requests with latency at or below 300 ms:

```promql
sum by (service, region) (
  rate(http_request_duration_seconds_bucket{
    service="checkout",
    le="0.3"
  }[5m])
)
/
sum by (service, region) (
  rate(http_request_duration_seconds_count{
    service="checkout"
  }[5m])
)
```

The `le="0.3"` bucket is the count of observations less than or equal to 0.3 seconds; `_count` is total observations. Both must share the same service-region scope and window. This is the ratio of requests below a latency threshold, which differs from p95. An SLO can be defined using either form, but their interpretations must not be interchanged.

With native histograms or other metric schemas, syntax and query patterns may differ. Verify the actual histogram type, units, and `le` labels before using a rule.

## 9. From SLI ratio to SLO alerts and error budget burn rate

Suppose an SLO requires 99.9% of valid requests to succeed. The allowed error ratio is:

\[
E_{allowed}=1-0.999=0.001=0.1\%
\]

Burn rate is the observed error ratio divided by the allowed error ratio:

\[
BurnRate=\frac{E_{observed}}{E_{allowed}}
\]

If the observed error ratio is 1%, the burn rate equals 10. That means the error budget is being consumed 10 times faster than the rate corresponding to the SLO over the same measurement method. A high burn rate in a short window may warrant a page; a lower sustained burn rate may use a warning or ticket alert.

Example burn rate query for a 99.9% SLO, with assumed metrics and labels:

```promql
(
  sum(rate(http_requests_total{
    service="checkout",
    outcome="error"
  }[5m]))
  /
  sum(rate(http_requests_total{service="checkout"}[5m]))
) / 0.001
```

This query is valid only when the error ratio and SLO share the same definition of eligible requests, and the denominator has traffic. For multi-region services, you can keep `region` in both `sum by` clauses to evaluate each region separately. Filter low denominators or maintain an independent alert path for no-traffic and missing telemetry.

In practice, multiple time windows are often used to balance detection speed and reliability. Short windows catch sudden incidents; long windows confirm persistent issues. All windows must use the same numerator/denominator definition and label scope. Do not combine a service-wide burn rate with a region-only burn rate without explicitly stating the logic.

## 10. Common mistakes when writing ratio queries

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Averaging per-pod ratios | Pods have different traffic but receive equal weight | Sum numerators and denominators, then divide |
| Numerator and denominator use different windows | The two sides represent different time periods | Use the same window and same transformation |
| Different label groupings | Vectors may fail to match or match across wrong scopes | Use the same `by (...)` on both sides |
| Using `rate(sum(counter))` | Instance counter resets can be masked | Use `sum(rate(counter))` |
| Using `clamp_min` to avoid division by 0 | Turns an invalid denominator into a plausible-looking ratio | Filter denominator and monitor no-data separately |
| Minimum sample blocks all alerts | Can miss a critical business failure | Create separate rules for critical absolute errors or probes |
| Not defining retries and excluded requests | Numerator and denominator may count different units | Standardize semantics before writing the query |
| Keeping high-cardinality labels | Creates too many series and individual alerts | Aggregate at the necessary service/region/cohort level |
| Using a single global ratio for all regions | Local errors can be masked by traffic from other regions | Also monitor ratios by important regions or cohorts |

## 11. Testing queries before enabling alerts

A query returning a number does not mean the query is right. Test with data whose expected output is known, including edge cases.

1. **Single instance:** known good requests and total requests; verify the ratio is correct.
2. **Multiple instances with skewed traffic:** verify the query returns a weighted ratio, not an average of per-instance ratios.
3. **Counter reset:** simulate a restart to confirm `rate()` still calculates accurately when applied before `sum`.
4. **No requests:** confirm the query does not produce a fake SLI such as 0% error or 100% success.
5. **Missing numerator series:** confirm this case is understood according to metric semantics, not confused with lost instrumentation.
6. **Missing denominator series:** confirm telemetry or no-data alerts can detect the gap.
7. **Label mismatch:** inspect `service`, `region`, `cohort` between both sides and confirm results are neither dropped nor duplicated.
8. **Low traffic:** check minimum sample gating and ensure critical error/probe rules are not blocked.
9. **Retries and excluded requests:** confirm every event is counted according to the SLI definition.
10. **Changing windows:** confirm ratios and alert thresholds are still interpreted accurately when switching from 5 minutes to 30 minutes.

With Prometheus, you can use `promtool check rules` to validate rule syntax and `promtool test rules` to test expressions/alerts against sample data series. After deployment, cross-check query results against dashboards, aggregated logs, or an independent business source over a representative period.

## 12. Putting it together: checkout regional error ratio alert

Suppose `checkout` serves two regions. The SLO requires 99.9% of valid requests to succeed. The metric `http_requests_total` has `service`, `region`, and `outcome` labels; `outcome="error"` represents failed requests per the SLI definition. The operations team needs to detect an error ratio above 5% over 5 minutes when there are at least 100 requests.

The query proceeds in sequence:

1. Apply `rate()` to each counter to handle resets and compute rates over the same 5-minute window.
2. Sum the error request rate by `service, region`.
3. Sum the rate of all valid requests by the same `service, region`.
4. Divide the two sums to get the traffic-weighted error ratio.
5. Compute `increase()` on total requests over the same window and require at least 100 samples.
6. Keep the label scope identical so `and on (service, region)` pairs both conditions properly.
7. Check separately for regions with no traffic or missing series; do not treat empty results as healthy.

If region A has 10,000 requests and a 0.1% error ratio, while region B has 100 requests and a 10% error ratio, the regional query displays two separate values. A service-wide checkout query would be dominated by region A's traffic and mask the outage in B. Therefore, the choice of aggregation dimensions must align with how on-call responsibility is partitioned and how the SLO is committed.

## 13. Key principles to remember

- Define good events and eligible events before writing queries.
- Compute ratios as total numerator divided by total denominator; do not average per-instance ratios when traffic differs.
- Use the same window, same unit, and same label scope on both sides.
- For counters, apply `rate()` or `increase()` to each series before aggregating.
- Handle zero denominators, missing series, and low traffic as distinct states; do not convert them into healthy ratios.
- Use minimum sample gating intentionally and maintain a separate alert path for critical absolute errors.
- Choose `by (...)` according to the `service`, `region`, or `cohort` on which operations needs to act.
- Define retries, health checks, synthetic probes, and exclusions consistently within the SLI.
- Test with multiple instances, counter resets, missing data, label mismatches, and skewed traffic.
- Link error ratios to SLOs and burn rates so alert thresholds reflect error budget consumption.

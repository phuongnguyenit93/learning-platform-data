# Choosing the Denominator and Handling Division by Zero

An error ratio query can look deceptively simple: divide the number of failed requests by the total number of requests. However, the result is meaningful only if the denominator accurately represents the set of requests being evaluated, the numerator is a subset of the denominator, and both sides use the same scope and time window. When there are no requests, the denominator is 0 and the ratio is undefined. If a query masks that condition by automatically filling in 0, an alert may report the service as healthy when there is actually no evidence to draw that conclusion.

In **DEVOPS_ALERTING_STRATEGY**, ratio queries often serve as the foundation for SLIs, SLOs, and burn rate alerts. Choosing the wrong denominator can distort user impact; handling division by zero improperly can cause false positives or missed alerts. This lesson shows how to define the denominator according to business semantics, align labels and windows, guard division, and distinguish a zero ratio from missing data.

## 1. The Numerator and Denominator Must Answer the Same Question

A ratio always takes the form:

\[
\text{Ratio} = \frac{\text{cases meeting the condition}}{\text{total eligible cases}}
\]

The numerator describes the cases counted as good or bad. The denominator describes the entire set of eligible cases being evaluated. The numerator must normally be a subset of the denominator.

For example, with an API availability SLI:

\[
\text{Error ratio} =
\frac{\text{failed requests as defined by the SLI}}
{\text{total valid requests as defined by the SLI}}
\]

If the goal is to measure service-side failures, an organization may exclude certain client-caused input errors from the error numerator. However, the denominator still needs to represent the exact set of requests covered by the SLO commitment. You should neither filter the denominator down to only failed requests nor include internal retries on one side without including them on the other.

Before writing PromQL, describe the query in plain sentences:

- What entity is being counted: user requests, attempts, transactions, or tasks?
- Which cases are eligible: valid requests, specific endpoints, which tenants, which regions?
- What is considered good or bad?
- Which cases are excluded and why?
- What are the measurement unit and window?

If these questions have not been answered clearly, a query may be syntactically valid yet semantically wrong.

## 2. Choose the Denominator by SLI Type

The denominator changes depending on the question the SLI needs to answer. There is no single total-request metric that fits every type of SLI.

| SLI Goal | Numerator | Denominator |
|---|---|---|
| Successful request ratio | Valid requests completed successfully | Total valid requests processed |
| Service-side error ratio | Eligible requests failing on the service side | Total eligible requests |
| Successful payment transaction ratio | Attempted or real transactions completed successfully | Total attempted transactions |
| Latency-compliant request ratio | Requests completed within the latency threshold | Total requests with valid latency observations |
| On-time task ratio | Tasks completed before the deadline | Total tasks due within the period |

For HTTP services, you need an agreed-upon classification of status codes. For example, an SLI for server errors might treat 5xx as errors and not treat 4xx caused by invalid client data as service errors. However, for an SLI measuring a user's ability to complete an action, certain 4xx responses such as 429 or authentication errors may still reflect an experience that needs tracking. The rule depends on the commitment and business behavior.

### Do Not Mix Logical Requests with Request Attempts

One logical request can generate multiple attempts due to retries. If the numerator counts failed attempts while the denominator counts logical requests, the ratio can exceed 100% or become inflated. If an SLO measures user experience, you generally need to count the final outcome of the logical request. If an SLO measures the reliability of individual upstream calls, you can count attempts, but it must be defined separately.

Similarly, health check requests, synthetic probes, internal traffic, and test traffic may need to be excluded from business SLIs or measured as separate SLIs. Use clear labels to distinguish traffic sources.

## 3. Align Scope and Labels on Both Sides

In PromQL, division between two instant vectors matches series by their labels. If the labels of the numerator and denominator do not match, the result can drop series or match the wrong scope.

For example, to calculate the error ratio by service:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Both sides are aggregated by the `service` label. The numerator counts the rate of 5xx requests; the denominator counts the rate of all requests in the same scope. The result is the error ratio per service.

If you want to calculate by service and region, both sides must preserve the same two labels:

~~~promql
sum by (service, region) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service, region) (
  rate(http_requests_total[5m])
)
~~~

You can use `on(service)` to specify the matching key explicitly if the expressions on both sides still carry other differing labels:

~~~promql
numerator
/ on (service)
denominator
~~~

However, `on()` cannot fix a mismatch in meaning. If `numerator` is computed over one group of endpoints while `denominator` covers the entire system, the result is still wrong even though PromQL can match the series. The safe approach is usually to aggregate both sides to the same intentional label set before dividing.

### Aggregate First or Compute Ratios First?

When you need a service-wide ratio, sum the numerator and denominator separately before dividing. Do not take a simple average of per-instance ratios.

For example:

| Instance | Failed Requests | Total Requests | Error Ratio |
|---|---:|---:|---:|
| A | 1 | 1 | 100% |
| B | 99 | 999 | 9.91% |

The average of the two instance ratios is about 54.96%, whereas the service-wide ratio is:

\[
\frac{1 + 99}{1 + 999} = \frac{100}{1000} = 10\%
\]

A simple average gives each instance equal weight even when traffic volumes differ dramatically. For request-based SLIs, the overall ratio must be calculated as the sum of bad cases divided by the sum of eligible cases.

## 4. Use the Same Window and Calculation Method

If the numerator uses a 5-minute rate while the denominator uses a 1-hour rate, the ratio no longer describes the same time set. The numerator and denominator need to use the same window, the same calculation method, and the same time range.

Valid example:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Error-prone example:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[1h])
)
~~~

For counters, apply `rate()` or `increase()` to each time series before aggregating. Only then divide the two aggregated results with matching labels. This handles counter resets per series while preserving the proper weight of each instance.

## 5. What Happens When the Denominator Is Zero?

When the denominator is 0, the ratio is undefined. In the floating-point arithmetic used by Prometheus:

- A positive number divided by 0 produces `+Inf`.
- A negative number divided by 0 produces `-Inf`.
- 0 divided by 0 produces `NaN`.

`NaN` stands for Not a Number. It can appear when there are no requests in the window and both the numerator and denominator are 0. If a series does not exist, vector division may also produce no result for that series.

Crucially, having no ratio result is not equivalent to an error ratio of 0. Distinguish between these cases:

| Result | Meaning | Operational Interpretation |
|---|---|---|
| Ratio equals 0 | Positive denominator and zero numerator | Valid observations exist, no bad cases recorded |
| Positive ratio | Positive denominator and positive numerator | Bad cases exist; evaluate threshold and impact |
| +Inf or -Inf | Zero denominator with non-zero numerator | Likely scope mismatch, inconsistent data, or an edge condition requiring investigation |
| NaN | Undefined calculation, typically 0/0 | No ratio available to draw a conclusion |
| No series | Missing series or no matching samples | Check data, labels, and collection status |

For a request-based SLI, if there are no requests, there are no observations from which to compute a ratio. Do not automatically record that window as 100% success or 0% error.

## 6. Guard Division with a Denominator Condition

A common pattern is to compute the ratio and apply an additional condition so results are kept only when the denominator is valid. For example, alerting when the 5xx ratio exceeds 2% and there are requests in the window:

~~~promql
(
  sum by (service) (
    rate(http_requests_total{service="checkout",status=~"5.."}[5m])
  )
  /
  sum by (service) (
    rate(http_requests_total{service="checkout"}[5m])
  )
) > 0.02
and on (service)
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
) > 0
~~~

The condition on the right confirms that the service has a positive request rate. The `and` operator is a set operation: it keeps a series on the left when a matching series exists on the right for the specified labels. This condition makes it explicit that the ratio alert is only evaluated when traffic is present.

If you want to require at least 100 requests in 5 minutes to avoid ratio jitter caused by tiny sample sizes, you can use `increase()`:

~~~promql
(
  sum by (service) (
    increase(http_requests_total{service="checkout",status=~"5.."}[5m])
  )
  /
  sum by (service) (
    increase(http_requests_total{service="checkout"}[5m])
  )
) > 0.02
and on (service)
sum by (service) (
  increase(http_requests_total{service="checkout"}[5m])
) >= 100
~~~

The threshold of 100 is only an example. A minimum sample gate reduces false alerts from small samples, but it can delay or miss severe failures on low-traffic services. Add synthetic checks or absolute error-count alerts for core functionality.

## 7. Do Not Hide Division by Zero with Default Values

There are several query patterns that replace missing results with 0, but you must understand their exact semantics before using them.

### Do Not Use clamp_min as a General Fix

The following example forces the denominator to be at least 1:

~~~promql
numerator / clamp_min(denominator, 1)
~~~

This changes the meaning of the ratio. If `denominator` is a request rate per second and is actually 0.1 requests/second, `clamp_min` raises it to 1 request/second and shrinks the ratio by a factor of 10. If the unit is the request count in the window, a threshold of 1 has a different meaning. A fixed constant cannot replace the business definition of the denominator.

### Be Careful with or vector(0)

For example:

~~~promql
some_ratio_query or vector(0)
~~~

This expression can produce a 0 value when the query on the left returns no series. However, a missing series may be caused by zero traffic, an uninitialized metric, a scrape failure, label changes, or data that has not arrived yet. Filling in 0 can turn all of those cases into a result that looks healthy.

`vector(0)` also creates an unlabeled series; it does not automatically generate 0 values for every missing `service`, `region`, or `instance`. When combined with labeled series, results may not match as expected.

Only fill in 0 when the metric's semantics confirm that an absent series means no events occurred and an independent signal proves the pipeline is working. Without that evidence, preserve the no-data state and monitor it separately.

## 8. Separate Ratio Alerts from No-Traffic and No-Data Alerts

A ratio alert answers the question: among the eligible cases observed, what percentage failed? It does not answer whether the service is receiving demand or whether the monitoring system is working.

You should separate at least three types of checks:

1. **Error ratio:** evaluated only when there is a valid denominator and sufficient volume according to the objective.
2. **No traffic:** detects when traffic disappears during times the service is expected to receive requests.
3. **No data / telemetry failure:** detects when metrics, targets, or queries no longer have reliable data.

For example, the following query can detect when total requests do not increase over 10 minutes if the counter series still exists:

~~~promql
sum by (service) (
  increase(http_requests_total{service="checkout"}[10m])
) == 0
~~~

This condition does not catch every case where a series disappears completely. You can use `absent_over_time` to detect when no samples exist in the window:

~~~promql
absent_over_time(up{job="checkout"}[5m])
~~~

For a multi-instance job, the expression above detects when the entire selected set of series is absent. If you need to detect individual missing instances or regions, you need an expected target list or queries scoped to each target.

No-traffic alerts should only page when traffic is expected during that time frame. Scheduled services, workers with empty queues, or low-user APIs may be quiet normally. Use operating schedules, upstream signals, heartbeats, or synthetic probes to establish expectations.

## 9. Query Patterns for Common SLIs

### 5xx Request Ratio by Service

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

The denominator is total requests in the same service and same window. Verify the definition of valid requests and how 4xx responses are handled.

### Success Request Ratio as Defined by the SLI

For example, if the SLI defines non-5xx responses as good:

~~~promql
sum by (service) (
  rate(http_requests_total{status!~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Use this definition only if all non-5xx codes are truly considered good outcomes under the commitment. If 429, authentication errors, or certain 4xx codes must be treated as bad, adjust the selector accordingly.

### Ratio of Requests with Latency Under 300 ms

With a classic Prometheus histogram, the bucket with label `le="0.3"` holds the number of observations with a value no greater than 300 ms. You can divide that bucket's rate by the rate of total observations:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

Both sides must share the same service and window. The denominator is the total number of latency observations, which does not necessarily equal total requests if instrumentation only records certain request types. Verify that the bucket and count belong to the same histogram.

### SLO Burn Rate

Suppose an SLO allows an error ratio of 0.1%. The burn rate is the observed error ratio divided by the allowed error ratio:

\[
\text{Burn rate} =
\frac{\text{Observed error ratio}}{0.001}
\]

A burn rate query is meaningful only when the error ratio has a valid denominator. When there are no requests, there is no request-based burn rate from which to draw a conclusion. Do not assign a burn rate of 0 when there are no observations; monitor no traffic or synthetic SLIs separately.

## 10. Putting a Safe Query into an Alert Rule

The following example creates an alert when checkout's 5xx ratio exceeds 2% and there are at least 100 requests in 5 minutes:

~~~yaml
groups:
  - name: checkout-sli
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum by (service) (
              rate(http_requests_total{service="checkout",status=~"5.."}[5m])
            )
            /
            sum by (service) (
              rate(http_requests_total{service="checkout"}[5m])
            )
          ) > 0.02
          and on (service)
          sum by (service) (
            increase(http_requests_total{service="checkout"}[5m])
          ) >= 100
        for: 2m
        labels:
          severity: page
          team: payments
        annotations:
          summary: "Checkout HTTP 5xx ratio exceeds 2%"
          description: "Check error ratio, volume, and impact on transactions."
~~~

This example assumes the metric has `service` and `status` labels, counters are collected completely, and every request in the denominator belongs to the eligible request set. In a production system, adjust labels and selectors to match your instrumentation.

Minimum volume makes the ratio more stable, but it does not replace functional checks. If checkout receives no requests during hours when it should be active, an independent no-traffic or synthetic-failure alert needs to handle it.

## 11. Checklist for Verifying a Ratio Query

Before putting a query into paging, verify it in order:

1. **Write the SLI definition in words.** Clearly state the numerator, denominator, unit, scope, and exclusions.
2. **Inspect each metric separately.** Run the numerator and denominator queries independently, checking labels, values, and units.
3. **Align the scope.** Both sides must match on service, region, endpoint, or tenant according to the question.
4. **Align the timing.** Use the same window and the same `rate` or `increase` method.
5. **Aggregate in the right order.** Compute `rate`/`increase` on each counter series, sum the numerator and denominator separately, and divide last.
6. **Test a zero denominator.** Test 0/0, positive/0, missing series, and missing scrape data.
7. **Test low volume.** Test a single request, a single error, traffic spikes, and the minimum sample gate.
8. **Verify label matching.** Confirm that vector matching does not drop services or mismatch regions.
9. **Test the no-data state.** Ensure empty results or query errors are not interpreted as a 0% ratio.
10. **Test notifications.** Confirm the alert has the right team, severity, dashboard, and runbook labels.

View the numerator, denominator, and ratio charts together. A 0% ratio is not enough to draw a conclusion if the denominator has no data or is stale.

## 12. Self-Check Exercises

A service has the following metrics over 5 minutes:

| Instance | Valid Requests | 5xx Requests |
|---|---:|---:|
| A | 10 | 1 |
| B | 990 | 99 |

**Question 1:** What is the service-wide error ratio?

**Answer:** Total errors are 100 and total requests are 1,000, so the error ratio is 100 / 1,000 = 10%.

**Question 2:** Why should you not take the average of 100% and 10% across the two instances?

**Answer:** Because the two instances have very different traffic volumes. A simple average gives them equal weight and produces an incorrect result. You must sum the numerators, sum the denominators, and then divide.

**Question 3:** If there are no requests in 5 minutes, what is the error ratio?

**Answer:** Undefined, because the denominator is 0. You must not conclude that the error ratio is 0% or that success is 100%.

**Question 4:** If a ratio query returns `NaN`, what should you do?

**Answer:** Check the denominator, traffic, metrics, labels, and scrape data. If the service has no requests as expected for demand, treat it as normal no-traffic; if requests were expected, investigate upstream services or ingress paths; if metrics are missing, check the observability pipeline.

**Question 5:** Should you use `clamp_min(denominator, 1)` for every ratio query?

**Answer:** No. The value 1 may not match the unit or actual rate, distorting the ratio and hiding the absence of a denominator. Use a valid denominator condition and separate alerts for no traffic/no data.

## Key Takeaways

The denominator defines the set of observations a ratio represents; the numerator must be a subset with the same scope and window. When the denominator is 0, the ratio is undefined and cannot be treated as 100% success or 0% error. Compute rates on each counter series, aggregate the numerator and denominator separately, and divide last. Use volume conditions when appropriate, but supplement them with no-traffic, synthetic-check, and no-data alerts so critical functionality is not missed. Avoid clamping or filling with 0 if doing so erases the meaning of missing data.

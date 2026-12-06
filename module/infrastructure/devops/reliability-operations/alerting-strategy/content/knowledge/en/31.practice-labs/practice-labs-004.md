# Writing Error Ratio Queries and Testing Low-Traffic Cases

## Practice Objectives

After completing this lab, you will be able to:

- Identify the numerator, denominator, and time window for HTTP error ratio.
- Write PromQL queries to calculate 5xx response ratios per service.
- Distinguish high error rates caused by incidents from volatile percentages caused by having only a few requests.
- Add minimum traffic conditions to alerts and test both low-traffic and zero-traffic cases.
- Select complementary signals to still detect service outages when live request volume is too low.

This lab belongs to the `DEVOPS_ALERTING_STRATEGY` module, focusing on designing actionable operational alerts based on service health signals, SLOs, and user impact. Examples use Prometheus and PromQL; if your system uses different metric or label names, substitute your actual schema.

## Context and Simulated Data

You are on call for the `checkout` service. Prometheus scrapes the counter:

```promql
http_requests_total{
  service="checkout",
  route="/orders",
  method="POST",
  code="500"
}
```

Labels in the example:

| Label | Meaning | Rule |
|---|---|---|
| `service` | Service name | Required on all time series shared in the query |
| `code` | HTTP status code | Use `5..` to match 5xx responses |
| `route` | Normalized route | Do not use raw URLs containing user IDs, order IDs, or query strings |
| `method` | HTTP method | Keep only if per-method breakdown is needed |

`http_requests_total` is a counter that increments with requests. Counters can reset when processes restart, so use `rate()` or `increase()` to calculate rates and counts over a window. Apply `rate()` before `sum` so Prometheus handles per-counter resets before aggregating.

In this lab, "error" means HTTP 5xx responses. 4xx responses usually reflect client input or permissions and should not be automatically folded into the service error ratio. If your system SLO defines 429, timeouts, or other dependency errors as bad events, include them per your agreed SLI definition.

## Step 1 — Calculate Total Requests and Error Requests

Average request rate over 5 minutes:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

5xx request rate in the same window:

```promql
sum by (service) (
  rate(http_requests_total{service="checkout", code=~"5.."}[5m])
)
```

Both queries must use the same service filter and time window. If the numerator and denominator have different scopes, the resulting ratio is meaningless. If your metric uses `status` instead of `code`, adjust the filter accordingly.

## Step 2 — Write the Error Ratio Query

Error ratio is 5xx requests divided by total requests in the same window:

```promql
(
  sum by (service) (
    rate(http_requests_total{service="checkout", code=~"5.."}[5m])
  )
  /
  sum by (service) (
    rate(http_requests_total{service="checkout"}[5m])
  )
) * 100
```

The result is a percentage. For example, 8 failed requests out of 100 equals 8%.

When there are no 5xx responses, the numerator series may not exist. To represent "traffic exists with zero errors" as 0%, use this variant:

```promql
(
  (
    sum by (service) (
      rate(http_requests_total{service="checkout", code=~"5.."}[5m])
    )
    or on (service)
    (
      0 * sum by (service) (
        rate(http_requests_total{service="checkout"}[5m])
      )
    )
  )
  /
  sum by (service) (
    rate(http_requests_total{service="checkout"}[5m])
  )
) * 100
```

The `or on (service) (0 * ...)` clause synthesizes a 0 numerator for services receiving traffic without any 5xx series yet. If the denominator is 0, division still does not yield a meaningful ratio (returning `NaN` or no series). Keep that state to recognize "no data due to zero traffic"; do not clamp the denominator to a tiny positive number and display 0%, which can mislead responders into thinking the service is healthy.

## Step 3 — Add a Minimum Traffic Condition

One error out of 5 requests yields a 20% ratio. The percentage looks large, but the sample size is too small to conclude the service is suffering a broad incident. For error ratio alerts, combine two conditions:

1. 5xx ratio exceeds the threshold, e.g., 5%.
2. At least 20 requests occurred in the 5-minute window.

Complete conditional query:

```promql
(
  (
    (
      sum by (service) (
        rate(http_requests_total{service="checkout", code=~"5.."}[5m])
      )
      or on (service)
      (
        0 * sum by (service) (
          rate(http_requests_total{service="checkout"}[5m])
        )
      )
    )
    /
    sum by (service) (
      rate(http_requests_total{service="checkout"}[5m])
    )
  ) > 0.05
)
and on (service)
(
  sum by (service) (
    increase(http_requests_total{service="checkout"}[5m])
  ) >= 20
)
```

In this expression, the ratio is compared against `0.05` because it is not multiplied by 100; the traffic condition uses `increase()` to approximate request count over 5 minutes. The `and on (service)` operator retains only services satisfying both conditions. The 5% and 20-request thresholds are illustrative lab values, not universal defaults suitable for every system. Choose thresholds based on SLI/SLO, baseline traffic, desired sensitivity, and user impact.

Example rule for a Prometheus rules file:

```yaml
groups:
  - name: checkout-error-ratio
    rules:
      - alert: CheckoutHighHttpErrorRatio
        expr: |
          (
            (
              (
                sum by (service) (
                  rate(http_requests_total{service="checkout", code=~"5.."}[5m])
                )
                or on (service)
                (
                  0 * sum by (service) (
                    rate(http_requests_total{service="checkout"}[5m])
                  )
                )
              )
              /
              sum by (service) (
                rate(http_requests_total{service="checkout"}[5m])
              )
            ) > 0.05
          )
          and on (service)
          (
            sum by (service) (
              increase(http_requests_total{service="checkout"}[5m])
            ) >= 20
          )
        for: 5m
        labels:
          severity: warning
          team: commerce
        annotations:
          summary: "HTTP 5xx rate for {{ $labels.service }} exceeds 5%"
          description: "5xx rate exceeds 5% with at least 20 requests over 5 minutes. Check checkout dashboard and runbook."
```

`for: 5m` requires the condition to persist continuously before the alert transitions to firing. It reduces alerts from brief error spikes. Weigh this duration against the detection latency permitted by your SLO.

## Step 4 — Test Traffic Scenarios

Run the ratio query, request count query, and alert expression in the Prometheus UI or a test environment. Use the same 5-minute window across all three checks.

| 5-minute scenario | Total requests | 5xx requests | Ratio | Minimum 20-request guard | Expected outcome |
|---|---:|---:|---:|---|---|
| Normal, high traffic | 100 | 0 | 0% | Met | No alert |
| High errors at high traffic | 100 | 8 | 8% | Met | Alerts after condition holds for 5 minutes |
| Low requests, one error | 5 | 1 | 20% | Not met | Does not trigger error ratio alert |
| Very few requests, all errors | 2 | 2 | 100% | Not met | Does not trigger error ratio alert; complementary signal needed if this is a low-traffic service |
| Zero requests | 0 | 0 | Undefined | Not met | Not treated as 0% error rate; check availability or traffic demand signals |

For each scenario, verify:

1. Numerator and denominator filter accurately on `service`, status code, and the 5-minute window.
2. When traffic exists with no 5xx responses, the ratio query returns 0% instead of dropping the series.
3. When total requests are below 20, the alert expression returns no series for that service, even if the percentage is high.
4. When there are zero requests, `NaN`, empty results, or absent series are not interpreted as proof of service health.
5. When there are at least 20 requests and the ratio exceeds 5% continuously for the `for` duration, the rule transitions to firing.

If using `promtool`, save the rule in `alerts.yml` and write test fixtures in `low-traffic.test.yml`. At a minimum, the fixture needs two series groups: 200/500 counters producing an error rate above 5% with at least 20 requests; and counters incrementing by only 1–2 total requests with a high error percentage. Declare both cases under `alert_rule_test`; the first expects the alert firing after `for`, while the low-traffic case expects `exp_alerts: []`. Run:

```sh
promtool check rules alerts.yml
promtool test rules low-traffic.test.yml
```

If tests fail, check evaluation timestamps, sample counts within the `[5m]` window, input labels, and the `for` duration. Test data must have enough samples spaced at the scrape interval for `rate()` to compute.

## Step 5 — Properly Address Low-Traffic Service Risks

A minimum traffic guard stabilizes ratio alerts, but it also means a low-traffic service may never reach the 20-request threshold. Never rely on this rule alone to claim a low-traffic service is healthy.

Add complementary signals tailored to service behavior:

- Use blackbox probes or synthetic transactions to detect unreachable endpoints, even when no users are sending requests.
- For background jobs, monitor heartbeats, last successful run timestamps, or queue processing lag.
- If even a single error has high business impact, create a separate rule based on absolute error counts, critical transaction types, or error budget burn rate.
- If traffic drops unusually while demand is expected, track request volume or business heartbeats using time-of-day/day-of-week baselines.

Complementary rules should have distinct operational meaning and runbooks. When an error ratio alert fires, on-call needs to know which dashboard confirms impact scope, which logs/traces isolate root cause, and which mitigations are authorized.

## Completion Exercise

Execute on a test service or simulated data:

1. Replace `checkout` and `code` with your service's actual metric and label names.
2. Run total request, 5xx request, and error ratio queries; confirm identical scopes and windows.
3. Add the minimum 20 requests/5 minutes guard to the rule and explain why it is needed.
4. Test at least four scenarios: normal, high errors with sufficient traffic, high ratio with low traffic, and zero traffic.
5. Confirm the rule stays silent in the low-traffic scenario while probes or heartbeats still detect service unavailability when probed.
6. Document selected thresholds, rationale, each test outcome, and relevant runbook paths.

## Acceptance Criteria

- Queries use counters with `rate()`/`increase()`, filter 5xx accurately, and compute numerator/denominator over the same request set.
- Ratios are computed per service with controlled label cardinality.
- Zero-error periods display 0% when traffic exists; zero-traffic periods are identified as undefined or no data.
- Ratio alerts include minimum traffic conditions and appropriate hold durations.
- Tests prove high errors with sufficient traffic fire alerts, whereas low-traffic cases do not create noisy ratio alerts.
- Complementary signals and handling procedures exist for low-traffic or idle services.

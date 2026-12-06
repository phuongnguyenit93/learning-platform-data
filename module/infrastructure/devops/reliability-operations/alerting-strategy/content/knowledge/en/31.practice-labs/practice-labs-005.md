# Designing Multi-Window Burn-Rate Alerts

## Practice Objectives

In this lab, you will design an error-budget burn-rate alerting suite for the checkout API. Upon completion, you will be able to:

- Calculate burn rate from SLIs and SLOs, and convert burn-rate levels into the percentage of error budget consumed.
- Select long and short window pairs to detect fast incidents, sustained incidents, and slow degradation trends.
- Write Prometheus recording rules and alert rules that fire only when both windows exceed the threshold.
- Route alerts to the on-call team, group related alerts, and test behavior when errors start, persist, and recover.

## Context and Assumptions

You operate the checkout API. The availability SLO is set at **99.9% over a rolling 30-day window**. The SLI is request-based:

- Eligible requests are counted in the denominator.
- Requests failing due to service errors, upstream errors, or timeouts affecting users are counted in the error numerator.
- User input errors such as HTTP 4xx are only counted as errors if the product's SLI definition specifies so. Agree on the definition before writing queries.

Assume the system exposes a Prometheus counter named **http_requests_total** with labels **service** and **outcome**. The value **outcome="error"** represents error requests; total requests are counted across all outcome values. In the example, the error counter is initialized per service even when its value is 0 so queries do not lose time series before the first error occurs.

If your system's metric or label names differ, update them across all recording rules while keeping the meaning of numerator and denominator intact. Do not mix synthetic requests with user requests in the same SLI.

## Understanding and Calculating Burn Rate

For a 99.9% SLO:

- The allowed error ratio is **1 - 0.999 = 0.001**, or 0.1%.
- The 30-day error budget is 0.1% of total eligible requests.
- Burn rate indicates how many times faster than the allowed pace the system is consuming its error budget.

Formulas:

~~~text
error_ratio = error_requests / total_eligible_requests
allowed_error_ratio = 1 - SLO
burn_rate = error_ratio / allowed_error_ratio
budget_consumed = burn_rate × observation_duration / SLO_duration
burn_rate_target = target_budget_fraction × SLO_duration / long_window
error_ratio_threshold = burn_rate_target × allowed_error_ratio
~~~

For a 30-day SLO window, the SLO duration is 720 hours. For example, a 14.4x burn rate means the system is consuming its error budget 14.4 times faster than the allowed pace. If that rate lasts one hour, the system consumes roughly 2% of the entire SLO period's budget:

**14.4 × 1 hour / 720 hours = 0.02 = 2%**.

Time-based conversion assumes relatively stable traffic. For request-based SLOs with highly variable traffic, calculate actual budget consumed directly from failed request counts divided by the SLO period's request budget; do not infer real consumption solely from hours.

## Selecting Window Pairs

Each alert uses two windows:

- **Long window** measures accumulated impact and determines whether the incident is severe enough.
- **Short window** confirms errors are still occurring near the present moment. It prevents waking on-call responders for a past incident that has already ended.

The firing condition requires **both** the long window **and** the short window to exceed the same burn-rate threshold. One window exceeding the threshold alone is insufficient.

For a 30-day SLO, you can start with three tiers:

| Response tier | Planned budget consumption | Long / short window | Burn rate | Error ratio threshold for 99.9% SLO |
|---|---:|---:|---:|---:|
| Fast page | 2% in 1 hour | 1h / 5m | 14.4x | 1.44% |
| Sustained page | 5% in 6 hours | 6h / 30m | 6x | 0.6% |
| Slow trend ticket | 10% in 3 days | 3d / 6h | 1x | 0.1% |

Values are derived as follows:

- **2% × 720h / 1h = 14.4x**.
- **5% × 720h / 6h = 6x**.
- **10% × 720h / 72h = 1x**.

These are starting points for a 30-day SLO, not universal thresholds for every service. If the SLO window, criticality, traffic, or team response capacity changes, recalculate the thresholds. For calendar-month SLOs, period duration may differ from 720 hours.

## Practice 1: Create Recording Rules

Create a Prometheus rule file or add to an existing SLO rule group. The expressions below compute error ratios per service. **rate()** is applied to each counter before summing to handle counter resets properly.

~~~yaml
groups:
  - name: checkout-burn-rate-recording
    interval: 30s
    rules:
      - record: service:sli_error_ratio:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{service="checkout", outcome="error"}[5m])
          )
          /
          sum by (service) (
            rate(http_requests_total{service="checkout"}[5m])
          )

      - record: service:sli_error_ratio:rate30m
        expr: |
          sum by (service) (
            rate(http_requests_total{service="checkout", outcome="error"}[30m])
          )
          /
          sum by (service) (
            rate(http_requests_total{service="checkout"}[30m])
          )

      - record: service:sli_error_ratio:rate1h
        expr: |
          sum by (service) (
            rate(http_requests_total{service="checkout", outcome="error"}[1h])
          )
          /
          sum by (service) (
            rate(http_requests_total{service="checkout"}[1h])
          )

      - record: service:sli_error_ratio:rate6h
        expr: |
          sum by (service) (
            rate(http_requests_total{service="checkout", outcome="error"}[6h])
          )
          /
          sum by (service) (
            rate(http_requests_total{service="checkout"}[6h])
          )

      - record: service:sli_error_ratio:rate3d
        expr: |
          sum by (service) (
            rate(http_requests_total{service="checkout", outcome="error"}[3d])
          )
          /
          sum by (service) (
            rate(http_requests_total{service="checkout"}[3d])
          )
~~~

Verify the queries in Prometheus:

1. Graph **service:sli_error_ratio:rate5m** and confirm values fall between 0 and 1.
2. Compare the numerator with total requests over the same period to confirm the metric neither double-counts nor drops requests.
3. When there are no errors, confirm the error counter still exists with a rate of 0. If the error series does not exist until the first error, the recording rule may return no data instead of 0; initialize the metric series or add a 0 fallback matched by service label.
4. When there are no requests, the denominator is 0. Do not interpret that result as a 0 error ratio; maintain separate alerts for missing telemetry or zero traffic and define handling per service characteristics.

## Practice 2: Create Multi-Window Alert Rules

Add the following alert rule group to the same file or a file loaded by Prometheus. Each expression joins two recording rules using **and on (service)**, so the alert exists only when both windows for the same service exceed the threshold.

~~~yaml
  - name: checkout-burn-rate-alerts
    rules:
      - alert: CheckoutFastBurn
        expr: |
          (
            service:sli_error_ratio:rate1h{service="checkout"} > 0.0144
          )
          and on (service)
          (
            service:sli_error_ratio:rate5m{service="checkout"} > 0.0144
          )
        for: 2m
        labels:
          service: checkout
          team: checkout
          severity: page
        annotations:
          summary: "Checkout is consuming error budget rapidly"
          description: "Error ratio exceeds 1.44% on both 1h and 5m windows. Check user impact and start the checkout runbook."
          runbook: "checkout/availability-burn-rate"

      - alert: CheckoutSustainedBurn
        expr: |
          (
            service:sli_error_ratio:rate6h{service="checkout"} > 0.006
          )
          and on (service)
          (
            service:sli_error_ratio:rate30m{service="checkout"} > 0.006
          )
        for: 5m
        labels:
          service: checkout
          team: checkout
          severity: page
        annotations:
          summary: "Checkout has sustained error budget consumption"
          description: "Error ratio exceeds 0.6% on both 6h and 30m windows. Check trends and recent changes."
          runbook: "checkout/availability-burn-rate"

      - alert: CheckoutSlowBurn
        expr: |
          (
            service:sli_error_ratio:rate3d{service="checkout"} > 0.001
          )
          and on (service)
          (
            service:sli_error_ratio:rate6h{service="checkout"} > 0.001
          )
        for: 15m
        labels:
          service: checkout
          team: checkout
          severity: ticket
        annotations:
          summary: "Checkout is consuming error budget slowly but continuously"
          description: "Error ratio exceeds 0.1% on both 3d and 6h windows. Create investigation work before error budget degrades further."
          runbook: "checkout/availability-burn-rate"
~~~

The **for** durations above are examples for signal stabilization. Adjust them based on evaluation intervals, response times, and the team's on-call process. **for** does not replace the two windows: it requires an already-true expression to stay true for an additional duration before the alert transitions to firing.

In this example, recording rules and alert rules reside in two separate groups, allowing Prometheus to evaluate them independently; alerts may read recording samples from the prior cycle, adding roughly one evaluation cycle of delay. If sequential evaluation within the same cycle is required, place alert rules immediately after recording rules in the same group and preserve that order.

## Practice 3: Routing and Grouping

Route the two page tiers to the checkout on-call team and the ticket tier to the work queue. Example Alertmanager configuration:

~~~yaml
route:
  receiver: default
  group_by: [alertname, service, cluster]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 2h
  routes:
    - matchers:
        - service="checkout"
        - severity="page"
      receiver: checkout-oncall
    - matchers:
        - service="checkout"
        - severity="ticket"
      receiver: checkout-ticket

inhibit_rules:
  - source_matchers:
      - severity="page"
    target_matchers:
      - severity="ticket"
    equal: [service]
~~~

In this configuration, **group_by** groups alerts with the same name, service, and cluster so on-call receives a single incident group instead of scattered notifications. The inhibition rule temporarily suppresses tickets for the same service while a page is firing; the ticket can reappear once the page resolves if the ticket condition remains true. Only use inhibition when the page genuinely covers the same scope of impact; if alerts reflect independent failures, add distinguishing labels to **equal**.

Ensure **checkout-oncall**, **checkout-ticket**, and **default** receivers are declared in the **receivers** section of your Alertmanager config. Replace sample runbooks with your team's real runbook paths.

## Practice 4: Testing Behavior

Run syntax validation before loading rules:

~~~bash
promtool check rules alerting-rules.yml
amtool check-config alertmanager.yml
~~~

Then test in staging or with simulated time-series data. Do not inject intentional errors into production to test alerts. Use consistent request volume in the denominator when comparing error ratios.

| Scenario | Simulated data | Expected result |
|---|---|---|
| Normal | Steady 0.05% error ratio | No burn-rate alerts; ~0.5x burn rate |
| Fast burn | 3% error ratio sustained long enough for 1h window to cross threshold | **CheckoutFastBurn** fires when both 1h and 5m exceed 1.44% |
| Short spike | 50% error requests for 1 minute, rest of 1h window healthy | 5m window may cross threshold, but 1h remains below 1.44%; no page |
| Sustained burn | 0.8% error ratio sustained long enough for 6h window to cross threshold | **CheckoutSustainedBurn** fires when both 6h and 30m exceed 0.6% |
| Slow burn | 0.2% error ratio sustained long enough for 3d and 6h windows to cross threshold | **CheckoutSlowBurn** fires and creates a ticket |
| Recovery | Stop generating errors after alert has fired | Short window drops below threshold first; AND condition becomes false and alert resolves even while long window retains incident history |

Note that long windows require sufficient accumulated data. When errors first begin, 1h or 6h thresholds may not be crossed immediately even if the instantaneous error ratio is very high. Wait for the long window to reflect sufficient budget consumption or feed test data with appropriate history.

In every test, verify four points:

1. Recording rule values match independent calculations from error request counts and total requests.
2. Alerts fire only when both long and short windows exceed the exact thresholds.
3. Alerts carry **service**, **team**, and **severity** labels so Alertmanager routes to the right receiver and groups at the right scope.
4. When the signal recovers, the alert resolves; notifications include a summary, impact to check, and an accessible runbook link.

## Completing the Lab

Save the following evidence in your lab results:

- Service SLI and SLO definitions, including rules defining failed requests.
- Calculation table for the three burn-rate thresholds and rationale for long/short windows.
- Recording rules and alert rules validated by **promtool check rules**.
- Routing, grouping, and inhibition configuration validated by **amtool check-config**.
- Test results for normal, fast burn, short spike, slow burn, and recovery scenarios.
- Runbook linked from alerts specifying how to determine impact, inspect recent changes, isolate dependencies, mitigate errors, and update incident status.

You are done when you can explain why a brief spike does not qualify for paging, why a sustained lower error rate drains the error budget, and how two windows work together to alert the accountable team at the right time.

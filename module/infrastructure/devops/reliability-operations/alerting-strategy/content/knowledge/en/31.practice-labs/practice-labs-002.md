# Building an Alerting Strategy for an SLO-Backed Service

This practice lab belongs to the **DEVOPS_ALERTING_STRATEGY** module. You will design an alerting strategy for a simulated checkout service, starting from the reliability goals users need, translating them into SLIs/SLOs, building burn-rate and symptom alerts, routing them to the on-call team, writing a runbook, and testing the entire pipeline.

The goal is not an isolated set of alert rules. You need to prove that when users experience an incident, the system detects it early enough, alerts carry accurate scope, reach the right people, and lead to actions capable of restoring the service.

## 1. Lab context

You are responsible for the reliability of **checkout-api**, a service handling payment steps and order creation. The service runs in production across two regions, receives continuous traffic, and depends on a database, payment provider, and order event pipeline.

Initial assumptions:

| Attribute | Simulated value |
|---|---|
| Service | checkout-api |
| Environment | prod |
| Owner | payments-platform |
| Regions | ap-southeast-1, ap-southeast-2 |
| Availability SLO | 99.9% over a 30-day window |
| Error budget | 0.1% of valid requests |
| Alert evaluation | Every 30 seconds |
| Metrics | Prometheus |
| Notification | Alertmanager, paging, and team chat |
| Runbook | Checkout incident handling guide |

A request-based 99.9% SLO means at most 0.1% of eligible requests are allowed to be bad over a 30-day window. Because this is a request-based SLO, the error budget is the allowed ratio of failed requests, not an automatic conversion to downtime minutes. If the service receives 10 million requests in the period, the error budget corresponds to roughly 10,000 bad requests per the agreed SLI definition.

### Business objective

Users must be able to complete payment and receive order confirmation. An HTTP 200 on the payment intent creation endpoint does not prove the transaction completed; you must clearly define which outcomes count as good events.

In the lab, use simulated metrics:

- **http_requests_total**: counter for total requests.
- Labels include **service**, **environment**, **region**, **route**, **outcome**.
- **outcome="good"** for requests that complete according to contract.
- **outcome="bad"** for service-side errors, timeouts, or outcomes failing the contract.
- Client errors or valid user cancellations are classified according to the agreed SLI policy, not automatically counted as service failures.

Metric and label names are simulated for practice. In real implementations, verify application instrumentation and check label cardinality.

## 2. Step 1 — Write the SLI and SLO

Before writing PromQL, document the SLI definition in writing so product, service, and on-call teams share the same understanding.

**Availability SLI**:

good requests / eligible requests

Where:

- Eligible requests are requests within the production checkout scope that qualify for SLO calculation.
- Good requests are requests completed according to business contract within acceptable latency.
- Bad requests are requests failing due to the service or dependencies under the service's responsibility.
- Intentional cancellations or rejections due to invalid input are only excluded if explicitly specified by the SLI definition.

**SLO**:

- Target: 99.9% good requests.
- Window: rolling 30 days.
- Maximum target error ratio: 0.001.
- Error budget: 0.1% of eligible requests in the window.

Do not classify every HTTP 4xx as a bad event if it reflects valid client input errors. Conversely, if the system returns 200 without creating an order or drops a transaction, relying solely on status codes misrepresents service health. For business journeys, you may need an additional completion SLI from business events or transaction reconciliation.

### Documenting the SLI contract

| Component | Required answer |
|---|---|
| Measurement target | Eligible checkout requests in production |
| Good event | Request processed and returns contract-compliant outcome |
| Bad event | Service-side error, timeout, or incomplete outcome |
| Exclusion | Valid cancellations and explicitly defined input errors |
| Window | Rolling 30 days |
| Owner | Payments platform |
| Data source | Service-instrumented counters and business outcomes |

**Exercise:** rewrite the good/bad event definition for another service such as login, search, or order-history. If two people classify the same request differently, the SLI contract is not clear enough.

## 3. Step 2 — Create SLI queries in Prometheus

Error ratio over 5 minutes:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{
    service="checkout-api",
    environment="prod",
    outcome="bad"
  }[5m])
)
/
sum by (service, environment) (
  rate(http_requests_total{
    service="checkout-api",
    environment="prod"
  }[5m])
)
~~~

The good request ratio is one minus the error ratio if good and bad cover all eligible requests under the same definition. If unclassified states exist, handle them explicitly before using this complement.

Total request rate:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{
    service="checkout-api",
    environment="prod"
  }[5m])
)
~~~

Error ratio by region to detect localized failures:

~~~promql
sum by (service, environment, region) (
  rate(http_requests_total{
    service="checkout-api",
    environment="prod",
    outcome="bad"
  }[5m])
)
/
sum by (service, environment, region) (
  rate(http_requests_total{
    service="checkout-api",
    environment="prod"
  }[5m])
)
~~~

### Validating data before trusting the SLI

- Numerator and denominator must use the same service, environment, region, and request-type scope.
- A denominator of 0 does not mean the service is at 100%; division with no data is not proof of health.
- You can add a minimum traffic condition for ratio alerts, but you need synthetic monitoring to protect low-traffic periods.
- Check counter resets and scrape gaps; `rate()` needs enough samples in the range window.
- Do not use high-cardinality labels like user ID, order ID, or request ID.

**Exercise:** build a dashboard with error ratio, request rate, and breakdown by region. Confirm that service-wide aggregation does not mask a single region with a high error rate.

## 4. Step 3 — Calculate error budget and burn rate

For a 99.9% SLO:

- Allowed error ratio: 1 - 0.999 = 0.001.
- Burn rate = observed error ratio / allowed error ratio.
- Burn rate 1 means consuming the budget at the exact expected SLO rate.
- Burn rate 10 means consuming the budget 10 times faster than that rate.

For example, if the current error ratio is 1.44%:

0.0144 / 0.001 = 14.4x burn rate

If this rate persists for one hour, it consumes roughly 2% of the 30-day error budget (14.4 × 1 hour / 720 hours). This calculation assumes a steady error rate over that interval.

### Why use multiple windows?

The long window confirms significant budget consumption; the short window confirms the incident is still ongoing. Combining two windows avoids paging on a brief spike that already resolved while not waiting for the entire long window to fill before detecting an incident.

Two common practical tiers for a 30-day SLO window:

| Tier | Burn rate | Long window | Short window | Suggested action |
|---|---:|---:|---:|---|
| Fast burn | 14.4x | 1 hour | 5 minutes | Page on-call team |
| Sustained burn | 6x | 6 hours | 30 minutes | Page or create high-priority incident per on-call model |

At 14.4x for one hour, budget consumption is approximately 2%. At 6x for six hours, budget consumption is approximately 5%. These levels are common starting points; tune them based on SLO, traffic, response time, and the cost of false positives.

## 5. Step 4 — Create recording rules for burn rate

To avoid repeating long expressions in alert rules, create recording rules for error ratios across the required windows.

~~~yaml
groups:
  - name: checkout-slo-recording
    interval: 30s
    rules:
      - record: service:sli_error_ratio:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              service="checkout-api",
              environment="prod",
              outcome="bad"
            }[5m])
          )
          /
          sum by (service, environment) (
            rate(http_requests_total{
              service="checkout-api",
              environment="prod"
            }[5m])
          )

      - record: service:sli_error_ratio:rate1h
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              service="checkout-api",
              environment="prod",
              outcome="bad"
            }[1h])
          )
          /
          sum by (service, environment) (
            rate(http_requests_total{
              service="checkout-api",
              environment="prod"
            }[1h])
          )

      - record: service:sli_error_ratio:rate30m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              service="checkout-api",
              environment="prod",
              outcome="bad"
            }[30m])
          )
          /
          sum by (service, environment) (
            rate(http_requests_total{
              service="checkout-api",
              environment="prod"
            }[30m])
          )

      - record: service:sli_error_ratio:rate6h
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{
              service="checkout-api",
              environment="prod",
              outcome="bad"
            }[6h])
          )
          /
          sum by (service, environment) (
            rate(http_requests_total{
              service="checkout-api",
              environment="prod"
            }[6h])
          )
~~~

These rules assume sufficient requests and corresponding series. In production, check for zero denominators, disappearing metrics, and stale scrape data. You can create recording rules with a request-rate guard or handle missing data via separate alerts; do not coerce missing series to zero without understanding the semantics.

**Exercise:** run the recording rules against staging data, comparing the 5m, 30m, 1h, and 6h error ratios when generating a brief error burst followed by a sustained error burst.

## 6. Step 5 — Create burn-rate alerts

### Fast burn — page

~~~yaml
- alert: CheckoutSLOFastBurn
  expr: |
    (
      service:sli_error_ratio:rate1h{
        service="checkout-api",
        environment="prod"
      } > 14.4 * 0.001
    )
    and on (service, environment)
    (
      service:sli_error_ratio:rate5m{
        service="checkout-api",
        environment="prod"
      } > 14.4 * 0.001
    )
  for: 2m
  labels:
    service: checkout-api
    environment: prod
    severity: critical
    team: payments-platform
    slo: checkout-availability
  annotations:
    summary: "Checkout is consuming its error budget rapidly"
    description: >-
      Error ratio is above 14.4x burn rate on both 1h and 5m windows.
      Check affected regions, recent deployments and payment dependencies.
    runbook_url: "https://runbooks.example.invalid/checkout/slo-fast-burn"
~~~

### Sustained burn — prolonged warning

~~~yaml
- alert: CheckoutSLOSustainedBurn
  expr: |
    (
      service:sli_error_ratio:rate6h{
        service="checkout-api",
        environment="prod"
      } > 6 * 0.001
    )
    and on (service, environment)
    (
      service:sli_error_ratio:rate30m{
        service="checkout-api",
        environment="prod"
      } > 6 * 0.001
    )
  for: 5m
  labels:
    service: checkout-api
    environment: prod
    severity: warning
    team: payments-platform
    slo: checkout-availability
  annotations:
    summary: "Checkout has a sustained SLO burn"
    description: >-
      Error ratio is above 6x burn rate on both 6h and 30m windows.
      Review the error budget trend and plan mitigation.
    runbook_url: "https://runbooks.example.invalid/checkout/slo-sustained-burn"
~~~

The `for` parameter is the duration the condition must persist before the alert fires; it does not replace burn-rate windows. Fast burn may require a shorter `for` than sustained burn to reduce detection delay. The values in the examples must be verified against the evaluation interval and actual detection requirements.

The `.invalid` URL is only an illustrative placeholder. Replace it with a verified internal runbook URL before deployment.

### Analysis exercise

With a 99.9% SLO, determine the outcome for these scenarios:

| Error ratio | Burn rate | Interpretation |
|---:|---:|---|
| 0.05% | 0.5x | Consuming slower than budget pace |
| 0.1% | 1x | At exact budget pace |
| 0.6% | 6x | May trigger sustained burn if both windows are met |
| 1.44% | 14.4x | May trigger fast burn if both windows are met |
| 5% | 50x | Severe incident if traffic and samples are reliable |

Do not evaluate using only a single data point. Check both long and short windows, volume, and scope of impact.

## 7. Step 6 — Add symptom and telemetry alerts

Burn-rate alerts protect the overall SLO. Additional alerts are needed to isolate root causes.

### Latency p95

Assuming the application exports the histogram `http_request_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, environment, region) (
    rate(http_request_duration_seconds_bucket{
      service="checkout-api",
      environment="prod"
    }[5m])
  )
)
~~~

You can alert when p95 exceeds an agreed threshold with sufficient traffic. Do not use average latency instead of percentiles when tail latency affects user experience.

### Single region failing

~~~promql
(
  sum by (service, environment, region) (
    rate(http_requests_total{
      service="checkout-api",
      environment="prod",
      outcome="bad"
    }[5m])
  )
  /
  sum by (service, environment, region) (
    rate(http_requests_total{
      service="checkout-api",
      environment="prod"
    }[5m])
  )
) > 0.05
~~~

Add an appropriate minimum request rate condition for the region. If a region has low traffic, use an independent synthetic probe to still detect failures.

### Target unscrapeable

~~~promql
up{job="checkout-api", environment="prod"} == 0
~~~

If targets or series disappear completely, `up == 0` may return no result; consider an `absent_over_time` alert for expected target scope and verify service discovery.

### Synthetic checkout

Assuming a probe emits the gauge `checkout_synthetic_success` equal to 1 when the test journey completes and 0 when it fails:

~~~promql
avg_over_time(
  checkout_synthetic_success{
    environment="prod"
  }[10m]
) < 0.9
and
count_over_time(
  checkout_synthetic_success{
    environment="prod"
  }[10m]
) >= 5
~~~

Create a separate alert when the synthetic series disappears. Missing samples do not mean the probe succeeded. Synthetic tests must use safe accounts and test data without generating real payments.

## 8. Step 7 — Design alert labels and content

Each alert needs enough labels for routing and grouping:

| Label | Example | Purpose |
|---|---|---|
| service | checkout-api | Affected service |
| environment | prod | Separate production and non-production |
| severity | critical, warning | Response level |
| team | payments-platform | Owner and on-call schedule |
| region | ap-southeast-1 | Failure localization |
| slo | checkout-availability | Associated reliability target |

Do not include order ID, user ID, email, request ID, or trace ID in labels. These values have high cardinality or may be sensitive; use logs and traces for detailed investigation.

Annotations should answer:

- What is happening?
- What are the current value and threshold?
- What is the measurement window?
- Which users or regions may be affected?
- Which dashboard is filtered to the right scope?
- Which runbook guides the first action?

Example of a good summary: **Checkout SLO fast burn in ap-southeast-1**. Generic summaries like **Alert firing** do not help on-call responders prioritize.

## 9. Step 8 — Routing, grouping, and inhibition

Abbreviated Alertmanager configuration example:

~~~yaml
route:
  receiver: default-team
  group_by: [alertname, service, environment, team, region]
  group_wait: 10s
  group_interval: 2m
  repeat_interval: 30m
  routes:
    - matchers:
        - severity="critical"
        - environment="prod"
      receiver: payments-pager

    - matchers:
        - severity="warning"
      receiver: payments-chat

receivers:
  - name: default-team
  - name: payments-pager
    # Declare paging integration per deployment configuration.
  - name: payments-chat
    # Declare chat integration per deployment configuration.
~~~

This is an illustrative configuration. Production receivers require securely managed integrations, secrets, TLS, timeouts, and retry policies.

Choose `group_by` according to the scope that can be handled together. Keep `region` if two regions can fail independently and require separate action. `group_wait` controls the first notification, `group_interval` controls group updates, and `repeat_interval` repeats while the alert remains firing.

### Scoped inhibition

You can use `CheckoutRegionUnavailable` to inhibit certain child alerts with the same service, environment, and region if the parent alert accurately explains the cause. Do not inhibit all checkout alerts just because one region is down; independent failures in the remaining region must still be visible.

All inhibitions must have strict `equal` labels. Test both when the parent alert fires, resolves, and when two alerts do not share the same failure domain.

## 10. Step 9 — Write an on-call runbook

The runbook for `CheckoutSLOFastBurn` should include at a minimum:

1. **Verify:** inspect the SLI error ratio, burn rate across both 1h and 5m, request volume, and scrape status.
2. **Localize:** compare regions, routes, client versions, and start time.
3. **Check changes:** recent deployments, feature flags, configs, migrations, and dependency changes.
4. **Check dependencies:** database latency, connection pools, payment provider timeouts, queue backlogs, and callback lag.
5. **Mitigate:** roll back the release, toggle off the feature flag, shift traffic away from the failing region, or apply an approved degraded mode.
6. **Coordinate:** engage database, network, or payment provider owners if signals point to a dependency.
7. **Confirm recovery:** burn rate drops, error ratio stabilizes, synthetic checkout succeeds, and pending transactions are reconciled.
8. **Close incident:** record impact duration, affected requests/transactions, root cause, and follow-ups.

Do not replay payment transactions or shift traffic without checking idempotency, duplicate write risks, and provider limits. The runbook must state which actions require approval.

## 11. Step 10 — Test rules and the alerting pipeline

Use `promtool` to validate alert rule syntax and behavior; use `amtool check-config` to validate the Alertmanager configuration. These checks do not prove the provider delivered the notification to devices or that the on-call responder received it.

Recommended test matrix:

| Scenario | Data/stimulus | Expected result |
|---|---|---|
| Normal | Low error ratio, sufficient volume | Not firing |
| Fast burn | Error ratio above 1.44% over 1h and 5m | Critical alert fires after `for` duration |
| Short spike | 5m rises but 1h has not crossed threshold | No fast burn page |
| Sustained burn | Above 0.6% over 6h and 30m | Sustained alert fires |
| Low traffic | Few requests, fluctuating ratio | Volume guard or synthetic check protects properly |
| Region failure | One region has high error ratio | Alert preserves accurate `region` label |
| Missing metric | Target/series disappears | Telemetry alert triggers |
| Parent alert | Region unavailable alongside child alert | Inhibition applies only within the matching region |
| Receiver failure | Primary notification provider times out | Fallback path or delivery failure alert activates |
| Recovery | Error ratio returns to normal | Alert resolves, resolved notification sent |

### End-to-end verification

1. Generate a test alert with `service`, `environment`, `severity`, `team`, and `region`.
2. Verify Prometheus evaluates the rule and transitions states properly.
3. Verify Alertmanager receives the alert and routes it to the intended receiver.
4. Check grouping, inhibition, and notification templates.
5. Verify the provider accepts and the test device receives the notification.
6. Test responder acknowledges; record time from firing to acknowledgement.
7. Restore data, verify the alert resolves, and verify repeat notifications stop.

Only use staging, provider sandboxes, or limited canaries. Do not create real payment transactions for testing.

## 12. Step 11 — Evaluate strategy quality

After testing, evaluate:

| Metric | Review question |
|---|---|
| Detection latency | How long from SLI breach until the alert fires? |
| Notification latency | How long from alert firing until the provider sends? |
| Acknowledgement latency | Does on-call receive and acknowledge within the target time? |
| Precision | How many pages reflect actionable incidents? |
| Coverage | Do critical journeys and failure modes have signals? |
| Noise | Are there duplicate pages, misgrouped alerts, or alerts lacking context? |
| Recovery verification | Does the alert resolve only when the service genuinely recovers? |

Each issue found must have an owner, priority, due date, and closure evidence. Do not reduce page counts simply by raising thresholds or lengthening `for` if doing so delays detecting user-impacting incidents.

## 13. Lab deliverables

Complete the practice lab by producing the following outputs:

1. **SLO specification:** definitions of good/bad events, eligible requests, SLO target, and window.
2. **SLI dashboard:** error ratio, request volume, burn rate, latency, and breakdown by region.
3. **Recording rules:** 5m, 30m, 1h, and 6h windows.
4. **Alert rules:** fast burn, sustained burn, symptom alerts, and missing telemetry.
5. **Alertmanager config:** routes, receivers, grouping, timings, and inhibition.
6. **Runbook:** verification, localization, mitigation, escalation, and recovery verification.
7. **Test evidence:** `promtool` results, route tests, notification receipts, and acknowledgements.
8. **Review notes:** false positives, missing coverage, data limitations, and improvement actions.

## 14. Grading rubric

| Criterion | Max points |
|---|---:|
| SLI/SLO and error budget clearly defined | 20 |
| Multi-window burn-rate accurate and explainable | 20 |
| Symptom and missing telemetry alerts | 15 |
| Labels, routing, grouping, and inhibition | 15 |
| Runbook with clear actions and owners | 15 |
| Testing of firing, notification, acknowledgement, and resolve | 15 |
| **Total** | **100** |

Passing requires a total score of 80 or above with no critical defects in SLI/SLO, burn-rate, or notification path items. A syntactically valid rule without an owner or unable to reach on-call is not considered complete.

## 15. Self-assessment questions

1. Why cannot a request-based 99.9% SLO be automatically converted to 43.2 minutes of downtime?
2. What does a 14.4x burn rate mean for a 30-day error budget?
3. Why combine 1h and 5m windows instead of using only 5m?
4. When should synthetic checks be used instead of volume guards?
5. Why is HTTP 200 insufficient to prove a payment journey succeeded?
6. When should `region` be included in `group_by`?
7. Which alerts could inhibition suppress if configured too broadly?
8. What evidence proves the on-call responder actually received and acknowledged a notification?

## Conclusion

An SLO-backed alerting strategy begins with user outcomes, defines measurable SLIs, translates error budgets into burn-rate alerts, adds symptom and telemetry signals, and routes to the right owners with runbooks. The lab is only complete when rules are tested, notifications reach on-call responders, acknowledgements are recorded, and recovery is verified using service signals.

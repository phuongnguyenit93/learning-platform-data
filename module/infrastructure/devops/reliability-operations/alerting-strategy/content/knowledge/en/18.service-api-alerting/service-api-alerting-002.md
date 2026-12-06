# Alerting on Error Rates by Outcome Type and User Impact

In operational alerting strategy, an API error rate is only meaningful when we know which requests count as errors, what kind of errors they are, and how users are affected. A spike in `404` responses caused by users mistyping paths should not automatically page the on-call team the same way a `500` spike breaking checkout does. Conversely, a small error rate on login or payment APIs can be far more severe than a high rate on a low-priority endpoint.

This lesson belongs to the **Services and APIs** chapter of the `DEVOPS_ALERTING_STRATEGY` module — designing actionable operational alerts based on service health, SLOs, and user impact. The focus is on classifying request outcomes, computing error SLIs, choosing thresholds from error budgets, and turning signals into alerts with clear ownership and remediation steps.

After this lesson, you will be able to:

- Distinguish service-side failures from valid rejections or client-driven outcomes.
- Compute error rates by endpoint and outcome type without distorting the denominator.
- Choose thresholds based on SLOs, error budget burn rate, and request volume.
- Set alert severity according to impact, and reduce duplicate notifications using grouping and inhibition.
- Route alerts to the right on-call team, attach runbooks, and test the entire pipeline.

## 1. Accurately Defining a Failed Request

HTTP status codes are a useful signal, but they are not enough to determine whether a request failed the user. Outcomes need to be defined at the service level and classified consistently across applications, metrics, dashboards, and alert rules.

A small, stable set of `result` values might include:

| `result` | Common Examples | Initial Interpretation |
|---|---|---|
| `success` | HTTP 2xx; business operation completed | Request succeeded per API contract |
| `client_error` | HTTP 400, 401, 403, 404, 422 | Client sent invalid data or request; typically not counted as a service SLO error |
| `server_error` | HTTP 500, 501; internal processing failure | Service failed to complete the request |
| `timeout` | Deadline exceeded, HTTP 408 or 504 | Request did not finish within the committed time |
| `rate_limited` | HTTP 429 or gRPC `RESOURCE_EXHAUSTED` | Request was throttled; determine whether this is expected protection or valid users being blocked |
| `cancelled` | Client closed connection or cancelled request | Do not assume service failure by default without evidence the service caused the cancellation |

This is a sample convention, not a mandatory mapping for every system. Write your classification policy based on the API contract and service SLO. For instance, `401` due to an expired token may be expected; however, a sudden spike in `401` after a deployment may indicate an authentication bug. A `404` on a search endpoint may be normal, whereas rising `404`s on an internal endpoint after a route change may indicate a broken deployment. A `429` throttling an abusive client may be correct behavior; `429` blocking most valid users is an impact that warrants alerting.

For HTTP, you can start with these rules and adjust to business semantics:

- `5xx` is usually a server-side failure; classify timeouts separately if you want to track deadline overruns.
- `408` and `504` are typically classified as `timeout`.
- `429` is classified as `rate_limited`, rather than lumped with all `4xx`.
- Remaining `4xx` are typically `client_error`, though dashboards or anomaly alerts are still needed when rates spike after changes.
- Client aborts should only be counted as service failures when there is evidence such as the server closing the connection or exceeding the deadline.

For gRPC, normalize codes such as `DEADLINE_EXCEEDED`, `UNAVAILABLE`, `INTERNAL`, and `RESOURCE_EXHAUSTED` into the same equivalent outcome set. Never use raw exception strings or free-form error messages as metric labels.

Cause categories can be tracked with a separate dimension, such as `failure_source="application|dependency|gateway|unknown"`. Keep `result` as the final outcome seen by the caller; use `failure_source` to locate where the error originated. This avoids double-counting a single request as both `timeout` and `dependency_error` in the same denominator.

### Counting Final Outcomes vs. Internal Attempts

A request may be retried multiple times before returning a response. If the user receives a successful response after a retry, the request is a success from the user-experience perspective. Still, failed attempts matter because they add load, latency, and resource exhaustion risk.

Therefore, separate two signals:

1. **Request-level outcome:** the final result of one logical request from the client's perspective; used to calculate user-experience SLIs/SLOs.
2. **Attempt-level failure:** each call to a service or dependency; used to detect retry storms, flaky dependencies, and extra load.

Do not add retry attempts into the request-level denominator. Otherwise, the system may report a better-looking success rate than reality or distort the number of requests users actually sent.

## 2. Building an Error-Rate SLI with the Right Denominator

The basic error rate is computed as:

\[
\text{Error rate} = \frac{\text{Number of eligible error events}}{\text{Total number of eligible request events}}
\]

The critical phrase is **eligible**. The denominator must represent the traffic the SLO commits to serving. Typically, internal health checks, scrape endpoints, non-representative test traffic, and client-cancelled requests should be excluded if the SLO policy omits them. Never exclude an error type merely to make the rate look lower.

For example, a counter metric might use bounded labels such as `service`, `route`, `result`, and `slo_eligible`:

```text
api_requests_total{
  service="checkout",
  route="POST /orders",
  result="server_error",
  slo_eligible="true"
}
```

`route` must be a stable route template or operation name, such as `GET /orders/{id}`. Never put raw URLs with order IDs, `user_id`, email, request ID, IP, query strings, or exception text into metric labels. Those values drive rapid cardinality growth, consume memory, and risk leaking sensitive data. When investigating a specific request, use access-controlled logs or traces.

The PromQL example below computes the 5-minute rate of `server_error` and `timeout` per service and route, assuming the metric normalizes outcomes and `slo_eligible="true"` matches the SLO policy:

```promql
sum by (service, route) (
  rate(api_requests_total{
    slo_eligible="true",
    result=~"server_error|timeout"
  }[5m])
)
/
clamp_min(
  sum by (service, route) (
    rate(api_requests_total{slo_eligible="true"}[5m])
  ),
  1e-9
)
```

`rate()` converts the counter to requests per second; both numerator and denominator use the same window and label grouping. `clamp_min()` prevents division by zero when there is no traffic. It does not replace a minimum request-volume condition: a tiny denominator can still produce wildly fluctuating ratios.

To inspect each outcome type, break down request counts by `result` on dashboards. You can build separate panels for `client_error`, `rate_limited`, `server_error`, and `timeout`; the SLO policy dictates which groups count as error events. Do not lump all `4xx` into the numerator if most are valid rejections of client input errors.

## 3. Choosing Thresholds from SLO, Traffic, and Error Budget Burn Rate

A static threshold like "page if errors exceed 1%" may work for one API and be overly noisy or too slow for another. Start from the SLO:

- A 99.9% success SLO allows at most a 0.1% error event ratio over the evaluation window.
- **Error budget** is the allowed failure portion: `1 - SLO target`.
- **Burn rate** is the observed error ratio divided by the allowed error ratio. A 10x burn rate means the service is consuming its error budget 10 times faster than the SLO pace.

For example, with a 99.9% SLO, a 2% error ratio equals a 20x burn rate in the measured window. This warrants prompt investigation if the window is representative and request volume is sufficient. These numbers only illustrate the math; real thresholds must reflect the SLO period, API criticality, traffic, and the response time the on-call team needs.

A practical policy typically combines:

1. **Error ratio:** measures the fraction of failed requests in a short window.
2. **Minimum request volume:** avoids paging on one error out of a few requests.
3. **Sustained duration:** uses `for` to filter brief spikes, without setting it so long that it hides major incidents.
4. **Multi-window burn rate:** checks both short and long windows to distinguish fast-rising incidents from prolonged degradation.
5. **Impact signals:** considers critical routes, deployment regions, failed requests per second, latency, and dependency health.

At low traffic, percentages easily jump from 0% to 100%. In those cases, add synthetic checks or probes for critical flows, meaningful absolute error count thresholds, or longer windows. Never lower the minimum volume condition just to force every endpoint to alert under the same formula.

### Prometheus Alert Rule Example

The following rule illustrates an alert when the rate of `server_error` and `timeout` exceeds 2% over 5 minutes while at least 100 eligible requests occur in that window:

```yaml
groups:
  - name: api-error-rate
    rules:
      - alert: ApiServerErrorRateHigh
        expr: |
          (
            sum by (service, route) (
              rate(api_requests_total{
                slo_eligible="true",
                result=~"server_error|timeout"
              }[5m])
            )
            /
            clamp_min(
              sum by (service, route) (
                rate(api_requests_total{slo_eligible="true"}[5m])
              ),
              1e-9
            )
          ) > 0.02
          and on (service, route)
          sum by (service, route) (
            increase(api_requests_total{slo_eligible="true"}[5m])
          ) >= 100
        for: 5m
        labels:
          severity: page
          team: payments
          category: api-error
        annotations:
          summary: "High API error rate: {{ $labels.service }} {{ $labels.route }}"
          description: "Server error/timeout rate exceeded 2% over 5 minutes. Check dashboard, impact scope, and runbook."
          runbook_url: "https://docs.example.com/runbooks/api-error-rate"
```

In this example, `2%`, `100 requests`, `5m`, and `severity: page` are illustrative starting values, not production defaults. Replace them with thresholds agreed upon from SLOs and operational data, and replace the sample URL with a real runbook. If `rate_limited` counts as an SLO error, add it to the `result` set after confirming policy.

Do not rely on a single aggregate rule alone. You can define separate rules for timeouts, server errors, and rate limits so the responder knows which outcome is rising. At the same time, keep an overall SLO burn-rate alert to catch combined impact, even when multiple smaller error groups add up to exhaust the error budget.

## 4. Mapping Alert Severity to User Impact

Error rate is only one part of severity. When assessing impact, answer these questions:

- Are the failing requests part of critical flows such as login, ordering, payment, or primary data reads?
- How many requests are failing per second, and for how long?
- Are errors occurring on one route, one region, one version, or the entire service?
- Do client retries succeed, or do users still see failures or latency exceeding commitments?
- Are there accompanying signals such as rising p95/p99 latency, queue backlog, saturation, or unavailable dependencies?

Do not infer the number of affected users directly from failed request counts: one user may send many requests, and one request may serve multiple actions. If user counts need to be estimated, use dedicated aggregated measurements with bounded cardinality and personal data protections.

An initial triage matrix:

| Handling Level | When to Use | Expected Action |
|---|---|---|
| Page / wake on-call | Critical flow failing; high burn rate; many valid requests rejected; or spreading incident | On-call acknowledges, assesses impact, and starts the runbook immediately |
| Warning / ticket | Controlled error-rate increase, slow burn rate, localized impact, or worsening trend | Owning team investigates during business hours or per internal SLA |
| Dashboard / monitor | Normal client errors, minor errors within policy, or signals not needing immediate action | Monitor trends and use when investigating changes |

For example, rising `500`s on `POST /payments` may require a page even if they represent a small share of traffic because it is a core transaction flow. Rising `404`s on a search endpoint may only belong on a dashboard if consistent with user behavior. Yet if `404`s appear across all routes right after a deploy, escalate the alert because API gateway or routing may be misconfigured.

## 5. Reducing Noise with Grouping and Inhibition

When a service has an incident, multiple routes or rules may fire simultaneously. If each alert produces a separate notification, the responder struggles to see the underlying event.

**Grouping** combines related alerts into a single notification group. Choose grouping labels that reflect the same incident, such as `cluster`, `service`, `alertname`, and `severity`. If you group by `route`, a single incident may create many groups; only include this label when responders genuinely need separate alerts per route. Never group by request ID, user ID, or high-cardinality labels.

Alertmanager configuration example:

```yaml
route:
  receiver: platform-default
  group_by: [cluster, service, alertname, severity]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - team="payments"
        - severity="page"
      receiver: payments-oncall
    - matchers:
        - severity="warning"
      receiver: devops-triage
```

`group_wait`, `group_interval`, and `repeat_interval` should match urgency and team notification workflows. Do not set long wait times on page alerts if doing so delays incident response.

**Inhibition** suppresses a lower-severity alert from notifying when a higher-severity alert already describes the same incident. For example, when `ApiSloFastBurn` is paging for the same service and SLO, you can suppress the corresponding `ApiErrorRateWarning`:

```yaml
inhibit_rules:
  - source_matchers:
      - alertname="ApiSloFastBurn"
      - severity="page"
    target_matchers:
      - alertname="ApiErrorRateWarning"
      - severity="warning"
    equal: [cluster, service, slo]
```

Labels in `equal` must be present and carry the same meaning on both alerts. Inhibition rules must be narrow enough to suppress only lower-severity notifications in the same scope. Never write a rule like "every page alert suppresses all warnings in the entire cluster," because a warning about another dependency or service may be an independent incident. Grouping only bundles notifications; inhibition is what suppresses target alerts when conditions match.

For planned maintenance, use time-bounded silences with an owner and a specific reason. Silences are not a substitute for fixing bad thresholds or labels.

## 6. Routing Alerts to the Right On-Call Team

Alert rules should attach stable operational labels, minimally including:

- `team`: the team owning the service or component to act on it.
- `severity`: agreed response level, such as `page` or `warning`.
- `service`: canonical service name in the observability system.
- `cluster` or `region`: affected deployment scope.
- `category` or `slo`: signal grouping for accurate grouping and inhibition.

Alertmanager uses these labels to select receivers. Check route ordering, the default receiver, and behavior when the `team` label is missing. Page alerts must reach the active on-call schedule; warning alerts can go to a triage channel or ticketing system. An alert without a clear owner or receiver is usually unactionable.

Each alert should have a short `summary`, a `description` stating the firing condition and impact, plus links to dashboards and runbooks. The content must help the responder quickly answer: which service, which route, which region, which outcome type, what rate and window, who owns it, and what the first step is.

## 7. Writing Runbooks for Error-Rate Alerts

A runbook should be specific enough for the responder to start troubleshooting even before knowing the root cause. For an API error-rate alert, you can organize it in this order:

1. **Confirm the signal:** open the linked dashboard; verify error rate, request count, measurement window, and start time. Confirm the alert is not merely due to very low traffic or missing metrics.
2. **Scope the impact:** break down by `result`, route, region, version, and `failure_source`. Compare against latency, saturation, queues, and dependencies.
3. **Check recent changes:** inspect recent deploys, gateway config, feature flags, secrets, quotas, and dependency changes near the start time.
4. **Mitigate impact:** follow service procedures to consider rollback, disabling a feature flag, shifting traffic, restoring a dependency, or adjusting quotas. Only perform documented actions whose impact is understood.
5. **Verify recovery:** observe error rate and burn rate across sufficient windows; confirm requests are succeeding again without secondary errors.
6. **Document:** update the timeline, impact scope, confirmed root cause, mitigation actions, and post-incident follow-ups.

The runbook must specify escalation contacts or teams when initial steps do not resolve the issue. Links must have appropriate permissions and be checked periodically; a URL that exists but cannot be opened by the on-call engineer is an unusable runbook.

## 8. Testing the Entire Alerting Pipeline

Testing the PromQL expression only verifies part of the chain. An alert can evaluate accurately and still fail due to wrong routing, broken receivers, outdated on-call schedules, or missing runbooks.

Test layer by layer:

1. **Metrics and classification:** generate or replay sample data for `success`, `client_error`, `server_error`, `timeout`, and `rate_limited`; confirm each request receives exactly one final outcome and the SLO denominator matches policy.
2. **Alert rules:** use Prometheus unit testing (`promtool test rules`) to verify the alert fires above threshold, does not fire below threshold or under insufficient volume, and carries the right labels/annotations.
3. **Grouping and inhibition:** emit sample alerts for the same service to confirm they group properly; emit a page/warning pair to confirm only the matching-scope warning is inhibited.
4. **Routing:** test combinations of `team`, `severity`, `service`, and the default route; confirm alerts reach the intended receiver. Also test missing or mismatched labels.
5. **Notification channels:** send test notifications through staging or test integrations; verify responders receive them, content is clear, and dashboard/runbook links open.
6. **Response drills:** have on-call engineers walk through acknowledgment, triage, escalation, and closing the alert; record any delays or missing information.

After changing metrics, thresholds, labels, or receivers, re-run the affected tests. Never inject error load into production just to test paging unless your organization has a controlled game-day process.

## 9. Common Design Mistakes

- **Lumping all `4xx` into service errors:** makes alerts overly sensitive to bad input and normal client behavior. Classify `client_error` separately and monitor spikes in context.
- **Looking only at percentages:** one error out of one request becomes 100%. Add minimum request volume or synthetic signals for low-traffic routes.
- **Looking only at absolute error counts:** higher error counts may simply reflect higher traffic. Track both rates and counts to understand scale.
- **Counting retries as new requests in the SLI:** distorts the denominator and masks final user experience. Separate request-level outcomes from attempt-level failures.
- **Using one threshold for all routes:** ignores differing criticality across flows. Tie thresholds to SLOs and impact.
- **Missing owner or runbook:** an alert may fire while nobody knows what to do. Enforce routing labels and remediation links.
- **Overly broad inhibition:** hides independent alerts. Only inhibit when scope labels prove both alerts belong to the same incident.
- **Skipping end-to-end notification checks:** rules may be valid while notifications never reach on-call. Test from metric to responder.

## 10. Pre-Production Checklist

- [ ] Clear definition of which outcomes are SLO errors and which are monitor-only.
- [ ] Numerator and denominator share request scope, window, and do not miscount retries.
- [ ] Metric labels have low cardinality and contain no identifiers or free-form strings.
- [ ] Thresholds are grounded in SLOs, burn rate, request volume, and route criticality.
- [ ] Dedicated handling exists for low traffic and missing metric data.
- [ ] Alert carries severity, team, service, scope, summary, dashboard, and runbook.
- [ ] Grouping bundles the same incident cleanly; inhibition only hides corresponding lower-severity alerts.
- [ ] Routes and receivers have been tested, including missing-label cases.
- [ ] End-to-end path from alert rule to on-call responder has been tested.
- [ ] Runbook covers verification, scoping, mitigation, recovery validation, and escalation.

A good error-rate alert tells the responder **what is broken, who is affected, how urgent it is, and what to do next**. When request outcomes are classified consistently, thresholds align with SLOs, and the notification pipeline is tested, alerts become actionable operational signals instead of noisy numbers.

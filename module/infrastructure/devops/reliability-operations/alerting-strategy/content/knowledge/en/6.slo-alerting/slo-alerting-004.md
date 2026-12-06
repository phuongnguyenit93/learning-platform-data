# Determining Error Budget Burn Rate

A service may be generating errors, yet the urgency does not depend solely on the absolute error count. You need to know how rapidly errors are consuming the allowed reliability budget and how the SLO will be affected if the trend continues. **Burn rate** normalizes the current error ratio against the error ratio permitted by the SLO, enabling operations teams to tell whether an incident is consuming the error budget quickly or slowly and choose the right level of response.

In the **DEVOPS_ALERTING_STRATEGY** module, burn rate is a key foundation for designing SLO-based alerts. It connects service health signals to user impact, helping determine when to page on-call and when a ticket or monitoring suffices. To use it properly, teams must define SLIs accurately, establish the error budget, calculate bad-event ratios consistently, and select appropriate evaluation windows.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how SLIs, SLOs, and error budgets relate to burn rate.
2. Calculate burn rate from the bad-event ratio and the allowed error ratio.
3. Estimate error budget consumption rate over a time window.
4. Design multi-window, multi-burn-rate alerts to balance speed and reliability.
5. Recognize distortions caused by SLI definitions, low traffic, no-data, retries, or inconsistent event classification.
6. Test burn-rate alerts and link outcomes to operational actions.

## 1. SLIs, SLOs, and Error Budgets

Burn rate is meaningful only once SLIs and SLOs are clearly defined.

- **SLI (Service Level Indicator):** a quantitative measure of an aspect of service quality users care about, such as the ratio of valid requests completing successfully or transactions completing within target time.
- **SLO (Service Level Objective):** a target set for an SLI over an evaluation window, such as 99.9% of valid requests succeeding over 30 days.
- **Error budget:** the permitted shortfall in SLI achievement under the SLO. With a 99.9% SLO, the allowed error ratio is 0.1% over the evaluation window.

If the SLI measures the good-event ratio, we have:

\[
\text{Allowed error ratio} = 1 - \text{SLO}
\]

For a 99.9% SLO:

\[
1 - 0.999 = 0.001 = 0.1\%
\]

If there are 1,000,000 valid requests in the SLO window, the corresponding error budget is 1,000 failed requests. This example illustrates a request-based SLO; for SLIs based on time, sessions, or transactions, the budget unit follows how that SLI counts good and bad events.

The SLO must specify which requests are counted, what constitutes success or failure, and which cases are excluded from measurement. If dashboards and alert rules use two different definitions, the calculated burn rate may fail to reflect the actual budget the team manages.

## 2. What Is Burn Rate?

**Burn rate** is the ratio between the observed bad-event ratio and the allowed error ratio under the SLO:

\[
\text{Burn rate} = \frac{\text{Observed error ratio}}{\text{Allowed error ratio}}
\]

Because burn rate is normalized to the SLO, it can be interpreted as follows:

| Burn Rate | Interpretation |
|---:|---|
| `0` | No bad events recorded in the measurement window |
| `0.5` | Error rate is half the allowed level |
| `1` | Consuming error budget at the exact allowed rate that exhausts the budget at the end of the SLO window if sustained |
| `2` | Consumption speed is double the allowed level |
| `14.4` | Consumption speed is 14.4 times the allowed level; budget can deplete rapidly if the trend continues |

A burn rate of 1 does not mean the service has zero errors. It means the error rate exactly equals the rate allowed by the SLO. A burn rate greater than 1 indicates the budget is being consumed faster than planned.

### Burn Rate Calculation Example

Suppose the SLO is 99.9%, making the allowed error ratio 0.1%. In a recent measurement window, 1.44% of valid requests failed.

\[
\text{Burn rate} = \frac{1.44\%}{0.1\%} = 14.4
\]

The current error ratio is 14.4 times higher than the allowed error ratio. This signals rapid budget consumption and may warrant paging if data is reliable, impact scope is significant, and the service's response policy classifies this level as urgent.

Burn rate does not directly tell you the root cause. It indicates the speed of degradation relative to the SLO; on-call engineers still need dashboards, logs, traces, and runbooks to locate the failing component.

## 3. Calculating Error Budget Consumed

For request- or event-based SLOs, the consumed fraction of budget can be calculated directly by dividing observed bad events by the maximum allowed errors across that same set of events:

\[
\text{Budget consumed} = \frac{\text{Observed bad events}}{\text{Eligible events} \times \text{Allowed error ratio}}
\]

Example: there are 200,000 valid requests in a reporting interval, and the SLO allows 0.1% errors, so the corresponding allowed errors equal 200. If 80 failed requests are recorded:

\[
\frac{80}{200000 \times 0.001} = 0.4 = 40\%
\]

Within this 200,000-request set, observed errors equal 40% of the error allowance for that request set itself. To determine the fraction of error budget consumed across the entire SLO window, use total eligible events for the full window as the baseline. This is an event-count calculation; use the exact SLI denominator and SLO window.

With a roughly constant burn rate and relatively steady traffic, you can estimate time-based budget consumption:

\[
\text{Budget consumed fraction} \approx \text{Burn rate} \times \frac{\text{Elapsed time}}{\text{SLO window}}
\]

Example for a 30-day SLO with a burn rate of 14.4 sustained for 1 hour:

\[
14.4 \times \frac{1}{30 \times 24} = 0.02 = 2\%
\]

If this pace continues, the service consumes about 2% of its error budget in one hour. The time-based approximation assumes relatively uniform traffic distribution. For request-based SLOs where traffic fluctuates sharply by hour or day, calculate actual bad events over total event budget instead of extrapolating solely by time.

## 4. Choosing Burn-Rate Thresholds by Urgency

Burn-rate thresholds should answer: if this error pace continues, how much error budget will be consumed before operations can respond? Thresholds must align with the SLO window, response targets, traffic, and user impact.

For a 30-day SLO, illustrative tiers commonly used to build a multi-level policy include:

| Tier | Burn Rate | Long Window | Short Window | Approximate Budget Consumed if Sustained Over Long Window |
|---|---:|---:|---:|---:|
| Fast burn | `14.4` | `1h` | `5m` | `2%` in 1 hour |
| Medium burn | `6` | `6h` | `30m` | `5%` in 6 hours |
| Slow burn | `1` | `3d` | `6h` | `10%` in 3 days |

These threshold and window pairs are reference examples for a 30-day SLO. With a different SLO window, corresponding budget consumption changes. Organizations must choose policies based on actual response times and acceptable budget loss before paging or creating tickets.

Fast burn typically requires paging because the budget is depleting very rapidly. Medium burn may also warrant paging during on-call hours or per service policy. Slow burn usually fits lower-urgency alerts, tickets, or trend reviews, unless the feature has special requirements.

Severity should never be decided from a single number alone. Also consider affected user count, critical functions, region, traffic, and actionability. A high burn rate across a few test requests may just need verification; a critical bug in a checkout journey may require urgent handling even with a small request count.

## 5. Multi-Window, Multi-Burn-Rate Alerting

A long window helps confirm a meaningful error trend, yet can remain above threshold for a while after an incident is resolved because historical error data still sits inside the window. A short window reacts swiftly to recent changes, yet fluctuates easily under low traffic or brief transient errors.

**Multi-window, multi-burn-rate alerting** combines two windows for the same burn-rate tier:

- The long window confirms the budget consumption rate is sustained enough.
- The short window confirms the condition is still active near evaluation time.
- A page triggers only when both conditions breach simultaneously (AND logic), reducing lingering alerts after recovery.

For example, for fast burn, a rule might require both the 5-minute and 1-hour burn rates to exceed 14.4. If the 1-hour window remains high while the 5-minute window has returned to normal, the incident has likely ended; the rule no longer needs to emit new pages for a recovered state.

For slow burn, the long/short pair might be 3 days and 6 hours. The long window preserves visibility into prolonged budget-burn trends; the short window verifies that the current state still has issues.

## 6. PromQL Examples for Burn Rate

Suppose the system has metric `checkout_requests_total`, where label `result="bad"` marks valid requests failing the SLI and `result="good"` marks requests passing the SLI. The SLO is 99.9%, so the allowed error ratio is 0.001.

Error ratio over 5 minutes:

```promql
sum(rate(checkout_requests_total{environment="production", result="bad"}[5m]))
/
sum(rate(checkout_requests_total{environment="production"}[5m]))
```

Burn rate over 5 minutes:

```promql
(
  sum(rate(checkout_requests_total{environment="production", result="bad"}[5m]))
  /
  sum(rate(checkout_requests_total{environment="production"}[5m]))
) / 0.001
```

Recording rules can standardize expressions so multiple alert rules share a single definition:

```yaml
groups:
  - name: checkout-slo-recording
    interval: 30s
    rules:
      - record: checkout:error_ratio:rate5m
        expr: |
          sum(rate(checkout_requests_total{environment="production", result="bad"}[5m]))
          /
          sum(rate(checkout_requests_total{environment="production"}[5m]))
      - record: checkout:error_ratio:rate1h
        expr: |
          sum(rate(checkout_requests_total{environment="production", result="bad"}[1h]))
          /
          sum(rate(checkout_requests_total{environment="production"}[1h]))
```

Illustrative fast-burn alert rule:

```yaml
groups:
  - name: checkout-slo-alerts
    rules:
      - alert: CheckoutSLOFastBurn
        expr: |
          (checkout:error_ratio:rate5m > 14.4 * 0.001)
          and
          (checkout:error_ratio:rate1h > 14.4 * 0.001)
        labels:
          severity: page
          team: commerce-platform
          service: checkout
        annotations:
          summary: "Checkout is burning error budget at a high rate"
          description: "Burn rate exceeded 14.4 on both 5-minute and 1-hour windows"
          runbook: "<checkout-slo-runbook-reference>"
```

These examples assume the `result` label accurately classifies SLI requests, the denominator excludes out-of-scope traffic, and both recording rules return matching label sets so `and` pairs time series properly. Missing samples or zero denominators must be handled; never let no-data be mistaken for a zero error ratio. The `0.001` threshold must come from the actual SLO and not be left hardcoded if the SLO changes.

## 7. Handling Low Traffic and Missing Signals

Burn rate can spike sharply when only a few requests fail in a short window. For example, one error out of two requests yields a 50% error ratio, which is not necessarily a widespread outage. For low-traffic services, add other conditions or signals:

- Minimum request count so the ratio within the window is meaningful.
- Absolute error counts or failed business transaction counts.
- Periodic synthetic checks to confirm user journeys from the user's perspective.
- Segmentation by feature or region if a subset of users can be affected separately.
- No-data alerts to detect when exporters or collection pipelines have stopped.

Minimum traffic conditions must be chosen carefully. Setting them too high can mask errors affecting a small user segment or a low-volume but critical feature. Synthetic checks and business signals can provide corroborating evidence when real requests are sparse.

If there are zero requests in a window, you cannot conclude the service is completely healthy just from an undefined error ratio. Distinguish genuine lack of demand from data loss, routing failures, or unreachable endpoints.

## 8. Burn Rate Across Different SLI Types

Burn rate depends on how the SLI defines good and bad events:

- **Availability:** bad events are valid requests failing per the SLI definition.
- **Latency:** bad events are valid requests exceeding the committed time threshold.
- **Correctness:** bad events are inaccurate results or transactions failing business invariants.
- **Freshness:** bad events can be records or jobs not processed within the time limit.

Do not lump SLIs with different meanings into a single error ratio if counting methods or impact levels differ. For instance, 5xx requests and 200 responses with incomplete payments are two distinct failure modes; both may need reflection in a checkout-experience SLO, but you must define how to avoid double-counting the same transaction.

For time-based SLIs, clearly define the measurement unit—minutes, intervals, or check counts. For event-based SLIs, handle retries and duplicates. The burn-rate formula remains observed error ratio divided by allowed error ratio, but numerator, denominator, and units must adhere to the SLI contract.

## 9. From Burn Rate to Operational Action

Burn rate helps determine urgency, yet alerts are only useful with clear recipients and actions. A response policy might differentiate:

| Situation | Suggested Response |
|---|---|
| Fast burn across short and long windows | Page on-call; check user impact, SLO dashboard, and runbook |
| Sustained medium burn | Page or notify per service policy; identify root cause and plan to reduce budget burn rate |
| Slow burn over multiple days | Create a ticket or review during business hours; prioritize reliability improvements |
| High burn rate with very low traffic | Inspect denominator, synthetic checks, and user scope before concluding |
| No-data or stale metrics | Investigate collection pipeline; do not treat as healthy SLO status |

When paged, the on-call engineer should inspect:

1. Related SLI and SLO, evaluation windows, and budget consumed.
2. Burn rate across short and long windows, plus counted requests or events.
3. Breakdown by region, version, operation, and dependency.
4. Start time, most recent deployment, and configuration changes.
5. Runbook, approved mitigations, and escalation criteria.

After resolution, the team should record whether the threshold detected the issue early enough, whether windows were too sensitive or too slow, and whether routing reached the right team. If burn rate stays elevated without action, review SLO policy and remediation capacity rather than simply raising thresholds to cut page volume.

## 10. Testing Burn-Rate Alerts

Before promoting rules to production, verify:

1. SLO and allowed error ratio are calculated accurately, sharing definitions with dashboards and reports.
2. Good data, error data, retries, and duplicates are classified accurately in the SLI.
3. Burn rates at 1, below 1, and above threshold produce expected outcomes.
4. When both short and long windows exceed threshold, pages fire; when only one exceeds, behavior matches design.
5. When the short window recovers while the long window stays elevated, alerts do not create unnecessary new notifications.
6. Low traffic, zero denominator, no-data, and stopped exporters are handled separately.
7. `service`, `team`, `environment`, and `severity` labels route to the right on-call team.
8. Notification payloads link to valid SLO dashboards and runbooks.
9. Grouping and inhibition do not suppress an independent impact.
10. The entire path from signal to recipient is tested and detection time is measured.

Simulate failure scenarios in test environments or use controlled data replay. Never intentionally trigger errors in production just to test rules without an approved test plan and accountable owner.

## 11. Burn-Rate Alert Design Checklist

For each SLO, verify:

- The SLI accurately reflects user outcomes and defines eligible events.
- Error budget is computed from the right SLO and evaluation window.
- Burn rate is normalized by the allowed error ratio.
- Thresholds align with acceptable budget consumption ratios and desired response times.
- Short and long windows have clear roles without useless overlap.
- Low traffic and no-data are never misinterpreted as healthy states.
- Owner, route, severity, dashboard, and runbook are declared.
- Grouping, inhibition, and escalation have been tested.
- Post-incident review and evidence-based threshold tuning processes exist.

## Conclusion

Burn rate indicates how many times faster errors are consuming the error budget compared to the rate permitted by the SLO. By combining burn-rate thresholds with short and long windows, operations teams can catch both fast budget-burning incidents and prolonged degradation trends. Results are trustworthy only when SLIs are defined consistently, data has high quality, low traffic and no-data are handled properly, and every alert has a clear owner and action. This turns SLOs from passive reporting numbers into a foundation for prioritizing and coordinating operational response.

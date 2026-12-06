# Distinguishing Instantaneous Breaches from Error Budget Consumption

An API can return 5xx errors for a few minutes and then recover on its own. Another service might run just slightly slower for many hours, yet the total number of affected requests accumulates steadily and threatens the monthly reliability target. Looking only at an instantaneous threshold can cause the on-call team to overreact to brief fluctuations or miss a silent degradation. Looking only at the error budget at the end of the period means operators may discover they failed only after the impact has already occurred.

SLO-based alert design needs to distinguish two questions:

- **Is the service experiencing severe symptoms right now?** This asks about state over a short window, such as the 5xx error rate or latency exceeding a threshold over five minutes.
- **How fast is the service consuming its error budget compared to plan?** This asks about the rate of error accumulation within the SLO window, accounting for the total errors allowed over the entire period.

These two perspectives complement each other. Instantaneous alerts detect ongoing impact; burn rate reveals whether the degradation rate threatens the SLO target and how much time the team has left to act.

## Learning Objectives

After this lesson, learners can:

- Distinguish a threshold breach in a short window from missing an SLO in the compliance window.
- Explain SLIs, SLOs, error budgets, and burn rates using a single example.
- Calculate error budget consumption speed and estimate the budget already spent.
- Select fast-burn, slow-burn, and symptom alerts matched to user impact.
- Design multi-window rules, avoid noisy alerts, and test behavior when data is sparse or missing.

## 1. SLIs, SLOs, and Error Budgets

Before comparing alerts, three concepts must be aligned.

- **SLI (Service Level Indicator):** a metric measuring service quality from a defined perspective. Examples: ratio of valid requests succeeding, ratio of payment transactions completing, or ratio of requests with latency below a limit.
- **SLO (Service Level Objective):** a target set for an SLI over a compliance window. Example: at least 99.9% of valid API requests must succeed over 30 days.
- **Error budget:** the maximum portion of errors permitted within that window before the SLO fails. With a 99.9% availability target, the allowed error ratio is 0.1%.

For an event-based SLO, if there are `N` valid requests in the period and the target good ratio is `S`, the error budget in event count is:

\[
\text{Error budget} = N \times (1-S)
\]

For example, a 99.9% success target across 1,000,000 valid requests permits at most:

\[
1.000.000 \times (1-0,999) = 1.000
\]

That means up to 1,000 bad requests can occur during the period while still meeting the target under that SLI definition.

For a time-based SLO, the budget can be calculated as the fraction of time failing the condition. For instance, 99.9% availability in a 30-day period equals about 0.1% of 30 days, or roughly 43.2 minutes of unavailability. This conversion only applies when the SLI actually measures uptime duration. Do not convert a request-based SLO into downtime minutes if traffic varies over time.

An error budget is a limit defined by the SLO, not an arbitrary number of errors operations teams choose to tolerate. You must clearly define which requests belong in the denominator, which errors count as bad, and how retries, canceled requests, internal traffic, and missing data are handled. If the SLI definition is wrong, every budget calculation and alert built on it will also be wrong.

## 2. Instantaneous Breaches vs. Formal SLO Breaches

In operational discussions, an "instantaneous breach" usually refers to a metric in a short window crossing an alert threshold. For example, the 5xx rate jumps to 8% for five minutes or p95 latency exceeds 1 second for ten minutes.

This is a **short-term symptom**. It can be very severe and require immediate on-call response, yet it does not automatically mean the full-period SLO has failed. If a spike lasts only one minute and recovers, the aggregate good ratio over the 30-day period may remain above target.

By contrast, a **formal SLO breach** is determined by the aggregate SLI over the published compliance window. For a 99.9% 30-day SLO, if the good ratio across the entire window drops below 99.9%, that period's objective is missed. This outcome may only be finalized when the window closes; with a rolling window, the status updates continuously as old data ages out and new data enters.

Therefore, distinguish three things:

1. **Instantaneous threshold crossed:** a short-window signal indicating a condition requiring inspection or response.
2. **Budget being consumed:** errors are accruing against the budget, and burn rate indicates consumption speed relative to the average pace needed to meet the SLO.
3. **SLO missed:** the aggregate SLI across the compliance window falls below target.

These three states can appear together, but they are not synonymous. A spike can trigger an instantaneous alert while spending only a tiny slice of the budget. Multiple small degradations may never trip instantaneous thresholds yet accumulate until the budget is nearly exhausted. Once the budget is gone, the SLO may still be mid-period, but every additional error pushes the final outcome worse than the target allows.

## 3. What Is Burn Rate?

**Burn rate** compares the observed error ratio against the maximum error ratio allowed by the SLO.

For an SLO based on good request ratio:

\[
\text{Burn rate} =
\frac{\text{Observed error ratio}}
{1-\text{SLO target}}
\]

If the SLO is 99.9%, the allowed error ratio is 0.1%:

- An observed error rate of 0.05% corresponds to a 0.5x burn rate.
- An observed error rate of 0.1% corresponds to a 1x burn rate.
- An observed error rate of 0.5% corresponds to a 5x burn rate.
- An observed error rate of 1.44% corresponds to a 14.4x burn rate.

Meaning:

- **1x:** the budget is being consumed at the exact average allowed pace if this error level persists across the entire period.
- **Less than 1x:** the budget is being spent slower than the allowed pace.
- **Greater than 1x:** the budget is being consumed faster than planned; if sustained, the SLO risks failing.

Burn rate is not the percentage of budget spent. It is a rate ratio. To estimate the fraction of budget consumed over a duration, assuming relatively steady traffic and error rate, use:

\[
\text{Budget fraction spent in window}
\approx \text{Burn rate} \times
\frac{\text{Measurement duration}}{\text{SLO period length}}
\]

For example, with a 30-day SLO period, if the burn rate stays at 14.4x for one hour:

\[
14,4 \times \frac{1}{30 \times 24} = 0,02 = 2\%
\]

Just one hour at 14.4x consumes roughly 2% of the 30-day error budget. If that pace continues, the budget runs out very quickly. That is why a high burn rate demands fast action even when many days remain in the overall SLO window.

This estimate assumes consistent SLI measurement and traffic. For event-based SLOs, calculate error ratios over the true set of eligible events. When traffic fluctuates sharply, use good/bad event counts and suitable measurement windows to avoid inferring from an unrepresentative ratio.

## 4. Comparing Two Scenarios

Suppose a search API has a 99.9% 30-day SLO. The allowed error ratio is 0.1%.

**Scenario A — brief but severe spike:** error rate jumps to 10% for two minutes due to a bad deployment, then rolls back and recovers. A symptom alert needs to page immediately if users cannot search. However, two minutes of errors do not mean the entire 30-day SLO has failed. The burn rate in the two-minute window is very high, but the fraction of budget spent across the period may remain small.

**Scenario B — mild, prolonged degradation:** error rate stays at 0.3% for many hours. Since the SLO allows 0.1%, the burn rate is 3x. An instantaneous threshold set at 5% will never fire, yet the budget is still being consumed three times faster than projected. A burn-rate alert can catch this issue before the budget runs dry.

| Criterion | Short Spike | Prolonged Degradation |
|---|---|---|
| Signal pattern | Instantaneous error rate spikes sharply | Error rate rises slightly but persists long |
| Symptom threshold | Likely crossed sharply | May not be crossed |
| Burn rate | Very high over a short span | Moderately elevated over a long span |
| Budget consumed | May be small if duration is short | Can be large due to accumulation |
| Response | Investigate and mitigate impact immediately | Evaluate trend, fix root cause, and protect remaining budget |

Both scenarios can matter. The appropriate response also depends on the affected feature, user count, tolerance window, and organizational priority policies.

## 5. Choosing Alert Types by Purpose

An SLO strategy typically needs multiple alert layers, each answering a different question.

| Alert Type | Typical Condition | Purpose | Expected Action |
|---|---|---|---|
| Instantaneous symptom alert | Error rate, latency, or job failures exceed threshold in a short window | Detect clear ongoing impact | Verify scope, mitigate, roll back, or recover |
| Fast burn rate | Budget is consumed many times faster than planned in both short and long windows | Detect incidents that could drain significant budget quickly | Page on-call and handle at high priority |
| Slow burn rate | Consumption pace exceeds allowed level for many hours | Detect smoldering, cumulative degradation | Alert owning team, investigate, and schedule early remediation |
| Remaining budget tracking | Used or remaining budget reaches a governance milestone | Support release decisions, risky changes, and reliability prioritization | Review release plans or apply agreed governance policies |
| SLI data alert | Missing data, unexpected zero traffic, or delayed pipeline | Detect that SLO measurements cannot be trusted | Check instrumentation, pipeline, and data sources |

Do not replace every symptom alert with burn rates. A critical failure on an essential user journey may require immediate paging even if the budget consumed so far in the period is small. Likewise, do not rely solely on instantaneous thresholds: they can miss a small but prolonged degradation.

## 6. Multi-Window, Multi-Burn-Rate Alerting

A single window is vulnerable to noise. A short window reacts fast but can be sensitive to a brief spike. A long window is steadier but can react slowly. The **multi-window, multi-burn-rate** technique pairs two windows and a burn-rate threshold to balance speed with reliability.

A fast alert might require:

- Burn rate over 5 minutes greater than 14.4x.
- Simultaneously, burn rate over 1 hour also greater than 14.4x.

This condition prevents paging on a tiny spike visible only in the 5-minute window. When both the short and long windows exceed the threshold, there is evidence that high budget consumption is sustained.

A slower alert might use:

- Burn rate over 30 minutes greater than 6x.
- Simultaneously, burn rate over 6 hours also greater than 6x.

The 14.4x/1h and 6x/6h pairs are commonly used as illustrative starting points for 30-day SLOs. They are not mandatory thresholds. Calibrate them to the SLO period length, journey criticality, traffic, response time, and the budget share the organization is willing to spend per alert.

Over a 30-day period, a 14.4x burn rate for one hour equals roughly 2% of budget; 6x over six hours equals roughly 5% of budget. These numbers help the team understand why thresholds are chosen, though paging decisions must still consider actual impact and actionability.

## 7. Calculating Burn Rate with PromQL

Suppose Prometheus collects the counter `http_requests_total` with `service` and `code` labels. Requests with 5xx status codes are considered errors per the example's SLI definition. The target SLO is 99.9%, so the allowed error ratio is 0.001.

Error ratio in a five-minute window:

```promql
sum(rate(http_requests_total{service="search-api", code=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="search-api"}[5m]))
```

Burn rate in a five-minute window:

```promql
(
  sum(rate(http_requests_total{service="search-api", code=~"5.."}[5m]))
  /
  sum(rate(http_requests_total{service="search-api"}[5m]))
) / 0.001
```

Fast-burn condition requiring both short and long windows to exceed the threshold:

```promql
(
  (
    sum(rate(http_requests_total{service="search-api", code=~"5.."}[5m]))
    /
    sum(rate(http_requests_total{service="search-api"}[5m]))
  ) / 0.001 > 14.4
)
and
(
  (
    sum(rate(http_requests_total{service="search-api", code=~"5.."}[1h]))
    /
    sum(rate(http_requests_total{service="search-api"}[1h]))
  ) / 0.001 > 14.4
)
```

This is a simplified example for one service and one SLI. In production, add minimum traffic conditions, environment labels, zero-denominator handling, appropriate `for` or hold-down logic, and routing configuration. When covering multiple services or SLOs, keep identifying labels consistent so `and` matches time series properly. Create recording rules for error ratios and burn rates so alert expressions stay readable and reusable.

Not every 5xx code is necessarily an SLI failure, and not every SLI failure carries a 5xx code. For example, client-side timeouts, incorrect business responses, or incomplete transactions after an API returns 200 can still constitute bad experiences. Use good/bad events based on the journey's actual SLI definition instead of copying an HTTP expression across all services.

## 8. Handling Low Traffic, Missing Data, and Noise

Burn rate is a ratio. When the denominator is small, one or two errors can send the ratio soaring. When there are zero requests, division can yield no data or meaningless results. Therefore:

- Set a minimum traffic or minimum sample threshold for ratio-based alerts.
- For low-traffic services, consider longer windows, absolute error counts, or synthetic checks on key journeys.
- Distinguish "no errors" from "no data." If a metric disappears because an exporter or pipeline broke, do not treat it as 100% availability.
- Monitor data freshness, scrape status, query errors, and event processing latency separately.
- Do not drop valid errors just to make an SLI look cleaner. Exclusions such as user-canceled requests or invalid input errors must be defined upfront and applied consistently.
- Avoid slicing an SLI into too many low-traffic segments, which causes ratios to fluctuate and creates unstable alerts.

If a burn-rate alert relies on data delayed by tens of minutes, it may not meet fast-response goals. Measure pipeline latency and pick near-real-time data sources for paging. Slowly aggregated data can still remain useful for SLO reporting or trend analysis.

## 9. Routing, Alert Content, and Budget Policies

Fast burn-rate alerts usually need routing to the on-call team responsible for the relevant SLO or journey. Slow alerts can create tickets or route to the owning team's tracking channel, depending on severity and remaining time. A severe symptom alert still needs a separate paging path if the impact requires immediate response.

Notifications should clearly state:

- Which SLO is affected, its target, and compliance window.
- Current SLI, allowed error ratio, and burn rate across each window.
- Estimated portion of budget consumed in the measurement period and remaining budget if data is sufficiently reliable.
- Scope of affected users, regions, endpoints, or journeys.
- Start time, short/long-term charts, and recent changes.
- First action, owner, dashboard, and runbook.
- Resolution condition and recovery verification criteria.

Example title: `SEV2: Search API burn rate 14.4x — SLO availability 99.9%`. The description should report burn rates at 5-minute and 1-hour windows, 5xx rate, traffic, failed request count, region, and runbook link. Avoid sending just "SLO budget low," as on-call engineers need to know consumption speed and current impact.

Remaining error budget can also guide release governance. When the budget is nearly exhausted or depleted, the organization may require reducing risky changes, postponing non-essential releases, or prioritizing reliability fixes. This policy must be agreed upon beforehand between product and operations teams. Do not automatically freeze all releases just because a burn-rate threshold was breached for a few minutes; evaluate remaining budget, impact, emergency exceptions, and approval workflows.

## 10. Runbooks and Testing

A runbook for an SLO alert should help the on-call engineer answer in order:

1. Which SLI triggered the alert, and what is the good/bad definition?
2. Are both the short and long windows above threshold? What is the current burn rate?
3. How many events or users are affected? Are traffic and data reliable?
4. Is impact concentrated on a specific endpoint, region, version, or provider?
5. Were there any deployments, config changes, dependency shifts, or traffic spikes right before degradation?
6. Which mitigation action can restore the SLI fastest, and what are its risks?
7. After remediation, have the SLI and burn rate returned to safe levels? How long should we monitor before closing the incident?

Testing must cover both scenarios and delivery paths:

- **Short spike:** inject enough errors in a test environment to cross the instantaneous threshold, then recover quickly. Confirm the symptom alert fires and the multi-window burn alert does not unexpectedly page.
- **Sustained fast burn:** simulate an error rate high enough across both short and long windows. Confirm the fast alert fires and routes properly.
- **Slow burn:** simulate errors below symptom thresholds but sustained. Confirm the slow alert detects gradual budget consumption.
- **Low or zero traffic:** confirm calculations do not fabricate fake burn rates and missing-data alerts operate independently.
- **Recovery:** return the system to normal, confirm the alert resolves properly and does not keep paging unexpectedly due to stale error data lingering in the long window.
- **Routing and runbook:** verify recipients, severity, dashboard links, instructions, and acknowledgment/escalation mechanisms.

Conduct drills in staging or controlled test environments. Never induce errors in production solely to verify alerts without an approved plan and sign-off.

## 11. Common Design Mistakes

- **Equating a spike with an SLO breach:** a five-minute window crossing a threshold does not prove the full 30-day period has failed. Distinguish symptom alerts from SLO alerts.
- **Measuring SLIs only at period end:** teams learn the budget is spent only after issues accumulate. Add in-period burn-rate alerting.
- **Using only absolute error thresholds:** a 5% 5xx threshold can miss a sustained 0.3% error rate when the SLO allows only 0.1%. Monitor burn rates.
- **Using only burn rates:** a severe bug on a critical path may require immediate action even before consuming much budget. Maintain meaningful symptom alerts.
- **Using a single window:** short windows are noisy; long windows react slowly. Combine multiple windows and check traffic.
- **Confusing burn rate with budget spent:** 10x is a rate, not 10% of budget spent. Calculating budget spent requires duration and SLO period length.
- **Failing to normalize the denominator:** retries, bots, canceled transactions, or late events skew error ratios and budgets.
- **Not alerting on missing data:** zero samples do not mean zero errors. Monitor pipelines and SLI measurement sources.
- **Freezing releases without policy:** decisions on risky changes need agreed rules, exceptions, and approvers.

## 12. Pre-Production Checklist for SLO Alerts

- [ ] SLI, good/bad event definitions, and denominator are clearly documented.
- [ ] SLO has a clear target and compliance window.
- [ ] Error budget is calculated correctly for the SLI type (event-based or time-based).
- [ ] Symptom alerts are distinguished from burn-rate alerts and missed-SLO status.
- [ ] Burn rate is calculated as observed error ratio divided by allowed error ratio.
- [ ] Multi-window thresholds are calibrated to the SLO period and response time.
- [ ] Minimum traffic, missing data, and pipeline latency conditions are covered.
- [ ] Alerts include owner, severity, dashboard, runbook, and first action.
- [ ] Resolution conditions exist and fast burn, slow burn, short spikes, and recovery have been tested.
- [ ] Policies for using error budgets in release and work prioritization are agreed upon.

### Practice Exercise

An API has a 99.9% SLO over 30 days. The allowed error ratio is 0.1%. Over the last hour, the error rate is 1.44%; over the last five minutes, the error rate is also 1.44%. Traffic is sufficiently high and measurement data is reliable.

Answer the following:

1. What is the burn rate in both windows?
2. If that error level continues for one hour, roughly what percentage of the 30-day error budget has been consumed?
3. Is this proof that the 30-day SLO has formally failed?
4. Which alert type should the on-call team receive, and what should they check first?

**Answer guide:** The burn rate is 1.44% / 0.1% = 14.4x in both windows. Over one hour, the budget consumed is approximately 14.4 × 1/720 = 0.02 = 2% of the 30-day budget. This does not by itself prove the 30-day SLO has failed; it shows a very fast consumption rate and significant risk if sustained. A fast burn-rate alert should page the on-call team. The engineer checks affected endpoints/regions, failed request counts, recent changes, dependencies, and the runbook to mitigate, then verifies recovery across both the SLI and technical signals.

## Conclusion

Instantaneous thresholds tell you symptoms are occurring in a short window; burn rate tells you how quickly or slowly the error budget is being spent relative to the SLO; formal SLO status is determined over the defined compliance window. Use both symptom alerts and multi-window burn-rate alerts to react to severe impacts while also catching cumulative degradation. Standardize SLIs, denominators, traffic handling, and data quality before setting thresholds, then test end-to-end from measurement to on-call delivery and recovery conditions.

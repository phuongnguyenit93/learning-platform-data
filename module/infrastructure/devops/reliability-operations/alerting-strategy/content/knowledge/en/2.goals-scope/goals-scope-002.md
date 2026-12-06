# Translating Business Impact into Detection Requirements

An operational alert is valuable when it tells the on-call team that a critical user journey is impacted and when action is needed. Therefore, alert design should start from business consequences, then select metrics, thresholds, and notification methods. Starting with a CPU graph or an unusual log line can flood the operations team with technical signals while still missing incidents affecting users.

In an operational alerting strategy, a detection requirement is a verifiable description of the condition that needs to be recognized: what is broken or degraded, who is affected, what level of impact requires attention, over what timeframe, and which team must respond. This requirement connects business goals to service health signals, SLOs, routing, and runbooks.

## 1. Start from the Journey and User Consequences

Choose a user journey or business capability provided by the service—such as login, search, payment, order creation, data synchronization, or batch processing. Describe the journey in user language before naming technical components.

For each journey, answer the following questions:

- What is the user trying to accomplish?
- What counts as completing successfully, accurately, and fast enough?
- What failure symptoms can users observe: unavailability, rejections, incorrect results, stale data, or excessive waiting?
- Which users, transactions, regions, or channels might be affected?
- How do consequences escalate if the condition persists: abandoned transactions, backlogged work, stale data, or a halted critical process?
- Is there any temporary workaround for users or the operations team?

Do not conflate impact with cause. "Users cannot complete payment" describes impact. "A pod is using high CPU" is a technical observation that may relate to a cause. High CPU may not yet cause impact; conversely, payments can fail due to an external provider even while service CPU remains normal. Primary alerts should detect symptoms meaningful to users. Cause signals aid diagnosis and can be included in the same notification as context.

A solid impact statement typically specifies three elements: the affected journey, the degradation symptom, and the scope or scale of impact. For example, "In region A, a significant share of payment requests fail to complete for several minutes" can be translated into a requirement measuring the payment success rate by region and time window.

## 2. Translate Impact into Observable Indicators

After defining the impact, select one or more Service Level Indicators (SLIs) that directly reflect the outcome users experience. Each SLI must clearly define what events are counted, the eligible request set, and how the outcome is calculated.

Common SLI types:

| Experience Type | Suitable Measurement | Points to Clarify |
|---|---|---|
| Availability or success | Successful requests divided by total eligible requests | Definition of success; whether invalid-input errors are included |
| Latency | Latency percentiles, such as p95 or p99 | Measurement start and end points; window over which the percentile is computed |
| Timeliness / Freshness | Age of data or delay from receipt to completion | Source timestamp, time zone, and acceptable limit |
| Correctness | Ratio of valid results or successful reconciliations | Rules defining incorrect results and when discrepancies can be confirmed |
| Work processing capacity | Age of oldest item in queue, processing delay, or backlog size | Arrival rate, processing rate, and acceptable backlog level |

For a payment journey, "the service returns HTTP 200" is not enough to prove a transaction succeeded. A request may be accepted while the transaction is still rejected during confirmation with the payment provider. The SLI should measure the final outcome that the business considers successful, alongside sub-SLIs for individual steps to support diagnosis.

When defining ratios, agree on both numerator and denominator. Counting individual calls instead of logical transactions can cause retries to count a single transaction multiple times. Excluding a category of errors from the denominator requires a clear business justification applied consistently. Do not put user IDs, order IDs, or high-cardinality data into metric labels; use bounded dimensions such as region, channel, or outcome type to slice data without exploding time-series counts.

Not every technical metric is an SLI. CPU, memory, connection counts, and queue length are typically health signals or early indicators. They are very useful when paired with clear operational thresholds, but they should only represent user impact once that correlation is verified. A system may run at high CPU briefly while still serving well; another may return errors despite low CPU because an external dependency is disrupted.

## 3. Set Impact Levels and Detection Conditions

An SLI only becomes a detection requirement when paired with conditions specifying when the situation is severe enough to warrant attention. Use existing SLOs as a baseline if the service has agreed-upon SLOs. An SLO defines the experience target over a period; the error budget indicates how much degradation is acceptable within that period.

For a success-rate SLO, the allowed error ratio equals `1 - SLO`. The error budget burn rate is the observed error ratio divided by the allowed error ratio. For example, with a 99.9% SLO, the allowed error ratio is 0.1%. If the observed error ratio is 1.44%, the burn rate is 14.4x. A sustained high burn rate indicates the service is consuming its error budget rapidly and may require immediate response even if the absolute error rate looks small at first glance.

Do not pick a single threshold merely because it is easy to configure. Detection conditions should consider multiple factors simultaneously:

- **Degradation level:** how far error rate, latency, or processing delay has exceeded acceptable bounds.
- **Duration:** how long the condition persists; whether a brief spike needs to page the on-call engineer or merely be logged.
- **Scope:** the entire service, a region, a customer segment, or a specific transaction flow.
- **Traffic volume:** whether there are enough samples to conclude the rate is deteriorating.
- **Urgency:** error budget burn rate and the consequences of delayed response.

For SLO-based alerting, short and long windows can be combined. The short window confirms the condition is still active; the long window avoids overreacting to transient fluctuations. As an illustrative example for a 30-day SLO window: a 14.4x burn rate sustained over roughly one hour consumes about 2% of the monthly error budget; a 6x burn rate over six hours consumes about 5%. Actual window pairs and thresholds must be selected based on the SLO, journey criticality, and the time the on-call team needs to act.

If no SLO exists yet, do not invent a number and treat it as a commitment. Agree on a temporary threshold with the business and service owners based on contracts, user expectations, baseline data, and identified consequences. Document that it is a temporary threshold, who approved it, and when it should be reviewed so it can later be replaced by a formal SLO.

For low-traffic services, a single error can cause the error rate to spike sharply. You can add a minimum sample count condition, track absolute error counts, or use synthetic signals over longer periods. However, a minimum sample condition must never mask a critically important transaction: if a single transaction carries major consequences, design a dedicated alert for that event.

## 4. Write Detection Requirements Specific Enough to Implement and Test

A good detection requirement can be implemented by someone else without guessing the author's intent. Document at least the following fields:

| Element | Details to Define |
|---|---|
| Journey and impact | What users are doing, degradation symptoms, and business consequences |
| SLI and data source | Metric name or definition, telemetry source, numerator, denominator, and filters |
| Evaluation scope | Service, region, channel, or segment being monitored |
| Trigger condition | Threshold, evaluation window, sustain duration, and sample-size condition if needed |
| Severity | Impact and required response speed; criteria distinguishing paging alerts from business-hours alerts |
| Owner and routing | Accountable team, receiving channel, and escalation path if unacknowledged |
| Expected action | What the recipient should check or do first |
| Diagnostic evidence | Relevant dashboards, queries, logs, traces, deployment links, or dependencies |
| Recovery condition | When the alert is considered resolved and how to avoid flapping |
| Testing | How to simulate or replay the scenario to verify the condition and alerting pipeline |

Clearly distinguish three states: alert firing, alert recovered, and insufficient data to evaluate. If the monitoring system stops collecting metrics, an alert expression may lack data and be mistaken for normal. Define how missing-data states are handled, alongside signals monitoring the telemetry pipeline itself.

Static thresholds work well when technical or business limits are stable. Baseline-based thresholds can help when traffic varies by hour or day, but seasonality must be controlled to prevent an abnormal period from dragging the baseline with it. In either case, validate thresholds against historical data and realistic scenarios before enabling notifications to on-call engineers.

## 5. Define Severity and Who Needs to Respond

Alert severity should reflect impact and required response time. Teams may use names such as Critical, High, Warning, or P1/P2 levels, but their meaning must be consistently defined across the organization. Do not assign severity based solely on component names or the magnitude of a technical metric.

A practical classification considers affected user scope, journey criticality, degree of degradation, duration, error budget burn rate, and availability of workarounds. An incident blocking the entire payment journey generally requires faster action than a minor latency increase in a secondary feature, even though both produce abnormal metrics.

Every alert needs a clear owning team. Routing should follow operational responsibility for the service or journey, with escalation rules if recipients do not respond. When multiple signals stem from the same incident, grouping consolidates related notifications. Inhibition can suppress secondary alerts when a root-cause alert or higher-level incident is already firing. These rules must be tested to ensure they do not hide an independent impact.

Only send a page when immediate human intervention is required. Issues that need monitoring or business-hours handling can be sent as tickets or non-waking notifications. A paging alert must answer: what does the recipient need to do right now? If there is no concrete action, revisit the threshold, severity, or notification type.

A runbook should start from the symptom described by the alert. At minimum, it should include how to confirm impact, which dashboards and queries to open, which dependencies to check, safe mitigation steps, escalation criteria, and recovery verification criteria. Avoid providing just a list of commands without explaining when to use them or what results to look for.

## 6. Example: Detecting Payment Journey Degradation

Suppose a platform has an online payment journey. Users must submit a payment request and receive final confirmation. Business owners determine that prolonged payment failures cause users to abandon transactions and generate support tickets. The service has an agreed 99.9% payment success SLO over a 30-day window.

**Step 1 — Describe the impact.** Users cannot complete payments. The detection requirement focuses on the ratio of logical transactions completing successfully, sliced by region or channel where those dimensions have operational meaning.

**Step 2 — Define the SLI.** The numerator is eligible payment attempts that receive final success confirmation; the denominator is total eligible payment attempts initiated. Rules for handling user-canceled transactions, retries, and indeterminate responses must be agreed upon beforehand. Metrics only use bounded-cardinality labels such as `outcome`, `region`, and `channel`.

**Step 3 — Set conditions.** Error rate is derived from the failed transaction ratio. Burn rate equals error rate divided by the 0.1% allowed error budget. An example fast-burn alert might require the burn rate to exceed 14.4x across both 1-hour and 5-minute windows. With a 30-day SLO window, this indicates the error budget is being consumed very rapidly. The service team must verify the threshold and window pair against actual response times before deploying to production.

**Step 4 — Routing and action.** A high-urgency alert is sent to the payment service owning team and the active on-call responder. The notification states the success rate, burn rate, affected region or channel, sample traffic volume, start time, and dashboard link. The runbook guides checking the final confirmation step, payment provider status, recent deployment changes, and approved mitigations.

**Step 5 — Verify recovery.** The alert closes only when recovery conditions are met over the defined window and data continues to arrive. The on-call responder confirms test transactions succeed, success rates return to acceptable levels, and no backlog remains to process. If metrics disappear, that state must be treated as a telemetry issue rather than assuming the service is healthy.

An illustrative success-rate expression in Prometheus might look like this; replace metric and label names with your service's conventions:

```promql
sum(rate(checkout_attempts_total{outcome="success"}[5m]))
/
sum(rate(checkout_attempts_total[5m]))
```

This expression is meaningful only if each counter increment corresponds to one logical payment attempt as defined by the SLI. If the counter records individual calls or retries, adjust instrumentation or the calculation to avoid double counting. Also handle zero-denominator cases and alert when telemetry stops updating.

## 7. Testing Requirements Before Enabling Alerts

Do not treat a runnable query expression as proof that an alert is ready. Test the entire chain from data to recipient:

1. **Verify definitions:** cross-check numerator, denominator, filters, and math against business logic; confirm retries, cancellations, and dependency errors are handled properly.
2. **Replay data:** use historical or test data to verify the alert triggers on target incidents and stays silent during normal fluctuations.
3. **Test edge cases:** low traffic, zero traffic, missing metrics, single-region failures, brief self-recovering errors, and sustained errors.
4. **Verify notifications:** check severity, labels, dashboard links, receiving team, grouping, inhibition, and escalation paths.
5. **Rehearse the runbook:** ensure an on-call responder can use the alert's information to verify impact, pick mitigation steps, and know when to escalate.
6. **Test alert resolution:** verify recovery conditions are not overly sensitive (causing flapping) and do not leave alerts open after an incident ends.

After deployment, track alert quality via page volume, non-actionable alert ratio, ignored alerts, time from impact start to detection, and time from detection to response. When an alert repeatedly leads to no action, review the impact definition, data quality, thresholds, and runbook. When a user-facing incident occurs without an alert, look for gaps between the journey, SLI, and trigger conditions.

## 8. Detection Requirement Template

The template below can be used during discussions among business owners, development teams, and operations teams:

```text
Detection requirement name:
Business journey:
User impact to detect:
Scope of affected users/transactions:
SLI and measurement definition:
Telemetry source and breakdown dimensions:
Agreed SLO or temporary threshold:
Trigger condition, window, and sustain duration:
Minimum traffic condition and missing-data handling:
Severity and response time:
Owning team, routing channel, and escalation path:
First action and runbook:
Dashboards/queries/diagnostic evidence:
Recovery condition:
Test scenarios and results:
Approver and review date:
```

Before accepting a detection requirement, verify that impact is described in business language; the SLI measures the actual outcome users receive; thresholds and windows are justified; recipients have authority and capability to act; the runbook provides actionable steps; and the alerting pipeline has been tested. When these elements are clear, alerts become an actionable incident detection mechanism tied to service health and user experience goals.

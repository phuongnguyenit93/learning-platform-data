# The Relationship Between Alerting, SLIs, SLOs, and Error Budgets

A good operational alerting system must answer three questions: what problem are users experiencing, how severely does that problem threaten reliability goals, and which team needs to do what right now? SLIs, SLOs, and error budgets provide the measurement foundation for those questions; alerts turn measurement results into signals for human action.

In an operational alerting strategy, the goal is not to send notifications for every infrastructure fluctuation. The goal is to detect meaningful user-facing degradation early, route signals to the right on-call team, provide runbooks clear enough to act on, and test the entire alerting pipeline.

This lesson falls within `DEVOPS_ALERTING_STRATEGY`: designing actionable operational alerts based on service health signals, SLOs, and user impact.

After this lesson, you will be able to:

- Distinguish SLIs, SLOs, error budgets, and alerts.
- Calculate error budgets and budget burn rates from SLI data.
- Explain why alerting on budget burn rate is often more useful than static CPU or fixed error-rate thresholds.
- Choose alert urgency, routing, and actionable content.
- Test measurement, alert firing, grouping, inhibition, and alert delivery to the on-call team.

## 1. The Big Picture

Start from the user journey. Whether a payment request succeeds or fails, or whether a page loads fast enough, can be turned into a measurable indicator. That indicator is compared against an agreed target. The deviation allowed by that target is the error budget. Alerting policy observes how much budget is used and how fast it is burning to decide when to page on-call.

```mermaid
flowchart LR
    U[User journey] --> I[SLI: measure service quality]
    I --> O[SLO: target over a time window]
    O --> B[Error budget: allowed deviation]
    I --> A[Alerting policy]
    B --> A
    A --> R[Route to service-owning team]
    R --> P[Runbook and remediation actions]
    P --> V[Re-verify user experience]
    V --> I
```

These concepts serve distinct roles:

| Concept | Question answered | Example |
|---|---|---|
| SLI (Service Level Indicator) | What quality do we measure and how? | Proportion of successful API requests |
| SLO (Service Level Objective) | What quality must be met over what timeframe? | At least 99.9% of valid requests succeed over 30 days |
| Error Budget | How much missed target is permitted? | Up to 0.1% of valid requests may fail |
| Alert | When does a person or team need to act? | Error budget burn rate rises high and persists |

A single metric is not yet an SLI. An SLI without a target does not form an SLO. An error budget is not a type of alert. An alert is an operational decision built upon SLIs, SLOs, error budgets, and impact severity.

## 2. SLI: Measuring What Users Actually Feel

An SLI is a quantitative measurement of a service attribute that users care about. SLIs should reflect observable behavior at a boundary matching user experience, such as API requests at the gateway, completed payment transactions, or pages loaded within an acceptable time.

A good SLI has a clear measurement scope:

1. **Measurement subject:** which service, endpoint, transaction, or journey?
2. **Valid event set:** which requests count in the denominator?
3. **Good events:** what condition counts as success?
4. **Data source:** which metrics, logs, traces, business events, or synthetic measurements supply the data?
5. **Resolution:** is data aggregated per minute, hour, or longer window?

For example, for an availability SLI of an API, you can use:

\[
SLI_{availability}=\frac{\text{valid successful requests}}{\text{total valid requests}}\times 100\%
\]

For a latency SLI, one definition is the proportion of valid requests completing under a chosen threshold:

\[
SLI_{latency}=\frac{\text{requests completing under 300 ms}}{\text{total valid requests}}\times 100\%
\]

Defining the denominator matters just as much as the numerator. Omitting errors that genuinely affect users makes an SLI look artificially good. Counting a single request multiple times due to multi-layer retries can distort user experience. Explicitly decide how to handle timeouts, canceled requests, retries, internal health checks, and bot traffic. Every exclusion must have a reason tied to SLI scope.

Not all SLIs are ratios. Latency is often analyzed via percentiles or proportion of requests below a threshold; correctness can be measured by proportion of valid results; queue durability can be measured by wait time or age of the oldest message. Choose indicators matching what users need, rather than picking the easiest metric to collect.

If a service receives zero traffic during a window, a request-ratio SLI may be undefined due to a zero denominator. Do not automatically treat this case as 100% success. For services needing constant availability, add synthetic checks or zero-traffic signals to detect that state.

## 3. SLO: Setting Scoped, Time-Bound Targets

An SLO is a target for an SLI over a specific time window. Example: "Over the last 30 days, at least 99.9% of valid payment API requests must succeed." This statement defines the measurement, threshold, and evaluation period.

An SLO can be written in three parts:

- **SLI:** proportion of valid requests succeeding.
- **Target:** at least 99.9%.
- **Evaluation window:** rolling 30 days.

SLOs should reflect user expectations and journey criticality. A target set too low allows recurring incidents; an ungrounded target set too high forces teams to chase expensive reliability users cannot perceive. SLOs should be agreed upon between the service-owning team and downstream dependents.

SLOs must also be distinguished from SLAs (Service Level Agreements). SLOs are usually internal operational targets for managing reliability. SLAs are commitments to customers or partners, potentially carrying contractual clauses and remedies when missed. Do not assume every SLO is an SLA.

## 4. Error Budget: The Allowed Amount of Deviation

The error budget is the amount of target misses a service is allowed to accumulate within the evaluation window; after subtracting errors that have already occurred, the unused portion is the remaining budget. For a good-event-ratio SLO, the allowed error ratio equals:

\[
\text{Allowed error rate}=1-\text{SLO}
\]

If the SLO is 99.9%, the allowed error rate is 0.1%. With 10,000,000 valid requests in the evaluation window, the budget is:

\[
10{,}000{,}000\times(1-0.999)=10{,}000\text{ failed requests}
\]

Common calculations:

\[
\text{Allowed error budget}=N\times(1-SLO)
\]

\[
\text{Budget consumed ratio}=\frac{\text{actual failed events}}{\text{allowed failed events}}
\]

\[
\text{Remaining budget}=\max(0,1-\text{budget consumed ratio})
\]

Where \(N\) is the total valid events in the window and SLO is expressed as a decimal. If actual errors exceed the budget, clearly report the overrun; remaining budget can be displayed as 0% to avoid misinterpreting a negative number as usable budget.

In the example above, if 4,000 failed requests have occurred, the team has used 40% of the budget and has 60% remaining. This is useful information for assessing reliability trends, prioritizing bug fixes, and deciding how much risk to accept for upcoming changes.

Error budgets do not always translate to minutes of downtime. With request-ratio SLOs, budgets are counted in valid requests. Only with time-based SLOs, such as proportion of minutes a service is available, can the budget be directly interpreted as duration. Always preserve the SLI's units.

## 5. Budget Burn Rate and Alert Meaning

Consumed budget tells you what already happened in the evaluation window. Error budget burn rate tells you how rapidly current conditions are draining the budget.

\[
\text{Burn rate}=\frac{\text{Observed failed-event rate}}{1-\text{SLO}}
\]

With a 99.9% SLO, the allowed error rate is 0.1%:

- 1x burn rate: consuming budget at the exact steady rate that uses up the entire budget over the full window.
- 2x burn rate: if sustained, the budget will run out twice as fast as planned.
- 14.4x burn rate: if sustained for one hour in a 30-day window, the service consumes about 2% of the monthly budget in that single hour.

For example, in one hour there are 100,000 valid requests and 1,440 failures. The observed error rate is 1.44%. With a 99.9% SLO, the burn rate is:

\[
\frac{1.44\%}{0.1\%}=14.4x
\]

This is a high rate even though the 30-day total budget may still have room left. Waiting until the budget runs empty to alert means on-call receives the signal too late to prevent an SLO breach.

Alerts should therefore pay attention to both impact and budget burn rate. An error rate spiking for a few seconds and recovering quickly may not need to wake on-call. A lower error rate lasting many hours can quietly consume most of the budget. Combining short and long windows catches both sudden incidents and prolonged degradations.

### Choosing Alert Severity

| Signal type | Appropriate action | Example |
|---|---|---|
| High burn rate with user impact persisting across check windows | Page on-call team | Burn rate exceeds fast threshold in both 1-hour and 5-minute windows |
| Lower but sustained burn rate, budget steadily declining | Ticket or business-hours alert | Error trend consuming budget faster than planned over multiple days |
| Infrastructure metric fluctuates while SLIs stay stable with no imminent risk | Dashboard or non-waking alert | Short-term CPU spike while latency and success rate remain on target |
| Signal showing a component nearing resource exhaustion with a clear path to service impact | Page or alert matching urgency | Queue depth rising continuously, processing time about to exceed SLO limit |

No single burn rate threshold fits every service. Thresholds must match the SLO window, traffic, impact, and time on-call needs to remediate. For instance, 14.4x for a 30-day window is a common starting point for fast-burn alerting, not a mandatory default.

## 6. From SLO to an Actionable Alert

A practical design process can follow these steps:

1. **Pick critical user journeys.** For example, login, search, or checkout.
2. **Define the SLI.** Specify valid events, success conditions, data sources, and how retries or timeouts are handled.
3. **Agree on SLO and evaluation window.** Targets must have owners and be measurable.
4. **Calculate the error budget.** Determine the allowed failed events in the window.
5. **Set burn-rate alert conditions.** Combine a long window to confirm consumption level and a short window to confirm the condition is still ongoing.
6. **Attach the alert to owners.** Define severity, service, team, environment, receiving channel, and response SLA.
7. **Write a runbook.** State how to verify impact, where to view dashboards, which dependencies to check, mitigations, and how to confirm recovery.
8. **Test end-to-end.** Create controlled test conditions and verify alerts reach the right person with enough context.

Illustrative Prometheus rule example for a 99.9% SLO with a 30-day evaluation window:

```yaml
groups:
  - name: api-slo-alerts
    rules:
      - alert: ApiHighErrorBudgetBurn
        expr: |
          slo:api_error_budget_burn_rate:rate1h > 14.4
          and
          slo:api_error_budget_burn_rate:rate5m > 14.4
        for: 2m
        labels:
          severity: page
          service: api
          team: payments-oncall
        annotations:
          summary: API is consuming its error budget rapidly
          description: Check the API SLI, affected endpoints and dependencies.
          runbook: api-high-error-budget-burn
```

Both recording rules in the expression must compute burn rate from the exact same SLI definition and allowed error rate. The condition above requires both the 1-hour and 5-minute windows to exceed the threshold, then persist for an extra 2 minutes before firing. The numbers are illustrative only; tune them to each service's traffic, detection time, and remediation time.

A useful alert must carry enough context for on-call to begin handling it: which service is affected, which SLI degraded, current burn rate and measurement windows, start time, affected endpoints or regions, relevant dashboards, and runbook path. If the recipient has to hunt down which system the alert refers to or what to do, the alert is incomplete.

## 7. Reducing Noise with Grouping, Inhibition, and Routing

When multiple metric series violate a condition simultaneously, the system can emit dozens or hundreds of notifications for one incident. Grouping combines alerts sharing the same context into a single notification group. Suitable labels for grouping commonly include `alertname`, `service`, `cluster`, or `environment`. Avoid grouping by high-cardinality labels like `request_id`, `user_id`, or continuously changing values, as they fragment groups and increase noise.

Inhibition temporarily suppresses sending a lower-severity alert when a higher-severity alert already describes the same root cause or blast radius. For example, when an entire service in a cluster is confirmed down, per-endpoint warning alerts in the same cluster can be inhibited. Inhibition conditions must match equivalent labels like `service` and `cluster` to avoid accidentally hiding alerts from other services.

Grouping and inhibition must not lose meaningful independent signals. Verify that the root alert still reaches the right team, incidents in other clusters are still delivered, and child alerts fire again once the inhibiting condition clears.

Routing should be based on service ownership and urgency. For example, `severity=page` alerts for the payments API go to payments on-call; `severity=ticket` alerts can create work for the owning team during business hours. Labels used for routing must be standardized, owned, and validated whenever teams rename or hand off services.

## 8. Runbooks and Post-Alert Feedback Loops

Runbooks link measured signals to concrete actions. For an API high burn-rate alert, on-call might follow this sequence:

1. Open the SLI dashboard and confirm failed request rate, burn rate, measurement windows, and start time.
2. Identify affected endpoints, regions, versions, or user groups; check whether data has sufficient traffic and whether the denominator shifted abnormally.
3. Correlate incident start time with the latest deployment, config changes, feature flags, and dependent service health.
4. Select an appropriate mitigation such as rolling back, disabling a feature flag, shifting traffic, or restoring a dependency.
5. Verify SLI recovery across both short and long windows; confirm the alert resolved and no related alert groups remain active.
6. Document the root cause, impact duration, budget consumed, and actions to prevent recurrence.

An alert resolving does not mean the error budget is refunded. Failed events that already happened remain inside the evaluation window until they slide out of it. After an incident, the team should use remaining budget data to weigh risks of upcoming changes and prioritize reliability work.

## 9. Testing the Alerting Pipeline

A syntactically valid rule can still fail operationally if SLI data is wrong, routing labels are missing, receivers are down, or the runbook is inaccessible. Test the whole chain:

| Checkpoint | How to verify |
|---|---|
| SLI collection | Generate controlled successful and failed requests; verify numerator, denominator, and error rate |
| Burn rate calculation | Compare recording rule output against manual calculation from sample data |
| Rule firing | Create an above-threshold scenario in staging and confirm `for` duration works as expected |
| Grouping | Emit multiple alerts for the same service and verify they group by expected labels |
| Inhibition | Trigger parent and child alerts; verify only appropriate signals are inhibited |
| Routing | Confirm right receiver, on-call team, severity, and delivery channel |
| Runbook | Confirm dashboards and instructions open; initial steps suffice to determine impact |
| Recovery | Restore test condition and verify alert resolves and closure notifications are handled properly |

Run tests periodically and after changing SLOs, recording rules, labels, Alertmanager configs, or on-call schedules. A test confirming only that a rule transitioned to firing is insufficient; verify the responsible person receives the notification and can execute the first step of the runbook.

## 10. Common Design Mistakes

- **Alerting on metrics without tying to impact.** High CPU or memory can be a useful sign, but understand which SLI it threatens and over what timeframe.
- **Choosing easy-to-measure SLIs that miss user experience.** For example, checking process liveness while payment transactions still fail.
- **Unstable or undefined denominators.** Changing traffic filtering can artificially inflate SLIs.
- **Alerting only when the budget is exhausted.** Signals arrive too late then; monitor burn rate instead.
- **Using one threshold for all services.** Every SLO, traffic profile, and recovery time has unique characteristics.
- **Short windows causing noise or long windows detecting too slowly.** Combine multiple windows and test against real data.
- **Overly broad grouping or mislabeled inhibition.** Can hide independent incidents or merge unrelated services.
- **Alerts without recipients or actions.** Every alert needs an owner, urgency level, and appropriate runbook.
- **Failing to handle no-data cases.** Zero denominators, stopped exporters, or broken collection pipelines need dedicated signals.

## 11. Applied Scenario: Payment API

The payments team sets an SLO: at least 99.9% of valid payment requests succeed over 30 days. The SLI is measured from requests passing an agreed measurement point at the gateway; retries are not counted as multiple independent user transactions.

In the current window there are 10 million valid requests. The error budget is 10,000 requests. 4,000 failed requests have been recorded, meaning 40% of the budget is spent. This tells the team roughly 60% of the budget remains, but does not say whether to wake on-call right now.

Over the past hour, 100,000 valid requests had 1,440 failures. The error rate is 1.44%, corresponding to a 14.4x burn rate. If this rate continues, the service will consume about 2% of its 30-day budget in one hour. Because both the 1-hour and 5-minute windows exceed thresholds for the confirmation duration, a page alert is sent to payments on-call.

The responder opens the dashboard, sees errors concentrated on the payment confirmation endpoint after the latest deployment, checks the transaction-processing dependency, and performs a rollback once evidence shows the new version caused the errors. After rolling back, the team verifies SLIs and burn rate across both windows, confirms the resolved notification, records consumed budget, and files root-cause remediation work.

This scenario shows why two questions must be kept separate: "How much budget has been spent?" and "Does the current burn rate require immediate action?". The first supports reliability governance across the whole window; the second drives alerting policy and urgency levels.

## 12. Self-Check

1. For a request-success-rate SLI, what components must be clearly defined besides the numerator?
2. With a 99.95% SLO, what is the allowed error rate?
3. Why might a 14.4x burn rate over one hour require a page even if the 30-day budget is not yet exhausted?
4. When should grouping be used and when is inhibition appropriate?
5. What steps must be verified to prove an alert reaches the right team and is actionable?

**Suggested answers:** Define the denominator and scope of valid events; the allowed error rate is 0.05%; a high burn rate can rapidly consume a significant share of the budget and signal an imminent SLO breach; grouping combines alerts sharing context whereas inhibition suppresses lower-level signals when an appropriate parent alert fires; testing must cover SLI data, rules, grouping/inhibition, routing, receiver delivery, and the runbook.

When SLIs are defined accurately, SLOs set measurable expectations, and error budgets capture acceptable deviation, alerting can focus on changes requiring action. That is the foundation for building a clear, low-noise operational alerting strategy tied to user experience.

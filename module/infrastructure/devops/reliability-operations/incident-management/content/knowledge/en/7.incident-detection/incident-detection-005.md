# Tying Alerts to SLOs and Error Budget Burn Rate

> **Chapter:** Incident Detection  
> **Module:** `DEVOPS_INCIDENT_MANAGEMENT`  
> **Focus:** Using user-facing service quality indicators to decide **when to alert, page on-call, open an incident, mitigate, and verify recovery**, rather than reacting solely to CPU, memory, or instantaneous error thresholds.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **SLI**, **SLO**, **SLA**, and **error budget**, connecting each concept to critical user journeys.
2. Compute **error rate**, **remaining error budget**, **burn rate**, and budget consumption over a time period from illustrative data.
3. Explain why simple `error_rate > threshold` or `CPU > 90%` alerts cause noise or miss incidents; select an appropriate **multi-window, multi-burn-rate** (MWMBR) strategy.
4. Design PromQL queries and multi-window alert conditions with denominator checks, low-traffic handling, missing-telemetry checks, and user scope.
5. Separate paths for **urgent paging**, **investigative tickets/warnings**, and **trend tracking**, then connect them to incident classification, Incident Command, communication, recovery, and postmortems.
6. Propose improvements to SLOs, alerts, and runbooks when detection fires too late, pages too often, or fails to reflect actual impact.

## 2. Why Infrastructure Alert Thresholds Are Not Enough

Suppose the payment service has 36% CPU, spare memory, all pods `Ready`, and the API continuously returns HTTP 202. Yet 2% of checkouts are not confirmed within 2 minutes because callbacks are stuck. From an infrastructure view, the system looks healthy; for users, a critical payment action is failing.

Conversely, 92% CPU for a few minutes might be planned batch load causing zero increase in latency or user errors. If every CPU spike wakes on-call, responders gradually lose trust in the alerting system.

To separate **incidents causing active impact** from **risks to monitor**, we need a measurable quality objective:

- **Symptom signals:** are users completing tasks accurately, quickly enough, and completely?
- **Risk signals:** how fast is quality degradation consuming our allowable deviation?
- **Causal signals:** which infrastructure, dependency, configuration, or change could explain the symptom?

SLOs and burn rates primarily address the **first two questions**. Infrastructure metrics, logs, and distributed traces support root-cause investigation. Capacity-exhaustion or safety-risk predictive signals still need dedicated alert paths even before an SLO is breached.

## 3. SLIs, SLOs, SLAs, and Error Budgets

| Concept | Question | Example |
| --- | --- | --- |
| **SLI — Service Level Indicator** | What measures actual quality? | Ratio of valid checkouts completed accurately within 2 minutes |
| **SLO — Service Level Objective** | What quality target do we set, over what window? | At least 99.9% of valid checkouts meet the requirement over a rolling 30-day window |
| **SLA — Service Level Agreement** | What is the formal contract with customers/partners and the consequence of breach? | Contractual terms on availability, support, or service credits |
| **Error budget** | How many operations may miss the SLO within the window? | With a 99.9% SLO, at most 0.1% of valid operations are allowed to miss it |
| **Burn rate** | How many times faster than the allowed average rate is the error budget being consumed? | For a 99.9% SLO, a 1.5% error rate equals a 15× burn rate |

**Do not equate SLO with SLA.** An SLO is an operational reliability target; an SLA is a specific contractual or policy commitment. An internal SLO may be stricter than the SLA to detect degradation before breaching commitments, but contractual obligations must never be inferred directly from an internal SLO figure.

### 3.1. Formulas for Success-Ratio SLIs

With every valid operation classified unambiguously as `good` or `bad`:

\[
\mathrm{SLI}=\frac{\mathrm{good}}{\mathrm{good}+\mathrm{bad}}
\]

\[
\mathrm{error\ rate}=1-\mathrm{SLI}
=\frac{\mathrm{bad}}{\mathrm{good}+\mathrm{bad}}
\]

If the target SLO is \(S\), the **error budget ratio** is:

\[
B=1-S
\]

Given \(N\) total valid operations in the evaluation window, the allowable failed operations under a simple calculation is:

\[
\mathrm{error\ budget\ (events)}=N(1-S)
\]

A 99.9% SLO (\(S=0.999\)) over **1,000,000 valid operations** corresponds to **1,000 failed operations**. If 650 operations have already failed, roughly 350 remain, **assuming** total operations in the same window equal 1,000,000. With rolling windows and continuously shifting traffic, available budget changes with the actual denominator; it is not a fixed quota granted at the start of the month.

### 3.2. Request-Based vs. Time-Based SLOs Differ

**Request/event-based SLO:** e.g., 99.9% of valid checkout operations succeed over 30 days. The error budget is measured in **failed operations** out of total eligible operations.

**Time-based SLO:** e.g., the system passes availability probes across valid intervals for 99.9% of the time over 30 days. When `up/down` states are clearly defined over time, 0.1% of 30 days is approximately **43.2 minutes**. That 43.2-minute figure **cannot be automatically converted** into equivalent downtime for a request-based SLO: one minute at peak traffic affects vastly more users than one minute during quiet hours.

Never mix units between these two SLO types when calculating budgets, burn rates, or breach reports.

### 3.3. Selecting the Target Window

An SLO must specify:

- **Evaluation period:** e.g., 7 days, 28 days, 30 days; rolling window or fixed calendar period.
- **Valid unit:** request, logical transaction, session, job, synthetic interval, or service minute, depending on the goal.
- **Definition of "good":** latency, accurate result, completion condition, and deadline where needed.
- **Exclusion rules:** legitimate user input errors, bot/test traffic, operations canceled by the user before submission—must be agreed upon and auditable.
- **Measurement source:** client, gateway, service, domain events, or synthetic; rules for late-arriving data, missing telemetry, and retries.

Changing SLI/SLO definitions mid-stream makes burn rates and historical trends hard to compare. Every change must document its rationale, owner, effective timestamp, and impact on comparability.

## 4. Measure Events Accurately Before Designing Alerts

A burn-rate alert is only trustworthy if the SLI genuinely reflects critical journeys. Start with a specification table:

| Journey | `good` Condition | `bad` Condition | Measurement Point | Notes |
| --- | --- | --- | --- | --- |
| **Login** | Valid account gets a working session within deadline | Wrongful rejection, timeout, login loop | Client journey and auth completion event | Do not count legitimate wrong passwords as service errors |
| **Checkout** | Payment and order reach accurate final state within 2 minutes | Overdue pending, inconsistent state, or wrong processing | Domain event + reconciliation | HTTP 202 is not completion |
| **Search** | Useful results arrive within 800 ms | Timeout, wrong data, or past deadline | Client/API and business output | p50/p95 alone do not fully reflect `good` ratio |
| **Reporting data** | Data complete and no older than 5 minutes | Overdue, missing records, wrong watermark | Pipeline/domain measurement | A job reporting `SUCCESS` does not prove right output |
| **Public API** | Valid request returns accurate result within threshold | Server error, overload 429, timeout, or wrong output | Gateway and business validation | 4xx can be valid rejection or service-induced error |

Time thresholds in the table are educational only, not defaults.

### 4.1. Count Logical Operations, Not Misleading Retries

One user clicking "Pay" once may generate 4 HTTP requests due to retries. Counting all 4 as 4 operations distorts quality ratios. For checkout, use a logical operation ID to record **one final outcome** alongside deduplication rules.

For asynchronous processing, never wait indefinitely for a worker to finish before recording a failure: a job still lacking a result past its deadline is already a user-facing symptom. Design measurement to mark `bad` upon deadline expiration while preventing double-counting if the job completes late.

### 4.2. Segment Deeply Enough to Avoid Hiding Incidents

Track both overall SLIs and cohorts capable of failing independently: `service`, `region`, normalized `route`, `app_version`, `platform`, `provider`, and key tenant tiers.

For example, 98,000 operations via provider A achieve 100%, while 2,000 operations via B achieve only 70%. The whole service achieves 99.4%, yet **30% of customers using B** are failing. When sizing impact, inspect both **cohort error rate** and **affected operations/users**.

Avoid putting `user_id`, `session_id`, `request_id`, `trace_id`, emails, or paths containing personal IDs into metric labels; they increase cardinality and data exposure risk. When individual debugging is needed, use permissioned logs/traces with sensitive fields scrubbed.

## 5. Error Budget Burn Rate

### 5.1. Core Formula

Given target SLO \(S\) and observed error rate \(e\) in a corresponding window:

\[
\boxed{\mathrm{burn\ rate}=\frac{e}{1-S}}
\]

Setting \(S=99.9\%=0.999\), the error budget ratio is \(0.1\%=0.001\).

| Observed Error Rate | Burn Rate | Interpretation |
| ---: | ---: | --- |
| 0.05% | 0.5× | Consuming at half the allowed average budget rate |
| 0.1% | 1× | Exactly at the allowed average budget rate |
| 0.6% | 6× | 6 times faster than the allowed rate |
| 1.44% | 14.4× | 14.4 times faster than the allowed rate |
| 1.5% | 15× | 15 times faster than the allowed rate |
| 3% | 30× | 30 times faster than the allowed rate |

**Example:** out of 10,000 valid checkouts, 150 fail; error rate is \(150/10{,}000=1.5\%\). With a 99.9% SLO, burn rate is \(0.015/0.001=15\times\).

This expresses degradation speed **normalized to the SLO**, making it easier to compare across windows and targets. It does not by itself state how many users are affected, nor does it replace severity classification.

### 5.2. Connecting Burn Rate to Budget Consumed

If an SLO uses a **30-day** window and traffic is relatively evenly distributed, an error interval of duration \(t\) at burn rate \(r\) consumes approximately:

\[
\mathrm{budget\ consumed\ fraction}\approx
r\frac{t}{30\ \mathrm{days}}
\]

At a 14.4× burn rate lasting 1 hour:

\[
14.4\times \frac{1}{30\times24}=0.02=2\%
\]

That consumes roughly **2% of the error budget in one hour** assuming steady traffic. At 6× lasting 6 hours, the corresponding fraction is **5%**.

**Key caveat:** the time-based conversion above is exact for time-based SLOs, or an approximation for request-based SLOs when request rates are fairly steady. When traffic fluctuates sharply by hour, compute **actual event budget consumed** directly from the count of `bad` operations in the SLO window and its denominator.

For instance, if 75% of monthly checkouts happen during two peak days, one hour of errors on those days can burn most of the event budget even though the percentage error rate looks unchanged. Dashboards should therefore display both **burn rate** and **failed operations / remaining budget**.

### 5.3. Burn Rate and Remaining Error Budget Answer Different Questions

- **Burn rate:** if failures continue at the current pace, how fast is reliability degrading?
- **Remaining error budget:** within the target window, how much room remains for failed operations?
- **Severity/impact:** who is impacted, which business flow, and could irreversible harm occur?

A service nearly out of error budget may warrant extra caution around new deploys even when short-term burn rate is low. Conversely, a very high burn rate for a few minutes on a cohort with only 2 requests may need further verification, unless it involves safety-critical or high-risk transactions.

## 6. Why Single-Window Alerts Cause Noise or Misses

Suppose an on-call team sets a rule: "page immediately if the 5-minute error rate exceeds 1%."

- **Short-term noise:** a handful of requests fail in one minute due to client networks or random blips; the ratio flashes red then recovers.
- **Missing prolonged degradation:** a 0.4% error rate can far exceed a 99.9% SLO's budget yet never trip a static 1% threshold.
- **Very low traffic:** 1 failure in 2 requests creates a 50% error rate, even without enough evidence for a widespread outage.
- **Uneven traffic:** peak hours produce thousands of absolute failures at the same percentage as quiet hours, with very different impact.
- **Incident already over:** long-window error rate stays elevated due to historical errors, causing prolonged paging after recovery.
- **Missing telemetry:** queries returning no series may be misinterpreted as zero errors, or a dashboard holding the last value creates a false-green impression.

A strong strategy detects **large failures fast**, catches **small prolonged failures early enough**, and requires the signal to still be active before waking on-call.

## 7. Multi-Window, Multi-Burn-Rate Alerting (MWMBR)

MWMBR checks burn rate across both a **long window** and a **short window** simultaneously.

- **Long window:** avoids noise from brief spikes; reflects recently accumulated budget burn.
- **Short window:** requires the condition to be **ongoing**, helping alerts resolve faster after recovery.
- **Different burn-rate tiers:** high thresholds for urgent incidents, lower thresholds for prolonged degradation.

For a 30-day 99.9% SLO, refer to the following illustrative setup:

| Purpose | Burn Rate Above Threshold on **Both** Windows | Equivalent Error Rate | Estimated Budget Impact from Long Window | Illustrative Routing |
| --- | --- | --- | --- | --- |
| **Wake on-call: rapid burn** | `> 14.4×` over **1 hour and 5 minutes** | `> 1.44%` | ~2% of budget in 1 hour | Page / on-call |
| **Wake or escalate: sustained burn** | `> 6×` over **6 hours and 30 minutes** | `> 0.6%` | ~5% of budget in 6 hours | Page or escalate per service |
| **Ticket investigation: slow burn** | `> 1×` over **3 days and 6 hours** | `> 0.1%` | ~10% of budget in 3 days | Ticket, investigate, and monitor |

These are **reference parameters for a 30-day SLO**, not mandatory standards. All thresholds must be tuned to the journey, traffic scale, on-call rotation, transaction criticality, and observed noise.

> A 1-hour/5-minute pair does not mean errors must persist for a full hour before firing. The long window holds recent data and can cross the threshold much sooner depending on error severity; the short window confirms the issue is still active right now.

### 7.1. Scenario Walkthrough

| Scenario | Observable Result | Operational Decision |
| --- | --- | --- |
| 2 minutes of heavy errors then self-recovery | 5-minute burn rate spikes; 1-hour burn rate rises without necessarily exceeding 14.4× | Avoid immediate paging; verify actual impact, especially for critical transactions |
| 20 minutes of severe errors | Both 1-hour and 5-minute windows likely exceed 14.4× | Page promptly when both cross, verify impact, and open an incident if warranted |
| 0.8% error rate lasting several hours | 6h/30m pair can exceed 6× while 1h/5m stays under 14.4× | Catches prolonged degradation instead of missing it due to overly high urgent thresholds |
| Incident just recovered | Short window drops below threshold before long window | Alert auto-resolves quickly once short window recovers; still verify backlog and business outcomes |
| Telemetry disappears | Both queries may yield no samples or `NaN` | Use data-quality alerts and synthetics; never default to green |

### 7.2. Choosing Windows for Your SLO

If your SLO is 7 days or 28 days, do not mechanically copy 30-day window pairs. Derive thresholds from the **acceptable budget consumption fraction** and **desired detection time**:

\[
r=\frac{\text{budget fraction to alert on}}{\text{long window length}/\text{SLO window length}}
\]

For example, over 30 days, to alert when risking roughly 2% of the budget in one hour, \(r=0.02/(1/720)=14.4\times\). Then pick a short window (typically a small fraction of the long window) to confirm degradation persists, and validate against real historical data.

Systems with heavily skewed traffic also need **absolute failed operation counts** and urgent rules for rare high-risk transactions; time-based formulas alone are not enough.

## 8. Building Metrics and PromQL

### 8.1. Sample Metric Model

Assume a Prometheus counter:

```text
journey_outcomes_total{
  service="checkout-api",
  journey="checkout",
  result="good|bad",
  region="region-a|region-b"
}
```

**Data contract:**

1. Every valid checkout is counted exactly **once** when its final outcome is known, or resolved as `bad` if overdue.
2. `good` means accurate completion within the target time; `bad` covers timeouts, business errors, or failing outcomes.
3. `good` and `bad` are mutually exclusive; never double-count retries or late-arriving events.
4. Series for required labels must be initialized consistently; if `bad` is created only upon the first failure, `bad` queries may return nothing before then.
5. Each instance emits properly scoped counters; `rate()` should be computed per instance counter **before** `sum()` to handle counter resets.

Metric/label names are illustrative only; adapt them to real instrumentation, especially if SLIs rely on logical transactions or async batches.

### 8.2. Error Ratios Across Windows

```promql
# Checkout error ratio over 5 minutes (service-wide).
sum(
  rate(journey_outcomes_total{journey="checkout",result="bad"}[5m])
)
/
sum(
  rate(journey_outcomes_total{journey="checkout"}[5m])
)
```

```promql
# Error ratio by region over 1 hour.
sum by (service, region) (
  rate(journey_outcomes_total{journey="checkout",result="bad"}[1h])
)
/
sum by (service, region) (
  rate(journey_outcomes_total{journey="checkout"}[1h])
)
```

To view **burn rate** against a 99.9% SLO, divide error ratio by \(0.001\):

```promql
(
  sum(
    rate(journey_outcomes_total{journey="checkout",result="bad"}[1h])
  )
  /
  sum(
    rate(journey_outcomes_total{journey="checkout"}[1h])
  )
) / 0.001
```

### 8.3. Example 1-Hour and 5-Minute Alert Rule

The illustrative rule below preserves matching `service` and `journey` labels across long and short windows:

```yaml
groups:
  - name: checkout-slo-alerts
    rules:
      - alert: CheckoutFastErrorBudgetBurn
        expr: |
          (
            (
              sum by (service, journey) (
                rate(journey_outcomes_total{
                  journey="checkout",result="bad"
                }[1h])
              )
              /
              sum by (service, journey) (
                rate(journey_outcomes_total{
                  journey="checkout"
                }[1h])
              )
            ) > 14.4 * 0.001
          )
          and on (service, journey)
          (
            (
              sum by (service, journey) (
                rate(journey_outcomes_total{
                  journey="checkout",result="bad"
                }[5m])
              )
              /
              sum by (service, journey) (
                rate(journey_outcomes_total{
                  journey="checkout"
                }[5m])
              )
            ) > 14.4 * 0.001
          )
        labels:
          severity: page
          team: checkout-oncall
        annotations:
          summary: "Checkout SLO burning error budget rapidly"
          description: "Inspect SLI, volume, cohort, and runbook before coordinating."
```

This is an **illustrative Prometheus rule**, not ready for production as-is. Before deploying, validate syntax and evaluation against your Prometheus version, label set, minimum sample thresholds, missing-data handling, alert grouping, and notification routes. Add real dashboard/runbook links and map `team` to your live on-call system.

**Note on `and on(service, journey)`:** only matching `(service, journey)` series exceeding the threshold in **both windows** fire. If evaluating per `region`, keep `region` consistently on both sides and in the join clause; otherwise healthy and failing regions will be mixed.

### 8.4. Alerting on Prolonged Degradation

For the second tier, adjust thresholds and windows:

- Long window **6 hours** and short window **30 minutes**.
- Burn-rate threshold **6×**, corresponding to a **0.006** error ratio for a 99.9% SLO.
- Route according to urgency and operational practice, avoiding duplicate pages for the same incident.

```text
slow_burn =
  (error_ratio_6h > 0.006)
  AND
  (error_ratio_30m > 0.006)

fast_burn =
  (error_ratio_1h > 0.0144)
  AND
  (error_ratio_5m > 0.0144)

critical_page = fast_burn OR slow_burn
```

This pseudocode illustrates logic; configure your alert manager to **group, deduplicate, and inhibit** alerts sharing an incident so responders do not get multiple independent pages for one symptom.

### 8.5. Avoiding Misleading Alerts When Data Is Missing

If a flow has zero requests in a window, error rate is undefined. In Prometheus, the denominator may be 0, the `bad` series may not exist, or the metric may disappear completely; results can be infinity, `NaN`, or **empty vectors** depending on the expression and ingestion state.

Operations teams should add:

- **Traffic floor / minimum sample count:** e.g., `increase(journey_outcomes_total[5m])` large enough for a meaningful ratio, calibrated per service.
- **Metric export monitoring:** `up`, sample freshness, collector/exporter health, resets, or telemetry drops.
- **End-to-end synthetics:** detect failures during low-traffic periods when real users are scarce.
- **Dedicated escalation paths** for correctness bugs, duplicate transactions, data loss, or rare high-impact journeys.
- **Independent verification sources:** domain outcomes, RUM, support/partners so a broken exporter cannot create a false-green dashboard.

Never blindly enforce "require 1,000 requests" across every alert: that can hide low-traffic services or dangerous failures. Each journey needs an explicit strategy for sparse data.

## 9. Turning Burn Rate into Operational Action

Alert thresholds are **routing signals**, not final severity verdicts. Routing should reflect user impact and on-call responsibility.

| Situation | Signal | Appropriate Action |
| --- | --- | --- |
| **Sharp, ongoing quality drop** | High burn rate on short + long windows; meaningful volume | Page on-call, verify impact, consider opening incident and assigning roles |
| **Moderate prolonged degradation** | Slow burn above threshold for hours | Investigate within SLO-aligned timeframe; escalate if critical cohort or budget threatened |
| **Budget nearly exhausted, now stable** | Low remaining budget, low short-term burn rate | Review recent changes/risks, prioritize reliability work; do not treat as an active outage |
| **Single high-risk transaction** | Proof of double charge, data loss, wrong authorization | Escalate per specialized policy even without large sample counts |
| **Infrastructure nearing exhaustion** | Disk near full, DB connections saturating, queue spiking | Proactive alert to mitigate before user impact; do not wait for SLO breach |
| **Missing telemetry or stopped probes** | No samples, exporter down, synthetics halted | Address observability blind spot; verify via independent sources |
| **Small cohort severely broken** | Global SLI looks fine while region/provider SLI fails | Assess the affected cohort, user count, and criticality directly |

**Never deduce severity from burn rate alone.** Organizations set SEV1/SEV2 rules by function, user count, loss, duration, and workaround availability. Where policy is unclear, state verified impact, uncertain estimates, and the decision owner.

### 9.1. Actionable Alert Payload Template

```text
Alert: CheckoutFastErrorBudgetBurn
Service / environment: checkout-api / production
SLI: checkout confirmed accurately within 2 minutes
SLO: 99.9% over 30 days
Observed: 1h error ratio 1.5%; 5m error ratio 1.5%
Burn rate: 15x across both 1h and 5m
Volume: 12,000 operations/1h; 180 failed (illustrative)
Affected cohort: provider-b / region-a (verify)
First seen: <timestamp with timezone>
Owner: <on-call / incident commander if open>
Links: <SLI dashboard> <trace/log search> <runbook> <status>
Next action: verify impact and inspect callback backlog
```

Avoid putting customer names, card details, tokens, emails, or personal identifiers into shared alert bodies. Detailed lookups belong in properly permissioned tools.

## 10. Edge Cases Commonly Misconfigured

### 10.1. Low-Traffic Services

A service handling only 4 valid transactions per hour with 2 failures sees a 50% error rate and a 500× burn rate against a 99.9% SLO. The **percentage looks huge**, yet it does not automatically prove thousands of users are affected.

Options:

1. Include **failed transaction count**, total sample size, and confidence alongside alerts.
2. Run regular **synthetics** on critical journeys for independent measurement.
3. For critical workflows, use **event-based escalation** (a single wrong transaction or data loss may already be severe).
4. Consider time-based, batch, or job-frequency SLOs when event-based SLOs fit poorly; define new targets carefully rather than gaming numbers.
5. Consider longer evaluation windows or multi-point confirmation, without delaying response when high-risk evidence appears.

### 10.2. Sudden Traffic Drop

If users cannot even load the page to send requests, server-side error rates can **drop to 0** because requests stop arriving. Combine:

- **End-to-end journey** completion rate and journey start count.
- RUM, client errors, abandonment rate, and external synthetics.
- Request rate compared to hour/day baselines after checking business calendars.
- DNS/TLS/CDN health, user network paths, and telemetry health.

"Seeing zero errors" can mean **having zero observability**.

### 10.3. HTTP 200 with Wrong Results

Burn-rate alerts miss failures if `good` is defined merely as "HTTP 2xx." Checkout requires final confirmed states and reconciliation; reporting requires freshness and completeness; auth requires working sessions.

For asynchronous flows, measure against **per-operation deadlines** and handle late arrivals. Never let stuck pending jobs vanish from the denominator—otherwise the system artificially boosts its SLI as more jobs hang.

### 10.4. Multiple SLOs on One Service

One service may carry:

- API availability SLO.
- Critical journey latency SLO.
- Checkout correctness SLO.
- Data freshness SLO.

Each SLO has its own definition and error budget. **Never sum or average burn rates across different SLOs** into a meaningless "overall health score." Dashboards should show each objective separately and alert per journey, then deduplicate at the incident level.

### 10.5. Sudden Changes, Canaries, and Short Windows

A canary failing 1% of traffic may not push global SLIs over thresholds even when **100% of users in the canary cohort** fail. Use dedicated canary/rollout quality gates with minimum samples and blast-radius checks. Never rely solely on global alerts before ramping rollouts.

### 10.6. Burn Rate Returning to Normal Does Not Mean Full Recovery

The 5-minute window may look healthy right after a rollback, while queues still hold thousands of messages, stuck transactions remain unreconciled, or data stays stale. Closing an incident requires **user-facing recovery proof** and resolution of residual impact—not just seeing an alert rule auto-resolve.

## 11. Using SLO Alerts in Incident Management

```mermaid
flowchart TD
    A[SLIs and SLOs Instrumented] --> B[Burn-Rate / Special-Impact Alert]
    B --> C[On-Call Checks Denominator, Scope, Telemetry]
    C --> D{Significant Impact or Risk?}
    D -- Yes --> E[Classify Severity / Activate Incident Command]
    D -- Unclear --> F[Check Synthetics, Logs, Traces, User Reports]
    F --> D
    E --> G[Assign Owners for Investigation, Mitigation, Comms]
    G --> H[Execute Safe Rollback / Failover / Workaround]
    H --> I[Monitor Burn Rate, Cohort SLI, Backlog, Correctness]
    I --> J{Real Recovery Sustained?}
    J -- No --> G
    J -- Yes --> K[Finalize Timeline, Communicate, Postmortem, Update Runbook]
```

### 11.1. Questions for the First 10 Minutes

1. **Which alert?** Which SLI/SLO, burn-rate threshold, window pair, and start time?
2. **Is the data trustworthy?** Numerator/denominator, sample size, exporter health, metric resets, sampling, synthetics, measurement interval?
3. **Who is affected?** Journey, region, platform, version, provider, tenant group; how many wrong/failed transactions?
4. **Ongoing or past?** Is the short-window burn rate still elevated, did traffic drop, are fresh user reports arriving?
5. **What changed recently?** Deploys, feature flags, configs, certificates, dependencies, traffic routes, batch schedules.
6. **Who coordinates?** Who is on-call, service owner, Incident Commander, communications lead, partner liaison?
7. **What safe mitigation is immediately available?** Rollback, halt rollout, disable feature, reroute, block duplicate retries, drain queues.
8. **What confirms recovery?** Cohort SLI, synthetics, business outcomes, pending/backlog status, correctness, freshness.

**10 minutes is a practical guideline**, not a universal response SLA. For data-loss, financial, or safety risks, escalate immediately per policy even before enough data accumulates for a burn-rate calculation.

### 11.2. How the Incident Commander Uses SLOs

- Share an **impact summary** rather than just saying "we have a 14.4× alert."
- Assign someone to trace the **technical path** and someone to track **SLIs/budget** to see whether mitigations work.
- Gate system changes, rollbacks, or failovers and maintain the timeline.
- Ensure the **communications** lead shares consistent impact scope and confidence levels.
- Even after mitigations lower the burn rate, verify **residual impact** and closure conditions before closing.
- Feed detection timing, alert accuracy, noise, and blind spots into the **blameless postmortem**.

### 11.3. Sample Internal Status Message

```text
We have confirmed an increase in overdue checkout confirmations
starting around 09:12, concentrated in provider B in region-a.
Both 1-hour and 5-minute SLIs are breaching fast-burn thresholds.
Operations is inspecting callback processing and pending transactions.
There is no evidence yet that all providers or the whole system are affected.
Next update: [timestamp, timezone].
```

Customer-facing updates should use plain language covering **symptoms, scope, verified workarounds, and next update time**; omit "burn rate" jargon unless helpful to readers. Never state root cause before evidence confirms it.

## 12. Case Study: Checkout Rapidly Burning Error Budget

### 12.1. Hypothetical Context

The checkout service has an SLO of **99.9% of valid payment operations confirmed accurately within 2 minutes, over a rolling 30-day window**. Normal volume is ~12,000 valid operations/hour. After a callback change, operations for one provider start timing out in pending state. HTTP 5xx alerts stay green because the API returns HTTP 202.

All figures, timestamps, and thresholds here are **for learning only**.

| Time | SLI / Burn Rate | Other Signals | Action |
| --- | --- | --- | --- |
| **09:00** | Error rate ~0.05% (0.5×) | E2E synthetics normal | No incident |
| **09:05** | Callback change deployed | Change marker logged | Monitor rollout |
| **09:12** | Failures begin rising in provider B cohort | HTTP 5xx flat; callback logs show validation error | Do not conclude root cause yet |
| **09:18** | Last 5 minutes: 1,000 ops, 15 failed: **1.5% = 15×** | Provider B synthetic fails | Inspect SLI by cohort |
| **09:25** | Last 1 hour: 12,000 ops, 180 failed: **1.5% = 15×** | Both windows exceed 14.4× | Page, initiate incident flow by impact |
| **09:31** | Alert remains active | Traces/logs isolate callback; provider confirms no API change | IC assigns safe rollback and reconciliation owner |
| **09:40** | 5m burn rate begins dropping; cohort SLI improves | Retries throttled, consumer reprocesses events | Continue checking backlog |
| **10:10** | Short windows back to normal thresholds | Synthetics pass, pending transactions reconciled per runbook | Verify recovery and update users |

Assuming steady traffic of **12,000 ops/hour for 30 days**, total volume is ~**8,640,000 operations**, giving a 99.9% SLO error budget of **8,640 failed operations**. The 180 failures in one hour alone consumed roughly **2.08%** of this hypothetical budget. If actual monthly traffic differs from projection, recompute the budget using real counts rather than keeping 8,640 static.

### 12.2. What Each Signal Contributed

| Signal | Helped Answer |
| --- | --- |
| **Checkout outcome SLI** | At what rate are users missing timely confirmations? |
| **1h and 5m burn rates** | Is degradation fast enough and ongoing enough to page? |
| **Provider/region cohorts** | Who is impacted, and what did global metrics hide? |
| **Logs/traces** | At which step do callbacks fail, and what retries/timeouts/dependencies are involved? |
| **Synthetics / reconciliation** | Can external users complete the flow, and are stuck transactions fixed? |
| **Support/partners** | Real symptoms, unresolved user cases, and communication needs? |

### 12.3. Incident Decisions

- **Opening the incident:** severity based on critical payment function, transaction count, double-charge risk, and pending duration; burn rate served as supporting technical signal.
- **Mitigation:** controlled callback config restore/rollback, idempotency verification before replay, advising users not to retry payments while status is unclear.
- **Verification:** sustained provider B SLI recovery, passing synthetics, declining pending counts, backlogged transactions reconciled, and follow-up plan for any unfinished cases.
- **Postmortem:** improve end-of-checkout instrumentation, rollout controls, per-provider alerts, triage prompts, and callback-failure drills. The postmortem examines measurement limits and technical decisions without blaming individuals.

## 13. Pitfalls and Remedies

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| Using CPU/5xx instead of SLIs | Misses business and experience failures | Measure journeys, final outcomes, latency, correctness, and freshness |
| Picking arbitrary 100% or overly loose SLOs | Error budget fails to guide decisions | Align targets with user needs, risk, and real capacity |
| Counting retries as new operations | Distorts numerator/denominator | Track logical transactions, idempotency, and final outcomes |
| Using only a 5-minute error rate | Instantaneous noise or misses prolonged moderate bugs | Use short/long window pairs and tiered burn rates |
| Copying 30-day thresholds to a 7-day SLO | Budget burn miscalibrated to alert target | Compute thresholds from actual SLO window and protected budget share |
| Watching only service-wide burn rate | Masks failures by provider, region, or app version | Track critical cohorts and absolute failure counts |
| Requiring huge sample sizes everywhere | Misses rare but dangerous transactions | Separate rules for correctness/security and synthetics |
| Ignoring telemetry health | Empty dashboards misread as zero errors | Alert on missing data, check exporters/probes and independent sources |
| Summing SLO budgets across different units | False conclusions on reliability | Track each SLI/SLO and budget independently |
| Duplicate pages across fast/slow/cohort alerts | Wakes multiple teams for one incident | Group/deduplicate/inhibit in Alertmanager with clear ownership |
| Treating alert resolution as incident closure | Backlogs, wrong data, and affected users persist | Verify business recovery, SLIs, and real user journeys |
| Mapping burn rate to fixed severity | Misjudges impact/risk | Combine user count, function, consequences, duration, and policy |

## 14. Hands-On Exercise: Building an Alerting Strategy for a Payment API

### 14.1. Hypothetical Data

The `checkout` service has an SLO of 99.9% of valid operations completing on time over 30 days. Over the past 30 days there are **1,000,000** valid operations. Before the current incident, **600** failed operations were already recorded.

Recently:

- Over 1 hour: **12,000** valid operations, **180** failed.
- Over the latest 5 minutes: **1,000** valid operations, **15** failed.
- `GET /health` still returns 200 and CPU is under 40%.
- 90% of failures belong to provider B, while provider A is near normal.
- The callback queue holds some overdue pending transactions.

**Tasks:**

1. Compute the initial error budget for 1,000,000 operations and remaining budget assuming the prior 600 failures do **not overlap** the new failures and the 1,000,000 total already includes all data under review.
2. Compute error rate and burn rate over the 1-hour and 5-minute windows.
3. State whether the window pair exceeds 14.4× and why sample counts and cohorts must still be checked.
4. Propose one urgent alert path and one prolonged-degradation handling path.
5. Describe four impact-verification steps and two safe mitigation actions.
6. Specify incident closure conditions, data needed for the postmortem, and one runbook improvement.

### 14.2. Suggested Answers and Reasoning

**Question 1:** For a 99.9% SLO over 1,000,000 operations, the error budget is **1,000 operations**. With 600 prior failures before the incident window, remaining budget beforehand was 400. Adding **180 failures from the last hour** (assuming they fall inside the same 1,000,000 total and were not already counted) yields 780 total failures and **220** remaining. Check time boundaries carefully to avoid double-counting the latest 5-minute failures, because **those 15 failures are already inside the 180 1-hour failures**.

**Question 2:**

\[
e_{1h}=\frac{180}{12\,000}=1.5\%,\qquad
e_{5m}=\frac{15}{1\,000}=1.5\%
\]

\[
r_{1h}=r_{5m}=\frac{0.015}{0.001}=15\times
\]

**Question 3:** Both windows exceed 14.4×, meeting the **reference fast-burn criteria**. However, verify timestamps, metric quality, concentration in provider B, business-outcome SLIs, and double-charge risk before assigning final severity.

**Question 4:** Route 1h/5m fast burn > 14.4× to page; route 6h/30m slow burn > 6× at calibrated urgency with alert grouping for the same incident. Add separate rules for wrong payments and missing telemetry.

**Question 5:** Check affected transaction/customer counts, per-provider SLIs, callback traces/logs, synthetics, and reconciliation; consider a controlled callback config rollback or rollout halt, followed by safe idempotent replay. Never retry payments blindly.

**Question 6:** Close the incident once cohort SLIs and synthetics pass over a representative window, new errors stop, pending transactions are processed or explicitly owned, reconciliation finds no duplicate/wrong outcomes, and communications are updated. The postmortem logs impact, detection, page, mitigation, and recovery timestamps; update runbooks to check provider B and backlogs.

### 14.3. Follow-Up Question

Suppose an internal course service handles only **3 critical requests per day** and one fails. Burn rate against a 99.9% SLO would be huge. Should it page automatically using the same 5m/1h rule as checkout?

**Hint:** Do not apply it mechanically. Evaluate measurement reliability, transaction importance and deadlines, add synthetics or appropriate batch indicators, build escalation paths when one critical action fails, and avoid equating a 33.3% rate across 3 samples with a broad outage.

## 15. SLO-Based Alerting Implementation Checklist

- [ ] Critical journeys are selected from the user's perspective with explicit SLO owners.
- [ ] SLIs define valid operations, `good`, `bad`, deadlines, and retry/pending rules.
- [ ] SLOs specify targets, evaluation windows, data sources, exclusion rules, and change history.
- [ ] Error budgets use consistent units; failed requests are never conflated with downtime minutes.
- [ ] Dashboards show **SLI**, **remaining error budget**, **burn rate**, **total error count**, and operation volume.
- [ ] Short/long window strategies catch both urgent spikes and slow burns, calibrated to actual SLOs.
- [ ] Incidents can be sliced by region, version, provider, or key journey.
- [ ] Low/missing data, counter resets, telemetry lag, and zero-request edge cases are tested.
- [ ] Dedicated paths exist for data loss, correctness/security, stale data, duplicate transactions, and capacity.
- [ ] Alerts include context, owner, dashboards, logs/traces, runbooks, and deduplication.
- [ ] Incident procedures define severity decision makers, Incident Commander, communications, and update cadence.
- [ ] Recovery criteria verify user experience and business outcomes, including backlogged/residual impact.
- [ ] Runbooks have been drilled against sudden spikes, prolonged burns, single-cohort failures, and missing telemetry.
- [ ] Post-incident postmortems evaluate noise, detection latency, SLI blind spots, owned action items, and improvement verification.

## 16. Key Takeaways

**SLOs define the quality users need; error budgets quantify acceptable deviation; burn rate shows how rapidly that budget is being consumed.** Combining burn rates across short and long windows detects both urgent degradation and prolonged trickle failures with less noise than isolated technical thresholds. Still, formulas only work when measurements reflect **true success**, denominators are reliable, and affected cohorts are visible. Good alerts lead to clear action: verify impact, mobilize Incident Command as needed, mitigate safely, communicate consistently, and close incidents only once user experience and backlogged consequences are verified recovered.

# Role of SLI, SLO, and Error Budgets in Impact Assessment

When a payment service slows down and many users report failed transactions, operations teams must answer distinct questions: **How badly is the service actually degrading? Who is affected? Has degradation exceeded acceptable tolerance? Does this need an emergency response or continued monitoring? When is there enough evidence to confirm recovery?**

Infrastructure metrics like CPU, memory, or running pod counts aid diagnosis without directly answering all of those questions. In Site Reliability Engineering (SRE), three concepts—**SLI (Service Level Indicator)**, **SLO (Service Level Objective)**, and **error budget**—provide a frame of reference linking technical measurements to user experience and target reliability.

In the **Overview** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module, this trio supports everything from detection, impact classification, Incident Command, investigation, and mitigation to recovery validation, communication, blameless postmortems, runbook improvements, and drills. Keep one boundary clear from the start: **SLIs/SLOs and error budgets are vital evidence, not an automated machine dictating every SEV level or excusing user harm**.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Define SLIs, SLOs, and error budgets, and distinguish them from SLAs, infrastructure metrics, RTO, and RPO.
2. Design SLIs grounded in **user journeys**, explicitly specifying numerator, denominator, data sources, segments, and exclusions.
3. Calculate error budgets from SLO targets, time windows, and appropriate request denominators.
4. Explain **burn rate**, calculate concrete examples, and recognize limitations under uneven traffic.
5. Combine metrics with business evidence to assess impact, propose SEV, choose mitigations, and validate recovery.
6. Build principles for alerting, communication, and postmortems anchored in facts rather than a single chart.

## 2. What Are SLI, SLO, and Error Budget?

| Concept | Question Answered | Brief Explanation | Example |
|---|---|---|---|
| **SLI** | How well is the service actually performing as observed? | Specific measurement of a service flow's quality | Ratio of valid payments completed accurately within allowed time |
| **SLO** | What quality is desired, within what scope and timeframe? | Internal or team-agreed target for an SLI | At least 99.9% of valid transactions succeed over 30 days |
| **Error budget** | How much activity may miss the target before violating the SLO? | Allowable deviation under the SLO over the same sample and window | For a 99.9% SLO, max failure allowance equals 0.1% of measured sample |
| **Burn rate** | How fast is the error budget being consumed relative to allocation? | Ratio of observed error rate to allowable error rate | 2% error rate vs. 0.1% allowance → 20× burn rate |

A quick mnemonic:

> **SLI is the thermometer. SLO is the target quality to sustain. Error budget is the tolerance margin around that target. Burn rate tells how fast that tolerance is being spent.**

An SLI does not always have to be a percentage. It can be latency, data freshness, or another measure. However, to compute an error budget as a **good/bad** ratio, eligible units and **good** versus **bad** criteria must be cleanly defined.

### 2.1. First Example

For a checkout service:

- Unit of measurement: a **valid** user payment request.
- **Good event:** request yields accurate business outcome and finishes within target latency.
- **Bad event:** eligible request failing the good condition, including server errors, timeouts, or wrong business responses per SLI spec.
- **SLI:** good events / eligible events.
- **SLO:** SLI ≥ 99.9% over a 30-day window.
- **Error budget:** at most 0.1% of eligible events in the same window may be bad events.

Note: a request canceled by the client after the system persisted the transaction or an error from invalid card entry may need separate classification. **Denominator and good/bad rules must reflect what the service commits to deliver**, never arbitrarily excluding inconvenient failures to polish SLIs.

## 3. Start from User Experience, Not Dashboards

A useful SLI starts with the question: **What job are users trying to complete, and what conditions prove the service helped them succeed?**

Examples of user journeys:

| User Journey | Appropriate Quality Measure | Example Failure Conditions |
|---|---|---|
| Login | Share of valid login attempts receiving accurate results within target time | 5xx errors, timeouts, failing to issue session despite valid credentials |
| Payment | Share of eligible transactions yielding clear, accurate, timely results | Incomplete transactions, wrong status returned, result unknown past deadline |
| Search | Share of valid queries returning well-formed results within latency threshold | Query timeouts or errors |
| Async job processing | Share of jobs completing accurately before deadline | Stalled jobs, infinite retries, missed deadlines |
| Report updates | Share of updates delivering sufficiently fresh and accurate data | Reports staler than allowed threshold |
| Data read/write | Share of operations durably confirmed and accurately read back | ACK succeeds yet record missing or corrupted |

The emphasis here is **business outcomes**. An API can return HTTP 200 with corrupt payloads; a transaction can commit in the database while the user never sees status. If an SLI only counts 5xx errors, these failures slip past unnoticed.

### 3.1. Infrastructure Metrics Remain Useful, for a Different Role

Metrics like CPU, memory, replica counts, database connections, queue depth, and packet loss are great for **root-cause diagnosis or risk forecasting**. They are not automatically user-experience SLIs:

- High CPU on one node while load balancing holds: does not prove users are impacted.
- Normal CPU while billing logic misfires: users suffer heavily while resource dashboards stay green.
- Rising queue depth: could just be a normal traffic burst; you need **job age**, drain capacity, and business deadlines.

A sound measurement strategy pairs **user-facing SLIs** with infrastructure metrics to trace causes and pick mitigations.

### 3.2. Choosing Appropriate Measurement Points

Measurement sources can include:

- **Client-side:** errors users truly see, load times, and action completion. Must handle client offline drops, lost telemetry, or aborted sessions.
- **Ingress / API gateway:** covers most traffic, easy latency and HTTP status; may miss downstream business errors.
- **Application-level:** measures true business outcomes like completed orders; must ensure complete, deduplicated event emission.
- **Synthetic checks:** actively run test journeys to detect outages during zero traffic. Separate test traffic from real user impact.
- **Data reconciliation:** confirms final state at authoritative sources, especially for payments or async pipelines.

No single point is always enough. When combining sources, verify whether they measure **the exact same entity** or different journey stages.

## 4. Three Common SLI Families in Incident Response

### 4.1. Availability and Success-Rate SLIs

This is the ratio of eligible interactions completing with an outcome considered good.

~~~text
Success SLI = good_events / eligible_events
Error ratio = bad_events / eligible_events

If every eligible event is classified into exactly one of good or bad:
Error ratio = 1 - Success SLI
~~~

**Key condition:** the second identity holds only when every eligible unit is classified without double counting. Pending requests, lost telemetry, unknown outcomes, or exclusions need explicit rules.

Example: out of 100,000 eligible transactions, 99,850 meet good criteria. Success SLI is 99.85%, bad ratio is 0.15%. If the SLO requires 99.9%, this sample **misses the SLO**.

### 4.2. Latency SLIs

Latency can be expressed via percentiles (p50, p95, p99) or as the **share of eligible requests completing within a time threshold**.

Example of a ratio-based latency SLI:

~~~text
Latency SLI =
  eligible checkout requests completed accurately in <= 800 ms
  / total eligible checkout requests

Illustrative SLO: at least 99% of eligible requests complete within 800 ms,
over a 30-day window.
~~~

Counting good-request ratios maps directly into an error budget for requests exceeding 800 ms. Stating "p99 latency below 800 ms" describes quality differently; **do not convert percentiles into error counts without full distribution data and proper math**.

Define whether failed requests count as bad in a latency SLI or live in a separate availability SLI. Measuring latency solely on successful requests risks making the system look faster while failing more requests.

### 4.3. Freshness, Correctness, and Completion SLIs

For data pipelines and asynchronous jobs:

- **Freshness:** share of reports/records updated within bounds, e.g., no older than 10 minutes.
- **Correctness:** share of outputs verified accurate after reconciliation or business checks.
- **Completion:** share of jobs finishing accurately before their deadline.

For example, a data SLO "99.5% of observation points have sufficiently fresh reports over a 7-day window" uses **inspection timestamps** as its sample. Another SLO "99.5% of batches finish before deadline" uses **eligible batches** as its sample. They do not share a denominator, so error budget math differs.

## 5. Writing Precise SLI Specifications to Avoid Misjudging Impact

A single filter difference can make an SLI report "healthy" while users hit errors. Document each SLI with:

| Component | Question to Answer | Illustrative Example |
|---|---|---|
| **User journey** | Which journey is protected? | Checkout/payment confirmation |
| **Eligible population** | Which units count? | Valid production user transactions |
| **Good criteria** | When are expectations met? | Accurate result, single transaction, within deadline |
| **Bad criteria** | Which failures count? | Timeouts, server errors, overdue unknown outcomes, wrong states |
| **Exclusions** | Which cases are excluded and why? | Requests actively rejected for invalid input per spec |
| **Data source** | Where is data pulled from; can samples drop/lag? | Business events + gateway + reconciliation results |
| **Aggregation** | Computed per request, transaction, minute, or batch cycle? | Per eligible transaction |
| **Segments** | Which slices must be separated? | Region, tenant, payment method |
| **Window** | Which time span? | Rolling 30 days |
| **Owner** | Who maintains definition and reconciles numbers? | Checkout service owner with SRE |

### 5.1. Denominator Traps

**Missing requests that never reach the backend.** If gateway or DNS fails, pre-application failures never enter app metrics. App-level SLIs overstate real user experience. You may need ingress, client, or synthetic probes.

**Over-excluding cases.** Business errors might stem from bad user input—or from broken validation logic. Only exclude under published, verified, consistently applied rules.

**Zero traffic.** 100% success out of 0 requests is **undefined**; never treat it as proof the service works. Track traffic drops, synthetic checks, or independent signals.

**Double counting from retries.** One user action can spawn multiple requests. Request-level SLIs and business-transaction SLIs can diverge. For payments, understand idempotency, pending states, and retry counts.

**Telemetry lag.** Completion events may arrive minutes late, skewing near-real-time ratios temporarily. Define policies for late-arriving data and subsequent reconciliation.

### 5.2. Illustrative PromQL Example

Suppose an app exports counter **service_requests_total** with labels `service`, `eligible`, and `result`, where `result` is only `success`/`failure` for finalized requests. 5-minute error ratio:

~~~promql
sum(rate(service_requests_total{
  service="checkout", eligible="true", result="failure"
}[5m]))
/
sum(rate(service_requests_total{
  service="checkout", eligible="true"
}[5m]))
~~~

This query illustrates the idea; adjust to actual metric/label names and ensure series count identical entities. Handle zero denominators, missing data, low traffic, or pending states explicitly instead of blindly treating the output as true quality. Request error rates also do not automatically equal transaction error rates.

## 6. Setting SLOs: Targets and Measurement Windows

A good SLO contains at least: **specific SLI + target level + scope + measurement window**. Example:

> Among eligible production checkout payment transactions, at least **99.9%** must complete with accurate status over a **rolling 30-day** window. Measured from reconciled business events, with dashboards broken down by region and critical payment methods.

Do not pick an SLO arbitrarily just because 99.99% sounds professional. Consider:

1. **User expectations and tolerance.** A photo viewer tolerates degradation differently than money transfers or statutory deadline reporting.
2. **Architectural capability and historical baseline.** Setting unrealistic targets turns every day into emergency mode and destroys prioritization.
3. **Value of improvement.** Moving from 99.9% to 99.99% cuts allowable errors tenfold, often at major cost.
4. **Segments and dependencies.** A global SLO may need supplemental targets for critical flows/customers.
5. **Suitable windows.** 7 days suits certain operational loops, 30 days suits trend tracking; keep windows fixed instead of shifting them when numbers look bad.

### 6.1. Rolling Windows vs. Calendar Windows

- **Rolling window:** continuously recalculates over the preceding interval, e.g., past 30 days.
- **Calendar window:** fixed periods, e.g., first to last day of the month.

Both have trade-offs. Rolling windows avoid start-of-month cliff resets and reflect continuous health; calendar windows align neatly with periodic reporting. Always align on **calculation timing, late data, and overlapping windows**.

### 6.2. Request-Based vs. Time-Based SLOs

**Request-based:** every valid request/transaction carries equal weight; error budget scales with request volume.

**Time-based:** each eligible interval or check carries weight by design, e.g., share of minutes the service stays within threshold.

The two models reflect impact differently:

- A peak-hour burst failing many requests in 5 minutes burns **a huge chunk of a request-based budget**.
- A per-minute SLO may count those five bad minutes as five failed units regardless of per-minute volume.

Choose the model matching what users care about; **do not swap between them to make numbers look prettier**.

## 7. Calculating Error Budgets from SLOs

### 7.1. Formula for Success-Ratio SLIs

Let:

- \(N\) be total eligible requests/transactions in the window.
- \(S\) be the SLO target expressed as a ratio, e.g., 0.999.
- \(B\) be the maximum bad units corresponding to the error budget.

Then:

\[
B = N(1 - S)
\]

For integer counting, agree on rounding rules for thresholds and inequalities. With 1,000,000 requests and a 99.9% SLO:

\[
B = 1{,}000{,}000 \times (1 - 0.999) = 1{,}000
\]

Within the **same window and denominator**, the service has a budget of **1,000 bad requests**. If 600 bad requests occurred, remaining budget is:

\[
B_{\text{remaining}} = 1{,}000 - 600 = 400
\]

Budget consumed is \(600/1{,}000 = 60\%\); remaining is \(40\%\). If 1,050 bad events occur out of one million eligible events, success SLI is 99.895%—below the 99.9% SLO—and budget is overspent by 50 units.

### 7.2. Example Table Over 1,000,000 Eligible Requests

| SLO | Allowable Bad Ratio | Corresponding Bad Budget | With 600 Bad Events |
|---|---:|---:|---|
| **99%** | 1% | 10,000 | 6% of budget used |
| **99.9%** | 0.1% | 1,000 | 60% of budget used |
| **99.95%** | 0.05% | 500 | Over budget by 100 |
| **99.99%** | 0.01% | 100 | Over budget by 500 |

This is pure arithmetic, **not a recommendation that every service share the same SLO**. Different ratios represent different risk appetites selected per product goals.

### 7.3. Traffic-Dependent Budgets in Request-Based SLOs

For request-based SLOs, total eligible events in a rolling window **vary over time and traffic**. Before a window closes, budgets derived from traffic forecasts are merely **planning estimates**. Forecasting 1,000,000 requests and claiming "exactly 400 bad left for the month" breaks when actual traffic diverges.

When measuring, compute from **actual data within the same window**, supplying forecasts separately if coordinators need risk projections. Do not subtract today's bad events from a different window's budget.

### 7.4. Time-Based Budgets

If an SLO is defined directly as **99.9% of minutes in good state** over a hypothetical 30-day continuous window:

- There are \(30 \times 24 \times 60 = 43{,}200\) minutes in the window.
- Allowable bad portion equals \(43{,}200 \times 0.001 = 43.2\) minutes.

This illustrates a **time-based SLO where each minute is weighted by design**, not an automatic conversion from any request-based SLO into downtime minutes. If each whole minute is classified good/bad, integer minute budgets also depend on classification and rounding rules.

## 8. Burn Rate: Speed of Error Budget Consumption

**Burn rate** compares current failure velocity against the average failure rate sustainable under the SLO:

\[
\text{Burn rate} =
\frac{\text{Observed bad-event ratio}}{1 - \text{SLO target}}
\]

With a 99.9% SLO, allowable bad ratio is 0.1% (= 0.001):

| Observed Bad Ratio | Burn Rate | Meaning |
|---|---:|---|
| **0.02%** | 0.2× | Burning slower than sustainable average |
| **0.1%** | 1× | Burning exactly at sustainable average |
| **0.5%** | 5× | Burning 5× faster than sustainable average |
| **2%** | 20× | Burning 20× faster than sustainable average |
| **10%** | 100× | Very severe degradation per defined metric |

**A 20× burn rate does not mean 20% of users are affected.** It only means current bad ratio is 20× the SLO bad allowance. At 99.9% SLO, 20× burn rate equals a 2% bad ratio, assuming accurate measurement and classification.

### 8.1. Example: How Much Budget Does One Outage Consume?

Suppose complete stats for a 30-day window show:

- Total eligible transactions: **1,000,000**.
- Success SLO: **99.9%** → total budget **1,000 bad transactions**.
- Prior to the incident, **500 bad transactions** already occurred.
- During a **10-minute** incident, **10,000 eligible transactions** occurred, with **300 failures**.

We calculate:

1. **Incident error rate:** \(300 / 10{,}000 = 3\%\).
2. **10-minute burn rate:** \(3\% / 0.1\% = 30\times\).
3. **Budget burned by incident:** \(300 / 1{,}000 = 30\%\) of total window budget.
4. **Remaining budget before incident:** \(1{,}000 - 500 = 500\) units; the incident alone burned \(300/500 = 60\%\) of remaining budget.
5. **Post-incident:** total bad is 800 across the window; 200 units remain, or 20% of initial budget.

This is a **retrospective example on a completed window with 1,000,000 total traffic**. During an active incident, final period volume is unknown; projected consumption must be labeled as an **estimate**.

Why is this urgent? Not just because burn rate is 30×, but because **300 real user transactions failed in 10 minutes** and remaining budget shrank sharply. The IC must combine this evidence with transaction type, customer count, region, and data risk.

### 8.2. Relating Burn Rate to Time: Applicability Conditions

For an SLO spread evenly over 30 days (= 720 hours), if units **can be assumed** uniformly distributed in time, the fraction of budget burned over \(t\) hours is approximately:

\[
\text{Fraction of budget consumed} \approx
\text{Burn rate} \times \frac{t}{720}
\]

For example, **14.4× over 1 hour** equals \(14.4/720 = 2\%\) of a 30-day budget **under uniform distribution**. This mental model helps design alerts.

However, in services with heavy peak-hour traffic, 1 hour can hold a huge share of 30-day requests. Then **time ratios cannot accurately calculate request-based budget burned**. Use actual eligible/bad event counts and the same window's denominator. For time-based SLOs, compute according to chosen intervals and classification rules.

### 8.3. Burn Rate Differs from Raw Error Rate

A 1% bad ratio is **10×** against a 99.9% SLO, yet only **1×** against a 99% SLO. The SLO supplies context for deviation severity. Conversely, two services both burning at 10× can have vastly different absolute impacts if user counts, request volume, and feature criticality differ.

In incident updates, avoid stating only "burn rate 30×"; translate it into **error rate, affected transaction counts, scope, and trend**.

## 9. From SLIs and Burn Rates to Actionable Alerts

Good alerts tell on-call when to inspect or mobilize, while avoiding hundreds of duplicate alerts for one incident.

### 9.1. Why Use Multiple Windows?

- **Short windows** (e.g., 5 minutes) catch sudden spikes quickly, but are prone to jitter or outliers.
- **Long windows** (e.g., 1 hour) reflect sustained degradation, but react slowly if used alone.
- **Multi-window burn-rate alerting** pairs two observation spans to fire only when burn is both sizable and ongoing; tune for traffic volume and product traits.

Illustrative policy examples, **not universal thresholds**:

| Purpose | Long Window | Short Window | Intent |
|---|---|---|---|
| Catch extreme rapid burn | 1 hour | 5 minutes | React fast when both trend and recent state are severe |
| Catch sustained degradation | 6 hours | 30 minutes | Do not miss milder errors lasting several hours |
| Track slow long-term drift | 1–3 days | Corresponding shorter window | Feed reliability work before budget depletes |

An organization might reference **14.4×** for rapid burn as a starting parameter, then calibrate notification/paging policies with real data. Thresholds, windows, and pairing logic trade off sensitivity, detection latency, and false positives.

### 9.2. Distinguishing Pages, Tickets, and Dashboards

| Channel | When Appropriate | Expectation |
|---|---|---|
| **Page on-call** | Signal likely needs immediate human action to curb ongoing impact or urgent risk | Responder picks up, checks runbook, verifies impact, opens incident if warranted |
| **Ticket / action item** | Deviation needing improvement within days/weeks, low immediacy | Has owner, priority, and plan |
| **Dashboard / report** | Trend tracking, analysis, capacity/reliability planning | Trustworthy data with context |

Do not wake on-call over tiny fluctuations at negligible traffic, nor silence every alert just to lower page counts. Choose channels based on **actionability and cost of inaction**.

### 9.3. Illustrative Alert Logic Configuration

~~~yaml
# Conceptual illustration, not valid config for any specific monitoring tool.
slo:
  name: checkout_valid_payment_success
  target: 0.999
  window: rolling_30d
  good_event: eligible_payment_completed_correctly_and_on_time
  eligible_event: valid_payment_attempt

alert_policy:
  urgent_page:
    evaluate:
      - "burn_rate_1h >= 14.4"
      - "burn_rate_5m >= 14.4"
    combine: all
    additionally_check: traffic_volume_and_impact
    route_to: checkout_oncall
  sustained_degradation:
    evaluate:
      - "burn_rate_6h above team_defined_threshold"
      - "burn_rate_30m above team_defined_threshold"
    combine: all
    route_to: checkout_reliability_queue
~~~

This is a **policy sketch**, not copy-paste deployment code. Monitoring tools differ in syntax, window semantics, timeouts, and evaluation math. Test against historical data and drills to confirm alerts fire accurately without noise and route through working escalation paths.

## 10. SLIs/SLOs Inform SEV Classification Without Dictating It

**Severity (SEV)** evaluates impact and urgency of the **current incident**. SLO evaluates service quality over a defined measurement window. They relate but are not identical.

| Situation | SLI/SLO Evidence | Other Factors to Weigh | Decision to Consider |
|---|---|---|---|
| Payments failing fast across all regions | Very high error rate and burn rate | Core flow, transaction count, ambiguous money states | Likely SEV1 and Incident Command per policy |
| Total SLI passes yet one region cannot log in | Aggregation masks regional failure | Severe impact on that region's users | Open/escalate incident even if aggregate SLO passes |
| App has zero traffic overnight, synthetic check fails | Insufficient requests for real success ratio | Whole feature may be down before morning traffic | Verify via probes and risk; do not treat 0 requests as 100% healthy |
| SLO already breached by past errors, service currently healthy | Window budget is negative | No active ongoing impact | Prioritize reliability fixes; likely no new emergency incident needed |
| A key transaction duplicates despite 99.99% overall SLI | Percentage still looks good | Financial, data, compliance, and trust risk | Can trigger severe incident due to specific harm |

SEV should weigh **scale, degradation severity, feature criticality, duration, spread trend, data, and user obligations** together. Each organization sets its own thresholds and roles; there is no universal "burn rate X always equals SEV Y" table.

### 10.1. Masking Effects in Aggregated Data

Consider a window with:

- **Region A:** 1,000 transactions; 300 failed → error rate **30%**.
- **Other regions:** 999,000 transactions; zero failures.
- **Global total:** 1,000,000 transactions; 300 failed → error rate **0.03%**, i.e., **99.97%** success.

Against a 99.9% global SLO, the service still **meets its SLO for that window**, yet Region A users suffer heavy harm. Operations must inspect segments by region, tenant, transaction type, or meaningful journey. Refusing to open an incident solely from global SLIs leaves impacted user groups stranded.

### 10.2. Meeting a Target Does Not Guarantee User Safety

A billing bug, data integrity loss, wrong payload, or security flaw might touch a tiny fraction of requests yet cause huge harm. Error budgets **never permit** arguing "we still have 0.1% budget left so ignore it" to excuse such harms.

Conversely, an SLO missed due to past resolved incidents can justify freezing risky releases, reprioritizing reliability fixes, or reviewing architecture—without automatically demanding a SEV1 war room right now.

## 11. Using Metrics in Incident Command and the Response Lifecycle

~~~mermaid
flowchart TD
    A["Bad SLI, rising burn rate, synthetic check, or user report"] --> B["Triage: verify signal and impact scope"]
    B --> C{"Impact or risk warrants incident?"}
    C -- "Not yet" --> D["Monitor, inspect metrics, file improvement ticket if needed"]
    C -- "Yes" --> E["Declare, assign SEV, designate Incident Commander"]
    E --> F["Set mitigation goal and recovery criteria"]
    F --> G["Pick controlled action: rollback, feature flag, failover..."]
    G --> H["Re-measure segmented SLIs and verify user journeys"]
    H --> I{"Criteria met and stable?"}
    I -- "No" --> J["Update scope, hypotheses, risks, and actions"]
    J --> G
    I -- "Yes" --> K["IC confirms recovery, hands off remaining consequences"]
    K --> L["Customer update, postmortem, SLO/alert/runbook updates, and drill"]
~~~

In this flow:

1. **Detect:** burn-rate or SLI alerts page on-call; customer tickets and synthetic checks fill blind spots.
2. **Triage:** separate real failures from measurement bugs; compare global vs. segmented SLIs; check trends, dependencies, impacted counts.
3. **Declare and classify:** use quantitative facts to justify SEV while still weighing data and business impact.
4. **Investigate and mitigate:** track SLIs before/after each measure; check whether improvement is real or just denominator shift.
5. **Validate recovery:** SLIs meet acceptable thresholds, journeys and data consequences verified, observed for appropriate window.
6. **Learn:** compare true user impact start with alert/page timestamps; close blind spots with new metrics/guardrails.

### 11.1. What Dashboards Does an Incident Commander Need?

An incident dashboard should quickly answer:

- Core SLI of the affected journey: good/bad counts, eligible traffic, total bad count.
- Critical segments: region, customer, transaction type, old/new versions.
- Degradation start, alert fire time, and related changes.
- Burn rates over agreed windows and clearly defined remaining budget.
- Diagnostic metrics: latency, saturation, queue age, dependency errors, retries, DLQ.
- Recovery evidence: synthetic checks, business outcomes, pending/unreconciled data.

Do not cram every metric onto one page. An IC dashboard prioritizes **impact, trends, and next decisions**; investigators can drill into finer detail elsewhere.

## 12. Full Worked Example: Payment Outage and Mitigation Decisions

**Hypothetical context:** Checkout has a **99.9% 30-day** success SLO for eligible transactions. The system segments by region, logs deployment history, and follows Incident Command.

### 12.1. Pre-Incident and In-Incident Facts

Before peak hour, dashboards show:

- The 30-day window has accumulated substantial requests; the team uses actual counts to track budget and forecast remaining headroom.
- A timeout config rollout starts at **09:00**.
- From **09:05**, checkout transactions fail more often in one region.
- By **09:08**, multi-window alerts confirm threshold breach and page on-call.
- During a 10-minute analysis span, there are **10,000 eligible transactions** and **300 bad events** → **3%** error rate, **30×** burn rate against the 99.9% SLO.
- Support confirms users cannot complete orders; some client requests timed out while payment provider statuses remain unclear.

**Operational impact** is already severe enough despite unknown root cause. SEV classification considers impacted users/transactions, checkout's core role, regional segmentation, and duplicate transaction risk.

### 12.2. Decision Timeline

| Time (UTC+7) | Activity | Evidence and Goal |
|---|---|---|
| **09:00** | New timeout configuration deployed | Deployment event for correlation, not automatic causation |
| **09:05** | Failure rate starts rising in Region A | Regional SLI and business events |
| **09:08** | Burn-rate alert and customer reports | On-call verifies impact, estimates scope |
| **09:11** | Declare incident, assign SEV per policy; designate IC | Prioritize harm reduction and protecting ambiguous transactions |
| **09:15** | Communications lead sends first update | States known scope, safe guidance, next update time |
| **09:21** | Technical lead proposes rollback after checking compatibility | Logs risks, executor, and stop criteria |
| **09:26** | Rollback completes | Watch short/long SLIs plus end-to-end transaction results |
| **09:35** | SLIs and business checks improve markedly | Keep observing; do not close yet due to pending transactions |
| **09:44** | New transactions stable in tested regions; no new error signals | IC confirms restored for new flows with concrete evidence |
| **10:10** | Reconciliation team continues resolving pending transactions | Remaining fallout owned, support updated |
| **Afterward** | Postmortem and action items | Fix timeout tests, canary, alerts, and runbook |

Times, counts, and states are **illustrative data**, not an actual report.

### 12.3. Explaining SLIs to Non-SRE Audiences

Instead of saying only "burn rate 30×," the communications lead can translate facts into:

> **09:15 (UTC+7) – Investigating.** We have confirmed that a subset of users in Region A are experiencing errors completing checkout payments since approximately 09:05. In the latest measurement interval, failure rates on the affected flow increased significantly. Engineering has initiated mitigation measures and is checking transactions with unclear statuses. We will provide our next update at **09:30 (UTC+7)** or earlier if major changes occur.

Messaging rests on **verified impact and action status**, without speculating on cause or promising ungrounded fix times. Any advice against retrying ambiguous transactions must be vetted by the payments team as safe before publishing.

### 12.4. Using Metrics to Verify Recovery

The team can conclude the new payment flow is restored when:

1. Checkout good-event ratio in affected regions returns to agreed acceptable levels.
2. Actual latency, business outcomes, and safe test transactions meet criteria.
3. No signs of duplicate transactions or new regressions from the recovery change appear.
4. Pending transactions and backlog have counts, owners, and reconciliation plans.
5. Service stays stable across an observation period suited to system behavior.

**You do not wait for the rolling 30-day SLO to climb back above 99.9% to declare the current flow recovered.** An incident's impact can be over while the window SLO remains breached by past errors. Conversely, a passing rolling SLO cannot prove recovery if a segment is still broken right now.

## 13. Recovery Validation: Long-Term SLO vs. Current State Differ

This is one of the easiest mistakes when applying SLIs/SLOs in incidents.

**SLOs evaluate quality over a window**; recovery relies on **current evidence** of user journeys. For example, a 30-minute outage pulls a 30-day SLO down to 99.8%. After rollback, all new transactions succeed cleanly; the 30-day SLO stays below target for days until bad history rolls out of the window. That does not mean the service is still broken.

Likewise, a service holding a 99.95% 30-day SLO that hits mass write failures right now needs immediate rescue. Waiting until the 30-day SLO breaches to declare an incident is far too late.

### 13.1. Evidence Checklist

| Question | Data to Inspect | Pitfall to Avoid |
|---|---|---|
| Is the main flow working again? | Success SLI over right window, synthetic checks, end-to-end business checks | Relying solely on CPU or HTTP 200 |
| Have all key segments recovered? | SLIs by region/tenant/method | Looking only at global averages |
| Are data consequences resolved? | Pending transactions, replay queues, reconciliation, DLQ | Closing incident when 5xx stops while data stays broken |
| Any post-change recurrence? | Sufficient observation time, dependency and retry metrics | Declaring restored right after rollback |
| Any work needing handoff? | Tickets, bugs/problems, action owners, update times | Dropping tasks at shift handoff |

Good SLIs **support** verification; they never replace checking data correctness and actual user outcomes.

## 14. SLA, RTO, RPO, and Error Budget: Additional Constraints

| Term | Question Answered | Link to SLIs/SLOs During Incidents |
|---|---|---|
| **SLA (Service Level Agreement)** | What did the provider commit to customers/partners? | May involve notice obligations, service levels, or credits; not automatically identical to internal SLO |
| **RTO (Recovery Time Objective)** | Within what target duration must a function recover after disruption? | Guides recovery readiness; not proof the system actually restored |
| **RPO (Recovery Point Objective)** | If restoring data, what is planned max time-based data loss? | Bounds backup/failover choices; does not permit losing arbitrary transaction data |
| **SLI/SLO** | What quality is measured and what is the window target? | Quantifies degradation and compares to objective |
| **Error budget** | How much tolerance against SLO remains/is spent? | Provides risk context and reliability prioritization |

For example, a team has a 30-minute DR RTO, 99.9% availability SLO, and 15-minute support response SLA. Those numbers do not mean "every incident lasting 15 minutes is SEV1," nor do they allow promising a 30-minute recovery without real progress evidence.

**SLA** is a contractual commitment; **SLO** is typically an internal operating target. Organizations may set internal SLOs tighter than SLAs for safety margin, depending on product design.

## 15. Metric Biases and Side Effects

Impact cannot be well assessed if data is incomplete or metric misuse drives wrong behavior.

| Pitfall | Consequence | Remedy |
|---|---|---|
| Measuring only API 5xx | Misses business errors, bad data, or client timeouts | Add journey SLIs reflecting real states |
| Skipping user segmentation | Severe regional failure hidden by global stats | Monitor meaningful slices by region/tenant/flow |
| Treating 0 traffic as 100% success | Misses DNS, network, or telemetry outages | Synthetic checks, traffic-drop alerts, and ingestion checks |
| Treating forecast budget as exact | Wrong decisions when traffic fluctuates | Separate completed, live rolling, and forecast figures |
| Changing denominator/window post-incident | Destroys metric consistency and comparability | Lock definitions; version SLI/SLO changes with rationale |
| Auto-assigning SEV solely by burn rate | Ignores data risk/business harm or over-pages | Pair metrics with real impact assessment |
| Closing incident when rolling SLO improves slightly | Confuses long-term target with live state | Verify via near-real-time SLIs, end-to-end checks, and data |
| Punishing teams for negative budgets or high incident counts | Encourages hiding outages or excluding inconvenient samples | Use numbers to learn and prioritize system improvements |
| Watching error ratio without absolute counts | Misses true scale under high traffic | Track bad event count, eligible count, and affected segments |

### 15.1. When SLI Data Collection Fails

In some incidents, the monitoring pipeline itself breaks. Flag **uncertain metric quality** and lean on alternatives like synthetic checks, verified logs, transaction reconciliation, or support reports. Never report "zero errors" when an exporter stopped shipping samples; **missing data** is completely different from **no errors**.

## 16. Postmortem: Turning SLO Deviations into Lessons

Post-recovery, teams must examine not only **how much error budget was lost**, but why systems, measurement, and coordination failed to prevent harm.

A blameless postmortem can include:

1. **User scope and SLIs:** what broke, when, good/bad counts, affected segments.
2. **Budget and burn rate:** measurement method, window, consumption, data confidence.
3. **Timeline:** impact start, alerts, support reports, declaration, decisions, mitigation, restoration, and backlog cleanup.
4. **Failure mechanisms/contributing conditions:** changes, testing, monitoring, classification rules, rollback paths.
5. **What worked and didn't:** were alerts late/noisy, did IC have decision facts, did customers get accurate updates?
6. **Action items:** owners, due dates, and verifiable evidence.

Example of a useful conclusion:

> Aggregate checkout metrics failed to clearly detect Region A errors due to its small traffic share. Regional synthetic checks lacked full payment completion steps. Global error-rate alerting only triggered after support received multiple tickets. Segmented SLIs, end-to-end checks, and escalation drills are needed.

That leads to concrete actions:

| Action Item | Role Owner | Verification Criteria |
|---|---|---|
| Add per-region transaction success SLIs | Checkout/SRE team | Hypothetical data replay detects 30% Region A failure |
| Refine multi-window alerts and low-traffic rules | Observability/on-call | Historical replay lowers noise and catches scenario |
| Add canary with automated rollout halt | Release engineering | Faulty rollout drill halts prior to expansion |
| Update runbook on pending transactions and idempotency | Payment operations/on-call | Reconciliation drill completes with zero duplicate transactions |
| Standardize customer update templates | Communications/support | Drill delivers accurate message within target time |

**Blameless never means skipping accountability:** improvement owners must execute, verify, and report progress. Avoid simplistic claims like "on-call didn't watch the dashboard" when dashboards lacked needed metrics or escalation paths were missing.

## 17. SLI/SLO-Driven Operations Runbook Template

~~~text
RUNBOOK: Checkout SLI degradation / excessive error-budget burn

Trigger conditions:
- Multi-window burn-rate alert or severe drop in user SLI.
- Synthetic check confirms failure or support reports impact.

1. Verify:
   - Check eligible events, good/bad counts, traffic, and metric freshness.
   - Segment by region, tenant, payment method.
   - Cross-check end-to-end transactions, provider status, queues.

2. Assess impact:
   - Which users, which flows, start time, any data at risk?
   - Any active incident? Assign SEV and IC if criteria met.

3. Mitigate:
   - Check recent deployments/configs; pick rollback, feature flag,
     or suitable measure after assessing safety and compatibility.
   - Record executor, timestamp, risks, stop criteria, and rollback plan.

4. Verify recovery:
   - Segmented SLIs within acceptable thresholds; safe test transactions succeed.
   - No new errors, duplicate transactions, or uncontrolled backlog.
   - Adequate observation window and plan for remaining consequences.

5. Communicate / close:
   - Update status, confirmed facts, and next update time.
   - IC confirms restored; hand off tickets, data, and action items.
   - Postmortem, update SLIs/alerts/runbooks, and re-drill.

Sources to populate for real systems:
- SLI/SLO dashboard, metric source, deployment history, traces,
  support tickets, on-call roster, provider status, change policy.
~~~

Runbooks must specify fallbacks when **SLI data is incomplete**, and never tell responders to "wait until the error budget runs out" before acting. During runbook upkeep, verify access permissions, link accuracy, and data-impact scenarios.

## 18. Practice Exercises

### Exercise A — Calculating Error Budget

In a complete measurement window with **2,000,000 eligible requests**, SLO is **99.95%**. The team records **750 bad requests**.

**Task:** Compute error budget, remaining units, and percentage consumed.

**Reference answer:** Allowable error ratio \(1 - 0.9995 = 0.0005\). Budget \(2{,}000{,}000 \times 0.0005 = 1{,}000\) bad. Consumed \(750 / 1{,}000 = \mathbf{75\%}\); remaining **250 bad**, or **25%** of budget.

### Exercise B — Calculating Burn Rate

A success SLO is **99.9%**. Over 5 minutes, there are 20,000 eligible requests and 400 bad.

**Task:** Calculate bad ratio and burn rate; explain whether this automatically means SEV1.

**Reference answer:** Bad ratio = \(400 / 20{,}000 = \mathbf{2\%}\); burn rate = \(2\% / 0.1\% = \mathbf{20\times}\). This signals rapid degradation; **whether it is SEV1 depends on scope, journey, data risk, and organizational criteria**. Verify measurement and impact first.

### Exercise C — Global SLO Passed While Users Suffer

Out of 1,000,000 transactions, one region has 1,000 transactions with 250 failures. All other regions have zero errors. Global SLO is 99.9%.

**Task:** Why might an incident still be opened?

**Reference answer:** Global bad ratio = \(250 / 1{,}000{,}000 = \mathbf{0.025\%}\); global SLI **99.975%** stays above 99.9%. Yet the affected region suffers a **25%** failure rate. Inspect regional SLIs and real impact, opening or escalating an incident if criteria are met.

### Exercise D — 100% Dashboard with Zero Traffic

For 15 minutes, the success-rate metric displays "100%" because zero requests arrived; support reports many customers cannot reach the site.

**Task:** What data is missing and what is the right response?

**Reference answer:** Denominator may be 0, metrics may be missing, and failed requests never reached the backend. Check client/ingress/DNS, synthetic probes, telemetry freshness, and support reports. Do not infer health from a meaningless ratio; evaluate an incident from impact evidence.

### Exercise E — Rolling SLO Still Negative Post-Recovery

The outage ended and 100% of new business checks succeed, yet the 30-day rolling SLI remains below target from yesterday's incident.

**Task:** Can restored be declared? What else should be done?

**Reference answer:** Yes, **provided** user journeys work properly, stay stable, and consequences are handled/handed off per criteria. Distinguish current restored state from the breached rolling SLO window; continue postmortem and reliability work, avoiding claiming "all consequences are over" if backlog remains.

### Exercise F — High Burn Rate During Peak Hour

Request-based SLO is 99.9%. During one peak hour, 50,000 eligible transactions occur, with 1,000 bad. Someone applies "20× for one hour uses only 2.78% of the 30-day budget."

**Task:** Explain which calculation is accurate.

**Reference answer:** Bad ratio \(1{,}000 / 50{,}000 = \mathbf{2\%}\), burn rate **20×**. However, to find the share of a **30-day request-based error budget** consumed, you need actual eligible events **across that entire window**. The formula \(20 / 720 \approx 2.78\%\) only illustrates uniform time distribution; peak traffic makes that assumption diverge sharply.

## 19. Checklist for On-Call Responders and Incident Commanders

When assessing impact using SLIs/SLOs and error budgets, verify:

- [ ] Are **user journeys** and good/bad criteria clearly defined?
- [ ] Does the **eligible denominator** count completely without excluding inconvenient failures or double-counting?
- [ ] Do metrics have **fresh data and sufficient traffic**? If not, were alternative verification sources used?
- [ ] Are SLIs inspected **by region, tenant, journey, and version** when needed?
- [ ] Does the SLO have an agreed **target, scope, and measurement window**?
- [ ] Is error budget computed from **the same sample and window**, separating actuals from forecasts?
- [ ] Is burn rate explained using **error rate, affected user/transaction counts, and trend**?
- [ ] Did SEV assignment weigh **data safety, business consequences, and spread risk**, beyond SLO alone?
- [ ] Did you distinguish **current recovery goals** from long-term rolling SLO status?
- [ ] Do mitigations have an executor, risk check, before/after validation, and backout plan?
- [ ] Is restored status confirmed by **SLIs, business checks, and lingering consequences**?
- [ ] Do communications state verified facts/unknowns, safe guidance, and next update time?
- [ ] Does the postmortem review metric quality, alerts, runbooks, ownership, and next drills?

Remember this thought sequence when looking at a red graph:

> **SLI:** What quality are users actually experiencing?  
> **SLO:** How far does that quality deviate from agreed targets?  
> **Error budget and burn rate:** How fast is that deviation spending our risk tolerance?  
> **Incident management:** What action is needed right now to protect users and prove recovery?

The power of SLIs, SLOs, and error budgets lies in turning vague feelings like "the system is slow" into **quantitative evidence with context**. Paired with customer reports, business data, risk assessment, and Incident Command, they help DevOps/SRE teams judge urgency accurately, curb harm safely, and learn so services become more reliable after every incident.

# Detecting Incidents from User Metrics Instead of Monitoring Resources Alone

> **Scope:** Service Incident Management — the detection, impact assessment, and response activation phase. This lesson focuses on the question: *are users able to accomplish what they need, at an acceptable level of quality?*

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **user-visible symptoms** from **infrastructure health signals** and explain why monitoring CPU, RAM, disk, or pod count alone is not sufficient to detect service incidents.
2. Select and define Service Level Indicators (**SLIs**) for critical journeys: success, latency, correctness, data freshness, and transaction completion.
3. Turn SLIs and Service Level Objectives (**SLOs**) into impact-aware alerts while reducing false alarms, missed incidents, and low-traffic edge cases.
4. Use alerts as input to classify impact severity, organize Incident Command, communicate, verify recovery, and improve runbooks.

## 2. From "Servers Are Healthy" to "Users Are Failing"

Suppose the payment service has 32% CPU, 55% RAM, no pod restarts, and every server responds to health checks. However, 15% of users who just confirmed an order do not receive a payment completion status because a callback queue is stuck. Infrastructure dashboards may still be green; for customers, the most critical function is broken.

The opposite situation also happens: CPU on a worker group rises to 90% for a few minutes due to batch processing, yet the system autoscales, transaction latency does not change, and no one is affected. If alerts fire solely on CPU, the on-call team can be paged even though there is no user-facing incident.

**Principle:** detect and prioritize incidents based on **user impact or service commitments**; use infrastructure metrics to diagnose root causes, explain risks, and forecast impending incidents. The two signal groups complement each other.

| Signal Group | Answers the Question | Examples | Primary Role |
| --- | --- | --- | --- |
| **User symptoms** | Are users completing their task? | Order placement success rate, page load time, wrong responses, stale data | Impact detection, prioritization, and recovery verification |
| **Service signals** | How is the service processing requests? | API error rate, end-to-end latency, overdue queues | Isolating the problematic component |
| **Resource signals (cause/capacity)** | Why might errors occur, is there a risk of capacity exhaustion? | CPU, RAM, disk space, connection pool, saturation | Root-cause investigation, proactive incident prevention |

Not every user signal needs to be a revenue KPI. For internal systems, "users" can be engineers calling an API, CI/CD jobs waiting for results, or a downstream service depending on timely data.

## 3. Defining "Good" from the User's Perspective

### 3.1. Start from Critical Journeys

List 3–5 journeys whose failure would cause significant loss, for example:

- **Login:** legitimate users authenticate and reach the home page.
- **Search:** queries return usable results within an acceptable time window.
- **Ordering/checkout:** a purchase operation is recorded accurately, does not charge twice, and displays the final status on time.
- **Receiving data:** reports or pipelines publish complete data by the required deadline.

For each journey, specify the starting point, completion condition, eligible user cohort, errors under the service's responsibility, and maximum wait time. This definition determines whether the metric accurately reflects experience.

### 3.2. SLIs, SLOs, and Error Budget

| Concept | Meaning | Illustration with Checkout Journey |
| --- | --- | --- |
| **SLI — Service Level Indicator** | Measurement of actual quality from valid events | Ratio of valid checkout operations completed accurately within 2 minutes |
| **SLO — Service Level Objective** | Quality target over a time window | At least 99.9% of valid operations meet the SLI over 30 days |
| **Error budget** | Acceptable margin of deviation per the SLO | With a 99.9% SLO, at most 0.1% of valid operations may fail to meet it |
| **Burn rate** | Speed at which the error budget is consumed relative to the allowed average rate | A 2% failure rate corresponds to a 20× burn rate for a 99.9% SLO |

For a ratio-based SLI:

\[
\text{Success SLI}=\frac{\text{valid operations meeting the requirement}}{\text{total valid operations}}
\]

\[
\text{Error rate}=1-\text{Success SLI},\qquad
\text{Burn rate}=\frac{\text{observed error rate}}{1-\text{SLO}}
\]

For example, out of 10,000 valid checkout operations, 200 do not complete on time: the SLI is 98%, the error rate is 2%, meaning the error budget is being burned 20 times faster than the allowed rate for a 99.9% SLO. This is a strong signal even when CPU graphs look normal.

> **Note:** A 99.9% SLO and a 2-minute threshold here are only examples. Actual SLOs must be based on user needs, service commitments, historical data, and business risk; do not copy one threshold across all systems.

### 3.3. Selecting Appropriate SLI Types

| SLI Type | User Perspective | Measurable Examples | Common Pitfalls |
| --- | --- | --- | --- |
| **Availability / success** | Does a valid operation succeed? | Successful valid logins / total valid login attempts | Counting only HTTP 5xx; missing timeouts, browser errors, or HTTP 200 with failed transaction |
| **Latency** | How long must the user wait? | Ratio of searches returning useful results within 800 ms; p95 response time | Measuring only internal processing time while ignoring network, CDN, frontend, and external dependencies |
| **Correctness** | Is the result right? | Ratio of orders with accurate total amount and status | Equating HTTP 200 with a correct outcome |
| **Freshness** | Is the information recent enough? | Age of latest update does not exceed 5 minutes | Pipeline is still running, but data is delayed by hours |
| **Completeness / durability** | Is data complete and durably stored? | Ratio of events received and fully processed per batch ID | Looking only at processing throughput or green job status |
| **Critical journey** | Does the key sequence of steps finish? | Ratio of successful purchases from confirmation step to receipt delivery | Each individual API is green, but the overall flow breaks due to integration bugs |

There is no need to apply every SLI to every service. Choose a small number of metrics that are easy to interpret, have clear owners, are reliable, and tie directly to the journey's goal.

## 4. Designing Measurements That Reflect Users Accurately

### 4.1. Define the Denominator, Numerator, and Responsibility Boundary

A statement like "99% success rate" is insufficient without knowing 99% of what:

- **Denominator:** which operations qualify? Are bot requests, test traffic, invalid queries, or legitimate authorization denials included?
- **Numerator:** does success mean returning HTTP 2xx, having accurate data, or actually completing the transaction within the committed time?
- **Counting unit:** an HTTP request, a single attempt, or a logical business operation? Automatic retries can make one user action generate multiple HTTP requests.
- **Boundary:** measured from the browser, API gateway, processing service, or when the transaction is confirmed by a partner?
- **Segmentation:** does the service span multiple regions, tenants, devices, or app versions? A small broken cohort can be masked by the global average.

For instance, operations canceled by the user before submission may be excluded from the checkout SLI denominator; operations already submitted that time out with an unknown result must be tracked as *not met* until a clear final status is reached. Classification rules must be agreed upon with product and operations teams.

### 4.2. Collecting Data from Multiple Observation Points

| Measurement Source | What It Observes Well | Blind Spots to Compensate For |
| --- | --- | --- |
| **RUM / client telemetry** (measured from real user apps) | JS errors, page load experience, device/network, abandonment rate | Browsers blocking telemetry, sampling, ad blockers; users unable to load the page may emit no events |
| **API gateway / ingress** | Error rate, timeouts, latency at the service boundary | Cannot be certain whether the business outcome is right |
| **Business / domain events** | Payment confirmed, order created, data processed | Delayed or missing events, duplicate processing; KPI changes can also stem from user behavior |
| **Synthetic monitoring** (periodic simulated transactions) | Detects issues when real traffic is low, tests core step sequences | Does not fully represent every region, account, device, and real data |
| **Tracing, logs, resource metrics** | Transaction path, root cause, dependencies, and saturation | Cannot by themselves prove users completed the journey |

A strong design typically combines **server-side SLIs** for coverage, **RUM/synthetic** for an outside-in perspective, and **business events** for final outcomes. When sources conflict, inspect the measurement pipeline and telemetry quality before concluding users are fine.

### 4.3. Segmenting While Controlling Cardinality

Analyzing by deployment region, normalized route, device type, app version, or key tenant can expose incidents hidden by totals. For example, an overall 99.5% success rate can still mask 50% of customers in one region being unable to log in.

Only use metric labels with **bounded, manageable** cardinality such as `service`, normalized `route`, `region`, and `result`. Do not put `user_id`, `request_id`, URLs containing IDs, emails, or session IDs into metric labels because they explode cardinality and increase data exposure risk. Use traces/logs with appropriate access policies and retention when individual requests must be traced.

## 5. From Signals to Actionable Alerts

```mermaid
flowchart LR
    A[User Journey] --> B[Define Good / Bad Operations]
    B --> C[SLI by Service and Affected Cohort]
    C --> D[Compare SLO, Burn Rate, Guardrail Thresholds]
    D --> E{Significant Impact?}
    E -- Yes --> F[Alert with Impact Data]
    F --> G[On-Call / Incident Commander]
    G --> H[Investigate, Mitigate, Communicate]
    H --> I[Verify SLI and Journey Recovery]
    E -- Unclear --> J[Additional Observation / Check Measurement Quality]
    J --> C
```

### 5.1. Alerting on Symptoms and SLO Burn Rate

For services with sufficient traffic, alerting on **error budget burn rate** helps answer: could the current degradation rate breach the service commitment quickly enough to require action?

Reference example for a 30-day SLO:

- **Urgent level:** burn rate exceeds 14.4× across *both* 1-hour and 5-minute windows; prioritize paging the on-call engineer because the budget is burning rapidly.
- **Early warning level:** burn rate exceeds 6× across *both* 6-hour and 30-minute windows; investigate sustained degradation.

This is a commonly used multi-window alerting pattern, **not a mandatory default threshold**. It must be calibrated to SLO duration, criticality, traffic patterns, noise limits, and on-call response capacity. Combining long and short windows catches significant incidents while filtering transient spikes.

For low-traffic services, a single error can push the error rate to 100%. Combine **minimum sample counts**, affected user counts, synthetic probes, or dedicated alerting policies for rare high-risk operations; avoid relying solely on a percentage.

### 5.2. Symptom Alerts Go Beyond HTTP 5xx

- Alert on **timeouts** or transactions that do not reach a final state within an acceptable time, even if the gateway returns 200.
- Alert on **increased latency** from end-to-end measurements; for some services, the ratio of requests exceeding a user-tolerable threshold is more actionable than looking only at p95/p99.
- Alert on **stale data** even when pipelines and queues report healthy.
- Alert on **sudden drops in journey completion rate** after accounting for natural traffic fluctuations and business events.
- Alert on **missing telemetry**: sample count suddenly drops to 0, exporters stop sending, or synthetic probes stop running. "No recorded errors" may mean "no longer able to measure errors."

Capacity guardrails such as near-full disk, database connection exhaustion, or growing queues still need proactive alerts before users are impacted. They should carry distinct labels and routing from active user-impact incident alerts, depending on urgency.

### 5.3. Example SLI Measurement with Prometheus/PromQL

Suppose the system emits a counter `journey_attempts_total{journey="checkout",result="good|bad",region="..."}`. Each **valid logical checkout operation** is recorded exactly once when its final outcome is known; `good` means business completion within the target time. Pending operations past their deadline must be resolved as `bad` instead of disappearing from the denominator.

```promql
# Ratio of failed checkout operations over 5 minutes, service-wide.
sum(rate(journey_attempts_total{journey="checkout",result="bad"}[5m]))
/
sum(rate(journey_attempts_total{journey="checkout"}[5m]))
```

```promql
# Failure ratio by region; helps detect locally affected cohorts.
sum by (region) (rate(journey_attempts_total{journey="checkout",result="bad"}[5m]))
/
sum by (region) (rate(journey_attempts_total{journey="checkout"}[5m]))
```

```promql
# Observed burn rate for a 99.9% SLO (error budget 0.001).
(
  sum(rate(journey_attempts_total{journey="checkout",result="bad"}[1h]))
  /
  sum(rate(journey_attempts_total{journey="checkout"}[1h]))
) / 0.001
```

These queries illustrate **measurement semantics**, not production-ready alert rules. Before deploying to production, handle zero denominators, small sample sizes, late-arriving data, instrumentation faults, metric series gaps, and multi-window gating. Counters must be emitted consistently across instances, and `good`/`bad` classification must be mutually exclusive and exhaustive. If using `histogram_quantile()` for p95 latency, the histogram must cover the right range with enough buckets; p95 does not replace an on-time completion ratio.

## 6. End-to-End Example: Checkout Returns HTTP 200 While Users Fail

**Context:** the gateway returns HTTP 200 after accepting a payment request, but part of the callbacks from the payment provider go unprocessed. Users see an endless "processing" screen or do not know whether they have been charged.

| Observation | Before Incident | During Incident |
| --- | --- | --- |
| Application CPU | 30–40% | 30–40% |
| Gateway HTTP 5xx | Around 0.1% | Around 0.1% |
| Payments confirmed accurately within 2 minutes | 99.95% | 88% |
| Age of oldest unprocessed callback | Under 20 seconds | Over 8 minutes |
| User reports | Normal | Surge in tickets: "charged but no order" |

The numbers in this table are **hypothetical data for learning purposes**.

1. **Detection:** the "payments confirmed accurately within 2 minutes" SLI drops to 88%, far exceeding the allowed error level; the HTTP 5xx dashboard misses the symptom.
2. **Assessment:** the on-call engineer identifies this as a critical journey and records the start time, number of affected operations/customers, and affected regions and versions. Using this data, the team triggers the incident process at an appropriate severity.
3. **Incident Command:** the Incident Commander coordinates someone investigating callbacks, someone deploying mitigation, and a communications lead. Every technical hypothesis must be tied to impact evidence.
4. **Mitigation:** temporarily throttle processing or reroute the failing flow, restore the consumer, safely drain backlogged events, and verify idempotency before retrying; do not blindly re-charge payments.
5. **Recovery verification:** verify the on-time payment completion rate stays recovered over a sufficient window, reconcile transactions with the partner, process backlogged orders, and verify via a synthetic journey or controlled transaction. Dropping CPU or an empty queue is **not enough** to close the incident.
6. **Post-incident:** a blameless postmortem documents the detection gap, why HTTP 200 was misleading, SLI/alert changes, runbook updates, and callback-loss drills.

### Minimum Information Template in an Alert

```text
Name: High Checkout Completion SLI Burn Rate
Service/Journey: checkout — payment confirmation within 2 minutes
Started: <detection timestamp>; Region/Cohort: <verified labels>
Current SLI / SLO: <measured value, window> / <target>
Impact: <number of failed operations, rate, and affected user cohort>
Verification Sources: <SLI dashboard, synthetic, transaction reconciliation>
On-Call / Contact: <owner and escalation path>
Runbook: <link to verification, mitigation, rollback steps>
```

Do not include customer names, card details, or personally identifiable information in shared alert notifications. Use reference IDs and properly permissioned access when specific transactions need investigation.

## 7. Connecting Detection to Incident Management

A good alert must help the on-call team decide **whether to open an incident**, **who is affected**, **how urgent it is**, and **what first action to take**. Severity should not rely solely on burn rate: consider critical functionality, number/type of users, duration, regional scope, data correctness, risk of irreversible loss, and communication obligations.

| Phase | Practical Questions | Expected Outputs |
| --- | --- | --- |
| **Triage** | Is the metric trustworthy? Has impact already occurred or is it only a risk? Is impact concentrated in one cohort? | Summary of symptoms, sample count, and impact scope; decision to open/escalate an incident |
| **Incident Command** | Who commands, who investigates, who communicates? When is the next update? | Clear roles, timeline, and coordination channel |
| **Investigation** | When did the SLI change? Did any deploy, dependency, config, or traffic shift coincide? | Hypotheses tested against logs, traces, and infrastructure metrics |
| **Mitigation** | Can we rollback, failover, rate limit, disable a feature, or drain backlog safely? | Impact-limiting actions with assigned owners |
| **Communication** | Which users cannot complete what action? Is there a workaround? | Notice accurately stating scope, confidence level, and update cadence |
| **Recovery** | Are SLIs, synthetics, and business outcomes back to normal? Have backlog and stuck transactions been handled? | Evidence confirming experience recovery and impact end time |
| **Postmortem / Improvement** | Why was detection early/late? Which metric failed to reflect impact? | Action items with owners, due dates, verification criteria, and runbook updates |

Runbooks should clearly specify the SLI definition, dashboards, how to check for missing telemetry, segmentation queries, dependencies to inspect, safe mitigation options, escalation paths, and incident closure criteria. If the root cause is not yet identified, you can still communicate transparently about **verified symptoms** and investigation progress.

## 8. Common Implementation Pitfalls

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Alerting only on CPU/RAM/pod restarts | Misses business failures or pages when users are fine | Prioritize a few SLIs tied to critical journeys; keep resource alerts for capacity and investigation |
| Treating HTTP 200 as absolute success | Misses wrong results, stuck payments, stale data | Define business `good`/`bad` conditions and verify end-to-end |
| Looking only at global averages | Masks incidents in specific regions, devices, tenants, or versions | Segment dashboards appropriately while bounding cardinality |
| Tracking ratios without denominators | Error rate swings wildly at low traffic or becomes undefined at 0 requests | Use sample thresholds, synthetics, missing-telemetry alerts, and policies for rare transactions |
| Counting every retry as a new user | Inflates or distorts failure rate | Distinguish requests from logical operations; use operation IDs for safe deduplication |
| Relying on a single measurement source | Failures in the measurement system create false-green dashboards | Combine gateway, RUM, synthetic, business events, and telemetry pipeline monitoring |
| Alerting only on current errors without long-term quality tracking | Low-grade persistent errors exhaust the SLO | Use short/long windows, burn rate, and trend reporting |
| Closing incidents when infrastructure stabilizes | Users still wait on backlogs or unfixed wrong data | Establish recovery criteria based on SLIs and business outcome verification |

## 9. Hands-On Exercise: Designing Detection for a Service

**Scenario:** the login service has CPU, memory, and 5xx error metrics, yet users on one mobile app version cannot log in after an authentication flow change. The API returns 401/403, so the 5xx dashboard remains green.

Complete the following steps:

1. Write a definition of a **valid login attempt** and the user-visible success condition; distinguish genuinely wrong credentials from valid accounts being rejected due to a system bug.
2. Propose minimal SLIs for login success rate and login completion time. Define numerator, denominator, recording point, and rules for retries/timeouts.
3. Choose dimensions to slice separately, such as `app_version`, `platform`, `region`, while avoiding per-user labels.
4. Write alert logic based on SLO or error rate with sample-count conditions; add a synthetic check for the login flow using a test account.
5. Build a triage checklist covering the SLI dashboard, auth logs, config/deploy changes, affected-cohort comparison, owners, and recovery verification criteria.

**Suggested Answer:** Not all HTTP 401/403 responses should count as service errors, because an incorrect password is a valid rejection. However, 401/403 responses occurring for valid accounts due to token bugs, misconfiguration, or app version issues can constitute failures in the login SLI. Distinguishing them requires telemetry at the journey completion point and reliable diagnostic data. If a new version is failing, slicing by `app_version` detects it early even before the overall system crosses thresholds. You can mitigate by rolling back the relevant version/config, then confirm recovery using synthetic logins and real SLIs.

### Operational Readiness Checklist

- [ ] Each critical journey has an owner and a clear definition of a "good operation."
- [ ] SLIs specify numerator, denominator, measurement source, window, timeout/retry rules, and data quality checks.
- [ ] SLOs and alert thresholds are agreed upon by impact, accounting for low traffic and user cohorts.
- [ ] Alerts include impact, dashboard, runbook, on-call owner, and escalation path.
- [ ] External cross-checks (synthetic/RUM or domain events) and missing-telemetry alerts are in place.
- [ ] At least one drill has been run for **green infrastructure with a broken user journey**.
- [ ] Runbooks specify user-facing recovery evidence and how to handle backlogged transactions/data.

## 10. Key Takeaways

**Good incident detection starts with the user journey:** measure whether users complete tasks accurately, quickly enough, and with the right outcome. SLIs/SLOs turn that experience into clear signals; burn rate and cohort segmentation prioritize response; infrastructure metrics, logs, and traces uncover the cause. An incident should only be considered recovered when **the service quality users receive** has truly recovered and any backlogged side effects have been resolved.

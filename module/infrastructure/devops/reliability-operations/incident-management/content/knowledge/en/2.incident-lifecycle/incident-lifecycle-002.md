# Distinguishing Impact Start, Detection, and Declaration Timestamps

A service may begin returning errors at 09:02, the monitoring system may fire an alert at 09:07, and the on-call team may formally declare an incident at 09:14. These three milestones describe **three distinct events**. Recording all of them simply as "incident started" obscures how long users were affected before operations knew and before the response process was activated.

Within the **DEVOPS_INCIDENT_MANAGEMENT** module, distinguishing these timestamps is a foundational skill for organizing Incident Command, triaging impact severity, investigating, mitigating, confirming recovery, communicating in emergencies, and writing blameless postmortems. An accurate timeline also exposes weaknesses in monitoring, escalation, and runbooks during response drills.

**After this lesson, you can:**

- Distinguish **impact start time**, **detection time**, **incident declaration time**, and adjacent timestamps that are easily confused.
- Record milestones with clear sources, timezones, precision, and confidence levels.
- Compute detection, decision, and response delays under consistent conventions.
- Analyze timelines to improve alerting, on-call schedules, declaration workflows, and communication.

## 1. The Three Milestones to Distinguish

| Milestone | Question to Answer | Operational Definition | Example |
|---|---|---|---|
| **Fault/impact started** (`impact_started_at`) | *When did users or service commitments actually begin experiencing impact?* | Earliest identifiable time the incident caused real degradation per the service's impact criteria; sometimes re-estimated after investigation. | Checkout began failing significantly at 09:02. |
| **Detected** (`detected_at`) | *When was a meaningful signal first recognized according to the detection convention?* | Time the system or a human first recognized an anomaly corresponding to the incident, under an organization-wide definition. | SLI alert fired at 09:07. |
| **Declared** (`declared_at`) | *When did the response team formally declare an incident and activate the process?* | Time an authorized person or automated mechanism logged the incident, assigned accountability, and started the coordination/escalation cadence. | On-call declared SEV2 and created the incident at 09:14. |

**Core rule:** impact start describes **user impact**, detection describes **observability/recognition**, and declaration describes **an operational decision**. They must be stored separately even when they occur almost simultaneously.

There is no technical reason requiring the three timestamps to sit at fixed intervals. Good monitoring can detect within seconds; an on-call team can declare immediately upon being paged. Conversely, a silent bug on a business flow can persist for hours before a customer reports it.

### How Should "Fault Start" Be Interpreted?

In everyday conversation, "when the issue started" can refer to several different events:

1. **Defect introduced into the system** (`defect_introduced_at`): a deployment ships a bug, even before any user is affected.
2. **Trigger activated** (`triggered_at`): a feature flag is enabled, traffic surges, a certificate expires, or a dependency degrades.
3. **Actual impact started** (`impact_started_at`): user requests fail, latency exceeds acceptable limits, or data is processed incorrectly.

For reporting **how long users suffered impact**, the key milestone is `impact_started_at`, **not the deployment time by default**. For instance, a buggy release deploys at 08:55, but the faulty code path receives its first request at 09:02. If there was no impact before 09:02, measuring outage duration from 08:55 exaggerates user-facing downtime.

In another scenario, a background job writes corrupted data starting at 01:00, but customers only notice at 08:30. Impact start may be 01:00 even though the API returned HTTP 200 the entire time. Therefore, "impact" criteria must anchor on **business outcomes, data quality, and SLOs**, not just server status.

## 2. Adjacent Milestones That Must Not Be Merged into the Main Three

An incident timeline often includes related timestamps. They provide context, but they are not interchangeable:

| Common Field | Meaning | Do Not Confuse With |
|---|---|---|
| `first_alert_fired_at` | Monitoring rule first generated a related alert. | When a human read the alert or declared the incident. |
| `first_customer_report_at` | Support received the first report linked to the incident. | When impact actually started. |
| `notified_at` | Notification was dispatched to the on-call team or paging system. | `acknowledged_at`: the on-call responder accepted ownership. |
| `acknowledged_at` | On-call confirmed receipt and took ownership of investigating the signal. | `declared_at`: the incident was formally declared with severity and coordination. |
| `declared_at` | Organization declared the incident **inside the response process**. | `public_announcement_at`: notification sent to customers/the public. |
| `mitigated_at` | An action significantly reduced the impact. | `recovered_at`: recovery criteria have been verified. |
| `recovered_at` | Impact ended and the service is confirmed recovered. | `closed_at`: coordination closure, communications, and follow-up handoff completed. |

In particular, **"announcement/declaration" has two contexts** that must be named explicitly:

- **Declare an incident**: formal operational confirmation—for example creating `INC-2026-041`, setting severity, assigning an Incident Commander (IC), and opening a coordination channel.
- **Announce to stakeholders/customers**: publishing an incident notice via a status page, email, customer support, or relevant communication channels.

These two timestamps can differ. An organization might declare internally at 09:14 and send a customer update at 09:18. **Do not use `declared_at` as a proxy for when customers were notified** if you want to evaluate communication speed.

## 3. Complete Example: One Incident, Multiple "Start Times"

Suppose the checkout service handles online payments in region A. A new release introduces a bug in the routing path to the payment gateway. The timeline is reconciled after reviewing logs, alerts, and coordination records:

| Time (UTC+07:00) | Event | Milestone to Record |
|---|---|---|
| **08:55** | Buggy version deployed; no evidence of user impact yet. | `defect_introduced_at` or deploy event. |
| **09:02** | Checkout failure rate spikes sharply; traces and logs show the first failing request within incident scope. | **`impact_started_at`**. |
| **09:07** | Success-rate monitoring rule fires the related alert. | **`detected_at`** under the alert-based convention. |
| **09:09** | On-call acknowledges the page and checks signals. | `acknowledged_at`. |
| **09:14** | On-call/IC logs a SEV2 incident, opens the coordination channel, and notifies owning teams. | **`declared_at`**. |
| **09:18** | Status page updated with "Investigating checkout issues in region A." | `public_announcement_at`. |
| **09:25** | Faulty routing disabled; error rate drops markedly, though transactions still need reprocessing. | `mitigated_at`. |
| **09:38** | End-to-end payments verified, backlog drained, stability checked; IC confirms recovery. | `recovered_at`. |
| **09:45** | Recovery notice sent, post-incident monitoring handed off, emergency response channel closed. | `closed_at`. |

```mermaid
flowchart LR
    A["08:55<br/>Faulty deploy"] --> B["09:02<br/>Impact starts"]
    B --> C["09:07<br/>Detected"]
    C --> D["09:09<br/>On-call acknowledged"]
    D --> E["09:14<br/>Incident declared"]
    E --> F["09:18<br/>Customer notice"]
    F --> G["09:25<br/>Mitigated"]
    G --> H["09:38<br/>Confirmed recovery"]
    H --> I["09:45<br/>Closed"]
```

In this scenario:

- **09:02** answers "When did users begin experiencing impact?"
- **09:07** answers "When did the system/response team have a recognized detection signal under the convention?"
- **09:14** answers "When was the Incident Command mechanism activated?"
- **09:18** answers "When were customers first publicly notified?"

Engineering can restore the service by disabling the faulty feature without knowing the full root cause yet. When writing the postmortem, separate **when the root cause was identified** from these milestones, because root cause discovery may happen after the incident is closed.

## 4. Determining Impact Start Time: What Evidence Is Trustworthy?

`impact_started_at` is often the hardest timestamp to pin down. Systems may not instrument every business flow, alerts have evaluation lag, or errors may affect only a small segment. Combine multiple sources and clearly document the limits of inference.

### 4.1. Define the Scope and Criteria for "Impact"

Before picking a timestamp, clarify **which impact is being measured**: all checkouts, only e-wallets, one geographic region, users on an older app version, or a background job. A stray 5xx error at baseline levels does not automatically mark the start of an incident.

For example, a service always sees 0.1–0.3% errors due to legitimate user-cancelled requests. If at 09:02 the error rate jumps to 12% and stays abnormal, 09:02 is far more appropriate than the timestamp of an isolated 5xx at 08:48. This decision must rest on the service's **thresholds, SLIs, or agreed impact criteria**, rather than cherry-picking a timestamp to make a report look better.

### 4.2. Cross-Check Multiple Data Types

| Source | Helps Identify | Common Limitations |
|---|---|---|
| Application logs with request timestamps | First errors, error codes, transaction types, affected user scope. | Missing logs, clock skew, sampling, or unlogged business errors. |
| Distributed traces | Call path and dependency where slowdowns/errors began. | Sampling; distinguishing span start time from when the trace was ingested. |
| SLI metrics | Shifts in success rate, latency, continuity of impact. | 1–5 minute bucket resolution, scrape/collection lag, low traffic. |
| Business data | Unfinished orders/payouts, duplicate transactions, data mismatches. | Reconciliation may only run hours later. |
| Synthetic checks | Ability to execute a canonical flow at probe time. | Does not represent all regions, devices, and user scenarios. |
| Customer tickets | Real-world impact evidence and context invisible to monitoring. | Ticket submission time is usually **later** than when errors began. |
| Change, deploy, feature-flag audits | Trigger/hypothesis for when the fault appeared. | Temporal correlation does not prove when impact started. |

Do not assume that the time a log appears in a search tool is when the event happened. Distinguish:

- **Event time**: when the request/transaction/error actually occurred at the source.
- **Ingestion time**: when the pipeline received or stored the event; can lag due to buffering, retries, or network drops.
- **Query/observation time**: when an engineer saw the event on a dashboard or query result.

For example, a log records `event_time=09:02:13` but is not ingested into the central store until `09:05:40`. Using 09:05:40 for `impact_started_at` artificially shrinks detection delay. However, if server clocks are skewed, adjust or document the confidence rather than trusting raw log timestamps blindly.

### 4.3. Expressing Certainty Levels

The incident record should store `impact_started_at` alongside its **source and confidence level**. You can use:

- **Confirmed**: transaction logs, audit records, or complete telemetry show a clear timestamp within the defined scope.
- **Estimated**: inferred from metric buckets, sparse data, or cross-checking customer reports.
- **Unknown**: insufficient evidence to determine; record this gap as an observability improvement item.

If metrics show the 09:00–09:05 bucket degraded while detailed logs are missing, do not fabricate a second-level timestamp. Write:

> "Impact started **estimated within 09:00–09:05 UTC+07:00**; metric data has 5-minute resolution, insufficient to pinpoint to the exact second."

As deeper investigation proceeds, estimated timestamps can be **refined with an audit trail**. Never silently edit the timeline to match previously sent reports; state the reason and new source.

## 5. Determining Detection Time: Signal Appearance Differs from Human Response

An alert may fire before the on-call engineer unlocks their phone; a customer ticket may arrive before a dashboard alert fires. Therefore, organizations need an explicit convention for assigning `detected_at`.

### 5.1. Choose a Detection Convention Before Computing Metrics

Two common conventions:

1. **System-detected**: `detected_at` is when the first actionable alert/signal was generated and accurately linked to the incident.
2. **Human-recognized**: `detected_at` is when a human first recognized a meaningful anomaly from an alert, ticket, or direct observation.

No single variable name is used identically across all organizations. To avoid disputes when aggregating metrics, you can store **both**:

```yaml
first_signal_at: '2026-12-01T09:07:00+07:00'
first_signal_source: 'checkout_success_rate alert'
human_recognized_at: '2026-12-01T09:09:00+07:00'
acknowledged_at: '2026-12-01T09:09:00+07:00'
detected_at: '2026-12-01T09:07:00+07:00'
detection_convention: 'first actionable monitoring signal'
```

Under this convention, the alert firing at 09:07 and on-call acknowledging at 09:09 yields a **2-minute acknowledgment delay**, which is a separate issue from the **5-minute detection delay** measured from 09:02. If the organization uses the "human-recognized" convention, it must calculate from 09:09 and label that convention clearly.

### 5.2. Noisy Alerts and Missed Detections

Not every error log, metric spike, or alert counts as incident detection. For example, an unrelated high-CPU alert at 08:50 has no connection to checkout errors starting at 09:02; you cannot use 08:50 as `detected_at` merely because it happened earlier. Pick only the first **relevant and actionable** signal per agreed criteria.

If a checkout alert fired at 09:07 but was dismissed as a false positive, and customers only complained at 09:20, the postmortem must still record the 09:07 alert. Investigate whether the alert carried enough context to recognize the incident, who received it, and why it was overlooked. Depending on the convention, `detected_at` might be 09:07 or 09:20, but early warning evidence must never be silently erased.

### 5.3. Detection Before Impact Occurs

Predictive monitoring sometimes detects risk **before users suffer impact**: disk nearly full, certificate nearing expiration, or abnormal canary error rates before full rollout. If operations proactively declares an incident, `detected_at` or `declared_at` can be **earlier** than `impact_started_at`—or real user impact may never occur at all.

Such preventive events should be classified consistently under organizational policy (e.g., preventive incident, near miss, or operational event). Do not force timelines into a fixed order, and do not invent a fake `impact_started_at` just so formulas yield positive numbers.

## 6. Determining Declaration Time: The Decision to Activate Incident Command

`declared_at` is when a person or automated rule **formally activates incident response**, typically represented by an auditable incident record. For significant incidents, the record should contain:

- **Incident ID** and declaration timestamp (with timezone).
- **Provisional severity** based on actual or potential impact, such as SEV1 or SEV2.
- **Verified impact scope** and known unknowns.
- **Incident Commander or accountable owner** along with involved engineering teams.
- **Coordination channel**, current status, and next update schedule.

Example internal declaration message:

> **09:14 UTC+07:00 — DECLARED — INC-2026-041 (SEV2, provisional).** Region A checkout error rate elevated since ~09:02; detected via alert at 09:07. Investigating, cause not yet confirmed. IC: on-call ops. Next status update at 09:25.

You do not need a root cause to declare. Declaration is driven by **impact level and coordination needs**, and severity can be adjusted up or down as evidence arrives. This is especially important when a Communications Lead, Technical Lead, and Scribe must be assigned before multiple teams start modifying production.

### 6.1. Which Moment Counts as Declaration?

If a call starts at 09:10 with nobody yet taking coordination ownership, and an incident ticket is created at 09:14, the organization must define its convention: is declaration when **the decision to declare is stated** or when **the incident tool creates the record**? Prefer an automated, auditable source, while also noting the gap if a human decided earlier before the tool persisted it.

Example:

```text
09:11 IC posts in on-call channel: "Declare SEV2, I'm taking IC."
09:14 Bot creates ticket INC-2026-041 after an API connection error.
```

Under the "declaration decision time" convention, `declared_at=09:11`, `incident_record_created_at=09:14`. Under the "record creation time" convention, `declared_at=09:14` and 09:11 must be logged as a prior coordination event. Pick one convention for the team, document it in the runbook, and apply it consistently.

### 6.2. Do Not Confuse Incident Declaration with External Announcement

Customer communication depends on communication policies, impact scope, and approval owners. Status page updates are typically **later** than declaration, though occasionally support replies to a customer right before an incident is formally declared internally.

Example of two separate events:

```text
declared_at             = 2026-12-01T09:14:00+07:00
public_announcement_at  = 2026-12-01T09:18:00+07:00
```

Keeping them distinct lets you evaluate two capabilities: **internal coordination** and **responsible communication**. Do not use status page update times as a stand-in for declaration time, and do not treat ticket creation as having notified customers.

## 7. Calculating Delays: One Incident, Multiple Metrics

Let:

- `T0` = `impact_started_at`
- `T1` = `detected_at`
- `T2` = `declared_at`
- `T3` = `recovered_at`

When an incident's timeline follows `T0 ≤ T1 ≤ T2 ≤ T3`, the meaningful intervals are:

| Calculation | Suggested Name | Operational Question |
|---|---|---|
| `T1 - T0` | **Detection delay** / time to detect | How slowly did the organization recognize the impact? |
| `T2 - T1` | **Declaration delay** / time from detection to declaration | After knowing about the issue, how long did it take to activate response? |
| `T2 - T0` | **Time to declaration from impact** | How long did users suffer impact before the incident was declared? |
| `T3 - T0` | **Impact duration to confirmed recovery** | What was the total duration of impact until the service was confirmed recovered? |

Applying the example from Section 3:

```text
T0 = 09:02  |  T1 = 09:07  |  T2 = 09:14  |  T3 = 09:38

Detection delay           = 09:07 - 09:02 =  5 minutes
Declaration delay         = 09:14 - 09:07 =  7 minutes
Impact-to-declaration     = 09:14 - 09:02 = 12 minutes
Impact-to-recovery        = 09:38 - 09:02 = 36 minutes
```

These are **durations for a single incident**, not **mean** values. To report **MTTD** (mean time to detect), average `detection delay` across a set of incidents sharing the same convention, and state the sample and time period explicitly. Many teams also track median/p90/p95 because a few long incidents skew the arithmetic mean.

The name **MTTR** easily causes confusion because some define it as *mean time to repair*, others as *mean time to restore/recover*; and the starting point might be `detected_at` instead of `impact_started_at`. Therefore, reports must publish **the exact formula and which event serves as the anchor**. Never compare two teams if they use different definitions.

### 7.1. When Impact Start Is Only an Estimate

If `impact_started_at` falls somewhere in **09:00–09:05** and `detected_at=09:08`, the detection delay can only be bounded as **3 to 8 minutes**. Do not report "exactly 6 minutes" if the source data does not support that precision.

Internal dashboards can use an estimated timestamp flagged with `estimated`; when analyzing decisions, display the range and add an action item to improve telemetry.

### 7.2. When Timelines Do Not Follow the Standard Order

- **Detected before impact:** predictive risk alerts or canaries catch a fault before production users are affected. Mark as `preventive`/`near_miss`; do not clamp `detection delay` to 0 and count it as an outage that occurred.
- **Declared before error evidence:** the IC declares due to severe unverified risk; real impact is confirmed later. Preserve the declaration timestamp and add investigation details.
- **Unknown impact start:** store the field as `unknown`/`null` per schema rather than silently substituting `detected_at` without annotation.
- **Detected after impact ended:** a silent error surfaces only in next-day reconciliation; `recovered_at` may precede `detected_at`. Still investigate the data, assess consequences, and report per policy.

For exception cases, **duration formulas must have applicability conditions**, and metric aggregations should group them appropriately rather than massaging timestamps to look "clean."

## 8. Storing an Auditable, Handover-Ready Timeline

During shift handoffs, postmortem investigations, or discussions with customer support, the timeline must allow readers to **reconstruct events from evidence**. At minimum, each event should capture: timestamp, milestone type, source, recording person/system, confidence level, and description.

### 8.1. Illustrative YAML Record Sample

```yaml
incident_id: INC-2026-041
service: checkout
severity_at_declaration: SEV2
timezone_policy: 'Timestamps use explicit ISO 8601 offsets'

impact:
  started_at: '2026-12-01T09:02:00+07:00'
  confidence: estimated
  scope: 'Checkout in region A, abnormal error rate spike'
  evidence:
    - 'Success-rate query on dashboard'
    - 'Failed checkout traces starting around 09:02'

detection:
  detected_at: '2026-12-01T09:07:00+07:00'
  convention: 'First actionable monitoring signal'
  source: 'Alert checkout success-rate'
  acknowledged_at: '2026-12-01T09:09:00+07:00'

declaration:
  declared_at: '2026-12-01T09:14:00+07:00'
  actor: 'On-call Incident Commander'
  incident_channel: 'Coordination channel INC-2026-041'
  public_announcement_at: '2026-12-01T09:18:00+07:00'

response:
  mitigated_at: '2026-12-01T09:25:00+07:00'
  recovered_at: '2026-12-01T09:38:00+07:00'
  closed_at: '2026-12-01T09:45:00+07:00'
  recovery_evidence:
    - 'Checkout SLI stable throughout observation window'
    - 'Synthetic checkout succeeded'
    - 'Transaction backlog reconciled and drained'
```

The evidence entries in the example are abbreviated descriptions. In production systems, link to the dashboard state at incident time, log/trace queries, paging records, tickets, and decision records. For sensitive data, use access-controlled links and avoid placing customer information in public timelines.

### 8.2. Timestamp and Time-Source Rules

1. **Use timestamps with date, time, and timezone** (ISO 8601 with `Z` or an offset like `+07:00`). Never store bare strings like `09:14` in multi-day or multi-region records.
2. **Synchronize system clocks** and understand possible skew. If two systems are out of sync, use the more trustworthy clock or note the margin of error; never infer causality from a few milliseconds of difference.
3. **Distinguish event time, ingestion time, and observation time**; metric buckets must record their resolution.
4. **Preserve original values and revision history**: if `impact_started_at` moves from 09:05 to 09:02 after reconciliation, record who changed it, when, and with what evidence.
5. **State evidence status clearly**: verified, estimated, hypothesis, unknown. Postmortems can update investigation findings without rewriting what responders knew at response time.
6. **Do not use chat message send times as the timestamp for all events**: an engineer might post at 09:20 about an action executed at 09:17.

### 8.3. Recording Decisions During Incident Command

Useful single-line timeline format:

> `09:14+07:00 | DECLARED | On-call IC declared SEV2 due to 12% checkout failure in region A | evidence: dashboard/alert link | next update: 09:25`

During shift handoffs, incoming responders need to know **when actual impact started**, **what signal detected it**, **when it was formally declared**, and **who is currently accountable**. Accurate timestamps keep newcomers from guessing by scrolling through long chat threads.

## 9. Investigating Gaps Between Milestones to Improve Response Capability

Milestone gaps are not just KPI vanity metrics. They pinpoint **which stage of the process needs fixing**.

| Observation | What It May Reflect | Investigation / Improvement Action |
|---|---|---|
| Long `impact_started_at → detected_at` | Missing user-facing SLIs, poorly tuned thresholds, suppressed alerts, missing synthetic checks, or silent errors. | Add business-outcome tracking, check region/tenant coverage, reduce pipeline lag and alert noise. |
| Long `detected_at → acknowledged_at` | On-call missed page, wrong schedule, notification delivery failure, alert ignored. | Drill paging flows, configure automatic escalation, verify off-hours notification paths. |
| Long `acknowledged_at → declared_at` | Ambiguity over who may declare, unclear SEV criteria, time wasted debating root cause. | Clarify declaration thresholds, IC authority, notice templates, and escalation rules in runbooks. |
| Long `declared_at → public_announcement_at` | Unassigned communications role, missing message templates, slow approvals. | Standardize templates for impact/unknowns/next-update; drill coordination with customer support. |
| Long `mitigated_at → recovered_at` | Backlogs, data reconciliation, unstable system, or vague recovery criteria. | Add end-to-end checks, background-processing dashboards, and a recovery checklist. |

For instance, seeing a 27-minute detection delay **does not justify concluding "on-call reacted slowly"** if the alert did not fire until minute 25. The primary gap likely lies in service observability. Similarly, a long declaration delay is not necessarily individual indecisiveness: the runbook may lack declaration criteria, or the incident creation automation may be broken.

In a blameless postmortem, ask: "At that moment, **what evidence did the responder see, what authority did they have, and what tools supported them?**" rather than "Who should have known sooner?" The output should be action items with owners, due dates, and ways to measure effectiveness.

## 10. Tricky Scenarios and How to Handle Them

### Scenario A: Customer Reports Before Monitoring Fires

- 10:01: A customer attempts checkout and receives no confirmation.
- 10:04: Customer submits a ticket containing enough details to recognize the error.
- 10:08: Monitoring fires an alert.
- 10:12: On-call declares SEV2.

If investigation confirms impact started at 10:01, record `impact_started_at=10:01`. Under the "first actionable signal" convention, `detected_at=10:04` from the ticket—**not** 10:08 merely because monitoring is automated. Record `declared_at=10:12`; follow up on why customers detected the failure before alerting did.

### Scenario B: Late Detection of a Data Error

- 02:00: A batch job miscalculates balances for a group of transactions.
- 09:30: Reconciliation detects mismatched balances.
- 09:40: IC declares a data incident; engineering isolates the write path and investigates.

If verification confirms incorrect data started at the 02:00 batch, `impact_started_at=02:00`, even if customers have not filed complaints. `detected_at=09:30`; `declared_at=09:40`. Clarify **the scope of data requiring remediation** instead of relying solely on HTTP success rates. The timeline can be updated if earlier batches are also found faulty.

### Scenario C: Buggy Deploy Without Failing User Requests

- 13:00: A buggy version deploys to a canary with no live customer traffic.
- 13:05: Synthetic tests fail and on-call receives an alert.
- 13:09: On-call halts the rollout; zero production users are impacted.

13:00 is when the defect entered the environment; 13:05 is when the risk was detected. **Do not fabricate a customer impact start time.** Depending on policy, log a near miss or preventive incident; treat the canary's early detection as an operational success.

### Scenario D: Incident Declared Before Status Page Update

- 17:10: IC declares SEV1 and mobilizes engineering teams.
- 17:12: Communications Lead drafts a notice with verified scope.
- 17:15: Status page publishes update to customers.

`declared_at=17:10`; `public_announcement_at=17:15`. When analyzing communication latency, record **5 minutes** from internal declaration to external announcement using these two fields. Never overwrite `declared_at` with 17:15.

## 11. Checklist When Recording and Reviewing a Timeline

Before finalizing an incident record or handing data off to a postmortem, the owner should check:

- [ ] Recorded `impact_started_at`, `detected_at`, and `declared_at` separately rather than using an ambiguous "incident started" field.
- [ ] Separated `defect_introduced_at`/`triggered_at` from when **users actually suffered impact**.
- [ ] Detection timestamp follows the agreed convention; alert, ticket, notification, and acknowledgment times are preserved as needed.
- [ ] Declaration record includes incident ID, decision maker, provisional severity, scope, and source.
- [ ] Customer announcement timestamp is stored separately if external communication occurred.
- [ ] Every timestamp includes date/timezone, evidence, resolution, and appropriate confidence level.
- [ ] Estimated/unknown timestamps are marked as such rather than inventing false precision.
- [ ] Delay formulas and KPI definitions are stated explicitly, with exception timelines handled properly.
- [ ] If investigation updates any milestone, revision history and reasons remain traceable.
- [ ] Reviewed what the gaps suggest for improving monitoring, escalation, Incident Command, runbooks, and drills.

## 12. Self-Practice Exercises with Answers

**Exercise 1.** A dashboard shows transactions began failing at 11:03. An automated alert fired at 11:08, the engineer received the page at 11:10, acknowledged at 11:11, and declared an incident at 11:17. The team uses the convention `detected_at = first actionable monitoring signal`. Identify the three primary milestones along with detection delay and declaration delay.

**Answer 1:**
`impact_started_at=11:03`, `detected_at=11:08`, `declared_at=11:17`. Detection delay is **5 minutes**; delay from detection to declaration is **9 minutes**. `acknowledged_at=11:11` and `notified_at=11:10` are separate milestones.

**Exercise 2.** A deployment ran at 14:00; the system had no failing requests for 20 minutes. The first user error is verified at 14:20, a support ticket arrives at 14:26, and the incident is declared at 14:30. Can you record `impact_started_at=14:00` because the deploy contained the bug? If the organization uses "first actionable signal" as detection time, what is `detected_at`?

**Answer 2:**
**No.** `14:00` is the deployment or defect-introduction time; `impact_started_at=14:20` based on evidence. If the 14:26 ticket was the first signal sufficient to recognize the incident, `detected_at=14:26`; `declared_at=14:30`. Detection delay is **6 minutes**.

**Exercise 3.** Metrics with only 5-minute buckets show impact started somewhere in **16:00–16:05**, the system detected it at 16:09, and the incident was declared at 16:12. Should you report "detection delay was exactly 9 minutes"?

**Answer 3:**
**No.** Detection delay lies in the range **4–9 minutes** depending on the actual start time. The record must keep `impact_started_at` as an estimate or time range and cite the 5-minute metric resolution. The delay from detection to declaration is **3 minutes**, assuming those two timestamps were recorded accurately.

**Key takeaway:** "start" answers **when impact occurred**, "detection" answers **when a signal was recognized**, and "declaration" answers **when the organization formally activated response**. Recording each milestone accurately enables fair evaluation of monitoring capability, coordination decisions, and communication accountability, making postmortems and future drills genuinely useful.

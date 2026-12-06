# Standardizing Incident Opening Notices with Impact and Next Update Time

## Learning Objectives

After this lesson, learners will be able to:
- Write a concise, actionable internal incident opening notice aligned with Incident Command.
- Distinguish verified facts, hypotheses under investigation, and unknowns.
- Describe impact by service, user journey, region, cohort, time, and disruption level.
- Record severity per policy and explain impact using sourced metrics, scope, and timestamps.
- State response status, mitigation, owners, coordination requests, and next update time.
- Select appropriate audiences and channels while maintaining a single source of truth.
- Correct inaccurate information, update when scope changes, and hand off communications across shifts.
- Use templates, checklists, and drills to standardize communications in **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Why Standardize the Incident Opening Notice?

When a payment service starts timing out, teams may simultaneously receive alerts, customer support reports, dashboards, and partner notices. If each person sends a different version, readers will not know which incident is being coordinated, which journey is affected, what has been verified, who is in command, or when the next update will arrive.

An **incident opening notice** is the first message in the internal coordination channel to establish a shared picture, kick off the update cadence, and enable involved teams to act in an organized way. It is not a postmortem, and it does not wait for root cause confirmation before being sent.

In the **DEVOPS_INCIDENT_MANAGEMENT** module, an incident opening notice must answer five questions:

1. **What is happening?** Service, journey, and detection time.
2. **Who/what is affected?** Scope, level, evidence, and limits of current knowledge.
3. **What is the team doing?** Investigation status, mitigation, and responsible team.
4. **Who is needed to coordinate?** Owners, SMEs, business/security/support, or required decisions.
5. **When is the next update?** Specific time, timezone, and update channel.

> **Principle:** Send early once coordination is determined to be needed; state verified facts, current impact, ongoing actions, and next update time. If the cause is not yet known, state clearly that it is unknown.

### 1.1. How an Opening Notice Differs from an Alert and a Postmortem

| Information Type | Purpose | Key Content |
| --- | --- | --- |
| Alert | Flag a condition needing inspection | Metric/event, threshold, time, telemetry |
| Incident opening notice | Create shared awareness and coordination | Impact, scope, severity, status, owner, next update |
| Operational update | Update developments | Delta since prior notice, evidence, decisions, next steps |
| Stakeholder/customer notice | Help affected parties understand the state | Impact, workaround, next update time |
| Resolution notice | Confirm recovery within scope | Evidence, residuals, and monitoring |
| Postmortem | Learn and improve | Timeline, contributing factors, impact, actions |

An alert is not automatically an incident. One incident may involve multiple alerts. An opening notice is sent when the Incident Commander or on-call procedure determines that multiple people/teams need coordination, or there is significant impact or risk.

### 1.2. Who Owns the Notice?

- **Incident Commander (IC):** accountable for status, severity, decisions, and update cadence.
- **Communications/Scribe:** drafts, checks, sends, and records notices under IC direction.
- **Technical/Operations Lead:** provides technical evidence, scope, mitigation, and state changes.
- **Business/Service Owner:** confirms affected journeys, business impact, priorities, and workarounds.
- **Security/Privacy/Legal:** participates per procedure when data, security, legal, or notification obligations apply.
- **Support/Customer Operations:** supplies user signals and relays approved guidance.

In small incidents, the IC may send it directly. Regardless of who drafts it, one role must be accountable for reviewing content and maintaining the canonical source of truth.

## 2. When to Send an Incident Opening Notice

### 2.1. Send Based on Coordination Need, Not Complete Root Cause

Opening an incident may be warranted when:
- An SLI/SLO or critical journey is degraded.
- A dependency affects multiple services or user groups.
- There is risk of data loss, duplicate side effects, security/privacy, or correctness issues.
- Multiple teams must investigate or execute mitigation together.
- Prioritization, traffic shifts, pausing work, or stakeholder notification decisions are needed.
- The cause is unclear, yet scope/impact requires urgent coordination.

Do not wait for root cause. Open with status INVESTIGATING and state “root cause is currently being verified.”

### 2.2. Do Not Turn Every Alert into an Incident

Before sending, determine:
- Is there significant service impact or risk?
- Is coordination needed beyond a single on-call responder?
- Is a dedicated incident channel / source of truth needed?
- Are there actions or decisions others need to know about?

If it is just a self-recovering alert with no impact and no coordination needed, handle it under the alert/operational event procedure. If impact is unclear but requires investigation, open the incident with a conservative scope and update as data arrives.

### 2.3. Severity Can Change

Severity is the response priority level under internal policy. The opening notice should state current severity, classification time, the impact driving that classification, and the owner authorized to change severity.

Do not use severity as a substitute for describing impact. “SEV2” does not tell readers whether checkout, login, or batch jobs are affected.

## 3. Gathering Facts Before Writing

### 3.1. Minimum Fact Set

| Field | What to Verify | Example |
| --- | --- | --- |
| Incident ID | Official ID | INC-2026-0412 |
| Timestamp | Detection, estimated start, update time | 09:12 ICT |
| Service/journey | Service or user journey | Checkout payment API |
| Scope | Region, route, tenant tier, version, job class | Region A, payment authorization |
| Impact | Error type and effect | Elevated timeouts/5xx |
| Magnitude | Count/rate/percentage and denominator | 720/4,000 attempts |
| User/business effect | Which action is slow/failing | Payment confirmation delayed |
| Severity/status | Classification and state | SEV2 / INVESTIGATING |
| Evidence | Verified dashboard, alert, trace, support signal | Checked dashboard link |
| Action | Mitigation and state | Reducing worker concurrency |
| Owner | IC, technical lead, communications | Roles/teams per roster |
| Next update | Next update time | 09:35 ICT |

Not every field requires an exact value immediately. If reliable figures are unavailable, write “being verified” and name the source to be used. Do not invent estimates just to make the notice look complete.

### 3.2. Attach Timestamp and Source to Figures

Every number should answer:
- Over what time window was it measured?
- What is the denominator?
- What scope?
- Is the data mature or still pending?
- Which source provided it?

Good example: “Over the last 8 minutes, 720/4,000 payment attempts in region A failed or timed out per gateway metrics up to 09:20 ICT.”

Insufficient example: “About 20% of transactions are failing.”

If the metric measures attempts rather than unique customers, do not call it “20% of customers.” One customer can generate multiple attempts; a timeout also does not prove the provider did not perform a side effect.

### 3.3. Distinguish Fact, Hypothesis, and Unknown

| Label | Meaning | Phrasing |
| --- | --- | --- |
| **Verified** | Backed by evidence from a reliable source | “Gateway records elevated timeouts in region A.” |
| **Investigating** | Hypothesis being tested | “Team is checking potential link to provider latency.” |
| **Unknown** | Insufficient data to conclude | “Root cause is not yet confirmed.” |
| **Boundary** | Checked or unverified scope | “Same error pattern not observed in region B as of 09:20 ICT.” |

Do not turn correlation into causation. If provider latency rises at the same time as timeouts, state that both signals are being investigated together; do not conclude the provider is the cause until evidence proves it.

### 3.4. State Unknowns Clearly

Usable phrases:
- “Root cause is currently not confirmed.”
- “Number of unique affected users has not yet been determined.”
- “Some payment outcomes are still being reconciled; a timeout does not mean the transaction was not processed.”
- “Scope outside region A is being checked.”
- “No reliable recovery ETA yet; next update at 09:35 ICT.”

Do not replace unknowns with “expected soon,” “definitely caused by deploy,” or “no data was lost” unless verified.

## 4. Describing Impact Clearly and Within Bounds

### 4.1. Use the Scope → Symptom → User Effect Structure

An impact description should include:
1. **Scope:** service, route, region, cohort, version, or time window.
2. **Symptom:** timeouts, 5xx, latency, backlog, data mismatch.
3. **User/business effect:** which action is slow, failing, or unconfirmed.
4. **Magnitude:** figures, denominator, timestamp, and source.
5. **Boundary:** what is not currently affected or not yet verified.

Example:

“Checkout payment API in region A is experiencing elevated timeout rates. In the 8 minutes up to 09:20 ICT, gateway recorded 720/4,000 attempts timing out or failing. Users may not receive payment confirmation; final status of some attempts is being reconciled. The same error pattern has not been observed in region B in available data.”

This sentence describes impact without asserting that all transactions failed or all customers are affected.

### 4.2. State Functions Still Working

When helpful, note:
- Which journeys still work.
- Which regions/routes show no observed impact.
- Which workarounds are verified.
- Which functions are limited due to mitigation.

Example: “Checkout page remains accessible; some payment requests may time out. Do not resubmit payment requests multiple times when the previous transaction status is unverified.”

State only what was checked. “Login still works” requires a measurement source or verification; do not infer it from the checkout page loading.

### 4.3. Do Not Mix Impact with Root Cause

Impact answers “what is happening to the service/users.” Root cause answers “why.” The opening notice needs clear impact even when root cause is unknown.

Do not write:
- “Due to DB failure, 20% of customers cannot pay” if DB is only a hypothesis.
- “Provider captured funds without responding” if reconciliation has not run.
- “No data loss” if relevant data sources have not been checked.

You can write:
- “DB pool wait and provider 429s are both rising; causal relationship not yet confirmed.”
- “Payment outcomes are in an unknown state; team is reconciling provider references.”
- “No data mismatch detected within the scope checked so far.”

### 4.4. When Impact Cannot Yet Be Quantified

Use bounded qualitative scope:
- “Some requests on route X are timing out.”
- “Queue age is increasing; count of delayed jobs is being verified.”
- “A group of tenants in tier Y reported errors; no reliable denominator yet.”
- “Potential impact to transactions awaiting confirmation; team is reconciling.”

State the timestamp and the plan for obtaining figures. Update magnitude once a reliable denominator is available.

## 5. Severity, Status, and Certainty Level

### 5.1. Severity Under Internal Policy

An organization may use SEV1–SEV4 or another scale. Do not redefine the severity scale in individual messages. Use internal criteria covering:
- Impact level on critical services.
- Number/cohort of users.
- Disruption duration and business deadlines.
- Data correctness, security/privacy, and financial risk.
- Availability of workarounds.
- Spread scope and dependencies.

If severity is not yet finalized, record “classification in progress” per procedure; recipients still need impact and owners.

### 5.2. Status Is Not Severity

Reference statuses:
- **INVESTIGATING:** verifying scope, cause, and impact.
- **IDENTIFIED:** mechanism/cause sufficiently identified to choose an action.
- **MITIGATING:** deploying or evaluating mitigation measures.
- **MONITORING:** mitigation/recovery has taken effect, verifying stability.
- **RESOLVED:** recovery criteria within scope met and residuals handed off per policy.

A SEV2 incident can move INVESTIGATING → MITIGATING → MONITORING while remaining SEV2 until impact/criteria allow changing it. Do not mark RESOLVED merely because alerts cleared.

### 5.3. Severity and Scope Changes

When severity increases/decreases:
- State the new severity and time of change.
- State the evidence/impact driving the classification change.
- Record the decision maker per policy.
- Update the recipient list and update cadence.
- Preserve history; do not silently edit past notices.

When additional affected regions or cohorts are discovered, revise scope and clearly announce the newly confirmed boundary.

## 6. Structure of an Incident Opening Notice

### 6.1. Searchable, Classifiable Subject Line

A useful subject line:

`[INCIDENT][SEV2][checkout-payment] Elevated timeouts in region A — 09:20 ICT`

The subject line should include:
- INCIDENT tag to distinguish from routine questions.
- Current severity.
- Service/journey or incident ID.
- Short symptom/impact.
- Timestamp or link to incident thread.

Do not include personal data, tokens, payment references, or exploit details in the subject line.

### 6.2. Content Ordering

An opening notice should prioritize:
1. **Status:** incident ID, severity, status, timestamp.
2. **Impact:** service/journey, scope, symptom, magnitude, and boundary.
3. **Known / Unknown:** facts, hypotheses, unknowns.
4. **Actions:** mitigation underway, effectiveness state.
5. **Coordination:** IC, technical lead, teams needed.
6. **Requests:** specific actions recipients should take or avoid.
7. **Next update:** specific timestamp, timezone, and channel.

Put impact and next update where they are easy to see. Readers should not have to read a long technical paragraph just to learn which journey is affected.

### 6.3. Next Update Details Must Be Specific

A good commitment includes:
- Date if it could cross midnight.
- Time and timezone, e.g., `09:35 ICT (UTC+7)`.
- Update channel.
- Commitment to send an update even if there is no material change.

Example: “Next update at 09:35 ICT in #inc-2026-0412, even if there is no material change in impact.”

Avoid:
- “Will update soon.”
- “Updating when more info is available.”
- “In a few minutes” without a concrete time.
- Timestamps without timezones when teams span multiple regions.

If a recovery ETA cannot yet be forecast, do not invent an ETA. Next update is when the team will provide a status update, not a promise that the incident will be resolved.

### 6.4. Channels and Canonical Source of Truth

The notice should specify:
- Incident channel/thread as the place for technical updates and decisions.
- Incident record/ticket as the place for timeline and owners.
- Dashboard/status tool as the timestamped source of figures.
- Stakeholder/customer channels used under separate approval procedures.

Do not let discussions scatter across groups so each place holds a different status. Summarize important decisions from calls into the incident record or canonical channel.

```mermaid
flowchart TD
    A[Signal and initial verification] --> B{Incident needs coordination?}
    B -- No --> C[Handle as operational alert]
    B -- Yes --> D[Assign IC and incident ID]
    D --> E[Open channel and source-of-truth record]
    E --> F[Verify scope, impact, evidence and unknowns]
    F --> G[Draft notice with actions, owners and next update]
    G --> H[Check audience, privacy and accuracy]
    H --> I[Publish opening notice]
    I --> J[Update on cadence or material change]
    J --> K{Scope/status changed?}
    K -- Yes --> L[Publish delta or correction]
    L --> J
    K -- No --> M[Send next update at committed time]
    M --> J
    J --> N[Resolution and handoff notice]
```

## 7. Standard Incident Opening Notice Template

Copy and fill in the template; remove inapplicable fields, but never omit scope, impact, owner, or next update.

```text
[INCIDENT][SEV<level>][<service-or-journey>] <short impact> — <HH:MM TZ>

Incident ID: <ID>
Status: INVESTIGATING
Opened/updated: <YYYY-MM-DD HH:MM TZ>
Incident Commander: <role/name according to internal policy>
Technical Lead: <role/team>

WHAT IS HAPPENING
<One or two sentences describing the observed symptom and time range.>

IMPACT AND SCOPE
- Affected service/journey: <service, route, workflow>
- Scope: <region/cohort/version/tenant tier>
- User/business effect: <what users or operations experience>
- Magnitude: <count/rate/denominator/time/source, or "being verified">
- Not currently observed / not yet verified: <explicit boundary>

WHAT WE KNOW / DO NOT KNOW
- Verified: <facts and evidence>
- Investigating: <hypotheses, clearly labelled>
- Unknown: <material unknowns>

CURRENT ACTIONS
- <mitigation/action, owner, state: planned/in progress/effective>
- <what other teams should do or avoid>

COORDINATION
- Incident channel/thread: <link or channel>
- Support needed: <team/SME/decision>
- Updates are coordinated by: <role>

NEXT UPDATE
<YYYY-MM-DD HH:MM TZ> in <channel>, even if there is no material change.
Recovery ETA: <only if evidence supports it; otherwise "not yet available">
```

### 7.1. Short Version for Chat Channels

```text
[INCIDENT][SEV2][checkout-payment] Elevated timeouts in region A — 09:20 ICT

Impact: In the 8 minutes up to 09:20 ICT, gateway recorded 720/4,000 payment attempts timing out or failing in region A. Some users may not receive payment confirmation; attempt outcomes are being reconciled. Same error pattern has not been observed in region B in current data.

Status: INVESTIGATING. Root cause not yet confirmed.
Actions: IC coordinating; Operations reducing worker concurrency and checking provider/DB signals.
Note: Do not resubmit payment requests while prior transaction status is unverified.
Coordination: <incident channel/thread>; IC: <role>.
Next update: 09:35 ICT in <incident channel>, even if no material change.
Recovery ETA: No reliable basis to provide an ETA yet.
```

### 7.2. Version When Impact Figures Are Not Yet Available

```text
[INCIDENT][SEV?][<service>] Degradation being verified — <HH:MM TZ>

On-call team is investigating error signals on <service/route>. Scope and number of affected users are not yet determined; no reliable denominator is available to quantify yet. Incident Commander has been assigned and is coordinating with <team/SME>. Mitigation actions will be communicated once impact and risks are verified.

Next update: <YYYY-MM-DD HH:MM TZ> in <channel>, even if there is no material change.
```

### 7.3. Version for Incidents with Correctness/Security Risk

```text
[INCIDENT][<severity>][<service>] Pausing a flow to verify correctness — <HH:MM TZ>

Verified impact: <scope and observed condition>.
Risk under assessment: <possible duplicate/data exposure/corruption, clearly labelled as unconfirmed if so>.
Action: <pause/isolate/containment> is underway per incident procedure.
Request: Do not replay, manually retry, modify data, or share related payloads outside approved procedures.
Owner: <IC and data/security owner>.
Next update: <YYYY-MM-DD HH:MM TZ> in <channel>.
```

## 8. Reviewing the Notice Before Sending

### 8.1. Content Check

- Incident ID and severity are accurate.
- Service/journey name and scope are specific.
- Impact is stated in user/business language.
- Figures include denominator, time range, source, and timestamp.
- Facts, hypotheses, and unknowns are separated.
- No speculation on root cause, ETA, or data safety.
- Actions specify planned/in progress/effective.
- Owners and support requests are specific.
- Next update includes date/time/timezone/channel.
- Workarounds or actions recipients must avoid are noted if needed.

### 8.2. Readability Check

A reader not directly handling the incident can answer within 30 seconds:
- Which service is having an incident?
- Which users/activities are affected?
- How large is the impact and what is the scope?
- What is the team doing?
- Who is coordinating?
- When is the next update?

If not, shorten the technical section, move impact up front, and put details in a thread/dashboard.

### 8.3. Security and Privacy Check

Do not include in broad notices:
- Names, emails, phone numbers, addresses, or user identifiers.
- Payment/card data, tokens, credentials, API keys, secrets.
- Full payloads, logs containing sensitive data.
- Exploit details, undisclosed vulnerabilities, or information that could aid an attack.
- Partner information bound by contract/confidentiality.

Share evidence through access-controlled systems. If security/privacy/legal support is needed, use appropriate channels and procedures; do not attach sensitive data in open chat.

## 9. Selecting Recipients and Detail Level

### 9.1. Direct Technical Teams

Need service/component/region/version/dependency, alert/dashboard/log/trace links, impact/scope, mitigation/owner/next action, and changes requiring coordination. Keep sensitive details in access-controlled systems.

### 9.2. Leadership and Business Stakeholders

Need affected journey, customer/revenue/operational/deadline impact, magnitude and scope trend, verified workarounds, decisions/resources needed, and next update. Do not need stack traces or pod names unless relevant to a decision.

### 9.3. Support and Customer Operations

Need symptoms users see, what is verified / cannot yet be promised, approved workarounds, ticket logging/escalation procedures, and consistent responses. Do not instruct support to tell users to repeat payments/resets/retries with side effects while status is unclear.

### 9.4. Security, Privacy, and Legal

When security/privacy indicators appear:
- Notify under incident/security response policy.
- Restrict audience on a need-to-know basis.
- Preserve evidence per procedure.
- Do not conclude whether there was or was not a data breach before verification.
- Let security/privacy/legal owners decide external notification obligations and wording.

A technical incident opening notice does not replace data breach notification procedures or legal obligations.

## 10. Update Cadence After the Opening Notice

### 10.1. Commit to Cadence in the First Notice

Choose cadence by severity, volatility, and rate of change:
- High-impact/expanding incident: update more frequently per incident policy.
- Stable ongoing investigation: fixed cadence, e.g., 15–30 minutes.
- Monitoring incident: cadence can be longer, stating conditions that change the cadence.
- Hard safety/security event: update per dedicated procedure.

Intervals are examples, not replacements for internal policy. What matters is keeping the committed milestone or proactively sending a notice if rescheduling is needed.

### 10.2. Every Update Must State What Changed

Structure:
1. Timestamp and status.
2. Impact/scope changes since previous notice.
3. New evidence.
4. Actions completed / in progress.
5. Remaining risks or unknowns.
6. Next update time.

If there is no change:
“No material change in scope/impact since 09:20 ICT. Team continues checking provider outcomes and DB pool; next update at 09:50 ICT.”

Do not re-send the entire opening notice as if it were a new update. Keep a summary and state the delta.

### 10.3. Update Immediately on Material Change

Do not wait for the next cadence slot if:
- Severity increases.
- Impact spreads to a new region/journey.
- Mitigation takes effect or fails.
- Data/security correctness risk is confirmed.
- A new approved workaround is available.
- ETA changes significantly or new evidence supports one.
- Incident transitions to MONITORING/RESOLVED.

After an early update, reset the next update time and state it clearly.

### 10.4. No Reliable ETA

Provide an ETA only when the technical plan is clear, dependencies/propagation are understood, verification time is factored in, and an owner is accountable. Otherwise, state “no reliable ETA yet” and commit to the next update time. This is more useful than a guessed number.

## 11. Updating Scope, Corrections, and Information Versioning

### 11.1. Scope Expansion or Narrowing

When scope changes, record:
- Previous and new scope.
- Data confirming the change.
- Effective time.
- Whether severity changed.
- New teams/audiences needing notification.

Do not delete history. Keep the prior notice and post a new timestamped notice.

### 11.2. Correcting Inaccurate Information

If wrong figures or facts were sent:
1. Post a clear correction in the same channel.
2. State precisely where the previous figure/statement was wrong.
3. Provide the verified value, denominator, time range, and source.
4. State impact on prior decisions if any.
5. Update the incident record and notify groups that received the old version.
6. Do not silently edit or fix only the source document.

Example:
“Correction 09:42 ICT: The 09:20 notice stated 720/4,000 attempts. After deduplicating telemetry, the verified figure is 680/4,000. Severity and region A scope remain unchanged.”

### 11.3. Avoiding Multiple Sources of Truth

Each incident should have:
- One canonical incident channel/thread.
- One incident record/timeline.
- One timestamped dashboard/status source.
- One communications owner.

Email updates or stakeholder group messages should link to the source of truth and share the same timestamp/status. If a status page tool and the incident channel are out of sync, specify clearly which is the canonical update source.

## 12. Fictional Case Study: Opening an Incident for Payment Timeouts

> **Service names, metrics, severities, times, and decisions below are training assumptions.** Do not use them as production severity policy or thresholds.

### 12.1. Scenario

At 09:12 ICT, an alert detects elevated payment timeouts in region A. Gateway metrics from 09:12–09:20 record 4,000 attempts, of which 720 timed out or failed. Observed ratio:

```text
720 / 4,000 * 100 = 18%
```

The checkout page remains accessible. Some payment attempts have no final outcome; timeouts do not prove the provider did not process the transaction. Unique customer count is not yet available. Region B has not shown the same error pattern in current telemetry. Root cause is unknown.

The IC classifies this as SEV2 under fictional policy and opens an incident channel. Operations is reducing reconciliation worker concurrency to protect the DB pool; a payment SME is checking provider references and transaction states.

### 12.2. Opening Notice at 09:20 ICT

```text
[INCIDENT][SEV2][checkout-payment] Elevated timeouts in region A — 09:20 ICT

Incident ID: INC-2026-0412
Status: INVESTIGATING
Opened: 09:20 ICT
Incident Commander: Incident Commander on-call
Technical Lead: Payments Operations

IMPACT
In the 8 minutes up to 09:20 ICT, gateway recorded 720/4,000 payment attempts timing out or failing in region A (18%). Checkout page remains accessible, though some users may not receive payment confirmation. Final status of some attempts is being reconciled. Unique customer count is not yet available. Same error pattern has not been observed in region B in available telemetry.

KNOWN / UNKNOWN
- Verified: elevated timeouts on payment route in region A.
- Investigating: DB pool pressure and provider latency.
- Unknown: root cause and final state of timed-out attempts.

CURRENT ACTIONS
- Operations reducing reconciliation worker concurrency; verifying effectiveness.
- Payments SME reconciling provider references and local ledger.
- IC coordinating in #inc-2026-0412.

REQUESTS
Do not resubmit payment requests while prior transaction status is unverified. Route support cases into the incident channel per procedure; do not share payment references or sensitive payloads in wide channels.

NEXT UPDATE
09:35 ICT in #inc-2026-0412, even if there is no material change.
Recovery ETA: No reliable basis to provide an ETA yet.
```

### 12.3. Timeline and Update Cadence

| Time | Development | Communication |
| --- | --- | --- |
| 09:12 | Alert detects elevated timeouts | On-call verifies signal |
| 09:16 | Multiple teams needed; IC assigned | Incident channel/record created |
| 09:20 | Initial scope and gateway metrics ready | Publish SEV2 opening notice |
| 09:24 | Worker concurrency reduced; propagation underway | Do not call mitigation effective yet |
| 09:28 | Worker state converged; timeout rate begins dropping | Send early update if material change |
| 09:35 | Committed update milestone reached | Report new impact, provider reconciliation, and next update |
| 09:50 | Cohort business outcomes begin maturing | Update figures with denominator and pending status |
| 10:05 | Ledger/provider reconciled for initial scope | IC evaluates MONITORING if gates pass |

This timeline is illustrative. Each milestone is published only with evidence; if not met, report pending status instead of filling in expected results.

### 12.4. Example Update at 09:35 ICT

```text
[UPDATE][INC-2026-0412][SEV2] Payment timeout — 09:35 ICT

Changes since 09:20:
- Worker concurrency reached target cap per mitigation; Operations confirmed state across in-scope workers.
- Gateway timeout rate is decreasing in recent windows; additional samples needed before concluding stability.
- Provider reconciliation continues processing attempts with unknown outcomes.

Impact:
- Verified scope remains payment route in region A.
- Unique customer count still unavailable.
- Same error pattern not observed in region B in current telemetry.

Status: MITIGATING.
Root cause: Unconfirmed.
Next update: 09:50 ICT in #inc-2026-0412.
```

### 12.5. Example Update When Moving to MONITORING

Use only when SLIs, business outcomes, and safety gates pass real criteria:

```text
[UPDATE][INC-2026-0412][SEV2] Payment timeout — 10:05 ICT

Payment route metrics within region A scope have returned to target thresholds over the defined observation window. Payment attempts in the reconciliation manifest now have final dispositions; zero UNKNOWN remaining in the checked set. No new duplicate captures observed in reconciled ledger/provider sources.

Status moved to MONITORING. Workers remain under concurrency cap while team verifies capacity for subsequent recovery steps. Service has recovered within the stated scope; some background tasks remain rate-limited.

Next update: 10:20 ICT in #inc-2026-0412, or earlier if regression occurs.
```

### 12.6. Case Lessons

- Attempt count is not unique customer count.
- Timeout does not mean payment failed or was not captured.
- State region A and the region B boundary; do not claim system-wide.
- Separate the fact of timeouts from DB/provider hypotheses.
- Distinguish worker action applied from mitigation effective.
- Next update is a communication time commitment, not a recovery ETA.
- When moving to MONITORING, state residuals and still-limited functions.

## 13. Runbook Template for Incident Opening Communications

The YAML template below is for training, not production configuration:

```yaml
incident_communication:
  purpose: "internal_opening_notice"
  required:
    - incident_id
    - severity_and_status
    - opened_at_with_timezone
    - service_or_user_journey
    - impact_scope
    - evidence_and_time_range
    - verified_facts
    - unknowns_and_hypotheses
    - current_actions_and_state
    - incident_commander
    - coordination_channel
    - next_update_at_with_timezone
  impact:
    describe:
      - affected_scope
      - user_or_business_effect
      - magnitude_with_denominator
      - known_unaffected_or_unverified_boundary
    never_infer:
      - unique_customers_from_request_attempts
      - failed_payment_from_timeout_only
      - root_cause_from_correlation
      - recovery_eta_without_evidence
  update:
    include_delta_since_previous_notice: true
    preserve_previous_messages: true
    send_correction_if_wrong: true
    update_early_on_material_change: true
  privacy:
    no_credentials_or_tokens: true
    no_unnecessary_personal_data: true
    restricted_evidence_links: true
  ownership:
    incident_commander: "role from incident roster"
    communications_owner: "named role"
    scribe: "named role"
  next_update:
    explicit_date_time_timezone: true
    send_even_if_no_material_change: true
```

### 13.1. Opening Notice Review Checklist

```text
[ ] Incident ID, severity, status, and timestamp are accurate.
[ ] Service/journey and scope are specific.
[ ] Impact includes symptom, user/business effect, and magnitude.
[ ] Figures include denominator, time range, source, and maturity.
[ ] Fact / hypothesis / unknown are distinguished.
[ ] Root cause and ETA are not guessed.
[ ] Mitigation has owner and state planned/in progress/effective.
[ ] IC, technical lead, channel, and support requests are clear.
[ ] Next update includes date, time, timezone, and channel.
[ ] Approved workaround / actions recipients must avoid are stated.
[ ] No PII, credentials, tokens, or sensitive payloads included.
[ ] Notice is logged in the source of truth.
```

## 14. Queries and Signals Supporting Impact Statements

The queries below are examples. Verify metric semantics, scope, counter resets, scrape lag, and access permissions before use. Do not run heavy queries against a degraded system.

### 14.1. Attempts and Failed Attempts by Region

```promql
sum by (service, region, route) (
  increase(payment_attempts_total[8m])
)
```

```promql
sum by (service, region, route) (
  increase(payment_attempts_failed_or_timeout_total[8m])
)
```

Divide the two metrics only when they share the same cohort, event semantics, and time window. This metric counts attempts, not unique customers.

### 14.2. Error Ratio with Denominator

```promql
sum by (service, region, route) (
  rate(requests_failed_total[5m])
)
/
clamp_min(
  sum by (service, region, route) (
    rate(requests_total[5m])
  ),
  1e-6
)
```

Specify numerator/denominator, route, and region. If requests are rejected before reaching the service, add admission/rejection metrics to avoid masking impact.

### 14.3. Queue Age and Mitigation State

```promql
max by (queue, job_class) (
  oldest_unresolved_job_age_seconds
)
```

```promql
max by (worker_pool, region) (
  effective_worker_concurrency
)
```

The worker config metric must reflect the effective value currently running, not just the control-plane value recently requested.

### 14.4. Data Correctness Signal

```promql
increase(payment_reconciliation_mismatch_total[5m])
```

Cross-check against the operation ledger / provider source. A flat counter does not prove zero mismatches if telemetry is missing or events have not matured.

## 15. Common Communication Mistakes

| Mistake | Why Harmful | Fix |
| --- | --- | --- |
| “System is down” | Unclear service/scope/impact | State journey, region, symptom, and boundary |
| Only writing SEV2 | Does not show user impact | Add user/business impact |
| Guessing root cause | Misleads investigation and erodes trust | Separate hypothesis from fact |
| Missing denominator | Percentages can mislead | State count, denominator, time range |
| Calling attempts “customers” | Miscounts affected users | Use exact unit of measure |
| Calling timeouts “failed payments” | May trigger retries/duplicate side effects | State unknown outcome and reconciliation |
| “Will update soon” | Fails to establish coordination cadence | State timestamp and timezone |
| Unsupported ETA | Creates false expectations | Give next update, do not guess ETA |
| Not naming who is coordinating | Teams work in silos | State IC and canonical channel |
| Calling mitigation effective on command run | Creates false sense of safety | Verify T_effective / actual state |
| Silently editing figures | Readers retain wrong numbers | Send timestamped correction |
| Pasting sensitive logs/payloads | Security/privacy risk | Use access-controlled evidence links |

## 16. Postmortem and Improving the Communications Process

### 16.1. Retrospective Questions

- Was the opening notice sent once minimum facts were ready?
- Was there delay waiting for root cause or complete metrics?
- Did impact accurately describe service, scope, cohort, and user effect?
- Did metrics include denominator, time range, source, and maturity?
- Were facts, hypotheses, and unknowns clearly separated?
- Did severity follow policy with stated rationale?
- Who was accountable for reviewing and updating communications?
- Did next update have a specific timestamp/timezone and was it met?
- Did recipient teams clearly understand requested actions?
- Were there conflicting notices across incident channel, ticket, and stakeholder channels?
- Was any correction sent to all groups that received the prior version?
- Was PII, secret, or restricted evidence shared outside authorized bounds?
- Did handoffs preserve continuity of information and ownership?

Do not conclude “the writer was careless” as the sole cause. Examine whether templates, metric sources, approval rights, incident tooling, channel ownership, and cadence support responders under pressure.

### 16.2. Verifiable Improvement Actions

| Finding | Improvement | Verification Method |
| --- | --- | --- |
| Opening notice missing denominator | Template mandates count/time/source | Tabletop with noisy metrics |
| Missing next update | Timestamp/timezone as required field | Review notices in game day |
| Root cause speculated | Separate fact/hypothesis/unknown | Feed conflicting data to writer |
| Unclear IC | Roster/role field in incident template | Drill IC handoff |
| Multiple status sources | Designate canonical channel and record | Tabletop sending multi-channel updates |
| Silent figure edits | Correction/version history workflow | Inject wrong denominator then correct |
| Sensitive info exposed | Audience review and restricted evidence links | Security tabletop |
| Unsupported ETA | Distinguish recovery ETA from next update | Drill with unknown dependency |
| Scope change unreported | Delta update and timestamp | Expand region/cohort during game day |
| Support gave wrong workaround | Approved response snippet and owner | Simulate payment timeout |

### 16.3. Game Day for Writing Opening Notices

In a sandbox/tabletop:
1. Provide an elevated 5xx alert with no root cause.
2. Supply differing attempt counts and denominators across two dashboards.
3. Simulate payment timeouts with unknown provider outcomes.
4. Require the writer to separate fact/hypothesis/unknown.
5. Assign IC, communications owner, and incident channel.
6. Write an opening notice under time pressure per policy.
7. Inject a second affected region; require scope/severity updates.
8. Deliberately publish an incorrect metric; require transparent correction.
9. Simulate lost ETA; require a concrete next update commitment.
10. Run privacy/security review before publishing.
11. Hand off to the next shift and have the receiver summarize impact/next actions.
12. Write a postmortem on communication and decision quality.

Do not use real customer data or send notices to public channels during a game day unless approved.

## 17. On-Call Checklist

- [ ] Confirmed this is an incident needing coordination, with an incident ID.
- [ ] Severity and status follow current policy.
- [ ] Service/journey, scope, and timestamp verified.
- [ ] Impact describes symptom and user/business effect.
- [ ] Magnitude includes count, denominator, time range, source, and timestamp.
- [ ] Attempts, sessions, customers, and transactions are not conflated.
- [ ] Facts, hypotheses, and unknowns are separated.
- [ ] Root cause, safety, and ETA are not guessed.
- [ ] Mitigation/actions have owners and actual state.
- [ ] Incident Commander, technical lead, and communications owner are clear.
- [ ] Canonical channel and incident record are linked.
- [ ] Recipients know what to do / avoid doing.
- [ ] Next update includes date/time/timezone/channel.
- [ ] Committed to immediate update on material change.
- [ ] No PII, credentials, tokens, or sensitive payloads included.
- [ ] Corrections and scope changes preserve history.
- [ ] Handoff includes owner, residuals, next update, and re-escalation.

## 18. Self-Check Exercises and Suggested Answers

**Exercise 1 – Opening notice.** An alert shows elevated 5xx, root cause unclear. Wait until investigation finishes to send?

**Hint:** No, if coordination is needed. Send an INVESTIGATING notice with symptom, known scope, unknowns, and next update.

**Exercise 2 – Severity.** Notice only says SEV2. What are readers missing?

**Hint:** Service/journey, user/business impact, scope, magnitude, status, owner, action, and next update.

**Exercise 3 – Denominator.** 720 failed/timed out out of 4,000 attempts. What is the rate?

**Hint:** 720/4,000 = **18%**. Call it the attempt failure/timeout ratio within the stated scope and time range.

**Exercise 4 – Attempts vs customers.** There are 4,000 attempts, unique customer count unknown. Can you write “720 customers affected”?

**Hint:** No. Only state 720 attempts if that is the metric unit; unique customers are being verified.

**Exercise 5 – Timeout payment.** Payment requests are timing out. Advise customers to retry immediately?

**Hint:** No if prior outcomes are unclear. Could cause duplicate side effects; need reconciliation and approved guidance.

**Exercise 6 – Fact vs hypothesis.** DB pool wait and provider 429s both rose. Write “provider caused DB error”?

**Hint:** No. Record both observed signals and state that the causal link is under investigation.

**Exercise 7 – Next update.** Is “Will update soon” enough?

**Hint:** No. Give specific date/time/timezone and channel; send an update even with no material change.

**Exercise 8 – ETA.** Dependency recovery time unclear. Give a 15-minute ETA to reassure readers?

**Hint:** No. State no reliable ETA yet and commit to the next update time.

**Exercise 9 – Scope boundary.** Region A failing, region B shows no errors in telemetry. Write “region B is unaffected”?

**Hint:** Write “same error pattern not observed in region B in telemetry up to time X”; state evidence limits.

**Exercise 10 – Mitigation status.** Reduce-concurrency command succeeded, workers not yet converged. Call mitigation effective?

**Hint:** No. Record action applied/propagating; call effective only after verifying actual worker state.

**Exercise 11 – Severity change.** Region C discovered affected as well. What must the notice update?

**Hint:** Scope, impact, severity if policy requires, evidence/time, owner, and next update; preserve prior notice history.

**Exercise 12 – Correction.** Prior notice said 720/4,000, clean data confirms 680/4,000. What to do?

**Hint:** Send a timestamped correction with old/new numbers, reason, denominator/time range, and impact on decisions; do not edit silently.

**Exercise 13 – Security evidence.** An engineer wants to paste a full request payload into the broad incident channel. Action?

**Hint:** No. Use an access-controlled evidence store, strip sensitive data, and bring in security/privacy owner if needed.

**Exercise 14 – Workaround.** Support wants to tell users to retry payments to reduce tickets. Can they send on their own?

**Hint:** No if payment outcomes are unclear. Publish only workarounds verified by the payment/business owner.

**Exercise 15 – Unchanged update.** 09:35 arrives with no new info. Skip the update?

**Hint:** No. Send a short notice confirming no material change, ongoing work, and the next update time.

**Exercise 16 – Multiple channels.** Engineering channel says MITIGATING, stakeholder email says RESOLVED. Problem?

**Hint:** Conflicting statuses. Sync from source of truth, send correction to the audience that received the wrong version, and designate a comms owner.

**Exercise 17 – Status vs severity.** Incident moves to MONITORING. Must severity drop immediately?

**Hint:** No. Severity follows impact/policy; status describes response phase. They change independently if criteria allow.

**Exercise 18 – No figures.** Only know some users reported errors, no denominator yet. How to write?

**Hint:** State signal and known scope, state count is undetermined, name the source being checked, and give next update; do not invent estimates.

**Exercise 19 – Impact vs root cause.** What should the opening notice prioritize?

**Hint:** Verified impact and scope. Root cause can stay “investigating” until evidence exists.

**Exercise 20 – Customer vs internal notice.** Can the same technical notice go to customers?

**Hint:** Not by default. Customer notices require user-facing language, approved guidance, and no internal/sensitive details.

**Exercise 21 – IC handoff.** Changing Incident Commander mid-incident. What to transfer?

**Hint:** Incident summary, impact/scope, severity/status, timeline, actions, unknowns, decisions, next update commitment, owners, and residuals.

**Exercise 22 – Correction impact.** Corrected numbers may change severity. What to do?

**Hint:** IC re-evaluates per policy, records decision/time/evidence, updates audience and update cadence.

**Exercise 23 – Resolution.** Alert cleared, but payment reconciliation still UNKNOWN. Send RESOLVED?

**Hint:** No if business outcome is an exit gate. State service signals recovered while reconciliation remains pending, with owner and next update.

**Exercise 24 – Draft notice.** Write a short opening notice for login API timeouts in one region, root cause unknown, next update in 15 minutes.

**Hint:** “[INCIDENT][CLASSIFICATION IN PROGRESS][login-api] Elevated timeouts in region A — 14:00 ICT. Gateway is recording elevated timeouts on the login route in region A; request count and ratio are being verified. Users in scope may experience login failures or need to retry once session state is checked. Root cause is unconfirmed. IC has opened the incident channel; Operations is checking gateway, identity provider, and session store. Next update at 14:15 ICT in <channel>, even if there is no material change.”

---

**Key Takeaway:** **Standardizing incident opening notices with impact and next update time** is about creating a verifiable shared picture from the start. State service, scope, impact, magnitude with denominator, severity/status, facts/hypotheses/unknowns, actions, owners, and next update with timezone. Do not guess cause or ETA; do not call attempts customers; do not treat timeouts as payment failures; do not share sensitive data. Keep one source of truth, update on material change, correct mistakes transparently, and hand off clearly so every team coordinates around the same state.

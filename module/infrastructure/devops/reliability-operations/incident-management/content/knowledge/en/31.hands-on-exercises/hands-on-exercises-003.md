# Create a User-Impact-Based Incident Severity Matrix

> **Chapter:** Hands-on Exercises  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Objective:** Build and test a severity matrix grounded in actual impact to users and business operations. Learners identify affected cohorts, critical journeys, scope, duration, workaround availability, data/security risks, and evidence confidence; then select a SEV level, document rationale, define escalation thresholds, and reassess severity as conditions evolve.

This exercise uses the fictional company **Northstar Tickets**, a platform for event discovery, ticket booking, payment, and confirmation delivery. All metrics, tenants, regions, users, and thresholds here are training data. Illustrative thresholds must be calibrated against an organization's SLOs, risk appetite, contractual/legal obligations, and policies before real-world use.

## 1. Learning Outcomes

After this exercise, you will be able to:

1. Distinguish severity, priority, urgency, and alert severity.
2. Quantify user impact by cohort, critical journey, error rate, affected users/transactions, scope, and duration.
3. Distinguish infrastructure errors from the impact users actually experience.
4. Define SEV-1 through SEV-4 with measurable criteria and testable examples.
5. Apply security/data integrity overrides when impact cannot be measured by user count.
6. Assess evidence confidence and handle unknowns without prematurely downgrading severity.
7. Write a decision record with facts, assumptions, rationale, owner, review time, and upgrade/downgrade triggers.
8. Design escalation and communication cadences aligned with severity.
9. Reassess severity when blast radius, duration, workarounds, or threat evidence change.
10. Rehearse triaging multiple incidents and justify decisions to the Incident Commander, Service Owner, and Security Lead.

## 2. What Is Severity?

Severity describes **the seriousness of current or reasonably substantiated impact on users, data, and service operations**. Severity determines response speed, mobilization capacity, coordination tier, and update cadence.

Severity is not simply alert volume, CPU usage, pod restarts, or HTTP 5xx counts. A service with high CPU whose user journeys still succeed may not be a severe incident. Conversely, an authorization bug affecting only a handful of users that exposes another tenant's data may demand the highest response tier.

### 2.1. Distinguishing Four Concepts

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Severity** | How serious is the impact? | Widespread checkout failure; unauthorized data access |
| **Priority** | Which work must be handled before other work? | A SEV-2 needing immediate resources; a SEV-3 bug with an imminent contractual deadline |
| **Urgency** | How fast must we act before consequences escalate? | Payment batch runs in 10 minutes |
| **Alert severity** | What signal level is the rule/monitor reporting? | Warning p95 alert or critical audit source alert |

Alert severity is a property of a monitoring rule. Incident severity is a holistic judgment made by the coordinator based on impact and evidence. Never treat every critical alert as SEV-1 automatically, and never ignore severe impact just because an alert is labeled `warning`.

### 2.2. Severity May Differ Across Workstreams

An incident can have:

- Service state: checkout is degraded.
- Data state: some transactions are in an unknown state.
- Security state: a potential unauthorized-access signal is under verification.
- Customer state: a cohort requires guidance and reconciliation.

The Incident Commander maintains one overall severity for coordination while tracking separate states and owners per workstream. When one domain carries higher risk, that domain lead must request an immediate reassessment.

## 3. Service Context and User Journeys

Northstar Tickets has the following core journeys:

| Journey | Description | Criticality |
| --- | --- | --- |
| **Browse events** | Search and view events | Discovery support; may have workarounds |
| **Login** | Sign in and authenticate | Required for personalized actions and booking |
| **Checkout** | Hold seats, pay, and create booking | Core business journey |
| **Payment status** | Determine whether payment succeeded or failed | Critical for correctness and preventing double charges |
| **Confirmation** | Send confirmation via email/app | Important, though delayable if booking is already persisted |
| **Refund** | Process refunds | Financial impact and customer obligations |
| **Daily export** | Export reconciliation reports | May have deadlines and procedural workarounds |

Do not weigh every endpoint equally. You need to know what the user is trying to accomplish, which step is blocked, whether money or data is at risk, and whether a safe alternative path exists.

### 3.1. Journey Diagram

```mermaid
flowchart TD
    A[Browse event] --> B[Login]
    B --> C[Select seats]
    C --> D[Checkout]
    D --> E[Payment authorization]
    E --> F[Booking committed]
    F --> G[Confirmation notification]
    F --> H[Payment status and reconciliation]
    H --> I[Refund if required]
```

A failure at step G may delay notifications while bookings remain intact. A failure at steps E/F may charge customers without creating bookings. Two failures should not receive the same severity merely because both are labeled "checkout issue".

## 4. Define Cohort and Denominator Before Calculating Impact

User impact requires a clear denominator. Percentages are meaningless without knowing which group of users was eligible to attempt the journey within that time window.

### 4.1. Usable Cohorts

- All eligible users in a region.
- Users of a specific tenant or enterprise customer.
- Users on a specific app version.
- Users using a specific payment method.
- Transactions within a time window.
- Users at a specific journey or step.
- Users with bookings/payments requiring reconciliation.

### 4.2. Reference Formulas

Affected business attempt rate:

\[
\text{Affected attempt rate} =
\frac{\text{Valid attempts not completing on time}}
{\text{Total valid attempts in the same cohort and time window}}
\times 100\%.
\]

Affected user rate:

\[
\text{Affected user rate} =
\frac{\text{Unique users with at least one affected journey}}
{\text{Unique eligible users in the cohort}}
\times 100\%.
\]

These two rates are not identical. One user retrying 10 times can generate 10 failed attempts while counting as only one affected user. Reports must specify whether the unit is user, session, attempt, or transaction.

### 4.3. Calculation Example

Over 15 minutes:

- 8,000 valid checkout attempts.
- 1,200 attempts failed to complete on time.
- 900 unique users experienced at least one affected checkout.
- 6,500 unique users were eligible for checkout.

\[
\text{Affected attempt rate} = \frac{1200}{8000}\times100\%=15\%.
\]

\[
\text{Affected user rate} = \frac{900}{6500}\times100\%\approx13.85\%.
\]

Good report: "In `region-a`, 15% of checkout attempts and roughly 13.9% of eligible users were affected during the 15-minute window." Weak report: "Checkout is failing 15%" without cohort, denominator, or window.

### 4.4. Avoiding Misleading Denominators

- Do not use total traffic as the denominator if only one payment method is impacted.
- Do not exclude failed requests from the denominator after the incident begins.
- Do not sum unique users across multiple cohorts if the same user appears in multiple places.
- Do not treat retries as new transactions when the business flow uses idempotency.
- Do not extrapolate from one region globally without supporting data.
- When the denominator is unreliable, state an estimate/range and confidence level.

## 5. Dimensions of User Impact Assessment

The matrix must consider multiple dimensions. No single metric adequately describes every incident.

| Dimension | Question | Signal / Evidence |
| --- | --- | --- |
| **User breadth** | How many users/tenants/regions are affected? | Unique users, tenant count, region count |
| **Journey criticality** | Which journey is blocked? | Checkout, payment, login, refund, reporting |
| **Failure magnitude** | How severe are error ratio, latency, or partial completion? | Error ratio, p95/p99, completion rate |
| **Duration** | How long has impact lasted and what is the trend? | Start time, current duration, burn rate |
| **Data correctness** | Is data lost, corrupted, duplicated, or exposed? | Reconciliation, integrity checks, audit logs |
| **Security/privacy** | Is there unauthorized access or loss of control? | IAM/audit events, scope, confirmed exposure |
| **Workaround** | Do users have a safe alternative? | Manual process, alternate route, support path |
| **Financial/contractual** | Are there double charges, refunds, deadlines, or SLA breaches? | Ledger, transaction states, contracts |
| **Dependency fan-out** | How many downstream services/journeys are impacted? | Service map, queues, dependency health |
| **Confidence** | How well verified is the data? | Source freshness, corroboration, known gaps |

### 5.1. Breadth Is More Than Global Percentage

A major tenant experiencing 30% user impact can be far worse than 2% of global traffic. A small region may hold the sole payment path for an entire market. Report both percentages and specific affected groups.

### 5.2. Criticality Is More Than Revenue

A low-traffic journey may involve access control, personal data, refunds, safety, or contractual duties. Impact must consider the type of consequence, not just revenue or request volume.

### 5.3. Duration and Trend

A 2-minute glitch with self-recovery differs from a 2-hour failure during peak hours. However, never wait for a duration threshold before raising severity when severe impact is already evident. Duration is an escalation dimension, not an excuse to delay responding to obvious harm.

## 6. Illustrative Severity Matrix (SEV-1 to SEV-4)

The table below is a baseline for exercises. Organizations must calibrate thresholds against service tiers, SLOs, business calendars, customer commitments, and risk policies.

| Level | User / Business Impact | Illustrative Scope and Duration | Response Guidance |
| --- | --- | --- | --- |
| **SEV-1 Critical** | Core journey widely unusable; material risk of financial or data loss/corruption; confirmed severe unauthorized access; multiple critical services down | Multiple regions/tenants or large cohort; spreading impact / no safe workaround | Immediate Incident Command; page primary/IC and domain leads; Security/Privacy as needed; frequent updates |
| **SEV-2 High** | Critical journey noticeably degraded; large cohort or key customer/tenant blocked; backlog threatens deadlines; data correctness risk needing containment | One major region/segment or key tenant; exceeds policy threshold or worsening trend | IC or incident lead coordinates; page service/dependency owners; prioritized mitigation |
| **SEV-3 Moderate** | Limited impact; partial feature degradation; verified workaround exists; data/financial impact contained | Small cohort, single area/feature, or brief disruption | Service on-call handles; notify relevant owners; escalate if triggers fire |
| **SEV-4 Low** | Minor impact, mainly cosmetic/internal or non-production; does not block critical journeys | Narrow scope; no material customer harm | Handle via backlog/support window; track and fix as planned |

### 6.1. Illustrative Quantitative Thresholds for Northstar Tickets

| Level | Affected Attempt Rate in Critical Journey | Example Scope | Duration Guidance |
| --- | ---: | --- | --- |
| SEV-1 | 20% or higher, or journey effectively unusable | Multiple regions or multiple critical tenants | Can escalate immediately upon confirmation; do not wait out window |
| SEV-2 | 5% to under 20% | One major region/cohort or one critical tenant | Over 10 minutes or worsening trend |
| SEV-3 | Over 1% to under 5%, or secondary feature affected | Small cohort; safe workaround | May stay within support/on-call window |
| SEV-4 | 1% or below, critical journey unaffected | Cosmetic or non-production issue | No sustained material impact |

These thresholds are not industry standards. Never apply them mechanically when the denominator is small, a cohort is unusually critical, a data/security override applies, or the service has a different SLO. If impact is clearly SEV-1, do not wait 10 minutes just to satisfy a duration threshold.

### 6.2. Selection Rules

- Choose the level reflecting **the most severe verified or credibly substantiated impact**.
- One dimension can elevate severity even if other dimensions are low.
- Do not average scores across dimensions. Select the highest level triggered by any substantiated impact or override criterion; use the remaining dimensions to explain scope and guide response.
- Workarounds reduce severity only when verified as safe, available, and sufficient in capacity.
- Never lower severity merely because traffic is low overnight.
- Never substitute alert count for user impact.
- When data is missing, note uncertainty and choose a conservative response proportionate to plausible harm.
- Severity must have an owner, rationale, and review timestamp.

## 7. Security and Data Integrity Overrides

Some risks cannot be evaluated by user percentages alone. Apply overrides per organizational security, privacy, and data policies.

| Signal | Severity Handling |
| --- | --- |
| Confirmed cross-tenant data access | Escalate immediately per security incident policy; evaluate SEV-1/SEV-2 by data class and scope |
| Privileged credential compromised and active | Security-led response, urgent containment; severity based on permissions and blast radius |
| Confirmed PII/payment data exposure | Security + Privacy/Legal assessment; do not wait for user counts |
| Transactions at risk of double charge or lost financial state | Data/Payment Owner verifies; severity based on amount, cohort, deadline, and reversibility |
| Audit/telemetry lost during suspected compromise | Record evidence gap; do not treat missing alerts as no impact |
| Single user cannot view a cosmetic page | Typically not a security override without other evidence |

### 7.1. Confirmed, Suspected, and Unverified

- **Confirmed:** backed by direct reliable evidence or corroboration.
- **Suspected/credible:** plausible signal exists, though actor, scope, or outcome is not yet fully established.
- **Unverified:** an unchecked report or uncorroborated alert.

Do not wait for `confirmed` status before engaging the Security Incident Lead. For plausible high-impact risks, response and containment can begin while `suspected`. Communications, however, must clearly distinguish verified facts from hypotheses.

## 8. Does a Workaround Reduce Severity?

A workaround reduces impact only if users can actually use it without introducing greater risk.

Verify:

1. Do users know about the workaround and have access to it?
2. Does the workaround cover the entire affected cohort?
3. Are there capacity or SLA limits?
4. Could it cause double charges, duplicate bookings, or data divergence?
5. Does it require sharing sensitive data over another channel?
6. Does Support have the staffing and instructions to guide users?
7. Has the owner tested and verified the workaround?
8. Can it be sustained for the expected duration?

For example: directing customers to an alternate payment method may reduce checkout impact if the alternate provider is healthy and does not double-charge. Asking customers to email card photos or personal details is not a safe workaround.

## 9. Severity Decision Workflow

```mermaid
flowchart TD
    A[Alert or user report] --> B[Identify affected journey and cohort]
    B --> C[Measure breadth, failure, duration and trend]
    C --> D[Check data, security and financial harm]
    D --> E[Assess workaround and confidence]
    E --> F{Override or high plausible harm?}
    F -- Yes --> G[Escalate to security/data/business leads]
    F -- No --> H[Compare with severity matrix]
    G --> I[Choose initial incident severity]
    H --> I
    I --> J[Record evidence, assumptions and owner]
    J --> K[Page and communicate by policy]
    K --> L[Reassess when evidence/impact changes]
    L --> M{Exit criteria met?}
    M -- No --> L
    M -- Yes --> N[Downgrade or resolve with approval]
```

### 9.1. Seven-Step Process

1. **Identify journey:** what are users trying to do?
2. **Scope cohort:** region, tenant, app version, payment method, time window.
3. **Measure impact:** failed attempts, unique users, latency, duration, backlog.
4. **Check special harm:** data, security, financial, legal/contractual.
5. **Assess workaround and confidence:** can users proceed safely, and is data fresh enough?
6. **Select severity and action:** owner, paging, IC, cadence, next review.
7. **Reassess:** whenever new evidence, scope changes, or mitigations occur.

Do not turn this workflow into a long meeting before acting. Responders can set a provisional initial severity per policy and refine it once the IC/SIL and domain owners join.

## 10. Severity Decision Record Template

```yaml
incident_id: "INC-TRAINING-001"
service: "booking-api"
environment: "production-simulation"
initial_severity: "SEV-2"
current_severity: "SEV-2"
decision_owner_role: "incident-commander"
decided_at_utc: "2026-12-01T09:20:00Z"
impact:
  journey: "checkout"
  cohort: "region-a / eligible checkout attempts"
  time_window: "09:05-09:20 UTC"
  eligible_attempts: 8000
  affected_attempts: 960
  affected_attempt_rate_percent: 12
  unique_affected_users: 740
  regions_affected: 1
  duration_minutes: 15
  workaround: "approved alternate payment route; capacity limited"
risk:
  data_integrity: "pending transactions require reconciliation"
  security: "no confirmed unauthorized access; review ongoing"
  financial: "payment outcome may be unknown for a subset"
confidence:
  level: "medium"
  evidence_refs:
    - "dashboard/checkout-region-a"
    - "synthetic/checkout-results"
    - "payment/reconciliation-window"
  gaps:
    - "partner-side authorization log not yet received"
rationale:
  - "Affected attempt rate is within the illustrative SEV-2 band"
  - "Checkout is a critical business journey"
  - "A limited workaround exists but does not cover all users"
next_review_utc: "2026-12-01T09:30:00Z"
upgrade_triggers:
  - "Affected attempt rate reaches the SEV-1 threshold"
  - "A second region becomes affected"
  - "Confirmed data exposure or material financial harm"
downgrade_conditions:
  - "Completion rate remains within target for the agreed window"
  - "Pending payment outcomes are reconciled"
  - "No new affected cohort is detected"
```

This template uses mock data. In practice, never put raw PII, credentials, or customer payloads into a decision record. Use aggregates and access-controlled evidence references.

## 11. Escalation Tied to Severity

| Level | Illustrative Coordination Response | Roles to Page | Illustrative Status Cadence |
| --- | --- | --- | --- |
| **SEV-1** | Declare immediately; open incident bridge; IC coordinates | Primary + secondary per policy, IC, Service Owner, Security/Data/Comms per domain | Every 10–15 minutes or per policy |
| **SEV-2** | Incident lead/IC coordinates; prioritize mitigation | Service primary, dependency owner, Data/Security if involved | Every 20–30 minutes |
| **SEV-3** | Service on-call handles; escalate if triggers fire | Primary and relevant owners | At milestones or hourly if prolonged |
| **SEV-4** | Backlog/support workflow | Service team queue | Per ticket SLA |

Timings are training examples. Real severity policies and support contracts take precedence. If a SEV-3 shows signs of spreading or data harm, escalate immediately without waiting for the next status checkpoint.

### 11.1. Do Not Confuse No-ACK with Impact Escalation

- **No-ACK:** paged responder does not confirm within timeout; page secondary/duty manager.
- **Impact escalation:** user harm grows; raise severity and add roles even when the responder has already ACKed.
- **Specialist escalation:** engage Security, Data, Privacy/Legal, or vendors based on risk type.
- **Executive escalation:** required when business/financial decisions or resources exceed IC authority.

## 12. Reassessing and Downgrading Severity

Severity reflects the current state, not a permanent label fixed at declaration.

### 12.1. Upgrade Triggers

- Affected cohort grows or a new region/tenant is impacted.
- Critical journey shifts from degraded to unavailable.
- Error/latency breaches threshold or SLO burn accelerates.
- Workaround fails, runs out of capacity, or creates side effects.
- Pending/unknown financial transactions increase.
- Data integrity or security evidence worsens.
- Telemetry loss lowers confidence while plausible harm remains high.
- Duration exceeds policy threshold or approaches a business deadline.

### 12.2. Downgrade Conditions

- Impact drops and is measured using the same cohort/denominator.
- Critical journeys succeed consistently over an appropriate window.
- Workarounds are verified and have sufficient capacity.
- Data/financial reconciliation passes or residuals have an owner and approval.
- Security containment meets criteria; any open investigation is tracked separately.
- No new cohorts appear in sufficiently covered observability sources.
- IC and required domain owners agree per policy.
- Next review and reopen triggers remain active.

Never downgrade merely because an alert cleared or traffic dropped off-hours. Never close a security workstream simply because the service recovered.

## 13. Worked Case Studies: Same Error Rate, Different Severities

### 13.1. Scenario A — Browse Event Failing 8%

- 8% of search requests time out over 5 minutes.
- Checkout and payment are normal.
- Cache/search fallback works.
- Users can still open events via direct links.

Suggested assessment: SEV-3 or SEV-4 depending on SLO, cohort, and duration. Errors have impact, but the critical journey has a safe workaround.

### 13.2. Scenario B — Checkout Failing 8%

- 8% of checkout attempts fail to complete.
- One region affected for 15 minutes.
- No workaround for a popular payment method.
- Some transactions are in an unknown state.

Suggested assessment: SEV-2. Error rate matches Scenario A, but the journey is critical, workarounds are limited, and financial correctness is at risk.

### 13.3. Scenario C — Single Cross-Tenant Access

- One request appears to read a record belonging to another tenant.
- Number of affected records or actors is not yet determined.
- User impact measured by volume is tiny.

Suggested assessment: engage Security Incident Lead immediately; severity follows security policy and data classification—potentially SEV-1/SEV-2 despite low user count. Preserve unknowns and scope investigation.

### 13.4. Scenario D — Notifications Delayed 40 Minutes

- Bookings are already committed.
- Confirmation emails are delayed.
- Users can still view bookings in the app.
- Queue is growing, though no events are lost yet.

Suggested assessment: SEV-2 or SEV-3 depending on volume, business deadlines, resend capability, and customer impact. Verify no booking/payment mismatch exists before downgrading.

Lesson: severity depends on **journey type and consequences**, not merely error percentages.

## 14. Exercise A — Classify Incidents Using the Matrix

Use the SEV-1 to SEV-4 baseline in Section 6. For each scenario, record:

1. Journey and cohort.
2. Denominator, numerator, affected user/attempt rate.
3. Duration and trend.
4. Data/security/financial risk.
5. Whether a workaround is verified.
6. Confidence and evidence gaps.
7. Initial severity, rationale, and owner.
8. Upgrade/downgrade triggers.
9. Roles to page and cadence.
10. First status update statement.

### 14.1. Scenario 1 — Search Latency

- `Region-a` has 12,000 search attempts in 10 minutes.
- 1,080 attempts exceed timeout.
- 700 unique users affected in a 9,000-user cohort.
- Cache fallback succeeds for 90% of requests.
- Checkout is unaffected.

Questions: what are the attempt and user rates? Which SEV level applies? What extra data is needed before downgrading?

### 14.2. Scenario 2 — Single Payment Method Checkout

- 4,000 valid checkout attempts in 12 minutes.
- 520 attempts with payment method P fail to complete.
- Payment method P accounts for 25% of eligible checkout attempts.
- Other methods are normal.
- No verified fallback exists.
- Provider has not returned final state for a subset of transactions.

Questions: what is the proper denominator for payment method P's cohort? What can global checkout error rate obscure? Who must verify pending financial states?

### 14.3. Scenario 3 — Key Tenant Blocked

- An enterprise tenant represents 18% of booking volume.
- 100% of that tenant's users cannot log in for 20 minutes.
- Other tenants are normal.
- No workaround exists due to SSO federation failure.
- Contract includes dedicated service commitments.

Questions: should global user rate be used to lower severity? Which Business Owner / Partner Liaison must be engaged? What triggers escalate this to SEV-1?

### 14.4. Scenario 4 — Duplicate Refunds

- A batch retry may have sent duplicate refund requests.
- 35 transaction IDs require reconciliation.
- Whether duplicate refunds actually occurred is not yet confirmed.
- Customer-facing API remains normal.

Questions: does user count adequately capture financial harm? Who must hold the batch, check idempotency, and reconcile the ledger? Is security escalation needed?

### 14.5. Scenario 5 — Confirmation Queue

- Booking success is normal.
- Confirmation backlog grows from 100 to 18,000.
- Users can still view bookings in the app.
- Some confirmations must arrive 2 hours before event start times.
- Oldest queue age is 35 minutes.

Questions: does urgency increase ahead of deadlines? How does severity depend on event schedules, backlog throughput, and alternate communications?

### 14.6. Calculation Hints and Assessment Guidance

**Scenario 1 — Search latency:** affected attempt rate is 1,080 / 12,000 = **9%**. Affected user rate is 700 / 9,000 ≈ **7.78%**. However, checkout is unaffected and cache fallback succeeds for most requests, so starting at SEV-3 is reasonable; verify cache correctness, actual load times, remaining cohorts, and SLOs before deciding on SEV-4.

**Scenario 2 — Payment method P:** cohort P accounts for 25% × 4,000 = **1,000 attempts**. Error rate within cohort P is 520 / 1,000 = **52%**; global checkout error rate is 520 / 4,000 = **13%**. The global figure dilutes the concentrated impact. No workaround plus unknown transactions makes SEV-2 a reasonable starting level under the illustrative matrix; Payment/Data Owner must verify transaction outcomes before retrying or downgrading.

**Scenario 3 — Enterprise tenant:** global volume share may be only 18%, yet within this tenant's cohort, 100% of users are blocked with no workaround for 20 minutes. Start at SEV-2 with the Business Owner / SSO owner and Partner Liaison; upgrade to SEV-1 if business criticality, contractual commitments, outage duration, or blast radius meet organizational SEV-1 criteria.

**Scenario 4 — Duplicate refunds:** 35 transaction IDs needing reconciliation do not prove 35 duplicate refunds occurred. Keep state as `unknown`, stop/restrict retries per authority, and inspect idempotency and ledgers. Severity depends on maximum potential duplicate refund value, reversibility, deadlines, and cohort; Data/Payment Owner must confirm before declaring no financial harm.

**Scenario 5 — Confirmation queue:** calculate actual drain rate versus confirmations required before the two-hour event deadline. If the queue can drain safely ahead of deadlines and the app displays bookings accurately, SEV-3 may fit. If throughput is insufficient, a large cohort will miss critical info, or alternate communications are unavailable, elevate to SEV-2 and page Messaging/Booking/Communications.

## 15. Exercise B — Fill Out the Decision Record

Use the template in Section 10 for each scenario. Learners must explicitly record:

- Observed numbers and timestamps.
- Cohort and denominator.
- What is verified versus what is only a hypothesis.
- Rationale for chosen severity.
- Who holds decision authority and who was consulted.
- Next review time.
- Upgrade/downgrade triggers.
- Evidence references.

### 15.1. Peer Review Criteria

Another group reads the decision record without hearing verbal explanations. They must be able to determine:

- Why was this severity selected?
- Which users are affected?
- In what ways could impact worsen?
- What workarounds exist and what are their limits?
- What data is still missing?
- When must severity be elevated?
- Who is responsible for updating the decision?

If reviewers cannot answer these questions, the record is not clear enough.

## 16. Exercise C — Severity Evolution Over Time

The scenario is initially declared SEV-2 because 12% of checkout attempts in one region are affected. Then these injects arrive:

| Milestone | New Evidence | Actions to Consider |
| --- | --- | --- |
| T+5 | Affected attempt rate rises to 19% | Reassess trend and SEV-1 threshold |
| T+8 | Second region begins failing | Assess blast radius |
| T+10 | Payment status shows 250 unknown transactions | Bring Data/Payment Owner into response |
| T+14 | Backup provider workaround has only 30% capacity | Do not treat workaround as sufficient for whole cohort |
| T+18 | An enterprise cohort is completely blocked | Business impact may increase |
| T+22 | One cross-tenant transaction confirmed | Security override |
| T+30 | Traffic recovers, reconciliation unfinished | Do not downgrade/close based on SLI alone |
| T+45 | Checkout stable; pending items triaged | Evaluate conditional downgrade |
| T+60 | Data Owner signs off; security investigation still open | Separate service state and security state |

Task: for each inject, record the new severity, rationale, decision maker, paged roles, communication cadence, and next review conditions.

## 17. Communication by Severity

Status updates must cover verified impact, actions, unknowns, and next update time.

### 17.1. SEV-1 Template

```text
SEV-1 — Critical
Service/journey: checkout
Impact: checkout completion unavailable for the affected regions
Scope: region-a and region-b; scope validation ongoing
Data/security: financial transaction states under review
Mitigation: traffic and payment paths being assessed by service owners
Incident Commander: assigned
Next update: 09:30 UTC
Unknowns: partner-side transaction outcomes
```

### 17.2. SEV-2 Template

```text
SEV-2 — High
Service/journey: booking-api / checkout
Impact: 12% of eligible attempts affected in region-a over 15 minutes
Workaround: alternate payment path available to a limited cohort
Actions: Payments and SRE are validating provider health and pending outcomes
Next update: 09:40 UTC
Upgrade trigger: second region affected or rate reaches approved SEV-1 threshold
```

### 17.3. SEV-3 Template

```text
SEV-3 — Moderate
Service/journey: event search
Impact: elevated search timeout in one region
Workaround: cached results and direct event links remain available
Checkout: no observed impact
Owner: search service on-call
Next update: at the next investigation milestone
Upgrade trigger: checkout impact, workaround failure or cohort expansion
```

### 17.4. What Not to Write

- "All customers are affected" when only one cohort is impacted.
- "No data breach" before audits are complete.
- "Recovered" when only the health endpoint is green.
- "Vendor is the root cause" without supporting evidence.
- "SEV-1 because alert is red" without impact rationale.

## 18. Severity and Customer Communication

Internal severity does not automatically dictate public wording. Communications/Legal/Privacy and relevant owners must evaluate:

- Who is actually affected and which source confirms them?
- What should users do to avoid retries, double charges, or lost state?
- Is there a verified safe workaround?
- What is confirmed versus under investigation?
- Are there notification obligations under policy, contracts, or applicable law?
- When is the next update and through which channel?

Never disclose raw security details, IOCs, or customer records on a status page. Never promise recovery times without solid grounding.

## 19. Reopen, Downgrade, and Closure Checklist

Before downgrading:

- [ ] Affected user/attempt rate drops within the exact cohort and denominator.
- [ ] Critical journeys succeed across an appropriate observation window.
- [ ] Workaround is verified and has adequate capacity.
- [ ] No new regions/tenants are impacted.
- [ ] Data/financial states have dispositions or residual owners.
- [ ] Security scope/containment confirmed per policy.
- [ ] Telemetry meets presence, freshness, and coverage requirements.
- [ ] IC and domain owners agree on the new severity.
- [ ] Status update reflects the change and next review.
- [ ] Reopen triggers remain active.

Before closing an incident, apply additional closure and handoff criteria per policy. Service restoration does not mean security investigations, customer remediation, or reconciliation are finished.

## 20. Common Triage Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Looking only at CPU/memory | Does not reflect user journeys | Combine SLIs, synthetics, and domain outcomes |
| Using global denominator for small cohort | Masks concentrated impact | Report both by cohort and globally |
| Waiting for full duration before declaring | Delays response to clear harm | Use duration as one dimension, not a hard prerequisite |
| Counting retries as new users | Inflates affected user counts | Separate attempts, sessions, and unique users |
| Substituting alert label for incident severity | Rules lack full business context | IC assesses via impact matrix |
| Downgrading for untested workaround | False assumption of recovery | Verify capacity and correctness |
| Ignoring a major tenant | Global percentage may look small | Include customer criticality/contracts in matrix |
| Ignoring financial unknowns | User-facing API can look green while money is wrong | Payment/Data Owner reconciliation |
| Downgrading when alert clears | Alert may drop due to telemetry loss | Verify source health and outcomes |
| Waiting for confirmed compromise to call Security | Wastes containment time | Escalate on credible signals |
| Omitting confidence levels | Readers mistake estimates for facts | Attach source, freshness, confidence, and gaps |
| Downgrading without approval | Unclear who owns residual risk | Record decision owner and policy |
| Single label for all workstreams | Hides differing domain states | Track service/data/security states separately |

## 21. Measuring Severity Matrix Quality

| Metric | How Measured | Used to Improve |
| --- | --- | --- |
| Time to initial severity | Declaration to first severity decision | Triage speed |
| Time to impact estimate | Alert to first cohort/denominator estimate | Telemetry quality |
| Severity change rate | Rate of upgrades/downgrades | Identify missing initial rubric inputs |
| Under-classification review | Incidents with higher actual impact than initial severity | Spot missing thresholds/overrides |
| Over-escalation review | Incidents mobilizing excess resources | Tune thresholds and reduce noise |
| Impact estimate accuracy | Estimate vs. reconciliation/retrospective | Improve cohorts and denominators |
| Customer update accuracy | Verified claims / published claims | Improve communication review |
| Reopen after downgrade | Incidents reopened due to unstable impact | Improve downgrade gates |
| Security/data escalation timeliness | Time to engage domain lead after credible signal | Reduce response delay |

Do not reward or penalize individuals based on how often severity changes. Updating severity when new evidence arrives is proper behavior. The goal is timely, evidence-backed, auditable decisions.

## 22. Deliverables and Rubric

### 22.1. Required Artifacts

1. Calibrated SEV-1 to SEV-4 matrix for Northstar Tickets.
2. Cohort and denominator definitions for at least three critical journeys.
3. Security/data integrity override rules.
4. Decision records for the five scenarios in Section 14.
5. Severity timeline for the scenario in Section 16.
6. Three status update samples and one customer communication draft.
7. Escalation/cadence matrix.
8. Downgrade/closure checklist.
9. Post-incident review of at least one triage decision.
10. List of telemetry, catalog, or policy improvements with owners.

### 22.2. Rubric

| Competency | Weight | Proficient When |
| --- | ---: | --- |
| Cohort and measurement | 20% | Clear numerator, denominator, unique users/attempts, and time window |
| Severity matrix | 20% | SEV-1–4 specify criteria, scope, journey, and duration |
| Special risk override | 15% | Data/security/financial harm is not masked by user counts |
| Decision quality | 15% | Clear rationale, confidence, evidence, owner, and reassessment triggers |
| Escalation/communication | 15% | Roles, cadence, and status fit severity |
| Recovery/downgrade | 15% | Measurable conditions, approvals, and reopen triggers |

Mandatory conditions: no PII/credentials in submissions; never use illustrative thresholds as unapproved production policy; never claim "no impact" when data sources are missing.

## 23. Triage Troubleshooting

| Issue | Possible Cause | Action |
| --- | --- | --- |
| Unknown denominator | Dashboard lacks cohort breakdown | Use source of truth and record estimate |
| User rate differs from attempt rate | Retries and multi-session activity | Report both and explain units |
| Major tenant affected, low global rate | Global aggregation masks cohort | Factor tenant criticality into severity |
| Unclear if transaction succeeded | Async provider/queue | Keep `unknown` state; Data Owner reconciles |
| Critical alert, low user impact | Overly sensitive technical threshold | Triage; do not auto-escalate incident |
| Warning alert, severe data exposure | Rule lacks business/security context | Security override and reassessment |
| Workaround lacks capacity | Throughput not calculated | Measure backlog and processing time |
| Telemetry source lost | Collector/permissions/retention issue | Mark confidence low; use independent sources |
| Teams disagree on severity | Missing decision owner | IC decides per policy; record dissent/evidence |
| Severity changed repeatedly | Impact shifting or unstable data | Keep decision history and rationale for each change |

## 24. Key Takeaways

A severity matrix is valuable when it describes **which users cannot complete which journeys, across what scope and duration, and with what consequences**. Define cohorts and denominators before computing rates; separate unique users from attempts; evaluate journey criticality, duration, workarounds, financial/data/security harm, and confidence. Use SEV-1 through SEV-4 as a criteria-based coordination language rather than treating illustrative thresholds as universal standards. A serious security or data integrity signal can elevate severity even when user counts are low. Severity requires a decision owner, evidence, unknowns, next review, and upgrade/downgrade triggers. Reassess when impact shifts; when the service recovers, verify data, security workstreams, and residual risks before downgrading or closing. The goal is mobilizing the right capabilities on time, communicating honestly, and minimizing harm to users.

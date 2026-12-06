# Gathering Minimum Information Before Escalating

When an alert fires or users report a service issue, the intake team often has to hand off information to the on-call engineer, technical lead, or Incident Commander (IC) within a short window. A call that merely says "the API is failing" forces the recipient to ask everything from scratch; a long handoff missing timestamps, scope, impact, or evidence does not help decide any faster. Conversely, if the on-call team tries to collect every detail before escalating, a severe incident may keep causing harm while everyone fills out forms.

**Gathering minimum information before escalating** is the skill of assembling a concise, reliable, and actionable packet so the next responsible party understands what is happening, who or what is affected, how urgent it is, where the evidence lives, and who needs to take the next step. The goal is to reduce back-and-forth clarification, preserve context, and transfer coordination ownership promptly.

Minimum information does not mean perfect information. It means a **sufficient set of facts to decide and continue investigating**, distinguishing facts, estimates, hypotheses, and unknowns. When severe indicators appear—safety hazards, data leaks, corrupted transactions, core service outages, or spreading impact—escalate immediately per policy and gather additional data in parallel.

This lesson belongs to the **Intake and Triage** chapter of module `DEVOPS_INCIDENT_MANAGEMENT`. The module builds service incident management capabilities from detection, impact classification, and Incident Command organization through investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvement, and drills. This lesson focuses on **minimum viable incident handoff during intake/triage**, and does not replace SEV policies, Security/Privacy procedures, or the IC's decision authority.

## Learning Objectives

After completing this lesson, learners can:

1. Identify the core information set needed when escalating a signal into an incident/escalation.
2. Gather service, environment, symptom, user journey, onset, scope, impact, and current state.
3. Record evidence with sources, timestamps, queries/links, and observation limitations.
4. Separate facts, estimates, hypotheses, and unknowns; avoid turning speculation into conclusions.
5. State actions already taken, outcomes, risks, and in-progress operations.
6. Identify owners, contacts, required support level, and next update time.
7. Escalate early when severe triggers occur, even when data is incomplete.
8. Perform confirmed handoffs with acknowledgment, read-back, and clear ownership.
9. Record data safely, keeping secrets or sensitive details out of inappropriate channels.

## 1. Why Is a Minimum Information Packet Needed?

An incident often passes across multiple people and teams: detector, service on-call, triage responder, IC, technical lead, business owner, Support, and dependency specialists. Every handoff risks:

- Losing timestamps or confusing detection time with impact onset.
- Confusing request attempts with user or transaction counts.
- Not knowing whether impact is ongoing or receding.
- Missing pending transactions, data integrity issues, or security risks.
- Repeating queries or actions already performed.
- Someone modifying or canceling an action currently in flight.
- Having no owner responsible for the next update.
- Recipients mistaking a hypothesis for a verified cause.

A good handoff packet helps the recipient answer quickly:

1. **What happened?** What symptom and which journey are affected?
2. **Who/what is affected?** Scope, impact, and severity?
3. **Since when?** Onset/detection and current state?
4. **What evidence supports it?** Sources, numbers, links, and limitations?
5. **What has been done?** Actions, outcomes, and risks?
6. **What is needed next?** Decisions, owners, escalation, and next update?

Not every answer must be complete. Explicitly state which answers are unknown and who is verifying them.

## 2. Minimum Viable Handoff: Core Fields

An initial handoff typically needs these information groups:

| Group | Minimum Information | Why It Is Needed |
|---|---|---|
| Identity | Incident/reference ID if assigned; service/system; environment | Identifies the exact target and record |
| Signal | Alert/customer/operator report; specific symptom | Shows what triggered the escalation |
| User/business impact | Journey, user outcome, business consequence | Prioritizes response by impact |
| Time | First observed, onset estimate/interval, detected at, as-of | Builds timeline and indicates data freshness |
| Scope | Region, tenant/cohort, client, operation, or unclear segments | Defines blast radius |
| Magnitude | Numerator/denominator/unit/window if available | Prevents meaningless numbers |
| State | Ongoing/degraded/intermittent/mitigated/monitoring/unknown | Shows current impact status |
| Evidence | Dashboard/query/log/trace/case ID and source | Lets the recipient verify |
| Actions | Actions taken, actor, timestamp, outcome | Avoids duplication or conflicting actions |
| Risks | Data/payment/security/privacy/safety/deadline | Mobilizes the right specialists |
| Ownership | Reporter, current owner, requested role/decision | Prevents unowned incidents |
| Next update | Update time or trigger; responsible owner | Maintains coordination cadence |

### 2.1. Required Information vs. Follow-Up Information

Not every field can be known right away. Categorize them:

**Must include if known at handoff time:**

- Service/system and environment.
- Observed symptom, detection source, and timestamp.
- Impact or reason impact is suspected; write "unverified" if unknown.
- Current state: ongoing, intermittent, reduced, or unknown.
- Clear risks and in-progress actions.
- Person/team holding ownership and the escalation request.

**Add promptly as appropriate:**

- Scope by region/tenant/client/journey.
- Metrics with denominators, baselines, and windows.
- Onset interval and confidence.
- Related changes/dependencies/active incidents.
- Trace IDs, correlation IDs, error signatures.
- Workarounds, mitigation options, and recovery criteria.
- Business deadlines, SLAs, or stakeholders needing notification.

**Never delay escalation for lack of:**

- Root cause.
- Exact user count.
- Complete tenant list.
- A polished dashboard.
- Investigation results for every dependency.
- Postmortem or permanent fix.

### 2.2. The "Known, Unknown, Owner" Principle

Every critical item should fall into one of three states:

- **Known:** backed by evidence or a reliable source.
- **Unknown:** missing data or inconclusive.
- **Owner:** who is responsible for turning the unknown into known, and when they will update.

A line stating "scope undetermined" is far more useful than a guessed figure. A line stating "payment pending — Payment on-call reconciling ledger — update upon results" is far more useful than "checking."

## 3. Writing Actionable Symptom Descriptions

Avoid vague descriptions like "service failing," "system slow," or "customers complaining." Descriptions should clarify:

- Which component or journey?
- What is the user doing?
- How do expected and actual outcomes differ?
- Are errors continuous or intermittent?
- What error messages/codes appear?
- Are any groups still working normally?

### 3.1. Symptom Statement Template

> **[Service/journey]** in **[environment/scope]** is experiencing **[observed symptom]** when users **[action]**. Actual result is **[outcome]** instead of **[expected outcome]**. Signal detected by **[source]** at **[timestamp/timezone]**; current state is **[ongoing/intermittent/mitigated/unknown]**.

Good example:

> Production Checkout in region A is experiencing elevated order-creation timeouts since ~09:02 UTC. Users may not know whether their order was created; 70 logical payment operations are pending/unknown in the 09:15 snapshot. Gateway alert fired at 09:12. Unique user count is undetermined; Payment Owner is reconciling the ledger.

Poor example:

> Checkout down since 9 AM, ~70 customers failing because of database.

The poor example mixes an unclear onset, an unsourced customer count, and an unverified root cause.

### 3.2. Use Neutral Language

Record what is observed without blaming individuals or teams:

- "Connection acquisition timeouts increased" instead of "DB team broke the system."
- "Revision v2 has scope overlap with the failing cohort" instead of "Release v2 caused the outage."
- "Payment status lacks a final result" instead of "Payments were lost."
- "Legacy mobile is unobserved" instead of "Mobile is unaffected."

## 4. Recording Enough Time Context to Build a Timeline

A handoff should distinguish these milestones:

| Field | Meaning |
|---|---|
| First observed | When the reporter or a specific source first observed the symptom |
| Impact onset | Estimated interval when impact began |
| Detected at | When the alert/team detected it |
| Declared at | When the incident was declared, if applicable |
| Last known good | Last window confirmed normal |
| Current as-of | Time the snapshot describes |
| Mitigation applied/effective | Command sent and time behavior actually changed |

Example:

> Last known good: 09:00–09:05 UTC. Impact onset: after 09:05 and no later than 09:10 UTC, medium confidence. Alert fired: 09:12 UTC. Snapshot as-of: 09:15 UTC.

Do not write "started 09:12" if 09:12 was only alert firing. If onset is unknown, write "undetermined" and assign an owner to check.

### 4.1. Timestamps with Timezones

Prefer ISO 8601, e.g., `2026-12-01T09:15:00Z`. If using local time, include the offset, e.g., `2026-12-01T16:15:00+07:00`. Across multiple regions, UTC makes cross-source comparison straightforward.

### 4.2. Record Metric Freshness

A figure needs both an as-of timestamp and a time window. A payment snapshot at 09:15 may differ from 09:25 as late callbacks arrive. Never carry an old figure into a new handoff without its timestamp.

## 5. Scope and Magnitude: Use the Right Units

Scope can be sliced by:

- Service, component, endpoint, or user journey.
- Region, zone, cluster, or tenant.
- Client/platform/app version.
- Operation: create/read/update/payment/callback/report.
- Data class, queue/partition, or dependency.

Magnitude must include units:

- Requests/attempts.
- Logical operations.
- Unique users/accounts if backed by an appropriate source.
- Tenants/customers.
- Transactions/orders/jobs/records.
- Queue backlog and oldest age.

Example:

> 180/1,000 logical checkout operations failed definitively during 09:10–09:15 UTC in region A; 70/1,000 pending/unknown. Unique users cannot be inferred from this source.

Never write "18% of users affected" when the actual denominator is logical operations.

### 5.1. When Quantitative Data Is Not Yet Available

Record bounded qualitative scope:

> Impact confirmed on web checkout in region A via business SLI and 3 deduplicated Support cases. Tenant-level scope unavailable; mobile telemetry missing. No reliable user-count estimate yet.

This is a valid handoff if impact may be significant. The recipient knows exactly what to investigate next.

### 5.2. Separate Affected and Unknown

| Group | Status | Basis |
|---|---|---|
| Web checkout / region A | Confirmed affected | Business completion dropped |
| Payment status | Likely affected | Pending count increased |
| Mobile / region B | Unknown | Insufficient telemetry |
| Order history read | Checked unaffected in measured window | Synthetic + business metrics |

Never turn unknown into unaffected just because no alert fired.

## 6. Evidence: Provide Sources, Not Just Conclusions

A good handoff lets the recipient verify conclusions without asking "where is the evidence?"

### 6.1. Minimum Evidence Record

Each evidence item should record:

- Source type: alert, dashboard, metric, trace, log, ledger, Support, vendor.
- Accessible link/ID or query reference.
- Timestamp and timezone.
- Time range.
- Service, region, tenant/cohort, and operation.
- Numerator/denominator/unit if metric-based.
- Sampling, retention, ingestion lag, or limitations.
- What the evidence supports or contradicts.

### 6.2. Evidence vs. Interpretation

Keep separate:

- **Fact:** 180/1,000 logical operations failed definitively.
- **Observation:** Support received 3 cases regarding unclear order status.
- **Hypothesis:** Checkout v2 or shared DB path may be involved.
- **Unknown:** Unclear whether the 70 pending operations committed.
- **Action:** Payment Owner checks ledger/provider.

Never write "database caused errors" if evidence only shows connection wait rose over the same period.

### 6.3. Avoid Unopenable Links

If recipients lack access to a dashboard or log view:

- Record the query name and appropriate workspace.
- Request access via approved channels.
- Include safe aggregated figures in the handoff.
- Do not copy sensitive data into broader channels.

Never put tokens, passwords, private keys, raw secrets, PII, or payment data into handoff text. Use access-controlled evidence stores and reference IDs.

## 7. Special Risks That Must Be Highlighted Immediately

Some risks cannot wait for complete scope or root-cause analysis.

### 7.1. Data Integrity and Transactions

- Duplicate or missing transactions/orders.
- Timeouts where side effects may have committed.
- Payments/orders in pending/unknown state.
- Data written incorrectly, stale, or inconsistent.
- Queue messages dropped, DLQed, or nearing TTL.
- Replication/failover risking consistency loss.

Handoffs must name the domain owner and warn against blind retries/replays.

### 7.2. Security and Privacy

- Unauthorized access or misconfigured access controls.
- Tokens/sessions/keys/certificates exposed or misused.
- Personal/sensitive data appearing in the wrong place.
- Auditing/monitoring unreliable or disabled.
- Suspected exfiltration or privilege escalation.

Trigger Security/Privacy procedures per policy as soon as triggers appear. Do not wait to count exact records or users before escalating. Restrict recipients and evidence details on a need-to-know basis.

### 7.3. Safety, Availability, and Disaster Recovery

- Control systems capable of physical/safety impact.
- Loss of both primary and standby.
- Failover carrying split-brain risk.
- Backups/restores failing recovery targets.
- Exhausted headroom or risk of cascading outage.

Clearly name required specialists/owners and hazardous operations to avoid.

### 7.4. Business Deadlines and Obligations

- Payment cutoffs, settlements, or reconciliations.
- SLA/contract deadlines.
- Regulatory/reporting batches.
- Fulfillment, bookings, or customer entitlements.
- Partners depending on callbacks or file deliveries.

Do not draw legal conclusions or estimate financial losses without sourced authority. State the trigger and the specialist owner needed to verify.

## 8. What Has Been Done and What Is In Progress

Recipients need to know actions already taken so they do not repeat, undo, or collide with them.

### 8.1. Brief Action Log

| Time | Action | Person/Role | Result | Status |
|---|---|---|---|---|
| 09:14 UTC | Checked business SLI | On-call | Completion drop in region A | Done |
| 09:16 UTC | Compared revisions | Service owner | Cohort v2 overlaps partially with scope | Done; inconclusive |
| 09:18 UTC | Paged Payment Owner | On-call | Reconciling pending items | In progress |
| 09:20 UTC | Proposed reducing canary | Technical Lead | Awaiting IC decision | Proposed |

### 8.2. Distinguish Proposed, Approved, Applied, and Effective

- **Proposed:** option raised.
- **Approved:** appropriate authority agreed.
- **Applied/requested:** command sent or accepted by controller.
- **Effective:** runtime/traffic actually changed.
- **Verified:** user/business outcome met defined criteria.

Do not write "rolled back" if the command was merely accepted. Do not treat an in-progress action as completed.

### 8.3. Risks of In-Flight Actions

Record:

- Who is executing?
- Expected effect?
- Stop conditions?
- Is it reversible?
- Who is observing?
- Is another incident/IC coordinating the shared resource?

If an action's owner or status is unclear, verify before someone else reruns it.

## 9. Routing to the Right Escalation Target and Level

Not every signal needs the same responders. Routing to the right role speeds up resolution.

| Trigger | Escalation Target/Role per Policy |
|---|---|
| Critical user journey disrupted or impact spreading | Service on-call, IC/incident manager |
| Multiple services failing or shared resource saturated | Platform/dependency owner and relevant IC |
| Payment/data state unknown, duplicate, or corrupted | Payment/Data owner; IC |
| Suspected unauthorized access/PII exposure | Security/Privacy incident process immediately |
| Vendor/provider outage | Dependency owner/vendor liaison; IC if impact meets trigger |
| Critical tenant/customer blocked | Service owner, account/business owner, and IC per policy |
| Capacity headroom exhausted, cascading outage risk | SRE/platform/on-call and IC |
| Technical alert only, user impact unverified | Service on-call/triage owner to verify; escalate if risk grows |

### 9.1. Follow Policy for SEV; Do Not Invent New Scales

Handoffs should provide:

- User/business impact and criticality.
- Scope, magnitude, duration, and trend.
- Data/security/safety risks.
- Workarounds and recoverability.
- Shared dependencies/blast radius.
- Confidence and unknowns.

The IC or authorized role assigns severity per the organization's SEV policy. Never alter severity based solely on an ad-hoc scoring table from a lesson.

### 9.2. Escalate in Parallel Across Multiple Risk Types

A payment incident may require both the IC and Payment Owner; if PII is suspected, Security/Privacy must be paged immediately via their dedicated process. Do not wait for one group to reply before paging another when multiple risks are active.

## 10. When to Escalate Immediately Despite Incomplete Information

**Completeness must never come ahead of safety and containment.** Escalate immediately when policy triggers are met, such as:

- Indications of safety hazard or physical impact.
- Suspected unauthorized access, data leak, or credential compromise.
- Ongoing uncertain side effects, duplicates, or data corruption.
- Broad disruption to a critical journey or fast-spreading impact.
- Multiple services/regions degrading, potential shared dependency collapse.
- Both primary and failover paths unavailable.
- Risk of missing a severe deadline/SLA or losing recoverability.
- No identifiable owner while impact grows.

In these cases, send a brief handoff packet:

1. Service/system and critical trigger.
2. Confirmed symptom/impact.
3. Detection timestamp and estimated onset if known.
4. Known scope and key unknowns.
5. Active risks.
6. In-flight actions and actor.
7. Roles needed immediately.

Assign owners to the remaining gaps once escalation is underway.

## 11. Confirmed Handoff: Transferring Information and Ownership

Sending a message does not mean the recipient has accepted responsibility. A handoff requires confirmation.

### 11.1. Handoff Steps

1. **Prepare:** draft summary per template, attach evidence, list unknowns.
2. **Route:** send to the right channel/role per policy, stating the request clearly.
3. **Acknowledge:** recipient confirms receipt and grasps priority.
4. **Read-back:** recipient restates impact, risks, in-progress actions, and next steps.
5. **Assign:** explicitly record who owns the incident next and who holds other workstreams.
6. **Close the loop:** reporter knows handoff is complete and where the canonical incident record/channel is.

### 11.2. When No One Responds

- Follow escalation paths/on-call fallbacks per policy.
- Retain current ownership until acknowledgment or confirmed transfer.
- Escalate to IC/manager if response times exceed procedure limits.
- Never leave an incident in a "sent" state without an accepting owner.

### 11.3. Sample Read-Back

The recipient confirms:

> "I acknowledge handoff for INC-[ID]. Impact is currently confirmed on [scope/journey], onset [interval], snapshot [as-of]. Key unknown risk is [unknown]. In-progress action is [action/owner]. I am taking the [role] role and will check [next action], updating at [time/trigger]."

Read-back catches misunderstandings early—especially around pending transactions, ongoing rollbacks, or linked incidents.

## 12. Short Handoff Template for Incident Channels

```text
INCIDENT HANDOFF — [ID or NEW INTAKE]
As of: [ISO 8601 timestamp + timezone]

SERVICE / ENVIRONMENT
- Service/system:
- Environment:
- Region / tenant / client / journey:

WHAT HAPPENED
- Signal/source:
- Symptom and expected vs actual outcome:
- Current state: ongoing / intermittent / degraded / mitigated / unknown

USER / BUSINESS IMPACT
- Confirmed affected:
- Likely affected:
- Checked unaffected:
- Unknown:
- Magnitude (numerator / denominator / unit / window):
- Data, payment, security, privacy, safety or deadline risk:

TIME
- First observed:
- Impact onset interval / confidence:
- Detected at:
- Snapshot as of:

EVIDENCE
- Dashboard/query/trace/log/case IDs:
- Key facts:
- Sampling, gaps or limitations:

CHANGES / RELATED INCIDENTS
- Recent change IDs:
- Active/related incident IDs and IC:
- Relationship: confirmed / suspected / unknown

ACTIONS
- Completed:
- In progress (owner / status):
- Proposed (approval needed):
- Result and side effects:

HANDOFF REQUEST
- Requested role / decision:
- Current owner:
- Receiving owner:
- Next update (time or trigger):
- Canonical incident channel / record:
```

This template may be shortened depending on the channel, while retaining fields related to impact, risk, actions, and ownership.

## 13. YAML Template for Minimum Viable Handoff

This is an **illustrative reference framework**, not a production schema. Map fields and enums to your organization's incident system; omit inapplicable fields while explicitly keeping unknowns.

```yaml
handoff:
  incident_id: "INC-EXAMPLE-007"
  record_status: "NEW_INTAKE"
  created_at: "2026-12-01T09:20:00Z"
  snapshot_as_of: "2026-12-01T09:20:00Z"
  service:
    name: "checkout"
    environment: "production"
    region: "region-a"
  signal:
    type: "BUSINESS_SLI_AND_ALERT"
    source: "Approved dashboard/query reference"
    symptom: "Checkout logical operations timeout"
    expected_outcome: "Order created with a verifiable final state"
    observed_outcome: "Some operations are failed or pending/unknown"
    current_state: "ONGOING"

  impact:
    journeys:
      - "create-order"
      - "payment-status"
    confirmed_scope:
      - "region-a / web cohort"
    likely_scope:
      - "payment operations in the same window"
    checked_unaffected:
      - "Not established"
    unknown:
      - "Unique user count"
      - "Final state of pending payment operations"
    magnitude:
      unit: "logical operations"
      window: "2026-12-01T09:10:00Z..09:15:00Z"
      started: 1000
      failed_definitive: 180
      pending_unknown: 70
      completed_correctly: 750
    business_consequence:
      - "Users may not know whether an order/payment completed"

  timeline:
    first_observed_at: "2026-12-01T09:06:00Z"
    impact_onset:
      earliest_plausible: "2026-12-01T09:02:00Z"
      latest_confirmed: "2026-12-01T09:05:00Z"
      confidence: "MEDIUM"
    detected_at: "2026-12-01T09:12:00Z"

  evidence:
    - id: "EVD-BIZ-01"
      type: "BUSINESS_METRIC"
      reference: "Restricted dashboard/query link"
      time_range: "Absolute UTC range"
      supports: "Logical completion decline"
      limitations:
        - "Does not identify unique users"
    - id: "EVD-PAY-01"
      type: "LEDGER"
      reference: "Restricted reconciliation reference"
      supports: "Pending/unknown operation state"

  risks:
    data_integrity: "PENDING_RECONCILIATION"
    payment: "PENDING_OPERATIONS_EXIST"
    security_privacy: "NO_TRIGGER_OBSERVED_OR_NOT_ASSESSED"
    safety: "NOT_ASSESSED"
    deadline_sla: "CHECK_WITH_BUSINESS_OWNER"

  actions:
    completed:
      - action: "Checked business SLI"
        owner: "Service on-call"
        at: "2026-12-01T09:14:00Z"
        result: "Completion decline confirmed"
    in_progress:
      - action: "Reconcile pending payment state"
        owner: "Payment on-call"
        since: "2026-12-01T09:18:00Z"
    proposed:
      - action: "Reduce canary"
        approval: "PENDING_IC_DECISION"

  handoff:
    requested_role: "Incident Commander"
    requested_decision: "Confirm incident coordination and mitigation priority"
    current_owner: "Service on-call"
    receiving_owner: "PENDING_ACKNOWLEDGEMENT"
    next_update: "Next IC update or ledger result"
    canonical_channel: "Approved incident channel"

  audit:
    prepared_by: "Triage responder"
    reviewed_by: "PENDING"
    version: 1
```

Never use example IDs, timestamps, or metrics as real data. Do not store customer info/PII/secrets in YAML unless the incident repository has appropriate access controls.

## 14. Structuring Handoffs by Urgency

Three lengths can be used under one principle: high risks escalate immediately.

### 14.1. Urgent Handoff (30–60 Seconds)

Use when facing safety/security/data risk, critical journey outage, or rapidly spreading impact:

> "Need IC/Security immediately for [service/environment]. [Journey] is experiencing [symptom] in [confirmed scope] since ~[onset/first observed]. [Business/security/data risk] is active. Initial evidence: [source]. In-progress action: [action/owner]. Key unknown: [unknown]. I need [role/decision] immediately; details will follow in the incident record."

### 14.2. Standard Handoff

Use when there are a few minutes to compile impact, scope, timeline, evidence, actions, and owner. Use the template in Section 12.

### 14.3. Supplemental Follow-Up After Escalation

Once an IC is active, add:

- Cohort/tenant/region scope.
- Narrowed onset interval.
- Change/dependency correlation.
- Business/data reconciliation.
- Mitigation results and side effects.
- Recovery criteria and residual risk.

Do not resend the entire initial packet every time. State what is new, what changed, and the snapshot time.

## 15. Assigning Follow-Up Work After Handoff

A useful handoff binds each unknown to an accountable owner:

| Question | Appropriate Owner | Evidence Needed |
|---|---|---|
| Which tenants does impact cover? | Service/Product analyst | Business SLI by tenant |
| Did pending payments commit? | Payment owner | Ledger/provider reconciliation |
| Is the shared DB affecting multiple callers? | Platform/DB owner | Connections, locks, shards, and caller metrics |
| Is a release/config involved? | Change owner/Technical Lead | Audit, effective state, cohort |
| Is there a security/privacy trigger? | Security/Privacy | Investigation procedure and protected evidence |
| What should customers be told? | Comms/Support + IC | Verified scope, approved message |
| When can recovery be confirmed? | Service owner/SRE | Business SLI and recovery gate |

Never assign "investigate further" to a generic group. Record the role/owner, expected deliverable, and update trigger.

## 16. Practice: Escalating a Checkout Incident

**Hypothetical scenario:** Gateway alert fires at 09:12 UTC. Business SLI shows logical checkout completion dropped in region A around 09:04. Support has three deduplicated cases. 70 payment operations are pending/unknown. Checkout v2 is at 20% canary; a shared DB incident is also in Mitigating state.

### 16.1. Initial Information Packet

| Field | Content |
|---|---|
| Service/environment | Checkout / production |
| Signal | Gateway alert + business SLI + Support |
| Journey | Create order / payment status |
| Onset | Estimated 09:02–09:05 UTC; medium confidence |
| Detected | 09:12 UTC |
| Scope | Region A, web cohort; tenant-level scope under check |
| Magnitude | 180/1,000 failed definitively; 70 pending/unknown in example window |
| Business risk | Users unsure of order/payment status |
| Change | Checkout v2 20% canary; scope overlap being verified |
| Related incident | Shared DB incident in Mitigating; need to contact Platform IC |
| Action | Payment reconciliation in progress; no rollback approved yet |
| Requested | IC takes coordination, assesses SEV per policy, coordinates Platform/Payment |

### 16.2. 30-Second Handoff

> "Need IC for production Checkout. Create-order in region A has been degraded since ~09:02–09:05 UTC; alert fired at 09:12. In the 09:10–09:15 window, 180/1,000 logical operations failed definitively and 70 are pending/unknown. Checkout v2 canary and a shared DB incident are being checked; cause not concluded. Payment Owner is reconciling. Requesting IC to take coordination and connect with Platform IC."

### 16.3. What Not to Wait For

- Do not wait to know exact unique user counts.
- Do not wait to determine whether Checkout v2 or the database is root cause.
- Do not wait for a full tenant list while impact is ongoing.
- Do not advise customers to retry pending transactions.
- Do not roll back or raise shared DB quotas before confirming authority and safety.

## 17. Other Handoff Scenarios

### Scenario A — Technical Alert Only

One pod hits 95% CPU, no business impact seen yet, other replicas normal.

*Handoff:* Record technical signal, service/environment, pod/region, onset/detection, unverified user impact, evidence, and owner continuing to monitor. Do not call it a user outage without evidence.

### Scenario B — Suspected Data Corruption

A report API returns 200 yet serves wrong data; unknown how many tenants downloaded it.

*Handoff:* Escalate to Data owner and IC per policy; state data class, time range, report/version, detection source, unknown scope, and any approved hold on further publication. Do not wait to count every downloader.

### Scenario C — Security Alert

An account appears able to read records outside its tenant.

*Handoff:* Trigger the Security/Privacy process immediately; record account/reference in approved channels, resource/data class, timestamp, access evidence ID, approved containment actions, and recipient. Never send raw PII/tokens to general channels.

### Scenario D — Vendor Outage

Payment provider reports degradation; internal callbacks are backlogged while API requests still return 200.

*Handoff:* Record provider event/source, affected operation, region/account scope if known, pending transactions, queue age, reconciliation owner, and next update. Do not declare payments successful from HTTP 200 alone.

### Scenario E — Unknown Service Owner

An alert fires on a shared endpoint; the service catalog has no clear owner.

*Handoff:* Record endpoint/route, known consumers, impact, evidence, and ongoing owner lookup. Escalate via platform/on-call fallback; retain an intake coordinator until acknowledged.

### Scenario F — Incident Already Handled by Another Team

Another group reports a database incident is Mitigating; Checkout just started seeing timeouts.

*Handoff:* Record incident ID, current IC, mitigation, scope, and shared-resource questions. Contact IC/liaison; do not spin up a separate workstream changing quotas independently.

### Scenario G — No Reliable Counts Available

Customers report "many people" cannot log in; telemetry is missing.

*Handoff:* Record customer report source, time, verified cohorts/tenants, login journey, telemetry gap, and inspecting owner. Never fabricate a user count.

### Scenario H — Impact Decreased While Backlog Remains

The API recovered, yet the callback queue remains backlogged and payment statuses have not updated.

*Handoff:* Record current API state, residual business impact, queue age/oldest message, payment owner, replay/reconciliation state, and recovery criteria. Do not mark resolved just because endpoints are green.

### Scenario I — Change Still Rolling Out

A canary continues expanding while errors appear.

*Handoff:* State change ID, cohort, rollout/effective state, onset, and scope overlap; request IC/change authority to decide on hold/stop per policy. Do not alter the rollout without authority.

### Scenario J — Multiple Regions Degrading

Latency rises in three regions while one region has no telemetry.

*Handoff:* Separate confirmed regions from the unknown region; include denominators/time windows and sources; note potential shared dependency and verifying owner. Never claim global impact without data.

### Scenario K — Unclear Pending vs. Failed

Requests time out after calling the provider, with no final response.

*Handoff:* Record pending/unknown state, logical operation reference in an authorized store, do not advise blind retries, and assign domain owner to reconcile.

### Scenario L — Unable to Reach On-Call

Severe impact while primary on-call does not respond.

*Handoff:* Use escalation fallback/manager/IC path per policy, log contact attempt timestamps and acknowledgment state. Retain ownership until a recipient confirms.

## 18. Common Mistakes When Gathering Information

| Mistake | Why It Causes Harm | How to Improve |
|---|---|---|
| Waiting for root cause before escalating | Delays containment | Escalate with clear facts and hypotheses |
| Sending only "service down" | Recipients do not know journey/scope | Describe expected vs. actual outcome |
| Sending numbers without denominators | Easy to misjudge magnitude | Include numerator/denominator/unit/window |
| Calling requests users | Inflates or distorts impact | Use logical operations or sourced unique users |
| Using detection time as onset | Distorts timeline and duration | Separate onset interval and `detected_at` |
| Omitting snapshot time | Numbers go stale quickly | Include as-of and time range |
| Writing hypotheses as facts | Misleads decisions | Separate facts/estimates/hypotheses/unknowns |
| Omitting data/security risks | Wrong or late escalation | Maintain explicit risk triggers |
| Not logging actions taken | Duplicated work or broken state | Action log with owner/time/result |
| Not separating proposed vs. effective | False belief system changed | Record action lifecycle |
| Sending a message without ack | Incident may remain unowned | Require read-back and owner acceptance |
| Dumping full logs into general channels | Leaks secrets/PII, adds noise | Link access-controlled evidence |
| Overly long template in first minute | Recipients miss the trigger | Send short handoff, supplement later |
| Too brief with no next action | Nobody knows what to do | State requested role/decision/owner |
| Merging incidents with unclear ties | Loses ownership and scope | Record IDs and evidence-backed relationships |
| Not updating when scope shifts | Decision-makers use stale snapshots | Version/update and highlight delta |
| Treating "sent" as "handed off" | Nobody accepted responsibility | Require acknowledgment/read-back |
| Omitting unknowns | Recipients assume no impact | Explicitly list unknowns and assign owners |

## 19. Writing a Good Handoff in Three Lengths

### 19.1. Single Opening Sentence

> "Need [role] to take [service/incident] because [impact/risk] is occurring in [scope], confirmed by [source] at [time]; currently need decision/support on [next action]."

### 19.2. Five-Line Summary

1. **Service/journey:** what is failing?
2. **Impact/scope:** who or which operation is affected?
3. **Time/state:** onset/detection/as-of and current state?
4. **Evidence/risk:** which sources support it, what special risks exist?
5. **Owner/ask:** who is doing what, what decision is needed, when is the next update?

### 19.3. Full Packet

Use the Section 12 template or Section 13 YAML, attaching the evidence register and action log. Never copy sensitive data into unauthorized locations.

## 20. Measuring Handoff Quality

Handoff quality can be judged by how well it enables the recipient to take the right action immediately without basic clarifying rounds.

### 20.1. Quality Criteria

| Criterion | Check Question |
|---|---|
| Clarity | Are symptom and user outcome clear? |
| Impact | Are affected parties/operations and severity clear? |
| Time | Are onset/detection/as-of and timezone present? |
| Evidence | Are verifiable sources/links/queries provided? |
| Uncertainty | Are facts, estimates, hypotheses, and unknowns separated? |
| Risk | Are data/security/safety/payment/deadline risks stated? |
| Actions | Are completed actions, in-flight actions, and results clear? |
| Ownership | Are receiving owner, acknowledgment, and next update present? |
| Safety | No leaked secrets/PII and no unauthorized action proposals? |

### 20.2. Process Improvement Metrics

Organizations can track:

- Rate of handoffs containing service, impact, time, evidence, and owner.
- Number of clarifying rounds needed for basic context.
- Time from first signal to right owner acknowledgment.
- Rate of handoffs lacking a receiving owner.
- Rate of action logs distinguishing proposed/applied/effective.
- Incidents needing scope/onset corrections due to unclear initial handoffs.
- Delayed escalations caused by waiting for complete data.

These metrics are used to improve templates, telemetry, and training—never to blame responders. Complex incidents can legitimately have unknowns even when responders follow the process properly.

## 21. Practice Exercises: Completing a Handoff

**Exercise 1 — Alert and Support mismatch.** Alert shows gateway 5xx; Support says users cannot place orders; business SLI has no data yet.

*Task:* Write a symptom statement; separate facts and unknowns; name who checks business outcomes; decide whether policy escalation triggers apply.

**Exercise 2 — Retries triple request volume.** 3,000 attempts, 1,000 logical operations, 100 failed, 50 pending.

*Task:* Record magnitude with proper unit, time window, and limitations; do not infer unique users.

**Exercise 3 — Payment unknown.** 20 requests time out after sending to provider; unclear whether provider captured.

*Task:* State data/payment risk, warn against blind retries, assign Payment Owner, and specify required evidence.

**Exercise 4 — Single tenant blocked.** Large tenant cannot check out; global error rate is only 0.5%.

*Task:* Record tenant scope, criticality/deadline, and reason for policy escalation.

**Exercise 5 — Suspected security issue.** A user may be able to read records outside their tenant.

*Task:* Write an urgent handoff to Security/Privacy and IC; avoid placing PII/tokens in general channels.

**Exercise 6 — Active incident already has an IC.** Platform is handling a shared DB incident; service team wants to raise quota.

*Task:* Write a coordination request with impact evidence and trade-offs; do not alter shared mitigation unilaterally.

**Exercise 7 — Unclear onset.** Alert at 10:15; business data only has buckets for 10:00–10:10 and 10:15–10:20.

*Task:* Record an onset interval or appropriate unknown; do not assign 10:15 as onset.

**Exercise 8 — Action in progress.** An engineer sent a rollback command; controller has not confirmed traffic shifted.

*Task:* Record proposed/requested/applied/effective states; specify owner and verification.

**Exercise 9 — No owner.** A shared endpoint is throwing errors; catalog lists no owning team.

*Task:* Record technical scope, escalation fallback, and how ownership is held until acknowledged.

**Exercise 10 — Impact dropped while backlog remains.** API is green again, queue age is 40 minutes, and reports are stale.

*Task:* Record current state and residual impact; do not declare resolved based solely on endpoints.

## 22. Pre-Escalation Checklist

**Identification and Symptom**

- [ ] Service/system, environment, and incident/reference ID (if assigned) are included.
- [ ] Expected vs. actual outcome and user journey are described.
- [ ] Detection source and observation timestamp are stated.
- [ ] Current state is clear: ongoing/intermittent/degraded/mitigated/unknown.

**Impact and Time**

- [ ] Confirmed impact is stated, or explicitly marked unverified.
- [ ] Scope separates confirmed/likely/unaffected/unknown.
- [ ] Figures include numerator/denominator/unit/window or state no reliable count exists.
- [ ] Onset/detection/as-of are separated; timestamps include timezone.
- [ ] Data/payment/security/privacy/safety/deadline risks are noted if present.

**Evidence and Actions**

- [ ] Source/link/query/ID and sampling/telemetry limitations are included.
- [ ] Facts, estimates, hypotheses, and unknowns are separated.
- [ ] Related changes/active incidents are included if known.
- [ ] Action log includes owner, time, result, and proposed/applied/effective state.
- [ ] No secrets, tokens, private keys, PII, or raw payment data are posted in inappropriate channels.

**Ownership and Handoff**

- [ ] Sent to the right role/channel per policy with a clear requested decision.
- [ ] Current owner and receiving owner are identified.
- [ ] Recipient acknowledged/read back.
- [ ] Critical unknowns have a DRI and next update.
- [ ] Canonical incident record/channel is specified.
- [ ] Escalation is not delayed for lack of root cause or perfect data.

## Key Takeaways

**A strong handoff lets the recipient act correctly on the first try: understanding symptoms, impact, timing, evidence, risks, actions taken, and next steps.** Gather minimum information covering service/journey, scope, onset/detection/as-of, magnitude with units, evidence, and ownership. Separate facts from hypotheses, and list unknowns alongside who is verifying them.

When signs of security, privacy, safety, data integrity, payment, or critical journey outage appear, escalate immediately per policy and enrich details in parallel. A handoff is complete only when the recipient acknowledges, reads back key points accurately, and next ownership is clear. This practice equips Incident Command with accurate context, cuts down clarifying loops, prevents conflicting actions, and maintains a trustworthy record throughout response.

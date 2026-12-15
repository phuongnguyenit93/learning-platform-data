# Tracking Exceptions in Security Assurance

## 1. Exceptions Must Be Tracked Like Time-Bound Risks

In a **Security Assurance** program, organizations use security requirements, policies, control standards, risk assessments, testing, and audits to produce evidence that systems meet security objectives. In practice, an asset or process sometimes cannot immediately satisfy a requirement: a legacy app may lack support for the desired authentication mechanism, a system may need a temporary network connection during migration, or a safeguard must roll out in phases.

An **exception** is a bounded deviation from a requirement, policy, standard, or security control that an organization **evaluates and conditionally permits** under defined authority and timeframes. Temporary permission does not mean the risk vanished or the security requirement ceased to exist.

**Exception tracking** is the ongoing activity of identifying which exceptions are under review, approved, active, expiring soon, overdue for review, in breach of conditions, expired, or closed. For each exception, track **residual risk, accountable owners, compensating controls, reassessment dates, next decisions, and evidence**.

For example: a partner-integration service missed its deadline to deploy mutual TLS (mTLS). The risk owner agrees to a 30-day exception for **one exact endpoint**, conditioned on partner IP allowlisting, anomalous traffic monitoring, and completing migration. If allowed IPs expand, monitoring rules are disabled, or the 30-day window ends, the exception must be reassessed immediately; it cannot be assumed valid simply because an old approval ticket exists.

### 1.1. Distinguishing Related Objects

| Object | Core Question | Role in Tracking |
| --- | --- | --- |
| **Finding** | What issue did testing/auditing observe? | Records a deviation or weakness requiring treatment |
| **Remediation** | Who fixes it, how, and when is verification done? | Tracks returning the system to a compliant state |
| **Exception** | Which deviation is temporarily permitted, under what conditions? | Tracks scope, duration, approval, and attached duties |
| **Risk acceptance** | Who holds authority to accept residual risk and for how long? | Governance decision that may ground an exception; policy-dependent |
| **Compensating control** | Which measure lowers risk while the original requirement is unmet? | Must be monitored for effectiveness with evidence, not just described |
| **Waiver/variance** | Does the organization have separate exception terms for this requirement type? | Map cleanly to the same control workflow to avoid blind spots |

A finding may link to a valid exception while remaining open. **Closing an exception** and **closing a finding** are two distinct decisions; a finding is confirmed remediated only when treatment criteria and corresponding evidence pass.

## 2. Tracking Objectives and Principles

Effective exception tracking satisfies several objectives simultaneously:

1. **Risk visibility:** know which assets, services, data, and requirements are affected, residual risk level, and exposure duration.
2. **Accountability:** each exception has an owner managing progress and a risk owner accountable for the risk decision; approvals belong to proper authority tiers.
3. **Condition binding:** record compensating controls, validity criteria, check methods, reassessment triggers, and expiration timestamps.
4. **Time-boundedness and exit:** exceptions must have plans for closure, transition, or next decisions, avoiding indefinite existence.
5. **Evidenced:** inspectors can reconstruct the decision, context at approval time, events during validity, and closure/renewal rationale.
6. **Early change detection:** incidents, architectural changes, assets, environments, vendors, or compensating control health shifts can render old decisions invalid.

Foundational principles:

- Decisions must carry **exact scope and timestamps**; avoid vague approvals like "entire system" when only one connection needs an exception.
- One approved exception does not automatically apply to similar systems, environments, or accounts.
- Never merely bump an expiration date in a ticket and overwrite prior decision traces.
- Exception data must distinguish **approval state** from **current monitoring status**, because a historical approval may have expired or failed its conditions.
- Tooling-based exception tracking never replaces independent Security Assurance evaluation or risk owner decisions.

## 3. Exception Records and Minimum Data Fields

An **exception register** provides a single source of truth for tracking. It may live in a GRC platform, issue tracker, or database, provided it supports access control, events, and evidence.

| Group | Required Data | Rationale |
| --- | --- | --- |
| Identity | `exception_id`, exception type, linked tickets | Traceability and deduplication across tools |
| Deviated requirement | Control/policy/standard code, version, requirement text | Know precisely what is unmet |
| Scope | Application, asset ID, environment, accounts, connections, data, applicable regions | Prevent out-of-scope exception reuse |
| Rationale | Technical/business barrier, evaluated options, impact if ungranted | Basis for decision |
| Risk | Threat scenario, likelihood, impact, pre/post-control risk, residual risk rating | Determine acceptance tier and monitoring priority |
| Accountability | Requester, exception owner, remediation owner, risk owner, approver, security reviewer | Accurate notifications and escalation |
| Conditions | Compensating controls, metrics/check sources, pass criteria, reporting duties | Measure real effectiveness |
| Time | `requested_at`, `approved_at`, `starts_at`, `expires_at`, `next_review_at`, `closed_at` | Determine validity, overdue status, and history |
| Exit plan | Action items, milestones, due dates, deployment and verification confirmations | Curb prolonged dependency |
| Decision | Approve/reject/revoke, authority, approved scope, rationale, version | Proof of risk-acceptance authority |
| Evidence | Assessment docs, control logs, test results, change records, review minutes | Support assurance/audits |
| Events | Reviews, scope/risk/control shifts, renewals, alerts, escalations, new decisions | Reconstruct lifecycle without overwriting history |

Use timezone-aware timestamps; e.g., store UTC and display in `Asia/Ho_Chi_Minh`. The **half-open validity** convention `[starts_at, expires_at)` means the exception is valid from `starts_at` and **expires right at** `expires_at`. When policy specifies dates only, standardize exact hours and timezones so "still valid" does not vary across systems.

Records and evidence can expose sensitive details about vulnerabilities, entry points, and architecture; viewing, editing, and exporting must obey role-based access controls with audit logging. Never put passwords, private keys, or secrets into exception descriptions.

## 4. Roles and Segregation of Duties

| Role | Primary Responsibilities | Control Point |
| --- | --- | --- |
| **Requester** | Proposes exception and supplies business/technical justification | Clearly state scope, reason, and needed dates |
| **Exception owner** | Maintains record, updates status, tracks conditions and review milestones | Prevent orphaned records or missing info |
| **Remediation owner** | Executes root fix or replacement plan | Report progress, dependencies, ETA, and rollout evidence |
| **Control owner / service owner** | Verifies and operates compensating controls on affected assets | Supply evidence controls remain active |
| **Risk owner** | Assesses and bears accountability for residual risk within authority | Revisit decision if risk exceeds bounds or conditions shift |
| **Security Assurance/GRC** | Checks completeness, supports evaluation, monitors condition compliance, reports | May require reassessment/escalation; approval authority defined by policy |
| **Authorized approver** | Approves, rejects, revokes, or re-approves per authority matrix | Never let requester self-approve their own exception |
| **Internal audit/independent reviewer** | Samples records, evidence, and process effectiveness | Independence per governance rules |

One person may cover multiple roles in smaller organizations, provided conflicts of interest are mitigated—for instance, separating proposal from approval or adding independent review layers.

## 5. Exception Lifecycle and Observable States

### 5.1. Typical Workflow

```mermaid
flowchart TD
    A["Receive exception request"] --> B["Identify deviated requirement and scope"]
    B --> C["Assess risk and compensating controls"]
    C --> D{"Eligible for approval?"}
    D -->|"Insufficient info"| E["Request clarification"]
    E --> C
    D -->|"No"| F["Reject and track remediation requirement"]
    D -->|"Yes"| G["Approve with conditions, owner, and expiry"]
    G --> H["Activate and monitor periodically"]
    H --> I{"Risk/conditions changed?"}
    I -->|"Yes"| J["Reassess, mitigate, or revoke"]
    J --> H
    I -->|"No"| K{"Expiring soon or review due?"}
    K -->|"Yes"| L["Review and decide next step"]
    L -->|"Need more time"| M["Assess, re-approve, and log history"]
    M --> H
    L -->|"Resolved"| N["Verify original control and close exception"]
    K -->|"No"| H
```

Approvals should grant the **minimum necessary duration** alongside a plan to eliminate the deviation. Requests may be rejected if residual risk exceeds thresholds, mandatory compensation is absent, or the requester fails to provide justification.

### 5.2. Decision State Differs from Monitoring State

Store two sets of states separately:

**Decision/workflow state** (examples): `DRAFT`, `SUBMITTED`, `NEEDS_INFO`, `APPROVED`, `REJECTED`, `REVOKED`, `CLOSED`.

**Derived monitoring status** (multiple may apply simultaneously): `NOT_YET_EFFECTIVE`, `ACTIVE`, `EXPIRING_SOON`, `EXPIRED`, `REVIEW_OVERDUE`, `CONTROL_FAILED`, `EVIDENCE_STALE`, `SCOPE_CHANGED`.

For instance, a record has `decision_state=APPROVED`, yet if `expires_at` has passed, `monitoring_state=EXPIRED`. Displaying "APPROVED" alone misleads operators into thinking the exception remains active.

Never force all warnings into one mutually exclusive status. One exception can simultaneously be **expiring soon, overdue for review, and failing a compensating control**. Dashboards should allow viewing multiple warning flags per record.

### 5.3. When Is an Exception Currently Active?

At reporting cut-off `as_of`, minimum conditions usually include:

1. A recognized **APPROVED** decision issued by an authorized tier.
2. `starts_at <= as_of < expires_at` with both timestamps valid.
3. Neither revoked nor closed; inspected scope truly falls within approved scope.
4. Mandatory compensating control and operational conditions pass per policy.

An overdue review is an **escalation event**. Policy must explicitly state whether an overdue review automatically invalidates the exception rather than leaving it to guesswork. Conversely, breaching a material condition specified in the decision can require suspending/revoking or urgent decisioning.

## 6. Periodic and Event-Driven Monitoring Mechanisms

Exception tracking should not stop at a single pre-expiry reminder. It spans **time checks**, **condition checks**, and **risk-change checks**.

### 6.1. Reference Monitoring Schedule

| Timestamp or Signal | What to Check | Outcome / Action |
| --- | --- | --- |
| Immediately post-approval | Owner, scope, duration, approver authority, review schedule, compensating controls, baseline evidence | Activate only if record meets prerequisites |
| Daily (automated) | Expiring soon, expired, review overdue, missing owner or timestamps | Alert owner, GRC, and appropriate tiers |
| Weekly or risk-tiered | Compensating control health, security events, closure plan progress | Log results and assign actions |
| 14/7/3 days pre-expiry (illustrative) | Likelihood of finishing on time, fallback options, renewal package | Initiate early reassessment workflow |
| On material change | Asset, endpoint, partner link, access, data, environment, threat exposure changes | Confirm still within approved scope and risk tolerance |
| On incident or control failure | Risk elevation, exploitability, impacted data | Enter urgent triage; consider revocation or added mitigations |
| At exact `expires_at` | Closed or validly re-approved per workflow? | If not, flag `EXPIRED` and report uncovered risk |
| At closure | Original requirement met or valid alternate governance decision exists? | Collect verification evidence; preserve closure rationale and history |

Reminder windows, review cadences, and escalation speeds must **scale with risk** and operational capacity; the table is illustrative. Internet-facing or sensitive-data exceptions may need continuous monitoring or earlier reviews.

### 6.2. Evidence-Based Tracking of Compensating Controls

Example exception on an API integration lacking mTLS:

| Approved Condition | Technical Signal / Evidence Source | Response on Deviation |
| --- | --- | --- |
| Allow partner IP only | Allowlist config and live rule test results | Block out-of-scope access and re-evaluate risk |
| Monitor anomalous access | Centralized logs, detection alerts, ingested monitoring proof | Trigger security channel, restore detection |
| Restrict integration service privileges | Access review results, IAM config, and tests | Narrow privileges, assess impact |
| Finish mTLS before expiry | Change plan, deployment status, handshake test results | Escalate overdue risk, propose resolution decision |

Conditions must be measurable. "Heightened monitoring" fails as evidence without knowing **what is monitored, from which source, against what criteria, and the latest check result**.

An unexpired exception can still demand urgent action when compensating controls fail. Pure calendar tracking misses this risk completely.

### 6.3. Reassessing When Context Shifts

Records must list **review triggers**. Examples:

- An endpoint becomes Internet-facing when original approval covered internal-only use.
- Processed data shifts from test data to personal/sensitive data.
- Providers, protocols, or deployment regions change.
- A new vulnerability pushes residual risk above initial tolerance.
- Monitoring hardware/log sources drop, or exploitation attempts appear.
- Owner departs/transfers teams, leaving nobody tracking.

When a trigger fires, log the event, reassess scope and risk, apply suitable mitigations, and obtain new decisions as needed. An unexpired clock never justifies deferring a newly emerging risk.

## 7. Renewal, Expiration, Revocation, and Closure

### 7.1. Renewal Is a New Decision

Renewal requests should arrive **prior to expiry**, accompanied by: reasons for incomplete work, progress against plan, asset impact, updated residual risk assessment, compensating control results, new target date, and accountable owner.

Re-approval must verify **authority at renewal time**. Someone who approved once does not automatically hold authority to extend if risk has climbed.

Retain both `original_expires_at` and versioned decision chains. Editing `expires_at` in a ticket without preserving `old_expires_at`, approver, basis, and decision time erases exposure history.

### 7.2. When an Exception Expires

At or after `expires_at` without a valid new decision, monitoring marks the record **EXPIRED**. It no longer supports claiming the deviation is "accepted" for the current scope and timeframe.

Follow-up workflows may include: immediately confirming mitigations, prioritizing remediation, notifying risk owner and service management, enforcing operational limits if risk demands, or running authorized emergency reassessment. Never treat a pending renewal request as an approved decision.

### 7.3. Revocation or Suspension

An exception may be revoked upon breaching material conditions, unapproved scope expansion, or risk exceeding tolerance. Revocation authority and operational impacts must be defined in policy. Records store **who revoked, when, why, who was notified, and next actions**.

### 7.4. Genuine Exception Closure

Close when the deviation is resolved and verified, or another valid governance outcome applies under organizational rules. A closed record needs:

- Evidence the system meets the original requirement (configs, rollout, retests, audit results if applicable).
- Verifier, verification timestamp, and pass criteria.
- Linked findings/remediation and impacts on related records.
- Clear closure reason; retain historical renewals, alerts, and violations.

If the finding stays unfixed yet the exception closes due to ownership handoff, record a replacement decision so no governance gap forms.

## 8. Example Exception Tracked Over Time

Suppose **EXC-014** covers a production partner-integration app missing mTLS on `/partner/sync`.

| Attribute | Illustrative Value |
| --- | --- |
| Deviated requirement | Partner APIs must enforce mTLS |
| Approved scope | One production endpoint and registered partner IPs |
| Residual risk tier | High after accounting for compensating controls |
| Accountable owners | Integration Team (owner), Application Risk Owner (risk owner) |
| Compensating measures | IP allowlist, API privilege bounds, access monitoring, and rate limiting |
| `approved_at` | 2026-11-15, 10:00 (UTC+07) |
| `starts_at` | 2026-11-16, 08:00 (UTC+07) |
| `expires_at` | 2026-12-16, 08:00 (UTC+07) |
| `next_review_at` | 2026-11-30, 17:00 (UTC+07) |
| Exit plan | Deploy and verify mTLS before expiration |

Control progression:

1. **Nov 28, 12:00:** validity window open, conditions evidenced passing; EXC-014 is `ACTIVE`, next review Nov 30.
2. **Dec 01, 12:00:** no review record filed. System flags `REVIEW_OVERDUE` past Nov 30 while still showing approval window open. Security Assurance escalates for review.
3. **Dec 05, 14:00:** allowlist shows an added IP outside scope. Flag `SCOPE_CHANGED`, check whether conditions were breached, and require risk reassessment; suspend/revoke if policy requires.
4. **Dec 10, 12:00:** **5 days 20 hours** remain until `expires_at`. Assuming conditions are restored and approval holds, system adds `EXPIRING_SOON`, prompting owner to update exit plan.
5. **Dec 16, 08:00:** if unfixed and unrenewed, transitions immediately to `EXPIRED`. Risk owner must decide how to handle uncovered deviation.
6. **When mTLS deploys:** attach release evidence refs and live handshake tests; designated verifier confirms pass before closing per workflow.

This example highlights three separate clocks: **exception validity**, **condition review due**, and **remediation deadline**. They may align or differ, but must be tracked separately.

## 9. Automating Alert Detection

### 9.1. Point-in-Time Evaluation Rules

Select `as_of` as the reporting timestamp. Compute the following flags independently:

- `WITHIN_APPROVAL_WINDOW`: approved and `starts_at <= as_of < expires_at`, neither revoked nor closed; reflects **time window only**.
- `EXPIRED`: past `expires_at` while exception remains tracked, lacking a valid replacement decision.
- `EXPIRING_SOON`: current time falls within pre-expiry alert threshold and not yet expired.
- `REVIEW_OVERDUE`: `next_review_at < as_of` without a validly recorded new review.
- `CONTROL_FAILED`: compensating control check failed.
- `DATA_GAP`: missing baseline data like scope, owner, timestamps, approver, or evidence.
- `SCOPE_CHANGED`: live configuration/assets do not match approved list.

`WITHIN_APPROVAL_WINDOW` is **insufficient** to conclude the exception meets all conditions. `CONTROL_FAILED`, `SCOPE_CHANGED`, and `REVIEW_OVERDUE` require evaluation against approval terms and policy. Never suppress warnings just because a record says "approved."

### 9.2. PostgreSQL Query Example

Suppose table `security_exceptions` has columns below; this is an illustrative schema requiring adaptation to real systems. The query is designed to **return multiple flags simultaneously** rather than collapsing cases into one status:

```sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-11-28 12:00:00+07' AS as_of
)
SELECT
    e.exception_id,
    e.exception_owner,
    e.risk_rating,
    e.decision_state,
    e.starts_at,
    e.expires_at,
    e.next_review_at,
    (
        e.decision_state = 'APPROVED'
        AND e.revoked_at IS NULL
        AND e.closed_at IS NULL
        AND e.starts_at <= p.as_of
        AND e.expires_at > p.as_of
    ) IS TRUE AS within_approval_window,
    (
        e.decision_state = 'APPROVED'
        AND e.revoked_at IS NULL
        AND e.closed_at IS NULL
        AND e.expires_at <= p.as_of
    ) IS TRUE AS expired,
    (
        e.decision_state = 'APPROVED'
        AND e.expires_at > p.as_of
        AND e.expires_at <= p.as_of + INTERVAL '7 days'
        AND e.revoked_at IS NULL
        AND e.closed_at IS NULL
    ) IS TRUE AS expiring_soon,
    (
        e.decision_state = 'APPROVED'
        AND e.next_review_at < p.as_of
        AND e.revoked_at IS NULL
        AND e.closed_at IS NULL
    ) IS TRUE AS review_overdue,
    (
        e.decision_state = 'APPROVED'
        AND e.control_health = 'FAIL'
        AND e.revoked_at IS NULL
        AND e.closed_at IS NULL
    ) IS TRUE AS control_failed,
    (
        e.exception_owner IS NULL
        OR e.expires_at IS NULL
        OR e.starts_at IS NULL
        OR e.approver_id IS NULL
        OR e.scope_ref IS NULL
    ) AS data_gap
FROM security_exceptions AS e
CROSS JOIN params AS p
ORDER BY e.risk_rating, e.expires_at;
```

Because `NULL` has special three-valued semantics in SQL, `IS TRUE` prevents boolean flags from returning unknown. To flag unscheduled reviews, add a separate `next_review_at IS NULL` check in a data-quality queue.

**Important limitation:** the query reads current snapshot data. To reconstruct exact state at a historical `as_of`, query **decision versions, scopes, controls, and events** effective at that timestamp. Never inspect current data and conclude a historical exception was valid or invalid in the past.

### 9.3. Structuring Notifications and Escalations

Useful alerts include `exception_id`, risk rating, assets/scope, owner, failed condition, remaining time or overdue span, underlying evidence, required action, and response deadline.

Reference escalation policy example:

| Situation | Primary Recipients | Action |
| --- | --- | --- |
| Exception expiring soon | Exception owner, remediation owner | Update closure progress or submit re-approval request |
| Review due without results | Exception owner, Security Assurance | Collect evidence, execute review, record decision |
| Expired without valid new decision | Risk owner, service manager, Security Assurance | Assess uncovered risk, decide mitigation/remediation |
| Critical condition failed or scope expanded | Risk owner, control owner, relevant security/incident teams | Contain exposure and consider suspension/revocation |
| Repeated renewals, long duration | Risk committee or policy governance tier | Examine root causes, resources, risk tolerance |

Deduplicate identical alerts, yet **never suppress new alerts** when risk rises, controls fail, or an exception is revoked.

## 10. Dashboards and Assurance Metrics

An exception program dashboard must serve three decisions: **who must act today**, **how residual risk is governed**, and **whether evidence proves the process works**.

| Metric | Suggested Definition / Reading | Interpretation Notes |
| --- | --- | --- |
| Active exceptions | Approved exceptions within validity window meeting policy prerequisites | Clarify handling of control failure / review overdue |
| Expiring soon | Exceptions expiring within N days | N varies by risk level and policy |
| Expired open exceptions | Expired records neither closed nor replaced by valid decisions | Prioritize by risk and exposure |
| Review overdue rate | Exceptions due for review yet unreviewed / total due in cohort | Separate missing docs from genuinely unreviewed |
| Compensating-control failure | Exceptions failing at least one mandatory condition | May overlap expired/expiring; don't sum flags as record counts |
| Repeated extensions | Exceptions renewed past a threshold, or total renewals per exception | Surfaces unresolved systemic issues |
| Exception aging | Record age since approval, and cumulative valid time across versions | Never "reset age" on renewal |
| Closure evidence completeness | Closed records with complete verification, decisions, and evidence | Measures auditability; prevents paper closures |
| Residual risk exposure | Exception distribution by risk rating, critical assets, environment, duration | Never arbitrarily sum severity scores without quantitative basis |

For example, suppose 20 active exceptions exist at one time: 4 expiring soon, 3 overdue for review, and 2 with failed compensating controls. These sets can overlap; thus **4 + 3 + 2 = 9** counts *warning flags*, not 9 distinct records. Reporting must count distinct `exception_id`s for affected records.

To avoid artificial metrics, also track **newly opened exceptions**, **verified closures**, **re-approvals**, **open risk trends**, and **actual lifespan**. Reports must specify `as_of`, timezone, governing policy, and denominator math.

## 11. Evidence, Audit Trails, and Data Quality

An auditor or independent reviewer must be able to answer:

- Which security requirement was deviated from and on which assets?
- Who requested and who held authority to approve?
- How were pre- and post-compensating risks assessed?
- Which conditions were approved and verified throughout validity?
- Which incidents, scope changes, or condition breaches occurred? Who received alerts and what did they decide?
- On what basis, version, and time limits was the exception renewed?
- At closure, what evidence proves the original requirement was met or another suitable decision took over?

Track structured events such as `EXCEPTION_REQUESTED`, `RISK_ASSESSED`, `APPROVED`, `ACTIVATED`, `CONDITION_CHECKED`, `REVIEW_COMPLETED`, `SCOPE_CHANGED`, `CONTROL_FAILED`, `EXPIRE_WARNING_SENT`, `EXPIRED`, `RENEWAL_APPROVED`, `REVOKED`, and `CLOSED_VERIFIED`. Each event should log timestamp, actor, change type, before/after values, reason, and `evidence_ref`.

Sample event record (hypothetical values):

```json
{
  "event_id": "EVT-EXC-014-009",
  "exception_id": "EXC-014",
  "event_type": "REVIEW_COMPLETED",
  "occurred_at": "2026-11-30T16:30:00+07:00",
  "actor_role": "Security Assurance Reviewer",
  "decision_version": 1,
  "control_health": "PASS",
  "residual_risk": "HIGH",
  "next_review_at": "2026-12-09T17:00:00+07:00",
  "evidence_ref": "GRC-EVIDENCE-014-REVIEW-02"
}
```

Audit trails must restrict edits/deletes with versioning and access controls. Storing only a URL that might lose access is insufficient; manage integrity, retention periods, document versions, and read access per retention policy.

### Data Quality Checks

Errors requiring dedicated remediation queues:

1. Record APPROVED yet missing start/end timestamps, owner, approver, or scope.
2. Risk owner no longer accountable for the asset with no replacement assigned.
3. Compensating control described without verifier, signal source, or current evidence.
4. Exception expired yet system displays "compliant via exception."
5. Renewal edited ticket dates without a new decision event.
6. Exception attached to an asset never included in approved scope.
7. Record CLOSED while linked findings remain open without explanatory documentation.

## 12. Common Mistakes

**Managing only the expiration date.** An exception can still become dangerous earlier if risk context or compensating control effectiveness shifts. Monitor both conditions and reassessment triggers.

**Using historical approval as proof of current validity.** An APPROVED decision does not guarantee scope alignment, timing, or active conditions. Compute monitoring status at reporting time.

**Silently renewing without risk reassessment.** Shrinks expired counts on dashboards while prolonging exposure. Preserve history, approvers, compensating control states, and updated closure plans.

**Turning exceptions into a way to dodge remediation.** An exception may hold for a bounded term, yet deviation-reduction targets must still be tracked. Repeated renewals warrant higher-tier review per policy.

**Failing to distinguish missing evidence from control failure.** `UNKNOWN` due to missing logs and `FAIL` due to broken rules demand different actions. Both need handling; never default either to `PASS`.

**Reporting by simply summing alert flags.** One record can carry multiple flags; dashboards must separate unique record counts from alert flag counts.

## 13. Case Study Exercise

An internal app holds an approved MFA exception from **2026-11-01 08:00** to **2026-12-01 08:00**. Approved scope covers only a service account group because the legacy tool lacks MFA; mandatory conditions require no direct Internet access, restricted privileges, and complete logging. The latest review was due by **2026-11-25 17:00**.

At **2026-11-28 12:00**, three issues emerge:

- Record remains `APPROVED`, yet no Nov 25 review minutes exist.
- A service account inside exception scope was just granted admin privileges.
- Operations asks to extend one month because the upgrade is incomplete, without a fresh risk assessment.

**Task:** determine monitoring flags, who must be alerted, evidence to gather, and conditions to consider renewal.

**Suggested Solution:**

1. By calendar dates, the exception **has not expired**; **2 days 20 hours** remain until `expires_at`. Flag `EXPIRING_SOON` if configured at a 7-day threshold, alongside `REVIEW_OVERDUE`.
2. Privilege escalation creates a condition/risk-change event. Flag scope and control checks (e.g., `CONTROL_FAILED` if the "restricted privileges" condition is verified breached); never treat the old approval as auto-permitting it.
3. Notify exception owner, control owner, risk owner, and Security Assurance; if high risk, act immediately per organizational workflow. Collect IAM change logs, current permission lists, access-isolation evidence, review results, and remediation plan.
4. Any extension request requires an **updated residual risk assessment**, evidence compensating controls remain active, justified duration, closure plan, and a new decision from an authorized approver. A pending request does not extend validity.
5. If by Dec 01 08:00 no valid new decision exists and the deviation remains unresolved, record `EXPIRED` and manage the uncovered risk per policy.

---

**Takeaway:** A properly governed exception is a decision that is **scoped, authorized, conditional, time-bound, and verifiable**. Exception tracking provides evidence that residual risk remains monitored, approval conditions still hold, and deviations ultimately reach clear resolution decisions within the Security Assurance program.

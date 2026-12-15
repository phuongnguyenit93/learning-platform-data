# Overdue Tracking in Security Remediation

## 1. What Is Overdue Tracking and Why Is It Essential?

In a **Security Assurance** program, findings can originate from risk assessments, security testing, configuration reviews, vulnerability scans, penetration tests, or audits. Opening a remediation ticket is only the first step: the organization must know **which findings have exceeded committed deadlines, where risks persist, who is accountable, and what the next decision is**.

**Overdue tracking** is the process of identifying, recording, alerting on, and escalating remediation actions not completed on time. Results must be evidence-backed, reproducible at a reporting point in time, and useful for both operations and audits.

For example: a public-facing application has a vulnerability permitting unauthorized data access. The responsible team commits to finishing before 17:00 on 24/11. By 12:00 on 28/11, the patch remains unverified. This finding is overdue and the risk remains live. The system must identify that status, bind the accountable owner, notify authorized tiers, and track interim risk-reduction measures.

Within **Remediation**, overdue tracking links *finding → treatment commitment → verification result → assurance evidence*. Counting closed tickets alone fails to show whether risk controls occur on schedule.

### Distinguishing Concepts

| Concept | Meaning | Reporting Consequence |
| --- | --- | --- |
| `Due date` / remediation deadline | Final timestamp for completion per commitment or policy | Baseline compared against current time |
| `SLA` / risk-tiered timeframe | Rule defining allowed remediation window, e.g., by severity | Used to calculate or verify due dates |
| `Due soon` | Not yet past deadline, but inside the warning window | Prompts action before a breach occurs |
| `Overdue` | Past due date without an accepted completion outcome | Must track backlog and escalate |
| `Historical SLA breach` | Completed, yet verified completion timestamp exceeded committed deadline | Must still appear in historical compliance reports |
| `Approved exception` | Decision to accept or handle risk differently within clear scope and duration | Report separately; does not mean patched |
| `Aging` | Duration a finding has existed or elapsed past deadline | Helps prioritize backlog by risk and delay |

## 2. Minimum Data for Each Finding

Every finding must be managed as an object with stable identity, history, and links to affected assets.

| Data Group | Suggested Fields | Purpose |
| --- | --- | --- |
| Identity | `finding_id`, detection source, ticket link | Avoid double counting when syncing multiple tools |
| Risk context | Asset/service, severity, exposure, business impact | Determine treatment ordering |
| Accountability | `remediation_owner`, `risk_owner`, ops team, approver | Ensure clear ownership of action and risk decisions |
| Timestamps | `discovered_at`, `created_at`, `original_due_at`, `effective_due_at`, `verified_at` | Compute deadlines, track edits, and report accurately |
| Progress | Status, next action, ETA, delay cause, dependencies | Spot bottlenecks and prepare escalations |
| Evidence | Rescan results, pull requests, deployment records, test outcomes, verifier | Prove risk was addressed |
| Exceptions | Exception type, approver, rationale, compensating control, expiry | Control risk when immediate fix is impossible |
| Auditability | Owner/due-date/status change events, actor, timestamp, rationale | Let audits reconstruct decisions |

Standardize timezones when storing and comparing timestamps (such as storing UTC and displaying local user timezones). Never store only a date without defining end-of-day semantics: "due 28/11" can be interpreted differently across systems.

`original_due_at` is the baseline timestamp that must stay **immutable**. `effective_due_at` is the active operational deadline after a valid change is approved. Reports should display both so pushing ticket dates cannot hide lateness.

## 3. Rules for Identifying and Classifying Overdue Items

### 3.1. Setting Risk-Based Deadlines

Deadlines may derive from internal policy or commitments in a remediation plan. The table below is **illustrative only**, not a mandatory SLA for every organization:

| Finding Level | Illustrative SLA from Confirmation | Monitoring Approach |
| --- | --- | --- |
| Critical | 7 calendar days | Alert upon discovery, track daily, and escalate rapidly |
| High | 30 calendar days | Regular tracking, pre-deadline warnings |
| Medium | 60 calendar days | Periodic tracking and backlog control |
| Low | 90 calendar days | Periodic review, fold into suitable maintenance plans |

Real policies must specify SLA start trigger (detection vs. confirmation), calendar vs. business days, end-of-day cutoff, holidays, applicability scope, exceptions, and handling for unpatchable assets. Technical severity is only one input; critical assets, real exploitability, internet exposure, and business impact may demand shorter deadlines.

### 3.2. Status Classification Rules at Report Time

Let `as_of` be the reporting cutoff timestamp and `due_at` the effective deadline:

- **Not overdue:** finding is open and `as_of <= due_at`.
- **Currently overdue:** finding lacks verified completion, `as_of > due_at`, and falls outside valid approved exceptions per published policy.
- **Completed late:** finding achieved verified completion, yet `verified_at > due_at` for the applicable SLA term.
- **Active exception:** approved upfront or per workflow, with scope, accountable owner, and expiration date. Track in a dedicated exception queue.
- **Missing deadline:** insufficient data to determine overdue status; route to a data-quality error queue, never default to SLA compliant.

Rules should define what completion means. For findings requiring technical verification, developer code pushes or marking "fixed" are usually **insufficient**. The SLA completion milestone may be when retesting passes and is accepted; apply consistently by finding class.

Lateness can be measured precisely in hours and displayed as converted days:

```text
overdue_hours = max(0, (as_of - due_at) / 1 hour)
overdue_days  = ceil(overdue_hours / 24)
```

This formula uses **24-hour calendar days**; if policy uses business days, apply a dedicated business-calendar function. For late closures, replace `as_of` with `verified_at` to calculate historical breach hours. Publish rounding rules explicitly, since one minute overdue becomes one day under `ceil`.

### 3.3. Never Equate Ticket Status with Assurance Outcomes

Example of a common lifecycle:

```mermaid
flowchart TD
    A["Finding confirmed"] --> B["Assign owner, assess risk, and set deadline"]
    B --> C["Remediate and update progress"]
    C --> D["Verify effectiveness"]
    D -->|"Passed"| E["Close finding with evidence"]
    D -->|"Failed"| C
    B --> F{"Open and past due?"}
    F -->|"Yes"| G["Record overdue and escalate"]
    F -->|"No"| H["Pre-deadline reminder and track"]
    G --> C
    B --> I{"Approved exception exists?"}
    I -->|"Yes"| J["Monitor compensating controls and expiry"]
    J -->|"Expired, unresolved"| G
```

Statuses need crisp meanings:

- `OPEN`: finding confirmed, remediation not yet started.
- `IN_PROGRESS`: actively executing the remediation plan.
- `PENDING_VERIFICATION`: deployed, awaiting independent check or workflow verification.
- `CLOSED_VERIFIED`: verification passed and evidence attached to record.
- `EXCEPTION_APPROVED`: exception/risk approved by authority and tracked separately; does not indicate the vulnerability is gone.
- `INVALIDATED`: finding validly refuted (e.g., false positive) with evidence and proper approval.

A `PENDING_VERIFICATION` ticket can still go overdue. If a finding reopens because the fix was ineffective, log the reopen event and SLA calculation rule for the new cycle—never erase prior closure or breach history.

## 4. Alerts, Escalation, and Action on Overdue Items

Tracking has value only when driving concrete action. Operational cadence can follow these stages:

1. **Before due:** notify remediation owner with days left, risk tier, next action, and blockers; require a justified ETA update.
2. **Newly overdue:** log `SLA_BREACHED` event, save snapshot, and notify finding owner, direct manager, and security assurance lead.
3. **Prolonged overdue:** escalate by risk level and duration; demand a recovery plan with owner, milestones, interim mitigations, and dependency decisions.
4. **Immediate high risk:** if exploitability or severe impact threatens, consider exposure-reduction actions (blocking access, disabling features, increasing monitoring, isolating services) under appropriate incident/change flows.
5. **Post-completion:** independent check, close with evidence, and preserve the SLA breach event in historical reports.

Example internal escalation matrix (adjust to policy and criticality):

| Milestone | Recipient / Focal Point | Required Action |
| --- | --- | --- |
| 7 days before due | Remediation owner | Confirm progress, risks, and ability to hit deadline |
| Day 1 overdue | Owner + team lead | Delay rationale, new ETA, impact, recovery plan |
| 3+ days overdue | Service manager + Security Assurance | Confirm priority, clear blockers, decide interim measures |
| 7+ days overdue | Risk owner + designated governance tier | Review residual risk, resourcing, decision, and fix date |

For Critical findings, escalation thresholds should fire far faster. Never let a rigid matrix leave high-risk findings waiting 7 days for attention.

Every alert should include `finding_id`, asset, severity, owner, due date, overdue hours/days, required action, response deadline, and evidence link. Deduplicate noisy repeats without suppressing high-priority alerts when risk rises or exceptions expire.

## 5. Controlled Extensions and Risk Acceptance

Directly editing due dates inside tickets makes metrics look prettier even as exposure grows. Extensions require **request, rationale, impact evaluation, authorized approver, new deadline, and change log**.

Example change event stored in the system (illustrative data):

```json
{
  "finding_id": "R-205",
  "event_type": "DUE_DATE_CHANGE_APPROVED",
  "old_due_at": "2026-11-26T17:00:00+07:00",
  "new_due_at": "2026-11-30T17:00:00+07:00",
  "approved_at": "2026-11-24T09:30:00+07:00",
  "approved_by_role": "Risk Owner",
  "reason": "Depends on core system maintenance window",
  "compensating_control": "Restrict internet access and heighten alerting",
  "evidence_ref": "CHANGE-205"
}
```

Reports can simultaneously show: **original deadline**, **current approved deadline**, **extension count**, **extended exposure duration**, and **on-time/late status against original deadline**. Extending never silently erases prior breaches.

If accepting risk or approving an exception:

- Clearly record scope, assets, impact, authorized approver, approval date, expiry date, rationale, and compensating controls.
- Active exceptions may exit the **operational overdue queue** per policy, yet must remain in **open risk/exception reports**. Never count as successfully remediated.
- Upon expiration, alert and re-evaluate immediately. If still unfixed and past deadline, return it to the overdue queue per published rules.
- Never auto-"pause the SLA clock" simply because a ticket moves to `BLOCKED` or awaits a vendor. Clock pauses, if allowed, must be policy-defined and evidence-backed.

## 6. Classification Example at a Point in Time

Cutoff timestamp **12:00 on 28/11/2026 (UTC+07:00)**; all timestamps share the same timezone. Assume policy uses calendar days and recognizes completion only after verification.

| Finding | Due Date | Status at Cutoff | Conclusion |
| --- | --- | --- | --- |
| `R-101`, Critical, public application | 24/11, 17:00 | In progress, no verification evidence | **Overdue 3 days 19 hours**; displays 4 days if rounded up |
| `R-102`, High, IAM configuration | 28/11, 17:00 | In progress, 5 hours remaining | **Not overdue**; trigger due-soon alert |
| `R-103`, Medium, missing access control | 20/11, 17:00 | Approved exception, expires 05/12, 17:00 | **Open risk in exception list**; per example policy, excluded from operational overdue queue |
| `R-104`, High, storage configuration | 22/11, 17:00 | Remediation verified at 23/11, 08:00 | **Closed, yet breached deadline by 15 hours**; preserve historical SLA breach |

Here there is **1 currently overdue finding / 2 open findings under standard SLA = 50%**. `R-103` reports separately as an active exception; `R-104` belongs to historical late-closure stats. The 50% figure must accompany its denominator definition; mixing exceptions, closed tickets, and active tickets into one denominator misleads readers on control posture.

## 7. Automating Queries and Detecting Discrepancies

A system can compute overdue lists from immutable snapshots or database queries. **PostgreSQL** example assuming table `remediation_findings` holds the described fields (table and status names are samples):

```sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-11-28 12:00:00+07' AS as_of
)
SELECT
    f.finding_id,
    f.severity,
    f.remediation_owner,
    f.original_due_at,
    f.due_at AS effective_due_at,
    CEIL(
        EXTRACT(EPOCH FROM (p.as_of - f.due_at)) / 86400.0
    )::integer AS overdue_days
FROM remediation_findings AS f
CROSS JOIN params AS p
WHERE f.due_at IS NOT NULL
  AND f.due_at < p.as_of
  AND f.status NOT IN ('CLOSED_VERIFIED', 'INVALIDATED')
  AND NOT (
      COALESCE(f.exception_status, '') = 'APPROVED'
      AND f.exception_expires_at IS NOT NULL
      AND f.exception_expires_at > p.as_of
  )
ORDER BY f.due_at ASC, f.severity ASC;
```

**Query limitations:** This illustrates current overdue listing logic. Real deployments must handle `NULL` states, due-date edit permissions, valid approved exceptions, severity tiers, and reopen states. Querying a past `as_of` must read **corresponding event histories/snapshots**, not merely query current state backward.

Run additional data-quality checks to catch:

- Open findings missing `due_at` or `remediation_owner`.
- Populated `verified_at` lacking verification evidence or verifier.
- Changed `effective_due_at` lacking an approval event.
- Exceptions still treated as valid after expiring or lacking expiration dates.
- Two systems recording the same finding with conflicting statuses or assets.
- Critical findings lingering without progress updates or interim mitigations.

Automation should cross-check tickets against technical sources (scanners, test reports, live configs) and asset sources (CMDB/asset inventory). A patch merged in code yet undeployed to production must never auto-mark production risk as resolved.

## 8. Dashboards and Tracking Metrics

Useful metrics for Security Assurance include:

| Metric | How to Compute / Read | Notes |
| --- | --- | --- |
| `Overdue count` | Open overdue findings at `as_of` | Group by severity, asset, and unit |
| `Overdue rate` | Overdue findings / open findings under applicable SLA | Disclose handling of exceptions and missing data |
| `Overdue aging` | Median, P95, or buckets 1–7, 8–30, >30 days overdue | Exposes long-lingering backlogs |
| `High/Critical overdue` | Count and overdue duration of high-risk findings | Prioritize by real exposure and impact |
| `SLA breach on closure` | Findings verified post-due-date / findings closed in period | Avoids "erasing history" as backlog shrinks |
| `Extension/exception exposure` | Extension counts, active exceptions, and expiring soon | Tracks deferred risk |
| `Reopen rate` | Share of closed findings reopened in period | Catches poor remediation quality |
| `Evidence completeness` | Share of closed findings meeting verification evidence rules | Measures ability to prove control effectiveness |

With heavy skew, medians can hide a cluster of very old unresolved items; inspect P95 or age buckets too. Aggregate numbers also hide risk on a few critical assets: filter by public-facing services, sensitive data, production, and criticality.

Effective dashboards serve three views: **operations** (who acts today), **risk management** (residual exposure and exception decisions), and **audit** (evidence, timestamps, approvers, historical breaches). Metrics should show cutoff timestamps and rule versions.

## 9. Periodic Control Workflow and Evidence

A reference operational cadence:

1. **Daily:** sync finding sources, normalize owners/due dates, compute due-soon and overdue cohorts, notify right owners, capture snapshot.
2. **During triage:** inspect high-risk findings, confirm delay reasons, dependencies, impacts, ETAs, and mitigations; assign owned actions.
3. **Weekly:** Security Assurance and service owners review backlogs, expiring exceptions, reopened tickets, and data discrepancies.
4. **Monthly or per governance cycle:** report trends, prolonged breaches, exposure durations, on-time rates, bottlenecks, and resourcing decisions.
5. **At completion:** collect technical evidence, retest, log verification timestamp, update status, preserve SLA history, and export traceable reports.

The evidence pack for an overdue finding should answer: **who found it, why this deadline, through when was it unresolved, who got alerted, what decisions were made, which interim measures worked, and how the final fix was verified**.

Event logs can track `FINDING_CONFIRMED`, `OWNER_ASSIGNED`, `DUE_DATE_APPROVED`, `SLA_BREACHED`, `ESCALATED`, `EXCEPTION_APPROVED`, `EXCEPTION_EXPIRED`, `VERIFICATION_PASSED`, and `CLOSED`. Each event stores timestamp, actor, and evidence ref. Control edit/delete permissions on logs to preserve audit trust.

## 10. Common Mistakes and How to Prevent Them

**Editing due dates to clear red dashboards.** Directly altering dates artificially drops overdue counts. Fix: preserve original deadlines, permit edits only with approval, report original and approved deadlines side by side.

**Closing tickets on code merge.** The fix may not run in the target environment or cover all attack paths. Fix: set verification criteria, record deployment proof, and re-scan/retest appropriately.

**Indefinite exceptions.** Accepting risk long-term without expiry kills motivation to fix. Fix: every exception needs scope, owner, approver, controls, and reassessment dates.

**Sending noisy alerts without action.** Owners tune out duplicate notifications. Fix: prioritize alerts with explicit required actions, response deadlines, and escalation paths.

**Looking only at overdue counts.** Ten Low findings in test may pose less danger than one Critical finding on a public system. Fix: stratify by risk tier, asset, and exposure duration.

**Timezone or rounding bugs.** Findings trigger late early or late due to miscalculation. Fix: store timezone-aware timestamps, define calendar vs. business days, and test boundary timestamps.

## 11. Applied Exercise

Suppose a High finding has `due_at` of **17:00 on 30/11/2026**, stays in `PENDING_VERIFICATION` at **09:00 on 01/12/2026**, and lacks an approved exception. The implementer says the patch deployed to production on 29/11, yet no rescan result exists.

To handle properly, the accountable owner should:

1. Mark the finding **16 hours overdue** under the rule setting completion at verification time; rounded-up days equals **1 day**.
2. Request verification and link deployment evidence, re-check remaining risk, confirm ETA and accountable owner.
3. Alert/escalate per current policy and record the `SLA_BREACHED` event.
4. If verification passes at 10:00 on 01/12, close the finding with that `verified_at` while preserving the **17-hour deadline breach** in history.

The key question is not merely "is the ticket red?", but **at reporting time, which risks remain open, which decisions were approved, and what evidence proves the organization's controls work**.

---

**Remember:** Credible overdue tracking requires clear deadlines, verifiable statuses, time-bound exceptions, and un-overwritten history. Only by linking that data with owners, escalation paths, and test evidence can an organization prove its remediation process reduces risk under control.

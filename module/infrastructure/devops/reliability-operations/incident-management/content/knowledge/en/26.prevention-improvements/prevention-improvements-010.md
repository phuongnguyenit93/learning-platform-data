# Tracking Overdue, Cancelled, or Obsolete Actions

> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chapter:** Prevention and Improvements

After an incident, a team typically creates multiple improvement actions: adding alerts, fixing runbooks, adding pre-rollout checks, improving access permissions, rehearsing procedures, or changing architecture. Recording actions in a report is only the first step. Without tracking, they can become overdue, blocked, forgotten, cancelled without rationale, or left open even after system changes render them obsolete.

An overdue action does not automatically mean the owner lacks accountability; the scope may be unclear, a dependency unresolved, capacity shifted, or initial assumptions no longer valid. Conversely, repeatedly moving deadlines or closing actions by deleting them from a list hides unaddressed risk. A transparent tracking mechanism is needed to know **what is open, what is delayed, why it is delayed, what needs escalation, what should be cancelled or replaced, and who accepts any remaining risk**.

This lesson belongs to service incident management capabilities: from detection, impact classification, and Incident Command through investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvement, and response exercises. Tracking actions is how post-incident lessons become verifiable real-world changes.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish workflow status from overdue flags, risk levels, and action disposition decisions.
2. Maintain a single source of truth for actions originating from incidents, postmortems, audits, or exercises.
3. Detect overdue, blocked, unowned, or no-longer-relevant actions.
4. Assess the impact of delays and prioritize work based on residual risk.
5. Execute controlled processes for changing owners, adjusting deadlines, cancelling, marking obsolete, or superseding actions.
6. Record rationale, decision makers, evidence, and risk mitigations when an action closes incomplete.
7. Verify effectiveness after deployment rather than merely checking task status.
8. Track action backlog trends and report improvement accountability to stakeholders.

## 2. Why Track Post-Incident Actions?

A post-incident report may identify that alerts lacked segmentation, a runbook omitted rollback guidance mid-migration, or a service had a shared dependency causing a large blast radius. If the corresponding actions are not carried out, the contributing conditions persist and similar incidents can recur.

Common problems include:

- Actions recorded only in reports, never entered into the shared work-tracking system.
- No single accountable owner; multiple people are tagged, yet no one tracks progress.
- Wishful deadlines set without considering dependencies, capacity, or approval processes.
- Blocked actions whose status is never updated and never escalated.
- Deadlines slipping repeatedly without reassessing risk.
- Actions cancelled to shrink the backlog without checking whether the original risk remains.
- Old actions left open after system changes, creating noise and distraction.
- Actions marked complete as soon as code merges, without deployment or effectiveness verification.
- No evidence showing the change reduced recurrence likelihood or impact.

Good tracking makes the gap between what was learned and what actually changed visible. It also helps prioritize resources, surface lingering risk, and avoid false assurance from a published postmortem report.

## 3. Distinguishing Action Status from Overdue State

A key point is that **overdue is not necessarily a separate workflow state**. An action can be `In progress` while already past its deadline; it can also be `Blocked` and overdue. Therefore, workflow status and management flags should be tracked separately.

| Concept | Meaning | Example |
|---|---|---|
| **Open / Accepted** | Action accepted, not yet started | Owner accepted the work, waiting for deployment window |
| **In progress** | Actively being worked on | Adding region-segmented alerts |
| **Blocked** | Cannot proceed due to a specific dependency or obstacle | Waiting for access grant or platform API change |
| **Ready for verification** | Implemented, awaiting completion-criteria check | Rule deployed, needs alert drill |
| **Completed / Verified** | Criteria met with verification evidence | Test alert reaches on-call and is acknowledged |
| **Overdue** | Deadline passed without reaching a valid closed state | Action still `In progress` past due date |
| **At risk** | In danger of missing the deadline or target | Dependency unconfirmed, low schedule buffer |
| **Cancelled** | Decision made to stop the action before completion | Action duplicates an already approved program |
| **Obsolete** | Context changed so the action no longer addresses current risk | Service retired, old control no longer applies |
| **Superseded** | Replaced by another action with a new scope or approach | Replacing a manual checklist with an automated guardrail |

### Overdue Is a Data-Derived Flag

A simple rule:

- Open action whose current date is past its due date: flag as `overdue`.
- Due date not yet reached, but dependencies or progress indicate delay risk: flag as `at risk`.
- Completed, cancelled, obsolete, or superseded actions: not counted as open overdue; keep history and rationale.
- Action missing a due date: do not treat as on-time; add a committed date or explain why one cannot yet be set.

Even if an organization uses a dedicated overdue view, preserve the underlying workflow status so everyone knows what stage the work is in. Do not let an `overdue` label obscure whether the action is `blocked` or `awaiting verification`.

## 4. Action Management Principles

### 4.1. One Action Has One Responsible Owner

Multiple contributors may assist, but one clear owner must be responsible for updating status, coordinating dependencies, and raising requests for help. The owner need not execute every task personally. If the owner leaves the team or changes roles, ownership must be formally handed over with confirmation.

### 4.2. Track Risk, Not Just Deadlines

An overdue action to fix a typo in a runbook may carry low impact; an overdue action to add transaction integrity checks may leave severe risk exposed. Priority must reflect the consequences of the action remaining incomplete, recurrence likelihood, blast radius, and temporary controls.

### 4.3. Do Not Change Deadlines to Beautify Reports

Changing a deadline can be reasonable when scope or dependencies shift, but record the old deadline, new deadline, rationale, approver, and risk impact. Do not overwrite the date and erase delay history.

### 4.4. Do Not Delete Cancelled or Obsolete Actions

Retain records to trace lessons, decisions, and residual risk. Close actions with the proper disposition and link any replacement action. Active backlogs can filter out closed items, while audit history remains intact.

### 4.5. Close Based on Evidence

Finishing code, opening a pull request, or updating documentation does not guarantee the goal was met. Closure criteria must specify the outcome to prove—such as tests, drills, rollouts, metrics, or service-owner confirmation.

### 4.6. Risk Acceptance Requires Authority and a Review Date

If the organization decides not to pursue an action due to high cost or low benefit, record who accepted the risk, the rationale, compensating measures, and the next review date. Do not use `Cancelled` to disguise an unapproved risk-acceptance decision.

## 5. Data Sources and Action Register Structure

Maintain a unified action register or a system that aggregates from official sources. Each action needs a stable identifier linking to the incident, postmortem, engineering issue, change record, and evidence.

### Recommended Fields

| Field | Content |
|---|---|
| **Action ID** | Unique, non-reusable identifier |
| **Source** | Incident ID, postmortem, audit, exercise, or review |
| **Title / description** | Specific outcome to achieve |
| **Risk addressed** | Risk or contributing factor being mitigated |
| **Owner** | One responsible person/role |
| **Accountable owner** | Person accountable for prioritization or risk acceptance if needed |
| **Priority** | Priority level per internal criteria |
| **Workflow status** | Open, in progress, blocked, verification, completed, cancelled, obsolete, superseded |
| **Due date** | Committed date and timezone if needed |
| **Created date** | Creation date |
| **Last updated** | Most recent update |
| **Blocker / dependency** | Condition currently blocking progress |
| **Completion criteria** | Evidence required to close |
| **Verification evidence** | Links to tests, deployments, exercises, metrics, or reviews |
| **Disposition** | Rationale for cancellation, obsolescence, supersession, or risk acceptance |
| **Replacement link** | New superseding action, if any |
| **Review date** | Reassessment date if deferred or risk accepted |

### Example Action Register

| ID | Action | Owner | Status | Due Date | Risk / Next Step |
|---|---|---|---|---|---|
| PIR-101 | Add checkout timeout alert by region | Observability owner | In progress | 2026-12-10 | Verify routing with test alert |
| PIR-102 | Add rollback procedure during active migration | Checkout owner | Blocked | 2026-12-08 | Waiting on database owner review |
| PIR-103 | Rehearse IC shift handover | Incident manager | Overdue flag | 2026-11-28 | No new drill scheduled yet |
| PIR-104 | Add provider latency dashboard | Payment owner | Ready for verification | 2026-12-12 | Verify metrics and alerts |

Dates in this table are illustrative examples. Real systems must use deadlines agreed upon under the organization's calendar and policies.

## 6. Process for Detecting Overdue Actions

### Step 1 — Validate the Data

Pull open actions, due dates, statuses, owners, and last-updated timestamps. Check timezones, date formats, duplicate actions, and superseded records. Never flag an action overdue based on a missing or malformed date field without checking.

### Step 2 — Compute Time Status

For each action:

- Due date passed and still open: `overdue`.
- Due date not passed, but dependencies are unplanned or progress is off track: `at risk`.
- Missing due date or owner: control gap—handle as an exception.
- Closed: verify disposition and evidence; exclude from open backlog.
- Deadline changed: preserve both original deadline and adjustment history.

### Step 3 — Assess Action Age

Look beyond days overdue. Check total open age, blocked duration, number of owner/deadline changes, time since last update, and last review date. Even an action not yet due that sits open for too long can signal poor scoping or prioritization.

### Step 4 — Evaluate Residual Risk

Ask:

- Do the conditions that caused the prior incident still exist?
- Does the action have a temporary control in place?
- If the incident recurs, what are the potential scope and impact?
- Are SLOs, data, security, or customer obligations at risk?
- Does the action have a dependency needing escalation?
- Have system changes invalidated the original assumptions?

### Step 5 — Contact the Owner and Confirm a Plan

Ask the owner for a status update, delay reason, work completed, blockers, next milestone, and needed support. If the owner is no longer appropriate, transfer ownership. Never send an automated reminder alone and consider the action managed.

### Step 6 — Escalate by Risk Level

High-risk overdue actions must be raised to the accountable owner or governance forum per policy. Present clear options: add resources, reduce scope in a controlled way, deploy temporary controls, update the deadline with rationale, or obtain authorized risk acceptance.

~~~mermaid
flowchart TD
    A["Aggregate open actions"] --> B["Check owner, due date, status and last update"]
    B --> C{"Overdue or at risk?"}
    C -- "No" --> D["Track on regular cadence"]
    C -- "Yes" --> E["Assess blocker and residual risk"]
    E --> F{"High risk or temporary controls insufficient?"}
    F -- "Yes" --> G["Escalate to accountable owner"]
    F -- "No" --> H["Owner updates plan and new milestones"]
    G --> I["Decide: resources, mitigation, deadline or risk acceptance"]
    H --> J["Update register and review schedule"]
    I --> J
    J --> K["Track until verified or valid disposition"]
~~~

## 7. Classifying Reasons for Overdue Actions

Not all overdue actions should be handled the same way. Classifying root causes helps select the right fix.

| Reason | Signs | How to Handle |
|---|---|---|
| **Unclear scope** | Owner unsure of target outcome or closure criteria | Clarify outcome, split action, confirm reviewer |
| **Insufficient capacity** | Owner has higher-priority work or lacks time | Accountable owner reprioritizes or adds resources |
| **External dependency** | Waiting on another team, vendor, or platform change | Log dependency, contact, response date, and escalation |
| **Missing permissions** | Owner cannot modify production or policies | Route to someone with approval/execution authority |
| **Higher technical complexity** | Unexpected architecture or migration impact uncovered | Re-evaluate scope, risk, estimate, and phased approach |
| **Duplicate action** | Another action already addressed the same risk | Check completion evidence, then supersede/cancel |
| **Changed context** | Service retired, architecture changed, or risk controlled elsewhere | Evaluate obsolescence and record rationale |
| **Owner no longer suitable** | Person changed teams, left, or changed roles | Assign new owner and confirm handover |
| **Unmonitored** | No updates for a long period | Assign accountable owner and add to governance review |

### Blocked Is Not a Reason to Stop Tracking

Blocked actions still require an owner, specific blocker, supporting party, next update date, and interim risk-reduction measures. If a dependency stalls for too long, the accountable owner must decide whether to escalate, change approach, or accept the risk. Never let `Blocked` persist indefinitely without a review date.

## 8. Handling Cancelled, Obsolete, or Superseded Actions

These are distinct decisions. Choosing the right disposition prevents misinterpreting history.

### Cancelled — Decision to Stop the Action

Used when the organization decides not to finish an action before completion. Reasons may include duplication, disproportionate implementation cost/risk, a more effective alternative, or shifted priorities. An authorized person must confirm the decision per policy.

A cancelled action must record:

- Reason for stopping and decision date.
- Proposer, approver, and basis.
- Whether the original risk remains.
- Alternative control or risk-acceptance rationale.
- Related actions, if any.
- Next review date if the decision is temporary.

### Obsolete — No Longer Relevant in Current Context

Used when the conditions requiring the action have changed—for example, the service was retired, the dependency removed, or a new control rendered the old action pointless.

Context changes must be backed by evidence. Never mark an action obsolete just because it is hard or overdue. If the original risk persists, create a replacement action or obtain authorized risk acceptance.

### Superseded — Replaced by Another Action

Used when the approach or scope is replaced by a new action. The old record must link to the new action, explain why the new approach is better, and only close once the replacement action is created, owned, and accepted.

### Disposition Process

1. The owner proposes `Cancelled`, `Obsolete`, or `Superseded` with rationale.
2. Cross-check original risk, new evidence, architecture changes, and related actions.
3. The accountable owner or authorized person reviews the impact.
4. If needed, create the replacement action before closing the old one.
5. Record disposition, approver, date, residual risk, and links.
6. Update the dashboard/backlog while preserving audit history.
7. Set a review date if risk is accepted or conditions may change.

Never delete action records, flip them to `Completed` to hide overdue status, or use `Obsolete` as a shortcut to close stale tickets.

## 9. Controlled Adjustments to Deadlines and Ownership

### When Can a Deadline Change?

Deadlines can change if scope, dependencies, capacity, or risk change and the responsible authority approves. Before changing, record:

- Original due date and how long it has been overdue.
- Reason for the change.
- Work completed and work remaining.
- Impact of waiting longer.
- Temporary control measures.
- New deadline, owner, and approver.
- Next review date.

Never reset action age or erase overdue markers when changing a deadline. Dashboards should preserve both `original due date` and `current due date` to reflect actual history.

### When Must Ownership Change?

Change owners when the current person changes roles, lacks capability/authority, or the action belongs to another team. The new owner must confirm scope, deadline, dependencies, and closure criteria. The outgoing owner hands over evidence and state. Until a new owner accepts, an accountable owner must continue tracking and escalating.

### Splitting Oversized Actions

If an action spans multiple teams or quarters, split it into verifiable deliverables. Keep a parent action linked to sub-actions and never mark the parent complete while critical controls remain missing. Avoid splitting solely to inflate completed-action counts.

## 10. Review Cadence and Governance

Actions should be reviewed at a cadence matching their risk and rate of change:

- **Owner update:** owner updates on progress, blockers, scope changes, or risk shifts.
- **Team review:** service team reviews open actions, overdue items, and dependencies.
- **Incident / reliability review:** reviews high-risk, recurring, or cross-service actions.
- **Management review:** resolves priorities, resources, risk acceptances, and long-standing backlogs.
- **Post-implementation review:** verifies the action achieved the intended effectiveness.

Do not wait for a scheduled meeting when an action carries severe risk. Owners must escalate immediately per policy if temporary controls fail, blast radius grows, or deadline slips alter risk.

### Action Review Agenda

1. Newly created actions needing owners.
2. At-risk or overdue actions, ordered by residual risk.
3. Blocked actions and dependencies needing decisions.
4. Proposed deadline, owner, or scope changes.
5. Proposed `cancelled`, `obsolete`, or `superseded` dispositions.
6. Completed actions awaiting verification.
7. Verified actions and effectiveness lessons.
8. Risk acceptances and review dates.
9. Decisions, owners, and next milestones.

### Decision Rights

| Decision | Proposer | Accountable / Approver |
|---|---|---|
| Routine progress update | Action owner | Owner per team workflow |
| Deadline change | Owner | Accountable owner per policy |
| Owner change | Owner or manager | Manager / accountable owner |
| Scope/priority change | Owner | Service owner or governance forum |
| Cancelled / Obsolete | Owner | Authority permitted to accept risk |
| Superseded | Owner | Accountable owner; requires recorded replacement |
| Risk acceptance | Risk owner | Authority per risk policy |
| Completed / Verified | Owner proposes | Reviewer/validator per action criteria |

Specific role titles must match the organization's accountability structure. Implementers should not self-approve risk acceptance for risks they lack authority to own.

## 11. Verifying Completion and Action Effectiveness

Distinguish **implementation complete** from **effectiveness verified**:

- Implementation complete: the change was built, deployed, or documented.
- Effectiveness verified: evidence proves the change met its goal and reduced risk under relevant conditions.

For example, adding an alert does not improve detection if it fails to reach the right on-call engineer or lacks actionable context. Updating a runbook does not mean responders can use it; it must be rehearsed or reviewed under realistic conditions.

### Verification Criteria Should Be Defined Up Front

| Action Type | Usable Evidence |
|---|---|
| Add alert | Test alert, routing result, acknowledgement, and alert payload |
| Fix runbook | Peer review, scenario exercise, and execution outcome |
| Add deploy guardrail | Pipeline test, canary exercise, and rollout blocking behavior |
| Improve capacity | Load test, saturation metrics, and headroom under target load |
| Improve handover | Tabletop exercise, read-back, and role ownership confirmation |
| Architecture change | Design review, failure-mode tests, rollout evidence, and telemetry |
| Improve communication | Exercise verifying recipients, content, and cadence |

If an action is deployed without an opportunity yet to validate in production, keep it in `Ready for verification` or `Implementation complete` per team workflow. Note missing evidence and the verification date. Never claim risk is eliminated when only a paper change exists.

## 12. Action Backlog Metrics

Dashboards should reveal risks and bottlenecks, not turn metrics into vanity targets. Useful metrics include:

| Metric | Meaning | How to Read |
|---|---|---|
| Open actions | Total unclosed actions | Slice by severity, service, owner, and age |
| Overdue count / rate | Number or share of overdue actions | Combine with risk level, not totals alone |
| Aging distribution | How long actions have been open | Spot stale backlogs lacking updates |
| Blocked duration | Time spent in `blocked` state | Expose dependency or permission bottlenecks |
| Repeated due-date changes | Number of deadline adjustments | Can indicate weak estimates/scope or ownership |
| Unowned actions | Actions lacking an owner | Direct governance risk |
| Cancelled / obsolete rate | Share closed via disposition | Inspect rationale, approvals, and residual risk |
| Superseded actions | Actions replaced by others | Check replacement has an owner and is tracked |
| Verification completion | Share of actions with verification evidence | Prevent closure based on implementation alone |
| Recurrence after action | Similar incidents after action completion | Assess real effectiveness; do not assume futility |

### Avoiding Perverse Incentives

Measuring only on-time completion encourages overly long deadlines or premature closures. Measuring only completed counts favors trivial tasks over major risks. Evaluate risk levels, verification quality, cancelled items, blocked time, and recurrence together.

Never rank individuals solely by overdue action counts. Metrics should uncover systemic issues in capacity, dependencies, priorities, and governance.

## 13. Practical Scenarios: Overdue and Obsolete Actions

### Scenario A — Checkout Alert Action Overdue

A postmortem found that alerts missed region-specific failures. An action assigned to the Observability team to add regional alerts passed its deadline. The owner reports the current query creates excessive cardinality and requires a label strategy redesign.

**How to handle:**

1. Keep the action in `In progress` or `Blocked` matching reality and flag it `overdue`.
2. Record the technical blocker, impact, and options under evaluation.
3. Assess risk: regional blind spots remain, so segmented failures may still be detected slowly.
4. Accountable owner prioritizes support for designing a cardinality-safe metric.
5. If scope must change, create a revision or sub-action linked to the original action.
6. Close only after test alerts prove routing and context are actionable.

Never change the deadline to erase the overdue marker. Record how the delay affected risk.

### Scenario B — Action Becomes Obsolete

An action called for adding a health check to a legacy service. While queued, the legacy service was retired and traffic migrated to a new system. The owner proposes `obsolete`.

**How to handle:**

1. Verify the old service no longer receives traffic and has no operational dependencies.
2. Check whether the original risk still exists in the new service.
3. If the new service already has an equivalent control, link to its evidence and control action.
4. Accountable owner approves the `Obsolete` disposition.
5. Record rationale, date, approver, evidence, and related actions.
6. Retain the historical record for audit and traceability.

Never mark an action obsolete just because a new service launched; confirm the new control actually addresses the risk targeted by the old action.

### Scenario C — Action Cancelled as Duplicate

Two postmortems produced two actions to add the same pre-deploy check. A reliability program already deployed an equivalent control with test evidence.

**How to handle:**

1. Compare scope, service, failure mode, and criteria across both actions.
2. Verify the new control is deployed and has a long-term operational owner.
3. Pick one canonical record as the system of record.
4. Mark the other `Cancelled` or `Superseded` per convention, linking to the canonical record.
5. Record the approver and evidence proving the duplication was resolved.
6. Never delete the old action or count it as a separately implemented control.

### Scenario D — Action Loses Owner After Team Transfer

The previous owner transferred teams while an action involving production access remained open near its deadline.

**How to handle:**

1. Flag ownership as needing attention while keeping the work status intact.
2. Notify the accountable owner and service manager.
3. Select a new owner with appropriate permissions and expertise.
4. Hand over scope, evidence, deadline, blockers, and verification criteria.
5. New owner confirms ownership; record date and transferring party.
6. If no owner is yet available, escalate and assess interim controls.

## 14. Action Record and Disposition Templates

The YAML sample below illustrates an overdue action. Replace example values with real data:

~~~yaml
action_id: PIR-EXAMPLE-010
source_incident: INC-EXAMPLE-001
title: "Add checkout timeout alert by region"
risk_addressed: "Segmented failures may not be detected in time"
owner: "Observability owner"
accountable_owner: "Reliability lead"
priority: high
status: blocked
created_at: "2026-11-20"
original_due_date: "2026-11-28"
current_due_date: "2026-11-28"
overdue: true
last_updated: "2026-12-01"
blocker:
  description: "Current query creates excessive cardinality"
  dependency_owner: "Metrics platform owner"
  next_review: "Per action review schedule"
risk_while_open:
  description: "No regional alert yet"
  temporary_control: "Monitor existing dashboard and synthetics"
deadline_change_history: []
completion_criteria:
  - "Region-segmented alert is active"
  - "Test alert routes to on-call"
verification_evidence: []
disposition: null
replacement_action: null
~~~

### Disposition Template When Discontinuing an Action

~~~yaml
action_id: PIR-EXAMPLE-011
status: obsolete
disposition:
  type: obsolete
  reason: "Service retired and traffic migrated to new service"
  evidence:
    - "Decommission change record"
    - "Dependency inventory confirms zero traffic"
  residual_risk: "Equivalent control verified on replacement service"
  proposed_by: "Service owner"
  approved_by: "Accountable owner"
  decided_at: "2026-12-01"
replacement_action: null
review_required: false
~~~

For `Superseded` actions, `replacement_action` must point to the new ID. For `Cancelled` due to risk acceptance, record the authorized approver, rationale, compensating measures, and review date. Do not use illustrative templates as live operational data.

## 15. Common Mistakes

| Mistake | Consequence | Better Practice |
|---|---|---|
| Treating overdue as a closed/separate status | Unclear whether work is progressing or blocked | Separate workflow status from overdue flags |
| Changing deadlines without history | Hides delay duration and risk | Keep `original`/`current` due dates and rationale |
| Cancelling actions due to lack of capacity | Original risk persists off-backlog | Escalate capacity or get authorized risk acceptance |
| Marking obsolete because the action is hard | False closure with no evidence of changed context | Prove the risk is gone or a replacement control exists |
| Closing actions when code merges | Unknown whether change is effective | Require verification evidence |
| No single owner | Nobody tracks progress | Assign one owner plus an accountable owner |
| Blocked without next review | Action forgotten indefinitely | Record blocker, dependency owner, and review date |
| Deleting cancelled actions | Loss of decision history and audit trail | Keep records with disposition |
| Measuring only on-time rate | Encourages padded deadlines or premature closure | Combine risk, aging, verification, and recurrence |
| Not tracking replacement actions | Old action closes while risk stays unaddressed | Link replacement and track new owner/status |

## 16. Self-Check Questions

**Question 1.** An action is `In progress`, its deadline passed, yet the owner is actively working with a new plan. Should the status be changed to `Completed` to clear the overdue flag?

**Hint:** No. Keep workflow status reflecting actual work and track overdue separately. Record the delay reason, residual risk, approved new deadline, and change history.

**Question 2.** An action is obsolete because the service was retired. Can the record be deleted from the action register?

**Hint:** No. Verify the service is truly retired and the original risk is eliminated or covered by a replacement control, obtain approval for `Obsolete` disposition, and retain history.

**Question 3.** An owner wants to cancel an action due to lack of time. What must happen before approval?

**Hint:** Assess unaddressed risk, alternative controls, resource options, or scope adjustments. An authorized person must accept the risk and record rationale; lack of time alone does not prove the action is unnecessary.

**Question 4.** Two actions from two different incidents look nearly identical. Should one be closed immediately?

**Hint:** Compare failure modes, scopes, owners, and completion criteria. Verify the canonical action truly covers both risks; link records and use `Superseded`/`Cancelled` per approved conventions.

**Question 5.** An alert action has been deployed, yet routing has not been tested. Can it be marked verified?

**Hint:** Not yet. Implementation may be complete, but effectiveness is unverified. Keep it awaiting verification and test that the alert reaches the right person, contains actionable context, and gets acknowledged per procedure.

## 17. Checklist for Managing Overdue Actions and Dispositions

- [ ] Action has an ID, incident source, and description of the target outcome.
- [ ] One clear owner and one accountable owner exist.
- [ ] Due date, original due date, and change history are preserved.
- [ ] Workflow status is separated from overdue/at-risk flags.
- [ ] Actions missing owners, due dates, or updates are flagged as exceptions.
- [ ] Overdue actions are evaluated by residual risk, not merely days late.
- [ ] Blockers record dependency owner, next step, and review date.
- [ ] Deadlines or owners change only with rationale and proper confirmation.
- [ ] `Cancelled` has an approver, rationale, and risk-handling plan.
- [ ] `Obsolete` has evidence proving the context or risk changed.
- [ ] `Superseded` links to a new action with an owner and active tracking.
- [ ] Closed records remain stored for traceability.
- [ ] Completed actions include implementation evidence and effectiveness verification.
- [ ] Dashboards surface aging, blocked duration, overdue items, dispositions, and recurrence.
- [ ] A review cadence and escalation path exist when risk exceeds authority.
- [ ] Risk acceptances have an accountable owner and a review date.

**The output of the action tracking process** is an improvement list with clear accountability and transparent history: active actions are tracked until completion evidence is collected; overdue actions are assessed by risk; cancelled or obsolete actions carry rationale and approval; and superseding actions remain linked and monitored. As a result, post-incident lessons do not vanish in a backlog—they become verifiable improvements to service reliability.

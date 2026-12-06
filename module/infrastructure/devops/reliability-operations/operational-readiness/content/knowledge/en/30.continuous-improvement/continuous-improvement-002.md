# Tracking Open Gaps, Overdue Exceptions, and Expired Evidence

An Operational Readiness Review may conclude with a list of items to remediate, conditionally accepted exceptions, and an evidence set proving that controls worked. However, the review decision is only a point in time. Afterward, owners can change teams, deadlines slip, compensating controls stop working, old evidence no longer reflects the current configuration, or an expired exception remains in active use. Without continuous tracking, conditional decisions lose validity without operations realizing it.

**Tracking open gaps, overdue exceptions, and expired evidence** is the process of maintaining the state of gaps, risk exceptions, action items, and evidence after a readiness review. The process must let teams know what is not yet met, which risks are currently accepted, who is accountable, what is overdue, which evidence needs revalidation, and which conditions must trigger escalation or a halt to operations.

In the DevOps Reliability Operations module, this activity connects ORR with post-go-live operations and continuous improvement. A register with owners, deadlines, statuses, and evidence links helps service owners, operations, SRE, security, and business authorities make decisions based on current state. The goal is not to keep the list at zero by closing tickets early; the goal is to keep risks transparent, prioritize properly, and close an item only once the outcome has been verified.

## 1. Distinguish Gaps, Action Items, Risks, Exceptions, and Evidence

These entities are related but have different lifecycles and decisions. Lumping everything into a single "open issues" list makes it hard to tell whether a technical fix is needed, a risk acceptance is required, or evidence must be re-collected.

### Key concepts

- **Readiness gap:** a criterion or requirement that is not yet met. For example, a restore test failing to meet RTO.
- **Finding:** a result recorded during an assessment, test, audit, or ORR; a finding can be a gap, observation, or strength.
- **Action item:** a specific piece of work to address a finding or reduce risk. One finding can have multiple actions.
- **Risk:** the likelihood and consequence of an adverse event within a defined scope.
- **Exception:** an authorized decision permitting a bounded deviation with conditions and a time limit.
- **Compensating control:** a measure that reduces residual risk while the original requirement is not yet met.
- **Evidence:** an artifact or record supporting a claim/criterion.
- **Evidence expiry/staleness:** the state where evidence is due for review or no longer sufficiently matches the current service/configuration.
- **Revalidation:** re-checking to confirm a claim remains true.
- **Closure evidence:** evidence demonstrating that the action is complete and the result satisfies closure conditions.

### Examples of distinctions

| Situation | Object to manage | What to do |
|---|---|---|
| Restore exercise took 150 minutes while the criterion is 120 minutes | Readiness gap/finding | Find the bottleneck, create remediation actions, and retest |
| Dependency does not yet support mTLS; authority grants temporary allowance | Risk exception | Track owner, compensating controls, expiry, and migration |
| Alert routing was tested, but the on-call rotation changed | Evidence needing revalidation | Re-run the delivery test against the current rotation |
| Runbook is missing rollback steps | Finding and action item | Update the runbook, rehearse, and review |
| Certificate expires in 5 days | Operational risk/action | Rotate according to procedure before expiry |
| Evidence link points to a live dashboard whose query no longer matches | Evidence quality issue | Create a new artifact/permalink or re-collect results |

Do not automatically close a gap when an action item moves to Done. Verify whether the criterion is now met. Nor should you delete a finding when an exception is approved: technically it may still be unmet; only the risk decision has changed.

## 2. Establish a Unified Tracking Data Source

Information about gaps and evidence often lives across multiple systems: ORR records, issue trackers, risk registers, change management, test platforms, observability, and document repositories. A unified view is needed to prevent conflicting statuses.

### Authoritative sources by information type

| Information | Authoritative source to designate |
|---|---|
| Readiness criteria and ORR decisions | ORR record or readiness system |
| Defects and remediation tasks | Issue/work management system |
| Risks and exception approvals | Risk/exception register |
| Evidence artifacts and reviews | Evidence repository/index |
| Deployment/configuration revisions | CI/CD, Git, or configuration management |
| Runtime health and alerts | Observability/incident platform |
| Owners and on-call | Service catalog/identity/on-call directory |
| Change approvals | Change management system |
| Vendor commitments | Contract/vendor management source |

Specific tool names depend on the organization. What matters is designating which source is the source of truth, who administers it, and how synchronization works.

### Avoid creating multiple independent copies

An aggregated dashboard can display statuses from multiple sources, but should not become an editing surface for information already managed by a source system. For example:
- Owners come from the service catalog.
- Exception expiries come from exception records.
- Evidence review dates come from the evidence index.
- Action statuses come from the issue tracker.

If cached or snapshot data is used, record the sync timestamp and alert when a source stops updating.

### Stable identifiers and links

Each finding, action, exception, and evidence item needs a stable ID. Bidirectional links let you trace:
- Which criterion produced the finding?
- Which actions belong to the finding?
- Which exception does the action remediate?
- Which evidence and approval support the exception?
- Which claim does the evidence support?
- Which change/release altered the state?
- Who verified the closure result?

Do not rely solely on titles or filenames because they can change.

## 3. Create a Readiness Register and Mandatory Fields

The register is a tracking list filterable by service, risk, owner, deadline, and status. It must contain enough information for an on-call responder or reviewer to decide the next step without reading the entire history.

### Fields for findings/actions

| Field | Meaning |
|---|---|
| Item ID | Unique identifier |
| Service/Component | Affected target |
| Criterion/Control ID | Unmet requirement |
| Finding | Specific description of the result |
| Evidence reference | Artifact supporting the finding |
| Severity/Priority | Impact level and handling order |
| Risk/Impact | Impact on users, data, SLOs, or continuity |
| Owner | Accountable person |
| Assignee | Person executing the work if different from owner |
| Due date | Completion deadline |
| Review date | Progress check date |
| Status | Workflow state |
| Dependency | Blocking task or team |
| Mitigation | Temporary risk-reduction measure |
| Closure criteria | Conditions required to close |
| Closure evidence | Verified outcome evidence |
| Updated at | Most recent update timestamp |

### Fields for exceptions

In addition to common fields, include:
- Exception ID and requirement/policy version.
- Permitted scope/environment/resource/action.
- Inherent and residual risk.
- Exception owner and risk owner.
- Approver/authority.
- Compensating controls and evidence.
- Start time, review date, remediation deadline, and expiry.
- Revocation trigger/runbook.
- Renewal history.
- Enforcement/closure evidence.

### Fields for evidence

- Evidence ID and supported claim/criterion.
- Source/canonical link.
- Service/environment/version/config revision.
- Collected at, verified at, and review due.
- Provenance/actor/tool.
- Integrity/checksum if needed.
- Reviewer and decision.
- Limitations/scope.
- Status: current, due, stale, expired, superseded, or invalid.
- Revalidation owner and next action.

### One item, one accountable owner

There may be multiple assignees or contributors, but each item needs one accountable owner. If only a team name or mailing list is recorded, designate the role/coordinator responsible for tracking it to closure.

## 4. Classify Statuses to Distinguish Work Done from Outcomes Achieved

Statuses must accurately reflect where the work stands. "In progress" does not indicate whether mitigation is in place; "Done" does not prove the criterion passed.

### Workflow for findings/actions

| Status | Meaning |
|---|---|
| Open | Recorded, not yet fully triaged |
| Triaged | Scope, risk, priority, and owner identified |
| Planned | Remediation approach and deadline agreed |
| In progress | Remediation underway |
| Blocked | Blocked by a dependency or decision |
| Mitigated | Impact reduced, but root cause/gap not closed |
| Ready for verification | Implementer reports completion, awaiting verification |
| Verified | Closure criteria checked and passed |
| Closed | Record closed with evidence and reviewer sign-off |
| Reopened | Result no longer holds or issue recurred |
| Accepted risk | Used only when a valid separate risk decision/exception exists |

Do not merge Mitigated with Closed. A workaround can reduce impact while the underlying gap still exists.

### Workflow for evidence

- Current: evidence remains applicable and within its review period.
- Review due: review milestone has been reached.
- Stale: there are signs it no longer reflects current state.
- Expired: past validity period under policy or control requirement.
- Superseded: replaced by newer evidence.
- Invalid: untrustworthy, wrong scope, or unverifiable.
- Revalidated: re-checked and confirmed still valid.

Expired evidence does not necessarily mean the control failed; it means you cannot continue relying on it as current proof without revalidation.

### Workflow for exceptions

- Draft/Submitted/Assessing.
- Approved with conditions.
- Active/Monitoring.
- Renewal review.
- Remediating.
- Revoked/Expired.
- Closed.

An exception marked Approved but not yet deployed is not yet Active. An Expired exception whose permissions or configuration still exist is a high-priority situation to resolve.

## 5. Prioritize Based on Risk and Impact

Not every overdue item carries equal danger. An internal reference doc can slip a few days; an expired security exception or stale backup evidence can directly affect go-live and recoverability.

### Prioritization dimensions

- Customer/business impact.
- Security/privacy/data integrity impact.
- Availability and SLO/error budget.
- RTO/RPO/continuity impact.
- Exposure and number of tenants/resources.
- Likelihood and exploitability.
- Duration the risk has existed.
- Detectability and rollback capability.
- Degree of dependency from other services.
- Confidence in existing evidence.
- Time remaining until expiry or deadline.

### Reference priority tiers

| Priority | Examples | Handling |
|---|---|---|
| P0/Critical | Expired security exception still active; critical restore evidence invalid during high recovery risk | Escalate immediately; contain or suspend per authority |
| P1/High | Gap could breach SLO/RPO, compensating control failing, critical remediation overdue | Urgent owner and authority review, mitigation, and short deadline |
| P2/Medium | Evidence approaching staleness, important action blocked but alternative control intact | Plan and monitor regularly |
| P3/Low | Minor documentation or improvements not affecting current readiness | Add to backlog with owner and review date |

Priorities must follow internal rubrics and business impact. Do not use color labels instead of describing rationale, scope, and actions.

### Risk scores do not replace judgment

You can use likelihood x impact to assist triage, but do not let a score obscure mandatory conditions. A failed non-waivable control can still be a blocker even if probability is low. Cases involving safety, legal, privacy, or contractual obligations require determination by specialized authority.

## 6. Track Deadlines, Aging, and Overdue Items

An item with a future deadline can still be trending poorly. Tracking item age and time remaining helps catch delays before they become overdue.

### Separate time milestones

- **Created at:** when the finding/exception/evidence issue was logged.
- **Due date:** target completion date for remediation.
- **Review date:** checkpoint for progress or validity.
- **Expiry:** point at which the exception/evidence ceases to be valid under policy.
- **Target verification date:** expected date to verify the outcome.
- **Closed at:** when the result was verified and the record closed.

Do not use a single "date" field for all meanings.

### Calculating aging

\[
\text{Age} = \text{Current time} - \text{Created at}
\]

\[
\text{Days overdue} = \max(0, \text{Current date} - \text{Due date})
\]

Age shows how long an item has existed; overdue shows how far past commitment it is. Record the timezone and business-day/calendar-day rules if policy specifies them.

### Tracking by buckets

Example buckets:
- Due in 14 days.
- Due in 7 days.
- Due in 3 days.
- Due today.
- 1–7 days overdue.
- 8–30 days overdue.
- More than 30 days overdue.

For expiring exceptions or critical controls, use hour/minute alerts if needed; day-level buckets may not be granular enough.

### Do not lose history when shifting deadlines

When changing a deadline:
- Preserve the original due date.
- Record the reason and impact.
- Record requester and approver.
- Update the risk assessment if exposure extends.
- Record the new deadline and milestones.
- Track the number of extensions/reschedules.

Repeated deadline extensions are a signal for escalation or a sponsored remediation project.

## 7. Handling Expiring and Expired Exceptions

Time-bound exceptions can continue only while approval conditions hold and new authority is granted if renewal is needed.

### Before expiry

Set checkpoints:
- Remind the owner early enough to remediate or request renewal.
- Require an updated risk assessment.
- Verify compensating controls and evidence.
- Confirm owner/approver are still valid.
- Decide to remediate, renew, narrow scope, or revoke.
- Notify operations/on-call if runtime changes occur.

For example, a 30-day exception might be reviewed 14 days, 7 days, and 2 days prior; actual lead time must fit the privilege type and remediation effort.

### When expiry arrives

1. Verify expiry against timestamp and timezone.
2. Check whether the exception's permissions or config are still active.
3. Trigger enforcement or the revocation runbook per policy.
4. Notify the exception owner, risk owner, and authority.
5. Check compensating controls and impact.
6. Open an incident if expiry creates exposure or a control violation.
7. Verify baseline state is restored or workload shifted to safe mode.
8. Save audit/evidence records.
9. Update the exception register and ORR status.

Do not just flip the status in a spreadsheet to Expired while permissions remain active. Record state and technical state must be reconciled.

### Renewal

Renewal must be a new decision:
- Explain why remediation is incomplete.
- Provide progress evidence.
- Re-evaluate inherent/residual risk.
- Verify compensating controls.
- Consider narrowing scope or alternative designs.
- Obtain approval from the proper authority.
- Set a new expiry and total duration cap.
- Preserve prior term history.

Do not auto-renew simply because the owner did not respond.

## 8. Tracking Due, Stale, and Expired Evidence

Evidence has its own lifecycle. A test result that was once valid can lose applicability when the service, workload, owner, configuration, or dependency changes.

### Causes of evidence invalidation

- Reaching its policy review date or expiry.
- A new deployment changing code/artifacts.
- IaC/config revision changes.
- IAM, network, or security policy changes.
- On-call rotation or vendor contact changes.
- SLO, workload, or traffic profile changes.
- Backup engine, retention, or topology changes.
- Dashboard queries, data sources, or metric semantics changing.
- Evidence links becoming inaccessible.
- Artifacts altered or provenance no longer verifiable.
- Test scope no longer representative of production.
- An incident proving assumptions in the evidence no longer hold.

### Distinguish stale vs. expired

- **Due:** review milestone reached.
- **Stale:** a trigger occurred suggesting evidence may no longer hold, even before review date.
- **Expired:** past validity period per policy or decision.
- **Invalid:** wrong scope, missing provenance, lacking integrity, or failing to prove the claim.
- **Superseded:** replaced by newer evidence.

Evidence can become stale before expiry. For example, a load test ran two weeks ago, but the service just changed instance family and database topology; it requires immediate reassessment.

### Revalidation process

1. Identify the original claim and criterion.
2. Review changes since last verification.
3. Determine which parts of the evidence still apply.
4. Choose an appropriate test/observation method.
5. Collect a new artifact with version, scope, and timestamp.
6. Compare results against the criterion.
7. Record pass/fail/limited/invalid.
8. Reviewer confirms.
9. Mark old evidence Superseded if a new version exists.
10. Update the claim, ORR, and related risks/actions.

Do not merely update the review or expiry date to make old evidence look fresh. Actual re-checking is required.

## 9. Linking Changes, Incidents, and Drift to Evidence

A key trigger for evidence staleness is real-world change. Link events automatically or manually to affected claims/evidence.

### Change impact mapping

Examples:
- Database engine change -> affects backup/restore, performance, connection, and data integrity evidence.
- Ingress/gateway change -> affects network, TLS, rate limit, and synthetic journey evidence.
- IAM role change -> affects access review, break-glass, and audit evidence.
- On-call rotation change -> affects paging delivery and handover evidence.
- Vendor/subprocessor change -> affects contract, data flow, and support evidence.
- Workload profile change -> affects load test, capacity forecast, and cost baseline evidence.

### Incident-triggered revalidation

After an incident, ask:
- Which claim was proven false?
- Which evidence relied on assumptions that no longer hold?
- Which control failed to detect or mitigate impact?
- Which runbook could not be executed?
- Should any exception be revoked or reassessed?
- Do backups, failover, alerts, or access need retesting?

Do not wait for a scheduled review cycle if an incident shows evidence has lost representativeness.

### Drift monitoring

You can track:
- Desired versus actual configuration.
- Resource inventory versus IaC.
- Policy compliance.
- Certificate/secret expiry.
- Owner/on-call directory drift.
- Dashboard/query changes.
- Dependency version/status.
- Backup schedule/retention drift.
- Evidence link/access changes.

Drift needs an owner and a decision: reconcile, accept with a valid exception, or update evidence after verification.

## 10. Workflow for Handling a Finding from Detection to Closure

A unified workflow reduces tickets being closed while criteria remain unmet.

1. **Record:** create the finding with ID, criterion, scope, and evidence.
2. **Triage:** determine severity, impact, urgency, and blocker status.
3. **Assign:** assign accountable owner, assignee, and reviewer.
4. **Plan:** define remediation, mitigation, dependencies, and deadline.
5. **Approve:** seek a decision if changes or residual risks require authority.
6. **Execute:** deploy remediation via the change process.
7. **Verify:** run tests or check actual state against the criterion.
8. **Review:** an independent reviewer or appropriate role confirms the evidence.
9. **Close:** close the finding when the criterion passes and closure evidence is linked.
10. **Learn:** update runbooks, controls, automation, or training to prevent recurrence.

### Stop conditions

Do not transition to Verified if:
- Tests did not run in the right scope.
- Evidence lacks version/timestamp.
- Actual state was not verified.
- Compensating controls are not working.
- The criterion still fails.
- The reviewer has not confirmed.
- An open dependency could make the result unsustainable.

### Reopen

Reopen when:
- The defect recurs.
- A control regresses.
- Evidence becomes invalid.
- Scope changes.
- Closure results cannot be reproduced.
- An incident reveals the gap was not truly resolved.

Keep close/reopen history to track recurrence and remediation quality.

## 11. Escalation When Owners Are Late or No Longer Accountable

A register can be thorough yet ineffective if there is no mechanism to handle stalled items.

### Escalation triggers

- No owner after the triage window.
- Owner fails to acknowledge assignment.
- Review date missed.
- Due date approaching with no plan.
- Item blocked too long.
- Repeated deadline extensions.
- Exception nearing expiry with no renewal/revocation decision.
- Critical evidence stale/expired.
- Compensating control failing.
- Owner leaves the team or rotation changes.
- Risk rises due to incidents, threats, or workload growth.

### Escalation path

An example sequence:
1. Owner/assignee.
2. Service owner or team lead.
3. Control owner/functional lead.
4. Risk owner or delegated authority.
5. Operational governance/ORR chair.
6. Executive/business authority when exceeding risk appetite.

The actual path must follow severity and policy. P0 items do not wait through every tier if immediate containment is needed.

### What an escalation message needs

- Item ID and service.
- Affected criterion/control.
- Current state and age/overdue duration.
- Risk/impact and exposure.
- Evidence/links.
- Current mitigation.
- Decision needed.
- Deadline to decide.
- Action if no response is received.

Escalation should not merely report "ticket overdue"; it must explain what can happen and who needs to decide.

## 12. Dashboards and Alerts for Continuous Tracking

Dashboards should help managers see trends and operators identify next actions.

### Readiness tracking dashboard

Useful panels:
- Open findings by severity and service.
- Actions by owner/team.
- Overdue items by age bucket.
- Critical blockers without a plan.
- Active, expiring, and expired exceptions.
- Exceptions missing owner/approver.
- Failing compensating controls.
- Due/stale/expired/invalid evidence.
- Overdue evidence revalidations.
- Items blocked by dependencies.
- Reopened findings and recurrence.
- Closure rate and verification lead time.
- Conditional ORR decisions and outstanding actions.

### Actionable alerts

Examples:
- Exception 7 days from expiry with no remediation/renewal decision.
- Exception expired while permissions or config remain active.
- Critical evidence invalidated after deployment.
- Restore evidence overdue ahead of a recovery exercise.
- Owner fails to acknowledge a P1 action within policy time.
- Compensating control not emitting telemetry.
- Blocker finding unassigned after triage window.

Each alert should include ID, owner, scope, due/expiry, risk, evidence link, runbook, and escalation route.

### Avoiding alert fatigue

- Deduplicate by item ID.
- Escalate based on severity and elapsed time.
- Batch reminders per owner while preserving per-item links.
- Suppress only with an expiry and rationale.
- Do not page for low-risk items solely because a review date arrived.
- Separate notifications from paging.
- Alert when source sync fails or data is stale.

Do not turn off alerts simply because the list is long. Address backlog quality, ownership, and prioritization.

## 13. Metrics for Gap, Exception, and Evidence Management

Metrics should reflect volume, risk, resolution speed, and verification quality.

### Gap/action metrics

- Open findings by severity.
- Median and P90 age.
- Overdue rate.
- Time to assign owner.
- Time to triage.
- Time to verified closure.
- Reopen/recurrence rate.
- Percentage with closure evidence.
- Blocked duration.
- Deadline change count.

### Exception metrics

- Active exceptions by risk.
- Expired exceptions still active.
- Exceptions without owner/approver.
- Exceptions due for review.
- Renewal count/age.
- Compensating-control failure rate.
- Revocation time after trigger.
- Percentage with a tested revoke procedure.
- Total exception exposure by service.

### Evidence metrics

- Current evidence coverage.
- Count of due/stale/expired/invalid evidence.
- Overdue revalidations.
- Average evidence age by control type.
- Evidence link/access failure rate.
- Percentage with provenance/version/scope.
- Percentage superseded after change.
- Revalidation pass/fail rate.

### Avoid optimizing around a single KPI

- "Zero open findings" can encourage premature closure.
- "100% current evidence" can encourage extending dates without revalidating.
- "Zero exceptions" can discourage declaring exceptions.
- "Fast closure" can degrade verification quality.

Pair speed with quality: verified closure, recurrence, residual risk, exception enforcement, and evidence validity.

## 14. Periodic Review and Governance

Continuous tracking requires a review cadence aligned with service criticality, exposure, and rate of change.

### Daily/operational review

For:
- P0/P1 findings.
- Expiring or expired exceptions.
- Failing compensating controls.
- Critical invalidated evidence.
- Incident-triggered revalidations.
- Actions directly impacting SLO/RTO/RPO.

### Weekly service review

- Open/overdue actions by owner.
- Blockers and dependencies.
- Exception renewals/remediations.
- Evidence due soon.
- Resource/configuration drift.
- Reopened findings.
- Decisions needing the service owner.

### Monthly/quarterly governance

- Age and overdue trends.
- Outstanding risk acceptances.
- Long-lived or repeatedly renewed exceptions.
- Evidence freshness by control.
- Owner coverage.
- Repeated failure patterns.
- Remediation/automation effectiveness.
- Policy or risk appetite changes.
- Improvement investments and sponsorship.

Actual cadence must be defined in governance policy. High-criticality services need tighter intervals; do not apply a rigid schedule uniformly to everything.

### Reviews must produce decisions

Each review cycle should conclude with:
- Continuing remediation with a deadline.
- Reprioritizing or assigning a new owner.
- Narrowing scope or applying mitigation.
- Seeking risk acceptance/renewal from the right authority.
- Revoking an exception.
- Revalidating evidence.
- Blocking a release or suspending a capability.
- Investing in automation or fixing systemic causes.

Record the decision, rationale, approver, and action owner so future reviews can audit it.

## 15. Example: Expired mTLS Exception with Integration Still Active

An integration uses a temporary exception because a vendor does not yet support mTLS. The exception expires on the 15th, yet on the 16th the service continues sending data over the old egress rule.

### Detection

Dashboard reports:
- Exception status is Expired.
- Egress rule still exists.
- Vendor migration action is Blocked.
- Owner has not updated renewal.
- Destination monitoring alerts are still firing/active.

### Triage and containment

1. Verify the exception ID, expiry timestamp, and scope.
2. Inspect runtime connections and egress policy.
3. Assess data/traffic sent after expiry.
4. Notify the service owner, security authority, and operations.
5. Block the flow or switch to fallback per the revocation runbook if policy requires.
6. Preserve audit and transfer evidence.
7. Open an incident if exposure or a control violation occurred.

Do not create a retroactive renewal to make the status look valid. If the integration is still needed, obtain a new decision before re-enabling.

### Closure

- Verify the egress rule is removed or scope moved to an approved configuration.
- Check that no old credentials/sessions remain.
- Save audit evidence.
- Update the exception and finding.
- Set a remediation owner/deadline.
- Revalidate integration security once mTLS is deployed.

## 16. Example: Restore Evidence Invalidated After Database Change

A previous ORR confirmed a restore test met a 90-minute RTO. Later, the service upgraded its database engine and changed storage class.

### Trigger

The change record links to the backup/restore claim. Prior evidence is marked Stale because the engine and storage path changed.

### Revalidation

- Identify the new database version.
- Select a corresponding backup.
- Run a restore in an appropriate environment.
- Measure duration and recovery point.
- Verify integrity and application compatibility.
- Run business reconciliation.
- Record test results and reviewer.

If the restore takes 135 minutes, the 120-minute criterion fails. Create a new finding or reopen the related finding; do not keep Verified status merely because an older test passed.

## 17. Example: Owner Leaves the Team and Action Is Neglected

A finding regarding alert delivery is owned by an engineer who transferred teams. The action is 20 days overdue, and nobody receives notifications.

### Handling

- Service catalog/on-call directory shows the previous owner is no longer responsible.
- Team lead is alerted about the missing accountable owner.
- Assign a new owner and confirm acceptance.
- Re-review deadline and impact.
- Test alert delivery against the current rotation.
- Update evidence and closure criteria.
- Record the ownership transfer history.

If alert delivery is a critical criterion, verify the current control immediately rather than waiting for the action to close. Do not assume changing the owner's name restores paging capability.

## 18. Sample Unified Tracking Record

The sample below illustrates how findings, actions, exceptions, and evidence link together. In real implementations, each entity may reside in its own source system; the unified view references IDs and statuses.

~~~yaml
readiness_tracking:
  service: order-api
  owner: commerce-platform
  last_synced_at: "2026-12-01T10:00:00Z"

  findings:
    - id: FIND-ORR-042
      criterion_id: ORR-BKP-004
      title: "Restore duration exceeds target"
      status: in_progress
      priority: high
      impact: "Recovery objective may be missed"
      owner: database-reliability-owner
      assignee: db-operations
      created_at: "2026-11-20T09:00:00Z"
      due_at: "2026-12-08T17:00:00Z"
      review_at: "2026-12-03T10:00:00Z"
      evidence_refs:
        - EV-RESTORE-2026-011
      action_refs:
        - ACT-DB-118
      closure_criteria:
        - "Restore completes within approved RTO"
        - "Integrity and business validation pass"
      closure_evidence: null

  actions:
    - id: ACT-DB-118
      finding_id: FIND-ORR-042
      description: "Optimize restore path and repeat exercise"
      owner: database-reliability-owner
      status: in_progress
      due_at: "2026-12-08T17:00:00Z"
      blocked_by: null

  exceptions:
    - id: EXC-NET-019
      requirement_id: NET-MTLS-004
      status: active
      risk_level: medium
      owner: fulfilment-service-owner
      approver: delegated-security-authority
      expires_at: "2026-12-05T17:00:00Z"
      review_at: "2026-12-03T10:00:00Z"
      compensating_control_refs:
        - CTRL-EGRESS-022
      revocation_runbook: "legacy-integration-revoke"

  evidence:
    - id: EV-RESTORE-2026-011
      claim_id: ORR-BKP-004
      status: stale
      environment: production-equivalent
      artifact_ref: "restore-report-reference"
      collected_at: "2026-10-15T10:00:00Z"
      last_verified_at: "2026-10-15T15:00:00Z"
      review_due_at: "2026-12-01T00:00:00Z"
      stale_reason: "Database engine and storage class changed"
      revalidation_owner: database-reliability-owner
      next_action: "Run restore exercise on current version"

  governance:
    dashboard: "readiness-tracking-dashboard"
    weekly_review_owner: "service-owner"
    escalation_policy: "operational-risk-escalation"
~~~

The IDs, owners, dates, and statuses in this sample are illustrative. Do not use this sample as a live status source when the issue tracker, exception register, or evidence repository is the source of truth. Synchronization must record freshness and handle conflicts.

## 19. Item Closure and Result Verification Workflow

An item is only closed once exit conditions are met, backed by evidence, and confirmed by the appropriate reviewer.

### Closure checklist

- Finding/action matches scope and criterion.
- Remediation deployed via the change process.
- Runtime/actual state verified.
- Tests/verification passed.
- Evidence includes source, version, timestamp, and context.
- Temporary compensating controls removed or promoted to permanent controls.
- Exceptions revoked/closed if no longer needed.
- No temporary permissions or resources remain.
- Owner and reviewer confirmed.
- Risk register/ORR/evidence index updated.
- Follow-ups for systemic causes created.

### Closing exceptions

An exception can conclude as:
- Remediated: original requirement met and tests pass.
- Revoked: exception privileges withdrawn due to a trigger or risk.
- Expired: expired and enforcement verified.
- Rejected/Cancelled: never applied or request denied.
- Superseded: replaced by a new decision, with links and history.

Do not close an exception simply because a migration ticket is Done. Verify runtime no longer relies on the old configuration.

### Closing evidence issues

If evidence is stale:
- Re-collect it.
- Revalidate and obtain reviewer confirmation.
- Replace the link in the index.
- Mark the old version Superseded.
- Retain historical versions per retention policy.
- Update claim status.

If evidence is invalid and cannot be recreated, log a clear gap and define an alternative action.

## 20. Using Trends for Systemic Improvement

Tracking is not just for nudging individual owners. Multi-cycle data reveals systemic drivers of recurring gaps.

### Pattern analysis

- Which findings frequently become overdue?
- Which controls accumulate the most exceptions?
- Which teams have the most unowned items?
- Which evidence types routinely go stale after releases?
- Which tests fail due to non-representative environments?
- Which actions get blocked by the same dependency?
- Which exceptions require repeated renewals?
- Which runbooks get reopened after exercises?
- Which handover gaps recur?
- Are any alerts failing to detect control failures?

### Turning patterns into improvements

Examples:
- Evidence goes stale after every deployment -> automatically link change events to evidence needing revalidation.
- Overdue exceptions due to missing expiry enforcement -> integrate policy engine and revocation workflow.
- Unowned actions -> require an owner at finding creation and sync with the service catalog.
- Delayed restore tests due to missing environments -> invest in a recovery test environment.
- Alert delivery fails after rotation changes -> automatically test paging when on-call schedules change.
- Recurring findings from unclear runbooks -> run usability exercises with new operators.

### Measuring improvement effectiveness

Compare before/after:
- Overdue rate.
- Median/P90 age.
- Reopen rate.
- Exception renewal rate.
- Count of expired-yet-active exceptions.
- Evidence freshness coverage.
- Time to revalidate.
- Time to revoke after trigger.
- Percentage of actions closed with verified evidence.

Do not just count closed tickets; measure risk reduction and operational capability gains.

## 21. Bringing Tracking into Operational Readiness Reviews

ORR must verify that post-review management mechanisms are ready, not just check status on meeting day.

Questions to answer:

- Are findings, actions, exceptions, and evidence clearly separated?
- Is there a designated source of truth and stable ID for each type?
- Does each item have an accountable owner and appropriate reviewer?
- Do priorities reflect impact, exposure, and non-waivable criteria?
- Do due date, review date, remediation deadline, and expiry each carry distinct meaning?
- Are overdue and aging items tracked in dashboards/buckets?
- Do exceptions have pre-expiry warnings and post-expiry enforcement?
- Are expired exceptions whose permissions/configs remain active detected?
- Does evidence include freshness, scope, version, and provenance?
- Do changes/incidents trigger revalidation for affected evidence?
- Do stale/invalid evidence items have owners and revalidation plans?
- Does closure require tests, reviewer confirmation, and closure evidence?
- Do reopened items preserve history and undergo recurrence analysis?
- Is the escalation path clear when owners are late or no longer appropriate?
- Do metrics measure quality and residual risk rather than raw closure counts?
- Do governance reviews produce decisions, owners, and deadlines?
- Is there a process for handling stale sync or conflicts across systems?

### Readiness states

| Status | Tracking-related conditions |
|---|---|
| **Ready** | Register, owners, deadlines, alerts, exception expiry enforcement, and evidence revalidation workflows are verified |
| **Ready with actions** | Trackable gaps, valid risks/exceptions, clear owners and deadlines, and active compensating controls |
| **Not ready** | Unknown gap ownership, expired exceptions still active, critical evidence invalid, or missing escalation/closure mechanisms |

ORR must save a snapshot/index of state at decision time and keep tracking open items. Historical snapshots do not replace the live register after go-live.

## 22. Common Mistakes

**Tracking tickets instead of criteria.** Ticket is Done, yet the requirement remains unmet. Require closure criteria and verification evidence.

**Merging gaps with exceptions.** Risk acceptance gets mistaken for a technical fix. Keep states separate.

**No accountable owner.** Multiple people involved, nobody accountable. Every item needs one owner.

**Looking only at overdue counts.** A P3 doc task and an expired security exception carry very different impact. Prioritize by risk and exposure.

**Shifting deadlines without history.** Risk gets hidden behind a new date. Record old/new dates, rationale, and approver.

**Changing evidence dates without revalidating.** Old evidence gets presented as fresh. Require tests/observations and new artifacts.

**Alerting before expiry without enforcing after expiry.** Access remains active even though the record expired. Enforce revocation workflows and verify runtime.

**Closing a finding when mitigation works.** A workaround reduces impact while the gap persists. Use a separate Mitigated status.

**Not linking changes to evidence.** Evidence fails to go stale when architecture changes. Use impact mapping and revalidation triggers.

**Not preserving history.** Impossible to see who changed an owner, deadline, or decision. Keep audit trails and version history.

**Optimizing closure rate.** Teams may close early or split tickets. Measure verified closure, recurrence, and residual risk.

**Ignoring sync failures.** Aggregated dashboards display stale state. Add freshness indicators and alerts for stalled sources.

## Conclusion

Tracking open gaps, overdue exceptions, and expired evidence requires a register with clear links among criteria, findings, actions, risks, exceptions, and evidence. Each item needs an owner, priority, deadline, review date, status, and closure conditions. Exceptions must be tracked through expiry and actual enforcement; evidence must be evaluated against change, incident, and freshness triggers, then revalidated with fresh results.

A sound process never closes an item simply because the implementer reports completion. It demands checking actual state, verifying against acceptance criteria, storing closure evidence, and recording reviewer sign-off. When dashboards, escalations, governance reviews, and trend analysis work together, teams catch lingering risks early, revoke exceptions on time, and keep Operational Readiness records aligned with true service state throughout the operational lifecycle.

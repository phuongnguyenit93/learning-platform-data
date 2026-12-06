# Measuring Gap Resolution Time Alongside Operational Workload

An Operational Readiness Review (ORR) can uncover many gaps: incomplete runbooks, untested alerts, missing backup restore evidence, unconfirmed production access, or unowned dependencies. Counting only closed gaps fails to tell the organization whether remediation is fast, which teams are bottlenecked, or whether critical gaps wait too long. Conversely, measuring only active tickets and incidents can hide the reality that readiness improvements compete for the same capacity as daily operations.

In DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, gap resolution time must be measured alongside operational workload to understand true improvement capacity. Teams need to track each gap's lifecycle from detection to verified closure, separate active work time from wait time, classify by impact, and correlate with incidents, tickets, changes, toil, and team capacity. Operational Readiness Reviews use these numbers to evaluate whether gaps can be resolved before release milestones, whether operational work slows remediation, and whether release scope must adjust.

The goal is not to pressure teams into closing gaps hastily at any cost. A gap is closed only when remediation is verified and evidence is stored. Measuring time must go hand in hand with quality, risk level, workload, and post-go-live sustainability.

## 1. Understanding Gaps in Readiness

A readiness gap is the difference between current state and the conditions required for a service to be released, operated, or supported safely. Gaps can be found during ORR, testing, architecture reviews, exercises, incidents, security assessments, or handovers.

Examples:

- Missing accountable owner for a critical dependency.
- SLI/SLO undefined or lacking a baseline.
- Alerts not routing to the right on-call.
- Runbooks missing verification or rollback steps.
- Backups configured without restore evidence.
- Capacity tests not covering peak workloads.
- Secret rotation unrehearsed.
- Production access lacking grant/revocation procedures.
- Vendor support entitlement not meeting response targets.
- Deployed artifact mismatched with tested artifact.
- Incident exercises failing to prove escalation paths.

### Distinguish gap, defect, risk, and action

| Concept | Meaning | Example |
|---|---|---|
| Gap | Missing or unproven readiness condition | Missing restore evidence |
| Defect | Behavior or component failing requirements | Restore test fails due to corrupt backup |
| Risk | Likelihood and consequence of an unwanted event | Inability to restore data within RTO |
| Action | Specific work to resolve or reduce a gap/risk | Add restore test and store report |
| Exception | Authorized acceptance of deviation within scope/time limits | Temporarily defer secondary dashboard with compensating control |

One gap can generate multiple actions and risks. Do not merge everything into a single generic ticket if doing so obscures ownership, severity, or required evidence.

## 2. Measuring the Gap Resolution Lifecycle

To measure time, consistent timestamp milestones are required. If each team records milestones differently, metrics cannot be compared.

### Lifecycle milestones

1. **Detected:** Gap is discovered.
2. **Recorded:** Gap is logged in the register with clear description.
3. **Triaged:** Severity, scope, and priority are assessed.
4. **Assigned:** Accountable owner and implementer are set.
5. **Started:** Actual remediation work begins.
6. **Blocked/Waiting:** Work waits on dependencies, approvals, vendors, or test schedules.
7. **Implemented:** Change or fix has been implemented.
8. **Verified:** Evidence confirms the fix satisfies criteria.
9. **Closed:** Gap is closed by owner/approver per procedure.

Not every gap requires every distinct state. However, the organization must retain enough timestamps to analyze wait time, execution time, and verification time.

### Time metrics

| Metric | Definition | Meaning |
|---|---|---|
| Detection-to-record | Recorded time minus detected time | Delay getting findings into tracking |
| Triage time | Triaged time minus recorded time | Time to understand and classify the gap |
| Assignment time | Assigned time minus triaged time | Time to find the right owner |
| Start delay | Started time minus assigned time | Delay from assignment to starting work |
| Active remediation time | Total time actually spent working | Technical/control effort required |
| Waiting time | Total time spent waiting | Dependencies, approvals, schedules, vendors, or resources |
| Verification time | Verified time minus implemented time | Time to gather and review evidence |
| Closure time | Closed time minus detected time | Total elapsed time from detection to closure |
| Reopen interval | Reopened time minus prior closed time | Time before the gap resurfaces |

### Elapsed time differs from active work time

Elapsed time is calendar time passed. Active work time is time genuinely spent on remediation. A gap might need two hours of hands-on work yet take three weeks waiting on permissions, maintenance windows, or a vendor. Reporting only active effort hides bottlenecks; reporting only elapsed time can unfairly blame teams for waits outside their control.

Therefore, report both and classify waiting reasons.

## 3. Define Timestamp and Clock Rules

Several rules keep numbers consistent:

- Store timestamps in UTC or with explicit timezone offsets.
- Preserve the original detection time; do not overwrite it with later ticket creation time.
- Capture status-change timestamps automatically from workflow transitions where possible.
- Distinguish work start time from ticket assignment time.
- Do not reset detected time when reassigning teams or owners.
- Record reopens as new events while remaining linked to the original gap.
- Record waiting start/end timestamps and reasons.
- Use consistent calendar rules when calculating business hours.
- Keep both elapsed calendar time and business-hours time where needed.
- Never erase history when updating metadata or changing severity.

### Calendar time vs. business time

Calendar time runs continuously across nights, weekends, and holidays. Business time counts only defined working hours. For critical incidents or gaps with 24x7 SLAs, calendar time may be more suitable. For actions requiring specialist teams during business hours, business time helps separate out-of-hours waiting.

Do not pick whichever clock makes numbers look better. Document the clock type in metrics, dashboards, and reports.

### Severity changes

Severity can rise or fall as evidence accumulates. Retain severity history and change timestamps. When analyzing SLAs, apply severity per stage or per published rules; do not overwrite initial severity to flatter results.

## 4. Classify Gaps for Fair Comparison

Do not compare closure times for a critical security gap against a minor doc update without segmentation.

### Group by topic

- Ownership and support coverage.
- Architecture and dependencies.
- SLI/SLO and capacity.
- Monitoring, alerts, and observability.
- Incident response and runbooks.
- Security, IAM, and secrets.
- Data, backup, and restore.
- Release, deployment, and rollback.
- Vendor, contract, and integration.
- Documentation, evidence, and training.

### Group by impact level

| Level | Description | Handling |
|---|---|---|
| Critical | Could cause data loss, breach, severe outage, or inability to meet core obligations | Escalate immediately; usually a release blocker |
| High | Could severely degrade service, detection, or recovery | High priority, clear deadline and owner |
| Medium | Creates manageable risk or increases operational effort | Planned and tracked |
| Low | Limited impact with a clear workaround | Placed in backlog with appropriate timeline |

Severity thresholds must reflect organizational policy, service tier, data classification, customer impact, and risk appetite.

### Group by detection source

- ORR review.
- Automated policy/check.
- Performance/security test.
- Incident/postmortem.
- Game day/restore exercise.
- Customer support or vendor notice.
- Architecture/change review.

Detection source helps verify whether existing controls catch gaps early enough.

## 5. Define Gap Closure Criteria

Do not close a gap merely because a task is marked done or the implementer says it is fixed. Before remediation starts, define what evidence proves the gap is resolved.

Each gap should specify:

- Current state description.
- Expected state and acceptance criteria.
- Service/environment/component scope.
- Risk and impact while unresolved.
- Accountable owner.
- Implementer and verifier if distinct.
- Required evidence to submit.
- Reopen conditions.

Example for "backup lacks restore evidence":

- Criterion is not "backup job created."
- Must prove restore works into the target environment.
- Verify data, integrity, and recovery duration.
- Record dataset, backup point, tool/version, and report.
- Owner confirms and stores the evidence reference.

### Definition of done

A gap closes only when:

- The fix is deployed in the proper scope.
- Acceptance criteria pass.
- Evidence is stored and traceable.
- Side effects or residual risks are evaluated.
- Authorized role confirms.
- Related docs, inventories, or runbooks are updated.

If implementation is finished while awaiting a verification slot, mark it "implemented/awaiting verification" instead of closed.

## 6. Measuring Operational Workload

Operational workload covers work required to sustain the service, support users, process changes, and respond to incidents. Do not count incidents alone; small repetitive tasks can consume most capacity.

### Workload sources

- Incidents and alert pages.
- Service requests and customer support tickets.
- Change, deployment, and release support.
- Access requests, credential rotations, and certificate renewals.
- Backups, restores, and data reconciliation.
- Capacity reviews, patching, and vulnerability remediation.
- Vendor cases and partner coordination.
- Manual operations and recurring tasks.
- Post-incident actions and readiness remediation.
- Handoffs, meetings, reporting, and compliance evidence.

### Group by nature

| Category | Examples | Characteristics |
|---|---|---|
| Unplanned reactive | Incidents, pages, outages, urgent support | Hard to forecast, often needs fast response |
| Planned operational | Patching, backup checks, deployments, maintenance | Schedulable and capacity-allocatable |
| Toil | Repetitive manual work easily automated | Accumulates and squeezes improvement time |
| Improvement/remediation | Closing gaps, reducing risk, improving runbooks | Builds stronger future operational capability |
| Coordination | Handoffs, vendor cases, cross-team reviews | Can consume heavy wait and communication time |

### Do not count all tasks equally

An alert auto-resolving in one minute differs from a multi-hour incident. A ticket needing three specialists differs from a standard access grant. Track effort or effort bands, required skills, and handoff counts.

## 7. Measuring Toil and Repetitive Work

Toil is manual, repetitive operational work reducible through automation or design improvements. Toil is not all operational work; complex incident investigations or architecture reviews require engineering judgment and create lasting value.

Signs of toil:

- Repeating steps from an unchanging checklist.
- Copying/pasting data between tools.
- Handling the same alert repeatedly.
- Manual retries or message replays.
- Granting permissions via repetitive manual workflows.
- Collecting evidence by hand.
- Fixing the same fault after every deployment.
- Routine manual cleanup of data or queues.

### Toil metrics

- Toil hours per week/month.
- Toil share of total operational hours.
- Execution count per repetitive task.
- Average effort per execution.
- Automation rate and automation failure rate.
- Incidents/tickets sharing the same root cause.

### Prioritizing automation

Do not automate an unstable process or one with poorly understood failure modes. Standardize the procedure, define guardrails and rollbacks first, then automate. Measure both time saved and new errors introduced by automation.

## 8. Connecting Gap Remediation to Operational Workload

Gap remediation and daily operations usually share people, permissions, and schedules. When incidents spike, improvement actions stall; when remediation drags out, services continue generating toil or incidents.

### Impact loop

~~~mermaid
flowchart TD
    A[Operational workload rises] --> B[Less capacity for remediation]
    B --> C[Readiness gaps remain open]
    C --> D[More operational risk and toil]
    D --> E[Incidents and support demand]
    E --> A
    C --> F[Prioritize high-risk gap]
    F --> G[Reduce recurring cause or toil]
    G --> H[More capacity for improvement]
    H --> B
~~~

This loop must be broken by addressing recurring causes, protecting improvement capacity, and scoping down releases when critical gaps remain open.

### Diagnostic questions

- Which incidents interrupt remediation most?
- Closing which gap would reduce the most toil or tickets?
- Which teams carry high backlogs and skill bottlenecks?
- Are any gaps waiting on approvals/vendors longer than active work time?
- Do any remediation actions add operational workload?
- What share of planned work is displaced by unplanned work?
- Do reopened gaps share the same root cause?

### Prioritize by leverage

An alert-routing gap can eliminate missed pages; automating backup checks can cut repetitive effort; fixing a dependency timeout can cut incidents and queue backlogs. Prioritize by risk reduction and workload reduction, not closed gap counts alone.

## 9. Measuring Effort by Skill and Team

Organization-wide hour totals can hide bottlenecks. A team with ample general capacity yet short on database specialists can still leave a restore gap stalled for weeks.

Record:

- Accountable team/owner.
- Required skill.
- Implementer and verifier.
- Estimated/actual effort.
- Handoff count.
- Waiting reason.
- Related work item.
- Substitutability or backup coverage.

### Skill capacity matrix

| Skill/domain | Primary demand | Common bottleneck | Mitigation |
|---|---|---|---|
| Application | Code fixes, configs, tests, runbooks | Specialist knowing one service deeply | Pairing, backup owners, documentation |
| Platform/IaC | Clusters, networking, deployments | Approvals or production permissions | Standardize change and access workflows |
| Database/data | Migrations, backups, restores | Few people with access and experience | Rehearsals, runbooks, secondary specialists |
| Security/IAM | Threat reviews, policies, secrets | Security review queues | Scheduled reviews and risk-based intake |
| Observability | SLIs, dashboards, alerts | Centralized metric/query ownership | Reuse templates and training |
| Vendor/integration | APIs, quotas, support cases | External response delays | Escalation agreements and workarounds |
| Operations/incident | Triage, on-call, coordination | Concurrent incidents and fatigue | Secondary coverage, ICs, and workload guardrails |

### Handoff cost

Every handoff can require context transfer, response waits, and duplicated investigation. Track handoff counts and transfer latency. Reduce handoffs by clarifying ownership, acceptance criteria, and decision rights.

## 10. Estimating Available Capacity

Capacity must reflect time actually available for work, not total calendar hours.

~~~text
net_available_hours =
    scheduled_work_hours
    - leave_and_holidays
    - recurring_meetings
    - existing_service_operations
    - training_and_handover

planned_work_capacity =
    net_available_hours
    * improvement_allocation_factor

workload_utilization =
    actual_or_forecast_work_hours
    / net_available_hours
~~~

Factors and classifications must be defined consistently. Never treat improvement allocation as a hard promise if incident response holds higher priority.

### Protecting remediation capacity

An organization can reserve time blocks or rotations for readiness work. Allocation depends on service tier and incident profile. If unplanned work routinely consumes those blocks, address the underlying cause instead of planning against phantom capacity.

### Incident buffers

Never plan at 100% capacity. Reserve buffers for incidents, escalations, urgent patches, and vendor issues. Buffer sizes must reflect workload history and criticality rather than applying one uniform percentage across all teams.

## 11. Analyzing Wait Time and Bottlenecks

Long gap cycle times do not always stem from difficult remediation. They often come from waiting on permissions, reviews, environments, vendors, maintenance windows, or verifiers.

### Classifying waiting reasons

- Waiting on owner or specialist.
- Waiting on approval/change window.
- Waiting on vendor or partner.
- Waiting on environment/test data.
- Waiting on security/legal/procurement review.
- Waiting on budget or capacity.
- Waiting on evidence from another team.
- Waiting on exercise or maintenance schedule.
- Waiting on risk acceptance decision.

### Analyzing time by stage

Compare:

- Active remediation time.
- Waiting time per reason.
- Verification queue time.
- Time to assign.
- Reopen rate and rework time.

If active time is low while elapsed time is high, the primary fix may lie in ownership, approvals, or coordination. If active time is high, inspect complexity, skill gaps, tooling, or requirement clarity.

### Do not hide blocked time

Blocked items remain open gaps. Never pause the clock simply because an item enters blocked status unless the metric is explicitly defined as active work time. Cycle-time reports must retain full elapsed time.

## 12. Prioritizing the Gap Backlog

Order the backlog by risk and deadlines rather than age or reporter alone.

### Prioritization factors

- Impact if the gap remains at go-live.
- Likelihood and exposure.
- Blast radius and affected tenants/services.
- Data, security, compliance, and customer impact.
- Availability of workarounds/compensating controls.
- Time needed to fix and verify.
- Dependencies/critical path.
- Release date and remaining time.
- Current workload and skill availability.

### Illustrative priority matrix

| Risk/urgency | Remediation capacity | Action |
|---|---|---|
| Critical, release blocker | Can fix immediately | Dedicate specialists and resolve first |
| Critical, external dependency | Waiting on vendor/approval | Escalate, build workaround, consider halting release |
| High, multi-service impact | Has owner, lacks capacity | Plan cross-team and protect capacity |
| Medium, high toil | Easy to automate | Prioritize if it cuts repetitive workload substantially |
| Low, no release impact | Constrained capacity | Schedule into backlog with deadline |

### Aging and escalation

Set gap age thresholds by severity and service tier. When exceeded:

- Verify owner and status.
- Analyze waiting reasons.
- Reassess risk and release impact.
- Escalate to risk owner/manager.
- Decide to add capacity, narrow scope, or accept time-bound risk.

Do not automatically downgrade severity simply because a gap has been open a long time.

## 13. Measuring Remediation Quality

Gap closure speed alone does not measure effectiveness. Measure whether gaps are resolved properly and stay closed.

Suggested metrics:

- First-pass verification rate.
- Reopen rate.
- Rework hours.
- Evidence completeness.
- Acceptance criteria pass rate.
- Recurrence rate by root cause.
- Residual risk post-remediation.
- Overdue action rate.
- Percentage of unowned gaps.
- Percentage of gaps rediscovered in audits/tests.

### First-pass verification

If many gaps bounce back due to missing evidence or unmet criteria, the issue may be unclear closure criteria, weak test design, or implementers lacking sufficient context.

### Reopens are not always failures

A gap may reopen due to new scope or new evidence revealing broader risk. Distinguish:

- Ineffective remediation.
- Insufficient initial verification.
- Overly narrow initial gap scope.
- Changed environmental conditions.
- A newly emerged root cause.

Retain history for analysis; never delete prior closure records.

## 14. Time and Workload Metrics to Track

A balanced dashboard may include:

| Group | Metric | Reading |
|---|---|---|
| Gap flow | Open gaps by severity | Remaining risk volume |
| Gap flow | Median/p90 closure time | Typical resolution speed and long tail |
| Gap flow | Age of oldest critical gap | Longest-standing open critical risk |
| Gap flow | Time to assign/triage | Ownership and triage delay |
| Gap flow | Active vs. waiting time | Separates effort from bottlenecks |
| Quality | Reopen/first-pass verification | Remediation quality |
| Operations | Incident/page/ticket volume | Reactive demand |
| Operations | Unplanned work hours | Level of unscheduled work |
| Toil | Repetitive manual hours | Automation opportunities |
| Capacity | Available vs. committed hours by skill | Bottlenecks and headroom |
| Delivery | Planned work displaced | How severely remediation is interrupted |
| Outcome | Recurring incident/toil reduction | Post-closure effectiveness |

### Medians and percentiles

Averages are easily skewed by a few very old gaps. Use medians for typical gaps and p90/p95 for the long tail. Always show sample size and group by severity/type; percentiles from a handful of records are unstable.

### Backlog trends

Count new gaps, closed gaps, and net change over time. A shrinking backlog is not necessarily healthy if teams close gaps by downgrading severity or moving items elsewhere. Pair with reopens, evidence quality, and risk exposure.

## 15. Avoid Metric Gaming and Distorted Behavior

When metrics become rigid targets, teams may intentionally or unintentionally polish numbers without increasing readiness.

Anti-patterns:

- Splitting one gap into multiple tiny tasks to lower cycle time.
- Closing a gap when implementation finishes before verification.
- Moving gaps to another backlog to remove them from dashboards.
- Downgrading severity to meet targets.
- Omitting hard gaps or vendor-dependent gaps.
- Stopping the clock in blocked states.
- Reporting active effort as total resolution time.
- Picking easy gaps over high-risk-reduction gaps.
- Creating too many tiny tickets, obscuring the end-to-end picture.

### Metric guardrails

- Keep immutable detection timestamps.
- Track reopens and transfers.
- Publish calculation rules for elapsed/business/active time.
- Segment by severity and gap type.
- Review evidence samples periodically.
- Track new and rediscovered gaps.
- Pair flow metrics with risk outcomes.
- Never use a single cycle-time metric for individual performance evaluation.

## 16. Forecasting Gap Closure Before Release

ORR needs to know whether the remaining backlog can be resolved and verified before go-live.

### Forecasting factors

- Gap counts by severity and type.
- Remaining effort by skill.
- Active remediation capacity.
- Verification capacity.
- Waiting dependencies and approvals.
- Release deadline and change windows.
- Expected incident/ticket workload.
- Likelihood of new gaps emerging from testing.

### Forecast beyond raw velocity

Weekly closed gap count may not reflect difficulty. Closing many documentation gaps this week does not mean the team can resolve a critical restore or security gap in the same timeframe.

Analyze by class of service and effort band:

- Critical blocker.
- High-risk technical.
- Security/compliance.
- Operational documentation.
- Automation/toil reduction.
- Vendor/third-party dependent.

### Forecast scenarios

| Scenario | Assumptions | Use |
|---|---|---|
| Optimistic | No major incidents, timely approvals, specialists available | Upper bound, never sole commitment |
| Expected | Workload and throughput near baseline | Primary plan |
| Constrained | Rising incidents, slow vendors, busy specialists, or verification backlog | Trigger for scope reduction/release deferral |

### Decisions when capacity is insufficient

- Narrow release scope or split into waves.
- Defer go-live to close blockers.
- Add specialists/temporary capacity.
- Reduce toil or pause low-priority work.
- Create compensating controls with owners and expiries if policy permits.
- Do not release if residual risk exceeds acceptance authority.

## 17. Integrating Gap Tracking with Incident and Problem Management

Incidents generate actions; problem management finds root causes; readiness reviews check pre-release conditions. If these systems are disconnected, the same issue may be logged repeatedly or dropped.

### Record links

- Gap ID linked to ORR finding.
- Incident ID linked to occurred event.
- Problem ID linked to root cause.
- Change ID linked to remediation deployment.
- Test/evidence ID linked to verification.
- Risk ID linked to residual risk and acceptance.

### Example

An incident caused by queue backlog can generate:

- Problem record for consumer throughput.
- Gap for missing oldest-message-age alert.
- Action to increase capacity and add backpressure.
- Action to update drain/replay runbooks.
- Test evidence from load/fault exercises.

Records should link without necessarily merging into one item. Each record has its own lifecycle and appropriate owner.

### Learning from incidents

Measure time from incident to action creation, action to implementation, and implementation to verification. If postmortem actions routinely run overdue, review workload, ownership, and prioritization.

## 18. Protecting Continuous Improvement Capacity

If all capacity goes to reactive operations, gaps linger and breed more incidents/toil. The organization needs a mechanism to protect improvement work.

Approaches:

- Reserve improvement time blocks on team calendars.
- Dedicate rotations to toil reduction.
- Assign owners to top recurring incidents.
- Separate maintenance windows from release windows.
- Reduce alert noise and manual tickets before expanding scope.
- Automate evidence collection under proper controls.
- Cross-train backup specialists to eliminate single-person dependencies.
- Review backlogs periodically by risk and age.

### Measuring capacity protection

- Planned vs. actual improvement hours.
- Planned work displaced by incidents.
- On-time closure rate for critical gaps.
- Toil hours reduced post-automation.
- Incident recurrence post-remediation.
- Skill coverage and backup readiness.

If improvement allocations are continually crowded out, adjust staffing, service scope, or reliability investments.

## 19. Backlog Review Process Alongside Workload

Review sessions should focus on decisions and bottlenecks rather than reading tickets aloud.

### Preparation

- Gap register snapshot by severity/age.
- Incident, page, ticket, and change workload.
- Effort and waiting reasons.
- Capacity/roster by skill.
- Release milestones and dependency deadlines.
- Reopen, overdue, and verification backlogs.

### Review agenda

1. Review new critical/high gaps and items nearing overdue.
2. Check unowned or untriaged gaps.
3. Identify waiting bottlenecks and decide escalations.
4. Compare unplanned work against improvement capacity.
5. Inspect recurring toil/incidents and high-leverage actions.
6. Forecast gap closure ahead of release.
7. Decide on owner changes, added capacity, scope cuts, or milestone shifts.
8. Record decisions, risk acceptances, and next review date.

### Cadence

Cadence depends on service tier and release phase. Ahead of go-live, critical gaps may need more frequent reviews; in steady operations, review at a cadence suited to backlog and risk. Do not keep a fixed schedule if it fails to support decisions.

## 20. Example: Restore Test Gap Delayed by Incident Workload

A service carries a critical gap: no evidence showing database restores meet recovery objectives. The database owner accepted the action, yet for two straight weeks was pulled into production incidents. The restore test also requires an isolated environment and a security reviewer to verify data access.

**Lifecycle measurement:** The gap was detected in ORR, logged the same day, triaged critical, and assigned a day later. Active remediation effort was estimated at one workday, yet elapsed time grew due to two incidents and unscheduled test environment availability. Wait time was logged by reason: incident interruption, environment scheduling, and security review.

**Workload measurement:** Dashboards showed the database specialist carried heavy after-hours paging while handling backup/restore, migrations, and production support simultaneously. Planned improvement work was repeatedly displaced. Total team headcount masked the bottleneck because only one engineer held permissions and expertise to execute restores.

**Decision:** The service owner and operations lead scheduled a dedicated restore window with a backup specialist, pre-staged the environment, booked the security reviewer on calendar, and deferred a lower-priority change. If evidence could not be produced before the release gate, release scope would be held or rescheduled; the gap would not be closed via doc updates alone.

**Verification:** Restore executed, integrity and duration checked, report stored, independent reviewer confirmed, and gap closed. Afterward, the team updated runbooks, added a backup specialist, and put restore rehearsals on a recurring cadence to avoid recurrence.

This example illustrates why cycle time must separate active effort from wait time while segmenting workload by skill. Improving readiness may require changing schedules, coverage, and work organization rather than merely assigning another ticket.

## 21. Sample Readiness Gap Record

~~~yaml
readiness_gap:
  id: "GAP-2026-041"
  service: "order-service"
  source: "operational-readiness-review"
  detected_at: "[timestamp with timezone]"
  recorded_at: "[timestamp with timezone]"
  category: "backup-and-restore"
  severity:
    current: "critical"
    history:
      - value: "high"
        changed_at: "[timestamp]"
        reason: "[new impact evidence]"
  statement:
    current_state: "Restore evidence is missing"
    expected_state: "Restore is tested and meets approved recovery objectives"
    impact: "[risk if not resolved]"
  ownership:
    accountable_owner: "[owner]"
    assignee: "[assignee]"
    verifier: "[independent reviewer]"
  lifecycle:
    status: "assigned"
    triaged_at: "[timestamp]"
    assigned_at: "[timestamp]"
    started_at: null
    implemented_at: null
    verified_at: null
    closed_at: null
  waiting:
    - reason: "environment-scheduling"
      started_at: "[timestamp]"
      ended_at: null
  acceptance:
    criteria: "[verification criteria]"
    evidence_reference: "[controlled evidence reference]"
  release_impact:
    release_id: "[release ID]"
    blocker: true
  review:
    next_review_at: "[timestamp]"
~~~

## 22. Sample Operational Workload Snapshot

~~~yaml
operational_workload:
  service: "order-service"
  period:
    start: "[period start]"
    end: "[period end]"
    timezone: "UTC"
  reactive:
    incidents_by_severity:
      critical: "[count]"
      high: "[count]"
      medium: "[count]"
    pages: "[count]"
    support_tickets: "[count]"
    vendor_cases: "[count]"
  planned:
    changes: "[count]"
    maintenance_hours: "[hours]"
    access_and_security_tasks: "[hours]"
  toil:
    recurring_tasks: "[count]"
    manual_hours: "[hours]"
    top_causes:
      - "[recurring task/root cause]"
  improvement:
    gap_actions_opened: "[count]"
    gap_actions_closed: "[count]"
    hours_committed: "[hours]"
    hours_displaced: "[hours]"
  capacity:
    available_hours_by_skill:
      database: "[hours]"
      platform: "[hours]"
      application: "[hours]"
      security: "[hours]"
    verification_queue: "[count]"
  notes:
    assumptions: "[measurement assumptions]"
    data_limitations: "[known limitations]"
~~~

## 23. Sample Gap Cycle-Time Report

~~~yaml
gap_cycle_time_report:
  period: "[report period]"
  filters:
    service: "order-service"
    severity: "critical-and-high"
  measures:
    open_at_start: "[count]"
    new_gaps: "[count]"
    verified_closed: "[count]"
    reopened: "[count]"
    overdue: "[count]"
    median_elapsed_days: "[measured value]"
    p90_elapsed_days: "[measured value]"
    median_active_hours: "[measured value]"
    median_waiting_days: "[measured value]"
    median_verification_days: "[measured value]"
  waiting_reasons:
    - reason: "specialist-availability"
      elapsed_days: "[measured value]"
      gap_count: "[count]"
    - reason: "external-approval"
      elapsed_days: "[measured value]"
      gap_count: "[count]"
  quality:
    first_pass_verification_rate: "[measured rate]"
    reopen_rate: "[measured rate]"
    evidence_completeness: "[measured rate]"
  decision:
    bottleneck: "[evidence-based finding]"
    action: "[capacity/scope/process change]"
    owner: "[decision owner]"
~~~

The templates above describe structure only. Use actual timestamps and measurements; explicitly specify calendar/business time, estimated vs. actual effort, data scope, and measurement limitations. Never include secrets or personal data in records.

## 24. Evidence Required in Operational Readiness Reviews

ORR must verify that gaps are tracked until closure evidence exists, resolution times accurately reflect lifecycle stages, and operational workload does not leave critical risks neglected.

| Topic | Evidence to inspect | Assessment question |
|---|---|---|
| Gap register | ID, statement, category, severity, and owner | Do we know which gaps remain open? |
| Lifecycle timestamps | Detected, triaged, assigned, started, implemented, verified, closed | Can we measure the end-to-end lifecycle? |
| Time decomposition | Active, waiting, verification, and business/calendar time | Is the bottleneck in execution or waiting? |
| Closure quality | Acceptance criteria, evidence, and verifier | Was the gap actually resolved? |
| Backlog health | Age, overdue, reopen, and net change | Are critical gaps piling up or recurring? |
| Operational workload | Incidents, pages, tickets, changes, and vendor cases | How much capacity does operations consume? |
| Toil | Recurring tasks, manual hours, and root causes | Can repetitive work be reduced? |
| Skill capacity | Roster, available hours, and specialist bottlenecks | Is the right capability available at the right time? |
| Waiting reasons | Approvals, vendors, environments, and dependency waits | Which bottlenecks can be cleared? |
| Forecast | Remaining effort, capacity, and release milestones | Can blockers be closed and verified before release? |
| Governance | Priority, escalation, risk acceptance, and decision records | Who has authority to change scope or accept risk? |
| Continuous improvement | Toil reduction, recurrence, and post-incident actions | Does remediation reduce workload/risk long-term? |

### Minimum readiness criteria

Before ORR concludes the gap backlog is manageable, prove that:

- Every gap has a statement, severity, owner, and acceptance criteria.
- Lifecycle timestamps are recorded consistently.
- Elapsed time is separated from active effort and wait time.
- Critical/high gaps have clear deadlines, escalations, and release impact.
- Gaps close only after verification and evidence pass.
- Reopens and rework are recorded.
- Operational workload includes incidents, tickets, changes, vendors, and toil.
- Capacity is segmented by skill and includes unplanned-work buffers.
- Bottlenecks and waiting reasons have actions/owners.
- Forecasts account for verification capacity and potential new gaps.
- Scope/date/risk acceptance decisions have proper authority and evidence.
- Improvement actions have post-deployment outcome measures.

If a critical gap cannot be verified before the release gate, do not use high closed-gap counts or low active effort to declare readiness met. Address the blocker, alter scope, or obtain a valid risk-acceptance decision per policy.

## 25. Common Mistakes

**Measuring only closed gap counts.** Reveals nothing about duration or verification. Measure cycle time and closure quality.

**Equating elapsed time with effort.** Waiting on approvals/vendors is not execution time. Separate active from waiting.

**Stopping the clock when blocked.** Artificially flatters cycle time and hides bottlenecks. Preserve full elapsed time.

**Closing gaps when implementation completes.** Unproven whether criteria pass. Use an awaiting-verification status.

**Lumping all gaps into one backlog.** Critical security gaps mix with minor doc updates. Segment by severity and domain.

**Counting headcount instead of capacity.** Missing skills, permissions, or schedules still create bottlenecks. Calculate by skill and time window.

**Ignoring toil.** Repetitive manual work keeps stealing improvement time. Measure toil hours and causes.

**Using generic velocity to forecast.** Gaps vary in effort and dependencies. Forecast by class of service and skill.

**Optimizing cycle time by picking easy work.** High risks linger. Prioritize by impact and release criticality.

**Not linking incidents to readiness gaps.** The same root cause generates isolated incidents and actions. Link records.

**Using metrics as individual quotas.** Incentivizes premature closure or severity downgrades. Use metrics to improve work systems.

**Failing to measure outcomes post-automation.** Automation can create new errors or shift toil elsewhere. Measure net savings and failure rates.

## 26. Review Exit Checklist

Before ORR confirms gap resolution time and operational workload are under control, check:

- Gaps have IDs, statements, categories, severities, and accountable owners.
- Detected, triaged, assigned, started, implemented, verified, and closed timestamps are clear.
- Calendar time, business time, active effort, and wait time are separated.
- Waiting reasons and handoffs are recorded.
- Acceptance criteria and verifiers are defined prior to closure.
- Evidence is referenced and traceable.
- Backlogs are segmented by severity, age, and domain.
- Reopens, rework, overdue items, and new gaps are tracked.
- Incidents, pages, tickets, changes, vendor cases, and toil are included in workload.
- Effort and capacity are segmented by skill.
- Unplanned work, buffers, and planned-work displacement are observed.
- Bottlenecks have owners and actions.
- Forecasts consider remaining effort, verification, and release deadlines.
- Critical gaps are never closed solely to hit cycle-time targets.
- Decisions on scope, dates, and residual risk have approvers.
- Outcomes after remediation/automation are measured.

Measuring gap resolution time alongside operational workload shows whether readiness is improving at a viable pace or whether backlogs are merely shifting states. When lifecycle timestamps, active effort, wait reasons, closure quality, and skill-segmented workload are viewed together, teams locate real bottlenecks, protect remediation capacity, and prioritize long-term risk reduction. Go-live decisions must rest on verified gaps, remaining capacity, and actual workload—not simply on closed task counts.

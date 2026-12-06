# Scheduling Maintenance and Assigning Task Owners

Production services require recurring maintenance activities such as backup checks, certificate reviews, operating system updates, vulnerability patching, capacity checks, alert verification, restore drills, and resource cleanup. If these activities exist only in the memory of a few team members, they are easily missed, duplicated, or executed at times that cause major impact. A maintenance schedule without clear accountability also does not guarantee that tasks are completed and their results are verified.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, evaluating operational readiness covers ownership, SLI/SLO, system capacity, alerting, runbooks, and incident response. Scheduling maintenance and assigning owners to each task helps sustain necessary controls, coordinate risky changes, and ensure someone is always accountable for tracking until results are confirmed.

This lesson guides you through building a task inventory, classifying by cadence and risk level, creating a maintenance schedule, selecting maintenance windows, defining owner/executor/reviewer/approver roles, handling dependencies and schedule conflicts, preparing notifications, executing and verifying work, managing overdue tasks, and providing evidence for the Operational Readiness Review (ORR).

## 1. Distinguishing Routine Operations and Planned Maintenance

Routine operations encompass activities that maintain the steady state of a service. Some activities run continuously or on a fixed schedule; others require a change window, approval, or coordination with users.

### Routine operation

A routine operation is a recurring task following a standardized procedure that can be performed regularly and has well-understood risk. Examples:

- Checking health dashboards and alert backlogs.
- Reviewing disk, database, queue, and storage capacity.
- Checking the latest backup job results.
- Verifying certificates approaching expiration.
- Reviewing operational tickets and incident follow-ups.
- Checking replication status and consumer lag.
- Reconciling resources against inventory or quotas.
- Checking alert routing and on-call schedules.

Routine tasks still need an owner, cadence, completion criteria, and evidence. “Do it daily” is not an adequate definition for assigning work.

### Planned maintenance

Planned maintenance is an activity scheduled in advance because it may modify the system, cause disruption, consume capacity, or require cross-team coordination. Examples:

- Upgrading the OS, runtime, database engine, or cluster.
- Security patching and kernel changes.
- Rotating certificates, keys, or secrets.
- Upgrading brokers, proxies, service meshes, or agents.
- Storage, network, and load balancer maintenance.
- Failover, restore, or disaster recovery drills.
- Reindexing, partition maintenance, or schema migrations.
- Modifying firewalls, DNS, routing, and policies.

Planned maintenance typically requires a change record, risk assessment, execution window, notifications, a rollback or recovery plan, and post-change verification.

### Distinguishing task, change, and maintenance window

- **Task:** a unit of work with an owner, due date, status, and completion criteria.
- **Change:** a controlled modification to a system, configuration, data, or procedure.
- **Maintenance window:** an approved period for executing an activity with potential service impact.
- **Maintenance event:** a specific execution instance with a schedule, participants, and outcome.

A maintenance event may consist of multiple tasks and changes. Conversely, a periodic backup verification task might not require a maintenance window if it makes no production changes.

## 2. Building the Maintenance Task Inventory

A schedule is only reliable when the organization knows what work needs to be performed. Start from the service inventory, architecture, risk register, incident history, security requirements, and vendors.

### Sources for generating tasks

- Service owners and operational runbooks.
- Vendor maintenance/deprecation notices.
- Security vulnerabilities and patch policies.
- Backup/restore and disaster recovery requirements.
- SLI/SLO, capacity forecasts, and trends.
- Incidents, postmortems, and corrective actions.
- Certificate, key, and secret inventories.
- Cloud/platform lifecycle and end-of-support dates.
- Compliance, audit, and internal policies.
- Licenses, contracts, quotas, and support entitlements.
- Health check results, drift detection, and configuration reviews.

Do not take the list solely from an old schedule. An old schedule may have missed new dependencies or still contain tasks that are no longer needed.

### Common task categories

| Category | Examples | Output evidence |
|---|---|---|
| Availability/health | Checking service health, alerts, and dependencies | Checklist, dashboard snapshot/reference |
| Backup/recovery | Checking backups, sample restores, DR exercises | Backup report, restore evidence |
| Security | Patching, vulnerability reviews, key/certificate rotation | Scan result, change record, audit event |
| Capacity/performance | Reviewing utilization, quotas, queues, and headroom | Capacity report, forecast, action |
| Data/platform | Index maintenance, partitioning, replication checks | Job result, consistency check |
| Network/connectivity | Reviewing DNS, firewalls, routes, and certificate chains | Configuration diff, probe result |
| Release/lifecycle | Upgrading runtimes, OS, databases, and agents | Version inventory, rollout evidence |
| Access/governance | Reviewing permissions, accounts, service identities | Access review, approval record |
| Observability | Testing alerts, dashboards, log/trace pipelines | Alert exercise, telemetry check |
| Documentation | Reviewing runbooks, contacts, and owners | Verification record, document version |

### Maintenance task fields

Each task should include:

- A stable Task ID and an actionable title.
- Applicable service, component, environment, and region.
- Task type and risk tier.
- Cadence or trigger.
- Accountable owner and executor.
- Reviewer/approver if needed.
- Prerequisites and dependencies.
- Estimated duration and maintenance window if applicable.
- Runbook and change reference.
- Acceptance criteria and required evidence.
- Last completed, next due, and status.
- Handling plan when failed or overdue.

### Do not schedule from a task name alone

The name “backup check” is not enough. You must specify which backup to check, the data scope, how integrity is verified, success criteria, the accountable person, and where evidence is stored. If a task only checks that the job ran without verifying restore capability, the result must not be interpreted as proving recoverability.

## 3. Classifying Cadence and Triggers

Cadence should be based on risk, rate of change, and the time within which an issue can be detected. Some tasks follow a fixed schedule; others must be triggered by events.

### Schedule types

- Hourly/daily: frequent checks or automated operational tasks.
- Weekly: reviewing queues, tickets, capacity trends, or operational hygiene.
- Monthly: reviewing permissions, costs, quotas, certificate horizons, or patch status.
- Quarterly: restore/DR exercises, access recertification, or runbook rehearsals.
- Semiannual/annual: strategic, lifecycle, continuity, and vendor dependency reviews.
- Event-driven: after a release, migration, incident, policy change, or vendor notice.
- Threshold-driven: when disk, quota, certificate expiry, or backlog crosses a threshold.

The cadences above are examples only. Formal frequency must follow risk assessments, policy, vendor requirements, and operational evidence.

### Trigger-based maintenance

Do not wait for a scheduled date if an important trigger occurs:

- A certificate falls below its warning lead time.
- A security patch reaches a priority requiring immediate action.
- Database/storage is approaching capacity.
- A backup job fails or a restore test fails.
- A vendor announces end-of-life or a breaking change.
- An incident reveals a control gap.
- SLI/SLO or error budget shows a degrading trend.
- Workload/traffic changes beyond design assumptions.

### Avoiding overly frequent or overly sparse schedules

Schedules that are too frequent increase toil, create unnecessary changes, and consume capacity. Schedules that are too sparse increase vulnerability exposure time or the risk of undetected drift. For each task, document the rationale for the chosen cadence and revisit it when risk or workload changes.

### Recurrence and due dates

Clearly define:

- Recurrence anchor: last completion date or fixed calendar date.
- How to handle due dates falling on holidays.
- Whether early execution is allowed while keeping the original schedule.
- How deferred tasks are handled.
- Whether the task must complete within a specific time window or merely before the deadline.
- Which triggers can create an unscheduled run.

Never silently push out the due date when a task is overdue. Record the original planned date, reason for the change, approver, and risk during the delay period.

## 4. Selecting Appropriate Maintenance Windows

A maintenance window is a time period selected to minimize user impact and ensure sufficient personnel, tools, and recovery conditions are available.

### Selection criteria

- Traffic patterns and peak/off-peak hours.
- Business calendar, financial close cycles, and business deadlines.
- Current SLI/SLO and error budget.
- Status of dependencies and vendor maintenance.
- Availability of primary, backup, and specialist personnel.
- Execution, validation, and rollback duration.
- RTO/RPO and maximum recovery time.
- Customer notification rules and contractual obligations.
- Time zones of users and support teams.

Do not assume “outside business hours” is always lower risk. Batch jobs, reconciliation, or traffic from other regions may peak during those hours.

### Windows with buffers

A window must include:

- Pre-checks and confirmation of starting conditions.
- Execution time.
- Validation time.
- Buffer for retries, rollback, or recovery.
- Post-change observation time.
- Closeout and stakeholder updates.

Do not schedule right up to the end of the window without accounting for rollback time. If a task exceeds the allowed time, there must be a decision to continue, stop, or recover according to approved criteria.

### Time zones and daylight saving

Schedules spanning multiple regions must record time zones clearly, preferably storing timestamps in standard UTC and displaying them in the team’s/recipient’s time zone. For regions with daylight saving time, check for skipped or repeated hours during seasonal transitions.

Do not simply write “02:00 AM Sunday” without a time zone, date, and region. For recurring schedules, record the source time zone to prevent unintended schedule shifts.

### Blackout windows and freezes

Certain periods prohibit changes due to business needs, peak seasons, audits, or major events. Record:

- Freeze scope: all of production or a specific service/region.
- Prohibited change types and allowed exceptions.
- Authority empowered to approve exceptions.
- Start/end timestamps.
- Emergency change process.

A freeze does not mean stopping all mandatory security or recovery activities. Define how critical vulnerabilities and incidents are handled during a freeze.

## 5. Assigning Owners to Each Task

A task may involve multiple people, but there must be a single owner ultimately accountable for the outcome. The owner must track the task from scheduling until evidence is accepted.

### Roles

- **Accountable owner:** accountable for ensuring the task is completed on time, within scope, and meets criteria.
- **Executor/operator:** executes the steps per the runbook and records results.
- **Reviewer/verifier:** checks results, evidence, and post-task system state.
- **Approver:** approves the change/window or risk per policy.
- **Service owner:** holds overall responsibility for the service and priorities.
- **Dependency/vendor owner:** coordinates when the task involves dependent systems.
- **Scheduler/coordinator:** manages the calendar, conflicts, and notifications.

For simple tasks, the owner and executor may be the same person. For high-risk operations, separate the executor from the verifier or approver to maintain independent control.

### Reference RACI

| Activity | Accountable owner | Executor | Reviewer | Approver |
|---|---|---|---|---|
| Periodic backup check | Backup/service owner | Operations | Data/platform reviewer | Per policy |
| Production patching | Service owner | Platform/operations | Technical reviewer | Change authority |
| Certificate rotation | Service/security owner | Platform operator | Application owner | Per risk tier |
| Restore exercise | Service owner | Recovery team | Data owner | Exercise/change approver |
| Access review | System owner | Access administrator | Security reviewer | Access authority |
| Alert testing | Service owner | On-call/SRE | Monitoring owner | Usually not required if rules do not change |

The RACI must designate a single accountable role per task. Do not put too many groups in the Responsible or Accountable column without clarity on who drives the work to completion.

### Owners must be capable of fulfilling their responsibility

Before assigning a task, verify the owner:

- Has the appropriate skills and permissions?
- Has time in their work schedule?
- Has a backup when absent?
- Knows the runbook and success criteria?
- Can engage specialists or vendors?
- Has the authority to stop or escalate when conditions are unsafe?

Do not assign production tasks to someone who is merely a name on a list without the required training or permissions.

## 6. Assigning Backups and Controlling Personal Dependencies

Critical tasks must not depend on a single individual. Backups must have sufficient knowledge, permissions, and evidence of hands-on practice.

### Backup owner

A backup owner takes over when the primary owner is absent, on leave, or unavailable. Define:

- Replacement person/team.
- Scope of autonomous decision-making.
- How to receive tasks and evidence.
- Who to escalate to if the backup is also unavailable.
- Temporary access permissions and how they are revoked.

### Skill coverage

A skills matrix can record:

| Task | Primary owner | Practiced backup | Backup in training |
|---|---|---|---|
| Database patch | DBA owner | Platform DBA | Operations engineer |
| Certificate rotation | Security/platform | SRE backup | Application engineer |
| Restore validation | Data owner | Recovery specialist | Service operator |
| Network change | Network owner | Network on-call | Platform engineer |

Mark a backup as “ready” only when there is recent training or hands-on practice evidence matching the risk level. Merely having read documentation does not automatically prove capability to execute independently.

### Do not share credentials to substitute for personnel

If a backup lacks permissions, use a controlled access provisioning process with MFA, approval, expiration, and audit. Do not share personal accounts or owner tokens to meet the schedule.

## 7. Defining Prerequisites, Dependencies, and Stop Conditions

A maintenance task may depend on many conditions. Scheduling without checking prerequisites makes it easy for executors to start in an unsafe state.

### Prerequisites

- Change is approved.
- Valid backup/snapshot or recovery point is available if needed.
- Version and artifacts are confirmed.
- Access permissions and tools are working.
- Correct runbook version is available.
- Monitoring and alerts are active.
- Owner, executor, reviewer, and escalation contacts are available.
- Vendor or dependency has confirmed the window if needed.
- Sufficient capacity and headroom exist.
- Stakeholders have been notified.

### Dependencies between tasks

For example, before upgrading a database engine, it may be necessary to:

1. Confirm backup and restore point.
2. Check application compatibility.
3. Complete prerequisite schema migrations.
4. Check replica lag and failover readiness.
5. Perform maintenance.
6. Run integrity and application validation.

Do not schedule a task that depends on an unavailable result. The schedule should represent predecessor/successor relationships and the conditions allowing the next step to begin.

### Go/no-go and stop conditions

Before starting, verify:

- Are SLI/SLO in an acceptable state?
- Are there any open incidents or conflicting changes?
- Are dependencies healthy with sufficient capacity?
- Are backup and rollback paths available?
- Are the right people with the right permissions present?
- Is there enough time to complete and recover?

Stop conditions may include rising error rates, replication lag exceeding thresholds, failing health checks, invalid backups, missing approvers, or running out of the maintenance window. Executors must have the authority to stop and escalate without pressure to finish at all costs.

## 8. Managing Schedule Conflicts and Concurrent Changes

Multiple tasks may share a dependency or jointly reduce capacity. Two individually safe changes can create risk when executed concurrently.

### Conflicts to detect

- Two tasks modifying the same database, cluster, or network path.
- Patching and releases occurring simultaneously.
- Backup/restore exercises overlapping with batch jobs or data migrations.
- Vendor maintenance overlapping with internal maintenance.
- Multiple tasks requiring the same specialist or approver.
- Two changes jointly consuming error budget or capacity headroom.
- One task disabling monitoring needed by another task.

### Consolidated schedule

Maintain a central calendar or change schedule system as the source of truth. Each event should include:

- Change/maintenance ID.
- Affected services and resources.
- Start/end time, time zone, and buffer.
- Owner, executor, reviewer, and approver.
- Risk tier and impact.
- Dependencies/conflicts.
- Communication status.
- Go/no-go status and rollback plan.

Do not rely on personal calendars or scattered messages to manage changes with a large blast radius.

### Conflict resolution rules

1. Identify which changes may affect the same failure domain.
2. Prioritize by risk, security deadlines, and business requirements.
3. Separate windows if they cannot run safely in parallel.
4. Ensure sufficient personnel and permissions for each event.
5. Confirm monitoring is not interrupted.
6. Record the decision and approver.

Even if two tasks are truly independent, verify they do not contend for capacity or personnel.

## 9. Estimating Time and Capacity for the Maintenance Schedule

The schedule must reflect execution duration and required resources, not just a start date.

### Time components

- Preparation: preparing artifacts, backups, notifications, and permissions.
- Execution: time to perform the operation.
- Validation: technical and business checks.
- Observation: post-change monitoring.
- Rollback/recovery buffer: reserve time if outcomes do not pass.
- Handoff/closure: updating status and evidence.

### Data-driven estimation

Prefer using results from prior executions, test rehearsals, or verified vendor estimates. Record variance and factors that can extend duration.

Do not use a single average time for critical tasks. Consider high percentiles or adverse scenarios to choose a window with an adequate buffer.

### Human capacity

A window may require:

- Primary executor.
- Independent reviewer.
- Dependency specialist.
- Backup incident commander/on-call.
- Stakeholder communicator.

Do not schedule multiple critical tasks simultaneously if they require the same person. Also account for recovery time after overnight shifts or prolonged maintenance.

### System capacity

Evaluate:

- CPU/memory/storage headroom.
- Database connections and replication capacity.
- Network bandwidth.
- Queue backlog and consumer capacity.
- Vendor/cloud quotas.
- Ability to serve traffic when a node/region is removed from the pool.

For example, a rolling upgrade may reduce available nodes during the window. You must prove remaining capacity can still handle traffic and failure scenarios.

## 10. Approval and Change Control

Not all routine tasks require a CAB or the same approval process. Apply controls commensurate with risk and impact.

### Change classification

- Standard change: recurring, low-risk, pre-approved, with a standardized procedure.
- Normal change: requires impact assessment, scheduling, review, and approval per policy.
- Emergency change: requires urgent action to reduce impact or risk; follows emergency approval and post-implementation review processes.

Specific names and criteria must follow the organization’s change policy.

### Approval contents

- Change objective and scope.
- Impact and dependencies.
- Risk assessment.
- Maintenance window and stakeholder notice.
- Pre-checks and go/no-go conditions.
- Runbook and rollback/recovery.
- Executor, reviewer, and escalation contacts.
- Expected outcome and verification method.

### Separation of duties

For high-risk changes, the requester, executor, and approver should be separated per policy. The executor should not independently confirm their own change is safe when four-eyes control is required.

Approval must be tied to the exact version of the plan. If scope, window, or risk changes significantly, re-evaluation and re-approval are required.

## 11. Stakeholder Notification and Coordination

Maintenance can affect users, dependent teams, customer support, and vendors. Notifications must clearly state the details and any required preparation.

### Notification contents

- Affected service/feature.
- Date, time, time zone, and expected duration.
- Impact level: outage, degraded, intermittent, or no expected impact.
- Affected user groups/regions/tenants.
- Actions users need to take, if any.
- Status update channel.
- Contact or support path.
- How updates will be communicated if the window changes or runs long.

Do not promise “zero downtime” without architectural support and evidence. If exact timing cannot be predicted, state a time range and conditions.

### Internal channels

Notify:

- Service owners and on-call personnel.
- Platform/security/data/network teams.
- Product/business owners.
- Customer support and account teams.
- Relevant vendors or partners.
- Incident/change coordinators.

### Schedule changes

If maintenance is rescheduled, cancelled, or extended:

- Update the source of truth.
- Re-notify groups that received the original notice.
- Record the reason and approver.
- Confirm the new window and dependencies.
- Never leave one calendar showing the old schedule while the ticket has changed.

## 12. Executing Tasks per Runbook and Recording Results

When the window arrives, the executor must confirm the right task, environment, and conditions before taking action.

### Before starting

1. Confirm the task/change ID and window.
2. Check that the owner, executor, reviewer, and approver are present.
3. Confirm scope/resource/version.
4. Run pre-checks and record results.
5. Check backup/recovery paths if needed.
6. Confirm alerts, dashboards, and communication channels are working.
7. Make the go/no-go decision per approved criteria.

### During execution

- Follow the approved runbook.
- Record timestamps, executor, and results for each step.
- Monitor SLI/SLO and dependency metrics.
- Do not expand scope beyond the approval.
- Stop when a stop condition appears.
- Escalate when deviations occur or results are unclear.

### After execution

- Run technical health checks.
- Verify business transactions or data consistency.
- Check alerts, logs, metrics, and traces.
- Verify actual version/config.
- Revoke temporary permissions and clean up resources if needed.
- Record evidence, actual duration, and open issues.
- Reviewer confirms acceptance criteria.
- Close the change/task per workflow.

A task is not considered complete simply because a command returned exit code 0. Verify the final state and appropriate business impact.

## 13. Rollback, Recovery, and Handling Failed Maintenance

Every maintenance activity capable of modifying production must predefine how to stop or recover.

### Rollback/recovery plan

- Rollback trigger and decision authority.
- Target state to restore the system to.
- How to restore configuration/artifacts.
- How to handle irreversible schema/data changes.
- Impact on queues, transactions, and external side effects.
- Required time and RTO/RPO limits.
- Post-rollback validation.
- Communication and escalation.

Not every change has a simple rollback. For data migrations or incompatible changes, roll forward, restore, compensation, or another recovery plan may be required.

### When the window is nearing its end

Predefine:

- Conditions to continue within the window.
- Conditions to stop and recover.
- Who decides when results remain unclear.
- Whether extending the window is allowed and who approves it.
- How to notify if maintenance overruns.

Do not continue merely to “finish on time” when SLIs degrade or safe conditions are lost.

### Recording failures and follow-up

If a task fails:

- Document which steps succeeded/failed.
- Preserve logs, command output, and timeline.
- Assess impact and current state.
- Open a follow-up incident/change if needed.
- Assign owners for corrective actions.
- Update the runbook and schedule if faulty assumptions were discovered.

Do not mark a task as completed when it was only cancelled or rolled back; use an appropriate status such as Failed, Rolled Back, or Rescheduled.

## 14. Managing Status, Overdue Tasks, and Exceptions

The task register must serve as the source of truth for tracking all recurring tasks and scheduled maintenance.

### Reference statuses

- Planned: scheduled, not yet due.
- Ready: prerequisites and participants are ready.
- In Progress: currently executing.
- Completed: finished and meets acceptance criteria.
- Completed with Findings: finished but with issues requiring separate action.
- Failed: did not achieve the required outcome.
- Rolled Back: executed but had to be restored.
- Blocked: cannot start/continue due to a dependency.
- Overdue: past due date without completion.
- Rescheduled: moved with a reason and approval.
- Cancelled: no longer needed, with reason and confirmation.

### Overdue tasks

When a task is overdue:

1. Owner assesses the risk of delay.
2. Identifies impact on security, availability, capacity, or compliance.
3. Selects temporary mitigation if needed.
4. Proposes a new schedule and resources.
5. Escalates per risk tier.
6. Records the risk acceptor and review deadline if execution is not yet possible.

Do not automatically push the due date to the next cycle just to clean up a dashboard. Overdue is a signal that must be explained and managed.

### Exceptions

An exception must include:

- Task/policy being exempted.
- Reason and scope.
- Residual risk.
- Mitigation.
- Approver.
- Expiry/review date.
- Related evidence.

Permanent exceptions must be incorporated into formal policy or design; do not let temporary exceptions persist indefinitely.

## 15. Automating Scheduling and Task Controls

Automation can create recurring tasks, remind owners, check prerequisites, and aggregate evidence. However, automation does not assume responsibility for risk decisions.

### Tasks suitable for automation

- Creating tasks from recurrence rules.
- Reminding owners before due dates.
- Detecting overdue tasks or invalid owners.
- Checking certificate expiry, quota, and capacity thresholds.
- Collecting backup job statuses and scan results.
- Checking links/runbook metadata.
- Creating draft change requests or maintenance calendar entries.
- Aggregating evidence references and completion statuses.

### Automation controls

- Dedicated service identity and least privilege.
- Logs/audits for tasks created, modified, completed, or skipped.
- Idempotency to avoid creating duplicate tasks.
- Bounded retries and error handling.
- Owners can confirm or reject unsuitable tasks.
- Do not automatically mark completed when evidence is missing.
- Changes to recurrence or owners have change history.

### Do not auto-execute high-risk actions solely because the schedule arrived

Automation can prepare, check prerequisites, and execute pre-approved standard tasks. For critical operations or those with hard-to-reverse impact, require approval, go/no-go, and human oversight per policy.

## 16. Monitoring Maintenance Program Effectiveness

The maintenance schedule must be reviewed periodically to determine whether tasks genuinely reduce risk or merely create extra work.

### Operational metrics

- On-time task completion rate.
- Number of overdue tasks by risk tier.
- Percentage of tasks with valid owners and backups.
- Percentage of maintenance completed within the window.
- Percentage of changes failing or requiring rollback.
- Number of incidents occurring during/after maintenance.
- Percentage of tasks requiring rescheduling and reasons.
- Percentage of evidence complete and accepted by reviewers.
- Actual execution duration versus estimate.
- Percentage of repetitive tasks eligible for automation.

### Measure outcomes rather than counting completions alone

A backup job may run on schedule yet fail to restore. A certificate review may be marked complete without checking the chain or client compatibility. A patch may be installed without verifying service health.

Therefore, pair completion metrics with outcomes:

- Restore test success and target RTO/RPO met.
- Reduced vulnerability exposure.
- Sufficient capacity headroom.
- Zero unplanned certificate/secret expirations.
- Alerts and runbooks functioning during exercises.
- Drift or configuration risks resolved.

### Reviewing and improving the schedule

During reviews, ask:

- Which tasks are no longer needed?
- Which tasks are too frequent or too sparse?
- Which tasks are frequently rescheduled and why?
- Which tasks need a new owner or backup?
- Are there recurring dependencies or maintenance conflicts?
- Can any tasks be automated while maintaining controls?
- Have new tasks arisen from incidents or vendor lifecycles?

## 17. Example: Maintenance Schedule for Order Service

Suppose Order Service runs on Kubernetes and uses a managed database, message broker, payment vendor, and certificates for internal endpoints. The team establishes a quarterly schedule covering backup/restore checks, certificate reviews, node patching, queue checks, access reviews, and rollback drills.

### Inventory and assignment

| Task | Frequency/trigger | Owner | Executor/reviewer | Evidence |
|---|---|---|---|---|
| Backup job check | Daily | Data owner | Operations / DBA | Job result and alerts |
| Sample restore | Quarterly | Database owner | Recovery team / reviewer | Restore report, RTO/RPO |
| Certificate expiry review | Weekly | Security owner | Platform / service reviewer | Inventory and expiry report |
| Node patching | Per patch policy | Platform owner | Platform team / SRE | Change record, health checks |
| Queue backlog review | Weekly and threshold-triggered | Service owner | On-call / SRE | Lag, oldest age, action |
| Access review | Quarterly | System owner | IAM admin / security | Approval and access diff |
| Rollback exercise | Before major releases or periodically | Release owner | Release team / operations | Exercise result |

### Selecting windows

The team examines traffic patterns and the batch calendar, avoiding end-of-day reconciliation periods. Node patching is split by pool to preserve capacity. Restore exercises use an isolated environment. Certificate rotation checks client compatibility before changing production.

### Execution and verification

Each task has an appropriate change/reference, pre-checks, owner, backup, and acceptance criteria. If node patching increases queue lag, the executor halts the rollout per the stop condition and coordinates with the service owner. The reviewer verifies health, SLI/SLO, and backlog before closing the task.

This example shows that a maintenance schedule coordinates time, people, dependencies, and system conditions. A date on a calendar alone is not enough to prove readiness.

## 18. Sample Task Record and Maintenance Plan

The YAML example below illustrates fields that can be used in a task register:

~~~yaml
maintenance_task:
  id: "OPS-ORDER-RESTORE-QUARTERLY"
  title: "Order Service database restore drill"
  service: "order-service"
  environment: "staging"
  category: "backup-recovery"
  risk_tier: "high"
  recurrence:
    type: "quarterly"
    anchor: "last_verified_at"
  ownership:
    accountable_owner: "database-service-owner"
    executor_team: "recovery-operations"
    backup_owner: "platform-dba"
    reviewer: "service-reliability-reviewer"
    approver_role: "change-authority"
  schedule:
    next_due: "2027-03-15"
    timezone: "Asia/Ho_Chi_Minh"
    estimated_minutes: 180
    buffer_minutes: 60
  prerequisites:
    - "backup-point-validated"
    - "test-environment-ready"
    - "runbook-approved"
  acceptance:
    - "restore completes within target RTO"
    - "data validation passes"
    - "evidence is attached to task"
  references:
    runbook: "RUNBOOK-ORDER-RESTORE"
    change_template: "CHG-RESTORE-EXERCISE"
  status: "planned"
~~~

Role names, dates, and references are examples. Use time zones and recurrence rules consistent with the organization’s calendar; for critical tasks, clearly define how to proceed if the owner, backup, or prerequisites are unavailable.

## 19. Evidence Required in the Operational Readiness Review

The ORR needs to confirm that necessary tasks have been identified, scheduled, assigned owners, and have a method for verifying outcomes.

| Evidence | What to verify |
|---|---|
| Maintenance inventory | Task list by service, component, and risk tier |
| Recurrence/trigger policy | Cadence, event triggers, due dates, and rationale |
| Maintenance calendar | Windows, time zones, blackouts, dependencies, and conflicts |
| Ownership/RACI | Accountable owner, executor, reviewer, approver, and backup |
| Skill/access evidence | Executors have appropriate skills, permissions, and backups |
| Task/runbook records | Prerequisites, steps, stop conditions, and acceptance criteria |
| Change/approval records | Approvals, risk assessments, and rollback/recovery plans |
| Communication plan | Stakeholders, notices, contacts, and schedule updates |
| Completion/evidence records | Results, reviewers, and actual status |
| Overdue/exception register | Late tasks, risk acceptance, mitigation, and expiry |
| Automation controls | Recurrence, idempotency, audit, and permissions |
| Program metrics | On-time rate, failures, rollbacks, overdue items, and outcomes |

### ORR questions

- Are all critical maintenance tasks fully inventoried?
- Are cadences based on risk, policy, and real triggers?
- Do maintenance windows fit traffic, the business calendar, and dependencies?
- Does each task have one accountable owner and a valid backup?
- Do executors have the appropriate skills, permissions, and runbooks?
- Are prerequisites, go/no-go, and stop conditions clear?
- Does the schedule detect conflicts with releases, vendor maintenance, and other tasks?
- Are approvals, notifications, and rollback/recovery prepared?
- Do results have evidence and reviewer sign-off?
- Do overdue tasks and exceptions have owners, mitigations, and expiry dates?
- Does automation prevent duplicates and avoid auto-closing tasks lacking evidence?

If critical tasks exist only as personal reminders or lack an owner/backup, the ORR must record the gap and require controls to be established before handover.

## 20. Pre-Publication Maintenance Schedule Checklist

Before putting the schedule into operation:

- [ ] Inventory covers services, platforms, dependencies, and vendor lifecycles.
- [ ] Each task has an ID, objective, scope, and risk tier.
- [ ] Recurrence or triggers have a rationale and policy.
- [ ] Due dates, time zones, and holiday handling are defined.
- [ ] Maintenance windows include pre-checks, execution, validation, and recovery buffers.
- [ ] Blackouts/freezes and emergency exceptions are clearly documented.
- [ ] Each task has an appropriate accountable owner, executor, and reviewer/approver.
- [ ] Backup owners and skill/access evidence exist for critical tasks.
- [ ] Prerequisites, dependencies, go/no-go, and stop conditions are defined.
- [ ] Consolidated schedule has been checked for conflicts and resource contention.
- [ ] Estimates account for both human and system capacity.
- [ ] Change records, approvals, and rollback/recovery plans are ready.
- [ ] Stakeholders and vendors are notified as required.
- [ ] Runbooks are versioned and verified.
- [ ] Completion evidence and acceptance criteria are defined.
- [ ] Overdue items, reschedules, and exceptions have workflows and escalation.
- [ ] Automation has appropriate audit, idempotency, and permissions.
- [ ] ORR has inventory, calendar, ownership, and evidence.

## Conclusion

An effective maintenance schedule begins with a task inventory that has clear scope and criteria. Cadences must be driven by risk and triggers; maintenance windows must align with traffic, the business calendar, dependencies, and recovery capability; and each task needs one accountable owner, a capable executor, and a reviewer verifying outcomes.

When schedules, change records, runbooks, owners, backups, approvals, and evidence are linked, the organization can detect overdue tasks, avoid conflicts, and prove that operational controls are executed consistently. The ORR should rely on inventory, calendars, RACI, task records, and verification results to confirm the service can be handed over with clear operational accountability.

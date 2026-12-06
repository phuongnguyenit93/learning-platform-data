# Confirming the Change Window and Decision-Makers

A deployment plan may be technically ready and still not cleared to start. The scheduled execution time might collide with peak traffic, accounting cutoffs, a dependent service's maintenance schedule, or hours without appropriate on-call coverage. Decision-makers might also be unclear. Starting before these conditions are aligned can force the team to halt mid-flight or leave them without anyone authorized to decide whether to continue, narrow scope, or recover.

A **change window** is an agreed time period for executing a change under defined operational conditions. A **decision-maker** is an individual or role authorized to approve starting, continuing, pausing, or ending a change under organizational policy. Both must be confirmed before deployment so the team knows when action is permitted and who holds authority if conditions shift.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, confirming the change window and decision authority is part of pre-deployment checks. It connects the technical plan with operational schedules, stakeholder readiness, and incident accountability if a rollout deviates from expectations.

## 1. What Is a Change Window?

A change window is a dedicated time interval reserved for carrying out an activity that may affect systems, data, or users. This period typically defines:

- Earliest start time and latest end time.
- Applicable time zone and how timestamps are interpreted.
- Which services, environments, regions, or user segments are affected.
- Permitted steps within that window.
- Buffer time for verification and recovery.
- Implementers, observers, and decision-makers.
- Conditions for starting, continuing, halting, or extending the window.

A change window is not just a calendar invite. It is an operational boundary: the team must finish work within the allotted interval or reach a clear decision to pause, recover, or request an extension.

For example, a team might reserve 90 minutes in the evening, when traffic is lower, to deploy a new version of the orders service. Within this window, they update workloads, check readiness, run smoke tests, shift traffic incrementally, and monitor metrics. The plan must also reserve enough time to revert to the previous artifact if errors breach thresholds.

## 2. Why Confirm the Window Before Deployment?

Deployment timing affects both the probability of an incident and the ability to handle one. The identical change can carry very different operational risk depending on when it runs.

Common factors include:

- **User traffic:** deploying during peak hours increases the number of impacted users if a rollout introduces defects.
- **Scheduled business operations:** systems may have billing closes, payroll runs, payment reconciliations, data imports, or critical batch jobs.
- **External dependencies:** third-party providers may have maintenance windows or limited support hours.
- **Staffing readiness:** you need people who understand the system, hold authority to stop the rollout, and can troubleshoot databases or networking.
- **Recovery feasibility:** a change requiring data synchronization or rollback needs enough time inside the window.
- **Cross-team coordination:** multiple services may need coordinated sequential or simultaneous updates.
- **Governance requirements:** environments may enforce change freeze calendars or specific approval rules.

A window chosen purely for low traffic can still be unsuitable if no DBA, service owner, or vendor support is available then. Conversely, an hour with full staffing may still be unsuitable if it overlaps a critical business processing cycle.

## 3. Selecting a Change Window Based on Impact

Timing selection should start from change type and blast radius.

### Factors to Evaluate

1. **Service criticality:** services with strict SLAs/SLOs or critical transactions demand matching timing and monitoring rigor.
2. **Traffic patterns:** identify peak hours, troughs, day-of-week trends, and seasonal spikes.
3. **Business schedules:** check batches, period closes, reconciliations, data syncs, campaigns, or major events.
4. **Dependency maintenance:** check databases, brokers, cloud platforms, DNS, payment gateways, and relevant vendors.
5. **Capacity during rollout:** confirm remaining capacity while instances are replaced or drained from load balancers.
6. **Verification time:** allow enough time for health checks, smoke tests, business checks, and post-change observation.
7. **Recovery time:** estimate how long it takes to stop rollout, revert traffic, and restore application or config state.
8. **Support coverage:** confirm on-call engineers and decision-makers are available throughout the entire window.

Do not size a window based solely on expected deployment execution time. Updating a Deployment might take 10 minutes, while verifying transactions, watching latency, and deciding to expand could require another 30–45 minutes. If rollback might be needed, the window must cover executing and verifying recovery.

### Windows by Impact Level

| Change type | Typical window characteristics |
|---|---|
| Small, narrow-scope change | May use normal operating hours if the workflow is pre-approved and monitored |
| Updating a high-traffic service | Choose timing aligned with traffic patterns, staffed on-call, and observation time |
| Migrations or data changes | Account for execution duration, locking, sync time, backups, and recovery paths |
| Infrastructure or shared service changes | Coordinate schedules across consumers, dependency owners, and platform teams |
| Security-sensitive or critical-transaction changes | Requires a window confirmed by accountable stakeholders and heightened monitoring |

These are guidelines. Organizational policy and service requirements dictate exact schedules.

## 4. Distinguishing Change Windows, Maintenance Windows, and Freeze Periods

These terms are related, not interchangeable.

- **Change window:** a time slot authorized to execute a specific change or defined set of changes.
- **Maintenance window:** a period reserved for system maintenance, such as upgrades, patching, hardware swaps, or routine operations.
- **Change freeze period:** a period during which the organization restricts or prohibits standard changes, commonly before major business events or during high-stability periods.

A change window can sit inside a maintenance window. A standard change window may be prohibited during a freeze period unless the change qualifies under an organization-defined exception or emergency process.

Do not treat the existence of a maintenance window as automatic blanket authorization for any change. Changes still require defined scope, implementers, risk assessment, and proper authorization.

## 5. Checking Schedules Before Locking Time

Before confirming a window, cross-check schedules that could conflict or interfere:

- Deployment schedules of other teams.
- Platform and database maintenance schedules.
- Batch, ETL, backup, and reconciliation job schedules.
- Release schedules of dependent services.
- Campaigns or high-traffic business events.
- On-call rotations and PTO of required participants.
- Change freeze calendars and regional holidays in served markets.

If a service spans time zones, state times with explicit named time zones and include UTC when coordinating across regions. Never write "22:00" without specifying which region's clock applies.

Example:

~~~text
Change window:
2026-12-10 22:00–23:30 Asia/Ho_Chi_Minh
2026-12-10 15:00–16:30 UTC
~~~

When schedules shift due to incidents or business events, update the shared source of truth. Scattered chat messages or verbal confirmations make it hard for later on-call responders to tell when deployment is permitted.

## 6. Identifying Decision-Makers

A plan must specify who holds decision authority at each stage. Multiple roles may participate, yet authority must remain unambiguous so people do not assume someone else is making the call.

Decisions that typically need explicit assignment:

- **Go/no-go authorization:** confirm pre-deployment checks passed and the window remains valid.
- **Progression approval:** decide to expand rollout after canary or initial steps meet criteria.
- **Pause:** halt traffic shifting or subsequent steps upon abnormal signals.
- **Recovery:** trigger rollback or roll-forward per plan.
- **Window extension:** allow work past the initial end time when policy and operational conditions permit.
- **Change closure:** confirm deployment finished and post-release criteria passed.

Decision-makers may be a change approver, service owner, incident commander, or delegated authority per process. Specific roles depend on change type and organizational policy.

### The Proposer Is Not Automatically the Approver

The person authoring a plan understands the change best, yet may lack authority to accept service-wide risk. Decision-makers need both sufficient context and appropriate authority. High-risk changes require input from data, security, or platform owners corresponding to impact scope.

## 7. Distinguishing Execution, Consultation, and Decision Roles

A RACI matrix clarifies who executes (Responsible), who holds final accountability (Accountable), who is consulted (Consulted), and who is informed (Informed).

Illustrative example:

| Activity | Change owner | Service owner | Operations/on-call | DBA/Data owner | Security | Change approver |
|---|---|---|---|---|---|---|
| Prepare plan | R | A | C | C if data-related | C if security-related | I |
| Select window | R | A | C | C if migrating | C if required | C |
| Approve change | R | C | I | C if data-related | C if security-related | A |
| Readiness check | R | A | R | R if data-related | R if security-related | I |
| Go/no-go decision | C | A or delegate | C | C | C | I |
| Execute rollout | R | A | R | R for data steps | C | I |
| Halt or rollback | R | A or authorized on-call | R | C/R if data-impacted | C/R if security incident | I |
| Confirm completion | R | A | C | C | C | I |

This RACI is illustrative only. Every organization must designate one person or role as Accountable per decision. Avoid assigning two roles as Accountable for the same decision if it blurs authority.

In particular, on-call operators must know whether they are empowered to halt a rollout immediately when safety thresholds breach, or must contact a change approver first. Waiting for approval while errors spread significantly increases recovery time. Policy should authorize protective action within delegated bounds and record the decision afterward.

## 8. Confirming Participant Availability

A name written in a plan does not guarantee that person is actually available. Before the change window, confirm:

- Implementers can participate from start through completion or explicit handoff.
- On-call responders can monitor dashboards, alerts, and logs.
- Decision-makers are present or have an authorized backup.
- DBA/data owners are available if migrations or data steps occur.
- Security is available if credentials, permissions, or policies change.
- Dependent teams or vendors have active support channels during the window.
- Incident communication channels work and required participants have access.

If a key participant becomes unavailable, appoint a backup with sufficient authority and familiarity with the plan. Any last-minute change in decision-maker must be recorded so everyone knows who holds authority.

Do not schedule a change needing a DBA when the DBA is only available at the start of the window while a migration could run until the end. Support coverage must span execution, verification, and projected recovery.

## 9. Go/No-Go Check Before Starting

Immediately prior to execution, hold a brief verification check against live conditions. Prior approval does not replace a go/no-go check if circumstances have changed.

Typical items to confirm:

1. The window is still active with no new freeze or higher-priority incident.
2. Artifact, digest, configuration, and migrations match approved contents.
3. Mandatory tests and security checks passed.
4. Required backups or recovery points are ready and accessible.
5. Critical dependencies are healthy.
6. Capacity suffices for the planned rollout.
7. Dashboards, logs, alerts, and health checks are working.
8. Implementers, on-call responders, and decision-makers confirmed attendance.
9. Halt, rollback, or roll-forward plans are clearly understood.
10. No other concurrent change introduces conflict or elevated risk.

Record the outcome as **GO** or **NO-GO**, along with timestamp, decision-maker, and rationale. If any critical condition fails, remediate or reschedule the window per policy.

### GO Is Not a Guarantee of Success

GO confirms only that prerequisites are met to begin according to plan at check time. During rollout, decisions to continue, pause, or recover still depend on live signals and agreed criteria.

## 10. Decision Authority Across Rollout Stages

A deployment has multiple decision points, not just one pre-start approval.

| Stage | Question | Decision-maker to designate |
|---|---|---|
| Pre-deployment | Are we cleared to start in this window? | Change approver or authorized delegate |
| Post-canary | Are signals healthy enough to expand? | Service owner/rollout owner per policy |
| On alert | Should we halt or throttle back traffic? | Authorized on-call and incident commander |
| When recovery is needed | Should we trigger rollback/roll-forward? | Designated decision-maker per plan, with defined emergency authority |
| At window end | Continue, extend, or halt? | Authority empowered to approve extensions |
| Post-verification | Can we close the change? | Service owner or change owner per workflow |

Document decision points in the plan prior to deployment. For instance, after shifting 5% of traffic to the new version, expand to 25% only if error rate, latency, and successful transactions remain within thresholds across the agreed observation window.

If a metric breaches stop thresholds, the empowered operator must be able to halt the rollout immediately. Stopping must not wait for the end of the window or a fresh approval meeting.

## 11. When to Reschedule or Cancel a Window

A scheduled window loses validity if conditions change. Consider rescheduling or canceling when:

- The service has an active incident or degraded operational metrics.
- Another emergency change consumes resources or raises risk.
- A critical dependency is under maintenance or unstable.
- Required decision-makers or on-call responders cannot attend.
- Artifacts, configuration, or migrations differ from approved contents.
- Mandatory tests fail or unresolved critical defects exist.
- Backups, recovery tools, or deployment tooling are unavailable.
- Remaining time is insufficient for rollout, verification, and recovery.
- A new freeze period or business conflict arises.

Notify stakeholders when rescheduling, update the official calendar, and state the reason. Never silently start at a different time, as that invalidates approvals and risks catching on-call staff unprepared.

## 12. Handling Rollouts Running Past the Window

Some changes take longer than planned. Approaching window end, evaluate current state:

- Has the rollout finished?
- Is the new version serving traffic?
- Are requests or migrations actively in flight?
- Is pausing in the current state safe?
- How much time is needed to finish verification or recover?
- Can the decision-maker approve an extension?
- Do other schedules or business activities begin immediately after the window?

Never automatically extend a window simply because execution already started. Extensions require decision-maker approval, justification, a new duration, and confirmation that staffing and dependencies remain available.

If no extension is granted, execute the predefined fallback: pause in a safe state, revert to the prior version, or complete an agreed safe stopping milestone. For non-interruptible migrations, the pre-deployment plan must explicitly define safe checkpoints and buffer time.

## 13. Example: Confirming a Window for Payment Service Deployment

Suppose a team prepares to deploy a new version of the payment service. The change includes a new image, an endpoint configuration update, and a migration adding a transaction status field.

Before locking the window, the team must:

- Check peak transaction hours and reconciliation periods.
- Confirm the payment provider has no overlapping maintenance window.
- Verify the database and broker are healthy.
- Estimate time for migration, rollout, transaction checks, and monitoring.
- Reserve buffer time for shifting traffic back to the old version.
- Confirm DBA, service owner, operations, and security availability.
- Assign who decides GO, canary expansion, rollout halt, and recovery trigger.

Illustrative window record:

| Attribute | Illustrative value |
|---|---|
| Change | New Payments API version and compatible migration |
| Window | 22:00–23:30, time zone Asia/Ho_Chi_Minh |
| Scope | One production cluster, canary before full expansion |
| Change owner | Deployment coordinator |
| GO/NO-GO decision | Service owner or designated change approver |
| On-call | Operations/on-call |
| Data consultation | DBA/data owner |
| Security consultation | Security if endpoints/credentials change |
| Stop criteria | Transaction errors, readiness, latency, or data discrepancy exceeding thresholds |
| Recovery plan | Halt rollout, shift traffic back to stable version; handle migration per data plan |

Before start time, the decision-maker confirms GO after checking artifact digest, migration, dependency health, backups, dashboards, and staff readiness. After canary runs, the service owner reviews metrics to authorize expansion. If failed transactions exceed thresholds, on-call exercises delegated authority to halt rollout and notifies the recovery decision-maker.

~~~mermaid
flowchart TD
    A["Propose deployment schedule"] --> B["Cross-check traffic, business calendar, and freezes"]
    B --> C["Confirm dependencies and on-call staffing"]
    C --> D["Designate decision-makers"]
    D --> E["Check go/no-go criteria"]
    E --> F{"GO?"}
    F -->|No| G["Reschedule or address missing criteria"]
    G --> A
    F -->|Yes| H["Start rollout within window"]
    H --> I["Monitor canary and metrics"]
    I --> J{"Thresholds met to proceed?"}
    J -->|Yes| K["Expand and verify"]
    J -->|No| L["Halt or recover per delegated authority"]
    K --> M["Close change and document"]
    L --> M
~~~

This example illustrates why timing and decision authority must be designed together. Having a window without authorized decision-makers slows response; having decision-makers without buffer time or support staff still produces poor operational conditions.

## 14. Recording Decisions and Audit Trails

All major decisions should be logged in the change management system or deployment record. Minimum fields include:

- Change ID or link to the deployment request.
- Scope and impacted environments.
- Start time, end time, time zone, and schedule revision.
- Proposer, implementer, and decision-maker.
- Any backup or delegated authority.
- GO/NO-GO outcome and rationale.
- Decisions to proceed, pause, extend, or recover.
- Timestamp and actor for each decision.
- Artifact digest, config revision, and associated migrations.
- Verification results and change closure timestamp.

Records should allow someone else to understand what was authorized and who took responsibility for each call. If schedules change, preserve change history rather than overwriting old timestamps.

Never log secrets, tokens, or credential values in change records. Reference secret names and secret versions for traceability without exposing contents.

## 15. Common Misconceptions

**"Being on the calendar means we are cleared to deploy."** A calendar entry only reserves time. Teams still need approvals, go/no-go verification, and live readiness.

**"The change requester automatically holds GO authority."** The proposer may lack authority to accept service risk. Decision authority must be explicitly assigned.

**"We can deploy anything anytime inside a maintenance window."** A maintenance window reserves maintenance time. Specific changes still need defined scope and workflow approval.

**"Once GO is given, we have to push to completion."** GO authorizes starting only. Teams must still stop if safety conditions stop holding.

**"On-call only observes and cannot stop."** Where policy grants emergency stop authority to protect the service, on-call must act immediately on threshold breaches and log the decision.

**"Time is up, but we are almost done so keep going."** Extensions require authorized approval plus confirmation that staffing, dependencies, subsequent schedules, and recovery time remain intact.

**"Rollback is solely the deployer's decision."** Recovery authority must be predefined. On-call may hold emergency stop authority; final recovery decisions must follow policy and assigned scope.

## 16. Window and Decision-Maker Confirmation Checklist

Before deploying, confirm:

- Does the window specify clear start time, end time, and time zone?
- Does the window allow enough time for rollout, testing, observation, and recovery?
- Have business schedules, peak traffic, backups, batches, and dependency maintenance been checked?
- Are there any freeze periods or conflicting changes?
- Have implementers, on-call staff, and required specialists confirmed availability?
- Is the GO/NO-GO decision-maker designated and present, or represented by a backup?
- Who holds authority to halt rollout, expand canary, trigger rollback, and extend the window?
- Are stop thresholds and continuation criteria agreed?
- Are communication channels and dashboard/runbook links ready?
- Is the approval record bound to the exact artifact, configuration, and change scope?

Right before start, re-verify time-sensitive conditions. Afterward, record actual timestamps, decision-makers, outcomes, and any deviations from plan.

## 17. Connecting Change Windows to Pre-Deployment Checks

Change windows define operational timing and conditions; decision authority defines who can authorize or stop activity. Together, they complement technical checks such as artifacts, configuration, backups, dependencies, readiness, and rollback plans.

During planning, align both timing and authority upfront. Before start, re-verify live conditions and record GO/NO-GO. During rollout, designated decision-makers monitor thresholds and decide whether to proceed or stop. If the window ceases to fit, request an extension or move to a safe state as planned.

This discipline ensures every deployment has clear accountability, ample time to verify and recover, and far less risk of rushed decisions while a service is under impact.

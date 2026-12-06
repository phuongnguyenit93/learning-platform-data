# Sequencing the Cutover with Timelines and Executors

Bringing a service into production is a chain of dependent activities: preparing infrastructure, verifying configuration, migrating data or shifting traffic, validating business journeys, monitoring metrics, and handing over to the operations team. If there is only a single "go-live" milestone without a sequence of operations, executors, start conditions, and completion criteria, teams may execute their own tasks correctly but in the wrong order, or wait on each other without knowing who holds decision authority.

A cutover plan turns a release decision into a coordinated execution schedule. The plan must specify scope, cutover strategy, timelines, accountable owners, dependencies, required evidence, go/no-go conditions, stop or rollback procedures, and how support is maintained after traffic shifts. Timelines must tie directly to actions and verification results; a schedule line reading "database migration – 10:00" is insufficient without stating who runs it, what the start conditions are, and who verifies data after migration.

Within the `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS` module, the go-live plan connects readiness domains—such as ownership, SLI/SLO, capacity, monitoring, runbooks, backup/restore, security, vendor support, and incident response—into a concrete operational decision. The plan must be clear enough for a coordinator to track progress, detect deviations, stop at the right moment, and hand the service over to the team accountable for production.

## 1. Objectives and Principles of a Cutover Plan

A sound cutover plan must achieve the following objectives:

- Transition from the current state to the target state in a controlled sequence.
- Minimize disruption time and limit blast radius.
- Protect data integrity and prevent duplicate side effects.
- Clearly define who executes, who approves, who verifies, and who communicates.
- Establish objective criteria to proceed, pause, rollback, or switch to contingency.
- Ensure monitoring and on-call are ready before traffic or workloads move to the new system.
- Maintain communication across engineering, support, business, vendors, and users.
- Collect sufficient evidence to prove each gate has been met.
- Hand over ownership, documentation, open actions, and the hypercare schedule after go-live.

Principles to uphold:

**A single shared timeline:** All teams use the same milestones, timezone, and source of updates. Never allow different teams to maintain separate schedule sheets.

**A single cutover coordinator:** The Cutover Lead tracks the entire sequence, dependencies, timings, and decisions. The coordinator does not necessarily perform technical operations themselves.

**One owner per task:** Each step has an accountable person/role, an executor, and a verifier where needed. Never assign a task row to a generic "team" without a named point of contact.

**Gates before high-risk actions:** Any step with major side effects starts only after preconditions and approvals are met.

**Evidence before state transitions:** Do not mark a task done simply because a command ran; expected results and verification are required.

**Defined stop points and fallback paths:** Rollback, abort, or contingency plans must be designed before cutover begins, with clear triggers and authority.

**Post-cutover ownership:** The operations team accepts the service, dashboards, alerts, runbooks, vendor contacts, and open actions before the project closes.

## 2. Distinguishing Deployment, Release, Migration, and Cutover

These activities are related but not synonymous.

- **Deployment:** Delivering artifacts or configuration to the target environment.
- **Release:** Making a capability or version available to users, potentially via feature flags or routing.
- **Migration:** Moving data, workloads, accounts, endpoints, or ownership from the legacy system to the new system.
- **Cutover:** The point in time and sequence of operations that switch primary operations to the target state.
- **Go-live:** The service begins serving production within the approved scope.
- **Hypercare:** The heightened support period immediately following go-live.
- **Handover:** Transitioning ongoing operational responsibility to the service/on-call owner.

Deployment may complete days before cutover. Release may be enabled per tenant after infrastructure is ready. Data migration may run first, followed later by traffic shifting. The plan must explicitly show the relationships among these activities.

## 3. Choosing a Cutover Strategy

The strategy determines how risk, time, complexity, and rollback capability are distributed.

| Strategy | How It Works | Suitable When | Risks to Control |
|---|---|---|---|
| Big bang | Switch all traffic/workloads at a single point in time | Small scope, acceptable downtime, simple procedure | Large blast radius, difficult rollback |
| Phased rollout | Shift by feature group, tenant, region, or traffic percentage | Can be partitioned and observed incrementally | Mixed state, requires version compatibility |
| Canary | Shift a small portion of traffic first, then increase gradually | Strong telemetry and flexible routing capabilities | Initial traffic sample may not be representative |
| Blue-green | Maintain two environments and switch traffic between them | Sufficient capacity and equivalent environments | Double cost, data on both sides must stay synchronized |
| Rolling migration | Replace instances/nodes/workers sequentially | Multi-replica systems supporting compatibility | Version mix, capacity, and schema compatibility |
| Shadow traffic | Send mirrored requests for observation without business side effects | Need to compare behavior before live cutover | Data leakage, increased load, side effects if not isolated |
| Parallel run | Both systems process in parallel under control and reconcile results | Need to verify correctness or transition business processes | Duplicate processing and complex reconciliation |

### Strategy Selection Criteria

- Maximum acceptable downtime.
- RTO/RPO and data consistency requirements.
- Schema/API compatibility between old and new versions.
- Ability to route traffic by tenant, region, or percentage.
- Spare capacity to run in parallel.
- Data synchronization and duplicate-prevention mechanisms.
- Ability to roll back within the allotted window.
- Observability and ability to isolate errors by cohort/version.
- Contracts, vendor windows, maintenance windows, and business calendars.
- Ability to support users during the transitional state.

Do not choose canary solely because it is popular if cohorts cannot be separated or metrics lack sensitivity to detect errors. Do not choose blue-green if the database migration is incompatible with two versions running concurrently.

## 4. Defining Scope and Target State

Before building the timeline, define precisely what will change.

### Technical Scope

- Services, components, APIs, workers, and scheduled jobs.
- Environments, regions, zones, clusters, and accounts.
- Databases, schemas, storage, queues, and caches.
- DNS, certificates, firewalls, ingress, load balancers, and routing.
- Identities, service accounts, secrets, and permissions.
- Monitoring, alerts, dashboards, and incident integrations.
- Vendors/APIs/SDKs and external dependencies.
- Deployment artifacts, configuration, and feature flags.

### Business Scope

- Users, tenants, customer segments, or business units.
- Features enabled and features kept disabled.
- Transactions, data, or processes being transitioned.
- Support channels and user notifications.
- Downtime or degraded-mode windows.
- User actions to avoid during cutover.

### Target State

Describe the state to achieve after each phase, for example:

- Traffic for the first cohort is routed to the new version.
- Database schema and application version are compatible.
- Background workers process the correct queues without creating duplicate side effects.
- SLIs/SLOs and alerts are collected for the new service.
- Support and on-call receive incidents properly.
- Post-migration data meets reconciliation criteria.
- The service owner accepts ownership and open risks.

A target state can have multiple conditions. Turn each condition into a task or verification item in the plan.

## 5. Defining Timelines and Timezones

The timeline needs a standard reference clock, typically the coordinating team's local time or UTC. For multi-region teams, store timestamps with timezone offsets and display timezones clearly in meeting schedules.

### Fields of a Timeline Milestone

| Field | Description |
|---|---|
| Task ID | Unique identifier |
| Start time | Planned start timestamp |
| Duration | Estimated duration |
| Deadline/end time | Planned completion timestamp |
| Timezone | Applicable timezone |
| Owner | Accountable person |
| Executor | Person performing the task |
| Verifier/approver | Person verifying or approving |
| Predecessor | Task that must complete beforehand |
| Preconditions | Conditions that must be met |
| Expected result | Anticipated outcome |
| Evidence | Link to logs, tests, reports, or approvals |
| Status | Planned, ready, in progress, blocked, done, failed |
| Decision gate | Associated gate |
| Contingency | Action if the task fails or is delayed |

### Planned Time vs. Actual Time

Record both planned start/end and actual start/end. Schedule drift can cause downstream steps to miss their windows, especially when involving vendors, DNS propagation, data copies, or approvals. When a task slips, the Cutover Lead re-evaluates the critical path and decides whether to hold the schedule, reduce scope, move the window, or abort.

Do not automatically compress all remaining tasks into a new slot. Account for dependencies, verification time, and safety margins.

### Buffers

Build buffers into high-uncertainty steps:

- Data migration and reconciliation.
- Vendor support windows.
- DNS/certificate propagation.
- Cache warm-up.
- Replica scale-up.
- Approvals and access provisioning.
- Business validation.
- Rollback/restore.

A buffer is not idle time; it protects subsequent steps from minor deviations. Do not consume buffers to expand scope without a risk assessment.

## 6. Identifying the Critical Path and Dependencies

The critical path is the chain of tasks that determines the earliest possible completion time for the cutover. A task does not have to be long to sit on the critical path if downstream steps must wait for it.

Example chain:

1. Procurement confirms support entitlement.
2. Vendor enables production account permissions.
3. Security approves the network path.
4. Platform deploys the new endpoint.
5. Data team completes migration.
6. Application team runs smoke tests.
7. Business owner validates transactions.
8. Cutover Lead authorizes traffic increase.
9. Operations accepts handover.

### Dependency Classification

- **Technical:** services, databases, networks, identities, certificates, storage.
- **Data:** exports, copies, schemas, consistency, reconciliation.
- **Security/access:** approvals, roles, secrets, firewalls, keys.
- **Vendor:** entitlements, maintenance windows, support engineers, quotas.
- **People:** SMEs, approvers, on-call, business validators.
- **Process:** change approvals, CAB, release freezes, communications.
- **External calendar:** trading hours, holidays, settlement or partner windows.

### Dependency Management

Each dependency needs an owner, due date, status, and fallback if delayed. If a dependency misses its deadline, the Cutover Lead must know which tasks are impacted and which parts can safely continue.

Do not mark a task ready simply because a dependency owner says "it will be done." Require evidence or confirmation commensurate with the risk level.

## 7. Roles and Responsibilities in Cutover

A typical model:

| Role | Responsibilities |
|---|---|
| Executive/business sponsor | Prioritization decisions, risk acceptance within authority, and resource support |
| Cutover Lead | Coordinates timeline, gates, status, dependencies, and proceed/stop decisions within authority |
| Release Manager | Manages artifacts, versions, release notes, and deployment sequence |
| Service Owner | Accountable for service readiness and operational outcomes |
| Technical Lead | Coordinates technical operations and technical verification |
| Database/Data Lead | Migration, backups, consistency, and reconciliation |
| Platform/Network Lead | Infrastructure, routing, DNS, capacity, and connectivity |
| Security/IAM Lead | Permissions, secrets, certificates, and security validation |
| QA/Test Lead | Smoke, regression, synthetic, and business validation |
| Business Owner/SME | Validates business workflows and business data |
| SRE/Operations | Monitoring, SLI/SLO, alerting, incident response, and handover |
| Support/Communications Lead | Notifications, support readiness, and customer updates |
| Vendor Coordinator | Provider liaison, case IDs, and escalation |
| Scribe | Records timeline, decisions, evidence, and actions |

### RACI

R = Responsible, A = Accountable, C = Consulted, I = Informed.

| Activity | Cutover Lead | Service Owner | Technical Lead | Data Lead | Ops/SRE | Business | Security |
|---|---|---|---|---|---|---|---|
| Plan approval | R | A | C | C | C | C | C |
| Readiness confirmation | C | A | R | C | R | C | C |
| Backup/data migration | C | A | C | R | C | I | I |
| Deploy and routing | C | A | R | C | C | I | C |
| Security/access gate | I | C | C | I | C | I | A/R |
| Business validation | C | A | C | C | I | R | I |
| Go/no-go recommendation | R | A | C | C | C | C | C |
| Incident/rollback execution | C | A | R | R | R | I | C |
| Handover | R | A | C | C | R | I | C |

Tailor the RACI to your organization. Each activity should have one clear accountable owner. The Cutover Lead has authority to coordinate and execute decisions under the approved mandate; they do not implicitly hold authority to accept executive or security risks.

### Backup Roles

For critical tasks, document a backup person in case the primary is unavailable. Verify they hold the permissions, information, and availability to participate within the exact cutover window.

## 8. Designing Milestones and Decision Gates

A milestone marks an important outcome; a gate is a criteria-based decision point. Completing a work milestone is not necessarily a gate.

Reference gates:

| Gate | Timing | Key Criteria | Decision |
|---|---|---|---|
| G0 – Plan approved | Before the cutover window | Scope, strategy, timeline, owners, rollback, and communications approved | Authorize preparation |
| G1 – Readiness confirmed | Before production changes | Critical readiness evidence, access, monitoring, support, and vendors ready | Authorize start |
| G2 – Pre-cutover checks | Before side-effecting operations | Backups, baseline, dependencies, capacity, and freeze conditions met | Authorize execution |
| G3 – Migration/deployment complete | After deployment or data migration | Tasks completed, technical verification passed | Authorize smoke/business tests |
| G4 – Traffic switch approval | Before routing traffic | Data consistency, health, SLIs, and business validation passed | Authorize traffic switch/increase |
| G5 – Stabilization | After traffic shift | SLIs/SLOs stable over observation window, no stop triggers | Continue rollout or hold scope |
| G6 – Handover accepted | End of hypercare per criteria | Runbooks, dashboards, ownership, open risks, and support accepted | Close cutover project |

### Every Gate Must Have a Decision Maker

Each gate requires:
- Evidence provider.
- Reviewer.
- Authorized decision maker.
- Pass/fail criteria.
- Defer/hold conditions.
- Decision timestamp.
- Decision log and evidence links.

Never let a go/no-go decision become a casual "does everyone agree?" on the bridge. The Cutover Lead synthesizes facts and recommendations; the appropriate authority makes the decision.

## 9. Defining Go/No-Go Criteria

Criteria must be specific and measurable, tied to service tier, SLOs, RTO/RPO, and risk tolerance.

### Go Conditions May Include

- No unresolved or unaccepted Critical gaps.
- Backup/restore and rollback capabilities meet requirements.
- Deployment artifacts and configurations match exact versions/checksums.
- Schemas/APIs are compatible with transitional states.
- Monitoring, alerts, and on-call routing are operational.
- SLI/SLO baselines and dashboards are observable.
- Capacity is sufficient for expected traffic and surges.
- Security/IAM, certificates, secrets, and network paths pass.
- Vendor support entitlements and escalation contacts are ready.
- Business smoke tests and data reconciliation pass.
- Support, communications, and incident command have coverage.
- Runbooks and handover owners are confirmed.

### No-Go or Hold When

- Backups are invalid or the restore path lacks required evidence.
- Data migration/reconciliation fails.
- Critical dependencies or security controls are unready.
- Alerts/on-call do not fire for severe incidents.
- Capacity is insufficient for the rollout plan.
- Rollback is unfeasible within the allotted window.
- Another production incident alters the risk profile.
- Critical decision makers or executors are unavailable.
- Evidence is missing or unverifiable.

### Do Not Turn Go/No-Go into a Paperwork Checklist

Every condition requires evidence and an owner. Checking a box does not prove a control works without test results.

## 10. Building the Timeline from Preparation to Handover

A timeline typically includes these phases:

1. Planning and approval.
2. Pre-cutover readiness.
3. Change freeze or change restrictions.
4. Backups and pre-migration checks.
5. Deployment/migration.
6. Technical verification.
7. Business validation.
8. Traffic/data cutover.
9. Monitoring/stabilization.
10. Hypercare.
11. Handover and closure.

### Relative Timeline Example

| Milestone | Timing | Activity | Owner | Completion Criteria |
|---|---|---|---|---|
| T-14 days | 14 days before go-live | Finalize scope, strategy, vendor windows, owners | Cutover Lead | Plan and RACI approved |
| T-7 days | 7 days prior | Rehearsal, backup/restore evidence, access review | Service/Technical/Data Lead | Critical findings closed or decided |
| T-2 days | 2 days prior | Change freeze, confirm contacts, capacity, and support | Release/Ops | Pre-cutover checklist passed |
| T-60 min | Before cutover | Open bridge, baseline, and go/no-go readiness | Cutover Lead | All critical roles present |
| T0 | Start | Final backup/checkpoint and execute cutover | Data/Technical Lead | Preconditions met |
| T+30 min | Post-execution | Smoke tests, synthetics, and business validation | QA/Business | Functional criteria met |
| T+60 min | Post-validation | Switch/increase traffic by phase | Cutover Lead/Platform | SLIs and error thresholds met |
| T+2 hours | Observation | Monitor health, backlog, errors, and support cases | Ops/SRE | No stop triggers |
| T+1 day | Post-go-live | Review stability and open actions | Service Owner | Handover/hypercare proceeds per plan |
| T+N days | Per plan | End hypercare and review | Service Owner/Ops | Ownership and actions accepted |

This is a relative example, not a universal schedule for every service. Adjust for migration length, business windows, data volume, vendors, and required observation time.

## 11. Managing the Critical Path and Cutover Window

The cutover window must encompass execution, verification, and contingency time—not just the deployment step.

Define:
- Maintenance window and permitted downtime.
- Backup/checkpoint duration.
- Migration and reconciliation duration.
- Deploy/routing duration.
- Smoke/business testing duration.
- Observation duration.
- Rollback or restore duration.
- Hard deadline to finish before business-critical hours.
- Window during which vendor support can participate.
- Shift handover time to the next on-call rotation.

### Freeze Window

A freeze reduces competing changes during cutover. Specify:
- Start/end times.
- Applicable systems and teams.
- Permitted types of emergency changes.
- Exception approver.
- Communication method.
- Handling of other dependent releases.

Do not apply a freeze broader than necessary if it impedes urgent operations. However, any unplanned change must be assessed for cutover impact.

## 12. Preparing Data, Backups, and Migration

Data is usually the hardest part to roll back. The plan must specify sources, targets, ordering, consistency model, and reconciliation methods.

### Before Migration

- Identify datasets, tables, objects, topics, and retention.
- Lock schema/version and compatibility.
- Confirm access permissions and encryption.
- Measure data volume, transfer rates, and estimated duration.
- Verify backups, restores, and checksums.
- Define write freeze, dual-write, or change data capture if needed.
- Define duplicate, ordering, and conflict handling.
- Define RPO and final data watermark.
- Prepare reconciliation queries/reports.
- Identify the person authorized to sign off on data.

### During Migration

- Record start/end times and source/target.
- Monitor throughput, lag, errors, and retries.
- Save checkpoints for safe resumption.
- Prevent two migration jobs from running concurrently.
- Verify counts and checksums per batch.
- Log failed records and remediation steps.
- Retain the source data per policy until cutover is accepted.

### After Migration

- Compare row/object/event counts.
- Reconcile financial totals, transaction states, or business invariants where applicable.
- Check foreign keys/references and orphan records.
- Verify timestamps, timezones, and ordering.
- Verify new data generated during the transition window.
- Record reconciliation exceptions and owners.
- Open write paths/traffic only at the designated gate.

Never rely solely on total record counts. Inspect critical datasets and business invariants to catch discrepancies that share the same row count but differ in content.

## 13. Sequencing Deployment, Configuration, and Routing

Deployment steps must have clear order and dependencies. For example:

1. Verify artifacts, image digests, and release versions.
2. Check config/secret/certificate references.
3. Provision required permissions and network routes.
4. Deploy new infrastructure or resources.
5. Apply backward-compatible schema changes.
6. Deploy the application without live traffic.
7. Verify startup/readiness and dependencies.
8. Deploy workers/schedulers in the proper sequence.
9. Run smoke and synthetic tests.
10. Shift traffic via canary/phases.
11. Monitor SLIs/SLOs and business metrics.
12. Enable feature flags within approved scope.
13. Disable old endpoints/consumers after confirming zero remaining usage.

### Expand-Contract for Schemas

When old and new versions run concurrently:
- Expand the schema to support both versions.
- Deploy compatible code.
- Shift traffic/consumers.
- Reconcile and confirm no legacy clients remain.
- Contract the schema after a safe period.

Never drop columns or alter data formats immediately while some old instances are still running. Schema contraction usually requires a separate release after migration stabilizes.

### Configuration Drift

The plan must specify the configuration source of truth and how runtime values are verified. Do not inspect only manifest files; verify that running instances actually loaded the right versions and secret references.

## 14. Shifting Traffic and Workloads in Phases

For phased/canary rollouts, each phase requires a percentage/scope, observation duration, and gate to advance.

Example:

| Phase | Scope | Observation | Advancement Criteria |
|---|---|---|---|
| Canary | Internal/synthetic or small selected cohort | Sufficient representative request sample | Errors, latency, and business checks pass |
| Phase 1 | Small tenant/region group | Per SLO and impact | No regressions and support load within limits |
| Phase 2 | Moderate traffic share | Observe dependencies/capacity | SLIs stable, backlog and saturation normal |
| Phase 3 | Majority of traffic | Verify core journeys | No stop triggers |
| Full cutover | Full approved scope | Hypercare | Service owner accepts state |

Exact percentages must reflect traffic, risk, and routing capabilities. If a tenant has unusual workloads or sensitive data, do not assume the first cohort represents all tenants.

### Stop Conditions Between Phases

- Error rate or latency exceeds thresholds.
- Abnormal spike in SLO burn rate.
- Business transactions fail or data mismatches occur.
- Queue lag/oldest age exceeds limits.
- Dependency quotas or saturation approach limits.
- Security alerts or access anomalies occur.
- Support case volume exceeds capacity.
- Monitoring loses signal or cannot verify state.

When a stop condition triggers, halt traffic increases, hold or reduce scope, and escalate to the decision owner.

## 15. Preparing Monitoring, SLIs/SLOs, and Guardrails

Monitoring must be ready before traffic shifts. Never wait for users to report errors before turning on dashboards.

### Baseline

Before cutover, record:
- Request/transaction rate.
- Availability and error rate.
- Latency percentiles.
- CPU, memory, disk, and network saturation.
- Connection pools and dependency latency.
- Queue lag, backlog, and processing rate.
- Business success/failure rates.
- Data consistency/reconciliation.
- Alert status and on-call delivery.

### Guardrails

Each guardrail requires:
- Metric/SLI.
- Threshold or burn-rate condition.
- Window and sample size.
- Owner receiving alerts.
- Action on breach.
- Stop/rollback authority.
- Runbook link.
- Conditions to resume after recovery.

Never rely on a single absolute threshold without considering baseline and traffic volume. At low canary traffic, error rates can fluctuate sharply; combine error counts, rates, synthetics, and business validation.

### Observability Readiness

Verify dashboards, alerts, log/trace correlation, service labels, versions, regions, and deployment annotations. If old and new traffic cannot be distinguished, evaluating the canary is severely constrained.

## 16. Preparing Support, Communications, and Vendors

The communication plan must specify recipients, channels, timing, and content.

### Recipient Groups

- Internal engineering and on-call.
- Service desk/L1/L2 support.
- Business owners and operations teams.
- Customer success/account teams.
- Affected users or customers.
- Vendors/partners with dependencies.
- Management and incident leadership.

### Communication Milestones

- Pre-maintenance/cutover notice.
- Window start confirmation.
- Downtime/degraded-mode notice.
- Cutover success or delay notice.
- Incident updates if stopped/rolled back.
- Service stabilization and support channel notice.
- Handover and end of hypercare.

### Notification Content

- Affected services/features.
- Timing with explicit timezone.
- Impact and required user actions.
- Current status.
- Support channels.
- Next update timestamp.
- How to confirm cutover completion.

Never disclose internal topology, secrets, or unverified hypotheses. The Communications Lead uses information approved by the Cutover Lead/Incident Commander.

### Vendor Coordination

If provider participation is required:
- Confirm entitlements and support channels.
- Record vendor case/reference IDs.
- Schedule support windows and escalation contacts.
- Share redacted diagnostics.
- Track response times and internal follow-up owners.
- Define workarounds if the vendor is unavailable.

## 17. Runbooks and Execution Checklists

The cutover plan describes the overall sequence; runbooks describe specific operations. Every critical technical task must link to a versioned runbook with an owner.

A task runbook needs:

- Objective and scope.
- Preconditions and access.
- Executor and approver.
- Tested commands or procedures.
- Expected output/state.
- Timeouts and retry limits.
- Stop conditions.
- Rollback/contingency.
- Post-checks and evidence.
- Escalation path.

### Phase Checklists

**Pre-cutover**
- Plan and RACI approved.
- Change window and freeze confirmed.
- All owners/backups present.
- Backup/restore evidence valid.
- Artifacts/configs/secrets at exact versions.
- Access and vendor support ready.
- Monitoring, alerts, bridge, and communication tests passed.
- Rollback/abort paths verified.
- Baselines and test data prepared.

**During cutover**
- Cutover Lead opens bridge and confirms attendance.
- Scribe starts the timeline.
- Gates are read aloud and confirmed.
- Tasks execute in order by assigned owners.
- Evidence is attached to each task.
- Deviations are logged and assessed for impact.
- Never bypass gates or expand scope unilaterally.
- Stop triggers are continuously monitored.

**Post-cutover**
- Smoke/synthetic/business tests pass.
- Data reconciliation passes.
- SLIs/guardrails are stable.
- Legacy traffic and workers handled per plan.
- Support receives updates and knows escalation paths.
- Runbooks/dashboards/service catalog updated.
- Handover and open actions accepted.
- Hypercare owners and checkpoints confirmed.

## 18. Designing Rollback, Abort, and Contingency

Distinguish these three concepts:

- **Abort:** Halt the cutover before completion, maintaining the current state or stopping at a safe checkpoint.
- **Rollback:** Return to a previous version/config/route/data state via a prepared procedure.
- **Contingency:** Alternative plan when rollback is unfeasible or unsafe.

### A Rollback Plan Must Specify

- Triggers and decision authority.
- Point of no return for safe rollback.
- Components/traffic/configs/data to revert.
- Sequence of operations.
- Data compatibility and reverse migration if any.
- Backup/checkpoint conditions.
- Estimated duration and RTO.
- Executor and verifier.
- Post-rollback monitoring and business validation.
- Communications and support messaging.

### Rollback Does Not Always Reverse Data

If the new system has already accepted writes, rolling back the application may be incompatible with the new schema or new data. Forward-fix, dual-read, restore, replay, or reconciliation may be required. Determine beforehand:
- Can the schema remain backward-compatible?
- Is dual-write active?
- Have external, irrevocable events been emitted?
- Have transactions already been captured/settled?
- Does data exist that only the new system understands?
- Can traffic return to the old system without losing writes?

Never claim a "5-minute rollback" without testing it against comparable data and state.

### Abort Triggers

Examples:
- Invalid backups/checkpoints.
- Data validation failure.
- Missing approver at a gate.
- Critical dependency unready.
- Capacity or SLIs breach stop thresholds.
- Unresolved security/access issues.
- Vendor support absent when cutover terms require it.
- Insufficient remaining time to validate or roll back safely.

## 19. Coordinating Go/No-Go and the Decision Log

Go/no-go is a gate decision based on evidence and risk. Record both the recommendation and the decision maker.

### Decision Record

Each decision should include:
- Gate ID and timestamp.
- Cutover plan/version.
- Scope under review.
- Facts and evidence.
- Criteria passed/failed.
- Open gaps/risks/exceptions.
- Recommendations from Cutover Lead and Service Owner.
- Decision: go, hold, abort, rollback, or conditional go.
- Decision authority and rationale.
- Attached conditions, owner, and deadline.
- Next checkpoint.

### Handling Disagreements

If the Technical Lead recommends proceeding while the Data Lead has not confirmed consistency, do not resolve by informal voting. Return to gate criteria and authority. The decision authority must receive clear impacts and evidence. Without necessary authority or evidence, hold is the safe state until clarified.

## 20. Managing Timeline Drift and Scope Changes

Actual cutovers can slip, tasks can fail, or dependencies can shift. The plan needs adjustment mechanisms.

When a task slips:
1. Record actual time and reason.
2. Identify the impacted critical path.
3. Evaluate remaining time for validation and rollback.
4. Check which independent tasks can safely proceed.
5. Re-evaluate business/vendor windows.
6. Cutover Lead proposes keeping schedule, reducing scope, deferring, or aborting.
7. Authorized decision maker decides.
8. Update timeline, owners, communications, and decision log.

Never skip validation steps to make up lost time. If insufficient time remains for observation or rollback, hold or reschedule the window.

### Scope Changes

Every scope change during the cutover window must evaluate:
- New risks.
- New dependencies.
- Capacity.
- Data/security/privacy impact.
- Timeline and rollback.
- Approvals and communications.

Never add tenants/regions/features outside the approved scope just because initial steps succeeded.

## 21. Post-Go-Live Hypercare

Hypercare is the heightened support phase to catch issues early and ensure the operations team assumes ownership of the service.

### Hypercare Activities

- Enhanced on-call coverage or SME standby.
- Scheduled dashboard and alert reviews.
- Tracking SLIs/SLOs, business metrics, and dependencies.
- Reviewing support tickets/customer feedback.
- Monitoring backlogs, reconciliation, and delayed jobs.
- Vendor cases and escalations.
- Daily checkpoints and issue reviews.
- Tracking open risks/actions.
- Verifying runbooks, known issues, and workarounds.

### Hypercare Exit Criteria

- SLIs/SLOs stable over the defined observation period.
- No unresolved severe cutover-related incidents.
- Support volume and ticket trends within acceptable levels.
- Data reconciliation and background processing pass.
- Runbooks, alerts, dashboards, and contact maps updated.
- Service owner/on-call accept ownership.
- Open actions have owners, deadlines, and risk decisions.
- Authorized decision maker approves closure.

Never end hypercare simply because a set number of days has passed. Rely on outcomes and evidence.

## 22. Handover to the Operations Team

Handover must be a gate, not just sending documentation links.

Handover package includes:
- Service description, architecture, and dependency map.
- Service owner, technical owner, on-call, and backups.
- SLIs/SLOs, error budgets, and dashboards.
- Alerts, routing, thresholds, and runbooks.
- Incident response, escalation, and communication paths.
- Backup/restore, RTO/RPO, and recovery evidence.
- Capacity/performance baselines.
- Security/access, certificate/secret lifecycles.
- Vendor inventory, support entitlements, and contacts.
- Release/rollback procedures.
- Known issues, residual risks, exceptions, and actions.
- Hypercare outcomes and support trends.
- Evidence index and ORR decision.

Recipients confirm:
- Access to docs and tooling works.
- Knowledge of how to page/escalate.
- Understanding of open tasks/actions.
- Appropriate permissions are held.
- Awareness of decision makers and stop triggers.
- Acceptance of ownership at the defined timestamp.

## 23. Sample Cutover Tasks and Timeline

An execution table can use these fields:

| ID | Planned Time | Duration | Task | Owner | Executor | Predecessor | Preconditions | Expected Result | Evidence | Status |
|---|---|---:|---|---|---|---|---|---|---|---|
| CUT-01 | T-60m | 10m | Open bridge and confirm roles | Cutover Lead | Scribe | — | Owners/backups present | Roster and bridge operational | Attendance record | Planned |
| CUT-02 | T-50m | 10m | Verify baseline/guardrails | SRE Lead | On-call | CUT-01 | Dashboards and alerts healthy | Baseline recorded | Dashboard snapshot | Planned |
| CUT-03 | T-40m | 15m | Verify backup/checkpoint | Data Lead | DBA | CUT-02 | Backup job completed | Valid restore point | Backup verification | Planned |
| CUT-04 | T-25m | 10m | Pre-cutover go/no-go | Cutover Lead | Decision authority | CUT-03 | Critical gates passed | Decision recorded | Decision log | Planned |
| CUT-05 | T0 | 30m | Deploy/migrate per runbook | Technical Lead | Platform/Data | CUT-04 | Change approved | Target state reached | Deployment/migration log | Planned |
| CUT-06 | T+30m | 20m | Smoke and reconciliation | QA/Data Lead | QA/Business | CUT-05 | Service ready | Business/data checks pass | Test/reconciliation report | Planned |
| CUT-07 | T+50m | 10m | Traffic switch gate | Cutover Lead | Decision authority | CUT-06 | SLIs and business gate passed | Go/hold decision | Decision record | Planned |
| CUT-08 | T+60m | 30m | Shift first traffic phase | Platform Lead | Network/Platform | CUT-07 | Routing target healthy | New cohort active | Routing/metric evidence | Planned |
| CUT-09 | T+90m | 30m | Observation and support check | Ops Lead | On-call/Support | CUT-08 | Alerts and support active | Guardrails met | SLI/ticket review | Planned |
| CUT-10 | T+120m | 15m | Hypercare checkpoint | Service Owner | Cutover Lead | CUT-09 | No stop triggers | Proceed/hold/rollback | Checkpoint log | Planned |

Times in this table are relative examples. An actual plan needs concrete timestamps, timezones, durations, owners, approvers, predecessors, and evidence.

## 24. Example: Migrating Order Service to a New Database Cluster

An Order Service is migrating from an old database cluster to a new cluster. The application has APIs and background workers; new data created during cutover must be preserved.

### Strategy

- Use an expand-contract schema so both application versions remain compatible.
- Pre-sync data via replication/CDC.
- Define a short write freeze or a designed and tested dual-write mechanism.
- Shift traffic to a small cohort first, then scale up gradually.
- Keep the old database read-only during reconciliation per policy.
- Have a plan to shift traffic back or forward-fix if writes occurred on the new cluster.

### Timeline

| Milestone | Activity | Owner | Completion Criteria |
|---|---|---|---|
| T-7 days | Migration and rollback rehearsal | Data/Technical Lead | Timings and reconciliation pass |
| T-1 day | Confirm backups, replication lag, and access | DBA/Security | Checkpoints and permissions pass |
| T-60 min | Open bridge, baseline SLIs, and confirm owners | Cutover Lead/SRE | Roster and guardrails ready |
| T-30 min | Verify replication lag within limits | Data Lead | Data gate passed |
| T0 | Pause writes per plan, lock checkpoint | Application/Data | No out-of-band writes |
| T+10 min | Sync delta and reconcile | Data Lead | Counts/checksums/business invariants pass |
| T+25 min | Switch connections/config and deploy target | Technical Lead | Readiness passed |
| T+40 min | Smoke test API and workers | QA/Business | Order create/read/update succeed |
| T+55 min | Go/no-go to shift first cohort | Decision authority | Evidence and risk pass |
| T+60 min | Route first traffic phase | Platform | Guardrails stable |
| T+90 min | Review queues, latency, errors, and data | SRE/Data | No stop triggers |
| T+120 min | Increase traffic or hold | Cutover Lead | Gate passed |

### Rollback/Contingency

- If data reconciliation fails before opening writes: maintain the write freeze and fix migration or revert to the old source.
- If the application fails readiness: keep traffic on the old cluster and roll back deployment.
- If errors emerge after the new cluster accepts writes: do not simply route back to the old cluster. Halt traffic expansion, identify committed writes, reconcile, and select reverse sync, replay, or forward fix per plan.
- If replication lag exceeds threshold before cutover: hold and do not start the switch.

### Handover

After the observation window, the DBA and Service Owner confirm data consistency; SRE confirms SLIs/alerts; Support confirms intake channels; On-call confirms runbooks and permissions. The old database is decommissioned only after retention, backup, and rollback windows close per decision.

## 25. Example: Vendor-Dependent SaaS Integration Go-Live

An internal service transitions to a new identity/payment SaaS. Cutover depends on the vendor tenant, production credentials, allowlists, quotas, and support entitlements.

The plan requires:
- Vendor Coordinator confirms production tenant, support tier, and emergency contacts.
- Security Lead approves data flows, scopes, and network access.
- Technical Lead configures credentials and callbacks/webhooks.
- Platform verifies DNS, TLS, egress, and secret distribution.
- QA runs authentication/payment synthetic tests.
- Business owner validates representative transactions.
- Support receives notification templates and user guidance.
- Cutover Lead shifts cohorts by phase and monitors provider latency, rate limits, and authentication failures.
- If the vendor fails to respond, use a verified fallback or keep the legacy flow.

Do not shift traffic simply because the vendor portal shows the tenant active. Test the integration from runtime and confirm the support channel actually works.

## 26. Risk Management and Stop Conditions in Cutover

Common risks:

- Optimistic timelines lacking buffers.
- Critical tasks without backup owners.
- Migrations exceeding the window or missing reconciliation.
- Version/schema incompatibility in mixed states.
- Traffic shifting before alerts and on-call are ready.
- Uneven DNS/certificate propagation.
- Vendor unavailable during the window.
- Rollback incompatible with new writes.
- Insufficient capacity for blue-green or rolling deployments.
- Users not notified.
- Hypercare ending before service stabilization.

### Overall Stop Conditions

Stop or hold if:
- A critical gate fails.
- Key evidence is missing or unverifiable.
- Data integrity/reconciliation fails.
- SLIs/guardrails breach thresholds.
- A security incident or access anomaly occurs.
- A critical dependency is unavailable.
- The authorized decision maker cannot decide.
- Insufficient time remains for safe validation or rollback.
- Blast radius exceeds approved scope.

Every stop decision must record timestamp, decision maker, system state, next action, and communications. Never allow one team to continue an independent task that alters shared state once the Cutover Lead has called a hold.

## 27. Evidence Required in Operational Readiness Review

ORR must confirm that the plan includes not just a schedule, but sequencing, ownership, gates, and deviation handling.

| Evidence Area | Content | Review Question |
|---|---|---|
| Cutover strategy | Big bang/phased/canary/blue-green/rolling and rationale | Does the strategy fit downtime, data, and rollback? |
| Scope/target state | Services, tenants, regions, data, components, and target state | Is it clear exactly what is being cut over? |
| Timeline | Planned/actual time, timezone, duration, buffers, and critical path | Are tasks ordered with sufficient verification time? |
| Ownership/RACI | Cutover Lead, executor, verifier, approver, and backups | Who executes, who decides, and who verifies? |
| Dependencies | Technical, data, security, vendor, people, and process | Do dependencies have owners and fallbacks? |
| Decision gates | Preconditions, pass/fail, authority, and decision log | Are there objective criteria to go/hold/abort? |
| Data/migration | Backups, checkpoints, schema, consistency, and reconciliation | How is data protected and reconciled? |
| Deployment/routing | Artifacts, config, sequence, traffic phases, and feature flags | Can steps be shifted and verified incrementally? |
| Monitoring/guardrails | Baselines, SLIs/SLOs, thresholds, alerts, and stop triggers | Will regressions be detected early enough? |
| Communications/support | Audiences, channels, timing, templates, and vendor contacts | Do users and support know what is happening? |
| Rollback/contingency | Triggers, authority, data compatibility, steps, and timing | Is there a viable fallback at every checkpoint? |
| Hypercare/handover | Coverage, observation, open risks, and acceptance | Who is accountable after go-live? |
| Evidence/actions | Runbooks, tests, approvals, gaps, owners, and due dates | Can results be audited and open items tracked? |

### Pre-Go-Live Review Questions

- Was the cutover strategy chosen based on downtime, consistency, capacity, and rollback?
- Are scope and target state defined for each phase?
- Does the timeline include timezone, duration, buffers, critical path, and predecessors?
- Does each task have an owner, executor, verifier, preconditions, and evidence?
- Are backup owners and coverage arranged for critical roles?
- Are dependencies and vendor windows confirmed?
- Do gates have pass/fail criteria and decision authority?
- Have backups/checkpoints, migrations, and reconciliation been tested?
- Are schemas/APIs compatible in mixed-version states?
- Does traffic switching have canary/phases and stop conditions?
- Are SLIs/SLOs, baselines, alerts, and on-call ready before traffic shifts?
- Do support and communications have templates, cadence, and escalation?
- Are rollback/abort/contingency viable after each data and traffic milestone?
- Does hypercare have owners, coverage, observation window, and exit criteria?
- Does handover have acceptance from the service owner and operations?
- Do open risks/actions have decisions, owners, deadlines, and guardrails?

## 28. Pre-Go-Live Cutover Planning Checklist

1. Are technical, business, tenant, region scope, and target state clear?
2. Does the cutover strategy fit downtime, data consistency, capacity, and rollback?
3. Are planned time, actual time, duration, timezone, and buffers defined?
4. Do the critical path, predecessors, and dependencies have owners, deadlines, and fallbacks?
5. Have the Cutover Lead, task owners, executors, verifiers, approvers, and backups been assigned?
6. Does the timeline include rehearsals and appropriate change/freeze windows?
7. Is there evidence for backups, checkpoints, migrations, schema compatibility, and reconciliation?
8. Are artifacts, configuration, secrets, certificates, and access at the right version/scope?
9. Do deployment, routing, feature flags, and traffic phases have a clear sequence?
10. Do decision gates have preconditions, pass/fail criteria, authority, and a decision log?
11. Are monitoring, SLI/SLO baselines, alerts, on-call, and stop triggers ready?
12. Does the communication plan have audiences, channels, timing, owners, and next update?
13. Have vendor entitlements, support contacts, and emergency escalation been verified?
14. Do abort, rollback, and contingency have triggers, point of no return, and a data strategy?
15. Does hypercare have coverage, observation window, checkpoints, and exit criteria?
16. Does handover include runbooks, dashboards, ownership, access, known issues, and residual risks?
17. Have Critical/High gaps been resolved or decided by the proper authority?
18. Is evidence stored centrally with timestamps, versions, and appropriate access control?

Sequencing the cutover with timelines and executors turns go-live into a coordinated and verifiable operation. When the strategy is chosen based on risk, the timeline reflects dependencies and buffers, each task has an owner and completion criteria, decision gates rely on evidence, rollback is executable, and the operations team accepts clear ownership, the organization has a solid foundation to transition the service to production safely and sustain support after go-live.

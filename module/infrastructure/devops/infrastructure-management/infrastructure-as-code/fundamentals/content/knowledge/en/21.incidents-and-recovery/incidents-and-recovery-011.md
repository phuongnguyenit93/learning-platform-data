# Documenting Incident Root Causes and Updating Preventive Processes

An infrastructure incident can begin with an IaC change, an incomplete apply, misconfigured access permissions, inconsistent state, a provider bug, or a cloud platform outage. Restoring service is the top priority, yet work does not end when the system starts running again. Teams must record what happened, why safeguards failed to prevent the incident, and what process changes are required to reduce recurrence.

In an Infrastructure as Code environment, an incident often touches source code, pipelines, state, deployment identities, and actual resources simultaneously. Therefore, investigations must preserve evidence and avoid compounding the situation with uncontrolled applies or manual state edits.

This article explains how to document incident root causes and turn investigation findings into verifiable preventive measures. The focus is a post-incident review process tied to the IaC lifecycle: detect, contain, recover, analyze root causes, improve, and verify effectiveness.

## 1. What Is an IaC Incident?

An IaC incident is an event where infrastructure or services become disrupted, degraded, insecure, or no longer properly managed according to desired state. Incidents can originate from changes deployed via IaC or from activities outside IaC altering the environment unexpectedly.

Common examples:

- A security group change blocks traffic to a production application.
- A plan replaces a database due to an incompatible attribute change.
- A pipeline targets the wrong account or workspace and modifies the wrong environment.
- The state backend becomes unreachable, preventing pipelines from planning or applying.
- An apply fails mid-way, leaving some resources modified.
- IAM permissions are revoked, stopping workloads from reading secrets.
- Concurrent state writes occur or a recovery uses the wrong state version.
- A DNS change routes users to an unready endpoint.
- A shared module publishes a new version affecting multiple environments.

Not every pipeline failure is a service incident. A validate step failing before altering infrastructure is usually a development error caught in time. Conversely, if apply altered resources and caused disruption, corresponding incident response is required.

## 2. Goals of Incident Response and Post-Incident Review

The process should serve four goals:

**Protect people, data, and services.** Reduce user impact, prevent data loss, restrict unauthorized access, and stop blast radius expansion.

**Restore safe operation.** Return the service to a working state while preserving state and avoiding hard-to-reverse changes.

**Understand causes and contributing conditions.** Trace the chain of events, decisions, design gaps, and controls that failed to operate as expected.

**Improve the system.** Turn conclusions into concrete changes in IaC code, pipelines, policies, access permissions, monitoring, runbooks, and drills.

Recovering quickly without finding root causes invites repeat failures. Conducting prolonged investigations while services stay down is equally unsuitable. Separating recovery from analysis lets teams prioritize the right work at the right time.

## 3. Preparing Before an Incident Occurs

A response workflow works only when needed information and permissions are ready ahead of time.

### Define Owners and Communication Channels

Every system should define:

- A service owner responsible for service behavior and availability.
- An IaC/platform owner responsible for root configurations, modules, and pipelines.
- Cloud/network/IAM owners for related foundational components.
- An incident commander or coordinator for major incidents.
- Appropriate notification and escalation channels.
- Authorities permitted to approve emergency actions.

One person may hold multiple hats in smaller teams, yet decision authority and communication duties must be clear.

### Maintain Recovery Information

Keep the following up to date before incidents happen:

- Architecture and dependency diagrams.
- Root configurations, module versions, and provider versions.
- Backend, workspace, and state access procedures.
- State backup and recovery procedures.
- Deployment, rollback, and restore runbooks.
- Break-glass identities and emergency access procedures.
- Dashboards, logs, alerts, and health endpoints.
- RTO, RPO, or appropriate service recovery targets.
- Inventory of stateful resources and irreversible operations.

Never store emergency credentials inside READMEs or runbooks. Documentation should point only to access-granting procedures and protected secret stores.

### Practice Procedures

Drills can use test environments to rehearse:

- Mid-run apply failures.
- State backend connectivity loss.
- Pipeline deploying wrong variables or targeting the wrong environment.
- Disruptive network rules.
- Restoring a database from backups.
- Credential exposure requiring revocation.
- Faulty shared module releases.

Drills reveal missing permissions, stale documentation, and recovery steps that fail under real conditions.

## 4. Detection, Triage, and Incident Coordination

Upon receiving an alert, the first step is confirming impact and assigning a coordinator.

### Capture Initial Signals

Detection sources can include:

- Alerts on error rate, latency, saturation, or availability.
- Health check failures post-deployment.
- Cloud audit logs capturing anomalous changes.
- Terraform plans detecting dangerous drift.
- Pipelines reporting failed applies or unexpected changes.
- Users or support teams reporting failures.
- Security alerts involving IAM, networking, or secrets.

Record detection time, alert source, service, environment, affected user scope, and recent changes. Use consistent timestamps—ideally UTC—to correlate logs across multiple systems.

### Classify Severity

Organizations should define severity by actual impact. Example:

| Level | Impact | Coordination approach |
|---|---|---|
| SEV-1 | Critical service outage, data loss, or severe security incident | Activate incident response, cross-team coordination, and frequent updates |
| SEV-2 | Key functionality degraded, many users impacted | Prioritize recovery, assign technical owner, and monitor closely |
| SEV-3 | Limited impact with workaround available | Assign owning team to resolve within SLA |
| SEV-4 | Minor bug or internal issue without material impact | Log and route into appropriate backlog |

This table is illustrative; severity tiers and response SLAs must follow organizational policy. Severity must reflect impact rather than resource names or bug complexity.

### Establish an Update Cadence

The incident commander should maintain a concise status log:

- Current status.
- Confirmed impact.
- Actions in progress.
- Decisions awaiting approval.
- Owners per task.
- Next update time.

This prevents multiple operators from running conflicting infrastructure commands or issuing contradictory directions.

## 5. Preserve Evidence and State Before Fixing

During IaC incidents, uncontrolled remediation can destroy forensic data needed for investigation or push state out of sync with actual resources.

Before making changes, if the situation permits, record:

- Latest commit SHA and pull request.
- Pipeline run ID, plan/apply logs, and execution timestamps.
- Root configuration, backend, workspace, and provider identity.
- Terraform version and module/provider versions.
- State serial/lineage or required metadata per procedure.
- Resource IDs and actual state from platform APIs.
- Cloud audit events and relevant manual changes.
- Health check outputs, metrics, logs, and alerts.
- Necessary configuration snapshots or exports.

### Protect State

State can hold passwords, tokens, internal endpoints, and sensitive attributes. Only authorized personnel may read or back it up. Store backups in encrypted locations with restricted access; never attach raw state to tickets or chat channels.

If exporting state is needed for investigation, use supported commands and procedures, for example:

~~~bash
terraform state pull
~~~

Do not hand-edit state JSON. Do not delete locks merely because commands are waiting. Before running `force-unlock`, confirm the lock-holding process has stopped and the lock is genuinely orphaned.

### Do Not Destroy Evidence

Do not purge logs, pipeline artifacts, or audit records to clean up status. Never overwrite source backups with an unverified state copy. If immediate action is required to stop damage, record what is known and act within the needed scope; remaining evidence collection can continue after containment.

## 6. Contain Impact and Stop the Incident from Spreading

Containment prevents conditions from worsening while the team determines the cause.

Appropriate actions may include:

- Pausing relevant apply or promotion pipelines.
- Freezing changes to the affected root configuration.
- Revoking or disabling exposed credentials.
- Blocking dangerous network flows.
- Isolating workloads or endpoints showing signs of compromise.
- Pausing an automated job repeatedly applying a broken change.
- Blocking other consumers from upgrading a faulty shared module.

Execute only clearly scoped actions with assigned owners. Do not shut down all CI/CD or block entire networks if an incident involves only one component, unless required for system protection and coordinated.

If pipelines might resume running after responders made manual fixes, disable the job or ensure the next run does not overwrite containment actions. Once controlled, log emergency changes to decide whether to keep or revert them.

## 7. Service Recovery: Rollback or Forward-Fix?

No single recovery path fits every incident. The decision depends on change type, reversibility, data, and current state.

### Rollback

Rollback returns the application or configuration to a prior version. It may fit when:

- The new version clearly caused the error.
- The prior version stays compatible with current state and infrastructure.
- No irreversible data migrations or changes occurred.
- Verified prior artifacts and configurations exist.

With IaC, rolling back is not as simple as checking out an old commit and applying. The old commit may assume prior resources or schemas while infrastructure has moved forward. Generate a new plan and inspect all actions before applying.

### Forward-Fix

A forward-fix repairs current state via a new change. It fits when:

- Rollback risks data loss or incompatibility.
- A misconfiguration can be fixed directly.
- The service already underwent irreversible changes.
- A small change recovers faster.

For example, if a security group lacks a required rule, the team can update IaC to add the exact rule, review the plan, and apply. If a dangerous rule was opened by mistake, restore the rule to approved configuration.

### Data or State Recovery

If a database lost data, recovery must rely on backups and RPO. If state is corrupted, identify a reliable state copy and actual resource state before recovering. Never blindly apply an old state backup if resources changed after the backup timestamp.

| Situation | Potentially suitable action | What to verify |
|---|---|---|
| Application fails post-release | Roll back artifact or forward-fix | Schema and dependency compatibility |
| Network rule blocks service | Forward-fix rule or revert change | Source, destination, port, and security policy |
| IAM role lacks permission | Fix minimum required policy | Principal, action, and resource scope |
| Incomplete mid-run apply | Inspect state and new plan | Created resources, state bindings, and remaining actions |
| Database data loss | Restore per backup and runbook | RPO, RTO, integrity, and recovery order |
| State backend outage | Restore connectivity or state per procedure | Right backend, lineage, serial, lock, and backup |

## 8. Handling Mid-Run Apply Failures

Terraform apply can finish several operations before hitting an error. At that point, infrastructure has partially changed and state may be partially updated. Never assume the entire apply rolled back automatically.

Safe procedure:

1. Pause other pipelines capable of writing to the same state.
2. Record the error and the last resource processed.
3. Verify the backend and workspace in use.
4. Check lock owner and any running processes.
5. Read state and inspect the resource list.
6. Cross-check relevant resources with platform APIs.
7. Generate a new plan from current configuration and state.
8. Review every create, update, replace, and destroy action.
9. Apply only when actions are understood and properly approved.

Never mechanically re-run apply without viewing a new plan. Do not use `state rm` or `import` just to silence plan errors without understanding resource bindings. Those commands can cause Terraform to drop or mislink mappings to real resources.

## 9. Recovering from State or Backend Incidents

State backends can lose connectivity, stay locked, get miswritten, or hold unsuitable versions. Separate backend access failures from state corruption.

### Backend Unreachable

Check:

- Account, role, and credentials.
- Network routes to the backend.
- Backend endpoint and region.
- Read, write, and lock permissions.
- Storage service health.
- Whether a lock belongs to an active process.

Do not switch to temporary local state and keep applying without an explicit procedure. That can create two independent sources of state.

### Suspected Inconsistent State

- Stop writing processes.
- Identify the last authoritative state version.
- Gather metadata and suitable backups.
- Cross-check resource IDs against actual infrastructure.
- Check lineage and serial per procedure.
- Never hand-edit state.
- Never push an old backup over an active backend without evaluating changes made after the backup.

Commands like `state push` and `force-unlock` carry high risk. Use them only inside an evaluated recovery workflow with authorized personnel and clear evidence.

## 10. Building an Incident Timeline

Timelines form the basis for root cause analysis. Distinguish when an event occurred, when systems detected it, and when responders acted.

Example:

| UTC Timestamp | Event | Evidence source |
|---|---|---|
| 09:02 | Pull request changing security group merged | Git history |
| 09:08 | Plan pipeline approved | CI/CD run |
| 09:11 | Apply completed | Apply log |
| 09:14 | Health checks begin failing | Monitoring |
| 09:17 | Alert dispatched to on-call team | Alert history |
| 09:23 | Incident declared | Incident record |
| 09:31 | Subsequent apply pipelines paused | CI/CD control |
| 09:42 | Network rule fixed via reviewed forward-fix | Pull request and plan |
| 09:48 | Smoke tests pass | Test artifact |
| 10:05 | Error rate returns to normal thresholds | Metrics |

This is an illustrative example, not real incident data. Real timelines must be built from logs and audit events rather than relying purely on memory.

If systems have clock skew, note time sources and normalize against original timestamps. Never alter source logs to make timelines look neater.

## 11. Root Cause Analysis

Root cause analysis (RCA) investigates why the incident happened and why safeguards failed to stop or detect it sooner. The goal is improving systems, not blaming an individual.

### Distinguish Direct Causes from Contributing Factors

Example:

- **Direct trigger:** an ingress rule was modified, blocking traffic from the load balancer.
- **Contributing factor:** the security group module had overly broad defaults or was untested against real traffic sources.
- **Control gap:** the pipeline did not run network smoke tests post-apply.
- **Detection gap:** alerts monitored instance status rather than request success.
- **Operational factor:** the runbook lacked steps for checking routes and security groups.

Saying only "engineer misconfigured it" fails to explain why the system allowed that change into production undetected before users were impacted.

### Evidence-Backed 5 Whys

Example:

1. Why couldn't users reach the API? Because the load balancer could not connect to targets.
2. Why weren't targets receiving traffic? Because the application security group lacked an ingress rule from the load balancer's security group.
3. Why was the rule missing? Because a module update replaced the ingress rule list.
4. Why wasn't the change caught pre-release? Because tests only checked resource existence, not end-to-end connectivity.
5. Why didn't the pipeline include that check? Because acceptance criteria did not mandate network reachability as a gate.

Answers must be backed by plans, diffs, audit logs, and test artifacts. Do not force "why" questions just to hit five iterations; multiple causal branches and contributing factors often exist.

### Examine Defense Layers

RCA should ask:

- Does the design define clear responsibility boundaries?
- Are inputs and defaults safe?
- Did reviews surface the impact clearly?
- Do policies block dangerous configurations?
- Do tests verify real behavior?
- Does monitoring detect the right symptoms?
- Do runbooks guide proper response?
- Is access properly scoped?
- Are emergency changes logged and reconciled back into IaC?

## 12. Writing a Blameless Post-Incident Review

A useful post-incident review describes events with facts, explains decisions in the context of that moment, and identifies system improvements.

Contents should cover:

1. Incident summary.
2. Impact scope and affected users.
3. Severity and duration.
4. Evidence-backed timeline.
5. Containment and recovery actions.
6. Direct causes and contributing factors.
7. Controls that worked and controls that failed.
8. Lessons learned.
9. Preventive actions, owners, and due dates.
10. How action effectiveness will be verified.

Language should describe system behaviors and conditions. For example, write "pipeline allowed apply without a configured network reachability test" rather than "deployer was careless." This framing helps teams find design and process fixes.

Never conclude "human error" without first examining interfaces, defaults, permissions, documentation, and operational pressures that enabled the mistake.

## 13. Turning Root Causes into Preventive Actions

An RCA has value only when it drives concrete change. Every action item should define:

- The issue or cause it addresses.
- The exact change to implement.
- Assigned owner.
- Priority level.
- Due date.
- Acceptance criteria.
- Closure evidence.
- How effectiveness will be monitored post-rollout.

Example:

| Finding | Preventive action | Verification criteria |
|---|---|---|
| Plan altered firewall yet nobody noticed impact | Add policy checks for public ingress and sensitive rule changes | Violating pull requests blocked in tests |
| Apply finished yet API unreachable | Add network smoke test from private runner | Pipeline fails when routes or rules break |
| Pipeline used wrong account | Add account ID and role assertions before plan/apply | Wrong-account jobs stop before modifying resources |
| Concurrent applies caused state lock | Enforce concurrency controls per backend/state key | Two jobs on the same state cannot write concurrently |
| Backups existed yet restore was untested | Schedule regular restore exercises | Recorded restore evidence and data verification |
| Emergency changes left out of code | Mandate change records and follow-up PRs | Every break-glass change has code or a revert decision |

Prioritize actions that eliminate root causes or improve detection. Training helps, yet cannot substitute for policy gates, automated tests, or proper access controls when failures arise from missing system guardrails.

## 14. Updating IaC Processes After an Incident

Depending on causes, lessons can drive changes across multiple layers.

### Code and Modules

- Add validations for dangerous inputs.
- Set safe defaults.
- Remove unnecessary optional privileges or wildcards.
- Add outputs and explicit dependency descriptions.
- Separate resources with differing lifecycles.
- Add module tests and usage examples.
- Document attributes managed by external systems.

### CI/CD

- Verify account, role, backend, and workspace.
- Enforce plan reviews for production.
- Run policy checks before apply.
- Add post-apply network, permission, and readiness tests.
- Bound concurrency per state.
- Store plans and evidence by commit/run ID.
- Halt promotion when post-apply verification fails.

### IAM and Operations

- Reduce direct write permissions in the cloud console.
- Use short-lived credentials.
- Separate break-glass permissions from pipeline permissions.
- Add audit alerts for sensitive changes.
- Update runbooks and owner rosters.
- Define credential revocation workflows.

### Backup and Recovery

- Enable versioning or snapshots on state backends.
- Run periodic restore tests.
- Define appropriate RPO/RTO.
- Document dependency recovery order.
- Verify data consistency post-restore.
- Rehearse recovery when the backend is unreachable.

## 15. Tracking Effectiveness of Preventive Actions

Do not close an action item simply because a pull request merged. Confirm new controls actually work and reduce risk as expected.

Trackable metrics include:

| Metric | Meaning | Usage |
|---|---|---|
| MTTD | Mean Time to Detect | Evaluate monitoring and alerting |
| MTTA | Mean Time to Acknowledge | Evaluate escalation and on-call response |
| MTTR | Mean Time to Recover | Track response and recovery capability |
| Change failure rate | Share of changes causing rollback, incident, or hotfix | Evaluate change pipeline quality |
| Recurrence rate | Rate of incidents recurring from the same cause | Evaluate action item effectiveness |
| Restore test success | Share of restore drills passing | Evaluate recoverability |
| Policy violations blocked | Count of non-compliant configs blocked by policies | Evaluate preventive layers |

Metrics must be interpreted in context. Lower MTTR does not necessarily mean lower risk if teams hide or reclassify incidents. Never use metrics in ways that discourage reporting incidents promptly.

## 16. Post-Incident Review Record Template

Use the following template to standardize records. This is a reference structure; values in angle brackets must be replaced with verified data.

~~~yaml
incident:
  id: "<incident-id>"
  service: "<service-name>"
  environment: "<environment>"
  severity: "<severity>"
  started_at: "<timestamp-utc>"
  detected_at: "<timestamp-utc>"
  mitigated_at: "<timestamp-utc>"
  resolved_at: "<timestamp-utc>"
impact:
  affected_users: "<scope>"
  affected_components:
    - "<component>"
  data_loss: "<yes-no-and-details>"
change:
  commit: "<commit-sha>"
  pull_request: "<reference>"
  pipeline_run: "<run-id>"
  root_configuration: "<path-or-name>"
  backend_workspace: "<reference>"
timeline:
  - at: "<timestamp-utc>"
    event: "<verified-event>"
    evidence: "<log-or-audit-reference>"
root_cause:
  direct_cause: "<verified-cause>"
  contributing_factors:
    - "<factor>"
  detection_gap: "<gap>"
  recovery_gap: "<gap>"
recovery:
  strategy: "<rollback-forward-fix-restore>"
  actions:
    - "<action>"
  verification:
    - "<test-and-result>"
prevention_actions:
  - id: "<action-id>"
    description: "<specific-change>"
    owner: "<team-or-role>"
    due_date: "<date>"
    acceptance_criteria: "<measurable-condition>"
    status: "<open-in-progress-done>"
review:
  facilitator: "<role>"
  participants:
    - "<team-or-role>"
  reviewed_at: "<timestamp-utc>"
~~~

Never put secrets, credentials, private keys, or full state into postmortems. Reference access-controlled log or artifact stores instead.

## 17. Rehearsing and Validating Recovery Processes

After updating processes, verify execution under realistic conditions.

Sample drills:

- **Wrong-environment pipeline:** verify guardrails block jobs on mismatched account IDs.
- **Network regression:** deploy a faulty test rule and confirm smoke tests catch it.
- **State backend unavailable:** test pausing pipelines, notifying owners, and restoring access.
- **Apply partial failure:** practice inspecting state and generating a new plan before resuming.
- **Credential exposure:** test revocation, rotation, and verifying workloads adopt new credentials.
- **Database restore:** restore into an isolated environment and verify data integrity.
- **Alert routing:** fire test events and verify on-call responders receive alerts.

Drills require clear scope, facilitators, stop conditions, and fallback plans. Never inject faults in production without formal approval and safeguards.

## 18. Common Mistakes in Incident Handling and Post-Incident Learning

| Mistake | Consequence | Improvement |
|---|---|---|
| Restoring service and immediately closing incident | Root causes can recur | Conduct a post-incident review |
| Re-applying right after an error without checking state | Can introduce unintended changes | Verify state, resources, and a fresh plan |
| Overwriting old state backups | Loses trustworthy recovery points | Protect copies and store provenance metadata |
| Force-unlocking before identifying lock owner | Can allow concurrent writes | Verify processes and backend first |
| Rolling back an old commit without generating a plan | Old config may be incompatible with current state | Plan and review every action |
| Writing only "human error" | Leaves design and control gaps unfixed | Analyze systemic conditions |
| Action items missing owners or due dates | Lessons go unimplemented | Assign owners, due dates, and acceptance criteria |
| Closing items upon PR merge | Unclear whether new controls actually work | Run verification tests or drills |
| Pasting state and sensitive logs into tickets | Increases data exposure risk | Use access-controlled artifact stores |
| Failing to update runbooks | Next on-call responder follows outdated steps | Link runbook updates to action items |

## IaC Post-Incident Checklist

- [ ] Services and data returned to a safe state.
- [ ] Pipelines and risky writing processes brought under control.
- [ ] State, backups, locks, and backend verified.
- [ ] Relevant commits, plans, apply logs, and audit events preserved.
- [ ] Timeline uses clear timestamps and evidence sources.
- [ ] Impact, severity, and affected resource scope documented.
- [ ] Direct causes and contributing factors distinguished.
- [ ] Analysis examined code, modules, policies, pipelines, IAM, and monitoring.
- [ ] Post-incident review focused on system improvements rather than individual blame.
- [ ] Every preventive action has an owner, due date, and acceptance criteria.
- [ ] IaC code, pipelines, policies, or runbooks updated where needed.
- [ ] Preventive actions validated by tests or drills.
- [ ] Backups and restore workflows verified.
- [ ] Lessons shared with teams owning affected consumers.
- [ ] Incident review closed only when mandatory items have clear status and trackers.

An incident yields learning value only when teams turn facts into verifiable changes. Preserving state and evidence makes investigations trustworthy; controlled recovery limits damage; root cause analysis uncovers design and operational gaps; and action items with owners and acceptance criteria genuinely strengthen preventive processes.

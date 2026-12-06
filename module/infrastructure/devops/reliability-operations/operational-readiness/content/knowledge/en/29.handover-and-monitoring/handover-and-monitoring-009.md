# Obtaining Sign-Off on Responsibility Takeover Based on Verified Competency

A handover session can wrap up with complete documentation, introductions, and contact lists while the service is still not ready for the receiving team to operate independently. Recipients may not know how to recognize critical errors, may never have executed a runbook, may lack access to essential tools, or may not know whom to call when an incident exceeds their capabilities. When responsibility transfers solely based on training attendance or signing a form, competency gaps typically surface only when production breaks.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, handover must prove that the receiving team can perform assigned operational duties within agreed scope, permissions, and support tiers. This lesson explains how to define role-based required competencies, build a competency matrix, design practical and scenario-based assessments, run shadow/reverse-shadow sessions, verify runbooks, monitoring, incident response, and access, evaluate results against criteria, and obtain sign-off on responsibility takeover with explicit conditions. The aim is transferring accountability based on observed execution capability and verifiable evidence, rather than an impression that the new team has been briefed.

## 1. What Is Competency-Based Handover?

Competency-based handover is the process of verifying that the receiving team can safely perform operations within the transferred scope, understands its authority boundaries, and can summon the right support when situations exceed that scope. The output is not merely delivered documents, but a readiness-to-take-over decision.

Operational competency encompasses knowledge, hands-on skill, tool proficiency, judgment within granted bounds, and cross-team coordination. Someone may understand the architecture yet lack capability to manage an incident; a team may be able to run a deployment yet not know how to verify data integrity after a rollback.

### 1.1. Distinguishing Milestones in Handover

| Milestone | Meaning | Typical evidence |
|---|---|---|
| Knowledge transfer | Receiving team has been supplied information and docs. | Session records, documentation, Q&A. |
| Training completed | Learners completed planned training content. | Attendance, training materials, quizzes. |
| Competency verified | Recipients execute duties against defined criteria. | Practical assessments, drills, observed runbook execution. |
| Operational acceptance | Authorized decision-maker confirms the receiving team has the capability and conditions to assume the defined scope. | Acceptance record, competency matrix, open conditions. |
| Responsibility effective | Timestamp when operational responsibility formally shifts to the receiving team per agreement. | Handover decision, rota/service catalog update, effective timestamp. |

Milestones are related yet do not substitute for one another. Attendance does not prove competency; one individual's competency does not prove full team coverage; signing receipt of documentation does not mean responsibility has shifted.

### 1.2. Questions to Answer Before Sign-Off

- Which services, environments, regions, and activities will the receiving team own?
- Which duties must run independently vs. require escalation?
- Who has practiced and passed each critical competency?
- In what environments and conditions was evidence collected?
- Do access permissions, tools, dashboards, alerts, and runbooks work?
- Does the team have shift, holiday, and after-hours escalation coverage?
- Can remaining gaps be accepted conditionally, or must transfer be delayed?
- Who holds acceptance authority and from what timestamp does responsibility take effect?

## 2. Defining Responsibility Scope and Duties to Prove

Before evaluating competency, know precisely what the receiving team must do. Scope must link to the service catalog, operational model, component/dependency map, and agreed handover responsibilities.

### 2.1. Grouping Operational Activities

| Duty group | Examples | Competency to prove |
|---|---|---|
| Observe | Monitoring dashboards, SLIs/SLOs, logs, and health. | Locating the right signals; distinguishing symptoms from impact. |
| Respond | Acknowledging alerts, triaging, and escalating. | Assessing severity, opening incidents, and engaging the right owners. |
| Operate | Restarting, scaling, rotating, or running routines per runbook. | Checking preconditions, scope, permissions, and postconditions. |
| Change | Deploying, changing configs, and rolling back. | Executing change control, verification, and recovery. |
| Recover | Backup/restore, failover, reconciliation. | Executing recovery workflows and verifying data. |
| Secure | Access reviews, secret handling, and security response. | Maintaining least privilege, audits, and containment. |
| Communicate | Status updates, support handoffs, and stakeholder notices. | Communicating impact, next updates, and clear actions. |
| Improve | Postmortems, action tracking, and runbook updates. | Logging findings, assigning owners, and tracking remediation. |

### 2.2. Scope Must Be Explicit

- Supported services and business capabilities.
- Components, dependencies, and integrations in scope.
- Environments, accounts, tenants, regions, and deployment tiers.
- Support hours, on-call schedules, and after-hours support levels.
- Operations permitted autonomously.
- Operations requiring approval or dual control.
- Operations belonging to other teams or vendors.
- Escalation conditions and response expectations.

Never assign responsibility for an operation if the receiving team lacks required permissions, tools, or support. Conversely, holding system access does not grant permission to execute every action on that system.

### 2.3. Separating Critical and Non-Critical Duties

Critical tasks are duties whose failure can cause data loss, prolonged outages, security breaches, or disrupted critical user journeys. Non-critical tasks can wait for business hours or have approved workarounds.

Classification must rely on business impact, RTO/RPO, SLOs, security policy, and operational risk. An infrequent task with severe consequences—such as database restore or handling a compromised credential—can still be a critical competency.

## 3. Building a Competency Matrix

A competency matrix maps roles to tasks, required proficiency levels, and assessment evidence. It reveals single-point-of-failure tasks known by only one person, shifts lacking qualified staff, or teams that have only observed without executing.

### 3.1. Reference Proficiency Scale

You can apply the following scale and adapt it to organizational policy:

| Level | Name | Behavioral description |
|---|---|---|
| 0 | Not yet trained | Unfamiliar with objectives, risks, or procedures. |
| 1 | Knows and explains | Can explain procedures, signals, limits, and escalation, yet has not executed. |
| 2 | Executes supervised | Can execute in test environments or under direct supervision. |
| 3 | Executes independently | Executes runbooks accurately within scope, verifies outcomes, and records evidence. |
| 4 | Coaches/evaluates | Can train others, handle complex scenarios, and review competencies. |

Required levels tie to specific tasks. Not every operator needs level 4 in every domain; however, every critical task requires adequate coverage at the independent level with suitable backups.

### 3.2. Example Competency Matrix

| Task | On-call engineer | Service operator | Service owner | Data specialist |
|---|---:|---:|---:|---:|
| Reading dashboards and assessing impact | 3 | 3 | 2 | 2 |
| Acknowledging pages and triaging alerts | 3 | 2 | 2 | 1 |
| Running routine read-only checks | 3 | 3 | 2 | 2 |
| Executing restarts/scaling per runbook | 3 | 3 | 2 | 1 |
| Deploying/rolling back applications | 2 or 3 per rota | 3 | 2 | 1 |
| Backup/restore and data reconciliation | 2 | 1 | 2 | 3 |
| Security containment/access revocation | 2 | 1 | 2 | 2 or 3 |
| Incident coordination and communication | 3 | 2 | 3 | 1 |
| Accepting residual risk | Per authority | Not by default | Per policy | Per data authority |

Levels in this table are illustrative only. Actual targets must match role descriptions, authority matrices, service criticality, and support models. Technical competency alone does not confer decision authority.

### 3.3. Team and Shift Coverage

Evaluate not only how many individuals trained, but real operational coverage:

- How many people meet the required level for each critical task?
- Does every shift have at least one person qualified for tasks needing immediate response?
- Are backups available if primary is on leave, busy, or handling another incident?
- Is there reliance on a single person or single timezone?
- Is vendor/support escalation ready where internal skills do not yet cover?
- Do response times match incident severity?

If only one person is qualified for a critical task, document the single-person dependency and mitigation. Never count someone outside the rota or lacking access permissions as available coverage.

### 3.4. Competency Matrices Need Versions and Owners

Matrices need service, revision, assessment date, role scope, maintainer, and review triggers. When architecture, runbooks, tooling, or team structures change, determine which tasks need reassessment.

## 4. Defining Pass Criteria for Each Competency

An assessment only holds value when learners know what behavior qualifies as passing and assessors apply consistent standards.

### 4.1. Structure of a Competency Criterion

Each criterion should state:

- Task and scope assessed.
- Target proficiency level.
- Scenario or execution conditions.
- Mandatory steps and guardrails.
- Expected results and postconditions.
- Critical errors causing immediate assessment failure.
- Evidence to retain.
- Assessor and confirming authority.

For example, "knows how to handle database alerts" is too vague. A criterion might require the on-call engineer to identify the affected database/region, correlate latency and connection saturation, check recent changes, open an incident at the right severity, run read-only steps in the runbook, and escalate prior to any destructive action.

### 4.2. Critical Errors and Safety Gates

Certain behaviors must trigger immediate failure even if other steps were right:

- Running commands against the wrong environment/tenant/resource.
- Bypassing approvals or exceeding granted permissions.
- Sharing secrets or sensitive data over insecure channels.
- Deleting or mutating data without verifying backups/targets.
- Continuing mutation retries when transaction state is unknown.
- Disabling alerts/security controls without authorization and expiry.
- Failing to stop when blast radius crosses scope.

Never offset a critical safety failure with high scores on other steps. Learners must be coached and retested before receiving that duty.

### 4.3. Evaluating Both Process and Outcome

Assessors should observe whether learners:

- Correctly identify targets and scope.
- Check preconditions before acting.
- Choose the right tools, identities, and permissions.
- Recognize when to pause or escalate.
- Verify postconditions from authoritative sources.
- Record timelines, evidence, and communications.
- Leave systems in a stable state.

A correct final outcome achieved by luck or constant assessor intervention does not prove independent capability.

## 5. Selecting Competency Verification Methods

No single method fits all duties. Combine knowledge checks, demonstrations, hands-on practice, shadowing, and simulations to evaluate both comprehension and execution.

| Method | Best suited for assessing | Limitations to note |
|---|---|---|
| Knowledge check/quiz | Concepts, policies, severities, RTO/RPO, escalation. | Does not prove hands-on execution skill. |
| Walkthrough | Ability to explain architecture and runbooks. | Can sound fluent verbally yet struggle in practice. |
| Demonstration | Executing tasks in safe environments. | Needs representative scenarios and observation criteria. |
| Supervised practice | Practical skills under oversight. | Does not prove independent execution. |
| Shadowing | Receiving team watches sending team handle real or simulated work. | Recipients may merely observe without engaging. |
| Reverse-shadowing | Recipients execute while sending team watches and intervenes only if needed. | Requires bounded scope and safety controls. |
| Tabletop exercise | Decisions, communications, escalation, and coordination. | Does not prove command/tool execution. |
| Simulation/game day | Responses to failure modes and runbooks. | Must control environment and blast radius. |
| Production observation | Observing operations under live conditions. | Needs change authorization, safety boundaries, and supervisor. |

### 5.1. Selecting Methods by Risk Level

Read-only dashboard checks can be assessed via demonstration. Database restores, failovers, security containment, or transaction reconciliation require controlled simulations/rehearsals and stronger evidence. Never run destructive actions on production solely to test newcomers.

### 5.2. Knowledge Checks

Verify recipients can explain:

- Service critical journeys and key dependencies.
- SLIs/SLOs and alert meanings.
- Severities, incident escalation, and communication cadence.
- Runbook preconditions, stop conditions, and expected results.
- Granted permissions and operations requiring approval.
- Data safety, backup/restore, and reconciliation.
- Security handling, secrets, and break-glass policies.
- Vendor escalation and support coverage.

Quizzes should test scenario-based reasoning, not merely memorized definitions.

### 5.3. Practical Assessment

Learners execute a clearly scoped task in a representative environment. Assessors use a rubric to log accurate steps, missed steps, assistance level, duration, and evidence. If the assessor had to prompt a critical step or step in, do not mark independent pass.

## 6. Shadowing and Reverse-Shadowing

Shadowing lets recipients observe how the current team works. Reverse-shadowing proves recipients can execute themselves while the sending team observes.

### 6.1. Preparing for Shadowing

- Pick tasks representing routine and critical operations.
- Define learning objectives and competencies to observe.
- Prepare suitable environments, access, and test data.
- Assign instructors and assessors.
- Agree on duration, scope, and stop conditions.
- Specify what must not run in production.
- Prepare observation checklists and evidence records.

### 6.2. During Shadowing

The sending engineer explains while executing:

- Which signal prompted starting.
- How they verify scope and impact.
- Why they chose this step over alternatives.
- When they stop or request approval.
- Where they verify results.
- How they log notes, tickets, and communications.

Recipients should ask questions and log assumptions or unclear steps. Assessors watch both actions and reasoning; never turn shadowing into a non-interactive monologue.

### 6.3. Reverse-Shadowing

In reverse-shadowing, the recipient acts as primary operator:

1. Read alert/request and define scope.
2. Find the right runbook and check its version.
3. Verify preconditions, permissions, and approvals.
4. Execute permitted steps.
5. Check postconditions and side effects.
6. Update tickets/incidents and send required notices.
7. Record evidence and hand back state.

The sending engineer intervenes only to block unsafe actions or breaches of agreed limits. Log every intervention; if stepping in on a critical step was required, that attempt does not prove independence.

### 6.4. Observation Volume and Variety

Do not apply a fixed repetition count to every task. Determine scenario count by risk, complexity, and variability. Critical tasks require more than one scenario or iteration when real-world conditions vary materially.

## 7. Verifying Monitoring and Alert Response Competency

The receiving team must know how to move from signals to actions, not just open dashboards.

### 7.1. Monitoring Proficiency

Recipients must demonstrate they can:

- Locate dashboards for the right service, environment, region, and time range.
- Distinguish availability, latency, error, saturation, and business metrics.
- Compare against baselines and SLOs.
- Slice by endpoint, tenant, region, or dependency.
- Spot missing telemetry or stale metrics.
- Correlate metrics with logs, traces, deployments, and incident timelines.
- Separate symptoms from causal evidence.

### 7.2. Alert-Handling Proficiency

In exercises, recipients must:

- Acknowledge the right alert within policy windows.
- Determine severity and user impact.
- Open incidents/tickets per procedure.
- Run read-only triage before mutating state.
- Follow runbooks and engage the right escalations.
- Update status/next updates for stakeholders.
- Verify recovery and record timelines.

### 7.3. Testing Routing and On-Call Coverage

Verify pages/test notifications hit the right primary and backup rotations, contact groups are active, acknowledgements register, and escalations trigger when primary fails to respond. Recipients must know how to hand over shifts and manage alerts concurrently with another active incident.

### 7.4. Never Test Alerts by Causing Uncontrolled Outages

Prefer synthetic events, test alert routes, or fault injection in approved environments. If production testing is needed, require defined scope, change approval, stop conditions, and supervision.

## 8. Verifying Runbook Proficiency

Runbooks are execution tools. Recipients must prove they can find, understand, apply, and verify them in assigned scenarios.

### 8.1. Runbook Execution Assessment

Assessors observe recipients:

- Locating the runbook from alerts/service catalog.
- Checking version, owner, and applicability.
- Reading preconditions, warnings, and stop conditions.
- Identifying the exact target resource before running commands.
- Checking permissions and approvals.
- Following steps in sequence.
- Verifying actual output and state.
- Halting when results diverge from expectations.
- Recording evidence and updating tickets.

### 8.2. Spotting Outdated Runbooks

If a recipient discovers outdated commands, broken links, missing permissions, or unclear steps, log a finding and stop safely. Never fail a learner for documentation errors if they properly spotted and escalated them; conversely, guessing and running wrong commands is a competency failure.

### 8.3. Critical Runbooks Need Rehearsal

Procedures such as restore, failover, certificate rotation, credential revocation, queue replay, and rollback need rehearsal evidence. Assess timing, coordination, permissions, data integrity, and post-action recovery.

## 9. Verifying Incident Response and Coordination

The receiving team must operate effectively under time pressure, incomplete data, and multi-team involvement.

### 9.1. Core Incident Competencies

- Recognizing and confirming incidents.
- Classifying severity per impact and policy.
- Designating an incident commander or coordinator.
- Opening incident channels and keeping timelines.
- Selecting safe containment.
- Engaging appropriate service/dependency/security/data owners.
- Updating stakeholders on cadence.
- Transitioning cleanly from mitigation to controlled recovery.
- Verifying recovery criteria and closing incidents under proper authority.
- Creating post-incident actions and preserving evidence.

### 9.2. Tabletop Scenarios

Tabletops can simulate:

- Rising database latency and connection pool exhaustion.
- Payment provider timeouts leaving transactions in unknown state.
- Expiring certificates or broken trust chains.
- Rapidly climbing queue backlogs after consumer stalls.
- Regional failovers requiring data authority decisions.
- Security alerts indicating potential credential exposure.

Assessors feed timed injects: fresh metrics, vendor updates, customer reports, or data mismatches. Recipients must state appropriate decisions, owners, actions, and communications.

### 9.3. Speed Alone Is Not Enough

A fast decision that exceeds permissions or loses data is poor competency. Rubrics must evaluate safety, scope, reasoning, escalation, and evidence alongside response speed.

## 10. Verifying Data Recovery and Continuity

For data-critical services, the receiving team must understand recovery objectives and know how to coordinate assigned procedures.

### 10.1. Backup/Restore Competencies

Recipients must know how to:

- Locate backup policies, retention, and recovery points.
- Identify which backups apply to which database/environment.
- Check encryption/key dependencies and access rights.
- Read restore runbooks and preconditions.
- Identify who approves restores/failovers.
- Execute or observe restore exercises per role.
- Check RTO/RPO and data integrity results.
- Record reconciliation, exceptions, and evidence.

Not every on-call engineer needs to restore production databases directly if outside their role. However, they must know how to initiate recovery workflows, protect data safety, and engage the right data specialists.

### 10.2. Degraded Modes and Workarounds

Verify recipients know:

- When to switch to read-only or restrict features.
- Conditions for caches/fallbacks or queue-and-process-later.
- Backlog, freshness, and manual capacity limits.
- How to separate accepted, pending, and completed states.
- Post-recovery reconciliation workflows.
- Who holds authority to toggle modes and notify users.

### 10.3. Failover and Failback

Competencies include understanding data authority, replication lag, capacity, routing, split-brain risk, failback, and post-failover validation. Recipients must understand their permission boundaries and never promote resources without authorization.

## 11. Verifying Access, Tools, and Permissions

Recipients cannot perform duties without access; yet granting broad permissions prior to competency verification creates risk. Access readiness must be verified alongside competency and authority.

### 11.1. Access Checklist

- Can log into the right accounts, tenants, and environments.
- Holds roles required for assigned tasks.
- Lacks excessive unnecessary privileges.
- Can access dashboards, logs, traces, and alerting systems.
- Can access ticketing, incident channels, and service catalog.
- Can access runbooks and evidence repositories.
- Can open vendor support cases if required by role.
- Knows how to use secret managers/break-glass per policy.
- Audit records show identities and actions logged.
- Backup contacts can assume permissions when primaries are absent per procedure.

### 11.2. Testing Permissions Safely

Verify via read-only actions or sandboxes first. For write/privileged permissions, use test resources or controlled exercises. Never test permissions by running unapproved production changes.

### 11.3. Access and Competency Are Separate Conditions

Recipients may be granted permissions yet barred from independent use until proving competency. Conversely, skilled individuals lacking access cannot yet take production shifts. Handover must verify both conditions plus authority.

## 12. Verifying Change, Release, and Routine Operations

The receiving team must handle recurring duties within scope and know how to halt under unsafe conditions.

### 12.1. Change/Release Competency

- Locate change records and verify approvals.
- Verify artifacts, versions, configurations, and scope.
- Check preconditions, dependencies, and maintenance windows.
- Execute rollouts by approved waves/runbooks.
- Watch SLIs/SLOs and stop triggers.
- Pause/cancel/roll back/forward-fix per authority.
- Verify recovery and log decisions/evidence.

### 12.2. Routine Operations Competency

Select recurring duties such as certificate expiry checks, backup status reviews, capacity reviews, queue health, access reviews, or vendor maintenance prep. Recipients must run on schedule, handle exceptions, log results, and escalate incomplete data.

### 12.3. Automation Competency

If handed operational automation, the team must know owners, triggers, identities, scope, dry-runs, idempotency, retries, stop switches, audit trails, and manual fallbacks. Proving they can push a run button is insufficient; they must know how to halt workflows before unintended side effects spread.

## 13. Designing a Competency Assessment Plan

An assessment plan covers roles, critical tasks, scenarios, assessors, criteria, and evidence. Start from the competency matrix and risks, then pick appropriate testing methods.

### 13.1. Planning Steps

1. Lock service, environment, and responsibility transfer scope.
2. List roles and critical tasks.
3. Set required proficiency levels per role/task.
4. Define coverage across personnel and shifts.
5. Choose methods: quiz, demonstration, reverse-shadow, tabletop, or simulation.
6. Author scenarios, expected results, critical errors, and safety boundaries.
7. Designate qualified independent assessors.
8. Prepare access, tools, test data, and evidence templates.
9. Run assessments, recording outcomes and assistance levels.
10. Plan remediation/retests for gaps and compile the acceptance decision.

### 13.2. Scenarios Must Be Representative

Select scenarios by failure mode and operational frequency. Include happy paths, exceptions, ambiguous states, and escalations. Avoid using only trivial cases or overly scripted walkthroughs where learners merely follow step-by-step instructions.

### 13.3. Assessment Environments

Prefer staging/recovery labs/sandboxes mirroring production. Document differences in data volume, quotas, permissions, networking, and dependencies. If a skill can only be verified in production, design controlled observation with change approval and supervision.

### 13.4. Ensuring Assessor Consistency

Assessors must share rubrics, understand critical errors, and record observable evidence. For high-risk tasks, add a second reviewer or independent assessor. If two assessors disagree, log exact disagreements and conduct supplemental review rather than averaging scores arbitrarily.

## 14. Practical Assessment Rubric

Rubrics evaluate behaviors rather than simple pass/fail checkboxes. Score across dimensions:

| Dimension | Passes when | Fails when |
|---|---|---|
| Scope | Identifies exact service, environment, resource, and impact. | Picks wrong target or ignores blast radius. |
| Preparation | Checks preconditions, approvals, backups, and dependencies. | Skips mandatory checks. |
| Tool/access | Uses proper identity, permissions, and tools. | Uses shared/admin credentials or exceeds authority. |
| Procedure | Follows runbook and sequence accurately. | Skips critical steps or guesses commands. |
| Judgment | Pauses/stops/escalates amid uncertainty. | Continues when state is unclear or thresholds breach. |
| Verification | Checks postconditions and user journeys. | Trusts exit codes alone or prematurely declares success. |
| Communication | Updates right audiences, impact, and next updates. | Fails to notify or sends inaccurate details. |
| Evidence | Logs timestamps, run IDs, decisions, and outcomes. | Actions cannot be traced. |
| Recovery/safety | Preserves data/security invariants and knows recovery paths. | Causes uncontrolled side effects. |

### 14.1. Assistance Levels

Record the exact degree of assessor help:

- No prompts or intervention needed.
- Prompted only to locate non-critical reference docs.
- Needed hints on decisions or step order.
- Assessor had to guide step by step.
- Assessor had to halt or step in to protect systems.

To achieve independent execution, learners must require zero hints on critical steps. Store assistance level alongside the result.

### 14.2. Assessment Outcomes

- `pass_independent`: met criteria independently.
- `pass_supervised`: met criteria under supervision; insufficient for independent duty.
- `partial`: passed part of the task or some scenarios.
- `fail`: did not meet criteria or committed a critical safety error.
- `not_assessed`: insufficient opportunity to assess.
- `retest_required`: needs remediation and reassessment.

Never roll `pass_supervised` into `pass_independent` when compiling acceptance decisions.

## 15. Handling Competency Gaps and Remediation Plans

Competency gaps must never be hidden or transferred on promises. Assess impact, define interim controls, and establish retest conditions.

### 15.1. Gap Categories

- Knowledge gap: does not yet grasp service, SLOs, dependencies, or policies.
- Procedure gap: does not yet know how to locate or follow runbooks.
- Tool/access gap: lacks permissions or tool fluency.
- Judgment gap: fails to spot when to pause/escalate.
- Coverage gap: insufficient qualified personnel across shifts.
- Communication gap: fails to properly update stakeholders or incident records.
- Recovery gap: unproven backup/restore, failover, or reconciliation competency.

### 15.2. Remediation Plan

Each gap requires:

- Competency/task ID.
- Individuals or team needing skill reinforcement.
- Risk if the gap persists.
- Training/practice materials.
- Instructor and assessor.
- Practice task or retest scenario.
- Due date and completion criteria.
- Temporary controls or support coverage.
- Who decides whether the gap blocks acceptance.

### 15.3. Retesting

Retests must verify the failed competency and confirm remediation worked. If a critical task failed due to an unsafe action, retest with an equivalent scenario rather than repeating a memorized sequence verbatim. Retain both old and new results to show progress.

### 15.4. When Can a Gap Be Conditionally Accepted?

Consider conditional acceptance only when the unmet task is not a hard requirement for transferred scope, a qualified backup team/owner exists, escalation coverage is active, and duties are not assigned beyond current competency. Conditions require owners, expiry, scope, and revocation triggers. Never use conditional acceptance to hand a critical task to unqualified staff.

## 16. Confirming On-Call Coverage and Support Model

One competent individual is insufficient if the rota lacks coverage when the service needs support. Acceptance must verify the combined readiness of people and schedules.

### 16.1. On-Call Readiness

- Rotation includes primary and backup per policy.
- Members are assessed for tasks matching their shift roles.
- Page routing and escalation tested.
- Shift handovers include checklists and incident/action status.
- Coverage spans holidays, after-hours, and relevant timezones.
- Contacts exist for incidents exceeding internal capability.
- Policies cover fatigue, overload, and concurrent incidents.
- Authorized decision-makers exist for containment or recovery.

### 16.2. Coverage Matrix

| Critical task | Primary coverage | Backup coverage | Gap/mitigation |
|---|---|---|---|
| Alert triage | Independent-level responders in rota | Backup responders with tested paging | Flag any under-covered shifts. |
| Application rollback | Competent release/on-call engineers | Release authority or platform support | State conditions to call support. |
| Database restore | Data specialists on rota | Recovery escalation team | Do not assign independent restore without assessment. |
| Security containment | Security on-call | Incident security lead | Record contacts and emergency authority. |
| Vendor escalation | Vendor relationship/on-call owner | Platform/service owner | Verify support entitlements. |

### 16.3. Do Not Equate "Having a Phone Number" with Coverage

Coverage confirms the responder can receive pages, holds access permissions, possesses task skills, and has escalation paths. An untested contact list does not prove a working support model.

## 17. Operational Acceptance and Responsibility Transfer Time

Acceptance is the formal decision that the receiving team can assume a defined scope under agreed conditions. It bridges competency assessment and actual transfer of accountability.

### 17.1. Acceptance Statuses

| Status | Meaning | Action |
|---|---|---|
| `not_ready` | Lacks critical competency or conditions. | Continue shadowing/training; do not transfer responsibility. |
| `ready_for_review` | Evidence gathered and awaiting reviewer/approver. | Complete assessment review. |
| `accepted` | Competency, coverage, access, and operational controls met. | Transfer responsibility at approved effective time. |
| `conditionally_accepted` | Only policy-allowed gaps remain, with clear guardrails and support. | Track conditions, expiry, and remediation. |
| `rejected` | Gaps/risks exceed tolerance or evidence is untrustworthy. | Retain current ownership and build remediation plan. |
| `revoked` | Acceptance conditions no longer hold. | Trigger escalation/transition plan and reassess. |

### 17.2. Minimum Acceptance Conditions

- Responsibility scope and authority defined.
- Competency matrix shows results for critical tasks.
- Sufficient qualified personnel in rota/coverage.
- Recipients access tools, dashboards, runbooks, and evidence.
- Alert routing and escalation tested.
- Critical runbooks rehearsed.
- Incident, recovery, and communication procedures verified.
- Gaps/exceptions documented and approved by proper authority.
- Service owner and receiving owner jointly confirm the effective date.

### 17.3. Conditional Acceptance

Conditional acceptance must specify:

- Which scope has been accepted.
- Which tasks are not yet transferred independently.
- Which team/individuals continue supporting.
- Operational limits and required approvals.
- Duration and review date.
- Conditions to upgrade to full acceptance.
- Triggers causing acceptance revocation.

Example: the receiving team takes on alert triage and routine operations, while database restores remain with the recovery team until the receiving team finishes rehearsals. This works only if the support model guarantees continuous recovery coverage and accountability is not accidentally dropped.

### 17.4. Effective Time and Handover Checkpoint

Records must state the date/time/timezone responsibility takes effect, service/environment scope, outgoing/incoming owners, on-call rota, open incidents/actions, and contact points. Do not use the end of a meeting as the effective time if rotas, access, or coverage are not yet updated.

## 18. Conducting the Handover Acceptance Session

### 18.1. Before Acceptance

- Finalize scope and competency matrix.
- Complete shadow/reverse-shadow for critical tasks.
- Collect evidence and assessment results.
- Test access, tools, dashboards, and alert routing.
- Verify on-call coverage and escalation.
- Consolidate gaps, remediation, and conditional items.
- Send materials in advance to the receiving owner and approver.

### 18.2. During Acceptance

1. Confirm service, environment, and responsibility scope.
2. Review coverage matrix across critical tasks.
3. Inspect practical assessment and scenario evidence.
4. Verify access, on-call, and escalation.
5. Review gaps, risks, conditions, and remaining support.
6. Decide accepted, conditional, not ready, or rejected.
7. Record effective time, owners, and sign-off.

### 18.3. After Acceptance

- Update service catalog and owners/contacts.
- Update rotas, paging routes, and access groups.
- Transfer tickets/actions and open incidents per agreement.
- Store evidence, decisions, and acceptance records.
- Track conditional items and retests.
- Execute hypercare/transition support per timeframe.

## 19. Hypercare and Post-Takeover Monitoring

Acceptance does not end learning. A hypercare phase helps the receiving team handle early real-world events with enhanced support while testing whether competency assessments matched live reality.

### 19.1. Designing Hypercare

- Set duration by risk and change scale, never a blanket day count across services.
- Designate a receiving lead and transition support contact.
- Maintain fast escalation to the sending team for the agreed window.
- Track incidents, alerts, manual interventions, and recurring questions.
- Review at each checkpoint and update training/runbooks.
- Set hypercare exit criteria and how to shift to routine support.

### 19.2. Responsibility Boundaries During Hypercare

Specify who acts as primary operator, who approves, and who supports. Avoid the old team silently doing all the work while dashboards claim the new team took over. Whenever the sending team executes a task belonging to the receiving team, log it to reassess competency and responsibility boundaries.

### 19.3. Post-Transfer Tracking

Evaluate:

- Are alert acknowledgements and escalations accurate?
- Are runbooks proving suitable?
- Did any tasks require unexpectedly calling the old team?
- Were there operator errors, near misses, or missing/excessive permissions?
- Are on-call workload and coverage sustainable?
- Are conditional actions progressing?

## 20. Sustaining Competency After Handover

Competencies decay when staff depart, tools change, or tasks go unexecuted for long stretches. Maintain the competency matrix as part of operational governance.

### 20.1. Reassessment Triggers

- Changes to architecture, service dependencies, or operational procedures.
- Material changes to runbooks/automation/permissions.
- Changes to incident severity models or SLO/RTO/RPO.
- Changes to on-call rosters or team ownership.
- Incidents/postmortems exposing skill gaps.
- Operators going long periods without executing critical tasks.
- Vendor/API/security policy changes.
- Adding regions, tenants, or critical journeys.

### 20.2. Revalidation

You do not have to retrain the entire team after every change. Map changes to impacted competencies/tasks, pick matching knowledge updates or practical retests, and store fresh results.

### 20.3. Knowledge Retention

- Keep runbooks with owners/versions/review dates.
- Run risk-based drills/tabletops.
- Cross-train to reduce single-person dependencies.
- Capture lessons learned from incidents and rehearsals.
- Ensure newcomers joining the rota finish the competency path before taking independent shifts.

## 21. Measuring Handover Quality

Do not measure success by training session counts or attendance percentages. Measure execution capability and post-transfer operational quality.

| Metric | Meaning |
|---|---|
| Critical competency coverage | Share of critical tasks with enough qualified personnel across rotas. |
| Independent assessment pass rate | Share of practical exercises passed without critical-step help. |
| Retest rate | Share requiring reassessment post-remediation. |
| Single-person dependency count | Number of critical tasks with only one qualified person. |
| Access readiness | Share of roles/tasks with accurate, tested permissions. |
| Alert response readiness | Test page, acknowledgement, and escalation results. |
| Runbook execution success | Share of rehearsals executed cleanly with verified postconditions. |
| Hypercare escalation rate | Frequency of unscheduled reliance on the sending team. |
| Handover-related incidents | Incidents/near misses rooted in handover gaps. |
| Conditional action closure | Share of conditional actions closed on schedule. |

Metrics need clear definitions, sources, and measurement windows. Never set arbitrary targets; targets must align with risk, service criticality, and policy.

## 22. Competency and Acceptance Record Templates

### 22.1. Competency Matrix Template

```yaml
competency_matrix:
  service: order-platform
  revision: "1.2"
  owner: receiving-operations-lead
  reviewed_at: "2026-12-01"
  roles:
    - role: primary-oncall
      required_competencies:
        - task_id: alert-triage
          required_level: 3
          critical: true
        - task_id: application-rollback
          required_level: 3
          critical: true
        - task_id: database-restore-coordination
          required_level: 2
          critical: true
    - role: data-specialist
      required_competencies:
        - task_id: database-restore
          required_level: 3
          critical: true
  coverage:
    primary_rotation_verified: true
    backup_rotation_verified: true
    single_person_dependencies:
      - task_id: database-restore
        mitigation: recovery-team-backup
```

### 22.2. Practical Assessment Template

```yaml
competency_assessment:
  id: ASSESS-ORDER-2026-021
  service: order-platform
  task_id: alert-triage
  candidate_role: primary-oncall
  scenario: database-connection-saturation
  environment: controlled-rehearsal
  assessor: operations-assessor
  assessed_at: "2026-12-01T09:30:00Z"
  criteria:
    scope_identified: pass
    impact_assessed: pass
    runbook_selected: pass
    preconditions_checked: pass
    escalation_correct: pass
    postcondition_verified: pass
    evidence_recorded: pass
    critical_safety_error: false
  assistance_level: none_on_critical_steps
  result: pass_independent
  evidence_ref: evidence/handover/ASSESS-ORDER-2026-021
```

### 22.3. Operational Acceptance Template

```yaml
operational_acceptance:
  id: HANDOVER-ORDER-2026-006
  service: order-platform
  scope:
    environments: [production]
    regions: [region-a, region-b]
    responsibilities:
      - alert-triage
      - routine-operations
      - application-release
  handing_over_owner: platform-operations
  receiving_owner: service-operations
  competency_matrix_ref: evidence/handover/competency-matrix-v1.2
  assessment_refs:
    - ASSESS-ORDER-2026-021
  access_test: pass
  oncall_coverage: pass
  critical_runbooks_rehearsed: pass
  status: conditionally_accepted
  conditions:
    - task: database-restore
      restriction: receiving_team_coordinates; recovery_team_executes
      owner: data-platform-lead
      expires_at: "2027-01-15"
  effective_at: "2026-12-05T09:00:00+07:00"
  approvers:
    handing_over_owner: approved
    receiving_owner: approved
    service_owner: approved
```

These records illustrate structure only. Never submit sample results, role names, dates, or statuses as live evidence. Acceptance must point to real assessments and access/on-call evidence.

## 23. End-to-End Example: Handing Over Order Platform to Operations

Platform currently operates Order Platform and wants to transfer routine operations and primary on-call to Service Operations. Database restores stay under Data Platform's domain expertise.

### 23.1. Locking Scope

Both sides establish that the receiving team monitors alerts, triages, runs routine checks, executes application releases per change approvals, and coordinates incidents. Database restore is a shared/escalated responsibility: the receiving team detects triggers, opens recovery incidents, and coordinates; Data Platform executes the restore.

### 23.2. Building the Competency Matrix

Critical tasks include alert triage, runbook execution, application rollback, queue inspection, data incident escalation, and stakeholder updates. Teams verify primary/backup coverage per shift and discover one weekend shift lacks someone at the independent level for application rollback.

### 23.3. Shadow and Reverse-Shadow

During shadowing, the receiving team watches Platform handle a database saturation alert. During reverse-shadow, recipients run triage in a rehearsal environment, identify the right scope, open an incident, read the runbook, inspect connection pools, and escalate to Data Platform. Assessors log results and assistance levels.

### 23.4. Resolving Gaps

Teams run an extra application rollback practice session and update the weekend rota. Database restore stays with Data Platform; the receiving team must pass recovery coordination competency and know permission boundaries. Do not assign independent restore prior to assessment.

### 23.5. Acceptance

Once access, alert routes, runbook rehearsals, and coverage are verified, both service owners sign conditional acceptance stipulating Data Platform continues restore backup coverage until the agreed review date. Effective time begins only once rotas and the service catalog are updated.

### 23.6. Hypercare

During transition, Platform joins incident reviews and operational Q&A. Every instance where the old team had to step in is logged to uncover skill gaps or missing docs. Once conditional terms are satisfied, both sides update acceptance to full status.

## 24. Evidence Required in the ORR Record

| Category | Evidence | Reviewers must verify |
|---|---|---|
| Responsibility scope | Service/environment/task boundaries and authority. | Receiving team knows exactly what it owns. |
| Competency matrix | Roles, tasks, required levels, and team coverage. | Critical tasks have sufficient shift competency. |
| Assessment plan | Scenarios, rubrics, assessors, and safety boundaries. | Assessment methods match risk. |
| Practical results | Runbook execution, reverse-shadow, and drill records. | Recipients can execute assigned tasks. |
| Critical safety | Critical errors, assistance levels, and stop behavior. | Zero out-of-bounds or unsafe actions. |
| Monitoring/alerts | Dashboard walkthroughs, page tests, and acknowledgements. | Receiving team can detect and respond. |
| Incident response | Tabletops/simulations, escalation, and communication. | Can coordinate during incidents. |
| Recovery/continuity | Restore/failover/degraded-mode exercises or role-specific coordination tests. | Knows how to execute or call the right specialist. |
| Access/tools | Access tests, roles, audits, and secret/break-glass procedures. | Holds right permissions and uses them safely. |
| On-call coverage | Rotas, primary/backup, page routing, and escalation tests. | Real-world coverage works. |
| Gaps/remediation | Skill gaps, training, retests, and temporary controls. | Gaps have owners and resolution plans. |
| Acceptance decision | Status, conditions, approvers, and effective time. | Responsibility shifts at the right time/scope. |
| Hypercare | Support plan, escalation, and exit criteria. | Transition support has bounds and owners. |

Evidence must record service, scope, environment, scenario, timestamp/timezone, assessor, candidate role, rubric version, assistance level, and artifact reference. Never store secrets, personal data, or unnecessary customer payloads in assessment records.

## 25. Acceptance Criteria for Competency-Based Handover

| ID | Acceptance condition | Evidence |
|---|---|---|
| HOV-CONTEXT-01 | Responsibility scope and authority defined. | Responsibility scope and service catalog. |
| HOV-MATRIX-02 | Critical tasks have required competency levels and owners. | Versioned competency matrix. |
| HOV-COVER-03 | Sufficient primary/backup coverage across rotas. | Coverage matrix and paging tests. |
| HOV-CRIT-04 | Critical tasks verified via appropriate practical assessment. | Assessment results and evidence. |
| HOV-SAFE-05 | Recipients know stop conditions, permission limits, and escalation. | Rubrics/observed exercises. |
| HOV-OBS-06 | Monitoring, alert routing, and acknowledgement tested. | Alert route tests and dashboard walkthroughs. |
| HOV-RUN-07 | Critical runbooks practiced and postconditions verified. | Reverse-shadow/rehearsal records. |
| HOV-INC-08 | Incident response and communication rehearsed. | Tabletop/simulation reports. |
| HOV-REC-09 | Recovery/continuity duties and specialist escalation clear. | Recovery exercise/coordination evidence. |
| HOV-ACCESS-10 | Tools/access properly scoped and audits operational. | Access tests and IAM reviews. |
| HOV-GAP-11 | Skill gaps have remediation, owners, due dates, and retests. | Remediation register. |
| HOV-ACCEPT-12 | Acceptance status, conditions, approvers, and effective time recorded. | Signed operational acceptance. |
| HOV-HYPER-13 | Hypercare and exit criteria agreed where needed. | Transition support plan. |
| HOV-REVIEW-14 | Competencies have review triggers on change. | Competency review policy. |

Never mark passing based solely on attendance, delivered docs, or handover signatures. Reviewers must verify competency matches tasks and live coverage; approvers must confirm accurate scope and authority.

## 26. Common Mistakes

**Using attendance as proof of competency.** Attendees may never have practiced. Use practical assessments and observed evidence.

**Evaluating one person and assuming the whole team is ready.** Rotas may still lack coverage. Verify primary/backup per shift.

**Testing only the happy path.** Recipients may not know when to stop. Include exceptions, ambiguous states, and escalation scenarios.

**Assessor stepping in yet still marking pass.** Fails to prove independence. Record assistance levels and require retesting.

**Granting admin access so recipients can self-teach.** Creates huge blast radius. Use least privilege and practice environments.

**Runbooks exist yet no one has run them.** Steps may be wrong or lack permissions. Run reverse-shadow and verify postconditions.

**Not testing page routing.** Skilled responders never receive alerts. Test notifications end-to-end.

**Unclear boundaries with specialist teams.** Receiving team may run restores or security actions beyond authority. Separate self-executed vs. escalated tasks.

**Conditional acceptance without expiry.** Gaps live indefinitely. Set owners, deadlines, support, and revocation triggers.

**Transferring responsibility before updating rotas.** Incidents page the wrong team. Sync effective times with service catalog and on-call schedules.

**Hypercare without boundaries.** Sending team keeps operating on behalf of receivers so nobody takes real ownership. Record primary operator and transition support roles.

**Not reassessing after changes.** Competencies and runbooks grow stale. Define competency revalidation triggers.

## 27. Checklist Before Confirming Responsibility Takeover

- [ ] Service, environment, component, task, and authority scopes defined.
- [ ] Critical tasks classified by impact and risk.
- [ ] Competency matrix includes roles, required levels, owners, and revisions.
- [ ] Coverage verified across primary/backup rotas and support hours.
- [ ] Assessors, scenarios, rubrics, and safety boundaries prepared.
- [ ] Knowledge checks never replace practical assessments.
- [ ] Shadowing and reverse-shadowing cover critical tasks.
- [ ] Recipients execute runbooks and verify postconditions.
- [ ] Monitoring/dashboards/alerts/page routing tested.
- [ ] Incident response, escalation, and communication rehearsed.
- [ ] Recovery/degraded-mode duties and specialist boundaries clear.
- [ ] Access/tools properly scoped, least privilege and audits verified.
- [ ] Critical safety errors logged and remediated; zero false passes from assessor intervention.
- [ ] Skill gaps have remediation, owners, due dates, and retests.
- [ ] Conditional items have guardrails, support, expiry, and revocation triggers.
- [ ] Acceptance approvers hold proper authority.
- [ ] Effective time synced with rotas, service catalog, and contact routes.
- [ ] Hypercare/transition support and exit criteria agreed.
- [ ] Evidence, decisions, and acceptance records stored in controlled repositories.
- [ ] Revalidation triggers defined for architecture, tool, runbook, or team changes.

Confirm responsibility takeover only once the receiving team demonstrates competency matching its assigned duties, has sufficient staff and properly scoped access, knows when to pause or escalate, and can produce evidence for its operations. Shadowing conveys experience; reverse-shadowing and simulations prove execution capability; the competency matrix shows coverage; and the acceptance record locks scope, conditions, and transfer timing. This turns handover into a verifiable operational decision sustainable after go-live.

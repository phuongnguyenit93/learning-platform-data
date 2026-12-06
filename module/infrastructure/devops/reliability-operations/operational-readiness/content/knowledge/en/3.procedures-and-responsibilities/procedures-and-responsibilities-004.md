# Establishing Review Milestones and Entry Criteria for Each Milestone

An Operational Readiness Review (ORR) should be organized around milestones with clear objectives, entry conditions, and decision authorities. When criteria are introduced right before release day, teams often discover gaps too late—such as no on-call owner, undefined SLI/SLOs, untested recovery, or missing runbooks for critical scenarios. Establishing review milestones early turns operational readiness into an integrated part of the service development lifecycle.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, this process supports pre-production service evaluation across ownership, SLI/SLOs, system capacity, alerting, runbooks, and incident response. Milestones establish evidence-based control gates to decide whether to proceed, require remediation, accept risk conditionally, or defer deployment. The ultimate goal is to ensure the service can be operated, monitored, supported during incidents, and handed over safely.

A milestone is not merely a meeting or a date on a calendar. It is a control point with defined scope, an accountable owner, conditions to begin, an evidence package to inspect, completion criteria, and a recorded decision. Missing any of these elements makes it hard for teams to know whether a milestone was truly passed or merely discussed.

## 1. Principles for Designing Review Milestones

### 1.1. Evaluate by Risk and Lifecycle

Milestones must occur early enough for teams to resolve gaps before they become release blockers. Control rigor should match service impact: a small, reversible change that does not affect data can use a streamlined process; a new service handling critical data, high traffic, or many dependencies requires fuller evidence and approvals.

Do not force a rigid schedule onto every type of change. Define mandatory milestones based on risk, change scope, and the consequences of unreadiness. Even a streamlined flow must retain an owner, impact assessment, deployment controls, and an appropriate rollback plan.

### 1.2. Distinguish Entry Criteria from Exit Criteria

- **Entry criteria:** minimum evidence that must exist before opening a review milestone. These prevent holding reviews without documentation or accountable owners.
- **Exit criteria:** outcomes required to close the milestone or advance to the next one. These clarify what work is finished, what remains open, and what decisions may be issued.
- **Blocking condition:** an issue preventing milestone passage, such as lacking on-call staffing, failing to prove recovery for critical data, or holding severe unresolved security vulnerabilities.
- **Conditional item:** a gap whose impact is understood, paired with a mitigation, accountable owner, and due date accepted by an authorized role.

Entry criteria do not mean every prior task must be perfect; they must be sufficient for reviewers to evaluate with substance. Conversely, submitting a document does not automatically satisfy exit criteria; its contents must be reviewed against actual environments, configurations, or test results.

### 1.3. Use Traceable Evidence

Each criterion should specify which evidence proves it is met. For instance, "backups exist" links to backup configuration and run history; "recoverable" requires restore test results; "alerting exists" links to rules, dashboards, and alert-delivery test results. Verbal confirmation in a meeting cannot substitute for required technical evidence.

Evidence must tie to the service version, environment, and test timestamp. Test results from an older version or non-production-like config may no longer apply. If production has accepted differences, record those differences, their impact, and how they are controlled.

### 1.4. Decisions Require Accountable Owners

Every milestone must have an organizer, evidence providers, reviewers, and a decision maker. Do not let "meeting held" or "everyone agreed" substitute for a formal decision. Decision makers need visibility into residual risks, impact severity, mitigations, and who accepts the risk.

## 2. Structuring a Milestone Definition

A milestone definition should contain the following fields:

| Field | Details to Specify |
|---|---|
| Milestone ID and name | Unique identifier, clear name, and lifecycle position |
| Objective | Which capability or risk must be evaluated at this milestone |
| Scope | Services, components, environments, change groups, and dependencies under review |
| Trigger | Event that opens the milestone, such as design completion or release preparation |
| Entry criteria | Documents, configs, test results, and roles required prior to review |
| Participants | Owners, evidence preparers, specialist reviewers, and decision makers |
| Exit criteria | Conditions for pass, conditional pass, rework, or deferral |
| Evidence | Links to sources, version, environment, timestamp, and verifier |
| Timeline | Target completion date, reviewer lead time, and backlog remediation due dates |
| Exception rules | How exceptions are logged, approved, tracked, and expired |
| Decision record | Outcome, rationale, residual risks, approver, and next actions |

Use a consistent structure across milestones so teams understand it easily and automation is feasible. Specific criteria can vary by service type, while evidence logging and decision recording remain uniform.

## 3. Roles and Responsibilities in the Process

Before scheduling reviews, identify who is responsible for preparation and who holds decision authority. One person may cover multiple roles in small teams, provided responsibilities are explicitly stated.

| Role | Key Responsibilities |
|---|---|
| Service Owner | Ultimately accountable for service scope, readiness level, resourcing, and remediation plans |
| Tech Lead / Engineering Lead | Coordinates design, implementation, integration, technical quality, and evidence delivery |
| SRE / Operations Owner | Confirms observability, SLI/SLOs, alerts, runbooks, on-call capacity, and incident handling |
| Security Reviewer | Assesses security risks, identity, permissions, data, and related exceptions |
| Platform / Dependency Owner | Confirms capacity and operational conditions of shared platforms or dependent services |
| Product / Business Owner | Confirms business criticality, acceptable behavior, and degradation impact |
| Change / Release Manager | Coordinates change windows, checks release prerequisites, and records deployment decisions |
| Incident / On-call Lead | Confirms on-call rotations, escalation, communications, and incident intake readiness |
| ORR Facilitator | Prepares agenda, checks entry criteria, logs conclusions, and tracks action items |

The Service Owner ensures gaps have assigned owners. Specialist reviewers evaluate within their domain expertise. Authority to approve releases or accept risk must be designated per organizational policy; do not assume the facilitator or meeting chair holds that authority by default.

### 3.1. Reference Responsibility Matrix

| Activity | Service Owner | Engineering | SRE/Ops | Security | Release Manager |
|---|---|---|---|---|---|
| Define scope and risk tier | A | R | C | C | I |
| Prepare design and testing | I | A/R | C | C | I |
| Prepare SLI/SLOs, alerts, and runbooks | A | R | R | C | I |
| Security evaluation | A | R | C | R | I |
| Conduct ORR and record decision | A | C | R | C | R |
| Approve residual risks | A* | C | C | C | I |
| Authorize deployment per change process | C | R | C | C | A/R* |

`A` is Accountable, `R` is Responsible, `C` is Consulted, and `I` is Informed. The `*` indicates that risk-acceptance and release-approval authorities must follow internal policy; this table is a reference template to tailor before adoption.

## 4. Milestone Model from Initiation to Handover

A reference process can comprise seven milestones. Organizations can merge or split milestones depending on scale, while preserving key control gates and never skipping entry criteria.

```mermaid
flowchart TD
    M0[M0 - Initiation and risk classification] --> M1[M1 - Scope, ownership, and design]
    M1 --> M2[M2 - Integration and operational capability]
    M2 --> M3[M3 - Pre-production validation]
    M3 --> M4[M4 - Operational Readiness Review]
    M4 -->|Approved| M5[M5 - Release approval and go-live]
    M4 -->|Needs remediation| M3
    M5 --> M6[M6 - Hypercare and operational handover]
    M6 --> DONE[Close transition phase]
```

The milestones below describe objectives, entry criteria, review contents, and exit criteria. High-risk criteria should be treated as blocking conditions per organizational policy.

## 5. M0 — Initiation and Risk Classification

M0 determines which services or changes must pass through ORR and the corresponding level of control. This milestone should occur when a new service is proposed or when a change significantly alters production operations.

**Entry criteria:**

- Request exists for a new service, major change, or bringing an existing component into production.
- A proposer and business or technical contact can explain the goal.
- Preliminary information exists on scope, users, data, and target environment.

**Review contents:**

- Identify service purpose, user groups, and intended business outcomes.
- Assess impact if the service goes down, processes incorrectly, or leaks data.
- Identify sensitive data, external dependencies, critical integrations, and applicable compliance requirements.
- Classify risk tier and choose full or streamlined review path.
- Assign Service Owner, Engineering Lead, and expected operations contact.

**Exit criteria:**

- Service profile or change request exists with initial scope and assigned owners.
- Risk classification, rationale, and list of required specialist reviewers exist.
- Milestone plan, target schedule, and list of missing information exist.

**Fail when:** accountable owner is unassigned, purpose/scope is unclear, or impact classification lacks sufficient information. Do not schedule a formal ORR for an unowned service.

## 6. M1 — Scope, Ownership, and Operational Design

M1 confirms the team understands how the service will run and who owns each piece. This is when architectural decisions that impede operations, measurement, or recovery are caught.

**Entry criteria:**

- M0 passed with Service Owner and Engineering Lead assigned.
- Description of purpose, scope, users, and risk classification exists.
- Design documentation suffices to identify core components, service boundaries, and expected dependencies.

**Review contents:**

- Define service boundaries, deployable components, entry points, APIs, data flows, and background jobs at design level.
- Inventory internal and vendor dependencies, each dependency's owner, and impact when unavailable.
- Identify data classification, data-sharing flows, access controls, and protection requirements.
- Propose SLI/SLOs reflecting business outcomes, latency, reliability, and critical paths.
- Define non-functional requirements for capacity, scalability, availability, backup, recovery, and graceful degradation.
- Define on-call model, escalation, communication channels, and responsibilities between development and operations.

**Exit criteria:**

- Service profile, architecture diagram, and dependency catalog with owners exist.
- Draft SLI/SLOs with measurement methods and planned telemetry sources exist.
- Non-functional requirements and key operational decisions are documented.
- List of design risks, open decisions, and assigned owners exists.

**Fail when:** critical components lack owners, data destinations are unknown, key dependencies lack contacts, or design prevents measuring or recovering critical business flows.

## 7. M2 — Integration and Operational Capability

M2 evaluates implementation of the design and readiness of operational mechanisms. Emphasis is on demonstrating that controls are configured and usable.

**Entry criteria:**

- M1 passed; architecture and key decisions have owners.
- Dev/integration environment and reproducible deployment exist.
- Application or component version is stable enough for integration verification.

**Review contents:**

- Verify entry-point configurations, authentication, authorization, rate limiting, and secret management.
- Verify API contracts, schemas, timeouts, retries, idempotency, and version compatibility.
- Verify data flows, datastore permissions, retention, backups, and data protection mechanisms.
- Verify schedulers, consumers, workers, concurrency, checkpoints, DLQs, and replay capability.
- Set up dashboards, logs, traces, metrics, and alerts for critical processing paths.
- Draft runbooks for common scenarios: dependency failures, backlogs, failed jobs, capacity exhaustion, expired credentials, and rollback.
- Confirm on-call schedules, escalation channels, and operational access permissions are prepared.

**Exit criteria:**

- Critical integrations run in the test environment.
- Basic dashboards and alerts exist; a transaction or job can be traced across components.
- Draft runbooks are linked to alerts and accountable owners.
- Backup, recovery, and operational permissions are configured for testing in M3.
- Open design or implementation defects are triaged by severity with remediation plans.

**Fail when:** critical entry points lack access controls, secrets are insecurely managed, severe errors cannot be detected, or responders cannot be identified when a critical component fails.

## 8. M3 — Pre-Production Environment Validation

M3 inspects evidence from an environment as close to production as possible. The goal is verifying behavior under load, during faults, and during recovery. A config existing in a repository is not enough; it must be proven to behave as intended.

**Entry criteria:**

- M2 passed with a testable deployment.
- Pre-production environment matches production on factors affecting evaluation outcomes; differences are documented.
- Test plan, suitable test data, and monitoring owners exist.
- Dashboards, logging, tracing, and alerts are deployed sufficiently to capture results.

**Review contents:**

- Run functional and integration tests across critical business paths.
- Measure load, latency, throughput, saturation, and autoscaling behavior; compare against expected demand.
- Test timeouts, retries, circuit breakers, rate limits, and degradation when dependencies fail.
- Test consumer lag, backlogs, poison messages, DLQ, replay, and duplicate handling.
- Execute backup/restore tests, verifying data integrity and recovery time against targets.
- Test alerts end-to-end: trigger conditions, payload, routing targets, priority, and action guidance.
- Drill selected runbook scenarios and confirm on-call responders have needed permissions, context, and tools.
- Verify security, production configurations, permissions, and differences between pre-production and production.

**Exit criteria:**

- Functional, load, reliability, and security test results exist per agreed scope.
- SLIs are measurable from telemetry; SLOs have appropriate targets and evaluation windows.
- Critical alerts are tested end-to-end to the right people or on-call channel.
- Recovery evidence and runbook drill results exist for critical scenarios.
- Environment discrepancies and open risks are logged, triaged, assigned owners, and given due dates.

**Fail when:** performance falls short of demand without a plan, data cannot be recovered within targets, critical alerts do not reach on-call responders, or severe integrity/security defects remain unaddressed.

## 9. M4 — Formal Operational Readiness Review

M4 is the consolidation point for evidence and formal evaluation of operability. This milestone should occur after required testing completes and before requesting release approval.

**Entry criteria:**

- M3 passed or remaining items authorized for carry-forward by an authorized role.
- Updated service profile, diagrams, entry-point/API/data-flow/background-job inventory, and dependency list exist.
- Owners, on-call schedules, escalation, SLI/SLOs, dashboards, alerts, and runbooks exist.
- Load, security, backup/restore, recovery, and drill results exist proportional to risk.
- Open issue list with severity classification, proposed handling, and owners exists.
- Materials and evidence shared early enough for reviewers to pre-read.

**Review contents:**

1. Confirm scope, architecture, owners, and dependencies accurately reflect the version planned for release.
2. Check SLI/SLOs, measurements, dashboards, alerts, and threshold breach procedures.
3. Evaluate system capacity, limits, quotas, autoscaling, and load-growth plans.
4. Check security, operational permissions, data controls, and proposed exceptions.
5. Evaluate runbooks, on-call schedules, escalation, incident communication, and response capability.
6. Check backups, restore, rollback, replay, and post-incident recovery capability.
7. Review open risks, business impact, and mitigations.

**Exit criteria:**

- Clear ORR conclusion with an accountable decision maker.
- Each criterion marked met, unmet, justified not applicable, or accepted via exception.
- Every open issue has severity, owner, due date, mitigation, and risk acceptor if needed.
- Decision on conditions to advance to M5 and which checks must re-run if changes occur.

**Fail when:** core operational capabilities lack evidence, severe risks lack mitigations, or attendees lack decision authority. A meeting ending without a recorded decision must be treated as incomplete.

## 10. M5 — Release Approval and Go-Live

M5 confirms the service is ready to deploy within a specific change window. Passing ORR is necessary but does not replace checking release state, deployment plan, and launch-time risk.

**Entry criteria:**

- M4 issued approval or conditional approval and prerequisites are met.
- Exact artifact version, commit, or image is identified and passed build/deploy pipelines.
- Change record, deployment schedule, executors, monitors, and communication channels exist.
- Rollout plan, health checks, halt criteria, and rollback or recovery procedures exist.
- Dashboards and alerts are ready for monitoring during the release window.
- Dependency owner confirmations exist if release may affect connected systems.

**Review contents:**

- Confirm production artifact and config match the reviewed version.
- Confirm migrations, feature flags, secrets, quotas, and permissions are prepared.
- Check deployment sequencing, version compatibility, and rollback capability.
- Confirm on-call responders and halt-decision authority are present or available.
- Confirm monitoring thresholds, soak windows, and stability transition criteria.

**Exit criteria:**

- Go/no-go decision tied to the change record and deployment window.
- Designated monitor holding authority to halt the rollout.
- Deployment results, health checks, and deviations recorded.
- If unsuccessful, decision to roll back, pause, or trigger response procedures.

**Do not deploy when:** artifacts differ from the reviewed version, unreviewed config changes exist, no monitor is staffed, rollback is unfeasible where risk requires it, or M4 blockers remain unresolved.

## 11. M6 — Hypercare and Operational Handover

M6 ensures operational responsibility transfers cleanly once the service runs in production. A successful deployment does not equate to completed transition.

**Entry criteria:**

- M5 approved deployment and the service is running in production.
- Hypercare staffing, service owner, and receiving operations team are in place.
- Dashboards, alerts, runbooks, on-call schedules, and communication channels are active.
- Post-release monitoring criteria and expected hypercare duration exist.

**Review contents:**

- Monitor SLI/SLOs, errors, latency, saturation, backlogs, and scheduled jobs over representative cycles.
- Verify live alerts and incident intake, triage, and escalation workflows.
- Track emerging errors, workarounds, incidents, and unresolved issues.
- Confirm runbooks and handover docs match live production behavior.
- Confirm operations owners have access, tools, dependency contacts, and permissions to execute required actions.
- Review remaining action items and transfer ownership per agreement.

**Exit criteria:**

- Service shows stable operational signals per agreed criteria, or a decision is made to extend hypercare.
- Receiving team confirms acceptance of ownership, documentation, permissions, and on-call roster.
- Open issues convert into tracked work with owners and due dates.
- Handover record exists stating steady-state effective time and escalation contacts.

**Do not close hypercare when:** alerts fail to reach the right team, no owner accepts on-call, runbooks are unusable, or severe production issues lack containment. If the service is unstable, extend hypercare or return to an appropriate remediation step.

## 12. Standardizing Decision Statuses at Each Milestone

To avoid differing interpretations across teams, standardize a set of statuses and their meanings.

| Status | Meaning | Next Action |
|---|---|---|
| PASS | All mandatory criteria met with suitable evidence | Advance to next milestone |
| PASS WITH ACTIONS | Non-blocking gaps exist; risk is understood with approved owner/due date/mitigation | Advance under recorded conditions; track to closure |
| BLOCKED | Missing entry criteria or blocking issues remain | Do not advance; supply evidence or remediate and re-review |
| DEFERRED | Milestone postponed due to dependencies, resourcing, or unready info | Update schedule, owner, and reopening criteria |
| NOT APPLICABLE | Criterion does not apply with reviewer-accepted justification | Record reason and basis of assessment |

Do not use `PASS WITH ACTIONS` to rubber-stamp a severe risk. Blocking criteria—such as inability to protect critical data, lack of required recovery, or having no incident intake team—must follow the organization's risk policy. Accepting exceptions must come from an authorized role and be clearly documented.

### 12.1. Managing Exceptions and Open Risks

Each exception should record:

- Description of the gap and affected criterion.
- Potential impact, likelihood, or risk rating per organizational method.
- Active mitigation and limits of that mitigation.
- Owner accountable for remediation and due date.
- Authorized risk acceptor, acceptance date, and acceptance scope.
- Expiration condition, re-evaluation triggers, and tracking method.

Exceptions must not stay valid indefinitely. If scope, architecture, data, load, or impact changes, re-evaluate. Risks accepted for one version or release window do not automatically carry over to subsequent releases.

## 13. Preparing the Evidence Package Before Each Milestone

An evidence package should be organized by criterion rather than dumping unindexed documents. Reviewers need to know which document proves which requirement and which version/environment it belongs to.

| Evidence Group | Example Contents | Typically Needed Milestones |
|---|---|---|
| Service profile | Purpose, scope, owners, risk classification | M0, M1 |
| Architecture and dependencies | Diagrams, APIs, data flows, background jobs, dependency owners | M1, M2, M4 |
| Security | Threat review, IAM, secrets, network policy, data classification | M1–M5 |
| Capacity and performance | Capacity model, quotas, load tests, saturation, autoscaling | M1–M4 |
| Reliability | Timeouts, retries, idempotency, circuit breakers, fault tests | M2–M4 |
| Observability | SLI/SLOs, dashboards, logs, traces, alert tests | M2–M6 |
| Recovery | Backup policy, restore tests, RTO/RPO evidence, rollback | M2–M5 |
| Operations | Runbooks, on-call rosters, escalation, incident exercises | M2–M6 |
| Release | Artifact identity, change record, rollout, health checks | M5 |
| Handover | Handover record, owner acceptance, open actions | M6 |

Documents must carry versions or timestamps. If evidence is stale, determine which changes might have invalidated it. For example, a load test taken before increasing payload sizes or changing dependencies is insufficient to prove current capacity.

### 13.1. Evidence Quality Rules

- **Relevant:** evidence directly answers the criterion under review.
- **Sourced:** reviewers can open the underlying dashboards, test runs, configs, or source records.
- **Version-accurate:** tied to target artifact, commit, config, and environment.
- **Fresh enough:** produced after impactful changes within a reasonable window.
- **Reproducible:** describes test method or generation conditions where applicable.
- **Verified:** identifies who executed and who confirmed results.

Do not place secrets, tokens, or real personal data in evidence packages. Use masked or suitable synthetic data, and ensure access to documents and dashboards complies with security policy.

## 14. Scheduling and Coordinating Milestones

Review schedules must account for evidence preparation time and reviewer lead time. Booking an ORR a few hours before release rarely leaves room to address new findings. Lock in submission deadlines, asynchronous review windows, remediation time, and final decision timing upfront.

A reference coordination cadence:

1. Service Owner opens the milestone and confirms scope, trigger, and participants.
2. Facilitator sends entry-criteria checklist and evidence submission deadline.
3. Accountable teams update records and link evidence.
4. Reviewers pre-read, log questions, and flag insufficient evidence.
5. Meeting focuses on risks, disagreements, and decisions needed.
6. Facilitator logs conclusions, action items, owners, deadlines, and approvers.
7. Service Owner confirms transition conditions and updates plans.

If entry criteria are unmet, the facilitator should postpone the milestone before holding a formal review. If gaps surface during the meeting, record `BLOCKED` or `DEFERRED` based on the issue's nature; never assume silence equals approval.

### 14.1. Tracking Progress with Criterion Statuses

At the criterion level, statuses such as `NOT STARTED`, `IN PROGRESS`, `READY FOR REVIEW`, `PASS`, `FAIL`, `NOT APPLICABLE`, and `WAIVED` can be used. `WAIVED` applies only when an approved exception links to a risk acceptance record. Criterion statuses do not replace the overall milestone decision status.

A milestone tracking dashboard should display met/unmet criterion counts, blockers, overdue actions, missing owners, and target decision dates. Do not rely solely on completion percentages because one blocking criterion can outweigh many low-risk completed items.

## 15. Handling Scope Changes and Re-Evaluation

An ORR decision is valid only for the reviewed scope and evidence. Re-evaluation must be triggered when changes significantly alter operational risk, such as:

- Changes to architecture, service boundaries, entry points, or integration protocols.
- Changes to schemas, data flows, data classification, or storage locations.
- Adding/removing critical dependencies or switching vendors.
- Changes to load profiles, quotas, concurrency, job schedules, or data sizes.
- Changes to SLI/SLOs, alerts, runbooks, owners, or on-call schedules.
- Changes to authentication, authorization, secrets, or network policies.
- Newly discovered vulnerabilities, incidents, or test results altering risk assessment.

The Service Owner and domain reviewers determine which parts require re-review. Minor changes may need supplemental confirmation for select criteria; major changes may require returning to M1, M2, or M3. Record the re-evaluation scope decision to avoid assuming old approvals cover every change.

## 16. Template Record for a Review Milestone

The template below can be used in tickets, project docs, or change management systems. Bracketed fields should be replaced with actual data.

```yaml
milestone:
  id: M3
  name: Pre-production validation
  service: "[service-name]"
  version: "[release-or-commit]"
  environment: "[environment]"
  trigger: "[event that opens this milestone]"
  owner: "[accountable owner]"
  facilitator: "[review facilitator]"
  reviewers:
    - "[engineering reviewer]"
    - "[sre-operations reviewer]"
    - "[security reviewer]"
  entry_criteria:
    - criterion: "Deployment is reproducible"
      evidence: "[build/deploy record]"
      status: PASS
    - criterion: "Monitoring and alert routes are configured"
      evidence: "[dashboard and alert test]"
      status: PASS
  exit_criteria:
    - criterion: "Load test meets agreed capacity target"
      evidence: "[test report]"
      status: IN_PROGRESS
    - criterion: "Restore test meets recovery objective"
      evidence: "[restore exercise]"
      status: NOT_STARTED
  open_risks:
    - description: "[risk description]"
      severity: "[risk rating]"
      mitigation: "[mitigation]"
      owner: "[action owner]"
      due_date: "[YYYY-MM-DD]"
      accepted_by: null
  decision:
    status: BLOCKED
    decided_by: null
    decided_at: null
    rationale: "Awaiting required validation evidence"
  next_step: "Complete validation and request review again"
```

This example is an illustrative structure, not a live configuration. Adapt fields to match the organization's work tracking tools and record retention rules. Never store secrets or credentials in milestone records.

## 17. Practical Example: Order Processing Service

Suppose a new service receives orders via API, stores data in a database, emits events for a worker to send notifications, and runs a scheduled job for payment reconciliation. The team selects the seven-milestone process because the service persists business data and depends on a payment provider.

At M0, the Product Owner describes the impact when orders cannot be created or updated; a Service Owner is assigned and risk level is assessed. At M1, Engineering maps the gateway, API, database, broker, worker, and payment provider; SRE and development propose SLIs for order-creation success rate and end-to-end processing time. At M2, the team configures permissions, timeouts, idempotency keys, retries, DLQs, dashboards, and runbooks.

At M3, the team load-tests order creation, simulates slow payment provider responses, stops consumers to measure backlog, replays messages to verify safe duplicate handling, and restores the database from backup. If the restore test misses the agreed target, M3 must be blocked even if all API tests passed. The team must remediate or submit a risk proposal to the proper authority before requesting ORR.

At M4, reviewers verify evidence from prior milestones and review owners, SLI/SLOs, alerts, runbooks, backup/restore, and open risks. Once approved, M5 verifies the exact artifact, migration, rollout, and monitors inside the release window. Post-deployment, M6 tracks order-creation rate, latency, backlog, and reconciliation jobs, and confirms operations has accepted responsibility.

This example shows later milestones depend on outcomes of earlier ones. Recovery evidence at M3 cannot be replaced with a promise to write a runbook post-release, nor does passing M4 justify skipping artifact and go/no-go checks at M5.

## 18. Common Mistakes When Setting Up Milestones

| Mistake | Consequence | Fix |
|---|---|---|
| Setting only a meeting date with no entry criteria | Reviewers receive incomplete docs and meetings cannot reach a decision | Publish checklists, owners, and evidence deadlines prior to review |
| Mixing entry criteria and exit criteria | Unclear what is required to begin versus to advance | Write the two criterion sets separately for each milestone |
| No decision maker | Meeting ends with ambiguous status | Designate approver and authority starting at M0 |
| Relying on verbal confirmations | Impossible to trace or re-verify | Link original evidence, versions, and verifiers |
| Treating every criterion equally | Blocking risks get masked by completion percentage | Classify criticality and define blocking criteria |
| Unbounded exceptions | Temporary risks become permanent | Record owner, deadline, approver, and expiration date |
| Not re-evaluating on changes | Old decisions no longer fit the changed system | Define re-evaluation triggers and review scope |
| Holding ORR too close to release day | Insufficient time to remediate issues | Plan milestones upfront and reserve remediation buffer |
| Skipping hypercare and handover | Build team walks away while operations is unready | Require M6, hypercare exit criteria, and ownership sign-off |

## 19. Completion Criteria for Establishing the Milestone Process

The process is sufficiently clear when the following conditions are met:

1. A milestone list exists tailored to the service lifecycle and risk tier.
2. Each milestone has objectives, scope, triggers, entry criteria, exit criteria, and decision statuses.
3. Preparation, review, approval, and risk-acceptance roles are clearly assigned.
4. Each criterion specifies required evidence, reference sources, and verification rules.
5. Blocking conditions, conditional items with actions, and not-applicable cases are clearly categorized.
6. Exceptions have owners, mitigations, expiration dates, and approvers.
7. Review schedules, pre-read windows, decision logging, and action-item tracking exist.
8. Triggers exist to re-evaluate when scope, architecture, data, load, or risks change.
9. Milestones exist to confirm go-live, hypercare, and post-deployment ownership handover.

When these conditions are satisfied, teams can run evidence-based ORRs and know exactly what must be completed before moving forward. Every decision to proceed or halt has a basis, an accountable owner, and an audit trail. This enables organizations to control pre-production risks and sustain operational accountability after service handover.

# Service Owner, Approver, and On-Call

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, a deployment is not merely the act of updating an artifact. It is a change that can affect users, data, dependencies, cost, and the operability of the service. To make sound decisions, a team needs to know who is accountable for the service's outcomes, who has the authority to approve a change, and who is actively monitoring and handling the system when anomalous signals appear.

These three roles are commonly referred to as the **service owner**, **approver**, and **on-call**. They may belong to the same team, yet they represent distinct responsibilities. The service owner holds long-term accountability for the health and lifecycle of the service. The approver confirms that a change meets the requirements for risk, testing, security, and release timing. The on-call is the person or group that receives alerts, assesses impact, and coordinates the initial response when the system runs into trouble.

If roles are unclear, a change may be deployed without anyone accountable for the consequences; an approver may sign off on a plan lacking sufficient evidence; or the on-call engineer may receive an alert without knowing who has the authority to decide on a rollback. Effective deployment governance requires aligning decision-making authority with corresponding accountability, information, and capability to act.

After this lesson, learners will be able to:

- Distinguish the responsibilities of the service owner, change/release approver, and on-call.
- Identify the technical, business, security, data, and platform roles that need to participate.
- Use RACI or a decision matrix to avoid gaps and overlapping responsibilities.
- Design approval gates based on risk level and change type.
- Organize on-call schedules, escalation, incident command, and handover.
- Separate change approval authority from technical execution permissions.
- Record decisions, evidence, and accountability after a deployment or incident.

## 1. Why define owner, approver, and on-call?

A deployment creates a chain of decisions: whether the change needs to be released, which artifact is used, which environment is affected, what timing is appropriate, who approves it, and who responds if the outcome falls short. These decisions do not necessarily belong to the same person.

The three roles address three different questions:

| Role | Primary question | Core responsibility |
|---|---|---|
| Service owner | Who holds long-term accountability for the service? | Health, SLOs, risk, operational roadmap, and ownership |
| Approver | Who has the authority to approve a specific change? | Evaluating evidence, policy, scope, and release risk |
| On-call | Who responds when a service or release shows anomalous signs? | Triage, containment, escalation, and recovery |

A service owner might not directly approve every deployment. An approver may be a change manager, technical lead, or someone delegated under policy. The on-call engineer can decide on emergency mitigation actions following a runbook without waiting for an approval meeting.

Good governance does not mean adding more sign-off layers. The goal is to ensure every decision has an accountable person, clear criteria, and an escalation path when the person with authority is unavailable.

## 2. What is the service owner responsible for?

The service owner is the person or group ultimately accountable for whether a service meets its business and operational objectives. This is lifecycle-wide ownership, not just during deployment.

Responsibilities typically include:

- Defining service objectives, users, and support scope.
- Maintaining the service catalog, dependency map, and contact information.
- Defining or agreeing on SLIs, SLOs, and operational metrics.
- Ensuring appropriate runbooks, dashboards, alerts, and on-call schedules exist.
- Defining acceptable risk and the service's release gates.
- Ensuring schema, API, and dependency changes have compatibility plans.
- Allocating resources for maintenance, capacity, security, and reliability.
- Tracking incidents, action items, and post-incident technical debt.
- Determining when to pause releases if the error budget or operational conditions are not met.
- Ensuring plans exist for support, recovery, and end-of-life of the service.

The service owner may delegate tasks to a technical lead, release manager, SRE, or platform team. However, delegation must clearly state the scope and does not remove overall accountability for service outcomes.

## 3. What is the approver responsible for?

The approver is an individual or group with authority to approve a specific change. They review the plan, evidence, and policy before allowing the change to proceed to the next environment or stage.

The approver needs to verify:

- Whether the change targets the right service, environment, and release window.
- Whether the artifact digest, config revision, and migration ID are clearly identified.
- Whether tests, security scans, and compatibility checks have passed.
- Whether the rollout strategy and blast radius are appropriate.
- Whether dashboards, health gates, and a rollback/roll-forward plan are in place.
- Whether dependencies and affected teams have been coordinated with.
- Whether the implementer has the appropriate permissions and capability.
- Whether any change freeze, maintenance window, or special policy applies.

Approvers do not need to re-inspect every line of code if that is not their job. They need to evaluate evidence commensurate with the risk level and know when to bring in data, security, network, or platform specialists.

A sound approval must be bound to a specific plan. If the artifact digest, environment, migration, or change scope changes after approval, the prior approval must be re-evaluated per policy rather than remaining valid by default.

## 4. What is the on-call responsible for?

The on-call is the person or group currently on shift to receive alerts and respond to operational issues. They need to understand the service well enough to determine impact severity, execute safe containment steps, and engage the right support.

Responsibilities typically include:

- Monitoring alerts and confirming whether a signal is real.
- Assessing the scope of affected users, regions, dependencies, and related releases.
- Opening an incident or sending notifications per procedure when thresholds are breached.
- Executing approved runbooks.
- Pausing a rollout or reducing traffic if authorized and conditions warrant it.
- Engaging the secondary on-call, service owner, or relevant specialists.
- Recording the timeline, decisions, actions, and outcomes.
- Verifying service stability before concluding the response.
- Performing a complete handover to the incoming shift if the incident spans shift changes.

On-call engineers should not have to solve every problem alone. A well-designed on-call model has clear escalation paths, supporting responders, and decision authority. If the on-call engineer carries responsibility without having permission to pause a rollout, access dashboards, or page someone with authority, the process becomes slow and prone to failure.

## 5. Related roles in a release

Beyond the three primary roles, a release may involve multiple participating groups:

| Role | Contribution |
|---|---|
| Product owner | Confirms business objectives, scope, and launch timing |
| Technical lead | Evaluates design, compatibility, and technical impact |
| Developer/release implementer | Prepares artifacts, configuration, and executes approved steps |
| QA/test owner | Confirms test plans, results, and acceptance criteria |
| SRE/operations | Evaluates SLOs, capacity, monitoring, and recovery |
| Security owner | Evaluates IAM, secret, network, vulnerability, or trust boundary changes |
| Data owner/DBA | Evaluates schema migrations, data integrity, backup, and recovery |
| Platform/network owner | Evaluates clusters, gateways, DNS, certificates, and shared infrastructure |
| Incident commander | Coordinates response when an incident requires multiple teams |
| Change manager | Coordinates schedules, change records, and approval policies if applied by the organization |

Not every release requires every role. The list of participants depends on the change type, blast radius, and policy. What matters is knowing in advance who must be consulted or approve when a specific risk arises.

## 6. RACI: clarifying executors and accountable owners

RACI is a way to describe responsibilities by activity:

- **R — Responsible:** the person who directly performs the work.
- **A — Accountable:** the person ultimately accountable for the outcome; there should be one A per decision or work item.
- **C — Consulted:** those who must be consulted before a decision is made.
- **I — Informed:** those who must be notified of the outcome.

Example matrix for a typical release:

| Activity | Service owner | Implementer | Approver | QA | On-call |
|---|---|---|---|---|---|
| Define release scope | A | R | I | C | I |
| Prepare artifact/config | A | R | I | C | I |
| Confirm test evidence | A | R | I | R | I |
| Assess release risk | A | C | R/A per policy | C | C |
| Approve production | C | I | A | C | I |
| Execute deployment | A | R | I | I | C |
| Post-rollout monitoring | A | R | I | C | R |
| Handle incident | A | C | I | C | R |
| Accept recovery and close incident | A | C | I | C | R/C |

This is an example; an organization may assign roles differently. Avoid assigning A to multiple people on the same decision, as it blurs who has final sign-off authority. If an activity requires two independent approvals, express them as two separate conditions—for example, service approval and security approval.

RACI also does not replace runbooks or policies. It only clarifies roles; processes still need to specify inputs, criteria, and actions.

## 7. Separating execution permissions and approval authority

Separation of duties (SoD) reduces the risk of one individual creating a change, validating it, and executing a high-impact action without independent verification.

A commonly used model:

- The release creator prepares the artifact and change request.
- CI verifies tests, scans, provenance, and digest.
- The approver evaluates evidence and approves the target environment.
- The pipeline or GitOps controller executes using a granted identity.
- On-call monitors the rollout and holds containment authority per runbook.
- The service owner is accountable for outcomes and escalation decisions.

The level of separation should match the risk. A documentation update or preview deployment can be fully automated. A destructive data migration or production IAM change may require independent review and approval from a domain owner.

Do not apply SoD mechanically to force every minor change to wait on multiple people. Overly heavy approvals push operators toward workarounds. Automate objective checks and reserve human approval for risky or hard-to-reverse decisions.

## 8. Classifying changes and approval levels

Changes can be categorized by risk level to determine appropriate gates.

| Change category | Examples | Appropriate controls |
|---|---|---|
| Standard/low risk | Small, repeatable changes with a proven procedure | Pre-approved policy, CI gates, and audit |
| Normal | Routine application changes to production | Test evidence, service approval, or release policy |
| High risk | Database migration, network, IAM, certificate, or multi-service change | Domain review, staged rollout, and additional approval |
| Emergency | Resolving an ongoing high-impact incident | Emergency authorization, documented rationale, and retrospective |

Classification must consider blast radius, data sensitivity, rollback feasibility, dependencies, timing, and automation maturity. A few lines of code can still carry high risk if they alter authorization or a shared schema.

Standard changes should only be pre-approved when the scope and conditions are specifically defined, have a stable execution history, and still retain a stop mechanism when preconditions fail.

## 9. Approval gates in a CI/CD workflow

Approvals should sit where sufficient evidence exists for the approver to make a decision. A pipeline can use these gates:

1. **Artifact gate:** valid digest, signature, and provenance.
2. **Quality gate:** tests, scans, and policy checks pass.
3. **Environment gate:** environment, capacity, and dependencies are ready.
4. **Compatibility gate:** migrations, APIs, and configs are compatible with the running version.
5. **Change gate:** scope, schedule, and owner are confirmed.
6. **Production approval:** an authorized person approves the specific plan.
7. **Health gate:** rollout proceeds only when SLIs and business metrics pass.

An approval request needs to display the service, environment, release ID, artifact digest, config revision, migrations, traffic scope, risks, test evidence, dashboards, and recovery plan. The approver must know what will happen when clicking approve.

If conditions change after approval—for instance, the digest changes or a migration is added—the workflow must re-run checks and require a new approval when policy dictates.

## 10. Decision authority during rollout

Not every decision during a rollout needs to wait for the same person.

| Situation | Typical decision maker | Action |
|---|---|---|
| Preflight fails | Pipeline policy / implementer | Stop before making changes |
| Canary metric breaches threshold | Policy-driven automation or on-call | Pause or reduce traffic |
| High-impact business error | On-call + service owner | Containment, escalation, rollback/roll-forward |
| Migration risks data loss | Data owner + service owner | Halt data step and choose recovery option |
| Certificate or network failure | Platform/security owner | Remediate at the owning layer |
| Release needs traffic expansion | Approver or release owner per policy | Approve next stage |
| Severe multi-team incident | Incident commander | Coordinate priorities and incident decisions |

Pause, rollback, and emergency action authorities must be defined upfront. On-call may need permission to halt a rollout immediately when SLOs are violated; approval of a new release must never obstruct containment actions authorized by policy.

## 11. Designing on-call schedules and coverage

A good on-call schedule must cover the hours the service requires support and match the team's response capacity.

Elements to define:

- Primary on-call and secondary on-call.
- Shift hours, time zones, and holidays.
- Scope of services or components owned by each rotation.
- Target response times by severity level.
- Communication channels and escalation when alerts go unacknowledged.
- Substitutes for planned leave or unavailability.
- Coverage for regions or dependencies in other time zones.
- Limit on the number of services one person covers simultaneously.
- Shift-to-shift handover procedure.

Primary typically receives and handles the initial alert. Secondary assists when an incident is complex, primary does not respond, or additional expertise is needed. Critical services may require dedicated platform, database, or network on-call rotations.

Schedules must be published in an easily accessible place and synchronized with the alerting system. Do not store schedules solely in static documentation without an owner keeping them updated.

## 12. Alerts, severity, and escalation paths

Alerts need to state what problem is occurring, the impact level, and the next action. A good alert links to dashboards, runbooks, and the service owner.

Example severity classification:

| Level | Impact | Response |
|---|---|---|
| SEV1/Critical | Widespread outage, data loss, or severe security risk | Trigger incident response immediately, page incident commander |
| SEV2/High | Major degradation, failure of a critical business flow, or many users affected | Primary on-call handles and escalates early |
| SEV3/Moderate | Limited impact with a workaround available | On-call or owner handles within target SLA |
| SEV4/Low | Warning without immediate user impact | Create tracking task and resolve on schedule |

Severity should be based on user and business impact, not merely alert type or Pod restart counts. A minor bug in an internal system can be SEV1 if it exposes sensitive data; a high-CPU alert may not yet be an incident if SLOs are still met.

Escalation paths need clear conditions: how long before escalating on no response, which severity warrants paging secondary, and when to engage the service owner, security, or incident commander. Emergency communication channels must be tested periodically.

## 13. Incident commander and multi-team coordination

When an incident requires multiple teams, the incident commander (IC) coordinates activities so technical responders are not distracted by status updates, paging people, and maintaining the timeline.

The IC is typically responsible for:

- Setting response objectives and prioritizing impact reduction.
- Assigning leads for each workstream.
- Maintaining the timeline and decision log.
- Coordinating communication across service, platform, security, and business teams.
- Ensuring someone handles communications per policy.
- Tracking action items and re-evaluation checkpoints.
- Explicitly transferring command if shifts change or personnel rotate.

The IC does not have to be the person who knows the codebase deepest. Technical responders (technical leads) propose and execute technical mitigations; the IC coordinates and maintains the big picture. For security or data incidents, security/data owners must be brought in following dedicated procedures.

One person may wear multiple hats during a small incident, but as the number of teams and decisions grows, roles must be separated to prevent overload.

## 14. Shift handover and ownership transfer

An incident or rollout can span multiple shifts. Handover must ensure the incoming responder understands the status, risks, and next actions without reconstructing the entire history.

A handover should include:

- Incident/release ID and severity level.
- User impact and current scope.
- Service status, revision, artifact, and config.
- What has been tried and the outcomes.
- Decisions already made and who holds accountability.
- Open risks and unverified assumptions.
- Next actions, owners, and deadlines.
- Dashboards, logs, runbooks, and communication channels.
- Conditions for escalation or closing the incident.

The outgoing responder must confirm that the incoming responder has acknowledged taking over. Merely posting a message or updating a ticket without acknowledgement can leave a coverage gap.

Service ownership must also be transferred when teams reorganize or a service moves to another group. The transfer must cover repositories, deployment permissions, alert routing, on-call rotations, SLOs, dependencies, and recovery documentation.

## 15. Emergency changes and break-glass

During a severe incident, an emergency change outside the normal release schedule may be necessary. The emergency change process must enable rapid action while preserving boundaries and evidence.

A reference workflow:

1. Determine the impact and emergency rationale.
2. Engage a person with emergency authorization under policy.
3. Record the service, environment, artifact/config, and intended action.
4. Use a time-bound, scope-limited break-glass identity.
5. Perform the minimum containment or recovery action required.
6. Verify the outcome and monitor for side effects.
7. Revoke emergency permissions upon completion.
8. Record the change record and hold a post-incident retrospective.

Break-glass should never be an uncontrolled shared account. It requires strong authentication, auditing, short TTLs, alerts upon use, and post-event review. Whenever possible, one person should execute and an independent person should oversee high-impact actions.

An emergency process does not exempt teams from recording evidence. Documentation may be finalized immediately after the service stabilizes if recording beforehand slows containment, but it must never be skipped.

## 16. Service catalog and ownership metadata

The service catalog is the lookup directory for each service's operational information. A useful record should include:

| Field | Contents |
|---|---|
| Service name/ID | Unique identifier |
| Description | Purpose and business flows served |
| Business owner | Person accountable for the business domain |
| Technical/service owner | Team holding technical accountability |
| Primary/secondary on-call | Rotation and contact details |
| Approver group | Group authorized to approve changes |
| Repositories | Source, config, and IaC repositories |
| Runtime | Cluster, namespace, account, region |
| Dependencies | Databases, queues, APIs, and platform services |
| SLO/SLI | Reliability targets and measurement methods |
| Runbooks/dashboards | Operating procedures and observability links |
| Data classification | Data sensitivity tier |
| Recovery objectives | RTO, RPO, and recovery plans |
| Escalation path | Support groups and engagement conditions |

Metadata must have an owner and a review date. A stale service catalog can be more dangerous than having none, because alerts will page the wrong people or deployments will rely on outdated permissions.

Automated checks should validate required fields, detect services lacking on-call rotations, dashboards, or runbooks, and alert when ownership becomes invalid.

## 17. Aligning the service owner with SLOs and error budgets

The service owner should use SLOs to gauge release risk. If a service is burning its error budget rapidly, the team can slow down release velocity or require stricter controls.

Principles:

- SLOs reflect user experience or critical business outcomes.
- Error budgets indicate how much failure remains acceptable within the measurement window.
- Release gates should evaluate SLO status before and after deployment.
- Canaries should compare the new version's metrics against the baseline.
- A release that degrades SLOs requires a clear continue, pause, or rollback decision.
- Pausing releases must have an owner, a re-evaluation time, and criteria to resume.

Do not use the error budget as a single number that automatically blocks every change. An urgent security patch may need to deploy even when the error budget is exhausted; in that case, evaluate overall risk and choose a strategy that minimizes blast radius.

## 18. Recording decisions and audit trails

A deployment decision must remain traceable days or months later. An audit trail does not merely record who clicked approve; it must show what they approved and based on what evidence.

Information to retain:

- Change/release ID.
- Service and environment.
- Artifact digest, config revision, and migration ID.
- Requester and implementer.
- Approver, timestamp, and applicable policy.
- Test, scan, compatibility, and health evidence.
- Rollout scope and observation duration.
- Any pause, resume, rollback, or roll-forward events.
- Linked incidents and action items, if any.
- Final outcome and who accepted the release.

Audit logs must be protected against unauthorized modification or deletion and comply with retention policies. Do not store unnecessary secrets, tokens, or personal data in change records.

## 19. Example: coordinating a Checkout API release

A team prepares to release Checkout API version 4.2.0. The change includes a new endpoint, a migration adding a `payment_reference` column, and a payment provider integration.

**Service owner:** The Checkout team is accountable for the checkout success SLO, dependency map, migration compatibility, runbooks, and on-call schedule. The owner confirms the release has a risk mitigation plan and dependent teams have been notified.

**Implementer:** The developer/release engineer builds the artifact, runs tests and scans, verifies the digest, and prepares the config revision. CI generates the release record and deployment plan.

**Approver:** The release approver reviews test evidence, migration plan, capacity, canary scope, dashboards, and the rollback/roll-forward plan. The data owner is consulted on the migration; the security owner reviews credentials and callback endpoints. The approver authorizes the production canary per policy.

**On-call:** The primary on-call monitors checkout success, payment authorization, latency, error rate, and queue lag. If metrics breach thresholds, the on-call pauses the rollout, reduces traffic, or triggers the containment runbook. Secondary is paged if database or payment integration investigation is required.

**Incident commander:** If an issue affects multiple services or requires multiple teams, the IC coordinates workstreams, the timeline, and status updates. The technical lead proposes mitigations; the service owner confirms risk tolerance and the recovery direction.

**Closure:** Once the rollout reaches 100%, business flows remain stable through the observation window, and no related alerts fire, the service owner or delegate accepts the release. The change record captures the digest, approver, outcome, and remaining action items.

This example shows that approval, execution, and on-call are linked yet distinct responsibilities. One person may fill several roles in a small team, but authorities and decisions still need to be clearly recorded.

## 20. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Service lacks a clear owner | No one is accountable for SLOs, dependencies, and recovery | Register owner in the service catalog |
| Approver rubber-stamps requests | Scope and risk are never evaluated | Provide release evidence and decision criteria |
| On-call lacks containment authority | Time is lost waiting for approval while impact grows | Define pause/mitigate authority in runbooks |
| Same person creates and approves all high-risk changes | Lack of independent verification | Apply risk-tiered SoD |
| Requiring approval for every minor change | Slows releases and encourages workarounds | Pre-approve policy-backed standard changes |
| No secondary on-call | Incidents stall when primary is unavailable | Design escalation and backup coverage |
| Alerts lack owners or runbooks | Time wasted finding responders and investigating | Link alerts to service metadata |
| Handover without acknowledgement | Incidents can be left unmonitored | Use checklists and explicit acknowledgement |
| Break-glass credentials do not expire | Emergency access becomes permanent access | Enforce TTL, audit, and revocation |
| Rollback decisions are not recorded | Hard to understand rationale and repeat mistakes | Maintain decision logs and incident timelines |
| RACI has multiple Accountable roles | Unclear who makes the final call | One A per work item/decision |
| Stale ownership metadata | Alerts and approvals route to the wrong team | Periodic reviews and automated checks |

## 21. Release and operations governance checklist

### Ownership and accountability

- [ ] Service has a business owner and technical/service owner.
- [ ] Approver group and scope of authority are defined.
- [ ] Primary/secondary on-call have schedules and escalation paths.
- [ ] RACI or decision matrix has one Accountable per decision.
- [ ] Data, security, platform, and dependency owners are identified.

### Approval and release

- [ ] Change request is linked to service, environment, and release ID.
- [ ] Artifact digest, config revision, and migration ID are explicit.
- [ ] Test, scan, compatibility, and health evidence are available.
- [ ] Approval matches the risk tier and is bound to a specific plan.
- [ ] Emergency changes have a policy and break-glass procedure.
- [ ] Pause, rollback, and escalation authorities are defined beforehand.

### On-call and incident response

- [ ] Alerts include severity, owner, dashboard, and runbook.
- [ ] Primary/secondary coverage is verified.
- [ ] Incident commander and technical lead roles are clear.
- [ ] Handovers record status, decisions, and next actions.
- [ ] On-call holds appropriate containment authority.
- [ ] Post-incident timeline, retrospective, and action owners exist.

### Governance and audit

- [ ] Service catalog contains up-to-date metadata.
- [ ] SLOs, error budgets, and release gates are linked.
- [ ] Audit records capture actor, approver, timestamp, and evidence.
- [ ] Permissions follow least privilege.
- [ ] Ownership and approval policies are reviewed periodically.
- [ ] No unnecessary secrets or sensitive data are stored in change records.

## 22. Conclusion

The service owner, approver, and on-call form three essential pillars of accountability in deployment governance. The service owner holds long-term accountability for service health and risk; the approver confirms a specific change meets policy and carries appropriate evidence; the on-call responds to operational signals, handles containment, and escalates during incidents.

Roles are only effective when paired with clear authority, information, and processes. RACI clarifies executors and accountable owners; risk tiering selects the right approval level; on-call schedules and escalation ensure timely response; incident command and handover sustain coordination; audit trails enable traceability of decisions. When ownership is maintained throughout the service lifecycle, releases can move quickly while retaining clear accountability and recoverability.

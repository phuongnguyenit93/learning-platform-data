# Defining the Scope of Responsibilities Handed Over Between Teams

A service may be built by one team, deployed by a platform team, operated by an SRE team, and supported for end users by a service desk. When a service transitions from a project to production, or when part of its operations moves to another team, it is critical to clearly define who is responsible for each activity. Simply sending over a runbook and announcing a "handover" can leave tasks like receiving alerts, approving changes, managing access, contacting vendors, or restoring data without an owner.

**Handover** is the controlled transfer of a scope of work, execution permissions, information, and operational obligations from a handing-over team to a receiving team. Handover does not automatically transfer all responsibilities for quality, architecture, business risk, or product decisions. Responsibilities that are retained, transferred, or shared must be explicitly documented so there are no gaps or assumptions that the other team is handling them.

In Operational Readiness, defining the handover scope requires clarifying which service is being transferred, which activities are in scope, what permissions and tools are included, the acceptance criteria, escalation contacts, and retained responsibilities. The Operational Readiness Review (ORR) needs evidence that the receiving team understands, has the capability for, and has accepted the specific scope.

## 1. Objectives of Defining the Handover Scope

A good handover should answer:

1. Exactly which components, environments, and activities are being handed over?
2. Which items does the handing-over team continue to be responsible for?
3. Which tasks does the receiving team have the permissions and capability to perform?
4. Which tasks require coordination or approval from both teams?
5. Who is responsible when an incident crosses team boundaries?
6. Which documentation, tools, access permissions, and operational data must be handed over?
7. What conditions prove that the receiving team is ready?
8. When do the transferred responsibilities take effect, and who confirms this?
9. During the transition period, how are escalation and support from the previous team organized?
10. What is the process for handling scope changes or responsibility disputes after handover?

The outcome is not just a list of team names. There must be a service boundary, responsibility matrix, acceptance record, contact route, knowledge transfer evidence, and an effective date.

## 2. Distinguishing Service Ownership from Operational Responsibility

A service typically involves multiple types of responsibility:

- **Service ownership:** overall accountability for the service's objectives, quality, risk, and lifecycle.
- **Product/business ownership:** deciding value, feature priorities, and acceptable business impact levels.
- **Engineering ownership:** designing, developing, fixing bugs, and maintaining software correctness.
- **Platform/infrastructure ownership:** provisioning and operating shared infrastructure, runtimes, networks, or platforms.
- **Operational responsibility:** monitoring, receiving alerts, handling incidents, executing runbooks, and maintaining day-to-day operations.
- **Data ownership:** accountability for data meaning, quality, usage rights, and lifecycle.
- **Security responsibility:** access control, handling security events, and meeting security requirements.

These roles may reside within the same team in a small organization or be divided in a larger organization. The key point is not to assume that transferring operational responsibility automatically transfers service ownership or business decision-making authority.

For example, SRE may take over on-call duties, monitoring, and incident coordination; the development team still owns the code, fixes defects, and evaluates logic changes. The Service Owner remains responsible for SLOs and risk acceptance within their authority.

## 3. Identifying Handover Objects and Boundaries

Before assigning responsibilities, identify the exact objects being handed over:

- Service name and service tier.
- Environments: production, staging, DR, or sandbox.
- Regions, clusters, namespaces, accounts, and tenants.
- APIs, workers, jobs, queues, and integrations.
- Databases, schemas, storage, and data pipelines.
- Dashboards, alerts, logs, traces, and monitoring rules.
- Runbooks, automation, and deployment pipelines.
- Secrets, certificates, service accounts, and administrative permissions.
- On-call schedules, support routes, and vendor contracts.
- Daily, weekly, monthly, or event-driven operational activities.

The boundary must state both what is **in scope** and what is **out of scope**. For example, the operations team may be responsible for restarting workers according to a runbook, but must not unilaterally modify business rules or run destructive migrations.

Do not use vague phrases like "the entire system" without a component inventory. For shared dependencies, specify which team operates the platform and which team is responsible for the service's configuration and integration.

## 4. Categorizing Responsibilities by Activity

The scope should be divided into work domains to avoid omissions:

| Domain | Examples of activities to assign |
|---|---|
| Service operation | Monitoring health, handling failed requests, checking status |
| Incident management | Receiving pages, triaging, coordinating, updating, and recovering |
| Problem management | Root cause analysis and tracking corrective actions |
| Change/release | Scheduling, approving, deploying, rolling back, and verifying |
| Capacity/performance | Monitoring load, quotas, saturation, and forecasting |
| Data operations | Backup, restore, reconciliation, retention, and data correction |
| Security/access | Access reviews, credential rotation, security incidents |
| Observability | Dashboards, alert rules, log/trace pipelines, and telemetry quality |
| Vendor/dependency | Opening cases, escalating, tracking SLAs, and coordinating changes |
| Continuity/DR | Failover, recovery exercises, and verifying RTO/RPO |
| Customer support | Receiving requests, sending notifications, and handling tickets |
| Governance | SLO reviews, risk acceptance, audit evidence, and service reviews |

Every activity must have one ultimately accountable point of contact. Multiple teams may execute different steps, but do not leave a critical activity marked merely as "shared" without a designated coordinator.

## 5. Identifying Transferred, Retained, and Shared Responsibilities

A handover matrix should distinguish three states:

- **Transferred:** the receiving team assumes primary responsibility from a defined effective time.
- **Retained:** the handing-over team or another owner continues to hold responsibility.
- **Shared / coordinated:** two or more teams have related tasks; handoff points and the coordinator must be clearly specified.

Example:

| Activity | Before handover | After handover | State |
|---|---|---|---|
| Receiving alerts and pages | Development team | SRE/on-call | Transferred |
| Fixing code defects | Development team | Development team | Retained |
| Restarting workers per runbook | Development team | SRE/on-call | Transferred |
| Changing business rules | Product + engineering | Product + engineering | Retained |
| Approving production changes | Service Owner/Change Approver | Per change policy | Retained or shared per policy |
| Investigating database-related incidents | App team + DBA | SRE coordinates, DBA handles database, app team analyzes code | Shared |
| SLOs and risk acceptance | Service Owner | Service Owner | Retained |
| Updating runbooks | App team | SRE operates, app team conducts technical review | Shared |

This table is only an example. Each organization must tailor it to its operating model and actual permissions.

## 6. Using RACI to Clarify Roles

RACI is a way to describe roles within each activity:

- **R — Responsible:** the person/team directly performing the work.
- **A — Accountable:** the person ultimately accountable for the outcome; there should be one clear A per activity.
- **C — Consulted:** teams that need to be consulted before or during execution.
- **I — Informed:** teams that need to be notified of outcomes or changes.

Example RACI for several post-handover activities:

| Activity | Service Owner | SRE/Operations | Engineering | Security | Data/DBA |
|---|---|---|---|---|---|
| Receiving alerts and triaging | I | A/R | C | C when relevant | C when relevant |
| Fixing application defects | I | C | A/R | C if security | C if data |
| Executing database restore | A per policy | R or coordinates | C | C | R |
| Approving business risk | A | C | C | C | C |
| Access review | A per policy | R | C | R/C | C |
| Updating operational runbooks | A | R | R/C | C | C |

RACI must be read alongside procedures and authorities. RACI does not grant production permissions on its own or replace approval workflows. If multiple teams are Responsible, it must still specify who coordinates and who verifies completion.

## 7. Defining Decision Boundaries and Execution Permissions

Responsibility is only realistic when paired with appropriate permissions. For each activity, define:

- Who can view metrics, logs, traces, and operational data?
- Who can restart, scale, drain, or shift traffic?
- Who can modify configurations and feature flags?
- Who can deploy or roll back releases?
- Who can access databases and perform restores?
- Who can rotate secrets/certificates?
- Who can open vendor cases or share evidence?
- Who approves high-risk operations?
- Who has the authority to declare an incident, DR, or emergency change?

Assign permissions according to least privilege and separation of duties. The receiving team needs sufficient permissions to perform the duties they have taken on; do not grant broad permissions merely to work around process friction.

If an action requires approval from another team, specify the approver, request channel, response time, and how to proceed if the approver is unavailable.

## 8. Defining Handoff Points Between Teams

Many issues occur at responsibility boundaries:

- SRE detects increased latency, but only the app team can fix the query.
- The app team sees timeouts, but the network team manages routing.
- The DBA restores the database, but the app team must verify business invariants.
- Security isolates a credential, but the service owner decides the degraded service level.
- A vendor confirms an outage, but an internal team is responsible for customer communication.

For each interface, document:

- Triggers or conditions for handing off work.
- Information that must be provided during the handoff.
- The receiving team and acknowledgement deadline.
- The coordinating team when multiple dependencies fail simultaneously.
- Who decides on actions with broad impact.
- Conditions for closing or transferring back to another team.
- Where status and evidence are recorded.

Do not let incidents bounce back and forth simply because each team believes the cause lies outside its scope. An incident coordinator or Service Owner must hold responsibility for maintaining the overall picture.

## 9. Dividing Responsibilities in Incident Management

Handover must clarify who executes each incident phase:

1. Detection: who owns the alerts and detects events?
2. Acknowledgement: who receives and acknowledges pages?
3. Triage: who classifies severity and assesses blast radius?
4. Coordination: who acts as the Incident Commander?
5. Investigation: which team analyzes each dependency?
6. Mitigation: who has the authority to execute impact-reduction actions?
7. Recovery: who verifies that the service and data have recovered?
8. Communication: who updates customers, business stakeholders, and support?
9. Closure: who confirms the incident is resolved?
10. Follow-up: who owns the problem record and corrective actions?

SRE may coordinate the incident while engineering, DBA, and security handle domain-specific remediation. The Incident Commander does not necessarily have to be the person directly running commands.

## 10. Dividing Change and Release Responsibilities

After handover, clarify:

- Who registers the change and defines its scope?
- Who assesses risk and dependencies?
- Who approves according to the change policy?
- Who prepares artifacts and release notes?
- Who executes the deployment?
- Who monitors the observation window?
- Who decides on a rollback?
- Who updates the service inventory and runbooks?
- Who communicates outcomes and closes the change?

A common model is that engineering owns the code and release artifacts, platform/operations provides the deployment mechanism and monitoring, and the Service Owner or approver makes decisions according to policy. However, no single model fits every organization; the agreed model must be explicitly documented.

## 11. Dividing Data Responsibilities

Data often flows across multiple systems and teams. The handover must define:

- Data Owner: accountable for data meaning, usage rights, and data quality.
- DBA/Data Platform: responsible for operating the engine, backups, and restores within scope.
- Engineering: responsible for read/write logic and schema migrations.
- Operations: responsible for monitoring assigned jobs, pipelines, and alerts.
- Security/Privacy: defines protection requirements, retention, and data incident handling.
- Business Owner: confirms reconciliation and business correctness.

For example, SRE may initiate an approved restore procedure, but must not unilaterally decide to delete or modify business data. The Data Owner/Business Owner must verify data validity after recovery.

## 12. Dividing Security and Access Responsibilities

Do not let a handover result in lost ownership of security controls:

- Who approves production access?
- Who grants, revokes, and reviews permissions?
- Who manages secrets, certificates, and keys?
- Who handles security alerts?
- Who decides to isolate a workload or credential?
- Who works with the SOC and incident response?
- Who retains evidence for audits?
- Who is responsible for regulatory notifications?

The receiving team may operate access workflows, while Security/IAM retains policy control. Responsibilities for break-glass access, emergency permission durations, and post-use audits must be defined.

## 13. Monitoring Scope After Handover

Monitoring is part of operational responsibility, but ownership of each layer must be defined:

- Service-level SLIs/SLOs and business metrics.
- Infrastructure metrics and platform health.
- Application log/trace instrumentation.
- Alert rules, routing, and escalation.
- Dashboards and access permissions.
- Telemetry pipelines and retention.
- Synthetic checks and end-to-end probes.
- Alert tuning, suppression, and reviews.

One team may operate the monitoring platform while the service team remains responsible for defining metrics with business meaning. The handover must record who creates rules, who approves thresholds, who receives pages, and who investigates when telemetry drops.

Do not treat the mere existence of a dashboard as proof that monitoring has been handed over. Alert routes, owners, notifications, and handling procedures must be verified.

## 14. Inventory of Documentation and Assets to Hand Over

Handover documentation must be sufficient for the receiving team to operate without relying entirely on the previous team's memory.

The inventory typically includes:

- Service overview and architecture diagrams.
- Dependency maps and data flows.
- Service catalog, owners, and support tier.
- SLIs/SLOs, error budgets, and alert catalog.
- Runbooks, playbooks, and troubleshooting guides.
- Incident history and known errors.
- Deployment/change/rollback procedures.
- Backup/restore and DR plans.
- Capacity, quotas, and performance baselines.
- Security controls, access models, and threat considerations.
- Vendor contract references, support tiers, and contact routes.
- On-call rosters, escalation trees, and communication plans.
- Dashboards, log queries, trace views, and synthetic checks.
- Risk register, limitations, and open exceptions.
- Maintenance windows, batch schedules, and operational calendars.

Each document needs an owner, version, review date, and canonical storage location. Do not hand over disconnected copies without pointing to the source of truth.

## 15. Handing Over Access and Tools

The receiving team must verify they can access:

- Monitoring, alerting, and incident management systems.
- Production consoles and deployment systems according to their role.
- Logs, traces, metrics, and audit events.
- Runbook/documentation repositories.
- Secret managers and certificate workflows according to permissions.
- Backup/restore consoles or request procedures.
- Change management systems and the service catalog.
- Vendor portals and support cases.
- Contact directories and paging systems.

Verify permissions using actual accounts and roles. Do not use the handing-over person's personal credentials to prove the receiving team is ready.

After the transfer, revoke temporary permissions no longer needed by the project team in accordance with the access policy. If the previous team still needs access to support hypercare, grant scoped, time-bound permissions.

## 16. Knowledge Transfer and Capability Verification

Knowledge transfer may include:

- Architecture walkthroughs.
- Dashboard and alert demonstrations.
- Runbook walkthroughs.
- Incident simulations or tabletop exercises.
- Deployment/rollback rehearsals.
- Backup/restore walkthroughs.
- Reviews of dependencies and vendor escalation.
- Explanations of known issues and workarounds.

Holding a presentation alone does not prove the receiving team can execute. Recipients should be asked to perform representative tasks or walk through key decisions.

For example, the receiving team should demonstrate that they can locate alerts, identify the service owner, open a runbook, check health, contact the right dependency owner, and log an incident. For high-risk operations, conduct walkthroughs or simulations in safe environments only; do not test directly on production without change approval.

## 17. Handover Acceptance Criteria

Acceptance criteria must be agreed upon before transferring responsibility. They may include:

- Scope and responsibility matrix approved.
- Service inventory and dependency map accurate.
- Owners and escalation routes designated.
- On-call coverage aligned with the service tier.
- Receiving team holds the minimum required access permissions.
- Runbooks and dashboards are usable.
- Alert routes and paging tested.
- Backup/restore and recovery processes have appropriate evidence.
- Known issues, defects, and risks disclosed.
- Receiving team has completed knowledge transfer.
- Receiving team confirms capability to perform transferred duties.
- Handover record includes an effective date and accepting approver.

Do not accept a handover merely because documents were sent. If gaps remain, make an explicit decision: resolve before acceptance, accept conditionally with mitigations and deadlines, or reject/reschedule.

## 18. Distinguishing Readiness Acceptance from Operational Ownership Transfer

These two decisions may occur at different times:

- **Readiness acceptance:** the receiving team confirms that the service and documentation meet criteria for takeover.
- **Operational ownership transfer:** operational responsibility shifts to the receiving team as of an effective timestamp.

Readiness acceptance may be completed before go-live while ownership transfers only after the release stabilizes. Conversely, an organization may accept ownership upfront and maintain hypercare with support from the previous team.

The record must specify the exact effective time and conditions. Avoid a "partially handed over" state without stating which parts have transferred and which remain retained.

## 19. Organizing the Transition Period (Transition/Hypercare)

For new services or major changes, establish a transition period so the receiving team gradually builds autonomy:

1. Handing-over team demos and guides.
2. Receiving team shadows operations and observes incidents.
3. Receiving team executes under the previous team's supervision.
4. Receiving team acts as primary; previous team serves as escalation.
5. Both sides evaluate stability criteria.
6. Transition to regular operations.

This phase requires:

- Start and end times.
- Which duties have already transferred.
- What support the previous team still provides.
- Response times of the supporting team.
- Conditions for calling specialists back in.
- How incidents are handled during this period.
- Exit criteria and who decides to conclude hypercare.

Do not let hypercare drag on indefinitely. If criteria are not met, extend with an explicit decision, owner, and remediation plan.

## 20. Managing Retained Responsibilities of the Handing-Over Team

The previous team may continue to retain:

- Fixing defects in code they own.
- Implementing architectural or business logic changes.
- Supporting incidents whose root cause lies in code/dependencies they manage.
- Providing deep domain knowledge and design history.
- Resolving open action items.
- Supporting audits or explaining past decisions.

Retained responsibilities need an end date or review trigger if they are transitional. If the previous team retains long-term code ownership, document the support model and response times.

Do not assume the receiving team can fix every issue simply because they took on-call. Likewise, do not leave the previous team with unrestricted intervention permissions after ownership has transferred.

## 21. Handling Disputes or Out-of-Scope Work

When a request has an unclear owner:

1. Log the incident/request and its current impact.
2. Identify the affected components, workflows, and responsibility boundaries.
3. Use the matrix and service catalog to find the accountable owner.
4. If the boundary remains unclear, the Service Owner or incident coordinator holds temporary coordination responsibility.
5. Relevant teams collaborate on containment to protect the service.
6. After stabilization, update the responsibility matrix and runbooks.

Do not delay containment just because teams are debating who owns the issue. Temporary coordination responsibility must be predefined so no incident is abandoned.

## 22. Managing Scope Changes After Handover

The handover scope may change when:

- Adding services, regions, tenants, or dependencies.
- Migrating workloads to another platform.
- Changing the service tier or support hours.
- Reorganizing teams or on-call rotations.
- Adding vendors or changing contracts.
- Transferring additional production permissions.
- Changing SLOs, RTO, RPO, or compliance obligations.
- Splitting/merging services or changing data ownership.

Any material change requires reviewing the RACI, contact matrix, access, runbooks, and acceptance. Do not allow newly emerging responsibilities to automatically fall onto the receiving team just because they are on-call.

## 23. Responsibility Handover Matrix Template

A matrix can use a structure like this:

~~~yaml
handover:
  service: checkout-service
  effective_at: "2026-12-15T00:00:00Z"
  from_team: application-delivery
  to_team: sre-operations
  scope:
    included:
      - production-alert-triage
      - routine-runbook-execution
      - deployment-observation
    excluded:
      - business-rule-changes
      - application-code-maintenance
      - risk-acceptance
  responsibilities:
    - activity: acknowledge-and-triage-alert
      state: transferred
      accountable: sre-operations
      responsible: sre-oncall
    - activity: fix-application-defect
      state: retained
      accountable: application-engineering
      responsible: application-team
    - activity: database-restore
      state: shared
      accountable: service-owner
      responsible: database-oncall
      consulted:
        - sre-operations
        - data-owner
  transition:
    start: "2026-12-08T00:00:00Z"
    end: "2026-12-15T00:00:00Z"
    support_from_team: application-delivery
    exit_criteria: "SRE completes supervised on-call and runbook rehearsal"
  acceptance:
    receiving_owner: sre-manager
    service_owner: checkout-service-owner
    status: accepted-with-conditions
    open_actions:
      - ACT-OPS-102
~~~

This is an example structure, not a mandatory schema. Replace team names, timestamps, tasks, and statuses with data agreed upon by both parties. Each activity needs an accountable owner and corresponding acceptance criteria.

## 24. Example: Transferring Application Operations from Project to SRE

A delivery team completes an order-processing API. SRE takes over on-call and routine operations; the delivery team retains code ownership and bug fixing.

Transferred scope:

- Receiving alerts, triaging, and coordinating incidents.
- Monitoring SLIs/SLOs and dashboards.
- Performing restarts/scaling per approved runbooks.
- Observing deployments and triggering escalations when needed.
- Managing the on-call schedule and service operation records.

Retained scope:

- Fixing logic and code defects.
- Approving business rule changes.
- Designing schemas and migrations.
- Deciding product priorities.

Coordinated responsibilities:

- SRE acts as incident coordinator.
- Delivery team investigates application errors.
- DBA handles database issues.
- Service Owner decides impact severity and risk acceptance.

Before the effective date, SRE completes supervised on-call, tests paging, walks through runbooks, and verifies access permissions. The delivery team maintains escalation support for the first two weeks on a confirmed schedule. The handover is closed only when acceptance criteria are met and remaining actions have owners.

## 25. Example: Transferring Backup/Restore Responsibilities

A database platform team operates the backup tooling, SRE takes responsibility for monitoring backup jobs and initiating restore procedures, and the Data Owner validates that restored data is business-correct.

Division of duties:

- Database Platform: backup infrastructure, retention, restore mechanism, and engine-level validation.
- SRE: monitoring jobs, receiving alerts, opening incidents, and coordinating restores upon approval.
- Engineering: verifying application compatibility and migration state.
- Data Owner/Business Owner: verifying data, reconciliation, and accepting business state.
- Security: confirming access permissions, encryption keys, and audits.

If only the restore runbook is handed over without specifying who holds approval authority, who provides keys, and who verifies data, practical responsibility has not been fully transferred.

## 26. Tracking Handover Quality

After handover, you can track:

- Percentage of acceptance criteria completed on time.
- Number of incidents misrouted to the wrong team.
- Time from page to reaching the right owner.
- Number of times missing permissions or missing documentation blocked resolution.
- Number of open transition action items.
- Number of incidents requiring calling back the previous team.
- Percentage of runbooks executed successfully by the receiving team.
- Number of coverage or dependency contact gaps.
- Time to complete hypercare.
- Number of times the responsibility matrix had to be revised due to unclear scope.

Metrics should be used to improve the process, not to blame the receiving or handing-over team. Frequent misrouting may indicate unclear boundaries or an outdated service catalog.

## 27. Common Mistakes When Defining Handover Scope

- **Handing over a service name instead of activities:** the receiving team does not know what to do.
- **Omitting in-scope/out-of-scope:** the two teams hold different understandings.
- **Equating on-call with ownership:** the receiving team is handed decision-making rights outside their authority.
- **Using "shared" without a coordinator:** critical tasks end up with no one ultimately accountable.
- **Transferring responsibility without transferring permissions:** the receiving team cannot perform their duties.
- **Only sending documentation:** failing to check whether recipients can actually use the runbooks.
- **Not testing paging/contacts:** alerts still route to the previous team.
- **Not recording retained responsibilities:** the previous team stops supporting code or dependencies too early.
- **Not defining an effective date:** uncertainty over when responsibility shifts.
- **Hypercare without exit criteria:** transition support drags on uncontrollably.
- **Not updating after architecture changes:** the responsibility matrix becomes stale.
- **No owner for gaps:** unmet conditions are forgotten.

## 28. Incorporating Handover Scope into the Operational Readiness Review

The ORR must confirm that the handover scope is complete, has designated receivers, and has acceptance evidence.

| Review domain | Question to answer | Appropriate evidence |
|---|---|---|
| Service boundary | Which services, components, environments, and activities are in scope? | Service inventory and scope statement |
| In/out of scope | Which tasks are transferred, retained, or out of scope? | Handover scope and responsibility matrix |
| Ownership | Does every activity have an accountable owner? | RACI and service ownership record |
| Decision rights | Does the receiving team have the right execution and escalation permissions? | Access matrix and authority record |
| Interfaces | Are handoff points across app, platform, data, security, and vendors clear? | Dependency map and interface agreement |
| Incident/change | Who receives pages, coordinates, fixes bugs, approves, and closes? | Incident/change RACI and runbooks |
| Documentation | Have documents and canonical sources been handed over? | Handover inventory and document links |
| Tool/access | Can recipients access monitoring, consoles, and vendor portals? | Access verification and tool tests |
| Competency | Has the receiving team practiced representative tasks? | Knowledge transfer/rehearsal records |
| Acceptance | Are criteria, receivers, and effective date confirmed? | Handover acceptance record |
| Transition | Does hypercare have scope, owners, and exit criteria? | Transition plan and support roster |
| Residual gaps | Do open gaps and retained duties have owners/deadlines? | Action/risk register |

Before the review session, the Service Owner should prepare the scope statement, RACI, contact/escalation matrix, access matrix, handover inventory, training/rehearsal evidence, acceptance criteria, and transition plan. The receiving team must confirm that transferred tasks match their actual capability and permissions.

If a critical activity lacks an accountable owner or the receiving team lacks necessary permissions/tools, the ORR must log it as a gap. The handover only takes effect once agreed conditions are met or exceptions are accepted by the proper authority.

## 29. Checklist for Defining the Scope of Transferred Responsibilities

1. Services, components, environments, regions, and tenants are clearly identified.
2. In-scope and out-of-scope items are explicitly documented.
3. Service ownership is distinguished from operational responsibility.
4. Transferred, retained, and shared responsibilities are categorized.
5. Every critical activity has an accountable owner.
6. RACI reflects who executes, approves, is consulted, and is informed.
7. Decision rights and execution permission limits are clearly documented.
8. Handoff points between teams specify triggers, handoff data, and acknowledgement.
9. Incident, change, data, security, monitoring, and vendor duties are assigned.
10. Documentation, runbooks, dashboards, and service inventory have canonical sources.
11. Receiving team access permissions have been verified.
12. Knowledge transfer includes appropriate walkthroughs or rehearsals.
13. Receiving team demonstrates capability to perform representative tasks.
14. Acceptance criteria are verifiable.
15. Effective date and confirming approvers are recorded.
16. Transition/hypercare has a duration, support scope, and exit criteria.
17. Retained responsibilities of the handing-over team have appropriate owners and durations.
18. Open gaps, risks, and actions have owners, deadlines, and decisions.
19. Scope changes trigger a review of the responsibility matrix.
20. ORR retains traceable evidence and acceptance records.

Clearly defining the scope of transferred responsibilities helps teams understand who executes, who decides, and who is accountable when a service needs support. When work boundaries, permissions, coordination points, and acceptance criteria are backed by evidence, transitioning from development to operations becomes controlled and the service can be continuously supported after go-live.

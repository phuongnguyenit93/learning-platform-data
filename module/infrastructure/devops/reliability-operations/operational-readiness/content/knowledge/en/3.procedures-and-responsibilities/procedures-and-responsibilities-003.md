# Choosing Assessment Scope for New Services, Major Changes, or Handovers

An Operational Readiness Review (ORR) helps the organization decide whether a service or change is ready to enter production and be operated safely. Before collecting evidence, the team must define **which parts of the service must be evaluated, how deeply, and which teams must participate**. If the scope is too narrow, risks in dependencies, data, or on-call procedures may be missed. If the scope is too broad, the review easily turns into checking everything without focusing on the actual risks of the deployment.

ORR scope depends on why the organization is conducting the review. A new service must be examined end-to-end; a major change requires assessing impact on affected components and controls; a handover must prove the receiving team can operate the service independently. All three cases must evaluate risks to users, reliability, security, and incident response capability. The difference lies in the starting point, the evidence needing updates, and the depth required.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, this topic places scoping in the context of pre-production operational readiness evaluation: ownership, SLI/SLOs, system capacity, alerting, runbooks, and incident response must be reviewed across the exact parts of the service impacted.

## 1. What Does ORR Scope Decide?

Review scope is a verifiable agreement on:

- **Targets:** the services, business flows, workloads, environments, components, and dependencies included in this review.
- **Operational domains:** which aspects need review, such as ownership, reliability, capacity, observability, incident response, security, data, and recovery.
- **Depth:** full evaluation, impact-based evaluation, validation of existing evidence, or hands-on execution/drills.
- **Boundaries:** what the service team owns, what platform or vendor teams operate, and the responsibility interfaces between parties.
- **Evidence and validators:** documentation, dashboards, test results, runbooks, on-call rosters, and teams responsible for providing or validating them.
- **Decision conditions:** acceptance criteria, residual risks, risk-acceptance authorities, and prerequisites to complete before deployment or handover.

Scope must anchor to a specific service and a specific decision. Saying "review the system" is too vague; saying "review the online payment flow, reconciliation worker, transaction database, and related recovery controls before transferring on-call" can be verified and assigned.

Scope is also not a list of completed items. It describes what will be inspected. Item outcomes, evidence, and decisions are recorded after conducting the review.

## 2. Identifying the Reason for the Review

### 2.1. New Service

A new service lacks reliable production operational history to lean on. Therefore, ORR must establish an operational baseline for the entire service flow and critical components prior to its first release.

Scope typically includes:

- Service purpose, users, critical business flows, and disruption impact.
- Architecture diagrams, workloads, data flows, interfaces, and internal or external dependencies.
- Service owner, operational teams by tier, on-call schedules, contact channels, and escalation mechanisms.
- SLI/SLOs, measurement methods, telemetry sources, dashboards, alerts, and alert recipients.
- Capacity, expected load, resource limits, overload behavior, and scaling plans.
- Deployment processes, configuration changes, rollback, and release controls.
- Runbooks for critical scenarios, incident response, communications, and recovery.
- Security, access controls, secret management, data, backups, restore, and relevant compliance requirements.
- Shared dependencies, vendors, support channels, and how the service behaves when dependencies fail.

Full evaluation does not mean every shared component must be re-tested from scratch. If the platform already has valid operational evidence, ORR can reference that evidence while verifying integration, configuration, limits, and responsibilities of the new service on top of the platform. The team must still confirm that referenced evidence fits the environment, version, and criticality of the service.

### 2.2. Major Change

A major change significantly alters operational risk, service behavior, or assumptions relied upon in the previous ORR. Examples include architecture changes, database migrations, adding deployment regions, changing critical vendors, altering authentication flows, substantial expected load increases, or changing on-call support models.

Scope should start from **the current baseline and the changed portion**, then expand to components directly or indirectly affected. Do not look only at modified lines of code. A database change can affect API latency, workers, backups, restores, permissions, dashboards, alerts, and runbooks.

Questions to determine whether a change needs an ORR beyond standard change workflows:

- Does it change critical business flows or user-visible behavior?
- Does it alter architecture, protocols, data, schemas, storage locations, or trust boundaries?
- Does it add, remove, or modify critical dependencies or vendors?
- Does it change SLI/SLOs, measurements, error budgets, recovery targets, or availability assumptions?
- Does it substantially change traffic, load profiles, capacity, deployment regions, or scalability?
- Does it change access permissions, identities, secrets, encryption, attack surface, or security requirements?
- Does it change release methods, rollback, failover, backup/restore, or incident response?
- Does it change owning teams, on-call schedules, tooling, or support responsibilities?

If the answer to a question shows that risk may shift, bring the related domain into scope. When impact boundaries are unknown, expand scope to verify rather than assuming untouched parts remain safe.

### 2.3. Operational Handover

Handover occurs when operational responsibility transfers from the build team to an on-call team, from one service team to another, or from one vendor to another. The software itself may not change, yet risk still rises if the receiving team lacks knowledge, access, tooling, on-call staffing, or ability to execute recovery procedures.

Handover scope focuses on intake capability and ongoing sustainment:

- Responsibility boundaries before and after handover; ultimate owner and decision authorities.
- Architecture, dependency maps, critical flows, known limits, and operational assumptions.
- Production access, provisioning workflows, approvals, and secret rotation.
- Dashboards, alert rules, alert routing, on-call rotations, and escalation chains.
- Runbooks, deployment guides, rollback, incident handling, backup/restore, and failover.
- Current SLI/SLOs, incident history, error trends, load, capacity, and open risks.
- Backlog items, in-flight changes, known issues, and third-party commitments.
- Training, shadowing, drills, and evidence that the receiving team can execute essential operations on its own.

A documentation walkthrough does not prove a team is ready to take on-call. Execution capability must be verified through controlled operations, scenario drills, or appropriate shadow/reverse-shadow periods. The receiving team must know when to handle issues independently, when to escalate, and who holds decision authority.

If a handover coincides with technical changes, combine handover scope with change-impact evaluation. Both triggers can coexist in a single ORR.

## 3. Selecting Depth by Review Type

Not every item needs the same level of inspection. Choose one of the following levels for each operational domain:

| Evaluation Level | How It Is Conducted | When Appropriate |
|---|---|---|
| Full evaluation | Inspect design, configuration, execution evidence, and operational capability; test or drill as needed | New service, new risk domain, prior evidence expired |
| Impact-based evaluation | Trace the change to affected components, dependencies, and controls; check interfaces with unchanged parts | Major change with bounded and identified impact |
| Validation of existing evidence | Verify source, owner, version, environment, update date, and applicability conditions of prior evidence | Shared components or unchanged domains with still-valid evidence |
| Execution verification | Perform procedures, run drills, test alert routing, or simulate handover | On-call capability, recovery, rollback, and incident handling |

Depth should reflect risk and evidence reliability. Recently updated documentation may still be insufficient if procedures have never been tested. Conversely, there is no need to repeat a platform test if well-managed, traceable evidence exists that fits the scope.

## 4. Dimensions to Consider When Scoping

To avoid missing impacts, review scope across multiple dimensions rather than just component names.

| Scope Dimension | What to Identify | Example Questions |
|---|---|---|
| Business flows | Critical flows, transactions, and user experience | Which login, payment, or order-creation flows could be affected? |
| Technical components | APIs, workers, schedulers, databases, queues, gateways, and configurations | Which workloads directly participate in the flow? |
| Dependencies | Upstream/downstream components, shared services, and vendors | If a dependency slows down or fails, how far does impact spread? |
| Environments and regions | Production, production-like staging, clusters, geographic regions, and failover sites | Are there configuration or recovery differences across regions? |
| Operational lifecycle | Build, release, deploy, observe, incident, recover, and retire | Which team performs each activity and what evidence exists? |
| Data | Data sources, data flows, retention, backup, restore, and consistency | Have schemas, access permissions, or RPO/RTO changed? |
| Risk and impact | Severity, blast radius, detectability, and recoverability | Could an incident cause data loss, disrupt transactions, or breach commitments? |
| People and responsibilities | Owners, on-call teams, support groups, approvers, and vendors | Who receives alerts and who is authorized to act? |
| Evidence | Freshness, source, environment, version, and validator | Does the evidence match the version about to deploy? |

Scope can include a component outside the service team's ownership if that component introduces significant risk. In that case, the service team must confirm operational interfaces, evidence from the component owner, and incident coordination procedures.

## 5. Step-by-Step Scope Selection and Confirmation Process

### Step 1: State the ORR Trigger Event

Identify whether this is a new service, major change, handover, or combination. Record the service name, version or release milestone, environment, target date, and decision needed. For major changes, link to the change description and pre-change baseline.

### Step 2: Determine Service Criticality

Clarify users and business processes relying on the service, tolerable disruption duration, consequences of data loss or corruption, peak traffic windows, and service commitments. Reuse existing criticality tiers or business impact analyses if still accurate. Criticality drives inspection depth, evidence rigor, and who must participate in decisions.

### Step 3: Map Boundaries and Dependency Flows

Trace critical flows from entry point to final outcome. Mark workloads, datastores, queues, platforms, shared services, vendors, and fallbacks. Assign owners to each piece and distinguish changed components from merely impacted ones.

For asynchronous flows, trace producers, brokers, consumers, retries, dead-letter queues, and replay mechanisms. For data flows, trace writers, readers, backups, and recovery procedures.

### Step 4: Analyze Trigger Impact

Compare the current state against the post-change or post-handover state. For each change, identify:

- Components modified, added, removed, or transferred in ownership.
- Business flows and SLI/SLOs that may shift.
- Direct and indirect dependencies that may be impacted.
- Relevant configurations, access permissions, data, and security boundaries.
- Alerts, dashboards, runbooks, on-call rosters, and recovery steps needing updates.
- Prior assumptions or evidence that may become invalid.

Do not stop at asking "did source code change?". Changes to DNS, certificates, secrets, network policies, job schedules, or alert routes can also alter readiness.

### Step 5: Select Domains and Evaluation Depth

Map the trigger and impact analysis against operational domains: ownership, architecture, reliability, SLI/SLOs, capacity, observability, alerting, incident response, runbooks, security, data protection, recovery, release, and third-party dependencies. For each domain, record the evaluation depth, inclusion rationale, or reference to existing evidence.

Cross-cutting controls such as ownership, alert routing, security, and recoverability still need confirmation whenever technical changes could affect them. Do not exclude a domain merely because no source file for that domain appears in the change set.

### Step 6: Lock In Evidence and Participants

Every item in scope must have an evidence provider, validator, and acceptance criterion. Invite component owners, on-call groups, platform, data, security, and vendors when content relates to them. Designate the ORR facilitator and those holding authority to approve deployment or accept risk.

### Step 7: Record Assumptions, Exclusions, and Residual Risks

If excluding a domain or component from scope, record the rationale, evidence proving zero impact, owner confirmation, and re-evaluation trigger. Explicitly note assumptions such as traffic staying below thresholds, platform versions remaining unchanged, or vendors maintaining SLAs.

An unverified item should never be marked "not applicable". Mark it unknown, request more information, or expand scope. Every accepted risk must have an accountable owner, mitigation, and expiration or review condition.

### Step 8: Confirm Scope and Manage Scope Changes

The service owner, change owner, and owning teams confirm scope before starting the review. If new dependencies, broader impacts, or invalidated evidence emerge, update the scope and notify participants. Do not continue relying on conclusions from an outdated scope once the basis of evaluation has changed.

## 6. Guidance Matrix for the Three Scenarios

The table below provides a starting point for selecting scope. Specific rigor must still reflect the actual architecture and risks of the service.

| Operational Domain | New Service | Major Change | Handover |
|---|---|---|---|
| Service profile and ownership | Establish full owners, responsibilities, and support channels | Confirm whether owners or responsibilities changed | Confirm new ownership, on-call contacts, and decision authority |
| Architecture and dependencies | Review all critical flows and dependencies | Review changed components and impact zones | Ensure receiving team understands diagrams, flows, and dependencies |
| SLI/SLOs and reliability | Establish SLI/SLOs, data sources, and assumptions | Assess affected metrics, error budgets, and recovery targets | Hand over targets, trends, alerts, and breach history |
| Capacity and performance | Assess expected load, limits, and overload behavior | Re-evaluate load, resources, or changed paths | Hand over baselines, thresholds, forecasts, and scaling procedures |
| Observability and alerting | Verify telemetry, dashboards, and alert routing | Check affected signals, thresholds, and alert routes | Verify new team receives alerts and knows how to respond |
| Runbooks and incident response | Build and drill critical scenarios | Update runbooks for new failure modes | Verify receiving team can execute and escalate |
| Security and access | Review all applicable controls thoroughly | Assess identity, permission, secret, and trust-boundary changes | Revoke old access, provision new access, and confirm access workflows |
| Data and recovery | Confirm backups, restore, RPO/RTO, and data lifecycle | Check impact on data, backups, and recoverability | Hand over procedures, access, restore evidence, and data ownership |
| Release and rollback | Verify pipelines, deployment, and rollback | Evaluate deployment strategy, compatibility, and new rollback | Hand over release permissions, rollback, and change procedures |
| Vendors and support | Identify contracts, SLAs, and contacts | Evaluate changed vendors or integrations | Transfer contacts, open tickets, and support commitments |

"Full review" in the new service column may leverage verified platform evidence. "Impact-based review" in the major change column must include relevant interfaces and cross-cutting controls. "Handover" in the handover column must prove the new team can act, not merely that it received documents.

## 7. Determining Depth from Risk Level

When multiple changes or dependencies exist, use the following qualitative questions to choose depth. This aids judgment rather than acting as an automated score replacing ORR decisions.

| Factor | High Risk When | Evaluation Guidance |
|---|---|---|
| Impact severity | Failure could cause data loss, disrupt critical flows, or affect many customers | Deeply examine design, controls, and failure scenarios |
| Blast radius | Shared component or depended on by many services | Expand to affected stakeholders and verify responsibility boundaries |
| Novelty | Technology, vendor, or operating model lacks team experience | Require execution evidence and appropriate testing |
| Reversibility | Hard to roll back, irreversible migration, or potential data loss | Inspect recovery plans, halt criteria, and go/no-go decisions |
| Observability | Insufficient reliable signals to detect or localize failures | Add telemetry, alerts, and verify routing |
| Uncertainty | Unknown dependencies, owners, load, or impact | Expand scope and require verification before concluding |
| Operability | On-call team lacks permissions, skills, or runbooks | Run drills, train, or delay handover until resolved |

If multiple high-risk factors appear together, consider a full evaluation for the affected domains even if the change is labeled "small". Conversely, narrow scope only when clear evidence proves excluded parts are unaffected and residual risk has been accepted by an authorized role.

## 8. Roles and Responsibilities When Locking Scope

Scoping is a collaborative effort. A facilitator can aggregate inputs, but cannot confirm scope on behalf of domain owners.

| Role | Responsibility When Defining Scope |
|---|---|
| Service owner | Accountable for service boundaries, criticality, overall risk, and confirming service scope |
| Change owner or delivery lead | Describe changes, version, release plan, expected impact, and assumptions |
| Operations/on-call team | Confirm on-call capability, alerts, runbooks, access, and practical handling |
| Platform team | Confirm shared infrastructure components, platform evidence, and operational interfaces |
| Data team | Confirm data, schemas, backups, restore, consistency, and data access permissions |
| Security team | Confirm trust boundaries, identities, permissions, secrets, and relevant security controls |
| Vendor owner | Provide contracts, SLAs, support channels, and evidence for external dependencies |
| ORR facilitator/chair | Coordinate scope, log disagreements, check completeness, and route issues to decision makers |
| Risk-acceptance authority | Decide on residual risks per organizational authority |

RACI can be used for scope-locking activities. Example:

| Activity | Service owner | Change owner | Ops/on-call | Specialist teams | ORR chair |
|---|---:|---:|---:|---:|---:|
| Describe trigger and change | A | R | C | C | I |
| Define service flows and boundaries | A/R | C | C | C | I |
| Technical impact analysis | A | R | C | R/C | C |
| Select operational domains to review | A | R | R/C | R/C | C |
| Validate domain evidence | A | C | R | R | I |
| Finalize scope and record disagreements | A | C | C | C | R |

Actual matrices may differ by organizational structure. What matters is having one ultimately accountable owner, clear executors, and required consulted parties for every decision. Risk acceptors must hold authority matching the severity of impact.

## 9. Example: Major Change When Migrating a Database

An order service runs on a self-managed database on virtual machines. The team plans to migrate to a managed database to improve availability and reduce maintenance effort. The change set consists mainly of connection configs and migration scripts, yet operational impact extends well beyond code.

ORR scope must cover:

- **Application:** connection pools, timeouts, retries, connection error handling, behavior during database failover, and driver compatibility.
- **Data:** migration, integrity, data synchronization, cutover plan, post-cutover verification, and fallback capability.
- **Recoverability:** backups, point-in-time recovery if applicable, restore tests, RPO/RTO, and permissions to execute recovery.
- **Capacity:** connection limits, CPU, storage, IOPS, data growth, and behavior at quota limits.
- **Observability:** database metrics, query latency, connection saturation, application errors, and routed alerts.
- **Security:** network access, identity, secrets, encryption, and audit logs.
- **Operations:** new database owner, vendor support channels, failover runbooks, on-call rotations, and incident responsibilities.
- **Release:** migration ordering, cutover timing, halt criteria, rollback or recovery path if irreversible.

Other parts of the service such as the user interface can reference prior ORR evidence if unaffected and still valid. However, the team must still verify the end-to-end order flow post-cutover to confirm SLI/SLOs and business behavior. Scope expands when discovery reveals that workers, reporting jobs, or reconciliation tasks also query the old database.

This example shows a change's title is insufficient to define scope. You must trace dependencies and failure modes to determine which domains need evaluation.

## 10. Example: Service Handover to a New On-Call Team

A development team has operated a service during its initial phase. The organization is transferring production on-call duties to an SRE team. No code changes occur during the handover.

Scope must focus on the evidence and actions the SRE team will rely on:

1. SRE has approved access to production, dashboards, logs, traces, ticketing systems, and deployment tools.
2. Critical alerts reach the right on-call schedule; SRE knows how to triage, acknowledge, and escalate.
3. Runbooks document symptoms, diagnostic steps, safe actions, rollback conditions, and escalation paths.
4. SRE understands SLI/SLOs, severity definitions, common errors, and incident history.
5. SRE completes a scenario drill such as a stopped worker, growing backlog, or dependency timeout.
6. Owners of data, platform, and vendors are identified; open tickets and unresolved risks are handed over.
7. Permissions and responsibilities of the outgoing team are adjusted after the new team confirms intake readiness.

If a drill reveals the new team cannot recover a worker or does not know who to call when the database fails, handover is incomplete even if documentation was delivered. ORR must log the gap, assign an owner, and set conditions for transferring on-call authority.

## 11. Scope Record and Traceability

Scoping outcomes should be captured in a Scope Charter or equivalent section of the ORR package. A minimum record needs:

| Field | Contents |
|---|---|
| Service and trigger | Service name, new service/major change/handover, version, and decision milestone |
| Review objective | The decision ORR needs to support |
| Criticality | Critical flows, business impact, and recovery requirements |
| Boundaries | Components, workloads, environments, regions, dependencies, and involved teams |
| Review domains | Operational domains and chosen evaluation depth |
| Scoping rationale | Changes, dependency map, risk analysis, and assumptions |
| Exclusions | Unreviewed components/domains, reasons, evidence, and owner confirmation |
| Evidence | Links, version, environment, update date, and provider |
| Responsibilities | Service owner, change owner, executors, validators, and decision makers |
| Residual risks | Impact level, mitigations, owner, and remediation due date |
| Scope approval | Approver, timestamp, and scope-change history |

Each item in scope should trace to evidence and an outcome: met, unmet, unverified, justified not applicable, or accepted risk. This enables decision makers to see precisely what has been verified.

### Scope Statement Templates

**New Service**

> ORR evaluates the end-to-end [flow name] flow of [service name] in [environment] prior to its first production deployment. Scope includes [workloads], [data], [dependencies], and the domains of ownership, SLI/SLOs, capacity, observability, alerting, runbooks, security, and recovery. Shared platform evidence is referenced where valid; the service team confirms its specific configuration and integrations.

**Major Change**

> ORR evaluates the change [description] from baseline [prior version/state] to [target state]. Scope covers components [list], flows [list], relevant dependencies, and affected controls: [domains]. Domains referenced from prior reviews must have valid evidence and confirmation of no impact. Unclear impacts remain in scope until verified.

**Handover**

> ORR verifies operational intake readiness for [service name] transferring from [current team] to [receiving team] effective [milestone]. Scope covers ownership, access, on-call schedules, alert routing, dashboards, runbooks, SLI/SLOs, deployment and recovery procedures, dependencies, open risks, and drills of essential operations. Handover is confirmed only when the receiving team demonstrates execution capability and decision authorities are clear.

## 12. When to Expand or Revisit Scope?

Initial scope is a hypothesis based on available information. Expand or revisit scope when:

- Architecture diagrams mismatch production resources or uninventoried workloads are discovered.
- A new dependency could affect a critical flow.
- The change affects data, security, access, or recovery more broadly than anticipated.
- Referenced evidence belongs to a different version, environment, or configuration.
- Owners fail to confirm boundaries or lack authority to fulfill responsibilities.
- Alerts, runbooks, or on-call schedules do not reflect the post-change operating model.
- Test results reveal new failure modes or a wider blast radius.
- Release milestone, change contents, or receiving team shifts from the approved scope.

Scope can be narrowed once evidence proves excluded portions are unaffected, prior evidence remains valid, and the accountable owner confirms. Narrowing must be recorded with rationale and approver.

If scope changes significantly expand the number of domains, evidence items, or participating teams, update the ORR schedule and decision target date. Do not preserve an old timeline by ignoring newly discovered risks.

## 13. Common Pitfalls

**Using the same checklist for every trigger.** A generic checklist helps avoid overlooking domains, yet required depth and evidence differ. Start from the review trigger and real impact.

**Evaluating only modified code.** Technical changes can affect data, access, capacity, alerts, and recovery. Trace flows and dependencies to determine scope.

**Treating handover as sending documents.** Receivers need access, skills, on-call coverage, tooling, and execution capability. Verify through hands-on execution or drills.

**Excluding shared components without evidence.** Shared services may be evaluated at the platform level, yet the service team must confirm integration config, internal SLAs, and escalation paths.

**Marking "not applicable" to close items quickly.** Use it only with justification and evidence. If impact is unknown, mark unverified and keep investigating.

**Failing to update scope when new information surfaces.** An approved scope becomes insufficient if dependencies, versions, or operating models change. Manage scope changes as part of ORR.

**Failing to identify risk acceptors.** Execution teams can propose mitigations, yet accepting risk must rest with an authorized person and be formally logged.

## 14. Completion Criteria for the Scoping Step

The scoping step is complete when:

- The ORR trigger and decision to be supported are clear.
- Service criticality and critical flows are defined.
- Component, environment, region, and dependency boundaries are traceable.
- Operational domains and evaluation depths are selected based on trigger and risk.
- Referenced or excluded items have evidence, rationale, and owner confirmation.
- Evidence providers, validators, and decision authorities are identified.
- Assumptions, uncertainties, and residual risks are recorded.
- The service owner and involved teams confirm scope, with a mechanism to update if facts change.

Good scoping helps ORR answer one practical question: for this specific service or change, have we examined the exact components and operational capabilities that could impact production? When boundaries, evidence, and responsibilities are clear, deployment or handover decisions have a defensible basis to explain, verify, and track afterward.

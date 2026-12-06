# Handing Over Service Records, Architecture, Access Permissions, and Tools

Service handover is a confirmed transfer between the team that built or deployed a service and the team responsible for operating it after go-live. Recipients need to understand what the service does, where it is deployed, which components it depends on, who owns each part, how to access it safely, which tools to use for observation and incident handling, and where to find evidence and runbooks. An introductory meeting or a link to a documentation folder does not prove that the operations team is ready to take over responsibility.

A good handover provides enough documentation for the on-call engineer to determine service status, investigate signals, contact the right owner, execute authorized actions, and escalate when permissions are exceeded. Records must accurately reflect production, be versioned, have maintenance owners, and be verified through practical operations. Access permissions must be granted based on role and duty; tools must work from the access path that on-call will actually use; and operational knowledge must be transferred and verified.

Within the `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS` module, handover is the final part of proving that a service is operationally ready. A service needs ownership, SLIs/SLOs, capacity, alerting, runbooks, incident response, security, backup/restore, and continuity. The Operational Readiness Review (ORR) must inspect the handover package, access permissions, tool verification evidence, ability to locate and execute runbooks, and confirmations from both the sending and receiving parties. Operational responsibility should only be transferred when scope, authority, support conditions, and open risks are clear.

## 1. Handover Objectives and Principles

Handover enables the receiving team to take over a service without guessing its architecture, hunting for owners, or requesting access mid-incident. It also helps the sending team verify that commitments made during design and deployment translate into real operational capability.

### 1.1. Required Outcomes

After handover, the operations team must be able to:

- Identify the service boundary, business function, and criticality level.
- Locate the right architecture docs, dependency map, data flow, and deployment topology.
- Know the primary owner, backup owner, on-call rotation, escalation path, and vendor contacts.
- Access dashboards, logs, traces, alerts, tickets, and incident channels using approved identities.
- Read SLIs/SLOs, error budgets, capacity baselines, and dependency status.
- Perform read-only checks and authorized runbook procedures.
- Know which actions require approval, which are prohibited, and when to stop.
- Verify backup, restore, failover, and rollback evidence.
- Record incidents, decisions, changes, and actions according to process.
- Know remaining risks, exceptions, support limits, and review schedules.

### 1.2. Principles

1. **Owned:** every critical document, tool, permission, and dependency has a responsible owner.
2. **Scoped accurately:** records describe the exact service, environment, region, and version being handed over.
3. **Accessible:** recipients have read access to required documents and tools before takeover.
4. **Actionable:** critical access paths and operations are tested, not merely described.
5. **Traceable:** versions, sources, update dates, approvals, and evidence are linked.
6. **Bounded:** authority limits, support boundaries, escalations, and open risks are disclosed.
7. **Mutually confirmed:** the sending team demonstrates content, and the receiving team confirms readiness to accept.

### 1.3. Distinguishing Handover from Knowledge Sharing

Knowledge sharing is the act of conveying information. Handover is the transfer of responsibility and operational capability against acceptance criteria. A presentation may be part of handover, but it does not replace verifying permissions, documentation, tools, runbooks, and recipient confirmation.

## 2. Defining Scope and Participating Parties

Before preparing records, determine exactly what is being handed over, when responsibility transfers, and who holds decision authority.

### 2.1. Service Scope

Specify:

- Service name, service ID, and business capability.
- Production environment, account, subscription, cluster, region, and tenant.
- Team-owned components and shared components.
- APIs, queues, databases, storage, and external integrations.
- Business journeys and impacted user groups.
- Service tier, criticality, SLIs/SLOs, RTO/RPO, and support hours.
- Parts being handed over, parts still managed by other teams, and parts out of scope.
- Ongoing changes or rollouts at the time of handover.

Do not use a generic product name to represent multiple services with different owners or SLOs. If handing over part of a system, show responsibility boundaries and coordination points.

### 2.2. Participating Parties

| Role | Responsibility in handover |
|---|---|
| Service Owner | Overall accountability for the service, SLOs, risk, and readiness decisions |
| Delivery/Engineering Owner | Provides architecture, release details, known issues, and technical context |
| Operations/SRE Owner | Takes over operational procedures, alerts, runbooks, and escalation |
| Security/IAM | Confirms access model, roles, privileged access, and audits |
| Platform/Infrastructure Owner | Hands over shared clusters, networking, DNS, storage, secrets, and tooling |
| Data Owner/DBA | Hands over schemas, data lifecycle, backup/restore, and consistency |
| Vendor/Integration Owner | Provides dependency details, support paths, contracts, and limits |
| Incident Manager/Operations Lead | Confirms incident process, severity, communication, and on-call |
| Handover Coordinator | Manages checklists, schedules, findings, and sign-off |
| Receiving Team Lead | Confirms capability, permissions, and readiness to assume responsibility |

One person may hold multiple roles in a small team, but decision-makers and executors must be clearly recorded. Never leave a critical item known only to a single individual with no backup.

### 2.3. RACI for Post-Handover Responsibilities

RACI clarifies who executes (Responsible), who is ultimately accountable (Accountable), who is consulted (Consulted), and who is informed (Informed).

| Activity | Service Owner | Engineering | Operations | Security/IAM | Platform/Data |
|---|---|---|---|---|---|
| SLOs and service tier | A | C | R | I | C |
| Architecture and dependency map | A | R | C | C | C |
| Alerts and dashboards | A | C | R | I | C |
| Runbooks and incident response | A | C | R | C | C |
| Access and privileged roles | A | I | R | R | C |
| Backup/restore | A | C | R | C | R |
| Vendor escalation | A | C | R | C | C |
| Handover acceptance | A | R | R | C | C |

This is a reference template. Adjust it to your organizational structure and actual policies; each activity needs one clear Accountable owner.

## 3. Preparing the Handover Package

The handover package is an indexed set of records enabling recipients to find the right information when needed. It should have a consistent structure, stable paths, and an owner for each section.

### 3.1. Record Inventory

| Record group | Minimum content | Used when |
|---|---|---|
| Service overview | Purpose, business journey, criticality, owners, support model | Understanding the service and scope |
| Architecture | Context, components, deployment, networking, data flow | Investigating dependencies and changes |
| Dependency inventory | Internal/external dependencies, owners, SLAs, failure modes | Escalation and continuity |
| SLIs/SLOs | Indicators, objectives, windows, error budget, dashboards | Assessing user impact and reliability |
| Capacity/performance | Baselines, quotas, limits, scaling, and forecasts | Handling high load and capacity issues |
| Observability | Dashboards, alerts, log/trace queries, synthetic checks | Detection and triage |
| Runbooks | Preconditions, execution steps, expected results, stop/rollback | Routine tasks and incidents |
| Incident process | Severity, roles, channels, escalation, communication | Coordinating incidents |
| Security/access | Roles, access requests, MFA, break-glass, audits | Secure access |
| Data protection | Backup, restore, retention, RPO/RTO, reconciliation | Recovery and data protection |
| Release/change | Deployment, rollback, feature flags, change windows | Managing changes |
| Vendor/support | Contract references, support plans, contacts, case process | External escalation |
| Risk/exception | Residual risks, waivers, owners, expiry, guardrails | Risk decisions and tracking |
| Known issues | Defects, workarounds, impact, fix owners, target dates | Avoiding duplicate investigation |
| Handover record | Checklists, training, access tests, findings, sign-off | Confirming takeover |

### 3.2. Service Overview

The overview document should answer:

- What business problem does the service solve?
- Who uses it and which journeys are most critical?
- What are the service tier and support hours?
- Which SLIs/SLOs and RTO/RPO apply?
- Who are the primary and backup owners?
- What are the critical dependencies?
- Where are the dashboards, runbooks, and incident channels?
- Which limitations and known issues need immediate awareness?

This section should be concise, linking to detailed docs rather than copying the entire architecture onto a single page.

### 3.3. Architecture and Dependency Documentation

Architecture records must include:

- System context and boundary.
- Component diagram and each component's responsibility.
- Deployment topology, regions, zones, and network paths.
- Data flows, data classification, and storage.
- API/event contracts and versions.
- Identity, trust boundaries, secrets, and certificate paths.
- Internal/external dependencies and failure domains.
- High availability, failover, and recovery design.
- Capacity constraints or single points of failure.

Every diagram must have an update date, version, owner, and scope. Architecture diagrams not updated after production changes can mislead on-call engineers during an incident.

### 3.4. Deployment and Configuration Record

Document:

- Artifact repository, immutable digest, and release version.
- Source commit/build provenance.
- Configuration source and version.
- Feature flags and targeting.
- Environment-specific endpoints.
- Secret references—never plaintext secrets.
- Deployment strategy, canary/rollout, and rollback.
- Migration and compatibility notes.
- Change approvals and release history.

Recipients must know how to identify the running version and compare actual state against release records.

### 3.5. SLI/SLO and Capacity Record

Specify:

- SLI definitions, measurement sources, and aggregation windows.
- SLO targets and covered user journeys.
- Error budget policies and how to view burn rates.
- Dashboard links and alert thresholds.
- Capacity baselines, peak profiles, quotas, and scaling limits.
- Known bottlenecks and dependency constraints.
- Forecasts, growth assumptions, and scaling triggers.

Do not just list SLO numbers. Recipients must know where metrics are measured from, their limitations, and what actions are expected when an SLO is threatened.

## 4. Handing Over Architecture and Dependency Records

Architecture must support operations and investigation, not just designers.

### 4.1. Required Views

| View | Content | Operational question |
|---|---|---|
| Context | Users, actors, external systems, and boundaries | Who/what interacts with the service? |
| Component | APIs, workers, databases, queues, caches | Which component can cause errors? |
| Deployment | Clusters, nodes, regions, zones, ingress | Where does the service run and how does it fail over? |
| Network | DNS, routes, firewalls, proxies, egress | Can on-call reach dependencies? |
| Data flow | Producers, consumers, storage, retention | Where does data go and where can it be lost/duplicated? |
| Identity | User/workload identities, trust, and authorization | Who can access which component? |
| Resilience | Replication, retries, timeouts, circuit breakers | How does the service react when a dependency fails? |
| Operations | Monitoring, paging, backups, deployments | Which tools does the team use to operate? |

### 4.2. Dependency Register

Each dependency should include:

- Name and function.
- Internal owner or vendor contact.
- Endpoint/resource identifier.
- Environment/region/tenant.
- Criticality and affected business journeys.
- SLA/SLO, quotas, and support hours.
- Timeout/retry/fallback behavior.
- Failure modes and detection signals.
- Escalation path.
- Latest test evidence.

### 4.3. Failure Modes and Degraded Behavior

For critical dependencies, document:

- What happens on timeout, rejection, or stale data?
- Does the service retry, queue, cache, or fall back?
- Can it enter a degraded mode?
- Can data end up in an indeterminate state?
- Who decides on failover or feature disabling?
- How to verify recovery and reconcile data?

Recipients must understand expected behavior when a dependency fails to avoid actions that worsen incidents, such as infinite retries or failing over without checking data consistency.

## 5. Handing Over Access Permissions and Identities

A service cannot be taken over if operators lack necessary permissions. However, overly broad permissions or shared accounts create security risks and hamper traceability.

### 5.1. Access Categories

| Group | Purpose | Example |
|---|---|---|
| Documentation access | Read records and runbooks | Wiki, repository, architecture portal |
| Observability access | View metrics, logs, traces, alerts | Dashboards, log search, tracing UI |
| Operational read access | Inspect system state | Cloud console read-only, Kubernetes get |
| Change/deploy access | Execute approved releases | CI/CD approval, deployment role |
| Data access | Investigate data per duty | Read-only queries, masked data access |
| Privileged access | Controlled elevated operations | PAM, JIT roles, break-glass |
| Vendor access | Work with support portals | Named user, support case role |

### 5.2. Access Matrix

Build a matrix by role and resource:

| Role | Dashboards/logs | Production read | Deploy/change | Data query | Privileged |
|---|---|---|---|---|---|
| On-call primary | Yes | Scoped | With approval | Limited | JIT when needed |
| On-call secondary | Yes | Scoped | With approval | Limited | Via escalation |
| Service Owner | Yes | As needed | Approve/oversee | Per policy | Not by default |
| Developer | Per service | Per policy | Via pipeline | Non-production default | Not by default |
| DBA/Data Ops | Per database | Scoped | Migration role | As needed | JIT/approval |
| Security/IAM | Audit/security view | As needed | Not by default | Not by default | Per policy |

This matrix is an example only. Real permissions must follow least privilege, separation of duties, and organizational policy.

### 5.3. Access Provisioning Process

1. Identify tasks and resources requiring access.
2. Select appropriate existing roles; do not create ad-hoc permissions.
3. Record request, owner, approver, and duration.
4. Provision via audited IAM/PAM systems.
5. Verify positive access for required actions.
6. Verify negative access for out-of-scope actions.
7. Check MFA, session, device, and network requirements.
8. Record review date and revocation process.

Never send passwords, tokens, or private keys over email/chat. Use personal identities or managed workload identities; avoid shared accounts.

### 5.4. Testing Real-World Permissions

Reading policy is not enough. Recipients must test from the exact accounts, networks, and tools they will use in operations.

For example, with Kubernetes read-only commands:

~~~bash
kubectl config current-context
kubectl auth can-i get deployments --namespace=<SERVICE_NAMESPACE>
kubectl get deployments --namespace=<SERVICE_NAMESPACE>
kubectl auth can-i delete secrets --namespace=<SERVICE_NAMESPACE>
~~~

Results must match the access matrix: reading deployments is allowed; deleting secrets should likely be denied. Confirm context and namespace before running. Do not test destructive actions to verify permissions.

### 5.5. Break-Glass and Privileged Access

Records must specify:

- Conditions for using emergency access.
- Who can activate and who approves.
- Where the credential/PAM vault is protected.
- MFA or alternative controls.
- Permission scope and duration.
- Audits, alerts, and post-use reviews.
- How to revoke/rotate after use.

Break-glass must be tested per policy and must never become a routine access path.

### 5.6. Revoking Handing-Over Team Permissions

After transferring responsibility:

- Identify temporary permissions held by the delivery team.
- Retain necessary permissions for the agreed support window.
- Revoke permissions no longer needed.
- Transfer ownership of service accounts and secrets per process.
- Check active tokens/sessions.
- Confirm audits and access reviews.

Do not remove the sending team's permissions too early if they still hold cutover support duties; equally, do not leave privileged access active indefinitely.

## 6. Handing Over Operational Tools

Recipients must be able to access and use required tools from the proper network paths and identities.

### 6.1. Tools to Inventory

| Tool | Purpose | Items to hand over |
|---|---|---|
| Monitoring/dashboards | View health, SLIs/SLOs, and capacity | Links, folders, queries, owners, access roles |
| Logs/tracing | Investigate requests and dependencies | Indexes, retention, correlation IDs, sample queries |
| Alerting/paging | Detect and page on-call | Alert routes, schedules, escalations, test results |
| Incident management | Coordinate and log timelines | Severities, channels, templates, roles |
| Ticketing/change | Track actions and approvals | Queues, projects, workflows, owners |
| CI/CD | Deploy, pause, roll back | Pipelines, environment permissions, approvals |
| Artifact registry | Pull images/packages | Repositories, digests, pull identities |
| Cloud/platform console | Manage resources | Accounts, projects, clusters, regions, and roles |
| Kubernetes/CLI | Inspect workloads | Contexts, namespaces, command references |
| Secrets/KMS/PKI | Manage credentials and certificates | Secret references, access processes, rotation owners |
| Backup/restore | Protect and recover data | Catalogs, restore runbooks, evidence |
| DNS/network tooling | Check resolution and connectivity | Zones/resolvers, query paths, escalation |
| Vendor portal | Open cases and track outages | Named accounts, support plans, case templates |

### 6.2. Tool Access Verification

For each tool, check:

- Recipients can log in with personal identities.
- They can open the right service/environment.
- They hold read or execution permissions per role.
- Dashboards/queries show fresh data and correct labels.
- Test alerts reach the right recipients.
- Tickets/changes can be created and assigned owners.
- Pipelines display correct releases and deployment targets.
- Tools do not depend on a single unredundant identity/network path.
- Instructions exist if primary tools are unavailable.

### 6.3. Testing Real Access Paths

Do not test solely from the sending engineer's machine. Receiving on-call engineers must verify:

- Device posture and VPN/secure access.
- DNS resolution from the network used.
- TLS certificates and trust chains.
- SSO/MFA and role mappings.
- Bastion hosts or private endpoints if needed.
- API/CLI authentication and contexts.
- Audit records after actions.

If a tool only works when the sending person uses their personal account, the handover fails.

### 6.4. Tool Ownership and Licensing

Document:

- Tool owners and administrators.
- Subscriptions/licenses and quotas.
- Renewal dates and billing owners.
- Support contacts.
- Retention/export policies.
- Integration token/secret owners.
- How to add/remove users.
- Procedures if a vendor or platform goes down.

Do not transfer ownership by sharing admin passwords. Use organization/team ownership features and named administrators.

## 7. Handing Over Observability and Alerting

The receiving team must know how to detect incidents and distinguish service impact from telemetry failures.

### 7.1. Dashboard Handover

For each dashboard, document:

- Name and purpose.
- Link and owner.
- Service/environment/region filters.
- Key SLIs and metrics.
- Data sources and refresh intervals.
- Meaning of queries/aggregations.
- Sampling or retention limits.
- Instructions for reading and investigating anomalous signals.

Dashboards must be test-opened using a recipient account. An existing link without access permissions or without data is a handover gap.

### 7.2. Alert Inventory

Each alert needs:

- Alert ID/name and severity.
- Condition, threshold, evaluation window.
- Service/region/tenant labels.
- Detected user impact or risk.
- Route and on-call receiver.
- Runbook link.
- Escalation path.
- Silence/suppression policy.
- Last test and owner.

### 7.3. End-to-End Alert Testing

An alert test must demonstrate:

1. A signal or synthetic event is generated in a controlled environment.
2. The rule evaluates properly.
3. The notification travels the right route.
4. The right on-call person receives it.
5. Acknowledgement is recorded.
6. Escalation triggers if unacknowledged.
7. The alert resolves/closes properly.

Do not just check that an alert rule exists or an email was sent. Confirm the receiver and response workflow.

### 7.4. SLIs/SLOs and Error Budgets

The handover must explain:

- How SLIs are calculated and from which sources.
- SLO targets, windows, and exclusions.
- Remaining error budget and burn rate.
- Which alerts signal risk of SLO breach.
- Who has authority to freeze or throttle rollouts.
- When incident reviews or reliability actions are required.

Recipients must know where to check SLO status and what actions to take when burn rates exceed thresholds.

## 8. Handing Over Runbooks and Operational Procedures

Runbooks must be clear enough for recipients to execute under pressure, while clearly stating permission limits and escalation points.

### 8.1. Minimum Runbook Content

- Objective and scope.
- Triggers/preconditions.
- Risk level and required permissions.
- Tools/endpoints/contexts.
- Execution steps and expected results.
- Stop conditions and rollback/recovery.
- Post-action verification.
- Owners/escalation.
- Evidence to record.
- Review date and version.

### 8.2. Runbook Categories

| Type | Example | Executor |
|---|---|---|
| Read-only diagnostic | Checking health, logs, queue age | On-call with read access |
| Routine operation | Conditionally restarting a worker | Authorized operations |
| Change procedure | Scaling, rolling out, config updates | Approved personnel |
| Incident response | Declaring severity, mitigating, communicating | Incident roles |
| Recovery | Restore, failover, replay, reconciliation | Domain owners and approvers |
| Security response | Revoking credentials, isolating resources | Security/Incident Commander per policy |

### 8.3. Verifying Runbooks via Walkthroughs

Recipients should practice:

- Locating the runbook from an alert or service index.
- Identifying preconditions and the right environment.
- Explaining steps, expected results, and stop conditions.
- Running read-only steps if permitted.
- Identifying when approval/escalation is needed.
- Recording gaps and questions.

For risky operations, use tabletops or test environments. Never execute a destructive action on production merely to prove recipients read the runbook.

### 8.4. Known Issues and Workarounds

Each known issue needs:

- Description and reproduction conditions.
- Impact and affected user groups.
- Detection method.
- Approved workaround.
- Limitations/risks of the workaround.
- Fix owner and target date.
- Escalation triggers.

Never hand over a workaround without stating side effects or stop conditions.

## 9. Knowledge Transfer and Capability Confirmation

Knowledge transfer must be tailored to the roles and tasks recipients will perform.

### 9.1. Formats

- Service walkthrough: architecture, journeys, and dependencies.
- Tool walkthrough: dashboards, logs, alerts, tickets, and deployments.
- Runbook walkthrough: triage, routine operations, and recovery.
- Shadowing: recipients watch the sending team handle real or simulated tasks.
- Reverse shadowing: recipients execute while the sending team observes and assists.
- Tabletop: practicing incident decisions without impacting systems.
- Game day: testing skills and systems within safe boundaries.

### 9.2. Reverse Shadowing

Reverse shadowing provides strong evidence because recipients must locate docs and operate tools themselves:

1. Sending team presents a scenario or operational request.
2. Receiving team locates the service overview and runbook.
3. Receiving team opens the right dashboards/tools using their own accounts.
4. Receiving team identifies impact, owners, and appropriate actions.
5. Receiving team executes safe steps or simulations.
6. Receiving team records evidence and escalations.
7. Sending team assesses gaps without taking over unless safety is at risk.

### 9.3. Knowledge Transfer Completion Criteria

- Recipients can explain the service boundary and main dependencies.
- Can locate SLIs/SLOs and dashboards.
- Recognize critical alerts and escalation paths.
- Can access tools with their own identities.
- Know read-only operations and permission boundaries.
- Can find and interpret runbooks.
- Know incident command and communication workflows.
- Know where to check backup/restore and rollback evidence.
- Know open risks/exceptions and approvers.

Do not assess capability based solely on meeting attendance or signatures. Role-appropriate practical evidence is required.

## 10. Phased Handover Process

A handover can be divided into preparation, verification, transition, and post-takeover stabilization.

### Phase 1 — Preparation

1. Designate the Handover Coordinator and owners.
2. Finalize scope, timing, and receiving team.
3. Create the handover index and checklist.
4. Gather docs, architecture, dependencies, and release records.
5. Verify owners, versions, links, and classification.
6. List known issues, residual risks, and actions.

### Phase 2 — Access and Tool Verification

1. Identify required roles per person/team.
2. Submit access requests and approvals.
3. Provision permissions per least privilege.
4. Recipients log in and test tools.
5. Run positive/negative permission tests.
6. Verify alerts, tickets, paging, and incident channels.
7. Record results and resolve access gaps.

### Phase 3 — Knowledge Transfer

1. Walk through service and architecture.
2. Explain SLIs/SLOs, capacity, and dependencies.
3. Walk through dashboards, logs, traces, and alerts.
4. Practice runbooks and incident processes.
5. Conduct reverse shadowing.
6. Record questions, findings, and action owners.

### Phase 4 — Acceptance and Responsibility Cutover

1. Review checklists and evidence.
2. Evaluate blockers, exceptions, and residual risks.
3. Confirm on-call, support hours, and escalation.
4. Confirm responsibility transfer timestamp.
5. Sending and receiving teams sign off.
6. Revoke or adjust temporary permissions.

### Phase 5 — Stabilization

1. Conduct enhanced monitoring during the agreed support window.
2. Review alerts, incidents, and operational questions.
3. Escalate issues to the right owners.
4. Confirm handover gaps are closed or have risk acceptance.
5. Transition to routine operations once stability criteria are met.

## 11. Handover Acceptance and Support Boundaries

Acceptance must state which responsibilities have transferred and what still requires support.

### 11.1. Acceptance Conditions

- Scope and service owner defined.
- Handover package complete and accessible.
- Architecture/dependency map reviewed.
- Access matrix and actual permissions verified.
- Tooling, dashboards, alerts, and paging operational.
- Critical runbooks walked through.
- Receiving team has practiced per role.
- Incident/escalation and vendor support paths clear.
- Backup/restore, rollback, and continuity evidence locatable.
- Known issues, risks, and exceptions have owners/expiry.
- Open actions have deadlines and accountable individuals.
- Transfer time confirmed by both parties.

### 11.2. Finding Classification

| Level | Meaning | Handling |
|---|---|---|
| Blocker | Recipients cannot operate safely or mandatory controls are missing | Do not transfer full responsibility; resolve beforehand or follow governance |
| High | Major risk, though guardrails/temporary support are possible | Requires authority acceptance, owner, and expiry |
| Medium | Limited gap with a clear workaround | Create action and deadline |
| Low | Documentation or convenience improvements | Track in backlog |

Do not downgrade finding severity just to hit a go-live date. Data, security, access, or response capability risks must be escalated per policy.

### 11.3. Support Boundaries

Document:

- Support hours and timezone.
- Primary/secondary on-call.
- Escalation response expectations.
- Delivery team support window.
- Vendor support tier and contacts.
- Components owned by shared platform teams.
- Who handles code defects, infrastructure issues, and data issues.
- Process when an incident exceeds the receiving team's scope.

Do not record a response time commitment unless agreed upon with the responsible team or vendor.

### 11.4. Sign-Off Record

Sign-off must store:

- Service/release/scope handed over.
- Sending and receiving teams.
- Date, time, and timestamp when responsibility transfers.
- Checklist/evidence version.
- Findings and exceptions.
- Risk acceptance/approvers.
- Support window and escalation.
- Signatures or approval records per process.

Sign-off does not absolve owners of accepted risks or open actions.

## 12. Post-Handover Monitoring and Stabilization Phase

Immediately after transfer, the receiving team needs an enhanced monitoring period to catch gaps that only surface in live operations.

### 12.1. Stabilization Plan

Define:

- Start and end times.
- Service Owner and Operations Lead.
- Delivery/Engineering contacts during the support window.
- Dashboards and alerts to monitor.
- SLIs/SLOs and guardrails.
- Status review schedule.
- Incident channels and decision authority.
- Stabilization exit criteria.

### 12.2. Signals to Monitor

- Availability, latency, error rates, and saturation.
- SLO burn rates and error budget consumption.
- Queue age, backlog, retries, and dead-letter volume.
- Database connections, replication lag, and storage.
- Dependency/vendor latency and errors.
- Alert noise, missed pages, and acknowledgement times.
- Restarts, crashes, deployment rollbacks, and config drift.
- Support tickets, user complaints, and manual workarounds.

Monitor both technical signals and business journeys. Green process health does not prove users are completing transactions.

### 12.3. Daily/Periodic Handover Reviews

During stabilization, review:

- Incidents and alerts since the last review.
- SLI/SLO and capacity trends.
- Questions or tasks recipients could not yet perform independently.
- Open findings and actions.
- Dependency/vendor issues.
- Access gaps or tool outages.
- Status of support from the sending team.

Every finding needs an owner, deadline, and closure criteria. Do not let the support window close while blockers remain undecided.

### 12.4. Stabilization Exit Conditions

- No remaining handover blockers.
- Alerts and on-call operating stably.
- SLIs/SLOs within guardrails or covered by an approved remediation plan.
- Receiving team independently handles primary operational tasks.
- Access and ownership stable.
- Critical runbook gaps fixed or covered by valid exceptions.
- Risks and actions have owners.
- Service Owner and Operations Lead confirm closure.

## 13. Example: Handing Over a Checkout Service to Operations

Suppose Engineering just completed deploying a new version of checkout and is transferring operational responsibility to SRE/Operations.

### 13.1. Handed-Over Records

- Service overview and checkout business journey.
- Component/deployment diagrams for API, workers, database, queue, and payment provider.
- Availability, latency, and payment success SLIs/SLOs.
- Dashboards, alert inventory, and synthetic checkout checks.
- Runbooks for elevated error rates, payment timeouts, queue backlogs, and rollbacks.
- Backup/restore evidence and migration compatibility notes.
- Access matrix for on-call, deploy identities, and database roles.
- Vendor support paths and escalation contacts.
- Known issue regarding a transaction type requiring reconciliation.

### 13.2. Verifying Access and Tooling

The receiving team:

- Logs into dashboards using their own SSO.
- Opens logs/traces by correlation ID.
- Confirms test pages reach primary and secondary on-call.
- Checks read access to deployment status.
- Confirms deploy actions require approval.
- Tests negative access against other namespaces.
- Opens the vendor support portal using a named account.

### 13.3. Reverse Shadowing

Engineering presents a simulated payment timeout scenario. Operations independently:

1. Opens dashboards and identifies declining payment success rates.
2. Checks dependency latency and queue age.
3. Locates the runbook and determines severity.
4. Calls the Incident Commander and payment owner.
5. States guardrails, fallbacks, and no-retry conditions.
6. Drafts a status update using the template.
7. Records the decision log and evidence.

### 13.4. Acceptance

Operations accepts takeover once tools and permissions are verified, critical runbooks are executable, support boundaries are clear, and remaining findings have owners/expiry. If paging cannot be accessed or critical telemetry cannot be read, the handover must remain blocked until resolved or granted a valid exception.

## 14. Handover Index Template

The template below can serve as the landing page of a handover package.

~~~markdown
# Service Handover — [Service Name]

## Handover details
- Service ID:
- Environment / Region:
- Release / Change ID:
- Handover date:
- Handover Coordinator:
- Sending Team:
- Receiving Team:
- Service Owner:
- Operations Lead:

## Service profile
- Business purpose:
- Criticality / Tier:
- SLI / SLO:
- RTO / RPO:
- Support hours:

## Documentation
- Service overview:
- Architecture:
- Dependency map:
- Deployment/configuration:
- Data flow:
- Capacity baseline:
- Runbooks:
- Incident process:
- Backup/restore:
- Security/access:
- Vendor/support:

## Tools and access
- Dashboard/log/tracing:
- Alerting/paging:
- Ticket/change:
- CI/CD/artifact:
- Cloud/platform:
- Secrets/KMS:
- Vendor portal:
- Access matrix:

## Risks and open actions
| ID | Finding / risk | Severity | Owner | Due date | Acceptance / guardrail |
|---|---|---|---|---|---|

## Knowledge transfer
- Walkthrough:
- Shadowing:
- Reverse shadowing:
- Evidence:

## Acceptance
- Blockers:
- Exceptions:
- Support window:
- Responsibility transfer time:
- Sending team approval:
- Receiving team approval:
~~~

## 15. Access Handover Matrix Template

~~~yaml
service: checkout
environment: production
access_handover:
  - role: operations-oncall
    resources:
      - dashboard/checkout-prod
      - logs/checkout-prod
      - traces/checkout-prod
      - kubernetes/checkout-namespace
    permissions:
      - read
      - acknowledge_alert
    approval_required:
      - restart_workload
      - scale_workload
    verification:
      positive_test: "Read deployment status"
      negative_test: "Cannot delete secret"
    owner: operations-lead
    review_due: "REPLACE_WITH_APPROVED_DATE"
  - role: release-operator
    resources:
      - pipeline/checkout-production
    permissions:
      - view
      - approve_deployment
    approval_required:
      - production_release
    owner: release-manager
~~~

This template illustrates representation only. Actual permissions and resources must be drawn from the IAM/RBAC inventory and reviewed by Security/IAM.

## 16. Post-Handover Record Management

The handover package must be maintained as a living record. If documents lack owners or are not updated after changes, the value of the handover degrades.

### 16.1. Document Control

Each critical document needs:

- Title and document ID.
- Service and scope.
- Owner and reviewer.
- Version/change history.
- Created/updated/review dates.
- Classification and access policy.
- Source of truth.
- Related claims/controls/runbooks.
- Next review or update trigger.

### 16.2. Source of Truth

Choose one authoritative location for each data type:

- Architecture source/repository.
- Infrastructure-as-code repository.
- Runbook/documentation portal.
- IAM/access management system.
- Monitoring/alerting platform.
- CMDB/service catalog.
- Change/incident system.

Do not maintain multiple independently editable copies without a synchronization mechanism. If offline copies are needed for DR, record version, export date, checksum or verification method, and authorized accessors.

### 16.3. Record Update Triggers

- Release or architecture changes.
- Dependency/vendor/API changes.
- IAM, on-call, or ownership changes.
- SLO/RTO/RPO or capacity changes.
- Incidents, postmortems, or game day findings.
- Backup/restore policy changes.
- Tooling, dashboard, or alert route changes.
- Review dates or evidence expiry.

### 16.4. Retention and Security

Records may contain internal topology, endpoints, account identifiers, and operational details. Apply:

- Role-based access.
- Secret redaction.
- Data classification.
- Access and change auditing.
- Retention per policy.
- Secure disposal upon expiration.
- Controlled offline copies.

Never store plaintext credentials in the handover index or runbooks.

## 17. Runbook for Resolving Handover Gaps

When recipients cannot access required records, tools, or operations, log a finding and address it based on impact.

### Step 1 — Identify the Gap

Record the service, missing document/tool/access, affected role, environment, and detection timestamp.

### Step 2 — Classify Severity

Determine whether the gap blocks triage, incident response, recovery, security, or routine operations.

### Step 3 — Assign an Owner

Assign an owner from Engineering, Operations, IAM, Platform, Data, or Vendor. Do not leave actions vaguely assigned to "team".

### Step 4 — Apply Temporary Measures

Only use approved workarounds with defined scope, expiry, and audit. Do not share accounts or grant global admin rights to bypass process.

### Step 5 — Remediate and Retest

Fix the document, permission, or tool integration; recipients rerun access/tool/runbook verification.

### Step 6 — Close the Finding

Attach evidence, reviewer, and timestamp. Close only when acceptance criteria are met or risk is accepted by the proper authority per policy.

### Step 7 — Update the Handover Record

Link closed findings, open actions, owners, and support boundaries.

## 18. Evidence in the Operational Readiness Review

The ORR must confirm the receiving team can operate the service with the handed-over docs, permissions, and tools. The review must examine real evidence, not just check a list of links.

| Item | Evidence to inspect | Readiness question |
|---|---|---|
| Scope/ownership | Service catalog, owners, RACI, support boundary | Who is accountable after the transfer time? |
| Service documentation | Overview, SLIs/SLOs, capacity, and known issues | Does the receiving team understand the service and user impact? |
| Architecture | Context/component/deployment/data flow/dependency maps | Can dependencies and failure domains be identified? |
| Access | Access matrix, approvals, positive/negative tests | Do recipients have the right permissions and working access? |
| Tooling | Dashboards, logs, traces, paging, tickets, and CI/CD tests | Do tools work using recipients' identities? |
| Alerting | Alert inventory, route tests, acknowledgements | Does on-call receive alerts and know what actions to take? |
| Runbooks | Walkthrough/reverse shadowing and test results | Can recipients execute critical procedures? |
| Incident process | Severities, roles, channels, escalation exercises | Can incidents be coordinated and communicated? |
| Recovery | Backup/restore, rollback, failover evidence | Can recovery meet committed limits? |
| Knowledge transfer | Attendance, exercises, competency evidence | Have recipients practiced according to their roles? |
| Risks/findings | Risk register, actions, owners, expiry, guardrails | Are remaining gaps controlled? |
| Acceptance | Sign-off, support window, transfer time | Have both parties confirmed responsibilities and support limits? |
| Stabilization | Metrics, incident reviews, exit criteria | Is the service stable enough for routine operations? |

### Handover Readiness Checklist

- [ ] Scope, service tier, environment, and transfer time are defined.
- [ ] Service Owner, Operations Lead, backup owners, and escalation paths are clear.
- [ ] RACI and support boundaries are agreed upon.
- [ ] Service overview, architecture, and dependency map have owners/versions.
- [ ] SLIs/SLOs, capacity baselines, and known issues are handed over.
- [ ] Runbooks, incident processes, backup/restore, and rollbacks are accessible.
- [ ] Access matrix reflects permissions needed by role.
- [ ] Recipients log in with their own identities and test actual permissions.
- [ ] Appropriate positive/negative authorization tests pass.
- [ ] Dashboards, logs, traces, paging, and ticketing are tested.
- [ ] Test alerts reach the right on-call and escalation works.
- [ ] Vendor/support contacts and dependency owners are confirmed.
- [ ] Break-glass and privileged access procedures are clear.
- [ ] Knowledge transfer includes walkthroughs and reverse shadowing.
- [ ] Known issues, residual risks, and open actions have owners/deadlines.
- [ ] Sign-off records acceptance, exceptions, and transfer time.
- [ ] Stabilization plan includes metrics, support window, and exit criteria.
- [ ] Records have a source of truth, access control, and review triggers.

If recipients cannot access critical dashboards, lack permissions needed for triage, do not know escalation paths, or cannot locate recovery runbooks, the handover fails safe operational conditions. Blockers must be resolved or converted into authorized exceptions with bounds and expiry per governance.

## 19. Common Mistakes

- **Only sending document links:** recipients may lack access or documents may be outdated. Verify access and source of truth.
- **Only holding intro meetings:** fails to prove recipients can operate independently. Use walkthroughs and reverse shadowing.
- **Unclear responsibility transfer time:** incidents may fall through the cracks between teams. Record transfer time and support boundaries.
- **Missing backup owners:** one person on leave can break support capability. Designate primary and secondary owners.
- **Handing over stale diagrams:** leads to investigating wrong dependencies or failure domains. Attach versions and review triggers.
- **Granting overly broad permissions:** creates large blast radius and complicates audits. Use task-based roles and negative tests.
- **Using shared accounts:** prevents actor traceability and makes revocation hard. Use named identities.
- **Only testing login:** fails to verify proper resource permissions. Run positive and negative authorization tests.
- **Not testing paging:** alert rules may exist without reaching on-call. Test end-to-end and verify acknowledgement.
- **Runbooks missing stop conditions:** recipients could worsen incidents. Document expected results, aborts, and escalations.
- **Not disclosing known issues:** the new team repeats investigations or misapplies workarounds. Document impact and limits.
- **No support window:** recipients are abandoned right after sign-off. Agree on stabilization and escalation.
- **Not revoking temporary access:** delivery access persists too long. Maintain a review/revocation plan.
- **Closing findings upon ticket creation:** does not prove the gap is fixed. Require evidence and a reviewer.
- **Not updating records after go-live:** documentation quickly diverges from reality. Assign owners and change triggers.

Handing over service records, architecture, access permissions, and tools enables the operations team to assume responsibility based on accurate information, proper permissions, and verified practical capability. When ownership, support boundaries, access, tooling, runbooks, and knowledge transfer all have evidence, both parties can clearly define acceptance conditions and close gaps before transitioning to routine operations. An ORR grounded in such evidence keeps production handover decisions transparent and reduces the risk of lost context or impaired response after go-live.

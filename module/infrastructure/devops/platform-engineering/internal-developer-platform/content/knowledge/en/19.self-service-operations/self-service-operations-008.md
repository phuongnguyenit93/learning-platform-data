# Transferring Service Ownership and Handing Over Operational Permissions

## Objectives and Context

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the Internal Developer Platform (IDP) is an **internal product** enabling developers to self-create services, provision resources, and deploy via standardized paths. The service catalog, templates, self-service APIs, policies, automation, and operational tools deliver an integrated experience from service creation through ongoing maintenance or retirement.

A service is more than source code and running workloads. It carries business-goal accountability, technical ownership, on-call coverage, production access, deployment pipelines, secrets, data, dependencies, SLOs, costs, and runbooks. When a team disbands, reorganizes, shifts products, ends a vendor engagement, or hands a service to a new operations group, changing the owner name in the catalog **does not automatically transfer real operational accountability and permissions**.

The topic **“Transferring Service Ownership and Handing Over Operational Permissions”** belongs to the **Self-Service Operations** chapter. It focuses on controlled handovers so the receiving team gains full operational capability, the outgoing team leaves old access cleanly on schedule, the service suffers zero coverage gaps, and every step leaves verifiable evidence.

After this lesson, you will be able to:

1. Distinguish business owner, technical owner, operational owner, data owner, and platform owner.
2. Distinguish ownership metadata in the service catalog from real permissions across IAM, cloud, clusters, repositories, and incident tooling.
3. Assemble a transfer package covering service details, dependencies, SLOs, runbooks, data, security, costs, and permissions to hand over.
4. Design workflows for preparation, receiver acceptance, shadowing, cutover, old-access revocation, and post-handover stabilization.
5. Enforce least privilege, group-based access, separation of duties, and time-boxed overlap.
6. Hand over on-call rotations, incident ownership, alert routing, deployment pipelines, secrets, certificates, and operational knowledge.
7. Handle shared services, external dependencies, unregistered resources, and orphaned services lacking clear owners.
8. Build workflow APIs, state machines, audit evidence, and subsystem rollback/compensation mechanisms.
9. Test lingering access, orphan services, failed acceptance, access gaps, and incidents occurring mid-handover.
10. Measure handover lead time, receiver readiness, residual old access, and post-cutover operational health.

**Running scenario:** The `inventory-api` service transfers from `team-inventory` to `team-commerce` following an organizational realignment. The new team needs catalog ownership, repositories, pipelines, production access, alerts/on-call, runbooks, database dependency context, and SLO accountability. During transition, the old team continues supporting while old permissions carry an end date and verified revocation.

Service names, roles, APIs, policies, and timelines in this lesson are **design examples** to be adapted to real IAM systems and processes.

## 1. Service Ownership Encompasses Multiple Responsibilities

### 1.1. No Single Owner Field Covers Every Obligation

A service carries multiple ownership facets:

| Role | Responsibility | Example Decisions |
|---|---|---|
| **Business owner** | Business value, priorities, and budget | Approving SLO/capability changes |
| **Service/product owner** | Roadmap, consumers, and lifecycle | Keeping, splitting, or decommissioning the service |
| **Technical owner** | Architecture, code, quality, and tech debt | Picking migrations or release strategies |
| **Operational owner** | Availability, incidents, capacity, and runbooks | Accountable for on-call/recovery |
| **Data owner** | Classification, retention, access, and data lifecycle | Approving exports, restores, deletions |
| **Security/IAM owner** | Policies, privileged access, security posture | Approving sensitive roles/capabilities |
| **Platform owner** | Runtime, shared infrastructure, platform controls | Supporting clusters, brokers, GitOps |
| **Cost owner** | Budgets, quotas, chargeback, and usage | Approving resource spend |

One person or team may hold multiple roles, yet records must clarify who is **accountable** for each decision. Never assume someone with code-merge rights is also the data owner or incident responder.

### 1.2. Owner Metadata Differs from Operational Access

A service catalog may display:

~~~yaml
service:
  id: inventory-api
  ownerTeam: team-commerce
  technicalContact: commerce-platform-oncall
  lifecycle: production
~~~

Updating `ownerTeam` does not automatically:
- Add `team-commerce` to repository permissions.
- Transfer GitOps apps, cloud projects, or Kubernetes RBAC.
- Update alert routing and on-call schedules.
- Transfer ownership of databases, queues, secrets, or certificates.
- Revoke `team-inventory`'s access.
- Shift budgets, cost centers, or approval policies.
- Update support agreements with dependency teams.

Thus, the catalog is an **ownership index and workflow starting point**. Actual permissions must transition across each authoritative system and be verified.

### 1.3. Ownership Must Be Scoped

Never assign owners by bare service name alone. Clarify scope:

- Which services and subcomponents belong to the team?
- Which environments: development, staging, production?
- Which regions, tenants, accounts, clusters, and namespaces?
- Which team owns any shared resources?
- Does the team hold deploy, log-read, scale, rollback, secret-rotate, or read-only rights?
- Who approves data access, security exceptions, and destructive actions?
- Where do responsibilities end when calling shared platform capabilities or vendors?

Clear scoping prevents accidentally handing over control of shared infrastructure.

## 2. Distinguishing Ownership, Accountability, and Authorization

### 2.1. Three Distinct Questions

- **Ownership:** which group maintains the service or resource?
- **Accountability:** who bears final responsibility for an outcome/decision?
- **Authorization:** which principal may execute which action on which target?

A team listed as owner does not imply every member holds production access. Conversely, an engineer granted break-glass access during an incident does not become the service owner.

### 2.2. Comparison Table

| Scenario | Ownership | Authorization | Handling |
|---|---|---|---|
| New team listed as owner, IAM unchanged | Metadata moved (or incomplete) | New team lacks needed rights | Do not close handover; provision and test permissions |
| Old team keeps admin post-cutover | Ownership transferred | Old permissions linger | Revoke/audit old privileges |
| Platform team runs cluster | Platform owns runtime layer | Task-scoped cluster rights | Preserve boundary; do not give service teams cluster-admin |
| Vendor supports under contract | Internal owner stays accountable | Vendor gets bounded, time-limited access | Delegated access and monitoring |
| Shared DB with many consumers | Data/platform owner may differ from service owner | Schema/role-scoped rights | Hand over consumer responsibilities, never DB superuser |
| Temporary on-call support | Ownership unchanged | Temporary incident access | Time-boxed JIT grant; no owner change |

### 2.3. Never Use Transfers for Implicit Privilege Escalation

When receiving a service, the new team needs sufficient capabilities to operate it—not blindly inheriting every privilege held by the old team. Map **permissions by action**:
- Read catalog/metadata.
- Read logs/metrics/traces.
- Deploy/rollback via pipeline.
- Scale/restart via action contracts.
- Manage scoped configuration.
- Access data per classification.
- Rotate secrets/certificates per process.
- Approve high-risk operations.
- Manage IAM or policies only under an explicit separate mandate.

## 3. When Is Ownership Transfer Needed?

### 3.1. Common Triggers

- Organizational restructuring or team changes.
- Product group mergers or splits.
- Transitioning a service from product engineering to operations/platform teams.
- Vendor or contractor offboarding.
- Moving services across business units or regions.
- Splitting a monolith into multiple services.
- A team disbands or loses on-call capacity.
- Migrating onto a managed platform or managed service provider.
- Changes in data ownership, regulatory boundaries, or cost centers.
- Decommissioning a service while transferring retained data/resources to a successor owner.

Not every contact tweak is an ownership transfer. Swapping this week's primary responder is a schedule update; shifting accountability and operational permissions requires a structured workflow.

### 3.2. Triggers Must Create a Handover Record

A transfer request should capture:

- Service ID and resource scope.
- Current owner and proposed owner.
- Reason, effective date, and deadline.
- Initiator, approver, and coordinator.
- Affected environments, regions, and dependencies.
- Whether an overlap period applies and its duration.
- Any active incidents, changes, or deployments.
- Data/security constraints.
- Acceptance criteria and rollback/hold criteria.

If the current owner has already disbanded or is unresponsive, invoke an **orphan ownership escalation** with authorized platform/business leadership. Never auto-assign a service to whichever team happens to have access.

### 3.3. Single Service, Resource Group, or Portfolio?

Transfers can span:
- **Single service:** one service and its dedicated resources.
- **Service family:** API, worker, database schema, queue, and batch jobs in one domain.
- **Shared component:** resources with multiple consumers and co-accountable owners.
- **Portfolio/team transfer:** multiple services with dependencies and phased cutover waves.

Scope must resolve from the catalog and inventory; never assume every resource sharing a prefix belongs to the same owner.

## 4. Service Transfer Package: What Must Be Handed Over

### 4.1. Minimum Package

| Area | Contents to Hand Over |
|---|---|
| Identity | Service ID, owners, contacts, escalation paths, team groups |
| Architecture | Context diagrams, components, data flows, dependencies |
| Source | Repositories, branch protections, CODEOWNERS, release tags |
| Delivery | CI/CD pipelines, deploy permissions, artifacts, rollback steps |
| Runtime | Accounts, clusters, namespaces, resource IDs, scaling configs |
| Operations | SLOs/SLIs, dashboards, alerts, runbooks, on-call schedules |
| Data | Databases, schemas, queues, ownership, classification, retention |
| Security | Threat models, IAM roles, secrets, certificates, policies |
| Reliability | Capacity, backup/restore, DR, failure modes, error budgets |
| Dependencies | Upstream/downstream services, contracts, owners |
| Cost | Budgets, quotas, cost centers, commitments |
| Lifecycle | Support windows, maintenance, deprecations, roadmap |
| Evidence | Recent incidents, changes, known risks, open action items |

### 4.2. Knowledge Handover Must Prove Operational Capability

Sending a folder of docs is insufficient. The receiving team should practice:
- Finding dashboards and verifying health.
- Triaging common alerts.
- Deploying a safe staging release.
- Executing a sandbox rollback.
- Looking up logs/traces for a specific request.
- Isolating a failing dependency.
- Running a backup/restore drill if within scope.
- Opening an incident and paging the right escalations.
- Requesting and verifying expiry/revocation of a JIT session.
- Knowing when to engage platform, security, or data owners.

**Acceptance must be capability-based**, not merely acknowledging receipt of links.

### 4.3. Never Hand Over Secrets via Documents or Chat

Secret handover requires:
- Identifying the authoritative secret manager.
- Transferring access via groups/roles or generating new credentials.
- Rotating credentials whenever personnel depart or trust boundaries shift.
- Verifying consumers adopt the new secret.
- Revoking old credentials and confirming zero lingering sessions/replicas use them.
- Recording references/versions/rotation evidence—never writing plaintext into transfer packages.

## 5. Transfer Readiness and Blocking Criteria

### 5.1. Service Readiness

Before cutover, verify:
- Service is healthy, or open incidents/degradations are explicitly documented.
- Current and receiving owners have confirmed.
- Resource inventory and dependency graph have sufficient coverage.
- Runbooks, dashboards, alert routes, and on-call schedules work.
- New team's pipeline and deploy/rollback permissions are tested.
- Backup/restore, data access, and security controls are verified.
- Secrets/certificates have clear owners and rotation paths.
- Open incidents, changes, approvals, and maintenance windows are transferred.
- Support boundaries and post-cutover escalation paths are defined.

### 5.2. Hard Blockers vs. Accepted Risks

| Condition | Handling |
|---|---|
| No authorized new owner | `BLOCK` transfer |
| New team lacks access to required pipelines | `BLOCK` production cutover |
| No on-call coverage for a critical service | `BLOCK` or keep approved transition owner |
| Database/data owner hasn't approved | `BLOCK` data-responsibility transfer |
| Secrets lack known origin or compromised credential found | `SECURITY` remediation prior to/alongside handover |
| Dependency owner hasn't agreed | Document boundary; don't transfer out-of-scope accountability |
| Minor non-critical runbook gaps | Conditional acceptance with remediation deadline |
| Active known incident | May proceed only if incident commander confirms ownership handoff |
| Cost center unupdated | Can split out as a finance task if policy permits |

Never use a checklist checkbox to gloss over a hard blocker. Any accepted residual risk needs **an accountable acceptor, scope, deadline, and remediation plan**.

### 5.3. Receiver Acceptance

The receiving owner should confirm:
- Clear understanding of service boundaries and obligations.
- Sufficient permissions across approved roles/capabilities.
- Verified ability to deploy, roll back, and read telemetry.
- Active on-call schedule and escalation path.
- Understanding of data and security obligations.
- Awareness of known risks, tech debt, and open incidents.
- Agreement on effective date and overlap support.
- Named accountable owner post-cutover.

An email saying “handover received” proves nothing if permissions or runbooks don't work.

## 6. Designing New Permissions Around Least Privilege

### 6.1. Mapping Responsibilities to Capabilities

Do not clone all group memberships from the outgoing team. Assign capabilities needed per receiving role:

| Capability | Typical Group | Notes |
|---|---|---|
| `service.catalog.manage` | Service owner/maintainer | Metadata, lifecycle, contacts |
| `source.read` | Developer/on-call | Scoped code/config read |
| `source.write` | Maintainer/reviewer | Subject to branch protections |
| `pipeline.deploy.staging` | Release engineer/service team | Non-prod deployments |
| `pipeline.deploy.production` | Authorized release/on-call | Subject to approvals and change policy |
| `runtime.inspect` | On-call/service team | Read-only runtime signals |
| `logs.read` | On-call/service team | Data masking and scoping |
| `service.restart` | Approved on-call | Action contracts and production gates |
| `service.capacity.scale` | Service operator | Quotas, SLOs, capacity limits |
| `data.read` | Data-approved roles | Schema/tenant/field-level access |
| `secrets.rotate` | Security/service owner | Does not imply reading all plaintext secrets |
| `iam.manage` | IAM/platform delegated admins | Separated from routine service maintenance |

### 6.2. Group-Based Access Is More Durable Than Individual Grants

Prefer owned groups/roles with clear membership workflows, e.g.:
- `team-commerce-service-maintainers`
- `team-commerce-production-oncall`
- `team-commerce-data-readers`
- `platform-gitops-operators`

These names are illustrative. Every group needs:
- An authoritative owner.
- Clear purpose and scope.
- Periodic membership reviews/expiry.
- Mappings to IAM/RBAC/pipelines.
- Join/leave and emergency revocation processes.
- Audited membership changes.

Never create unowned groups or let production access depend on a single departed individual.

### 6.3. Test New Access Before Revoking Old Access

The receiving team must test:
- Reading catalog, repos, and pipelines.
- Running deploys/rollbacks in test environments.
- Viewing production telemetry per policy.
- Triggering a test incident escalation.
- Executing required self-service day-2 operations.
- Requesting JIT access and verifying expiry/revocation.

**Never revoke outgoing permissions before the new team has a verified operational path**, unless a security incident forces immediate revocation—in which case an authorized transition owner/emergency responder must bridge operations.

### 6.4. Time-Bounded Overlap Does Not Mean Shared Admin

An overlap window lets the new team shadow the old team. Enforce:
- Grant only permissions required for transition.
- Enforce explicit expiry dates.
- Never transfer broad owner-level or IAM admin automatically.
- Start with read-only/shadow access, moving to write/deploy once ready.
- Taper down and revoke old access post-acceptance.
- Record owner, justification, and audits for all overlap access.

### 6.5. Human Identities vs. Workload Identities

Service-to-service credentials, CI runners, deployment identities, and cloud workload roles must not transfer simply by changing a human account owner. Check:
- Which workload principal executes deploys/runtime?
- Who is allowed to impersonate or approve?
- Secret/certificate rotations and trust relationships.
- Owner of CI/CD connections and repository app installations.
- How to revoke old tokens without breaking live workloads.
- Evidence confirming the provider accepts the new principal.

A service account continuing to run post-transfer does not mean the old team should still be able to invoke or impersonate it.

## 7. Phased Handover Process

### 7.1. Standard Transfer Flow

~~~mermaid
flowchart TD
    Request["Transfer requested"] --> Resolve["Resolve service and resource scope"]
    Resolve --> Assess["Readiness, dependencies, risks"]
    Assess --> Accept{"Receiving owner accepts?"}
    Accept -- "No" --> Hold["Hold / remediate / escalate"]
    Accept -- "Yes" --> Grant["Grant scoped access to new owner"]
    Grant --> Test["Test access, deploy, on-call and recovery"]
    Test --> Shadow["Shadow and reverse-shadow"]
    Shadow --> Cutover["Cutover accountability and routing"]
    Cutover --> Revoke["Revoke old owner access by scope"]
    Revoke --> Verify["Verify permissions and operational health"]
    Verify --> Stabilize["Post-transfer observation"]
    Stabilize --> Close["Close transfer with evidence"]
~~~

Not all transfers require the same overlap length. A low-criticality internal tool may transfer quickly; a payments or data-platform service may need multiple shadow rotations, restore drills, and approvals.

### 7.2. Phase 1 — Initiate and Resolve Scope

- Verify current owner, proposed owner, and initiator authority.
- Resolve service IDs, resource UIDs, environments, regions, and tenants.
- Identify subservices, shared components, and dependency edges.
- Locate separately owned systems: Git, cloud accounts, clusters, databases, secrets, monitoring, paging, CI/CD.
- Attach incident/change/project reference and effective date.
- Tag transfer type: team reorg, vendor exit, split, merge, or lifecycle move.

If scope is unclear, log an inventory gap and assign an owner—never grant wildcard permissions to compensate for unknown resources.

### 7.3. Phase 2 — Prepare and Readiness Review

Current owner assembles the transfer package; receiving owner reviews:
- Architecture, SLOs, dependencies, and operational risks.
- Open incidents, changes, known issues, and tech debt.
- Pipelines, rollbacks, access, runbooks, and escalations.
- Data classification, retention, backup/restore.
- Secrets/certificates and rotation schedules.
- Costs/budgets/quotas.
- External/vendor contracts and support boundaries.

Blockers need explicit decisions: remediate, conditionally accept, split scope, or delay cutover. Never silently transfer accountability when on-call coverage is missing.

### 7.4. Phase 3 — Provision Access for the Receiver

- Create new groups/roles per permission mapping.
- Apply permissions across authoritative IAM/providers.
- Verify repository, pipeline, runtime, telemetry, and data access.
- Test production JIT access and approval flows.
- Check workload identities/CI credentials if ownership shifts.
- Record grant IDs, provider references, and overlap expiration.

Provision new access before cutover so shadowing works. Never grant broader admin privileges than needed just to avoid permission errors on handover day.

### 7.5. Phase 4 — Shadow and Reverse-Shadow

**Shadowing:** new team observes old team handling alerts, releases, incidents, capacity, and recovery. **Reverse-shadowing:** new team drives operations while old team observes and backs them up.

Capability evidence can include:
- A test deployment/rollback.
- A simulated alert drill or tabletop incident.
- Querying logs/traces and isolating dependencies.
- Validating backup/restore paths.
- Exercising JIT access, expiry, and revocation.
- Running routine operational runbooks.
- Escalating through proper channels.

Never trigger destructive production operations solely as proof of capability. Use sandboxes, staging, dry runs, or authorized game days.

### 7.6. Phase 5 — Accountability Cutover

At cutover:
- Receiving owner confirms readiness.
- Service catalog updates owner with an effective timestamp.
- Alert routing, on-call schedules, and incident escalations switch to the new team.
- Pipeline approval/release ownership updates per policy.
- Resource ownership tags and budgets update.
- Open incidents/changes have named owners.
- Transition overlap begins or ends per schedule.
- Receiving team confirms primary operational accountability.

Cutover is an **evidenced, timestamped milestone**, not just someone editing an owner text box.

### 7.7. Phase 6 — Revoke and Stabilize

Once the receiver has passed tests and cutover is effective:
- Remove outgoing memberships from service-specific groups.
- Revoke unneeded role bindings, tokens, PATs, deploy keys, and cloud grants.
- Transfer or rotate secrets/certificates where trust boundaries shifted.
- Close old JIT grants/sessions and inspect provider state.
- Remove vendor access per contract.
- Verify zero lingering permissions via inherited groups or nested memberships.
- Monitor alerts, deployments, and incident handling over an observation window.
- Close transfer once evidence and open items are accepted.

Never revoke platform-wide rights the outgoing team still needs for other services. Revoke strictly by **resource/capability scope**.

## 8. Handing Over On-Call, Incidents, and Operational Knowledge

### 8.1. Confirmed Alert Routing and Schedule Transfers

Even with IAM updated, a transfer fails if pages still wake the old team—or nobody at all. Verify:
- On-call schedules and escalation policies.
- Service ownership in incident management tools.
- Alert labels, routing rules, and notification targets.
- Runbook links and dashboard permissions.
- Paging integrations/service accounts.
- Maintenance windows and suppression rules.
- Incident commander/delegate mappings.

At cutover, run an authorized test alert confirming the new team receives notifications properly—without generating unnecessary noisy pages just for testing.

### 8.2. Open Incidents and Changes Require Clear Handoffs

Every open incident/change needs:
- Incident/change ID and severity/status.
- Current incident commander and action owner.
- Customer/business impact.
- Known timeline, hypotheses, mitigations, and residual risks.
- Next action, deadline, and assignee.
- Communication channels and stakeholders.
- Escalation/rollback triggers.
- Evidence/runbook links.

Never hand over an active incident merely by editing service ownership and assuming the new team knows the context. Keep the outgoing incident commander until a formal handoff checkpoint completes.

### 8.3. Runbooks and Knowledge Need Active Maintainers

Handover docs need versions, owners, review dates, and source links. Clearly mark:
- Which runbooks have been rehearsed.
- Steps requiring privileged permissions.
- Commands reserved solely for incidents.
- Unverified steps.
- Known failure modes and recovery limits.
- External contacts/escalations.
- Obsolete docs to retire.

Never copy secrets, private data, or credentials into wikis or transfer packages “to make it easier for the new team.”

### 8.4. On-Call Readiness Is More Than Names on a Calendar

Evaluate:
- Enough trained responders on rotation.
- Off-hours and timezone coverage.
- Responders hold required JIT eligibility.
- Backup escalations when primary/secondary miss pages.
- Platform/data/security support contacts.
- Runbooks for all critical alerts.
- Buffer for overlapping incidents or PTO.

If the new team lacks full on-call readiness, arrange time-boxed transition coverage with a clear accountable owner rather than silently routing pages to an unprepared team.

## 9. Handing Over Repositories, CI/CD, and Release Authority

### 9.1. Repository Access and Ownership

Transfer:
- Repository owner/admin groups and `CODEOWNERS`.
- Branch protections, required reviewers, and merge policies.
- CI secrets, deploy keys, webhooks, and app installations.
- Artifact registry permissions and retention.
- Release tags, signing identities, and provenance.
- Dependency update automation and security scanning.
- Repository rulesets and audit settings.

Transferring repo ownership must not break audit history, commit provenance, or signed release artifacts. Never remove the old team from shared repos where they still maintain other projects.

### 9.2. Pipeline and Deployment Permissions

Inspect:
- Pipeline definitions and runners/agents.
- Environment approvals and protected variables.
- Deployment service principals/workload identities.
- GitOps application ownership.
- Artifact promotion, signing, and image registries.
- Rollback flows and deployment locks.
- Change management links and release calendars.
- CI/CD audit logs.

The receiving team must run a test release proving the deploy identity works. If a deploy principal is shared, record who may trigger it and how actor-to-principal auditing works.

### 9.3. Release Authority and Separation of Duties

Do not assume the receiving team can self-approve every production release. Define:
- Who can create changes.
- Who reviews/approves.
- Who triggers deployments.
- Who holds emergency rollback authority.
- When security/data owner approval is mandatory.
- Who administers branch protections or deployment policies.

For critical services, platform/release engineering may remain policy owner while the service team assumes technical ownership. Document this boundary in the catalog and runbooks.

## 10. Data, Dependencies, and Shared-Resource Handovers

### 10.1. Service Owners Are Not Automatically Data Owners

Service transfers can entail data responsibilities without shifting ultimate data ownership. Separate:
- Application service owner.
- Database/platform operator.
- Business data owner.
- Data steward/governance contact.
- Security/privacy owner.

A new team may operate a consumer without authority to decide retention, exports, or deletion. Those remain governed by data policy and approvals.

### 10.2. Databases and Queues

Transfer packages need:
- Resource IDs, schemas, tables, queues, and regions.
- Owners, consumers, and access patterns.
- Data classification, encryption, and key management.
- Backup/PITR, restore drills, RPO/RTO.
- Retention, archival, and deletion policies.
- Replication, failover, and maintenance windows.
- Connection credentials, rotation, and pool behavior.
- Queue partitions, DLQs, retry, and replay policies.
- Shared consumers and downstream contracts.

Never grant DB superuser simply because the new team needs to debug one schema; scope permissions by role/schema and task.

### 10.3. Dependency Graphs and Shared Ownership

Services often depend on:
- Shared databases, caches, queues, or object storage.
- Identity providers, secrets managers, certificate authorities.
- Service meshes, API gateways, DNS, and network policies.
- Vendor APIs or external SaaS.
- Shared libraries, base images, and platform operators.

Handovers must confirm dependency owners and escalation paths. Taking ownership of a service does not make the team owner of a shared database or cluster.

### 10.4. Splitting or Merging Services

When splitting one service into several:
- Define clear data and API boundaries.
- Transfer resource ownership component by component.
- Update catalog/dependency graphs and `CODEOWNERS`.
- Split alerts, SLOs, dashboards, and cost allocations.
- Separate IAM groups and deployment environments.
- Plan dual-running and data reconciliation if needed.

When merging, designate a single clear owner for shared resources and preserve old service history. Never leave one resource with two co-equal owners and no tie-breaking decision path during incidents.

### 10.5. Vendor and Managed Service Offboarding

When a vendor exits:
- Inventory named accounts, service principals, API keys, and support access.
- Check remote access, VPNs, bastions, certificates, and session brokers.
- Rotate credentials potentially known to the vendor.
- Revoke delegated grants and verify provider-side removal.
- Transfer runbooks, escalation contacts, support tickets, and warranties.
- Confirm ownership of data/artifacts and operational continuity.
- Archive evidence of revocations, rotations, and contract end dates.

Disabling a user login is never enough when tokens, keys, automation identities, or nested group memberships persist.

## 11. IAM Cutover: Transitioning Access Without Gaps

### 11.1. Provision New, Verify, Then Revoke Old

A reliable sequence:
1. Resolve the receiving team's groups from the identity provider.
2. Provision new permissions across repos, cloud, clusters, CI/CD, monitoring, and runtime per mapping.
3. Verify real memberships and effective permissions.
4. Exercise required operations using the receiver's identity.
5. Cut over alerts/on-call and accountability.
6. Remove outgoing service-scoped permissions.
7. Verify providers revoked old roles/tokens/sessions.
8. Reconcile systems with slow membership propagation.

This is a controlled **staged overlap**. Immediate revocation of outgoing access may be mandatory upon compromise or termination; when that happens, ensure an authorized emergency operator bridges service coverage while rapidly provisioning the receiver.

### 11.2. Before-and-After Access Matrix

| Principal/Group | Before Transfer | During Overlap | After Cutover |
|---|---|---|---|
| Team-inventory maintainers | Maintainer per policy | Scoped/expiring transition support | Removed from service-specific grants |
| Team-commerce maintainers | None or read-only | Tested staged permissions | Maintainer per responsibility |
| Team-commerce on-call | No production JIT | JIT + shadowing | Primary on-call |
| Platform operators | Shared platform duties | Unchanged boundary | Unchanged boundary |
| Data owner | Data governance | Approves data changes | Retains data governance rights |
| Vendor support | Contract scope | Time-boxed if still under contract | Revoked post contract end |

Do not strip `team-inventory` from unrelated systems; remove only permissions tied to the transferred service. Evaluate inherited group memberships separately.

### 11.3. Effective Permissions Matter More Than Role Names

Identical role names can conceal very different real access due to:
- Nested groups and inherited roles.
- Cloud organization/project hierarchies.
- Kubernetes `ClusterRoleBinding`s.
- Repository organization/team permissions.
- CI/CD environment protections.
- Service account impersonation.
- IAM policies attached at parent resources.
- Active break-glass or temporary grants.

Query effective permissions directly from each provider or entitlement-review tool rather than reading catalog group lists alone.

### 11.4. Do Not Grant Every Member Broad Access During Transfers

A new team group does not mean every member needs production rights. Separate maintainers, deployers, on-call responders, data readers, and approvers; apply periodic membership reviews and capability-scoped JIT. Sensitive actions may still require MFA, independent approval, or time-bound elevation.

### 11.5. Credential and Trust Transitions

When the outgoing team managed deploy keys, certificates, or service principals:
- Separate workload-used credentials from human-used credentials.
- Issue new identities/credentials whenever trust boundaries change.
- Roll out updated workload references via rolling/overlap strategies.
- Verify live traffic/requests authenticate with the new identity.
- Revoke old credentials, sessions, and tokens.
- Check caches, connection pools, and slow consumers.
- Record fingerprints/references—never plaintext secrets.

Ownership transfer doesn't automatically demand rotating every secret. Decide based on who could access them, exposure risk, and trust boundary shifts—after completing a full inventory.

## 12. APIs and State Machine for Service Transfers

### 12.1. Scoped Transfer Request

~~~json
{
  "transferId": "TRF-204",
  "serviceId": "inventory-api",
  "fromOwner": "team-inventory",
  "toOwner": "team-commerce",
  "effectiveAt": "2027-02-01T10:00:00Z",
  "scope": {
    "environments": ["staging", "production"],
    "regions": ["region-a"],
    "resources": [
      "deployment/dep-502",
      "database/schema-inventory",
      "queue/inventory-events"
    ]
  },
  "reason": "organization-realignment",
  "transition": {
    "overlapUntil": "2027-02-08T10:00:00Z",
    "supportOwner": "team-inventory"
  },
  "acceptance": {
    "required": [
      "repository-access-tested",
      "production-jit-tested",
      "oncall-route-tested",
      "rollback-drill-completed"
    ]
  }
}
~~~

This is illustrative IDP-designed JSON. The backend must resolve resource references from catalog/inventory and verify current owner and initiator permissions—never trusting self-declared client scopes.

### 12.2. Transfer State Machine

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> SCOPED: resource and owner resolution
    SCOPED --> ASSESSING: readiness and dependency review
    ASSESSING --> BLOCKED: hard blocker
    BLOCKED --> ASSESSING: remediation
    ASSESSING --> ACCEPTED: receiving owner accepts
    ACCEPTED --> PROVISIONING: new scoped access
    PROVISIONING --> TESTING: provider permissions confirmed
    TESTING --> SHADOWING: operational tests pass
    SHADOWING --> CUTOVER_READY: acceptance evidence complete
    CUTOVER_READY --> CUTOVER: effective ownership changes
    CUTOVER --> REVOKING_OLD: revoke old scoped access
    REVOKING_OLD --> STABILIZING: revoke verified
    REVOKING_OLD --> REVOCATION_PENDING: provider state unknown
    REVOCATION_PENDING --> STABILIZING: reconciliation confirms
    STABILIZING --> COMPLETED: observation and audit pass
    CUTOVER --> ROLLBACK_REQUIRED: service ownership handoff fails
    ROLLBACK_REQUIRED --> SHADOWING: restore previous accountable owner
    COMPLETED --> [*]
~~~

**Ownership changed**, **new access active**, and **old access revoked** must stay distinct states. Accountability can cut over before every old grant finishes revoking, keeping the transfer in `STABILIZING`/`REVOCATION_PENDING` with an assigned owner. Never mark `COMPLETED` until old access removal is verified.

### 12.3. Transfer Creation and Status APIs

~~~http
POST /platform/v1/services/inventory-api/transfers
Content-Type: application/json

{
  "toOwner": "team-commerce",
  "reason": "organization-realignment",
  "effectiveAt": "2027-02-01T10:00:00Z",
  "overlapUntil": "2027-02-08T10:00:00Z"
}

HTTP/1.1 202 Accepted
Location: /platform/v1/transfers/TRF-204
~~~

Tracking:

~~~http
GET /platform/v1/transfers/TRF-204
~~~

Responses should include state, scope, blockers, acceptance evidence, provider grant statuses, on-call cutover status, revocation status, owners, and deadlines. Never expose role/policy details for unrelated services to unauthorized callers.

### 12.4. Transfers Cannot Pretend to Be Atomic Distributed Transactions

A transfer spans independent providers: catalog, IAM, Git, cloud, paging, databases, secrets, and finance. No single distributed transaction wraps them all. The orchestrator needs:
- Durable workflow state and per-step operation IDs.
- Idempotent provider adapters.
- Retries and actual-state reconciliation.
- Compensation where steps are reversible.
- Manual intervention for irreversible side effects.
- Explicit owners/deadlines for blockers.
- Audit events on every transition.

Never blindly retry creating role bindings after a timeout; query the provider first to see if the grant already exists.

## 13. Audit Evidence and Ownership History

### 13.1. Ownership History Must Be Effective-Dated

The service catalog should retain:
- Previous owner and new owner.
- Effective start/end timestamps.
- Initiator, approver, and receiving owner.
- Transfer ID and reason.
- Resource scope and environments.
- Acceptance decisions/evidence.
- IAM/group changes and provider references.
- On-call/alert routing changes.
- Old access revocation outcome.
- Known risks and support overlap terms.

Never overwrite old owner fields and lose history. Maintain an **ownership history** answering who was accountable at any past point in time.

### 13.2. Event Taxonomy

Illustrative events:

| Event | Contents |
|---|---|
| `ownership.transfer.requested` | Who requested transferring from whom to whom |
| `ownership.scope.resolved` | Verified resource and dependency scope |
| `ownership.readiness.assessed` | Blockers, risks, and acceptance criteria |
| `ownership.accepted` | Receiver confirms accountability |
| `access.provisioned` | New permissions created |
| `access.verified` | Effective permissions tested |
| `operational.shadow.completed` | Shadow/reverse-shadow evidence |
| `ownership.cutover` | Accountability shifted at specific timestamp |
| `alert.route.changed` | On-call/alert routing updated |
| `access.revocation.requested` | Old access removal requested |
| `access.revoked` | Provider confirmed old access removed |
| `ownership.transfer.completed` | Transfer met Definition of Done |
| `ownership.transfer.blocked` | Unresolved blocker exists |
| `ownership.transfer.rolled_back` | Handoff reverted by decision |

### 13.3. Structured Evidence Record

~~~json
{
  "eventId": "evt-trf-204-17",
  "eventType": "ownership.cutover",
  "schemaVersion": "1.0",
  "occurredAt": "2027-02-01T10:00:00Z",
  "transferId": "TRF-204",
  "serviceId": "inventory-api",
  "fromOwner": "team-inventory",
  "toOwner": "team-commerce",
  "effectiveScope": {
    "environments": ["staging", "production"],
    "resourceRefs": ["deployment/dep-502"]
  },
  "actor": "user:transfer-coordinator",
  "approver": "user:platform-owner",
  "acceptanceEvidenceRef": "evidence/acceptance-204",
  "accessStatus": {
    "newOwnerVerified": true,
    "oldOwnerRevocation": "PENDING"
  },
  "source": "idp-ownership-workflow"
}
~~~

This illustrates cutover occurring while old-access revocation remains pending. The workflow must not transition to `COMPLETED` until remaining conditions resolve.

### 13.4. Correlation and Provenance

Link transfer IDs to:
- Service/resource UIDs and ownership graph revisions.
- Identity provider change IDs.
- Repository/team permission changes.
- CI/CD environment approvals.
- Cloud/IAM/RBAC provider event IDs.
- Pager/on-call schedule change IDs.
- Secret/certificate rotation references.
- Incident/change/project IDs.
- Acceptance test/evidence references.

Never store plaintext secrets, private keys, or customer payloads in transfer audits. Events need actor, effective principal, timestamp, and provider provenance sufficient for independent verification.

### 13.5. Ownership History Is Access-Controlled Data

Everyone may need to see who currently owns a service, yet not everyone should see org restructuring reasons, personnel notes, security exceptions, or granular permission lists. Scope views:
- Public/internal catalog view: current owner and contacts.
- Service team view: operational handoff and scoped access status.
- Security/IAM audit: group/role changes, approvals, and revocation evidence.
- Business/compliance view: accountable owner and effective history.
- Platform operator: technical state and provider references within duty scope.

## 14. Handling Interrupted Transfers and Rollbacks

### 14.1. Not Every Step Can Be Reversed

| Step | Compensation Capability |
|---|---|
| Create new group | Can disable/delete after verifying unused |
| Grant new access | Can revoke |
| Update catalog owner | Can revert while preserving history |
| Switch alert routing | Can restore old routing if old owner still has coverage |
| Switch repo admin | Can restore old group per policy |
| Rotate credential | Cannot always revert to old secret; must rotate forward |
| Change data owner/legal accountability | Requires formal approval and effective date, not metadata edit |
| Terminate vendor account | May not restore contract/account |
| Delete resources/data | Potentially irreversible |

Transfer rollbacks must be designed as **per-subsystem compensation**, never assuming a single global Undo button.

### 14.2. When the Receiver Fails Acceptance

Options:
- Keep current owner accountable.
- Extend time-boxed transition support with approval.
- Narrow transfer scope and hand over component by component.
- Train and retest missing capabilities.
- Designate an alternate authorized owner.
- Pause transfer and preserve current access during remediation.

Never cut over merely because a calendar target arrived if on-call coverage or minimal operational permissions are missing.

### 14.3. Incidents Occurring Mid-Transfer

If an incident opens during shadowing or cutover:
- Incident commander designates who leads.
- Record handoff timestamp and scope.
- Receiver can shadow or co-respond per role.
- Never flip alert routing back and forth mid-incident without confirmation.
- Grant needed extra access under incident/JIT policies.
- Keep current or transition owner accountable until handoff is formally accepted.
- Post-incident, update acceptance evidence and transfer schedule.

Never let a mid-cutover incident create a gap where “old team thought they handed it over, new team thought they hadn't taken it yet.”

### 14.4. Orphan Services or Unresponsive Owners

If the outgoing team disbanded or no owner remains:
- Escalate to business leadership/platform governance.
- Gather evidence from catalog, repo `CODEOWNERS`, IAM groups, on-call, and incident history.
- Appoint an interim accountable owner with explicit mandate.
- Inventory resources and unknown dependencies.
- Issue necessary temporary access to responders.
- Never dump broad permissions on a team merely because they happen to hold a resource.
- Record rationale, interim ownership deadline, and plan for permanent ownership.

## 15. Case Study: Transferring `inventory-api` from `team-inventory` to `team-commerce`

### 15.1. Context and Scope

Commerce domain reorganization transfers roadmap, product accountability, and on-call for `inventory-api` from `team-inventory` to `team-commerce`. The service runs staging/production in `region-a`, uses database schema `inventory`, queue `inventory-events`, and calls `pricing-api`.

The transfer package scopes:
- Repositories and `CODEOWNERS`.
- GitOps application, Deployment, service account, and artifact registry.
- Alert rules, dashboards, on-call schedules, and incident history.
- Database schema, queue, backup/restore, and data owner.
- Secrets/certificates, external integrations, and rotation procedures.
- SLOs, error budgets, capacity/quotas, and cost center.
- Dependency owners for `pricing-api`, database platform, and messaging platform.

Data governance retains database data ownership; `team-commerce` takes application consumer and schema-migration responsibilities per policy. The platform team retains cluster/GitOps controller ownership.

### 15.2. Permission Mapping

| Action | `team-commerce` Post-Transfer | `team-inventory` Post-Transfer |
|---|---|---|
| Read source & catalog | Maintainer | Read-only during overlap if needed |
| Merge code | Per `CODEOWNERS`/review | No standing permission |
| Deploy staging | Provisioned and tested | Transition support if approved |
| Deploy production | Per release policy | Revoked post-cutover |
| Read runtime/logs | Scoped on-call JIT | JIT only if assisting approved incident |
| Rotate service secret | Via secret manager workflow | No access post-handoff |
| Manage cluster | None | Platform team |
| Approve data exports | Data owner policy | Data owner policy |

### 15.3. Illustrative Handover Timeline

~~~text
D-10  Transfer requested; current/proposed owners resolved
D-8   Inventory, dependencies and risk assessment completed
D-6   New groups and repository/pipeline permissions provisioned
D-5   Receiving team tests staging deploy and runtime inspection
D-4   Shadowing: old team leads operational walkthrough
D-2   Reverse-shadowing: new team leads release and incident drill
D-1   On-call schedule, alert routing and open work reviewed
D0    Ownership cutover at approved effective time
D+1   Old service-specific access revoke and provider verification
D+7   Stabilization review; close overlap and remaining actions
~~~

This timeline is illustrative. Transfers involving data migrations, vendor contracts, regulated workloads, or open critical incidents may take longer.

### 15.4. Definition of Done

- `team-commerce` holds scoped repo, pipeline, runtime, and JIT permissions.
- New team executed release/rollback tests and knows escalation paths.
- Alert routes and on-call schedules switched and verified.
- Catalog ownership carries an effective timestamp.
- Database/data governance boundaries documented.
- `team-inventory` had unneeded service-specific access revoked.
- Workload identities/CI principals operate cleanly with audits.
- Open incidents/changes assigned to new or transition owners.
- SLOs, dependencies, costs, and known risks accepted.
- Transfer history, provider refs, and acceptance evidence complete.

## 16. Testing Transfers and Operational Permissions

### 16.1. Test Matrix

| Layer | Positive Test | Negative/Failure Test |
|---|---|---|
| Catalog ownership | Accurate current/new owner and effective date | Metadata changed without IAM changes |
| Resource scope | Accurate UID/region/env | Shared resources missed or mis-scoped |
| Acceptance | New owner verifies capabilities | Accepted before pipeline/on-call works |
| Group mapping | Role-accurate memberships | Nested groups retain old rights |
| Repository | `CODEOWNERS`/branch protections updated | Old team retains admin |
| CI/CD | New principal deploys cleanly | Unowned shared deploy key |
| Runtime | New on-call JIT access works | Cluster-wide admin over-provisioned |
| Pager | Alerts reach new team | Schedule moved while routing rules stayed stale |
| Data | Clear data owner vs. consumer scope | Service owner mistakenly made DB admin |
| Secrets | Clean rotation/consumer checks | Old credentials/sessions remain usable |
| Vendor | Delegated access expired | API tokens/VPN accounts stay active |
| Open incidents | Clear action owner/commander | Incident orphaned at cutover |
| Audit | Evidence for old/new access | Only owner metadata edited |
| Rollback | Per-subsystem compensation | Assumes single global Undo button |

### 16.2. Priority Negative Tests

1. Proposed owner outside org or lacking mandate → transfer blocked.
2. Receiver accepts without production on-call → critical cutover blocked.
3. Catalog changes owner before provider IAM grants access → state stays `PROVISIONING`/`TESTING`.
4. New team has deploy rights yet cannot read needed secret metadata → acceptance fails or logs blocker.
5. Nested group leaves old team admin post-revocation → transfer stays out of `COMPLETED`.
6. Removing old team from shared group breaks their other services → scope review catches it.
7. Repo owner updates while `CODEOWNERS` still demands old reviewers → flags mismatch.
8. Pager schedule moves while alert routing still points to old team → cutover gate fails.
9. Vendor login disabled while service token stays active → access closure fails.
10. Service account owner changes while workload trust/permissions break → provider verification fails.
11. Database consumer transfer mistaken for data-owner transfer → policy denies.
12. Open incident lacks receiving action owner → transition owner retained.
13. Secret rotated in manager while consumers keep old secret → stays open.
14. Provider API times out during revocation → `REVOCATION_PENDING` and reconciles.
15. Incident hits mid-cutover → incident commander confirms accountable lead.
16. Transfer requests resource not owned by outgoing owner → scope conflict.
17. Two concurrent transfers on one service → serialized or rejected.
18. Owning team deleted before transferring resources → orphan-ownership alert fires.
19. Transfer rolls back after credential rotation → rotates forward rather than restoring old secret.
20. Transfer finishes while dashboards/on-call lack coverage → post-cutover gate fails.

### 16.3. End-to-End Transfer Rehearsal

~~~text
1. Select test service with known owners, resources, and dependencies.
2. Create transfer request with scope and effective date.
3. Resolve catalog/resource/IAM/controller ownership.
4. Assess readiness, open incidents, and data/security boundaries.
5. Receiver accepts transfer package and permission mapping.
6. Provision group/role/pipeline access for new team.
7. Test deploy, rollback, logs, JIT, and revocation.
8. Run shadow and reverse-shadow exercises.
9. Cut over catalog, on-call, alert routing, and accountable owner.
10. Revoke old service-specific grants and nested access.
11. Verify provider state, secrets, CI identities, and pager.
12. Simulate partial failure; run compensation or escalation.
13. Archive evidence, ownership history, and post-transfer review.
~~~

Run rehearsals in sandboxes or authorized pilot services. Never revoke live production access or rotate live secrets just for a drill without continuity plans.

## 17. Measuring Handover Quality

### 17.1. Key KPIs

| Metric | Meaning |
|---|---|
| **Transfer lead time** | Valid request to `COMPLETED` |
| **Acceptance readiness rate** | Transfers accepted once preconditions pass |
| **Access provisioning latency** | Time to grant and verify new permissions |
| **Access revocation lag** | Cutover/revoke request to provider-confirmed removal |
| **Residual old access** | Old permissions still active past deadline |
| **Orphan service count** | Services lacking accountable owner/on-call |
| **Operational handoff coverage** | Share of runbooks, dashboards, alerts, DR confirmed |
| **Post-transfer incident rate** | Post-cutover incidents linked to incomplete handover |
| **Transfer rollback rate** | Share of handoffs reverted/held |
| **Acceptance exercise pass rate** | Share passing deploy/rollback/on-call drills |
| **Dependency ownership completeness** | Share of dependencies with clear owners/escalations |
| **Evidence completeness** | Transfers holding full approvals, grants, revocations, and acceptance |

### 17.2. Denominator Definitions

~~~text
transfer_completion_rate =
  transfers_reaching_completed_state
  / transfers_approved_for_execution

old_access_residual_rate =
  transfers_with_old_service_access_after_deadline
  / transfers_with_old_access_requiring_revocation

handoff_coverage =
  required_operational_items_accepted_with_evidence
  / all_required_operational_items

post_transfer_incident_rate =
  transfers_with_handoff_related_incident_in_observation_window
  / completed_transfers_with_full_observation_window
~~~

Cohort by service criticality, transfer type, provider count, data sensitivity, and dependency complexity. Never hold a simple internal tool and a portfolio with dozens of shared resources to the same SLA.

### 17.3. Hypothetical Scorecard Example

Out of 20 approved transfers:
- 16 `COMPLETED` on schedule.
- 2 `BLOCKED` due to receiving team lacking on-call coverage.
- 1 `REVOCATION_PENDING` due to a nested IAM group.
- 1 rolled back due to unclear database dependency ownership.
- 3 had one or more open post-cutover action items.

Never declare “80% transfer success” without analyzing pending states, observation time, and complexity. A pending revocation is a security risk; a policy-blocked transfer can be a sound protective outcome. Dashboards must separate **completed, blocked, pending revocation, rolled back, and post-cutover issues**.

### 17.4. Measuring Receiving Team Experience

Ask the receiving team:
- Do you know who is accountable and who supports dependencies?
- Can you quickly locate source, pipelines, dashboards, and runbooks?
- Do you hold sufficient permissions for daily duties?
- Do you know how to request production JIT access and handle expiration?
- Do you understand data/security obligations and dependency boundaries?
- Could you handle a simulated incident without asking the old team everything?

Aim to shorten time-to-information and dependence on the outgoing team, not just the time to edit a catalog owner field.

## 18. Anti-Patterns and Design Principles

| Anti-Pattern | Risk | Better Approach |
|---|---|---|
| Changing only catalog owner field | Permissions, paging, pipelines stay with old team | Orchestrate transfers across providers |
| Cloning all old team permissions | Over-privilege | Capability-based permission mapping |
| Revoking old access before testing new | Access gap | Staged grant, verify, cutover, revoke |
| Keeping old access indefinitely “for support” | Residual privilege | Time-boxed overlap with TTL/owner |
| Granting DB superuser because team runs the API | Data exposure | Role/schema-scoped access and data-owner boundary |
| Switching on-call before runbooks are ready | Incident response failure | Shadow/reverse-shadow and readiness gates |
| Moving a service with active incidents unhanded | Incident owner gap | Incident commander confirms lead/timestamp |
| Sharing secrets via chat/wiki | Credential leaks | Secret manager, rotation, and references |
| Transferring workload identity via shared accounts | Lost attribution | Clear principals, provider audits, trust transition |
| Only disabling vendor logins | Tokens/API keys stay live | Inventory and revoke all delegated access |
| Ignoring nested groups | Lingering old rights | Effective access reviews |
| Conflating service owner with data owner | Broken accountability/data governance | Clear role boundaries and approvals |
| Giving shared resources to one team | Other consumers forgotten | Shared ownership/dependency contracts |
| Transfers lacking acceptance evidence | Unprepared receiver | Task-based acceptance tests |
| Two concurrent transfers | Race conditions/partial states | Service-level locking or serialization |
| Closing transfers while revokes pend | Old privileges linger | `REVOCATION_PENDING` with owner |
| Assuming rollback is global Undo | Credentials/data/contracts don't auto-revert | Per-subsystem compensation |
| Not keeping ownership history | Cannot trace past accountability | Effective-dated audit history |
| Measuring only transfer lead time | Incentivizes rushed cutovers | Readiness, residual access, post-transfer metrics |
| No orphan service procedure | Disbanded teams leave unowned services | Governance escalation and interim owners |

Core principle: **transfer accountability alongside operational capability, revoke outgoing access with proof, and preserve historical accountability across every period**.

## 19. Implementation Roadmap in an IDP

### Phase 1 — Standardize Ownership Model

1. Define business, service, technical, operational, data, and platform ownership.
2. Standardize catalog fields, owner groups, contacts, and effective dates.
3. Map resource/dependency scopes per service.
4. Inventory IAM, repos, cloud, clusters, CI/CD, paging, and data systems.
5. Define orphan-ownership escalation and interim owners.
6. Select a pilot service with clean boundaries.

**Output:** published ownership graph and responsibility model.

### Phase 2 — Transfer Packages and Readiness

1. Create golden-path/runtime transfer package checklists.
2. Link runbooks, SLOs, dashboards, alerts, and incident history.
3. Inventory secrets, workload identities, data, and dependencies.
4. Define hard blockers and accepted-risk rules.
5. Design acceptance tests and shadow/reverse-shadow drills.
6. Define effective dates, overlap TTLs, and support boundaries.

**Output:** reviewable transfer packages and evidence-based acceptance.

### Phase 3 — Access Orchestration

1. Map responsibilities to IAM/groups/capabilities.
2. Integrate repos, CI/CD, cloud, Kubernetes, monitoring, and data providers.
3. Provision scoped new access and verify effective permissions.
4. Cut over on-call/alert routing and release approvals.
5. Revoke outgoing access and check nested/inherited memberships.
6. Handle workload identities/secrets per rotation policy.
7. Persist audit events/provider references.

**Output:** verifiable staged grant/cutover/revocation.

### Phase 4 — Workflows and Pilot

1. Build API/state machine with durable persistence.
2. Add conflict detection, idempotency, retry/reconciliation, and compensation.
3. Pilot team transfers, vendor exits, and service splits/merges.
4. Simulate incidents occurring mid-cutover.
5. Test orphan services and provider outages.
6. Measure acceptance, revocation lag, evidence completeness, and post-transfer incidents.

**Output:** owned transfer workflows with runbooks and support matrix.

### Phase 5 — Continuous Operations

1. Audit services lacking owners/on-call or holding excess access.
2. Periodically review group memberships and privileged grants.
3. Monitor overdue transfers, pending revocations, and orphan resources.
4. Keep catalog/dependency graphs updated as services evolve.
5. Learn from post-transfer incidents.
6. Version transfer schemas/APIs and provider adapters.
7. Integrate ownership transfers into onboarding, reorgs, and decommission lifecycles.

**Output:** maintained operational ownership capability, not just catalog metadata.

### 19.1. Roles and Responsibilities

| Role | Responsibility |
|---|---|
| Current owner | Transfer package, risks, knowledge, transition support |
| Receiving owner | Acceptance, capability tests, post-cutover accountability |
| Business owner | Ownership and priority decisions |
| Platform owner | Workflows, catalog, runtime/resource mapping |
| IAM/security | Role mapping, privileged access, revocation, auditing |
| Data owner | Data scope, retention, access, migration approvals |
| Incident commander | Lead designation when incidents overlap cutover |
| Finance/cost owner | Budgets, quotas, cost centers |
| Vendor manager | Contracts, delegated access, offboarding |
| Transfer coordinator | Tracking states, blockers, deadlines, evidence |

## 20. Checklist and Practical Exercises

### 20.1. Pre-Cutover Checklist

**Ownership and Scope**
- [ ] Current owner, receiving owner, and accountable decision maker verified.
- [ ] Service/resource/environment/region/tenant scope resolved.
- [ ] Shared resources and dependency owners clearly recorded.
- [ ] Data owner, security owner, platform boundary, and cost owner identified.
- [ ] Effective date, overlap period, and transition support assigned owners.

**Readiness and Knowledge**
- [ ] Architecture, source, pipeline, runtime, and dependency package complete.
- [ ] SLOs/SLIs, dashboards, alerts, and runbooks reviewed.
- [ ] Open incidents/changes and known risks assigned owners.
- [ ] Backup/restore, DR, secrets/certificates, and data obligations handed over.
- [ ] Receiving team tested deploy, rollback, runtime inspect, and escalation.
- [ ] Shadow/reverse-shadow or acceptance exercise passed.

**Authorization and Cutover**
- [ ] Permissions mapped by capability and least privilege.
- [ ] New groups/roles provisioned and effective access tested.
- [ ] On-call schedules and alert routing switched.
- [ ] Pipeline/repo approvals and workload identities reassigned.
- [ ] Old access overlap carries TTL and justification.
- [ ] Old service-specific grants, nested groups, tokens, and vendor access revoked.
- [ ] Provider-side revocation verified.
- [ ] Transfer stays open while `REVOCATION_PENDING` lacks an owner.

**Evidence and Aftercare**
- [ ] Ownership history carries effective timestamps.
- [ ] Requests, approvals, acceptance, access grants, and provider changes linked.
- [ ] Open actions and residual risks have owners/deadlines.
- [ ] Observation window and post-transfer review scheduled.
- [ ] Zero plaintext secrets or unneeded sensitive data inside packages.
- [ ] Catalog, dependency graph, and contact routing updated.

### 20.2. Exercise A — Team-to-Team Ownership Transfer

`inventory-api` transfers from `team-inventory` to `team-commerce`. The new team has three developers yet lacks an on-call rotation; the old team disbands in two weeks.

Do the following:

1. Identify interim accountable owner and final owner.
2. Build transfer package and resource scope.
3. Choose hard blockers before cutover.
4. Design group/role mappings and overlap.
5. Design acceptance tests for deploy, rollback, JIT, logs, and incidents.
6. Decide when to revoke the outgoing team and handle disbandment.
7. Define closing evidence.

**Passing criteria:** zero on-call or production access gaps; old privileges do not persist indefinitely.

### 20.3. Exercise B — Vendor Offboarding

A vendor holds VPN, repo admin, cloud role, and API tokens to support a service. Their contract ends this weekend while the service must stay online.

Do the following:
- Inventory human and non-human identities.
- Separate vendor permissions from workload identities.
- Design dependency-ordered rotation/revocation.
- Verify zero lingering nested groups, tokens, certificates, or sessions.
- Transfer runbooks/support contracts and service accountability.
- Define how the service stays supported once vendor access revokes.

### 20.4. Exercise C — Incident Mid-Cutover

A P1 incident hits right as alert routing switches from old team to new team. The old team thinks the transfer finished; the new team hasn't received alerts yet.

Do the following:
1. Identify incident commander and accountable lead.
2. Design fallback routing and transition owner.
3. Decide who is authorized for JIT access.
4. Record timeline and effective ownership time.
5. Define conditions to resume transfer post-incident.
6. Test alert routing and escalation before closing.

### 20.5. Exercise D — Shared Database and Data Owner

The new team takes over `inventory-api`, yet its database is shared with reporting and pricing. Data governance remains the data owner.

Do the following:
- Draw the ownership/dependency graph.
- Define application/schema permissions needed by the new team.
- List decisions requiring data owner approval.
- Assign backup/restore and migration accountability.
- Clarify what does not move with service ownership.
- Document support boundaries and escalations.

### 20.6. Exercise E — Scorecard Analysis

Out of 20 approved transfers: 16 completed on plan, 2 blocked for missing on-call, 1 revocation pending due to nested IAM group, 1 rolled back due to unclear database dependencies.

Do the following:
1. Categorize completed, blocked, pending revoke, and rolled back.
2. Explain why 80% shouldn't be cited as a single transfer success rate.
3. Propose two guardrails cutting residual old access.
4. Propose one acceptance test improvement.
5. Select metrics tracking orphan services and post-transfer incidents.

### Self-Check Questions

1. How does ownership differ from authorization?
2. Why does updating the catalog owner fail to transfer IAM rights?
3. Can business owners and operational owners be different?
4. When is a service owner not the data owner?
5. What belongs in a minimum transfer package?
6. Why does acceptance require task-based evidence?
7. Why must new permissions be granted and tested before revoking old ones?
8. How should overlap access be bounded?
9. How can nested groups leave residual access?
10. How do workload identities differ from human identities?
11. When should alert routing and on-call switch over?
12. How should open incidents be handled mid-cutover?
13. Why shouldn't service owners automatically receive DB superuser?
14. Can vendor access linger after disabling user logins?
15. Which transfer steps cannot be simply rolled back?
16. Why do transfer APIs need durable workflows and reconciliation?
17. When should a transfer stay in `REVOCATION_PENDING`?
18. Who acts as interim owner for an orphaned service?
19. Which metric exposes outgoing teams retaining post-cutover access?
20. What must a transfer's Definition of Done prove?

**Completion criteria:** connect **ownership decision → scope/resource resolution → readiness and acceptance → permission mapping → staged access → shadow/reverse-shadow → accountability cutover → old access revocation → provider verification → stabilization and audit**.

## Conclusion

**Transferring service ownership and handing over operational permissions** is a cross-system workflow shifting both accountability and access. The service catalog only reflects metadata; to make transfers effective, the IDP must orchestrate IAM, repositories, CI/CD, runtimes, monitoring, on-call, data, secrets, dependencies, and cost ownership. Receivers must demonstrate operational capability before cutover; outgoing owners can support through a bounded overlap, after which old privileges must be revoked and verified at live providers.

A sound transfer defines clear scopes, owners, evidence-based acceptance, least-privilege permission mappings, handling for open incidents and shared dependencies, and a durable state machine for non-atomic steps. Whenever revocations pend, on-call coverage is missing, or data owners haven't approved, workflows must surface blockers and assign accountable owners. Ownership history must preserve who was accountable at every point in time.

The goal is not editing an owner field quickly—it is ensuring **the receiving team can operate the service safely, the outgoing team sheds unneeded privileges, production users suffer zero accountability gaps, and the entire transition is verifiable**.

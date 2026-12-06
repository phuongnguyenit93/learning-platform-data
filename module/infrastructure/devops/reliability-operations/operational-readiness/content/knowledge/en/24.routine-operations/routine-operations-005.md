# Preparing Access Grant, Modification, and Revocation Procedures

Access permissions change continuously throughout the lifecycle of a service and the people operating it. New employees need role-appropriate access; an engineer changing teams needs old access removed and new access granted; departing staff, ending vendor contracts, or decommissioned workloads need timely access revocation. When processes focus only on granting access while neglecting modification and revocation, permissions accumulate over time, stale accounts stay active, and users retain production access beyond their need.

**Preparing access grant, modification, and revocation procedures** means defining how permissions to systems, data, and resources are requested, verified, approved, provisioned, adjusted, reviewed, and revoked. Procedures must tie identities to roles and business purposes, bound permissions by scope and duration, record decision-makers and executors, and verify outcomes across related systems.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, access management is part of routine operations and sustaining production services. The module focuses on ownership, SLI/SLO, system capacity, alerting, runbooks, and incident response; therefore, access must empower the right people to act when needed while protecting data, production, and response tooling. The Operational Readiness Review (ORR) must confirm that joiner-mover-leaver workflows, privileged access, machine accounts, emergency access, and audit evidence are prepared and tested.

## 1. Access Lifecycle: Joiner, Mover, Leaver

Access must be managed around lifecycle events rather than ad hoc requests alone.

| Event | Meaning | Primary actions |
|---|---|---|
| Joiner | User or partner starts working | Verify identity, assign role, grant least privilege needed |
| Mover | User changes team, function, project, or duties | Re-evaluate old access, revoke unneeded access, grant new access |
| Leaver | User or partner ends working relationship | Disable identity, revoke sessions/tokens/credentials, transfer resource ownership |
| Temporary access | Access needed for a set time or task | Grant with expiration, auto-expire, record purpose |
| Emergency access | Special access for incident response | Use controlled break-glass, audit, and post-use review |
| Workload lifecycle | Service account, bot, pipeline, or workload created/changed/deleted | Assign owner, scope, credential lifecycle, revoke on decommission |

### 1.1. Joiner: granting access at onboarding

The joiner workflow should start from a trusted event source such as an HR system, partner contract, or approved onboarding workflow. Never create production permissions based solely on unverified chat messages.

Typical steps:

1. Verify the user, organizational unit, employment status, and start date.
2. Identify role/job function, service/team, and required environments.
3. Map the role to predefined groups/permissions.
4. Require system/data owner approval for sensitive permissions.
5. Create or link a unique individual identity.
6. Provision access via identity provider/IAM per policy.
7. Require MFA or appropriate authentication strength.
8. Verify the user has the right permissions and nothing out of scope.
9. Communicate secure access methods and how to request additional access.
10. Store request, approval, provisioning result, and completion timestamp.

Do not directly assign a broad group like `production-admin` just because a new hire joins the platform team. Use job roles and specific duties to select permissions.

### 1.2. Mover: modifying access when roles change

Changing teams or duties can render old permissions inappropriate. The mover workflow must evaluate access in both directions:

- Which permissions must be added for the new role?
- Which permissions must be removed because old duties ended?

Never just add new groups while keeping all old groups. That creates privilege accumulation. For sensitive access, old permissions may need revocation before or concurrently with granting new ones, depending on handover and continuity needs.

For example, an engineer moving from analytics to the payment platform team may need read access to payment dashboards and new repositories. They do not automatically need to keep read access to sensitive analytics datasets or admin access to old pipelines.

### 1.3. Leaver: revoking access upon departure

The leaver workflow must have clear triggers and effective timestamps. Depending on departure/partner type, lock timing may require coordination with HR, legal, security, and service owners. For urgent cases or suspected compromise, the security incident process may mandate immediate revocation under proper authority.

Typical steps:

1. Confirm identity, effective date/time, and system scope.
2. Disable or suspend the account per policy.
3. Revoke sessions, refresh tokens, API tokens, SSH keys, certificates, and associated credentials.
4. Remove memberships from groups, roles, cloud accounts, SaaS, and production tooling.
5. Revoke physical or device access if in scope.
6. Transfer ownership of repositories, dashboards, jobs, alerts, secrets, and retained resources.
7. Verify downstream applications received the deprovision command.
8. Check audit logs and credentials not directly bound to the primary identity.
9. Record exceptions or remaining access with an owner and deadline.

Disabling an account in the identity provider does not guarantee revocation of every downstream token or local account. A coverage verification step and sync error handling are required.

## 2. Authentication, Authorization, and Access Scope

Access procedures must distinguish verifying identity from deciding what actions are permitted.

- **Authentication (AuthN):** verifying who the principal or calling workload is.
- **Authorization (AuthZ):** deciding which actions a principal may perform on which resources in which context.
- **Access scope:** restricting permissions by environment, resource, tenant, operation, data class, or time.
- **Entitlement:** the set of permissions granted to an identity/role.
- **Session/token:** temporary authentication data representing an active session or granted permissions.

Successful login does not mean every API is allowed. Conversely, removing group membership does not necessarily invalidate already-issued tokens immediately if the system lacks revocation or session invalidation.

### 2.1. Human and workload identities

| Principal | Examples | Required controls |
|---|---|---|
| Human identity | Employee, on-call, contractor | Unique individual identity, MFA, lifecycle, and access review |
| Service/workload identity | Service account, managed identity, workload identity | Owner, audience/scope, credential rotation, and least privilege |
| Automation identity | CI/CD pipeline, bot, remediation worker | Permissions scoped by operation, environment, and workflow version |
| Vendor identity | Support or integration partner account | Internal sponsor, expiration, scope, and audit |
| Emergency identity | Break-glass account/role | Special protection, justified activation, monitoring, and review |

Never use shared accounts for multiple people when actor attribution is needed. For technical accounts, know which workload uses them and which team is accountable.

### 2.2. RBAC and ABAC

**Role-Based Access Control (RBAC)** assigns permissions via roles such as `service-observer`, `deployment-operator`, or `database-reader`. RBAC is straightforward to manage when functions are stable and roles are well-defined.

**Attribute-Based Access Control (ABAC)** evaluates attributes of subject, resource, action, and context, such as team, environment, tenant, data classification, location, or change window.

Both models can be combined. Roles define baseline permission sets; ABAC policies further constrain resources, tenants, timing, or conditions. Avoid creating too many nearly identical roles or relying on attributes not updated from a trusted source.

### 2.3. Permissions by environment and data class

Clearly separate:

- Development/test/staging/production.
- Read-only/read-write/admin.
- Public/internal/confidential/restricted data.
- Single tenant/multiple tenant/shared platform.
- Routine operation/high-impact operation.

Staging permissions do not automatically include production. Log read access can also be sensitive if logs contain tokens, personal data, or business payloads. Assign permissions by resource and data classification, not merely by system name.

## 3. Access Design Principles

### 3.1. Least privilege

Principals receive only the permissions needed to perform defined duties. Apply this to actions, resources, and duration—not just role names.

Examples:

- On-call staff have read access to dashboards/logs and permission to restart stateless workloads per runbook, without automatically having permission to edit database ledgers.
- Developers can deploy to staging; production deployment requires separate workflows and approvals.
- Data analysts access only approved datasets, without permission to export the entire production database.
- Vendor support receives access only to relevant tenants/resources during the support window.

### 3.2. Need-to-know and need-to-use

Read access to sensitive data requires a clear purpose. Someone who operates a service does not necessarily need to view all user payloads. Use metadata, aggregates, or masked views when sufficient for the task.

### 3.3. Separation of duties

Separate conflicting duties, especially when an action can alter permissions, data, or audits. Examples:

- A requester of production access does not self-approve their request if policy requires independence.
- Someone creating a credential does not self-approve granting broad permissions to that credential.
- Someone deploying privileged permission changes cannot simultaneously delete audit evidence.
- Someone executing break-glass access requires a post-use review by an independent role.

Separation of duties should fit team size and risk level; avoid multi-tier approval workflows for low-risk read-only access.

### 3.4. Default deny and fail closed

If no explicit policy allows access, deny it. If identity, resource, approval, or duration cannot be verified, do not execute side effects. Never use wildcards or broad default permissions to work around policy errors.

### 3.5. Time-bound access

Temporary access must have a mandatory expiry, owner, and reason. Systems must auto-revoke or alert/escalate if timely revocation fails. Never let temporary access become standing access because a cleanup workflow failed to run.

## 4. Access Request Procedure

A good access request provides enough context for the owner to evaluate need and risk.

### 4.1. Request contract

Requests should include:

| Field | Contents |
|---|---|
| Request ID | Unique identifier |
| Requester | Person/system submitting the request |
| Beneficiary | Identity or workload receiving access |
| Business justification | Task to perform and reason |
| Target system/resource | Service, project, cluster, dataset, tenant, or API |
| Requested action | Read, write, deploy, approve, administer… |
| Environment | Dev, staging, production, or other scope |
| Data classification | Data sensitivity level |
| Role/scope | Role or policy to grant |
| Duration | Start and end timestamps |
| Change/incident reference | Related ticket or incident if any |
| Approvers | Owner/data owner/security approver per policy |
| Risk/impact | Impact if access is abused or misgranted |

Reject vague reasons like “need access to do work.” Requesters must state specific operations and resources, while avoiding putting secrets or sensitive data into descriptions.

### 4.2. Pre-approval verification

Approvers check:

- Does the beneficiary have a valid employment/contractual relationship?
- Is the requester authorized to request on the beneficiary’s behalf?
- Who is the resource and data owner?
- Does the role match the task?
- Do existing permissions already cover the need?
- Does the access conflict with other responsibilities?
- Is MFA, a privileged access workflow, or dual approval required?
- Are the duration and expiry reasonable?

### 4.3. Risk-based approvals

| Access type | Reference approval |
|---|---|
| Standard internal read-only | Manager/team owner per policy |
| Sensitive data read-only | Data owner and system owner |
| Production operator | Service owner/platform owner and change policy if needed |
| Production admin/root | Privileged access approver, dual control, or security review per policy |
| Vendor access | Internal sponsor, system owner, and security/data owner per scope |
| Break-glass | Emergency authority per policy, followed by post-use review |

Do not treat manager approval as a substitute for the data owner or system owner. Approvers must hold authority over the relevant resource type and risk.

### 4.4. Provisioning and verification

After approval:

1. Verify the request has not expired or been cancelled.
2. Confirm approval maps to the right beneficiary, scope, and role.
3. Provision access via an audited IAM/identity workflow.
4. Check group/role mappings in the target system.
5. Verify actual effective permissions via policy evaluation or appropriate access tests.
6. Verify MFA/session requirements if applicable.
7. Notify the result and expiry date.
8. Close the request with evidence and actor.

Provisioning should be idempotent so retries do not create duplicate memberships or entitlements. If downstream provisioning times out, check state before resending commands.

## 5. Access Modification Procedure

Access changes must be managed as scoped modifications, not ad hoc role additions.

### 5.1. Common scenarios

- User changes teams or projects.
- Responsibilities/on-call rotations change.
- Tenant/region scope expands or shrinks.
- Elevating from read-only to write or operator.
- Vendor rotates support personnel.
- Service account changes owners or function.
- Resource changes environment or classification.

### 5.2. Reconciling old and new permissions

Before applying changes, produce a diff:

- Current entitlements.
- Entitlements to retain.
- Entitlements to add.
- Entitlements to revoke.
- Entitlements lacking an owner or no longer used.
- Policy conflicts and transition period.

The diff must be reviewed based on risk. For movers, do not only add new roles; handle old permissions and active tokens/sessions representing old permissions.

### 5.3. Non-disruptive transitions

Some changes need coordination to avoid disrupting an on-call shift or pipeline. Old permissions may be retained for a brief handover window if approved by the owner, subject to:

- Specific justification.
- Restricted scope.
- Defined revocation time.
- Accountable person.
- Alerting if access persists past deadline.

Never let “handover” become an indefinite exception.

## 6. Access Revocation Procedure

Revocation must cover all access paths, not just removing one group membership.

### 6.1. Layers to check

- Identity provider and directory accounts.
- SSO sessions, refresh tokens, and active sessions.
- Cloud IAM roles, access keys, and temporary credentials.
- Local accounts on hosts, databases, appliances, and SaaS.
- SSH keys, certificates, VPN profiles, and device access.
- API keys, OAuth grants, PATs, and webhook credentials owned by the person.
- Repository, CI/CD, artifact registry, and deployment permissions.
- Database roles, data warehouses, and analytics tools.
- Incident, monitoring, ticketing, and vendor support portals.
- Shared resource ownership, scheduled jobs, and automation.

### 6.2. Revocation sequence

Exact order depends on policy and incident context, but must coordinate blocking access while preserving critical operations. Example:

1. Receive verified leaver/mover event and determine effective time.
2. Disable identity or block authentication per policy.
3. Revoke sessions/refresh tokens and credentials that could remain active.
4. Remove group memberships, roles, and local/downstream access.
5. Rotate shared secrets/keys if the person knew or could access them.
6. Transfer ownership of retained resources.
7. Verify all downstream systems applied the change.
8. Record exceptions, sync failures, and accountable owners.

For suspected compromise, the security incident process may require locking/revoking immediately before completing ownership transfers. Service continuity is handled in parallel by another owner.

### 6.3. Tokens and sessions that may remain valid

Removing directory permissions does not always invalidate issued tokens immediately. Check:

- Token TTL and refresh behavior.
- Session revocation/introspection support.
- Group/role membership caching in applications.
- API keys or personal access tokens independent of SSO.
- Local accounts or credentials copied outside management systems.

If immediate revocation is impossible, apply mitigations such as disabling the principal, rotating credentials, blocking network paths, or waiting out token expiry within policy limits while documenting risk and deadlines.

### 6.4. Do not delete an identity before handling ownership

Before permanently deleting an account, transfer ownership of repositories, dashboards, alerts, service accounts, jobs, documents, and retained resources. Retain audits per retention policy. You may disable first and delete after data/ownership retention steps are complete.

## 7. Privileged Access and Just-in-Time Access

Admin, root, database owner, or cloud administrator privileges carry high impact. Limit their duration and control activation.

### 7.1. Privileged Access Management (PAM)

PAM can provide:

- Vaults or brokers for privileged credentials.
- Session recording/command auditing per policy.
- Approval and checkout workflows.
- Post-use credential rotation.
- Access policies by target, time, and reason.
- Revoking sessions and access upon completion.

PAM does not replace least privilege. If a role is overly broad, granting it via PAM still creates significant risk.

### 7.2. Just-in-Time (JIT) access

JIT grants access right before executing a task and automatically expires after an approved duration.

A JIT workflow needs:

1. Requester selects resource, action, reason, and duration.
2. Policy determines approver and requires MFA/step-up authentication.
3. System grants temporary, properly scoped permissions.
4. Sessions/commands/audits are recorded per policy.
5. Auto-revokes upon expiration or task completion.
6. Verifies entitlement removal and invalidation of tokens/sessions.

JIT reduces standing privileges, but requires checking clocks, expiry processing, and downstream propagation. If the cleanup job fails, alerting and manual revocation procedures must exist.

### 7.3. Break-glass access

Break-glass is used when normal access paths are down or an incident requires emergency privileges. This account/role must:

- Be defined and protected prior to incidents.
- Be used solely for emergency purposes and scope.
- Have strong authentication and secure credential storage.
- Have authorized activators/roles.
- Record actor, reason, time, and actions.
- Send alerts upon activation.
- Undergo independent post-use review.
- Revoke/rotate credentials and close sessions upon completion.

Never use break-glass as an everyday administrative account. Never store passwords or recovery codes in general runbooks.

## 8. Service Accounts, Bots, and Workload Identities

Machine accounts typically outlive human users and are easily forgotten as services evolve.

### 8.1. Mandatory metadata

Every non-human identity needs:

- Identity ID and workload type.
- Business/technical purpose.
- Primary owner and backup team.
- Using service/repository/pipeline.
- Resource, action, and environment scope.
- Credential source and rotation method.
- Token/key/certificate expiry or rotation policy.
- Last-used/last-verified.
- Decommission trigger and cleanup procedure.

### 8.2. Prefer workload identities

Where supported by the platform, use managed identities, federation, or short-lived tokens instead of long-lived static keys. Restrict audience, subject, repository, branch, environment, or workload attributes so tokens are issued only to the intended workload.

### 8.3. Rotation and revocation

When a workload changes owners or is decommissioned:

1. Identify all consumers of the identity.
2. Migrate to a new identity if continuity is required.
3. Update secrets/configs and verify consumers.
4. Revoke old credentials.
5. Verify zero remaining usage.
6. Remove unneeded policies, role bindings, and automation triggers.
7. Update inventory and audit logs.

Do not revoke a service identity merely because an individual owner left if the workload must keep running. Transfer ownership to the team and rotate credentials per policy.

## 9. Vendor and Contractor Access

Third-party access requires an internal sponsor and must be bounded by contract/assignment.

Controls should include:

- Verifying the identity and organization of the user.
- Internal sponsor/business owner and system owner.
- Scope by tenant, resource, environment, and operation.
- Duration tied to the support window/contract.
- Appropriate MFA and device/session policies.
- No shared accounts where attribution is required.
- Session/audit logging and monitoring per policy.
- Renewal or revocation process when the vendor rotates staff or ends the contract.
- Handling credentials that the vendor previously accessed.

When granting support access to a vendor, specify what data they can view, whether they can download data, which changes they can make, and who monitors them. Never grant broad production access just so a vendor can “investigate on their own.”

## 10. Access Reviews and Recertification

Permissions accurate when granted may become inaccurate months later. Access reviews enable owners to confirm access is still needed.

### 10.1. Review scope

- Production permissions and privileged roles.
- Read access to restricted/confidential data.
- Vendor/contractor accounts.
- Service accounts and workload identities.
- Break-glass accounts.
- Local accounts and permissions outside central SSO/IAM.
- Groups with inherited privileges or nested memberships.
- Inactive accounts still holding entitlements.

### 10.2. Questions reviewers must answer

- Does the identity still exist and remain valid?
- Does the owner confirm the person/workload still needs access?
- Are role/action/scope still accurate for the duties?
- Are there unused or duplicate permissions?
- Should the access have a shorter duration?
- Are there separation of duties conflicts?
- Are credentials/tokens still active and managed?
- Are downstream systems synchronized with the IAM source?

### 10.3. Review outcomes

Each entitlement needs an explicit outcome:

- `RETAIN`: keep with reason and owner.
- `REDUCE`: narrow role/scope.
- `REVOKE`: remove access.
- `REPLACE`: move to another role/identity.
- `INVESTIGATE`: missing data or owner did not confirm.

Never treat sending a review email as completion. Track responses, execute changes, and verify actual permissions were updated.

### 10.4. Risk-based frequency

Privileged access, production admin, vendor access, and restricted data require more frequent reviews than low-risk read-only access. Frequency must follow organizational policy and legal/contractual requirements; no single cadence fits all access types.

## 11. Audit Trails and Evidence

Access procedures must answer who requested, who approved, who executed, which permissions changed, and when.

### 11.1. Audit events

An event should contain:

- Request/approval ID.
- Subject/requester/beneficiary identity.
- Actor executing provisioning/deprovisioning.
- Resource, role, action, and scope.
- Previous state and new state.
- Reason/business justification.
- Approver and authority reference.
- Effective time, expiry, and completion time.
- Result/error and updated downstream systems.
- Correlation ID linking across systems.

Never record passwords, tokens, private keys, or secrets in audits. Store metadata and secure references.

### 11.2. Integrity and retention

Audit logs must be protected against unauthorized modification/deletion and kept per retention policy. Systems need sufficient time synchronization to correlate events across platforms. Read access to audits must also be restricted and logged.

### 11.3. Completion evidence

A request should close only with corresponding evidence:

- Provisioning: entitlement appears accurately on the target system.
- Modification: old permissions removed, new permissions match scope.
- Revocation: sessions/credentials/groups/downstream access disabled, or exception has owner/deadline.
- JIT: access auto-expired and revocation verified.
- Access review: decisions executed, not merely logged.

## 12. Automating Access Workflows

Workflows reduce latency and errors while preserving policy gates.

### 12.1. General flow

```mermaid
flowchart TD
    A[HR, contract or access request event] --> B[Verify requester and beneficiary]
    B --> C[Resolve role, resource and scope]
    C --> D[Evaluate policy and conflicts]
    D --> E{Approval required?}
    E -->|Yes| F[Collect owner/security/data approval]
    E -->|No| G[Provision or change entitlement]
    F --> H{Approved and still valid?}
    H -->|No| X[Reject or request clarification]
    H -->|Yes| G
    G --> I[Verify target system and effective permissions]
    I --> J[Record audit and notify owner]
    K[Leaver, expiry or revoke request] --> L[Disable/revoke identity and sessions]
    L --> M[Remove downstream roles and credentials]
    M --> N[Verify revocation and transfer ownership]
    N --> O[Record evidence and close]
```

### 12.2. Idempotency and retries

Each request needs a stable ID. Retrying provisioning must not create duplicate entitlements; retrying revocation must continue checking downstream systems. If an API times out after committing a change, read current state before resending commands.

### 12.3. Downstream propagation

A person may hold permissions across a directory, cloud IAM, databases, SaaS, and local accounts. Workflows must track each connector/system:

- `PENDING`: not yet sent or waiting.
- `APPLIED`: confirmed by target system.
- `FAILED_RETRYABLE`: transient error, retry per policy.
- `FAILED_FINAL`: requires manual intervention.
- `UNKNOWN`: unclear whether the operation committed.
- `EXCEPTION`: approved reason to retain access temporarily.

Never mark an entire leaver request complete while a critical system remains `UNKNOWN` without an owner and escalation.

### 12.4. Fail closed on untrusted event sources

If an HR event, contract end date, or requester identity cannot be verified, do not auto-provision access. If a leaver event has low confidence yet shows security risk signals, escalate rapidly to security/HR per policy to verify rather than ignoring or guessing data.

## 13. Metrics and Alerts for the Access Lifecycle

Monitor both processing speed and control quality.

| Group | Metric/indicator | Question |
|---|---|---|
| Request | Request count, approval wait, completion time | Are requests handled on time? |
| Provisioning | Success/failure, downstream propagation lag | Did permissions appear accurately in target systems? |
| Revocation | Time-to-disable, token/session revocation lag | Is access revoked promptly? |
| Orphan access | Entitlements lacking valid owner or beneficiary | Are there orphaned permissions? |
| Privilege | Admin count, standing privileges, JIT usage | Are privileged permissions sprawling? |
| Temporary access | Expired-but-active entitlements | Is temporary access held past expiration? |
| Review | Review completion, overdue decisions, revoke backlog | Have owners verified access? |
| Service identity | Owner coverage, last-used, credential age | Are machine accounts managed? |
| Vendor access | Active external identities, expiry and sponsor coverage | Is vendor access still valid? |
| Audit | Missing events, ingestion delay, retention status | Are permission changes traceable? |

Alerts should route to the identity/IAM owner, service owner, or security depending on fault type. Examples: leaver provisioning incomplete within SLA; privileged role lacking approval; JIT entitlement still active past expiry; audit pipeline stopped ingesting; or vendor account past end date.

Never rely on a single “account count” number to assess posture. Segment by identity type, privilege, owner, and criticality.

## 14. Runbooks for Access Scenarios

### 14.1. User cannot access after provisioning

1. Verify identity and request ID.
2. Check approval, role, scope, and effective time.
3. Check group membership/entitlement in the identity provider.
4. Check downstream sync, token claims, and application policy caches.
5. Determine whether the error is AuthN or AuthZ.
6. Never grant broad admin as a temporary workaround.
7. Fix mapping/scope per owner approval and retest.
8. Record evidence and close request.

### 14.2. Mover still retains old permissions

1. Confirm role-change event and effective date.
2. Export current entitlements and compare against new role.
3. Identify unneeded old permissions and conflicting permissions.
4. Obtain owner approval if a handover exception exists.
5. Revoke old permissions and related tokens/sessions.
6. Check downstream systems/local accounts.
7. Record remaining permissions, owner, and expiry if an exception is approved.

### 14.3. Leaver still has active downstream accounts

1. Confirm leaver event and effective time.
2. Assess risk/urgency with HR/security per policy.
3. Disable primary identity and revoke appropriate sessions/tokens.
4. Identify downstream systems that did not receive deprovisioning.
5. Revoke active local accounts, API keys, SSH keys, or roles.
6. Rotate shared secrets if the user knew or had read access to them.
7. Transfer ownership of retained resources.
8. Verify access is denied and audit is recorded.
9. Record exceptions and escalate if systems remain unresolved.

### 14.4. Break-glass was used

1. Verify incident and actor per policy.
2. Record activation time, reason, scope, and authority.
3. Monitor session/commands as required.
4. Upon completion, disable/revoke temporary sessions and credentials.
5. Inspect executed changes and impact.
6. Rotate credentials if policy requires.
7. Conduct post-use review and action items.

## 15. Example: Granting Production Operator Access for On-Call

An engineer is added to the `order-platform` on-call schedule. They need to view SLIs, inspect logs, and run limited recovery actions.

The workflow may:

1. Receive the on-call assignment event from the managed schedule.
2. Verify the user is a valid team member.
3. Assign `order-service-observer` for reading dashboards/masked logs.
4. Grant `order-service-operator` via JIT when specific actions are required.
5. Require MFA/step-up and approval if actions fall in the high-impact tier.
6. Restrict targets by service/region and shift or task duration.
7. Record session/audit and notify the owner.
8. When the rotation ends, revoke JIT/temporary entitlements and verify no excess permissions remain.

The engineer does not automatically receive database admin or user data export permissions merely for being on-call.

## 16. Example: Revoking Contractor Access

A contractor reaches their contract end date at a specified time. They previously accessed repositories, staging, the production support portal, and a vendor collaboration workspace.

The workflow must:

1. Receive the end date from a verified contract/HR source.
2. Identify the sponsor and all systems in the access inventory.
3. Disable identity at the effective timestamp per policy.
4. Revoke SSO sessions, tokens, SSH keys, and personal access tokens.
5. Remove memberships across repositories, cloud, staging, support portal, and workspace.
6. Check local accounts and credentials the contractor could have accessed.
7. Transfer ownership of retained issues, dashboards, or artifacts.
8. Verify downstream systems applied the changes.
9. Record an exception if vendor support must retain access for another person in the same organization.

Do not revoke the entire vendor organization account if only one contractor leaves the project; identify the exact beneficiary and scope.

## 17. Sample Access Request

```yaml
access_request:
  request_id: "AR-[identifier]"
  requester: "[verified identity]"
  beneficiary: "[person or workload identity]"
  beneficiary_type: human
  business_justification: "[specific task and purpose]"
  target:
    system: order-platform
    resource: production-observability
    environment: production
    tenant_scope: "[approved scope]"
  requested_entitlement:
    role: order-service-observer
    actions: [read_dashboard, read_masked_logs]
    data_classification: internal
  validity:
    starts_at: "[UTC timestamp]"
    expires_at: "[UTC timestamp]"
  references:
    team_assignment: "[HR/on-call reference]"
    change_or_incident: "[optional reference]"
  approvals:
    - role: service-owner
      status: approved
      actor: "[approver identity]"
      at: "[UTC timestamp]"
  execution:
    status: pending
    executor: "[IAM workflow identity]"
    target_systems: ["[identity provider]", "[observability platform]"]
```

This is an illustrative template. Never put tokens, passwords, or sensitive data in the request. Actual approvals must be verified against the authoritative approval system, not simply trusted from text fields.

## 18. Sample Access Change/Revocation Record

```yaml
access_change:
  change_id: "AC-[identifier]"
  subject: "[identity reference]"
  event_type: mover  # joiner | mover | leaver | expiry | emergency
  effective_at: "[UTC timestamp]"
  previous_entitlements:
    - "[old role/resource]"
  desired_entitlements:
    - "[role/resource to retain or add]"
  revoke_entitlements:
    - "[role/resource to remove]"
  approvals:
    required: true
    references: ["[approval IDs]"]
  downstream_results:
    - system: "[target system]"
      status: applied  # pending | applied | failed | unknown | exception
      verified_at: "[UTC timestamp]"
  sessions_and_credentials:
    sessions_revoked: true
    tokens_revoked: "[verified/not-supported/unknown]"
    keys_rotated: "[not-required/completed/pending]"
  ownership_transfer:
    completed: true
    reference: "[handoff reference]"
  outcome: completed
  evidence_reference: "[restricted audit reference]"
```

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Adding permissions without removing old ones | Privilege accumulation | Mover workflow must include entitlement diff and revoke step |
| Granting access by generic team name | Users get broader scope than tasks need | Role by function/resource and data class |
| Manager self-approves all access | Bypasses system/data owner and separation of duties | Approve by resource type and risk |
| Using shared accounts | Actor attribution is impossible | Individual/workload-specific identities |
| Removing group without revoking tokens | Old sessions/tokens remain active | Check tokens/sessions/local credentials |
| Disabling IdP while missing local accounts | Non-SSO access paths stay open | Downstream inventory and verification |
| Temporary access lacks auto-expiry | Temporary privilege becomes standing privilege | Expiry enforcement and overdue alerts |
| Frequent break-glass usage | Bypasses normal controls | Monitor, review, and rotate post-use |
| Deleting accounts before transferring ownership | Loss of admin over resources/jobs/alerts | Ownership transfer and staged deprovisioning |
| Never reviewing service accounts | Orphaned credentials persist long-term | Owner, last-used, and decommission lifecycle |
| Closing request on API success | Downstream may not have applied access | Verify effective permissions on target system |
| Access review only sends emails | Permissions are never actually changed | Track decisions, execution, and evidence |

## 20. ORR Checklist for Access Grant, Modification, and Revocation Procedures

Reviewers should verify:

1. Joiner-mover-leaver workflows exist with clear triggers, owners, and effective times.
2. Human, workload, vendor, and emergency identities are distinguished.
3. Authentication and authorization are controlled separately.
4. RBAC/ABAC roles, resource scopes, environments, and data classifications are defined.
5. Access requests include beneficiary, purpose, target, action, duration, and appropriate approval.
6. Least privilege, need-to-know, and separation of duties apply by risk tier.
7. Provisioning/modification/revocation includes verification across all downstream systems.
8. Mover workflow revokes old permissions and handles associated tokens/sessions.
9. Leaver workflow revokes identity, sessions, credentials, local accounts, and vendor access per policy.
10. Resource ownership is transferred before deleting identities when needed.
11. Privileged access has PAM/JIT or equivalent controls, expiry, and audits.
12. Break-glass has authority, alerts, scope, credential protection, and post-use reviews.
13. Service accounts have owners, scopes, credential lifecycles, and decommission paths.
14. Vendor/contractor access has sponsors, expiry, MFA, and audits.
15. Access reviews have reviewers, decisions, remediation, and evidence.
16. Audit trails record actor, approver, scope, previous/new states, and outcomes without storing secrets.
17. Alerts exist for leaver failures, orphan privileges, expired temporary access, and audit pipeline gaps.
18. Runbooks for access failures, movers, leavers, and break-glass have been tested.

Release-blocking gaps may include: no revocation workflow upon departure; production access lacking owner/approval; inability to revoke tokens or local accounts; standing privileged access without controls; unowned service accounts; or no evidence verifying downstream access revocation. Exceptions require an authorized risk acceptor, compensating controls, and an expiry date.

## 21. Completion Criteria

Access management processes are production-ready when the team can answer and prove:

- Which events trigger access grant, modification, or revocation requests?
- From which source are identities and beneficiaries verified?
- Who owns resources/data and who holds approval authority?
- Which roles, actions, scopes, environments, and durations are granted?
- Which old permissions must be removed when a user changes roles?
- When a leaver occurs, how are sessions, tokens, keys, local accounts, and downstream access revoked?
- Who is accountable for service accounts and vendor identities?
- How is privileged access granted via JIT or break-glass?
- How do access reviews detect and remediate unneeded permissions?
- What evidence proves permissions were actually added, modified, or revoked?
- If a downstream system fails to respond, who gets alerted and how is it resolved?

Solid access grant, modification, and revocation procedures enable operations teams to maintain necessary access without letting permissions outlive their assignment. When identities, owners, approvals, scopes, expiries, downstream verification, and audits are managed throughout the lifecycle, the ORR can confirm production operations are executed by the right principals and access can be revoked reliably when no longer needed.

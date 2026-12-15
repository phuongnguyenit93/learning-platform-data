# Permission owner: The person accountable for access permissions

## Learning objectives

After this lesson, learners will be able to:

1. Explain who a **permission owner** is, their responsibilities, and why "owning a permission" does not mean "having permission to use the resource."
2. Distinguish a permission owner from a **resource/data owner**, role owner, policy owner, tenant administrator, approver, and IAM operations team.
3. Build a permission catalog with clear owners, scopes across **subject, action, resource, context**, risk levels, and lifecycles.
4. Design processes to request, grant, modify, revoke, and review permissions with **separation of duties**, privilege controls, and audit trails.
5. Enforce permissions on the server using RBAC, ABAC, ACL, and tenant scope without confusing administrative approval with runtime authorization decisions.
6. Define owner handoffs, handling of ownerless permissions, emergency scenarios, and governance testing.

## 1. What is a permission owner?

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, authentication verifies **who the subject is**; authorization checks which actions (`action`) a subject (`subject`) can perform on which resources (`resource`) in which context (`context`). For example, an authenticated user is still forbidden from reading invoices of another tenant if appropriate grants, ACLs, or ABAC conditions are missing.

A **permission owner** is **the individual or role accountable for the business meaning, sensitivity level, grant scope, and lifecycle of a permission** in an access governance model. The owner must ensure the permission has a clear definition, is granted to the right principals through proper processes, is reviewed, is revoked when no longer needed, and does not silently expand.

Example:

- Permission: `invoice.export` — allows exporting invoice data within a tenant under defined conditions.
- Permission owner: Billing business lead who understands who needs to export invoices and which data is sensitive.
- Technical owner: Team building the Billing API and enforcing PEP/PDP.
- Data/resource owner: Person accountable for the invoice dataset or specific resource.
- IAM/platform: Team operating grant/revocation mechanics, maintaining catalog integrity, and auditing.

**A permission owner does not automatically get `invoice.export`**, does not automatically get to view all invoices, and cannot bypass tenant/resource checks. Governance accountability **differs from runtime access rights**.

### Why is an accountable owner needed?

When an organization has hundreds of roles, thousands of permissions, and multiple tenants, "ownerless" permissions can lead to:

- No one deciding whether a new permission is actually needed.
- Roles inheriting overly broad permissions with no one reviewing them.
- Temporary grants never being revoked because no one tracks expiration.
- IAM operators granting permissions based on "I need admin" requests without anyone verifying business need.
- A policy change opening data export across another tenant without business-meaning review.
- No one taking responsibility for fixing errors or recertifying permissions after the permission's creator leaves the team.

Permission ownership places accountability in the right hands, but **does not replace policies, enforcement, or auditing**. An owner signing off on a request does not make all subsequent requests automatically valid: the PEP must still check subject, action, resource, and context against active entitlements.

## 2. Distinguishing types of owners and approvers

The word "owner" carries multiple meanings that are easily confused. In governance, each role must be defined precisely:

| Role | Primary responsibility | Must not be inferred |
|---|---|---|
| **Permission owner** | Define meaning, purpose, scope, risk, and lifecycle of a permission | Holds permission to execute that action |
| **Role owner** | Manage the permission bundle in a role and who should receive it | Full authority to alter any permission inside the role |
| **Policy owner** | Accountable for policy rules/versions and change impact | Right to deploy without approval or bypass guardrails |
| **Resource owner** | Accountable for a specific object/resource and delegated sharing rights | Permitted to grant arbitrary tenant-level roles |
| **Data owner** | Accountable for classification, usage, and protection of a dataset | Inherently allowed to read all sensitive data |
| **Tenant administrator** | Manage permissions within a tenant under assigned scope | Permitted to affect other tenants or alter global policies |
| **Grant approver** | Review specific grant requests under delegated criteria | Permitted to self-grant when policy prohibits |
| **IAM operator** | Execute technical grant/revocation and maintain grant data and audit | Authority to unilaterally decide business needs |
| **Security reviewer** | Assess risk, privilege controls, and separation of duties | Replaces the owner's business accountability |
| **Application/technical owner** | Ensure APIs, PDP/PEP, caches, and policies enforce accurately | Unilaterally expand permissions without business review |

One person may hold multiple roles in a small organization **if policy permits**, though sensitive operations may require independent approval. More important than job titles is **which decision authority was delegated, in what scope, and where authorization evidence resides**.

### Two concepts to keep separate

**Permission ownership (governance):** "Who is accountable for defining the conditions and approval workflow for granting `invoice.export`?"

**Resource ownership (authorization attribute):** "Who owns invoice `invoice-42`, and does ownership grant `invoice.read` under current policy?"

In ABAC, `resource.owner_id == subject.id` may be an ALLOW condition. This does **not** mean `subject.id` is the **permission owner** of `invoice.read`. Within the same system, the permission owner may sit on the Billing team while individual invoice owners are different users.

## 3. Defining permissions by action and scope

A permission named simply `admin` or `manage_all` is very difficult to review. For effective authorization, specify:

- **Action:** `invoice.read`, `invoice.export`, `document.share`, `tenant.role.assign`, `policy.publish`.
- **Resource type:** invoice, document, membership, grant, policy bundle, tenant.
- **Scope:** global, organization, tenant, project, object; direct permission or conditional?
- **Subject eligibility:** which users, groups/roles, service accounts, or workflows may be considered for granting?
- **Context:** resource state, time, classification, approval, grant duration, session risk, and environment.
- **Sensitivity:** reading standard data, bulk exporting data, granting admin roles, modifying policies, irreversible actions.
- **Dependencies:** global DENY policies, ACL/ABAC, approval, subject conditions, and audit obligations.

Example:

| Permission ID | Resource/action | Scope | Sensitivity level | Business owner |
|---|---|---|---|---|
| `invoice.read` | Read invoice contents | Same tenant and granted objects | Medium/high depending on data | Billing |
| `invoice.export` | Export invoice data | Same tenant, classification restricted | High | Billing + relevant Data owner |
| `document.share` | Assign ACL on document | Exact object, target, and delegated authority | High | Collaboration |
| `tenant.role.assign` | Assign role in tenant | Delegated tenant and target roles | Very high | IAM/tenant governance |
| `policy.publish` | Activate policy version | Approved policy/environment | Very high | Security policy governance |

Classifications such as "medium/high/very high" are **examples** and must follow the organization's risk framework. Even a read permission can be highly sensitive when the data involves health records or trade secrets.

## 4. Permission catalog: A registry with owners and metadata

To avoid tribal-knowledge authorization, maintain a **permission catalog** managed via controlled workflows. A catalog need not be a separate database; it can be policy-as-code, an IAM registry, or a governance system with traceable metadata.

**Illustrative** manifest example, not a schema tied to a specific product:

```yaml
permission_id: billing.invoice.export
display_name: Export invoices
description: "Export permitted invoices in the current tenant"
action: invoice.export
resource_type: invoice
scope: tenant_and_object
risk_level: high
business_owner_role: billing-permission-owner
technical_owner_team: billing-platform
security_reviewer_role: security-authorization-reviewer
data_owner_domain: customer-billing
grant_eligibility:
  subject_types: [human_user, approved_service_account]
  allowed_tenant_scope: membership_required
approval_policy:
  business_approval: required
  independent_security_approval: for_privileged_or_bulk_export
  requester_cannot_self_approve: true
  ttl_required: true
runtime_requirements:
  server_side_pep: required
  object_authorization: required
  tenant_boundary: enforced
  missing_attributes: deny
audit:
  decisions: required
  grants_and_revocations: required
lifecycle:
  status: active
  review_frequency: "risk_based"
  next_owner_review: "2027-02-15"
  schema_revision: 3
```

Owner metadata should reference **stable role/group identifiers** mappable to currently accountable individuals via HR/IAM systems. Never hardcode a personal email across thousands of policies and leave permissions orphaned when that person transfers teams. Resolving from an owner role to a real person must still leave evidence.

### Minimum fields to govern

| Field | Why it matters |
|---|---|
| `permission_id` and version | Prevent silent changes to permission meaning while in use |
| Description of action/resource/scope | Help reviewers understand actual capabilities |
| Business owner and technical owner | Identify business and implementation accountability |
| Data owner / approver mapping | Ensure proper authority over sensitive data |
| Risk/sensitivity | Determine approval workflow, TTL, and review cycle |
| Eligibility/SoD rules | Prevent granting to ineligible principals or conflicting duties |
| Grant TTL and revocation requirements | Reduce permissions lingering beyond need |
| PEP/policy references | Know which endpoints and workers must enforce checks |
| Audit/test evidence | Prove controls are enforced rather than existing only on paper |
| Lifecycle status and next review | Detect deprecated, orphaned, or overdue permissions |

The catalog must have a **source of truth**, edit permissions, and change logs. Changing an owner or risk scope must not be treated as mere documentation editing: it can change who is authorized to approve and thereby alter **the privilege-granting path**.

### Permission owner is not necessarily the per-grant approver

The owner is typically accountable for **defining who is eligible and who may approve**. In large organizations, approving individual grants may be delegated to direct managers, data owners, tenant admins, or automated workflows satisfying rules. Explicitly record:

- Which grant types require which approvers and whether two-tier approval is required.
- The approver's scope of delegation (tenant, resource, role, risk level).
- Scenarios requiring owner involvement vs. scenarios eligible for delegation.
- Escalation/handling procedures when an approver is absent or the owner is unconfirmed.

**Do not** enforce a blanket "only the permission owner may grant permissions" rule across every model. Conversely, do not bypass owners and data owners on sensitive changes where policy mandates their approval.

## 5. RACI matrix and separation of duties

**RACI** clarifies who is **Responsible**, **Accountable**, **Consulted**, and **Informed**. The table below is an organizational template, **not a mandatory standard**:

| Activity | Permission owner | IAM/Platform | Security | Data/tenant owner | Application owner |
|---|---|---|---|---|---|
| Define permission semantics | A/R | C | C | C | C |
| Configure policy and PEP | A/C | C | C | C | R |
| Set risk level and SoD | A | C | R/C | C | I |
| Approve routine grants within scope | A or C per delegation | R execution | I | R/A if designated | I |
| Approve privileged grants | A/C | R execution | C or independent approver | C/A per policy | I |
| Auto-revoke / expire | A for rules | R operation | C | I | I |
| Periodic review / recertification | A | R prepare evidence | C | R/C | C |
| Handle enforcement failures | C | C | C | I | A/R |
| Owner handover / deprecation | A for handoff | R update registry | C | C | C |

Each activity should have a **defined accountable party**, even if the approval workflow requires multiple signatures. RACI does not replace runtime policy or prove a grant is valid: an approver's decision authority must be checked at approval and execution time.

### Separation of duties (SoD)

**Separation of duties** prevents a single principal from completing an entire sensitive chain without independent verification, for example:

```text
Requester submits request for admin role
  -> Independent approver checks justification and scope
  -> IAM service validates policy and commits grant
  -> PEP/API checks active permissions when admin executes action
  -> Audit + post-grant review
```

If the owner is requesting the permission for themselves, the workflow must not treat their owner status as sufficient for approval. SoD may need to apply across **distinct human identities/roles**, not just two clicks on the same account.

Some systems enforce rules against **toxic permission combinations**—for instance, one principal holding both `payment.create` and `payment.approve`, or `user.role.assign` combined with `policy.publish` outside authority. Owners must work with Security/Compliance to define how conflicts are detected and handled, including permissions derived via inherited roles, groups, or direct grants.

## 6. Owner- and approval-backed grant flow

```mermaid
flowchart TD
  A["User requests permission + resource + tenant + justification"] --> B["Check permission catalog: owner, eligibility, risk"]
  B --> C{"Permission active and scope valid?"}
  C -->|No| X["Reject / request clarification"]
  C -->|Yes| D["Check SoD and existing grants"]
  D --> E["Route to authorized approver"]
  E --> F{"Approval valid and not expired?"}
  F -->|No| X
  F -->|Yes| G["IAM commits grant with exact scope/TTL"]
  G --> H["Audit + permission version + invalidate cache"]
  H --> I["Server PEP enforces permissions on use"]
```

A grant request should contain:

- **Target principal**: user, group, or service account with a verifiable identifier.
- **Specific permission**: ID and version/semantics, not merely "give full access."
- **Resource/tenant scope**: specific organization, project, object, or actions.
- **Business purpose**: ticket, task, and required duration.
- **Duration**: `valid_from`, `valid_until`, or event-driven re-evaluation mechanism.
- **Request source and approvers**: linked to active owner/approver mappings.
- **Additional conditions**: classification, SoD, MFA/step-up if policy requires, data owner approval.

Approval must **bind to the approved content**. If a request for `invoice.read` is modified after approval to `invoice.export` or switched from tenant A to B, the old approval is invalid. Integrity of the approval intent must be verified at commit time.

### From approve to commit is not an arbitrary write

Suppose the system commits grants from an approved ticket. At commit time, IAM must **re-verify**:

1. The request matches the exact approved permission/version.
2. The approver still holds authority in the relevant scope and the approval has not been revoked.
3. The target remains eligible: active membership, tenant relationship, and SoD conditions.
4. The grant includes TTL, resource limits, and is written atomically/idempotently.
5. Audit records who approved, which service executed, and the final grant state.

Never accept a client-sent `approved=true` string as evidence; approvals must come from an authoritative system and be verified via appropriate workflows or signatures.

## 7. Permission lifecycle: From creation to retirement

The owner is involved beyond initial granting. A permission must be governed across its entire lifecycle:

| State | Meaning | Owner responsibility |
|---|---|---|
| **Proposed** | New permission proposed but not deployed | Confirm business need, scope, risk, and impact |
| **Reviewed** | Meaning and policy reviewed | Agree on eligibility, SoD, approvers, TTL, and PEP |
| **Active** | Permission may be granted and enforced per policy | Monitor usage, new grants, and exceptions |
| **Restricted** | Temporarily restricted from new grants or usage due to risk | Specify locked actions and restoration conditions |
| **Deprecated** | No new grants; preparing for replacement | Identify remaining dependent roles/grants/consumers |
| **Retired** | No longer used or granted | Confirm PEP, roles, grant data, audit, and migration |

**Do not assume marking a permission "deprecated" immediately revokes all existing grants.** You need a migration plan, impact analysis, effective dates, and PDP/PEP blocking. Conversely, do not allow an ownerless permission to continue granting privileges indefinitely.

### 7.1. Creating a new permission

For example, the Billing team wants to add `invoice.bulkExport`. Before release:

1. The owner states the business case: who needs bulk export, data limits, tenants, and classifications.
2. Data owner and Security assess data exposure risk, internal policies on sensitive data, and SoD.
3. Application owner defines PEPs across HTTP APIs, workers, jobs, and export paths—not just showing/hiding a UI button.
4. IAM defines role/grant mappings, permission owner, approval routing, and TTL.
5. Pipeline tests ALLOW/DENY, BOLA/cross-tenant, missing attributes, deny-overrides, and revoked grants.
6. Release the policy version under change control, audit, and monitor new grants.

A new permission must have an owner before being **granted for the first time**. Temporary or experimental rules also require an accountable party and an expiration date.

### 7.2. Changing permission semantics

Changing `invoice.read` from "read assigned invoices" to "read all invoices in the tenant" is a **privilege expansion**, even if `permission_id` stays the same. Holders of old grants could gain new privileges without submitting a request. This is the risk of **permission semantic drift**.

When semantics change, owners and approvers must compare:

- Which principals already hold grants prior to the change?
- Which resources/actions become newly ALLOWed or DENYed?
- Are tenant boundaries, object ACLs, ABAC, and explicit denies affected?
- Should a **new permission with a different ID** be created instead of mutating the old ID's semantics?
- Do existing grants require re-approval, scope reduction, or blocking during transition?
- How will policy versions be verified across all replicas and caches?

Privilege-expanding changes should be reviewed as rigorously as new grants. "Just renaming or refactoring" is not proof that authorization decisions remain unchanged.

### 7.3. Revocation and expired permissions

Events that typically require reducing or revoking permissions:

- User leaves the company, transfers teams, leaves a tenant, or loses a business role.
- Project ends, ticket closes, contract expires, or request expires.
- Resource ACL/owner changes or resource moves tenants.
- Policy-violating grant detected, suspected compromise, or locked account.
- Owner review no longer confirms need or identifies an overly broad role.

**Grant removal** and **token/session revocation** are not identical. Removing a role in IAM while a JWT retains old claims or a decision cache still holds `ALLOW` can create stale authorization. The owner must define the **expected revocation effectiveness**, while IAM/platform and application owners are accountable for updating policies, sessions, and caches.

A tracking model:

```text
grant_id = g-107
subject = user-41
permission = invoice.export
scope = tenant-a
granted_at = t0
expires_at = t_exp
revoke_committed_at = t_commit
revocation_effective_by = t_effective
```

If a permission expires at `t_exp`, cached `ALLOW` must not continue past that timestamp simply because the cache TTL is longer. If the system allows a propagation delay window, it must be committed to and measured according to risk, especially for administrative and data-export permissions.

## 8. Periodic access reviews and recertification

**Access review/recertification** is the process where authorized parties confirm existing grants remain necessary, properly scoped, and assigned to the right principals. It is not merely sending a role list to an owner and asking them to click "Approve all."

### What data does a review need?

| Data | Question |
|---|---|
| Principal and employment/service status | Is the subject still valid and performing relevant duties? |
| Permission ID, version, description | Does the reviewer understand the actual capability granted? |
| Role/group/direct ACL path | Where does the permission come from, and is it granted indirectly? |
| Tenant/resource scope | Is the grant overly broad, in the wrong tenant, or pointing to missing resources? |
| Business justification and ticket | Does the business need still exist or has it ended? |
| Grant source/approver | Did the grant follow proper workflow or was it a manual exception? |
| Expiration and last-used signal | Is the grant still needed? Is last-used reliable and complete? |
| Risk and SoD conflicts | Does the grant conflict with other duties or create self-approval paths? |
| Policy/PEP coverage | Is the permission consistently enforced across APIs/workers? |

**Last used** is a supporting signal, never sole proof to revoke: an emergency permission may be rarely used yet still required; conversely, frequent use does not make a permission valid. Owners must combine business purpose, grant conditions, and risk.

### Sample review workflow

1. IAM snapshots grants and effective permissions within scope at a defined point in time.
2. Identify authorized reviewers: permission owner, resource/data owner, tenant admin, or delegated approver per policy.
3. Present permission semantics, impact, target principal, grant date, approver, TTL, and SoD conflicts.
4. Reviewer decides `KEEP`, `REVOKE`, `REDUCE_SCOPE`, `REQUEST_EVIDENCE`, or `ESCALATE`, with rationale.
5. IAM executes changes and records outcomes. **A REVOKE decision does not mean the grant is actually revoked** if the execution job fails.
6. Verify grant state, cache/tokens per contract, and confirm the permission is gone at the PEP.
7. Retain snapshot, decision, reviewer, date, evidence, and execution results for audit.

### Review frequency

Cadences are designed **by risk level and organizational requirements**, with no single universal number for all permissions. Internally, privileged admin access might require more frequent reviews than standard reads; temporary grants should auto-expire and may require immediate review upon renewal. Also use **event-driven reviews** when users change teams, data changes classification, policy semantics change, permission owners transfer, or incidents occur.

**"Rubber-stamping" risk:** if the UI pre-selects `KEEP` on every row and the reviewer clicks one button, review evidence loses value. Design UIs with plain descriptions of permissions, highlight anomalies, and require justification for sensitive grants.

## 9. Permission owners in RBAC, ABAC, ACL, and multi-tenant systems

### RBAC: Role owners do not replace permission owners

A role `billing.manager` may bundle `invoice.read`, `invoice.export`, and `invoice.approve`. The role owner manages the **permission bundle**, while each permission may have different business/data owners or conditions.

If the role owner adds `invoice.export` to a role held by hundreds of users, that is an **effective privilege expansion** for all members. It requires review by the export permission owner and parties required by approval policy—not just approval within the Role UI engineering group.

### ABAC: Policy owner vs. attribute owner

Suppose the `invoice.export` rule requires `subject.department == "finance"` and `resource.classification != "restricted"`. The permission owner confirms the export purpose; identity governance is accountable for the trustworthiness of `department`; the data owner manages classification; the policy/technical owner ensures the engine/PEP evaluates accurately.

If `department` comes from a user-supplied request body, **having an owner and full approvals still fails to fix the vulnerability**. Subject and resource facts must come from authoritative sources.

### Object-level ACLs: Sharing rights require clear boundaries

A resource owner may be permitted to share `doc-17` with colleagues, but must not be able to grant `tenant_admin` merely by owning a document. The `document.share` permission must define target subjects, scope, delegable role types, sharing duration, and rules blocking sensitive documents.

### Multi-tenant: Owners do not cross tenant boundaries

Suppose `invoice.export` exists system-wide while a grant is scoped to tenant A. The permission owner may belong to company-wide Billing; that **does not grant permission to export tenant B invoices** to the owner or any user.

A combined model may include:

- **Global permission owner:** accountable for action definition and immutable guardrails.
- **Tenant delegated approver:** reviews grant requests within their managed tenant, limited to delegated roles/actions.
- **Resource/data owner:** confirms exceptions on specific data or sensitive classifications.
- **Central security:** checks SoD, cross-tenant permissions, and privileged exceptions.

An approver in tenant A cannot approve grants for tenant B without **explicit multi-tenant delegation**. An `ALLOW` response from the PDP on object A cannot be reused for object B merely because the role or action matches.

## 10. Owner handoffs, orphan permissions, and emergencies

### 10.1. Owner leaves the team or a permission becomes ownerless

A permission becomes an **orphan permission** when the catalog no longer has a valid owner, the owner is unreachable, or the governing role was deleted without a replacement. Required workflow:

1. Detect inactive owner mappings via identity/org directory sync.
2. Flag the missing-owner state and classify the permission's risk.
3. Halt **new risky grants** until a valid substitute owner/approver is appointed; maintain separate rules for urgent situations.
4. Have an authorized party assign a new owner; never let someone seeking the permission edit the catalog to become owner.
5. Hand over permission descriptions, existing roles/grants, exceptions, SoD, policies, tests, incidents, and review cycles.
6. Require the new owner to confirm acceptance, review sensitive grants, and update the catalog/audit.

**Do not automatically revoke all grants the moment an owner leaves** if that disrupts business operations or violates policy. However, immediately block unauthorized **new privilege expansion** paths and urgently verify high-risk grants.

### 10.2. Owner handoff does not alter permission semantics

Changing `business_owner_role` from team A to team B **must not implicitly** expand the approver pool authorized to grant historical permissions or alter runtime RBAC/ABAC conditions. Reviews must evaluate:

- Who is authorized to appoint the new owner?
- How should pending grant requests be rerouted?
- Do prior approvals remain valid when owner/approval policies change?
- Do the permission and role still align with the receiving unit's business needs?
- Are metadata versioning and notifications to IAM/Security/tenant owners required?

### 10.3. Break-glass

During an incident, emergency permissions such as `policy.rollback` or `tenant.admin.recovery` may be required. This must be a **pre-defined process**, not simply permitting everything when an owner is absent:

- Managed break-glass identities with strong authentication and bounded scope/duration.
- Incident justification, accountable individual, activation conditions, and out-of-band/approval checks per policy.
- Independent audit, alerts on use, post-incident review, and guaranteed revocation.
- Never allow emergency credentials to persist as a routine policy-bypass path.

The permission owner must define **who is accountable for post-use review and who may trigger exceptions**; this does not mean they automatically hold break-glass secrets or may invoke them at any time.

## 11. Enforcement design: Approval is not an automatic privilege

Governance must be enforced server-side. Never trust client-sent `isPermissionOwner=true`, `approved=true`, `approverId`, or `tenantId` fields to infer privileges. Applications must verify identity, catalog source, approver authority, and request state from authoritative sources.

### 11.1. Two decisions must be checked separately

**Decision A — May this grant be approved/committed?**

```text
subject:  authenticated approver / authorized IAM workload
action:   permission.grant.approve / permission.grant.commit
resource: permission ID, target subject, tenant/resource scope, TTL
context:  owner/approver mapping, ticket, SoD, risk, approval status
```

**Decision B — Given an active grant, should the runtime request be ALLOWED?**

```text
subject:  grant holder and current session
action:   invoice.export
resource: invoice ID + tenant + classification + status
context:  active permission/grant, policy revision, ACL, time
```

Decision A may be `ALLOW` because an approver is authorized to approve a grant, but that does not mean the requester immediately has access to all resources. Decision B must still check tenant, object-level permissions, ABAC, explicit denies, and grant effective time.

### 11.2. Pseudo-TypeScript for grant workflow

The code below illustrates **control logic**, not a ready-made SDK/ORM. The `catalog`, `identity`, `policy`, `workflow`, `grants`, and `audit` adapters must be implemented per project; real deployments must handle transactions/distributed consistency.

```ts
type GrantIntent = {
  requestId: string;
  targetSubjectId: string;
  permissionId: string;
  tenantId: string;
  resourceScope: string;
  validUntil: string;
};

async function approveGrant(
  authenticatedApproverId: string,
  requestId: string
) {
  // Fetch request and identity on server; never trust client-sent approverId.
  const approver = await identity.requireActive(authenticatedApproverId);
  const request = await workflow.requirePending(requestId);
  const permission = await catalog.requireActive(
    request.permissionId
  );

  // Evaluate decision for exact permission, target principal, and tenant.
  const approval = await policy.evaluate({
    subject: approver,
    action: "permission.grant.approve",
    resource: {
      permissionId: permission.id,
      permissionVersion: permission.version,
      targetSubjectId: request.targetSubjectId,
      tenantId: request.tenantId,
      resourceScope: request.resourceScope,
      requestedUntil: request.validUntil
    },
    context: {
      requesterId: request.requesterId,
      approverMappingVersion: permission.approverMappingVersion,
      risk: permission.risk,
      requestStatus: request.status
    }
  });

  // Policy must cover scope, eligibility, SoD, self-approval,
  // independent approvers, and owner mapping validity.
  if (approval.effect !== "ALLOW") {
    throw new ForbiddenError();
  }

  // Concurrency check: do not approve an altered intent.
  await workflow.recordApprovalIfUnchanged({
    requestId: request.id,
    expectedRequestVersion: request.version,
    expectedPermissionVersion: permission.version,
    approverId: approver.id,
    decisionId: approval.id
  });
}

async function commitApprovedGrant(
  trustedIamWorkloadId: string,
  intent: GrantIntent
) {
  // In production: transaction or equivalent atomic/idempotent mechanism.
  return grants.transaction(async tx => {
    const pending = await tx.requests.lock(intent.requestId);
    const permission = await tx.catalog.requireActive(
      pending.permissionId
    );
    const target = await tx.identities.requireActiveInTenant(
      pending.targetSubjectId, pending.tenantId
    );

    // Re-verify full approval intent: subject, action,
    // resource/tenant scope, TTL, version, and SoD requirements.
    await tx.approvals.requireValidForIntent({
      request: pending,
      permission,
      target
    });

    const decision = await policy.evaluate({
      subject: { workloadId: trustedIamWorkloadId },
      action: "permission.grant.commit",
      resource: { request: pending, permission, target },
      context: { stage: "commit" }
    });
    if (decision.effect !== "ALLOW") throw new ForbiddenError();

    const grant = await tx.grants.createOnce({
      idempotencyKey: pending.id,
      subjectId: target.id,
      permissionId: permission.id,
      tenantId: pending.tenantId,
      scope: pending.resourceScope,
      validUntil: pending.validUntil
    });

    await tx.audit.append({
      action: "permission.grant.commit",
      requestId: pending.id,
      grantId: grant.id,
      actorWorkloadId: trustedIamWorkloadId,
      permissionVersion: permission.version,
      tenantId: pending.tenantId
    });
    return grant;
  });
}
```

**Implementation details to verify closely:**

- `request.permissionId`, `scope`, and `validUntil` come from a trusted request record and must not be altered post-approval while retaining the old approval.
- Checking owner/approver mappings must inspect **versions**; if approval authority is revoked while a request is pending, the workflow must determine whether prior approvals remain valid or require re-review.
- SoD and eligibility constraints must be checked at decision time and **before commit**, including existing permissions via groups, inherited roles, and direct grants.
- `recordApprovalIfUnchanged` and `createOnce` are design contracts: production requires proper version checks and atomicity, handling racing requests, retries, and duplicate grants.
- If `policy.evaluate` calls a service outside the database transaction, ensure the decision remains valid at commit: version/fencing, transaction-compatible inputs, or contract-based revalidation.
- Audit should log **who approved, who requested, who received, and which system committed**. Logging just "permission granted" is insufficient to prove a valid approver.
- Upon successful commit, emit a trusted permission update/invalidation event for PDP/PEP enforcement; emit via transactional outbox by design rather than firing once and assuming all replicas received it.

### 11.3. Global guardrails cannot be unilaterally bypassed by owners

In policy models with global DENY conditions (e.g., locked account, suspended tenant, prohibiting restricted data export), a permission owner or tenant approver cannot "allow bypassing" merely by creating a grant. The runtime path must enforce the defined combining rule; an RBAC `ALLOW` must not override a higher-priority explicit DENY.

If an exception is genuinely needed, it must be **modeled as an explicit policy** with specific scope, approvers, TTL, and audit; never require applications to check `if (isOwner) return true`.

## 12. Audit, governance metrics, and evidence

### Lifecycle evidence

| Event type | Data to record |
|---|---|
| `permission.created` | Permission ID, scope, version, owner mapping, proposer/reviewer |
| `permission.changed` | Changed fields, before/after semantics, reviewers, policy revision |
| `permission.owner.assigned` | Old/new owner, handoff approver, timestamp |
| `grant.requested` | Target, permission, tenant/resource scope, justification, TTL |
| `grant.approved` / `rejected` | Reviewer ID, authority, decision, request version |
| `grant.committed` | Grant ID, actor/workload, final scope, effective time |
| `grant.revoked` / `expired` | Reason, actor, commit/effective time |
| `review.decision` | Reviewer, snapshot/version, KEEP/REVOKE/REDUCE_SCOPE, rationale |
| `policy.deployed` | Policy revision/digest, reviewer, effective timestamp, affected PEPs |
| `authorization.decision` | Minimal subject/action/resource/context, policy/grant version, enforcement result |

**Never log bearer tokens, refresh tokens, session secrets, or unnecessary customer data.** For sensitive data, use references/pseudonymous identifiers and restrict event read access; retention follows organizational policy.

### Useful metrics

- **Permission ownership coverage:** percentage of active permissions with valid owners, clear accountability, and non-overdue reviews.
- **Orphan permissions:** count of permissions lacking valid owners or approver mappings.
- **High-risk grant aging:** count of sensitive grants without TTL, expired, or un-recertified.
- **Approval mismatch:** count of requests blocked for self-approval, out-of-scope approvers, or altered intent.
- **Review completion and effectiveness:** count of review decisions **executed and verified**, not just checked boxes.
- **Unauthorized usage after revoke:** ALLOW decisions after the committed effective time.
- **Semantic changes awaiting review:** privilege expansions unconfirmed by owners/data owners.
- **Tenant boundary incidents:** grants or decisions showing signs of crossing tenant boundaries outside allowed scope.

Do not treat flattering metric numbers as sufficient proof. For instance, **100% of permissions having an owner name** does not prove that person is active, holds authority, or has actually reviewed grants. Inspect evidence to avoid "owners on paper."

### Distinguishing accountability from execution results

An owner may approve a revoke order and IAM may commit the revocation, while an API decision cache still holds stale `ALLOW`. Governance audit must link:

```text
request -> approval -> grant/revoke commit
       -> propagation/version -> PDP decision
       -> PEP enforcement -> side effect (if any)
```

Never mark a permission "fully revoked" merely because a workflow moved to `DONE`. For sensitive permissions, require runtime evidence after the effective time, such as negative tests with the old token and active policy/grant versions observed at the PEP.

## 13. Testing permission ownership workflows

Permission governance tests must verify **grant/approval decisions**, **final persisted state**, and **runtime authorization**. Do not merely verify that UI buttons are disabled for unauthorized users.

| Code | Scenario | Expectation and evidence |
|---|---|---|
| PO-01 | Propose new permission without an owner | Cannot activate/grant until an owner is assigned per process |
| PO-02 | Permission has valid owner and sufficient reviewers | Entered into catalog with version, audit, and scope |
| PO-03 | Member requests `invoice.export` in own tenant, unapproved | Grant is not created |
| PO-04 | Unauthorized user tries to approve a sensitive grant | DENY; approval record is not recorded as valid |
| PO-05 | Requester attempts to self-approve admin grant | DENY if policy requires independence; no grant created |
| PO-06 | Business owner without runtime grant attempts invoice export | DENY; ownership does not self-grant usage |
| PO-07 | Tenant A approver approves grant in tenant B | DENY without cross-tenant delegation |
| PO-08 | Owner or reviewer alters `permission_id` after approval | Old approval invalid; new grant not committed |
| PO-09 | `resourceScope` changed from one object to entire tenant post-approval | Blocked or requires re-approval |
| PO-10 | Grant TTL exceeds permission limit | Not committed or capped per approved rules |
| PO-11 | Target leaves tenant before commit | No grant created for invalid membership |
| PO-12 | One user holds two conflicting permissions under SoD | Blocked/conflict handled per policy |
| PO-13 | Role owner adds sensitive permission to existing role | Change gate requires proper owner/approval; check effective grants |
| PO-14 | Permission owner leaves organization | Orphan detected, sensitive grant expansion blocked until substitute authority |
| PO-15 | Transfer owner to unauthorized new person | DENY; catalog/approver mapping unchanged |
| PO-16 | Owner review decides REVOKE but IAM job fails | Not marked effectively revoked; proper alert and retry |
| PO-17 | Grant revoked while old token/cache still holds ALLOW | After effective time, all PEPs DENY; no side effects |
| PO-18 | Grant for object A used to access object B via API | DENY if ACL/policy does not permit |
| PO-19 | Grant in tenant A used to operate on tenant B | DENY; tenant B data unchanged |
| PO-20 | Authorized approver grants routine permission in right tenant | Workflow ALLOW; exact scope/TTL granted; full audit |
| PO-21 | Active permission has semantics broadened without review | Pipeline or governance gate blocks release |
| PO-22 | Global explicit DENY conflicts with grant/role ALLOW | Runtime DENY per combining algorithm |
| PO-23 | Emergency permission activated per process | Grants only break-glass scope/TTL, with audit and post-use review |
| PO-24 | API returns DENY yet service commits grant/ACL | FAIL: policy-violating side effect must be caught |

**Note:** HTTP status codes depend on contract. `401` indicates authentication issues; `403` indicates lack of authorization; `404` may be used to conceal resource existence. In governance tests, the core criteria are **no unauthorized grant persisted and no runtime action permitted**; formal tests should assert each API's specific error contract.

### Example TypeScript/Vitest tests

The code is a **conceptual template** using project-implemented `fixture`, `grantApi`, `grantDb`, `runtimeApi`, and `audit` adapters:

```ts
import { expect, it } from "vitest";

it("permission owner does not automatically receive resource usage rights", async () => {
  const { owner, invoice } =
    await fixture.permissionOwnerWithoutExportGrant("tenant-a");

  const response = await runtimeApi.exportInvoice({
    actor: owner,
    invoiceId: invoice.id
  });

  expect([403, 404]).toContain(response.status);
  expect(await fixture.exportArtifactExists(response.requestId)).toBe(false);
});

it("disallows self-approval of administrative permissions", async () => {
  const { requester, tenant, grantRequest } =
    await fixture.pendingAdminGrantRequestedBySelf();
  const before = await grantDb.rolesOf(requester.id, tenant.id);

  const approval = await grantApi.approveGrant({
    actor: requester,
    requestId: grantRequest.id
  });
  expect(approval.status).toBe(403);

  const after = await grantDb.rolesOf(requester.id, tenant.id);
  expect(after).toEqual(before);
  expect(await grantDb.activeGrantFor(grantRequest.id)).toBeNull();
});

it("tenant A approval cannot grant permissions in tenant B", async () => {
  const { approverA, requestForB } =
    await fixture.crossTenantApprovalAttempt();

  const response = await grantApi.approveGrant({
    actor: approverA,
    requestId: requestForB.id
  });

  expect(response.status).toBe(403);
  expect(await grantDb.activeGrantFor(requestForB.id)).toBeNull();
  expect(await audit.approvalPermitted(requestForB.id)).toBe(false);
});

it("valid grant receives only the approved scope and duration", async () => {
  const { approver, request, approvedScope, approvedUntil } =
    await fixture.validReviewedExportRequest();

  const result = await grantApi.approveAndCommit({
    actor: approver,
    requestId: request.id
  });

  expect(result.status).toBe(200);
  const grant = await grantDb.byRequest(request.id);
  expect(grant.permissionId).toBe(request.permissionId);
  expect(grant.tenantId).toBe(request.tenantId);
  expect(grant.scope).toBe(approvedScope);
  expect(grant.validUntil).toBe(approvedUntil);
});
```

If policy allows the requester to also act as approver for **non-sensitive** permissions, test PO-05 applies only where SoD is required; do not hardcode non-existent rules onto every permission. Similarly, test PO-20 requires fixtures with real owner/approver mappings and ABAC conditions, rather than simply using an `admin` role and skipping scope checks.

### Testing after revocation and recertification

An important case:

```text
Given:  user-9 holds invoice.export in tenant-a; cached ALLOW exists.
When:   owner review decides REVOKE; IAM commits; t_effective arrives.
Then:   all APIs and export workers must deny invoice.export for user-9.
And:    no unauthorized export job, file, or signed URL is created.
And:    audit links review decision, grant revocation, and PEP outcome.
Control:another user with a valid grant can still export invoices within their scope.
```

Do not manually clear caches in tests before post-revocation checks if the goal is to catch **invalidation bugs**. In distributed systems, test across multiple replicas/workers, including delayed events or in-flight requests writing cached `ALLOW` after invalidation.

## 14. Threat modeling for permission governance

Permission owners and approvals are part of the **privilege-escalation path**, because anyone who can alter permission metadata or approvers can enable granting privileges to others.

| Hypothetical abuse path | Risk condition | Blocking point to verify |
|---|---|---|
| User makes themselves permission owner | Catalog API allows owner mapping edits without authz check | `permission.owner.assign` permission, independent approval, audit |
| Owner self-grants admin | Principal can both propose and approve/commit | SoD, enforce requester ≠ independent approver when required |
| Tenant A approver grants for B | Tenant scope not verified server-side | Verify membership, delegated approval scope, resource tenant |
| Role owner adds sensitive permission to common role | Semantic drift goes unreviewed | Permission owner + security/data approval, differential tests |
| Approved grant's scope altered before commit | Approval binds to request ID but not intent/version | Immutable request/approval binding, CAS/version |
| Orphaned permission auto-approved | Workflow auto-grants when owner is missing | Never open sensitive permissions; controlled fallback with authority |
| Approved revocation leaves cached ALLOW | Missing propagation/version binding | Reconciliation, invalidation, negative test at PEP |
| User leverages service identity authorized to commit grants | Service executes based on client-supplied body | Trust boundary, workload identity, scope, and audit |
| Audit omitted or review logs altered | Cannot reconstruct grant decisions | Append-only/audit integrity, read/write separation |

**Chain modeling:** a user cannot call `policy.publish`, but can change a permission's owner, then approve `role.assign.admin`, then use the new role to export data. Each step requires its own policy check; do not assume a path is feasible without verifying the edges. Placing **blocking points on the server** prevents bypassing the UI via direct API calls.

## 15. Practice scenario: Permission owner for data export

### Context

A SaaS platform has tenants `alpha` and `beta`. The `report.export` permission allows exporting customer reports within the granted tenant, provided report classification allows it and approval is valid. Roles:

- `minh` is the product-wide **permission owner** of `report.export`.
- `hoa` is tenant admin of `alpha`, delegated to approve `report.export` grants within her tenant for routine roles.
- `an` is an `alpha` user requesting report export permission for 7 days.
- `binh` belongs to tenant `beta` and has no relationship with `alpha`.
- `report-worker` is a service account allowed to read multi-tenant data to generate exports, but must enforce the initiator's permissions.

The system has two risks: (1) the approval API lets clients send `approverId`, `tenantId`, and `approved=true`; (2) after an owner review revokes export permission, the worker continues using a cached `ALLOW` of the old grant for 15 minutes.

### Questions

1. Who is accountable for **defining the permission**, who may **approve specific grants**, who **commits grants**, and who **enforces runtime permissions**?
2. Does Minh automatically receive `report.export` by being the permission owner? Can Hoa approve a grant for Binh in tenant `beta`?
3. Propose a 7-day grant workflow for An, including minimum checks across subject/action/resource/context.
4. When An transfers roles on day 3 and the owner review orders a revoke, yet the worker still receives cached `ALLOW`, what actions are needed?
5. Propose at least five tests proving the two risks above are fixed.

### Suggested solutions

**Question 1:** Minh is accountable for the meaning, scope, risk, reviews, and approval policy of `report.export`. Hoa may approve grants **within tenant alpha** if delegation policy, grant conditions, and SoD permit. IAM/services manage commits and revocations; the API and `report-worker` must enforce runtime entitlements and resource conditions.

**Question 2:** No. Ownership is a governance responsibility, not a runtime grant. Hoa cannot approve permissions for Binh in `beta` without appropriate delegation. If Binh has cross-tenant support duties, a separate exception is required with explicit tenant/resource/TTL limits and policy-defined approvers.

**Question 3:** An requests `report.export` with `target=An`, `scope=tenant alpha`, 7-day TTL, justification, and target reports. The server verifies An is active in `alpha`, the catalog has owner/approval policies, Hoa is a valid scoped delegated approver, there is no self-approval, and intent has not changed. IAM commits the time-bounded grant with full audit; the worker still checks that the report belongs to `alpha`, classification, and current session/entitlements before exporting.

**Question 4:** Distinguish the `REVOKE` review decision from **the grant actually being revoked**. IAM must commit, emit proper events/versions, invalidate stale `ALLOW`s, and prevent workers from relying on stale cached decisions past the effective time. Reconcile exports generated during the incident window to confirm no unauthorized files were created. The owner and technical owner track the fix and retest across all replicas/workers.

**Question 5:** Test that an owner without a grant gets runtime DENY; Hoa approving tenant `beta` is blocked; client-forged `approved=true` creates no grant; altering scope/TTL after approval forces re-approval; a revoked grant no longer yields ALLOW at the worker past the effective time; user An with a valid grant in `alpha` can still export reports; `restricted`-classified reports cannot be exported if policy prohibits it.

## 16. Permission owner checklist

1. **Identified owners:** every active permission has a valid business owner and technical owner; never leave departed individuals to create orphaned ownership.
2. **Clear semantics:** action, resource, scope, eligibility, risk, and context conditions are recorded in a versioned catalog.
3. **Role separation:** permission owner, role owner, resource/data owner, approver, IAM operator, and PEP are not conflated.
4. **Authorized approvals:** approvers match permission, tenant, target, TTL, and SoD; intent does not change post-approval.
5. **Least privilege:** specific grants with proper TTLs, never tenant-wide when a single object suffices; ABAC/ACL conditions protected.
6. **Multi-tenant accuracy:** owners or approvers in tenant A cannot unilaterally decide for tenant B; tenant/resource sources come from the server.
7. **Runtime enforcement remains mandatory:** APIs, services, and workers enforce subject/action/resource/context; ownership creates no automatic ALLOW.
8. **Managed lifecycle:** create, expand/restrict, revoke, review, and deprecate/retire follow approved workflows.
9. **Handovers covered:** absent or transferring owners leave no ownerless grant paths or sensitive auto-approvals.
10. **Evidentiary audit:** link requests, approvers, grants, policy versions, revocations, and enforcement outcomes; never log tokens/secrets.
11. **Test both DENY and ALLOW:** insufficient permissions create no grants/side effects; valid grants work within scope.
12. **Measurable:** track owner coverage, orphan permissions, overdue grants, approval mismatches, SoD conflicts, and stale ALLOWs after revocation.

**Remember:** **A permission owner is accountable for the meaning and lifecycle of a permission, not automatically authorized to use it.** Effective governance requires clear owners, properly authorized approvers, least-privilege time-bounded grants, and proven revocation capability. Even with a flawless approval workflow, the server must still enforce accurate authorization for every subject, action, resource, context, and tenant boundary.

# Role Explosion in RBAC

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **role explosion** and distinguish it from having many users, many permissions, or many legitimate **role assignments**.
2. Identify RBAC designs that spawn role combinations across departments, ranks, tenants, regions, states, and individual resources.
3. Refactor the model around **role → permission**, **user → role within a scope**, and combine ABAC/ReBAC when access depends on attributes or object relationships.
4. Preserve **least privilege, tenant isolation, ownership, separation of duties**, and **deny by default** while reducing role counts.
5. Write server-side policies and enforcement points, plus design regression tests, audits, and a safe migration plan away from bloated roles.

## 1. RBAC Review: What Does a Role Represent?

**Role-Based Access Control (RBAC)** models authorization by assigning **permissions** to **roles**, then assigning roles to subjects. When a subject requests an action, the system checks whether the subject's valid roles carry the required permission.

~~~mermaid
flowchart LR
    U["User / subject"] -->|assigned within scope| R["Role"]
    R -->|contains permission| P["Permission"]
    P -->|describes| A["Action on resource type"]
    U -->|request| Q["Subject + action + resource + context"]
    Q --> D["Policy decision + enforcement"]
    R --> D
    A --> D
~~~

Example in a document management application:

| Role | Sample Permissions | Meaning |
| --- | --- | --- |
| `viewer` | `document.read` | May request reading documents within permitted scope |
| `editor` | `document.read`, `document.update` | May request reading/editing documents per policy |
| `approver` | `document.read`, `document.approve` | May request approving documents per workflow |
| `tenant_admin` | `membership.view`, `membership.manage` | Manages members within the right tenant |

**Permissions in this table do not automatically grant access to every object.** An `editor` role in tenant `T-A` must not be used to edit documents in `T-B`; if policy restricts editors to documents they own, role-level permission alone is still insufficient.

Distinguish:

- **Authentication:** confirms who is calling the API.
- **Authorization:** decides whether the caller may perform the action on the resource in this context.
- **Role definition:** role name and the set of permissions it represents.
- **Role assignment:** relation binding a role to a subject, typically with a **tenant or scope** and active status.
- **Policy enforcement:** blocking or allowing execution server-side, not merely hiding UI buttons.

When roles and scopes are properly designed, the same `editor` role can be assigned to thousands of people across different tenants **without creating thousands of role names**.

## 2. What Is Role Explosion?

**Role explosion** occurs when the number of roles grows excessively, mainly because separate roles are created to encode every combination of attributes, scopes, exceptions, and object relationships. The resulting model is hard to understand, hard to grant/revoke, hard to audit, and prone to over-provisioning.

Suppose a company creates roles like:

~~~text
finance_viewer_north
finance_viewer_south
finance_editor_north
finance_editor_south
finance_editor_north_tenantA
finance_editor_north_tenantB
finance_approver_north_limit10m
finance_approver_north_limit20m
finance_approver_north_project123
... and hundreds of other variants
~~~

These names conflate multiple independent dimensions:

| Dimension | Example | Where Should It Usually Live? |
| --- | --- | --- |
| **Function** | viewer, editor, approver | Role/permission |
| **Tenant** | `T-A`, `T-B` | Assignment and resource scope |
| **Region** | North, South | ABAC attribute/condition when appropriate |
| **Monetary limit** | 10M, 20M | Trusted limit attribute |
| **Project** | `P-123`, `P-456` | Project relationship or object scope |
| **Data state** | draft, pending, approved | Resource attribute in policy |
| **Temporary exception** | 2-hour privilege | Time-bound grant, approval, and audit |

### Cartesian Product Growth

Suppose a system encodes every combination of **4 departments × 3 privilege tiers × 5 regions × 2 environments** as a distinct role:

\[
N_{roles} = 4 \times 3 \times 5 \times 2 = 120
\]

Creating a role per tenant or per project multiplies the count further. The number 120 illustrates **the case where every combination needs its own role**; actual counts depend on which combinations are used and how scopes are modeled.

The danger is not merely storing 120 rows. Every role must be named, mapped to permissions, reviewed, tested, provisioned, revoked, explained to support teams, and synced with identity providers. When one permission changes, administrators must determine how many variants are affected.

**Having many roles is not automatically a security bug.** A large organization can legitimately have many distinct business functions. Role explosion becomes a problem when roles **duplicate meaning, vary only by attributes/scopes, or accumulate hard-to-govern exceptions**.

## 3. Common Causes of Role Explosion

### 3.1. Embedding Tenant or Customer Names in Role Names

~~~text
Poor scalability:
  editor_tenantA
  editor_tenantB
  editor_tenantC

Better:
  Role definition: editor
  Assignment:
    (Minh, tenant A, editor)
    (Lan, tenant B, editor)
~~~

In the second approach, `editor`'s permissions are defined once. Membership/assignment determines **which tenant** the user edits in. Systems allowing tenant-customized roles can support **per-tenant role definitions** with distinct rights; even then, you do not create a role for every user or every object.

### 3.2. Turning State or Context into Role Names

Examples include `editor_draft`, `editor_approved`, `approver_under_10m`, and `approver_over_10m`. A document's state can move from draft to approved without the user's role changing. Approval limits can also vary by policy or delegation.

**ABAC (Attribute-Based Access Control)** fits dynamic conditions better:

~~~text
PERMIT invoice.approve
  IF subject holds role approver in the invoice's tenant
  AND invoice.status == pending
  AND invoice.amount <= subject.approvalLimit
  AND invoice.createdBy != subject.id
~~~

The role represents the approval function; status, amount limit, and no-self-approval are **policy conditions**.

### 3.3. One Role per Resource or per Share

Creating `project123_editor`, `project124_editor`, and `document42_editor` scales roles linearly with objects. Revoking privileges when a resource is deleted or changes tenants becomes error-prone.

Instead, use **ReBAC (Relationship-Based Access Control)** or object-level permissions:

~~~text
role: editor
relationship: user Minh is project_editor of project P-123
policy: editor may edit document if document belongs to P-123
        and the project_editor relationship is active
~~~

Not every per-object rule needs a dedicated ReBAC engine. Small systems can use ACLs or resource-grant tables. The key is **storing relationships as object-level data**, rather than minting a global role definition for every resource.

### 3.4. Creating Dedicated Roles for Individual Exceptions

Names like `editor_except_delete`, `editor_except_export`, and `editor_temp_2026` appear when operations teams patch the role model for one-off requests.

Better solutions include:

- Splitting permissions into clear actions: `document.update` does not imply `document.delete`.
- Using scoped assignments/grants with **scope, approver, expiration, justification, and revocation**.
- Creating a new role only for **a stable, common function with a governance owner**, not for one-off exceptions.

Do not solve every exception with arbitrary client-supplied attributes; exception data still needs authoritative sources and auditability.

### 3.5. Using a "Super Role" to Sidestep Complexity

When roles multiply, teams sometimes assign `superadmin` or `all_access` to support staff instead of locating the exact privileges needed. That simplifies the list while **ignoring the root cause**: it over-privileges accounts and violates *least privilege*.

When emergency access (*break-glass*) is needed, define a separate policy constrained by tenant/action/time, with step-up authentication, approval, and auditing.

## 4. Identifying Role Explosion with Data

There is no universal industry threshold like "more than 50 roles is wrong." Evaluate **semantic clarity and manageability**.

| Symptom | Diagnostic Question |
| --- | --- |
| Very long role names encoding tenant, region, limit, project | Are attributes embedded in roles instead of policies/scopes? |
| Many roles sharing the exact same permissions | Do they differ in business semantics, or only names/scopes? |
| Minting roles on every customer onboarding | Why are role definitions duplicated per new tenant? |
| Users hold dozens of near-identical roles | Do users truly hold many functions, or are assignments fragmented? |
| Unclear which roles are still used | Are owners, usage telemetry, and deprecation workflows missing? |
| Grant rules depend on countless special cases | Which attributes or object relationships is the model missing? |
| Access is hard to revoke when ownership/project changes | Is role scope tied to current resource state? |
| Support staff rely on an "admin everything" role | Is role sprawl forcing teams into over-privileged workarounds? |

### Metrics to Track

1. **Number of role definitions:** by product/tenant, and monthly growth trend.
2. **Roles with distinct names yet identical permission sets:** potential duplicates; review semantics before merging.
3. **Roles created per new tenant/project:** spots role-per-resource anti-patterns.
4. **Roles with 0 assignments and no policy references:** deprecation candidates, never delete blindly.
5. **Assignments per user and effective permission density:** reveals privilege accumulation.
6. **Unrevoked time-bound exceptions:** reflects governance debt.
7. **Review friction:** approval turnaround time, mis-grants, or frequent corrections.

**Never optimize purely to minimize role counts.** Two roles with identical current permissions may still differ in compliance duties, owners, or future evolution. Rely on business specs and tests, not row counts alone.

## 5. Reallocating Responsibilities Across RBAC, ABAC, ReBAC, and Tenant Scope

An effective approach keeps **RBAC** for stable functions, uses **ABAC** for dynamic conditions, and uses **ReBAC/ACLs** for relationships to specific resources.

| Question | Appropriate Model | Example |
| --- | --- | --- |
| Which operation types may the user request? | RBAC | `editor` has `document.update` |
| Which organization does the user belong to? | Tenant-scoped membership/assignment | Minh is editor in `T-A` |
| Does current state allow the operation? | ABAC | Document must be `draft` |
| Is the amount within authority? | ABAC with trusted data | Amount does not exceed approval limit |
| Does the user own this object? | Object attribute or ReBAC | `document.ownerId == subject.id` |
| May they edit documents in this project? | ReBAC/ACL or scoped grant | `project_editor` relation on `P-7` |
| Is self-approval forbidden? | Business constraint/policy | `expense.createdBy != subject.id` |

**A hybrid model does not mean "RBAC or ABAC—either one suffices."** Typically all conditions must hold simultaneously:

~~~text
canUpdateDocument =
    authenticated(subject)
AND activeMembership(subject, resource.tenantId)
AND roleGrants(subject, resource.tenantId, "document.update")
AND (resource.ownerId == subject.id OR activeProjectEditGrant(...))
AND resource.status == "draft"
AND context.stepUpSatisfied IF resource.classification == "restricted"
~~~

This condition set is an **explicit allow**. If membership is missing, owner/grant cannot be verified, or the PDP errors, grant no Permit. User rights, object relations, and tenant checks must all run on the **server**.

### Before and After Redesign Illustration

~~~mermaid
flowchart TD
    A["Before: Role per combination"] --> A1["finance_editor_T-A_north_project7"]
    A --> A2["finance_editor_T-A_south_project8"]
    A --> A3["finance_editor_T-B_north_project5"]
    B["After: Policy combining dimensions"] --> C["Role: finance_editor"]
    B --> D["Assignment: user + tenant"]
    B --> E["Relationship: user + project"]
    B --> F["ABAC: region, state, limits"]
    C --> G["PDP evaluates all conditions together"]
    D --> G
    E --> G
    F --> G
~~~

The redesigned model may require **more assignment or relationship rows** than before; that is not inherently a problem. Those rows represent real relationships with clear lifecycles. What to avoid is **spawning new role definitions for every data variant**.

## 6. Role Hierarchy: Useful, Yet No Silver Bullet

**Role hierarchy** lets one role inherit permissions from another, e.g., `editor` inherits read permissions from `viewer`. It reduces duplication when inclusion reflects a stable domain relationship.

~~~text
viewer:
  - document.read

editor extends viewer:
  - document.update

approver:
  - document.read
  - document.approve
~~~

However, `approver` does not automatically extend `editor`, because **approving content does not imply modifying content**, especially where separation of duties applies.

Risks to control:

- **Unintended inheritance:** adding a permission to a parent role opens access for every child role.
- **Inheritance cycles:** role A → B → A can break inference if the engine lacks cycle checks.
- **Cross-tenant hierarchy:** never let an admin role in `T-A` inherit rights in `T-B`.
- **Bloated role graphs:** deep hierarchies obscure a user's effective permissions during review.
- **Separation of duties:** inherited roles must not break "creator cannot self-approve."

When capabilities vary by state, region, or owner, **hierarchy alone is insufficient**; ABAC/ReBAC conditions are required.

### Separation of Duties (SoD)

Two common constraint types:

- **Static SoD:** one person cannot simultaneously hold conflicting roles in the same scope, e.g., `payroll_preparer` and `payroll_auditor` when execution and review are separated.
- **Dynamic SoD:** one person may hold eligible roles yet cannot self-approve a transaction they created, enforced via `resource.createdBy != actor.id` at request time.

Never mint per-document roles like `approver_not_creator_doc123` to handle dynamic SoD. Policies checking **current resource** attributes are clearer and easier to audit.

## 7. Data Model Keeping Roles Stable and Properly Tenant-Scoped

Example of a simple database design:

~~~sql
-- Shared role definitions. Roles may be tenant-scoped if the product
-- supports custom roles; this example keeps definitions shared.
CREATE TABLE roles (
    id TEXT PRIMARY KEY,
    description TEXT NOT NULL
);

CREATE TABLE role_permissions (
    role_id TEXT NOT NULL REFERENCES roles(id),
    action TEXT NOT NULL,
    PRIMARY KEY (role_id, action)
);

-- Membership confirms the user belongs to the tenant and is active.
CREATE TABLE tenant_memberships (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (user_id, tenant_id)
);

-- Assign roles per tenant rather than minting role names per tenant.
CREATE TABLE tenant_role_assignments (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    role_id TEXT NOT NULL REFERENCES roles(id),
    PRIMARY KEY (user_id, tenant_id, role_id),
    FOREIGN KEY (user_id, tenant_id)
      REFERENCES tenant_memberships(user_id, tenant_id)
);

-- Resources retain tenant boundaries and ownership relations.
CREATE TABLE documents (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    project_id TEXT,
    status TEXT NOT NULL,
    classification TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1
);

-- Object relationships stored separately; avoid "project-123-editor" roles.
CREATE TABLE project_edit_grants (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    project_id TEXT NOT NULL,
    expires_at TIMESTAMP,
    PRIMARY KEY (user_id, tenant_id, project_id)
);
~~~

This is an **illustrative schema**, not a complete production design. Critical data requires foreign keys ensuring projects/owners stay within the same tenant, verified resource scopes, indexes, change history, grant/revocation metadata, and DB row-level policies (if used). `project_edit_grants` rows must be created and revoked via dedicated authorized actions, never directly by clients.

### Illustrative Data Instead of Per-Tenant Role Names

~~~text
roles:
  viewer
  editor
  approver

role_permissions:
  viewer   -> document.read
  editor   -> document.read, document.update
  approver -> document.read, document.approve

tenant_memberships:
  Minh, T-A, active
  Lan,  T-A, active
  Hoa,  T-B, active

tenant_role_assignments:
  Minh, T-A, editor
  Lan,  T-A, viewer
  Hoa,  T-B, editor
~~~

The system must still verify **membership in the resource's tenant**, never pooling all roles across tenants into a single unscoped set.

### Query Verifying RBAC in the Right Tenant

~~~sql
SELECT 1
FROM tenant_memberships AS m
JOIN tenant_role_assignments AS a
  ON a.user_id = m.user_id
 AND a.tenant_id = m.tenant_id
JOIN role_permissions AS rp
  ON rp.role_id = a.role_id
WHERE m.user_id = :authenticated_user_id
  AND m.tenant_id = :resource_tenant_id
  AND m.status = 'active'
  AND rp.action = :canonical_action
LIMIT 1;
~~~

This query proves only the **tenant-level RBAC condition** against current data. It does **not** verify ownership, document state, classification, dynamic SoD, or audit obligations; never use its result as a complete Permit for every action.

## 8. From Design to Server-Side Enforcement Policy

Suppose the team consolidated role definitions down to `viewer`, `editor`, and `approver`. The system must still check resource relationships and context so "fewer roles" never turns into "broader access."

Example policy:

- `document.read`: active viewer/editor/approver in the tenant may read `normal` documents; `restricted` documents only by owner.
- `document.update`: active editor may edit draft documents **they own** or via an active `project_editor` grant on a project in the right tenant; `restricted` requires step-up auth.
- `document.approve`: active approver may approve `pending` documents in the tenant if not the creator.
- Any other action or missing required attribute is denied.

### Illustrative TypeScript Decision Function

~~~ts
type Role = "viewer" | "editor" | "approver";
type Action = "document.read" | "document.update" | "document.approve";

type Subject = { id: string; authenticated: boolean };

type TenantMembership = {
  userId: string;
  tenantId: string;
  active: boolean;
  roles: readonly Role[];
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  createdBy: string;
  projectId: string | null;
  status: "draft" | "pending" | "approved";
  classification: "normal" | "restricted";
  version: number;
};

type Context = {
  stepUpSatisfied: boolean;
  validProjectEditGrant: boolean;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reason: string };

const ROLE_ACTIONS: Readonly<Record<Role, readonly Action[]>> = {
  viewer: ["document.read"],
  editor: ["document.read", "document.update"],
  approver: ["document.read", "document.approve"]
};

function decide(
  subject: Subject,
  action: string,
  resource: Document,
  membership: TenantMembership | null,
  context: Context
): Decision {
  const deny = (reason: string): Decision => ({
    effect: "Deny",
    reason
  });

  if (!subject.authenticated) return deny("UNAUTHENTICATED");
  if (!membership ||
      !membership.active ||
      membership.userId !== subject.id ||
      membership.tenantId !== resource.tenantId) {
    return deny("INVALID_TENANT_MEMBERSHIP");
  }

  const canonicalAction = action as Action;
  const roleGrantsAction = membership.roles.some(role =>
    ROLE_ACTIONS[role]?.includes(canonicalAction) === true
  );
  if (!roleGrantsAction) return deny("MISSING_ACTION_PERMISSION");

  if (action === "document.read") {
    if (resource.classification === "normal" ||
        resource.ownerId === subject.id) {
      return { effect: "Permit", ruleId: "read-normal-or-owned" };
    }
    return deny("READ_RESTRICTED");
  }

  if (action === "document.update") {
    if (resource.status !== "draft") return deny("NOT_DRAFT");

    // validProjectEditGrant may be true only when server-verified:
    // grant.active; matching tenant; matching resource project; unexpired.
    const related =
      resource.ownerId === subject.id ||
      (resource.projectId !== null && context.validProjectEditGrant);
    if (!related) return deny("NO_OBJECT_RELATIONSHIP");

    if (resource.classification === "restricted" &&
        !context.stepUpSatisfied) {
      return deny("STEP_UP_REQUIRED");
    }
    return { effect: "Permit", ruleId: "update-owned-or-project" };
  }

  if (action === "document.approve") {
    if (resource.status !== "pending") return deny("NOT_PENDING");
    if (resource.createdBy === subject.id) return deny("SELF_APPROVAL");
    return { effect: "Permit", ruleId: "approve-not-self" };
  }

  return deny("NO_EXPLICIT_ALLOW");
}
~~~

This is an **example of policy semantics**, not a production authorization library. The cast `action as Action` is not runtime input validation; in production, the PEP must map and validate actions from canonical routes/commands before calling the decision engine. If `roles` arrives with invalid external values, an adapter layer must normalize and reject unknown entries before evaluation.

**Critical point:** `context.validProjectEditGrant` must never come from a client body. It must be computed from trusted `user/tenant/project` relationships matching the document's real project and currently active. If the PIP fails to load grants, never assume a grant is valid.

### Server-Side Resource Protection Handler

~~~ts
async function updateDocument(request: Request, documentId: string) {
  // db, auth, and response helpers are illustrative interfaces.
  const actor = await requireAuthenticatedSubject(request);
  const document = await db.findDocumentById(documentId);
  if (!document) return notFound();

  const membership = await db.findActiveMembershipWithRoles(
    actor.id, document.tenantId
  );
  const projectGrant = document.projectId
    ? await db.findActiveProjectEditGrant({
        userId: actor.id,
        tenantId: document.tenantId,
        projectId: document.projectId
      })
    : null;

  // Project grant must be verified server-side for owner/project/tenant.
  const decision = decide(
    { id: actor.id, authenticated: true },
    "document.update",
    document,
    membership,
    {
      stepUpSatisfied: await verifiedStepUpContext(request, actor),
      validProjectEditGrant: projectGrant !== null
    }
  );
  await auditAuthorizationDecision(actor.id, document.id, decision);
  if (decision.effect !== "Permit") return forbidden();

  // Update action must never alter owner, tenant, role, or status.
  const changes = validateDocumentContentFields(request);
  const updated = await db.updateDraftWithCurrentPolicyConditions({
    id: document.id,
    tenantId: document.tenantId,
    actorId: actor.id,
    expectedVersion: document.version,
    changes
  });
  if (!updated) return conflict();
  return ok(updated);
}
~~~

**The snippet is abbreviated to show flow**. In production, any failure querying membership, grants, or context must *fail closed*, never defaulting to Permit. `updateDraftWithCurrentPolicyConditions` must re-check **tenant, draft status, version, active roles, and owner/project relationship** in a transaction or equivalent consistency boundary, because relationships can change after policy evaluation. Never write a conditional update checking only `status` while dropping object-level permission predicates.

If Permit is returned yet the write fails due to concurrency, log **authorization=Permit, execution=Conflict** without reporting a successful update. If the action triggers emails, webhooks, or outbox events, emit them only upon transaction commit.

## 9. Role Explosion and Related Security Mistakes

| Flawed Design | Consequence | Mitigation |
| --- | --- | --- |
| Dedicated editor role name per tenant | Role definitions bloat; permissions drift out of sync | Tenant-scoped assignments |
| System-wide editor role without tenant check | **Cross-tenant access** | Check roles within resource's tenant |
| `project123-editor` and `project124-editor` roles | Explosion proportional to object count | Per-project relationships/ACLs |
| `approver_10m`, `approver_20m` roles | Dynamic limits hardcoded into roles | ABAC with trusted limit attributes |
| `manage_all` role used in place of exceptions | Over-provisioning | Least privilege, scoped/time-bound grants |
| Merging roles without understanding SoD | One person self-approves transactions | Static/dynamic SoD constraints |
| Checking RBAC only | **BOLA/IDOR** across same role, different owners | Object-level and status policies |
| Client asserts `tenantId/role/ownerId` | Forged authorization attributes | Resolve from session/database |
| Caching decisions solely by `role` | Reuses Permit across wrong subject/resource/tenant | Include full scope in cache keys, TTL/invalidation |
| Revoking old roles while missing jobs/GraphQL/CLI | Alternate paths bypass policy | Server/service-layer enforcement across all entry points |
| Automated migration merges permissions | Unexpected privilege elevation | Shadow evaluation, diffs, negative testing |
| PDP/PIP errors treated as Allow | Fail-open | Deny by default, audit errors |

**Role explosion is a design symptom**, not a standalone attack class. Yet it sharply raises the likelihood of **misconfiguration** and causes reviews and revocations to lag behind, creating opportunities for escalation or out-of-scope access.

## 10. Refactoring Roles Safely in Phases

Never swap hundreds of roles for a handful of new roles directly in production without comparing effective permissions. Reducing role counts can accidentally **widen privileges** if it drops tenant, project, limit, or state dimensions previously encoded in old role names.

### Phase 1 — Inventory Effective Privileges

Collect an access-controlled inventory covering:

- Role definitions, permissions per role, and role hierarchies.
- Assignments per subject/tenant, active status, and time bounds.
- Code paths checking role names directly and privileges stored in configs.
- Per-user exceptions, per-project exceptions, share grants, and related jobs/consumers.
- Real audit telemetry showing which actions are actively used.

**Never infer privileges from role names** like `finance_north` when it actually holds extra permissions. Compute **effective privileges** under active policies.

### Phase 2 — Decompose by Dimension

For example, legacy role `finance_editor_T-A_north_P-7` decomposes into:

~~~text
role definition = finance_editor
tenant assignment = user holds finance_editor in T-A
region attribute = north (if business policy requires)
project relationship = user holds edit permission in P-7
context = draft document, amount within limit, ...
~~~

Extract a dimension only when backed by trusted data and **clear authorization semantics**. If "north" is actually a strict legal boundary, keep it in policy or scope modeling rather than deleting it simply to shrink role counts.

### Phase 3 — Build a Before/After Matrix

For every critical request sample, compute:

~~~text
(subject, action, resource, context)
  -> old decision
  -> proposed new decision
  -> expected business policy
~~~

Categorize all discrepancies:

- **Old Deny → New Permit:** privilege-widening risk; mandatory review.
- **Old Permit → New Deny:** either fixes a security bug or disrupts legitimate workflow; decide deliberately.
- **Same effect with different scope/obligations:** still inspect because exposed fields or audit behavior may differ.

Never treat old policy output as absolute "ground truth" if the legacy model had flaws. Compare against approved business requirements.

### Phase 4 — Controlled Cutover

1. Implement new policies and unit/integration tests, especially cross-tenant, per-object, and SoD cases.
2. Run **shadow evaluation** on sample requests or permitted traffic to compare decisions while only the legacy policy enforces until approved.
3. Roll out via feature flags per monitored tenant or cohort under safe release controls.
4. Ensure caches, permission-carrying tokens, PDP replicas, and queued jobs do not retain stale legacy data/policies.
5. Once stable, revoke legacy assignments, deprecate unused roles, and record audits and rollback procedures.

**Rollback must restore an approved authorization state**, never defaulting to an all-access role to "restore service." When privileges cannot be verified, the PEP must still fail closed.

## 11. Governing Roles After Taming Explosion

Prevent regression with clear governance:

| Activity | Recommended Rule |
| --- | --- |
| **Proposing a new role** | Must state which stable function existing roles cannot serve |
| **Creating permissions** | Use semantically clear action names and concrete resource scopes |
| **Granting roles** | Verify grantor holds `role.grant` in the target tenant |
| **Approving sensitive access** | Require independent owner/approver and SoD where needed |
| **Exceptions** | Specify scope, justification, expiration, and auto-revocation |
| **Periodic review** | Reconcile assignments against job needs and spot unused roles |
| **Revocation** | Disable memberships/grants; handle caches and running jobs |
| **Policy versioning** | Review role-permission edits and cross-tenant impact |
| **Auditing** | Record grant/revoke actor, tenant, target, reason, and outcome |

### Auditing Decisions and Role Changes

A role grant record might look like:

~~~json
{
  "event": "authorization.role_assignment.created",
  "actorId": "admin-17",
  "subjectId": "user-minh",
  "tenantId": "T-A",
  "roleId": "editor",
  "approvedBy": "manager-3",
  "reasonCode": "PROJECT_TEAM_ONBOARDING",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

IDs and timestamps are illustrative. Protect audit logs from unauthorized tampering, and avoid logging tokens or excessive sensitive data. For impersonation or service accounts, record **both the true actor and the effective subject** rather than attributing everything solely to the impersonated account.

Granting `editor` must itself be governed by policy; never let recipients alter `roleId` via mass assignment or `PATCH /users/:id`.

## 12. Testing Matrix: Fewer Roles Without Broader Access

Assume new role definitions `viewer`, `editor`, and `approver`, assigned per tenant:

- Minh: active editor in `T-A`, owner of document `D-1`.
- Lan: active editor in `T-A`, owner of document `D-2`.
- Hoa: active editor in `T-B`, owner of document `D-3`.
- Bình: active approver in `T-A`.
- `D-1`: tenant `T-A`, owner Minh, creator Minh, draft, normal, project `P-1`.
- `D-2`: tenant `T-A`, owner Lan, creator Lan, draft, restricted, project `P-2`.
- `D-3`: tenant `T-B`, owner Hoa, creator Hoa, draft, normal, project `P-3`.
- `D-4`: tenant `T-A`, owner Minh, creator Lan, pending, normal, project `P-1`.

| Request | Expected Outcome | Reason |
| --- | --- | --- |
| Minh reads `D-1` | Permit | Active editor in same tenant, normal |
| Minh edits `D-1` | Permit | Editor, owner, draft |
| Lan edits `D-1` without project grant | Deny | Same role/tenant yet neither owner nor project editor |
| Lan edits `D-1` with valid `P-1` grant | Permit | Per-project relation verified; draft doc |
| Hoa edits `D-1` | Deny | Different tenant; `T-B` role invalid in `T-A` |
| Minh reads `D-2` | Deny | Restricted, not owner |
| Lan edits `D-2` without step-up | Deny | Context unmet |
| Lan edits `D-2` with step-up | Permit | Editor, owner, draft, step-up |
| Minh edits `D-4` | Deny | Document is pending, no longer draft |
| Bình approves `D-4` | Permit | Active approver, pending, not creator |
| Lan gets approver role and tries approving `D-4` | Deny | Lan is creator; dynamic SoD blocks |
| Minh uses ID `D-3` | Deny | No membership in `T-B` |
| Minh calls `role.grant` without permission | Deny | Action not explicitly allowed |
| PDP/PIP fails to load grants | No execution | Never infer grants from role |

**Note:** the illustrative code in Section 8 does not cover transitions from `document.update` to approval. Those are distinct actions; each test must invoke the policy with the exact action rather than substituting a Permit from another action.

### Critical Migration Tests

- The same subject's role in `T-A` must never "bleed" into decisions in `T-B`.
- Users with the same role and tenant yet different owners must not edit each other's resources.
- Revoking a project grant removes the corresponding Permit even while the `editor` role stays.
- Role hierarchies must not grant unexpected permissions, especially role-grant or ownership-transfer rights.
- Editing `editor` permissions must not unexpectedly widen access across every tenant holding `editor`.
- Audit logs for Deny/Permit decisions and role grants/revocations remain traceable.
- Decision/role-assignment caches invalidate or enforce freshness aligned with risk.
- List, search, export, signed URLs, and background jobs protect the right datasets, not only single-document read endpoints.
- PDP/PIP failures, missing owner/tenant, or untrusted policy responses **never grant access**.

## 13. Redesign Exercise for Role Explosion

A sales SaaS has:

~~~text
sales_reader_T-A
sales_editor_T-A
sales_editor_T-A_north
sales_editor_T-A_south
sales_editor_T-B
sales_editor_T-B_north
sales_approver_T-A_under10m
sales_approver_T-A_under50m
sales_approver_T-B_under10m
sales_editor_T-A_project17
sales_editor_T-A_project18
...
~~~

Business requirements:

1. Users may act only in tenants where they hold active membership.
2. `sales_editor` may edit deals in projects they participate in while still `draft`.
3. `sales_approver` may approve `pending` deals within their assigned monetary limit; no self-approval of deals they created.
4. `north/south` regions restrict data only when the app/tenant enforces regional partitioning.
5. Users may hold different roles across tenants, yet roles in one tenant never open access in another.

### Questions

1. Which dimensions belong in role definitions, and which should move to scope, attributes, or relationships?
2. With 3 functions, 10 tenants, and 5 regions, how many role definitions are created if every combination becomes a role?
3. Which data model lets a user be editor in `T-A` and viewer in `T-B` without minting new roles?
4. Which SoD and monetary limit checks does `deal.approve` need?
5. Why is merging `sales_editor_T-A` and `sales_editor_T-B` into `sales_editor` without tenant checks a severe flaw?
6. Which tests prove migration introduced no unintended privileges?

### Solution Hints

1. Keep functional roles `sales_reader`, `sales_editor`, `sales_approver`; move tenant to assignments; project to relationships; region, state, and limits to attributes/policies.
2. If all combinations are materialized: `3 × 10 × 5 = 150` role definitions. Not every SaaS uses every combination.
3. `tenant_role_assignments(user_id, tenant_id, role_id)` linked to `tenant_memberships`.
4. Active membership in right tenant, approver role, pending deal, amount within limit in matching currency, `createdBy != actor.id`, and no blocking constraints.
5. A shared role name describes only permissions; omitting tenant guards causes cross-tenant access.
6. Test role-permissions, owner/project scope, tenant, state, amount, SoD, grant revocation, caches, PDP/PIP failure, and bulk/export/job paths.

### Short Practical Exercise

Write a policy table with columns `subject role`, `action`, `tenant membership`, `resource relationship`, `context`, and `expected decision` for: editor in same project; editor in different project; approver self-approving; approver exceeding limit; and user holding a role only in another tenant.

**Success criteria:** the new model has fewer role definitions, yet every Permit proves the exact **subject – action – resource – context**. Structural simplicity **must never be traded for broader privileges**.

## 14. Checklist for Designing RBAC Without Role Explosion

- [ ] Role definitions represent stable functions without hardcoding every tenant, project, or state.
- [ ] Business rights are modeled as canonical actions and clear permissions.
- [ ] Role assignments are tenant-scoped; memberships have status and revocation controls.
- [ ] Dynamic attributes are checked via ABAC using trusted data.
- [ ] Per-object/per-project relationships use ReBAC/ACLs or scoped grants.
- [ ] Role hierarchies are used only when permissions truly nest; role conflicts and SoD are verified.
- [ ] Superadmin is never used to hide design flaws or unbounded exceptions.
- [ ] PDP/PEP evaluates role, tenant, owner/relationship, and context together; default Deny.
- [ ] Never trust client-asserted `roleId`, `tenantId`, `ownerId`, or sensitive context.
- [ ] List/search/export/bulk/job/attachment APIs follow the same authorization rules.
- [ ] Test TOCTOU, revoked grants, decision caches, and policy versioning.
- [ ] Maintain role owners, propose/grant/revoke workflows, auditing, and periodic reviews.
- [ ] Migrations include inventory, discrepancy matrix, shadow evaluation, safe rollout, and safe rollback.
- [ ] Never delete legacy roles before verifying assignments/dependencies; never widen privileges unintentionally.

## 15. Key Takeaways

**Role explosion** is the consequence of encoding too many dimensions inside roles—function, tenant, region, project, owner, limits, and exceptions—making RBAC hard to scale, hard to review, and prone to mis-grants. The remedy is not merely **cutting role counts at all costs**, but **placing each piece of information in the right model**: roles for functions, assignments for tenant/scope, ABAC for dynamic conditions, ReBAC/ACLs for resource relationships, and policies for combining rules. Every request must still be authenticated and enforced by a **server-side PEP** across **subject – action – resource – context**, with **deny by default**, auditing, cross-tenant/ownership tests, and revocation controls. Role reduction succeeds when the system becomes **simpler to reason about without widening permitted access**.

# Role Assignment: Assigning Roles in the RBAC Model

A project management system has two people working in tenant A: Lan manages project P-10, and Minh manages project P-20. Both are **editors**, yet Lan should not be able to edit documents in P-20. Meanwhile, the manager of P-10 wants to invite Bình into the project with read-only access for seven days. The system must solve two distinct tasks:

1. **Assign a role to Bình** within the exact scope of P-10, with an expiration, performed by an authorized actor.
2. **Evaluate Bình's role when the permission is used**, combined with the target resource and current conditions.

That is the essence of **role assignment**, a core relationship in **Role-Based Access Control (RBAC)**. Assigning a role is not merely storing a string `"editor"` in a users table. A secure design explicitly captures **who receives the role, which role is granted, the applicable scope, who granted it, time bounds, conditions, status, and how it is revoked**.

## 1. Where Does Role Assignment Fit in RBAC?

In RBAC, a *permission* typically describes the capability to perform an **action** on a **resource** type or scope. A **role** groups permissions serving a job function. **Role assignment** binds one or more roles to a *subject/principal*.

```mermaid
flowchart LR
    U["Subject: Bình"] -->|User–Role Assignment| R["Role: project_viewer"]
    R -->|Role–Permission Assignment| P["Permission: document.read"]
    P --> A["Request-time authorization"]
    C["Context: tenant A, project P-10, resource D-17"] --> A
    A --> D{"ALLOW or DENY?"}
```

Two relationships must be distinguished:

| Relationship | Meaning | Example |
| --- | --- | --- |
| **User/Subject–Role Assignment (UA)** | Which role a subject is assigned | Bình → `project_viewer` in P-10 |
| **Role–Permission Assignment (PA)** | Which permissions a role carries | `project_viewer` → `document.read` |

When Bình sends `GET /documents/D-17`, the system must not check UA or PA in isolation. The final decision must evaluate **subject–action–resource–context**:

```text
authenticate(Bình)                         => Who is Bình?
assignedRoles(Bình, tenant-A, project-P10) => project_viewer
permissions(project_viewer)                => document.read
resource(D-17)                              => tenant-A, project-P10
additionalPolicy(Bình, D-17, context)       => valid?
authorize(Bình, document.read, D-17, ...)  => ALLOW or DENY
```

**Authentication** proves the caller's identity; **role assignment** is privilege data; **authorization** is the decision on a specific request. A logged-in user with a valid role can still receive Deny on a document belonging to another tenant or outside the assigned role's scope.

### How Do Roles Differ from Permissions?

| Role | Permission | Key Point |
| --- | --- | --- |
| `project_viewer` | `document.read` | Role expresses function; permission expresses action |
| `project_editor` | `document.read`, `document.update` | Editor does not automatically hold `document.share` |
| `project_owner` | `document.read`, `document.update`, `document.share` | Owner rights remain bounded to the matching project/tenant |
| `finance_approver` | `invoice.approve` up to a limit | Having the action permission is not enough; check specific invoice, amount, status |

Role and permission names in this table are **examples**, not mandatory sets. Actual policies are defined by the product and require version governance.

## 2. What Information Must an Assignment Carry?

Storing only:

```json
{ "userId": "user-binh", "role": "editor" }
```

leaves it unknown which tenant or project the role applies to, whether it is still valid, who granted it, or when it should be reviewed. In multi-tenant or multi-scoped applications, an assignment record may include:

```json
{
  "assignmentId": "ra-501",
  "principalType": "user",
  "principalId": "user-binh",
  "role": "project_viewer",
  "tenantId": "tenant-A",
  "scopeType": "project",
  "scopeId": "P-10",
  "status": "active",
  "validFrom": "2026-11-28T03:00:00Z",
  "expiresAt": "2026-12-05T03:00:00Z",
  "assignedBy": "user-mai",
  "approvalRequestId": "AR-91",
  "version": 1
}
```

**Essential fields:**

- **Principal:** the user or service assigned the role. Requires a verified identifier, not a display name.
- **Role:** role name/code from a valid role catalog; never fabricate privileges from arbitrary client strings.
- **Scope:** organization, tenant, project, group, or resource where the role applies.
- **Status:** `pending`, `active`, `revoked`, or equivalent product lifecycle states.
- **Time window:** start and expiration timestamps if the role is temporary.
- **Provenance:** who granted it, based on which request or approval, and under which policy version.
- **Version:** supports optimistic concurrency control and traceability.

Depending on the system, assignments may be derived from **group memberships**, **role bindings**, IAM/IdP data, or ACL tables rather than a single JSON document. What matters is that **every effective role has verifiable provenance and scope**.

## 3. Role Scope: Tenant, Project, Resource

The same role yields different effects in different scopes:

| User | Role | Tenant | Project | Illustrative Access |
| --- | --- | --- | --- | --- |
| Lan | `project_editor` | A | P-10 | Read/edit eligible documents in P-10 |
| Minh | `project_editor` | A | P-20 | Read/edit eligible documents in P-20 |
| Bình | `project_viewer` | A | P-10 | Read-only for eligible documents in P-10 |
| Lan | `project_viewer` | B | P-30 | Read-only for eligible documents in P-30, if member of B |

Avoid a single `users.globalRole = "editor"` column when roles belong to projects or tenants. If a user is editor in A and viewer in B, the API must **load roles for the target resource's tenant**, not the highest role held in another tenant.

### Does a Project Role Grant Access to Every Object in the Project?

That depends on business policy:

- If `project_viewer` is defined to read **all documents in P-10**, the assignment may suffice for documents meeting other ABAC checks.
- If P-10 contains private documents, `restricted` labels, or per-object shares, check **ACL/ownership/classification** in addition.
- If a document moves to another project, permissions tied to the old project must not continue granting access from stale data.

**Never infer role → all resources of that type.** RBAC provides the role layer, yet usually requires **object-level authorization**, **tenant isolation**, and **ABAC** to decide accurately per resource.

### Avoid Confusing URL Scope with Verified Scope

A request like `GET /tenants/A/projects/P-10/documents/D-17` carries client-chosen IDs. The backend must verify:

1. The caller has a valid membership in tenant A.
2. P-10 actually belongs to tenant A.
3. D-17 actually belongs to P-10 and tenant A.
4. The caller's active assignment applies to **that specific P-10**.
5. The action is permitted by the role and other conditions on D-17 hold.

Swapping `projectId` in the URL must never allow exercising someone else's role.

## 4. Assignment, Activation, and Multiple Concurrent Roles

A subject may be **assigned multiple roles**. For example, Lan holds `project_editor` in P-10 and `project_viewer` in P-20. When working in P-20, the system must not pull `project_editor` from P-10 to permit edits.

Additionally, in some RBAC implementations, **assigned roles** and **session-activated roles** are distinct concepts:

- **Assigned roles:** roles granted to the subject by the system.
- **Active roles:** the subset of roles used in the current session/context, if the system supports role activation.
- **Effective permissions:** permissions still in force after evaluating scope, active roles, deny rules, and resource/context conditions.

For instance, a specialist holds both `requester` and `approver` for operational reasons. A system may require choosing a working context or prohibit using conflicting roles in the same transaction. **Not every framework supports role activation**; if the product lacks it, do not assume roles take effect only after an imaginary activation step.

### Role Hierarchy and Constraint Rules

A system may define `project_owner` inheriting `project_editor` permissions, and `project_editor` inheriting `project_viewer`. That is a policy *role hierarchy*, distinct from **assigning a role** to a user.

```text
Role hierarchy (illustrative):
project_owner  => project_editor permissions + document.share
project_editor => project_viewer permissions + document.update
project_viewer => document.read
```

Inheriting permissions **does not skip scope**, deny rules, or SoD. Holding owner in P-10 does not grant owner in P-20 or tenant B.

**Static Separation of Duties (SSoD)** can forbid assigning two conflicting roles simultaneously to a subject. **Dynamic Separation of Duties (DSoD)** may allow holding multiple roles while prohibiting using them simultaneously or across conflicting steps of **the same transaction**.

For example, the creator of a payment request must not simultaneously approve that request; depending on the model, enforce via per-step actor checks rather than banning both roles globally across the system.

## 5. Who Is Permitted to Assign Roles?

**Role assignment is a sensitive action.** Holding `project_owner` or `tenant_admin` does not mean a user can assign any role, to any principal, in any scope.

A role assignment request must undergo its own authorization:

```text
authorize(
  subject = Mai,
  action = "role.assign",
  resource = {
    targetPrincipal: Bình,
    role: "project_viewer",
    scope: "tenant-A / project-P10"
  },
  context = {
    requestedDuration: "7 days",
    approval: "AR-91",
    currentAssignment: ...
  }
) -> ALLOW | DENY
```

Minimum checks typically include:

| Condition | Question to Answer |
| --- | --- |
| **Actor identity** | Who directly submitted the grant request? Is their session valid? |
| **Assignment authority** | Does the actor hold `role.assign` in the exact scope? |
| **Grantable roles** | **Which** roles is the actor allowed to assign to others? |
| **Target principal** | Does the recipient exist, remain active, and belong to the right tenant? |
| **Scope** | Is the project/tenant within the actor's management scope? |
| **Self-assignment** | Is the actor prohibited from elevating their own role? |
| **SoD / approval** | Do sensitive roles require independent approval? |
| **Time bound** | Does the duration follow policy, avoiding unnecessary permanent grants? |
| **State/version** | Were the assignment or approval modified concurrently during processing? |

A manager of P-10 may be permitted to grant `project_viewer` and `project_editor` in P-10, yet **not** grant `project_owner` to themselves, assign roles in P-20, or create `tenant_admin`.

### Usage Permissions Differ from Assignment Permissions

Distinguish:

- `document.update`: actor **may edit documents** within scope.
- `role.assign`: actor **may assign roles** to others within scope.
- `role.revoke`: actor **may revoke roles** within scope.
- `role.definition.update`: actor **may modify permissions forming a role**; usually more sensitive than assigning an already-defined role.

If someone with `document.update` can freely alter the user-role table, they can elevate their own privileges. This is **privilege escalation** on the authorization administration path itself.

## 6. TypeScript Example: Evaluating Assigned Roles on Resource Access

Consider a multi-tenant document application. Each binding links **principal–role–tenant–project** with time bounds and status. The code below illustrates a **server-side PDP**, not a replacement for token authentication or trusted data loading.

```ts
type Action = "document.read" | "document.update" | "document.share";
type Role = "project_viewer" | "project_editor" | "project_owner";

type Membership = {
  userId: string;
  tenantId: string;
  active: boolean;
};

type RoleBinding = {
  principalId: string;
  tenantId: string;
  projectId: string;
  role: Role;
  status: "active" | "revoked";
  validFromMs: number;
  expiresAtMs: number | null;
};

type DocumentResource = {
  id: string;
  tenantId: string;
  projectId: string;
  state: "draft" | "locked";
  classification: "internal" | "restricted";
};

type Decision = { effect: "ALLOW" | "DENY"; reason: string };

const rolePermissions: Record<Role, ReadonlySet<Action>> = {
  project_viewer: new Set(["document.read"]),
  project_editor: new Set(["document.read", "document.update"]),
  project_owner: new Set([
    "document.read", "document.update", "document.share",
  ]),
};

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}

function authorizeDocument(input: {
  member: Membership | null;
  bindings: readonly RoleBinding[];
  document: DocumentResource | null;
  action: Action;
  nowMs: number;
  objectAccessVerified: boolean;
}): Decision {
  const { member, bindings, document, action, nowMs,
    objectAccessVerified } = input;

  if (!member || !member.active || !document) {
    return deny("MEMBERSHIP_OR_RESOURCE_INVALID");
  }
  if (member.tenantId !== document.tenantId) {
    return deny("TENANT_MISMATCH");
  }
  // Assumes policy requires additional document-level authorization.
  if (!objectAccessVerified) return deny("OBJECT_ACCESS_DENIED");

  const hasRolePermission = bindings.some((binding) =>
    binding.principalId === member.userId &&
    binding.tenantId === document.tenantId &&
    binding.projectId === document.projectId &&
    binding.status === "active" &&
    Number.isSafeInteger(binding.validFromMs) &&
    binding.validFromMs <= nowMs &&
    (binding.expiresAtMs === null ||
      (Number.isSafeInteger(binding.expiresAtMs) &&
       nowMs < binding.expiresAtMs)) &&
    rolePermissions[binding.role]?.has(action) === true
  );

  if (!hasRolePermission) return deny("ROLE_NOT_ASSIGNED_FOR_SCOPE");

  if (action === "document.update" && document.state !== "draft") {
    return deny("DOCUMENT_NOT_EDITABLE");
  }
  if (action === "document.share" &&
      document.classification === "restricted") {
    return deny("SHARE_RESTRICTED");
  }
  return { effect: "ALLOW", reason: "ROLE_AND_SCOPE_VALID" };
}
```

Key highlights:

1. Binding data is loaded on the server; the client cannot pass `role=project_owner` and expect the server to trust it.
2. Bindings must match the resource's **principal, tenant, and project**.
3. Roles that are `revoked`, not yet effective, or expired confer no access.
4. **Same role in a different project** grants no cross-scope access.
5. Even when a role allows the action, ABAC checks on state and classification still apply.
6. `objectAccessVerified` is the result of a trusted object-level check (e.g., ACL/ownership), **not a client-supplied boolean flag**.

In this example, if business rules define that a project role covers all unrestricted documents, design the corresponding object-level policy; never omit the check simply because the illustrative code uses a flag.

In production code, HTTP actions must pass runtime mapping and validation before becoming an `Action`; TypeScript types **do not block clients from sending unexpected actions**.

## 7. TypeScript Example: Controlling the Role Assignment Action

Suppose a `project_owner` may grant only `project_viewer` or `project_editor` in a project they manage, for at most seven days, and may not self-assign roles. `project_owner` and higher admin roles require a separate workflow with independent approval.

```ts
type AssignableRole = "project_viewer" | "project_editor";

type Project = {
  id: string;
  tenantId: string;
  active: boolean;
};

type AssignmentRequest = {
  targetUserId: string;
  role: AssignableRole;
  expiresAtMs: number;
};

const MAX_ASSIGNMENT_MS = 7 * 24 * 60 * 60 * 1000;

function authorizeRoleAssignment(input: {
  actor: Membership | null;
  target: Membership | null;
  project: Project | null;
  actorBindings: readonly RoleBinding[];
  request: AssignmentRequest;
  nowMs: number;
}): Decision {
  const { actor, target, project, actorBindings,
    request, nowMs } = input;

  if (!actor || !actor.active || !target || !target.active ||
      !project || !project.active) {
    return deny("MEMBERSHIP_OR_PROJECT_INVALID");
  }
  if (actor.tenantId !== project.tenantId ||
      target.tenantId !== project.tenantId ||
      target.userId !== request.targetUserId) {
    return deny("TARGET_OR_TENANT_MISMATCH");
  }

  if (actor.userId === target.userId) {
    return deny("SELF_ASSIGNMENT_FORBIDDEN");
  }

  // Runtime check even though request.role has a narrowed type.
  if (request.role !== "project_viewer" &&
      request.role !== "project_editor") {
    return deny("ROLE_NOT_GRANTABLE");
  }

  if (!Number.isSafeInteger(nowMs) ||
      !Number.isSafeInteger(request.expiresAtMs) ||
      request.expiresAtMs <= nowMs ||
      request.expiresAtMs - nowMs > MAX_ASSIGNMENT_MS) {
    return deny("INVALID_EXPIRY");
  }

  // Management authority assigned specifically for P-10 permits granting in P-10.
  const canManageProject = actorBindings.some((binding) =>
    binding.principalId === actor.userId &&
    binding.tenantId === project.tenantId &&
    binding.projectId === project.id &&
    binding.role === "project_owner" &&
    binding.status === "active" &&
    binding.validFromMs <= nowMs &&
    (binding.expiresAtMs === null ||
      nowMs < binding.expiresAtMs)
  );

  if (!canManageProject) return deny("ACTOR_CANNOT_ASSIGN_ROLE");
  return { effect: "ALLOW", reason: "ASSIGNMENT_POLICY_MATCHED" };
}
```

**This is an illustrative policy:** the seven-day limit and strict self-assignment ban are defined by the learning scenario, not universal rules across every system. Real products may grant permanent roles or admin roles through a different approval flow. Never drop default limits solely because a role is named `admin`.

### The Endpoint Must Verify Data and Record Grants Safely

```ts
async function assignProjectRole(request: Request) {
  const principal = await authenticate(request); // 401 when invalid
  if (!principal) return unauthorized();
  const role = parseAssignableRole(request.body.role);
  if (!role) return badRequest(); // Viewer/editor only for this API.
  const targetUserId = parseTargetUserId(request.body.targetUserId);
  if (!targetUserId) return badRequest();

  return db.transaction(async (tx) => {
    // Project data and assignment authority come from the server.
    const project = await tx.projects.findForUpdate(
      request.params.projectId,
    );
    if (!project) return notFound();

    const [actor, target, actorBindings] =
      await loadVerifiedAssignmentContext(tx, {
        actorId: principal.id,
        targetUserId,
        tenantId: project.tenantId,
        projectId: project.id,
      });

    const requested: AssignmentRequest = {
      targetUserId,
      role,
      expiresAtMs: parseExpiryMs(request.body.expiresAt),
    };
    const nowMs = Date.now();
    const decision = authorizeRoleAssignment({
      actor,
      target,
      project,
      actorBindings,
      request: requested,
      nowMs,
    });
    if (decision.effect !== "ALLOW") return forbidden();

    // Prevent duplicates on tenant–project–user–role;
    // requires unique/idempotency constraints in the database.
    const assignment = await tx.roleBindings.createUnique({
      principalId: target!.userId,
      tenantId: project.tenantId,
      projectId: project.id,
      role,
      status: "active",
      validFromMs: nowMs,
      expiresAtMs: requested.expiresAtMs,
      assignedBy: principal.id,
    });

    // Audit + outbox in the same transaction as the assignment.
    await tx.audit.insert({
      actorId: principal.id,
      action: "role.assign",
      targetUserId: target!.userId,
      role,
      tenantId: project.tenantId,
      projectId: project.id,
      assignmentId: assignment.id,
    });
    await tx.outbox.insert({
      kind: "role.assigned",
      assignmentId: assignment.id,
    });
    return created({ assignmentId: assignment.id });
  });
}
```

This is **pseudocode**, not a complete ORM API. `parseAssignableRole`, `parseTargetUserId`, and `parseExpiryMs` perform runtime input validation; `loadVerifiedAssignmentContext` must query trusted membership/role bindings. The database must enforce **no two duplicate active grants** (or appropriate merge semantics) and support idempotent retries.

Authorization evaluation and writes must remain consistent under concurrent updates. If the actor loses `project_owner` or the target is disabled mid-operation, locking only the project row is insufficient. Use transactions, locks/versioning on entitlement data, or re-evaluation matching required consistency guarantees.

**Important:** creating a role assignment must never grant broader permissions than the defined role. Modifying `rolePermissions` is a separate **role definition management** action that typically warrants stricter controls and approval.

## 8. Lifecycle of a Role Assignment

Assigning a role is not fire-and-forget. Its lifecycle may include:

```mermaid
stateDiagram-v2
    [*] --> requested: role assignment requested
    requested --> rejected: denied
    requested --> approved: approved when required
    approved --> active: controlled role grant
    active --> expired: expired
    active --> revoked: revoked
    active --> active: valid review / renewal
    rejected --> [*]
    expired --> [*]
    revoked --> [*]
```

Organizations may auto-provision at onboarding or sync groups from an IdP, so not every role goes through manual human approval. However, **grant source, mapping logic, and scope still require governance and auditing**.

| Stage | Controls Required |
| --- | --- |
| **Onboarding** | Default roles by job function, tenant, and genuinely needed groups |
| **Assignment** | Actor authorized to grant this role in target scope; target still valid |
| **Activation/use** | Verify assignment status, expiration, and context on incoming requests |
| **Role change** | Downgrading/swapping roles leaves no residual privileges from old bindings |
| **Project transfer** | Moving teams/projects triggers review of permissions in the prior scope |
| **Offboarding** | Disable membership, revoke roles, tokens, and related access per policy |
| **Expiration/review** | Temporary roles expire; long-lived roles have an accountable reviewer |
| **Revocation** | Stop access at enforcement points, handle caches and running jobs |
| **Audit** | Record actor, target, role, scope, reason, approval, changes, and outcome |

### Role Assignment from Identity Groups

Systems may sync groups from an Identity Provider (IdP) via provisioning or mapping: "members of Support-P10 → `project_viewer` of P-10."

This is convenient yet adds control points:

- Who may add users to groups, and who may edit group–role mappings?
- Are mappings properly constrained to tenant/project?
- When a user leaves a group, are privileges revoked and caches updated promptly?
- If sync fails, does the system continue honoring stale access past expiry?
- When a user belongs to multiple groups, how are conflicting permissions and SoD handled?

**IdP data does not by itself solve object-level authorization.** A token containing `project_editors` does not prove a user can edit any arbitrary document if the product enforces owner/classification limits.

## 9. Common Security Errors When Assigning Roles

| Error | Consequence | Prevention |
| --- | --- | --- |
| Trusting client-sent `role` or `tenantId` | Role spoofing or cross-tenant bypass | Load scope/role assignments server-side |
| User with read access can call `role.assign` | Self-sharing or elevating others | Separate role-grant permissions from business actions |
| P-10 manager assigns roles in P-20 | Horizontal privilege escalation across resources | Verify actor scope and target project |
| Tenant A admin assigns tenant B roles | Cross-tenant escalation | Match actor, target, and resource tenants |
| Letting users self-grant `project_owner` | Vertical privilege escalation | Grantable-role allowlist, approval, and SoD |
| Single global role column across tenants | Permissions from one tenant bleed into another | Membership/scope-bound bindings |
| Granting roles without expiry for temp work | Standing residual privilege | Expiry/JIT, reviews, and revocation |
| Revoked role persists in cache/token | Continued use of lost privileges | Versioning/invalidation, TTL, re-evaluation |
| Overly broad IdP group-to-role mapping | Adding a group grants unexpected admin rights | Govern mapping administration and test |
| Role hierarchy automatically bypasses Deny | Higher role overrides resource policy | Preserve deny rules, ABAC, and tenant isolation |
| Checking roles only on the frontend | Direct API calls bypass controls | Server-side PEP at every entry point |
| Bulk assignment API checks only first item | Out-of-scope assignments created | Validate every target/scope inside transactions |
| Retries create duplicate grants | Hard to revoke and inaccurate audits | Unique constraints, idempotency |
| Policy service fails yet role is still assigned | Failure turns into privilege | Fail closed, distinguish DENY from evaluation errors |
| Logs contain tokens or secrets | Audit logs become a leak vector | Log only safe metadata, restrict audit access |

## 10. Testing Role Assignments and Post-Assignment Access

A strong test suite covers both **assigning roles** and **exercising roles**. Checking that a dropdown displays the right role or that a row was inserted is insufficient.

Setup:

```text
Tenant A:
  P-10: Mai = project_owner; Lan = project_editor;
        Bình = project_viewer
  P-20: Minh = project_owner; Lan has no role

Tenant B:
  P-30: Hà = project_owner

D-10 belongs to P-10, tenant A
D-20 belongs to P-20, tenant A
D-30 belongs to P-30, tenant B
```

| Case | Request | Expected |
| --- | --- | --- |
| 1 | Mai grants `project_viewer` to eligible user in P-10 | ALLOW if policy holds |
| 2 | Mai grants `project_owner` via viewer/editor-only API | DENY |
| 3 | Mai self-assigns a role in P-10 under self-grant ban | DENY |
| 4 | Mai grants `project_editor` in P-20 | DENY, out of scope |
| 5 | Mai grants any role in P-30 of tenant B | DENY |
| 6 | Regular user without `role.assign` calls role-assign API | DENY |
| 7 | Target not in tenant A or inactive | DENY |
| 8 | Assignment missing expiry, invalid expiry, or > 7 days | DENY per example policy |
| 9 | Lan updates D-10 in P-10, object ACL allows | ALLOW if state is valid |
| 10 | Lan updates D-20 in P-20 | DENY despite editor role in P-10 |
| 11 | Bình updates D-10 | DENY because viewer has only read |
| 12 | Bình reads D-10 without object ACL | DENY per object-level policy |
| 13 | Bình's P-10 role has expired | DENY |
| 14 | Bình's binding revoked while API reads stale cache | Must DENY per committed revocation model |
| 15 | Two concurrent requests assign the same role | No duplicate active assignments created |
| 16 | Mandatory audit/outbox fails in transaction | Assignment is not committed |
| 17 | Group mapping changed from viewer to owner | Requires authority and privilege-diff testing |
| 18 | Background job uses old role after member leaves project | Must not execute beyond active privileges |
| 19 | Actor role valid yet PDP/membership DB times out | Never turn errors into Permit |
| 20 | Assigning conflicting roles under SoD rules | DENY or block activation per policy |

For DENY tests on role assignment, verify **no new assignment row, no outbox success event, and no permission change on subsequent requests**. For role usage tests, inspect returned data, modified records, and REST, GraphQL, export, download, or worker paths performing the same action.

### Auditing Assignments

Example audit event after a successful role assignment:

```json
{
  "eventType": "ROLE_ASSIGNED",
  "actorId": "user-mai",
  "targetPrincipalId": "user-binh",
  "action": "role.assign",
  "role": "project_viewer",
  "tenantId": "tenant-A",
  "scopeType": "project",
  "scopeId": "P-10",
  "assignmentId": "ra-501",
  "expiresAt": "2026-12-05T03:00:00Z",
  "result": "SUCCESS",
  "policyVersion": "rbac-v3",
  "correlationId": "req-811"
}
```

Audit denied attempts as well as assignment revocations/modifications as appropriate. Never **log tokens, passwords, secret keys, or document contents**. Audit data requires its own read authorization; never assume project owners can view all tenant security logs.

## 11. Scenario Exercise

A platform has these rules:

1. `team_lead` of a project may assign only `viewer` or `editor` to employees in **the same tenant and project**.
2. `viewer` has `task.read`; `editor` has `task.read` and `task.update`.
3. `team_lead` cannot self-grant `tenant_admin` and cannot modify roles outside the project scope.
4. Temporary assignments expire in at most 14 days; when a user leaves the project, privileges cease.
5. A `restricted` task requires additional object-level permission even if the user holds `editor`.

Data:

| Person | Role and Scope |
| --- | --- |
| An | `team_lead` in P-1, tenant A |
| Bình | Tenant A employee, member of P-1 |
| Chi | Tenant A employee, belongs to P-2 |
| Dũng | Tenant B employee |

**Determine the outcome:**

| Action | Outcome |
| --- | --- |
| An grants `viewer` to Bình in P-1 for 7 days | **ALLOW**, if all other conditions hold |
| An grants `editor` to Bình in P-1 for 20 days | **DENY**, exceeds 14-day limit |
| An self-grants `tenant_admin` | **DENY**, outside grantable role list |
| An grants `editor` to Chi in P-2 | **DENY**, An does not manage P-2 |
| An grants a role to Dũng in tenant B | **DENY**, wrong tenant |
| Bình, after receiving viewer, reads task T-11 in P-1 | **ALLOW** if task and other conditions hold |
| Bình uses viewer to edit T-11 | **DENY**, lacks `task.update` |
| Bình is promoted to editor yet edits a restricted task without object permission | **DENY**, missing extra condition |
| Bình leaves P-1 and continues calling the task API | **DENY** per membership/revocation policy |

**Open question:** If An goes on vacation and delegates an automated service to add members to P-1, should the service use a global admin account to assign any role?

**Hint:** No. Authenticate the service/actor, verify a delegation grant scoped to P-1, the `role.assign` action, and the grantable role allowlist; enforce time bounds, prevent cross-tenant actions, check SoD, and audit both the actor and the delegator. Never let a service account become a backdoor bypassing role-assignment checks.

## Key Takeaways

**Role assignment** binds one or more roles to a subject **within a defined scope**, whereas **role–permission assignment** defines which permissions each role carries. Every request must still evaluate subject, action, resource, and context; holding a valid role never means accessing every object, every tenant, or every action. Assigning, modifying, and revoking roles are all sensitive operations requiring **server-side authorization**, grantable-role restrictions, scope, expiration, SoD checks, consistency, and auditing. Secure RBAC designs combine role assignments with object-level permissions, ABAC, tenant isolation, and **least privilege / deny by default**.

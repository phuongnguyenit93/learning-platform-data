# Required role for a function — Determining which roles may invoke each function

## Learning objectives

After this lesson, learners will be able to:

1. Explain **function-level authorization** and determine the **role/permission required to execute a business function**; distinguish it from user authentication and per-object authorization.
2. Build a **function → action/permission → role → scope** matrix following the **least privilege** principle, without using broad roles or relying solely on UI checks.
3. Enforce permissions on the server when invoking REST, GraphQL, gRPC, background jobs, or internal services; recognize **Broken Function Level Authorization (BFLA)**.
4. Combine role requirements with **tenant, owner, state, limits, and separation of duties (SoD)**, never treating role as the sole condition for returning Permit.
5. Write illustrative code, controlled queries, and tests proving **zero unauthorized actions** when lacking a valid role, when policy/PIP fails, or when data changes concurrently.

## 1. What does "required role for a function" mean?

A **function** in this lesson is a **business capability exposed by the system**, such as viewing a document, editing content, approving a payment, inviting members, or granting roles. It may be invoked via an HTTP endpoint, GraphQL mutation, gRPC method, command handler, or background task.

The **required role for a function** describes the **set of roles eligible to be granted permission to request executing that function**. This is one part of the authorization decision, **not the entire decision**.

For example, in a multi-tenant SaaS:

- `viewer` is permitted to request `document.read`.
- `editor` is permitted to request `document.read` and `document.update`.
- `approver` is permitted to request `document.read` and `document.approve`.
- `tenant_admin` is permitted to request `membership.invite` and `membership.grantRole` in the administered tenant.

Having the `editor` role in `T-A` **does not automatically grant editing every document**. If a rule only allows editing documents owned by the user and in `draft` state, you must also verify **owner, tenant, and status**. A single user can be an editor in `T-A` and a viewer in `T-B`; those two assignments must never merge into a system-wide role.

### Authentication, function-level, and object-level are three distinct layers

| Layer | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is making the request? | Valid session confirms actor is Minh |
| **Function-level authorization** | Does the actor have permission to request this function? | `editor` role holds the `document.update` permission |
| **Object-level authorization** | Does the actor have permission to perform that action on this object? | Minh is the owner of document `D-1` in the same tenant |
| **Context/ABAC** | Do current business conditions allow it? | Document is still `draft`, step-up passed |
| **Enforcement** | Is the disallowed operation actually blocked? | API skips running UPDATE without a final Permit |

An API can enforce function-level checks properly yet still suffer from **BOLA/IDOR** if it omits object checks. Conversely, a document owner still cannot call `document.delete` if their role lacks delete permission.

### Focus on the business action, not screen names

~~~text
UI: "Document Management"  -> not a sufficiently clear permission.

Actions:
  document.read
  document.updateContent
  document.approve
  document.delete
  document.share
  document.transferOwnership
  document.export

Each action may require its own role, scope, and policy.
~~~

Two routes both using HTTP `POST` can be very different functions. Never decide required roles solely from the HTTP method or whether a button appears in the UI.

## 2. BFLA — When a function is not properly protected

**Broken Function Level Authorization (BFLA)** occurs when an actor can invoke a function beyond their privileges because an API/service **lacks or mis-enforces function-level authorization checks**.

For example, an application exposes:

~~~text
GET    /documents/D-1              -> document.read
PATCH  /documents/D-1              -> document.updateContent
POST   /documents/D-1/approve      -> document.approve
POST   /tenants/T-A/members/invite  -> membership.invite
POST   /tenants/T-A/roles/grant     -> membership.grantRole
~~~

A user with the `viewer` role reaches `POST /documents/D-1/approve` because the server checks only `isAuthenticated`, or because middleware says "any tenant member may access `/documents`." That is a **function-level** flaw: the actor invoked a function their role/permission does not allow.

~~~ts
// WRONG: being logged in does not prove approval permission.
async function approveDocumentVulnerable(request: Request) {
  await requireAuthenticatedActor(request);
  return documentService.approve(request);
}
~~~

### Common attack paths

| Scenario | Primary flaw |
| --- | --- |
| Viewer calls approve API directly | Missing permission check on the function |
| UI hides "Delete" button, server fails to block DELETE | Trusting UI/client controls |
| Admin endpoint protected by URL prefix, matching gRPC skips check | Inconsistent enforcement across entry points |
| User sets `role=admin` in JSON and calls admin function | Trusting self-asserted client permission attributes |
| `editor` role treated as equivalent to `document.share` permission | Assuming a role implies unspecified actions |
| API calls a high-privilege service account for every request | *Confused deputy*: technical privileges substituted for business authorization |
| New endpoint added without policy and defaults to Allow | Violating deny by default |
| Same role name in another tenant, handler skips tenant check | Incorrectly scoped role assignment |

**BFLA and BOLA can occur together.** For instance, an editor allowed to call update can also edit someone else's document because ownership is unchecked. Testing must cover both **function-level** and **object-level**.

## 3. Start with a catalog of functions and permissions

Do not create new roles before knowing **which functions need protection**, what their consequences are, and which permission represents each action.

Suppose an application managing documents, approval workflows, and tenant members has these functions:

| Business function | Canonical permission/action | Roles that may hold permission | Object and extra constraints |
| --- | --- | --- | --- |
| View document | `document.read` | viewer, editor, approver | Matching tenant; visibility/classification policy |
| Edit content | `document.updateContent` | editor | Owner or project grant, draft document |
| Approve document | `document.approve` | approver | Pending, no self-approval, matching tenant |
| Delete document | `document.delete` | dedicated delete role if needed | Retention, legal hold, owner/approval |
| Share document | `document.share` | role delegated share rights | Recipient, grant scope, audit |
| Transfer owner | `document.transferOwnership` | dedicated transfer role | Valid new owner, state, audit |
| Download file | `attachment.download` | role with separate download permission | Permitted file and parent document |
| Export dataset | `report.export` | role permitted to export | Resource set, device/step-up policy |
| Invite member | `membership.invite` | tenant_admin | Administered tenant, valid target address |
| Assign role | `membership.grantRole` | delegated tenant_admin | Grantable roles, matching tenant, SoD |
| Change policy | `policy.publish` | approved policy_admin | Review, version, approval, audit |

This role list is purely an **example product suggestion**. In practice, a role may hold different permissions; the model must be agreed upon by business and security owners. Crucially, **never infer a permission from a role name**—for example, "admin" does not implicitly bypass all constraints.

### Process for defining role requirements for a function

1. **Name the action:** `document.approve` differs from `document.updateContent`.
2. **Describe consequences:** approval alters state and may trigger notifications or payouts.
3. **Identify roles allowed to request:** only `approver` or other delegated roles?
4. **Set scope:** tenant, project, resource, unit, or assignment expiration.
5. **Define extra conditions:** pending state, amount limits, creator distinct from approver, step-up.
6. **Identify enforcement points:** HTTP, GraphQL, command handlers, workers, and repositories.
7. **Define fallback when evidence is insufficient:** no explicit allow ⇒ do not execute.
8. **Design tests:** both allowed role with insufficient resource/context and role lacking permission.

## 4. Role, permission, and assignment are not the same thing

A flexible design typically separates:

~~~mermaid
flowchart LR
    U["User / Subject"] -->|tenant-scoped assignment| R["Role"]
    R -->|mapping| P["Permission"]
    P -->|protects| F["Function/action"]
    O["Resource owner, state, tenant"] --> D["PDP / Policy"]
    C["Context, step-up, limits"] --> D
    U --> D
    F --> D
    D --> E["PEP / Server enforcement"]
~~~

A **role definition** (e.g., `approver`) names a group of responsibilities. A **role-permission mapping** states that the role holds permission `document.approve`. A **role assignment** is the record "Minh holds the approver role in tenant T-A starting..." **Policy** decides precisely when the approve function can execute.

Consequently:

- Having `document.approve` in a role **does not mean** approving every document.
- Being owner of `D-1` **does not mean** holding `document.approve` permission.
- Holding the approver role in `T-A` **does not mean** holding it in `T-B`.
- An assigned role that is **suspended/expired** must not be treated as active.

### Scope and role assignments

~~~text
User Minh:
  tenant T-A: editor
  tenant T-B: viewer

Function document.updateContent on document D-3 in T-B:
  Do not Permit merely because Minh is an editor in T-A.

Function document.read on D-3:
  May Permit if viewer in T-B and resource/context policies pass.
~~~

**The tenant must come from the resource or server-verified business target.** Never use `tenantId` from a JSON body to look up roles, since the client can alter it to trick the PEP.

## 5. Least privilege roles and separation of duties

Some functions have major impact, such as `membership.grantRole`, `document.approve`, and `policy.publish`. They should not automatically reside in `editor` or a `manage_all` wildcard.

### Least privilege

**Least privilege** means granting only the permissions needed for a task. For `editor`, editing content does not automatically include deleting, transferring ownership, inviting members, or exporting.

| Role | Permissions defined in example | Not implicitly included |
| --- | --- | --- |
| `viewer` | `document.read` | update, approve, share, delete |
| `editor` | `document.read`, `document.updateContent` | approve, transferOwnership, role.grant |
| `approver` | `document.read`, `document.approve` | updateContent, role.grant |
| `tenant_admin` | `membership.invite`, `membership.grantRole` | Approving documents, reading restricted data |

A membership-administration role **is not implicitly the owner of every document**. Separate tenant management from business approval.

### Separation of duties (SoD)

For `document.approve`, a policy may require:

~~~text
role grants document.approve
AND document.status == pending
AND document.createdBy != subject.id
AND activeMembership(subject, document.tenantId)
~~~

The condition `createdBy != subject.id` is **dynamic SoD**: a person holds approval permission yet **cannot approve transactions they created**.

**Static SoD** can forbid assigning two conflicting roles at once in the same scope, such as payroll preparer and payroll auditor. Also review the role hierarchy so a child role does not inherit permissions that break SoD.

### Role hierarchy, multi-role, and deny

If `editor` inherits `viewer`, it may gain `document.read`, whereas `approver` does not necessarily inherit `editor`. When a user holds multiple roles, policy must define how effective permissions and deny constraints are computed.

**Never use "user has at least one valid role" to bypass mandatory constraints.** An RBAC Permit must not override a Deny from tenant isolation, SoD, legal hold, or limit policies. The policy-combining algorithm (*deny-overrides, first-applicable*, etc.) must be specified and tested for your engine.

## 6. Execution chain: from route to function-level decision

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as API / PEP
    participant I as Membership PIP
    participant R as Resource DB
    participant D as PDP
    C->>E: POST /documents/D-1/approve
    E->>E: Authenticate actor, map action=document.approve
    E->>R: Load D-1 and true tenant
    R-->>E: tenant, creator, status, version
    E->>I: Load actor roles in document's tenant
    I-->>E: Active role assignments
    E->>D: subject + action + resource + context
    D-->>E: Permit / Deny / NotApplicable / Indeterminate
    alt Final Permit, obligations satisfied
        E->>R: Conditional state update in transaction
        R-->>E: Success or conflict
        E-->>C: Business outcome
    else No valid Permit
        E-->>C: Do not execute function
    end
~~~

### Responsibilities at each step

| Step | Required design |
| --- | --- |
| **Authenticate actor** | Token/session verified; never trust self-asserted request IDs |
| **Map action** | Server determines canonical permission from route/command; never from body |
| **Load resource** | Resolve ID, owner, tenant, status, and limits from a trusted source |
| **Load role assignments** | For the exact tenant/scope and active/expiry status |
| **Evaluate final policy** | RBAC + object-level + context + SoD + explicit deny |
| **Enforce** | Do not execute unless final Permit is trustworthy and obligations pass |
| **Execute** | State/version/tenant/role remain guarded at write time |
| **Audit** | Separate authorization decision from execution outcome |

The permission check must sit **before side effects** such as updating the database, sending webhooks, creating jobs, or issuing signed URLs.

## 7. SQL: role–permission structure and tenant-scoped assignments

Simple schema example for an application with shared role definitions:

~~~sql
CREATE TABLE roles (
    role_id TEXT PRIMARY KEY,
    description TEXT NOT NULL
);

CREATE TABLE permissions (
    permission_id TEXT PRIMARY KEY,
    description TEXT NOT NULL
);

CREATE TABLE role_permissions (
    role_id TEXT NOT NULL REFERENCES roles(role_id),
    permission_id TEXT NOT NULL REFERENCES permissions(permission_id),
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE tenant_memberships (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE tenant_role_assignments (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    role_id TEXT NOT NULL REFERENCES roles(role_id),
    expires_at TIMESTAMP NULL,
    PRIMARY KEY (user_id, tenant_id, role_id),
    FOREIGN KEY (user_id, tenant_id)
        REFERENCES tenant_memberships(user_id, tenant_id)
);
~~~

This schema is an **illustrative model**, omitting constraints for per-tenant custom roles, grant/revoke history, auditing, and transactions. Modifying `role_permissions` and `tenant_role_assignments` must go through a dedicated permission-administration policy; a user must never directly insert a row granting themselves `tenant_admin`.

### Checking role eligibility for a function

~~~sql
SELECT 1
FROM tenant_memberships AS m
JOIN tenant_role_assignments AS a
  ON a.user_id = m.user_id
 AND a.tenant_id = m.tenant_id
JOIN role_permissions AS rp
  ON rp.role_id = a.role_id
WHERE m.user_id = :authenticated_actor_id
  AND m.tenant_id = :verified_resource_tenant_id
  AND m.status = 'active'
  AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
  AND rp.permission_id = :canonical_permission_id
LIMIT 1;
~~~

A returned row **only proves role-level permission within the tenant**. For `document.approve`, you must still verify pending status, creator, SoD rules, and the real resource. For `membership.grantRole`, you must check assignable roles, target member, and delegation scope.

### Why not use global roles?

~~~sql
-- WRONG SCOPE if asking only whether the user holds the role in any tenant:
SELECT 1
FROM tenant_role_assignments
WHERE user_id = :actor_id
  AND role_id = 'approver';
~~~

This query can return true because the user is an approver in `T-A` while the resource belongs to `T-B`. You must bind to the **resource-verified tenant** and active membership/permission.

## 8. TypeScript: mapping functions to actions and checking RBAC

The code below illustrates **a simple server-side policy**. Roles are defined globally, while assignments are tenant-bound; update/approve rights also depend on object attributes.

~~~ts
type Role = "viewer" | "editor" | "approver" | "tenant_admin";

type FunctionAction =
  | "document.read"
  | "document.updateContent"
  | "document.approve"
  | "membership.invite"
  | "membership.grantRole";

type Subject = { id: string; authenticated: boolean };

type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly Role[];
  expiresAtMs: number | null;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  createdBy: string;
  status: "draft" | "pending" | "approved";
  version: number;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

const ROLE_ACTIONS: Readonly<Record<Role, readonly FunctionAction[]>> = {
  viewer: ["document.read"],
  editor: ["document.read", "document.updateContent"],
  approver: ["document.read", "document.approve"],
  tenant_admin: ["membership.invite", "membership.grantRole"]
};

function roleHasFunctionPermission(
  membership: Membership,
  action: FunctionAction
): boolean {
  return membership.roles.some(role =>
    ROLE_ACTIONS[role]?.includes(action) === true
  );
}

function isActiveInTenant(
  actor: Subject,
  membership: Membership | null,
  tenantId: string,
  nowMs: number
): membership is Membership {
  return actor.authenticated &&
    membership !== null &&
    membership.userId === actor.id &&
    membership.tenantId === tenantId &&
    membership.status === "active" &&
    (membership.expiresAtMs === null ||
      membership.expiresAtMs > nowMs);
}

function decideDocumentFunction(input: {
  actor: Subject;
  action: string;
  document: Document;
  membership: Membership | null;
  nowMs: number;
}): Decision {
  const { actor, action, document, membership, nowMs } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!isActiveInTenant(actor, membership, document.tenantId, nowMs)) {
    return deny("INVALID_TENANT_MEMBERSHIP");
  }

  // Only permit actions supported by the document function.
  if (action !== "document.read" &&
      action !== "document.updateContent" &&
      action !== "document.approve") {
    return deny("UNSUPPORTED_FUNCTION");
  }

  if (!roleHasFunctionPermission(membership, action)) {
    return deny("MISSING_FUNCTION_PERMISSION");
  }

  // Example normal-content read rule; systems with restricted data
  // must add classification/field-level constraints.
  if (action === "document.read") {
    return { effect: "Permit", ruleId: "read-in-tenant.v1" };
  }

  if (action === "document.updateContent") {
    if (document.ownerId !== actor.id) {
      return deny("NOT_DOCUMENT_OWNER");
    }
    if (document.status !== "draft") {
      return deny("NOT_DRAFT");
    }
    return { effect: "Permit", ruleId: "editor-update-owned-draft.v1" };
  }

  if (action === "document.approve") {
    if (document.status !== "pending") {
      return deny("NOT_PENDING");
    }
    if (document.createdBy === actor.id) {
      return deny("SELF_APPROVAL_FORBIDDEN");
    }
    return { effect: "Permit", ruleId: "approver-not-creator.v1" };
  }

  return deny("NO_EXPLICIT_ALLOW");
}
~~~

**Limitations of this example:** roles and documents must be loaded from trusted sources and runtime-validated; TypeScript does not verify token signatures or JSON integrity. Never use a `roles` field sent by the browser. The illustrative read rule assumes every document in the example can be read if the actor holds permission; when restricted/field-level data exists, add those checks prior to Permit.

### Do not read action/role from the body to grant access

~~~json
{
  "documentId": "D-1",
  "action": "document.read",
  "role": "tenant_admin",
  "status": "pending"
}
~~~

This body can be tampered with. The server must fix the action as `document.approve` from the `POST /documents/:id/approve` route, obtain the actor from authentication, the document from the repository, and roles from membership/PIP. Request fields are merely **data to validate**, not proof of authorization.

## 9. Server-side handler for the document-approval function

An approval function can change state, emit notifications, or trigger downstream workflows. UI role checks are insufficient; the server handler must enforce the final policy:

~~~ts
async function approveDocument(request: Request, documentId: string) {
  // auth/db/audit/response are illustrative APIs.
  const actor = await requireAuthenticatedSubject(request);

  let doc: Document | null;
  let membership: Membership | null;
  try {
    doc = await db.findDocument(documentId);
    if (!doc) return notFound();
    membership = await db.findTenantMembershipWithRoles(
      actor.id, doc.tenantId
    );
  } catch {
    // PIP or DB failure does not mean Permit.
    return serviceUnavailable();
  }

  const decision = decideDocumentFunction({
    actor: { id: actor.id, authenticated: true },
    action: "document.approve",
    document: doc,
    membership,
    nowMs: Date.now()
  });

  if (decision.effect !== "Permit") {
    await auditDeniedFunction(actor.id, "document.approve", doc.id);
    return forbidden();
  }

  // Conditional write + audit + outbox inside transaction when needed.
  try {
    return await db.transaction(async tx => {
      const updated = await tx.approvePendingIfAuthorized({
        documentId: doc.id,
        verifiedTenantId: doc.tenantId,
        actorId: actor.id,
        expectedVersion: doc.version
      });

      if (!updated) return conflict();

      await tx.insertAudit({
        actorId: actor.id,
        action: "document.approve",
        resourceId: doc.id,
        tenantId: doc.tenantId,
        decision: "Permit",
        execution: "Succeeded"
      });
      await tx.insertOutbox({
        eventType: "document.approved",
        documentId: doc.id,
        tenantId: doc.tenantId
      });
      return ok({ id: doc.id, status: updated.status });
    });
  } catch {
    return serviceUnavailable();
  }
}
~~~

This handler is **structured TypeScript pseudocode** and does not run standalone without a repository and framework. `approvePendingIfAuthorized` must protect **tenant, active role/permission, pending status, creator distinct from actor, and version** under your chosen consistency model. Checking in the handler and then issuing an unconditional SQL UPDATE creates **TOCTOU**.

If auditing is a mandatory obligation, ensure it is persisted atomically before commit succeeds or via an equivalent consistency mechanism. If the transaction commits yet the response is lost, you cannot assume from `503` that the function never ran; for critical actions, implement reconciliation and idempotency.

### Illustrative SQL for conditional updates

~~~sql
UPDATE documents AS d
SET status = 'approved',
    version = version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.status = 'pending'
  AND d.created_by <> :authenticated_actor_id
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN tenant_role_assignments AS a
      ON a.user_id = m.user_id AND a.tenant_id = m.tenant_id
    JOIN role_permissions AS rp
      ON rp.role_id = a.role_id
    WHERE m.user_id = :authenticated_actor_id
      AND m.tenant_id = d.tenant_id
      AND m.status = 'active'
      AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
      AND rp.permission_id = 'document.approve'
  )
RETURNING d.id, d.status, d.version;
~~~

If 0 rows are updated, the PEP **must not report that approval succeeded**. This query is illustrative: for concurrent role revocation or external policies, apply appropriate transactions/isolation, locking, or versioning. If limits, step-up, or legal holds also apply, enforce them in policy and at write time under the corresponding consistency model.

## 10. Admin functions: access to a function differs from granting every role

The `membership.grantRole` function is especially sensitive because **it alters other users' permissions**. A `tenant_admin` holding `membership.grantRole` still must not implicitly:

- grant roles in another tenant;
- grant `superadmin` or `policy_admin` roles;
- grant themselves extra privileges beyond their delegation scope;
- grant roles to locked accounts or non-tenant users if disallowed by policy;
- bypass approval steps for sensitive roles.

### Scoped role-granting policy

~~~text
PERMIT membership.grantRole WHEN
  authenticated(actor)
  AND activeTenantAdminAssignment(actor, targetTenant)
  AND roleGrants(actor, targetTenant, membership.grantRole)
  AND targetUser is valid in targetTenant
  AND requestedRole is in grantableRoles(actor, targetTenant)
  AND requestedRole does not violate SoD
  AND approval/step-up satisfied if role is sensitive

OTHERWISE: do not execute.
~~~

**Do not use "admin is a policy-free exception."** If break-glass is needed, define explicit rules for eligible actors, duration, justification, approval, and auditing.

### Blocking role self-escalation

When an API receives JSON:

~~~json
{
  "targetUserId": "user-minh",
  "tenantId": "T-A",
  "roleId": "tenant_admin"
}
~~~

The PEP must take the actor from the session, resolve the tenant and target subject from trusted data, check assignable roles, and call the repository only after Permit. Never trust `roleId` merely because the ID exists in the role catalog: **a role existing** does not mean **the actor is permitted to grant it**.

## 11. Internal functions, service accounts, and background jobs

A service may hold a technical account with broad database read/write access to perform its tasks. That **does not give every user invoking the service equivalent privileges**.

### The confused deputy pattern

~~~text
1. A viewer user calls the "export all documents" API.
2. The API delegates the job to a service account with system-wide database rights.
3. The worker exports every document because it does not preserve the actor's scope.
4. The user receives an unauthorized data file.

Root cause: the worker's technical privilege was used
in place of the requester's authorization.
~~~

Countermeasures:

1. The API checks `report.export` for the actor and tenant/resource scope before accepting the job.
2. The job records actor/effective subject, action, tenant, resource scope, and required policy version.
3. The worker uses policies/database predicates so it processes **only** authorized data.
4. When permissions are revoked or resource states change, apply the defined re-evaluation rules.
5. Download the output file through a separate action (e.g., `export.download`) and verify the downloader.

A Permit for **create export job** does not automatically grant **download** or permission to export every resource afterward.

### GraphQL and gRPC must not bypass

If REST has `requirePermission("document.approve")` middleware while a GraphQL `approveDocument` mutation calls the service directly without policy checks, users can bypass authorization. Enforce at a **shared command/service boundary** or ensure every entry point invokes an equivalent PEP. A gateway can run coarse checks, yet the service must still enforce real object/context constraints and validate internal callers.

### Batch/bulk functions

For `document.bulkApprove`, never reuse a Permit from the first document for the entire batch. Choose between:

| Strategy | Security contract |
| --- | --- |
| **All-or-nothing** | Every element must be permitted and pass object/SoD checks; if any item is invalid, commit nothing |
| **Partial success** | Check each element and commit only valid items; do not leak names/IDs of unreadable objects |

The role requirement for a bulk function is only one layer; **each resource in the set** may still require an individual object-level decision.

## 12. Deny by default and fail closed at the function level

A system must handle decision states explicitly:

| PDP result | Meaning | PEP behavior |
| --- | --- | --- |
| **Permit** | Final policy permits this exact request | May execute after verifying binding, freshness, and obligations |
| **Deny** | Policy actively denies | Do not run function |
| **NotApplicable** | No matching rule/permission | Do not run function without a final Permit |
| **Indeterminate** | Evaluation error/missing data | Do not run, log error |
| **Timeout/invalid response** | No trustworthy result | Do not run; handle temporarily per contract |

Never write logic like:

~~~ts
// WRONG: policy error turns into permission granted.
try {
  return await pdp.check(request);
} catch {
  return true;
}
~~~

A safe PEP must **execute only on a valid Permit**. The decision must match the designed subject, action, resource, tenant, context, and freshness; never use a `document.read` Permit for `document.approve`.

### When a new function is added

If a team adds `document.archive` before adding it to the permission catalog and policies, **default to Deny**. After review, add its ID, role mappings, resource constraints, and tests. Do not automatically inherit `document.updateContent` permission on the premise that "archiving is also an update."

### HTTP responses do not tell the whole security story

| Scenario | Reference response | Real-world observation |
| --- | --- | --- |
| Unauthenticated | `401` | Not executed |
| Missing function permission | `403` | No data mutated |
| Resource existence hidden | `404` | No object information leaked |
| PDP/PIP unavailable | `503` | Not executed without a Permit |
| Permit but version/status changed | `409` | Not committed against preconditions |
| Permit and completed | `200/204` | Accurate result, audit, and side effects |

Codes are illustrative and depend on the API contract. **A test checking only HTTP 403 is insufficient**: the API might have emitted an event or mutated the database before returning the error.

## 13. Testing required roles for each function

### Sample data matrix

- Minh: active `editor` in `T-A`; owner of `D-1`, creator of `D-1`.
- Lan: active `viewer` in `T-A`; owner of `D-2`.
- Hoa: active `approver` in `T-A`; did not create `D-3`.
- Binh: active `approver` in `T-B`.
- An: active `tenant_admin` in `T-A`, delegated to grant only `viewer` and `editor`.
- `D-1`: tenant `T-A`, owner Minh, creator Minh, `draft`.
- `D-2`: tenant `T-A`, owner Lan, creator Lan, `draft`.
- `D-3`: tenant `T-A`, owner Minh, creator Minh, `pending`.
- `D-4`: tenant `T-B`, owner Binh, creator Binh, `pending`.

| Request | Expected outcome | Basis |
| --- | --- | --- |
| Minh updates `D-1` | **Permit** | active editor, owner, draft |
| Lan updates `D-2` | **Deny** | viewer lacks update permission |
| Minh updates `D-2` | **Deny** | right role but not owner |
| Hoa approves `D-3` | **Permit** | active approver, pending, not creator |
| Minh approves `D-3` | **Deny** | editor lacks approve permission |
| Binh approves `D-3` | **Deny** | approver belongs to another tenant |
| Hoa approves `D-1` | **Deny** | draft document, not pending |
| Minh also gets approver and self-approves `D-3` | **Deny** | dynamic SoD blocks creator self-approval |
| An invites member in `T-A` | **May Permit** | right action/role; still check target and invite policy |
| An assigns `viewer` role in `T-A` | **May Permit** | role in grantable list |
| An assigns `policy_admin` role | **Deny** | outside delegation scope |
| An assigns role in `T-B` | **Deny** | invalid tenant scope |
| Viewer calls admin API directly by URL | **Deny** | missing function-level permission |
| PDP times out during approve | **Do not execute** | fail closed |
| Permit approve, document changes state before commit | **Do not commit** | conditional update/TOCTOU |

### TypeScript unit tests with `node:test`

This test snippet assumes the types and `decideDocumentFunction` from section 8 are properly imported:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const now = 100_000;
const actor: Subject = { id: "hoa", authenticated: true };
const approver: Membership = {
  userId: "hoa",
  tenantId: "T-A",
  status: "active",
  roles: ["approver"],
  expiresAtMs: null
};
const pendingDoc: Document = {
  id: "D-3",
  tenantId: "T-A",
  ownerId: "minh",
  createdBy: "minh",
  status: "pending",
  version: 1
};

function evaluate(
  action: string,
  overrides: {
    document?: Document;
    membership?: Membership | null;
    actor?: Subject;
  } = {}
) {
  return decideDocumentFunction({
    actor: overrides.actor ?? actor,
    action,
    document: overrides.document ?? pendingDoc,
    membership: overrides.membership === undefined
      ? approver : overrides.membership,
    nowMs: now
  }).effect;
}

test("active approver can call approve function under valid conditions", () => {
  assert.equal(evaluate("document.approve"), "Permit");
});

test("viewer cannot call approve function", () => {
  assert.equal(evaluate("document.approve", {
    membership: { ...approver, roles: ["viewer"] }
  }), "Deny");
});

test("approver from another tenant is not authorized", () => {
  assert.equal(evaluate("document.approve", {
    membership: { ...approver, tenantId: "T-B" }
  }), "Deny");
});

test("already approved or creator self-approval both Deny", () => {
  assert.equal(evaluate("document.approve", {
    document: { ...pendingDoc, status: "approved" }
  }), "Deny");
  assert.equal(evaluate("document.approve", {
    document: { ...pendingDoc, createdBy: "hoa" }
  }), "Deny");
});

test("suspended/expired role assignment has no effect", () => {
  assert.equal(evaluate("document.approve", {
    membership: { ...approver, status: "suspended" }
  }), "Deny");
  assert.equal(evaluate("document.approve", {
    membership: { ...approver, expiresAtMs: now - 1 }
  }), "Deny");
});

test("newly undefined action must Deny", () => {
  assert.equal(evaluate("document.archive"), "Deny");
  assert.equal(evaluate("membership.grantRole"), "Deny");
});
~~~

Unit tests verify the **decision function**, not that the server/service invokes the PEP properly, transactions are safe, or side effects are absent. Add integration tests covering database, queues, APIs, and logs.

### Integration and fault-injection testing

| Test scenario | What to verify beyond HTTP status |
| --- | --- |
| Viewer calls POST approve | Status unchanged, no events, no "Succeeded" audit |
| User swaps URL to another tenant | Resource unchanged and no metadata leaked |
| Caller edits body `role=approver` | Client role value ignored |
| REST checks role while GraphQL/gRPC lacks check | Every entry point blocks identically |
| Membership/PDP timeout | No speculative data used, zero side effects |
| Role revoked between check and commit | Revocation policy and consistent write conditions enforced |
| Document transitions state between check and commit | Conditional update affects 0 rows, zero events |
| Bulk includes out-of-scope document | Unauthorized items not committed |
| Worker runs with broad technical credentials | Never exports/acts outside actor scope |
| Cached Permit from read used for approve | Scope mismatch, does not execute |

Negative tests are especially critical when **adding a new function**, altering role–permission mappings, or updating the role hierarchy.

## 14. Auditing, monitoring, and managing function-level policies

Auditing should record not merely "allowed or not," but **which function**, why the role had/lacked permission, which tenant owned the scope, and whether execution succeeded.

~~~json
{
  "event": "authorization.function_check",
  "requestId": "req-401",
  "actorId": "user-minh",
  "action": "document.approve",
  "resourceId": "D-3",
  "tenantId": "T-A",
  "policyId": "document-approve.v2",
  "decision": "Deny",
  "reasonCode": "MISSING_FUNCTION_PERMISSION",
  "executionOutcome": "NotExecuted",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

This is an illustrative record. With delegation or impersonation, record both the **real actor** and the **effective subject** along with delegation scope. Never expose internal reason codes or unauthorized resource existence in public responses, and never log tokens, secrets, or unnecessary sensitive data.

Useful metrics:

- Deny rate by **action/function** and tenant, surfacing anomalous admin calls.
- Frequency of unrecognized/unpolicied actions.
- Count of expired, suspended, or revoked role assignments.
- PDP/PIP error rates, decision latency, and scope-mismatch counts.
- Decision diffs between previous and new policy versions.
- **Count of side effects executed without a valid Permit must equal 0**.

### Changes to functions or role mappings must be reviewed

Governance process:

1. A new permission receives an ID, business description, sensitivity tier, and accountable owner.
2. Select which roles may request the action; admin roles do not inherit new permissions automatically.
3. Define tenant/object/context/SoD rules and related obligations.
4. Release policies via review, versioning, testing, and staged rollout if needed.
5. Manage permission caches and tokens; revocation rules must fit.
6. After deprecation, verify that REST, workers, gRPC, and GraphQL no longer rely unintentionally on old permissions.

**Role explosion** signals that roles are mixing too many dimensions like tenant, project, limits, and state. When many functions share logic, keep **stable task-based roles**, assign roles by scope, and use ABAC/ReBAC for resources and context rather than creating roles like `approver_project123_under10m_pending` for every combination.

## 15. Common mistakes and fixes

| Mistake | Consequence | Proper design |
| --- | --- | --- |
| Login suffices to invoke functions | Viewers call admin APIs | Check action-level permissions on server |
| Relying on role names in JSON | Forged approver/admin | Load roles from trusted membership PIP |
| Hiding functions only in the UI | Direct API calls bypass | Enforce at API/service |
| Generic middleware checking only `/documents` path | Approve/delete exposed to viewers | Map every route/command to exact action |
| Role assigned in any tenant | Cross-tenant function access | Bind role assignment to resource tenant |
| Checking `editor` without checking owner | BOLA/IDOR in update function | Combine RBAC with object-level checks |
| Approver approves self-created document | Breaks SoD | Rule `createdBy != actor.id` |
| Granting every function to `admin` | Over-privileged access | Scope role-permissions and grantable roles |
| Allowing unpolicied new actions | Default allow | Explicit allow / deny by default |
| Falling back to Allow on PDP/PIP errors | Fail-open | Do not execute without Permit |
| Worker using DB privileges instead of user rights | Confused deputy | Carry actor/tenant/resource scope in job |
| Checking only before UPDATE | TOCTOU | Transactions, conditional writes |
| Auditing Permit as completed | Hides conflicts or failed side effects | Separate authorization effect from execution outcome |
| Testing only policy unit logic | Misses secondary API bypass paths | Integration/e2e and fault-injection tests |

## 16. Applied exercise: who may call the approval function?

An expense management app has roles `employee`, `manager`, `finance_approver`, and `tenant_admin`. Requirements:

- Employees create expense requests within projects they participate in.
- Managers approve `pending` requests in their own team, **never self-approving**.
- Finance approvers confirm manager-approved expenses within currency-specific limits.
- Tenant admins invite members, but do not automatically gain payment approval rights.
- All actions take effect only in tenants where the actor holds an active membership.

### Tasks

1. List per-function permission IDs instead of using `expense.manage`.
2. Build a minimal role → permission matrix.
3. Define the `expense.managerApprove` policy specifying tenant, team, creator, and status.
4. Explain why `tenant_admin` should not automatically hold `expense.financeApprove`.
5. Propose at least seven test cases (including PIP failure and cross-tenant roles).
6. Describe write-time TOCTOU guards and required audit fields.

### Suggested solution

| Action | Typical role | Extra conditions |
| --- | --- | --- |
| `expense.create` | employee | Valid tenant and project membership |
| `expense.read` | employee, manager, finance_approver | Scoped by owner/team/tenant |
| `expense.submit` | employee | Owner, draft status |
| `expense.managerApprove` | manager | Same team, pending, not creator |
| `expense.financeApprove` | finance_approver | Manager-approved, amount within limit, matching currency |
| `membership.invite` | tenant_admin | Managed tenant and valid recipient |

~~~text
PERMIT expense.managerApprove WHEN
  authenticated(subject)
  AND activeMembership(subject, expense.tenantId)
  AND roleGrants(subject, expense.tenantId, expense.managerApprove)
  AND managesTeam(subject, expense.teamId)
  AND expense.status == pending
  AND expense.createdBy != subject.id

OTHERWISE: do not execute.
~~~

Tests should cover: right-team manager; employee lacking permission; manager from another team; manager self-approving; cross-tenant manager; already approved state; suspended membership; PDP/PIP timeout; creator or status changing mid-flight; finance approver lacking `managerApprove` unless explicitly granted.

At write time, guard ID, tenant, status, creator, team/relationship, and version via consistent transaction/conditional checks. Audit records must capture actor, action, resource, tenant, policy/permission, and **decision separate from execution outcome**.

## 17. Implementation checklist for function roles

- [ ] Every business function has a clear action/permission ID; avoid vague `manage_all`.
- [ ] Role–permission matrix reviewed by business and security owners.
- [ ] Role assignments have tenant scope and active/expiry status; roles are never global by default.
- [ ] Authentication, function-level, object-level, and context/ABAC are cleanly separated.
- [ ] Sensitive functions (approve, delete, role.grant, export, policy.publish) have dedicated permissions.
- [ ] Never use function names or client-supplied permissions/roles as proof of authorization.
- [ ] Server-side PEPs or shared service boundaries cover REST, GraphQL, gRPC, CLI, and workers.
- [ ] Holding the right role never bypasses owner, tenant, status, limits, or SoD.
- [ ] Missing explicit allow, PDP/PIP errors, expired roles, or out-of-scope responses **do not execute**.
- [ ] Writes enforce transactions/conditional updates and prevent TOCTOU.
- [ ] Bulk, jobs, exports, and file downloads enforce object scope and permissions at each stage.
- [ ] Assigning/changing roles is itself a policied function; no self-escalation.
- [ ] Test insufficient roles, cross-tenant, cross-object, SoD, failures, and side effects.
- [ ] Audit real actor, effective subject if applicable, action, policy decision, and execution outcome.
- [ ] Adding actions or changing role-permissions includes versioning, diff tests, safe rollout, and rollback.

## 18. Key takeaways

**The required role for a function** is one condition for authorizing a **business action**, not proof that the caller may act on every resource. A solid system **maps functions → permissions explicitly**, scopes role assignments to tenants, checks whether roles are active, and evaluates **object ownership, state, context, and separation of duties**. Every API, GraphQL mutation, gRPC method, and worker must pass through a **server-side PEP**; without a valid final Permit, **deny by default** and do not execute. Testing BFLA must verify not only status codes, but also **data, events, and side effects**: viewers cannot invoke admin functions, editors cannot self-approve, and privileges in one tenant never cross into another.

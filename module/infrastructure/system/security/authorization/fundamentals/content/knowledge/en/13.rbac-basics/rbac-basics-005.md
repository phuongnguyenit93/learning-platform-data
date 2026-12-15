# Composite Role — Composite Roles in RBAC

> **Chapter:** RBAC Fundamentals  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Focus:** Designing **composite roles** to reuse multiple roles/permissions while preserving least privilege, separation of duties, tenant and object scope, and server-side policy control.

A project management application has a `document_editor` role (read and edit project documents) and a `report_viewer` role (view project reports). A project lead usually needs **both permission groups**. Manually duplicating every permission into each new role causes policies to overlap and drift when permissions are added or revoked.

One way to organize this is to define:

~~~text
project_lead (composite role)
  ├── document_editor
  └── report_viewer
~~~

Users with `project_lead` receive **the declared component permissions** within the **valid scope of their assignment**, yet **do not automatically receive** `report.export`, `document.delete`, or permissions in another tenant. This is both the main benefit and the biggest risk of composite roles: a change to a child role can **expand the effective permissions** of many users without editing individual assignments.

In RBAC (*Role-Based Access Control*), the term **composite role** typically refers to **a role composed of other roles** or a **role bundle** for policy reuse. Naming, inheritance rules, and exact semantics **depend on the product or policy engine**; never assume every RBAC system shares the exact same definition of a composite role.

After this lesson, learners will be able to:

- Distinguish a simple role, composite role, role hierarchy, and a user holding multiple role assignments.
- Compute **effective permissions** from composed roles without dropping tenant, project, object, or context checks.
- Understand risks of **permission amplification**, wildcards, inheritance cycles, privilege escalation, and **separation of duties (SoD)**.
- Write illustrative policies in TypeScript/SQL from role resolution to server-side `ALLOW`/`DENY` decisions.
- Design safe workflows to create, modify, assign, revoke, and test composite roles.

## 1. What Is a Composite Role?

A composite role is a **composed role** whose effective permissions derive from one or more component roles. Instead of assigning individual permissions separately, an administrator assigns a single business-level role.

Example:

~~~text
document_viewer   -> document.read
document_editor   -> document.read, document.update
report_viewer     -> report.read
report_exporter   -> report.read, report.export

project_lead      -> document_editor + report_viewer
~~~

In this example:

~~~text
effectivePermissions(project_lead) =
  { document.read, document.update, report.read }
~~~

**`report.export` is absent** because `project_lead` does not include `report_exporter`, and no other policy grants export.

Composite roles are typically represented via a **role → role relationship**. A system may let a composite role carry both **direct permissions** and **included roles**. The goal is reuse, clearer responsibilities, and less duplication in RBAC configuration.

**A composite role is not a mechanism that auto-grants every permission.** A user must have a valid assignment; a role must have clearly defined component relations; and aggregated permissions must still pass object and context checks at the PDP.

### Easily Confused Concepts

| Concept | Example | Key Difference |
|---|---|---|
| **Simple role** | `report_viewer` | Direct permission set |
| **Composite role** | `project_lead` includes `document_editor` and `report_viewer` | One role reuses multiple other roles |
| **Multiple role assignments** | User is separately assigned `document_editor` and `report_viewer` | User holds multiple assignments; no composite role necessarily exists |
| **Role hierarchy** | `senior_editor` inherits `editor` | Hierarchical relation that may carry "higher role includes lower role's permissions" semantics |
| **Permission** | `document.update` | Capability to request a specific action |
| **Policy condition** | `ownerId=user.id` and `locked=false` | Condition required for a permission to actually yield ALLOW |

A composite role can be built using an engine's role hierarchy mechanism, yet **role hierarchy is a more general relational model**, not necessarily a product's "role bundle" semantics. When reviewing policies, determine **how the system actually computes permissions** rather than relying solely on role names.

## 2. Representing Composite Roles in the RBAC Model

A basic RBAC model may include:

- `U`: set of subjects (users/services).
- `R`: set of roles.
- `P`: set of permissions (typically binding resource type + action).
- `UA`: user–role assignment relation within a scope.
- `PA`: role–permission assignment relation.
- `RC`: composite-role inclusion relation linking to component roles.

Under the common **permission union** model, potential permissions are:

~~~text
permissions(role) =
  directPermissions(role)
  UNION permissions(each included role)

effectivePermissions(user, scope) =
  UNION permissions(role)
  for each active assignment matching user and scope
~~~

Afterward, the **actual authorization decision** is evaluated by checking the action and conditions:

~~~text
ALLOW(subject, action, resource, context)
  if:
    valid user/session
    AND active membership
    AND resource belongs to permitted tenant/scope
    AND action is in valid effectivePermissions
    AND all mandatory object/ABAC/SoD conditions hold
    AND no blocking rule applies
  otherwise: DENY
~~~

**Key point:** Aggregating permissions is a step for **computing potential permissions**, not the final `ALLOW` decision. For instance, `document.update` is inside the composite role, yet if the owner does not match or the document is locked, the result must still be `DENY`.

### Is Union Mandatory Semantics?

No. Some systems require "must simultaneously hold role A and role B," enforce deny-overrides conditions, or express privileges via complex relational policy engines. Those are **additional policy conditions**, not necessarily simple-union composite roles.

Explicitly document:

- Which permissions do component roles **contribute**?
- Is role inclusion recursive?
- Are restrictions on each role preserved?
- Which combining algorithm merges DENY or SoD rules?
- Does a composite's scope "propagate" down to child roles, and how is it defined?

If an engine adds **permission names** while dropping old constraints attached to child roles, a composite can leak unintended privileges. This is why permissions and policy constraints must be modeled explicitly.

## 3. Running Example: Composite Roles in Multi-Tenant SaaS

A project management platform supports these actions:

~~~text
document.read
document.update
document.delete
report.read
report.export
invoice.submit
invoice.approve
~~~

Roles:

| Role | Direct Permissions | Function |
|---|---|---|
| `document_viewer` | `document.read` | View documents |
| `document_editor` | `document.read`, `document.update` | Edit content under policy conditions |
| `report_viewer` | `report.read` | View reports |
| `report_exporter` | `report.read`, `report.export` | Export report data |
| `invoice_creator` | `invoice.submit` | Submit invoices for approval |
| `invoice_approver` | `invoice.approve` | Approve assigned invoices |
| `project_lead` | No direct permissions | Includes `document_editor` + `report_viewer` |
| `finance_operator` | No direct permissions | Includes `report_exporter` + `invoice_creator` |

Suppose:

~~~text
Tenant t1 / Project p1:
  u17 = project_lead
  u18 = document_viewer
  u19 = invoice_approver

Tenant t1 / Project p2:
  u17 = document_viewer

Tenant t2 / Project p1:
  u17 = report_viewer

Resources:
  doc42: tenant=t1, project=p1, owner=u17, status=draft, locked=false
  doc43: tenant=t1, project=p1, owner=u18, status=draft, locked=false
  doc44: tenant=t1, project=p2, owner=u18, status=draft, locked=false
  rep10: tenant=t1, project=p1, classification=internal
  rep11: tenant=t2, project=p1, classification=internal
~~~

Illustrative outcomes:

| Request | Potential Permission | Final Decision | Reason |
|---|---|---|---|
| `u17` reads `doc42` | Has `document.read` in `project_lead` | `ALLOW` | Same tenant/project, active role |
| `u17` edits `doc42` | Has `document.update` | `ALLOW` | Owner and unlocked draft |
| `u17` edits `doc43` | Has `document.update` | `DENY` | Not the owner |
| `u17` reads `rep10` | Has `report.read` | `ALLOW` | Belongs to project p1 of t1 |
| `u17` exports `rep10` | Lacks `report.export` | `DENY` | Composite does not include exporter |
| `u17` edits `doc44` | `document_viewer` assignment in p2 | `DENY` | No update permission in p2 |
| `u17` reads `rep11` | Has `report_viewer` in t2/p1 | `ALLOW` | Exact scope t2/p1 |
| `u17` edits document in t2/p1 | No `document.update` in t2 | `DENY` | Cannot use t1 permissions in t2 |
| `u17` deletes `doc42` | Lacks `document.delete` | `DENY` | Update does not imply delete |

The table shows that **identical role names do not guarantee permissions everywhere**, and **having a permission is still insufficient** if object/context checks fail.

## 4. How Composite Roles Differ from Role Hierarchies and Multiple Assignments

Consider three ways to let `u17` read reports and edit documents:

~~~text
A. Assign multiple roles separately:
   u17 -> document_editor@t1/p1
   u17 -> report_viewer@t1/p1

B. Use a composite:
   u17 -> project_lead@t1/p1
   project_lead -> document_editor + report_viewer

C. Use a role hierarchy:
   senior_editor -> editor
   senior_editor has higher permissions than editor
~~~

At the current moment, A and B can produce **the same permission set**, yet differ **administratively**:

| Aspect | Two Separate Assignments | Composite Role |
|---|---|---|
| Granting access to a user | Assign each role individually | Assign one composite role |
| Revocation | Revoke each assignment | Revoking the composite can remove permissions coming from the composite |
| Modifying permission sets | Editing a component role affects users assigned that role | Editing a component role also **propagates to referencing composites** |
| Explaining access | Must list the user's assignments | Must expand the chain of component roles |
| Risk | Many assignments are hard to audit | Indirectly inherited privileges are easy to overlook |

Role hierarchies typically reflect **senior/junior role** relations, and an implementation may use that mechanism to build composites. Still, a role named `project_lead` is not automatically organizationally "superior" to every child role; it simply contains **the defined permissions**.

### Revoking a Composite Role Does Not Always Revoke a Permission

If `u17` holds both:

~~~text
project_lead@t1/p1
report_viewer@t1/p1
~~~

and an administrator revokes `project_lead`, `u17` **still retains** `report.read` through the standalone `report_viewer` assignment. The system cannot conclude a permission was revoked merely because one grant source disappeared; it must inspect **all remaining effective permission sources**.

## 5. Composite Scope: Tenant, Project, and Resource

A composite role must carry an explicit **assignment scope**. Example:

~~~text
grant(user=u17, role=project_lead, tenant=t1, project=p1)
~~~

If the role includes `document_editor` and `report_viewer`, inherited permissions must be exercised **within scope t1/p1**, not across every project in t1, and certainly not across tenant t2.

### Scopes by Level

| Scope | Meaning | Does Not Imply |
|---|---|---|
| `tenant=t1, project=p1` | Access to resources in p1 of t1 | Project p2, tenant t2 |
| `tenant=t1, project=null` | Access across tenant t1 **if policy allows tenant scope** | All tenants |
| `resource=doc42` | Object-level grant for doc42 | All documents in the same project |
| `organization-wide` | Use only when the product explicitly designs org-wide scope | Automatic bypass of tenant checks |

Basic matching condition:

~~~text
assignment.subjectId = subject.id
AND assignment.active = true
AND assignment.tenantId = resource.tenantId
AND (
  assignment.projectId IS NULL
  OR assignment.projectId = resource.projectId
)
~~~

Here `projectId=null` means **tenant-wide** *by contract of the illustrative system*. Never assume null means tenant-wide in every system; null might mean unconfigured, in which case you must deny rather than silently broaden permissions.

### Client-Supplied Data Is Not an Authorization Scope

A client may send `tenantId=t1` and `projectId=p1`, yet the server must verify:

- Actual tenant of the resource from the database.
- Actual project of the resource from the database.
- Active assignment scope of the subject.
- Role granted in the right tenant/project.
- ABAC conditions and owner/group relationships.

Using route IDs alone as proof of scope leaves APIs vulnerable to BOLA/IDOR when a caller swaps object IDs.

## 6. Composite Roles and the Least Privilege Principle

Composites make provisioning convenient, but **bundling more roles is not automatically better**.

Example:

~~~text
project_lead:
  document_editor
  report_viewer
~~~

This can fit well because a project lead needs to edit documents and view reports.

However:

~~~text
project_lead:
  document_editor
  report_exporter
  invoice_approver
  tenant_admin
~~~

likely exceeds actual need, especially when child roles carry sensitive permissions like bulk export, approving payouts, or managing users.

**Least privilege** requires:

1. A composite includes **only the roles needed for a defined job**.
2. Each child role contains **only the necessary actions**.
3. Assignment scope is tightly constrained to tenant, project, and resource when needed.
4. Owner/status/locked/approval/MFA conditions still apply after permission union.
5. New permissions are not unintentionally opened to composite roles.
6. Sensitive permissions can use time-bound grants with separate approval instead of inheriting from common composites.

A composite role should be reviewed by its **recursively expanded effective permissions**, not merely the list of component role names.

### Avoid Overly Broad Permissions

If a child role has `document.manage`, the composite may accidentally gain `document.delete`, `document.sharePublic`, or `document.export` as the product evolves. Name business actions explicitly:

~~~text
document.read
document.update
document.delete
document.share
report.read
report.export
~~~

And authorize each action separately. `document.update` does not automatically grant delete or share.

## 7. Role Inclusion Must Form a Controlled Graph

Composite roles can be nested:

~~~mermaid
flowchart TD
    A[portfolio_lead] --> B[project_lead]
    A --> C[report_exporter]
    B --> D[document_editor]
    B --> E[report_viewer]
    D --> F[document.read]
    D --> G[document.update]
    E --> H[report.read]
    C --> I[report.export]
~~~

The role graph must prevent **cycles**:

~~~text
role_A -> role_B
role_B -> role_C
role_C -> role_A   (invalid cycle)
~~~

If a recursive resolver fails to detect cycles, it can loop infinitely or corrupt permission union logic.

Protective rules:

- **DAG:** the role → role graph should be a directed acyclic graph.
- **Visited set:** avoid redundant processing when a role is reachable via multiple paths.
- **Cycle detection:** detect roles currently on the DFS recursion stack.
- **Depth/size limit:** set bounds to prevent overly large graphs or denial of service.
- **Unknown role:** if the system encounters a role unrecognized by the registry, do not grant permissions based on assumptions.
- **Versioned graph:** updating component relations can alter privileges for many subjects; require review, auditing, and rollback.
- **Scope inheritance:** child role relations must never widen the parent role's assignment scope.

In large systems, **transitive closure** can be precomputed for speed. However, the closure must be updated/versioned promptly whenever the role graph changes, otherwise cached permissions go stale.

## 8. Role Conflicts and Separation of Duties (SoD)

Permission union can give a subject **two permissions that must not be combined in the same workflow**.

Financial example:

~~~text
invoice_creator  -> invoice.submit
invoice_approver -> invoice.approve
~~~

If a composite is created:

~~~text
invoice_operator ->
  invoice_creator
  invoice_approver
~~~

a user can both submit and approve their own invoice. That creates a **separation of duties conflict**, even if each child role individually seems reasonable.

Two complementary safeguards exist:

| Type | Condition | Example |
|---|---|---|
| **Static Separation of Duties (SSD)** | Prohibits assigning conflicting roles together or creating a composite with conflicting combinations | Prevent `invoice_creator` and `invoice_approver` from being active together if org policy requires |
| **Dynamic Separation of Duties (DSD)** | Allows holding permissions while prohibiting combined use in a specific task/object | Invoice creator cannot approve **an invoice they created themselves** |

### Example Applying DSD

~~~text
ALLOW invoice.approve if:
  actor belongs to the invoice's tenant
  AND has valid invoice.approve action
  AND invoice.assignedApproverId = actor.id
  AND invoice.creatorId != actor.id
  AND invoice.status = submitted
~~~

The `creatorId != actor.id` check prevents self-approval even if that person holds both permissions. If the organization needs strict SSD, do not rely solely on DSD checks; block **when creating composites, adding child roles, or granting assignments**.

A common mistake is checking SoD only when two roles are assigned directly to a user, while missing **nested roles**. Checks must inspect all roles and permissions derived after composite expansion.

## 9. DENY and ABAC Rules Must Not Be Overridden by Union

Suppose `project_lead` has potential permission `document.update`. A locked document has `locked=true`. If naive code asks only:

~~~ts
const allowed = effectivePermissions.has("document.update");
~~~

and proceeds to update, all business constraints are bypassed.

A safe policy must combine:

~~~text
hasPermission(user, document.update, scope)
AND document.tenantId = scope.tenantId
AND document.ownerId = user.id
AND document.status = draft
AND document.locked = false
AND account.active
AND membership.active
~~~

When an explicit deny policy exists (e.g., prohibiting edits to locked documents), the policy combiner must preserve that constraint. Never let an `ALLOW` from another role override a **hard constraint**.

Some policy engines provide `deny-overrides`, `permit-overrides`, or `first-applicable`. Composite roles do not replace choosing the right combining algorithm; `permit-overrides` is especially dangerous if a child role's permission overrides mandatory deny rules.

**Remember:** Union applies to **potential permissions** in the illustrative model, not an "OR of all final decisions" regardless of DENY/ABAC rules.

## 10. TypeScript: Declaring Composite Roles and Recursive Resolution

The example below uses a **server-managed role registry** without accepting component lists from the client. For readability, the registry sits in code; production systems may load it from an approved policy store with validation and versioning.

~~~ts
type Permission =
  | "document.read"
  | "document.update"
  | "document.delete"
  | "report.read"
  | "report.export"
  | "invoice.submit"
  | "invoice.approve";

type RoleKey =
  | "document_viewer"
  | "document_editor"
  | "report_viewer"
  | "report_exporter"
  | "invoice_creator"
  | "invoice_approver"
  | "project_lead"
  | "finance_operator";

type RoleDefinition = {
  directPermissions: Permission[];
  includes: RoleKey[];
};

const ROLE_DEFINITIONS: Record<RoleKey, RoleDefinition> = {
  document_viewer: {
    directPermissions: ["document.read"],
    includes: []
  },
  document_editor: {
    directPermissions: ["document.read", "document.update"],
    includes: []
  },
  report_viewer: {
    directPermissions: ["report.read"],
    includes: []
  },
  report_exporter: {
    directPermissions: ["report.read", "report.export"],
    includes: []
  },
  invoice_creator: {
    directPermissions: ["invoice.submit"],
    includes: []
  },
  invoice_approver: {
    directPermissions: ["invoice.approve"],
    includes: []
  },
  project_lead: {
    directPermissions: [],
    includes: ["document_editor", "report_viewer"]
  },
  finance_operator: {
    directPermissions: [],
    includes: ["report_exporter", "invoice_creator"]
  }
};

type Expansion =
  | { ok: true; permissions: Set<Permission>; roles: Set<RoleKey> }
  | { ok: false; reason: string };

function expandCompositeRoles(
  roots: RoleKey[],
  maxRoles = 64
): Expansion {
  const visited = new Set<RoleKey>();
  const visiting = new Set<RoleKey>();
  const permissions = new Set<Permission>();

  function visit(role: RoleKey): string | null {
    // Runtime data may not conform to TypeScript types.
    if (!Object.prototype.hasOwnProperty.call(ROLE_DEFINITIONS, role)) {
      return "UNKNOWN_ROLE";
    }
    if (visiting.has(role)) return "ROLE_CYCLE";
    if (visited.has(role)) return null;
    if (visited.size + visiting.size >= maxRoles) {
      return "ROLE_GRAPH_TOO_LARGE";
    }

    const definition = ROLE_DEFINITIONS[role];
    visiting.add(role);

    for (const child of definition.includes) {
      const error = visit(child);
      if (error) return error;
    }

    for (const permission of definition.directPermissions) {
      permissions.add(permission);
    }

    visiting.delete(role);
    visited.add(role);
    return null;
  }

  for (const root of roots) {
    const error = visit(root);
    if (error) return { ok: false, reason: error };
  }

  return { ok: true, permissions, roles: visited };
}
~~~

Meaning:

- `project_lead` expands to `document_editor` and `report_viewer`; derived permissions are `document.read`, `document.update`, `report.read`.
- Child roles can be reused across multiple composites; `visited` prevents duplicate traversal.
- `visiting` detects a role reappearing on the **active recursion path**, indicating a cycle.
- An unknown role or oversized graph returns an error; the caller must **DENY** rather than granting partial permissions computed so far.
- No wildcards or default permissions exist. New actions are not automatically permitted to composites.

### Technical Note

The function above is an **educational code sample**. Production implementations must schema-validate all role definitions at data boundaries, enforce depth bounds before processing, validate permissions, handle concurrent configuration changes, and manage versions. With a database registry, **never read graph edges from arbitrary client-created rows** to grant privileges.

## 11. Resolving Permissions by Assignment and Evaluating Object/Context

Role expansion should use **only assignments belonging to the exact subject and scope**.

~~~ts
type Subject = { id: string; suspended: boolean };

type RoleAssignment = {
  userId: string;
  tenantId: string;
  projectId: string | null; // null = tenant-wide in this example
  role: RoleKey;
  active: boolean;
  expiresAtMs: number | null;
};

type Resource =
  | {
      kind: "document";
      id: string;
      tenantId: string;
      projectId: string;
      ownerId: string;
      status: "draft" | "published";
      locked: boolean;
    }
  | {
      kind: "report";
      id: string;
      tenantId: string;
      projectId: string;
      classification: "internal" | "restricted";
    }
  | {
      kind: "invoice";
      id: string;
      tenantId: string;
      projectId: string;
      creatorId: string;
      assignedApproverId: string | null;
      status: "draft" | "submitted" | "approved";
    };

type Decision = {
  effect: "ALLOW" | "DENY";
  reasonCode: string;
};

const allow = (reasonCode: string): Decision =>
  ({ effect: "ALLOW", reasonCode });
const deny = (reasonCode: string): Decision =>
  ({ effect: "DENY", reasonCode });

function decideAccess(
  subject: Subject,
  assignments: RoleAssignment[],
  action: Permission,
  resource: Resource,
  requestedTenantId: string,
  nowMs: number
): Decision {
  if (subject.suspended) return deny("ACCOUNT_SUSPENDED");
  if (resource.tenantId !== requestedTenantId) {
    return deny("RESOURCE_TENANT_MISMATCH");
  }

  // Repository should supply assignments only from trusted server sources.
  const applicable = assignments.filter(a =>
    a.userId === subject.id &&
    a.tenantId === resource.tenantId &&
    (a.projectId === null || a.projectId === resource.projectId) &&
    a.active &&
    (a.expiresAtMs === null || a.expiresAtMs > nowMs)
  );

  if (applicable.length === 0) return deny("NO_ACTIVE_ROLE");
  const expansion = expandCompositeRoles(applicable.map(a => a.role));
  if (!expansion.ok) return deny("INVALID_ROLE_GRAPH");
  if (!expansion.permissions.has(action)) {
    return deny("PERMISSION_NOT_GRANTED");
  }

  // Permissions inside a composite still require object/ABAC policy.
  if (resource.kind === "document") {
    if (action === "document.read") return allow("DOCUMENT_READ");
    if (action === "document.update") {
      return resource.ownerId === subject.id &&
        resource.status === "draft" &&
        !resource.locked
        ? allow("OWNER_DRAFT_UPDATE") : deny("DOCUMENT_NOT_WRITABLE");
    }
    return deny("ACTION_RESOURCE_MISMATCH");
  }

  if (resource.kind === "report") {
    if (action === "report.read") return allow("REPORT_READ");
    if (action === "report.export") {
      return resource.classification === "internal"
        ? allow("REPORT_EXPORT") : deny("RESTRICTED_REPORT");
    }
    return deny("ACTION_RESOURCE_MISMATCH");
  }

  if (resource.kind === "invoice") {
    if (action === "invoice.submit") {
      return resource.creatorId === subject.id &&
        resource.status === "draft"
        ? allow("CREATOR_SUBMIT") : deny("SUBMIT_NOT_ALLOWED");
    }
    if (action === "invoice.approve") {
      return resource.assignedApproverId === subject.id &&
        resource.creatorId !== subject.id &&
        resource.status === "submitted"
        ? allow("ASSIGNED_APPROVER") : deny("APPROVE_NOT_ALLOWED");
    }
  }

  return deny("ACTION_RESOURCE_MISMATCH");
}
~~~

**Scope and controls in the example:**

1. `subject` is established by authentication.
2. `assignments` are provided only by a trusted repository/membership service, **never from the request body**.
3. `requestedTenantId` from the route is only a request; `resource.tenantId` must be resolved server-side and matched.
4. Assignments carry expiration, tenant/project scope, user, and active status.
5. Permissions are computed from valid roles, then the PDP still evaluates owner/status/lock/classification/SoD.
6. Only actions matching the resource kind can yield ALLOW; invoice privileges do not apply to documents.

In a real project, if the design also requires a **mandatory tenant membership** alongside role assignments, verify membership from a trusted source in a dedicated step or within the same policy. The snippet above uses active assignments as scope evidence; **do not** infer that every application can skip separate membership verification.

### Testing the Composite Across Two Resources

~~~ts
const subject = { id: "u17", suspended: false };

const assigned: RoleAssignment[] = [{
  userId: "u17",
  tenantId: "t1",
  projectId: "p1",
  role: "project_lead",
  active: true,
  expiresAtMs: null
}];

const document = {
  kind: "document" as const,
  id: "doc42",
  tenantId: "t1",
  projectId: "p1",
  ownerId: "u17",
  status: "draft" as const,
  locked: false
};

const report = {
  kind: "report" as const,
  id: "rep10",
  tenantId: "t1",
  projectId: "p1",
  classification: "internal" as const
};

expect(decideAccess(
  subject, assigned, "document.update", document, "t1", Date.now()
).effect).toBe("ALLOW");

expect(decideAccess(
  subject, assigned, "report.read", report, "t1", Date.now()
).effect).toBe("ALLOW");

expect(decideAccess(
  subject, assigned, "report.export", report, "t1", Date.now()
).effect).toBe("DENY");

expect(decideAccess(
  subject, assigned, "document.update",
  { ...document, projectId: "p2" }, "t1", Date.now()
).effect).toBe("DENY");
~~~

**Takeaway:** The exact same composite role can allow an action on one resource yet deny it on another simply due to a different project, owner, state, or data classification.

## 12. Storing Composite Roles and Handling SQL Queries

An illustrative RBAC schema:

~~~text
roles(role_key, role_version, ...)
role_permissions(role_key, action)
role_includes(parent_role_key, child_role_key)
user_role_assignments(user_id, tenant_id, project_id, role_key, active, expires_at)
tenant_memberships(user_id, tenant_id, active)
~~~

- `role_permissions` describes direct actions of each role.
- `role_includes` describes composite → component role edges.
- `user_role_assignments` binds roles to subjects with **tenant/project scope**.
- `tenant_memberships` is the source of tenant membership state when the product model separates membership from role assignments.

### Querying Roles Within Scope

~~~sql
-- $1: userId from authenticated session
-- $2: parsed tenantId
-- $3: resource's actual projectId from DB
SELECT a.role_key
FROM user_role_assignments AS a
JOIN tenant_memberships AS m
  ON m.user_id = a.user_id
 AND m.tenant_id = a.tenant_id
 AND m.active = TRUE
WHERE a.user_id = $1
  AND a.tenant_id = $2
  AND (a.project_id IS NULL OR a.project_id = $3)
  AND a.active = TRUE
  AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP);
~~~

**Note:** This query does not yet expand roles and does not grant ALLOW for an action. It only fetches valid assignments as input for the PIP/PDP.

### Closure Table for Composite Expansion

You can precompute:

~~~text
role_closure(ancestor_role_key, descendant_role_key)
~~~

The closure table must include **self** paths (every role is a descendant of itself), direct child roles, and indirect child roles.

~~~sql
-- $1 = userId, $2 = tenantId, $3 = projectId,
-- $4 = target action, e.g. 'document.update'
SELECT EXISTS (
  SELECT 1
  FROM user_role_assignments AS a
  JOIN tenant_memberships AS m
    ON m.user_id = a.user_id
   AND m.tenant_id = a.tenant_id
   AND m.active = TRUE
  JOIN role_closure AS rc
    ON rc.ancestor_role_key = a.role_key
  JOIN role_permissions AS rp
    ON rp.role_key = rc.descendant_role_key
  WHERE a.user_id = $1
    AND a.tenant_id = $2
    AND (a.project_id IS NULL OR a.project_id = $3)
    AND a.active = TRUE
    AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
    AND rp.action = $4
) AS has_permission;
~~~

`has_permission=true` represents **potential permission**. It does not verify the resource's owner, locked flag, status, classification, or SoD. The PEP/PDP must still enforce those conditions.

**When the role graph changes:** the closure must be updated **atomically or version-consistently** with role definitions to avoid half-old, half-new privileges. Restrict write permissions on `role_includes` and `role_permissions` to prevent unauthorized edge additions granting higher access.

## 13. Protecting Data Writes After the Decision

A common pitfall: the PDP returns `ALLOW` while the document is `draft`, yet before the DB writes, an approval workflow locks the document. That is a **TOCTOU (time of check to time of use)** scenario.

For the example's `document.update` action, the repository can add protection via conditional SQL:

~~~sql
-- $1: validated new content
-- $2: documentId
-- $3: tenantId
-- $4: actorId from authenticated session
UPDATE documents AS d
SET content = $1
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.owner_id = $4
  AND d.status = 'draft'
  AND d.locked = FALSE
  AND EXISTS (
    SELECT 1
    FROM user_role_assignments AS a
    JOIN tenant_memberships AS m
      ON m.user_id = a.user_id
     AND m.tenant_id = a.tenant_id
     AND m.active = TRUE
    JOIN role_closure AS rc
      ON rc.ancestor_role_key = a.role_key
    JOIN role_permissions AS rp
      ON rp.role_key = rc.descendant_role_key
    WHERE a.user_id = $4
      AND a.tenant_id = d.tenant_id
      AND a.active = TRUE
      AND (a.project_id IS NULL OR a.project_id = d.project_id)
      AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
      AND rp.action = 'document.update'
  )
RETURNING d.id;
~~~

This SQL uses parameters and re-checks owner/tenant/project/status/role conditions at write time. Also ensure **the subject remains active** if required (for example, by joining an accounts/user status table). When concurrent transactions alter memberships or roles, choose isolation levels, locking, or synchronization mechanisms suited to immediate revocation requirements; a single conditional query does not solve all concurrency challenges on its own.

**Never** rely on the client having `project_lead` in a token and run an unguarded `UPDATE ... WHERE id = ?` without checking scope and state.

## 14. Managing Composite Roles: Granting, Modifying, Revoking, and Policy Changes

A composite role lives within a **governance lifecycle**, not only inside authorization code.

### 14.1. Creating a Composite

Before creating `project_lead`:

1. Identify the business need and role owner.
2. List component roles and **recursively expanded effective permissions**.
3. Verify no unexpected sensitive permissions and no cycles exist.
4. Check **SoD** and least privilege.
5. Define tenant/project/resource scopes for assignments.
6. Review, approve, version, and test.
7. Only then allow assigning the role.

### 14.2. Adding a Child Role to a Composite

Suppose:

~~~text
project_lead = document_editor + report_viewer
~~~

Later, someone wants to add `report_exporter`. This change **does not edit only one role**; it also grants `report.export` to every user holding `project_lead` in their respective scopes.

Generate a **before/after permission diff**:

~~~text
Before:
  document.read, document.update, report.read

After:
  document.read, document.update, report.read, report.export

Newly granted:
  report.export
~~~

That is a security change requiring review like a new grant. If export access is needed only by a small group, use a dedicated time-bound role/export grant rather than adding it to a widely used composite.

### 14.3. Revoking a Composite

When removing a `project_lead` assignment, recompute effective permissions across all remaining active assignments. Do not assume a permission is gone if the user still holds `report_viewer` or another composite granting that permission.

If the role graph changes, permission/decision caches must be invalidated by version, subject/scope, and relevant attributes. A stale cached `ALLOW` must never extend access beyond the defined revocation policy.

### 14.4. Preventing Privilege Escalation When Editing the Role Graph

Permissions like `role.assign` and `role.definition.update` are usually **more sensitive** than routine data access:

- Someone could add `report_exporter` into `project_lead`, which they already hold.
- Someone could create a new composite containing `tenant_admin` and assign it to themselves.
- Someone could add a child role across tenants or with a broader scope.

**Role administration also requires authorization**: who may create/edit roles, add edges, grant assignments, approve changes, and revoke privileges; are second-person approval or SoD checks required? Allow editing the role graph only through protected PAP/admin APIs, never from arbitrary client payloads.

## 15. Common Vulnerabilities with Composite Roles

| Flaw | Symptom | Prevention |
|---|---|---|
| **Privilege amplification** | Adding a permission to a child role gives every composite that privilege | Effective-permission diff and review before deploy |
| **Tenant scope leakage** | `project_lead@t1` applied to resources in t2 | Tenant-scoped assignments, verify resource tenant |
| **Project scope leakage** | Assignment for p1 used to edit documents in p2 | Enforce resource's actual project |
| **Composite cycle** | A includes B, B includes A | Detect cycles at config time and resolution time |
| **Unvalidated role input** | Client sends an arbitrary composite name and PDP trusts it | Server-sourced registry/assignments; runtime validation |
| **SoD bypass** | Composite contains both creator and approver | Check SoD over closure and per transaction |
| **Wildcard drift** | Child role holds `document.*`, new actions auto-open | Prefer explicit permissions and review wildcards |
| **Deny bypass** | Permission union treated as ALLOW regardless of locked state | Enforce hard constraints and right combining policy |
| **Unsafe admin inheritance** | Tenant admin automatically reads private data or other tenants | Separate admin roles from data roles, constrain scope |
| **Stale effective-permission cache** | Role revoked yet cache still returns ALLOW | Versioning, TTL/invalidation, re-check sensitive actions |
| **Mass assignment** | Client sends `role=admin` or `ownerId` | Never accept authorization facts from request bodies |
| **Broken Object Level Authorization** | Knowing another document ID allows editing it | Check owner/resource/tenant on the server |
| **Hidden transitive grants** | User receives privileges via nested roles unnoticed | Auditing and grant-path explainability tools |
| **Race condition** | Privileges/resource change after PDP evaluation | Conditional writes, transactions, and timely revocation |

### "Explaining Why Access Was Granted" Matters More Than the Composite Name

When auditing why `u17` has `report.read`, you should be able to trace the grant path:

~~~text
u17
  -> assignment project_lead@t1/p1
  -> included role report_viewer
  -> permission report.read
  -> resource rep10 tenant=t1 project=p1
  -> PDP ALLOW because resource/scope are valid
~~~

A decision on `rep11@t2/p1` may come from a **different assignment**. Explaining via **grant paths** pinpoints the exact source to revoke.

## 16. Auditing and Testing Composite Roles

Decision logs must distinguish **where a permission was derived from** and **whether execution succeeded**.

Abbreviated audit example:

~~~json
{
  "timestamp": "2026-11-28T10:00:00Z",
  "requestId": "req-702",
  "actorId": "u17",
  "tenantId": "t1",
  "projectId": "p1",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "doc43",
  "assignedRole": "project_lead",
  "matchedRole": "document_editor",
  "policyVersion": "rbac.v3",
  "effect": "DENY",
  "reasonCode": "NOT_RESOURCE_OWNER",
  "enforcementResult": "BLOCKED"
}
~~~

Logs should record **only necessary data**; omit tokens, passwords, document content, or the entire permission graph unnecessarily. Read access to audit logs must also be governed by tenant and role. If storing grant paths, bound their length and sensitivity.

### Matrix-Based Permission Testing

| Test | Expected Outcome |
|---|---|
| `project_lead` resolves to editor + viewer | Yields `document.read`, `document.update`, `report.read` |
| `project_lead` requests `report.export` | `DENY`, permission absent |
| `project_lead@t1/p1` edits another owner's doc in p1 | `DENY` by object constraint |
| `project_lead@t1/p1` edits doc in p2 | `DENY` by project scope |
| `project_lead@t1/p1` reads report in t2/p1 | `DENY` without matching t2 assignment |
| `project_lead` edits locked doc | `DENY` by ABAC |
| Add child role containing export | New permission detected, reviewed, and tested |
| Configure cycle A → B → A | Rejected before privileges take effect |
| Non-existent child role | No `ALLOW`, safe config error raised |
| `project_lead` grant revoked | Recompute permissions from remaining assignments |
| User holds independent `report_viewer` assignment | Retains `report.read` after `project_lead` is revoked |
| Composite includes creator and approver | Blocked at SSD or DSD accordingly |
| Client sends `role=project_lead` | Does not elevate privileges |
| Expired membership / suspended account | No `ALLOW` |
| Stale cache after role graph edit | Does not extend privileges past policy window |
| New action `document.publish` | `DENY` for composite unless explicitly granted |
| REST/GraphQL/batch/export/worker | Every entry point enforces rights per resource |

**Unit tests** for role expansion should cover simple roles, nested composites, diamond paths, unknown roles, cycles, and size limits. **Integration tests** must exercise the real PEP/PDP, tenant/project queries, and database operations, including cache staleness and post-evaluation state changes.

### Illustrative Test

~~~ts
const expanded = expandCompositeRoles(["project_lead"]);

expect(expanded.ok).toBe(true);
if (expanded.ok) {
  expect(expanded.permissions.has("document.read")).toBe(true);
  expect(expanded.permissions.has("document.update")).toBe(true);
  expect(expanded.permissions.has("report.read")).toBe(true);
  expect(expanded.permissions.has("report.export")).toBe(false);
  expect(expanded.permissions.has("document.delete")).toBe(false);
}
~~~

This test verifies the **potential permission set**. It does **not** prove a specific user may edit `doc42`; to conclude that, the server must verify tenant, project, owner, state, and hard constraints.

## 17. Applied Exercise

Use the system from Section 3. Suppose `project_lead` comprises `document_editor` and `report_viewer`; `document_editor` has `document.read` and `document.update`; `report_viewer` has `report.read`. Document editing requires **owner, draft, unlocked**, in the right tenant and project.

1. `u17` is assigned `project_lead@t1/p1`. What potential permissions does that user hold?
2. May `u17` perform `report.export` on `rep10@t1/p1`?
3. Can `u17` edit `u18`'s `doc43@t1/p1`?
4. Can `u17` edit `doc44@t1/p2` if they only hold `document_viewer` in p2?
5. Can `u17` use `project_lead@t1/p1` to edit a document in t2/p1?
6. An admin adds `report_exporter` to `project_lead`. How do effective permissions change and who needs to review?
7. `u17` holds `project_lead` and an independent `report_viewer` assignment. Does revoking `project_lead` guarantee losing report read access?
8. `invoice_creator` and `invoice_approver` are combined into one composite. What SoD measures apply?
9. The role graph contains A → B → C → A. What must the resolver do?
10. The client sends `role=tenant_admin` in the request body. Can this value grant privileges?
11. The PDP sees `document.update` from a composite, yet the document is locked. What should the decision be?
12. Why does having `report.read` on one report not imply permission to download all tenant reports?

**Answers and Explanations:**

1. `document.read`, `document.update`, and `report.read` within **scope t1/p1**.
2. **No.** The composite lacks the export permission.
3. **No.** Holds potential update permission, yet fails the owner check.
4. **No.** The assignment in p2 only allows reading.
5. **No.** Different tenant; scope t1/p1 does not apply to t2/p1.
6. `report.export` appears for composite holders; requires **effective-permission diff, security/business review, updated tests, and approval** before rollout.
7. **Not necessarily.** The independent assignment can still grant `report.read`.
8. **SSD** can forbid combining the roles, and **DSD** can prevent creators from self-approving invoices; nested role paths must be checked too.
9. Detect the cycle and **fail configuration/evaluation safely**, without infinite loops or granting partial results.
10. **No.** Role assignments come from trusted DB/governance stores, never self-assertion.
11. **DENY.** The hard constraint `locked=false` cannot be overridden by role union.
12. `report.read` and `report.export` are distinct actions, and tenant/project scope, resources, and sensitive data must be checked separately.

### Self-Check Questions

**Is a composite role a union of all final decisions of its child roles?** No. Unioning potential permissions is one common model; the final decision still depends on scope, DENY/ABAC policies, and resource conditions.

**Why must the role graph be checked for cycles?** To prevent infinite recursion and invalid configurations where privileges cannot be reliably determined.

**Can a role granted in tenant A be used automatically in tenant B?** No. There must be a valid assignment in the exact target scope.

**Is revoking a composite sufficient to ensure a permission is revoked?** No. The permission might still come from another role or composite.

**Is editing a child role a security change?** Yes. Dependent composites can immediately gain or lose effective privileges when the role graph changes.

## 18. Checklist for Building Safe Composite Roles

- [ ] Every composite has a clear business purpose and governance owner.
- [ ] Component roles are listed and **effective permissions** are expanded for review.
- [ ] Action names are specific; wildcards and overly broad `manage` permissions are avoided.
- [ ] The role graph has no cycles, unknown roles, or excessive nesting depth.
- [ ] Role assignments bind strictly to subject, tenant, project/resource, and expiration.
- [ ] Roles/assignments are governed server-side without client self-assertion.
- [ ] ABAC conditions, owner, state, lock, and ACL/ReBAC relationships are evaluated after permission union.
- [ ] The role graph and assignments are checked for **SoD**, including indirectly derived rights.
- [ ] Adding child roles or permissions produces a **before/after permission diff**, review, and regression tests.
- [ ] Creating/editing/assigning composites is protected against privilege escalation and self-grant.
- [ ] Server-side PEP/PDP enforces the exact action, resource, tenant, and context; deny by default.
- [ ] Permission and closure caches support versioning/invalidation and handle revocations properly.
- [ ] For writes, the data layer re-verifies critical conditions close to execution time.
- [ ] Auditing explains the grant path and distinguishes decision from enforcement outcome.
- [ ] Tests cover simple roles, composite roles, two tenants, two projects, SoD, cycles, wildcards, new actions, and endpoint bypasses.

**Key Takeaway:** **Composite roles help reuse defined roles/permissions, yet must never expand scope or skip security conditions.** A secure RBAC system computes effective permissions from a **controlled role graph**, respects tenant/project boundaries, enforces least privilege and separation of duties, lets the PDP decide over the **exact subject – action – resource – context**, and enforces via a server-side PEP.

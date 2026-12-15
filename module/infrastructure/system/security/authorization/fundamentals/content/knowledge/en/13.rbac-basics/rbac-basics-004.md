# Role Hierarchy: Role Inheritance in RBAC

## Learning Objectives

In **Role-Based Access Control (RBAC)**, users are assigned to **roles**, and roles are assigned **permissions** (authority to perform actions). As the number of roles grows, many roles share overlapping responsibilities: editors need read permissions, publishers also need read permissions, and content managers may need permissions from both.

A **role hierarchy** expresses that relationship without copying every permission into every role. However, poorly designed inheritance can cause a role to accidentally gain administrative permissions, cross tenant boundaries, or violate separation of duties.

This lesson belongs to the **RBAC Fundamentals** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. We connect role hierarchies to the **subject–action–resource–context** model, distinguish authentication from authorization decisions, combine ABAC/object-level and tenant permissions, and cover server-side enforcement, policy governance, auditing, and testing.

After this lesson, you will be able to:

1. Explain **senior/junior roles**, direct permissions, inherited permissions, and **effective permissions**.
2. Read, design, and validate a role inheritance graph, including multi-branch graphs, multiple inheritance, and cycles.
3. Distinguish **role hierarchy**, **role assignment**, **role activation**, tenant scope, and ABAC constraints.
4. Constrain inheritance according to **least privilege**, preventing privilege escalation and separation-of-duty violations.
5. Build a PDP/PEP example enforcing effective permissions on the server and testing role/policy changes.

## 1. RBAC Recap: Users, Roles, and Permissions

Basic RBAC creates two primary mappings:

- **User Assignment (UA):** which roles are assigned to a user.
- **Permission Assignment (PA):** which permissions are assigned to each role.

A permission must bind to an action and protected resource. In a simple example, a permission may be an action name like `course:read` or `course:publish`; in real systems, it is usually also constrained by resource, tenant, and conditions.

```text
User An ──[UA]──> Role course_editor ──[PA]──> course:update_content
User Bình ─[UA]──> Role course_viewer ──[PA]──> course:read
```

If An needs both to read courses and to edit content, the manual approach is assigning both `course:read` and `course:update_content` to `course_editor`. That works, but when dozens of roles all need `course:read`, duplicated permission lists easily fall out of sync during updates.

**Role hierarchy** allows defining that `course_editor` **inherits** `course_viewer`. The editor role automatically gains read permission without repeating that permission in editor's configuration.

### Three Key Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Direct permissions** | Permissions assigned directly to the role | `course_editor → course:update_content` |
| **Inherited permissions** | Permissions received because the role inherits other roles | `course_editor` receives `course:read` from `course_viewer` |
| **Effective permissions** | Total active direct and inherited permissions | Editor has `course:read` and `course:update_content` |

Effective permissions through a role hierarchy represent **role-level capabilities**. Users must still be authorized on the **right object, tenant, and context** before performing a specific action. Having `course:update_content` in effective permissions does not guarantee permission to edit every course.

## 2. Senior Roles and Junior Roles: Inheritance Direction

A common convention in hierarchical RBAC is:

> A **senior role** inherits the permissions of a **junior role**.

Example:

```text
course_editor (senior)
      │ inherits
      ▼
course_viewer (junior)
      │ owns permission
      ▼
course:read
```

If `course_editor` inherits `course_viewer`:

- Editor gains viewer's read permission.
- Viewer does **not** gain editor's dedicated edit permission.
- When a new permission is added to viewer, editor may automatically inherit that permission.

This can be denoted `editor ≥ viewer`, meaning editor has viewer's permissions under the hierarchical relation. **Inheritance direction must be declared consistently**, because libraries vary in using `parents`, `children`, or diagram arrows. In this lesson, `senior → junior` means **senior inherits junior**.

### Multi-Branch and Multiple Inheritance Example

```mermaid
flowchart TD
    M[course_manager] -->|inherits| E[course_editor]
    M -->|inherits| P[course_publisher]
    E -->|inherits| V[course_viewer]
    P -->|inherits| V
    A[tenant_admin]:::separate
    classDef separate fill:#f5f5f5,stroke:#888,color:#222
```

Roles and direct permissions:

| Role | Directly Assigned Permissions | Junior Roles It Inherits |
| --- | --- | --- |
| `course_viewer` | `course:read` | None |
| `course_editor` | `course:update_content` | `course_viewer` |
| `course_publisher` | `course:publish` | `course_viewer` |
| `course_manager` | `course:archive` | `course_editor`, `course_publisher` |
| `tenant_admin` | `membership:invite`, `membership:assign_limited_role` | None in this example |

Resulting effective permissions:

| Role | Effective Permissions |
| --- | --- |
| `course_viewer` | `course:read` |
| `course_editor` | `course:read`, `course:update_content` |
| `course_publisher` | `course:read`, `course:publish` |
| `course_manager` | `course:read`, `course:update_content`, `course:publish`, `course:archive` |
| `tenant_admin` | `membership:invite`, `membership:assign_limited_role` |

A course may involve multiple people with different roles; permissions in the table only describe **candidate action types**. Actions like `course:publish` must still check that the course is approved and within the scope assigned to the user.

### Common Misconception

**An "admin" role does not have to sit above every other role.** In the example, `tenant_admin` specializes in membership management. It does not automatically inherit `course_manager`, because managing members does not require editing, publishing, or archiving course content.

Similarly, `course_editor` and `course_publisher` are not necessarily superior or inferior to each other: one edits content while the other controls publication. They can be **two incomparable branches** in a partial order.

## 3. A Role Hierarchy Is a Partial Order

Not all roles sit on a single linear ladder like `level 1 < level 2 < level 3`. In hierarchical RBAC, the common structure is a **partial order**: some roles inherit one another while others remain independent.

Conceptually, if `r₁ ≥ r₂` means `r₁` inherits permissions from `r₂`, we expect:

1. **Reflexivity:** a role has its own permissions.
2. **Transitivity:** if A inherits B and B inherits C, then A inherits C.
3. **Antisymmetry:** if A ≥ B and B ≥ A, they are not two valid distinct hierarchical roles; configuration must normalize or reject this.

When storing only **direct inheritance edges**, the structure should be a **directed acyclic graph (DAG)**. You do not need an edge A → C if A → B → C already exists, because transitivity derives it. Still, some systems allow redundant edges if configuration workflows permit them; what matters is graph semantics and integrity.

### Formula for Effective Permissions

Let `DirectPerm(r)` be the set of permissions directly assigned to role `r`, and `Juniors(r)` be the set of junior roles directly inherited by `r`.

```text
EffectivePerm(r)
  = DirectPerm(r)
    ∪ EffectivePerm(junior_1)
    ∪ EffectivePerm(junior_2)
    ∪ ...

Example:
  DirectPerm(course_manager) = {course:archive}
  Juniors(course_manager)    = {course_editor, course_publisher}

  EffectivePerm(course_manager)
    = {course:archive, course:update_content,
       course:publish, course:read}
```

The union `∪` indicates duplicate permissions are counted once. Since both editor and publisher inherit viewer, `course:read` still appears once in the effective set.

**Conditional permissions** such as "edit only drafts in one's own tenant" cannot be explained solely by unioning action strings. The hierarchy determines **which candidate permissions a role holds**, while the PDP/ABAC must still evaluate conditions on the real resource and context.

## 4. Role Inheritance Differs from Role Assignment and Activation

Three distinct operations must be clearly separated.

### 4.1. Role Assignment: Assigning a Role to a Subject

Example:

```text
user-17 is course_manager of tenant A
user-17 is course_viewer of tenant B
```

This is a **tenant-scoped assignment**. The user does not automatically become `course_manager` in B just by holding that role in A.

### 4.2. Role Inheritance: A Role Receives Permissions from Junior Roles

Because `course_manager` inherits `course_editor` and `course_publisher`, the assignment `course_manager@tenant-A` can yield **effective actions** from both branches inside tenant A (still subject to conditional policy).

Role inheritance does not automatically create a new assignment record for the user unless an IAM design chooses to materialize inherited relations. Distinguish **directly assigned roles** from **roles inferred during permission resolution**.

### 4.3. Role Activation: Which Roles Are Active in a Session?

Some RBAC implementations allow a user to hold multiple roles but **activate only a subset** in a session or operation. For instance, a user holds both `course_editor` and `course_publisher`, yet the approval workflow requires separating the roles.

Distinguish:

- **Assigned roles:** roles granted by administration.
- **Available/inherited permissions:** permissions reachable via roles/graph per policy.
- **Active roles:** roles permitted for use in the session/operation if activation is enforced.
- **Authorized action:** final decision on a specific subject–action–resource–context.

Active role and inheritance semantics can vary across frameworks, so verify the exact engine in use. Do not assume users always activate every assigned role or that disabling a UI button deactivates a role.

## 5. Role Hierarchy Should Support Least Privilege, Not Break It

A senior role typically holds more permissions than a junior role. That is useful, yet it is also a **privilege amplification path** if inheritance rules are too broad.

### Good Design

Role `course_editor` inherits `course_viewer`: someone editing content normally needs to read what they edit.

Role `course_publisher` inherits `course_viewer`: someone approving/publishing needs to view content before publishing.

Role `course_manager` inherits both above roles: **only if** a manager's duties genuinely span both editing and publishing, and business processes permit combining those responsibilities.

### Risk-Prone Design

```text
platform_admin
   └── tenant_admin
         └── course_manager
               ├── course_editor
               └── course_publisher
```

Mechanically building this chain can accidentally give tenant administrators read/edit access to all content, or give platform-wide operators access to personal data across every tenant.

**"Higher management rank" does not mean "needs every business permission."** Infrastructure administration, membership management, security policy, content approval, and data access should be authorized by actual responsibility.

### Limiting Wildcards and Catch-All Roles

A role with `course:*` can automatically pick up new actions such as `course:delete_all` when software is upgraded. If senior roles inherit a wildcard role, the blast radius widens further. Prefer an explicitly reviewed action catalog, automated tests for new actions, and default deny when no policy permits an action.

## 6. Distinguishing Hierarchy from Separation of Duties (SoD)

**Separation of Duties (SoD)** prevents one person from accumulating or exercising conflicting permissions within a sensitive workflow.

Example:

- A **proposer** has `policy:propose`.
- An **approver** has `policy:approve`.
- Business rules require that a proposer cannot self-approve their own proposal.

If a `policy_manager` role inherits both `policy_proposer` and `policy_approver`, holders of manager gain both actions. **Hierarchy alone does not enforce SoD constraints.**

There are two common constraint types:

| Type | Meaning | Example |
| --- | --- | --- |
| **Static Separation of Duties (SSD)** | Prevents a subject from being assigned conflicting role combinations | Do not assign both `policy_proposer` and `policy_approver` to the same person |
| **Dynamic Separation of Duties (DSD)** | Multiple roles may be assigned, but conflicting combinations cannot be activated/used in the same context | User cannot activate both proposer and approver roles in the same session/task |

Beyond SSD/DSD, many workflows still need **per-resource relationship constraints**: an approver must not approve **a proposal they created themselves**, even with `policy_approver`. This is an ABAC condition evaluated at action time.

### Constraints Must Account for Inherited Permissions

If role A inherits two conflicting roles, checking only *directly assigned roles* misses the violation. Policy management tools should evaluate the **closure of the role hierarchy** when checking SSD/DSD, assigning new senior roles, and modifying inheritance edges.

Never use hierarchy to bypass independent approval controls. If an emergency requires an exception, design a dedicated approval workflow with scope, expiration, and auditing rather than opening unconditional inheritance.

## 7. Inheriting a Role Does Not Mean Inheriting Access to Every Object

Consider user An holding `course_editor` in tenant A and assigned to `course-42`. Because editor inherits viewer, An may hold `course:read` and `course:update_content`. However, that **does not** allow An to edit any course in A, let alone courses in tenant B.

A decision still requires the full context:

```text
subject  = An, role course_editor in tenant A
action   = course:update_content
resource = course-42 (tenant=A, owner=An, status=draft)
context  = verified tenant, timestamp, assignment scope
```

Example policy:

```text
Permit course:update_content when:
  actor is authenticated
  AND actor has effective permission course:update_content
      from a role in the target tenant
  AND actor.tenantId == course.tenantId
  AND course.status == draft
  AND (course.ownerId == actor.id
       OR actor is assigned to edit the course)
Otherwise: Deny
```

With the same editor role, a resource with another owner or without assignment yields `Deny`. This is the **ABAC/object-relationship** layer complementing RBAC.

### How Do RBAC and ABAC Work Together?

| Question | Answering Component |
| --- | --- |
| Which roles carry candidate permission `course:update_content`? | Role–permission assignments and hierarchy |
| Does the user hold that role in **the course's tenant**? | Tenant-scoped membership/assignment |
| Is the course a draft? | Backend resource attribute |
| Is the user the owner or assigned editor? | Object-level relationship |
| Are MFA or special conditions satisfied? | Context/ABAC if policy requires |
| Is the operation actually blocked when invalid? | Server-side PEP / write point |

**RBAC hierarchy does not replace object-level authorization checks.** If an API only asks `isEditor = true` and allows editing arbitrary `/courses/{id}`, that creates a **Broken Object Level Authorization (BOLA/IDOR)** risk.

## 8. Multi-Tenancy: Preventing Cross-Scope Permission Inheritance

In multi-organization apps, roles typically have a **scope**. A person may hold different roles in each tenant:

```text
user-17:
  tenant-A -> {course_manager}
  tenant-B -> {course_viewer}
  tenant-C -> {}
```

When accessing a course in tenant B, the system **uses only roles assigned in tenant B**. Summing roles across all tenants and applying the largest permission set to every resource is invalid.

### Two Ways to Configure a Hierarchy

**Approach 1: Shared role definitions, tenant-scoped assignments**

The `course_editor` role has the same meaning across all tenants, while users are assigned per tenant:

```text
hierarchy template (global definition):
  course_manager -> course_editor, course_publisher
  course_editor  -> course_viewer

assignment:
  u-17@tenant-A -> course_manager
  u-17@tenant-B -> course_viewer
```

This is convenient for products whose role policies match across organizations. Even with a shared graph, **execution permissions remain scoped to the assignment's tenant**.

**Approach 2: Per-tenant role definitions/hierarchies**

Tenant A has custom roles and its own inheritance rules; tenant B has a different graph. Role keys must include an explicit tenant or namespace to avoid name collisions:

```text
tenant-A:content_lead -> tenant-A:course_editor
tenant-B:content_lead -> tenant-B:course_viewer
```

Verify that graphs and permissions belong to compatible namespaces. Never let tenant A's admin edit tenant B's graph.

### Global Roles Should Be Kept Separate

A `platform_security_admin` with multi-tenant operational duties should not automatically read every student's data in every tenant. Global access is a **separate authorization scope** requiring strict controls, not something inferred from senior tenant roles.

If impersonation or cross-tenant support mechanisms exist, require explicit actions, justification, expiration, audit trails, and least-privilege constraints.

## 9. Graph Governance: Correctness, Cycles, and Changes

### 9.1. Inheritance Cycles Are Misconfigurations

Bad example:

```text
course_editor -> course_viewer
course_viewer -> course_editor
```

This is a **cycle**. An unguarded recursive traversal can loop infinitely. More importantly, the two roles inadvertently exchange all permissions, giving viewers editor access.

Validate the graph whenever creating or modifying a hierarchy:

- A role must not inherit itself via a direct edge.
- There must be no transitive cycles.
- Every referenced role must exist in the right namespace.
- Prohibit cross-tenant edges or edges from tenant roles to global roles unless policy permits.
- New edges must not create SoD conflicts or grant capabilities exceeding the editor's authority.
- Only authorized policy editors may modify the hierarchy.

### 9.2. Diamond Inheritance Is Not an Error

```text
         course_manager
          /          \
 course_editor     course_publisher
          \          /
           course_viewer
```

This is a valid **diamond** shape: manager receives `course:read` along two paths, yet the unioned permission set does not create two distinct permissions. Avoid redundant re-traversal when computing closure.

### 9.3. Changes to a Junior Role Affect All Senior Roles

Adding `course:export_students` to `course_viewer` can simultaneously grant **editor, publisher, and manager** export permissions through inheritance. This is a broader permission change than editing one standalone role.

Before publishing, inspect **the list of impacted senior roles and subjects**, permission sensitivity, and affected tenants. For dangerous permissions, consider placing them on a separate role rather than a shared viewer role.

### 9.4. Adding an Inheritance Edge Can Be a Major Privilege Grant

Adding `tenant_admin -> course_manager` is not a "mere diagram reorganization." It can grant `course:publish`, `course:archive`, and `course:update_content` to every tenant admin.

Therefore, **modifying a hierarchy is an admin action** requiring authorization, review, auditing, and testing—not merely checking whether the user can edit a configuration table.

## 10. Data Model and Version Governance

A relatively simple storage layout uses four entities:

| Table/Concept | Key Fields | Purpose |
| --- | --- | --- |
| `roles` | `role_id`, `scope_kind`, `tenant_id` (if applicable) | Define roles by namespace |
| `role_permissions` | `role_id`, `action`, `resource_kind` | Direct permissions |
| `role_inheritance` | `senior_role_id`, `junior_role_id` | Inheritance edges |
| `user_role_assignments` | `user_id`, `tenant_id`, `role_id`, `valid_from`, `expires_at` | Assign roles by tenant and time window |

This is only a conceptual schema. Many systems also include groups, active role sessions, ACLs, policy conditions, and version metadata.

A conceptual effective-permission calculation:

```text
1. Verify user membership in the resource's tenant.
2. Fetch active assigned roles in that tenant.
3. Compute closure of each assigned role via senior -> junior edges.
4. Union direct permissions of all roles in the closure.
5. Match action against permissions.
6. Evaluate resource/context policy conditions.
7. PEP executes only if the final result is a valid Permit.
```

With large role sets, closures can be precomputed/cached. However, cache keys must bind **tenant, graph version, role assignments, and validity windows**. When policies or grants change, invalidate or re-evaluate before sensitive actions.

### Versioning and Rollback

A single hierarchy edge change can affect thousands of users. Manage:

- Active policy/hierarchy version, draft version, and approval state.
- Diff of **before/after effective permissions** when changing the graph.
- Tests for sensitive permissions and SoD before publishing.
- Distribution mechanisms to PDPs, caches, and instances.
- A rollback path to a verified version, avoiding re-opening privileges revoked due to a security incident.

Never treat "saved the hierarchy edge" as done: verify every enforcement point has received and uses the right graph within the SLA.

## 11. TypeScript: Computing Inherited Permissions Safely

The following example uses a shared role graph for a role catalog. **Assignments remain tenant-scoped on the backend**. The senior → junior structure is declared via `inherits`.

### 11.1. Declaring Roles and Direct Permissions

```ts
type Role =
  | "course_viewer"
  | "course_editor"
  | "course_publisher"
  | "course_manager"
  | "tenant_admin";

type Action =
  | "course:read"
  | "course:update_content"
  | "course:publish"
  | "course:archive"
  | "membership:invite"
  | "membership:assign_limited_role";

const inherits: Record<Role, readonly Role[]> = {
  course_viewer: [],
  course_editor: ["course_viewer"],
  course_publisher: ["course_viewer"],
  course_manager: ["course_editor", "course_publisher"],
  // Admin managing membership does not automatically inherit business permissions.
  tenant_admin: [],
};

const directPermissions: Record<Role, readonly Action[]> = {
  course_viewer: ["course:read"],
  course_editor: ["course:update_content"],
  course_publisher: ["course:publish"],
  course_manager: ["course:archive"],
  tenant_admin: [
    "membership:invite",
    "membership:assign_limited_role",
  ],
};
```

### 11.2. Expanding Role Closure and Detecting Cycles

```ts
function expandRoles(assignedRoles: readonly Role[]): Set<Role> {
  const expanded = new Set<Role>();
  const visiting = new Set<Role>();

  function visit(role: Role): void {
    // Must check for cycles before skipping already-visited roles.
    if (visiting.has(role)) {
      throw new Error("ROLE_HIERARCHY_CYCLE");
    }
    if (expanded.has(role)) return;

    visiting.add(role);
    for (const junior of inherits[role]) {
      visit(junior);
    }
    visiting.delete(role);
    expanded.add(role);
  }

  for (const assigned of assignedRoles) {
    visit(assigned);
  }
  return expanded;
}

function effectiveActions(assignedRoles: readonly Role[]): Set<Action> {
  const actions = new Set<Action>();

  for (const role of expandRoles(assignedRoles)) {
    for (const action of directPermissions[role]) {
      actions.add(action);
    }
  }

  return actions;
}
```

`expandRoles` uses `visiting` to detect cycles and `expanded` to avoid recomputing visited branches. In production, **the graph must be validated when the PAP modifies policy**, not only discovered at request time. When an invalid configuration is detected, the system must not silently skip edges or default-allow; it must fail closed and alert.

Usage example:

```ts
const managerActions = effectiveActions(["course_manager"]);
console.log([...managerActions].sort());
// Expected:
// [
//   "course:archive",
//   "course:publish",
//   "course:read",
//   "course:update_content"
// ]

const adminActions = effectiveActions(["tenant_admin"]);
console.log(adminActions.has("course:publish")); // false
```

**Caution:** `effectiveActions` takes roles **verified from membership in the right tenant**. Passing roles directly from `req.body.roles` or stale JWT claims can be abused.

## 12. From Effective Actions to Decisions on Real Resources

Computing the action set is only the first step. The PDP must evaluate resource, tenant, owner, state, and assignment relationships.

Suppose the learner/instructor has verified attributes:

```ts
type Principal = {
  kind: "authenticated";
  userId: string;
  tenantId: string;
  assignedRoles: readonly Role[];
  assignedCourseIds: ReadonlySet<string>;
};

type Course = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved" | "published" | "archived";
  approvalValid: boolean;
  version: number;
};

type Decision = { effect: "Permit" } | { effect: "Deny" };

function decideCourseAction(
  principal: Principal,
  action: Action,
  course: Course,
): Decision {
  // Never use roles from another tenant.
  if (principal.tenantId !== course.tenantId) {
    return { effect: "Deny" };
  }

  const effective = effectiveActions(principal.assignedRoles);
  if (!effective.has(action)) return { effect: "Deny" };

  const assigned = principal.assignedCourseIds.has(course.id);
  const isOwner = course.ownerId === principal.userId;

  switch (action) {
    case "course:read":
      return {
        effect:
          course.status === "published" || assigned || isOwner
            ? "Permit" : "Deny",
      };

    case "course:update_content":
      return {
        effect:
          course.status === "draft" && (assigned || isOwner)
            ? "Permit" : "Deny",
      };

    case "course:publish":
      return {
        effect:
          course.status === "approved" &&
          course.approvalValid &&
          assigned
            ? "Permit" : "Deny",
      };

    case "course:archive":
      return {
        effect:
          course.status === "published" && assigned
            ? "Permit" : "Deny",
      };

    // Membership actions require policies on membership/tenant,
    // not evaluated against a Course resource.
    default:
      return { effect: "Deny" };
  }
}
```

This function demonstrates **RBAC hierarchy + ABAC + tenant/object scope**. In practice, `assignedCourseIds` should come from a verified relationship source, never from the body. Policies for reading unpublished courses or archiving may vary by product; the conditions in the example are illustrative rules, not universal standards.

**A senior role does not bypass conditions on inherited actions.** For example, `course_manager` inherits `course:publish` from `course_publisher`, yet may still publish only approved courses within assigned scope. Inheritance supplies **candidate permissions**, not exemptions from resource checks.

### Handling an Invalid Graph

For example, `expandRoles` throws if the graph contains a cycle. The PEP must never catch the error and default to allow. When the policy service cannot evaluate access, **fail closed**; for an API, return a service error and audit without executing the action.

Systems supporting `Permit`, `Deny`, `NotApplicable`, or `Indeterminate` need clear combining rules: **anything other than a valid Permit** must not be treated as allowed.

## 13. Server-Side PEP and Write-Point Guards: Don't Check Roles Only Once

Suppose An holds `course_manager` in tenant A and calls the API to publish `course-42`. The server must perform:

1. Authenticate An and verify membership in tenant A.
2. Fetch assigned roles in **tenant A**, without merging roles from tenant B.
3. Compute effective permissions using the active graph.
4. Determine the action from the handler: `course:publish`.
5. Load the course and its approval, status, tenant, and assignment attributes.
6. PDP decides whether `Permit` holds; PEP blocks before writing if not Permit.
7. At write time, re-verify privilege, state, and version invariants using a transaction/guard.
8. Emit `CoursePublished` only after a valid update; audit both decision and outcome.

Abbreviated example:

```ts
async function publishCourse(
  req: RequestContext,
  res: ResponseContext,
) {
  const subject = await principalRepository.loadForTenant(
    req.authenticatedUserId,
    req.trustedTenantContext.tenantId,
  );
  if (!subject) return res.sendStatus(403);

  const course = await courseRepository.findByIdAndTenant(
    req.params.courseId,
    subject.tenantId,
  );
  if (!course) return res.sendStatus(404);

  let decision: Decision;
  try {
    decision = decideCourseAction(subject, "course:publish", course);
  } catch {
    // E.g. graph or PDP error: never fall back to Allow.
    await auditAuthorizationFailure(req, "ROLE_GRAPH_INVALID");
    return res.sendStatus(503);
  }

  if (decision.effect !== "Permit") {
    await auditDenied(req, "course:publish", course.id);
    return res.sendStatus(403);
  }

  // Repository MUST re-verify membership/role hierarchy,
  // tenant, assignment, approval, status, and version at the
  // write transaction (or equivalent consistency mechanism).
  const result = await courseRepository.publishWithGuards({
    actorId: subject.userId,
    tenantId: subject.tenantId,
    courseId: course.id,
    expectedVersion: course.version,
    requiredAction: "course:publish",
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);

  await auditApplied(req, "course:publish", course.id);
  return res.sendStatus(204);
}
```

The interfaces, repositories, and audit helpers are illustrative and require real implementations. A function named `publishWithGuards` **is not safe merely by name**: it must actually enforce active roles, graph version, tenant, assignment, approval, and status at commit time. If a role is revoked or approval canceled after the PDP allows, the operation must not exceed defined freshness rules.

### Preventing TOCTOU Bugs

```text
t0: An holds role course_manager; course-42 is approved.
t1: PDP returns Permit for course:publish.
t2: Admin revokes the role or cancels course-42 approval.
t3: Stale request updates course-42 to published.
```

This is a **time-of-check/time-of-use** flaw if the update at `t3` does not re-check. A simple SQL guard partially constrains it:

```sql
UPDATE courses
SET status = 'published',
    version = version + 1
WHERE id = :course_id
  AND tenant_id = :trusted_tenant_id
  AND status = 'approved'
  AND version = :expected_version;
```

This SQL does not check role, approval, or assignment; the remaining invariants must be enforced within the same consistency mechanism. Check the affected row count and never emit success events if the transaction did not apply.

### Do Not Expose All Data Just Because Effective Permission Includes `read`

The `course:read` permission does not automatically allow viewing every tenant's data, private content, student emails, or personal grades. On list/search APIs, the PEP and query layer must apply row/column constraints rather than checking the role once and returning the entire database.

## 14. Role Hierarchy and Privileged Administrative Operations

Creating or editing hierarchy edges is also an **admin action**:

```text
role_hierarchy:add_edge
role_hierarchy:remove_edge
role_permissions:assign
role_permissions:revoke
role_assignment:grant
role_assignment:revoke
```

A tenant admin may be permitted to assign roles in their tenant yet not permitted to modify the system-wide role hierarchy. Separate **role assignment authority** from **modifying role contents** and **editing inheritance edges**.

Risk examples:

- A user permitted to assign `course_viewer` can edit edges so viewer inherits editor. That user indirectly grants editor rights to every viewer.
- A user permitted to edit roles in tenant A creates an edge to a platform-wide admin role.
- A tenant admin is assigned a senior role able to grant that same senior role to others, causing **self-replicating privileges**.
- Someone directly adds a permission to a junior role so every senior role inherits the ability to export sensitive data.

### Safe Governance Rules

- Only users with appropriate PAP authority may modify the graph or permissions.
- Check **effective permission impact** after adding or removing edges.
- Respect namespaces/tenants, avoiding cross-scope role links.
- Verify SoD constraints and *delegation ceilings*.
- Prevent administrators from manufacturing privileges exceeding their delegated authority.
- Require independent approval/MFA for high-risk changes when policy dictates.
- Audit the actor, modified edges/permissions, affected roles/users, policy version, and outcome.

Granting a senior role to a user can mean granting **many inherited actions**. Therefore, role-assignment APIs must inspect the target role and its effective permissions, not merely check whether the role name appears in an allowlist of strings.

## 15. Auditing, Caching, and Revocation in Hierarchies

### Auditing Effective Roles Explainably

A decision can be recorded as:

```json
{
  "timestamp": "2026-11-28T09:30:00Z",
  "actorId": "user-17",
  "tenantId": "tenant-A",
  "action": "course:publish",
  "resourceType": "course",
  "resourceId": "course-42",
  "assignedRoles": ["course_manager"],
  "matchedRole": "course_publisher",
  "inheritedVia": ["course_manager", "course_publisher"],
  "policyVersion": "rbac-hierarchy-v4",
  "authorizationDecision": "Permit",
  "executionOutcome": "Applied",
  "traceId": "req-abc123"
}
```

This is an illustrative record. In sensitive systems, limit logged fields, control log read access, protect integrity, and avoid logging tokens/secrets. `matchedRole` helps explain why the user held the permission, yet does not replace object/tenant checks or actual outcome auditing.

### Caching Effective Permissions

Computing closure on every request can be costly for large graphs. Caching is allowed, provided cache keys and freshness consider at least:

- Subject's **tenant-scoped role assignments**.
- **Hierarchy graph version** and permission mappings.
- Grant expiration and role revocation events.
- If caching full decisions, also include action, resource, context, and affecting attributes such as owner/status.

When the graph changes, any related cached effective permissions may become stale. A new policy may revoke access while an instance with a stale cache continues returning `Permit`. Design versioning/invalidation, appropriate TTLs, and clear privilege freshness SLAs.

### Revoking at the Right Source

If An is assigned both `course_manager` and `course_publisher`, removing manager **does not mean** An loses publish rights, because the direct publisher assignment remains. Recompute **total effective permissions** across all remaining valid roles.

Similarly, trying to remove `course:publish` from `course_manager` while the permission actually comes from inherited `course_publisher` leaves the permission intact. Edit the source permission or appropriate hierarchy edge, considering impacts on other users.

**Permissions revoked in the PAP are not automatically inactive across every API, job, token, and cache.** Monitor and test actual execution paths.

## 16. Common Vulnerabilities When Using Role Hierarchies

### 16.1. Reversed Inheritance Direction

Configuring `course_viewer` to inherit `course_editor` instead of editor inheriting viewer. Viewers unexpectedly gain update rights. **Fix:** standardize senior/junior direction and review the graph via an effective-permissions matrix.

### 16.2. Treating the Top Role as Omnipotent

Code checks `isAdmin` and allows every action across every tenant. In practice, a membership admin does not implicitly have permission to view grades or download all documents. **Fix:** check specific actions and tenant/object scopes rather than treating hierarchy as a "superuser ladder."

### 16.3. Merging Roles Across Tenants

An is manager in A and viewer in B; code merges roles into one account-wide set and lets An publish a course in B. **Fix:** resolve memberships and roles **within the resource's tenant**.

### 16.4. Skipping ABAC Conditions

Course manager inherits `course:publish`, and the handler lets them publish unapproved courses. **Fix:** inherited permissions satisfy only the RBAC check; the PDP must still check status/approval/assignment.

### 16.5. Cycles or Invalid Role References

Graph `editor → viewer → editor` causes recursion or reverse privilege leakage. **Fix:** validate DAG invariants when PAP saves policies; fail closed if the graph cannot be evaluated.

### 16.6. Breaking SoD with a Senior Role

Manager inherits both proposer and approver roles; a holder proposes and self-approves. **Fix:** evaluate SoD over effective roles, separate duties, and enforce `approver != proposer`.

### 16.7. Modifying a Junior Role Without Impact Analysis

Adding `report:export_all` to viewer gives editor/publisher/manager export access via inheritance. **Fix:** run impact analysis, review permission diffs, and run regression tests before release.

### 16.8. Caching Role Closure Too Long

An inheritance edge is removed or a role is revoked, yet the PDP keeps using a stale closure. **Fix:** versioning, invalidation, and live validity checks for sensitive actions.

### 16.9. UI-Only Protection

The UI hides the archive button from viewers, while `POST /courses/42/archive` checks only whether the user is logged in. **Fix:** server-side PEP evaluates the actual action and resource.

### 16.10. Overprivileged Service Accounts or Jobs

A worker receives an `isAuthorized=true` boolean from a queue and publishes even after the sender lost access. **Fix:** verify delegation, action, tenant, and policy at execution time; never use a service account as a bypass.

## 17. Testing Matrix for Hierarchy and Effective Permissions

For the graph in Section 2, first verify **role-level permissions**:

| Assigned Role | `course:read` | `course:update_content` | `course:publish` | `course:archive` | `membership:invite` |
| --- | --- | --- | --- | --- | --- |
| `course_viewer` | Yes | No | No | No | No |
| `course_editor` | Yes | Yes | No | No | No |
| `course_publisher` | Yes | No | Yes | No | No |
| `course_manager` | Yes | Yes | Yes | Yes | No |
| `tenant_admin` | No | No | No | No | Yes |

Next verify **decisions on resources/context**:

| Subject | Action | Resource/Context | Expected |
| --- | --- | --- | --- |
| Tenant A editor, owner | `course:update_content` | Course A, `draft` | `Permit` |
| Tenant A editor, non-owner/unassigned | `course:update_content` | Course A, `draft` | `Deny` |
| Tenant A manager, assigned | `course:publish` | Course A, `approved` and valid approval | `Permit` |
| Tenant A manager, assigned | `course:publish` | Course A, `draft` | `Deny` |
| Tenant A manager | `course:publish` | Tenant B course | `Deny` |
| Tenant A publisher | `course:update_content` | Course A, `draft` | `Deny` |
| Tenant A admin | `course:publish` | Any Course A | `Deny` per example graph |
| Tenant A viewer | `course:archive` | Course A | `Deny` |
| User recently revoked from manager | `course:archive` | Course A | Denied per revocation effectiveness SLA |

### 17.1. Unit Tests for Closure

Example using TypeScript-like syntax:

```ts
const manager = effectiveActions(["course_manager"]);
expect(manager.has("course:read")).toBe(true);
expect(manager.has("course:update_content")).toBe(true);
expect(manager.has("course:publish")).toBe(true);
expect(manager.has("course:archive")).toBe(true);

const editor = effectiveActions(["course_editor"]);
expect(editor.has("course:read")).toBe(true);
expect(editor.has("course:publish")).toBe(false);

const tenantAdmin = effectiveActions(["tenant_admin"]);
expect(tenantAdmin.has("membership:invite")).toBe(true);
expect(tenantAdmin.has("course:publish")).toBe(false);
```

For cycle checks, construct an **isolated test graph** to verify that adding a reverse edge is rejected at PAP or engine load time. Never modify the production graph to test errors.

### 17.2. Integration Tests for PDP/PEP

Tests must send real requests and check **database, events, jobs, and audit logs**, not only HTTP status:

```text
Given: An is course_manager in tenant A, assigned to course-42, approved
When:  An POST /courses/course-42/publish
Then:  authorization resolves inherited action course:publish
And:   course-42 is published if all other conditions remain valid

Given: An is course_manager in tenant A, only viewer in tenant B
When:  An POST /courses/course-99/publish (course-99 belongs to B)
Then:  API denies or hides the resource
And:   course-99 remains unchanged

Given: An is tenant_admin in A, no content role
When:  An attempts to publish course-42
Then:  denied per example policy
And:   no CoursePublished event emitted

Given: a sensitive action is added to a junior role
When:  before/after policy is tested
Then:  all impacted senior roles are enumerated
And:   the change requires review and does not auto-grant unapproved actions

Given: manager was revoked while a PDP cache is stale
When:  An calls archive after the revocation effective time
Then:  PEP does not use expired privilege to update
And:   course state remains unchanged
```

### 17.3. Cases to Include in the Policy Pipeline

1. No cycles, valid role references, no unauthorized cross-tenant edges.
2. Transitive inheritance is accurate and incomparable branches stay independent.
3. Diamond inheritance neither duplicates permissions nor loops infinitely.
4. SSD/DSD cannot be bypassed via a senior role or multiple assignments.
5. New permissions on a junior role do not silently grant sensitive access to all seniors.
6. Removing an assignment in one tenant does not corrupt privileges in another tenant.
7. Caches and policy rollouts reflect graph changes within committed SLAs.
8. When PDP/graph evaluation fails, PEP fails closed rather than falling back to Allow.
9. When a role is revoked between check and write, transaction/guard does not commit unauthorized changes.
10. BOLA/IDOR tests substitute resource IDs belonging to other owners/tenants.

## 18. Practical Exercise

A training platform has these roles and jobs:

- Learners view public or granted courses.
- Editors modify draft content of assigned courses.
- Publishers review and publish approved courses.
- Content managers coordinate editing and publishing on courses they oversee.
- Tenant admins invite members and assign low-privilege roles in the tenant, without needing to read or edit all course content.

Complete the following:

1. **Design a role graph** with at least `course_viewer`, `course_editor`, `course_publisher`, `course_manager`, and `tenant_admin`. Mark the **senior → junior** direction and explain why admin does not necessarily inherit content manager.
2. **Create a table of direct and effective permissions** for each role. Try adding a sensitive permission to viewer and identify every impacted senior role.
3. **Write subject–action–resource–context policies** for updating content, publishing, and inviting members, including tenant, owner/assignment, status, and approval.
4. **Add an SoD constraint:** a user proposing publication cannot approve their own proposal. Check whether a senior role might inherit conflicting roles.
5. **Write a closure function** that detects cycles and a decision function combining effective permissions + ABAC.
6. **Design tests** covering: same tenant, different tenant, different owner, unapproved course, viewer suddenly gaining publish permission, cyclic graph edit, and role revocation during an in-flight request.
7. **Write an audit sample** showing assigned roles, inherited permission source, resource, tenant, policy version, decision, and execution outcome.

**Self-check:** An is `course_manager` in tenant A and `course_viewer` in tenant B. Since manager inherits publisher, can An publish a course in tenant B? **No**: the manager role exists only in tenant A. Permission inheritance never extends assignment scope to another tenant, and the final decision still depends on course state and business conditions.

## Key Takeaways

**Role hierarchy allows senior roles to inherit permissions from junior roles** transitively and potentially across multiple branches. It reduces RBAC configuration duplication, yet **does not create an "omnipotent admin ladder."** Separate administrative roles from business roles when duties differ, validate graphs for acyclicity, evaluate junior-to-senior impact, and protect SoD constraints. For real decisions, the system must still load **assignments in the right tenant**, compute effective permissions, evaluate ABAC/object-level rules across **subject–action–resource–context**, and enforce with a server-side PEP backed by write guards, auditing, and testing.

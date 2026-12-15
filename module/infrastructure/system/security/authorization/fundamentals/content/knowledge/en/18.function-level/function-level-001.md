# Function-level authorization

## Learning objectives

**Function-level authorization** is the mechanism that decides whether a subject is allowed to **invoke and execute a specific business function**. In an API or backend application, functions may include reading a course, publishing content, editing grades, exporting reports, assigning roles, revoking memberships, or changing policies. They do not share the same sensitivity level: someone allowed to view a course is not thereby authorized to publish it; a tenant admin allowed to invite members is not implicitly authorized to grant a platform-wide administrative role.

This lesson belongs to the **Function-level** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. We apply the `subject–action–resource–context` model, distinguish **authentication** from **authorization**, and combine **RBAC**, **ABAC**, object-level and tenant-level permissions, server-side enforcement, policy administration, auditing, and access path testing.

After this lesson, you will be able to:

1. Understand function-level permissions and distinguish them from **object-level authorization**, **field-level authorization**, and authentication.
2. Identify **canonical actions** based on business semantics, rather than treating HTTP methods, URLs, or UI buttons as sufficient to define permissions.
3. Recognize **Broken Function Level Authorization (BFLA)** vulnerabilities, especially in administrative, export, publish, delete, and role-assignment functions.
4. Place **PEPs** at the API/domain service/worker layers so a function executes only with a valid `Permit` from the **PDP**.
5. Design policies based on role, action, tenant, resource, and context while protecting input fields, target role values, and write transactions.
6. Write a test matrix covering low-privilege callers invoking high-privilege functions, secondary API paths, route/method changes, tenant changes, and resource ID manipulation.

## 1. What question does function-level authorization answer?

A request can be decomposed into:

```text
authorize(
  subject  = authenticated user or workload,
  action   = requested business function,
  resource = target object or resource set,
  context  = tenant, state, assignment, time, and conditions
) -> Permit | Deny
```

**Function-level authorization** focuses on the question **"Is this subject allowed to use this function?"**. It is the first gate before more specific conditions.

For example, a learning platform has three functions:

| Function | Canonical action | Who may be considered for authorization? |
| --- | --- | --- |
| View course description | `course:read` | Learners, instructors, or anonymous users for public content |
| Publish course | `course:publish` | Users with a publisher role, subject to approval conditions |
| Assign role to member | `membership:assign_role` | Authorized tenant admin, only for valid target roles |

If user An has the `viewer` role, An may be allowed to read a course, but **cannot** send a publish request simply by knowing the endpoint `POST /courses/{id}/publish`. Even if An is authenticated, holds a valid session, and has the right resource ID, that still **does not grant the publish function**.

### Granting a function permission does not mean acting on every object

Suppose Binh has the `publisher` role in tenant A. Binh may hold the `course:publish` permission, yet may only publish courses that match **the right tenant, assignment scope, and approval status**. A proper function-level check is usually a **necessary condition**, not a **sufficient condition**.

A policy might require:

```text
Permit course:publish if:
  subject has role publisher in the course's tenant
  AND subject is assigned to the course
  AND course.status == approved
  AND course.approvalValid == true
  AND request satisfies mandatory context
Otherwise: Deny
```

In other words, function-level authorization should not be collapsed into an `isAdmin` boolean that waves through every action and every resource.

## 2. Differences from authentication, object-level, and field-level

Authorization layers are easily conflated:

| Layer | Question | Failure if omitted |
| --- | --- | --- |
| **Authentication** | Who is the subject, and are their credentials valid? | Unauthenticated caller impersonates a user |
| **Function-level authorization** | Is the subject allowed to perform this action? | Viewer calls the publish or assign-role API |
| **Object-level authorization** | Does the subject have permission on **this specific record**? | Tenant A publisher edits a tenant B course |
| **Field-level authorization** | Is the subject allowed to read/write **this field**? | Editor modifies `ownerId`, `tenantId`, or `gradePublished` |
| **Context/ABAC** | Are state, time, approval, and scope satisfied? | Publishing an unapproved draft |
| **Enforcement** | Is the decision actually applied across every execution path? | API returns `403`, yet the worker still runs |

**BFLA** (Broken Function Level Authorization) occurs when a user can access a function that should be restricted by permissions. This is a commonly discussed issue category in API security. **BOLA/IDOR** (Broken Object Level Authorization) focuses on authorization failures **on a specific object**.

Both flaws can appear together. For example:

- A viewer successfully calls `POST /api/admin/courses/42/publish`: **BFLA** because a viewer is not permitted to use the publish function.
- A tenant A publisher swaps `42` for a tenant B course ID and still publishes it: **BOLA/cross-tenant** even though publishing is a valid action category for a publisher.
- An editor authorized to edit a course title sends `{"ownerId":"attacker"}` and the server persists it as-is: **field-level authorization/mass assignment**, which can lead to privilege escalation.

Checking only one layer does not replace the remaining layers.

## 3. Types of functions that need protection

Not all actions carry the same risk. The catalog below helps identify policies and risk levels:

| Function category | Canonical action examples | Impact |
| --- | --- | --- |
| Read and browse | `course:read`, `course:list` | May disclose data depending on scope |
| Create content | `course:create`, `document:create` | Creates new records/relationships |
| Update content | `course:update_content` | Modifies data without implicitly changing status/owner |
| Lifecycle/state management | `course:publish`, `course:archive` | Changes visibility and lifecycle conditions |
| Approval | `policy:approve`, `grade:approve_correction` | Produces evidence for subsequent actions |
| Data export | `report:export`, `report:download` | May disclose bulk data; requires row/field scope |
| Destructive/irreversible operations | `course:delete`, `enrollment:finalize_grade` | Deletes or alters outcomes that are hard to recover |
| Membership administration | `membership:invite`, `membership:assign_role`, `membership:disable` | Changes other users' permissions |
| Policy administration | `policy:publish`, `role_hierarchy:add_edge` | May broaden permissions for many users |
| System operations | `job:retry_sensitive`, `support:impersonate` | May bypass normal access paths if uncontrolled |

**Function names should express business actions.** Avoid overly broad permission names like `manage` or `admin` if they bundle capabilities with very different consequences. Separating `membership:invite` from `membership:assign_role` prevents someone who can only invite members from granting elevated privileges.

### Public functions must still be defined

A public endpoint such as `course:read_public` may allow anonymous access, but the policy must verify that the resource is **actually published and public**. "No login required" does not mean skipping all authorization conditions.

## 4. BFLA: real-world attack scenarios

### 4.1. Direct access to administrative endpoints

The frontend renders the "Assign role" button only for admins, but a regular user discovers the URL:

```http
PATCH /api/tenants/tenant-A/members/user-42/role
Content-Type: application/json

{"role":"tenant_admin"}
```

If the backend only checks that the user is logged in before updating, a regular user can elevate their own privileges. **Hiding buttons, hiding menus, and client-side route guards do not protect the server.**

### 4.2. Changing the HTTP method or path

An application protects `POST /courses/42/publish` but leaves an older endpoint `PATCH /courses/42` that allows setting `status="published"`. If the older endpoint checks only `course:update_content`, an attacker uses that path to achieve the ungranted **publish function**.

Similarly, a new API version route, method override, GraphQL mutation, or internal RPC may reach the same domain operation. Every path must map to **the same authoritative action** or equivalent controlled actions.

### 4.3. Functions blocked only in the UI

A viewer does not see the "Export data" menu item but still calls `POST /reports/exports` via a script. If the API lacks a PEP, a file containing learner data may be generated even though the viewer has no export permission.

### 4.4. Authorization based on an overly broad role

The backend contains this condition:

```ts
if (user.isStaff) {
  await assignRole(targetUserId, requestedRole);
}
```

A support representative is also staff, yet has no responsibility for granting roles. Checking `isStaff` instead of `membership:assign_role` is **overly broad function-level authorization**. Even a tenant admin allowed to assign roles must be restricted on **target role and target tenant**.

### 4.5. Background processing paths skipping checks

The API that creates a report export job performs authorization, but the worker accepts any message containing `jobType="EXPORT_ALL"` or `isAuthorized=true`. An unprivileged user could invoke another queue/RPC path to execute the function blocked at HTTP.

### 4.6. Exposed "internal" or debug endpoints

A support function such as `reindex-all`, `impersonate-user`, `retry-payment`, or `reset-grade` may be intended solely for operations. If the endpoint is unexpectedly reachable and checks only IP addresses, header names, or "being on the internal network," the system risks exposing high-privilege functions. **Internal** endpoints must enforce workload authentication and precise authorization, not rely solely on network location.

## 5. Determining the canonical action from the real operation

An HTTP method or route is **routing input**, not a complete authorization model. The server should maintain an explicit mapping from operations to canonical actions.

| Request/command | Action to evaluate | Resource/context |
| --- | --- | --- |
| `GET /courses/42` | `course:read` | Course 42, read permission and visibility |
| `GET /courses` | `course:list` | Tenant-scoped collection; row filtering |
| `POST /courses` | `course:create` | Collection/parent, verified tenant |
| `PATCH /courses/42/content` | `course:update_content` | Field allowlist, owner, status |
| `POST /courses/42/publish` | `course:publish` | Course 42, publisher, approval |
| `POST /courses/42/archive` | `course:archive` | Course 42, status and timing |
| `POST /reports/exports` | `report:export` | Dataset, tenant, field list, and scope |
| `GET /exports/77/download` | `report:download` | File 77 and recipient permissions |
| `PATCH /tenants/A/members/42/role` | `membership:assign_role` | Membership, target role, actor scope |
| `POST /admin/role-edges` | `role_hierarchy:add_edge` | Role graph, tenant/policy version |
| GraphQL `publishCourse` | `course:publish` | Same business action as REST |

**Do not trust** `req.body.action="course:read"` in a request that actually publishes a course. The server must choose the action itself based on the final command to be executed.

Dangerous example:

```ts
// WRONG: the client chooses the action to be checked,
// while the payload executes a different operation.
const allowed = await authorize(req.user, req.body.action, course);
if (allowed) {
  await courseRepository.updateById(course.id, req.body);
}
```

The right approach is to **validate the command**, select the action from the handler, and write only the appropriate fields. If a single request supports multiple business effects (editing the title, changing the owner, publishing), decompose and check **all actual actions** or split the endpoints.

### Business functions are boundaries worth protecting

A new route can be added without its middleware by mistake. Placing guards at the **domain service** for sensitive functions reduces bypass opportunities—for example, every publish path invokes `publishCourseAuthorized(...)`. Even so, the service must not assume the caller is authorized simply because the call comes from an internal controller; it needs a trusted principal/authorization contract or must evaluate permissions itself.

## 6. PEP/PDP/PIP/PAP architecture for function-level permissions

Multiple layers of protection can be arranged:

```mermaid
flowchart TD
    A[Client / REST / GraphQL / Worker] --> B[Authentication & route]
    B --> C[PEP: determine action]
    C --> D[PIP: membership, object, tenant, context]
    D --> E[PDP: evaluate policy]
    E -->|Permit| F[Domain service: execute guards]
    E -->|Deny or unknown| G[Block, no side effect]
    F --> H[Database, event, audit]
    P[PAP: policy, version, role mapping] --> E
```

- **PEP — Policy Enforcement Point:** blocks or allows running the actual action, at middleware, controller, service, worker, gateway, or database layers.
- **PDP — Policy Decision Point:** evaluates policy against subject/action/resource/context.
- **PIP — Policy Information Point:** supplies roles, memberships, owner, status, assignments, and trusted attributes.
- **PAP — Policy Administration Point:** manages the permission catalog, role mappings, policy versions, reviews, and publishing.

### Middleware guards vs. domain-service guards

**Middleware/route guards** are useful when the action can be determined immediately from the route, such as `requireAction("report:export")`. They enable early rejection and consistent logging. However, if the decision requires a specific resource, owner, tenant, or payload, middleware that checks only a general role is **not enough**.

**Domain-service guards** sit close to the sensitive operation, where full resource and context information is available. A robust design often combines an **HTTP-boundary guard for early rejection** with a **service/transaction guard to protect invariants**. Both layers must use consistent policy semantics; if they disagree, permissions must never be opened based on the looser result.

### Sequence diagram

```mermaid
sequenceDiagram
    participant U as Client
    participant PEP as API/PEP
    participant PIP as PIP/Repository
    participant PDP as PDP
    participant S as Domain Service
    participant DB as Database
    U->>PEP: POST /courses/42/publish
    PEP->>PEP: Authenticate principal, action=course:publish
    PEP->>PIP: Fetch role/membership and course
    PIP-->>PEP: Verified attributes
    PEP->>PDP: subject/action/course/context
    alt Permit
        PDP-->>PEP: Permit
        PEP->>S: publish with authorization guards
        S->>DB: Transaction checks role/tenant/status
        DB-->>S: Applied or conflict
        S-->>PEP: Result
        PEP-->>U: Success or conflict
    else Deny or error
        PDP-->>PEP: Non-Permit
        PEP-->>U: Safe denial/error, no update
    end
```

## 7. RBAC: who can use which function categories?

**RBAC** is often an easily manageable starting point: each role holds candidate permissions/actions.

| Role within a tenant | `course:read` | `course:update_content` | `course:publish` | `report:export` | `membership:assign_role` |
| --- | --- | --- | --- | --- | --- |
| `viewer` | Yes | No | No | No | No |
| `editor` | Yes | Yes | No | No | No |
| `publisher` | Yes | No | Yes | No | No |
| `analyst` | Yes when policy allows | No | No | Yes | No |
| `tenant_admin` | Not automatically | Not automatically | Not automatically | Not automatically | Yes within limits |

This table is an **illustrative policy**. A product may choose different roles, but should preserve the principle: **membership administration does not automatically entail permission to read/edit/export all tenant data**.

If a **role hierarchy** exists, effective permissions must be computed from both direct and inherited permissions. However, adding `course:delete_all` to a junior role can accidentally grant that function to all senior roles. Changes to role mappings or hierarchies must undergo review and impact testing.

### SoD: approval permission differs from self-proposal permission

One person may hold both roles, yet policy still requires **the approver to be different from the proposer**. For instance, `grade:approve_correction` needs transaction-context checks, not just a reviewer role. Function-level authorization answers **whether the user may invoke the approval function**, whereas ABAC/SoD answers **whether they may approve this specific proposal**.

## 8. ABAC and object scope: RBAC alone is not enough

Suppose An is a publisher in tenant A. Publish policy:

```text
Permit course:publish when:
  subject.role@course.tenantId includes publisher
  AND subject is assigned to the course
  AND course.status == approved
  AND the course's approval is still valid
  AND verified tenant context matches course.tenantId
Otherwise: Deny
```

| Scenario | Function permission | Object/context | Decision |
| --- | --- | --- | --- |
| Publisher A, course A assigned/approved | Yes | Satisfied | `Permit` |
| Viewer A, course A assigned/approved | No | Satisfied | `Deny` (BFLA if allowed to run) |
| Publisher A, course B | Yes in A | Wrong tenant | `Deny` (BOLA/cross-tenant if allowed to run) |
| Publisher A, course A in draft | Yes | Missing approved status | `Deny` |
| Publisher A, course A unassigned | Yes | Wrong object scope | `Deny` |
| Publisher A, approval revoked | Yes | Condition no longer valid | `Deny` |

An `isPublisher=true` boolean without tenant scope is insufficient. You must verify the subject's membership **in the resource's tenant**. The specific resource must be loaded on the backend—never trust a client-supplied `tenantId` or `status`.

### Field-level permissions remain necessary alongside

An editor granted `course:update_content` must not modify `ownerId`, `tenantId`, or `status` to bypass separate actions such as `course:change_owner` and `course:publish`. DTOs and serializers must use a field allowlist.

## 9. TypeScript example: tenant- and object-scoped function policy

We illustrate two functions:

1. `course:publish` — for a publisher assigned to an approved course.
2. `membership:assign_role` — for a tenant admin, **restricted to assigning `viewer` or `editor`** within the right tenant.

These are sample rules. Real production policies may require approvals, MFA, and other delegation conditions.

### 9.1. Data types and server-controlled commands

```ts
type Role = "viewer" | "editor" | "publisher" | "tenant_admin";
type Action = "course:publish" | "membership:assign_role";

type Principal = {
  userId: string;
  tenantId: string;              // Tenant with verified membership.
  roles: ReadonlySet<Role>;      // Roles in that exact tenant, not account-wide.
  assignedCourseIds: ReadonlySet<string>;
};

type Course = {
  id: string;
  tenantId: string;
  status: "draft" | "approved" | "published";
  approvalValid: boolean;
  version: number;
};

type Membership = {
  id: string;
  tenantId: string;
  userId: string;
  role: Role;
  version: number;
};

type Command =
  | {
      action: "course:publish";
      resource: Course;
    }
  | {
      action: "membership:assign_role";
      resource: Membership;
      requestedRole: Role;
    };

type Decision = { effect: "Permit" } | { effect: "Deny"; reason: string };
```

`Principal` must come from trusted authentication and membership backends. `requestedRole` in the command is **validated client intent**; the policy must still check whether assigning that target role is permitted. `resource.tenantId` must be fetched from the repository.

### 9.2. PDP evaluating a specific action

```ts
function decide(principal: Principal, command: Command): Decision {
  const resource = command.resource;

  // First boundary: must match the resource's tenant.
  if (resource.tenantId !== principal.tenantId) {
    return { effect: "Deny", reason: "CROSS_TENANT" };
  }

  switch (command.action) {
    case "course:publish": {
      const course = command.resource;
      const allowed =
        principal.roles.has("publisher") &&
        principal.assignedCourseIds.has(course.id) &&
        course.status === "approved" &&
        course.approvalValid;

      return allowed
        ? { effect: "Permit" }
        : { effect: "Deny", reason: "COURSE_PUBLISH_FORBIDDEN" };
    }

    case "membership:assign_role": {
      const allowedRoles: ReadonlySet<Role> =
        new Set<Role>(["viewer", "editor"]);

      const allowed =
        principal.roles.has("tenant_admin") &&
        allowedRoles.has(command.requestedRole);

      return allowed
        ? { effect: "Permit" }
        : { effect: "Deny", reason: "ROLE_ASSIGNMENT_FORBIDDEN" };
    }
  }
}
```

Conditions have no default permission. The policy enforces both a **function-level check** (holding the appropriate role) and **resource/context checks** (matching tenant, assigned course, status, valid target role).

**Note:** permission to assign `editor` in this example may carry very different significance in a real product. If `editor` holds sensitive administrative capabilities or the policy uses a role hierarchy, check the **effective permission set of the target role** and the delegation ceiling, not just a role string comparison.

### 9.3. PEP in the course publish handler

```ts
// RequestContext/ResponseContext, repository, and audit types
// are illustrative interfaces that must be genuinely implemented.
async function publishCourse(
  req: RequestContext,
  res: ResponseContext,
) {
  const actor = await principalService.requireForTenant(
    req.authenticatedSession,
    req.trustedTenantContext.tenantId,
  );
  if (!actor) return res.sendStatus(403);

  const course = await courseRepository.findByIdAndTenant(
    req.params.courseId,
    actor.tenantId,
  );
  if (!course) return res.sendStatus(404);

  // Server fixes the action; never trust req.body.action.
  const decision = decide(actor, {
    action: "course:publish",
    resource: course,
  });

  if (decision.effect !== "Permit") {
    await auditAuthzDenied(actor.userId, "course:publish", course.id);
    return res.sendStatus(403);
  }

  // Repository must enforce membership/role, assignment,
  // approval, tenant, status, and version at write time.
  const result = await courseRepository.publishWithGuards({
    actorId: actor.userId,
    tenantId: actor.tenantId,
    courseId: course.id,
    requiredAction: "course:publish",
    expectedVersion: course.version,
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);
  if (result !== "published") return res.sendStatus(503);

  await auditAuthzApplied(actor.userId, "course:publish", course.id);
  return res.sendStatus(204);
}
```

The `publishWithGuards` function is a **contract**, not an automatic guarantee: the real implementation must re-verify authorization and resource invariants using a transaction or equivalent consistency mechanism. If the approval, role, or assignment is revoked after the initial decision, the write must not commit under the defined effective-time policy.

### 9.4. PEP in the role assignment function

```ts
function parseAssignRole(body: unknown):
  | { ok: true; role: Role }
  | { ok: false } {
  if (typeof body !== "object" || body === null || Array.isArray(body)) {
    return { ok: false };
  }

  const fields = Object.entries(body);
  if (fields.length !== 1 || fields[0][0] !== "role") {
    return { ok: false };
  }

  const role = fields[0][1];
  if (
    role !== "viewer" &&
    role !== "editor" &&
    role !== "publisher" &&
    role !== "tenant_admin"
  ) {
    return { ok: false };
  }

  return { ok: true, role };
}

async function assignMemberRole(
  req: RequestContext,
  res: ResponseContext,
) {
  const actor = await principalService.requireForTenant(
    req.authenticatedSession,
    req.trustedTenantContext.tenantId,
  );
  if (!actor) return res.sendStatus(403);

  const parsed = parseAssignRole(req.body);
  if (!parsed.ok) return res.sendStatus(400);

  const membership = await membershipRepository.findByIdAndTenant(
    req.params.membershipId,
    actor.tenantId,
  );
  if (!membership) return res.sendStatus(404);

  const decision = decide(actor, {
    action: "membership:assign_role",
    resource: membership,
    requestedRole: parsed.role,
  });
  if (decision.effect !== "Permit") {
    await auditAuthzDenied(actor.userId, "membership:assign_role",
      membership.id);
    return res.sendStatus(403);
  }

  // Transaction must verify actor is still tenant_admin,
  // target role remains within current delegation ceiling,
  // target still belongs to the right tenant, and version is unchanged.
  const result = await membershipRepository.assignRoleWithGuards({
    actorId: actor.userId,
    tenantId: actor.tenantId,
    membershipId: membership.id,
    newRole: parsed.role,
    expectedVersion: membership.version,
    requiredAction: "membership:assign_role",
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);
  if (result !== "updated") return res.sendStatus(503);

  await auditAuthzApplied(actor.userId, "membership:assign_role",
    membership.id);
  return res.sendStatus(204);
}
```

Code does not create security by function name alone. `assignRoleWithGuards` must check all invariants and prevent the actor from expanding their own privileges beyond authority. In systems with multiple role tiers, an independent approver and MFA may be required for granting elevated roles; never assume `tenant_admin` can grant every target role.

### 9.5. What if an API accepts too many fields?

Prohibit updating `role`, `ownerId`, `tenantId`, or `status` via an endpoint meant only to edit display names. **Mass assignment** can turn a `profile:update` permission into a role-assignment capability. Use DTOs/allowlists and dedicated business functions—never pass `req.body` directly into entity updates.

## 10. Protecting administrative functions and preventing privilege escalation

The `membership:assign_role` function can grant additional permissions to others. Therefore, checking "the actor is an admin" is not enough; you must also check the actor's **delegated authority**.

### Mandatory questions when granting a role

1. **Who is executing?** Which tenant does the principal have an active membership and valid `membership:assign_role` permission in?
2. **Who is the target?** Which tenant does the target membership belong to, does it exist, and is it in an eligible state?
3. **What is the target role?** Is the actor permitted to assign that role? Does it exceed the delegation ceiling?
4. **Where do the target role's permissions come from?** Did the role hierarchy or permission mapping change after the check?
5. **Self-escalation?** Can the actor modify their own role or grant a senior role to create an escalation path?
6. **Sensitive workflow?** Are an independent approver, recent MFA, justification, or grant expiration required?
7. **Post-update impact?** Which sessions, tokens, or caches must reflect the role grant or revocation?

### Changing the role hierarchy is also a privileged function

Someone permitted only to assign the `viewer` role must not be able to edit the `viewer` definition so it inherits `platform_admin`. Actions such as `role_permissions:assign` and `role_hierarchy:add_edge` must have dedicated permissions, impact evaluation on effective permissions, and auditing.

### Impersonation and support tooling

A "log in as user" support feature is not an ordinary function. It needs a separate policy, purpose, scope, time limit, strong authentication, and auditing; belonging to a support group must never implicitly grant unrestricted power to perform every action of the impersonated user.

## 11. Function permissions across multiple protocols and paths

A single action can be invoked through many entry points:

| Entry point | Example | Where to enforce |
| --- | --- | --- |
| REST | `POST /courses/42/publish` | Route/handler/domain service |
| GraphQL | `mutation publishCourse(id: 42)` | Mutation resolver/domain service |
| Internal RPC | `PublishCourseCommand` | Service authentication and user delegation, policy for the same action |
| WebSocket | Grade submission message | Check every sensitive message, not just at connection open |
| Batch API | Publish multiple courses | Function permission and per-resource checks |
| Queue worker | Generate export report file | Valid actor/delegation, tenant, dataset, and field scope |
| CLI/admin script | Assign role or delete data | Operator/workload identity and specific action |
| Legacy API version | `/v1/courses/42/state` | Must not bypass policy just because the endpoint is old |
| Download gateway | Download export file | Separate `report:download` action, resource, and tenant |

### GraphQL resolvers

A middleware that only checks `isAuthenticated` across the entire GraphQL endpoint is insufficient to protect `assignRole`, `publishCourse`, or `deleteCourse` mutations. Every resolver must map to the right action. For nested fields containing sensitive data, add **field-level** and **object-level checks**.

### WebSocket

A user may be authenticated when opening a socket and later have their role revoked. For every message that modifies grades or course state, the PEP must identify the action and check permissions under current effective bindings—never treat handshake-time privileges as permanent.

### Workers and message queues

A job may receive a payload:

```json
{
  "actorId": "user-17",
  "tenantId": "tenant-A",
  "jobType": "EXPORT_REPORT",
  "isAuthorized": true
}
```

`isAuthorized=true` **is not proof by itself**: the message may come from an untrusted source, be replayed, or the actor's role may have expired. The worker must verify a delegation with appropriate scope, TTL, and trust, or re-evaluate the action at execution time. Even when the service account holds broad DB privileges, results must be restricted to the tenant, rows, and columns authorized by business policy.

### Batch

A `course:bulk_publish` capability may be granted as a separate function, but that does not allow publishing every course listed in the request body. Each resource or resource set must be verified against an equivalently scoped policy, handling all-or-nothing/per-item semantics and avoiding leaking the existence of cross-tenant courses.

## 12. Linking function-level checks with collection, row, and field data

The `report:export` permission may allow creating a job, but does not automatically grant reading **every row and every column**.

For example, a tenant A analyst may only export statistics for courses they oversee and approved columns. The backend needs:

- **Function gate:** the analyst holds `report:export` per role/policy.
- **Resource scope:** the dataset and courses belong to tenant A and the actor is assigned.
- **Row scope:** the query includes only policy-eligible records.
- **Field scope:** only authorized columns are included, avoiding unnecessary private information.
- **Output gate:** the resulting file requires `report:download` or a separate valid capability.
- **Lifecycle:** jobs and links have TTLs, revocation policies, and auditing.

An illustrative query:

```sql
SELECT course_id, enrollment_count
FROM authorized_course_enrollment_summary
WHERE tenant_id = :trusted_tenant_id
  AND course_id IN (:authorized_course_ids);
```

`authorized_course_ids` must be computed on the backend from effective permissions/trusted delegations, never taken raw from a client-supplied list. Passing arrays into SQL must use bind parameters appropriate to the database driver—never concatenate strings to build queries.

**A function permission is a required control gate, not a license to skip data filtering.**

### Creating new objects requires a virtual resource

In `course:create`, the course does not yet exist to check an owner. The resource used for authorization can be `course_collection(tenant=A, department=3)` or a verified parent. The `course:create` function gate must combine permissions on the parent/tenant with field-creation policies such as visibility/status.

## 13. Fail closed and decision states

A PDP may return extended outcomes depending on the engine:

| Outcome | Meaning | PEP behavior for protected functions |
| --- | --- | --- |
| `Permit` | A rule explicitly permits the exact request | Execute if scope and obligations can be upheld |
| `Deny` | Policy denies | Do not run the function |
| `NotApplicable` | No matching policy | Do not grant access by default |
| `Indeterminate` | Cannot evaluate with certainty | Do not run the function |
| `Timeout/malformed response` | No trustworthy decision | Do not run the function; return an appropriate error |

**Never write** `if (decision !== "Deny") perform()`. Proceed only with a valid `Permit` for **the exact subject, action, object, and context**, along with enforceable obligations.

Distinguish responses:

- `401` when an endpoint requires authentication and credentials are invalid.
- `403` when authenticated but lacking permission to invoke the function.
- `404` when hiding the existence of out-of-scope resources.
- `503` or an appropriate system error when the PDP/PIP is unavailable, rather than misrepresenting a technical failure as a permanent lack of role.
- `409` when the resource, role, or policy changed and caused a conflict at commit time.

**Fail closed** does not mean every failure must return `403`; it means **no unauthorized side effects or data exposure may occur** in any case without a trustworthy `Permit`.

### CSRF, rate limits, and internal networks do not replace authorization

CSRF tokens mitigate a class of browser attacks, rate limiting curbs abuse, and network ACLs restrict connection sources. All are useful, yet **none answers whether this user is allowed to run `membership:assign_role`**. A legitimately logged-in user can still attempt to call ungranted functions.

## 14. Concurrent changes and write-time authorization

A `Permit` decision valid at `t1` can become stale by `t3`:

```text
t0: An has the publisher role in tenant A, and course-42 is approved.
t1: PDP returns Permit for course:publish.
t2: Admin revokes the publisher role or cancels the approval.
t3: Stale API request still writes course.status=published.
```

This is a **time-of-check/time-of-use (TOCTOU)** flaw. Checking in the controller before the transaction is necessary but may be insufficient.

Illustrative SQL guard constraining the resource:

```sql
UPDATE courses
SET status = 'published',
    version = version + 1
WHERE id = :course_id
  AND tenant_id = :trusted_tenant_id
  AND status = 'approved'
  AND version = :expected_version;
```

This SQL statement **does not verify role, assignment, or approval on its own**. It must be paired with transaction/service guards consistent with the membership and approval sources. If current authorization cannot be verified as required, do not commit. Do not emit `CoursePublished` when the DB update fails; a **transactional outbox** can ensure reliable event publication.

For `membership:assign_role`, the guard must also verify that the actor still holds permission to grant the target role in the tenant, the target role does not exceed the delegation ceiling, and the target membership has not changed.

## 15. Policy governance and function inventory

You cannot protect functions you do not know exist. A large application may span REST, GraphQL, v1/v2 APIs, admin UIs, workers, RPCs, and internal scripts. Adding middleware only to prominent routes easily leaves secondary paths exposed.

### Action inventory

A tracking table can cover:

| Information group | Example | Purpose |
| --- | --- | --- |
| Canonical action | `course:publish` | Consistent permission name across API and policy |
| Business meaning | Publish an approved course | Distinguish from content editing |
| Privilege level | Sensitive, changes public visibility | Determine MFA/approval requirements if needed |
| Exposed entry points | REST v1/v2, GraphQL, worker | Avoid missing execution paths |
| Resource kind | Course | Determine scope/tenant/owner |
| Allowed roles | Tenant-scoped publisher | Candidate RBAC roles |
| ABAC constraints | Approved, assigned, matching tenant | Prevent BOLA and invalid state transitions |
| PEP locations | Handler, domain service, transaction | Verify actual enforcement |
| Policy version | `v12` | Trace releases and changes |
| Audit/tests | Allow/deny cases, fault injection | Provide enforcement evidence |

### Process for adding a new function

1. Define the business action and resource type.
2. Identify candidate roles and tenant/object/context constraints.
3. Map every route, resolver, RPC, and worker that can invoke the function.
4. Implement PEPs along execution paths, not just in the UI.
5. Apply field schemas and transaction guards.
6. Write tests for insufficient roles, wrong tenants, invalid resource states, and bypass paths.
7. Review role mapping/hierarchy changes, policy version, and rollout.
8. Re-test legacy roles to verify the new action is **not implicitly granted via wildcards**.

**The default should be Deny** for actions without a policy. A new route not yet entered into the catalog must be blocked or unreleased—never implicitly inherit a generic permission like `authenticated:user`.

## 16. Auditing decisions and execution outcomes

An audit record should distinguish **who requested**, **the function**, **the resource**, **the authorization decision**, and **what actually executed**.

```json
{
  "timestamp": "2026-11-28T09:00:00Z",
  "actorId": "user-17",
  "tenantId": "tenant-A",
  "action": "membership:assign_role",
  "resourceType": "tenant_membership",
  "resourceId": "membership-42",
  "requestedRole": "tenant_admin",
  "policyVersion": "function-authz-v12",
  "authorizationDecision": "Deny",
  "reasonCode": "ROLE_TARGET_NOT_DELEGABLE",
  "executionOutcome": "NotExecuted",
  "traceId": "req-abc123"
}
```

This is an example. Never log access tokens, secrets, or unnecessary full personal data. When roles change, log old/new roles and approval grounds in a controlled audit store as required, while restricting log viewers.

A `Permit` does not mean the transaction succeeded. If the role or course state changes before write time, audit `authorizationDecision=Permit` with `executionOutcome=Conflict`; never log `Applied` if no commit occurred.

### Key monitoring signals

- Volume of `Deny` requests targeting administrative functions from low-privilege roles.
- A canonical action invoked via a new endpoint lacking metadata/PEP.
- `Permit` requests scoped to one tenant appearing against another tenant's resources.
- PDP/PIP errors, missing policies, and `NotApplicable/Indeterminate` cases.
- Spikes in exports, deletions, role assignments, or impersonation after policy changes.
- Time lag from role revocation until every PEP rejects.
- DB/job/event changes appearing after an authorization denial.

Monitoring helps detect bugs and anomalies, but **does not replace blocking**.

## 17. Common implementation mistakes

### 17.1. Controlling only screens and buttons

The frontend hides the `Delete` button, while the backend still lets `DELETE /courses/42` run for any logged-in user. **Fix:** enforce PEPs on the server and test calling endpoints directly.

### 17.2. Middleware using overly broad roles

`requireStaff()` is used for both viewing reports and assigning admin roles. **Fix:** distinct canonical actions, explicit role/permission mappings, and required ABAC rules.

### 17.3. Binding permissions by URL while another endpoint has the same effect

`/admin/publish` is protected, yet `PATCH /courses/:id` still accepts `status=published`. **Fix:** standardize commands/actions, restrict fields, and place guards in the domain service.

### 17.4. Tenant A admin having authority in tenant B

Role assignment checks an account-wide `isTenantAdmin` flag without checking the target's tenant. **Fix:** actor membership in the target tenant, resource scope, and repository guards.

### 17.5. Admins allowed to grant every target role

A tenant admin is only meant to manage members but can assign `platform_admin` to themselves. **Fix:** delegation ceilings, target-role policies, and SoD/approvals for high privileges.

### 17.6. Checking the function while forgetting resource and context

A publisher is permitted to publish, yet can publish unapproved drafts or unassigned courses. **Fix:** combine function + object + ABAC within the same decision.

### 17.7. Hiding data in the UI while the export API dumps everything

A viewer can view a dashboard and also invoke a CSV export containing all emails and grades. **Fix:** separate export action, row/field scope, and download permissions.

### 17.8. Workers trusting enqueue-time permissions forever

A role is removed, yet the worker runs the job using a broad service account. **Fix:** re-evaluate or use TTL-bound delegations with actor/action/tenant/dataset bindings.

### 17.9. Defaulting to Allow when the PDP fails

Code uses `catch(() => true)` to preserve availability. **Fix:** fail closed and return an appropriate service error.

### 17.10. Side effects occurring before authorization

A controller enqueues a job or writes to the DB before checking permissions. **Fix:** determine the action, evaluate, and block **before** side effects, keeping write-time guards.

### 17.11. New actions inherited via wildcards

A role holds `course:*` and immediately gains `course:delete_all` when the new feature ships. **Fix:** review wildcards and diff effective permissions before release.

### 17.12. Tests checking only HTTP status codes

The API returns `403`, yet the record was updated or the job was queued. **Fix:** assert on the database, events, files, and audit logs to prove the function was actually blocked.

## 18. Testing function-level authorization

A system may have the right policy while a resolver or background process ignores it. Testing must cover both **decision logic** and **actual execution**.

### 18.1. Function test matrix

Assuming the roles and policies from sections 7–9:

| Principal | Function | Resource/context | Expected |
| --- | --- | --- | --- |
| Viewer A | `course:read` | Readable course A | `Permit` |
| Viewer A | `course:publish` | Approved course A | `Deny` |
| Editor A | `course:publish` | Course A | `Deny` |
| Publisher A, assigned | `course:publish` | Approved course A | `Permit` |
| Publisher A, unassigned | `course:publish` | Approved course A | `Deny` |
| Publisher A, assigned | `course:publish` | Draft course A | `Deny` |
| Publisher A | `course:publish` | Tenant B course | `Deny` |
| Tenant admin A | `membership:assign_role` | Member A, viewer role | `Permit` |
| Tenant admin A | `membership:assign_role` | Member A, editor role | `Permit` per sample policy |
| Tenant admin A | `membership:assign_role` | Member A, tenant_admin role | `Deny` |
| Tenant admin A | `membership:assign_role` | Member B | `Deny` |
| Viewer A | `membership:assign_role` | Member A | `Deny` |
| Anonymous | `course:publish` | Any | Must not execute |
| User with stale role in token | `course:publish` | Recently revoked role | Deny per effective-time SLA |
| Worker lacking delegation | `report:export` | Dataset A | Must not execute |
| Valid principal, PDP error | Sensitive function | Any | Must not execute |

### 18.2. Unit tests for the PDP

```ts
expect(decide(publisherA, {
  action: "course:publish",
  resource: approvedAssignedCourseA,
}).effect).toBe("Permit");

expect(decide(viewerA, {
  action: "course:publish",
  resource: approvedAssignedCourseA,
}).effect).toBe("Deny");

expect(decide(publisherA, {
  action: "course:publish",
  resource: approvedCourseB,
}).effect).toBe("Deny");

expect(decide(tenantAdminA, {
  action: "membership:assign_role",
  resource: memberA,
  requestedRole: "viewer",
}).effect).toBe("Permit");

expect(decide(tenantAdminA, {
  action: "membership:assign_role",
  resource: memberA,
  requestedRole: "tenant_admin",
}).effect).toBe("Deny");
```

Variables represent illustrative test fixtures. Unit tests only verify that the policy evaluator behaves according to its inputs; they **do not prove** the API selects the right action and loads trusted attributes.

### 18.3. Integration tests calling the real API

```text
Given: An holds the viewer role in tenant A
When:  An sends POST /courses/course-42/publish
Then:  The API denies the request
And:   course-42 status does not change
And:   no CoursePublished event is emitted

Given: An holds editor but not publisher
When:  An sends PATCH /courses/course-42/content with status=published
Then:  fields outside the allowlist are rejected
And:   course-42 is not published

Given: Binh is tenant_admin A
When:  Binh PATCHes member-A's role to tenant_admin
Then:  the API checks membership:assign_role + target role
And:   denies escalation beyond the delegation ceiling

Given: Binh is tenant_admin A
When:  Binh swaps membershipId to a member in tenant B
Then:  no role in tenant B changes
And:   the API does not disclose member B's data

Given: PDP returns Indeterminate or times out
When:  caller requests a report export
Then:  the API creates no job or file
And:   returns an appropriate service error
```

### 18.4. Testing bypass paths

- **HTTP methods:** Can POST/PATCH/DELETE or method override reach the same domain operation?
- **API versions:** Are v1/v2, route aliases, and internal/debug endpoints inventoried?
- **GraphQL:** Do high-privilege mutations have dedicated PEPs? Do nested resolvers leak fields?
- **WebSocket:** Is a sensitive message blocked after a role is revoked?
- **RPC/worker:** Service accounts must not use infrastructure privileges to bypass end-actor permissions.
- **Bulk:** Are all resources and tenants checked rather than only the first element?
- **Role hierarchy:** Do lower roles gain new actions unintentionally via wildcards or inheritance edges?
- **Race conditions:** Are role/resource changes between `Permit` and commit guarded?
- **Deny side effects:** Zero unauthorized DB updates, events, emails, jobs, or files.
- **Public endpoints:** Anonymous users can read only genuinely public data, never invoke admin functions.

## 19. Practical exercise: protecting learning platform functions

A multi-tenant application has these functions:

1. `course:read` — view a course.
2. `course:update_content` — edit an assigned draft.
3. `course:publish` — publish an approved course.
4. `report:export` — export learner statistics.
5. `membership:assign_role` — assign roles to members within a tenant.
6. `policy:publish` — activate a new policy version.

Complete the following:

1. **Build a function table:** map each REST/GraphQL/worker route to a canonical action, marking public, standard, and privileged functions.
2. **Write the RBAC policy:** specify which actions `viewer`, `editor`, `publisher`, `analyst`, `tenant_admin`, and `policy_admin` may call. Explain why `tenant_admin` does not implicitly get permission to export grades or publish policies.
3. **Add ABAC conditions:** tenant, owner/assignment, status, approval, field scope, and target role.
4. **Place PEPs:** across the API, domain service, worker, and download gateway. Point out where bypasses happen if only the frontend is protected.
5. **Prevent privilege escalation:** protect `membership:assign_role` and `role_hierarchy:add_edge`, enforce delegation ceilings, prevent self-assignment, and enforce SoD.
6. **Write tests:** at least 10 cases covering viewer calling publish, editor altering status via content PATCH, admin assigning too high a role, admin A acting on tenant B, v1 endpoint, GraphQL, worker export, PDP timeout, revoked role, and concurrent operations.
7. **Audit:** design a record containing actor, action, tenant/resource, target role when applicable, policy version, authorization decision, and execution outcome.

**Self-check question:** A user with the `editor` role is only allowed to edit `title` and `description`, but sends `PATCH /courses/42` with `{"status":"published"}`. Middleware checks `course:update_content`, and then the controller updates the entire payload. Where is the bug?

**Answer:** The system **fails to separate the publish function from content editing**, while also lacking a **field allowlist** and domain-service guards. You must bind canonical actions to real operations, reject/disallow privileged fields on the content endpoint, and allow publishing only via the `course:publish` policy for the appropriate course/tenant/context.

## Key takeaways

**Function-level authorization determines whether a subject is permitted to execute a business function**, not merely whether they are logged in or can see a UI button. Functions with different impacts—reading, editing, publishing, exporting, deleting, assigning roles, changing policies—require clear canonical actions and authorization rules.

To prevent **BFLA**, the server must route requests to the exact action, enforce **PDP/PEP** across every entry point, maintain **RBAC + ABAC + object/tenant/field scopes**, default to deny when lacking a valid `Permit`, and protect transactions against concurrent role or state changes. Endpoint inventories, auditing, and testing for **zero side effects after denial** provide the proof that function-level permissions are genuinely enforced.

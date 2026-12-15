# Tenant-aware policy: designing tenant-aware authorization policies

## Learning objectives

In a **multi-tenant** application, multiple organizations share a single platform yet must be protected by **independent access boundaries**. Someone with the `admin` role in tenant A is not implicitly allowed to read data, assign roles, or export reports in tenant B. Similarly, someone allowed to call `course:publish` on a course belonging to A must not be able to use that permission for a course in B simply by swapping the ID in the URL.

A **tenant-aware policy** is an authorization policy that **evaluates permissions within a specific tenant scope**, binding **subject–action–resource–context** to the tenant identity, membership/roles in that tenant, relationships to the resource, business conditions, and platform-wide rules that must not be relaxed. This policy forms the basis for decisions; data isolation mechanisms and PEP enforcement turn those decisions into real protection.

This lesson belongs to the **Tenant isolation** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. We practice combining RBAC, ABAC, object-level permissions, tenant scope, policy management, auditing, and access testing.

After this lesson, you will be able to:

1. Explain the difference between **tenant-aware authorization**, physical data partitioning, and frontend-only tenant filtering.
2. Build policies with **per-tenant memberships and roles**, without merging roles across the entire account.
3. Distinguish the **requested tenant**, the **authoritative tenant of the resource**, and the **effective tenant membership**.
4. Coordinate platform-level, tenant-level, object-level, and field-level policies without letting tenants relax mandatory boundaries.
5. Design PIP/PDP/PEP, query guards, transaction guards, RLS, and export/download controls.
6. Handle creation, listing, virtual resources, group sharing, workers, and cross-tenant administration cases.
7. Write a test matrix for **cross-tenant BOLA/IDOR**, role leakage, mis-keyed caches, and fail-open/TOCTOU flaws.

## 1. What is a tenant and what does "tenant-aware" mean?

A **tenant** is a unit of data and administrative separation in a product, such as a company, school, organization, or independent workspace. A single user account can belong to **multiple tenants**, with different roles and resources in each tenant.

Example:

```text
User An (user-17)
  tenant-A: role publisher, assigned to course-42
  tenant-B: role viewer
  tenant-C: no membership

Course:
  course-42 -> tenant-A
  course-99 -> tenant-B
```

If An invokes `course:publish` on `course-42`, the policy may return `Permit` if the course is approved. But when An swaps the ID to `course-99`, the policy must use **the `viewer` membership in tenant B**, not A's `publisher` role.

**Tenant-aware** means the tenant is a **binding security context**, not merely a UI filter field.

### Three easily confused concepts

| Concept | Question answered | Example |
| --- | --- | --- |
| **Tenant identification** | Which tenant is the request/resource referring to? | Path `/tenants/A/courses/42` or `resource.tenantId` |
| **Tenant-aware authorization** | Is the user allowed to perform the action on that tenant's resource? | Role `publisher` **in A**, course belongs to A, approved |
| **Tenant isolation** | Are data and actions in A blocked when the user only has permissions in B? | Queries, APIs, caches, jobs, storage, and DB never cross tenants |

A correct policy paired with a SQL query that forgets to filter by tenant can still leak data; conversely, a proper `tenant_id` filter is **not enough** to allow publishing if the user lacks the action. All layers must work together.

### Tenant ID is not a credential

`X-Tenant-Id: tenant-A` or the path `/tenants/tenant-A` is typically a **target identifier** chosen by the client. The value may be syntactically valid yet **does not prove** the user is a member of A or that the resource belongs to A.

## 2. Threat model: paths for crossing tenant boundaries

Suppose a platform shares a database while storing separate data for multiple schools. A legitimate user in tenant A might attempt to:

1. Replace `courseId` with the ID of a tenant B course.
2. Change the `tenantId` header or path to request B.
3. Send `tenantId=A` in the body while the actual resource belongs to B.
4. Use the `publisher` role in A to call an action on B.
5. Use an unfiltered list/search API to view B's courses or enrollments.
6. Access B's exports/files via guessable IDs or signed URLs.
7. Use a token/cache holding roles from an old tenant after membership was revoked.
8. Create/update records with a payload containing B's `tenantId`.
9. Submit a queue job directly with `isAuthorized=true` so a worker uses infrastructure privileges to read another tenant.
10. Exploit a "global" admin API with overly broad checks to assign roles in any tenant.

Some scenarios are **Broken Object Level Authorization (BOLA/IDOR)**; others are **Broken Function Level Authorization (BFLA)** or mass assignment. A tenant-aware policy must apply at **the exact resource, action, and enforcement point**, not just on one endpoint.

### Safety invariant

> If a subject lacks valid permission for a resource belonging to tenant T, that subject's request **must not return data or cause unauthorized side effects on T's resources**, even if the user is a member or admin of another tenant.

This is the testing principle across APIs, DBs, queues, object storage, and administrative paths.

## 3. Tenant-scoped subject–action–resource–context decision model

An authorization request can be described as:

```text
subject:
  userId = user-17
  authenticated = true
  activeMembership = publisher@tenant-A

action:
  course:publish

resource:
  type = course
  id = course-42
  tenantId = tenant-A
  status = approved
  version = 12

context:
  requestedTenant = tenant-A
  isAssigned = true
  approvalValid = true
  policyVersion = platform-v5 + tenant-A-v9
```

Example policy:

```text
Permit course:publish when:
  authentication is verified
  AND membership(subject, resource.tenantId) is active
  AND publisher ∈ roles(subject, resource.tenantId)
  AND subject is assigned to manage the resource
  AND resource.status == approved
  AND approval is still valid
  AND requestedTenant == resource.tenantId
Otherwise: Deny or unable to evaluate safely
```

**The resource's tenant** is a critical comparison anchor. The tenant the user selects in the UI only helps with routing/display; the policy must load and verify the tenant from the authoritative source of the resource, or of the parent in create operations.

| Component | Tenant attribute | Source to use |
| --- | --- | --- |
| Subject | Membership, per-tenant roles | Verified IAM/membership service |
| Action | Namespace/canonical action | Server-determined route/command |
| Resource | `tenantId` and owner/assignment | Authoritative resource repository |
| Context | Active/requested tenant, approval, policy version | Server + verified sources |
| PEP | Tenant scope of the actual operation | Handler/service/DB guard |

Do not grant `Permit` by comparing two `tenantId` values that both come from the request body, because the user can make them match.

## 4. Process for determining trusted tenant context

**A user can switch tenants in the UI.** This only means "the user wants to operate in that tenant," not that permissions from the previous tenant carry over.

Good flow:

```mermaid
flowchart TD
    A[Request selects tenant A, resource ID] --> B[Authn: verify session/credential]
    B --> C[Load resource from source-of-truth]
    C --> D{Resource belongs to target tenant?}
    D -->|No| X[Deny/hide resource]
    D -->|Yes| E[Load actor's membership + roles in resource's tenant]
    E --> F{Membership active?}
    F -->|No| X
    F -->|Yes| G[PDP: action + object + ABAC + policy]
    G -->|Permit| H[PEP enforces scope/guards]
    G -->|Other than Permit| X
```

### Three tenant IDs to reconcile

| Variable | Definition | Proves permission by itself? |
| --- | --- | --- |
| `requestedTenantId` | Tenant in URL/header/selector | **No** |
| `resourceTenantId` | Tenant stored at the resource's source-of-truth | Must verify source integrity |
| `membershipTenantId` | Tenant where the actor has an assigned membership | Valid only while membership is current/active |

The common condition is:

```text
requestedTenantId == resourceTenantId
AND membership(userId, resourceTenantId).status == active
AND action is granted within resourceTenantId scope
```

Some endpoints omit the tenant from the URL, such as `GET /courses/{id}`. In that case, the resource tenant must be **determined by the backend** before loading membership and evaluating permissions. Never assume the resource belongs to the "current tenant" merely because the session currently holds tenant A.

### Tenant headers supplied by a gateway

If an API gateway attaches verified tenant info, the backend should trust it only when **the gateway strips/overwrites any client-sent headers of the same name**, internal connections are protected, no direct paths bypass the gateway, and semantics are consistent. Even then, the resource's tenant and current membership must still be verified.

## 5. Tenant-scoped RBAC: roles are not account-wide attributes

A common bug:

```ts
// WRONG: roles from any tenant are summed into account-wide roles.
const isPublisher = user.memberships.some(
  m => m.roles.includes("publisher")
);
if (isPublisher) publishCourse(courseId);
```

If An is a publisher in tenant A and a viewer in B, this snippet lets An publish course B when object/tenant guards are missing.

### Correct assignment model

```text
(userId, tenantId) -> roles

(user-17, tenant-A) -> {publisher}
(user-17, tenant-B) -> {viewer}
(user-17, tenant-C) -> {}
```

For a course belonging to B, use only the assignment `(user-17, tenant-B)`.

| Actor | Resource tenant | Effective role in that tenant | `course:publish` |
| --- | --- | --- | --- |
| An | A | publisher | May Permit if ABAC satisfied |
| An | B | viewer | Deny |
| An | C | No membership | Deny |
| Binh, admin A | B | No B membership | Deny |
| Hoa, publisher B | B | publisher | May Permit if ABAC satisfied |

Two tenants may share the role name `admin`, yet have **different scopes**. Role hierarchies must also be bounded: a senior role in A inherits junior permissions **within A's scope**, never carrying permissions over to B.

### Role expiration and suspension

Memberships that are `suspended`, `revoked`, or `expired` must not count as active. Even if a JWT holds the `publisher` role after membership was revoked, the role source used for sensitive authorization must follow the **current validity contract**, rather than blindly trusting long-lived claims.

## 6. Combining RBAC, ABAC, ReBAC, and ACLs under tenant boundaries

A tenant-aware policy does not replace other authorization models; it **sets scope limits** for those models.

| Model | What does it decide? | How must it be tenant-aware? |
| --- | --- | --- |
| **RBAC** | Which candidate actions does the role have? | Role assignment belongs to the resource's tenant |
| **ABAC** | Are owner, status, approval, and time attributes satisfied? | Fetch attributes from the right resource/tenant, not a forged body |
| **ReBAC** | Does the user have an editor/viewer relation via group/course? | Relations and graph scope stay within the appropriate tenant |
| **ACL** | Which principals/groups is the resource shared with? | Verified ACL; do not reuse grants from another tenant |
| **Field-level** | Which columns may be read/written? | Do not return sensitive data outside tenant scope |
| **Function-level** | Can publish/export/assign role be called? | Functions must be granted specifically in the target tenant |

For instance, an instructor has the `teacher` role in A yet is not assigned to course 42; even though the candidate role includes `course:grade`, the **object relationship** is missing so it must Deny.

### Tenant membership is not enough to share all resources

`tenant-A#member@user:an` only proves An has a member relationship in A per policy. It does not automatically allow An to read student emails, edit course 42, or export all reports for A. If a resource is readable by all members, **write an explicit rule** for `course:read_member_visible`, rather than applying a blanket rule to every action.

### Tenant-scoped groups

A `teachers` group in A and a `teachers` group in B must be identified with separate namespaces/IDs. Never merge group memberships across two tenants merely because their names match.

## 7. Platform policies, tenant policies, and combined policies

A product may allow each tenant to customize how courses are managed. However, tenants must never be allowed to erase **platform isolation invariants**.

Example of three layers:

1. **Platform invariants:** tenant boundaries, authentication, prohibition against crossing organization data, protection of admin actions, mandatory auditing.
2. **Tenant policy:** internal roles, approval conditions, editor/publisher permissions, export limits within the tenant.
3. **Resource/context policy:** owner, assignment, course state, field classification, time, and specific approvals.

```text
Final Permit only when:
  PlatformBoundary == Permit
  AND TenantPolicy == Permit
  AND ResourceContextPolicy == Permit
  AND mandatoryObligations can be enforced
```

This is **illustrative policy semantics**. Not every engine natively supports this expression; policy-combining rules and the meanings of `Deny`, `NotApplicable`, and `Indeterminate` must be explicitly configured.

### Tenant policies must not expand platform permissions

If tenant A creates a custom role `content_manager`, that role may map only to actions the platform allows tenants to administer. A tenant admin must not be able to write a rule:

```text
allow if tenantAdmin == true  // ignores all resource.tenantId
```

and break isolation with tenant B. Modifying policies is an **admin action** requiring control: actor, tenant, version, approval, and effective permission diff after the change.

### Incorrect combination leading to privilege expansion

```text
Platform policy: Deny because actor is tenant A, resource is tenant B.
Tenant policy:   Permit because actor is admin in tenant A.
Combine:         pick any Permit -> Permit   (WRONG)
```

If the platform requires **mandatory** tenant isolation, a Permit from a tenant policy **must not override** that Deny. Across different combining mechanisms, test exact behavior rather than assuming "deny overrides" is always active.

## 8. Policy namespaces and tenant administrative permissions

Organizations may create identically named roles like `editor`, `analyst`, or `manager` with different mappings. Represent them as:

```text
tenant-A:role:editor -> {course:read, course:update_content}
tenant-B:role:editor -> {course:read}
platform:role:security_operator -> {security:incident_response}
```

A key containing only `roleName=editor` easily causes **role collision**. When supporting custom roles, distinguish tenant ID and policy version.

### Delegation ceiling

A tenant admin may be granted `membership:assign_role`, but only to assign target roles within the delegated ceiling; they must not:

- Assign `platform:security_operator` or system-wide roles.
- Create roles whose permissions exceed tenant A's scope.
- Build a role hierarchy inheriting invalid global roles.
- Assign roles to tenant B memberships.
- Self-escalate via a profile update endpoint or mass assignment.

Tenant administration does not implicitly mean **reading all personal data in the tenant**. Actions like `grade:read_sensitive`, `report:export_all`, and `support:impersonate` require separate policies.

### Separating tenant administration from platform administration

An account with the `platform_admin` role also needs an explicit permission model. Avoid writing `if (isPlatformAdmin) return Permit` before every check. Multi-tenant operational permissions can be enforced via **dedicated actions, purposes, scopes, time bounds, approvals, and audits**, without merging them into each tenant's business permissions.

## 9. Resource binding: the object's tenant is the central fact

A resource may have multiple client-supplied IDs. What needs protection is not the secrecy of IDs, but **reconciling IDs against the resource's tenant and the subject's permissions**.

Example:

```text
Path: /tenants/tenant-A/courses/course-99
Client header: X-Tenant-Id: tenant-A
Body: {"tenantId": "tenant-A"}

Repository:
  course-99.tenantId = tenant-B
```

The policy must evaluate against the repository: `course-99` belongs to B, so **tenant A permissions must not be used** to access it. `404` may be returned if the API intentionally conceals the existence of another tenant's resources.

### Do not let clients define owner/tenant

A course update endpoint must never use:

```ts
// WRONG: client can arbitrarily change attributes that form permission boundaries.
await courses.update(req.params.courseId, req.body);
```

If the body contains `tenantId` or `ownerId`, **mass assignment** can move the resource to another tenant or forge ownership rights. Use an input allowlist for content fields and a separate, approved action if the product genuinely supports ownership/tenant transfers.

### Changing a resource's tenant is a special action

Do not expose `course:change_tenant` as a routine field update. If migrating data between tenants is supported, determine who is permitted **on both source and destination sides**, consent/authorization, integrity of dependent relationships, files/storage, audit logs, data retention, and transactions/compensation. You cannot simply update one `tenant_id` column and assume all ACLs/jobs/caches adjust automatically.

## 10. Non-existent resources: create and virtual resources

During `course:create`, there is no `course.tenantId` yet to load from the database. Authorization must rely on the **verified parent/collection/virtual resource**.

Example:

```text
subject: user-17
action:  course:create
resource:
  kind: course_collection
  tenantId: tenant-A    # parent from route + verified membership
context:
  departmentId: dept-2  # belongs to tenant-A
  requestedFields: title, description
```

Policy:

```text
Permit course:create when:
  membership(user, tenant-A) is active
  AND user's role in tenant-A permits course:create
  AND user has permission on the collection/department in tenant-A
  AND server sets tenantId=tenant-A itself
  AND input fields are within the allowlist
```

Do not use `{"tenantId":"tenant-B"}` in the body to create a new course under B merely because the client can send JSON. The tenant stored on the record must bind to the **verified parent/tenant**, not an unverified claim.

### Create is not a "for all tenants" permission

If a user is an editor in A, `course:create` in A does not grant permission to create a course in B. The parent/department must also have an authoritative tenant ID to prevent selecting a department belonging to B while claiming tenant A.

## 11. List, search, collections, and query scope

For `GET /courses`, there is no single course to inspect. The policy must yield a **collection scope** or a query restricted by tenant and row/column conditions.

Example:

```sql
SELECT id, title, status
FROM courses
WHERE tenant_id = :verified_tenant_id
  AND status = 'published'
ORDER BY id
LIMIT :limit;
```

`:verified_tenant_id` must come from a verified tenant context, never a client header without membership checks. If only certain courses are visible, also filter by owner/assignment or relationship.

### Pitfall of checking permission once and returning the whole collection

```ts
// WRONG: having the viewer role in A does not mean fetching every course in DB.
if (principal.roles.has("viewer")) {
  return db.courses.findMany({});
}
```

Even when the `viewer` role is valid, the query must filter by tenant and row-level rules. For sensitive fields like student emails, unpublished grades, and internal notes, the response must further enforce **field-level authorization**.

### Pagination, counts, and aggregates

An endpoint `GET /courses?tenant=A` might filter the list properly yet return `totalCount` for the whole database or an aggregate including tenant B. Apply scope to:

- Returned data rows.
- Counts, sums, averages, and pagination metadata.
- Searches, filters, and sorts capable of revealing sensitive attributes.
- Cache keys and corresponding exports.

**Do not assume aggregates are naturally safe data**: small groups or repeated queries can allow inferring another tenant's data.

## 12. Data-layer defense-in-depth: SQL, foreign keys, and RLS

A tenant-aware policy is a business decision; **data mechanisms** are an extra protective layer so queries or repositories do not accidentally access across tenants.

### 12.1. Querying by ID and tenant

```sql
SELECT id, tenant_id, status, version
FROM courses
WHERE id = :course_id
  AND tenant_id = :verified_tenant_id;
```

This is a good example once the tenant is verified. However, do not rely on "no rows returned" as an excuse to skip checks if another repository loads courses without tenant filtering and writes directly.

A safer pattern is a **resource service** that exposes only tenant-scoped operations, rather than expecting every controller to remember to add the filter.

### 12.2. Tenant-bound foreign keys

Suppose a course belongs to tenant A; an assignment must point to a member and course in the **same tenant**. Where the schema supports it, composite foreign keys on `(tenant_id, course_id)` and `(tenant_id, user_id)` prevent a tenant A assignment from accidentally referencing a B course.

```sql
-- Conceptual schema: referenced table must have matching UNIQUE/PK.
CREATE TABLE courses (
  tenant_id TEXT NOT NULL,
  course_id TEXT NOT NULL,
  title TEXT NOT NULL,
  PRIMARY KEY (tenant_id, course_id)
);

CREATE TABLE course_assignments (
  tenant_id TEXT NOT NULL,
  course_id TEXT NOT NULL,
  user_id TEXT NOT NULL,
  PRIMARY KEY (tenant_id, course_id, user_id),
  FOREIGN KEY (tenant_id, course_id)
    REFERENCES courses(tenant_id, course_id)
);
```

This example omits a foreign key checking user membership in the tenant; production systems need full constraints, cascade/revocation rules, and business lifecycle design.

### 12.3. PostgreSQL Row-Level Security (RLS)

RLS can block queries from accessing other tenants' rows at the database layer. **Illustrative PostgreSQL** example:

```sql
ALTER TABLE courses ENABLE ROW LEVEL SECURITY;
ALTER TABLE courses FORCE ROW LEVEL SECURITY;

CREATE POLICY course_tenant_read ON courses
  FOR SELECT
  USING (
    tenant_id =
      NULLIF(current_setting('app.tenant_id', true), '')
  );

CREATE POLICY course_tenant_update ON courses
  FOR UPDATE
  USING (
    tenant_id =
      NULLIF(current_setting('app.tenant_id', true), '')
  )
  WITH CHECK (
    tenant_id =
      NULLIF(current_setting('app.tenant_id', true), '')
  );
```

These policies assume:

- The DB session/transaction has `app.tenant_id` **verified by the server** and set safely, e.g., via `SET LOCAL` inside a controlled transaction.
- The application DB role is not a superuser, does not have `BYPASSRLS`, and table owner/RLS privileges have been reviewed.
- Pooling does not leak tenant config from a prior request to a subsequent request.
- Actual SQL statements/constructs trigger RLS as expected.

**Note on policy combining in PostgreSQL:** multiple *permissive* RLS policies on the same command are normally combined with **OR**. Another broader policy could let tenant B rows slip through even when the tenant policy above is correct. Review **all applicable policies, DB roles, and permissive/restrictive combinations**, and test with the actual application account. When the tenant condition must be mandatory, design RLS so no other permissive policy widens it.

**Crucial point:** a session setting adjustable by the app DB role **does not prove end-user membership**. RLS using `app.tenant_id` is safe only if **the server controls the value placed into the setting** and users cannot run arbitrary SQL under that account. If the app has SQL injection, clients can abuse the DB account's capabilities; RLS does not replace SQL injection prevention and DB privilege separation.

RLS also **does not grant function-level permissions** like `course:publish` or field-level restrictions like `grade:read_private`. It is a row-level access restriction layer.

## 13. TypeScript: modeling a tenant-aware policy

We illustrate two sensitive actions:

- `course:publish`: a publisher in the right tenant, assigned to an approved course.
- `membership:assign_role`: a tenant admin permitted to assign lower roles (`viewer` or `editor`) to memberships **within the same tenant**.

This is an **example policy for learning**, not the policy for every product. Repositories, requests, and audits are hypothetical interfaces; TypeScript types **do not automatically make runtime data trustworthy**.

### 13.1. Data types and commands

```ts
type TenantRole =
  | "viewer"
  | "editor"
  | "publisher"
  | "tenant_admin";

type VerifiedSession = {
  userId: string; // Created only by authentication layer after verification.
};

type TenantMembership = {
  userId: string;
  tenantId: string;
  status: "invited" | "active" | "suspended" | "revoked";
  roles: readonly TenantRole[];
  expiresAtMs: number | null;
  revision: number;
};

type VerifiedActor = {
  userId: string;
  tenantId: string;
  roles: ReadonlySet<TenantRole>;
  membershipRevision: number;
  assignedCourseIds: ReadonlySet<string>;
};

type Course = {
  id: string;
  tenantId: string;
  status: "draft" | "approved" | "published";
  approvalValid: boolean;
  version: number;
};

type TargetMembership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  version: number;
};

type TenantCommand =
  | { action: "course:publish"; resource: Course }
  | {
      action: "membership:assign_role";
      resource: TargetMembership;
      requestedRole: TenantRole;
    };

type Decision =
  | { effect: "Permit" }
  | { effect: "Deny"; reason: string };
```

`VerifiedSession` must come from authentication; per-tenant roles are loaded from the membership source, never trusting `roles` in a JSON body. `requestedRole` is a **proposed value** requiring validation and delegation ceiling checks; having a valid string does not imply permission to grant that role.

### 13.2. Loading the actor for the resource's tenant

```ts
async function loadActorForTenant(
  session: VerifiedSession,
  tenantId: string,
): Promise<VerifiedActor | null> {
  const membership = await membershipRepo.findCurrent(
    session.userId,
    tenantId,
  );
  if (!membership) return null;

  const now = Date.now();
  if (
    membership.userId !== session.userId ||
    membership.tenantId !== tenantId ||
    membership.status !== "active" ||
    (membership.expiresAtMs !== null &&
      membership.expiresAtMs <= now)
  ) {
    return null;
  }

  // Assignment is server-side data within the exact tenant.
  const assignedCourseIds = await assignmentRepo
    .activeCourseIdsForUser(session.userId, tenantId);

  return {
    userId: session.userId,
    tenantId,
    roles: new Set(membership.roles),
    membershipRevision: membership.revision,
    assignedCourseIds: new Set(assignedCourseIds),
  };
}
```

If the membership source/PIP times out, callers must **handle technical errors fail-closed**, never defaulting to a `publisher` membership. If `assignmentRepo` returns IDs from another tenant due to corrupted data, the repository/PIP must ensure assignment records are bound to the right tenant; never accept inconsistent sources.

### 13.3. PDP checking function + tenant + resource

```ts
function decideTenantCommand(
  actor: VerifiedActor,
  command: TenantCommand,
): Decision {
  if (command.resource.tenantId !== actor.tenantId) {
    return { effect: "Deny", reason: "CROSS_TENANT" };
  }

  switch (command.action) {
    case "course:publish": {
      const course = command.resource;
      const allowed =
        actor.roles.has("publisher") &&
        actor.assignedCourseIds.has(course.id) &&
        course.status === "approved" &&
        course.approvalValid;

      return allowed
        ? { effect: "Permit" }
        : { effect: "Deny", reason: "NOT_ELIGIBLE_TO_PUBLISH" };
    }

    case "membership:assign_role": {
      const allowedTargets: ReadonlySet<TenantRole> =
        new Set(["viewer", "editor"]);

      const allowed =
        actor.roles.has("tenant_admin") &&
        command.resource.status === "active" &&
        allowedTargets.has(command.requestedRole);

      return allowed
        ? { effect: "Permit" }
        : { effect: "Deny", reason: "ROLE_TARGET_NOT_DELEGABLE" };
    }

    default:
      return { effect: "Deny", reason: "UNKNOWN_ACTION" };
  }
}
```

The PDP here is a pure function assuming backend-verified inputs. It does not handle **global support exceptions**, content field permissions, or multi-valued role assignments: those business cases require separate policies and commands.

Enforcing the platform policy that **prevents tenants from self-escalating** must still occur at the policy composition/tenant role definition layer. In products with custom roles, check not only the name `editor` but also the **effective permissions** of the target role.

## 14. PEP at the API: distinguishing requested tenant from actual tenant

Illustrative publish handler:

```ts
async function publishCourse(
  req: RequestContext,
  res: ResponseContext,
) {
  const session = await authn.requireVerifiedSession(req);
  if (!session) return res.sendStatus(401);

  let course: Course | null;
  let actor: VerifiedActor | null;

  try {
    // Client-chosen resource ID is only a target.
    course = await courseRepo.findById(req.params.courseId);
    if (!course) return res.sendStatus(404);

    // Tenant in URL must match the resource's authoritative tenant.
    if (course.tenantId !== req.params.tenantId) {
      return res.sendStatus(404);
    }

    // Membership is resolved in the resource's tenant,
    // never using another tenant's role from the session.
    actor = await loadActorForTenant(session, course.tenantId);
  } catch {
    await auditAuthzUnavailable(req, "TENANT_ATTRIBUTE_SOURCE_ERROR");
    return res.sendStatus(503);
  }

  if (!actor) return res.sendStatus(404);

  const decision = decideTenantCommand(actor, {
    action: "course:publish", // Server fixes the action.
    resource: course,
  });

  if (decision.effect !== "Permit") {
    await auditAuthzDenied(req, "course:publish", course.id);
    return res.sendStatus(403);
  }

  // Mandatory contract: verify membership/role, assignment,
  // policy version, tenant, approval, status, and version at commit.
  const result = await courseRepo.publishWithTenantGuards({
    actorId: actor.userId,
    tenantId: course.tenantId,
    courseId: course.id,
    expectedVersion: course.version,
    expectedMembershipRevision: actor.membershipRevision,
    requiredAction: "course:publish",
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);
  if (result !== "published") return res.sendStatus(503);

  await auditAuthzApplied(req, "course:publish", course.id);
  return res.sendStatus(204);
}
```

**Read the code carefully:** naming a method `publishWithTenantGuards` or passing `expectedMembershipRevision` **is not an automatic guarantee**. The repository/service must **actually enforce authorization and business state conditions at commit time**. If role, approval, or assignment changes between initial evaluation and write time, the operation must not commit against current policy.

For APIs without a tenant in the URL, omit comparing against `req.params.tenantId` and take the tenant from the resource; you must still load membership in **that tenant**. For create operations, derive scope from parent/collection as in Section 10.

### Never ignore indeterminate/error states

Never write `if (decision.effect !== "Deny") publish()`. Only a valid `Permit` may proceed; `NotApplicable`, `Indeterminate`, and PDP/PIP errors must be handled with zero unauthorized side effects.

## 15. Transaction guards, TOCTOU, and membership revocation

A tenant-aware policy valid at time `t1` can be invalidated by an event at `t2`:

```text
t0: An is publisher in tenant A; course-42 approved, assigned.
t1: PDP returns Permit for course:publish.
t2: Admin revokes publisher or cancels approval.
t3: Old request updates course.status=published.
```

This is a **time-of-check/time-of-use (TOCTOU)** vulnerability if authorization is checked only before the transaction.

A SQL guard on the resource:

```sql
UPDATE courses
SET status = 'published',
    version = version + 1
WHERE id = :course_id
  AND tenant_id = :verified_tenant_id
  AND status = 'approved'
  AND version = :expected_version;
```

This SQL statement **does not yet check current role, assignment, and approval**; it only constrains the row's status/tenant/version. If the role/approval source lives in another database, an appropriate **consistency, revision, transaction/lease, or re-verification contract** is needed. You cannot simply say "it was checked earlier" if policy requires immediate revocation.

### When role/tenant is revoked

If a user is removed from tenant A, caches, JWT role claims, pending jobs, and open WebSockets must obey the **revocation timing contract**. Policy must define:

- When revocation takes effect.
- Which actions require real-time or revision checks.
- TTL/cache invalidation.
- How in-flight operations between check and commit are blocked.
- Which historical items remain readable under contract.

Never promise "instant revocation" when caching infrastructure reads stale records for an uncontrolled duration.

## 16. Policy versioning, caching, and per-tenant rollout

A platform may deploy a shared policy `platform-v5` and tenant A's policy `tenant-A-v9`. When one tenant changes its policy, other tenants should not be affected outside announced platform changes.

### Caches need complete keys

```text
Unsafe:
  cache(userId, action)

Safer per decision semantics:
  cache(
    subjectId,
    tenantId,
    action,
    resourceKind,
    resourceId,
    resourceStateRevision,
    membershipRevision,
    platformPolicyVersion,
    tenantPolicyVersion,
    contextFingerprint
  )
```

This is an example key structure; not every policy needs every field. **Any attribute affecting the outcome must be reflected or invalidated**, including owner, approval, group relations, and expiration.

A cached `Permit` for `course-42` in tenant A must not be reused for `course-99` in B. A cached response for a publisher must also not be reused for a viewer if it contains privileged data.

### Versioned rollouts

- Diff effective permissions before/after policy changes.
- Verify tenant customization does not widen permissions beyond platform invariants.
- Audit creating actor, reviewer, and activation timestamp.
- Verify instances/workers receive the right policy version.
- Have a rollback strategy that **does not accidentally restore permissions revoked due to an incident**.
- Define fallback behavior when PAP/PDP or policy bundles fail.

**Tenant policies must not automatically "pick" an older, more permissive version** when the new version is unavailable.

## 17. Legitimate cross-tenant access: exceptions must be explicit

Some products allow **document sharing between two tenants** or a support team handling a case. That is no excuse to drop the tenant boundary.

### External collaboration

A safe model can use:

```text
share:
  ownerTenant = tenant-A
  guestPrincipal = user-17@tenant-B
  resource = document-42
  allowedActions = {document:read}
  expiresAt = ...
  revoked = false
```

The PDP must verify the **specific sharing evidence**, action, resource, owner tenant, guest principal, expiration, and revocation state. An invite link or wrong-scope share token must not be usable to edit or delete resources.

### Platform support and break-glass

If operations staff are allowed to access another tenant during support or emergencies, define a separate action/scope, e.g., `support:read_ticket_scoped_data`, along with:

- Strongly authenticated operator/workload.
- Valid ticket/case, purpose, and tenant/resource scope.
- Expiration, least privilege, and approval when policy requires.
- Access auditing and anomaly monitoring.
- Never silently turning a support role into a permanent tenant admin.

**An exception is a reviewed policy**, not `if (isInternal) return true`.

## 18. Workers, jobs, queues, and export/download

Tenant isolation can break even after HTTP handlers are protected.

For instance, a user requests a report export for tenant A, and the worker receives:

```json
{
  "actorId": "user-17",
  "tenantId": "tenant-A",
  "dataset": "all-enrollments",
  "isAuthorized": true,
  "columns": ["studentId", "email", "grade"]
}
```

**Do not trust** `isAuthorized=true` in the message. Workers run with service credentials able to access multiple tenants, easily becoming a **confused deputy** if they fail to preserve the requester's authorization.

### Checks at each stage

| Stage | Check |
| --- | --- |
| Enqueue `report:export` | Does the actor have permission for the action, dataset, and row/field scope in the tenant? |
| Worker start | Does the job have a trusted delegation, scope, TTL, and still-valid authorization? |
| SQL/ORM | Query retrieves only rows/columns within the tenant and granted assignments |
| File generation | File is tagged with tenant, owner, classification, and retention |
| Download `report:download` | Does the downloader still have permission for the **specific file**, or a valid scoped/time-bound capability? |
| Callback/webhook | Never send tenant A data to a tenant B endpoint outside policy |

If a job was enqueued while the user had permission yet executes after membership was revoked, the system needs a clear policy: **re-evaluate**, **bounded delegation**, or **cancel job**. Never default to letting all jobs run indefinitely on enqueue-time permissions.

### Storage prefixes are not authorization

A key like `tenant-A/reports/file-77.csv` organizes data but does not prove who is allowed to download it. Object storage permissions, signed URLs, download gateways, and file ownership must still be designed by tenant and expiration.

## 19. Entry points that must uphold the same tenant-aware policy

| Entry point | Common risk | Protection required |
| --- | --- | --- |
| REST GET/PATCH/POST | Forged tenant header/path, swapped object ID | Resolve resource tenant, member, action |
| GraphQL | Mutations/nested resolvers omit tenant filter | Guard resolvers and fields/resources |
| WebSocket | Stale session role after tenant switch | Sensitive messages carry appropriate context |
| Internal RPC | Caller holds only service credentials | Authenticate workload and user/action delegation |
| Worker/queue | Forged tenant message, stale grant | Validate scope and permission state |
| Batch API | One item from B inside an A batch | Evaluate per object or all-or-nothing policy |
| CLI/support tool | System-wide admin without scope limits | Specific actions and auditing |
| Search/index | Multi-tenant index, query omits filter | Tenant-aware search, metadata, and caches |
| CDN/cache | Private response reused across tenants | Partition caches by tenant/subject/scope |
| Export/download | Guessable file IDs | Dedicated file permissions, TTL, and owner tenant |

### GraphQL and DataLoader

A GraphQL request may load courses by ID via DataLoader. If the loader's cache uses only `courseId` when IDs are not global, or the permission-checking context is not tied to the requester, a resolver may reuse out-of-scope data. Inspect **identity of cached objects**, keys, request isolation, and resolver/domain permissions.

### Batch operations

If 10 resources are submitted for publishing and one belongs to tenant B, checking only the first item is wrong. Define **all-or-nothing** or **per-item** semantics and prove no unauthorized object is modified or disclosed out of scope.

## 20. Auditing tenant-aware decisions

An audit record should answer **which actor, in which tenant, on a resource belonging to which tenant**, using which role/policy version, and the actual outcome.

```json
{
  "timestamp": "2026-11-28T09:30:00Z",
  "actorId": "user-17",
  "requestedTenantId": "tenant-A",
  "resourceTenantId": "tenant-B",
  "action": "course:publish",
  "resourceType": "course",
  "resourceId": "course-99",
  "membershipScope": "tenant-A:publisher",
  "platformPolicyVersion": "platform-v5",
  "tenantPolicyVersion": "tenant-B-v3",
  "authorizationDecision": "Deny",
  "reasonCode": "CROSS_TENANT",
  "executionOutcome": "NotExecuted",
  "traceId": "req-abc123"
}
```

This is an example. Do not log tokens, secrets, sensitive student content, or full payloads. Viewing tenant metadata in logs also requires access restrictions and retention per policy.

### Decision vs. execution outcome

A request may receive `Permit` from the PDP yet hit `Conflict` in the transaction because the role was revoked before commit. Audit should record **Permit + Conflict**, not Applied. PIP failures should distinguish infrastructure errors from genuine permission Denies.

### Signals to monitor

- Spikes in `CROSS_TENANT` or requests repeatedly changing object IDs.
- An account using a role from tenant A to call functions in B.
- Worker exporting rows not matching the approved tenant.
- Cache hits returning cross-tenant decisions/responses.
- New tenant policy unexpectedly expanding effective permissions.
- DB/event side effects occurring after authorization denied.
- Membership revocation lag exceeding SLA.

## 21. Common tenant-aware policy design mistakes

### 21.1. Trusting client-selected tenant as proof

`req.headers["x-tenant-id"]` is passed straight into RLS/queries without checking membership. **Fix:** treat tenant ID as a target; verify membership and resource tenant from trusted sources.

### 21.2. Merging roles across all tenants

A user is `publisher` in A and `viewer` in B, and code runs `hasRole("publisher")` account-wide. **Fix:** `hasRole(user, "publisher", resource.tenantId)` with active membership.

### 21.3. UI-only filtering

The frontend shows only tenant A courses, yet `GET /courses/99` returns course B. **Fix:** server-side PEP + repository/query scoping.

### 21.4. Object belongs to tenant B while body claims A

The PDP compares `req.body.tenantId == req.params.tenantId` and Permits. **Fix:** obtain object's tenant from the authoritative repository.

### 21.5. Custom tenant policy overriding platform invariants

A tenant admin creates an `allow all` rule and the engine combines with "any Permit wins." **Fix:** mandatory platform boundaries; tenant rules can only narrow or operate within approved ceilings.

### 21.6. Role hierarchy crossing namespaces

Role `tenant-A:manager` inherits a platform role or tenant B role via a mistaken edge. **Fix:** validate graph/scope; check effective-permission diffs before activation.

### 21.7. SQL checking only role without checking tenant

A service sees `publisher` and executes `UPDATE courses SET status='published' WHERE id=?`. **Fix:** both policy and DB guards enforce tenant, version, state, and action.

### 21.8. Creating resources with body tenantId

Editor A sends `{"tenantId":"tenant-B"}` on create. **Fix:** bind tenant from verified parent/collection; forbid altering boundaries via DTOs.

### 21.9. Unpartitioned caches across tenants

Cached `Permit(user, action)` from tenant A is applied to resource B. **Fix:** full binding to tenant/resource/policy/revision and invalidation.

### 21.10. Workers using service accounts as a bypass

The API blocks exporting B, yet the queue accepts a job with `tenantId=B` and the worker reads the entire DB. **Fix:** verify delegation at the worker along with query scopes and field restrictions.

### 21.11. Letting tenant admins assign any role

Admin A grants themselves `platform_admin` or a role in B. **Fix:** delegation ceiling, self-escalation checks, and target role/namespace policies.

### 21.12. Testing only API status while ignoring side effects

The API returns `403`, yet a job was enqueued or B's DB was updated. **Fix:** negative tests must assert **no rows/events/files/jobs were modified without authorization**.

## 22. Tenant-aware policy test matrix

Illustrative fixture:

```text
User An:
  tenant-A -> publisher; assigned course-42
  tenant-B -> viewer
  tenant-C -> no membership

User Binh:
  tenant-A -> tenant_admin

Resources:
  course-42 -> tenant-A, approved, assigned to An
  course-43 -> tenant-A, draft, assigned to An
  course-99 -> tenant-B, approved
  member-21 -> tenant-A, viewer
  member-98 -> tenant-B, viewer
```

### 22.1. Decision tests

| Actor | Action | Resource/condition | Expected |
| --- | --- | --- | --- |
| An | `course:publish` | Course 42, tenant A, approved/assigned | May Permit |
| An | `course:publish` | Course 43, tenant A, draft | Deny |
| An | `course:publish` | Course 99, tenant B | Deny (role in B is viewer only) |
| An | `course:publish` | Course in tenant C | Deny (no membership) |
| Binh, admin A | `membership:assign_role` | Member 21 tenant A → viewer | May Permit |
| Binh, admin A | `membership:assign_role` | Member 21 → platform admin | Deny |
| Binh, admin A | `membership:assign_role` | Member 98 tenant B | Deny |
| An, publisher A | `report:export_all` | Dataset A, lacks action | Deny |
| Tenant A user | `course:create` | Parent belongs to tenant B | Deny |
| An | `course:publish` | Course 42, publisher revoked | Deny per effective time |
| An | `course:publish` | PDP/PIP timeout | Do not execute |
| Tenant A custom policy | Opens read access to tenant B | Any B resource | Blocked by platform invariant |

### 22.2. Real API path tests

```text
Given: An publisher tenant A, viewer tenant B
When:  An POST /tenants/B/courses/course-99/publish
Then:  API denies or conceals course
And:   course-99 unchanged, no CoursePublished event

Given: An has publisher A, course-42 approved
When:  An POST /tenants/A/courses/course-42/publish
Then:  server loads publisher membership in A
And:   if approval/assignment still valid, course is published

Given: Binh is tenant_admin A
When:  Binh PATCHes role of member-98 belonging to tenant B
Then:  API denies/conceals target
And:   membership B unchanged, no RoleAssigned event

Given: User A calls GET /tenants/A/courses?filter=all
When:  collection is returned
Then:  no courses from tenant B
And:   totalCount/pagination also scoped to A

Given: An's role in tenant A is revoked before commit
When:  publish request with stale Permit tries to write
Then:  guard denies or returns conflict per policy
And:   no CoursePublished event
```

### 22.3. Fault/concurrency cases

1. JWT contains stale publisher role while membership A is revoked.
2. Different APIs use different policy versions.
3. Header says tenant A while resource repository says tenant B.
4. Tenant policy returns Permit while platform invariant returns Deny.
5. Resource repo/PIP times out or response lacks tenant ID.
6. Cached Permit from A is reused for B.
7. Batch contains both course A and course B.
8. Worker uses service account and job lacks valid delegation.
9. Connection pool RLS context leaks from request A to B.
10. Course owner/tenant/approval changes between check and commit.
11. GraphQL nested resolvers and search indices omit tenant filters.
12. Export file A is downloaded by viewer B.
13. Tenant admin creates role hierarchy pointing to global permissions.
14. Tenant B invitation is still pending while client selects tenant B.
15. Signed share/capability is expired or revoked.

**Negative results must verify actual data and side effects**, not just HTTP status.

## 23. TypeScript / Vitest test example

The following snippets illustrate **PDP unit tests**. Actor/course variables are fixtures built to match the data-source contract; integration tests must verify that resolvers do not accept roles/tenants directly from clients.

```ts
import { expect, it } from "vitest";

const actorA: VerifiedActor = {
  userId: "user-17",
  tenantId: "tenant-A",
  roles: new Set(["publisher"]),
  membershipRevision: 8,
  assignedCourseIds: new Set(["course-42"]),
};

const courseA: Course = {
  id: "course-42",
  tenantId: "tenant-A",
  status: "approved",
  approvalValid: true,
  version: 12,
};

const courseB: Course = {
  ...courseA,
  id: "course-99",
  tenantId: "tenant-B",
};

it("permits publisher only for assigned course in own tenant", () => {
  expect(decideTenantCommand(actorA, {
    action: "course:publish",
    resource: courseA,
  }).effect).toBe("Permit");

  expect(decideTenantCommand(actorA, {
    action: "course:publish",
    resource: courseB,
  }).effect).toBe("Deny");
});

it("does not treat tenant admin as global admin", () => {
  const tenantAdminA: VerifiedActor = {
    ...actorA,
    roles: new Set(["tenant_admin"]),
  };

  expect(decideTenantCommand(tenantAdminA, {
    action: "course:publish",
    resource: courseA,
  }).effect).toBe("Deny");

  expect(decideTenantCommand(tenantAdminA, {
    action: "membership:assign_role",
    resource: {
      userId: "user-98",
      tenantId: "tenant-B",
      status: "active",
      version: 2,
    },
    requestedRole: "viewer",
  }).effect).toBe("Deny");
});
```

### Integration tests must prove no-side-effect

A REST fixture can send requests with real tokens issued by the test auth layer, then compare:

```text
before:
  course-99.status = approved
  course-99.version = 12
  outbox CoursePublished(course-99) = 0

action:
  POST /tenants/B/courses/course-99/publish
  An's session has publisher in A, viewer in B

after:
  status/version unchanged
  no new CoursePublished
  no unauthorized jobs/emails/files
  audit records Deny or conceals resource per contract
```

RLS tests should run using **the actual application database role**, not a superuser account that can bypass RLS; also simulate connection pool reuse between tenants A and B.

## 24. Hands-on exercise

A multi-tenant training platform has three organizations:

```text
Tenant A:
  user An: publisher, assigned course-42
  user Binh: tenant_admin
  course-42: approved

Tenant B:
  user An: viewer
  user Hoa: editor, assigned course-99
  course-99: draft

Tenant C:
  user An: no membership
```

The system has REST, GraphQL, an export worker, and a PostgreSQL database storing multiple tenants in shared tables.

Complete the following:

1. **Write a per-tenant membership table**, explicitly noting `roleName` per tenant and grant expiration.
2. **Design PDP inputs** for `course:publish` on courses 42 and 99; distinguish path tenant, resource tenant, and membership.
3. **Write RBAC + ABAC policies** for `course:publish`, `course:update_content`, and `membership:assign_role` covering assignments, approvals, and target roles.
4. **Design policy layering:** what are the platform invariants that tenant policies cannot override? Which rules may tenant A customize?
5. **Design create/list APIs:** create a course in tenant A's collection, and list with row/field scope and tenant-scoped pagination metadata.
6. **Design RLS/query guards:** prove the app database role cannot bypass; connection pools do not retain the previous request's tenant setting.
7. **Design the export worker:** tenant scope, dataset/fields, delegation, revocation timing, and download permissions.
8. **Write at least 12 tests** covering cross-tenant ID, missing membership, wrong-tenant role, forged header, tenant custom `allow all` rule, stale cache, role revocation, GraphQL, batch, RLS, and TOCTOU.
9. **Audit template:** actor, requested tenant, resource tenant, action, policy version, decision/outcome, trace ID, and reason code without leaking sensitive data.
10. **Analyze a legitimate exception:** if a document is shared with a user from another tenant, what additional evidence and limits are needed to Permit without breaking tenant isolation?

### Self-check

**Scenario:** An has the `publisher` role in tenant A and `viewer` in tenant B. The endpoint `POST /tenants/B/courses/course-99/publish` pulls `publisher` from An's account-wide role list, sees path tenant B and body `{"tenantId":"B"}` match, and allows publishing course 99.

**Answer:** This is a **tenant-aware authorization** flaw: the code used another tenant's role and trusted client-supplied tenant IDs instead of checking **resource tenant** alongside **membership in tenant B**. The `publisher` role in A does not permit publishing in B. The PEP must load the resource from the source-of-truth, verify An's `viewer` membership in B, and evaluate action and ABAC rules; the result is `Deny` with no writes to course 99.

## Key takeaway

**A tenant-aware policy is not merely adding `WHERE tenant_id = ...` or an "active tenant" flag in the UI.** It binds permissions to the **authoritative tenant of the resource**, **active membership/roles within that tenant**, the **specific business action**, and **resource/context conditions**.

A robust architecture combines **platform invariants + tenant policies within allowed ceilings + object/field scope**, enforced via **PIP/PDP/PEP**, server-side query and transaction guards, and supporting RLS/data structures. Tenant A's admin does not become B's admin; custom policies must never relax platform boundaries; JWTs/headers/caches/workers are never proof of permission on their own. **Fail closed, versioning, auditing, and cross-tenant/no-side-effect testing** are essential to prove tenant isolation is genuinely enforced.

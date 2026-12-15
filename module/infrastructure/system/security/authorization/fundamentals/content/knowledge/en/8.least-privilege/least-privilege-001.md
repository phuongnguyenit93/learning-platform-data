# Minimum necessary permission: granting the exact minimum permissions required

## Learning objectives

**Minimum necessary permission** is the application of the principle of **least privilege**: each user, service account, or process is granted only **the permissions needed to perform an assigned task**, within **the appropriate resource scope** and for **the required duration**. When the task changes or ends, the permissions must be adjusted or revoked.

For example, a grader needs to view submissions and record grades for the courses they are assigned to. That person **is not thereby allowed** to export gradebooks for the entire tenant, modify other instructors' roles, delete courses, or read data from a neighboring tenant. Every additional permission expands the potential for abuse, the blast radius if an account is compromised, and the scope of impact when an application has a vulnerability.

After studying this lesson, you will be able to:

1. Explain "minimum necessary permission" and distinguish it from **deny by default**, identity authentication, and separation of duties.
2. Evaluate permissions based on **subject, action, resource, and context**, rather than simply asking "what role does the user have?".
3. Design least-privilege access across **actions, objects, tenants, data, conditions, and time bounds** using RBAC combined with ABAC.
4. Enforce permission boundaries on the server for APIs, list queries, background tasks, and service accounts.
5. Establish processes for granting/revoking permissions, auditing, and testing to detect over-broad grants or missing enforcement.

## 1. What does "minimum necessary" mean?

The principle can be framed as a question:

> For the **specific task currently being performed**, **which exact actions** does the subject need to be allowed to take, **on which resources**, **under what conditions and within what time window**?

A permission is often modeled as a set of conditions:

```text
Permission = (action, resource scope, conditions)
Grant      = (subject/role, permission, validity, delegation rules)

authorize(subject, action, resource, context) -> Permit | Deny
```

Some systems represent a permission as a string like `course:update`, while others define permissions with attached scopes or policies. Regardless of the representation, the core question remains **what impact that permission allows on which data**.

Suppose we need to grant permissions to teaching assistant An in tenant A:

| Grant option | Assessment |
| --- | --- |
| `platform_admin` system-wide | Too broad: grants cross-tenant and out-of-scope permissions |
| `tenant_admin` of A | Still too broad: can manage members, settings, and roles |
| `teacher` across all of tenant A | May be too broad if An is only assigned to one course |
| `submission:read` and `submission:grade` on `course-42` in tenant A | Better suited to grading, provided that matches the assigned task |
| Also granting `grades:export_all` and `membership:assign_role` | Unnecessary for routine grading work |

**Least privilege does not mean "as few permissions as possible at all costs."** An overly narrow policy can prevent legitimate work from being done. The goal is **enough permission to complete the approved task, without excess capability**.

### Why is this principle needed?

- **Reduce blast radius:** a compromised teaching assistant account only affects the assigned resources rather than the entire tenant.
- **Reduce authorization bugs:** a new feature does not accidentally inherit unrelated administrative permissions.
- **Improve auditability:** it is easy to explain why a role needs each permission.
- **Simplify revocation:** a single permission or scope can be removed without locking the entire account.
- **Reduce residual privilege:** someone who switches teams or finishes a project does not retain privileges from past tasks forever.

This is a design principle, not a guarantee that no vulnerabilities remain. Even a narrow permission can be abused if an API enforces it improperly, skips tenant checks, or returns too many data fields.

## 2. Distinguishing least privilege from related concepts

| Concept | Core question | Relationship to minimum necessary permission |
| --- | --- | --- |
| **Authentication** | Who is sending the request? | Verifies identity, but does not decide what actions are allowed |
| **Authorization** | Is the subject allowed to perform this action on this resource in this context? | Where minimum necessary permission policies are evaluated |
| **Least privilege** | Is the set of granted and used permissions strictly what is needed? | Design and operational principle for permissions |
| **Deny by default** | If no valid allow rule is found, what does the system do? | Denying by default prevents undeclared permissions from opening automatically |
| **Separation of duties** | Which sensitive steps must be performed by independent subjects? | Prevents one person from simultaneously holding conflicting capabilities |
| **Need to know** | Does the subject need to know specific data to do their job? | An important criterion when restricting read permissions |
| **Defense in depth** | What protective layers exist if one layer fails? | PEP, transaction guards, row-level security, and auditing support least privilege |

For example, requiring MFA strengthens **authentication** assurance for an admin action, but does not replace checking `membership:assign_role`. Someone who has passed MFA still must not be allowed to assign system-wide roles to themselves if policy forbids it. Similarly, applying `deny by default` prevents new actions from being automatically permitted, yet you still must ensure existing granted roles are not overly broad.

## 3. Six dimensions for narrowing a permission

A system that merely states "the editor role has the update action" has not necessarily implemented least privilege. To know how narrow a permission truly is, multiple dimensions must be considered together:

| Constraint dimension | Question | Least-privilege example |
| --- | --- | --- |
| **Action** | Which operation is allowed? | `document:comment` instead of `document:delete` |
| **Resource/object** | Which object may be acted upon? | Only `doc-42` or assigned documents |
| **Tenant/namespace** | Within which organization/scope? | Tenant A, not every tenant |
| **Data/field** | Which fields may be viewed or modified? | View aggregate grades, not export individual student emails and scores |
| **Context/conditions** | When is the request valid? | Only edit drafts; recent MFA for exporting sensitive data |
| **Time bound** | How long is the permission valid? | During the grading period, expiring after the approved date |

These dimensions **must be evaluated together**. A `course:update` permission scoped only to `course-42` can still be too broad if the API allows modifying `ownerId` or `status`. A `grades:export` permission in tenant A can still be too broad if it is not restricted to the courses the user is responsible for.

### Example: three levels of granting permissions

Suppose a teaching assistant needs to enter comments on submissions in `course-42`:

```text
Granted too broadly:
  { action: "*", resource: "*", tenant: "*" }

Narrower, but still insufficient:
  { action: "submission:*", resource: "tenant-A/*" }

Matched to the task:
  { action: "submission:comment",
    resource: "course-42/submissions/*",
    tenant: "tenant-A",
    conditions: { assignedTeachingAssistant: true },
    expiresAt: "2027-01-31T23:59:59Z" }
```

This is an **illustrative policy pattern**, not a standard syntax applicable directly to every policy engine. In practice, expiration dates, membership, assignment relationships, and resource scopes must be managed from trusted data sources.

## 4. Deriving least privilege from real tasks

Start from **business tasks**, not from an existing list of roles.

For example, consider a multi-tenant learning platform with the following tasks:

| Task | Required actions | Appropriate resource/scope | Unnecessary accompanying permissions |
| --- | --- | --- | --- |
| Learner views assigned lessons | `course:read`, `lesson:read` | Enrolled courses and published lessons | `course:update`, `student:export_all` |
| Teaching assistant comments on submissions | `submission:read`, `submission:comment` | Submissions of assigned classes | `submission:delete`, `membership:assign_role` |
| Instructor grades submissions | `submission:read`, `submission:grade` | Assigned courses, submissions in valid status | `grades:export_all`, `tenant:update_settings` |
| Publication lead publishes course | `course:publish` | Approved courses within the tenant | `course:delete`, `policy:update` |
| Academic staff exports reports | `report:export` | Permitted dataset, time range, and columns | `system:read_all`, `membership:assign_role` |
| Tenant admin invites members | `membership:invite` | Only the tenant they administer | `platform:manage_tenants`, `policy:publish_global` |

Naming actions in the `resource:verb` format makes communication easier, but it only works when actions are defined and used consistently across all execution paths.

### Split actions when consequences differ

Do not assume that having `read` implies `export`, having `update` implies `publish`, or having `invite` implies `assign_role`.

For example, `grades:read_summary` only returns the class average, whereas `grades:export_individual` returns every student's individual score list. Those two permissions differ dramatically in data exposure. Likewise, `course:update_content` differs from `course:change_owner`, even though both write data.

Split actions when there are differences in **authorized audience, sensitivity level, approval workflow, data scope, or business impact**. Avoid creating separate actions for pure UI buttons if they genuinely represent the same business capability.

## 5. RBAC as the baseline; ABAC and object-level permissions as constraints

### 5.1. RBAC restricts action sets by role

**Role-Based Access Control (RBAC)** maps roles to business-meaningful permission sets.

Example:

```yaml
roles:
  viewer:
    - course:read
  editor:
    - course:read
    - course:update
  publisher:
    - course:read
    - course:publish
  tenant_admin:
    - membership:invite
    - membership:assign_limited_role
```

This is an illustrative configuration. `tenant_admin` is restricted to the two listed actions and **does not automatically include global admin privileges**. Different roles can be granted the same action under different scopes.

### 5.2. Roles must be tenant-scoped

In a multi-tenant system, An may be an `editor` in tenant A but only a `viewer` in tenant B. If the application stores and checks a simple account-wide flag `isEditor = true`, An could accidentally modify courses in tenant B.

Membership should be represented with scope:

```text
subject u-17:
  tenant-A -> roles: [editor]
  tenant-B -> roles: [viewer]
```

When checking `course:update` on `course-42`, the server verifies that the course belongs to tenant A and retrieves **u-17's roles within tenant A**. Never use roles from another tenant to grant access.

### 5.3. ABAC restricts by attributes and context

**Attribute-Based Access Control (ABAC)** adds conditions from the subject, resource, action, and context.

For example, `course:update` is permitted only when:

```text
subject belongs to the course's tenant
AND subject has role editor in that tenant
AND course.ownerId == subject.id
AND course.status == "draft"
AND action == "course:update"
```

RBAC allows an editor to *be considered* for update access; ABAC binds the update to the exact **object, owner, and status**. If any one condition evaluates to false, deny the request.

### 5.4. Object-level permissions cannot be replaced by resource-type permissions

Within the same tenant A, An owns `doc-42` and Binh owns `doc-43`. An's `document:update` permission is not enough to edit Binh's document if the policy requires ownership.

Relationships such as owner, collaborator, manager, reviewer, or project team member must be checked on the **actual resource**, using trusted backend data. Skipping this step easily causes **Broken Object Level Authorization (BOLA/IDOR)**: an attacker changes an ID to access an unauthorized object.

## 6. "Right-sized" access for resources that do not yet exist

Least privilege also applies to **logical/virtual resources** and creation actions. For example, an instructor wants to create a course when no `courseId` exists yet. Instead of granting permission to create any course anywhere, the system evaluates:

```text
subject = instructor u-17, member of tenant A
action = course:create
resource = course_collection(tenant=A, department=dept-3)
context = { visibility: "private" }

Permit if u-17 is allowed to create within dept-3 in tenant A
```

After creation, permissions apply to the newly created resource—for example, allowing content edits only while in `draft` status. **Create permission does not implicitly grant permission to publish, transfer ownership, or delete all objects of the same type.**

For aggregate reports or search result sets, permission to invoke `report:export` or `document:list` must also be restricted by **rows, columns, and tenant**. Permission to call an API endpoint does not mean permission to export every underlying record.

## 7. Server-side least-privilege enforcement example

Consider this policy:

- `viewer` may read published courses within the tenant.
- `editor` may read assigned courses and only edit **drafts they own**.
- `publisher` may publish **approved** courses within the tenant.
- None of the roles in this example automatically hold permissions to assign roles to others, export grades, or move a course to another tenant.

### 7.1. PDP: dedicated decision function

```ts
type Role = "viewer" | "editor" | "publisher";
type Action = "course:read" | "course:update" | "course:publish";

type Principal = {
  userId: string;
  tenantId: string; // Membership and tenant verified by backend.
  roles: ReadonlySet<Role>;
  assignedCourseIds: ReadonlySet<string>;
};

type Course = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved" | "published";
  version: number;
};

function canPerform(
  subject: Principal,
  action: Action,
  course: Course,
): boolean {
  if (subject.tenantId !== course.tenantId) return false;

  switch (action) {
    case "course:read":
      if (course.status === "published") {
        return subject.roles.has("viewer")
          || subject.roles.has("editor")
          || subject.roles.has("publisher");
      }
      return subject.roles.has("editor")
        && subject.assignedCourseIds.has(course.id);

    case "course:update":
      return subject.roles.has("editor")
        && course.ownerId === subject.userId
        && course.status === "draft";

    case "course:publish":
      return subject.roles.has("publisher")
        && course.status === "approved";

    default:
      return false;
  }
}
```

The `canPerform` function is an illustrative **Policy Decision Point (PDP)**: it only produces a decision and never mutates data. Tenant-scoped roles and assigned course lists must come from trusted sources; never accept those fields from the client as proof of authority.

The modeling in this example is not a universal rule. If an application wants instructors to view all courses they teach, including published ones, the policy must explicitly reflect that requirement. **Least privilege must match approved business requirements**, not an arbitrary role table.

### 7.2. PEP: intercept before execution and preserve scope

```ts
// Repository/request/response/audit interfaces are illustrative placeholders.
async function updateCourse(
  req: RequestContext,
  res: ResponseContext,
) {
  const subject: Principal = req.authenticatedPrincipal;
  const tenantId = req.trustedTenantContext.tenantId;

  const course = await courseRepository.findByIdAndTenant(
    req.params.courseId,
    tenantId,
  );
  if (!course) return res.sendStatus(404);

  if (!canPerform(subject, "course:update", course)) {
    await auditAuthorization({
      actorId: subject.userId,
      tenantId,
      action: "course:update",
      resourceId: course.id,
      decision: "Deny",
    });
    return res.sendStatus(403);
  }

  // Only allow editing title/description; reject ownerId,
  // tenantId, status, role, or other security-sensitive fields.
  const patch = validateEditableCourseFields(req.body);

  // The repository MUST verify current membership, owner,
  // tenant, status, and version at write time inside a
  // transaction or equivalent conditional update.
  const outcome = await courseRepository.updateWithGuards({
    actorId: subject.userId,
    tenantId,
    courseId: course.id,
    expectedVersion: course.version,
    allowedAction: "course:update",
    patch,
  });

  if (outcome === "forbidden") return res.sendStatus(403);
  if (outcome === "conflict") return res.sendStatus(409);

  await auditAuthorization({
    actorId: subject.userId,
    tenantId,
    action: "course:update",
    resourceId: course.id,
    decision: "Permit",
    execution: "Applied",
  });
  return res.sendStatus(204);
}
```

Key takeaways from this example:

1. **Subject** is authenticated and tenant is verified; the client cannot claim admin status in the body.
2. **Action** is bound to the handler: updating is `course:update`, preventing a client from sending `action="course:read"` to bypass checks.
3. **Resource** is loaded with matching tenant, owner, and status, providing object-level protection.
4. **PEP (Policy Enforcement Point)** executes only when the PDP returns `Permit`.
5. **Payload** is field-restricted; permission to edit content does not include changing the owner or publishing.
6. **Write point** must guard against role or resource changes between the check and the update (TOCTOU).
7. **Audit** distinguishes between the authorization decision and the actual applied operation.

Note: `updateWithGuards` is an **enforcement contract**, not proof of security just because of its name. The repository must actually implement the checks inside a transaction, using reliable guards or appropriate locking/versioning mechanisms. Without rechecking role, status, and tenant at the write point, a previously authorized request could still write after permissions or resource state have changed.

### 7.3. Restrict both list queries and data columns

If a user is allowed to call `course:list` in tenant A, do not return all courses across all tenants and rely on the frontend to hide them. An illustrative query for a catalog of published courses:

```sql
SELECT id, title, published_at
FROM courses
WHERE tenant_id = :trusted_tenant_id
  AND status = 'published'
ORDER BY published_at DESC
LIMIT :page_size;
```

`:trusted_tenant_id` must come from a verified context and be passed as a parameter; never concatenate arbitrary SQL from the request. Non-public courses and fields such as internal notes or student rosters require separate policies. For users allowed to view private courses by ownership or assignment, the filter must accurately reflect that relationship.

**List endpoints, search, counts, CSV exports, GraphQL, and single-ID read APIs must share the exact same permission boundaries.** Blocking the detail endpoint while letting the list endpoint return private records still violates least privilege.

## 8. Least privilege for service accounts and background jobs

The principle also applies to **non-human principals**: backend services, scheduled jobs, integration systems, operational agents, and machine accounts.

For example, a nightly job only needs to generate enrollment statistics for tenant A:

| Grant approach | Consequence |
| --- | --- |
| Use a service account with database admin privileges across all tenants | Too broad; a single query bug can read or delete out-of-scope data |
| Grant the job `SELECT` on entire tables and accept arbitrary `tenantId` from the payload | Risk of cross-tenant reads if the job is abused |
| Dedicated service identity allowed to read only required tables/columns, bound to tenant A or authorized scope | Limits the impact of credential leaks or coding bugs |

Recommended design practices:

- **Per-workload identity:** avoid sharing a single global credential across multiple services with different responsibilities.
- **Data permissions:** read only the necessary tables, columns, and rows; do not grant `DROP`/`DELETE` if the job only generates reports.
- **Expiration/revocation:** use short-lived credentials or tokens whenever feasible, rotating and revoking them according to the job lifecycle.
- **Authorization source:** if a job acts on behalf of a user, record the verified actor, tenant, action, and scope; never trust a boolean `isAuthorized=true` in the payload.
- **Worker-side checks:** for delayed execution, consider re-evaluating permissions or using narrowly scoped delegation with explicit expiration.
- **Download paths:** permission to generate a report does not implicitly allow anyone holding an ID to download the generated file.

Crucially, prevent the **confused deputy** problem: a high-privilege service being tricked by a low-privilege user into acting beyond their authority. PEPs in both the API and the worker must preserve the same scope, even when the job possesses broader infrastructure privileges than the requester.

## 9. Time-bound least privilege: JIT, temporary grants, and revocation

Permissions granted appropriately today can become excessive tomorrow. Therefore, least privilege requires **lifecycle management**, not just an initial grant review.

### Time-bound permissions

When An needs to export a report for one week to reconcile data, you can grant:

```text
subject   = user-17
action    = report:export
resource  = enrollment_summary@tenant-A
validFrom = 2026-11-28T00:00:00Z
expiresAt = 2026-12-05T00:00:00Z
reason    = "Weekly enrollment reconciliation"
```

The dates and scope are illustrative. After `expiresAt`, the PDP/PEP must actually reject the action, not merely display "expired" in the UI. The comparison timestamp should come from the server and be consistent with timestamp storage, time zones, and permission caching.

### Just-in-time (JIT) access

**JIT** is a model that grants or activates privileges for a short duration **when a task arises**, sometimes paired with approval and strong authentication. For example, an operations engineer elevates privileges to rotate keys for 30 minutes, after which access expires automatically. JIT reduces standing privilege exposure, but still requires restricting **actions, resources, and scope**.

A system-wide `platform:*` JIT grant for 30 minutes is still far too broad if the task only requires `system:rotate_specific_key`.

### Revoking when job responsibilities change

Events that should trigger a permission review:

- An employee changes teams, leaves a project, or exits the organization.
- An instructor is no longer assigned to a course.
- Tenant membership is removed or roles change.
- A vendor/integration contract ends.
- A service account is decommissioned.
- A temporary/JIT grant expires or a support ticket closes.

**Revoked roles and permissions must not remain effective simply because a token or cache entry is stale.** You need expiration, invalidation, current-membership checks, or an equivalent mechanism suited to the sensitivity of the action.

## 10. Admin actions and the no-self-escalation rule

Administrative actions capable of altering permissions require their own least-privilege policy.

Suppose a tenant A admin is only responsible for inviting members and assigning lower-tier roles. You should not grant:

```text
membership:assign_any_role across all tenants
policy:update_global
platform_admin:create
audit:delete
```

Instead, you can grant:

```text
membership:invite on tenant A
membership:assign_role on tenant A
  AND target belongs to tenant A
  AND newRole in {viewer, editor}
  AND actor cannot elevate self
  AND cannot modify protected admin memberships
  AND recent MFA (if required by policy)
```

Policy conditions must be enforced on the server against real backend membership data, never trusting unverified `targetTenantId` or `newRole` values sent by the client.

For highly sensitive operations like `policy:publish_global`, use **independent approval (two-person rule)** or separation of duties: the proposer cannot approve their own proposal. During incidents, a `break-glass` mechanism can be used in a controlled manner with explicit scope, justification, expiration, and audit logging, never becoming a standing privilege.

## 11. Process for designing and governing least privilege

A practical operational workflow:

1. **Inventory tasks and impact:** who performs which task, how sensitive is the data, and which actions can affect others.
2. **Enumerate business-meaningful actions:** separate `read`, `update`, `delete`, `publish`, `export`, and `assign_role` when consequences differ.
3. **Define minimum scope:** tenant, group, course, document, rows/columns, and assigned objects.
4. **Add ABAC conditions and time bounds:** owner, status, MFA, approval, expiration dates, and delegated relationships.
5. **Assign roles/permissions and enforcement points:** standardize via PAP, enforce at PEPs across API/service/DB/worker, and rely on trusted PIPs.
6. **Evaluate with a scenario matrix:** test both permitted cases and intentional cross-tenant, ID-tampering, action-switching, and UI-bypass attempts.
7. **Monitor and review periodically:** audit used permissions, rarely used permissions, over-scoped grants, and expiration requirements; revoke once work is complete.

### A permission record should explain "why this permission is needed"

A permission grant can store the following fields:

| Field | Purpose |
| --- | --- |
| `subjectId` or `roleId` | Identifies who receives the permission |
| `action` | Capability granted |
| `resourceScope`, `tenantId` | Permitted scope |
| `conditions` | Owner, status, MFA, approval conditions |
| `validFrom` and `expiresAt` | Time validity window |
| `grantedBy`, `approvedBy` | Accountability for granting and approving when required |
| `reason`, `ticketId` | Reconcilable business justification |
| `policyVersion` | Policy version applied |
| `revokedAt` | Revocation state |

It is not mandatory to store every field in a single table; the goal is that permission decisions are explainable, auditable, and revocable.

### Be careful with "unused" permissions

A permission that has not appeared in logs for a while may be excessive, or it may be needed for rare incident response. Usage count is a signal to **re-evaluate**, not automatic proof that the permission must be deleted. Cross-check against business responsibilities, approval workflows, and contingency plans.

## 12. Common mistakes when applying least privilege

### 12.1. Giving all staff a broad role

To avoid managing per-team permissions, a system grants `tenant_admin` to every instructor. Everyone can assign roles, invite users, or alter settings even though they only need to edit courses. Separate roles by responsibility and restrict scope.

### 12.2. Using wildcards to "future-proof" upcoming features

A `course:*` policy permits new actions like `course:delete_all` if the engine interprets the wildcard broadly. When a new feature ships, users automatically gain unapproved capabilities. Maintain an explicit action catalog, restrict wildcards, and default to deny.

### 12.3. Valid role, wrong tenant or object

An `editor` from A modifies a document in B because the endpoint only checks `role === "editor"`. To preserve least privilege, evaluate the specific resource and membership in the corresponding tenant.

### 12.4. Read/edit access allowing modification of sensitive fields

`PATCH /courses/:id` lets a content editor also modify `ownerId` or `status`. Even if `course:update` was properly granted, **the payload is unrestricted**, creating a privilege escalation path. Enforce a field allowlist and separate actions for publishing or ownership transfer.

### 12.5. Job creation permission used to read all data

A user is allowed to request a tenant A report, but the worker uses credentials that read every tenant. Pass a verified scope, enforce limits in SQL/jobs, and check permissions when downloading files.

### 12.6. Revoked permissions still accepted due to cache/tokens

Old roles remain valid too long in caches or long-lived credentials. For sensitive actions, use appropriate lifetimes, revocation mechanisms, and re-evaluation at the enforcement point when needed.

### 12.7. Checking permissions only on the frontend

The frontend hides the "Export data" button, yet the API still returns the CSV when called directly. The PEP must run on the server; the UI only assists presentation.

### 12.8. Narrowing permissions on paper while leaving side paths unprotected

REST APIs check permissions, while GraphQL resolvers, internal services, webhooks, batch endpoints, or background jobs skip checks. Least privilege requires **every execution path** that touches data to uphold the same boundaries.

### 12.9. Treating strong authentication as administrative authorization

A user completes MFA and is allowed to perform `membership:assign_role` because the check only looks at `mfaPassed`. MFA is authentication evidence; it does not replace permissions and resource scope.

## 13. Auditing and testing least privilege

Audits should answer **who requested which action, on which resource and tenant, what authorization decision was made, and whether the operation actually succeeded**.

Example:

```json
{
  "timestamp": "2026-11-28T09:00:00Z",
  "actorId": "u-17",
  "tenantId": "tenant-A",
  "action": "course:update",
  "resourceType": "course",
  "resourceId": "course-42",
  "decision": "Deny",
  "reasonCode": "NOT_RESOURCE_OWNER",
  "policyVersion": "v7",
  "traceId": "req-abc123"
}
```

Protect log integrity, restrict read access, and enforce retention periods; never log access tokens, passwords, secret keys, or unnecessary personal data. If the PDP returns `Permit` but the transaction hits a conflict, the audit log must distinguish the **decision** from the **execution outcome**, never reporting a successful update when nothing was written.

### 13.1. Subject–action–resource–context test matrix

Assume the policy from Section 7:

| Subject | Action | Resource/context | Expected decision |
| --- | --- | --- | --- |
| Tenant A editor, actual owner | `course:update` | Tenant A course in `draft` status | `Permit` |
| Tenant A editor, not owner | `course:update` | Tenant A course in `draft` status | `Deny` |
| Tenant A editor, actual owner | `course:update` | Tenant A course already `published` | `Deny` |
| Tenant A editor | `course:update` | Course belonging to tenant B | `Deny` |
| Tenant A publisher | `course:publish` | Tenant A course in `approved` status | `Permit` |
| Tenant A publisher | `course:publish` | Tenant A course not yet approved | `Deny` |
| Tenant A viewer | `course:update` | Any tenant A course | `Deny` |
| Anonymous | `course:update` | Any course | `Deny` |
| Tenant A editor | `membership:assign_role` | Member of tenant A | `Deny` |
| User whose role was just revoked | `course:update` | Previously permitted resource | `Deny` per revocation rules |

### 13.2. Two distinct testing layers

**Unit/PDP tests:** pass subject–action–resource–context tuples into the policy function and assert the exact result. Test missing roles, wrong tenants, wrong owners, new statuses, expired permissions, non-applicable policies, and evaluation errors.

**Integration/PEP tests:** send real HTTP requests or invoke real jobs, then verify **database state, output files, emitted events, emails, and audit logs** after a denied request. Asserting only HTTP `403` when the database was already modified beforehand does not prove safety.

Example specification:

```text
Given: editor u-17 in tenant A, course-42 is a draft owned by u-17
When:  u-17 edits title via PATCH /courses/course-42
Then:  request is permitted and only title changes
And:   ownerId, tenantId, and status remain unchanged

Given: editor u-17 in tenant A, course-43 belongs to tenant B
When:  u-17 calls PATCH /courses/course-43 and sends tenantId=A in body
Then:  API denies or hides the resource
And:   course-43 in B remains unchanged

Given: editor u-17 in tenant A, course-42 is a draft owned by u-17
When:  u-17 also sends "status":"published" in payload
Then:  request is rejected or that field is ignored
And:   course-42 status remains draft

Given: publisher u-20 no longer has the publisher role
When:  u-20 tries to publish using an old token/cached role
Then:  server denies per defined revocation rules
And:   no CoursePublished event is emitted

Given: worker generates a report for tenant A
When:  data source contains records from both tenant A and tenant B
Then:  output file contains only authorized rows/columns for tenant A
```

Do not forget to test for **over-broad permissions** in bulk operations, exports, shared records, cached policies, delayed jobs, and service accounts. Verify that newly added actions are denied by default until explicitly approved for a role/scope.

## 14. Practice exercise

A learning platform has four roles: `student`, `teaching_assistant`, `teacher`, and `tenant_admin`. Teaching assistant Mai is assigned to leave feedback comments (not decide final grades) in `course-42` in tenant A for two months. Instructor Long is responsible for approving grades and publishing results. The tenant admin can invite members but cannot change system-wide policies.

Complete the following tasks:

1. List the minimal set of actions Mai truly needs; explain why `submission:grade_final`, `grades:export_all`, and `membership:assign_role` should not be granted.
2. Express Mai's grant with scope `tenant-A/course-42`, assignment relationship, specific actions, and expiration date.
3. Design RBAC for Mai and Long while using ABAC to restrict the exact course, submission status, and validity window.
4. Identify the PEP on the comment API, grading API, report export API, background worker, and data queries; ensure Mai has no bypass paths.
5. Write at least six test cases: right course, wrong course, wrong tenant, attempting final grading, expired permission, calling the export API directly, and role revocation between two processing steps.
6. Propose a periodic process to review grants, detect excessive permissions, and audit both decisions and actual operations.

**Self-check question:** If Mai only has `submission:comment` on `course-42`, yet the API lets Mai alter a submission's `grade` via an extra payload field, what is missing from the design? It lacks **write-field control and business action separation** at the PEP, even though the initial permission grant record was fairly narrow.

## Key takeaways

**Minimum necessary permission** means granting **enough permission to complete the assigned task and only within the necessary scope**: the right action, right object, right tenant, right data rows/columns, right conditions, and right duration. RBAC defines baseline permission groups; ABAC and per-resource relationships narrow the decision. Authentication, admin roles, tokens, or UI state do not prove authorization on their own. The system must enforce policies on the server, constrain queries and jobs, revoke permissions when tasks end, and verify through testing that **every unauthorized operation is blocked before modifying or exposing data**.

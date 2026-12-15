# Action Identification in the Request Lifecycle

## Learning Objectives

When a request arrives at the server, the system needs to know not only **who** is sending the request and **which object** is affected, but also precisely **what that caller wants to do**. The **action identification** step translates a technical request such as `PATCH /courses/42`, a GraphQL mutation, or a worker message into a **named business operation with clear semantics** to pass into the authorization decision.

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, the action is one component of the model:

```text
authorize(subject, action, resource, context) -> Permit | Deny
```

For example: user An has `course:update_content` permission on course `course-42`, but does **not** have `course:publish` permission. If a single endpoint allows An to modify both `title` and `status` while always evaluating `course:update_content`, the system has identified the wrong action and could allow unauthorized publishing.

After completing this lesson, you will be able to:

1. Distinguish a **business action** from HTTP methods, routes, permissions, roles, and events.
2. Identify a canonical action from the **operation's meaning and real effects**, using trusted server-side mapping.
3. Design sufficiently granular actions for reading, creating, updating, publishing, sharing, exporting data, and administration.
4. Handle cases with multiple actions in one request, nested resources, virtual resources, batches, GraphQL, WebSockets, and background jobs.
5. Pass the action along with subject, resource, and context to the PDP, then enforce the decision at the PEP with object/tenant boundaries.
6. Write audits and tests to ensure action names or payloads cannot be swapped to bypass permissions.

## 1. Where Does Action Identification Sit in the Request Lifecycle?

An authorization request lifecycle typically has these logical steps:

```mermaid
flowchart TD
    A[Client sends HTTP, RPC, message] --> B[Route and normalize request]
    B --> C[Authenticate subject or create anonymous subject]
    C --> D[Identify business action on server]
    D --> E[Resolve trusted resource and tenant]
    E --> F[Collect context and attributes from PIP]
    F --> G[PDP evaluates subject-action-resource-context]
    G -->|Valid Permit| H[PEP executes exact action and scope]
    G -->|Deny or indeterminate| I[PEP blocks, no side effects]
    H --> J[Record execution outcome]
    I --> J
```

The diagram shows a **conceptual** order. An implementation may identify the action right after route matching, before session verification; or it may need to authenticate and load the resource before determining an action variant. What matters is that **the action is unambiguous and evaluated before executing the protected operation**.

Different components hold distinct responsibilities:

| Component | Question to answer | Example |
| --- | --- | --- |
| Authentication | Who is calling? | An with a valid session in tenant A |
| Action identification | What is the exact business operation? | `course:publish` |
| Resource resolution | On which resource is it performed? | Course `course-42` of tenant A |
| Context collection | What attributes and conditions apply? | Course approved, MFA, active tenant |
| PDP — Policy Decision Point | Is it allowed? | `Permit` or `Deny` |
| PEP — Policy Enforcement Point | Does it actually block or execute the decision properly? | Do not publish on `Deny` |

**Identifying the right action does not itself create permission.** It only supplies accurate information so the system can decide and enforce permissions.

## 2. Action Is a Business Operation, Not an HTTP Method

An HTTP method describes the protocol-level interaction with a resource; an **action** expresses the operation's semantics in authorization policies.

| HTTP request | Potentially suitable business action | Key point to watch |
| --- | --- | --- |
| `GET /courses/42` | `course:read` | Check public/owner/tenant on specific course |
| `GET /courses` | `course:list` | Listing permission does not imply reading every row in the collection |
| `POST /courses` | `course:create` | Evaluated on collection/parent while course does not exist yet |
| `PATCH /courses/42` | `course:update_content` | Modify only allowed content fields |
| `POST /courses/42/publish` | `course:publish` | Publishing permission must be independent from content editing |
| `POST /courses/42/share` | `course:share` | Sharing alters access capabilities of other subjects |
| `POST /reports/exports` | `report:export` | Creates job and queries sensitive data, not merely "create" |
| `GET /reports/exports/77/download` | `report:download` | Target is the exported file, not the source report |
| `PATCH /members/23/role` | `membership:assign_role` | Admin action; check new role, target, and tenant |

Relying solely on `GET → read`, `POST → create`, `PATCH → update` loses critical distinctions. The same HTTP `POST` can be `course:create`, `course:publish`, `membership:invite`, `report:export`, or `policy:approve`, with vastly different risk levels and eligible actors.

Conversely, a single business operation may arrive across multiple protocols: REST `POST /courses/42/publish`, GraphQL `publishCourse`, or an internal command may all require the same canonical action `course:publish`.

### Do Not Use URLs as Default Permissions

URLs and controller names may change during API refactoring while business semantics stay the same. Hardcoding policies to URL strings can cause:

- A new API with a different route forgetting the equivalent permission check.
- An `/admin` route protected by a generic admin role despite containing operations with different scopes.
- A resource getting an alias or API version that regex rules accidentally miss.

Route metadata can be used to perform a **controlled mapping** from route to action, but policies should be defined on stable business actions rather than inferred from URL naming conventions.

## 3. Distinguishing Action, Permission, Role, Resource, and Event

Consider a request to publish a course:

```text
subject    = An, publisher of tenant A
action     = course:publish
resource   = course-42 (tenant=A, status=approved)
context    = { approvalValid: true }
permission = policy allowing publisher to publish approved courses in the same tenant
event      = CoursePublished (after the operation succeeds)
```

- **Action:** the operation being requested, e.g., `course:publish`.
- **Permission/policy:** the rule describing who can perform an action on a resource under what conditions.
- **Role:** a set of responsibilities and permissions assigned within a scope, e.g., `publisher@tenant-A`.
- **Resource:** the target object acted upon, which may be a specific course or a logical collection.
- **Event:** a notification of something that **has already happened**, e.g., `CoursePublished`; an event is not proof of authorization.

Do not name actions after roles, such as `admin` or `editor`, because you cannot tell specifically what the admin is allowed to do. Names like `membership:assign_role`, `course:publish`, and `audit:read` describe the permission to check much more clearly.

Similarly, never treat a `CoursePublished` event in a message queue as proof that the caller was authorized to publish. Authenticate/authorize where the event is produced and protect consumers capable of triggering downstream side effects.

## 4. Designing a Canonical Action Catalog

An action catalog helps multiple components share the same business vocabulary. A readable convention is `resource:verb` or `domain:operation`:

```text
course:list
course:read
course:create
course:update_content
course:publish
course:unpublish
course:change_owner
course:delete

submission:read
submission:comment
submission:grade
submission:finalize_grade

report:preview
report:export
report:download
report:share

membership:invite
membership:assign_role
membership:disable

policy:propose
policy:approve
policy:publish
```

### How Granular Is Enough?

Split actions whenever there is a **meaningful difference in authority or impact**, for example:

| If merged into one permission | Risk | Should distinguish |
| --- | --- | --- |
| `course:update` for all fields | Someone editing a title could change owner or publish | `course:update_content`, `course:change_owner`, `course:publish` |
| `report:read` covering view and CSV export | Someone allowed only to view dashboards exports all personal data | `report:preview`, `report:export` |
| `membership:manage` for all operations | Someone inviting members could grant global admin | `membership:invite`, `membership:assign_role` |
| `submission:update` | A teaching assistant editing comments could change final grades | `submission:comment`, `submission:grade`, `submission:finalize_grade` |

You do not necessarily need an action per button or per field if all fields share the same authority and impact. The goal is **one action corresponding to a cohesive, testable, and manageable business capability**.

### Consistent Naming Rules

- Use clear, meaningful verbs: `read`, `list`, `create`, `publish`, `approve`, `export`, `assign_role`.
- Avoid overly broad words like `manage` or `admin` unless it is a well-defined, tightly controlled composite permission.
- Distinguish operations with different **side effects**, especially granting permissions, changing state, exporting data, and deleting.
- Maintain compatibility when changing APIs/routes; canonical actions should not change just because you move from REST to GraphQL.
- Treat new actions as policy changes: document them, add tests, update role mappings, and **default-deny if not yet granted**.

Even a well-named action can be enforced improperly if code selects the wrong action for the actual operation. Therefore, combine **catalog definition** with **testing the request-to-action mapping**.

## 5. Who Determines the Action?

The **server or a trusted component at the execution boundary** must determine the action to check. Clients can express intent via business commands, but must never pick an alternative action to lower permission requirements.

Dangerous example:

```http
PATCH /api/courses/course-42
Content-Type: application/json

{
  "action": "course:read",
  "status": "published"
}
```

If the handler reads `req.body.action` and calls `authorize(user, body.action, course)`, the sender can ask for a read check while actually altering the course's status.

**Wrong pattern:**

```ts
const action = req.body.action ?? "course:read";
if (await isAllowed(req.user, action, course)) {
  await courseRepository.update(req.params.id, req.body);
}
```

This pattern breaks two boundaries:

1. **Action** is chosen from untrusted input.
2. **Payload** is persisted wholesale, potentially containing privileged fields outside the checked action (*mass assignment*).

**Right pattern:** the route/command handler determines the action from the **business operation the server will actually execute**, and the input schema restricts which fields that action is allowed to modify.

### Principle of Trusted Mapping

```text
External request
  -> Trusted router/handler
  -> Normalized command
  -> Canonical action
  -> Resource + context
  -> PDP
  -> PEP
  -> Execute only the verified command
```

A request with multiple real intents may require **multiple actions**; never pick the least-privileged action to "stand in" for all of them.

## 6. Mapping Actions at the Route and Command Layer

A centralized mapping can be defined:

| Server-supported route/command | Canonical action | Target resource |
| --- | --- | --- |
| `GET /courses/:id` | `course:read` | Existing course |
| `GET /courses` | `course:list` | Tenant collection, with row filtering |
| `POST /courses` | `course:create` | Collection/parent in tenant |
| `PATCH /courses/:id/content` | `course:update_content` | Specific course |
| `POST /courses/:id/publish` | `course:publish` | Specific course and approval state |
| `POST /courses/:id/change-owner` | `course:change_owner` | Course and new owner |
| `POST /reports/exports` | `report:export` | Logical dataset/virtual resource |
| `GET /reports/exports/:id/download` | `report:download` | Existing export file |
| `PATCH /tenants/:id/members/:userId/role` | `membership:assign_role` | Specific membership |

These paths and action names are **design examples**, not a mandatory standard. A system may use a multi-purpose endpoint for several operations, provided it **parses the validated intent** and enforces policies for every actual action.

### Strongly Typed Command Model

One way to reduce confusion is to build internal commands from validated routes and payloads:

```ts
type CourseCommand =
  | { kind: "ReadCourse"; courseId: string }
  | { kind: "ListCourses"; tenantId: string }
  | {
      kind: "UpdateCourseContent";
      courseId: string;
      patch: { title?: string; description?: string };
    }
  | { kind: "PublishCourse"; courseId: string }
  | {
      kind: "ChangeCourseOwner";
      courseId: string;
      newOwnerId: string;
    };

type CourseAction =
  | "course:read"
  | "course:list"
  | "course:update_content"
  | "course:publish"
  | "course:change_owner";

// Mapping lives in trusted code, never accepted from client.
function actionForCommand(command: CourseCommand): CourseAction {
  switch (command.kind) {
    case "ReadCourse": return "course:read";
    case "ListCourses": return "course:list";
    case "UpdateCourseContent": return "course:update_content";
    case "PublishCourse": return "course:publish";
    case "ChangeCourseOwner": return "course:change_owner";
  }
}
```

At the request boundary, the server must validate data at runtime and **construct** the `CourseCommand` itself. If the route receives a publish command, construct `{kind:"PublishCourse"}` rather than blindly accepting `kind` from the body.

As the command/action catalog grows, use exhaustive type checking or mapping tests to catch new commands missing an action. **Missing a valid mapping must fail closed / be treated as a design error**, never falling back to `course:read` or a broad permission.

## 7. One Request May Contain Multiple Business Actions

Suppose `PATCH /courses/42` receives:

```json
{
  "title": "New Course",
  "status": "published",
  "ownerId": "user-99"
}
```

This can represent **three distinct business capabilities**:

- Updating the title: `course:update_content`.
- Publishing: `course:publish`.
- Transferring ownership: `course:change_owner`.

If the server evaluates only `course:update_content` and then saves the entire body, title-editing permission has been escalated into publishing and ownership transfer.

Two strategies are commonly used:

1. **Split endpoints/commands per action:** make the content-update route accept only `title` and `description`; publishing and ownership transfer use separate routes and policies. This is usually the clearer choice for sensitive operations.
2. **Multi-purpose endpoint with operation decomposition:** validate payload, determine the full set of required actions, evaluate permissions for **all required actions**, and ensure the transaction applies only the approved fields/changes.

If an operation comprises multiple interdependent actions requiring atomicity, decide: either **all** authorization and business conditions pass before committing, or split them into sequential operations with clear partial-success handling. Never silently apply a high-privilege portion after only a lower-privilege action was allowed.

### State Transitions Are Separate Actions When Impact Differs

Changing `status: "draft"` to `"published"` is not just modifying a field; it can make the resource public and change who can view it. Thus, `publish` is usually a dedicated action with distinct approval, role, and state requirements.

Similarly, changing `ownerId` alters **who holds permissions in the future**, so it typically needs an administrative action or dedicated delegation rules.

### Primary Action vs. Internal Side Effects

A valid `course:publish` may emit a `CoursePublished` event and update a search index. You do not need to grant `search-index:update` directly to the end user if it is an internal task designed as an **authorized consequence of publishing**, with appropriate scope and service permissions.

However, if "publish" also automatically sends marketing emails, grants partner access, or exports student data, examine whether those are **sensitive additional actions** requiring separate consent/authorization or conditions. Calling something a "side effect" must not mask an out-of-scope operation.

## 8. TypeScript Example: Identifying and Enforcing the Right Action

Suppose the system has this policy:

- `editor` may edit **draft content they own** within their tenant.
- `publisher` may publish **approved** courses within their tenant.
- Nobody may use `course:update_content` to modify `status`, `ownerId`, or `tenantId`.

### 8.1. PDP: Each Action Has Its Own Semantics

```ts
type Subject = {
  kind: "authenticated";
  userId: string;
  tenantId: string; // Membership verified by backend.
  roles: ReadonlySet<"viewer" | "editor" | "publisher">;
};

type Course = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved" | "published";
  approvalValid: boolean;
  version: number;
};

type Action = "course:update_content" | "course:publish";
type Decision = { effect: "Permit" } | { effect: "Deny" };

// Illustrative Policy Decision Point.
function decide(
  subject: Subject,
  action: Action,
  course: Course,
): Decision {
  if (subject.tenantId !== course.tenantId) {
    return { effect: "Deny" };
  }

  switch (action) {
    case "course:update_content":
      return {
        effect:
          subject.roles.has("editor") &&
          course.ownerId === subject.userId &&
          course.status === "draft"
            ? "Permit" : "Deny",
      };

    case "course:publish":
      return {
        effect:
          subject.roles.has("publisher") &&
          course.status === "approved" &&
          course.approvalValid
            ? "Permit" : "Deny",
      };

    default:
      return { effect: "Deny" };
  }
}
```

Role is only part of the decision. Under this policy, an editor in tenant A cannot edit a course in tenant B or an already published course in A. Likewise, a publisher cannot publish when approval has expired.

### 8.2. PEP on the Content-Update Route

```ts
// RequestContext, ResponseContext, repository, and audit are
// illustrative interfaces; must be implemented in the real application.
async function patchCourseContent(
  req: RequestContext,
  res: ResponseContext,
) {
  const subject: Subject = req.authenticatedSubject;
  const tenantId = req.trustedTenantContext.tenantId;

  // This function must reject fields other than title/description.
  const patch = parseContentOnlyPatch(req.body);
  if (!patch.ok) return res.sendStatus(400);

  const course = await courses.findByIdAndTenant(
    req.params.courseId,
    tenantId,
  );
  if (!course) return res.sendStatus(404);

  // Server selects action from route, never req.body.action.
  const action: Action = "course:update_content";
  if (decide(subject, action, course).effect !== "Permit") {
    await auditDenied(subject, action, course);
    return res.sendStatus(403);
  }

  // Service/repository MUST re-verify membership, tenant,
  // owner, status, and version at write time.
  const outcome = await courses.updateContentWithGuards({
    actorId: subject.userId,
    tenantId,
    courseId: course.id,
    expectedVersion: course.version,
    patch: patch.value, // Only title/description.
  });

  if (outcome === "forbidden") return res.sendStatus(403);
  if (outcome === "conflict") return res.sendStatus(409);

  await auditApplied(subject, action, course);
  return res.sendStatus(204);
}
```

**Critical requirement:** `parseContentOnlyPatch` must never return raw `req.body`. It must validate the types/bounds of `title` and `description` and **reject** `status`, `ownerId`, `tenantId`, `role`, or self-asserted action fields. TypeScript types cannot replace runtime validation at the HTTP boundary.

`updateContentWithGuards` must actually re-verify permission and state conditions inside a transaction or guarded write operation. Simply naming a function "WithGuards" does not prove it prevents race conditions.

### 8.3. PEP on the Publish Route

```ts
async function publishCourse(
  req: RequestContext,
  res: ResponseContext,
) {
  const subject: Subject = req.authenticatedSubject;
  const tenantId = req.trustedTenantContext.tenantId;
  const course = await courses.findByIdAndTenant(
    req.params.courseId,
    tenantId,
  );
  if (!course) return res.sendStatus(404);

  // This route has a distinct action even though both may be HTTP POST/PATCH.
  const action: Action = "course:publish";
  if (decide(subject, action, course).effect !== "Permit") {
    await auditDenied(subject, action, course);
    return res.sendStatus(403);
  }

  // Write must check status=approved, approval, and role.
  const outcome = await courses.publishWithGuards({
    actorId: subject.userId,
    tenantId,
    courseId: course.id,
    expectedVersion: course.version,
  });

  if (outcome === "forbidden") return res.sendStatus(403);
  if (outcome === "conflict") return res.sendStatus(409);

  await auditApplied(subject, action, course);
  return res.sendStatus(204);
}
```

Both routes may live in the same application and access the same course repository, but **must never mix the two actions**. When adding a new operation like `course:unpublish`, define the action and policy before exposing the API.

## 9. Resource and Tenant Resolution Must Accompany Action Identification

Action identification cannot stand alone. An action may be permitted in tenant A yet denied when the resource belongs to tenant B.

For example:

```text
An: editor role in tenant A, viewer in tenant B

authorize(An, course:update_content, course-42@tenant-A, ctx-A)
  -> may Permit if An is owner and course is still draft

authorize(An, course:update_content, course-99@tenant-B, ctx-B)
  -> Deny if An only holds viewer role in B
```

Do not grab the `editor` role from tenant A and apply it to every course because the account has an attribute `isEditor=true`. Membership must be evaluated **in the object's tenant**.

### Identifying the Resource Before Deciding

If a route contains `/tenants/A/courses/42`, the server still must verify:

- Whether `course-42` actually belongs to tenant A;
- Whether the requester has membership or delegated permissions in A;
- Whether the action applies to the current resource type/state;
- Whether the route and repository share the same **verified tenant context**.

**Unpredictable IDs do not replace authorization.** If an editor has `course:read` on their own course, guessing another course's ID must not grant access. Lacking resource checks leads to **Broken Object Level Authorization (BOLA/IDOR)**.

### Actions on Virtual Resources or Collections

For a course-creation request, the new record has no ID yet. We can evaluate:

```text
subject  = An, instructor in tenant A
action   = course:create
resource = course_collection(tenant=A, department=dept-3)
context  = requestedVisibility="private"
```

The server must verify that `dept-3` belongs to tenant A and An is allowed to create there. After creation, `ownerId` and `tenantId` must not be arbitrarily taken from the body to expand permissions.

On list endpoints, `course:list` only indicates permission to invoke the listing function. **Every returned row** must satisfy tenant, state, and user-relationship conditions. If the list contains private data, filter by `course:read` or an equivalent row-scope policy.

## 10. Never Skip Action Checks in GraphQL, WebSockets, RPC, and Background Jobs

An action is business semantics, so the **transport protocol does not determine permissions**.

| Entry path | Example | Canonical action and notes |
| --- | --- | --- |
| GraphQL query | `course(id: "42")` | `course:read`, check exact course/tenant in resolver/service |
| GraphQL mutation | `publishCourse(id: "42")` | `course:publish`, never use `course:update_content` |
| Multi-field GraphQL query | Reading course and personal grades together | May require **multiple actions** across distinct resources |
| WebSocket message | `{type:"SUBMISSION_GRADE", ...}` | Map validated message type to `submission:grade` |
| Internal RPC | `PublishCourseCommand` | Protect same `course:publish` action with service/actor auth |
| Worker job | `ExportEnrollmentReport` | `report:export` on dataset in exact tenant and scope |
| Scheduled task | Auto-close ended courses | Job principal and dedicated action per operational policy |
| File download | `GET /exports/77/download` | `report:download` on existing **output file** |

### GraphQL Must Not Check Only at Operation Level

A single GraphQL operation can request many fields, each touching data of varying sensitivity. If middleware authorizes only the operation named `CourseQuery` and lets all resolvers return data, it can leak student grades or personal info.

Map actions at the corresponding **resolver/domain service**, especially on sensitive nested fields, while enforcing object/tenant filtering at the data layer. A client-supplied operation name is not proof of authorization.

### WebSockets Require Per-Message Checks

Authenticating on connection open does not mean every subsequent message is allowed. A client can keep a connection open after a role is revoked. For messages requesting writes or permission changes, identify the action from the **validated message type**, specific resource, current membership, and active policy.

### Workers Must Never Trust an `isAuthorized` Flag

A queue message might contain:

```json
{
  "jobType": "ExportEnrollmentReport",
  "actorId": "u-17",
  "tenantId": "tenant-A",
  "isAuthorized": true
}
```

A flag in the payload **does not prove** the user still has permission, the job came from a trusted source, or the data was not tampered with. The worker may need to re-evaluate `report:export` at run time or verify a valid narrow delegation; queried data must always be restricted to allowed tenant, dataset, and columns.

If the job produces a file, downloading that file usually requires a separate action `report:download`. Export permission at job creation does not automatically grant anyone knowing the file ID permission to download it.

### Separating Service Actions from Infrastructure Privileges

An internal service may need permission to write to the search index after a course is published; that is the service's **workload permission**, which does not mean an end user may invoke arbitrary admin APIs on that service. Protect both delegation provenance and task scope to prevent *confused deputy* attacks.

## 11. Batch, Bulk, and Multiple Resources in One Request

A single request may update or delete **multiple objects**:

```http
POST /api/courses/bulk-publish
Content-Type: application/json

{"courseIds": ["course-42", "course-43", "course-99"]}
```

The action may be `course:publish` for **each course**. If two courses belong to tenant A and one belongs to tenant B, do not evaluate permission on the first course and implicitly apply it to the entire list.

Common designs:

- **All-or-nothing:** evaluate permission for every item; if any item is denied, apply no changes.
- **Per-item outcomes:** evaluate and execute per item individually; return outcomes strictly within a safe scope, ensuring unauthorized resource existence is not leaked.
- **Asynchronous job:** enqueue a controlled batch, and the worker checks scope and permission conditions per contract.

The choice must be explicitly specified because atomicity, partial errors, and auditing differ. Either way, **every modified object must have valid authorization** at execution time.

### Does Bulk Need Its Own Action Name?

You can define `course:bulk_publish` if the bulk operation carries distinct risk or approval workflows, **while still** checking permissions on each individual course or resource set. Never use a `bulk_*` permission to bypass all object/tenant boundaries.

## 12. Evaluation Outcomes and Enforcement Points

After identifying the action, the server sends the complete request to the **PDP**. Possible outcomes:

| Outcome | Meaning | What must the PEP do? |
| --- | --- | --- |
| `Permit` | Policy allows the action on this resource/context | Proceed **only if** conditions and obligations can be satisfied |
| `Deny` | Policy denies | Do not execute the operation |
| `NotApplicable` | No matching policy | Do not auto-allow; apply safe default/combining rule |
| `Indeterminate` | Cannot evaluate reliably | Do not execute without a valid Permit basis |
| PDP timeout/error | No trustworthy decision | Fail closed, return appropriate service error |

**Never** write checks like `if (decision !== "Deny") allow`. When policies do not yet cover a new action, `NotApplicable` must never turn into a free pass.

A `Permit` decision may carry **data limits or obligations** such as returning only specific columns, filtering by tenant, recording an audit, or requiring approval. The PEP must enforce mandatory constraints before returning data or committing changes.

### Fail Closed When Action Cannot Be Identified

If a command is outside the supported catalog, the server should return an error/refuse execution rather than assuming a default action of `read`. Similarly, if a route is deployed without action metadata or the policy engine returns no valid decision, never auto-allow.

HTTP status codes depend on the cause: missing authentication may be `401`, missing permission `403`, resources requiring concealment `404`, and unavailable policy service `503`. **Security here means preventing unauthorized access**, not returning the exact same status code for every error.

## 13. Do Not Identify Action Once and Ignore State Changes

The action is chosen based on **command intent**, yet execution permission also depends on **resource state at the exact moment the operation occurs**.

For example:

```text
t0: An holds publisher role, course-42 is approved.
t1: PEP evaluates course:publish -> PDP Permit.
t2: Someone else revokes approval or revokes An's publisher role.
t3: First request proceeds to write status=published.
```

Relying solely on the decision at `t1` allows a change at `t2` to make the operation at `t3` violate policy (*time-of-check/time-of-use* — TOCTOU).

At the write layer, guard tenant, status, approval, and version, alongside active membership/role checks consistent with the system's consistency rules.

SQL example **illustrating only part of the resource guard**:

```sql
UPDATE courses
SET status = 'published',
    version = version + 1
WHERE id = :course_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'approved'
  AND version = :expected_version;
```

This SQL does not itself verify role, membership, or approval; those must be handled by a trusted transaction/service. If zero rows are updated, return a conflict/denial error according to cause rather than reporting publishing success. Emit `CoursePublished` only after a valid commit, such as via a transactional outbox.

## 14. Action Auditing and Policy Catalog Governance

Auditing is useful when it records the **canonical action** rather than just raw URLs.

Example:

```json
{
  "timestamp": "2026-11-28T09:30:00Z",
  "actorId": "u-17",
  "tenantId": "tenant-A",
  "action": "course:publish",
  "resourceType": "course",
  "resourceId": "course-42",
  "policyVersion": "v12",
  "authorizationDecision": "Permit",
  "executionOutcome": "Conflict",
  "reasonCode": "APPROVAL_REVOKED",
  "traceId": "req-123"
}
```

The sample record shows: the PDP granted `Permit` at evaluation time, yet the operation did not execute because approval changed before commit. Distinguish the **authorization decision** from the **execution outcome**.

An action catalog should be governed alongside policies:

| Field | Example | Purpose |
| --- | --- | --- |
| Canonical action | `course:publish` | Consistent naming across server, PDP, and audit |
| Meaning | Transition course from approved to published | Avoid confusing with content edits |
| Resource kind | `course` | Know which resource type to load |
| Scope | Course in subject's tenant | Prevent cross-tenant access |
| Conditions | Publisher role, valid approval | Express RBAC/ABAC |
| Enforcement points | REST, GraphQL, domain service, job | Leave no uncovered access paths |
| Risk | State transition may make data public | Determine review/MFA/audit needs |
| Policy version | `v12` | Explain decisions by version |

When adding a new action or changing an action's semantics, update mappings, policies, tests, documentation, alerts, and corresponding role permissions. A wildcard role like `course:*` might unintentionally inherit new actions, so establish review controls around wildcards and privilege changes.

Logs should avoid raw access tokens, passwords, secrets, or unnecessary personal payloads. For sensitive actions, audits must be recorded reliably per system requirements; a `Permit` record cannot substitute for proving the operation actually succeeded.

## 15. Common Pitfalls in Action Identification

### 15.1. Trusting Client-Supplied Actions

The client sends `action=course:read` while the body contains `status=published`. The server checks read permission and still updates the course. **Fix:** determine the action from a trusted handler/command and restrict fields.

### 15.2. Mapping Solely by HTTP Method

Every `POST` gets tagged `create`, while `POST /publish` performs a state change with different risk. **Fix:** canonical business mapping, not just GET/POST/PATCH.

### 15.3. Lumping Actions with Different Consequences Together

`course:update` allows editing titles, changing owners, publishing, and deleting. **Fix:** split actions or decompose operations and verify every required permission; avoid mass assignment.

### 15.4. Checking Only the Route and Forgetting the Resource

A user with `course:publish` in tenant A swaps in a course ID from tenant B to publish it. **Fix:** PDP/PEP receive exact course, tenant, and state; write guards maintain scope.

### 15.5. Skipping Nested Fields or GraphQL Resolvers

Allowing a `course` query leaks `students.email` or `grades` because nested resolvers have no checks. **Fix:** assign appropriate actions for sensitive data and enforce at the resolver/service layer.

### 15.6. Checking Only the First Action in a Batch

A request to publish 100 courses checks permissions only on the first course. **Fix:** evaluate/bound each item and ensure the transaction honors all decisions.

### 15.7. API Protected Yet Worker Skips Action Check

The API checks `report:export`, yet the worker accepts a job with `isAuthorized=true` and queries every tenant. **Fix:** enforce delegation, dataset, and tenant bindings in the worker.

### 15.8. New Action Inherits Old Permissions by Default

Adding `course:delete_all` automatically lets roles with `course:*` bulk-delete. **Fix:** action catalog review process, policy versioning, default deny, and permission tests upon adding actions.

### 15.9. Using an Event Name Instead of an Action Request

A consumer trusts a `CoursePublished` message as a valid command to open shared access when the message source is unverified. **Fix:** verify event provenance, command/event semantics, delegating actor, and consumer impact scope.

## 16. Testing Action Mapping and Enforcement

Tests must prove two **independent yet linked** facts:

1. The request maps to the **exact canonical action**.
2. The PEP actually **blocks or applies** the operation per the authorization decision on the corresponding resource/context.

### 16.1. Decision Test Matrix

| Subject | Actual request | Action to check | Resource/context | Expectation |
| --- | --- | --- | --- | --- |
| Editor tenant A, owner | PATCH content | `course:update_content` | Course A, `draft` | `Permit` |
| Editor tenant A, owner | POST publish | `course:publish` | Course A, `approved` | `Deny` without publisher role |
| Publisher tenant A | POST publish | `course:publish` | Course A, `approved` | `Permit` |
| Publisher tenant A | POST publish | `course:publish` | Course A, `draft` | `Deny` |
| Publisher tenant A | POST publish | `course:publish` | Course tenant B | `Deny` |
| Editor tenant A | PATCH content with `status` | `course:update_content`, out-of-schema body | Course A | Reject payload, no publish |
| Viewer tenant A | POST change owner | `course:change_owner` | Course A | `Deny` |
| Anonymous | POST publish | `course:publish` | Any | Block execution |
| Analyst tenant A | POST export | `report:export` | Dataset tenant A | May `Permit` per policy |
| Analyst tenant A | GET tenant B file | `report:download` | File tenant B | `Deny` |
| Admin tenant A | PATCH tenant B member role | `membership:assign_role` | Membership tenant B | `Deny` |

Outcomes depend on the illustrative policy, not a universal mandate across platforms. What matters is checking **the right action, right data, and right scope**.

### 16.2. Mapping Tests at the Route/Command Layer

Unit tests can be written:

```ts
expect(actionForCommand({
  kind: "PublishCourse",
  courseId: "course-42",
})).toBe("course:publish");

expect(actionForCommand({
  kind: "UpdateCourseContent",
  courseId: "course-42",
  patch: { title: "New" },
})).toBe("course:update_content");

expect(actionForCommand({
  kind: "ChangeCourseOwner",
  courseId: "course-42",
  newOwnerId: "user-99",
})).toBe("course:change_owner");
```

These tests catch mapping bugs, yet integration tests are still needed to confirm routes build the intended commands and have no bypass paths.

### 16.3. Server-Side Integration Tests

Illustrative specification:

```text
Given: An is an editor in tenant A, owns course-42 in draft
When:  An PATCHes /courses/course-42/content with a valid title
Then:  API checks course:update_content
And:   only title/description are updated

Given: An lacks course:publish permission
When:  An PATCHes /courses/course-42/content with status=published
Then:  API rejects the out-of-schema body
And:   status remains draft
And:   no CoursePublished event is emitted

Given: An is a publisher in tenant A, course-99 belongs to tenant B
When:  An POSTs /courses/course-99/publish
Then:  API denies or conceals the resource
And:   course-99 is unchanged

Given: a bulk publish request containing course-42 in A and course-99 in B
When:  admin of A calls the bulk API
Then:  no out-of-scope course is published
And:   partial-success behavior follows the contract

Given: a GraphQL query requesting another learner's grades field
When:  a viewer sends the query with nested field grades
Then:  resolver/service checks grade-viewing action
And:   no unauthorized field is returned

Given: a worker receives a report:export job for tenant B while actor belongs only to A
When:  the worker starts processing
Then:  it neither queries nor creates a data file for tenant B
```

Beyond status codes, verify **the database, events, jobs, emails, files, and audits**. An API returning `403` after already writing status or enqueuing a job is still an enforcement bug.

### 16.4. Testing Policy Changes and New Actions

When adding action `course:archive`, verify:

- The new mapping uses `course:archive` exclusively, without borrowing `course:update_content`.
- Existing roles do not automatically receive the permission unless approved.
- If the PDP returns `NotApplicable` or anything other than `Permit`, the PEP denies.
- Events, workers, caches, and legacy API versions have no path bypassing authorization.
- Audits record the exact new action and effective policy version.

## 17. Practice Exercise

A multi-tenant course platform wants to support four new features:

- Instructors edit titles and descriptions of drafts they own.
- Publishers publish approved courses.
- Academic staff download student-roster reports for assigned courses.
- Tenant admins invite new people and may assign lower roles within their tenant.

Perform these steps:

1. **Action identification:** propose canonical actions for content editing, publishing, requesting an export, downloading the file, inviting members, and assigning roles. Explain why generic `course:update` or `membership:manage` can be overly broad.
2. **Request mapping:** create a table of REST routes and GraphQL mutations, attaching actions by business meaning without taking action names from client payloads.
3. **Policy:** for each action, list subject, resource, tenant, status, owner, target role, or corresponding conditions.
4. **Enforcement points:** identify PEPs at handlers, domain services, workers, query layers, and download gateways; check which payload fields are forbidden.
5. **Adversarial testing:** try swapping `courseId`, changing `status` via content PATCH, sending `action=course:read` to bypass publish, downloading another tenant's file, granting `platform_admin`, and running jobs after role revocation.
6. **Audit:** design records containing canonical action, resource ID, tenant, authorization decision, policy version, and actual outcome.

**Self-check:** A user has `course:update_content` yet sends `PATCH /courses/42` with `{"status":"published"}`. If the server only checks content-update permission and saves the whole body, the bug lies in **identifying an action that does not match the actual impact**, compounded by missing field restrictions and misplaced PEP enforcement. Either separate publishing or evaluate all required actions before committing.

## Key Takeaway

**Action identification** is the step of turning a technical request into a **trusted canonical business operation** before authorization evaluation and enforcement. HTTP methods, URL names, roles, client-asserted actions, or post-processing events **do not replace** this step. The server must select the action based on **real impact**, checking it together with subject, resource, and context—especially tenant, owner, and state. Sensitive operations such as publishing, exporting, role assignment, ownership transfer, or batching usually require dedicated actions or multi-action checks. The PDP issues the decision; the PEP must block requests lacking a valid `Permit`, maintain boundaries at read/write points, and test every access path to prevent unauthorized object and tenant access.

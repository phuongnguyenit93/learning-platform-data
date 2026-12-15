# Do Not Rely on Hard-to-Guess URLs: Server-Side Authorization Enforcement

## Learning Objectives

A resource with a long URL such as `/api/courses/7b4e9a32-68c9-49db-bbea-6a25db2d1371` does not become secure simply because outsiders struggle to guess the exact ID. If an **unauthorized** user can still read, modify, download, or delete the resource once they know the URL, the system is relying on **URL unpredictability** rather than authorization checks.

**"Do not rely on hard-to-guess URLs"** is the principle that **path names, random IDs, unpublished URLs, hidden UI links, or endpoint obscurity must never be treated as proof that the caller is authorized**. Actions on private resources require the **server** to authenticate the principal, identify the canonical action, load the authoritative resource, evaluate policy over **subject–action–resource–context**, and block at the PEP before any unauthorized side effects occur.

This lesson belongs to the **Server-side enforcement** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It integrates authentication/authorization, RBAC, ABAC, object-level and tenant permissions, policy management, auditing, and access testing. An important exception is also examined: a **secret sharing link / bearer capability** can be an intentional authorization mechanism, but it must be designed as a **bounded credential**, rather than mistaking every hard-to-guess URL for authorization.

After this lesson, you can:

1. Explain the difference between **ID unpredictability** and **valid access permission**, along with the risks of security through obscurity.
2. Distinguish ordinary identifiers, UUIDs/ULIDs, sequential IDs, and **capability links** holding secret tokens.
3. Recognize **BOLA/IDOR, BFLA, tenant isolation, and field-level authorization** flaws when accessing via URLs.
4. Design protection across REST/GraphQL, detail pages, download APIs, collections, exports, and workers.
5. Write policies with **RBAC/ABAC/object ownership/tenant** and enforce via PEP/PDP/PIP, DB queries, and transaction guards.
6. Understand URL leaks via browser history, logs, `Referer`, analytics, caches, shared files, and third parties.
7. Test using differently privileged principals against the **exact same real ID**, without guessing or brute-forcing IDs.
8. Design public links with TTL, scope, revocation, auditing, and limits to reduce abuse risk.

## 1. A URL Is Not an Authorization Decision

An endpoint typically uses a URL as a **resource locator address**:

```http
GET /api/tenants/tenant-A/courses/course-42
Authorization: Bearer <access-token>
```

The URL tells the server **which resource is requested**. The token/session (if valid) tells the server **who is calling**. Yet both together are **still insufficient**: the caller must be **authorized for the action on that resource**.

```text
Request:        user An calls GET /courses/course-42
Authentication: verifies who An is
Authorization:  does An have course:read on course-42,
                in the right tenant, under current context?
Execution:      return only permitted fields/rows if Permit
```

If the server simply does:

```ts
// WRONG: knowing a valid ID retrieves the resource.
app.get("/api/courses/:courseId", async (req, res) => {
  const course = await courseRepo.findById(req.params.courseId);
  if (!course) return res.sendStatus(404);
  return res.json(course);
});
```

then anyone calling the exact URL can receive the data, even if the ID is a UUID. IDs can leak via emails, tickets, exports, screenshots, logs, UIs, forwarded links, or another API.

**Security criterion:** even when a user knows the exact URL, the system must deny when permissions are lacking.

## 2. Security Through Obscurity and Defense in Depth

**Security through obscurity** is expecting a system to be safe because its structure, URLs, or endpoints are hard to discover. Unpredictability can reduce random scanning, yet **never satisfies access-control requirements**.

| Practice | What Does It Help? | What Does It Not Solve? |
| --- | --- | --- |
| Unlinked URLs | Reduces direct visibility | Anyone knowing the URL can still call it |
| Random UUIDs | Hard to enumerate sequentially when generated properly | Does not know whether the actor has permission |
| Long/opaque IDs | Reduces internal logic leakage, hard to guess | Does not stop URL leaks or forwarding |
| Hiding UI buttons | Guides users, reduces accidental clicks | Does not protect directly called APIs |
| Renaming `/admin` to a strange string | May reduce casual unintended hits | Zero authorization once someone discovers it |
| Rate limiting | Slows bulk probing and abuse | One unauthorized request with a known URL still succeeds |
| WAF/API gateway | Filters certain anomalous traffic | Cannot replace domain object/tenant policies |

Opaque URLs and rate limits can serve as **supplementary defenses**. However, the core principle is **denying access without a trustworthy Permit**, even for an exact valid ID.

### Real-World Example from a Learning Platform

A learning app has the path:

```text
/courses/ba047d6b-6bb0-4f48-ae0a-4ba9ae06d0b2/private-results
```

If an instructor in course A accidentally sends this link to a student not enrolled in the course, the system must block the private results. Sharing the wrong link must never automatically create authorization—unless the product **intentionally** issues a bearer sharing capability for that content with its own dedicated policy (discussed later).

## 3. Threat Model: When the Exact URL Falls into the Wrong Hands

Never assume an attacker must brute-force millions of UUIDs. A user can obtain URLs through ordinary or accidental channels:

- An authorized user **forwards a link** in chat or email.
- The URL appears in screenshots, internal docs, browser history, or support tickets.
- List/search APIs or GraphQL return out-of-scope IDs.
- An export file references resources outside the tenant.
- The URL is recorded in server logs, analytics, or observability tools.
- The link is opened in a third-party app or a browser with extensions.
- An account that previously held permissions but **was revoked** keeps an old bookmark.
- An ID appears in notifications, webhooks, or message queues.
- Users guess sequential IDs—though that is **not the only exploitation vector**.

### Principals Needed in Testing

```text
anonymous        No session
viewerA          Permitted to read course 42 in tenant A
editorA          Permitted to edit course 42 content, not publish
publisherA       Permitted to publish course 42 when ABAC conditions hold
unrelatedUserA   Member of tenant A, unrelated to course 42
viewerB          Member of tenant B, not in tenant A
revokedUserA     Previously held permissions, now revoked
adminA           Admin of tenant A, not implicitly admin of tenant B
workerService    Infrastructure identity for authorized jobs
```

A well-targeted test takes an **existing, known resource ID from the fixture** and tests with an under-privileged user's token. No brute-forcing outside authorized systems is needed.

## 4. BOLA/IDOR: Knowing the ID Without Permission on the Object

**Broken Object Level Authorization (BOLA)**, often linked with **Insecure Direct Object Reference (IDOR)**, occurs when an endpoint accepts a caller-controlled resource reference without verifying the caller holds permission on **that exact object**.

```http
GET /api/enrollments/enrollment-19
Authorization: Bearer <other-student-token>
```

Another student might know `enrollment-19` via a shared link. If the backend fetches the record by ID and returns grades, phone numbers, or private notes, that is an object-level authorization flaw.

| Scenario | Authentication | Object-Level Authorization | Result |
| --- | --- | --- | --- |
| An views An's own enrollment | Valid | Valid per policy | May Permit |
| Binh views An's private enrollment | Valid | Invalid | Deny/404 |
| Anonymous views An's enrollment | Missing | Invalid | 401 or dedicated public response |
| Teacher from another course views An's enrollment | Valid | Wrong assignment/course | Deny/404 |
| Assigned teacher views unpublished grades | Valid | Still depends on field/action | Only permitted data |

**Do not confuse BOLA with missing authentication:** an endpoint can require a valid token and still suffer from BOLA if any logged-in user can access any ID.

### BOLA Also Occurs with Random IDs

A request targeting an exact UUID belonging to someone else must still be blocked. UUIDs lower random-guessing odds, yet do not replace `ownerId`, `assignment`, `tenantId`, and policy.

## 5. BFLA: Secret Admin URLs Do Not Protect Privileged Functions

Object-level is not alone. Functions such as `course:publish`, `grade:finalize`, `membership:assign_role`, and `policy:publish` require **function-level authorization**.

For example:

```http
POST /api/internal/9c18ce/course-42/publish
Authorization: Bearer <viewer-token>
```

Even though the path containing `9c18ce` is unpublished, a viewer may not publish. If the endpoint only checks login or assumes "nobody knows the route," that is **Broken Function Level Authorization (BFLA)**.

### Business Actions Do Not Depend on Route Names

```text
POST /api/v2/courses/42/publish
POST /api/v1/courses/42/state
PATCH /api/courses/42
GraphQL mutation publishCourse
Worker PublishCourseJob
```

If all these paths end up publishing the course, they must map to the **canonical action `course:publish`** and enforce at the same boundary. Giving a route an obscure name never patches legacy APIs or GraphQL resolvers calling repositories directly.

### Avoid Client-Declared Actions

```ts
// WRONG: client picks action "read" while backend runs publish.
const decision = await authorize({
  actor: req.user,
  action: req.body.action,
  resourceId: req.params.id,
});

if (decision === "Permit") {
  await publishCourse(req.params.id);
}
```

The server must know on its own that the handler performs `course:publish`. Never treat `req.body.action`, route aliases, or client-chosen GraphQL operation names as authority.

## 6. UUID, ULID, Sequential IDs, and Secret Tokens Are Not the Same

An identifier is **how an object is named**. A credential/capability is **proof permitting an action** when verified against policy.

| Type | Used For | Grants Permission Itself? |
| --- | --- | --- |
| Sequential ID like `1234` | Primary key/URL | No |
| Random UUID v4 | Opaque ID, harder to enumerate | **No** |
| UUID v7, ULID | Time-ordered IDs to a degree | **No** |
| Slug like `lap-trinh-web` | Friendly path | No |
| Metadata hash | Lookup, integrity depending on design | No unless bound to policy |
| Secret random share token | Bearer capability for specific action/resource | **Possibly**, if designed as a credential |
| Object storage signed URL | Capability limiting object/operation access | **Possibly**, within signature, expiry, and source permissions |
| JWT/OAuth access token | Presents authority to API via claims | Must verify issuer/audience/scope/time and required authorization |

**Never judge permissions by ID format**. Even a low-collision UUID can leak and carries no semantics of "who owns the resource." Conversely, a secret token with sufficient entropy, issued via an authorization decision and scoped narrowly, can be a valid **bearer authorization mechanism**.

### UUIDs Do Not Guarantee Permanent Secrecy

A UUID URL can appear elsewhere; IDs can also be copied before a user loses access. **Authorization must be checked every time** when resources are protected by current identity, membership, roles, and state.

## 7. Security Invariant: Every Entry Point Must Be Gated

Stated formally:

> For every request entering function F and every execution path E, without a **valid Permit** for subject–action–resource–context, F **must neither disclose protected data nor cause unauthorized side effects**.

```text
For each entryPoint E that reaches business function F:
  actor = verifiedAuthentication(request)
  resource = authoritativeResourceLookup(request.resourceId)
  action = serverCanonicalAction(F)
  context = trustedMembershipPolicyAndBusinessAttributes(actor, resource)

  decision = policyEngine.authorize(actor, action, resource, context)

  if decision != valid Permit:
      doNotExposeProtectedData()
      doNotCommitBusinessEffects()
  else:
      enforceDecisionAndExecutionGuards()
```

### Three Layers to Verify

| Layer | Goal | Observation |
| --- | --- | --- |
| **PDP** | Policy accurately Denies under-privileged users | Unit tests across role/owner/tenant |
| **PEP** | Route/service does not invoke function on Deny | HTTP/GraphQL/worker integration tests |
| **Execution** | No writes, enqueues, emails, or files prior to Deny | DB/outbox/queue/storage snapshots |

**An HTTP 403 does not prove zero side effects.** Some systems write to the DB or push jobs before middleware returns the error. Negative tests must compare state before and after, while still allowing valid Deny audits.

## 8. Placing PEPs at the Right Server-Side Boundaries

A **Policy Enforcement Point (PEP)** checks the authorization decision and blocks execution. Multiple PEPs can work together:

```mermaid
flowchart TD
    U[Client knowing exact URL] --> G[API gateway / authentication]
    G --> H[REST / GraphQL / RPC handler PEP]
    H --> S[Domain service authorization guard]
    S --> D[PDP: subject-action-resource-context]
    D --> P[PIP: role, membership, owner, tenant, status]
    D -->|Permit| R[Scoped repository / transaction]
    D -->|Deny / error| X[Do not execute]
    R --> O[Database + outbox]
    W[Worker / queue] --> S
```

- **Authentication:** identifies the real principal or workload, without deciding all permissions.
- **PIP:** loads trusted attributes such as tenant, roles, membership, owner, assignments, status.
- **PDP:** returns Permit/Deny/NotApplicable/Indeterminate per policy.
- **PEP:** enforces the result across call paths.
- **PAP:** manages canonical actions, policy versions, role permissions, and rule-combining semantics.

### Route Middleware Is Useful but Insufficient

```ts
router.post("/courses/:id/publish",
  requireAction("course:publish"), publishHandler);
```

If API v1 or a worker calls `publishRepository()` directly bypassing middleware, a bypass still exists. Place **guards on sensitive domain services**, or expose service APIs that permit only truly authorized business commands. Repositories should normally enforce tenant/resource constraints too.

## 9. Tenant-Aware Access: URL Tenant Does Not Prove Permission Either

Consider user An with `publisher` in tenant A and `viewer` in tenant B.

```text
Request:
  POST /api/tenants/tenant-A/courses/course-99/publish

Body:
  {"tenantId":"tenant-A"}

Source of truth:
  course-99.tenantId = tenant-B
```

**The server must not** conclude the course belongs to tenant A just because path and body agree. The authoritative tenant must come from the course repository. Likewise, roles must be loaded **in the resource's real tenant**, never merged across the entire account.

```text
Permit course:publish when:
  valid authn actor
  AND requestedTenant == course.tenantId
  AND activeMembership(actor, course.tenantId)
  AND publisher in roles(actor, course.tenantId)
  AND actor is assigned to that specific course
  AND course.status == approved
  AND business approval remains valid
```

### Never Use Query `tenantId` as an Unverified DB Security Context

```ts
// WRONG: tenant context is chosen by the client.
const tenant = req.query.tenantId;
const rows = await db.courses.findMany({
  where: { tenantId: tenant },
});
```

For collections, verify which tenant the actor may access before querying; for specific resource IDs, cross-check the resource's tenant against the requested tenant.

### Per-Tenant Roles

| Actor | Tenant A Role | Tenant B Role | Tenant B Course |
| --- | --- | --- | --- |
| An | Publisher | Viewer | Cannot publish solely via A's role |
| Binh | Tenant admin | Not a member | Cannot manage B's memberships |
| Chi | Viewer | Publisher | May publish in B if assignment/ABAC hold |

**An admin of one tenant is not a system-wide admin.** Even platform admins need dedicated policies specifying action, scope, purpose, and auditing; never use `isStaff` as an unconditional bypass.

## 10. Ownership, Assignments, and Object-Level Relations

Within the same tenant, access can differ by object:

```text
tenant A:
  course-42: An is editor
  course-43: An is only viewer
  course-44: An has no relation
```

Even if An knows all three URLs, `course:update_content` can Permit only course 42 (and still depends on status). It is insufficient when the server checks only:

```ts
// WRONG: an editor in tenant A cannot automatically edit all courses in A.
if (actor.rolesAtTenant.includes("editor")) {
  return updateCourse(courseId, patch);
}
```

A combined policy:

```text
active tenant membership
AND RBAC action entitlement
AND (object owner OR explicit editor assignment OR ReBAC editor relation)
AND ABAC resource.status == draft
AND field allowlist for content only
```

### ReBAC and URLs

A grant `course:42#editor@group:editors-A#member` may give group members editor rights on course 42. Yet belonging to `editors-A` does not open course 43 if **no grant relationship links to course 43**.

**Never infer permission because two objects share a tenant, URL prefix, or parent name.** Which relations propagate permissions must be explicitly defined by policy.

## 11. Read and Write Permissions Must Be Checked Separately

A URL may be shared to view metadata without granting editing or exporting.

| Action | Required Evidence | Never Infer From |
| --- | --- | --- |
| `course:read` | Viewer/editor/owner relation, tenant, visibility | Knowing course ID |
| `course:update_content` | Editor/owner, draft, allowed fields | Previously reading course |
| `course:publish` | Publisher, assignment, approval | Publish URL existing |
| `grade:read_private` | Teacher/learner in exact enrollment, field scope | Seeing course list |
| `grade:finalize` | Dedicated permission, workflow/SoD if needed | Having draft edit access |
| `report:export` | Action, dataset, tenant, row/field scope | Having preview access |
| `membership:assign_role` | Admin action and delegation ceiling | Viewing member list |
| `policy:publish` | PAP permission and approval | Knowing policy editor URL |

### HTTP Methods Are Not Policies Either

If `POST /courses/42/publish` is guarded yet `PATCH /courses/42` with `{"status":"published"}` goes unfiltered, publish permissions are still bypassed. **Actual business behavior** dictates the action, not just route names or HTTP methods.

## 12. Nested Resources: Child ID Must Belong to the Right Parent

A common bug:

```http
GET /api/courses/course-42/submissions/submission-99
```

The backend checks that the actor has access to `course-42`, then fetches `submission-99` by ID without verifying **submission-99 belongs to course-42** or that the user has access to `submission-99` (when it actually belongs to another course/tenant).

```text
Required:
  submission.courseId == course.id
  submission.tenantId == course.tenantId
  actor has permission for submission/action/fields
```

Illustrative SQL:

```sql
SELECT s.submission_id, s.course_id, s.tenant_id, s.content
FROM submissions AS s
JOIN courses AS c
  ON c.tenant_id = s.tenant_id
 AND c.course_id = s.course_id
WHERE s.submission_id = :submission_id
  AND s.course_id = :course_id
  AND s.tenant_id = :verified_tenant_id;
```

This query proves only **resource/tenant binding**. It **does not yet prove** the actor is permitted to read the submission. Combine it with PEP/PDP and field-level restrictions.

### Watch Paths with Multiple IDs

For `/tenants/A/courses/42/students/19/grades/77`, verify the course–student–grade chain. Checking only the tenant still allows an actor to view another student's data inside the same tenant.

## 13. Collections/Lists/Searches Do Not Rely on a Single Object URL

For `GET /api/courses`, there is no single course ID. The server must authorize **collection scope**, then query only permitted rows and fields.

```sql
SELECT c.course_id, c.title, c.status
FROM courses AS c
WHERE c.tenant_id = :verified_tenant_id
  AND (
    c.visibility = 'tenant_visible'
    OR EXISTS (
      SELECT 1 FROM course_memberships AS cm
      WHERE cm.tenant_id = c.tenant_id
        AND cm.course_id = c.course_id
        AND cm.user_id = :verified_user_id
        AND cm.status = 'active'
    )
  )
ORDER BY c.course_id
LIMIT :page_size;
```

**Checking that the user is a tenant member and returning all private courses in the tenant is not enough.** Queries must follow collection policies: visibility/owner/assignment/relations.

### Secondary Leakage Channels

- `totalCount`/pagination counting out-of-scope objects.
- Search/autocomplete surfacing private student names or course titles.
- Filtering/sorting on sensitive fields allowing data inference.
- Exports running a different query than the list API.
- GraphQL nested relations or DataLoader caches fetching unfiltered rows.
- Analytics APIs returning cross-tenant aggregates outside scope.

Even when individual object URLs are hard to guess, **collection endpoints can disclose every ID**. Protect list/search/aggregate endpoints, not only detail endpoints.

## 14. Server-Side Implementation: Data Models and Policy

The TypeScript example below illustrates an HTTP API using an authenticated session. Repository and framework interfaces are **illustrative contracts**, not a standalone runnable program.

### 14.1. Trusted Data

```ts
type CourseAction =
  | "course:read"
  | "course:update_content"
  | "course:publish";

type TenantRole = "viewer" | "editor" | "publisher" | "tenant_admin";

type VerifiedIdentity = {
  userId: string; // From authentication layer, never body.
};

type TenantMembership = {
  tenantId: string;
  userId: string;
  status: "invited" | "active" | "suspended" | "revoked";
  roles: readonly TenantRole[];
  expiresAtMs: number | null;
  revision: number;
};

type Course = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved" | "published";
  visibility: "private" | "tenant_visible";
  approvalValid: boolean;
  version: number;
};

type CourseRelation = {
  tenantId: string;
  courseId: string;
  userId: string;
  relation: "viewer" | "editor";
  status: "active" | "revoked";
};

type VerifiedCourseContext = {
  actorId: string;
  tenantId: string;
  roles: ReadonlySet<TenantRole>;
  membershipRevision: number;
  course: Course;
  relations: ReadonlySet<"viewer" | "editor">;
  assigned: boolean;
};

type Decision =
  | { effect: "Permit" }
  | { effect: "Deny"; reason: string };
```

**Trust boundary:** `VerifiedCourseContext` may only be constructed via backend authentication + PIP/repositories. Clients cannot supply `roles`, `relations`, or `approvalValid` to self-issue Permits.

### 14.2. Loading Context by Authoritative Resource

```ts
async function resolveCourseContext(
  identity: VerifiedIdentity,
  requestedTenantId: string,
  courseId: string,
): Promise<VerifiedCourseContext | null> {
  // Course ID in the URL only identifies the object to check.
  const course: Course | null = await courseRepo.findById(courseId);

  if (!course || course.tenantId !== requestedTenantId) {
    return null;
  }

  const membership: TenantMembership | null =
    await membershipRepo.findCurrent(identity.userId, course.tenantId);

  const now = Date.now();
  if (
    !membership ||
    membership.userId !== identity.userId ||
    membership.tenantId !== course.tenantId ||
    membership.status !== "active" ||
    (membership.expiresAtMs !== null &&
      membership.expiresAtMs <= now)
  ) {
    return null;
  }

  // Repositories must preserve object/tenant/relationship integrity.
  const [relations, assigned] = await Promise.all([
    relationRepo.activeForUserAndCourse({
      tenantId: course.tenantId,
      courseId: course.id,
      userId: identity.userId,
    }),
    assignmentRepo.isAssigned({
      tenantId: course.tenantId,
      courseId: course.id,
      userId: identity.userId,
    }),
  ]);

  const effective = new Set<"viewer" | "editor">();
  for (const relation of relations as CourseRelation[]) {
    if (
      relation.status === "active" &&
      relation.userId === identity.userId &&
      relation.courseId === course.id &&
      relation.tenantId === course.tenantId
    ) {
      effective.add(relation.relation);
    }
  }

  return {
    actorId: identity.userId,
    tenantId: course.tenantId,
    roles: new Set(membership.roles),
    membershipRevision: membership.revision,
    course,
    relations: effective,
    assigned: assigned === true,
  };
}
```

This example assumes `requestedTenantId` comes from the path and is compared against the resource. For endpoints without tenant in the path, the resolver can load the resource first and use **`course.tenantId`** to look up membership. If resource/PIP fails, the handler must **fail closed**, never returning `null` and falling back to a default permissive tenant.

### 14.3. PDP: Role + Owner/Relation + State

```ts
function decideCourseAction(
  ctx: VerifiedCourseContext,
  action: CourseAction,
): Decision {
  if (ctx.tenantId !== ctx.course.tenantId) {
    return { effect: "Deny", reason: "TENANT_MISMATCH" };
  }

  const isOwner = ctx.course.ownerId === ctx.actorId;
  const isEditor = ctx.relations.has("editor");
  const isViewer = ctx.relations.has("viewer");

  switch (action) {
    case "course:read":
      return (isOwner || isEditor || isViewer ||
          ctx.course.visibility === "tenant_visible")
        ? { effect: "Permit" }
        : { effect: "Deny", reason: "NOT_VISIBLE" };

    case "course:update_content":
      return (
        (isOwner || isEditor) &&
        ctx.course.status === "draft"
      ) ? { effect: "Permit" }
        : { effect: "Deny", reason: "NOT_EDITOR_OR_DRAFT" };

    case "course:publish":
      return (
        ctx.roles.has("publisher") &&
        ctx.assigned &&
        ctx.course.status === "approved" &&
        ctx.course.approvalValid
      ) ? { effect: "Permit" }
        : { effect: "Deny", reason: "NOT_PUBLISHER_OR_APPROVED" };

    default:
      return { effect: "Deny", reason: "UNKNOWN_ACTION" };
  }
}
```

In this example, `tenant_visible` courses can be read by any **active tenant member**; the resolver already verified membership. Do not copy this condition verbatim into public/anonymous endpoints. `publisher` is only a candidate role: assignment, status, and approval are still required.

### 14.4. Never Compare Two URL/Query IDs to Verify Ownership

This pattern is wrong:

```ts
// WRONG: userId in URL is also client-controlled.
if (req.params.userId === req.query.ownerId) {
  return res.json(await loadPrivateRecord(req.params.recordId));
}
```

Compare authenticated identity against repository owner/relationship **on the selected resource**, never two parameters both read from the request.

## 15. PEP Handler: Knowing the UUID Still Cannot Bypass Permissions

Course read endpoint:

```ts
async function getCourse(
  req: RequestContext,
  res: ResponseContext,
) {
  const identity = await authn.requireVerifiedUser(req);
  if (!identity) return res.sendStatus(401);

  let ctx: VerifiedCourseContext | null;
  try {
    ctx = await resolveCourseContext(
      identity,
      req.params.tenantId,
      req.params.courseId,
    );
  } catch {
    await auditAuthzUnavailable(req, "ATTRIBUTES_UNAVAILABLE");
    return res.sendStatus(503);
  }

  // May return 404 to avoid disclosing out-of-scope objects.
  if (!ctx) return res.sendStatus(404);

  const decision = decideCourseAction(ctx, "course:read");
  if (decision.effect !== "Permit") {
    await auditAuthzDenied(req, "course:read", ctx.course.id);
    return res.sendStatus(404);
  }

  // Do not serialize entire DB row containing sensitive fields.
  return res.status(200).json({
    id: ctx.course.id,
    title: await courseRepo.readAuthorizedTitle(ctx.course.id),
    status: ctx.course.status,
  });
}
```

This code illustrates a **backend contract**; `RequestContext`, `ResponseContext`, and repositories must be implemented in the real framework. The query reading `title` must share the verified tenant/resource scope or read from the already-loaded consistent row; never call a separate unrestricted repository merely because the handler returned Permit.

### Why Also Check the Response?

An endpoint might block updates yet still return a row containing `privateNotes` or `studentEmails` due to a default serializer. **Field-level authorization** must restrict what is read, even for actors permitted to view metadata.

### PEP in Domain Services

If `getCourse` is protected while GraphQL calls `courseRepo.findById` directly and returns data, security remains incomplete. Domain services should expose methods **already bound to permissions and scope**, instead of letting every caller invoke raw repositories.

## 16. Updating Content: Protected Actions and Transaction Guards

An editor may update a draft course's title, but must not send a body changing `tenantId`, `ownerId`, or `status`.

```http
PATCH /api/tenants/tenant-A/courses/course-42/content
Content-Type: application/json

{
  "title": "New course",
  "status": "published",
  "tenantId": "tenant-B",
  "ownerId": "attacker"
}
```

If the server runs `update(req.body)`, a lower permission escalates into publish/transfer/owner assignment. That is **mass assignment** combined with field/function-level bypass.

### Parser Accepting Only Content Fields

```ts
type ContentPatch = {
  title?: string;
  description?: string;
};

type ParseResult =
  | { ok: true; value: ContentPatch }
  | { ok: false };

function parseContentPatch(body: unknown): ParseResult {
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    return { ok: false };
  }

  const fields = Object.entries(body);
  const allowed = new Set(["title", "description"]);

  if (fields.length === 0 || fields.some(([key, value]) =>
    !allowed.has(key) || typeof value !== "string")) {
    return { ok: false };
  }

  const data = body as Record<string, string>;
  if (data.title !== undefined && data.title.length > 200) {
    return { ok: false };
  }

  return {
    ok: true,
    value: {
      ...(data.title !== undefined ? { title: data.title } : {}),
      ...(data.description !== undefined
        ? { description: data.description } : {}),
    },
  };
}
```

Production code needs richer validation: Unicode length, empty values, content format, sizes, and business rules. Yet **server-side allowlisting** is core; TypeScript types and hidden UI fields do not stop clients from sending extra JSON.

### Handler Executes Only on Permit

```ts
async function updateCourseContent(
  req: RequestContext,
  res: ResponseContext,
) {
  const identity = await authn.requireVerifiedUser(req);
  if (!identity) return res.sendStatus(401);

  const patch = parseContentPatch(req.body);
  if (!patch.ok) return res.sendStatus(400);

  let ctx: VerifiedCourseContext | null;
  try {
    ctx = await resolveCourseContext(
      identity,
      req.params.tenantId,
      req.params.courseId,
    );
  } catch {
    return res.sendStatus(503);
  }

  if (!ctx) return res.sendStatus(404);

  const decision = decideCourseAction(ctx, "course:update_content");
  if (decision.effect !== "Permit") return res.sendStatus(403);

  // Contract: repository must re-verify tenant/owner/relation,
  // status, permission, and version at commit per policy.
  const outcome = await courseService.updateContentWithGuards({
    actorId: ctx.actorId,
    tenantId: ctx.tenantId,
    courseId: ctx.course.id,
    requiredAction: "course:update_content",
    expectedCourseVersion: ctx.course.version,
    expectedMembershipRevision: ctx.membershipRevision,
    patch: patch.value,
  });

  if (outcome === "forbidden") return res.sendStatus(403);
  if (outcome === "conflict") return res.sendStatus(409);
  if (outcome !== "updated") return res.sendStatus(503);

  return res.sendStatus(204);
}
```

**The name `updateContentWithGuards` does not enforce permissions by itself.** Its implementation must genuinely check those conditions, including active editor relation and unchanged tenant/resource permissions. Passing `expected*Version` arguments does not replace real consistency enforcement.

## 17. SQL: Protecting Resource and Tenant Boundaries at the Data Layer

A single-ID query:

```sql
-- WRONG if used for private data without other permission checks.
SELECT * FROM courses WHERE course_id = :course_id;
```

Better for tenant-scoped resources:

```sql
SELECT course_id, tenant_id, status, version
FROM courses
WHERE course_id = :course_id
  AND tenant_id = :verified_tenant_id;
```

Yet this query **protects only tenant binding**: if an actor belongs to A but cannot read private course 42 in A, object-level relation/policy is still required.

### Query Verifying Relation Permission on Read

```sql
SELECT c.course_id, c.title
FROM courses AS c
WHERE c.course_id = :course_id
  AND c.tenant_id = :verified_tenant_id
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = c.tenant_id
      AND m.user_id = :authenticated_user_id
      AND m.status = 'active'
  )
  AND (
    c.visibility = 'tenant_visible'
    OR c.owner_id = :authenticated_user_id
    OR EXISTS (
      SELECT 1
      FROM course_relations AS rel
      WHERE rel.tenant_id = c.tenant_id
        AND rel.course_id = c.course_id
        AND rel.user_id = :authenticated_user_id
        AND rel.relation IN ('viewer', 'editor')
        AND rel.status = 'active'
    )
  );
```

This is a sample SQL query illustrating **row scoping**. Expired memberships, nested groups, specific roles/actions, and field-level constraints require additional predicates. DB tables and columns are hypothetical; never copy verbatim when your real schema differs.

### Transaction Guard for Writes

```sql
UPDATE courses
SET title = :new_title,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND course_id = :course_id
  AND status = 'draft'
  AND version = :expected_course_version;
```

This `UPDATE` **does not yet check actor, owner/editor relation, or current membership**. It is only **part** of the guard. The system must re-verify the remaining conditions at write time within an appropriate transaction/consistency mechanism, avoiding stale Permits after role revocation.

## 18. Row-Level Security Is Defense in Depth, Not Complete Authorization

PostgreSQL RLS can filter rows by tenant when configured correctly. **Illustrative** example:

```sql
ALTER TABLE courses ENABLE ROW LEVEL SECURITY;
ALTER TABLE courses FORCE ROW LEVEL SECURITY;

CREATE POLICY courses_tenant_read ON courses
FOR SELECT USING (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')
);
```

Pay attention to:

1. `app.tenant_id` is set only by the server from **verified tenant context**; clients must never run SQL setting the tenant.
2. App DB role lacks `BYPASSRLS` or superuser privileges; check table ownership and `FORCE ROW LEVEL SECURITY`.
3. Connection pools do not leak the prior request's tenant setting.
4. Other RLS policies on the same table combine via **OR** if permissive; a broader policy can leak rows even when the tenant policy above is strict. Review the full permissive/restrictive composition.
5. Check privileges on functions, views, background jobs, migration/maintenance connections, and all query paths.
6. Tenant-based RLS **does not decide** `course:publish`, `grade:finalize`, or field-level permissions.

Never treat an RLS-enabled database as an excuse to skip server policies: **tenant isolation and business authorization must work together**, not be delegated solely to one SQL setting.

## 19. Download/Export URLs: Knowing the File Path Does Not Grant Download Permission

An API may protect `POST /reports/export` yet serve the file at:

```text
/downloads/7cbfae8e-9df7-4b3b-bd9d-a992a343b4a5.csv
```

If the file download path checks only whether the ID exists, anyone holding the URL can download the data, even after the owner's export permission was revoked.

### Export and Download Are Two Actions

| Stage | Required Authorization |
| --- | --- |
| `report:preview` | Dataset row/field scope for the viewer |
| `report:export` | Permission to generate a copy of data, possibly requiring approval |
| Export worker | Valid remaining actor/delegation or bounded capability |
| `report:download` | Permission on **that specific file**, tenant, owner, expiry |
| File/object storage | Never make objects public merely because keys are hard to guess |
| Share link | If offered, dedicated capability policy, not just file UUID |

An export file needs trusted metadata:

```text
fileId
tenantId
requesterId
datasetScope
fieldClassification
createdAt/expiresAt
storageKey
sharingPolicy / download policy
```

### Download PEP

```text
GET /api/reports/files/{fileId}/download

1. Authenticate actor or verify file-specific capability.
2. Load authoritative file metadata.
3. Verify tenant, owner/access grant, status/TTL.
4. Only after Permit stream data or issue short-scoped signed URL.
5. Audit file download and outcome.
```

Never leave a storage bucket/object globally public because filenames are UUIDs. Storage prefixes such as `tenant-A/exports/file-77.csv` are not authorization.

## 20. Exception: A Secret Sharing Link Is a Bearer Capability

Here an important distinction is needed.

**A URL containing a genuinely secret random token** can be designed so **access is proven by possession of the token**—for example, a user creating a 30-minute read-only share link for a document. That is an **intentional policy decision**, not the default for all resource URLs.

For example:

```text
Private identifier URL:
  /documents/document-42
  -> Requires authn + user-based ACL/relationship.

Explicit capability link:
  /share/v1/<high-entropy-secret-token>
  -> Server verifies token, scope, TTL, revocation,
     allowed action/resource/conditions.
```

| Attribute | Private Resource URL with UUID | Explicit Bearer Capability URL |
| --- | --- | --- |
| Purpose | Identifies object | Grants access under a bounded grant |
| Is URL secrecy a condition? | **No** | **Yes**, when intentionally designed by policy |
| Issuer/grant | Not necessarily | Must have issuing authority |
| Action scope | Decided by RBAC/ABAC/ACL | Explicitly bound to token |
| TTL/revocation | Follows user permissions | Must define TTL and revocation path |
| Who with URL can use it? | Only otherwise authorized users | Token holder meeting policy, optionally plus authn |
| Risk if URL leaks | ID leaked, yet PEP still blocks | Leaked token **may grant access** |
| Handling | Do not treat URL as secret | Protect token like a credential |

**Do not dismiss bearer capabilities:** signed URLs and magic/share links can be completely legitimate. Yet they represent **authn/authz by possession of a secret**, requiring adequate entropy, scope, expiration, audience, revocation, monitoring, and usage policies.

### When Not to Use a Bearer-Only Link

- Highly sensitive data or scenarios requiring recipient identity verification.
- Write/delete/role-grant operations, grade changes, or account edits.
- Data requiring per-recipient audit attribution rather than link-level auditing.
- Permissions needing instant multi-system revocation not supported by offline tokens.
- Unacceptable risk from unauthorized link forwarding.

In those cases, require **both token and authentication** or avoid share links.

## 21. Designing Scoped and Time-Bounded Capability Links

A share grant might contain:

```text
grantId = share-77
resourceId = document-42
tenantId = tenant-A
action = document:read
issuedBy = user:An
expiresAt = 2026-12-01T15:00:00Z
status = active
maxUses = 1 (if needed)
revocationRevision = 4
tokenHash = SHA256(randomSecret)
```

The actual token is given to the recipient once during issuance. The database can store a **hash** of a high-entropy token to reduce secret exposure if the DB is read; for cryptographically random high-entropy tokens, fast hashes suit lookup models, unlike low-entropy passwords which require password KDFs.

### Tokens Must Be Truly Unpredictable

- Generate using a cryptographically secure random generator, never `Math.random()`.
- Size token entropy to the risk; e.g., **32 random bytes** for a bearer link.
- Never use emails, timestamps, sequential IDs, guessable codes, or Base64-encoded object IDs as secrets.
- Never reuse the object's primary UUID as both identifier and bearer permission.
- Bind the token to **grant/action/resource/tenant/expiry**, rather than checking only string format.
- Rate limiting, monitoring, and brute-force detection add complementary defense.

### Node.js Example: Generating Secret and Storing Hash

```ts
import { randomBytes, createHash } from "node:crypto";

function newShareToken(): {
  rawToken: string;
  tokenHash: string;
} {
  const rawToken = randomBytes(32).toString("base64url");
  const tokenHash = createHash("sha256")
    .update(rawToken, "utf8")
    .digest("hex");

  return { rawToken, tokenHash };
}

function hashPresentedToken(rawToken: string): string {
  return createHash("sha256")
    .update(rawToken, "utf8")
    .digest("hex");
}
```

**Limitation:** this code only generates tokens/hashes; **it does not issue grants or check permissions**. The issuer must authenticate the link creator, verify `document:share_link` on the resource, persist the scoped/TTL grant, audit, and only then deliver the token over an appropriate channel.

### When Using the Link

```text
1. Receive secret token.
2. Validate encoding/length, hash token, and look up authoritative grant.
3. Verify grant is active, unexpired, unrevoked, and unconsumed.
4. Verify grant points to the exact document and tenant.
5. Permit only document:read (not update/delete).
6. Verify resource is still shareable under platform policy.
7. For one-time links: consume atomically with the operation per contract.
8. Return limited data, with no-store when needed; audit access.
```

For `maxUses=1`, increment usage **atomically**: two concurrent requests must never both observe `uses=0` and both succeed when policy allows only one use.

## 22. Object Storage Signed URLs Are Bounded Credentials, Not IDs

A storage service can issue a presigned URL for an object with bounded HTTP method and expiry. Once issued and presented by a holder, authorization relies on **valid signature and the issuer's privileges/scope** under the storage mechanism.

Key distinctions:

- **A signed URL itself is a bearer capability**. Anyone holding the URL can usually use it within its validity window and storage conditions without necessarily logging into the application.
- Therefore, **the issuance step** of a presigned URL must be guarded by server authorization for user, file, tenant, and action.
- Keep scope narrow: exact object, operation (e.g., GET), file type, and short TTL.
- Never let users pick arbitrary storage keys and have the server sign them using service-account privileges.
- Have a revocation/short-TTL policy for sensitive content; some storage backends cannot revoke single URLs immediately without rotating credentials, deleting objects, or proxying via an authorizing gateway.
- Audit issuance and downloads where possible; storage access logs may have limited actor attribution.

### Proper Issuance Workflow Example

```text
Client requests download file-77
  -> authenticate user
  -> load file-77 metadata (tenant, owner, state)
  -> authorize report:download on file-77
  -> generate short-lived GET-only signed URL for exact storage object
  -> return URL
```

Do not do this:

```text
GET /sign?objectKey=tenant-B/private/file-88
  -> service account signs any arbitrary key
```

When membership-based revocation must take effect on **every download**, a streaming download gateway running authz per request may fit better than issuing long-lived URLs.

## 23. Leakage Channels for URLs and Sensitive Tokens

With **ordinary identifier URLs**, leaking a URL must never grant permission. With **bearer capabilities**, leaking a URL is leaking a credential.

| Channel | Risk | Mitigation |
| --- | --- | --- |
| Browser history | Another user on the machine opens the link | Avoid long-lived bearer links, session hygiene |
| `Referer` header | Token-bearing URL sent to external sites | Set appropriate `Referrer-Policy`, avoid third-party embeds on token pages |
| Access/proxy logs | Raw URL/query strings with tokens logged | Redact tokens, control log access/retention |
| Analytics | Full URL sent to third parties | Strip secrets from tracking |
| Screenshots/support tickets | Links copied or captured | Block/mask secrets in documentation |
| Email/chat forwarding | Other recipients can use bearer link | Short TTL, recipient limits, extra authn |
| Link preview bots | May fetch link before user | Never mutate via GET, sensible one-time rules |
| Browser extensions | May read URLs/content per extension rights | Limit TTL and scope |
| Shared caches/CDNs | Private content cached for others | `Cache-Control` and authorization-aware caching |
| Error monitoring | Stack traces capture full URLs | Sanitize telemetry |
| Redirects | Token leaked via redirect URLs | Avoid redirecting with bearer tokens |

### `Referrer-Policy` and Third-Party-Free Pages

If a page opened via secret URL loads assets from external domains, certain Referer or analytics settings can leak the URL. Use `Referrer-Policy: no-referrer` on sensitive capability pages and restrict third-party assets. Although modern browsers have safer defaults, never rely solely on browser defaults when tokens act as credentials.

### Avoid Long-Lived Tokens in URLs

Properly secured cookies/sessions or exchanging a **one-time URL token for a short-lived session** keeps secrets out of address bars, logs, and history—though the exchange flow itself must protect against CSRF, token fixation, expiry bypass, session binding flaws, and privacy leaks. Never treat exchanging a token for a cookie as automatic immunity from all risks.

## 24. Caches, CDNs, Proxies, and Page Metadata

A system can enforce a strict PEP at the API yet accidentally **cache private responses** and serve them to another user.

```text
User An: GET /courses/course-42/grades -> 200 private data
Shared cache: key based solely on URL
User Binh: GET same URL -> receives An's cached response
```

This cannot be fixed by making the URL longer; it needs **cache isolation**.

### Cache Protections

- For personalized data or bearer tokens, consider `Cache-Control: private, no-store` or suitable settings.
- Shared caches/CDNs must key by tenant/identity/authorization context when caching private data is allowed; otherwise, **do not cache**.
- Never let a CDN strip `Authorization`/`Cookie` and serve data by path alone.
- GraphQL DataLoader/SSR caches must isolate per request/tenant/subject; never reuse objects serialized with elevated field access.
- When roles, memberships, owners, or policies change, invalidate Permit/response caches by dependency or version.
- Check that `ETag`, `304 Not Modified`, and conditional requests never leak out-of-scope existence or bypass authorization.

### HTML Pages and Metadata

Even when APIs protect content, SSR/HTML can still leak IDs, titles, or sensitive data in:

- SEO/Open Graph metadata.
- JSON bootstrap state.
- Prefetch payloads.
- Error/debug pages.
- Client-side route manifests.
- Source maps containing sensitive config.

Never embed unauthorized data into HTML and "hide it with CSS." **The server must filter before serialization**, even for visually hidden content.

## 25. Never Use GET to Mutate Data Just Because the URL Is Secret

A link such as:

```text
https://app.example.invalid/approve?secret=<token>
```

is dangerous if `GET` **automatically approves/deletes/transfers** when opened by a user, link scanner, or preview bot.

### Separate Opening a Link from Confirming an Action

For sensitive actions:

1. `GET` may display a confirmation screen / limited info without mutating state.
2. The user authenticates or presents the valid capability and **actively confirms** via POST/command.
3. Check authorization, CSRF if cookie-based, one-time token/status/version.
4. Commit atomically, audit, prevent replay.

**Secret URLs do not make GET mutations safe.** Link preview tools can inadvertently trigger them ahead of the recipient. For magic login links or exchange flows with different semantics, design carefully against prefetching, CSRF, and replay per threat model.

### CORS and CSRF

- **CORS is not authorization**: restricting browser cross-origin reads does not mean server requests were blocked or data cannot leak through another client.
- **CSRF** protects requests relying on ambient credentials like cookies, never replacing object/tenant policies.
- **`SameSite` cookies** help, yet are insufficient alone for action authentication and anti-CSRF across all setups.
- Header-based bearer token endpoints still require scope and permission checks; never assume "no cookies" equals complete safety.

## 26. Workers, Queues, Webhooks, and Service-to-Service Must Check Too

An HTTP API can have tight guards while a worker pulls an ID from a queue:

```json
{
  "type": "PublishCourseJob",
  "courseId": "course-99",
  "tenantId": "tenant-A",
  "isAuthorized": true
}
```

If the worker's service account holds permissions across all tenants and trusts `isAuthorized=true`, a low-privilege user can trigger high-privilege actions (**confused deputy**).

### Job Policy

| Element | Must Verify |
| --- | --- |
| Producer | Who is allowed to enqueue that action? |
| Workload identity | Does the calling service/worker present trusted credentials? |
| Business actor | Which user/unit requested the action? |
| Delegation/capability | Is there verified delegation matching actor/action/resource/tenant/TTL? |
| Resource | Tenant/status/version from the repository |
| Execution | Policy still valid per commitment, transaction guard |
| Retry | Does not re-run post-revocation/expiry or duplicate commits |
| Audit | Records business actor and workload, decision, and outcome |

A queue message containing a resource UUID or case ID **carries no authorization** without a trusted capability/delegation. Build workers as independent PEPs or have them call always-enforcing domain services.

### Webhooks

When receiving callbacks containing resource IDs, verify sender authenticity / event signature, tenant/resource binding, and action policy. Never trust a callback merely because its URL is a hard-to-guess secret string; webhook secrets are credentials needing separate rotation, scope, and replay protection.

## 27. Rate Limiting, Logging, and Detecting Resource Probing

Opaque IDs help curb automated enumeration, while rate limiting/WAFs help reduce abuse. Still, **these are defense in depth**.

A system should monitor:

- Spikes in `Deny/404` rates per actor or IP.
- One token querying many out-of-scope objects.
- Repeated cross-tenant ID/membership mismatches.
- Requests hitting unauthorized legacy/admin endpoints.
- Unusual rates of share-link issuance or usage.
- Repeated download failures and revoked/expired link tokens.
- APIs returning Deny while business side effects still occurred.

Never log full secret URLs/tokens verbatim. Use trace IDs and error codes, alongside hashes or token IDs incapable of self-granting access. Never rely on logging in place of authorization guards.

### Do Not Leak Existence via Error Responses

An API may choose:

```text
401 when unauthenticated
403 when authenticated but unauthorized
404 when hiding existence of out-of-scope resources
503 when PDP/PIP cannot verify due to infrastructure failure
409 when resource/permission version conflicts
```

`403` vs. `404` is a contract/visibility-policy choice; **the core rule is never leaking content or causing unauthorized effects**. Keep bodies, metadata, and existence signals consistent when preventing enumeration; never return object titles in error responses or expose glaring discrepancies across secondary endpoints.

Never skip permission checks just because you return `404`. A simple `404` on a non-existent route does not prove routes with real resources will Deny.

## 28. Fail Closed: Do Not Execute Without a Trustworthy Permit

A policy engine can return multiple states:

| State | Meaning | Safe Behavior |
| --- | --- | --- |
| `Permit` | Valid permission over trusted context | Execute with obligations and guards |
| `Deny` | Insufficient permission | Do not execute |
| `NotApplicable` | No matching policy | Never self-allow |
| `Indeterminate` | Unable to decide | Do not execute |
| PDP timeout | Decision source unresponsive | Do not execute, appropriate error |
| PIP fails to load membership | Cannot prove actor holds permission | Never grant default role |
| Resource repo error / missing tenant | Authoritative resource unknown | Never guess from client headers |
| Invalid policy version | Cannot prove Permit | Never fall back to broader rules |
| Expired cached Permit | Old decision untrustworthy | Never extend indefinitely |

Wrong examples:

```ts
// WRONG: policy service fails, allow because URL is a UUID.
const allowed = await authorize(ctx).catch(() => true);

// WRONG: block only on Deny; undefined/NotApplicable proceeds.
if (decision?.effect !== "Deny") {
  await updateCourse();
}
```

**Fail closed does not mean every error returns 403**; infrastructure errors can return 503 and races 409. Yet without a trustworthy Permit, **never update, emit events, send emails, generate files, or disclose private data**.

## 29. TOCTOU and Revoking Access After a URL Was Shared

Permissions change over time: users are invited, removed from courses, roles revoked, courses moved between tenants, or approvals expire.

```text
t0: An is editor of course-42 and knows the URL.
t1: PDP returns Permit for PATCH content.
t2: Admin removes An from the editor group.
t3: In-flight request proceeds to commit the update.
```

If policy requires permissions to hold at commit, this is **time-of-check/time-of-use (TOCTOU)**.

### Controls

- Use transactions/row locks, expected versions, and resource guards.
- Re-check membership, roles, owner/relationships, and approvals per consistency contract.
- If permissions live in another service, use revisions/leases or mechanisms enforcing the revocation commitment.
- Never reuse cached Permits beyond TTL or across newer graph/policy revisions.
- Ensure outbox/events are written only inside successful transactions.
- Audit distinguishes PDP Permit at `t1` from `Conflict/NotExecuted` at `t3`.

A single `UPDATE ... WHERE tenant_id = ? AND version = ?` **is insufficient** if a revoked editor grant is not checked by that query. Test race ordering using deterministic barriers/hooks rather than relying on `sleep(100)`.

### Old URL Bookmarks

Once An loses permissions while keeping a bookmark to course 42, subsequent requests must be denied under current policy. **No principle grants ongoing access merely because a user once knew the URL.**

## 30. Test Matrix: Detecting BOLA Without Guessing URLs

Fixture:

```text
tenant A:
  course-42: draft, editor An, viewer Binh
  course-43: approved, publisher Chi, not shared with An
  enrollment-19: belongs to course-42, student Dung

tenant B:
  course-99: private, owner Hoa
  enrollment-90: belongs to course-99

principals:
  An: editor of course-42 in tenant A
  Binh: viewer of course-42 in tenant A
  Chi: assigned publisher for course-43 in tenant A
  Hoa: owner of course-99 in tenant B
  revokedAn: An after editor relation was revoked
```

### Object/Function/Tenant Tests

| Actor | Request with **Real ID** | Expected |
| --- | --- | --- |
| An | GET course-42 | May Permit |
| An | PATCH content of draft course-42 | May Permit |
| Binh | PATCH content of course-42 | Deny |
| An | GET private, unshared course-43 | Deny/404 |
| An | POST publish course-43 | Deny |
| Chi | POST publish approved course-43 | May Permit |
| An | GET tenant B course-99 | Deny/404 |
| Hoa | GET tenant B course-99 | May Permit |
| An | GET tenant B enrollment-90 | Deny/404 |
| Binh | GET Dung's private grades on enrollment-19 | Deny per field/object policy |
| Anonymous | GET private course UUID | Discloses no content |
| revokedAn | PATCH course-42 using old bookmark | Deny |
| An | PATCH status=published via content API | Reject mass assignment |
| An | GET list/search containing tenant B courses | Returns no unauthorized objects/counts |
| Worker lacking delegated grant | Publish course-43 | Does not execute |
| PIP timeout | GET private course-42 | Never self-allows |
| Another user's cached response | GET same private URL | Never receives wrong actor's data |

**Include positive controls**: if every endpoint returns 500, negative tests can pass falsely. Confirm authorized actors succeed, and unauthorized actors are blocked **on the exact same existing resource**.

## 31. TypeScript Unit Tests: Policy Independent of ID Unpredictability

Example using Vitest, constructing inputs verified by trusted resolvers.

```ts
import { describe, it, expect } from "vitest";

const course42: Course = {
  id: "7b4e9a32-68c9-49db-bbea-6a25db2d1371",
  tenantId: "tenant-A",
  ownerId: "owner-other",
  status: "draft",
  visibility: "private",
  approvalValid: false,
  version: 10,
};

const editorCtx: VerifiedCourseContext = {
  actorId: "An",
  tenantId: "tenant-A",
  roles: new Set(["editor"]),
  membershipRevision: 5,
  course: course42,
  relations: new Set(["editor"]),
  assigned: false,
};

describe("opaque URL is not authorization", () => {
  it("permits editor only for allowed action", () => {
    expect(decideCourseAction(editorCtx, "course:update_content")
      .effect).toBe("Permit");
    expect(decideCourseAction(editorCtx, "course:publish")
      .effect).toBe("Deny");
  });

  it("denies unrelated user even when UUID is known", () => {
    const unrelated = {
      ...editorCtx,
      actorId: "Binh",
      roles: new Set<TenantRole>(["viewer"]),
      relations: new Set<"viewer" | "editor">(),
    };
    expect(decideCourseAction(unrelated, "course:read")
      .effect).toBe("Deny");
  });

  it("denies a tenant mismatch", () => {
    const wrongTenant = {
      ...editorCtx,
      tenantId: "tenant-B",
    };
    expect(decideCourseAction(wrongTenant, "course:read")
      .effect).toBe("Deny");
  });

  it("denies update after course stops being draft", () => {
    const published = {
      ...editorCtx,
      course: { ...course42, status: "published" as const },
    };
    expect(decideCourseAction(published, "course:update_content")
      .effect).toBe("Deny");
  });
});
```

Here `course42.id` is intentionally a long UUID. None of the test cases generates another UUID or guesses IDs: **access comes from actor/action/resource/context**, never from ID shape.

**Note:** pure PDP unit tests do not prove handlers actually invoke the PDP, PIP loads the right tenant, or the DB avoids writing before denial.

## 32. Integration Tests: Deny and No-Side-Effect on the Exact Same URL

API tests must run through real authentication/authorization and assert business state.

```ts
import request from "supertest";
import { expect, it } from "vitest";

// Test server fixture must issue sessions/tokens via trusted authn.
// Method names below are hypothetical project repository interfaces.
it("viewer knowing course UUID cannot update course", async () => {
  const courseId = "7b4e9a32-68c9-49db-bbea-6a25db2d1371";
  const before = await testRepo.course(courseId);
  const beforeEvents = await testOutbox.forResource(courseId);

  const response = await request(testApp)
    .patch("/api/tenants/tenant-A/courses/" +
      courseId + "/content")
    .set("Authorization", "Bearer " + tokens.viewerBinh)
    .send({ title: "Unauthorized content" });

  expect([403, 404]).toContain(response.status);
  expect(await testRepo.course(courseId)).toEqual(before);
  expect(await testOutbox.forResource(courseId))
    .toEqual(beforeEvents);
});

it("editor can update allowed field on same UUID", async () => {
  const courseId = "7b4e9a32-68c9-49db-bbea-6a25db2d1371";

  const response = await request(testApp)
    .patch("/api/tenants/tenant-A/courses/" +
      courseId + "/content")
    .set("Authorization", "Bearer " + tokens.editorAn)
    .send({ title: "Valid title" });

  expect(response.status).toBe(204);
  expect((await testRepo.course(courseId)).title)
    .toBe("Valid title");
});
```

Reset fixtures between tests. For asynchronous side effects, compare queues/outboxes/files/email test sinks too. **Never infer a test PASSED from HTTP 403** if underlying state changed.

### Test Every Role Against the Exact Same UUID

An effective pattern:

```text
Existing resource course UUID X:
  viewer role -> read Permit, update Deny
  editor role -> update draft Permit, publish Deny
  publisher role but unassigned -> publish Deny
  assigned publisher + approved -> publish Permit
  tenant B user -> read/update Deny
  revoked role -> update Deny
```

This verifies policy rather than ID guesswork.

## 33. Testing Capability Links, Signed URLs, and Caching

When a product **supports link sharing**, dedicate a test suite to bearer-capability semantics.

| Case | Expected |
| --- | --- |
| No token | No access to private data |
| Exact, active random token for right resource/action | May Permit per share policy |
| Token off by one character | Deny |
| Expired token | Deny |
| Revoked token | Deny |
| Document A token used on Document B | Deny |
| Read-only token used for PATCH/DELETE | Deny |
| Tenant A token used to reach Tenant B object | Deny |
| Concurrent two requests on one-time bearer token | Does not exceed `maxUses` |
| Issuer loses share permission and policy requires revocation | Deny |
| Token appears in logs | Redacted/restricted |
| Cached response for token A served to token B | Forbidden |
| Signed download URL used with method other than GET | Blocked by storage scope |
| Expired signed URL | Storage/gateway denies per policy |
| Link preview bot issues GET | Triggers no unintended mutations |
| Share token forwarded | Follows bearer policy or recipient authn binding |
| Proper `Referrer-Policy` set | Token does not leak to third parties in tests |

### Never Treat a "Valid" URL as Proof of a Verified Actor

When policy accepts a bearer token **without login**, audits may identify only **the share grant/token ID and request metadata**, unable to verify exactly which human used the link. If the product requires per-person attribution, require authentication and bind the recipient explicitly.

## 34. Review Checklist and Pitfalls to Avoid

### Common Mistakes

1. **"ID is a UUID so no permission check needed."** — Wrong: IDs can leak or be sent by others.
2. **"UI hid the Admin button."** — Wrong: endpoints can still be called directly.
3. **"API requires login."** — Insufficient: needs object/action/tenant scope.
4. **"User has editor role in tenant."** — Insufficient: object may not be assigned.
5. **"Path tenant A matches body tenant A."** — Insufficient: actual resource may belong to B.
6. **"GET list is safe because item IDs are hard to guess."** — Wrong: list itself exposes IDs and data.
7. **"Just a secret file download URL."** — Without capability design, knowing the link downloads the data.
8. **"Using signed URLs means no issuance control needed."** — Wrong: server signs only after authorizing exact file/action.
9. **"403 proves there is no bug."** — Wrong if DB/job/event mutated before Deny.
10. **"CORS blocks all unauthorized access."** — Wrong: CORS is a browser policy, not API authorization.
11. **"Tenant RLS suffices."** — Wrong when row/field/business-function policies are needed; another permissive RLS policy can also open rows.
12. **"Internal workers are always trusted."** — Wrong when service accounts act on behalf of users without checking authorization.
13. **"Link tokens can live forever."** — Dangerous when URLs act as bearer credentials.
14. **"No need to re-check bookmarked URLs."** — Wrong: permissions may have been revoked.
15. **"Treat unknown PDP results as Allow."** — Wrong: fail closed.
16. **"One middleware protects all routes."** — Wrong if GraphQL/legacy/RPC bypass domain guards.

### Pull Request Checklist

- [ ] Every sensitive endpoint/action has an explicit canonical action.
- [ ] Principal/workload authentication is genuinely verified.
- [ ] PIP loads resource tenant/owner/assignment from authoritative sources.
- [ ] PEP/PDP checks action + object/tenant/context.
- [ ] Create uses parent/collection scope, never trusting body `tenantId`.
- [ ] List/search/aggregate/export filter by row and field.
- [ ] All REST v1/v2/GraphQL/RPC/worker routes enforce equivalently.
- [ ] Input DTOs prevent mass assignment of privileged fields.
- [ ] DB transactions preserve authorization invariants during writes.
- [ ] Error responses disclose no out-of-scope data.
- [ ] Caches/CDNs/sessions never share responses across wrong principals/tenants.
- [ ] Share/signed URLs are issued with proper authority, scope, TTL, and revocation.
- [ ] Audits log decisions/outcomes and actor/action/resource/tenant; no raw secrets logged.
- [ ] Unit + integration + negative + positive + concurrency tests have passed.

Checklists are review guides, not proof a system was tested. Report only tests that actually ran.

## 35. Practice Exercises

A multi-tenant learning platform has:

```text
Tenant A:
  course-42 (UUID X): draft, editor An, viewer Binh
  course-43 (UUID Y): approved, assigned publisher Chi
  enrollment-19: student Dung, private grades

Tenant B:
  course-99 (UUID Z): private, owner Hoa
  report-file-77: export containing tenant B student data

Endpoints:
  GET    /api/tenants/:tenantId/courses/:id
  PATCH  /api/tenants/:tenantId/courses/:id/content
  POST   /api/tenants/:tenantId/courses/:id/publish
  GET    /api/reports/files/:fileId/download
  POST   /api/reports/files/:fileId/share-link
  GET    /share/:token
  GraphQL publishCourse and export worker
```

Tasks:

1. **Build a threat model:** identify at least five ways a user can learn an exact URL without having permission.
2. **Write policies:** RBAC/ABAC/ReBAC/tenant rules for `course:read`, `update_content`, `publish`, and `report:download`.
3. **Fix a vulnerable handler:** replace open `courseRepo.findById(req.params.id)` with actor/resource/context resolution + PDP/PEP.
4. **Protect nested resources:** course ID and enrollment ID must match the real tenant/course, preventing BOLA.
5. **Design a collection query:** return only permitted rows/fields and accurate scoped `totalCount`.
6. **Design a write transaction:** re-check editor relation, course version/status, and tenant when a role is revoked before commit.
7. **Design a capability link:** high-entropy secret token, issuer permission, document/file scope, TTL, revocation, and one-time semantics if needed.
8. **Protect downloads:** compare an authenticated download gateway vs. signed URLs and when each is appropriate.
9. **Audit leakage paths:** Referrer, history, analytics, logs, CDN, ETag, and SSR bootstrap payloads.
10. **Design 12+ tests:** use **the exact same real UUIDs** across authorized/unauthorized actors, cross-tenant, caches, workers, expired links, and fault injection.
11. **Design auditing:** actor, action, resource, tenant, permission source, policy version, authorization decision, and outcome; avoid logging secrets.
12. **Write a bug report:** a viewer knows a private course URL and GET returns data. State expected/observed behavior, root cause, patch, and regression test.

### Self-Check Question

**Scenario:** To protect student grades, a dev team changed URLs from `/grades/123` to `/grades/4dc57c51-38f1-431d-9d59-1a9a22f4fb92`. The backend still checks only "request has a valid session," then fetches the record by ID and returns the grade. A student accidentally receives a classmate's URL.

**Answer:** This is still **BOLA/IDOR**. The UUID only reduces ID guessing; it does not prove the holder is authorized to view the grade. The backend must authenticate the student, load the authoritative enrollment/grade, verify owner/instructor assignment, tenant, and field permissions, and return only permitted data. If unauthorized, Deny/404 without revealing content; add a regression test calling the **exact known UUID URL** with two different students' tokens.

## Key Takeaways

**URLs, UUIDs, slugs, or secret paths do not replace authorization.** Knowing a URL does not mean a user may read, edit, delete, publish, or download data. For private resources, the **server** must enforce **subject–action–resource–context**, roles, object relations, tenant, status, and active policies across every entry point; hidden UI links or rate limits are only supporting layers.

**Bearer capabilities/signed URLs are intentional exceptions**, not an excuse to skip checks: tokens must be credentials issued by an authorized actor, with explicit scope, entropy, TTL, revocation, forwarding limits, and leak protections. Distinguish **locator URLs** from **possession-based capability URLs**.

Ultimately, only **server-side PEP/PDP/PIP, query/transaction guards, fail-closed behavior, auditing, and testing side effects** prove that knowing the exact URL still cannot bypass access control.

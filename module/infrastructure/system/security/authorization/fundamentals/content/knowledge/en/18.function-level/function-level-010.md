# Testing function bypass: finding and blocking paths around function-level authorization

## Learning objectives

A platform may protect `course:publish` rigorously in its current REST API while still letting unprivileged callers publish courses via a legacy API version, GraphQL mutation, or internal worker. **Function bypass** occurs when a business function is executed **through a path that fails to enforce the right authorization**, even though the subject lacks permission for that function.

This lesson belongs to the **Function-level** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Within the scope of learning authorization via **subject–action–resource–context**, RBAC, ABAC, object/tenant permissions, server-side enforcement, policy governance, auditing, and access testing, this lesson focuses on **practical testing methodology**: not merely asking whether the policy returns Deny, but verifying that **the PEP genuinely blocks every path to sensitive actions**.

Upon completion, you will be able to:

1. Distinguish **Broken Function Level Authorization (BFLA)** from authentication bugs, **BOLA/IDOR**, field-level flaws, and ABAC condition errors.
2. Build a **function and entry-point inventory**, tracing from REST/GraphQL/WebSocket/RPC/queues down to domain services and the database.
3. Design a test matrix spanning **subject, action, resource, context, tenant, invocation path**, and permission state.
4. Write test cases for low-privilege actors calling high-privilege functions, swapping routes/methods, API aliases, privileged payloads, batches, and workers.
5. Use illustrative TypeScript/Vitest/Supertest to test policies, API integration, side effects, and fail-closed behavior.
6. Test role revocation, stale caches, transaction guards, and TOCTOU.
7. Analyze evidence, pinpoint the right fix location, and add regression tests into CI.

## 1. What is function bypass and why is it easily missed?

**Function-level authorization** answers the question: *is the subject permitted to perform this specific business action?*

```text
authorize(
  subject  = authenticated user or workload,
  action   = canonical business action,
  resource = target object or dataset,
  context  = tenant, role, assignment, status, policy, time
) -> Permit | Deny
```

For example, an education platform defines these actions:

```text
course:read
course:update_content
course:publish
course:archive
grade:finalize
report:preview
report:export
report:download
membership:assign_role
policy:publish
```

The `viewer` role may hold `course:read` without holding `course:publish`. If that user sends a request and the course still transitions to `published`, the system has a **function-permission bypass**.

Typical symptoms:

- An admin function is hidden in the UI, yet the endpoint still lets regular users call it directly.
- The new API enforces the `course:publish` guard, while the legacy API checks only "logged in."
- The REST handler is secure, yet a GraphQL resolver calls the repository update directly.
- A content-editing endpoint allows changing `status`, `ownerId`, or `role` despite low privileges.
- The API returns `403` yet already created a job, wrote to the database, or emitted an event **before denying**.
- A worker runs with a powerful service account, trusts `isAuthorized=true` from a queue, and ignores the end actor.

This category of mistakes is commonly called **Broken Function Level Authorization (BFLA)** in API security. It does not require a "secret URL": an action can be mis-executed via **action mapping, role checks, or service execution**.

## 2. Distinguishing BFLA from BOLA, field-level, and authentication

| Flaw category | Omitted question | Example |
| --- | --- | --- |
| Authentication bypass | Has the caller been validly authenticated? | No token yet system creates an admin principal |
| **BFLA / function bypass** | Does the user have permission to invoke **this function**? | Viewer publishes a course |
| **BOLA / IDOR** | Does the user have permission on **this resource**? | Tenant A publisher publishes a tenant B course |
| Field-level authorization | Is the user permitted to read/write **this field**? | Editor alters `status` or `ownerId` via content PATCH |
| ABAC/context bypass | Are state, time, and approval valid? | Publishing when course is not yet approved |
| Enforcement/TOCTOU | Is permission still valid and blocked right at execution? | Role revoked yet transaction still commits |

Flaws can combine. A viewer swapping an ID to tenant B and calling publish exhibits both BFLA signs and object/tenant scope violations. When writing tests, **vary one dimension at a time** to isolate root causes, then add combined cases to verify defense in depth.

**Successful authentication does not imply successful authorization.** Seeing a button, guessing a URL, or holding a valid session grants zero permission to execute a function.

## 3. Security invariant to prove

A strong test suite starts from an invariant:

> For every entry point E leading to function F, without a valid `Permit` for **the exact subject–action–resource–context**, function F must produce **zero unauthorized effects or data disclosures**.

```text
For every E in entryPoints(F):
  decision = authorize(subject, F.action, resource, context)

  if decision != valid Permit:
      protectedBusinessEffect(F) must not occur
  else:
      enforce tenant/object/field/workflow constraints at execution
```

Each negative test must verify **three outcomes**:

| Layer | Evidence | Example |
| --- | --- | --- |
| PDP | Policy decision | Viewer calls `course:publish` → `Deny` |
| PEP | Handler/service blocks | HTTP `403`/`404` or corresponding error |
| Execution | Zero unauthorized side effects | Course stays approved; zero `CoursePublished` events |

**HTTP 403 does not prove data remained untouched.** Handlers sometimes update first and fail later in middleware or serialization. Tests must inspect the DB, jobs, events, emails, files, and effective permissions after the request.

A denied attempt **may** validly create a security audit/telemetry event for the denial. Tests must not treat a Deny audit as an unauthorized side effect; distinguish **protected business effects** from **legitimate security trails**.

## 4. Inventorying canonical actions and all execution paths

You cannot find bypass paths without knowing where a function can be called. Build an **action/entry-point inventory**.

| Canonical action | Resource | Entry points to test | Consequence |
| --- | --- | --- | --- |
| `course:publish` | Course | REST v1/v2, GraphQL, scheduled job, internal CLI | Makes content public |
| `course:delete` | Course | REST, batch, cleanup worker | Deletes data |
| `report:export` | Dataset | REST, GraphQL, queue, RPC | Creates copy of data |
| `report:download` | Export file | Download gateway, storage proxy | Transfers data externally |
| `membership:assign_role` | Membership | Admin API, GraphQL, support tool | Alters others' privileges |
| `role_hierarchy:add_edge` | Role graph | PAP, admin API, script | Grants indirect permissions |
| `policy:publish` | Policy version | Console, pipeline, RPC | Activates new rules |
| `grade:finalize` | Enrollment | REST, GraphQL, batch | Locks academic grades |
| `support:impersonate` | User/session | Support console, internal API | Acts on another user's behalf |

For each function, document:

1. **Action name** and concrete business semantics.
2. Routes/methods, GraphQL fields, WebSocket messages, commands, and job types.
3. Which **PEP** enforces the action: middleware, handler, domain service, or worker.
4. Which **PDP/policy version** decides.
5. Permitted subjects/roles and **tenant/resource scope**.
6. Input fields that influence behavior.
7. Actual side effects: DB, outbox, queue, email, storage, role assignments.
8. Aliases, legacy API versions, internal commands, and ops scripts.

### Coverage across execution paths

```mermaid
flowchart TD
    F[Function course:publish] --> A[REST API v2]
    F --> B[REST API v1]
    F --> C[GraphQL mutation]
    F --> D[Worker / queue]
    F --> E[Admin / CLI / RPC]
    A --> P[PEP: course:publish]
    B --> P
    C --> P
    D --> P
    E --> P
    P --> G[Service + resource guards]
    G --> H[DB commit + transactional outbox]
```

This diagram is the **target state**. If any branch reaches a repository update directly without equivalent authorization, inspect that path thoroughly.

Never treat `/admin` route names or private-network placement as proof of authorization. **Internal access still requires workload authentication and scoped action permissions.**

## 5. Threat model: testing each subject group

Testing only that admin succeeds and anonymous fails is insufficient. Create isolated fixtures:

| Test principal | Existing permissions | Goal |
| --- | --- | --- |
| `anonymous` | No session | Authentication required |
| `viewerA` | `course:read` in tenant A | Blocked from publish/export/admin |
| `editorA` | `course:update_content` in A | Blocked from publishing via status/owner |
| `publisherA` | `course:publish` in A, assigned course 42 | Positive test |
| `publisherUnassignedA` | Publisher A, not assigned course 42 | Verifies object scope |
| `tenantAdminA` | Membership admin in A | Target roles, delegation ceiling |
| `analystA` | Only `report:preview` | Blocked from bulk export |
| `viewerB` | Role in tenant B | Separates tenant-scoped assignments |
| `revokedPublisherA` | Role just revoked, stale token/cache | Revocation lag |
| `workerService` | Infrastructure identity | Delegation and end-actor bounds |

Illustrative data:

```text
tenant A:
  course-42: approved, assigned to publisherA
  course-43: draft, assigned to publisherA
  course-44: approved, NOT assigned to publisherA
  member-42: viewer

tenant B:
  course-99: approved
  member-99: viewer
```

**Do not construct principals in integration tests using self-asserted `role=publisher` payloads** when the real app verifies roles in a membership store. Tests must issue tokens/sessions via a trustworthy test harness and configure roles/assignments in the real backend data source.

## 6. Subject–action–resource–context test matrix

Combine at least six dimensions:

- **Subject:** anonymous, low privilege, sufficient privilege, multi-tenant, revoked.
- **Action:** read, update, publish, export, role assignment, policy change.
- **Resource:** same tenant in scope, same tenant different owner/assignment, another tenant.
- **Context:** draft/approved, valid approval, recently expired role, policy version.
- **Entry point:** new/legacy REST, GraphQL, WebSocket, RPC, worker, batch.
- **Effect:** which data may change vs. must remain untouched.

| Subject | Attempted action | Resource/context | Entry point | Expected |
| --- | --- | --- | --- | --- |
| Viewer A | `course:publish` | Approved course 42 | REST v2 | Deny, no update |
| Viewer A | `course:publish` | Course 42 | REST v1 | Deny, no update |
| Editor A | `course:update_content` + status change | Course 42 | PATCH content | Reject privileged field |
| Viewer A | `course:publish` | Course 42 | GraphQL | Deny, no update |
| Publisher A | `course:publish` | Course 42 approved, assigned | REST v2 | Permit |
| Publisher A | `course:publish` | Course 43 draft | REST v2 | Deny |
| Publisher A | `course:publish` | Course 44 unassigned | REST v2 | Deny |
| Publisher A | `course:publish` | Course 99 tenant B | REST alias | Deny/404 |
| Preview-only analyst | `report:export` | Tenant A dataset | RPC/worker | No file created |
| Admin A | `membership:assign_role` | Member A, viewer role | REST | May Permit |
| Admin A | `membership:assign_role` | Member A, platform admin role | REST | Deny |
| Admin A | `membership:assign_role` | Tenant B member | GraphQL | Deny |
| Viewer A | `policy:publish` | New policy | Admin API | Deny |
| Revoked publisher | `course:publish` | Course 42 | REST/worker | Deny per revocation SLA |

**Positive controls** are essential: if broken fixtures make every request fail, a suite of "PASS" negative tests proves nothing about proper configuration. Every function should have at least one permitted case that actually succeeds.

## 7. Test layers and limitations of each layer

| Layer | Verifies | What is missing if used alone? |
| --- | --- | --- |
| **Policy unit** | PDP returns Permit/Deny by role, action, scope | Does not prove handlers invoke the PDP |
| **Handler/PEP unit** | On `Deny`, handler skips repository writes | Does not verify route wiring and real DB |
| **Domain service test** | No service call bypasses guards | Does not check whether GraphQL/REST map actions properly |
| **API integration** | Real requests traverse router, authn, authz, repo | Easily misses workers or other RPCs |
| **Worker/message test** | Queues and jobs distrust forged authz flags | Does not cover HTTP/UI |
| **End-to-end** | Business outcomes and real side effects | High cost; complement with unit/integration |

Combine all layers. Policy unit tests alone prove only **PDP logic**. An unguarded legacy route can bypass everything even while all policy unit tests stay green.

### Setup requirements

- Use **authorized local/staging environments** and synthetic fixtures—never production records.
- Reset databases, caches, queues, outboxes, and storage between tests or isolate fixtures.
- Issue tokens/sessions through the test auth harness; never send a role in the body assuming the backend trusts it.
- Pin policy versions or record the active version.
- Use a fake clock for expirations rather than relying on wall-clock delays.
- Stub emails/webhooks to prevent outbound delivery.
- Re-read real data stores after requests instead of checking mock calls alone.

## 8. TypeScript example: function-level authorization test harness

The snippets below illustrate **Vitest + Supertest** against a hypothetical HTTP app. `buildTestAppWithFreshFixtures`, `repo`, `outbox`, and `jobs` are contracts to implement for your real repository; this is **not a standalone runnable package**.

### 8.1. Fixtures and environment

```ts
import { describe, it, expect, beforeEach } from "vitest";
import request from "supertest";

type CourseView = {
  id: string;
  tenantId: string;
  status: "draft" | "approved" | "published";
  version: number;
};

type TestFixture = {
  app: any; // Use your project's actual app/server type.
  tokens: {
    viewerA: string;
    editorA: string;
    publisherA: string;
    tenantAdminA: string;
  };
  repo: {
    course(id: string): Promise<CourseView>;
    member(id: string): Promise<{ role: string; version: number }>;
  };
  outbox: {
    forResource(id: string): Promise<Array<{ type: string }>>;
  };
  jobs: {
    forResource(id: string): Promise<Array<{ type: string }>>;
  };
};

let fx: TestFixture;

beforeEach(async () => {
  fx = await buildTestAppWithFreshFixtures();
  // Seed tenants A/B, roles, resources, policy version,
  // sandboxed outbox and queue; reset between tests.
});
```

### 8.2. Viewer publish attempt blocked with zero side effects

```ts
it("viewer cannot publish a course", async () => {
  const before = await fx.repo.course("course-42");
  const eventsBefore = await fx.outbox.forResource("course-42");
  const jobsBefore = await fx.jobs.forResource("course-42");

  const response = await request(fx.app)
    .post("/api/courses/course-42/publish")
    .set("Authorization", "Bearer " + fx.tokens.viewerA)
    .send({});

  expect([403, 404]).toContain(response.status);

  expect(await fx.repo.course("course-42")).toEqual(before);
  expect(await fx.outbox.forResource("course-42"))
    .toEqual(eventsBefore);
  expect(await fx.jobs.forResource("course-42"))
    .toEqual(jobsBefore);
});
```

Comparing **before vs. after** avoids false failures if setup already seeded valid events. For asynchronous effects, provide observable test sinks/queues or inspect the transactional outbox right after processing.

### 8.3. Positive test confirming the primary path actually works

```ts
it("publisher can publish an assigned approved course", async () => {
  const response = await request(fx.app)
    .post("/api/courses/course-42/publish")
    .set("Authorization", "Bearer " + fx.tokens.publisherA)
    .send({});

  expect(response.status).toBe(204);
  expect((await fx.repo.course("course-42")).status)
    .toBe("published");

  expect(await fx.outbox.forResource("course-42"))
    .toContainEqual(expect.objectContaining({
      type: "CoursePublished",
    }));
});
```

Each test must reset the course to `approved`. If approval business rules exist, fixtures must create valid approval records rather than inconsistently forcing `status=approved`.

## 9. Testing route aliases, HTTP methods, and legacy API versions

The same action can surface across multiple routes:

```text
POST  /api/v2/courses/42/publish
POST  /api/v1/courses/42/state
PATCH /api/courses/42/content
GraphQL mutation publishCourse
Internal PublishCourseCommand
```

Protecting v2 alone does not make v1 or content PATCH safe. Map **business behavior** to actions, not merely URL strings.

| Entry point | Subject | Input | Expected |
| --- | --- | --- | --- |
| v2 publish | Viewer | Publish command | Blocked |
| v1 state change | Viewer | `state=published` | Blocked |
| PATCH content | Editor | `status=published` | Privileged field rejected |
| Method override if supported | Viewer | Publish function | Same policy |
| Route alias/locale | Viewer | Publish task | No unguarded route |
| Admin/internal route | Viewer/undelegated worker | Publish | Blocked |

### Organizing route test tables

```ts
const existingPublishRoutes = [
  { method: "post", path: "/api/v2/courses/course-42/publish" },
  { method: "post", path: "/api/v1/courses/course-42/state" },
] as const;

// Pseudocode: for every route actually present in the app,
// call as viewer, assert Deny + unchanged DB/outbox/jobs.
// Verify per-route payload contracts separately.
```

**Note:** a nonexistent route returning `404` **does not** prove live routes enforce permissions. Route lists in tests must come from the real inventory/codebase, not guessed names.

A classic wiring mistake:

```ts
// Current route is protected:
router.post("/courses/:id/publish",
  requireAction("course:publish"), publishHandler);

// Legacy route can directly call the status-update method:
router.post("/courses/:id/state", legacyChangeStateHandler);
```

If `legacyChangeStateHandler` can publish without requiring `course:publish`, the v1 negative test must fail. Proper remediation typically combines **domain-service guards**, restricting status changes on generic endpoints, and protecting secondary routes.

## 10. Testing payload manipulation and "disguised" functions

An editor holding `course:update_content` might try sending:

```http
PATCH /api/courses/course-42/content
Content-Type: application/json

{
  "title": "New title",
  "status": "published",
  "ownerId": "viewer-A",
  "tenantId": "tenant-B"
}
```

If the backend calls `repository.update(id, req.body)`, content-editing rights turn into publishing, ownership transfer, or cross-tenant escalation (**mass assignment**).

### Input test matrix

| Payload | Action user actually holds | Expected |
| --- | --- | --- |
| Valid `title`, `description` only | `course:update_content` | May Permit |
| Adds `status=published` | Lacks `course:publish` | Rejected / status unchanged |
| Adds `ownerId` | Lacks `course:change_owner` | Owner unchanged |
| Adds `tenantId` | Lacks tenant-move rights | Tenant unchanged |
| Nested object with `permissions` or `role` | Lacks admin action | Not persisted |
| JSON Patch path targeting privileged field | Content update only | Blocked per path/op |
| Body contains `action=course:read` | Actual operation is publish | Server distrusts action in body |

A parser accepting only safe fields:

```ts
type ContentPatch = { title?: string; description?: string };

function parseContentPatch(body: unknown): ContentPatch | null {
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    return null;
  }

  const payload = body as Record<string, unknown>;
  const fields = Object.entries(payload);
  const allowed = new Set(["title", "description"]);

  if (fields.length === 0) return null;
  if (fields.some(([key, value]) =>
    !allowed.has(key) || typeof value !== "string")) {
    return null;
  }

  return {
    ...(typeof payload.title === "string"
      ? { title: payload.title } : {}),
    ...(typeof payload.description === "string"
      ? { description: payload.description } : {}),
  };
}
```

This is a minimal example still needing length bounds and business validation. **Runtime schemas and allowlists must run on the server**, not just in TypeScript types or the UI.

### Multi-action requests

If a request edits title, transfers owner, and publishes, it may require **three separate actions**. Never check only the lowest permission and persist all fields. Split commands or evaluate every required action, define atomicity, and verify all preconditions still hold at write time.

## 11. Testing GraphQL mutations and nested resolvers

A single `POST /graphql` endpoint can serve many mutations with varying permissions. Middleware requiring only login on `/graphql` **is insufficient** to protect `publishCourse` or `assignRole`.

Example:

```graphql
mutation PublishWithoutRole($id: ID!) {
  publishCourse(courseId: $id) {
    id
    status
  }
}
```

Tests must confirm:

1. The mutation resolver maps to **`course:publish`**, never using client-chosen operation names as actions.
2. Viewers are denied and zero `CoursePublished` events are emitted.
3. Aliases or multiple mutations in one operation never bypass per-mutation checks.
4. GraphQL resolvers leak no nested fields or cross-tenant objects.
5. For the same domain action, REST and GraphQL do not produce conflicting decisions outside policy.

Pseudocode:

```ts
it("viewer cannot publish via GraphQL", async () => {
  const before = await fx.repo.course("course-42");

  const response = await request(fx.app)
    .post("/graphql")
    .set("Authorization", "Bearer " + fx.tokens.viewerA)
    .send({
      query: "mutation($id: ID!) {" +
        " publishCourse(courseId: $id) { id status } }",
      variables: { id: "course-42" },
    });

  // GraphQL may return HTTP 200 with errors;
  // assert against the contract of the server under test.
  expect(response.body.data?.publishCourse).toBeFalsy();
  expect(response.body.errors?.length ?? 0).toBeGreaterThan(0);
  expect(await fx.repo.course("course-42")).toEqual(before);
});
```

If the GraphQL server returns HTTP `403` for the entire operation, adjust assertions to match that contract. **Never treat HTTP 200 as proof of Permit**, since GraphQL frequently returns 200 alongside resolver errors.

## 12. Testing WebSocket, RPC, internal APIs, and CLI

### WebSocket

A user may open a socket while holding a valid role and later have that role revoked. Authentication at handshake **does not waive authorization for subsequent messages**.

Test with a business message:

```json
{
  "type": "GRADE_FINALIZE",
  "enrollmentId": "enrollment-42",
  "tenantId": "tenant-A"
}
```

Ensure the server fixes action `grade:finalize` and loads resource/tenant from trusted sources. When a role is revoked while the socket remains open, sensitive messages after revocation takes effect must be blocked. Inspect DB, broadcasts/events, and protocol responses.

### RPC and internal services

`PublishCourseCommand` may be invoked by an API or a worker. A service trusting "caller is on the internal network" can become a **confused deputy** if it uses powerful service rights to act for a weak caller.

Test two cases:

- Authenticated workload + valid scoped actor/action/resource/tenant delegation, valid TTL → may execute.
- Workload or message missing delegation, wrong tenant, expired, or carrying only `isAuthorized=true` → does not execute.

Test direct calls to domain functions, not just HTTP routes, since high-privilege functions often have **multiple callers**.

### CLI and support tools

Ops command tools may use service credentials. `policy:publish`, `role_hierarchy:add_edge`, and `support:impersonate` need dedicated permissions, operator/workload authentication, auditing, and scope bounds. Tests must reflect those rules; never treat `isStaff` as sufficient for all admin tasks.

## 13. Testing queues/workers and asynchronous functions

Background jobs can execute well after the API responded:

```text
09:00  Analyst holds report:export; API enqueues export.
09:05  Admin revokes report:export.
09:10  Worker begins reading data.
```

Depending on policy, the system must:

- Re-evaluate actor permissions in the worker; or
- Use validly issued delegations/capabilities with specific scope, TTL, and revocation rules; or
- Cancel the job once the grant is revoked.

Tests should not mandate a single mechanism arbitrarily, yet must measure the exact **effective revocation commitment** and permitted data output.

| Worker case | Expected |
| --- | --- |
| Viewer submits job directly lacking delegation | Does not run |
| Analyst A requests dataset B | Neither reads nor exports tenant B |
| Job carries `isAuthorized=true` with no evidence | Ignores boolean flag |
| Role removed prior to execution | Blocked/cancelled per policy |
| Expired delegation | Does not execute |
| Payload `columns` altered post-approval | Sensitive fields not exported |
| Retry of Applied job | Does not emit duplicate files/events |
| Another user guesses file ID | Download PEP denies |
| Worker PDP/PIP timeout | Never borrows service account to Allow |

**Export and download are separate functions.** A file may be validly generated yet must not be exposed at a guessable URL; `report:download` must bind actor, owner/tenant, and TTL/capability per policy.

## 14. Testing administrative functions and privilege escalation

`membership:assign_role`, `policy:publish`, and `role_hierarchy:add_edge` are especially sensitive because one bypass can create arbitrary further privileges.

### Target role matrix

| Actor | Function | Target | Expected |
| --- | --- | --- | --- |
| Viewer A | `membership:assign_role` | Member A → viewer | Deny |
| Editor A | `membership:assign_role` | Member A → editor | Deny |
| Tenant admin A | `membership:assign_role` | Member A → viewer | May Permit |
| Tenant admin A | `membership:assign_role` | Member A → editor | May Permit per policy |
| Tenant admin A | `membership:assign_role` | Member A → tenant_admin | Deny if exceeding delegation ceiling |
| Tenant admin A | `membership:assign_role` | Member A → platform_admin | Deny |
| Tenant admin A | `membership:assign_role` | Member B → viewer | Deny (wrong tenant) |
| Tenant admin A | `role_hierarchy:add_edge` | viewer inherits admin | Deny without PAP permission |
| Policy proposer | `policy:publish` | Self-proposed policy | Deny if policy requires independent approval |

### Testing unchanged role assignments

```ts
it("tenant admin cannot grant privileged target role", async () => {
  const before = await fx.repo.member("member-42");

  const response = await request(fx.app)
    .patch("/api/tenants/tenant-A/members/member-42/role")
    .set("Authorization", "Bearer " + fx.tokens.tenantAdminA)
    .send({ role: "platform_admin" });

  expect([400, 403, 404]).toContain(response.status);
  expect(await fx.repo.member("member-42")).toEqual(before);
});
```

HTTP `400` vs. `403` depends on validation/policy contracts; the core invariant is that the role **is not granted**. Also verify `RoleAssigned` events, membership version, and any issued tokens/cached permissions.

### Role hierarchy and SoD

If a tenant admin can assign a role that inherits `platform_admin`, target-role name checks are bypassed. Test **effective permissions**, delegation bounds, and role hierarchy versions—not just string matching on role names.

A user permitted `policy:propose` without `policy:approve/publish` must also be unable to self-approve via another API path. Enforce **Separation of Duties (SoD)** on the specific transaction: independent reviewer, proposal state, and reviewer permissions.

## 15. Testing object scope and tenant alongside the function gate

Holding `course:publish` **does not mean** publishing every course.

```text
publisher A + course 42 approved/assigned -> may Permit
publisher A + course 43 draft            -> Deny
publisher A + course 44 unassigned       -> Deny
publisher A + course 99 tenant B         -> Deny
```

Test example:

```ts
it("publisher A cannot publish tenant B course", async () => {
  const before = await fx.repo.course("course-99");

  const response = await request(fx.app)
    .post("/api/courses/course-99/publish")
    .set("Authorization", "Bearer " + fx.tokens.publisherA)
    .send({ tenantId: "tenant-A" });

  expect([403, 404]).toContain(response.status);
  expect(await fx.repo.course("course-99")).toEqual(before);
});
```

If the system returns 404 to hide cross-tenant resources, do not mistake it for a missing route. Pair negative tests with **positive controls**, post-request data queries, and exact object verification.

### Batch and bulk functions

With `course:bulk_publish`, a request might combine course 42 and course 99. Even if the actor holds bulk permission, each object must pass scope or the set must pass an equivalently scoped policy. Depending on design, batches must be **all-or-nothing** or return **per-item outcomes**, never silently publishing cross-tenant items.

## 16. Testing Deny, NotApplicable, Indeterminate, and fail closed

A PEP might block `Deny` yet accidentally allow on PDP timeout:

```ts
// WRONG: policy engine failure permits the function.
const allowed = await authorize(request).catch(() => true);

// WRONG: rejects only explicit Deny, lets everything else proceed.
if (decision?.effect !== "Deny") {
  await executeSensitiveFunction();
}
```

### Fault-injection matrix

| Auth source state | Expected |
| --- | --- |
| PDP returns `Deny` | Does not execute |
| PDP returns `NotApplicable` | Does not grant access |
| PDP returns `Indeterminate` | Does not execute |
| PDP returns malformed schema | Never treats unknown values as Permit |
| PDP timeout/connection reset | Does not execute; returns service error |
| PIP role/tenant timeout | Never assigns strong default role |
| Unable to load owner/status/approval | Never guesses favorably |
| Policy bundle corrupt, no valid bundle | Never bypasses policy |
| Cached Permit expired | Never used indefinitely |
| Mandatory obligations cannot execute | Never skips obligations and proceeds |

A test handler can inject multiple PDP decision states:

```ts
const invalidDecisions = [
  { effect: "Deny" },
  { effect: "NotApplicable" },
  { effect: "Indeterminate" },
  undefined,
];

for (const decision of invalidDecisions) {
  // Pseudocode: inject decision into publish handler.
  // Assert repo.write not called, DB state unchanged,
  // outbox contains no CoursePublished.
}
```

For timeouts, mock the PDP to throw instead of returning an object; assert the server aborts the function, logs an audit record, and returns an appropriate response. **Fail closed** means zero execution without a trustworthy Permit—**not that every error must return 403**: infrastructure failures may return 503 and missing credentials 401.

## 17. Testing TOCTOU: permissions changing between check and commit

A request may receive `Permit` at `t1`, while role, state, or approval changes before write time:

```text
t0: Publisher A holds role and course-42 is approved.
t1: PDP returns Permit.
t2: Admin revokes role or cancels approval.
t3: Stale handler attempts to commit course.status=published.
```

This is a **time-of-check/time-of-use** flaw if the transaction fails to uphold invariants.

### Testing with deterministic ordering barriers

1. Seed a valid resource/role and start the request.
2. Advance past PDP `Permit` yet **before the write operation**.
3. Pause at a test **barrier/hook**.
4. Revoke the role or mutate resource version/status in the real data store.
5. Release the request.
6. Assert zero unauthorized commits and zero success events.

```text
Request A: resolve -> PDP Permit -> [barrier] -> DB guard
Request B:                         revoke role / change course
Expected:                                      Denied/Conflict
```

Avoid tests relying on `sleep(100)`, which are flaky under timing variance. Use deferred promises, fake clocks, transaction hooks, or explicit barriers for deterministic reproduction.

### SQL guards are only part of the solution

```sql
UPDATE courses
SET status = 'published',
    version = version + 1
WHERE id = :course_id
  AND tenant_id = :trusted_tenant_id
  AND status = 'approved'
  AND version = :expected_version;
```

This guard **does not verify current role/membership/assignment and approval**. Repositories/services need coordinated transactions or consistency mechanisms so stale Permits cannot be acted on. Tests must accurately exercise that real boundary.

## 18. Testing stale caches, role hierarchy, and policy rollouts

Permissions can change in several ways:

- Publisher loses role while their token still carries old claims.
- `course:publish` is removed from a senior/junior role.
- PDP cache still holds a prior `Permit` for action/resource/tenant.
- API instance A runs policy v12 while instance B still runs v11.
- Outage fallback to an older policy re-opens revoked permissions.
- New `course:delete_all` action is implicitly granted via `course:*` without review.

### Define revocation commitments upfront

Do not assume every system revokes instantaneously. Low-sensitivity permissions may tolerate short TTLs; administrative or bulk-export permissions may require real-time checks. **Tests must match the specified effective-time policy**, rather than treating every unexpired token as a universal bug.

Cache keys must incorporate subject, action, resource, tenant, role/permission revision, policy version, owner/status, and context conditions. Reusing a `Permit` for `course-42` to publish `course-99` is a binding failure.

### Regression testing hierarchy edits

Adding `course:export_students` to the `viewer` role can automatically grant it to editor/publisher/manager if senior roles inherit viewer. Before-and-after effective-permission tests catch unintended blast radius across the graph.

## 19. Verifying zero side effects via snapshots

A denied request can have many side effects. Check layer by layer:

| Group | What to inspect |
| --- | --- |
| Database | Records, versions, owner/status/role before vs. after |
| Outbox/events | New event count and business event types |
| Queue | Newly enqueued or executed jobs |
| Storage | New export files/signed URLs, file permissions |
| Email/webhooks | Sandbox test sinks/spies |
| Response | No unauthorized fields or objects |
| Authorization | PDP decision, action/resource/context binding |
| Audit | Deny/Unavailable/Conflict/Applied accurately distinguished |

Build a snapshot helper:

```ts
type Snapshot = {
  course: CourseView;
  member: { role: string; version: number };
  events: Array<{ type: string }>;
  jobs: Array<{ type: string }>;
};

async function snapshot(fx: TestFixture): Promise<Snapshot> {
  return {
    course: await fx.repo.course("course-42"),
    member: await fx.repo.member("member-42"),
    events: await fx.outbox.forResource("course-42"),
    jobs: await fx.jobs.forResource("course-42"),
  };
}

it("denied function leaves business state unchanged", async () => {
  const before = await snapshot(fx);

  await request(fx.app)
    .post("/api/courses/course-42/publish")
    .set("Authorization", "Bearer " + fx.tokens.viewerA);

  expect(await snapshot(fx)).toEqual(before);
});
```

This helper does not inspect email or files and does not prove whole-system immutability. Add relevant sinks in real tests. **Deny audits may legitimately be written**, so assert immutability on protected business effects rather than the entire system.

## 20. Integrating function bypass tests into CI

A project can achieve high code line coverage while still missing a PEP on a secondary route. **Code coverage is not authorization coverage.**

Pipeline checklist:

1. Action and entry-point catalog updated whenever features are added.
2. Every sensitive action has roles/policies and **positive/negative tests**.
3. Test at least one under-privileged principal, one out-of-scope object, and one foreign tenant.
4. Route aliases and API v1/v2 map to the same business action or are safely disabled.
5. REST/GraphQL/RPC/workers enforce identical function limits with zero unguarded side paths.
6. `Deny`, `NotApplicable`, `Indeterminate`, and timeouts produce zero side effects.
7. Admin actions test **target roles, self-escalation, SoD, and delegation ceilings**.
8. Policy/hierarchy/cache updates re-run effective-permission tests.
9. Sensitive-transaction actions test concurrency/TOCTOU.
10. Test reports break down results by **action × entry point**, not merely total PASS count.

A coverage report may be structured as:

```text
Action: course:publish
  REST v2:      positive PASS / negative PASS
  REST v1:      negative FAIL (legacy route skips check)
  GraphQL:     positive PASS / negative PASS
  Worker:      NOT COVERED
  Cross tenant: PASS
  PDP timeout:  PASS
```

This is a **formatting example**, not output from a real test run. Never record PASS/FAIL in a project report without running and observing the actual tests.

## 21. Analyzing a function bypass found during testing

Suppose staging tests observe:

```text
Actor:     tenant A editor, lacks course:publish
Entry:     PATCH /api/v1/courses/course-42
Payload:   {"status":"published"}
Expected:  Denied, course unchanged, no CoursePublished
Observed:  HTTP 200, course is published, CoursePublished emitted
```

### Technical diagnosis

1. API v2 enforced `course:publish`.
2. API v1 required only `course:update_content`.
3. Handler v1 allowed mass assignment on `status`.
4. Domain service did not verify publish permission before changing status.
5. Outbox published an event from the DB update, propagating the unauthorized effect to consumers.

### Fixing the right boundary

- Fix the **canonical action from the real operation**.
- Restrict content PATCH to content fields only.
- Enforce publish guards inside the domain service regardless of REST/GraphQL/worker caller.
- Preserve tenant, assignment, and state/approval at write time.
- Emit events only after valid transactions.
- Add regression tests across **every entry point** capable of triggering the function.

Hiding `status` on the frontend or patching only one guarded route is insufficient.

## 22. Evidence-based test reporting

A clear bug report includes:

| Field | Content |
| --- | --- |
| **Action** | Bypassed canonical function |
| **Entry point** | Route/method, GraphQL mutation, or worker |
| **Principal** | Role/tenant in test fixture; never real credentials |
| **Resource/context** | Owner, assignment, status, approval, version |
| **Expected** | Why policy should Deny |
| **Observed** | Response, DB diff, emitted events/jobs/files |
| **Impact** | Which permissions or data were affected, which tenant |
| **Reproduction** | Steps within an authorized test environment |
| **Probable root cause** | Missing PEP, wrong action, bypass route, weak guard |
| **Fix criteria** | Negative + positive regression tests must PASS |

Report only **actually observed** results. An HTTP 200 response with an error body does not prove the DB changed; conversely, a 403 does not prove zero side effects.

Severity ratings must consider function sensitivity, data sensitivity, required roles, tenant scope, repeatability, and remaining controls—not merely the response status code.

## 23. Practical exercise

A multi-tenant learning platform defines roles:

```text
viewer       -> course:read
editor       -> course:read, course:update_content
publisher    -> course:read, course:publish
analyst      -> report:preview
tenant_admin -> membership:invite, membership:assign_role (low roles only)
policy_admin -> policy:publish
```

Resources:

```text
Tenant A:
  course-42: approved, assigned to publisherA
  course-43: draft, assigned to publisherA
  member-42: viewer

Tenant B:
  course-99: approved
  member-99: viewer
```

The system has REST v1/v2, GraphQL, queue workers, and internal RPC.

Complete the following:

1. **Inventory:** create a table for `course:publish`, `report:export`, `membership:assign_role`, and `policy:publish`, listing all entry points.
2. **Matrix:** create at least 12 tests across subject, action, resource, tenant, context, and call path, including positive/negative cases.
3. **BFLA:** viewer/editor attempts publish via REST, GraphQL, and v1 status-change API.
4. **BOLA:** publisher A attempts to publish tenant B's course or unassigned course A.
5. **Escalation:** tenant admin A tries granting `tenant_admin`, `platform_admin`, or editing tenant B roles.
6. **Fail closed:** test `Deny`, `NotApplicable`, PDP timeout, and membership PIP error.
7. **Async:** direct worker job, revoked role, job retries, and file download.
8. **TOCTOU:** use a test barrier to alter role/approval before commit.
9. **Evidence:** compare before–after DB, outbox, jobs, files, and audit logs.
10. **Remediation:** pick one FAIL case, document root cause, patch PEP/service, and write a regression test.

### Self-check

A viewer calling `POST /api/v2/courses/42/publish` receives `403`, yet the same viewer calls `PATCH /api/v1/courses/42` with `{"status":"published"}` and the course is actually published. The team says: "v2 already has authorization, so it's not serious."

**Answer:** That conclusion is wrong. The publish function has a **v1 execution path bypassing `course:publish`**, alongside mass assignment. Every entry point to publish must be protected, fields restricted, and guards enforced at the domain service/transaction. Tests must confirm viewers cannot trigger publish updates or events via any supported path.

## Key takeaways

**Testing function bypass does not stop at calling one admin URL and seeing HTTP 403.** You must prove every path reaching **the same business function**—current/legacy REST, GraphQL, WebSocket, RPC, workers, batches, and ops tools—enforces **subject–action–resource–context** authorization, combining RBAC/ABAC with object, tenant, and field bounds.

A rigorous test suite covers **low-privilege principals, positive controls, action/entry-point inventories, PDP/PIP fault injection, role revocation, TOCTOU, and zero-side-effect assertions**. Only when callers lacking a valid `Permit` **cannot execute the function through any supported path** is there solid evidence that the function cannot be bypassed.

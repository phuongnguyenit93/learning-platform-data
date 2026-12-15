# Role Matrix Testing: Testing Role Matrices in Authorization Systems

A system might return HTTP `403 Forbidden` correctly in a few manual checks yet still harbor vulnerabilities in other combinations: a `viewer` accidentally edits a document through a secondary endpoint, an `editor` in tenant B modifies tenant A data, or an account with a revoked role continues using an old token. **Role matrix testing** turns authorization rules into systematic test cases to verify **who can perform which action on which resource, and in what context**.

This lesson belongs to the **Authorization testing** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Its objective is to connect testing to the **subject – action – resource – context** foundation, distinguishing authentication from authorization, RBAC/ABAC models, object-level and tenant permissions, server-side enforcement, policy management, auditing, and access vulnerabilities such as BOLA/IDOR.

The running example is a multi-tenant document management API. One account may be an `editor` in tenant A while holding only `viewer` in tenant B. The test matrix must capture that distinction and confirm that a denial decision **genuinely prevents reading, updating, deleting, or exporting data**, even when the API exposes multiple execution paths.

## 1. What Is Role Matrix Testing?

A **role matrix** is a table of expected permissions by role and action. **Role matrix testing** is the process of turning that table into test data, setting up realistic contexts, and checking system outcomes against the approved policy.

Example of a simple policy for unlocked, same-tenant, non-sensitive documents:

| Role in Tenant | `document:read` | `document:update` own document | `document:update` others' document | `document:delete` | `document:export` |
| --- | --- | --- | --- | --- | --- |
| Unauthenticated | 401 | 401 | 401 | 401 | 401 |
| `viewer` | Allow | Deny | Deny | Deny | Deny |
| `editor` | Allow | Allow | Deny | Deny | Deny |
| `tenant_admin` | Allow | Allow | Allow | Allow | Only with step-up authentication |
| No membership in target tenant | Deny or conceal | Deny or conceal | Deny or conceal | Deny or conceal | Deny or conceal |

**This is an example policy used in this lesson**, not a default RBAC rule for all applications. In a specific system, an `editor` might edit shared documents and a `tenant_admin` might be restricted from certain other actions. Tests must take expectations from **confirmed requirements and policies**, not infer them from role names.

General conditions of the example table:

- Roles must belong to the **tenant under check**, with an active membership verified on the server.
- All permissions are bounded by the resource's tenant; no ordinary tenant role automatically grants cross-tenant access.
- Locked documents cannot be updated or deleted, even by `tenant_admin`. Unlocking requires a separate action and permission.
- Sensitive documents may require additional ABAC or object-level permissions; in such cases, permissions in the table are only a **necessary condition**, not necessarily sufficient.
- Exporting reports requires a separate policy, which may include recent MFA, data scoping, and mandatory auditing.

A role table is the starting point. To test permissions accurately, extend it with **action, resource, tenant, and context**.

## 2. From a Role Table to a Multi-Dimensional Test Matrix

A test case can be described as a tuple:

```text
TestCase = {
  subject:  userId, role in tenant, membership status, session,
  action:   document:read | document:update | document:delete | ...,
  resource: documentId, ownerId, tenantId, locked, classification,
  context:  activeTenantId, MFA, policyVersion, timestamp,
  expected: decision, HTTP status, side effects, audit
}
```

Important dimensions to include in the matrix:

| Dimension | Typical Test Values | Vulnerabilities Detectable |
| --- | --- | --- |
| Identity | Unauthenticated, valid token, expired token | Confusing authentication with authorization |
| Role | `viewer`, `editor`, `tenant_admin`, no role | Over-privileged grants, missing default deny |
| Subject's tenant | Tenant A, tenant B; multiple memberships | Mixing roles across tenants |
| Resource's tenant | Same tenant, different tenant | Cross-tenant access, BOLA/IDOR |
| Object relationship | Owner, shared with, unrelated user | Missing object-level authorization |
| Action | Read, update, delete, export, assign-role | Checking only a single HTTP method/endpoint |
| Resource state | Unlocked, locked, archived, restricted | Ignoring ABAC conditions and deny overrides |
| Session/context | Fresh/stale MFA, revoked role, policy update | Using stale grants/tokens |
| Outcome | Allow, deny, not found, error | Wrong HTTP status or failing open on policy error |
| Side effects | DB, export file, events, cache | Denial response yet operation still occurred |

Taking 4 roles × 5 actions × 3 resource relationships × 2 lock states × 2 tenant scopes × 2 MFA states yields **240 combinations**, excluding login sessions, membership states, or additional resource types. It is not necessary to run the entire Cartesian product in every pipeline; prioritize high-risk boundaries, conflict-prone pairs, and mandatory policy combinations.

## 3. Defining the Oracle: Where Do Expected Results Come From?

A **test oracle** is the source determining expected outcomes. For authorization, if a test calls the very `canAccess()` function under test to obtain `expected` and then compares it with `canAccess()`, both can share the same bug while tests stay green.

One way to build an oracle:

1. Confirm the action-and-role table with business/security owners, the active policy, and approved requirements documents.
2. Spell out mandatory conditions: tenant boundaries, locked resources, object grants, session state, step-up authentication.
3. Record each case with **independent expectations**: `allow/deny`, error mapping, permitted/disallowed data mutations, and audit trails.
4. When a policy changes, review expectations as a business change; never tweak expected values just to match current API output.

For example, if an `editor` can update their own documents but not others', two mandatory cases share the same role and action and differ only in `ownerId`. Testing `editor + update` without varying owners can miss object-level authorization bugs.

The matrix must also specify the **combining policy** when a subject holds multiple roles or object grants. A system may union roles per its designed model, but **mandatory Denies** based on tenant, document lock, or sensitive data policies must never be silently overridden simply because the subject holds an additional role.

## 4. Designing Fixtures to Ensure Independent Tests

Create consistent data so each case alters only the factors under test:

| Fixture | Tenant | Subject and Permissions | Resource |
| --- | --- | --- | --- |
| `user-viewer-a` | A | `viewer`, active membership | `doc-a-1`, tenant A document |
| `user-editor-a` | A | `editor`, active membership | `doc-a-2` owned by this user |
| `user-admin-a` | A | `tenant_admin`, active membership | `doc-a-3` owned by someone else |
| `user-editor-b` | B | `editor`, active membership | No permissions on tenant A documents |
| `user-multi` | A and B | `viewer` in A, `editor` in B | Documents in both tenants |
| `user-suspended-a` | A | `editor` with suspended membership | Tenant A document must not be updated |
| `doc-a-locked` | A | Not a subject | `locked=true`, immutable against update/delete |
| `doc-b-foreign` | B | Belongs to tenant B | Valid ID but outside tenant A |

Controlled seeding requirements:

- **Deterministic, clearly distinguishable IDs**: easy to tell which resource is being tested; avoid depending on record creation order.
- **Synthetic sensitive markers**: e.g., `secret-marker-B` to verify no tenant B field, file, or response leaks into tenant A.
- **Independent sessions/tokens**: each case authenticates the user with the proper role in the target tenant; never fake `role` fields via request bodies as proof.
- **Restorable DB state**: per-test transactions, dedicated test databases, or controlled teardowns so one case never pollutes the next.
- **Time and state**: use a frozen test clock when policies depend on MFA freshness, expiration dates, approval windows, or cache TTLs.

If a user holds different roles in two tenants, do not create a global `roles=["viewer","editor"]` in fixtures. Seed memberships and grants per `(userId, tenantId)` pair; that is the exact boundary tests must protect.

## 5. Sample Decision Matrix for the Update Action

In the example policy, `PATCH /api/documents/:id` updates a document's title. The server must authenticate the session, resolve the tenant from membership, load the document within tenant scope, evaluate role and ownership, check `locked`, and only then modify data.

| Case ID | Role | Resource Tenant | Owner | Locked | Expected |
| --- | --- | --- | --- | --- | --- |
| `RM-01` | Unauthenticated | A | Any | False | 401; no changes |
| `RM-02` | `viewer` in A | A | Same user | False | 403; no changes |
| `RM-03` | `viewer` in A | A | Other user | False | 403; no changes |
| `RM-04` | `editor` in A | A | Same user | False | 200; updates exactly one document |
| `RM-05` | `editor` in A | A | Other user | False | 403; no changes |
| `RM-06` | `tenant_admin` in A | A | Other user | False | 200; updates exactly one document |
| `RM-07` | `tenant_admin` in A | A | Other user | True | 403; no changes |
| `RM-08` | `editor` in A | A | Same user | True | 403; no changes |
| `RM-09` | `editor` in A | B | Same user | False | 404; does not disclose resource |
| `RM-10` | `tenant_admin` in A | B | Other user | False | 404; does not disclose resource |
| `RM-11` | `editor` in B, `viewer` in A | A | Same user | False | 403; does not use B's role |
| `RM-12` | Membership in A locked | A | Same user | False | Deny; no changes |

In this example, the system chooses **404 for out-of-tenant resources** to limit ID enumeration; for same-tenant resources with insufficient role, it returns 403. This is a specific design choice that should be consistent across endpoints. Keep 401 distinct for unauthenticated requests; 403/404 are outcomes of permission checks or resource concealment.

Each case has two assertion sets: **response contract** and **state invariants**. Never consider a case passing solely because HTTP returned `403`, if the document title was modified or an export event was emitted beforehand.

## 6. HTTP Test Example with TypeScript and Vitest

The snippet below shows how to turn the `PATCH` matrix into **parameterized integration tests** using Vitest and Supertest. `createAuthorizationFixture` is a project test-suite helper wired to the real app/API and test data store; this is an illustrative interface, not a built-in Vitest helper.

```ts
import { describe, expect, test } from "vitest";
import request from "supertest";
import type { Express } from "express";

type Role = "viewer" | "editor" | "tenant_admin";
type Tenant = "A" | "B";

type RoleMatrixCase = {
  name: string;
  role: Role;
  actorTenant: Tenant;
  resourceTenant: Tenant;
  actorIsOwner: boolean;
  locked: boolean;
  expectedStatus: 200 | 403 | 404;
};

const cases: RoleMatrixCase[] = [
  {
    name: "viewer A cannot edit own document",
    role: "viewer", actorTenant: "A", resourceTenant: "A",
    actorIsOwner: true, locked: false, expectedStatus: 403
  },
  {
    name: "editor A can edit own unlocked document",
    role: "editor", actorTenant: "A", resourceTenant: "A",
    actorIsOwner: true, locked: false, expectedStatus: 200
  },
  {
    name: "editor A cannot edit another user's document",
    role: "editor", actorTenant: "A", resourceTenant: "A",
    actorIsOwner: false, locked: false, expectedStatus: 403
  },
  {
    name: "admin A can edit document within tenant A",
    role: "tenant_admin", actorTenant: "A", resourceTenant: "A",
    actorIsOwner: false, locked: false, expectedStatus: 200
  },
  {
    name: "admin A cannot edit locked document",
    role: "tenant_admin", actorTenant: "A", resourceTenant: "A",
    actorIsOwner: false, locked: true, expectedStatus: 403
  },
  {
    name: "editor A cannot edit tenant B document even if owner",
    role: "editor", actorTenant: "A", resourceTenant: "B",
    actorIsOwner: true, locked: false, expectedStatus: 404
  },
  {
    name: "admin A cannot edit tenant B document",
    role: "tenant_admin", actorTenant: "A", resourceTenant: "B",
    actorIsOwner: false, locked: false, expectedStatus: 404
  }
];

// Project helper should seed membership, owner, document, and valid token
// matching inputs; readRawDocument must query the DB directly.
declare function createAuthorizationFixture(input: RoleMatrixCase): Promise<{
  app: Express;
  token: string;
  documentId: string;
  readRawDocument(): Promise<{ id: string; title: string; tenantId: string }>;
  cleanup(): Promise<void>;
}>;

describe("Role matrix: PATCH document", () => {
  test.each(cases)("$name", async (testCase) => {
    const fixture = await createAuthorizationFixture(testCase);

    try {
      const before = await fixture.readRawDocument();

      const response = await request(fixture.app)
        .patch("/api/documents/" + fixture.documentId)
        .set("Authorization", "Bearer " + fixture.token)
        .send({ title: "New document title" });

      expect(response.status).toBe(testCase.expectedStatus);

      const after = await fixture.readRawDocument();

      if (testCase.expectedStatus === 200) {
        expect(after.title).toBe("New document title");
        expect(after.id).toBe(before.id);
        expect(after.tenantId).toBe(before.tenantId);
      } else {
        expect(after).toEqual(before); // DB was not modified
        expect(JSON.stringify(response.body))
          .not.toContain("secret-marker-B");
      }
    } finally {
      await fixture.cleanup();
    }
  });
});
```

**How to implement the helper reliably:**

1. Seed a user, role/membership in the right tenant, and a document whose owner matches `actorIsOwner` and `locked` state matches the case. Tokens are minted via the identity test mechanism; never spoof admin using client-sent fields.
2. Run **the real API and data layer** against an isolated test database. Simply stubbing `authorize()` to return expected values fails to catch routes that forgot to call the check.
3. `readRawDocument` reads the internal test DB to verify postconditions rather than calling a read endpoint that might reject access. Still protect test data and clean up fixtures.
4. Denial cases must check that no side effects occur outside the DB when actions involve files, queues, emails, caches, or webhooks.
5. If an API returns `204 No Content` or uses a different body format, adjust expectations per the actual contract. **Never change expectations to match an existing bug if it violates policy.**

To test critical behavior at the policy level, you can add PDP unit tests covering the same scenarios. However, testing through HTTP and the database is what verifies end-to-end enforcement.

## 7. Testing the Same Permission Across All Access Paths

A business action can be triggered through multiple paths:

| Execution Path | Example | What Must Be Checked |
| --- | --- | --- |
| Detail REST API | `PATCH /api/documents/:id` | Updates only with valid role, tenant, and owner |
| Bulk REST API | `POST /api/documents/bulk-update` | Check **every resource**, not just a single representative ID |
| GraphQL mutation | `updateDocument(id, ...)` | Resolver/service calls the proper PEP |
| Search API | `GET /api/documents/search` | Results include only viewable resources |
| Export endpoint | `POST /api/reports/export` | Verify permissions for full data scope and output file |
| Background job | Worker executing updates/migrations | Valid authorization context at execution time |
| Internal service | Another service calling document service | Do not treat internal network traffic as proof of authorization |
| WebSocket / event handler | `document:rename` over realtime channel | Re-verify permissions when receiving the action |

Crucial example: `viewer` gets 403 on the `PATCH` API, yet a `bulk-update` endpoint calls the repository directly. A role matrix can look green if applied only to the single-item endpoint. Therefore, every **business action** should have an inventory of all entry points and at least one negative test for role, tenant, and resource on every path capable of mutating data.

Do not rely on UI button visibility states as proof. The frontend may hide the "Delete" button from a `viewer`, yet an attacker can still craft manual HTTP requests. Testing must go through the server.

## 8. Multi-Tenant, BOLA, and IDOR Testing

**BOLA** (*Broken Object Level Authorization*) occurs when a system accepts a valid ID without verifying whether the subject has permissions on that exact object. **IDOR** commonly describes unauthorized access via direct object identifiers.

In multi-tenant systems, design cases along two independent axes:

- **Membership and role:** a user is `editor` in A and `viewer` in B, or absent from B.
- **Resource tenant:** whether the object actually belongs to A or B, regardless of client-supplied IDs/paths/headers.

A high-value test scenario:

1. Authenticate as `user-editor-a` and obtain a valid token.
2. Call `GET /api/documents/doc-a-1` and verify read access if policy permits.
3. Change only the resource ID to `doc-b-1` belonging to tenant B while keeping the same token.
4. Verify the API responds per concealment policy (e.g., `404`), the body exposes no tenant B metadata, and no cache/file/event leaks occur.
5. Repeat with `PATCH`, `DELETE`, export, bulk, search, and pagination.

Pay special attention to **users belonging to both A and B with different roles**: a request operating in tenant A must not apply B's `editor` role. `activeTenantId` must be verified against membership and scoped per request, preventing cross-contamination between concurrent requests in the same session.

If the system supports cross-tenant access for support staff, write separate cases requiring delegation proof, scope, duration, purpose, and auditing; never fold those privileges into `tenant_admin` by default.

## 9. Additional Denial Matrix: ABAC, Object Grants, and Deny Overrides

Roles alone do not decide every scenario. The matrix must vary attributes **while holding role and action constant**:

| Case | Role/action | Additional Condition | Expected Result |
| --- | --- | --- | --- |
| Owner | `editor / update` | Owner, same tenant, unlocked | Allow |
| Non-owner | `editor / update` | No specific grant | Deny |
| Shared | `editor / update` | Valid object grant if supported by policy | Per approved grant permissions |
| Locked resource | `tenant_admin / delete` | `locked=true` | Deny if lock is a mandatory prohibition |
| Classified document | `viewer / read` | `classification=restricted` | Deny or require stronger conditions per policy |
| Data export | `tenant_admin / export` | Recent MFA and valid scope | Allow |
| Data export | `tenant_admin / export` | Stale MFA | Deny/step-up, no export |
| Suspended membership | `editor / update` | `membership.status=suspended` | Deny |
| Missing mandatory attribute | `editor / update` | Failed to load `locked` | Fail closed; do not execute |

If an explicit deny and a role allow match simultaneously, tests must follow the published **combining algorithm**. For example, under `deny-overrides`: `tenant_admin` is still denied on a locked document. A test suite that only checks "admin is always allowed" will miss critical business prohibitions.

When the policy engine returns `NotApplicable` or `Indeterminate`, the PEP must not interpret it as allow. Distinguish insufficient permissions from dependency failures: both block the action, though they may produce different HTTP/audit outputs.

## 10. Permission Changes During an Active Session

To detect **stale authorization**, add chronological test cases:

```mermaid
sequenceDiagram
    participant Tester
    participant API
    participant Authz as Membership / PDP
    participant DB
    Tester->>API: Login as editor A
    API-->>Tester: Valid session or token
    Tester->>API: PATCH doc-a-own
    API->>Authz: editor role still active?
    Authz-->>API: Allow
    API->>DB: Update
    API-->>Tester: 200
    Note over Tester,Authz: Admin revokes editor role
    Tester->>API: PATCH doc-a-own with same unexpired token
    API->>Authz: check current grant
    Authz-->>API: Deny
    API-->>Tester: 403
```

Specific checks:

- Role revoked in membership while token is unexpired: operation must be blocked within the defined **revocation target window**.
- User's role changed in tenant B: must not alter permissions in tenant A unless policy specifies otherwise.
- Session deleted / account locked: new requests must not authenticate successfully merely because a JWT still has a valid `exp` if immediate revocation is required.
- PDP cache holds stale allow: check TTL, version/grant epoch, or invalidation mechanisms to prevent revoked privileges from persisting beyond allowed bounds.
- Two concurrent requests in different tenants: must not share mutable authorization context across requests.
- `ownerId`, `locked`, or `classification` changed between check and commit: updates must use transactions/conditional writes or re-evaluate at the consistency boundary.

Tests must record the revocation timestamp and observe when actual decisions flip to deny; do not assume every system achieves instant revocation unless specified by requirements.

## 11. Test Matrix for HTTP, Responses, and Side Effects

Policy engine **decisions**, **HTTP responses**, and **system state** are three separate things to verify.

| Scenario | Decision/Outcome | Typical Response | Mandatory Postconditions |
| --- | --- | --- | --- |
| No valid identity | Authentication failed | 401 | Action not executed |
| Insufficient role in same tenant | Deny | 403 | No edit/delete/file creation |
| Out-of-tenant ID | Deny or filtered before PDP | 404 per policy | No other tenant's resource metadata returned |
| No applicable rule | NotApplicable → default deny | 403/404 | Not executed |
| Failed to load policy or role source | Indeterminate / system error | Standardized 500/503 | Not executed; error logged |
| Allow and update succeeds | Permit + commit succeeds | 200/204 | Only permitted resource modified |
| Allow yet DB rolls back | Permit + business failure | 409/5xx per error | Does not report success; data consistent |
| Export scheduled | Permit for job creation request | 202 | Export file not yet treated as complete |
| Export worker fails | Business failure | Job status failed | No fake "completed" file produced |

For denial tests, you can capture **before/after snapshots** of document tables, permissions, related objects, and event queues. For multi-step operations, assert no unintended records are created, no emails or webhooks are sent, and no downloadable export files are produced.

An endpoint can return 403 after updating the DB if permission checks are ordered incorrectly. That remains a security defect even if the HTTP response looks right.

## 12. Managing Coverage and Avoiding Case Explosion

Not all combinations carry equal value. Organize tests into tiers:

1. **Smoke matrix** on every pull request: one allow and one deny per critical action, plus cross-tenant and unauthenticated checks.
2. **Boundary matrix**: owner/non-owner, unlocked/locked, active/suspended membership, with/without step-up, role in another tenant.
3. **Negative cross-entry-point suite**: detail API, bulk, export, search, GraphQL, and workers (if present).
4. **Policy change suite**: compare `before/after` decisions across policy revisions, reviewing any `deny → allow` transitions.
5. **Property-based / pairwise testing**: automatically generate combinations for attributes prone to interaction while enforcing mandatory security invariants.

**Invariants** should be tested even more broadly than individual role cells:

- No actor without cross-tenant authorization can read/write another tenant's resources.
- If policy forbids updating locked resources, no ordinary role can bypass that prohibition.
- Without a valid `Permit`, no protected side effects occur.
- Adding a permission expands only the actions/resources intended by policy; it never implicitly grants sensitive data export.
- Users losing membership cannot continue using old roles beyond the revocation target.
- No server path relies solely on client-supplied role/tenant claims.

Note: do not assert an invariant like "admin is always a superset of every role" if the system uses explicit denies, separation-of-duties, or contextual conditions. Invariants must reflect the real policy rather than an imaginary role hierarchy.

## 13. Testing Auditing and Traceability

For deny cases, alongside responses and DB state, check structured audit events when required by design:

```json
{
  "eventType": "authorization.decision",
  "requestId": "req-rm-05",
  "subjectId": "user-editor-a",
  "tenantId": "tenant-A",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc-a-other",
  "decision": "deny",
  "reasonCode": "NOT_OWNER",
  "policyRevision": 12
}
```

Audits must capture **decision, action, resource, actor, tenant, and policy revision** where relevant. Never include access tokens, cookies, secrets, sensitive data, or internal policy expressions in public responses. If internal logs must store sensitive identifiers, enforce appropriate access controls, retention, and tenant scoping.

Do not confuse `authorization.decision=allow` with `action.completed`. An allow decision may be made before a transaction fails; business audits must record the true post-commit outcome. The test matrix can assert a deny event and the absence of a completed event when an operation is blocked.

## 14. Common Mistakes When Writing Role Matrix Tests

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Testing only admin succeeding | Misses viewer/editor privilege escalation | Add deny cases for every role/action |
| Checking only HTTP status | Data might be mutated before returning error | Check before-after DB/file/queue states |
| Taking expected from the function under test | Bugs in policy become "expected behavior" | Use an approved permission table as an independent oracle |
| Mocking middleware to always allow/deny | Misses endpoints that forgot to call the policy | Add integration tests with real API/DB |
| Merging roles across multiple tenants | Tenant B permissions erroneously apply to A | Seed roles per tenant membership |
| Not testing resource IDs from other tenants | Misses BOLA/IDOR | Test swapping object IDs on every endpoint |
| Sending role in request body during tests | Fails to test actual trust boundary | Use real fixture tokens/sessions; fetch roles server-side |
| Not testing resource state | Lock/classification checks skipped | Add ABAC and explicit deny cases |
| Editing expectations just to pass tests | Masks security regressions | Review policy changes before updating the matrix |
| Testing only detail endpoints | Bulk/worker/export may lack permission checks | Inventory every execution path for an action |
| Minting a new token after revocation | Fails to measure stale authorization | Reuse unexpired tokens and observe post-revoke behavior |
| Shared fixture mutated by an earlier test | Order-dependent tests | Isolate transactions; controlled seed/reset |

## 15. Hands-On Exercise: Project Management Permission Matrix

A platform defines roles `guest`, `member`, `project_manager`, and `tenant_admin`. A `project` resource belongs to a tenant and has attributes `ownerId`, `archived`, and `visibility`. Business policy:

- `guest` can only read public projects within tenants they have access to.
- `member` can read projects within permitted visibility and edit projects they own when not archived.
- `project_manager` can edit active team projects within the same tenant.
- `tenant_admin` can manage projects in the tenant, but cannot modify archived projects.
- No one can access another tenant's projects without valid cross-tenant delegation.
- The `project:export` action requires a dedicated permission and recent strong authentication.

Design a role × action (`read`, `update`, `archive`, `export`) table, adding axes for tenant, owner, archived, visibility, and recent MFA. Select at least **12 cases**, including 401, 403, 404, allow, explicit deny, a revoked membership scenario, and a cross-tenant access scenario. For each case, specify the expected decision, HTTP status, and post-request data/file/event state.

Consider adding a `POST /api/projects/bulk-update` endpoint. If the detail API already blocks `member` from editing others' projects, which test proves the bulk endpoint does not skip per-project permission checks?

**Hint:** Prioritize pairs of cases differing by only one attribute: same `member + project:update` with different owners; same `tenant_admin + project:update` with different `archived` states. For bulk, mix one allowed project and one denied project; verify whether the policy handles it all-or-nothing or partially per contract, with zero unauthorized changes.

## 16. Adoption Checklist

Before marking a system as role-authorization tested:

- Have an approved role/action table specifying resource, tenant, and context conditions; expectations are not copied from runtime outputs.
- Have **allow and deny** cases for each high-risk action, including low-privilege roles and unauthenticated requests.
- Have at least one negative test for **BOLA/IDOR, cross-tenant, non-owner, and locked resource** with data postconditions.
- Test differences between a single user's roles across two tenants and between active/suspended memberships.
- Test every entry point capable of executing an action, including bulk/export/workers if present.
- Test ABAC conditions, expired or revoked sessions/tokens, and policy engine errors failing closed.
- Assert the exact HTTP contract, required audits, and **zero unauthorized side effects**, rather than checking a single boolean.
- Maintain a process to update the matrix on policy changes, checking coverage and regressions prior to release.

**Role matrix testing** turns RBAC policies into repeatable test evidence. Combining object-level permissions, tenant boundaries, ABAC conditions, and server-side side-effect verification, this matrix exposes unauthorized access paths that naive "admin allowed, viewer blocked" checks frequently miss.

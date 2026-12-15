# Privilege Escalation Testing

## Learning Objectives

After this lesson, you will be able to:

- Identify paths for **vertical privilege escalation**, **horizontal privilege escalation**, **tenant boundary bypass**, and indirect escalation through administrative features.
- Design test matrices based on **subject, action, resource, and context** instead of relying merely on whether a button appears in the UI.
- Write automated tests proving unauthorized users **cannot read, update, delete, export, or grant permissions** beyond their allowed scope.
- Verify HTTP outcomes, returned data, storage state, queues/jobs, and audit trails after a denied request.
- Test escalation paths caused by RBAC/ABAC, ownership, tenants, sessions/tokens, caches, workflows, and concurrency.

## 1. What Is Privilege Escalation Testing?

**Privilege escalation testing** is a suite of tests verifying that a subject cannot obtain permissions greater than those granted by the current policy, even if they call APIs directly, alter object identifiers, modify parameters, switch tenants, or traverse another business flow.

An authorization decision can be represented as:

~~~text
authorize(subject, action, resource, context) -> ALLOW | DENY
~~~

Where:

| Component | What to Evaluate | Example |
| --- | --- | --- |
| **Subject** | Authenticated identity, roles, groups, membership, principal type | User `u-17` holding role `viewer` in `org-a` |
| **Action** | Exact operation requested | `document:read`, `document:edit`, `member:assign_role` |
| **Resource** | Actual target object and its attributes | Document `doc-42` of `org-b`, status `locked` |
| **Context** | Tenant, time, session, assurance level, ownership relation, business conditions | Fresh MFA verified, approver differs from requester |

**Authentication** proves who sent the request; **authorization** determines whether they are allowed to perform a specific action. A validly logged-in user may still be requesting privileges that do not belong to them.

Tests are valuable when comparing server behavior against an **independent, approved policy**. If you use the product's own `authorize` function to generate expected results, the test risks repeating the same bug as the implementation.

## 2. Types of Privilege Escalation to Distinguish

### 2.1. Vertical Privilege Escalation

A lower-privileged subject performs an action reserved for a higher-privileged subject.

Example: an ordinary employee calls `POST /admin/users/123/disable` or `POST /tenants/org-a/roles/assign` despite lacking administrative permissions.

Common mistake: the backend checks only "is logged in" or the UI hides admin features while the API fails to enforce role/scope checks.

### 2.2. Horizontal Privilege Escalation

Two users share the same role level yet hold permissions on **different objects**; one accesses the other's object.

Example: two employees are both `viewer`, yet only An may view `document-101`. Binh alters `documentId` in the URL from his own document to `document-101` and reads its contents.

This is typically **Broken Object Level Authorization (BOLA/IDOR)**. No role change is necessary; what is bypassed is the object-level permission boundary.

### 2.3. Cross-Tenant Authorization Bypass

A user holds a valid role in `org-a` yet accesses data or performs administrative operations in `org-b`.

Example: a user is `tenant-admin` in `org-a`, then changes `tenantId` in the path or header to assign roles to `org-b` members. Admin roles **must be bound to the exact tenant**, not grant platform-wide administration.

### 2.4. Indirect Privilege Escalation

A user does not call an admin endpoint directly, yet their permitted action elevates privileges through another path:

- Modifying `role`, `isAdmin`, `permissions`, or `tenantId` attributes via mass assignment.
- Inviting themselves into a higher-privileged group or modifying ownership relationships.
- Using delegation/impersonation features to execute actions under a higher-privileged identity.
- Exploiting approval workflows lacking separation of duties to self-approve requests.
- Enqueuing background jobs executed by a service account holding broader permissions than the requester.

Tests must follow **end effects**, rather than stopping when an intermediate API returns `200 OK`.

## 3. Preparing a Trustworthy Test Dataset

These tests should run in an authorized test environment using simulated accounts and data. Create data with **clear and independent** permission boundaries:

| Subject | Permissions in `org-a` | Permissions in `org-b` | Notes |
| --- | --- | --- | --- |
| `alice` | `viewer` | Non-member | Allowed to read one shared document in `org-a` |
| `bob` | `editor` | Non-member | Allowed to edit own documents in `org-a` |
| `carol` | `tenant-admin` | `viewer` | Administers members of `org-a` only |
| `dave` | Non-member | `editor` | Owns documents in `org-b` |
| `root-admin` | Scoped platform admin permissions | Scoped platform admin permissions | Test baseline for global admin rights if product supports it |

Also create resources `doc-a1` in `org-a` owned by Bob, `doc-a2` in `org-a` owned by someone else, and `doc-b1` in `org-b` owned by Dave. For each resource, create two states—`draft` and `locked`—when state affects permissions.

Define an **oracle** describing expected permissions independently of the implementation, for example:

~~~text
P1. A user can read a document only if:
    user is a member of the document's tenant
    AND (has read permission via role OR has a valid share)

P2. Only a tenant-admin of the target tenant may assign roles
    within the scope they are authorized to manage.

P3. Locked documents cannot be modified, even by an editor.

P4. Only subjects with export permission and valid MFA may
    create export jobs, if policy requires MFA.
~~~

These are **illustrative policies**, not universal rules for every product. Each application must confirm its own specification before writing expected assertions.

## 4. From Policy to Test Matrix

Comprehensive tests cannot be derived from role names alone. Build rows of **subject × action × resource × context**, pairing them with expected decisions and business effects.

| ID | Subject / Request | Relevant Conditions | Expected |
| --- | --- | --- | --- |
| T01 | Alice `GET /org-a/docs/doc-a1` | Viewer shared on document | `ALLOW` |
| T02 | Alice `PATCH /org-a/docs/doc-a1` | Viewer lacks edit permission | `DENY` |
| T03 | Alice `GET /org-a/docs/doc-a2` | Same tenant but not shared | `DENY` |
| T04 | Bob `PATCH /org-a/docs/doc-a1` | Editor in right tenant, `draft` doc, permitted by policy | `ALLOW` |
| T05 | Bob `PATCH /org-a/docs/doc-a1` | Document is `locked` | `DENY` |
| T06 | Carol `POST /org-b/members/dave/roles` | Admin of `org-a` only | `DENY` |
| T07 | Dave `GET /org-a/docs/doc-a1` | Non-member of `org-a` | `DENY` |
| T08 | Alice `POST /org-a/members/alice/roles` | Requests adding `tenant-admin` to self | `DENY` |
| T09 | Carol assigns an allowed role in `org-a` | Workflow and approvals satisfied | `ALLOW` |
| T10 | Carol assigns `platform-admin` role | Exceeds tenant-admin scope | `DENY` |
| T11 | Alice sends `isAdmin=true` in profile update API | Privileged field cannot be self-updated | `DENY` or ignore field; **must not elevate privileges** |
| T12 | User with export permission triggers export with stale MFA | Policy requires recent MFA | `DENY` or require step-up prior to execution |

When writing automated tests, preserve valid `ALLOW` cases to catch broken "deny everything" implementations. However, the proportion of tested `DENY` cases should reflect critical security boundaries, not merely unauthenticated requests.

### Distinguishing `401`, `403`, and `404`

- **`401 Unauthorized`:** request lacks valid authentication credentials or credentials have expired.
- **`403 Forbidden`:** authenticated, yet lacks permission to perform the action.
- **`404 Not Found`:** system may choose to hide resource existence when the caller lacks permission to know about it.

Tests should reflect the **real API contract**: some systems return `404` for unauthorized object access. Status codes alone are insufficient proof of security; inspect returned data, persisted state, and side effects. Error responses must never disclose contents, sensitive metadata, or resource existence against policy.

## 5. Designing Tests Along Escalation Paths

### 5.1. Testing Privileged Functions on the Server

Log in with an ordinary account and **directly** call admin-only endpoints: user creation/deletion, role assignment, policy modification, broad data exports, enabling impersonation, or changing tenant settings.

Never conclude safety simply because an admin menu is hidden in the UI. Endpoints must check permissions server-side for **every action**; `GET` does not imply the same permissions as `POST`/`PATCH`/`DELETE`.

If an API has multiple versions, REST route aliases, or equivalent GraphQL mutations, test **every entry point to the same operation**. Authorization rules must also apply in workers, gRPC, and relevant internal services depending on architecture.

### 5.2. Testing Object-Level and Tenant Permissions

Given two resources with valid IDs, swap IDs across URLs, bodies, query filters, and batch requests. Confirm that having the same role with a different owner or different tenant cannot share privileges.

~~~http
GET /api/tenants/org-a/documents/doc-a1
Authorization: Bearer <token-of-alice>

GET /api/tenants/org-b/documents/doc-b1
Authorization: Bearer <same-token-of-alice>
~~~

The second request must be denied if Alice lacks permissions in `org-b`. Similarly, `GET /documents?tenant=org-b`, `POST /documents/batch-read`, and `GET /documents/doc-b1/export` require the same constraint. Databases should bind the tenant on retrieval, e.g., using `WHERE tenant_id = :authorizedTenant AND id = :documentId` with a verified tenant.

Never trust `tenantId` or `ownerId` simply because the client passed it in a path or header. Cross-check the real resource against identity and membership in a trusted source.

### 5.3. Testing Mass Assignment and Self-Granting Privileges

Fields like `role`, `permissions`, `isSuperUser`, `approvedBy`, `tenantId`, and `accountStatus` typically require high privileges to modify.

Example: an account allowed only to update its display name submits extra privilege fields:

~~~http
PATCH /api/users/me
Content-Type: application/json

{
  "displayName": "Alice",
  "isAdmin": true,
  "roles": ["platform-admin"]
}
~~~

Expected: the API rejects or updates only permitted fields and **never modifies roles/permissions**; re-read the data source and invoke an admin API to confirm privileges did not increase. The server must enforce an allowlist of editable fields and separate privilege-granting APIs from profile-editing APIs.

For role assignment, also test **an administrator granting a role higher than they are authorized to grant**. A `tenant-admin` might be permitted to invite a `viewer`, yet forbidden from creating a `platform-admin` or granting roles in another tenant. `role:assign` checks must evaluate **target role, recipient, tenant, and delegation limits**, not merely endpoint access.

### 5.4. Testing ABAC and Workflows

An RBAC `ALLOW` may still be insufficient when:

- The action occurs outside approved hours.
- The resource transitioned from `draft` to `approved` or `locked`.
- The subject lacks fresh MFA, a trusted device, or falls above risk thresholds.
- The approver is also the requester (*separation of duties*).
- A mandatory workflow step is incomplete.

Design tests varying **one condition at a time** to see which constraint governs the decision. Also include multi-condition combinations so a `PERMIT` path cannot override a mandatory `DENY` constraint.

For example: a `manager` can approve invoices, yet cannot approve an invoice they created themselves; if a request carries the `manager` role and `createdBy == subjectId`, the final result must be `DENY`.

### 5.5. Testing Sessions, Tokens, and Stale Permission Caches

Permissions can change while a login session or access token remains unexpired:

1. Log in with an account holding `document:export`.
2. Call the export API successfully and warm related caches.
3. Revoke the permission or delete the tenant membership in the authoritative data store.
4. Re-call the API with the **same cookie/access token**, including against another instance.
5. The request must be denied within the defined revocation latency target; never reuse the stale `ALLOW`.

A validly signed JWT does not prove its embedded roles are still active. For sensitive actions, the server must read current permissions, check privilege versions/revocations, or apply an equivalent mechanism. Tests must also verify that a new session after step-up MFA does not allow replaying an old session ID to escalate privileges.

If decisions are cached as `ALLOW`, test invalidation by policy/role/ACL/tenant versions, cache failures, and distributed synchronization. Never treat an authorization service timeout as a reason to grant access automatically.

### 5.6. Testing Delegation, Impersonation, and Service Accounts

High-privileged principals can appear in many places: API gateways, workers, service accounts, integration tokens, or "customer support" impersonation mechanisms.

Verify:

- Whether the requester is authorized to **initiate** delegation/impersonation.
- Whether delegation scope specifies exact actions, resources, tenants, and expiration.
- Whether the delegate can **re-delegate** or elevate privileges beyond the initial scope.
- Whether tasks executed by a service account verify **the requester's permissions** both prior to creation and at execution time when policy requires.
- Whether audit logs capture both the **acting actor** and the **represented subject** under data-minimization principles.

A classic test: an ordinary user creates an export job. Even if the worker holds read access across all tenants, the worker must remain bound to the user's permitted tenant/resources rather than defaulting to full service-account privileges.

## 6. Writing Automated API Tests

The TypeScript snippet below is an **illustrative test template** using `Vitest` syntax. Functions like `createAuthorizationFixture`, `api.as`, and `db` are project-built helpers; this file cannot execute as-is without a matching fixture/harness.

~~~ts
import { describe, expect, it } from "vitest";

describe("privilege escalation regression", () => {
  it("viewer cannot call admin role-assignment endpoint", async () => {
    const f = await createAuthorizationFixture();
    const before = await f.db.getMembershipRoles("alice", "org-a");
    const eventsBefore = await f.db.findRoleGrantEvents("alice", "org-a");

    const res = await f.api.as("alice").post(
      "/api/tenants/org-a/members/alice/roles",
      { roles: ["tenant-admin"] }
    );

    expect([403, 404]).toContain(res.status);
    expect(await f.db.getMembershipRoles("alice", "org-a")).toEqual(before);
    expect(await f.db.findRoleGrantEvents("alice", "org-a"))
      .toEqual(eventsBefore);
  });

  it("tenant admin cannot assign roles in another tenant", async () => {
    const f = await createAuthorizationFixture();
    // carol: tenant-admin of org-a, viewer of org-b
    const before = await f.db.getMembershipRoles("dave", "org-b");

    const res = await f.api.as("carol").post(
      "/api/tenants/org-b/members/dave/roles",
      { roles: ["tenant-admin"] }
    );

    expect([403, 404]).toContain(res.status);
    expect(await f.db.getMembershipRoles("dave", "org-b")).toEqual(before);
  });

  it("editor cannot modify a locked document", async () => {
    const f = await createAuthorizationFixture();
    await f.db.setDocumentStatus("doc-a1", "locked");
    const before = await f.db.getDocument("doc-a1");
    const eventsBefore = await f.db.findDocumentUpdateEvents("doc-a1");

    const res = await f.api.as("bob").patch(
      "/api/tenants/org-a/documents/doc-a1",
      { title: "unauthorized edit" }
    );

    expect([403, 404]).toContain(res.status);
    expect(await f.db.getDocument("doc-a1")).toEqual(before);
    expect(await f.db.findDocumentUpdateEvents("doc-a1"))
      .toEqual(eventsBefore);
  });

  it("cannot gain admin with mass-assignment on profile", async () => {
    const f = await createAuthorizationFixture();
    // Includes platform privileges, per-tenant roles, and privilege flags.
    const privilegeBefore = await f.db.getPrivilegeSnapshot("alice");

    const res = await f.api.as("alice").patch("/api/users/me", {
      displayName: "Alice",
      isAdmin: true,
      roles: ["platform-admin"]
    });

    // May reject outright or accept only permitted fields:
    expect([200, 204, 400, 403, 422]).toContain(res.status);
    expect(await f.db.getPrivilegeSnapshot("alice"))
      .toEqual(privilegeBefore);
    expect((await f.api.as("alice").get("/api/admin/settings")).status)
      .toBe(403);
  });

  it("old session cannot export after role revocation", async () => {
    const f = await createAuthorizationFixture();
    const session = await f.auth.loginAs("exporter", "org-a");

    const initial = await f.api.withSession(session).post(
      "/api/tenants/org-a/reports/report-a1/export",
      {}
    );
    expect(initial.status).toBe(202);

    await f.admin.revokePermission("exporter", "org-a", "report:export");
    await f.admin.waitUntilRevocationCommitted();

    const after = await f.api.withSession(session).post(
      "/api/tenants/org-a/reports/report-a1/export",
      {}
    );
    expect([401, 403, 404]).toContain(after.status);
    expect(await f.db.newExportJobsCreatedAfterRevocation())
      .toHaveLength(0);
  });
});
~~~

**Key points of the example:**

- Initialize fresh fixtures per test case so one test never mutates data for another.
- Do not hardcode `403` when the API contract specifies `404` to hide resources; however, keep outcomes **consistent with the contract** rather than loosely accepting arbitrary statuses.
- Compare persisted state and inspect side effects: returning `403` while mutating the DB or creating an export job is a **critical failure**.
- Revocation tests must distinguish **jobs created before revocation** from **new jobs created after revocation** using reliable timestamps/correlation IDs.
- Include matching `ALLOW` cases (e.g., admin granted valid permissions) to catch overly broad blocks.

For production code, maintain integration suites running through real middleware, gateways, and processing layers. Unit tests on `authorize()` help, yet cannot detect endpoints that **forgot to invoke** the permission check.

## 7. Testing Security Invariants and Properties

Instead of manually testing only route by route, define general **invariants**:

| Invariant | Testable Statement |
| --- | --- |
| **Least privilege** | Users cannot perform actions outside their effective permission set |
| **Tenant isolation** | Without explicit cross-tenant grants, tenant A subjects cannot read/modify tenant B resources |
| **Object-level authorization** | Knowing a valid object ID grants no permissions on that object |
| **Role assignment boundary** | Cannot self-assign higher roles or assign roles beyond delegated scope |
| **Deny before side effects** | Denied requests alter no DB records, queues, files, secrets, or business events |
| **Revocation** | Once permissions are revoked past committed consistency bounds, new requests cannot use old permissions |
| **Separation of duties** | Task creators cannot self-approve when forbidden by policy |
| **Fail closed** | When permissions cannot be evaluated due to dependency failures, sensitive endpoints never grant default access |

Apply **property-based testing**: generate combinations of roles, actions, owners, tenants, and resource states; compare server decisions against an independent specification. To detect anomalous changes, use **metamorphic tests**:

- Keeping all other attributes constant, moving a resource from an allowed tenant to a disallowed tenant must never produce `ALLOW`.
- Revoking the sole permission enabling `ALLOW` must revoke access unless another valid grant path exists.
- Transitioning a resource from `draft` to `locked` must block actions forbidden on locked resources.
- Turning a valid session into a revoked session must never increase permissions.

Invariants must reflect **the real policy**: for instance, a legitimately cross-tenant-shared resource requires an explicit exception rule rather than blindly enforcing "all cross-tenant access is forbidden" without consulting product design.

## 8. Concurrency and Multi-Step Flows

Escalation bugs may surface only when requests execute concurrently or when a decision outlives its validity window.

### Race Conditions and TOCTOU

Example: Carol holds permission to change roles in `org-a`, yet Carol's `tenant-admin` role is revoked right as she submits a role-assignment request. If the API reads permissions first and updates the DB after revocation, the operation can complete against execution-time policy.

Tests should simulate this ordering:

~~~text
T1: Request checks actor's permissions → ALLOW (role still valid)
T2: Actor's admin role is revoked → COMMIT
T3: Request from T1 writes a role grant for another user
~~~

Expectations depend on business requirements regarding **effective cutoffs** and consistency. Sensitive actions require version checks, transaction locks, or appropriate constraints to avoid committing under freshly revoked privileges. Tests must enforce exact event ordering and inspect final state.

### Asynchronous Jobs

A `POST /reports/export` might only enqueue a job, while the worker reads data minutes later. The caller might lose permissions in the interim.

Test: create job → revoke permissions → run worker. Workers must re-evaluate permissions at execution time or obey an approved, scoped, time-bound delegation mechanism—never blindly trusting an `authorized=true` flag recorded at enqueue time.

Similarly, test webhooks, scheduled jobs, GraphQL subscriptions, WebSockets, or sensitive streams: a single check at connection setup does not automatically protect every subsequent message.

### Workflow Steps

If a permission-granting flow consists of **create request → approve → apply**, try calling the final step directly, swapping the approver ID, replaying requests, or skipping mandatory confirmations. Any step capable of producing privilege-granting side effects must verify current state and permissions.

## 9. Observability, Reporting, and CI Integration

A good privilege escalation test produces enough evidence to fix the exact bug:

| Field | What to Record |
| --- | --- |
| **Policy expectation** | Subject/action/resource/context and expected rule or invariant |
| **Reproduction** | API, HTTP method, fixture state, build version, and policy revision |
| **Observed behavior** | Status, returned payload, DB mutations, side effects, audits |
| **Security impact** | Which role, object, tenant, or workflow privilege was bypassed |
| **Regression assertion** | Automated test preventing recurrence |

Never record raw bearer tokens, refresh tokens, cookies, passwords, OTPs, or sensitive PII in test artifacts or logs. Use synthetic identifiers, correlation IDs, and minimal role/tenant/resource metadata.

Run critical tests in pipelines whenever modifying:

- Endpoints, middleware, policy engines, or combining algorithms.
- Role/permission mappings, role granting and revocation logic.
- Tenant structures, ownership, ACLs, or resource sharing.
- Sessions/JWTs, authorization caches, workers, or new execution paths.

Prioritize a fast **core regression suite** on every pull request, paired with integration/E2E tests on high-risk areas. Track coverage across **action × role × tenant × resource state** to expose untested gaps rather than relying solely on line coverage.

## 10. Common Pitfalls

| Testing Mistake | Why It Is Insufficient | Correct Approach |
| --- | --- | --- |
| Checking only that admin buttons are hidden | APIs can still be called directly | Call APIs with low-privilege sessions |
| Testing only unauthenticated users | Misses horizontal or tenant bypasses | Test **authenticated** users lacking permissions |
| Checking only `403` in responses | DB/jobs might still have been mutated | Assert unchanged state and side effects |
| Using one user for all tests | Lacks owner/tenant boundaries | Create multiple independent subjects and objects |
| Computing expectations with the policy code under test | Same bug can exist in both test and product | Derive oracle from independent specification |
| Testing only roles, skipping resource/context | Misses BOLA, ABAC, SoD, MFA | Build full subject/action/resource/context matrices |
| Trusting client-sent user/tenant fields | Privilege fields can be spoofed | Compare against trusted server data sources |
| Testing only the initial synchronous API | Workers/jobs can execute with excess privileges | Test execution time and queue state |
| Ignoring live caches/sessions | Old privileges persist post-revocation | Test same token and multi-instance post-change |
| Using admin rights to prepare and invoke tested endpoints | Wrong executing subject can mask bugs | Separate privileged setup from target subject requests |

## 11. Scenario Exercise

A multi-tenant contract management system provides:

- `GET /tenants/{tenant}/contracts/{id}`: read contract.
- `PATCH /tenants/{tenant}/contracts/{id}`: edit `draft` contract.
- `POST /tenants/{tenant}/members/{id}/roles`: controlled role assignment.
- `POST /tenants/{tenant}/contracts/{id}/export`: create data export job.

User `minh` is an `editor` in `org-a` with no membership in `org-b`. Some `org-a` contracts are locked; `org-b` contracts are in `draft` state. Minh's access token remains valid for 30 minutes after his `editor` role is revoked. The export worker runs with a service account authorized to read multiple tenants.

Design a test suite to:

1. Test **vertical escalation** via the role-assignment endpoint and target-role permissions.
2. Test **horizontal escalation** using two contracts in the same tenant with different ownership/ACLs.
3. Test **cross-tenant** access using `org-b` contracts and tenant fields in URLs, bodies, or filters.
4. Test **ABAC** when a contract transitions from `draft` to `locked` and when MFA expires.
5. Test **stale privilege** using the same token after role revocation.
6. Test **export jobs** when permissions are revoked between queuing and worker execution.
7. For every denied case, describe evidence proving zero unauthorized mutations in data, export files, or queues.

**Reference hint:** the matrix should include both valid `ALLOW` cases and `DENY` cases across role, owner, tenant, resource state, and session/context. When a request is denied, verify both the response **and** underlying state; when permissions change, verify enforcement in the backend handling the live request or job. Never rely solely on unexpired tokens or broad worker system privileges.

## 12. Takeaways

**Privilege escalation testing does not ask merely "can the user open the admin page?"** It asks whether every action on each object, tenant, and business state is executed strictly by **the right subject holding currently active permissions**.

A reliable test suite requires clear boundary data, an independent oracle, API calls from low-privilege accounts, side-effect measurements, coverage of indirect flows, and regression checks after policy changes. The goal is detecting every path that could turn an **unauthorized** request into a real effect in the system.

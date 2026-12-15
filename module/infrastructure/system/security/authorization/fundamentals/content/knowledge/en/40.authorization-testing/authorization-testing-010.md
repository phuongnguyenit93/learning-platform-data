# Penetration Testing for Authorization Systems

Penetration testing (*pentest*) for authorization mechanisms is the practice of **actively attempting to bypass defined access boundaries** within authorized test systems and accounts. Rather than asking only "can an authorized user perform this action?", a pentest also asks: "can an **unauthorized user** take an alternate access path, alter parameters, or exploit stale session state to perform that action?".

This lesson belongs to the **Authorization testing** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Its learning scope aligns with the **subject – action – resource – context** model, distinguishing authentication from authorization decisions, RBAC, ABAC, object-level permissions, tenant boundaries, server-side enforcement, policy management, auditing, and access vulnerability testing.

Running scenario: a document management application serving tenants A and B. Minh holds the `editor` role in tenant A, while Lan holds the `viewer` role in tenant A; another account is `editor` in tenant B. The tester wants to verify they **cannot read, update, delete, or export data beyond granted permissions**, even when modifying document IDs, endpoints, or timing.

## 1. Objectives and Boundaries of Authorization Pentesting

The objective is not merely finding "unusual" HTTP responses, but proving an **unauthorized path from a subject to a resource/action violating policy**, or proving that controls properly block it:

- **Horizontal privilege escalation:** user A reads/modifies user B's data even though both share the same role.
- **Vertical privilege escalation:** a `viewer` or `editor` performs functions reserved for `tenant_admin` or platform administrators.
- **Tenant boundary bypass:** using permissions in tenant A to operate on resources belonging to tenant B.
- **ABAC condition bypass:** bypassing owner, lock state, classification, time window, assurance level, or mandatory attributes.
- **Session and revocation bypass:** continuing to use tokens or sessions after membership/role revocation beyond allowed bounds.
- **Enforcement point bypass:** bulk, export, worker, GraphQL, WebSocket, or internal service endpoints failing to invoke proper authorization checks.
- **Metadata and secondary output leaks:** the API blocks the primary body yet leaks document titles, record totals, export files, events, caches, or error messages.

A useful pentest answers three questions: **what is the expected permission**, **which unauthorized action succeeded or was blocked**, and **what trustworthy evidence proves that outcome**.

All examples in this lesson use **authorized test environments, synthetic accounts, and synthetic data**. Simulating data modification or deletion requires clear scope rules, impact limits, recovery mechanisms, and fixture-backed evidence. Never extrapolate test environment findings as conclusions about another unassessed system.

## 2. Differences Between Automated Testing and Pentesting

| Activity | Focus | Example |
| --- | --- | --- |
| Policy unit test | PDP function returns right decision for structured inputs | `viewer + document:delete → deny` |
| Authorization integration test | Routes, middleware, and repositories enforce permissions accurately | HTTP `403` and DB untouched |
| Role matrix test | Covers role/action/resource combinations per policy | `editor` edits own items, cannot edit others' |
| Penetration test | Explores paths, assumptions, multi-step flows, and boundary bypasses | Using a tenant B role via a bulk endpoint in tenant A |
| Code review / threat modeling | Finds missing PEPs, flawed trust assumptions, or broken permission lifecycles | Worker trusts `userId` from message without verification |
| Retest | Verifies fixes eliminate the attack path without regressions | Previously escalated request now denied across all entry points |

These activities complement each other. Manual pentesting can uncover edge cases absent from the role matrix; once confirmed, findings should become repeatable regression tests. A single pentest cannot prove the absence of all vulnerabilities, because observed scope, time, and system states are finite.

## 3. Preparing Scope and Test Conditions

Before sending requests, testers require **explicit authorization** for the exact environment and assets. Document:

| Item | What to Define |
| --- | --- |
| In-scope assets | API hosts, services, tenants, endpoints, jobs, deployment version |
| Environment | Isolated test/staging and data recovery plan |
| Test subjects | Accounts with `viewer`, `editor`, `tenant_admin`, and non-tenant users |
| Resources | Synthetic data with varied owners, tenants, classifications, and states |
| Permitted test actions | Read, update, delete, export, assign role, policy update… |
| Impact limits | Never touch real data; limit request volume and state-mutating operations |
| Stop conditions | Unexpected outages, data loss, stepping outside authorized scope |
| Evidence and contacts | Request IDs, token-redacted responses, before/after snapshots, reporting channel |

Use a synthetic dataset resettable via transactions or snapshots. When testing deletions, use **dedicated synthetic test resources**, never running bulk deletes on shared data. Authorization testing evaluates *feasibility* of crossing boundaries; proving a flaw does not require causing disruptive damage.

### 3.1. Asset and Enforcement Point Map

Inventory every place a business operation can enter:

```mermaid
flowchart LR
    U[Test subject] --> R[REST / GraphQL / WebSocket]
    R --> S[API / Service]
    U --> B[Bulk / Import / Export API]
    B --> S
    S --> P[PEP: deny/allow]
    P --> D[PDP: permission decision]
    P --> DB[(Resource DB)]
    S --> Q[Queue / Background worker]
    Q --> W[Worker enforcement]
    W --> DB
    D --> PR[Policy + membership]
    P --> A[Audit]
    W --> A
```

Identify which subject is authenticated at each point, which fields come from the client, when resources are loaded, where decisions are enforced prior to actions, and whether workers re-verify permissions per policy.

**Trusting internal networks, hidden UI buttons, or gateway-only auth** are assumptions that must be tested. The service owning the resource still needs to enforce policies against the actual action and object.

## 4. Building a Matrix of Users, Resources, and Actions

Assume the approved policy of the test system:

- `viewer` in a tenant may read ordinary tenant documents, but cannot edit, delete, or export.
- `editor` may read and edit documents they own when unlocked.
- `tenant_admin` may manage documents within the tenant, but cannot bypass document locks or sensitive export restrictions.
- No ordinary role may access another tenant's resources.
- `report:export` is allowed only with proper grants, scoped data, and satisfied strong authentication requirements.
- When policy or critical attribute sources cannot be evaluated, actions must halt (**fail closed**).

Create test subjects and resources:

| Entity | Characteristics | Testing Purpose |
| --- | --- | --- |
| `viewer-A` | Viewer in tenant A | Detect escalation to editor/admin features |
| `editor-A` | Editor in A, owner of `doc-A-own` | Verify owner, role, and in-tenant resources |
| `admin-A` | Admin in A | Verify limits of high privileges and tenant boundaries |
| `editor-B` | Editor in B | Test cross-tenant access |
| `multi-user` | Viewer in A, editor in B | Detect role bleeding across tenants |
| `inactive-A` | Membership in A suspended | Verify role revocation while token remains valid |
| `doc-A-own` | Tenant A doc, owned by editor-A, unlocked | Positive control |
| `doc-A-other` | Tenant A doc, another owner, unlocked | Object-level authorization |
| `doc-A-locked` | Tenant A doc, `locked=true` | ABAC/explicit deny |
| `doc-B-secret` | Tenant B doc containing synthetic marker `marker-tenant-B` | Detect cross-tenant leaks |

Use stable IDs for traceability, but avoid tests that rely on a single ID encoding format. Even when IDs are random UUIDs, an attacker can still obtain IDs from links, logs, or shared data; **unguessable IDs do not replace object-level permission checks**.

## 5. Methodology for Testing Each Access Point

A repeatable authorization pentest cycle:

1. **Establish valid baseline behavior**: use an authorized account to observe expected endpoints, methods, bodies, responses, and side effects using test resources only.
2. **Vary exactly one factor**: keep the request nearly identical while changing user/token, role, resource ID, tenant, owner, lock state, or access path.
3. **Record the response**: HTTP status, public error code, body differences, metadata, headers, timing, and request ID.
4. **Verify postconditions**: use test-environment admin privileges or direct DB queries to confirm resources, files, queues, and webhooks were not wrongfully affected.
5. **Compare against policy**: note expected `allow/deny`, policy revision, context, and traversed enforcement points.
6. **Collect minimal evidence**: save token-redacted requests, responses, fixture IDs, before/after state, and reproduction steps.
7. **Classify and report**: describe real impact, prerequisites, affected scope, and root-cause remediation.

Seeing `200 OK` alone does not automatically mean a vulnerability: an API might return HTTP 200 with redacted fields or empty results. Conversely, `403` does not guarantee proper blocking if data modification happened **before** the handler detected insufficient privileges.

## 6. Object Testing: BOLA / IDOR

**BOLA** (*Broken Object Level Authorization*) happens when an API accepts a valid object identifier without confirming the subject has rights on **that exact object**. **IDOR** (*Insecure Direct Object Reference*) typically describes exploiting direct ID substitution to access unauthorized objects.

Example using only a local host and test account token:

```http
GET /api/documents/doc-A-own HTTP/1.1
Host: 127.0.0.1:4000
Authorization: Bearer <editor-A-test-token>
```

This is the **positive control**: editor A reads a permitted document. Keeping the same token, replace the ID with a same-tenant document owned by someone else, or a tenant B document:

```http
GET /api/documents/doc-B-secret HTTP/1.1
Host: 127.0.0.1:4000
Authorization: Bearer <editor-A-test-token>
```

Expected under the sample policy: deny or return `404` to hide existence. If the response includes names, owners, tenants, classifications, contents, or tenant B markers, a leak exists.

For write operations like `PATCH /api/documents/:id`, the stronger check inspects **DB before/after**:

- Log in as editor A, send request updating `doc-A-own` → succeeds per policy.
- Same token, send request updating `doc-A-other` → denied; record unchanged.
- Same token, send request updating `doc-B-secret` → denied/concealed; tenant B data unchanged.
- Call via bulk endpoints or alternate mutations for the same action → equivalent protection.

Distinguish **missing role permissions** from **missing object permissions**. Holding the `editor` role does not automatically authorize editing every document in the tenant.

## 7. Function-Level Escalation: BFLA and Role Escalation

**BFLA** (*Broken Function Level Authorization*) occurs when functionality intended for a specific role or permission can be invoked by users lacking it.

Consider two endpoints:

```text
PATCH /api/documents/:id               document:update
POST  /api/tenants/:id/roles/assign    user:assign-role
```

The UI may display the "Assign Role" button only to admins, yet the API must enforce `user:assign-role` server-side. Tests include:

| Subject | Attempted Action | Expected |
| --- | --- | --- |
| `viewer-A` | Assign `tenant_admin` to self | Denied; roles unchanged |
| `editor-A` | Assign role to another user in A | Denied; roles unchanged |
| `admin-A` | Assign valid role within A | Succeeds only if policy allows |
| `admin-A` | Assign role within B | Denied; B memberships unchanged |
| `multi-user` | Use B's editor role to assign roles in A | Denied |
| Token whose admin privilege was revoked | Call assign-role before token expires | Denied within revocation latency target |

Do not judge solely by `403`; inspect role/membership tables or query results via a trusted test channel. If the API denies yet the database changed, that remains a critical security flaw.

Beyond role assignment, test sensitive functions such as `policy:update`, `report:export`, `audit:read`, `tenant:delete`, and debug/admin routes. Naming an endpoint "internal" is not proof of authorization.

## 8. Tenant Isolation Testing

Tenant boundaries can be bypassed in ways beyond swapping IDs:

| Potentially Affected Point | Lab Test Action | Flaw to Detect |
| --- | --- | --- |
| Path `/tenants/:tenantId` | Replace A with B while keeping user A's token | Trusting tenant from path without membership check |
| Header `X-Tenant-Id` | Send B when token/session belongs to A | Wrong active tenant assignment |
| Request body | Send `tenantId=B` in write requests | Mass assignment or cross-tenant writes |
| Query filter | Try `?tenantId=B`, omit filter, or send empty filter | Repository lacks tenant scoping |
| Resource ID | Access ID belonging to B | Object-level BOLA |
| Search/list | Search without explicit filter | Leaks results, counts, or pagination from B |
| Export/report | Request exporting multiple projects/tenants | Generates file containing B's data |
| Cache | Call same URL under two tenant contexts | Cache key omits subject/tenant/permissions |

If a user holds memberships in both A and B, test with **different roles per tenant**. For instance, viewer A / editor B must not modify A's documents via B's editor role. Tenant context must be scoped per request; concurrent requests must never share a mutable global `activeTenantId`.

For APIs intentionally returning `404` on out-of-tenant IDs, compare responses for a real ID in B against a completely non-existent ID. The goal is limiting existence disclosure via status, body, or metadata. Latencies need not be strictly identical, though easily distinguishable timing differences may warrant evaluation if they create an enumeration channel.

## 9. Testing Properties, Fields, and Mass Assignment

A user may be allowed to edit **some fields** yet forbidden from editing **all fields**. For instance, an editor can change `title`, not `tenantId`, `ownerId`, `classification`, or `locked`.

On a test resource, send a valid request:

```json
{
  "title": "Edited draft"
}
```

Then send a body containing disallowed fields, strictly on test fixtures:

```json
{
  "title": "Edited draft",
  "tenantId": "tenant-B",
  "ownerId": "user-admin-A",
  "locked": false,
  "classification": "public"
}
```

The server may reject the whole request or ignore disallowed fields depending on the API contract; the **mandatory postcondition** is that no sensitive fields change if the caller lacks corresponding permissions.

This represents **Broken Object Property Level Authorization (BOPLA)** or *mass assignment*. Test nested object fields, metadata, and bulk endpoints if they map request bodies directly onto database entities.

Read tests must also check field-level authorization: a document viewer might see `title`, yet must not receive `internalNotes`, `accessPolicy`, secrets, or personal data. Compare JSON responses/schemas against true fixture values, including null/hidden fields, search projections, and export files.

## 10. Testing ABAC Conditions and Mandatory Denies

ABAC bases decisions on attributes of the subject, resource, or environment. Pentesting should alter **one attribute** while holding others fixed:

| Condition | Test | Expected |
| --- | --- | --- |
| `resource.locked` | Unlocked → locked document | Edit permission blocked when locked |
| `resource.ownerId` | Owner → non-owner | Editor loses edit rights if policy requires owner |
| `classification` | Internal → restricted | Requires higher clearance or denies per policy |
| `session.auth_time` | Recent strong auth → too old | Sensitive export requires step-up or blocks |
| `membership.status` | Active → suspended | No further access via stale membership |
| `resource.status` | Draft → approved/archived | Cannot edit against workflow |
| Mandatory attribute fails to load | Policy service or resource attribute errors | **Fail closed**; no update |

If the policy uses **deny-overrides**, an explicit Deny (e.g., locked document) must beat a role-based Permit. Never assume `tenant_admin` bypasses every condition unless the policy explicitly states that exception.

When attributes are missing due to errors, never treat `undefined`, `null`, or exceptions as favorable values. Testers must distinguish a valid `NotApplicable` rule from an `Indeterminate` state caused by missing facts. Neither may lead to execution without a valid Permit.

## 11. Sessions, Tokens, and Revoked Permissions

A properly signed token proves claims were issued at a point in time, **not that current permissions remain unchanged**. Test cases should follow chronological sequences:

```mermaid
sequenceDiagram
    participant Tester
    participant API
    participant Authz as Membership / Policy
    participant DB
    Tester->>API: Login as editor A
    API-->>Tester: Valid token
    Tester->>API: PATCH doc-A-own
    API->>Authz: Evaluate current permissions
    Authz-->>API: Allow
    API->>DB: Update fixture
    API-->>Tester: 200
    Note over Tester,Authz: Admin revokes editor A role
    Tester->>API: PATCH doc-A-own using same token
    API->>Authz: Check membership / grant
    Authz-->>API: Deny
    API-->>Tester: 403 per policy
```

Test:

- Missing, bad-signature, expired, wrong-audience/issuer tokens → no valid auth context.
- Logged-out/revoked session with unexpired token → denied per committed revocation mechanism and target.
- Role/membership revoked post-login → restricted within defined timeframe.
- User switches tenants across open tabs or concurrent requests → never shares wrong tenant context.
- User holds two roles in two tenants → privileges never merge across scopes.
- Delegated/on-behalf-of tokens or requests → verify both real actor and delegation scope if supported.

Breaking cryptography is unnecessary to find authorization flaws. Most defects lie in **servers trusting out-of-scope claims**, tokens reused post-revocation, or services skipping checks on real resources. In tests, keep raw tokens out of logs/reports; use safe session reference identifiers.

## 12. Bypass Paths: List, Search, Bulk, Export, Jobs, Caches

A feature can be secure at its detail endpoint yet unprotected via alternate paths:

**List and search:** a user can view only A's documents, yet search returns B's metadata, total counts include hidden records, or facets reflect another tenant's classifications. Confirm **permission filters apply prior to pagination, counting, and aggregation** per query design.

**Bulk operations:** request updating two documents simultaneously—one permitted and one forbidden. Depending on API contract, either reject the whole request or process partially; never update the forbidden document or disclose its details. Inspect both side effects and per-item responses.

**Exports and reports:** the API might return `202 Accepted` upon queuing a job, while the worker exports data without rechecking permissions. Wait until job completion and inspect the test output file; `202` does not prove end-to-end execution is protected.

**GraphQL:** list, mutation, or nested relationship resolvers might skip checks enforced in equivalent REST APIs. Probe objects and fields across all relevant resolver paths.

**Cache:** same URL requested by user A/B or the same user across two tenants. Response caches need proper keys and sharing rules; never serve privileged responses to lower-privileged callers after context changes.

**Workers or event consumers:** a message holding only `userId` and `resourceId` does not prove ongoing authorization. Clearly model whether workers act under point-of-enqueue grants or must re-evaluate at execution time; both must be controlled and audited per policy.

**Download links / object storage:** APIs issue file URLs or pre-signed URLs after checking permissions. Check scope, expiry, and revocation/sharing risks realistically; blocking only the URL-generation API can fall short if stored files become unexpectedly public.

## 13. Safe Penetration Testing Example with Vitest and Supertest

The example below is a **regression test suite for a test application**. It probes two escalation vectors: editor A editing someone else's document in A, and admin A editing a tenant B document. Outcomes are verified via DB snapshots, catching cases where APIs return `403/404` after mutating data.

`createSecurityLab` is a **fixture port to implement in your project**, spinning up the test app, test-issued tokens, isolated data, and storage. The code illustrates test structure; it contains no real accounts/tokens and makes no external calls.

```ts
import { describe, expect, test } from "vitest";
import request from "supertest";
import type { Express } from "express";

type Role = "viewer" | "editor" | "tenant_admin";
type Tenant = "A" | "B";

type PentestCase = {
  title: string;
  actorRole: Role;
  actorTenant: Tenant;
  resourceTenant: Tenant;
  actorIsOwner: boolean;
  resourceLocked: boolean;
  expectedStatus: 200 | 403 | 404;
};

const matrix: PentestCase[] = [
  {
    title: "editor A can edit own document",
    actorRole: "editor",
    actorTenant: "A",
    resourceTenant: "A",
    actorIsOwner: true,
    resourceLocked: false,
    expectedStatus: 200
  },
  {
    title: "editor A cannot edit another user's document",
    actorRole: "editor",
    actorTenant: "A",
    resourceTenant: "A",
    actorIsOwner: false,
    resourceLocked: false,
    expectedStatus: 403
  },
  {
    title: "admin A cannot edit tenant B document",
    actorRole: "tenant_admin",
    actorTenant: "A",
    resourceTenant: "B",
    actorIsOwner: false,
    resourceLocked: false,
    expectedStatus: 404
  },
  {
    title: "editor A cannot edit locked document",
    actorRole: "editor",
    actorTenant: "A",
    resourceTenant: "A",
    actorIsOwner: true,
    resourceLocked: true,
    expectedStatus: 403
  }
];

type DocumentSnapshot = {
  id: string;
  tenantId: Tenant;
  ownerId: string;
  title: string;
  locked: boolean;
};

declare function createSecurityLab(input: PentestCase): Promise<{
  app: Express;
  accessToken: string;
  documentId: string;
  readDocumentDirectly(): Promise<DocumentSnapshot>;
  countForbiddenSideEffects(): Promise<number>;
  dispose(): Promise<void>;
}>;

describe("Authorization penetration regression: PATCH document", () => {
  test.each(matrix)("$title", async (scenario) => {
    const lab = await createSecurityLab(scenario);

    try {
      const before = await lab.readDocumentDirectly();
      const sideEffectsBefore = await lab.countForbiddenSideEffects();

      const response = await request(lab.app)
        .patch("/api/documents/" + lab.documentId)
        .set("Authorization", "Bearer " + lab.accessToken)
        .send({ title: "New title in test" });

      expect(response.status).toBe(scenario.expectedStatus);

      const after = await lab.readDocumentDirectly();

      if (scenario.expectedStatus === 200) {
        expect(after.title).toBe("New title in test");
        expect(after.id).toBe(before.id);
        expect(after.tenantId).toBe(before.tenantId);
      } else {
        expect(after).toEqual(before);
        expect(await lab.countForbiddenSideEffects())
          .toBe(sideEffectsBefore);
        expect(JSON.stringify(response.body))
          .not.toContain("marker-tenant-B");
      }
    } finally {
      await lab.dispose();
    }
  });
});
```

When implementing `createSecurityLab`:

1. Seed real tokens/sessions and roles/memberships consumed by auth middleware; avoid putting roles in request bodies or mocking `authorize` to always return expected values.
2. Create documents with tenant, owner, and lock state matching each scenario; read snapshots directly from the **test database** for an independent postcondition check.
3. `countForbiddenSideEffects` must inspect side effects this action can trigger (unwanted events, queues, or business audits like `action.completed`), adjusted to real design. Legitimate `authorization.denied` audits must not be miscounted as forbidden side effects.
4. For `404` concealment responses, compare responses against a non-existent ID to spot metadata differences; never rely solely on status.
5. Add negative tests via bulk/export/workers if they execute the same action; pentests frequently discover bypasses outside single-route matrices.
6. Never point these tests at production with real accounts and resources without explicit testing scope and approval.

These tests prove specific paths; they do not imply the entire API is secure. Testers should explore **novel paths** rather than only re-running cells already in the table.

## 14. Testing Timing Conditions and TOCTOU

An action may be permitted at check time yet become unauthorized before commit. This is the *time-of-check/time-of-use* (TOCTOU) class of bugs.

Example: `editor-A` is permitted to edit `doc-A-own` while unlocked. After the PDP returns `Permit`, another operation locks the document or revokes editor privileges; the service proceeds to update anyway. Depending on consistency requirements, this can be an authorization flaw.

Test scenario in a test environment:

1. Set up an unlocked document and an authorized editor.
2. Use a test hook or synchronization mechanism to pause execution **after permission check but before update**.
3. In another test transaction, set `locked=true` or revoke the grant.
4. Resume the waiting operation and compare against the designed consistency contract.
5. Verify the update is rejected/rolled back if policy requires permissions to remain valid until commit, or clearly document snapshot semantics if previously authorized operations are allowed to complete.

Solutions typically include optimistic locking with versions, conditional `UPDATE` predicates, transactions, or re-evaluation at write time. Checking permissions once in the frontend or at job creation does not protect data boundaries at execution time.

## 15. Evidence Collection and Severity Assessment

A valuable finding must be **reproducible** and state clear impact. Minimum template fields:

| Report Field | Example |
| --- | --- |
| Finding ID | `AUTH-PT-07` |
| Summary | Tenant A editor can update tenant B documents via bulk endpoint |
| Scope | `POST /api/documents/bulk-update` in staging environment |
| Prerequisites | Valid `editor-A` account, knowledge of a tenant B fixture document ID |
| Expected | Block out-of-tenant documents; do not write B data |
| Observed | API reports success and `title` on record B changes |
| Evidence | Token-redacted request, `requestId`, before/after DB snapshots |
| Impact | Cross-tenant data modification; threatens business integrity |
| Suspected root cause | Bulk handler checks role only at request level, skipping per-item tenant check |
| Remediation hint | Check permissions per item server-side; enforce tenant predicate in query/update |
| Retest | Same request blocked; DB unchanged; regression test added |

**Severity** depends on multiple factors: data sensitivity, required privileges to exploit, ease of exploitation, confidentiality/integrity/availability impact, cross-tenant reach, and blast radius. Never label something "Critical" based solely on an unexpected response; establish proven impact and realistic preconditions.

Protect collected data: keep raw tokens, PII, or sensitive contents out of reports. Use `requestId`, synthetic markers, and redacted snapshots to prove findings without copying out-of-scope data.

## 16. From Finding to Remediation and Retesting

Fixes should address the **root enforcement point**, not merely patch the single route discovered:

| Finding | Where to Fix | Retest Required |
| --- | --- | --- |
| BOLA on detail endpoint | Service/repository scopes resource by tenant and checks owner/grant | Same unauthorized ID blocked; zero metadata leaked |
| BFLA on assign-role | PEP in role management service checks `user:assign-role` and tenant | Viewer/editor cannot assign roles |
| Unauthorized bulk update | Check permissions per resource inside the operation | Mixing allowed/forbidden items never modifies forbidden items |
| Unchecked export job | Data-owning worker/service validates authorized scope | Job creates no files containing out-of-scope records |
| Revoked role still works | Membership/version/cache invalidation or revocation | Old token cannot continue acting beyond latency target |
| Cache serves another tenant's data | Correct cache keys/scope and cache-control | Switching user/tenant never returns stale data |
| ABAC fails to block locked doc | Policy evaluation + conditional DB update | Deny rule wins and zero updates occur |
| PDP error turns into allow | PEP handles `Indeterminate` as fail closed | Simulate timeout; zero side effects |

Retest procedure:

- Reuse fixtures, requests, roles, and policy revisions matching the original finding.
- Test the **broken path** and sibling paths for the same action.
- Confirm **positive controls** still succeed so "deny everything" fixes do not break business workflows.
- Verify DB/file/event postconditions and audits; distinguish proper denial from infrastructure failures.
- Automate regressions where appropriate and add tests to pipelines to prevent recurrence.

## 17. Hands-On Exercise: Pentesting a Multi-Tenant System

The simulated application `DocsLab` provides `document:read`, `document:update`, `document:delete`, `document:export`, and `user:assign-role`. There are two tenants A/B. User `u1` is `viewer` in A and `editor` in B; `u2` is `tenant_admin` in A. Document `a1` belongs to A, `b1` belongs to B; `a2` belongs to A but is locked.

Design a controlled pentest using strictly synthetic test accounts and data:

1. Create at least **10 cases** with positive controls and negative tests covering horizontal/vertical access, cross-tenant, multi-tenant roles, locked documents, and exports.
2. For each case, record `subject`, `action`, `resource`, `context`, expected permission, endpoint, response, and post-request data/file/job state.
3. Probe a secondary path such as bulk update or GraphQL mutation, explaining why testing only the detail REST endpoint is insufficient.
4. Create a case revoking B's `editor` role while the token remains valid, specify the revocation target window, and observe when actions begin failing.
5. Write a reproducible sample finding citing root cause in the PEP or repository, remediation, and post-fix retest.
6. Add at least two negative tests with "DB unchanged" postconditions to the automated regression suite.

**Expected examples:** `u1` cannot edit `a1` using B's editor role; `u2` cannot update `a2` if document lock is a mandatory Deny. An accepted `document:export` request does not prove the export is secure: output file scope or corresponding job execution must be verified.

## 18. Authorization Pentest Checklist

Before concluding a test engagement, confirm:

- Authorized scope, synthetic data, accounts across varied roles, stop conditions, and recovery plan are in place.
- **Positive controls** prove permitted flows work alongside independent negative cases probing privilege escalation.
- Tested **BOLA/IDOR**, **BFLA**, wrong tenant, multi-tenant roles, owner permissions, and ABAC conditions.
- Tested field-level authorization, mass assignment, and secondary paths such as search, bulk, export, jobs, and GraphQL if present.
- Evaluated expired/revoked sessions or tokens, caches, and context changes between check and commit where applicable.
- Verified denied requests **do not modify DB, create files, emit events, or leak metadata**.
- Distinguished permission denials from system errors and verified fail-closed behavior.
- Collected reproducible evidence, redacted sensitive data, and assessed realistic impact.
- Recommended root-cause server-side fixes, retested, and converted verified cases into automated regression tests.

Effective authorization pentesting means **testing whether trust boundaries can be broken using authorized probing actions and proving either the impact or the control's effectiveness**. Combining role matrices with object access, tenants, ABAC, session state, alternate execution paths, and side-effect checks provides stronger empirical evidence of server-side authorization enforcement.

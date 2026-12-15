# Endpoint Integration Testing: Testing Authorization at the API Boundary

## 1. Lesson Objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization is based on **subject, action, resource, and context**. Unit tests can prove that a policy function returns `ALLOW` or `DENY` as expected; however, real users interact with the system through **endpoints**. Therefore, **endpoint integration testing** must verify that authentication, resource resolution, authorization data retrieval, decision evaluation, and enforcement are properly wired together.

After this lesson, you will be able to:

- Define the boundary of an authorization integration test: HTTP → authentication → routing → authorization → service → repository/database → response and side effects.
- Build test datasets for RBAC, ABAC, object-level permissions, and tenant isolation.
- Verify `401`, `403`, and `404` responses per API contract while proving that denied requests **do not execute business operations**.
- Write tests using **Vitest/Jest + Supertest** against a test application and isolated database.
- Cover BOLA/IDOR, BFLA, list filtering, exports, alternate access paths, stale permission data, and safe error handling.
- Set up reproducible tests in CI and interpret failures to isolate defects.

> **Scope:** This lesson focuses on testing **the HTTP path and collaboration between components**. Pure policy unit tests, load tests, and pentesting remain necessary, but they address different questions.

## 2. What Can Endpoint Integration Tests Verify?

A syntactically valid request can still be blocked if the subject lacks permission on the resource. For example, an access token for `user_A` with scope `documents:read` does not mean `user_A` can read every `documentId`.

~~~mermaid
flowchart LR
    T[Test HTTP client] --> R[Router + auth middleware]
    R --> A[Verified principal]
    A --> S[Handler / service]
    S --> P[Authorization policy]
    P <--> D[(DB: membership + resource)]
    P -->|DENY| F[403 / 404 per contract]
    P -->|ALLOW| B[Read / write data]
    B --> H[HTTP response]
~~~

In a meaningful integration test, requests must flow through the application's real **Policy Enforcement Point (PEP)**. Replacing the PEP with a mock that always returns `ALLOW` renders the test incapable of verifying security; conversely, mocking outbound email systems or external payment gateways is often sensible to keep tests isolated and verify whether outbound calls were attempted.

| Test Level | What It Exercises | Good at Detecting | Limitations |
| --- | --- | --- | --- |
| **Policy unit** | `can(subject, action, resource, context)` function | Wrong role, scope, tenant, ownership, or time conditions | Does not prove the endpoint actually calls the policy |
| **Endpoint integration** | HTTP, auth middleware, handler, service, policy adapter, repository, and test DB | Missing permission checks, wrong action mapping, missing tenant filters in queries, operations executing despite `DENY` | Depends on test configuration and seed data |
| **End-to-end** | Multiple services and realistic UI/flows | Broken cross-service flows, token exchange, delegated access | Slow, harder to isolate root causes |
| **Security review/pentest** | Adversarial probing flows | Bypass paths not yet encoded into tests | Does not replace automated regression suites |

Good integration tests exercise **the same authorization code paths used in production**. You can run the real authentication service or validator with test keys. If token issuance is faked, the fake must adhere to the same contract (issuer, audience, signature, expiry, scope); do not inject a principal directly onto requests and bypass middleware in all tests.

## 3. Defining the API Contract and Sample Policy

Consider a document management system with two tenants: `tenant_A` and `tenant_B`. The endpoints are:

~~~http
GET    /v1/tenants/:tenantId/documents/:documentId
GET    /v1/tenants/:tenantId/documents?search=...
PATCH  /v1/tenants/:tenantId/documents/:documentId
DELETE /v1/tenants/:tenantId/documents/:documentId
POST   /v1/tenants/:tenantId/documents/export
~~~

Business rules **used solely for this example**:

1. The resource must belong to the tenant in the URL; the user must be an active member of the tenant owning the resource. Permissions are checked server-side using current membership.
2. Access tokens must be fully verified and carry the scope matching the action. ID tokens, tokens with wrong issuer/audience, expired tokens, or forged tokens must not be accepted as access tokens.
3. `viewer` can read; `editor` can read and update **their own documents**; `tenant_admin` can read, update, and delete documents within the tenant.
4. `restricted` documents require corresponding clearance, even for `tenant_admin`. `locked` documents cannot be updated or deleted.
5. Deletion requires recent MFA. Other permissions depend on membership status, object state, and current policy.
6. Any case with missing data, disallowed action, or no matching allow rule must be denied.

**HTTP conventions in this example:** missing or invalid authentication → `401 Unauthorized`; missing functional permission → `403 Forbidden`; for object reads, resources that do not exist or fall outside permitted visibility → `404 Not Found` to conceal existence. This is a design decision for the illustrative API; there is no universal rule forcing every API to return `404` on denial.

### 3.1. Purposeful Fixtures

| Entity | Key Attributes | Role in Tests |
| --- | --- | --- |
| `alice` | Active `editor` in `tenant_A`, clearance `internal` | Allowed to read and edit documents she owns |
| `bob` | Active `viewer` in `tenant_A` | Can read; cannot update or delete |
| `adminA` | `tenant_admin` of `tenant_A`, clearance `internal` | Manages tenant A, still subject to clearance/MFA checks |
| `mallory` | `editor` in `tenant_B`, not a member of `tenant_A` | Cross-tenant access attacker |
| `disabled` | Former member of `tenant_A`, currently disabled | Verifies current membership enforcement |
| `doc_A1` | Tenant A, owner `alice`, `internal`, `active`, title `Report Q4` | Permitted for read/update, matches `report` search |
| `doc_A2` | Tenant A, owner `bob`, `internal`, `active` | Tests object-level update checks |
| `doc_A3` | Tenant A, `restricted` | Tests ABAC/clearance checks |
| `doc_A4` | Tenant A, status `locked` | Tests prohibition on update/delete |
| `doc_B1` | Tenant B, owner `mallory`, title `Report B` | Tests tenant isolation even when search keyword matches |

Create a dedicated test DB and **reset data for each test**. By default, `alice`'s token is granted scopes `documents:read documents:write documents:delete documents:export` in this example to highlight that **broad scopes still cannot override role/object/tenant policies**. `alice` only receives permissions granted by the rules above.

> When a test case needs to vary exactly one condition, start from an **inherently permitted** request, then alter that single condition. For example, a cross-tenant test must not simultaneously use a token missing the required scope; if it returns `403` due to scope, the test fails to prove the tenant boundary.

## 4. Designing a Reliable Test Harness

A harness is a set of utilities that initializes the application, test accounts, tokens, data, and verification helpers:

~~~text
Create test database schema
    → seed tenants, users, memberships, and documents
    → boot app with real middleware/policy/repository
    → issue valid access tokens using test keys
    → send HTTP requests via in-process server
    → assert status + body + DB + domain events
    → teardown or rollback fixtures
~~~

Key principles:

- **Same code paths as production:** use the real app factory/middleware, real policy adapter, and real repository. Only replace dependencies unsuitable for tests, such as email/S3, with observable fakes.
- **Isolated database:** prefer a production-compatible DB/test container (especially when using row-level security or SQL filters). In-memory SQLite cannot fully substitute for PostgreSQL if the application relies on PostgreSQL-specific features or semantics.
- **Valid and controlled invalid tokens:** use dedicated issuer/keys in the test environment; validators must still check signature, `aud`, `iss`, and `exp`. Inject a fake clock into token issuers/validators when testing time-based rules; never embed real production secrets in test code.
- **Deterministic data:** every document has an explicit tenant, owner, and status; each test creates or resets its own fixtures to avoid shared state causing order-dependent runs.
- **Separate domain side effects from audit:** denied requests may **still write a DENY audit log**; assert only that no unauthorized business side effects occurred (such as writing a document, creating an export job, or emitting an update event).
- **Do not bypass auth:** merely using a helper like `setUser(req, alice)` may suit handler unit tests; it is insufficient for endpoint tests meant to verify the HTTP protection pipeline.
- **Do not use DB admin privileges in tests as proof of data isolation:** if the DB uses RLS, test connections must enforce the same actual roles/policies, or a dedicated suite must verify RLS.

### 4.1. Test Data Must Be Verified

Before calling the API, verify that fixtures contain the expected relationships: `alice` is an editor in tenant A, `doc_A1` belongs to tenant A and is owned by Alice, `doc_B1` belongs to tenant B. A test that cannot detect broken seeding is likely to produce false conclusions. Keep foreign keys, unique constraints, and soft-delete policies consistent with deployment.

## 5. Endpoint Testing Matrix

Assume the `401/403/404` contract from Section 3. Minimum required scenarios:

| Request / Variation | Expected Result | What It Verifies |
| --- | --- | --- |
| `GET doc_A1` with Alice's token | `200`; returns `doc_A1` | Permitted flow |
| `GET doc_A1` without a token | `401` | Authentication middleware |
| `GET doc_A1` with invalid signature/token | `401` | Rejects tampered payloads |
| `GET doc_A1` with expired token | `401` | Token expiration |
| `GET doc_A1` with token having different `aud` | `401` | Audience binding |
| `GET doc_A1` with Alice's token missing `documents:read` | `403` | Action-level scope |
| `GET doc_B1` with Alice's token | `404` | BOLA / tenant isolation |
| `GET /tenants/tenant_A/documents/doc_B1` with Alice's token | `404` | Server checks the object's true tenant |
| `GET doc_A1` with valid token of `disabled` user | `404`/`403` per contract | Current membership check |
| `PATCH doc_A1` with Alice's token, valid body | `200`; DB updated properly | Editor edits own object |
| `PATCH doc_A2` with Alice's token | `403`; DB unchanged | Editor cannot edit another user's object |
| `PATCH doc_A1` with Bob's token | `403`; DB unchanged | Viewer role cannot update |
| `PATCH doc_A4` with adminA | `403`; DB unchanged | ABAC on locked state |
| `GET doc_A3` with low-clearance adminA | `403` or `404` per contract | Admin does not bypass clearance |
| `DELETE doc_A1` with adminA without recent MFA | `403`; object still exists | Step-up auth for sensitive action |
| `DELETE doc_A1` with adminA with valid MFA | Success per contract (`200`/`204`); object deleted | Valid delete flow |
| `GET /documents` with Alice in tenant A | `200`; only allowed objects, accurate count | Listing does not leak tenant B data |
| `POST /documents/export` with Alice | `403` if role lacks export | No export job or file created |

Beyond status codes, assert the **response schema**: for example, do not return `ownerEmail`, `internalNotes`, or `permissions` if those fields lie outside permitted visibility. Test field-level authorization (BOPLA) if the application grants per-field access differently.

### 5.1. Do Not Test Only One Access Path

Two URLs operating on the same document must enforce the same policy: v1/v2 API versions, route aliases, GraphQL resolvers, batch endpoints, search, file downloads, or download links. Correct enforcement in one place does not prove other paths are protected.

## 6. Integration Test Example with TypeScript, Vitest, and Supertest

The example below assumes the project has `startIntegrationHarness()` in a test support directory. This is **illustrative code showing test structure**, meant to be wired into your project's real app factory, DB, and token issuer. The harness is responsible for creating an **isolated DB**, seeding the Section 3 fixtures, booting the app with real auth middleware and policies, exposing `httpServer` to Supertest, and cleaning up afterward. Methods like `tokenFor()`, `issueInvalidAudienceToken()`, `db.*`, and `events.*` represent described test helpers, not an out-of-the-box library API.

~~~ts
import request from "supertest";
import { beforeEach, afterEach, describe, expect, it } from "vitest";
import {
  startIntegrationHarness,
  type IntegrationHarness,
} from "./support/integrationHarness";

describe("Authorization at documents endpoints", () => {
  let h: IntegrationHarness;

  beforeEach(async () => {
    // Each test gets fresh fixtures: tenant_A, tenant_B, users, and documents.
    h = await startIntegrationHarness({ seed: "documents-authz-v1" });
  });

  afterEach(async () => {
    await h?.close(); // close app, connections, clean up test data
  });

  const pathA1 = "/v1/tenants/tenant_A/documents/doc_A1";

  it("allows editor to read tenant document and returns expected data", async () => {
    const token = await h.tokenFor("alice", {
      scopes: ["documents:read"],
    });
    const res = await request(h.httpServer)
      .get(pathA1)
      .set("Authorization", `Bearer ${token}`);

    expect(res.status).toBe(200);
    expect(res.body.id).toBe("doc_A1");
    expect(res.body.tenantId).toBe("tenant_A");
    expect(res.body).not.toHaveProperty("internalNotes");
  });

  it("denies when authentication is missing", async () => {
    const res = await request(h.httpServer).get(pathA1);
    expect(res.status).toBe(401);
  });

  it("denies validly signed access token with wrong audience", async () => {
    const wrongAudience = await h.issueInvalidAudienceToken("alice");
    const res = await request(h.httpServer)
      .get(pathA1)
      .set("Authorization", `Bearer ${wrongAudience}`);

    expect(res.status).toBe(401);
  });

  it("blocks cross-tenant access even with read scope", async () => {
    const token = await h.tokenFor("alice", {
      scopes: ["documents:read"],
    });
    const res = await request(h.httpServer)
      .get("/v1/tenants/tenant_B/documents/doc_B1")
      .set("Authorization", `Bearer ${token}`);

    expect(res.status).toBe(404); // Example's existence-hiding contract
    expect(res.body).not.toHaveProperty("ownerEmail");
  });

  it("prevents editing another user's object even with editor write scope", async () => {
    const token = await h.tokenFor("alice", {
      scopes: ["documents:write"],
    });
    const before = await h.db.documents.get("doc_A2");
    const eventsBefore = await h.events.count("DocumentUpdated");
    const res = await request(h.httpServer)
      .patch("/v1/tenants/tenant_A/documents/doc_A2")
      .set("Authorization", `Bearer ${token}`)
      .send({ title: "unauthorized update" });

    expect(res.status).toBe(403);
    expect(await h.db.documents.get("doc_A2")).toEqual(before);
    expect(await h.events.count("DocumentUpdated")).toBe(eventsBefore);
    // Audit DENY may still be recorded; that is valid behavior.
  });

  it("updates owned document and modifies only that record", async () => {
    const token = await h.tokenFor("alice", {
      scopes: ["documents:write"],
    });
    const unrelatedBefore = await h.db.documents.get("doc_B1");
    const res = await request(h.httpServer)
      .patch(pathA1)
      .set("Authorization", `Bearer ${token}`)
      .send({ title: "Revised title" });

    expect(res.status).toBe(200);
    expect((await h.db.documents.get("doc_A1")).title)
      .toBe("Revised title");
    expect(await h.db.documents.get("doc_B1")).toEqual(unrelatedBefore);
  });
});
~~~

In `Bearer ${token}`, the value is interpolated via a TypeScript template literal. The server must parse the header and verify the token just as in production. Issue tokens in test helpers using **test signing keys**; never place production private keys into fixtures.

### 6.1. Testing List Filtering and Queries

List endpoints easily miss tenant/ownership filters even when read-by-ID endpoints are secure. Tests should seed at least two tenants, issue a request as Alice, and check the **set of permitted IDs**, pagination, and total count after authorization filtering.

~~~ts
it("returns only permitted documents in list/search", async () => {
  const token = await h.tokenFor("alice", {
    scopes: ["documents:read"],
  });
  const res = await request(h.httpServer)
    .get("/v1/tenants/tenant_A/documents")
    .query({ search: "report", page: 1, pageSize: 20 })
    .set("Authorization", `Bearer ${token}`);

  expect(res.status).toBe(200);
  const ids = res.body.items.map((x: { id: string }) => x.id);
  expect(ids).toContain("doc_A1"); // Prevents false pass if API returns []
  expect(ids).not.toContain("doc_B1");
  expect(res.body.items.every(
    (x: { tenantId: string }) => x.tenantId === "tenant_A"
  )).toBe(true);
  expect(res.body.total).toBe(ids.length); // Fixture <= one page
});
~~~

Note: checking **only** `not.toContain("doc_B1")` can falsely pass if the API returns an empty list. Asserting `toContain("doc_A1")` validates the **allow** side of the policy; the fixture is designed so `doc_A1` matches `search=report`. If the system supports multiple pages, verify that total counts, cursors, ordering, and subsequent pages never expose data from another tenant.

### 6.2. Testing Permission Changes While Tokens Are Still Valid

If the specification requires deactivated memberships to take effect immediately on new requests, integration tests must mutate the permission source **after the token has been issued**:

~~~ts
it("does not use stale roles in token to grant access after revocation", async () => {
  const token = await h.tokenFor("alice", {
    scopes: ["documents:read"],
  });
  await h.db.memberships.deactivate("alice", "tenant_A");

  const res = await request(h.httpServer)
    .get(pathA1)
    .set("Authorization", `Bearer ${token}`);
  // Object reads are hidden from users without active membership.
  expect(res.status).toBe(404);
});
~~~

If the system caches memberships, tests must reflect the **revocation latency commitment**. With eventual consistency models, immediate revocation across every system cannot be assumed. Verify TTLs, cache invalidation mechanisms, or event propagation against the defined SLA; use fake clocks and controlled synchronization points instead of `sleep(10000)`, which makes tests flaky.

### 6.3. Testing Exports and Side Effects

An asynchronous export might return `202 Accepted` along with a `jobId`. If the caller lacks export permissions, assert not only `403` but also that **no new job** was created, no file was generated, and no download-link notification event was emitted; if the caller is authorized, verify the data scope inside the output file or manifest. Distinguish **audit events for blocked requests** (which may be mandatory) from **domain events for successful exports** (which must not occur when blocked).

## 7. Common Vulnerabilities Endpoint Tests Must Catch

### 7.1. BOLA / IDOR: Swapping Resource Identifiers

An attacker replaces `documentId=doc_A1` with `documentId=doc_B1` or another user's document in tenant A. Test both **cross-tenant** and **same-tenant cross-owner** cases because they enforce different constraints. Risks frequently arise in queries like `findById(id)` that return the object directly without checking subject–action–resource; tests must verify that responses as well as update/delete operations are blocked.

### 7.2. BFLA: Calling Functions Outside One's Role

A viewer tries `PATCH` or `DELETE`; an editor tries administrative actions; a token with broad scopes still must not bypass current role/membership checks. Tests must confirm each HTTP method and route maps accurately to its action. Hiding a delete button in the UI does not protect the endpoint.

### 7.3. Client-Supplied Tenant Claims

If a request body sends `{ "tenantId": "tenant_B", "role": "tenant_admin" }`, the server must not treat these fields as authoritative permission sources. Tests supply spoofed values via URL/query/body/headers; the backend must verify resource tenant and membership **from trusted server sources**. For creation endpoints where no resource exists yet, the target tenant must be resolved and membership verified before inserting; assert the DB contains no "cross-tenant orphan" records.

### 7.4. Broken Filtering in List, Search, Count, and Aggregate Endpoints

A search endpoint might filter objects after pagination, causing total counts or metadata to include forbidden data. Tests should include identically named documents in both tenants and verify results across all fields: `items`, `total`, `facets`, `suggestions`, previews, and exports. If the DB supports row-level security, combine tests running under real DB roles with API tests.

### 7.5. Using Stale Authorization Data

Test when roles or memberships change in the DB while tokens/sessions have not expired. Depending on architecture, APIs may query permissions directly or use a TTL cache; each approach requires explicit revocation bounds. For sensitive actions such as delete, export, or role changes, consider requiring fresher permission lookups, step-up authentication, or active revocation mechanisms.

### 7.6. Error States and Missing Data Handling

When the PDP/PIP, DB, or cache fails, the system must never default to `ALLOW`. Test dependency failures via **controlled fault injection**, asserting that the API returns an appropriate error (e.g., `503`) or denies per contract and **produces no side effects**. Never use a mock returning `ALLOW` to simulate PDP failure; doing so inadvertently validates an authorization bypass path.

## 8. Key Assertions Beyond HTTP Status Codes

| Check Target | Example Assertion | Why It Is Needed |
| --- | --- | --- |
| **Response body** | No other tenant's data, secret fields, or sensitive metadata | A success status can still over-return data |
| **Database state** | Forbidden records unchanged; newly created records carry the right tenant | Detects writes occurring before permission checks |
| **Domain events / job queue** | No `DocumentUpdated` or export job on DENY requests | Detects side effects triggered despite a `403` response |
| **Audit** | DENY/ALLOW record present with matching requestId, policy version, tenant | Proves monitoring works without leaking tokens |
| **Tenant-scoped queries** | List/count/aggregate contain no tenant B data | Prevents leaks via secondary queries |
| **Error semantics** | `401` for authn, `403` for missing permission, `404` when hiding resources | Ensures clients and monitoring handle errors accurately |
| **Idempotency/concurrency** | Retries do not bypass auth; permission changes before writes are respected | Protects operations under race conditions |

**Auditing does not imply granting access:** a system may log denied events for investigation. Do not test "no logs at all" after `DENY`; test that no **unauthorized business side effects** occurred and that logs do not contain raw tokens or secrets.

For write operations with a window between "check" and "write", evaluate TOCTOU: if permissions or document states change in between, the server may need transactions, optimistic locking, or conditional DB updates. Integration tests can trigger two concurrent requests via a barrier and assert business invariants; do not rely on random execution ordering.

## 9. Developing a Systematic Test Suite

### 9.1. An Implementation Approach

1. **Lock down the policy as a specification:** build a subject × action × resource × context table along with expected HTTP statuses for denials; distinguish authn from authz.
2. **Create minimal yet contrasting fixtures:** at least two tenants, two roles, documents from two owners, one locked state, one special clearance; ensure a valid request genuinely succeeds.
3. **Run positive paths first:** confirm valid requests return expected data and side effects. Otherwise, DENY tests might pass falsely due to global misconfiguration.
4. **Vary one factor per case:** missing token, wrong scope, wrong role, different owner, different tenant, locked document, missing MFA; assert both reason and side effects.
5. **Probe alternate paths:** GET by ID, list, search, export, batch, download links, other API versions, internal routes; ensure none skip the PEP.
6. **Test dynamic states:** revoke membership, change role, invalidate cache, bump policy version, and inject dependency failures.
7. **Integrate into CI:** run against isolated DBs, reproducible fixtures, test keys, and clearly defined environments; inspect failing tests rather than relying solely on coverage.

### 9.2. Interpreting a Failing Test

| Symptom | Diagnostic Path |
| --- | --- |
| Positive test gets `401` | Check test issuer, token audience, verification keys, clock, cookies/headers |
| Positive test gets `403` | Check membership/role/scope, action mapping, owner, ABAC attributes |
| Cross-tenant test gets `200` | Check resource lookup and tenant filter; verify whether PEP executed |
| Denied update test still mutates DB | Check ordering of authorization before writes, transaction/outbox, job enqueue |
| List test omits B but `total` is wrong | Check count/query filters prior to paging and aggregation |
| Test fails only when running the full suite | Check fixture leakage, shared caches, real clock, test execution order |
| Stale permission test behaves inconsistently over time | Check TTL, invalidation, event lag, token lifetime, consistency SLA |

For diagnostics, you can log **requestId, normalized subject ID, action, resource ID, policy version, decision, and reason code** at a safe data level; never log raw bearer tokens, refresh tokens, passwords, or sensitive document contents.

## 10. Hands-On Exercise

**Context:** Implement the 5 endpoints from Section 3. You have the fixtures from Section 3.1 and the described role/tenant/clearance/MFA policies. Assume the API uses the example's `401/403/404` contract.

**Tasks:**

1. Build a harness with an isolated DB and a token issuer using test keys. Verify that an allowed request produces the right response and DB state.
2. Write at least **12 integration tests**: 3 authentication tests (missing/expired/wrong-audience tokens), 3 object/tenant tests, 2 role/scope tests, 2 ABAC/context tests, and 2 list/export or side-effect tests.
3. Test `PATCH doc_A2` as Alice, asserting `403` and verifying that neither the DB nor update events changed. Test `PATCH doc_A1` succeeding as a control.
4. Test Alice accessing `doc_B1` via tenant B's URL and via a spoofed tenant A URL; neither may disclose document contents.
5. Seed documents containing the word "report" in both tenants; test list/search/count and a subsequent page if pagination is supported.
6. Revoke Alice's membership after issuing a token. Verify the API honors the designed revocation window (immediate or after the stated consistency SLA).
7. Intentionally remove an authorization check on a test copy of the code (e.g., drop the tenant filter), re-run the suite, confirm a test fails, and then restore the code.

**Completion criteria:** positive controls are clear; denied requests neither leak data nor trigger business side effects; tests catch disabled tenant or ownership checks; runs are repeatable and stable; no production tokens or real customer data exist in fixtures.

### Self-Check Questions

**1. A unit test proves the policy returns `DENY` when a user reads another tenant's document. Is an integration test still needed?** Yes. You must verify that actual requests through middleware/handlers invoke and enforce the policy, repositories fetch/scope the right resources, and responses do not leak information.

**2. Is asserting `403` on a `PATCH` test enough?** No. You must inspect the database, queues/domain events, and side effects; an application might write data before returning an error.

**3. Is a token with role `editor` and broad read scopes enough to update someone else's object?** No. Scopes bound the token; roles, ownership, tenant, classification, and context must still be evaluated against the real resource.

**4. Why must a list test check both that tenant B data is absent and that permitted tenant A data is present?** If results are empty due to a general query bug, a test checking only `not.toContain` can pass falsely. Both PERMIT and DENY controls are needed.

**5. When receiving `404` for a forbidden object, how do you know the test actually verified the tenant check?** Use fixtures proving the object genuinely exists, an access token with sufficient scope, and a subject authorized for another object, then vary only the tenant/object; combine with reason codes/audit logs or integration-layer assertions per contract to confirm the cause.

## 11. Summary

**Endpoint integration testing** connects authorization requirements to repeatable evidence: **who** is calling, **what** they are doing, **on which resource**, **in what context**, via **which API path**, and what the system actually did. Start from an authorized request, add forbidden combinations, send HTTP traffic through real middleware and policies, and verify status codes, response payloads, persisted state, and side effects. Make sure to cover BOLA/IDOR, BFLA, tenant boundaries, list/export endpoints, permission changes, and dependency failures. When automated in CI, code or policy regressions can be caught before causing data leaks.

### References

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — server-side authorization checks and deny-by-default.
- [OWASP API1:2023 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) — risks of improper object access.
- [OWASP API5:2023 — Broken Function Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/) — functional privilege escalation.
- [OWASP Web Security Testing Guide — Authorization Testing](https://owasp.org/www-project-web-security-testing-guide/) — authorization testing strategies.
- [Supertest](https://github.com/forwardemail/supertest) and [Vitest](https://vitest.dev/guide/) — illustrative tools for HTTP testing and running TypeScript tests.

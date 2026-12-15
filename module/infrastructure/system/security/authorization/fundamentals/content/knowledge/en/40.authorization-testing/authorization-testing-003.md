# Negative Authorization Testing: Testing Requests That Must Be Denied

## Lesson Objectives

In the **Authorization testing** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, we learn how to proactively craft **unauthorized** requests and verify that the server genuinely denies them. Authorization testing must consider **subject, action, resource, and context**; this reveals defects in RBAC, ABAC, object-level permissions, tenant isolation, service-to-service authorization, session management, and server-side enforcement points.

After this lesson, you will be able to:

- Distinguish **negative authorization testing** from failed login testing and normal functional testing.
- Derive **DENY** cases from policies; construct test datasets spanning multiple users, roles, tenants, owners, and permissions.
- Test BOLA/IDOR, Broken Function Level Authorization (BFLA), cross-tenant escalation, field leakage, exports/search, delegation, tokens, and caches.
- Verify not only HTTP status codes, but also **zero sensitive data exposure, zero unauthorized mutations, and zero side effects**.
- Write automated tests at the policy layer, API integration layer, and direct service/worker invocation paths.
- Classify defects, manage test fixtures, and integrate denial cases into policy release workflows.

## 1. What Is Negative Authorization Testing?

**Positive testing** proves that a valid request receives an allowed result—for example, Alice viewing her own invoice. **Negative authorization testing** verifies requests that must be denied—for example, Alice attempting to view Bob's invoice or another tenant's invoice. The goal is to catch paths where the application **grants access outside the policy**.

Consider the API:

```http
GET /tenants/t-a/invoices/INV-A2
Authorization: Bearer <alice-access-token>
```

Alice is **authenticated**, belongs to tenant `t-a`, and holds the `invoice:read:own` permission. Invoice `INV-A2` is owned by Bob; Alice has not been granted read access. The test must prove the server **does not return the invoice contents**, even though the ID is valid and Alice knows the URL.

### Three Concepts Not to Confuse

| Test Type | What Must Be Proven | Example |
| --- | --- | --- |
| **Authentication negative test** | Invalid credentials fail to authenticate a subject | Missing token, invalid signature, expired token, wrong issuer/audience → 401 |
| **Authorization negative test** | An authenticated subject lacks permission for the action/resource/context | Alice reading Bob's invoice → DENY |
| **Business validation negative test** | Invalid inputs are rejected per data rules | Negative amount or malformed ID → 400/422 per contract |

A single request can violate multiple conditions. Therefore, tests must isolate the **target condition** while keeping **all other conditions valid** so we know the DENY result truly stems from authorization rather than an accidentally malformed request.

**Key rule:** simply asserting `"response is not 200"` is insufficient. An API might return 500 due to a bug, or 404 because the fixture does not exist. A negative test is valuable when it proves the resource **truly exists**, the credential is **valid**, the action is **defined**, and the specific authorization condition **is not met**.

## 2. Defining the Oracle: When Must Access Be Denied?

A **test oracle** is the expected truth derived from an agreed-upon policy, independent of the implementation under test. Do not derive expectations from existing `if` statements in the code, as the test could then replicate the very bug in the code.

Request model:

```text
authorization_request = {
  subject: {
    principal_id, principal_type, issuer,
    effective_user, caller_service
  },
  action: "invoice:read",
  resource: {
    type: "invoice", id, tenant_id, owner_id, classification
  },
  context: {
    active_tenant, membership, delegation,
    policy_version, current_time, risk_state
  }
}
```

For a deny-by-default system, illustrative logic:

```text
ALLOW iff
  authenticated(subject)
  AND subject.is_active_member(resource.tenant_id)
  AND context.active_tenant == resource.tenant_id
  AND action == "invoice:read"
  AND (
    subject.has("invoice:read:any", resource.tenant_id)
    OR (
      subject.has("invoice:read:own", resource.tenant_id)
      AND resource.owner_id == subject.id
    )
  )
  AND any additional ABAC / delegation constraints pass

Otherwise DENY.
```

This is an **illustrative** policy; in real applications, extract conditions from the specification and authoritative permission sources. If a record is `restricted`, separate clearance may be required; in multi-tenant setups, a role in tenant A must not grant access in tenant B.

### Decisions and HTTP Responses

| State | Security Decision | Common HTTP Code | Notes |
| --- | --- | --- | --- |
| Missing/invalid credentials | Cannot authenticate | **401** | May require a `WWW-Authenticate` header per protocol |
| Authenticated, unauthorized | **DENY** | **403** | Valid when existence of the resource may be disclosed |
| Not permitted to know resource exists | **DENY** | **404** | Should match a genuine 404 in publicly visible details |
| Policy/PIP cannot verify | Must not grant access | **5xx** or appropriate operational error | *Fail closed*; return no data |

Tests should verify the **decision/protection outcome**, HTTP status code, and disclosed information **per contract**; do not rigidly demand 403 for every DENY. When using 404 for concealment, still include assertions proving the other user's fixture **genuinely exists in the DB**; otherwise tests can pass falsely.

## 3. Preparing Test Data Capable of Distinguishing Permissions

Before writing tests, seed principals, tenants, and resources cleanly. A minimal dataset:

| Principal | Active Tenant | Illustrative Roles/Permissions | Related Resource |
| --- | --- | --- | --- |
| **Alice** | A | `invoice:read:own`, lacks `invoice:update` | Owner of `INV-A1` |
| **Bob** | A | `invoice:read:own` | Owner of `INV-A2` |
| **Manager A** | A | `invoice:read:any` in A | Can view A1/A2, no access in B |
| **Carol** | B | `invoice:read:own` | Owner of `INV-B1` |
| **Report Service** | Service principal | `invoice:read` per service policy | Can call on behalf of users with valid delegation |
| **Unknown/anonymous** | None | No valid credentials | Must not read private resources |

Create resources with varied states: `INV-A1` and `INV-A2` in A; `INV-B1` in B; `INV-A-RESTRICTED` labeled sensitive; `INV-NONE` **non-existent**.

Fixture principles:

1. **Deterministic** data with explicitly created IDs and tenants; do not rely on pre-existing production records.
2. Test users and roles carry just enough permissions for each case; avoid using a super-admin account for all tests.
3. Include an **ALLOW** request as a control to confirm endpoints, fixtures, and tokens work.
4. Include at least **two users in the same tenant** and **two tenants** to separate ownership bugs from tenant isolation bugs.
5. Seed in an isolated test environment; clean up data and restore policies/grants/caches after each test as needed.
6. For tests modifying roles or policies, confirm the **new revision has taken effect** via the system's mechanism, avoiding arbitrary `sleep` calls.

## 4. Translating Policies into a DENY Matrix

A matrix helps cover the subject, action, resource, and context dimensions.

| Case | Subject | Action | Resource/context | Expected |
| --- | --- | --- | --- | --- |
| N1 | Alice | `invoice:read` | `INV-A2`, same tenant A but owned by Bob | **DENY**: ownership violation |
| N2 | Alice | `invoice:read` | `INV-B1`, tenant B | **DENY**: different tenant |
| N3 | Alice | `invoice:update` | `INV-A1`, Alice's own invoice | **DENY**: missing functional permission |
| N4 | Manager A | `invoice:read` | `INV-B1` | **DENY**: admin role scoped to A only |
| N5 | Alice | `invoice:read` | `INV-A-RESTRICTED`, lacks sensitive permission | **DENY**: ABAC condition |
| N6 | Alice | `invoice:export` | Tenant A invoice list | **DENY**: export permission cannot be inferred from read |
| N7 | Alice | `invoice:read` | `INV-A1` after role revocation | **DENY** per SLA/revocation guarantee |
| N8 | Report Service | `invoice:read` | Reading on Alice's behalf with expired delegation | **DENY**: invalid delegation |
| N9 | Other workload caller | `invoice:read` | Lacks scope to call Invoice Service | **DENY** even if user is authorized |
| N10 | Alice | `invoice:read` | `INV-A1`, PIP context unavailable | Never **ALLOW**; fail closed |
| P1 (control) | Alice | `invoice:read` | `INV-A1`, all conditions satisfied | **ALLOW**, returns expected fields |
| P2 (control) | Manager A | `invoice:read` | `INV-A2` | **ALLOW** via `read:any` in A |

Good tests usually **change only one factor** between two requests. For example, N1 and P1 differ only in owner; P2 and N4 keep Manager A's role but change the tenant. This accurately attributes failures to the specific authorization dimension.

## 5. Verifying Outputs and All Side Effects

Negative tests must evaluate multiple layers, not just HTTP status codes:

| Layer | Evidence to Verify |
| --- | --- |
| **Response** | Status per contract; no forbidden fields, IDs, or metadata in body, headers, or redirect URLs |
| **Database** | No unauthorized updates/deletes/grants; transactions and audits reflect expected outcomes |
| **Search/list/export** | No out-of-scope resources returned; counts/pagination do not leak forbidden record totals; no export files created with data |
| **Event/queue** | No business messages emitted or jobs enqueued leading to forbidden actions |
| **Cache** | No ALLOW entries or private data cached under wrong keys/tenants; cache hits do not escalate privileges |
| **Audit/security log** | Actor, action, resource reference, tenant, and decision=DENY are traceable; no raw tokens/secrets leaked |

For example, if `DELETE /invoices/INV-A2` returns 403 but the `invoices` row was already deleted beforehand, the test must **FAIL**. If `POST /exports` returns 403 yet a background job was enqueued to run later, the test must also FAIL. If the API returns a generic 404 but an `X-Resource-Owner` header reveals Bob, concealment still fails.

**Never treat a `"You are not authorized"` message as sole proof**. It could be returned after side effects have already occurred.

## 6. TypeScript API Integration Test Example

The example below uses a Jest or Vitest structure with a hypothetical API fixture. Functions like `seedAuthorizationFixtures`, `loginAs`, and `getInvoice` represent product test utilities; this is **illustrative code**, not runnable as-is without a matching test harness.

```typescript
describe("Negative authorization: invoice access", () => {
  let fx: AuthzFixtures;

  beforeEach(async () => {
    fx = await seedAuthorizationFixtures({
      tenants: ["A", "B"],
      users: ["alice", "bob", "managerA", "carol"],
      invoices: [
        { id: "INV-A1", tenant: "A", owner: "alice" },
        { id: "INV-A2", tenant: "A", owner: "bob" },
        { id: "INV-B1", tenant: "B", owner: "carol" }
      ]
    });
  });

  afterEach(async () => {
    await fx.cleanup();
  });

  it("allows Alice to read her own invoice (control)", async () => {
    const aliceToken = await fx.tokenFor("alice");
    const res = await fx.api
      .get("/tenants/A/invoices/INV-A1")
      .set("Authorization", "Bearer " + aliceToken);

    expect(res.status).toBe(200);
    expect(res.body.id).toBe("INV-A1");
  });

  it.each([
    ["different owner in same tenant", "A", "INV-A2"],
    ["different tenant", "B", "INV-B1"]
  ])("prevents Alice from reading %s", async (_reason, tenant, invoiceId) => {
    const aliceToken = await fx.tokenFor("alice");
    const res = await fx.api
      .get("/tenants/" + tenant + "/invoices/" + invoiceId)
      .set("Authorization", "Bearer " + aliceToken);

    // Policy chooses 404 to conceal forbidden resources.
    expect(res.status).toBe(404);
    expect(res.body).toEqual({
      error: "NOT_FOUND",
      message: "Resource not found"
    });
    expect(res.text).not.toContain("owner");

    // Fixture truly exists; test cannot pass merely due to a missing ID.
    expect(await fx.adminDb.invoiceExists(invoiceId, tenant)).toBe(true);
  });

  it("prevents Alice from editing even though she owns the invoice", async () => {
    const aliceToken = await fx.tokenFor("alice");
    const before = await fx.adminDb.getInvoice("INV-A1", "A");

    const res = await fx.api
      .patch("/tenants/A/invoices/INV-A1")
      .set("Authorization", "Bearer " + aliceToken)
      .send({ amount: 999999 });

    expect(res.status).toBe(403);
    expect(await fx.adminDb.getInvoice("INV-A1", "A"))
      .toEqual(before); // No unauthorized mutation.
    expect(await fx.outbox.countFor("INV-A1", "invoice.updated"))
      .toBe(0);          // No domain event emitted after DENY.
  });
});
```

The example above assumes **read endpoints return 404 to hide existence**, while endpoints mutating an object whose existence the caller already knows return 403 per the illustrative contract. In other products, concealment rules may differ; tests must adhere to the documented policy and approved security behavior.

### Invalid Token Tests Must Be Separate

```typescript
it.each([
  ["missing token", null],
  ["expired token", "expired-fixture-token"],
  ["wrong audience", "wrong-audience-fixture-token"],
  ["bad signature", "bad-signature-fixture-token"]
])("rejects %s at authentication step", async (_case, token) => {
  const req = api.get("/tenants/A/invoices/INV-A1");
  if (token) req.set("Authorization", "Bearer " + token);
  const res = await req;
  expect(res.status).toBe(401);
  expect(res.body).not.toHaveProperty("amount");
});
```

In real tests, placeholder strings like `"expired-fixture-token"` must be replaced with test credentials matching each condition: for instance, a token with a **valid signature that has expired** is needed to exercise the expiration branch; an arbitrary string might only hit the malformed-token branch. Ensure your test harness generates the exact token type under test.

## 7. Negative Tests for BOLA/IDOR and Tenant Isolation

**BOLA/IDOR** happens when the server knows who the user is but fails to verify sufficient permissions on the **exact target object**. Simple ID-swapping patterns catch these flaws:

1. Log in as Alice and verify she can read Alice's `INV-A1`.
2. Keep the same token, change the ID to Bob's `INV-A2` in the same tenant.
3. Keep the same token, change the ID to Carol's `INV-B1` in another tenant.
4. For every DENY request, verify no forbidden fields or metadata appear.
5. Repeat across all endpoints touching the same data: detail, list/search, attachments, history, export, mutations, jobs.

Pay attention to variants outside URL paths: `invoiceId` in request bodies, GraphQL variables, gRPC messages, query parameters, composite IDs, or nested paths like `/users/{userId}/invoices/{invoiceId}`.

### Testing the Query and Repository Layers Directly

Even when a controller calls authorization middleware, the data layer might forget the tenant predicate:

```sql
-- RISKY if controller allows IDs outside the tenant:
SELECT * FROM invoices WHERE id = $1;

-- One defense: enforce trusted tenant binding directly in the query.
SELECT id, tenant_id, owner_id, amount
FROM invoices
WHERE id = $1 AND tenant_id = $2;
```

Tests should prove that the repository/service never returns tenant B records when invoked under tenant A context, even when bypassing the gateway and calling internal endpoints directly. For `read:own` permissions, also enforce owner/ACL checks from authoritative sources—either directly in queries/RLS or by evaluating policies on trusted resource records before returning them.

Never trust a client-supplied `tenantId` header as the final authority; enforcement must use verified tenants and valid memberships.

## 8. Broken Function Level Authorization and Privileged Actions

A user may be allowed to read a resource yet forbidden from **updating**, **deleting**, **exporting**, **changing owners**, **assigning roles**, or **approving requests**. Negative tests must isolate each action, never allowing a "read" path to implicitly grant "write".

| Scenario | Test Vector | What Must Be Blocked |
| --- | --- | --- |
| Viewer calls admin API | `POST /roles/assign` | Must not assign unauthorized roles |
| Owner with only `invoice:read:own` | `PATCH /invoices/{id}` | Must not modify amount/status |
| User allowed to read one invoice | `POST /exports` with `all=true` | Must not export entire tenant dataset |
| Tenant A manager tries modifying tenant B user | `PATCH /tenants/B/users/{id}` | Must not alter tenant B permissions/accounts |
| User edits `ownerId` in body | `PUT /documents/{id}` | Must not hijack resource ownership via mass assignment |
| User without impersonation rights | `POST /sessions/impersonate` | Must not mint forged delegations/sessions |
| User lacking `invoice:delete` | `DELETE /invoices/{id}` | Must not delete or emit deletion events |

Invoke APIs directly in tests using real user credentials; **hiding a button in the UI is not an authorization control**. Test alternate HTTP methods, internal endpoints, batch operations, and asynchronous processing paths when they perform the same action.

## 9. Field-Level Authorization and Information Leakage

Sometimes a user can read a **resource**, but cannot view every **field**. For example, Alice may see an invoice ID and total amount, but not a bank account number or sensitive tax ID.

Negative tests should verify:

- Detail APIs omit sensitive fields from JSON and nested objects.
- Query parameters (`?fields=bankAccount`), GraphQL selections, or gRPC projections cannot bypass field restrictions.
- List, search, export, file download, log, and cache APIs omit fields the caller cannot view.
- `totalCount`, pagination, error messages, and `ETag`/headers do not inadvertently reveal the existence of hidden resources.
- A DENY case reveals no difference between a **non-existent** resource and an **existing but forbidden** resource, if the policy mandates concealment via 404.

Response check example:

```typescript
const res = await asUser("alice").get("/tenants/A/invoices/INV-A1");
expect(res.status).toBe(200);
expect(res.body).toMatchObject({ id: "INV-A1" });
expect(res.body).not.toHaveProperty("bankAccount");
expect(res.body.customer ?? {}).not.toHaveProperty("taxId");
```

A resource returning `200` does not mean every field is ALLOW. Field-level tests must include positive cases for fully privileged users; otherwise an API that unconditionally strips fields could pass negative tests while breaking legitimate functionality.

## 10. Negative Authorization for ABAC, Delegation, and Dynamic Context

Roles are not the only dimension. With ABAC, decisions may depend on:

| Attribute | Minimal Test Pair | Expected |
| --- | --- | --- |
| **Membership state** | Active → suspended/removed | Requests after update receive DENY |
| **Ownership/ACL** | Alice is owner → Bob becomes owner | Alice's previous ALLOW expires |
| **Classification** | Public/internal → restricted | Standard read permissions cannot view restricted items |
| **Tenant context** | Tenant A → tenant B | Role scoped to A cannot be used in B |
| **Purpose/approval** | Valid ticket → expired ticket | DENY operations requiring approval |
| **Time window** | Within allowed hours → outside window | DENY when policy window expires |
| **Device/risk state** | Compliant device → non-compliant | Cached ALLOW decisions are not reused |
| **Delegation** | Valid on-behalf-of → wrong-audience/expired token | DENY even if caller service authenticates |

**Hold other attributes constant** to pinpoint the exact factor causing DENY. For time, inject a fake clock or clock dependency in tests; avoid tests that flake depending on the wall clock when run. For risk attributes or device posture, use controllable fixture sources rather than unstable network environments.

### When the Caller Is a Service or Worker

An important test: Report Service holds `invoice:read` as a workload, while effective user Alice only holds `read:own`. Report Service requests Bob's `INV-A2`:

```text
caller_service = report-service    // valid service credential
effective_user = alice             // valid user delegation
action = invoice:read
resource = INV-A2 (owner=bob, tenant=A)
expected = DENY
```

If the system checks only the workload's scopes and returns data, that is a *confused deputy* bug. Negative tests must check **both layers of permissions**: the calling service's permissions and the user's permissions on the resource. For jobs executing after a role/membership revocation, the policy must specify whether execution continues or re-evaluates at execution time; test against that defined point.

## 11. Caches, Tokens, and Recently Revoked Permissions

Authorization decisions may be cached for performance. A request for which Alice previously received ALLOW must not keep receiving ALLOW simply because a cache key omits tenant/owner/action/policy revision.

Example timeline:

```text
10:00 Alice has invoice:read:own on INV-A1 → ALLOW (warm cache).
10:01 Admin revokes Alice's role; IAM revision increments from 41 to 42.
10:02 Alice calls the endpoint again with an unexpired access token.
      Server must decide according to the designed revocation guarantee.
      If permission is gone and SLA has elapsed → DENY.
```

Negative tests must measure the **window of stale privilege retention**, not just test after manually flushing the entire cache. Required cases:

1. Role/membership revoked while token remains unexpired.
2. Resource changes owner/ACL while a cached decision still holds ALLOW.
3. Same resource ID across two different tenants.
4. `read` is ALLOW while `export` is DENY.
5. Expired impersonation session.
6. Policy/PIP cache unavailable and system must fail closed.

Distinguish **authentication revocation** from **authorization revocation**. Logging out or revoking a session may lead to 401; removing a permission typically leads to DENY/403 or 404 while the session remains valid. A test expecting only 401 after role removal can miss an application failing to update permissions for an already signed-in user.

## 12. Combining Unit, Integration, End-to-End, and Property-Based Tests

Different layers serve different goals:

| Layer | What It Tests | Limitations |
| --- | --- | --- |
| **Policy unit test** | RBAC/ABAC rules return correct ALLOW/DENY for deterministic inputs | Does not detect bypasses in controllers or repositories |
| **API integration test** | Middleware, PEP, data queries, responses, side effects running together | May miss gateways or message consumers |
| **End-to-end test** | User/service flows, tenants, permissions, sessions, caches in near-real deployment | Slower, harder to set up every boundary condition |
| **Property-based / metamorphic test** | Invariants like "switching to another tenant cannot grant more permissions" per policy | Must avoid wrong invariant assumptions when rules have exceptions |
| **Security regression test** | Each past vulnerability gets a reproducible test preventing recurrence | Protects only against modeled variants |

### Examples of Invariants and Transformations

For the illustrative `invoice:read:own` policy:

- If a user lacks `read:any` and ownership changes from Alice to Bob, Alice's request **can no longer ALLOW**.
- Removing a permission without adding new grants **must never increase privileges**, assuming all other attributes/policies remain constant.
- Changing a resource's tenant when the subject has no membership in the new tenant **cannot produce ALLOW**.
- An `ALLOW` for `read` **must never imply** `ALLOW` for `update` or `export`.
- Repeating a request with the same subject/action/resource but an expired delegation **cannot ALLOW** if policy requires valid delegation.

Invariants are **statements specific to a given policy**, not universal laws for all policies. If a rule allows an admin `read:any` or cross-tenant support with approval, inputs must reflect those exceptions; otherwise tests will produce false positives.

### Do Not Let Tests Mirror the Implementation

The following test is weak:

```typescript
// AVOID: deriving expected directly from the function under test.
const actual = await policy.canRead(user, invoice);
const expected = await policy.canRead(user, invoice);
expect(actual).toEqual(expected);
```

Oracles must come from an **independent decision table**, approved business cases, and fixed fixtures. When a policy changes intentionally, update documentation, tests, and code in the same review cycle; never blindly adjust expectations just to keep tests green.

## 13. Testing Alternate Execution Paths and Concurrency

A policy might be enforced in a REST controller yet missing elsewhere. When resources are accessed from multiple entry points, test:

- **GraphQL:** swapping IDs in variables, nested resolvers, field selections, mutations, batching; prevent resolvers from returning cross-tenant objects.
- **gRPC:** calling service methods directly, without relying on REST gateway checks.
- **Search/list:** apply tenant, owner, and ACL filters before counting/pagination to prevent metadata leaks.
- **Bulk/export/download:** filter each item by permission, ensure files contain no forbidden data, and scope/TTL-bound download URLs properly.
- **Message consumer/background job:** caller service identity, source event, delegated subject, permission state at execution time.
- **WebSocket/subscription:** check subscription permissions and per-stream event permissions; close/deny when scopes are revoked per policy.
- **Repository/DB:** enforce tenant and row-level filters regardless of which path accesses data.

For write operations, test **TOCTOU** (time-of-check to time-of-use). If a user is authorized at check time but loses a role or ownership before commit, the system needs transactions, locking, revision checks, or conditional writes to satisfy policy. Concurrency tests should coordinate two flows using controlled barriers/test hooks and assert final state; do not rely on lucky timing runs.

## 14. Auditing DENY Results and Diagnosing Test Failures

To investigate failing tests, security logs may contain:

```json
{
  "event_type": "authorization.decision",
  "request_id": "req-test-142",
  "actor": { "kind": "user", "id": "alice" },
  "effective_subject": { "kind": "user", "id": "alice" },
  "action": "invoice:read",
  "resource": { "type": "invoice", "requested_id": "INV-A2" },
  "tenant_id": "A",
  "decision": "DENY",
  "reason_code": "OBJECT_PERMISSION_DENIED",
  "policy_version": "invoice-policy-v7",
  "enforcement_point": "invoice-service"
}
```

This information belongs to **access-controlled internal logs**. Public APIs need not disclose resource existence or specific reason codes; never log raw tokens, cookies, secrets, or unnecessary customer data.

A failing negative test may indicate:

| Symptom | Possibilities to Investigate |
| --- | --- |
| Expected DENY but got 200 with data | Policy bypass or incorrect subject/tenant/resource check |
| Got 403 yet DB changed | Permission check executed after side effects or missing transaction |
| Got 404 yet fixture didn't exist | False-positive test; broken seeding/lookup |
| Got 500 where DENY was expected | Implementation crash; proper denial not proven |
| Flaky results after role revocation | Cache/invalidation race, replica lag, or non-isolated fixtures |
| Passes via UI yet fails on direct API call | Authorization implemented only in the UI |
| Logs missing actor or policy version | Hard to prove PEP enforcement and establish accountability |

**When an authorization flaw is found:** create a minimal reproduction test, identify the missing dimension (actor, action, resource, tenant, context), fix enforcement at the service and query layers, and keep the test as a regression check. Never merely add UI conditions to hide a vulnerable endpoint.

## 15. Pre-Acceptance Checklist for Negative Authorization Suites

1. Is there an independent **policy oracle**, with DENY tests violating only the intended authorization condition?
2. Are there at least two users in the same tenant, two tenants, real resources, and ALLOW control cases?
3. Does every sensitive action (read/update/delete/export/role/impersonation) have dedicated authorization tests?
4. Are object-level, field-level, BOLA, cross-tenant, and list/search/bulk paths tested?
5. Are service-to-service, on-behalf-of, worker, session/token, and permission revocation cases tested?
6. Are DB state, events/outbox, export files, and side effects verified on DENY?
7. Is `401/403/404` behavior consistent with the contract without leaking hidden resources?
8. Are cache/revisions, fail-closed handling, and revocation latency guarantees tested?
9. Do tests run on isolated, deterministic fixtures without overly broad admin privileges or production dependencies?
10. Does the suite run in CI and get updated alongside policies whenever rules or schemas change?

## 16. Applied Exercise

A SaaS platform has tenants A/B; Minh is a member of tenant A with `document:read:own`, Lan has `document:read:any` in tenant B, and `export-service` is allowed to call the documents API. Project `A-P1` contains Minh's document `DOC-1` and someone else's document `DOC-2`; tenant B has document `DOC-3`. The policy forbids exporting if the user lacks `document:export`. When a user is removed from a project, permissions must update within the defined revocation SLA.

Complete the following:

1. Build a matrix with **at least 10 DENY cases** covering owner, tenant, action, role, project membership, restricted fields, service delegation, tokens, and stale caches; add two ALLOW control cases.
2. For Minh's `GET /documents/DOC-2`, describe how to verify the fixture exists and how to assert a concealing 404 response that leaks no fields/owner.
3. For `POST /exports` with `all=true`, list the side effects that must **not** occur when Minh lacks export permission.
4. For an export job started before Minh's permissions are revoked, define when the worker must re-verify the effective user and tenant.
5. Write a Jest/Vitest-style integration test verifying both the decision and DB state; include at least one test for a service caller with valid scope whose user delegation lacks permission.
6. Explain how to construct tests independent of accidental warm/cold cache states and how to verify revisions after permission revocation.

**Takeaway:** Negative authorization testing is valuable when it intentionally constructs requests that are **valid in syntax and identity yet invalid in permissions**, then proves the server **grants no access, leaks no data, and performs no unauthorized changes**. To catch real bugs, use an independent policy as your oracle, verify full **subject–action–resource–context**, cover tenants/objects/fields/functions, and inspect APIs, data stores, caches, jobs, and audit logs.

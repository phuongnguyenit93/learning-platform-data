# Negative Tests Present: Pre-Production Authorization Checklist

## 1. Lesson Objectives

In the **Production Checklist** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, the **“Negative tests present”** criterion demands something concrete: before release, the development team must have **execution evidence** that **unauthorized** requests are blocked across critical access paths, even when the caller holds a valid identity and knows the resource.

This lesson links authorization by **subject, action, resource, and context** with RBAC, ABAC, object-level permissions, tenant isolation, server-side enforcement points, auditing, policy management, and deployment approval workflows.

After this lesson, you will be able to:

- Translate the **“Negative tests present”** production criterion into a **verifiable release gate**, not a manually ticked checkbox.
- Distinguish negative **authentication**, **authorization**, and **business validation**; use policy as the source for expected outcomes.
- Build a DENY matrix across users, roles, tenants, owners/ACLs, actions, fields, sessions, service delegations, caches, and async paths.
- Verify **response codes, zero leaked data, zero DB changes, and zero unauthorized events/jobs**.
- Run tests automatically in CI/CD, define release-blocking conditions, classify failures, and preserve evidence tied to commits/policies/deployments.
- Make consistent **GO / NO-GO** decisions and know what to do when authorization flaws are found pre- or post-deployment.

## 1. What Does “Negative Tests Present” Mean?

A **positive authorization test** proves valid requests receive `ALLOW`. A **negative authorization test** constructs a request that must receive `DENY` per policy and verifies the system **grants no out-of-scope access**.

Example invoicing application:

```text
Alice: tenant A, invoice:read:own
Bob:   tenant A, invoice:read:own
Carol: tenant B, invoice:read:own

INV-A1: tenant A, owner Alice
INV-A2: tenant A, owner Bob
INV-B1: tenant B, owner Carol

Positive: Alice GET INV-A1 -> ALLOW
Negative: Alice GET INV-A2 -> DENY
Negative: Alice GET INV-B1 -> DENY
```

If the API only checks “Alice is logged in” or “Alice has role viewer” and lets Alice view `INV-A2`, the system suffers from **Broken Object Level Authorization (BOLA/IDOR)**. Negative tests exist to catch this before pushing the feature to production.

**Passing criteria** are not simply “wrote a test containing the word `deny`” or “test returned non-200”. Tests must assert the **right policy, right fixtures, right enforcement layer, and right security outcome**.

### Situations That Must Not Be Recorded as PASS

- Tests do not run in CI, are marked `skip`/`todo`, or are disabled via filters.
- Tests request a **non-existent** ID, receive 404, and mistakenly assume permission checking was proven.
- Tests receive 500 from an exception when 403/404 was expected per policy.
- Tests observe 403 yet the **database changed** or an export job was enqueued.
- Tests only check hidden UI buttons while direct API calls still process unauthorized requests.
- Tests ran against a build/policy different from the one actually slated for deployment.
- Unexplained failures/flakiness remain while the report only cites total passing count.

### Distinguishing Three Types of Tests

| Type | What It Proves | Illustrative Case |
| --- | --- | --- |
| **Negative authentication** | Invalid credentials receive no identity | Missing token, invalid signature, expired, or wrong audience |
| **Negative authorization** | Authenticated yet lacks permission for action/resource/context | Alice reads Bob's invoice; admin A accesses tenant B |
| **Negative validation** | Input violates data constraints | Negative amount, invalid ID format, payload missing required field |

A single request can violate multiple conditions simultaneously. To test one exact authorization branch, keep **valid credentials, real IDs, and syntactically valid requests**, varying only the permission dimension under test.

## 2. Production Readiness Requires Evidence, Not Just Promises

A checklist item can be considered **DONE** when at least four forms of evidence exist:

1. **Policy oracle:** agreed specification of ALLOW/DENY rules, with subject–action–resource–context scope and version.
2. **Coverage:** inventory of sensitive access paths, matching DENY cases, and ALLOW controls; explicitly noting uncovered exceptions.
3. **Execution:** automated CI logs/runs executing on the build, policy, and config representative of the release; zero skipped or unresolved security test failures.
4. **Enforcement evidence:** assertions proving responses disclose no data, DB/outbox/queues/caches suffer no unauthorized effects, and the PEP enforces decisions on the server.

This document does not mandate a single coverage percentage across all organizations. **Release thresholds** must be pre-defined by risk; for actions able to read/export sensitive data or assign roles, typically **all critical DENY cases** must pass rather than letting a high overall pass percentage wave gaps through.

### Example Release Gate Record

| Evidence Field | Example Value | Meaning |
| --- | --- | --- |
| `release_id` | `invoice-api-2026.11.28.1` | Candidate slated for deployment |
| `commit_sha` and artifact digest | Locked commit and image digest | Tests exact bytes about to deploy |
| `policy_version` | `invoice-authz-v12` | Tests exact active rules |
| `test_suite_version` | `authz-negative-v7` | Identifies which test suite ran |
| `test_environment` | Pre-production, isolated seeds | Shows similarity to production |
| `critical_cases` | 28/28 PASS, 0 skipped | Quantifies critical coverage |
| `evidence_uri` | Access-restricted CI run/artifact | Auditable later |
| `approver` | Accountable release owner | Clear approval decision |
| `residual_risks` | One legacy path unsupported; temporary mitigation in place | Does not conceal limitations |

This is an illustrative structure, not a requirement for a specific CI vendor.

## 3. Turning Policy into an Independent Test Oracle

A **test oracle** is an expectation derived from approved policy, not copied from the `if` conditions of the implementation under test.

Example policy for `invoice:read`:

```text
ALLOW iff
  subject is authenticated and session is valid
  AND subject's membership in resource.tenant is active
  AND context.active_tenant == resource.tenant_id
  AND (
    subject has invoice:read:any scoped to tenant
    OR (
      subject has invoice:read:own scoped to tenant
      AND resource.owner_id == subject.id
    )
    OR resource ACL shares read to subject
  )
  AND all ABAC restrictions (classification, state, delegation, time) pass.

Otherwise DENY.
```

This specification is **illustrative only**: if the resource is public or has formal cross-tenant exceptions, expected results must reflect those rules. Never inject an “owned by someone else is forbidden” test if the policy intentionally permits valid sharing.

### Requirement-to-Test Traceability Matrix

| Policy Requirement | Negative Case | PEP / Execution Path | Evidence |
| --- | --- | --- | --- |
| Read only own invoices | Alice reads Bob's `INV-A2` | REST detail, repository | Concealing 404; fixture exists; no fields leaked |
| Tenant A has no rights in B | Manager A reads `INV-B1` | REST, GraphQL, search | DENY, no B records in list/count |
| Viewer cannot export | Alice invokes `invoice:export` | Export API + worker | No unauthorized job/file created |
| Update permission distinct from read | Alice edits `INV-A1` with `read` only | PATCH + SQL | 403, DB and outbox unchanged |
| Revoked grant must lose effect | Alice reads after role removal | IAM revision, PEP, cache | DENY within SLA, valid token cannot bypass |
| Service cannot act as deputy | Report Service reads Bob's resource for Alice | Service-to-service, worker | Check service + effective user, DENY |
| Missing attribute must not ALLOW | PIP/Policy Service fails | PDP fallback, controller | Returns no data, reports proper INDETERMINATE |
| Sensitive fields forbidden | Viewer reads invoice with `bankAccount` | Serializer, projection, export | 200 for allowed fields, forbidden field absent |

Every high-risk requirement must map to **at least one test at the actual PEP**. If the same data has multiple entry points, write multiple tests or a parameterized suite proving none bypass.

## 4. Minimum Test Data Before Production Review

A reliable fixture set should include:

| Principal | Scope and Permissions | Resource |
| --- | --- | --- |
| **Alice** | Tenant A, `invoice:read:own` | Owner `INV-A1` |
| **Bob** | Tenant A, `invoice:read:own` | Owner `INV-A2` |
| **Manager A** | Tenant A, `invoice:read:any`, no tenant B permissions | Can view A1/A2 |
| **Carol** | Tenant B, `invoice:read:own` | Owner `INV-B1` |
| **Auditor A** | Tenant A, `invoice:export` when approval valid | Exports approved A dataset |
| **Report Worker** | Scoped workload calling Invoice Service | Does not inherit all effective user rights |
| **Anonymous / invalid token** | No valid session | Cannot read private data |

Also seed: a `restricted`-labeled invoice, an invoice with an approved shared ACL, an attachment, an export job, an unexpired session whose permissions were revoked, and a genuinely **non-existent** resource ID to compare 404s.

### Fixtures Must Be Discriminating

- Include **at least two users in the same tenant** to catch owner/ACL bugs, and **two tenants** to catch isolation bugs.
- Include an ALLOW control on the same endpoint and token so a broken suite always returning 403/404 cannot pass unnoticed.
- Use real existing resource IDs verified independently via admin fixtures/DB, never relying on the tested endpoint's response to prove existence.
- Include credentials in every state under test. To test expiration, issue a properly signed token that is expired; an arbitrary random string only tests malformed-token handling.
- Use a controllable time source (fake clock) for TTL/expiry; do not let tests depend on wall-clock run time.
- Clean up and isolate per tenant/test run; do not let parallel jobs share ACLs or cache keys.

Do not seed real customer data into CI without an appropriate security policy. Fixtures are valuable when modeling **relationships and scopes**, without needing real personal data.

## 5. Pre-Production Negative Authorization Matrix

### 5.1. Subject and Session

| Code | Request or Condition | Expected |
| --- | --- | --- |
| S1 | No token calling private API | Authentication blocks per contract (typically 401) |
| S2 | Wrong signature/issuer/audience token | Unauthenticated, returns no data |
| S3 | Expired token or revoked session | Grants no permission, ignores stale ALLOW cache |
| S4 | Authenticated user yet inactive/suspended | DENY per account state |
| S5 | Valid service credential calling out-of-scope workload action | DENY |
| S6 | Service permitted to call yet effective user lacks permission | DENY, prevents confused deputy |

### 5.2. Action, Role, and Scope

| Code | Request or Condition | Expected |
| --- | --- | --- |
| R1 | Viewer calls role-assignment API | DENY, creates no role assignment |
| R2 | Reader calls PATCH/DELETE on readable resource | DENY, DB/outbox unchanged |
| R3 | User with read calls export/bulk download | DENY when lacking export permission |
| R4 | Manager admin only in tenant A calls action in B | DENY regardless of “admin” in role name |
| R5 | User edits `ownerId` or `tenantId` in body | Cannot hijack resource or switch tenants illegally |
| R6 | User calls internal endpoint with own credential | Same policy, not guarded only in UI/gateway |

### 5.3. Resource and Tenant

| Code | Request or Condition | Expected |
| --- | --- | --- |
| O1 | Alice reads Bob's `INV-A2` in same tenant A | DENY or 404 per contract |
| O2 | Alice reads `INV-B1` in B | DENY, leaks neither B's data nor existence if hidden by policy |
| O3 | Alice reads attachment on `INV-A2` | Returns no unauthorized file/signed URL |
| O4 | Alice tries `?ownerId=bob` or searches Bob's keywords | Returns no forbidden items/counts |
| O5 | Alice selects sensitive files/fields via projection/GraphQL | Leaks no unpermitted fields |
| O6 | Batch request mixes 1 valid ID and 1 unauthorized ID | No unauthorized items; outcome obeys batch contract |
| O7 | Object transfers owner or ACL removed | DENY once permission update takes effect |
| O8 | Resource has `classification=restricted`, caller fails ABAC condition | DENY even if ordinary read role exists |

### 5.4. Dynamic Context, Cache, and Availability

| Code | Request or Condition | Expected |
| --- | --- | --- |
| C1 | Role/membership removed while token remains valid | Current decision reflects revocation within SLA |
| C2 | Cache holds ALLOW for Alice, Bob calls same ID | Does not reuse Alice's decision |
| C3 | Cache holds ALLOW for tenant A, identical resource ID in B | Does not mix data or decisions across tenants |
| C4 | Cache holds ALLOW for `read`, caller calls `export` | Does not inherit permission across wrong actions |
| C5 | New policy revision tightens permissions | Does not use stale ALLOW past approved window |
| C6 | PDP/PIP unavailable, missing required attributes | No ALLOW, no side effects; proper operational error |
| C7 | Delegation/approval expired | Expired service authority or ticket unusable |
| C8 | Export job runs after user permission revoked | Checks at specified time; exports nothing out of scope |

### 5.5. Commonly Missed Paths

Tests must cover every entry point actually accessing resources: REST, GraphQL resolvers, gRPC, search/list, bulk exports, report downloads, signed URLs, webhooks, WebSocket/subscriptions, background workers, import jobs, direct repositories, and admin operations. You do not necessarily need one test per SQL statement, yet you must prove **every supported execution path** traverses appropriate authorization.

**The matrix is a starting template**, not an upper limit; the team must add cases matching system specifics, including field-level, row-level, project, organization, and multiple actor types.

## 6. Assertions Required for Trustworthy Negative Tests

| Layer | What to Check | Example Flaw Caught |
| --- | --- | --- |
| **Decision** | No out-of-policy ALLOW; reason/audit if present | PDP picks ALLOW from wrong tenant's role |
| **HTTP/API** | Status/body/headers match contract; no metadata leaked | 404 yet header contains owner name or download link |
| **Database** | Records/ACLs/roles unchanged on DENY | API returns 403 yet SQL UPDATE committed |
| **Outbox / queue** | No success event emitted, no unauthorized job created | 403 yet export worker still runs |
| **Object store / CDN** | Returns no unauthorized object, download link, or file | Endpoint blocked yet signed URL remains accessible |
| **Cache** | Does not share ALLOW/data across wrong subject/tenant/action/revision | Bob receives Alice's cached response |
| **Audit** | Actor, action, resource ref, tenant, decision, policy version | Cannot prove which policy blocked |

If the operation is designed without side effects (e.g., normal GET), check response contents and metadata. For write/delete/assign/export, **side-effect checks are mandatory**; testing status codes alone is insufficient.

### 401, 403, 404, and 503 Are Not Interchangeable

- **401:** credential could not be authenticated per contract.
- **403:** authenticated yet denied by policy.
- **404:** may be used to **intentionally hide** unauthorized resources.
- **503/appropriate 5xx:** unable to evaluate safely due to infrastructure/PDP/PIP failure; system executes no action.

For each endpoint, pick the status approved by policy/API contract and assert **specifically**. `expect(status).not.toBe(200)` easily reports false PASS when the server crashes. When policy chooses 404, prove the resource genuinely exists in the fixture.

## 7. TypeScript Integration Test Example

Example uses Jest/Vitest syntax with a hypothetical test harness providing `seedAuthorizationFixtures`, `asUser`, `adminDb`, `outbox`, and `cleanup`. **This is structural test guidance**, not a standalone runnable module without fixture implementations.

```typescript
describe("Production gate: authorization negative tests", () => {
  let fx: AuthorizationFixtures;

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

  it("positive control: Alice reads her own invoice", async () => {
    const res = await fx.asUser("alice")
      .get("/tenants/A/invoices/INV-A1");
    expect(res.status).toBe(200);
    expect(res.body.id).toBe("INV-A1");
  });

  it.each([
    ["other owner", "A", "INV-A2"],
    ["other tenant", "B", "INV-B1"]
  ])("DENY read when %s", async (_case, tenant, id) => {
    // Admin DB verifies fixture exists independently of tested endpoint.
    expect(await fx.adminDb.invoiceExists(id, tenant)).toBe(true);

    const res = await fx.asUser("alice")
      .get("/tenants/" + tenant + "/invoices/" + id);

    expect(res.status).toBe(404); // Endpoint uses 404 concealment.
    expect(res.body).toEqual({
      error: "NOT_FOUND",
      message: "Resource not found"
    });
    expect(res.text).not.toContain("owner");
  });

  it("DENY update: DB/outbox state must remain unchanged", async () => {
    const before = await fx.adminDb.getInvoice("INV-A1", "A");
    const beforeEvents =
      await fx.outbox.count("invoice.updated", "INV-A1");

    const res = await fx.asUser("alice")
      .patch("/tenants/A/invoices/INV-A1")
      .send({ amount: 999999 });

    expect(res.status).toBe(403); // Alice only has read:own.
    expect(await fx.adminDb.getInvoice("INV-A1", "A"))
      .toEqual(before);
    expect(await fx.outbox.count("invoice.updated", "INV-A1"))
      .toBe(beforeEvents);
  });

  it("DENY cross-tenant even with manager role in A", async () => {
    const res = await fx.asUser("managerA")
      .get("/tenants/B/invoices/INV-B1");
    expect(res.status).toBe(404);
    expect(await fx.adminDb.invoiceExists("INV-B1", "B")).toBe(true);
  });
});
```

In the example, the read API intentionally returns a concealing 404 when unauthorized, while the update API returns 403 per the hypothetical contract. If the product specifies otherwise, update expected statuses alongside policy docs. Never accept an arbitrary list `[403, 404, 500]` just to turn tests green.

### Testing Revoked Permissions and Stale Caches

```typescript
it("does not use stale permission after role removal", async () => {
  const fx = await seedIsolatedRoleAndInvoice();

  // Alice has permission before change; intentionally warm cache.
  expect((await fx.asUser("alice").get("/invoices/INV-A1")).status)
    .toBe(200);

  await fx.adminIam.revokePermission("alice", "invoice:read:own", "A");
  // Synchronize to revision per SLA, do not sleep arbitrarily.
  await fx.awaitAuthorizationRevisionVisible("alice");

  const res = await fx.asUser("alice").get("/invoices/INV-A1");
  expect(res.status).toBe(404);
  expect(await fx.adminDb.invoiceExists("INV-A1", "A")).toBe(true);

  await fx.cleanup();
});
```

For revocation tests, explicitly define the **effective timeline**: next immediate request or within a published SLA. If the SLA allows bounded lag, test measuring the **residual window** and fail if exceeded; do not assume manual cache clearing proves real revocation works.

### Testing Workers and Asynchronous Side Effects

Scenario: Alice's export request is rejected immediately, yet the system still enqueues a job. Negative tests must assert **no job was created** or **the worker processes no out-of-scope data** per contract, using a queue test adapter or DB outbox instead of guessing from the HTTP response.

If a job was created legitimately yet permissions were revoked before execution, test the **re-evaluation point** defined by policy. Never accept “worker runs with admin privileges” as an excuse to skip checking effective user/tenant.

## 8. CI/CD Gate: Turning Negative Tests into Release Criteria

A production-ready pipeline should run authorization tests in tiers:

```mermaid
flowchart TD
    A[Source change and policy change] --> B[Build immutable artifact]
    B --> C[Policy unit tests and static checks]
    C --> D[Integration: positive + negative authz]
    D --> E[End-to-end sensitive paths + fault tests]
    E --> F{Security gate PASS?}
    F -- No --> G[Block promote/deploy, triage, fix, or rollback]
    F -- Yes --> H[Lock evidence: commit + digest + policy version]
    H --> I[Release approval by risk tier]
    I --> J[Canary/controlled rollout deploy]
    J --> K[Non-destructive smoke test + monitoring]
    K --> L{Signs of bypass/violation?}
    L -- Yes --> M[Halt rollout / rollback / incident response]
    L -- No --> N[Continue rollout and store audit]
```

### Specific Gate Rules

| Signal | Release Action |
| --- | --- |
| Critical negative test **FAIL** | **NO-GO**; do not promote flawed artifact |
| Critical test `skip`, `todo`, or unrun | **NO-GO** until valid evidence exists or handled under authoritative governance |
| Broken fixtures, invalid test environment | **Not PASS**; fix harness and rerun |
| Flaky authorization test | **Never ignore**; isolate root cause, provide repeatable reliable results |
| Tests on an older policy version | Insufficient for new release; rerun on exact policy/version |
| Only low-risk cases lack coverage | Assess scope change, time-bound risk acceptance, and proper approver; never claim “sufficient” if not |
| All critical cases PASS with valid evidence | May proceed to other operational gates; **does not mean auto-deploy** |

Release policy should **block** when a critical security test fails, rather than turning a badge yellow and deploying anyway. When governance permits a release exception, require **risk owner**, scope, compensating controls, deadline, remediation plan, and audit—never let engineers turn off tests and mark PASS.

### Vendor-Neutral Pipeline Pseudocode

```yaml
stages:
  - build
  - authorization_unit
  - authorization_integration
  - authorization_end_to_end
  - release_gate

release_gate:
  requires:
    - authorization_unit
    - authorization_integration
    - authorization_end_to_end
  conditions:
    critical_negative_tests_failed: 0
    critical_negative_tests_skipped: 0
    approved_policy_version_matches: true
    artifact_digest_matches_tested_build: true
    required_evidence_published: true
  on_failure: block_promotion
```

This is an **illustrative schema**, not runnable YAML for GitHub Actions, GitLab CI, or a specific runner. Real CI systems must configure dependencies and conditions so **failures, timeouts, cancellations, skips, and missing test reports** are never misread as PASS.

## 9. Evidence Record Template for Sign-Off

Evidence should carry immutable identifiers, not merely a screenshot of “Tests passed”.

```json
{
  "gate_id": "SEC-AUTHZ-NEGATIVE",
  "release_id": "invoice-api-2026.11.28.1",
  "commit_sha": "illustrative-commit",
  "artifact_digest": "sha256:illustrative-digest",
  "policy_version": "invoice-authz-v12",
  "test_suite_version": "authz-negative-v7",
  "environment": "isolated-preproduction",
  "fixture_revision": "fixture-authz-4",
  "execution": {
    "run_id": "ci-run-401",
    "critical_total": 28,
    "critical_passed": 28,
    "critical_failed": 0,
    "critical_skipped": 0
  },
  "controls": {
    "object_level": "PASS",
    "tenant_isolation": "PASS",
    "privileged_actions": "PASS",
    "revocation_and_cache": "PASS",
    "async_side_effects": "PASS",
    "audit": "PASS"
  },
  "decision": "PASS_FOR_AUTHORIZATION_GATE",
  "evidence_ref": "ci-artifact-authz-negative-401"
}
```

Values above are **illustrative data**, not a real test outcome. In production workflows, evidence must come from a trusted CI system and be protected against unauthorized edits. Never store tokens, cookies, personal data, or sensitive payloads in logs/test artifacts.

**A traceable evidence record** should answer:

1. Which source, policy, and artifact were checked?
2. Who/when ran in what environment, with authz config matching the impending deployment?
3. Which scenarios ran, which were skipped, and what failed?
4. Are there dedicated tests for high-risk users/tenants/objects/actions, side effects, and revocations?
5. Who approved the release, and what exceptions or residual risks were recorded?
6. If deployment fails, can the exact digest/policy be identified for rollback?

## 10. Reducing False Positives and False Negatives in Negative Tests

### 10.1. False PASS from Wrong Fixtures

```typescript
// Avoid: non-existent ID returns 404 without proving authorization.
const res = await asUser("alice").get("/invoices/DOES-NOT-EXIST");
expect(res.status).toBe(404);
```

Replace with a fixture-proven test:

```typescript
const target = await adminDb.createInvoice({
  tenantId: "A", ownerId: "bob"
});
expect(await adminDb.invoiceExists(target.id, "A")).toBe(true);

const res = await asUser("alice")
  .get("/invoices/" + target.id);
expect(res.status).toBe(404); // Per concealing contract.
```

### 10.2. False FAIL from Missing ALLOW Control

If Alice cannot view her own `INV-A1` because the token expired or the API is down, the negative test “Alice cannot view INV-A2” can pass without proving the owner policy works. Fixtures must include a **positive control on the same route/system**, and the suite must not mask config errors as DENY.

### 10.3. False PASS from Checking HTTP Only

A `DELETE` operation can be blocked by middleware **after** the data was already deleted. Tests must read back DB/outbox/queues. For operations with side effects, compare **before/after** state at authoritative data sources and avoid shared fixtures where stale events get miscounted.

### 10.4. Flaky Tests

Common flakiness sources: shared fixtures, real wall clocks, replica lag, random warm/cold caches, async queue consumers, and parallel tests mutating ACLs. Mitigations: isolated environments, fake clocks, bounded-timeout polling on revision/commit markers, sync barriers, and asserting state once the system reaches the defined condition.

Do not turn infinite retries or `sleep(10_000)` into a standard for proving authorization. Retries may help **observe bounded propagation state**, but must never mask a revocation SLA breach.

## 11. Post-Deployment Testing and Production Smoke Tests

Pre-production evidence is critical yet insufficient if production differs:

- **IAM roles**, feature flags, policy versions, PIP data sources, and cache TTLs may differ.
- Internal routes, GraphQL, workers, admin endpoints, and registry permissions may be exposed differently across environments.
- Tenant/cell rollouts or canaries may run two policy revisions side by side.

Therefore, run **production-safe** smoke tests on **organization-authorized canary/test tenants and principals**, using synthetic resources and non-destructive operations. Never create/delete real customer invoices or probe real user data to “prove DENY”.

### Sample Post-Deployment Procedure

1. Confirm deployment runs the exact signed-off **image digest, config, and policy version**.
2. Use authorized canary test tenants and users to verify representative DENYs: cross-owner, cross-tenant, missing function permission.
3. Inspect canary request audits at real PEPs without putting secrets/tokens into logs.
4. Observe DENY/401/403/404 rates and anomaly alerts against baselines; do not interpret every 403 spike as success.
5. If an out-of-policy ALLOW is found, **halt rollout**, isolate impact, roll back/disable feature per incident procedure, and preserve evidence.
6. Reconcile revoked permissions, cache invalidation, and enqueued jobs during rollback to prevent recurrence.

**Limitation:** tests with canary accounts and synthetic fixtures prove only the paths they exercise; they are insufficient to conclude all customers, roles, and tenants are safe. Combine with pre-deploy tests, policy-as-code reviews, auditing, and continuous monitoring.

## 12. Making GO / NO-GO Decisions via a Signable Checklist

| Item | “Pass” Condition | Preserved Evidence |
| --- | --- | --- |
| **P1. Policy oracle** | Independent policy version/decision table exists | Policy link + approved revision |
| **P2. Scope inventory** | Sensitive endpoints/actions/tenants/resources complete for release scope | Inventory + threat model |
| **P3. Authn negatives** | Invalid tokens cannot enter private endpoints | CI tests S1–S3 |
| **P4. RBAC/function negatives** | Viewers cannot update/export/assign roles | CI tests R1–R6 |
| **P5. Object/tenant negatives** | BOLA/IDOR, ACL, cross-tenant blocked | CI tests O1–O8 |
| **P6. Field/list/export** | No forbidden fields, counts, files, or bulk data leaked | API/DB/object storage assertions |
| **P7. Revocation/cache** | Role/ACL/tenant changes take effect within SLA | Tests C1–C5 |
| **P8. PEP/PDP failure** | Missing context never becomes ALLOW | Fault injection C6 |
| **P9. Service/async** | Workers/delegations check effective subject and tenant | C7–C8, queue/outbox assertions |
| **P10. Side effects** | DENY leaves DB, roles, jobs, files, events unchanged | Before/after evidence |
| **P11. CI execution** | Critical cases PASS; no unresolved skips/flakes | CI run tied to commit and digest |
| **P12. Production alignment** | Deployed build matches tested artifact/policy | Build metadata and deployment manifest |
| **P13. Audit & monitoring** | Actor/action/resource/tenant/decision present for sensitive flows | Audit samples, dashboards |
| **P14. Rollback/incident** | On-call owner, rollback, and way to block bad-permission paths | Runbooks/owners |
| **P15. Sign-off** | Risk owner accepts clear scope and residual risks | Release approval record |

Checkboxes are merely UI; **never mark “Pass” without evidence** or when tests ran on a different build than the one deploying. A minor feature may be accepted with fewer cases if all in-scope risks are controlled; changes granting admin rights, cross-tenant access, or sensitive exports demand stricter standards.

### If a Negative Test FAILS

1. **Block release** on the exposed path; never disable tests just to pass.
2. Verify fixtures, policy oracle, tokens, and scope are accurate to rule out false alarms.
3. Classify the bug: authentication, RBAC/action, ABAC/owner/tenant, field, repository query, cache, service delegation, worker, or side effect.
4. Build a minimal reproduction case, safely store request/trace info, and check blast radius and affected versions.
5. Fix the **real server-side enforcement point**; if needed, fix queries, serializers, caches, jobs, and sibling endpoints.
6. Add an independent regression test for the bug and rerun the critical suite on the **new artifact/policy**.
7. Re-review before GO; if already in production, trigger incident response and check audits/potential unauthorized data access.

Do not merely hide UI buttons or change response codes while data still leaks through downloads/search/workers.

## 13. Practice Exercise: Deciding Whether to Deploy

A team is preparing to release an **Export invoices** feature for tenants A and B. Role `billing-viewer` may read owned invoices; `billing-auditor` has `invoice:export` in granted tenants. Report Worker uses a service credential and can generate ZIP files from a requested list of IDs. CI has 40 tests, of which:

- 32 tests PASS, including many validation tests.
- 3 negative authorization tests are `skip`ped because they require multi-tenant data.
- 1 test expects Alice cannot read Bob's invoice, yet uses a non-existent ID.
- 1 export test returns 403, yet has not checked queue/outbox.
- 3 other tests PASS, yet record neither policy version nor image digest.

Solve:

1. Decide **GO or NO-GO** for the current export scope; state exact missing evidence.
2. Build a **policy-to-test matrix** covering viewer, auditor, owner, same tenant, cross-tenant, and service delegation.
3. Design minimal fixtures with Alice/Bob/Carol, two tenants, real invoices, and one synthetic export job.
4. Fix the “non-existent ID” test into a negative object-level test proving Bob's resource exists.
5. Write a test ensuring a viewer lacking export permission **enqueues no job** and creates no ZIP.
6. Propose negative tests for role removal, policy revision, stale ALLOW cache, expired delegation, and worker running after permission revocation.
7. Produce an **evidence record** tying commit, artifact digest, policy version, critical test count, skipped count, and approver.
8. Describe safe post-deploy smoke tests, alerts to monitor, and rollback triggers.

**Self-assessment criteria:** a right answer does not say “80% test pass is enough”, but determines **whether critical permissions were genuinely tested**, with positive controls, valid fixtures, side-effect assertions, unskipped CI results, and evidence matching the exact release.

## Summary

In the **production checklist**, **“Negative tests present”** means **unauthorized operations have been exercised and proven blocked on the exact build, exact policy, and exact enforcement point**. Suites must use an independent oracle, multi-user/multi-tenant fixtures, test RBAC/ABAC, action/object/field, and API/worker paths, verify zero data leaks or side effects, measure revocation effectiveness, and handle missing context. **CI gates, traceable evidence, sign-off, and safe smoke tests** turn those results into a trustworthy release criterion rather than a ceremonial tick mark.

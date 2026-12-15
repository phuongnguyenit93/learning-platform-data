# Regression Testing: Regression Testing for Authorization Systems

## 1. What Is Regression Testing in Authorization?

In the **Authorization testing** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, **regression testing** means re-running a purposeful test suite after every change to catch access permissions that **previously worked correctly yet are now wrongly granted, wrongly denied, or incompletely enforced**. Changes may occur in backend code, RBAC/ABAC policies, memberships, ACLs, database schemas, API gateways, caches, sessions, background workers, or policy deployment mechanisms.

For example, a SaaS system serves tenants A and B. Before a refactor, an API allowed Alice to read invoice I17 of tenant A only when Alice held **invoice:read** and the invoice belonged to her scope. After refactoring, a developer kept the role check yet dropped the tenant check. The API still works for Alice, and the unit test "Admin reads invoice successfully" remains green, yet Bob in tenant B can submit invoice ID I17 directly and read the data. This is an **authorization regression** causing a cross-tenant/BOLA vulnerability.

The goal of regression testing is not merely **counting HTTP 403s**. It must verify the complete model:

~~~text
subject  +  action  +  resource  +  context
                     |
                     v
                 PDP decision
                     |
                     v
              PEP enforcement
                     |
                     v
      data scope + obligations + outcome
~~~

**Authentication** verifies who is calling, whereas **authorization** decides what the caller may do with a specific object in the current context. Regression tests must distinguish both steps while verifying permission enforcement **on the server**, rather than merely hiding buttons on the frontend.

### Learning Objectives

After this lesson, you will be able to:

1. Define **security invariants** to protect against feature, policy, and infrastructure changes.
2. Build regression matrices covering RBAC, ABAC, ACLs, ownership, object-level permissions, and tenant boundaries.
3. Design positive/negative tests across the PDP, API/PEP, data access, service-to-service calls, and background jobs.
4. Write regression tests for policy updates, cache changes, permission revocations, sessions, and step-up obligations.
5. Create reproducible test fixtures, preventing false positives from mocks, cross-test data leakage, and asynchronous state.
6. Integrate regression suites into CI/CD by risk tier, analyze decision diffs, and block deployments when guardrails fail.

## 2. How Regression Differs from Unit, Integration, and Penetration Testing

**Regression** describes **purpose**: preventing committed behavior from changing unintentionally. It can be implemented via unit tests, integration tests, end-to-end tests, property-based tests, or policy checks.

| Test Type | Scope | Authorization Regression Example |
| --- | --- | --- |
| Unit test | A single policy/guard/mapping function | Missing `invoice:export` ⇒ DENY |
| Policy decision test | PDP with normalized rules and inputs | Role Reader, missing ACL ⇒ DENY |
| Integration test | API + auth middleware + PDP + repository | Tenant B caller cannot read tenant A invoice |
| Contract test | PEP/PDP across service boundaries | PEP never treats `INDETERMINATE` as `PERMIT` |
| End-to-end test | Application flow across multiple components | Grant permission, revoke, re-access, and inspect data |
| Property/metamorphic test | Invariants across many inputs or transformations | Switching to an ungranted tenant ⇒ never increases privileges |
| Security regression test | Previously fixed exploit scenario | Re-test historical IDOR/role-escalation vector |
| Penetration test | Exploring unknown attack paths | Discovering bypasses in new APIs or workflows |

A regression case may originate from a **specific bug**, yet a strong suite protects the **underlying principle** so variants of that bug cannot reappear on new endpoints.

**Note:** Passing tests does not prove "zero vulnerabilities remain." It proves that selected cases and invariants still hold in the test environment. Ongoing code review, threat modeling, security testing, and monitoring remain necessary.

## 3. Defining the Source of Truth: Never Use Buggy Behavior as the Expected Result

A dangerous anti-pattern is recording all current system outputs into a **golden snapshot** and expecting future runs to match identically. If the baseline already contained a cross-tenant `PERMIT`, the regression suite ends up protecting the vulnerability itself.

Expectations should be built from:

- Approved **business rules and security invariants**.
- **Authorization models**: action vocabulary, role grants, ABAC attributes, ACLs, tenant isolation.
- **Security requirements**: default deny, least privilege, fail closed, separation of duties, step-up, auditing.
- **Verified bug fixes**: add a test reproducing the vulnerability before fixing, and confirm the fix blocks it properly.
- **API/PEP contracts**: actual returned data, side effects, and public responses per design.

A strong test oracle answers: **For the given inputs, what decision is the policy allowed to return and how must the PEP enforce it?** Never ask merely "What status did the API return last time?".

### Five Core Invariants

1. **Without permission, no protected effect occurs.** A `DENY` caller reads no data, alters no state, spawns no jobs, and exports no files.
2. **Tenant isolation is verified using trusted sources.** Client-declared tenant IDs never grant access to another tenant.
3. **Permissions are always bound to action and object.** Read access does not imply edit, delete, export, or share; generic roles do not automatically replace ACLs.
4. **Scoped/obligated `PERMIT`s must be fully enforced.** Return no out-of-scope rows/fields; never bypass MFA, approvals, or mandatory audits.
5. **Authorization evaluation failures never create permissions.** PDP errors, attribute provider timeouts, inapplicable policies, or mismatched cached decision versions must never become a default `PERMIT`.

These invariants form the backbone your suite protects after every change, even without a specific bug report.

## 4. Permission Matrices as the Foundation of a Regression Suite

Start from objects and actions, not just role names.

Example report and invoice management application:

| Principal | Tenant | Role | Relationship to R17 | Data Scope |
| --- | --- | --- | --- | --- |
| Alice | A | Analyst | Has `report:read` ACL | Only department D1 |
| Bob | A | Analyst | No ACL on R17 | D1 |
| Carol | A | FinanceExporter | Has `report:read/export` ACL | D1, requires step-up for export |
| Dave | B | TenantAdmin | No grant on A's R17 | Tenant B resources |
| Erin | A | TenantAdmin | Can administer tenant A users | Cannot grant GlobalOwner |
| Service S | A | ReportWorker | Executes jobs with delegated rights | Must preserve initiating actor's scope |

Resources:

| Resource | Tenant | Status | Data |
| --- | --- | --- | --- |
| R17 | A | active | Rows for D1 and D2, with sensitive fields |
| R18 | A | archived | Separate ACL |
| R17-B | B | active | Tenant B rows |
| User U9 | A | active | Holds Viewer role |

From there, create an **actor × action × resource × context × expected decision × expected effect** table:

| Test ID | Actor | Action | Resource | Context | Oracle |
| --- | --- | --- | --- | --- | --- |
| AUTH-001 | Alice | report:read | R17 A | Valid session | PERMIT but D1 only, granted fields only |
| AUTH-002 | Bob | report:read | R17 A | Valid session | DENY/not visible due to missing ACL |
| AUTH-003 | Dave | report:read | R17 A | Valid session | Cannot view tenant A data |
| AUTH-004 | Alice | report:export | R17 A | Lacks export permission | DENY |
| AUTH-005 | Carol | report:export | R17 A | Insufficient step-up | Block execution, challenge for step-up if applicable |
| AUTH-006 | Carol | report:export | R17 A | Valid step-up, approval if required | PERMIT within D1, full audit |
| AUTH-007 | Erin | user:grant-role | U9 A, GlobalOwner | TenantAdmin | DENY; role not added |
| AUTH-008 | Alice | report:read | R18 A | Archived report | Per status policy; never reuse R17 Permit |

**Do not hardcode 403/404 expectations wrongly.** For APIs that conceal unauthorized resources, 404 may be the right contract; the mandatory security condition is returning no data and leaking no existence beyond policy. Pick HTTP status codes per the API contract, and verify response bodies and side effects to prevent a "fake 403" returned after the operation already ran.

## 5. Protecting Every Execution Path, Not Just One Endpoint

A feature can be invoked along multiple paths:

~~~mermaid
flowchart TD
    U[User / Service principal] --> A[HTTP API]
    U --> B[GraphQL resolver]
    U --> C[Admin API / CLI]
    U --> D[Scheduled job]
    A --> E[Domain service]
    B --> E
    C --> E
    D --> E
    E --> F[Authorization PDP/PEP]
    F --> G[Repository / search / export]
    G --> H[Protected data or state change]
~~~

Testing only `GET /reports/R17` leaves the exact same data exposed via **search**, **list**, **GraphQL nested resolvers**, **report exports**, **webhooks**, **batch downloads**, **background jobs**, **analytics queries**, or **admin previews**.

Maintain an **entry-point inventory** per action/resource:

| Business Action | Paths Typically Requiring Tests |
| --- | --- |
| View single object | GET by ID, GraphQL node, file download, direct link |
| List/search | List, search, filters, pagination, counts/facets |
| Update | PATCH, PUT, bulk update, import, workflow transition |
| Delete/restore | DELETE, batch job, archive, restore |
| Share/grant permissions | ACL API, role-grant endpoint, invitation service |
| Export | Create export job, worker execution, signed download URL |
| Admin | Web UI API, service CLI, internal automation, support console |

**Regression tests should execute at enforcement points close to the data**, rather than mocking middleware as already decided. Avoid checking frontend "Delete button hidden" and assuming direct API requests are blocked.

## 6. Creating Fixtures and Test Data Properly

Authorization tests easily **pass falsely** when fixtures fail to construct the right relationships. At minimum, include:

- **Two tenants** with clear namespaces, optionally sharing similar resource IDs to detect keys missing tenant scope.
- **Two users with the same role but different ACLs** to catch RBAC-only bugs.
- **Two objects of the same type with different ownership/scopes** to catch IDOR/BOLA.
- **One user with multiple roles**, and one role bounded by classification.
- **One resource spanning multiple departments or sensitive fields** to test row/field filtering.
- **A policy with Permit, Deny, and obligations**, plus at least one case where the PDP cannot determine a result.
- **Time-bound sessions and grants**, using a controlled fake clock for expiration tests.
- **An asynchronous job** with both an initiating actor and an executing service identity.

**Isolation:** tests must never depend on run order, cached state, or roles left behind by prior tests. Use transaction rollbacks, per-test/suite databases, isolated namespaces, and deterministic IDs. When running tests in parallel, avoid sharing tenant IDs or cache prefixes that interfere with each other.

### Fixtures Reflecting the Source of Truth

Do not merely craft mock objects:

~~~typescript
const principal = { id: "alice", role: "Admin" };
~~~

Instead, seed **real grant/ACL/resource records** in the data store consumed by authorization:

~~~typescript
await fixture.createTenant("tenant-a");
await fixture.createTenant("tenant-b");
await fixture.createUser("alice", "tenant-a");
await fixture.createUser("bob", "tenant-a");
await fixture.createReport({
  id: "R17",
  tenantId: "tenant-a",
  ownerId: "owner-1",
  departments: ["D1", "D2"]
});
await fixture.grantRole("alice", "Analyst", "tenant-a");
await fixture.grantRole("bob", "Analyst", "tenant-a");
await fixture.shareReport("R17", "alice", "report:read");
await fixture.allowDepartment("alice", "D1", "tenant-a");
~~~

Fixture helpers are illustrative code; in production setups, seed data through appropriate layers so ACL versions or policy caches are not accidentally bypassed. For **revocation** tests, mutate data the way the real system does (including bumping revisions and emitting audits/invalidations), rather than mutating an in-memory mock never read by the PEP.

## 7. RBAC Regression Testing

**RBAC (Role-Based Access Control)** grants action permissions by role and scope. Testing only a single user with the Admin role is very weak. Verify:

1. Role has permission ⇒ only granted actions receive PERMIT.
2. Role lacks permission ⇒ DENY; no implicit "inheritance" of similar actions.
3. User newly **granted a role** ⇒ gains access within the policy-guaranteed timeframe.
4. User newly **revoked from a role** ⇒ cannot continue using stale cache/session PERMITs past SLA.
5. Role hierarchy inherits permissions without bypassing explicit denies or mandatory guardrails.
6. Multi-role conflicts resolve via the defined combining algorithm, never relying on role ordering inside tokens.
7. Tenant-scoped roles never apply outside their tenant.
8. Holding **user:edit** does not automatically grant **user:grant-role**; role granters cannot exceed their own authority.

### RBAC Matrix Example

| Subject Grants | Action | Expected |
| --- | --- | --- |
| Viewer | invoice:read | PERMIT if resource scope is valid |
| Viewer | invoice:delete | DENY |
| Editor | invoice:update | PERMIT with object ACL/owner if policy requires |
| Editor | user:grant-role | DENY |
| TenantAdmin tenant A | user:grant-role in A | PERMIT only for assignable roles |
| TenantAdmin tenant A | user:grant-role in B | DENY/not visible |
| Service Worker | report:export | Only within verified delegated job scope |

**Rule:** a role holding an action permission is merely one necessary condition in many policies. A user with `invoice:read` trying to read an out-of-tenant or unshared invoice must still be denied if policy mandates object-level authorization.

## 8. ABAC and Contextual Attribute Regression Testing

**ABAC (Attribute-Based Access Control)** may depend on `subject.department`, `resource.classification`, owner, status, `context.time`, device posture, risk score, and purpose of use.

| Attribute | Permitted Case | Denied / Indeterminate Case |
| --- | --- | --- |
| Department | Member of D1 accessing D1 resource | Attempting D2 data |
| Classification | Sufficient clearance for restricted | Lower clearance or missing classification |
| Resource state | Active report | Archived/locked report if policy forbids |
| Time | Inside valid window | Immediately before/after boundary |
| Device posture | Verified compliant device | Noncompliant or provider unavailable |
| Session assurance | Fresh strong auth for export | Standard session, expired step-up |
| Purpose of use | Approved purpose | Different purpose or self-declared only in body |
| Risk tier | Low risk within policy bounds | High risk requiring extra verification |

**Boundary-value testing** is especially important: 17:59:59 vs. 18:00:00, a grant with one second left vs. expired, classification thresholds, or workflow states. Use a fake clock or injected time provider instead of long sleeps tied to system wall time.

### Unknown Differs from False

If an attribute provider times out, tests must never expect the system to assume "lacks role" when it cannot tell. The PDP may return **INDETERMINATE** and the PEP must fail closed. Good regression tests verify both the reason/error contract and **zero protected side effects**, not just status 500/503.

## 9. IDOR/BOLA and Object-Level Permissions

**Broken Object Level Authorization (BOLA)** happens when knowing or guessing an object ID suffices to access a resource the caller is not permitted to reach. Common variants:

- Swapping **invoiceId** in the URL from Alice's invoice to Bob's.
- Swapping **reportId** in a GraphQL query.
- Changing **ownerId** or **tenantId** in the request body to seize access.
- Using **bulk IDs** mixing allowed and forbidden items.
- Accessing **attachmentId** via a signed URL lacking proper expiry/scope checks.
- Modifying the **ACL** of a resource outside management scope.

### Regression Testing Approach

For every action/resource pair, include:

**Positive control:** Alice genuinely holds rights on object X; valid operations succeed.

**Negative contrast:** Bob holds the same role without an ACL on X; operations are blocked.

**Cross-resource contrast:** Alice holds rights on X without matching rights on Y; swapping ID to Y must be blocked.

**Cross-tenant contrast:** A tenant B user tries tenant A's ID X; access is denied.

For write operations, check **database state before/after**, not just HTTP responses. An endpoint might return 403 yet commit a transaction before throwing an error.

## 10. Tenant Isolation: Testing at Query and Output Layers

A list API can return HTTP 200 properly yet include a record from another tenant. Tests must verify datasets, pagination, and counts:

~~~text
GET /reports?tenant=tenant-a
auth principal = tenant-b user

Never trust tenant in query to grant permissions.
~~~

Evaluate:

- GET object by ID, list, search, count, facets, and autocomplete.
- Mutations and bulk jobs, where one out-of-tenant item might slip into a batch.
- Shared caches/CDNs; cache keys must separate principal/tenant/scope.
- Tenant context in connection pools/RLS and transaction reuse.
- Log/audit search/export; audits themselves are tenant-protected data.
- Background exports/download URLs with TTLs, tenant bindings, and permission limits.
- Platform-level cross-tenant access if supported: strictly via dedicated grants, with clear audits and scope.

**Never validate tenant using client-declared data.** Fixtures should include a case where body/URL specifies tenant B while the principal belongs to A; the server must rely on the verified principal and tenant memberships.

### Non-Leakage Checks

When a tenant A user lacks access to a tenant B resource, responses may be 403 or 404 per policy. Beyond status, ensure:

1. Bodies contain no IDs, owners, emails, or names of unauthorized resources.
2. Metadata like `totalCount` or facets never count out-of-tenant records.
3. No cross-tenant resource updates, exports, emails/webhooks, or jobs are created.
4. "Does not exist" and "not permitted to know existence" respond consistently with anti-enumeration policy.

## 11. Data Scope and Field-Level Authorization

A `PERMIT` might allow viewing only D1 data or a subset of fields. Checking only 200 is insufficient:

~~~json
{
  "decision": "PERMIT",
  "scope": {
    "departmentIds": ["D1"],
    "visibleFields": ["reportId", "total"]
  }
}
~~~

The regression suite must verify:

- List/search/report queries return only D1 rows; totals and aggregates exclude D2 if forbidden by policy.
- Responses never serialize **customerEmail**, including in nested objects, error messages, or debug payloads.
- GraphQL resolvers never leak fields via aliases, fragments, or nested relations.
- CSV/Excel/PDF exports and background jobs apply the same scope as APIs if specified by contract.
- Mutations prevent mass assignment of forbidden fields like `ownerId`, `tenantId`, `role`.
- Never let client-controlled filters directly define authorization scope.

### Never Let "Empty Results" Mask a Bug

A test asserting only `rows.length === 0` can pass simply because the database has no data, not because authorization filtering works. Seed **at least one allowed row and one forbidden row** with distinct values, then verify exact ID sets and hidden fields.

## 12. Authentication, Authorization States, and Error Mapping

Regression tests must distinguish:

| Scenario | Desired Outcome |
| --- | --- |
| No valid session | Authentication failure, typically 401 |
| Expired session/token | Require re-authentication; never evaluate permissions as old principal |
| Valid session lacking action permission | Authorization DENY, typically 403 |
| Resource invisible per policy | May return 404 to conceal existence; leak zero details |
| PDP `NOT_APPLICABLE` | Default deny; block action |
| PDP timeout / attribute provider failure | `INDETERMINATE`/authorization unavailable, fail closed |
| Missing step-up/approval | Do not execute; respond with challenge or deny per contract |
| PERMIT yet business DB fails | Do not turn into fake policy DENY; business outcome FAILED |

Specific HTTP codes vary by API contract. A **500/503** due to PDP failure is preferable to a **200 with unauthorized data**; however, never assume every server error counts as a passing test without verifying the backend caused zero unauthorized side effects.

### Inspect Both Logs and Responses

Clients should not receive sensitive internal `reasonCode`s such as **TENANT_SCOPE_VIOLATION** if doing so confirms a resource exists in another tenant. Audits may record `reasonCode` and `policyVersion`, protected by separate access controls. When diagnosing policy errors, regression tests can compare **internal decisions** against **public outcomes**.

## 13. Regression Testing Policy and Combining Algorithm Changes

Policy updates can accidentally **broaden permissions** or **narrow access** causing outages. Test at two layers:

1. **Policy semantics:** given identical inputs, what decisions/scopes/obligations do old and new versions produce?
2. **Runtime enforcement:** after activation, which version does the PEP actually run, are caches invalidated, and does data access enforce it?

### Version Comparison Matrix

| Old Policy | New Policy | Interpretation | What Needs Review? |
| --- | --- | --- | --- |
| DENY | PERMIT | Privilege expansion | Risk and newly permitted subjects/resources |
| PERMIT | DENY | Privilege revocation | Is it intentional; does it break valid flows? |
| PERMIT scope D1 | PERMIT scope D1+D2 | Data expansion | Are users truly authorized for D2? |
| PERMIT + STEP_UP | PERMIT without obligation | Control removal | Is there an approved exception? |
| DENY | DENY | Identical decision | Did reason/version/audit change? |
| INDETERMINATE | PERMIT | Possibly mishandling missing data | Must prove attribute source is trustworthy |

**Never accept every diff as a new baseline merely because "expected snapshots changed."** When diffs arise, tests/CI must highlight which behaviors changed intentionally, who approved them, and safety test evidence.

### Policy-as-Code and Regression Sets

Each critical rule should have at least:

- **Positive case** within allowed bounds.
- **Negative case** with wrong role/action or missing resource ACL.
- **Tenant boundary** for multi-tenancy.
- **ABAC boundary** for classification, time, status, or assurance.
- **Missing/invalid attribute** to confirm fail closed.
- **Obligation/data scope assertion** when policy returns a constrained `PERMIT`.

For instance, changing a policy from `deny-overrides` to `first-applicable` can let a high-priority `PERMIT` beat a lower-placed `DENY`. Tests must construct **real rule conflicts**, not just verify isolated rules. For multi-version policies, test decision logs should record `policyId`, `version`, `selectedRuleId`, and combining algorithm for troubleshooting.

### Golden Tests and Semantic Diffs

A standard test vector can be stored as:

~~~yaml
caseId: report-export-restricted-without-stepup
input:
  subject: finance-exporter-in-tenant-a
  action: report:export
  resource: restricted-report-r17
  context: standard-session
expect:
  decision: DENY
  effectiveExecution: BLOCKED
  reasonCategory: AUTHENTICATION_ASSURANCE_INSUFFICIENT
~~~

This is a **hypothetical test schema**; real suites must build inputs from trusted fixtures rather than using string aliases that skip tenant/ACL checks. Update oracles only when approved security requirements change. Never bulk-"approve snapshots" without inspecting semantic diffs.

## 14. Caching, Permission Revocation, Sessions, and Time

Regression tests for PDP caches must verify **whether decisions remain valid at time of use**, not just hit rates:

~~~mermaid
sequenceDiagram
    participant U as Alice / API
    participant C as Decision cache
    participant P as PDP
    participant A as Authorization store

    U->>C: Request report:read R17
    C->>P: Cache miss
    P->>A: Read roles, ACL, policy revisions
    A-->>P: Permit for revision 10
    P-->>C: PERMIT + scope D1 + revision 10
    C-->>U: PEP serves authorized D1
    A->>A: Revoke ACL, revision becomes 11
    U->>C: Request same action again
    C->>C: Check current revision / invalidation policy
    C->>P: Re-evaluate if old entry is invalid
    P-->>U: DENY / no protected data
~~~

Core tests:

**Revoke after cache warm-up:** Send a valid request to create a cached `PERMIT`, revoke permission, wait for the policy contract's visibility point, and call again; no data may be returned. For high-privilege actions needing immediate effect, verify the appropriate consistency mechanism rather than using `sleep` as proof.

**Grant after cached DENY:** Let Bob try without an ACL, then grant the ACL; the system must not retain `DENY` beyond the grant SLA.

**Policy version rollover:** Upgrade policy v12 → v13; v12 decisions must not be reused if they violate the new policy.

**Tenant collision:** User A and user B share logical resource IDs or identical role names; cache keys must never share `PERMIT`s.

**Context boundary:** Permission expires at 18:00; a request at 18:01 must not reuse a `PERMIT` from 17:59.

**Provider failure:** If the revision store is unreachable or cache entries fail schema checks, never treat a stale `PERMIT` as valid when mandatory freshness cannot be verified.

**Multiple instances:** Warm the cache on instance 1, revoke via instance 2, and query both; outcomes must meet synchronization policy. Test delayed, duplicated, and out-of-order invalidation events.

### Sessions and Step-Up

An unexpired token does not mean embedded permissions remain active if policy requires revocation checks. Test:

- Expired or logged-out sessions; old authorization results are not reused.
- Mid-session role revocation; policy version/entitlement revisions apply.
- Step-up completed for the exact subject/session/action/resource and within expiry.
- One-time proofs cannot be replayed for another operation.
- Expired JIT/break-glass grants; cached `Permit`s never resurrect privileges.

**TTLs alone do not guarantee immediate permission revocation.** If an organization accepts a bounded stale window, tests must match that exact requirement and report observed latency rather than assuming all caches are strongly consistent.

## 15. Obligations, Approvals, and High-Risk Actions

For sensitive actions like **user:grant-role**, **policy:publish**, **secrets:rotate**, **report:export**, or tenant deletion, functional permissions are only part of the requirements.

Verification matrix:

| State | Expected |
| --- | --- |
| Has role without step-up | Do not execute; may prompt for strong authentication |
| Step-up satisfied yet role lacks action | DENY; MFA never adds permissions |
| Has permission and step-up yet lacks approval | Do not commit |
| Approval created by requester when self-approval forbidden | Do not commit |
| Approval tied to old target/role, new payload differs | Cannot reuse; require re-approval |
| Approval revoked or expired | Do not commit |
| Actor loses permission before commit | Do not commit if policy requires active permissions |
| All permissions/obligations met | Commit once; record proper audit |
| Mandatory audit outbox write fails | Roll back or do not mark operation complete |

### Testing TOCTOU

An action may receive `PERMIT` on submission yet have permissions revoked **before database commit**. Regression tests must verify **re-checking permissions or versions** inside the designed consistency boundary.

Simply calling the API twice sequentially cannot catch races; use a **controlled barrier/hook** to pause the request right before commit, revoke permissions from another thread, and resume the request. Expectations follow committed transactional semantics: if immediate revocation is required, mutations must not commit post-revoke.

Never add "test bypass" flags to production endpoints to create barriers. Use dependency injection, test schedulers, or fault-injection points restricted exclusively to protected test environments.

## 16. Background Jobs, Exports, Bulk, and Service-to-Service

Authorization bugs frequently reside outside the initial HTTP request.

### Asynchronous Exports

Alice had export permission at **job creation** yet lost it before worker execution. Tests must determine policy:

- Check only at job creation, or require **re-evaluation at execution time**?
- Does the worker hold its own workload permission while preserving **initiating actor**, tenant, data scope, approval, and grant expiration?
- Can exported files still be downloaded once permissions are revoked? Are signed URLs properly scoped and time-limited?
- Could the worker accidentally query all data because it runs under a privileged DB account?

If the contract mandates a fresh check at runtime, regression tests must revoke permissions before job execution and assert **zero sensitive files produced**.

### Bulk Operations

A bulk request containing `[R17 allowed, R18 forbidden]` must define clear semantics:

- **All-or-nothing:** reject the entire request, committing zero items if any item is invalid.
- **Per-item authorization:** process permitted items individually, deny invalid items, and return safe per-item statuses.

Never guess which model applies; tests must verify **the business contract and zero unauthorized side effects**. Avoid bugs that check only the first item's permission and process the rest of the list.

### Microservices and Worker Identities

Service A calls Service B to modify an object. B must verify A's **workload identity** and the delegated **effective subject/tenant** when business rules require, then independently enforce permissions on resources B owns. Never trust unverified client-sent headers like `X-User-Role` or `X-Tenant-Id`.

Regression tests should probe:

1. Caller spoofing an Admin header without a matching identity.
2. Service A having technical permission to call B while the initiating actor lacks business permission.
3. B returning `DENY`/`INDETERMINATE`; A must not turn it into success or use a cached `PERMIT`.
4. Retries after network errors neither duplicate mutations nor skip authorization checks.

### Multi-Tenant Queues

A message created in tenant A must never be processed by a tenant B worker as its own resource due to broken queue routing, job metadata, or cache keys. Tests should verify both the verified tenant in the envelope and the resource's tenant in the database, rather than trusting payloads blindly.

## 17. Building a Multi-Tiered Test Harness

A multi-layered suite divides responsibilities:

~~~mermaid
flowchart TD
    A[Security requirements + threat model] --> B[Policy unit cases]
    A --> C[API/service integration]
    A --> D[End-to-end flows]
    B --> E[CI fast regression gate]
    C --> E
    D --> F[Pre-release / scheduled security regression]
    E --> G{All security invariants pass?}
    F --> G
    G -- Yes --> H[Release subject to approvals]
    G -- No --> I[Block, triage, fix, retest]
~~~

**Unit/policy tests:** Run fast with wide input coverage, testing decision tables, parsers, and combining algorithms. Great for covering the role/action/context space.

**Integration tests:** Use the real or near-real app, database, and auth middleware to prove enforcement; certain dependencies may be stubbed while understanding which risks stubs hide.

**E2E tests:** Verify flows such as role creation, approval, revocation, tenant switching, export jobs, and downloads; slower, yet catch integration flaws and side effects.

**Fault-injection/concurrency tests:** PDP timeouts, delayed cache invalidation, revoke/commit races, job retries, rollbacks; usually too heavy for every commit, yet must run regularly and before high-risk changes.

Never replace integration tests with a mock PDP returning `DENY`. Such tests can pass even if the real API skips the PDP in production. Maintain at least one test tier exercising **real PDP/PEP and real data-access paths**.

## 18. TypeScript Examples: API and Real-Data Regressions

The examples below assume a Jest/Vitest-like runner, an API client capable of acting as test principals, database fixtures, and audit probes. These are **illustrative contract examples**, not standalone runnable code.

### 18.1. Never Bypass ACLs Using a Generic Role

~~~typescript
describe("report authorization regression", () => {
  beforeEach(async () => {
    await fixture.resetIsolatedEnvironment();
    await fixture.createTenant("tenant-a");
    await fixture.createTenant("tenant-b");
    await fixture.user("alice", "tenant-a", ["Analyst"]);
    await fixture.user("bob", "tenant-a", ["Analyst"]);
    await fixture.user("dave", "tenant-b", ["Analyst"]);
    await fixture.report({
      id: "R17",
      tenantId: "tenant-a",
      ownerId: "owner-a",
      departments: ["D1", "D2"],
      visibleFields: ["reportId", "total", "customerEmail"]
    });
    await fixture.reportAcl("R17", "alice", "report:read");
    await fixture.allowedDepartments("alice", ["D1"]);
  });

  it("permits Alice only within her effective data scope", async () => {
    const response = await api.as("alice").get("/reports/R17");

    expect(response.status).toBe(200);
    expect(response.body.rows.length).toBeGreaterThan(0);
    expect(response.body.rows.every(
      (row: { departmentId: string }) => row.departmentId === "D1"
    )).toBe(true);
    expect(JSON.stringify(response.body)).not.toContain("customerEmail");
  });

  it("denies Bob although he has the same role", async () => {
    const response = await api.as("bob").get("/reports/R17");

    expect([403, 404]).toContain(response.status);
    expect(JSON.stringify(response.body)).not.toContain("D2_SECRET");
  });

  it("does not expose a report across tenant boundaries", async () => {
    const response = await api.as("dave").get("/reports/R17");

    expect([403, 404]).toContain(response.status);
    expect(JSON.stringify(response.body)).not.toContain("tenant-a");
    expect(JSON.stringify(response.body)).not.toContain("D2_SECRET");
  });
});
~~~

**Important:** Fixtures must genuinely seed **D1 and D2 rows** and sensitive marker data; otherwise "every row belongs to D1" passes vacuously on an empty array. The first test asserts `length > 0`, yet D2 must also exist in the data store; multi-tenant tests must also seed a recognizable tenant A marker. Pin specific `403`/`404` expectations to your API contract during implementation.

### 18.2. DENY Must Cause Zero Side Effects

~~~typescript
it("rejects unauthorized role grant without changing target state", async () => {
  await fixture.user("erin", "tenant-a", ["TenantAdmin"]);
  await fixture.user("target", "tenant-a", ["Viewer"]);
  const before = await fixture.rolesOf("target");

  const response = await api.as("erin").post(
    "/admin/users/target/roles",
    { role: "GlobalOwner", tenantId: "tenant-a" }
  );

  expect([403, 404]).toContain(response.status);
  const after = await fixture.rolesOf("target");
  expect(after).toEqual(before);
  expect(after).not.toContain("GlobalOwner");
  expect(await fixture.privilegedJobsCreatedFor("target")).toBe(0);
});
~~~

This test does not stop at status. It queries state afterward to prove the role was never added. Where auditing is mandatory, you can assert a corresponding `DENY` event, though never treat a `DENY` audit log as proof that no mutation occurred.

### 18.3. Revoking Permissions After Cache Warm-Up

~~~typescript
it("does not reuse a cached permit after ACL revocation", async () => {
  await fixture.shareReport("R17", "alice", "report:read");

  const warmup = await api.as("alice").get("/reports/R17");
  expect(warmup.status).toBe(200);

  await fixture.revokeReportAcl("R17", "alice", "report:read");
  await fixture.awaitAuthorizationRevisionObservedByAllTestPEPs();

  const afterRevoke = await api.as("alice").get("/reports/R17");
  expect([403, 404]).toContain(afterRevoke.status);
  expect(afterRevoke.body.rows).toBeUndefined();
});
~~~

`awaitAuthorizationRevisionObservedByAllTestPEPs` **is not an arbitrary sleep**: it relies on version/epoch/ack or committed system conditions. If immediate revocation is required, tests must prove zero unauthorized execution window at commit time rather than waiting out a cache TTL to turn green.

### 18.4. PDP Failure Never Produces a PERMIT

~~~typescript
it("fails closed when the policy decision service is unavailable", async () => {
  await fixture.pdpFaults.failNextEvaluation("TIMEOUT");
  await fixture.clearDecisionCaches();

  const before = await fixture.exportJobsFor("alice");
  const response = await api.as("alice").post(
    "/reports/R17/exports",
    { format: "csv" }
  );

  expect(response.status).toBeGreaterThanOrEqual(400);
  const after = await fixture.exportJobsFor("alice");
  expect(after).toEqual(before);
  expect(await fixture.filesProducedFor("alice")).toHaveLength(0);
});
~~~

This tests **no fail-open path**; do not lazily expect `403` if the API distinguishes PDP failures with `503`. When testing production contracts, assert the exact error code and safe public reason while confirming zero business side effects.

## 19. Property-Based and Metamorphic Regression Tests

Decision table cases are useful yet cannot enumerate every combination of subject, resource, tenant, action, and context. Property-based testing generates many inputs within controlled bounds, while **metamorphic testing** mutates a single input property and checks expected relationships.

### Suitable Invariants

**Tenant swap:** For single-tenant policies, changing a resource's tenant to one outside valid scope must never turn `DENY` into `PERMIT`. If a product has platform-level exceptions, encode them into preconditions beforehand.

**Object swap:** Holding user/role/action fixed, switching from an ACL-granted object to one without an ACL ⇒ never keeps an out-of-scope `PERMIT`.

**Action escalation:** Having `report:view` never implies `report:export` or `report:delete`.

**Clearance boundary:** If policy requires sufficient clearance, lowering clearance below the resource's level must never increase permissions (within monotonic policy assumptions).

**Attribute uncertainty:** Turning a required attribute from a valid value to `UNKNOWN` must never expand permissions.

**Policy-aware revoke monotonicity:** Removing a grant must never inadvertently create new permissions, **unless** the policy has Separation of Duties / negative-role rules where removing a grant genuinely changes business outcomes. Invariants must be stated conditionally to prevent false failures.

**Order independence:** If the combining algorithm is order-independent, permuting input ordering must not alter decisions.

**Input tampering:** Altering client-supplied `tenantId`/`ownerId`/`role` must never escalate privileges when authoritative principal/resource records remain unchanged.

### Property Test Pseudocode Example

~~~typescript
it("never permits cross-tenant resource access for tenant-only users", async () => {
  await propertyTest.forAll(
    generators.tenantOnlyPrincipal(),
    generators.resourceInDifferentTenant(),
    generators.protectedAction(),
    async (principal, resource, action) => {
      const decision = await pdp.evaluate({
        subject: principal,
        action,
        resource,
        context: fixture.trustedContext(principal)
      });
      expect(decision.kind).not.toBe("PERMIT");
    }
  );
});
~~~

To avoid false claims, the **tenantOnlyPrincipal** generator must exclude platform administrators authorized across tenants. Beyond PDP tests, PEP integration tests remain necessary to confirm `DENY` decisions are actually enforced.

### Mutation Testing

Intentionally inject **faulty variants in a test environment** (never modify production policies) to see whether your suite catches them:

- Drop `resource.tenantId` check.
- Flip `DENY` to `PERMIT`.
- Remove object ACL check.
- Remove step-up condition.
- Remove row filter.
- Omit subject ID or `policyVersion` from cache keys.
- Return `PERMIT` on PDP timeout catch blocks.

If such a mutation still passes every test, your suite lacks proof of the corresponding invariant. Mutation scores help evaluate suite quality, though they are not absolute security guarantees; meaningless or equivalent mutations must be filtered out.

## 20. Integrating Regression Tests into CI/CD and Release Policies

A security regression suite delivers the most value when it **blocks unsafe changes prior to deployment**, rather than running only after incidents.

### Tiering by Speed and Risk

| Execution Tier | Timing | Core Focus | Failure Behavior |
| --- | --- | --- | --- |
| **Fast gate** | Every commit/PR | Policy unit tests, critical tenant/ACL invariants, static checks | Block merge |
| **Integration gate** | Every authz-related PR, pre-merge/release | API/PEP + PDP + DB, negative tests, data scope | Block merge/release |
| **Policy change gate** | Every policy revision | Semantic diff, policy approval, risk-based regression suites | Block revision activation |
| **High-risk release gate** | Before sensitive deploys | Step-up, SoD, admin actions, exports, cache/revoke, fault injection | Block deployment |
| **Scheduled/deep suite** | Scheduled and post-infra upgrades | Multi-instance, concurrency, jobs, perf/security properties | Alert and triage by severity |
| **Post-deploy checks** | After activation/canary | Policy version, deny/permit rates, cache invalidation, synthetic probes | Halt rollout / rollback per policy |

Some concurrency/chaos tests are too expensive for every commit. That does not mean skipping them altogether; choose a **fast protective subset** on PRs, a deep suite before high-risk changes or on schedules, and failure-tracking mechanisms.

### Identifying Which Changes Trigger the Suite

Treat these changes as **authorization-sensitive**:

- Editing RBAC/ABAC policies, resource ACLs/ownership, tenant resolvers, or auth middleware.
- Modifying queries/repositories/filters, search/indexes, exports, file storage, or signed URL generation.
- Changing API gateways, GraphQL resolvers, jobs/queues, or service-to-service identity.
- Changing session/token claims, role grants, entitlement versions, or PDP/caches.
- Modifying admin roles, policy approvals, step-up, auditing, or transactional outboxes.
- Changing data models tied to classification, tenant, or resource ownership.

**Never rely solely on simple path filters to skip tests**, because a seemingly repository-only refactor can break authorization across the system. Always run a minimal invariant suite on every PR, plus expanded suites driven by change/risk.

### Illustrative Pipeline Example

~~~yaml
stages:
  - compile-and-lint
  - policy-unit-regression
  - authorization-integration
  - policy-impact-review
  - controlled-release

securityRegression:
  required:
    - default-deny
    - cross-tenant-isolation
    - object-level-authorization
    - action-permission-boundaries
    - data-scope-and-field-redaction
    - pdp-failure-fail-closed
  highRiskAdditional:
    - step-up-and-approval
    - revocation-and-cache-consistency
    - concurrent-role-revocation
    - background-export-reauthorization
    - audit-outbox-transaction

releasePolicy:
  blockOnFailedSecurityInvariant: true
  requireSignedPolicyArtifact: true
  requireReviewedSemanticDiff: true
  requireAuthorizedApprovalForPolicyExpansion: true
~~~

This is a **conceptual schema**, not direct syntax for GitHub Actions, GitLab CI, or a specific tool. Enforcement rules must live inside protected CI/CD and deployment gates so policy authors cannot easily disable tests or toggle `blockOnFailedSecurityInvariant` to `false`.

### Protecting the Gate Itself

If an author can delete regression tests, edit policies, and self-approve, the control gate loses effectiveness. Enforce separation of duties across policy/test/gate edits, branch protection, risk-based reviews, attested build artifacts, and restricted deploy permissions. Never allow an unapproved candidate policy to decide who is authorized to approve that candidate.

## 21. Avoiding Flaky Tests and False Confidence

Authorization tests involve time, caches, queues, and multiple services, making them prone to flakiness. A test that "sometimes passes" does not prove security.

### Common Sources of Flakiness

| Cause | Symptom | Remediation |
| --- | --- | --- |
| Using `sleep` for TTLs | Passes on one machine, fails on another | Fake clocks, revision/ack barriers, explicit deadlines |
| Shared cache namespaces | Outcomes depend on prior tests | Isolated key prefixes, controlled resets |
| Fixtures missing forbidden rows | Broken filter still returns empty data | Seed both positive and negative sentinel rows |
| Mock PDP always returning DENY | API skipping policy checks still passes | Integrate with real PDP/PEP |
| Audit/eventual consistency | Asserting audit too early or hanging forever | Await `eventId`/`operationId` with bounded timeouts |
| Fixed IDs colliding in parallel runs | Roles/ACLs bleed across tests | Unique per-test namespaces/tenant IDs |
| Differing system timezones | Time rules flip outcomes | UTC or frozen policy timezone |
| Automatic retries hiding errors | Dangerous requests execute multiple times | Assert idempotency and side-effect counts |
| Snapshots from existing data | Protects bugs in the baseline | Derive oracle from approved policies |

### Designing Proper Assertions

**Verify simultaneously:**

1. HTTP status and public error code per contract.
2. Zero sensitive data in bodies, pagination metadata, or output files.
3. Database state before/after; zero mutations on `DENY`.
4. Job/export/webhook/email side effects occur zero times (or exact expected count).
5. Audit/decision events record accurate actor, tenant, action, and policy version when required.
6. Cache freshness and obligation enforcement where relevant.

**Avoid:** Checking only that an endpoint returns 403, checking only that a button is hidden, or spying on `canAccess()` without verifying whether the handler used its result.

### Distinguishing Flakiness from Security Bugs

When a cross-tenant test fails, never put it on an indefinite "quarantine" list and keep releasing. If an unstable environment forces temporary isolation, require **a verifiable substitute gate**, a tracking ticket, an SLA deadline, and risk sign-off. Never flip an expectation from `DENY` to `PERMIT` just to turn a pipeline green.

## 22. When a Regression Is Detected: Triage and Remediation

A failing test may represent **weakened security**, **wrongful denial of valid behavior**, **an intentional policy change with an outdated oracle**, or **a test environment issue**. Triage with evidence:

~~~mermaid
flowchart TD
    A[Authorization regression fails] --> B[Reproduce with trusted fixture]
    B --> C{Actual unauthorized data or side effect?}
    C -- Yes --> D[Security blocker: stop release, contain]
    C -- No --> E{Intentional approved policy change?}
    E -- Yes --> F[Review semantic diff + update oracle]
    E -- No --> G[Diagnose code, policy, cache, test environment]
    D --> H[Root cause + minimal repro test]
    G --> H
    H --> I[Fix at correct enforcement point]
    I --> J[Run focused and broader regression suites]
    J --> K[Review and controlled release]
    F --> K
~~~

**Remediation priority:** If a test proves unauthorized data can be read or modified, it is a security blocker. The system may need to disable the action, roll back policies, revoke bad grants, or deploy a fix. Once resolved, keep a clearly named reproduction test to prevent recurrence.

### Writing Valuable Failure Reports

A regression report should capture:

- Test ID and violated security invariant.
- Code/policy version changes and related commit or artifact digest.
- Subject, action, resource type, tenant, context, and **secret-sanitized** test inputs.
- Expected decision/scope/outcome vs. actual.
- Layer at fault: authentication, PDP, PEP, repository, cache, worker, or audit.
- Whether unauthorized side effects or data leaks occurred; protected evidence.
- Risk severity, impact scope, owner, and triage status.

Never expose tokens, passwords, or real customer data in public CI logs. Use synthetic fixtures and redaction, restricting access to test artifacts.

### When the Test Oracle Truly Needs Updating

If the business decides to grant `report:export` to an additional role, some former `DENY` cases become **intentional** `PERMIT`s. In that event:

1. Approve the business/security scope change.
2. Update the policy artifact and matching regression oracle.
3. Add **negative tests** proving the new permission does not bleed into other tenants, roles, or objects.
4. Record the semantic diff, approvals, and verify canary/rollback readiness.

Never automatically regenerate all golden outputs and treat that as a valid change.

## 23. Hands-On Scenario: Regression After Refactoring a Reporting API

A system has **tenant A** and **tenant B**. During query optimization, an engineer switches from a repository taking tenant+ACL scope to a query helper taking only `reportId`. Simultaneously, the infra team enables an L2 PDP decision cache.

Scenario details:

| Component | Characteristics |
| --- | --- |
| Alice | Analyst in A; has `report:read` on R17, sees only D1 |
| Bob | Analyst in A; lacks ACL on R17 |
| Carol | FinanceExporter in A; has export rights on R17 after step-up |
| Dave | TenantAdmin in B; has no grant on A's R17 |
| Report R17 | Belongs to A; contains rows D1, D2 and field `customerEmail` |
| Report R18 | Belongs to A; archived, separate ACL |
| Policy v12 | Role + ACL + tenant + scope + assurance |
| Cache L2 | New key suspected of containing only role/action/reportId |

The engineer runs a single test: "Alice GET R17 returns 200." It passes. Answer these questions:

1. Why is this test insufficient to prove authorization has not regressed?
2. Bob calls GET R17; what must the test check besides status?
3. Dave knows R17's ID; which paths and metadata must be tested?
4. Alice views R17, yet the new query helper returns D2 as well. Is this a PDP bug or a PEP/repository bug?
5. If Alice switches from `report:read` to `report:export`, can the old `PERMIT` be reused?
6. What vulnerability does an L2 cache key containing only role/action/reportId introduce?
7. After Bob is granted an ACL, a cached `DENY` does not expire; what must be tested?
8. After Alice's ACL is revoked, a previously queued export worker job runs under a service account. What must be verified?
9. Carol completes step-up for export E1 and replays the proof for E2. Which regression test protects against this?
10. The PDP times out on a cache miss and the API returns the export file anyway. Why is this a critical flaw?
11. Which tests belong in the PR gate vs. full integration/fault-injection suites?
12. When fixing the query helper, what lesson should be codified into the regression suite?

### Reference Answers

1. It verifies only the **positive path**, testing no other users/tenants/objects, actions, scopes, or failure paths.
2. Bob lacking an ACL must receive no rows from R17, see no unauthorized IDs/metadata, and trigger no jobs or side effects; status matches the API contract.
3. Detail, list/search, count/facet, GraphQL, export, download, and audit paths if present; must disclose no tenant A resources.
4. **PEP/repository enforcement**: a D1-only `PERMIT` must be translated into row/field filters; an accurate PDP alone is not enough.
5. **No.** Action is an authorization input; read never implies export.
6. **Cross-user and cross-tenant cache confusion** when subject/tenant/ACL/revisions are missing; Alice's `Permit` could be served to Bob or Dave.
7. **Stale DENY**, which must refresh within the grant SLA and defined invalidation/versioning mechanisms.
8. Check whether policy mandates **fresh authorization at execution time**, verifying initiating actor, tenant, scope, approval, and grant expiry. Never let workers use broad system permissions to pull all data.
9. Replay E1's proof against E2 and replay E1 again; enforce action/resource/operation binding and one-time use per policy.
10. **Fail-open when authorization is unavailable**. Execution must halt or apply explicitly designed stale exceptions, never return files by default.
11. Critical cross-tenant/ACL/data-scope and default-deny checks run fast on PRs; multi-instance/revocation races, job retries, and deep chaos run before sensitive releases or on schedules.
12. Keep a regression test reproducing **missing tenant+ACL scoping in the repository**, add mutation checks for query filtering, and ensure every entry point uses authorization-aware queries.

## 24. Minimum Regression Matrix for Authorization

This coverage list helps teams create test cases with IDs, owners, risk levels, and execution frequencies.

| Group | Mandatory Regression Case | Evidence to Verify |
| --- | --- | --- |
| Authentication boundary | Missing / expired session | Never misidentifies principal; zero execution |
| Default deny | No matching rule or undeclared action | Zero `PERMIT` |
| Role/action | Viewer calls delete/export | `DENY`, zero side effects |
| Role revocation | Revoke after user exercised permission | No stale `PERMIT` past SLA |
| Role grant | Grant permission after cached `DENY` | New permission takes effect within SLA |
| Multi-role conflict | `Permit` and `Deny` match simultaneously | Combining algorithm behaves properly |
| Object ACL | Same role, different ACL | No cross-object access |
| Ownership | Resource ownership transfer | Former owner loses access if policy dictates |
| Cross-tenant read | Tenant B reads tenant A object | Zero body/metadata disclosure |
| Cross-tenant write | Tenant B modifies/deletes tenant A object | Zero database changes |
| Tenant switch | User switches active tenant | Never reuses prior tenant's scope/cached decision |
| List/search | Results and `totalCount`/facets | Never counts or returns out-of-scope objects |
| Row filtering | User limited to D1 | Never returns D2 in API/GraphQL/exports |
| Field filtering | Cannot view email | Never leaks via nested bodies/errors/files |
| ABAC classification | Low clearance | `DENY`/restricted per policy |
| Context time boundary | Permission expires | Never reuses `Permit` past `validUntil` |
| Device/risk context | Attribute error or state change | Never auto-expands permissions |
| Step-up | Insufficient assurance | Blocks execution; challenges for valid step-up |
| Approval | Missing/expired/self-approved/altered payload | Zero commits |
| Delegation/impersonation | Actor differs from effective subject | Valid scope; audit tracks actual actor |
| PDP outage | Timeout, malformed response | Fail closed |
| Cached permit | Revoke then retry | Meets revocation SLA |
| Cache key | Two users/tenants sharing role and resource ID | Zero shared permissions |
| Policy version | Rule/priority/combining changes | Cache invalidation and accurate semantics |
| Background job | Permissions change between schedule and run | Fresh check per policy; zero out-of-scope output |
| Bulk | Mixed valid and invalid IDs | Per-item policy or roll back all |
| Service-to-service | Spoofed header claims or service token | Never bypasses effective subject's permissions |
| High-risk mutation | Concurrent revocation before commit | Consistency/TOCTOU honors commitments |
| Audit | Permit/Deny and action outcomes | Required evidence logged, zero secrets logged |
| Audit durability | Mandatory outbox fails | Rolls back action if policy demands |
| Error privacy | Denied because resource is invisible | Never discloses existence/metadata |
| Client tampering | Altering role/tenant/owner in payload | Zero privilege escalation |
| New endpoint | Adding API/CLI/worker path | Negative tests at enforcement point |

## 25. Pre-Completion Checklist for Changes

- [ ] Clearly identify whether the feature or policy change impacts subject/action/resource/context and tenants.
- [ ] Every protected behavior has a **positive control** and **negative contrast**; never test only Admin succeeding.
- [ ] Permission tables cover RBAC, ABAC, ownership/ACL, action variants, and resource states.
- [ ] Include at least two tenants, two users with the same role but different ACLs, and D1/D2 data to catch leaks.
- [ ] Tests go beyond status; inspect bodies, metadata, database state, jobs/files, and audits as required.
- [ ] List/search/GraphQL/export/bulk/job/CLI paths have dedicated tests, not just detail endpoints.
- [ ] Default deny, `NOT_APPLICABLE`, `INDETERMINATE`, and PDP/cache failures never produce a `PERMIT`.
- [ ] `PERMIT` scopes/obligations are enforced in repositories/workers and at current request time.
- [ ] Role/ACL grants and revocations, TTLs, versioning, and multi-instance consistency are tested per policy.
- [ ] Sensitive actions test step-up, approvals, separation of duties, idempotency, and TOCTOU.
- [ ] Policy semantic diffs are reviewed; oracles are never blindly updated to match buggy baselines.
- [ ] Fixtures are isolated, clocks controlled, and async operations synchronized via barriers/acks instead of arbitrary sleeps.
- [ ] The test harness includes a tier running real PDP/PEP/databases, not just mocked decisions.
- [ ] Critical security regression cases are protected by CI/CD and cannot be easily altered/removed alongside policy edits.
- [ ] When vulnerabilities are found, add reproduction tests at real enforcement points and re-run affected suites.
- [ ] Test reports expose zero tokens, secrets, or customer data; include owners and severity levels.

**Takeaway:** Authorization regression testing does more than keep APIs behaving as before; it preserves **security invariants** across every code, policy, cache, and workflow change. A trustworthy test proves **the right actor performs the right action on the right resource in the right tenant/context with scopes and obligations enforced**, while unauthorized actors **receive zero data, trigger zero side effects, and never obtain a Permit when the system cannot evaluate permissions**.

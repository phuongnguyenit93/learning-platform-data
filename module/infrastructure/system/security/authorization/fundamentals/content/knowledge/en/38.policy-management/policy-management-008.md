# Policy testing: testing authorization policies from rules to APIs

## 1. Objectives and scope

**Policy testing** is the process of verifying whether authorization policies return accurate decisions for combinations of **subject, action, resource, and context**, while also confirming the system **enforces** those decisions along every access path. This is an essential topic in the **Policy management** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module.

After this lesson, learners can:

- Translate access requirements into rules and verifiable test case tables.
- Write tests for RBAC, ABAC, per-object permissions, and tenant boundaries, covering both **allow** and **deny** cases.
- Distinguish testing the Policy Decision Point (**PDP**) from testing Policy Enforcement Points (**PEP**), attribute data (**PIP**), and policy management/publishing (**PAP**).
- Build unit, integration, end-to-end, regression, and security invariant tests, integrating them into CI/CD and policy change workflows.
- Detect vulnerabilities such as BOLA/IDOR, cross-tenant access, endpoint bypasses, overly permissive policies, stale entitlement data, and missing-attribute handling bugs.

**Prerequisite:** APIs must properly authenticate tokens/sessions before constructing a trusted principal. Policy testing uses verified principals to validate **authorization** decisions; a valid token or logged-in user does not implicitly grant access to any resource.

## 2. What are we testing?

Logically, a policy takes a tuple of inputs:

~~~text
decision = evaluate(subject, action, resource, context, policyVersion)
~~~

An implementation may use two outcomes—**PERMIT**/**DENY**—or richer outcomes like **Permit / Deny / NotApplicable / Indeterminate**. In multi-outcome models, the enforcement layer must define explicit combining rules and **never automatically turn NotApplicable or Indeterminate into Permit**. Failures to fetch attributes, misconfigurations, or policy engine errors must result in safe handling as designed—typically denying at the PEP.

Components hold distinct responsibilities:

| Component | Responsibility | Testing question |
| --- | --- | --- |
| **PAP** (Policy Administration Point) | Author, approve, version, distribute policies | Are new policies validated, approved, and released on the right version? |
| **PDP** (Policy Decision Point) | Decide permissions from policy and received inputs | For defined inputs, do **PERMIT/DENY** results match the specification? |
| **PIP** (Policy Information Point) | Provide attributes on memberships, roles, owners, states… | Are attributes pulled from trusted sources, right tenants, and fresh enough? |
| **PEP** (Policy Enforcement Point) | Block or allow execution of actual operations | Do any endpoints, queries, background jobs, or exports bypass decisions? |

~~~mermaid
flowchart LR
    C[Client sends request] --> A[Authn: verify token]
    A --> E[PEP: endpoint / service]
    E --> P[PDP: evaluate policy]
    I[PIP: membership, resource, context] --> P
    M[PAP: versioned policy] --> P
    P -->|PERMIT| E
    P -->|DENY / error| X[Block request]
    E -->|Only when PERMIT| D[(Data / action)]
~~~

**Two failure modes to catch:** the policy makes the wrong decision even given right inputs; or the policy decides correctly yet an actual execution path fails to call or obey it. Testing only `evaluate` misses the second class entirely.

## 3. Writing a test specification before writing tests

Consider a multi-tenant document management application. Each request includes:

- **Subject:** user identifier from an authenticated session; whether the account is suspended; current membership and role in the tenant.
- **Action:** `documents:read`, `documents:update`, or `documents:delete` mapped server-side from API operations.
- **Resource:** document loaded by the server, including `id`, `tenantId`, `ownerId`, `status`, and `classification`.
- **Context:** authentication level and whether MFA occurred recently enough for sensitive operations.

Establish **illustrative business rules** as follows; this is the example specification, not a default rule set for every application:

1. Only **active** members whose accounts are **not suspended** may be granted access. Membership tenant must match the resource's real tenant. Archived (`archived`) documents deny all actions in this example.
2. Access tokens must carry the **exact scope** for the action. Current membership/role comes from the server; never trust roles or tenants supplied in the request body.
3. `restricted` documents may only be accessed by members holding `restricted` clearance; this rule applies even to tenant admins.
4. **Read:** `viewer`, `editor`, or `tenant_admin` roles may read when shared constraints hold.
5. **Update:** `editor` may edit only documents they own; `tenant_admin` may edit all documents within their tenant if shared constraints hold.
6. **Delete:** only `tenant_admin` with recent MFA may delete; must still pass scope, tenant, status, and clearance checks.
7. Unrecognized actions/roles, missing attributes, or unmatched rules are denied (**default deny**).

In real systems, finalize details with product owners and security—such as admin rights on restricted documents, `ownerId` semantics, "recent MFA" duration, document lifecycle, and nonexistent resource handling. Without a finalized spec, "passing tests" only proves the code matches the test author's assumptions.

### 3.1. Decision table: from requirements to evidence

Baseline assumptions: user `u1` is active, an `editor` in `tenant_A`; document `doc_A` belongs to `tenant_A`, owned by `u1`, `active` and `internal`; token has full scopes; recent MFA = `false`.

| # | Variation from baseline | Action | Expected | Rule under test |
| --- | --- | --- | --- | --- |
| 1 | Keep baseline | Read | **PERMIT** | Editor has read permission |
| 2 | Document belongs to `tenant_B` | Read | **DENY** | Tenant isolation |
| 3 | Membership disabled | Read | **DENY** | Membership status |
| 4 | Subject suspended | Read | **DENY** | Account status |
| 5 | Missing `documents:read` scope | Read | **DENY** | Action-level scope |
| 6 | Document `archived` | Read | **DENY** | Resource status |
| 7 | `restricted`, clearance `internal` | Read | **DENY** | ABAC data classification |
| 8 | `restricted`, clearance `restricted` | Read | **PERMIT** | Conditional allow case |
| 9 | Document owned by `u2` | Update | **DENY** | Object-level permission |
| 10 | Keep baseline, valid update scope | Update | **PERMIT** | Editor updates own document |
| 11 | Role `viewer`, valid update scope | Update | **DENY** | RBAC takes priority over scope |
| 12 | Role `tenant_admin`, `u2`'s document | Update | **PERMIT** | Tenant admin rule |
| 13 | Role `tenant_admin`, delete scope, stale MFA | Delete | **DENY** | Step-up for sensitive operation |
| 14 | Role `tenant_admin`, delete scope, fresh MFA | Delete | **PERMIT** | Valid delete case |
| 15 | Unknown role or unsupported action | Any | **DENY** | Default deny |
| 16 | Missing `tenantId`, missing membership, or PIP failure | Read | **DENY / safely handled error** | Invalid input, fail closed |

**Bidirectional traceability:** every business requirement needs at least one allow case and characteristic deny cases; conversely, each table row must link to a specific requirement so reviewers know why the expectation is valid.

### 3.2. Selecting test data via equivalence classes and boundaries

You do not need every user × every document, but you do need representatives of each distinct behavioral class: `viewer/editor/admin`, active/inactive members, same/different tenants, owner/non-owner, active/archived documents, sufficient/insufficient clearance, and sufficient/missing scopes. For time-based conditions, test **just before, right at, and just after** validity thresholds according to comparison semantics using a mocked clock. For null values, wrong types, duplicates, nonexistent records, or non-standard casing, verify parsers and policies do not inadvertently grant access.

## 4. Example unit-testable policy implementation

The TypeScript code below illustrates a **pure decision function** receiving normalized data. It does not perform token verification or database queries; PEP/PIP layers handle those. TypeScript types help developers catch mistakes at compile time, yet at network boundaries **runtime data validation** is mandatory.

~~~ts
type Action = "documents:read" | "documents:update" | "documents:delete";
type Role = "viewer" | "editor" | "tenant_admin";
type Clearance = "internal" | "restricted";

type PolicyInput = {
  action: Action;
  subject: {
    id: string;
    suspended: boolean;
    scopes: ReadonlySet<string>;
  };
  membership: {
    subjectId: string;
    tenantId: string;
    role: Role;
    active: boolean;
    clearance: Clearance;
  } | null;
  document: {
    id: string;
    tenantId: string;
    ownerId: string;
    status: "active" | "archived";
    classification: Clearance;
  } | null;
  context: { recentMfa: boolean };
};

type Decision = { effect: "PERMIT" | "DENY"; reason: string };

function evaluatePolicy(p: PolicyInput): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  const allow = (): Decision => ({ effect: "PERMIT", reason: "RULE_MATCH" });

  // Input is schema-validated at the PEP; still defend against missing fields.
  if (!p || !p.subject || !p.membership || !p.document || !p.context) {
    return deny("MISSING_ATTRIBUTES");
  }
  const s = p.subject, m = p.membership, d = p.document;
  if (!s.id || !m.subjectId || !m.tenantId || !d.id || !d.tenantId || !d.ownerId) {
    return deny("MISSING_IDENTIFIERS");
  }
  if (typeof s.suspended !== "boolean" || typeof m.active !== "boolean" ||
      typeof p.context.recentMfa !== "boolean" ||
      !s.scopes || typeof s.scopes.has !== "function") {
    return deny("INVALID_ATTRIBUTES");
  }
  if (!["viewer", "editor", "tenant_admin"].includes(m.role) ||
      !["internal", "restricted"].includes(m.clearance)) {
    return deny("UNKNOWN_ROLE_OR_CLEARANCE");
  }
  if (s.suspended || !m.active || m.subjectId !== s.id) {
    return deny("INACTIVE_SUBJECT_OR_MEMBER");
  }
  if (m.tenantId !== d.tenantId) return deny("TENANT_MISMATCH");
  if (d.status !== "active") return deny("UNAVAILABLE_RESOURCE");
  if (d.classification !== "internal" &&
      d.classification !== "restricted") return deny("UNKNOWN_CLASSIFICATION");
  if (d.classification === "restricted" && m.clearance !== "restricted") {
    return deny("INSUFFICIENT_CLEARANCE");
  }
  if (!(p.action === "documents:read" ||
        p.action === "documents:update" ||
        p.action === "documents:delete")) return deny("UNKNOWN_ACTION");
  if (!s.scopes.has(p.action)) return deny("MISSING_SCOPE");

  if (p.action === "documents:read") {
    return ["viewer", "editor", "tenant_admin"].includes(m.role)
      ? allow() : deny("ROLE_DENIED");
  }
  if (p.action === "documents:update") {
    if (m.role === "tenant_admin") return allow();
    if (m.role === "editor" && d.ownerId === s.id) return allow();
    return deny("OBJECT_OR_ROLE_DENIED");
  }
  if (p.action === "documents:delete") {
    return m.role === "tenant_admin" && p.context.recentMfa === true
      ? allow() : deny("DELETE_CONDITIONS_FAILED");
  }
  return deny("NO_MATCH");
}
~~~

**Scope of applicability:** in real applications, `subject.id` must map accurately from the verified token's issuer and subject; memberships are loaded by the `(subject, tenant)` pair from a trusted source; `document.tenantId` comes from the database record. Validate at runtime that `scopes` is a valid set of strings, `role` belongs to the allowed enum, and boolean fields are not strings. This example function does not replace authentication, input validation, or auditing.

### 4.1. Table-driven testing

Instantiate a fresh fixture for **every test** to avoid state leakage between cases. The Vitest/Jest snippet below is illustrative; `validFixture` builds an input matching the specification above with all three scopes, an `editor` owning an active internal document in `tenant_A`.

~~~ts
const cases = [
  { name: "editor reads", edit: (_: PolicyInput) => {}, want: "PERMIT" },
  { name: "cross tenant", edit: (p: PolicyInput) => {
      p.document!.tenantId = "tenant_B";
    }, want: "DENY" },
  { name: "inactive membership", edit: (p: PolicyInput) => {
      p.membership!.active = false;
    }, want: "DENY" },
  { name: "missing scope", edit: (p: PolicyInput) => {
      p.subject.scopes = new Set(["documents:update"]);
    }, want: "DENY" },
  { name: "restricted without clearance", edit: (p: PolicyInput) => {
      p.document!.classification = "restricted";
    }, want: "DENY" },
  { name: "editor updates another owner's document", edit: (p: PolicyInput) => {
      p.action = "documents:update";
      p.document!.ownerId = "u2";
    }, want: "DENY" },
  { name: "admin deletes without recent MFA", edit: (p: PolicyInput) => {
      p.action = "documents:delete";
      p.membership!.role = "tenant_admin";
    }, want: "DENY" },
  { name: "admin deletes with recent MFA", edit: (p: PolicyInput) => {
      p.action = "documents:delete";
      p.membership!.role = "tenant_admin";
      p.context.recentMfa = true;
    }, want: "PERMIT" }
] as const;

it.each(cases)("$name", ({ edit, want }) => {
  const input: PolicyInput = validFixture(); // fresh fixture, never shared
  edit(input);
  expect(evaluatePolicy(input).effect).toBe(want);
});
~~~

In tests, also assert the **reason code** when proving the denial occurred for the right reason: if cross-tenant access is denied merely due to a missing scope, the test has not truly proven the tenant boundary. Avoid asserting `DENY` on inputs violating multiple conditions simultaneously; start from a valid fixture and mutate **one intentional factor**.

## 5. Testing across system layers

### 5.1. Unit tests: does the policy decide accurately?

Run `evaluatePolicy` in a fast test suite without HTTP or databases. Focus on:

- Outcomes for every allow rule, deny rule, and default rule.
- Interactions between roles, scopes, ownership, classification, member status, and tenants.
- Precedence rules: global prohibition checks must execute before allow branches; never let an admin branch "shortcut".
- Missing values, mistyped values, unknown enums, attribute-fetch errors (via normalized layers), boundary timestamps, and combined multi-rule results.
- Verifying a single evaluation causes no side effects and avoids real wall clocks or randomness when determinism is required.

When using engines like OPA/Rego, Cedar, or another DSL, run fixture suites against the **actual deployed engine and policy version**, because a mirrored implementation in application code may differ in handling `undefined`, collections, rule ordering, or result combining.

### 5.2. Integration tests: does the real PEP block requests?

Stand up a test API with isolated data across `tenant_A` and `tenant_B`. Send requests through the **exact middleware, routers, services, repositories, policy adapters, and authentication mechanisms** intended for production. Example checks:

~~~text
GET    /documents/doc_A        -> 200 when authorized to read
GET    /documents/doc_B        -> 403 or 404 per existence-hiding policy
PATCH  /documents/doc_A        -> 403 if editor is not owner
DELETE /documents/doc_A        -> 403 if admin lacks step-up MFA
GET    /documents             -> results contain only readable documents
POST   /documents/export       -> exported file contains no out-of-scope data
~~~

Status codes depend on API contracts; missing/expired/wrong-audience tokens usually yield `401`, whereas **valid tokens lacking permissions** yield `403`. Returning `404` can hide document existence; check consistency, including response timing or metadata that might leak sensitive details.

Also verify **side effects**, not just HTTP status: responses for denied requests must not modify databases, enqueue jobs, emit events, send notifications, or generate export files. For permitted actions, verify the exact target record changed. Test lists with pagination, sorting, filtering, search, aggregates/counts, and exports; restricted data must never leak via total counts or autocomplete suggestions when those fall within protected scope.

### 5.3. End-to-end, batch, and secondary paths

Audit every path touching resources, not only "primary" endpoints: REST/GraphQL, WebSockets, download URLs, attachments, batch updates, imports/exports, background jobs, retry workers, and internal APIs. Each path must have an **enforcement point** or proof that resources are filtered in a controlled data layer. Test delegation/service-account relationships and "confused deputy" risks: a broadly privileged service must never perform actions on a user's behalf exceeding that user's permissions when acting as a delegate.

When data changes between check time and update time, test race/TOCTOU scenarios: permissions or object status can be revoked prior to writes. Use transactions, write preconditions, or suitable synchronization strategies to maintain specified invariants.

## 6. Security invariant testing and generative testing

An **invariant** is an assertion that must hold across many input combinations rather than a single example:

- **Tenant isolation:** for a subject holding memberships only in `tenant_A`, every `tenant_B` resource must be denied—even if the role is `tenant_admin` and the token carries broad scopes.
- **Scope restriction:** removing a required scope while keeping other attributes fixed must never flip `DENY` into `PERMIT`.
- **Suspension:** suspended users or inactive memberships must never receive `PERMIT`.
- **Clearance:** `restricted` documents must never be allowed when clearance is insufficient, even if the subject owns the object.
- **No matching rule:** unrecognized roles/actions must be denied.
- **Consistent enforcement:** given identical subject/action/resource/context and policy version, equivalent entrypoints must reach consistent decisions.

Apply **property-based testing** to generate diverse combinations of roles, tenants, actions, and states against invariants, alongside fuzzing malformed schema inputs. Use controlled data, reproducible seeds, and bounded generation so failures are reproducible. Random generation complements—never replaces—an approved decision table.

**Mutation testing** measures test-suite strength by deliberately flipping an operator in a copy of policy code (e.g., `===` to `!==` in a tenant check, or removing a `recentMfa` check). If the test suite stays green, you are missing cases capable of catching false grants. Never deploy mutated policies to live environments.

## 7. Testing failure modes, permission changes, and caching

| Event | What to verify |
| --- | --- |
| PIP/database timeout or error | PEP denies or fails safely; never grants access because attributes are missing. |
| PDP disconnected or policy unavailable | Never allows by default; fallback behavior is specified, bounded, and tested. |
| User stripped of role or membership | Updated rights take effect within committed SLA; live access tokens do not extend privileges past design limits. |
| Policy shifts from v4 to v5 | New decisions match specification; rollbacks restore the exact version and refresh caches. |
| Cache key lacks tenant/action/resource/version | Tests confirm no cross-context reuse of `PERMIT`. |
| Revocation event arrives late or out of order | System does not reinstate old rights outside accepted consistency windows. |
| Valid token with wrong audience, expired, or forged | Auth middleware rejects before policy evaluation; authz tests do not mask authn bugs. |
| Input has `null`, unknown enum, unsupported role | Fails safely without 500 errors leaking internals or accidentally granting access. |

**Especially for caching:** test along subject × tenant × action × object × policy version × mutable attributes. Cached `PERMIT` entries require proper keys and expiration/invalidation; after revoking membership or updating policies, tests must prove stale results stop granting access within the defined SLA. Never assume roles embedded inside JWTs stay fresh.

If policies depend on business hours or authentication timestamps, inject a **clock** into the policy layer and test exact boundary intervals. If policies depend on network address, device, or location, specify which attributes are trustworthy, who provides them, and how unavailability is handled; never trust unverified client-supplied headers.

## 8. Managing tests as policies evolve

Authorization policies evolve alongside products, customers, and compliance rules. For each change, assemble a linked **evidence package**:

1. **Requirements/specification:** who may do what, on which resource types, with what exceptions; default-deny and rule-combining definitions.
2. **Policy version + schema:** version identifier, required attribute list, authoritative sources, and effective-time contract.
3. **Decision table:** tests for allows, denies, boundary cases, missing attributes, multiple tenants, and varied access paths.
4. **Regression results:** run existing and new tests against the candidate policy, explaining every `DENY → PERMIT` and `PERMIT → DENY` flip.
5. **Deployment evidence:** integration API tests, staged rollout/rollback checks, decision monitoring, and investigation audits.

Keep test fixtures alongside policy management or bound to policy versions in the repository; policy review processes must review tests too. Never bulk-update expected outputs just to turn tests green: every newly granted allow requires business rationale and approval.

### 8.1. Analyzing decision diffs across versions

Example of running the same sanitized historical request set across policy v4 and v5:

| Input | v4 | v5 | Review treatment |
| --- | --- | --- | --- |
| Viewer reads `internal` document in same tenant | PERMIT | PERMIT | Unchanged |
| Editor updates someone else's document | DENY | DENY | Unchanged |
| Admin reads `restricted` without clearance | DENY | PERMIT | **Privilege expansion**: requires rationale and approval |
| Suspended member reads document | DENY | DENY | Security invariant preserved |

**Diff tests**/golden tests uncover unintended shifts. Still, old expected results could have been buggy or requirements may have changed; policy owners must evaluate them rather than treating snapshots as infallible truth.

During rollouts, you can **shadow evaluate** a new policy to compare decisions without enforcing new grants. All live requests must still follow the active policy; record selective diff statistics without logging sensitive data. Before enabling the new policy, verify PEP/PIP schema compatibility, caching behavior, and rollback readiness.

### 8.2. Integrating tests into pipelines

~~~mermaid
flowchart LR
    PR[Policy change + tests] --> S[Schema, lint, validate]
    S --> U[Unit / decision table]
    U --> I[Integration / enforcement]
    I --> D[Diff / permission-change review]
    D --> G{Approved?}
    G -->|Yes| R[Staging / canary / audit]
    G -->|No| B[Block release]
~~~

- **Pull request:** automatically run fast tests, schema checks, core invariants, and decision diffs. New grants require appropriate reviewers.
- **Staging:** run against isolated simulated tenants and objects; test endpoints, attribute migrations, and caches.
- **Release:** monitor evaluation errors, anomalous `DENY`/`PERMIT` rates, PDP latency, and mismatched decisions. Ramp or halt rollout per approved procedures; rollbacks must have verification tests.
- **Post-release:** store audits with safe subject identifiers, action, relevant resource/tenant, policy version, decision/reason code, and request ID. Avoid logging raw tokens or sensitive data.

Metrics like "rule coverage" or "100% branch coverage" alone do not prove security. Greater assurance comes from **covering requirements, denial paths, real execution paths, permission diffs, and multi-tenant invariants**.

## 9. Practical exercise: writing a policy test suite

**Assignment:** implement the specification in section 3 for a document management API. Create at least two tenants, three users with distinct roles, documents with different owners, one `restricted` document, and one `archived` document. Use server-supplied attributes instead of client-sent roles/tenants.

Execute in order:

1. Complete a decision table with at least 12 tests, including **PERMIT** cases for every supported action, **DENY** cases for every constraint, and at least two cross-tenant tests.
2. Write unit tests for the policy using independent fixtures; assert both effect and reason codes for critical denials.
3. Write HTTP integration tests for read/update/delete; verify responses, database state, and audits; add tests for list, search, or export to prevent secondary-path leaks.
4. Change a member's role after issuing a token, then test behavior while caches and tokens remain valid; compare against chosen revocation latency commitments.
5. Temporarily remove the tenant check in one branch of the policy inside a test environment; confirm at least one test fails, then restore the correct policy.
6. Modify one rule to broaden permissions, generate a decision diff, and explain why the change is valid or must be rejected during review.

**Passing criteria:** all allowed cases match spec; all prohibited cases are denied; zero side effects on blocked requests; no cross-tenant data visible in list/search/export; tests catch removing tenant guards or object scopes; policies and tests tie to an approved version.

### Self-check questions

**1. A unit test shows the PDP returns DENY when reading another tenant's document. Is that sufficient proof against BOLA?** No. You must test PEPs across endpoints and secondary paths (lists, exports, background jobs) to catch paths that bypass or mis-enforce decisions.

**2. If a role change breaks many golden tests, should all expected outputs simply be updated to the new results?** No. Compare against business requirements and explicitly approve every permission-expanding shift, especially flips from DENY to PERMIT.

**3. Why should a cross-tenant test start from a fixture that is otherwise permitted to read?** When every other condition is valid, changing only the resource's tenant and observing DENY clearly isolates the tenant boundary; a fixture that also lacks scope might be denied for an unrelated reason.

**4. When a token carries an admin role that was just revoked, what should be tested?** Test effective permissions against live authoritative sources, cache/token expiration behavior, and committed revocation windows; verify sensitive actions do not rely on stale roles past acceptable bounds.

**5. When the PIP fails to return membership, what is the safe outcome?** Deny access. The API may return an appropriate error code per contract, yet must never turn missing data or PDP/PIP failures into an allow decision.

## 10. Core principles to remember

A strong **policy test** suite must answer three questions: **are the rules right**, **does the system enforce them on every execution path**, and **when entitlements, resources, or policy versions change, do security invariants hold**? Start from an explicit specification, use decision tables covering both PERMIT and DENY, test RBAC/ABAC alongside per-object and per-tenant rights, pin inputs for reproducibility, and run real integration checks prior to release. The overarching rule is **default deny, enforce on the server, and never let unverified inputs decide access**.

### References

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — principles for server-side enforcement, least privilege, deny by default, and authorization testing.
- [OWASP API Security Top 10 — API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) — object-level authorization checks.
- [NIST SP 800-162: Guide to Attribute Based Access Control (ABAC)](https://csrc.nist.gov/pubs/sp/800/162/final) — attribute-based access decision model.
- [Open Policy Agent — Policy Testing](https://www.openpolicyagent.org/docs/policy-testing) — examples of policy testing with OPA/Rego.

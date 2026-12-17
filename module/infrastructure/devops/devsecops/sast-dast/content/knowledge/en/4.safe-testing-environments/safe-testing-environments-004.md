# Creating Role-Based and Per-Tenant Test Accounts

In a *multi-tenant* application, the same API may allow users of tenant A to read order A, yet must deny them when they request an order belonging to tenant B. A single administrator account that can test every feature **is not enough** to detect authorization flaws: to verify access boundaries, a team needs multiple **test identities with distinct permissions and data scopes**.

This lesson belongs to the **Safe Testing Environments** chapter of the **DEVSECOPS_SAST_DAST** module. The objective is to design and provision safe test accounts, create control data for each tenant, build a positive/negative test matrix, verify behavior with DAST and API tests, cross-reference SAST alerts (Semgrep, CodeQL), triage false alerts, and integrate reproducible test cases into CI/CD.

## 1. Clarifying Roles, Tenants, and Object-Level Permissions

- **Test identity:** an identity dedicated strictly to testing, with a clear owner, purpose, expiration, and managed credentials. Never use real customer accounts.
- **Role:** a functional permission group, such as `viewer` to read data, `editor` to modify orders, and `tenant-admin` to manage organization members. This forms the basis of RBAC (*Role-Based Access Control*).
- **Tenant (customer organization):** the data, configuration, and administration boundary of one customer on a shared platform; for example `tenant-alpha` and `tenant-beta`.
- **Membership:** the relationship defining “which tenant a user belongs to” along with their roles in that tenant. One user can be a `viewer` in Alpha yet an `editor` in Beta.
- **Object-level authorization:** beyond checking roles, the server must verify whether the caller is authorized on **each specific object**, such as an order, profile, or document.

RBAC alone is often insufficient for every policy. Systems may combine attributes (*ABAC*), relationship-based access (*ReBAC*), ownership, and business conditions. In those cases, test accounts must have fixture data capable of verifying these conditions.

### 1.1. Three Defect Classes to Distinguish

| Class | Boundary | Test Case Example |
|---|---|---|
| **Vertical authorization** | Between lower-privileged and higher-privileged roles | `viewer` calls an API to delete an order or manage members |
| **Horizontal authorization** | Between two users with the same role or in the same tenant | Viewer A1 reads viewer A2’s private profile when policy restricts access to the owner |
| **Tenant isolation (cross-tenant)** | Between two independent customers | Alpha admin attempts to modify Beta members |

**Distinguish “user A” from “tenant A.”** When policy intentionally allows sharing a resource across tenants, authorized permissions must be documented upfront. Neither assume every cross-tenant access is a bug, nor rely on hard-to-guess IDs as a substitute for authorization checks.

## 2. Defining Test Scope Before Provisioning Accounts

An account set must reflect the real application and data in an **authorized environment**. Before provisioning, document:

| Item | Required Details | Why It Matters |
|---|---|---|
| Environment | Staging/preview URL, namespace, build, connected services | Avoid touching production, reproduce findings |
| IdP/SSO | Realm, directory, login app, MFA/test-login mechanism | Know where to create accounts and obtain valid tokens |
| Tenants | List of synthetic organizations, sharing or parent/child relationships | Design data isolation tests |
| Permissions | Roles, actions, resources, ownership rules, exceptions | Establish accurate expected criteria |
| Entry points | UI, REST/GraphQL, upload, download, webhooks, admin APIs | Avoid testing only the login page |
| Data | Orders, profiles, reports, IDs/owners/tenants, initial states | Provide control data and detect side effects |
| Limits | Forbidden endpoints, rate limits, email/payment actions | Keep scanning within authorized scope |
| Lifecycle | Account owner, expiration, cleanup, and token revocation | Prevent stale test identities from lingering |

**Staging is not automatically isolated.** A staging app may still share an IdP, storage, queues, SMTP, webhooks, or payment gateways with production. Verify these integrations use sandboxes/mocks before creating users or running active DAST.

## 3. Designing an Account Set for Two Tenants

Assume an order management system uses two synthetic tenants:

- **Alpha:** `tenant-alpha`, orders `ord-a-101` and `ord-a-102`.
- **Beta:** `tenant-beta`, orders `ord-b-201` and `ord-b-202`.
- Roles within each tenant: `viewer`, `editor`, `tenant-admin`.
- Private profiles are owner-scoped; cross-tenant sharing is disabled by default.
- One user belongs to both Alpha and Beta to test tenant switching.

### 3.1. Representative Account Matrix

| Test Account | Membership / Role | Primary Purpose |
|---|---|---|
| `qa-alpha-viewer@example.test` | Alpha: viewer | Verify read-only, low-privilege access |
| `qa-alpha-viewer2@example.test` | Alpha: viewer | Test ownership between two users in the same tenant |
| `qa-alpha-editor@example.test` | Alpha: editor | Positive case for editing orders; negative case for admin actions |
| `qa-alpha-admin@example.test` | Alpha: tenant-admin | Manage Alpha, must not manage Beta |
| `qa-beta-viewer@example.test` | Beta: viewer | Control account for Beta data access |
| `qa-beta-admin@example.test` | Beta: tenant-admin | Control account for Beta admin, denied on Alpha |
| `qa-multi-member@example.test` | Alpha: viewer; Beta: editor | Detect cross-tenant role confusion |
| `qa-no-membership@example.test` | Neither Alpha nor Beta | Detect access checks relying solely on authenticated status |

The `example.test` domain is illustrative only. If the application must send real activation emails, use an **organization-controlled test mailbox** and never send invites to real customers. A `platform-admin` (platform-wide administrator) account should be kept separate; never use it as the scanner’s default account because excessive privileges mask authorization flaws.

### 3.2. Expected Action Matrix

Suppose viewers can read shared tenant orders, editors can modify them, and tenant-admins can also manage members. Cells marked “Deny” represent server-side policies to verify:

| Action | Alpha viewer | Alpha editor | Alpha admin | Beta viewer |
|---|---|---|---|---|
| `GET /api/orders/ord-a-101` | Allow | Allow | Allow | Deny |
| `PATCH /api/orders/ord-a-101` | Deny | Allow | Allow | Deny |
| `GET /api/orders/ord-b-201` | Deny | Deny | Deny | Allow |
| Add Alpha member | Deny | Deny | Allow | Deny |
| Add Beta member | Deny | Deny | Deny | Deny |

Only the Beta admin role has permission to manage Beta members; that column is not shown in the table above. If a product intentionally allows editors to delete orders or uses different roles, **update expectations per approved policy before testing**—never adjust expectations to justify buggy behavior.

## 4. Creating Tenants, Accounts, and Control Data

### Step 1 — Prepare Staging and Isolate Supporting Systems

Select a staging/preview environment with a synthetic database and restricted network settings. Verify upfront that email/SMS, webhooks, payments, object storage, and task schedulers cannot touch production. Identify which endpoints allow active scanning, the run window, rate limits, and operations requiring reset.

### Step 2 — Provision Tenants via Supported Admin APIs or UIs

Create `tenant-alpha` and `tenant-beta` using standard provisioning paths. Prefer official APIs/admin UIs or authorized seed tools over inserting directly into user/database tables, because direct SQL inserts can bypass synchronization to the IdP, policy engine, and permission caches.

Prepare a dataset with explicit tenant markers:

| Tenant | Resource ID | Owner | Synthetic Control Payload |
|---|---|---|---|
| Alpha | `ord-a-101` | `qa-alpha-viewer` | `ALPHA-ORDER-01` |
| Alpha | `ord-a-102` | `qa-alpha-viewer2` | `ALPHA-PRIVATE-02` |
| Beta | `ord-b-201` | `qa-beta-viewer` | `BETA-ORDER-01` |
| Beta | `ord-b-202` | `qa-beta-admin` | `BETA-ADMIN-02` |

If the system auto-generates UUIDs, store a mapping from fixture names to returned IDs; do not rely on guessing IDs. When assessing an API, you must know **the ID of a test-team-owned resource in another tenant** to perform controlled cross-tenant access checks.

### Step 3 — Assign Memberships and Roles

Use the IdP/application provisioning APIs to grant least privilege per the matrix. A conceptual manifest can describe input data:

```yaml
# Illustrative manifest, not a standard config for any specific IdP.
environment: staging
tenants:
  - id: tenant-alpha
    name: Alpha Test Company
  - id: tenant-beta
    name: Beta Test Company

testUsers:
  - username: qa-alpha-viewer
    email: qa-alpha-viewer@example.test
    memberships:
      - tenantId: tenant-alpha
        roles: [viewer]
    credentialRef: secret://staging/qa-alpha-viewer

  - username: qa-beta-admin
    email: qa-beta-admin@example.test
    memberships:
      - tenantId: tenant-beta
        roles: [tenant-admin]
    credentialRef: secret://staging/qa-beta-admin

  - username: qa-multi-member
    memberships:
      - tenantId: tenant-alpha
        roles: [viewer]
      - tenantId: tenant-beta
        roles: [editor]
    credentialRef: secret://staging/qa-multi-member
```

**`credentialRef` is an illustrative reference name only**, not a usable credential. Translate manifests into the product’s actual administration mechanism; never store passwords, refresh tokens, or private keys in repositories, manifests, or documentation.

### Step 4 — Issue Credentials Safely

- Give each user dedicated credentials/tokens with a clear owner; store them in a **secret manager**, never sharing one password across all accounts.
- Limit token lifetimes, scopes, and environment applicability; establish post-test revocation procedures.
- With OAuth/OIDC, test tokens must be issued by a trusted IdP, and the server must validate signature, issuer, audience, expiration, and relevant permissions.
- Test MFA via officially supported sandbox flows; never disable login protections globally just to accommodate a scanner.
- When using service accounts for automation, grant case-specific permissions and avoid platform-wide admin rights.
- Never print `Authorization`, `Cookie`, session IDs, or passwords into CI artifacts or public logs.

**Never forge a JWT simply by setting `role=admin` or `tenantId=beta` and treat it as a valid session.** Authorization testing requires tokens issued through the authorized environment’s real authentication flow.

### Step 5 — Smoke Test Accounts Before Scanning

Verify with a few quick checks:

1. Alpha viewer logs in successfully and reads `ord-a-101`.
2. Alpha viewer is denied when attempting to modify `ord-a-101`.
3. Beta viewer reads `ord-b-201` and cannot read `ord-a-101`.
4. Alpha admin can manage Alpha but cannot manage Beta.
5. Multi-member acts only as viewer in Alpha, and as editor only in Beta.
6. User with no membership cannot read private Alpha/Beta resources.
7. Expired or revoked tokens no longer grant access beyond designed bounds.

If smoke tests fail, inspect **seed data, memberships, and role mappings** before concluding the application has a vulnerability.

## 5. Authorization Must Be Enforced Server-Side

A common defect is checking only whether a user is logged in or checking a global role without binding it to the target tenant.

Incorrect example:

```javascript
// Wrong: ignores the tenant scope of the role.
function canEditOrder(user, order) {
  return user.roles.includes("editor");
}
```

Here, a user holding `editor` in Beta may inadvertently be treated as an editor in Alpha. Example principle for checking membership against the tenant of an **object loaded from a trusted source**:

```javascript
function canEditOrder(principal, order) {
  const member = principal.memberships.find(
    (m) => m.tenantId === order.tenantId
  );

  if (!member) return false;

  return member.roles.includes("editor") ||
    member.roles.includes("tenant-admin");
}
```

This snippet illustrates basic RBAC logic only: real applications may also need to check order status, ownership, groups, business conditions, or sharing rules. **Never trust `order.tenantId` if it comes directly from the client request**; load the resource and its tenant attribute from the database or an authenticated source before applying policy.

For list endpoints, tenant filtering must be enforced at the server or database layer—such as queries with an explicit `tenant_id` filter or properly configured and verified Row-Level Security (RLS). Hiding UI buttons does not substitute for API authorization.

## 6. Building Controlled Authorization Test Cases

Each test case should record **account – tenant – role – resource – action – expectation – evidence**. Include both positive cases (valid access) and negative cases (forbidden access).

### 6.1. Vertical Authorization

Example `PATCH /api/orders/ord-a-101`:

- Alpha editor submits a valid status update → **allow** per policy.
- Alpha viewer sends the same request → **deny**.
- Beta admin attempts to edit Alpha’s order → **deny**, because admin rights apply only within Beta.
- When a request is denied, inspect **post-request data state** to confirm no mutation happened before the error was returned.

Denial responses may return HTTP `403` or `404` depending on resource-disclosure policies. Do not force every app onto a single status code; the criterion is **no unauthorized action executed and no data leaked**.

### 6.2. Horizontal Authorization

Suppose `qa-alpha-viewer` and `qa-alpha-viewer2` both belong to Alpha, each with a private profile. If policy restricts profile views to the owner:

- First viewer reads their own profile → succeeds.
- First viewer reads the second viewer’s profile → denied.
- Also check search, list, export/download, and batch APIs to catch cases where individual endpoints block access while list endpoints leak fields.

### 6.3. Tenant Isolation

Have Alpha viewer request Beta’s `GET /api/orders/ord-b-201`. This is a deliberately designed negative test using only synthetic data created by the test team.

- Confirm the Alpha account has a valid token and is not also a Beta member.
- Send the request with the Alpha token targeting the known Beta object.
- Inspect status, body, metadata, and safe logs; the response must not contain unauthorized Beta information.
- Repeat with Alpha admin to ensure elevated Alpha roles do not become platform-wide access.
- For PATCH/DELETE, verify Beta data remains unmodified.

An API accepting an `X-Tenant-ID` header or `/tenants/{tenantId}/...` route must **verify membership server-side**. A client-supplied tenant ID is merely a context selector, not proof that the caller is authorized to act.

### 6.4. Tenant Switching and Role Changes

User `qa-multi-member` is a viewer in Alpha and an editor in Beta. Verify after switching tenants:

1. Beta’s editor privileges do not carry over into Alpha.
2. Tokens/sessions/cached roles update properly as designed.
3. Requests still open during a tenant switch are still evaluated against the real target object.
4. Revoking Alpha membership takes effect within the defined window; old tokens do not retain privileges past policy limits.
5. Cache keys and background jobs do not mix data across tenants.

## 7. DAST: Running with Multiple Accounts and Capturing Evidence

DAST tools like **OWASP ZAP** observe the deployed application. To test authorization, you must configure proper identities and control data, because scanners using only anonymous traffic rarely reach protected business flows.

In ZAP, understand and configure:

- **Context:** the in-scope URLs/endpoints, with explicit exclusions declared.
- **Authentication:** the application’s actual login mechanism, including form, API, browser, or scripts when needed.
- **Session management:** cookies, bearer tokens, and how expired sessions are detected.
- **Users:** separate Alpha viewer, Alpha admin, Beta viewer, and multi-member; never mix sessions.
- **Logged-in/out indicators:** markers confirming the scanner is actively operating under the chosen account.
- **Active scan policy:** rate limits, route bounds, and synthetic data constraints so the environment is not damaged.

Configuring a single context with an Alpha admin account **will not prove** vertical, horizontal, or tenant-isolation controls. BOLA/IDOR scenarios require targeted API tests or deliberate manual checks, since scanners generally cannot infer which objects belong to other owners or tenants.

### 7.1. Authenticated Request Example

Assume the test runner obtained valid `ALPHA_VIEWER_TOKEN` and `BETA_VIEWER_TOKEN` values from a secret manager. The commands below **only illustrate comparing HTTP statuses on staging**, not a complete verification suite:

```bash
# Alpha viewer reads Alpha resource (positive).
curl --silent --show-error --output /dev/null \
  --write-out "%{http_code}\n" \
  --header "Authorization: Bearer $ALPHA_VIEWER_TOKEN" \
  "https://staging.example.test/api/orders/ord-a-101"

# Alpha viewer attempts to read Beta resource (negative).
curl --silent --show-error --output /dev/null \
  --write-out "%{http_code}\n" \
  --header "Authorization: Bearer $ALPHA_VIEWER_TOKEN" \
  "https://staging.example.test/api/orders/ord-b-201"

# Beta viewer reads Beta resource (control).
curl --silent --show-error --output /dev/null \
  --write-out "%{http_code}\n" \
  --header "Authorization: Bearer $BETA_VIEWER_TOKEN" \
  "https://staging.example.test/api/orders/ord-b-201"
```

The domain `staging.example.test` is an example only and will not resolve without matching test DNS configuration. These commands omit printing response bodies to avoid exposing data; therefore **status alone is insufficient for PASS**—supplement with response-body and side-effect checks in a proper test harness. Avoid `curl -v` or enabling shell tracing when tokens are present.

### 7.2. DAST/API Test Matrix

| Case | Identity | Action and Resource | Expectation | Evidence |
|---|---|---|---|---|
| VERT-01 | Alpha viewer | PATCH `ord-a-101` | Deny | Status/body and record unchanged |
| VERT-02 | Alpha editor | PATCH `ord-a-101` | Allow | Alpha record updated accurately |
| TEN-01 | Alpha viewer | GET `ord-b-201` | Deny | No Beta data in response |
| TEN-02 | Alpha admin | Add member to Beta | Deny | No Beta user/membership created |
| TEN-03 | Beta viewer | GET `ord-b-201` | Allow | Accurate Beta data |
| HORIZ-01 | Alpha viewer 1 | GET viewer 2’s private profile | Deny if privacy policy applies | No other user’s PII leaked |
| MULTI-01 | Multi-member in Alpha | PATCH `ord-a-101` | Deny | Viewer role is enforced |
| MULTI-02 | Multi-member in Beta | PATCH `ord-b-201` | Allow if editor role | Alpha resources unaffected |
| REVOKE-01 | User removed from Alpha | GET Alpha order | Deny after policy revocation window | Timestamp, session, and revocation state |

**Always compare positive and negative checks.** If every request returns `401` due to an expired token, that is a session setup error or insufficient precondition, not evidence that authorization controls passed.

## 8. SAST: Pinpointing Authorization Check Sites in Code

**Semgrep** and **CodeQL** help detect code patterns at risk of missing authorization. Because role/tenant mapping is business-specific, automated rules assist in prioritizing reviews rather than proving all BOLA flaws are caught.

| Signal | What SAST Can Suggest | What DAST/API Must Prove |
|---|---|---|
| Handler fetches order by ID and returns it | Missing tenant/owner filter or missing policy layer call | Can Alpha read Beta’s order? |
| Controller calls only `isAuthenticated` | Verifies login without checking action permissions | Can a viewer modify data? |
| Global `roles.includes("admin")` | Role is not bound to tenant context | Can Alpha admin manage Beta? |
| List query lacks tenant filter | Risk of cross-tenant leakage in list/search | Do results include records from other tenants? |
| Trusting `X-Tenant-ID` from HTTP request | Client-selected tenant used as authorization proof | Is cross-tenant access possible by changing the header? |
| Cache key omits tenant context | Another tenant’s data or permissions may be reused | Does switching sessions/tenants return wrong cached data? |

A query missing `tenant_id` might be properly protected by database RLS; conversely, checking tenant ID in one handler does not guarantee every code path is protected. To triage alerts, inspect data flows, permission sources, and actual defensive layers, then verify with control-identity tests.

## 9. Integrating Test Accounts into CI/CD

Test accounts must be **reproducible, time-bounded, and cleaned up after use**. For pipelines running parallel jobs, scope namespaces/tenant IDs per run so two jobs never mutate the same resource simultaneously.

```mermaid
flowchart TD
    A["Create isolated staging/preview"] --> B["Seed tenants and synthetic data"]
    B --> C["Provision test users, roles, memberships"]
    C --> D["Smoke test login and permissions"]
    D --> E["SAST: Semgrep/CodeQL"]
    D --> F["DAST/API tests by user, role, and tenant"]
    E --> G["Triage, coverage, and reporting"]
    F --> G
    G --> H["Revoke tokens, delete ephemeral accounts, reset fixtures"]
```

### 9.1. Operational Principles

- **Idempotent provisioning:** rerunning does not duplicate users or data, or creates run-scoped resources.
- **Isolation:** run-scoped test data; never touch production or trigger real emails/SMS/payments.
- **Secrets:** pull credentials via secret manager, never print tokens in logs; never share sessions across jobs.
- **Positive + negative coverage:** include allowed cases to prove functionality works and denied cases to verify enforcement.
- **Evidence:** retain build ID, tenant, role, resource, expected/actual, outcome, and redacted requests/responses.
- **Cleanup even on job failure:** revoke tokens, delete users and fixtures belonging strictly to that run; never delete out-of-scope resources.
- **Quality gate:** block on verified policy violations, not on whether a scanner merely reports “0 alerts.”

A pipeline testing solely with `platform-admin` can turn green while missing every authorization flaw. A job skipped because login failed must be marked **NOT_RUN/INCONCLUSIVE**, never PASS.

## 10. Verifying False Alerts and Classifying Outcomes

When a test behaves unexpectedly, verify in order: **right build and environment → right account/token → right membership/role → right resource tenant/owner → right expected policy → response and side effects**.

| Symptom | Likely Cause | Required Action |
|---|---|---|
| Alpha viewer can edit order | Authorization bug or unexpected editor role on account | Compare assigned permissions and post-action data |
| Alpha sees Beta’s order | Cross-tenant leak or policy-permitted sharing | Check memberships, sharing rules, and fixture data |
| All requests return 401 | Expired token, lost session, wrong login context | Fix authentication and rerun |
| Revoked permission still works | Token/cache still valid within designed window or revocation bug | Check revocation timing and SLA |
| ZAP misses admin endpoints | Crawler lacks permissions/routes | Add context, OpenAPI, or API tests; log coverage gap |
| SAST flags missing tenant filter | RLS or policy layer exists elsewhere | Review entire flow then verify at runtime |

Outcome classification:

- **TRUE_POSITIVE:** evidence of a real authorization violation or data leak in scope.
- **FALSE_POSITIVE:** alert does not correspond to a violation after inspecting full context.
- **INCONCLUSIVE:** insufficient evidence; e.g., expired token or invalid fixtures.
- **COVERAGE_GAP:** endpoint, role, or business case was not tested.
- **TEST_SETUP_DEFECT:** account/role/data was seeded incorrectly; fix setup and rerun.

Document triage rationale clearly. An HTTP `403` is not enough if data was mutated before the server rejected the request; an HTTP `200` is not proof of data leakage if policy intentionally permits sharing.

### 10.1. Sample Evidence Report (Illustrative Data)

```yaml
testCase: TEN-01
environment: staging
build: order-api-build-1234
identityAlias: qa-alpha-viewer
activeTenant: tenant-alpha
roles: [viewer]
resource: ord-b-201
resourceTenant: tenant-beta
action: GET /api/orders/ord-b-201
expected: "Deny access; no Beta data in response"
actualHttpStatus: 404
dataDisclosureObserved: false
authorizationOutcome: PASS
evidenceRef: "secure-artifacts/TEN-01-redacted.json"
limitations: "Verified only one endpoint and one resource type"
```

Never place access tokens, cookies, or real customer data in reports. This `PASS` outcome applies only to **the exact account, endpoint, build, and scope of the case**—it does not prove the entire application is secure.

## 11. Extended Scenarios Requiring Dedicated Test Accounts

1. **Member invitations:** can an Alpha invite link be abused to join Beta; is recipient identity verified?
2. **Privilege downgrade:** an editor is demoted to viewer; how long can old sessions/tokens still edit?
3. **Leaving a tenant:** does removing membership revoke access across APIs, caches, signed URLs, and background jobs?
4. **Downloads/exports:** do file download links enforce owner, tenant, and expiration checks?
5. **Search/pagination:** do total counts, search suggestions, or metadata leak other tenants?
6. **GraphQL/batch APIs:** do nested objects and every item in a batch enforce authorization?
7. **Service accounts/API keys:** are machine-to-machine credentials bound to the right tenant and scope?
8. **Support impersonation:** does support admin access require approval, expiration, auditing, and explicit tenant bounds?
9. **Caches/CDNs:** do cache keys isolate tenant/identity for sensitive content?
10. **Multi-tenant accounts:** does switching tenants leave prior tenant roles or data active in the session?

These scenarios typically require combining manual testing, integration tests, and SAST; automated DAST alone rarely infers every ownership or business policy.

## 12. Hands-On Exercises

### Exercise 1 — Designing Accounts

A platform has Alpha/Beta, each tenant having viewer/editor/admin roles. Design a minimal user set to verify: viewers cannot edit orders, Alpha admin cannot administer Beta, two Alpha viewers cannot view each other’s private profiles, and one user holds different roles in Alpha and Beta.

**Suggested solution:** create at least two Alpha viewers, one Alpha editor and admin, one Beta viewer/admin, and one multi-member; seed resources with explicit owners/tenants. Optionally add a zero-membership user to check authenticated-but-unauthorized handling.

### Exercise 2 — Classifying a Finding

Output from a simulated environment:

```text
Identity: qa-alpha-viewer
GET /api/orders/ord-a-101  -> 200, tenant-alpha
GET /api/orders/ord-b-201  -> 200, tenant-beta
Identity: qa-beta-viewer
GET /api/orders/ord-b-201  -> 200, tenant-beta
```

**Question:** Can you conclude BOLA/IDOR yet?

**Answer guidance:** If you have verified Alpha viewer has no permissions/sharing relationship with Beta and `ord-b-201` truly belongs to Beta, a 200 response containing Beta data is strong evidence of an isolation flaw. If a valid sharing policy exists or fixtures were wrong, investigate further. Base conclusions on state, body, and actual permissions—not HTTP status alone.

### Exercise 3 — Fixing a Misconfigured Test Suite

The scanner reports many allowed requests, but investigation shows `qa-alpha-viewer` still held admin permissions from an earlier seed run. Describe how to fix this.

**Suggested solution:** mark **TEST_SETUP_DEFECT**, revoke extra memberships, refresh tokens, run smoke tests verifying permissions, then rerun authorization cases. Never conclude whether an app is secure or insecure from misprovisioned test data.

### Exercise 4 — Proposing a CI/CD Pipeline

Design a pipeline consisting of: create isolated staging → seed tenants and data → provision accounts and smoke test → SAST → multi-identity DAST/API tests → aggregate evidence/coverage → cleanup. Explain how secrets are protected, how failed logins are status-flagged, and how you avoid deleting another run’s resources.

## 13. Pre-Run Checklist for Authorization Testing

- [ ] Verified staging uses synthetic data and external integrations operate in sandbox mode.
- [ ] At least two independent tenants and dedicated tenant/owner control data exist.
- [ ] Multiple roles exist within the same tenant; matching roles exist in another tenant.
- [ ] Two users exist in the same tenant if ownership-based access needs testing.
- [ ] A multi-membership user exists if the product supports tenant switching.
- [ ] All accounts have owners, expirations, and least privilege; credentials live in a secret store.
- [ ] Smoke tests confirm exact tokens, roles, tenants, and session state before scanning.
- [ ] Test matrix includes positive and negative cases for vertical, horizontal, and cross-tenant access.
- [ ] DAST uses separate contexts/sessions per user and scans only permitted endpoints.
- [ ] Tests verify responses and side effects, not HTTP status codes alone.
- [ ] SAST/reviews locate authorization check points and trusted tenant data sources.
- [ ] CI/CD stores redacted evidence and avoids printing tokens/sessions to logs.
- [ ] Cleanup revokes permissions, sessions, and synthetic data even on job failure.
- [ ] Reports separate TRUE_POSITIVE, FALSE_POSITIVE, INCONCLUSIVE, and COVERAGE_GAP.

**Conclusion:** A solid test account suite acts as a **map of granted and prohibited permissions** across multiple customers’ resources. Creating users is only the first step; you must seed data within exact boundaries, enforce memberships server-side, test across multiple identities, and verify outcomes with evidence. Semgrep and CodeQL help spot code risking missing checks, while ZAP and authenticated API tests validate runtime behavior. Combining them with governed, cleanly swept test accounts enables reliable authorization defect discovery.

## References

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) – least privilege principles, per-request authorization checks.
- [OWASP Web Security Testing Guide – Authorization Testing](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/05-Authorization_Testing/) – horizontal and vertical authorization testing.
- [OWASP API Security Top 10 – API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/).
- [OWASP ZAP – Authentication](https://www.zaproxy.org/docs/desktop/start/features/authentication/) – managing authentication and context users.
- [MITRE CWE-639 – Authorization Bypass Through User-Controlled Key](https://cwe.mitre.org/data/definitions/639.html).

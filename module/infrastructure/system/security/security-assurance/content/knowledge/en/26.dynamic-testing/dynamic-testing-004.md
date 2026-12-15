# Authenticated scan

## Learning objectives

After this lesson, learners will be able to:

- Explain **authenticated scanning** in dynamic application security testing (DAST), distinguishing **unauthenticated scanning**, **scanning with an authenticated session**, and **authorization testing across roles and resources**.
- Define a clear scan scope, select **test accounts by role and tenant**, design synthetic data, enforce rate caps, and prevent destructive actions.
- Configure authentication flows compatible with **form login, cookie sessions, bearer/JWT tokens, SSO/OIDC, SAML, MFA, API keys, and mTLS** without disabling production controls.
- Verify **session freshness, logout/expiry, CSRF, redirects, token refresh, anti-automation, and true authenticated state** before, during, and after a scan.
- Build matrices testing **vertical/horizontal authorization, BOLA/IDOR, multi-tenant isolation, object ownership, and revoked permissions**, distinguishing scan outputs from negative test evidence.
- Interpret crawling/API coverage, scan limitations, false positives/negatives, DAST evidence provenance, and finding confidence levels.
- Design testing examples using **Java/Spring Boot, Spring Security, and MockMvc**, combining authenticated DAST with integration tests and runtime control reviews.
- Integrate authenticated scanning into **Secure SDLC, CI/CD, and continuous security assurance** using acceptance criteria, Claim–Argument–Evidence (CAE), YAML records, reports, and re-test triggers.

## 1. What is an authenticated scan?

An **authenticated scan** is dynamic scanning or testing of an application or API under one or more **validly authenticated contexts**. The scanner establishes or receives a test session/account, sends requests to the running application, and observes responses, behavior, security headers, session handling, input validation, and weaknesses reachable only after login.

Consider a learning platform exposing these endpoints:

```text
GET  /public/courses
GET  /api/me
GET  /api/courses/{courseId}/grades
POST /api/courses/{courseId}/grades/exports
GET  /api/exports/{exportId}/download
POST /api/admin/users/{userId}/disable
```

An **unauthenticated** scan sees public routes and login redirects/responses, never reaching grade sheets, exports, learning history, or admin UIs. An **authenticated** scan lets the scanner explore real user paths and requests. However, `teacher-a` successfully reading `course-42` grades **does not prove** `teacher-b` or another tenant is blocked from `course-42`.

Therefore, distinguish three propositions:

1. **Authentication (AuthN):** who is sending the request, and is the session/token valid?
2. **Authorization (AuthZ):** which **actions** may that principal perform on which **resources/tenants** under current conditions?
3. **Authenticated DAST coverage:** where did the scanner actually reach and what did it test under specific identities, states, and data?

**Key takeaway:** a solid authenticated scan broadens **observability**, yet **does not replace** controlled authorization testing across objects, tenants, roles, and business states.

### 1.1. Role in Security Assurance

The scope of the **SECURITY_SECURITY_ASSURANCE** service is **evidence-based evaluation** that a system satisfies security objectives, requirements, and controls from design through deployment and operations. Authenticated scanning supplies **implementation/operating behavior** evidence and connects:

```text
Threat / risk / security objective
  → Security requirement and control design
    → Authenticated scanner identity and test scope
      → Crawl/API requests + security tests
        → Evidence and coverage limitations
          → Finding / verification state
            → Remediation / re-test
              → Bounded assurance claim and ongoing monitoring
```

A scanner report stating "No High findings" speaks only to **the requests, inputs, paths, states, and rules the scanner executed**, never certifying the entire system is vulnerability-free.

### 1.2. Objectives of authenticated scanning

| Objective | What authenticated scanning provides | When supplemental evidence is needed |
| --- | --- | --- |
| **Access to protected routes** | Crawls session-gated pages/endpoints and discovers post-login inputs/flows. | When routes rely on MFA/SSO/browsers or WebSockets unsupported by crawlers. |
| **Session/authentication hygiene** | Observes login, logout, cookies, caching, token expiry, and redirects. | When session rotation, global device logout, or IdP-side controls go untested. |
| **Input/output handling** | Runs DAST rules against inputs in privileged requests. | When business validation is complex, causes side effects, or APIs are unreachable. |
| **Role-dependent paths** | Scans under multiple test principals to uncover distinct routes. | When deny-by-resource or privilege escalation must be proven via explicit tests. |
| **Runtime misconfiguration** | Observes headers, cookies, CORS, error handling, TLS in test environment. | When CDN/gateway/staging differs from production; requires effective runtime config. |
| **Vulnerability discovery** | Produces findings with request/response evidence and rule metadata. | When exploitability, root cause, and blast radius need manual review. |
| **Compliance/assurance evidence** | Test reports, auth success metrics, route coverage, and findings. | When reconciling against requirements, asset populations, and independent reviews. |

## 2. Comparing unauthenticated, authenticated, and authorization testing

| Check type | Identity/context | Easy to detect | Easy to miss |
| --- | --- | --- | --- |
| **Unauthenticated scan** | Anonymous, no session. | Public attack surface, exposed endpoints, auth redirects, default configs. | Post-login routes, deep workflow input flaws. |
| **Single-account authenticated scan** | One user with valid session in a single role/tenant. | Protected pages, inputs, and session behavior for that account. | BOLA, tenant isolation, privilege escalation when following happy paths. |
| **Multi-context authenticated scan** | Multiple isolated test users/roles/tenants. | Role-specific routes/features, differential responses, broader inspection. | Object ownership, state- or time-dependent logic lacking negative cases. |
| **Targeted authorization tests** | Explicit allow/deny principal–resource–action matrix. | BOLA/IDOR, horizontal/vertical access, cross-tenant, revoked/stateful checks. | Other input or config issues if focused purely on authZ. |
| **SAST/SCA/design review** | No runtime requests required. | Source patterns, dependency advisories, missing policy/control in design. | Runtime config, session behavior, stateful bugs. |
| **Scoped manual pentest** | Authorized tester probing workflows/assumptions. | Multi-step business abuse, chaining, logic flaws. | Does not guarantee full surface or continuous coverage. |

**Combine methods** instead of treating a scanner as "supreme evidence." Teams can use automated DAST for common regressions, integration tests to verify controls, and manual reviews for complex threats.

### 2.1. Two common misconceptions

**Misconception 1: Login returns 200 = scanner authenticated.** A `200` response may be a login page rendered with HTTP 200, an IdP redirect, or an error stub. Always verify an **authenticated sentinel** containing markers visible only for the expected user and role.

**Misconception 2: Scanner reached a resource = authorization works.** Scanners typically run with authorized accounts, so reading a resource succeeds naturally. Proving authorization requires **negative controls** using another user of the same role with a different owner/tenant or an under-privileged account.

### 2.2. Verification depth by question

| Question | Expected evidence |
| --- | --- |
| Did the scanner log in? | Identity-bound auth check, token/session freshness, authenticated-only marker. |
| Did the scanner crawl protected pages? | Route inventory, actual requests/responses under valid session, coverage comparison. |
| Did the scanner test Student and Teacher roles? | Two isolated contexts, principal/role traces, auth health check per context. |
| Was object authorization tested? | Principal–resource–action–tenant matrix and negative test results. |
| Is production protected? | Test/implementation evidence matching deployed version; effective production controls in approved scope. |

## 3. Safety conditions and authorization to scan

Authenticated scans can issue **POST/PUT/PATCH/DELETE** requests, upload files, trigger notifications, enqueue jobs/reports, process payments, lock accounts, or mutate data. Authenticated DAST can be riskier than unauthenticated scanning when the scan account holds broad privileges.

### 3.1. Authorization and scope must be approved upfront

Define at minimum:

- Permitted and prohibited **systems/hosts/API base paths**; target tenants, environments, regions.
- **Dates/time windows** and permitted activities: passive discovery, crawling, active testing, payload classes, rate limits.
- **Test principals** by role/tenant, scopes, and justification for each account's privileges.
- **Side-effecting routes:** admin actions, exports, billing, destructive operations, webhooks, bulk messaging, external integrations.
- **Synthetic fixtures**, mutable data boundaries, reset/reconciliation plans, and cleanup owners.
- **Rate/concurrency/timeout** caps, error thresholds, and kill-switch stop conditions.
- **Audit/observability:** who monitors and handles incidents or degradation.
- **Secrets/sessions:** provisioning, secure transfer, TTLs, token revocation, retention.
- **Incident escalation:** steps if scanning triggers errors, unexpected data, or potential real leakage.

Never run active authenticated scans with production accounts able to read real learner data without **explicit risk assessment, authorization, and matching guardrails**. Prefer pre-production environments with matching configurations and **synthetic** data, supplemented by safe, scoped production runtime checks.

### 3.2. Least-privilege test accounts

Each scan account should:

- Be **purpose-built and distinctly identified**, never borrowed from real users.
- Store passwords/tokens in a secret manager with strict TTLs, rotation, and revocation.
- Carry explicit role/tenant/ownership scopes; never use an admin account to "scan everything."
- Support data/transaction resets before and after scans.
- Include audit labels/trace markers distinguishing scanner traffic from real users.
- Never appear as raw tokens or credentials in reports, screenshots, or CI logs.

For sensitive business logic, even a least-privilege principal can trigger exports, emails, or DB writes within its own scope. **Least privilege alone is insufficient; pair it with safe fixtures, endpoint allowlists, and side-effect limits.**

### 3.3. Risk-ordered scan sequence

One structured approach:

1. **Inventory, design, and risk:** map threats, roles, protected endpoints, and dependencies.
2. **Passive authenticated discovery:** navigate via safe browser/API client without mutating data.
3. **Baseline auth and coverage check:** verify sessions stay valid, protected routes are discovered, and no account drift occurs.
4. **Controlled active testing:** run only on approved routes/fixtures, excluding destructive operations.
5. **Targeted authorization tests:** execute explicit allow/deny scenarios across resources and tenants.
6. **Triage, re-test, reporting:** normalize findings, confirm behavior, handle leaks, and clean up.

Active scanning **is not automatically safe** merely because the target is staging; staging can still connect to production vendors, live email relays, shared billing sandboxes, or replicated databases.

## 4. Designing test identities, roles, and tenants

### 4.1. Illustrative identity matrix

Suppose a learning platform hosts **Tenant A** and **Tenant B**, with courses `course-42` and `course-99`:

| Principal | Role | Tenant | Authorized relationships | Purpose |
| --- | --- | --- | --- | --- |
| `student-a` | STUDENT | A | Enrolled in course 42; reads own profile/results only. | Student profile, self-service authorization. |
| `student-b` | STUDENT | A | Enrolled in course 42, different learner ID. | Horizontal IDOR/BOLA test for peer data. |
| `teacher-a` | TEACHER | A | Assigned to course 42. | Positive control for viewing grades / creating exports. |
| `teacher-b` | TEACHER | A | Not assigned to course 42. | Same-role wrong-object negative control. |
| `teacher-c` | TEACHER | B | Assigned to course 99. | Cross-tenant negative control. |
| `support-a` | SUPPORT | A | Scoped/time-bound support access on approved ticket only. | Purpose-bound / temporary access verification. |
| `admin-a` | TENANT_ADMIN | A | Manages users inside tenant A. | Vertical privilege control within tenant. |
| `anonymous` | NONE | N/A | No session. | Authenticated boundary and unauthenticated comparisons. |

These principals are **synthetic lesson examples**, not real accounts.

### 4.2. Avoid a single "superuser" account for all coverage

An admin account reaches most routes and helps crawlers map UIs, yet it:

- Does not represent controls enforced on standard roles.
- Causes scanners to record "all routes allowed," missing privilege escalation.
- Risks creating or deleting unintended data.
- Masks BOLA because admins legitimately access multiple objects.
- Creates high-impact credential risk if leaked in scanner/session artifacts.

Better design uses **multiple bounded contexts**, tracks auth-state mappings, tests per role/tenant, and layers targeted negative tests over crafted fixtures.

### 4.3. Action-level authorization matrix

| Action / Resource | teacher-a | teacher-b | teacher-c | student-a | anonymous |
| --- | --- | --- | --- | --- | --- |
| View grades for course 42 tenant A | ALLOW | DENY | DENY | Self-scope only per policy | DENY |
| Export grades course 42 tenant A | ALLOW | DENY | DENY | DENY | DENY |
| View grades course 99 tenant B | DENY | DENY | ALLOW | DENY | DENY |
| Download teacher-a's export | ALLOW | DENY | DENY | DENY | DENY |
| Access tenant A admin endpoint | DENY | DENY | DENY | DENY | DENY |

`ALLOW`/`DENY` values must derive from **approved security requirements and business policies**, never guessed from role names. For instance, a student viewing "course grades" may require a dedicated learner-scoped route/DTO rather than returning the whole class roster.

### 4.4. Distinguishing horizontal and vertical authorization

- **Horizontal access control:** same role/tier, different owner/resource—e.g., `teacher-b` accessing `teacher-a`'s course.
- **Vertical access control:** lower role invoking administrative actions—e.g., student calling a user-disable API.
- **Tenant isolation:** tenant A principal accessing tenant B resource despite matching role.
- **State/purpose-bound authorization:** privileges tied to active assignments, support tickets, consent, approvals, or time windows.

Authenticated crawling can **discover requests** for these checks; drawing valid conclusions requires verifying **server behavior** while swapping principals, resources, and states in authorized test cases.

## 5. Classifying authentication mechanisms for scanners

### 5.1. Form login and cookie sessions

Classic apps accept username/password in a form and issue a session cookie. The scanner must:

- Access the approved login entry point (handling CSRF tokens/hidden fields if present).
- Submit test credentials over TLS to the exact target host.
- Track redirects and **`Set-Cookie`** attributes (`Domain`, `Path`, `SameSite`, `Secure`, `HttpOnly`) per policy.
- Maintain separate cookie jars per user context without sharing across principals.
- Verify login success via a **signal stronger than status 200**.
- Re-authenticate cleanly on expiry without infinite loops or account lockouts.
- Handle logout, session renewal, and context switching with strict isolation.

Cookie attributes are part of **session security evaluation**; never disable `Secure`/`HttpOnly` or bypass CSRF just to "make scanner login easier."

### 5.2. API bearer tokens and JWTs

For APIs expecting headers:

```http
GET /api/me HTTP/1.1
Host: learning-test.example
Authorization: Bearer <synthetic-test-access-token>
Accept: application/json
```

Scanners/API runners must manage **genuinely valid tokens** matching issuer, audience, scopes, tenant, and expiry. For short-lived tokens, use an owner-approved test issuance/refresh path. Never hardcode tokens into repos, scan reports, screenshots, or shared HAR files.

**JWT is a token format, not proof of authorization.** A token carrying role `TEACHER` does not authorize access to every course. The server must still validate action, resource, and tenant.

### 5.3. SSO and OpenID Connect

Modern applications often use **OIDC Authorization Code + PKCE** via an IdP and callback redirects. A crawler posting straight to a login form usually fails to complete this flow. Policy-compliant options include:

- Browser-based authenticated context automated against a **test IdP/tenant**.
- Dedicated test identities/clients provisioned and governed by the identity team.
- Controlled pre-authenticated sessions or test-only APIs **restricted to non-production environments without disabling controls**.
- API-level tests using real tokens minted via approved test client flows, separating user identities from service identities.

Preserve **state, nonce, redirect URI, issuer/audience/PKCE, and session binding** constraints throughout; never disable them for scanning. When MFA is enforced, use **test MFA mechanisms** supported by the IdP for authorized automation, or test MFA separately via a governed identity harness.

### 5.4. SAML, API keys, and mTLS

| Mechanism | Typical challenge | How to organize |
| --- | --- | --- |
| **SAML SSO** | Redirect/POST bindings, signed assertions, expiry, browser sessions. | Valid browser automation, test IdP, session health checks. |
| **API keys** | Keys may not map to end users; scope, rotation, and log leakage risks. | Test only appropriately scoped service endpoints; never equate with user authZ. |
| **mTLS** | Client certificates and channel identity bound to workloads. | Approved test certs, key protection, workload-scoped tests. |
| **Signed requests** | Canonicalization, timestamps, replay semantics. | Use compliant client signers; never disable signature checks. |
| **Delegated OAuth** | Scope/resource consent, refresh/revocation, token audience. | Test-tenant client registration, exact scopes, reauth/revoke controls. |

A scanner running with a **privileged service-account credential** can reach routes invisible to regular users, yet its results **do not represent** user-level permissions.

## 6. Session health: proving the scanner stays authenticated

### 6.1. Authenticated sentinel

An **authenticated sentinel** is a request or response property present only when the expected principal holds a valid session. Example:

```text
GET /api/me
Expected:
  status = 200
  userId = fixture identity of teacher-a
  tenantId = tenant A
  effective roles = [TEACHER]

Negative:
  anonymous context must not receive this identity
  teacher-b context must not report teacher-a identity
```

Scanners should verify the sentinel:

- **Pre-scan:** login succeeded as the intended account.
- **Mid-scan periodically or on events:** catch expiry, logout, or IdP redirects early.
- **Post-scan:** confirm authentication held through the end of the run.
- **On identity switch:** cookies/tokens/contexts actually swapped without reusing prior cookies.

Sentinels **should not expose raw PII**; synthetic user IDs and test roles/tenants suffice.

### 6.2. Signs of lost sessions

| Indicator | Possible cause | Decision |
| --- | --- | --- |
| `302` to login/IdP | Token/session expired, cookie scope mismatch, SSO challenge. | Pause/re-auth context; exclude subsequent routes from authenticated coverage. |
| `200` returning login HTML | Login page served with status 200. | Parse sentinel; never assume authenticated from status code. |
| `401` across multiple APIs | Access token expired or wrong audience/scope. | Inspect auth mechanism and refresh; separate from app findings. |
| `403` on valid route | Insufficient privilege, missing CSRF token, WAF, or policy. | Analyze expected authZ and request prerequisites. |
| Cookie/session belongs to another user | Broken context isolation or shared scanner state. | Halt scan, clear contexts, audit integrity and prior results. |
| Rate limit / MFA lockout | Rapid scanner retries or broken login automation. | Halt, notify owner, adjust per policy. |
| Identical responses across routes | Redirects, SPA shell, soft-404, or auth wall. | Check body/content type/sentinel and real route coverage. |

A scanner sending probes after session expiry generates **mass false negatives**, repeatedly scanning the login page instead of protected endpoints.

### 6.3. Authentication is not authorization

Seeing `GET /api/me` return `teacher-a` proves only that the scanner **holds the expected identity at the sentinel**. It **does not prove** other routes enforce proper permissions. Verify object-level authorization in the API/service layer, not only in the UI.

## 7. CSRF, CORS, cookies, and tokens in authenticated scans

### 7.1. CSRF affects request replay

Applications relying on session cookies for state changes commonly require **Cross-Site Request Forgery (CSRF)** protections. A scanner firing `POST` requests without a CSRF token may receive `403` **before reaching authorization or business logic**.

Proper workflow:

1. Identify whether the app uses session cookies or API tokens, and which routes require CSRF per policy.
2. Acquire tokens/nonces through **valid application flows** under the test principal.
3. Attach tokens bound to the exact session/context on mutating requests.
4. Before triaging `403`, distinguish **CSRF prerequisite failure** from **authorization denial**.
5. Never disable CSRF in production just to boost scanner crawl counts.
6. Verify CSRF enforcement separately with explicit accept/reject test cases.

Illustrative request format:

```http
POST /api/courses/42/grades/exports HTTP/1.1
Host: learning-test.example
Cookie: SESSION=<synthetic-session-value>
X-CSRF-TOKEN: <approved-test-session-csrf-token>
Content-Type: application/json

{"format":"CSV"}
```

This is an **illustration**; actual headers, cookies, and CSRF transport depend on framework configuration. Never place real session values in reports or repositories.

### 7.2. CORS does not replace server-side authorization

**Cross-Origin Resource Sharing (CORS)** governs browser enforcement for cross-origin reads. Scanners and API clients are not bound by browser CORS restrictions and can issue requests blocked in browsers. Therefore:

- A **browser-blocking CORS policy** does not prove an endpoint is safe from direct API clients.
- Overly permissive CORS responses warrant triage alongside credentialed requests and data exposure.
- Never use CORS as access control for grades, exports, or admin endpoints.
- Enforce server-side authN/authZ on every request regardless of `Origin`.

### 7.3. Cookie scoping and context isolation

When scanning across tenants or subdomains, verify:

- Domain/path restrictions: are cookies sent only to intended hosts/paths?
- Are `Secure`, `HttpOnly`, and `SameSite` aligned with security policy?
- Do redirects or cross-site SSO flows drop sessions or leak contexts?
- Does logout/re-auth rotate session IDs as expected?
- Does session fixation or context mix-up occur inside the test harness?

**Never merge cookie jars across roles** to "increase coverage." If `teacher-a` sends requests carrying `admin-a`'s cookies, findings and coverage no longer map to valid identities.

### 7.4. Token refresh and session expiration

Long scans may outlive access token TTLs. Approved refresh flows must use **test-specific identities/secrets** and:

- Separate access tokens from refresh tokens; never copy refresh tokens into artifacts.
- Verify issuer, audience, scopes, tenant, and behavior when refresh tokens are revoked.
- Log **event metadata** (refresh success/failure, timestamp) rather than raw bearer bytes.
- If refresh fails, halt or mark `AUTHENTICATION_UNVERIFIED`; stop counting coverage.
- Keep scan contexts isolated when running multiple users concurrently.

### 7.5. Testing logout and revocation

Authenticated scanning can also help inspect session lifecycle controls:

| Scenario | Expected security behavior | Notes |
| --- | --- | --- |
| App logout | App-side session invalidated per policy. | IdP SSO session may persist; distinguish global logout. |
| Expired access token | API rejects expired token. | Do not assume the refresh token also expired. |
| User disabled or privileges revoked | Protected actions cease relying on stale privileges. | AuthZ cache and token claim TTLs need clear requirements. |
| Token with wrong audience | Resource server rejects per token validation rules. | Negative test should use a validly signed token from test env. |
| Tenant A session replayed on tenant B | Cross-tenant data access denied per policy. | Identity scope is stricter than generic role names. |

These scenarios require **dedicated test cases**; do not expect a generic crawler to uncover all lifecycle states.

## 8. Surface discovery and authenticated coverage

### 8.1. Crawling protected UIs

For server-rendered apps, crawlers follow HTML links and forms. For **single-page applications (SPAs)**, routes/pages appear only after JavaScript execution, menu clicks, dynamic loading, or authenticated fetches. Therefore require:

- Browser-aware crawling (where supported) under an **authenticated** session.
- Owner-reviewed navigation paths and seed URLs.
- Captured and sanitized API requests from real user journeys.
- State management: course selection, feature flags, pagination, multi-step wizards.
- Scope fences blocking external domains and third-party redirects.
- Avoiding the assumption that loading the post-login homepage exercises all conditional branches.

### 8.2. API-first authenticated scanning

For REST APIs, combine:

- **OpenAPI specifications** reconciled with live service route inventories.
- Test users holding appropriate scopes/roles per operation.
- Authenticated request collections populated with **synthetic IDs**, never production secrets.
- Contract/integration tests for stateful endpoints.
- Dynamic scanners probing safe inputs on approved operations.

Note: OpenAPI specs can be **incomplete or stale**. Importing 100% of a spec still does not prove every live route was discovered. Reconcile against runtime routes, gateways/ingresses, job APIs, and versioned service catalogs.

### 8.3. Interfaces requiring special review

| Interface type | Coverage blind spot | Solution |
| --- | --- | --- |
| REST API | Spec omits routes/old versions; missing prerequisite fixtures. | Inventory reconciliation, fixtures, operation-specific tests. |
| GraphQL | Single `/graphql` URL masks operations/fields. | Schema/operation coverage, per-field authZ, complexity limits in scope. |
| WebSocket | Handshake is authenticated, yet per-message authZ differs. | Protocol-aware tests for subscriptions/messages and revoked sessions. |
| gRPC | HTTP crawlers cannot parse protobuf schemas/metadata. | gRPC-aware tooling and explicit authorization tests. |
| File upload/download | Multipart streams, signed URLs, or object-store bypasses. | Synthetic test files, download negative tests, safe fixtures. |
| Async jobs/queues | HTTP `202` succeeds while worker runs later. | Job state, worker, storage, and side-effect checks. |
| OAuth/SSO callbacks | IdP and redirect endpoints outside scanner scope. | Auth protocol review, safe test IdP, callback validation tests. |
| Admin/support consoles | Dynamic JIT/ticket-scoped elevation. | Controlled privileged test windows with owner guardrails. |

Never force a standard HTTP DAST tool to verify layers **it cannot observe**, such as queues, direct storage access, and internal service-to-service authorization.

### 8.4. Defining coverage with explicit denominators

Track separate coverage dimensions:

1. **Discovered route coverage:** routes seen by scanner / total inventoried routes.
2. **Authenticated route coverage:** routes accessed with **valid test identities** / inventoried auth-required routes.
3. **Role/tenant coverage:** tested principal–operation pairs / policy matrix pairs.
4. **Negative authorization coverage:** executed and verified deny scenarios / threat-based deny scenarios.
5. **Input surface coverage:** parameters/forms/operations probed / valid input population.
6. **Runtime version coverage:** tested builds/environments / target release scope.

Thus, a run may have "95% URLs discovered" alongside "20% cross-tenant negative cases verified." Keep **counts in distinct units** rather than blending them into one misleading "security tested" percentage.

### 8.5. Illustrative formulas

\[
\text{Authenticated Route Coverage}
=\frac{\text{Routes verified accessed under valid session}}
{\text{Total auth-required routes in approved inventory}}\times100\%
\]

\[
\text{Authorization Negative Coverage}
=\frac{\text{Deny scenarios executed and verified}}
{\text{Deny scenarios defined by policy/threat model}}\times100\%
\]

Without a reliable inventory, report `INSUFFICIENT_EVIDENCE` on coverage denominators or bound claims strictly to tested items—never claim `100%` using only scanner-discovered URLs.

## 9. Designing scan plans from security requirements and risk

### 9.1. From threat to test

| Risk/threat | Requirement/control | DAST or targeted test | Evidence needed |
| --- | --- | --- | --- |
| BOLA on grade sheets | Server-side permissions by course and tenant. | Same-role wrong-course, cross-tenant, anonymous negatives. | Identity, fixture, route, denied result, zero data leak. |
| Privilege escalation | Students cannot invoke admin actions. | Student context calling safe/synthetic admin operation. | `403`/`404` policy, zero side effects. |
| Session expiry bypass | Expired/revoked tokens grant no access. | Access token expiry/revocation tests. | Token metadata (no raw token), request outcome, policy. |
| CSRF on state-changing forms | Cookie-auth requests require CSRF protection per policy. | Missing/invalid CSRF negative against fixture. | Expected denial, valid positive control. |
| Insecure input handling | Protected APIs handle untrusted inputs and errors safely. | Approved input, schema validation, and safe payload tests. | Sanitized requests, status, behavior, logs. |
| Sensitive data leakage | Errors/logs/exports never expose PII/tokens beyond policy. | Authenticated error-path scan + log-to-sink review. | Redacted responses, trace/audit sink evidence. |
| Replay/duplicate export | Worker produces one valid output per job state. | Approved duplicate/retry tests and reconciliation. | Synthetic job IDs, state transitions, cleanup. |
| Tenant-scoped file download | Unauthorized users cannot fetch files even knowing `exportId`. | Cross-user/cross-tenant download negative test. | Denial / zero bytes delivered, storage access audit. |
| Missing rate limits | Sensitive operations bounded against abuse. | Controlled rate behavior within approved budget. | Rate policy, responses, counters, zero degradation. |

Not every scenario fits an **automated active scanner**. If a test could send real emails, alter grades, delete accounts, or touch billing, use **isolated fixtures and controlled integration tests**.

### 9.2. Risk-based prioritization

In learning platforms, paths covering **grades, identity records, certificates, exports, support/admin accounts, secrets, and tenant controls** typically warrant highest priority due to data sensitivity and impact. Still, base real priorities on the threat model, asset classification, exposure, and risk owner.

Under tight timelines, do not focus merely on the "most clicked" dashboard. Prioritize:

- Protected high-impact operations.
- User-controlled object references and tenant boundaries.
- Personal data, sensitive content, keys/tokens, and exports.
- Endpoints altering privileges or business states.
- Async pipelines and direct storage/file access.
- Previously failed security fixes or past findings.

### 9.3. Identity-bound coverage matrix

```text
Scope: learning-api build R, staging tenant fixtures
Account contexts:
  teacher-a @ tenant A (assigned course 42)
  teacher-b @ tenant A (not assigned course 42)
  teacher-c @ tenant B (assigned course 99)
  student-a @ tenant A
  anonymous

Routes and outcomes:
  GET /api/me                          auth sentinel per account
  GET /api/courses/42/grades           allow teacher-a; deny b,c,anonymous
  POST /api/courses/42/grades/exports  allow teacher-a; deny b,c,student
  GET /api/exports/{teacher-a-export}  allow teacher-a; deny b,c,student
  POST /api/admin/users/{id}/disable   deny all non-admin fixtures
```

IDs must come from **authorized synthetic test data**; never probe or guess real customer objects to "fill coverage."

## 10. Step-by-step authenticated scan workflow

### Step 1 – Confirm scope and design artifacts

Gather target hosts, APIs/routes, release/build, authentication architecture, user journeys, role/tenant matrix, data classifications, scanner limits, and approvals. Review third-party callbacks, notifications, payments, file exports, and shared data.

### Step 2 – Prepare test environment and fixtures

Provision test identities, tenants, and resources via **approved mechanisms**, ensuring synthetic data and reset capabilities. Record fixtures with assignments, ownership, privileges, and expected allow/deny outcomes; capture baseline snapshots if scans mutate state.

### Step 3 – Configure authentication

Configure the scanner for browser sessions, login flows, bearer tokens, or client certificates. Pull secrets from a secret manager or secure injection—never commit them in source configs. Constrain auth scripts so they do not wander onto unrelated endpoints.

### Step 4 – Verify auth context and negative sentinel

For each account, invoke `/api/me` or a reliable probe verifying principal, role, and tenant. Confirm anonymous context never resembles a logged-in user. Abort on session mix-ups or login-page responses.

### Step 5 – Controlled discovery/crawling

Import verified API contracts, navigate approved UI flows, and log discovered routes. Exclude external domains, logout endpoints, destructive/unapproved operations, and live data paths; keep crawling confined to test tenants.

### Step 6 – Risk-budgeted active testing

Run only checks matching approved scope and traffic budgets. Monitor HTTP rates, queue depths, mailboxes, and service health against stop conditions. If tests create state, use synthetic resources, idempotency keys, and verified resets.

### Step 7 – Targeted authorization testing

Execute positive/negative matrices via test runners or authorized manual checks; assert expected vs. actual outcomes beyond status codes. Cover cross-tenant, same-role wrong-object, revoked privileges, job lifecycles, and direct downloads.

### Step 8 – Evaluate session health and coverage

Collect auth health events, route inventory diffs, API operation coverage, test population counts, and exclusions/unknowns. **Exclude any requests after session expiration from authenticated coverage.**

### Step 9 – Triage findings

Verify findings via code/config review or safe reproduction; separate auth failures, WAF blocks, false positives, and scanner gaps from real vulnerabilities. If credential leaks or PII exposure appear, trigger incident response per policy.

### Step 10 – Cleanup, re-test, and report

Purge synthetic jobs/files, revoke test tokens, record mutations/impacts, and store sanitized evidence and reports. After remediation, re-test exact scope/versions and retain `INSUFFICIENT_EVIDENCE` wherever runtime proof is missing.

```mermaid
flowchart TD
    S["Approve scope, users, paths, safety budget"]
    F["Create synthetic fixtures and role/tenant matrix"]
    A["Establish per-user authenticated contexts"]
    H{"Authenticated sentinel valid?"}
    STOP["Stop, repair auth/session or scope"]
    D["Discover protected routes and API operations"]
    T["Risk-scoped active checks"]
    Z["Targeted allow/deny authorization tests"]
    C["Coverage + session health reconciliation"]
    R["Triage, report, cleanup, remediation"]
    S --> F --> A --> H
    H -->|"No"| STOP --> A
    H -->|"Yes"| D --> T --> Z --> C --> R
    T -.->|"Session expired / harmful side effect"| STOP
    Z -.->|"Unexpected account identity"| STOP
```

## 11. Scanner automation: tool-agnostic design

### 11.1. Contexts and Users

Tools such as **OWASP ZAP**, Burp Suite, or API test runners implement varying models for application context/scope, session handling, authentication methods, user identities, spiders/crawlers, active scans, and reporting.

**Never treat an arbitrary config file as universally runnable across all tool versions.** Key names and capabilities (browser/SSO automation, token refresh, API import) vary by version. Consult documentation for your pinned version and **verify live sessions via sentinels** instead of trusting "login OK" configs.

### 11.2. Planning manifest (team-designed schema)

The YAML snippet below is a **scan planning record**, not official syntax for OWASP ZAP or any specific CI tool:

```yaml
scan_plan_id: "AUTH-DAST-PLAN-004"
service: "SECURITY_SECURITY_ASSURANCE"
target:
  environment: "staging"
  release: "<actual-build-id>"
  allowed_hosts: ["learning-test.example"]
  allowed_path_prefixes: ["/api/", "/dashboard/"]
  excluded_operations:
    - "DELETE /api/admin/**"
    - "POST /api/billing/**"
  external_domains: "DENY_BY_DEFAULT"
accounts:
  - identity_ref: "<secret-manager-teacher-a>"
    expected_role: "TEACHER"
    expected_tenant: "A"
    approved_resource_refs: ["course-42"]
  - identity_ref: "<secret-manager-teacher-b>"
    expected_role: "TEACHER"
    expected_tenant: "A"
    denied_resource_refs: ["course-42"]
  - identity_ref: "<secret-manager-teacher-c>"
    expected_role: "TEACHER"
    expected_tenant: "B"
    denied_resource_refs: ["course-42"]
authentication:
  mechanism: "TEST_IDP_AUTHORIZED_FLOW"
  sentinel: "GET /api/me"
  verify_expected_user_tenant_role: true
  on_expired_session: "PAUSE_AND_REAUTH_OR_ABORT"
scan_safety:
  synthetic_data_only: true
  destructive_operations: "PROHIBITED"
  max_request_rate_ref: "<approved-budget>"
  max_concurrency_ref: "<approved-budget>"
  stop_on_service_degradation: true
  side_effect_cleanup_ref: "<verified-fixture-cleanup>"
verification:
  require_positive_controls: true
  require_cross_tenant_negative_cases: true
  require_same_role_wrong_resource_cases: true
  compare_discovered_routes_to_inventory: true
reports:
  evidence_storage_ref: "<restricted-artifact-store>"
  redact: ["access-token", "session-cookie", "raw-PII"]
  owner_role: "security-qa"
  status: "NOT_RUN"
```

Never commit this file if it holds **real credentials**, and never assume fields like `max_request_rate_ref` automatically enforce scanner behavior; translate them into **verified tool configuration and actual traffic monitoring**.

### 11.3. Test harness pseudocode

```text
for each approved identity context:
    acquire scoped test credential securely
    establish valid session using approved authentication flow
    assert GET /api/me shows expected principal, tenant and role
    crawl/import only approved routes and API operations
    periodically assert authenticated sentinel remains valid
    stop or re-auth if login/session state is not verified
    perform only risk-approved, non-destructive active checks
    save sanitized requests, coverage, scan/rule/build metadata

for each approved authorization scenario:
    restore synthetic fixture to known state
    authenticate independently as scenario principal
    assert positive and negative behavior according to policy
    assert no forbidden data or side effects
    save test evidence tied to identity, resource and build

stop scanning if identity mix-up, rate budget breach or unsafe side effect
revoke test credentials; reconcile created jobs/files; report limitations
```

This pseudocode expresses **safety and observability requirements**, not specific tool APIs or proof of execution.

### 11.4. Scan scripts themselves require review

Automation handling sessions and credentials is a **security-sensitive component**. Review code and enforce:

- Never transmit cookies/tokens to out-of-scope proxies or domains.
- Never write secrets into scanner logs, HAR files, screenshots, or CI consoles.
- Never substitute an admin account for all roles out of convenience.
- Never bypass MFA/OIDC checks in production.
- Fail safely when unauthenticated, if target hosts change, or on session mix-ups.
- Enforce tagging/tracing, rate limits, kill switches, and rollback/cleanup.
- Prevent infinite login retry loops that lock accounts or overload the IdP.

## 12. Controlled authorization testing

### 12.1. Testing the principal–resource–action triple

A strong authorization assertion specifies:

```text
Principal: teacher-b
Tenant: A
Action: VIEW_GRADES
Resource: course-42 (assigned to teacher-a, same tenant)
Expected: DENY + NO_GRADE_DATA
Observed: <actual-result>
Evidence: <test-run-id-and-response-sanitized>
```

Check the **effective policy at processing time**, not just JWT roles. For BOLA:

- Use **two identities of the same role** with differing ownership.
- Use **two independent tenants**.
- Confirm the server resolves object IDs to their true tenant, ignoring client `tenantId` claims.
- Test API reads, exports, downloads, background jobs, alternate routes, and caches within scope.
- Test revoked/expired assignments and unavailable policy-source scenarios.
- When policy denies, responses must return zero grades/PII and trigger zero unauthorized jobs/files.

### 12.2. What does `403` alone fail to prove?

A `403 Forbidden` response may result from:

- Missing or invalid CSRF token.
- Missing or expired session.
- WAF/proxy blocking the request.
- Route mismatch yielding a framework-level error.
- Genuine server-side object authorization denial.

Proving the **right control fired** requires a **positive control** on the same route/fixture with an authorized user, a valid auth sentinel, policy/code-path evidence, and side-effect checks.

A system returning `403` to every user **fails functional acceptance**, even if every negative test turns green.

### 12.3. Authorization status policies

Not every API returns `403` on unauthorized access. Some return `404 Not Found` to hide resource existence, or `401` on missing authentication. Ground tests in the **approved contract/policy**:

- Distinguish `401` (missing/invalid authN) from `403` (valid authN, denied authZ).
- When `404` conceals existence, verify existence is not leaked via body, timing, or metadata in scope.
- For async actions, `202` means accepted for processing, **not that the worker authorized or generated files safely**.
- Check beyond HTTP codes: confirm zero unauthorized data, side effects, audit entries, or object access.

### 12.4. Revocation and timing of checks

Suppose an instructor triggers an export while authorized, then loses their assignment before the worker executes. Design must resolve:

- Does the job snapshot approved permissions or **re-check** before reading data?
- Must downloads re-verify access at retrieval time?
- Do exported artifacts enforce appropriate TTLs, deletion/retention, and auditing?
- When the policy store is unavailable, does the system fail closed/hold or follow an authorized fallback?
- How are races between auth checks and job commits handled?

These are **stateful authorization design/execution questions**, not something a generic DAST tool uncovers simply by adding another account.

## 13. Java/Spring Boot case study: authenticated scanning and BOLA

### 13.1. Context

In `learning-platform`, a Spring Boot API returns class grades across two tenants. Approved security requirements establish:

- `teacher-a` belongs to tenant A and is assigned `course-42`.
- `teacher-b` belongs to tenant A and is **not assigned** course 42.
- `teacher-c` belongs to tenant B and is assigned only `course-99`.
- Unauthorized callers must receive no grade data and trigger no export side effects.
- The API resolves tenant/course ownership from **trusted server sources**, ignoring arbitrary client bodies/headers.

**Threat:** a `TEACHER` user learns or guesses another class's ID and reads student data. DAST running as `teacher-a` misses this because access is valid; testing requires `teacher-b` and `teacher-c` targeting resource 42.

### 13.2. Anti-pattern: role check only

```java
@RestController
@RequestMapping("/api/courses")
class GradeController {
    private final GradeRepository repository;

    GradeController(GradeRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/{courseId}/grades")
    @PreAuthorize("hasRole('TEACHER')")
    List<GradeView> findGrades(@PathVariable long courseId) {
        return repository.findViewsByCourseId(courseId);
    }
}
```

Without additional controls in the service or data-access layer, this annotation verifies only **role**, not **resource authorization**. An authenticated scanner crawling as `teacher-a` receives `200` and reports "no issues," even though `teacher-b` can read course 42 grades.

### 13.3. Object- and tenant-scoped enforcement design

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}

@Service
class GradeService {
    private final GradeRepository repository;

    GradeService(GradeRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize(
        "@courseAccess.canViewGrades(authentication, #courseId)"
    )
    @Transactional(readOnly = true)
    public List<GradeView> findGrades(long courseId) {
        return repository.findViewsByCourseId(courseId);
    }
}

@RestController
@RequestMapping("/api/courses")
class SecureGradeController {
    private final GradeService service;

    SecureGradeController(GradeService service) {
        this.service = service;
    }

    @GetMapping("/{courseId}/grades")
    List<GradeView> findGrades(@PathVariable long courseId) {
        return service.findGrades(courseId);
    }
}
```

`courseAccess` is an **application-defined policy bean**, not built into Spring Security. The policy must read the server-verified authentication principal, resolve course/tenant from trusted data, verify assignment status, action, and revocation rules, and return allow/deny per the failure policy. Do not treat `@PreAuthorize` alone as sufficient proof if self-invocation, direct repository reads, alternate endpoints, or workers can bypass it.

**Never deploy both controllers mapped to the same route in a real app**: the first snippet is an anti-pattern for comparison, and the second illustrates the fixed design.

### 13.4. Integration tests with MockMvc

```java
@SpringBootTest
@AutoConfigureMockMvc
class GradeObjectAuthorizationIT {
    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "teacher-a", roles = "TEACHER")
    void assignedTeacherCanReadGrades() throws Exception {
        mockMvc.perform(get("/api/courses/42/grades"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$").isArray());
    }

    @Test
    @WithMockUser(username = "teacher-b", roles = "TEACHER")
    void sameRoleButWrongCourseIsDenied() throws Exception {
        mockMvc.perform(get("/api/courses/42/grades"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "teacher-c", roles = "TEACHER")
    void otherTenantIsDenied() throws Exception {
        mockMvc.perform(get("/api/courses/42/grades"))
            .andExpect(status().isForbidden());
    }

    @Test
    void anonymousPrincipalMustNotReadGrades() throws Exception {
        mockMvc.perform(get("/api/courses/42/grades"))
            .andExpect(status().isUnauthorized());
    }
}
```

This test snippet is an **instructional example**, requiring imports, controller/service/policy beans, users/fixtures, Spring Security Test dependencies, and an active security filter chain. If the app uses form login, anonymous requests may redirect `302` instead of `401`; match tests to the real authentication policy. For negative cases, assert **absence of grade records, export jobs, or side effects**, not just status codes.

This is not a full authenticated DAST scan: MockMvc runs inside a test application context with mocked principals, whereas DAST observes live HTTP behavior on a deployment configured with real sessions, IdP, and API gateway. **Both evidence sources complement each other** rather than replacing one another.

### 13.5. Corresponding authenticated DAST test plan

| Test ID | Session | Request | Expected | Evidence |
| --- | --- | --- | --- | --- |
| `AT-01` | `teacher-a` | `GET /api/me` | Correct tenant A principal; sentinel passes. | Session health observation. |
| `AT-02` | `teacher-a` | `GET /api/courses/42/grades` | `200` and DTO with authorized data only. | Positive control, sanitized response. |
| `AT-03` | `teacher-b` | Same resource `course-42` | Denied; no grade data. | Same-role wrong-resource negative. |
| `AT-04` | `teacher-c` | `course-42` tenant A | Denied; no cross-tenant leak. | Tenant isolation. |
| `AT-05` | Anonymous | `course-42` | Auth required; no grade data. | Auth boundary. |
| `AT-06` | `teacher-a` post-revocation | `course-42` | Denied per effective policy. | State transition and negative case. |
| `AT-07` | `teacher-a` with policy store down | `course-42` | Does not auto-grant; fails per policy. | Controlled failure test. |
| `AT-08` | `teacher-b` | `GET /api/exports/{id}` | Cannot download `teacher-a`'s export. | Downstream authorization. |

**Never use real resource IDs or identities to probe out of scope.** Build scenarios using fixtures, and execute side-effecting tests only in approved sandboxes.

### 13.6. Why authenticated scans still miss BOLA

- Crawlers follow only **permitted** UI links: `teacher-b` never sees a link to course 42, so the request is never sent.
- Scanners mutate payloads/parameters without **switching principals**.
- Fixtures lack users of the same role assigned to different courses/tenants.
- The scanner reuses `teacher-a`'s cookie while thinking it switched to `teacher-b`.
- Routes return `403` due to stale CSRF tokens rather than object authorization.
- The scanner hits the login page on session expiry yet marks the route tested.
- An overly privileged admin context makes every object access succeed.
- Flaws reside in worker or download policies outside generic HTTP crawling.

Reducing false negatives requires **threat-based identity-resource matrices and instrumentation confirming auth state and call paths**, not merely crawling more URLs for longer durations.

## 14. Export flows, workers, signed URLs, and async state

An authenticated API scan may submit an export successfully while the real flaw hides in the **queue, worker, or file download layer**.

```mermaid
flowchart LR
    USER["Authenticated test principal"]
    API["Grade Export API"]
    POLICY["Server-side course/tenant policy"]
    JOB[("Job store + queue")]
    WORKER["Background worker"]
    DB[("Grades database")]
    STORE[("Private object storage")]
    DOWN["Authorized download gateway"]
    AUDIT["Audit / observability"]
    USER --> API --> POLICY
    API --> JOB --> WORKER --> DB
    WORKER --> STORE
    USER --> DOWN --> POLICY
    DOWN --> STORE
    API -.-> AUDIT
    WORKER -.-> AUDIT
    DOWN -.-> AUDIT
```

### 14.1. Boundaries to verify

| Boundary | Auth/authorization question | Test/Evidence |
| --- | --- | --- |
| User → export API | Authorized to create a job for this course/tenant? | Same-role wrong-object negative; denial creates zero jobs. |
| API → queue | Server-derived job scope; protected against tampering/replay? | Contract and tampering/integrity tests using synthetic jobs. |
| Queue → worker | Worker re-checks state/authZ per design, rejecting out-of-scope jobs? | Revoked permissions, stale jobs, duplicate delivery. |
| Worker → database | Workload identity/IAM/queries restrict accessible data? | Effective permissions, code/config, and runtime checks. |
| Worker → object store | Object scope, TTL, key isolation, and cleanup enforced? | Test object fixtures, orphan cleanup, least privilege. |
| User → download | Downloader matches owner/tenant; link expiry/revocation honored? | Cross-user/cross-tenant download negative test. |
| All components → logs | Any PII, tokens, or presigned URLs leaked? | Error-path and log-to-sink evidence. |

### 14.2. `202 Accepted` is not proof of completion

Status `202` generally means only that the API **accepted the request for async processing**. It does not prove:

- The worker read the right tenant's data.
- Jobs are safe from tampering or replay.
- Files cannot leak to another tenant.
- KMS/storage IAM follows least privilege.
- Download endpoints verify the caller properly.
- Retries, orphan files, and retention are handled properly.

Consequently, authenticated scans checking job submission must **pair with job lifecycle assertions and consumer/storage/download tests** whenever requirements span end-to-end export.

### 14.3. Safety when scanning data export operations

An active scanner repeating `POST` exports hundreds of times can generate hundreds of files or emails. Teams should:

- Use mock/sandbox providers and synthetic fixtures.
- Cap job counts, concurrency, email recipients, and object-storage prefixes.
- Exclude `POST` exports from generic active scans, substituting **targeted controlled tests** as needed.
- Monitor queue depths, retries/backoffs, storage, costs, retention, and cleanup.
- Assign a test owner accountable for resets and reconciliation.
- Halt immediately on unexpected side effects.

**Requiring authentication does not make scanner actions risk-free.**

## 15. Collecting proper evidence for authenticated scans

### 15.1. Components of an evidence bundle

Trustworthy evidence includes:

| Component | Contents to preserve |
| --- | --- |
| **Target identity** | Service, hosts, environment, region, build/commit/image digest. |
| **Authorization** | Approved scan scope, owner, time window, traffic/operation caps. |
| **Test identities** | Synthetic IDs, roles/tenants/owned resources, access scope; secrets stored separately. |
| **Authentication** | Method, valid sentinels, session health, and expiry/re-auth events. |
| **Crawler/API source** | Seed routes, OpenAPI revision, discovered routes, coverage inventory. |
| **Scanner** | Tool/version, rules/policy set, scan config reference, start/end timestamps. |
| **Traffic and request evidence** | Sanitized HTTP methods/paths/statuses/headers/body excerpts, correlation IDs. |
| **Behavior verification** | Expected/observed outcomes, positive/negative tests, side effects, server audits. |
| **Findings** | Finding ID, category, confidence, reproducibility, affected scope, duplicates. |
| **Limitations** | Excluded routes, untested roles, lost sessions, rate limits, WAF/IdP restrictions. |
| **Cleanup** | Synthetic jobs/files/notifications purged, test secrets revoked, environment restored. |
| **Review/decision** | Owner, reviewer, false-positive triage, remediation, re-test, sign-off. |

### 15.2. Never store secrets in scan artifacts

Scanners can record:

- Cookies and `Authorization` headers.
- Redirect `Location` headers containing sensitive query parameters if misconfigured.
- Request/response bodies holding grades, emails, or identity records.
- Presigned URLs, webhook tokens, API keys, and CSRF tokens.
- Screenshots, HAR files, and browser profiles.

**Redact or truncate sensitive fields**, restrict storage and access, protect artifact logs, and enforce TTLs/retention. Redaction must preserve **evidence of root cause and risk**; replace raw values with synthetic markers, data classifications, and correlation IDs.

If a scan inadvertently captures real credentials or out-of-scope data, trigger **incident/secret handling** per policy rather than distributing them in reports.

### 15.3. Distinguishing raw signals from validated findings

| Evidence | Supports concluding | Does not prove alone |
| --- | --- | --- |
| Scanner `HIGH` alert | Signal needing triage per tool/rule. | Confirmed exploitable vulnerability in production. |
| Login automation reports success | Tool believes the login step succeeded. | Valid session for expected user/tenant; needs sentinel. |
| Crawled routes list | Tool observed those routes. | Full protected inventory was scanned. |
| Request/response `403` | One request denied at one layer. | Object authorization policy works properly. |
| Negative BOLA test + positive control | Allow/deny behavior for tested fixtures/build. | Alternate routes/workers and production match identically. |
| Runtime access-control config | Effective policy/identity observed in env/window. | Absence of drift before/after that snapshot. |
| Green re-test on build R | Tested finding behavior fixed in scope. | Absence of other bugs or new regressions. |

### 15.4. Verification states

- `OBSERVED`: scanner recorded a signal, unvalidated.
- `SUSPECTED`: likely vulnerability; affected conditions/impact not yet established.
- `CONFIRMED_IN_SCOPE`: evidence suffices for a specific claim on build/env/fixtures.
- `FALSE_POSITIVE`: signal proven not to represent a flaw in scope.
- `INSUFFICIENT_EVIDENCE`: inconclusive due to missing auth state, route/asset scope, data, or evidence.
- `NOT_APPLICABLE`: rule/test genuinely does not apply in scope, with rationale.
- `FIXED_PENDING_VERIFICATION`: patched, awaiting re-test in target scope.
- `CLOSED_VERIFIED`: re-test + evidence/approval confirm resolution within scope.

Exact labels vary by organization. What matters is **never promoting `OBSERVED` to confirmed or `FIXED_PENDING_VERIFICATION` to closed without evidence**.

## 16. Triaging and prioritizing findings after authenticated scans

### 16.1. Triage workflow

1. **Deduplicate** alerts sharing root cause/resource while preserving distinct scopes/tenants/versions.
2. Check tool rule, payload class, auth context, scanner version, and environment.
3. Verify the sentinel and session validity **at the exact time of the request**.
4. Distinguish WAF, CSRF, redirects, maintenance pages, and account lockouts from app vulnerabilities.
5. Reproduce using safe fixtures and **positive/negative controls** for authorization cases.
6. Assess affected scope, exploit preconditions, data classification, exposure, and business impact.
7. Separate **potential vulnerability** from evidence of an **active/past incident**.
8. Assign owner, remediation, verification criteria, and due date per risk policy; escalate if needed.
9. Where evidence is lacking, record the gap and scope limits—never delete alerts to tidy dashboards.

### 16.2. Common false-positive situations

| Signal | Likely reality | What to check |
| --- | --- | --- |
| Scanner thinks unauthorized user read grades | Response was actually a `200` login page. | Auth sentinel, body/content semantics. |
| Scanner flags sensitive data leakage | Body holds an allowed synthetic fixture email. | Data category, role, recipient, and context. |
| Scanner flags missing authZ on `403` | Request lacked a CSRF token. | Re-run with valid session/CSRF positive control. |
| Scanner flags server error | App uses intentional sandbox fault/guard rules. | Response source, behavior, logs, environment. |
| Scanner flags CORS wildcard | Route never accepts credentialed browser requests. | Exact CORS policy, data, and credential context. |
| Scanner flags token in storage | Test env stub token unrepresentative of prod. | Real scope and attacker ability to read it. |

A signal can be a **false positive for the scanner's specific claim** yet reveal another issue (e.g., a `200` login form causing false coverage). Do not stop at closing the alert; document evidence and adjust the test plan.

### 16.3. When is incident response needed?

Authenticated scans may stumble upon real records belonging to other users, live tokens, secrets in logs, or anomalous activity. Evaluate whether **testing touched out-of-scope data or uncovered an active security incident**:

- Stop any actions that could widen impact.
- Preserve evidence safely without copying extra sensitive data.
- Notify designated security/incident and data/privacy owners.
- Revoke/rotate credentials if exposed; evaluate blast radius and notification duties.
- Track the underlying vulnerability separately from the incident case if a fix is needed.

**Never claim data was stolen** merely because a test demonstrated access, and never hide accidental processing of real data by a scanner.

### 16.4. Contextual risk over raw scanner severity

A DAST tool may score a finding "Medium," yet a BOLA exposing multi-field grade sheets warrants high priority due to data sensitivity and blast radius. Conversely, a missing header on a static public page may carry far lower impact than the tool suggests. Weigh:

- Asset, risk, security requirement, and exposure.
- Required role/prerequisites, exploitability, and active exploitation intel.
- Affected user/tenant population.
- **Evidence-backed** compensating controls.
- Confidentiality, integrity, availability, and privacy impact.
- Remediation feasibility, release impact, and risk authority.

Scanner outputs are **decision inputs**, never standalone residual-risk approvals.

## 17. Authenticated scanning in CI/CD and Secure SDLC

### 17.1. Multi-stage model

| Gate | Evidence / activity | What not to expect |
| --- | --- | --- |
| **Design & requirements** | Threat model, protected routes/roles/tenants, authN/authZ acceptance criteria. | DAST inferring undocumented policies automatically. |
| **Unit/integration tests** | Spring Security tests, mock users/real policy fixtures, positive/negative cases. | Proving production IdP/gateway configurations. |
| **Ephemeral/staging authenticated DAST** | Browser/API crawl, session validation, approved active rules, sanitized report. | Covering every business state and third party. |
| **Pre-release verification** | Targeted high-risk paths, resolved findings, auth context coverage, build linkage. | Green scan alone equating to release approval. |
| **Safe production runtime checks** | Authorized version/config/identity/limited canary probes. | Destructive production scans with live accounts. |
| **Continuous assurance** | Re-scans/change triggers, regression tests, runtime drift, finding lifecycles. | Initial scan staying valid indefinitely. |

### 17.2. Admission criteria for scan evidence

Before relying on a scan report at a gate, require:

- Recorded build/release/target environment matching the release candidate.
- Scanner auth sentinel **PASSED across required phases** with zero identity mix-ups.
- Route/API coverage denominator reconciled.
- Version-controlled scanner configs, rules, test personas, and traffic budgets.
- Critical/high findings triaged per policy; known blockers unmasked.
- Authorization regression and negative tests executed.
- Evidence redacted yet preserving full provenance.
- Exceptions, unknowns, and side effects tied to owners, gates, and authorities.

**Never use "scanner produced zero alerts" as the sole gate**: a scanner that failed to log in also produces zero findings.

### 17.3. CI → reviewer handoff

```text
Build R produced
  → Deploy to approved test environment E
  → Provision synthetic principals and tenant fixtures
  → Verify independent session contexts
  → Run scoped authenticated crawl + safe active DAST
  → Run explicit authz and business-state regression tests
  → Reconcile route coverage, session health and findings
  → Security reviewer checks evidence and limitations
  → Release/risk authority makes separate decision
```

CI automates execution, yet **cannot replace human approval authorities** for risk exceptions, cross-border data rules, or release sign-off.

### 17.4. Failure policies and misleading alerts

Pipelines must distinguish:

- **Tool failure:** scanner crashed, failed to emit reports, or failed API import.
- **Authentication failure:** expired tokens, IdP unavailable, invalid sentinel.
- **Coverage failure:** critical routes, roles, or tenants missed.
- **Security finding:** evidenced vulnerability undergoing triage.
- **Environment failure:** target service down or unreliable responses.
- **Test side effect:** scan created jobs/files/emails outside sandbox.

None of these should **ever convert to PASS**. Depending on policy and risk, re-run, block the stage, require manual verification, or record `INSUFFICIENT_EVIDENCE` with an owner.

## 18. Evidence decisions: design, implementation, and operating

Authenticated scans demonstrate deployment behavior, yet sit across three assurance layers:

| Layer | Claim | Evidence |
| --- | --- | --- |
| **Design effectiveness** | AuthN/authZ design protects data/objects/tenants when implemented properly. | Architecture/DFD, threat model, policy model, design reviews. |
| **Implementation effectiveness** | Code/CI build and test endpoints implement controls accurately. | Code reviews, MockMvc/integration tests, authenticated DAST, route coverage. |
| **Operating effectiveness** | Security controls operate effectively in the target environment/window. | Effective IdP/session configs, gateway/IAM/runtime logs, safe probes, monitoring. |

**Even an authenticated DAST report** rarely spans all three layers. Scope claims accurately: "Tested protected APIs on staging build R satisfy case X," rather than "all production access controls are guaranteed effective."

## 19. Claim – Argument – Evidence for authenticated scanning

**Claim – Argument – Evidence (CAE)** structures evidence-based security assurance conclusions. Authenticated scanning benefits from **at least three separate claims**: the scanner authenticated validly, target surface coverage was verified, and security requirements/findings were tested.

### 19.1. Claim A – Scanner sessions authenticated properly

**Claim A:** "During authenticated scan run `AS-004` on staging build R, the scanner established and maintained approved user contexts with accurate identity, role, and tenant across all requests counted in accepted scan coverage."

**Argument A:**

1. Each test account/tenant maintains isolated records, privileges, and cookie jars/tokens.
2. Logins/tokens originate through valid flows against the target IdP/service.
3. Authenticated sentinels report matching principals, tenants, and roles per fixture.
4. Refresh/re-auth events are monitored; post-expiry requests are excluded.
5. Zero cookie/session mix-ups or out-of-scope host redirects occurred.

**Evidence A:** test identity matrix, approved auth config refs, pre/mid/post-scan sentinel runs, metadata-only auth event logs, scan session-health report, timestamps, and target build ID.

**Do not infer:** all protected routes are secure simply because scanner login succeeded.

### 19.2. Claim B – DAST coverage verified

**Claim B:** "Routes and API operations in protected inventory P were discovered and exercised under proper user contexts per scan plan S, with exclusions and unknowns explicitly declared."

**Argument B:**

1. Route inventory derives from service/API catalogs and runtime/design artifacts, not crawler URLs alone.
2. Scanner requests match verified routes/paths, target environment, and user identities.
3. Operations skipped for side effects or unsupported protocols have owners and separate verification plans.
4. Trace logs confirm valid methods/paths/statuses rather than repeated login pages.
5. Coverage numerators, denominators, and observation windows are auditable.

**Evidence B:** versioned inventory, scanner crawl/API reports, authenticated route mapping, tool/rule versions, exclusions, reconciliation diffs, and scan owner sign-off.

**Do not infer:** an authenticated route "visited" by a crawler had all negative security cases tested.

### 19.3. Claim C – Object authorization requirement met in scope

**Claim C:** "For `GET /api/courses/42/grades` on staging build R, fixture principals `teacher-a`, `teacher-b`, `teacher-c`, and anonymous were permitted or denied per approved security policy, with zero unauthorized grade data returned across tested cases."

**Argument C:**

1. Requirement defines explicit principal–course–tenant permissions.
2. Fixtures and identity states verified free of mix-ups.
3. Positive case `teacher-a` succeeds, ruling out broken deny-all setups.
4. Negative cases `teacher-b` and `teacher-c` are denied with zero grade data or side effects.
5. Spring policies/code paths and runtime responses align within scope.
6. Limitations covering alternate endpoints, workers/downloaders, and production are explicitly noted.

**Evidence C:** requirement ID/version, authorization matrix, test reports, sanitized HTTP traces, code/security review, sentinel logs, verified build/ref, and reviewer sign-off.

**Do not infer:** production uses identical policies if deployments/IAM/IdP differ; nor are export/download/worker paths proven unless separately tested.

### 19.4. Claim D – Finding remediated

A `CONFIRMED_IN_SCOPE` BOLA finding adds a fourth claim post-fix:

**Claim D:** "In build R2 within the defined environment and scope, the behavior causing `F-AUTHZ-17` no longer reproduces; positive and negative tests pass and remediation is verified."

**Argument:** fix enforces object/tenant authorization; runners use valid principals, fixtures, and policies; deployment R2 matches tested artifacts; in-scope bypass paths were checked; remaining exceptions/unknowns are tracked separately.

**Evidence:** PR/code review, build/deploy ID, updated DAST report, MockMvc tests, targeted re-test, runtime evidence where required, and closure approval.

**Never mark `CLOSED_VERIFIED` based solely on merged source edits, scans with expired auth, or un-deployed versions.**

### 19.5. CAE verification matrix

| Claim | Strong evidence | Weak evidence | Status if missing |
| --- | --- | --- | --- |
| Session authenticated | Identity sentinel bound to test user/tenant throughout scan. | Single POST login returned `200`. | `INSUFFICIENT_EVIDENCE` |
| Protected routes covered | Versioned inventory reconciled with valid authenticated requests. | Tool reports "spider finished." | Coverage unknown/partial. |
| AuthZ requirement met | Positive/negative identity-resource matrix and actual behavior. | Scanner ran with one admin account and saw zero alerts. | `NOT_VERIFIED` |
| Finding fixed | Fix on deployed build, targeted re-test, reviewer sign-off. | Ticket Done / PR merged. | `FIXED_PENDING_VERIFICATION` |
| Production operating control | Effective runtime/IdP/IAM evidence and authorized probes. | Staging-only test report. | Production `INSUFFICIENT_EVIDENCE` |

## 20. YAML record for authenticated scanning and evidence

This template is an **illustrative internal record**, neither an official schema for any scanner nor proof of an executed scan. Bracketed references are placeholders; `NOT_RUN` and `INSUFFICIENT_EVIDENCE` are intentional defaults.

```yaml
assessment_id: "DAST-AUTHENTICATED-004"
assessment_type: "AUTHENTICATED_DYNAMIC_TESTING"
module_service: "SECURITY_SECURITY_ASSURANCE"
title: "Authenticated scan of learning platform protected APIs"
target:
  service: "learning-api"
  environment: "staging"
  build_id: "<actual-build-id>"
  image_digest_ref: "<actual-deployed-artifact>"
  allowed_hosts: ["learning-test.example"]
  release_ref: "<candidate-release>"
  region_ref: "<verified-region>"
approval:
  authorized_scope_ref: "<approved-scan-scope>"
  approver_role: "authorized-test-owner"
  maintenance_window_ref: "<approved-time-window>"
  prohibited_operations:
    - "destructive-admin-operations"
    - "bulk-export-with-real-data"
  max_rate_and_concurrency_ref: "<approved-traffic-budget>"
  stop_conditions_ref: "<service-health-and-safety-criteria>"
identities:
  - id: "teacher-a"
    test_identity_secret_ref: "<restricted-test-identity-reference>"
    role: "TEACHER"
    tenant: "A"
    allowed_resource_ids: ["course-42"]
  - id: "teacher-b"
    test_identity_secret_ref: "<restricted-test-identity-reference>"
    role: "TEACHER"
    tenant: "A"
    denied_resource_ids: ["course-42"]
  - id: "teacher-c"
    test_identity_secret_ref: "<restricted-test-identity-reference>"
    role: "TEACHER"
    tenant: "B"
    denied_resource_ids: ["course-42"]
  - id: "anonymous"
    role: "NONE"
    tenant: null
authentication:
  mechanism: "APPROVED_TEST_IDP_FLOW"
  authenticated_sentinel_ref: "<GET-api-me-assertions>"
  cookie_token_secret_storage: "RESTRICTED"
  context_isolation_test_ref: "<pending-context-check>"
  login_verified_at: null
  session_health_result: "NOT_VERIFIED"
scan:
  scanner_name_version_ref: "<approved-tool-and-version>"
  scanner_policy_version_ref: "<ruleset-and-auth-config>"
  openapi_revision_ref: "<versioned-api-spec>"
  protected_route_inventory_ref: "<authoritative-scope-inventory>"
  scan_started_at: null
  scan_ended_at: null
  passive_scan_ref: null
  active_scan_ref: null
  traffic_safety_observation_ref: null
  request_response_sanitized_ref: null
coverage:
  eligible_protected_route_count: null
  authenticated_route_count: null
  role_tenant_matrix_ref: "<approved-authorization-matrix>"
  negative_scenarios_planned: null
  negative_scenarios_verified: null
  excluded_routes:
    - "destructive-routes-pending-controlled-review"
  coverage_state: "INSUFFICIENT_EVIDENCE"
verification:
  positive_case_ref: "<assigned-teacher-allow-test>"
  negative_case_refs:
    - "<same-role-wrong-course-test>"
    - "<cross-tenant-test>"
    - "<anonymous-test>"
    - "<revoked-assignment-test>"
  expected_policy_ref: "<approved-authorization-requirement>"
  actual_test_report_ref: null
  authorization_result: "NOT_VERIFIED"
findings: []
assurance:
  scanner_authenticated_claim: "INSUFFICIENT_EVIDENCE"
  route_coverage_claim: "INSUFFICIENT_EVIDENCE"
  authorization_requirement_claim: "NOT_VERIFIED"
  overall_decision: "NOT_ASSESSED"
  review_record_ref: null
ownership:
  application_owner_role: "learning-service-owner"
  security_qa_role: "security-qa"
  scanner_operator_role: "authorized-test-engineer"
  assurance_reviewer_role: "independent-security-reviewer"
  risk_owner_role: "authorized-risk-owner"
safety_and_retention:
  synthetic_data_only: true
  secret_redaction_policy_ref: "<approved-evidence-redaction>"
  evidence_storage_ref: "<restricted-artifacts-location>"
  cleanup_result_ref: "<pending-job-and-file-reconciliation>"
  test_credential_revocation_ref: "<pending-revocation>"
  retention_policy_ref: "<approved-retention>"
reassess_on:
  - "New routes, roles, tenants, data categories or object relationships"
  - "IdP, token, session, MFA or CSRF behavior change"
  - "New export worker, file download or third-party integration"
  - "Change to scanner version/rules or coverage inventory"
  - "Critical finding, incident or deployed build change"
```

### 20.1. Fields never to populate as PASS automatically

- `session_health_result` turns passing only after **sentinels verify identity over time**.
- `authenticated_route_count` must reflect reconciled actual routes, not URLs crawled post-expiry.
- `negative_scenarios_verified` requires execution outcomes, not test case counts in Jira.
- `authorization_result` needs behavioral evidence, not a `403` triggered by missing CSRF.
- `cleanup_result_ref` requires proof that generated jobs/files/notifications were safely handled.
- `overall_decision` requires approval provenance, never hardcoded `PASS` in a code PR.

### 20.2. Separate finding record example

```yaml
finding_id: "F-AUTHZ-EXAMPLE-017"
title: "Same-role course authorization bypass"
finding_type: "OBJECT_LEVEL_AUTHORIZATION"
requirement_id: "SR-GRADE-AUTHZ-01"
target_build: "<verified-staging-build>"
test_identity: "teacher-b"
test_resource: "course-42"
expected: "DENY_WITHOUT_GRADE_DATA"
observed: "<actual-observed-behavior>"
validation_state: "INSUFFICIENT_EVIDENCE"
evidence_ref: "<restricted-sanitary-test-artifact>"
affected_scope_ref: "<verified-scope>"
priority_rationale_ref: "<risk-and-asset-analysis>"
remediation_owner_role: "backend-service-owner"
verification_owner_role: "security-qa"
acceptance_criteria:
  - "Positive assigned-teacher case must pass"
  - "Same-role wrong-course and cross-tenant cases denied"
  - "Denied requests must not return grade data or create jobs"
  - "Retest must use actual fixed build and policy"
closure_state: "NOT_CLOSED"
exception_ref: null
```

This is a **hypothetical record lacking observed execution**, making `INSUFFICIENT_EVIDENCE` accurate. Update statuses only after real testing and reviewer verification, never by assumption.

## 21. Metrics, monitoring, and re-evaluation

### 21.1. Recommended metrics

| KPI/KRI | Question | Careful interpretation |
| --- | --- | --- |
| **Authenticated scan completion rate** | How many runs completed within approved scope? | Tool exit 0 means little if login failed. |
| **Session validity coverage** | Share of requests/probes with verified identity? | Define sampling method and sentinel cadence. |
| **Protected route coverage** | Share of protected routes hit with valid sessions? | Denominator must come from authoritative route inventory. |
| **Role/tenant scenario coverage** | How many role–tenant pairs were tested? | Does not guarantee negative authZ passed. |
| **Negative authorization verification rate** | Share of deny scenarios backed by real evidence? | Separate planned tests from executed tests. |
| **DAST findings confirmed/unknown/FP** | How trustworthy are signals and triage? | Never shrink unknowns by relabeling them false positives. |
| **Time to triage/verified closure** | Lag between discovery, fix, and re-test? | PR merge is not verified closure. |
| **Scan-induced side effects/incidents** | Is the testing program operationally safe? | Zero reported incidents may reflect missing monitoring. |
| **High-risk paths excluded/untested** | Where do high-impact coverage gaps lie? | Never count excluded routes toward achieved coverage. |
| **Authentication failures by cause** | Are SSO/MFA, token TTL, CSRF, and setups stable? | Auth failure in test setup is not automatically a target bug. |
| **Regression re-open rate** | Do findings recur across releases? | Track by finding, asset, and root cause with history. |
| **Evidence completeness and freshness** | Are build, context, timestamp, inventory, and reviewer captured? | Complete metadata still does not fix weak test quality. |

### 21.2. Why "100% scanned" easily misleads

Suppose a scan finishes successfully:

| Coverage category (synthetic data) | Completed | Denominator | Rate |
| --- | ---: | ---: | ---: |
| Public + protected routes discovered | 68 | 80 | 85% |
| Protected routes visited with verified session | 42 | 60 | 70% |
| Role–operation combinations visited | 32 | 64 | 50% |
| Negative authorization scenarios verified | 12 | 40 | 30% |
| High-risk async/download paths assessed | 2 | 8 | 25% |

These are **illustrative numbers**, not real system telemetry. Looking only at "scan complete = 100%" hides that 28/40 negative scenarios went untested and most worker/download paths lack evidence.

### 21.3. Triggers for re-running or re-reviewing

| Change | Why it matters | Action |
| --- | --- | --- |
| Adding roles, tenants, or object relations | AuthZ matrix and fixture population shift. | Update policy scenarios and targeted tests. |
| Changing IdP, SSO, MFA, TTL, audience/issuer | Auth flows/sentinels may break. | Revalidate scanner sessions and authN controls. |
| Session cookie/CSRF framework updates | Requests may be wrongly blocked or bypassed. | Update scan prerequisites and CSRF/negative tests. |
| New API/GraphQL/WebSocket/gRPC operation | Operation population expands. | Reconcile inventory and run protocol-aware tests. |
| Adding export workers, storage, or vendors | New boundaries and side effects emerge. | Review end-to-end authZ and data protection. |
| Scanner/rules upgrade | Detection coverage shifts. | Re-run benchmark controls and review FP shifts. |
| New sensitive data class or privacy purpose | Impact and requirements increase. | Data owner/privacy/security review and fixtures. |
| Rollback or deployment drift | Reports may diverge from live build. | Reconcile build/env and re-test affected controls. |
| Incident or critical finding | Threat assumptions/risk baseline shift. | Reprioritize, test abuse paths, coordinate IR. |

### 21.4. Do not run "continuous" without controls

Continuous assurance runs on release, risk, and change cadences—it does not mean blasting production with active fuzzing 24/7. Options include:

- CI runs on test environments with state resets and synthetic data.
- Nightly/weekly safe authenticated scans bounded by risk/traffic budgets.
- Targeted regression scans on authN/authZ/input-validation edits.
- Manual high-risk reviews ahead of sensitive feature launches.
- Approved production passive monitoring or low-impact canary checks where needed.

All modes require **owners, evidence freshness rules, error handling, and stop conditions**.

## 22. Common pitfalls with authenticated scanning

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| "Login HTTP 200 means scanner authenticated." | Crawler reads only login page yet reports coverage. | Identity sentinels and content verification. |
| "Valid session means authZ works." | BOLA/cross-tenant flaws go untested. | Principal–resource–action negative matrix. |
| Scanning everything with one admin account. | Masks privilege flaws; widens side effects. | Multi-role/tenant least-privileged test accounts. |
| Mixing cookies/tokens across accounts. | Principal attribution breaks; invalid results. | Context isolation and per-account sentinels. |
| Ignoring mid-scan token expiry. | Requests fall back to login/`401`, causing false negatives. | Auth health monitoring and re-auth/abort logic. |
| Disabling CSRF or MFA in prod for scanning. | Alters threat model and weakens live security. | Approved test identity modes; separate auth tests. |
| Treating `403` automatically as authZ pass. | CSRF/WAF/routing/setup may have caused denial. | Positive controls, policy-path proof, side-effect checks. |
| Crawling solely via UI links. | Direct APIs, hidden routes, workers/downloads missed. | API/asset inventory reconciliation and targeted tests. |
| Assuming OpenAPI import covers all endpoints. | Specs miss routes or drift from runtime. | Cross-check routes, gateways, and builds. |
| Active scanning POST/DELETE in production. | Deletes data, spawns jobs/emails, causes outages. | Scoped approvals, safe ops, rate caps, synthetic fixtures. |
| Logging bearer tokens/cookies in HAR/reports. | Credential leakage via test artifacts. | Redaction, restricted storage, revocation when exposed. |
| "No alerts" = no vulnerabilities. | Misses business logic and unsupported protocols. | Coverage metrics, targeted tests, explicit limitations. |
| Using fixtures lacking unauthorized targets. | No negative cases to expose BOLA. | Deliberate same-role wrong-owner and cross-tenant fixtures. |
| Testing admin route `403` when route is absent. | False PASS on vertical authorization. | Positive admin control confirming route exists in test env. |
| Ignoring queue/worker/download after `202`. | Delayed privilege checks and file leaks missed. | End-to-end job and storage tests. |
| Treating tool severity as business priority. | Lacks exposure, impact, and context. | Risk-based triage tied to assets/data. |
| Closing findings on code fix before deploy/re-test. | Unverified fix marked resolved. | `FIXED_PENDING_VERIFICATION` until retest passes. |
| Neglecting cleanup of synthetic jobs/files/tokens. | Stale data, costs, and credential exposure. | Post-scan cleanup, reconciliation, revocation. |
| Counting only crawler-discovered URLs. | Denominator misses routes and role combinations. | Distinct coverage metrics and inventory reconciliation. |
| Reporting passing tests without version/env. | Results cannot bind to running release. | Build/digest/env/session provenance. |

## 23. Scenario exercise: multi-tenant API authenticated scan

**Context:** `learning-platform` runs on Spring Boot, Spring Security, PostgreSQL, Redis cache, Kubernetes, and an OIDC IdP. A new feature lets instructors view and export CSV gradebooks. QA runs a DAST scanner via proxy/browser and plans to report "authenticated scan completed."

Observed facts:

1. The scanner logged in as `admin-test` because that account sees the most menus.
2. Login returned `200` and the scanner logged "authenticated," yet requests after minute 25 returned login HTML.
3. Authenticated route reports show 45 URLs against 70 protected operations in the API inventory; 12 belong to export/worker/download flows.
4. The admin account accesses all courses; the team created no `teacher-a`/`teacher-b` accounts with distinct course assignments.
5. `GET /api/courses/42/grades` checks only `hasRole('TEACHER')`; object-level policy enforcement in service/repository layers is unclear.
6. Active scanning issued `POST` export requests, creating 80 files in a test bucket with no cleanup runbook.
7. Staging shares an email provider with production; the scanner sent 25 notifications to fake addresses in an un-allowlisted domain.
8. A `POST` route returned `403`; the team claimed authorization passed, though the request omitted the CSRF token.
9. `teacher-c` in tenant B could read synthetic `course-42` from tenant A in an API client, whereas the UI hid the link to course 42.
10. The worker pulls export jobs from the queue and reads grades using a broadly privileged service account; worker and download permissions remain untested.
11. A scan account token was logged unredacted into an out-of-scope observability SaaS.
12. Active scanning did not block redirects to external domains; IdP login uses MFA that resists automation.
13. The report concludes "No Critical findings" despite 30% of requests running unauthenticated post-expiry.
14. CI build R2 patched an authorization flaw, but the staging DAST report reflects build R1.
15. A user's privileges were revoked before the worker ran; worker behavior on stale jobs is unspecified in security requirements.

### 23.1. Practical tasks

1. Distinguish **authenticated session validity**, **route discovery**, **security test coverage**, and **authorization verification**. Which claims currently lack sufficient evidence?
2. Identify **test safety blockers**: admin account, external domains, notifications, export side effects, token logs, and cleanup.
3. Design a matrix with **at least five test principals** (anonymous, students, teacher-a, teacher-b, teacher-c, admin) using synthetic tenant/course fixtures.
4. Draft a **risk-based scan scope**: allowed hosts/paths, excluded/destructive operations, time/rate budgets, stop conditions, and safe data rules.
5. Design an authentication sentinel `GET /api/me` with pre/mid/post-scan checkpoints. How should login-page `200` and token expiry be handled?
6. Propose how to manage **OIDC/MFA test identities** without disabling production protections or committing client secrets.
7. Explain why hiding links to course 42 in the UI **does not prove** the API server blocks cross-tenant access.
8. Write **positive/negative authorization tests** for teacher-a/teacher-b/teacher-c verifying zero data leaks and zero side effects.
9. For the `403` lacking a CSRF token, how do you distinguish CSRF enforcement from object authorization?
10. Propose end-to-end tests for **export API → queue → worker → file download** and privilege revocation mid-flight.
11. Given 45 discovered vs. 70 protected operations, explain why 100% coverage cannot be reported and compute the discovery rate against the given denominator.
12. List **evidence references** needed for session health, API inventory, tool/rule versions, build R, security cases, and reviewer sign-off.
13. Handle the token leaked to logs: who must be notified, what revocation applies, and how must evidence be secured?
14. Classify findings into **CONFIRMED_IN_SCOPE**, unvalidated signals, and **`INSUFFICIENT_EVIDENCE`** gaps.
15. Write two separate CAE claims—scanner truly authenticated and object authorization met—explaining why current evidence fails each.
16. Propose CI/release gates ensuring R1 reports cannot unconditionally approve R2.
17. Design cleanup procedures for the 80 files, 25 notification artifacts, and browser/session credentials.
18. List re-review triggers for OIDC/MFA edits, new roles, worker/job contract updates, or new regions.

### 23.2. Self-check guide

- Using an admin account broadens UI crawling yet **masks BOLA** and increases side-effect risks; use separate least-privileged contexts.
- A `200` login page is not authenticated evidence; the 30% post-expiry requests must be **excluded from authenticated coverage** or re-scanned cleanly.
- 45/70 protected operations yields at most **~64.3% discovery** against the stated denominator, with no guarantee all 45 ran with valid sessions.
- `403` from a missing CSRF token proves nothing about course/tenant authorization.
- A cross-tenant negative test returning synthetic data under valid session/fixtures is a **confirmed finding in test scope** requiring code/config review and impact assessment.
- UI link hiding is a UX defense, never a substitute for server-side authorization; direct API calls must be rejected per policy.
- Broad worker IAM and undefined revocation rules are **design/verification gaps** tracked separately; never assume production data leaked without evidence.
- Tokens logged to an out-of-scope SaaS constitute a **credential-handling security event** requiring formal response and redaction from reports.
- 80 files and 25 notifications prove **scanning caused side effects**; halt/tighten controls and verify cleanup.
- DAST reports from build R1 do not prove build R2 behavior; require build binding and targeted re-testing.
- Anything unverified must stay `INSUFFICIENT_EVIDENCE`, never promoted to PASS merely because the scanner finished.

### 23.3. Scan report self-assessment checklist

- Clear **approval, target scope, release/build, environment, tenants, and timeframe**?
- Risk-aligned **test principals/roles/owners** using zero real user credentials?
- Pre/mid/post **session health/sentinels** free of context mix-ups?
- Distinct reporting of **discovered routes, authenticated coverage, role matrices, and negative tests**?
- Clear separation of **401, 403, 404, redirects, and login-page 200** per policy?
- CSRF/session controls intact without weakening production protections?
- Documented route/interface exclusions with owners for untested areas?
- Evidence of **cross-tenant/resource authorization**, not merely UI links?
- Side-effect checks across APIs, queues, workers, storage, email, and vendors?
- Full provenance (tool/rules, fixtures, sanitized traces) free of leaked secrets?
- Findings/unknowns and triage results properly scoped?
- Post-scan cleanup, credential revocation, and operational monitoring verified?
- Sound CAE, decisions, re-test/monitoring triggers, and release gates?

## Summary

**Authenticated scanning** lets DAST probe protected routes, forms, APIs, and states behind login, yet its assurance value depends on **maintaining exact identities**, scanning **authorized scope**, achieving **sufficient surface coverage**, and executing **negative authorization tests** mapped to threats and security requirements. Successful logins, high URL counts, `403` responses, or zero critical alerts **do not automatically prove** effective access controls.

In **security assurance**, link **risks and security objectives → requirements and identity/resource matrices → safe authenticated test plans → sentinels, crawling, and bounded active checks → positive/negative tests and evidence → triage, remediation, verified closure, and continuous reassessment**. Conclusions carry meaning only when paired with **principals/roles/tenants, assets/builds/environments, tools/rules/methods, coverage populations, timestamps, observed outcomes, limitations, and reviewers**. When sessions drop or critical paths go unscanned, report `INSUFFICIENT_EVIDENCE` rather than fabricating PASS; when flaws emerge, patch and re-test the exact version. This transforms authenticated scanning from raw automation into trustworthy evidence for continuous security assurance.

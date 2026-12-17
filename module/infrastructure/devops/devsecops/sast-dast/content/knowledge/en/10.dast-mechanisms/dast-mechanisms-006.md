# Authenticated and Unauthenticated Testing

## Learning Objectives

After this lesson, you can:

- Distinguish **unauthenticated DAST** (unauthenticated/anonymous) from **authenticated DAST**, and know which application surface each observes.
- Explain the differences among **identity authentication**, **session management**, and **role/object-based authorization**, and test these mechanisms.
- Build a test plan organized by user, role, endpoint, and HTTP method, including **negative tests** without permissions.
- Recognize session loss, login redirects, expired tokens, CSRF handling issues, or failed logins that skew OWASP ZAP reports.
- Read request/response evidence, verify SAST alerts with Semgrep/CodeQL when appropriate, and integrate DAST results into CI/CD under proper controls.

## 1. Two Perspectives of DAST on the Same Application

In the **DEVSECOPS_SAST_DAST** module, **DAST** (Dynamic Application Security Testing) interacts with or observes a **running** application via interfaces accessible to the tool. **SAST** (Static Application Security Testing), using Semgrep and CodeQL, analyzes source code or code representations to find risky structures and data flows. The two techniques complement each other: DAST observes behavior under a specific configuration and identity; SAST can find code paths DAST has not yet reached.

In DAST, the client's identity heavily determines what the tool observes:

- **Unauthenticated:** the scanner sends requests as a logged-out guest, without valid sessions/tokens. It can test public pages, login endpoints, some account recovery functions, public APIs, and responses from protected paths.
- **Authenticated:** the scanner uses an authorized test session/account to access features matching **that account's privileges**, such as personal profiles, orders, internal pages, or admin APIs.

The two testing approaches **do not replace each other**. Running DAST with an admin account helps discover more features, yet does not automatically prove those features are blocked when called from a normal account. Conversely, an anonymous scanner receiving 401/403 does not prove data is returned only to the rightful owner after login.

**Example:** An e-commerce product has a public catalog, a shopping cart for MEMBER, and an order management UI for ADMIN. When logged out, ZAP sees only the catalog and login page. When logged in as MEMBER, it can traverse the cart flow. When logged in as ADMIN, it can view administrative pages. To know whether a MEMBER can mistakenly reach ADMIN functions, **specific authorization probes** across identities are required—not merely reading crawled page lists.

### 1.1. Authentication Differs from Authorization

| Concept | Question | Example | Common mistake |
|---|---|---|---|
| Authentication | Who is the caller, and has identity been proven? | Valid session cookie/JWT | Assuming everyone logged in shares the same permissions |
| Session management | How is identity maintained across requests? | Cookies, bearer tokens, refresh tokens | Scanner loses its session yet reports having scanned logged-in features |
| Authorization | Which actions may this principal perform on which resources? | MEMBER reads only their own orders | Treating status 200 as proof permission checks are correct |
| Authentication testing | Can a login-gated feature be reached unauthenticated? | `GET /api/me` without a session | Checking only HTML pages while skipping real APIs |
| Authorization testing | Can another role or owner gain unauthorized access? | MEMBER A tries viewing MEMBER B's order in a test environment | Using one account to draw conclusions for all permissions |

A **valid** session proves only identity; whether someone can read or modify a record also depends on role, tenant, object permissions, business state, and other policies.

## 2. Visibility Scope of Both Testing Modes

| Surface | Unauthenticated | Authenticated | What to verify |
|---|---|---|---|
| Landing pages, public catalog | Usually accessible | Usually accessible | Do not accidentally enforce login on public APIs; check for unintended data exposure |
| Login, signup, forgot password | Can test allowed public flows | Some flows may change behavior post-login | Bound impact, avoid bulk account creation or real emails |
| Profile page | Usually denied or redirected to login | Reads per account | Verify proper session and ownership checks |
| Orders API | May see 401/403/404 | Sees only data allowed for the role | BOLA/IDOR, per-object permission checks |
| Admin endpoints | Must be blocked for guests | Accessible only to appropriate roles | Function-level authorization, not just hiding UI menus |
| Data-mutating flows | Likely denied | Can operate if authorized | CSRF constraints, permission checks, side effects, and test data |
| Hidden features lacking UI links | Spider may miss | Spider may still miss | Requires API/OpenAPI catalog and independent test cases |

**Scan scope** and **permission scope** must be documented separately. An allowlisted URL does not mean the scanner account is permitted to read all data under that URL. Conversely, holding credentials does not grant authorization to scan an unapproved host or tenant.

### 2.1. Being Authenticated Is Not Just "Having a Cookie"

A cookie can expire, be ignored by the application, or maintain only an anonymous state. A bearer token can be valid yet lack required scopes. An account might log in and land in a pending confirmation or tenant-selection state. Thus, every scan needs **positive proof that protected functionality actually opened under the intended identity**.

## 3. Reading Requests/Responses to Identify Login State

Suppose an API returns the current user's own profile.

**Anonymous request:**

~~~http
GET /api/me HTTP/1.1
Host: app-staging.example.test
Accept: application/json
~~~

An API might respond:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Content-Type: application/json

{"error":"authentication_required"}
~~~

Or a session-based web application might redirect:

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

**Authenticated request:**

~~~http
GET /api/me HTTP/1.1
Host: app-staging.example.test
Accept: application/json
Authorization: Bearer <REDACTED_TEST_TOKEN>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"userId":"test-member-a","role":"MEMBER"}
~~~

These messages are illustrative only; applications may use session cookies, different status codes, or other JSON schemas. Do not use a **single status code** as proof of authentication/authorization. Inspect body, Content-Type, redirect chain, the identity recognized by the server, and role-appropriate data.

### 3.1. Easily Misinterpreted Codes

| Response | Possible meaning | Action needed |
|---|---|---|
| 200 OK | API success, login HTML page, or SPA shell | Compare Content-Type, body, and identity markers |
| 302 Found/303 See Other | Redirect to login or intermediate page | Inspect response **before** the tool auto-follows the redirect |
| 401 Unauthorized | Lacks valid credentials for the resource | Check token/session, `WWW-Authenticate`, and expiration |
| 403 Forbidden | Denied by policy/permissions | Could be user lacking role, WAF block, or another policy |
| 404 Not Found | Resource absent or intentionally hiding existence | Do not infer full permission checks; cross-check user and ID |
| 429 Too Many Requests | Rate limiting | Evaluate whether scanner exceeded approved limits |
| 5xx | App/gateway error | Check logs and load impact; do not automatically label as auth flaw |

**Special case:** Scanner requests `GET /api/me`, the app returns `302 /login`, the proxy auto-follows the redirect, and observes `200` on the login page. Looking solely at the final 200 misleads reports into thinking the API was scanned while logged in. **Preserve the redirect chain and verify actual identity.**

## 4. Common Authentication Mechanisms When Configuring DAST

| Mechanism | Traffic signals | Scanner requirements | Operational risks |
|---|---|---|---|
| Form login + session cookie | POST login, `Set-Cookie`, `Cookie` on subsequent requests | Submit test credentials, keep cookie jar, confirm logged-in | CSRF tokens, cookie expiry, logout, session rotation |
| HTTP Basic/Digest | `Authorization` header per challenge | Supply test credentials over TLS, only to allowed hosts | Credential leak in logs/proxy if improperly recorded |
| Bearer token for API | `Authorization: Bearer ...` | Obtain valid token, attach to allowed API requests | Token expiry, wrong scope, refresh failure |
| OAuth 2.0/OpenID Connect | Redirects to identity provider, callback, token | Replay app-compatible flow; handle redirects/PKCE and sessions | MFA, cross-domain login, linked accounts |
| API key | `x-api-key` or parameter by design | Provisioned test secret, within rate limits | Keys lack user/role binding; hard to conclude per-object permissions |
| Enterprise SSO/MFA | Browser login, OTP, or external approval | Approved test account or test method | Non-automatable flows, account lockouts |
| mTLS | Client certificate in TLS handshake | Configure client certificate for test environment | Certificates carry differing privileges; keep private keys secure |

**Additional distinction:** OAuth 2.0 is an authorization framework; OIDC provides an identity layer atop OAuth 2.0. With client credentials, tokens normally represent a client/service rather than **directly equaling a user session**. An access token with matching scopes does not automatically prove every reachable record belongs to the right user.

If SSO, MFA, CAPTCHA, or bot protection prevents the scanner from logging in, agree on an **authorized test path**: sandbox accounts, a staging identity provider, or dedicated test token issuance. Never break or disable production protections outside approved scope; document gaps when automation is infeasible.

### 4.1. Sessions and Identities Can Change Mid-Scan

A long-running DAST job may encounter:

- **Idle timeout:** session expires due to inactivity.
- **Absolute timeout:** session has a fixed expiration timestamp.
- **Refresh/rotation:** cookies or access tokens rotate after login/refresh.
- **CSRF tokens:** tokens must be extracted from appropriate responses and resent with state-changing requests.
- **Multi-tenant context:** user logged in yet hasn't selected an organization or switched tenants.
- **Logout and account lockout:** spider/active scan accidentally invokes logout endpoints or sends repeated failed logins.

The scanner needs mechanisms to renew sessions, detect logouts or token invalidation, and **stop or mark invalid** any scan portion no longer authenticated. An account logging in successfully at the start does not prove every later request remained authenticated.

## 5. Designing an Identity, Role, and Object Matrix

Testing with a single account answers very few authorization questions. Prepare test identities with clear relationships, for example:

- **ANON:** sends no credentials.
- **MEMBER_A:** owner of order `ORD-A` in tenant `T1`.
- **MEMBER_B:** owner of order `ORD-B` in the same tenant `T1`, with no permissions on `ORD-A`.
- **ADMIN_T1:** administrator of tenant `T1`, holding only policy-granted permissions.
- **MEMBER_T2:** user in another tenant `T2`, with no permissions on `T1` data.

Each account must be provisioned and used strictly within scope. Do not use real customer accounts or production admin tokens.

### 5.1. Example Expected Matrix

| Endpoint/action | ANON | MEMBER_A | MEMBER_B | ADMIN_T1 | MEMBER_T2 |
|---|---|---|---|---|---|
| `GET /public/products` | Public | Public | Public | Public | Public |
| `GET /api/me` | Denied | Profile A | Profile B | Admin profile | Profile T2 |
| `GET /api/orders/ORD-A` | Denied | Data A | Denied | Per T1 policy | Denied |
| `GET /api/orders/ORD-B` | Denied | Denied | Data B | Per T1 policy | Denied |
| `GET /api/admin/users` | Denied | Denied | Denied | Per T1 policy | Denied |
| `POST /api/orders` | Denied | Test data A only | Test data B only | Per policy | Per T2 policy |

These are **illustrative expectations**, not a universal standard for all apps. "Denied" cells can use 401, 403, 404, or policy-aligned behavior; what must be verified is that data is not returned and unauthorized operations are not executed. **Object-level authorization flaws (BOLA/IDOR)** occur when an app accepts a client-chosen ID without checking whether that caller is allowed to access the corresponding object.

### 5.2. Distinguishing Positive and Negative Tests

- **Positive:** MEMBER_A calls `GET /api/orders/ORD-A` and receives A's data. Verifies functionality works in valid context.
- **Negative:** MEMBER_B calls the same URL and is denied. Verifies permission checks on **the exact object**.
- **Unauthenticated:** ANON calls the same URL and is denied. Verifies login gating.
- **Cross-tenant:** MEMBER_T2 calls `ORD-A` and is denied despite being logged in. Verifies tenant isolation.

Never use a positive test's pass to infer a negative test will pass. Nor should a proxy-blocked request lead you to conclude the backend enforces permissions properly: identify which layer returned the response and whether alternate call paths exist.

## 6. Unauthenticated Testing Workflow

### Step 1 — Identify the Public Surface

List in-scope hosts, paths, methods, and public APIs; separate login/signup/recovery pages from protected endpoints. Cross-check routing configs, OpenAPI, gateways, and feature catalogs so endpoints without UI links are not missed.

### Step 2 — Run in a Truly Anonymous State

Do not reuse leftover cookies or tokens from prior tests. Use an isolated browser profile or credential-cleared test session. Verify a sample protected endpoint returns the expected "unauthenticated" response.

### Step 3 — Observe Responses and Leaks

With safe in-scope requests, verify public pages leak no private data, protected endpoints return no sensitive payloads, redirects stay within permitted hosts, and errors expose no tokens/internal details. Never treat an isolated 404/403 as a guarantee.

### Step 4 — Document Visibility Limits

If an anonymous spider discovers only `/`, `/login`, `/catalog`, and `/api/health`, record precisely those four touched resource groups. Never conclude all of `/api/orders` or admin areas were sufficiently tested. Keep the list of unreachable features to hand off to authenticated testing.

## 7. Authenticated Testing Workflow

### Step 1 — Prepare Accounts and Synthetic Data

Create test accounts by role and tenant requiring verification. Prepare resource records with explicit ownership (`ORD-A`, `ORD-B`). Approvers must agree on hosts, time windows, action scope, and impact. For create/update/delete flows, use synthetic data only with cleanup plans.

### Step 2 — Log In or Issue Test Tokens

Follow app-supported flows: form login, API tokens, OIDC, or other mechanisms. Verify tokens/cookies belong to the **right identity** and right environment; never transmit credentials over unencrypted HTTP or store them in public source/configs.

### Step 3 — Verify the Session Is Actually Logged In

Call an endpoint requiring authentication that returns identity, e.g., `GET /api/me`. Compare the response against the expected test user, role, and tenant. "Logged-in" indicators should verify **account-specific data**, not merely a generic "Logout" string in the UI.

### Step 4 — Discover Functions per Role

For each role, keep the scanner inside its context/allowlist, use the matching session, and list URLs/methods actually reached. Separate pages, APIs, and dynamic SPA requests; some endpoints surface only through specific interactions or OpenAPI imports.

### Step 5 — Test Permissions Against the Matrix

Send valid requests targeting the account's own resources, then try synthetic resources belonging to another account **within test data**. Compare statuses, bodies, server actions, and logs. For state-changing operations, use dedicated tests with rollback/cleanup rather than letting an active scanner generate bulk transactions.

### Step 6 — Monitor Session Lifetime

After each test group, re-verify `/api/me` or configured logged-in indicators. If a session expires, split results before and after session loss, recover the session, or mark unexecuted. Never blend post-logout anonymous requests into an authenticated report and claim all routes were tested.

### Step 7 — Triage and Cross-Check Evidence

Tag findings by **account/role/tenant, method, endpoint, test data, timestamp, session validity, and deployment build**. When investigating root causes, inspect auth/authorization logic in code and gateway/framework configs using Semgrep/CodeQL or code review.

## 8. Configuring Authenticated DAST with OWASP ZAP

ZAP can act as an intercepting proxy, spider/discover, and run checks depending on mode. Using ZAP on authenticated apps requires managing several distinct concepts:

1. **Context:** URL boundaries and application sections permitted for testing; declare includes/excludes to prevent crawling out-of-scope hosts/paths.
2. **Authentication method:** how login sessions are acquired or replayed—such as forms, scripts, or browser-based flows depending on the system and tool version.
3. **Session management:** how ZAP attaches cookies, tokens, or server-required state to subsequent requests.
4. **Users:** test identities and corresponding credentials/secrets; multiple roles may exist.
5. **Logged-in/logged-out indicators:** **sufficiently reliable** signals detecting whether the scanner still holds the right session or was bounced to login.
6. **Scan user/identity:** every discovery/check activity must specify the chosen account; never assume every scanner job automatically inherits a browser session.

Actual ZAP features and Automation Framework syntax vary across versions/add-ons. Prior to CI execution, verify which authentication and session management modes your installed ZAP supports; **never commit real credentials into Git configuration files**.

### 8.1. A ZAP Configuration Verification Pass

In sequence:

1. Verify the context contains only approved hosts/paths.
2. Test logging in a test user via the proxy or configured automation method.
3. Open History and verify post-login requests carry the proper cookies/tokens; mask secrets when saving evidence.
4. Send `GET /api/me`, matching user ID/role/tenant and genuine API body. If a login HTML page appears, configuration is incomplete.
5. Send an equivalent anonymous request and confirm behavior differs per policy.
6. After a period of activity, call `/api/me` again to catch expired tokens/session changes.
7. Run **approved** discovery and scans per user, then verify actual results include planned URLs, methods, and accounts.

For **SPAs** or OAuth/OIDC, login flows may involve redirects, popups, JavaScript, CSRF tokens, PKCE, and browser state. Simple HTTP forms cannot reliably replay those flows. Use appropriate browser/script methods or approved test token issuance; if blocked, report blocked status rather than claiming authenticated scan coverage.

### 8.2. Login/Logout Indicators Must Be Reliable

**Weak indicator:** response has status 200 or body contains the word "Welcome".

**Stronger indicator:** `GET /api/me` returns expected JSON format, `userId` matches the configured account, role/tenant aligns, and session stays accepted. Logout indicators can be API `401` or redirects to login **with redirect-chain inspection**, not just any `302`.

Account for apps returning `200` with JSON errors, SPAs serving HTML for every route, CDNs serving cached pages, or WAFs blocking requests pre-backend. A strong indicator for one app may not transfer unmodified to another.

### 8.3. Passive and Active Scanning When Logged In

**Passive scanning** analyzes recorded requests/responses; however, **spider/crawl generates real requests** and can trigger functionality if the app misuses GET semantics. **Active scanning** can send test payloads, high request volumes, data-mutating methods, or alter workflows.

Run active scans only on permitted endpoints, roles, and environments; cap rates, duration, data, and actions. Exclude or control operations sending real emails/SMS, real payments, deleting data, updating sensitive profiles, logging out, or calling third-party systems. An admin account expands scanner privileges and equally **amplifies potential impact**.

## 9. API Examples and State Comparison

Suppose `MEMBER_A` owns `ORD-A` and `MEMBER_B` owns `ORD-B`. Run these three requests only on an authorized test environment:

~~~http
GET /api/orders/ORD-A HTTP/1.1
Host: api-staging.example.test
Accept: application/json
~~~

~~~http
GET /api/orders/ORD-A HTTP/1.1
Host: api-staging.example.test
Authorization: Bearer <REDACTED_MEMBER_A_TOKEN>
Accept: application/json
~~~

~~~http
GET /api/orders/ORD-A HTTP/1.1
Host: api-staging.example.test
Authorization: Bearer <REDACTED_MEMBER_B_TOKEN>
Accept: application/json
~~~

**Illustrative expectation:** the first request is denied; the second returns order A's data; the third must not return order A's data to B. Systems may return 403 or 404 to B to hide resource existence. The third response body containing A's data when B lacks permission indicates **BOLA/IDOR** requiring verification.

When evaluating, check:

- Which token was used and was it verified by the server? Is the session still valid?
- Does `ORD-A` truly belong to A, and is B denied shared access by business rules?
- Did the response originate from the order endpoint or a gateway error/login page?
- Does the body hold private data or only public error/metadata messages?
- Did server-side state change unintentionally?

**Never equate identical 200 statuses with identical privilege levels.** An API might return 200 with user-filtered results, or 200 wrapping an error in JSON. Content and object relationships determine security meaning.

## 10. Security Testing Classes Tied to Authentication State

| Issue | Anonymous check | Authenticated check | Conclusion limits |
|---|---|---|---|
| Missing login gate | Call protected API directly | Compare against valid behavior | 401 on one route does not prove all routes are protected |
| BOLA/IDOR | Usually blocked immediately | Compare A/B/tenant with test data | Must verify object-sharing policies |
| Broken Function Level Authorization | Guest calls admin API | MEMBER calls admin API; ADMIN calls validly | Hiding UI buttons is not backend enforcement |
| Session fixation/rotation | Inspect pre-login session | Inspect post-login, logout, session lifecycle | Do not infer a bug merely because a cookie appears before/after; inspect actual mechanism |
| CSRF | Inspect cookies/sessions and endpoints | Test state-changing actions under allowed conditions | SameSite/CORS do not replace all CSRF controls |
| Cookie security | Read `Set-Cookie` if present | Inspect session cookies and attributes | Missing headers on a JSON API differ in impact from HTML |
| CORS misconfiguration | Send test `Origin` in scope | Check browser credential handling and readable data | CORS is not an authentication/authorization mechanism |
| Rate limiting/account lockout | Observe public responses | Observe per-user/token limits | Do not brute-force or lock accounts outside plans |
| Token scope/lifetime | Observe auth requirements | Test tokens with valid/wrong scopes | Must check issuer/audience, config, and expiry |

Testing expired tokens, failed logins, or logouts can break the session the scanner relies on. Execute these separately with dedicated test accounts or in a separate phase, then restore and re-verify sessions before continuing scans.

## 11. Misread Findings and Missed Findings Due to Authentication State

### 11.1. Common Scenarios

| Observation | Likely explanation | Verification |
|---|---|---|
| ZAP reports 0 findings after 40-min authenticated scan | Session expired early; scanner only hit login page | Inspect History, `/api/me`, and URLs actually visited |
| Many endpoints return 200 with identical HTML | SPA shell or post-redirect login page | Compare Content-Type, body, redirect chain, and identity |
| Admin API returns 403 for MEMBER | Proper authorization or WAF/policy block | Cross-check with test ADMIN; inspect response source |
| MEMBER_B reads ORD-A | Possible BOLA or valid shared permission | Verify ownership metadata and sharing policy |
| API returns 404 for B yet 200 for A | Possible resource-existence hiding | Check body/logs and other HTTP methods |
| ZAP sees only GET, misses POST/PATCH | Spider missed actions or was blocked by CSRF | Cross-check API spec and controlled functional tests |
| Scan redirects to off-host SSO page | Valid redirect exceeding scan scope | Bound context and establish a separate IdP plan |
| Report flags missing CSRF token | Session cookie may need CSRF, or bearer-token API skips auto-send | Evaluate browser behavior, SameSite, Origin, and endpoint semantics |

**False positives** require evidence refuting **the exact condition the rule asserts**. A flaw failing to reproduce due to session loss or missing privileges is insufficient to label it a false positive. **False negatives** appear when crawlers miss routes, scanners use under-privileged roles, or login models break.

### 11.2. Sample Triage Record

~~~yaml
finding_id: DAST-AUTH-EXAMPLE-01
application: checkout-staging
deployment_revision: "<COMMIT_SHA>"
endpoint: "GET /api/orders/ORD-A"
expected_access:
  owner: MEMBER_A
  denied: [ANON, MEMBER_B, MEMBER_T2]
observed:
  anonymous: "401 from API"
  member_a: "200 with test order A"
  member_b: "404 with no order data"
session_check:
  method: "GET /api/me"
  result: "Correct user ID for each test account"
evidence: "Sanitized request/response plus test fixture ownership"
status: "Expected authorization behavior in tested cases"
limits: "Does not cover all endpoints or all roles"
~~~

This is an **illustrative record**, not an official ZAP configuration or real test report. All logs and reports must mask `Cookie`, `Authorization`, `Set-Cookie`, CSRF tokens, secrets, and personal data. Reference accounts by **role alias** rather than credential content.

## 12. Combining SAST to Pinpoint Root Cause

DAST results reveal **behavior at the running endpoint**, yet sometimes cannot pinpoint where a control is missing. SAST and code review locate layers holding the logic:

- **Controller and routes:** does the endpoint have permission annotations or rely solely on gateway checks?
- **Spring Security filter chain:** request matchers, rule ordering, `permitAll` rules, and token/session handling.
- **Services and repositories:** do queries constrain `ownerId`/`tenantId`?
- **Object-level authorization:** is ownership verified on the specific record before returning data or mutating state?
- **Deployment config:** do gateway, proxy, trusted headers, and cookie/CORS/CSRF policies differ from test environments?

Example service designed to return only the authenticated user's orders:

~~~java
@GetMapping("/api/orders/{orderId}")
public ResponseEntity<OrderDto> getOrder(
        @PathVariable UUID orderId,
        Authentication authentication) {
    String subject = authentication.getName();
    return orderService.findByIdForOwner(orderId, subject)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
}
~~~

This pattern **assumes `findByIdForOwner` genuinely checks ownership in the service/repository**; reading method names alone does not prove safety. Verify whether `subject` maps accurately to user/tenant, whether admin accounts hold expected access, and whether alternate endpoints fetch orders without equivalent checks.

Semgrep can find route/annotation access patterns worth reviewing; CodeQL can assist tracing data flows, call paths, or relevant queries. Do not conclude from **a missing `@PreAuthorize` on a controller** that authorization is definitely absent: checks may live in the filter chain, service method, or repository. Conversely, an annotation's presence does not guarantee object-level enforcement.

## 13. Integrating Anonymous and Authenticated Testing into CI/CD

### 13.1. Splitting Jobs by Identity and Objective

```mermaid
flowchart TD
    A[Deploy staging with synthetic data] --> B[Verify host, version, and allowlist]
    B --> C[Anonymous checks]
    B --> D[Login MEMBER_A/MEMBER_B]
    B --> E[Login test ADMIN]
    D --> F[Verify /api/me and session]
    E --> G[Verify /api/me and session]
    C --> H[Compare authorization matrix]
    F --> H
    G --> H
    H --> I[Scoped ZAP discovery/scan]
    I --> J[Report coverage, triage, and gate]
```

A pipeline can separate jobs:

1. **Anonymous DAST:** no credentials; verifies public surface and expected denial on protected endpoints.
2. **Authenticated discovery/scan per role:** uses dedicated test secrets, verifies login, bounds context, and logs actually accessed endpoints.
3. **Authorization regression:** A/B/tenant tests written with explicit expectations, executed independently of general crawlers.
4. **Triage/gate:** consolidates results per build version, ensuring no job is marked successful when **login fails** or minimum coverage thresholds are missed.

Never place secrets in public configurations. Use secret managers or securely provisioned CI environment variables; restrict per-account privileges, token lifetimes, and log/artifact read access.

### 13.2. Example Test Contract (Illustrative, Not ZAP Syntax)

~~~yaml
application: checkout
environment: staging
base_url: "https://app-staging.example.test"
allowed_hosts:
  - "app-staging.example.test"
test_identities:
  - id: ANON
    authentication: none
  - id: MEMBER_A
    credential_ref: "secret-store/staging/member-a"
  - id: MEMBER_B
    credential_ref: "secret-store/staging/member-b"
  - id: ADMIN_T1
    credential_ref: "secret-store/staging/admin-t1"
login_verification:
  endpoint: "/api/me"
  expected_fields: ["userId", "role"]
required_checks:
  - "ANON cannot read /api/me"
  - "MEMBER_A can read test order ORD-A"
  - "MEMBER_B cannot read test order ORD-A"
  - "MEMBER_A cannot use admin-only function"
excluded_actions:
  - "real payment"
  - "delete production data"
  - "send external notifications"
~~~

This is an **illustrative test contract** for teams to translate into ZAP Automation Framework configs, integration tests, or internal policy systems. It must not be assumed directly runnable by ZAP. For real automation, verify your ZAP version's schema, context, auth/session, users, jobs, output, and logged-in check mechanisms.

### 13.3. Avoiding a "Green Pipeline" Scanning the Wrong Role

Distinguish three conditions:

- **Execution success:** job completed with no tool crashes.
- **Authentication success:** every user logged in cleanly and maintained valid sessions at checkpoints.
- **Coverage success:** intended URLs, HTTP methods, and roles were actually tested; authorization probes yielded observable outcomes.

If `MEMBER_A` login fails yet ZAP still runs an anonymous spider, **the job must report failing authenticated test prerequisites**, regardless of findings count.

### 13.4. Context-Aware Coverage Measurement

Instead of counting URLs alone, use **endpoint + method + identity/role + data condition**, for example:

~~~text
GET /api/orders/ORD-A | ANON      | must be denied
GET /api/orders/ORD-A | MEMBER_A  | must return ORD-A
GET /api/orders/ORD-A | MEMBER_B  | must be denied
GET /api/orders/ORD-A | ADMIN_T1  | per approved permissions
~~~

One way to measure:

~~~text
Coverage = matrix cases executed with valid evidence
           / total approved matrix cases
~~~

For example, if 18 authorization cases are approved, 15 execute, and three are blocked due to missing admin sessions, report **15/18 cases with evidence; three untested due to admin session error**. Saying 15/18 does not prove all 15 passed safely; separate **passed**, **failed**, **blocked**, and **not applicable**. Blocked cases need owners and remediation plans.

## 14. Practice Exercise: Designing DAST for an Order System

**Context:** Staging hosts `/public/products`, `/api/me`, `/api/orders/{id}`, `/api/orders` (POST), and `/api/admin/users`. The team has four test accounts: `MEMBER_A`, `MEMBER_B`, `ADMIN_T1`, `MEMBER_T2`; `ORD-A`, `ORD-B`, and each tenant are pre-seeded.

### Task A — Differentiate Two Scan Passes

Write scope for **ANON** and **MEMBER_A** runs. For each run, state:

- Permitted endpoints, methods, and data.
- Expected session state.
- Which indicator proves the scanner holds the right identity.
- Features likely missed if crawling only the homepage.

### Task B — Build an Authorization Matrix

Create at least six positive and negative cases across `/api/me`, `ORD-A`, `ORD-B`, and the admin endpoint. Cover **unauthenticated**, **same owner**, **different owner**, **different tenant**, and **different role**. State synthetic data required to verify outcomes.

### Task C — Analyze Failed Scan Signals

Suppose logs show:

~~~text
10:01 Login MEMBER_A -> 302 /dashboard
10:02 GET /api/me -> 200 {"userId":"test-member-a"}
10:17 GET /api/orders/ORD-A -> 302 /login
10:17 GET /login -> 200 HTML
10:20 Scan finished: 0 alerts
~~~

**Question:** Can we report "Authenticated DAST completed, zero vulnerabilities"? What evidence shows session loss and which results need attention?

### Task D — Triage an Authorization Observation

`MEMBER_B` sends `GET /api/orders/ORD-A` and gets `200` with order A's contents. State conditions to evaluate whether this is BOLA/IDOR, ownership details to verify, and minimum evidence to open a finding. Never use real user data.

### Suggested Answers

1. **A:** ANON tests only public surfaces and endpoint gating. MEMBER_A needs valid login/session, `/api/me` check, OWNED data scope, and permitted APIs; distinguish a spider failing to find an endpoint from an endpoint actually being secure.
2. **B:** Combine ANON denied `/api/me`, MEMBER_A reads `ORD-A`, MEMBER_B denied `ORD-A`, MEMBER_T2 denied `ORD-A`, ADMIN_T1 per policy, MEMBER_A denied `/api/admin/users`.
3. **C:** No. `GET ORD-A` redirected to login at 10:17; all session-dependent tests after that point must be reviewed and likely re-run with a valid session. "0 alerts" lacks context and proves nothing about security.
4. **D:** Verify B lacks valid permission on `ORD-A`, response truly contains A's private data, token B is valid, and endpoint/deploy version match; cross-check object authorization logic in code before concluding.

**Completion criteria:** Matrix table includes positive/negative cases, each listing **identity, endpoint, method, object ID, expectation, actual outcome, and session evidence**; includes login-failure detection and never treats an unauthenticated scan as successful.

## 15. Checklist Before Concluding Authenticated/Unauthenticated DAST

- [ ] Hosts, paths, methods, and actions in scope are approved.
- [ ] Test accounts, roles/tenants, permissions, and synthetic data are clearly defined.
- [ ] No credentials bleed from authenticated jobs into anonymous jobs.
- [ ] Login indicators are verified against an endpoint/response identifying real account data.
- [ ] Plan handles cookie/token expiration, refresh, logout, CSRF, and SSO/MFA.
- [ ] ZAP context/allowlists prevent expanding to out-of-scope hosts/paths.
- [ ] Spider and active scan are bounded by impact permissions, rate, and data.
- [ ] Every key object has tests for owner, another user, another tenant, and anonymous where applicable.
- [ ] Full redirect chains, status, Content-Type, and bodies are read before triage.
- [ ] Endpoints + methods + roles + objects are recorded, separating passed/failed/blocked.
- [ ] False alerts are closed only with evidence; missing privileges/sessions are marked blocked.
- [ ] DAST results are cross-checked with source code, SAST rules, and deployment revision when needed.
- [ ] Credentials/tokens/cookies and sensitive data are masked in reports and logs.

## Summary

**Unauthenticated DAST** reveals the public surface and how the system blocks unauthenticated access; **authenticated DAST** opens flows granted to each identity. To assess security accurately, design **role, tenant, and object authorization matrices**, maintain stable sessions, and verify the scanner genuinely operates as the right account. A scan returning 0 alerts is meaningless if the scanner got logged out or only saw the login page. OWASP ZAP delivers runtime request/response evidence; Semgrep, CodeQL, and code review explain authorization conditions and unreached code paths. Results become valuable in CI/CD when paired with login context, scope, build versions, coverage, and evidence-backed triage decisions.

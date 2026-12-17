# Testing Unauthenticated Function Access

## Learning Objectives

After this lesson, you can:

- Distinguish **authentication** from **function-level authorization** and object-level data authorization.
- Design tests to determine whether an **unauthenticated** visitor can invoke functionality that should require authentication.
- Accurately distinguish intentionally public routes from routes requiring protection; avoid treating every HTTP 200 route as a vulnerability.
- Test true anonymous state without carrying over cookies/tokens from prior sessions; inspect redirect chains, response bodies, API gateways, and caches to avoid misdiagnosis.
- Use OWASP ZAP to observe and organize scoped DAST; use Semgrep/CodeQL alongside Spring Security reviews to explain application behavior.
- Record positive/negative results, classify false positives and unexecuted cases, and create regression tests in CI/CD.

## 1. Problem Statement: "Not Logged In" Is a Specific Security Condition

In the **DEVSECOPS_SAST_DAST** module, DAST (Dynamic Application Security Testing) evaluates the **running application** from a client's perspective. SAST (Static Application Security Testing), with tools like **Semgrep** and **CodeQL**, inspects code structure and data flows to find areas with potentially incomplete control configuration or enforcement. Both techniques complement each other when verifying whether an endpoint truly enforces login.

An application may allow guests to browse a product catalog, while only authenticated accounts may view a shopping cart, download personal reports, or place orders. Functions in the latter group must reject requests lacking a valid session, **even when their URLs are known**.

Example:

~~~text
GET  /public/products           -> expected public
GET  /api/me                    -> expected to require login
GET  /api/orders/{id}           -> requires login + order authorization
POST /api/orders                -> requires login + business conditions
GET  /api/admin/reports         -> requires login + ADMIN role
POST /auth/login                -> controlled public access for signing in
~~~

A menu hiding the "Export Report" button from guests **is not a security boundary**. A client can send a request directly to the URL if it knows the path; the backend must enforce permissions itself. Likewise, redirecting unauthenticated users from the home page to /login does not guarantee that all underlying APIs are protected.

**Lesson goal:** Verify that **functions defined as requiring login** cannot be executed by a truly anonymous request, while avoiding mislabeling legitimately public functions as vulnerabilities.

### 1.1. Concepts to Distinguish

| Concept | Question | Example | Common Mistake |
|---|---|---|---|
| Authentication | Has the client proven its identity? | Valid session cookie, verified bearer token | Omitting login checks on sensitive APIs |
| Function-level authorization | Which **actions** may this identity invoke? | Only ADMIN can call admin APIs | MEMBER invoking ADMIN functions |
| Object-level authorization | Which **specific resources** may this identity access? | MEMBER A reads only A's order | MEMBER B reads A's order despite being logged in |
| Session management | Is the session active, expired, or revoked? | Cookie or access token | Scanner assumes anonymous while still carrying an old cookie |
| Public access policy | Which functions intentionally require no login? | Catalog and help pages | Reporting every HTTP 200 endpoint as a flaw |

An endpoint may enforce login properly yet still suffer from **Broken Function Level Authorization** if MEMBER can invoke ADMIN operations. It may also check roles properly yet lack object-level checks, causing BOLA/IDOR. These are complementary issues and **should not be conflated with unauthenticated access evidence**.

## 2. Establish an Authorization Policy Before Scanning

### 2.1. Classify Functions by Business Purpose

A tester cannot conclude a defect from a response alone without knowing **access expectations**. Before sending requests, align on the policy with the service owner:

| Function | Guest ANON | MEMBER | ADMIN | What to Distinguish |
|---|---|---|---|---|
| Browse public catalog | Allow | Allow | Allow | Is any internal data accidentally included? |
| Login / register per policy | Allow with limits | Per app state | Per app state | Public does not mean lacking abuse protection |
| GET /api/me | Deny | Return own profile | Return own profile | Not an HTML login page |
| GET /api/orders/{id} | Deny | Per ownership | Per admin policy | Must consider object ID |
| POST /api/orders | Deny | Conditional | Per policy | State-changing request; use dedicated fixture |
| GET /api/admin/reports | Deny | Deny | Per ADMIN role | Separate login requirement from role check |
| GET /health | Per system policy | Per policy | Per policy | May be minimal public or private |
| POST /api/integrations/callback | Per integration contract | Not applicable | Not applicable | May use signatures/mTLS instead of user login |

**Do not rigidly treat every function without a user session as a defect.** Webhooks may authenticate via signatures, API keys, or mTLS; machine-to-machine APIs may use client credentials. The focus is whether **an authentication mechanism matching policy exists**, not necessarily a traditional login page.

### 2.2. Inventory Endpoints by HTTP Method

A single path can expose multiple actions:

~~~text
GET    /api/reports           -> list reports
POST   /api/reports           -> create report
GET    /api/reports/{id}      -> download a report
DELETE /api/reports/{id}      -> delete report
~~~

Testing only GET and concluding all of /api/reports is protected is incomplete. Permission rules may differ across GET, POST, and DELETE. Record **host, method, route template, role, environment, revision, and expected behavior**.

Knowing a method exists **does not automatically authorize** sending state-mutating requests. For POST/PATCH/DELETE, prefer integration tests with synthetic data, reversible transactions, and explicit approval.

## 3. What Does "Anonymous" Mean in HTTP?

### 3.1. More Than Just Skipping a Password

A request is considered an ANON test only when it **carries no valid credentials** for the target system. Verify:

- No Authorization header containing a valid bearer/basic credential.
- No active session cookie retained from a prior login.
- No custom API keys or auth headers automatically injected by a test harness.
- No gateway/SSO automatically attaching an identity from a browser profile or environment VPN/proxy policy.
- No cached response reused from another identity.

A browser previously logged into SSO may silently authenticate the client without the tester realizing it. Therefore, ANON tests should use a **separate cookie jar/profile** and verify via an identity endpoint that no session is recognized.

### 3.2. Three Test Request Forms

**A. Without credentials:**

~~~http
GET /api/me HTTP/1.1
Host: app-staging.example.test
Accept: application/json
~~~

**B. With a valid test token as a positive control:**

~~~http
GET /api/me HTTP/1.1
Host: app-staging.example.test
Accept: application/json
Authorization: Bearer <REDACTED_MEMBER_TEST_TOKEN>
~~~

**C. Fake/invalid token, only with approved fixtures:**

~~~http
GET /api/me HTTP/1.1
Host: app-staging.example.test
Accept: application/json
Authorization: Bearer definitely-not-a-valid-token
~~~

Do not merge these three cases into a single concept. **No credential** tests whether the function is open to ANON; **invalid credential** tests rejection of forged/bad credentials; **valid credential** verifies the function works for authorized users. All three provide complementary information.

### 3.3. Illustrative Results Table

| Case | GET /api/me | Sound Conclusion |
|---|---|---|
| ANON, no cookie/token | 401 with error JSON | Anonymous denial matches expectation for tested case |
| MEMBER_TEST with active token | 200 with matching userId | Evidence function works when authenticated |
| Invalid token | 401 | Evidence server rejects that test token |
| ANON receives 302 to login | 302 and login page | Login barrier exists on tested path; inspect redirect chain |
| ANON receives 200 JSON profile of someone else | Potentially severe defect | Rule out cache/SSO/fixture issues and verify real data |

Do not extrapolate one 401 on GET /api/me to conclude all other endpoints deny ANON. Conclusions apply strictly to the **observed path, method, deployment revision, and context**.

## 4. Interpreting 200, 302, 401, 403, and 404 Accurately

### 4.1. HTTP Status Code Is Only the First Step

| Response | Possible Meaning | Further Checks Required |
|---|---|---|
| 200 OK | Valid API data, HTML login page, SPA shell, or JSON-wrapped error | Content-Type, body, actual recognized user |
| 201 Created | Resource may have been created | Check effect in test fixture; do not blindly resend |
| 202 Accepted | Server accepted background task | Verify whether job was scheduled for ANON |
| 301/302/303/307/308 | Login redirect, canonical URL, or gateway | Inspect Location, whether method is preserved/changed, target host |
| 401 Unauthorized | Missing or invalid authentication per policy | Response origin, WWW-Authenticate, session/token |
| 403 Forbidden | Permission denial, CSRF, WAF, or other policy | Distinguish function access from blocking at another layer |
| 404 Not Found | Route absent or app hides resource existence | Compare with valid role, routing, revision, and test object |
| 405 Method Not Allowed | Method unsupported at some layer | Do not try all other methods blindly if side-effecting |
| 429 Too Many Requests | Hit quota/rate limit | Slow down, respect Retry-After |
| 5xx | App, proxy, or upstream error | Collect permitted logs; insufficient to prove bypass |

**401 and 403 are not mandatory on every protected endpoint.** An application may return 404 to avoid disclosing resources or redirect browsers to a login page. What matters is that the request **cannot execute the protected function** and leaks no unauthorized data.

### 4.2. The "200 After Redirect" Trap

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

HTTP client follows the redirect:

~~~http
GET /login HTTP/1.1
Host: app-staging.example.test
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<html>Sign in</html>
~~~

If a report records only the **final 200 status**, readers may think GET /api/orders returned data. In reality, **200 belongs to /login**. In ZAP History or HTTP traces, record the **initial URL, every redirect hop, Content-Type, and final body**.

### 4.3. A 403 May Be Unrelated to Login

Suppose an ANON POST request receives 403. The cause could be a CSRF filter, WAF, or gateway; you cannot conclude from that alone that the controller properly enforces authentication. You must identify **which layer rejected the request**. If blocking relies on CSRF that could be bypassed in another permitted flow, authentication enforcement might still be missing.

Do not strip or tamper with CSRF tokens to "get past 403" out of scope. Authenticated testing and CSRF testing are separate checks with distinct designs and impact approvals.

## 5. Scoped ANON Testing Workflow

### Step 1 — Confirm Policy, Endpoints, and Identities

Gather business function inventories and classify them as **public**, **login required**, **role restricted**, or **service-to-service**. Confirm hosts, environments, methods, test accounts, synthetic data, impact limits, and approvers.

### Step 2 — Collect Endpoint Inventory from Multiple Sources

Cross-reference API specs/OpenAPI, routers, Spring controllers, gateways, and UI-observed traffic; do not rely solely on menus. An endpoint absent from the UI may still be active. Record **route template + method**; never treat an arbitrary discovered URL as proof of a vulnerability.

### Step 3 — Set Up a Truly Anonymous Client

Create a clean cookie jar/profile free of stale sessions, Authorization headers, API keys, or internal headers. For CLI tests, verify the HTTP client does not automatically inject credentials from config files or proxies. Check a protected identity endpoint first before continuing.

### Step 4 — Run Safe Probes and Record Responses

Prefer GET/HEAD against approved test resources. For mutating methods, use dedicated API/integration tests in an isolated environment; never let spiders submit create/delete requests automatically.

Record **method, URL, ANON role, timestamp, HTTP status, redirect chain, Content-Type, sanitized body, and server-side traces if available**.

### Step 5 — Compare Against a Valid Session

Use MEMBER_TEST or ADMIN_TEST (per policy) to call the same function. The goal is to distinguish:

- ANON blocked while authorized user served: evidence of control on the tested path.
- Both ANON and MEMBER blocked: possible wrong endpoint, disabled feature, or invalid environment.
- ANON served data whose policy requires login: candidate defect to investigate.
- ANON gets 200 but content is only the login page: not successful function access.

### Step 6 — Verify Actual Effect and Eliminate Confusion

Verify whether the backend actually retrieved data, enqueued a job, or executed the protected action. For status 202, inspect test job/event outcomes; 202 alone does not prove execution. For cached responses, confirm no prior session output was served by mistake.

### Step 7 — Triage, Document Limitations, and Write Regression Tests

Classify **PASS / FAIL / BLOCKED / INCONCLUSIVE / NOT_RUN** against published expectations. Every finding must include evidence confirming **truly unauthenticated state** and actual function execution. If permissions are missing, environment is down, or only gateway errors appear, do not close as false positive by guessing.

~~~mermaid
flowchart TD
    A[Route and policy inventory] --> B[Create credential-free ANON client]
    B --> C[In-scope, non-mutating request]
    C --> D{Protected function executed?}
    D -->|Signs observed| E[Inspect body, cache, gateway, server state]
    D -->|Denied| F[Compare against authorized account]
    D -->|Unclear| G[BLOCKED / INCONCLUSIVE]
    E --> H{Evidence auth bypassed?}
    H -->|Yes| I[Finding to fix + regression test]
    H -->|Insufficient| G
    F --> J[Assess policy alignment and coverage]
~~~

## 6. End-to-End Example: Orders and Reports API

### 6.1. Business Context

Staging has synthetic accounts MEMBER_A, MEMBER_B, and ADMIN_T1. ORD-A is owned by MEMBER_A, ORD-B by MEMBER_B. Scope permits GET requests on synthetic data only; order creation POSTs are tested in isolated integration tests.

| Case | Request | Identity | Expectation |
|---|---|---|---|
| T1 | GET /public/products | ANON | 200 public catalog, no PII |
| T2 | GET /api/me | ANON | No profile data; 401 or login behavior per design |
| T3 | GET /api/orders/ORD-A | ANON | Denied, ORD-A not disclosed |
| T4 | GET /api/orders/ORD-A | MEMBER_A | Returns ORD-A data |
| T5 | GET /api/orders/ORD-A | MEMBER_B | Denied per object authorization |
| T6 | GET /api/admin/reports | ANON | Denied |
| T7 | GET /api/admin/reports | MEMBER_A | Denied |
| T8 | GET /api/admin/reports | ADMIN_T1 | Allowed if policy grants access |

**T3** tests login requirement. **T5** tests object-level authorization. **T7** tests function-level authorization. All are necessary, but must not be counted as the same test.

### 6.2. Example ANON Request and Proper Response

~~~http
GET /api/orders/ORD-A HTTP/1.1
Host: app-staging.example.test
Accept: application/json
~~~

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store

{"error":"authentication_required"}
~~~

This result **matches policy** in the illustrative environment. However, a 401 from a gateway could hide misconfiguration on another internal route; inspect both public gateway config and whether backend paths are directly reachable bypassing the gateway.

### 6.3. Example Candidate Login-Requirement Bypass

Suppose ANON calls:

~~~http
GET /api/reports/export/latest HTTP/1.1
Host: app-staging.example.test
Accept: application/json
~~~

And receives:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"reportId":"REPORT-TEST-01","owner":"test-member-a","status":"ready"}
~~~

This is a **lead requiring investigation**, not automatically a high-impact finding. Confirm the endpoint is truly private per policy, the response is not public sample data, no hidden SSO/cookie exists, it was not served from a misconfigured cache, the caller was genuinely ANON, and the body information is unauthorized for guests.

If test artifacts contain private download URLs, verify via logs, isolated API tests, and policy rather than attempting to download real sensitive files. Never use real customer data as evidence.

### 6.4. Status Code 200 Without Actual Access

Many SPAs return the same HTML shell for every path:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<!doctype html><html><div id="root"></div></html>
~~~

If a request to /api/orders/ORD-A receives this HTML shell, it may be a fallback route or proxy behavior, **not proof of reading an order**. Inspect the SPA network calls, actual API route handler, and returned data.

## 7. Tracing Root Causes in Spring Security

### 7.1. Distinguish URL Matching from Service Checks

In Spring Boot/Spring Security, authorization may be enforced at multiple layers:

- SecurityFilterChain, request matchers, authentication entry point.
- Method security annotations such as @PreAuthorize (when enabled and invoked properly).
- Permission checks in services and user/tenant-scoped repository queries.
- API gateway/reverse proxy or identity-aware proxy.

**Absence of @PreAuthorize on a controller does not prove login is missing.** A filter chain may protect all APIs. Conversely, having @PreAuthorize does not guarantee the service checks object ownership or that the annotation is actually intercepted.

### 7.2. Example Misconfiguration Missing Control

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**", "/auth/**").permitAll()
            // INTENTIONALLY WRONG: opens all /api/**, including private resources.
            .requestMatchers("/api/**").permitAll()
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()));
    return http.build();
}
~~~

If this configuration applies to that route, tokenless requests can pass **the authorizeHttpRequests rule for /api/**, depending on other filters and policies. Service/gateway protections might still reject it; this is a **misconfiguration candidate** to verify at runtime.

### 7.3. More Appropriate Illustrative Configuration

~~~java
import static org.springframework.security.config.Customizer.withDefaults;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/public/**").permitAll()
            .requestMatchers("/auth/login").permitAll()
            .requestMatchers("/api/admin/**").hasRole("ADMIN")
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(withDefaults()));
    return http.build();
}
~~~

This assumes the API uses **JWT bearer tokens verified by Spring Security**; issuer/key configuration and dependencies are set up separately. The snippet illustrates route rules only, **not a complete configuration for every application**.

Meaning:

1. GET /public/** is opened per contract; other HTTP methods on that path are not automatically permitted.
2. The public login endpoint is explicitly listed, though it still needs abuse protection and additional security controls.
3. /api/admin/** requires the ADMIN role before the broader /api/** rule.
4. Remaining /api/** routes require authentication.
5. Unmatched requests are rejected under a default-deny policy.

**Matcher ordering matters** because specific rules must precede general ones. You must also inspect **multiple SecurityFilterChains**, securityMatcher, context path, HTTP methods, dispatchers, and reverse proxies. Another higher-priority chain or alternate route can change runtime behavior.

### 7.4. CSRF, Sessions, and Client Types

Never advise "disabling CSRF to make testing easier". For apps using browser-submitted session cookies, CSRF is a critical defense for state-changing actions. For bearer-token APIs not automatically attached by browsers, the threat model differs. **CSRF configuration must follow the actual authentication mechanism and client type**, not whether a test POST returned 403.

When evaluating whether an endpoint requires login, start with **safe GETs** or purpose-built integration tests to avoid confusing CSRF blocks with authentication enforcement.

### 7.5. Object-Level Authorization Still Needs a Separate Layer

Even if /api/orders/{id} requires login, if the service calls findById(id) without checking owner or tenant, an authenticated user can read another user's order. Example service design:

~~~java
@GetMapping("/api/orders/{id}")
ResponseEntity<OrderDto> getOrder(
        @PathVariable UUID id,
        Authentication authentication) {
    String subject = authentication.getName();
    return orderService.findForOwner(id, subject)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
}
~~~

This snippet **assumes findForOwner properly verifies ownership in the service/repository layer**. Reviewers must inspect that implementation rather than trusting method names. However, this lesson prioritizes verifying **ANON is denied before reaching private functionality**.

## 8. Easy-to-Miss Places When Checking for Unauthenticated Functions

| Surface | Scenario | How to Check |
|---|---|---|
| REST controller | Route missing matcher, other methods have different policy | Compare method + path in source and runtime |
| GraphQL | HTTP POST to /graphql open while resolver holds private data | Check authorization per operation/field per policy, not just /graphql |
| WebSocket | Handshake or post-connection messages | Verify authentication at connect and authorization per message |
| File download | File/private object URL served via CDN | Check signed URLs, TTL, origin policy, and data permissions |
| Static export | Sensitive file copied into public static directory | Review archival pipelines and ANON responses |
| Legacy API version | /api/v1/export still deployed | Cross-check routes against active releases |
| Gateway rewrite | Public path differs from controller path | Verify public → backend mapping |
| Actuator/metrics | Operational endpoints expose internal info | Compare exposure to policy; minimal health may be public |
| Webhook | Callback lacks user session | Verify required signatures, replay protection, or machine auth |
| Admin dashboard | UI hides menu while API omits role check | Test direct ANON/MEMBER requests within scope |
| Async tasks | ANON triggers job via 202 | Observe synthetic job/test events rather than guessing from 202 |

An API absent from navigation menus still belongs to the **test surface** if present in source, OpenAPI, gateway, or contracts and approved for testing. Conversely, a route found in source but not yet deployed to staging must be marked **CANDIDATE/BLOCKED**, not treated as a runtime vulnerability.

## 9. OWASP ZAP: Setting Up a Truly Anonymous Scan

### 9.1. Contexts and Accounts

In ZAP, organize at least two separate flows:

1. **Anonymous:** use no provisioned user/session/token; check public pages and denial behavior on private functions.
2. **Authenticated control:** use a valid test account to confirm the same function works properly when authorized.

Multi-role environments can add MEMBER, ADMIN, and cross-tenant accounts, but **never mix identity traffic** when drawing ANON conclusions. ZAP includes contexts, users, authentication methods, session management, and logged-in/logged-out indicators; exact Automation Framework configuration depends on version and add-ons.

**Contexts must restrict host/path to approved scope.** Login flows may redirect to external identity providers; using an IdP for contract authentication does not authorize spidering or active scanning the IdP.

### 9.2. Steps to Configure Anonymous Checks

1. Create a context containing only approved schemes/hosts/base paths.
2. Use a dedicated browser profile or ZAP requests free of prior user sessions.
3. In History, inspect Cookie, Authorization, and any headers the proxy might auto-inject; **mask secret values in evidence**.
4. Send a request to an endpoint expected to require login, such as GET /api/me, confirming ANON denial.
5. Safely discover public resources; cross-reference OpenAPI to identify private routes unreached by spiders.
6. For in-scope private routes, run reviewed targeted checks; do not run indiscriminate active scans on POST/delete operations.
7. Inspect requests and **pre-redirect responses**; avoid counting a 200 login page as API data.
8. Use an authorized test account as a control, recording results separately per role.

### 9.3. Distinguishing Passive vs Active Scans

**Passive scan** analyzes captured traffic; it does not inject additional payloads like active scan, though a crawler/browser supplying traffic can still trigger real side effects. **Active scan** sends multiple input variants and can hit create/modify/delete functions, making it unsuitable for sensitive endpoints without dedicated test plans.

To check whether a function **requires login**, policy-matrix requests and clear controls usually suffice. Mass fuzzing, brute forcing, session hijacking, or repeated failed logins are unnecessary.

### 9.4. Read-Only CLI Probe (Approved Staging Only)

~~~bash
# Illustrative example: no Authorization header, no cookie jar.
curl --silent --show-error --include --max-time 10 \
  "https://app-staging.example.test/api/me"
~~~

By default this command omits `-L` so it does not follow redirects automatically. Still, inspect runner and proxy curl configs to ensure no credentials are injected automatically. Across systems, proper responses may be 401/302/403 rather than a single status code; compare against policy and body.

Never place real tokens or cookies in example commands, pipeline logs, or shell history. When running authenticated controls, inject secrets from CI secret management and redact all traces before sharing.

## 10. Verifying Whether the Function Actually Executed

### 10.1. What Counts as "Successful" Access?

For **GET /api/me**, success means returning identity details that policy requires protecting. For **POST /api/orders**, success may mean creating an order; HTTP 202 alone only states a task was accepted. For **DELETE**, success means data was removed—never test on real records.

Therefore, each case needs a **business success criterion**:

| Action | Required Observation | Insufficient Evidence |
|---|---|---|
| Read profile | Body contains private fixture data | Status 200 alone |
| Download private file | Synthetic file content belonging to test user | Content-Type header alone |
| Create order | New test record appears with proper owner/status | Response 202 alone |
| Update profile | Fixture change confirmed and rolled back | Status 204 alone |
| Call admin function | Test job/action executed per policy | /admin path merely responding |

When write testing is not authorized, keep the status **NOT_RUN or BLOCKED_SCOPE** for that check. Source reading and policy review remain valuable, but must never be relabeled as "DAST verified".

### 10.2. Caching Can Cause Data Exposure

A private API may be properly protected by the backend yet have its response mis-cached by a cache/CDN and served to ANON. When ANON receives 200 with private data, examine:

- Did the response come from origin or cache?
- Does the cache key differentiate user, session, Authorization, or tenant as needed?
- Are Cache-Control headers appropriate for sensitive data?
- Is the test data confirmed not to be a public sample?
- Did the ANON request carry a hidden cookie/SSO?

**Do not assert a backend authorizeHttpRequests bug alone** when evidence points to caching. Impact-wise, private data served to ANON remains an issue to resolve per policy.

### 10.3. Gateways and Alternate Paths

An API may be protected at the gateway while the backend service on another origin has different configuration. Do not scan unapproved backend addresses; instead ask the owner to verify ingress architecture and network controls. If another valid public path reaches the same handler, evaluate each origin/path separately per scope and policy.

## 11. SAST: Locating Areas Prone to Unintended Public Exposure

### 11.1. Syntactic Semgrep Rule to Locate permitAll Usage

Java rule example:

~~~yaml
rules:
  - id: spring-security-permit-all-review
    languages: [java]
    severity: INFO
    message: >-
      Cross-check permitAll rule against approved public route list.
      Inspect matcher, order, chain, and deployment profile.
    pattern: $AUTH.requestMatchers(...).permitAll()
~~~

**This is a syntactic review rule**, not a vulnerability confirmation rule. It may miss Spring Security expressions—especially lambda/DSL variants and different chaining styles; write fixtures, test, and tune for your actual Semgrep/Spring Security versions. Legitimately public routes are allowed to use permitAll.

Do not conclude:

> Because permitAll appears in code, the application has a vulnerability.

Verify **which matchers are opened**, whether private routes fall inside that pattern, whether the config is active in the target deployment, and whether another layer enforces controls.

### 11.2. CodeQL and Interprocedural Analysis

CodeQL can analyze routes, annotations, service calls, data flows from requests to sinks, or missing-control patterns depending on executed queries/security suites. Still, a SAST query **cannot independently prove runtime login/role conditions for every path**.

During code review, check:

- Which SecurityFilterChain applies to the request given securityMatcher and ordering?
- Which paths, HTTP methods, and conditions do request matchers specify?
- Is a permitAll rule overly broad, or scoped strictly to public routes?
- Is method security enabled and properly enforced on services?
- Do services/repositories enforce object permissions when querying private data?
- Are multiple deployment profiles configured differently?
- Does a gateway add or strip controls on the real public path?

**Semgrep/CodeQL narrow down what to review; DAST verifies runtime deployment behavior.** Zero SAST findings do not prove all private functions require login, especially if scanners missed routes or saw only login pages.

### 11.3. Connecting SAST and DAST Results

~~~text
SAST finds @GetMapping("/api/reports/export")
        +
SAST finds SecurityFilterChain with requestMatchers("/api/**").permitAll()
        |
        v
Form hypothesis: export may be open to ANON
        |
        v
Check deployed build, gateway, service guards, and policy matrix
        |
        v
Approved read-only / dedicated-fixture DAST
        |
        v
Verify if function executes; triage based on evidence
~~~

**Watch for version drift:** code analyzed at a newer commit than staging may contain undeployed routes; or staging may retain legacy routes removed on the current branch. Always tie evidence to the tested artifact's revision.

## 12. Unit/Integration Tests for Anonymous Access in Spring Boot

### 12.1. Writing Policy Regression Tests

For an API configured with **bearer JWT** expected to return 401 when anonymous, you can write a Spring Security integration test:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class AnonymousAccessTest {
    @Autowired MockMvc mvc;

    @Test
    void anonymousCannotReadPrivateProfile() throws Exception {
        mvc.perform(get("/api/me"))
           .andExpect(status().isUnauthorized());
    }

    @Test
    void anonymousCanReadPublicCatalog() throws Exception {
        mvc.perform(get("/public/products"))
           .andExpect(status().isOk());
    }

    @Test
    void memberWithTokenCanReadProfile() throws Exception {
        mvc.perform(get("/api/me").with(jwt().jwt(jwt ->
                 jwt.subject("test-member-a"))))
           .andExpect(status().isOk());
    }
}
~~~

These tests illustrate **test structure**. In real projects:

- Spring Security Test, JWT resource server dependencies, and full context configuration are required.
- Public tests require actual fixtures and routes; do not assume every project uses /public/products.
- When using Spring Security Test's `jwt()`, authentication in MockMvc is usually **simulated**. It does not prove JWT signatures, issuer/audience, or gateway verification in live deployments.
- If a session-based web app redirects to login, ANON tests must match policy (e.g., 3xx and Location), rather than rigidly asserting 401.
- Status 200 for a valid account does not verify contents belong to the test user; assert body and data access in dedicated tests.

**Test purpose:** provide fast regression checks for route login requirements. DAST complements this by verifying the running build with networking, reverse proxies, and real sessions/tokens.

### 12.2. Role Test Matrix for Admin APIs

Pseudocode example translating policy into tests:

~~~text
assert GET /api/admin/reports with ANON -> denied
assert GET /api/admin/reports with MEMBER_TEST -> denied
assert GET /api/admin/reports with ADMIN_TEST -> allowed
assert GET /api/me with ANON -> denied
assert GET /api/me with MEMBER_TEST -> own account
~~~

Here **denied** must be checked against contract-defined behavior, not merely "no exception thrown". If an API returns 200 with JSON {"error": "forbidden"}, inspect both code and body to flag contract non-compliance.

## 13. Common Causes of Misleading DAST Results

### 13.1. False Positives: Mistakenly Thinking ANON Executed the Function

| Observation | Why It Could Be Wrong | Verification Step |
|---|---|---|
| GET /private returns 200 | SPA shell or login HTML | Check Content-Type, body, and real router |
| API returns user profile despite "no login" | Client still holds SSO cookie/session | Check request headers and identity checkpoint |
| API returns 200 with identical data | Content is legitimately public | Cross-check policy and data classification |
| Crawler gets 200 after 302 | Followed redirect to /login | Record every redirect hop |
| API returns 202 | Job merely accepted, not guaranteed to execute | Inspect fixture job and permitted logs |
| Private response served from cache | Cache leak rather than handler auth issue | Check cache key/origin; still assess leak impact |

### 13.2. False Negatives: Mistakenly Thinking a Private Route Is Protected

| Observation | Possible Cause | Required Action |
|---|---|---|
| 401 at /api/me | Only one route is protected | Inventory methods/paths separately |
| 403 on POST | Could be CSRF/WAF | Verify blocking layer; do not assume authentication checked |
| 404 from gateway | Wrong host/base path | Verify deployment and route mapping |
| Spider misses export API | API has no HTML links | Inspect OpenAPI/source and probe within scope |
| 429 during high-volume scan | Rate limiting masks app behavior | Slow down and mark cases BLOCKED |
| Session drops mid-scan | Subsequent requests run in unintended context | Record drop time and separate results |

A finding unconfirmed due to missing permissions, missing routes, or lost environment **does not automatically become a SAST false positive**. In DAST, confidence must tie strictly to the actually tested endpoints, methods, and sessions.

## 14. Evidence-Based Triage and Reporting

### 14.1. Proposed Classification

| Status | Meaning |
|---|---|
| PASS | Test behavior matches policy with valid request/response evidence |
| FAIL | Behavior violates policy; requires finding or impact investigation |
| BLOCKED_AUTH | Could not execute test with intended identity |
| BLOCKED_SCOPE | Not authorized to test that action or host |
| BLOCKED_ENV | Environment/route/fixture unavailable |
| INCONCLUSIVE | Executed, but evidence insufficient (e.g., unclear cache/redirect/response) |
| NOT_RUN | Not executed in this cycle |

**Never fold BLOCKED/INCONCLUSIVE/NOT_RUN into PASS counts.** If a suite has 20 cases—12 PASS, 3 FAIL, 3 BLOCKED, and 2 NOT_RUN—the evaluable rate is (12 + 3) / 20 = **75%**, not 100%. Nor does this rate imply FAIL cases have been fixed.

### 14.2. Sample Finding Record

~~~yaml
finding_id: DAST-AUTHZ-EXAMPLE-001
service: checkout-staging
revision: "<COMMIT_SHA>"
environment: staging
method: GET
route_template: "/api/orders/{id}"
test_object: "ORD-A"
expected_policy: "Authentication required; owner only"
actual_identity: "ANON; no Authorization or session cookie"
observed:
  status: 200
  content_type: "application/json"
  body_summary: "Synthetic private order for test-member-a"
  redirect_chain: "none"
controls_checked:
  - "Browser cookie jar cleared"
  - "No proxy-added identity header"
  - "Response was not login HTML"
pending_checks:
  - "Confirm response origin/cache path"
  - "Confirm service owner policy"
classification: "NEEDS_SECURITY_REVIEW"
owner: team-orders
recommendation: "Enforce authentication and object permission at server"
~~~

This is an **illustrative template**, not an actual finding. Real reports must store secret-redacted traces without bearer tokens, Cookie, Set-Cookie, real user data, or sensitive files. Document unverified conditions rather than fabricating severity conclusions.

### 14.3. Minimum Evidence to Confirm an Unauthenticated Access Flaw

1. A **clear policy** stating the function must require authentication.
2. Request sent **without valid credentials**, or specific protection bypassed via an approved test path.
3. Server actually **returns private data or executes a protected action**—not just a 200 login page.
4. Returned data is a **private fixture**, confirmed outside public scope.
5. Deployment revision, route, method, host, status/body, timestamp, and evidence of the responding layer are recorded.

Once confirmed, evaluate **network reachability, service privileges, affected data, and mitigations** to determine severity. Never assign "critical" solely because you observed a 200.

## 15. Integrating SAST and DAST into CI/CD

### 15.1. Route-Change Workflow

~~~mermaid
flowchart TD
    A[Pull request adds/modifies endpoint] --> B[Semgrep/CodeQL SAST and SecurityFilterChain review]
    B --> C[Update route + method + policy manifest]
    C --> D[Unit/MockMvc tests for ANON and valid user]
    D --> E[Deploy staging, seed fixtures]
    E --> F[DAST ANON and role controls]
    F --> G[Compare response, session, cache, gateway]
    G --> H[Triage PASS/FAIL/BLOCKED]
    H --> I[Release gate and store evidence]
~~~

A strong pipeline enforces that **new routes declare an explicit access policy**. Never automatically open every new API publicly just to reduce failing tests. For private routes, enforce default authentication or denial, opening public access intentionally after review.

### 15.2. Release Inventory

~~~yaml
application: checkout
environment: staging
revision: "<COMMIT_SHA>"
origin: "https://app-staging.example.test"
routes:
  - method: GET
    path: "/public/products"
    policy: PUBLIC
    anonymous_expected: ALLOWED
  - method: GET
    path: "/api/me"
    policy: LOGIN_REQUIRED
    anonymous_expected: DENIED
  - method: GET
    path: "/api/orders/{id}"
    policy: LOGIN_AND_OBJECT_ACCESS
    anonymous_expected: DENIED
  - method: GET
    path: "/api/admin/reports"
    policy: ADMIN_ONLY
    anonymous_expected: DENIED
excluded_operations:
  - "Real payments"
  - "Delete production records"
report:
  include_auth_state: true
  include_coverage_per_method: true
~~~

This is an **illustrative policy manifest**, not YAML directly executable by ZAP Automation Framework. Depending on ZAP version and CI system, map policies to concrete jobs, contexts, users, authentication, and assertions.

### 15.3. Measuring Coverage Accurately

You can define:

~~~text
Anonymous access coverage =
  in-scope (endpoint + method) cases with valid ANON evidence
  / total approved ANON cases

Authorization matrix coverage =
  validly executed (endpoint + method + role + object) cases
  / total cases in approved authorization matrix
~~~

These two metrics **are not identical**. A GET route tested as ANON without comparing MEMBER_A/B lacks full object-authorization coverage. If 10/15 ANON cases return valid responses, 3 hit 429, and 2 were not run, **ANON test coverage is 10/15**, not 15/15. Zero alerts with 5 untested cases does not prove all routes are secure.

### 15.4. Stop Criteria and Impact Constraints

Test only in-scope hosts, endpoints, roles, and methods. If the gateway returns 429, respect Retry-After and throttle; if sessions drop, pause authenticated tests; if a write action could mutate real data, test only with approved fixtures or integration tests. Never run bulk path brute-forcing or out-of-scope privilege escalation to pad coverage numbers.

## 16. Lab Exercise: Is a Function Open to ANON?

**Context:** A staging reporting app exposes GET /public/reports-summary, GET /api/me, GET /api/reports/{id}, POST /api/reports/export, and GET /api/admin/audit. The team has accounts MEMBER_A, MEMBER_B, ADMIN_T1 and synthetic report REPORT-A owned by MEMBER_A. Only GET is permitted directly; POST requires isolated integration testing.

### Task A — Build Policy by Method and Role

Create a table with ANON, MEMBER_A, MEMBER_B, and ADMIN_T1 for each route. Mark public, login required, admin-only, object-specific; list business assumptions requiring service-owner confirmation before testing.

### Task B — Evaluate Four Responses

~~~text
T1 ANON GET /api/me -> 302 /login -> 200 text/html
T2 ANON GET /public/reports-summary -> 200 application/json
T3 ANON GET /api/reports/REPORT-A -> 200 application/json with reportId=REPORT-A
T4 ANON GET /api/admin/audit -> 403 text/html from WAF
~~~

Classify each case: what can be concluded, what requires verification, and which case **is insufficient to prove the function is properly protected**?

### Task C — Verify Truly Anonymous Requests

Design a checklist covering Cookie, Authorization, API key, SSO, proxy identity headers, and caching. If a browser is not logged into the app yet holds a valid SSO cookie, is the ANON test valid? Propose how to re-run using an isolated profile.

### Task D — Root Cause Analysis in Spring

~~~java
@Bean
SecurityFilterChain filters(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
        .requestMatchers("/public/**").permitAll()
        .requestMatchers("/api/reports/**").permitAll()
        .requestMatchers("/api/**").authenticated()
        .anyRequest().denyAll());
    return http.build();
}
~~~

Identify which configuration rule may inadvertently expose REPORT-A. Why must you still inspect other chains, gateways, service checks, and the deployed build before confirming a runtime flaw? Propose a better route rule.

### Task E — Regression Tests and Coverage

Propose at least two ANON cases, two valid-login cases, and one cross-role/object case. Given 24 total cases—15 PASS, 3 FAIL, 4 BLOCKED_SCOPE, and 2 NOT_RUN—compute the percentage of cases with valid evidence and explain why unexecuted cases cannot count as PASS.

### Solution Hints

1. **A:** /public/reports-summary is public per contract; /api/me requires login; /api/reports/{id} requires login + report permission; /api/admin/audit is ADMIN only; POST export has permission conditions and impact limits.
2. **B:** T1 does not prove /api/me succeeded; 200 belongs to /login. T2 may match policy. T3 is a bypass candidate if REPORT-A is truly private, the request was ANON, and the response did not come from cache/SSO. T4 WAF blocked it, which does not prove backend authorization; verify in an approved environment.
3. **C:** With a valid SSO cookie, the request is not truly ANON; use an isolated profile/cookie jar and confirm zero credentials sent.
4. **D:** matcher `/api/reports/**.permitAll()` may be too broad. Require authentication for `/api/reports/**` and enforce owner checks in the service. Inspect security chains, gateway, profiles, and execution paths.
5. **E:** Evaluable cases = 15 + 3 = 18; rate **18/24 = 75%**. The six BLOCKED/NOT_RUN cases must be assigned for follow-up and do not prove security.

**Completion criteria:** Clearly distinguish **legitimate public**, **ANON denied**, **ANON executing private function**, and **insufficient evidence**; never mistake a 200 login page for API data; write authorization tests with synthetic data and compute coverage accurately.

## 17. Unauthenticated Access Testing Checklist

- [ ] Public/private policy defined for each route + HTTP method.
- [ ] Host, environment, revision, accounts, and synthetic data confirmed.
- [ ] ANON requests contain no session cookies, Authorization headers, or hidden credentials.
- [ ] Checked for SSO/gateway auto-injected identity and mis-cached responses.
- [ ] Inspected redirect chains, Content-Type, body, response origin, and final URL.
- [ ] No conclusions drawn from an isolated 200, 302, 401, 403, or 404 status code.
- [ ] Compared against authorized account controls where needed.
- [ ] Login checks kept separate from role authorization and object authorization.
- [ ] Non-GET HTTP methods and UI-hidden functions evaluated.
- [ ] No unapproved create/modify/delete operations attempted out of scope.
- [ ] SecurityFilterChain, matcher order, profiles, and gateway reconciled with live build.
- [ ] Service/repository checks inspected rather than reading only controller annotations.
- [ ] Sanitized requests/responses, identity conditions, and source policies archived.
- [ ] PASS/FAIL/BLOCKED/INCONCLUSIVE/NOT_RUN classified strictly by evidence.
- [ ] Unit/integration and DAST regression tests exist for critical private routes.
- [ ] Owners assigned for untested routes and discrepancies between source/spec/runtime.

## Summary

**Testing unauthenticated function access** is not merely opening a URL and checking the status code. It requires a **clear authorization policy**, a genuinely credential-free request, proof of whether the protected function executed or was denied, and comparison against properly role-scoped test accounts. A 200 login page, gateway 403, route 404, or cached response can skew conclusions if you inspect only status codes. OWASP ZAP captures requests/responses to verify runtime behavior, while Semgrep/CodeQL and Spring Security reviews uncover matcher configurations, data sources, and control layers. In CI/CD, maintain an **endpoint + method + identity + object** matrix, isolate BLOCKED/INCONCLUSIVE cases, and never treat "0 alerts" as proof of security for untested functions.

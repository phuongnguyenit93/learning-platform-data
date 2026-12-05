# Building Regression Tests for Tokens, Headers, Cookies, and Login Journeys

In the **Upgrades and Compatibility** chapter of **SPRING_SECURITY_HTTP_PROTECTION**, a version change in Spring Security, Spring Boot, browsers, or proxy configuration can leave an application building cleanly while silently losing part of its HTTP protection. For example, users can log in yet the CSRF token is omitted on the next request; CSP is overwritten by a gateway; session cookies lose the `Secure` attribute; or logout clears only the UI while the server-side session stays active.

This lesson explains how to design a **repeatable security regression test suite** covering tokens, HTTP response headers, cookies, and full authentication journeys. It applies to both Spring MVC/Servlet and Spring WebFlux/Reactive—spanning CSRF, CORS, CSP, HSTS, the HTTP firewall, sessions, and interactions with CDNs, reverse proxies, and API gateways. The goal is catching **behavioral shifts that break defenses or functionality** before an upgrade reaches production.

After this lesson, learners will be able to:

1. Build a test matrix tracing protected assets, risks, and control points to expected outcomes and observable evidence.
2. Separate token tests into CSRF, session ID, OAuth2/OIDC `state`/`nonce`/PKCE, access/refresh tokens, and remember-me per design.
3. Measure security headers and cookie attributes in both the application and real browsers, understanding differences across HTTP-only, same-origin, same-site, and cross-site contexts.
4. Use `MockMvc`, `WebTestClient`, and browser automation to test login, logout, auth failures, session rotation, rejected requests, and proxied paths.
5. Define pass criteria, manage test data safely, triage failures, and establish a repeatable pre-/post-upgrade test workflow.

## 1. Why Is Functional Login Testing Alone Not Enough?

Suppose an admin app upgrades Spring Security and moves TLS termination to a gateway. QA checks that `POST /login` returns `302` and the home page loads, then marks the upgrade passed. Yet these bugs can still slip through:

- `POST /transfer` without a CSRF token succeeds because new matcher config excluded the wrong path.
- The `JSESSIONID` cookie loses `Secure` or `SameSite` at the gateway while MockMvc tests bypass the gateway.
- `Strict-Transport-Security` vanishes on the public URL because the backend fails to see proxied requests as HTTPS.
- CORS returns two `Access-Control-Allow-Origin` headers; the backend sees HTTP 200 while browsers reject the response.
- User A's `/api/me` response is cached by the CDN and served to User B.
- Logout redirects the browser while the old session still accesses protected APIs.
- Valid OAuth2 callbacks fail due to wrong `state` cookie attributes, or forged `state` callbacks slip past validation.
- The frontend sends an expired access token yet receives stale data from gateway caching or misrouted auth.

These bugs occur across **multiple boundaries**. Tests must observe state before, during, and after the authentication journey rather than checking only a single endpoint's status code.

~~~mermaid
flowchart LR
    A["Library / config upgrade"] --> B["Unit + component tests"]
    B --> C["MockMvc / WebTestClient"]
    C --> D["Deploy behind gateway and HTTPS"]
    D --> E["Browser E2E"]
    E --> F["Check logs, metrics, evidence"]
    F --> G{"Meets security contract?"}
    G -->|Yes| H["Controlled rollout"]
    G -->|No| I["Fix the right layer and re-run"]
    I --> B
~~~

## 2. Start with a Testable Security Contract

A **security contract** defines what the application must allow, what it must reject, and which signals it must emit. Before upgrading, record expected behavior on the current version, separating intended policy from pre-existing bugs.

Example for an app using form login and session cookies:

| ID | Asset / rule | Scenario | Expected outcome | Evidence |
|---|---|---|---|---|
| AUTH-01 | Protected page | Anonymous calls `GET /account` | Redirected to login or receives `401` per client type | Status, `Location`, no private data |
| AUTH-02 | Form login | Log in with valid test account | Creates authenticated context and redirects properly | Auth state, cookie, URL |
| AUTH-03 | Wrong password | Submit invalid password | No authenticated session created; error leaks no secrets | Status/redirect, API remains inaccessible |
| CSRF-01 | State-changing request | `POST /profile` missing CSRF token | Rejected per policy | Typically `403`; no side effects |
| CSRF-02 | Forged token | `POST /profile` with invalid CSRF token | Rejected, data unchanged | Status and before/after data |
| CSRF-03 | Valid token | Authorized user sends POST with valid token | Processed only when authorization also passes | Status, legitimate data update |
| SESS-01 | Session fixation | Login after establishing an anonymous session | Session ID rotated per policy | Compare IDs before/after; old session grants no access |
| SESS-02 | Logout | Logout with valid CSRF | Context/session cleared or invalidated; old tokens revoked per design | Subsequent request lacks access |
| HDR-01 | Cache prevention | Response containing private data | `Cache-Control: no-store` or equivalent safe policy | Public URL header, CDN cache status |
| HDR-02 | HSTS | Public HTTPS response | Approved HSTS policy present | Final HTTPS header |
| HDR-03 | Sniffing prevention | HTTP response through filter chain | `X-Content-Type-Options: nosniff` | Response header |
| COOKIE-01 | Session cookie | Browser receives session cookie | `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path` match contract | `Set-Cookie` and browser cookie jar |
| CORS-01 | Preflight | Allowed origin calls API | Valid CORS headers; no cookies required on `OPTIONS` | HTTP response and browser execution |
| CORS-02 | Unknown origin | Disallowed origin | Browser gets no read permission | Headers and browser result |
| FW-01 | HTTP firewall | Unusual path encoding | Blocked or handled consistently without rule bypass | Status, rejection log, no side effects |

The matrix **must match the architecture**. For a stateless bearer-token-only API, do not blindly enforce “every POST needs a CSRF token” when browsers never auto-attach credentials and CSRF is addressed differently. For OIDC apps, add `state`, PKCE, `nonce`, IdP sessions, and federated logout. For SAML apps, swap OIDC tests for RelayState, assertions, ACS, and SAML logout.

### 2.1. Pick Tests by Risk Instead of Counting Test Lines

To include a case in the regression suite, document at minimum:

~~~yaml
id: CSRF-02
risk: "State-changing operation succeeds with forged CSRF token"
precondition: "Test user holds a valid authenticated session"
request: "POST /api/profile with invalid CSRF token"
expected: "Rejected and profile remains unchanged"
levels: ["MockMvc or WebTestClient", "browser smoke"]
evidence: ["HTTP status", "post-request data", "trace ID"]
owner: "Backend/security team"
~~~

This is an **illustrative test case template**, not a module metadata file. Expected outcomes must be specific enough that any failure clearly shows whether it is a **regression or an intentional policy change**.

## 3. Building a Token Matrix: Many Tokens, Many Lifecycles

The word `token` has multiple meanings. An authentication journey may involve several kinds simultaneously:

| Token or identifier | Source and role | Critical tests |
|---|---|---|
| **CSRF token** | Binds unsafe requests to CSRF protection | Missing, invalid, valid; post-login/logout; cookie/header/body handling |
| **Session ID** | Cookie referencing server-side auth session | Rotation on login; session timeout; logout; old session invalidated |
| **Access token** | Grants API access per scope/claims | Signature, issuer, audience, expiry, scope, malformed tokens; no leaks |
| **Refresh token** | Reissues access tokens per auth server policy | Rotation/reuse detection if supported; revocation on logout; expiry |
| **OAuth2 `state`** | Binds callbacks to prior authorization initiation | Missing, invalid, replayed, multi-tab; never accept arbitrary callbacks |
| **PKCE code verifier/challenge** | Binds authorization code to initiating client | Valid/invalid verifier, expired/reused code; test at auth server when in scope |
| **OIDC `nonce`** | Binds ID token to auth request against replay per OIDC spec | Matching vs. mismatched nonce; valid ID token claims |
| **Remember-me token** | Maintains login longer than normal sessions | Restores exact permissions; cleared/revoked on logout; lifetime controls |
| **Email-verification / password-reset token** | Authorizes one-time time-limited actions | Expiry, reuse, wrong token, wrong user, session invalidation on reset if required |

Never invent tests for token types **that do not exist** in the app. First map issuance, storage, verification, and lifecycle for each token, then target high-risk state transitions.

### 3.1. CSRF Flow in a Session/Cookie App

Example app with session authentication:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant S as Spring Security
    B->>S: GET /form
    S-->>B: Page + CSRF token per config
    B->>S: POST /profile + session cookie + CSRF token
    S->>S: Check session, CSRF, and permissions
    alt Valid token, authorized user
        S-->>B: 200 or redirect + updated data
    else Missing/invalid token or unauthorized user
        S-->>B: 403 or configured error response
    end
~~~

Variations to test:

- **Missing token:** unsafe request is rejected with no state mutation.
- **Wrong token:** submit a value differing from the active session token; rejected.
- **Valid token while anonymous:** still denied access to authenticated resources.
- **Valid token lacking role:** still blocked by authorization/method security.
- **After login/logout:** old tokens may be cleared/rotated per Spring Security and `CsrfTokenRepository` config; clients must obtain the fresh token. Never hard-code an assumption that “tokens always rotate on every request”.
- **SPA:** when using `XSRF-TOKEN` cookies and `X-XSRF-TOKEN` headers, test cookie/header names, request handler mode, timely token exposure, and any masking. Recent Spring Security updates around deferred tokens and BREACH masking require explicit SPA integration.

**Boundary:** cookie `SameSite` helps mitigate CSRF yet **does not replace** CSRF tokens where the app's threat model demands them; CORS is not CSRF protection either.

### 3.2. JWT and Refresh Tokens

Example negative test table for a Bearer JWT resource server:

| Test | Input | Expectation |
|---|---|---|
| JWT-01 | Missing `Authorization` | `401` or unauthenticated error per contract; returns no data |
| JWT-02 | `Bearer` token altered by one byte | Rejected; invalid signature never accepted |
| JWT-03 | Token past `exp` | Rejected respecting configured clock skew |
| JWT-04 | Wrong `iss`/`aud` | Rejected **when** resource server declares matching issuer/audience policies |
| JWT-05 | Valid token missing required scope | Rejected by authorization; typically `403` |
| JWT-06 | Valid token with required scope | Accesses authorized resources only |
| REF-01 | Old refresh token after rotation | Rejected if system enforces refresh token rotation |
| REF-02 | Refresh token revoked after logout | Issues no new access token |
| REF-03 | Replay of already-used refresh token | Detected and triggers configured reuse-handling policy |
| REF-04 | Newly refreshed access token | New token matches issuer, audience, TTL, scope, user, and client |

An issued access JWT may remain valid until `exp` if the system **has no early revocation mechanism**; never write tests expecting immediate rejection post-logout unless the architecture implements denylisting, introspection, short TTLs, or equivalent controls. Distinguish **browser logout**, **refresh token revocation**, **IdP end-session**, and **access token invalidation on resource servers**.

For expiry tests, prefer fake clocks or short-lived test issuers rather than long sleep waits. Keep test tokens, key pairs, and accounts completely isolated from production.

## 4. Regression Matrix for Security Headers

Spring Security provides default response headers, yet measuring only at the origin misses CDN/proxy/gateway edits, additions, or removals. Browsers act on the **final response**.

| Header | Conditions to test | Core expectation | Post-upgrade risk |
|---|---|---|---|
| `Cache-Control` | Personal HTML/APIs, login, logout, errors with private data | `no-store` or safe policy; CDN bypass | User A receives User B's data via shared cache |
| `Pragma` / `Expires` | Environments with legacy clients/caches | Aligns with cache policy | Proxy overrides app directives |
| `Strict-Transport-Security` | Public HTTPS URLs, HTTP redirects, proxy TLS termination | HSTS over HTTPS per policy; never assume on HTTP | Backend misses secure flag or edge strips header |
| `Content-Security-Policy` | HTML, iframes, JavaScript, CDNs, nonces/hashes | Consistent policy allowing valid assets and blocking violating scripts | Duplicate/overwritten CSP; cached nonces |
| `Content-Security-Policy-Report-Only` | CSP rollout phase | Collects reports without blocking | Confusing Report-Only with enforcement |
| `X-Content-Type-Options` | Scripts, styles, JSON, and other responses | `nosniff` if part of contract | Uncontrolled MIME sniffing |
| `X-Frame-Options` / `frame-ancestors` | Sensitive pages, authorized embeds | Clickjacking defense per requirements; valid iframes work | Gateway injects `DENY` when app needs embedding |
| `Referrer-Policy` | Cross-origin redirects, URLs with sensitive paths | Leaks no data beyond policy | Edge policy changes |
| `Clear-Site-Data` | Logout over HTTPS per browser support | Emitted intentionally; storage/cookies wiped per design | Wipes unintended data or targets wrong origin |
| `X-XSS-Protection` | Upgrades from legacy configs | Usually `0` per modern Spring Security defaults | Outdated scanner demands `1; mode=block` |

**Typical Spring Security defaults** may include:

~~~http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
X-XSS-Protection: 0
~~~

On requests recognized as HTTPS, Spring Security also emits HSTS by default. **There is no default CSP suitable for all apps**; projects must define their own CSP policies.

### 4.1. Checking Headers at Three Measurement Points

1. **Application test:** MockMvc/`WebTestClient` confirms the filter chain emits expected headers.
2. **Origin integration:** hit the app/test ingress directly to observe headers after container and framework processing.
3. **Public browser URL:** traverse TLS, CDN, proxy, and gateway; inspect actual headers, cookie jar, and CSP enforcement.

A `200` response missing expected headers can still be a regression. Conversely, merely asserting the string `Content-Security-Policy` exists does not prove violating scripts are actually blocked by browsers.

### 4.2. HSTS Behind a Reverse Proxy

When TLS terminates at a proxy, Spring may receive internal HTTP. The HSTS writer must recognize the request as secure when Spring owns the policy. Post-upgrade tests should verify:

- Public URL is HTTPS; redirects never point to `http://internal-host:8080`.
- `Strict-Transport-Security` appears on public HTTPS responses per policy.
- `Forwarded`/`X-Forwarded-Proto` are trusted only from trusted proxies and sanitized.
- `includeSubDomains`/`preload` are never enabled blindly beyond audited subdomains.

Never emit HSTS on plain HTTP responses expecting browsers to remember it.

### 4.3. Nonce-Based CSP and Caching

When policies use nonces, each HTML response needs a fresh nonce matching permitted scripts. Tests must never assert **one fixed hardcoded nonce**. Instead verify:

- Header directives and nonce syntax are valid.
- Valid scripts carry the nonce matching **that exact response's** header.
- Two independent responses never reuse nonces when per-response randomness is required.
- Shared CDN caches never serve one user's HTML/nonce to another user.
- Browsers block violating inline scripts and report violations as expected.

## 5. Cookie Matrix: Attribute Pairs Must Be Observed in Browsers

Example session cookie restricted to its exact host:

~~~http
Set-Cookie: __Host-session=example-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Name and value are illustrative; never record real session IDs in docs or logs.

| Attribute | Test | Compatibility notes |
|---|---|---|
| `Secure` | Auth cookie sent only over HTTPS by browser | `localhost` is exempted in some browsers; test production on real HTTPS |
| `HttpOnly` | Frontend scripts cannot read cookie; browser still attaches it to matching requests | `document.cookie` **cannot test `HttpOnly` directly**; use browser cookie APIs/DevTools |
| `SameSite=Strict` | Cookie omitted across many cross-site navigations/requests | Can break redirects/SSO and login flows |
| `SameSite=Lax` | Cookie sent on top-level safe navigations; omitted on cross-site POSTs | Browsers may default to Lax; test target versions |
| `SameSite=None` | Cookie sent on cross-site requests per policy | Requires `Secure`; browsers may still block third-party cookies |
| `Domain` | Host-only cookies stay off subdomains; `Domain` cookies share across permitted scope | `Domain=example.com` affects `app.example.com`, `shop.example.com` |
| `Path` | Cookie sent only on matching paths | `Path` is not a security boundary replacing authorization |
| `Max-Age`/`Expires` | Expiry and deletion work properly; `Max-Age` takes precedence if both exist | Browser/server clocks may drift; use controlled time tests |
| `__Host-` prefix | `Secure`, `Path=/`, no `Domain` | Supporting browsers reject cookies violating prefix rules |
| `Partitioned` (if used) | Cookie partitioned by top-level site per design | Requires `Secure`; browser support varies |

**Distinguish key concepts:**

- **Origin** is `scheme + host + port`; `https://app.example.com` and `https://api.example.com` are different origins.
- **Site** for `SameSite` uses scheme and registered domain (schemeful same-site); two subdomains under `example.com` can be same-site yet still **cross-origin**.
- **Cross-origin requests** may require CORS even when same-site; conversely, `SameSite` governs when cookies are attached.
- `credentials: 'include'` in Fetch and `Access-Control-Allow-Credentials: true` govern credentialed CORS requests; neither overrides browser third-party cookie blocking.

Cookie tests **must not assert only the `Set-Cookie` string**. Browsers can drop cookies due to invalid `Domain`/`Secure`/`SameSite` or third-party blocks even when the header appears. On cross-origin Fetch, frontend JS also **cannot read `Set-Cookie` directly** via `response.headers.get("set-cookie")`.

## 6. Scripting Stateful Login Journeys

### 6.1. Form Login with Servlet Sessions

~~~mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> LoginForm: GET /login
    LoginForm --> Authenticated: POST /login + CSRF + valid password
    LoginForm --> LoginForm: Wrong password / locked account
    Authenticated --> Authorized: Access permitted resource
    Authenticated --> Forbidden: Missing permissions
    Authenticated --> LoggedOut: POST /logout + CSRF
    Authenticated --> Expired: Idle/absolute timeout
    LoggedOut --> LoginForm: Access protected resource
    Expired --> LoginForm: Access protected resource
~~~

Each state transition must verify **server state, browser cookies, and access control on the follow-up request**.

| Transition | Positive scenario | Negative scenario |
|---|---|---|
| Anonymous → Login | Form carries configured CSRF; valid public redirect | Redirect loop, missing form token, wrong login cookie |
| Login → Authenticated | Valid username/password, session ID rotation | Wrong password grants access; pre-login session ID retained |
| Authenticated → Authorized | Matching role, resource-level permission | User A reads User B's private resource |
| Authenticated → Logout | Session destroyed, security context cleared, browser returns to login | Logout clears UI only while old session still works |
| Authenticated → Timeout | Token/session expires, browser prompted to re-authenticate | Backend continues accepting expired session |
| New session → Multi-tab | Two tabs observe synchronized state per design | Old tab succeeds after logout in another tab |
| Login → Privilege elevation | Session rotated/scoped properly | Stale privileges remain in session or wrong token scope |

**Session fixation protection:** in modern Servlet containers, Spring Security typically rotates the session ID upon successful authentication. Tests must establish a pre-login session and assert the ID changes per contract; if the app is stateless, never mechanically force `JSESSIONID` tests.

### 6.2. OAuth2 Login / OIDC

For OIDC, test the entire flow:

1. Initiate login at the app; verify redirect to the IdP and valid parameters (`client_id`, `redirect_uri`, `response_type`, `scope`, `state`, PKCE if used).
2. Test IdP authenticates user and redirects callback with valid `code` and `state`.
3. Spring Security verifies saved request state, executes token exchange, validates ID token (`iss`, `aud`, `exp`, `nonce` if used), and builds session/context.
4. User accesses protected resources with accurate roles and account mapping.
5. Test callbacks with wrong/missing `state`, reused `code`, wrong `nonce`, or wrong issuer/audience—**never create an authenticated session**.
6. Logout: distinguish app logout from IdP session logout when RP-initiated logout is required; redirects/callbacks must use the external HTTPS host.

Never use production authorization codes or tokens in CI suites. Test IdPs or mock authorization servers let you control clocks, claims, timeouts, and failures cleanly.

### 6.3. SPA + API, Refresh Tokens, and Multiple Tabs

If the frontend lives at `https://app.example.com` and the API at `https://api.example.com`:

- Test **`OPTIONS` preflight** for requests with non-simple headers; preflight must run before authentication without requiring login cookies.
- Test real requests with exact credentials; valid CORS **never replaces authorization or CSRF**.
- When access tokens expire, frontend refreshes or redirects to login per design without infinite refresh loops.
- Concurrent `401` responses must be coordinated when using refresh token rotation so replaying a rotated refresh token does not lock out the session.
- After logout in one tab, other tabs must fail to call APIs with the invalidated session even if their UI has not navigated yet.
- `Clear-Site-Data: "storage"` affects only the response's origin where supported by browsers; API responses do not automatically wipe a cross-origin frontend's `localStorage`.
- With OAuth2/OIDC, cross-site callbacks may need cookie `SameSite` settings aligned with **navigation types and HTTP methods**; never blindly set `SameSite=None` on every cookie.

## 7. Designing a Multi-Layer Test Architecture

| Layer | Example tools | Best suited to test | Cannot prove at this layer |
|---|---|---|---|
| Unit/contract | JUnit, AssertJ, fake clocks, test token verifiers | JWT parsing, claim validation, permission rules, cookie config encoding | Whether browsers send cookies or CDNs alter headers |
| Security filter integration | `MockMvc` + `spring-security-test` (Servlet) | CSRF, login/logout, filter chains, auth/authz, headers | Browser cookie jar/`SameSite`, edge TLS, CDN caches |
| Reactive filter integration | `WebTestClient` + `spring-security-test` (WebFlux) | Reactive CSRF, authentication, authorization, headers | Browser enforcement, reverse proxies |
| Service integration | Testcontainers / test IdP, mock repos/session stores | Refresh token rotation, session persistence, multi-node behavior | CDN caches and real browsers unless routed through edge |
| Browser E2E | Playwright/Selenium over HTTPS | Accepted cookie attributes, redirects, login journeys, CORS, CSP, multi-tab | Internal IdP tokens without test server observability |
| Pre-production smoke | Public URL through CDN/gateway, browser + HTTP client | HSTS, CORS, cache bypass, host/forwarded handling, end-to-end logout | Cannot replace exhaustive role/rule tests in source |

Favor many fast filter/contract tests, targeted browser tests covering key journeys, and smoke tests through ingress. Avoid pushing every edge permutation into slow E2E suites; conversely, never skip E2E just because MockMvc is green.

## 8. Servlet Testing Examples with MockMvc

### 8.1. Testing Valid, Missing, and Forged CSRF

This snippet uses Spring Boot 3.x and Spring Security 6.x with `spring-security-test`; Spring Security 7.x keeps similar test concepts, though Spring Boot auto-configuration packages may vary by version. The example **assumes** an endpoint `POST /api/profile` requiring authentication + CSRF that returns 2xx when valid.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletCsrfRegressionTest {

    @Autowired MockMvc mvc;

    @Test
    void missingCsrfIsForbidden() throws Exception {
        mvc.perform(post("/api/profile").with(user("alice")))
            .andExpect(status().isForbidden());
    }

    @Test
    void invalidCsrfIsForbidden() throws Exception {
        mvc.perform(post("/api/profile")
                .with(user("alice"))
                .with(csrf().useInvalidToken()))
            .andExpect(status().isForbidden());
    }

    @Test
    void validCsrfPassesSecurityLayer() throws Exception {
        mvc.perform(post("/api/profile")
                .with(user("alice"))
                .with(csrf()))
            .andExpect(status().is2xxSuccessful());
    }
}
~~~

Assertions reflect a test endpoint **returning `2xx` on valid requests**. If your API returns `204`, `302`, expects JSON bodies, or requires specific authorities, match the real contract. Always assert **no data changed** after rejected requests; asserting `403` alone is insufficient if a bug still mutates state.

When clients send CSRF tokens via HTTP header:

~~~java
mvc.perform(post("/api/profile")
        .with(user("alice"))
        .with(csrf().asHeader()))
    .andExpect(status().is2xxSuccessful());
~~~

### 8.2. Testing Form Login and Authentication State

`spring-security-test` provides `formLogin()`, building login requests with a valid CSRF token:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestBuilders.formLogin;
import static org.springframework.security.test.web.servlet.response
    .SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.security.test.web.servlet.response
    .SecurityMockMvcResultMatchers.unauthenticated;

@Test
void validCredentialsAuthenticate() throws Exception {
    mvc.perform(formLogin().user("alice").password("test-secret"))
        .andExpect(authenticated().withUsername("alice"));
}

@Test
void invalidCredentialsDoNotAuthenticate() throws Exception {
    mvc.perform(formLogin().user("alice").password("invalid-secret"))
        .andExpect(unauthenticated());
}
~~~

For these tests to run, the test environment needs user `alice` with matching test password and form login enabled. Never use real accounts or production passwords. A `302` alone does not prove authentication succeeded, since failed logins commonly redirect too.

### 8.3. Checking Security Headers with Simulated HTTPS

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

@Test
void secureResponseKeepsRequiredHeaders() throws Exception {
    mvc.perform(get("/login").secure(true))
        .andExpect(header().string("X-Content-Type-Options", "nosniff"))
        .andExpect(header().exists("Strict-Transport-Security"))
        .andExpect(header().string("X-XSS-Protection", "0"));
}
~~~

These assertions assume **matching defaults** and HTTPS requests flowing through the Spring Security filter chain. If the app intentionally customizes HSTS, `X-XSS-Protection`, or CSP, assert the **approved policy** rather than forcing one template across every project. `.secure(true)` checks that the app sees HTTPS; **it does not replace** testing HSTS on public URLs behind a proxy.

### 8.4. Testing Sessions After Logout

Logout journeys must verify both before and after using the **same cookie/session** from a real test login. Conceptual skeleton:

~~~java
// Pseudocode illustrating steps; implement using the session from
// a valid login MvcResult and subsequent requests sharing that HttpSession.
MvcResult loggedIn = mvc.perform(formLogin()
        .user("alice").password("test-secret"))
    .andExpect(authenticated())
    .andReturn();

// Obtain the real session created by the test login request.
MockHttpSession session =
    (MockHttpSession) loggedIn.getRequest().getSession(false);

// Send POST /logout with that session and a valid CSRF token.
mvc.perform(post("/logout").session(session).with(csrf()))
    .andExpect(status().is3xxRedirection());

// Call a protected resource using the old session after logout.
// It must no longer be treated as an authenticated user.
~~~

This snippet is an **illustrative outline**; add imports and assert post-logout responses per your entry point (`302` or `401`), adjusting if sessions/cookies are stored differently. Skip this pattern if stateless login creates no session. To test session fixation, create a session prior to login and assert the ID changes or fires session-ID change events in a configured Servlet environment.

## 9. Reactive/WebFlux Testing Examples with `WebTestClient`

Reactive uses `WebTestClient` and different test configurers from Servlet. Bind a client to `ApplicationContext` with `springSecurity()`, or use an appropriately configured test context.

Assume a WebFlux project with `POST /api/profile`, CSRF enabled, and user `alice` authorized. The example below binds `WebTestClient` directly to `ApplicationContext`, applying `springSecurity()` so test configurers apply to the filter chain:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class ReactiveCsrfRegressionTest {

    @Autowired ApplicationContext context;
    WebTestClient securityClient;

    @BeforeEach
    void setup() {
        securityClient = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void missingCsrfIsRejected() {
        securityClient.mutateWith(mockUser("alice"))
            .post().uri("/api/profile")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void validCsrfPassesFilter() {
        securityClient.mutateWith(mockUser("alice"))
            .mutateWith(csrf())
            .post().uri("/api/profile")
            .exchange()
            .expectStatus().is2xxSuccessful();
    }
}
~~~

**Pick the right binding mode:** `mockUser` and `csrf` mock security context/tokens when `WebTestClient` binds to the application context. When testing over real HTTP sockets on `RANDOM_PORT`, use **real** test logins/tokens/cookies rather than expecting `mockUser()` to cross the network. In projects containing both Servlet and Reactive dependencies, confirm the test context boots WebFlux. Reactive test configurers also differ from MockMvc's `with(csrf())`.

For simple header assertions, `WebTestClient` can check:

~~~java
securityClient.get().uri("/login")
    .exchange()
    .expectHeader().valueEquals("X-Content-Type-Options", "nosniff");
~~~

Likewise, with multiple filter chains, test every matching route rather than observing only the default chain.

## 10. Testing CORS Preflight and Cross-Origin Browsers

CORS is a frequent source of regressions when upgrading Spring Security or modifying gateways. Browser preflight **omits session cookies sent on actual requests**, so CORS must run before authentication in Spring Security CORS setups.

Test request:

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

Example permitted response:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: content-type,x-csrf-token
Access-Control-Allow-Credentials: true
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

Status may be `200` or `204` depending on the handler, while CORS headers must be valid. Tests must verify:

- Allowed origin: preflight succeeds; actual request still enforces auth/CSRF/authorization.
- Disallowed origin: **never returns CORS headers granting read access**; exact HTTP status depends on policy.
- When using credentials, `Access-Control-Allow-Origin` must name the specific origin; never combine `*` with `Access-Control-Allow-Credentials: true`.
- No duplicate `Access-Control-Allow-Origin` headers emitted by both gateway and Spring.
- `Vary` and CDN cache keys include `Origin`/`Access-Control-Request-Method`/`Access-Control-Request-Headers` when responses vary on them.
- Real browsers may still block cookies under `SameSite`/third-party rules even when CORS preflight succeeds.

MockMvc example when Spring owns CORS:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;

mvc.perform(options("/api/orders")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "POST")
        .header("Access-Control-Request-Headers",
                "content-type,x-csrf-token"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Access-Control-Allow-Origin", "https://app.example.com"));
~~~

This assumes CORS is configured for that path and method; `200` matches one specific implementation. If the gateway answers preflight at the edge, testing **outside the gateway** is the authoritative verification of the final outcome.

## 11. Browser E2E: Checking What MockMvc Cannot See

The **TypeScript** Playwright example below illustrates the form-login, cookie, and logout contract. Adjust selectors, cookie names, and routes to your real UI; supply test credentials via CI environment configuration.

~~~typescript
import { test, expect } from "@playwright/test";

test("login, session cookie, and logout", async ({ page, context }) => {
  await page.goto("https://app.example.com/login");
  await page.getByLabel("Username").fill("alice-test");
  await page.getByLabel("Password").fill("secret-for-test-only");
  await page.getByRole("button", { name: "Sign in" }).click();

  await expect(page).toHaveURL(/account|dashboard/);

  // Playwright's cookie API inspects HttpOnly attributes,
  // whereas document.cookie intentionally cannot read this cookie.
  const cookies = await context.cookies();
  const session = cookies.find((c) => c.name === "JSESSIONID");
  expect(session).toBeDefined();
  expect(session?.secure).toBe(true);
  expect(session?.httpOnly).toBe(true);

  await page.getByRole("button", { name: "Sign out" }).click();
  await page.goto("https://app.example.com/account");
  await expect(page).toHaveURL(/login/);
});
~~~

This example targets a **session-cookie architecture with form login and redirects**. In a bearer-only SPA, no session cookie exists; assert token/refresh behavior per design instead. If logout goes to a confirmation page or API returns `401`, adapt assertions accordingly. Avoid using `example.com` or static passwords in real environments; use dedicated test domains and accounts.

### 11.1. Adding a Two-Tab Test

1. Open an authenticated browser context with tab A and tab B.
2. Have tab B perform an authorized request proving the active session works.
3. Have tab A log out successfully.
4. Have tab B send a **new request** to an endpoint requiring authentication.
5. The backend must reject it per contract even if tab B still displays stale UI; the frontend should update UI via its designed tab-sync mechanism.

Do not check only “did tab B redirect automatically?”. What determines access control is **that the server refuses to honor the invalidated session**.

### 11.2. Verifying Cookies Accepted by the Browser

Use `context.cookies()` or browser DevTools to inspect `secure`, `httpOnly`, `sameSite`, `domain`, `path`, and `expires`. Never use `document.cookie` to claim an `HttpOnly` cookie was not set: that flag intentionally hides the cookie from JavaScript.

Test over public HTTPS URLs across organization-supported browsers, especially with cross-site SSO or third-party cookies. `localhost` carries `Secure` exemptions and does not fully represent production.

## 12. Integration Testing Across CDN, Proxy, Gateway, and Session Stores

Green filter tests at the origin do not prove public URLs are protected. Deployment tests must verify the path and every owning layer:

| Boundary | Scenario | Evidence to collect |
|---|---|---|
| Browser → Edge TLS | HTTP redirects and HTTPS HSTS | `Location` uses public host; HSTS matches policy |
| Edge → Gateway | Forwarded host/proto/IP | OAuth redirects match external origin; spoofed client headers ignored |
| Gateway → Spring | Auth, CSRF, CORS, path rewrites | Real requests enter the right filter chain without bypassing matchers |
| Spring → CDN cache | User data, cookies, CSRF tokens | CDN bypasses shared cache; responses carry `no-store` |
| Load balancer → multiple instances | Session login, logout, session timeout | Sessions persist across nodes where needed; revoked sessions stay dead |
| Browser → SSO IdP | Callbacks, `state`/PKCE, `SameSite` cookies | Valid flows succeed; forged `state`/`nonce` fail |

### 12.1. Commands to Inspect Public Headers

~~~bash
# GET showing public response headers; avoid -I if endpoint handles HEAD differently from GET.
curl -sS -D - -o /dev/null https://app.example.com/login

# Do not follow redirects so you can inspect the original Location header.
curl -sS -D - -o /dev/null --max-redirs 0 https://app.example.com/account

# CORS preflight: verify policy on the public URL.
curl -sS -i -X OPTIONS https://api.example.com/api/orders \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'
~~~

`curl` **does not enforce `SameSite`, `HttpOnly`, CSP, HSTS, or CORS like a browser**; it only shows raw requests and responses. Never run `curl -I /logout` to prove logout works, as logout flows normally require `POST` with a CSRF token.

### 12.2. Testing Whether Private Data Leaks via Shared CDN Caches

Use two test accounts, Alice and Bob:

1. Alice calls `GET /api/me`; record response body and cache status.
2. Bob calls the same path with a separate session; confirm he **sees only Bob's data**.
3. Repeat with a warm cache—never test only the first cold response.
4. Check `Cache-Control: no-store` and CDN bypass rules on authenticated paths.
5. Repeat for `401`, `403`, expired tokens, and routes with query/path parameters.

Never attempt to fix private caching by putting raw access tokens or full cookies into cache keys without strict safeguards. Those values are secrets and must never enter logs.

### 12.3. Path Encoding and the HTTP Firewall

Test anomalous URLs with synthetic data and matching permissions:

~~~text
/api/admin%2Fusers
/api//admin/users
/api/admin;mode=test/users
/api/%2e%2e/admin
~~~

In Servlet, `StrictHttpFirewall` rejects many unsafe path/HTTP method variants by default. Tests verify **gateway and app do not disagree on URL normalization**, rather than forcing every encoded URL to return the exact same status code. Key invariant: no routing around authentication/authorization and no side effects.

## 13. Diagnosing Regressions with Per-Layer Evidence

| Post-upgrade symptom | Common cause | Verify before editing |
|---|---|---|
| Form login POST returns `403` | CSRF token missing, newly deferred/unsent, wrong cookie/header | Token repository/handler, form, and network request |
| Login succeeds, next request anonymous | Cookie rejected, `SameSite`/`Domain`/`Path`, session store | `Set-Cookie`, cookie jar, session ID, backend logs |
| OAuth callback fails `state` check | Lost state cookie/session, changed redirect URI/host, multi-tab | Stored state, cookie path/SameSite, forwarded headers |
| Infinite token refresh loop | Expired token, concurrent requests, refresh rotation, interceptor | Request timeline and server refresh-token state |
| Response drops HSTS | Proxy TLS termination or disabled writer | Public HTTPS headers and how Spring detects secure requests |
| CSP blocks valid JavaScript | Nonce/hash mismatch, CDN-cached HTML, duplicate CSP | Console CSP violations and origin/edge headers |
| CORS `OPTIONS` returns `401/403` | Preflight blocked by auth filter/gateway | Whether preflight carried cookies, CORS/auth order |
| Browser reports multiple CORS values | Edge and Spring both emit `Access-Control-Allow-Origin` | Complete public response headers |
| Session still works after logout | Cleared only cookies/UI without invalidating server session/token | Call API post-logout with old credentials in test env |
| MockMvc passes, browser fails | `SameSite`, third-party cookies, CORS enforcement, CSP, CDN | Browser network, storage, console, and trace ID |
| Some nodes lose sessions | Missing shared session or unreliable sticky sessions | Session persistence and per-node routing |

During triage, propagate a **trace/request ID** across edge, gateway, and Spring. Log event names (`LOGIN_SUCCESS`, `CSRF_DENIED`, `TOKEN_EXPIRED`, `SESSION_INVALIDATED`), timestamps, normalized paths, deciding layer, and policy type. **Never log raw `Authorization` headers, passwords, CSRF tokens, refresh tokens, session cookies, or ID tokens.** When correlating sessions, use a separate generated correlation ID rather than exposing secrets.

## 14. Pipeline Organization and Release Criteria

A valuable suite needs **clear execution triggers and failure gates**:

| Trigger | Test suite | Stop-ship gate |
|---|---|---|
| Every PR touching auth/security | Unit contracts + MockMvc/`WebTestClient` | Any CSRF, authorization, header, or login unit failure |
| Every release build | Session store integration, test JWT issuer/IdP, core browser E2E | Any login/logout/refresh/callback contract violation |
| Before/after CDN or gateway changes | Public URL smoke, CORS, cookies, HSTS, cache-leak checks | Wrong security headers, login loops, or private cache hits |
| Major Spring/Boot/browser upgrades | Version matrix + negative cases + proxy tests | Unexpected token/session/cookie behavior drift |
| Post-deploy | Synthetic journeys using dedicated test accounts + metrics/logs | Abnormal auth-failure/CSRF/CORS spikes or real-user errors |

**Practices to minimize flaky tests:**

- Use isolated per-test accounts and data with cleanup; avoid execution-order coupling.
- Use fake clocks for expiry/revocation instead of `Thread.sleep`.
- Never write tests asserting only “status != 500”; assert permissions, bodies, side effects, headers, and session state per contract.
- For redirects, assert external scheme, host, path, and required params without hardcoding dynamic `state`/nonce strings.
- For cookies, assert attributes and browser acceptance rather than fixed session IDs.
- Separate real-server tests from `SecurityContext`-mocked tests; never expect `mockUser()` to authenticate across sockets.
- Allow skipping tests only with a documented reason and policy-owner approval; a disabled security test can mask a real regression.

### 14.1. Storing Evidence for Code Review and Audits

Every upgrade should archive:

1. Versioned test matrix detailing scenario, expectation, test layer, and owner.
2. Test run results including commit revision, Spring/Boot/browser versions, environment, timestamp, and CDN/gateway config commit.
3. Redacted response-header samples and trace IDs for investigated errors.
4. Summary of intentional policy changes, especially CSRF, CORS, CSP, HSTS, cookies, sessions, and OAuth/OIDC.
5. Known remaining gaps or exceptions with explicit acceptance conditions and remediation plans.

## 15. Exercise: Designing a Regression Suite for a Three-Origin System

**Scenario:** React frontend at `https://portal.example.com`, Spring Security API at `https://api.example.com`, and IdP at `https://login.identity.example`. The API authenticates via session cookies after OIDC login and enforces CSRF on state-changing requests. A CDN caches static assets; a gateway terminates TLS; two backend instances run behind a load balancer. A Spring Boot upgrade and gateway CORS policy update are upcoming.

During the first smoke run, OIDC login succeeds. However, profile-update POSTs occasionally return `403`; refreshing the page drops the session on some requests; browsers see duplicate CORS headers; and QA finds HSTS missing on some responses.

**Tasks:**

1. Propose at least **12 regression cases** covering both positive and negative paths across tokens, headers, cookies, and journeys.
2. For each test, specify precondition, action, expected outcome, execution layer, and evidence.
3. Indicate which tests must hit the public URL and which can run via MockMvc/`WebTestClient`.
4. If you could run only three checks right before ramping traffic, justify your priority order.

**Solution Hints:**

| Group | Required case | Outcome / significance |
|---|---|---|
| Token | Valid CSRF | Authenticated POST with valid token succeeds |
| Token | Missing/invalid CSRF | POST blocked and data unchanged |
| Token | Valid and invalid OAuth `state` | Only callbacks matching the initiated login create sessions |
| Token | Callback code replay | Reused authorization code issues no new session |
| Header | Allowed CORS origin | Preflight succeeds without duplicate headers |
| Header | Unknown CORS origin | Browser lacks permission to read response |
| Header | HSTS over HTTPS | Public response carries approved policy |
| Header | Private API caching | `/api/me` never hits shared caches |
| Cookie | `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path` | Browser accepts cookie as intended |
| Cookie | Session fixation | Session ID rotates on login with Servlet session strategy |
| Journey | Login + load balancing across two nodes | Session persists properly; API returns current user's data |
| Journey | Logout + request with old session | API rejects requests post-logout |
| Journey | Two open tabs, logout in one | Server rejects new requests from invalidated session |
| Journey | OAuth redirect from public URL | Callback uses HTTPS and right host without exposing internal hosts |

Top three priorities before scaling traffic: **(1)** form/OIDC login and sessions across both instances, since failures impact users immediately; **(2)** POST with valid and missing/invalid CSRF, catching both functional breakage and security bypasses; **(3)** CORS preflight and HSTS over the public URL, since gateway changes break behavior even when origin tests pass. If the CDN just changed cache rules, promote the two-user `/api/me` test to a **release blocker** due to data-leak severity.

## 16. Key Principles to Remember

- Security regression tests must cover both **valid paths** and **rejected paths**, verifying zero unauthorized side effects.
- Evaluate tokens by **issuance, storage, verification, and lifecycle**; session IDs, CSRF, OAuth `state`, `nonce`, JWTs, and refresh tokens each follow different contracts.
- Checking HTTP headers in MockMvc/`WebTestClient` alone is insufficient: cookies, CORS, CSP, and HSTS must also be verified in **browsers over public HTTPS**.
- Distinguish **same-site**, **same-origin**, CORS, and `SameSite`; never fix CSRF errors by disabling CSRF or opening wildcard `*` CORS broadly.
- Safe logout requires invalidating authentication state **server-side**; clearing cookies/UI or sending `Clear-Site-Data` is supplementary.
- The test suite must tie together decisions across Spring Security, frontend, proxies, gateways, CDNs, and IdPs, backed by traceable evidence and clear ownership.

## References

- [Spring Security — Testing with CSRF Protection (Servlet)](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): using `csrf()`, `asHeader()`, and `useInvalidToken()` in MockMvc.
- [Spring Security — Testing Form Based Authentication](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/form-login.html): `formLogin()` helper and authenticated/unauthenticated assertions.
- [Spring Security — Testing CSRF (Reactive)](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): using `WebTestClient` with `csrf()`.
- [Spring Security — Testing Authentication (Reactive)](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): `springSecurity()`, `mockUser()`, and WebFlux testing.
- [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/features/exploits/headers.html): default headers and HSTS on HTTPS.
- [Spring Security — Authentication Persistence and Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): session fixation, rotation, security context persistence, and logout.
- [Spring Security — OAuth2 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html) and [OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): testing per auth mode.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, and cookie prefixes.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): preflight, credentials, `Vary`, and browser enforcement.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session fixation, lifetimes, logout, logging, and caching.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF tokens, `SameSite`, and control boundaries.
- [Playwright — Authentication](https://playwright.dev/docs/auth) and [BrowserContext cookies](https://playwright.dev/docs/api/class-browsercontext#browser-context-cookies): browser automation and context cookie inspection.

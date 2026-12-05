# Regression Testing After Frontend or Third-Party Library Changes

## Objectives and Operational Context

In the **Operations and Monitoring** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** service, the job is not just configuring Spring Security once, but **proving HTTP and browser defense layers remain effective after every frontend, bundler, browser SDK, CDN, or third-party library change**.

For instance, upgrading an SPA's HTTP client library causes the CSRF header to stop being attached automatically; an auth SDK changes how cookies or redirects work; a payment SDK requires extra iframe/script origins; a UI library switches to CSS-in-JS or dynamic imports, causing CSP Enforce to block assets; or a new service worker keeps serving an old app shell after the backend rotated tokens. These issues manifest as **HTTP 403s, browser CORS errors, blank pages, broken checkouts, or login loops**, even when Spring Security source code did not change.

This lesson explains how to define a **regression contract** ahead of changes, linking **change → threat model → security invariant → positive/negative tests → browser/edge evidence → rollout/rollback**, spanning:

- **Servlet:** `HttpSecurity`, `SecurityFilterChain`, `CsrfFilter`, CORS, CSP/security headers, `StrictHttpFirewall`, `HttpSession`.
- **Reactive/WebFlux:** `ServerHttpSecurity`, `SecurityWebFilterChain`, `CsrfWebFilter`, `CorsWebFilter`/Reactive CORS, `WebSession`.
- **Browser/frontend:** `fetch`/Axios, SPA/SSR, bundler/runtime chunks, service workers, payment/login SDKs, CSP, `SameSite`/cookie policies, E2E.
- **Infrastructure:** CDN, WAF, gateway, HTTPS/HSTS, static HTML hosting, asset caching, source maps, and observability.

Examples target **Spring Boot 3.x / Spring Security 6.x / Java 17+** and Playwright Test; verify exact pinned versions before adopting. **Never equate "build passed" with "protections still hold"**, nor "zero CSP violation reports" with "CSP isn't broken".

After completing this lesson, you will be able to:

1. Build a **change impact inventory** across direct dependencies, transitive dependencies, remote scripts, iframes, service workers, and CDN-hosted assets.
2. Write testable invariants for **CSRF, CORS, CSP, HSTS, security headers, sessions/cookies, authorization, and HTTP firewalls**.
3. Distinguish library contract tests, `MockMvc`/`WebTestClient`, real servers, browser E2E, and public-edge probes, knowing the limits of each evidence type.
4. Test SPA CSRF tokens across **bootstrap → login → refresh → mutation → logout**, covering raw/XOR tokens, deferred loading, and multi-tab flows.
5. Verify browser credentialed CORS/preflights, cookie scope/`SameSite`/`Secure`, and redirects after HTTP client or auth SDK changes.
6. Evaluate **CSP nonces/hashes/`strict-dynamic`, SRI, dynamic scripts, and `iframe`/`form-action`/`connect-src`** when integrating new vendors.
7. Test on **both Servlet and Reactive** without confusing Servlet's `StrictHttpFirewall` with WebFlux parsers.
8. Establish CI/CD gates, canary monitoring, rollback plans, and incident runbooks that never weaken defenses.
9. Capture evidence without **logging CSRF tokens, session cookies, JWTs, raw CSP reports, or personal data**.

## 1. What Is a Security Regression Caused by a Frontend Change?

### 1.1. Protections Can Break Without Touching Backend Code

Concrete examples:

| Change | Observable Regression | Security Risk Easily Overlooked |
| --- | --- | --- |
| HTTP client drops `X-XSRF-TOKEN` interceptor | Cookie-auth POST returns 403 | Dev disables CSRF instead of fixing the client |
| Auth SDK changes login/logout callbacks | First POST after login returns 403 | Token not refreshed or wrong cookie/session |
| SPA moves API to another subdomain | Browser CORS error | Reflecting every `Origin` as a quick fix |
| Bundler switches to dynamic imports | JS chunks blocked by CSP | Adding `script-src *` / `unsafe-inline` |
| Payment SDK injects iframe/script | Checkout fails | Over-widening `frame-src`, `script-src`, `connect-src` |
| CDN changes static asset host | CSS/JS fail to load | Broken CSP trusted origins or integrity drift |
| UI library uses `eval` or inline styles | CSP violations | Disabling `unsafe-eval`/`unsafe-inline` protections |
| Service worker serves stale app shell | Old frontend calls new API contract | Token/interceptor/version mismatch |
| CDN/proxy rewrites paths | 400/404/403 by route | `securityMatcher`/firewall/authorization mismatch |
| Upload library changes content type | New `OPTIONS` preflights | CORS allowing unbounded wildcard headers/origins |
| Auth SDK changes `SameSite` or redirect host | Login loop, lost sessions | Broken cookie scope or forwarded-host trust |
| Adding browser telemetry SDK | Security logs or APM capture URLs/tokens | PII/credential leaks via third-party telemetry |
| Routing library changes URL encoding | Some links return 400 | Blindly relaxing `StrictHttpFirewall` |
| Framework upgrade changes CSRF request handler | SPA sends raw token while handler expects XOR | Dropping CSRF to silence 403s |

Not every case is an **exploitable vulnerability**. A regression can be **fail-closed disruption** (e.g., CSP blocking legitimate payments) or **fail-open weakening** (e.g., dropping CSRF, widening `Origin`, wildcarding CSP). Both need tests and clear triage priorities.

### 1.2. Four Outcomes to Verify Together

A change passes only when all four hold:

1. **Functionality:** legitimate flows — login, checkout, profile, logout, uploads, WebSockets if used — continue working.
2. **Security enforcement:** unauthorized requests, scripts, and origins remain rejected with zero side effects.
3. **Policy correctness:** live headers, cookies, CORS, CSP, CSRF, and firewall rules on exact responses/routes/stacks match design.
4. **Observability/privacy:** signals are captured safely with zero tokens/PII; collectors, dashboards, and synthetic probes stay healthy.

Running unit tests alone or watching HTTP 200 rates is insufficient. A `permitAll` or `csrf.disable()` config makes happy-path E2E green while destroying security invariants.

### 1.3. Minimum Threat Model per Change

For each change, answer:

~~~text
Change ID: FE-2026-042
Old -> New: HTTP client version / auth SDK / payment script
Affected origins: app.example.com, api.example.com
Affected flows: anonymous CSRF bootstrap, login, profile POST, logout
Credentials: auto-sent JSESSIONID cookie + explicitly JS-set CSRF header
Trust boundaries: Browser -> CDN -> API gateway -> Spring Security
Threats: forged mutations, cross-origin data disclosure, XSS,
         script supply-chain compromise, session mismatch
Required invariants:
  - unsafe POST missing CSRF -> denied / no side effect
  - trusted preflight -> passes; untrusted origin -> no credentialed access
  - CSP untrusted script -> blocked
  - session cookie -> Secure + HttpOnly, exact scope
Evidence: unit + integration + browser + public-edge
Owner: frontend + application security + platform
Rollback: frontend asset/release + compatible backend/edge policy
~~~

This threat model does not require creating a new file in this lesson; it is a **practice template**. What matters is knowing whether browsers carry **ambient credentials**; a JSON API or "JWT" **is not automatically exempt from CSRF** if JWTs or sessions live in cookies.

## 2. Inventorying Changes and Dependency Chains Before Running Tests

### 2.1. Change Types to Bring Into Scope

- **Direct JavaScript:** frameworks, React/Vue/Angular libraries, HTTP clients, auth SDKs, payment SDKs, editors, charting, analytics.
- **Transitive dependencies:** lockfile diffs, bundler plugins, polyfills, CSS processors, runtime chunks.
- **Remote third-party code:** CDN-loaded scripts, tag managers, analytics pixels, dynamic script loaders, widgets.
- **Iframes and form interactions:** payments, identity providers, captchas, embedded support, cross-origin redirects.
- **Browser storage:** cookies, `sessionStorage`/`localStorage`, service workers, Cache Storage, `IndexedDB`.
- **Runtime delivery:** immutable asset URLs, `Cache-Control`, deployment revisions, CDN routing, and HTML headers.
- **Related backend:** Spring Security request handlers/repositories, security chain matchers, response headers, session stores.
- **Gateway/WAF:** Origin/header allowlists, TLS termination, encoded path rewrites, and HTTP method handling.

A "frontend-only" change can still require updating **API CORS allowlists**, **HTML-origin CSP**, or **gateway cookie policies**. Never scope impact solely by which repository received the PR.

### 2.2. Artifacts and Provenance Evidence

| Component | Record in Change Record | Never Substitute as Evidence |
| --- | --- | --- |
| Dependency lockfile | Package + resolved version + integrity metadata | Claiming code is automatically safe |
| Software BOM (SBOM) | Direct/transitive packages, licenses/provenance | Ignoring runtime remote scripts |
| Frontend build | Commit/artifact digest/bundle revision | Local dev build standing in for prod artifact |
| Remote scripts/iframes | Vendor, exact origins, integration purpose | Unbounded vendor host allowlists |
| CSP policy | Enforce/Report-Only version at HTML origin | CSP header emitted on JSON API |
| Gateway/CORS | Allowed origins/headers/methods revision | Undeployed source config |
| Spring Security | Resolved BOM, chains/repositories/handlers | Assuming framework defaults stayed unchanged |
| Sessions/cookies | Attributes, TTL, domain/path, auth transitions | Assuming `Set-Cookie` presence means browser sent it |
| Test evidence | Env, browser, commit/release, positive + negative results | A single HTTP 200 or context-free screenshot |

Never store passwords, CSRF tokens, JWTs, session IDs, or user PII in evidence bundles, HAR files, screenshots, console logs, SBOM metadata, or CI artifacts.

### 2.3. Supply-Chain Reviews Do Not Replace Browser Regression Tests

SCA/CVE scanning, dependency freshness, lockfile verification, provenance, signatures, and SBOMs reduce supply-chain risk, **yet do not prove** CSP, CORS, CSRF, or cookies still work. Conversely, passing browser E2E **does not prove** a dependency is free of trojans or known CVEs.

Both evaluations must run in parallel:

1. **Trustworthiness:** Can this dependency/vendor/bundle be accepted under policy?
2. **Behavioral compatibility:** Once running, do browsers and Spring Security still enforce all security invariants?

Remote scripts can update outside the app's lockfile. Document **version pins, asset digests, URL policies**, and uncontrolled tag-manager changes.

## 3. Writing Regression Invariants from Controls, Not Only Features

### 3.1. Threat–Control–Test Matrix

| Security Control | Mandatory Invariant | Positive Test | Negative Test |
| --- | --- | --- | --- |
| **CSRF** | Cookie-auth unsafe mutations require valid token | Login → fresh token → POST | POST missing/wrong/stale token has zero side effects |
| **CORS** | Only trusted origins read credentialed responses | Trusted `OPTIONS` + actual Fetch | Untrusted `Origin` denied `Allow-Credentials` |
| **CSP script** | Only reviewed sources/scripts execute | Valid bundles and SDKs run | Unapproved inline/external scripts blocked |
| **CSP frame** | Framing/embedding matches approved scope | Payment iframe loads at checkout | Untrusted iframes/parents blocked |
| **CSP connect** | Fetch/XHR/WebSocket hits only approved targets | API/WebSocket work | Untrusted `connect-src` blocked |
| **Security headers** | Documents defended against clickjacking | Normal navigation works | Iframe embedding blocked per `frame-ancestors` |
| **HSTS** | Browsers receive HSTS over valid HTTPS | Public HTTPS header accurate | HTTP downgrade test per contract without fake TLS |
| **Session cookies** | Session cookies carry right `Secure`/`HttpOnly`/`SameSite` | Login then stateful API call | Cookie-only call to Bearer chain denied |
| **Authorization** | Role/scope/object ownership still enforced | Right role + valid token | Wrong role fails despite valid CSRF token |
| **HTTP firewall** | Encoded paths cannot bypass matchers | Normal routes work | Path/method variants cannot bypass chain |
| **Logging privacy** | Zero tokens/PII enter telemetry | Reduced audit events emitted | Canary secrets absent from logs/traces |
| **Availability** | Legitimate flows not falsely blocked by security | Browser E2E checkout/login | Contract holds across browsers/networks |
| **Cache** | Per-session tokens/HTML nonces never shared-cached | Bootstrap returns per-session token | Two test sessions never get the same token |

### 3.2. Security Invariants Must Include Business State

Example:

~~~text
CSRF-ORDER-001
Given: session-cookie authenticated client
When: POST /api/browser/orders without a CSRF token
Then:
  HTTP status per contract is denied (typically 403)
  No order created; no payment authorization
  No retry side effect
  CSRF denial recorded if instrumentation has proof
~~~

Asserting only HTTP 403 can miss a side effect that occurred **before the error was returned** due to an orchestration bug. Assert against transaction/storage state or mock side-effect sinks to prove zero mutation on denial.

### 3.3. Multi-Layer Evidence for the Same Invariant

~~~mermaid
flowchart LR
    A["Dependency / frontend PR"] --> B["Static contract + unit tests"]
    B --> C["MockMvc / WebTestClient security tests"]
    C --> D["Real server + gateway"]
    D --> E["Browser E2E across engines"]
    E --> F["Canary + public HTTPS edge"]
    F --> G{"Security + business gates PASS?"}
    G -->|Yes| H["Promote"]
    G -->|No| I["Stop / rollback / investigate"]
~~~

`MockMvc` verifies **Servlet filters** yet omits full browser cookie/CORS/CSP behavior. `WebTestClient` verifies **Reactive filters** yet cannot test **Servlet `StrictHttpFirewall`**. Browser E2E exercises real CSP/`SameSite` yet never replaces server-side signature validation and business authorization tests.

## 4. Test Pyramid Strategy and Reproducible Environments

### 4.1. Five Test Layers with Distinct Responsibilities

| Layer | Cost | Inputs / Target | What It Alone Proves |
| --- | --- | --- | --- |
| Unit/contract | Low | Token helpers, SDK adapters, route mappings | Client logic matches assumptions |
| Spring integration | Medium | `MockMvc` or `WebTestClient` | Chains and CSRF/CORS/authz run accurately |
| Embedded real server | Medium | HTTP parser, cookie jar, app + session | Server semantics and middleware |
| Browser E2E | Higher | Chromium/Firefox/WebKit, user flows | Browser enforcement and UX |
| Public-edge synthetic/canary | Higher | HTTPS/CDN/WAF/gateway/caches | Artifacts/policies at production-like edge |

You need not run every permutation on every PR; structure **fast PR suites + focused change-impact suites + nightly full browser matrices + pre-promotion canaries**. Any change touching security boundaries must have **negative tests before merge**.

### 4.2. Pinning Test Versions and Environments

In CI, pin and record:

- Node / package manager / bundler versions; **immutable lockfile installs**.
- Java + Spring Boot + Spring Security resolved dependency versions.
- Browser test engines / Playwright versions (pinned or scheduled).
- Backend app/image digests and frontend asset digests.
- CSP policy revisions at the **HTML-serving origin** and CORS/cookie policies at the API.
- Edge routing/WAF config revisions, session store mode, and TLS setup.
- Third-party vendor sandbox versions/endpoints or synthetic fixture mappings.

If E2E tests rely on frozen mocks returning an old contract while the live vendor SDK changed behavior, tests falsely pass. Run **at least one vendor sandbox/contract smoke test** and browser tests through a **production-like public-edge topology** before promoting.

### 4.3. Separating Deterministic Tests from Vendor-Live Tests

- **Contract mocks/fixtures:** fast, deterministic on PRs, test errors/timeouts without live vendors.
- **Vendor sandbox:** tests handshakes, iframes, redirects, CSP sources, CORS/cookies, and error paths against real sandboxes.
- **Real-browser smoke:** runs on staging CDN/HTTPS with the release bundle, not just localhost.
- **Scoped production synthetics:** never create real payments or mutate user data; use synthetic test accounts and safe endpoints.
- **Negative security probes:** intentionally omit tokens or inject untrusted origins/frames/scripts, verifying zero side effects.

Never run HTTP fuzzing or pull unapproved scripts in production outside authorized scope. Every synthetic request needs a clear ID and test scope with zero real credentials in logs or reports.

## 5. CSRF Regressions After Upgrading SPA, HTTP Client, or Auth SDK

### 5.1. Why Can a Frontend Upgrade Break CSRF?

When browsers use **session cookies**, cookies attach automatically within scope. CSRF tokens add an explicit proof on unsafe requests; frontends typically obtain them from a **CSRF bootstrap JSON endpoint or XSRF cookie** and attach them in a **header**.

Typical failures:

- Switching Axios/fetch wrappers drops automatic **`X-CSRF-TOKEN`/`X-XSRF-TOKEN`** injection.
- Changing API domains prevents the frontend from reading a **host-only** XSRF cookie or stops cookies from being sent.
- Auth SDK retains an old token across login/logout **even though Spring Security cleared the expected token**.
- SPA fires an unsafe POST before the `GET` CSRF bootstrap materializes the token.
- Spring Security 6.x uses **`XorCsrfTokenRequestAttributeHandler`** for masked/BREACH protection while the SPA reads a **raw** cookie token without a compatible handler.
- Frontend/service worker caches JSON tokens or nonce-bearing HTML from another session, serving stale tokens.
- Multi-tab logout/refresh races leave another tab holding a stale token.
- Client auto-retries a non-idempotent POST after 403 or timeout, risking duplicate side effects.

**Never disable CSRF to "fix" UI 403s.** Inspect the repository, request handler, auth transitions, and cookie/session boundaries.

### 5.2. Raw, XOR-Masked, and Deferred Tokens

In Spring Security Servlet 6.x:

- **`CsrfTokenRepository`** persists the expected token (e.g., `HttpSessionCsrfTokenRepository` or `CookieCsrfTokenRepository`).
- **`CsrfTokenRequestHandler`** exposes the token as a request attribute and resolves the actual token from headers/forms.
- **`XorCsrfTokenRequestAttributeHandler`** supports masked representations by default to mitigate compression attacks like BREACH.
- **`CsrfTokenRequestAttributeHandler`** resolves plain/raw headers when the SPA contract requires it.
- **Deferred token loading**: a `GET` route will not materialize the cookie/token unless a handler/controller accesses the token.
- **`CsrfAuthenticationStrategy` and `CsrfLogoutHandler`** clear old tokens on login/logout; the frontend must fetch a fresh token.

Refer to the Spring Security 6.5 documentation for building a **`SpaCsrfTokenRequestHandler`** supporting both plain headers and XOR forms. Do not assume `csrf.spa()` exists in 6.x; convenience DSLs like that live in newer releases such as 7.x Servlet — verify against your exact BOM.

~~~text
CSR-SPA-01:
  frontend sends raw XSRF cookie value in X-XSRF-TOKEN
  configured handler resolves that header as raw
  SSR form _csrf (if used) still accepts masked token
  protected POST without/wrong token -> denied / no mutation
  cookie/session/token refreshed after auth transition
~~~

Never log raw/XOR tokens to debug mismatches; test behaviors and config versions instead.

### 5.3. Lifecycle to Test When the Auth SDK Changes

~~~mermaid
sequenceDiagram
    autonumber
    participant F as SPA Frontend
    participant S as Spring Security
    participant R as CSRF repo / session
    F->>S: GET /api/browser/csrf anonymous
    S->>R: Materialize token A
    S-->>F: Token A, no-store
    F->>S: POST /login + session cookie + token A
    S->>R: Authentication may clear token A
    S-->>F: Login success / session transition
    F->>S: GET /api/browser/csrf authenticated
    S->>R: Materialize token B
    S-->>F: Token B, no-store
    F->>S: POST /api/browser/orders + token B
    S-->>F: Result based on CSRF + authorization
    F->>S: POST /logout + token B
    S->>R: Logout invalidates old token
    F->>S: GET CSRF bootstrap if anonymous flow needs
    S-->>F: Token C
~~~

Tokens A/B/C are **illustrative notation**, not real credentials. Exact sequencing depends on the auth mechanism and repository; test the full lifecycle within **one shared browser cookie jar** rather than mocking isolated tokens.

### 5.4. Fetch Client Explicitly Sending the Header

~~~javascript
// Example API returning JSON token under a same-origin BFF.
// Endpoint, auth state, and retries must be customized per application.
// Never log token values.
let csrfCache = null;

async function loadCsrfToken() {
  const response = await fetch("/api/browser/csrf", {
    credentials: "same-origin",
    cache: "no-store"
  });
  if (!response.ok) throw new Error("CSRF bootstrap failed");
  const result = await response.json();
  if (!result.headerName || !result.token) {
    throw new Error("Unexpected CSRF contract");
  }
  csrfCache = { headerName: result.headerName, token: result.token };
}

async function createOrder(order) {
  if (!csrfCache) await loadCsrfToken();
  const response = await fetch("/api/browser/orders", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [csrfCache.headerName]: csrfCache.token
    },
    body: JSON.stringify(order)
  });

  // Do not automatically retry non-idempotent POST on 403.
  if (response.status === 403) {
    throw new Error("Request forbidden; inspect auth/CSRF flow");
  }
  if (!response.ok) throw new Error("Order failed");
  return response.json();
}

// After an auth transition, clear cached token and re-bootstrap.
function onAuthenticationTransition() {
  csrfCache = null;
  return loadCsrfToken();
}
~~~

This snippet applies to **same-origin**. An SPA at `app.example.com` calling `api.example.com` requires **`credentials: "include"`**, proper CORS, and an appropriate token bootstrap; never assume JS on the app host can read a host-only API cookie. Session cookies must stay `HttpOnly`. With a new auth SDK, invoke the post-login callback only after the auth/session response completes, and ensure a delayed pre-login `GET` token never overwrites the new token.

### 5.5. Races, Caches, and Idempotency

- First POST fires before bootstrap completes → 403.
- Bootstrap A starts anonymously, login issues B, A arrives late → stale token.
- Tab A logs out while Tab B holds stale token → valid 403.
- Frontend auto-retries POST after network timeout when the first request succeeded → duplicate mutation.
- Service worker offline cache serves old JS or stale bootstrap revision.

Track a **generation/epoch** across auth states; wipe caches on login/logout and discard bootstrap responses from older epochs. Never auto-retry unsafe requests without an **idempotency key/contract** and proven side-effect safety.

## 6. Servlet: Reference Config and MockMvc Regression Tests

### 6.1. Browser SecurityFilterChain Must Keep CSRF and Independent Permissions

Spring Security 6.x Servlet example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class BrowserSessionSecurity {
    @Bean
    SecurityFilterChain browserChain(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/api/browser/**", "/login", "/logout")
            .cors(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    "/api/browser/csrf", "/login").permitAll()
                .requestMatchers("/api/browser/**").authenticated()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
~~~

**This is a partial chain**, omitting JWT Bearer chains, fallback denies, detailed login/logout matchers, custom SPA handlers, and token repositories. Routes not matched here must be protected by **other chains**. Multiple `SecurityFilterChain`s require testing **chain selection** before and after frontend routers and gateway rewrites.

### 6.2. CSRF Bootstrap Materializing the Token on Servlet

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ServletCsrfBootstrap {
    record TokenContract(String headerName, String token) {}

    @GetMapping("/api/browser/csrf")
    ResponseEntity<TokenContract> read(HttpServletRequest req) {
        CsrfToken token = (CsrfToken) req.getAttribute(
            CsrfToken.class.getName());
        if (token == null) {
            throw new IllegalStateException("CSRF not configured");
        }
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new TokenContract(
                token.getHeaderName(), token.getToken()));
    }
}
~~~

This is a **JSON bootstrap**; the attribute token may be masked depending on the request handler. SPAs using raw cookie-to-header require separate tests and may need a custom SPA request handler. **Never log tokens** in CI/APM or shared-cache responses across sessions.

### 6.3. MockMvc Negative/Positive CSRF Tests

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class BrowserApiCsrfRegressionTests {
    @Autowired MockMvc mvc;

    @Test
    void missingTokenIsDenied() throws Exception {
        mvc.perform(post("/api/browser/orders")
                .with(user("alice"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\"}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void invalidTokenIsDenied() throws Exception {
        mvc.perform(post("/api/browser/orders")
                .with(user("alice"))
                .with(csrf().useInvalidToken())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\"}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void matchingTokenAndPermissionAllowOrder()
            throws Exception {
        mvc.perform(post("/api/browser/orders")
                .with(user("alice"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\"}"))
            .andExpect(status().is2xxSuccessful());
    }
}
~~~

These tests assume Alice is authorized to create orders and the handler returns 2xx. **Add database/side-effect assertions**: denied cases must create zero orders. `user()` and `csrf()` are test helpers and do not test browser cookie jars, session rotation, or external auth SDKs.

### 6.4. Cookie-Only Credentials Must Not Authenticate Bearer-Only Chains

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import jakarta.servlet.http.Cookie;

// Test in an app with an M2M Bearer-only chain.
mvc.perform(post("/api/m2m/jobs")
        .cookie(new Cookie("JSESSIONID", "synthetic-test-id")))
    .andExpect(status().isUnauthorized());

mvc.perform(post("/api/m2m/jobs").with(jwt()))
    .andExpect(status().is2xxSuccessful());
~~~

The `jwt()` helper does not validate real JWT signatures; integration tests must verify `issuer`/`audience`/expiry and a real decoder. `STATELESS` alone does not prove cookie fallback is forbidden: test explicitly that the route **rejects cookie-only credentials**.

### 6.5. Preflight Regression on Servlet

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Assumes CorsConfigurationSource for the trusted Origin is already configured.
mvc.perform(options("/api/browser/orders")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "POST")
        .header("Access-Control-Request-Headers",
            "content-type,x-csrf-token"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Access-Control-Allow-Origin",
        "https://app.example.com"));
~~~

Also test an untrusted `Origin` and verify zero credentialed cross-origin access. `OPTIONS` **does not carry session cookies like POST**; CORS must process preflights before authentication. When browsers skip the actual POST due to a failed preflight, do not mistake it for a CSRF POST denial.

## 7. Reactive/WebFlux: WebTestClient Proving Equivalent Invariants

### 7.1. SecurityWebFilterChain Belongs to a Different Stack from Servlet

Reactive uses **`ServerHttpSecurity`, `SecurityWebFilterChain`, `CsrfWebFilter`, `WebSession`, and `ServerWebExchange`**. Never copy `HttpServletRequest`, Servlet `RequestMatcher`, or `StrictHttpFirewall` into WebFlux.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

@Bean
SecurityWebFilterChain reactiveBrowserChain(
        ServerHttpSecurity http) {
    return http
        .securityMatcher(ServerWebExchangeMatchers.pathMatchers(
            "/api/browser/**", "/login", "/logout"))
        .csrf(Customizer.withDefaults())
        .authorizeExchange(auth -> auth
            .pathMatchers("/api/browser/csrf", "/login").permitAll()
            .pathMatchers("/api/browser/**").authenticated()
            .anyExchange().authenticated())
        .formLogin(Customizer.withDefaults())
        .build();
}
~~~

This is a **partial browser chain**: add Reactive CORS config, auth providers, `WebSession` repositories, an M2M Bearer-only chain, and fallback route policies. Never assume WebFlux shares identical cookie/token defaults just because `HttpSecurity` has CSRF enabled.

### 7.2. WebTestClient Negative/Positive CSRF

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import java.util.Map;

// Inside a WebFlux integration test context with WebTestClient.
webTestClient.mutateWith(mockUser("alice"))
    .post().uri("/api/browser/orders")
    .bodyValue(Map.of("sku", "P100"))
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("alice"))
    .mutateWith(csrf())
    .post().uri("/api/browser/orders")
    .bodyValue(Map.of("sku", "P100"))
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

Also assert **zero side effects** on denied requests. `mockUser`/`csrf` helpers do not test browser `SameSite`, real `WebSession` cookies, auth redirects, or login/logout. Add integration tests retaining `WebSession` across the full flow.

### 7.3. Non-Blocking Reactive CSRF Bootstrap

~~~java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class ReactiveCsrfBootstrap {

    @GetMapping("/api/browser/csrf")
    Mono<ResponseEntity<Map<String, String>>> read(
            ServerWebExchange exchange) {
        Mono<CsrfToken> token = exchange.getAttribute(
            CsrfToken.class.getName());
        if (token == null) {
            return Mono.error(new IllegalStateException(
                "Reactive CSRF not configured"));
        }
        return token.map(t -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "headerName", t.getHeaderName(),
                "token", t.getToken())));
    }
}
~~~

Verify JSON `no-store` and token contracts. **Never call `block()`** in a Reactive controller. Test `CookieServerCsrfTokenRepository` or `WebSessionServerCsrfTokenRepository`, handlers, and client contracts against your exact version.

### 7.4. Reactive CORS and Matcher Evidence

WebFlux CORS requires a **Reactive `CorsConfigurationSource`/`CorsWebFilter`**, not Servlet beans. Test:

1. `OPTIONS` from trusted `Origin` + requested method/headers succeeds.
2. `OPTIONS` from untrusted `Origin` gets no credentialed access.
3. Cookie-auth POST missing/wrong token is denied.
4. POST with valid token and privileges succeeds.
5. Cookie-only call to M2M Bearer route is rejected.
6. Routes after gateway rewrites hit the exact `SecurityWebFilterChain`.

**Reactor Netty HTTP parser** errors do not automatically emit Servlet `RequestRejectedException`; whenever an SDK router or URL encoder changes, run real HTTP server/gateway tests.

## 8. CORS, Cookies, and Sessions: Only Browsers Show the Whole Picture

### 8.1. Preflight Is an Independent Request

After the frontend adds `Content-Type: application/json` or `X-CSRF-TOKEN` to cross-origin requests, browsers may send:

~~~http
OPTIONS /api/browser/orders HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

**Preflights do not attach session cookies like actual POSTs.** If gateway/Spring demands authentication on `OPTIONS`, the browser **never sends the POST**; do not attribute CORS errors to CSRF POST denials.

### 8.2. Credentialed CORS Uses an Exact Allowlist

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET,POST,PUT,PATCH,DELETE,OPTIONS
Access-Control-Allow-Headers: Content-Type,X-CSRF-TOKEN
Vary: Origin
~~~

This is an illustrative response; actual headers must match your preflight method/header contract. Never combine **`Access-Control-Allow-Origin: *`** with `Allow-Credentials: true`, and never reflect arbitrary Origins. If a CDN caches responses by `Origin`, verify **`Vary: Origin`** and cache key rules.

### 8.3. Cookie Policies Vary Across Browsers and SDKs

| Control | Common Regression | Evidence |
| --- | --- | --- |
| `Secure` | Broken API scheme / forwarded proto | Browser Network + HTTPS edge |
| `HttpOnly` | SDK demands JS read session cookie | Never drop `HttpOnly`; redesign SDK usage |
| `SameSite` | Cross-site redirects/iframes changed | Cookie blocked reasons in browser |
| `Domain`/`Path` | API moved hosts; host-only XSRF cookie unreadable | Storage + request headers |
| `fetch` credentials | HTTP client omits cross-origin cookies | Actual POST Request Headers, backend session |
| Third-party cookie blocking | Iframe SDK login/auth session breaks | Browser engine+mode, fallback flow |
| Session timeout/rotation | Long-lived tab holds stale state | Login, idle, logout, multi-tab tests |
| Service worker/cache | Stale app shell / token bootstrap | Warm vs clean context tests |
| CDN `Set-Cookie` rewrite | Cookie scope differs from backend config | Public HTTPS responses + cookie jar |

**Same-origin differs from same-site.** `app.example.com` and `api.example.com` may be same-site yet cross-origin; JavaScript on the app host cannot assume it can read host-only cookies from the API host. Session cookies **stay `HttpOnly`**; a JS-readable XSRF cookie (if contracted) never justifies removing `HttpOnly` from session cookies.

### 8.4. Separate Tests for Three Client Types

1. **SSR/form login:** hidden form token uses matching request attribute/handler and submits cleanly.
2. **Cookie-auth SPA:** JavaScript sends contracted CSRF header, refreshes across login/logout, and honors cookie scope and same-site/cross-origin rules.
3. **Bearer-only M2M:** client explicitly sends `Authorization`; route rejects cookie-only credentials.

If a new auth SDK moves JWTs into **cookies** or the backend starts accepting refresh-cookie/session fallbacks, **the threat model changes**: re-evaluate CSRF rather than trusting labels like "JWT" or "stateless".

### 8.5. Browser E2E Must Distinguish Blocked Cookies from Denied CORS

Inspect in DevTools/Playwright:

- Did `OPTIONS` run before POST? What were its status and `Allow-Origin`/`Headers`/`Methods`?
- Did the actual POST even fire? If not, the backend cannot emit a CSRF POST event.
- Was the real cookie attached? If dropped, what was the blocked reason (`SameSite`/`Secure`/third-party)?
- Did the frontend send a valid CSRF header **name**? **Never log the value.**
- Did CSP `connect-src` block `GET` CSRF bootstrap before sending?
- Did login redirects alter origin/scheme or `Set-Cookie` domain/path?
- Did a service worker serve an old bundle or cached token response?

A passing curl/Postman command **proves nothing** about browser CORS, `SameSite`, CSP, or third-party cookies; those tools do not enforce browser security models.

## 9. CSP Regressions When SDKs, Bundlers, Scripts, or Iframes Change

### 9.1. CSP Must Be Verified on the HTML Origin

CSP governs **browser documents**. When SPA HTML is served from a CDN, putting `Content-Security-Policy` on Spring's JSON API **does not protect that HTML**. Tests must inspect live HTML responses at the public HTTPS edge alongside Spring Security headers on responses actually served by Spring.

Illustrative baseline:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'
~~~

This is not a one-size-fits-all policy for every SPA. A payment SDK may need **`frame-src`, `connect-src`, `script-src`, `img-src`**; OAuth/OIDC forms may need specific **`form-action`**; WebSockets need **`connect-src wss:`**. Every expansion needs **documented sources, route scope, an owner, and negative tests**.

### 9.2. Impact Matrix for Third-Party Libraries

| Library Change | Potentially Affected CSP Directives | Regression Test |
| --- | --- | --- |
| SDK loads new JS file from CDN | `script-src`, SRI, `crossorigin` | Valid script loads, untrusted script blocked |
| Bundler changes runtime chunks | `script-src`, dynamic imports, caching | Lazy routes load in clean/warm contexts |
| Analytics SDK adds beacon/fetch | `connect-src`, `img-src` | Only approved telemetry endpoints succeed |
| Payment widget embeds iframe | `frame-src`; `frame-ancestors` of embedded page | Trusted payment frame runs, untrusted frame blocked |
| Auth SDK changes form POST/redirect | `form-action`, navigation flows, cookies | Valid OAuth/login redirects work, untrusted actions fail |
| UI editor injects inline styles | `style-src`, `style-src-attr` | Components render cleanly without global relaxation |
| SDK uses inline handlers or `eval` | `script-src-attr`, `unsafe-eval` | Refactor/upgrade; never unconditionally accept `unsafe-inline`/`eval` |
| Web worker / WASM loader | `worker-src`, `script-src`; browser-specific eval rules | Valid workers start, other sources blocked |
| New font/icon CDN | `font-src`, `img-src`, `style-src` | Fonts/icons load without wildcards |
| OAuth/social iframe login | `frame-src`, third-party cookie policy | Browser allows/blocks accurately, clear fallback |
| Service worker change | `worker-src`, caching, app shell | SW registration + updates; rollback tests |
| Third-party CSS background images | `style-src`, `img-src` | Assets load without opening data exfiltration |
| Dynamic script injection | `script-src`, nonces/hashes, `strict-dynamic` | Only trusted bootstraps load allowed scripts per policy |

Opening **all HTTPS sources** or `'unsafe-inline'` to patch a vendor error severely weakens security. Consider self-hosting, version pinning, iframe sandboxing, BFFs, or replacing the library.

### 9.3. Nonces, Hashes, and Caching Form a Single Deployment Contract

When HTML uses inline scripts with a CSP nonce:

~~~http
Content-Security-Policy: script-src 'nonce-<fresh-per-response-value>'; object-src 'none'; base-uri 'self'
~~~

Markup in the same response:

~~~html
<script nonce="<same-fresh-per-response-value>">
  window.startApplication();
</script>
~~~

Placeholders above are **not real nonces**. Use a CSPRNG to generate a **fresh nonce per HTML response**, matching between the header and script element. Never hardcode nonces in bundles or shared-cache nonce-rendered HTML across users on a CDN. A bundler upgrade switching from external scripts to inline bootstrap invalidates prior policies — that is a **reviewable change impact**.

For **hash-based CSP**, hashes must match the **exact delivered bytes** of the authorized script. Whenever a bundler/minifier alters output, old hashes break. Hashes fit immutable inline snippets provided the build pipeline computes and updates them reliably.

**Never manage dynamic nonces purely in client JavaScript**, as browsers enforce CSP from the HTTP response header. Test against live HTML bytes + headers on the same response through the CDN/gateway.

### 9.4. strict-dynamic and Trust Propagation

In CSP3, **`strict-dynamic`** extends trust from a validly nonced/hashed script to scripts it loads dynamically in supporting browsers. This lets bundlers/third-party loaders operate without listing every host, **while amplifying the privilege of trusted bootstrap code**.

Regression reviews must verify:

- Has the bootstrap script been reviewed, and can it be remotely updated by third parties?
- Does the loader let untrusted inputs determine script URLs?
- Is the fallback source allowlist appropriate for browsers lacking `strict-dynamic`?
- How do target browsers handle dynamic imports and non-parser-inserted scripts under the live policy?
- Does an untrusted script fixture remain blocked on target browsers?

**`strict-dynamic` does not make third-party libraries safe.** If a trusted script is compromised, it can load malicious code under the policy's granted trust. Assess supply-chain trust independently of CSP syntax.

### 9.5. SRI Pins Bytes, Not Replacing CSP

For static external scripts, **Subresource Integrity (SRI)** lets browsers reject contents that deviate from the approved digest:

~~~html
<script
  src="https://static.example.com/vendor/widget-v1.js"
  integrity="sha384-<build-generated-digest>"
  crossorigin="anonymous"
  defer
></script>
~~~

The digest is a **placeholder**, not a usable value. Builds must hash the **exact distributed bytes**. If a vendor/CDN mutates file contents at an unchanged URL, browsers reject the script — a **valid fail-closed outcome** requiring controlled version updates.

For cross-origin scripts/styles, verify **CORS headers** required by SRI + `crossorigin` against real public CDNs. SRI does not protect dynamically loaded code lacking integrity attributes, nor does it block malicious code **already inside an approved artifact**.

A regression suite should test:

1. Valid digest loads the legitimate asset and components work.
2. Wrong digest or synthetic corrupted asset is rejected by the browser.
3. CDN caches/proxies do not silently alter bytes or `content-encoding` in ways that break integrity checks.
4. Exact sources remain governed by CSP `script-src`; SRI does not replace CSP.
5. Full vendor script bodies are never dumped into logs or CI artifacts needlessly.

### 9.6. CSP Report-Only Differs from Enforce

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; report-uri /__security/csp-report
~~~

A Report-Only candidate **only reports** its own violations without blocking resources (unless **another Enforce policy** blocks them). Regression suites should test:

- **Enforce:** an inline script fixture without nonce/hash is genuinely blocked.
- **Report-Only:** the candidate emits reports without blocking when no matching Enforce baseline blocks it.
- **Two headers:** active Enforce and candidate Report-Only work independently without accidentally creating two Enforce headers.
- **Collector:** supports `application/csp-report` (`report-uri`) and `application/reports+json` (Reporting API) if target browsers use `report-to`.
- **Privacy:** never persists raw `documentURL`/`blockedURL`/`referrer`/`script-sample` or `Cookie`/`Authorization`.

CSP reports are **untrusted input** easily forged by clients; zero reports never proves CSP safety if collectors or browsers fail to send them. Combine **browser execution fixtures + collector canaries** as proof.

## 10. Third-Party Integrations: Minimize Privilege Instead of Adding Wildcards

### 10.1. Assessing Vendors by Attack Surface

A third-party script executing in the document origin can manipulate the DOM and call APIs with the user's browser privileges. Even with `HttpOnly` session cookies, **a malicious same-origin script can issue authenticated requests on the user's behalf**. That is why CSRF protection never solves XSS, and CSP never guarantees approved scripts are benign.

For every integration, ask:

| Question | Risk-Reducing Choice |
| --- | --- |
| Must the script run in the main DOM? | Prefer sandboxed iframes or server-side integrations |
| Can the vendor update remote assets unannounced? | Pin versions, use SRI, or self-host where licensing/architecture allow |
| Does the script need tokens/cookies? | Never expose secrets in JS config; minimize privileges |
| How many hosts must the vendor reach? | Allowlist exact origins; scope policies by route where feasible |
| What permissions does an iframe need? | Minimal `sandbox` tokens, strict `postMessage` origin validation |
| What data does the vendor exfiltrate? | Data-flow inventory and privacy review |
| How do browsers handle blocked third-party cookies? | Design redirects, BFFs, or first-party flows cleanly |
| Does CSP block inline code or `eval`? | Upgrade SDK/refactor rather than enabling `unsafe-inline`/`eval` |
| Is there dynamic injection or a tag manager? | Audit loader privileges and runtime dependencies |
| What if the vendor goes down? | Timeouts, fallbacks, and impact-appropriate fail-closed/fail-safe behavior |

### 10.2. postMessage Between Iframes and the Application

A payment iframe SDK may communicate outcomes via `window.postMessage`. Post-upgrade regressions must check **origin validation** and schemas:

~~~javascript
// Illustrative snippet; must pair with real validation and state machine.
const approvedOrigin = "https://pay.example.net";

window.addEventListener("message", (event) => {
  if (event.origin !== approvedOrigin) return;
  if (!event.data || event.data.type !== "PAYMENT_RESULT") return;

  // Never trust event.data solely because origin matches.
  // Validate schema, correlation ID, expected state;
  // verify payment outcome against server-side provider API.
  const { status } = event.data;
  if (status !== "SUCCESS" && status !== "FAILED") return;
  handlePaymentUiStatus(status);
});
~~~

`handlePaymentUiStatus` is an **application-defined placeholder**. **Never treat `postMessage` as proof a payment completed**; the backend must verify payment status directly with the trusted provider. Test messages from **untrusted origins** and malformed schemas to confirm zero state mutation.

When specifying `targetOrigin` when sending messages, use the **exact approved origin** whenever possible rather than defaulting to `'*'` for "new SDK compatibility". SDK updates changing iframe origins must go through security review.

### 10.3. Iframe sandbox and frame-ancestors Have Distinct Roles

- **`frame-src`** (on parent document) controls **which origins** an iframe can load.
- **`frame-ancestors`** (on embedded document) controls **which parent pages** can embed that document.
- **`sandbox`** on the `<iframe>` restricts capabilities of embedded content, selectively relaxed via approved tokens.
- **`X-Frame-Options`** is the legacy clickjacking header on embedded responses and does not cover every CSP `frame-ancestors` case.
- **CORS** does not govern iframe embedding or `postMessage` trust; each mechanism has distinct semantics.

A payment widget update may require a new `frame-src`, yet never justifies letting arbitrary pages frame admin HTML. Test trusted vs untrusted parents separately alongside trusted vs untrusted frames.

### 10.4. Governing Scripts via Policy and Supply Chain

A dependency loaded by a tag manager can change without any PR. Never rely solely on `package-lock.json`. Maintain:

- Inventory of remote script URLs, source origins, and owners.
- Vendor contracts covering updates/versioning, change notices, and rollbacks.
- CSP Enforce + negative fixtures, plus optional SRI/self-hosting where feasible.
- Monitoring for JS errors, asset failures, unexpected CSP violations, and network destinations at the **source-class** level.
- Exception review deadlines and an exit plan if vendor risk becomes unacceptable.
- Zero automatic CSP allowlist updates driven by client-forged reports.

## 11. HSTS, Security Headers, HTTP Firewalls, and CDNs After Library Changes

### 11.1. Response Headers Can Change at the CDN Even When Spring Is Untouched

An SPA upgrade often pairs with a CDN deploy changing HTML cache keys or origin routing. Inspect protective headers on the **final HTML response**:

| Control | Where to Observe | Possible Regression |
| --- | --- | --- |
| `Content-Security-Policy` | Public HTTPS HTML document | Stripped, duplicated Enforce, accidentally Report-Only |
| `Strict-Transport-Security` | Public HTTPS origin | Missing HSTS or altered `max-age` |
| `X-Content-Type-Options` | Static assets and APIs per contract | MIME-sniffing protection dropped |
| `Referrer-Policy` | HTML/redirect responses | Excess referrer URL leakage |
| `frame-ancestors`/`X-Frame-Options` | Sensitive HTML documents | Clickjacking exposure or broken embedding |
| `Cache-Control` | HTML, token bootstrap, authenticated APIs | Stale app shells/session tokens or shared caching |
| `Set-Cookie` | Auth responses via gateway | `Domain`/`Path`/`Secure`/`HttpOnly`/`SameSite` rewritten |

**Never use a localhost HTTP request to prove HSTS at the public HTTPS edge.** Browsers process HSTS only over secure transport; `max-age` has long-lasting effects, and `includeSubDomains`/preload require domain inventories and approvals.

### 11.2. Caching, Service Workers, and Mismatched Frontend Builds

Test states:

~~~text
A. Fresh browser context, empty cache, release N
B. Warm context + existing service worker, upgrade N -> N+1
C. Background tab old bundle + server N+1
D. CDN partial rollout: HTML N+1, JS chunk N
E. User logs in before upgrade, logs out after upgrade
F. Login response rotates session; stale offline app retries POST
~~~

Do not test only clean browsers. **Warm reloads**, offline/online transitions, tab restores, and service-worker activations alter asset load orders, token state, and request targets.

In Playwright, **`serviceWorkers: "block"`** helps keep network interception deterministic, yet **if production uses service workers, maintain a dedicated suite testing them live**. HAR interception has limitations on service-worker-handled requests; never treat mock-network passes as proof of production cache behavior.

### 11.3. URL Encoding and HTTP Firewalls

A frontend router or URL library can change how slashes, semicolons, percents, backslashes, or path parameters are encoded. On Servlet, **`StrictHttpFirewall`** can reject requests with **`RequestRejectedException`** before reaching MVC controllers. Any "fix" using **`setAllowUrlEncodedSlash(true)`** or **`setAllowSemicolon(true)`** must be treated as a security policy exception and tested for authorization matcher bypasses.

When testing:

1. Use approved **synthetic URL cases**; never record raw user URLs.
2. Compare normal route success against encoded/dot-segment variants rejected per contract.
3. Verify **gateway → Servlet container → `FilterChainProxy` → controller** handle paths consistently.
4. With multiple `SecurityFilterChain`s, encoded variants must never jump into a weaker chain.
5. On WebFlux, test the HTTP server/parser/gateway and `SecurityWebFilterChain`; **never describe it as using Servlet `StrictHttpFirewall`**.
6. Never assume every HTTP 400/403 is the firewall: WAFs, JSON validation, CSRF, and authorization emit similar statuses.
7. Never relax server/firewall parsing globally just to silence one legacy client; fix the URL contract first.

### 11.4. Third-Party SDKs Must Not Alter HTTP Method Semantics

An SDK may introduce POST form redirects, `PUT`/`PATCH`, method-override headers, or new content types. Review:

- Which new HTTP methods, `Content-Type`s, and headers trigger preflights?
- Is the request a state mutation requiring CSRF?
- Does endpoint authorization/policy check the method properly?
- Does the gateway/WAF rewrite methods/paths or block `TRACE`?
- Is a 405/400 a route-contract error rather than "firewall CSRF protection"?
- Can retry policies create duplicate side effects?
- Do synthetic negative tests confirm requests cannot hit the wrong security chain?

## 12. Browser E2E with Playwright: Verifying Real Behavior

### 12.1. Test Environment Architecture

A browser regression suite needs:

- **Frontend HTML** served over production-like HTTPS/CDN/proxy.
- **Servlet or WebFlux backend** with real CSRF/sessions/security chains.
- **Synthetic accounts and test records**, never real users or payments.
- **Vendor sandboxes** for payment/OIDC, clearly separated from contract mocks.
- **Browser engines** (Chromium, Firefox, WebKit) at pinned versions/revisions.
- **Evidence scrubbing**: zero `Cookie`, `Authorization`, CSRF tokens, or PII-bearing URLs in shared traces/HARs.
- **Policy revisions**: frontend build, backend, CSP/CORS, cookies, service worker, and CDN/gateway.

### 12.2. Illustrative Playwright Test Config

~~~typescript
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e/security",
  fullyParallel: false,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"]],
  use: {
    baseURL: process.env.STAGING_APP_URL ??
      "https://staging-app.example.com",
    ignoreHTTPSErrors: false,
    trace: "off",
    screenshot: "off",
    video: "off"
  },
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"] } },
    { name: "firefox", use: { ...devices["Desktop Firefox"] } },
    { name: "webkit", use: { ...devices["Desktop Safari"] } }
  ]
});
~~~

This configuration is illustrative, not a mandate to keep traces off everywhere. Traces/screenshots/videos **can capture credentials, tokens, and URL PII**; enable them only under controlled debugging with test accounts, retention limits, and policy-compliant access control.

For tests needing deterministic route/HAR mocking, Playwright can block service workers via `serviceWorkers: "block"`. Yet whenever production ships a service worker, run a **separate suite with service workers enabled** to test caching, updates, and offline recovery.

### 12.3. Positive E2E Login and First POST

~~~typescript
import { test, expect } from "@playwright/test";

// Real staging login and order form. Never print credentials/tokens.
test("login and first order POST still work", async ({ page }) => {
  await page.goto("/login");

  await page.getByLabel("Email").fill("test-user@example.com");
  await page.getByLabel("Password").fill(
    process.env.E2E_TEST_PASSWORD ?? "");
  await page.getByRole("button", { name: "Sign in" }).click();

  await expect(page.getByTestId("user-menu")).toBeVisible();

  await page.goto("/orders/new");
  await page.getByLabel("SKU").fill("P100");
  await page.getByLabel("Quantity").fill("1");
  await page.getByRole("button", { name: "Create order" }).click();

  await expect(page.getByTestId("order-created")).toBeVisible();
});
~~~

Use staging test accounts and passwords from CI secret managers. This proves only the **positive flow**, not that CSRF stays enforced: pair it with **negative `MockMvc`/`WebTestClient` + real browser/API tests** for POSTs missing/wrong tokens and business side-effect assertions. Never publish screenshots or network traces holding credentials as default artifacts.

### 12.4. CSP Enforce Tests Must Use Fixtures Inside Real HTML

To verify CSP blocks inline scripts, create a **staging-only document** served under CSP Enforce:

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>CSP regression fixture</title>
</head>
<body>
  <div id="fixture-ready">CSP fixture</div>
  <script>
    // No nonce/hash; lives solely on the test route.
    window.__UNAPPROVED_SCRIPT_EXECUTED__ = true;
  </script>
</body>
</html>
~~~

Playwright test:

~~~typescript
import { test, expect } from "@playwright/test";

test("unapproved inline script cannot execute", async ({ page }) => {
  await page.goto("/__test/csp-inline", {
    waitUntil: "domcontentloaded"
  });

  await expect(page.locator("#fixture-ready")).toBeVisible();

  const executed = await page.evaluate(
    () => Boolean((window as any).__UNAPPROVED_SCRIPT_EXECUTED__)
  );
  expect(executed).toBe(false);
});
~~~

**Never use `page.evaluate` to inject a script as a negative CSP fixture**: automation context executes differently from parser-inserted scripts. Here `page.evaluate` **merely reads whether the HTML fixture's script set the flag**, accurately testing document script behavior. Under **Report-Only**, the script runs unless another Enforce baseline blocks it, so test both policies separately.

### 12.5. Header Contract on Public HTML Responses

~~~typescript
import { test, expect } from "@playwright/test";

test("public HTML has approved CSP baseline", async ({ page }) => {
  const response = await page.goto("/");
  expect(response).not.toBeNull();

  const headers = (response as NonNullable<typeof response>).headers();
  const csp = headers["content-security-policy"] ?? "";

  expect(csp).toContain("object-src 'none'");
  expect(csp).toContain("base-uri 'self'");
  expect(csp).toContain("frame-ancestors 'none'");
});
~~~

If `/` redirects, target the **exact HTML document**. Header presence alone does not prove enforcement — pair with negative fixtures. A same-domain JSON API emitting CSP never substitutes for policy on CDN-served HTML from another host.

### 12.6. Verify CSRF Header Presence Without Storing Token Values

~~~typescript
import { test, expect } from "@playwright/test";

test("browser sends CSRF header name", async ({ page }) => {
  let headerNamePresent = false;

  page.on("request", (request) => {
    if (request.method() !== "POST") return;
    if (!new URL(request.url()).pathname.endsWith(
        "/api/browser/orders")) return;

    // Store only a boolean; never log or attach headers.
    const names = Object.keys(request.headers())
      .map((name) => name.toLowerCase());
    headerNamePresent = names.includes("x-csrf-token")
      || names.includes("x-xsrf-token");
  });

  // Requires logging in and preparing a real order flow in staging.
  await page.goto("/orders/new");
  await page.getByRole("button", { name: "Create order" }).click();

  await expect(page.getByTestId("order-created")).toBeVisible();
  expect(headerNamePresent).toBe(true);
});
~~~

This assumes a logged-in user and valid form; add appropriate setup fixtures in real projects. It confirms only **header-name presence**, not that the value matches the server's expected token. Never print full `request.headers()` to the console.

### 12.7. Payment SDK Browser E2E and postMessage

A payment-iframe regression suite should verify:

- Trusted provider iframes load per CSP **`frame-src`**; untrusted frames are blocked.
- Browser third-party cookie restrictions do not cause login/payment loops; fallbacks are tested.
- `postMessage` from **untrusted origins** or invalid schemas never mutates app state.
- The app never treats client `postMessage` `SUCCESS` as confirmed payment; the backend verifies with the provider.
- Vendor timeouts/errors and retries/idempotency create zero duplicate side effects.
- When an SDK changes domains, no wildcard CSP/CORS is added without review.
- Vendor sandbox smoke tests remain distinct from mocked contract tests to catch integration drift.

### 12.8. Service Worker, Cache, and Rollback Tests

~~~text
Clean browser:
  New HTML + new bundle -> CSRF/CORS/CSP flows PASS

Warm browser:
  Old service worker + cached assets -> update safe

Two tabs:
  Tab A old session/token, Tab B login/logout -> state consistent

Partial CDN deploy:
  HTML revision N+1 + stale chunk N -> recovery defined

Offline/online:
  No stale CSRF bootstrap replay; unsafe POST not blindly retried

Rollback:
  Known-good HTML/bundle/CDN policy remains fetchable
~~~

Test with **service workers both enabled and disabled** if production uses SWs. HAR mocks may miss SW-intercepted requests; never treat mock-network passes as proof of live production caching.

## 13. Compatibility Matrix: Browsers, Sessions, Frontend/Backend, and Vendors

### 13.1. Do Not Blindly Run the Entire Cartesian Product

The product of browser × device × auth × SDK × region × cache × frontend/backend versions explodes quickly. Prioritize by threat model and blast radius:

| Dimension | Required Coverage | When to Expand |
| --- | --- | --- |
| Browser engine | Chromium, Firefox, WebKit | Vendor uses specialized APIs or Safari/WebView bugs appear |
| Auth state | Anonymous, authenticated, expired, logged out | Auth SDK or session policy changes |
| Session mechanism | Browser cookies, Bearer-only | HTTP client or hybrid auth changes |
| Frontend cache | Clean, warm SW, stale tab | Bundler/SW/CDN changes |
| Frontend revision | Old, new, rollback candidate | Rolling deploys and canaries |
| Backend revision | Old/current, canary/new | Spring Security/API contract changes |
| Third-party | Mock, vendor sandbox, forced error | Payment/login widget updates |
| Origin | Same-origin, trusted cross-origin, untrusted | CORS/frame/redirect changes |
| CSP | Enforce baseline, Report-Only candidate | Script/iframe changes |
| Network | Fast, slow, offline → online | Retry/token-refresh changes |
| Gateway | Direct real server, public HTTPS edge | Path/Host/TLS rewrites |
| Region | Main, canary region | CDN/edge config drift |
| Authorization | User with vs without role/object access | Shared UI/API route changes |

**Pairwise coverage** trims low-risk combinations. Critical combinations needing explicit tests: **new frontend + old backend**, **old frontend + new backend**, **old tab + logout**, **vendor SDK + CSP Enforce**, **stale service worker + login**, and **untrusted `Origin` + credentials**.

### 13.2. Define Backward-Compatibility Windows Before Deployment

During rolling deploys, browsers may keep an old frontend revision for hours after a new API ships:

~~~text
Front-end N -> Back-end N: PASS
Front-end N+1 -> Back-end N: PASS if rollout is non-atomic
Front-end N -> Back-end N+1: PASS while old tabs stay open
Front-end N+1 -> Back-end N+1: PASS
Rollback Front-end N -> Back-end N: PASS
~~~

If a compatibility window cannot be supported, design **version negotiation or a safe hard-refresh/re-login strategy** backed by proof no in-progress user input is lost. Never fix version skew by loosening CORS or disabling CSRF.

### 13.3. Evidence Tagged with Scope, Build, and Policy Revisions

~~~json
{
  "testId": "csrf-first-post-after-login",
  "frontendBuild": "web-r52",
  "backendBuild": "api-r88",
  "browserEngine": "chromium",
  "springSecurityVersion": "resolved-build-version",
  "cspPolicyRevision": "csp-v11",
  "edgePolicyRevision": "edge-v6",
  "environment": "staging",
  "outcome": "PASS"
}
~~~

In live CI, record exact **resolved versions/digests** instead of placeholders. Never attach tokens, cookies, full HARs, request bodies, or user emails. Passing tests missing version/revision tags quickly become stale evidence.

### 13.4. A Screenshot Does Not Prove Security

A screenshot showing "checkout succeeded" does not prove untrusted scripts/frames are blocked by CSP, tokenless POSTs are denied, authorization holds, untrusted CORS origins cannot read responses, or cookie/HTTPS policies are intact. Every evidence record needs **invariant ID, environment, revisions, positive/negative outcome, and owner**.

## 14. Privacy-Safe Telemetry After Frontend or SDK Upgrades

### 14.1. HTTP Statuses Differ from Confirmed Security Reasons

A **403** can come from CSRF, authorization, WAF, or gateway. A **400** can come from `StrictHttpFirewall`, Servlet containers, JSON parsers, or validation. CSP violation reports can come from browsers, extensions, or forged clients.

Never build a `security_attacks_total` counter from every 400/403. Separate:

~~~text
http_requests_total
  source=edge | application
  status_class=2xx | 3xx | 4xx | 5xx

http_security_decisions_total
  control=csrf | authn | authz | firewall | cors | waf
  reason=finite_reason_code
  decision=allowed | denied | error
  evidence=confirmed | inferred | unclassified

browser_flow_outcomes_total
  flow=login | first_post | checkout | logout
  result=success | failure
  frontend_revision=...
~~~

This is a **proposed metric schema**, not built-in Spring Security metrics. Tag **`confirmed` CSRF** only with proof from the exact `CsrfFilter`/`CsrfWebFilter` rejection path; when only `status=403` is known, use `unclassified`.

### 14.2. CSP Reports and HTTP Debug Logs Can Leak Secrets

CSP reports can include:

- `document-uri`/`documentURL` and `blocked-uri`/`blockedURL` with queries/IDs.
- `referrer`, `original-policy`, and `source-file`.
- `script-sample`/`sample` when `report-sample` is enabled.
- `user-agent`, status, and line/column enabling fingerprinting.
- Forged payloads from non-browser clients.

Security logs can also leak **CSRF tokens, `JSESSIONID`, `Authorization`/JWTs, refresh tokens, emails/passwords, and raw bodies**.

Never persist raw reports. Collectors must **bound body/batch/nesting/rates** and keep only **`route_group`, `directive`, `source_class`, `disposition`, and trusted `policy_revision`** before emitting metrics/logs. Never print `exception.getMessage()` on `RequestRejectedException` as it may embed raw URIs.

**Never assume hashing tokens/PII makes data safe**; hashes remain tracking identifiers. Never use user IDs, IPs, request IDs, full URLs/queries, or untrusted Origins/Hosts as Prometheus labels.

### 14.3. Dashboards Must Track Deployment Revisions

Monitor:

1. **Login success, first unsafe POST success, checkout success** by frontend/backend revision.
2. **Confirmed CSRF denial rate** by route group and auth stage; never infer malice from one request.
3. **CORS preflight pass/fail** by allowed-origin class and header/method group.
4. **CSP Enforce vs Report-Only violations** by directive/source class.
5. **Asset load/SRI/CSP failures** for JS chunks and vendor SDKs per frontend build.
6. **Session/cookie errors**: logout loops, expiries, browser families.
7. **Authorization**, **firewall**, and **WAF** rejections separately.
8. **Public HTTPS header contract**: CSP, HSTS, cookie attributes, and `Cache-Control`.
9. **Collector health**: ingest/drop rates, parser errors, and rate limits.
10. **Synthetic negative probe PASS/FAIL** alongside legitimate business flow success.
11. **Policy/config drift** across canary/control, CDN regions, gateways, and Spring Security BOMs.

Never equate **rising CSP reports = rising XSS attacks**; spikes often reflect script updates, extensions, or report spam.

### 14.4. Rates Require Proper Denominators

Example:

\[
\text{CSRF deny rate}
=
\frac{\text{unsafe protected requests rejected by CSRF filter}}
{\text{unsafe requests to protected routes}}
\]

Using total CDN requests (including static assets, `OPTIONS`, and WAF rejections) as the denominator hides broken routes. Account for sampling rates and sample sizes when comparing canary vs control.

An upgrade may coincide with **403s spiking from scanners** while checkout stays healthy, or **403s ticking up slightly** while breaking checkout for all WebKit users. Alerts must weigh **route criticality + user-flow SLOs**, not raw error counts alone.

### 14.5. Synthetic Privacy Canary

In staging, inject a **dummy** secret string like `CANARY_DO_NOT_PERSIST` into a synthetic CSP report's query and script sample, then inspect:

- Gateway/WAF logs, app logs, background queues, retries/DLQs, and APM.
- Trace attributes/baggage and metric exemplars.
- CI/test attachments, HARs, screenshots, and vendor monitoring.
- Dashboard exports or object storage per test procedures.

If the canary appears outside permitted transient memory, the gate **FAILS** and must be fixed before production rollout. Never inject real JWTs, `JSESSIONID`, or real CSRF tokens into telemetry to test redaction.

## 15. CI/CD Gates, Canaries, and Rollbacks After Frontend/SDK Upgrades

### 15.1. Pipeline from Change Impact to Evidence

~~~mermaid
flowchart TD
    A["Frontend / third-party dependency change"] --> B["Lockfile, asset/vendor inventory"]
    B --> C["SCA + provenance + static contract tests"]
    C --> D["MockMvc / WebTestClient security negative tests"]
    D --> E["Real HTTP server + gateway contract"]
    E --> F["Browser E2E clean/warm/auth/vendor"]
    F --> G["Public HTTPS CSP/CORS/HSTS/cookie probes"]
    G --> H["Canary + synthetic security tests + business metrics"]
    H --> I{"Security and business gates PASS?"}
    I -->|Yes| J["Promote"]
    I -->|No| K["Stop / investigate / rollback"]
    J --> L["Post-release drift monitoring"]
~~~

Pipeline stage groups:

~~~yaml
stages:
  - dependency-provenance
  - frontend-contract-and-unit
  - spring-security-integration
  - browser-e2e-fast
  - real-server-and-edge
  - vendor-sandbox-smoke
  - canary-security-and-business-probes
  - promote-or-rollback
~~~

This is **CI pseudocode**, not syntax for any specific CI provider. Real projects must attach approved commands, permissions, artifact rules, and secrets per stage. High-risk changes must run negative tests **before merge**, not solely post-deploy.

### 15.2. Mandatory Security Stop Gates

Halt or roll back immediately if:

- Cookie-auth browser POST **missing CSRF still mutates state**.
- A Bearer-only route begins accepting **cookie-only credentials** against design.
- Credentialed CORS grants access to an **untrusted `Origin`**.
- CSP Enforce disappears from public HTML or an untrusted inline/external script fixture executes.
- CSP blocks a valid SDK causing **widespread login/checkout critical-flow failures**.
- Session cookies lose `Secure`/`HttpOnly` or undergo unreviewed scope changes.
- Encoded/normalized URL variants **bypass authorization/`SecurityFilterChain`**.
- Public-edge HSTS/CSP/cookie policies diverge from approved revisions.
- Tokens or PII appear in logs/APM/CSP report storage.
- Service workers or rollbacks cause stale browsers to call incompatible APIs on sensitive flows.
- Session/token rotation or auth redirects drive failure rates past gate thresholds with sufficient sample size.

You do not automatically roll back solely because **CSP Report-Only warnings** rose if verified as noise and Enforce/business contracts pass. Yet a single **failed negative security invariant** is enough to block promotion without waiting for 403 rates to climb.

### 15.3. Canaries Must Run Both Positive and Negative Probes

| Security | Business |
| --- | --- |
| Synthetic CSRF negative POST stays denied | First POST after login succeeds |
| Unapproved CSP fixture stays blocked | JS bundles / payment SDK work |
| Trusted/untrusted CORS contracts hold | SPA data loads with zero CORS errors |
| Session cookie attributes remain accurate | Login/logout free of loops |
| HTTP firewall path variants rejected | Normal link routing works |
| Security logs store zero tokens/PII | API latency/error budgets met |
| Public HTTPS headers/policy revisions align | Static assets / load times stable |

Canaries need a control cohort and observation windows matched to browser diversity. A **confirmed broken security invariant** halts immediately; UX degradation weighs user impact, confidence, and pre-defined thresholds.

### 15.4. Rollback Is a Compatible Version Bundle

~~~text
frontend_HTML_build
javascript_chunk_manifest_and_SRI
service_worker_version
backend_artifact_and_spring_security_BOM
CSRF_repository_and_request_handler
CSP_Enforce_and_Report_Only_policy_revision
CORS_session_cookie_policy
gateway_WAF_CDN_routing_revision
vendor_sdk_version_or_known_good_endpoint
synthetic_evidence_bundle
~~~

Rolling back only the Java backend while leaving new CDN HTML/service workers/CSP in place may fail to resolve issues. Rolling back the frontend when a new backend altered token contracts can worsen 403s. After rolling back, re-run **positive user flows**, **negative CSRF/authz/CSP probes**, browser cookie/CORS checks, and public HTTPS edge checks — healthy pods alone are insufficient.

### 15.5. Third-Party Exceptions Need Scope and Expiry

When a vendor SDK temporarily requires a new CSP host, `frame-src`, or CORS origin:

- Document vendor, purpose, trust boundary, exact origin, route scope, and owner.
- Use only a **bounded allowlist**, never wildcards just to silence errors.
- Define expiry, sunset plan, and rollback artifact/policy.
- Provide positive/negative browser tests and vendor sandbox evidence.
- Monitor CSP Enforce violations and legitimate flow rates post-canary.
- Re-review whenever the SDK/domain changes; never auto-renew indefinitely.

CSP reports are low-trust input and never justify auto-adding hosts to allowlists.

## 16. Runbooks for Diagnosing Regressions After Frontend/SDK Releases

### 16.1. Runbook A — Login Succeeds Yet First POST Returns 403

**Symptoms:** After upgrading an HTTP client or auth SDK, the first POST post-login hits 403.

1. Confirm the **exact rejecting layer**: `CsrfFilter`/`CsrfWebFilter`, authorization, or WAF/gateway. A 403 does not prove CSRF by itself.
2. Compare frontend/backend releases, CSRF repository/request handler, and session cookie policies.
3. Verify `GET` token bootstrap succeeds, materializes the token, sets `Cache-Control: no-store`, and shares the same session.
4. Check whether login/logout clears stale tokens and whether the SPA fetches a fresh token after auth transitions.
5. Check raw XSRF cookies vs XOR-masked handlers, header names, and cookie host/path scopes.
6. Check `OPTIONS` preflights; if actual POST never fired, it is a CORS issue rather than POST CSRF.
7. Reproduce with a staging test user without pasting tokens/cookies into tickets.
8. If critical flows break, halt rollout or roll back the known-good frontend/backend tuple.
9. Re-verify **tokenless/wrong-token POSTs fail with zero side effects** alongside valid POST success.
10. Lock in a CI regression test so it cannot recur.

### 16.2. Runbook B — CSP Blocks Payment SDK or Dynamic Chunks

1. Inspect CSP Enforce and Report-Only at the **HTML document origin**, not just API responses.
2. Identify which `script`/`frame`/`connect`/`style` directive blocked; filter out browser-extension noise.
3. Compare frontend build/bundler/vendor revisions against the CSP policy version.
4. For nonces/hashes, confirm HTML response and CSP header match the same revision; never reuse nonces across cached HTML.
5. On SRI failures, verify asset bytes/digests and CDN caching rather than blindly deleting `integrity`.
6. Run browser sandbox positive payment flows and negative untrusted script/frame fixtures.
7. Prefer self-hosting, version pinning, or refactoring sources; allowlist reviewed exact hosts only when necessary.
8. Never add `unsafe-inline`, `unsafe-eval`, or wildcards to "save" an SDK without a threat review.
9. Roll back the compatible frontend/CSP/vendor tuple during checkout outages.
10. Re-confirm the collector persists zero raw URLs/samples and dashboards never confuse Report-Only with Enforce.

### 16.3. Runbook C — Browser Reports CORS Errors After Changing HTTP Client

1. Check whether `OPTIONS` precedes POST, along with exact preflight status and allow headers.
2. `OPTIONS` **carries no session cookie**, so auth redirects or 401s on `OPTIONS` signal CORS/filter-order bugs.
3. Compare frontend `Origin`, API origin, and new `Content-Type`/custom headers.
4. Inspect CORS allowlists in the right Servlet/Reactive stack and at the public gateway, not a bean from the wrong stack.
5. Check frontend `credentials: include`/`same-origin` settings and browser cookie blocked reasons.
6. Once `OPTIONS` passes, test actual POSTs with cookies and valid CSRF tokens.
7. Negative-test that untrusted Origins still get zero credentialed access.
8. Never turn on wildcard `Allow-Origin` with credentials or disable CSRF.
9. Add a real-browser contract test for the new HTTP client version.

### 16.4. Runbook D — Failures Isolated to One Browser or After Long Idle

1. Group by browser family, frontend build, route group, and auth stage.
2. Inspect `SameSite`, `Secure`, `Domain`/`Path`, and third-party cookie policies in real browsers.
3. Check session timeouts, token refreshes, multi-tab logouts, and history restores.
4. Compare warm vs fresh service-worker app shells, stale chunks, and offline recovery.
5. Check CSP `connect-src`/SRI load failures if token bootstrap failed to execute.
6. Never conclude from passing Postman/curl calls: they skip browser CSP/CORS/`SameSite`.
7. Reproduce across clean/warm browser contexts and exact browser versions.
8. If regressions cause outages, roll back the compatible frontend/SW/edge policy rather than needlessly widening cookie scopes.

### 16.5. Runbook E — Third-Party Script Changes Host or Remote Asset

1. Record exact vendor, integration purpose, remote asset version/URL, and policy revision.
2. Evaluate dependency trust/provenance and vendor change notices.
3. Check CSP sources, script nonces/hashes, `strict-dynamic`, SRI, and asset CORS responses.
4. Audit whether the updated script opens unreviewed connections, iframes, or form actions.
5. Test legitimate SDK flows alongside blocked untrusted resources.
6. Never auto-add hosts from CSP reports; payloads can be forged.
7. If version control is lacking, evaluate self-hosting/version pinning, sandboxing, or origin isolation.
8. Conduct a security review before widening CSP/CORS, with owner, expiry, and rollback.

### 16.6. Runbook F — CDN/WAF/Path Rewrites Differ Across Regions

1. Compare frontend/CDN asset manifests, HSTS/CSP headers, gateway route revisions, and Spring Security BOMs.
2. Verify exact HTML origins, HTTPS schemes, and `X-Forwarded-*` trusted-proxy boundaries.
3. Reproduce synthetic requests through the public edge and directly against real servers.
4. For Servlet, inspect `StrictHttpFirewall`, `RequestRejectedException`, and `SecurityFilterChain` matching.
5. For WebFlux, inspect Reactor Netty/server parsers, `WebFilter`s, and gateway routing without calling it Servlet firewall.
6. Confirm URL-encoded/semicolon variants never bypass authz/CSRF.
7. If a canary region serves weaker policy, isolate it and restore known-good config.
8. Afterward, run edge synthetic probes, login/checkout, and negative security tests across all regions.

### 16.7. Runbook G — Security Telemetry Begins Persisting Tokens or PII

1. Immediately restrict the raw request/report/header capture source and lock down APM/SIEM access.
2. Never paste real secrets into chats/tickets; reference scrubbed request IDs.
3. Identify exposed data types: CSRF tokens, `JSESSIONID`, JWT/refresh tokens, reset links, personal URLs/script samples.
4. Audit ingress/WAF, app logs, traces, queues/DLQs, backups, and vendor exports.
5. If session/JWT credentials leaked, run revocation/rotation per incident policy; do not equate standalone CSRF tokens with full account takeover.
6. Fix logging with output allowlists, request-body capture off, and privacy-safe CSP collectors.
7. Verify retention/deletion across every sink and run synthetic canary tests.
8. Add a privacy regression gate for the upgraded SDK or monitoring library.

### 16.8. Runbook H — Regression Suite Passed Yet Production Fails

1. Verify the suite tested the **exact deployed artifact/revision/HTML origin** in production.
2. Look for mocks masking vendor-live behavior, network intercepts blind to service workers, mismatched browser versions, or overly simplistic test data.
3. Compare live gateway/CDN/CSP/CORS/cookie headers at the public edge.
4. Check compatibility between stale frontend tabs and new backends during rolling deploys.
5. Check whether telemetry sampling/drops, collector outages, or misclassified reasons hid signals.
6. Build a deterministic synthetic reproducer in staging along a public-edge-like path without dumping real credentials.
7. Add the **exact missing test**, not random extra assertions.
8. Fix root cause and pass both positive and negative invariants before re-promoting.

### 16.9. Quick Decision Tree

~~~mermaid
flowchart TD
    A["Regression after frontend/SDK change"] --> B{"Security negative invariant failed?"}
    B -->|Yes| C["Stop rollout / contain / rollback"]
    B -->|No| D{"Legitimate browser flow failed?"}
    D -->|Yes| E["Reproduce, inspect CORS/CSP/CSRF/cookie layer"]
    D -->|No| F{"External report/error spike?"}
    F -->|Yes| G["Classify CSP reports, WAF, scanners, telemetry health"]
    F -->|No| H["Continue canary + drift monitoring"]
    E --> I["Fix specific contract and re-run positive/negative tests"]
    G --> I
    C --> I
    I --> J["Update change-impact evidence and owner"]
~~~

Never turn this chart into an automatic "attack confirmed" oracle based on one HTTP status. One release can break CSRF for valid users at the exact moment bot scans spike WAF/403s.

## 17. Hands-On Exercises and Acceptance Criteria

### 17.1. Exercise A — HTTP Client Upgraded and CSRF Header Vanished

**Prompt:** A cookie-session SPA swaps its fetch wrapper library. Login succeeds, yet `POST /api/browser/orders` returns 403.

**Steps:**

1. Determine whether browsers actually send the POST or get blocked at CORS preflight.
2. Check CSRF header-name presence without printing token values.
3. Inspect session cookies, raw/XOR request handlers, and token bootstrap.
4. Write `MockMvc`/`WebTestClient` negative tests for tokenless POSTs.
5. Write browser positive tests for login → first POST.
6. Separate regressions from missing/stale tokens vs authorization denials.

**Pass when:** Frontend/contract is fixed instead of disabling CSRF; tokenless POSTs fail, valid POSTs succeed, and denied branches have zero side effects.

### 17.2. Exercise B — Auth SDK Changes Login Redirects

**Prompt:** A new SDK introduces cross-site redirects; browsers lose sessions or fail to refresh tokens after authentication.

**Steps:** Check `SameSite`/`Secure`/`Domain`/`Path` and trusted proxies, run Chromium/Firefox/WebKit, test auth session transitions, token B after login, and logout/multi-tab flows.

**Pass when:** Real cookies are confirmed sent, frontend refreshes tokens at the right point, session fixation is handled, and `HttpOnly` stays enabled on `JSESSIONID`.

### 17.3. Exercise C — UI Library Introduces Inline Scripts

**Prompt:** After upgrading a UI library, CSP Enforce blocks bootstrap code and a developer proposes enabling `unsafe-inline`.

**Steps:** Build a staging HTML fixture, prove un-nonced/un-hashed inline scripts are blocked, refactor to external scripts or proper nonces/hashes, and verify positive login/checkout.

**Pass when:** `unsafe-inline` is not opened origin-wide, and both positive and negative CSP browser evidence pass after remediation.

### 17.4. Exercise D — Vendor SDK Changes CDN URL

**Prompt:** A payment SDK loads assets from a new host and integrity checks fail.

**Steps:** Audit version/digest/provenance and HTTP asset responses, update SRI from verified bytes if warranted, and test CSP `script-src`/`frame-src`/`connect-src` and vendor sandbox.

**Pass when:** Trusted SDK loads, corrupted synthetic assets fail, zero wildcard hosts are added, and owner/rollback are recorded.

### 17.5. Exercise E — Iframe Provider Changes Origin and postMessage Contract

**Prompt:** A payment iframe moves origins and changes message payload fields.

**Steps:** Test `frame-src` allowlists, message origin/schema validation, mock untrusted messages, and server-side payment verification.

**Pass when:** UI never treats `postMessage` `SUCCESS` as server-side payment completion, untrusted origins cannot mutate state, and vendor sandbox flows pass.

### 17.6. Exercise F — SPA Moves API to Another Subdomain

**Prompt:** An app at `app.example.com` moves its API from same-origin to `api.example.com`.

**Steps:** Configure exact CORS origins/methods/headers/credentials, browser fetch `credentials: "include"`, token bootstrap, and cookie `Domain`/`Path`; test cookie-free `OPTIONS` and CSRF-protected actual POSTs.

**Pass when:** Trusted origins work, untrusted origins get zero credentialed access, and JS is not assumed to read host-only cookies cross-host.

### 17.7. Exercise G — Service Worker Caches Stale Bundle

**Prompt:** A long-open tab runs JS build N while the backend is at N+1; offline app-shell caching triggers CSRF 403s and chunk 404s.

**Steps:** Test clean/warm Playwright contexts, SW enabled/disabled, cache updates, token epochs, frontend/backend compatibility, and rollbacks.

**Pass when:** Recovery preserves data without blindly retrying unsafe POSTs, and HAR mock passes never substitute for live-SW tests.

### 17.8. Exercise H — Servlet and WebFlux Backends Running Side by Side

**Prompt:** A Reactive gateway sits ahead of a Servlet session API while another WebFlux endpoint uses `WebSession`. An SDK URL encoder begins emitting semicolons.

**Steps:** Run `StrictHttpFirewall` unit tests, real Servlet container + gateway tests, `WebTestClient` CSRF tests, real Netty parser tests, and `SecurityFilterChain` selection tests.

**Pass when:** Servlet `RequestRejectedException` is never conflated with WebFlux parsers, encoded paths cannot bypass authorization, and normal routes succeed.

### 17.9. Exercise I — Simultaneous CORS Preflight and CSRF Regressions

**Prompt:** Browser `OPTIONS` returns 401 at the gateway; after fixing `OPTIONS`, POST returns 403 due to stale tokens.

**Steps:** Triage per request; fix preflight/filter ordering first, then token refresh; write separate tests for both branches.

**Pass when:** Preflight 401s are never mislabeled as CSRF denials, `CsrfFilter` stays enabled, and both positive browser flows and negative CSRF tests pass.

### 17.10. Exercise J — Browser Logs CSP Violations While Collector Stays Silent

**Prompt:** Switching from Report-Only to Enforce after a payment SDK upgrade yields zero reports at the collector.

**Steps:** Inspect HTML policy headers / `report-uri` / `report-to` / `Reporting-Endpoints`, browser support, and collector health; create staging script fixtures and synthetic reports.

**Pass when:** Zero reports is never treated as safe, and both blocked script execution and legitimate payment flows are measured independently.

### 17.11. Exercise K — Log Leak After Upgrading Monitoring SDK

**Prompt:** New HTTP instrumentation writes request headers and CSP samples containing CSRF tokens/PII into APM.

**Steps:** Block source capture, classify leaked data, inspect queues/exports/backups, write synthetic canary redaction tests, and execute retention workflows.

**Pass when:** Only `control`/`reason`/`route_group`/`release` persist, with zero CSRF/`JSESSIONID`/JWT/raw URLs/script samples in any sink, without sending real credentials in tests.

### 17.12. Exercise L — Auth SDK Canary Fails on WebKit

**Prompt:** Chromium/Firefox pass while WebKit hits login loops inside a third-party iframe.

**Steps:** Inspect cookie blocked reasons, third-party cookie policies, cross-site redirects, `SameSite`, and `postMessage`; compare versions/canary.

**Pass when:** A safe workaround/architecture or rollback is executed without relaxing cookie security attributes unreviewed.

### 17.13. Exercise M — Compatibility Across Old/New Revisions

**Prompt:** Backend N+1 rolls out gradually while frontend N's service worker retains the old app for 24 hours, and N+1 adds a new header.

**Steps:** Build an N/N+1 contract matrix, safe fallbacks, and forced refresh on incompatibility; test both old/new frontends against both backend versions.

**Pass when:** Neither CORS nor CSRF is weakened to support old builds, re-login/hard-refresh triggers cleanly when required, and pending user input stays safe.

### 17.14. Exercise N — Designing a Security Regression Gate

**Prompt:** A single PR upgrades the payment SDK, auth client, and bundler together.

**Steps:** Build a risk matrix from the change inventory prioritizing critical E2E flows, CI stages, negative CSRF/CSP/CORS tests, vendor smokes, canary criteria, and the rollback tuple.

**Pass when:** Every gate has an owner, measurable PASS/FAIL criteria, and goes far beyond a single `"checkout works"` test.

### 17.15. Exercise O — Simulating a Path-Normalization Bypass in Authorized Staging

**Prompt:** A frontend routing library changes path encoding; a `securityMatcher` matches the Bearer-only chain by mistake.

**Steps:** Use scoped synthetic encoded-path cases across gateway/Servlet/Reactive routing, negative authz tests, and business side-effect checks.

**Pass when:** `StrictHttpFirewall` is not opened recklessly, no path matches into a weaker chain, and normal routes pass.

## 18. Release Checklists and Operational Principles

### 18.1. Checklist Before Merge and Promotion

| Control Group | PASS Criteria |
| --- | --- |
| **Scope/versions** | Lockfile/BOM, vendor/script origins, and frontend + backend + edge revisions recorded |
| **Threat model** | Change impact across assets, origins, credentials, and trust boundaries reviewed |
| **Positive E2E** | Login, first POST, logout, checkout, and SDK-dependent flows succeed |
| **CSRF negative** | Cookie-auth unsafe mutations missing/wrong token blocked with zero side effects |
| **CSRF lifecycle** | Bootstrap, login/logout refresh, raw/XOR handlers, and multi-tab/idle flows tested |
| **CORS preflight** | Cookie-free trusted `OPTIONS` passes; untrusted `Origin` denied credentialed access |
| **Cookies/sessions** | `Secure`, `HttpOnly`, `SameSite`, `Domain`/`Path`, and credentials mode verified in browsers |
| **Bearer boundary** | M2M/Bearer-only routes reject unapproved cookie-only fallbacks |
| **CSP Enforce** | Public HTML origin emits right policy and untrusted script fixture is blocked |
| **CSP Report-Only** | Candidate never mistaken for Enforce; collector health verified |
| **Dynamic assets** | Lazy bundle imports, CDN chunks, nonces/hashes, SRI, and worker sources work |
| **Third-party** | Vendor sandbox, iframe origins, `postMessage` validation, and fallbacks evidenced |
| **HSTS/headers** | Public HTTPS document/cache/session headers match revision |
| **HTTP firewall** | Servlet `StrictHttpFirewall` and gateway parsers prevent authz matcher bypasses |
| **Reactive parity** | `WebTestClient`/`WebSession`/CORS/Netty checks match real stack without borrowing Servlet tests |
| **Service workers** | Clean + warm + offline/online + rollback behaviors tested |
| **Version skew** | Old/new frontend and backend pairs satisfy compatibility window |
| **Security telemetry** | 400/403 reasons categorized by layer, low-cardinality metrics, zero tokens/PII logged |
| **Browser matrix** | Chromium/Firefox/WebKit covered per risk and device-specific flows |
| **CDN/WAF** | Public edge probes and region/revision drift checks PASS |
| **Canary** | Positive business flows and negative security probes both PASS |
| **Rollback** | Known-good app/frontend/SW/vendor/CSP/CORS/edge tuple ready |
| **Exceptions** | Exact scope, owner, expiry, residual risk, and evidence approved |
| **Post-deploy** | Alerts, triage owners, monitoring cadence, and evidence freshness clear |

### 18.2. Fifteen Core Principles

1. **A frontend or SDK change can break backend/browser defenses** even without modifying Spring Security.
2. **Every change requires a dependency/vendor inventory and threat impact**, not just a UI changelog.
3. **A passing happy-path E2E test does not prove security**; every control needs negative invariants.
4. **CSRF depends on actual authentication credentials**, not labels like JSON, REST, JWT, or stateless.
5. **Fresh tokens after login/logout and raw/XOR request handlers** belong in every SPA regression contract.
6. **CORS preflights differ from actual POSTs**; never cite `OPTIONS` errors as proof `CsrfFilter` blocked POST.
7. **Same-origin, same-site, and third-party cookie policies differ**; verify inside real browsers.
8. **CSP on the HTML origin is what protects HTML**, not CSP headers on a separate JSON API.
9. **Report-Only never replaces Enforce**, and report counts never equal confirmed attack counts.
10. **Nonces/hashes/SRI bind to exact delivered bytes and HTML responses**, especially behind CDNs.
11. **A same-origin third-party script is a trust decision**; CSP does not make authorized code inherently safe.
12. **Servlet `StrictHttpFirewall` and WebFlux parsers differ**; test at the real server/gateway layer.
13. **Service workers and stale tabs create version skew**; test clean/warm/offline/rollback states, not only clean refreshes.
14. **Never put Cookies/JWTs/CSRF tokens or raw CSP reports into logs/APM**, even when debugging regressions.
15. **Canaries and rollbacks must preserve both security invariants and user-flow SLOs**, not merely silence HTTP 403s.

**Conclusion:** Regression testing after frontend or third-party library changes follows **inventory → threat model → invariants → positive+negative tests → browser and public-edge evidence → canary → rollback/drift monitoring**. Keeping that verification chain intact lets teams upgrade SDKs, bundlers, and browser integrations while preserving CSRF, CORS, CSP, HSTS, HTTP firewall, and session protection across both Spring Security Servlet and Reactive. Never fix integration bugs by weakening protections before pinpointing the impacted layer.

## Official References and Supplementary Material

- [Spring Security 6.5 — Servlet CSRF and SPA Integration](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html)
- [Spring Security 6.5 — Reactive CSRF](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/csrf.html)
- [Spring Security 6.5 — Servlet CORS](https://docs.spring.io/spring-security/reference/6.5/servlet/integrations/cors.html)
- [Spring Security 6.5 — Reactive CORS](https://docs.spring.io/spring-security/reference/6.5/reactive/integrations/cors.html)
- [Spring Security 6.5 — Servlet Security Headers/CSP/HSTS](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/headers.html)
- [Spring Security 6.5 — Reactive Security Headers](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/headers.html)
- [Spring Security 6.5 — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/firewall.html)
- [Spring Security 6.5 — Servlet Testing](https://docs.spring.io/spring-security/reference/6.5/servlet/test/index.html)
- [Spring Security 6.5 — Reactive Testing](https://docs.spring.io/spring-security/reference/6.5/reactive/test/index.html)
- [Playwright — Writing Tests](https://playwright.dev/docs/writing-tests)
- [Playwright — Browser Context](https://playwright.dev/docs/api/class-browsercontext)
- [Playwright — Service Workers](https://playwright.dev/docs/service-workers)
- [Playwright — Network Mocking](https://playwright.dev/docs/mock)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP)
- [MDN — CSP Implementation Guidance](https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/CSP)
- [MDN — Subresource Integrity](https://developer.mozilla.org/en-US/docs/Web/Security/Subresource_Integrity)
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security)
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP — Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html)
- [OWASP — Third Party JavaScript Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Third_Party_Javascript_Management_Cheat_Sheet.html)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)

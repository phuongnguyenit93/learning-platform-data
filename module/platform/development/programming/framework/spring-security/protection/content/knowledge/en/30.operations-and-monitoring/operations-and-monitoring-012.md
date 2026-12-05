# Maintaining Explainable Configurations Backed by Threat Models and Evidence

## Objectives and Context

A Spring Security configuration cannot be considered secure simply because **the application boots cleanly**, emits a few HTTP security headers, or returns 200 on a GET request. An HTTP and browser protection configuration can only be explained, verified, and maintained when implementers know clearly: **which assets are protected, against which threat scenarios, at which trust boundaries, under which assumptions, and with what evidence proving controls remain active**.

In the **Operations and Monitoring** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** service, the scope spans CSRF, CORS, CSP and security headers, HSTS, HTTP firewalls, cookies/sessions, and differences between **Servlet** and **Reactive/WebFlux**. Real applications commonly sit behind CDNs, ingresses, WAFs, or reverse proxies, so a policy written in **`HttpSecurity`** or **`ServerHttpSecurity`** can differ from what real browsers receive. Many systems also combine cookie-session SPAs, Bearer-token machine-to-machine APIs, OAuth/OIDC callbacks, WebSocket/STOMP, and CDN-served HTML. A single route-matcher, cookie-scope, or proxy-config change can break a security boundary even while config files appear unchanged.

This lesson explains how to maintain a **control–threat–evidence ledger**, write testable security invariants, review exceptions, structure multi-layer testing, monitor drift, and make evidence-based rollout/rollback decisions. Java examples primarily target Spring Boot 3.x / Spring Security 6.x and Java 17+, while highlighting version-dependent APIs. **Never pick versions, repositories, or request handlers solely from these examples**: every project must verify its dependency BOM and test on its live stack.

After completing this lesson, you will be able to:

1. Build threat models from **assets, actors, entry points, trust boundaries, authentication mechanisms, impacts, and assumptions**.
2. Map each CSRF/CORS/CSP/HSTS/firewall/session control to concrete threat scenarios and **security invariants**.
3. Distinguish **in-app configuration**, **browser-side enforcement**, and **final policy at the public edge**.
4. Organize **positive tests, negative tests, behavioral browser tests, edge probes, and monitoring evidence** for Servlet and Reactive.
5. Author cleanly scoped configs separating browser cookie-authenticated routes from machine-to-machine Bearer-only routes without unintended cookie-fallback auth paths.
6. Record security decisions with **owner, rationale, evidence sources, scope, expiry, residual risk, and rollback criteria**.
7. Separate config drift, framework-upgrade regressions, and real incidents from false positives without guessing from standalone HTTP 400/403 codes.
8. Adapt policies as threat models and post-deploy evidence evolve rather than treating "no bug reports" as a safety guarantee.

## 1. An Explainable Configuration Has Verifiable Rationale

### 1.1. Three Questions for Every Decision

Given a line such as:

~~~java
// Illustrative code; never deploy to production without route analysis.
csrf(csrf -> csrf.ignoringRequestMatchers("/webhooks/**"))
~~~

You cannot evaluate it just by looking at the API name. You must answer:

- **Why?** Does the webhook genuinely use zero ambient browser credentials, authenticate solely via server-verified signatures/Bearer tokens, and offer no session-cookie fallback?
- **Where is the scope?** Does the matcher cover only approved webhook POSTs, or accidentally sweep in controllers or browser APIs?
- **What is the evidence?** Tests covering missing signatures, invalid signatures, cookie-only requests, path variants, other HTTP methods, and zero business side effects.

Without these answers, the exemption is a **configuration governance gap**, even if the code compiles.

### 1.2. Threat, Control, and Evidence Ledger

| Component | Question Answered | Concrete Example |
| --- | --- | --- |
| Asset | What value needs protection? | Money transfers, login sessions, personal data |
| Actor | Who can initiate requests? | Legitimate browsers, other web origins, bots, webhook partners |
| Trust boundary | Where does a less-trusted source enter? | Browser → CDN → gateway → Servlet/WebFlux |
| Threat scenario | How is it exploited? | Cross-site POST automatically carrying session cookies |
| Control | Which mechanism reduces risk? | `CsrfFilter`/`CsrfWebFilter`, `SameSite`, origin-aware design |
| Invariant | Which security condition must always hold? | Unsafe browser POST missing token creates zero side effects |
| Evidence | Where is it verified? | `MockMvc`/`WebTestClient` + browser test + database assertion |
| Assumption | What is trusted yet needs monitoring? | No cookie fallback on the Bearer-only chain |
| Residual risk | What remains unblocked? | XSS inside a trusted origin can still act as the user |
| Owner / expiry | Who is accountable and when is it reviewed? | App Security, reviewed ahead of releases / payment integrations |

**A control existing does not guarantee the invariant holds.** For example, CSRF may be configured while `securityMatcher` misses the live route; Spring may emit CSP on a JSON API while HTML sits on a CDN; browsers may never receive HSTS due to TLS termination or missing HTTPS responses.

### 1.3. A Useful Rationale Formula

A security decision can be phrased as:

~~~text
Because [threat scenario T] impacts [asset A] at [boundary B],
the system applies [control C] within [scope S] under [assumption X].
Mandatory condition [invariant I] is verified by [tests E1/E2]
and monitored via [production signal M].
If [evidence FAILS / assumption shifts], [owner O] must
[halt rollout / rollback / remediate] within [decision window].
Residual risk [R] must be explicitly reviewed.
~~~

This template applies equally to **enabling** or **omitting** a control. For example, omitting CSRF on a Bearer-only endpoint is sound when authentication **relies on zero browser auto-sent credentials**. Yet omitting CSRF because an endpoint "returns JSON", is "stateless", or "uses JWT" when the JWT lives in a cookie is invalid reasoning.

### 1.4. Configuration Is a Hypothesis; Observed Outcome Is Evidence

Evidence comes in tiers:

1. **Source/config evidence:** reviewed `SecurityFilterChain` and properties.
2. **Resolved-runtime evidence:** which version and security chains/matchers the app actually loaded.
3. **Integration evidence:** HTTP requests handled by filters/handlers as expected, including negative cases.
4. **Browser evidence:** cookies, CORS, CSP, and redirects behaving properly in target browsers.
5. **Public-edge evidence:** final headers, TLS/HSTS, and WAF/gateway rewrites reaching browsers.
6. **Operational evidence:** metrics, synthetic probes, drift checks, and incident records over time.

Never use a single config screenshot or curl GET to stand in for all tiers. Evidence requires **timestamp, revision, and validity scope**; green staging tests last week do not prove production is safe today.

## 2. Building Threat Models from Real Request Paths

### 2.1. Identifying Assets and Request Groups

An example service contains these groups:

| Request Group | Actual Auth Mechanism | Assets | Related Threats |
| --- | --- | --- | --- |
| SPA at `app.example.com` | Session cookie to browser API | Profiles, payments, accounts | CSRF, XSS, session hijacking |
| Spring MVC forms | Session cookie + form login | Accounts, admin functions | CSRF, clickjacking, session fixation |
| Mobile/M2M API | Client-sent `Authorization: Bearer` | API data | Token theft, authz, rate abuse |
| Provider webhooks | Signature/HMAC or mTLS | Business events | Forgery, replay, parser/matcher confusion |
| WebSocket/STOMP | Handshake/cookies/tokens per design | Realtime commands | Origin misuse, handshake CSRF / message authz |
| CDN-served HTML | CDN/cache + browser | DOM, scripts, document policies | Missing/wrong CSP, asset tampering |
| Gateway/Ingress | Trusted proxies / forwarded headers | Routing, TLS host, canonical paths | Host spoofing, path mismatch |
| Admin/Actuator | Network boundary + authn/authz | Secrets and admin controls | Unauthorized access and config leakage |

**Never infer solely from technology labels**: an M2M caller might attach cookies via an HTTP client library; an SPA might use pure Bearer headers; a webhook might retain a legacy cookie fallback. Threat models must verify **live requests and security chains**.

### 2.2. Trust Boundary Diagram

~~~mermaid
flowchart TD
    A["User browser"] --> B["Public CDN / HTTPS edge"]
    X["Untrusted web origin / bot"] --> B
    B --> C["Gateway / WAF / reverse proxy"]
    C --> D["Spring Servlet or WebFlux"]
    D --> E["SecurityFilterChain / SecurityWebFilterChain"]
    E --> F["Business API"]
    F --> G["Database / payment system"]
    B --> H["HTML and CSP headers at CDN"]
    H --> A
    I["M2M client with signed/Bearer request"] --> C
    J["CSP collector / security logs"] <-->|"Scrubbed events"| D
~~~

**Boundary 1: browser and origin.** Browsers may auto-send cookies per domain/path/`SameSite`, while CORS controls whether cross-origin JavaScript can read responses. CSRF, CORS, and cookie policies do not replace each other.

**Boundary 2: edge and app.** Proxies can alter `Host`, scheme, URI/encoding, or headers. Never trust arbitrary client-set `X-Forwarded-*` headers; configure trusted proxies and test at the public HTTPS edge.

**Boundary 3: security chain and handler.** URL normalization, `securityMatcher`, and authorization mappings must align; HTTP firewalls/canonicalization reduce cross-layer path divergence.

**Boundary 4: app and observability.** CSRF tokens, JWTs, session cookies, URL queries, and CSP script samples must never enter default logs, metrics, or APM. CSP report data is untrusted input.

### 2.3. Evaluating Threats by Assumptions and Consequences

You do not need a pseudo-precise "risk = likelihood × impact" scorecard. Use **high/medium/low** tiers with clear rationale:

| Scenario | Consequence | Exploitation Condition | Priorities |
| --- | --- | --- | --- |
| Cookie-auth browser POST missing CSRF | Unintended state mutation | Cookies sent automatically, route mutates | High for sensitive actions |
| CDN HTML missing CSP | Wider XSS blast radius if a bug exists | Injection or compromised trusted script | High, though CSP never replaces output encoding |
| Credentialed CORS reflects `Origin` | Cross-origin reading of authenticated data | Browser sends cookies, backend reflects arbitrary origins | High |
| HTTP firewall relaxes encoded slashes untested | Authorization matcher bypass | Layers decode paths differently | High on path-authorized routes |
| HSTS missing on HTTPS origin | Downgrade risk on unprotected visits | Untrusted network or HTTP redirects | Context- and domain-dependent |
| CSP reports log tokens | Disclosure via monitoring | Secret-bearing queries/samples + raw logging | High if real credentials appear |
| Session not rotated after login | Session fixation | Attacker controls pre-login session ID | High depending on auth flow |
| CORS `OPTIONS` misses one header | Breaks an SPA flow | Preflight blocked | Primarily availability/integration |

The goal is **justifying priorities and residual risks**, not slapping on a "secure" badge just because headers exist.

## 3. Designing Security Invariants Before Writing the DSL

### 3.1. An Invariant Is an Observable Condition

A solid invariant specifies **route scope, test conditions, security outcome, and verification point**.

~~~text
ID: BROWSER-CSRF-001
WHEN:
  request = POST /api/orders
  authentication = valid cookie session
  CSRF header/form token = missing or invalid
MUST:
  status = denied per contract
  order side effect = none
  security event = csrf_denied (if instrumented)
EVIDENCE:
  MockMvc / WebTestClient + DB assertion + browser E2E
~~~

This beats vague requirements like **"the app must have CSRF"**. Tests must verify **zero side effects** on blocked requests, not merely HTTP status codes.

### 3.2. Invariant Catalog for HTTP/Browser Protection

| ID | Mandatory Invariant | Minimum Test |
| --- | --- | --- |
| CSRF-01 | Tokenless unsafe cookie-auth mutations are blocked | POST/PATCH/DELETE negative; DB state unchanged |
| CSRF-02 | Login/logout token refreshes align with repository/handler | Bootstrap → login → refresh → POST |
| CORS-01 | Credentialed CORS allows only explicit trusted origins | Trusted/untrusted `OPTIONS` + browser fetch |
| CORS-02 | `OPTIONS` preflight is never redirected to auth | Cookie-free preflight at public edge |
| CSP-01 | Live HTML document carries right Enforce baseline | Browser + edge response headers |
| CSP-02 | Unapproved inline script fixture is blocked by CSP | Browser E2E; separate report-only behavior test |
| HEADERS-01 | Unauthorized frame embedding is blocked per policy | Browser iframe test, `frame-ancestors` |
| HSTS-01 | Public HTTPS origin emits approved HSTS | HTTPS edge probe; never verify from plain HTTP |
| FIREWALL-01 | Anomalous paths/methods never bypass chain matchers | `StrictHttpFirewall` + real-server negative tests |
| AUTHZ-01 | Valid CSRF token never grants business privilege | Wrong role/scope/object ID tests |
| SESSION-01 | Session ID/token lifecycle holds across auth transitions | Login/logout/session fixation tests |
| COOKIE-01 | Session cookies carry right `Secure`/`HttpOnly`/`SameSite`/`Path` | Browser Storage/response tests |
| M2M-01 | M2M chain rejects cookie-only identity fallbacks | Negative cookie-only + Bearer tests |
| LOG-01 | Zero JWT/CSRF/session secrets in logs/traces | Synthetic canary scanning all sinks |
| DRIFT-01 | Policy revisions align across app/edge/regions | Multi-region synthetic checks |

In a module using both Servlet and Reactive, **one invariant may require two implementations and two test suites**. Never take a working `HttpSecurity` as proof `ServerHttpSecurity` behaves identically.

### 3.3. Evaluating False Positives and False Negatives

- **False positive:** A test flags policy weakness due to a browser extension or WAF rule on an out-of-scope route.
- **False negative:** A test checks header presence without checking content/behavior, or mocks bypass the filter chain.
- **Coverage gap:** Skipping error pages, OAuth callbacks, CDN-served HTML, or post-logout sessions.
- **Observation gap:** Zero CSP reports due to collector outages or browser privacy blocking rather than zero violations.

Every invariant needs at least one **positive test** for valid flows and one **negative test** for forbidden flows. A policy rejecting everything looks "safe" while breaking the product; a policy allowing everything turns happy-path tests green.

## 4. Authoring a Control Register and Architecture Decision Records

### 4.1. Lightweight Documentation with Full Traceability and Review

A control register can live alongside source code as a versioned document or IaC. Here we show **structure only**, without requiring new files outside the lesson.

~~~yaml
controlId: BROWSER-CSRF-001
title: Protect mutations under session cookies
owner: app-security
scope:
  origins:
    - https://app.example.com
  routes:
    - POST /api/browser/orders
    - PATCH /api/browser/profile
threat:
  scenario: Cross-site request auto-attaching session cookies
  asset: User orders and profile
  boundary: Browser to session-authenticated API
control:
  servlet: CsrfFilter with version-pinned repository and handler
  reactive: CsrfWebFilter with version-pinned repository
  assumptions:
    - Session cookies are ambient credentials
    - Unsafe business routes match the right chain
  residualRisk:
    - XSS on trusted origin can act as the user
invariants:
  - Unsafe requests missing or carrying invalid tokens are denied
  - Zero orders created or profiles modified on denial
evidence:
  - kind: integration-test
    id: csrf-negative-mutation
  - kind: browser-e2e
    id: login-refresh-first-post
  - kind: edge-probe
    id: browser-api-cookie-contract
decision:
  rationale: Block forged mutations authenticated automatically by browser cookies
  reviewer: security-owner
  reviewOn: authentication-mechanism-change
  exceptionExpiry: null
rollback:
  trigger: CSRF negative test FAILS or widespread first-POST failures
  restore: known-good app and frontend artifact pair
~~~

**Never put tokens, passwords, private keys, raw Cookies, JWTs, session IDs, or PII into a control register.** This document tracks rationale and **logical pointers to evidence**, not sensitive data.

### 4.2. Evidence Records Independent of Prose Claims

Each verification run can emit a record like:

~~~json
{
  "controlId": "BROWSER-CSRF-001",
  "invariantId": "CSRF-01",
  "testId": "csrf-negative-mutation",
  "environment": "staging",
  "applicationRevision": "build-r84",
  "springSecurityRevision": "6.x-pinned-by-bom",
  "edgePolicyRevision": "edge-v12",
  "outcome": "PASS",
  "observedAt": "example-timestamp",
  "owner": "app-security"
}
~~~

Versions/timestamps above are **illustrative only**. Real deployments must record exact **resolved dependencies**, build digests, and meaningful timestamps. Evidence records contain no real request payloads, tokens, or user identities.

PASS evidence must answer: **which test, which environment, which exact policy revision, and which invariant passed?** A test passing with a CSRF mock helper proves DSL filter logic, not real browser login cookies — tier your evidence accordingly.

### 4.3. ADR for Trade-Off Decisions

A minimal **Architecture Decision Record** covers:

1. **Context:** Is the system using cookies, Bearer tokens, SSR, SPA, or CDN-hosted HTML?
2. **Threat:** Which bypass/CSRF/XSS/clickjacking/hardening risk is addressed?
3. **Options:** Keep defaults, tighten config, move to BFF architecture, drop a dependency, or grant a scoped exception.
4. **Decision:** Chosen policy, scope by route/origin/stack, and rationale.
5. **Expected effect:** Valid requests succeed; untrusted sources are blocked.
6. **Evidence:** Negative security tests, browser tests, edge checks, and operational signals.
7. **Residual risk:** What the control cannot stop (e.g., CSP does not replace output encoding; CSRF does not replace authorization).
8. **Exception conditions:** Owner, approver, expiry, sunset/migration plan, and rollback.
9. **Revisit triggers:** Major releases, auth changes, new third-party scripts, gateway moves, or security dependency upgrades.

### 4.4. Exceptions Are Security Debt Requiring Expiration

For example, a payment partner requires an iframe on checkout: adding **`frame-src` for the exact approved host and exact HTML route** is defensible. Switching the whole app to `frame-src *` or `script-src 'unsafe-inline'` indefinitely is not.

Every exception needs:

| Attribute | Example |
| --- | --- |
| Scope | HTML `/checkout` only; do not apply origin-wide unnecessarily |
| Rationale | Payment SDK requires provider X's frame |
| Asset/threat | Checkout integrity and clickjacking/XSS |
| Source doc | Reviewed vendor integration contract |
| Owner | Payments team + security reviewer |
| Expiry | Ahead of next review or provider SDK migration |
| Evidence | Browser E2E payment sandbox + blocked untrusted frame |
| Rollback | Previous CSP candidate + matching frontend artifact |

Avoid auto-adding wildcards from report counts or keeping ownerless temporary exceptions. **Re-evaluate exceptions whenever assumptions or vendors change**, never letting them harden into the new "safe default".

## 5. Servlet: Separating Browser Cookies from Bearer-Only Config

### 5.1. Two Authentication Mechanisms Need a Clear Boundary

This model defines:

- **`/api/m2m/**`** uses OAuth2 Resource Server with Bearer tokens **explicitly sent by clients**, with zero cookie fallback.
- HTML pages and **`/api/browser/**`** use session cookies/form login; unsafe requests must pass CSRF.
- A **fallback deny** rejects requests matching no authorized policy so new endpoints never become accidentally public.

Illustrative Spring Security Servlet configuration; add OAuth2 JWT decoders, authentication providers, HTTPS, session/cookie properties, and endpoint handlers suited to your app:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletProtectionPolicies {

    @Bean
    @Order(1)
    SecurityFilterChain m2mBearerOnly(HttpSecurity http)
            throws Exception {

        return http
            .securityMatcher("/api/m2m/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable())
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browserSession(HttpSecurity http)
            throws Exception {

        return http
            .cors(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; " +
                        "script-src 'self'; " +
                        "object-src 'none'; " +
                        "base-uri 'self'; " +
                        "frame-ancestors 'none'; " +
                        "form-action 'self'")))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    "/", "/login", "/assets/**", "/error").permitAll()
                .requestMatchers("/api/browser/**").authenticated()
                .anyRequest().denyAll())
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
~~~

**Critical security condition:** Disabling CSRF on the Bearer-only chain **is justified only** when that API **accepts zero ambient browser credentials**, including session or refresh cookies. Test that cookie-only requests are rejected rather than staring at `SessionCreationPolicy.STATELESS`. If a JSON Web Token is stored inside a cookie, statelessness **does not eliminate CSRF threats**.

CSP here applies only to **responses emitted by this Servlet chain**, not HTML served by a CDN on another host. `script-src 'self'` is an illustrative baseline and may not suit live SPAs using nonces/hashes, payments, OAuth popups, or external scripts — inventory sources per threat model.

### 5.2. CORS Is a Different Control from CSRF

For an SPA at `https://app.example.com` calling a cookie API at `https://api.example.com`, CORS allowlists need **exact origins**, methods, and headers:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource browserCors() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of(
        "https://app.example.com"));
    config.setAllowedMethods(List.of(
        "GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"));
    config.setAllowedHeaders(List.of(
        "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
    config.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration(
        "/api/browser/**", config);
    return source;
}
~~~

Domains are **illustrative**, not a recommended allowlist for other systems. For credentialed browser CORS, never combine **`Access-Control-Allow-Origin: *`** with **`Allow-Credentials: true`**, and never blindly reflect arbitrary client `Origin`s.

**Positive evidence:** `OPTIONS` from a trusted `Origin` is handled by CORS and browsers send the actual POST carrying cookies + CSRF token.

**Negative evidence:** `OPTIONS` from an untrusted `Origin` grants no credentialed access; actual POSTs missing/wrong CSRF are still denied even when `OPTIONS` was trusted. Preflight and CSRF are **two independent controls**.

### 5.3. CSRF Repositories and Request Handlers Need a Clear Contract

Spring Security Servlet offers **`HttpSessionCsrfTokenRepository`** and **`CookieCsrfTokenRepository`**. When an SPA reads a raw XSRF cookie and sends `X-XSRF-TOKEN`, check how **`CsrfTokenRequestHandler`** handles raw tokens vs **XOR-masked** tokens.

On Spring Security **6.x**, do not assume **`csrf.spa()`** exists: that helper DSL arrived in **7.0 Servlet** — verify against your exact dependency version. On 6.x, use a tested SPA handler configuration rather than disabling CSRF or swapping handlers arbitrarily.

After authentication/logout, stored tokens may be cleared and the SPA must **bootstrap a fresh token**. Contract evidence must cover:

~~~text
GET token anonymous -> unsafe login submit with valid token
authentication success -> token invalidated/rotated as designed
GET token authenticated -> unsafe business POST accepted
unsafe POST without token -> denied + no side effect
logout with active token -> transition -> new anonymous token if needed
~~~

A post-login 403 may indicate a stale token or CSRF handler mismatch, not an attack. Never fix it with `csrf.disable()` or `ignoringRequestMatchers("/api/browser/**")`.

### 5.4. Sessions, Cookies, HSTS, and Trusted Proxies

Policy must cover at minimum:

- Session cookies carry appropriate **`Secure`, `HttpOnly`, `SameSite`, `Path`/`Domain`**.
- Authenticated session lifecycle and **session fixation protection** (session ID rotation across auth flows) are tested.
- Session stores across pods/regions match topology and expiry policies.
- **HSTS** appears on **public HTTPS responses**, never evaluated on localhost HTTP or simulated schemes behind uncontrolled proxies.
- Reverse proxies forward/trust `X-Forwarded-Proto`/`Host` solely from **trusted ingresses**; never trust internet-supplied headers as TLS proof.
- CSP **`frame-ancestors`, `object-src`, `base-uri`, `form-action`** are reviewed for HTML origins and auth flows.
- Default Spring Security headers are preserved unless overridden with verified rationale; **omitting CSP is a choice that must be explained**, as CSP is not emitted automatically in every setup.

Never set `SameSite=None` on every cookie just to patch a CORS bug; it carries its own risks and requires `Secure` in modern browsers. Never enable HSTS `includeSubDomains`/`preload` without inventorying HTTP-only subdomains and establishing long-term operational governance.

## 6. WebFlux/Reactive: Same Invariants, Different DSL and HTTP Semantics

### 6.1. Boundaries via SecurityWebFilterChain

WebFlux uses **`ServerHttpSecurity`**, **`SecurityWebFilterChain`**, **`ServerWebExchange`**, **`WebSession`**, and **`CsrfWebFilter`**. Never copy Servlet `HttpSecurity`, `HttpServletRequest`, or `StrictHttpFirewall` into Reactive configurations.

A pattern separating Bearer-only and browser routes:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

@Bean
@Order(1)
SecurityWebFilterChain reactiveBearerOnly(
        ServerHttpSecurity http) {

    return http
        .securityMatcher(ServerWebExchangeMatchers.pathMatchers(
            "/api/m2m/**"))
        .securityContextRepository(
            NoOpServerSecurityContextRepository.getInstance())
        .csrf(csrf -> csrf.disable())
        .authorizeExchange(auth -> auth
            .anyExchange().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(Customizer.withDefaults()))
        .build();
}

@Bean
@Order(2)
SecurityWebFilterChain reactiveBrowser(
        ServerHttpSecurity http) {

    return http
        .csrf(Customizer.withDefaults())
        .headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(
                    "default-src 'self'; " +
                    "script-src 'self'; " +
                    "object-src 'none'; " +
                    "base-uri 'self'; " +
                    "frame-ancestors 'none'")))
        .authorizeExchange(auth -> auth
            .pathMatchers("/", "/login", "/assets/**").permitAll()
            .pathMatchers("/api/browser/**").authenticated()
            .anyExchange().denyAll())
        .formLogin(Customizer.withDefaults())
        .build();
}
~~~

This is a **sample configuration**, not a complete WebFlux application: add authentication providers, JWT decoders, sessions, CORS, CSRF token bootstrap, and routing per your architecture. With shared host/paths, **run chain-selection tests** proving cookie-only requests never authenticate on the Bearer-only chain.

If the system is a Reactive API serving no HTML, CSP must be emitted by the **HTML-serving origin**, not solely on JSON WebFlux responses. Live HTTP headers and session behavior still require verification through gateways/proxies.

### 6.2. Reactive CSRF and Deferred Tokens

On WebFlux, CSRF repositories include **`WebSessionServerCsrfTokenRepository`** and **`CookieServerCsrfTokenRepository`**. A `GET` bootstrap may need to access **`Mono<CsrfToken>`** from the exchange to materialize the token; never call **`block()`** on the event loop.

A security invariant:

~~~text
Protected WebFlux POST with WebSession cookie:
  without CSRF token -> 403 / no mutation
  with wrong CSRF token -> denied / no mutation
  with matching token -> permitted to reach authorization
  with matching token but insufficient role -> 403 authorization
~~~

Remember that authorization 403 is not CSRF, and a valid token never grants business privilege.

### 6.3. Reactive CORS Does Not Reuse Servlet Config

WebFlux uses **`CorsWebFilter`** and dedicated Reactive CORS configurations. For credentialed requests, enforce exact trusted origins and allowed methods/headers, and test **cookie-free `OPTIONS`** followed by actual requests carrying cookies and CSRF tokens. Servlet beans like Spring MVC's `UrlBasedCorsConfigurationSource` **do not prove WebFlux has an equivalent policy**.

### 6.4. HTTP Firewalls Also Differ Across Stacks

**`StrictHttpFirewall`** belongs to Servlet and `FilterChainProxy`; WebFlux passes through Reactor Netty / Reactive HTTP parsers, gateways, and `WebFilter`s/routing. Never call every WebFlux HTTP 400 a `RequestRejectedException` from `StrictHttpFirewall`. Whenever threat models address encoded paths, backslashes, semicolons, or double encoding, evidence must cover **real server and gateway tests** per stack.

## 7. CSP and Security Headers: Proving Browsers Enforce the Right Policy

### 7.1. CSP Threat Models Are More Than a Host List

CSP curbs execution of unauthorized code or loading unauthorized resources when injection bugs exist. It **does not replace output encoding, template escaping, DOM sanitization, or dependency integrity**. Scripts permitted by CSP retain DOM access with the page's privileges, so allowlisting a third-party script is a **trust decision**, not merely fixing a resource error.

Example policy for HTML needing no inline scripts:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'
~~~

**Never copy this policy verbatim across all apps**: payments need frames, OAuth/OIDC logins may redirect/submit cross-host, SPAs have separate-origin `connect-src` APIs, WebSockets need `wss:`, and CSS-in-JS has specific needs. Inventory **document routes, trusted scripts, styles, connect targets, frames, forms, workers, and runtime bundlers**.

### 7.2. Candidate Policies: Report-Only First, Enforce Second

~~~http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-uri /__security/csp-report
~~~

Here the **Enforce baseline** remains active while the **Report-Only candidate** observes the impact of a tighter `script-src`. Browsers can process **both headers**. Never confuse Report-Only with Enforce, nor accidentally emit **two conflicting Enforce policies** assuming the later one overwrites the first.

Rollouts should proceed through stages:

1. Inventory resource sources across real user flows.
2. Emit the **Report-Only** candidate with a privacy-controlled collector.
3. Classify reports into valid dependencies, app regressions, extension noise, and untrusted sources.
4. Fix root causes in code/build or add specific owned exceptions.
5. Enable **Enforce in staging**, running browser E2E and negative script fixtures.
6. Canary in production on consistently routable routes/cohorts.
7. Compare JS errors, login/checkout success, and CSP block rates against control.
8. Promote Enforce once security + business gates PASS; keep rollback ready for CDN/HTML artifacts/header policies.

**Zero reports never proves a policy safe**, because browsers may lack reporting support, collectors may fail, or privacy settings may block reports. Require synthetic canary tests and browser execution tests.

### 7.3. Nonces, Hashes, and Script Lifecycles

When HTML genuinely needs inline scripts, options include:

- Move code into same-origin **external JavaScript** wherever possible.
- Use a **fresh CSPRNG nonce per HTML response** matching between CSP header and script element. Never hardcode nonces in static build artifacts or long-lived shared caches.
- Use a **hash** if the inline script is immutable and hashed from the exact delivered bytes/build artifact.
- Refactor inline `onclick`/`onload` event handlers into `addEventListener`; a nonce on a `<script>` tag does not authorize inline event attributes.
- Strip `eval`/`new Function` from production bundlers where possible; never enable `'unsafe-eval'` just for one old dependency.
- Use `strict-dynamic`, Trusted Types, and SRI **according to browser support and threat models**, never treating them as substitutes for vetting trusted code.

A testable invariant:

~~~text
CSP-01:
  allowed application JS bundle -> executes
  inline script without approved nonce/hash -> blocked
  payment iframe on /checkout -> operates if reviewed
  unapproved frame/script origin -> blocked
  config has object-src 'none' and frame-ancestors per policy
  evidence -> staging browser + public HTTPS document headers
~~~

Never rely solely on HTTP GET returning 200: HTML can return 200 while browsers block every core script.

### 7.4. Clickjacking, Form Actions, and Embedded Content

**`frame-ancestors`** restricts which parent origins may **embed the served document**, whereas **`frame-src`** restricts **which frames the current document loads**. Mixing up the two directives leads teams to grant the wrong permissions.

- If the app must never be framed, set `frame-ancestors 'none'` per threat model.
- If embedded by a partner, allowlist exact parent origins without arbitrary wildcards.
- **`X-Frame-Options`** supports legacy browsers yet cannot express complex allowlists; test compatibility.
- `form-action` can impact login/SSO/payment forms; an overly tight policy breaks valid flows.
- Error pages, logout pages, and gateway-served HTML also require matching policies.

**Evidence:** Test iframes from trusted/untrusted parents, test payment sandboxes, and inspect headers on **HTML responses capable of being framed**, not only API fetches.

### 7.5. CSP Reports Also Belong in the Data-Protection Threat Model

A CSP report can carry **document URI, blocked URI, referrer, original policy, and script samples**, including token-bearing URLs or personal data. Collectors must:

- Bound request bytes, JSON depth, report counts, and rates at the edge/server.
- Accept legacy `report-uri` and Reporting API formats fitting target browsers.
- Normalize route/source/directive into finite labels **before persisting**.
- Never log raw reports, Cookies, JWTs, CSRF/XSRF tokens, or script samples.
- Never auto-update CSP allowlists from reports submitted by untrusted clients.
- Exempt CSRF **only on the collector POST** when the collector uses zero business sessions/auth; preserve CSRF for all other mutations.
- Track policy versions, owners, and review dates without embedding session IDs into reporting URLs.

**CSP reporting is observability, not sender authentication and not browser enforcement.** Attackers can send forged reports to inflate counters or exhaust capacity.

## 8. Cookies, HSTS, CORS, and Proxies: Threat Modeling by Origin Boundary

### 8.1. CORS Is Not CSRF Protection

Browser CORS primarily controls **whether cross-origin JavaScript can read responses** and gates certain requests via preflights. It is not authorization; a cross-site form can still issue requests in contexts allowed by cookie policies without needing to read responses.

A complete threat model checks:

~~~text
Can the request attach cookies/sessions automatically?
  Yes -> Evaluate CSRF protection for unsafe mutations.
Can cross-origin JavaScript read credentialed responses?
  Only if CORS policy explicitly permits it.
Which origin serves HTML and which serves JSON APIs?
  They may differ; same-site does not imply same-origin.
Cookie SameSite, Secure, Domain, and Path?
  Govern which contexts browsers actually send cookies in.
~~~

A preflight:

~~~http
OPTIONS /api/browser/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

should not be redirected to login simply for lacking a Cookie. If OPTIONS is blocked, the browser may **never send the actual POST**. Labeling this error as MissingCsrfTokenException when no POST occurred is a misdiagnosis.

### 8.2. HSTS Is a Domain-Scope and HTTPS Operational Decision

HSTS is accepted by browsers only when received over **valid HTTPS**, and browsers can remember the policy for a long duration. Example header:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

Do not enable includeSubDomains or preload by default before inventorying all subdomains and confirming corresponding HTTPS support. Distinguish carefully between:

- **Public HTTPS edge** and an app running plain HTTP internally behind TLS termination.
- Browsers seeing HSTS only on final origin responses; a test on localhost/HTTP is insufficient.
- HSTS applying at the domain scope, without solving mixed authentication, CORS, or CSRF.
- Large max-age values creating **operational and rollback risks**; changes require approval and long-term planning.
- Reverse proxies sanitizing/controlling Forwarded/X-Forwarded-* headers from untrusted clients.

**Invariant:** Public HTTPS responses from HTML and API origins require HSTS matching the decided policy within scope; HTTP-to-HTTPS redirects work properly; no Host spoofing or redirects to foreign hosts occur.

### 8.3. Cookie Design by Authentication Threat

| Attribute / Mechanism | Rationale | Evidence |
| --- | --- | --- |
| Secure | Never send session cookies over plain HTTP | Browser Network and HTTPS edge |
| HttpOnly | JavaScript cannot read session cookies | Cookie inspector + DOM/script negative |
| SameSite | Reduces certain cross-site cookie-sending contexts | Browser cross-site flow tests |
| Domain/Path | Restricts host/path receiving cookies | Browser cookie jar and request headers |
| Expiry/session TTL | Limits uncontrolled session longevity | Session expiry/relogin tests |
| Session ID rotation | Reduces session fixation risk | Login transition tests |
| Session store consistency | Prevents state loss across pods | Multi-instance tests |
| Logout invalidation | Properly terminates server-side session/token | Logout → reused cookie denied |

HttpOnly does not block all XSS: malicious scripts running inside the origin can issue authenticated requests even without reading cookies. SameSite does not replace CSRF tokens when the threat model still carries risk. **A JWT stored inside a cookie remains an ambient credential**, not exempt from CSRF simply because the token format is JWT.

### 8.4. Same-Site, Cross-Origin, and XSRF Cookies

For example, **app.example.com** and **api.example.com** are **two distinct origins** yet may belong to the **same site** under schemeful site rules. JavaScript at app.example.com cannot read host-only cookies set on api.example.com merely by being same-site. If an SPA uses **CookieCsrfTokenRepository** and reads the XSRF cookie from document.cookie, design the cookie Domain/Path and frontend readability of the **CSRF cookie** explicitly without exposing the HttpOnly session cookie.

Alternative patterns include:

- **Same-origin BFF** so browsers call APIs on the same origin, reducing CORS/cookie complexity.
- JSON **GET /api/csrf** returning the token once materialized, with Cache-Control no-store.
- Cookie-to-header contract with request handlers matching raw/XOR token representations.
- Non-browser APIs using Bearer headers and zero ambient cookies.

Never place CSRF tokens in URLs, access logs, or shared caches. For cross-origin JSON token bootstrap, credentials and CORS require the same strict security policy.

### 8.5. Diagnosing Failures Across Independent Layers

| Symptom | Check First | Avoid Jumping to Conclusions |
| --- | --- | --- |
| SPA POST 403 after login | Fresh token after authentication, cookie/session rotation | "Under CSRF attack" |
| Browser shows only CORS error | OPTIONS, Allow-Headers, Origin, gateway | "Spring CSRF rejected POST" |
| GET CSRF token fails | CSP connect-src, CORS, cache/no-store, route | "Token repo broken" |
| Session cookie not sent | SameSite/Secure/Domain/Path, third-party blocking | "Authorization misconfigured" |
| Public HTTPS lacks HSTS | CDN/ingress owner, redirects, and TLS config | "Spring app is definitely missing code" |
| Authorization 403 with valid CSRF token | Role/scope/object ownership | "CSRF token invalid" |
| CSP blocks payment iframe | frame-src, frame-ancestors, and vendor sandbox | "CORS blocks checkout payments" |

**Never disable CSRF/CORS/CSP/HSTS just to make 403 indicators vanish.** Identify the layer making the decision and fix the root cause.

## 9. HTTP Firewalls and URL Normalization Are Path-Interpretation Risks

### 9.1. Servlet StrictHttpFirewall Protects Request-Matching Consistency

Spring Security Servlet uses **HttpFirewall** at **FilterChainProxy**; **StrictHttpFirewall** can reject disallowed URL representations, methods, or hosts/headers. This reduces the risk of proxies, Servlet containers, security matchers, and MVC handlers interpreting paths differently.

Items to check:

- Encoded slashes/backslashes or unusual percent encoding.
- Semicolons/matrix params, dot segments, and multiple separators.
- Strings with control characters or ambiguous path normalization.
- Unsupported methods such as TRACE per policy.
- Host spoofing and forwarded-header trust boundaries.
- SecurityMatcher routing between the browser cookie chain and Bearer-only chain.

A firewall-rejected request can raise **RequestRejectedException before the MVC controller**. Do not expect @ControllerAdvice to catch every rejection. Also never equate **aggregate HTTP 400s** with confirmed Spring firewall events: gateways or Servlet containers may reject requests before the app.

### 9.2. Trade-Offs When Relaxing the Firewall

Seeing one legacy client hit 400 when a URL contains a semicolon **is not sufficient reason to enable setAllowSemicolon(true) globally**. The same applies to encoded slashes or backslashes. You must:

1. Prove the case reaches the Spring firewall rather than being rejected by a proxy/container.
2. Define canonical paths and actual path parameter semantics.
3. Verify securityMatcher/authorization and MVC mappings interpret routes identically.
4. Evaluate changing the client contract or moving data to query/body before relaxing rules.
5. Write negative tests for dangerous path variants and authorization bypasses.
6. Record a narrow-scope exception with owner, approver, sunset, and rollback trigger.
7. Test through **real gateway + Servlet connector**, not just MockMvc.
8. Keep metrics **source-aware**: WAF, connector, Spring firewall, authorization, and CSRF are distinct buckets.

If a gateway decodes a URL before reaching the application, StrictHttpFirewall may **no longer see the raw encoded representation**; tests must traverse the real public topology.

### 9.3. WebFlux Does Not Share Servlet's HttpFirewall

For Reactive, examine **Reactor Netty/HTTP server parser, WebFlux routing, Gateway WebFilters, and SecurityWebFilterChain**. Never reach for Servlet's StrictHttpFirewall class as a WebFlux solution. Even with the same invariant ("disallow path variants bypassing authorization"), implementation paths and evidence differ.

### 9.4. Never Let Monitoring Create a New Vulnerability

RequestRejectedException can contain raw request URIs or control characters in its message. Never log raw exception.getMessage(), queries, Cookies, Authorization, CSRF tokens, or user-supplied Hosts. Use finite reason categories **confirmed/unclassified**, route group, and release. Apply the same data minimization and input bounds to CSP reports.

An API rejected by the firewall **does not prove the request is an attack**, because client/gateway bugs can still produce malformed URLs. Passing the firewall **does not prove authorization**: authorization, CSRF, validation, and business invariants must still run.

## 10. Multi-Layer Evidence Matrix: Testing What Actually Needs Proof

### 10.1. The "Right Layer, Right Conditions, Right Outcome" Rule

| Evidence | Proves Well | Cannot Prove Alone |
| --- | --- | --- |
| Policy normalizer unit test | Parser logic, route grouping, allowed values | Real gateway/browser behavior |
| Spring Test MockMvc | Servlet FilterChainProxy, CSRF/authz, app headers | CDN headers, browser SameSite enforcement |
| WebTestClient | Reactive filters, CSRF/authz, WebFlux CORS | Servlet StrictHttpFirewall, raw Netty parser when in-memory |
| Embedded real server | HTTP parsing + app security integration | Public CDN/WAF rewrites |
| Browser E2E | Cookie/CORS/CSP/HSTS behavior in target browsers | All browsers, all regions, server incidents |
| Public-edge HTTPS probe | CSP/HSTS/redirects/Host on final responses | User business authorization |
| Synthetic negative probe | Rejected requests matching contract | All possible attack variants |
| Production metrics | Shifts by release/route/region | Attacker intent or root cause from status codes alone |
| Source review / ADR | Rationale, scope, assumptions, and owner | Runtime or browser adherence |

**A green code test does not automatically prove a public-edge invariant.** For example, MockMvc observes Content-Security-Policy while the CDN serves HTML without that header. Conversely, a browser receiving valid CSP still does not prove Spring CsrfFilter is active.

### 10.2. Evidence Requires Both Positive and Negative Cases

Example CORS control:

~~~text
POSITIVE:
  origin = https://app.example.com
  method = POST
  requested header = x-csrf-token
  preflight -> allowed per policy
  actual cookie-auth POST with CSRF -> completes business action

NEGATIVE:
  origin = https://untrusted.example.net
  credentialed preflight -> granted no CORS access
  actual cookie-auth POST missing CSRF -> blocked
  business state -> unchanged
~~~

Example CSP control:

~~~text
POSITIVE:
  reviewed frontend JS bundle -> executes
  approved payment iframe -> operates on /checkout

NEGATIVE:
  inline script fixture without nonce/hash -> blocked by Enforce
  untrusted frame/script origin -> blocked from running/loading
  policy baseline -> object-src 'none', frame-ancestors per design
~~~

**Common false positive:** writing only negative tests and seeing every request blocked, including legitimate ones. **Common false negative:** asserting only status 200 while security headers vanish or data mutations happen before a 403. Both directions are therefore mandatory.

### 10.3. Proving the Intended Security Chain Is Actually Selected

A policy may enable CSRF on the browser SecurityFilterChain while `/api/browser/orders` is rewritten by a gateway to `/api/m2m/orders`. If it matches the Bearer-only chain with CSRF disabled, the threat model is broken.

Required test cases:

| Request | Expected Chain | Expected Result |
| --- | --- | --- |
| GET /login | Browser | Public login page per policy |
| POST /login missing CSRF | Browser | Denied |
| POST /api/browser/orders with session, missing CSRF | Browser | Denied, no mutation |
| POST /api/browser/orders with session, valid token | Browser | Authz/business validation proceeds |
| POST /api/m2m/jobs cookie only | Bearer-only | Unauthorized |
| POST /api/m2m/jobs with valid Bearer | Bearer-only | Reaches authorization/handler |
| POST /api/browser/orders with Bearer but no session | Browser | Does not auto-bypass CSRF per policy |
| Unexpected /internal/** route | Fallback | Deny, never becomes public |
| Encoded path or separator variant | Firewall/authorized chain | Never falls into a weaker chain |
| POST /api/m2m/jobs with cookie but no Bearer | Bearer-only | Cookie never substitutes for Bearer |

**Request matchers must be tested after proxy rewrites.** A mocked Test Slice runs through the security chain without reproducing gateway path canonicalization. Use real server/edge tests for high-risk variants.

## 11. Servlet: MockMvc Tests Verifying Configuration, Not Just 200 Responses

The examples below assume **spring-security-test**, Spring Boot 3, and a class holding a Spring Security-wired **MockMvc mvc**. They assume real routes exist: `/api/browser/orders` uses sessions; `/api/m2m/jobs` requires Bearer; `/api/browser/csrf` is the token bootstrap endpoint if the app provides one. Adjust expected statuses to match real business controllers and authorization.

### 11.1. Cookie Browser POST Must Pass Through CSRF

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
class BrowserCsrfInvariantTests {

    @Autowired MockMvc mvc;

    @Test
    void cookieAuthenticatedPostWithoutCsrfIsDenied()
            throws Exception {
        mvc.perform(post("/api/browser/orders")
                .with(user("alice"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void validCsrfAndAuthorizationCanReachBusinessHandler()
            throws Exception {
        mvc.perform(post("/api/browser/orders")
                .with(user("alice"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"sku\":\"P100\",\"quantity\":1}"))
            .andExpect(status().is2xxSuccessful());
    }
}
~~~

This tests **filter behavior**, without proving real login/cookies by itself; the `user()` helper injects a test security context. Add assertions verifying **order count did not increase** on the denied case, plus integration tests exercising real session cookies and token lifecycles for browsers. If Alice lacks permission or the controller returns 201, adjust the positive test to the contract—never change the route to permitAll just to make the test green.

### 11.2. Bearer-Only Chain Rejects Cookie Fallbacks

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import jakarta.servlet.http.Cookie;
import org.junit.jupiter.api.Test;

// Snippet inside a class with MockMvc mvc and a live M2M route.
@Test
void sessionCookieAloneCannotAuthenticateM2m()
        throws Exception {
    mvc.perform(post("/api/m2m/jobs")
            .cookie(new Cookie("JSESSIONID", "synthetic-cookie")))
        .andExpect(status().isUnauthorized());
}

@Test
void validBearerSecurityContextReachesM2mHandler()
        throws Exception {
    mvc.perform(post("/api/m2m/jobs")
            .with(jwt()))
        .andExpect(status().is2xxSuccessful());
}
~~~

**Important:** `jwt()` is a test helper and **does not prove JWT signature, issuer, audience, or expiry verification** in the production decoder. Test with real signed tokens and resource-server config in the integration suite. The cookie-only case must remain unauthenticated even when a client sends cookies from an active browser login session.

### 11.3. Checking Headers Emitted by Servlet

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Test body snippet in an app where GET / returns HTML.
mvc.perform(get("/"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("object-src 'none'")))
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("frame-ancestors 'none'")));
~~~

Header tests **do not prove browsers enforce CSP**, and do not apply to HTML hosted on a separate CDN. HSTS may only be written on requests Spring treats as HTTPS; therefore use an **HTTPS public-edge probe** to verify real HSTS rather than forcing MockHttpServletRequest's scheme and treating it as final proof.

### 11.4. CORS Preflight with an Approved Origin

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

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

Preflights require no browser session cookie. Add a negative test for **untrusted Origins**, proving no credentialed browser access is granted. CORS allowing preflight never implies unsafe POSTs bypass CSRF.

### 11.5. Login/Logout and SPA Token Representation Need Full-Flow Tests

~~~text
1. GET /api/browser/csrf -> token materialized + no-store.
2. POST /login with current token + session cookie.
3. After login success -> GET fresh CSRF token.
4. POST /api/browser/orders with same session and new token -> success.
5. POST same route without token -> denied/no mutation.
6. POST /logout with current token -> logout/session transition.
7. Stale token after logout -> rejected or requires new auth flow.
8. Multi-tab and session-expiry behavior -> defined client recovery.
~~~

**Never print tokens in CI logs.** With Spring Security 6.x, distinguish **raw cookie tokens** from **XOR-masked request attribute tokens**; tests must exercise the app's real repository/handler. A frontend POST 403 right after login is commonly a stale token or session mismatch, not a reason to automatically disable CSRF.

## 12. WebFlux: WebTestClient and Multi-Chain Behavior Verification

### 12.1. CsrfWebFilter Still Operates on Cookie Browser Routes

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import java.util.Map;

// Snippet in WebFlux test context with WebTestClient.
webTestClient.mutateWith(mockUser("alice"))
    .post().uri("/api/browser/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("alice"))
    .mutateWith(csrf())
    .post().uri("/api/browser/orders")
    .bodyValue(Map.of("sku", "P100", "quantity", 1))
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

Add integration tests using real **WebSession cookies**, authentication success/logout, and CSRF token bootstrap. Spring Security test helpers do not verify browser SameSite/CORS or session ID rotation.

### 12.2. Bearer-Only Routes Must Verify Cookie-Only Does Not Authenticate

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;
import java.util.Map;

// Omit mutateWith(mockUser()) because this test verifies that
// cookie-only requests create no auth context in the M2M chain.
webTestClient.post().uri("/api/m2m/jobs")
    .cookie("SESSION", "synthetic-cookie")
    .bodyValue(Map.of("job", "demo"))
    .exchange()
    .expectStatus().isUnauthorized();

webTestClient.mutateWith(mockJwt())
    .post().uri("/api/m2m/jobs")
    .bodyValue(Map.of("job", "demo"))
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

Adjust cookie names/session policies to match the live WebFlux app. `mockJwt()` **does not replace testing real JWT signature verification**; additionally, route handlers must exist and test users/claims must hold appropriate permissions.

### 12.3. Reactive CORS and Policy Headers

~~~java
import org.springframework.http.HttpHeaders;

// GET HTML actually served by the WebFlux app.
webTestClient.get().uri("/")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueMatches(
        "Content-Security-Policy",
        ".*object-src 'none'.*");

// OPTIONS trusted Origin for the browser API.
webTestClient.options().uri("/api/browser/orders")
    .header(HttpHeaders.ORIGIN, "https://app.example.com")
    .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "POST")
    .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
        "content-type,x-csrf-token")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
        "https://app.example.com");
~~~

Configure a real **Reactive CORS source** so OPTIONS passes; the sample in section 6 omitted CORS sources. Header tests cover only **HTML served by WebFlux**, never implying separate HTML/CDNs are protected.

### 12.4. HTTP Parsers and WebFlux Tests Are Not Servlet Firewall Tests

If a URI contains semicolons, encoded slashes, or double encoding:

- In-memory WebTestClient may not reproduce raw request-target handling identically to Reactor Netty.
- Reactor Netty may reject before ServerWebExchange.
- A WebFlux gateway may rewrite URLs before reaching the application.
- Servlet StrictHttpFirewall has different semantics.

Therefore path-matcher invariants require **real HTTP server + gateway synthetic probes**, never blindly interpreting a WebFlux 400 as a Servlet `RequestRejectedException`.

## 13. Production Evidence: Safe Telemetry, Measurement Definitions, and Reliability

### 13.1. Separate HTTP Outcomes from Confirmed Rejection Reasons

A 403 request may originate from **CsrfFilter, AuthorizationFilter, WAF, or gateway**. A 400 request may come from **StrictHttpFirewall, the HTTP parser, or JSON validation**. A CSP violation report may come from a browser, an extension, or a spoofing client.

Therefore do not build a single `security_attacks_total` counter aggregating all 400/403 responses. Instead:

~~~text
http_requests_total
  source=http-server | edge-gateway
  status_class=2xx | 3xx | 4xx | 5xx

http_security_decisions_total
  control=csrf | authorization | authentication | firewall | cors | waf
  decision=allow | deny | error
  reason=bounded_reason_code
  evidence_level=confirmed | inferred | unclassified
~~~

These names are a **proposed schema**, not default Spring Security metrics. Label sets must be finite and reviewed against reality. **`reason=invalid_csrf`** must only be emitted when the actual handler confirms a CSRF exception, never assigned to every 403.

### 13.2. Structure of a Safe Audit Event

~~~json
{
  "event": "http.security.decision",
  "layer": "spring-security-servlet",
  "control": "csrf",
  "decision": "denied",
  "reason": "invalid_or_missing_actual",
  "routeGroup": "orders",
  "methodClass": "UNSAFE",
  "statusClass": "4xx",
  "release": "build-r84",
  "policyRevision": "csrf-v3",
  "requestId": "req-8e5a"
}
~~~

Values for **routeGroup, reason, policyRevision** must come from reviewed mappings and config. Never use raw paths/userIds/queries as route groups. Request IDs tie together **access-controlled** logs/traces and must never become metric labels.

Never store:

- Raw or masked/XOR CSRF tokens, Cookies/JSESSIONID, Authorization/JWTs, or refresh tokens.
- HTTP request/response bodies containing passwords, PII, or business payloads.
- CSP script-sample, document URL/query/referrer, or original-policy from untrusted reports.
- `RequestRejectedException.getMessage()` containing raw request URIs/encoded input.
- Client-controlled raw Origin/Host/User-Agent as metric labels.
- IPs/user IDs/session IDs inside Prometheus dimensions.
- Trace baggage carrying user credentials or request bodies.

**Data minimization must happen before shipping telemetry to APM/SIEM**, not merely hiding columns in dashboards. Even when parsers fail, exception loggers must never dump raw reports or bodies.

### 13.3. Metrics Needed to Defend Security Rationale

| Control / Invariant | Production Signal | Interpretation Notes |
| --- | --- | --- |
| CSRF-01 | Confirmed CSRF deny rate by route/release | A spike may signal regression or probing |
| CORS-01 | OPTIONS failure by trusted/untrusted origin class | Preflight fail is not a POST CSRF deny |
| CSP-01 | CSP Enforce header contract PASS at HTML HTTPS edge | Do not check JSON API CSP alone |
| CSP-02 | Synthetic browser negative script fixture PASS | Report-Only does not block without baseline Enforce |
| HSTS-01 | HTTPS edge HSTS policy version/pass | HSTS applies only after HTTPS; browser caching matters |
| FIREWALL-01 | Confirmed firewall deny and path probe PASS | 400 from container/WAF does not mean Spring firewall rejected |
| AUTHZ-01 | Deny by policy group + negative object access tests | Valid CSRF token never grants data access |
| SESSION-01 | Login/logout/first unsafe POST completion | Cookie behavior can vary across browsers |
| M2M-01 | Cookie-only request synthetic deny | Never label Bearer-only if cookie fallback exists |
| LOG-01 | Redaction synthetic canary PASS across all sinks | Hiding dashboard columns is insufficient if APM stores data |
| DRIFT-01 | Policy revisions consistent across edge/app/regions | One region may retain stale config |

### 13.4. Rates Need Denominators and Clear Purpose Separation

For example:

\[
\text{CSRF deny rate} =
\frac{\text{Unsafe requests rejected by CsrfFilter/CsrfWebFilter}}
{\text{Unsafe requests actually entering CSRF-protected routes}}
\]

A rate is meaningful only when you know the **denominator**. Counting all CDN requests in the denominator hides breakage on a small route; counting only failing sessions exaggerates noise. Compare **route group, release, browser family, and user-flow success** alongside sample size.

For CSP, **CSP report volume is not XSS attack volume**: differing browser reporting support, extension noise, collector outages, sampling, and forged reports distort raw counts. Pair telemetry with browser E2E, client error rates, and CSP header contracts.

### 13.5. Data Retention and Evidence Freshness

A PASS evidence record must capture:

- Actual build/release artifact revision.
- Resolved Spring Security dependency/Java/runtime version.
- Security policy revision, origin/route scope, and Servlet/Reactive stack.
- Test ID + expected invariant + outcome.
- Environment, observed-at timestamp, and emitter source.
- Owner, reviewer, validity window, and re-run triggers.
- Link to aggregate/synthetic evidence, **containing zero user tokens/sessions**.

Whenever CDN/proxy behavior, dependencies, authentication mechanisms, or browser behaviors change, **older evidence may no longer hold**. Schedule periodic re-verification for key invariants and flag **stale/unknown evidence** instead of displaying green PASS badges from months ago.

## 14. Change Management: Config Provenance, Exceptions, and Policy Drift

### 14.1. Policy Provenance Must Trace Across Every Layer

A request can inherit policies from multiple layers:

~~~mermaid
flowchart LR
    A["Git ADR + threat model"] --> B["Application config"]
    A --> C["CDN / WAF / ingress policy"]
    B --> D["Spring Security resolved chains"]
    C --> E["Public HTTPS edge"]
    D --> E
    E --> F["Browser runtime behavior"]
    F --> G["Synthetic probes + metrics"]
    G --> H["Review / risk register"]
~~~

The **source of truth** is more than YAML application.properties. It must capture **who decided, why, which scope, which deployment layers carry the policy, and where final evidence was observed**.

Reconcile across:

1. Code reviews and approved branches/commits.
2. Artifact digests/dependency locks or BOMs.
3. Runtime-resolved security chain ordering and filter presence.
4. CDN/ingress/WAF policy revisions.
5. Browser HTML origin response headers.
6. Synthetic security probes combined with business E2E.
7. Active/expired exceptions and formal risk acceptances.

### 14.2. Configuration Must Never Fall Back to Weaker Modes When Variables Are Missing

Anti-pattern:

~~~java
// ANTI-PATTERN: missing config can silently drop protection.
boolean csrfEnabled =
    Boolean.parseBoolean(System.getenv("CSRF_ENABLED"));

// When missing, many runtimes evaluate this to false.
// Never make disabled an unintended default.
~~~

Replace with **typed configuration and fail-fast validation**, for example:

~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.http-protection")
public record HttpProtectionPolicy(
    String mode,
    String revision
) {
    public HttpProtectionPolicy {
        if (!"enforce".equals(mode)
                && !"report-only".equals(mode)) {
            throw new IllegalArgumentException(
                "Unsupported protection mode");
        }
        if (revision == null || revision.isBlank()) {
            throw new IllegalArgumentException(
                "Policy revision is required");
        }
    }
}
~~~

This is an **example validation for a mode-based policy** (suited for CSP transitions); **never apply a global report-only toggle across CSRF/authorization/firewall**. Controls like CSRF have no Report-Only mode equivalent to CSP; never introduce a shared `securityMode=report-only` flag that accidentally turns off enforcement everywhere.

In production, also validate directive values, trusted origins, URL matchers, token repositories, session/cookie policies, and invalid setting pairs. A simple string check does not replace policy linters or threat reviews.

### 14.3. Linters and Policy Diffs in CI

A security policy gate can enforce rules such as:

| Rule | Outcome on Violation |
| --- | --- |
| Browser cookie-auth API switches to csrf.disable() | Fail or require tested security review |
| CORS Allow-Origin wildcard with credentials | Fail |
| New securityMatcher shifts a route onto a weaker chain | Fail negative matchers test |
| CSP Enforce drops required object-src/base-uri/frame-ancestors | Fail header contract |
| CSP enables unsafe-inline/eval without bounded exception | Block promotion |
| HSTS includeSubDomains/preload changed without domain inventory | Security approval required |
| StrictHttpFirewall relaxes encoded separators/semicolons | Negative authorization suite and review required |
| Session cookie loses Secure/HttpOnly | Fail browser/edge tests |
| JWT cookie fallback appears in Bearer-only chain | Fail cookie-only test |
| HTTP security logs begin recording raw headers/body/tokens | Fail synthetic canary redaction |
| Public HTTPS edge lacks CSP/HSTS despite source config | Fail edge contract |
| Exception past expiry or missing owner | Fail promotion or require approved renewal |

Linters should inspect **resolved configs or deploy artifacts** wherever possible rather than merely grepping source. For instance, CSP headers might be injected or stripped at a gateway outside the JVM.

### 14.4. Policy Drift Is Not Just Config File Divergence

Forms of drift:

- Pod A and Pod B run different **Spring Security minor versions** or CSRF handlers.
- Browser HTML CDN serves an old CSP Enforce revision while the app serves a newer one.
- One region's ingress drops HSTS or alters CORS Allow-Headers.
- A production canary accidentally runs Report-Only instead of Enforce.
- A route migrates from session cookie auth to a Bearer/cookie hybrid without updating the threat model.
- One service relaxes **StrictHttpFirewall** while another does not.
- Session store or key rotation settings diverge across pods, spiking CSRF/session errors.
- Payment/captcha vendors change hosts without allowlist review.

Never detect drift solely by diffing **application.yaml**. Use edge/regional synthetic probes, resolved dependency fingerprints, and runtime chain-selection tests.

### 14.5. Evidence Gates for Rollout/Canary

~~~text
GATE 1: Threat model + scope / assumptions reviewed
GATE 2: Config/linter + resolved dependency / policy revision PASS
GATE 3: Security negative tests + zero side effects PASS
GATE 4: Positive browser/API business flows PASS
GATE 5: Public HTTPS CSP/HSTS/CORS/cookie contract PASS
GATE 6: Canary/control monitored, legitimate SLO stable
GATE 7: Zero telemetry secret leaks, rollback ready
PROMOTE: only when critical gates PASS
STOP: if an invariant breaks, critical auth/checkout FAILS,
      or policy drift expands blast radius
~~~

**Never use zero alerts as the sole gate condition.** If the CSP collector disconnects, zero reports indicate an observability outage. If bot traffic pushes 403 counts up, do not roll out a weaker config by default. Decisions require evidence from both **security tests** and **legitimate user flows**.

### 14.6. Rollback Also Needs a Threat Model

Rolling back a JAR alone may fail to fix an incident if frontend bundles/CDN CSP, CORS policies, or gateway rewrites remain on newer revisions. Conversely, rolling back cookie/session logic can leave **existing browser sessions** holding incompatible tokens/cookies.

Maintain a **known-good tuple**:

~~~text
frontend-html-revision
application-artifact-digest
spring-security-bom-revision
security-policy-revision
gateway-waf-cdn-policy-revision
session-cookie-storage-policy
synthetic-evidence-bundle
~~~

After rollback, re-run:

- Legitimate login → token refresh → unsafe business POST.
- Unsafe POST missing CSRF blocked with zero side effects.
- Bearer-only routes rejecting cookie-only requests.
- CSP Enforce/browser fixtures, HSTS/CORS at public HTTPS edge.
- URL normalization negative tests and cross-chain authz.
- Telemetry storing zero credentials.

**A clean rollback does not merely mean pods report healthy.** It must restore critical invariants and target user flows.

## 15. Runbook: Making Evidence-Based Decisions Instead of Reacting to Status Codes

### 15.1. Runbook A — After Release, SPA Logs In Yet First POST Returns 403

**Observation:** First-POST success rate after login drops; total CSRF 403s rise.

1. Confirm whether requests hit **CsrfFilter/CsrfWebFilter** or were blocked by gateway/WAF/authorization; never classify by status alone.
2. Compare frontend/backend releases, CSRF repository, and resolved token request handler config.
3. Verify GET CSRF bootstrap **materializes the token**, carries no-store, and shares the same session cookie as POST.
4. Verify whether auth success clears prior tokens and whether the SPA fetches a fresh token before posting.
5. For cookie-to-header, inspect **raw XSRF cookie vs XOR-masked representation**, header name, and cookie scope.
6. Confirm CORS preflight succeeds; if the browser never dispatches the actual POST, it is not a POST CSRF denial.
7. Reproduce with a test account and real browser, never pasting CSRF tokens/session IDs into tickets.
8. If critical flows degrade, halt canary or roll back a compatible **frontend+backend/policy tuple**.
9. Re-run negative tokenless POST and positive valid POST tests; never "fix" via csrf.disable().
10. Update evidence records and ADRs if architecture/assumptions changed.

**Permitted conclusion:** "There is a lifecycle or CSRF contract regression in flow X" once evidence supports it. Never label legitimate users as a "CSRF attack" merely because of a 403.

### 15.2. Runbook B — HTTP 403 Spikes While Login/Checkout Remain Unaffected

1. Separate confirmed CSRF denials, authorization denials, and WAF/gateway 403s.
2. Inspect route groups, methods, status classes, releases, and **scrubbed** security decision categories.
3. Compare against baselines and security synthetic probes rather than relying on single IPs/User-Agents.
4. If malformed requests are blocked by firewall/WAF and user flows stay healthy, **do not relax firewalls or disable CSRF automatically**.
5. If logs lack raw request-targets, do not enable broad verbose logging to capture more; use controlled staging reproducers.
6. Check rate-limit/availability impact, bot patterns, and legitimate-client false positives.
7. Record status as **suspected abuse / unclassified / integration regression** based on evidence, without asserting unproven intent.

### 15.3. Runbook C — MockMvc Sees CSP While Public Browsers Do Not

**Observation:** App tests show CSP Enforce, while browser HTML responses lack it or show a different header.

1. Identify the true **HTML origin**: Spring MVC, WebFlux, frontend CDN, or gateway.
2. Inspect headers on the public HTTPS document, not merely JSON APIs.
3. Check whether CDN/ingress strips, appends, or caches stale policies.
4. Check for **two Enforce policies** accidentally applied concurrently, or Enforce misconfigured as Report-Only.
5. Compare frontend bundle, nonces/hashes, and policy revisions from the same release.
6. Run browser fixtures confirming unapproved inline scripts are blocked; test legitimate checkout/SSO.
7. Fix at the layer owning the HTML header; roll out canary with synthetic edge probes.
8. Never enable unsafe-inline/script-src wildcards merely to silence reports.

### 15.4. Runbook D — HSTS or Cookies Misbehave Behind TLS Termination

1. Observe public HTTPS responses and HTTP redirects rather than inferring from internal schemes.
2. Inspect trusted forwarded headers; internet-supplied X-Forwarded-Proto/Host must be sanitized.
3. Check Set-Cookie Secure/HttpOnly/SameSite/Domain/Path downstream of proxies.
4. Evaluate includeSubDomains/preload scope **before** increasing HSTS max-age.
5. Use target browsers to verify HSTS/cookie behavior, not curl alone.
6. If login loops stem from cookie scope, fix cookie/proxy settings; never disable CSRF/CORS as a workaround.
7. Note rollback risk: browser HSTS caches persist for the advertised duration.

### 15.5. Runbook E — Encoded Path Unexpectedly Bypasses Authorization Matcher

**This is potentially severe.**

1. Halt rollout or isolate the deployment once negative tests reveal a path variant reaching a route meant to be blocked.
2. Identify which layer decodes/rewrites paths and the **canonical path** each layer sees.
3. Compare Servlet StrictHttpFirewall, securityMatcher, MVC mappings, and gateway behavior.
4. For WebFlux, check Netty parser, WebFilters, and SecurityWebFilterChain without applying Servlet assumptions.
5. Never block only one literal payload string while ignoring variants or sibling routes.
6. Restore known-good firewall/gateway/security chain policies; run negative authorization and CSRF side-effect tests.
7. Investigate whether unauthorized data side effects occurred, coordinating security incident response if needed.
8. Add the case to the regression suite with clear scope/risk definitions and evidence.

### 15.6. Runbook F — CSP Collector or HTTP Logs Store Session Data

1. Restrict raw payload sources and APM/SIEM read access; never paste tokens into tickets or chat.
2. Determine whether **CSRF tokens alone**, JSESSIONID, refresh JWTs, Authorization headers, reset tokens, or PII were stored.
3. Scope impact across CDN/WAF, app logs, traces, queues/DLQ, backups, and vendor exports.
4. If session credentials or JWTs leaked, follow incident policy for invalidation/rotation; **never equate every exposed CSRF token with full account takeover**.
5. Remediate with **allowlist schemas and pre-persistence scrubbing**; retain route group/control/reason/release.
6. Run synthetic canaries in staging confirming sinks no longer retain fake secret strings.
7. Execute retention/deletion per owner and applicable obligations; never claim all copies were purged before completing inventory.
8. Add LOG-01 to canary gates and audit recurring verbose logging.

### 15.7. Runbook G — One Pod/Region Has Different CSP, CORS, or CSRF Behavior

1. Run multi-region probes and **secret-free** config fingerprints.
2. Compare application artifacts/BOMs/CSRF handlers, gateway/CORS/CSP rules, and session repositories.
3. Verify request routing and actual selected security chains, especially cookie/Bearer boundaries.
4. Isolate instance groups holding **weaker policies** or causing user outages, weighted by blast radius.
5. Redeploy immutable configs from CI/CD pipelines; never patch production manually without updating the source of truth.
6. Re-run browser E2E, edge header probes, CSRF/authz negative tests, and session flows.
7. Mark prior evidence invalid once policy revisions change.

### 15.8. Runbook H — An Exception Expired Yet Cannot Be Removed Immediately

1. Verify owner, original rationale, and whether routes/assets still depend on it.
2. Measure compatibility via staging/browser E2E; never assume the exception is still needed.
3. If renewal is necessary, record **residual risk, new expiry, reviewer, and tests**; never auto-renew indefinitely.
4. Propose migrations: fix client URLs, self-host scripts, move to BFF, or drop deprecated SDKs.
5. Remove the exception on canary; watch positive user flows and negative security tests.
6. If ownerless or unscoped, block promoting new exceptions and escalate the decision.

### 15.9. Triage Decision Tree

~~~mermaid
flowchart TD
    A["Security anomaly after change"] --> B{"Security invariant broken?"}
    B -->|Yes| C["Stop rollout, isolate, rollback, and investigate"]
    B -->|Unclear| D["Identify source/layer and inspect evidence"]
    B -->|No| E{"Legitimate user flow impacted?"}
    E -->|Yes| F["Reproduce / compatible rollback"]
    E -->|No| G["Classify abuse/noise, continue observing"]
    D --> H["Security negative + positive probes"]
    H --> B
    C --> I["Verify fixed invariant + no side effect"]
    F --> I
    G --> J["Update ledger, thresholds, and review dates"]
    I --> J
~~~

**Rule:** A single anomaly can stem from **two concurrent causes**, such as bot scanning raising 403s while a frontend update breaks CSRF. Never force every signal into one hypothesis across multi-layer observations.

## 16. Scenario Exercises and Evidence Grading Criteria

### 16.1. Exercise A — Threat Model an SPA with a Cookie-Authenticated API

Create an **asset → actor → entry point → trust boundary → threat → control → invariant → evidence** matrix covering login, profile update, payment, and logout.

**Passes when:**

- Distinguishes same-origin vs same-site.
- Identifies session cookies as ambient credentials requiring CSRF evaluation.
- Includes positive/negative CSRF tests and session lifecycle tests.
- Includes CORS preflight tests with exact trusted Origins.
- States residual risk if XSS occurs on the trusted origin.

### 16.2. Exercise B — Review a Decision to Disable CSRF

Suppose a team proposes:

~~~java
csrf(csrf -> csrf.disable())
~~~

arguing the API returns JSON and uses JWTs. Write a **decision record** proving whether tokens travel in Bearer headers or cookies, and test cookie fallbacks plus refresh-cookie authentication.

**Passes when:** Rejects JSON/stateless/JWT as automatic CSRF exemptions; includes route/method scope and cookie-only negative tests.

### 16.3. Exercise C — CSP Exists Yet Browsers Execute Unapproved Inline Scripts

Check CSP Enforce vs Report-Only, nonces/hashes, and actual HTML origin. Use a harmless staging fixture and browser E2E to prove enforcement.

**Passes when:** Looks beyond header presence; identifies which policy enforces on which document response. Never enables unsafe-inline to make tests green.

### 16.4. Exercise D — HSTS Policy Change at the CDN

Product wants to enable includeSubDomains and preload with a long max-age. Build a domain inventory, rollback risk analysis, public HTTPS probes, and decision review.

**Passes when:** Identifies plain-HTTP subdomains, owners, and browser caching scope. Never validates HSTS via plain HTTP curl.

### 16.5. Exercise E — Legacy Client Uses Semicolons / Encoded Slashes

A client hits HTTP 400 after a gateway migration. Reproduce across gateway → Servlet container → StrictHttpFirewall, comparing normalized paths and securityMatcher. Propose URL contract fixes or a scoped/expiring exception.

**Passes when:** Includes negative tests proving zero path-authz bypass and never disables the firewall globally just to cut HTTP 400s.

### 16.6. Exercise F — WebFlux and Servlet in the Same System

A Reactive gateway fronts a Servlet backend, while another WebFlux API uses WebSession. Design separate tests for Reactive CORS/CSRF, Servlet firewall/CSRF, and the public edge.

**Passes when:** Never copies HttpSecurity/StrictHttpFirewall to WebFlux; distinguishes in-memory WebTestClient from real server parsers.

### 16.7. Exercise G — Build an Auditable Control Register

Select three controls: **CSRF, CSP, and HTTP firewall**. Write each record with asset, boundary, scenario, invariant, evidence ID, policy revision, owner, residual risk, revisit trigger, and rollback.

**Passes when:** Each control has at least one positive and one negative test; evidence contains zero secrets or raw user request data.

### 16.8. Exercise H — CORS and CSRF Both Fail After Release

Browsers report CORS errors; servers see no POSTs, yet record OPTIONS 401s. After fixing OPTIONS, POSTs return 403 due to stale tokens.

**Passes when:** Classifies **two distinct failures**, fixes CORS first then token refresh; never blames OPTIONS 401 on MissingCsrfTokenException.

### 16.9. Exercise I — Production CSP Reports Drop to Zero

The collector went down during an Enforce rollout, yet the dashboard only displays "0 violations".

**Passes when:** Includes synthetic report canaries, browser execution fixtures, and collector availability monitors; never declares safety from missing signals.

### 16.10. Exercise J — Config Drift Across Multiple Regions

Region A serves SPA HTML from CDN with CSP Enforce; Region B has only Report-Only and a backend on a different CSRF handler version. Define a rollout gate.

**Passes when:** Compares policy revisions, cookie/session flows, CSP browser tests, and known-good rollback tuples; never diffs application.properties alone.

### 16.11. Exercise K — Design Threat-Aware Alerting

Build distinct panels for confirmed CSRF denies, authz 403s, firewall 400s, WAF 403s, CSP violations, and login/checkout success.

**Passes when:** Uses low-cardinality labels, proper denominators, release/canary comparisons, and never infers attackers solely from IPs or 403 counts.

### 16.12. Exercise L — Time-Bounded Security Exception

A partner needs a new CSP frame-src and a new CORS origin for 60 days. Draft an ADR, legitimate/untrusted cross-origin tests, and a sunset plan.

**Passes when:** Rejects wildcard credentialed CORS, assigns owner/expiry and SDK-change review triggers. Blocks policy promotion without evidence.

## 17. Release Checklist and Core Principles

### 17.1. Control–Threat–Evidence Checklist

| Item | PASS Criteria |
| --- | --- |
| **Scope** | Assets, actors, origins, routes, and trust boundaries documented |
| **Authentication** | Browser cookies, Bearer-only, webhooks, and session fallbacks verified |
| **Threat scenario** | Each exception/control states concrete threats and rationale |
| **Security invariant** | Testable conditions and expected side-effect bounds defined |
| **Control register** | Owner, revision, assumptions, residual risk, and revisit trigger |
| **CSRF** | Tokenless/wrong-token unsafe cookie mutations blocked; auth transitions valid |
| **CORS** | Trusted preflights succeed; untrusted credentialed access denied |
| **CSP** | Enforce/Report-Only clear, right HTML origin, nonces/hashes and sources reviewed |
| **Security headers** | Clickjacking, base-uri, object-src, and form-action follow threat model |
| **HSTS/TLS** | Public HTTPS and domain scope backed by evidence; untrusted forwarded headers ignored |
| **Cookie/session** | Secure, HttpOnly, SameSite, and session fixation/rotation/expiry enforced |
| **HTTP firewall** | Path/method variants never bypass SecurityFilterChain and authz |
| **Servlet** | SecurityFilterChain ordering, request handler/repository, and MockMvc tests PASS |
| **Reactive** | SecurityWebFilterChain, WebSession/CsrfWebFilter, and WebTestClient tests PASS |
| **Proxy/CDN** | Edge rewrites, headers, TLS, caching, Host, and route policies aligned |
| **Evidence** | Positive+negative tests, browser E2E, and public probes match revisions |
| **Metrics** | Source-aware reasons, low-cardinality labels, legitimate-flow SLO |
| **Privacy** | Zero Cookies/JWT/CSRF/URL queries, CSP samples, or raw bodies logged |
| **Exceptions** | Reviewed, scoped, owned, time-bounded, with fallback/rollback |
| **Drift** | App/BOM/edge/region revisions synchronized and monitored |
| **Rollout** | Canary gates define PASS/FAIL, with named stop-deployment owner |
| **Rollback** | Known-good tuple and security invariants re-verified |
| **Post-deploy** | Synthetic monitoring, stale-evidence detection, and review cadence |

### 17.2. Fourteen Core Principles to Remember

1. **Explainable configuration starts from a threat model**, not a checklist of annotations or headers.
2. **A control requires a testable security invariant**, not merely an enabled flag.
3. **Actual authentication boundaries dictate CSRF risk**, not labels like JSON, REST, JWT, or stateless.
4. **Cookies, CORS, and CSRF solve distinct problems**; none replaces another.
5. **CSP belongs on the HTML document origin**, not solely JSON backends; Report-Only never enforces like Enforce.
6. **HSTS and cookie behavior must be tested at public HTTPS/browsers**, especially behind TLS termination.
7. **Servlet StrictHttpFirewall and WebFlux HTTP parsers differ**; shared goals require stack-specific evidence.
8. **Authorization always stands independent of CSRF and HTTP firewalls**; valid tokens never grant data access.
9. **Security is an observable property** across app, browser, and edge, not static config files in a repository.
10. **Evidence requires timestamps, revisions, scope, and owners**; when assumptions shift, old evidence becomes stale.
11. **Positive and negative tests travel together** to prevent both security bypasses and user outages.
12. **Logs and reports must never become credential/PII stores**; minimize data before storing or shipping to APM.
13. **Exceptions require scope, owner, expiry, residual risk, and rollback**; never auto-renew across releases.
14. **Rollout/rollback decisions follow security invariants alongside business SLOs**, not raw 400/403 counts or CSP report counts alone.

**Conclusion:** Maintaining explainable Spring Security HTTP configurations means preserving an unbroken **chain of reasoning and verification**: assets → trust boundaries → threat scenarios → policies/controls → invariants → evidence → change decisions → drift monitoring. When every link has a clear owner and layer-appropriate evidence, teams can protect Servlet, Reactive, and browser workloads while handling exceptions, framework upgrades, CDN shifts, and third-party integrations **without turning bug fixes into new vulnerabilities**.

## Official and Supplemental References

- [Spring Security — Servlet Exploits: CSRF](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html)
- [Spring Security — Reactive Exploits: CSRF](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/csrf.html)
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/headers.html)
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/6.5/reactive/exploits/headers.html)
- [Spring Security — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/firewall.html)
- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/6.5/servlet/integrations/cors.html)
- [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/6.5/reactive/integrations/cors.html)
- [Spring Security — Servlet Authorization Architecture](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/architecture.html)
- [Spring Security — Reactive Authorization](https://docs.spring.io/spring-security/reference/6.5/reactive/authorization/index.html)
- [Spring Security — Servlet Testing](https://docs.spring.io/spring-security/reference/6.5/servlet/test/index.html)
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/6.5/reactive/test/index.html)
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP)
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security)
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [OWASP — Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html)
- [OWASP — Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html)
- [OWASP — Cross Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)

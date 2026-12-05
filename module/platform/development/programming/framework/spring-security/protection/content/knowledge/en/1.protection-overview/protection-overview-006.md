# Distinguishing Default Configuration From Application-Specific Policies

> **Chapter:** Protection Map  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Content covers **Servlet (Spring MVC)** and **Reactive (WebFlux)**, testing attack scenarios, and diagnosing conflicts in real deployments.

## 1. What Does "Spring Security Is Already Enabled" Mean?

A project adds the Spring Security dependency, starts the app, and sees a login page or HTTP `401`. This proves the system has applied **some security configuration**, yet it does not prove that every HTTP and browser threat facing the application has an appropriate policy.

For instance, a contract management application has two types of users and three access channels:

- Employees open web screens, sign in via a **session cookie**, and edit contracts.
- An SPA frontend at `https://portal.example.com` calls the API at `https://api.example.com`.
- Internal services call certain endpoints using a **bearer token**, via an API gateway.

Decisions such as "which origins may read the API?", "who is allowed to approve contracts?", "which CDN scripts may execute?", "which `SameSite` attribute does the session cookie carry?", or "which subdomains are HSTS-ready?" **cannot be inferred** merely from adding `spring-boot-starter-security`.

Three concepts must be separated:

1. **Framework defaults**: behavior Spring Security activates when used on the matching stack without being overridden. For example, CSRF is enabled in standard web configurations.
2. **Auto-configuration**: Spring Boot supplies default beans, filters, and authentication setups when conditions match. This behavior changes once the application declares its own beans.
3. **Application security policy**: choices grounded in assets, architecture, client types, data, business requirements, and threat model—such as forbidding User A from reading User B's contracts even though both are logged in.

**Defaults are a starting point, not proof that application security is complete.** Any configuration change must be verified with real requests/responses and negative tests.

### Learning Objectives

After this lesson, learners will be able to:

- Point out **what the framework can provide out of the box** versus **what the application must decide** across CSRF, CORS, headers, CSP, HSTS, firewall, sessions, and authorization.
- Recognize the difference between Spring Boot auto-configuration and declaring a custom `SecurityFilterChain` or `SecurityWebFilterChain`.
- Analyze effective configuration when multiple filter chains, reverse proxies, cross-origin frontends, and different Spring Security versions are involved.
- Write Servlet/WebFlux configuration examples while explicitly stating **authentication model assumptions**.
- Test that defaults remain active and custom policies apply properly, including negative/rejected cases.
- Diagnose why a system with "security enabled" still lacks CSP, fails CORS, returns `403` on POST, or omits HSTS.

## 2. Defaults Come From Multiple Layers, Not Just Spring Security

```mermaid
flowchart LR
    B["Browser\nsame-origin, cookie rules"] --> E["TLS / Reverse proxy\nredirects, WAF, cache, headers"]
    E --> BOOT["Spring Boot\nauto-configuration"]
    BOOT --> SEC["Spring Security\nfilter chain & defaults"]
    SEC --> APP["Application\nroles, object policy, CSRF flow, CSP"]
    APP --> DATA[("Database / Session store")]
    APP --> E
    E --> B
```

Each layer carries a different kind of "default":

| Where Defined | Example Default or Built-In Behavior | Policy the Application Still Needs |
| --- | --- | --- |
| **Browser** | Same-origin policy; cookie rules and blocking certain resources per received policies | Origin architecture, cookies, and CORS rules; CSP on HTML pages |
| **Spring Security** | Authn/authz mechanisms and filters; standard CSRF, core security headers, and firewall | Actual endpoint/data permissions, tailored CSP, auth mechanism, controlled exceptions |
| **Spring Boot** | May create default web security and a test user when no custom config is declared | `SecurityFilterChain`/`SecurityWebFilterChain`, user store, IdP, production policies |
| **Servlet container / WebFlux runtime** | Handles requests and sessions/cookies via stack mechanisms | Timeouts, cookie attributes, session storage, trusted proxy settings |
| **Reverse proxy/CDN/WAF** | Infrastructure-dependent: TLS termination, routing, caching, anomalous request blocking | Trusted forwarding, HSTS, error-response policies, preventing private data caching |
| **Application / business logic** | No ownership/tenant rules inferred from dependencies alone | Object-level permissions, validation, auditing, action limits |

A header may be emitted properly by the backend yet **stripped by a proxy**. A route might have been guarded by the default chain yet **stop being protected the same way** once a developer adds a custom chain. A cookie may be issued by the Servlet container or Spring Session, so tweaking `HttpSecurity` alone does not guarantee all cookie attributes are set.

## 3. Understand Spring Boot Auto-Configuration Behavior Clearly

In a Spring Boot app with Spring Security on the classpath and no custom web security chain defined, Boot typically creates a default security chain requiring authentication on requests; login options typically include HTTP Basic and form login depending on configuration. In development without a custom user store, Boot may generate a default user and print a generated password in the startup logs.

This is a **starter convenience**, not a production identity management pattern.

### 3.1. What Changes When You Declare Your Own Chain?

Servlet example:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http)
        throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/health").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

Once the app declares its own `SecurityFilterChain` bean, Boot typically **stops creating the default web security chain for you**. Your application becomes responsible for defining route matchers and login mechanisms.

However, **declaring a custom chain does not automatically turn off all framework defaults**. Features like CSRF and several HTTP headers may still be applied by Spring Security unless explicitly disabled or changed. Distinguish carefully:

- **Boot no longer provides the default chain**: you must define route rules and authentication mechanisms.
- **Spring Security still applies per-configurer defaults**: options like CSRF, header writers, and similar defaults generally stay active unless overridden.
- **`UserDetailsService`/`AuthenticationProvider` may still come from elsewhere**: adding a custom chain does not provision user accounts or prove password policies are adequate.

In WebFlux, the analogous concepts apply to `SecurityWebFilterChain` and `ServerHttpSecurity`; exact auto-configuration and bean conditions can differ from Servlet.

### 3.2. Adding Multiple Chains Requires Checking Order

An app might have one chain for `/api/**` (JWT) and another for browser routes `/**` (session). If matchers and ordering are unclear, requests can hit the wrong chain. Spring Security selects the first matching chain by priority; remaining chains do not execute sequentially as "fallback layers".

```mermaid
flowchart TD
    R["Request"] --> M{"Does high-priority chain matcher match?"}
    M -- Yes --> API["API chain\nBearer / chain policies"]
    M -- No --> W{"Does browser chain match?"}
    W -- Yes --> WEB["Browser chain\nCookie / CSRF / headers"]
    W -- No --> OUT["No Spring Security chain matched"]
```

**Point to verify:** what happens when a request **matches no chain**? Never leave a system where critical routes bypass security chains altogether. An explicit fallback chain that protects or denies undeclared routes is usually the clearest design.

## 4. Separation Table: What Defaults Can Cover vs. What You Must Decide

The table below describes behavior **typical of standard modern Spring Security web configurations**. Do not treat it as an immutable contract across every version, both Servlet and Reactive, or customized apps. Always verify against your running version and inspect actual behavior.

| Component | Common Default Behavior | Application Decision | What to Test |
| --- | --- | --- | --- |
| Authentication | Boot starter config may require form/Basic login | User store, OIDC/SSO/JWT, MFA, logout, account lifecycle | Unauthenticated requests are rejected properly |
| Route authorization | Default Boot web security usually requires authentication | `permitAll`/`hasAuthority`/`denyAll` and object/tenant permissions | User A cannot read User B's resources |
| **CSRF** | Enabled on state-changing requests in standard web security | Token repository/handler choice, SPA flow, justified exemptions | Cookie POST missing token is blocked |
| **CORS** | Does not auto-allow all origins; requires policy source | Allowed origins, credentials, methods/headers, preflight | Valid origin can read; untrusted origin cannot |
| **Cache headers** | Several anti-caching headers written by default | Per-response policies, CDN, and static assets | Private API responses aren't shared-cached |
| **X-Content-Type-Options** | Commonly emits `nosniff` | Accurate MIME types, upload serving strategy | Browser doesn't sniff script/style content |
| **Frame protection** | Commonly emits `X-Frame-Options: DENY` | Are partner iframes needed? CSP `frame-ancestors` | Page cannot be framed without permission |
| **CSP** | **No app-appropriate policy provided automatically** | Sources, nonces/hashes, inline scripts, forms, frames, report-only | HTML response carries right CSP |
| **HSTS** | May be emitted on requests recognized as HTTPS | `max-age`, subdomains, preload, TLS proxy owner | Browser HTTPS response carries header |
| **HTTPS/TLS** | Adding Spring Security does not configure TLS system-wide | Certificates, redirects, proxy forwarding, TLS per hop | Redirects work; no fallback to HTTP |
| **HTTP firewall** | Commonly uses strict firewall | Relax URL/method rules only when genuinely required | Suspicious paths handled consistently |
| **Session fixation** | Servlet typically rotates session ID on login | Session store, expiry, logout, concurrency, SSO flows | ID before/after login and after logout |
| **Cookie attributes** | Controlled by cookie creator / container / config | `Secure`, `HttpOnly`, `SameSite`, `Domain`/`Path` | `Set-Cookie` on final response |
| **Brute force / rate limiting** | No full rate-limiting/bot protection across endpoints out of the box | Password guessing defense, quotas, telemetry, edge controls | Bursts of requests are throttled per policy |
| **Object-level authorization** | Cannot infer ownership from route patterns | Tenant, owner, ACL, field-level access | Changing IDs never bypasses permissions |

**Verification rule:** An item in the "default" column is only trustworthy once observed in **your running version and active chain**. An item in the "policy" column requires **a threat-model rationale** and **a verifying test**.

## 5. Principles for Managing Defaults Across Version Upgrades

Never hardcode assumptions about Spring Security defaults once and treat them as permanent. When upgrading Spring Boot, Spring Security, Servlet containers, browsers, or gateways, behavior can shift because:

- Configuration DSL APIs change signatures or get removed.
- CSRF token lifecycle/handlers evolve.
- Default response headers or their values change.
- Path matching, firewall rejections, or HTTP parsers change.
- Browsers update `SameSite`, third-party cookie, CSP, or HSTS policies.
- Reverse proxies adopt new header or caching defaults.

At minimum, document:

1. **Spring Security and Spring Boot** versions and Servlet/WebFlux stack.
2. List of `SecurityFilterChain`/`SecurityWebFilterChain` beans, matchers, and ordering.
3. Which filters/policies are enabled or disabled and **why**.
4. Actual policies sent on HTTPS responses through the edge, including `Set-Cookie`.
5. Negative tests that must continue failing after upgrades.

Explicit configuration helps readers understand intent, yet **it does not mean rewriting every single default**. Re-specifying every default can delay adopting framework security improvements or cause configuration drift. Be explicit where **genuine policy decisions** exist, preserve sensible defaults, and back them with tests.

## 6. CSRF: Enabled by Default Does Not Mean the Frontend Sends Tokens

Spring Security typically enables CSRF on web security chains for unsafe methods (POST, PUT, PATCH, DELETE, ...). Safe methods such as GET, HEAD, OPTIONS, and TRACE must never be used to mutate business state.

### 6.1. What Can Defaults Handle?

In Servlet:

- `CsrfFilter` validates tokens on matching requests.
- `HttpSessionCsrfTokenRepository` is the common default repository.
- Modern Spring Security may use deferred token loading and BREACH-mitigating request handlers.

In WebFlux:

- `CsrfWebFilter` performs the corresponding verification.
- `WebSessionServerCsrfTokenRepository` is the common default repository.

**Enabling verification** does not guarantee the frontend knows **how to fetch, hold, and transmit** valid tokens, especially in SPAs or multi-origin apps.

### 6.2. What Must Your Custom Policy Define?

| Decision | Design Questions |
| --- | --- |
| Endpoint scope | Which endpoints use cookies/sessions and mutate state? Are any bearer-only? |
| Token issuance | Server-rendered form, token endpoint, or cookie repository? |
| Token transmission | Hidden form field, `X-CSRF-TOKEN`, `X-XSRF-TOKEN`? |
| Token lifecycle | After login/logout or session rotation, how are expired/stale tokens refreshed? |
| SPA / BREACH | If reading tokens from cookies, is the request handler compatible with masked tokens? |
| Exemptions | Are there webhooks or APIs genuinely free of ambient credentials? |
| Testing | Are POSTs with missing/invalid tokens blocked before business logic runs? |

Never use `csrf().disable()` as a "quick fix" when a form or SPA gets `403`. Determine whether the token was missing, expired, cookie omitted, wrong chain matched, or authorization rejected it.

### 6.3. Servlet Example Retaining Defaults

```java
@Bean
SecurityFilterChain browserSecurity(HttpSecurity http)
        throws Exception {
    return http
        .csrf(Customizer.withDefaults()) // Explicitly state intent to retain CSRF
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/assets/**").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

`csrf(withDefaults())` here **states explicit intent**; it does not implement the token transport flow itself. For server-rendered forms, template integrations can supply the token; for SPAs, design explicit initialization and refresh steps.

### 6.4. When Can a CSRF Exemption Be Justified?

A bearer-only endpoint that **genuinely only** accepts `Authorization: Bearer ...` explicitly set by clients has a different CSRF profile than cookie-based apps. Even then, verify:

- No session cookies or HTTP Basic / browser ambient credentials are still accepted.
- Bearer endpoints sit in their own chain without accidentally stripping CSRF from browser routes.
- Login/refresh/logout flows do not rely on cookies, or have dedicated protection.
- Tests prove cookie-only requests are not authenticated on the API path.

`csrf(csrf -> csrf.disable())` is only defensible within an **appropriate threat model**, not as a blanket default for every REST app.

## 7. CORS: The Framework Provides the Mechanism; the App Chooses Origins and Sharing Rules

CORS has no universal allowlist valid for every product. Spring Security integrates CORS for Servlet/WebFlux, yet cannot guess which origins host legitimate frontends.

### 7.1. Default Does Not Mean "Open to Everyone"

If an app has not configured CORS for a cross-origin browser request, JavaScript cannot read the response even if the server processed the request. Conversely, configuring an overly broad policy—such as wildcard origins on credentialed APIs—may be rejected by browsers or, if reflecting origins arbitrarily, expose data to untrusted origins.

Illustrative policy:

```java
@Bean
UrlBasedCorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://portal.example.com"));
    cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
    cors.setAllowedHeaders(List.of(
        "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"
    ));
    cors.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cors);
    return source;
}
```

This is **Servlet** code; import `org.springframework.web.cors.UrlBasedCorsConfigurationSource`. Enable CORS integration in the chain (e.g., `.cors(Customizer.withDefaults())`) if using this mechanism. For WebFlux, the CORS namespace is `org.springframework.web.cors.reactive`.

App-specific decisions required: which origins, which methods, which request headers, which exposed response headers, whether credentials are allowed, and preflight cache max-age.

### 7.2. CORS Preflight and Filter Order

Browsers normally send `OPTIONS` preflights **without session cookies** ahead of non-simple actual requests.

```http
OPTIONS /api/contracts/42 HTTP/1.1
Host: api.example.com
Origin: https://portal.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-csrf-token
```

If authentication demands a cookie **before CORS runs**, preflight returns `401/403` even when the actual request would authenticate cleanly. Ensure CORS integration runs in the right chain before authentication components that could reject preflight.

**Never "fix" this by granting `permitAll()` to all `OPTIONS` requests without understanding CORS**: you still must restrict allowed origins, methods, and headers, and ensure `OPTIONS` has no business side effects.

### 7.3. CORS Is Not Authorization or CSRF

- CORS governs whether **cross-origin JavaScript in the browser can read responses**.
- Authentication identifies the principal.
- Authorization decides whether the principal has permissions on a resource.
- CSRF validates state-changing requests when browsers auto-send credentials.

Allowing an origin in CORS **does not turn every user on that origin into an admin**. Conversely, blocking CORS does not replace CSRF tokens: cross-origin forms can send requests without reading responses.

## 8. HTTP Security Headers: Useful Defaults Must Still Be Verified in Practice

Headers Spring Security commonly adds when using standard security chains or enabled header configurers:

```http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
```

This is an **example of a commonly seen header set**, not a byte-for-byte guarantee across all versions, responses, and stacks. `Strict-Transport-Security` is typically emitted when a request is recognized as HTTPS; some versions emit `X-XSS-Protection: 0` to explicitly disable outdated browser XSS auditors.

**Decisions you must make** include CSP, `Referrer-Policy`, `Permissions-Policy` (if needed), iframe rules, data-specific caching, HSTS scope, and headers on edge-generated responses.

### 8.1. "Commonly Defaulted" vs. "Must Be Chosen"

| Header | Typical Default Behavior | Policy the Application Must Define |
| --- | --- | --- |
| `X-Content-Type-Options: nosniff` | Commonly present | Return accurate `Content-Type` for HTML, JS, CSS, and uploads/downloads |
| `X-Frame-Options: DENY` | Commonly present | Do partner apps require framing? Align with CSP `frame-ancestors` |
| `Cache-Control` | Commonly restricts caching | Sensitive APIs differ from fingerprinted assets / public images |
| `Content-Security-Policy` | No inferred policy | `script-src`, `style-src`, `connect-src`, `frame-ancestors`, nonces/hashes |
| `Strict-Transport-Security` | Commonly present on HTTPS | `max-age`, `includeSubDomains`, preload, reverse-proxy ownership |
| `Referrer-Policy` | Do not assume desired value | Limit leaking URLs/query strings to third parties |
| `Permissions-Policy` | Do not assume framework sets one | Camera, microphone, geolocation, iframe features and browser support |

### 8.2. Headers Overwritten Behind a Proxy

In production, browsers receive responses from an edge/CDN. If a proxy strips CSP, duplicates `Access-Control-Allow-Origin`, or caches private pages, a correct backend configuration **is not enough to prove** the live system is secure.

Check:

1. Which host actually serves the HTML document?
2. Are headers present on the **final response**, including redirects, `4xx/5xx` errors, and CDN cache hits?
3. Are multiple layers adding the same header?
4. Is private data being shared-cached by a CDN?

## 9. CSP: Valid Script Sources Cannot Be Inferred From Defaults

**Content Security Policy** is announced by the server in responses yet **enforced by the browser**. CSP restricts script, style, frame, and asset sources to reduce XSS, clickjacking, and unintended content impact.

Spring Security provides APIs to emit CSP, yet **the framework has no way to know each application's legitimate CDNs, nonces, frontend bundlers, WebSockets, or partner iframes**.

Example starter policy for a page without inline scripts:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'
```

### 9.1. Mandatory Application Decisions

- Are inline scripts or HTML event handlers used? If so, refactor into script files or use **nonces/hashes**; avoid `'unsafe-inline'` as a blanket workaround.
- Are cross-origin APIs called? `connect-src` must cover fetch/WebSockets per policy.
- Are CDNs, images, fonts, workers, or sandboxed iframes used? Add specific directives and tight sources.
- Must partners embed any page in an iframe? Use an explicit `frame-ancestors` allowlist.
- Do forms post cross-origin? Configure `form-action` accordingly.
- Need a safe rollout? `Content-Security-Policy-Report-Only` **reports violations only and does not block**.

### 9.2. CSP and Application XSS Prevention

CSP is a supplementary layer. When rendering untrusted data, you still need **context-aware output encoding**, safe DOM APIs, and sanitization if HTML is intentionally allowed. `HttpOnly` keeps scripts from reading cookies directly yet does not neutralize XSS: scripts inside a trusted origin can still send requests using cookies.

If SPA HTML sits at `https://portal.example.com` while the JSON API sits at `https://api.example.com`, the CSP protecting SPA scripts must sit on the **portal's HTML response**—never expect CSP headers on the API's JSON response alone to protect the SPA.

### 9.3. Explicit CSP Configuration in Servlet Code

```java
.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp.policyDirectives(
        "default-src 'self'; " +
        "script-src 'self'; " +
        "object-src 'none'; " +
        "base-uri 'self'; " +
        "frame-ancestors 'none'"
    ))
)
```

This is a **DSL snippet inside `HttpSecurity` configuration**. In WebFlux, `ServerHttpSecurity` offers the corresponding `headers(...contentSecurityPolicy(...))`. Verify against your framework version and test against the real frontend, as this strict policy will block legitimate scripts if the app relies on inline scripts.

## 10. HTTPS, Redirects, and HSTS: Defaults Do Not Deploy Infrastructure for You

Spring Security can emit HSTS headers or require a secure channel when configured. However, **adding the dependency does not issue valid certificates, configure load balancers, or enforce TLS across every hop**.

### 10.1. HTTPS and HSTS Are Two Distinct Mechanisms

| Mechanism | Enforcer | Purpose | What App / Infra Must Decide |
| --- | --- | --- | --- |
| HTTPS/TLS | TLS peers (browser ↔ edge, edge ↔ app if enabled) | Encrypt and authenticate current connection | Certificates, protocols, redirects, TLS termination |
| HTTP → HTTPS redirect | Edge/server | Redirect HTTP to HTTPS | Host/port, exceptions, redirect order |
| HSTS | Browser after receiving header over valid HTTPS | Prefer HTTPS on subsequent requests | `max-age`, `includeSubDomains`, preload |
| Trusted forwarding | Edge/app | Help backend recognize external scheme/host | Trusted proxies, stripping spoofed headers |

Example HSTS:

```http
Strict-Transport-Security: max-age=31536000
```

Some defaults may include `includeSubDomains`. Whichever policy you choose must match your real hostnames: enabling `includeSubDomains` on the apex domain when an HTTP-only subdomain still exists can break access. `preload` adds separate criteria and operational commitments.

### 10.2. TLS Termination Changes How the Server Sees Requests

```mermaid
flowchart LR
    B["Browser\nhttps://api.example.com"] -->|"HTTPS"| E["Reverse proxy\nTLS termination"]
    E -->|"Internal HTTP or HTTPS"| S["Spring Boot\ndoes request know external scheme?"]
    S --> E
    E --> B
```

If TLS terminates at the edge, Spring Boot behind it may receive internal HTTP requests, causing:

- HSTS omitted because the request is not marked secure.
- Redirect loops as the app keeps demanding HTTPS.
- `Location`, OAuth callbacks, or absolute URLs generated with the wrong scheme/host.
- `Secure` cookies missing when the cookie creator infers from scheme.

The fix requires a **trusted proxy design**. The edge should strip/overwrite client-sent `Forwarded` and `X-Forwarded-*` headers and inject real metadata; the backend should trust them only from controlled proxy hops.

Example Spring Boot configuration in an architecture with controlled forwarded headers:

```yaml
server:
  forward-headers-strategy: framework
```

Choose `framework` or `native` based on runtime and topology; never blindly trust forwarded headers if the backend can accept direct Internet traffic.

### 10.3. Who Owns HSTS?

Two common patterns exist:

- **Edge owns HSTS:** the proxy emits the header consistently on HTTPS responses, including edge errors/redirects.
- **App owns HSTS:** Spring Security emits the header, and the backend must accurately recognize external HTTPS requests.

Systems can coordinate differently, yet avoid conflicting policies on the same host. **Verify the final browser response** and domain inventory before turning on `includeSubDomains`/`preload`.

## 11. HTTP Firewall: Strict Defaults and the Exception Problem

An HTTP firewall reduces the risk of reverse proxies, servers, authorization matchers, and handlers **interpreting the same URL differently**. Unusual paths can include:

- Encoded slashes `%2F` and double slashes `//`.
- Semicolons `;` and matrix parameters.
- Backslashes, dot segments, control characters, and unusual encodings.
- Unusual or disallowed HTTP methods.

Spring Security commonly uses:

- **Servlet:** `HttpFirewall` with `StrictHttpFirewall`.
- **Reactive WebFlux:** `ServerWebExchangeFirewall` with `StrictServerWebExchangeFirewall`.

These are **sensible defaults to preserve whenever possible**; do not loosen them just so every strange URL "works".

### 11.1. Why Not Disable the Firewall to Fix `400`?

Requests blocked by the firewall may return `400 Bad Request` or a status from an error/edge handler. Loosening non-canonical path rules without assessing impact can create discrepancies between the URL evaluated by authorization matchers and the URL executed by the handler.

Example if the app genuinely requires semicolons for matrix variables:

```java
@Bean
StrictHttpFirewall httpFirewall() {
    StrictHttpFirewall firewall = new StrictHttpFirewall();
    firewall.setAllowSemicolon(true);
    return firewall;
}
```

This illustrates **how to override one default**, **not a blanket configuration to enable everywhere**. Before loosening it, confirm the business route genuinely needs the character, inspect how gateway and container normalize paths, and test authorization bypass across varied URL shapes.

### 11.2. The Firewall Does Not Replace Resource Permissions

Even a completely valid path like `GET /api/contracts/42` still requires authentication, route authorization, and object-level authorization. An account holding `CONTRACT_READ` outside contract #42's tenant must still be denied.

The firewall inspects **HTTP representation**, not tenant/owner or contract approval state.

## 12. Sessions and Cookies: Some Protections Are Built-In, the Rest Is Architecture

Spring Security helps manage session security, yet it does not control every cookie attribute or the entire session lifecycle through a single `http.sessionManagement(...)` call.

### 12.1. Session Fixation and Logout

**Session fixation** occurs when an attacker controls or knows a session ID beforehand and the victim logs into that session. With modern Servlet containers, Spring Security typically uses `changeSessionId` upon authentication by default. However, custom login flows, SSO, or custom filters can alter this behavior.

Logout must invalidate server-side session state per design; hiding a UI button or clearing a browser cookie alone does not prove the old session ID is unusable.

### 12.2. Cookie Attributes Must Be Verified Where Cookies Are Created

```http
Set-Cookie: JSESSIONID=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

This is an **example of a desired cookie**, not a guarantee emitted automatically by Spring Security in all environments.

| Attribute | Meaning | Policy to Decide |
| --- | --- | --- |
| `Secure` | Sends cookie only over appropriate HTTPS channels | Real HTTPS and proxy forwarding |
| `HttpOnly` | Prevents JS from reading the cookie directly | Decide which cookies frontend needs vs. session secrets |
| `SameSite` | Restricts cookie sending in site contexts | Same-site/cross-site, iframes, OAuth redirects |
| `Domain`, `Path` | Scopes hosts/paths receiving cookie | Avoid broadening scope unnecessarily |
| `Max-Age`/`Expires` | Browser cookie lifetime | Align with server session timeout and logout |

In Spring Boot Servlet, cookie configuration may be governed by the servlet container or Spring Session. In WebFlux, `WebSession` and cookie resolvers use different APIs. Inspect `Set-Cookie` on **actual responses** after CDN/proxy during both login and logout.

### 12.3. Concurrent Sessions and Session Storage

Limiting concurrent sessions, risk-based timeouts, logging out other devices, distributed session storage, iframe cookie handling, and token revocation are **product/operational decisions**. Do not assume adding Spring Security enables all of them automatically.

For bearer-only APIs, session creation policy and security context storage must match a session-less model; you still must address token expiry, revocation/rotation, client-side storage, and XSS.

## 13. Authentication and Authorization: Defaults Do Not Know Your Business Logic

A default requiring login on every request is a helpful start, yet never enough:

- A `/health` endpoint may need limited public exposure.
- An `/admin/**` route needs dedicated authorities, not just `authenticated()`.
- `GET /api/contracts/42` requires permission to read **contract #42**.
- An edit POST must check field-level, tenant, and document-state permissions.
- An export API must check **the entire exported dataset**, not merely permission on the export URL.

### 13.1. Do Not Substitute Role Names for Object Policies

`hasRole("ADMIN")` or `hasAuthority("CONTRACT_READ")` checks authorities, yet cannot know which tenant the principal belongs to. Therefore the application must check inside the service:

```java
public ContractView readContract(
        String contractId,
        Authentication actor) {
    Contract contract = repository.findById(contractId)
        .orElseThrow(ContractNotFoundException::new);

    if (!policy.canRead(actor, contract)) {
        throw new AccessDeniedException(
            "No access to this contract");
    }

    return mapper.toView(contract);
}
```

Types like `ContractView`, `repository`, `policy`, and `mapper` represent business components you implement. Spring Security can block requests at the route level, yet cannot infer the right `canRead` logic for your system.

### 13.2. Fallbacks Must Be Intentional

When an app separates public, browser, and API routes, decide explicitly what happens to **unclassified routes**. `anyRequest().authenticated()` fits when remaining routes simply require login; `anyRequest().denyAll()` fits when you want undeclared routes rejected.

Never open broad `permitAll()` just to silence a 403 quickly. Determine first whether CSRF blocked it, authentication was absent, or authorization genuinely failed.

## 14. Servlet Configuration Example: Keep Defaults Intentionally, Add Business Policies

Assume Spring MVC serves HTML and APIs on the **same origin** with cookie-based form login. The app has public routes, contract routes, and reviewer approval routes.

```java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class ContractServletSecurity {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        return http
            // CSRF is typically enabled by default; state explicit intent to retain it.
            .csrf(Customizer.withDefaults())

            // CSP is an application-chosen policy.
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; script-src 'self'; " +
                    "object-src 'none'; base-uri 'self'; " +
                    "frame-ancestors 'none'"
                ))
            )

            // Boot cannot infer route permissions automatically.
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**", "/error").permitAll()
                .requestMatchers(HttpMethod.GET, "/health").permitAll()
                .requestMatchers(HttpMethod.POST,
                    "/api/contracts/*/approve")
                    .hasAuthority("CONTRACT_APPROVE")
                .requestMatchers(HttpMethod.GET, "/api/contracts/**")
                    .hasAuthority("CONTRACT_READ")
                .anyRequest().denyAll()
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .build();
    }
}
```

This code is an **illustrative skeleton**; add imports, user store, controllers, frontend CSRF tokens, and service-layer object permissions. `anyRequest().denyAll()` denies any undeclared routes; add necessary product endpoints before deploying. Relying on default headers never removes the need to inspect responses behind a proxy.

### 14.1. What Does the Framework Handle vs. What Does the Team Decide?

| In the Example | Classification | Meaning |
| --- | --- | --- |
| `csrf(withDefaults())` | Retain framework mechanism | Enables token checks; frontend must still send tokens |
| `formLogin(withDefaults())` | Configure authn mechanism | Requires user store and proper lifecycle |
| `headers().contentSecurityPolicy(...)` | **Application policy** | Defines HTML resource/frame sources |
| `requestMatchers(...).hasAuthority(...)` | **Application policy** | Functional permissions per endpoint |
| `anyRequest().denyAll()` | **Application policy** | Rejects unclassified routes |
| `policy.canRead(...)` in service | **Business policy** | Per-object ownership/tenant/ACL checks |
| `Secure`/`SameSite` cookies | Not in snippet | Configure where cookies are emitted and verify live |
| TLS/HSTS owner | Not in snippet | Configure and test edge/app per architecture |

### 14.2. If Using a Cross-Origin SPA

Integrate `.cors(Customizer.withDefaults())` into the security chain and declare a `CorsConfigurationSource` restricting origins and credentials appropriately. See the configuration template in Section 7.

A CORS policy does not complete the CSRF flow: the SPA still needs token retrieval/submission, and you must verify `SameSite`/`Secure` cookies plus any login/logout/token endpoints called cross-origin.

## 15. Reactive WebFlux Configuration Example: Same Principles, Different APIs

Assume WebFlux serves an app with **form login and `WebSession`**. Because the browser uses session cookies, keep CSRF enabled.

```java
@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity
class ContractReactiveSecurity {

    @Bean
    SecurityWebFilterChain webSecurity(ServerHttpSecurity http) {
        return http
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; script-src 'self'; " +
                    "object-src 'none'; base-uri 'self'; " +
                    "frame-ancestors 'none'"
                ))
            )
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/assets/**", "/error").permitAll()
                .pathMatchers(HttpMethod.GET, "/health").permitAll()
                .pathMatchers(HttpMethod.POST,
                    "/api/contracts/*/approve")
                    .hasAuthority("CONTRACT_APPROVE")
                .pathMatchers(HttpMethod.GET, "/api/contracts/**")
                    .hasAuthority("CONTRACT_READ")
                .anyExchange().denyAll()
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

WebFlux uses `SecurityWebFilterChain`, `ServerHttpSecurity`, `authorizeExchange`, `CsrfWebFilter`, and `WebSessionServerCsrfTokenRepository`. Servlet uses `SecurityFilterChain`, `HttpSecurity`, `authorizeHttpRequests`, `CsrfFilter`, and `HttpSessionCsrfTokenRepository`.

Both stacks require object-level authorization and application-chosen CSP policies. Never copy `HttpSession`, `StrictHttpFirewall`, or Servlet CORS classes directly into WebFlux.

### 15.1. Comparison Table of Error-Prone Areas

| Component | Servlet | Reactive WebFlux |
| --- | --- | --- |
| Configurer | `HttpSecurity` | `ServerHttpSecurity` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Route authorization | `authorizeHttpRequests` | `authorizeExchange` |
| CSRF | `CsrfFilter`, `HttpSessionCsrfTokenRepository` | `CsrfWebFilter`, `WebSessionServerCsrfTokenRepository` |
| CORS source | `org.springframework.web.cors.*` | `org.springframework.web.cors.reactive.*` |
| HTTP firewall | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| Session | `HttpSession` | `WebSession` |
| Security context | `SecurityContextHolder` | `ReactiveSecurityContextHolder` in Reactor context |
| Testing | `MockMvc` + spring-security-test | `WebTestClient` + spring-security-test |

A **bearer-only WebFlux** service may choose `csrf(csrf -> csrf.disable())` based on a verified threat model. **Do not apply that choice to WebFlux form login/session** merely because both use WebFlux.

## 16. Multiple Security Chains: Which Chain's Policy Applies?

For example, a system has:

- Browser pages using cookies/sessions: keep CSRF, form login.
- Internal bearer-only API: require JWT, reject session login.
- Health endpoint: public or restricted to monitoring systems.

Each chain can have its own matcher; **the first matching chain** determines which filters and policies apply to a request. If an API chain matches `/**` or a browser chain matches `/api/**` ahead of the API chain, the wrong policy takes effect.

Design approach:

1. List every route and its authentication mechanism.
2. Assign specific matchers and explicit priority order to each chain.
3. Add a fallback chain to reject unclassified routes.
4. Test requests for every route to confirm **the right chain receives them**.
5. In tests, verify raw cookies cannot authenticate bearer-only APIs and CSRF remains active on browser chains.

**Do not treat `permitAll()` in authorization as "skip all filters."** Filters such as CSRF can still apply to unsafe methods on `permitAll()` endpoints; if a public endpoint accepts writes such as webhooks, design explicit exceptions and dedicated webhook verification.

## 17. Custom Policies Need Tests: Defaults Are Not Paper Promises

Every control should have at least:

- **A positive request** proving the system still serves valid traffic.
- **A negative request** proving the policy cannot be bypassed.
- **An HTTP or browser observation** proving the policy is actually emitted.
- **A proxy test** if behavior depends on origin, scheme, caching, or final headers.

### 17.1. Testing Requirement Matrix

| Mechanism | Valid Case | Blocked Case | Evidence |
| --- | --- | --- | --- |
| CSRF with cookies | POST with valid token and authorized user | POST with missing/invalid token | No data changes when blocked |
| CORS | Browser from allowlisted origin reads API | Browser from external origin | Valid CORS preflight/response; browser blocks reading |
| Authentication | Valid cookie/session or JWT | Missing credentials, invalid/expired token | `401`/redirect and no data returned |
| Authorization | User authorized for target resource | Cross-tenant user or missing scope | Forbidden reads/writes fail |
| CSP | Legitimate scripts execute | Disallowed scripts | Browser blocks or report-only logs |
| Frame protection | Permitted framing works | Disallowed origin frames page | Browser blocks iframe |
| HSTS | HTTPS response on right host | HTTP/redirect or mis-scoped subdomain | HTTPS header and browser HSTS state |
| HTTP firewall | Normal URLs pass | Suspicious encoded paths/semicolons | Parser/firewall handles safely without bypass |
| Session | Standard login/logout flow | Replay old cookie after logout | Old session grants no access |
| Caching | Public assets cache sensibly | Private API skips shared caching | Two users never receive each other's data |

### 17.2. Servlet: Testing CSRF and Security Headers via `MockMvc`

Assuming `MockMvc` is configured with the Spring Security filter chain and endpoint `POST /api/contracts/42/approve` exists:

```java
// User has authority, yet lacks a CSRF token.
mvc.perform(post("/api/contracts/42/approve")
        .with(user("alice").authorities(
            new SimpleGrantedAuthority("CONTRACT_APPROVE"))))
   .andExpect(status().isForbidden());

// Valid CSRF token lets the request clear CSRF.
// Final result still depends on object permissions and business logic.
mvc.perform(post("/api/contracts/42/approve")
        .with(user("alice").authorities(
            new SimpleGrantedAuthority("CONTRACT_APPROVE")))
        .with(csrf()));

// Header commonly present in responses processed by Spring Security.
mvc.perform(get("/login").secure(true))
   .andExpect(header().string("X-Content-Type-Options", "nosniff"));
```

`with(user(...))` and `with(csrf())` create **mock test state**; they do not validate production user stores, login, TLS, or session rotation. When testing HSTS, issue a request marked secure against a chain actually configured to emit HSTS.

### 17.3. WebFlux: Testing with `WebTestClient`

For WebFlux using sessions, use `mockUser()` and `csrf()` from `spring-security-test`:

```java
webTestClient.mutateWith(mockUser("alice")
        .authorities(new SimpleGrantedAuthority("CONTRACT_APPROVE")))
    .post()
    .uri("/api/contracts/42/approve")
    .exchange()
    .expectStatus().isForbidden();  // Missing CSRF token

webTestClient.mutateWith(mockUser("alice")
        .authorities(new SimpleGrantedAuthority("CONTRACT_APPROVE")))
    .mutateWith(csrf())
    .post()
    .uri("/api/contracts/42/approve")
    .exchange();  // Also assert actual business outcome
```

Ensure `WebTestClient` is integrated with Spring Security. For bearer APIs, use helpers like `mockJwt()` to check route/authority rules, and separately test the real decoder for signature, issuer, audience, and expiry.

### 17.4. Observing CORS and HSTS with HTTP Tools

```bash
# Inspect preflight for an allowed frontend.
curl -i -X OPTIONS https://api.example.com/api/contracts/42 \
  -H 'Origin: https://portal.example.com' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'

# Repeat with an untrusted origin.
curl -i -X OPTIONS https://api.example.com/api/contracts/42 \
  -H 'Origin: https://untrusted.example.net' \
  -H 'Access-Control-Request-Method: PUT'

# Inspect headers after proxy/CDN.
curl -I https://portal.example.com/
```

**curl does not enforce CORS/CSP/HSTS or cookie rules like a browser.** Use browser Network/Console/Application tools to verify enforcement. Also inspect the `HTTPS response` from the right host: CSP on a JSON API does not protect frontend HTML on another origin.

## 18. Diagnosing Conflicts: Which Default Caused the Behavior?

Instead of guessing, pinpoint the **exact request**, **chain**, **where the response originated**, and **final policy**.

| Symptom | Related Default / Policy | Analysis Path |
| --- | --- | --- |
| POST gets `403` while logged in | Default CSRF or authorization | Check token, session, chain, object permissions |
| GET demands login when intended public | Boot default authn or fallback chain | Add `permitAll` on right route and verify scope |
| OPTIONS returns `401/403` | Preflight hit auth before CORS | Integrate CORS in right chain without opening all origins |
| Browser reports CORS, curl returns `200` | Browser same-origin policy, CORS headers | Inspect allowlist, credentials, actual/preflight responses |
| CSP missing | Framework does not define policy automatically | Set CSP on the right host's HTML response |
| CSP breaks frontend | Directives too strict for assets/inline scripts | Inspect violations, use nonces/hashes or adjust sources deliberately |
| Partner iframe blocked | Default `X-Frame-Options` or custom `frame-ancestors` | Design framing allowlist, test target browsers |
| HSTS missing after deploy | Backend sees HTTP behind TLS termination; edge altered headers | Trusted proxy, HTTPS responses, and HSTS owner |
| HSTS breaks legacy subdomain | Overbroad `includeSubDomains`/preload | Audit domain scope and rollout plan |
| `400` on `%2F` or `;` | Parser, gateway, `StrictHttpFirewall` | Identify rejecting layer before relaxing rules |
| Login succeeds yet cookies aren't sent | SameSite/Secure/Domain/Path, fetch credentials | Browser cookie diagnostics, trusted scheme |
| CSRF token invalid after login/logout | CSRF token lifecycle / session rotation | Refresh token flow after login/logout |
| API enforces permissions yet CDN leaks data | Proxy cache policy and cache key | `Cache-Control`, shared cache rules, A/B user tests |
| JWT API accidentally accepts cookies | Wrong chain matcher or authn config | Test cookie-only, bearer-only, review `securityMatcher` |
| Behavior changed after upgrade | Framework default/DSL/browser changes | Check dependency version, header snapshots, regression tests |

### 18.1. Tracing a Request Deliberately

1. Confirm the **stack** (Servlet or WebFlux) and exact dependency version.
2. List all security chains, matchers, and precedence order. Which chain did the request enter?
3. Determine whether the request uses a **safe** or **unsafe method**, and cookie vs. bearer credentials.
4. Separate **server request rejections** from **browser response blocks**.
5. Compare the **backend response** with the **browser-visible response** through the edge.
6. On `400`, check parser/firewall/path rewriting; on `403`, check CSRF and authorization separately.
7. After editing, re-run both happy-path and negative tests to ensure no protection layer was accidentally disabled.

### 18.2. Avoid Three Dangerous "Quick Fixes"

- **Disabling CSRF app-wide on POST `403`:** exposes cookie sessions to forged requests.
- **Opening CORS to all origins on SPA errors:** risks exposing data to untrusted origins, especially when reflecting origins with credentials.
- **Relaxing `StrictHttpFirewall` wholesale on path `400`:** reopens URL forms where authorization matchers and handlers disagree.

Instead, verify whether the protection is working as intended or revealing a client/server/proxy mismatch, and fix it cleanly within scope.

## 19. Illustrating a Policy Across Three Deployment Environments

### 19.1. Environment A — Same-Origin Web App with Cookie Sessions

Characteristics:

- Frontend and API share the same origin.
- Authentication uses session cookies.
- Includes POST/PUT/DELETE, form login, and logout.

Suggested policy:

- Keep CSRF protection and design form/SPA token submission.
- No need to enable CORS if no cross-origin browser clients exist.
- Enforce route and resource authorization, including downloads/exports.
- Set CSP on HTML, data-aware cache headers, and appropriate frame policies.
- Configure HTTPS/HSTS, cookie attributes, and session lifecycle for the live environment.
- Keep the HTTP firewall strict unless the app uses special URL forms.

### 19.2. Environment B — Cross-Origin SPA Using Cookies/Sessions

Characteristics:

- SPA at `https://portal.example.com`, API at `https://api.example.com`.
- Browser sends session cookies on matching requests.
- Hosts are cross-origin yet potentially same-site.

Suggested policy:

- Keep CSRF; design an SPA token endpoint/flow.
- CORS allowlist for the exact SPA origin with required credentials, methods, and headers.
- Proper cookie `SameSite`/`Secure`/`Domain`; verify in real browsers.
- Place CSP on HTML **at the frontend host**; API JSON headers never replace the SPA's CSP.
- Configure HSTS and proxy forwarding properly on each host.
- Test cookie-less preflights and token-bearing actual requests.

### 19.3. Environment C — Bearer-Only API Behind a Gateway

Characteristics:

- Clients explicitly send bearer JWTs in `Authorization`.
- API endpoints are verified not to rely on cookies/sessions/browser Basic auth.
- Gateway may handle TLS termination, routing, and rate limits.

Suggested policy:

- Validate JWTs (issuer/audience/signature/expiry) and authorize by scope and object.
- May exempt CSRF **for the verified bearer-only API scope**.
- CORS is needed only for real browser clients, not as protection against arbitrary HTTP clients.
- Keep request firewall, URL validation, and TLS/trusted proxy rules.
- If any HTML frontend exists on its own host, attach CSP to that HTML response.
- Token lifecycle, log redaction, and rate limits are explicit decisions—never automatic from bearer auth.

### 19.4. Quick Comparison

| Question | Same-Origin Web | SPA + Cookie | Bearer-Only API |
| --- | --- | --- | --- |
| Need CORS? | Usually no | Yes if cross-origin calls | Only when serving cross-origin browsers |
| CSRF on writes? | Yes | Yes | Inspect credential model; may exempt by scope |
| Session cookie? | Yes | Yes | Should not be relied on to auth API |
| CSP on HTML? | Must design | Needed on SPA host | If HTML pages are involved |
| HTTPS/HSTS? | Needed | Needed for frontend/API | Needed; HSTS on browser-facing hosts |
| Firewall? | Yes | Yes | Yes |
| Object authorization? | Yes | Yes | Yes |

## 20. Hands-On Exercise: Separate What the Framework Does From What You Must Decide

### Context

A development team installs `spring-boot-starter-security` and writes a `SecurityFilterChain`:

```java
@Bean
SecurityFilterChain security(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/health").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

After deployment, these issues surface:

1. POST to change email returns `403`.
2. Cross-origin SPA frontend reports CORS failure.
3. HTML page has no CSP.
4. HSTS is absent in production behind a TLS proxy.
5. URLs containing `;` are rejected.
6. User A can read User B's contract by changing the ID.
7. After logout, the browser retains a session cookie unexpectedly.

### Analysis

| Scenario | Likely a Working Default? | What the Application Must Decide / Fix |
| --- | --- | --- |
| 1. POST `403` | Yes, default CSRF may be protecting properly | Issue/submit token, inspect session/authorization |
| 2. CORS error | No default allowlist infers your frontend | Declare allowed origins, credentials, methods/headers, and preflight |
| 3. Missing CSP | CSP has no auto-inferred policy | Author HTML CSP, handle scripts/nonces, and test |
| 4. Missing HSTS | Backend may not recognize external HTTPS | Trusted forwarding or edge HSTS; verify final HTTPS response |
| 5. Semicolon rejected | Strict firewall may be doing its job | Confirm whether matrix parameters are needed and test end-to-end |
| 6. BOLA/IDOR | Default authn doesn't know owner/tenant | Service-layer object authorization and cross-user tests |
| 7. Cookie/session | Cookies/sessions span multiple components | Configure timeout, logout invalidation, `Secure`/`HttpOnly`/`SameSite` at emitter |

**Extension exercise:** for each row, write one integration or browser test for a valid request and one for a request that must be denied. Assert that state remains unchanged when blocked—never assert only status codes.

## 21. Pre-Release "Default vs. App Policy" Checklist

- [ ] Identify Spring Boot/Spring Security versions and Servlet/WebFlux stack.
- [ ] Inventory all `SecurityFilterChain`/`SecurityWebFilterChain` beans, matchers, ordering, and fallbacks.
- [ ] Know which auto-configured beans were replaced by application-declared beans.
- [ ] Separate authentication mechanisms from object-level authorization.
- [ ] For cookies/sessions, ensure CSRF is active and the frontend sends tokens properly; justify any exemptions.
- [ ] Configure CORS only for required origins, never wildcard with credentials; handle preflights properly.
- [ ] Observe default HTTP headers live; configure custom CSP on HTML responses.
- [ ] Choose frame, cache, MIME, and referrer policies matching data and frontend needs.
- [ ] Verify HTTPS/TLS, HSTS, redirects, and trusted forwarding through the final proxy.
- [ ] Enable HSTS `includeSubDomains`/preload only when the full domain scope is ready.
- [ ] Keep firewall strict; back any URL/method relaxation with rationale and regression tests.
- [ ] Ensure session cookies enforce `Secure`, `HttpOnly`, `SameSite`, timeouts, rotation, and logout.
- [ ] Never equate `STATELESS`/JWT with universal CSRF immunity across all endpoints.
- [ ] Never substitute CORS for authorization or CSP for output encoding.
- [ ] Enforce owner/tenant/ACL checks in services across all read/download/export paths.
- [ ] Inspect headers on final browser-visible responses, including redirects, errors, and CDN/proxy responses.
- [ ] Maintain negative and positive tests for CSRF, permissions, CORS, firewall, sessions, HSTS, and browser policies.
- [ ] Keep regression tests and documented policy intent for comparison during dependency upgrades.

## 22. Key Distinctions to Remember

| Statement | Assessment | Explanation |
| --- | --- | --- |
| "Declaring a custom SecurityFilterChain removes default CSRF." | **False** | Boot's default chain disappears, yet Spring Security's CSRF configurer usually stays active unless disabled |
| "Installing Spring Security auto-generates an SPA-ready CSP." | **False** | CSP requires knowing assets, scripts, frames, nonces/hashes, and HTML-serving hosts |
| "Default HSTS means TLS and certificates are already configured." | **False** | HSTS is only a browser policy; TLS infrastructure must be deployed |
| "Strict firewall automatically protects tenant permissions." | **False** | The firewall validates request shape, not data permissions |
| "Enabling CORS lets all origins read the API." | **False** | Requires explicit allowlists; CORS is not authentication |
| "An app using JWTs can always turn off CSRF." | **False** | Audit every auth path for cookies/ambient credentials |
| "Backend headers alone prove the browser receives them." | **False** | Proxies/CDNs can alter headers or serve their own responses |
| "Session cookie attributes may be emitted by container/Spring Session." | **True** | Inspect `Set-Cookie` at the emitter and on the final response |
| "With multiple chains, you must know which chain receives each request." | **True** | Effective policies depend on matcher and chain ordering |
| "Even useful defaults need negative tests." | **True** | Tests verify defaults actually guard intended routes and versions |

## 23. Official Reference Documentation

Verify against your actual dependency version, as DSL APIs and defaults evolve across versions:

- [Spring Boot — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html)
- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security — Reactive Architecture](https://docs.spring.io/spring-security/reference/reactive/architecture.html)
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html)
- [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html)
- [Spring Security — Servlet Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security — Reactive Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [Spring Security — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security — Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html)
- [Spring Security — Servlet Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — Servlet MockMvc Security Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — Reactive WebTestClient Security Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Framework — Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers)
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Security-Policy)
- [MDN — HTTP Strict Transport Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security)
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie)

**Target learning outcome:** learners do not stop at reading a configuration and declaring "security is enabled." They can pinpoint **what framework/Boot/container/browser/proxy defaults handle**, **what the application must choose per threat model**, **which request paths fall under each policy**, and **concrete test evidence** across both Servlet and Reactive stacks.

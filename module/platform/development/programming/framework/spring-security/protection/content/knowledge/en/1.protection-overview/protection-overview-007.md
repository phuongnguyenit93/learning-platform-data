# Support Scope on Servlet and WebFlux

> **Chapter:** Protection Map  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser protection in Spring Security, including CSRF, CORS, security headers, Content Security Policy (CSP), HSTS, HTTP firewall, and session protection; focusing on configuration and testing for both **Servlet (Spring MVC)** and **Reactive (Spring WebFlux)**.

## 1. Same Security Goal, Not the Same Set of APIs

An order management system can be built on Spring MVC or Spring WebFlux. Regardless of which stack is chosen, the foundational security requirements remain similar:

- Only authenticated users can read private orders.
- Authenticated users must not modify orders belonging to another tenant.
- State-changing requests using session cookies must be defended against CSRF.
- Cross-origin frontends need accurate CORS without indiscriminately opening API read access.
- Browsers must receive appropriate response headers: CSP, frame policy, HSTS, MIME, and cache controls.
- Unusual URLs/methods must not lead to authorization bypasses.
- Login sessions and cookies must have a secure lifecycle across login, logout, and expiration.

However, **Servlet and WebFlux do not share all objects, filters, session APIs, or security context propagation mechanisms**. Copying an `HttpSecurity` configuration into a `ServerHttpSecurity` app may fail to compile; moving a permission check relying on thread-local `SecurityContextHolder` into a Reactive pipeline can read the wrong context.

This lesson answers four questions:

1. **Which mechanisms exist in both stacks?**
2. **Which APIs represent the equivalent mechanisms?**
3. **Which limitations or differences require dedicated design?**
4. **How do you verify the system genuinely protects requests via tests and live deployments?**

### Learning Objectives

After this lesson, learners will be able to:

- Distinguish `SecurityFilterChain`/`HttpSecurity` from `SecurityWebFilterChain`/`ServerHttpSecurity`.
- Pick the right CSRF repository, CORS source, HTTP firewall, context holder, and test framework for each stack.
- Understand when CSRF, CORS, CSP, HSTS, and cookie rules **share the same threat model** yet **differ in implementation**.
- Write security configurations for Servlet and WebFlux applications using cookies/sessions; recognize when bearer-only APIs use a different policy.
- Test permitted requests, rejected requests, and browser/proxy integration issues.
- Avoid mixing Servlet APIs into Reactor streams or assuming that calling Reactive libraries automatically turns a Spring MVC app into WebFlux.

## 2. Servlet and Reactive Differ From HTTP Request Processing Architecture Up

### 2.1. Servlet: Requests Traverse a Servlet Filter Chain

In traditional Spring MVC, a request arrives at the Servlet container and passes through `Filter`s. Spring Security plugs in a `DelegatingFilterProxy`, which delegates to `FilterChainProxy` containing `SecurityFilterChain` instances.

`HttpSecurity` configures security filters, including authentication, authorization, CSRF, security headers, and other filters per chain. Servlet provides `HttpServletRequest`, `HttpServletResponse`, `HttpSession`, and associated request/thread mechanisms.

```mermaid
flowchart LR
    A["Browser / HTTP client"] --> B["Servlet container"]
    B --> C["Servlet Filters"]
    C --> D["FilterChainProxy"]
    D --> E["SecurityFilterChain"]
    E --> F["DispatcherServlet / Spring MVC"]
    F --> G["Controller → Service → Repository"]
```

Spring MVC can use asynchronous return types and integrate some Reactive libraries; that **does not remove the Servlet stack** as long as Spring MVC handles the HTTP request.

### 2.2. WebFlux: Security Uses `WebFilter`s and the Reactor Context

In Spring WebFlux, requests are processed by the Reactive HTTP model and `WebFilter`s. Spring Security uses `WebFilterChainProxy` with `SecurityWebFilterChain` instances configured by `ServerHttpSecurity`.

The security context travels via the **Reactor context** instead of assuming a request stays on a single thread from start to finish. Reactive code must avoid arbitrarily reading thread-local `SecurityContextHolder` to obtain `Authentication` inside `Mono`/`Flux` operators.

```mermaid
flowchart LR
    A["Browser / HTTP client"] --> B["Reactive HTTP runtime"]
    B --> C["WebFilterChainProxy"]
    C --> D["SecurityWebFilterChain"]
    D --> E["DispatcherHandler / WebFlux"]
    E --> F["Handler → Reactive Service"]
    F --> G["Mono / Flux / Reactive data access"]
```

**Reactive does not make an application inherently more secure.** WebFlux still needs authentication, resource permissions, CSRF if using cookies, CORS if cross-origin, security headers, firewall protection, and session management. Calling a blocking database driver or invoking `block()` carelessly inside the pipeline also risks stalling the event loop.

### 2.3. How to Identify the Real Stack

Verify whether the system uses **Spring MVC Servlet** or **Spring WebFlux** to process HTTP requests. Do not guess from class names or the presence of `Mono` in services. If both Spring MVC and WebFlux sit on the classpath in a Spring Boot app, Boot usually favors the Servlet model unless configured otherwise. Verify the actual runtime `ApplicationContext` and HTTP server before applying configurations.

## 3. Spring Security Protection Support Scope Matrix

| Security Need | Servlet / Spring MVC | Reactive / WebFlux | Policy Invariant |
| --- | --- | --- | --- |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` | Chain must match requests with a clear fallback |
| HTTP configuration | `HttpSecurity` | `ServerHttpSecurity` | Choose mechanisms and scope |
| Route authorization | `authorizeHttpRequests` | `authorizeExchange` | Action and object permissions are always needed |
| Method authorization | `@EnableMethodSecurity` | `@EnableReactiveMethodSecurity` | Enforce service-level permissions where appropriate |
| Security context | `SecurityContextHolder` and request/thread mechanics | `ReactiveSecurityContextHolder` in Reactor context | Trust only an authenticated principal |
| CSRF filter | `CsrfFilter` | `CsrfWebFilter` | Retain protection if browsers auto-send credentials |
| CSRF repository | `CsrfTokenRepository`, commonly `HttpSessionCsrfTokenRepository` | `ServerCsrfTokenRepository`, commonly `WebSessionServerCsrfTokenRepository` | Frontend must have a way to obtain/send tokens |
| CORS source | `org.springframework.web.cors.CorsConfigurationSource` | `org.springframework.web.cors.reactive.CorsConfigurationSource` | Origins/methods/headers/credentials must be explicit |
| Response headers | `HttpSecurity.headers(...)` | `ServerHttpSecurity.headers(...)` | CSP and header policies must fit responses |
| HSTS | HTTP response headers/TLS in Servlet | HTTP response headers/TLS in Reactive | Browsers record HSTS only over valid HTTPS |
| HTTP firewall | `HttpFirewall`, `StrictHttpFirewall` | `ServerWebExchangeFirewall`, `StrictServerWebExchangeFirewall` | Restrict anomalous paths/methods |
| Session | `HttpSession` | `WebSession` | Protect login/logout, cookies, and expiration |
| Security context persistence | `SecurityContextRepository` | `ServerSecurityContextRepository` | Context persistence must match the auth model |
| Request matcher | Servlet `RequestMatcher` | Reactive `ServerWebExchangeMatcher` | Chain selection and route rules must stay consistent |
| HTTP testing | `MockMvc` + `spring-security-test` | `WebTestClient` + `spring-security-test` | Test both blocked and permitted requests |
| Bearer JWT resource server | `oauth2ResourceServer(...jwt(...))` on `HttpSecurity` | Corresponding config on `ServerHttpSecurity` | Token validation, scopes, and data permissions |
| Gateway and proxy | Servlet forwarded headers/container integration | Reactive forwarded headers/web integration | Trust forwarding metadata only from trusted proxies |

The listed APIs are **common modern Spring Security API families**, not a claim that every released version shares identical methods or defaults. Always verify against your running dependency and API signatures.

## 4. Protection Scope Depends on Security Chains as Well as the Stack

An application can define multiple security chains:

- Browser pages using cookies/sessions and CSRF.
- `/api/**` using bearer tokens.
- Health/metrics endpoints with dedicated policies.
- Webhooks verifying request signatures instead of form login.

In Servlet, Spring Security picks one matching `SecurityFilterChain`; in WebFlux, it picks one matching `SecurityWebFilterChain`. **A single request does not run through every chain sequentially.** Rules in another chain do not protect a request already handled by a higher-priority chain.

```mermaid
flowchart TD
    R["HTTP Request"] --> M{"Matches priority API chain?"}
    M -- Yes --> API["API chain\nJWT / route permissions"]
    M -- No --> W{"Matches browser chain?"}
    W -- Yes --> B["Browser chain\nSession + CSRF"]
    W -- No --> N["No matching chain:\nrisk of missing protection layers"]
```

Therefore, before debugging a `403` or an unprotected endpoint, identify **which chain handled the request**, rather than merely spotting a `csrf(...)` or `headers(...)` call somewhere in the codebase.

### 4.1. Chain Inventory Questions

1. Is the endpoint's real stack Servlet or WebFlux?
2. Which chain has a matcher matching this request, and at what order?
3. What authentication, authorization, and CSRF policies does that chain enforce?
4. Will undeclared endpoints be denied, or could they fall outside any security chain?
5. Was the response produced by the application or by a gateway/CDN before reaching the security chain?

## 5. CSRF: Two Implementations, One Attack Model

### 5.1. Why Do Both Servlet and WebFlux Need CSRF When Using Cookies?

Suppose a user logs in with a session cookie and then visits an untrusted site. That site can try to make the browser send a state-changing request carrying the cookie under active cookie rules.

Authentication may succeed because the victim's cookie is attached, yet the request does not necessarily reflect their intent. A **CSRF token** is a server-side control to reject state-changing requests that fail verification.

Distinguish:

- Session cookies are auto-sent by the browser per `Domain`, `Path`, `SameSite`, `Secure`, and request context.
- Bearer tokens explicitly set in `Authorization` by a client cannot be guessed and attached by an HTML form from an external origin, provided the API genuinely accepts only that mechanism.
- CORS does not replace CSRF: a cross-origin form can **send** a request even when the originating JavaScript cannot **read** the response.

### 5.2. Servlet CSRF: Request Filter and Repository

In Servlet:

- `CsrfFilter` inspects protected requests.
- `CsrfTokenRepository` stores/loads the expected token; `HttpSessionCsrfTokenRepository` is the common default.
- `CsrfTokenRequestHandler` controls how tokens are supplied and resolved on requests in modern versions.
- `CookieCsrfTokenRepository` can serve certain SPAs, yet does not automatically make an SPA secure if token lifecycle and request handlers are improperly wired.

Example intentionally keeping CSRF in `HttpSecurity`:

```java
.csrf(Customizer.withDefaults())
```

This line **does not automatically generate** frontend forms or expose a token-issuing endpoint. With server-rendered forms, template integrations can inject the token automatically; with SPAs, design explicit token retrieval and resubmission.

### 5.3. WebFlux CSRF: `WebFilter` and `WebSession` Repository

In WebFlux:

- `CsrfWebFilter` enforces protection.
- `ServerCsrfTokenRepository` is the corresponding abstraction.
- `WebSessionServerCsrfTokenRepository` is the common default repository.
- Tokens are provided via Reactive types and exchange attributes rather than `HttpServletRequest`/`HttpSession`.

Example:

```java
.csrf(Customizer.withDefaults())
```

The syntax looks identical, yet **it is invoked on `ServerHttpSecurity`**, not `HttpSecurity`. WebFlux repositories, contexts, and token resolution differ from Servlet.

### 5.4. CSRF Scope: Safe Methods and Intentional Exemptions

`GET`, `HEAD`, `OPTIONS`, and `TRACE` are considered safe under HTTP semantics. Standard CSRF configs skip token checks for these methods, so applications **must never use GET to approve orders, transfer money, or change email addresses**.

For bearer-only APIs, CSRF exemption can be considered for the scope proven not to accept cookies/sessions or browser auto-attached credentials. Never rely on labels like "REST", "JWT", or `STATELESS` to disable CSRF globally.

### 5.5. CSRF Error Matrix Across Both Stacks

| Scenario | Servlet Checks | WebFlux Checks |
| --- | --- | --- |
| POST missing token | `CsrfFilter`, form, request header | `CsrfWebFilter`, token on exchange |
| Invalid token after login/logout | `HttpSession`, repository, handler, token lifecycle | `WebSession`, repository, and lifecycle |
| SPA reads token from cookie | `CookieCsrfTokenRepository` + token/masked-token resolver | Repository/handler suited for WebFlux SPA |
| Preflight `OPTIONS` request | CORS integration before rejecting auth | Reactive CORS integration before rejecting auth |
| Testing requests with tokens | `MockMvc` with `with(csrf())` | `WebTestClient` with `mutateWith(csrf())` |
| Request returns `403` despite valid token | URL/method/object authorization | `authorizeExchange` and reactive service permissions |

**Key reminder:** sharing the name "CSRF" does not mean Servlet repositories or test helpers work in WebFlux.

## 6. CORS: Same Browser Rules, Different Spring Configuration Sources

### 6.1. CORS Operates Outside Servlet/WebFlux Differences

Suppose the frontend is at `https://portal.example.com` and the API is at `https://api.example.com`. These are **two distinct origins**. The browser may send a preflight when request method/headers require it:

```http
OPTIONS /api/orders/42 HTTP/1.1
Host: api.example.com
Origin: https://portal.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-csrf-token
```

Preflights usually **carry no session cookies**. CORS must run before authentication components that could reject preflight. The server responds with appropriate allow-origin, allowed methods, allowed headers, and credentials policy; the browser decides whether JavaScript may read the response.

When returning credentialed CORS responses, never use `Access-Control-Allow-Origin: *`. Allow only real origins in your topology, and never blindly reflect arbitrary client `Origin` headers.

### 6.2. Servlet: Spring Web `CorsConfigurationSource`

In Servlet, `UrlBasedCorsConfigurationSource` lives in `org.springframework.web.cors`:

```java
@Bean
UrlBasedCorsConfigurationSource servletCorsSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://portal.example.com"));
    cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
    cors.setAllowedHeaders(List.of("Content-Type", "X-CSRF-TOKEN"));
    cors.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cors);
    return source;
}
```

It can be wired into `HttpSecurity` via `cors(...)` with a specific source:

```java
.cors(cors -> cors.configurationSource(servletCorsSource))
```

In this example, `servletCorsSource` is a bean injected into the chain configuration; the snippet does not imply login, logout, or CSRF token flows are complete.

### 6.3. WebFlux: Spring Web Reactive `CorsConfigurationSource`

In WebFlux, the identically named class lives in the Reactive package. Because names collide, imports matter greatly.

```java
@Bean
org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource
        reactiveCorsSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://portal.example.com"));
    cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
    cors.setAllowedHeaders(List.of("Content-Type", "X-CSRF-TOKEN"));
    cors.setAllowCredentials(true);

    org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource
        source = new org.springframework.web.cors.reactive
            .UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cors);
    return source;
}
```

This source can be passed to `ServerHttpSecurity.cors(...)` as a reactive CORS configuration source. **Do not import Servlet's `org.springframework.web.cors.UrlBasedCorsConfigurationSource`** merely because your IDE autocompletes the matching class name.

### 6.4. What CORS Does Not Solve

- Does not authenticate principals.
- Does not replace permissions on orders/documents.
- Does not block non-browser HTTP clients like `curl`, mobile apps, or server-to-server callers.
- Does not replace CSRF tokens when browsers auto-send cookies.
- Does not automatically add CORS to responses generated by a proxy/WAF before Spring Security.

**Tests must check both preflights and actual requests**, in a browser and on final post-proxy responses; a passing `curl` GET alone is insufficient.

## 7. Security Headers: Header-Writing APIs on Both Stacks, Browser Enforcement

Spring Security provides APIs to write security response headers in both Servlet and WebFlux:

- Servlet: `HttpSecurity.headers(...)`.
- Reactive: `ServerHttpSecurity.headers(...)`.

Common headers may be enabled by default in standard web setups, such as cache control, `X-Content-Type-Options: nosniff`, `X-Frame-Options`, and HSTS under HTTPS conditions. The exact header set and values **depend on version, configuration, chain, scheme, and proxy layers**.

### 7.1. Framework-Supported Headers vs. Application-Chosen Policies

| Header / Policy | Servlet | WebFlux | What the Application Decides |
| --- | --- | --- | --- |
| `X-Content-Type-Options` | Servlet response header writer | Reactive response header writer | Accurate content types; upload/download policies |
| Cache headers | Header writer | Header writer | Which data is private vs. cacheable assets |
| `X-Frame-Options` | Header writer | Header writer | Which frames are permitted? CSP `frame-ancestors` |
| `Content-Security-Policy` | Content security policy DSL | Corresponding DSL | Sources, nonces/hashes, iframes, and live frontend needs |
| `Referrer-Policy` | Version-dependent config support | Version-dependent config support | Level of URL data shared via referrer |
| `Strict-Transport-Security` | HTTP response over HTTPS | HTTP response over HTTPS | `max-age`, subdomains, preload, and TLS owner |
| `Set-Cookie` | Container / Spring Session / cookie mechanism | `WebSession` / cookie resolver | `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path` |

A policy only takes effect when **the browser receives the header on the right document response**. For example, if SPA HTML is served by a CDN at `https://portal.example.com` and JSON comes from `https://api.example.com`, CSP on the JSON API does not automatically govern scripts in the portal's HTML.

### 7.2. CSP on Both Stacks

CSP cannot automatically guess which scripts/assets are legitimate. Basic policy example:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

In Servlet, configure on `HttpSecurity`:

```java
.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp.policyDirectives(
        "default-src 'self'; script-src 'self'; " +
        "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    ))
)
```

In WebFlux, the DSL syntax is similar on `ServerHttpSecurity`:

```java
.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp.policyDirectives(
        "default-src 'self'; script-src 'self'; " +
        "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    ))
)
```

These snippets illustrate the **DSL**, not standalone Java programs. If the frontend uses inline scripts, CDNs, workers, WebSockets, frames, or external fonts, configure `script-src`/`connect-src`/`style-src`/`img-src` and other directives accordingly.

CSP reduces XSS impact yet **does not replace output encoding or sanitization**. You can trial with `Content-Security-Policy-Report-Only` before enforcing blocking mode. For clickjacking, distinguish `frame-ancestors` (who may embed this page) from `frame-src` (which sources this page may embed).

### 7.3. Sensitive Data and Caching

Cache headers restrict storage/reuse per policy, though CDNs may enforce their own rules. A response holding Alice's profile can still be served to Bob if a shared cache is misconfigured, even when Servlet or WebFlux properly authorized the first request.

- Highly sensitive data may require `Cache-Control: no-store`.
- Fingerprinted static assets can use long-term caching.
- `Vary: Origin` for CORS never makes personal user data safe for public caching.

Inspect responses **behind the gateway/CDN**, not just application headers in local tests.

## 8. HTTPS and HSTS: Mechanisms Independent of Servlet or Reactive

TLS typically terminates at the application or a reverse proxy. HSTS is announced in `Strict-Transport-Security`, yet **enforced by the browser** once received over valid HTTPS.

```http
Strict-Transport-Security: max-age=31536000
```

Common points across both stacks:

1. Adding Spring Security does not configure certificates, TLS, or HTTP → HTTPS redirects across your infrastructure.
2. Browsers record HSTS only over valid HTTPS; HTTP responses never substitute for TLS deployment.
3. `includeSubDomains` can impact legacy/staging hosts; `preload` requires meeting criteria and operational commitments.
4. Backends behind a TLS proxy may receive internal HTTP; if `request.isSecure()` or the reactive scheme equivalent is not restored accurately, HSTS and redirects can break.
5. Either the **edge** or the **app** can own HSTS; inspect final browser-facing responses and avoid conflicting policies.

### 8.1. Forwarded Headers: Different Abstractions, Same Trust Principle

A reverse proxy may send:

```http
Forwarded: for=198.51.100.10;proto=https;host=api.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
```

These headers **are untrustworthy if Internet clients can forge them directly against the backend**. Proxies must strip/overwrite client-sent values; backends should accept forwarding metadata only from trusted hops.

Spring Framework's forwarded-header mechanisms differ:

- Servlet uses `ForwardedHeaderFilter` and container/Boot integration.
- WebFlux uses `ForwardedHeaderTransformer` and Reactive server/Boot integration.

Spring Boot example—**use only after designing a trusted proxy**:

```yaml
server:
  forward-headers-strategy: framework
```

Some environments work better with `native` container/server handling. Never assume this setting creates a trust boundary on its own; restrict direct backend access and sanitize forwarding headers at the edge.

### 8.2. Test in the Real Environment

Do not test only the local backend:

- Is TLS actually valid in the browser?
- Do redirects lead cleanly to `https://...` without loops?
- Does HSTS appear on HTTPS responses for the right hostname?
- Are `Secure` cookies emitted properly?
- Do OAuth2 callbacks and absolute URLs use the right external scheme/host?
- Do HSTS and CSP remain present when a CDN/WAF returns error responses?

## 9. HTTP Firewall: Two Implementations with Matching Goals

Servlet uses `HttpFirewall` and `StrictHttpFirewall`, typically wired into `FilterChainProxy`. WebFlux uses `ServerWebExchangeFirewall` and `StrictServerWebExchangeFirewall` correspondingly.

Firewalls block requests whose paths/methods are structured in ways that cause ambiguity across proxies, parsers, authorization matchers, and handlers:

- Encoded slashes `%2F` and multiple slashes `//`.
- Semicolons `;` in paths or matrix variables.
- Backslashes, control characters, dot segments, and unusual encodings.
- Unexpected HTTP methods.

### 9.1. Servlet: Relax One Rule Only with Justification

Example relaxing semicolons in Servlet:

```java
@Bean
StrictHttpFirewall httpFirewall() {
    StrictHttpFirewall firewall = new StrictHttpFirewall();

    // Enable only when matrix variables are genuinely used
    // and you have tested proxy -> firewall -> matcher -> handler.
    firewall.setAllowSemicolon(true);

    return firewall;
}
```

**Do not treat this as a recommended default.** Allowing semicolons can alter how multiple layers parse URLs, increasing matcher/handler mismatch risk.

### 9.2. Reactive: You Cannot Substitute a Servlet `HttpFirewall` Bean

In WebFlux, `StrictServerWebExchangeFirewall` operates on `ServerWebExchange`, not `HttpServletRequest`. Registering a Servlet `StrictHttpFirewall` bean **does not configure** the firewall for `WebFilterChainProxy`.

Consult the Reactive APIs and integration for your version when customizing. If your goal is simply supporting valid URLs, prefer unambiguous URLs or narrow rule changes rather than disabling the firewall.

### 9.3. The Firewall Knows Nothing About Resource Permissions

A completely valid path `GET /api/orders/42` can still be a BOLA/IDOR flaw if Bob accesses Alice's order. The firewall does not check owners/tenants; both stacks must enforce permissions in services or matching authorization components.

## 10. Sessions: `HttpSession` Differs From `WebSession` and Security Context Repositories

### 10.1. Servlet Sessions

In Servlet, `HttpSession` ties to the Servlet container/session store. Spring Security persists `SecurityContext` via `SecurityContextRepository` and session-management integrations.

With standard form login:

- Successful authentication can create/rotate the session ID per policy.
- Servlet supports session fixation protection; `changeSessionId` is common on modern containers.
- Logout must invalidate the session properly and clear cookies when configured.
- Session timeouts, concurrency, and clustered storage depend on app and infra choices.

Never assume every custom authentication filter persists the security context automatically; verify your framework/version's persistence behavior.

### 10.2. Reactive `WebSession`

In WebFlux, `WebSession` and `ServerSecurityContextRepository` are distinct abstractions. Security context may be stored/restored via `WebSession` or another repository depending on the auth model.

Key differences:

- Do not use `HttpSession` or Servlet session event listeners directly.
- Do not copy Servlet concurrency/fixation APIs to Reactive without checking version-specific Reactive support.
- Reactive security context flows via the Reactor context; requests can switch threads.
- Logout/cookie lifecycles and persistence must still be verified with real HTTP calls.

### 10.3. Who Emits the Cookie?

Cookies may be issued by the Servlet container, Spring Session, or Reactive `WebSession`/cookie handling. A single Spring Security chain alone does not guarantee every cookie carries:

```http
Set-Cookie: SESSION=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Choose explicitly:

- `Secure` whenever cookies should travel only over HTTPS.
- `HttpOnly` for session cookies JavaScript must not read.
- `SameSite` matching same-site/cross-site topology and login redirects.
- Narrow `Domain`/`Path` scopes.
- Aligned browser cookie lifetimes and server session expiration.

`SameSite=None` generally requires `Secure` in modern browsers, though third-party cookie restrictions may still apply. `HttpOnly` stops JavaScript from reading cookies directly, yet **does not make XSS harmless**: scripts running in-origin can still fire requests using the cookie.

### 10.4. Bearer-Only APIs

In both Servlet and WebFlux, an API relying solely on bearer tokens can opt **not to store authentication in a session** and apply a different CSRF policy than cookie apps. Still verify token validation, expiry, issuer, audience, scopes, and object authorization. Calling `STATELESS` does not prove every filter stopped accepting cookies/ambient credentials.

## 11. Authentication/Authorization: Different APIs, Same Business Decisions

### 11.1. Route and Method Authorization

Servlet uses:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET, "/api/orders/**")
        .hasAuthority("ORDER_READ")
    .anyRequest().authenticated())
```

WebFlux uses:

```java
.authorizeExchange(auth -> auth
    .pathMatchers(HttpMethod.GET, "/api/orders/**")
        .hasAuthority("ORDER_READ")
    .anyExchange().authenticated())
```

Both snippets enforce **route-level** rules; neither decides whether Bob can read Alice's order #42. Both stacks need object-level authorization checking tenant, owner, ACL, and business state.

### 11.2. Method Security and Reactive Return Types

In Servlet, enable `@EnableMethodSecurity` to apply annotations like `@PreAuthorize` on methods. In WebFlux, use `@EnableReactiveMethodSecurity` and note that rules execute inside Reactive pipelines; method return types and contexts must align.

Illustrative policy idea:

```java
// Business example; policy, repository, and Order type are assumed.
boolean canRead(Authentication actor, Order order) {
    return actor.getAuthorities().stream()
        .anyMatch(a -> a.getAuthority().equals("ORDER_READ"))
        && sameTenant(actor, order)
        && orderAcl.allowsRead(actor, order);
}
```

In WebFlux, if policy checks perform reactive I/O, return `Mono<Boolean>` and compose via `flatMap`; never call `block()` inside a request pipeline. Never trust a client-supplied tenant ID as proof of permission.

### 11.3. Common Mistake When Migrating From Servlet to WebFlux

Servlet code often reads:

```java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();
```

That pattern **is not a safe general way to fetch the principal in a Reactive pipeline**. In WebFlux, inject the principal/`Authentication` via handler parameters, or read the context via:

```java
Mono<Authentication> currentAuthentication =
    ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication);
```

This Reactive pattern must execute within the subscription carrying the Reactor security context. Never call `block()` to extract the principal outside the reactive flow.

## 12. Full Example Config: Servlet with Form Login and Session Cookie

Assumptions:

- Servlet app serves HTML and APIs on the **same origin**.
- Users sign in via cookie/session.
- `POST /api/orders/{id}/approve` mutates data.
- `ORDER_APPROVE` authority exists, while per-order permissions are checked additionally in the service.
- Browsers need a CSP for HTML pages.

```java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class ServletHttpProtectionConfig {

    @Bean
    SecurityFilterChain browserChain(HttpSecurity http) throws Exception {
        return http
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; script-src 'self'; " +
                    "object-src 'none'; base-uri 'self'; " +
                    "frame-ancestors 'none'"
                ))
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**", "/error")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/health")
                    .permitAll()
                .requestMatchers(HttpMethod.POST,
                    "/api/orders/*/approve")
                    .hasAuthority("ORDER_APPROVE")
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("ORDER_READ")
                .anyRequest().denyAll()
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .build();
    }
}
```

**Configuration breakdown:**

- `csrf(withDefaults())` preserves protection on cookie-backed unsafe requests; the frontend must submit CSRF tokens.
- `headers(...contentSecurityPolicy(...))` attaches an explicit CSP; adapt it if the frontend uses inline scripts, CDNs, or external connections.
- `authorizeHttpRequests` enforces functional roles, **never replacing object authorization**.
- `formLogin` configures login handling; pair with a user store and proper session storage.
- `anyRequest().denyAll()` strictly rejects undeclared routes; real apps must declare all active routes, including HTML pages.
- Verify HSTS, caching, cookies, and sessions on live responses; CSP only protects **HTML actually passing through this chain**.

This is an **educational configuration**, not a standalone compilable program: supply imports, user store, controllers, token flow, and business permission logic.

### 12.1. If API and Frontend Have Different Origins

Add a CORS policy for the exact origin and enable integration in `HttpSecurity`. With cookie sessions, CSRF tokens remain necessary. Never call `cors(withDefaults())` alone and assume a proper allowlist exists.

### 12.2. If Running Behind a Gateway and TLS Termination

Verify trusted forwarding metadata, redirects, `Secure` cookies, and HSTS. If Spring Security sees internal plain HTTP, HSTS may be omitted. You may assign HSTS emission to the edge if that matches your agreed architecture.

## 13. Full Example Config: WebFlux with Form Login and `WebSession`

Assume the **same threat model** as Section 12, except the application runs on WebFlux:

```java
@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity
class ReactiveHttpProtectionConfig {

    @Bean
    SecurityWebFilterChain browserChain(ServerHttpSecurity http) {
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
                .pathMatchers("/login", "/assets/**", "/error")
                    .permitAll()
                .pathMatchers(HttpMethod.GET, "/health")
                    .permitAll()
                .pathMatchers(HttpMethod.POST,
                    "/api/orders/*/approve")
                    .hasAuthority("ORDER_APPROVE")
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("ORDER_READ")
                .anyExchange().denyAll()
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

The security principles match Servlet, yet **classes and request APIs cannot be swapped**:

- `ServerHttpSecurity` configures `SecurityWebFilterChain`.
- `authorizeExchange` uses Reactive `ServerWebExchange` matchers.
- CSRF uses `CsrfWebFilter` and its matching repository.
- Sessions use `WebSession`; security context propagates via Reactor context.
- CSP applies to HTML responses; HSTS depends on HTTPS/trusted proxies.
- Route authorization still never replaces object authorization in reactive services.

### 13.1. Reactive Service: Checking Object Permissions in the Pipeline

Example using a Reactive repository, purely to show structure:

```java
Mono<OrderView> readOrder(
        String orderId,
        Authentication actor) {
    return orderRepository.findById(orderId)
        .switchIfEmpty(Mono.error(new OrderNotFoundException()))
        .flatMap(order -> {
            if (!orderPolicy.canRead(actor, order)) {
                return Mono.error(new AccessDeniedException(
                    "Order is outside permitted scope"));
            }
            return Mono.just(orderMapper.toView(order));
        });
}
```

Components `orderRepository`, `orderPolicy`, `orderMapper`, and exceptions are assumed to be defined by your application. If `canRead` performs reactive I/O, return `Mono<Boolean>` and combine via `flatMap`, never `block()`.

## 14. Configuration for Bearer-Only APIs: Architectural Difference Matters More Than Stack Difference

Not every API uses cookies/sessions. If an app **only accepts bearer JWTs in `Authorization`**, with no cookies or browser Basic auth on API endpoints, CSRF risk differs from form-login apps. Within that verified scope, CSRF can be exempted.

### 14.1. Servlet Bearer-Only

```java
@Bean
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .csrf(csrf -> csrf.disable()) // Only for bearer-only APIs
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/public/**")
                .permitAll()
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()))
        .build();
}
```

### 14.2. Reactive Bearer-Only

```java
@Bean
SecurityWebFilterChain apiChain(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            new PathPatternParserServerWebExchangeMatcher("/api/**"))
        .csrf(csrf -> csrf.disable()) // Only for bearer-only APIs
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET, "/api/public/**")
                .permitAll()
            .anyExchange().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()))
        .build();
}
```

Both examples require **JWT decoder/issuer/JWK configuration**, signature/issuer/audience/expiry validation, and appropriate authority mapping. Neither snippet forms a complete auth system by itself.

If the same application also serves cookie-based browser pages, create a separate chain **keeping CSRF active**, with precise matchers/ordering and a proper fallback. Never disable CSRF app-wide simply because one group of endpoints uses JWTs.

Likewise, never assume calling `sessionCreationPolicy(STATELESS)` or omitting `formLogin` proves all cookie/ambient credential paths are absent. Write a test confirming **cookies alone cannot authenticate** the bearer-only API.

## 15. Testing on Servlet with `MockMvc`

`MockMvc` integrates Spring Security via `spring-security-test` to simulate requests without starting an external web server; make sure the filter chain is wired into the test setup.

### 15.1. Testing Missing CSRF Token

Assuming Alice holds authority `ORDER_APPROVE`:

```java
mvc.perform(post("/api/orders/42/approve")
        .with(user("alice").authorities(
            new SimpleGrantedAuthority("ORDER_APPROVE"))))
   .andExpect(status().isForbidden());
```

When using cookies/sessions with default CSRF retained, unsafe requests without tokens are rejected. Tests should also verify the database stays unchanged.

### 15.2. Testing Valid Token Without Permission

```java
mvc.perform(post("/api/orders/42/approve")
        .with(user("bob"))
        .with(csrf()))
   .andExpect(status().isForbidden());
```

`with(csrf())` satisfies CSRF in the test, yet does not grant `ORDER_APPROVE` or access to order #42.

### 15.3. Testing Headers on Chain Responses

```java
mvc.perform(get("/login").secure(true))
   .andExpect(header().string(
       "X-Content-Type-Options", "nosniff"));
```

When testing HSTS, mark the request as HTTPS and ensure the active chain actually emits HSTS. Never conclude the backend lacks HSTS simply because a plain-HTTP test request omitted it.

**Note:** `user()` and `csrf()` mock principal/token state for tests. They do not verify password hashing, OIDC login, cookie attributes, session fixation, or proxy TLS. Those require additional integration/browser/e2e tests.

## 16. Testing on Reactive with `WebTestClient`

`WebTestClient` and `spring-security-test` provide matching test mutators. Integrate Spring Security into `WebTestClient` for Reactive apps.

### 16.1. Missing CSRF Token Is Blocked

```java
webTestClient.mutateWith(mockUser("alice")
        .authorities(new SimpleGrantedAuthority("ORDER_APPROVE")))
    .post()
    .uri("/api/orders/42/approve")
    .exchange()
    .expectStatus().isForbidden();
```

### 16.2. Valid CSRF Does Not Grant Permissions

```java
webTestClient.mutateWith(mockUser("bob"))
    .mutateWith(csrf())
    .post()
    .uri("/api/orders/42/approve")
    .exchange()
    .expectStatus().isForbidden();
```

### 16.3. Mocking JWTs to Test Route Permissions

For bearer-only Reactive APIs, `mockJwt()` creates mock principals/scopes in tests:

```java
webTestClient.mutateWith(mockJwt()
        .authorities(new SimpleGrantedAuthority(
            "SCOPE_orders.read")))
    .get()
    .uri("/api/orders/42")
    .exchange();
```

Remember: `mockJwt()` **does not verify cryptographic signatures, issuers, or audiences** against a real JWT decoder. Write separate integration tests with your resource server config and invalid/expired tokens to verify real authentication.

### 16.4. Quick Helper Comparison

| Need | Servlet | WebFlux |
| --- | --- | --- |
| Mock logged-in user | `.with(user("alice"))` | `.mutateWith(mockUser("alice"))` |
| Add valid CSRF token | `.with(csrf())` | `.mutateWith(csrf())` |
| Mock bearer JWT | Servlet `jwt()` test support | Reactive `mockJwt()` test support |
| Execute HTTP test | `mvc.perform(...)` | `webTestClient...exchange()` |
| Assert response | `andExpect(...)` | `expectStatus()`, `expectHeader()` |
| Test real token validation | Decoder/resource server integration test | Decoder/resource server integration test |

## 17. HTTP and Browser Testing: Stack-Agnostic External Tools

External HTTP tests do not depend on the server stack:

```bash
# Inspect CORS preflight to the API.
curl -i -X OPTIONS https://api.example.com/api/orders/42 \
  -H 'Origin: https://portal.example.com' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'

# Compare with a disallowed origin.
curl -i -X OPTIONS https://api.example.com/api/orders/42 \
  -H 'Origin: https://untrusted.example.net' \
  -H 'Access-Control-Request-Method: PUT'

# Inspect response headers browsers receive over HTTPS.
curl -I https://portal.example.com/
```

`curl` is only an HTTP client. It **does not enforce** same-origin policy/CORS, CSP, HSTS, `SameSite` cookies, or clickjacking defenses like a browser. Verify in a real browser that:

- JavaScript from allowed origins can read the API; disallowed origins are blocked from reading.
- Cookies are sent/omitted per `Secure`, `SameSite`, `Domain`, `Path`, and fetch credentials.
- The **HTML document's** CSP blocks disallowed scripts.
- `X-Frame-Options`/`frame-ancestors` blocks unauthorized iframes.
- HTTPS responses carry proper HSTS and the browser records it.
- Logout renders old sessions unusable.
- CDNs never serve private responses to other users.

## 18. Deployment Conflicts: Do Failures Look the Same in Servlet and WebFlux?

Many issues share **identical symptoms**, yet you must inspect the classes and configs of the right stack.

| Symptom | Check in Servlet | Check in WebFlux | General Rule |
| --- | --- | --- | --- |
| Cookie POST returns `403` | `CsrfFilter`, Servlet repository/handler | `CsrfWebFilter`, Reactive repository/handler | Never disable CSRF before checking token and session |
| Preflight `OPTIONS` gets `401/403` | Servlet CORS source, `HttpSecurity.cors` | Reactive CORS source, `ServerHttpSecurity.cors` | Run CORS before auth that can block preflights |
| `GET /api/**` hits wrong chain | `SecurityFilterChain` matcher/order | `SecurityWebFilterChain` matcher/order | Confirm which chain handles the request |
| Session fails to save auth | `SecurityContextRepository`/`HttpSession` | `ServerSecurityContextRepository`/`WebSession` | Inspect authn persistence and login flow |
| Cookie not sent | Servlet container cookie config | `WebSession` cookie resolver/config | Inspect attributes and browser behavior |
| CSP missing on HTML | Header writer on HTML chain | Header writer on HTML chain | CSP must sit on the right origin's HTML document |
| HSTS missing behind TLS proxy | `ForwardedHeaderFilter`/container | `ForwardedHeaderTransformer`/Reactive runtime | Trusted forwarded headers or edge-owned HSTS |
| URL with `%2F` gets `400` | `StrictHttpFirewall`, Servlet parser | `StrictServerWebExchangeFirewall`, reactive parser | Inspect proxy/path normalization before relaxing firewall |
| `Authentication` null in async code | SecurityContext propagation across Servlet tasks/executors | Reactor context lost across improper bridge | Never assume a single thread/context |
| JWT tests pass, real tokens fail | Decoder/issuer/audience/mapping | Decoder/issuer/audience/mapping | Mock principals do not replace cryptographic checks |
| Browser reports CORS, curl succeeds | Final headers via Servlet/edge | Final headers via WebFlux/edge | Browsers enforce CORS; curl does not |
| Route passes yet wrong tenant reads data | Service object authorization | Reactive service object authorization | BOLA/IDOR cannot be fixed by CSRF or firewalls |

### 18.1. Pinpointing Errors in the Right Layer

1. **Confirm the stack:** Servlet container + Spring MVC or WebFlux?
2. **Confirm the chain:** which matcher, which order, and what CSRF/headers/CORS does that chain apply?
3. **Confirm credentials:** cookie/session, bearer, SSO, or gateway identity headers?
4. **Confirm the rejecting party:** HTTP parser, proxy/WAF, firewall, CSRF, authentication, authorization, or browser?
5. **Inspect the final response:** headers, status, redirects, `Set-Cookie`, CDN cache.
6. **Apply the smallest verifiable fix:** fix token flow, CORS allowlist, object permissions, forwarding metadata, or matchers—instead of turning off a protection layer.
7. **Re-run positive and negative tests:** ensure data stays unchanged on rejected requests and never leaks through copies/caches.

## 19. Limits: Components Not Automatically Protected Just by Using Spring Security Web

Spring Security HTTP protection is one part of application defense; it does not cover every protocol or business layer.

### 19.1. WebSocket, SSE, and RSocket

- **WebSocket** begins with an HTTP handshake, yet messages sent after upgrade do not simply re-enter the same HTTP security filter chain as new HTTP requests. Message/STOMP-level authorization requires dedicated configuration.
- **Server-Sent Events (SSE)** are long-lived HTTP streams; initial authentication and authorization do not guarantee permissions won't change mid-stream or prevent cross-tenant data emission.
- **RSocket** has its own security model and transport semantics; it does not automatically inherit every `HttpSecurity`/`ServerHttpSecurity` rule like HTTP endpoints.

Never assume an HTML-form CSRF configuration protects these specialized communication channels.

### 19.2. Uploaded Content, XSS, and Business Data

CSP limits untrusted script impact yet does not replace:

- Context-aware output encoding/sanitization.
- File type/size validation, safe storage, and safe download serving.
- Owner/tenant permissions on documents.
- Guarding against mass assignment and business-logic abuse.
- Rate limiting and brute-force defenses per product needs.
- Auditing, log redaction, and security monitoring.

### 19.3. Frontend Separated From Backend

If SPA HTML is served by a CDN, configuring CSP inside your JSON API's Spring Security config **does not inject CSP into the SPA's HTML**. Manage security headers wherever HTML is actually served, including error and cached responses.

## 20. When to Choose Servlet vs. When to Choose WebFlux?

**Choosing a stack is an architectural decision, not a security-strength decision.**

| Criterion | Servlet / Spring MVC | Reactive / WebFlux |
| --- | --- | --- |
| Programming model | Familiar request/response and controllers; optional async | Non-blocking `Mono`/`Flux` pipelines |
| Ecosystem libraries | Strong fit for Servlet/JPA frameworks | Suited for end-to-end Reactive HTTP and data clients |
| Security context | Typically tied to request/thread integration | Tied to Reactor context |
| Session | `HttpSession` | `WebSession` |
| HTTP protection | Full core protections discussed here | Equivalent mechanisms for HTTP/web protection |
| Testing | `MockMvc`, Servlet integration tests | `WebTestClient`, Reactive integration tests |
| What to avoid | Reading context carelessly across unmanaged async threads | Blocking I/O and `block()` on event-loop threads |
| Security decisions | Driven by threat model and actual config | Equally driven by threat model and actual config |

If an application is MVC using blocking JPA and server-rendered views, Servlet is usually the practical fit. If an application runs non-blocking I/O end-to-end, WebFlux can help. **Never switch stacks hoping for "stronger" CSRF, CORS, or CSP.**

## 21. Synthesis Exercise: Migrating a Servlet Configuration to WebFlux

### Context

A contract management app originally runs on Servlet:

- Users sign in with session cookies.
- HTML pages and API share the same origin.
- `GET /api/contracts/42` views a contract.
- `POST /api/contracts/42/approve` approves a contract.
- CSP blocks iframes and external scripts.
- A reverse proxy terminates TLS; browsers connect over HTTPS.

The engineering team plans to migrate the API to WebFlux while keeping the same login model and browser behavior.

### Questions

1. Which type replaces `SecurityFilterChain`?
2. Which API replaces `HttpSecurity.authorizeHttpRequests`?
3. Must CSRF remain enabled if cookies are still used?
4. Should the CSRF repository be backed by `HttpSession` or `WebSession`?
5. How is the security context accessed inside Reactor?
6. Can Servlet's `CorsConfigurationSource` be imported directly into WebFlux?
7. Does a `StrictHttpFirewall` bean automatically protect WebFlux?
8. Is CSP on HTML still needed? Who is responsible for HSTS at the proxy?
9. Which tool replaces `MockMvc.with(csrf())` in tests?
10. Can two users with `CONTRACT_READ` view contracts from different tenants?

### Suggested Answers

| Question | Suggested Answer |
| --- | --- |
| 1 | `SecurityWebFilterChain` |
| 2 | `ServerHttpSecurity.authorizeExchange(...)` |
| 3 | **Yes**, because browsers still send session cookies |
| 4 | Use `ServerCsrfTokenRepository`, typically `WebSessionServerCsrfTokenRepository` |
| 5 | `ReactiveSecurityContextHolder` / handler principal in the Reactor context |
| 6 | **No**, import the corresponding Reactive package |
| 7 | **No**, use `ServerWebExchangeFirewall` / `StrictServerWebExchangeFirewall` |
| 8 | **Yes**, CSP on HTML; HSTS must appear on final HTTPS responses from whichever party owns it |
| 9 | `WebTestClient.mutateWith(csrf())` and Reactive test helpers |
| 10 | **No**, object-level and tenant authorization must still be enforced |

### Sample Tests to Write After Migrating

- POST approving a contract with a valid session but missing CSRF → rejected, data unchanged.
- POST with CSRF but missing approval authority → rejected.
- GET a contract from another tenant even with read authority → no data leaked.
- Preflight from allowed origin → handled via CORS; external origin cannot read response.
- HTML includes proper CSP; external iframes are blocked.
- HTTPS responses behind the proxy include valid HSTS with no redirect loops.
- Old session cannot be reused after logout.
- URLs with unusual encoded slashes/semicolons do not bypass matchers.

## 22. Pre-Deployment Review Checklist for Both Stacks

- [ ] Confirm each service's runtime is genuinely Servlet or Reactive, without guessing from dependency names.
- [ ] Give each service the right security chain type, matchers, ordering, and safe fallback.
- [ ] Configure route and method authorization; keep object/tenant checks in business logic.
- [ ] For cookies/sessions, keep CSRF enabled and ensure frontends send valid tokens on unsafe methods.
- [ ] For bearer-only APIs, back any CSRF exemption with proof that no ambient credentials remain.
- [ ] Import the stack-matching CORS source; restrict allowed origins/methods/headers/credentials.
- [ ] Run CORS preflight handling before authentication that rejects cookie-less requests.
- [ ] Place CSP on real HTML responses, not only JSON APIs; verify in browsers.
- [ ] Inspect security headers, cache controls, `X-Frame-Options`/`nosniff`, and HSTS through the edge.
- [ ] Verify HTTPS/trusted forwarding; ensure proxies prevent clients from spoofing forwarded headers.
- [ ] Use the stack-appropriate HTTP firewall; relax URL/method rules only with justification and regression tests.
- [ ] Test `Secure`/`HttpOnly`/`SameSite` cookies, session rotation/timeouts, and logout live.
- [ ] Never call Servlet `SecurityContextHolder` carelessly inside Reactor pipelines.
- [ ] Never call `block()` on event-loop threads to access security contexts or databases.
- [ ] Integrate `MockMvc` or `WebTestClient` with Spring Security; assert data stays unchanged on negative tests.
- [ ] Test the real JWT decoder independently rather than relying solely on `mockJwt()`.
- [ ] Assess non-standard HTTP channels (WebSocket, SSE, RSocket) separately for security.
- [ ] Verify proxy/CDN-generated responses do not drop headers or cache private data.

## 23. Self-Check Questions

**1. Does WebFlux have CSRF and security headers equivalent to Servlet?**  
Yes, configured through `ServerHttpSecurity`, `SecurityWebFilterChain`, and Reactive abstractions; Servlet classes cannot all be reused directly.

**2. Why must `HttpSession` and `WebSession` be kept distinct?**  
They belong to different stacks with different session stores and security context propagation. Cookie policies and session lifecycles must be verified separately.

**3. Can `SecurityContextHolder.getContext()` be used safely anywhere inside a `Mono`?**  
No. Reactive security context propagates through the Reactor context and execution can switch threads.

**4. How does CORS differ from CSRF in WebFlux?**  
The threat model is identical to Servlet: CORS is a browser policy governing cross-origin response reads; CSRF is a server-side defense against forged requests when ambient credentials are used.

**5. Is it right to disable CSRF when migrating from MVC to WebFlux?**  
Not if you still use cookie/session login. Stack choice does not determine CSRF need; authentication mechanisms and threats do.

**6. Why might CSP on a JSON API fail to protect an SPA?**  
Because CSP governs the document rendered by the browser. CSP must sit on the SPA's HTML response from the page-serving host.

**7. How do bearer-only APIs differ between Servlet and WebFlux?**  
DSL, context, filters, and test APIs differ; JWT validation, scopes, object permissions, and TLS principles stay the same.

**8. Does WebFlux's HTTP firewall automatically pick up a `StrictHttpFirewall` bean?**  
No. Reactive has its own firewall abstraction and implementation.

**9. Why might a local test pass while HSTS disappears in production?**  
A proxy may terminate TLS so the backend sees plain HTTP, or a CDN/edge may generate responses without the header. Inspect the final HTTPS response.

**10. What is the top priority when migrating stacks?**  
Preserve **security invariants** (who can access what, forged requests fail, responses carry proper headers, sessions stay protected) rather than merely renaming APIs.

## 24. References and Version Verification Guide

Consult official documentation matching your **active Spring Security/Spring Boot version**, especially where methods, matchers, or default headers evolve:

- [Spring Security — Servlet architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security — Reactive architecture](https://docs.spring.io/spring-security/reference/reactive/architecture.html)
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — WebFlux CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html)
- [Spring Security — WebFlux CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html)
- [Spring Security — Servlet security response headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security — Reactive security response headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [Spring Security — Servlet HTTP firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security — Reactive HTTP firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html)
- [Spring Security — Servlet session management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — Servlet authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — Reactive authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html)
- [Spring Security — Servlet method security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security — Reactive method security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html)
- [Spring Security — MockMvc testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — Reactive testing with WebTestClient](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Boot — Spring Security integration](https://docs.spring.io/spring-boot/reference/web/spring-security.html)
- [Spring Framework — Forwarded headers in Servlet](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers)
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Security-Policy)
- [MDN — Strict Transport Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security)

**Target learning outcome:** learners understand that **Servlet and WebFlux provide corresponding HTTP/browser protection mechanisms without completely interchangeable APIs**. They can pick the right chain, CSRF/CORS repositories, header configurers, firewall, session handling, and test toolkit for each stack while preserving security invariants across design, implementation, and migrations.

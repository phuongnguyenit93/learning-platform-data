# Relationship Between Authentication, Authorization, and Exploit Protection

> **Chapter:** Protection Map  
> **Scope:** `SPRING_SECURITY_HTTP_PROTECTION` — coordinating authentication, authorization, and HTTP/browser defense layers in Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session management; applicable to both Servlet and Reactive (WebFlux).

## 1. The Problem: Authenticated and Authorized Can Still Be Insecure

Consider an order management system:

- Employee `alice` signs in and has the `ORDER_APPROVE` authority.
- The API `POST /api/orders/42/approve` approves order #42.
- The browser sends a session cookie proving the user is logged in.

A request should only perform the approval when **all** of the following conditions hold simultaneously:

1. The server identifies a **trusted identity** for the caller.
2. That identity has **permission to perform the action** and **permission on order #42 specifically**.
3. The request is not exploiting **HTTP, browser, or session** constraints—such as CSRF, ambiguous URLs, or a hijacked session.

**Authentication** answers "who is sending the request?". **Authorization** answers "what is that subject allowed to do on which resource?". **Exploit protection** answers "can HTTP/browser mechanics or an existing login state be abused to force the system into doing the wrong thing?".

None of these layers can fully replace the other two. A malicious site can trigger a request carrying `alice`'s cookie; a valid logged-in account can attempt to access someone else's order; and an inconsistently normalized URL can distort authorization matcher results.

### Learning Objectives

After this lesson, learners will be able to:

- Distinguish the function, inputs, outputs, and limits of authentication, authorization, and HTTP protection.
- Analyze combined attack chains such as **post-login CSRF**, **IDOR/BOLA with a valid account**, **session hijacking**, or **misconfigured CORS**.
- Design an appropriate verification chain for **cookie/session** applications and **bearer token** APIs.
- Configure baseline protections in **Servlet** and **WebFlux**, testing both valid requests and deliberate violations.
- Diagnose a `400`, `401`, `403`, login redirect, preflight error, or CSP violation according to the layer that caused it.

## 2. Three Security Responsibilities and Where They Intersect

| Responsibility | Question | Information Used | Typical Result | Does Not Guarantee by Itself |
| --- | --- | --- | --- | --- |
| **Authentication** | Who is the principal? | Password, session, bearer token, certificate, IdP | `Authentication`, principal, authorities, or auth error | That the principal owns a specific resource; that the request was intentionally initiated by the user |
| **Authorization** | Is the principal allowed to perform this action on this resource? | Principal, roles/scopes, resource attributes, context | Allow or deny access | That the cookie/session wasn't stolen; absence of CSRF/XSS |
| **Exploit Protection** | Are HTTP/browser behaviors or request representations being abused? | CSRF token, `Origin`, URL, method, cookies, TLS, response headers | Block request, constrain browser behavior, protect session | Valid identity; accurate business permissions |

When Spring Security authenticates successfully, an `Authentication` object may be placed in the `SecurityContext`. Authorization then uses this object to make access decisions. However, **a valid `Authentication` only proves the request carried credentials accepted by the system**, not that every effect of the request reflects the user's intent.

On the browser side, cookies can be **attached automatically** to requests according to cookie rules. Thus, an action "with a valid cookie" can still be a CSRF action. Likewise, a valid bearer token can belong to an account that does not own the requested resource.

### Three Questions to Keep Separate

Suppose `POST /api/orders/42/approve` is sent:

- **Who?** Is `alice` authenticated via session or bearer token?
- **Allowed to do what?** Does `alice` hold `ORDER_APPROVE` **and** belong to the group permitted to approve order #42?
- **Is the request valid in the HTTP context?** If relying on cookies, has the state-changing request passed CSRF? Do the firewall and application interpret the URL consistently? Do cookies and the connection satisfy security policies?

These are **simultaneous** conditions. Meeting only one or two is not enough to execute the business operation.

## 3. The HTTP Processing Pipeline: Where Do the Layers Sit?

```mermaid
flowchart TD
    C["Browser / HTTP client"] --> P["TLS, reverse proxy, gateway"]
    P --> F["HTTP firewall & request formatting"]
    F --> CO["CORS and web security filters"]
    CO --> AU["Authentication"]
    AU --> AZ["Authorization: URL / method"]
    AZ --> B["Business-layer resource authorization"]
    B --> R["Response headers & cookies"]
    R --> C
    CO -. "Check CSRF for protected requests" .-> X["Reject invalid request"]
    AZ -. "Missing permissions" .-> X
    B -. "Access to out-of-scope resource" .-> X
    R -. "CSP, frame policy, HSTS enforced by browser" .-> C
```

**Diagram note:** this is a map of **responsibilities**, not a rigid order of every filter. In practice, authentication, CSRF, CORS, exception handling, header, and authorization filters are ordered by the framework and configuration. **CORS preflight** must be handled before authentication components that would reject cookie-less requests; **CSRF** does not wait until after the endpoint executes.

In Servlet:

- `FilterChainProxy` uses one or more `SecurityFilterChain` instances selected by request matcher.
- `HttpSecurity` configures authentication, authorization, CSRF, CORS, HTTP headers, and related filters.
- `HttpFirewall` (typically `StrictHttpFirewall`) rejects many requests with suspicious URL/method representations before normal processing.
- `SecurityContextHolder` governs how `SecurityContext` is stored/accessed in a Servlet context. Do not assume `SecurityContext` is automatically persisted after constructing an `Authentication` manually.

In WebFlux:

- `WebFilterChainProxy` and `SecurityWebFilterChain` handle the Reactive pipeline.
- `ServerHttpSecurity` configures the corresponding mechanisms.
- `StrictServerWebExchangeFirewall` is the firewall layer in the Reactive stack.
- `ReactiveSecurityContextHolder` propagates security context in the **Reactor context**, unlike Servlet's thread-local model. Avoid reading the principal via thread-local directly inside a Reactive flow.

Which **chain** handles a request depends on `securityMatcher`/`securityMatchers` (Servlet) or `securityMatcher` (Reactive), chain ordering, and inner matchers. This is a common reason configurations "look right" while endpoints fail to receive the intended policy.

## 4. Scenario A — CSRF Subverts User Intent Even When Authn and Authz Succeed

### 4.1. Sequence of Events

Suppose `alice` is logged into the order management app with a session cookie. She is authorized to approve order #42. She happens to visit an untrusted website; that site tries to make her browser send a POST to the approval endpoint.

```mermaid
sequenceDiagram
    participant V as Alice / Browser
    participant X as External Site
    participant S as Spring Security App
    V->>S: Log in, receive session cookie
    V->>X: Open external site
    X-->>V: Inject POST form to /api/orders/42/approve
    V->>S: POST + cookie (if cookie policy permits), missing CSRF token
    S-->>V: 403 when CSRF protection blocks it
    Note over S: If CSRF is disabled and cookie is valid, authn/authz alone may allow it through
```

Here, **authentication can succeed** (the cookie identifies `alice`) and **authorization can succeed** (`alice` is permitted to approve orders). The flaw is that **the request did not originate from the user's legitimate intent**.

CORS does not fully solve this issue: a browser can **send** many kinds of cross-origin requests without granting the source page permission to **read** the response. CORS and CSRF perform different jobs.

### 4.2. Proper Defense

- Keep **CSRF token** protection on state-changing operations when using auto-sent authentication, especially cookies/sessions.
- Ensure GET, HEAD, OPTIONS, and TRACE never mutate business state; a `GET /approve?id=42` request is not a safe design.
- Expose the CSRF token only to the legitimate UI, submitting it via the expected form field or header.
- Combine `SameSite`, HTTPS, and `Secure`/`HttpOnly` cookies; they are defense-in-depth helpers, not replacements for CSRF tokens.
- After login/logout or session rotation, verify how tokens are issued/refreshed, especially in SPAs with custom token handling.
- Exempt CSRF only after proving that **the exact endpoint** does not rely on cookies or browser auto-sent credentials. `SessionCreationPolicy.STATELESS` or a "REST API" label is not sufficient proof.

**Scenario takeaway:** CSRF is a clear example of **right identity, right permissions, wrong initiating intent**.

## 5. Scenario B — IDOR/BOLA: Authenticated User Accesses Unauthorized Resources

**IDOR** (*Insecure Direct Object Reference*) or **BOLA** (*Broken Object Level Authorization*) is a missing permission check on the targeted object. A user can know or guess a resource ID and invoke an endpoint that still requires authentication.

Example:

```http
GET /api/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <bob-token>
```

If `bob` is validly authenticated, but order #42 belongs to a department only `alice` may view, both authentication and a simple "is logged in" check are **insufficient**.

### 5.1. Route, Functional, and Object-Level Checks

Three authorization tiers usually need to work together:

| Tier | Question | Example |
| --- | --- | --- |
| URL/HTTP route | Can the request enter this group of endpoints? | `/api/admin/**` requires `ADMIN` |
| Method/service | Does the principal have authority to execute this business function? | `approveOrder` requires `ORDER_APPROVE` |
| Object-level / data | Does the principal have permission on **order #42**? | Does the order share the same tenant, branch, owner, or assigned scope? |

Illustrative policy check:

```java
public Order approveOrder(long orderId, Authentication actor) {
    Order order = orderRepository.findById(orderId)
        .orElseThrow(NotFoundException::new);

    if (!actor.getAuthorities().stream()
            .anyMatch(a -> a.getAuthority().equals("ORDER_APPROVE"))) {
        throw new AccessDeniedException("Missing approval authority");
    }

    if (!orderPolicy.canApprove(actor, order)) {
        throw new AccessDeniedException("Order is outside permitted scope");
    }

    order.approve();
    return orderRepository.save(order);
}
```

This is **illustrative business-policy code**, assuming the interfaces, exceptions, and persistence transactions already exist. In WebFlux, repository calls may return `Mono<Order>` and checks must run inside the Reactive pipeline.

**Core point:** even an `ADMIN` role or `ORDER_APPROVE` authority may not be enough. If the system partitions data by customer/tenant, verify tenant and scope on **every resource**. Never trust a client-supplied `tenantId` alone to prove they may view that tenant's data.

### 5.2. Why CSRF, CORS, and CSP Cannot Fix This

- A valid CSRF token only satisfies an anti-forgery check; it **does not verify object ownership**.
- CORS blocks certain cross-origin JavaScript from reading responses; a user can still send requests directly via a browser, curl, or another client.
- CSP restricts resources and scripts in the browser; it **is not a server-side data access rule**.

**Scenario takeaway:** authentication establishes identity; authorization turns identity into a decision on a **specific action and resource**.

## 6. Scenario C — Hijacked or Fixed Session: Valid Privileges Held by the Wrong Party

When a system uses sessions, anyone holding the session cookie can send requests indistinguishable from the logged-in user. Spring Security cannot automatically know whether **the current bearer of a session ID is truly the account owner** in every situation.

### 6.1. Session Fixation

An attacker tricks a victim into using a known session ID before logging in. If the system fails to rotate the ID upon successful authentication, the attacker can continue using that session post-login.

Defenses include rotating the session ID on login, invalidating sessions on logout, enforcing reasonable timeouts, and never exposing session IDs in URLs/logs. Spring Security on Servlet supports session fixation protection; with modern Servlet containers, `changeSessionId` is the typical default strategy. For custom login flows or special SSO integrations, verify the actual execution path.

### 6.2. Session Hijacking and Cookie Attributes

Example cookie sent by the server:

```http
Set-Cookie: JSESSIONID=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

- `Secure` restricts sending the cookie over unencrypted HTTP.
- `HttpOnly` prevents JavaScript from reading the cookie directly; it **does not render XSS harmless** because malicious script running in a trusted origin can still fire requests using the cookie.
- `SameSite` controls cookie transmission in cross-site contexts, helping reduce CSRF; understand the difference between **site** and **origin**.
- `Path` and `Domain` scope cookie transmission; do not broaden cookie scope unnecessarily.
- The server needs proper session invalidation/logout and timeout policies; deleting a cookie client-side **does not automatically** invalidate server-side state.

This is an example structure, not a guarantee that Spring Security always emits all of these attributes automatically. Cookies may be created by the servlet container, Spring Session, or the WebFlux session subsystem. Inspect the actual `Set-Cookie` header.

### 6.3. How Does Stronger Authentication Help?

MFA, strong password hashing, login rate limiting, and credential-stuffing/anomaly detection reduce account takeover risk. However, Spring Security **does not automatically enable full rate limiting or bot protection** merely by calling `formLogin()`; many systems require a gateway, rate limiters, identity provider controls, and monitoring.

Strong authentication lowers account compromise probability, but if an application has IDOR or XSS, **hardening login does not automatically fix authorization or content-handling bugs**.

## 7. Scenario D — Mistaking CORS for API Authorization

CORS controls whether **JavaScript in a browser can read a response from another origin**. For example:

- Frontend: `https://app.example.com`
- API: `https://api.example.com`
- External site: `https://evil.example.net`

`app.example.com` and `api.example.com` are **cross-origin** even though they may be **same-site**. If the frontend calls `fetch()` with cookies, the API needs a compatible CORS policy; otherwise, the server might process the request while the browser refuses to let the script read the result.

### 7.1. How Do CORS, Authentication, and Authorization Apply?

| Component | Sample Condition | Effect |
| --- | --- | --- |
| CORS | `Origin: https://app.example.com` is in the allowlist | Browser is allowed to read cross-origin responses meeting the criteria |
| Authentication | Valid session cookie / bearer token | Server can identify the principal |
| Authorization | Principal has `ORDER_VIEW` and permission on order #42 | Server allows reading order #42 data |
| CSRF | Cookie-based POST includes a CSRF token | Server blocks forged actions even with a valid cookie |

Enabling CORS without requiring login still leaves API data exposed; blocking CORS without authorization still leaves the API accessible from non-browser tools.

### 7.2. Preflight Does Not Represent an Authenticated User

```http
OPTIONS /api/orders/42 HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-csrf-token
```

Browsers normally do not send cookies on preflight requests. If authentication rejects `OPTIONS` before CORS runs, the frontend reports a CORS failure. The fix is integrating CORS into the security chain **in the right order**, not opening business endpoints to every origin.

When allowing credentials, `Access-Control-Allow-Origin` must name an allowed specific origin; never use wildcard `*` on credentialed responses. Restrict origins, methods, and headers, and inspect actual responses. With multiple origins, watch cache behavior and `Vary: Origin`.

**CORS does not identify the user and does not grant business permissions.** Still, CORS policies must be designed carefully because an overly broad allowlist—especially combined with credentialed cookies and a compromised origin—can expose data the user is authorized to read.

## 8. Scenario E — XSS, CSP, Clickjacking: A Valid Request Does Not Mean a Trusted UI

### 8.1. XSS Can Borrow an Authenticated Session's Privileges

Suppose an order note field contains unescaped HTML that renders as JavaScript. When `alice` views the order, the script runs inside the application's origin and can issue requests as the logged-in user.

Defense layers:

1. **Prevent XSS at the root** with context-aware output encoding (HTML/attribute/JavaScript/URL), safe DOM APIs, and sanitization if HTML input is genuinely allowed.
2. **CSP** limits allowed script and resource sources; avoid `'unsafe-inline'` and use nonces/hashes when inline scripts are needed.
3. **`HttpOnly` cookies** prevent direct cookie reads; remain aware that scripts can still send requests within the origin.
4. **Authorization** continues to constrain privileges and resource scope; least-privilege accounts limit blast radius during XSS.
5. **CSRF** mainly blocks forged requests from another context; XSS running inside a legitimate origin can often access/submit CSRF tokens, so never treat CSRF tokens as XSS protection.

An illustrative CSP for a page requiring no inline scripts:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

**CSP is not enabled automatically as a complete app-specific policy.** Spring Security provides mechanisms to configure security headers, but each application must pick a CSP matching its actual assets. You can test with `Content-Security-Policy-Report-Only` before enforcing a blocking policy.

### 8.2. Clickjacking Exploits the UI Without Breaking Passwords

An attacker embeds an application where the user is logged in inside an `iframe`, overlaying or disguising click targets. They exploit the user's own interactions with the UI.

Defenses:

- `X-Frame-Options: DENY` / `SAMEORIGIN` (as required).
- CSP `frame-ancestors` to specify who may embed the application.
- For sensitive transactions, add meaningful business confirmation steps and server-side action checks.

`frame-ancestors` controls **who can embed this page**. It is not the same as `frame-src`, which restricts **where this page can embed content from**.

### 8.3. Which Layer Do Security Headers and TLS Belong To?

| Header / Mechanism | Primary Layer | Effect | What It Does Not Guarantee |
| --- | --- | --- | --- |
| `Content-Security-Policy` | Browser | Restricts script/resource sources; can restrict framing | Does not fix missing server output encoding |
| `X-Frame-Options` / CSP `frame-ancestors` | Browser | Mitigates iframe-based clickjacking | Does not replace CSRF or authorization checks |
| `X-Content-Type-Options: nosniff` | Browser | Reduces MIME-type misinterpretation | Does not validate uploaded files |
| `Cache-Control` | Browser/proxy | Limits caching of sensitive content | Does not encrypt transport |
| `Referrer-Policy` | Browser | Controls URL details sent in `Referer` | Does not replace token protection |
| HTTPS/TLS | Connection | Protects confidentiality/integrity, authenticates endpoint | Does not verify resource permissions |
| `Strict-Transport-Security` (HSTS) | Browser | Remembers HTTPS policy for future visits | Does not replace valid TLS deployment |

Spring Security typically adds several default security headers such as `X-Content-Type-Options`, cache control, `X-Frame-Options`, and HSTS on HTTPS responses; exact behavior depends on stack/version/configuration. **Inspect actual responses**, especially behind gateways, CDNs, or multiple security chains.

Do not add `includeSubDomains`/`preload` to HSTS unless HTTPS is verified across the entire affected scope. HSTS is recorded by browsers from valid HTTPS responses; sending HSTS over HTTP does not have that effect.

## 9. Scenario F — HTTP Firewall and Ambiguous URLs Can Undermine Authorization

An authorization rule like `/admin/**` assumes every component parses paths identically. In reality, gateways, containers, filters, matchers, and controllers may differ on:

- `//`, `;` in paths, and path parameters.
- Encoded slashes `%2F` or unusual encodings.
- Backslashes, dot segments, and differing URL normalization.
- Invalid/unusual HTTP methods.

If component A uses the path to **decide authorization** while component B uses a transformed path to **invoke a handler**, rules can potentially be bypassed.

In Servlet, `StrictHttpFirewall` helps reject many request forms deemed dangerous. In Reactive, `StrictServerWebExchangeFirewall` fills the equivalent role. However:

- An HTTP firewall **is not** authentication or business authorization.
- A firewall-rejected request often produces `400`; an authorization denial often produces `403` or a redirect/configured response. Do not hardcode every outcome to one status code because gateways or error handlers may alter it.
- If the app legitimately needs special characters/paths, relax only the necessary rule and test the full proxy → app chain.
- Always enforce authorization on **business objects**; do not rely solely on URL string matchers.

Flow illustration:

```mermaid
flowchart LR
    U["Unusual request path"] --> G["Gateway normalizes path"]
    G --> FW["HTTP firewall inspects"]
    FW --> M["Authorization matcher"]
    M --> H["Controller / handler"]
    H --> S["Service checks object permissions"]
    FW -. "Rejects unacceptable path" .-> D["4xx"]
```

## 10. Designing Protection Around the Authentication Model

Decisions on CSRF, CORS, cookies, and sessions must start from **how requests carry authentication credentials**.

| Model | Authentication | Authorization | CSRF | Protections to Watch |
| --- | --- | --- | --- | --- |
| **Web app with cookie/session login** | Session cookie attached | Route + method + object-level | **Keep for state-changing requests** | Session fixation, cookie attributes, CSP, HSTS, CORS if cross-origin frontend |
| **SPA using session cookie** | Cookie with browser `credentials` | Route + service/object | **Keep**, design CSRF token issuance/rotation | SameSite/same-site vs cross-site, CORS credentials, XSS, timeout/login/logout |
| **Bearer-only API** | `Authorization: Bearer ...` explicitly sent by client | Scope/authority + object-level | May exempt **once verified no auto-sent auth path exists** | Token validation, TLS, XSS if token handled in browser, rate limiting, CORS for browser clients |
| **Multi-tier gateway + backend** | Edge may authenticate; backend still needs trusted context | Policies at gateway and service/resource | Depends on how browser authenticates to edge | Trusted forwarded headers, route rewrites, identity header spoofing prevention, multi-hop testing |

### 10.1. Auto-Sent Cookies Differ from Bearer Tokens

With `fetch()` to an API using bearer tokens, the client explicitly sets the `Authorization` header. A form on an external site cannot guess a bearer token to attach that header. When an API **only** accepts header bearer tokens—with no session/cookie auth or other ambient credentials—the CSRF threat model is markedly different.

However, if the same API also accepts session cookies, browser HTTP Basic auth, or another auto-sent mechanism, you cannot conclude "we use JWT" and disable CSRF across all endpoints. **Evaluate based on actual authentication paths**, not technology labels.

### 10.2. CORS Depends on Frontend/API Topology

If frontend and API share the same origin, the browser needs no CORS for that flow. If they are cross-origin, define exact allowed origins and credentials policies. Authentication and object authorization remain mandatory regardless of CORS.

### 10.3. Defense in Depth for Sensitive Actions

Operations like changing email, transferring funds, or approving high-value orders should additionally have:

- Object-level authorization and current business-state checks.
- Replay detection, state-machine controls, and idempotency where appropriate.
- Audit trails recording who did what to which object and the outcome, without logging secrets.
- Step-up authentication/re-confirmation for high-risk actions per product requirements.
- Policy checks and state mutations running within a consistent transaction boundary to prevent **time-of-check vs time-of-use** races.

These layers complement HTTP security; they cannot be replaced by configuring an HTTP filter.

## 11. Illustrative Configuration: Servlet with Cookie/Session

Assume a Spring MVC app with a login page, same-origin frontend, and an order-approval endpoint requiring `ORDER_APPROVE`. The following example shows how to **keep all three layers**:

```java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class WebSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .csrf(Customizer.withDefaults())
            .cors(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; script-src 'self'; " +
                    "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
                )))
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET, "/health").permitAll()
                .requestMatchers("/login", "/assets/**", "/error").permitAll()
                .requestMatchers(HttpMethod.POST, "/api/orders/*/approve")
                    .hasAuthority("ORDER_APPROVE")
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults());

        return http.build();
    }
}
```

This example requires standard Spring Security/Spring Framework imports, assumes an authentication source (`UserDetailsService`/`AuthenticationProvider` or equivalent) is configured, and requires the frontend to submit CSRF tokens on form POSTs. It also **does not implement** order ownership checks; those must be added in the service layer.

**Analyzing the three layers in the example:**

1. `formLogin(...)` establishes session/cookie authentication; the app must configure an account source and appropriate session storage.
2. `authorizeHttpRequests(...)` gates routes by login state/authority; `.anyRequest().authenticated()` **does not** replace data-level permission policies.
3. `csrf(...)` retains protection on state-changing requests; `headers(...)` adds a custom CSP; `cors(...)` integrates CORS when a policy source is provided.

If a frontend at `https://app.example.com` calls an API at `https://api.example.com`, provide an explicit `CorsConfigurationSource` and compatible cookie/CSRF policies. Calling `cors(withDefaults())` alone does not define an allowlist for two origins.

Example CORS config allowing **a single origin** with cookie credentials when the real topology needs it:

```java
@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://app.example.com"));
    cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
    cors.setAllowedHeaders(List.of("Content-Type", "X-CSRF-TOKEN"));
    cors.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cors);
    return source;
}
```

In **Servlet**, import `org.springframework.web.cors.UrlBasedCorsConfigurationSource`. If the real API does not serve cross-origin callers, do not open CORS "just in case".

**Chain note:** if the application declares multiple `SecurityFilterChain` beans, make sure the approval endpoint routes through the chain with the right CSRF and authorization rules. Another chain with `csrf.disable()` and an overly broad matcher can silently bypass the policy above.

## 12. Illustrative Configuration: Reactive WebFlux with Bearer Token

Assume a WebFlux API that **accepts only bearer JWTs via the `Authorization` header**—no login cookies, no browser Basic auth, no sessions for authenticating API requests. Under that specific model, the API endpoint group can be exempted from CSRF checks. This decision **does not apply** if the WebFlux app uses browser login cookies.

```java
@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity
class ApiSecurityConfig {

    @Bean
    SecurityWebFilterChain apiSecurityWebFilterChain(ServerHttpSecurity http) {
        return http
            .securityContextRepository(
                NoOpServerSecurityContextRepository.getInstance())
            .csrf(csrf -> csrf.disable()) // Only for verified bearer-only APIs
            .cors(Customizer.withDefaults())
            .authorizeExchange(authorize -> authorize
                .pathMatchers(HttpMethod.GET, "/api/public/**").permitAll()
                .pathMatchers(HttpMethod.POST, "/api/orders/*/approve")
                    .hasAuthority("SCOPE_orders.approve")
                .anyExchange().authenticated())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
```

Explanation:

- The Spring Security Resource Server needs valid configuration to **verify JWTs** (e.g., issuer/JWK set URI and critical validations); this snippet does not supply signing keys or the complete JWT validation policy.
- Scope `orders.approve` maps to authority `SCOPE_orders.approve` under Spring Security's standard JWT mapping. If your system uses custom claims, configure the appropriate converter.
- `NoOpServerSecurityContextRepository` illustrates not persisting security context in `WebSession` for a token-only API. Audit the rest of the application in case another filter creates sessions/cookies.
- Disabling CSRF is **only justified** by the "bearer-only" assumption; never copy `csrf.disable()` into a cookie-based browser application.
- WebFlux uses `authorizeExchange` and `SecurityWebFilterChain`; do not use `HttpSecurity`, Servlet `Filter`, or `HttpSession` to solve Reactive-stack problems.
- `cors(withDefaults())` still requires a reactive CORS policy if cross-origin browser clients exist. In WebFlux, `UrlBasedCorsConfigurationSource` resides in `org.springframework.web.cors.reactive`; do not use the Servlet class of the same name.

For a **WebFlux app using form login/session**, keep CSRF enabled:

```java
@Bean
SecurityWebFilterChain browserSecurityWebFilterChain(
        ServerHttpSecurity http) {
    return http
        .csrf(Customizer.withDefaults())
        .authorizeExchange(exchange -> exchange
            .pathMatchers("/login", "/assets/**").permitAll()
            .anyExchange().authenticated())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

These are two **alternative models** for different architectures. If a real WebFlux application serves both browser endpoints and a bearer API, design chain matchers and ordering explicitly; do not drop both snippets into a project and expect them to coordinate automatically.

### 12.1. Configuration API Comparison to Remember

| Topic | Servlet | Reactive WebFlux |
| --- | --- | --- |
| Security chain | `SecurityFilterChain` / `HttpSecurity` | `SecurityWebFilterChain` / `ServerHttpSecurity` |
| Route authorization | `authorizeHttpRequests` | `authorizeExchange` |
| Method authorization | `@EnableMethodSecurity` | `@EnableReactiveMethodSecurity` |
| Security context | `SecurityContextHolder` and thread/request mechanisms | `ReactiveSecurityContextHolder` / Reactor context |
| Common default CSRF | `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| CORS classes | `org.springframework.web.cors.*` | `org.springframework.web.cors.reactive.*` |
| Firewall | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| HTTP testing | `MockMvc` + `spring-security-test` | `WebTestClient` + `spring-security-test` |

Specific Spring Security versions may adjust APIs or defaults; consult the documentation matching your active dependency version.

## 13. Test Matrix for the Relationship Between the Three Layers

Do not test only a single "happy path" with a logged-in user. A valuable test suite varies **each factor independently**: identity, permissions, HTTP context, and target resource.

### 13.1. Order-Approval Endpoint Scenario

Suppose order #42 is within `alice`'s approval scope and **not** within `bob`'s scope. Servlet app using cookies/sessions and CSRF.

| Test | Authentication | Authorization | CSRF / HTTP | Expected Business Outcome |
| --- | --- | --- | --- | --- |
| T1 | Unauthenticated | Not evaluated | Valid request | Cannot approve; typically login redirect/`401` |
| T2 | `bob` logged in | Missing authority | Valid CSRF | Denied, order unchanged |
| T3 | `bob` has general authority | **Outside order #42 scope** | Valid CSRF | Denied by object-level permission check |
| T4 | `alice` logged in | Authorized for order #42 | **POST without CSRF token** | Blocked by CSRF, no state change |
| T5 | `alice` logged in | Authorized for order #42 | Invalid/expired CSRF token | Blocked, no state change |
| T6 | `alice` logged in | Authorized for order #42 | Valid CSRF, valid URL/method | Approved if other business rules also allow |
| T7 | `alice` logged in | Authorized | Unusual path representation | Rejected by firewall/proxy per policy |
| T8 | `alice` logged in | Authorized | External site disallowed from reading via CORS | External script cannot read response; **do not assume server didn't process the request** |

For a bearer-only API, replace CSRF token tests with tests for **missing/expired/bad-signature/wrong-audience/wrong-issuer JWT**, missing scopes, and object permissions; also verify the endpoint does not accept cookies as a "shortcut".

### 13.2. Servlet: Simulating the Difference Between Authorization and CSRF

The example below uses `MockMvc` with `spring-security-test`. Ensure `MockMvc` is integrated with the Spring Security filter chain. Assume the endpoint exists and enforces the corresponding object-level policy.

```java
// Alice has the authority, but is missing the CSRF token:
// the request must stop before approval logic runs.
mvc.perform(post("/api/orders/42/approve")
        .with(user("alice").authorities(
            new SimpleGrantedAuthority("ORDER_APPROVE"))))
   .andExpect(status().isForbidden());

// Valid CSRF token: request can pass the CSRF layer.
// Final outcome depends on authorization and business logic.
mvc.perform(post("/api/orders/42/approve")
        .with(user("alice").authorities(
            new SimpleGrantedAuthority("ORDER_APPROVE")))
        .with(csrf()));

// Missing route permission: rejected even with a valid CSRF token.
mvc.perform(post("/api/orders/42/approve")
        .with(user("bob"))
        .with(csrf()))
   .andExpect(status().isForbidden());
```

`with(user(...))` creates a mock principal for testing and does not replace real login tests. `with(csrf())` supplies a valid CSRF token to test subsequent layers. Add tests confirming cross-tenant reads/writes fail and data remains unchanged after denied requests.

### 13.3. Reactive WebFlux: Bearer Authorization

With `WebTestClient` and `spring-security-test`:

```java
// Mocked scope authority only clears the route check;
// permission on the specific order is still decided by business logic.
webTestClient.mutateWith(mockJwt()
        .authorities(new SimpleGrantedAuthority("SCOPE_orders.approve")))
    .post()
    .uri("/api/orders/42/approve")
    .exchange();

// Missing approve scope: request is not permitted to invoke the endpoint.
webTestClient.mutateWith(mockJwt()
        .authorities(new SimpleGrantedAuthority("SCOPE_orders.read")))
    .post()
    .uri("/api/orders/42/approve")
    .exchange()
    .expectStatus().isForbidden();
```

`mockJwt()` is for **testing authorization rules** with a mocked JWT principal. It does not verify cryptographic signatures, issuers, or audiences in the real decoder; those require proper resource server integration tests.

If WebFlux uses cookies/sessions, tests must enable CSRF accordingly—for instance via reactive test support's `csrf()`. The goal of testing is always to prove each layer blocks the right errors while allowing valid requests through, not merely matching status codes.

### 13.4. Testing Browser, Proxy, and Response Headers

Use `curl` to inspect requests and responses:

```bash
curl -i -X OPTIONS https://api.example.com/api/orders/42 \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'

curl -I https://app.example.com/
```

Then verify with a real browser:

- Origins outside the allowlist cannot **read** responses.
- Cookies are transmitted according to `SameSite` and `Secure` policies.
- CSP blocks disallowed scripts/resources and reports violations.
- The page cannot be embedded in an iframe contrary to policy.
- HSTS is delivered over valid HTTPS for the deployed scope.
- Logout invalidates the session; users cannot continue accessing content with the old cookie.

**curl does not enforce CORS/CSP like a browser**. In addition, never use real tokens, cookies, or personal data in examples or shared logs.

## 14. Diagnosing Errors: Which Layer Rejected the Request?

A frontend failure can originate in different places; misidentifying the layer often leads to "fixing" the problem by disabling a working protection.

| Observation | First Layer to Investigate | Root-Cause Questions |
| --- | --- | --- |
| `400 Bad Request` on unusual URL | Parser/proxy/HTTP firewall | Are there `%2F`, `//`, `;`, or disallowed paths/methods? |
| `302` to login page | Form login authentication | Does the user have a session? Which chain matched the endpoint? |
| `401 Unauthorized` | Authentication/token validation | Is the token present, unexpired, with valid issuer/audience/signature? |
| `403 Forbidden` on cookie POST | CSRF **or** authorization | Is the CSRF token valid, and does the user have the right authority and object access? |
| `403` for user with right role | Object-level authorization / policy | Are tenant, owner, and business state checks enforced? |
| Browser reports CORS preflight error | CORS integration/proxy | Is auth blocking `OPTIONS`, or are allowed origin/method/header settings mismatched? |
| Script or iframe blocked | CSP/X-Frame-Options | Which directive was violated, and did the policy come from the server or CDN? |
| Cookie missing after cross-site redirect | Cookie policy/TLS/browser | Are SameSite, Secure, Domain, Path, and fetch credentials compatible? |
| No HSTS after deployment | TLS termination/response headers | Is the browser-facing response truly HTTPS, or is a gateway stripping headers? |
| `GET` "accidentally" mutates data | HTTP semantics and application design | Was a state-changing operation placed on a safe method? |

### Effective Investigation Workflow

1. **Capture minimal request details:** URL, method, scheme, origin, non-sensitive headers, auth mechanism, response status/headers, expected chain name. Redact tokens and session IDs.
2. **Distinguish browser from server:** test the same endpoint from both browser and an HTTP client; inspect preflight separately from the actual request when cross-origin.
3. **Trace chains and trust boundaries:** gateway, firewall, CSRF, authentication, route authorization, service authorization, response headers.
4. **Verify exact state:** whether the user is logged in, session state post-login/logout, CSRF/JWT tokens, and **object-level** permissions.
5. **Apply the smallest verifiable fix:** fix the origin allowlist, issue CSRF tokens properly, adjust matchers/authorities, or add object authorization—rather than turning off CSRF/CORS/firewall globally.
6. **Re-run attack and valid-flow tests:** confirm legitimate requests work while disallowed cases remain blocked.

When multiple security chains exist, log/observe **which chain handles the request**, especially across public routes and API routes with distinct auth mechanisms. Also watch for proxy path rewrites, overly trusting `Forwarded`/`X-Forwarded-*` headers, and HTTP/HTTPS confusion behind TLS termination.

## 15. Analysis Exercises: Choosing the Right Layer to Fix

Read each scenario and answer the three questions yourself: **who is identified, who is authorized, and which boundary is being exploited?**

### Scenario 1 — "Has MANAGER Role, Yet Orders Still Leak"

Endpoint `GET /api/orders/{id}` only configures `authenticated()`. A manager from department A changes the ID to view department B's order.

**Analysis:** authentication works, and route authorization may match what was configured, but **object-level authorization is missing**. Enforce tenant/department/owner checks in the service or data query scoped to the principal, and add cross-tenant tests.

### Scenario 2 — "POST Gets 403, Disabling CSRF Fixes It"

A user logs in with a cookie and calls `POST /profile/email` without a CSRF token. Disabling CSRF makes the POST succeed.

**Analysis:** the CSRF risk is real; integrate token issuance/submission and update the frontend instead of assuming 403 always means authorization. Once the token is valid, still validate permissions, inputs, and business state.

### Scenario 3 — "Set CORS Wildcard to Make Frontend Work"

The API uses cookie credentials, the frontend is on another origin, and a developer tries `Access-Control-Allow-Origin: *` with `Access-Control-Allow-Credentials: true`.

**Analysis:** browsers reject wildcard allow-origin on credentialed responses; loosening origins indiscriminately also increases data-exposure risk. Configure a specific origin allowlist, handle preflights before authentication can reject `OPTIONS`, and keep CSRF protection intact.

### Scenario 4 — "Logged-In Admin Still Suffers Unauthorized Actions"

An admin page has XSS in a "notes" field. Malicious script calls admin APIs using the active session.

**Analysis:** authentication/authorization may be correct for the admin, yet script executed inside a trusted origin. Fix output encoding/sanitization, design a CSP, apply least privilege, consider step-up confirmation for sensitive actions, and monitor changes. `HttpOnly` alone does not block XSS-originated requests.

### Scenario 5 — "Weird URL Bypasses Path Matcher"

The proxy and server handle encoded slashes differently; route authorization evaluates one representation while the controller executes another.

**Analysis:** inspect the HTTP firewall and end-to-end URL normalization; add regression tests for anomalous paths and enforce object-level authorization. Do not blindly relax the firewall to silence every `400`.

## 16. Defense Architecture Design Checklist

Use this checklist whenever adding new endpoints or changing the login model:

- [ ] Identify whether endpoints use cookies/sessions, bearer headers, or both; never decide based on the label "REST".
- [ ] Enforce both route policies **and** object/tenant permissions for sensitive data.
- [ ] Use proper HTTP methods for state-changing operations; maintain CSRF protection for auto-sent credentials.
- [ ] Grant cross-origin read access via CORS only to valid frontends; process preflights before authentication can block them.
- [ ] Configure appropriate cookie attributes; test login, session rotation, timeout, and logout.
- [ ] Verify CSP, frame policy, MIME/cache headers, and HSTS on actual responses behind the gateway.
- [ ] Ensure HTTP firewall and URL matchers align with proxy/controller behavior; test unusual URL forms.
- [ ] Keep Servlet/WebFlux chain matchers and ordering explicit so endpoints cannot fall into a less-protected chain.
- [ ] Include at least one negative test per layer: unauthenticated, missing authority, wrong object permission, missing/invalid CSRF or invalid JWT, untrusted CORS origin, plus header/browser checks.
- [ ] Keep audit logs useful without leaking passwords, session cookies, bearer tokens, or CSRF tokens.

## 17. Core Relationships to Remember

| Statement | True/False | Reason |
| --- | --- | --- |
| "Authenticated means able to view every resource." | **False** | Route, method, and object-level authorization are still required |
| "Having the right role means the request cannot be CSRF." | **False** | The browser can automatically send cookies of an authorized user |
| "CORS is an endpoint authorization mechanism." | **False** | CORS is a browser policy governing cross-origin response reads |
| "CSP can reduce XSS impact." | **True** | Yet you must still encode/sanitize and follow least privilege |
| "HttpOnly prevents JavaScript from reading cookies." | **True** | It does not stop in-origin scripts from making requests with cookies |
| "An HTTP firewall replaces object permissions." | **False** | The firewall inspects request structure, not who owns an order |
| "A verified bearer-only API can have a different CSRF policy than a cookie app." | **True** | It depends on whether credentials are auto-sent |
| "A 403 status definitely means a missing role." | **False** | It can be caused by CSRF or another authorization policy |

Whenever you are unsure which filter to adjust, take **one concrete request**, identify the principal and authentication mechanism, identify the action/resource permissions, and then identify the HTTP/browser boundary being exploited. Thinking through these three questions helps select the right defense layer in both Servlet and WebFlux.

## 18. Reference Documentation for Version Cross-Checking

- [Spring Security — Servlet authentication architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
- [Spring Security — Authorize HTTP requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — Method security (Servlet)](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security — Reactive authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html)
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — WebFlux CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html)
- [Spring Security — WebFlux CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html)
- [Spring Security — Servlet security HTTP response headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security — Reactive security HTTP response headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [Spring Security — Servlet HTTP firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security — Reactive HTTP firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html)
- [Spring Security — Servlet session management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — Spring MVC test / MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — Reactive testing with WebTestClient](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)

**Target learning outcome:** given a web attack scenario, learners must be able to identify the **identity**, the **action/resource permissions**, the **HTTP/browser threat**, the **corresponding Spring Security layer**, and **a concrete test** proving that the system blocks unauthorized behavior while still serving valid requests.

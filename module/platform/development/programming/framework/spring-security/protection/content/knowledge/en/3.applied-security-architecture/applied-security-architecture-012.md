# Boundaries Between Security Filters and Controllers, Services, and Proxies

> **Chapter:** Applied Security Architecture  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defenses in Spring Security, from CSRF, CORS, security headers, Content Security Policy (CSP), and HSTS to HTTP firewall and session protection; implemented on Servlet and Reactive WebFlux, with web attack testing and deployment conflict diagnostics.  
> **Core question:** If a reverse proxy already authenticated the user, what must the backend still check? Does a Spring Security filter letting `GET /api/orders/42` pass mean the user is allowed to view order #42? When the browser reports CORS, an API returns 403, or a response lacks HSTS, which layer should you fix?

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Diagram and explain the path from browser/API client through CDN, reverse proxy, gateway, HTTP server, Spring Security chain, controller, and service/repository.
2. Distinguish **HTTP-edge protections** (security filters, CORS, CSRF, headers, sessions) from **business authorization** (order ownership, tenant, resource state).
3. State precisely what should and should not be delegated to reverse proxies/gateways, Spring Security, controllers, services, databases, and frontends.
4. Distinguish chain-level `securityMatcher`, HTTP authorization `requestMatchers`/`pathMatchers`, and `@PreAuthorize`/business checks in the service layer.
5. Design two credential models: stateless Bearer JWT APIs and cookie-session form-login browsers with CSRF.
6. Handle trust boundaries for `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, `X-User`, or tenant headers; never treat client-asserted values as verified identity.
7. Apply `@EnableMethodSecurity` or `@EnableReactiveMethodSecurity`, owner/tenant-scoped queries, and avoid IDOR/BOLA, proxy self-invocation, and async `SecurityContext` loss.
8. Diagnose HTTP 400/401/403/404/302, CORS failures, CSRF failures, and missing security headers caused by gateways or filters responding early.
9. Write MockMvc, WebTestClient, and through-proxy integration tests verifying that **each security boundary** blocks its intended attack class.
10. Avoid confusing Servlet `Filter` with Reactive `WebFilter` and thread-bound context with Reactor Context.

## 2. An HTTP Request Crosses Multiple Trust Boundaries

For example, a browser/SPA calls:

```http
GET /shop/api/orders/42 HTTP/1.1
Host: app.example.com
Origin: https://client.example.com
Authorization: Bearer <access-token>
```

Assume the gateway receives `/shop/api/**` and strips `/shop` before forwarding to the Spring Boot backend at `/api/**`. The application must validate the JWT, check `orders.read` scope, and verify order 42 belongs to the authenticated principal/tenant.

```mermaid
flowchart TD
    A["Browser / mobile / API client"] --> B["CDN / WAF / reverse proxy / TLS"]
    B --> C["Gateway routing, rewrite, edge policy"]
    C --> D["Servlet FilterChainProxy or Reactive WebFilterChainProxy"]
    D --> E["Firewall, CORS, CSRF, authentication, headers, HTTP authorization"]
    E --> F["DispatcherServlet / WebFlux DispatcherHandler"]
    F --> G["Controller: bind + validate input, invoke use case"]
    G --> H["Service: ownership, tenant, state, business permission"]
    H --> I["Repository / database: owner/tenant-scoped query, transaction"]
    I --> H
    H --> G
    G --> E
    E --> B
    B --> A
```

Not every app has every box: some have no CDN/gateway, some are Servlet-only or WebFlux-only, and some checks are consolidated. Yet **every layer retains a distinct type of responsibility**.

### 2.1. Distinguishing Three Security Questions

- **Is the request valid HTTP from an acceptable source?** Gateways, HTTP parsers, firewalls, and CORS answer different parts of this question.
- **Who is the client, and may they call this endpoint group?** Spring Security authentication/HTTP authorization and session/token policies.
- **Is this client permitted to access *this specific resource* or perform this specific action?** Service/domain authorization and principal/tenant-scoped data queries, optionally reinforced with method security.

A valid user holding `SCOPE_orders.read` may still **be forbidden from viewing someone else's order**. A 200 response from a controller does not prove all three questions were checked properly.

## 3. Layer-by-Layer Responsibility Matrix

| Layer | Appropriate responsibilities | Must NOT substitute for |
|---|---|---|
| **Browser/frontend** | Submit CSRF tokens when needed, manage UX flows, avoid unsafe rendering, comply with CSP | Not an access-control authority; clients can modify anything client-side |
| **CDN / reverse proxy** | TLS termination, host routing, rate limits/WAF, trusted header forwarding, edge HSTS, static caching | Does not determine per-order ownership without matching backend policy/authz |
| **API gateway** | Routing, path rewrites, quotas, coarse-grained auth when designed, stripping spoofed identity headers | Does not replace service object-level authorization or HTTP protections if backend is directly reachable |
| **Servlet / WebFlux HTTP server** | Parse requests, enforce protocol limits, dispatch requests | Does not know which tenant owns order 42 |
| **Spring Security HTTP chain** | Chain selection, authentication, session/security context, CORS, CSRF, HTTP authorization, headers | Does not inherently know data-level ownership or business workflows |
| **Controller / router** | Bind/validate inputs, map HTTP to use cases, DTOs/statuses | Should not be the sole ownership check if services have other callers |
| **Service / domain** | Subject/tenant/resource permissions, state transitions, transactions, invariants, business audits | Does not emit CSP/HSTS or handle browser preflights itself |
| **Repository / database** | Owner/tenant-scoped queries, transactions, constraints, row-level policies if used | Does not replace edge identity verification when clients send credentials |
| **Observability / incident response** | Correlation IDs, chain/request diagnostics, metrics, safe auditing | Logging errors never fixes broken authorization |

**"Defense in depth" does not mean duplicating the exact same logic in every layer.** Separate duties clearly: filters know HTTP credentials, services know data/operations, databases enforce integrity, and proxies handle connections, routing, and edge policies.

## 4. First Boundary: Reverse Proxies Do Not Own Every Decision

A reverse proxy typically receives a public URL and forwards a backend URL:

```text
Browser: https://app.example.com/shop/api/orders/42
                 ↓ TLS + routing + prefix rewrite
Gateway: http://orders-service:8080/api/orders/42
                 ↓
Backend: Spring Security /api/** chain
```

What Spring Security sees depends on **the request arriving at the backend**, not necessarily the URL typed in the browser. Configuring `securityMatcher("/shop/api/**")` on the backend when the gateway already stripped `/shop` causes API requests to fall into the browser fallback and get 302 form login or CSRF 403 instead of Bearer 401.

### 4.1. TLS Termination and HSTS

A gateway may terminate HTTPS while forwarding plain HTTP internally to the backend. In that topology:

- Browsers require HSTS on **the final HTTPS response**; it can be configured at the gateway.
- Spring Security can add HSTS on the backend when the request is recognized as secure via a trusted forwarded scheme.
- Browsers honor HSTS only over valid HTTPS. An HSTS header from an internal HTTP backend does not magically turn public HTTP into HTTPS.
- Audit all host subdomains before enabling `includeSubDomains`.

Never set conflicting HSTS policies at both proxy and backend and guess which one the browser sees. Designate **one header owner** and verify the final response at the public origin.

### 4.2. Trusted Forwarded Headers

Gateways may forward metadata such as:

```http
Forwarded: for=203.0.113.10;proto=https;host=app.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: app.example.com
X-Forwarded-For: 203.0.113.10
```

These values are trustworthy only when **the backend accepts them strictly from configured trusted proxies** and the proxy strips or overwrites client-supplied copies.

If a backend blindly accepts `X-Forwarded-Proto: https` directly from an attacker to decide secure cookies, redirects, or HSTS, the trust boundary breaks.

Spring Boot's `server.forward-headers-strategy=framework` is an option in supported versions, yet **never enable it without verifying trusted topology and ingress sanitization**. Depending on server/proxy, forwarded headers may be handled natively by the server rather than a framework filter; check your Boot version's documentation.

### 4.3. Host-Header, Origin, and Cache Poisoning

Spoofed `Host` or `X-Forwarded-Host` headers can corrupt redirect URLs, absolute links, email links, cache keys, or origin checks if trusted blindly.

Keep distinct:

- **Host validation:** which public domains the server accepts.
- **CORS:** which origins browser JavaScript may call/read APIs from.
- **CSRF:** whether unsafe requests using browser auto-credentials carry valid tokens.
- **Authentication:** whether tokens/sessions are valid.
- **Ownership:** whether the subject is authorized for the requested resource.

Never substitute simple `Origin`/`Host` string comparisons for authentication or CSRF.

## 5. Gateway Authentication and Identity Headers: Who Is Trusted?

Some architectures authenticate tokens at the gateway and pass verified identity to backends via headers. This can be sound only with **an explicit trust contract**, for example:

- Backends are unreachable directly from the internet and accept traffic exclusively from the gateway over a restricted network.
- The gateway **strips all client-supplied identity headers** and regenerates them from verified authentication.
- The gateway → backend channel enforces authentication/integrity, such as mTLS or service identity.
- The backend verifies the source and/or authenticity of identity assertions rather than blindly trusting `X-User`.
- Services still perform object/resource-level authorization.

### 5.1. A Dangerous Configuration

```http
GET /api/admin/report HTTP/1.1
X-User: admin
X-Role: ADMIN
X-Tenant-Id: tenant-victim
```

If a backend custom filter promotes those headers into an authenticated principal without verifying source, signature, or channel, attackers can impersonate admins. **Never pick a privileged chain just because a client sent `X-Internal-Request: true`.**

Backends validating Bearer JWTs directly usually maintain a cleaner authentication boundary. When trusting a gateway, explicitly document and test gateway bypasses, spoofed headers, direct backend access, and token/claim mapping.

### 5.2. "Gateway Returned 200" Does Not Replace Domain Authorization

A gateway may verify a JWT and see `SCOPE_orders.read`. Yet the gateway usually does not know whether order 42 belongs to `tenant-a` or `tenant-b`, or whether the user may read its current state. That belongs to the service/domain layer, optionally backed by database row-level security.

**Inputs like a tenant ID in a path or header are selectors, not proof of permission.** Match the verified identity's subject/tenant memberships against the resource in the database.

## 6. Servlet Filter Chain: Spring Security's Scope

On the Servlet stack, `DelegatingFilterProxy` hands requests to `FilterChainProxy`. The proxy applies `HttpFirewall` and configured `SecurityFilterChain` instances, selecting the first matching chain.

```mermaid
flowchart TD
    R["Servlet HTTP request"] --> DP["DelegatingFilterProxy / FilterChainProxy"]
    DP --> FW{"Accepted by HttpFirewall?"}
    FW -- "No" --> FWR["Request rejection (usually 400, per handler)"]
    FW -- "Yes" --> CH{"Which SecurityFilterChain matches?"}
    CH -- "No chain" --> NONE["No chain security filters protecting request"]
    CH -- "Chain found" --> SF["CORS, CSRF, authentication, headers, ..."]
    SF --> AUTHZ{"HTTP authorization?"}
    AUTHZ -- "Permitted" --> MVC["DispatcherServlet / controller"]
    AUTHZ -- "Denied" --> ERR["Entry point / access denied"]
```

In practice, security context, exception translation, authentication filters, HTTP header writers, and custom filters are ordered by the framework. The diagram highlights major decision points rather than claiming the exact run order of every filter.

### 6.1. Chain Matchers Are Not Authorization Rules

Two distinct APIs:

```java
http.securityMatcher("/api/**")
    .authorizeHttpRequests(auth -> auth
        .requestMatchers(HttpMethod.GET, "/api/catalog/**")
            .permitAll()
        .requestMatchers(HttpMethod.GET, "/api/orders/**")
            .hasAuthority("SCOPE_orders.read")
        .anyRequest().denyAll());
```

- `securityMatcher` scopes **the entire chain** to `/api/**`.
- `requestMatchers` makes **HTTP authorization decisions** inside the selected chain.
- `GET /account` never enters the API chain despite `anyRequest().denyAll()` inside that chain.
- Without a fallback chain, non-API requests may lack Spring Security HTTP protection.
- `permitAll()` on public catalog keeps the API chain's active filters; it does not mean skipping validation for malformed tokens.

### 6.2. Do Not Use `web.ignoring` for URLs That Simply Need Public Access

For `/assets/**` and `/login`, normally route requests through the browser security chain with `permitAll()`. Servlet `web.ignoring()` or having no matching chain skips the chain's security filters, including header writers, CORS, and CSRF if configured in that chain.

Other layers like CDNs, proxies, or global filters may still run, and ignoring does not bypass every aspect of `FilterChainProxy`'s HTTP firewall in all registrations—yet **none of those can be treated as automatic replacements for Spring Security**.

### 6.3. HTTP Firewall Does Not Check Business Ownership

`StrictHttpFirewall` can reject unnormalized URLs, suspicious encoded slashes/semicolons, or disallowed methods depending on version/config, limiting path-interpretation mismatches between matchers and routers.

Yet a completely well-formed request:

```http
GET /api/orders/42 HTTP/1.1
Authorization: Bearer <valid-jwt>
```

can still read another user's order if the service runs `findById(42)` without an ownership check. HTTP firewalls and JWTs **do not stop IDOR/BOLA**.

## 7. Reactive WebFlux: Similar Goals, Different Mechanisms

WebFlux uses `WebFilterChainProxy`, `SecurityWebFilterChain`, `ServerHttpSecurity`, `ServerWebExchangeMatcher`, and `ReactiveSecurityContextHolder`. Never bring `HttpServletRequest`, Servlet `Filter`, or thread-bound `SecurityContextHolder` into reactive pipelines by default.

| Task | Servlet | Reactive WebFlux |
|---|---|---|
| HTTP exchange | `HttpServletRequest/Response` | `ServerWebExchange` |
| Security pipeline | `FilterChainProxy` and `SecurityFilterChain` | `WebFilterChainProxy` and `SecurityWebFilterChain` |
| Configuration | `HttpSecurity` | `ServerHttpSecurity` |
| Matcher | `RequestMatcher` | `ServerWebExchangeMatcher` |
| HTTP authorization | `authorizeHttpRequests` | `authorizeExchange` |
| Identity context | `SecurityContextHolder` per Servlet strategy | `ReactiveSecurityContextHolder` in Reactor Context |
| Session | `HttpSession` | `WebSession` |
| Security headers | `HeaderWriterFilter` | `HttpHeaderWriterWebFilter` |
| CSRF | `CsrfFilter` | `CsrfWebFilter` |
| CORS | Servlet `CorsFilter` | Reactive `CorsWebFilter` |

An asynchronously processed `Mono`/`Flux` is not a Servlet `ASYNC` dispatch. In WebFlux, errors can be handled by `WebExceptionHandler`/reactive pipelines without generating Servlet `ERROR` dispatches.

### 7.1. Reactive Filters Must Be Non-Blocking

A `WebFilter` must not call `.block()` to query a repository or call `.subscribe()` on its own before continuing the chain. Doing so breaks reactive context, causes deadlocks/latency, and can commit the response before checks finish.

Resource-level business authorization normally belongs in services/repositories using R2DBC or reactive publishers; put logic in security filters only when it is genuinely an HTTP-scoped policy using standard reactive APIs.

## 8. What Is the Controller Responsible For?

The controller is the adapter between HTTP and use cases. Appropriate duties:

- Bind `@PathVariable`, `@RequestParam`, and JSON bodies into constrained types.
- Validate structural constraints such as required fields, lengths, formats, ranges, and mass-assignment protection.
- Obtain the authenticated principal from Spring Security for the active stack; **never** read identity from client-supplied query params or headers.
- Delegate to services and map business outcomes to HTTP statuses/DTOs.
- Never serialize internal entities exposing passwords, secrets, or private fields into JSON responses.
- Enforce body-size/content-type limits via HTTP server/app config; validate and protect file uploads inside the use case.

Responsibilities that must NOT live solely in controllers:

- Resource ownership checks across all entry points to a use case.
- Tenant isolation when services are also invoked by other HTTP controllers, event consumers, scheduled jobs, or CLIs.
- Concurrency/transaction safety and business invariants.
- CSRF/CORS/security headers: these policies belong in HTTP filters/edge layers, not scattered across controllers.

### 8.1. Validation Does Not Replace Authorization

Consider a controller:

```java
@GetMapping("/api/orders/{id}")
OrderDto get(@PathVariable String id) {
    return orderService.findById(id);
}
```

Even when `id` passes format validation, a user can still supply someone else's ID. You need service authorization or owner/tenant-scoped queries. Checking ID length is input validation, **not** proof the user may read that object.

### 8.2. Valid HTTP Authorization Is Still Insufficient

An API chain requires `SCOPE_orders.read` for `GET /api/orders/**`. If both user A and user B hold that scope, the filter lets **both** reach the controller. If `OrderService` queries strictly by ID, user A can read user B's order—Broken Object Level Authorization / IDOR.

**Principle:** Authentication proves who the principal is; URL authority proves permission for the operation class; service/domain logic must verify permission for the **specific object**.

## 9. Services Own Business Authorization Rules

A service enforces conditions filters cannot see:

- Is the user the owner, a project member, or a shared collaborator?
- Which tenant does the principal belong to, and may they access orders in that tenant?
- Is the order in a state permitting cancellation or edits?
- Was permission revoked or expired mid-flight?
- Does the operation require maker/checker, approval, or multi-step workflows?
- Should returned fields differ by role or tenant?

Two supporting layers:

1. **Spring Method Security** with `@PreAuthorize`, `@PostAuthorize`, or custom authorization managers checking principal/authorities/conditions at method boundaries.
2. **Business authorization and query constraints in services/repositories**, typically most critical for object-level rules and transactions.

### 9.1. Do Not Design Services for Only One HTTP Controller

A service may later be invoked by jobs, event consumers, GraphQL, gRPC, or new REST handlers. If ownership checks live only in REST controller A, entry point B bypasses them.

Place resource authorization in services/repositories or domain policies covering every entry point. When using method security, watch out for bean proxies and internal self-invocation bypassing interceptors; never treat annotations as an absolute barrier without understanding proxy invocation.

### 9.2. Scoped Queries Reduce Data Leakage

Instead of:

```java
OrderRecord order = repository.findById(orderId).orElseThrow();
if (!order.getOwnerSubject().equals(currentSubject)) {
    throw new AccessDeniedException("Not owner");
}
```

scope the query directly:

```java
OrderRecord order = repository
    .findByIdAndOwnerSubject(orderId, currentSubject)
    .orElseThrow(() ->
        new ResponseStatusException(HttpStatus.NOT_FOUND));
```

Querying by owner **avoids loading out-of-scope records** into the service and can return 404 to avoid confirming existence of unauthorized resources. Whether to return 404 or 403 is an API/threat-model choice—keep it consistent and prevent leaks through timing, search/list endpoints, or other APIs.

In multi-tenant systems, filter queries by both tenant and principal/membership per model, not just an owner string. If the owner subject comes from a JWT string, map it reliably to trusted domain principals and tenants.

## 10. SecurityContext Is the Source of Identity, Not Arbitrary Client Input

In Servlet, controllers can accept Spring Security's verified `Authentication`:

```java
@GetMapping("/api/orders/{orderId}")
OrderDto get(
        @PathVariable String orderId,
        Authentication authentication) {

    return orderService.readOwned(orderId,
        authentication.getName());
}
```

With the default JWT resource server, `Authentication.getName()` typically maps to the JWT subject, though custom principal/name converters can change it. Services must use **a stable identifier mapped accurately to the database**, never a display name or client-supplied header.

Never do this:

```java
// UNSAFE: client chooses which owner to read.
@GetMapping("/api/orders/{id}")
OrderDto get(
        @PathVariable String id,
        @RequestHeader("X-User-Id") String owner) {
    return orderService.readOwned(id, owner);
}
```

An attacker can send another owner's ID. Even if a gateway injects a user header, the backend may trust it only when the gateway boundary is locked down and headers are verified per design; reading Spring Security's principal is far clearer in JWT setups.

### 10.1. Passing Identity into Services vs. Reading Global Context

Passing the subject from verified `Authentication` into services makes dependencies easy to test, yet methods accepting a subject parameter **must prevent callers from passing arbitrary subjects**—for instance via method security comparing the parameter to the authenticated principal alongside scoped queries or centralized authorization.

Reading `SecurityContextHolder` directly inside a Servlet service reduces parameters yet increases coupling to HTTP/security context and demands care around background tasks and thread propagation. On WebFlux, never replace it with ThreadLocal lookups in reactive services; use Reactor Context or pass verified identity.

## 11. Spring Method Security: Adds a Boundary, Never Replaces Service Logic

On Spring Security Servlet, enable method security:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {
}
```

When a service bean is invoked through its Spring AOP proxy, `@PreAuthorize` checks authorities and principal before executing the method:

```java
@Service
public class OrderService {

    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.read') " +
        "and authentication.name == #ownerSubject")
    public OrderDto readOwned(
            String orderId,
            @P("ownerSubject") String ownerSubject) {

        OrderRecord record = repository
            .findByIdAndOwnerSubject(orderId, ownerSubject)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));

        return OrderDto.from(record);
    }
}
```

Typical imports:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.stereotype.Service;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
```

`OrderRepository`, `OrderRecord`, and `OrderDto` are domain fixtures to implement yourself. This assumes `ownerSubject` came from `Authentication.getName()` in the controller, **not** from request headers/params. `@P("ownerSubject")` ensures SpEL resolves parameter names reliably even without compiler parameter-name metadata; newer builds/versions may support parameter names automatically.

**Two independent permission checks:**

- `@PreAuthorize` requires `SCOPE_orders.read` and that the supplied subject matches the active principal.
- The repository returns records owned only by that subject. Even if an HTTP URL rule is too broad, the service still enforces object-level bounds.

### 11.1. Proxy Self-Invocation and Background Entry Points

Spring AOP method security intercepts calls **passing through the Spring-managed proxy**. If another method in the same class calls `this.readOwned(...)`, that internal call bypasses the interceptor and **method security annotations may not execute**.

Therefore:

- Never build a protected service relying solely on annotations while letting sibling methods in the same class call it directly.
- Keep owner/tenant predicates inside queries/use cases as shown, not only in annotations.
- Invoke services through Spring beans/proxies in service tests rather than `new OrderService(...)` and assuming annotations protected it.
- Background jobs using a service principal need explicit authorization policies and proper context, never forged user identities or abused system/admin roles.

### 11.2. Transactions, Race Conditions, and Mutations

When updating an order, checking ownership on a read and then updating solely by ID creates a TOCTOU race if owner/tenant/status changes in between. Depending on your DB, use transactions, optimistic locking, or conditional updates:

```sql
UPDATE orders
SET status = :nextStatus
WHERE id = :orderId
  AND owner_subject = :currentSubject
  AND status = :expectedStatus
```

Check the updated row count and handle conflicts/denials consistently. Tenant-aware schemas must add the tenant predicate too. Method annotations do not guarantee data atomicity or isolation.

## 12. HTTP Filters vs. Controllers/Services: Where Errors Are Handled

A similar status code can originate in several layers:

| Symptom | Possible source | Appropriate handler |
|---|---|---|
| `400` abnormally encoded path | Gateway/HTTP parser/`HttpFirewall` | Request rejection handler or server/proxy |
| `401` missing/invalid Bearer | Authentication filter / entry point | `AuthenticationEntryPoint`, reactive counterpart |
| `403` missing CSRF | `CsrfFilter` / `CsrfWebFilter` | CSRF failure handling in security pipeline |
| `403` principal lacks role/scope | Authorization filter/method security | `AccessDeniedHandler` or matching handler |
| `404` out-of-scope order | Service/domain owner query | Business response mapping/handler |
| `400/422` invalid JSON | Controller validation | `@ControllerAdvice`/WebFlux exception handling |
| `503/429` from gateway | Edge/gateway | Gateway error policy and headers |
| `5xx` from DB/service | Handler/service exception | Error mapping without leaking stack traces |

Servlet `ExceptionTranslationFilter` translates downstream authentication/access-denied exceptions in the filter pipeline into HTTP responses; yet **it is not a catch-all** for pre-chain HTTP firewall rejections or errors handled directly by the CSRF filter. `@ControllerAdvice` is likewise not a catch-all for security filter rejections ahead of `DispatcherServlet`.

On WebFlux, `ExceptionTranslationWebFilter`, `ServerAuthenticationEntryPoint`, `ServerAccessDeniedHandler`, and `WebExceptionHandler` play the corresponding reactive roles; never wire a Servlet `AccessDeniedHandler` into `ServerHttpSecurity`.

### 12.1. Do Not Convert Every Error to 200

An API can expose a consistent JSON error envelope while preserving accurate HTTP status codes:

```json
{
  "code": "ORDER_NOT_FOUND",
  "message": "Order not found",
  "requestId": "example-correlation-id"
}
```

Never return `HTTP 200` with `{"success":false}` for all errors: browsers, clients, caches, metrics, gateways, and security monitors rely on standard HTTP semantics. Error bodies must never leak JWTs, cookies, CSRF tokens, filesystem paths, stack traces, or internal role names.

### 12.2. Committed Responses and Security Headers

Security header writers can attach headers while a response traverses the chain **before commit**. A gateway emitting 403 ahead of the backend, a Servlet container rejecting a URL before the chain, or a streaming handler flushing the body leaves downstream filters unable to modify already-sent headers.

Always identify the **response owner** and **commit point**, especially for 401/403, redirects, CORS errors, and HTML error pages.

## 13. Servlet Configuration: Two Security Chains in Their Right Roles

Assume a Spring MVC app with these URL groups:

- `GET /api/catalog/**`: public, no JWT required.
- `GET /api/orders/{id}`: JWT with `SCOPE_orders.read`; service must also verify owner/tenant.
- `POST /api/orders`: JWT with `SCOPE_orders.write`.
- `/account/**`: browser session/form login; unsafe methods require CSRF.
- `/admin/**`: role ADMIN; service still verifies business invariants.
- `/login` and `/assets/**`: anonymous permitted while traversing the security chain.
- Other non-API requests: browser fallback requiring authentication.

Example using Spring Security Servlet DSL with `HttpSecurity`, `authorizeHttpRequests`, and OAuth2 Resource Server:

```java
package example.security;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebSecurity
@EnableMethodSecurity
public class ServletBoundarySecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain bearerApi(HttpSecurity http)
            throws Exception {

        return http
            // Only paths backend receives AFTER gateway rewrite.
            .securityMatcher("/api/**")
            .cors(cors -> cors.configurationSource(apiCors()))
            // Only when API authenticates strictly via Bearer headers;
            // not using auto-sent browser cookies/sessions.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/catalog/**")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                // Undeclared API methods/paths must be denied.
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browser(HttpSecurity http)
            throws Exception {

        return http
            // Fallback; no securityMatcher set.
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**")
                    .permitAll()
                .requestMatchers("/admin/**")
                    .hasRole("ADMIN")
                .anyRequest().authenticated())
            .csrf(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; script-src 'self'; " +
                    "object-src 'none'; base-uri 'self'; " +
                    "frame-ancestors 'none'")))
            .build();
    }

    @Bean
    CorsConfigurationSource apiCors() {
        CorsConfiguration policy = new CorsConfiguration();
        policy.setAllowedOrigins(
            List.of("https://client.example.com"));
        policy.setAllowedMethods(
            List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        policy.setAllowedHeaders(
            List.of("Authorization", "Content-Type"));
        policy.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", policy);
        return source;
    }
}
```

### 13.1. Why Two Chains?

The two URL groups **differ in authentication credentials and CSRF/session policies**, justifying separate chains. When APIs differ only by role while sharing JWTs, one API chain with multiple authorization rules usually suffices.

**Keep distinct:**

- The API chain selects `/api/**`.
- `GET /api/orders/**` checks only the **operation-group** scope.
- Service `readOwned(...)` still enforces object-level access.
- The browser fallback must never precede the API chain, or APIs could get 302 login redirects or CSRF 403.
- The API's `CorsFilter` must handle OPTIONS preflights before authentication; the chain matcher covers the path **without restricting to POST**.

### 13.2. Why `anyRequest().denyAll()` on the API?

Uninventoried methods/paths are never implicitly authorized. If a controller later adds `DELETE /api/orders/{id}`, an explicit `orders.delete` rule must be declared before opening the endpoint.

Strict as `denyAll` is, it applies only inside the API chain. Non-matching URLs still need a fallback. Likewise, earlier filters inside the chain (CORS, authentication, or CSRF if enabled) can terminate a request before `denyAll` is reached.

### 13.3. Prerequisites to Run the Code

Requires Spring Security, OAuth2 Resource Server/JWT dependencies, `JwtDecoder`/issuer config, an authorities converter if claims deviate from convention, a browser user store, and controllers. Check token `audience` if your service requires audience binding; validating signature and issuer **does not automatically prove a token was intended for this specific API** in every design.

This sample **does not generate** users, JWTs, databases, or HTML forms. Real apps should add session fixation policy, `Secure`/`HttpOnly`/`SameSite` cookies, frontend-tailored CSP, edge HTTPS HSTS checks, and SPA cookie CSRF repositories/handlers if applicable.

## 14. A Servlet Controller and Service with Clear Permission Boundaries

The controller extracts only the verified identity from Spring Security and delegates to the use case; the service enforces principal permissions and owner-scoped queries:

```java
@RestController
public class ServletOrderController {

    private final OrderService service;

    public ServletOrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/api/orders/{orderId}")
    public OrderDto getOwned(
            @PathVariable String orderId,
            Authentication authentication) {

        // authentication is provided by Spring Security;
        // do not use client-supplied X-User-Id.
        return service.readOwned(orderId, authentication.getName());
    }
}
```

Imports:

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
```

Paired with `OrderService` from section 11, two constraints reinforce each other:

- Method security forbids calling `readOwned(id, otherSubject)` unless `otherSubject` matches `authentication.name`.
- Repository queries fetch records strictly `WHERE id = id AND owner_subject = principalSubject`.

**If method security annotations are removed:** owner-scoped queries still stop a subject from reading someone else's record, yet any service taking a subject parameter must still ensure only trusted callers supply verified identity. If owner filtering in the repository is removed: roles/scopes alone cannot stop IDOR if a subject is misresolved or a code path bypasses method security.

### 14.1. Where Validation Belongs

Controllers can validate ID format, JSON schemas, status enums, and size limits. Services validate business state and permissions. Databases enforce constraints and transactions.

If a user submits a syntactically valid `orderId` they do not own, that is not a 400 format error; it is **permission denial or not-found within the user's scope**. Return 404/403 per contract and avoid confirming out-of-scope object existence unnecessarily.

### 14.2. "Hiding" an Endpoint in the Frontend Does Not Secure Data

Even if an SPA hides the "View order" button for other users, attackers can still send direct HTTP GETs or alter path parameters. Backends must check permissions regardless of what buttons or routes the UI exposes.

Similarly, CORS only stops browser JavaScript from reading cross-origin responses; it never blocks `curl`, mobile apps, or backend clients from calling a public URL. Never rely on CORS to protect order 42.

## 15. Boundaries of CORS, CSRF, CSP, and HSTS: Pick the Right "Owner"

All of these provide HTTP/browser protection, yet serve different goals:

| Layer | Security question | Where to configure |
|---|---|---|
| **CORS** | May this browser origin call/read cross-origin APIs with these methods/headers? | Gateway or Spring Security CORS, with one clear owner |
| **CSRF** | Do unsafe requests using browser auto-credentials carry an anti-forgery token? | Spring Security CSRF per chain/threat model, integrated with frontend |
| **Authentication** | Are credentials valid; who is the principal? | Spring Security or gateway + trusted identity contract |
| **HTTP authorization** | May the principal call this route/method group? | Security chain rules |
| **Object authorization** | May the principal/tenant access this specific object? | Service/method security/repository |
| **CSP** | Which script/style/frame sources may an HTML document load? | Security header writer or edge; policy aligned with frontend |
| **HSTS** | Should browsers force HTTPS for this host in the future? | HTTPS edge or writer with trusted scheme |
| **HTTP firewall** | Do request path/method shapes risk mismatches or bypasses? | Server/gateway and Servlet `HttpFirewall` |
| **Sessions/cookies** | Is browser context persisted safely with secure cookie attributes? | Spring Security/session config, server, and TLS edge |
| **Rate limiting** | Did a source/principal exceed quota? | Gateway/WAF plus app-level quotas per user/tenant where needed |

### 15.1. CORS Preflight Is a Separate Request

```http
OPTIONS /api/orders HTTP/1.1
Origin: https://client.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

Preflights normally lack the main request's Bearer token. The CORS filter must run early in the API chain (or at the gateway if the gateway owns preflights), rather than falling into a browser form-login chain.

If the gateway answers preflights early, Spring Security **never sees them**. Ensure the gateway's origin/method/header allowlists match the backend's contract; the real POST still passes through authentication, authorization, and service checks.

### 15.2. CSRF Is Not Controller Validation

For session-cookie browsers, `POST /account/profile` requires a CSRF token per policy. When missing, Spring Security returns 403 before the controller, so `@Valid` and `@ControllerAdvice` never run.

For APIs authenticating strictly via client-attached Bearer headers (no browser auto-sent cookies/credentials), CSRF can be disabled **after verifying the threat model**. If the same `/api/**` path also accepts session cookies or browser-cached Basic auth, that assumption fails.

A simple cross-site form POST can trigger CSRF without a CORS preflight; CORS never replaces CSRF.

### 15.3. CSP Is a Browser Document Policy, Not a Service Policy

An HTML document's CSP restricts active content sources; it does not know who owns an order. A CSP header on a JSON 403 or standalone CSS file does not replace CSP on the rendered document.

The `/login` page or SPA shell needs a CSP matching real frontend scripts/styles/nonces/hashes. Too strict breaks the frontend; too loose fails to mitigate XSS.

### 15.4. HSTS and Edge-Generated 401/403 Responses

When a gateway emits 401 or 429 directly, the backend's Spring Security header writer never runs. HSTS/nosniff and header policies on edge responses must therefore be managed at the gateway. On public HTTPS hosts, verify final responses for both successes **and** errors, not only backend 200s.

## 16. Reactive WebFlux: Configuring Bearer APIs and Browsers for the Reactive Stack

An equivalent WebFlux application uses `ServerHttpSecurity`, `SecurityWebFilterChain`, and reactive CORS types:

```java
package example.security;

import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableReactiveMethodSecurity;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity
public class ReactiveBoundarySecurityConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain bearerApi(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                ServerWebExchangeMatchers.pathMatchers("/api/**"))
            .cors(cors -> cors.configurationSource(apiCors()))
            // API uses Bearer headers only; no auto-cookie auth.
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .securityContextRepository(
                NoOpServerSecurityContextRepository.getInstance())
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/api/catalog/**")
                    .permitAll()
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .pathMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                .anyExchange().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain browser(ServerHttpSecurity http) {
        return http
            // Fallback for URLs outside /api/**.
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/assets/**").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated())
            .csrf(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; script-src 'self'; " +
                    "object-src 'none'; base-uri 'self'; " +
                    "frame-ancestors 'none'")))
            .build();
    }

    @Bean
    CorsConfigurationSource apiCors() {
        CorsConfiguration policy = new CorsConfiguration();
        policy.setAllowedOrigins(
            List.of("https://client.example.com"));
        policy.setAllowedMethods(
            List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        policy.setAllowedHeaders(
            List.of("Authorization", "Content-Type"));
        policy.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", policy);
        return source;
    }
}
```

### 16.1. Do Not Copy Servlet APIs into WebFlux

- Never use `HttpSecurity`, `SecurityFilterChain`, or `HttpServletRequest` for reactive security chains.
- Never use Servlet `CorsConfigurationSource`; reactive sources belong to `org.springframework.web.cors.reactive`.
- Never use thread-bound `SecurityContextHolder` as the default identity source in reactive services; use `ReactiveSecurityContextHolder` or handler-injected principals.
- Never call `.block()` in a WebFilter or reactive service to turn a reactive DB call synchronous.
- `NoOpServerSecurityContextRepository` avoids reading/saving context via that repository, yet **does not** forbid other components from creating a `WebSession`.

Requires WebFlux Security, Resource Server/JWT, reactive JWT decoder, user store if using form login, and test handlers/repositories. DSL APIs and deprecations vary by version; verify against your Spring Security release.

## 17. Reactive Controllers and Services: Object Authorization Inside Publishers

WebFlux can inject the verified JWT into the controller:

```java
@RestController
public class ReactiveOrderController {

    private final ReactiveOrderService service;

    public ReactiveOrderController(ReactiveOrderService service) {
        this.service = service;
    }

    @GetMapping("/api/orders/{orderId}")
    public Mono<OrderDto> getOwned(
            @PathVariable String orderId,
            @AuthenticationPrincipal Jwt jwt) {

        // Jwt comes from Resource Server authentication,
        // not from a self-asserted request parameter/header.
        return service.readOwned(orderId, jwt.getSubject());
    }
}
```

The reactive service guards the method and queries by owner:

```java
@Service
public class ReactiveOrderService {

    private final ReactiveOrderRepository repository;

    public ReactiveOrderService(
            ReactiveOrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.read') " +
        "and authentication.name == #ownerSubject")
    public Mono<OrderDto> readOwned(
            String orderId,
            @P("ownerSubject") String ownerSubject) {

        return repository
            .findByIdAndOwnerSubject(orderId, ownerSubject)
            .map(OrderDto::from)
            .switchIfEmpty(Mono.error(
                new ResponseStatusException(HttpStatus.NOT_FOUND)));
    }
}
```

Typical imports:

```java
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.core.parameters.P;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.stereotype.Service;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;
```

`ReactiveOrderRepository` returns `Mono<OrderRecord>` when both ID **and** owner subject match. `OrderRecord`/`OrderDto` are domain types to implement. With R2DBC, use a reactive transaction manager when needed; never put blocking JDBC on the event loop.

### 17.1. Reactive Method Security Differs from Servlet

`@EnableReactiveMethodSecurity` applies method authorization around reactive return types like `Mono`/`Flux`; calls must pass through the Spring-managed proxy while preserving Reactor Context. Returning raw objects directly, calling `.subscribe()` in isolation, or losing Reactor Context can break method security expectations; follow your framework version's reactive contract.

Just like Servlet, self-invocation can bypass Spring AOP proxies. Owner/tenant-scoped queries maintain data boundaries even when a caller takes a wrong path.

### 17.2. Do Not Assume `jwt.getSubject()` Equals Domain User ID

A JWT subject may be an external IdP identifier while the database uses an internal user ID. Maintain a controlled, stable mapping rather than comparing unnormalized display names or emails. For tenants, users can hold multiple memberships; check `subject → tenant → resource` rather than trusting a tenant ID from the URL alone.

## 18. Context Propagation and Non-HTTP Entry Points

### 18.1. Servlet Async / Executors

Servlet authentication usually binds to `SecurityContextHolder` per thread. Spring Security integrates via `WebAsyncManagerIntegrationFilter` for MVC-managed `Callable`s, yet context **does not automatically** propagate into every `CompletableFuture`, thread pool, scheduled job, or event consumer.

When background tasks need a principal, choose explicitly:

- Pass a **verified identity snapshot** containing needed claims without raw tokens, or
- Use a suitable wrapper like `DelegatingSecurityContextExecutor` with controlled copy/cleanup lifecycle.
- Define explicit permissions for system jobs instead of fabricating arbitrary user identities.
- Avoid holding user context long after permissions are revoked; revalidate for long-running operations per business policy.

### 18.2. WebFlux Reactor Context

Reactor Context follows the subscription pipeline, not threads. When `publishOn`/`subscribeOn` are composed properly within the same reactive chain, Reactor preserves context; creating detached subscriptions or mixing blocking code/ThreadLocals causes identity to disappear where needed.

Never call `.subscribe()` inside a controller or filter to kick off an authorization check and return a response before the check finishes. Compose the publisher and return it to WebFlux.

### 18.3. Non-HTTP Entry Points

A service called from a RabbitMQ/Kafka consumer or scheduled job never traverses HTTP security filters. Method security may demand a principal/context; domain authorization still needs explicit identity or service capabilities. External events must also validate schemas, broker signatures/ACLs, and resource permissions rather than assuming "events don't travel over the public internet."

## 19. Scenario Matrix: Which Layer Must Block the Request?

| Scenario | Primary blocking layer | Evidence to verify |
|---|---|---|
| Public URL with dangerous encoded path | Proxy/server/HTTP firewall | Raw URL, normalization, firewall rejection |
| OPTIONS preflight from untrusted origin | Gateway CORS or Spring Security CORS | No allow-origin for untrusted origin |
| Browser `POST /account/profile` missing CSRF | Spring Security CSRF | 403 before controller; valid token changes outcome |
| Private API without Bearer token | Authentication entry point/authorization | 401 Bearer, not browser 302 login |
| API with malformed Bearer token | Authentication filter/JWT decoder | 401 before HTTP authorization or controller |
| Valid JWT lacking `orders.read` | HTTP authorization/method security | 403; business service never runs |
| Valid scope yet order owned by someone else | Service/repository owner query | 404/403; order fields never returned |
| Client spoofs `X-User-Id: admin` | Ingress sanitization/backend identity policy | Does not alter authenticated principal |
| Owner matches yet order cannot be canceled | Service/domain state rules | Explicit business conflict/denial contract |
| Concurrent status update race | Transaction/DB conditional update | Wrong owner/state never updated under race |
| Controller receives invalid JSON | Controller binding/validation | 400/422, not disguised as CSRF/authz |
| Browser loads HTML with script violating CSP | Document/browser CSP | Console/violation reports and HTML headers |
| Gateway-emitted 401 lacks HSTS | Gateway/edge header policy | Final HTTPS response carries appropriate HSTS |
| CDN cache hit serves another user's data | Edge cache key/policy, origin headers | `Vary`/`Cache-Control`; never cache private responses wrongly |
| Streaming handler tries adding headers too late | Response lifecycle | Headers written before commit |
| New route outside any security chain | Chain matcher/fallback | Negative test confirms anonymous callers are blocked |

Multiple layers can interact on a single request. This table shows where **primary decision ownership belongs**, not a claim that every deployment emits identical HTTP status codes.

## 20. Testing Servlet with MockMvc: Filter and Service Boundaries

Assumes section 13's Servlet config, controllers/services from sections 11 and 14, and test data:

- User `alice` owns `order-a`; `bob` owns `order-b`.
- `GET /api/catalog/items` controller returns 200.
- `GET /api/orders/{id}` returns DTO only when owner/tenant matches.
- `POST /account/profile` returns 204 when logged in with valid CSRF.
- Public `/assets/app.css` has a static resource fixture.

```java
@SpringBootTest
@AutoConfigureMockMvc
class ServletSecurityBoundaryTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousApiPrivateGetsBearer401() throws Exception {
        mvc.perform(get("/api/orders/order-a"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void validJwtWithoutScopeGets403() throws Exception {
        mvc.perform(get("/api/orders/order-a")
                .with(jwt().jwt(j -> j.subject("alice"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders.write"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void userCannotReadAnotherUsersOrder() throws Exception {
        mvc.perform(get("/api/orders/order-b")
                .with(jwt().jwt(j -> j.subject("alice"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders.read"))))
            .andExpect(status().isNotFound());
    }

    @Test
    void forgedUserHeaderDoesNotChangePrincipal() throws Exception {
        mvc.perform(get("/api/orders/order-b")
                .header("X-User-Id", "bob")
                .with(jwt().jwt(j -> j.subject("alice"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders.read"))))
            .andExpect(status().isNotFound());
    }

    @Test
    void ownerCanReadTheirOrder() throws Exception {
        mvc.perform(get("/api/orders/order-a")
                .with(jwt().jwt(j -> j.subject("alice"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_orders.read"))))
            .andExpect(status().isOk());
    }

    @Test
    void publicCatalogStillHasSecurityHeaders() throws Exception {
        mvc.perform(get("/api/catalog/items"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }

    @Test
    void browserPostWithoutCsrfIsRejected() throws Exception {
        mvc.perform(post("/account/profile")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void browserPostWithCsrfCanReachHandler() throws Exception {
        mvc.perform(post("/account/profile")
                .with(user("alice").roles("USER"))
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void browserAnonymousRedirectsInsteadOfBearer401()
            throws Exception {
        mvc.perform(get("/account/profile"))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    void allowedPreflightDoesNotNeedJwt() throws Exception {
        mvc.perform(options("/api/orders")
                .header("Origin", "https://client.example.com")
                .header("Access-Control-Request-Method", "POST")
                .header("Access-Control-Request-Headers",
                    "authorization,content-type"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin",
                "https://client.example.com"));
    }
}
```

Suggested imports:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

**Prerequisites:** Requires `spring-security-test`, MVC Test, JWT decoder bean, handlers, and repository fixtures. `with(jwt())` mocks authentication and **does not verify JWT signature/issuer/audience/expiry**. It is well suited for verifying HTTP rules, method security, and object authorization; pair with real-decoder integration tests to verify authentication boundaries.

### 20.1. Missing-Scope Tests Differ from IDOR Tests

- `alice`'s token **missing scope** returns 403 at HTTP/method authorization; the service need not run.
- `alice`'s token **with scope** requesting `order-b` must return 404/403 from service/repository ownership checks.
- `alice`'s token **with scope** requesting `order-a` reaches the handler and returns 200 with the permitted DTO.

Testing only anonymous 401 leaves the app exposed to IDOR even when every filter works properly.

### 20.2. CORS Tests Do Not Replace CSRF Tests

OPTIONS preflights from allowlisted origins returning 200 without a JWT do not prove real POSTs pass or bypass CSRF. Browser session POSTs without CSRF must still be blocked even if the route is public at authorization (when CSRF policy applies).

### 20.3. Header-Spoofing Tests Prove Only Backend Behavior in This Context

A MockMvc test sending `X-User-Id` while the service still honors the JWT principal catches backends trusting self-asserted headers. Yet it **does not prove the gateway strips malicious headers**; test through your actual ingress/proxy to verify the upstream trust boundary.

## 21. Testing Reactive with WebTestClient

Assumes section 16's Reactive config, section 17's controller/service, and a reactive repository containing the same Alice/Bob fixtures.

```java
@SpringBootTest
class ReactiveSecurityBoundaryTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void anonymousApiPrivateIs401() {
        client.get().uri("/api/orders/order-a")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void jwtWithoutReadScopeIs403() {
        client.mutateWith(mockJwt()
                .jwt(j -> j.subject("alice"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.write")))
            .get().uri("/api/orders/order-a")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void aliceCannotReadBobsOrder() {
        client.mutateWith(mockJwt()
                .jwt(j -> j.subject("alice"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read")))
            .get().uri("/api/orders/order-b")
            .exchange()
            .expectStatus().isNotFound();
    }

    @Test
    void forgedIdentityHeaderDoesNotChangeAuthenticatedUser() {
        client.mutateWith(mockJwt()
                .jwt(j -> j.subject("alice"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read")))
            .get().uri("/api/orders/order-b")
            .header("X-User-Id", "bob")
            .exchange()
            .expectStatus().isNotFound();
    }

    @Test
    void aliceCanReadOwnedOrder() {
        client.mutateWith(mockJwt()
                .jwt(j -> j.subject("alice"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.read")))
            .get().uri("/api/orders/order-a")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void browserSessionPostStillRequiresCsrf() {
        client.mutateWith(mockUser("alice").roles("USER"))
            .post().uri("/account/profile")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void browserPostWithCsrfReachesHandler() {
        client.mutateWith(mockUser("alice").roles("USER"))
            .mutateWith(csrf())
            .post().uri("/account/profile")
            .exchange()
            .expectStatus().isNoContent();
    }

    @Test
    void publicApiGetsNosniff() {
        client.get().uri("/api/catalog/items")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "X-Content-Type-Options", "nosniff");
    }

    @Test
    void apiPreflightIsHandledBeforeAuthentication() {
        client.options().uri("/api/orders")
            .header("Origin", "https://client.example.com")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers",
                "authorization,content-type")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                "Access-Control-Allow-Origin",
                "https://client.example.com");
    }
}
```

Suggested imports:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.*;
```

**Prerequisites:** WebFlux Test, Spring Security Test, `ReactiveJwtDecoder`, reactive handlers/repositories. `mockJwt()` does not verify JWT signatures; 200/204 routes and ownership data require fixtures. If the browser fallback customizes the auth entry point, anonymous status may differ from 302.

### 21.1. Verifying Reactive Context in Services

Add service tests using `ReactiveSecurityContextHolder.getContext()` to read `Authentication` within **the same publisher pipeline**. Avoid manual `.subscribe()` calls in tests or ThreadLocal checks to infer propagation. Also test the no-context case if the service has non-HTTP entry points.

## 22. Integration Testing Through a Gateway: What Mock HTTP Tests Miss

Context-bound MockMvc/WebTestClient do not verify:

- TLS termination, scheme forwarding, and host allowlists.
- Whether the gateway strips or overwrites client-sent `X-User-Id`, `X-Role`, and `X-Tenant-Id`.
- Whether the gateway rewrites `/shop/api/**` to `/api/**` accurately.
- Whether the backend is directly reachable from the internet, bypassing gateway auth or rate limits.
- Whether a CDN caches private user data or strips security headers.
- Whether clients can spoof `X-Forwarded-Proto`.
- Whether gateway-emitted errors carry proper HSTS/CORS/nosniff headers.
- Whether HTTP parsers/firewalls interpret URL encodings consistently with routing.
- Whether JWT issuer/audience/expiry/signature are validated against a real IdP or test keys.

### 22.1. Sample HTTP Requests

```bash
# Private API without token: expect Bearer challenge, not form redirect.
curl -i https://app.example.com/shop/api/orders/order-a

# Preflight from allowed origin:
curl -i -X OPTIONS \
  https://app.example.com/shop/api/orders \
  -H 'Origin: https://client.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'

# Preflight from unknown origin:
curl -i -X OPTIONS \
  https://app.example.com/shop/api/orders \
  -H 'Origin: https://untrusted.example' \
  -H 'Access-Control-Request-Method: POST'

# Check CSP/HSTS/redirect on browser URL without following redirects:
curl -i https://app.example.com/login
```

Domains and IDs are illustrative; commands carry no real Bearer tokens. Never leak tokens/session cookies into console output or public logs. `curl` does not enforce CORS like a browser; use DevTools to verify preflights, actual requests, CSP, and cookie behavior.

### 22.2. Testing Identity Spoofing at the Edge

In an authorized staging environment, send `X-User-Id: admin` or `X-Tenant-Id: other` from an external client alongside a normal user's JWT/identity. Inspect responses and backend logs: principal/tenant **must not be altered by self-asserted headers**, and the gateway must sanitize them if the backend relies on trusted assertions.

Never treat a MockMvc unit test as sufficient proof of the internet-to-gateway trust boundary. Test real ingress paths, private backend listeners, and IAM/network policies.

### 22.3. Inspecting Content-Type, Cache-Control, and HSTS on Final Responses

A backend may emit `Cache-Control: no-store` on private JSON while a misconfigured CDN caches strictly by path, ignoring `Authorization`. Or a proxy may strip backend-written HSTS on 401/403 responses. End-to-end tests must inspect final responses on both cache hits and misses while ensuring credentials and private data are never cached.

## 23. Diagnosis: Finding Errors at the Right Boundary

| Symptom | Primary possibilities | Verification action |
|---|---|---|
| API returns 302 login | Wrong backend path rewrite/chain order; hit browser fallback | Compare public URL vs. backend URL and selected chain |
| API GET with valid JWT returns 403 | Missing scope or method security rule | Compare JWT authorities with required authority; test other owner |
| API GET with scope reads another user's order | Service query lacks owner/tenant filter | Test IDOR using two principals and two records |
| API returns 404 for another user's order | Service owner query rejected as designed | Verify principal, DB filter, and API contract |
| `permitAll` API returns 401 on bad token | Authentication filter validates token before authz | Compare tokenless vs. invalid-token requests |
| Logged-in browser POST returns 403 | Missing/invalid CSRF token | Re-test identical request with valid CSRF |
| Browser shows CORS error while backend logs 403 | Missing allow-origin on response or gateway error | Compare preflight, actual, Network tab, and backend logs |
| HSTS absent only on edge 401 | Response emitted by gateway ahead of app | Check edge header policy and HTTPS scheme |
| Login HTML lacks CSP | Bypassed browser chain/edge override or CSP off | Inspect document response and header writer |
| Static asset returns 200 without nosniff | Ignored/unmatched or CDN stripped headers | Compare origin vs. edge and static matchers |
| `/api2/**` treated as API | Custom matcher used `startsWith("/api")` | Use framework path matchers and boundary tests |
| `X-Role: ADMIN` escalates privileges | Backend trusts client-supplied header | Audit gateway sanitization and principal source |
| Direct service call skips `@PreAuthorize` | Self-invocation or non-proxied bean | Call through Spring bean in tests and keep owner queries |
| WebFlux service sees empty SecurityContext | Broken subscription/context propagation | Compose publishers and inspect `ReactiveSecurityContextHolder` |
| Malformed URL returns 400 before app | Proxy/server/firewall | Check raw path and response owner; don't relax firewall hastily |
| Role can mutate order in illegal state | Service lacks domain invariants/atomic update | Test state transitions and conditional DB updates |
| Every error returns 200 | Error mapper breaks HTTP semantics | Return 401/403/404/409/429 per contract |

### 23.1. Safe, Contextual Logging

In development environments, enable temporarily:

```properties
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
logging.level.org.springframework.security.web.access=DEBUG
logging.level.org.springframework.security.web.csrf=DEBUG
logging.level.org.springframework.security.web.server=TRACE
```

Correlate request IDs across proxy and backend, logging **which chain was selected**, pseudonymized subject IDs when needed, authority check outcomes, tenant/resource decisions, and status codes. Never log raw Bearer tokens, cookies, CSRF tokens, private payloads, passwords, or sensitive user PII.

Enable TRACE carefully since it exposes detailed metadata; lower log levels after troubleshooting and restrict log access. Exact logger availability and detail depend on Spring Security version.

### 23.2. Seven-Step Troubleshooting Workflow

1. **Find the response owner:** CDN, gateway, server, filter, controller, or service? Are there backend access logs?
2. **Reconstruct the actual request:** method, post-rewrite URI, Origin, credentials, content type, and trusted forwarded headers.
3. **Check the HTTP chain:** firewall, chain matchers, `@Order`, CORS, CSRF, authentication/HTTP authorization.
4. **Check the principal:** was subject/tenant derived from verified token/session or from a client-supplied header?
5. **Check the business operation:** service method authorization, ownership queries, domain state rules, and transactions.
6. **Check response headers:** security headers, CORS allow-origin, HSTS over HTTPS, cache policy, and commit timing.
7. **Add regression coverage:** both allowed paths and negative cases; add through-ingress tests if proxies were involved.

Fix issues only where **evidence** points. Never "fix" a CSRF 403 by disabling CSRF globally, a 404 from an owner check by switching to an unrestricted `findById`, or a CORS error by enabling wildcard credentials.

## 24. Practice Exercises

### Exercise A — Partition Responsibilities by Layer

Trace an HTTP request from browser to `GET /shop/api/orders/42` through a gateway rewrite to a Servlet backend. Document at least seven decisions: TLS, host/path, firewall, CORS (if present), JWT, scope, owner/tenant, and response headers.

**Task:** state which layers can block before the controller runs, which require database data, and where corresponding tests belong.

### Exercise B — Catch IDOR Even with a Valid JWT

Create two users Alice/Bob and two distinct orders. Using the same `orders.read` JWT scope, call `GET /api/orders/{id}` for their own order and the other user's order.

**Task:** self-owned returns 200; other-owned leaks no data under a 403/404 contract. Replace repository `findById` with an owner/tenant-scoped query. Explain why HTTP filters alone are insufficient.

### Exercise C — Test the Method Security Proxy

Create `OrderService.readOwned(...)` with `@PreAuthorize`. Invoke it through the Spring bean and via an internal `this.readOwned(...)` call inside the same service; observe whether the interceptor runs.

**Task:** never rely on self-invocation or skip ownership predicates in queries.

### Exercise D — Proxy Identity Spoofing

Suppose the gateway injects `X-User-Id`. From an external client, send `X-User-Id: admin` alongside Alice's JWT. Verify whether ingress strips original headers, whether the backend trusts asserted identities only after source authentication, and whether the service stops Alice from reading admin data.

### Exercise E — Browser CSRF vs. Bearer API

A browser endpoint `POST /account/profile` uses session cookies while `POST /api/orders` uses Bearer headers exclusively. Design two matching chains; verify browser POST without CSRF returns 403 and Bearer API rejects session cookies as credentials.

**Task:** explain accurately why the API may omit CSRF per its threat model rather than because of "REST" or "JSON" labels.

### Exercise F — CORS and Gateway Responses

Send preflights from `https://client.example.com` and `https://untrusted.example` to `/shop/api/orders`. If the gateway answers the preflight, does the backend CORS filter run? Verify allow-origin, requested method/headers, and authentication on the subsequent real POST.

### Exercise G — WebFlux Non-Blocking Owner Lookup

Write `ReactiveOrderService.readOwned(...)` using a reactive repository with an owner predicate. Use `mockJwt()` for Alice and Bob, asserting other-owned records never leak. Never use `.block()` or detached `.subscribe()` inside controllers, WebFilters, or services.

### Exercise H — 401/403/404 Responses and HSTS

Trigger a 401 at the gateway, a CSRF 403 in the browser security chain, and a 404 from the service owner query. Compare `Strict-Transport-Security`, `Content-Security-Policy` (for HTML documents), `X-Content-Type-Options`, and CORS headers on the final responses. Identify which layer owns each header.

### Exercise I — Race Condition After Authorization

An order is in state `PENDING`. Two concurrent requests attempt to transition it to `CANCELLED`/`SHIPPED`. Design a conditional update checking owner, tenant, and `expectedStatus`; verify updated row count or optimistic locking version to prevent stale updates after permission or state changes.

### Exercise J — Gateway Bypass and Fallback Chains

Ensure the backend exposes no direct internet port when relying on gateway authentication. Verify a newly added `/internal/debug` route is not accidentally public. Prove the fallback chain and service authorization still protect it as designed.

## 25. Self-Check Questions

**1. Once a gateway validates a JWT, must the service still check order ownership?**  
Yes. JWT/HTTP authorities generally tell only whether the principal may invoke that operation group; order ownership/tenant must be verified against data.

**2. Does allowing an origin in CORS secure a private API against `curl` from another origin?**  
No. CORS is a browser policy, not access control for arbitrary HTTP clients.

**3. Does `securityMatcher("/api/**")` automatically protect `/account/**`?**  
No. Another chain or fallback is required, because rules inside the API chain do not widen the chain's scope.

**4. Why isn't `permitAll()` guaranteed to return 200 when a malformed Bearer token is sent?**  
An authentication filter can reject the invalid credentials ahead of authorization.

**5. What is the risk of trusting a client-supplied `X-User-Id` header?**  
Attackers can spoof identities if the backend trusts the header without verification and ingress sanitization.

**6. Does `@PreAuthorize` replace owner/tenant-scoped queries?**  
Not completely. Method checks can be bypassed via self-invocation or unintended entry points; owner-scoped queries constrain data access and deepen authorization.

**7. Does controller `@Valid` replace CSRF and role checks?**  
No. Validation checks data shape; CSRF and authorization mitigate completely different risks.

**8. Does WebFlux use ThreadLocal `SecurityContextHolder` like default Servlet?**  
No. Use Reactor Context/`ReactiveSecurityContextHolder` or principals injected cleanly for the reactive stack.

**9. Why might a backend response include HSTS while the public browser response lacks it?**  
A proxy/CDN may strip/overwrite the header or synthesize responses at the edge ahead of the backend; verify the final HTTPS response.

**10. When an API returns 404 for another user's resource, should you change the service to `findById` so it returns 200?**  
No. Returning 404 is often intentional anti-enumeration behavior; never relax ownership constraints just to "fix" an error.

**11. Does a 403 always come from `AuthorizationFilter`?**  
No. CSRF, CORS, method security, or business handlers can also return 403.

**12. Why don't MockMvc tests prove a gateway blocks direct backend access?**  
Because MockMvc runs inside the app context without simulating real ingress, TLS, network policies, or reverse proxy routing.

## 26. Architectural Takeaways

- **Reverse proxies know connections, routing, and edge policies; Spring Security knows HTTP credentials and chains; services know resource-level permissions.** Assign each decision a clear owner.
- **Valid JWT authentication and matching scopes are still insufficient against IDOR/BOLA.** Services and repositories must check owner, tenant, and business state per object.
- **Controllers are HTTP adapters**, not the sole guard for operations reachable from multiple entry points; method security helps but does not replace domain authorization and atomic database constraints.
- **Headers like `X-User`, `X-Role`, and `Forwarded` are not inherently trustworthy**; trust them only after ingress/proxy sanitization and verified backend trust boundaries.
- **Servlet and WebFlux pursue the same goals with different APIs.** Never mix `HttpSecurity`/`HttpServletRequest` with `ServerHttpSecurity`/Reactor Context.
- **CSRF, CORS, CSP, HSTS, HTTP firewalls, and sessions solve distinct problems**; never "fix" a failure in one layer by disabling protection in another.
- **Test every boundary:** 401 missing tokens, 403 missing scopes/CSRF, 404/403 ownership denials, allowed/rejected preflights, spoofed identity headers, gateway rewrites, HTTPS headers, and cache policies.
- **A successful response is trustworthy only when both HTTP boundaries and business boundaries are enforced.** Document policies, sources of truth, and negative regression tests so the app does not open holes as it evolves.

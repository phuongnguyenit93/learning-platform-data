# SecurityWebFilterChain and WebFlux Request Flow

> **Chapter:** Applied Security Architecture  
> **Module scope:** SPRING_SECURITY_HTTP_PROTECTION — applying CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection over HTTP. This lesson dives into **Reactive WebFlux**, while contrasting with Servlet so you can configure and diagnose the right stack.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the path of a request from the HTTP server into the `WebFilter` chain, through `WebFilterChainProxy` and `SecurityWebFilterChain` to `DispatcherHandler` or a WebFlux functional handler.
2. Distinguish between **`WebFilter`**, **`SecurityWebFilterChain`**, the chain-selection matcher, and `authorizeExchange` rules.
3. Explain why Spring Security WebFlux uses **Reactor Context** and `ReactiveSecurityContextHolder`, and cannot rely on `ThreadLocal` to preserve identity across reactive pipelines.
4. Configure two chains for Bearer token APIs and browser form login using `ServerHttpSecurity`, and explain the effect of `@Order` and `securityMatcher`.
5. Identify where CORS, CSRF, security headers, CSP, HSTS, HTTP firewall, authentication, authorization, and session sit in the request lifecycle.
6. Use `WebTestClient` and `spring-security-test` helpers to prove a request is permitted or blocked before the handler; distinguish 302, 400, 401, and 403 errors.

## 2. WebFlux Has Its Own Security Pipeline

Spring Security supports two distinct web architectures:

| Aspect | Spring MVC / Servlet | Spring WebFlux / Reactive |
|---|---|---|
| HTTP configuration API | `HttpSecurity` | `ServerHttpSecurity` |
| Chain object | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Filter | `jakarta.servlet.Filter` | `org.springframework.web.server.WebFilter` |
| Coordinating proxy | `FilterChainProxy` | `WebFilterChainProxy` |
| Integration registration | `DelegatingFilterProxy` in Servlet container | WebFlux registers `WebFilter` in the web processing chain |
| Request/response | `HttpServletRequest` / `HttpServletResponse` | `ServerWebExchange` containing `ServerHttpRequest` / `ServerHttpResponse` |
| Security context | `SecurityContextHolder` typically bound to the request thread | `ReactiveSecurityContextHolder` backed by Reactor Context |
| Security repository | `SecurityContextRepository` | `ServerSecurityContextRepository` |
| MVC/HTTP handler entry point | `DispatcherServlet` | `DispatcherHandler` or WebFlux handler |
| Security filter return model | synchronous processing, calls `FilterChain.doFilter` | `Mono<Void>` representing asynchronous processing |

**Key takeaway:** WebFlux can still run on a Servlet container via an adapter, yet **Spring Security for WebFlux still uses `WebFilter` and `SecurityWebFilterChain`**. Do not apply Servlet `HttpSecurity` or `DelegatingFilterProxy` to a WebFlux security pipeline.

In a typical WebFlux system running on Reactor Netty, the conceptual path is:

```mermaid
flowchart TD
    A["Browser / API client"] --> B["HTTP server / Reactor Netty"]
    B --> C["WebFlux HttpHandler"]
    C --> D["WebFilter chain"]
    D --> E["WebFilterChainProxy"]
    E --> F{"Firewall / exchange valid?"}
    F -- "Rejected" --> X["Error handler / rejected response"]
    F -- "Valid" --> G{"First matching SecurityWebFilterChain?"}
    G -- "No" --> H["Continue WebFilter chain outside Spring Security"]
    G -- "Yes" --> I["Security WebFilters in order"]
    I --> J{"Continue?"}
    J -- "No" --> K["401 / 403 / redirect / preflight response"]
    J -- "Yes" --> H
    H --> L["DispatcherHandler / HandlerMapping"]
    L --> M["Controller / RouterFunction handler"]
    M --> N["Response Mono / Flux"]
    N --> O["Response completes through pipeline"]
    K --> O
    X --> O
```

Simplified diagram: the firewall/rejected handler and the position of each `WebFilter` depend on the Spring Security version and configuration; errors can also originate from a reverse proxy, HTTP server, handler, or business logic. Do not infer which filter blocked a request from the HTTP status code alone.

### 2.1. Core Components

**`WebFilter`** is the WebFlux interface taking `ServerWebExchange` and `WebFilterChain`, returning `Mono<Void>`. A filter normally returns `chain.filter(exchange)` to pass processing onward; if it returns a `Mono` that completes the response without calling the chain, the request stops there.

**`WebFilterChainProxy`** is the WebFilter used by Spring Security to coordinate multiple `SecurityWebFilterChain` beans. It evaluates chains in order and picks the **first chain whose matcher evaluates to true**. It never merges multiple matching chains into one.

**`SecurityWebFilterChain`** defines the applicability matcher and the set of security WebFilters. `ServerHttpSecurity` builders produce this chain. In modern Spring Security versions, matchers operate on `ServerWebExchange` and can return reactive results (`Mono<Boolean>`).

**`DispatcherHandler`** is the dispatcher for WebFlux: it maps handlers via `HandlerMapping` and invokes them through adapters. Security at the `WebFilter` layer wraps the request **before** it reaches controllers or functional handlers.

**`ServerWebExchange`** bundles the request, response, attributes, `WebSession`, and more. It is the HTTP exchange object, **not an identity store that replaces Reactor Context**.

### 2.2. "Only One Chain" vs. "Multiple Filters"

A request can pass through many general WebFilters and many security WebFilters, yet at `WebFilterChainProxy` only one `SecurityWebFilterChain` is selected.

Suppose there are three chains in order:

- Chain 1: `/admin/**`.
- Chain 2: `/api/**`.
- Chain 3: fallback matching all paths.

A `GET /api/orders` request matches both chain 2 and chain 3, but only chain 2 runs. If the fallback is placed first, chains 1 and 2 will never be chosen for requests caught by the fallback.

## 3. Chain Selection Level vs. Authorization Level

Two DSL blocks are easily confused:

```java
// CHAIN LEVEL: which requests enter this chain?
.securityMatcher(
    ServerWebExchangeMatchers.pathMatchers("/api/**")
)

// INSIDE THE CHAIN: once the chain is selected, who can access the resource?
.authorizeExchange(exchanges -> exchanges
    .pathMatchers(HttpMethod.GET, "/api/catalog/**").permitAll()
    .anyExchange().authenticated())
```

- `securityMatcher(...)` decides **whether this chain applies**.
- `authorizeExchange(...)` decides **access permissions for requests already inside the chain**.
- `permitAll()` means authorization allows the request under that rule; the request can still be blocked by CORS, CSRF, an authentication filter receiving a malformed token, the firewall, or other filters.
- If **no chain matches**, the request proceeds without the Spring Security protections defined in those chains; a fallback chain is commonly used to avoid unintended URL exposure.
- `@Order` or equivalent ordering must reflect specificity: specialized chains precede general chains.

Two-step evaluation example:

| Request | Select chain first | Then evaluate rules |
|---|---|---|
| `GET /api/catalog/items` | API `/api/**` | GET catalog `permitAll()` |
| `POST /api/orders` | API `/api/**` | `authenticated()` |
| `GET /assets/app.css` | Browser fallback | Assets `permitAll()` |
| `POST /profile` | Browser fallback | CSRF + authentication, then handler |
| `GET /admin/reports` | Browser fallback | `hasRole("ADMIN")` if configured |

## 4. Step-by-Step Path of a WebFlux Request

Suppose a client sends:

```http
GET /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJ...
Origin: https://client.example.com
```

### Step 1 — HTTP Server Receives and Creates the Exchange

Reactor Netty (or the integrated WebFlux server) receives the request, creates request/response abstractions, and invokes WebFlux's `HttpHandler`. Global `WebFilter` beans and error handlers sit in this pipeline.

In WebFlux code, never assume a request remains pinned to a single Java thread: callbacks can run on different threads across asynchronous stages, and a single thread serves many requests over time. Therefore, security context must flow through **Reactor Context** attached to the subscription.

### Step 2 — Security Proxy Evaluates Request and Matchers

`WebFilterChainProxy` inspects the exchange against the firewall mechanism if configured/supported in your version, then iterates through `SecurityWebFilterChain` instances in order.

In the example above, `/api/**` matches, so the API chain is selected. If the URL contains abnormal characters or encodings and is rejected by the firewall or HTTP server, the request can stop **before authentication and controller**.

Do not use Servlet `StrictHttpFirewall` as a drop-in mechanism for WebFlux. Modern Spring Security versions support reactive firewalls via `ServerWebExchangeFirewall`/`StrictServerWebExchangeFirewall`; verify exact API names and behavior against your version. Reverse proxies and HTTP servers can also reject URLs independently of Spring Security.

### Step 3 — Security WebFilters Execute in Order

Components commonly found in a WebFlux chain:

| Group/Filter (typical name) | Role |
|---|---|
| `HttpHeaderWriterWebFilter` | Adds HTTP security headers according to configuration. |
| `CorsWebFilter` | Enforces cross-origin policy and handles preflight before authentication when properly configured. |
| `CsrfWebFilter` | Validates CSRF tokens for unsafe methods according to its matcher. |
| `ReactorContextWebFilter` | Loads `SecurityContext` from `ServerSecurityContextRepository` into Reactor Context when needed. |
| `AuthenticationWebFilter` | Executes a specific authentication mechanism: form login, Basic, Bearer... depending on configured filter/manager/converter. |
| `AnonymousAuthenticationWebFilter` | Supplies an anonymous authentication when no authenticated user is present. |
| `SecurityContextServerWebExchangeWebFilter` | Enables `ServerWebExchange.getPrincipal()` to resolve the principal from the reactive security context. |
| `ExceptionTranslationWebFilter` | Converts downstream authentication/authorization errors into entry point or access denied responses. |
| `AuthorizationWebFilter` | Enforces authorization on the request before the handler. |

This is an **architectural list**, not a guarantee that every chain contains every filter or uses an identical order. Form login, HTTP Basic, OAuth2 Resource Server, logout, headers, and version differences add or remove filters. The `SecurityWebFiltersOrder` enum and debug logs of your running version are the authoritative source for exact ordering.

A key WebFlux difference from Servlet: a `WebFilter` can immediately return a `Mono<Void>` instead of blocking. Work inside publishers executes only when the pipeline is **subscribed**. A filter can complete the response without invoking the rest of the chain.

### Step 4 — Identity Is Loaded or Authenticated

If the request carries a Bearer token, Resource Server components use a `ServerAuthenticationConverter` (such as a Bearer header converter) and a `ReactiveAuthenticationManager` to authenticate; JWT tokens are verified by the configured `ReactiveJwtDecoder`. In WebFlux, Bearer authentication can be carried out by an `AuthenticationWebFilter` configured for that mechanism.

If authentication succeeds, Spring Security places the `Authentication`/`SecurityContext` into the **reactive context** for the appropriate processing segment. When using a session-backed repository, login mechanisms can also persist the context for subsequent requests to restore.

If a token is **absent**, the authentication filter may let the request proceed; on an endpoint requiring `authenticated()`, authorization then triggers the 401 flow. If a token is **present but invalid**, the authentication filter may terminate immediately with 401, even on a URL with a `permitAll()` rule.

### Step 5 — Authorization Decides Whether the Request Reaches the Handler

`AuthorizationWebFilter` evaluates the exchange and its corresponding authentication. Outcomes can be:

- Permitted: continues to the WebFlux handler.
- Unauthenticated on a protected resource: the entry point responds—APIs typically return 401 while form login typically redirects 302.
- Authenticated but missing authority: typically 403.

`ExceptionTranslationWebFilter` helps translate errors from downstream stages into appropriate responses. However, **not every 403 comes from `AuthorizationWebFilter`**: `CsrfWebFilter` or CORS policy can also reject a request; an application-specific filter or handler can return 403 as well.

### Step 6 — `DispatcherHandler` Processes and the Response Completes

If the security chain allows the request through, WebFlux `HandlerMapping` resolves the controller/handler and `DispatcherHandler` invokes the business logic. The handler may return a `Mono<T>`, `Flux<T>`, or direct response, converted into an HTTP response by adapters/codecs.

`WebFilter` implementations attach operators around `chain.filter(exchange)` to handle responses, errors, or completion signals. Security does not turn a controller synchronous; the pipeline must remain non-blocking.

```mermaid
sequenceDiagram
    participant Client
    participant Proxy as WebFilterChainProxy
    participant Cors as CorsWebFilter
    participant Ctx as ReactorContextWebFilter
    participant Auth as AuthenticationWebFilter
    participant ACL as AuthorizationWebFilter
    participant Handler as WebFlux handler
    Client->>Proxy: GET /api/orders + Bearer
    Proxy->>Cors: Select API SecurityWebFilterChain
    Cors->>Ctx: Origin accepted (if present)
    Ctx->>Auth: Context from repository/Reactor
    alt Invalid token
        Auth-->>Client: 401
    else Valid authentication
        Auth->>ACL: Identity/authorities
        alt Insufficient authority
            ACL-->>Client: 403
        else Permitted
            ACL->>Handler: Exchange
            Handler-->>Client: Mono/Flux response
        end
    end
```

This simplified diagram shows only the main steps; actual per-filter order and response termination points depend on your specific configuration.

## 5. Configuring Two Chains in Spring Security WebFlux

The example application serves two types of clients:

- API `/api/**` using Bearer JWTs from the `Authorization` header; the backend does not rely on session cookies to authenticate the API.
- Web pages `/profile`, `/admin/**`, and static assets using form login/session with CSRF protection.

Illustrative configuration for modern Spring Security WebFlux (Spring Boot 3 / Spring Security 6 compatible; requires OAuth2 Resource Server dependency and `ReactiveJwtDecoder` configuration):

```java
package example.security;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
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
public class SecurityConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain apiChain(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                ServerWebExchangeMatchers.pathMatchers("/api/**"))
            .cors(cors -> cors.configurationSource(corsConfigurationSource()))
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .securityContextRepository(
                NoOpServerSecurityContextRepository.getInstance())
            .authorizeExchange(exchange -> exchange
                .pathMatchers(HttpMethod.GET, "/api/catalog/**").permitAll()
                .anyExchange().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain browserChain(ServerHttpSecurity http) {
        return http
            // No securityMatcher: this is the fallback chain.
            .authorizeExchange(exchange -> exchange
                .pathMatchers("/login", "/assets/**").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated())
            .csrf(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; object-src 'none'; " +
                    "base-uri 'self'; frame-ancestors 'none'")))
            .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://client.example.com"));
        cors.setAllowedMethods(
            List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        cors.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
```

**Read the example carefully before applying:**

1. `@Order(1)` ensures the API chain is evaluated **before** the fallback. If the fallback comes first, API requests may receive a form login redirect instead of a Bearer 401.
2. Configuring `NoOpServerSecurityContextRepository` keeps the API chain from reading or writing security context via `WebSession`. That **does not forbid every other part of the application from using `WebSession`**; achieving true statelessness requires checking routes, gateways, and other components.
3. `csrf(...disable)` **is only appropriate for APIs that do not rely on cookies or browser-attached credentials**. If an API relies on session cookies, browser-cached HTTP Basic, or similar automatic credentials for state changes, you must reassess CSRF risk.
4. `corsConfigurationSource()` comes from **`org.springframework.web.cors.reactive`**; do not confuse it with Servlet's `UrlBasedCorsConfigurationSource`.
5. The CSP is very strict and illustrative only. Apps using CDNs, inline scripts, web fonts, SPAs, or iframes need a policy designed and tested against real assets. Spring Security does not automatically generate a complete CSP by default.
6. You must configure JWT verification (e.g., `spring.security.oauth2.resourceserver.jwt.issuer-uri` or a `ReactiveJwtDecoder` bean) and appropriate token issuance/testing flows. A `SecurityWebFilterChain` example does not create an issuer, signing keys, or a user database.
7. Form login requires matching views/routes if the app does not rely on the generated login page; test redirect flows, form CSRF, and session cookies.

### 5.1. Predict the Chain

| Input | Chain | Typical result assuming handlers exist |
|---|---|---|
| `GET /api/catalog/items`, no token | API | Authorization permits; handler produces response |
| `GET /api/orders`, no token | API | 401 via Bearer entry point |
| `POST /api/orders`, valid Bearer | API | No CSRF required under stated threat model; reaches handler if authorized |
| `POST /profile`, session login, missing CSRF | Browser | 403 before handler |
| `GET /admin/reports`, normal user | Browser | 403 due to missing `ADMIN` role |
| `GET /assets/site.css`, anonymous | Browser | `permitAll`, still passes through configured security WebFilters |
| `OPTIONS /api/orders`, allowed preflight | API | CORS can respond directly without requiring a Bearer token |

Exact statuses also depend on authentication, endpoint behavior, user principal, browser, and error handlers.

## 6. Reactor Context: The Key to Tracking Identity

### 6.1. Why `ThreadLocal` Is Not Enough

In the traditional Servlet model, `SecurityContextHolder.getContext()` typically reads a context bound to the request-handling thread. In WebFlux, operators can switch schedulers, run asynchronously, and resume on a different thread; a single thread can also serve multiple requests over time.

**Incorrect** example in a reactive handler:

```java
@GetMapping("/api/whoami")
Mono<String> wrong() {
    Authentication auth =
        SecurityContextHolder.getContext().getAuthentication();
    return Mono.just(auth == null ? "anonymous" : auth.getName());
}
```

The result can be missing or reflect the wrong context because it reads from a synchronous `ThreadLocal`, contradicting the reactive model. Never try to work around this by storing `Authentication` in a static/global variable.

The **correct** approach is to read from Reactor Context:

```java
@GetMapping("/api/whoami")
Mono<String> whoami() {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getName)
        .defaultIfEmpty("anonymous");
}
```

Related imports:

```java
import reactor.core.publisher.Mono;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
```

Or let WebFlux resolve the principal:

```java
@GetMapping("/api/principal")
Mono<String> principal(Mono<Principal> principal) {
    return principal.map(Principal::getName)
        .defaultIfEmpty("anonymous");
}
```

In MVC/WebFlux code, never trust an arbitrary username header such as `X-User` in place of an authenticated principal.

### 6.2. Who Populates the Pipeline Context?

There are two primary paths:

1. **Restoration:** `ReactorContextWebFilter` bridges `ServerSecurityContextRepository` with Reactor Context. Browser form logins commonly use a `WebSession`-backed repository (such as `WebSessionServerSecurityContextRepository`). Subsequent requests can reload the stored context.
2. **Per-request login/authentication:** `AuthenticationWebFilter` uses `ReactiveAuthenticationManager` to authenticate; on success, the result is written into the reactive context for downstream components to read. Depending on repository configuration, authentication may also be persisted.

Reactor Context is **context bound to the subscriber/subscription** and propagated across linked publishers; it is not synonymous with `ServerWebExchange.getAttributes()` or a session. When you manually create a detached subscription via `.subscribe()`, spawn work outside the pipeline, or switch threads outside Reactor operators, code can lose expected context propagation.

### 6.3. An Idiomatic Asynchronous Custom WebFilter

```java
final class AuditPathWebFilter implements WebFilter {
    private static final Logger log =
        LoggerFactory.getLogger(AuditPathWebFilter.class);

    @Override
    public Mono<Void> filter(ServerWebExchange exchange, WebFilterChain chain) {
        long started = System.nanoTime();

        return chain.filter(exchange)
            .doFinally(signal -> {
                long micros = (System.nanoTime() - started) / 1_000L;
                log.debug("path={} signal={} elapsed={}us",
                    exchange.getRequest().getPath().value(),
                    signal, micros);
            });
    }
}
```

Key imports: `org.springframework.web.server.WebFilter`, `WebFilterChain`, `ServerWebExchange`, `reactor.core.publisher.Mono`, and `org.slf4j.Logger/LoggerFactory`.

If you only want the filter to run inside one security chain, insert it at a defined position:

```java
http.addFilterAt(
    new AuditPathWebFilter(),
    SecurityWebFiltersOrder.AUTHORIZATION);
```

`SecurityWebFiltersOrder` belongs to `org.springframework.security.config.web.server.SecurityWebFiltersOrder`. Using `AUTHORIZATION` in this example merely illustrates the API; in real projects, pick an insertion point suited to observability or policy. When multiple filters share the same order, do not rely on arbitrary internal ordering.

**Practical notes:** If a `WebFilter` is declared as a global Spring bean and also added to a `SecurityWebFilterChain`, it can execute twice. Define registration scope explicitly. Do not use a custom filter to re-implement CSRF, authentication token validation, or URL canonicalization when dedicated mechanisms exist. Avoid logging Bearer tokens, cookies, and sensitive data.

## 7. HTTP Defense Layers in the WebFlux Pipeline

Security layers solve distinct problems and live at different points in processing:

| Layer | Typical Reactive component | Responsibility |
|---|---|---|
| HTTP firewall/URL validation | `ServerWebExchangeFirewall` if supported by version/config, plus server/proxy | Rejects or normalizes dangerous request URLs before business logic |
| CORS | `CorsWebFilter` | Allows/rejects cross-origin requests and answers preflight |
| CSRF | `CsrfWebFilter`, `ServerCsrfTokenRepository` | Protects state-changing requests against browser-attached credentials |
| Authentication | `AuthenticationWebFilter` + `ReactiveAuthenticationManager` | Verifies credentials and creates authentication |
| Security context | `ReactorContextWebFilter`, `ReactiveSecurityContextHolder` | Shares identity across reactive publishers |
| Authorization | `AuthorizationWebFilter`, `ReactiveAuthorizationManager` | Permits or denies resource access |
| Security headers | `HttpHeaderWriterWebFilter` | Writes security headers for browsers/clients |
| CSP | `Content-Security-Policy` header | Restricts origins permitted to load/execute in the page |
| HSTS | `Strict-Transport-Security` header | Instructs browsers to use HTTPS on subsequent visits |
| Session | `WebSession`, `ServerSecurityContextRepository` | Maintains authentication across sessions when the app chooses this model |

### 7.1. CORS Before Authentication: Why Shouldn't OPTIONS Require a Token?

When a browser sends certain cross-origin requests, it issues a preflight first:

```http
OPTIONS /api/orders HTTP/1.1
Origin: https://client.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

A valid preflight normally **carries no Bearer token or login cookie**. If the request is forced through authentication before CORS is processed, the browser can receive a 401 and never send the actual request.

With the configuration in section 5, `CorsWebFilter` checks origin, method, and headers first; if accepted, it can respond directly with the appropriate CORS headers. Only the real `POST /api/orders` carries the Bearer token and passes through authentication/authorization.

Distinguish these cases:

- **Preflight OK:** indicates cross-origin policy permits the request under the checked conditions; does **not** indicate the user is authorized.
- **Preflight 401:** check whether the CORS filter is in the right chain, its filter order, and path matching.
- **Preflight rejected:** origin/method/header is missing from the allowlist or CORS configurations conflict.
- **Non-browser client succeeds while browser is blocked:** CORS is a browser enforcement mechanism; Postman/curl do not enforce browser origin policies.

If using cookies with cross-origin requests and `allowCredentials(true)`, specify explicit trusted origins rather than returning a wildcard `*`. CORS does not replace CSRF, authorization, or the same-origin policy.

### 7.2. CSRF in WebFlux and Deferred Tokens

In browser applications using form login and session cookies, the browser automatically sends credentials to the server. A third-party-controlled page can attempt to trigger state-changing requests to your application. `CsrfWebFilter` validates CSRF tokens on unsafe requests per policy, typically `POST`, `PUT`, `PATCH`, and `DELETE`.

Sample HTML form:

```html
<form method="post" action="/profile">
  <input type="text" name="displayName">
  <input type="hidden" name="_csrf" value="SERVER_RENDERED_TOKEN">
  <button type="submit">Save</button>
</form>
```

In a real system, the value must come from the token issued by Spring Security; **never hard-code it**. In WebFlux, the token is typically exposed as a publisher (such as `Mono<CsrfToken>` in exchange attributes) because loading and generating the token can be **deferred** until subscribed. Templates/handlers must properly fetch or subscribe to the token when rendering forms. For SPAs, align on the token repository, header name, refresh strategy, and version-appropriate BREACH protection.

WebFlux repositories like `WebSessionServerCsrfTokenRepository` or `CookieServerCsrfTokenRepository` store and issue tokens; choose based on your threat model. If using a JavaScript-readable cookie token to echo back in a header, account for `HttpOnly`, cookie scope, XSS, `SameSite`, and token refresh flows.

**Scenario:** `POST /profile` with a valid session but no CSRF token → typically 403 at the CSRF layer, and the controller does not run. `GET /profile` can pass because safe methods do not require a CSRF token under the default matcher. Never use GET to perform state changes just to "bypass CSRF."

Disabling CSRF in the sample API chain is safe only when the API **truly does not trust browser-attached credentials**. Being a JSON or OAuth2 API does not automatically make an endpoint immune to CSRF; how the client authenticates is the deciding factor.

### 7.3. Headers, CSP, and HSTS: Browser-Side Protection

`HttpHeaderWriterWebFilter` emits HTTP headers as configured; several safe headers are applied by default in many Spring Security versions, whereas **CSP requires an explicit policy**.

| Header | Example | Meaning |
|---|---|---|
| `X-Content-Type-Options` | `nosniff` | Reduces MIME sniffing |
| `X-Frame-Options` | `DENY` / `SAMEORIGIN` | Reduces risk of unwanted iframe embedding |
| `Content-Security-Policy` | `default-src 'self'; object-src 'none'` | Restricts content sources in the browser |
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains` | Instructs browser to use HTTPS on subsequent visits |
| `Cache-Control` | `no-cache, no-store,...` depending on response | Reduces caching of sensitive content |

Example response carrying headers:

```http
HTTP/1.1 200 OK
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

This is an illustrative example, not a guarantee these headers are sent on every endpoint. CSP `frame-ancestors` can be used alongside framing policies to mitigate clickjacking. Before enforcing a strict policy in production, deploy CSP Report-Only and inspect browser console/network logs to catch legitimate blocked sources.

**HSTS only takes effect when received by the browser over valid HTTPS.** When TLS terminates at a reverse proxy/load balancer, verify that the backend recognizes the request as HTTPS properly. Accept `Forwarded`/`X-Forwarded-*` headers only from trusted proxies; never allow arbitrary clients to spoof the scheme. Enable `includeSubDomains` only when all relevant subdomains properly support HTTPS.

### 7.4. HTTP Firewall and Requests Rejected Before the Handler

Abnormal-URL attacks can exploit discrepancies in percent-encoding, path delimiters, canonicalization, or path traversal across clients, reverse proxies, routers, and security matchers.

When your deployed Spring Security version provides a WebFlux firewall, it can block invalid requests before the chain proceeds deep into authentication/authorization; HTTP servers and reverse proxies can also reject requests beforehand. Therefore:

1. Identify which layer emitted the 400/rejected response: proxy, Netty/server, reactive firewall, or handler.
2. Inspect the encoded request path before and after intermediaries; avoid logging secrets.
3. Fix the API contract, client encoding, or routing where needed; do not immediately relax the firewall.
4. If a special URL form genuinely must be allowed, test matcher bypasses and multiple URL representations resolving to the same resource.

Carelessly altering URI normalization can cause routing and authorization to evaluate **two different representations of the same resource**.

### 7.5. WebFlux Sessions Are Not `HttpSession`

WebFlux uses `WebSession` and reactive abstractions; the security context can be stored via `WebSessionServerSecurityContextRepository` for browser apps. Browsers return the session cookie on subsequent requests, allowing the repository to restore authentication into the reactive context.

In a stateless API, `NoOpServerSecurityContextRepository` ensures Spring Security does not store context in `WebSession` through that repository; each request must authenticate its token independently. Do not assume the application will never create sessions/cookies anywhere else: a WebFlux handler, gateway, or third-party library might still touch `WebSession`.

Check additionally:

- Session cookies over HTTPS should carry `Secure`, `HttpOnly`, and appropriate `SameSite` attributes according to your browser model.
- Form login and logout need coordinated context storage/clearing, session fixation handling, and CSRF token management.
- For distributed apps, session mechanisms must account for shared storage or switch to tokens fitting the threat model; never hold authentication in static variables.
- `SameSite` helps reduce cross-site request risk but does not replace CSRF tokens across all browsers and scenarios.
- API token paths and browser session paths must be tested independently when multiple chains exist.

## 8. Analyzing Three Typical Scenarios

### Scenario A — Preflight to the API

```mermaid
sequenceDiagram
    actor Browser
    participant Proxy as WebFilterChainProxy
    participant Cors as CorsWebFilter
    participant Auth as AuthenticationWebFilter
    Browser->>Proxy: OPTIONS /api/orders + Origin + Access-Control-Request-Method
    Proxy->>Cors: Select API chain
    alt CORS permitted
        Cors-->>Browser: 200 + Access-Control-Allow-*
        Note over Auth: No authentication needed for preflight
    else Disallowed origin/method/header
        Cors-->>Browser: CORS rejection
    end
```

If OPTIONS still returns 401, do not fix it by removing all authorization. Inspect the CORS filter and policy first.

### Scenario B — Form POST with Session but Missing CSRF

```mermaid
sequenceDiagram
    actor Browser
    participant Proxy as WebFilterChainProxy
    participant Csrf as CsrfWebFilter
    participant Auth as Authentication/Authorization
    participant Handler as POST /profile handler
    Browser->>Proxy: POST /profile + Cookie (missing CSRF)
    Proxy->>Csrf: Browser chain
    Csrf-->>Browser: 403 Forbidden
    Note over Auth,Handler: Handler is never reached
```

In browser configurations, form submissions must include a valid CSRF token. If a token is present yet 403 persists, inspect the token repository, session, request header/parameter names, and access permissions.

### Scenario C — Valid API Bearer Token but Insufficient Authority

Suppose we add the policy:

```java
.pathMatchers(HttpMethod.DELETE, "/api/orders/**")
    .hasAuthority("SCOPE_orders.delete")
```

A request carrying a valid JWT that only holds `SCOPE_orders.read` succeeds authentication and is then denied by authorization, typically returning 403. If the token fails signature/issuer/audience verification per configuration, the request is stopped at authentication, typically returning 401. In claim-based authorization systems, explicitly verify the claim → `GrantedAuthority` mapping.

## 9. Testing WebFlux with WebTestClient

WebFlux uses `WebTestClient`. To test the filter chain inside the application context without opening a network port, bind the client to `ApplicationContext` and apply `SecurityMockServerConfigurers.springSecurity()`.

The following example assumes the demo controller provides these endpoints:

- `GET /api/catalog/items` returning 200.
- `GET /api/orders` returning 200 when permitted.
- `POST /profile` returning 204 when the request is valid.
- `GET /admin/reports` returning 200 when the user has role ADMIN.

You can create minimal handlers in a test application to make these expectations executable tests. The test suite focuses on verifying the security layer; the endpoints listed above must exist before running it.

```java
package example.security;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.*;

@SpringBootTest
class WebFluxSecurityFlowTest {

    @Autowired
    ApplicationContext applicationContext;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(applicationContext)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void browserPostWithoutCsrfReturns403() {
        client.mutateWith(mockUser("lan").roles("USER"))
            .post().uri("/profile")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void browserPostWithCsrfCanReachHandler() {
        client.mutateWith(mockUser("lan").roles("USER"))
            .mutateWith(csrf())
            .post().uri("/profile")
            .exchange()
            .expectStatus().isNoContent();
    }

    @Test
    void anonymousApiIsRejectedWith401() {
        client.get().uri("/api/orders")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void publicApiGetsThroughWithoutJwt() {
        client.get().uri("/api/catalog/items")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void mockedJwtAccessesProtectedApi() {
        client.mutateWith(mockJwt())
            .get().uri("/api/orders")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void normalUserCannotAccessAdminPage() {
        client.mutateWith(mockUser("lan").roles("USER"))
            .get().uri("/admin/reports")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void allowedPreflightHasCorsResponse() {
        client.options().uri("/api/orders")
            .header("Origin", "https://client.example.com")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers", "authorization")
            .exchange()
            .expectStatus().isOk()
            .expectHeader()
            .valueEquals("Access-Control-Allow-Origin",
                         "https://client.example.com");
    }
}
```

`springSecurity()`, `mockUser()`, `mockJwt()`, and `csrf()` come from `spring-security-test`; the project needs the WebFlux test and `spring-security-test` dependencies.

**Distinguishing mocks from real integration tests:** `mockJwt()` injects a mocked JWT authentication into the test, making it suitable for testing endpoint authorization. It **does not verify** JWT signatures, issuer, audience, algorithms, or the behavior of a real `ReactiveJwtDecoder`. To test forged or expired tokens, use a controlled test decoder or run integration tests with actual JWT verification configured.

To minimize reliance on external demo handlers, you can define a minimal controller in test configuration:

```java
@RestController
class DemoEndpoints {

    @GetMapping("/api/catalog/items")
    Mono<ResponseEntity<Void>> catalog() {
        return Mono.just(ResponseEntity.ok().build());
    }

    @GetMapping("/api/orders")
    Mono<ResponseEntity<Void>> orders() {
        return Mono.just(ResponseEntity.ok().build());
    }

    @PostMapping("/profile")
    Mono<ResponseEntity<Void>> updateProfile() {
        return Mono.just(ResponseEntity.noContent().build());
    }

    @GetMapping("/admin/reports")
    Mono<ResponseEntity<Void>> adminReports() {
        return Mono.just(ResponseEntity.ok().build());
    }
}
```

Imports: `org.springframework.web.bind.annotation.*`, `org.springframework.http.ResponseEntity`, `reactor.core.publisher.Mono`. Place the controller inside the appropriate component scan or test context. Mock tests still require compatible Resource Server/JWT decoder bean configuration so the security application context initializes successfully.

### 9.1. Protection Test Matrix for Real Deployments

| Test | Input | Expected outcome / what to prove |
|---|---|---|
| Browser anonymous | `GET /profile` | Form entry point responds with login redirect per configuration |
| Browser missing CSRF | `POST /profile` + valid session, no token | 403, handler does not run |
| Browser valid CSRF | `POST /profile` + valid token and user | Handler is invoked; expected business response |
| User missing role | `GET /admin/reports` + role USER | 403 from authorization |
| API anonymous | `GET /api/orders` | 401 from API entry point; no 302 redirect to login page |
| API invalid JWT | Invalid/expired Bearer | 401 from real JWT verification; test decoder or integration environment |
| API sufficient authority | Valid JWT per policy | Reaches handler, returns business response |
| API missing scope | Valid JWT lacking required authority | 403 |
| Valid preflight | OPTIONS + valid origin/method/headers | CORS handles early and returns appropriate allow headers |
| Unknown origin preflight | OPTIONS + origin not in allowlist | No response permitting cross-origin access |
| Browser CSP | GET HTML page | Designed CSP present, does not break legitimate assets |
| HSTS | HTTPS via trusted proxy | Header appears per policy on real HTTPS responses |
| Abnormal URL | Unnormalized/dangerous encoded URL | Rejected per firewall/server policy |
| Static resource | `GET /assets/app.css`, anonymous | Downloadable, still inspected for corresponding security headers |
| Non-blocking flow | WebFlux endpoint with reactive I/O | Security context is preserved as the pipeline resumes asynchronously |

`WebTestClient` bound to the context is great for testing matchers and filters; it **does not fully simulate** browsers, TLS, reverse proxies, or the URL-decoding behavior of a real HTTP server. HSTS, cookies, CSP, and firewall behavior should also be tested over HTTP(S) in a production-like environment.

## 10. Diagnosing 302, 400, 401, or 403 Errors

Enable scoped logging when needed in development environments:

```properties
logging.level.org.springframework.security=DEBUG
logging.level.org.springframework.security.web.server=TRACE
```

Logger names and log contents vary by version. Correlate the same request/trace ID across the API gateway, WebFlux filters, authentication, and handlers to identify which layer produced the response. Never leave TRACE enabled long-term in production or log raw JWTs/cookies.

| Symptom | Initial suspicion | Verification step |
|---|---|---|
| API returns 302 login page | Browser fallback chain precedes API chain | Check `@Order` and `securityMatcher("/api/**")` |
| `OPTIONS /api/orders` returns 401 | Preflight not handled early by CORS filter | Check `CorsWebFilter`, path, origin, allowed methods, and headers |
| Browser `POST /profile` returns 403 after login | Missing/invalid CSRF token, or insufficient authority | Inspect CSRF repository/handler first, then authorization |
| API has Bearer token but returns 401 | Bad signature, expired, wrong issuer/audience | Inspect `ReactiveJwtDecoder` and authentication failures, not just rules |
| API has valid JWT but returns 403 | Missing `GrantedAuthority`/scope | Check claim → authority mapping and rules |
| `/assets/**` lacks security headers | Resource excluded from security chain or policy skips headers | Check security exclusions and actual response |
| HTTPS backend via proxy lacks HSTS | App perceives request scheme as HTTP | Check TLS termination and trusted forwarded headers |
| 400 on special URLs | Rejected by reverse proxy, HTTP server, or reactive firewall | Compare raw request, decoded path, and rejected request logs |
| Session appears on JWT API | Route hit browser chain or another component used `WebSession` | Check selected chain, session repository, `Set-Cookie`, and gateway |
| Principal is null after async call | Used `SecurityContextHolder` or detached subscribe | Use `ReactiveSecurityContextHolder`/principal in the same reactive pipeline |
| Custom filter runs twice | Both global `WebFilter` bean and added to chain | Check registration sites and `SecurityWebFiltersOrder` |
| ERROR page or forward returns strange response | Security and exception handling run at different layers | Trace error handler/WebFlux exchange and response commit |

When investigating, ask five questions in processing order:

1. Did the request pass the HTTP server, proxy, and firewall checks?
2. Which **SecurityWebFilterChain** did `WebFilterChainProxy` select, and by which matcher?
3. Which WebFilter returned an early response or threw an error?
4. What authentication is in Reactor Context and which authorization rule was evaluated?
5. Was `DispatcherHandler`/the business handler invoked?

**Never use a single HTTP status code to conclude where an error occurred.** For instance, 403 could stem from a missing CSRF token, a user lacking a role, or a business handler explicitly returning Forbidden. Rely on actual filter traces and isolated layer tests to conclude.

## 11. Practice Exercises with Guided Solutions

### Exercise 1 — Trace the Path

Based on the configuration in section 5, predict the chain, key security filters, and outcome for each request:

| Request | Guidance |
|---|---|
| `GET /api/catalog/items` without token | API chain → authorization `permitAll()` → handler |
| `GET /api/orders` without token | API chain → no authentication → `AuthorizationWebFilter`/entry point → 401 |
| `GET /api/catalog/items` with invalid Bearer | Authentication filter can still block with 401 even on a `permitAll()` route |
| `POST /profile` logged in but missing CSRF | Browser chain → `CsrfWebFilter` → 403 |
| `GET /admin/reports` as USER | Browser chain → `AuthorizationWebFilter` → 403 |
| Allowed OPTIONS preflight | API chain → CORS handles and responds, no Bearer required |
| `GET /assets/app.css` anonymous | Browser chain → authorization `permitAll()` → resource handler, security headers can still apply |

### Exercise 2 — Catch a Chain Ordering Bug

Change `@Order(2)` on the browser chain to `@Order(0)`. Re-run `anonymousApiIsRejectedWith401()` and observe how API requests may receive a redirect to form login. Explain why the fallback matcher was selected ahead of the API chain, then restore the proper order.

### Exercise 3 — Observe Reactor Context

Create a reactive endpoint combining two non-blocking publishers, read the authentication name via `ReactiveSecurityContextHolder.getContext()`, and compare it with reading from `SecurityContextHolder.getContext()`. Write a test using `mockJwt()` to verify the correct identity inside the subscribed publisher. Then examine how code using a separate `.subscribe()` loses straightforward context and error propagation.

### Exercise 4 — Test CSP/HSTS Policy

Run WebFlux behind an HTTPS reverse proxy in a test environment. Send requests to browser routes, inspect `Content-Security-Policy` and `Strict-Transport-Security` in the Network tab; try blocking a script outside the allowlist; verify that browsers only trust HSTS over HTTPS. Compare behavior when the proxy forwards vs. does not forward a valid scheme to the backend.

### Exercise 5 — Keep the API Stateless While the Browser Uses Sessions

Write tests confirming valid JWT API requests do not rely on browser cookies and browser login requests use sessions appropriately. Compare `Set-Cookie`, verify CSRF on browser POSTs, and confirm that `NoOpServerSecurityContextRepository` is not a guarantee that the rest of the application will never create a `WebSession`.

## 12. Key Takeaways

- **`WebFilterChainProxy` selects the first matching `SecurityWebFilterChain`**; each chain holds ordered security WebFilters.
- **`securityMatcher` selects the chain, `authorizeExchange` enforces permissions inside the chain**. Do not confuse `permitAll()` with disabling all security.
- **WebFlux stores identity in Reactor Context**; use `ReactiveSecurityContextHolder` or a reactive principal in handlers.
- **CORS must handle preflight before authentication**, while **CSRF remains necessary for browsers using auto-sent credentials**. JSON APIs are not automatically exempt from CSRF.
- **Headers/CSP/HSTS, firewall, authentication, session, and authorization** protect different layers; test real HTTP behavior to know which layer generated a response.
- When mapping back to Servlet, remember the corresponding pairs: `ServerHttpSecurity ↔ HttpSecurity`, `SecurityWebFilterChain ↔ SecurityFilterChain`, `WebFilter ↔ Filter`, `WebFilterChainProxy ↔ FilterChainProxy`. APIs and security contexts between the two stacks are not directly interchangeable.

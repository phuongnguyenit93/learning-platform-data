# Filter Chain Order

## 1. Why does filter order matter for opaque Bearer tokens?

In an **OAuth 2.0 Resource Server (RS)** using **opaque access tokens**, Spring Security must execute steps in clear dependency order:

1. Determine which **SecurityFilterChain** the request passes through.
2. Set up the security context and necessary HTTP protections.
3. Read the `Authorization: Bearer <token>` value from the request.
4. Verify the token via `OpaqueTokenIntrospector` / RFC 7662 with the Authorization Server (AS).
5. Only when the token has been verified, build the `Authentication` and authorities.
6. Authorize based on scope, audience, properly granted roles, tenant, and business ACL.
7. If denied, handle the exception at the right layer, without leaking permissions or returning the wrong semantics.

This order is **not merely a performance detail**. If an authorization filter runs too early, it may observe an unauthenticated `SecurityContext` or untrusted token data. If the exception-handling filter is placed in the wrong spot, HTTP 401/403 can turn into 500, or token-check errors can be swallowed and allow the request through.

In Spring Security Servlet, the filter that reads Bearer tokens is typically **`BearerTokenAuthenticationFilter`**. It does not decode opaque tokens itself; verification behind it may use **`OpaqueTokenAuthenticationProvider`** and **`OpaqueTokenIntrospector`**, sending the token to the AS per **RFC 7662**. With JWTs, the same Bearer filter can still be used, while the verification behind it is typically `JwtAuthenticationProvider` / JWT decoder. Thus **filter order** and **how the token is verified** are two distinct aspects.

This is the **Filter chain order** lesson in the **Bearer token filter** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The learning scope connects opaque/JWT, introspection, scope, audience, expiration, revocation, caching, and fault tolerance in a Spring Boot Resource Server architecture.

### 1.1. Learning objectives

After the lesson, learners can:

- Explain the **three layers of ordering**: Servlet container filters, multiple `SecurityFilterChain`s, and filters inside a chain.
- Describe the relative positions of `SecurityContextHolderFilter`, `BearerTokenAuthenticationFilter`, `AnonymousAuthenticationFilter`, `ExceptionTranslationFilter`, and `AuthorizationFilter`.
- Distinguish `http.securityMatcher(...)`, `authorizeHttpRequests().requestMatchers(...)`, and `@Order`.
- Insert custom filters using `addFilterBefore` / `addFilterAfter` without causing double-registration or authorization bypasses.
- Explain why the **Bearer filter handles its own errors**, while ExceptionTranslationFilter only catches exceptions from downstream filters.
- Organize CORS preflight, CSRF, session/stateless, and authentication at the appropriate level.
- Write integration tests verifying filter order, 200/401/403/503 paths, and chain selection.

## 2. Three easily confused layers of "order"

A Spring Boot web application does not have a single flat list of filters for all requests. There are at least **three ordering mechanisms**:

| Layer | Who orchestrates? | Ordering mechanism | Question to answer |
| --- | --- | --- | --- |
| **A. Servlet container** | Embedded Tomcat/Jetty/Undertow or servlet container | `FilterRegistrationBean`, `@Order` on container filters, registration mappings | Does the Spring Security proxy run before or after external container logging/CORS filters? |
| **B. Multiple security chains** | `FilterChainProxy` | `@Order` / `Ordered` on `SecurityFilterChain` and request matchers | Does `/api/orders/123` enter the API chain or the login chain? |
| **C. Filters within the selected chain** | Spring Security `HttpSecurity` | Filter slots and `addFilterBefore/After/At` | Has Bearer authentication happened before tenant authorization? |

**Important:** `@Order(1)` on a `SecurityFilterChain` bean determines **chain selection priority**, rather than directly moving `BearerTokenAuthenticationFilter` to the top of all filters in the servlet container. Similarly, `addFilterBefore(x, BearerTokenAuthenticationFilter.class)` only inserts x **inside the configured chain**, not choosing a new chain for the request.

### 2.1. Overall diagram

~~~mermaid
flowchart TD
    R["HTTP request"] --> CF["Servlet container filter pipeline"]
    CF --> D["DelegatingFilterProxy: springSecurityFilterChain"]
    D --> FP["FilterChainProxy"]
    FP --> MATCH{"SecurityFilterChain nào match đầu tiên?"}
    MATCH -->|"@Order(1), /api/**"| API["API security filters"]
    MATCH -->|"@Order(2), /web/**"| WEB["Web security filters"]
    MATCH -->|"Fallback"| FALL["Fallback security filters"]
    API --> CONTEXT["SecurityContext & HTTP protections"]
    CONTEXT --> BEARER["BearerTokenAuthenticationFilter"]
    BEARER --> INTROSPECT["OpaqueTokenIntrospector / AS"]
    INTROSPECT --> ANON["AnonymousAuthenticationFilter"]
    ANON --> EX["ExceptionTranslationFilter"]
    EX --> AUTHZ["AuthorizationFilter"]
    AUTHZ --> APP["Controller / business ACL"]
~~~

The diagram is a **conceptual model**, not a promise that every deployment has these exact filters. The set of filters depends on Spring Security version, CORS/CSRF/session config, enabled authentication mechanisms, and custom filters. For example, `AnonymousAuthenticationFilter` may still run when Bearer authentication succeeds, yet it does not overwrite an existing `Authentication`.

### 2.2. The filter chain runs in order both going in and unwinding out

Each Servlet `Filter` can perform work **before** and **after** `chain.doFilter(request,response)`:

~~~java
public void doFilter(
        ServletRequest request,
        ServletResponse response,
        FilterChain chain) throws IOException, ServletException {
    // Trước các filters/controller downstream.
    long started = System.nanoTime();
    try {
        chain.doFilter(request, response);
    } finally {
        // Sau khi downstream hoàn tất hoặc ném exception.
        recordElapsed(System.nanoTime() - started);
    }
}
~~~

Therefore, you cannot look only at code running in `finally` and conclude that filter "sits after authorization". **The filter's position in the list** determines the inbound sequence; the part after `chain.doFilter` runs on unwind, in reverse order.

## 3. Servlet container and `DelegatingFilterProxy`

Spring Security is typically wired into the servlet filter pipeline via **`DelegatingFilterProxy`** with target bean name `springSecurityFilterChain`. This proxy delegates processing to the Spring Security bean **`FilterChainProxy`**.

~~~text
Servlet container
  - outside-security logging/CORS/custom filter (nếu đăng ký)
  - DelegatingFilterProxy("springSecurityFilterChain")
      - FilterChainProxy
          - SecurityFilterChain được chọn
  - downstream servlet/MVC
~~~

### 3.1. Why is the proxy needed?

The Servlet container knows about filter registration; Spring Security knows about beans, dependency injection, `RequestMatcher`, security context, and multiple security chains. `DelegatingFilterProxy` is the bridge between the two systems.

One of `FilterChainProxy`'s key jobs is coordinating with mechanisms like `HttpFirewall`, cleaning up `SecurityContext` properly per request lifecycle, and invoking the **security filters of the selected chain**. Do not replace the proxy with a custom Bearer-reading filter unless genuinely building a new authentication integration and fully understanding those responsibilities.

### 3.2. Can a container filter running before Security read the principal yet?

Suppose a logging `Filter` is called by the container **before** `DelegatingFilterProxy`:

~~~text
LoggingFilter.before()
    SecurityContextHolder.getContext().getAuthentication() -> chưa chắc có

DelegatingFilterProxy
    BearerTokenAuthenticationFilter -> principal được xác minh
    AuthorizationFilter -> kiểm quyền

LoggingFilter.after()
    SecurityContext có thể đã được cleanup khi quay ra
~~~

**Do not rely on an out-of-container log filter's ordering** to capture the verified `Authentication`. If user/tenant identity is needed for auditing, prefer hooks inside Spring Security or the business layer after authentication, with policy-compliant access/retention.

### 3.3. Spring Boot auto-registers `Filter` beans

When a class implementing `jakarta.servlet.Filter` is declared `@Component` or `@Bean`, Spring Boot may **register it as a Servlet container filter**. If you also add **that same instance** to `HttpSecurity.addFilterAfter(...)`, it can execute **twice** at two different positions!

Consequences:

- Logs requests twice, increases latency, or leaks data into another logger.
- Filter sees the principal on one pass but not the other.
- Tenant/authorization checks execute out of order.
- `OncePerRequestFilter` may skip the second execution via its marker, tricking the author into thinking the filter ran at the desired security slot.

**Better option:** a custom security filter should not be a container filter bean if DI is not needed. If it must be a Spring bean, use `FilterRegistrationBean` with `setEnabled(false)` so it is only inserted via `HttpSecurity`; concrete examples follow later.

## 4. `FilterChainProxy` selects a chain: "first matching wins"

With multiple `SecurityFilterChain`s, Spring Security **iterates in priority order**, picking the **first chain whose matcher matches**. Chains are not combined.

Example:

~~~text
@Order(1) securityMatcher("/api/admin/**")    -> Admin API chain
@Order(2) securityMatcher("/api/**")          -> Standard Bearer API chain
@Order(3) default matcher                     -> Fallback chain
~~~

| Request | Selected chain |
| --- | --- |
| `GET /api/admin/reports` | Admin chain (1) |
| `GET /api/orders/123` | Standard API chain (2) |
| `POST /api/orders/123` | Standard API chain (2) |
| `GET /actuator/health` | Fallback chain (3) if no dedicated matcher |
| `GET /web/login` | Fallback chain (3) if only these three chains exist |

### 4.1. Specific chains must come before broad chains

**Right:**

~~~text
@Order(1) /api/admin/**
@Order(2) /api/**
~~~

**Wrong:**

~~~text
@Order(1) /api/**
@Order(2) /api/admin/**
~~~

In the wrong configuration, `/api/admin/users` already matches `/api/**` at the first slot; **the Admin chain is never even evaluated** for that request.

### 4.2. `securityMatcher` differs from `requestMatchers`

Two DSLs with similar names yet different meanings:

~~~java
http.securityMatcher("/api/**")       // Chain áp dụng cho request nào?
    .authorizeHttpRequests(auth -> auth
        .requestMatchers(HttpMethod.GET, "/api/orders/**")
            .hasAuthority("SCOPE_orders.read")
        .anyRequest().denyAll());     // Quyền nào áp dụng trong chain đó?
~~~

- `securityMatcher(...)` **scopes the entire SecurityFilterChain**.
- `authorizeHttpRequests().requestMatchers(...)` chooses **authorization rules** for requests already inside the chain.
- `@Order` on the chain determines the **order in which chains are evaluated**.

Merely declaring `requestMatchers("/api/**")` inside a chain with a default matcher **does not create a separate chain for the API**. Conversely, setting `securityMatcher("/api/**")` without a fallback chain can leave other routes **unprotected by Spring Security** if no chain matches.

### 4.3. No matching chain is a clear risk

Per official Spring Security documentation, if **no SecurityFilterChain matches**, the request is not protected by Spring Security. This differs from **a chain matching yet authorization returning deny**.

**Have a fail-closed fallback chain** for unclassified routes, rather than hoping "Spring will probably deny it automatically" when a security matcher is missed.

### 4.4. `@Order` does not turn authentication into authorization

A properly selected chain can still be misconfigured:

~~~java
http.securityMatcher("/api/**")
    .authorizeHttpRequests(auth -> auth
        .anyRequest().permitAll());
~~~

With `permitAll`, requests can be allowed without valid Authentication. Having the Bearer filter in the chain **does not mean the endpoint requires a token**. Rules like `authenticated()`, scope/authority, or other appropriate conditions are required.

## 5. Order of security filters within a chain

Exact ordering is determined by Spring Security based on **filter slots**, authentication/authorization config, and enabled DSLs. A typical Bearer/opaque chain has these relative layers:

~~~text
[Bắt đầu SecurityFilterChain]
    SecurityContextHolderFilter       // thiết lập SecurityContext
    HeaderWriterFilter                // response security headers
    CorsFilter                        // nếu bật CORS tại security layer
    CsrfFilter                        // nếu bật CSRF
    LogoutFilter                      // khi có logout config
    ... (những filter được cấu hình khác)
    BearerTokenAuthenticationFilter   // trích token + xác minh opaque/JWT
    RequestCacheAwareFilter
    SecurityContextHolderAwareRequestFilter
    AnonymousAuthenticationFilter     // nếu chưa có principal, đặt anonymous
    ExceptionTranslationFilter        // bắt exceptions từ downstream
    AuthorizationFilter               // enforce authorizeHttpRequests
    [Controller/servlet]
~~~

**This is not a fixed list across all versions.** For example, CSP/headers, sessions, CSRF, CORS, authentication mechanisms, and custom filters can alter the filter set; names/slots also change across Spring Security releases. Rely on **official docs and runtime inspection** to verify when ordering relationships are a security requirement.

### 5.1. Five most important relationships

| Relationship | Why is it needed? |
| --- | --- |
| **SecurityContext initialization before Bearer auth** | Provides the context to store authentication results for the right request |
| **CORS preflight processed before requiring Bearer auth** | Browser OPTIONS preflight usually carries no access token |
| **Bearer authentication before Anonymous fallback** | Valid principal is set before anonymous is considered |
| **Bearer authentication before AuthorizationFilter** | `SCOPE_orders.read` rules must see verified authorities |
| **ExceptionTranslationFilter wraps downstream permission checks** | `AccessDeniedException` can be translated into an appropriate response |

### 5.2. Do not memorize a list and extrapolate every exception

For instance, `ExceptionTranslationFilter` normally appears **after** `BearerTokenAuthenticationFilter`. It can catch `AccessDeniedException` thrown downstream by `AuthorizationFilter`, yet **does not automatically catch every exception thrown upstream by the Bearer filter**.

The Bearer filter has its **own authentication failure handling** (authentication failure handler / authentication entry point). This is why understanding the **call stack and catch points** matters more than a single filter-order diagram.

## 6. Where does `BearerTokenAuthenticationFilter` sit in opaque authentication?

`BearerTokenAuthenticationFilter` is responsible for **identifying the bearer credential**, turning it into an authentication request, and delegating to Spring's AuthenticationManager. With opaque token config, the provider calls `OpaqueTokenIntrospector` to query the AS and build principal/authorities.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant P as FilterChainProxy
    participant F as BearerTokenAuthenticationFilter
    participant M as AuthenticationManager
    participant O as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant AZ as AuthorizationFilter / ACL
    C->>P: GET /api/orders/123, Bearer T1
    P->>F: Chọn chain phù hợp
    F->>M: BearerTokenAuthenticationToken(T1)
    M->>O: Authenticate bearer token
    O->>I: introspect(T1)
    I->>AS: POST token=T1, RS credentials
    AS-->>I: active=true, scope, aud, exp,...
    I-->>O: OAuth2AuthenticatedPrincipal
    O-->>F: BearerTokenAuthentication
    F->>AZ: Continue chain + SecurityContext
    AZ-->>C: Quyết định theo scope/ACL
~~~

### 6.1. Receiving the Bearer token is not verifying the token

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_illustrative_random_value
~~~

A token with **valid-looking syntax** can still:

- Not exist at the AS.
- Be `revoked`.
- Be past `exp`.
- Be issued for Payments audience instead of Orders.
- Lack scope `orders.read`.
- Be bound to a different DPoP key/certificate.

Thus, after `BearerTokenAuthenticationFilter` reads the header, trusted principals must never be created solely from **token prefixes** or random strings.

### 6.2. Opaque and JWT: same Bearer filter position, different verifier

| Mechanism | Bearer credential extraction | Verifying component | Revocation/caching |
| --- | --- | --- | --- |
| **Opaque access token** | `BearerTokenAuthenticationFilter` | `OpaqueTokenAuthenticationProvider` → `OpaqueTokenIntrospector`/RFC 7662 | Depends on AS state, RS positive cache TTL, and revoke propagation |
| **JWT access token** | `BearerTokenAuthenticationFilter` | `JwtAuthenticationProvider` → `JwtDecoder` and validators | Usually offline verification; early revocation requires extra mechanisms |

**Do not conclude that JWT "is checked after the Bearer filter while opaque is checked before".** Both use authentication providers invoked inside the flow triggered by the Bearer filter; the difference is **how the token is verified**.

### 6.3. When the request carries no Bearer token

If there is no Bearer credential, the Bearer filter **typically lets the request continue down the chain** so other mechanisms/authorization rules decide:

~~~text
GET /api/orders/123
Authorization header: absent

BearerTokenAuthenticationFilter:
    no Bearer token -> continues

AnonymousAuthenticationFilter (nếu bật):
    marks anonymous context if none exists

AuthorizationFilter:
    GET /api/orders/** needs SCOPE_orders.read -> deny

Exception handling:
    unauthenticated request -> usually 401 Bearer challenge
~~~

This does not mean the filter "forgot to require login". The **authentication filter** verifies credentials when present; **`AuthorizationFilter`** enforces whether credentials are required.

### 6.4. Malformed Bearer headers

Situations:

~~~text
Authorization: Bearer
Authorization: Bearer token1 token2
Authorization: Bearer <unexpected characters>
Authorization: Bearer tokenA (with another token in query/form)
~~~

Depending on `BearerTokenResolver` and RFC 6750 semantics, requests may be rejected before calling introspection. **Do not "fix" by parsing the header manually to take the first part** or ignoring the second credential. When multiple Bearer transmission methods appear in one request, RFC 6750 states clients **must not use more than one method**; configurations enabling form/query must be evaluated cautiously.

### 6.5. `BearerTokenResolver` is an extension point, not an authorization mechanism

Spring uses a resolver to locate the token, typically from the Authorization header. A custom resolver can be configured for special protocols, yet:

- Only read tokens from **trusted** locations.
- Never pick unverified input when multiple tokens compete.
- Never put tokens in URLs for easier debugging (queries easily leak into logs).
- Never treat the resolver obtaining a token as meaning the token is active.
- Never automatically accept DPoP-bound tokens as Bearer if the endpoint requires proof.

The resolver should handle **credential location/syntax**, while `OpaqueTokenIntrospector` and token validators handle **token validity/permissions**.

## 7. `SecurityContextHolderFilter` and the per-request context principle

After successful authentication, Spring Security places `Authentication` into `SecurityContext` so downstream components can inspect it.

~~~text
Request A (token user-42):
    SecurityContext -> authenticated user-42

Request B (no token):
    SecurityContext must NOT inherit user-42 from Request A
~~~

### 7.1. Why do context initialization and cleanup need exact placement?

Servlet threads can be **reused** across multiple requests. If a custom filter sets `SecurityContextHolder.getContext().setAuthentication(...)` itself without using proper lifecycle/cleanup mechanisms, it can cause **principal leaks** between requests.

Usually let Spring Security manage authentication, context propagation, and cleanup. When custom authentication is required, use `SecurityContextHolderStrategy` / appropriate `AuthenticationManager`/providers, never setting a "global current user" from request headers.

### 7.2. Stateless does not mean no SecurityContext

With a Bearer API:

~~~java
http.sessionManagement(session -> session
    .sessionCreationPolicy(SessionCreationPolicy.STATELESS));
~~~

This instructs not using HTTP sessions to persist SecurityContext. Nevertheless, **a SecurityContext still exists for the scope of the current request** so `AuthorizationFilter` and controllers can read the verified principal.

In other words:

~~~text
stateless  !=  no authentication
stateless  !=  no SecurityContext during request
stateless  !=  token revocation is automatically immediate
~~~

### 7.3. Thread/async context

`@Async` tasks, background executors, and Reactor contexts have their own propagation mechanisms. Do not arbitrarily use a request's `SecurityContext` on another thread without designing propagation/safety. Specifically, never store raw Bearer tokens in a ThreadLocal and forget to clear them.

A custom filter performing logging/auditing at the end of a request must respect **Servlet async dispatch and error dispatch**; `OncePerRequestFilter` has related hooks and behavior by dispatch type. Do not assume "once per request" always means once across all async/error lifecycles in every configuration.

## 8. `AnonymousAuthenticationFilter`: why does it sit after authentication filters?

`AnonymousAuthenticationFilter` supplies an `AnonymousAuthenticationToken` **when no Authentication exists yet** in the context. It serves consistency across authorization components, not proof of a real logged-in user.

~~~text
Valid opaque Bearer -> authentication present
AnonymousAuthenticationFilter -> does not replace it

Missing Bearer -> authentication absent
AnonymousAuthenticationFilter -> supplies anonymous auth
AuthorizationFilter -> evaluates policy
~~~

### 8.1. An anonymous principal is not token validation success

Code like:

~~~java
Authentication auth = SecurityContextHolder.getContext().getAuthentication();
if (auth != null) {
    allow();
}
~~~

is **wrong** if used for authorization: `auth != null` can also be anonymous.

Even `auth.isAuthenticated()` must not be a hand-rolled business permission condition ignoring authentication type, because anonymous authentication can hold an authenticated flag per interface contract. Use `authorizeHttpRequests().authenticated()`, `hasAuthority(...)`, or `AuthenticationTrustResolver`/authorization managers designed to distinguish anonymous properly.

### 8.2. When should a custom filter reading the principal run?

If logging the **auth result after the Bearer filter finishes**, you can place a custom filter **after BearerTokenAuthenticationFilter**. However:

- It may not yet see `AnonymousAuthenticationFilter` if placed right after Bearer.
- It **does not run** if the Bearer filter halts the request due to an invalid token without invoking downstream.
- It may run before authorization, so it does not yet know whether the request will be permitted or denied.
- If it throws an exception **before** `ExceptionTranslationFilter`, it is not caught by ExceptionTranslationFilter by default.

Complete request auditing usually requires **hooks on authentication success/failure, access-denied handlers, and business audits**, rather than expecting a single filter right after Bearer to accurately record every outcome.

### 8.3. Why not manually put Anonymous before Bearer?

Spring Security already manages relative slots. Manually moving core filters by creating replacement instances can cause the framework to see anonymous authentication too early, breaking authentication provider/custom filter strategies or error paths. **Do not adjust core filter order to fix a 403 when the true cause is scope/ACL.**

## 9. `ExceptionTranslationFilter`: catching exceptions in the right place yields the desired 401/403

`ExceptionTranslationFilter` bridges **`AuthenticationException` / `AccessDeniedException` from downstream** to HTTP responses. It does not verify opaque tokens itself and does not know whether a token has `active:true`.

### 9.1. It only catches exceptions from its own `chain.doFilter`

Conceptual logic:

~~~java
try {
    chain.doFilter(request, response);  // Chạy filters/controller phía SAU
} catch (AuthenticationException ex) {
    authenticationEntryPoint.commence(request, response, ex);
} catch (AccessDeniedException ex) {
    if (isAnonymousOrInsufficientAuthentication()) {
        authenticationEntryPoint.commence(request, response, ...);
    } else {
        accessDeniedHandler.handle(request, response, ex);
    }
}
~~~

**This is illustrative pseudocode, not verbatim source code.** Exact anonymous/remember-me/entry-point conditions, saved requests, and certain exception paths depend on the Spring Security version.

### 9.2. The Bearer filter handles its own errors

Typical relationship:

~~~text
BearerTokenAuthenticationFilter
  - parse/resolve token
  - AuthenticationManager.authenticate(...)
  - nếu AuthenticationException:
      its authentication failure handling -> Bearer entry point
      do not continue downstream

  - nếu thành công:
      continue ->
        ...
        ExceptionTranslationFilter
          try ->
            AuthorizationFilter
            Controller
          catch AccessDeniedException/AuthException from downstream
~~~

Therefore, saying "`ExceptionTranslationFilter` catches all invalid-token errors thrown by the Bearer filter" is **incorrect in the typical call stack**. The Bearer filter runs its own failure path. This also explains why inserting a filter at the wrong position can break error translation.

### 9.3. Signs of a misplaced filter

Suppose a custom tenant filter stands **before** `ExceptionTranslationFilter`:

~~~text
CustomTenantFilter
  -> throws AccessDeniedException
  -> ExceptionTranslationFilter chưa được gọi
  -> không có catch của ExceptionTranslationFilter
  -> request có thể thành lỗi 500 hoặc đi qua error handling khác
~~~

If you want a custom filter to **throw `AccessDeniedException` and have ExceptionTranslationFilter catch it**, it must **run downstream of ExceptionTranslationFilter** in the chain, e.g., a slot between `ExceptionTranslationFilter` and `AuthorizationFilter` per tested config. However, for tenant/business ACLs, **`AuthorizationManager`/Method Security is usually a better choice** than adding custom filters.

### 9.4. Do not "rescue" errors by swallowing exceptions

Anti-pattern:

~~~java
try {
    performTokenOrTenantValidation();
} catch (RuntimeException ex) {
    log.warn("validation failed; continuing");
}
chain.doFilter(request, response);
~~~

If validation is mandatory, continuing the request can **fail open**. The right approach is classifying the error, denying safely, using the corresponding handler/entry point, and keeping enough operational data to investigate **without logging raw tokens**.

### 9.5. Distinguishing 401 and 403

| Situation | Usually appropriate response | Deciding layer |
| --- | --- | --- |
| No bearer token on protected route | HTTP 401 Bearer challenge | Authorization + entry point |
| Bearer token inactive/expired/revoked | HTTP 401 `invalid_token` | Bearer authentication failure |
| Active token, missing `orders.write` | HTTP 403 `insufficient_scope` | Authorization/AccessDeniedHandler |
| Active token, wrong tenant/ownership | HTTP 403 or 404 per policy | Business authorization |
| AS introspection unavailable | Fail closed, possibly HTTP 503 per error contract | Authentication dependency/error handler |
| Wrong RS caller credentials during introspection | Fail closed, integration error, do not assume token revoked | Authentication dependency/operations |

The exact HTTP status during an AS outage depends on the framework/custom exception translation; **do not claim Spring always returns 503 by default**. Test against the deployed version and `AuthenticationEntryPoint`/error handler.

## 10. `AuthorizationFilter` needs to see a verified Authentication

`AuthorizationFilter` is one of the security filters enforcing `authorizeHttpRequests(...)`. Its typical position is **after authentication and ExceptionTranslationFilter** so it has the principal and proper rejection path.

~~~java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET, "/api/orders/**")
        .hasAuthority("SCOPE_orders.read")
    .requestMatchers(HttpMethod.POST, "/api/orders/**")
        .hasAuthority("SCOPE_orders.write")
    .anyRequest().denyAll()
);
~~~

If the token is valid yet only has `orders.read`:

~~~text
BearerTokenAuthenticationFilter:
    introspection active=true, scope=orders.read
    SecurityContext <- Authentication with SCOPE_orders.read

AuthorizationFilter:
    POST /api/orders/123 requires SCOPE_orders.write
    missing -> throw AccessDeniedException

ExceptionTranslationFilter:
    catches downstream AccessDeniedException
    -> access denied response, often 403
~~~

### 10.1. Authentication differs from business authorization

Even when the GET rule passes, the user still needs permission on the specific order:

~~~java
@GetMapping("/api/orders/{orderId}")
public OrderDto getOrder(@PathVariable String orderId,
                         Authentication authentication) {
    return orderService.findVisibleOrder(orderId, authentication);
}
~~~

The service must check ownership, tenant, order visibility, and business constraints. `Scope=orders.read` is not permission to read **every order**.

### 10.2. Rule ordering inside `authorizeHttpRequests`

**Beyond filter chain order**, matcher order within authorization rules also matters. A broad rule can intercept requests before a narrow rule if ordered wrongly:

~~~java
// Dễ sai: rule /api/** có thể được áp trước rule admin bên dưới.
.requestMatchers("/api/**").authenticated()
.requestMatchers("/api/admin/**").hasAuthority("SCOPE_admin")
~~~

Place specific rules before broad rules, or split out an admin chain with higher-priority `securityMatcher`. Test GET/POST/DELETE and admin paths, not just one HTTP 200 on a common endpoint.

### 10.3. `AuthorizationFilter` is not the final filter in every application

A custom filter may be placed after it; MVC/controllers also have interceptors and method security. Do not rely on "filter authorization probably checked everything" to skip data/tenant checks. A request passing `AuthorizationFilter` can still be denied at the service layer; let exceptions flow through a trusted error pipeline and never log sensitive data.

## 11. Sample Spring Boot config: a Bearer API with fail-closed fallback

In the Servlet stack, opaque Resource Servers typically use properties:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

These three properties configure the **RS calling the AS**. `client-id` here is not the original OAuth client's `client_id`, and the secret must not go into source control or HTTP logs.

Compatible Java 17+ and Spring Security Servlet DSL example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain bearerApi(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // Chỉ phù hợp khi API không dựa vào cookie/session để auth.
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()));

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain defaultDeny(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/actuator/health").permitAll()
            .anyRequest().denyAll());
        return http.build();
    }
}
~~~

**Notes on the example:**

- For `/api/**`, Spring creates a chain with Bearer authentication via `oauth2ResourceServer().opaqueToken(...)`. No need to write `BearerTokenAuthenticationFilter` manually.
- Only GET and POST match the routes listed in the example; PUT/PATCH/DELETE hit `denyAll` until explicit policies exist.
- The fallback permits one illustrative health endpoint and denies other routes. Production requires dedicated policies for Actuator, metrics/readiness, and network access.
- CSRF **may only be disabled** on API chains that truly do not rely on auto-sent cookies/sessions for authentication. Applications combining browser login/sessions may require CSRF in another chain.
- Rules **do not yet check business ACLs** and **do not yet configure custom issuer/audience validators**. An AS–RS contract or validating introspector wrapper is needed.
- `@Order(1)` / `@Order(2)` sit on **SecurityFilterChain beans**, not shifting the Bearer filter inside the container.

### 11.1. Translating design into rules

| Request | Chain | Authentication | Authorization |
| --- | --- | --- | --- |
| GET `/api/orders/123` + `orders.read` | Bearer API | Opaque introspection | Permitted after ACL |
| GET `/api/orders/123`, no token | Bearer API | No valid Bearer | 401, no scope |
| POST `/api/orders/123` + `orders.read` | Bearer API | Active token | 403 due to missing `orders.write` |
| PUT `/api/orders/123` + `orders.write` | Bearer API | May verify | `denyAll` as no PUT rule exists |
| GET `/actuator/health` | Fallback | No Bearer required | Permits selected health endpoint |
| GET `/secret/debug` | Fallback | Per fallback chain | `denyAll` |

A fallback chain with `denyAll` makes "no permissions granted outside the list" clearer than having no matching chain at all.

### 11.2. Is `authenticated()` needed before `hasAuthority`?

Usually there is no need to put:

~~~java
.anyRequest().authenticated()
~~~

before checking `hasAuthority("SCOPE_orders.read")`. The authority check already requires the principal to hold that authority, and anonymous typically does not. Putting an overly broad `authenticated()` rule before scope-specific rules can **allow active tokens that lack scopes**.

**Specific rules first, general rules after**, preferring `denyAll` by default for sensitive areas.

## 12. Multiple `SecurityFilterChain`s: Admin, Orders, and Web UI

Suppose a system shares one Spring Boot process with three areas:

- `/api/admin/**`: sensitive admin endpoints.
- `/api/**`: REST API using opaque Bearer.
- `/web/**`: cookie/session login UI.

A **properly ordered** configuration might look like:

~~~java
@Bean
@Order(1)
SecurityFilterChain adminApi(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/admin/**")
        .sessionManagement(s -> s.sessionCreationPolicy(
            SessionCreationPolicy.STATELESS))
        .csrf(AbstractHttpConfigurer::disable)
        .authorizeHttpRequests(a -> a
            .anyRequest().hasAuthority("SCOPE_admin.manage"))
        .oauth2ResourceServer(o -> o.opaqueToken(Customizer.withDefaults()));
    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/**")
        .sessionManagement(s -> s.sessionCreationPolicy(
            SessionCreationPolicy.STATELESS))
        .csrf(AbstractHttpConfigurer::disable)
        .authorizeHttpRequests(a -> a
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(o -> o.opaqueToken(Customizer.withDefaults()));
    return http.build();
}

@Bean
@Order(3)
SecurityFilterChain fallback(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(a -> a.anyRequest().denyAll());
    return http.build();
}
~~~

Imports match the previous example and each method belongs in a valid `@Configuration` class. **The sample does not yet configure Web UI login; fallback deny all is intentional.** If `/web/**` exists, create a session/form-login chain **before fallback**, enable appropriate CSRF/cookie protections, and test `@Order`.

### 12.1. Does admin scope enforce Bearer on all admin routes?

In the Admin chain, `anyRequest().hasAuthority("SCOPE_admin.manage")` requires the authority granted from a valid token. Without a token, the request lacks the authority and is rejected.

Still, a token with `SCOPE_admin.manage` must pass issuer/audience/expiration, possibly MFA/step-up, tenant/admin policies, and high-risk auditing. Scope alone does not replace all administrative requirements.

### 12.2. What if the Admin chain sits after the Orders chain?

~~~text
@Order(1) /api/**
@Order(2) /api/admin/**

GET /api/admin/users -> /api/** matches first
                        -> Admin chain never runs
~~~

If the Orders chain had `.anyRequest().authenticated()`, an ordinary token could even reach admin endpoints. This is a **chain selection vulnerability**, not an opaque token encoding issue.

### 12.3. Overly broad custom matcher

A high-priority `securityMatcher("/**")` can block **all** chains after it. Test both the **route table** and **order** whenever adding a new chain.

Do not rely on method declaration order in Java; use `@Order` or an explicit ordering mechanism supported by the framework.

### 12.4. Web UI and REST API do not necessarily share security policies

Two chains can share AS config/helpers architecturally. Yet a session-login chain and a REST Bearer chain have **different CSRF/session/CORS needs**. Do not copy `csrf.disable()` and `STATELESS` from the API to the web UI without evaluating.

## 13. Inserting custom filters: `addFilterBefore`, `addFilterAfter`, `addFilterAt`

Spring Security provides APIs to position custom filters relative to built-in filter slots:

| API | Purpose | Notes |
| --- | --- | --- |
| `addFilterBefore(custom, Anchor.class)` | Runs custom **before** anchor | Choose anchor matching the needed position/auth state |
| `addFilterAfter(custom, Anchor.class)` | Runs custom **after** anchor | Do not assume exceptions are already handled |
| `addFilterAt(custom, Anchor.class)` | Places custom **at the same position** as anchor | **Does not guarantee relative order** with other filters in the same slot |
| DSL `oauth2ResourceServer(...)` | Sets up standard Bearer authentication | Prefer DSL over creating core filters manually |
| Custom `OpaqueTokenIntrospector` | Adds token-level validation | Better than a filter that "re-introspects" |
| `AuthorizationManager`/Method Security | Checks business/tenant permissions | Usually better than custom authorization filters |

### 13.1. Rules for choosing filter placement

Before adding a filter, ask:

1. Does it need to read **pre-authentication request metadata** or the verified principal?
2. Must it run on **all requests**, or only requests with valid tokens?
3. Does it **throw AuthenticationException/AccessDeniedException**?
4. Does it need to know the **final authorization outcome**?
5. Must it run before or after CORS/CSRF?
6. Does it belong only to the API chain or also Web UI?

If a verified principal is needed, do not place before `BearerTokenAuthenticationFilter`. If it throws `AccessDeniedException` and needs `ExceptionTranslationFilter` to catch it, it must run **downstream** of ExceptionTranslationFilter. To audit authentication failures too, a post-Bearer filter is not enough.

### 13.2. Why is `addFilterAt` risky?

~~~java
http.addFilterAt(myReplacementFilter, BearerTokenAuthenticationFilter.class);
~~~

This is **not** a generally safe way to say "run after Bearer". Per Spring Security, when multiple filters share a slot, **relative order is not guaranteed**. It can cause duplicate/ambiguous authentication. Use `addFilterAt` only when intentionally replacing/customizing a core filter; usually `oauth2ResourceServer` config or a custom `OpaqueTokenIntrospector` is sufficient.

## 14. Custom audit filter after Bearer: sample code and limits

Example filter that only logs an event noting Bearer authentication completed, **without granting or denying requests itself**:

~~~java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.servlet.HandlerMapping;

import java.io.IOException;

public final class SafeBearerAuditFilter extends OncePerRequestFilter {
    private static final Logger log =
        LoggerFactory.getLogger(SafeBearerAuditFilter.class);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        Authentication auth =
            SecurityContextHolder.getContext().getAuthentication();

        boolean verifiedBearer = auth instanceof BearerTokenAuthentication;

        try {
            chain.doFilter(request, response);
        } finally {
            Object pattern = request.getAttribute(
                HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
            String route = (pattern instanceof String)
                ? (String) pattern : "unmatched";

            log.info("bearer_verified={} method={} route={} status={}",
                verifiedBearer, request.getMethod(),
                route, response.getStatus());
        }
    }
}
~~~

Insert into the API chain after the Bearer authentication filter:

~~~java
import org.springframework.security.oauth2.server.resource.web.authentication.BearerTokenAuthenticationFilter;

// Nằm trong phương thức cấu hình HttpSecurity của API chain:
http
    .oauth2ResourceServer(o -> o.opaqueToken(Customizer.withDefaults()))
    .addFilterAfter(
        new SafeBearerAuditFilter(),
        BearerTokenAuthenticationFilter.class);
~~~

The example class **has no `@Component` / `@Bean`**, because we only want to register the instance in the configured SecurityFilterChain.

### 14.1. What this filter can do

- After successful Bearer authentication, observes `BearerTokenAuthentication` in context.
- Does not log raw tokens, `getCredentials()`, or principal attributes.
- Can log route templates from MVC after downstream runs if mapping occurred.
- Can measure timing/build correlation events when adding a trusted request ID.

### 14.2. What this filter cannot promise

- Invalid tokens are handled by the Bearer filter, which halts the chain **before the audit filter runs**, so it cannot capture all 401s via this hook.
- It sees verified authentication, yet cannot reliably know the final authorization outcome **before** `chain.doFilter`.
- During exception/error dispatches, `response.getStatus()` in `finally` may not yet be the final HTTP status.
- A `permitAll` request can pass without a Bearer context; `verifiedBearer=false` is not necessarily an error.
- It does not replace formal security auditing or business ACLs.

If full success/failure telemetry is required, combine **authentication failure handling**, `AccessDeniedHandler`, event listeners, and business auditing; do not move authorization logic into a logging filter just to "catch every path".

### 14.3. Where should tenant authorization live?

If a custom filter genuinely needs to throw `AccessDeniedException` and be handled by Spring `ExceptionTranslationFilter`, it must sit **after ExceptionTranslationFilter in the execution sequence**. In common orderings:

~~~java
http.addFilterAfter(
    tenantAuthorizationFilter,
    ExceptionTranslationFilter.class);
~~~

This filter sits downstream of ExceptionTranslationFilter; if it throws `AccessDeniedException`, ExceptionTranslationFilter can catch it from `chain.doFilter(...)`. **Test runtime order** and behavior for your security chain/version.

Nevertheless, **prefer `AuthorizationManager`, `@PreAuthorize`, and service-level ACLs** for tenant/record rights. A filter relying only on client-sent `X-Tenant-ID` without matching verified claims/ownership is a BOLA/IDOR vulnerability.

## 15. Avoiding double registration of custom filters in Spring Boot

Anti-pattern:

~~~java
@Component // Có thể bị auto-register như Servlet container Filter.
public class TenantFilter extends OncePerRequestFilter {
    // ...
}

// Đồng thời thêm chính bean vào Spring Security chain:
http.addFilterAfter(tenantFilter, BearerTokenAuthenticationFilter.class);
~~~

Then the filter can execute at both:

~~~text
Servlet container TenantFilter
  -> DelegatingFilterProxy
      -> Spring Security chain TenantFilter
  -> Controller
~~~

**Executing twice at two different layers** can cause ordering bugs, higher latency, duplicate logs, or bypassed checks if the filter relies on unpopulated state. With `OncePerRequestFilter`, the "already filtered" marker sometimes tricks authors into thinking the filter ran in the right slot even though that invocation was skipped.

### 15.1. Approach 1: do not register the custom filter as a bean

If dependency injection is not needed:

~~~java
http.addFilterAfter(
    new SafeBearerAuditFilter(),
    BearerTokenAuthenticationFilter.class);
~~~

No `@Component`, no standalone `@Bean`. The filter is added solely to the **chain you explicitly configure**.

### 15.2. Approach 2: filter is a Spring bean, yet container registration is disabled

If DI is needed:

~~~java
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;

@Bean
SafeBearerAuditFilter safeBearerAuditFilter() {
    return new SafeBearerAuditFilter();
}

@Bean
FilterRegistrationBean<SafeBearerAuditFilter> disableContainerRegistration(
        SafeBearerAuditFilter filter) {

    FilterRegistrationBean<SafeBearerAuditFilter> registration =
        new FilterRegistrationBean<>(filter);
    registration.setEnabled(false);
    return registration;
}
~~~

Then insert this bean into the API chain via `addFilterAfter(filter, BearerTokenAuthenticationFilter.class)`. `setEnabled(false)` only stops the container from auto-running the bean; it **does not stop** the filter inside the Spring Security chain added via DSL.

### 15.3. Why `@Order` on `@Component` is not enough

`@Order` on a Servlet filter bean usually affects **container-level order**, not its position between `BearerTokenAuthenticationFilter` and `AuthorizationFilter` inside SecurityFilterChain. Those are two separate ordering systems.

If a filter is part of authentication/authorization logic, position it via the Spring Security DSL and test it; do not just put `@Order(100)` expecting it to run after authentication.

### 15.4. Do not replace core filters with a "self-checking JWT/opaque" filter

A filter that parses `Authorization` itself, calls introspection, and then writes:

~~~java
SecurityContextHolder.getContext().setAuthentication(
    new UsernamePasswordAuthenticationToken(
        userSuppliedUsername, null, List.of(new SimpleGrantedAuthority("ROLE_ADMIN"))
    )
);
~~~

is **dangerous** if user identity/authorities come from unverified requests or JSON. It can also bypass Spring Security lifecycles, token-type checks, and exception handling.

**Preferred direction:** let BearerTokenAuthenticationFilter and standard providers handle authentication, and if extra issuer/audience validation or custom authorities are needed, use `OpaqueTokenIntrospector`/authentication converters per the running version's API.

## 16. CORS preflight: processed before requiring a Bearer token

Browsers making cross-origin API calls with an Authorization header typically send a preflight:

~~~http
OPTIONS /api/orders/123 HTTP/1.1
Origin: https://shop.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
~~~

OPTIONS preflight **usually carries no Bearer token**. If a filter enforces authentication on this request before CORS processing, the browser cannot send the actual request even with a valid token.

### 16.1. Integrating CORS into the security chain

Sample `CorsConfigurationSource`:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://shop.example.com"));
    cors.setAllowedMethods(List.of("GET", "POST", "OPTIONS"));
    cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
    cors.setAllowCredentials(false); // API này không dựa vào cookie auth.

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cors);
    return source;
}
~~~

And in the API chain:

~~~java
http.cors(Customizer.withDefaults())
    .oauth2ResourceServer(o -> o.opaqueToken(Customizer.withDefaults()));
~~~

**This is an example for a Bearer-header API**, not a generic CORS configuration for cookie-based apps. When using `allowCredentials(true)`, properly approved origins, CSRF/cookie protections must be considered, and never open origins arbitrarily.

### 16.2. Why not just `permitAll OPTIONS`?

A rule like:

~~~java
.requestMatchers(HttpMethod.OPTIONS, "/api/**").permitAll()
~~~

can help in certain setups, yet **does not replace** emitting accurate CORS headers and handling preflight. It also permits other OPTIONS requests matching the pattern, which may or may not fit the API contract.

Prefer Spring-supported CORS integration and test:

- Preflight from allowed origin → returns CORS headers.
- Preflight from unknown origin → rejected per CORS policy.
- Actual GET/POST **still requires** Bearer token and scope/ACL.
- Non-browser clients are unaffected by CORS, yet always subject to RS authz policy.

### 16.3. CORS does not replace audience/issuer checks

Origin is a browser request attribute, **not an OAuth issuer or token audience**. An attacker using `curl` is not stopped by browser CORS policies; if a token meant for Payments is sent to Orders, the RS must still reject by audience even if Origin looks trusted.

## 17. CSRF, stateful login, and filter order

**CSRF** matters when browsers can **automatically send credentials**, such as cookies/sessions. A REST API accepting access tokens solely in `Authorization` intentionally attached by JS/clients has a different CSRF threat model.

### 17.1. Stateless Bearer does not make every route CSRF-exempt automatically

~~~java
http.sessionManagement(session -> session
        .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
    .csrf(AbstractHttpConfigurer::disable);
~~~

This choice **can be valid for a pure Bearer-header API chain**, yet must rest on application assessment:

- Do any endpoints also allow cookie/session login?
- Can browsers automatically send credentials to this route?
- Does the API accept refresh tokens or CSRF-sensitive state changes via cookies?
- Is there a BFF using HttpOnly session cookies on the browser side?

**Do not copy disable CSRF into a form-login Web UI/BFF chain.** Session policy and CSRF are two separate decisions.

### 17.2. Same application, two authentication methods

~~~text
Browser user -> /web/** -> session/cookie + CSRF safeguards
API client   -> /api/** -> opaque Bearer + stateless
~~~

Separating security chains with `securityMatcher` lets you set per-area CORS/CSRF/session policies. If there is only one global chain with `csrf.disable()`, a newly added web-login route can lose protection without anyone noticing.

### 17.3. Order does not substitute for CSRF/Origin checks

Moving the Bearer filter before or after `CsrfFilter` does not conjure a valid CSRF token. Use the **CSRF DSL and specific request matchers**, never shifting core filters to dodge 403s.

### 17.4. Proxies and trusted forwarded headers

When an API sits behind a reverse proxy, request URI/scheme/host may be rewritten. A custom filter using client-declared `X-Forwarded-Host` or `Forwarded` to decide issuer/route/DPoP `htu` can lead to bypasses or route confusion.

Only trust **forwarded headers from authenticated, explicitly trusted proxies**; never accept spoofed headers to pick a SecurityFilterChain or AS endpoint.

## 18. Opaque introspection sits after the Bearer filter yet before authorization

In an RS using opaque tokens, calling the AS happens **inside the authentication flow triggered by the Bearer filter**, not in a filter sitting after `AuthorizationFilter`.

~~~text
BearerTokenAuthenticationFilter
  -> BearerTokenAuthenticationToken
  -> AuthenticationManager
  -> OpaqueTokenAuthenticationProvider
  -> OpaqueTokenIntrospector
  -> AS RFC 7662
  -> OAuth2AuthenticatedPrincipal
  -> BearerTokenAuthentication + authorities
  -> AuthorizationFilter
~~~

### 18.1. Do not call introspection a second time in a custom filter "just to be sure"

Anti-pattern:

~~~text
Bearer filter -> introspection T1 -> active=true
Custom AuthorizationFilter -> introspection T1 AGAIN
Business Service -> introspection T1 AGAIN
~~~

Consequences:

- Increases network QPS, latency, and AS load.
- Two results can differ if revocation happens between calls.
- Easy to log raw tokens across multiple HTTP client/logging paths.
- Unclear which result governs permissions and which cache policy applies.

**Preferred design:** centralize token-level validation in one properly configured `OpaqueTokenIntrospector`/provider; downstream uses the **verified principal/authorities**, while business permissions check domain data. If a sensitive endpoint requires fresh introspection, policy must be clear from the start rather than creating inconsistent multiple validation points.

### 18.2. Is `active:true` enough to reach `AuthorizationFilter`?

An AS may return:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

Per RFC 7662, only `active` is mandatory in a successful response; other fields are optional. Yet the **RS must have a contract verifying sufficient issuer/audience/expiry** or a trusted equivalent guarantee. Do not allow `active:true` from a Payments token to grant access to Orders if the AS does not scope by RS caller.

### 18.3. Do not equate the RS introspection caller with the OAuth client in the response

~~~text
RS caller: orders-rs-introspection
Token metadata: client_id = shop-web
Token metadata: sub = user-42
Token metadata: aud = Orders
~~~

`orders-rs-introspection` is the identity allowing the RS **to be accepted by the AS when querying tokens**, whereas `shop-web` is the OAuth client **issued the token**; user-42 is the principal per the issuer. Building authorities from the wrong identity can lead to wrong authorization or wrong audits.

### 18.4. Configuration does not alter filter position

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

Changing `client-id`, secret, or introspection URL **does not move the Bearer filter** behind `AuthorizationFilter`. It changes **how the RS calls the AS** when authentication occurs.

## 19. Token lifetime, revocation, and caching in the filter flow

Opaque tokens can be revoked before `exp`. The AS manages token state, and the RS may cache introspection results to reduce round-trips.

### 19.1. Positive cache after revocation scenario

~~~text
10:00:00  T1 được RS introspect -> active=true
          RS cache positive trong 15 giây.

10:00:05  AS revoke T1.
10:00:06  AS response mới cho T1 -> active=false.

10:00:10  RS vẫn có cached active=true từ 10:00:00.
          Nếu policy cho cache, request có thể tạm qua.

10:00:15  RS cache entry hết hạn.
          Lần tiếp theo introspect -> active=false -> 401.
~~~

**Correct filter order does not automatically guarantee immediate revocation visibility.** The issue lies in TTL, invalidation events, AS replication, gateway caches, and agreed freshness bounds.

### 19.2. Cache TTL must be capped by token expiry

A design:

\[
TTL_{\mathrm{effective}}
= \max(0,\min(TTL_{\mathrm{policy}},\;exp-now-\delta))
\]

Where `δ` is a safety margin for clock/latency.

~~~text
max_positive_cache_ttl = 20 s
now đến exp còn = 9 s
safety margin = 2 s
effective_ttl = max(0, min(20, 9 - 2)) = 7 s
~~~

Do not store `active:true` past `exp`. If the introspection response lacks `exp` and the AS–RS contract lacks an equivalent guarantee, do not arbitrarily choose infinite caching.

### 19.3. Cache keys must include the right context

The AS may return different metadata per RS caller and audience. Suggested cache key:

~~~text
(
  trusted_issuer_id,
  authenticated_rs_introspection_client_id,
  expected_audience,
  HMAC_SHA256(cache_key_secret, raw_opaque_token)
)
~~~

**This is an illustrative model.** Never use raw tokens as Redis keys that might appear in logs or metric labels. Never reuse Orders cached results at Payments; never cache AS 401/503 as token inactive to avoid corrupting state.

### 19.4. Cache sits in the introspector, not another authorization filter

A sound architecture:

~~~text
BearerTokenAuthenticationFilter
  -> OpaqueTokenAuthenticationProvider
      -> caching/validating OpaqueTokenIntrospector
          -> AS introspection khi miss
  -> Verified Authentication
  -> AuthorizationFilter
~~~

**Do not insert a `CacheAuthFilter` after AuthorizationFilter** to resurrect tokens from cache. Caching must return **verified results** within hard TTLs and an appropriate contract.

### 19.5. If the AS is unavailable

Three cases:

| State | Decision |
| --- | --- |
| Valid cache, same issuer/audience/caller, within hard TTL | May use **if policy permits** |
| No cache or entry expired | **Fail closed**, do not create Authentication |
| Only stale entry expired minutes ago | Never "extend to save availability" |

Infrastructure errors **differ** from revoked tokens. The RS may return 503 per error contract, yet must configure and test actual Spring Security/servlet container exception mapping.

## 20. Filter-order cases that cause security flaws

### 20.1. Custom JWT/opaque parser running before authentication

~~~text
Request Authorization: Bearer ot_fake

CustomFilter trước Bearer:
    parse prefix "ot_" -> user=admin
    SecurityContext.setAuthentication(admin)

Bearer filter có thể không ghi đè như kỳ vọng / flow có nhiều auth.
Authorization sees admin.
~~~

**This is an anti-pattern**, not the default Spring Security flow. Client-controlled token text/headers are **untrusted** before RS/AS verification.

### 20.2. Global admin chain "swallowed" by a broad API chain

~~~text
@Order(1) /api/**
@Order(2) /api/admin/**
~~~

The Admin chain is not selected for `/api/admin/users`. If the API chain has `authenticated()` instead of `SCOPE_admin.manage`, an attacker with an ordinary token can call sensitive APIs.

### 20.3. Routes outside `/api/**` have no protecting chain

A team only configures:

~~~java
http.securityMatcher("/api/**")
    .authorizeHttpRequests(a -> a.anyRequest().authenticated());
~~~

yet endpoint `/internal/admin/reindex` is added outside `/api/**`. Without a fallback chain, Spring Security might not protect that route. **Use fallback deny/default-secure policies and route coverage tests.**

### 20.4. Registering a custom filter globally with `@Component`

A principal-checking filter is auto-registered **before Spring Security**, sees `auth=null`, and throws an error, turning all requests into 500s. Developers might "fix" it with:

~~~java
if (auth == null) {
    chain.doFilter(request, response); // bỏ qua check tenant
}
~~~

If the filter only runs globally before authentication, the tenant check is disabled. Fix **registration/placement**, never drop security conditions.

### 20.5. Filter after Bearer yet before ExceptionTranslationFilter throwing `AccessDeniedException`

If a custom filter throws an exception **before ExceptionTranslationFilter is called**, downstream Spring exception translation **does not catch it by default**. Requests can become 500 instead of 403.

Choose:

- Custom filter downstream of ExceptionTranslationFilter if genuinely needing filter-level access-denied throws.
- Or **`AuthorizationManager`/Method Security** at framework-supported positions, usually clearer.
- And test 401/403 over HTTP to verify, not just unit-testing `doFilterInternal`.

### 20.6. CORS filter placed after auth and preflight getting 401

Browser OPTIONS carries no Bearer token. If CORS is not handled before authentication/authorization via appropriate configuration, preflight is denied and the browser never sends the actual GET/POST.

**Fix CORS configuration**, do not open all APIs with `permitAll`.

### 20.7. CSRF disabled globally to make the API stateless

A shared application has `/web/**` using cookies/sessions. A `csrf.disable()` in a broad fallback chain can strip protection from web routes. Separate chains and verify cookie/auth models.

### 20.8. Duplicate filter across two layers breaks auditing

A `OncePerRequestFilter` is both `@Component` and added via HttpSecurity. It can run twice or skip due to the marker, leading to missing/duplicate audit entries and misunderstood filter order. Prevent container auto-registration when the filter belongs in the security chain.

### 20.9. DPoP/mTLS-bound tokens treated as plain Bearer

If an OAuth client sends a DPoP token with `cnf.jkt` or mTLS-bound token `cnf.x5t#S256`, simply running Bearer authentication and reading `active:true` is insufficient to prove the request **holds the right key/certificate**.

Integrate sender-constrained validation at the right request authentication boundary; **never downgrade bound tokens to ordinary Bearer** just because `BearerTokenAuthenticationFilter` is present. Filter ordering must ensure proof/cert is checked before Authorization.

### 20.10. Error handling "rescuing requests" on AS timeout

~~~text
AS timeout -> try/catch -> allow anonymous -> /api/admin permits anonymous
~~~

This is **fail open**. A protected request must be rejected when verification evidence is missing; public routes must be defined explicitly, never arising from AS exceptions.

## 21. Observing runtime filter order and selected chain

**Do not just guess order from source code or a blog post written for an old version.** Spring Security has APIs and logs to observe the actual filter chain on startup.

### 21.1. Intentional chain configuration logging

In **development/staging**, Spring Security logging can be enabled at an appropriate level:

~~~yaml
logging:
  level:
    org.springframework.security.web.FilterChainProxy: TRACE
    org.springframework.security.web.DefaultSecurityFilterChain: DEBUG
~~~

**Note:** exact logger names and levels depend on release. TRACE/DEBUG can expose request/route metadata or sensitive operational info; test in canary and limit environment/duration. **Never enable HTTP wire dumps** with raw Authorization/introspection bodies.

### 21.2. Inspecting `FilterChainProxy` in integration tests

One way is accessing the `springSecurityFilterChain`/`FilterChainProxy` bean, calling `getFilterChains()`, and iterating `SecurityFilterChain.getFilters()` per configured matchers. The actual filter list is a solid basis to confirm Bearer precedes Anonymous/Authorization in your specific project.

~~~java
@Autowired
FilterChainProxy springSecurityFilterChain;

@Test
void apiChainHasBearerBeforeAuthorization() {
    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/api/orders/123");

    SecurityFilterChain selected =
        springSecurityFilterChain.getFilterChains().stream()
            .filter(chain -> chain.matches(request))
            .findFirst()
            .orElseThrow();

    List<Class<?>> types = selected.getFilters().stream()
        .map(Object::getClass).toList();

    int bearer = findIndexAssignable(
        types, BearerTokenAuthenticationFilter.class);
    int authz = findIndexAssignable(
        types, AuthorizationFilter.class);

    assertTrue(bearer >= 0 && authz >= 0 && bearer < authz);
}
~~~

The example is a **conceptual test snippet**: it needs JUnit/Spring Test/filter class imports, a `findIndexAssignable(...)` helper with clear behavior, and an application context containing the real FilterChainProxy. `MockHttpServletRequest` must carry scheme/contextPath/method/servletPath matching production matchers. On Java versions without `Stream.toList()`, use the corresponding collector.

### 21.3. Do not dump raw requests into debug logs

A sufficient event:

~~~json
{
  "event": "security.chain.selected",
  "chain_id": "orders-api",
  "method": "GET",
  "route_template": "/api/orders/{orderId}",
  "auth_scheme": "Bearer",
  "result": "verified",
  "request_id": "req-7a1"
}
~~~

Do not log:

~~~text
Authorization: Bearer <raw-opaque-token>
Authorization: Basic <AS-client-secret>
POST /introspect body=token=<raw-opaque-token>
principal.getAttributes() = full-introspection-metadata
~~~

### 21.4. Layer-accurate error observability

| Suggested metric | Meaning |
| --- | --- |
| `bearer_authentication_failure_total` | Malformed/invalid tokens, grouped separately |
| `introspection_upstream_status_total` | AS 401/403/429/5xx |
| `introspection_latency_seconds` | RTT and AS processing |
| `authorization_denied_total{reason}` | Scope/ACL denies |
| `selected_chain_total{chain}` | Confirms whether routes hit expected chains |
| `security_filter_exception_total{filter_category}` | Custom filter/handler errors |
| `revocation_visibility_lag_seconds` | Cache/revoke propagation |

Metrics are **illustrative names**, not Spring defaults. Never put raw tokens, principal emails, `sub`, `jti`, or per-request UUIDs into metric labels due to data leakage/high cardinality.

## 22. Case study: a Spring Boot app with API, Admin, and Web UI

### 22.1. Context

An e-commerce system has:

- Authorization Server `https://auth.example.com`, issuing opaque tokens.
- Orders API at `/api/orders/**`, token audience `https://api.example.com/orders`.
- Admin API at `/api/admin/**`, requiring `orders.admin` or `admin.manage` scope per contract.
- Web UI at `/web/**`, using session cookies and CSRF protections.
- A health check `/actuator/health` for liveness; other actuator management endpoints are protected.
- Multi-region gateway and RS instances.

Proposed design:

~~~text
@Order(1)  securityMatcher("/api/admin/**")
           -> Bearer opaque + admin policy, stateless

@Order(2)  securityMatcher("/api/**")
           -> Bearer opaque + Orders scope rules, stateless

@Order(3)  securityMatcher("/web/**")
           -> Web login/session + CSRF

@Order(4)  fallback matcher
           -> allow explicitly selected health; denyAll otherwise
~~~

### A. GET Order with `orders.read` token

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer T1
~~~

Flow:

1. Does not match Admin chain, matches API chain.
2. HTTP protections and SecurityContext prepared.
3. Bearer filter reads token T1.
4. AS introspection returns `active:true`, Orders audience, scope `orders.read`, valid expiry.
5. Spring creates `BearerTokenAuthentication` with `SCOPE_orders.read`.
6. `AuthorizationFilter` permits the GET route.
7. `OrderService` verifies `user-42` is allowed to view order 123.

**Key point:** Bearer filter runs **before** authorization so trusted authorities exist when rules are checked.

### B. POST Order with only `orders.read`

~~~http
POST /api/orders/123 HTTP/1.1
Authorization: Bearer T1
~~~

T1 is still active, yet the API requires `orders.write`. `AuthorizationFilter` rejects, usually returning 403; no need to ask the AS to revoke the token. **Authentication success does not equate to authorization success.**

### C. Admin chain placed after API chain

A developer accidentally changes:

~~~text
@Order(1) /api/**
@Order(2) /api/admin/**
~~~

`GET /api/admin/users` hits the API chain first. If the API chain has a broad `authenticated()` rule, an ordinary token could reach Admin controllers. This is a **chain order vulnerability** needing a regression test.

### D. Browser preflight without Bearer token

Browser sends:

~~~http
OPTIONS /api/orders/123 HTTP/1.1
Origin: https://shop.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
~~~

If CORS config is right, preflight passes without a token, and the actual GET still requires Bearer and scope. If preflight gets 401 due to ordering, **do not fix by setting `permitAll` on all requests**.

### E. `@Component` custom filter running too early

A filter reading `SecurityContextHolder` is auto-registered by Spring Boot outside the container. It runs before DelegatingFilterProxy, sees a null principal, and skips tenant checks "to reduce errors". As a result, security policy is disabled on some requests.

**Fix:** disable container registration when the filter is a Spring bean and insert it into the right security chain; better yet, place tenant ACLs in AuthorizationManager/service layer.

### F. Token with wrong audience yet AS returns active

AS returns:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/payments"],
  "scope": "payments.charge"
}
~~~

If Orders only checks `active`, this is a resource-binding bug. The Bearer-before-Authorization order is right, yet the **token-level validator is still wrong**. Check audience in `OpaqueTokenIntrospector`/caller-aware AS contract, do not fix by rearranging filter order.

### G. Revoked token yet cache still positive

AS revokes T1 at 10:00:05; RS caches `active:true` from 10:00:00 to 10:00:20. There is a temporary acceptance window per policy. This is a **revocation propagation/cache TTL** issue, not filter order.

**Fix:** cap hard TTL, invalidate when needed, measure SLO, and verify AS replicas.

### H. AS timeout: custom filter swallows exception

A developer adds a custom filter:

~~~java
try {
    introspect(token);
} catch (Exception ignored) {
    chain.doFilter(request, response);
}
~~~

If protected routes use an old principal or an overly broad rule, it can fail open. **Do not create a second verification point**; let the Spring authentication pipeline handle it, classify AS outages, and fail closed.

### I. Enabling global CORS to solve 403

Seeing a browser 403, a team configures:

~~~text
Allowed origins = *
Allowed headers = *
Allowed methods = *
~~~

and assumes CORS will solve everything. Yet if the real issue is missing `SCOPE_orders.write` or CSRF on the web chain, changing CORS will not grant the right permissions. Overbroad CORS policy also increases cross-origin response exposure risk.

### J. Web UI hits Bearer chain due to wrong matcher

If the API's `securityMatcher("/**")` sits before `/web/**`, browser web logins are forced into the stateless Bearer chain; the Web chain's session/CSRF policies never run. **Split matchers intentionally, specific rules before broad**, and test login/CSRF alongside API Bearer.

### K. Bearer DPoP-bound token accepted as plain Bearer

Token has `cnf.jkt`, yet the custom proof filter was not wired or runs after Authorization. A request carrying only the token text could be accepted if the validator does not enforce proof.

**Fix:** sender binding must be a mandatory part of the **authentication decision before authorization**. Never check only `active:true` and scope.

### L. Metrics report everything as invalid token

AS HTTP 401 because Orders introspection client secret expired, yet error mapping turns it into 401 `invalid_token` for every request. OAuth clients keep refreshing continuously, adding load to the AS token endpoint.

**Fix:** classify caller-auth failures separately from inactive tokens; report dependency outages and keep fail-closed policy, never logging Basic secrets or raw tokens.

### 22.2. Case study summary table

| Symptom | Faulty layer | Right place to fix |
| --- | --- | --- |
| Admin route enters API chain | SecurityFilterChain selection | `@Order` and `securityMatcher` |
| Anonymous permitted | Authorization rules | Proper `hasAuthority`/`authenticated` |
| Custom filter does not see principal | Filter placement / double-registration | `addFilterAfter` or AuthorizationManager |
| AccessDeniedException turns into 500 | ExceptionTranslationFilter boundary | Filter placement/handler |
| Browser OPTIONS 401 | CORS/preflight | CORS integration |
| Wrong-audience token passes | Token policy | `OpaqueTokenIntrospector` validator |
| Revoked token still enters | Cache/revocation | TTL/invalidation/SLO |
| AS timeout passed through | Authentication error handling | Fail closed |
| Web loses CSRF | Chain selection/CSRF config | Separate session chain |
| Bound token missing proof | Sender-constrained authentication | DPoP/mTLS validation before authorization |

## 23. Integration tests: verifying chain selection and 401/403

When performing STEP 4 to only author content, **there is no need to run Gradle or the Spring app**. However, a good design must have a test contract concrete enough for a development team to implement in a real project.

### 23.1. Route and security chain matrix test

A minimal API test suite:

~~~text
Given:
  @Order(1) Admin chain matches /api/admin/**
  @Order(2) Orders chain matches /api/**
  @Order(3) Web chain matches /web/**
  @Order(4) Fallback denies unclassified routes

When:
  GET /api/admin/users
Then:
  selected chain = Admin, requires admin scope

When:
  GET /api/orders/123
Then:
  selected chain = Orders, requires orders.read

When:
  GET /web/profile
Then:
  selected chain = Web, session/CSRF policy applies

When:
  GET /internal/debug
Then:
  fallback denies request
~~~

Do not conclude the right chain ran merely because an endpoint returned 403; **both the wrong chain and the right chain can return 403**. Verify the selected chain/filter presence or supply test tokens with distinct permissions to tell policies apart.

### 23.2. Testing with Spring `MockMvc` and fake introspector

A test can use `@SpringBootTest` + `@AutoConfigureMockMvc`, fake AS responses, or a Spring test `OpaqueTokenIntrospector` stub in test scope. Crucially, **never call production AS** and never hardcode production client secrets.

Pseudocode:

~~~text
Mock AS policy:
  T_READ  -> active=true, iss=trusted, aud=Orders, scope=orders.read
  T_WRITE -> active=true, iss=trusted, aud=Orders, scope=orders.write
  T_ADMIN -> active=true, iss=trusted, aud=Admin, scope=admin.manage
  T_PAY   -> active=true, iss=trusted, aud=Payments
  T_BAD   -> active=false

Assert:
  GET  /api/orders/123 with T_READ  -> authz permitted if ACL allows
  POST /api/orders/123 with T_READ  -> 403
  GET  /api/orders/123 with T_BAD   -> 401
  GET  /api/orders/123 without token -> 401
  GET  /api/orders/123 with T_PAY   -> reject wrong audience
  GET  /api/admin/users with T_READ -> deny
  GET  /api/admin/users with T_ADMIN -> allow if ACL allows
  GET  /internal/debug with any token -> deny
~~~

This is a **test contract**. Business controller outcomes may differ from HTTP 200 if ACLs or resources do not exist yet; focus on the **authorization result before controller execution** and side effects.

### 23.3. Testing filters via `FilterChainProxy`

One way to check relative order via the test application context:

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.FilterChainProxy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.oauth2.server.resource.web.authentication.BearerTokenAuthenticationFilter;
import org.springframework.security.web.access.intercept.AuthorizationFilter;

import static org.junit.jupiter.api.Assertions.assertTrue;

class FilterOrderTest {
    @Autowired
    FilterChainProxy springSecurityFilterChain;

    @Test
    void bearerPrecedesAuthorizationOnApiChain() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/orders/123");

        SecurityFilterChain selected =
            springSecurityFilterChain.getFilterChains().stream()
                .filter(chain -> chain.matches(request))
                .findFirst().orElseThrow();

        List<Class<?>> types = selected.getFilters().stream()
            .map(Object::getClass).toList();

        int bearer = indexOf(types, BearerTokenAuthenticationFilter.class);
        int authz = indexOf(types, AuthorizationFilter.class);
        assertTrue(bearer >= 0 && authz > bearer);
    }

    private static int indexOf(List<Class<?>> types, Class<?> target) {
        for (int i = 0; i < types.size(); i++) {
            if (target.isAssignableFrom(types.get(i))) {
                return i;
            }
        }
        return -1;
    }
}
~~~

This is an **illustrative class**: it must run in a test context with `FilterChainProxy` (e.g., Spring Boot integration test), import JUnit/Spring Boot test dependencies, and ensure the matcher sees production-accurate servletPath/contextPath/method. This test **only checks ordering**, not that token validation is correct.

### 23.4. Testing that a custom filter does not run twice

~~~text
Given a custom filter registered via HttpSecurity
And a FilterRegistrationBean disabled for its bean

When GET /api/orders/123 with valid Bearer token
Then:
  custom filter invocation count in chosen chain = 1
  it sees verified Bearer Authentication if expected
  it does not run as a separate servlet container filter
~~~

If a test checks only a counter using `OncePerRequestFilter`, the marker may mask a duplicate invocation. Inspect the **filter registration list** and trace call stacks or Spring context registrations rather than relying solely on a counter.

### 23.5. Testing exceptions from custom filters in the right zone

~~~text
Case A:
  Filter before ExceptionTranslationFilter
  throws AccessDeniedException
  -> must not blindly assert Spring ETF handles it

Case B:
  Filter downstream of ExceptionTranslationFilter
  throws AccessDeniedException
  -> expected access-denied/entry-point handling by Spring
~~~

Test the **final HTTP response**, not just the thrown exception; another error handler/servlet container could produce a different status.

### 23.6. Testing CORS and CSRF per chain

~~~text
Preflight OPTIONS /api/orders/123, allowed origin:
  expected CORS headers and successful preflight
  no Bearer token needed for preflight

Actual GET /api/orders/123, no token:
  401, not allowed solely because CORS passed

POST /web/payment-confirm with session cookie, missing CSRF:
  denied according to Web chain CSRF policy

POST /api/orders/123 with valid Bearer and scope:
  follows Bearer API policy and business authorization
~~~

These are independent per-endpoint tests. If web-chain tests have not been implemented yet, production safety cannot be claimed; add session/CSRF configuration and real tests.

## 24. Negative test matrix for Filter chain order

| Test | Request/config | Expected result |
| --- | --- | --- |
| Select specific chain | `GET /api/admin/users` | Admin chain selected before broad API |
| Select Orders chain | `GET /api/orders/123` | API Bearer chain selected |
| Select Web chain | `GET /web/profile` | Session/CSRF chain selected when configured |
| Match no chain | Unfamiliar request when fallback missing | Test detects bypass risk; production leaves none uncovered |
| Fallback deny | `GET /internal/debug` | Rejected |
| Broad `securityMatcher` high priority | `/**` before `/api/admin/**` | Test detects Admin chain shadowed |
| Broad rule before narrow rule | `/api/** authenticated()` before Admin scope | Test detects admin permission bypassed |
| Missing Authorization | `GET /api/orders/123` | 401, no access |
| Valid Bearer | T1 active, right aud/scope/ACL | Authenticates and permits |
| Malformed Bearer header | Header violates Bearer syntax | Safely rejected |
| Multiple Bearer transports | Simultaneous header and query/form tokens | Never arbitrarily pick a token to allow |
| Bearer in query | `?access_token=T1` | Rejected under header-only policy |
| Bearer in URL path | `/api/token/T1` | Never treat path as default auth |
| Unknown opaque | AS `active:false` | 401, no principal created |
| Revoked opaque | AS `active:false` after revocation | 401 per propagation policy |
| Expired opaque | `now>=exp` | 401 even if cache entry remains |
| AS HTTP 200 yet inactive | `{"active":false}` | Never treat transport 200 as valid token |
| AS HTTP 401 due to RS secret | Wrong introspection caller credentials | Fail closed, classify integration failure |
| AS 403 | RS caller lacks introspection permission | Fail closed, no metadata leak |
| AS 429 | Rate limit | Bounded retry/backoff, never grant access |
| AS 5xx | Outage | Never fail open |
| AS timeout | No valid cache | Never create Authentication |
| AS invalid TLS certificate | Wrong hostname/chain | Never disable TLS verification |
| Wrong issuer | Token from another AS | Reject per token policy |
| Wrong audience | Payments token calling Orders | Reject |
| Missing required `aud` | Mandatory per contract | Never default allow |
| Insufficient scope | T1 only `orders.read`, POST needs write | 403 |
| Similar scope | `orders.readonly` | Does not match `SCOPE_orders.read` |
| Missing admin scope | Ordinary user T1 hitting Admin | Deny |
| ACL deny | User is not order owner | Denied at service/business layer |
| Non-null anonymous auth | No bearer, AnonymousAuthenticationToken may exist | Never treat `auth!=null` as sufficient |
| Verified Bearer principal | After successful authentication | AuthorizationFilter sees authorities |
| Early custom filter reading principal | Filter before Bearer | Must not use null principal as bypass |
| Custom filter throws before ETF | `AccessDeniedException` | Test observes actual handler; never assume ETF catches |
| Custom filter throws after ETF | Downstream `AccessDeniedException` | ETF can convert to denied response |
| Duplicate filter bean | `@Component` + addFilterAfter | Test detects duplicate/container registration |
| OncePerRequestFilter marker | Two registrations at different layers | Test is not masked by marker hiding wrong placement |
| Custom filter skips when Bearer fails | Invalid token | Authentication failures still audited by proper hook |
| CSRF on Web chain | Cookie POST missing CSRF | Denied per Web policy |
| CSRF on API Bearer | Header-only API with API CSRF policy | Does not falsely block valid calls; does not expose web chain |
| Allowed-origin preflight | OPTIONS without Bearer | CORS handled appropriately |
| Disallowed-origin preflight | Unapproved origin | CORS rejects |
| Actual GET after preflight | Missing Bearer token | 401, CORS does not replace authz |
| Unfamiliar OPTIONS | Nonexistent OPTIONS endpoint | Does not cause authz bypass |
| Proxy forwarded spoof | Caller self-sets Forwarded/X-Forwarded-* | Never alters trusted issuer/route context |
| Cross-RS cache | Orders active cache used for Payments | Never reuse result |
| Cache past exp | Cached active after token expiry | Reject |
| Cache AS 500 as inactive | Introspection outage | Never write long-lived negative cache |
| Revocation event vs stale response race | Active response arrives after invalidate | Never re-insert stale positive state |
| DPoP-bound token missing proof | `cnf.jkt` yet plain Bearer | Reject if sender constraint mandatory |
| mTLS-bound token wrong cert | `cnf.x5t#S256` fails to match peer cert | Reject |
| Retry storm | AS 401 due to wrong secret | Never retry infinitely |
| Stateless request context | Request A authed, request B no token | No `Authentication` leak between requests |
| Async/error dispatch | Custom filter runs async/error | Does not double-log wrongly or lose authz |
| Raw token in logs | Debug/filter exception paths | Zero Bearer/Basic tokens |
| JWT vs opaque filter | Same Bearer extraction, different provider | Selects right provider/token policy |
| Unexpected HTTP method | Undeclared PUT/PATCH/DELETE | `denyAll` |
| Sensitive actuator endpoint | `/actuator/env` | Not public under health rule |
| Filter order after upgrade | Spring Security release changes | Runtime tests verify anchors and relationships |

### 24.1. Highest-priority negative tests

**Test 1: Admin chain is not swallowed by broad API chain**

~~~text
Given:
  @Order(1) /api/admin/** requires SCOPE_admin.manage
  @Order(2) /api/** requires only SCOPE_orders.read for GET

When:
  GET /api/admin/users
  Authorization: Bearer token with only orders.read

Then:
  selected chain = Admin
  no controller execution
  access denied
~~~

**Test 2: Custom authz filter must have proper exception translation**

~~~text
Given:
  valid Bearer token + caller lacks tenant permission

When:
  custom authorization logic rejects

Then:
  correct AccessDeniedHandler/entry point handles rejection
  no HTTP 500 due to filter accidentally preceding ETF
  no authorization bypass
~~~

**Test 3: Invalid Bearer token rejected before controller**

~~~text
Given:
  Authorization: Bearer fake-token
  AS response: HTTP 200 {"active": false}

When:
  GET /api/orders/123

Then:
  no trusted Authentication created
  controller/service never performs protected action
  HTTP 401 with suitable Bearer challenge
~~~

**Test 4: CORS preflight does not open the actual API**

~~~text
Given:
  allowed Origin and a configured CORS policy

When:
  OPTIONS preflight without token
Then:
  preflight handled by CORS

When:
  actual GET without token
Then:
  protected GET still returns 401
~~~

**Test 5: Expired cache during AS outage**

~~~text
Given:
  cached T1 active=true but hard_ttl has expired
  AS introspection times out

When:
  API request presents T1

Then:
  fail closed, no Authentication
  no extension of cached active=true to mask AS outage
~~~

### 24.2. PASS criteria must include side effects

For POST/PATCH/DELETE requests or Admin APIs, do not assert HTTP 403 alone. Also verify:

- Zero unauthorized DB mutations.
- Zero business events/queue messages emitted.
- Zero downstream payments/refunds calls.
- Zero data leaks in error bodies.
- Zero raw tokens in logs/APM.
- Audit reason codes accurately reflect the authentication/authorization layer.

An HTTP 403 response where a business side effect already happened before authorization ran **is still a security vulnerability**.

## 25. Production checklist: Filter chain order for opaque Bearer APIs

### 25.1. Chain selection

1. **Three layers of order:** Does the engineering team distinguish container filter order, `SecurityFilterChain` order, and internal filter slots?
2. **First match:** Is it understood `FilterChainProxy` selects the first matching chain, rather than accumulating chains?
3. **Specific before broad:** Does `/api/admin/**` take priority over `/api/**`?
4. **Fallback:** Is there a final fail-closed chain so no endpoint escapes Spring Security protection?
5. **`securityMatcher`:** Are chain scopes properly configured for API/Web/Admin?
6. **`requestMatchers`:** Do authorization rules apply within the selected chain in specific→general order?
7. **Method coverage:** Do GET/POST/PUT/PATCH/DELETE avoid accidentally sharing broad permissions?
8. **Route coverage:** Are Actuator, WebSocket handshakes, internal paths, and framework-generated routes classified?

### 25.2. Bearer authentication order

9. **Context:** Is `SecurityContextHolderFilter`/lifecycle managed by the framework, with no arbitrary global principals?
10. **Extraction:** Does `BearerTokenAuthenticationFilter` accept Bearer only in policy-approved locations?
11. **Opaque validation:** Does `OpaqueTokenIntrospector` properly verify AS/RFC 7662 and the `active` response?
12. **Issuer/audience:** Does the RS avoid treating `active:true` as sufficient for every audience/issuer?
13. **Expiry/revocation:** Are expired/revoked tokens rejected, and do caches have bounded hard TTLs?
14. **Scope:** Are `SCOPE_*` mapped accurately and checked before the controller?
15. **Anonymous:** Do checks avoid treating `Authentication != null` as a real logged-in principal?
16. **Sender constraint:** Are DPoP/mTLS-bound tokens verified for proof/cert before authorization if required?
17. **ACL:** Are business record/tenant policies checked independently of scope?

### 25.3. Exceptions and custom filters

18. **Bearer failure:** Do we avoid assuming `ExceptionTranslationFilter` catches all upstream Bearer errors?
19. **Exception placement:** Is any custom filter throwing `AccessDeniedException` positioned where an appropriate handler catches it?
20. **No fail open:** Do we avoid catching all exceptions and calling `chain.doFilter` when mandatory verification fails?
21. **`addFilterBefore/After`:** Are anchors chosen based on the exact event/auth state required?
22. **`addFilterAt`:** Do we avoid placing multiple filters in the same slot expecting guaranteed relative order?
23. **Double registration:** Are custom filters prevented from unintentionally running in both the container and the Spring chain?
24. **OncePerRequest:** Are async/error dispatches and marker behaviors tested?
25. **Source of identity:** Do we avoid using untrusted headers to synthesize high-privilege `Authentication`/tenants?
26. **Production error mapping:** Do 401 invalid token, 403 insufficient scope, and AS unavailable have contracts and tests?

### 25.4. Browser and infrastructure

27. **CORS:** Does preflight pass through CORS configuration before auth without opening the actual API?
28. **CSRF:** Do Bearer-only APIs and cookie/session Web UIs have tailored CSRF policies rather than app-wide disablement?
29. **Session:** Does the stateless API avoid leaking/persisting `SecurityContext` across requests?
30. **Proxy headers:** Are trusted forwarders authenticated, preventing clients from choosing routes/issuers?
31. **TLS:** Does AS introspection use TLS with hostname verification, never redirecting to unknown hosts?
32. **Secrets:** Are RS introspection Basic secrets kept out of source/HTTP logs/traces?

### 25.5. Availability and observability

33. **Latency:** Are p95/p99 latencies measured from Bearer validation through AS introspection/ACL?
34. **Timeout:** Does introspection have appropriate deadlines, connection pools, bounded retries, and circuit breakers?
35. **Failure classification:** Are inactive tokens distinguished from AS caller-auth 401s or AS 5xx?
36. **Cache SLO:** Are cache keys scoped by issuer/caller/audience and TTLs capped by `exp`?
37. **Revocation:** Have we measured revoked tokens becoming inactive across all RSs/regions within SLO?
38. **Logs:** Do logs omit raw Bearer tokens, Basic secrets, form tokens, JWT claims, or unnecessary principal attributes?
39. **Chain diagnostics:** Are there tests/inventories of actual filter order rather than assumptions from older versions?
40. **Upgrade regression:** Are CI tests run when upgrading Spring Security, reverse proxies, or OTel?
41. **Security audit:** Are separate reason codes tracked for authentication, authorization, and AS dependencies?
42. **Ownership:** Are there designated owners for API chain rules, custom filters, AS credentials, and the test matrix?

## 26. Conclusion

**Filter chain order** in Spring Security is not simply "which line to insert the Bearer filter on". It is ensuring **the right chain is selected**, **the right authentication components run before permissions are granted**, and **the right error boundaries handle rejections**.

Five principles to remember:

1. **Three distinct ordering systems:** Servlet container filters, order of `SecurityFilterChain`s, and order of filters inside a chain. `@Order` on a chain does not change the Bearer filter's position.
2. **First matching chain wins:** `FilterChainProxy` chooses the first matching chain. `securityMatcher` defines which chain applies; `requestMatchers` defines permissions inside the chain. Put specific before broad, with a fallback deny.
3. **Authenticate before authorize:** `BearerTokenAuthenticationFilter` extracts the token, the provider/introspector verifies opaque tokens, and then `AuthorizationFilter` checks verified scopes/ACLs. `AnonymousAuthenticationFilter` never creates real user identities.
4. **Exception boundaries matter:** `ExceptionTranslationFilter` catches downstream exceptions; the Bearer filter has its own failure handling. A custom filter in the wrong spot can cause 500s or bypasses instead of 401/403.
5. **Never trade security for convenience:** CORS, CSRF, statelessness, custom filters, caching/revocation, and AS outages need dedicated policies. Never use raw token logs, fail-open behavior, or accept wrong-audience tokens just because `active:true`.

The safe processing sequence can be pictured as:

~~~text
HTTP request
  -> Servlet container
  -> DelegatingFilterProxy / FilterChainProxy
  -> FIRST matching SecurityFilterChain
  -> SecurityContext & HTTP protections
  -> BearerTokenAuthenticationFilter
  -> OpaqueTokenIntrospector -> trusted AS RFC 7662
  -> verified principal + SCOPE_* authorities
  -> ExceptionTranslationFilter / AuthorizationFilter
  -> business ACL and domain operations
  -> response, sanitized audit and context cleanup
~~~

**Right ordering is necessary yet insufficient**: introspection must verify exact issuer/audience/expiry/revocation, sender constraints when present, and business authorization must never be skipped. A secure architecture is proven through **integration tests over real chains, negative tests, and layer-accurate observability**.

## Standards and references

- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `DelegatingFilterProxy`, `FilterChainProxy`, filter ordering, filter bean double-registration, `ExceptionTranslationFilter`.
- [Spring Security — Java Configuration / Multiple HttpSecurity](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): `@Order`, `securityMatcher` vs. `requestMatchers`, multiple chains, and fallback.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `BearerTokenAuthenticationFilter`, `OpaqueTokenIntrospector`, scope authorities.
- [Spring Security — OAuth 2.0 Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): token resolution, Bearer failure handling, and propagation.
- [Spring Security — CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): CORS processing before security authentication.
- [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF protections when browsers use sessions/cookies.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): integration/unit testing security chains.
- [Spring Security — OAuth 2.0 Migrations](https://docs.spring.io/spring-security/reference/migration/servlet/oauth2.html): notes on Bearer filter/converter APIs changing by version.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): AS introspection, `active`, and metadata.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): token transport, Bearer challenges, 401/403 errors.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, tokens, and AS/RS.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation semantics.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): token audience/resource binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof and replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security practices.

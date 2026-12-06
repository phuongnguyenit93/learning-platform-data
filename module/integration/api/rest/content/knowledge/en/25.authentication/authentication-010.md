# Spring Security Filter Chain and Resource Server Configuration

## 1. Where Does a Resource Server Protect a REST API?

In OAuth 2.0, the **resource server** accepts an **access token** from a caller to protect an API; the **authorization server** issues tokens. **Authentication** establishes the principal and token trustworthiness, while **authorization** checks permissions to act on a resource. A resource server does not necessarily provide a login page or mint tokens.

Example:

~~~http
GET /api/v1/orders/ord-501 HTTP/1.1
Authorization: Bearer eyJ...
Accept: application/json
~~~

The Orders API must verify **signature, issuer, audience, lifetime, and scope**, then confirm the principal has access to **ord-501 in the right tenant**. An access token issued for the Catalog API or tenant B's orders cannot automatically access tenant A's orders.

This lesson belongs to the **Authentication** chapter of module **INTEGRATION_API_REST**: designing REST via resources/URIs, HTTP methods/statuses, caching, idempotency, OpenAPI, authorization, errors, and Java/Spring testing. Content focuses on **Servlet Spring MVC + Spring Security 6.x / Spring Boot 3.x**, with Java 17+ examples. For WebFlux, use **SecurityWebFilterChain** instead of copying Servlet config directly.

Objectives: understand **DelegatingFilterProxy → FilterChainProxy → SecurityFilterChain**; distinguish chain matching from authorization rules; configure Bearer JWT or opaque introspection; handle 401/403, CSRF/CORS; protect multi-tenant data; test both MVC and real token verification.

## 2. Spring Security Filter Chain Architecture

In a Servlet application, requests do not jump straight to `@RestController`. A servlet filter named **DelegatingFilterProxy** bridges the Servlet container to the Spring bean **springSecurityFilterChain**, typically a **FilterChainProxy**. FilterChainProxy locates the **first SecurityFilterChain whose RequestMatcher matches**, executes its security filters in order, and only then passes the request down to MVC.

~~~mermaid
flowchart TD
  A[HTTP request] --> B[Servlet container]
  B --> C[DelegatingFilterProxy]
  C --> D[FilterChainProxy]
  D --> E{Which SecurityFilterChain matches?}
  E --> F[SecurityContext + authentication filters]
  F --> G[ExceptionTranslationFilter]
  G --> H[AuthorizationFilter]
  H --> I{Authorized?}
  I -->|Yes| J[DispatcherServlet / Controller]
  I -->|No| K[401 or 403]
  E -->|No chain matches| L[Bypasses Spring Security chain]
~~~

This diagram is a mental model, **not an absolute filter ordering** across all versions/configs. Key filters in a resource-server app:

| Component | Responsibility |
| --- | --- |
| **SecurityContextHolderFilter** | Manages the SecurityContext for the request per the configured context repository policy. |
| **BearerTokenAuthenticationFilter** | Extracts the Bearer token from the request, builds an authentication request, and invokes AuthenticationManager. |
| **AuthenticationProvider/JwtDecoder** | Validates the token and produces an authenticated Authentication. |
| **AnonymousAuthenticationFilter** | Supplies an anonymous Authentication when unauthenticated, per chain config. |
| **ExceptionTranslationFilter** | Translates certain downstream AuthenticationException/AccessDeniedException instances into HTTP behavior. |
| **AuthorizationFilter** | Enforces AuthorizationManager/rules on requests before reaching the controller. |

**Do not guess filter order from names:** Spring Security manages ordering through its filter-chain registry; adding custom filters via `addFilterBefore/After` requires checking exact position and intent. `BearerTokenAuthenticationFilter` may invoke the authentication entry point directly on invalid tokens—not every 401 flows through `@ControllerAdvice` or the same `ExceptionTranslationFilter` branch.

### Authentication and SecurityContext

Typical Bearer JWT flow:

~~~text
Authorization: Bearer <access-token>
  -> BearerTokenAuthenticationFilter
  -> JwtAuthenticationProvider + JwtDecoder
  -> verify signature, exp/nbf, issuer, audience per policy
  -> JwtAuthenticationToken (principal/authorities)
  -> Request SecurityContext
  -> AuthorizationFilter + @PreAuthorize (if used)
  -> Service checks per-resource permissions
~~~

**SecurityContext does not automatically grant access to data rows.** Even if a user has the authority to read orders, when a resource belongs to another tenant the service/repository must still reject or return 404 per policy.

## 3. `SecurityFilterChain`: Which Chain Is Selected?

Two matching levels are easily confused:

- **http.securityMatcher("/api/**")** determines **whether a request enters this SecurityFilterChain at all**.
- **authorizeHttpRequests().requestMatchers(...)** selects **authorization rules** inside the chosen chain.

With multiple `SecurityFilterChain` beans, the **first matching chain** is used; filter chains **do not stack**. If an API chain has an overly broad matcher and high precedence, it can swallow requests meant for actuator/browser chains. Conversely, if you declare only one chain matching `/api/**` without a fallback chain, URIs outside that scope may **bypass Spring Security altogether**.

Example for an API-only app denying all other endpoints:

~~~java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
public class ApiSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/api/v1/products/**")
                    .hasAuthority("SCOPE_catalog:read")
                .requestMatchers(
                    HttpMethod.GET, "/api/v1/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(
                    HttpMethod.POST, "/api/v1/orders")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .sessionManagement(session -> session
                .sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable())
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallbackChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().denyAll())
            .build();
    }
}
~~~

Add the appropriate Java/Spring Security imports. This code models a **pure `Authorization: Bearer` API**, not a web app with form login/cookies. If the application exposes health endpoints, actuator, or public docs, write explicit rules and chains **intentionally** rather than sprinkling `permitAll` loosely.

**Rule order also matters:** place specific matchers before **anyRequest**; an overly broad **permitAll** ahead of a restricted rule opens the endpoint. The example above intentionally denies any undefined API path/method.

### A Single Chain When Partitioning Is Unneeded

If all requests to the app are API calls, it is often simpler to use **one chain without `securityMatcher`** and declare all `requestMatchers/anyRequest` there. That prevents any URL from accidentally falling outside all chains. Multiple chains are useful only when genuinely distinct policies are needed (API vs. browser/actuator) with tests verifying ordering.

## 4. 401, 403, and Responsibilities of Authentication vs. Authorization

| Case | Typically Correct HTTP Status | Notes |
| --- | --- | --- |
| Missing Bearer token on protected endpoint | **401 Unauthorized** | Server requires authentication; usually includes `WWW-Authenticate: Bearer`. |
| Expired/invalid-signature/malformed Bearer token | **401** | Challenge may include `error=invalid_token`; never log the token. |
| Valid JWT lacking required authority | **403 Forbidden** | May include `error=insufficient_scope` per configuration and standard. |
| Sufficient scope, caller does not own the order | **403 or 404** | Choose a policy preventing cross-tenant resource disclosure. |
| Wrong Content-Type on authenticated POST | **415** | Media type error, not an authentication error. |
| Method disallowed by API | **405** or **403** depending on layer | Test contract/filter order rather than guessing. |

Example with no token:

~~~http
GET /api/v1/orders/ord-501 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Cache-Control: no-store
~~~

Valid token with insufficient scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope"
Cache-Control: no-store
~~~

**`WWW-Authenticate` is a critical part of HTTP authentication semantics.** If customizing the error body to `application/problem+json`, preserve the status and scheme-appropriate challenge. **`@RestControllerAdvice` does not automatically catch every error thrown before the controller in the Spring Security filter chain**; use **`AuthenticationEntryPoint`/`AccessDeniedHandler`** when customization is genuinely needed.

Never return **200 with JSON `{"status":401}`**, never return 404 for missing tokens just to "hide" the system, and never expose signature-check internals, user IDs, or internal issuer config in public details.

## 5. JWT: Issuer, Audience, Signature, and Expiration

In Spring Boot 3.x, a REST resource server typically needs the security and OAuth2 resource-server starters:

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

An initial configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.internal/realms/shop
~~~

Spring Security can use issuer metadata to locate the JWK set and verify JWT signatures against the **trusted issuer**. Decoders/validators also check timestamps and issuer per config. A token that is merely **base64url-decoded** is not verified; never decode the payload alone and trust `sub`/`scope`.

| JWT Claim | Meaning and Limits |
| --- | --- |
| **iss** | Identifies the issuing authorization server. |
| **aud** | Target resource server; Orders API requires audience **orders-api**. |
| **exp, nbf** | Expiration and not-before timestamps; account for reasonable clock skew. |
| **sub** | Principal identity at the issuer; not automatically an internal user ID/tenant. |
| **scope/scp** | Granted permissions; requires mapping and authorization policy. |
| **azp/client_id** | Authorized client; **does not replace** aud/scope. |

**Correct issuer does not imply correct audience.** An access token for Billing API can be signed by the same issuer. Orders API must not accept it merely because the signature verifies. When using built-in config, verify **whether audience validation is enabled and supported in your Boot version**; if not, register an explicit validator.

Example custom validator for Spring Security 6.x; properties come only from trusted server configuration:

~~~java
@Configuration
class JwtTrustConfig {
    @Bean
    JwtDecoder jwtDecoder(Environment env) {
        String issuer =
            env.getRequiredProperty("app.security.issuer");
        String jwks =
            env.getRequiredProperty("app.security.jwk-set-uri");

        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(jwks)
            .build();

        OAuth2TokenValidator<Jwt> standard =
            JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audience = jwt ->
            jwt.getAudience() != null &&
            jwt.getAudience().contains("orders-api")
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Audience not accepted",
                        null));

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                standard, audience));
        return decoder;
    }
}
~~~

~~~yaml
app:
  security:
    issuer: https://id.example.internal/realms/shop
    jwk-set-uri: https://id.example.internal/realms/shop/protocol/openid-connect/certs
~~~

The example uses **Environment**, **NimbusJwtDecoder**, validators, and corresponding imports, avoiding literal placeholders inside annotations. **The JWK Set URI must never be taken from client requests**. Defining a custom `JwtDecoder` bean disables parts of Spring Boot's auto-configured decoder, so you must verify the entire trust policy yourself.

Beyond issuer/audience, check:

- Accept only signing algorithms matching policy; **never trust `alg=none` or select keys from untrusted input**.
- Synchronize node clocks, enforce token TTLs and clock skew; bound header/token size.
- Test **JWK rotation**: new `kid`, key caching, and when old keys expire; never bypass auth during IdP/JWK outages.
- Offline JWT verification does not automatically detect revoked tokens; design appropriate lifetimes/revocation.
- **OIDC ID tokens must not replace OAuth2 access tokens**, even though both may be JWTs.

A request with an expired token typically receives:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
~~~

Exact `error_description` depends on the entry point and config; never expose signature internals, keys, or internal issuers in client-facing errors.

## 6. Mapping OAuth2 Scopes to `GrantedAuthority`

Under common default settings, Spring Security transforms the `scope` claim:

~~~text
scope: "orders:read orders:write"

GrantedAuthority:
  SCOPE_orders:read
  SCOPE_orders:write
~~~

Therefore:

~~~java
.requestMatchers(HttpMethod.GET, "/api/v1/orders/**")
    .hasAuthority("SCOPE_orders:read")
~~~

differs from **hasRole("orders:read")** (which checks `ROLE_orders:read` by default). Using the wrong prefix causes valid tokens to receive 403. Never promote untrusted claims into `ROLE_ADMIN`; mappings must align with the authorization server contract.

An IdP may use **permissions** instead of `scope`. Configure the resource server explicitly:

~~~java
@Bean
JwtAuthenticationConverter jwtAuthenticationConverter() {
    JwtGrantedAuthoritiesConverter granted =
        new JwtGrantedAuthoritiesConverter();
    granted.setAuthoritiesClaimName("permissions");
    granted.setAuthorityPrefix("SCOPE_");

    JwtAuthenticationConverter converter =
        new JwtAuthenticationConverter();
    converter.setJwtGrantedAuthoritiesConverter(granted);
    return converter;
}
~~~

Replace `jwt(Customizer.withDefaults())` in `apiChain` with:

~~~java
.oauth2ResourceServer(oauth -> oauth.jwt(jwt ->
    jwt.jwtAuthenticationConverter(jwtAuthenticationConverter())))
~~~

This is an **alternative**, not something you stack alongside defaults expecting them to combine automatically. Test with real tokens to confirm whether `permissions` is a string or array compatible with the converter, plus authority prefix, principal name, and authorization outcomes.

**Scope is an API-level permission; it does not replace resource-level permissions.** A user with `SCOPE_orders:read` must still be blocked from viewing another tenant's orders.

## 7. Choosing JWT vs. Opaque-Token Introspection

An OAuth2 access token need not be a JWT. With **opaque tokens**, the resource server sends the token to the authorization server's **introspection endpoint** to confirm it is active and obtain metadata/permissions per the IdP contract.

Example Boot configuration for opaque tokens (chosen instead of JWT if that is your system's official token format):

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://id.example.internal/oauth2/introspect
~~~

**Client credentials for introspection must also be configured** (`client-id`, `client-secret`), preferably via a secret manager/environment variables—never hardcoded in YAML committed to Git. Without proper credentials, introspection will not function. Use Spring Boot's matching environment-variable names or inject secrets from your secure configuration store.

| Factor | Local JWT Verification | Opaque Introspection |
| --- | --- | --- |
| Mechanism | Verify signature/claims with trusted keys | IdP returns active token details |
| Per-request network | Usually none once keys are cached | Typically requires introspection call; caching needs policy |
| Early revocation | Not visible immediately with offline verification alone | Can reflect revocation faster |
| Performance | Less dependent on IdP in the request path | Adds latency, rate limits, and IdP outage exposure |
| Operations | JWK rotation, audience, issuer | Protecting client secret, timeouts, fail closed |
| Best suited for | JWT tokens and high traffic | Opaque tokens needing centralized state checks |

**Never guess token types by string shape.** If multiple issuers/token types must be supported, build a resolver with an explicit allowlist/tenant trust policy; never "try multiple decoders until one passes" without strict trust boundaries.

**Introspection failures during an IdP outage must fail closed.** Caching introspection responses lowers latency but widens the window where revoked tokens remain accepted; that is a security trade-off. TLS, secret storage, timeouts, and authority mapping all require testing against the real provider.

## 8. Stateless, CSRF, and CORS Are Three Separate Mechanisms

### Stateless Does Not Automatically Eliminate CSRF

The API config at the top of the lesson has:

~~~java
.sessionManagement(session -> session
    .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
.csrf(csrf -> csrf.disable())
~~~

This fits **APIs accepting only Bearer tokens via the Authorization header**, without browser auto-attached cookie credentials. However, for apps using **session cookies**, browsers automatically attach cookies on cross-site requests: **CSRF protection is still required**, even if the server is called "stateless" at another layer. Never copy `csrf.disable()` to form logins, cookie sessions, or password-change endpoints without analyzing credential types.

**STATELESS** instructs Spring Security not to create or use an HTTP session to store `SecurityContext` in the standard way. It does not guarantee other libraries never create sessions or that every request is authenticated.

### CORS Preflight Runs Ahead of Authorization Appropriately

A cross-origin browser may send a preflight request:

~~~http
OPTIONS /api/v1/orders HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
~~~

Preflight requests normally **lack `Authorization: Bearer`**. If treated like a real POST before CORS handling, browsers get blocked before sending the actual request. Enable CORS on the security chain:

~~~java
.cors(Customizer.withDefaults())
~~~

and declare an explicit policy:

~~~java
@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cfg = new CorsConfiguration();
    cfg.setAllowedOrigins(List.of("https://app.example.com"));
    cfg.setAllowedMethods(
        List.of("GET", "POST", "PUT", "DELETE", "OPTIONS"));
    cfg.setAllowedHeaders(
        List.of("Authorization", "Content-Type", "If-Match"));
    cfg.setExposedHeaders(
        List.of("Location", "ETag", "X-Request-Id"));

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cfg);
    return source;
}
~~~

**CORS is not authorization.** curl, Java `HttpClient`, and service-to-service callers bypass browser CORS enforcement. Never treat `Origin` as tenant/user identity, never enable wildcards with credentials, and never `permitAll` the entire API just to fix a failing preflight. Separately test unauthenticated **OPTIONS** and unauthenticated real **POST** returning 401.

## 9. Authorization at the Endpoint and at the Data Layer

**Endpoint rules guard methods/URIs, not individual rows.** A caller with `SCOPE_orders:read` requesting another tenant's order ID triggers **Broken Object Level Authorization (BOLA/IDOR)** if the service merely calls `findById` and returns JSON.

~~~http
GET /api/v1/orders/ord-of-another-tenant HTTP/1.1
Authorization: Bearer <valid-orders-reader-token>
~~~

Controller using the verified JWT principal:

~~~java
@RestController
@RequestMapping("/api/v1/orders")
public class OrderController {
    private final OrderQueryService queries;

    public OrderController(OrderQueryService queries) {
        this.queries = queries;
    }

    @GetMapping("/{id}")
    public OrderResponse get(
            @PathVariable String id,
            @AuthenticationPrincipal Jwt jwt) {

        return queries.findVisible(
            jwt.getSubject(),
            jwt.getClaimAsString("tenant_id"),
            id);
    }
}
~~~

The service/repository **must filter by tenant before returning entities or COUNTs**:

~~~java
public OrderResponse findVisible(
        String subject, String tenant, String id) {
    if (tenant == null || tenant.isBlank()) {
        throw new AccessDeniedException("Tenant required");
    }

    OrderEntity order = repository
        .findByPublicIdAndTenantId(id, tenant)
        .orElseThrow(() -> new ResponseStatusException(
            HttpStatus.NOT_FOUND));

    if (!orderPolicy.canRead(subject, order)) {
        throw new ResponseStatusException(HttpStatus.NOT_FOUND);
    }
    return mapper.toResponse(order);
}
~~~

Types like `OrderQueryService`, `repository`, `orderPolicy`, and `mapper` are application components. A `tenant` claim is trustworthy only when issuer/audience are verified and the IdP contract guarantees it; otherwise, **look up tenant scope from the domain database by principal**. The example uses 404 consistently to avoid disclosing existence; other systems may use 403 per policy.

You can enable **@EnableMethodSecurity** and add **@PreAuthorize** on services to check scopes, yet annotations still do not replace SQL tenant filters. Likewise, enforce authorization across **collection GET/count/pagination, ETag/304 caches, server-owned POST owner/tenant assignment, PUT/PATCH/DELETE, CSV exports, async jobs, and SSE**. Never trust a `tenantId` sent by the client in the request body.

## 10. `SecurityContext` and Asynchronous Processing

In Servlet MVC, **SecurityContextHolder** defaults to thread-bound storage. When offloading work to **@Async, Executor, CompletableFuture**, or a new thread, **do not assume** `SecurityContext` automatically propagates cleanly. Never store `Authentication` in static fields, shared `ThreadLocal`s, or singleton services.

Safer patterns:

1. At the request boundary, extract the **verified subject/tenant/scopes** into a controlled immutable context passed explicitly as parameters to services/workers. Workers still check permissions for their operations.
2. When short-lived task propagation of `SecurityContext` is genuinely needed, use **DelegatingSecurityContextExecutor** or Spring Security wrappers that manage context capture and clearing cleanly.
3. For durable jobs/queues, never serialize whole access tokens into messages or store user tokens indefinitely. Store **job owner/tenant and granted permissions**, and re-authorize per policy when executing or serving results.
4. For WebFlux, use **ReactiveSecurityContextHolder** rather than Servlet `ThreadLocal` assumptions in reactive pipelines.

**A resource server does not automatically mint tokens for outbound HTTP clients.** For downstream calls, decide between service-to-service credentials and token relay based on trust/audience; never blindly forward inbound Bearer tokens to every downstream service.

## 11. Error Handling and Data Protection

**401/403 from the security filter chain** are normally handled by **`AuthenticationEntryPoint`/`AccessDeniedHandler`**, bypassing `@RestControllerAdvice`. If customizing responses to `application/problem+json`, preserve **HTTP status and `WWW-Authenticate`** per Bearer semantics rather than returning 200 or HTML login redirects. Problem Details can use **stable `type`/`code` fields and generic details**, never messages leaking users, issuers, or internal keys.

| Area | Risk | Mitigation |
| --- | --- | --- |
| Access logs/tracing | Exposing `Authorization`/JWT/PII | Redact headers; log only route templates/requestId/status |
| Error bodies | Leaking owner/tenant, SQL, or tokens | Safe detail strings, appropriate `no-store` |
| Caching/ETag | Mixing responses across tenants | Authorize before caching; `private`/`no-store` per data |
| JWT claims | Trusting role/tenant from wrong issuer/audience | Full validation, allowlisted claim mapping |
| JWK/introspection outage | Opening auth bypasses during IdP failure | Fail closed, alert, and bound infrastructure retries |

Never pass JWTs in URL query strings where they enter history/logs. Avoid putting unnecessary PII in access tokens at the authorization server.

## 12. Testing `SecurityFilterChain` with MockMvc

Use **spring-security-test**; tests must activate the real `SecurityFilterChain`. For Servlet integration tests:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderSecurityTests {
    @Autowired MockMvc mvc;

    @Test
    void noBearerTokenGets401() throws Exception {
        mvc.perform(get("/api/v1/orders/ord-501"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                startsWith("Bearer")));
    }

    @Test
    void wrongScopeGets403() throws Exception {
        mvc.perform(get("/api/v1/orders/ord-501")
            .with(jwt().authorities(
                new SimpleGrantedAuthority(
                    "SCOPE_catalog:read"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void otherTenantDoesNotSeeOrder() throws Exception {
        mvc.perform(get("/api/v1/orders/ord-501")
            .with(jwt()
                .jwt(j -> j.claim("tenant_id", "tenant-b"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders:read"))))
            .andExpect(status().isNotFound());
    }
}
~~~

This needs **fixtures** with `ord-501` belonging to another tenant and matching principal/authorization policy, plus imports for MockMvc, `SecurityMockMvcRequestPostProcessors.jwt`, Hamcrest, JUnit, and Spring Security Test. **Mock `jwt()`** constructs an `Authentication` for MVC and **does not verify real signature/expiry/issuer/audience**: add separate tests using JWTs signed with a test key against a mock JWKS/authorization server proving **bad signatures, iss, aud, exp, and nbf are rejected**. Also test key rotation and opaque introspection inactive/outage cases if used.

## 13. Test Matrix and OpenAPI Contract

| Case | Expected Result |
| --- | --- |
| Missing/invalid/expired token | 401, appropriate `WWW-Authenticate` |
| Right issuer, wrong aud | 401, service not invoked |
| Valid token missing scope | 403 |
| Right scope, wrong tenant | 403/404 per policy, no resource leak |
| GET with right scope and tenant | 200, contract DTO schema |
| POST missing scope | 403, no database writes |
| CORS OPTIONS with allowed origin | Preflight succeeds per policy without requiring Bearer |
| CORS unknown origin | Browser denied CORS access |
| Multi-chain matcher/actuator | No URL accidentally falls outside security policy |
| Concurrent T1/T2 requests | No leakage of principals, headers, or cached bodies |
| Async jobs/SSE | Workers/subscribers preserve right identity and re-authorize |

OpenAPI 3.1 excerpt:

~~~yaml
openapi: 3.1.0
info: { title: Orders API, version: 1.0.0 }
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
paths:
  /api/v1/orders/{id}:
    get:
      security:
        - bearerAuth: []
      responses:
        '200': { description: Authorized order }
        '401':
          description: Missing or invalid access token
          headers:
            WWW-Authenticate:
              schema: { type: string }
        '403': { description: Insufficient read permission }
        '404': { description: Not found within visible scope }
~~~

**`bearerFormat: JWT`** is a documentation hint and does not validate tokens itself. Under an HTTP bearer scheme, OpenAPI does not list scopes like OAuth2 flows; actual permissions must be documented in descriptions/policies and verified by tests.

## 14. Exercise: Protecting a Multi-Tenant Orders API

Design a Spring MVC resource server exposing **GET /api/v1/orders/{id}**, **POST /api/v1/orders**, and **GET /api/v1/products/{id}**. The identity provider issues JWTs with **iss, aud, sub, scope, tenant_id**.

1. Write two ordered `SecurityFilterChain`s (API + fallback) with read/write scope rules; explain how `securityMatcher` differs from `requestMatchers`.
2. Configure a JWT decoder verifying issuer/audience/time/signature; demonstrate key rotation and rejection of wrong-audience tokens.
3. Block cross-tenant order queries in the repository/service, never trusting `tenant_id` in the request body.
4. Provide HTTP examples for 200, 401 + `WWW-Authenticate`, 403/404, and safe Problem Details.
5. Configure a stateless Bearer API, explain when CSRF **must not** be disabled, and test CORS preflight.
6. Write at least 8 tests covering scopes, tenants, bad tokens, actuator/fallback, and thread/async propagation.
7. Propose an opaque-introspection variant, analyzing latency, revocation, and fail-closed behavior.

**Deliverables:** Spring config, DTO/controller/service, OpenAPI, HTTP transcripts, and test matrix.

## 15. Pre-Deployment Checklist

- **Chain coverage:** no request falls outside every `SecurityFilterChain`; matchers/order tested.
- **Token trust:** signature, issuer, audience, time, key rotation; never accept ID tokens as access tokens.
- **Authorities:** `SCOPE_`/`ROLE_` and claim mappings match issuer without self-granting privileges.
- **Authz:** resource/tenant, pagination, caching, background jobs, and SSE checked in service.
- **HTTP:** 401/403 and `WWW-Authenticate` accurate; 2xx never leaks unauthorized data.
- **Browser:** separate CORS preflight handling; CSRF aligned with actual credential type.
- **Ops:** TLS, no token logging, fail-closed on IdP outage, appropriate metrics/alerts.
- **Tests:** MockMvc for filters/rules, real JWT/JWKS for decoder, database tests for BOLA.

**Conclusion:** **`SecurityFilterChain` governs how requests are screened; the resource-server decoder validates access tokens; authorization rules and services protect operations and individual resources**. A trustworthy API does not stop at seeing a valid Bearer token: it validates **issuer, audience, scope, tenant, and data access**, proven by HTTP/security tests.

# SecurityContext After a Valid Token in a Resource Server

## 1. Context: What Happens Once a Token Is Valid?

When a client calls an API with an **access token**, the Resource Server must determine whether the token can be trusted under the API's policy. If all required checks pass, Spring Security creates an `Authentication` object representing the authenticated identity and mapped permissions, then stores it in the `SecurityContext` for processing the request.

That is a crucial handoff: an **external token** becomes **verified authentication data that internal application components can consume**. From here, authorization filters, controllers, and services can determine who is calling, what they are allowed to do, and whether access to a specific resource must be denied.

This lesson belongs to the **Resource server** chapter in the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The material connects directly to the trust model and secure token lifecycle: JWT/opaque tokens, access/refresh tokens, authentication and authorization in OAuth 2.0/OIDC, validating claims, issuer, audience, scope, expiration, revocation status, and preventing token theft or replay.

**Example scope:** Spring Security 6, Spring Boot 3, Servlet applications with APIs protected by OAuth 2.0 Bearer access tokens. WebFlux-specific behavior is explained toward the end. Exact configuration, APIs, and runtime behavior may vary by library version.

### Learning Objectives

After this lesson, you will be able to:

1. Describe the path from `Authorization: Bearer ...` to `SecurityContextHolder`.
2. Distinguish among `SecurityContext`, `Authentication`, `principal`, `credentials`, `authorities`, and token claims.
3. Recognize the differences between a JWT Resource Server and an opaque-token Resource Server.
4. Apply `Authentication` to scope checks, object-level access control, and controllers/services.
5. Explain per-request lifecycles, `ThreadLocal` limitations, `401`/`403` errors, and cases involving revoked tokens.
6. Test both **token decoding/validation** and **post-authentication authorization** without conflating the two steps.

## 2. Processing Flow from Bearer Token to SecurityContext

A client sends a request:

```http
GET /api/orders/ord-42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

Typical flow in Spring Security Servlet:

```mermaid
sequenceDiagram
    participant C as Client
    participant F as BearerTokenAuthenticationFilter
    participant A as AuthenticationManager / Provider
    participant V as JWT decoder / Opaque introspector
    participant H as SecurityContextHolder
    participant Z as AuthorizationFilter / Method Security
    participant R as Controller / Service

    C->>F: Request + Bearer access token
    F->>A: Authenticate token
    A->>V: Verify signature / introspection and token constraints
    V-->>A: Verified claims/attributes
    A-->>F: Authenticated Authentication + authorities
    F->>H: Store Authentication in SecurityContext
    F->>Z: Continue request processing
    Z->>H: Retrieve current Authentication
    alt Authorized by policy
        Z->>R: Execute business logic
        R-->>C: 2xx / result
    else Unauthorized
        Z-->>C: 403 Forbidden
    end
    Note over H: Context is cleared when request completes
```

Steps to understand clearly:

1. **Extract the Bearer token:** `BearerTokenAuthenticationFilter` typically reads the token from the `Authorization` header. If a syntactically valid token cannot be extracted or the token is rejected, the request may return 401 depending on the case and configuration.
2. **Authenticate the token:** `AuthenticationManager` delegates to the appropriate provider. For JWTs, this is `JwtAuthenticationProvider` and `JwtDecoder`; for opaque tokens, `OpaqueTokenAuthenticationProvider` and `OpaqueTokenIntrospector`.
3. **Map identity and permissions:** from claims or introspection attributes, the provider builds an authenticated `Authentication` object. Scopes/claims become `GrantedAuthority` instances only according to **configured mapping rules**.
4. **Store in the current context:** the filter places `Authentication` into `SecurityContextHolder`, making it readable to downstream components on the same request execution path.
5. **Authorize:** evaluate `requestMatchers`, `@PreAuthorize`, ownership, or business rules. **A valid token does not automatically grant access to every endpoint.**
6. **Complete the request:** the relevant Spring Security filter clears or restores the context appropriately so authentication information from request A never leaks into request B.

> You must distinguish "being allowed to trust that a token was issued by a valid authority" from "being allowed to perform a specific operation." Authorization is a separate decision made using `Authentication` and business data.

## 3. What Does SecurityContext Contain?

`SecurityContext` is a container holding the current `Authentication`. In a traditional Servlet application, you can access it via:

```java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();
```

Logical structure:

```text
SecurityContextHolder
└── SecurityContext (context bound to the current request execution)
    └── Authentication
        ├── principal       : identity/object representing the caller
        ├── credentials     : credential data, depending on Authentication type
        ├── authorities     : set of converted GrantedAuthority objects
        ├── details         : auxiliary information, depending on auth mechanism
        ├── name            : identifier name provided by Authentication
        └── authenticated   : authenticated flag of the Authentication
```

| Concept | Meaning | Security notes |
| --- | --- | --- |
| `SecurityContextHolder` | Context access point in Servlet; defaults to a `ThreadLocal`-based strategy. | Do not treat it as a global variable holding a single application-wide user. |
| `SecurityContext` | Object holding `Authentication`. | May be empty or contain anonymous authentication; check before casting. |
| `Authentication` | Authenticated identity, mapped authorities, and related attributes. | Trust it only when populated by a trusted authentication chain. |
| `principal` | May be a `Jwt` or `OAuth2AuthenticatedPrincipal`. | Do not assume it is always `UserDetails`, `String`, or a database `User` entity. |
| `authorities` | Permissions represented as `GrantedAuthority`, e.g., `SCOPE_orders:read`. | A scope does not automatically mean permission to view **every** order. |
| `credentials` | Implementation-specific value that may hold token-related data. | Never log, return in HTTP responses, or arbitrarily persist contexts/tokens. |
| `authenticated` | Marked authenticated by the provider. | Do not assume the token remains valid indefinitely after the check point. |

**`SecurityContext` is not an OAuth session store, a user database, or a token revocation list.** It is the authentication result that the current request uses in security logic.

### Example with a Verified JWT

Suppose an illustrative JWT access token carries these claims:

```json
{
  "iss": "https://issuer.example.test",
  "sub": "user-123",
  "aud": ["orders-api"],
  "exp": 1893456000,
  "nbf": 1893450000,
  "scope": "orders:read orders:write",
  "tenant_id": "tenant-7"
}
```

This is an **illustrative payload**, not proof of authentication: anyone can fabricate a JSON object like this. The Resource Server creates a trusted authentication object only after checking the signature (for signed JWTs), allowed keys/algorithms, expiration, issuer, audience, and any applicable conditions. If checking `tenant_id`, revocation state, `token_use`, or token type is required, the system must explicitly implement and enforce those constraints.

Under the common default scope mapping in Spring Security JWT Resource Server, the result might be:

```text
Authentication type : JwtAuthenticationToken
name                : user-123       (derived from sub by default)
principal           : Jwt verified by the decoder
authorities         : [SCOPE_orders:read, SCOPE_orders:write]
isAuthenticated     : true
```

Nothing guarantees that a `roles: ["ADMIN"]` claim automatically becomes `ROLE_ADMIN`. That happens only if the application configures a matching converter. Likewise, `tenant_id` is not a permission by itself: it must be enforced in resource-scoping policies.

## 4. How Do JWT and Opaque Tokens Create Authentication Differently?

| Aspect | JWT access token | Opaque access token |
| --- | --- | --- |
| How it is verified | The Resource Server uses `JwtDecoder` to check the token, typically verifying signatures with JWKS keys and required claims. | The Resource Server calls an introspection endpoint via `OpaqueTokenIntrospector` or equivalent to see if the token is `active` and obtain permitted attributes. |
| Common Authentication type | `JwtAuthenticationToken` | `BearerTokenAuthentication` |
| Common Principal | `Jwt` | `OAuth2AuthenticatedPrincipal` |
| Permission data | Claims mapped by a converter, typically `scope` or `scp` into `SCOPE_...`. | Scopes/attributes from introspection mapped into authorities. |
| Token revocation | Offline-verified JWTs do not automatically detect early revocation without extra mechanisms; typically remain accepted until `exp`. | Introspection results can reflect revocation state, though introspection caching must follow an acceptable policy. |
| What must be configured | Signature, allowed algorithms, issuer, audience, expiration, and permission rules. | Authentication to the introspection endpoint, `active`, audience/issuer rules or token bindings per system contract, and permission rules. |

**JWT/opaque** describes the format of an access token; **access/refresh token** describes its intended use. Resource Servers normally accept **access tokens** to protect APIs. A refresh token belongs to the client's token-renewal flow with the Authorization Server; it must never be treated as an access token. An **OIDC ID token** primarily proves an authentication event to the client; it is not automatically a valid credential for calling a Resource Server.

Never assume every issuer uses identical claim names. Especially with opaque introspection, returned fields depend on the Authorization Server and custom introspector.

## 5. From Claims to Authorities: Provenance and Trust Boundaries

A typical authorization policy has three layers:

1. **Token valid for this API:** verify trusted issuer, signature or introspection, expiration, audience matching the Resource Server, plus any extra policy constraints. A wrong audience must be rejected **at authentication**, without waiting for authorization.
2. **Permission to invoke the operation:** for example, `scope=orders:read` maps to `SCOPE_orders:read`, and security rules enforce `hasAuthority("SCOPE_orders:read")`.
3. **Permission on the specific object:** the caller may view `ord-42` only if it belongs to a tenant and/or owner the caller is permitted to access, even when the read-orders scope is present.

```mermaid
flowchart TD
    A[Bearer access token] --> B{Valid token and right audience?}
    B -- No --> C[401 Unauthorized]
    B -- Yes --> D[Authentication in SecurityContext]
    D --> E{Sufficient authority for API?}
    E -- No --> F[403 Forbidden]
    E -- Yes --> G{Authorized for specific record?}
    G -- No --> H[403 or 404 per policy]
    G -- Yes --> I[Process request]
```

### Scope, Role, and Ownership Do Not Replace Each Other

- **Scope** expresses permissions granted to an access token in an OAuth 2.0 context: `orders:read`, `orders:write`, etc.
- **Role** is the application's permission model: `ROLE_SUPPORT`, `ROLE_ADMIN`, etc., which is meaningful only when mapping and the role source are trusted and domain-appropriate.
- **Ownership/tenant policy** binds to actual data: which order belongs to which user or organization. This must be verified against server-managed data, not merely compared against a path parameter supplied by the client.

For example: `user-123`'s token has `SCOPE_orders:read` and audience `orders-api`, yet order `ord-99` belongs to `user-456`. The endpoint must still deny access to `ord-99` (a **BOLA/IDOR** vulnerability if this check is omitted).

### User Identifiers Must Be Scoped by Issuer

The same `sub` value can collide across two different Authorization Servers. If an API supports multiple issuers, a stable identifier typically must combine `(iss, sub)` rather than relying on `sub` alone system-wide. Claims such as `preferred_username` or email can change or be unverified; never use them arbitrarily as authorization keys.

## 6. Spring Security JWT Resource Server Example

### 6.1. Creating the Filter Chain and Checking Permissions

Java example for an order-reading endpoint. `issuer-uri` and `jwk-set-uri` can be supplied via environment configuration; the Resource Server must know which issuer and audience it accepts.

```java
@Configuration
@EnableMethodSecurity
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .csrf(csrf -> csrf.disable())
            .sessionManagement(sm ->
                sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()));

        return http.build();
    }
}
```

The classes in this example belong to Spring Security / Spring Framework: `HttpSecurity`, `SecurityFilterChain`, `SessionCreationPolicy`, `HttpMethod`, `@EnableMethodSecurity`, `@Configuration`, `@Bean`, and `Customizer`. Corresponding imports are omitted to focus on the processing flow.

`SessionCreationPolicy.STATELESS` explicitly states the API policy: do not create or rely on an `HttpSession` to remember `SecurityContext` as authentication proof for subsequent requests. Clients must send valid credentials on requests requiring authentication. **Stateless does not mean tokens cannot be revoked**; that is an Authorization Server / Resource Server architectural decision.

The example disables CSRF assuming the API **only accepts Bearer tokens in headers** and does not use cookies that browsers attach automatically. If the application also relies on cookies/sessions or other browser-attached credentials, appropriate CSRF protection must be designed rather than mechanically copying `csrf.disable()`.

### 6.2. Checking Issuer, Expiration, and Audience

Many systems configure an issuer and JWKS and forget **audience**. A valid signature only tells you the issuer signed the token; a token issued to call API A must not automatically work against API B. Configure the decoder to accept only tokens with the expected audience.

Illustrative validator on `NimbusJwtDecoder` (URI values come from the system's trusted configuration):

```java
@Bean
JwtDecoder jwtDecoder(
        @Value("${security.jwt.issuer}") String issuer,
        @Value("${security.jwt.jwk-set-uri}") String jwkSetUri,
        @Value("${security.jwt.audience}") String requiredAudience) {

    NimbusJwtDecoder decoder =
        NimbusJwtDecoder.withJwkSetUri(jwkSetUri).build();

    OAuth2TokenValidator<Jwt> standardChecks =
        JwtValidators.createDefaultWithIssuer(issuer);

    OAuth2TokenValidator<Jwt> audienceCheck = jwt ->
        jwt.getAudience().contains(requiredAudience)
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token",
                    "Token audience is not accepted by this API",
                    null
                ));

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(standardChecks, audienceCheck));

    return decoder;
}
```

Imports for the example: `JwtDecoder`, `NimbusJwtDecoder`, `Jwt`, `JwtValidators`, `OAuth2TokenValidator`, `OAuth2TokenValidatorResult`, `DelegatingOAuth2TokenValidator`, `OAuth2Error`, `@Bean`, `@Value`. Allowed verification algorithms and trusted key retrieval must be configured per the issuer's contract; never take key URIs or algorithms from uncontrolled token data.

`JwtValidators.createDefaultWithIssuer` provides standard checks for expiration and issuer. The audience validator is composed with those checks so calling `setJwtValidator` does not accidentally **replace** default validation. If the system needs to handle multiple issuers, multiple audiences, token types, or immediate revocation, the policy must be extended intentionally.

### 6.3. Accessing Authentication in a Controller

Spring MVC allows injecting `Authentication` or the mapped principal into handler methods. For JWTs:

```java
@RestController
@RequestMapping("/api")
public class IdentityController {

    @GetMapping("/me")
    public Map<String, Object> me(JwtAuthenticationToken auth) {
        Jwt jwt = auth.getToken();

        return Map.of(
            "subject", jwt.getSubject(),
            "issuer", jwt.getIssuer().toString(),
            "authorities", auth.getAuthorities().stream()
                .map(GrantedAuthority::getAuthority)
                .toList()
        );
    }
}
```

This snippet is for illustration only: `/api/me` returns selected attributes and must be protected with `authenticated()`; in production, limit returned fields to what is needed and avoid exposing all authorities or issuer details unnecessarily. Never return or log the raw access token string.

You can use `@AuthenticationPrincipal Jwt jwt` when you only need JWT claims, or retrieve `Authentication` from `SecurityContextHolder` in a service operating within the request context. However, passing a **normalized subject or domain actor object** into the business layer typically keeps code easier to test and less coupled to the security framework.

### 6.4. Checking Permissions on a Specific Resource

```java
@Service
public class OrderQueryService {
    private final OrderRepository repository;

    public OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderDto getOrder(String orderId, String subject, String tenantId) {
        Order order = repository.findByIdAndTenantId(orderId, tenantId)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Order not found"));

        if (!order.getOwnerSubject().equals(subject)) {
            throw new AccessDeniedException("Not allowed to read order");
        }
        return OrderDto.from(order);
    }
}
```

This is example code: `OrderRepository`, `Order`, and `OrderDto` are project-defined domain types. The authenticated controller must obtain `subject` and `tenantId` from a **verified, normalized source** (such as a verified JWT together with server-trusted tenant-mapping logic); never take them raw from a query string and pass them to the service. With multiple issuers, use a composite actor identifier such as `issuer + subject` to avoid collisions.

In practice, ownership policy may live in an authorization service invoked via method security; the example simply highlights that having an authority is a **necessary**, not necessarily **sufficient**, condition for accessing a data object.

## 7. Opaque Tokens: Same SecurityContext, Different Authentication Mechanism

If the API uses opaque access tokens, the Resource Server typically configures introspection:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .csrf(csrf -> csrf.disable())
        .sessionManagement(sm ->
            sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth -> oauth
            .opaqueToken(Customizer.withDefaults()));

    return http.build();
}
```

With typical Spring Boot configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://issuer.example.test/oauth2/introspect
          client-id: resource-server-client
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
```

The sample `client-secret` is read from a secret manager or environment variable in the deployment environment; never store real secrets in a repository. **Choose JWT or opaque according to the configured model; the two filter chains above are alternatives**, so do not define two `apiSecurity` beans with the same name in a single application.

When introspection succeeds, the application normally receives `BearerTokenAuthentication`. To write code that works with both JWT and opaque tokens, interact with `Authentication` or an adapter that converts the principal into a domain actor:

```java
@GetMapping("/api/actor")
public Map<String, Object> actor(Authentication authentication) {
    return Map.of(
        "name", authentication.getName(),
        "authorities", authentication.getAuthorities().stream()
            .map(GrantedAuthority::getAuthority).toList()
    );
}
```

`Authentication.getName()` is fine for simple display or technical logging, but **is not guaranteed to always correspond to a stable domain subject** across changes in provider, issuer, or converter. When business logic needs a normalized subject, issuer, and tenant, build a dedicated `CurrentActor` from thoroughly verified and validated data.

With introspection, checking `active` is necessary but does not replace API-specific constraints: accept only tokens intended for the appropriate resource; validate scope, issuer, client, and other attributes required by the authorization contract. Also account for introspection endpoint latency, caching, and network failures.

## 8. How Long Does SecurityContext Live?

### 8.1. Servlet Context Is Bound to Request Execution

In standard Servlet applications, `SecurityContextHolder` defaults to `ThreadLocal`: during processing, components on the same thread can read the current context. Spring Security establishes and clears the context according to the filter chain lifecycle. It is not a permanent property of a thread or a user.

```text
Request A, thread #12:
  Verify token A -> SecurityContext(A) -> Controller A -> clear context

Request B, thread #12 reused:
  Verify token B -> SecurityContext(B) -> Controller B -> clear context
```

If an application manually sets `SecurityContextHolder` without cleaning it up properly, thread pooling can leak identity from a previous request into the next request. Generally, let Spring Security manage it; if you create a context manually inside a special execution block, wrap it in proper lifecycle/cleanup handling and never store the context in a static field.

### 8.2. A Stateless API Still Has a SecurityContext per Request

A common misconception is: "we don't use sessions, so there is no `SecurityContext`." In fact, stateless simply means **subsequent requests do not rely on a server session from an earlier request to restore authentication**. The Resource Server still needs a temporary context for authorization filters, method security, and application code.

Depending on Spring Security configuration, the context may be stored in request attributes during internal dispatches; this does not mean the API has switched to HTTP session authentication across requests. When verifying exact behavior, inspect the `SecurityContextRepository` and `SessionCreationPolicy` of the active filter chain.

### 8.3. Async, Thread Pools, and WebFlux

- **`@Async`, `CompletableFuture`, executors:** tasks running on another thread **do not automatically** inherit the request thread's context. Spring Security provides wrappers such as `DelegatingSecurityContextRunnable`, `DelegatingSecurityContextExecutor`, or built-in propagation support; use them only when genuinely needed and clean up afterward. Avoid `MODE_INHERITABLETHREADLOCAL` as a general solution for thread pools.
- **Tasks running after the request finishes:** the propagated authentication context is only a snapshot of identity and permissions at that moment. For sensitive or long-running operations, re-check permissions and session/token status as required, especially after revocation.
- **WebFlux:** do not assume Servlet's `ThreadLocal`-based `SecurityContextHolder`. Reactive Spring Security uses `ReactiveSecurityContextHolder` backed by Reactor Context; the security context flows through the reactive pipeline rather than relying solely on the current thread.

**Rule:** `SecurityContext` describes the authentication bound to the current execution flow, not proof that the token will stay valid forever or that background jobs hold the same privileges.

## 9. Post-Authentication: 401, 403, and Common Misunderstandings

| Scenario | Assessment | Typical outcome |
| --- | --- | --- |
| No Bearer token sent to an endpoint requiring login | No authenticated identity to access the API. | **401 Unauthorized**, typically with `WWW-Authenticate: Bearer`. |
| Expired JWT, bad signature, wrong issuer, or wrong audience for API | Token fails authentication; no valid authentication created. | **401**, usually with `invalid_token` in the Bearer challenge. |
| Opaque token with `active=false` | Token rejected during introspection. | **401**. |
| Valid token, missing `SCOPE_orders:write` | Authenticated, but operation not permitted. | **403 Forbidden**, optionally with `insufficient_scope`. |
| Valid token and sufficient scope, but accessing another user's order | Not permitted for the specific object. | **403** or **404** per anti-enumeration policy. |
| `permitAll` endpoint, but request voluntarily sends an **invalid** Bearer token | The authentication filter may still attempt to validate the sent token. | May receive **401** even though anonymous access is allowed, depending on the filter chain. |
| JWT with valid signature, but revoked at the Authorization Server | If the API only verifies signature/`exp` offline, it does not automatically detect revocation. | May still be accepted until `exp` unless a denylist, version check, or introspection is in place. |

Exact HTTP status codes also depend on `AuthenticationEntryPoint`, `AccessDeniedHandler`, policy, and application exception handlers. For Bearer access tokens, returning standard responses and `WWW-Authenticate` headers helps clients distinguish missing credentials, bad tokens, and insufficient scopes.

### Do Not Infer Full Authorization from `isAuthenticated()` Being True

An authenticated `Authentication` does not guarantee:
- The token has the right audience if the decoder/introspector **is not configured** to check audience.
- The token has not been revoked if the Resource Server lacks a revocation-status update mechanism.
- The user is still active in the business database if no such check exists.
- The caller is allowed to view any arbitrary record of the same resource type.
- The principal has been mapped to the right tenant or account.

`Authentication` is trustworthy only within **the scope of the checks the system actually performed**. Therefore, define the mandatory checks before relying on it for authorization.

## 10. Common Implementation Mistakes and Fixes

### Mistake 1: Manually Parsing a JWT and Putting Claims into SecurityContext

Application code that merely Base64-decodes the payload and constructs an authenticated `UsernamePasswordAuthenticationToken` **without verifying signature, issuer, audience, and expiration** is a vulnerability: an attacker can alter `sub` or `scope` to impersonate anyone. Use `JwtDecoder` and the appropriate authentication provider, properly configuring all validators, keys, and audience checks.

### Mistake 2: Relying on `hasRole("ADMIN")` When the JWT Only Has `scope`

By default, `JwtGrantedAuthoritiesConverter` typically reads scopes and adds the `SCOPE_` prefix. Thus `hasRole("ADMIN")` checks `ROLE_ADMIN`, which does not match `SCOPE_admin`. If the system genuinely needs roles, design an explicit mapping from a trusted claim to `GrantedAuthority`, alongside any scopes to preserve, rather than renaming arbitrarily.

### Mistake 3: Trusting `X-User-Id` Despite Having an Authenticated Principal

Arbitrary headers from the internet do not carry the trustworthiness of `Authentication`. Identity and permissions must come from the principal verified through the authentication chain, or from a trusted gateway over a protected channel with clear anti-spoofing configuration.

### Mistake 4: Passing Context into Thread Pools Without Lifecycle Control

Storing `SecurityContext` in singletons, static caches, or misusing global `SecurityContextHolder` modes can cause user A's request to execute with user B's permissions. Use request-scoped contexts and supported context-propagation utilities; avoid retaining tokens longer than necessary.

### Mistake 5: Logging the Entire JWT or Authentication

`JwtAuthenticationToken` may hold the `Jwt` and raw token value. Logs, tracing, and error messages must never expose bearer credentials, because anyone possessing a still-valid token can reuse it. When observability is needed, log event IDs, issuer, safely handled subject, decision, and correlation IDs per your data-protection policy.

### Mistake 6: Treating Token Validation as Revocation Enforcement

A signed JWT does not become invalid on user logout, refresh-token revocation, or account lock unless the Resource Server checks an appropriate state source. Depending on requirements, use short TTLs, `jti` denylists, session versions, introspection, or policy-service calls; evaluate latency and consistency trade-offs.

### Mistake 7: Granting Permissions Based on Claims Without Clear Semantics

Claims like `roles`, `groups`, and `tenant_id` must have a well-defined issuer, issuance semantics, and audience binding. A role granted in another application does not necessarily imply equivalent rights in this API; map claims in the Resource Server's own context.

## 11. Testing Both Authentication and Authorization Layers

Testing should verify both that **the token is accepted appropriately** and that **permissions derived from authentication are enforced**.

| Test case | What it must prove |
| --- | --- |
| Missing token or invalid signature | Protected endpoint does not create a valid `Authentication`; returns 401. |
| Unexpired token with `aud` for another API | Decoder or token check rejects with 401. |
| Token with past `exp` or future `nbf` | Token is rejected per configured clock skew. |
| Valid token, `scope=orders:read` | `SCOPE_orders:read` appears in mapped authorities. |
| Valid token lacking required scope | 403 at the corresponding protected endpoint/method. |
| Valid token and scope, wrong owner/tenant | 403 or 404 per business policy. |
| Two requests on a reused thread, different users | Context from the earlier request never leaks into the next request. |
| Opaque token rejected by introspection | No valid authentication created; 401. |
| Unexpired JWT already revoked under mandatory policy | API rejects via the implemented revocation mechanism. |
| Async tasks or WebFlux | Principal is neither lost nor misattributed, and does not carry stale unauthorized privileges. |

Example authorization test using Spring Security Test and MockMvc:

```java
mockMvc.perform(get("/api/orders/ord-42")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());

mockMvc.perform(get("/api/orders/ord-42")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:write"))))
    .andExpect(status().isForbidden());
```

This snippet **only illustrates testing authorization** assuming the controller/service succeeds when the right authority is present; mock repositories, ownership data, and fixtures must be set up accordingly. Spring Security Test's `jwt()` creates a synthetic authentication object and **does not actually verify token signatures, issuer, audience, or revocation**. To test those checks, add integration tests using a real `JwtDecoder` (or controlled introspection endpoint/test double), tokens with varying signatures/issuers/audiences/states, and a Resource Server running through the real filter chain.

Specifically, testing "valid token" must never rely solely on setting `SecurityContextHolder` directly in a unit test; doing so bypasses the most critical security boundary at the entry point.

## 12. Scenario Exercise

An e-commerce system has three APIs: `catalog-api`, `orders-api`, and `billing-api`. The Authorization Server signs JWTs with the same key for all three APIs. A client obtains a JWT containing:

```json
{
  "iss": "https://issuer.example.test",
  "sub": "staff-21",
  "aud": ["catalog-api"],
  "scope": "catalog:read orders:read",
  "exp": 1893456000
}
```

The client attempts to send this JWT to `GET /api/orders/ord-42` on `orders-api`. The Resource Server checks only signature, `iss`, `exp`, and scope, so it builds a `JwtAuthenticationToken` with authority `SCOPE_orders:read` and returns the order data.

**Questions:**

1. Which check was missing, even though the token has a valid signature and `scope=orders:read`?
2. Once the missing check is added, should the error occur before or after placing `Authentication` into `SecurityContext`?
3. If the token had the right audience `orders-api` and sufficient scope, what check is still required before returning `ord-42`?
4. If a token from a different issuer has the same `sub=staff-21`, should the backend automatically treat it as the same user?
5. If a JWT has been revoked while still unexpired, what else does the Resource Server need in order to reject it immediately?

**Suggested answers:** `aud` validation is missing, so the token must be rejected at the authentication layer with 401 before creating a valid authentication object; a matching scope cannot fix a wrong audience. Even when the audience matches, the service must still verify permissions on the order/tenant. With multiple issuers, identity must be qualified by the issuer; to achieve early revocation, a revocation-state check is needed beyond signature and `exp`.

## 13. Summary and Self-Check

Verify whether you can briefly answer the following questions without looking back at the text:

- Why is `Authentication.isAuthenticated() == true` not enough to decide access to an invoice?
- How does `JwtAuthenticationToken` differ from `BearerTokenAuthentication` in principal and data source?
- If the `scope` claim contains `orders:read`, which authority is typically created by default?
- Why must `SecurityContextHolder` in Servlet applications be cleared at the end of a request, and why do thread pools and async tasks complicate this?
- In Spring Security Test, does `jwt()` verify a real JWT signature?
- Why must `billing-api` reject a JWT whose audience is only `catalog-api`, even when they share the same issuer and key?

**Key takeaway:** `SecurityContext` is how Spring Security makes the **authentication result** available to the rest of the request. The trustworthiness of that result depends on the configured validators, providers, authority mappings, and revocation policies. Even after a token is valid, the application must still verify permission to perform the action and permission to access the **specific data object**.

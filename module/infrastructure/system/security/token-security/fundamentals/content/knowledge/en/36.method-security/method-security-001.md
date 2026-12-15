# @PreAuthorize with token authority

## 1. Why check permissions at the method level?

In a Java application using Spring Security, successfully validating an **access token** only answers the question: *Is this credential valid under the Resource Server's policy?* An API must also answer: *Is the caller allowed to perform this specific operation and access this specific record?*

`@PreAuthorize` is a Spring Security annotation used in **method security** to evaluate an authorization expression **before invoking the method body**. For example:

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto getOrder(String orderId) {
    return orderQueries.loadOrder(orderId);
}
```

This example illustrates the concept; `OrderDto` and `orderQueries` are hypothetical domain components. When method security works properly, the method executes only if the current `Authentication` has the `SCOPE_orders:read` authority. However, checking such a scope **does not prove** that the caller is allowed to view the **order with a specific ID**. This lesson adds owner/tenant checks to prevent cross-tenant or cross-user data access.

This topic belongs to the **Method security** chapter in the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, focusing on the trust model and lifecycle of access/refresh tokens, JWT/opaque tokens, claims, `scope`, `audience`, OAuth 2.0/OIDC verification, and defenses when a bearer token is stolen or replayed.

After this lesson, you will be able to:

- Enable `@EnableMethodSecurity` and use `@PreAuthorize` on Spring-managed services.
- Understand the path **Authorization header → token verifier → Authentication → GrantedAuthority → SpEL expression**.
- Distinguish `hasAuthority('SCOPE_…')` from `hasRole('…')`, avoiding incorrect authority mapping from claims.
- Combine authorities with **owner/tenant/business object** permissions and choose low-risk checking patterns.
- Recognize proxy/self-invocation pitfalls, 401/403 responses, MockMvc testing, and the limits of method security against token theft/replay.

## 2. Trust model: where do authorities come from?

In OAuth 2.0, the **Authorization Server (AS)** issues an access token to a client according to the permitted grant and policy. The client presents the token to the **Resource Server (RS)** via an appropriate mechanism, commonly:

```http
GET /api/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
```

The string `<ACCESS_TOKEN>` is an illustrative placeholder. If the token is a **JWT**, the RS verifies the signature, issuer, audience, expiration, and token constraints; if the token is **opaque**, the RS typically verifies it via introspection or a trusted stateful mechanism. After validation, Spring Security creates an `Authentication` containing the identity and `GrantedAuthority` instances.

```mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization Server
    participant F as Spring Security filter
    participant V as JwtDecoder / Introspector
    participant M as Method Security
    participant S as Service
    C->>AS: Valid authorization flow
    AS-->>C: Access token with appropriate scope
    C->>F: Authorization: Bearer access-token
    F->>V: Verify token and claims
    V-->>F: Principal + verified authority data
    Note over F: Converter creates Authentication and GrantedAuthority
    F->>M: Invoke Spring bean method via proxy
    M->>M: Evaluate @PreAuthorize
    alt Missing permission
        M-->>C: Deny (typically HTTP 403 in web APIs)
    else Sufficient permission
        M->>S: Allow method execution
        S-->>C: Result scoped by object permissions
    end
```

**Three decision layers that must be distinguished:**

| Layer | Question | Responsible component |
| --- | --- | --- |
| **Authentication** | Is the token valid, issued by the right issuer, intended for this API, unexpired, and of the right type? | `JwtDecoder` or opaque token introspector/validator |
| **Authority mapping** | Which permissions from the valid token are turned into `GrantedAuthority`? | `JwtAuthenticationConverter`, `JwtGrantedAuthoritiesConverter`, or custom converter |
| **Authorization** | Is this method, with these specific parameters and resource, allowed to be called? | `@PreAuthorize`, policy bean, service/repository layer |

**Do not extract authorities from an unverified JWT payload.** Base64URL-decoding a JWT into JSON does not prove a valid signature; an unverified token containing `"role": "ADMIN"` cannot become a trusted authority. Even a token with a valid signature must have an `aud` intended for the Resource Server and the right purpose (an access token, not an OIDC ID token).

## 3. How does Spring Security interpret scope into authority?

Suppose the AS issues an illustrative JWT **access token** payload:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read orders:write",
  "tenant_id": "tenant-a",
  "iat": 1795400000,
  "exp": 1795400300
}
```

This is JSON, **not yet a signed JWT**. After the RS verifies the token and the default converter runs, the two scopes typically become:

```text
scope: "orders:read orders:write"
     |
     v
GrantedAuthority("SCOPE_orders:read")
GrantedAuthority("SCOPE_orders:write")
```

Spring Security Resource Server typically reads `scope` (a space-delimited string) or `scp` (depending on format), then adds the default **`SCOPE_`** prefix. Actual conventions should be verified against the framework version and the AS token contract.

| Condition to check | Appropriate expression | Explanation |
| --- | --- | --- |
| Read orders | `hasAuthority('SCOPE_orders:read')` | Matches the authority string corresponding to the scope |
| Write orders | `hasAuthority('SCOPE_orders:write')` | Not synonymous with permission to view/edit all orders |
| Has either permission | `hasAnyAuthority('SCOPE_orders:read', 'SCOPE_orders:admin')` | Accepts any of the listed authorities |
| Has both permissions | `hasAuthority('SCOPE_orders:read') and hasAuthority('SCOPE_orders:write')` | The `and` expression requires both conditions to be true |
| Has role ADMIN mapped to `ROLE_ADMIN` | `hasRole('ADMIN')` | Spring typically adds the `ROLE_` prefix for roles |
| Has literal authority `ROLE_ADMIN` | `hasAuthority('ROLE_ADMIN')` | Directly compares the authority string |
| Only requires being authenticated | `isAuthenticated()` | Does not require a specific scope; usually **insufficient** for sensitive operations |

**Common mistake:** Using `hasRole('orders:read')` to check an OAuth scope. Under the default configuration, `hasRole` looks for the `ROLE_orders:read` authority, whereas the converter typically produces `SCOPE_orders:read`. The result can be a 403 even when the token is valid.

If the AS issues `roles: ["ADMIN"]` or `permissions: ["orders:approve"]`, Spring Security **does not by default** convert arbitrary custom claims into authorities. To avoid over-privileging, the Resource Server should only map claims whose structure and semantics have been **agreed upon with a trusted issuer**.

## 4. Enabling method security in Spring Boot

With Servlet-based Spring Security using the modern DSL, enable annotated methods:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
    // pre/post method authorization is enabled by default.
}
```

`@EnableMethodSecurity` activates method-level authorization, including `@PreAuthorize` under the default configuration. This usage belongs to modern Spring Security; older applications may use different APIs, so check the project's version before copying.

### 4.1. Configuring Resource Server to accept JWT

```yaml
# application.yml: URL is an example only
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
```

The application needs the appropriate Spring Security OAuth2 Resource Server and JWT support dependencies. `issuer-uri` establishes trust for the issuer/JWKS as supported by the framework; **do not assume** this automatically checks `aud` across all Spring Security/Boot versions. The RS must configure an audience validator or appropriate audience property to accept only access tokens intended for `orders-api`.

HTTP protection and method security configurations can be combined:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ResourceServerConfig {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // Only consider disabling CSRF for pure Bearer-header APIs without cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

Explanation:

1. `oauth2ResourceServer().jwt()` processes bearer JWTs, creating `JwtAuthenticationToken` and authorities from the verified token.
2. HTTP rules are the **first line of defense**; `@PreAuthorize` adds a check point before calling the method, especially when the method is invoked through multiple entry points.
3. `SessionCreationPolicy.STATELESS` does not persist `SecurityContext` as an RS authentication session; it does not remove the responsibility to authenticate every request.
4. `anyRequest().denyAll()` closes unpermitted routes; add routes and permissions according to the real design.
5. Disabling CSRF here only applies when the API truly **does not use automatically attached cookie credentials**. If cookies/BFF/sessions are used, proper CSRF protection must be designed.

**Opening HTTP routes alone is not enough.** If a service method can be called from another controller, scheduled task, message handler, or internal code, method security can provide consistent protection **when calls go through a Spring proxy and have an appropriate Authentication**. For system tasks without a user, design separate service boundaries and policies—do not forge an `Authentication` to bypass annotations.

## 5. Using @PreAuthorize in services and controllers

A simple service example:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderDto read(String orderId) {
        return orderQueries.read(orderId);
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:write')")
    public OrderDto update(String orderId, UpdateOrderRequest request) {
        return orderCommands.update(orderId, request);
    }
}
```

`OrderDto`, `UpdateOrderRequest`, `orderQueries`, and `orderCommands` are illustrative components that must be declared/injected in the project. The example illustrates a **scope gate**, which is not yet sufficient for checking owner, tenant, field-level limits, and business state.

For endpoints or services that only require authentication, you can use:

```java
@PreAuthorize("isAuthenticated()")
public ProfileDto viewMyProfile() {
    return profileService.currentProfile();
}
```

However, in a multi-user API, the `isAuthenticated()` expression does not ensure a user is allowed to view someone else's profile if the method accepts an arbitrary ID. Design the API around `/me` or enforce object permissions in the service/repository.

### 5.1. When is @PreAuthorize evaluated?

`@PreAuthorize` uses a Spring Security expression based on SpEL, with the **`Authentication` in `SecurityContext`** at the time the method is called. A method interceptor via a Spring AOP proxy evaluates the condition **before running the method body**:

```text
Controller
   |
   v
Spring bean proxy
   |
   +-- @PreAuthorize expression -> false -> AccessDeniedException
   |
   +-- @PreAuthorize expression -> true  -> invoke service method
```

Prerequisites for it to work: method security is enabled; the method is Spring-managed and the call actually passes through the proxy/interceptor; an appropriate authentication context is established. A direct call from one method to another on the **same instance** (`this.otherMethod()`) typically **does not pass through the Spring proxy**, so annotations on `otherMethod` may not be enforced. Similarly, be careful with methods that cannot be proxied/intercepted, beans instantiated manually with `new`, or async execution paths that do not propagate `SecurityContext`.

**Design principle:** Place `@PreAuthorize` on public service boundaries invoked via Spring beans; test by calling injected beans rather than only invoking methods directly in proxy-less unit tests.

## 6. Token authority and per-record permissions: preventing BOLA/IDOR

Suppose a user has a valid token with `scope=orders:read`. If the service only checks the scope and then runs `findById(orderId)`, they could guess order IDs belonging to another tenant. This is a **Broken Object Level Authorization (BOLA)** or IDOR vulnerability.

A stronger expression needs to **combine scope and data constraints**:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') " +
    "and @orderAccessPolicy.canRead(authentication, #orderId)"
)
public OrderDto readOrder(@P("orderId") String orderId) {
    return orderQueries.readVisibleOrderForCurrentPrincipal(orderId);
}
```

`@P` is `org.springframework.security.access.method.P`; it supports naming parameters for SpEL without relying on compiler parameter name metadata. `OrderDto` and `orderQueries` are hypothetical business examples. `readVisibleOrderForCurrentPrincipal` **must itself restrict data by the verified principal/tenant**, rather than querying broadly by ID and relying entirely on the prior check.

An illustrative policy bean:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.stereotype.Component;

@Component("orderAccessPolicy")
public class OrderAccessPolicy {
    private final OrderRepository orders;

    public OrderAccessPolicy(OrderRepository orders) {
        this.orders = orders;
    }

    public boolean canRead(Authentication authentication, String orderId) {
        if (!(authentication instanceof JwtAuthenticationToken jwtAuth)) {
            return false;
        }

        Jwt jwt = jwtAuth.getToken();
        String subject = jwt.getSubject();
        String tenantId = jwt.getClaimAsString("tenant_id");
        if (orderId == null || orderId.isBlank() ||
            subject == null || subject.isBlank() ||
            tenantId == null || tenantId.isBlank()) {
            return false;
        }

        return orders.existsByIdAndTenantIdAndOwnerSubject(
            orderId, tenantId, subject);
    }
}
```

`OrderRepository` and `existsByIdAndTenantIdAndOwnerSubject` are examples of a repository with corresponding ID, tenant, and owner attributes; method names must match the actual entity. Checking permissions by the `(iss, sub)` pair may be necessary in multi-issuer systems; this example assumes the **RS trusts only one issuer**, subjects are stable, and the `tenant_id` claim has a clear contract with the AS.

**Why are conditional queries still needed inside the service?** If permissions or ownership change between the time `canRead` checks and the time the service fetches data, a time-of-check to time-of-use (*TOCTOU*) gap can arise. Read/modify records via repository queries conditioned on owner/tenant, or apply transaction/locking/authorization matching the consistency requirements. `@PreAuthorize` adds a checkpoint, not a standalone replacement for data-level enforcement.

### 6.1. Do not take owner or tenant from client input for self-authorization

Anti-pattern:

```java
// WRONG by design when tenantId comes from a client-chosen request value:
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto read(String orderId, String tenantId) {
    return orders.findByIdAndTenantId(orderId, tenantId);
}
```

If an arbitrary `tenantId` comes from the request, an attacker can substitute another tenant. Compare against the **verified identity and context**, with tenant access authorized by the AS or an internal authorization service. Also do not assume a JWT containing a tenant claim grants access to every record within that tenant.

### 6.2. When to use hasPermission?

Spring Security provides the `hasPermission(...)` expression when the application configures a corresponding **`PermissionEvaluator`**. It can help check permissions on objects, but **does not provide domain ACL logic by default**. For small-to-medium systems, a policy bean `@orderAccessPolicy.canRead(...)` is often easier to read, test, and control queries; for complex requirements, a unified authorization service checking tenant/owner/dynamic permissions can be used.

## 7. Customizing authority mapping from JWT

If the AS uses `permissions` or `roles` instead of `scope`, the Resource Server must choose a mapping aligned with the token contract, after the **verification step**.

For example, a valid JWT contains:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "roles": ["MANAGER"]
}
```

The default `JwtGrantedAuthoritiesConverter` reads scopes and does not automatically generate `ROLE_MANAGER`. If both `SCOPE_orders:read` and `ROLE_MANAGER` are truly needed, two converters can be combined:

```java
import java.util.LinkedHashSet;
import java.util.Set;
import org.springframework.context.annotation.Bean;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

@Bean
JwtAuthenticationConverter jwtAuthenticationConverter() {
    JwtGrantedAuthoritiesConverter scopes = new JwtGrantedAuthoritiesConverter();

    JwtGrantedAuthoritiesConverter roles = new JwtGrantedAuthoritiesConverter();
    roles.setAuthoritiesClaimName("roles");
    roles.setAuthorityPrefix("ROLE_");

    JwtAuthenticationConverter converter = new JwtAuthenticationConverter();
    converter.setJwtGrantedAuthoritiesConverter(jwt -> {
        Set<GrantedAuthority> combined = new LinkedHashSet<>(scopes.convert(jwt));
        combined.addAll(roles.convert(jwt));
        return combined;
    });
    return converter;
}
```

This snippet is an example bean. **A custom `JwtAuthenticationConverter` is not automatically applied just by existing in the Spring context across all configurations**; it must be wired into the Resource Server:

```java
.oauth2ResourceServer(oauth2 ->
    oauth2.jwt(jwt ->
        jwt.jwtAuthenticationConverter(jwtAuthenticationConverter())
    )
)
```

This is a **DSL snippet**, not a standalone Java method. In a real application, inject the bean into the `SecurityFilterChain` configuration to avoid creating separate converter instances. If a custom converter **replaces** the default authorities source without merging scopes, `@PreAuthorize("hasAuthority('SCOPE_orders:read')")` may unexpectedly return 403.

**Do not treat every `roles` claim as trusted by default:** An AS may issue tokens for multiple clients/audiences; the RS must verify `aud`, `iss`, token type, and identity rules. If there are multiple issuers, a `ROLE_MANAGER` authority from issuer A may not have the same meaning as from issuer B; map according to the proper trust domain and dedicated policy.

## 8. Controlling 401 and 403 errors

| Scenario | Typical result in a standardly configured web API | Explanation |
| --- | --- | --- |
| Missing access token on a protected endpoint | `401 Unauthorized` and `WWW-Authenticate: Bearer` | No credential provided |
| Bearer JWT with invalid signature, expired, wrong `iss` or `aud` | `401`, possibly `invalid_token` | Fails to produce a valid authentication |
| Valid token but missing `SCOPE_orders:read` | `403 Forbidden`, possibly `insufficient_scope` | Identity is present but authority is missing |
| Token has scope but policy bean denies owner/tenant | `403 Forbidden` (or a custom response hiding resource existence) | Insufficient permission for the specific object |
| Method invoked outside HTTP without an `Authentication` | Authorization/authentication exception depending on context | Do not assume every exception automatically becomes HTTP 401 |
| Introspection/JWKS temporarily unavailable | Appropriate infrastructure error, possibly `5xx` | Do not accept tokens that cannot be verified |

At the web layer, Spring Security has components that translate authentication and access errors into HTTP responses. `@PreAuthorize` itself **does not directly determine the entire HTTP status**: the outcome also depends on the filter chain, authentication entry point, access denied handler, and how the application handles exceptions.

Do not include access tokens, refresh tokens, full JWT claims, `Authorization` contents, or sensitive stack traces in error responses. Clients should only know whether they need to re-authenticate, refresh the access token via the AS flow, or lack sufficient permissions.

## 9. Common AOP and operational pitfalls

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `@PreAuthorize` has no effect at all | `@EnableMethodSecurity` is not enabled; bean is not Spring-managed | Enable method security, use container-managed beans, and test calls through proxy |
| Method A calls `this.methodB()` and methodB is not guarded | **Self-invocation** bypasses the Spring proxy | Extract methodB to a separate bean, invoke properly via proxy, or move access control to service boundary |
| `#orderId` check is wrong or null | Parameter name not preserved at runtime | Enable `-parameters` or use `@P("orderId")`; test the expression |
| JWT has `scope=orders:read` but method returns 403 | Rule checks `orders:read` or `ROLE_orders:read` | Fix to `SCOPE_orders:read` matching the actual converter |
| JWT has `roles` but `hasRole` does not match | `roles` has not been mapped to `ROLE_` | Register a converter matching the AS contract |
| Properly signed token issued for another API is accepted | Missing `aud` validator | Enforce the exact RS audience |
| Async method loses Authentication | `SecurityContext` does not automatically propagate across all threads/executors | Design proper context propagation; do not use stale thread-locals or default permissions |
| Service called from batch job is blocked even though URL is permitted | Method security applies outside HTTP | Design separate system policy/portals; do not blindly remove controls |
| `@PreAuthorize` only checks scope but user reads another's order | Missing object/tenant check | Combine a policy bean with conditional data queries |
| Annotation placed on a non-proxyable method | Spring AOP limitations (e.g., final/private depending on proxy type) | Place annotations on public Spring bean boundaries; verify with integration tests |

When a service performs multiple data-mutating steps, checking permissions only at the controller can be bypassed from another call path. Conversely, placing an annotation deep on a method where requests do not pass through a proxy creates a false sense of security. The architecture should choose **stable, genuinely enforced authorization checkpoints**.

## 10. Testing @PreAuthorize with token authorities

### 10.1. MockMvc test for an endpoint with the appropriate scope

When using `spring-security-test`, the `jwt()` request post-processor helps create a simulated authentication when testing Spring MVC:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

// In a test with mockMvc, service, and fixture data configured:
mockMvc.perform(get("/api/orders/123").with(
        jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

Expecting `200 OK` only holds when the endpoint exists **and** the owner/tenant policy and fixture data allow it. For a token lacking the required authority, the request must be rejected according to configuration, typically `403`.

**Important limitation:** `jwt()` in MockMvc creates a test authentication and usually **does not verify a real JWT signature**. When calling `.authorities(...)`, the test may **bypass the very converter** used by the application. It is suitable for testing authorization logic, not sufficient to prove that the parser, decoder, issuer/audience validation, or key rotation are secure.

### 10.2. Three levels of testing to have

1. **Converter unit test:** Construct a test `Jwt` with `scope`/`roles`, invoke the converter, and verify the exact list of `GrantedAuthority` instances; check missing fields, wrong data types, delimited scopes, prefixes, and multiple issuers.
2. **Method security integration test:** Inject the **Spring bean via proxy** annotated with `@PreAuthorize`, execute with sufficient/insufficient test authentications, invoke related methods, and verify self-invocation or no-auth cases.
3. **JWT Resource Server integration test:** Send test JWTs signed with test keys via `Authorization`, verifying rejection of tokens with invalid signatures, wrong `iss`, wrong `aud`, expired tokens, ID tokens misused as access tokens, and missing scopes; never use production tokens.

| Test case | Expectation |
| --- | --- |
| Has `SCOPE_orders:read`, matching tenant and owner | Service executes, data returned per policy |
| Has `SCOPE_orders:read` but order belongs to another tenant | Method is denied or conditional query returns no record |
| Has `SCOPE_orders:write` but lacks `SCOPE_orders:read` | Does not implicitly allow reading if policy requires read permission |
| Valid token, missing scope | 403 at HTTP or access denied at method |
| Expired access token or wrong audience | Authentication rejected before trusted authorities are created |
| `roles` claim present but converter does not read it | `ROLE_…` does not appear automatically |
| Controller calls service via Spring proxy | `@PreAuthorize` must be applied |
| Service internally calls another annotated method | Test reveals self-invocation can bypass interceptor; fix design |
| User A's JWT, subsequent request is User B | Must not reuse A's `SecurityContext` or permissions |
| ID token/refresh token sent to API | Rejected under the RS's token-type/issuer/audience profile |

## 11. @PreAuthorize does not prevent token theft or replay

`@PreAuthorize` relies solely on the `Authentication` and authorities **granted for the current request**. If an attacker copies a still-valid **bearer access token** and the RS accepts the copy, `@PreAuthorize` sees the exact same `SCOPE_orders:read` as when the legitimate user calls. The permission expression itself does not prove **the presenter of the token** is the subject to whom it was issued.

Defense-in-depth is required:

- **Constrained AS issuance:** Short-lived access tokens, narrow `aud` for the exact API, minimal `scope`; refresh tokens with appropriate protection mechanisms (rotation/reuse detection or sender constraints depending on context).
- **Full RS verification:** Signature/allowed algorithms or opaque introspection, `iss`, `aud`, `exp`, `nbf`, access token type, claims, and data permissions; never accept ID tokens or refresh tokens as access tokens.
- **Client credential protection:** TLS, avoid URLs/logs, mitigate XSS with output encoding and CSP; consider a BFF holding tokens on the backend, `HttpOnly; Secure; SameSite` cookies, combined with CSRF protection if cookies are used.
- **Revocation:** Offline-verified JWTs do not automatically become invalid on logout; apply short TTLs, denylists, session-versioning, or suitable stateful mechanisms. For opaque tokens, balance introspection caching against revocation timeliness.
- **Preventing token reuse when needed:** DPoP or mTLS-bound access tokens add proof of key/certificate possession; the Resource Server must enforce proof/binding verification outside `@PreAuthorize`.
- **Auditing and monitoring:** Log authorization decisions, request IDs, and sanitized data; never log raw access/refresh tokens or the entire `Authentication`.

**Do not block every repeated request sharing the same access token `jti`:** A valid access token is normally used across multiple requests. Per-request replay protection applies to **DPoP proof `jti`**, while refresh token rotation handles *reuse* of an already-consumed refresh token.

## 12. Self-assessment scenarios

**Scenario A — API returns 403 even though JWT has scope `orders:read`:** The rule uses `hasRole('orders:read')`. **Conclusion:** Check `SCOPE_orders:read` via `hasAuthority` or deliberately configure the converter; do not arbitrarily change role conventions.

**Scenario B — User A can view User B's order:** The method only has `@PreAuthorize("hasAuthority('SCOPE_orders:read')")` and the service fetches the record by ID. **Conclusion:** Must enforce owner/tenant checks and constrain the data query.

**Scenario C — Service has the annotation, but calling `this.readOrder(id)` still runs without sufficient scope:** **Conclusion:** Internal calls bypass the Spring proxy and can skip method security. Fix the service boundary.

**Scenario D — API verifies JWT signature but does not check `aud`:** A token from the same issuer intended for another service with an identically named permission is accepted. **Conclusion:** This is token confusion; enforce `aud`/token-type checks before mapping.

**Scenario E — Client logs out, yet a stolen bearer token still works:** The JWT has not expired and the RS has no revocation check. **Conclusion:** Method security may still permit based on the old authority; appropriate revocation/TTL/sender-constraint mechanisms are needed.

**Scenario F — MockMvc `jwt().authorities(...)` test passes, but real tokens are rejected:** **Conclusion:** Mock tests do not prove the decoder and converter; add JWT integration tests and verify issuer/audience configuration.

### Implementation checklist

- [ ] `@EnableMethodSecurity` is active and policies are invoked through Spring-managed proxies.
- [ ] `@PreAuthorize` expressions use the exact `SCOPE_`, `ROLE_`, or configured custom prefix.
- [ ] `JwtDecoder`/introspection verifies issuer, audience, validity period, and token type before authorities are trusted.
- [ ] Custom converters are wired into `SecurityFilterChain`; default scope permissions are not unintentionally dropped.
- [ ] Business methods additionally verify owner/tenant/object-level authorization.
- [ ] Internal calls, final/private methods, async paths, and non-Spring beans have been reviewed for AOP limitations.
- [ ] SpEL parameters have stable names via compiler `-parameters` or `@P`.
- [ ] URL and method rules reinforce each other; unused routes must be denied.
- [ ] Authentication failures (typically 401) are distinguished from missing permissions (typically 403).
- [ ] Test suite covers converter, proxy/method security, and end-to-end decoder behavior.
- [ ] Plans are in place for token protection, TTL, revocation, and replay protection outside the method security layer.

## 13. Key takeaways

**`@PreAuthorize` is a pre-execution method authorization layer**, using `GrantedAuthority` instances from the `Authentication` created by Spring Security for the request. With OAuth 2.0 JWT access tokens, `scope` is typically mapped to `SCOPE_…`; therefore `hasAuthority('SCOPE_orders:read')` differs from `hasRole('orders:read')`.

Secure design does not stop at checking the right scope on a method. You must **verify the token and audience first, map authorities in a controlled way, protect bean/proxy boundaries, enforce owner/tenant checks in data access, and manage the access/refresh token lifecycle** to reduce token theft and replay risks.

### References

- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, expressions, and interceptor mechanics.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): differences between URL-level and method-level authorization.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): mapping `scope`/`scp` to authorities, `JwtAuthenticationConverter`.
- [Spring Security — Test Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html): testing method protection.
- [RFC 6750 — Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer access token usage and HTTP challenges.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and Resource Server validation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth protection, token theft, refresh tokens, and replay prevention.

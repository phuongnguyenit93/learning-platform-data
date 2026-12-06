# GrantedAuthority

**`GrantedAuthority`** is a core abstraction of **Spring Security** to represent **a permission attached to an authenticated `Authentication`**. An authority is typically a string, for example `SCOPE_orders:read`, `SCOPE_orders:write`, or `ROLE_ADMIN`. Spring Security uses these authorities in rules such as `hasAuthority(...)`, `hasRole(...)`, `@PreAuthorize`, and `AuthorizationManager` to make decisions at HTTP endpoints or methods.

For an **OAuth 2.0 Resource Server using opaque access tokens**, authorities are typically built **after the AS confirms the token via introspection**. By default, Spring Security maps each scope from the introspection response into a `GrantedAuthority` prefixed with **`SCOPE_`**. For example, the `orders:read` scope becomes the `SCOPE_orders:read` authority; it **does not** become `ROLE_orders:read` and **does not** automatically grant permission over all orders.

The lesson **“GrantedAuthority”** belongs to the **Spring Security** chapter of module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. We study in depth the role and lifecycle of authorities, how to use them with opaque tokens / RFC 7662 introspection, differences from JWT, how to customize mappers, enforce issuer/audience/scope/tenant checks, expiration/revocation/caching, 401/403 errors, object-level authorization, and testing. Examples use the **modern Spring Security servlet stack with Java**, while pointing out differences when using WebFlux.

> **Security principle:** **`GrantedAuthority` is an application-level representation of permission, and does not itself prove a token is valid**. Only create authorities from a **token authenticated by a trusted source** and add permissions according to a **verifiable policy**. Having `SCOPE_orders:read` does not replace checking `active`, issuer, audience, expiry, tenant, and permissions on business records.

## 1. What Should You Be Able to Do After This Lesson?

1. Explain `GrantedAuthority`, `Authentication`, `Principal`, `SecurityContext`, and the relationships among them.
2. Predict which authority Spring Security creates from the `scope` field of an introspection response.
3. Correctly write `hasAuthority("SCOPE_...")` and understand when `hasRole("...")` is appropriate.
4. Configure a Resource Server with `opaqueToken` without confusing it with `jwt`.
5. Safely customize authorities with `OpaqueTokenIntrospector`/`OAuth2AuthenticatedPrincipal`.
6. Prevent privilege escalation from invalid metadata, different issuers, different audiences, and unverified `roles` claims.
7. Separate **coarse-grained scope authorization** from **object-level authorization**.
8. Design tests for 401/403, scope mapping, revocation/cache, dependency errors, and multi-tenancy.
9. Understand the limitations of cached authorities, role mapping, and Spring Security versions.

## 2. Definition of `GrantedAuthority`

Interface:

```java
package org.springframework.security.core;

public interface GrantedAuthority extends java.io.Serializable {
    String getAuthority();
}
```

This is a simplified form to illustrate the API. The common implementation is **`SimpleGrantedAuthority`**:

```java
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

GrantedAuthority read = new SimpleGrantedAuthority("SCOPE_orders:read");
GrantedAuthority admin = new SimpleGrantedAuthority("ROLE_ADMIN");

System.out.println(read.getAuthority());  // SCOPE_orders:read
System.out.println(admin.getAuthority());  // ROLE_ADMIN
```

### Key Takeaways

- `GrantedAuthority` **is not an access token**.
- `GrantedAuthority` **is not a record from the AS**; it is a permission Spring Security uses after mapping from a trusted data source.
- String-based rules typically match **exact authority names**, including prefix and case sensitivity.
- `SimpleGrantedAuthority` only carries a string; it does not verify issuer, scope, or object permissions itself.
- A `GrantedAuthority` can represent a scope, role, or application permission; **the string carries no inherent semantics** unless defined by policy.
- A complex implementation may not return a direct string via `getAuthority()`; in that case, string-matching rules may not apply as expected and custom authorization logic is required.

**Choose authority names with explicit namespaces**, such as `SCOPE_` for OAuth scopes and `ROLE_` for application roles, and avoid reusing generic names like `ADMIN` or `READ` across different trust domains.

## 3. Where Do Authorities Live in Spring Security?

An authentication result typically has:

```text
SecurityContext
  └── Authentication
        ├── principal
        ├── credentials
        ├── details
        ├── isAuthenticated()
        └── getAuthorities()
              ├── SCOPE_orders:read
              └── SCOPE_orders:write
```

### Components

| Component | Meaning | Example with Opaque Token |
|---|---|---|
| `SecurityContextHolder` | Accesses `SecurityContext` in a Spring-managed execution flow | Current request |
| `SecurityContext` | Holds `Authentication` | Authentication from Bearer token |
| `Authentication` | Principal, credential representation, authorities, and authentication status | `BearerTokenAuthentication` in default configuration |
| `Principal` | Object representing the authenticated caller | `OAuth2AuthenticatedPrincipal` |
| `getAuthorities()` | Collection of authorities assigned to the caller | `SCOPE_orders:read` |
| `GrantedAuthority` | A specific permission | `SimpleGrantedAuthority` |
| `AuthorizationManager` | Evaluates permissions per request or method | Allows GET/POST based on scope |

**`authentication.isAuthenticated() == true` does not mean the caller has the required authority**. A caller may have been authenticated by the AS while only having the `orders:read` scope, whereas the endpoint requires `orders:write`.

### Java Example Reading Authorities

```java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

if (authentication != null && authentication.isAuthenticated()) {
    authentication.getAuthorities().forEach(authority ->
        System.out.println(authority.getAuthority())
    );
}
```

This is an educational example. **Do not print raw tokens, subject information, or the entire `Authentication` in production**: an authentication object may hold sensitive credentials and metadata.

## 4. Flow: Opaque Token → Introspection → Authorities → Decision

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / BFF
    participant F as Spring Security Filter Chain (RS)
    participant P as AuthenticationProvider / Introspector
    participant A as Authorization Server
    participant Z as AuthorizationManager
    participant H as Orders Handler
    C->>F: GET /api/orders/42 + Bearer opaque-T
    F->>P: Xác thực Bearer token
    P->>A: Authenticated introspection(T)
    A-->>P: active=true, scope=orders:read, aud, exp, ...
    P->>P: Tạo OAuth2AuthenticatedPrincipal
    P->>P: Ánh xạ scope -> SCOPE_orders:read
    P-->>F: Authentication có GrantedAuthority
    F->>Z: GET route cần SCOPE_orders:read?
    Z-->>F: Cho qua coarse-grained scope
    F->>H: Xử lý request
    H->>H: Kiểm tra tenant và ownership của Order 42
    H-->>C: Response hoặc 403/404
```

You must distinguish **three layers**:

1. **Authentication:** The Bearer token is decoded/status-verified by the AS via introspection. If inactive → no valid authentication.
2. **Authority mapping:** Spring creates `GrantedAuthority` instances from verified metadata.
3. **Authorization:** HTTP/method rules and business ACLs decide whether a specific request can be processed.

**If introspection fails or the response is untrusted, do not generate authorities based on the token string**. An opaque token does not self-declare scopes.

## 5. Introspection Example and Default Scope Mapping

The AS returns:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "client_id": "orders-bff",
  "scope": "orders:read orders:write",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000
}
```

With standard introspection configuration, the Resource Server obtains the scope authorities:

```text
scope: "orders:read orders:write"

authorities liên quan scope:
  SCOPE_orders:read
  SCOPE_orders:write
```

This is the default behavior described by Spring Security in **OAuth 2.0 Resource Server Opaque Token**. Newer versions may also add **factor authorities** or other authorities to `Authentication`; **do not write an assertion like “total authority count is always exactly 2”** based solely on two scopes. Check for the presence/absence of **business-relevant authorities**.

### Which Scope Produces Which Authority?

| Response `scope` | Scope Authority | Corresponding Rule |
|---|---|---|
| `orders:read` | `SCOPE_orders:read` | `hasAuthority("SCOPE_orders:read")` |
| `orders:write` | `SCOPE_orders:write` | `hasAuthority("SCOPE_orders:write")` |
| `orders:read orders:write` | Two separate authorities | Can use `hasAnyAuthority` or an AND policy |
| `billing:read` | `SCOPE_billing:read` | Not sufficient by default for Orders API |
| No scope | No corresponding scope authority | Scope-protected endpoints are blocked |
| `admin` | `SCOPE_admin` | **Does not automatically become `ROLE_ADMIN`** |
| `ROLE_ADMIN` in `scope` | `SCOPE_ROLE_ADMIN` | **Does not automatically become `ROLE_ADMIN`** |

**Scope names are strings issued by the AS per grant/policy**, usually space-delimited in the introspection response per RFC 7662. Never let a client modify `scope` via a request header and use it directly to create `SimpleGrantedAuthority`.

## 6. Distinguishing `scope`, `GrantedAuthority`, `role`, and `permission`

Four terms are frequently conflated:

| Term | Layer | Example | Trusted Source |
|---|---|---|---|
| **OAuth scope** | AS/grant/token | `orders:read` | Determined and introspected by AS |
| **GrantedAuthority** | Spring Security | `SCOPE_orders:read` | Mapper from authentication/policy |
| **Application role** | Application/IdP | `ORDER_MANAGER` | Trusted role management system |
| **Object permission/ACL** | Domain/data | User has access to Order 42 | Database and business policy |

**Scope** is typically a **coarse-grained** permission (types of operations allowed on an API). **Role** may describe an organizational position/function. **Permission** can determine access per individual record, tenant, action, and state.

A manager with `ROLE_ORDER_MANAGER` authority still **must not** automatically view orders of another tenant. A token with `SCOPE_orders:read` must still check subject/tenant/owner per business rules.

## 7. `hasAuthority` and `hasRole`: Prefix Differences

`hasAuthority("X")` checks for an authority matching the exact string `X`.

`hasRole("ADMIN")` is a convenience shorthand for roles, by default equivalent to checking **`ROLE_ADMIN`** (or another configured role prefix).

```java
// Token scope orders:read -> SCOPE_orders:read
hasAuthority("SCOPE_orders:read");  // ĐÚNG

hasAuthority("orders:read");        // Không khớp mapping mặc định
hasRole("orders:read");             // Tìm ROLE_orders:read, không khớp
hasRole("ADMIN");                   // Tìm ROLE_ADMIN, không phải SCOPE_admin
```

### Matrix

| `Authentication#getAuthorities()` | Rule | Result |
|---|---|---|
| `SCOPE_orders:read` | `hasAuthority("SCOPE_orders:read")` | Passes authority condition |
| `SCOPE_orders:read` | `hasRole("orders:read")` | Denied |
| `ROLE_ADMIN` | `hasRole("ADMIN")` | Passes role condition |
| `SCOPE_admin` | `hasRole("ADMIN")` | Denied |
| `SCOPE_orders:read` and `ROLE_ADMIN` | `hasAuthority("ROLE_ADMIN")` | Passes direct role condition |
| Missing `SCOPE_orders:write` | `hasAuthority("SCOPE_orders:write")` | Denied |

**Do not just swap `hasAuthority` for `hasRole` because of the word “permission”.** Role prefixes carry specific meaning. When checking OAuth scopes, **use `SCOPE_`** or the scope-aware API provided by your Spring Security version.

## 8. Spring Boot Opaque Introspection Configuration via Properties

In a Spring Boot Resource Server, typical configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-resource-server
          client-secret: REPLACE_WITH_SECURE_INJECTION
```

**`client-id` and `client-secret` here are credentials for the RS to call the introspection endpoint**, not the raw access token sent by the user. In real environments, supply secrets via a secret manager / environment / secure configuration, **never commit them to the repository or print them to logs**.

When Spring Boot auto-configuration is properly enabled with the required dependencies, the Resource Server handles `Authorization: Bearer ...`, sends the token to the configured AS, receives the principal, and maps scopes.

### Illustrative Request

```http
GET /api/orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
```

Spring Security does not need to know whether an opaque token was generated from a JWT, UUID, or random bytes; it needs a **trusted AS to verify token status** via introspection. However, **a token is only valid for the resource/audience and policy for which it was issued**, so do not leave auto-configuration as the sole authorization boundary.

### Dependency

With Maven/Spring Boot, typically:

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

The dependency name follows the Spring Boot starter artifact; it differs from the core `spring-security-oauth2-resource-server` module. **Pin versions via a compatible BOM** and verify APIs for the exact Spring Security version; do not randomly mix Spring 5/6/7 APIs.

## 9. Configuring `SecurityFilterChain` with Authorities at the HTTP Layer

Example using the **modern Spring Security servlet stack**, assuming HTTP routes are already defined in the application:

```java
import static org.springframework.http.HttpMethod.GET;
import static org.springframework.http.HttpMethod.POST;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(resourceServer ->
                resourceServer.opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

**Explanation:**

- `GET /api/orders/**` requires `SCOPE_orders:read`.
- `POST /api/orders/**` requires `SCOPE_orders:write`.
- Other routes are **denied** in the example chain (design controlled health/public endpoints separately).
- `opaqueToken(...)` uses introspection; **`jwt(...)` is a different branch** and not an equivalent replacement.
- `@EnableMethodSecurity` enables processing of method annotations like `@PreAuthorize`, **not meaning every method is automatically protected**.
- If multiple `SecurityFilterChain` beans exist, their order and `securityMatcher` must be controlled so no bypass path is created.

**Out-of-scope concerns for this snippet:** CSRF/session policy for a pure stateless API, CORS, exception handling, and actuator security must be configured according to your real architecture. Do not disable CSRF arbitrarily on a chain with sessions/cookies without a threat model.

## 10. Why `authenticated()` Is Not Enough

A minimal configuration often has:

```java
http.authorizeHttpRequests(auth -> auth
    .anyRequest().authenticated());
```

This only requires **a valid authentication**, without enforcing per-endpoint scope conditions. For instance, a `billing:read` token could still pass the `authenticated()` rule into the Orders handler unless another layer rejects it.

### Comparison

| Rule | Meaning | Sufficient for a Multi-Permission Orders API? |
|---|---|---|
| `authenticated()` | Has valid authentication | No, if endpoints require scopes |
| `hasAuthority("SCOPE_orders:read")` | Has coarse-grained read permission | Still needs audience/tenant/ACL |
| `hasAuthority("SCOPE_orders:write")` | Has coarse-grained write permission | Still needs audience/tenant/ACL |
| `hasRole("ADMIN")` | Has `ROLE_ADMIN` | Needs a trusted role source and policy |
| `denyAll()` | Not allowed | Used as default for undeclared routes |
| `permitAll()` | No authority required for route | Only for genuinely public endpoints |

**Request matcher ordering also matters**: a broad rule placed before a narrow rule can block or accidentally open access to sensitive routes. Always test requests both with and without scopes on the exact HTTP method.

## 11. Placing Rules at the HTTP Layer and Method Layer

HTTP authorization is good for rejecting early, but controllers/services may be invoked through multiple paths. Method security helps reuse rules for business operations.

### HTTP Layer

```java
.requestMatchers(GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders:read")
```

### Method Layer

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderDto getOrder(String orderId) {
        // Phải kiểm tra business ACL hoặc gọi repository
        // đã ràng buộc subject/tenant/ownership.
        return loadAuthorizedOrder(orderId);
    }

    private OrderDto loadAuthorizedOrder(String orderId) {
        throw new UnsupportedOperationException("domain implementation");
    }
}
```

**`loadAuthorizedOrder` is just a domain logic placeholder**, not production code allowing arbitrary order retrieval.

### Why Not Use Controllers Only?

If a service method is called via a scheduled task, message listener, or another service, HTTP filters may not run on the same context. Method security requires explicit policies, and machine-to-machine flows must have **their own identity/authorization**, rather than fabricating a `SecurityContext` with caller-declared authorities.

### Beware of Self-Invocation

With proxy-based method security, a method calling `this.securedMethod()` inside the same object may **bypass the interceptor** depending on the proxy mechanism. Avoid assuming `@PreAuthorize` always executes on self-invocation; design bean boundaries/tests accordingly and consider AspectJ or other domain protection mechanisms when needed.

## 12. `@PreAuthorize` and Checking Multiple Authorities Together

`@PreAuthorize` can use Spring Expression Language on the current authentication.

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto getOrder(String id) { ... }

@PreAuthorize("hasAuthority('SCOPE_orders:read') and hasAuthority('SCOPE_orders:export')")
public byte[] exportOrders() { ... }

@PreAuthorize("hasAnyAuthority('SCOPE_orders:read','SCOPE_orders:admin')")
public OrderDto getForApprovedRole(String id) { ... }

@PreAuthorize("hasRole('ADMIN')")
public void administerSystem() { ... }
```

The `...` markers are pseudocode for method bodies. **AND** and **OR** conditions must derive from real policies; do not use `hasAnyAuthority` when business logic requires both authorities.

### Checking Object-Level Permissions

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') " +
    "and @orderAccess.canRead(authentication, #orderId)"
)
public OrderDto getOrder(String orderId) {
    return orderRepository.fetchVisibleOrder(orderId);
}
```

`orderAccess` is a business policy bean that must verify **principal, tenant, and ownership**. Do not build authorization from names/orderIds declared by the request without verifying the authority source.

### Method Parameter Names

The `#orderId` expression requires parameter name binding to be available. Projects can use the compiler `-parameters` flag or Spring-supported annotations; test real annotations in the build and avoid fail-open errors caused by loosely written custom interceptors.

## 13. Accessing `Authentication` and `OAuth2AuthenticatedPrincipal`

With default opaque tokens, `Authentication` is typically **`BearerTokenAuthentication`** and the principal implements **`OAuth2AuthenticatedPrincipal`**. A controller can read introspected metadata:

```java
import java.util.List;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CurrentPermissionsController {

    @GetMapping("/api/me/permissions")
    public List<String> permissions(Authentication authentication) {
        return authentication.getAuthorities().stream()
            .map(authority -> authority.getAuthority())
            .filter(name -> name != null && name.startsWith("SCOPE_"))
            .sorted()
            .toList();
    }

    @GetMapping("/api/me/subject")
    public String subject(BearerTokenAuthentication authentication) {
        Object sub = authentication.getTokenAttributes().get("sub");
        return sub instanceof String ? (String) sub : "";
    }
}
```

**Security/privacy warning:**

- The endpoint above is only a learning example; in production, decide carefully whether to expose full scope/subject metadata.
- `getTokenAttributes()` is metadata from introspection, **not data approved for disclosure to the browser**. Do not return the entire map unnecessarily.
- Never log `Authentication#getCredentials()` or raw tokens.
- `sub` is not necessarily a username or email. Machine-to-machine grants have subjects other than users.
- When customizing `OpaqueTokenAuthenticationConverter`, the concrete Authentication type may change: **prefer programming against the `Authentication` interface unless the contract guarantees a specific type**.

## 14. Where Does `scope` Come From? Trust Only the AS and Verified Claims

With opaque tokens, a user request might carry:

```http
GET /api/orders/42 HTTP/1.1
Authorization: Bearer opaque-T
X-Scopes: orders:read orders:write
X-Role: ADMIN
```

**`X-Scopes` and `X-Role` are not trusted sources of authority.** A user can set them arbitrarily. Deriving authorities from such headers is **privilege escalation**.

### Correct

```text
opaque token T
  -> fixed trusted AS introspection endpoint
  -> authenticated introspection response
  -> validate issuer/audience/exp/active/tenant contract
  -> map only approved scope/role metadata
  -> Spring GrantedAuthority
  -> authorization checks
```

### Wrong

```text
opaque token T
  -> parse arbitrary token prefix / HTTP headers / query
  -> new SimpleGrantedAuthority("ROLE_ADMIN")
  -> allow
```

With JWT, the data source is **JWT claims whose signature and constraints have been verified**; with opaque tokens, the data source is primarily **introspection**. Both cases are similar at the authority-based authorization step, differing at the claim collection and verification step.

## 15. Customizing Authorities with `OpaqueTokenIntrospector`

Spring Security provides the interface:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

This is a **simplified API shape** for understanding, not code to redefine the interface in an application. Spring provides `SpringOpaqueTokenIntrospector` and other options depending on version.

### Common Customization Pattern

A wrapper:

1. Calls the **delegate introspector** to validate the token with the AS first.
2. Receives the trusted `OAuth2AuthenticatedPrincipal` per policy.
3. Checks additional metadata required by the application.
4. Selects or adds **authorities using an allowlist**.
5. Returns a principal with controlled authorities.
6. When validation fails: **throws an authentication exception**, never fabricating a “valid” fake principal.

**Never return `DefaultOAuth2AuthenticatedPrincipal` with preset scopes when introspection times out**. Doing so turns a dependency error into an auth bypass.

## 16. Custom Introspector Example: Keeping Scopes, Adding Allowlisted Permissions

A Java example illustrating how to keep **existing scope authorities** and only add business permissions if a claim **issued by the AS and agreed upon by the system** is present.

```java
import java.util.LinkedHashSet;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersAuthorityIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;

    public OrdersAuthorityIntrospector(OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

        Set<GrantedAuthority> authorities =
            new LinkedHashSet<>(principal.getAuthorities());

        // "app_role" là extension claim được AS xác thực theo hợp đồng.
        // Không lấy từ header/body do request tự khai.
        Object appRole = principal.getAttribute("app_role");

        if ("order_auditor".equals(appRole)) {
            authorities.add(
                new SimpleGrantedAuthority("ROLE_ORDER_AUDITOR"));
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
            principal.getName(),
            principal.getAttributes(),
            authorities
        );
    }
}
```

**Why use an allowlist?** Because `app_role` could be misconfigured, or the AS could return an unexpected value. A statement like:

```java
new SimpleGrantedAuthority("ROLE_" + principal.getAttribute("role"))
```

**is unsafe without a contract, issuer/tenant binding, and mapping policy**. A `role=superadmin` claim must not automatically grant `ROLE_SUPERADMIN` merely because it exists.

### Things to Add Before Production

- Validate issuer/audience/expiry/tenant before adding authorities.
- Confirm `app_role` is genuinely issued by a **trusted AS** and fits the grant/client.
- Define which scopes a role is allowed to supplement, preventing roles broader than granted permissions.
- Do not add roles simply because a subject string matches a pattern.
- For multi-tenancy, roles must be bound to tenant context; a `ROLE_ORDER_AUDITOR` must not apply across all tenants automatically.
- Write tests for null claims, wrong types, unknown roles, and roles from different issuers.

## 17. Creating an `OpaqueTokenIntrospector` Bean and Wiring the Wrapper

Example with the current Spring Security builder:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class OpaqueIntrospectionConfig {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            IntrospectionSettings settings) {

        OpaqueTokenIntrospector delegate =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(settings.uri())
                .clientId(settings.clientId())
                .clientSecret(settings.clientSecret())
                .build();

        return new OrdersAuthorityIntrospector(delegate);
    }
}
```

`IntrospectionSettings` is a **hypothetical internal configuration record/class** bound from valid secrets/config; a real implementation must declare the class and appropriate binding. Never put secrets directly in code or commit them to the repository.

### A Note on Auto-Configuration

If Spring Boot creates an `OpaqueTokenIntrospector` from `spring.security.oauth2.resourceserver.opaquetoken`, declaring a **custom bean** replaces the auto-config path in the relevant configurations. Ensure the custom bean still **verifies tokens through a real AS**, has timeouts/TLS, and is thoroughly tested.

**Do not use a custom introspector solely to grant permissions** and forget to call the delegate. Also do not accept `active:true` from a cache without a trusted source.

## 18. Checking Issuer and Audience Before Interpreting Authorities

**Default scope mapping is not a complete cross-resource policy.** If the AS returns `active:true` for a token intended for the Billing API, the Orders API must verify audience per contract. With multiple ASs/tenants, clear trust boundaries are required.

A response:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders:read",
  "sub": "user-123",
  "tenant_id": "tenant-a"
}
```

### Invariants

```text
grant authorities only if:
  introspection_result_is_trusted
  AND token_is_active
  AND issuer_context_is_expected
  AND audience_contains_this_resource
  AND token_not_expired
  AND tenant_binding_is_valid
  AND sender_proof_is_valid_when_required
```

**RFC 7662 does not mandate all of `iss`, `aud`, `exp`, `tenant_id`.** Therefore, define an AS–RS contract specifying which metadata is returned and which variants are accepted. If the API requires `aud` and the response omits it, do not assume “the token is valid for all resources”.

### Example Helper for Audience Validation

```java
import java.util.Collection;

static boolean audienceContains(Object aud, String expected) {
    if (aud instanceof String one) {
        return expected.equals(one);
    }
    if (aud instanceof Collection<?> multiple) {
        return multiple.stream().anyMatch(expected::equals);
    }
    return false;
}
```

JSON data may be normalized differently across introspection implementations; the code above only accepts `String` or `Collection` per contract, **never casting blindly or allowing by default**.

## 19. Introspector Wrapper Checking Required Metadata

If the AS contract requires `iss` and `aud` to always be present, a wrapper can be created before role mapping:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ResourcePolicyIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedIssuer;
    private final String expectedAudience;

    public ResourcePolicyIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedIssuer,
            String expectedAudience) {
        this.delegate = delegate;
        this.expectedIssuer = expectedIssuer;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(token); // AS đã được xác thực trước

        Object issuer = principal.getAttribute("iss");
        Object audience = principal.getAttribute("aud");

        // Contract của ví dụ yêu cầu iss là String chính xác.
        if (!(issuer instanceof String)
                || !expectedIssuer.equals(issuer)) {
            throw new BadOpaqueTokenException(
                "Token issuer does not match resource policy");
        }
        if (!audienceContains(audience, expectedAudience)) {
            throw new BadOpaqueTokenException(
                "Token audience does not match resource policy");
        }
        return principal;
    }

    private static boolean audienceContains(Object aud, String expected) {
        if (aud instanceof String one) return expected.equals(one);
        if (aud instanceof java.util.Collection<?> multiple) {
            return multiple.stream().anyMatch(expected::equals);
        }
        return false;
    }
}
```

**Technical note:** Exception messages should not contain raw tokens or sensitive metadata. Control how Spring/the framework maps exceptions to HTTP 401 and logs.

**Example limitations:** It does not yet check all details of `exp`, `nbf`, tenant, client/grant state, sender proof, and does not replace the AS checking `active`. These policies must be verified via integration tests. If the AS **does not send `iss`** per contract, replace claim comparison with a configured/verified AS trust anchor; do not assume issuer metadata is mandatory under the RFC.

## 20. Customizing Mapping When the AS Uses Fields Other Than `scope`

An AS may return **extension claims** such as `permissions`, `roles`, or `entitlements`, but these **are not standard RFC 7662 scope fields**. Each claim requires a clear contract.

### Example Policy Mapping

| AS Extension Claim | Expected Type | Allowed Authority to Create |
|---|---|---|
| `app_role="order_auditor"` | String | `ROLE_ORDER_AUDITOR` |
| `permissions=["order.export"]` | List of allowlisted strings | `PERM_order.export` |
| `tenant_roles={"tenant-a":["viewer"]}` | Map (custom schema) | **Do not create global `ROLE_VIEWER`**; use tenant-aware policy |
| `is_admin=true` | Boolean | **Do not auto-create `ROLE_ADMIN`** without trusted policy/source |
| `scope="orders:read"` | OAuth scope string | `SCOPE_orders:read` via standard mapping |

### Security Rules

1. Extension claims must come from a **trusted AS**, confirmed during introspection.
2. Schema/data types must be explicit, versioned, and allowlisted.
3. Do not arbitrarily promote a **tenant-scoped** role to a global role.
4. Do not map to **superuser** based on fields modifiable by the caller.
5. If inferring roles from scopes, follow least-privilege rules and do not grant permissions beyond the scope.
6. Handle unknown/invalid/empty claims with **no extra authority**, never default admin.
7. Audit mapping changes (source/version), but **do not log raw tokens**.
8. Write security tests for claims with Unicode/case variants, overly long data, and nested claims.

## 21. What Role Does `OpaqueTokenAuthenticationConverter` Play?

Spring Security also provides **`OpaqueTokenAuthenticationConverter`** to **convert a successful introspection result into an `Authentication`**. It differs from `OpaqueTokenIntrospector`:

| Extension Point | Input | Output | When to Use? |
|---|---|---|---|
| `OpaqueTokenIntrospector` | Raw token | Verified `OAuth2AuthenticatedPrincipal` | Verifying tokens, checking/enriching metadata, principal authorities |
| `OpaqueTokenAuthenticationConverter` | Token string + authenticated principal | `Authentication` | Customizing how authentication, authorities/identity/credential representation are created |
| `AuthorizationManager` | Authentication + secured context | Authorization decision | Determining whether a request/method may execute |
| `PermissionEvaluator`/domain policy | Principal + domain object | Object-level authorization | Permissions on a specific order/tenant/case |

Main API per Javadoc:

```java
Authentication convert(
    String introspectedToken,
    OAuth2AuthenticatedPrincipal authenticatedPrincipal
);
```

**The converter is only called after introspection succeeds in the pipeline**. If a custom converter ignores the result and grants `ROLE_ADMIN` or returns an Authentication with `authenticated=true` for an invalid token, that is a severe bug.

### How to Choose an Extension Point?

- Just adding `ROLE_ORDER_AUDITOR` based on a trusted principal? **Wrapping `OpaqueTokenIntrospector`** is usually simpler.
- Need a specialized Authentication subtype, different principal format, or special credential representation? Consider a **converter** and thoroughly test integrations.
- Need to check tenant, scope + order owner? Use **`AuthorizationManager`/business policy**, rather than stuffing every ACL into authorities at authentication time.
- Need to change 401 to 403? Identify the error layer first; **never use a converter to fake a valid token**.

**Version note:** DSL and converter registration may change across Spring Security releases; check your project's Javadoc/version before wiring. Do not use old Spring Security 5 snippets based on `WebSecurityConfigurerAdapter` in modern Spring Security projects.

## 22. Do Not Turn Scopes into Higher-Privilege Roles

An anti-pattern:

```java
// KHÔNG AN TOÀN nếu scope mapping không có chính sách đã kiểm chứng:
if (scopes.contains("admin")) {
    authorities.add(new SimpleGrantedAuthority("ROLE_SUPERADMIN"));
}
```

Problems:

- An `admin` scope may only mean administrative access for **one specific API**, not global superadmin.
- A client from a different issuer may have a scope with the same name.
- A token with Billing audience could contain the `admin` scope without being intended for the Orders API.
- A user belonging to tenant A could be granted system-wide privileges.
- Mapping changes across releases can escalate privileges beyond initial consent.

### Better Model

```text
(issuer, client_id, audience, tenant, scope)
  -> trusted policy mapping
  -> limited application authority for a specific context
```

Better yet, **do not create `ROLE_...`** if authorization policy can check `SCOPE_...` + tenant/ACL directly. Fewer mappings are usually easier to audit.

## 23. Namespaces and Multi-Tenant Isolation

Suppose two tenants use the same Orders API:

```text
Token A:
  iss = https://auth-a.example.com
  tenant = tenant-a
  scope = orders:read
  aud = orders-api

Token B:
  iss = https://auth-b.example.com
  tenant = tenant-b
  scope = orders:read
  aud = orders-api
```

Both may map to **`SCOPE_orders:read`**. This **does not mean** token A may read tenant B's data.

### Check at Least Three Levels

1. **Issuer/trust domain:** Token verified by an allowlisted AS.
2. **Audience/resource:** Token issued for this RS.
3. **Tenant/object ACL:** Resource belongs to a tenant/subject accessible by the principal.

### Why Not Put Tenant in the Authority String?

Some systems might create `TENANT_tenant-a`, but that still requires checking binding, role changes, and object ownership. With thousands of tenants, authority explosion bloats Authentication and makes mapping hard to manage. Consider keeping tenant/subject in **trusted principal attributes** and checking via a **domain authorization service**.

### Beware of Multi-AS

Opaque tokens do not self-report a trusted issuer from the string. **Do not accept `X-Issuer` or an arbitrary introspection URL chosen by the caller**, as this can cause SSRF, leak tokens/RS credentials, and accept fake `active:true` responses. Routing strategy must come from trusted configuration/trust anchors before mapping authorities.

## 24. Scope Authorization Differs from Object-Level ACL

This mistake is more critical than `hasAuthority` syntax.

```text
Token:
  SCOPE_orders:read
  sub=user-123
  tenant=tenant-a

Request:
  GET /api/orders/987

Order 987:
  owner=user-999
  tenant=tenant-b
```

The HTTP rule `hasAuthority("SCOPE_orders:read")` may **pass the coarse-grained step**, yet **access to Order 987 must be denied**.

### Domain Policy Example

```java
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("orderAccess")
public class OrderAccessPolicy {

    private final OrderRepository orders;

    public OrderAccessPolicy(OrderRepository orders) {
        this.orders = orders;
    }

    public boolean canRead(Authentication auth, String orderId) {
        if (auth == null || !auth.isAuthenticated()) return false;

        // Pseudocode domain APIs: get trusted tenant and subject identity.
        String tenantId = PrincipalContext.trustedTenant(auth);
        String subjectId = PrincipalContext.trustedSubject(auth);

        if (tenantId == null || subjectId == null) return false;

        return orders.existsAuthorizedForSubjectAndTenant(
            orderId, subjectId, tenantId);
    }
}
```

`OrderRepository` and `PrincipalContext` are **assumed domain types**, not Spring-provided types; you must implement secure queries, tenant isolation, and fail closed. Do not trust a tenant from path/query headers if it does not match the principal.

### Why Is Authorization Needed at the Data Layer?

For list endpoints, if a query fetches all orders and filters in the UI, records from other tenants can still leak through counts, pagination, or logs. Policy should be applied in server-side queries or services.

## 25. Expiration and Revocation: Authorities Have No Independent Lifetime

Suppose the AS issues token T:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000
}
```

Spring maps it to `SCOPE_orders:read`. However, **this authority does not automatically expire after one minute**. It exists in the authentication result at the time of authentication. The validity of a **new request** depends on whether the token is still verified according to the AS/cache policy.

### Scenarios

| Event | Token State | Risk If Looking Only at Authority |
|---|---|---|
| Token expired | No longer active per AS | RS still uses old authentication/cache past TTL |
| Token revoked | AS marks inactive | RS keeps stale positive cache |
| Grant revoked | May cascade token state | RS does not re-verify |
| Scope narrowed in new grant | Old token may still hold permissions per policy | Mapping/cache not updated immediately |
| User loses role at IdP | Current token has old claims | Local role cache misses change |
| Tenant membership revoked | Domain policy changed | `SCOPE_orders:read` still present |
| AS introspection outage | Unknown new token state | RS fails open with cached/forged authorities |

**Do not try to handle revocation merely by removing `SimpleGrantedAuthority` from an old Authentication object**. Manage token state, caches, and domain permissions according to the proper trust model.

## 26. Introspection Caching and Authority Freshness

Opaque tokens have the advantage that the RS can query the AS for status on every request, but network/DB costs can be high. Therefore, some architectures cache introspection results.

### Two Pieces of Data to Distinguish

1. **Introspection result:** `active`, scope, client, sub, audience, expiration, sender-binding metadata.
2. **Authorization decision:** whether a specific request is permitted to use the API/order/tenant.

Valid introspection results can be cached with a policy TTL, but **not every authorization decision should be cached with the same TTL**.

### Safe TTL When `exp` Is Present

```text
remaining = exp_seconds - now_seconds

positive_ttl = max(0, min(
    configured_max_ttl,
    remaining - safety_margin
))
```

**Never use a cached `active:true` past `exp`**. If the AS does not publish `exp`, use a clear policy and conservative TTL; never assume the token remains valid for long.

### Authority Mapping and Caching

- The cache may store **raw verified introspection metadata** and then map authorities according to the **current policy version**.
- If the cache always stores `Authentication`/authorities, role mapping policy changes may not take effect immediately.
- Cache keys need issuer, RS identity, and tenant/audience context when responses depend on the caller; never use the token string as an easily leaked key.
- Never cache timeouts/AS 5xx errors as verified `active:false`.
- Revocation events can invalidate caches faster than TTL, but require trusted authority/idempotency.
- Every request with a sender-constrained token must still verify proof, even on an introspection cache hit.

### Timeline Example

```text
10:00:00  T active, scope=orders:read; RS cache 30s
10:00:08  AS revoke T
10:00:15  RS có thể còn dùng cached authority theo policy
10:00:30  Cache hết hạn; introspection lại -> active:false
```

**Do not state “revocation succeeded so authorities disappear instantaneously”** when the system uses positive caching. You must define and measure the **revocation enforcement SLO** at the RS.

## 27. When the AS Does Not Respond: 401, 403, or 503?

A proper design distinguishes **authn**, **authz**, and **dependency failure**:

| Situation | Classification | Typical Result |
|---|---|---|
| No Bearer token, protected endpoint | Unauthenticated | 401 with Bearer challenge |
| Access token inactive/expired/revoked | Invalid authentication | 401 `invalid_token` |
| Active token lacking `SCOPE_orders:write` | Authenticated but missing authority | 403 `insufficient_scope` when appropriate |
| Token with scope but wrong audience | Token invalid for resource | Reject, typically 401 per policy |
| Token with right scope but order in wrong tenant | Missing object permission | 403/404 per policy |
| AS introspection timeout, no unexpired cache | No conclusion | **Fail closed**, possibly 503 |
| AS returns malformed JSON | Protocol/trust error | Do not grant access |
| RS introspection credentials invalid | RS–AS connection error | Do not assume user token is expired |
| Token has mTLS/DPoP proof mismatch | Sender authentication/binding failed | Reject, typically 401 per profile |

**Spring Security's default exception handling may not automatically return every 503 status needed by the system.** To distinguish outages from invalid tokens in the HTTP contract, a dedicated tested handler/exception strategy is needed, **never intervening by marking the token “valid”**.

### `insufficient_scope` Response

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
Content-Type: application/json

{"error":"insufficient_scope"}
```

Error codes/headers must comply with RFC 6750 and your Spring Security version/configuration. Do not echo all internal scopes, raw tokens, or introspection responses into the body.

## 28. Common Mistakes When Using Authorities

| Mistake | Consequence | Fix Direction |
|---|---|---|
| `hasRole("orders:read")` for OAuth scope | Always denies or matches wrongly if role collides | `hasAuthority("SCOPE_orders:read")` |
| `hasAuthority("orders:read")` with default mapping | Does not match | Use `SCOPE_` |
| Treating `SCOPE_admin` as `ROLE_ADMIN` | Privilege escalation / namespace confusion | Separate scopes and roles |
| Mapping any `role` claim to `ROLE_...` | Unexpected claims create surprising permissions | Allowlist + AS trust + tenant context |
| Creating authorities from `X-Role` header | Attacker self-grants privileges | Do not trust client input |
| Only `authenticated()` on every route | Missing scope enforcement | Route/method-specific authorization |
| Allowing merely because `active:true` | Skips aud/scope/ACL | Validate full metadata and domain |
| Not checking issuer/audience | Tokens from other RSs work | Strict resource policy |
| Global role for tenant-scoped user | Cross-tenant access | Tenant-aware policy |
| Caching `Authentication` indefinitely | Revoke/scope changes delayed or ignored | TTL, invalidation, freshness |
| Fail-open on introspection 5xx | Access without valid token | Fail closed |
| Method annotation not enabled / not proxied | Rule does not run | `@EnableMethodSecurity` + integration tests |
| Logging `Authentication`/token attributes | Leaks tokens/PII/permission metadata | Structured safe audit |
| All services share same introspection credentials | Large blast radius | Least privilege per RS |
| Testing only `@WithMockUser` | Does not verify real opaque token mapping | Mock introspector + integration tests |
| Asserting authorities always have exactly N elements | Newer versions add factor/infra authorities | Test exact business authority names |
| Using JWT converter for opaque tokens | Converter does not run as expected | Use opaque's extension point |

**Lesson:** Wrong permissions can cause **false denials** (unjustified 401/403) or **privilege escalation**. Positive “test succeeds with scope” cases must be paired with tests for **missing scope / wrong issuer / wrong tenant**.

## 29. `@WithMockUser`, `opaqueToken()`, and Mock Introspectors Test Different Things

Spring Security Test provides ways to test at different layers:

### `@WithMockUser`

Creates a mock authentication with specified username/roles. Suitable for testing simple method/role policies, **does not simulate real introspection**.

```java
@WithMockUser(authorities = "SCOPE_orders:read")
@Test
void methodRequiresReadScope() {
    // Test một secured method trong Spring test context.
}
```

### `opaqueToken()` in MockMvc

Spring Security Test provides a request post-processor to create an authentication as if the token had been checked. Suitable for testing **authorities and authorization rules**, does not call the AS itself.

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

class OrdersApiAuthorizationTests {

    @Autowired MockMvc mockMvc;

    @Test
    void allowsReadScope() throws Exception {
        mockMvc.perform(get("/api/orders/42")
                .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders:read")
                )))
            .andExpect(status().isOk());
    }
}
```

**The test above requires a test context/controller/fixture** where Order 42 is readable. Without a controller or if domain ACL forbids it, expecting 200 is inappropriate. Static imports and the `spring-security-test` dependency must be configured per project.

### Mocking `OpaqueTokenIntrospector`

To test that the filter/provider **actually calls the introspector**, configure a test-specific fake introspector and send the `Authorization: Bearer T` header. Verify:

- `active:true` + scope → authorities and 200/403 depending on rule.
- `active:false` → 401, no valid authentication created.
- Timeout/exception → not 200; handler classifies dependency failure.
- Wrong audience/issuer → rejected.
- Do not emit raw tokens into test failure logs.

**Do not claim `opaqueToken()` has verified AS/TLS connectivity or a custom introspector**. Its purpose is to **simulate authentication** for the authorization part.

## 30. Testing Mapping with a Trusted Fake Principal in Unit Tests

A unit test can construct a principal with trusted attributes and scope authorities to test the **wrapper**. For example:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.when;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class OrdersAuthorityIntrospectorTest {

    @Test
    void addsOnlyApprovedRole() {
        OAuth2AuthenticatedPrincipal verifiedPrincipal =
            new DefaultOAuth2AuthenticatedPrincipal(
                "subject-1",
                Map.of("sub", "subject-1", "app_role", "order_auditor"),
                List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
            );

        OpaqueTokenIntrospector delegate = token -> verifiedPrincipal;
        OpaqueTokenIntrospector wrapper =
            new OrdersAuthorityIntrospector(delegate);

        OAuth2AuthenticatedPrincipal result =
            wrapper.introspect("opaque-test-token");

        assertThat(result.getAuthorities())
            .extracting(authority -> authority.getAuthority())
            .contains("SCOPE_orders:read", "ROLE_ORDER_AUDITOR")
            .doesNotContain("ROLE_SUPERADMIN");
    }
}
```

**This is a unit test for mapping, not real token verification**. The fake delegate always returns a principal; the production delegate must introspect via the AS and verify the token. Add negative tests for `app_role=superadmin`, missing role, and null/wrong type.

### Why Is Testing “I Created `SimpleGrantedAuthority` Myself” Not Enough?

Because real bugs can lie in **how the `scope` claim is read from the AS**, how `active` is parsed, caching, hostname/issuer, audience, or injection into `SecurityContext`. Isolated mapping tests must be accompanied by **end-to-end filter + AS stub** and security integration tests.

## 31. Testing Against a 64-Case Matrix

The cases below are grouped by **mapping, HTTP/method authorization, issuer/audience, tenant, dependency failures, and operations**. Some outcomes depend on specific policies; document the contract before asserting.

| # | Scenario | Expected |
|---:|---|---|
| 1 | Introspection `active:true`, `scope=orders:read` | Has `SCOPE_orders:read` |
| 2 | `scope=orders:read orders:write` | Has both corresponding scope authorities |
| 3 | No `scope` | Does not create `SCOPE_orders:read` by default |
| 4 | Unrelated scope `billing:read` | No Orders permissions |
| 5 | Scope string `admin` | Does not automatically grant `ROLE_ADMIN` |
| 6 | Scope string `ROLE_ADMIN` | Does not automatically grant `ROLE_ADMIN` (default `SCOPE_ROLE_ADMIN`) |
| 7 | HTTP GET with `SCOPE_orders:read` | Passes coarse-grained rule |
| 8 | HTTP GET missing `SCOPE_orders:read` | 403 when authenticated |
| 9 | HTTP POST with `SCOPE_orders:write` | Passes coarse-grained rule |
| 10 | HTTP POST with only `SCOPE_orders:read` | 403 |
| 11 | `hasRole("orders:read")` when only `SCOPE_orders:read` exists | Does not match |
| 12 | `hasAuthority("orders:read")` when only `SCOPE_orders:read` exists | Does not match |
| 13 | `ROLE_ADMIN` and `hasRole("ADMIN")` | Matches if default role prefix |
| 14 | `SCOPE_admin` and `hasRole("ADMIN")` | Does not match |
| 15 | Missing Bearer token | 401 for protected route |
| 16 | Malformed Bearer token | Does not create valid Authentication |
| 17 | Introspection `active:false` | 401, no business side effects |
| 18 | Expired token | No access granted |
| 19 | Revoked token | No access granted per AS/cache SLO |
| 20 | Active token with wrong issuer | Rejected per trust policy |
| 21 | Active token with Billing audience | Orders API rejects |
| 22 | Active token missing audience per contract | Not allowed by default |
| 23 | Active token missing `exp` per required contract | Denied or handled per agreed profile |
| 24 | Token with right audience/scope, different tenant | Blocked by tenant/domain policy |
| 25 | Token with right scope but another user's order | Blocked by ACL |
| 26 | Header `X-Role=ADMIN` sent by client | No corresponding role granted |
| 27 | Header `X-Scope=orders:write` sent by client | No write authority granted |
| 28 | `app_role=order_auditor` from trusted AS | Adds only `ROLE_ORDER_AUDITOR` per policy |
| 29 | Unknown `app_role=superadmin` | Does not add superadmin |
| 30 | Missing/null `app_role` | Does not add role |
| 31 | `app_role` is list/object instead of String | Does not create role violating schema |
| 32 | Token from different issuer with same role text | Does not receive mapping if issuer untrusted |
| 33 | Mapper accidentally drops original scope authorities | Test fails for valid permissions |
| 34 | Mapper self-adds `ROLE_ADMIN` on introspection timeout | Security test fails |
| 35 | Scope rule configured after catch-all `permitAll` | Test catches bypass |
| 36 | Endpoint outside route allowlist | Default deny per SecurityFilterChain |
| 37 | `@PreAuthorize` active on service method | Enforces authority |
| 38 | `@EnableMethodSecurity` omitted | Test detects annotation not applied |
| 39 | Self-invocation bypasses interceptor | Test catches bypass path |
| 40 | `@WithMockUser` passes while AS stub returns inactive | Integration test catches bug |
| 41 | `opaqueToken()` test passes while introspection URL is wrong | Integration test catches misconfiguration |
| 42 | RS credentials calling AS leaked/rotated | Caller authentication and secret rotation |
| 43 | AS timeout on cache miss | Fail closed; possibly 503 |
| 44 | AS 503 on cache miss | Fail closed |
| 45 | AS response `active:"true"` as string | Rejected |
| 46 | AS response missing `active` | No access granted |
| 47 | AS response with unusual/overlong `scope` | Parser/mapping constrained per contract |
| 48 | AS response with authority from non-allowlisted custom claim | No new permission granted |
| 49 | Positive cache past `exp` | Not used to authorize |
| 50 | Cache still `active:true` after revoke | Measure enforcement lag and policy |
| 51 | Cache returns result from different issuer/tenant | Not allowed |
| 52 | Mapping policy changes, stale cached Authentication | Proper invalidation/versioning |
| 53 | mTLS-bound token using cert not matching `cnf` | Rejected |
| 54 | DPoP-bound token without proof | Rejected |
| 55 | RS introspection caller lacks permission to view token | Do not trust response or grant access |
| 56 | `BearerTokenAuthentication` holds sensitive metadata | Do not return/log entirely |
| 57 | `Authentication#getAuthorities()` includes extra factor authority | Test does not assume only N authorities |
| 58 | Role mapping escalates privileges on narrow scope | Test fails when exceeding policy |
| 59 | Cross-tenant query response/pagination | No data leakage |
| 60 | Orders token used on Audit API | Rejected for wrong audience |
| 61 | GET has authority but DB resource is inactive | Domain deny per policy |
| 62 | Controller returns 200 when method security did not run | Test fails |
| 63 | 401/403 exception handler logs raw Authorization | Redaction check |
| 64 | Introspection AS recovers after outage | Reject stale cache, re-verify properly |

**Do not write all expected 200/401 outcomes solely based on scope**: final results depend on **issuer/audience/ACL and token timing**. Authority unit tests and end-to-end business access tests should be clearly separated.

## 32. Testing 401 vs. 403: Two Different Failures

Suppose:

- `GET /api/orders/42` requires `SCOPE_orders:read`.
- A client sends an invalid or revoked token.
- A second client has a valid token with only `SCOPE_orders:write`.

### Expectations

```text
Case A:
  AS introspection -> active:false
  Spring Authentication -> không hợp lệ
  API -> 401 invalid_token (thường theo Bearer scheme)

Case B:
  AS introspection -> active:true, scope=orders:write
  Spring GrantedAuthorities -> SCOPE_orders:write
  Rule GET cần SCOPE_orders:read
  API -> 403 insufficient_scope khi phù hợp

Case C:
  AS timeout
  Không có cache introspection hợp lệ
  API -> fail closed (có thể 503 theo exception strategy)
  KHÔNG tự suy token đã hết hạn
```

**Do not use HTTP status codes as a source for granting authorities**. Authorities come from the authentication result; error handling is only how the outcome is presented.

### Challenge Headers

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
```

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
```

Exact responses depend on `BearerTokenAuthenticationEntryPoint`, the access denied handler, Spring version, and configuration. In production, test **status, headers, and absence of side effects**.

## 33. Spring Security 7 and Factor Authorities

Modern Spring Security introduces the concept of **factor authorities** for authentication mechanisms and MFA support. Spring Security 7 documentation describes cases where Bearer authentication may carry an additional **`FACTOR_BEARER`** authority.

### What Does This Impact?

A token with scope `orders:read` may result in an `Authentication` containing:

```text
SCOPE_orders:read
FACTOR_BEARER                 # tùy phiên bản và cơ chế xác thực
```

**`FACTOR_BEARER` is not an OAuth scope** and does not mean the caller has `orders:read` permission. It describes the **factor used during authentication**, not replacing business authorization.

### Proper Test

```java
assertThat(authorityNames).contains("SCOPE_orders:read");
assertThat(authorityNames).doesNotContain("SCOPE_orders:write");
```

**Fragile test when upgrading versions:**

```java
assertThat(authentication.getAuthorities()).hasSize(1);
```

Details about factors may vary between Spring Security 6 and 7. **Do not manually add/remove `FACTOR_*` to bypass MFA policies**; if the system enforces multi-factor requirements, use official mechanisms and integration tests.

## 34. Servlet and WebFlux: Same Concepts, Different APIs

This lesson primarily uses **Servlet**. If the application uses **Spring WebFlux**, some component names differ:

| Topic | Servlet Stack | WebFlux Stack |
|---|---|---|
| HTTP security | `HttpSecurity` | `ServerHttpSecurity` |
| Filter chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Opaque introspection | `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| Default introspector | `SpringOpaqueTokenIntrospector` | `SpringReactiveOpaqueTokenIntrospector` |
| Principal | `OAuth2AuthenticatedPrincipal` | `OAuth2AuthenticatedPrincipal` |
| Authorities | `GrantedAuthority` | `GrantedAuthority` |
| HTTP rules | `authorizeHttpRequests` | `authorizeExchange` |
| Method security | `@EnableMethodSecurity` | `@EnableReactiveMethodSecurity` when needed |

**Do not arbitrarily use Servlet `SecurityContextHolder` in reactive pipelines** assuming the principal always matches the request. Reactive security context is propagated via Reactor context; use reactive APIs and appropriate tests.

### Conceptual WebFlux Example

```java
@Bean
SecurityWebFilterChain webfluxSecurity(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchange -> exchange
            .pathMatchers("/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyExchange().denyAll()
        )
        .oauth2ResourceServer(resourceServer ->
            resourceServer.opaqueToken(Customizer.withDefaults())
        )
        .build();
}
```

This is an illustrative structure; method-specific routes, dependencies, and the reactive introspector must be configured for your project's WebFlux version.

## 35. Threat Model: How Can Authority Mapping Become a Privilege Escalation Path?

```mermaid
flowchart TD
    T["Bearer opaque token từ caller"] --> A{"AS introspection đáng tin và active?"}
    A -- "Không" --> D["401 / Fail closed"]
    A -- "Có" --> V{"Issuer, aud, exp, tenant, binding hợp lệ?"}
    V -- "Không" --> D
    V -- "Có" --> M["Mapping scope/role theo allowlist"]
    U["Untrusted header X-Role/X-Scope"] -.-> X["Không được nhập vào mapping"]
    X -.-> M
    M --> Q{"GrantedAuthority đáp ứng HTTP/method rule?"}
    Q -- "Không" --> F["403"]
    Q -- "Có" --> B{"Business ACL cho record/tenant?"}
    B -- "Không" --> F
    B -- "Có" --> P["ALLOW đúng phạm vi"]
```

### Key Risk Points

**Spoofing:** A request sets `X-Role=ADMIN`; a custom mapper trusts the header.

**Tampering/trust confusion:** Using an introspection URL from the request and accepting a fake `active:true`.

**Elevation of privilege:** An `admin` scope in tenant A is mapped to a global `ROLE_SUPERADMIN`.

**Information disclosure:** A controller exposes all token attributes to the browser or logs.

**DoS:** Every request must introspect; cache miss storms or AS outages cause overload.

**Stale authorization:** Caching `Authentication`/authorities for too long after revocation, role changes, or tenant removal.

### Defense in Depth

- Clear AS token/grant policy permissions.
- RS trusts introspection only from a fixed trusted AS.
- Mapping using allowlists, namespaces, and schemas.
- HTTP + method authorization by scope.
- Business ACL / tenant isolation.
- Appropriate positive cache TTL / invalidation.
- Token/metadata redaction.
- Security integration tests, not just unit tests.

## 36. Practical Scenario: Orders API with User and Service Client

Suppose the Orders API serves two types of callers:

1. **User's BFF:** Token has `sub=user-123`, `scope=orders:read`, and `aud=orders-api`.
2. **Inventory worker:** Client credentials token has `client_id=inventory-worker`, `scope=orders:write`, and matching audience.

### Policy Rules

| Action | Required Authority | Additional Conditions |
|---|---|---|
| GET order by ID | `SCOPE_orders:read` | User/worker belongs to tenant and has permission on order |
| POST order | `SCOPE_orders:write` | Business policy allows creating order in tenant |
| Export orders | `SCOPE_orders:export` | Role/approval and export limits |
| Update admin policy | `ROLE_ORDER_ADMIN` and/or dedicated scope | Trusted admin identity only, tenant scope, MFA when needed |

**Not every client credentials token has a human user `sub`**. For machine-to-machine, identity and ACL may rely on `client_id` and workload policy.

### Common Mistake

A developer adds:

```java
.requestMatchers("/api/orders/**").authenticated()
```

to fix a 403 caused by a scope mismatch, accidentally **opening the entire Orders API to any still-active Billing token**. Fix the **scope mapping or grant** properly instead of loosening rules arbitrarily.

### Proper Debugging Workflow

1. Confirm the token's issuer and audience per contract, without pasting raw tokens into tickets.
2. Verify whether AS introspection returns the right `scope`.
3. Inspect the authorities mapped by the Resource Server using an audit that **logs only safe permission names**.
4. Compare route/method rules against the exact `SCOPE_...` string.
5. Verify domain ACL and tenant.
6. Distinguish 401 invalid token, 403 missing authority, and AS timeout.
7. Check cache/policy versions after grant changes.

## 37. Checklist for Implementing `GrantedAuthority` Safely

### Concepts and Scope Mapping

- [ ] Team distinguishes `OAuth scope`, `GrantedAuthority`, `ROLE_`, and domain ACL.
- [ ] Scope `orders:read` produces `SCOPE_orders:read` under default mapping.
- [ ] Rules use `hasAuthority("SCOPE_...")`, not confused with `hasRole`.
- [ ] Do not assume every authority is a scope (roles/factors may exist).
- [ ] Unknown scopes/roles do not automatically become admin.
- [ ] Custom mappings have allowlists, versioning, and tests.
- [ ] Do not create authorities from caller-supplied HTTP headers/queries.

### Configuration and Authentication

- [ ] `SecurityFilterChain` uses `oauth2ResourceServer(...opaqueToken...)` for the right stack.
- [ ] RS introspection URI/credentials are configured from trusted sources, protecting secrets.
- [ ] Delegate introspector performs AS verification before mapping roles.
- [ ] Do not use user-selected introspection URIs causing SSRF/token leaks.
- [ ] `active:false` and schema errors are rejected without creating an authenticated principal.
- [ ] RS verifies issuer, audience, expiration, tenant, and sender proof per contract.
- [ ] Multi-AS/multi-tenant setups do not share permissions across wrong contexts.
- [ ] Do not leave every route on `authenticated()` when scopes are required.
- [ ] `@EnableMethodSecurity` actually works; self-invocation is tested.
- [ ] Check API compatibility for the current Spring Security version.

### Authorization and Operations

- [ ] HTTP and method rules require exact authorities.
- [ ] Business ACL checks permissions on the real order/customer/tenant.
- [ ] 401, 403, and AS outages are properly classified; no fail-open.
- [ ] Introspection/authority caches have bounded TTL not exceeding `exp`.
- [ ] Revocation, role removal, and tenant removal have SLO/enforcement tests.
- [ ] Never log raw Bearer tokens, principal attributes/PII, or client secrets.
- [ ] Tests cover standard mapping, custom roles, issuer mismatch, audience mismatch, ACL, and method security.
- [ ] Tests cover AS unavailable, expired cache, signer/issuer mix-up, and sender-bound tokens if used.
- [ ] Tests do not assert a fixed total number of authorities if the framework adds factor authorities.
- [ ] Use `spring-security-test` and end-to-end opaque introspection tests, not just `@WithMockUser`.

## 38. Self-Check Questions

**1. What is `GrantedAuthority`?**

It is an abstraction representing a permission in `Authentication`, typically via `SimpleGrantedAuthority` with a string name used in authorization rules.

**2. An opaque token has scope `orders:read`. What authority does Spring Security create by default?**

`SCOPE_orders:read`. It does not automatically become `ROLE_orders:read` or `ROLE_ADMIN`.

**3. Does `hasRole("ADMIN")` check `SCOPE_admin`?**

No. By default it checks `ROLE_ADMIN` (unless the role prefix has been customized).

**4. If an authenticated token lacks `SCOPE_orders:write`, what does POST Orders typically return?**

Usually 403 for missing authority/scope when authentication is valid and the endpoint requires write access. Handler configuration still applies.

**5. Why does having `GrantedAuthority` not prove a token is still active?**

An authority is data mapped at one authentication point in time; the token may expire or be revoked afterward. The RS must enforce validation/cache freshness per policy.

**6. Can `ROLE_ADMIN` be created from the `X-Role` request header?**

No. Caller-controlled headers are untrusted; authorities may only be mapped from verified policy/AS sources through an allowlist.

**7. When should an `OpaqueTokenIntrospector` wrapper be used?**

When additional metadata validation or authority mapping is needed based on a principal already authenticated by the AS. Never skip the delegate.

**8. How does `OpaqueTokenAuthenticationConverter` differ from an introspector?**

The converter turns an **introspected principal into an `Authentication`**; the introspector verifies the token and produces the principal/attributes. They serve different purposes.

**9. Can a token with `SCOPE_orders:read` read Order 42 belonging to another tenant?**

No. The RS must verify tenant and business ACL; scopes do not replace object-level permissions.

**10. Will a token with `aud=billing-api` and `scope=orders:read` be accepted by the Orders API?**

No, if the audience does not include the Orders API. Scopes do not override audience.

**11. Why does a passing `@WithMockUser` test not prove introspection works?**

Because `@WithMockUser` creates a mock authentication; it neither calls the AS nor verifies scope mapping from introspection.

**12. Does Spring Security Test's `opaqueToken()` send tokens to the AS automatically?**

No. It generally creates a simulated authentication to test authorization rules. A separate test is needed for the real/stubbed introspector pipeline.

**13. If the AS times out, should a temporary `SCOPE_orders:read` be granted so the API stays operational?**

No. Without proof of active status, fail closed; a verified cache still within policy TTL may be used, never fabricated authorities.

**14. Why might `authorities.size()==1` tests break after upgrading to Spring Security 7?**

Authentication may include an additional factor authority such as `FACTOR_BEARER`. Tests should check exact business authorities rather than assuming a fixed total count.

**15. Should `authentication.getTokenAttributes()` be returned verbatim via `/me`?**

Not by default. Introspection metadata may contain PII, scopes, tenant info, and security metadata. Expose only the needed projection.

**16. How should identically named scopes across multiple issuers be handled?**

Map authorities only after the token is verified within the **correct trust domain/issuer**, verifying audience and tenant. Do not apply permissions across issuers.

**17. Why can adding `ROLE_ORDER_MANAGER` to every token with `orders:read` scope be dangerous?**

Because read scopes may belong to many clients/tenants while a manager role holds broader privileges; such mapping is privilege escalation without explicit policy.

**18. Why does method security not eliminate the need for business ACLs?**

Because `@PreAuthorize("hasAuthority(...)")` usually only checks coarse-grained permissions. Access to specific records still requires owner/tenant/ACL checks.

## Remember

**`GrantedAuthority` is the bridge between authentication results and authorization decisions in Spring Security.** With **opaque access tokens**, the Resource Server introspects the token via the Authorization Server, and Spring Security typically converts scopes into **`SCOPE_<scope>`** (e.g., `orders:read` → `SCOPE_orders:read`). Use **`hasAuthority("SCOPE_orders:read")`** to check scopes; **`hasRole("ADMIN")`** defaults to `ROLE_ADMIN`, not OAuth scopes.

**Never create authorities from caller-declared data or unverified tokens.** When customization is needed, use `OpaqueTokenIntrospector`/`OpaqueTokenAuthenticationConverter` in their proper roles, preserving trust validation, allowlisted role mapping, and issuer/audience/expiration/tenant/sender-binding checks where applicable. **Authorities do not replace domain ACLs or token revocation**; caches and policies must have explicit freshness/TTL, and when the AS cannot verify a token, fail closed. Test across HTTP rules, method rules, introspection integration, data authorization, and 401/403/AS failure cases.

**Official references:**

- [Spring Security — OAuth 2.0 Resource Server: Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection configuration, `SCOPE_` mapping, custom introspector, and authentication.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, `hasAuthority`/`hasRole`.
- [Spring Security — `OpaqueTokenAuthenticationConverter` Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenAuthenticationConverter.html): converting introspection results into authentication.
- [Spring Security — Multi-Factor Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/mfa.html): `FactorGrantedAuthority` and factor mechanisms in newer versions.
- [Spring Security — Opaque Token (WebFlux)](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): reactive equivalents.
- [Spring Security — Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): comparing JWT claims→authority with opaque tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662).
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749).
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750).
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009).
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700).

**Version note:** Examples target modern Spring Security servlet configurations, avoiding legacy APIs such as `WebSecurityConfigurerAdapter`. Details of builders, converter registration, and factor authorities should be verified against your project's **exact version** before going to production.

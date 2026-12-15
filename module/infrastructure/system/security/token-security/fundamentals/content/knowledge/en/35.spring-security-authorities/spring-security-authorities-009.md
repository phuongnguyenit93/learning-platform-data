# Method Security with Token Authorities

> **Chapter:** Spring Security authorities
> **Module:** `SECURITY_TOKEN_SECURITY_FUNDAMENTALS`
> **Scope:** Trust models and access token lifecycles in OAuth 2.0/OIDC, verifying JWT/opaque tokens, issuer, audience, scope, claims, revocation, and preventing unauthorized token use.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **JWT claim**, **OAuth scope**, **Spring Security `GrantedAuthority`**, and **role**.
2. Explain how an **access token verified by the resource server** becomes an `Authentication` object in `SecurityContext`.
3. Enable and use **method security** with `@EnableMethodSecurity`, `@PreAuthorize`, `@PostAuthorize`, and appropriate SpEL expressions.
4. Design checks covering both **operation permissions** and **object/tenant permissions**, avoiding trusting a generic authority alone.
5. Recognize limitations of Spring AOP proxies, self-invocation, SpEL parameters, and when post-authorization should not be used.
6. Test flows for missing tokens, invalid tokens, missing scopes, wrong tenants, and distinguish method-authorization tests from real JWT signature verification tests.

## 2. Why Is Method Security Still Needed When You Have Tokens?

Suppose `orders-api` accepts access tokens issued by an authorization server. An employee may hold `orders.read` yet not be allowed to edit orders; a partner may also hold `orders.read` yet only read orders within their own tenant.

Token **authentication** answers: "Whose valid credential does this request carry, from which issuer, and for which API?" **Authorization** answers: "Is that subject permitted to perform this operation on this specific data?"

```mermaid
flowchart LR
    C[Client with access token] --> F[HTTP Security Filter Chain]
    F --> V[JWT verification or introspection]
    V --> A[Authentication + GrantedAuthority]
    A --> S[SecurityContext]
    S --> M[Method security: @PreAuthorize]
    M --> P[Tenant/object check policy]
    P --> D[Service / Repository]
```

In Spring Security, endpoint checks via `authorizeHttpRequests` guard HTTP entry points, whereas **method security** protects Spring-managed method calls—especially services invoked by multiple controllers or business flows.

A token carrying scope `orders.read` does not automatically permit:

- reading another tenant's orders;
- editing orders, even if the write handler shares the same controller;
- using a token issued for another API when `aud` does not match;
- using an **ID token** or **refresh token** as an access token.

Method security adds a decision layer close to business behavior; it **does not replace** verifying issuer, audience, signature/status, and token expiration beforehand.

## 3. From Token Claims to GrantedAuthority

### 3.1. Terminology to Get Right

| Concept | Where It Appears | Meaning |
| --- | --- | --- |
| **Claim** | JWT payload or introspection metadata | Data asserted by the issuer in the token, such as `sub`, `iss`, `aud`, `scope`, `tenant_id`. |
| **Scope** | `scope` or `scp` per AS contract | Permissions granted to the access token, e.g., `orders.read`. |
| **GrantedAuthority** | `Authentication.getAuthorities()` in Spring Security | Permission string Spring uses to evaluate `hasAuthority(...)`. |
| **Role** | Business permission grouping, typically mapped as `ROLE_...` | Role groups like `ADMIN`, `SUPPORT`; not automatically identical to OAuth scopes. |
| **Principal/Authentication** | `SecurityContext` | Current authenticated entity and state, plus converted authorities. |

Example payload of a **JWT access token issued for `orders-api`**:

```json
{
  "iss": "https://id.example.test",
  "sub": "employee-42",
  "aud": ["api://orders"],
  "scope": "orders.read orders.create",
  "tenant_id": "tenant-07",
  "iat": 1760000000,
  "exp": 1760000900
}
```

In Spring Security 6's default JWT Resource Server setup, `JwtGrantedAuthoritiesConverter` typically reads `scope` or `scp` and creates authorities prefixed with **`SCOPE_`**. Example:

```text
JWT scope="orders.read orders.create"
             |
             v
Authentication.getAuthorities():
  SCOPE_orders.read
  SCOPE_orders.create
```

This is a **mapping rule**; `scope` in a token is not inherently a `GrantedAuthority` object. The token must be validly verified before Spring trusts claims and constructs `JwtAuthenticationToken`.

### 3.2. How Does `hasAuthority` Differ from `hasRole`?

| Expression | Condition Required on `Authentication` |
| --- | --- |
| `hasAuthority('SCOPE_orders.read')` | Has exact authority `SCOPE_orders.read` |
| `hasAnyAuthority('SCOPE_orders.read', 'SCOPE_orders.write')` | Has at least one listed authority |
| `hasRole('ADMIN')` | Requires `ROLE_ADMIN` authority by default |
| `hasAuthority('ROLE_ADMIN')` | Has exact authority `ROLE_ADMIN` |
| `isAuthenticated()` | Is authenticated; **does not inherently carry business permissions** |

**Common mistake:** the token has `scope=orders.read`, and the developer writes `@PreAuthorize("hasRole('orders.read')")`. `hasRole` checks a role with the `ROLE_` prefix under default conventions, so it does not match `SCOPE_orders.read`.

If the AS places roles in a custom claim like `app_roles`, Spring **does not automatically turn every such role into an authority**. You must declare the mapping, specify which issuer may assign which roles, and avoid taking `ROLE_ADMIN` from a client-supplied request header.

### 3.3. Why Authority Alone Is Insufficient for Data Decisions

`SCOPE_orders.read` may be issued to both employees and partners. An authority expresses *a broadly permitted operation*. Data policy also needs to determine:

- `iss` and `sub` of the authenticated subject;
- which tenant the subject belongs to according to trusted server-side data;
- which tenant owns the actual order and what relationship the user has with it;
- business constraints such as order state, approvals, or effective time windows.

Two different issuers can both emit `sub=42`. When identifying users across multiple issuers, use the logical key **`(iss, sub)`**, or an internal identifier linked through a verified process. Never use `sub` or `email` alone to grant permissions across issuers.

## 4. Enabling Method Security in Spring Security

Assume the application runs **Spring Boot 3 / Spring Security 6** using OAuth 2.0 Resource Server with JWT access tokens. The configuration below shows a complete example of JWT verification and scope mapping. The code must be integrated into an application with matching controllers, services, and repositories.

```yaml
# application.yml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.test
```

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity // Enables @PreAuthorize/@PostAuthorize (default).
public class OrdersSecurityConfig {

    private static final String ISSUER = "https://id.example.test";
    private static final String AUDIENCE = "api://orders";

    @Bean
    SecurityFilterChain filterChain(
        HttpSecurity http,
        JwtAuthenticationConverter authorityConverter
    ) throws Exception {
        http
            // Suitable only when the app is a stateless Bearer-token API,
            // with no cookie-based authentication flows.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth -> oauth.jwt(jwt ->
                jwt.jwtAuthenticationConverter(authorityConverter)
            ));

        return http.build();
    }

    @Bean
    JwtAuthenticationConverter authorityConverter() {
        JwtGrantedAuthoritiesConverter scopes =
            new JwtGrantedAuthoritiesConverter();

        // The AS contract in this example uses space-separated "scope".
        scopes.setAuthoritiesClaimName("scope");
        scopes.setAuthorityPrefix("SCOPE_");

        JwtAuthenticationConverter converter =
            new JwtAuthenticationConverter();
        converter.setJwtGrantedAuthoritiesConverter(scopes);
        return converter;
    }

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withIssuerLocation(ISSUER).build();

        OAuth2TokenValidator<Jwt> base =
            JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audience = token ->
            token.getAudience() != null
                && token.getAudience().contains(AUDIENCE)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Access token is not intended for Orders API",
                        null
                    )
                );

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(base, audience)
        );
        return decoder;
    }
}
```

**Verification layers in this example:**

1. **`JwtDecoder`** verifies the JWT, issuer, timestamps, and audience against `orders-api` policy. Signatures must be checked using the trusted issuer's JWKS/keys and allowed algorithms.
2. **`JwtAuthenticationConverter`** transforms `scope` from a *verified* JWT into `SCOPE_...` authorities.
3. **HTTP security** requires an authenticated request; **method security** determines which method needs which scope and extra data policies.
4. `@EnableMethodSecurity` enables Spring AOP-based method checks; the legacy `@EnableGlobalMethodSecurity` is not needed.

**Note on CSRF:** disable CSRF as shown only for truly stateless APIs authenticating via Bearer tokens that **never** accept cookie login sessions. If the application also uses cookies/sessions for browsers, keep or design appropriate CSRF defenses for that part of the application.

**Note on token type:** valid `iss`, `aud`, and signature are still insufficient if the authorization server can also issue **ID tokens** with the same audience. Establish an AS contract distinguishing access tokens from ID tokens (such as token profile/`typ` and required claims per AS format). Similarly, the API must never accept refresh tokens as access tokens.

## 5. Using `@PreAuthorize` to Protect Service Methods

`@PreAuthorize` evaluates an expression **before Spring invokes the method body**. If permissions are insufficient, the method does not execute.

Example of an `OrderService` with three operations:

```java
package example.orders.service;

import java.util.UUID;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.read') " +
        "and @orderPolicy.canRead(authentication, #orderId)"
    )
    public OrderView getOrder(UUID orderId) {
        return orders.loadView(orderId);
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.create') " +
        "and @orderPolicy.canCreate(authentication, #tenantId)"
    )
    public OrderView createOrder(UUID tenantId, CreateOrderInput input) {
        return orders.create(tenantId, input);
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.write') " +
        "and @orderPolicy.canEdit(authentication, #orderId)"
    )
    public OrderView updateOrder(UUID orderId, UpdateOrderInput input) {
        return orders.update(orderId, input);
    }
}
```

`OrderRepository`, `OrderView`, `CreateOrderInput`, and `UpdateOrderInput` represent the application's own business layer types and must be defined in a real implementation.

The expression enforces two conditions:

- **Scope**: the token holds read/create/write permission per the OAuth contract.
- **Object policy**: the authenticated subject is actually permitted to act on the requested tenant or order.

With `and`, the expression denies the operation if either condition fails. When the service is called from another controller, the security interceptor still runs as long as the call goes **through the Spring proxy**.

### 5.1. Accessing Parameters in SpEL

In `@PreAuthorize`, `#orderId` and `#tenantId` are method parameters. When building, preserve parameter names so Spring can discover them—for example with Java compiler option `-parameters`—or declare names explicitly with `@P` per your version's API.

If the build environment does not preserve parameter names, positional references like `#p0` and `#p1` work, though they are brittle when method signatures change.

Note: `authentication` inside the expression is the `Authentication` supplied by `SecurityContext`, **not** an object sent by the client in the request body.

## 6. Writing an Object-Level Permission Policy

`@orderPolicy.canRead(authentication, #orderId)` references a bean named `orderPolicy`. This bean delegates the decision to the business layer using the verified identity.

```java
package example.orders.security;

import java.util.UUID;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.stereotype.Component;

@Component("orderPolicy")
public class OrderPolicy {

    private final OrderAccessRepository access;

    public OrderPolicy(OrderAccessRepository access) {
        this.access = access;
    }

    public boolean canRead(Authentication authentication, UUID orderId) {
        Jwt jwt = verifiedJwt(authentication);
        if (jwt == null || orderId == null) return false;

        return access.hasReadAccess(
            orderId,
            jwt.getIssuer().toString(),
            jwt.getSubject()
        );
    }

    public boolean canEdit(Authentication authentication, UUID orderId) {
        Jwt jwt = verifiedJwt(authentication);
        if (jwt == null || orderId == null) return false;

        return access.hasEditAccess(
            orderId,
            jwt.getIssuer().toString(),
            jwt.getSubject()
        );
    }

    public boolean canCreate(Authentication authentication, UUID tenantId) {
        Jwt jwt = verifiedJwt(authentication);
        if (jwt == null || tenantId == null) return false;

        return access.canCreateWithinTenant(
            tenantId,
            jwt.getIssuer().toString(),
            jwt.getSubject()
        );
    }

    private Jwt verifiedJwt(Authentication authentication) {
        if (!(authentication instanceof JwtAuthenticationToken jwtAuth)
            || !jwtAuth.isAuthenticated()) {
            return null;
        }

        Jwt jwt = jwtAuth.getToken();
        return jwt.getIssuer() != null && jwt.getSubject() != null
            ? jwt : null;
    }
}
```

`OrderAccessRepository` is the **business permission query contract** to implement per your database and access rules. Example for checking order reads:

```sql
-- Illustrative SQL: server-managed membership,
-- same tenant as the order, and active read permission.
SELECT EXISTS (
    SELECT 1
    FROM orders o
    JOIN tenant_memberships m ON m.tenant_id = o.tenant_id
    WHERE o.id = :order_id
      AND m.issuer = :issuer
      AND m.subject = :subject
      AND m.active = TRUE
      AND m.can_read_orders = TRUE
);
```

In a real system, `canEdit` might also check role on the order, order state, approval conditions, and write rights. `canCreateWithinTenant` must confirm the target tenant is within the subject's active scope.

**Key security points:**

- `JwtAuthenticationToken` should only be built from a JWT **verified by the resource server** on an appropriate Bearer flow; constructing `Authentication` manually in tests or other code does not provide signature guarantees.
- If opaque tokens must be supported, `Authentication` is usually not a `JwtAuthenticationToken`; abstract identity/scopes from `BearerTokenAuthentication` or a normalized principal. Never force-cast to JWT when the API accepts opaque tokens.
- An AS-signed `tenant_id` can serve as a **hint confirmed at issuance time**, yet memberships or record permissions may have changed since. When business rules require current permissions, check server-side state rather than trusting stale claims alone.
- If data can change between the policy check and service execution (**TOCTOU**), protect via tenant/owner-bound queries, transactions/locking, or suitable consistency controls. Do not perform a single detached check followed by an unconstrained query.
- When supporting multiple issuers, `(iss, sub)` must preserve identity boundaries; account linking requires a trusted verification process.

## 7. `@PostAuthorize`, `@PreFilter`, `@PostFilter`, and Other Annotations

Beyond `@PreAuthorize`, method security offers other check types. Choose by purpose rather than placing every annotation on every method.

| Mechanism | Timing | Reasonable Use Case | Risks / Limitations |
| --- | --- | --- | --- |
| `@PreAuthorize` | Before method runs | Early rejection by scope and inputs | Policy must have enough information; avoid proxy bypass |
| `@PostAuthorize` | After method returns | Checking permissions on the returned object of a **read method** | Body already executed; unsuitable for stopping side effects of writes |
| `@PreFilter` | Filters input collection per expression | Controlled input filtering in special cases | Does not replace counts, membership checks, or server-side validation |
| `@PostFilter` | Filters result collection after loading | Small datasets, auxiliary filtering | Records already queried/instantiated; costly, breaks pagination |
| `@Secured` | Metadata-based permission check | Simple role/authority rules | Requires `securedEnabled = true`; less flexible than SpEL |
| `@RolesAllowed` | Role check | Jakarta Security standard integration | Requires `jsr250Enabled = true`; follows configured role convention |

Example of a **read-only** method without side effects using post-authorization:

```java
@PostAuthorize(
    "returnObject != null and @orderPolicy.canViewResult(authentication, returnObject)"
)
public OrderView loadOrderSummary(UUID id) {
    return repository.loadSummary(id);
}
```

The example requires implementing `canViewResult` per policy. If sensitive documents or data could leak into logs, caches, events, or side effects inside the method, post-authorization **cannot undo what already happened**. For large lists of orders, prefer **database queries already filtered by permissions/tenant** rather than `@PostFilter` stripping items after loading everything.

To enable other annotations, declare:

```java
@EnableMethodSecurity(
    prePostEnabled = true,
    securedEnabled = true,
    jsr250Enabled = true
)
```

Enabling extra annotations does not automatically create authorities or map roles. Pick one primary style and keep permission semantics consistent across services.

## 8. Mapping Custom Roles from JWT: Be Careful with Trust Sources

Many ASes emit roles in custom claims, e.g., `app_roles: ["SUPPORT"]`. If business logic needs `hasRole('SUPPORT')`, the resource server requires a controlled **authority converter**:

```text
Verified JWT:
  iss = https://id.example.test
  aud = api://orders
  scope = "orders.read"
  app_roles = ["SUPPORT"]

Managed converter:
  SCOPE_orders.read
  ROLE_SUPPORT

@PreAuthorize("hasRole('SUPPORT') and hasAuthority('SCOPE_orders.read')")
```

**Never automatically add `ROLE_ADMIN` from arbitrary `roles` strings across arbitrary issuers.** A partner issuer might define an `ADMIN` role scoped **only within the partner's system**, completely distinct from internal administrators.

When roles are needed:

1. Accept them only from a **trusted issuer/audience** and a claim with an explicit contract.
2. Map via an **allowlist of roles recognized by the RS**, preferring dedicated namespaces like `ROLE_PARTNER_MANAGER` across multiple trust domains.
3. Separate **user roles** from **client credentials** permissions. Server tokens do not automatically act as human tenant administrators.
4. Never skip object-level checks even for higher roles. Support accounts may require approval workflows, auditing, and tenant limits when accessing customer data.

A signed JWT claim proves its origin and integrity in transit; it **does not prove every value inside should become an equivalent application privilege**.

## 9. Common Method Security Mistakes

### 9.1. Self-Invocation Bypasses the Spring Proxy

```java
@Service
public class OrderJobService {

    public void run() {
        // May not pass through this bean's proxy.
        this.deleteOrder("ord-123");
    }

    @PreAuthorize("hasAuthority('SCOPE_orders.delete')")
    public void deleteOrder(String id) {
        // Body performs sensitive operation.
    }
}
```

In typical proxy configurations, method security applies when calls **pass through the Spring-managed proxy**. Internal `this.deleteOrder(...)` calls can bypass the security interceptor even though the method is annotated.

**Fix:** place the protected method in a separate Spring bean and call it via the injected bean; or organize service boundaries so entry points are properly guarded. Never annotate `private`/`final` methods expecting AOP proxies to intercept every call. If the application uses AspectJ weaving, mechanics differ and must be tested separately.

### 9.2. Protecting Only Controllers While Leaving Services Unguarded

A controller has `@PreAuthorize`, yet the underlying service is invoked by another controller, message listener, job, or GraphQL endpoint without checks. Place critical policies at **service boundaries** in addition to HTTP/endpoint protections where appropriate.

However, internal jobs lacking a user `SecurityContext` need **explicit system authorization mechanisms**, such as a dedicated service principal or specialized business service; never forge an `ADMIN` user simply to satisfy annotations.

### 9.3. Using the Wrong Authority Prefix

```java
// WRONG if the token is only converted to SCOPE_orders.read:
@PreAuthorize("hasRole('orders.read')")

// RIGHT with default scope mapping:
@PreAuthorize("hasAuthority('SCOPE_orders.read')")
```

Every permission name in `@PreAuthorize` must match the **exact string** in `Authentication.getAuthorities()`. When customizing `JwtGrantedAuthoritiesConverter`, write tests proving the actual mapping, including cases where `scope` is absent or mistyped.

### 9.4. Trusting Client-Supplied Routes or `tenantId`

```java
// WRONG: read scope does not grant permission for the requested tenant.
@PreAuthorize("hasAuthority('SCOPE_orders.read')")
public List<OrderView> getTenantOrders(UUID tenantId) {
    return orders.findAllByTenantId(tenantId);
}
```

Always check membership/ownership against the principal and tenant while scoping data queries. Never treat `X-Tenant-Id` or `tenantId` in a URL as proof the user belongs to that tenant.

### 9.5. Using Only `authentication.name` as the Ownership Key

Spring JWT authentication defaults `sub` as the principal name. In multi-issuer setups, `sub` values can collide. `@PreAuthorize("#ownerId == authentication.name")` may be insufficient; include the issuer or map to a verified internal user ID.

### 9.6. Post-Authorizing a Method with Side Effects

`@PostAuthorize` runs after the method body. If the method already transferred funds, sent emails, wrote files, or updated an order, a denied result **does not guarantee side effects are rolled back**. Use `@PreAuthorize` and business permission checks before acting.

### 9.7. Relying on Token Scopes While Bypassing Validators

`SCOPE_orders.write` is trustworthy only after the RS validates the token. Never manually Base64-decode payloads to grab `scope`, never build `UsernamePasswordAuthenticationToken` from request header claims, and never construct `JwtAuthenticationToken` from unverified client inputs.

### 9.8. Failing to Check Permission Freshness Over the Token Lifetime

Access tokens can outlive membership revocation. With offline JWTs, the RS can continue trusting claims/scopes until `exp` unless state or updated policy is checked. Consider short-lived access tokens, token introspection, denylists/versioning, or querying live permissions for sensitive operations.

## 10. How Do JWT and Opaque Tokens Affect Method Security?

`@PreAuthorize` operates on **`Authentication` and `GrantedAuthority`**, agnostic to whether the original token was JWT or opaque. The difference lies in **how `Authentication` is created**:

| Step | JWT Access Token | Opaque Access Token |
| --- | --- | --- |
| Token validation | JWT decoder verifies signature and claims | Introspector validates token at AS or equivalent trusted service |
| Extracting permissions | Converter reads `scope`/`scp` or policy claims | Introspection attributes mapped to authorities |
| Authentication object | Usually `JwtAuthenticationToken` | Usually `BearerTokenAuthentication` |
| Method security | `hasAuthority(...)`, policy beans | Same if authority mapping is consistent |
| Additional constraints | `iss`, `aud`, TTL, token type, and RS policy | `active`, issuer/introspection endpoint, audience, scope, token type |

If an API supports both formats, build policies on a **normalized internal principal** after authentication, or handle each `Authentication` type explicitly. Never rely on `JwtAuthenticationToken` if the system can receive opaque tokens.

**Access tokens differ from ID tokens and refresh tokens:** OIDC ID tokens are primarily for clients verifying login sessions; refresh tokens are used at the AS token endpoint. Method security must never be used to "excuse" accepting the wrong token type. Token-type checks must occur during RS authentication.

## 11. Layered Testing

At least three distinct testing layers exist, each providing different evidence.

### 11.1. Unit Testing Policy with Valid Identities

Test `OrderPolicy` or `OrderAccessRepository` logic: subject `(iss, sub)` with/without membership; which tenant owns an order; read/write rights; locked memberships; `null` inputs; and identical subjects across different issuers. These tests do not require signed tokens but must prove object-level logic.

### 11.2. Method/HTTP Tests with Mock Authentication

Spring Security Test supports `jwt()` in MockMvc. Illustrative example when an application has `POST /api/orders/{id}` invoking `OrderService.updateOrder(...)`:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderAuthorizationTest {

    @Autowired MockMvc mvc;

    @Test
    void readOnlyScopeCannotUpdateOrder() throws Exception {
        mvc.perform(
            post("/api/orders/123")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read")
                ))
        ).andExpect(status().isForbidden());
    }
}
```

This test is an illustrative structure; adjust request, JSON body, CSRF, and path to match your real controller. Because `jwt()` populates a mock `SecurityContext`, it **does not prove the RS verified signatures or issuer/audience**. It is suited to verifying that a *presumed-authenticated* token with only `SCOPE_orders.read` cannot write. If method policies depend on issuer, subject, or tenant, configure those claims and matching test data.

`@WithMockUser(authorities = "SCOPE_orders.read")` also tests string-based authorization yet does not produce `JwtAuthenticationToken`; policies requiring `Jwt` will reject it. Choose mocking helpers matching the real principal type.

### 11.3. Integration Tests with Real Signed Tokens

To test the **trust boundary**, generate JWTs signed with test keys, serve a mock issuer's JWKS, and send Bearer tokens through the real HTTP filter chain. Verify decoder, converter, and method guards together:

| Scenario | Expected | What It Proves |
| --- | --- | --- |
| Protected API called with no token | **401** | HTTP entry point |
| Self-signed JWT claiming valid `iss` | **401** | Invalid signature rejected |
| JWT from untrusted issuer | **401** | Allowlist/issuer validation |
| Valid JWT with `aud` of another API | **401** | Audience validation |
| Expired JWT or before `nbf` | **401** | Token lifecycle |
| Valid JWT with `scope=orders.read` | Has `SCOPE_orders.read` | Authority conversion |
| Valid JWT missing `orders.write` calling update | **403** | `@PreAuthorize` |
| JWT with read scope and matching tenant | Readable per business logic | Object authorization |
| JWT with read scope yet different tenant | **403** or 404 per policy | Tenant isolation |
| Valid tokens with colliding `sub` across two issuers | Identities not merged | Issuer + subject |
| ID token used as Bearer access token | **401** | Token type |
| Refresh token sent to API | **401** | Token separation |
| Membership revoked after token issuance | Denied per active policy | Dynamic permissions |
| Self-invocation calling annotated method | Test catches bypass | Method proxy boundary |

Do not write tests that merely mirror implementation details. Prioritize bugs where a misconfiguration would actually leak data or permit unauthorized writes.

**Note on status codes:** typically `401 Unauthorized` when unauthenticated or token invalid; `403 Forbidden` when authenticated yet lacking permissions. An API may return 404 per a resource-concealment policy, provided the choice is consistent and tested.

## 12. Monitoring, Revocation, and Theft Prevention

Method security is a **runtime authorization layer**, not a complete solution for stolen tokens. Leaked bearer access tokens can be replayed while still valid unless sender-constraining or extra state policies exist.

- **Reduce token exposure:** enforce HTTPS; never write raw `Authorization` headers or access tokens to logs, analytics, URLs, or stack traces; protect frontends against XSS and store tokens in a BFF if using that pattern.
- **Least privilege:** AS grants minimal scopes; RS maps only recognized authorities; each method checks minimal permissions and object policies.
- **Limit abuse window:** short-lived access tokens, protected/rotated/revoked refresh tokens per policy; dynamic permission checks for sensitive operations.
- **Additional replay protection:** DPoP/mTLS or sender-constrained tokens where architecture permits, anomaly monitoring, and token-reuse detection.
- **Revocation:** if the RS verifies JWTs strictly offline, tokens may remain valid until `exp` even after the AS revokes the session. Opaque tokens with introspection or denylists reflect revocation faster, depending on caching and contracts.
- **Safe observability:** log verified issuer, controlled subject ID, action, resource ID, allow/deny decision, and reason code; minimize personal data and never log raw tokens.

To distinguish **user** permissions from **service** permissions (Client Credentials), define clear policies by subject type, audience, and rights. Never let every token carrying `ROLE_ADMIN` access data simply because some issuer placed that claim in the token.

## 13. Code Review Checklist

- [ ] API validates JWT/opaque tokens via trusted issuer, signature/introspection, audience, expiration, and proper token type.
- [ ] `@EnableMethodSecurity` is enabled; sensitive methods are called through Spring proxies.
- [ ] `scope`/`scp` is mapped accurately to `SCOPE_...`; `hasRole` is used only when `ROLE_...` actually exists.
- [ ] Scopes and roles have clear semantics per AS/issuer; never import arbitrary roles as admin rights.
- [ ] Write methods are protected by `@PreAuthorize` and business policies **before** side effects.
- [ ] Owner/tenant checks run in service/repository; never rely solely on client-provided `tenantId`.
- [ ] Multi-issuer setups do not mix `sub` or `email`; use `(iss, sub)` or properly linked identities.
- [ ] `@PostFilter` does not replace permission-filtered queries on large lists.
- [ ] CSRF is configured appropriately for the actual authentication mechanism; never disable CSRF where cookies are used.
- [ ] Tests cover wrong scope, wrong tenant, wrong audience, missing token, self-signed token, method proxy, and post-revocation behavior.
- [ ] Never log Bearer tokens or embed client secrets in JavaScript; revocation/dynamic permissions have a clear policy.

## 14. Self-Check Questions

**1. Can `scope=orders.read` be used directly with `hasRole('orders.read')`?**

No. Default scope mapping produces authority `SCOPE_orders.read`; use `hasAuthority('SCOPE_orders.read')` or explicitly configure another converter if truly required.

**2. Does `@PreAuthorize` verify JWT signatures automatically?**

No. Signatures, issuer, audience, expiration, and token type are handled at the resource-server authentication layer. Method security evaluates the `Authentication`/authorities established after authentication.

**3. Why doesn't holding `SCOPE_orders.read` grant access to read every order?**

Scope expresses only the general operation category. Access to a specific order depends on tenant, membership, ownership, and current business status.

**4. Why can calling `this.securedMethod()` be dangerous?**

In Spring AOP proxy setups, self-invocation can bypass the interceptor enforcing `@PreAuthorize`. Invoke via a bean proxy or restructure service boundaries.

**5. Why is `@PostAuthorize` unsuitable for protecting a money-transfer method?**

It evaluates after the method has already run; side effects may already have occurred even if an `AccessDeniedException` is eventually thrown.

**6. Does MockMvc `with(jwt())` prove the system blocks forged JWTs?**

No. It injects a mock `Authentication` for testing permission/method rules. Verifying signatures and real issuer/audience enforcement requires integration tests running through the decoder with test signing keys/JWKS.

**7. What happens if a user is removed from a tenant before their JWT expires?**

If policy checks live database memberships, the method can deny immediately. If it trusts only `tenant_id` and roles in the old JWT, privileges may persist until expiration or until a revocation mechanism intervenes.

## 15. Practical Exercise

An `orders-api` accepts JWT access tokens issued by `https://id.example.test`, with `aud=api://orders`. Employee tokens carry `scope="orders.read orders.create orders.write"`; partner tokens carry `scope="orders.read"`. Data is stored per tenant. Endpoints:

```text
GET   /api/tenants/{tenantId}/orders/{orderId}
POST  /api/tenants/{tenantId}/orders
PATCH /api/tenants/{tenantId}/orders/{orderId}
```

Tasks:

1. Configure `@EnableMethodSecurity` and a converter mapping scopes to `SCOPE_...`.
2. Add `@PreAuthorize` to three service methods (read, create, edit), distinguishing broad scope permissions from tenant/object policies.
3. Design `OrderPolicy` to look up memberships by `(iss, sub)` along with tenant and order status checks.
4. Write tests: token lacking `orders.write` cannot edit; partner token with read scope cannot read internal tenant; wrong-audience token is rejected; identical `sub` across two issuers does not merge identities.
5. Explain why `@PostFilter` should not be used to filter the entire orders table after `SELECT *`, and how to restrict results inside the query.
6. Propose how to handle already-issued tokens when tenant permissions are revoked mid-session.

**Answer hint:** JWTs must be verified before the converter creates authorities. `GET` requires `SCOPE_orders.read`, `POST` requires `SCOPE_orders.create` or matching AS contract permission, and `PATCH` requires `SCOPE_orders.write`. Each method combines `@orderPolicy` with query-level permission constraints. Never merge identities across issuers, and never use `@PostAuthorize` to guard write operations.

---

**Key takeaway:** `GrantedAuthority` is **Spring Security's internal permission representation**, usually mapped from a **verified** access token. `@PreAuthorize` guards service behavior by scope/role, while data safety requires **checking permissions against the actual tenant and object**. Proper token trust, proper converters, proper proxies, and proper business policies are four distinct conditions that must all hold together.

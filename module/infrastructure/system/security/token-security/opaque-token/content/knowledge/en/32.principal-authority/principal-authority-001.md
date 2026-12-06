# Authentication Principal

> **Chapter:** Principals and Authorities  
> **Lesson:** Authentication principal  
> **Scope:** OAuth 2.0 opaque access tokens validated by Spring Security Resource Server (Servlet) using RFC 7662 introspection.  
> **Objective:** Understand `Authentication`, `principal`, `credentials`, and `authorities`; master how `OAuth2AuthenticatedPrincipal` is created from introspection metadata, read identity in Controller/Service, distinguish user tokens from machine tokens, verify scope–audience–issuer–tenant–owner, protect privacy, and test without confusing authenticated with authorized.

## 1. What question does the Authentication principal answer?

In Spring Security, the **principal** is the object representing the **subject that has been identified through an authentication mechanism**. When an API receives an access token, the application typically needs to know: "Who or what entity does this request represent?"

For example:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <opaque-access-token>
```

The Authorization Server (AS) may return introspection information:

```json
{
  "active": true,
  "sub": "orders-subject-7f3d",
  "client_id": "storefront-web",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

Spring Security converts the verification result into an `Authentication`; the **principal** inside `Authentication` represents the subject that the Resource Server (RS) can use for subsequent decisions.

However, two questions must be separated:

- **Authentication:** the token is authenticated; which subject does it represent?
- **Authorization:** is that subject allowed to read order 123, belonging to the right tenant, with the right scope?

**The principal is not a permit to access every resource.** An authenticated token can still be denied at the HTTP layer, method security, or business ACL.

## 2. Relationship between principal, Authentication, and SecurityContext

```mermaid
flowchart TD
    CLIENT[Client gửi opaque Bearer token] --> FILTER[BearerTokenAuthenticationFilter]
    FILTER --> MANAGER[AuthenticationManager]
    MANAGER --> PROVIDER[OpaqueTokenAuthenticationProvider]
    PROVIDER --> INTROSPECT[OpaqueTokenIntrospector]
    INTROSPECT --> AS[AS RFC 7662 introspection]
    AS -->|active=true + metadata| INTROSPECT
    INTROSPECT -->|OAuth2AuthenticatedPrincipal| PROVIDER
    PROVIDER -->|BearerTokenAuthentication| MANAGER
    MANAGER --> FILTER
    FILTER --> CONTEXT[SecurityContextHolder -> SecurityContext]
    CONTEXT --> AUTH[Authentication]
    AUTH --> PRINCIPAL[principal: OAuth2AuthenticatedPrincipal]
    AUTH --> AUTHORITIES[authorities: SCOPE_orders:read...]
    AUTH --> CREDS[credentials: token material]
    CONTEXT --> AUTHZ[AuthorizationFilter + business ACL]
```

At the time the controller runs in a valid Servlet request:

```java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

Object principal = authentication.getPrincipal();
Collection<? extends GrantedAuthority> authorities =
    authentication.getAuthorities();
```

This is the **model** for an authenticated request; on a public endpoint, `authentication` may be null or anonymous depending on configuration. You must check the type and context before casting.

The Spring Security documentation describes `Authentication` as both the **unauthenticated input** to `AuthenticationManager` and the **result representing an authenticated subject**. Not every created `Authentication` has permission to access an endpoint.

## 3. Four concepts that must be distinguished

| Concept | Spring Security API | Meaning |
| --- | --- | --- |
| **Principal** | `Authentication#getPrincipal()` | Object representing the subject, typically `OAuth2AuthenticatedPrincipal` for opaque tokens |
| **Name** | `Authentication#getName()` or `principal.getName()` | Principal name/identifier string according to mapping |
| **Credentials** | `Authentication#getCredentials()` | Authentication proof; with Bearer this may relate to the token; sensitive data |
| **Authorities** | `Authentication#getAuthorities()` | High-level permissions mapped by the authentication system, typically including `SCOPE_...` |

Example receiving metadata from AS:

```text
sub            = orders-subject-7f3d
scope          = orders:read orders:write
client_id      = storefront-web
aud            = Orders API
raw bearer T   = secret string
```

In the application:

```text
principal name = orders-subject-7f3d  (nếu mapping theo sub)
authorities    = SCOPE_orders:read, SCOPE_orders:write
credentials    = không được log/serialize
client_id      = thuộc tính metadata của OAuth client, không thay sub
audience       = resource mà token được cấp phép sử dụng
```

**Principal is identity; authorities are permissions; credentials are proof.** Mixing these three concepts leads to bugs such as using the token string as a user ID or treating every principal as having admin permissions.

## 4. How is the principal in opaque tokens different from JWT?

Token format and principal type are two separate layers:

| Aspect | Opaque token + introspection | Offline-verified JWT access token |
| --- | --- | --- |
| Verification | RS asks AS using `OpaqueTokenIntrospector` | RS verifies signature and claims using `JwtDecoder` |
| Common Authentication | `BearerTokenAuthentication` | `JwtAuthenticationToken` |
| Default Principal | `OAuth2AuthenticatedPrincipal` | `Jwt` |
| Principal data | Attributes from introspection response | Verified JWT claims |
| Getting `sub` | `principal.getAttribute("sub")` | `jwt.getSubject()` |
| Name mapping | Typically by `sub` if present | By configured principal claim (typically `sub`) |
| Revocation | AS can reflect status on a new introspect call | Requires additional mechanism if RS verifies JWT offline |

**Do not cast `Authentication#getPrincipal()` to `Jwt` just because the header has `Bearer`.** Both can use the Bearer scheme, but the authentication type comes from the verification configuration.

Conversely, a token string with three dot-separated parts can still be processed by RS using an **introspection** strategy if `opaqueToken()` is configured. Do not infer principal type using a regex on the token string.

## 5. Role of RFC 7662 when creating the principal

[OAuth 2.0 Token Introspection — RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html) defines how AS returns token status and metadata.

Example AS response:

```json
{
  "active": true,
  "sub": "orders-subject-7f3d",
  "scope": "orders:read",
  "client_id": "storefront-web",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

A valid flow:

1. RS receives Bearer T from the client.
2. `BearerTokenAuthenticationFilter` creates an authentication request.
3. `AuthenticationManager` delegates to the opaque token provider.
4. `OpaqueTokenIntrospector` sends T to AS via the configured endpoint and RS's own credentials.
5. AS returns `active:true` and metadata appropriate for the caller's scope.
6. The provider creates an authenticated `Authentication`.
7. `SecurityContext` holds the authentication during the request.
8. The controller/service uses the principal and authorities to perform its own authorization.

**`active:true` does not prove every claim is suitable for the current RS.** Audience, issuer, scope, expiration, and tenant must be verified by AS/RS according to the trust contract. If RS requires a field but does not receive it, it must reject according to policy rather than making assumptions.

## 6. Which interface is `OAuth2AuthenticatedPrincipal`?

In Spring Security, the interface:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
```

provides these important methods:

```java
String getName();
Map<String, Object> getAttributes();
<T> T getAttribute(String name);
Collection<? extends GrantedAuthority> getAuthorities();
```

Example in a service:

```java
OAuth2AuthenticatedPrincipal principal =
    (OAuth2AuthenticatedPrincipal) authentication.getPrincipal();

String name = principal.getName();
Object subject = principal.getAttributes().get("sub");
Object audience = principal.getAttributes().get("aud");
Collection<? extends GrantedAuthority> granted =
    principal.getAuthorities();
```

This snippet is only safe after ensuring authentication has been verified by Resource Server and `getPrincipal()` is of the expected type. In code using multiple authentication mechanisms, use `instanceof` instead of an unconditional cast.

**`OAuth2AuthenticatedPrincipal` is a security metadata object, not a JPA `User` entity.** By default, it does not have database relationships, passwords, email, or business methods.

## 7. `BearerTokenAuthentication` in Spring Security

With an opaque Bearer token, the usual authentication result is:

```java
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
```

A `BearerTokenAuthentication` object may allow accessing:

```java
Authentication auth = SecurityContextHolder.getContext().getAuthentication();

if (auth instanceof BearerTokenAuthentication bearer) {
    OAuth2AuthenticatedPrincipal p = bearer.getPrincipal();

    String principalName = p.getName();
    Map<String, Object> attrs = bearer.getTokenAttributes();

    // Chỉ đọc fields cần cho quyết định, không log toàn bộ attrs.
}
```

`BearerTokenAuthentication` also holds **credentials** related to the verified access token. Some APIs allow retrieving the token object from Authentication. **Do not put credentials/tokens into DTOs, logs, audit payloads, or exception messages**.

Spring Security 7 may attach an additional authority describing the **Bearer authentication factor** (for example `FACTOR_BEARER`) alongside scope authorities. Therefore, tests should not assume the authorities collection has exactly one element when a token has one scope; check **that the required authority is present** rather than comparing the entire list unless explicitly required.

## 8. Is `Authentication#getName()` always the user ID?

**No.** For opaque tokens, Spring Security documentation states that `Authentication#getName()` maps by default to the `sub` claim **if present**.

A response:

```json
{
  "active": true,
  "sub": "orders-user-42",
  "scope": "orders:read"
}
```

can lead to:

```text
authentication.getName() -> "orders-user-42"
principal.getName()      -> "orders-user-42"
```

However, RFC 7662 describes `sub` as **optional** metadata. For machine-to-machine tokens or tokens from an AS with a different profile, `sub` may be absent, empty, or carry non-user semantics.

Do not blindly write:

```java
String userId = authentication.getName();
orderService.readAnyOrderForUser(userId);
```

without checking the trust contract: `name` must represent an identifier **verified by AS and appropriate for the business domain**.

**Display name, subject ID, account ID, email, and OAuth `client_id` are different concepts.** Preferably, the service/domain layer uses an identifier with a clear contract, rather than using `getName()` as a "universal key" across all token models.

## 9. `sub`: the token's subject, not necessarily a human

`sub` stands for *subject*. In a token representing a user, it may be a user ID; in a service context, the subject may be a workload/client or a non-user entity.

Example user token:

```json
{
  "active": true,
  "sub": "tenant-a-user-42",
  "client_id": "storefront-web",
  "scope": "orders:read"
}
```

Example application token, depending on AS profile:

```json
{
  "active": true,
  "client_id": "reporting-worker",
  "scope": "reports:read",
  "aud": ["https://api.example.com/reports"]
}
```

**There is no universal rule that "a client_credentials token always has `sub` equal to `client_id`."** AS may issue or omit `sub` depending on profile and policy. A clear contract is needed on how to distinguish an **end-user principal** from an **application principal**.

A token having `client_id` does not mean it represents a specific user. Business owner/tenant rules must reflect the type of authenticated subject.

## 10. How do `client_id` and principal differ?

`client_id` in introspection is typically the **OAuth client to which the access token was issued / that requested the token**. `sub` is the **subject**, which may be the resource owner or entity represented by the token.

```text
client_id = storefront-mobile
sub       = orders-user-42

Ý nghĩa:
  storefront-mobile là ứng dụng OAuth.
  orders-user-42 là subject của token.

Không suy:
  client_id == sub
  client_id == caller Resource Server
  client_id == owner của order
```

One person can use multiple OAuth clients; one OAuth client can serve multiple users.

If an API needs to restrict which client applications are allowed to call it, it can check `client_id` **additionally** per policy. However, do not use `client_id` in place of `sub` when checking "which user owns this order".

Similarly, the token's `client_id` is different from the **credentials RS uses when calling introspection**. The RS caller credential is a separate identity/authorization on the RS–AS connection.

## 11. Scope authorities: permissions, not identity attributes

Spring Security opaque token support typically maps scopes from introspection into `GrantedAuthority` with the prefix `SCOPE_`.

AS returns:

```json
{
  "active": true,
  "sub": "orders-user-42",
  "scope": "orders:read orders:write"
}
```

Upon successful authentication, the authentication has authorities such as:

```text
SCOPE_orders:read
SCOPE_orders:write
```

Controller/service can use:

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto getOrder(String orderId) {
    // Vẫn cần kiểm owner/tenant/ACL.
    return orders.findById(orderId);
}
```

**`hasAuthority("SCOPE_orders:read")` is not the same as `hasRole("orders:read")`.** Spring has conventions for role authorities (usually `ROLE_`); use the exact authority granted by the provider/converter.

A token with broad scopes can still be rejected if the audience is wrong or the user does not own the requested object.

## 12. Authorities can have multiple sources; do not invent permissions

In addition to `SCOPE_`, an application may add authorities from verified AS policies, role mappings, or business checks.

For example:

```text
Token metadata:
  scope = orders:read
  role  = merchant

Mapped authorities:
  SCOPE_orders:read
  ROLE_MERCHANT (chỉ khi AS contract xác nhận role và mapping được duyệt)
```

**Do not generate `ROLE_ADMIN` from:**

- Query parameter `?role=admin`.
- Self-sent client header `X-Role: admin`.
- Username/email matching a hardcoded name.
- `client_id` appearing in an allowlist without sufficient policy.
- Any `active:true` response.

Custom mapping must clearly define the **trusted data source**, granted permissions, conversion rules, and scope of validity. Unit/integration tests need negative cases for wrong claim types, unknown roles, and ungranted scopes.

**Principal identifies "who"; authorities indicate "what high-level permissions are held."** Access to individual business objects still needs to be checked independently.

## 13. `getAttributes()` is not a PII store to expose in APIs

`OAuth2AuthenticatedPrincipal#getAttributes()` contains metadata returned/normalized by the introspector.

For example:

```json
{
  "sub": "orders-sub-89ac",
  "client_id": "storefront-web",
  "scope": ["orders:read"],
  "aud": ["https://api.example.com/orders"],
  "exp": 1893492900,
  "iss": "https://auth.example.com"
}
```

**Data type note:** RFC 7662 defines `scope` in the HTTP JSON response typically as a space-delimited **string**. After Spring introspection conversion, the `scope` attribute may be represented as a **collection/list**. Do not write code assuming `principal.getAttribute("scope")` is always a `String` across every Spring version/profile.

For permissions, prefer:

```java
boolean canRead = authentication.getAuthorities().stream()
    .anyMatch(authority ->
        "SCOPE_orders:read".equals(authority.getAuthority()));
```

or `hasAuthority(...)` in Spring Security configuration. If raw scope metadata is needed for a special policy, it must be normalized and validated according to the AS contract.

**Do not serialize the entire `getAttributes()` into the `/me` response**. The attribute map may contain `username`, client details, timestamps, tenant info, or confirmation metadata that should not be shared.

## 14. Getting the principal in Spring MVC with @AuthenticationPrincipal

In a Spring MVC controller, a clean approach is:

```java
package com.example.orders.web;

import java.util.Map;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class MeController {

    @GetMapping("/api/me")
    Map<String, String> me(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {

        if (principal == null) {
            throw new AccessDeniedException("Authentication required");
        }

        Object raw = principal.getAttributes().get("sub");

        if (!(raw instanceof String subject) || subject.isBlank()) {
            throw new AccessDeniedException("Subject required");
        }

        // Chỉ công bố định danh phù hợp chính sách; không trả full attributes.
        return Map.of("subject", subject);
    }
}
```

Assumptions:

- `/api/me` is protected by a Spring Security resource server chain.
- AS returns a string `sub` per contract and RS accepts this identifier for the user.
- The `subject` response here is just an example; if the subject is a sensitive internal ID, consider **not returning it directly**.
- This is a Servlet MVC example; WebFlux has different security context semantics.

`@AuthenticationPrincipal` retrieves the principal of the Authentication in context; **it does not call the introspection endpoint itself**. Authentication is created beforehand by the filter/provider.

## 15. Controllers can receive Authentication directly

If both principal and authorities are needed:

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping("/api/session-info")
public Map<String, Object> sessionInfo(Authentication authentication) {

    if (authentication == null || !authentication.isAuthenticated()) {
        throw new AccessDeniedException("Authentication required");
    }

    if (!(authentication.getPrincipal()
            instanceof OAuth2AuthenticatedPrincipal principal)) {
        throw new AccessDeniedException("Unsupported principal type");
    }

    Object subject = principal.getAttributes().get("sub");

    return Map.of(
        "subjectPresent", subject instanceof String,
        "canReadOrders", authentication.getAuthorities().stream()
            .anyMatch(a -> "SCOPE_orders:read".equals(a.getAuthority()))
    );
}
```

The example uses an `Authentication` that has passed through the resource-server chain. **`authentication.isAuthenticated()` alone is not enough to determine this is a valid user token for the use case**: Spring Security has anonymous authentication; `authenticated()`/authorities policies and principal type checks are still needed.

Avoid `return authentication;` as it may output token metadata and unintended information. Return a minimal DTO matching the API contract.

## 16. `java.security.Principal` vs `OAuth2AuthenticatedPrincipal`

A Spring MVC handler can receive:

```java
@GetMapping("/api/principal-name")
Map<String, String> principalName(java.security.Principal principal) {
    if (principal == null) {
        throw new AccessDeniedException("Authentication required");
    }
    return Map.of("name", principal.getName());
}
```

`java.security.Principal` only has a basic contract like `getName()`. It does **not** provide `getAttributes()` or `getAuthorities()` of an OAuth principal.

Comparison:

| Controller parameter | What can be read |
| --- | --- |
| `Principal principal` | Principal name |
| `Authentication authentication` | Principal, authorities, authentication state, credentials |
| `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal` | OAuth subject name, attributes, authorities of the opaque principal |
| `BearerTokenAuthentication bearer` | Token attributes and Authentication APIs if the request is of this type |

For library/framework code supporting multiple authentication types, accepting generic `Authentication` or `Principal` may be better than a hard cast. For domain logic needing specific attributes, use a dedicated adapter.

## 17. @AuthenticationPrincipal expressions and type checking

The annotation supports Spring Expression Language to extract attributes:

```java
@GetMapping("/api/subject")
Map<String, String> subject(
        @AuthenticationPrincipal(expression = "attributes['sub']")
            String subject) {

    if (subject == null || subject.isBlank()) {
        throw new AccessDeniedException("Subject required");
    }

    return Map.of("subject", subject);
}
```

This is convenient, but has tradeoffs:

- Couples controller logic directly to claim names and data types.
- Easy to return sensitive IDs without an API privacy review.
- Does not automatically check issuer, audience, tenant, or claim authenticity; that must happen beforehand/per contract.
- If the principal is the wrong type, annotation resolution may return null or throw an error depending on configuration, e.g., `errorOnInvalidType`.

`@AuthenticationPrincipal(errorOnInvalidType = true)` helps detect wrong principal types per annotation configuration. However, fail-fast type checking **does not replace** endpoint protection or domain authorization.

For larger applications, a `CurrentCaller` adapter/typed identity service is usually easier to test and maintain than scattering `"sub"` strings across controllers.

## 18. Do not equate Authentication principal with JPA User

An anti-pattern:

```java
User user = (User) authentication.getPrincipal();
```

This code often fits certain forms of Spring Security username/password login when the principal is customized, but it is **incorrect by default** for opaque tokens.

In a Resource Server:

```text
Authentication.getPrincipal()
    -> OAuth2AuthenticatedPrincipal
    -> attributes từ AS introspection

Repository/database:
    -> UserEntity / CustomerEntity / MerchantEntity
```

If the application needs a JPA user:

1. Obtain the subject/tenant confirmed by AS.
2. Map to an internal user ID via an access-controlled mapping table.
3. Load the exact entity according to tenant and business policy.
4. Do not look up a user by unverified email just because the name matches.
5. Do not treat finding a DB entity as proof that the Bearer token is valid.

**Security principal and domain entity have different lifecycles.** The principal exists per request/authentication; the domain entity can be updated, locked, moved across tenants, or deleted.

## 19. Identity adapter: turning principal into an explicit business type

A good approach is isolating claim parsing into an adapter:

```java
package com.example.orders.security;

import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.stereotype.Component;

record UserCaller(String issuer, String tenantId, String subject) {}

@Component
final class CurrentUserCaller {

    UserCaller require(Authentication authentication) {
        if (authentication == null
                || !(authentication.getPrincipal()
                    instanceof OAuth2AuthenticatedPrincipal principal)) {
            throw new AccessDeniedException("User authentication required");
        }

        String subject = requiredString(principal, "sub");
        String tenant = requiredString(principal, "tenant_id");
        String issuer = requiredString(principal, "iss");

        return new UserCaller(issuer, tenant, subject);
    }

    private static String requiredString(
            OAuth2AuthenticatedPrincipal principal, String key) {

        Object raw = principal.getAttributes().get(key);

        if (!(raw instanceof String value) || value.isBlank()) {
            throw new AccessDeniedException("Required identity attribute missing");
        }

        return value;
    }
}
```

**Important: this is an illustrative adapter**, not a complete OAuth validator:

- `tenant_id` is an **extension field agreed upon by AS/RS**, not a mandatory RFC 7662 field.
- `iss` is also optional per RFC 7662; if AS does not return `iss`, the issuer must be bound via endpoint/trust configuration and the adapter obtains the issuer from that trusted source.
- Do not let the client send `tenant_id` and populate it into the principal.
- The adapter should only run **after** successful authentication and audience/issuer policy checks.
- For machine tokens without a user-style `sub`, the method must reject on user-only endpoints; a separate adapter is needed for machine callers.

Positive trait: business code works with a validated `UserCaller`, instead of directly casting `Object`/reading `Map` everywhere.

## 20. Owner and tenant: checking permissions on a specific order

Suppose a valid token has:

```text
principal.sub       = orders-sub-7f3d
principal.tenant_id = tenant-A
authorities         = SCOPE_orders:read
audience            = Orders API
```

Client calls:

```http
GET /api/orders/999 HTTP/1.1
Authorization: Bearer <opaque-token>
```

Correct flow:

1. Authenticate the token via introspection.
2. Check Orders audience, issuer, and expiration.
3. Check `SCOPE_orders:read`.
4. Obtain `UserCaller` from the authenticated principal.
5. Query the order by ID + subject + tenant; **do not** trust a subject supplied by the request body/query.
6. Return the order if it belongs to the caller; otherwise deny.

Example SQL:

```sql
SELECT id, tenant_id, owner_subject, total_amount
FROM orders
WHERE id = :order_id
  AND tenant_id = :trusted_tenant_id
  AND owner_subject = :trusted_subject_id;
```

The values `trusted_tenant_id` and `trusted_subject_id` must be taken from the **verified identity contract**, not from `?tenant=tenant-A` or `X-User-Id` from an Internet client.

If the subject from AS is a pseudonym different from the DB ID, a clearly managed mapping is needed. Do not blindly compare a global user ID with an RS-scoped pseudonym.

## 21. Is @PreAuthorize needed?

Route and method security can be combined:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {
}
```

A service:

```java
@Service
class OrderReadService {

    @PreAuthorize(
        "hasAuthority('SCOPE_orders:read') " +
        "and @orderPermission.canRead(authentication, #orderId)"
    )
    public OrderDto read(String orderId) {
        return orderRepository.loadOrderDto(orderId);
    }
}
```

`orderPermission` is a custom application bean that checks principal/tenant/owner per contract and does not just look at token scope. This example illustrates **two layers of permission**:

- Authority `SCOPE_orders:read` permits the read action category.
- `orderPermission.canRead(...)` decides whether the specific object belongs to the caller.

Note that `#orderId` in SpEL depends on Spring/Java's parameter name discovery mechanism (compiler `-parameters` or appropriate annotation). Tests must verify that method security actually works; self-invocation inside the same bean may bypass method security proxies under default proxying.

## 22. Application principal: userless client_credentials flow

In a service-to-service API:

```text
payment-worker -> Orders API
OAuth grant = client_credentials
scope = orders:reconcile
aud = Orders API
```

Introspection may return:

```json
{
  "active": true,
  "client_id": "payment-worker",
  "scope": "orders:reconcile",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

You cannot apply the `CurrentUserCaller.require(...)` adapter if AS does not provide `sub` for this token. However, **you should not assign `sub = payment-worker` on the client side**.

Dedicated design:

- Define machine-only endpoints (e.g., `/api/internal/reconcile`).
- The AS/RS contract declares how to identify the **application caller** (client_id, authorized party, grant type if provided by the profile, or dedicated audience).
- Check `client_id` from introspection, not from a self-declared request header.
- Check the dedicated `orders:reconcile` scope and client allowlist/attestation if needed.
- Do not grant order-reading permissions by "user account owner" when there is no user identity.
- Do not lump all machine clients into the same fake subject.

**Do not write `principal.getName() == "payment-worker"` and conclude it is always a user or an AS grant type.** There must be an identity contract clearly separating user/app.

## 23. User tokens, service tokens, and delegated tokens

Three contexts that are easily confused:

| Context | What `sub` usually represents | `client_id` | What to check |
| --- | --- | --- | --- |
| User delegated access | End-user or RS-scoped subject | OAuth App | Scope, aud, user owner/tenant |
| Machine-to-machine | May be absent, or a service principal per AS profile | Service OAuth client | Client entitlement, audience, service scope |
| On-behalf-of/token exchange | User or actor/delegation per profile | Downstream client | Delegation boundaries, token exchange, correct audience |

In token exchange (RFC 8693), metadata may contain actor/delegation context per profile. **Do not assume a single `sub` is enough to describe every delegation chain.**

To reduce token substitution, downstream services should receive tokens issued for **their own audience**, rather than silently reusing an upstream token just because the principal name matches.

If RS defines `UserCaller` and `ServiceCaller` separately, authorization code is easier to read and reduces the risk of using a machine token to pass a user-only endpoint.

## 24. Why must audience, issuer, scope, and time accompany the principal?

A principal with a valid `sub` **does not prove on its own that the token was issued for the current API**.

For example, an attacker has a token:

```json
{
  "active": true,
  "sub": "orders-sub-7f3d",
  "scope": "billing:read",
  "aud": ["https://api.example.com/billing"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

If Orders RS only extracts `sub` and grants access, it could accept **a Billing token**.

An RS needs a contract:

- **Issuer:** AS belonging to Orders/tenant's trust set.
- **Audience:** token issued for Orders.
- **Scope/authority:** token has specific permission for the endpoint.
- **Expiry/not-before/revocation:** token is usable at request time per AS/policy.
- **Sender constraint:** if the token is DPoP/mTLS-bound, RS must verify the corresponding proof/certificate.
- **Business ACL:** subject/tenant has permission on the specific data.

**Do not mix principal identity checking with token validity checking.** The principal is only trustworthy after all minimum authn conditions are satisfied.

## 25. Difference between `active:true` and successful Authentication

This can be separated into layers:

```text
AS introspection active=true
    |
    v
RS verifies issuer/audience/required claim contracts
    |
    v
Authentication established with principal + authorities
    |
    v
HTTP/method authorization
    |
    v
Domain owner/tenant/ACL
    |
    v
Business resource access
```

If AS returns `active:true` but RS requires `aud` and the field is missing, **do not create a fully privileged principal by filling in the audience yourself**. A custom introspector/validator can reject before the provider returns Authentication.

If the principal is authenticated but lacks scope, authorization typically returns `403` per Bearer policy. If AS confirms the token is `active:false`, the request typically has no successful Authentication and returns `401`.

Do not use an "invalid user" exception as a substitute for an AS outage. A timeout does not prove the bearer token is inactive, yet RS must still **fail closed**.

## 26. Custom OpaqueTokenIntrospector to enforce the principal contract

An application can use a decorator to check metadata and only accept tokens intended for Orders:

```java
package com.example.orders.security;

import java.util.Collection;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersIntrospector implements OpaqueTokenIntrospector {

    private static final String AUDIENCE =
        "https://api.example.com/orders";

    private final OpaqueTokenIntrospector delegate;

    public OrdersIntrospector(OpaqueTokenIntrospector delegate) {
        this.delegate = Objects.requireNonNull(delegate);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

        Object aud = principal.getAttributes().get("aud");

        boolean allowed =
            (aud instanceof String value && AUDIENCE.equals(value)) ||
            (aud instanceof Collection<?> values && values.contains(AUDIENCE));

        if (!allowed) {
            throw new BadOpaqueTokenException("Unacceptable audience");
        }

        return principal;
    }
}
```

This decorator:

- Relies on the **delegate that performed actual introspection**.
- Checks exact audience (string or collection).
- Fails closed when `aud` is missing/wrong.
- Preserves the principal/authorities provided by AS + parser when checks pass.

**The example is not a complete production implementation.** It needs issuer, tenant, and time/sender-binding validation per contract; `sub` may be optional for machine tokens. If AS only returns audience-filtered metadata per caller without `aud`, there must be a verified alternative contract; do not unconditionally skip validation.

## 27. Customizing the principal without self-escalating privileges

Sometimes a service-friendly principal name or AS-confirmed subject pseudonym is needed.

`DefaultOAuth2AuthenticatedPrincipal` lets you construct a principal from name, attributes, and authorities:

```java
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

OAuth2AuthenticatedPrincipal original = delegate.introspect(token);

// Tên phải lấy từ dữ liệu đã được AS xác minh và mapping được phê duyệt.
Object raw = original.getAttributes().get("sub");
if (!(raw instanceof String sub) || sub.isBlank()) {
    throw new BadOpaqueTokenException("Required subject missing");
}

OAuth2AuthenticatedPrincipal mapped =
    new DefaultOAuth2AuthenticatedPrincipal(
        sub,
        original.getAttributes(),
        original.getAuthorities()
    );
```

This code aims to **preserve existing authorizations**, without inventing new authorities. It is suitable for a user-only RS requiring `sub`; do not apply it blindly to every `client_credentials` token.

Do not use:

```java
new DefaultOAuth2AuthenticatedPrincipal(
    "admin",
    original.getAttributes(),
    List.of(new SimpleGrantedAuthority("ROLE_ADMIN"))
);
```

just because the client sent `?asAdmin=true` or because the principal lacked a subject. That is an application-created **security escalation**.

A better approach when a custom domain identity is needed is keeping the standard security principal and creating a typed adapter for business logic, avoiding global mutation of the authentication object.

## 28. Retrieving the raw SecurityContext via @CurrentSecurityContext

In Spring MVC, you can use the annotation:

```java
import org.springframework.security.core.annotation.CurrentSecurityContext;
import org.springframework.security.core.context.SecurityContext;

@GetMapping("/api/context-demo")
Map<String, Object> context(
        @CurrentSecurityContext SecurityContext securityContext) {

    Authentication auth = securityContext.getAuthentication();

    if (auth == null) {
        throw new AccessDeniedException("Authentication required");
    }

    return Map.of(
        "principalNamePresent", auth.getName() != null,
        "authenticated", auth.isAuthenticated()
    );
}
```

This is a context-reading example and **you should not expose a debug endpoint `/api/context-demo` in production**. Depending on principal and policy, `auth.getName()` may be a sensitive identifier.

Compared to `@AuthenticationPrincipal`:

- `@AuthenticationPrincipal` is suitable when only the principal is needed.
- `Authentication` is suitable when authorities/authentication type are also needed.
- `@CurrentSecurityContext` is suitable when the full context is needed for a clear technical reason.

Do not return `securityContext` or `authentication` directly as JSON.

## 29. Anonymous Authentication and `isAuthenticated()`

A very common mistake:

```java
if (authentication != null && authentication.isAuthenticated()) {
    return sensitiveData;
}
```

In some Spring Security configurations, **`AnonymousAuthenticationToken`** can have `isAuthenticated() == true` according to that token type's semantics, even though the user has not actually logged in with a Bearer token.

Therefore:

- To block unauthenticated requests, use `authenticated()`/`isAuthenticated()` via **Spring's authorization DSL** instead of writing your own boolean gate.
- On endpoints reserved for opaque bearer, check the appropriate Authentication type or use a typed caller adapter integrated with the chain.
- Use `hasAuthority("SCOPE_...")` when an operation requires permissions.
- Do not treat an anonymous principal name (e.g., `anonymousUser`) as a real `sub`.
- If distinguishing between user and service callers is required, use a verified authentication policy, not just `isAuthenticated()`.

The important question is **"what type of authentication, from which source, with which permissions, for which audience?"**, not just a boolean.

## 30. Principal and HTTP 401/403 handling

| Scenario | Authentication/principal | Typical response |
| --- | --- | --- |
| No Bearer token on API requiring authenticated | No valid Bearer principal | `401` |
| Token inactive/revoked/expired | No authenticated principal created | `401 invalid_token` per handler |
| Valid token but wrong `aud` | Validator rejects Authentication | Usually `401` if token is deemed unacceptable |
| Token active, valid principal, but missing scope | Valid principal; insufficient authorization | `403 insufficient_scope` when appropriate |
| Sufficient scope but wrong owner/tenant | Valid principal; domain ACL denies | `403` or `404` per privacy policy |
| AS introspection timeout | Cannot verify a trustworthy principal | Fail closed; specific HTTP depends on error mapping |
| Wrong RS introspection credential | RS–AS error, not user token revocation | Infrastructure error, do not fail open |

Do not always return `401 invalid_token` for any system error. During an AS outage, there is no proof the token is inactive; yet you must also **not create a fake principal to proceed**.

Public error responses should not contain `sub`, raw tokens, sensitive `client_id`, full scopes, AS client secrets, or other tenant information.

## 31. SecurityContextHolder in a Servlet request

Spring Security typically uses `SecurityContextHolder` (thread-local by default in Servlet) to pass Authentication to components running during the request.

```text
Request R1:
  Bearer T1 -> AS active=true -> principal sub=A
  SecurityContext contains Authentication(A)
  Controller handles order for A
  Framework clears context after request

Request R2:
  Bearer T2 -> AS active=true -> principal sub=B
  SecurityContext contains Authentication(B)
```

Do not use:

```java
public static Authentication LAST_AUTHENTICATION;
```

or a mutable singleton variable to store the latest principal. Concurrent requests can mix identities and cause data leaks.

**SecurityContext is a request execution context, not a permanent user session.** When a Resource Server uses stateless Bearer tokens, each request must be authenticated according to the token and cache/introspection policy, rather than taking a stale principal from a global variable.

## 32. Async tasks and thread propagation

When handling `@Async`, `CompletableFuture`, executor pools, or custom threads:

- The Servlet thread's Spring Security context is **not automatically** present on every new thread.
- Context can be propagated via `DelegatingSecurityContextExecutor` or supported integration mechanisms.
- Copying the principal into async work does not automatically guarantee the token is still valid when the work executes.
- Do not capture raw `Authentication` long-term in a job queue containing credentials.
- Avoid letting thread-pool workers retain a principal from a previous request due to improper context cleanup.
- For long-running jobs, pass a **minimal business identifier** and authorize execution at runtime according to policy.

A better example for a background job:

```json
{
  "job_type": "export_orders",
  "request_id": "req-4d92",
  "tenant_ref": "tenant-A",
  "requested_by_subject_ref": "orders-sub-7f3d"
}
```

This job payload **does not contain the raw access token**. The worker must authenticate the job creation source, check permissions per trust contract, and avoid treating a subject ID in the queue as sufficient proof of authorization if the queue can be tampered with or reused.

## 33. Reactive WebFlux: principal lives in the Reactor context

Principal/authorities concepts still exist in Spring WebFlux, but you should not use thread-local `SecurityContextHolder` under Servlet assumptions.

| Concept | Servlet MVC | Reactive WebFlux |
| --- | --- | --- |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Introspector | `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| Principal access | `@AuthenticationPrincipal`, `Authentication`, `SecurityContextHolder` | `@AuthenticationPrincipal`, Reactor SecurityContext |
| Context propagation | Servlet thread / delegates | Reactor subscriber context |
| HTTP testing | `MockMvc` | `WebTestClient` |

Reactive controller example:

```java
@GetMapping("/api/me")
Mono<Map<String, String>> me(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {

    Object raw = principal == null ? null : principal.getAttributes().get("sub");

    if (!(raw instanceof String subject) || subject.isBlank()) {
        return Mono.error(new AccessDeniedException("Subject required"));
    }

    return Mono.just(Map.of("subject", subject));
}
```

The snippet assumes appropriate imports/`@RestController` and reactive security chain. It does **not** make Servlet's `BearerTokenAuthenticationFilter` run in WebFlux.

## 34. Opaque principal and BFF/session authentication

A Backend for Frontend (BFF) may:

1. Receive an OAuth authorization code and exchange tokens server-side.
2. Keep opaque access/refresh tokens in protected backend/session storage.
3. Issue the browser a separate secure session cookie.
4. Call the Resource Server on behalf of the browser, sending the access token of the appropriate grant.

In this architecture:

```text
Browser -> BFF:
  Authentication của browser có thể là session principal BFF.

BFF -> Orders RS:
  Authentication của Orders RS là opaque bearer principal
  lấy từ introspection.
```

**Do not assume the two principal objects are identical** or share a lifecycle. The BFF session principal may be `UserDetails` or a custom session principal; Orders RS still receives `OAuth2AuthenticatedPrincipal` via Bearer authentication.

If the BFF wants to pass identity downstream, it should use an **access token issued for the right audience** rather than setting a self-declared `X-User-Id` from the BFF/frontend without trust boundary protection.

## 35. Privacy: principal can create linkability across APIs

Suppose AS returns the same global `sub`:

```text
Orders RS principal: sub=global-user-42
Billing RS principal: sub=global-user-42
Health RS principal:  sub=global-user-42
```

Multiple RSs can use `sub` to link the same user's activities. If correlation is not needed, AS can use **service-specific/pairwise subject identifiers** per RFC 7662 privacy considerations:

```text
Orders RS principal: sub=orders-user-68cf
Billing RS principal: sub=billing-user-901a
Health RS principal:  sub=health-user-b2e1
```

**Pseudonymous does not mean completely anonymous.** Each RS can still link the pseudonym to its own user record; AS still knows the mapping. RBAC, retention, and purpose limitation are required.

Do not use email, phone number, or `username` as the primary principal name when unnecessary. `username` is an optional field and may be PII.

If controlled linking across RSs is needed, use an authorized mapping service instead of sharing a global `sub` just to make joining logs convenient.

## 36. Logging and tracing the Authentication principal safely

Do not use:

```java
logger.info("authentication={}", authentication);
logger.info("principal={}", authentication.getPrincipal());
logger.info("attributes={}", principal.getAttributes());
logger.info("credentials={}", authentication.getCredentials());
```

Because `Authentication` may contain token credentials, attributes may contain PII/client/scope/audience, and `toString()` is not an API designed to guarantee redaction according to security policy.

Logs should be based on **minimal-data events**:

```json
{
  "event": "api_authorization_result",
  "resource": "orders-api",
  "route": "/api/orders/{id}",
  "result": "denied",
  "reason_category": "owner_mismatch",
  "correlation_id": "req-4d92",
  "caller_kind": "end_user"
}
```

If correlating events by subject is required, use an approved subject reference/fingerprint, protected HMAC salt/key, and short retention. Do not put long-lived linkable raw `sub` into high-cardinality **metric labels**.

**Do not log raw bearer tokens, refresh tokens, Authorization headers, introspection client secrets, or full JSON introspection responses.**

## 37. Caching, revocation, and stale principals

Opaque tokens are useful because AS can return `active:false` after revocation. However, if RS caches the principal/introspection response:

```text
10:00  RS introspects T -> active=true, principal A.
10:01  AS revokes T.
10:02  RS cache still returns principal A within TTL.
10:05  Cache expires, introspection returns active=false.
```

A cached principal is a **snapshot of authentication state at a prior point in time**. Simply having an `OAuth2AuthenticatedPrincipal` object created does not mean the token remains valid forever.

Cache policy needs:

- TTL ≤ remaining access token lifetime if AS returns `exp`.
- TTL aligned with revocation SLO and privacy retention.
- Do not cache `active:true` indefinitely to survive AS outages.
- Invalidation events or purges on revocation if the architecture supports them.
- Partitioning by issuer, Resource Server, tenant, and policy version.
- Do not use the raw token as a key/log; if a lookup key is needed, use a protected HMAC fingerprint.
- Do not reuse an Orders principal for Billing if AS returns per-RS metadata.

**`SecurityContextHolder` itself is not a cross-request token cache.** If a stale principal appears, usually a custom cache, session persistence, gateway, or downstream principal propagation should be inspected.

## 38. Sender-constrained tokens: principal alone is not proof of possession

An opaque token can be **Bearer** or **sender-constrained** (DPoP/mTLS).

Example DPoP-bound introspection:

```json
{
  "active": true,
  "sub": "orders-user-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "cnf": {
    "jkt": "<public-key-thumbprint>"
  }
}
```

RS needs to:

- DPoP: verify signed proof, method/URI, `ath`, nonce/freshness, `jti`, and key thumbprint `cnf.jkt`.
- mTLS: verify trusted peer client certificate and `cnf.x5t#S256`.
- Only then use principal/authorities for business authorization.

**Having a principal with `active:true` does not mean the request proved possession of the private key.** Default `BearerTokenAuthenticationFilter` and opaque introspection do not automatically perform full DPoP/mTLS sender binding.

If a token was issued by AS as sender-constrained, do not accept it as a plain bearer token just for compatibility.

## 39. Testing principals with Spring Security Test

To quickly test controller/method security, Spring Security Test supports `opaqueToken()`:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        "orders-user-42",
        Map.of(
            "sub", "orders-user-42",
            "tenant_id", "tenant-A",
            "aud", List.of("https://api.example.com/orders")
        ),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );

mvc.perform(get("/api/orders/123")
        .with(opaqueToken().principal(principal)))
   .andExpect(status().isOk());
```

**`opaqueToken()` does not call HTTP introspection**. It constructs an Authentication for tests; it is suitable for testing authorization against a pre-built principal, **not** for proving the token is accepted by AS.

To test the real filter/provider/introspector more thoroughly:

- Send an HTTP `Authorization: Bearer test-token` via `MockMvc`.
- Mock the `OpaqueTokenIntrospector` bean, returning a controlled `OAuth2AuthenticatedPrincipal`.
- Assert `verify(introspector).introspect("test-token")`.
- Use WireMock/MockWebServer when testing RFC 7662 HTTP.
- Test AS `active:false`, wrong audience, missing `sub`, and AS errors.

## 40. Authentication principal test matrix

| Case | Input/condition | Expected result |
| --- | --- | --- |
| 1 | Opaque token `active:true`, valid `sub` | Principal has verified subject |
| 2 | `active:false` | No authenticated principal created |
| 3 | Unknown/revoked token | No API access |
| 4 | AS introspection timeout | No arbitrary principal created; fail closed |
| 5 | Wrong AS client credential | RS–AS error, do not treat user token as revoked |
| 6 | Missing `sub` on user-only endpoint | Rejected |
| 7 | Missing `sub` on machine-only endpoint, allowed by contract | Use valid service identity per policy |
| 8 | Wrong type / blank `sub` | User caller adapter rejects |
| 9 | Valid `client_id` but invalid `sub` | Do not use `client_id` as user |
| 10 | Scope is only `orders:read` | Only has corresponding read permission |
| 11 | Scope lacks `orders:write` | Write POST is rejected |
| 12 | Authorities include additional `FACTOR_BEARER` on Spring 7 | Tests do not assert exact list length across versions |
| 13 | Token has valid `sub` but Billing audience | Orders rejects |
| 14 | Token has valid `sub` but unknown issuer | Rejected |
| 15 | Token has valid scope/audience but different tenant | Rejected |
| 16 | Token has valid scope/tenant but different order owner | Rejected |
| 17 | `authentication.getPrincipal()` is an unexpected type | Do not cast unconditionally |
| 18 | `@AuthenticationPrincipal` receives valid principal | Controller receives right attributes |
| 19 | Controller returns raw `getAttributes()` | Privacy test detects leak |
| 20 | Controller returns `getCredentials()` | Security test detects token leak |
| 21 | HTTP header `X-User-Id` differs from `sub` | Do not trust client header |
| 22 | Anonymous authentication | Not treated as user Bearer principal |
| 23 | Two Servlet requests A and B | No principal leak between requests |
| 24 | Async task uses context | Propagation/clearing per policy |
| 25 | Cached principal after revocation | Does not exceed TTL/revocation SLO |
| 26 | Same token across two different RSs | Do not mix per-RS metadata |
| 27 | Pairwise `sub` of Orders/Billing | Do not require identical values |
| 28 | Machine token calls user-only endpoint | Rejected |
| 29 | User token calls machine-only endpoint | Rejected if policy requires separate client grant |
| 30 | DPoP-bound token without proof | Rejected when sender binding is required |
| 31 | mTLS-bound token with wrong cert | Rejected |
| 32 | WebFlux reactive principal | Tested via `WebTestClient`/Reactor context |
| 33 | `opaqueToken()` mock test | Only proves authorization, not introspection |
| 34 | Mock introspector + Bearer header | Verifies real filter/provider wiring |
| 35 | AS HTTP stub `active:false` | Provider does not construct a successful Authentication |
| 36 | Logs/metrics receive principal | Contains no raw token/PII beyond policy |

For cases using business data, both HTTP status **and** response content/owner must be verified. An endpoint returning `200` while retrieving another tenant's order is a bug even if the mock principal has the right `sub`.

## 41. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Cast principal to `UserDetails` in opaque RS | ClassCastException or null | Use `OAuth2AuthenticatedPrincipal`/adapter |
| Cast to `Jwt` just because of Bearer scheme | Confuses JWT and introspection | Check authentication type/verification strategy |
| Treat `getName()` as always an end-user ID | Fails with client_credentials/other AS profiles | Contract for `sub`/subject kind |
| Use `client_id` as order owner | One OAuth client represents many users | Check `sub` + tenant + ACL |
| Only check `isAuthenticated()` | Can mistake anonymous authentication | Spring authz rules, principal type, authorities |
| Treat `sub` as permitting all endpoints | IDOR/BOLA | Scope, audience, owner/tenant |
| Skip audience check because principal name matches | Token substitution | AS/RS resource binding |
| Use `hasRole("orders:read")` for scope | Wrong authority mapping | `hasAuthority("SCOPE_orders:read")` |
| Map every `active:true` to `ROLE_ADMIN` | Privilege escalation | Allowlist mapping from trusted metadata |
| Return `principal.getAttributes()` to client | Metadata privacy leakage | Minimal DTO |
| Log `authentication` or `credentials` | May leak bearer token | Structured redacted logging |
| Do not check missing `sub` on user endpoint | Orphaned data or identity mix-up | Fail closed in user adapter |
| Hardcode global subject across tenants | Cross-tenant identity confusion | Namespace issuer/tenant/RS |
| Cache principal indefinitely | Revoked token remains usable | TTL, invalidation, and contract |
| Use static/global principal | Cross-request user leak | Standard SecurityContext lifecycle |
| Pass raw Authentication in job queue | Token/PII leak and stale auth | Minimal job identity + reauthorize |
| Test only `opaqueToken()` | Skips AS introspection path | HTTP stub + Bearer filter tests |
| Treat presence of `cnf` as verified DPoP | Token replay can still occur | Verify proof/certificate properly |

## 42. Production checklist for Authentication principal

### Principal contract

- [ ] Know the exact Authentication type of the opaque Resource Server.
- [ ] `OAuth2AuthenticatedPrincipal` is created from trusted introspection.
- [ ] Distinguish user/app/delegation subjects.
- [ ] `getName()` is only used as identity when guaranteed by contract.
- [ ] `sub`/`client_id`/`tenant_id` have clear semantics.
- [ ] Do not cast by default to `UserDetails` or `Jwt`.
- [ ] Do not treat scope strings as subject identity.

### Authentication and authorization

- [ ] AS introspection uses TLS/dedicated credentials, `active` is checked.
- [ ] Issuer, audience, expiry, `nbf`, revocation follow contract.
- [ ] DPoP/mTLS sender binding is enforced if the token is bound.
- [ ] Authorities are mapped from verified scopes/permissions, no self-created admin.
- [ ] HTTP/method security checks `SCOPE_` properly.
- [ ] Service checks owner/tenant/ACL from trusted identity.
- [ ] API handles machine-only tokens with a dedicated policy.
- [ ] Missing principal/subject/required attributes fail closed.

### Runtime, privacy, and tests

- [ ] Do not return `Authentication`, raw attributes, or credentials from controllers.
- [ ] Do not log raw tokens, `Authorization`, AS credentials, or full principal.
- [ ] SecurityContext does not leak across requests/threads.
- [ ] Async jobs do not retain bearer tokens long-term.
- [ ] Introspection cache has TTL/partitioning and revocation handling.
- [ ] Have `opaqueToken()` tests for controller/method rules.
- [ ] Have raw Bearer header tests with mock introspector/AS HTTP stub.
- [ ] Have negative tests: wrong audience, wrong tenant, wrong owner, no `sub`.
- [ ] Test user vs app principals do not mix permissions.
- [ ] Test sender-constrained tokens if supported by the application.
- [ ] Check Spring Security version for authority factor/converter changes.

## 43. Self-check questions

**1. What is an Authentication principal?**  
It is the object representing the subject inside `Authentication` that has been authenticated by the system according to the trust contract.

**2. With opaque tokens in Spring Security, what is the default principal type?**  
Typically `OAuth2AuthenticatedPrincipal`, contained inside `BearerTokenAuthentication`.

**3. Is `getName()` always the user's email or ID?**  
No. It is usually based on `sub` if present; semantics depend on the AS profile and token type.

**4. Is `getCredentials()` the place to get the user ID?**  
No. That is authentication proof data, which may relate to the access token and must be protected.

**5. What is `getAuthorities()` used for?**  
It holds high-level permissions like `SCOPE_orders:read` for HTTP/method authorization checks.

**6. Are `sub` and `client_id` the same?**  
No. `sub` describes the subject; `client_id` describes the OAuth client involved in token issuance.

**7. When calling `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal`, does Spring call AS again?**  
Not because of the annotation; it only retrieves the principal from the Authentication already established in the request.

**8. When should `Authentication` be used instead of just the principal?**  
When authorities, Authentication type, or authentication state are also needed.

**9. Why can a valid principal with a Billing token not call Orders?**  
Because the audience/resource constraint must match Orders; having the same subject does not permit token substitution.

**10. Why does having scope `orders:read` still not allow reading every order?**  
Owner, tenant, and per-resource ACL must still be checked.

**11. Does a `client_credentials` token always have `sub` as a person?**  
No. It may have no `sub`, or `sub` may carry service/client semantics per AS.

**12. Should machines be forced to call user-only APIs by setting `sub = client_id`?**  
No. A dedicated service caller policy and AS-authoritative identity contract are needed.

**13. Should a controller return `principal.getAttributes()` for debugging?**  
No. Metadata can expose PII, tenant, scopes, client, and sensitive information.

**14. Can `authentication.isAuthenticated()` alone be used as the business authorization gate?**  
Unsafe. Anonymous and other Authentication types have their own semantics; security rules/authority/type/domain checks are required.

**15. Does `opaqueToken()` in MockMvc test introspection?**  
No. It injects a fake Authentication; separate Bearer HTTP + introspector/AS tests are needed.

**16. Why can a cached principal be dangerous after revocation?**  
Because it reflects stale state and may be accepted until TTL/invalidation takes effect.

**17. What is the benefit of pairwise `sub`?**  
Reduces the ability to link the same user's activity across Resource Servers.

**18. Should Spring WebFlux read the principal from a Servlet ThreadLocal?**  
No. Use the Reactor security context and appropriate reactive APIs.

**19. For a DPoP-bound token, are `active:true` and a valid principal enough?**  
Not yet. RS must verify the signed proof, `ath`, `htm`, `htu`, nonce/replay, and key binding.

**20. What is the overarching principle when using principals in applications?**  
**Only trust verified metadata; separate identity from permissions; check resource owner/tenant; never expose credentials.**

## 44. References

- [Spring Security — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `Authentication`, principal, credentials, authorities, and `SecurityContextHolder`.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OAuth2AuthenticatedPrincipal`, `BearerTokenAuthentication`, scope mapping, and principal attributes.
- [Spring Security — BearerTokenAuthentication Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/BearerTokenAuthentication.html): authentication result, verified access token credentials, and `getTokenAttributes()`.
- [Spring Security — OAuth2AuthenticatedPrincipal Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/OAuth2AuthenticatedPrincipal.html): `getName()`, `getAttributes()`, `getAttribute()`, and authorities.
- [Spring Security — Spring MVC Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/mvc.html): `@AuthenticationPrincipal`, expressions, meta-annotations, and MVC.
- [Spring Security — Servlet OAuth2 Resource Server Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): filter, Bearer resolver, and authentication flow.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, and domain authorization.
- [Spring Security — MockMvc OAuth2 Tests](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` test support and injected authentication.
- [Spring Security — Reactive OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): reactive principal and introspection.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, optional `sub`, `client_id`, `aud`, `scope`, and privacy considerations.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): OAuth roles, grant types, resource owners, and clients.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer tokens and HTTP challenge.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource audience and token substitution prevention.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): delegation, actor, and subject tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): audience/scope/credential protection.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained token proof.
- [RFC 8705 — OAuth mTLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): certificate binding.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): IDOR/BOLA when authenticating without checking owner/resource.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): preventing token and metadata exposure in logs.

> **Remember:** In a Spring Security opaque Resource Server, the default **principal** is `OAuth2AuthenticatedPrincipal` inside `BearerTokenAuthentication` created after RFC 7662 introspection. The principal answers **"which subject?"**; authorities answer **"what high-level permissions?"**; credentials are **sensitive proof that must not be disclosed**. `getName()` may be based on `sub`, but `sub` is optional and not every token represents an end-user. Controllers use `@AuthenticationPrincipal` or `Authentication` to read the verified identity; services must continue checking **issuer, audience, scope, expiration, revocation, tenant, and owner/ACL** per contract. **Do not turn `active:true` or a principal name into permission to access all resources**, do not use `client_id` in place of a user, and do not put raw Authentication/token metadata into responses/logs.

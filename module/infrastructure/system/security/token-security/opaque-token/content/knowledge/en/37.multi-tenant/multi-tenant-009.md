# Preventing Tenant Confusion

## 1. The problem: valid token, yet data belongs to another tenant

An order-management SaaS platform has two organizations:

- **Tenant A — Acme:** owns order `A-42`.
- **Tenant B — Beta:** owns order `B-81`.

User `alice` is an Acme employee who sends an opaque access token to `orders-api`:

```http
GET /api/tenants/beta/orders/B-81 HTTP/1.1
Host: orders.example.test
Authorization: Bearer otk_example_acme_user
Accept: application/json
```

The Resource Server (RS) calls the Authorization Server (AS) via **RFC 7662 token introspection**. The AS returns:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "sub": "user-42",
  "scope": "orders.read",
  "exp": 1893456000,
  "tenant_id": "acme"
}
```

This is a **valid token for orders-api**, yet the token/identity is issued under **tenant Acme**, while the URL requests **Beta's** data. If the controller only checks `active:true` and `SCOPE_orders.read` and then queries:

```sql
-- SAI: ID không đi kèm ràng buộc tenant.
SELECT * FROM orders WHERE order_id = :order_id;
```

it can return **Beta's** order to a user only authorized in **Acme**. This flaw is commonly called a **cross-tenant data leak**, **tenant confusion**, or **broken object-level authorization (BOLA/IDOR)** depending on the exploitation path.

This **"Preventing Tenant Confusion"** lesson belongs to the **Multi-tenant** chapter in module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**: covering OAuth 2.0 opaque access tokens, distinguishing them from JWTs, introspection, scopes, audience, expiration, revocation, caching, and fault tolerance to build secure systems.

> **Core message:** **A valid token does not automatically prove authorization for the tenant in the requested URL, hostname, header, or record.** The RS must determine the **trusted tenant**, check **membership/delegation/per-tenant permissions**, and constrain every data query by the **authorized tenant**.

## 2. What does "Tenant" mean in this architecture?

A **tenant** is the boundary separating data, configuration, policies, and/or access rights of a customer/organization in a multi-customer system sharing infrastructure.

In the example:

| Term | Example | Role |
| --- | --- | --- |
| Tenant | `acme`, `beta` | Partition of permissions and data |
| Issuer | `https://auth.example.test` | Authoritative AS issuing tokens |
| Subject | `user-42` | Principal identifier within the issuer namespace |
| OAuth Client | `shop-web` | Application requesting tokens |
| Resource Server | `orders-api` | API protecting resources |
| Audience | `https://orders.example.test` | Resource the token was issued for |
| Scope | `orders.read` | Operation permissions granted under the contract |
| Resource object | `order B-81` | Specific record belonging to tenant Beta |
| Tenant membership | User has permissions in Acme | User–tenant relationship and business permissions |

**Issuer is not synonymous with tenant.** One AS can issue tokens for **hundreds of tenants**. Conversely, one tenant may trust multiple issuers under federation config. Therefore you cannot infer `tenant_id = issuer`.

**Audience is also not synonymous with tenant.** `aud=orders-api` proves the token was issued for the orders API, not that the user has access to **every tenant using that API**.

**Scope is also not synonymous with tenant.** `orders.read` indicates the type of operation allowed, yet you must establish **within which tenant and on which object**.

## 3. Three boundaries that must be verified independently

A request should only be processed after passing three sets of checks:

1. **Authentication/token validity:** is the access token active, from a trusted issuer, matching this RS's audience, unexpired, and with valid sender binding (if applicable)?
2. **Tenant authorization:** does the subject/Client have permission to operate in the **target tenant**, with an active role/delegation?
3. **Object authorization:** does the queried record actually belong to the **authorized tenant**, and does the caller have permission for that specific record/operation?

```mermaid
flowchart TD
    C[Client: Bearer opaque access token] --> F[Spring Bearer token filter]
    F --> I[AS token introspection]
    I --> V{Token active, issuer, aud, exp, cnf OK?}
    V -- Không --> D[Reject unauthenticated]
    V -- Có --> T[Resolve requested tenant selector]
    T --> M{Verified tenant claim / membership / delegation OK?}
    M -- Không --> X[Reject tenant access]
    M -- Có --> O[Query with authorized tenant context]
    O --> P{Record belongs to tenant and subject has access?}
    P -- Không --> Y[Forbidden / Not found by policy]
    P -- Có --> A[Return scoped result]
```

**Passing step 1 alone is not enough.** If a tenant is placed into `WHERE tenant_id = ...` directly from an unchecked query/header, the vulnerability remains. **Tenant selector** and **authenticated/authorized tenant** must be clearly distinguished.

## 4. Does RFC 7662 define a mandatory `tenant_id` field?

**No.** RFC 7662 defines the token introspection response, in which **`active` is the required field** in a successful response. `iss`, `sub`, `aud`, `scope`, `client_id`, `exp`, etc. are optional fields under the standard, though an AS–RS contract may require them.

`tenant_id`, `org_id`, `organization`, `tenant_roles` are typically **profile extension metadata from the AS**, not a universal mandatory tenant field defined by RFC 7662.

Example introspection response for a **single-tenant-bound token**:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "exp": 1893456000,
  "tenant_id": "acme",
  "tenant_context_version": 12
}
```

Questions the contract must answer:

- Is `tenant_id` a **stable ID** or just a display name?
- Does it describe the **tenant bound to the token**, a **UI default tenant**, or the **account-issuing tenant**?
- Is one token allowed to access **one tenant** or **multiple tenants**?
- How are tenant membership changes reflected while the token remains valid?
- Does the AS filter the list of tenants an RS introspection caller is permitted to know about?
- Was this field **verified by the AS before issuance** or copied from an unchecked Client request?

**Never use a field named like `tenant_id` with unclear semantics** to drive authorization decisions. You need a versioned contract and negative tests for missing/unknown/mismatched tenants.

## 5. Common tenant sources: which ones can be trusted?

| Source | Example | Initial trust level |
| --- | --- | --- |
| URL path | `/api/tenants/acme/orders` | **Client-chosen selector**, not yet authorization |
| Subdomain | `acme.saas.example.test` | Can act as a selector via host/proxy; mapping must be validated |
| Header | `X-Tenant-ID: acme` | **Untrusted** if sent by Client |
| Request body | `{"tenant_id":"acme"}` | **Untrusted** as an authorization source |
| Cookie/localStorage | `selectedTenant=acme` | UI preference, not proof of authorization |
| AS introspection metadata | `tenant_id: acme` | Trustworthy **after passing introspection + contract** |
| Trusted membership service | `user-42 ∈ acme` | Trustworthy after service authentication, policy, and freshness checks |
| Object database row | `orders.tenant_id=acme` | Source of record tenant ownership |
| Gateway assertion | `X-Verified-Tenant` | Trustworthy **only if the gateway genuinely verified it**, stripped forged headers, and used a protected channel |

A **tenant selector is not a credential**. It can designate the data a user wants to operate on, but the RS must **verify the user/Client is authorized for that selector**.

In multi-tenant systems where a user holds memberships in multiple organizations, letting the Client actively choose a tenant **can be valid**. The bug is not accepting `tenant_id` from the path; the bug is **skipping authorization verification for the chosen tenant**.

## 6. Good pattern: token bound to a single tenant

A straightforward approach for sensitive APIs is issuing a **tenant-bound access token**:

```text
T_acme:
  iss       = https://auth.example.test
  sub       = user-42
  aud       = orders-api
  scope     = orders.read
  tenant_id = acme

T_beta:
  iss       = https://auth.example.test
  sub       = user-42
  aud       = orders-api
  scope     = orders.read
  tenant_id = beta
```

Two tokens can belong to the **same user** yet represent **two separate authorization contexts**. The RS only accepts `GET /tenants/acme/...` with a token having `tenant_id=acme`, and similarly for Beta.

Advantages:

- Tenant is bound to **token issuance/grant** per AS policy.
- Reduces risk of swapping a tenant selector mid-request.
- Easy to partition caches by token/audience/tenant.
- Scope permissions are cleanly interpreted **within the bound tenant**.
- When switching tenants in the UI, the Client can request a **right-tenant** token if allowed.

Limitations:

- The AS must verify the user actually holds membership/consent/permissions at issuance.
- A token issued before membership revocation may stay active unless state/invalidation is updated.
- Multi-tenant users may require **multiple tokens** or an explicitly designed tenant-switch flow.
- A token-bound tenant **does not replace per-order authorization checks**.

**Never read `tenant_id` from an unverified Client-asserted claim.** An opaque value does not tell the RS the tenant; rely on introspected metadata from a trusted AS.

## 7. Another pattern: multi-tenant token, tenant chosen per request

A user may belong to both Acme and Beta. The AS can issue a token with **general operational scopes**, while the RS verifies membership in the requested tenant on each call:

```text
Token:
  iss       = https://auth.example.test
  sub       = user-42
  aud       = orders-api
  scope     = orders.read
  [không có tenant_id ràng buộc một tenant]

Request:
  GET /api/tenants/beta/orders/B-81

RS:
  1) token hợp lệ?
  2) user-42 hiện là thành viên beta?
  3) user-42 có quyền orders.read trong beta?
  4) order B-81 thuộc beta và được user này đọc?
```

This is a **valid model**, though more complex than tenant-bound tokens because:

- **Memberships and roles are dynamic state**, requiring a trusted source and refresh/revocation/cache mechanisms.
- A cached token principal **must not replace** tenant-specific authorization.
- **Acme** admin permissions must never be applied to **Beta**.
- The source of the **current tenant** must be explicit in every request, job, or async context.

**Choosing between the two models must be based on your threat model, user workflows, and revocation SLO.** Do not impose a rule that "every token must always have `tenant_id`" across every architecture, but do establish **an explicit tenant authorization contract**.

## 8. Tenant-bound token vs. multi-membership token: comparison matrix

| Property | Single-tenant-bound token | Multi-tenant token via membership |
| --- | --- | --- |
| Tenant context at issuance | AS selects/verifies specific tenant | May not be bound to one tenant |
| Tenant in request | Must match the token's tenant | RS verifies membership for the selector |
| Cross-tenant confusion | Easy to block mismatch at RS | Prone to bugs if membership checks are omitted |
| Membership revocation | AS token/grant state + RS cache TTL | Membership service/policy freshness + token state |
| `orders.read` permission | Interpreted within the token's tenant | Must map permissions within each tenant |
| UI tenant switch | Can obtain a new token | Can reuse token + fresh membership check |
| Caching | Token-keyed with exact tenant context | Separate token authentication cache and tenant authorization cache |
| Service-to-service | Easy to restrict service credentials per tenant | Requires explicit workload-to-tenant permissions |

**Neither option automatically prevents IDOR** if DB queries do not bind the proper tenant or services skip object ownership checks.

## 9. Subject collision: same `sub` does not mean same person and tenant

Example of two issuers:

```text
Issuer A: https://login.acme.example.test
  sub = "user-42"

Issuer B: https://login.beta.example.test
  sub = "user-42"
```

If the RS uses `authentication.getName() == "user-42"` as a global database owner ID, principals from different issuers can suffer **identity mixing**.

An identity key may require:

```text
IdentityRef {
  trusted_issuer_id: "issuer-a"
  subject_ref: "user-42"
}

TenantAuthorizationContext {
  identity: IdentityRef
  tenant_id: "acme"
  membership_version: 21
}
```

For multi-tenant systems, DB/audit keys should reflect the **subject's namespace** and tenant scope, not just raw `sub`. However, **tenant is not always part of user identity**: one person can share the same identity across multiple tenants. **Identity and membership should be modeled separately** to avoid creating uncontrolled user identities simply because of a UI tenant switch.

**Email, username, display name, and tenant slug** are often mutable and subject to change/reuse; do not rely on them as canonical authorization keys without a managed mapping.

## 10. Issuer and audience in multi-tenancy: two independent checks

A SaaS platform may trust:

```text
Trusted AS:
  https://auth.example.test

Protected RS:
  https://orders.example.test

Tenants:
  acme, beta, gamma
```

For a token containing:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "sub": "user-42",
  "scope": "orders.read",
  "tenant_id": "acme"
}
```

The RS must verify **issuer matches a trusted AS**, **audience contains orders-api**, and **tenant context fits the request**. Valid issuer/audience **does not prove access to Beta**.

Where **each tenant has its own issuer**, an authoritative **trust registry/allowlist** and issuer→tenant(s) mapping are needed. Never construct introspection URLs from:

```text
https://{request.header["X-Issuer"]}/oauth2/introspect
```

because a Client can force the RS to **send the raw Bearer token and RS caller secret to a rogue endpoint** (SSRF/credential exfiltration).

If using **dynamic tenant resolution**, pick the AS via a **trusted routing policy** (e.g., validated ingress, authoritative tenant registry, appropriate `AuthenticationManagerResolver`), and still validate `iss`/`aud`/tenant metadata afterward.

## 11. Scopes do not carry "tenant admin" across every tenant

Scenarios:

| Token/identity | Target tenant | Scope/role | Decision |
| --- | --- | --- | --- |
| T_acme `tenant_id=acme` | acme | `orders.read` | May read permitted orders |
| T_acme `tenant_id=acme` | beta | `orders.read` | **Deny mismatch** |
| User with Acme admin role | beta | `orders.read` and Acme admin | **Does not become Beta admin** |
| User member of Acme and Beta | beta | `orders.read` + Beta membership | Allowed if policy/order permits |
| Acme batch service | beta | `orders.export` | Deny without delegated Beta grant |
| User in Beta, Acme order | beta | `orders.read` | Deny due to object tenant mismatch |

In Spring, scopes are commonly represented as `GrantedAuthority` instances prefixed with **`SCOPE_`**:

```text
scope="orders.read"
  -> GrantedAuthority("SCOPE_orders.read")
```

**`hasAuthority("SCOPE_orders.read")` only blocks calls lacking the scope**; it checks neither **tenant membership nor object ownership**. Many teams mistake `role=ADMIN` or `SCOPE_admin` for global privilege. Roles should carry an explicit **tenant or resource scope** defined in policy to prevent horizontal admin privilege escalation.

## 12. Why is `active:true` insufficient across tenant switches?

A token returned by the AS:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "tenant_id": "acme",
  "exp": 1893456000
}
```

When the Client changes the URL to:

```http
GET /api/tenants/beta/orders/B-81 HTTP/1.1
Authorization: Bearer otk_example_acme_user
```

**The AS has not changed token state at all.** `active:true` remains true, yet the **request's tenant does not match the token**. Interpreting `active` as "permitted to access any tenant" is wrong.

With multi-membership tokens, the case is subtler: `active:true` still holds, yet the user may **have already been removed from Beta**; the RS must check membership freshness.

**Claims to keep distinct:**

- The token is active **for the contract/issuer/audience**.
- The principal is authorized to **select tenant Beta**.
- The principal is authorized to **read order B-81 within Beta**.

These three facts have different data sources and lifecycles. They must be checked independently on the relevant request.

## 13. Designing TenantContext: instantiate only after verification

A common mistake is writing:

```java
// SAI: header do Client gửi được coi là tenant đã được cấp quyền.
TenantContext.setCurrentTenant(
    request.getHeader("X-Tenant-ID"));
```

Then every repository filters data via `TenantContext`. If a Client swaps `X-Tenant-ID` from `acme` to `beta`, the application queries tenant Beta.

A clean model separates two data types:

```text
RequestedTenant:
  tenantSelector = "beta"
  source = "validated-path-routing"
  authorized = false

AuthorizedTenantContext:
  tenantId = "beta"
  identity = (trustedIssuer, subjectRef)
  tokenReference = (validated token context)
  authoritySource = membership-service / AS contract
  policyVersion = "tenant-policy-v4"
  authorizedAt = trusted decision time
```

**A `RequestedTenant` must never become an `AuthorizedTenantContext` on its own.** An authorization component must confirm the subject/Client is entitled to that tenant using **trusted token metadata** or a **trusted membership service**.

Code design can restrict constructing `AuthorizedTenantContext` using constructor/package visibility or a factory invoking security policy. Even so, **the type system does not replace runtime checks**, especially when data flows through JSON, ORMs, or async queues.

**Never persist an authorized context indefinitely:** membership, token state, account suspension, and delegated roles can change.

## 14. Minimum tenant checks inside an HTTP request

For a **tenant-bound token**:

```text
Given:
  validated token tenant_id = acme
  requested tenant selector = beta

if requestedTenant != validatedTokenTenant:
    DENY

if object.tenant_id != validatedTokenTenant:
    DENY

if subject cannot operate on object:
    DENY
```

For a **multi-membership token**:

```text
Given:
  validated subject = (iss, sub)
  requested tenant = beta

membership = trustedMembershipService.lookup(iss, sub, beta)
if membership not active or required tenant role missing:
    DENY

if object.tenant_id != beta:
    DENY

if token scope does not permit operation:
    DENY
```

**Important:** `object.tenant_id` must come from a **trusted database**; never accept an object's `tenant_id` from a Client request body as proof that the object belongs to that tenant.

If there is no tenant-bound token and the membership service is unavailable, **fail closed** for operations requiring membership. Never fall back to "the previous tenant" of the same user/thread.

## 15. Spring Resource Server: configuring opaque-token authentication

Example for **Spring Boot 3.x / Spring Security 6.x Servlet MVC**:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}

app:
  security:
    expected-issuer: https://auth.example.test
    expected-audience: https://orders.example.test
    tenant-mode: token-bound
```

The `app.security.*` properties are **application-specific settings**; Spring Boot does not automatically enforce them for token validation. The system must **bind and apply them** inside an introspector/authorization policy.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurityConfig {
  @Bean
  SecurityFilterChain ordersApi(
      HttpSecurity http,
      OpaqueTokenIntrospector ordersOpaqueIntrospector)
      throws Exception {

    return http
        .securityMatcher("/api/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/tenants/*/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/tenants/*/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque ->
                opaque.introspector(ordersOpaqueIntrospector)))
        .build();
  }
}
```

### Limitations of this configuration

- `hasAuthority` **does not check tenant**; policies below handle that.
- `securityMatcher("/api/**")` governs only the matching API chain; there must be a **fallback `SecurityFilterChain`** or explicit rules for other endpoints.
- `csrf.disable()` in this example applies only because the API is **stateless using the `Authorization` header**; apps using cookies/sessions/BFF must assess CSRF separately.
- `OpaqueTokenIntrospector` must check active status and the **AS–RS contract** for issuer/audience/expiry/tenant fields; never assume Spring validates all fields per application policy by default.
- DPoP/mTLS sender-bound tokens need a **request-specific verifier**; `opaqueToken(...)` alone is insufficient.

**The `client-secret` credential is the RS→AS introspection caller secret**, not an access token or a Client/browser secret. Store it in a secret manager, use TLS, scope introspection permissions, and never commit it to source control.

## 16. Custom `OpaqueTokenIntrospector` verifying issuer, audience, and tenant claim

A **decorator** wrapping the standard introspector can enforce a **token-bound tenant contract** before creating `Authentication`. Accepting only `introspect(String rawToken)` means it cannot know the request's tenant selector on its own, so **equality checks against path/header must happen in the request authorization layer**.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class TenantBoundOpaqueIntrospector
    implements OpaqueTokenIntrospector {

  private final OpaqueTokenIntrospector delegate;
  private final String issuer;
  private final String audience;
  private final Clock clock;

  public TenantBoundOpaqueIntrospector(
      OpaqueTokenIntrospector delegate,
      String issuer,
      String audience,
      Clock clock) {
    this.delegate = delegate;
    this.issuer = issuer;
    this.audience = audience;
    this.clock = clock;
  }

  @Override
  public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
    OAuth2AuthenticatedPrincipal p = delegate.introspect(rawToken);

    Object tokenIssuer = p.getAttribute("iss");
    Object tokenAud = p.getAttribute("aud");
    Object tokenExp = p.getAttribute("exp");
    Object tokenTenant = p.getAttribute("tenant_id");

    if (!issuer.equals(tokenIssuer)
        || !audienceMatches(tokenAud, audience)
        || !notExpired(tokenExp)
        || !(tokenTenant instanceof String tenant)
        || tenant.isBlank()) {
      throw new BadOpaqueTokenException(
          "Opaque token violates tenant-bound resource policy");
    }

    // Không tự thêm scope/role hoặc thay tenant từ request header.
    return p;
  }

  private static boolean audienceMatches(Object value, String expected) {
    return (value instanceof String audience
                && expected.equals(audience))
        || (value instanceof Collection<?> values
                && values.contains(expected));
  }

  private boolean notExpired(Object value) {
    try {
      Instant expiration;
      if (value instanceof Instant instant) {
        expiration = instant;
      } else if (value instanceof Number number) {
        expiration = Instant.ofEpochSecond(number.longValue());
      } else {
        return false;
      }
      return expiration.isAfter(clock.instant());
    } catch (java.time.DateTimeException badTimestamp) {
      return false;
    }
  }
}
```

Bean configuration for **Spring Security 6.x using a compatible `NimbusOpaqueTokenIntrospector` constructor**:

```java
import java.time.Clock;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OpaqueTenantConfiguration {
  @Bean
  OpaqueTokenIntrospector ordersOpaqueIntrospector(
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
          String uri,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
          String clientId,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
          String secret,
      @Value("${app.security.expected-issuer}") String issuer,
      @Value("${app.security.expected-audience}") String audience) {

    OpaqueTokenIntrospector delegate =
        new NimbusOpaqueTokenIntrospector(uri, clientId, secret);
    return new TenantBoundOpaqueIntrospector(
        delegate, issuer, audience, Clock.systemUTC());
  }
}
```

### Things this example intentionally leaves out

1. **Does not replace AS active validation:** the delegate is responsible for verifying `active` per RFC 7662.
2. **Does not check tenant from URL** in the introspector; this layer lacks request/object context.
3. **Does not check membership version/revocation**; the AS and policy service must define them.
4. **Does not synthesize `SCOPE_orders.read`** if the token lacks the scope.
5. **Does not accept service tokens missing user `sub`** when a route requires a user; a dedicated principal-type policy is needed.
6. **Does not verify `cnf` DPoP/mTLS request proofs**; a verifier must sit at the appropriate layer.
7. **Does not handle every edge case (fractional NumericDate, `nbf`, AS client auth/TLS timeouts, caching)**; agree on an AS–RS contract and add a full production implementation.

This example assumes the AS publishes `tenant_id` in a **token-bound profile** as a stable String. If tokens belong to a **multi-membership model without `tenant_id`**, never use this decorator or invent a dummy tenant; a different policy is required.

## 17. Method security: comparing route tenant with token tenant

For a token-bound profile, checks can be placed at the service boundary using **Spring Method Security**:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {
}
```

A policy bean:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.stereotype.Component;

@Component("tenantPolicy")
class TokenBoundTenantPolicy {

  public boolean matchesTokenTenant(
      Authentication auth, String requestedTenantId) {
    if (auth == null || !auth.isAuthenticated()
        || !(auth.getPrincipal() instanceof
             OAuth2AuthenticatedPrincipal principal)) {
      return false;
    }

    Object tenantValue = principal.getAttribute("tenant_id");
    if (!(tenantValue instanceof String trustedTenant)) {
      return false;
    }

    return !trustedTenant.isBlank()
        && trustedTenant.equals(requestedTenantId);
  }
}
```

Service:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderService {

  @PreAuthorize(
      "hasAuthority('SCOPE_orders.read') " +
      "and @tenantPolicy.matchesTokenTenant(authentication, #tenantId)")
  public OrderDto readOrder(String tenantId, String orderId) {
    // Ngoài tenant match, truy vấn/phân quyền object phải scoped.
    return loadAndCheckOrderInTenant(tenantId, orderId);
  }

  private OrderDto loadAndCheckOrderInTenant(
      String tenantId, String orderId) {
    // Minh họa: repository và policy ở mục kế tiếp.
    throw new UnsupportedOperationException("Example only");
  }
}
```

`OrderDto` and the repository are application components, **not built-in Spring classes**. Method security uses proxies; **same-class self-invocation** can bypass interception. Always test across the real service boundary rather than assuming annotations fire on every call.

**A tenant match alone is insufficient if the DB query is unscoped**; an order ID could belong to another tenant or the user may not be permitted to read it.

For `#tenantId` expressions to resolve reliably, the build must retain **method parameter names** (such as Java compiler flag `-parameters`) or declare parameters via Spring Security supported annotations. Test method security through a real proxy to catch unresolved parameter expressions.

## 18. Repository: tenant predicate must be inside actual queries

Instead of:

```sql
-- SAI: có thể trả order của bất kỳ tenant.
SELECT * FROM orders WHERE order_id = :order_id;
```

constrain by tenant:

```sql
SELECT order_id, tenant_id, owner_subject_ref, amount
FROM orders
WHERE tenant_id = :authorized_tenant
  AND order_id = :order_id;
```

With Spring Data JPA:

```java
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderRepository extends JpaRepository<OrderEntity, OrderKey> {

  @Query("""
      select o from OrderEntity o
      where o.tenantId = :tenantId
        and o.orderId = :orderId
      """)
  Optional<OrderEntity> findInTenant(
      @Param("tenantId") String authorizedTenantId,
      @Param("orderId") String orderId);
}
```

**Note:** a Java parameter named `authorizedTenantId` **does not prove it was authorized**; the caller/service must pass a **tenant that passed token/membership policy**, never an unchecked header directly.

`OrderEntity` and `OrderKey` are **illustrative application JPA models**. If using a composite key matching `(tenant_id, order_id)` below, `OrderKey` must be mapped via `@EmbeddedId`/`@IdClass`, and JPQL properties must match the actual entity. Do not copy this repository verbatim if your entity has only a single `String id`.

List APIs must also filter by tenant:

```sql
SELECT order_id, amount
FROM orders
WHERE tenant_id = :authorized_tenant
ORDER BY created_at DESC
LIMIT :page_size OFFSET :offset;
```

Never filter once in the Controller and then invoke a repository helper **without a tenant predicate**. Leaks often appear through **reports/exports, admin searches, GraphQL, background jobs, file downloads, or batch endpoints**.

### Adding composite keys/unique constraints

If order IDs can collide across tenants, data can be keyed as:

```sql
CREATE TABLE orders (
  tenant_id TEXT NOT NULL,
  order_id TEXT NOT NULL,
  owner_issuer TEXT NOT NULL,
  owner_subject_ref TEXT NOT NULL,
  amount NUMERIC(18, 2) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (tenant_id, order_id)
);
```

**Include tenant in unique constraints and foreign keys as well** when appropriate to avoid cross-tenant foreign key references. For example, `order_items` should reference **`(tenant_id, order_id)`**, not `order_id` alone if IDs are only unique within one tenant.

## 19. Object-level authorization: right tenant still doesn't mean readable order

User A and User B both belong to tenant Acme. User A may only read their own orders, while User B has a support role permitted to read multiple orders.

A policy check requires:

```text
Token status: active
Scope: orders.read
Tenant: acme
Identity: (trustedIssuer, userA)
Order tenant: acme
Order owner: userB
Delegation/support role: none

=> DENY
```

Service example:

```java
public OrderDto read(
    String authorizedTenant,
    String orderId,
    TrustedIdentity identity) {

  OrderEntity order = repository
      .findInTenant(authorizedTenant, orderId)
      .orElseThrow(OrderNotFoundException::new);

  if (!orderAccessPolicy.canRead(identity, authorizedTenant, order)) {
    throw new AccessDeniedException("Order access denied");
  }
  return OrderDto.from(order);
}
```

`TrustedIdentity`, `OrderAccessPolicy`, and `OrderNotFoundException` are **illustrative application abstractions**. Implementations must derive issuer/subject/tenant from a **trusted verification path**, never deserializing `identity` from a Client-crafted JSON request.

**Distinguish:**

- **Tenant authorization:** permitted to operate in Acme?
- **Object authorization:** permitted to operate on specific order A-42?
- **Field/attribute authorization:** permitted to see which address/amount/PII fields in the response?

All three may require distinct policies. **Tenant-level role `ADMIN` does not implicitly grant access to all sensitive fields**, unless explicitly approved by rule.

## 20. PostgreSQL Row-Level Security (RLS) as an extra defense layer

For shared-database multi-tenancy, PostgreSQL **Row-Level Security** helps contain queries accidentally omitting `tenant_id`:

```sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_isolation ON orders
  USING (
    tenant_id = current_setting('app.tenant_id', true)
  )
  WITH CHECK (
    tenant_id = current_setting('app.tenant_id', true)
  );
```

Before querying, the application can set the **trusted tenant context inside the transaction**:

```sql
BEGIN;

-- Giá trị tenant này chỉ được phép đến từ authorization policy đã qua kiểm.
SELECT set_config('app.tenant_id', :authorized_tenant_id, true);

SELECT * FROM orders WHERE order_id = :order_id;

COMMIT;
```

**Critical production notes:**

1. Use **`SET LOCAL` / `set_config(..., true)` inside a transaction** to avoid leaking tenant context across a reused database connection pool.
2. The tenant value must pass **token/membership authorization first**; RLS does not prove who is allowed to set `app.tenant_id`.
3. **The application DB role must not be superuser or have `BYPASSRLS`**; table owners/special roles behave differently, so configure and test `FORCE ROW LEVEL SECURITY` properly.
4. **Connection pool/transaction boundaries** must ensure the setting runs on the **exact connection** executing the query.
5. If using async jobs/read replicas/schema-per-tenant, design RLS accordingly rather than assuming one policy fits every datastore.
6. For UUID `tenant_id`, cast/parse strictly or store canonical text matching the schema; never concatenate SQL strings from headers.
7. RLS is **defense in depth** only; services must still enforce **scope/role/object permissions**.

A misconfigured RLS policy or a DB role with bypass privileges creates a false sense of security. Integration tests must execute under the **exact application DB role and connection pool**, not a superuser account.

## 21. Introspection caching: never key by `sub` or `tenant_id` alone

Suppose `user-42` has two tokens:

```text
T_acme:
  sub=user-42, tenant_id=acme, scope=orders.read

T_beta:
  sub=user-42, tenant_id=beta, scope=orders.write
```

If the RS caches `OAuth2AuthenticatedPrincipal` keyed by `sub="user-42"`, a cache hit can **return Acme token metadata for a Beta request** or mix read/write scopes.

**Caches must be keyed by token and trust context**, not by user:

```text
cacheKey = (
  trustedIssuerPartition,
  resourceServerId,
  introspectionCallerProfile,
  policyEpoch,
  HMAC(K_RS_cache, domain || context || rawToken)
)
```

For token-bound tenants, cached values must retain the **AS-verified `tenant_id`**. The cache key may additionally include a **trusted tenant partition** if introspection/authorization is routed per tenant, but **must never use an unverified tenant selector to reuse wrong permissions**.

**Token verification caching differs from tenant membership caching**:

| Cache | Appropriate key | Freshness |
| --- | --- | --- |
| Introspection/token authentication | Token fingerprint + issuer/RS/policy context | `exp`, AS revoke budget |
| Tenant membership | Trusted issuer+subject+tenant+role/policy version | Membership changes/revocations |
| Object permission | Trusted identity+tenant+object+action+policy epoch | Object ACL/ownership changes |

If a user is removed from Beta, an active token must **not be allowed to read Beta data**; membership caches need an independent TTL/invalidation policy, never using a positive token cache to bypass business policy.

## 22. Expiration, revocation, and tenant membership changes

Tenant confusion happens not only when Clients tamper with headers, but also when **permissions change while a token remains active**.

```mermaid
sequenceDiagram
    autonumber
    participant U as User/Client
    participant R as orders-api
    participant A as Authorization Server
    participant M as Membership service
    U->>R: Token T, requestedTenant=beta
    R->>A: Introspect T
    A-->>R: active=true, sub=user-42, scope=orders.read
    R->>M: Membership(user-42, beta)?
    M-->>R: active=true, role=reader
    R-->>U: Allowed after object authorization
    Note over M: Admin revokes user-42 membership in beta
    U->>R: Same token T, requestedTenant=beta
    R->>M: Membership(user-42, beta)?
    M-->>R: active=false
    R-->>U: Denied despite token active=true
```

For **tenant-bound tokens**, the AS can:

- Revoke tokens/grants bound to Beta when membership is revoked.
- Bump a **tenant/security epoch** causing introspection to return inactive.
- Use short token TTLs and online RS membership checks for sensitive actions.

For **multi-membership tokens**, the RS generally needs an independent **membership freshness policy**.

**Never assume RFC 7009 automatically revokes every access token when a user is removed from a tenant.** That is an **AS/application security policy** you must design and test. When positive caches are enabled, define a **measurable staleness budget**.

## 23. Tenant-switch scenario: what should the Client do?

A user belongs to both Acme and Beta, and the UI provides a tenant dropdown.

### Tenant-bound token pattern

```text
Step 1: Client đang dùng T_acme.
Step 2: User chọn Beta.
Step 3: Client thực hiện authorization/token flow được AS cho phép
        để có access token ràng buộc Beta.
Step 4: Client gọi /api/tenants/beta/... bằng T_beta.
Step 5: RS kiểm AS metadata tenant_id=beta,
        rồi kiểm order tenant/ownership.
```

Never just swap:

```http
X-Tenant-ID: beta
Authorization: Bearer T_acme
```

and let it through. The Client may send selector Beta, yet the **RS must detect the token is still bound to Acme**.

### Multi-membership token pattern

```text
Step 1: Client giữ T_multi.
Step 2: User chọn Beta.
Step 3: Client gửi requestedTenant=beta.
Step 4: RS kiểm membership/roles của (iss, sub) trong Beta.
Step 5: RS tạo AuthorizedTenantContext cho request này.
Step 6: Repo query tenant=beta và business object authorization.
```

**Never make a "sticky tenant" via global static/`ThreadLocal` state kept across requests.** On every request, construct or verify the right tenant context with appropriate policy freshness.

## 24. HTTP host, subdomain, and reverse proxies: avoiding tenant spoofing

Some SaaS apps use:

```text
acme.orders.example.test
beta.orders.example.test
```

Subdomains can be a **valid tenant selector**. However:

- HTTP `Host`/`Forwarded`/`X-Forwarded-Host` can be manipulated by the Client if received directly by the proxy/backend.
- The gateway must **accept only registered hostnames**, enforcing proper TLS/SNI/certificates.
- Proxy-forwarded headers must traverse a **trusted internal channel**, with the proxy **stripping/overwriting** client-supplied ones.
- The backend must never accept arbitrary wildcard subdomains as valid tenants.
- Host-derived tenant selectors must still be **verified against the token's tenant or membership**.

```mermaid
flowchart LR
    C[Internet Client] --> G[Trusted Gateway]
    G -->|Strip forged forwarding headers| H[Validated tenant host mapping]
    H --> R[Resource Server]
    R --> A[Opaque token validation]
    A --> P[Tenant membership or token-bound match]
    P --> D[Scoped database access]
```

If the gateway already verified the tenant and passes it in a **signed/trusted assertion**, the backend must still verify the **assertion binds to the request, lifetime, audience, and scope**. A header named `X-Verified-Tenant` **is not trustworthy simply because it says Verified**.

## 25. Tenant in the request body and mass assignment

Example Client creating an order:

```http
POST /api/tenants/acme/orders HTTP/1.1
Authorization: Bearer otk_example_acme_user
Content-Type: application/json

{
  "productId": "sku-27",
  "quantity": 2,
  "tenantId": "beta",
  "ownerSubject": "some-other-user"
}
```

If the server binds the JSON body directly onto an ORM entity and saves it, a user can **force `tenantId=beta`** even when the URL/token is Acme.

Better:

```java
// DTO chỉ chứa fields Client được phép quyết định.
record CreateOrderRequest(
    String productId, int quantity) {}

OrderEntity createOrder(
    AuthorizedTenantContext tenant,
    TrustedIdentity identity,
    CreateOrderRequest request) {

  OrderEntity order = new OrderEntity();
  order.setTenantId(tenant.tenantId());
  order.setOwnerIssuer(identity.issuer());
  order.setOwnerSubjectRef(identity.subject());
  order.setProductId(request.productId());
  order.setQuantity(request.quantity());
  return repository.save(order);
}
```

`AuthorizedTenantContext` and `TrustedIdentity` are **illustrative application types**. Their values are safe only when constructed **after authentication/tenant authorization**, not deserialized directly from the Client.

**Never mass-assign `tenantId`, `role`, `isAdmin`, `ownerSubject`, `grantId`, or `scope` from request bodies.** Those fields belong to server-side trusted contexts or specially authorized workflows.

## 26. GraphQL, search, export, and batch endpoints: surfaces where tenant filters are easily dropped

Even when core REST endpoints check `tenant_id`, systems often expose:

- **GraphQL resolvers** for nested object relationships.
- **Search services** on Elasticsearch/OpenSearch.
- **CSV/PDF exports** and reports.
- **Batch reads/writes** accepting lists of order IDs.
- **WebSocket subscriptions** and server-sent events.
- **File/object storage** download links.
- **Admin APIs**, customer support, and analytics.

An unsafe search query:

```json
{
  "query": {
    "match": {
      "customerName": "Alice"
    }
  }
}
```

If the index holds data across all tenants, you must attach the **authorized tenant filter**:

```json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "acme" } },
        { "match": { "customerName": "Alice" } }
      ]
    }
  }
}
```

`tenantId=acme` in the example **must come from `AuthorizedTenantContext`**, not Client-sent JSON. If search supports cross-tenant admin, that must be a **separate profile/permission** with explicit purpose, auditing, and disclosure controls.

In batch APIs, **never check the tenant of only the first item**:

```text
Request orderIds = [A-42, A-43, B-81]
Authorized tenant = acme

Sai: kiểm A-42 thuộc acme, rồi load cả 3 IDs.
Đúng: query tất cả IDs trong tenant acme,
      hoặc từ chối toàn request nếu bất kỳ ID ngoài phạm vi.
```

Whether to return partial results or reject the whole batch must be documented, avoiding leaking **the existence of IDs in other tenants**.

## 27. Business data caches: avoid cache keys lacking tenant

A common bug:

```java
// SAI: order IDs có thể lặp giữa tenants.
@Cacheable(value = "orders", key = "#orderId")
public OrderDto getOrder(String tenantId, String orderId) { ... }
```

The cache key must include the **authorized tenant**, not `orderId` alone:

```java
// Chỉ an toàn nếu tenantId đã được xác thực/ủy quyền
// TRƯỚC khi method chạy.
@Cacheable(value = "orders", key = "#tenantId + ':' + #orderId")
public OrderDto getOrder(String tenantId, String orderId) { ... }
```

Even so, **putting tenant in the cache key is not enough** if the method takes `tenantId` straight from the Client without validation. An Acme user could send `tenantId=beta` and read a cached Beta order.

To prevent bugs:

1. Resolve **trusted identity + authorized tenant** before cache/business lookups.
2. Include **tenant, object type, object ID, and policy/data version when needed** in the cache key.
3. Values must not contain raw opaque tokens or unnecessary PII.
4. Invalidate when records/ownership/permissions change.
5. Protect tenant cache ACLs/namespaces; shared Redis write access can lead to cache poisoning.
6. Never return cached objects from another tenant merely because subject IDs collide.

**Introspection caches** and **business object caches** serve two separate purposes with separate TTLs. Never treat a cached `active:true` principal as a ticket to fetch arbitrary business keys.

## 28. Async jobs, message queues, and scheduled tasks: tenant context must propagate safely

A report-export API might execute:

```text
Client request
  -> orders-api authenticated as user-42, tenant=acme
  -> enqueue export job
  -> background worker
  -> query reports database
  -> write CSV to object storage
```

If the job only stores:

```json
{
  "exportId": "exp-812",
  "requestedBy": "user-42"
}
```

the worker lacks **issuer, tenant, authorization context, and request intent**. If the worker falls back to a pod's "default tenant" or a static variable from a previous job, it can export **Beta** data into **Acme's** file.

An internal message needs **trusted provenance** and full context:

```json
{
  "jobType": "EXPORT_ORDERS",
  "jobId": "exp-812",
  "tenantId": "acme",
  "requester": {
    "issuerRef": "primary-as",
    "subjectRef": "user-42"
  },
  "requestedAction": "orders.export",
  "policyVersion": "orders-v4",
  "requestedAt": "2027-01-01T10:00:00Z"
}
```

**Structured message payloads are not inherently trustworthy.** Queue producers must be authenticated/authorized, queues need ACLs/integrity, and workers must check job authorization at **execution time** or hold a **short-lived delegated capability issued by a trusted system**.

Principles:

- Never enqueue **raw access/refresh tokens** into queues or DLQs for workers to reuse indefinitely.
- Never read HTTP thread `SecurityContextHolder` from another worker.
- If enqueuing relies on checked membership, define **whether revocation before execution blocks the job**.
- Object storage keys/paths must have **tenant partitions**, access policies, and appropriate signed URL TTLs.
- Audit logs record **tenant+issuer+subject+action**, minimize PII, and follow retention policies.

If a job needs its own privileges, use a **dedicated workload identity/token with exact audience and tenant**, rather than impersonating a user by copying `sub` into a header.

## 29. Spring SecurityContext, `ThreadLocal`, and reactive contexts

In the Servlet stack, Spring Security stores `Authentication` in `SecurityContext` during request handling. Some applications also place `CurrentTenant` in a `ThreadLocal`.

Anti-pattern:

```java
// SAI: không clear, có thể rò tenant sang request khác
static final ThreadLocal<String> CURRENT_TENANT = new ThreadLocal<>();

void handleRequest(String fromHeader) {
  CURRENT_TENANT.set(fromHeader);
  // ...
}
```

If a thread-local is genuinely necessary, you must:

1. Build the tenant from **validated/authorized context**, never from raw headers.
2. Set it **after authentication/tenant authorization**, not before.
3. Always **clear in `finally`**, even on exceptions.
4. Never assume automatic propagation across `@Async`, executors, or Kafka consumers.
5. Test **concurrent requests, thread reuse, and nested calls** to prevent leaks.
6. Never hold `Authentication` or tenant context longer than necessary.

In WebFlux, the reactive security context uses **Reactor Context**; arbitrary Servlet `ThreadLocal` variables do not preserve the right tenant under async/non-blocking scheduling. Use **proper context propagation** and test reactive flows.

**Whichever mechanism you choose, the database layer should still receive/read the authorized tenant explicitly**, avoiding sole reliance on implicit mutable global state.

## 30. Cross-tenant support and delegation need dedicated profiles

An internal support agent may need to view Beta data to resolve an incident. This is **valid business-driven cross-tenant access**, yet must not be implemented as:

```text
if role == "SUPPORT":
    ignoreTenantCheck = true
```

A stronger authorization contract:

```text
Actor: support-agent-17
Target tenant: beta
Purpose: support-ticket-934
Approved scope: orders.read
Approval/expires: short-lived
Audit: actor + subject/tenant + reason + records accessed
```

For delegated actions, distinguish:

- **Actor**: which person/application executes the action.
- **Subject**: on whose behalf, if delegation is used.
- **Target tenant**: which organization is being accessed.
- **Allowed resources/actions**: what data can be read/modified/exported.
- **Time/purpose/approval**: conditions under which the grant holds.

Mechanisms like **OAuth Token Exchange (RFC 8693)** can be used when supported by the AS/profile to issue tokens with matching audience and delegation context. However, **that is not an automatic capability of opaque tokens or Spring**; actor authorization/tenant policy and concrete AS implementation are required.

Never trust a Client-sent header:

```http
X-Acting-As-User: beta-admin
X-Tenant-ID: beta
```

to grant support permissions. Any gateway assertion must be authenticated/signed or protected by a trusted channel, carrying proper **audience/expiry/issuer, anti-replay, and scope**.

## 31. Service-to-service tokens and tenant partitioning

A batch worker calls the orders API using the **client credentials grant**:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "orders-nightly-exporter",
  "aud": ["https://orders.example.test"],
  "scope": "orders.export",
  "exp": 1893456000,
  "tenant_id": "acme"
}
```

A service token does not necessarily have a user `sub` the way a user-bound grant does. Never write:

```java
// SAI: giả định mọi token có user subject.
String userId = authentication.getName();
return repository.findOrdersByOwner(userId);
```

Service principal design should incorporate:

- **`client_id` or workload identity** from verified AS introspection.
- Appropriate **audience, scope, tenant allowlist, and purpose**.
- If a job is granted for **Acme**, its token must not export **Beta**.
- **Least privilege**: services use `orders.export` only within granted tenants, never defaulting to global admin.
- Policy-driven **revocation/rotation** of workload credentials and access tokens.
- Service-to-service permissions never erase object/tenant isolation.

**`client_id` is the OAuth Client identity, not proof of membership in any tenant.** If the AS issues non-tenant-bound tokens, the RS must check **service-to-tenant entitlements** from an authoritative source.

## 32. Multiple Authorization Servers / tenant federation: avoiding issuer confusion

A SaaS platform accepts tokens from two issuers:

```text
Acme SSO:  https://login.acme.example.test
Beta SSO:  https://login.beta.example.test
RS:        https://orders.example.test
```

With opaque tokens, the RS cannot trust that a token string "starting with `acme_`" belongs to Acme if the prefix is merely Client-generated. **Never use Client-supplied issuer URLs to call introspection freely.**

Proper designs:

1. **Trusted tenant/issuer registry**: tenants onboarded through an authenticated administrative process.
2. **`AuthenticationManagerResolver`/request-aware routing** when gateway/host is validated, yet the selector still does not grant authorization by itself.
3. **Internal AS broker** with clear token lookup/trust mappings, never sending raw tokens to untrusted endpoints.
4. **Per-issuer introspector credentials**, TLS/hostname verification, and caller disclosure policies.
5. After introspection, RS verifies `iss`, `aud`, and **issuer↔tenant mapping** against the registry.
6. Never merge `sub` across issuer A and issuer B, even if email/username match.

A **confused deputy risk**: a Client requests tenant Acme while presenting a token issued by Beta's issuer; if the RS checks only `scope=orders.read` while skipping issuer↔tenant binding, Beta credentials could read Acme data.

**Do not treat `iss` being optional in RFC 7662 as an excuse to skip issuer policies** when a multi-issuer architecture needs them. The AS–RS contract must provide reliable issuer evidence; otherwise reject cases where trust is undetermined.

## 33. DPoP and mTLS sender-constraining do not replace tenant authorization

A token can be bound to its sender:

- **DPoP (RFC 9449)** binds the token to public-key thumbprint `cnf.jkt`; RS verifies the DPoP proof signature, `ath`, `htm`, `htu`, `iat`, `jti`, and nonce when applicable.
- **mTLS certificate-bound (RFC 8705)** binds the token to client certificate thumbprint `cnf["x5t#S256"]`; RS checks the authenticated peer certificate on the Client→RS channel.

These mechanisms mitigate **replay of stolen tokens by a party lacking the key/certificate**, yet a request can still happen:

```text
Token:
  active = true
  tenant_id = acme
  cnf.jkt = K

Request:
  valid DPoP proof signed by K
  GET /api/tenants/beta/orders/B-81

Result:
  DENY — sender hợp lệ nhưng tenant không được cấp quyền
```

**Proof-of-possession is not synonymous with proof-of-tenant-membership.** Someone controlling a legitimate Client, a UI bug, or API automation can still attempt cross-tenant reads. The RS needs **both sender proof and tenant/object authorization**.

An `OpaqueTokenIntrospector` with only `introspect(String token)` lacks the HTTP method/URL/DPoP proof/peer cert required for full sender validation. Place it in the **request/TLS authentication layer**, and never downgrade to bearer-only when introspection omits `cnf`.

## 34. HTTP responses and protecting tenant existence

Error classification:

| Scenario | Logical state | Typical appropriate HTTP status |
| --- | --- | --- |
| No bearer token | Unauthenticated | 401 |
| Invalid/inactive/expired token | Authentication failed | 401 |
| Active token, wrong audience/issuer | Token invalid for RS | 401 per authentication policy |
| Active token, `tenant_id=acme`, Beta request | Unauthorized for tenant | 403 or 404 per concealment policy |
| Active token, insufficient scope | Authenticated, lacks operational scope | 403 |
| Right tenant, order belongs to someone else | Blocked by object authorization | 403/404 per policy |
| Nonexistent tenant | Do not disclose, or per contract | Usually 404 |
| Introspection AS timeout | Unable to verify token | Fail closed; 503 if handler classifies it |
| Membership service unavailable | Unable to verify tenant authorization | Fail closed; 503 per contract if appropriate |

**There is no single mandatory HTTP status across all multi-tenant designs.** Choosing 403 vs. 404 requires balancing **disclosure of tenant/object existence**, API semantics, and UX. Either way, return no data.

Example minimal denial response:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://docs.example.test/problems/resource-not-available",
  "title": "Resource not available",
  "status": 404,
  "requestId": "req-91f3"
}
```

**Never return** content like "Acme user is not allowed to view invoice B-81 belonging to Beta, owned by bob@beta.example" if that leaks another tenant's data.

**Spring does not automatically classify AS timeouts as 503 across every version**, requiring custom error handling and integration tests. Never collapse every outage into `401 invalid_token`, which misleads Clients into refreshing/logging out unnecessarily.

## 35. Observability: logging tenants safely without creating new leaks

Multi-tenant audits need enough detail to spot cross-tenant access:

```json
{
  "event_id": "evt-8cf1",
  "request_id": "req-91f3",
  "actor_ref": "pseudonym-17",
  "issuer_ref": "as-primary",
  "resource_server": "orders-api",
  "requested_tenant_ref": "beta",
  "authorized_tenant_ref": "acme",
  "action": "orders.read",
  "decision": "DENY",
  "reason_code": "TENANT_MISMATCH",
  "policy_version": "tenant-policy-v4"
}
```

This is an **illustrative internal audit schema**, not an RFC. Only record both requested and authorized tenants when backed by **investigation needs, log access control, and retention** policies; in multi-customer environments, tenant IDs themselves can be sensitive data.

Never log:

- Raw access/refresh tokens, DPoP proofs, or RS introspection secrets.
- Emails, phone numbers, or full user profiles unnecessarily.
- Object payloads or sensitive queries from another tenant.
- Raw token hashes/HMAC fingerprints as high-cardinality **metric labels**.
- Internal hostnames/AS caller Basic headers in error responses.

Useful low-cardinality metrics:

| Illustrative metric name | Purpose |
| --- | --- |
| `tenant_authorization_denied_total` | Count tenant mismatches and membership denials |
| `cross_tenant_object_denied_total` | Count object ownership/tenant mismatches |
| `membership_validation_latency_ms` | Monitor membership service |
| `introspection_wrong_audience_total` | Detect cross-resource token misuse |
| `introspection_dependency_failures_total` | Isolate AS outages from inactive tokens |
| `membership_cache_hit_ratio` | Freshness/performance tradeoff |
| `tenant_context_missing_total` | Missing context bugs in async/jobs/requests |
| `rls_policy_denied_total` | Defense-in-depth database denials when instrumented |

**Never use `sub` or dynamic tenant IDs wholesale as Prometheus/Micrometer labels**; that risks cardinality explosion and tracking privacy issues. Dashboards can use **tenant tier/plan/region** instead of raw individual/organization IDs.

## 36. Case study: a cross-tenant data export bug in SaaS orders

Assumed system:

- **AS:** `https://auth.example.test` issues opaque access tokens, verifying user/membership at issuance per profile.
- **RS:** `orders-api` written in Spring Boot 3.x / Spring Security 6.x.
- **Tenants:** `acme`, `beta`, `gamma`.
- **User:** `user-42` has `orders.read` in Acme, does not belong to Beta.
- **Database:** a PostgreSQL cluster with `orders` table containing `tenant_id`.
- **Cache:** Caffeine for introspection, Redis for business objects.
- **Worker:** CSV export service consuming from a queue.

### 36.1. Initial state — one endpoint right, one endpoint wrong

`GET /api/tenants/acme/orders/A-42` runs:

```java
OrderDto read(String requestedTenant, String orderId, Authentication auth) {
  if (!tenantPolicy.matchesTokenTenant(auth, requestedTenant)) {
    throw new AccessDeniedException("Tenant denied");
  }
  return repo.findInTenant(requestedTenant, orderId)
      .map(OrderDto::from)
      .orElseThrow(OrderNotFoundException::new);
}
```

Meanwhile the export endpoint runs:

```java
// SAI: tưởng scope đủ và truyền trực tiếp tenant từ request body.
ExportJob createExport(ExportRequest input, Authentication auth) {
  requireScope(auth, "SCOPE_orders.read");
  queue.publish(new ExportJob(input.tenantId(), input.orderIds()));
  return jobCreated();
}
```

**Bug:** The Acme Client sends `{"tenantId":"beta"}`. The worker reads **Beta orders** because it trusted the tenant in the body. Checking `orders.read` fails to catch it because scopes carry no tenant-specific authorization in this implementation.

### 36.2. Remediation — tenant context must result from policy

```mermaid
sequenceDiagram
    autonumber
    participant U as Acme Client
    participant R as orders-api
    participant A as AS introspection
    participant P as Tenant policy
    participant Q as Authenticated job queue
    participant W as Export worker
    participant D as Tenant-scoped database
    U->>R: POST /api/tenants/beta/exports + T_acme
    R->>A: Introspect T_acme
    A-->>R: active=true, aud=orders, tenant_id=acme
    R->>P: Compare requested beta with trusted acme
    P-->>R: DENY
    R-->>U: Forbidden or Not Found
    Note over Q,W: Không tạo job Beta
    U->>R: POST /api/tenants/acme/exports + T_acme
    R->>P: Validate Acme scope/tenant/export permission
    P-->>R: Authorized context Acme
    R->>Q: Signed/trusted job with tenant=acme
    Q->>W: Job for Acme
    W->>P: Recheck job entitlement / trusted capability
    P-->>W: Allowed under current policy
    W->>D: Query WHERE tenant_id=acme
    D-->>W: Acme records only
```

**Important detail:** `orders.read` may be insufficient for **bulk export**. If export is a separate operation, require `orders.export` or an equivalent policy/approval; never inflate scopes in middleware just because a feature needs access.

### 36.3. Defense across multiple layers to prevent recurring bugs

| Layer | Change |
| --- | --- |
| AS | Contracted token-bound `tenant_id`; clear revocation/membership linkage |
| Spring introspector | Check `active, iss, aud, exp, tenant_id` per profile |
| Authorization | Compare token tenant with selector/path and operation-specific scope |
| Controller DTO | Never accept tenant/owner/role from body for mass assignment |
| Domain service | Build `AuthorizedTenantContext` from policy, never from Client |
| Repository | Mandatory `tenant_id` predicate and object ownership check |
| PostgreSQL RLS | Additional defense under a non-bypass DB role |
| Queue/worker | Trusted tenant/job origin, recheck permissions or short-lived capability |
| Redis | Cache keys include authorized tenant, object ID, and policy context |
| Logs | Alert on tenant mismatch; never leak bearer tokens/PII |
| QA | Negative tests across REST/export/worker/DB |

### 36.4. Two events that must be distinguished

A user **losing Acme membership** and **access token `T_acme` being revoked** do not necessarily happen simultaneously. Blocking only revoked tokens without updating membership policy can leave unauthorized permissions active.

Conversely, if the token is revoked while membership remains active, **membership must never bypass authentication**.

**Lesson:** The security boundary must span **token → tenant context → query/cache/queue → result**, not merely an `if` statement in the buggy Controller.

## 37. Testing matrix: tenant confusion, opaque tokens, and distributed state

| ID | Scenario | Outcome that must be proven |
| --- | --- | --- |
| MT01 | Acme token active, Acme request | Processed when scope and object policies pass |
| MT02 | Acme token active, Beta request | **Deny tenant mismatch** |
| MT03 | Header `X-Tenant-ID: beta` with Acme token | Header does not escalate permissions |
| MT04 | Body `tenantId=beta` on Acme POST | No mass assignment of Beta |
| MT05 | URL path Acme, Host Beta | Clear mismatch rule and fail closed |
| MT06 | Client-forged `X-Forwarded-Host` | Gateway strips/overwrites; tenant trust unchanged |
| MT07 | Active token, wrong issuer | Reject |
| MT08 | Active token, wrong audience | Reject before business layer |
| MT09 | `scope=orders.write` on GET requiring `orders.read` | Deny unless contract defines write implies read |
| MT10 | Token missing `tenant_id` under token-bound contract | Reject; never fall back to a default tenant |
| MT11 | `tenant_id` is array/number violating schema | Reject per contract |
| MT12 | AS returns `active:false` | No principal created |
| MT13 | AS timeout or introspection 5xx | Fail closed, classified as outage |
| MT14 | RS client credential rejected by AS | Not treated as user token revoked |
| MT15 | Token past `exp` | Rejected; cache does not extend lifetime |
| MT16 | Token before `nbf`, if profile applies | Not used prematurely |
| MT17 | User in Acme and Beta, Acme token-bound | Cannot automatically access Beta |
| MT18 | Multi-membership token, user holds Beta membership | Only permitted with right Beta role |
| MT19 | Multi-membership token, user not in Beta | Deny despite active token |
| MT20 | User removed from Beta after token issuance | Membership freshness/invalidation blocks within SLO |
| MT21 | Acme ADMIN role, Beta VIEWER role | Does not elevate to admin in Beta |
| MT22 | Same `sub` across issuers A/B | Identities separated by issuer |
| MT23 | Same user, two tokens with different tenant/scope | Introspection cached per token, not `sub` |
| MT24 | Tenant membership cache expired, service outage | Fail closed; never reuse stale allow arbitrarily |
| MT25 | Redis holds colliding `orderId=A-42` across tenants | Cache keys partitioned by tenant and access policy |
| MT26 | Repo calls `findById` without tenant predicate | Caught by test or blocked by RLS |
| MT27 | JDBC connection pool reuses connection | Tenant RLS context does not leak across requests |
| MT28 | DB role has `BYPASSRLS` | Test catches ineffective defense-in-depth |
| MT29 | Foreign key join across tenants | DB schema/RLS/joins block cross-tenant joins |
| MT30 | Batch order IDs mixing Acme and Beta | Never returns Beta data/leaks existence |
| MT31 | Search index spans multiple tenants | Filtered by authorized tenant, not raw request |
| MT32 | GraphQL nested resolver | Applies tenant/permissions to nested objects |
| MT33 | Export job accepts tenant from body | Reject or replace with authorized context |
| MT34 | Queue payload tenant forged by unauthorized producer | Blocked by ACL/integrity/worker validation |
| MT35 | Job runs after membership revoked | Recheck or appropriate execution-time capability policy |
| MT36 | Unapproved cross-tenant support actor | Denied |
| MT37 | Time/tenant-bounded approved support actor | Only accesses approved resources with audit |
| MT38 | Acme service token calls Beta | Blocked for lacking workload-to-tenant entitlement |
| MT39 | DPoP-bound token with valid proof, wrong tenant | Deny tenant |
| MT40 | DPoP token missing proof, right tenant | Deny sender binding |
| MT41 | mTLS-bound token with mismatched peer cert | Deny despite right tenant |
| MT42 | Multi-issuer routing pulls AS URL from Client | No outbound token exfiltration |
| MT43 | AS returns `tenant_id` differing from host path | Deny mismatch |
| MT44 | User changes email while `sub` stays stable | No lost ownership/tenant confusion via email |
| MT45 | Tenant slug renamed | Stable tenant ID mapping and unmixed policy |
| MT46 | Tenant deleted then slug reused | Old slug does not grant permissions to new tenant |
| MT47 | Resource nonexistent in tenant | Response does not reveal another tenant |
| MT48 | Two concurrent requests for different tenants on same thread pool | No `ThreadLocal`/`SecurityContext` leak |
| MT49 | WebFlux request context switches schedulers | Tenant context preserved across reactive chain |
| MT50 | AS revokes token while positive cache still fresh | Enforced within revocation budget, not stale indefinitely |
| MT51 | Policy epoch/membership version changes | Cache stops reusing old allows |
| MT52 | Test uses only `opaqueToken()` post-processor | Never counted as HTTP introspection integration |

### Organizing tests

**Unit tests** test pure tenant policy against verified metadata; **integration tests** send Bearer requests through the Spring filter chain to an **RFC 7662 AS stub/test server**; **repository tests** hit a real database under the exact DB role; **system tests** cover gateways, queues, caches, SSO/AS routing, and multiple instances.

Do not only test "an Acme user can read an Acme order." A negative suite must intentionally **pair mismatched tenants/tokens/objects**, since those are the boundaries most often missed.

## 38. Unit test examples, integration tests, and limits of MockMvc helpers

Extract core tenant-bound policy into an easily testable function:

```java
public final class TenantBoundAccessPolicy {
  private TenantBoundAccessPolicy() {}

  public static boolean tokenAllowsTenant(
      String tokenTenantId,
      String requestedTenantId) {
    return tokenTenantId != null
        && !tokenTenantId.isBlank()
        && requestedTenantId != null
        && !requestedTenantId.isBlank()
        && tokenTenantId.equals(requestedTenantId);
  }
}
```

JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class TenantBoundAccessPolicyTest {

  @Test
  void acceptsMatchingTenant() {
    assertTrue(TenantBoundAccessPolicy
        .tokenAllowsTenant("acme", "acme"));
  }

  @Test
  void deniesCrossTenantRequest() {
    assertFalse(TenantBoundAccessPolicy
        .tokenAllowsTenant("acme", "beta"));
  }

  @Test
  void deniesMissingTenantInToken() {
    assertFalse(TenantBoundAccessPolicy
        .tokenAllowsTenant(null, "acme"));
  }

  @Test
  void doesNotNormalizeTenantWithoutContract() {
    assertFalse(TenantBoundAccessPolicy
        .tokenAllowsTenant("acme", "Acme"));
  }
}
```

**Note:** Tenant IDs should be **canonical immutable IDs**. If case-insensitive slugs/aliases must be supported, resolve the alias to a **canonical ID from the authoritative tenant registry** before comparing; **never casually lowercase subject/token tenant IDs** as a workaround without a contract.

### What can MockMvc test?

Spring Security Test offers the `opaqueToken()` post-processor to construct a synthetic authenticated principal. It is useful for testing `@PreAuthorize`/route authorization; **it does not guarantee your custom introspector or HTTP `/introspect` ran**.

To test end-to-end, tests must:

1. Boot the Spring test application context with the **real security chain** and an introspection URI pointing at a test AS.
2. Have the AS stub accept `POST /introspect` and authenticate the **test RS caller credential**.
3. Return `active:true, iss, aud, scope, exp, tenant_id` per profile from the stub.
4. Send `Authorization: Bearer test-acme-token` via MockMvc to `/api/tenants/beta/orders/B-81`.
5. Assert the API denies; **repository and export queue must not be called**.
6. Switch the URL to Acme and verify **order ownership** before expecting success.
7. Repeat with wrong issuer/audience, missing tenant, revoked tokens, and AS timeouts.

Example skeleton:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

class CrossTenantHttpIntegrationTest {
  @Autowired MockMvc mvc;

  @Test
  void acmeTokenMustNotReadBetaOrder() throws Exception {
    // Test AS trả active=true, tenant_id=acme,
    // iss/aud/scope/exp đúng.
    mvc.perform(get("/api/tenants/beta/orders/B-81")
            .header(HttpHeaders.AUTHORIZATION,
                "Bearer test-acme-token"))
        .andExpect(status().isForbidden());
  }
}
```

This is a **test skeleton, not standalone runnable**: it requires `@SpringBootTest`/`@AutoConfigureMockMvc` or equivalent setup, a test AS, routes/controllers/services/policies, and proper test fixtures. **Expecting 403 assumes the handler/authorization policy returns 403 on mismatch**; if your system uses 404 concealment, align assertions with the contract. If authentication fails before tenant authorization, 401 may be appropriate; assert the denial reason at the right layer.

### Tests prone to "false PASS"

- Testing only `TenantBoundAccessPolicy.tokenAllowsTenant()` while the production route never calls it.
- Using `@WithMockUser` and concluding real opaque tokens carry `tenant_id`.
- Testing `opaqueToken()` without testing HTTP AS introspection.
- Running SQL/RLS tests as a superuser that bypasses policies.
- Testing the controller while skipping the background export worker.
- Testing a single tenant without seeding a record with the **same order ID** in another tenant.
- Omitting **concurrent request** and DB connection reuse tests.

**Good assurance demands evidence from multiple layers**, not just a unit test on a string comparison function.

## 39. Production checklist, runbook, and dangerous anti-patterns

### 39.1. Pre-deployment checklist

| Check | Required PASS evidence |
| --- | --- |
| Is the tenant model token-bound or multi-membership? | Versioned AS–RS authorization contract |
| What is the exact meaning of `tenant_id`? | AS metadata schema/semantics doc |
| Where do tenant selectors originate? | Path/Host/header routing review |
| Is the request tenant treated as immediate permission? | **No**; code paths enforce match/membership |
| Do issuer/audience match resource and tenant trust? | Wrong issuer/audience tests |
| Are subject identities namespaced by issuer? | Cross-issuer collision tests |
| Are user and service principals distinguished? | Client credentials and user-grant tests |
| Are token-bound tokens missing `tenant_id` blocked? | Contract negative tests |
| Do multi-membership tokens check current membership? | Membership revocation/timeout tests |
| Are scopes bound properly to tenant policies? | Acme vs. Beta role negative tests |
| Do object ownership and tenant DB predicates always run? | Repository/IDOR tests |
| Are foreign keys/unique constraints tenant-aware? | Database schema/integrity tests |
| Is RLS configured with the right DB role/transaction? | App-role, pooled-connection integration tests |
| Is CSRF/session/browser design assessed? | Threat model; never disabled blindly |
| Are authentication caches keyed by token rather than `sub`? | Two-token different-tenant tests |
| Are business caches keyed by authorized tenant? | Cross-tenant cache collision tests |
| Do membership/authz caches have revocation SLOs? | Event/TTL/freshness tests |
| Do AS outages fail closed without stale principals? | HTTP timeout/stale cache tests |
| Does the gateway strip forged forwarded headers? | Host/forwarding spoof tests |
| Do body DTOs block mass assignment? | POST tenant/owner injection tests |
| Do GraphQL/search/export/batch enforce tenant filters? | Negative tests per surface |
| Do async jobs use trusted tenant provenance? | Queue ACL + worker authorization tests |
| Is post-membership-revocation job behavior clear? | Deferred-execution tests |
| Do support/delegation paths have approval, expiry, audit? | Break-glass access tests |
| Do DPoP/mTLS paths check sender proof per request? | Wrong-key/cert/proof tests |
| Do error responses avoid tenant enumeration? | 403/404 concealment review |
| Do logs/metrics avoid leaking raw tokens/PII? | SIEM/APM/Actuator inspection |
| Do tenant renames/reuse have migration policies? | Stable ID/alias/retention tests |
| Is there a cross-tenant disclosure runbook? | Owner, incident steps, drills |
| Does a negative suite run on every deploy? | CI/CD release gate |

### 39.2. Runbook when cross-tenant data leakage is suspected

1. **Scope** the affected tenants, API routes, time window, object IDs, and token/Client profiles; never paste raw bearer tokens into incident tickets.
2. **Isolate the access path** by disabling unsafe features/routes or adding deny policies, never widening permissions globally.
3. **Inspect AS metadata**: `active, iss, aud, scope, exp, tenant_id`, and contracts. Distinguish invalid tokens from tenant authorization bugs.
4. **Compare request selectors** (path/Host/header/body) against **trusted tenant context** and **database row ownership**.
5. **Audit cache keys/values**: are introspection caches keyed by `sub`; do business caches omit tenant?
6. **Inspect background jobs, queues, exported files, and search indexes** to spot leaks outside REST routes.
7. **Review RLS**: can the app DB role bypass it; are pooled connections leaking tenant state?
8. **Revoke impacted access tokens/grants or tenant memberships** per AS/application policy if ongoing abuse is possible; never mistake revocation for immediate expiry of all stale caches.
9. **Preserve evidence and privacy**: audit logs, access events, minimal metadata, IAM, and retention.
10. **Fix the entire data path** from trusted tenant authorization through queries/caches/queues/downloads; do not just patch an `if` in one buggy controller.
11. **Run negative regression tests** with two tenants sharing object IDs and two users sharing a subject string across issuers.
12. **Measure remediation effectiveness** across all pods/regions and verify the tenant permission revocation SLO; update the runbook.

### 39.3. Runbook when the membership service or AS introspection is unavailable

Distinguish two dependencies:

```text
AS introspection unavailable:
  -> không có bằng chứng token mới đáng tin
  -> dùng cache validation còn TTL nếu policy cho phép
  -> nếu không: fail closed, 503 theo contract nếu handler hỗ trợ

Tenant membership unavailable:
  -> token có thể active, nhưng tenant permission chưa xác minh
  -> dùng membership cache còn hạn theo policy và security risk
  -> nếu không: fail closed; không dùng "tenant mặc định" toàn cục
```

Never:

- Replace a missing `tenant_id` with the first tenant in the database.
- Elevate an Acme admin role globally during an outage.
- Reuse a `ThreadLocal` from a prior HTTP request.
- Extend TTLs infinitely or disable RLS to save latency.
- Let users authenticate raw Bearer tokens with wrong issuer/audience.
- Forward tokens/Client secrets to a Client-supplied introspection URI.

### 39.4. Misconceptions and anti-patterns to eliminate

1. **"`active:true` means the user has access to every tenant."** False: it is only token state per AS context.
2. **"`scope=orders.read` permits reading all orders of all tenants."** False: tenant and object authorization are required.
3. **"The tenant in the URL must be valid because it arrived over HTTPS."** HTTPS does not prove the user is authorized for the tenant.
4. **"Having `X-Tenant-ID` means the tenant is verified."** Client headers are not proof of authorization.
5. **"If the token omits tenant, just use the tenant from the body."** Wrong under a token-bound contract.
6. **"Each user has a default tenant so no check is needed."** Wrong whenever users switch tenants/memberships.
7. **"`iss` is the tenant."** False when one AS serves multiple tenants.
8. **"`aud=orders-api` implies `aud=tenant-acme`."** False: resource and tenant are separate concepts.
9. **"Two issuers with the same `sub` are the same user."** False: issuer subject namespaces differ.
10. **"Matching emails prove two subjects across tenants are one account."** False without account-linking.
11. **"`client_id` is the user ID."** False: it is the OAuth Client identity.
12. **"An ADMIN role in Acme grants ADMIN in Beta."** False without explicit delegated/global policy.
13. **"Tenant slugs never change or get reused."** False: canonical immutable IDs and migration policies are needed.
14. **"Principal name alone makes a system-wide object owner key."** False without issuer/namespace.
15. **"Opaque tokens are random strings so audience doesn't matter."** False: audience lives in metadata/policy.
16. **"Base64-decode the opaque token to read a trusted tenant."** False: opaque format carries no guaranteed metadata.
17. **"Querying `WHERE order_id=?` is safe because order IDs are unguessable."** False: unguessable IDs do not replace authorization.
18. **"Having RLS removes the need for tenant membership checks."** False: RLS depends on an authorized context.
19. **"Global `SET app.tenant_id` on pooled DB connections is harmless."** False: context leaks between requests.
20. **"DB superuser test PASS means RLS works on the app role."** False: privileged roles can bypass RLS.
21. **"JPA `findById` always filters by tenant automatically."** False unless predicates/ORM filters/RLS are designed properly.
22. **"Filtering one REST endpoint makes exports automatically safe."** False: every data path must be scoped.
23. **"GraphQL nested resolvers inherit tenant filters automatically."** Not by default.
24. **"Caching by `orderId` is safe even when tenant IDs overlap."** False: business caches must be tenant-scoped.
25. **"Caching introspection by `sub` raises hit ratios without changing authorization."** False: tokens vary in scope/tenant/expiry.
26. **"A positive token cache replaces membership checks."** False in dynamic multi-membership models.
27. **"Membership revocation automatically deactivates tokens per RFC 7662."** False unless the AS policy enforces it.
28. **"During an AS timeout you can skip tenant checks to keep uptime."** False: fail-open.
29. **"During membership outages you can reuse the previous request's role."** False: cross-request leakage.
30. **"Because a worker reads a queue holding `tenantId`, it is always trustworthy."** False: queue origin/integrity must be checked.
31. **"Keeping raw access tokens in queues makes worker auth easier."** Exposes credentials and stale grants.
32. **"`@WithMockUser` proves AS introspection returns the right tenant."** False: mocks bypass it.
33. **"`opaqueToken()` in tests always calls the AS over HTTP."** False: it injects fake `Authentication`.
34. **"Fixing DPoP/mTLS already solves cross-tenant authorization."** False: sender binding and tenant policies are independent.
35. **"Support roles can ignore every tenant predicate."** Only under strictly constrained policy — normally unsafe.
36. **"Tenant mismatches should return full tenant details to explain 403."** False: risks tenant enumeration.
37. **"A `tenant_id` field always has identical semantics across all ASes."** False: an explicit schema contract is needed.
38. **"Just record `tenant_id` in metric labels."** Can create cardinality/privacy risks.
39. **"Switching UI tenants just swaps a header without checking token/membership."** Wrong in both models.
40. **"Stopping cross-tenant data leaks belongs solely to authentication."** False: it spans authn, authz, queries, caches, storage, and jobs.

## 40. Self-check questions, design exercise, and takeaways

### 40.1. Self-check questions

1. How does tenant confusion differ from an **invalid token**?
2. Why can `active:true`, valid `iss`, and valid `aud` still produce a cross-tenant leak?
3. Is `tenant_id` a mandatory field in RFC 7662?
4. Which distinct questions do `sub`, `client_id`, `iss`, `aud`, `scope`, and `tenant_id` answer?
5. Why can one AS serve many tenants without assigning a separate issuer per tenant?
6. How does a tenant selector in URL/Host/header differ from an authorized tenant?
7. With a **tenant-bound token**, how should a Beta request with an Acme token be handled?
8. With a **multi-membership token**, what evidence is needed to let a user operate in Beta?
9. Why does a user holding ADMIN in Acme not automatically hold ADMIN in Beta?
10. When an AS omits `tenant_id` under a token-bound contract, can a header be used as fallback?
11. Why does `issuer+subject` differ from tenant membership?
12. Why are email/username/slug unsafe default identity keys?
13. How does a service token using `client_credentials` differ from a user-bound token?
14. What does `hasAuthority("SCOPE_orders.read")` check, and what does it miss?
15. If a service checks tenant match yet the query lacks a tenant predicate, what risk remains?
16. Why can `(tenant_id, order_id)` be a good composite primary key?
17. How must PostgreSQL RLS receive a trusted tenant context per transaction?
18. Why is running RLS tests with a DB role having `BYPASSRLS` wrong?
19. When a Client sends `tenantId=beta` inside an Acme POST body, what should the server do?
20. How can a GraphQL nested resolver expose another tenant's data?
21. Why is caching business objects by `orderId` insufficient when IDs repeat across tenants?
22. Why can caching introspection by `sub` instead of token fingerprint mix permissions?
23. How is revoked membership handled while an access token stays active?
24. Why can the membership cache TTL differ from the introspection cache TTL?
25. When the membership service fails, can the UI's default tenant be used?
26. What risks exist for tenant contexts inside `ThreadLocal`/async workers?
27. What runtime policy should govern an export job executing after user permissions are revoked?
28. What approval/expiry/audit constraints does a legitimate cross-tenant support actor need?
29. With multiple issuers, why must AS URLs never be pulled directly from Client headers?
30. How do DPoP/mTLS sender proofs fail to replace tenant authorization?
31. Why must a token carrying `cnf.jkt` still verify a DPoP proof per request?
32. On tenant mismatch, how does choosing 403 vs. 404 impact data disclosure?
33. Why is Spring's `opaqueToken()` test insufficient to prove AS introspection executes?
34. Which DB role should cross-tenant database tests run under?
35. In the export case study, what were the three flaws in controller, queue, and worker?
36. Which metrics should be tracked to detect cross-tenant leakage and membership staleness?
37. Why can renaming or reusing tenant slugs misassign rights without immutable IDs?
38. How can token exchange/service credentials help when `orders-api` must call `billing-api`?
39. When `iss` is optional per RFC, how should issuers be verified safely in multi-AS setups?
40. If the AS revokes a token while the RS holds a fresh positive cache, what security bound still needs measuring?

### 40.2. Practical exercise: build a SaaS orders-api with tenant isolation

System requirements:

```text
Authorization Server: https://auth.example.test
Resource Server: https://orders.example.test
Tenants: acme, beta, gamma
OAuth access token: opaque
Issuer: shared AS cho cả 3 tenants
User: user-42, member Acme và Beta, không member Gamma
API:
  GET  /api/tenants/{tenant}/orders/{id}
  POST /api/tenants/{tenant}/orders
  POST /api/tenants/{tenant}/exports
Storage: PostgreSQL + Redis + object storage
Async: export worker qua message queue
Token state: introspection RFC 7662, revocation/caching
```

**Submit 12 deliverables:**

1. **Threat model** covering cross-tenant IDOR, token substitution, tenant header spoofing, DB/cache/queue mix-ups, and membership revocation.
2. An **AS–RS contract** for `active, iss, aud, scope, exp, sub, tenant_id` explaining which fields are extension metadata.
3. An **explicit architectural choice** between tenant-bound tokens and multi-membership tokens; describe how the UI switches tenants.
4. A diagram of **request validation → tenant authorization → object authorization** identifying the authoritative source at each step.
5. **Spring `SecurityFilterChain`** configuration covering routes, read/write scopes, and issuer/audience policies.
6. Java **`OpaqueTokenIntrospector` decorator** rejecting missing/wrong issuer/audience/expiration and validating tenant-bound metadata if applicable.
7. **`TenantAccessPolicy`** that does not trust path/header/body on its own, with negative tests sending Acme tokens to Beta.
8. Repository with **`tenant_id` predicates**, composite keys, and PostgreSQL **RLS defense in depth** under a real DB role.
9. Cache keys for **introspection, membership, and business objects**, plus TTL/invalidation and fail-closed policies.
10. **Export job** flow with trusted tenant context, queue ACLs, worker reauthorization/capabilities, and object storage partitioning.
11. **Integration tests** via AS stub, two tenants with colliding order IDs, multi-issuer collisions, AS/membership outages, concurrency, and DPoP/mTLS if supported.
12. **Cross-tenant disclosure incident** runbook with log redaction, revocation, cache flush, non-permissive policy rollback, and data-impact assessment.

### 40.3. Acceptance criteria

- No request may read/write another tenant's order merely because its **Bearer token is active** and holds the scope.
- Requested tenant must be checked against a **trusted token-bound tenant or membership**; never trust header/path/body alone.
- Every data access path (REST, search, export, worker, cache, DB) maintains an **authorized tenant partition**.
- Tenant memberships/roles enforce version/TTL/revocation policies and are never used stale beyond approved budgets.
- Subject and service identities are namespaced by **issuer/tenant/resource where applicable**, never relying on email/slug.
- AS/outage/membership service failures **fail closed**, without dropping audience/scope/object/sender-binding checks.
- Tests cover both **positive paths and negative cross-tenant paths** across layers.

**Remember:** **Preventing tenant confusion** in an OAuth 2.0 opaque-token system is not just adding `tenant_id` to introspection responses. The RS must **verify tokens via a trusted AS** (at least active state and contracted metadata such as issuer, audience, scope, expiration), then separate the **Client-chosen tenant selector** from the **authorized tenant**. For **tenant-bound tokens**, the request tenant must match AS-verified metadata; for **multi-membership tokens**, the RS must verify current memberships/roles from an authoritative source. Every query, cache, export, queue, file, and job must apply an **authorized tenant context** alongside **object-level authorization**; never trust path/Host/headers/body, never mix `sub` across issuers, and never treat general scopes as access across all tenants. **RLS, TTL/invalidation, DPoP/mTLS, least privilege, fail-closed design, and negative tests** provide layered defense. **A valid token for a Resource Server is not permission to access every organization that Resource Server serves.**

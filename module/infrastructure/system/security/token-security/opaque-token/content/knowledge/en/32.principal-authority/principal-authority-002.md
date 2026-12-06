# Principal Name

## 1. Who does a valid access token represent?

Suppose a Client calls an API with an opaque access token:

```http
GET /api/orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_A17
Accept: application/json
```

The Resource Server (RS) written with **Spring Boot / Spring Security** receives the token string above. The token may just be a hard-to-guess random string; it does not contain a name, email, or ID for RS to read by decoding. RS verifies the token status with the **Authorization Server (AS)** via **RFC 7662 token introspection** and then creates an **authenticated principal** so business code can check permissions.

In Spring code, developers often see:

```java
String name = authentication.getName();
```

But what is this `name`?

- Is it the user's real full name?
- Is it an email?
- Is it a Client ID?
- Is it the `sub` of OAuth token introspection?
- If two issuers both return `sub="123"`, is it the same person?
- If the token belongs to the **client credentials grant** and has no end user, what is the principal name?

Without answering accurately, the system can suffer from **cross-tenant identity mix-up**, misassigning order ownership, leaking identity through logs, or confusing the **Client** with the **Resource Owner**.

The lesson **"Principal Name"** belongs to the **Principals and Authorities** chapter of module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, focusing on understanding **how the principal name is constructed and used** when Spring Security verifies opaque access tokens. In a broader context, the module explains opaque/JWT differences, introspection, scope, audience, expiration, revocation, caching, and resilience. These mechanisms **determine whether a token is trustworthy and has sufficient permissions**, while the principal name is only one part of the **identification model**.

> **Principle:** **A principal name is not the access token itself, not an email by default, and not sufficient proof to grant permissions.** You must know the **name source, namespace, subject type, stability, and AS–RS contract**, then combine it with issuer, audience, scope, and object-level permissions.

## 2. Concepts to distinguish before naming

| Concept | Meaning | Example |
| --- | --- | --- |
| **Principal** | Subject identified in an authentication context | User, service principal, or workload account |
| **Principal name** | Name string representing the principal via an API like `getName()` | `orders-user-7c2` |
| **Subject (`sub`)** | Subject identifier in metadata/token profile | `user-42` or `orders-sub-7c2` |
| **Username** | Account name/login identifier managed by the system | `alice` or an email address |
| **Display name** | Display name for the user interface | `Nguyễn A` |
| **OAuth Client (`client_id`)** | Application registered with AS and issued tokens | `orders-mobile` |
| **Issuer (`iss`)** | Token issuer/trust domain | `https://auth.example.test` |
| **Audience (`aud`)** | Resource/API the token is intended for | `https://orders-api.example.test` |
| **Authority** | Spring permission attached to Authentication | `SCOPE_orders.read` |
| **Business identity key** | Key matching principal to a record | `(issuer, tenant, subjectRef)` |

These values may be related, **but must not be automatically assumed identical**. In particular:

- `getName()` may return a **stable subject ID**, not a UI-friendly string.
- `client_id` is not automatically the end user's name.
- `scope`/`GrantedAuthority` are about **permissions**, not describing identity.
- Identical `sub` across two issuers **does not prove it is the same person**.

**The word "principal" in Spring is a general security concept.** In some Authentication types, the principal can be `UserDetails`, `Jwt`, or another object. This lesson primarily covers **opaque token Resource Server**, where the principal is typically **`OAuth2AuthenticatedPrincipal`**.

## 3. Where does the principal name originate in the opaque token model?

A common flow:

```mermaid
flowchart TD
    C[OAuth Client gửi Bearer opaque token] --> F[Spring BearerTokenAuthenticationFilter]
    F --> M[AuthenticationManager / OpaqueTokenAuthenticationProvider]
    M --> I[OpaqueTokenIntrospector]
    I -->|RFC 7662 introspection đã xác thực| A[Authorization Server]
    A -->|active, sub, client_id, iss, aud, scope, exp| I
    I --> P[OAuth2AuthenticatedPrincipal]
    P --> T[BearerTokenAuthentication]
    T --> S[SecurityContext]
    S --> Z[Scope và object authorization]
```

Steps to remember:

1. **`BearerTokenResolver`** extracts the raw token from the request; it **does not read the subject name from the token string**.
2. **`OpaqueTokenIntrospector`** verifies the token with AS and receives **metadata trusted under the AS–RS contract**.
3. Spring creates **`OAuth2AuthenticatedPrincipal`** containing the **attributes** and **authorities** after authentication.
4. **`BearerTokenAuthentication`** wraps the principal and authentication result.
5. Controllers/services can access **`Authentication.getName()`** or **`OAuth2AuthenticatedPrincipal.getName()`**.

**The decision point for the name source is at the step mapping introspection metadata to the authenticated principal.** If AS returns an unstable, overly broad, or un-namespaced identifier, calling `getName()` in the controller cannot fix it on its own.

## 4. What does RFC 7662 say about subject, username, and Client?

According to **OAuth 2.0 Token Introspection (RFC 7662)**, a successful introspection response has a **mandatory `active` field**; other fields are **optional per the RFC**, though they may be mandatory in your system's contract.

Example:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "orders-user-7c2",
  "username": "customer42",
  "client_id": "orders-mobile",
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read",
  "exp": 1893456000
}
```

| Field | Meaning | Should it be used as principal name? |
| --- | --- | --- |
| `active` | Token status in the AS/caller context | **No** — not an identifier |
| `sub` | Subject bound to the token | **Usually appropriate** if the contract defines namespace and stability |
| `username` | Account/human-readable name provided by AS | Use only if allowed by policy; usually should not be the authorization key |
| `client_id` | OAuth Client receiving/associated with the grant | **No**, do not substitute for user subject of a user-bound token |
| `iss` | Issuer/trust domain | Part of **namespace/trust validation**, not a user name |
| `aud` | Audience/resource | Condition for RS to accept the token, not a principal name |
| `scope` | Granted permissions | Mapped to authorities, **not identity** |
| `exp` | Token expiration | Validation/cache lifetime, **not identity** |

**There is no RFC 7662 requirement that every token must have `sub` or `username`.** AS may issue machine-to-machine tokens without a user, or return only metadata needed by an authorized RS. **RS must decide which fields are required per application**, rather than inferring that "RFC allows omission" means every endpoint should continue permitting access.

## 5. How does `sub` differ from `username`, email, and display name?

Suppose a user has:

```text
sub          = "orders-user-7c2"
username     = "alice"
email        = "alice@example.test"
display_name = "Alice Nguyễn"
```

When the user changes email or display name:

```text
sub          = "orders-user-7c2"     (có thể giữ ổn định)
username     = "alice"               (tùy policy)
email        = "new-address@example.test"
display_name = "Alice N."
```

If the database uses **email** as the order owner key, changing email can break mapping or leak PII across multiple services. A **stable subject reference within the appropriate scope** is usually better for checking entitlements.

However, **`sub` is not automatically a permanent stable key across all systems**. AS may apply pairwise identifiers, change namespaces during migrations, or have deletion/reissue policies. A contract is needed for:

- Stability scope: **issuer, tenant, resource/sector**.
- ID change/recovery rules and identifier reuse risks.
- How to map the subject to business records.
- Who is authorized to know the global identifier.
- How long to retain mappings after a user closes their account.

**Display name is not authentication proof**; a string used to greet "Hello, Alice" should not be used to decide whether order 42 can be viewed.

## 6. Are `Authentication.getName()` and `principal.getName()` the same?

In the Spring Security model:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

void inspect(Authentication authentication) {
    String authenticationName = authentication.getName();

    OAuth2AuthenticatedPrincipal principal =
        (OAuth2AuthenticatedPrincipal) authentication.getPrincipal();

    String principalName = principal.getName();
    Object subjectAttribute = principal.getAttribute("sub");
    Object clientIdAttribute = principal.getAttribute("client_id");
}
```

With the common **`BearerTokenAuthentication`** of an opaque Resource Server, `Authentication.getName()` typically reflects **`principal.getName()`**, because Authentication uses the authenticated principal. **However, do not infer that every Spring Authentication type always has the same principal type or the same naming rules.**

Three reads have different meanings:

| Access method | What does it return? | Note |
| --- | --- | --- |
| `authentication.getName()` | Principal name per `Authentication` implementation | Convenient for logs/authorization expressions; need to understand namespace |
| `((OAuth2AuthenticatedPrincipal) authentication.getPrincipal()).getName()` | Name set by introspector/principal mapping | May be `sub` or a customized name |
| `principal.getAttribute("sub")` | **Value of the `sub` attribute** returned by AS, if present | Does not necessarily match a customized name |

**Do not assume `getName()` always equals `getAttribute("username")`**. If a specific field is needed, specify the contract and use the exact verified field.

## 7. Spring's default behavior with `sub`

In common opaque Resource Server integrations of **Spring Security 6.x**, `OAuth2AuthenticatedPrincipal` is created from introspection metadata, and **`sub` (if provided by AS)** is usually the source for **principal name**. For example:

```json
{
  "active": true,
  "sub": "orders-user-7c2",
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"]
}
```

The application may observe:

```text
authentication.getName()           -> "orders-user-7c2"
principal.getName()                -> "orders-user-7c2"
principal.getAttribute("sub")      -> "orders-user-7c2"
principal.getAttribute("scope")    -> metadata scope theo introspector
```

**Do not rely on fallback names when `sub` is absent** without checking the exact Spring version, introspector implementation, and AS profile. Some classes may choose another field or default value; that result is **not automatically an appropriate identity for granting permissions**.

Best practice: if the API needs to identify a user, **the introspection contract mandates a subject reference**, and RS **fails closed** when it is missing/wrong type. Do not base business rules on an undocumented fallback.

## 8. If AS does not return `sub`, what should be done?

Example active token response without a subject:

```json
{
  "active": true,
  "client_id": "nightly-batch",
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.export",
  "exp": 1893456000
}
```

There are at least two distinct situations:

**Situation A — User-bound API:** `GET /api/orders/mine` needs to know the user/tenant to filter results. Without `sub`, there is **insufficient evidence**, even with `active:true`. RS should reject per contract; **do not substitute `username`, `client_id`, or a User ID in the request body**.

**Situation B — Machine-to-machine API:** `nightly-batch` uses `client_credentials` to export reports. Having no end-user Resource Owner can be a completely valid design. In that case, the application needs a **service identity policy** based on `client_id`/workload identity and scope/audience, rather than forcing a user-bound model onto machine tokens.

There is no universal right option like "if `sub` is missing, assign `anonymousUser`" or "assign `client_id` for all requests." Classify the **principal type and grant** in the AS–RS contract first.

## 9. The principal name must be a namespaced identifier

A string `"user-42"` does not say on its own where this user is from:

```text
Issuer A: https://auth-a.example.test
  sub = "user-42"

Issuer B: https://auth-b.example.test
  sub = "user-42"
```

These are **two different identity references**, unless there is verified **federation/account-linking**. If the application only uses `authentication.getName()` as the database key:

```text
orders.owner_principal_name = "user-42"
```

there is a risk of **mixing subjects from two issuers**. A safer business key usually needs **issuer + tenant + subject scope** per contract:

```text
identityKey = (
  trusted_issuer,
  validated_tenant_namespace,
  resource_scoped_subject
)
```

**Do not build namespaces simply by concatenating strings without escaping delimiters and then use them for authorization**. Use a composite key/structured record or canonical encoding with a contract; if storing hashes/HMAC, also domain-separate them to avoid cross-namespace collisions.

## 10. What role does tenant play in the principal name?

In a SaaS system, a user can appear in multiple organizations:

```text
Issuer: https://auth.example.test
Tenant A: company-a
  sub = "user-42"
Tenant B: company-b
  sub = "user-42"
```

Having the same `sub` does not necessarily allow access to both tenants. There are at least two architectures:

1. **Issuer-wide `sub`** binds a single person; tenant membership/authorization is checked **separately**.
2. **Tenant/resource-scoped `sub`**; the same string in two tenants may refer to two different identity references.

Therefore, the **AS identifier namespace contract** must be specified. When checking an order, RS cannot just compare `sub` and skip tenant policy:

```text
ALLOW read order 42 only if:
  token active AND issuer trusted
  AND aud contains orders-api
  AND scope includes orders.read
  AND principal identity maps to authorized tenant
  AND order 42 belongs to principal / delegated entitlement
```

**A Tenant ID taken from a Client-declared request path/header is untrusted input data.** It can select the target resource, but must be verified against authoritative claims/metadata and business policy.

## 11. Principal name for the `client_credentials` grant

In the **OAuth client credentials grant**, the principal typically describes the **Client/workload**, not an end user.

For example:

```json
{
  "active": true,
  "client_id": "inventory-sync",
  "aud": ["https://inventory-api.example.test"],
  "scope": "inventory.sync",
  "exp": 1893456000
}
```

Do not arbitrarily assign:

```text
client_id = "inventory-sync" => user.sub = "inventory-sync"
```

Rather, it is a **service principal model** if specified by the AS–RS contract:

```text
Principal type = SERVICE
Issuer = https://auth.example.test
Client identity = inventory-sync
Granted scopes = inventory.sync
Audience = inventory-api
```

An AS may **define `sub` representing the service principal**, or not return `sub`. Both can be appropriate depending on the profile. RS should not assume a user-bound token just because Spring requires `Authentication.getName()` to have a string.

If the application supports both human users and service principals, there should be a **clear classification in the model/contract**, preventing an attacker from using a service token to access an endpoint meant only for end users.

## 12. Should email be used as the principal name?

**Generally, email should not be used as a long-term authorization key**, because:

- Email is a **direct identifier**, easily exposed via logs/APM/traces.
- Email can **change**, leading to wrong permissions or lost mappings.
- **Address reuse** can occur over the account/provider lifecycle.
- Emails from multiple issuers or tenants do not prove the same account.
- Some tokens **are not user-bound**, so they have no email.
- AS introspection is **not required** to return email per RFC 7662.

If the UI needs a display name or email, retrieve it through an **authorized and purpose-built profile channel**, such as OIDC UserInfo when the system appropriately uses OpenID Connect. **An OAuth access token is not an ID token**.

If the system must use email as a claim for a specific use case, **limit disclosure**, distinguish **verified email** if required by business logic, preserve namespaces, and **do not use raw email as a substitute for subject**.

## 13. Pseudonymous principal names and linkability

A principal name can be a **pseudonym dedicated to RS**:

```text
AS internal user_id: internal-29e6
orders-api:
  sub = "orders-sub-7c2"
billing-api:
  sub = "billing-sub-2a9"
```

Benefit: logs from two RSs cannot be simply joined using **the same global subject ID**. However:

- AS must maintain a **protected mapping** from internal subject to pseudonyms.
- The pseudonym must be **stable within the scope needed for authorization**, not randomly changing on every request.
- Systems needing cross-linking must go through an **authorized service/policy**, rather than freely joining all activities.
- **IP, timestamps, Client, behavior, and business data** can still enable correlation; pseudonyms do not guarantee absolute anonymity.

**OpenID Connect** defines the concept of **pairwise subject identifier** for relying parties/sector identifiers in the OIDC context. You can apply the principle of reducing correlation, but **OAuth RFC 7662 does not create pairwise `sub` by default for every Resource Server**; this is a system design decision.

## 14. Where is `Authentication.getName()` used in Spring?

Common locations:

| Location | How it is read | Risk if misunderstood |
| --- | --- | --- |
| MVC Controller | `Authentication authentication` | Returning principal name straight to UI or logs |
| Service | `Authentication` parameter passed by trusted layer | Trusting fake input if caller constructs Authentication |
| `@PreAuthorize` | Expression `authentication.name` | Using name as owner key without issuer/tenant |
| Audit | `authentication.getName()` | Creating global tracking ID or leaking PII |
| Caching business data | Using name as key | Cross-issuer/tenant collision |
| Async/background work | Accessing `SecurityContextHolder` | Losing/mixing context across threads if propagation is wrong |
| WebFlux | Reactive SecurityContext | Confusing thread-local Servlet with Reactor Context |

**The principal name should be a verified value meaningful within a clear namespace**. If you only need to log a request, prefer **request ID/decision code**; do not log principal name by default on every request if operations do not need it.

## 15. Controller reading principal name from Authentication

Example **Spring Boot 3.x / Spring Security 6.x Servlet MVC**:

```java
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class IdentityProbeController {
  @GetMapping("/api/identity-probe")
  Map<String, String> currentIdentity(Authentication authentication) {
    // Chỉ dùng trên môi trường test/route đã được bảo vệ thích hợp.
    return Map.of("principalName", authentication.getName());
  }
}
```

The example illustrates how to access `getName()`; **exposing an identity-probe endpoint on the Internet is not recommended**. The name can be a sensitive or unstable identifier. For production APIs, return fields actually required by the contract instead of dumping the principal.

Preconditions before the Controller:

1. Request enters a **SecurityFilterChain** with `oauth2ResourceServer().opaqueToken(...)`.
2. Token has been introspected from a **trusted AS**, metadata passes policy.
3. Route is configured with **`authenticated()` or the required authority**.
4. Service/controller checks additional **object-level authorization** when needed.

If the Controller is public `permitAll()`, `Authentication` may not represent a verified user. Do not call `getName()` without inspecting `authentication`/type/`isAuthenticated()` and the route's security contract.

## 16. Controller using `@AuthenticationPrincipal` with opaque token

Spring can inject the principal directly:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PrincipalDemoController {
  @GetMapping("/api/principal-demo")
  String principalName(
      @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    if (principal == null) {
      throw new IllegalStateException("Authenticated principal required");
    }
    return principal.getName();
  }
}
```

Should only be used in APIs with protective policies and approved identity disclosure purposes. Key differences:

- **`@AuthenticationPrincipal`** injects the **principal object**.
- The **`Authentication`** parameter injects the full authentication result, including **principal, credentials, authorities, details** depending on implementation.
- `principal.getAttribute("sub")` accesses the **attribute** in metadata.
- `principal.getAuthorities()` contains the authorities built by the introspector/provider.

**Do not return `principal.getAttributes()` intact to the API**: it may contain `sub`, `client_id`, scopes, and metadata that need not be disclosed to the Client.

## 17. Principal name and GrantedAuthority are two separate axes

One principal can be the same user yet be issued access tokens by AS with different permissions:

```text
Token T_read:
  sub   = orders-user-7c2
  scope = orders.read

Token T_write:
  sub   = orders-user-7c2
  scope = orders.write
```

**Same principal name does not mean same permissions**. In Spring Security, scopes from opaque introspection are typically mapped to **`GrantedAuthority` with the `SCOPE_` prefix**:

```text
T_read  -> authentication.getName() = "orders-user-7c2"
           authorities = ["SCOPE_orders.read"]

T_write -> authentication.getName() = "orders-user-7c2"
           authorities = ["SCOPE_orders.write"]
```

Conversely, **two different principals can have the same scope** yet not be permitted to read the same data:

```text
orders-user-7c2   -> SCOPE_orders.read -> chỉ các order được cấp quyền
orders-user-88a   -> SCOPE_orders.read -> các order khác
```

| Spring API | Answers the question |
| --- | --- |
| `Authentication.getName()` | What is this subject's name in the designed namespace? |
| `Authentication.getAuthorities()` | Which authorities are granted to this Authentication? |
| `hasAuthority("SCOPE_orders.read")` | Does it have the exact authority required for the route? |
| `@PreAuthorize(...)` | Does it satisfy the permission predicate on the method? |
| Business policy | Does it have permission for this **specific record** and tenant? |

Do not map **any principal name starting with `admin`** to admin permissions, or treat a "nice" principal name like `system` as a reason to skip scope checks.

## 18. Example of layered authorization by scope and principal

A sample `SecurityFilterChain`:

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
class OrdersApiSecurityConfig {

  @Bean
  SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()))
        .build();
  }
}
```

To configure introspection:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api
          client-secret: ${RS_INTROSPECTION_SECRET}
```

**Notes:**

1. The example uses **Spring Boot 3.x / Spring Security 6.x Servlet MVC** and a **stateless Bearer-header-only** API. If cookies/sessions/BFF are used, **CSRF must be re-evaluated**; do not copy `disable()`.
2. `client-secret` is the **RS credential for calling introspection**, not the user's Bearer token; use a secret manager/runtime injection.
3. Spring opaque-token integration builds principal/authorities, but **issuer/audience/expiry per contract and object authorization may need separate validators/services**.
4. `securityMatcher("/api/**")` scopes one chain; non-matching routes need another security policy or protected fallback.
5. DPoP/mTLS-bound tokens need separate verifiers/binding, not just `opaqueToken()` configuration.

No line in the configuration above uses `getName()` to replace scope checks. That is the proper separation of responsibilities.

## 19. How to use the principal name to check record-level permissions?

An order record may store:

```text
order_id        = 42
owner_issuer    = https://auth.example.test
owner_tenant    = tenant-15
owner_sub_ref   = orders-user-7c2
```

In a Spring service:

```java
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.stereotype.Service;

@Service
class OrderQueryService {
  private final OrderRepository repository;
  private final OrderAccessPolicy policy;

  OrderQueryService(OrderRepository repository, OrderAccessPolicy policy) {
    this.repository = repository;
    this.policy = policy;
  }

  OrderDto readOrder(String orderId, Authentication authentication) {
    if (!(authentication.getPrincipal() instanceof
          OAuth2AuthenticatedPrincipal principal)) {
      throw new AccessDeniedException("Expected OAuth principal");
    }

    String issuer = principal.getAttribute("iss");
    String subjectRef = principal.getAttribute("sub");
    if (issuer == null || subjectRef == null) {
      throw new AccessDeniedException("Trusted identity is incomplete");
    }

    Order order = repository.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);

    // policy kiểm trusted issuer, tenant và entitlement/ownership.
    if (!policy.canRead(order, issuer, subjectRef, authentication)) {
      throw new AccessDeniedException("Order access denied");
    }
    return OrderDto.from(order);
  }
}
```

The classes `OrderRepository`, `OrderAccessPolicy`, `Order`, and `OrderDto` are illustrative business components, **not built-in Spring libraries**.

**Why read `sub` and `iss`, not just `authentication.getName()`?** Because a name may have been customized, and a **namespaced identity key requires authoritative data**. Even so, **reading attributes does not validate them itself**: code must only accept `Authentication` built by a **trusted security pipeline** after introspection/validation.

In a real system, `OrderAccessPolicy` must also check **tenant membership, delegation, ownership, record state, and business roles**; do not simply compare a single ID if the authorization model is complex.

## 20. Custom principal name: when should it be used?

There are cases where the **default principal name** does not match requirements:

- AS returns a `sub` with a different namespace than the subject reference used by an RS.
- A multi-issuer system needs to expose a **resource-specific principal reference**.
- Service principals need to be **named separately from user principals**.
- The application is migrating from a legacy ID to a controlled **stable subject ID**.
- Need to **reduce correlation** via a pseudonym generated by AS for RS.

However, a custom name must ensure:

1. **Trusted data source:** AS introspection or an authorized trusted identity-mapping service.
2. **No privilege escalation:** renaming does not create new scopes/roles.
3. **Stability in the right scope:** does not change arbitrarily on every request.
4. **Clear namespace:** issuer, tenant, resource/sector per contract.
5. **No PII exposure:** avoid email/phone as name just for logs/debugging.
6. **Missing metadata fails closed** when the route requires a user.
7. **Test subject collision and account relinking** during migrations.

**Do not use `username` or email as an "always-available fallback"** if subject is missing, as that can alter the principal identity without approval.

## 21. Customizing OpaqueTokenIntrospector to set an explicit principal name

A properly layered approach is **wrapping `OpaqueTokenIntrospector`**: let the delegate verify the opaque token, then apply **issuer/audience/expiration/subject policies** before creating a principal with an explicit name.

Example **Spring Security 6.x Servlet Resource Server**; `NimbusOpaqueTokenIntrospector` is present in many 6.x versions, check API/deprecation when upgrading:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class PrincipalNamingConfiguration {

  @Bean
  OpaqueTokenIntrospector opaqueTokenIntrospector(
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
          String uri,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
          String clientId,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
          String clientSecret) {

    OpaqueTokenIntrospector delegate =
        new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);
    String expectedIssuer = "https://auth.example.test";
    String expectedAudience = "https://orders-api.example.test";
    Clock clock = Clock.systemUTC();

    return rawToken -> {
      OAuth2AuthenticatedPrincipal fromAs = delegate.introspect(rawToken);
      Map<String, Object> claims = fromAs.getAttributes();

      Object rawIssuer = claims.get("iss");
      Object rawSubject = claims.get("sub");
      Object rawAudience = claims.get("aud");
      Object rawExpiration = claims.get("exp");

      if (!(rawIssuer instanceof String issuer) ||
          !expectedIssuer.equals(issuer) ||
          !audienceIncludes(rawAudience, expectedAudience) ||
          !expirationIsFuture(rawExpiration, clock) ||
          !(rawSubject instanceof String subject) ||
          subject.isBlank()) {
        throw new BadOpaqueTokenException(
            "Token does not meet principal identity policy");
      }

      // 'subject' đã được kiểm từ AS và contract, không lấy từ Client input.
      // Với một issuer/resource đã pin, có thể dùng subject làm tên.
      // Đối với database multi-issuer/tenant, dùng composite identity key.
      return new DefaultOAuth2AuthenticatedPrincipal(
          subject,
          claims,
          fromAs.getAuthorities());
    };
  }

  private static boolean audienceIncludes(Object aud, String expected) {
    if (aud instanceof String value) {
      return expected.equals(value);
    }
    if (aud instanceof Collection<?> values) {
      return values.contains(expected);
    }
    return false;
  }

  private static boolean expirationIsFuture(Object exp, Clock clock) {
    if (exp instanceof Instant value) {
      return value.isAfter(clock.instant());
    }
    if (exp instanceof Number value) {
      return Instant.ofEpochSecond(value.longValue())
          .isAfter(clock.instant());
    }
    return false;
  }
}
```

### What does the code above do?

1. `delegate.introspect(rawToken)` delegates token verification to AS via the trusted configured endpoint.
2. Checks **issuer** against a fixed allowlist in the example.
3. Checks **audience** contains the exact orders API.
4. Requires **`exp` to be in the future** per contract.
5. Requires **`sub` to be a non-blank String** for **user-bound API**.
6. Creates `DefaultOAuth2AuthenticatedPrincipal(subject, attributes, authorities)` so **`getName()` has a clearly chosen meaning**.
7. Keeps **authorities from the delegate**, without auto-granting `SCOPE_orders.read` when the token lacks the scope.

### What does the code NOT solve yet?

- Does not verify **DPoP/mTLS sender binding** and proof of the current request itself.
- Does not properly support any issuer/tenant; **single-issuer/resource** is pinned in the example.
- Does not check **object ownership**, disabled user accounts, or tenant membership.
- Does not fully handle **clock skew, `nbf`, token type, Client policy, AS timeout/error mapping**.
- Does not design **cache/revocation propagation**, rate limits, or auditing.
- Does not turn `getName()` into a **global identity key**.

This is an **intentional configuration pattern** for a contract requiring `iss`, `aud`, `exp`, and `sub`. In RFC 7662, these fields are **not mandatory for every token**, so if AS does not provide them, a **contract agreement** is needed rather than arbitrarily accepting tokens lacking evidence.

## 22. Why shouldn't the principal name be the raw access token?

Anti-pattern example:

```java
// SAI: đây là bearer credential, không phải tên principal.
String principalName = rawAccessToken;
```

If the application writes `authentication.getName()` to logs, audits, or exceptions, **the raw bearer token will be leaked**. Anyone with a copy of a still-valid token can use it if there is no sender binding.

Even if hashing the token:

```text
principalName = SHA256(rawToken)
```

a newly issued token for **the same person** will have a different principal name, breaking business ownership if the token hash is used as user ID. A hash/fingerprint can serve **token lookup or audit correlation** within a protected scope, **not the user's identity key**.

**A token is a short-lived credential**, whereas a subject principal can persist across multiple token issuances. Those are two separate data axes and should not be mixed.

## 23. Principal name and token lifecycle: re-issuance, refresh, revocation

Suppose the Client receives two access tokens:

```text
T1 issued at 10:00, exp 10:10:
  sub   = orders-user-7c2
  scope = orders.read

T2 issued at 10:08, exp 10:18:
  sub   = orders-user-7c2
  scope = orders.read
```

Normally, **two tokens have different raw values yet the same principal name** within the AS/RS scope. This helps RS recognize the same subject to look up data. However:

- **Revoking T1 does not mean revoking T2**, unless AS has a policy to revoke the related grant/family/session.
- **`exp` is per-token**; do not take a "principal lifetime" in place of token expiration.
- **Refresh tokens** are used at the AS token endpoint to issue new access tokens; RS should not accept a refresh token as an access token.
- **Scope/audience may differ between T1 and T2**, even if the principal name is the same.
- When a user is disabled, AS/RS must decide grant/token/account validity per policy; **the principal name does not automatically report account status**.

**Do not cache "this user authenticated yesterday" and let all old/new access tokens through**. Every request must rely on still-trusted token validation and current permission policies.

## 24. Principal name in introspection cache and revocation

An opaque token RS can cache positive metadata:

```text
T1 -> {
  active: true,
  iss: trusted issuer,
  sub: orders-user-7c2,
  aud: orders-api,
  scope: orders.read,
  exp: ...
}
```

If AS revokes T1 after RS positively caches it, RS may still use this snapshot **within the allowed TTL** when there is no invalidation. The cache needs:

| Requirement | Why does it affect the principal name? |
| --- | --- |
| Key by **token**, not just `sub` | Tokens of the same user have different scope/audience/expiry |
| Separate **issuer, tenant, RS caller/trust context** | Avoids reusing a `sub`/metadata in an inappropriate context |
| TTL not exceeding `exp` and revoke budget | Avoids principal "resurrecting" after token becomes inactive |
| Store minimal claims | Reduces `sub`/PII exposure if the cache is read |
| Invalidate on revoke/trust suspension | Stops granting permissions from a principal created on stale state |
| Fail closed when cache expires and AS errors | Do not use principal name to infer "verified" |

```text
positive_cache_ttl = min(
  max_ttl,
  token_remaining_lifetime_if_known,
  revocation_staleness_budget,
  trust_policy_limit
)
```

**`exp` is optional in RFC 7662**, but if the contract requires it as in the Spring example above, a missing `exp` must be rejected. Under another contract, there must be a **conservative TTL/no-cache rule**; do not use principal name to infer expiration.

**Distinguish caching token authentication from caching business authorization.** A `sub` may stay unchanged while membership/ownership for order 42 may have been revoked. Business decision caches, if any, must have their own expiration/invalidation.

## 25. AS outage, missing metadata, and fail-closed

A request has a Bearer token:

```http
Authorization: Bearer otk_example_A17
```

but AS introspection times out. What does RS know?

```text
raw token exists: true
token active now: unknown
subject: unknown
audience/scope/expiration: unknown
```

Therefore, **do not arbitrarily assign**:

```text
principal.name = "guest"
principal.authorities = ["SCOPE_orders.read"]
allow = true
```

This is an **authentication bypass**. Distinguish:

- **`active:false`:** AS gave a trusted response stating the token is inactive.
- **AS timeout/HTTP 5xx/TLS error:** RS **could not verify** the token.
- **Metadata missing `sub`:** For a user-bound API with a contract requiring `sub`, principal identity is insufficient.
- **Active token lacking authority:** Authentication may be valid; authorization is denied.

All cases lacking sufficient evidence for a protected operation **must not grant permission**. However, error responses may differ: invalid tokens are usually 401, missing permissions usually 403, and AS outages can be mapped to 503 if configured; **Spring does not necessarily classify all such errors this way by default**.

## 26. DPoP, mTLS, and principal name: is the token holder truly valid?

The principal name only describes the **subject of a verified token**; it **does not prove the Client is properly holding the token**.

With a **Bearer-only token**, anyone holding an active raw token can try calling APIs within scope/audience. With sender-constrained tokens:

- **DPoP (RFC 9449):** RS verifies proof signed by the key bound to the token (`cnf.jkt`), including `ath`, `htm`, `htu`, `iat`, `jti`, and nonce when applicable.
- **mTLS certificate-bound token (RFC 8705):** RS verifies the certificate thumbprint bound to the token, typically in `cnf["x5t#S256"]`, against the authenticated peer certificate.

Two requests with the same `sub` where one request **lacks a DPoP proof** must not be permitted just because the principal name matches the previous request:

```text
Request A: token bound với key K + DPoP proof hợp lệ -> có thể tiếp tục
Request B: token đó, thiếu proof K                 -> từ chối

Không được:
  if authentication.getName() == knownUser:
      bypass sender proof
```

**`opaqueToken()` does not automatically enforce full DPoP/mTLS.** Appropriate integration/profile, binding metadata from AS, and request-specific validators are required. A failed sender proof **must not be downgraded to bearer-only**.

## 27. Using principal name in method security

Spring Security supports `@PreAuthorize` and expressions accessing `authentication` if method security is enabled:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

A method can require **both scope and object-level permission**:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderApplicationService {

  @PreAuthorize(
      "hasAuthority('SCOPE_orders.read') " +
      "and @orderAuthorization.canRead(#orderId, authentication)")
  public OrderDto read(String orderId) {
    // Lấy bản ghi sau khi policy đã kiểm tra trusted identity.
    return loadOrder(orderId);
  }

  private OrderDto loadOrder(String orderId) {
    // Minh họa: triển khai bằng repository/service thật trong ứng dụng.
    throw new UnsupportedOperationException("Example only");
  }
}
```

Bean `orderAuthorization` is a **custom application policy**, not a built-in Spring bean. This bean needs to:

1. Confirm `Authentication` belongs to the **right token profile/user-bound principal type**.
2. Check `iss`, tenant, and `sub` have trusted namespaces/sources.
3. Check the order belongs to the user/tenant or has valid delegation.
4. Do not just compare `authentication.name` against a user ID entered in query/body.
5. Deny cases missing required data or where AS/authorization dependencies are untrusted.

**Method security may use proxy interception**. With self-invocation in the same class, the annotation may not trigger as the author expects; test **actually at the service boundary**.

## 28. SecurityContext: within what request scope does the principal name exist?

In a Servlet Resource Server, Spring Security puts **Authentication** into **SecurityContext** after verifying the token. For stateless Bearer APIs, the context is normally used **within the current request**:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

Authentication currentAuthentication() {
  return SecurityContextHolder.getContext().getAuthentication();
}
```

**Do not create a static variable**:

```java
// SAI: dùng chung mọi request và mọi người dùng.
static String currentPrincipalName;
```

This can cause:

- Identity leaks between concurrent requests.
- Wrong subject when a thread pool reuses a worker.
- Difficult tracing when jobs/background handlers run without the same security context.
- Granting permissions based on the principal name **of the previous request**.

In **Servlet async / `@Async`**, you must use **SecurityContext propagation** mechanisms supported by Spring when the application truly needs to transfer context, and determine **what data is copied, for how long, and which permissions remain valid**.

In **WebFlux**, SecurityContext is passed via **Reactor Context**; do not arbitrarily read Servlet thread-local assuming the same principal is always present.

**SecurityContext is an execution context**, not a long-term source-of-truth database for identity. If an async job runs after the token expires/revokes, design **job permissions** separately rather than retaining an old Authentication indefinitely.

## 29. User-bound and service-bound: clearly design principal types

An API has both user Clients and batch services:

```text
User request:
  client_id = orders-web
  sub       = orders-user-7c2
  scope     = orders.read

Service request:
  client_id = nightly-exporter
  sub       = absent
  scope     = orders.export
```

Using a single `name` variable can make code wrong:

```java
// SAI: không phải mọi token đều gắn một người dùng cuối.
String userId = authentication.getName();
return getOrdersOwnedBy(userId);
```

A contract design may choose:

| Principal type | Primary identity | Required permission checks |
| --- | --- | --- |
| **USER** | `(trusted issuer, tenant/resource scope, sub)` | Scope, ownership/delegation, account/tenant policy |
| **SERVICE** | `(trusted issuer, client_id/service subject)` | Scope, workload policy, client authorization, resource policy |
| **DELEGATED SERVICE** if supported by profile | Both delegated actor and subject per contract | Scope, delegation chain, subject and actor checks |

Do not create a delegated identity from a Client-declared `X-Acting-User` header. All **actor/subject delegation metadata** must come from AS or a trusted mechanism, bound by aud/scope/time, and checked at RS.

**Client credentials flow does not automatically require `sub` under the same user rules**, so service-aware policies need to name/identify per the AS contract instead of forcing a String `userId` for every token.

## 30. Username changes, identity migration, and account linking

A user changes name, email, tenant membership, or migrates from an old issuer to a new issuer. If the business database uses `authentication.getName()`, key migration may be required.

Scenario:

```text
Old issuer:
  iss = https://auth-old.example.test
  sub = user-123

New issuer:
  iss = https://auth-new.example.test
  sub = customer-7c2
```

Do not infer `user-123 == customer-7c2` just because of matching email. A verified **account-linking/migration process** is needed to ensure the two references truly belong to the same authorized account.

A migration plan:

1. List **everywhere principal name is used as a key**: orders, billing, cache, audit, permissions.
2. Identify old/new namespaces and **authoritative mapping source**.
3. Ensure no **collisions** or reuse of subject IDs assigned to another user.
4. Migrate business IDs via **verified transactions/batches**, without modifying the token string.
5. Ensure old and new tokens are only accepted within a defined **trust window**.
6. Test that user A cannot view user B's data after migration.
7. Close trust of the old issuer/revoke appropriate grants, delete excess mappings per retention policy.

**Changing `username` or display name** should not entail changing business ownership keys if the architecture already uses stable subject references.

## 31. Logging principal names: convenient for debugging, but can create tracking IDs

Anti-pattern example:

```java
// KHÔNG KHUYẾN NGHỊ ghi mọi request với tên principal thô.
// log.info("user={} token={} uri={}",
//     authentication.getName(), rawAccessToken, request.getRequestURI());
```

Risks:

- `name` may be an **email or global subject**, leading to PII/correlation.
- `rawAccessToken` is a **usable credential** if still active.
- The URL may contain sensitive object IDs or query PII.
- A SIEM can **correlate multiple behaviors by stable subject** even after token expiration.

A more conservative event:

```json
{
  "event_id": "evt-4b7a",
  "request_id": "req-02d3",
  "issuer_ref": "primary-auth",
  "rs_ref": "orders-api",
  "route_template": "/api/orders/{id}",
  "decision": "denied",
  "reason_code": "OBJECT_NOT_ALLOWED"
}
```

If token correlation is needed for investigation, a **dedicated telemetry HMAC fingerprint** with a protected key and appropriate retention/ACL can be computed. However, **a stable fingerprint can still correlate behavior**, not absolute anonymity.

**Do not automatically use `Authentication.getName()` as a metric label** with unbounded cardinality. Log names only with clear purpose, access controls, and retention rules.

## 32. Where does opaque principal name differ from JWT principal name?

The same Controller can call `authentication.getName()`, but the **source building Authentication** differs:

| Characteristic | Opaque access token | JWS JWT access token |
| --- | --- | --- |
| Token verification | `OpaqueTokenIntrospector` asks AS | `JwtDecoder` checks signature and claims |
| Common name source | `sub` from introspection, depending on mapper | `sub` from verified JWT, depending on `JwtAuthenticationConverter` |
| Identity metadata | Returned by AS per disclosure policy | Claims embedded in token |
| Privacy | Random token string does not expose `sub` directly | JWS payload is readable even when signed |
| Revocation before `exp` | AS active state + cache lag | Needs additional state/revocation strategy |
| Name customization | Custom `OpaqueTokenIntrospector` / principal mapping | Custom JWT authentication converter |
| Namespace | Issuer/tenant/subject contract | Verified issuer/tenant/subject claims |

**Do not infer a validly signed JWT payload satisfies all permissions**: issuer, audience, expiry, scope, and object authorization still must be checked. Conversely, **opaque tokens do not guarantee anonymity** since AS/RS can map `sub`.

In Spring JWT Resource Server, the default principal name usually originates from JWT `sub`, though a converter can be configured to change the claim used as name. **Do not copy JWT principal converter config over to opaque introspector** as if they were the same API; they are two different verification paths.

## 33. Unit tests: enforce principal name equals `sub`, reject missing subject

Do not just test the final `Authentication.getName()`; directly test the **principal naming policy**. One approach is extracting the predicate/mapper into an easily unit-tested function.

Example HTTP-independent policy design:

```java
import java.util.Map;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

final class UserPrincipalNamePolicy {

  static String requireSubject(Map<String, Object> attributes) {
    Object value = attributes.get("sub");
    if (!(value instanceof String subject) || subject.isBlank()) {
      throw new BadOpaqueTokenException("Required user subject missing");
    }
    return subject;
  }
}
```

JUnit 5 test:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

class UserPrincipalNamePolicyTest {

  @Test
  void usesTrustedSubjectInsteadOfUsername() {
    String name = UserPrincipalNamePolicy.requireSubject(
        Map.of("sub", "orders-user-7c2", "username", "alice"));

    assertEquals("orders-user-7c2", name);
  }

  @Test
  void missingSubjectMustNotFallBackToEmail() {
    assertThrows(BadOpaqueTokenException.class,
        () -> UserPrincipalNamePolicy.requireSubject(
            Map.of("username", "alice@example.test")));
  }

  @Test
  void blankSubjectMustNotBecomePrincipalName() {
    assertThrows(BadOpaqueTokenException.class,
        () -> UserPrincipalNamePolicy.requireSubject(
            Map.of("sub", " ")));
  }

  @Test
  void rejectsUnexpectedSubjectType() {
    assertThrows(BadOpaqueTokenException.class,
        () -> UserPrincipalNamePolicy.requireSubject(
            Map.of("sub", 12345)));
  }
}
```

**This test only proves the naming policy**, not that `sub` came from a trusted AS, that the token is `active:true`, that audience/expiry are valid, or that the caller is permitted. Those require separate **contract/integration tests**.

## 34. MockMvc: testing principal name in Controller, while understanding limits

Spring Security Test has the **`opaqueToken()`** helper to simulate an authenticated opaque-token principal. Example **verifying Controller reads the right name**:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.test.web.servlet.MockMvc;

class IdentityProbeMvcTest {
  @Autowired MockMvc mvc;

  @Test
  void controllerReadsMappedPrincipalName() throws Exception {
    var principal = new DefaultOAuth2AuthenticatedPrincipal(
        "orders-user-7c2",
        Map.of(
            "sub", "orders-user-7c2",
            "iss", "https://auth.example.test"),
        List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));

    mvc.perform(get("/api/identity-probe")
            .with(opaqueToken().principal(principal)))
        .andExpect(jsonPath("$.principalName")
            .value("orders-user-7c2"));
  }
}
```

**This is an illustrative test snippet**, requiring `@SpringBootTest`/`@WebMvcTest`, `@AutoConfigureMockMvc`, a Controller returning JSON, and a **SecurityFilterChain** protecting the appropriate test route; it is not a standalone class guaranteed to run in every project.

**Important:** the `opaqueToken()` post-processor **may bypass real token extraction and HTTP introspection**. Thus this test only proves **the Controller uses the principal injected by the test**. It **does not prove** AS returns the right `sub`, the introspector wrapper sets the right name, audience/issuer are valid, or revoked tokens are blocked.

To verify the end-to-end process, you must **send a real HTTP `Authorization: Bearer ...` into the filter chain** connected to a mock/test AS introspection.

## 35. Integration test: from Bearer token to principal name and permissions

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP test client
    participant F as Spring Bearer filter
    participant I as Custom OpaqueTokenIntrospector
    participant A as Test Authorization Server
    participant Z as Object authorization
    T->>F: Authorization Bearer test-T1
    F->>I: Authenticate test-T1
    I->>A: POST /introspect
    A-->>I: active=true, iss, aud, sub, scope, exp
    I->>I: Validate contract, name=trusted sub
    I-->>F: OAuth2AuthenticatedPrincipal
    F->>Z: Authentication + name + authorities
    Z-->>T: API result hoặc access denied
```

An **AS–RS contract integration tests** suite should include:

| Test | Introspection / context | Expected result |
| --- | --- | --- |
| Valid user token | `active:true`, valid `iss`/`aud`/`scope`/`exp`, complete `sub` | `getName()` matches subject, API still checks owner |
| Another token same user | Different raw token but same `sub` | **Name may match**; validation/scope per token |
| User changes email | `sub` stays unchanged, `username`/email changes | Identity key does not change unexpectedly |
| Token missing `sub` on user API | `active:true`, no subject | Reject, do not fall back to `client_id` |
| Empty or wrong-type `sub` | `""` or number | Reject per naming contract |
| Machine-to-machine token | No user `sub`, valid Client identity | Only APIs with service principal policy handle it |
| Untrusted issuer | Same `sub`, different `iss` | Reject/isolate token identity |
| Wrong audience | Token meant only for billing | Do not create valid user authority at orders |
| Missing scope | Valid name but only `orders.write` | GET orders gets 403 when appropriate |
| Wrong order owner | Valid name and scope, another user's object | Business authorization denies |
| Different tenant | Same `sub` in another tenant | Cannot read cross-tenant data |
| AS returns `active:false` | Token revoked/expired | Do not use cached name to grant permissions |
| AS timeout/5xx | No trusted metadata | Fail closed, classify operational error |
| DPoP token missing proof | Same `sub` as valid user | Reject due to missing sender binding |
| Stale positive cache | Revoked after caching | Does not exceed approved revocation budget |
| User A migrates issuer | `sub` changes namespace | Only link identity when mapping is approved |
| Unauthorized introspection caller | Wrong/unauthorized RS credential | Do not disclose user metadata or allow through |

**Distinguish results across layers:**

1. **Resolver test** — Bearer credential extracted from the right header.
2. **Introspector/contract test** — AS returns status/metadata, name mapping is right.
3. **Spring authentication test** — `Authentication.getName()`/authorities have right values.
4. **Business authorization test** — principal has permission for the **specific record**.
5. **System/proxy test** — TLS, AS caller secret, issuer routing, cache, and logs are right.

Do not use `@WithMockUser` to conclude a real opaque token is properly verified; `@WithMockUser` simulates a **different authentication type**, useful in some unit tests but unable to verify the introspection contract.

## 36. Case study: two Resource Servers with different principal names for the same user

An enterprise uses:

- AS `https://auth.example.test` issuing **opaque access tokens**.
- Client `shop-mobile` calling **orders-api** and **billing-api**.
- `orders-api` only needs to know a subject reference to check order ownership.
- `billing-api` only needs a subject reference for invoices.
- Centralized SIEM should not join full user history across all services without purpose.

### Initial design

AS returns metadata:

```text
orders-api introspection:
  sub = user-global-123
  email = alice@example.test

billing-api introspection:
  sub = user-global-123
  email = alice@example.test
```

Both RSs use `authentication.getName()` as a global ID. Risks:

- Staff with log access can easily **correlate behavior** across purchases/payments.
- `email` is propagated to multiple unnecessary systems.
- If developers assume a global name is enough, it is easy to forget **audience, scope, tenant, and object-level authorization**.

### Design with subject partitioning

AS provides Resource-Server-specific pseudonyms:

```text
AS internal user = internal-29e6

orders-api:
  iss  = https://auth.example.test
  aud  = https://orders-api.example.test
  sub  = orders-user-7c2
  scope = orders.read

billing-api:
  iss  = https://auth.example.test
  aud  = https://billing-api.example.test
  sub  = billing-user-b52
  scope = billing.read
```

The orders team only has permission to view the **orders subject ↔ order owner mapping**, and the billing team has its own mapping. Only AS or an authorized identity correlation service may link them when truly needed.

**Renaming the principal is not enough** if AS still returns the global `sub`/email in metadata and logs record those fields. Privacy controls must apply **from AS disclosure policy, mapping, caching, and observability**.

### A properly denied request

Token introspection for orders:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read",
  "sub": "orders-user-7c2",
  "exp": 1893456000
}
```

Request to read order 42 belonging to `orders-user-88a`:

```text
Token active:                 PASS
Issuer/audience:              PASS
Scope orders.read:            PASS
Principal name:               orders-user-7c2
Order owner:                  orders-user-88a
Object authorization:         DENY
```

This is an important example: **the principal name is authenticated and scope is valid, yet there is still no permission to read the specific record**.

## 37. Pre-production principal name review checklist

| Check | Expected evidence |
| --- | --- |
| Where does `getName()` come from? | Introspector/principal mapper description and test |
| Does AS provide `sub` per user-bound contract? | RFC 7662 contract test |
| Does AS distinguish user and service principals? | Client credentials/profile tests |
| Are `username` and email used as owner keys? | Database schema/business policy review |
| Does identity namespace include issuer? | Cross-issuer collision test |
| Does identity namespace include tenant/resource scope when needed? | Cross-tenant tests |
| Is the subject pseudonym stable within RS scope? | Tests across multiple token issuances |
| Is reusing a subject ID assigned to another person prevented? | Identity lifecycle/migration policy |
| Are `active` and expiry checked? | Invalid/expired/revoked token integration tests |
| Are issuer/audience checked accurately? | Wrong issuer/audience negative tests |
| Are scopes properly mapped to `SCOPE_*`? | Route authorization tests |
| Are there object ownership and delegation checks? | Negative tests with another user's order |
| Does missing/wrong-type subject fail closed? | Introspection contract tests |
| Is cache keyed by token + trust context, not just `sub`? | Cache key/revoke tests |
| Does AS outage fall back to a fake principal? | Fault injection, fail-closed tests |
| Do DPoP/mTLS check sender proof? | Binding and anti-downgrade tests |
| Do principal names/PII appear excessively in logs? | APM/SIEM/proxy trace review |
| Is `Authentication` stored in static/long-lived async? | Concurrency/context propagation tests |
| Can method security be bypassed by self-invocation? | Proxy/interception tests |
| Are name mapping tests run on Spring version/impl changes? | Regression suite on upgrade |
| Is correlation evaluated when adding a new RS/issuer? | Privacy review and trust contract |

Each PASS item needs **actual test or implementation evidence**, not just relying on calling the right Spring API names.

## 38. Common misconceptions

1. **"`Authentication.getName()` always returns the user's email."** No: it is usually a subject reference/string defined by the mapper.
2. **"The principal name is the access token."** False: the token is a credential; the name is the authenticated identifier per model.
3. **"Opaque tokens can be Base64-decoded to get the name."** Not if opaque is truly a random reference.
4. **"`sub` is an RFC 7662 field that is always mandatory."** No: `active` is mandatory, `sub` is optional per the RFC.
5. **"If `sub` is missing, just use `username` or email."** Not if the identity contract does not allow it.
6. **"If `sub` is missing, every token is invalid per OAuth."** No: machine-to-machine tokens may use a different profile.
7. **"`client_id` is always the end user's name."** False: that is the OAuth Client identity.
8. **"Two issuers returning `sub=42` must be the same person."** False: issuer namespaces differ.
9. **"Same principal name means all access tokens have the same permissions."** False: scope/audience/expiration are per-token.
10. **"A stable principal name proves the token has not been revoked."** False: status is provided by AS/validation.
11. **"`SCOPE_orders.read` is a type of principal name."** No: that is a Spring GrantedAuthority.
12. **"Having `orders.read` allows reading every order."** No: owner/tenant/delegation policies are required.
13. **"`authentication.name` can be used as a global database key without issuer."** Not in multi-issuer/trust domain systems.
14. **"Display name can be used to grant permissions since the user sees it in the UI."** False: not stable identity evidence.
15. **"Changing the principal name in the Controller is enough to change issuer trust."** No: trust and validation are at the AS–RS layer.
16. **"Using email as the principal name carries no privacy risk because the user knows their own email."** False: logs and downstream services can link and expose it.
17. **"Pairwise `sub` exists automatically in every OAuth introspection."** No: requires AS profile/mapping.
18. **"Spring `opaqueToken()` always checks `aud` properly for every API."** No: requires application-specific contract/validator.
19. **"A custom introspector is allowed to add scopes to make production demos convenient."** No: easily causes unauthorized privilege escalation.
20. **"A principal name from `@WithMockUser` proves a real opaque token was introspected."** No: that is a test fake Authentication.
21. **"`opaqueToken()` post-processor always calls the test AS."** No: it may bypass HTTP introspection.
22. **"On AS timeout, use the previous request's principal name for the current request."** False: auth bypass and cross-request leak.
23. **"SecurityContext is a permanent identity store."** No: it is the authentication context at processing time.
24. **"DPoP/mTLS do not need checking because `getName()` already matches."** False: sender-binding is independent.
25. **"Putting the raw token as the principal name improves auditing."** False: exposes the bearer credential.
26. **"JWT and opaque both have principal names, so their validators are identical."** No: JWT decoder and introspector take different verification paths.
27. **"A pseudonymous principal name is always completely anonymous."** False: can be joined with other sources.
28. **"One successful owner check can be cached permanently per user."** No: permissions can change.

## 39. Self-check questions

1. In Spring Security, how do principal and principal name differ?
2. How are `Authentication.getName()` and `OAuth2AuthenticatedPrincipal.getName()` typically related with opaque tokens?
3. How does `principal.getAttribute("sub")` differ from `principal.getName()` in the case of a custom name?
4. What roles do `active` and `sub` have in RFC 7662? Which field is mandatory?
5. When AS only returns `client_id`, how should RS handle a user-bound API?
6. When AS returns a `client_credentials` token, must there be a user `sub`?
7. Why are `username`, email, and display name usually unsuitable as long-term identity keys?
8. Where do `client_id` and `sub` differ in a user-bound grant?
9. Why is two issuers both returning `sub="user-42"` not enough to treat them as one person?
10. What kind of bugs does a tenant/resource-specific namespace help prevent?
11. How do you use resource-specific pseudonyms while maintaining stable object authorization?
12. Why does pseudonymization not equal absolute unlinkability?
13. If the same principal receives two tokens with different scopes, do they have the same permissions?
14. Is `SCOPE_orders.read` a name, role, or GrantedAuthority?
15. What does `hasAuthority("SCOPE_orders.read")` protect and what does it not protect?
16. In a Service, why check `issuer, tenant, subject` instead of just `authentication.name`?
17. When should `OpaqueTokenIntrospector` be customized to choose the principal name?
18. If a custom mapper encounters a blank `sub`, why shouldn't it return a fallback `username`?
19. In the custom introspector example, what is the significance of preserving `fromAs.getAuthorities()`?
20. If a token is `active:true` but `aud` is not for orders-api, what must be done?
21. Why should RS not use the raw token or token hash as the user principal name?
22. How can refresh tokens change the raw access token while keeping the same `sub`?
23. What bugs are caused by caching introspection by `sub` instead of raw token/HMAC?
24. When AS times out, why can't permissions be granted solely from the principal name?
25. What additional conditions do DPoP and mTLS enforce beyond having a principal name?
26. Why is thread-local SecurityContextHolder not the place to store the current user for all async jobs?
27. Outline a migration plan between two issuers without misassigning orders.
28. What does Spring Security Test's `opaqueToken()` prove and not prove?
29. What needs to be tested to ensure AS returns `sub` and the custom mapper produces the right `getName()`?
30. In the orders/billing case study, why do different pseudonyms at two RSs reduce correlation without eliminating all privacy risks?

## 40. Hands-on exercise: designing principal names for a multi-tenant system

Design a **Spring Boot orders-api** using **opaque OAuth 2.0 access tokens** with the following requirements:

- AS `https://auth.example.test` provides introspection per RFC 7662.
- User requests have a stable `sub` scoped to `orders-api`; service requests have a clearly classified `client_id`.
- `GET /api/orders/{id}` requires scope `orders.read`, issuer/audience/expiry, and order/tenant permission.
- Two tenants can contain the same subject string, but must not read each other's data.
- AS can revoke access tokens; RS uses a positive introspection cache with a bounded TTL.
- A user changing email must not lose permissions on valid orders.
- If AS fails or `sub` is missing for a user-bound route, the request must not proceed.
- Logs do not contain raw tokens/emails, and do not create global tracking identifiers unless needed.

Deliverables:

1. **Diagram** from Bearer request → introspection → `OAuth2AuthenticatedPrincipal` → `Authentication.getName()` → business authorization.
2. An **identity contract** describing `issuer, tenant namespace, subject/user/service principal, aud, scope, exp`.
3. Example **Spring `SecurityFilterChain`** and custom `OpaqueTokenIntrospector` choosing the principal name per contract.
4. **Composite identity key** model for the orders database, not just bare `sub` or email.
5. **Negative tests** for duplicate `sub` across tenants/issuers, missing `sub`, wrong audience, missing scope, and revoked tokens.
6. **Integration tests** going through real test AS introspection, not just fake principals in MockMvc.
7. Design for **cache TTL/revocation and AS outage fail-closed**.
8. **Privacy** assessment when using global vs resource-specific principal names, including logs/APM.

**Passing criteria:** **Principal name comes from a verified source, is appropriately scoped and stable, and contains no unnecessary credentials/PII**. RS still checks **active, issuer, audience, scope, expiration, sender-binding when present, and object-level authorization**, without mixing user/service subjects or tenants, and without abusing the principal name as sole authorization proof.

**Remember:** In a **Spring Security Resource Server using OAuth 2.0 opaque access tokens**, the **principal name** is the identifier string provided by `Authentication.getName()`/`OAuth2AuthenticatedPrincipal.getName()` **after the token is verified**. The name typically originates from **`sub` in RFC 7662 introspection metadata if provided by AS**, or from a **configured principal mapping policy**; it is **not by default an email, username, `client_id`, or raw Bearer token**. You must understand **issuer/tenant/resource namespaces, user vs service principals, stability, and linkability**, while separating **principal name** from **`GrantedAuthority`/scope**. Even when the name is authenticated, RS must still check **`active`, issuer, audience, scope, expiration, sender binding when applicable, token revocation/caching, and record-level permissions**; when evidence is missing or AS is unavailable, **fail closed**. **The principal name helps the application know which subject it is handling; it does not decide on its own what that subject is allowed to do.**

# When a Custom Introspector Is Needed

## 1. Architecture question: the default already works, should we write a custom one?

Suppose `orders-api` is written with **Spring Boot / Spring Security** and accepts an **opaque access token** issued by an Authorization Server (AS):

```http
GET /api/orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_T1
Accept: application/json
```

The Resource Server (RS) must check that the token is active, intended for the right API, has the `orders.read` scope, and that the caller is authorized to view order 42. Spring Security comes with **`OpaqueTokenIntrospector`** and **OAuth 2.0 Resource Server** integration to call **RFC 7662 introspection**, without needing to write an HTTP request from scratch.

However, there are situations such as:

- The AS returns `active:true`, but the token is intended for **`billing-api`**, not `orders-api`.
- The RS has a contract requiring `iss`, `aud`, `exp`, but the AS omits them.
- The AS returns scopes in a custom format/profile, or the principal name needs a clear namespace.
- The application needs to restrict metadata, limit the time spent calling the AS, or cache results within a revocation budget.
- Multiple issuers/tenants require different trust policies.

At that point, the development team often asks: **“Do we need a custom introspector?”** The right answer is **only customize when there is a verification or metadata-mapping requirement that the default integration cannot satisfy**, and choose the **right layer** to intervene.

The lesson **“When a Custom Introspector Is Needed”** belongs to the **Custom introspector** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The module aims to understand opaque tokens and JWTs, introspection, scope/audience/expiration, revocation, caching, and fault tolerance. This lesson is a **decision guide** before writing a custom `OpaqueTokenIntrospector`, not advice to write a custom one for every API.

> **Early conclusion:** **Prefer default configuration + a clear AS–RS contract.** When custom logic is needed, prefer a **decorator wrapping a trusted introspector** rather than replacing the entire RFC 7662 client and token validation. **Do not put per-record authorization into the introspector**.

## 2. Three questions to answer before customizing

| Question | If the answer is... | Preferred action |
| --- | --- | --- |
| **What functionality is missing?** | Only the URI and credentials to call introspection | Use the built-in Spring Boot configuration |
| **Does the needed logic depend on token metadata or a specific HTTP request?** | Issuer/audience/exp/claim mapping | Consider an `OpaqueTokenIntrospector` decorator |
| **Does the logic depend on order ID, the record's tenant, HTTP method, DPoP proof, or peer certificate?** | Request/business-data-dependent decisions | Place it in request validation, authorization, or the sender-proof layer |

Placing logic in the wrong layer can create bugs:

- **Resolver:** only extracts the Bearer credential from the request; it does not know the `sub` or scope of an opaque token.
- **Introspector:** verifies the token and translates **authoritative metadata** into principal/authorities.
- **Authorization:** checks route, scope, ownership, tenant, delegation, and the specific action.
- **HTTP client/transport:** manages TLS, timeout, retry, and RS authentication when querying the AS.
- **Cache/revocation:** holds verification snapshots within state, clock, and SLO limits.

One requirement may involve **multiple layers**, but each layer should perform **its proper responsibility**, avoiding combining them into a single custom class that is hard to test.

## 3. Standard Spring Resource Server flow with an opaque token

```mermaid
flowchart TD
    C[OAuth Client] -->|Authorization Bearer T1| F[BearerTokenAuthenticationFilter]
    F --> B[BearerTokenAuthenticationToken]
    B --> M[AuthenticationManager]
    M --> P[OpaqueTokenAuthenticationProvider]
    P --> I[OpaqueTokenIntrospector]
    I -->|RFC 7662 introspection, caller credential| A[Authorization Server]
    A -->|active + metadata| I
    I --> U[OAuth2AuthenticatedPrincipal]
    U --> T[BearerTokenAuthentication]
    T --> S[SecurityContext]
    S --> Z[Scope, route và object authorization]
    Z --> O[Controller/service]
```

In Spring Security **Servlet 6.x**, `BearerTokenAuthenticationFilter` typically uses `BearerTokenResolver` to extract the token and pass it to `AuthenticationManager`. For opaque tokens, a provider uses `OpaqueTokenIntrospector` to check the token and create an **`OAuth2AuthenticatedPrincipal`** containing attributes and authorities.

Example **AS response**:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "sub": "orders-user-7c2",
  "scope": "orders.read",
  "exp": 1893456000
}
```

**When to customize?** If you want to enforce `iss`, `aud`, `exp`, and a custom-contract principal name, that is logic **on post-introspection metadata**; a decorator is a reasonable choice.

**When not to customize?** If you want to know whether a user is allowed to read **order 42**, do it in **business authorization**, not token introspection.

## 4. When is the default configuration enough?

A straightforward application with a trusted AS introspection endpoint, client permissions managed at the AS, a matching metadata contract, and **no custom mapping/validation needed**:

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

Combined with a `SecurityFilterChain`:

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
class OrdersSecurityConfig {
  @Bean
  SecurityFilterChain ordersSecurity(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()))
        .build();
  }
}
```

**Conditions for applying this example:**

1. The target is **Spring Boot 3.x / Spring Security 6.x Servlet MVC**, not mistakenly using the WebFlux API.
2. The API is genuinely **stateless relying only on the Bearer header**. If there is a cookie/session/BFF, **do not mechanically disable CSRF**.
3. The RS `client-secret` credential is injected securely via a secret manager; do not commit literals.
4. Requests outside `/api/**` must have an **appropriate security chain/policy** to avoid unprotected paths.
5. **Issuer/audience, required metadata, sender-binding, and object-level permissions** still need to be evaluated. Do not assume all policies are checked just because Spring defaults are used.

With an **AS that scopes introspection to the proper RS caller/audience** and returns the proper metadata, most basic needs can be solved through **configuration + route authorization + business checks** without rewriting `OpaqueTokenIntrospector`.

## 5. Decision tree: choose default, decorator, or another extension?

```mermaid
flowchart TD
    A[Có yêu cầu mới liên quan xác minh opaque token?] -->|Không| D[Giữ Spring default + contract tests]
    A -->|Có| B{Yêu cầu thuộc tầng nào?}
    B -->|Bearer nằm ở header khác| R[BearerTokenResolver + proxy trust review]
    B -->|AS URI, TLS, credential, timeout| H[Config hoặc HTTP client customization]
    B -->|Metadata issuer/aud/exp/subject/scope| C[Decorator OpaqueTokenIntrospector]
    B -->|Quyền đọc order/tenant cụ thể| Z[AuthorizationManager/method/business policy]
    B -->|DPoP proof, peer certificate| P[Sender-constrained authentication verifier]
    B -->|Lỗi AS nonstandard metadata| N[Ưu tiên sửa AS contract; adapter nếu buộc phải tương thích]
    C --> T[Negative tests + AS contract tests]
    H --> T
    Z --> T
    P --> T
    N --> T
```

**Core decision question:** *Can this logic be verified completely from only the token string and trusted metadata returned by the AS, without needing a business record or specific HTTP request?* If yes, a custom introspector may be appropriate. If not, place the logic in the **layer that has full context**.

Do not customize just because Spring generates a `principal.getName()` that is not a pretty username for UI display. Perhaps the UI should fetch an **authorized profile** rather than altering the identity used for authorization.

## 6. Matrix: when should and shouldn't you customize?

| Need | Should you customize introspector? | Appropriate solution |
| --- | --- | --- |
| Only configure `/introspect` URI/Client secret | **No** | Spring Boot properties |
| API needs to check `aud=orders-api` | **Maybe** | Decorator checking audience, AS caller policy |
| Only accept issuers in allowlist | **Maybe** | Decorator or validator on verified metadata |
| Contract requires `exp`, `nbf`, token type | **Maybe** | Decorator checking claim/time/type explicitly |
| Rename principal from trusted subject reference | **Maybe** | Tested principal mapping |
| Map valid scopes to Spring authorities | **Maybe** | Policy-based mapping decorator, no self-elevation |
| Is `orders.read` allowed to read order 42? | **No** | Business/method/object authorization |
| Verify DPoP `htm`/`htu`/`jti` per request | **Not enough** | Request-bound DPoP proof validator |
| Verify peer mTLS cert matches `cnf` | **Not enough** | TLS/request layer and token binding validator |
| Reduce AS wait timeout | **May need custom HTTP client** | Timeout/connection pool/retry at the right layer |
| Caching introspection with TTL/revoke budget | **Maybe** | Cache decorator + invalidation, do not fail open |
| AS returns non-standard schema | **Last resort** | Prefer fixing AS; adapter with contract and negative tests |
| Tokens have different issuer/tenant scopes | **Maybe**, but hard | Trusted routing + per-issuer introspector/trust policy |
| Audit must not log raw Bearer token | **Not necessarily** | Gateway/HTTP-client logging/telemetry redaction |
| Switch opaque to JWT | **No** | `JwtDecoder` + JWT validators; change trust model |

A single requirement may involve multiple factors. For example, **multi-issuer + cache + DPoP** is an entire authentication system, **not solvable with just `introspect(String token)`**.

## 7. RFC 7662 and the AS–RS contract: what is required?

**RFC 7662** defines the introspection response. In a successful introspection response, the **`active` field is required**. Fields like `scope`, `client_id`, `username`, `sub`, `aud`, `iss`, `exp`, `iat`, `nbf`, `token_type` are **optional according to the standard**.

Example:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_T1&token_type_hint=access_token
```

```json
{
  "active": true,
  "client_id": "orders-mobile",
  "scope": "orders.read",
  "sub": "orders-user-7c2",
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "exp": 1893456000
}
```

**An AS–RS contract may additionally require** mandatory fields for a specific Resource Server. For example, `orders-api` needs `iss`, `aud`, `exp`, and `scope` to make trust/routing decisions. In that case, **missing any required field is a verification failure under the contract**, even though RFC 7662 does not require every AS to return them.

**Must NOT:**

- Treat HTTP 200 as a valid token if the body is `{"active":false}`.
- Turn `active:false` into `active:true` when `exp` has not expired.
- Infer `aud=orders-api` simply because the RS is sending the introspection.
- Use `token_type_hint` as proof that the token is the right type; it is only a **hint** to the AS.
- Fill in `sub`/`scope` from the request if the AS does not return them.

**When to customize?** When Spring's default does not enforce the **RS's required metadata contract and custom validators**; customization must **tighten acceptance**, not add unsourced permissions.

## 8. Case 1 — Enforcing issuer and audience

A token may be active at the AS but issued for **another resource**:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://billing-api.example.test"],
  "scope": "billing.read",
  "sub": "customer-42",
  "exp": 1893456000
}
```

`orders-api` **must not** accept this token, even if `sub` is a user that exists in the order database.

A **decorator introspector** is suitable to:

1. Require `iss` to belong to the **issuer allowlist/trust config**.
2. Require `aud` to contain the exact configured resource identifier.
3. Require `aud` and `iss` to be of the data types allowed by the AS–RS contract.
4. Reject when fields are missing, with no fallback from the raw token.
5. Test with a **`billing-api`** token and a forged issuer sharing the same `sub`.

**The AS should also restrict introspection metadata per caller**, so an RS cannot view the state of tokens intended for other resources. **The RS should still enforce its own policy** instead of relying solely on AS configuration correctness, especially when multiple issuers/resources share an endpoint.

## 9. Case 2 — Checking expiration, not-before, and clock skew

Some RSs have a contract requiring explicit checks on `exp` or `nbf` from introspection metadata:

| Field | Meaning | Typical rule without leeway |
| --- | --- | --- |
| `exp` | Expires at Unix timestamp | Token expired if `now >= exp` |
| `nbf` | Not valid before Unix timestamp | Token not yet valid if `now < nbf` |
| `iat` | Token issuance time | Not automatically a before/after validity condition |
| `expires_in` | Relative TTL in a grant's token response | Does not replace introspection's absolute `exp` |

`exp`/`nbf` are NumericDate-like metadata per RFC 7662 and referenced definitions; they can be numeric timestamps depending on the profile. Java/Spring may convert them into **`Instant`** in principal attributes; **check the runtime type for your exact version/implementation**.

**Clock skew** must be handled explicitly:

- Synchronize AS/RS clocks using appropriate NTP/chrony/PTP.
- Leeway (if permitted) must be **small, justified, and applied consistently**.
- **Do not mechanically add 5 minutes for every token**, especially when strict expiry / revocation budgets are short.
- Do not use local clock leeway to **override `active:false`** returned by the AS.
- Positive introspection caches must have a **TTL smaller than the remaining token lifetime and the revocation staleness budget**.

**When to customize?** When the RS has stricter timestamp requirements than the default and must verify **a specific metadata contract**. **Do not customize to extend expired tokens just because a Client's clock is skewed**.

## 10. Case 3 — Principal name and subject identity policy

Spring typically maps `sub` from introspection metadata to the principal name when provided. However, **the principal name is not automatically an email**, is not a global user ID, and is not necessarily present for service tokens.

Example:

```json
{
  "active": true,
  "sub": "orders-sub-7c2",
  "client_id": "orders-mobile",
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read"
}
```

Custom principal mapping should be used when:

- A user-bound API **requires `sub` to be a non-blank String**.
- An AS returns a subject in a custom profile that needs to be converted into a **resource-scoped pseudonym** via an authorized mapping.
- It is necessary to explicitly distinguish **user principal** and **service principal**.
- The system needs to prevent **issuer/tenant subject collision** and enforce a trusted identity mapping policy.

Do not customize solely to make `getName()` human-readable for display: the UI can fetch the **display name from an authorized profile channel**, while the principal name should be stable, properly namespaced, and avoid exposing unnecessary PII.

**Note:** For `client_credentials`, the AS may not return a user `sub`. Do not default to assigning `client_id` as a user subject; if the application supports service principals, build a **separate principal type/contract**.

## 11. Case 4 — Mapping scopes and GrantedAuthority

For opaque tokens, Spring typically maps scopes from introspection into **`GrantedAuthority`** instances prefixed with `SCOPE_`:

```text
RFC 7662:
  scope = "orders.read orders.write"

Spring:
  SCOPE_orders.read
  SCOPE_orders.write
```

When an AS uses scope names from a legacy profile or the system needs to **downscope** at the RS, authorities can be customized:

- Only map scopes **actually granted by the AS** for the right issuer/audience.
- Can **filter down** authorities per RS policy (e.g., the RS only uses `orders.read`).
- Can map to an **application authority** if there is a tested mapping table, without inferring wildcards/hierarchies.
- Do not add `ROLE_ADMIN` or `SCOPE_orders.write` just because the principal is named `admin` or the Client requested that scope.

Incorrect example:

```java
// SAI: token active bất kỳ đều trở thành writer.
// authorities.add(new SimpleGrantedAuthority("SCOPE_orders.write"));
```

**When not to customize?** When you only need `hasAuthority("SCOPE_orders.read")`, **default mapping + request authorization** is usually sufficient. **Do not put ownership/order permissions into authority mapping**, because they vary per request/resource.

## 12. Case 5 — Enforcing token type, Client, or grant policy

An AS may use introspection for multiple token types or multiple Clients:

```text
access token dùng cho orders-api
access token dành cho billing-api
refresh token của Client
token dùng cho internal service
```

If the AS only returns `{"active":true}` without properly distinguishing token type/audience, the RS faces the risk of **token type confusion**, such as a refresh token being presented as a Bearer access token.

An RS may additionally require:

| Condition | Trusted source | Reason |
| --- | --- | --- |
| `token_type` has an allowed value per AS contract | Introspection metadata | Block wrong token type if the profile uses that field |
| Token is actually an **access token** | AS state and caller/resource policy | Do not accept refresh tokens at a business API |
| `client_id` belongs to an allowed policy | AS metadata | Only allow Clients authorized for the resource |
| `aud` contains the current resource | AS metadata | Block tokens used against the wrong API |
| `scope` contains route requirements | AS grant state | Do not self-expand grants |
| Grant/account is still active | AS/token state | Handle system-wide lock/revoke policies |

**`token_type_hint=access_token` is not proof of token type verification**. A Client can send a wrong hint; the AS must verify token state or authoritative metadata.

**When to customize?** If the contract mandates checking `client_id`, `token_type`, or a security epoch that Spring's default does not check, a decorator may be appropriate. If source metadata is missing, **fix the AS contract or reject the token**, do not guess from the token string.

## 13. Case 6 — AS returns proprietary or non-RFC-compliant metadata

A legacy AS may return:

```json
{
  "active": true,
  "permissions": ["READ_ORDERS"],
  "user_ref": "legacy-42",
  "tenant_ref": "tenant-7"
}
```

This is an **application extension schema**, not a replacement for RFC 7662 fields if the contract requires `scope`, `sub`, `iss`, `aud`, or `exp`. Distinguish carefully:

1. **Can the AS be modified?** Prefer updating the endpoint/adapter at the AS to return metadata with a stable contract.
2. **Cannot modify the AS?** You can build an adapter that only accepts vetted extensions and **converts them into an explicit internal model**.
3. **Are the extensions genuinely verified by the AS and bound to the token/grant and audience?** If not, **do not use them to grant permissions**.
4. **Do multiple RSs receive different levels of metadata?** The AS should enforce disclosure authorization, not return full profiles to every caller.
5. **Is there migration/versioning?** The adapter should have versioning, tests, and a deprecation/removal date.

**Do not “normalize” by filling every missing field with permissive defaults**:

```text
if aud missing: assume current resource       # SAI
if scope missing: add all configured scopes    # SAI
if sub missing: use user_id in HTTP header      # SAI
if active missing: assume true                  # SAI
```

According to RFC 7662, `active` **must appear in a successful response**. If this field is missing, treat the response as failing the contract, do not convert it to active. If the AS has a completely different schema, define an **explicit custom protocol**, and do not call it RFC 7662 compliant when it is not.

## 14. Case 7 — Multiple issuers, tenants, and Resource Servers

A multi-tenant model may have:

```text
Tenant A -> Issuer A -> /introspect A
Tenant B -> Issuer B -> /introspect B
orders-api -> tin cả hai theo policy
```

With opaque tokens, the token string **does not carry reliably readable issuer information**. Therefore, a single custom introspector passed **`introspect(String token)`** usually **lacks sufficient request context to safely select an issuer by HTTP host or tenant**.

Some architectural options:

- Each ingress/tenant resource context is **routed by a trusted system** to an authentication manager/introspector dedicated to a configured issuer.
- Use Spring Security's **`AuthenticationManagerResolver`** mechanism at the right layer when selecting a manager per request.
- Have a **trusted AS/broker** in front to route opaque tokens by state, with an explicit caller/resource policy.
- If there is a shared introspection endpoint, the AS can verify the token and return `iss`/`aud`; the RS continues checking the allowlist.

**Do not take `iss` from a raw opaque token, query param, or unverified Client header to construct an introspection URL**. This can cause **SSRF, token exfiltration, and trust confusion**.

**When to customize?** When multi-issuer routing/trust policy is genuinely complex and cannot be solved by configuring chains/managers; even then, place **request-specific routing in a layer with request context**, rather than cramming everything into an introspector that only receives a token string.

## 15. Case 8 — Resource-specific introspection and metadata disclosure

Two Resource Servers sharing an AS:

```text
orders-api -> cần active, aud, scope, sub, exp
billing-api -> cần active, aud, scope, billing-sub, exp
```

The AS can **authenticate the caller and restrict response metadata per RS**, preventing `orders-api` from learning unnecessary subject/billing metadata.

A custom introspector at the RS can enforce:

- **Field allowlist** when creating principal attributes.
- Blocking metadata **not belonging to the resource**.
- Choosing a **resource-specific pseudonym principal name** if issued by the AS under the contract.
- Retaining fields needed for **sender binding, expiry, issuer/audience, scope**.

However, **filtering after receiving the response** does not undo the fact that the AS **already disclosed the data to the RS**. Limiting disclosure must start at the **AS introspection caller policy** and TLS/IAM channels; RS filtering is only an **additional defense layer**.

Do not strip `cnf` just because it is not a scope: if the token is DPoP/mTLS-bound, the RS needs the binding metadata to verify the request. Data minimization must be **minimal yet sufficient for security**.

## 16. Issues that should NOT be handled by a custom introspector

To decide properly, exclude requirements **outside token introspection**:

| Requirement | Why it does not belong in `OpaqueTokenIntrospector`? | Better place |
| --- | --- | --- |
| Finding tokens in URL, cookie, or another header | That is **HTTP credential extraction** | `BearerTokenResolver` and gateway policy |
| Blocking GET on someone else's order 42 | Depends on record and user/tenant entitlement | `AuthorizationManager`, method/service policy |
| Rate limiting by IP/session | Depends on request/network context | Gateway/API rate limiter |
| CSRF protection for cookie-based apps | Unrelated to token metadata | Spring CSRF/session architecture |
| Checking CORS origin | Browser/network policy | CORS configuration and API auth |
| Verifying DPoP proof `htm`, `htu`, `jti` | Needs method, URL, proof, replay state | DPoP-aware request authentication |
| Verifying mTLS peer certificate | Needs authenticated TLS channel | TLS layer and binding validator |
| Returning display name for the UI | This is profile presentation data | Authorized Profile/UserInfo API |
| Minting new access/refresh tokens | RS is not the AS token endpoint | OAuth Client + Authorization Server |
| Revoking tokens | Mutates token/grant state at the AS | RFC 7009/revocation control plane |
| Counting business quota per tenant | Needs domain state and transaction consistency | Business authorization/quota service |

**Security rationale:** An `OpaqueTokenIntrospector` has the primary signature `introspect(String token)`. It does not inherently see the **HTTP method, path, target object, live DPoP proof, or peer certificate**. If a check needs that data which the introspector layer does not receive, a self-declared “shortcut” via headers can create an **authorization bypass**.

## 17. Preferred design: decorator instead of replacing all HTTP introspection

Recommended pattern:

```mermaid
flowchart TD
    F[Spring Resource Server Filter] --> C[Custom policy decorator]
    C --> D[Trusted Spring opaque introspector delegate]
    D --> A[AS introspection endpoint]
    A --> D
    D -->|Validated metadata/principal| C
    C --> V{Issuer/aud/exp/sub contract OK?}
    V -- No --> X[Reject token]
    V -- Yes --> P[Mapped principal + original/restricted authorities]
    P --> R[Route/method/object authorization]
```

A decorator helps:

1. Keep **HTTP request formatting, Client authentication, RFC 7662 parsing** in the existing library.
2. Add **an RS's invariants** in one easy-to-test place.
3. Reject missing/invalid data **without modifying the raw token or fabricating claims**.
4. Reuse **authorities from verified metadata**.
5. Separate **transport failures** from **token policy violations** more clearly when designing error handling.

**Do not hand-roll a RestTemplate call that always returns `DefaultOAuth2AuthenticatedPrincipal` with `active=true` by default**, as that easily misses introspection caller authentication, HTTP error handling, schema validation, TLS, and authorization.

There are still cases requiring a brand-new introspector implementation, such as when the AS uses **an organization-vetted proprietary opaque token verification mechanism** or an internal broker with a different contract. Even then, **equivalent invariants** must be proven, not just “the API returns JSON so it's fine”.

## 18. Java example: decorator checking issuer, audience, exp, and subject

The example uses **Spring Boot 3.x / Spring Security 6.x Servlet**; API/constructor adjustments may be needed when upgrading versions. `NimbusOpaqueTokenIntrospector` is available in many Spring Security 6.x versions; newer implementations may provide a builder or replacement class. What matters is the **pattern and contract**, not permanent dependence on a single constructor.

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
class OrdersOpaqueTokenPolicyConfiguration {

  @Bean
  OpaqueTokenIntrospector policyOpaqueTokenIntrospector(
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
          String introspectionUri,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
          String clientId,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
          String clientSecret) {

    OpaqueTokenIntrospector delegate =
        new NimbusOpaqueTokenIntrospector(
            introspectionUri, clientId, clientSecret);

    String expectedIssuer = "https://auth.example.test";
    String expectedAudience = "https://orders-api.example.test";
    Clock clock = Clock.systemUTC();

    return rawToken -> {
      // Giao active/HTTP introspection cho delegate đáng tin.
      OAuth2AuthenticatedPrincipal validated = delegate.introspect(rawToken);
      Map<String, Object> claims = validated.getAttributes();

      Object rawIssuer = claims.get("iss");
      Object rawSubject = claims.get("sub");

      if (!(rawIssuer instanceof String issuer) ||
          !expectedIssuer.equals(issuer) ||
          !audienceIncludes(claims.get("aud"), expectedAudience) ||
          !expiresInFuture(claims.get("exp"), clock) ||
          !(rawSubject instanceof String subject) ||
          subject.isBlank()) {
        throw new BadOpaqueTokenException(
            "Opaque token failed the resource policy");
      }

      // Chỉ tạo tên từ subject đã được AS công bố và contract xác minh.
      // Giữ nguyên authorities do delegate xây dựng; không thêm scope.
      return new DefaultOAuth2AuthenticatedPrincipal(
          subject, claims, validated.getAuthorities());
    };
  }

  private static boolean audienceIncludes(Object value, String expected) {
    if (value instanceof String audience) {
      return expected.equals(audience);
    }
    if (value instanceof Collection<?> audiences) {
      return audiences.contains(expected);
    }
    return false;
  }

  private static boolean expiresInFuture(Object value, Clock clock) {
    Instant expiration;
    if (value instanceof Instant instant) {
      expiration = instant;
    } else if (value instanceof Number epochSeconds) {
      // Ví dụ chấp nhận NumericDate nguyên giây.
      // Hợp đồng fractional NumericDate cần chuyển đổi chính xác hơn.
      expiration = Instant.ofEpochSecond(epochSeconds.longValue());
    } else {
      return false;
    }
    return expiration.isAfter(clock.instant());
  }
}
```

### Correctness of the example

- **`delegate.introspect`** must reject inactive tokens according to the Spring implementation used.
- **`iss`** must equal the configured issuer; do not take the expected issuer from an unverified HTTP request.
- **`aud`** only accepts a string or collection containing the exact audience; rejects missing/wrong types.
- **`exp`** is still in the future; do not grant extra time via an unconditional leeway.
- **`sub`** is required because the example assumes a **user-bound orders API**; service tokens need a separate contract.
- **`validated.getAuthorities()`** keeps the permission results from the delegate, without self-adding `SCOPE_orders.read`.
- **`DefaultOAuth2AuthenticatedPrincipal`** only re-represents an already-verified identity; it does not verify DPoP/mTLS itself.

**Limitations:** This code does not yet check `nbf`, Client/token type, tenant, object-level rights, revocation budget/cache, sender-binding, and multi-issuer. AS outage error mapping also needs additional design. The example is complete at the level of **an illustrative policy compilable against an appropriate Spring Security version**, not a copy-paste production configuration.

## 19. How to register a custom introspector in Spring Security

An `OpaqueTokenIntrospector` bean can be used by Spring Boot when Resource Server opaque support is enabled and auto-configuration **backs off** according to the version's conditions. Additionally, the Spring Security DSL has an explicit introspector configuration point:

```java
@Bean
SecurityFilterChain apiSecurity(
    HttpSecurity http,
    OpaqueTokenIntrospector policyOpaqueTokenIntrospector) throws Exception {
  return http
      .securityMatcher("/api/**")
      .authorizeHttpRequests(auth -> auth
          .requestMatchers("/api/orders/**")
              .hasAuthority("SCOPE_orders.read")
          .anyRequest().denyAll())
      .oauth2ResourceServer(oauth2 -> oauth2
          .opaqueToken(opaque -> opaque
              .introspector(policyOpaqueTokenIntrospector)))
      .build();
}
```

This snippet focuses only on **registering the introspector**, assuming corresponding imports/beans exist. In a system with multiple `SecurityFilterChain`s, confirm **which chain uses which introspector**. If the DSL specifies a different instance than the bean under test, the custom code might **not be called**.

### A practical note on Spring Boot properties

When a custom bean/introspector is created manually, do not assume **every `spring.security.oauth2.resourceserver.opaquetoken.*` property will be applied automatically** as with auto-configuration. For instance, if constructing an HTTP client manually, **timeout/TLS/credential configuration** must be verified.

In many Spring Security versions, a **`SpringOpaqueTokenIntrospector` builder** may be an alternative to `NimbusOpaqueTokenIntrospector`; exact APIs vary by version. **Use the right dependency/BOM and integration tests** to avoid confusing classes and constructors.

## 20. Custom authority mapping without self-elevating privileges

Suppose the RS wants to restrict authorities to only approved scopes:

```text
AS grant:
  scope = "orders.read billing.read"

orders-api configured allowlist:
  orders.read

Result at orders-api:
  SCOPE_orders.read
```

A decorator can **filter down** authorities:

```java
import java.util.Set;
import java.util.List;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

OAuth2AuthenticatedPrincipal narrowToOrdersRead(
    OAuth2AuthenticatedPrincipal fromAs) {
  Set<String> granted = fromAs.getAuthorities().stream()
      .map(GrantedAuthority::getAuthority)
      .collect(java.util.stream.Collectors.toSet());

  List<GrantedAuthority> allowed = granted.contains("SCOPE_orders.read")
      ? List.of(new SimpleGrantedAuthority("SCOPE_orders.read"))
      : List.of();

  return new DefaultOAuth2AuthenticatedPrincipal(
      fromAs.getName(),
      fromAs.getAttributes(),
      allowed);
}
```

This function **does not issue additional scopes**. However, if the RS must reject tokens containing disallowed scopes under its contract, simply filtering authorities may not be enough: **the token policy validator should reject** that token.

Issues to check:

1. Exact **scope actually granted by the AS**, do not use the Client's requested scope.
2. Exact match and case-sensitive; do not use `contains("orders.read")` on the string `orders.readall`.
3. Do not turn `client_id`, `sub`, or username `admin` into `ROLE_ADMIN`.
4. If roles differ from scopes, define a separate **role mapping** and authoritative source.
5. When principals/service tokens have different contracts, avoid having the same authority name carry inconsistent meanings.
6. Route/method security must still check **per-object permissions**.

**Do not customize the introspector just to avoid writing `hasAuthority("SCOPE_orders.read")` in the security chain.** That is route authorization and has a built-in Spring API.

## 21. Custom Principal naming: do not use email as the identity key

The AS may return:

```json
{
  "active": true,
  "sub": "user-global-123",
  "username": "alice",
  "email": "alice@example.test",
  "scope": "orders.read"
}
```

If you need to use a **resource-scoped stable `sub`**, a mapper can choose the principal name from the verified subject. However:

- **Email** can change and is PII; it should not be used as a long-term ownership key.
- `username` is not system-wide namespaced by default.
- `sub` from issuer A is not identical to the same `sub` string from issuer B.
- The principal name **does not replace `iss`, tenant, and object-level permissions**.
- If an RS-scoped pseudonym is desired, the AS or a protected mapping service should issue/define it; do not transform it yourself using an unpolicy-backed hash.

An identity model for the database could be:

```text
owner_identity = {
  issuer: "https://auth.example.test",
  tenant: "tenant-7",
  subject_ref: "orders-sub-7c2"
}
```

A name string in Spring may only be a **convenient representation**, not the full composite key. Business services need a **properly namespaced identity context** when checking ownership.

**Privacy:** Filtering email out of attributes after introspection can reduce logging risk at the RS, but if the AS already sent unnecessary email, the **AS disclosure policy must still be fixed**. Do not return `principal.getAttributes()` intact to the Client.

## 22. Do not let a custom introspector become an authorization service

The following code is an anti-pattern:

```java
// KHÔNG KHUYẾN NGHỊ: resource-specific business rule phụ thuộc orderId
// nhưng introspector chỉ nhận token, không có object/request context.
OpaqueTokenIntrospector introspector = rawToken -> {
  // if (currentOrderId == 42) { ... } // lấy từ thread-local/global?
  throw new UnsupportedOperationException("Do not put order authorization here");
};
```

Resource-level permissions must be checked at a layer that has **object ID, tenant, operation, and authoritative business data**:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderService {

  @PreAuthorize(
      "hasAuthority('SCOPE_orders.read') " +
      "and @orderAccessPolicy.canRead(#orderId, authentication)")
  public OrderDto readOrder(String orderId) {
    return findOrder(orderId);
  }

  private OrderDto findOrder(String id) {
    throw new UnsupportedOperationException("Business implementation required");
  }
}
```

`orderAccessPolicy` is an **application custom bean**, not a built-in library. It must check **issuer, tenant, ownership/delegation**, not merely compare `authentication.getName()` against a string in the request.

**Reason to avoid placing this in the introspector:** the authentication of the same token may be cached and reused across multiple requests, whereas permission to read order 42 **differs** from permission to read order 43 and can change while the token is still active.

## 23. HTTP client customization: timeout, TLS, and caller authentication

One reason often labeled “need a custom introspector” is actually **customizing the HTTP client calling the AS**:

- TLS trust store/hostname verification, proxy, mTLS Client credential.
- Connect/read timeouts, connection pooling, keep-alive.
- Circuit breaker, bounded retries, backoff.
- AS introspection caller auth via Basic, mTLS, or an AS-supported mechanism.
- Header/JSON schema logging redaction.
- Observability for latency and error rates by AS/region.

If the Spring implementation used has **builder/RestOperations/WebClient customization**, customize there before implementing the entire RFC 7662 endpoint yourself.

| Condition | Approach |
| --- | --- |
| Only URI and `client_secret_basic` needed | Default properties if meeting the contract |
| Custom CA/mTLS/proxy needed | Trusted HTTP client explicitly configuring TLS |
| p99 deadline needed | Timeout/connection pool + fault tests |
| Bearer introspection needed? | Match AS/caller profile; do not mix the introspected token with the caller credential |
| AS-specific headers needed | Only when in the contract; do not put user PII/raw tokens into custom headers |

**Do NOT:**

- Disable TLS certificate verification just to connect to staging easily.
- Put the RS client secret in the URI query/logs.
- Take the introspection endpoint from an unverified token string.
- Retry `active:false` until it becomes true.
- Automatically fall back to another AS not in the trust allowlist.

A **custom introspector** cannot fix a compromised AS or a secret manager issuing wrong credentials; that is a risk belonging to **trust infrastructure**.

## 24. Error classification: invalid token vs AS outage

There are at least three groups:

| Result | Meaning | RS handling |
| --- | --- | --- |
| HTTP 200, `{"active":false}` | The token is not considered active by the AS in the caller context | Authentication fails |
| HTTP 200, `active:true` but missing required `aud`/`iss`/`exp` | Token fails RS policy | Reject per contract |
| HTTP timeout/5xx, DNS/TLS failure, RS credential rejected by AS | Unable to verify or dependency/config error | **Fail closed**, with separate telemetry/operational handling |

The decorator should preserve **clear root causes**:

```text
BAD_TOKEN_OR_POLICY:
  inactive token, wrong audience/issuer, expired,
  missing required subject, token type mismatch
  => do not authenticate

VERIFICATION_UNAVAILABLE:
  AS timeout, 5xx, DNS/TLS, RS caller secret failure
  => do not authenticate
  => alert/retry policy/operational response

AUTHENTICATED_BUT_FORBIDDEN:
  no required scope, wrong object owner/tenant
  => authorization rejects
```

**Do not catch all exceptions and return an authorized principal or `active:true`**. Also do not treat HTTP 401 from the **introspection endpoint due to a wrong RS credential** as proof that the **user's** token was revoked.

### HTTP 401, 403, and 503 in Spring

- Invalid/missing Bearer credentials can typically respond with **401** and `WWW-Authenticate`.
- An authenticated token lacking authority is typically **403**.
- An introspection outage may be returned as **503** per contract so the Client recognizes an infrastructure failure.

However, **Spring Security does not automatically guarantee every AS error is mapped to 503**. Achieving this requires **exception classification and filter/entrypoint/error handling** appropriate to the Spring version; do not just create an exception subclass in a decorator and assume the HTTP status will be right. **Do not expose raw tokens or caller secrets in error responses**.

## 25. Cache decorator: when performance is the reason to customize

An opaque Resource Server may call the AS on every request. Caching introspection reduces latency but increases the **window of accepting revoked tokens**. If the framework/architecture does not yet have a cache meeting requirements, a **caching decorator** may be appropriate.

```mermaid
flowchart TD
    R[Spring Resource Server] --> K{Cached validation còn hợp lệ?}
    K -- Yes --> M[Snapshot đã kiểm contract]
    K -- No --> A[Trusted AS introspection]
    A --> V{Active và RS policy OK?}
    V -- No --> X[Reject, no positive caching]
    V -- Yes --> T[Compute bounded TTL]
    T --> S[Store minimum metadata by scoped key]
    S --> M
    M --> B[Authentication + per-request authorization]
```

Invariants to check:

1. **Cache key per token**, not just `sub`, because two tokens for the same user can differ in scope, expiry, and audience.
2. Do not store the raw token as a widely logged/inspected cache key; use an **internal HMAC fingerprint** if appropriate.
3. Include **issuer, caller/RS identity, tenant, trust epoch** in the key if those dimensions affect metadata/policy.
4. Positive TTL must not exceed **remaining `exp`**, the revocation staleness budget, and RS limits.
5. Cache only stores the **exact metadata needed for verification**; do not store full user profiles indefinitely.
6. An `active:false` token must not turn into `active:true` when the AS errors.
7. **Negative caching** needs explicit TTL/risk analysis; do not treat timeouts as a “negative token result”.
8. Have an invalidation strategy upon **revocation, grant change, issuer suspension, or policy epoch**.
9. Caching introspection does not replace **object-level authorization** and does not skip per-request sender proofs.

```text
positive_cache_ttl = min(
  configured_max_ttl,
  remaining_token_lifetime_if_exp_known,
  allowed_revocation_staleness,
  privacy_retention_limit,
  trust_policy_limit
)
```

If `exp` is optional and absent, either **enforce a contract requiring `exp`**, or choose a very conservative TTL / no caching per security policy; do not infer lifetime from the raw opaque token.

### Monotonic vs wall clock

Use a **synchronized wall clock** to compare `exp`/`nbf`. Use **monotonic time** for TTL countdowns when the runtime/cache permits, avoiding clock jumps causing abnormal TTLs. In a distributed cache, understand the **backend's TTL semantics** and invalidation delay.

**Do not extend TTL during an AS outage to “preserve uptime”** if doing so exceeds the approved verification and revocation budget.

## 26. Revocation: a custom introspector cannot replace AS state

When the AS revokes `T1` per policy, a new introspection call may return:

```json
{
  "active": false
}
```

A custom introspector **must not** override:

```text
if cachedPrincipal.name != null:
  active = true   # SAI sau revoke / timeout nếu cache không còn hợp lệ
```

**Revocation (RFC 7009)** mutates **state at the AS** or the associated grant. The RS observes this via introspection, cache expiration, or an invalidation mechanism. A custom layer can only **optimize propagation/validation**, not unilaterally declare an AS revocation effective across all RSs if state/replicas are not yet synchronized.

Example timeline:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant K as Introspection cache
    participant A as Authorization Server
    A->>A: Revoke T1, commit token state
    C->>R: Bearer T1
    R->>K: Lookup T1
    alt Cache positive chưa hết TTL
        K-->>R: Snapshot active=true cũ
        Note over R: Có thể stale trong ngân sách đã duyệt
    else Cache miss / expired
        R->>A: Introspect T1
        A-->>R: active=false
        R-->>C: Reject invalid token
    end
```

Measure **revocation commit → last request accepted by RS**, not merely when the database sets `revoked_at`. With multiple AS replicas or RS regions, account for **replication lag, cache, and clock skew**.

**If near-instant revocation is required**, consider an **invalidation bus, state polling, very short TTL, or no caching on sensitive endpoints**, rather than promising that a standalone decorator always guarantees instantaneous revocation.

## 27. DPoP and mTLS: what can a custom introspector check and what can't it?

**DPoP RFC 9449** and **mTLS certificate-bound tokens RFC 8705** bind an access token to the Client's key or certificate. An introspection response may return **`cnf`** per profile:

```json
{
  "active": true,
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read",
  "cnf": {
    "jkt": "<public-key-thumbprint>"
  }
}
```

A custom introspector can:

- Require `cnf` to be **present and properly typed** per token/profile.
- Preserve binding metadata in the principal/validation snapshot.
- Reject tokens belonging to a profile not supported by the RS.

But `introspect(String token)` **alone does not have enough data to verify**:

- Whether the DPoP proof JWT is signed with the right key.
- Whether `htm`/`htu` match the current HTTP method/target URL.
- Whether `ath` binds the proof to the presented access token.
- Whether `jti` has already been replayed on another node, or whether nonce/`iat` are valid.
- Whether the request's actual peer TLS certificate matches `cnf["x5t#S256"]`.

Those are **request- and transport-bound** checks. **Do not solve this by trusting a Client-supplied `X-Client-Cert` or rewriting `Authorization: DPoP` into Bearer**.

**When not to customize the introspector?** If you simply need to deploy DPoP/mTLS for a system, prefer **profile-aware authentication components** and verify bindings at the proper layer; the introspector is only one part providing metadata.

## 28. Customizing with Reactive WebFlux: use a different interface

In **Spring WebFlux**, the Resource Server uses the **reactive stack**, not Servlet `HttpSecurity`/`OpaqueTokenIntrospector` directly. Key components to know:

| Servlet MVC | Reactive WebFlux |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `BearerTokenResolver` | `ServerAuthenticationConverter` for Bearer |
| `OpaqueTokenIntrospector` | **`ReactiveOpaqueTokenIntrospector`** |
| Thread-local `SecurityContextHolder` | Reactor Context for SecurityContext |

Illustrative reactive configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
SecurityWebFilterChain webFluxResourceServer(ServerHttpSecurity http) {
  return http
      .authorizeExchange(exchange -> exchange
          .pathMatchers("/api/orders/**")
              .hasAuthority("SCOPE_orders.read")
          .anyExchange().denyAll())
      .oauth2ResourceServer(oauth2 -> oauth2
          .opaqueToken(Customizer.withDefaults()))
      .build();
}
```

**Do not use a blocking Servlet introspector inside the reactive event loop** as if it were nonblocking. If WebFlux customization is needed, use **`ReactiveOpaqueTokenIntrospector`** and an appropriate reactive HTTP client, design timeout/cancellation/backpressure, and test with `WebTestClient`.

The invariants for **issuer, audience, scope, expiry, token state, cache/revocation, and object authorization** do not change just because the stack is reactive.

## 29. Custom opaque introspector vs custom JWT decoder

Spring Security supports two paths:

| Property | Opaque access token | JWT access token |
| --- | --- | --- |
| Resource Server configuration | `opaqueToken(...)` | `jwt(...)` |
| Verification component | `OpaqueTokenIntrospector` / reactive equivalent | `JwtDecoder` / reactive equivalent |
| Metadata | AS introspection | Signature/trust-verified claims |
| Network dependency | Usually needs AS on cache miss | Can validate locally once keys/metadata are trusted |
| Early revocation | AS state/invalidation/cache | Needs extra revocation state if revoking before `exp` |
| Scope mapping | Introspection response → authorities | Verified JWT claims → authorities |
| Customization | Decorator, response policy, HTTP cache | Claim validators, decoder, converter, key/trust policy |

Do not choose a JWT decoder just because an opaque token **looks like Base64 or contains dots**. Token format/profile must be registered and verified by the issuer/resource under **trusted configuration**.

A **signed JWS JWT does not mean the payload is encrypted**. Opaque references reduce direct metadata exposure from the raw token, though introspection/caches/logs can still reveal `sub`, `client_id`, or PII.

**When to customize JWT** is a different problem from **“when to customize OpaqueTokenIntrospector”**. Mixing them into “try JWT, if it fails try opaque, if both fail pass through” is a dangerous fallback design without vetted profile/issuer selection.

## 30. Observability and privacy: custom code must not log raw tokens

A decorator is often where developers add debugging:

```java
// KHÔNG DÙNG:
// log.debug("Introspecting token {}", rawToken);
// log.debug("Introspection response {}", validated.getAttributes());
```

Risks:

- A **raw bearer token** is a reusable credential while active.
- Introspection attributes may contain **`sub`, email, client_id, scope, aud, tenant, and cnf**.
- HTTP introspection **`Authorization: Basic`** contains the RS credential, and `token` in the form body contains the bearer token.
- Exception stack traces / HTTP client debugging can accidentally dump request headers and bodies.

An audit event may only need:

```json
{
  "event_id": "evt-401a",
  "request_id": "req-93ad",
  "issuer_ref": "auth-primary",
  "rs_ref": "orders-api",
  "decision": "rejected",
  "reason_code": "AUDIENCE_MISMATCH",
  "policy_version": "orders-token-v3"
}
```

This is an **illustrative schema**, not an RFC standard. If correlation by token is needed, an **internal HMAC fingerprint** can be computed with a dedicated telemetry key and appropriate retention/IAM, though a stable fingerprint still creates **behavioral linkability**.

### Useful metrics

| Application metric | Meaning |
| --- | --- |
| `introspection_requests_total` | Total AS calls, grouped by sensible result |
| `introspection_latency_ms` p50/p95/p99 | Verification latency |
| `introspection_inactive_total` | Genuinely inactive tokens |
| `introspection_policy_rejected_total` | Wrong issuer/audience/exp/subject... |
| `introspection_dependency_failures_total` | Timeout/TLS/5xx/caller credential |
| `introspection_cache_hit_ratio` | Cache hit rate and tradeoff |
| `revocation_commit_to_enforced_ms` | Actual blocking delay |
| `token_scope_denied_total` | Missing scope at route |

These are **not default built-in Spring metrics**. Do not use raw tokens, emails, or subject IDs as high-cardinality metric labels.

## 31. Unit test metadata policy before testing the network

The decorator should be split into **two easily testable parts**:

1. **Delegate:** Verifies the token via the AS and returns `OAuth2AuthenticatedPrincipal`.
2. **Policy:** Checks the verified principal's metadata and constructs a new principal if truly needed.

Example extracting an issuer/audience policy piece:

```java
import java.util.Collection;
import java.util.Map;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

final class ResourceMetadataPolicy {
  private ResourceMetadataPolicy() {}

  static void requireIssuerAndAudience(
      Map<String, Object> attributes,
      String requiredIssuer,
      String requiredAudience) {
    if (!requiredIssuer.equals(attributes.get("iss"))) {
      throw new BadOpaqueTokenException("Issuer policy failed");
    }
    Object aud = attributes.get("aud");
    boolean matches =
        (aud instanceof String value && requiredAudience.equals(value))
        || (aud instanceof Collection<?> values
            && values.contains(requiredAudience));
    if (!matches) {
      throw new BadOpaqueTokenException("Audience policy failed");
    }
  }
}
```

JUnit 5 test:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

class ResourceMetadataPolicyTest {
  private static final String ISS = "https://auth.example.test";
  private static final String AUD = "https://orders-api.example.test";

  @Test
  void acceptsConfiguredIssuerAndAudienceList() {
    assertDoesNotThrow(() ->
        ResourceMetadataPolicy.requireIssuerAndAudience(
            Map.of("iss", ISS, "aud", List.of(AUD)), ISS, AUD));
  }

  @Test
  void rejectsWrongAudienceEvenIfIssuerMatches() {
    assertThrows(BadOpaqueTokenException.class, () ->
        ResourceMetadataPolicy.requireIssuerAndAudience(
            Map.of("iss", ISS,
                "aud", List.of("https://billing-api.example.test")),
            ISS, AUD));
  }

  @Test
  void rejectsMissingAudience() {
    assertThrows(BadOpaqueTokenException.class, () ->
        ResourceMetadataPolicy.requireIssuerAndAudience(
            Map.of("iss", ISS), ISS, AUD));
  }

  @Test
  void rejectsOtherIssuerWithSameSubject() {
    assertThrows(BadOpaqueTokenException.class, () ->
        ResourceMetadataPolicy.requireIssuerAndAudience(
            Map.of("iss", "https://other-auth.example.test",
                "aud", AUD, "sub", "same-user"),
            ISS, AUD));
  }
}
```

**These tests only prove pure metadata policy logic**. They **do not prove**:

- That the AS returned `active:true` or that the caller is permitted to introspect.
- That TLS/Basic credentials are correct.
- That Spring actually uses the custom bean under test.
- That `exp`/`nbf`, `scope`, `cnf`, and business policies are enforced.
- That revoked tokens are blocked within the committed timeframe.

To test the **entire decorator**, inject a **fake delegate** returning a test-constructed `OAuth2AuthenticatedPrincipal` and assert the result/error; **do not use the fake delegate in production**.

## 32. Integration tests must go through real HTTP introspection

The **Spring Security Test `opaqueToken()` post-processor** creates a mock principal in MockMvc, useful for route authorization. However, it can **bypass both `OpaqueTokenIntrospector` and HTTP Bearer extraction**. Therefore, this test does not prove the custom introspector is used:

```java
// Chỉ test authorization với principal giả lập.
// Không coi đây là end-to-end introspection test:
// mvc.perform(get("/api/orders/42").with(opaqueToken()));
```

To test the full flow:

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP integration test
    participant F as Spring Bearer filter
    participant C as Policy introspector
    participant A as Stub AS /introspect
    participant Z as Route & object authorization
    T->>F: GET /api/orders/42 + Bearer test-T1
    F->>C: introspect test-T1
    C->>A: POST /introspect + RS credential
    A-->>C: active=true + trusted metadata
    C->>C: Check iss, aud, exp, sub contract
    C-->>F: Principal + authorities
    F->>Z: SecurityContext
    Z-->>T: Allow hoặc deny theo scope/order
```

A **mock/test AS HTTP endpoint** needs to verify:

- Correct method/URI/TLS and RS caller credential.
- Body is form-encoded `token=...`, not arbitrary JSON if following RFC 7662.
- `active:true`/`active:false` and malformed/empty responses.
- Wrong issuer/audience/expiration/missing subject/scope.
- Timeout/HTTP 5xx/AS caller auth failure.
- Response extension fields do not elevate privileges.
- HTTP client logs do not contain raw tokens or secrets.

Then run **contract tests against a real AS test environment** if the AS team is independent or supports mTLS/DPoP/custom metadata profiles.

**A MockMvc unit test with `@WithMockUser` proves opaque token validation even less**, since it creates a fake Authentication for testing and does not go through introspection like a real request.

## 33. Test matrix for the custom introspector decision

| Test case | Introspection/condition | Expected |
| --- | --- | --- |
| Default path | RS only needs `active` + scope | Default is enough, do not write custom unnecessarily |
| Full active token | Valid `iss`, `aud`, `exp`, `sub` | Create principal with proper name, keep actual scopes |
| Inactive | `{"active":false}` | Reject, do not create fake principal |
| Wrong issuer | `iss` not in trust config | Reject |
| Wrong audience | Token only for billing | Reject, even if AS returns active |
| Missing audience | No `aud` per RS contract | Reject |
| Expired | `exp` ≤ RS time | Reject |
| Missing `exp` | RS contract requires `exp` | Reject |
| Future `nbf` | Contract requires checking not-before | Reject until valid |
| Future `iat` | Profile has specific policy | Check per policy; do not treat `iat` as `nbf` |
| Missing scope | Token active but lacks `orders.read` | Protected GET denied |
| Changed scope | Grant narrowed | Do not keep old authorities indefinitely |
| Wrong token type | Refresh token presented at business RS | Reject per AS type policy |
| Disallowed client | `client_id` outside allowlist per contract | Reject |
| Missing user subject | User-bound API requires `sub` | Reject |
| Service token without user `sub` | Valid `client_credentials` profile | Only service-specific APIs/policies accept |
| Subject collision | Different issuer/tenant but same `sub` | Do not mix identities |
| Unknown extension | AS returns new field | Do not grant default authority from new field |
| AS timeout | No response within deadline | Fail closed, classify outage |
| AS returns 5xx | No trusted metadata | Fail closed, do not falsely positive-cache |
| Wrong RS caller credential | AS returns 401/403 at introspection | Do not treat as user token `active:false` |
| AS returns HTTP 200 malformed | Missing `active`/wrong type | Reject contract violation |
| Cache hit within TTL | Old metadata still valid per policy | Verify per-request permissions/binding |
| Stale cache after revoke | TTL expired or invalidation event | Stop accepting stale entry |
| Wrong DPoP proof | Token has valid `cnf.jkt` | Request-bound verifier rejects |
| mTLS cert mismatch | `cnf["x5t#S256"]` differs from peer cert | Reject, no Bearer fallback |
| HTTP header contains token | Logger/APM enabled | Do not log raw credential |
| Multi SecurityFilterChain | API chain picks different introspector | Test catches wrong bean/chain |
| Extra email metadata | AS returns full user profile | AS disclosure/RS field allowlist verified |

**The test suite needs both positive and negative paths**. Customization should only be approved when **tests prove its necessity and that it does not weaken default behavior**.

## 34. Case study: when orders-api truly needs customization

A platform uses:

- **AS:** `https://auth.example.test`, issuing opaque access tokens.
- **RS:** `orders-api` and `billing-api`.
- **Spring:** Boot 3.x, Spring Security Resource Server.
- **Client:** Mobile and background jobs.
- **Business:** Users read/update orders by ownership; nightly jobs export separate reports.

### Initial state

The AS returns:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://billing-api.example.test"],
  "scope": "billing.read",
  "sub": "customer-42",
  "exp": 1893456000
}
```

The orders application initially only declared `authenticated()` for all routes. If the RS does not check audience, **an active billing token can pass basic authentication** and reach the Controller; this is a **cross-resource token confusion** risk.

### Extension point decisions

| Requirement | Solution |
| --- | --- |
| Token comes from `Authorization` header | Keep `DefaultBearerTokenResolver` |
| AS caller credential | Spring Boot secret manager + introspection properties |
| `iss` and `aud` must match orders | **Custom decorator introspector** |
| User-bound API requires `sub` | **Custom naming/metadata policy** |
| `orders.read` scope | `hasAuthority("SCOPE_orders.read")` on route |
| User allowed to view order 42 | **Business authorization** with identity namespace |
| Extra AS response metadata | AS disclosure policy + RS attribute minimization |
| Reduce AS calls | Cache decorator if SLO/TTL permits |
| DPoP-bound token | Separate request-bound verifier |

### After applying

A valid orders token:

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

The decorator creates a principal named `orders-user-7c2`. Spring route `GET /api/orders/**` requires `SCOPE_orders.read`. Even after passing both steps, if order 42 belongs to `orders-user-88a`, the service still returns access denied. **That is proper layer separation:** the introspection policy verifies **that the token is for the API with trusted metadata**, and business authorization verifies the **specific object**.

### State when AS fails

The AS times out and the cache is no longer valid. **No new trusted metadata exists**; the RS does not create an authorized `Authentication` based on `getName()` of an old token. The system responds per the error contract and **measures the incident**, without falling back to JWT decoding or an untrusted AS.

## 35. Rolling out a custom introspector safely in production

Any change at the authentication layer has a large **blast radius**, potentially locking out all APIs or opening unauthorized access. Suggested rollout process:

1. **Lock the AS–RS contract**: `active`, issuer, aud, scope, exp, optional sub/client_id/cnf, token type.
2. **Verify customization need**: is there a security requirement unsolvable via config/route/method security?
3. **Design a decorator** preserving default validation semantics and only **tightening or performing vetted mappings**.
4. **Separate per-environment configuration**, protect introspection caller secrets, pin trusted AS URI/TLS.
5. **Write unit + integration/contract tests**, especially wrong audience, missing fields, outage, and revocation.
6. **Measure latency/availability** in staging against a test AS; verify timeouts, connection pool, cache TTL, and false rejects.
7. **Shadow evaluation** if architecture permits: log a **non-sensitive decision summary** of the new policy, do not use shadow results to grant access, and do not send tokens to an unfamiliar AS.
8. **Canary/gradual rollout** by RS pod/region/Client, watching 401/403/5xx, introspection p99, and policy reject reasons.
9. **Roll back code** without rolling back revoked secrets/issuer trust unassessed; rollback may remove newly added security validators.
10. **Document owner and risk acceptance**, monitor revocation staleness, and update the incident runbook.

### Compatibility must not become allow-all

During migration from a legacy AS:

```text
Legacy: thiếu aud
New: aud=orders-api
```

Do not “temporarily treat every token without aud as orders-api” just to roll out quickly. Safer approaches are **having the AS re-issue tokens with complete metadata, isolating the legacy resource, or restricting acceptance via a reviewed trust policy** with a set end date.

If rolling back a custom policy **re-enables accepting wrong-audience tokens**, that rollback may **not be permissible** for security. Distinguish **availability rollback** from **security regression**.

## 36. Anti-patterns when writing a custom introspector

1. **“Spring provides the interface, so every app must implement it.”** No: default is usually enough.
2. **“HTTP 200 means the token is active.”** False: RFC 7662 has `active:false`.
3. **“Missing `active` defaults to true.”** False: response violates contract.
4. **“If AS times out, return a guest principal with admin scope.”** False: fail-open.
5. **“Wrong audience still passes because the issuer is right.”** False: audience binds the resource.
6. **“Use `sub` to pick the introspection URL before verification.”** Wrong for opaque tokens; enables SSRF/identity spoofing.
7. **“Trusted `aud` can be parsed from the raw token.”** Not when the token is a random opaque reference.
8. **“`token_type_hint` proves this is an access token.”** False: it is only a hint.
9. **“`iat` automatically marks when the token becomes valid.”** Not by default; requires `nbf`/contract.
10. **“Just add a long clock leeway to reduce 401s.”** Can widen the window for expired tokens.
11. **“`active:false` can be overridden by a distant `exp`.”** No.
12. **“Principal name is an email so log it everywhere.”** No: PII and subject namespace risks.
13. **“Client ID is always the end user.”** No: it is a Client/workload identity.
14. **“If `sub` is missing, grab the user from a request header.”** No: Client headers are not authoritative.
15. **“A stable principal name proves the token hasn't been revoked.”** No: name and token state are independent.
16. **“AS returned `orders.read`, so also map `orders.write` for convenience.”** No: unauthorized privilege escalation.
17. **“The introspector can check permissions on every order.”** No: per-object context is needed.
18. **“A custom introspector doesn't need `SecurityFilterChain` tests.”** False: another chain might use a different bean.
19. **“Just rewrite `Authorization: DPoP` into Bearer.”** False: proof-of-possession downgrade.
20. **“An mTLS-bound token only needs token metadata, not the peer cert.”** False: sender verification is required.
21. **“WebFlux can call a blocking Servlet introspector on the event loop.”** Easily destroys throughput.
22. **“Caching by `sub` is enough for all tokens of the same user.”** False: scope/aud/exp/revoke differ.
23. **“An expired-TTL positive cache can still be used during AS outage.”** Not if it exceeds trust/revocation policy.
24. **“Revoking at the AS means all RS caches are invalidated immediately.”** No, propagation/SLO is needed.
25. **“AS caller 401 means the user's token is invalid.”** No: the RS credential may be wrong.
26. **“Not logging raw tokens in the Controller means HTTP client/APM are safe.”** No: every hop must be tested.
27. **“Opaque tokens don't leak PII in the string, so the whole system is anonymous.”** No: metadata and logs can still link identities.
28. **“Spring `opaqueToken()` and `jwt()` use the same custom validator.”** No: two different verification paths.
29. **“An `opaqueToken()` test in MockMvc proves AS introspection runs.”** No: the test helper can bypass the network.
30. **“Wrapping default with catch Exception and returning stale cache improves resilience.”** If it exceeds TTL/revocation budget, that is fail-open.

## 37. Decision checklist before writing custom code

| Question | Evidence needed before customizing |
| --- | --- |
| What functionality is the default introspector missing? | Concrete requirement and reproducing test |
| Does the requirement belong in **metadata policy** or the HTTP/business layer? | Architecture decision record |
| Does the AS follow RFC 7662 for `active`? | Negative contract test |
| Are extra issuer/audience/expiry checks required? | Resource trust policy and AS metadata |
| Which metadata fields are required vs optional? | Versioned AS–RS contract |
| Does the AS restrict introspection callers by RS? | AS caller authorization test |
| Can a decorator be used instead of writing an HTTP stack? | Design review |
| Is inactive token behavior preserved? | `active:false` test |
| Are scopes/authorities from the AS preserved without elevation? | Non-elevation test |
| Does the principal name have a clear namespace? | User/service + issuer/tenant test |
| Does custom code touch request objects/DPoP/mTLS? | Layer responsibility review |
| Is the right Bean/chain guaranteed to be used by Spring? | Context/integration test |
| Are transport TLS/credentials/timeouts protected? | Real AS test, secret management |
| Does caching have TTLs bound by exp/revoke budget? | Cache tests and measurements |
| Are AS outages distinguished from invalid tokens? | Fault injection and HTTP mapping |
| Could logs/APM record raw tokens/PII? | Trace capture/review |
| Are multi-issuer/tenant cases tested? | Wrong issuer/collision negatives |
| Is there a rollback plan that does not reopen vulnerabilities? | Rollout/risk acceptance |
| Are there before/after performance measurements? | p95/p99, AS QPS, cache hit ratio |
| Are there an owner and review trigger when AS changes schema? | Contract version/change management |

If the first item **has no concrete technical requirement**, the sound decision is usually **not to customize**, and continue using framework integration with testing and infrastructure hardening.

## 38. Self-check questions

1. Why shouldn't you implement `OpaqueTokenIntrospector` from scratch if Spring's default suffices?
2. How do `BearerTokenResolver`, introspector, and authorization differ in responsibility?
3. Which layer should check ownership of order 42, and why shouldn't it be put in the introspector?
4. When an RS must check `aud=orders-api`, what problem does a decorator solve?
5. In RFC 7662, which field is required in a successful response? Are other fields required?
6. Does `active:true` mean the token can be used for every RS?
7. Why is checking `iss` against an allowlist necessary with multiple issuers/tenants?
8. If the AS does not return `exp` but the RS contract requires it, should you take the expiration from the Client?
9. How do `exp`, `nbf`, `iat`, and `expires_in` differ?
10. Can leeway be used to ignore `active:false`?
11. When a user-bound API lacks `sub`, when must it reject?
12. Under what circumstances can a `client_credentials` token without a user `sub` be valid?
13. Why shouldn't the principal name default to email?
14. Can Spring authorities be filtered down per RS policy? When is that action insufficient?
15. Why must you not add `SCOPE_orders.write` just because the Client requested that scope?
16. If the AS returns proprietary `user_ref` and `permissions`, where should you prefer to fix it?
17. Why is an introspector receiving only a token string unsuitable for choosing an AS by an untrusted HTTP host?
18. When is `AuthenticationManagerResolver` needed instead of a token-only introspector?
19. What is the limitation of merely removing email from response attributes at the RS?
20. In the Java decorator example, why preserve `validated.getAuthorities()`?
21. If a Spring app has multiple security chains, what test proves the orders chain uses the custom introspector?
22. How do HTTP timeout/TLS/caller auth failures differ from `active:false`?
23. Along what dimensions must an introspection cache key be scoped with multiple issuers/RSs/tenants?
24. What policies bound the positive cache TTL?
25. When the AS revokes a token, why might cached `active:true` temporarily remain in effect?
26. What request context do DPoP `htm`/`htu`/`jti` and mTLS peer certs require?
27. Why shouldn't a DPoP token be rewritten into Bearer if proof hasn't been verified?
28. How does a Servlet custom introspector differ from `ReactiveOpaqueTokenIntrospector`?
29. If an RS switches from opaque to JWT, which verification component should change?
30. Why not log raw tokens to measure cache hits or put token fingerprints in public metric labels?
31. How does a unit test of metadata policy differ from a full HTTP introspection integration test?
32. Which components can the `opaqueToken()` post-processor in MockMvc bypass?
33. During an AS outage, how do you return an operational error without granting unverified permissions?
34. In the orders/billing case study, which steps needed customization, and which did not?
35. When should a custom rollout be halted because it increases fail-open probability or reduces security?

## 39. Practice exercise: propose customization for a real API

Design a **Spring Boot orders-api** accepting opaque access tokens from an AS with two audiences `orders-api` and `billing-api`. Assumptions:

- The AS returns RFC 7662 `active`, `iss`, `aud`, `scope`, `sub`, `exp`, and optionally `cnf`.
- Spring's default already calls introspection properly with RS credentials over TLS.
- The API for reading orders requires `orders.read` and ownership.
- Business rules must not accept tokens intended for billing.
- The AS can revoke tokens, and the RS wants positive caching to reduce p99.
- Some requests are service-to-service without a user `sub`.
- The system plans to support DPoP for mobile Clients.

**Submit:**

1. A **decision matrix**: which requirements are solved by default, decorator, route/method policy, HTTP client, or sender verifier.
2. An **AS–RS contract** with required fields per principal type.
3. An **`OpaqueTokenIntrospector` decorator** sample checking issuer/audience/exp and mapping name, without self-granting scopes.
4. How to distinguish **user vs service principals**, issuer/tenant namespace, and principal type.
5. A `SecurityFilterChain` using `hasAuthority("SCOPE_orders.read")` and a **business policy** checking ownership.
6. Tests for **wrong audience, missing exp, missing sub, scope mismatch, revoked token, AS outage**.
7. A **cache key/TTL/invalidation** design and end-to-end revocation measurement.
8. How to implement **DPoP proof verification outside the introspector** without downgrading to Bearer.
9. A **TLS/secret management, redaction, metrics** checklist and a rollout/canary/rollback plan.

### Evaluation criteria

- Customization exists only when it **solves a real requirement at the right layer**.
- Both AS and RS protect introspection callers and audience.
- Every token **failing issuer/audience/expiry/subject/scope policy** is rejected.
- No **fail-open** path exists when AS times out / cache expires.
- **Per-order permissions** are checked at the business layer.
- DPoP/mTLS sender proofs are not skipped.
- There is **test evidence and observable operations**, not just a “200 OK” demo.

## 40. Summary of decision rules

To decide whether to customize `OpaqueTokenIntrospector`, apply in order:

```text
1. Default Spring + RFC 7662 AS contract có đáp ứng yêu cầu?
   YES -> Không custom.

2. Thiếu kiểm metadata của token (iss/aud/exp/nbf/type/sub)?
   YES -> Decorator bọc trusted introspector, reject sai/thiếu.

3. Cần đổi principal name hoặc authorities từ metadata có thẩm quyền?
   YES -> Mapping có contract, không tự tăng grant.

4. Cần TLS/proxy/timeout/caller authentication khác?
   YES -> HTTP client/configuration đúng tầng.

5. Cần kiểm owner/tenant/object/HTTP method/DPoP/mTLS proof?
   YES -> Authorization hoặc request-bound sender verifier.

6. Cần cache hoặc giảm độ trễ?
   YES -> Cache TTL/revocation/trust context/fail-closed.

7. Bất kỳ thay đổi nào:
   -> Negative tests + integration contract + rollout plan.
```

**Remember:** **Only customize `OpaqueTokenIntrospector` when Spring Security's default is insufficient to verify or map trusted metadata per the AS–RS contract**. Typical cases are **enforcing required issuer/audience/expiration/token type/subject**, **vetted principal/authorities mapping**, **proprietary AS metadata adapters**, or **explicitly bounded caching/fault policies**. Prefer a **decorator wrapping the standard introspector**, avoiding rewriting HTTP RFC 7662 unnecessarily; **never** turn `active:false` into true, fabricate scopes/subjects, or accept stale caches indefinitely. Place **route/object authorization, HTTP credential extraction, DPoP/mTLS proofs, TLS/transport, and secret management** in their proper layers. With opaque tokens, **revocation and usage rights depend on AS state, introspection, cache TTL, and RS policy**; every verification failure must **fail closed**, with negative tests, minimal auditing, and a rollout plan. **Sometimes the safest decision is not to write custom code.**

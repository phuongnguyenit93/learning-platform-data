# Scope and Authority Validation

## Learning objectives

In the **Token validation** chapter of the token security module, checking an access token does not stop at verifying a JWT signature or looking up opaque token status. Once you have a **trusted, right-purpose** token, the Resource Server (API) still must decide: **which scopes were granted to the token, which authorities does the principal hold, and does this specific request exceed authorized access?**

After this lesson, you will be able to:

1. Distinguish **OAuth scope**, **authority**, **role**, **permission**, and **object-level** access rights.
2. Explain the right sequence: **token validation → principal/authorities construction → action check → resource authorization**.
3. Explain mapping scopes to authorities in Java/Spring Security apps, especially the `SCOPE_` and `ROLE_` prefixes.
4. Handle JWT and opaque access tokens without trusting unverified claims or confusing ID/refresh tokens with access tokens.
5. Avoid **scope confusion**, **role escalation**, **Broken Object Level Authorization (BOLA/IDOR)**, cross-tenant access, and trusting client-asserted access data.
6. Design validation code, test matrices, and **401/403** responses, including when permissions are revoked while a token remains unexpired.

## 1. A valid token does not mean the request is authorized

A client sends:

~~~http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <ACCESS_TOKEN_PLACEHOLDER>
~~~

Suppose the JWT access token carries these illustrative claims:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "tenant_id": "tenant-a",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456900
}
~~~

This is an **illustrative payload only**, not a usable token. The Resource Server must answer **four distinct questions**:

| Layer | Question | Example condition |
|---|---|---|
| **Token validation** | Is the credential trustworthy, unexpired, and meant for this API? | Valid issuer/signature or introspection; `aud=orders-api`, `exp` not passed. |
| **Granted scope/authority** | Which kinds of operations is the token/principal allowed to request? | `orders:read` was granted and mapped to a read authority. |
| **Object-level authorization** | Is the principal permitted to read **order 42**? | Order belongs to same tenant and owner, or appropriate delegation exists. |
| **Business/context conditions** | Are there any other constraints on this request? | Account is not locked; object state/sensitivity permits access. |

**Valid signature ≠ sufficient scope ≠ sufficient record-level permission.** Checking only the signature and allowing access to any `/orders/{id}` leads to **BOLA/IDOR**. Reading `scope` from an unverified payload lets an attacker craft JSON `scope=orders:write` to escalate privileges.

## 2. Where do scope and authority differ?

### OAuth scope: access delegated inside the token

In OAuth 2.0, **scope** describes the boundaries within which a client is authorized to request access to a Resource Server. Example Orders API contract:

| Scope | Operations that may be requested | Does not automatically imply |
|---|---|---|
| `orders:read` | Read orders the principal is permitted to view. | Reading across all tenants or editing orders. |
| `orders:write` | Create/edit orders within policy bounds. | Refunding or changing order ownership improperly. |
| `orders:cancel` | Request canceling eligible orders. | Canceling shipped orders or someone else's order. |
| `payments:refund` | Request refunds at Billing API. | Becoming valid at Orders API merely due to shared issuer. |

Scope names are agreed upon by the Authorization Server (AS) and Resource Server (RS); there is no global Internet-wide definition of `orders:read`. A scope at one RS also **never translates into permissions** at another RS when the audience does not match.

### Authority: a permission placed into the security context by the framework

In Java/Spring Security, **`GrantedAuthority`** is how the framework represents a mapped permission inside `Authentication`, for example:

~~~text
SCOPE_orders:read
ROLE_SUPPORT
orders:read:any
~~~

These three strings can originate from **three distinct sources/semantics**:

- `SCOPE_orders:read`: normally an authority **mapped from OAuth scope** `orders:read` under Spring Security Resource Server's default JWT convention.
- `ROLE_SUPPORT`: may represent an **internal role**, provided the system configured and trusts the role's source.
- `orders:read:any`: may be an application-managed **business permission**, not necessarily a claim in the token.

**Authority is not a standard mandatory JWT claim.** It is typically an **internal representation** created after the framework verifies the token and executes conversion/permission-lookup logic.

### Role, permission, and scope: comparison table

| Concept | Typical source and purpose | Example | Warning |
|---|---|---|---|
| **Scope** | Issued by AS to client within a grant; checked by RS. | `orders:read` | Scope does not grant access to all objects. |
| **Role** | Responsibility grouping per IAM/application policy. | `SUPPORT` | Roles only hold meaning inside the right tenant/domain. |
| **Permission** | Right to perform a specific business action. | `orders:read:any` | May need additional tenant constraints. |
| **GrantedAuthority** | String/right Spring uses inside `Authentication`. | `SCOPE_orders:read` | Trustworthy only when mapped from verified sources. |
| **Ownership/relationship** | Relationship between principal and resource. | `order.ownerId == principal.sub` | Must be checked against the **real record**, not just token claims. |

There is no requirement that every system map roles to authorities, or that every permission live inside JWTs. What matters most is a **clear contract across trusted sources, mapping logic, and policy enforcement**.

## 3. Correct order: verify the token before reading scope

### Step 1 — Verify the token and its purpose

For **JWT access tokens**, the RS should use an appropriate security library to check:

1. **Issuer `iss`** belongs to the configured trusted issuer set.
2. **Signature/MAC** matches a key of the trusted issuer, with an allowlisted algorithm; never trust arbitrary keys or key URLs specified by token headers.
3. **Audience `aud`** contains the current API's identifier and matches the accepted token profile.
4. **Timestamps `exp`, `nbf`**, plus max token age if policy requires, with a small defined clock skew.
5. **Token type/purpose**: it is a valid access token, not an OIDC ID token or refresh token. For RFC 9068 profiles, enforce relevant profile requirements.
6. **Status/revocation and sender proof** if required by the system: reject revoked tokens or invalid DPoP/mTLS proofs.

**Base64URL decoding is not signature verification.** Reading `scope=admin` from a JWT carries zero authorization weight until verified.

For **opaque access tokens**, the RS does not read "claims" by guessing string format. The RS can call **token introspection** (RFC 7662) over a trusted connection and authentication mechanism, receiving fields like `active`, `aud`, `scope`, `sub`, and `exp`. `active: true` still does not replace checking **audience, scope, and resource permissions**. If mandatory attributes needed to enforce policy are missing, reject.

### Step 2 — Normalize verified information

A trusted verification layer constructs an internal object such as:

~~~text
VerifiedPrincipal:
  subjectId     = user-123
  clientId      = shop-web
  tenantId      = tenant-a
  grantedScopes = {orders:read}
  authorities   = {SCOPE_orders:read}
  tokenAudience = {orders-api}
~~~

This is the **post-verification security context**, not client-sent query/body data. `tenantId` is trustworthy only when the claim/membership source is approved by AS and RS; many apps must **check current tenant membership status**.

### Step 3 — Verify sufficient scope/authority for the action

An endpoint reading orders may require:

~~~text
requiredAuthority = "SCOPE_orders:read"
~~~

Or equivalently by checking scopes on the normalized permission set:

~~~text
if not grantedScopes.containsExactly("orders:read"):
    deny
~~~

**Exact matching**: never use `scopeString.contains("read")`; `reports:read`, `orders:read:any`, and `orders:read` are distinct strings. Scope is normally represented as a space-delimited string in OAuth tokens/profiles; parse strictly per contract without inventing undefined delimiters.

### Step 4 — Verify permissions on the real resource

Read scope **does not know** who owns order 42. The RS must load trusted attributes of the order and enforce policy:

~~~text
allow READ(order) only if:
    verified token is for orders-api
    AND granted scopes include orders:read
    AND principal.tenant == order.tenant
    AND (
        principal.subject == order.owner
        OR principal has permission orders:read:any for this tenant
    )
~~~

If any required condition fails, the result is **DENY**. In multi-tenant systems, an `ADMIN` role in tenant A does **not** automatically apply in tenant B.

## 4. From JWT scope to Spring Security `GrantedAuthority`

Spring Security Resource Server handles verifying access tokens and building `Authentication`. In standard JWT setups, `JwtGrantedAuthoritiesConverter` reads scopes from `scope` or `scp` (depending on convention/configured converter) and creates authorities with the **`SCOPE_` prefix**.

Example verified claims:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read orders:cancel",
  "exp": 1893456900
}
~~~

Once the Resource Server verifies the token and converts authorities, you may get:

~~~text
Authentication.getName():       user-123
Authentication.getAuthorities():
  SCOPE_orders:read
  SCOPE_orders:cancel
~~~

**Note:** this is Spring's common default JWT/converter convention; principal name, scope claim, prefix, and other authorities **can differ by configuration**. Never assume every provider sends `scope` or that every token with `roles` automatically turns into `ROLE_*`.

### `hasAuthority` vs. `hasRole` in Spring

| Check method | Required authority string (default role prefix convention) | Example |
|---|---|---|
| `hasAuthority("SCOPE_orders:read")` | Exact string `SCOPE_orders:read` | Checks mapped OAuth scope. |
| `hasAuthority("ROLE_SUPPORT")` | Exact string `ROLE_SUPPORT` | Checks granted and trustedly mapped role authority. |
| `hasRole("SUPPORT")` | Normally equivalent to checking `ROLE_SUPPORT` | Role shortcut assuming default `ROLE_` prefix. |
| `hasAuthority("orders:read:any")` | Exact string `orders:read:any` | Internal application-defined permission. |

**`hasRole("ADMIN")` does not check scope `SCOPE_ADMIN`.** Spring prepends `ROLE_` by default for `hasRole`; the prefix is customizable. When protecting endpoints via OAuth scopes, an explicit form is typically `hasAuthority("SCOPE_orders:read")`.

### Common mistake: checking the wrong permission namespace

~~~java
// Wrong expectation: token has only "scope": "orders:read"
// while code demands ROLE_orders:read.
@PreAuthorize("hasRole('orders:read')")
public void readWronglyConfigured(String id) { /* ... */ }
~~~

This typically yields **403 despite a valid scope**, because `ROLE_orders:read` is missing. A far more dangerous bug is **blindly adding `ROLE_ADMIN` from an untrusted `role=admin` claim**, leading to privilege escalation.

## 5. Java/Spring Security example: configuring scope validation

The code below illustrates Spring Security 6 for an API receiving **JWT access tokens** using Method Security. Imports and business classes are omitted to highlight the control flow.

~~~java
@Configuration
@EnableMethodSecurity
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health").permitAll()
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

Example service:

~~~java
@Service
class OrderQueryService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderDto getOrder(String orderId, Authentication authentication) {
        // After scope validation, still check owner and tenant
        // from verified sources. Implementation details in section 6.
        return loadAndAuthorizeOrder(orderId, authentication);
    }
}
~~~

**Warning:** `anyRequest().authenticated()` only ensures the API has a valid principal; other business-executing methods **must enforce matching action checks**, otherwise unprotected call paths remain. If the app exposes endpoints without method security, add proper web security/authorization service rules. Never rely on controller annotations alone when services are also invoked by background jobs, handlers, or internal callers.

### `issuer-uri` alone is usually not enough for audience

A common Resource Server configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
~~~

Configuring the issuer helps Spring discover/configure issuer and signature verification for the environment, yet **never assume this automatically guarantees `aud=orders-api`**. The Resource Server must configure an **audience validator** per its contract with the Authorization Server.

Illustrative custom validator in Spring Security 6 (requiring appropriate imports):

~~~java
@Bean
JwtDecoder jwtDecoder() {
    String issuer = "https://auth.example.test";
    NimbusJwtDecoder decoder = NimbusJwtDecoder
        .withIssuerLocation(issuer)
        .build();

    OAuth2TokenValidator<Jwt> issuerAndTime =
        JwtValidators.createDefaultWithIssuer(issuer);

    OAuth2TokenValidator<Jwt> audience = jwt ->
        jwt.getAudience().contains("orders-api")
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", "Wrong audience", null));

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(issuerAndTime, audience));
    return decoder;
}
~~~

This example underscores that **issuer and audience must be validated explicitly**. Real applications also require algorithm/key rules, access token type checks, revocation status, permission freshness, and proof checks if tokens are sender-constrained; consult your issuer's JWT access token profile and chosen library version for exact configuration.

### Custom authorities must come from trusted sources

If the AS issues custom claims:

~~~json
{
  "scope": "orders:read",
  "roles": ["SUPPORT"],
  "tenant_id": "tenant-a"
}
~~~

The application **may** map roles to `ROLE_SUPPORT` via a custom `JwtAuthenticationConverter`. Before doing so, answer:

1. **Which issuer** is allowed to assert `roles` claims?
2. For **which tenant** is the role valid? Is it scoped to an application or Resource Server?
3. Can JWT roles become **stale** when a user's privileges are revoked?
4. Should current permissions be queried from a database/policy service rather than trusting claims alone?
5. Does mapping separate **scope**, **role**, and **permission** to prevent namespace collisions?

Never grant sensitive authorities from `X-Role`, query `role=admin`, or client-sent JSON bodies. Likewise, never trust a `roles` field from an ID token sent to an API: ID tokens serve **OIDC client authentication**, not Resource Server authorization.

## 6. Granted scope does not replace object-level authorization

An access token with `scope=orders:read` determines **what kind of action** may be requested. However, `GET /orders/42` must check **who owns order 42**.

Example:

~~~text
Verified principal:
  sub = user-123
  tenant = tenant-a
  authorities = {SCOPE_orders:read}

Order 42 from database:
  ownerId = user-999
  tenantId = tenant-b
~~~

A valid token for Orders API and read authority are **not enough**: the request must be rejected absent valid cross-tenant authorization.

### Illustrative policy check in Java

~~~java
import java.util.Objects;
import java.util.Set;

record VerifiedPrincipal(
    String subjectId,
    String tenantId,
    Set<String> authorities,
    Set<String> permissions,
    boolean active
) {}

record Order(String id, String ownerId, String tenantId) {}

final class OrderPolicy {
    static boolean canRead(VerifiedPrincipal principal, Order order) {
        if (principal == null || order == null || !principal.active()) {
            return false;
        }
        if (principal.authorities() == null
                || !principal.authorities().contains("SCOPE_orders:read")) {
            return false;
        }
        if (principal.tenantId() == null || principal.tenantId().isBlank()
                || !Objects.equals(principal.tenantId(), order.tenantId())) {
            return false;
        }

        boolean owner = principal.subjectId() != null
                && Objects.equals(principal.subjectId(), order.ownerId());
        boolean support = principal.permissions() != null
                && principal.permissions().contains("orders:read:any");

        return owner || support;
    }
}
~~~

**Explicit assumptions:** `VerifiedPrincipal` is built after verifying the access token with the right issuer/audience/type and checking status and tenant/membership per policy. `Order` is loaded from a server-side database. Permission `orders:read:any` must be granted **within the exact tenant**; the example omits fetching and refreshing live permissions.

If `support` needs to read orders in another tenant, never simply drop the tenant check; design **explicit cross-tenant delegation** with auditing and scoped object checks.

### Do not forget field/action-level limits

A principal permitted to view an order is not automatically permitted to view every sensitive field, such as payment details, personal data, or internal notes. After verifying object read access, **field-level authorization** may be needed when assembling DTOs.

Similarly, `orders:read` does not grant `orders:cancel`, and `orders:write` does not necessarily permit modifying `ownerId`, `tenantId`, or payment amounts. Validate permitted actions and updatable fields to prevent **Broken Function Level Authorization** and **mass assignment**.

## 7. Combining scope and authority correctly with business rules

### 7.1. AND conditions: both scope and permission required

For instance, an API allows refunds **when**:

~~~text
audience == "billing-api"
AND scope includes "payments:refund"
AND principal has permission "refund:execute" for current tenant
AND payment is in refundable state
AND transaction meets any approval policy
~~~

A buggy check looks like:

~~~text
if hasScope("payments:refund") OR hasRole("FINANCE"):
    allow any refund
~~~

If business rules require **both scope and permission**, using `OR` opens a privilege-escalation path. How `AND`/`OR` combine is a **designed policy rule**, not something Spring Security or OAuth guesses automatically.

### 7.2. Scope as an upper bound on permissions

If a client was granted only `orders:read`, then even if the principal holds an internal `ADMIN` role, **that token must not be used to edit orders** where the API requires `orders:write`. Roles must not expand capabilities beyond what was delegated to that client's token.

Conversely, if a token carries `orders:write` but the principal has no right to edit another user's order, Object Policy still denies it. Two independent layers constrain both **client/grant** and **user/resource**.

### 7.3. Each Resource Server has its own authority namespace and audience

Example:

| RS | Required audience | Scope for action | Corresponding internal authority |
|---|---|---|---|
| Orders API | `orders-api` | `orders:read` | `SCOPE_orders:read` |
| Orders API | `orders-api` | `orders:cancel` | `SCOPE_orders:cancel` |
| Billing API | `billing-api` | `payments:refund` | `SCOPE_payments:refund` |

**Having `SCOPE_orders:read` in the security context does not mean** Billing API can accept that token. Audience must be verified **before** mapping authorities. Never forward an incoming `aud=orders-api` token to Billing and check only a generic authority named `read`.

### 7.4. Does the token represent a user or a client?

In user-involved `authorization_code` flows, policy may require **subject, client, tenant, and scope**. In `client_credentials`, tokens normally represent a **service principal/client**; there is implicitly no end user. For service-to-service jobs, never treat `client_id` as a customer's `userId` or borrow user permissions from a service role.

If a service must call another API on a user's behalf, use an appropriate **delegation/token exchange** mechanism producing a token with the target audience/scope; never inject extra `scope` or `ROLE_ADMIN` into an AS-issued token.

## 8. JWT vs. opaque tokens: where do authorities come from?

### JWT access token

~~~mermaid
sequenceDiagram
    participant Client
    participant API as Resource Server
    participant Keys as Trusted JWKS
    participant Policy as Resource Policy
    Client->>API: Bearer JWT
    API->>Keys: Verify using configured issuer keys
    Keys-->>API: Trusted verification keys
    API->>API: Verify signature, iss, aud, exp/nbf, token type
    API->>API: Map granted scope -> authorities
    API->>Policy: authorize(principal, action, resource, context)
    Policy-->>API: PERMIT / DENY
    API-->>Client: Response per decision
~~~

A JWT may carry `scope`, `roles`, and `permissions` claims, yet the API may rely on them **only after verification** and only when the issuer/profile is authoritative for those claims. An unexpired JWT **does not guarantee** claims have not been revoked.

### Opaque access token

~~~mermaid
sequenceDiagram
    participant Client
    participant API as Resource Server
    participant AS as Trusted Authorization Server
    participant Policy as Resource Policy
    Client->>API: Bearer opaque token
    API->>AS: Authenticated introspection over secure channel
    AS-->>API: active + aud + scope + subject + metadata
    API->>API: Check active, audience, lifetime, token purpose
    API->>API: Map granted scope -> authorities
    API->>Policy: authorize(principal, action, resource, context)
    Policy-->>API: PERMIT / DENY
    API-->>Client: Response per decision
~~~

Opaque tokens are not automatically safer: if introspection returns `active: true` without the required audience or policy data, the API must reject. Introspection caching should use TTLs aligned with revocation requirements; revoked tokens can remain accepted during cache windows if allowed by design.

### Permission changes while a token remains unexpired

Suppose an AS issues a JWT with `roles=["SUPPORT"]`, and shortly after an admin removes the Support role. If the API checks only signature and `exp`, the old token still generates `ROLE_SUPPORT` until expiry.

Risk-based approaches:

- Access tokens with **sufficiently short TTLs** and narrow audience/scope.
- For sensitive actions, check **live roles/permissions** at an authoritative source instead of trusting JWT claims alone.
- Use **introspection, denylists, session versions, or revocation state** if rapid revocation is required.
- Manage **authority/permission caches** and invalidation tied to membership changes.
- Re-verify resource conditions inside transactions when resource state can change concurrently, reducing **TOCTOU** bugs.

Not every system needs database queries on every single request; define **permission freshness** requirements based on action risk.

## 9. 401 and 403 responses during scope/authority validation

| Case | Typical response | Explanation |
|---|---|---|
| Missing access token or invalid/expired/wrong-audience token | **401 Unauthorized** | No accepted token to establish a principal. |
| Valid token lacking `orders:read` | **403 Forbidden** | Authenticated, but **lacks scope** for the action. |
| Valid token, sufficient scope, missing `orders:read:any` when reading another's order | **403** or **404** | Unauthorized for the object; 404 can hide existence. |
| Unexpired JWT with untrusted issuer/role | **401** if token itself is rejected, **403** if valid token lacks permission | Distinguish token authentication failure from policy failure. |
| Cannot verify introspection/JWKS or mandatory state | **Deny access** | May return an appropriate transient error, never fail open. |

For bearer tokens, RFC 6750 defines `WWW-Authenticate` challenges, e.g.:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
~~~

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:read"
~~~

Keep sensitive tokens or permissions out of responses and logs. A client receiving `401` due to expiration can request a new token via its granted flow, whereas a client receiving `403` for insufficient scope should not loop refreshes indefinitely assuming broader scopes will appear.

### What should audits record?

Log authorization outcomes with permissible attributes: **issuer**, **client**, **principal ID**, **tenant**, **API/action**, **resource ID**, **policy version**, **denial reason**, and **timestamp**. If a token trace is needed, use a safe identifier/digest rather than logging raw access or refresh tokens. Principal fields in audits must come from verified results, not client-entered `X-User-Id` or body fields.

## 10. Real-world mistakes in scope and authority validation

| Mistake | Consequence | Prevention |
|---|---|---|
| Decoding JWT and trusting `scope` immediately | Grants permissions from forged JSON. | Verify signature/issuer/audience/type before mapping. |
| `hasRole("orders:read")` instead of `hasAuthority("SCOPE_orders:read")` | Wrong namespace, causing unexpected 403s. | Understand `SCOPE_`, `ROLE_`, and active converters. |
| Promoting body `role=admin` to `ROLE_ADMIN` | **Privilege escalation**. | Roles come only from verified sources and grant policies. |
| Matching scopes via `contains("read")` | `reports:read` mistaken for `orders:read`. | Parse into scope set and match exactly. |
| Skipping `aud` because two APIs share an issuer | Tokens from another RS misused. | Enforce distinct expected audience per RS. |
| Having `SCOPE_orders:read` allows accessing all orders | **BOLA/IDOR**, cross-tenant data leaks. | Enforce owner, tenant, relationship, and field checks on backend. |
| Admin role grants access across all tenants | Cross-tenant boundary breach. | Bind roles/permissions to tenant/resource. |
| Confusing ID token or refresh token for access token | API trusts wrong-purpose artifacts. | Validate token type and audience per profile. |
| Trusting stale JWT permissions until `exp` on sensitive ops | Revoked privileges remain usable. | Short TTL, revocation, or live permission lookup. |
| Gateway checks scope so service drops policy | Internal call paths bypass controls. | Enforce at service/data-access boundary. |
| Checking annotations only on GET APIs, forgetting POST/PATCH/jobs | **Broken Function Level Authorization**. | Enforce action policies across all business entry points. |
| Attacker copies unexpired bearer token | Replays requests within token scope. | Protect tokens, keep scope/aud/TTL narrow, revoke, use DPoP/mTLS if needed. |

## 11. Policy test matrix

Suppose `order-42` belongs to `tenant-a`, created by `user-123`. Orders API accepts access tokens with `aud=orders-api` and policy:

~~~text
read order requires:
    verified access token for orders-api
    AND authority SCOPE_orders:read
    AND same tenant
    AND (isOwner OR has tenant-scoped orders:read:any permission)
~~~

| Scenario | Expected outcome | Reason |
|---|---|---|
| User-123, tenant A, `SCOPE_orders:read`, reads order-42 | **PERMIT** | Sufficient scope/authority, matching owner and tenant. |
| User-456, tenant A, `SCOPE_orders:read`, reads order-42 | **DENY** | Same tenant, but neither owner nor support permission. |
| User-456, tenant A, `SCOPE_orders:read` + `orders:read:any` in tenant A | **PERMIT** | Has support permission in the right tenant per policy. |
| User-456, tenant B, has B's `ADMIN` role | **DENY** | Tenant B role does not cross into tenant A. |
| User-123, token lacks `orders:read` but has `orders:write` | **DENY** | Do not infer read scope from write scope under example contract. |
| User-123, token has `aud=billing-api` and `orders:read` | **DENY** | Token not issued for Orders API. |
| User-123, token past `exp` | **DENY** | Token expired. |
| User-123, valid token, `POST /orders/42/cancel` with read scope | **DENY** | Distinct action requires distinct scope/permission. |
| User-123, valid token, client sends `X-Role: ADMIN` | **No privilege increase** | Client headers are never trusted to create authorities. |
| User locked after token issuance, sensitive request | **DENY per current status policy** | Enforce revocation/active-principal checks. |
| Opaque token introspection `active=true`, missing mandatory audience | **DENY** | No proof token is meant for this API. |
| Bearer token copied and unrevoked | **Risk of abuse** | Scope/authority alone do not prove caller identity. |

When writing policy unit tests and Resource Server integration tests, test **right/wrong scopes**, **right/wrong audiences**, **role/authority mapping**, **missing tokens**, **cross-tenant access**, **stale permissions**, and **different endpoints/HTTP methods**. Also check for **sensitive field leakage** once object read access is permitted.

## 12. Practice scenarios

**Scenario A — Wrong Spring prefix.** Verified JWT has `scope="orders:read"`, yet the method uses `@PreAuthorize("hasRole('orders:read')")`. Why does the request typically fail with 403?

**Explanation:** Under default conventions, Spring maps scope to `SCOPE_orders:read`, while `hasRole` checks for `ROLE_orders:read`. Policy should use `hasAuthority('SCOPE_orders:read')` or configure consistent mapping as needed.

**Scenario B — Billing token sent to Orders.** A token has a valid signature and `scope=orders:read`, but `aud=billing-api`. May Orders build authorities and grant access?

**Explanation:** No. Wrong-audience tokens must be rejected at validation **before authority mapping**.

**Scenario C — Permissions in request body.** A `PATCH /orders/42` request sends JSON `{"role":"ADMIN","tenant_id":"tenant-a"}` while the caller's JWT has only `orders:read`. Should the update succeed?

**Explanation:** No. Request bodies cannot escalate permissions; write scope/permission, owner/tenant validation, and an updatable-field allowlist are required.

**Scenario D — Cross-tenant support.** A principal has `ROLE_SUPPORT` in tenant B and `orders:read`, and requests an order in tenant A. Is it allowed?

**Explanation:** No, unless explicit cross-tenant delegation exists and is checked. Roles do not cross tenant boundaries automatically.

**Scenario E — Revoked role.** An unexpired JWT carries `roles=["SUPPORT"]`, but an admin just removed that role in the database. Could an API that maps roles solely from JWT still allow access?

**Explanation:** Possibly. Claims can be stale; sensitive operations require live permission sources or revocation/TTL controls aligned with risk.

**Scenario F — Active opaque token.** Introspection returns `active=true` and `scope=orders:read`, but cannot verify audience per contract. Should Orders allow the call?

**Explanation:** No. `active` does not prove the token was issued for this Resource Server; all mandatory conditions must pass.

**Scenario G — Sufficient scope, different order owner.** User-123 has `SCOPE_orders:read`; the order belongs to user-999. Can the order be returned because the authority is valid?

**Explanation:** No. Object-level authorization is required. Authority governs action type, not ownership/tenant/permissions.

## Implementation checklist

1. **Standardize contracts:** issuer, audience, token type, JWT/opaque format, scope claims, authority namespaces, and role/permission semantics per Resource Server.
2. **Verify before mapping:** signature/JWKS or introspection, trusted algorithms/keys, `iss`, `aud`, `exp`/`nbf`, token status, and proofs if required.
3. **Granted scopes:** parse types and delimiters properly, match exactly, never rely on scopes merely requested by the client.
4. **Trusted roles and authorities:** separate `SCOPE_` from `ROLE_`; never escalate from headers/bodies or ID tokens; verify tenant/source/role freshness.
5. **Action-level policies:** distinct checks for read, write, cancel, refund, admin; never infer broad rights from unrelated scopes/roles.
6. **Object-level authorization:** check owner, tenant, delegation relationships, state, and fields permitted to be read or modified.
7. **Comprehensive enforcement:** web layer, service layer, job/event handlers, internal calls, and downstream APIs; never rely on UI hiding alone.
8. **Proper responses:** 401 for unaccepted tokens, 403/404 for insufficient permissions; error messages expose no secrets.
9. **Mutable permissions:** TTL, revocation, introspection cache, live permission/membership checks, and transactional checks for sensitive actions.
10. **Theft/replay assessment:** HTTPS, token storage, no token logging, narrow audience/scope, and DPoP/mTLS when sender proof is needed.
11. **Test denial paths:** wrong audience, misconfigured role mapping, lookalike scopes, ID tokens, cross-tenant, expired tokens, missing permissions, stale permissions, and replayed access tokens.

## Key takeaway

**Token validation establishes the trust foundation; scope bounds delegated operation types; authority represents permissions in the security context; Resource Server authorization decides actual access on each object.** In Spring Security, scopes typically map to `SCOPE_...` while roles typically use `ROLE_...` by configuration. Never conflate the two namespaces, never read scopes from unverified tokens, never skip audience, and never let authorities replace owner/tenant checks. Lifecycle protection, revocation, and replay defenses remain essential even when tokens and authorities are valid.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [Spring Security Reference — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)

# Tenant Authority in Spring Security

**Chapter:** Spring Security authorities  
**Topic:** Tenant authority  
**Module scope:** SECURITY_TOKEN_SECURITY_FUNDAMENTALS — trust models and secure token lifecycles, authentication and authorization with access tokens/refresh tokens, and JWT/opaque tokens in OAuth 2.0/OIDC.

## 1. What Problem Does Tenant Authority Solve?

In a **multi-tenant** system, multiple tenants share a single application while their data and permissions must remain isolated. One person might be an administrator in tenant A, read-only in tenant B, and have zero permissions in tenant C.

**Tenant authority** is a way of representing **the permission to perform an action within a specific tenant context** so Spring Security can participate in allow/deny decisions. It is an application-level design pattern built on top of **`GrantedAuthority`**, not a built-in authority type or standard JWT claim predefined by Spring Security.

Example:

| User | Tenant | Permissions | Desired Outcome |
|---|---|---|---|
| An | tenant-a | orders:read, orders:write | View and edit orders belonging to tenant-a |
| An | tenant-b | orders:read | Only view orders belonging to tenant-b |
| An | tenant-c | None | No access to tenant-c data |
| Binh | tenant-a | orders:read | Only view orders belonging to tenant-a |

Checking only a generic authority such as **ROLE_ADMIN** or **SCOPE_orders.write** risks allowing An to use privileges from tenant A to modify tenant B's data. Two conditions must be satisfied simultaneously:

1. The subject holds the appropriate **action permission** inside the requested tenant.
2. The **data object** actually belongs to that authorized tenant.

Learning goals for this lesson: distinguish identity, role, scope, and tenant authority; choose how to represent permissions in tokens; map claims to authorities; enforce tenant controls across HTTP, service, and database layers; and write tests preventing cross-tenant access.

## 2. Concepts That Must Not Be Equated

| Concept | Question Answered | Example | What to Remember |
|---|---|---|---|
| Authentication | Who is calling the API? | subject = user-123 | Successful authentication does not mean permission to read data |
| Tenant identity | Which tenant is being operated on? | tid = tenant-a | Must come from a trusted source and bind to resources |
| Role | Within that tenant, what role does the subject hold? | ADMIN, VIEWER | Roles can vary across tenants |
| Permission / authority | Which action may the subject perform? | TENANT_ORDERS_READ | Spring Security checks `GrantedAuthority`, an app-defined string |
| OAuth 2.0 scope | What authorization scope was granted to the access token? | SCOPE_orders.read | Scopes may be broad API scopes carrying no tenant context |
| Resource ownership | Which tenant owns the record? | orders.tenant_id = tenant-a | Must be enforced where data is queried |

In Spring Security:

- **Authentication** holds the principal and the set of mapped **GrantedAuthority** instances.
- **hasAuthority('TENANT_ORDERS_READ')** matches an authority literally.
- **hasRole('ADMIN')** looks for authority **ROLE_ADMIN** under default conventions. Roles are not automatically tenant-scoped.
- **JwtGrantedAuthoritiesConverter** can map JWT scopes to **SCOPE_**-prefixed authorities by default; it does not automatically understand a **tid** claim or tenant-specific permissions.

Therefore, an authority like **TENANT_ORDERS_READ** is meaningful *within the active tenant* only when the application also verifies the active tenant. Skipping that check turns a safe-sounding authority name into potential cross-tenant privilege escalation.

## 3. Trust Model: What the Token Proves vs. What the App Must Check

A common architecture:

~~~mermaid
flowchart TD
    A[Client sends access token] --> B[Spring Security Resource Server]
    B --> C{Valid JWT or active opaque token?}
    C -->|No| D[401 Unauthorized]
    C -->|Yes| E[Read verified claims]
    E --> F[Map scopes and tenant permissions to authorities]
    F --> G{Matching permission and tenant?}
    G -->|No| H[403 Forbidden]
    G -->|Yes| I[Query data by tenant_id + resource_id]
    I --> J{Record belongs to tenant?}
    J -->|No| K[404 Not Found]
    J -->|Yes| L[Return permitted data]
~~~

**Critical trust boundaries:**

1. **Authorization Server / Identity Provider** authenticates the user, resolves tenant memberships and permissions, and issues access tokens for target APIs.
2. **Resource Server** validates token provenance and validity before trusting claims: JWT signature or opaque introspection result, issuer, audience, lifetime, and other checks.
3. **Business application** matches user permissions against the tenant in the path/context and the tenant owning the resource. Even a valid token can be denied access.
4. **Database or repository layer** constrains data by tenant. This rule acts as an independent defense layer below HTTP filters.

Never treat a tenant ID from the URL, **X-Tenant-Id** header, request body, or query parameter as proof that the user belongs to that tenant. Those values are merely the **requested tenant**; they must be verified against permissions from a trusted source. Never decode a JWT payload and trust it without verifying the token.

### Example Access Flow

An holds an access token for **tenant-a** with permission **orders:read**. When calling:

~~~http
GET /api/tenants/tenant-a/orders/70e50b36-9e0d-48ad-9dc4-7b522667d3e9
Authorization: Bearer <access-token>
~~~

The Resource Server validates the token, Spring Security sees the read authority, the application confirms **tid = tenant-a**, and the repository queries the order by **both order_id and tenant_id**. If An alters the path to **tenant-b**, the request must be denied even though the access token is valid and carries the read-orders authority.

## 4. Designing Access Token Claims

A simple, auditable option is **one active tenant per access token**. The illustrative payload below represents data *after token verification*, not a template clients can edit:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": ["orders-api"],
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000900,
  "tid": "tenant-a",
  "tenant_permissions": ["orders:read", "orders:write"],
  "scope": "orders.api"
}
~~~

Key fields:

| Claim | Meaning | Where Handled |
|---|---|---|
| iss | Trusted token issuer | Resource Server configuration/validator |
| aud | Target API permitted to accept the token | Audience validator; must match current API |
| sub | Subject identifier | Principal and audit |
| iat, nbf, exp | Issued at, not before, expiration times | Token validator, with bounded clock skew |
| tid | Active tenant confirmed by the issuer | Verified against requested tenant |
| tenant_permissions | Permissions within the tenant in `tid` | Converter / authorization service |
| scope | OAuth 2.0 scope granted to the client | `SCOPE_` mapping or dedicated policy |

**tid** and **tenant_permissions** are custom claims; specify their exact names and definitions in the contract between the Authorization Server and Resource Server. Tenant IDs should be immutable identifiers, not changeable or potentially colliding display names. Permissions likewise require a predefined vocabulary.

Only a trusted Authorization Server may determine tenant membership and corresponding rights. A client may *request* to select a tenant on login or tenant switch, yet the server must verify membership before issuing a token with a new **tid** claim. Never let an API accept an arbitrary **tid** sent by a client and grant authorities from it.

### A User Belonging to Multiple Tenants

Two common designs:

| Design | How It Operates | Risks / Considerations |
|---|---|---|
| One active tenant per access token | Switch tenants via a membership-checked token issuance/exchange flow; **tid** and permissions apply solely to that tenant | Simple permission checks, though requires a tenant-switch flow |
| One token holding permissions for multiple tenants | Structured claim binding each tenant to its own permissions; each request selects a tenant and checks the matching branch | Requires tenant-keyed evaluators, larger tokens, and risk of merging permissions incorrectly |

If a token holds **tenant-a:orders:write** and **tenant-b:orders:read**, never flatten them into a single shared authority **TENANT_ORDERS_WRITE** usable across every tenant. In multi-tenant-in-token designs, policy must look up by the specific tenant key, such as **permissions[requestedTenantId]**, before making a decision.

## 5. Implementation with Spring Security 6 and OAuth 2.0 Resource Server

The example below uses a **JWT access token** for a single active tenant. Assume the Resource Server already configures **JwtDecoder**, trusted issuer, and audience validation for **orders-api**; the snippet focuses on converting verified claims to authorities.

### 5.1. Mapping Permissions to GrantedAuthority

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.convert.converter.Converter;
import org.springframework.security.authentication.AbstractAuthenticationToken;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(registry -> registry
                .requestMatchers("/api/tenants/**").authenticated()
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(jwt -> jwt.jwtAuthenticationConverter(tenantJwtConverter())))
            .build();
    }

    @Bean
    Converter<Jwt, ? extends AbstractAuthenticationToken> tenantJwtConverter() {
        JwtGrantedAuthoritiesConverter scopeConverter =
            new JwtGrantedAuthoritiesConverter();

        return jwt -> {
            Collection<GrantedAuthority> authorities =
                new ArrayList<>(scopeConverter.convert(jwt));

            String tokenTenantId = jwt.getClaimAsString("tid");
            List<String> permissions =
                jwt.getClaimAsStringList("tenant_permissions");

            // Grant tenant authorities only when the token carries a tenant context.
            if (tokenTenantId != null && !tokenTenantId.isBlank()
                    && permissions != null) {
                for (String permission : permissions) {
                    switch (permission) {
                        case "orders:read" ->
                            authorities.add(new SimpleGrantedAuthority(
                                "TENANT_ORDERS_READ"));
                        case "orders:write" ->
                            authorities.add(new SimpleGrantedAuthority(
                                "TENANT_ORDERS_WRITE"));
                        default -> {
                            // Unlisted permissions are not granted automatically.
                        }
                    }
                }
            }

            return new JwtAuthenticationToken(
                jwt, authorities, jwt.getSubject());
        };
    }
}
~~~

The converter makes three deliberate choices:

- Preserves default scope mapping (**SCOPE_...**) so broad API policies can still use scopes; tenant permissions are added with distinct names.
- Accepts only permissions in an **allowlist**. Never convert arbitrary claim strings verbatim into privileged authorities, especially when token sources are not tightly controlled.
- Never treats **TENANT_ORDERS_READ** as valid across all tenants. It applies only within the access token's **tid**; the tenant check must still be enforced in the service.

This illustrative code focuses on authority mapping. In real deployments, configure decoders/validators to check signatures, accepted algorithms, **iss**, **aud**, **exp**, **nbf**, and organization-specific requirements. **issuer-uri** helps the Resource Server discover configuration/public keys, yet **audience** still requires explicit validation for the protected API. Never substitute OIDC ID tokens or refresh tokens for API access tokens.

### 5.2. Verifying the Requested Tenant

Create a policy component returning false if the principal is not a JWT authentication or the **tid** claim does not match the requested tenant:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.stereotype.Component;

@Component("tenantGuard")
public class TenantGuard {

    public boolean matches(Authentication authentication, String requestedTenantId) {
        if (!(authentication instanceof JwtAuthenticationToken jwtAuth)) {
            return false;
        }

        String tokenTenantId = jwtAuth.getToken().getClaimAsString("tid");
        return tokenTenantId != null
            && !tokenTenantId.isBlank()
            && tokenTenantId.equals(requestedTenantId);
    }
}
~~~

Enforce the policy when accessing data:

~~~java
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.security.access.method.P;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('TENANT_ORDERS_READ') " +
        "and @tenantGuard.matches(authentication, #tenantId)")
    public Order read(@P("tenantId") String tenantId, UUID orderId) {
        return repository.findByTenantIdAndId(tenantId, orderId)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
}
~~~

In the example, **Order** and **OrderRepository** are application domain types; the repository must provide a query taking both **tenantId** and **orderId**. The **@P("tenantId")** annotation ensures Spring Security resolves the parameter name reliably for **#tenantId** even if compiler options omit parameter names.

Three control layers play distinct roles:

1. HTTP requires authentication before entering the tenant API.
2. **@PreAuthorize** requires both the read authority and that **tid** matches the target tenant. For write operations, use **TENANT_ORDERS_WRITE** accordingly.
3. The repository queries by **tenant_id** and **id**, preventing returning another tenant's order simply because the client knows the record ID.

Calling **findById(orderId)** first and comparing afterwards in memory makes it easy to miss checks on other code paths, leak data via logs/caches, or create access-control flaws. Include the tenant predicate in the query from the outset; database row-level security can add an extra defense layer as complexity grows.

### 5.3. HTTP Statuses and Errors to Handle

| Scenario | Common Response | Meaning |
|---|---|---|
| Missing token, bad signature/expired, rejected token | 401 | No valid authentication for the API |
| Valid token lacking authority or `tid` mismatches requested tenant | 403 | Authenticated but unauthorized to perform the action |
| Permitted to query tenant, yet record does not exist in that tenant | 404 | Resource not found within the permitted scope |

Some systems intentionally return **404** on certain forbidden accesses to avoid disclosing resource existence; maintain a consistent policy and avoid leaking sensitive details in error responses.

## 6. Common Variations

### 6.1. Embedding the Tenant ID Directly in the Authority Name

Some applications represent permissions as **TENANT_tenant-a_ORDERS_READ**. This can work for small tenant counts when checks are carefully encapsulated. However, the application must normalize tenant IDs and naming formats to avoid collisions/ambiguities, ensure authorities are emitted solely from verified entitlements, and still verify that the target resource actually belongs to that tenant.

In systems with many tenants or frequently changing permissions, packing every tenant–permission pair into a flat authorities set bloats tokens, complicates revocation, and invites accidental permission merging. **Active tenant + permissions** or a **policy service taking tenantId and permission** is generally easier to govern.

### 6.2. Opaque Access Tokens

Opaque tokens do not carry a JWT payload whose signature the Resource Server can verify locally. The server typically uses the Authorization Server's **introspection endpoint** to confirm the token is active and receive needed attributes. After introspection, the application still checks tenant, permissions, and the record's tenant just as with JWTs.

**JwtAuthenticationToken** and the converter above are JWT-specific examples; with opaque tokens, configure **OpaqueTokenIntrospector** and map principals/authorities accordingly. Never assume switching token formats solves tenant authorization automatically.

### 6.3. RBAC, ABAC, and Object-Level Policies

- **RBAC**: roles inside a tenant map to permissions, e.g., TENANT_ADMIN → orders:read and orders:write.
- **ABAC**: decisions depend on additional attributes such as tenant, department, order status, owner, or time.
- **Resource-based authorization**: a user may read one specific order without having permission to read all orders in the tenant.

Tenant authority is one input to an authorization decision; it does not replace object-level business rules. When permissions change instantaneously or logic grows complex, moving evaluation into a service/policy engine may fit better than encoding every policy into JWTs.

## 7. Token Lifecycle and Tenant Permission Changes

Tenant authority is directly affected by the access token lifecycle:

| Stage | Responsibilities to Fulfill |
|---|---|
| Login / select tenant | Authenticate user; look up memberships and permissions for the selected tenant from a trusted source |
| Token issuance | Attach **tid**, minimal permissions, exact **aud**, issuer, and reasonable lifetime; sign JWT or manage opaque token |
| Token reception | Verify signature or introspect; validate issuer, audience, expiration, and valid state |
| Mapping & decision | Convert verified claims into authorities; match active tenant against requested tenant |
| Data access | Scope every query/mutation by `tenant_id`; apply additional record-level checks |
| Membership revocation / downgrade | Stop issuing tokens with old permissions; consider short token TTLs, current-permission checks, token versioning, or revocation/introspection |
| Tenant switch | Issue a new token for a valid active tenant or re-evaluate per-tenant permissions; never switch tenants merely by editing headers |

**Issued JWTs generally remain valid until expiration** if the API checks only signatures/timestamps without additional revocation controls. When a user is removed from a tenant or downgraded, policy must define acceptable lag: short-lived access tokens, **jti** denylists (if supported by infrastructure), token versioning, server-side membership checks on sensitive actions, or opaque tokens with introspection. Never claim that deleting a role row in the database automatically invalidates existing JWTs.

**Refresh tokens** serve only to obtain new access tokens at the Authorization Server. Store and protect them properly, consider rotation and reuse detection, and re-verify current memberships upon refresh or tenant switching. Never accept refresh tokens as bearer tokens on business APIs.

To reduce the impact of stolen or replayed tokens:

- Use TLS; avoid writing access tokens, refresh tokens, or sensitive claims into logs.
- Keep access tokens short-lived and least-privileged; consider DPoP/mTLS if infrastructure supports sender-constrained tokens.
- For browser apps, consider a BFF or **HttpOnly, Secure, SameSite** session cookies with CSRF controls; carefully weigh risks of storing tokens in JavaScript-accessible storage.
- Never accept tokens meant for other APIs (different **aud**), untrusted issuers, or OIDC ID tokens to bypass permission checks.
- Include tenant in cache keys, jobs, events, and async tasks; never let one request's tenant context bleed into subsequent requests or tasks.

## 8. Common Mistakes and Fixes

| Mistake | Consequence | Correct Approach |
|---|---|---|
| Checking only **authenticated()** | Any signed-in user can reach tenant endpoints | Check both permission and tenant |
| Checking only **hasAuthority('TENANT_ORDERS_READ')** | Read rights for tenant A can be used on tenant B | Compare **tid** with requested tenant and scope queries |
| Trusting **X-Tenant-Id** or path tenant as membership | Clients can pick arbitrary tenants | Verify permissions from a trusted token or entitlement store |
| Decoding JWT while skipping signature, issuer, audience, expiry checks | Forged or cross-API tokens are trusted | Use Resource Server and proper validators |
| Merging multiple tenants' permissions into shared authorities | Cross-tenant privilege escalation | Bind each permission to the right tenant |
| Querying records by ID alone | Cross-tenant data leaks when checks are missed | Query by **tenant_id + resource_id** |
| Converting roles to authorities without an allowlist | Out-of-contract claims can grant special privileges | Map through an allowed permission catalog |
| Relying on long-lived JWTs after permission revocation | Stale permissions continue to be accepted | TTL/revocation strategy and dynamic permission checks |
| Assuming **SCOPE_** implies tenant permission | Broad API scopes used for tenant-specific data | Separate API scopes from tenant permissions |

## 9. Recommended Test Scenarios

Suppose An's token has **tid = tenant-a**, **tenant_permissions = [orders:read]**, and a valid audience for orders-api.

| Test | Request / Condition | Expected Result |
|---|---|---|
| Same tenant, sufficient permission | GET order belonging to tenant-a | Allowed (200 if present) |
| Different tenant, same permission | GET under tenant-b path | Denied (typically 403) |
| Same tenant, missing write permission | PUT order in tenant-a | 403 |
| Resource ID belongs to another tenant | GET under tenant-a path with tenant-b order ID | 404 due to tenant-filtered query |
| Missing token | GET protected endpoint | 401 |
| Expired token / invalid signature | GET protected endpoint | 401 |
| Audience not intended for orders-api | GET protected endpoint | 401 |
| Missing or blank `tid` claim | GET tenant endpoint | No tenant authorities granted or blocked by tenant guard |
| Unrecognized permission | Claim contains `orders:superadmin` | Does not automatically grant new authority |
| Membership lost while JWT unexpired | Call API after downgrade | Follows designed revocation policy; explicitly test lag |
| Valid tenant switch | Switch from tenant-a to tenant-b | Only permissions approved for tenant-b apply |
| Cache / async job | Two tenants share identical record IDs | No cross-contamination of data or tenant context |

Add integration tests with **Spring Security Test**, valid signed tokens or appropriate stub decoders/introspectors, and a real or test database to prove queries are tenant-scoped. Tests mocking only **hasAuthority** will not catch missing tenant isolation in repositories.

## 10. Self-Check Problem

**Scenario:** A valid token holds read permission for tenant A and write permission for tenant B. The development team merges all permissions into **TENANT_ORDERS_READ** and **TENANT_ORDERS_WRITE**, then uses **@PreAuthorize("hasAuthority('TENANT_ORDERS_WRITE')")** across all **/api/tenants/{tenantId}/orders** URLs.

**Question:** What unauthorized action can the user perform? How should you fix the design?

**Answer hint:** Because write authorities were merged, a write request targeting tenant A passes the check even though the user only has write permission in tenant B. You must evaluate permissions **within the requested tenant context**, using one active tenant per access token or a policy evaluating a tenant → permissions map; at the same time, every update query must filter by the data's `tenant_id`.

### Key Takeaways

**A valid access token does not mean permission to access every tenant.** Spring Security authorities answer what kind of permissions a subject holds; tenant authority design must also answer **which tenant** those permissions apply to and **which tenant actually owns the resource**. All three controls — trusted tokens, tenant-scoped permissions, and tenant-bound data access — must work together to prevent cross-tenant access.

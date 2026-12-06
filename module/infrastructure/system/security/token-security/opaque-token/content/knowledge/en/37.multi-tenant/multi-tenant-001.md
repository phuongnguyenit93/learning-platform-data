# Tenant Context in Tokens

In a **multi-tenant** system, multiple organizations, enterprises, or customers share the same platform, while data, permissions, and account lifecycles must be **isolated per tenant**. User `user-123` may have permission to read orders in tenant `blue` but have no permission in tenant `red`. Even when this user logs in successfully and presents a valid **opaque access token**, the Resource Server (RS) must still answer: **which tenant does the token represent, which permissions are granted within that tenant, and which tenant does the data targeted by the request belong to?**

The lesson **“Tenant Context in Tokens”** belongs to the **“Multi-Tenancy”** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The module focuses on opaque access tokens in OAuth 2.0, comparing them with JWTs, how a Resource Server verifies validity via RFC 7662 introspection, along with scope, audience, expiration, revocation, caching, and fault-tolerance mechanisms. Within the scope of this lesson, **tenant metadata is an authorization constraint**, not a decorative string for responses: every decision about a tenant must originate from a trusted verification source and be enforced at both the API and data layers.

> **Security invariant:** A bearer token confirmed by the AS as `active:true` **does not mean** the token holder is allowed to view data from every tenant. The allow decision must simultaneously satisfy **issuer/trust, token status, correct audience, appropriate scope, authorized tenant, and that the object belongs to that tenant**. Headers, URLs, query parameters, or JSON bodies sent by the client must never automatically turn into an authorized tenant.

**Technical scope:** The main examples use **Spring Boot 3.x / Spring Security 6.5+**, Java 17, Servlet Resource Server, and RFC 7662. For Spring Security 7/Boot 4, WebFlux, and AS implementations with custom claims converters, you need to check against the deployed version. `tenant_id` and `tenant_permissions` in this lesson are **extension claims under an AS–RS contract, not standard mandatory tenant fields of RFC 7662**. The domain `example.test`, tokens, and account IDs are all synthetic data.

## 1. What is a tenant, and what is not a tenant?

A **tenant** is a data and access-permission isolation domain, typically representing an organization or enterprise customer. A tenant can have multiple users, clients, workspaces, orders, and resources.

| Concept | Example | Role |
|---|---|---|
| **Tenant** | `tenant-blue` | Isolation domain for data and permissions |
| **User subject (`sub`)** | `user-123` | Principal identity within the issuer namespace |
| **OAuth client (`client_id`)** | `storefront-spa` | Application that requested the token; not implicitly a tenant |
| **Issuer (`iss`)** | `https://auth.example.test` | Authority that verifies tokens/claims |
| **Audience (`aud`)** | `https://api.example.test/orders` | Resource Server allowed to receive the access token |
| **Scope (`scope`)** | `orders:read` | Operation type allowed by the AS in the token context |
| **Object owner / tenant** | `orders.tenant_id=tenant-blue` | Data attribute used to check permissions at the object level |
| **Active tenant context** | `tenant-blue` | Tenant on which the current operation wants to execute |
| **Membership/grant** | `user-123` belongs to `tenant-blue` with role `viewer` | Permission to participate in the tenant; can be changed/revoked |

**One person can belong to multiple tenants; one tenant can have multiple people.** Therefore, do not equate `sub` with `tenant_id`, and do not equate `client_id` with `tenant_id`. Even a tenant certified by the AS **does not replace** permission checks on a specific order or resource.

### 1.1. Two interpretations of “tenant context in tokens”

1. **Single-tenant token:** an access token bound to **one active tenant**, for example `tenant_id=tenant-blue`. Every scope/permission of the token is interpreted within that context.
2. **Multi-tenant entitlement token:** an access token carrying a list of tenants the caller can work with along with a set of permissions per tenant. The RS must select the context from the request **and then verify membership/scope for that exact tenant**, rather than using the list as global permissions.

There is no OAuth 2.0 rule forcing every AS to choose one of these two. For APIs with many sensitive actions, **single-tenant tokens are usually simpler for enforcing boundaries**; multi-tenant entitlements may fit specific use cases but require more careful policy/mapping.

## 2. Why don't opaque tokens carry a readable tenant for the Resource Server by themselves?

An opaque access token is typically only a **reference string or random secret**:

```http
GET /api/tenants/tenant-blue/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer DUMMY_OPAQUE_AT_123
```

**Do not try to decode the token string to extract the tenant**, even if the token looks like a JWT. The RS must query a trusted source, typically via **RFC 7662 introspection**:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Orders Resource Server
    participant A as Authorization Server
    participant D as Orders Database
    C->>R: GET /tenants/blue/orders/123 + Bearer AT1
    R->>A: POST /introspect AT1 + RS credential
    A-->>R: active=true, sub, aud, scope, tenant_id=blue
    R->>R: Verify aud/scope/tenant binding
    R->>D: Query order 123 within tenant blue + owner policy
    D-->>R: Order only if authorized
    R-->>C: Authorized representation or safe denial
```

### 2.1. The AS is the source of tenant metadata; the database is the source of object ownership

The AS can issue/know:

- The authorized `tenant_id` in the token.
- `sub`/`client_id` and related grant/membership.
- Token active/inactive, `exp`, scopes/audience.
- `tenant_roles` or `tenant_permissions` per contract.

The **Orders database** knows:

- Which tenant order `order-123` belongs to.
- Who owns or is allowed to view the order.
- Business status, data-type restrictions, and specific sharing permissions.

Putting a tenant claim in a token **does not automatically isolate data**. The RS must enforce tenant binding in domain authorization and query/transaction boundaries.

## 3. Introspection responses with tenant metadata

An AS can return the **extension claim** `tenant_id` after verifying the token:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "storefront-spa",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.test/orders",
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "tenant_id": "tenant-blue",
  "tenant_role": "viewer"
}
```

**Distinguishing standard fields from extensions:**

- RFC 7662 requires the response to **have `active` as a boolean**.
- `scope`, `aud`, `iss`, `sub`, and `exp` are metadata described by the standard but **not all are required in every response**.
- `tenant_id` and `tenant_role` are **attributes defined by the AS profile/application**. RFC 7662 does not assign them a unified multi-tenant semantics.
- The Orders API **has the right to enforce a stricter contract than the RFC**: for example, requiring `tenant_id`, `aud`, and `exp` before accepting a token.

### 3.1. Do not confuse HTTP 200 with `active:true`

```json
{"active":false}
```

The AS may return `active:false` because the token is expired, revoked, non-existent, or the RS caller is not allowed to know about that token. **Do not use `tenant_id` from an inactive response to create a principal.**

### 3.2. Do not confuse an RS caller error with a user token error

| Introspection result | Meaning | RS behavior |
|---|---|---|
| HTTP 200, `active:true`, metadata meets contract | Token is verified | Continue aud/scope/tenant/object checks |
| HTTP 200, `active:false` | Token is not confirmed active | Do not create Authentication |
| HTTP 200, `active:"true"` | Wrong type compared to RFC | Reject the response |
| HTTP 200, missing `tenant_id` | Insufficient metadata per Orders contract | Fail closed |
| HTTP 401 from AS | **RS introspection caller** credential is wrong/blocked | Dependency/integration error; do not infer user token is revoked |
| HTTP 429/5xx/timeout | AS did not return a reliable verdict | Fail closed; do not fall back to a default tenant |
| Metadata `tenant_id` differs from resource URL | Wrong tenant context | Reject per policy; do not automatically switch tenants |

## 4. The one-token-per-tenant model

Suppose `user-123` belongs to **Blue** and **Red**, but the current login session selects **Blue**:

```text
AT_BLUE:
  sub       = user-123
  tenant_id = tenant-blue
  aud       = https://api.example.test/orders
  scope     = orders:read
  exp       = 2030-01-01T01:00:00Z
```

### 4.1. What is allowed?

| Request | Token | Result |
|---|---|---|
| GET `/tenants/tenant-blue/orders/123` | `AT_BLUE` | May be allowed if order 123 belongs to Blue and the subject has permission |
| GET `/tenants/tenant-red/orders/456` | `AT_BLUE` | **Denied**: request tenant differs from token |
| GET `/tenants/tenant-blue/orders/789` | `AT_BLUE` | **Denied** if order 789 does not belong to Blue / cannot be viewed by user |
| POST `/tenants/tenant-blue/orders` | `AT_BLUE` only has `orders:read` | **Denied** because `orders:write` is missing |
| GET `/tenants/tenant-blue/payments` | `AT_BLUE` aud Orders | **Denied** if Payments requires a separate audience |

**A tenant-bound token does not mean permission to operate on every object within that tenant.** Most B2B systems also have per-user/project/order roles or permission items.

### 4.2. Advantages

- Easy-to-understand context: **one token ↔ one tenant** during the AT's lifetime.
- Scopes are easy to interpret within the exact tenant.
- Avoids merging Red and Blue permissions when a user has different roles.
- Easy to control caching by token/tenant/issuer/resource.
- Limits blast radius when a token is leaked.

### 4.3. Trade-offs

- The client must have an explicit tenant selection/switching flow and request the appropriate AT.
- Users operating across multiple tenants simultaneously may need multiple tokens.
- The AS needs a per-tenant issuance/refresh policy to prevent old tokens from automatically expanding to new tenants.
- Switching tenants must not be faked by changing local storage/headers if the token still records the old tenant.

## 5. The multi-tenant token model

An AS may provide an extension response such as:

```json
{
  "active": true,
  "sub": "user-123",
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "exp": 1893456000,
  "tenants": [
    {"id":"tenant-blue","roles":["viewer"]},
    {"id":"tenant-red","roles":["editor"]}
  ]
}
```

**Problem:** Which tenant does `scope=orders:read` apply to? What permissions does role `editor` in Red have? If the client sets `X-Tenant: red`, does the RS know precisely which objects `user-123` may read in Red?

### 5.1. Two possible authorization designs

1. **Global scope + per-tenant membership:** The AS defines `orders:read` as a general capability, while roles/memberships must be enforced per tenant by the RS. Never infer that a Red role applies to Blue.
2. **Per-tenant entitlements:** The AS returns a versioned structure, for example permissions per tenant:

```json
{
  "active": true,
  "aud": "https://api.example.test/orders",
  "exp": 1893456000,
  "tenant_grants": [
    {"tenant_id":"tenant-blue","scopes":["orders:read"]},
    {"tenant_id":"tenant-red","scopes":["orders:read","orders:write"]}
  ]
}
```

This is **not a standard RFC 7662 schema**. The RS must have a parser/validator with an explicit field allowlist, types, version, and max-size. Never “union” all tenant scopes into a global set and apply Red's `orders:write` to Blue.

### 5.2. Tenant selection from a request is only a request, not an authorization grant

```http
POST /api/tenants/tenant-blue/orders HTTP/1.1
Authorization: Bearer <AT_WITH_TENANT_GRANTS>
Content-Type: application/json

{"item_id":"sku-123"}
```

The RS can read `tenant-blue` from the **route**, but must check against:

```text
requestedTenant = tenant-blue       // client-controlled selection
verifiedGrants  = AS introspection // trusted

allow only if:
  requestedTenant in verifiedGrants
  AND requested operation is in scopes for requestedTenant
  AND target object belongs to requestedTenant
  AND ownership/other domain policy passes
```

**A header is not inherently trustworthy, even if named `X-Verified-Tenant`.** With multi-tenant tokens, the request tenant only **selects the context**; permissions must still come from verified grants.

### 5.3. Why is the multi-tenant model harder?

| Aspect | Single-tenant AT | Multi-tenant entitlements |
|---|---|---|
| Active tenant | Fixed inside the AT | Must be selected and verified per request |
| Scope/role | Bound to one tenant | Must be separated per tenant |
| Token leakage blast radius | Primarily the tenant in the token | Can affect every listed tenant |
| Token size / introspection response | Usually small | Can grow sharply with tenant count |
| Membership revoke | Can revoke the tenant's AT | Must revoke/update both grant list and cache |
| CSRF/confused context | Less complex | Easy to confuse tenants across tabs/jobs |
| Testing | Per token/tenant | Matrix of tenant × scope × object × API |

**By default, choose the most auditable structure that satisfies the use case**; do not bundle all tenant entitlements into a single bearer token just to save calls to the token endpoint.

## 6. Tenant, audience, and resource indicators are not synonymous

In an Orders API shared across multiple tenants:

```text
aud       = https://api.example.test/orders
tenant_id = tenant-blue
scope     = orders:read
```

These three attributes answer three distinct questions:

1. **Audience:** Is the token intended for the **Orders Resource Server**?
2. **Tenant:** Does it represent **tenant Blue** or allow operations within Blue?
3. **Scope:** Does it allow **reading orders** in the verified context?

RFC 8707 provides the `resource` parameter for the client to specify the target resource when requesting a token, but **does not define a universal standard named `tenant_id`**.

### 6.1. Shared audience across multiple tenants

Example:

```text
resource = https://api.example.test/orders
aud      = https://api.example.test/orders
tenant   = tenant-blue
```

This model is easy to operate if the Orders API has reliable domain/tenant authorization.

### 6.2. Per-tenant audience

In environments with strict tenant boundaries or resource servers truly separated per tenant:

```text
resource = https://api.example.test/tenants/tenant-blue/orders
aud      = https://api.example.test/tenants/tenant-blue/orders
```

The AS and RS can use tenant-specific resource identifiers if both share the contract. **Do not automatically treat every `/tenants/{id}` path as an audience**, and do not use a client-supplied URL as an arbitrary AS resource target. Clear allowlists/mappings, URI canonicalization, and migration handling when tenant IDs change are required.

### 6.3. Do not assume `resource` and `aud` are identical strings

The AS may map an RFC 8707 `resource` URI to an internal audience such as `orders-api`. The RS only compares against the agreed identifier. Do not use `String.contains("orders")` or HTTP `Host`/`X-Forwarded-Host` to infer resource authorization.

## 7. Trust boundary: which tenant sources are trustworthy?

```mermaid
flowchart TD
    C[Client request] --> R[Resource Server]
    C --> Q[Route/header/body tenant selection]
    R --> A[Trusted AS introspection]
    A --> V[Verified principal, tenant grants]
    Q --> P[Tenant context comparison]
    V --> P
    P --> S{Tenant + scope + audience valid?}
    S -->|No| D[Deny]
    S -->|Yes| B[Domain object authorization]
    B -->|Allowed| E[Database query scoped to tenant]
    B -->|Denied| D
```

### 7.1. Sources trusted once verified

- An RFC 7662 introspection response from an authenticated AS over TLS by an authorized RS caller.
- A trusted signed assertion from a gateway with a contract and anti-spoofing protections, if the model is carefully designed.
- A trusted membership service or authorization data store called with an authorized service identity.
- A server-side tenant registry / object ownership in the database.

### 7.2. Sources **not inherently trustworthy**

- `X-Tenant-ID`, `X-Organization`, `X-Account`, query `tenant=...`, or JSON body sent by the client.
- Host/subdomain without route-to-tenant mapping, DNS/TLS, and proper proxy trust.
- A JWT-like string self-encoded by the client or a client-generated `tenant_id` field.
- Browser local storage, unsigned cookies, or SPA state claiming “selected tenant”.
- A `tenant_id` in logs/tracing without a clear verification source and validity window.

**A request value can be used to select a tenant, but it must be verified to lie within the certified permissions.** Never turn a client-supplied tenant into a user-granted tenant.

## 8. Token issuance: the AS checks tenant membership and grants

A multi-tenant AS needs a source of truth for membership:

```text
Member:
  issuer_id
  subject_id
  tenant_id
  membership_status
  roles / entitlements
  updated_at / version

Access token:
  token_id_hmac
  client_id
  subject_id
  tenant_id or tenant_grants
  scope, audience, exp
  grant_id / security_epoch
  status
```

This is a **conceptual** model; RFC 7662 does not require the AS to use these exact tables or fields.

### 8.1. Sequence of issuing a tenant-bound token

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant M as Tenant Membership Store
    participant R as Orders Resource Server
    C->>AS: Authorize/token request for tenant-blue
    AS->>AS: Verify OAuth client, grant and requested scope/resource
    AS->>M: Check user/client membership in tenant-blue
    M-->>AS: Active member with approved grants
    AS->>AS: Narrow scope, aud, tenant, TTL by policy
    AS-->>C: opaque AT_BLUE
    C->>R: GET Orders + Bearer AT_BLUE
    R->>AS: /introspect AT_BLUE with RS client credentials
    AS-->>R: active=true, aud/scope/tenant metadata
```

In the final introspection step, **the caller of `/introspect` is the Resource Server using its own credential**, not the public OAuth Client. The AS issues the AT per OAuth grant, and the RS uses introspection to verify it. The diagram focuses on the conceptual flow; the introspection response must still pass scope/audience/tenant/object authorization at the RS.

### 8.2. Do not grant a tenant based solely on the client request

Wrong:

```text
client sends tenant_id=tenant-red
AS writes token.tenant_id = tenant-red without membership/grant check
```

Right: the AS must verify that the subject/client/grant is permitted to access tenant Red according to policy; if not, reject the request and **do not issue a Red token**. Do not assume a tenant can be switched just by changing a query parameter.

### 8.3. Service principals and tenants

With `client_credentials`, there may be no user `sub`. A service AT needs a policy:

- Which tenants is service `billing-worker` allowed to process?
- Should it use tenant-specific ATs, or a service-wide token with explicitly allowlisted tenants?
- Does the service have `payments:refund` across all tenants or only a subset?
- Auditing must record the **actor workload** separately, without assigning a fake user `sub`.

**`client_id` can identify a multi-tenant service, but does not automatically mean all tenants are permitted.** The AS must constrain the grant and the RS must verify the tenant context.

## 9. Tenant switching: do not swap headers to “switch permissions”

A user with permissions in Blue and Red wants to switch workspaces in the UI:

```mermaid
sequenceDiagram
    participant U as User
    participant C as Browser Client
    participant AS as Authorization Server
    participant R as Orders API
    U->>C: Chọn tenant Red
    C->>AS: Xin token cho Red theo grant/policy
    AS->>AS: Verify membership + resource + requested scope
    AS-->>C: AT_RED
    C->>R: GET /tenants/red/orders, Bearer AT_RED
    R->>AS: Introspect AT_RED as Orders RS
    AS-->>R: active=true, tenant_id=red, aud=orders
    R->>R: Check tenant, scope, object policy
    R-->>C: Response của Red nếu hợp lệ
```

**This is one approach when the AS supports issuing tokens per tenant.** Authorization Servers do not necessarily have a standard `tenant_id` parameter, and token switching may use a custom extension, re-authorization, a constrained refresh grant, or RFC 8693 token exchange when supported by the profile.

### 9.1. UI state is not security state

- Tab A holds `AT_BLUE`, tab B holds `AT_RED`; do not use a global interceptor that automatically attaches the “latest AT” to every request.
- When logging out of tenant Blue or revoking membership, delete/rotate the corresponding token per policy.
- Do not let a pending request for Blue grab `AT_RED` right when the UI switches tenants.
- Client-side data caches must be partitioned by tenant (query keys, IndexedDB, offline store).
- When a user selects a new tenant, **do not continue displaying or overwriting cached data from the old tenant** due to context confusion.

### 9.2. Do not use a refresh token to expand tenants on its own

A refresh token may be bound by the AS to a grant/tenant/audience/scope. The client must not use an RT to arbitrarily request a token with Red permissions when the grant is only for Blue. Whether an RT can be used for another tenant is an **AS policy**, not a default OAuth privilege.

## 10. Binding tenant and scope: do not “union” permissions across tenants

A user may have:

```text
Tenant Blue:
  role   = viewer
  scopes = [orders:read]

Tenant Red:
  role   = editor
  scopes = [orders:read, orders:write]
```

**Dangerous mistake:**

```text
global_authorities =
    union(scopes(Blue), scopes(Red))
  = [orders:read, orders:write]

request /tenants/Blue/orders POST:
    tenant Blue is a member
    has global orders:write
    => ALLOW  # SAI
```

**Correct:** the policy must check **the permissions specific to the request's tenant**.

```text
allowed =
  tenant Blue in verifiedTenantGrants
  AND orders:write in verifiedTenantGrants[Blue].scopes
  AND object/action constraints satisfied

=> DENY
```

### 10.1. Tenant roles should not automatically become global authorities

If `role=admin` in Blue, do not create a global `ROLE_ADMIN` and use it to access tenant Red. There are two approaches:

- **Tenant-bound token:** authority `ROLE_TENANT_ADMIN` only has meaning within the tenant context bound by the AS, and the RS always checks against the route tenant.
- **Multi-tenant grants:** store entitlements in a verified `tenant -> permissions` structure, using an **authorization service** that takes the operation's tenant ID as input and selects the exact permission set.

Truly global permissions (platform operator, SRE support) must have a separate contract, mandatory audit, and usually require MFA/step-up/Just-In-Time access. Do not infer “admin of one tenant” to mean “system admin”.

### 10.2. Scope is a capability; role is mapping logic

The AS can grant `scope=orders:read`, while `tenant_role=viewer` represents membership. How roles map to scopes/permissions is an **authorization contract**, not part of RFC 7662. If a role changes in the database while the AT/cache has not refreshed, a **stale authority window** may exist; revocation/epoch or dynamic entitlement checks are needed for sensitive operations.

## 11. Designing tenant identifiers to avoid confusion

`tenant_id` should be an identifier that is **stable, semantically immutable, and clearly namespaced**, not a mutable display name.

| Field | Example | Usage |
|---|---|---|
| `tenant_id` | `tenant-blue` | Authorization, foreign key, token metadata |
| `display_name` | `Blue Corporation` | UI display; mutable |
| `slug` | `blue-corp` | Friendly path; must be resolved to a trusted ID |
| `tenant_region` | `ap-southeast` | Data partitioning by policy |
| `issuer_id` | `primary-as` | Identity source namespace |

### 11.1. Do not compare unnormalized representations

For example, `TENANT-BLUE` vs `tenant-blue`, Unicode normalization, whitespace, leading zeros in numbers, URL encoding, or ID variants can cause mis-authorization. Choose a **canonical representation** agreed upon by the AS/tenant registry. The RS should reject malformed values rather than silently rewriting input strings in ways that could conflate two tenants.

### 11.2. A slug is not a tenant identity

If tenant Blue changes its slug from `blue` to `blue-enterprise`, a token with `tenant_id=tenant-blue` should still point to the same tenant if the contract uses immutable IDs. When a route receives a slug, resolve `slug → ID` via an authorized registry and then compare against the verified tenant ID. **Do not compare by free-form organization name.**

### 11.3. Tenant IDs are not secrets

Do not rely on hard-to-guess tenant IDs for authorization. Even an unguessable random UUID does not allow skipping membership/object checks. Avoid exposing unnecessary tenant information in errors/logs, but **obscurity does not replace access control**.

## 12. Spring Security: where to check tenant

In a Spring Boot Resource Server using opaque tokens:

```mermaid
flowchart TD
    A[HTTP Bearer Token] --> B[BearerTokenAuthenticationFilter]
    B --> C[OpaqueTokenAuthenticationProvider]
    C --> D[SpringOpaqueTokenIntrospector]
    D --> E[Authorization Server /introspect]
    E --> F{Trusted active token?}
    F -->|No| X[Authentication failure]
    F -->|Yes| G[Tenant-bound decorator]
    G --> H{aud/exp/tenant claims satisfy contract?}
    H -->|No| X
    H -->|Yes| I[Verified OAuth2AuthenticatedPrincipal]
    I --> J[Spring AuthorizationFilter / method security]
    J --> K[Tenant and object authorization]
    K --> L[Data access scoped by tenant]
```

**Three layers must not be conflated:**

1. **Authentication/introspection:** verify the token and obtain trusted tenant metadata.
2. **Route/method authorization:** check scope/capability for the specific action.
3. **Domain/data authorization:** check requested tenant, object ownership, tenant membership rules, and business state.

Do not stuff per-order ACLs into the introspection token; object state changes over time and belongs to the domain service. Conversely, do not let every controller manually parse raw Bearer tokens to extract the tenant.

## 13. `OpaqueTokenIntrospector` decorator checking tenant-bound claims

The following example uses Spring Security 6.5+, Java 17. The Orders API requires:

- The AS actually verifies the token as `active:true` via a verified delegate.
- Audience includes identifier `https://api.example.test/orders`.
- `tenant_id` must be a non-empty String matching the agreed internal format.
- `exp` is mandatory, normalized as an `Instant` or epoch seconds by a typed converter; must not be expired.
- Subject must exist for this **user-scoped** API.
- Do not add authorities or widen scopes; preserve the delegate's verified authorities.

```java
package com.example.orders.security;

import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.Objects;
import java.util.regex.Pattern;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class TenantBoundOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private static final Pattern TENANT_ID =
        Pattern.compile("[a-z][a-z0-9-]{2,63}");

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;
    private final Clock clock;

    public TenantBoundOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience,
            Clock clock) {
        this.delegate = Objects.requireNonNull(delegate);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // PHẢI xác minh với AS đáng tin; không tạo principal từ raw token.
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);

        Object aud = verified.getAttribute("aud");
        boolean rightAudience = expectedAudience.equals(aud)
            || (aud instanceof Collection<?> values
                && values.contains(expectedAudience));
        if (!rightAudience) {
            throw invalidToken();
        }

        Object tenantClaim = verified.getAttribute("tenant_id");
        if (!(tenantClaim instanceof String tenantId)
                || !TENANT_ID.matcher(tenantId).matches()) {
            throw invalidToken();
        }

        Object subjectClaim = verified.getAttribute("sub");
        if (!(subjectClaim instanceof String subject)
                || subject.isBlank()) {
            throw invalidToken();
        }

        Instant expiry = normalizeExpiry(verified.getAttribute("exp"));
        if (expiry == null || !expiry.isAfter(clock.instant())) {
            throw invalidToken();
        }

        // Metadata của delegate là nguồn tin đã xác minh.
        // Controller/service phải tiếp tục so tenantId với route/object.
        return verified;
    }

    private static Instant normalizeExpiry(Object raw) {
        if (raw instanceof Instant value) {
            return value;
        }
        if (raw instanceof Long seconds) {
            return safeEpochSecond(seconds);
        }
        if (raw instanceof Integer seconds) {
            return safeEpochSecond(seconds.longValue());
        }
        return null;
    }

    private static Instant safeEpochSecond(long seconds) {
        try {
            return Instant.ofEpochSecond(seconds);
        } catch (java.time.DateTimeException e) {
            return null;
        }
    }

    private static BadOpaqueTokenException invalidToken() {
        // Không tiết lộ tenant, raw token hoặc user ID trong exception.
        return new BadOpaqueTokenException("invalid_token");
    }
}
```

### 13.1. Assumptions in the code

- The regex `[a-z][a-z0-9-]{2,63}` is an **illustrative internal convention**; it is not an RFC tenant ID syntax. If a system uses UUIDs or other case-sensitive IDs, replace it with the appropriate validator **without automatically merging two distinct identifiers**.
- `exp` is not required by RFC 7662 on every AS, but **the Orders contract in this example requires it**.
- Some Spring claims converters may convert `exp` into an `Instant`; the code accepts both `Long`/`Integer`. Do not interpret ISO strings or epoch milliseconds as epoch seconds if the AS contract does not specify it.
- The example applies to a **user-based Orders API** requiring `sub`. For `client_credentials` service tokens that may lack `sub`, a separate policy/service-introspector using the verified `client_id` and separate tenant authorization is needed.
- The decorator checks that the tenant exists and has the right type, **not yet that it equals the tenant ID in the HTTP request**. That step belongs in controller/domain authorization.
- Do not replace `tenant_id` with a default `public` or a single tenant when metadata is missing or has the wrong type.

### 13.2. Why not grant `SCOPE_...` from a tenant role in the decorator?

A `tenant_role=admin` does not automatically prove `orders:write` if the AS/authorization policy does not define that relationship. If role-to-authority mapping is required, it must follow an allowlist, the exact tenant context, versioning, and must not create global permissions across multiple tenants. The pattern above **preserves `getAuthorities()` created by the delegate**, preventing unintended privilege elevation.

### 13.3. Do not catch all exceptions as `active=false`

When the delegate encounters HTTP 401 due to a wrong RS client secret or HTTP 429/503, **do not** catch it and return a principal with a default tenant. The error taxonomy must distinguish AS/token status from dependency failures and route-layer errors; mapping HTTP 503 from the authentication filter must be tested on the actual framework.

## 14. Spring Boot: configuring AS introspection and beans

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
}
```

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_CLIENT_SECRET}

app:
  security:
    orders-audience: https://api.example.test/orders
```

This is the **Resource Server's own introspection credential** to call the AS, not the SPA/browser client credential and not the user's bearer AT. Store it in a secret manager/runtime injection and apply minimal introspection permissions.

```java
package com.example.orders.security;

import java.time.Clock;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class TenantIntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector tenantIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
            @Value("${app.security.orders-audience}")
            String expectedAudience) {

        OpaqueTokenIntrospector trusted =
            SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return new TenantBoundOpaqueTokenIntrospector(
            trusted, expectedAudience, Clock.systemUTC());
    }
}
```

**Version note:** The builder `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` belongs to Spring Security 6.5+ API; if a project uses Security 6.0–6.4, use a constructor/builder compatible with that version, without mixing JARs outside the Spring Boot BOM. A custom `OpaqueTokenIntrospector` bean can replace the auto-configured bean: **do not skip calling the AS assuming Spring will still do it automatically**.

### 14.1. Setting timeouts/connection pools and verifying TLS

Because every request carrying an opaque AT may lead to an AS HTTP call, a multi-tenant RS is vulnerable to `token spray` or sudden cache-miss spikes. Required measures:

- Fixed HTTPS AS endpoint with certificate/hostname verification; do not accept arbitrary AS URLs from a client-declared `tenant_id`.
- Connection/read timeouts, per-request deadlines, and a bounded HTTP connection pool.
- Rate limiting and bulkheads per **trusted AS/RS caller**, not a new Redis bucket for every raw AT.
- Separate AS caller credentials, and TLS/mTLS if required by the profile.
- Retries with budget/jitter for transient AS errors; do not blindly retry `active:false` or RS client credential 401s.
- Fail closed when no valid, non-expired verified result is available; do not use self-generated tenant claims during an AS outage.

### 14.2. Multi-AS/tenant configuration requires separate review

An application can support multiple AS/issuers per tenant, but must not use a raw `tenant_id` or `X-Issuer` from the client to construct an introspection URL. There must be a **trusted registry and routing context**; this topic is analyzed in detail in the multi-issuer section below.

## 15. SecurityFilterChain and method security

Route-level scopes remain necessary even when tenant metadata is checked:

```java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET,
                    "/api/tenants/*/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST,
                    "/api/tenants/*/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

**This is an illustrative configuration, not the application's complete security policy**: you still need to consider `PUT/PATCH/DELETE` methods, CSRF according to the cookie/session threat model, CORS, error mapping, management endpoints, and method/object permissions. `hasAuthority("SCOPE_orders:read")` does not verify the tenant from the URL.

### 15.1. Do not use an overly broad matcher

`requestMatchers("/api/**").authenticated()` only requires a verified principal; it does not replace audience guards or scope/tenant/object checks. Conversely, setting `anyRequest().permitAll()` just to avoid tenant errors will accidentally expose private endpoints.

### 15.2. A route matcher is not a SQL row filter

Spring's `AuthorizationFilter` may let a request proceed because the scope is sufficient. However, reading `order-123` must be protected at the data layer. Object access paths by ID, search, export, batch, and callbacks all need tenant-aware domain authorization, not just the main route controller.

## 16. Blocking cross-tenant access at the controller and domain service

Example with a single-tenant token having a verified `tenant_id`:

```java
package com.example.orders.api;

import java.util.UUID;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/tenants/{tenantId}/orders")
public class OrderController {

    private final TenantOrderService orders;

    public OrderController(TenantOrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{orderId}")
    public OrderView getOrder(
            @PathVariable String tenantId,
            @PathVariable UUID orderId,
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {

        if (principal == null) {
            throw new AccessDeniedException("Not authenticated");
        }

        Object verifiedTenant = principal.getAttribute("tenant_id");
        if (!tenantId.equals(verifiedTenant)) {
            // Không nói tenant đúng hoặc membership tồn tại cho caller.
            throw new AccessDeniedException("Access denied");
        }

        return orders.readAuthorizedOrder(
            tenantId,
            orderId,
            principal.getAttribute("sub"));
    }
}
```

`OrderView` and `TenantOrderService` are application types to be defined according to the real domain; the controller example shows **where to compare the route tenant against the verified tenant claim**. Spring `@AuthenticationPrincipal` with a valid bearer Authentication usually returns `OAuth2AuthenticatedPrincipal`; for anonymous requests, handle null and never bypass.

### 16.1. The domain service must query by tenant and subject

A repository design to **avoid**:

```java
Order order = repository.findById(orderId).orElseThrow();
// Rồi trả DTO mà quên check order.tenantId / ownerId.
```

A stricter design:

```java
Order order = repository
    .findByIdAndTenantIdAndOwnerSubjectId(
        orderId, verifiedTenantId, verifiedSubjectId)
    .orElseThrow(() -> new OrderNotFoundException());
```

The repository method is a **suggested signature following Spring Data naming conventions**, depending on actual entity fields/indexes. If the resource uses shared ownership/role-based access instead of a direct user owner, the query/policy will differ; the invariant remains **never look up solely by global object ID and return before checking the tenant**.

### 16.2. Do not arbitrarily use `principal.getName()` in place of an issuer-qualified subject

In a single-issuer system, `sub` may be sufficient within that namespace; however, if there are multiple ASs, the same `sub=user-123` may refer to two different identities. Use **issuer + subject (+ tenant when required by contract)** to match the owner, or a verified identity mapping service. Do not use email as a stable authorization key.

### 16.3. 403 or 404 on wrong tenant?

Depends on the disclosure policy:

- **403 Forbidden** may be appropriate when the caller is authenticated but not permitted.
- **404 Not Found** may be appropriate to avoid revealing the existence of another tenant's object.

The policy must be **consistent**, including timing/error details; do not return a message like “Order 123 belongs to tenant Red” to a Blue user. These statuses are **API design choices**; not all cases produce the same default result from Spring.

## 17. Data access: tenant-scoped queries and Row-Level Security

An application can isolate data by:

| Data architecture | Example | Main risk |
|---|---|---|
| **Shared DB, shared schema** | Table `orders(tenant_id, id, ...)` | Forgetting `WHERE tenant_id = ?` or wrong join |
| **Shared DB, schema per tenant** | `blue.orders`, `red.orders` | Choosing schema from untrusted input; connection pool state leak |
| **Database per tenant** | Separate databases | Dynamic connection routing to wrong tenant; secret/config leak |
| **Row-Level Security (RLS)** | DB policy filters by tenant context | Context leakage, privilege bypass, wrong policy |
| **Sharded by tenant** | Tenant-to-shard registry | Wrong shard/replica, cross-region mix-up |

### 17.1. SQL queries per tenant

```sql
SELECT id, tenant_id, owner_subject_id, status
FROM orders
WHERE tenant_id = :verified_tenant_id
  AND id = :order_id
  AND owner_subject_id = :verified_subject_id;
```

Parameters must come from the verified principal/domain context and use **bind parameters**, never concatenating SQL directly from the request. Indexes usually need to include `tenant_id` in the composite key/index, depending on workload.

### 17.2. PostgreSQL RLS as an additional defense layer

Illustrative model:

```sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON orders
  USING (tenant_id = current_setting('app.tenant_id', true))
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
```

**This is only part of a configuration, insufficient to copy directly into production.** You must ensure the application DB role **does not have RLS bypass privileges** (such as superuser or `BYPASSRLS`), check policies for the table owner/`FORCE ROW LEVEL SECURITY`, behavior when the setting is unset, related tables, and all command paths.

Set the tenant context **within a properly scoped transaction** instead of a session setting that persists across a connection pool:

```sql
BEGIN;
SELECT set_config('app.tenant_id', :verified_tenant_id, true);
SELECT * FROM orders WHERE id = :order_id;
COMMIT;
```

`set_config(..., true)` is **transaction-local** in PostgreSQL. A mistake to avoid is setting the tenant context as session-level state and returning the connection to the pool without clearing it: a subsequent Red tenant request might inherit the Blue context. Write integration tests covering connection pool reuse, rollbacks, async tasks, and background jobs.

### 17.3. RLS does not replace OAuth authorization

RLS can block rows of other tenants, but if a token lacks `orders:write` while the DB role is allowed to insert, the database still does not know OAuth scopes without an application-level guard. Combine **scope + trusted tenant context + object policy + DB isolation**.

## 18. Membership changed while the access token is still valid

Suppose the AS issues `AT_BLUE` with `scope=orders:write` at 10:00, expiring at 10:15. At 10:02, a tenant admin removes `user-123` from Blue or downgrades their role from editor to viewer.

```text
10:00:00  AS checks membership: writer in Blue
10:00:01  AS issues AT_BLUE, exp=10:15
10:02:00  Tenant admin removes write permission
10:02:01  User sends AT_BLUE to Orders API
```

**If AS introspection relies solely on the token record at issuance time**, `active:true` and `orders:write` may continue to be returned until the token expires or is revoked. Tenant membership does not magically update inside a token just because the backend database changed.

### 18.1. Three ways to control freshness

| Strategy | How it works | Trade-offs |
|---|---|---|
| **Short-lived AT** | Shrinks the window where a user retains old permissions | Not immediate revocation; increases token issuance |
| **AS checks membership/grant state during introspection** | If membership is revoked, returns `active:false` or narrows scopes per policy | Costs DB/cache reads; requires consistency |
| **Security epoch/grant version + invalidation** | Revoke or increment version on permission change; RS cache must expire | Multi-region/event delivery complexity |
| **RS dynamic authorization lookup** | API checks ACL at the tenant source at the moment of a sensitive operation | Adds remote dependency and consistency concerns |

A system can combine mechanisms, such as **short AT + AS membership check + low cache TTL** for reads and **dynamic verification** for transfers/refunds/admin privileges.

### 18.2. Do not extend a token just because the AS is busy

If the RS has an `active:true` cache still within policy TTL, it may continue serving within the **accepted revocation window**. However, when the cache TTL expires and the AS returns timeout/429/503, **do not use expired cached membership/permissions** to allow the operation. That is fail-open.

### 18.3. Each tenant may have its own lifecycle

A user removed from Blue may still belong to Red. Do not automatically revoke all Red tokens if the policy only revokes Blue. Conversely, when a user/account is compromised or the AS revokes an entire grant family, all related tenant-bound tokens may have to be invalidated. **Revocation scope is an AS/security policy decision** that must be documented and tested.

## 19. Introspection caching in a multi-tenant environment

Caching reduces AS latency/load, but can easily cause **cross-tenant permissions to be reused** if the cache key is too simple.

### 19.1. Cache keys with trust boundaries

```text
trusted_cache_namespace =
  AS_identity
  + RS_introspection_caller_identity
  + expected_resource_audience
  + parser_policy_version
  + HMAC_k("introspection:v1:" || raw_access_token)
```

For single-tenant tokens, `tenant_id` in the principal/cache value **must be verified from the AS**. If adding tenant to the cache key, do not use a client-declared tenant header as **evidence** to retrieve another principal. Cache hits must go through **request tenant matching and object authorization** just like cache misses.

### 19.2. Dangerous cache designs

| Design | What is wrong |
|---|---|
| Key only by `sub` | One user can have multiple tenants and different tokens/permissions |
| Key by `sub + currentTenantHeader` | Header is unauthenticated and does not identify token state |
| Key by raw bearer AT | Credential leak via Redis/logs/metrics |
| Key only by SHA-256 of token | May leak correlation; lacks caller/issuer/resource context |
| One global principal for all RSs | AS may return different metadata per RS caller |
| Indefinite positive cache | Revoked tokens / changed memberships continue to be accepted |
| Cache `tenant_grants` then union authorities globally | Privilege escalation across tenants |
| Cache `active:false` for too long | Replica lag causes newly minted ATs to be rejected longer than necessary |

An HMAC fingerprint requires key management/rotation and namespacing; it does not eliminate the need for quotas, TTLs, or authorization.

### 19.3. TTL and `exp`

```text
positive_cache_ttl =
  min(configured_max_ttl, max(0, token_exp - now))
```

RFC 7662 specifies that if an introspection response contains `exp`, caching must not persist **past the token expiration time**. In sensitive tenant systems, the TTL is also bounded by the **tenant membership freshness SLO** and session/permission policies.

Example:

| Remaining AT lifetime | Policy TTL | Maximum valid TTL |
|---|---|---|
| 10 minutes | 5 seconds | 5 seconds |
| 2 seconds | 5 seconds | 2 seconds |
| Expired | 5 seconds | 0 seconds |
| 10 minutes, but membership freshness ≤1 second | 5 seconds | Do not exceed 1 second if required by policy |

**These numbers are illustrative only.** If the AS does not return `exp`, the RS should have a clear contract for expiration and never cache indefinitely.

### 19.4. The AS may restrict metadata per tenant/RS caller

An AS may return `active:false` if `orders-rs` is not permitted to introspect a token, or return only a minimized set of claims. **Do not use Payments' cache in Orders** or tenant Blue's response to infer tenant Red's membership. If the AS scopes metadata by introspection caller, **caller identity is part of the cache context**.

### 19.5. Positive cache with the right token but wrong policy version

When a policy changes from `viewer`→`read-only` or changes the definition of `orders:export`, an old cached principal may no longer be appropriate. Use policy versioning/invalidation or an appropriate TTL; multi-pod rollouts must handle version coexistence. **Do not cache Spring `Authentication` long-term with raw tokens/PII just for coding convenience.**

## 20. Multi-issuer: which tenant belongs to which Authorization Server?

A platform may use:

```text
AS A: https://auth.company-a.example.test
  Tenant Blue
  User sub = 123

AS B: https://auth.company-b.example.test
  Tenant Red
  User sub = 123
```

The two `sub=123` values are distinct; the two users **do not become one**. Nor is a tenant ID `blue` from AS A automatically considered the same as tenant `blue` from AS B unless the registry states so.

### 20.1. Do not select the introspection endpoint from an unverified header

Wrong:

```http
GET /api/tenants/blue/orders HTTP/1.1
Authorization: Bearer <OPAQUE_AT>
X-Issuer: https://attacker.example.test/introspect
```

If the RS sends the **raw AT** to a client-declared URL, that is **SSRF and token exfiltration**. Opaque tokens do not contain issuer metadata that can be safely self-parsed before verification. Only call an **allowlisted AS/issuer registry** based on infrastructure-verified tenant routing, or a trusted central AS/broker.

### 20.2. Safer routing models

1. **One central AS/broker:** the RS only introspects at a single configured endpoint; the AS/broker resolves issuer/tenant using trusted data.
2. **Pre-configured tenant-bound hostname/route:** the Gateway validates host, mTLS/tenant mapping to select the tenant's AS; the RS checks token metadata afterward.
3. **Multiple explicitly allowlisted ASs:** the RS selects the endpoint based on a trusted routing context; if probing multiple issuers, limit attempts/quotas and account for token disclosure/tracking risks across issuers.

**Do not infer an issuer by base64-decoding a raw opaque token** or looking at a client-supplied prefix before the AS recognizes the token; if a token has a structured routing prefix, it must be an **AS-defined authenticated contract**, never opening arbitrary URLs.

### 20.3. Identity keys should be namespaced

```text
principal_key = trusted_issuer_id + ":" + subject_id
tenant_key    = trusted_issuer_id + ":" + tenant_id
```

This is a data identification model; actual separators/encoding must avoid collisions if identifiers contain delimiter characters. Prefer separate columns or an internal canonical UUID mapping rather than unescaped string concatenation. Tenant-specific object permissions must still be checked at the domain layer.

## 21. Resource Server credentials and permission to read tenant metadata

An Orders RS shared across multiple tenants may have **a single introspection client identity** with the AS; that **does not mean** it is allowed to introspect every token/tenant without restriction. The AS needs a caller policy:

- Caller `orders-rs` may only introspect access tokens it is authorized to serve.
- The AS does not return unnecessary PII/tenant grants to Orders.
- Caller `payments-rs` has a different metadata policy from Orders.
- The AS has per-caller/global rate limiting, auditing, and the ability to revoke individual secrets.
- Credentials are kept in a secret manager, never shared with browsers/mobile apps.
- If stronger tenant isolation is needed, the AS can use per-tenant RS callers/endpoints per topology contract.

### 21.1. Introspection client ID is not a tenant ID

`client_id=orders-rs` sent via HTTP Basic to the AS is the **RS caller**, whereas `client_id` in token metadata typically identifies the OAuth client that requested the AT (such as `storefront-spa`). Do not confuse the two values, nor treat the Orders service caller as authorized for all tenants just because it uses a valid technical credential.

### 21.2. A leaked credential affects multiple tenants

If a broadly privileged AS introspection caller secret is leaked, an attacker with raw ATs can query metadata for multiple tenants/tokens. Mitigations: least-privilege caller authorization, sender-constrained caller auth (mTLS when appropriate), auditing, throttling, independent rotation, and designing credential revocation so it does not unnecessarily invalidate all user tokens.

## 22. Gateways and tenant headers: spoofing boundaries

B2B systems often include an ingress proxy or API Gateway that adds:

```http
X-Tenant-ID: tenant-blue
X-User-ID: user-123
X-Verified-Scope: orders:read
```

**If these headers are received directly from the Internet, they are client-asserted data**, untrustworthy. A Gateway can produce a trusted identity context for the backend only if all conditions hold:

1. The Gateway verifies the token/tenant binding from a trusted source.
2. The Gateway **strips/overwrites** client-supplied headers before adding trusted context.
3. The backend **has no bypass path** or always verifies the Gateway's mTLS/signed assertion.
4. Forwarded claims have **integrity protection**, plus audience/expiry and replay protections where required by the design.
5. The backend still performs **object authorization** rather than only checking “authenticated”.

### 22.1. Gateway authentication does not replace database permissions

The Gateway may determine that `user-123` has `orders:read` in Blue, but it is not the source of truth for which tenant `order-123` currently belongs to. If data moves between tenants, the backend must evaluate permissions against the current object state inside the transaction.

### 22.2. Do not use Host/subdomain as the sole authorization

`blue.example.test` can help **route the tenant**, but still must be checked against the verified token/grant and object tenant. The proxy must control `Host`, trusted `Forwarded`/`X-Forwarded-Host`, canonical URLs, and route rewrites to prevent attackers from forcing the backend to pick the wrong tenant.

## 23. DPoP/mTLS: binding the token presenter

A leaked bearer opaque access token can be replayed at the same audience/tenant until the AS revokes it or it expires. **Tenant binding reduces data exposure scope but does not eliminate replay within the same tenant.**

### 23.1. DPoP (RFC 9449)

The AS may return metadata:

```json
{
  "active": true,
  "tenant_id": "tenant-blue",
  "aud": "https://api.example.test/orders",
  "cnf": {"jkt": "<JWK-THUMBPRINT>"}
}
```

**`cnf.jkt` alone is not enough.** The RS must verify the per-request proof (signature/key, `htm`, `htu`, `iat`, anti-replay `jti`, `ath`, and nonce if required by the profile) and match the key thumbprint. `Authorization: DPoP ...` must not automatically be treated as `Bearer` without proper DPoP integration.

### 23.2. mTLS certificate-bound AT (RFC 8705)

The AS may issue an AT bound to a certificate with `cnf["x5t#S256"]`. The RS must verify the **actual client certificate** and thumbprint/transport identity. If TLS terminates at the gateway, a trust contract is required for the certificate context; **do not trust a client-asserted `X-Client-Cert`**.

### 23.3. Avoiding confusion between tenant binding and sender binding

`tenant_id` binds the **data authorization scope**; `cnf` binds **proof of possession of the token**. They are independent:

```text
allow =
  active AND audience_correct
  AND tenant_grant_valid
  AND scope_correct
  AND sender_binding_satisfied_if_required
  AND object_authorization_passes
```

Do not downgrade a sender-constrained AT to a plain bearer token when the DPoP proof or mTLS certificate is missing.

## 24. Tenant context across asynchronous jobs and message queues

A valid Blue request may enqueue a job:

```text
Client (Blue) -> Orders API -> event "GenerateInvoice"
                              -> worker -> Billing service
```

**Workers must not trust a `tenant_id` field inside an arbitrary message that a third party could publish.** Design:

- Only trusted producers may emit events/actions via mTLS/service identity, authorization, and message integrity.
- The payload includes **tenant ID, object ID, initiating actor ID, and policy/audit context** following a trusted schema/version.
- The worker resolves tenant/object state and checks permissions at execution time for sensitive actions.
- Use a **service token** or delegated token for downstream resources; do not send raw user ATs to queues/logs.
- Include idempotency keys, dead-letter retry policies, and tenant-aware isolation for message consumption.
- Tenant context in thread-local/reactive contexts must be created and cleaned up strictly per job; avoid “tenant bleed” when threads/connections are reused.

### 24.1. Do not serialize the entire `SecurityContext` to a queue

Spring `SecurityContext`/`BearerTokenAuthentication` may contain raw tokens and claims. Putting the raw object into Kafka/Rabbit/Redis streams creates risks of credential leakage, replay, and stale privileges. Replace it with a **minimal secure event context** and service-authenticated reauthorization when needed.

### 24.2. Reports/exports are especially dangerous

An “Export all invoices” job may run longer than the AT lifetime. If the worker holds onto the tenant context from an old user token without verifying export permissions and job status, it could export data for the wrong tenant. Record the authorization decision/audit at enqueue time, perform **reauthorization** at execution time per policy, enforce tenant filters on every query, and sign/restrict result downloads.

## 25. Privacy: tenant metadata is not public data by default

An introspection response may contain `tenant_id`, tenant memberships, business roles, user identifiers, permissions, and account/security context. Even though a tenant ID is not a secret like an AT, it can **disclose which customers/organizations use the system**.

| Data | Exposure risk | Mitigation |
|---|---|---|
| Raw opaque AT | Replay bearer credential | Never log; exclude from URLs/queues/unsecured caches |
| AS introspection client secret | Caller compromise, metadata oracle | Secret manager, mTLS where suitable, rotate/audit |
| `tenant_id` | Discloses organizations and correlation | Do not return to unauthorized callers; retention controls |
| `tenant_grants`/roles | Reveals inter-organizational authorization structure | Minimize metadata per RS |
| `sub`/email | PII or identity correlation | Clear namespace; do not put in metric labels |
| Full principal JSON | Exposes claims/permissions and token context | Never serialize raw Authentication into public APIs |
| Token HMAC fingerprint | Can be used for correlation | Key management, access control, retention |

### 25.1. Do not reflect the introspection response

Wrong:

```java
@GetMapping("/debug/me")
Object me(@AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    return principal.getAttributes();
}
```

That code can return `tenant_grants`, `client_id`, policy version, `cnf`, and PII extensions. Public APIs should return a **minimal DTO per permission**, such as displayable tenant names and policy-filtered capabilities; never return raw metadata just because the caller is “authenticated”.

### 25.2. Audits must include both properly namespaced tenant and actor

A safe event can include the tenant **internal canonical ID** or a controlled pseudonym, verified actor ID, action, resource, time, decision, and request ID. Restrict log-reading permissions per tenant/operator so tenant A cannot read tenant B's audit logs. Do not treat IP or user-agent as principal identity.

## 26. A separate authorization policy for tokens with multiple tenant grants

If the AS issues a `tenant_grants` list, do not convert every permission into a global `SCOPE_orders:write`. A per-tenant policy can inspect the structure:

```java
package com.example.orders.security;

import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public final class TenantGrantAuthorizer {

    private static final int MAX_TENANTS = 100;
    private static final int MAX_SCOPES_PER_TENANT = 32;

    public void requirePermission(
            OAuth2AuthenticatedPrincipal verifiedPrincipal,
            String requestedTenant,
            String requiredScope) {

        // verifiedPrincipal PHẢI đến từ AS introspection thành công
        // (hoặc trusted principal mapping tương đương).
        if (verifiedPrincipal == null) {
            throw denied();
        }

        Object rawGrants = verifiedPrincipal.getAttribute("tenant_grants");
        if (!(rawGrants instanceof List<?> grants)
                || grants.size() > MAX_TENANTS) {
            throw denied();
        }

        Set<String> seenTenantIds = new HashSet<>();
        boolean allowed = false;
        for (Object rawGrant : grants) {
            if (!(rawGrant instanceof Map<?, ?> grant)) {
                throw denied();
            }
            Object id = grant.get("tenant_id");
            Object rawScopes = grant.get("scopes");
            if (!(id instanceof String tenantId) || tenantId.isBlank()
                    || !seenTenantIds.add(tenantId)) {
                throw denied();
            }
            if (!(rawScopes instanceof List<?> scopes)
                    || scopes.size() > MAX_SCOPES_PER_TENANT) {
                throw denied();
            }
            for (Object scope : scopes) {
                if (!(scope instanceof String value) || value.isBlank()) {
                    throw denied();
                }
            }

            if (tenantId.equals(requestedTenant)
                    && scopes.contains(requiredScope)) {
                allowed = true;
            }
        }
        if (!allowed) {
            throw denied();
        }
    }

    private static AccessDeniedException denied() {
        return new AccessDeniedException("Access denied");
    }
}
```

### 26.1. What the code protects against

- **No unioning of scopes** between Blue and Red.
- Cannot use permissions from tenant A to access tenant B.
- Malformed lists/wrong types/duplicate tenant IDs are rejected, avoiding parser ambiguity.
- Does not claim authority for tenants absent from the token.
- Caps **tenant count and scope count** to reduce response-based memory/CPU abuse.
- Requires the caller to pass a `requestedTenant` resolved/canonicalized from the request and **checked against the trusted registry/object policy**.

**What the code does not perform on its own:** verifying `active`, issuer, audience, `exp`, sender binding, or object ownership. It takes a **verified principal from a trusted introspector**. When using multi-tenant tokens in Spring Security, route authorization must invoke this policy per tenant and operation; never rely solely on a global `hasAuthority("SCOPE_orders:write")` because it loses tenant context.

### 26.2. Do not turn multi-tenant permissions into a fail-open option

If `tenant_grants` is missing or malformed, do not interpret that as “allowed for all tenants” or “only global `SCOPE_orders:read` needed”. A system can support **two token profiles**—single-tenant and multi-tenant—but must distinguish them via an **AS-issued verified profile/version**, not guess based on which field happens to be present.

### 26.3. Avoid granting permissions from an unspecified `role`

`role=owner` in Blue may allow every operation in Blue, but does not imply `orders:refund` or `payments:charge` if those scopes/resources belong to another domain. A role mapping table must specify **issuer, tenant, resource, action, version** and be tested for privilege escalation.

## 27. Practical scenario 1: swapping tenant header while holding a Blue AT

**Context:** The API receives:

```http
GET /api/tenants/tenant-red/orders/987 HTTP/1.1
Authorization: Bearer AT_BLUE
X-Tenant-ID: tenant-red
```

AS introspection:

```json
{
  "active": true,
  "sub": "user-123",
  "tenant_id": "tenant-blue",
  "scope": "orders:read",
  "aud": "https://api.example.test/orders",
  "exp": 1893456000
}
```

If the controller takes the tenant from `X-Tenant-ID` and queries `orderId=987` without filtering by tenant, a Blue user can view Red's data (**Broken Object Level Authorization / BOLA or IDOR**).

**Correct approach:**

1. The RS verifies the AT via trusted introspection.
2. The route tenant is canonicalized against the tenant registry and **must equal the verified `tenant_id`**.
3. The business query includes `tenant_id` and object ownership (or equivalent policy).
4. On mismatch, **deny before reading data**; never expose the true owner/tenant in the error.
5. Test `GET`, `POST`, export/search/batch/callback, not just the main endpoint.

## 28. Practical scenario 2: Blue admin mistakenly uses privileges in Red

Multi-tenant token:

```json
{
  "active": true,
  "sub": "user-123",
  "tenant_grants": [
    {"tenant_id": "tenant-blue", "scopes": ["orders:read","orders:write"]},
    {"tenant_id": "tenant-red", "scopes": ["orders:read"]}
  ],
  "aud": "https://api.example.test/orders"
}
```

Wrong:

```text
allScopes = union all tenant_grants.scopes
hasAuthority("SCOPE_orders:write") == true
POST /tenants/tenant-red/orders => ALLOW  // cross-tenant elevation
```

Right: `TenantGrantAuthorizer.requirePermission(principal, "tenant-red", "orders:write")` must **deny**. This is why a multi-tenant AS profile must maintain **per-tenant scope mappings** rather than flattening into global roles/scopes. Broad tokens should be avoided unless clearly required.

## 29. Practical scenario 3: user removed from tenant while token remains active

```text
10:00  AS issues AT_BLUE, exp 10:20, scope orders:write
10:03  Tenant admin revokes user's membership in Blue
10:04  RS cache has active=true, TTL 60 seconds
10:04  User tries POST /tenants/Blue/orders
```

If policy requires revoke-to-denial within 5 seconds, **a 60-second TTL is incompatible** unless reliable invalidation is in place and all AS replicas observe the revocation. Measures:

- AS introspection must evaluate the latest membership/grant state per the consistency contract.
- Positive cache TTL ≤ freshness budget, never exceeding `exp`.
- Revoke the grant/AT or increment the membership/security epoch when needed.
- Reliably propagate invalidations to RS caches; define recovery if an event is lost.
- For high-risk operations, check entitlements directly per policy/transaction.
- Measure **revocation-to-denial** across all RS instances, not just the AS DB.

**Do not extend an expired cache just because the AS times out.** Dependency failures do not grant permissions.

## 30. Practical scenario 4: connection pool reuses a tenant DB context

The application uses PostgreSQL RLS, but sets the tenant at the session level:

```sql
SET app.tenant_id = 'tenant-blue';
-- Sau request, connection trả về pool.
-- Request sau dùng lại connection mà không set tenant đúng:
SELECT * FROM orders;
```

If the session variable still holds Blue, a Red tenant request could have Blue's policy applied. Combined with other query flaws, data can be leaked or written to the wrong tenant.

**Safe approach:** use **transaction-scoped** context via `SET LOCAL`/`set_config(..., true)` from the trusted tenant; enforce transaction boundaries and connection hygiene/reset. Test pool reuse, exceptions, rollbacks, async contexts, data-source routing, table-owner RLS bypass, and backup/admin code paths.

RLS must also include **`WITH CHECK`** for inserts/updates so rows cannot be written for another tenant, not only `USING` to filter SELECTs.

## 31. Practical scenario 5: tenant switch race in an SPA

A user opens two tabs:

```text
Tab A selects Blue, intends GET /tenants/Blue/orders
Tab B selects Red, refreshes global browser token storage to AT_RED
Tab A interceptor reads the "current" global token -> sends AT_RED
```

When the RS checks the tenant properly, Tab A's request will be **rejected**; that is the desired security behavior. The client should:

- Store tokens keyed by tenant + audience + account/session key, not a single simple global variable.
- Attach the resource-appropriate token immutably to each request, avoiding callback races.
- Cancel or ignore stale responses when the UI switches tenants.
- Partition React Query/SWR caches, Redux state, and IndexedDB/offline data by tenant.
- Clear per-tenant tokens/cached data upon logout/revocation or membership change.
- Never “fix a 403” by retrying the same request with another tenant's token.

## 32. Practical scenario 6: background export sends file to the wrong customer

An `ExportInvoices` job is created under tenant Blue, and the system dispatches the task to a worker shared by Blue and Red. The event lacks a trusted tenant ID; the worker queries:

```sql
SELECT * FROM invoices WHERE created_at >= :from;
```

Instead of:

```sql
SELECT * FROM invoices
WHERE tenant_id = :verified_tenant
  AND created_at >= :from;
```

The exported file can include invoices across the entire system, even though the originating user held a valid Blue AT.

**Protection:** event schemas must carry verified tenant/actor/source, service-authenticated producers, tenant-scoped queries/RLS, per-tenant signed/expiring download links, auditing, and policy-based reauthorization at job execution time. Do not put raw ATs onto queues for workers to use after token expiration.

## 33. Practical scenario 7: selecting issuer via `X-Issuer` causes SSRF

An RS designed to support multiple ASs reads:

```http
Authorization: Bearer SECRET_AT
X-Issuer: https://attacker.example.test/introspection
```

If the RS posts `token=SECRET_AT` to the attacker-supplied URL, the bearer secret is leaked. **Never send opaque tokens to arbitrary client-supplied AS endpoints.** Use an allowlisted issuer/tenant registry, trusted host routing, and post-introspection metadata validation. Restrict cross-AS probes and never log raw Bearer tokens.

## 34. Practical scenario 8: AS 429 causes the service to assign a default tenant

Dangerous code:

```java
try {
    return trusted.introspect(token);
} catch (Exception e) {
    return principalForTenant("default"); // FAIL-OPEN
}
```

When the AS is overloaded, **all unverified tokens** could be assigned to the default tenant and enter the API. You must **fail closed**, classify `AS_RATE_LIMITED`/`AS_UNAVAILABLE` separately from `invalid_token`, apply bounded retries/circuit breakers, and avoid using stale caches beyond TTL. Do not report “user token revoked” simply because the RS caller received HTTP 401 from the AS.

## 35. Unit testing the tenant-bound decorator

When a parser/validator sits on top of a verified introspector, unit tests can use a fake principal **strictly to test policy code**.

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class TenantBoundOpaqueTokenIntrospectorTest {

    private static final Clock CLOCK = Clock.fixed(
        Instant.parse("2030-01-01T00:00:00Z"), ZoneOffset.UTC);
    private static final String AUD = "https://api.example.test/orders";

    private static OAuth2AuthenticatedPrincipal principal(
            String tenant, String audience, Instant expiry) {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "user-123",
            Map.of(
                "sub", "user-123",
                "tenant_id", tenant,
                "aud", List.of(audience),
                "exp", expiry),
            List.of());
    }

    @Test
    void acceptsVerifiedTenantAndOrdersAudience() {
        OpaqueTokenIntrospector fakeVerified = token ->
            principal("tenant-blue", AUD,
                Instant.parse("2030-01-01T00:01:00Z"));
        var guard = new TenantBoundOpaqueTokenIntrospector(
            fakeVerified, AUD, CLOCK);
        assertDoesNotThrow(() -> guard.introspect("FAKE_AT"));
    }

    @Test
    void rejectsWrongAudienceAlthoughTenantExists() {
        OpaqueTokenIntrospector fakeVerified = token ->
            principal("tenant-blue", "https://api.example.test/payments",
                Instant.parse("2030-01-01T00:01:00Z"));
        var guard = new TenantBoundOpaqueTokenIntrospector(
            fakeVerified, AUD, CLOCK);
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("FAKE_AT"));
    }

    @Test
    void rejectsExpirationExactlyAtNow() {
        OpaqueTokenIntrospector fakeVerified = token ->
            principal("tenant-blue", AUD, CLOCK.instant());
        var guard = new TenantBoundOpaqueTokenIntrospector(
            fakeVerified, AUD, CLOCK);
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("FAKE_AT"));
    }
}
```

**This test only verifies the decorator.** `fakeVerified` does not call the AS, nor does it prove the token is active, that TLS/RS caller secret is valid, or that the RFC 7662 introspection response is valid. Add tests for wrong/missing `tenant_id`, wrong types, blanks, invalid regex, missing/overflowing `exp`, `aud` collection/string, duplicate audience behavior, and delegate exceptions.

### 35.1. Testing multi-tenant token policies

```java
@Test
void blueWriteDoesNotGrantRedWrite() {
    var principal = new DefaultOAuth2AuthenticatedPrincipal(
        "user-123",
        Map.of("tenant_grants", List.of(
            Map.of("tenant_id", "tenant-blue",
                   "scopes", List.of("orders:read", "orders:write")),
            Map.of("tenant_id", "tenant-red",
                   "scopes", List.of("orders:read")))),
        List.of());

    var authorizer = new TenantGrantAuthorizer();
    assertThrows(AccessDeniedException.class,
        () -> authorizer.requirePermission(
            principal, "tenant-red", "orders:write"));
    assertDoesNotThrow(() -> authorizer.requirePermission(
        principal, "tenant-blue", "orders:write"));
}
```

This is an **illustrative method** placed inside a JUnit class with imports for `Map`, `List`, `DefaultOAuth2AuthenticatedPrincipal`, `AccessDeniedException`, and the corresponding JUnit assertions. **Do not mix it into a single-tenant test class as a blended profile** if production only accepts `tenant_id`; test explicit contract versions.

### 35.2. Testing duplicate/malformed grants

Do not just test two well-formed Blue/Red tenants; also add:

- `tenant_grants` missing, null, or a map instead of a list.
- An item missing `tenant_id`.
- Two items with duplicate `tenant_id` but differing permissions.
- `scopes` containing numbers or objects instead of Strings.
- `tenant_id` values equal after normalization but different in raw form.
- Tenant count exceeding limit; scope count or string length exceeding limit.
- Correct `tenant_id` but wrong API `aud`.
- Global role/scope present while permission for the requested tenant is missing.

The goal is to prove **the parser is unambiguous and does not fail-open**.

## 36. HTTP integration tests with an Authorization Server stub

Unit tests in the previous section do not prove:

- Whether the Resource Server actually calls the AS over HTTP.
- Whether the **RS caller** credential is correct and permitted by the AS for introspection.
- How the Spring Security filter/provider behaves when the AS returns `active:false`/`429`/`401`.
- Whether the AS-verified token has the proper `tenant_id` type and the principal reaches the controller with the right scope/audience.

To verify, use **WireMock, MockWebServer, or an AS test stub**; keep the real Spring Boot `SecurityFilterChain`, `OpaqueTokenAuthenticationProvider`, and HTTP `SpringOpaqueTokenIntrospector`, replacing only the **AS endpoint with a stub**.

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP Integration Test
    participant R as Orders Resource Server
    participant I as Real Spring Opaque Introspector
    participant A as Mock Authorization Server
    participant D as Test Order Store
    T->>R: GET /tenants/blue/orders/123 + Bearer FAKE_BLUE_AT
    R->>I: introspect(FAKE_BLUE_AT)
    I->>A: POST /introspect + RS test credential
    A-->>I: HTTP 200 active=true, tenant_id=blue, aud=orders, scope=orders:read
    I-->>R: Verified principal
    R->>D: Query order 123 + tenant Blue + authorized owner
    D-->>R: Order if policy passes
    R-->>T: 200 only with correct tenant and object
```

### 36.1. Required stubbed outcomes

| AS response / scenario | RS expectation |
|---|---|
| HTTP 200 `active:true`, tenant Blue, aud Orders, scope read | Allow reading Blue only when owner/object policy passes |
| HTTP 200 `active:false` | Do not create principal; private controller does not run |
| HTTP 200 missing `tenant_id` | Tenant-bound decorator rejects |
| HTTP 200 `tenant_id` is array/map/number | Reject wrong type |
| HTTP 200 `tenant_id=red` on Blue URL | Tenant authorization rejects |
| HTTP 200 `aud=payments` | Audience decorator rejects even though tenant Blue matches |
| HTTP 200 `exp` equal to current time | Reject expired token |
| HTTP 200 `scope=orders:read` on POST | Reject missing `orders:write` |
| HTTP 401 from AS | Report RS caller credential failure; do not classify as revoked user token |
| HTTP 429 from AS | Do not create principal; dependency-busy policy |
| HTTP 5xx / timeout | Fail closed; do not serve stale |
| Malformed JSON or `active:"true"` | Do not coerce into a verified principal |
| Client-supplied AS URL | Never send raw AT to URLs outside allowlist |
| Two Blue/Red tokens with same `sub` | Never merge tenant authorization/cache |

### 36.2. Distinguishing test helpers from real HTTP introspection

In `spring-security-test`, `MockMvcRequestPostProcessors.opaqueToken()` lets you construct an authenticated principal to test route authorization. **This helper does not prove the AS was called**; a request using `.with(opaqueToken())` can bypass your custom audience/tenant introspector.

Therefore, two test groups are needed:

1. **Authorization unit/MVC:** test controller/service receiving a verified principal, matching/mismatched route tenant, valid/invalid owner/object.
2. **HTTP integration:** send a synthetic Bearer token through the real filter chain, have the mock AS return responses, and assert outbound `POST /introspect`, RS client authentication, parser/validator, and HTTP error mapping.

### 36.3. Do not assert only HTTP status

If a wrong-tenant test receives HTTP 403, you must still verify that **the business method did not run and no data mutation occurred**. A controller might execute a write first and then have a handler throw `AccessDeniedException` afterward—a 403 response alone does not prove data safety. Use spies/repository fixtures and transaction assertions to verify this.

## 37. Cross-tenant testing at the API and database

### 37.1. Blue/Red matrix

```text
AT_BLUE:
  verified tenant_id = tenant-blue
  scope = orders:read

AT_RED:
  verified tenant_id = tenant-red
  scope = orders:read

Fixtures:
  order-123 belongs tenant-blue, owner user-123
  order-987 belongs tenant-red,  owner user-123

With AT_BLUE:
  GET /tenants/tenant-blue/orders/order-123 => allowed by policy
  GET /tenants/tenant-red/orders/order-987  => denied

With AT_RED:
  GET /tenants/tenant-red/orders/order-987  => allowed by policy
  GET /tenants/tenant-blue/orders/order-123 => denied
```

**Sharing the same subject `user-123` across two tenants does not change the result.** Subject identity may be identical, but the **token's tenant-grant context** differs.

### 37.2. Cross-tenant object ID test

Send a Blue token and a Blue URL, but an `orderId` that actually belongs to Red:

```text
AT_BLUE + /tenants/tenant-blue/orders/order-987
  tenant route = blue, verified tenant = blue
  actual order 987 tenant = red
  => NOT FOUND / FORBIDDEN by disclosure policy
```

This test is critical because an application that only compares the route tenant with the token tenant can still suffer from **BOLA** if the repository queries `id` globally without filtering by `tenant_id`.

### 37.3. Cross-tenant write test

POST/PUT/PATCH/DELETE/exports/bulk APIs must guarantee:

- Never update/delete another tenant's rows.
- Never apply `tenant_id` from a client body to move objects between tenants unauthorized.
- Never write cross-tenant foreign keys, references, attachments, or notifications.
- SQL transactions/ORM hooks carry the proper tenant context.
- Audits record the real actor/tenant and never record the wrong tenant on rollback.

### 37.4. Testing PostgreSQL RLS / connection pool reuse

```text
Transaction 1: set tenant=blue, read blue rows, commit
Transaction 2: reuse same DB connection, set tenant=red
               ensure only red rows visible
Transaction 3: missing tenant context -> no sensitive rows visible
Transaction 4: rollback after error -> no tenant context leakage
Transaction 5: INSERT/UPDATE attempts against other tenant -> blocked
```

Run with the **actual application DB role**; testing with a database superuser can bypass RLS and therefore does not prove production isolation. RLS tests do not replace API auth tests.

## 38. HTTP status and error taxonomy on wrong tenant

| Scenario | Error category | Expected behavior |
|---|---|---|
| No Bearer sent to private API | Unauthenticated | Typically HTTP 401/challenge |
| Bearer inactive/revoked | Token authentication failure | 401 per RFC 6750 profile |
| Bearer active but wrong audience | Token not intended for resource | Authentication/authorization rejection per handler |
| Bearer active, right aud, missing scope | Insufficient scope | Typically 403 with appropriate Bearer challenge |
| Bearer active with tenant Blue, Red URL | Tenant authorization denied | 403/404 depending on information disclosure policy |
| Blue URL, order belongs to Red | Object/tenant isolation | Consistent 404/403; do not reveal owner |
| `tenant_id` missing/wrong type per contract | Insufficient verified metadata | Reject; no default tenant |
| AS HTTP 401 | Wrong **RS caller** credential | Dependency/config error, fail closed |
| AS HTTP 429/5xx/timeout | No fresh verdict | Fail closed; status such as 503 if error contract configured |

**Do not promise Spring defaults to returning 503 for every introspection error.** Authentication failures occur in the **security filter chain before controllers**, so `@RestControllerAdvice` may not catch them. When standardizing JSON/status/`WWW-Authenticate`, configure and test `AuthenticationEntryPoint`/failure handling at the security layer.

### 38.1. Avoid error messages that leak tenant info

Do not return:

```json
{
  "error": "forbidden",
  "detail": "Order 987 belongs to tenant-red, but your token is tenant-blue"
}
```

A cleaner, more consistent response:

```json
{"code":"RESOURCE_NOT_AVAILABLE","request_id":"req-123"}
```

When using 404 to hide object existence, avoid auxiliary list/search/export endpoints that leak resources and avoid obvious timing differences between “absent” and “exists in another tenant”.

## 39. Privacy-controlled multi-tenant observability

### 39.1. Metrics to track

| Metric/event | Purpose |
|---|---|
| `tenant_claim_missing_total` | AS contract or client/token profile error |
| `tenant_claim_type_invalid_total` | JSON/claim converter drift |
| `tenant_route_mismatch_total` | Client switch bug or cross-tenant abuse |
| `tenant_object_denied_total` | BOLA/IDOR attempts or policy denials |
| `cross_tenant_write_rejected_total` | Confirms wrong-tenant writes are blocked |
| `introspection_active_false_total` | AS confirmed token inactive |
| `introspection_as_caller_401_total` | RS client credential rejected |
| `introspection_429_total` | Rate-limit/dependency busy |
| `introspection_cache_hit_ratio` | Effectiveness of verified cache |
| `tenant_membership_revocation_to_denial_seconds` | Freshness after membership revocation |
| `tenant_switch_errors_total` | Client using old tenant token |
| `tenant_grants_schema_invalid_total` | Multi-tenant grants parser error |
| `rls_denied_rows_total` | Data access policy violations from DB telemetry if available |
| `untrusted_issuer_rejected_total` | Defends against issuer confusion/SSRF |

**Metric names are suggestions**, not automatically generated by Spring Security. Use **low-cardinality** labels such as `resource_server`, `issuer_alias`, `route_template`, `reason_code`, `deployment_version`. Avoid using raw ATs, emails, `sub`, unbounded tenant IDs, or token fingerprints as Prometheus labels.

### 39.2. Safe structured audit

```json
{
  "request_id": "req-123",
  "resource_server": "orders-api",
  "trusted_issuer_alias": "primary-as",
  "route_template": "/api/tenants/:tenantId/orders/:orderId",
  "authn_result": "verified",
  "authorization_result": "deny",
  "reason_code": "TENANT_CONTEXT_MISMATCH",
  "http_status": 403
}
```

In production, add canonical actor/tenant IDs **only in a secured system with proper access control**, never printing full principals/headers. Use request IDs for support instead of pasting tokens into tickets.

### 39.3. Alerts to separate

- `TENANT_CONTEXT_MISMATCH` spiking after a client release: possibly a token-switch race.
- `TENANT_OBJECT_DENIED` spiking from one source: possibly BOLA probing.
- `AS_CALLER_401` spiking on a deployment: possibly a broken secret rotation.
- `MEMBERSHIP_REVOKE_FRESHNESS` exceeding SLO: cache TTL/invalidation/AS replication lag.
- `RLS_CONTEXT_MISSING` or `TENANT_CONTEXT_LEAK`: data incident risk, investigate immediately.

Do not automatically treat every mismatch as an attack since legitimate client bugs occur; yet never ignore them because **tenant isolation is a sensitive boundary**.

## 40. Security testing matrix for “tenant context in tokens”

This matrix applies to the **single-tenant token profile** unless otherwise noted. The goal is to prove **no path permits using unverified metadata or tenant A's permissions to access tenant B**.

| Test case | Input/context | Expectation |
|---|---|---|
| Single-tenant Blue token | `active:true`, `tenant_id=blue`, `aud=orders`, scope read | Proceed only for Blue requests; still check object |
| Single-tenant Red token | `tenant_id=red` | Proceed only for Red |
| Blue token on Red URL | `AT_BLUE` + `/tenants/red` | Deny |
| Red token on Blue URL | `AT_RED` + `/tenants/blue` | Deny |
| Blue token, Blue URL, Red object ID | Global object ID of Red | Deny/404; do not query and return Red row |
| Blue token, Blue URL, Blue object with valid owner | Verified user/valid grant | Allowed per business state |
| Blue token, Blue URL, Blue object with different owner | Same tenant but different owner | Deny if owner policy requires |
| Tenant scope mismatch | `orders:read` calling POST | Deny missing `orders:write` |
| Audience mismatch | `aud=payments-api` calling Orders | Deny even though tenant Blue matches |
| Issuer mismatch | Token from AS outside allowlist | Deny; never send token to untrusted URL |
| Active missing | RFC 7662 response without `active` | Reject |
| Active string/number | `"active":"true"` or `1` | Reject; do not coerce type |
| Inactive | `active:false` | Do not create verified principal |
| Tenant claim missing | No `tenant_id` in single-tenant contract | Reject; do not default tenant |
| Tenant claim null | `tenant_id:null` | Reject |
| Tenant claim number | `tenant_id:42` | Reject type |
| Tenant claim object/list | `tenant_id:{}` or `[]` | Reject type |
| Tenant claim blank | `tenant_id:""` or whitespace | Reject |
| Tenant regex invalid | Unicode/case/format violating contract | Reject/canonical validation |
| Similar tenant names | `tenant-blue` vs `tenant-blue-copy` | Exact match, not substring |
| Tenant slug renamed | Old/new slug sharing canonical ID | Resolve registry; do not mis-grant permissions |
| Token `exp` missing | Orders policy requires `exp` | Reject |
| Token `exp` equals now | Expiry boundary | Reject |
| Token `exp` past | Expired | Reject |
| Token `exp` overflow | Out-of-range epoch | Reject safely without crashing |
| Token `exp` milliseconds | AS mistakenly returned wrong unit | Reject contract drift/range policy |
| Valid client_id but wrong tenant | OAuth client known to AS | Do not infer tenant membership |
| Same subject across issuers | `sub=123` in AS A and AS B | Do not merge identities |
| Membership disabled | Token issued before disablement | AS/RS revoke within freshness SLO |
| Tenant role downgraded | Writer → viewer | `orders:write` does not outlive allowed window |
| Refresh token used to switch tenant | Blue RT requesting Red AT | AS rejects if grant disallows |
| Multi-tenant grants missing | Multi-tenant token profile | Deny |
| Multi-tenant grants duplicate IDs | Two Blue entries with different permissions | Deny/schema conflict |
| Multi-tenant grants wrong type | Object instead of list | Deny |
| Multi-tenant scopes wrong type | List contains Number/map | Deny |
| Multi-tenant scope union | Blue write, Red read | Red POST rejected |
| Globalized tenant roles | Blue admin, Red viewer | Red does not receive Blue admin |
| Request tenant lacks grants | Green URL | Deny |
| Grant count limit | Thousands of tenant entries | Reject/quota |
| Unknown grant policy version | Unknown schema version | Reject/explicit migration |
| Fake client `X-Tenant-ID` | Blue token, Red header | Header grants no permissions |
| Fake client `X-User-ID` | Admin header | Grants no Authentication |
| Fake client `X-Issuer` | Untrusted URL | Do not send bearer to attacker |
| Fake tenant subdomain | Host/proxy rewrite | Cannot bypass registry/token binding |
| Header canonicalization | Encoded path, duplicate tenant header | Validate/reject ambiguity |
| API Gateway trusted identity | mTLS/verified assertion | Backend verifies integrity + tenant/object |
| API Gateway bypass | Direct backend request | Blocked by network/security chain |
| Service token without sub | `client_credentials` | Do not fabricate user principal |
| Service token with tenant allowlist | Worker handling Blue | Cannot process Red outside grant |
| DPoP token missing proof | Sender-constrained | Reject; do not downgrade to bearer |
| DPoP replay | Duplicate `jti` | Reject per profile |
| mTLS token wrong certificate | `cnf` mismatch | Reject |
| DB query missing tenant predicate | Global `findById(id)` | Test detects BOLA risk |
| DB query with tenant filter | `findByIdAndTenantId(...)` | Does not return cross-tenant row |
| RLS DB role bypass | Superuser/BYPASSRLS | Config test must reject deployment |
| RLS transaction-local state | Blue request then Red on pooled connection | Context does not leak |
| RLS missing context | Tenant not set | Deny rows/writes per policy |
| RLS UPDATE/INSERT | Violates `WITH CHECK` | Blocked by database |
| Cross-tenant foreign key | Blue order links Red object | Blocked by domain/DB constraints |
| Async queue forged event | Self-asserted tenant message | Worker does not execute if source unverified |
| Async worker reuse | Blue job then Red job | No thread/DB context leak |
| Export job tenant Blue | Queries invoices | Does not export Red rows |
| Client cache switched tenant | Blue/Red tabs | Does not display data across tenants |
| HTTP introspection AS 401 | Wrong RS caller secret | Do not treat user token as inactive |
| HTTP introspection AS 429 | Shared caller quota exhausted | Fail closed; do not auto-default tenant |
| HTTP introspection AS 503/timeout | AS unavailable | Do not accept unverified token |
| Introspection `active:false` after revoke | Revoked AT | Deny |
| Positive cache within TTL | Verified Blue principal | Used only for Blue and matching audience/context |
| Positive cache TTL expired | AS timeout | Do not serve stale |
| Cache key by `sub` only | User in two tenants | Test detects incorrect cross-tenant reuse |
| Cache result from different AS | Identical opaque token string | Do not merge issuer/caller contexts |
| Token cache past `exp` | Large configured TTL | Do not exceed expiration |
| AS replication lag | Revoke not yet propagated to other region | Measure revocation-to-denial SLO |
| Logging bearer token | Sentinel fake AT | Never appears in logs/traces/alerts |
| Logging tenant claims | PII/tenant data | Do not over-return or over-log data |
| Error 404 masking | Red object from Blue | Do not reveal true tenant in body |
| Method security | Controller called from job/internal path | Cannot bypass domain policy |
| App upgrade | Spring Security 6.x → 7.x | Parser/filter behavior regression tests |

### 40.1. System-level pass criteria

```text
Authn invariant:
  No trusted active token -> no authenticated principal.

Tenant invariant:
  Verified token tenant != requested canonical tenant -> deny.

Authorization invariant:
  Verified scope/tenant role does not bypass object-level policy.

Storage invariant:
  A tenant-scoped request never reads/writes a row of another tenant.

Failure invariant:
  AS unavailable / cache stale -> no fail-open.

Observability invariant:
  No raw AT, RS credentials or unrestricted PII in telemetry.
```

## 41. Runbook: suspected cross-tenant data leak

### 41.1. Detection and confirmation

A Blue customer reports being able to see Red's orders, or monitoring detects a spike in `tenant_object_denied_total`. This could be a client bug, data-partition bug, or genuine authorization vulnerability. Response workflow:

1. **Identify the route, HTTP method, and deployed release version** causing the incident; collect request IDs, without copying raw ATs.
2. Confirm whether **token `tenant_id` was verified by the AS** under the introspection contract or pulled from an untrusted header.
3. Compare **requested tenant** and verified tenant; inspect Unicode/canonical IDs, slug routing, and URL rewriting.
4. Check whether scopes/roles were unioned across multiple tenants.
5. Check repository queries for tenant predicates, object owner policies, and DB RLS.
6. Check whether principal/data caches are keyed by issuer/resource/tenant/policy.
7. Check indirect data-egress paths: exports, background jobs, webhooks, search, attachments, CDN.
8. Check AS membership/role changes and the revocation-to-denial window.
9. Identify affected tenants using authorized audit tools under retention policy; do not scatter PII while debugging.
10. If data exposure is confirmed, activate the incident-response/privacy process, isolate the faulty feature, and preserve audit evidence as required.

### 41.2. Safe mitigation

- Disable the faulty endpoint/query/export or roll back the release causing the bypass.
- Restore strict tenant/object authorization and DB isolation; never enable `permitAll` to “reduce 403s”.
- Revoke affected ATs/grants to the **minimum scope sufficient to stop the risk**, while assessing whether compromise is broader.
- Invalidate principal/data caches by tenant/policy/issuer as needed.
- Lower positive TTLs or require dynamic reauthorization for sensitive actions.
- Do not rely on user token switching/re-login to fix a server-side tenant filter bug.
- Verify the rollback/patch using **cross-tenant negative tests and a production-safe canary**.

### 41.3. Postmortem

Measure the time from report until no cross-tenant requests succeed, exposed resources, faulty policy/DB/lifecycle behavior, and test coverage gaps. Add invariants to CI (tenant Blue token + Red object must deny) and clear ownership for tenant schemas, AS contracts, authorization code, caches, and RLS migrations.

## 42. Roadmap to introduce tenant claims into a running system

Suppose a legacy API only has:

```json
{"active":true,"sub":"user-123","scope":"orders:read"}
```

After migration, AS/RS want to enforce:

```json
{
  "active": true,
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.test/orders",
  "exp": 1893456000,
  "tenant_id": "tenant-blue"
}
```

### 42.1. Phase 1 — Inventory permissions and data

- Define canonical tenant IDs, membership/role sources, and subject–issuer policy.
- Classify APIs containing tenant data, admin functions, public routes, and shared resources.
- Inventory queries/searches/exports/batches/queues lacking a tenant predicate.
- Document current AS token claims, issuer/audience, and tenant-switching flows.
- Measure AS introspection capacity, token lifetimes, revoke SLAs, and cache TTLs.

### 42.2. Phase 2 — Design the AS–RS contract

- AS issues `tenant_id` for the single-tenant profile and constrains scopes/audiences.
- If supporting multi-tenant grants, create an official **`schema_version`** and do not force global roles.
- RS requires properly typed fields, disallowing null/blank `tenant_id`.
- AS defines behavior when tenant membership is revoked.
- Separate service-account AT and user AT profiles if needed.

### 42.3. Phase 3 — Place guards before enforcing the new token

Deploy tenant-aware domain repositories/object policies and DB isolation first, adding telemetry for tokens missing tenants via safe event codes. For legacy ATs missing `tenant_id`, a **bounded compatibility window** approved by security review may be needed: restrict strictly to allowlisted clients/routes, verify the tenant at a trusted membership service, and never automatically fall back to an arbitrary default tenant.

**Do not keep “temporary” compatibility forever**; set deadlines and migration metrics free of raw tokens/PII.

### 42.4. Phase 4 — Update clients and gateway

- Clients request the right tenant-bound AT per AS profile; do not attach old tokens to new tenants.
- Gateway strips spoofed tenant/user headers.
- SPA partitions cached data by tenant; handles request races across multiple tabs.
- Background jobs move to secure event/service identities, without serializing raw ATs.
- Test multi-issuer registries and shared DB queries/RLS.

### 42.5. Phase 5 — Cutover

Once client adoption meets targets:

1. RS enforces contract-compliant `tenant_id` on protected routes.
2. Remove legacy “default tenant”/client header fallbacks.
3. Revoke/expire legacy ATs/grants per policy.
4. Flush old principal caches lacking tenant/issuer context.
5. Run cross-tenant negative tests in CI and canary/monitor post-rollout.

## 43. Misconceptions to avoid

**“The tenant is inside the opaque token, so the RS can decode the token to read it.”** False. The RS must use AS introspection or a trusted validation source.

**“RFC 7662 requires the `tenant_id` claim.”** False. That is an AS–RS profile extension, not a standard RFC tenant field.

**“`active:true` means the user can view all tenants.”** False. It only confirms the token is active; tenant, audience, scope, and object policies still apply.

**“`sub`, `client_id`, and `tenant_id` are the same thing.”** False. User identity, client identity, and data domain are distinct.

**“The tenant in the URL is always trustworthy.”** False. URL/header/body are client-selected and must be verified against verified grants and object ownership.

**“`scope=orders:read` is enough to read any order in the tenant.”** Not by default. Object/owner/role/domain policies are still required.

**“If tenant IDs are hard to guess, authorization is unnecessary.”** False. Obscurity does not replace access control.

**“Having admin permission in Blue makes you an admin in Red.”** False. Tenant roles/permissions do not have global scope unless the AS/policy explicitly says so.

**“For a token with multiple tenant grants, unioning all scopes is correct.”** False. That creates cross-tenant privilege escalation.

**“Switching tenants is just changing `X-Tenant-ID`.”** Not with tenant-bound ATs; an AS-approved token/grant for the new tenant is needed.

**“A refresh token can automatically issue a token for another tenant.”** Only if the AS grant/policy permits; it is not a default right.

**“A token with tenant Blue can read every Blue object.”** False. Owner, project, row state, and ACL must still be checked.

**“RLS is enough; Spring scope authorization is unnecessary.”** False. RLS does not know OAuth permissions without dedicated integration.

**“Scope authorization is enough; SQL tenant predicates are unnecessary.”** False. That invites BOLA/IDOR.

**“Persisting RLS context across pooled connections is convenient and harmless.”** Dangerous. It can leak tenant state between requests.

**“PostgreSQL RLS always blocks database superusers.”** False. Superusers/roles with bypass privileges can bypass RLS; DB roles must be reviewed.

**“INSERT operations only need `USING`.”** Insufficient for many policies; `WITH CHECK` is needed to constrain new/updated rows.

**“`tenant_id` from the AS does not need type validation.”** False. Malformed schemas or mixed types can break authorization.

**“Ignore `exp` because the AS already said active.”** If the application contract requires expiration, the RS must check it—especially for caching.

**“AS returning HTTP 401 means tenant membership was revoked.”** Not necessarily; it usually means the RS caller credential is wrong.

**“On AS 429/timeout, assign a default tenant to preserve availability.”** That is fail-open.

**“Caching solely by `sub` is fine because the user doesn't change.”** False. One user can have multiple tokens/tenants/issuers/permissions.

**“An expired `active:true` cache can be used during an AS outage.”** No. It may ignore revocation.

**“Revoking tenant membership immediately informs every RS.”** Not guaranteed if AS replica lag or positive cache TTLs exist; an SLO is needed.

**“Selecting the AS endpoint from `X-Issuer` makes multi-tenancy more flexible.”** Dangerous if untrusted; it enables SSRF/token leakage.

**“Two issuers with the same `sub=123` represent the same person.”** No. Subjects are scoped to an issuer namespace.

**“The gateway sending `X-Verified-Tenant` is sufficient even if the backend is public.”** No. Clients can spoof/bypass; trusted transport/assertions are needed.

**“DPoP only needs a parser to read `cnf.jkt`.”** No. You must verify the current request's proof.

**“mTLS between microservices replaces business tenant authorization.”** No. Workload identity is distinct from tenant/user grants.

**“An async worker can reuse an HTTP request's `SecurityContext` from a queue.”** Risks raw AT/PII exposure and stale permissions.

**“Export jobs don't need tenant authorization because the enqueuer logged in.”** False. Tenant/data must be protected at execution time per risk policy.

**“A unit test using `opaqueToken()` proves AS introspection.”** No. It fakes an authenticated principal; an HTTP AS stub is needed.

**“An API returning 403 guarantees no data leak.”** Insufficient. You must verify that no data/side effects occurred before the exception was thrown.

**“Seeing a 404 is enough to hide existence.”** Not necessarily; search/list/timing/attachments can still leak it.

**“Tenant IDs aren't secrets, so exposing all memberships is safe.”** No. It can reveal customers, permission structures, and business relationships.

## 44. Implementation checklist for tenant-aware opaque tokens

1. **Define an immutable canonical tenant ID**, properly namespaced to the issuer/registry.
2. Decide between **single-tenant AT or multi-tenant grants** and document the architectural rationale.
3. With single-tenant ATs, **bind each AT to one tenant**; client switching does not alter headers to widen privileges.
4. With multi-tenant grants, **keep permissions per tenant**; do not union global scopes.
5. The AS verifies **membership/grant/client/scope/audience** before issuing a tenant-bound AT.
6. Do not default the tenant to user `sub` or OAuth `client_id`.
7. Use RFC 7662 introspection from a trusted AS; `active` must be a JSON boolean.
8. **`tenant_id` is a contract extension claim** with schema/type/version validation.
9. The RS checks `aud` separately from tenant and `scope`.
10. If `exp` is required by policy, reject when missing/malformed/expired.
11. Only create `OAuth2AuthenticatedPrincipal` after verified introspection.
12. Never return a fake/default-tenant principal on AS timeout/429/401 caller credential error.
13. Compare route/header tenant selectors against **verified tenant/grants**.
14. **Object ownership, tenant membership, and business ACLs** must be checked in the domain service.
15. Query the database by tenant; never read by global ID and omit the filter.
16. Apply composite keys/indexes and cross-tenant foreign-key constraints per the data model.
17. With PostgreSQL RLS, configure `USING` + `WITH CHECK` and the proper application role.
18. Use transaction-local tenant context and test pooled connection reuse and rollbacks.
19. Never trust client-supplied `Host`, `X-Tenant-ID`, `X-Issuer`, or gateway identity headers on their own.
20. If the Gateway performs auth, protect transport/context integrity and block direct-backend bypass.
21. Multi-issuer setups must use an allowlisted AS registry; never send raw ATs to untrusted URLs.
22. Use issuer-qualified subject/tenant IDs to avoid identity collisions across IdPs.
23. For service tokens, define separate workload-to-tenant entitlements instead of fabricating a user subject.
24. Never send raw bearer ATs into message queues, logs, URLs, or browser analytics.
25. Jobs/exports must carry trusted tenant context and reauthorize per policy when needed.
26. For DPoP/mTLS-bound ATs, verify the proof/certificate on every request.
27. Caching requires issuer/RS caller/audience/policy context and an HMAC fingerprint where appropriate.
28. Positive TTL **must not exceed `exp`**; also respect the membership/revoke freshness budget.
29. Membership revocation must update AS token state/epoch/invalidation within the SLO.
30. Do not serve stale positive caches when the AS is unavailable.
31. Negative-cache `active:false` cautiously with AS replica lag / newly issued ATs.
32. Test tenant switching across tabs and per-tenant client data caches.
33. Test Blue tokens on Red and vice versa, covering GET/POST/UPDATE/DELETE.
34. Test an order belonging to Red while both URL and token are Blue, preventing BOLA.
35. Test multi-tenant role union/duplicate grants/unknown schemas/wrong types.
36. Test Spring `SecurityFilterChain` scopes and tenant/audience decorators.
37. Write HTTP integration tests with an AS stub, verifying RS caller credentials and error taxonomy.
38. Test PostgreSQL RLS with the **actual DB role** and pooled connection reuse.
39. Test async jobs, exports, notifications, and storage signed download links.
40. Emit telemetry for tenant-context mismatches and object denials without leaking PII/tokens.
41. Monitor revocation-to-denial SLO across all RSs/regions.
42. Maintain a cross-tenant incident runbook, owner, and safe rollback procedures.
43. During migration, enforce a bounded compatibility window and remove default-tenant bypasses.
44. Check Spring Boot/Security versions and BOMs before copying builders/custom handlers.
45. Review the security model whenever adding a new tenant, AS, or API domain.

## 45. Conclusion

**Tenant context in tokens** is not a claim that provides automatic security. In an opaque access token architecture, tenant metadata must be issued/controlled by the Authorization Server based on **trusted memberships and grants**, and retrieved by the Resource Server via **verified introspection**. The `tenant_id` field is typically an AS–RS profile extension, distinct from `sub`, `client_id`, `aud`, and `scope`. An active token with the right audience and scope still **must not** access another tenant's objects if domain policy forbids it.

The most auditable architecture typically uses **one active tenant per access token**, whereas tokens carrying multiple tenant grants must evaluate permissions **for the exact requested tenant**, never unioning scopes/roles. Security must span multiple layers: **verified principal → tenant context matching → scope/role permission → object/row authorization → database tenant isolation**, combined with sender constraints, AS caller permissions, cache TTL/revocation freshness, multi-issuer trust, and protection of async flows.

Success criteria are not merely “Blue user can read Blue Orders,” but more importantly that **Blue can never read/write Red's data**, even when knowing object IDs, tampering with headers, switching tabs, facing stale caches, during AS failures, or in background workers. Those invariants must be proven via **negative tests, HTTP introspection tests, and realistic staging data**, and continuously monitored through privacy-controlled audits and metrics.

## 46. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): Client/AS/RS roles, grants, and scopes.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer presentation, `invalid_token`, and `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, optional/extension metadata, AS caller authentication/authorization, caching, and privacy.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource identifiers, `resource`, and audience restriction.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): token exchange/delegation when supported by the AS and permitted by policy.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token revocation and grant revocation.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): sender-constrained tokens via mTLS.
- [RFC 9449 — Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): `cnf.jkt`, signed proofs, and replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth security, audience restriction, and token handling.
- [Spring Security 6.5 — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html): default introspection and custom `OpaqueTokenIntrospector`.
- [Spring Security 6.5 — Authorize HttpServletRequests](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/authorize-http-requests.html): route authorization.
- [Spring Security — OpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): interface returning `OAuth2AuthenticatedPrincipal`.
- [Spring Security — Reactive OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): WebFlux with `ReactiveOpaqueTokenIntrospector`.
- [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html): `USING`, `WITH CHECK`, RLS bypass, and policy semantics.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): risk of accessing wrong-tenant objects.

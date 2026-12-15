# Tenant-Specific Scope

In a multi-tenant SaaS system, a single API can serve hundreds of organizations (tenants). A user belonging to tenant A may be permitted to read A's orders but must not see tenant B's data. Similarly, a service account belonging to tenant A must not use its token to manipulate another tenant's resources. **Tenant-specific scope** expresses access permissions within a tenant context, combined with a trusted tenant identifier and resource-level authorization checks.

The **Tenant-specific scope** lesson belongs to the **Multi-tenant** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. This topic should be understood alongside the trust model and secure token lifecycle: distinguishing JWTs, opaque tokens, access tokens, and refresh tokens; understanding issuance, claims verification, scopes, audiences, storage, revocation, and preventing token theft or replay in OAuth 2.0/OIDC.

After this lesson, you will be able to:

- Distinguish an **action scope** from a **tenant context** and resource-level permissions.
- Design tokens bound to a specific tenant or an authorized set of tenants.
- Evaluate when to use generic scopes paired with a tenant claim versus tenant-namespaced scopes.
- Verify issuer, audience, subject, client, tenant, scope, and token status at the resource server.
- Prevent unauthorized tenant switching, IDOR/cross-tenant access, confused deputy attacks, and tenant-mixed cache keys.
- Design flows for tenant switching, client credentials, token exchange, revocation, and data isolation testing.

## 1. The Tenant-Scoped Authorization Problem

Suppose a SaaS platform has two organizations:

- **Tenant A:** `tenant-acme`, employee Alice and service `acme-order-worker`.
- **Tenant B:** `tenant-north`, employee Bob and service `north-order-worker`.

The API uses a shared endpoint:

```http
GET /orders/ord-1001 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
```

If the system only checks that the token has the `orders:read` scope, it only knows which type of resource the subject may read. It does not yet know **which tenant's data may be read**. If the backend queries by `orderId` without constraining the tenant, Alice can try swapping the ID for Bob's order.

Proper access control must evaluate simultaneously:

1. The token was issued by a trusted issuer and is still valid.
2. The token is intended for the receiving API/resource server (matching `audience`).
3. The token grants permission for the action, e.g., `orders:read`.
4. The token or authentication context identifies the tenant in which the subject is allowed to operate.
5. The subject/caller is authorized for that tenant and has permission on the specific record.

**Tenant-specific scope does not replace tenant authorization.** Scope is only one input to the authorization decision; the backend must still verify the subject–tenant–resource relationship and apply a tenant constraint in data queries.

## 2. Distinguishing Scope, Tenant, and Audience

| Concept | Question | Example |
|---|---|---|
| **Subject (`sub`)** | Who is the authenticated/authorized principal? | `user-42` or a service identifier per profile |
| **Client identity** | Which application is requesting or using the token? | `order-worker-prod` |
| **Tenant context** | Which organization/data space is the request operating in? | `tenant-acme` |
| **Scope** | Which actions is the token permitted to request? | `orders:read`, `orders:create` |
| **Audience (`aud`)** | Which resource server is the token intended for? | `orders-api` |
| **Resource authorization** | Does the subject have permission on the specific order? | Alice may view `ord-1001` belonging to `tenant-acme` |

These fields do not substitute for one another:

- `aud=orders-api` does not tell which tenant is allowed.
- `scope=orders:read` does not restrict data to the user's tenant.
- `tenant_id=tenant-acme` does not automatically grant read or write permissions on orders.
- `sub=user-42` does not prove the user is still a member of tenant A if membership was revoked.

OAuth 2.0 defines scopes as permission-range strings agreed upon by the authorization server and resource server. **OAuth does not mandate a specific tenant-specific scope syntax**. Claims like `tenant_id`, `tenant_ids`, or `active_tenant` are typically custom claims defined by contract between the AS and API. The resource server must know clearly which claims are trusted and how to interpret them.

## 3. Three Ways to Express Tenant-Scoped Permissions

### 3.1. Generic Scope + Tenant Claim (Usually Easiest to Manage)

The token carries action-based scopes along with an AS-verified tenant claim:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read orders:create",
  "tenant_id": "tenant-acme",
  "exp": 1795509000
}
```

In this model:

- `orders:read` indicates the granted action.
- `tenant_id=tenant-acme` binds the token/context to the active tenant.
- `orders-api` verifies both scope and tenant, then checks that the order belongs to that tenant.

This is usually the easiest approach to scale across many tenants: scope names stay stable without needing to create new scopes per tenant. However, the tenant claim must be issued by the AS based on verified membership/authorization; it must never be copied directly from a client header or query string.

### 3.2. Tenant-Namespaced Scope

A system may define scopes such as:

```text
tenant:tenant-acme:orders:read
tenant:tenant-acme:orders:create
tenant:tenant-north:orders:read
```

The scope encodes both tenant and action in a single string. This is a **system-specific convention**, not standard OAuth 2.0 syntax. The resource server must parse it according to an agreed grammar and validate every component accurately.

The advantage is that policies can visibly inspect the tenant inside the granted permissions. Drawbacks:

- The number of scopes grows as tenants × actions.
- Tokens grow long and hard to manage when a user belongs to many tenants.
- Switching tenants, changing membership, or revoking one tenant may require reissuing tokens.
- Parsing bugs easily occur if tenant IDs contain delimiter characters or are inconsistently encoded.

Use this only for concrete governance reasons, a bounded number of tenants, or when the AS/policy engine handles namespaces cleanly. Never use scope strings to replace membership and record-level permission checks.

### 3.3. Token Containing a List of Authorized Tenants

A token might carry:

```json
{
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "tenant_ids": ["tenant-acme", "tenant-north"]
}
```

This can fit cases where an application genuinely needs cross-tenant access within one session. However, a leaked token widens the exposed data blast radius; membership changes may not take effect until the token expires or is revoked. If the API supports tenant switching, it is generally safer and easier to audit when issuing/exchanging tokens for **one active tenant at a time**.

| Model | Token Scope | Pros | Risks/Trade-offs |
|---|---|---|---|
| Generic scope + `tenant_id` | One tenant per token | Stable scopes, compact token, easy tenant switching via new token | Must verify tenant claim and membership |
| Tenant namespace in scope | One or more tenants per scope | Tenant/action immediately visible in permissions | High cardinality, complex parsing/versioning |
| `tenant_ids` list | Multiple tenants | Fewer token requests for multi-tenant workflows | Wide blast radius, stale claims, hard per-tenant revocation |

## 4. Issuing Tokens in a Tenant Context

### 4.1. User Selects a Tenant

Suppose Alice is a member of `tenant-acme` and `tenant-north`, but only has order read permission in Acme. After user authentication, the application selects tenant Acme. The AS must verify:

1. The user is authenticated and the input session/token is still valid.
2. `user-42` is genuinely a member of `tenant-acme`.
3. Membership is active, not locked or revoked.
4. The user is authorized to request scope `orders:read` in this tenant.
5. The client/application is allowed to request audience `orders-api`.

Then the AS issues an access token bound to the verified tenant. The tenant selection parameter may be a custom AS extension or part of the token issuance flow; **the client-sent value is only a request**, not proof of membership.

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant C as Client/BFF
    participant A as Authorization Server
    participant O as orders-api
    U->>C: Select tenant-acme
    C->>A: Request token for tenant-acme, orders:read
    Note over A: Verify user, client, membership, and policy
    A-->>C: Access token T (tenant_id=tenant-acme)
    C->>O: GET /orders + Bearer T
    Note over O: Verify token, scope, tenant, and record
    O-->>C: Only authorized tenant-acme data
```

If Alice selects `tenant-north` without having order read permission there, the AS must deny the request or issue only genuinely permitted rights. Never issue a token simply because the client sent an existing tenant ID.

### 4.2. Service Account Operating Within a Tenant

For machine-to-machine calls, service identity and tenant context must also remain distinct. For example, `acme-order-worker` is granted permission to call `inventory-api` to reserve stock for tenant Acme:

```text
client_id = acme-order-worker
aud      = inventory-api
scope    = inventory:reserve
tenant_id = tenant-acme
```

The AS must verify that the service account is allowed to operate for tenant Acme. Never infer tenant permissions from a client ID name, namespace, or self-sent header from the service. If one worker serves multiple tenants, policy must restrict the allowed tenant set and the resource server must validate every request.

### 4.3. Switching Tenants Within a Session

When Alice switches from Acme to North, the application must not merely swap a header:

```http
X-Tenant-ID: tenant-north
```

while keeping the old token. The old token has `tenant_id=tenant-acme`; a request specifying `tenant-north` must be rejected due to a tenant context mismatch.

The proper flow is to request the AS to issue a new token or exchange the token per policy to obtain `tenant_id=tenant-north` with the right scope and audience. The old token may be kept in the session if the app needs to switch back to Acme, but tokens must be isolated by context and lifetime; never mix token caches across tenants.

## 5. Verifying Tenant-Specific Scope at the Resource Server

An access token may be a JWT or opaque:

- **JWT:** the resource server verifies the signature using keys from a trusted issuer, checking `iss`, `aud`, `exp`, `nbf`, token type, scope, and tenant claim per profile.
- **Opaque token:** the resource server/gateway calls introspection on the AS; besides `active`, it must verify tenant, audience, scope, and expiry attributes per the AS contract.

Never use JWT decoding as a substitute for signature verification. Never trust `tenant_id` in the payload until the token has been verified and the claim is known to come from a trusted issuer.

### Verification Flow

Suppose a request arrives:

```http
GET /tenants/tenant-acme/orders/ord-1001 HTTP/1.1
Authorization: Bearer <access-token>
X-Tenant-ID: tenant-acme
```

The backend should perform:

1. Authenticate the token and extract trusted principal/claims.
2. Validate issuer, audience, timestamps, token type, and revocation status per policy.
3. Verify exact scopes, e.g., `orders:read`.
4. Extract the tenant context from the verified token or context.
5. If the request provides a tenant ID, compare it against the trusted tenant context; reject on mismatch.
6. Check that the subject/client holds an active membership and current permissions in the tenant if policy requires live status checks.
7. Query data with a mandatory tenant predicate, then check permissions on the specific resource.

`X-Tenant-ID` in the example is merely a client routing/context hint; it is **not authentication evidence**. The backend must match it against the verified tenant, or ignore it and derive the tenant directly from the token.

### Decision Table

| Token | Request Tenant | Scope | Result |
|---|---|---|---|
| `tenant_id=tenant-acme` | `tenant-acme` | `orders:read` | Proceed to record-level permission check |
| `tenant_id=tenant-acme` | `tenant-north` | `orders:read` | Deny due to tenant mismatch |
| `tenant_id=tenant-acme` | `tenant-acme` | Only `orders:write` | Deny read action |
| `tenant_id=tenant-acme` | Omitted | `orders:read` | May use token's tenant per API contract |
| No tenant binding | `tenant-acme` | `orders:read` | Accept only if another explicitly designed membership/context check succeeds |
| Token wrong audience | `tenant-acme` | `orders:read` | Deny; right scope and tenant cannot compensate for wrong audience |

## 6. Preventing Cross-Tenant Access in the Data Layer

A common bug is validating the token and scope properly while querying data solely by ID:

```sql
SELECT *
FROM orders
WHERE order_id = :orderId;
```

If `order_id` is guessable or leaked, the request can retrieve another tenant's data. The query must bind the verified tenant:

```sql
SELECT *
FROM orders
WHERE order_id = :orderId
  AND tenant_id = :authorizedTenantId;
```

`authorizedTenantId` must come from a trusted principal/authorization context, never directly from the request body or query string.

Layered defenses that can work together:

- **Repository/service layer:** all tenant-owned queries take a mandatory tenant context.
- **Database row-level security (RLS):** where supported, enforce tenant predicates at the database to reduce the risk of a code path forgetting a filter.
- **Foreign keys and uniqueness:** consider composite keys `(tenant_id, resource_id)` so table relationships cannot link across tenants.
- **Background jobs:** messages/jobs must carry a trusted-origin tenant context; workers verify tenant and scope before executing.
- **File/object storage:** buckets/keys/paths must include the tenant; never rely solely on a client-supplied object URL.
- **Search/index/cache:** filter by tenant in queries and indexes; avoid returning cross-tenant data via cache or autocomplete.

RLS does not replace application-layer authorization; conversely, the application should not assume RLS is enabled if migrations or connection pools are misconfigured. With connection pools, set the tenant context per transaction and safely reset it when returning or reusing connections to prevent tenant leakage across requests.

### Tenant Isolation at the Cache Layer

Cache keys must include the tenant context whenever results depend on the tenant:

```text
cache_key =
    tenant_id
    + resource_type
    + resource_id
    + action
    + authorization_policy_version
```

Never use keys consisting only of `orderId` or `sub` when data or permissions depend on the tenant. Token caches must also partition by issuer, subject/client, tenant, audience, and scope context; Acme's token must not be reused for a North request.

For HTTP response caching, sensitive data should generally return `Cache-Control: no-store`. If shared caching is needed, design cache keys and invalidation by tenant/principal, and verify that reverse proxies/CDNs do not strip headers affecting authorization.

## 7. Tenant-Specific Scope in JWTs and Opaque Tokens

### 7.1. JWT with a Tenant Claim

Illustrative payload:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read orders:create",
  "tenant_id": "tenant-acme",
  "exp": 1795509000,
  "jti": "tok-acme-42"
}
```

Here `tenant_id` is a custom claim, not a mandatory standardized claim for every JWT/OAuth deployment. The contract between the AS and API must specify:

- Who is authorized to issue/write the tenant claim.
- Whether the claim represents an active tenant or a set of authorized tenants.
- Whether the claim can change during the token's lifetime or requires issuing a new token.
- The canonicalization/format of the tenant ID; whether it is case-sensitive or supports aliases.
- How the backend handles missing claims, null claims, duplicate claims, or non-existent tenants.

Do not place sensitive data or oversized membership lists inside tokens. Tokens can end up stored on clients, proxies, or logs if misconfigured; include only the minimum claims needed for decisions.

### 7.2. Opaque Token with Introspection

For an opaque token, the AS may return:

```json
{
  "active": true,
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "tenant_id": "tenant-acme",
  "exp": 1795509000
}
```

The resource server trusts responses only from an introspection endpoint authenticated over TLS with the resource server's credentials. Handle timeouts fail-closed for unverified requests; do not assume every AS returns `tenant_id` unless defined in the contract.

### 7.3. Tenant Scope Encoded in Scope Strings

Example:

```text
tenant:tenant-acme:orders:read
tenant:tenant-acme:orders:create
```

The resource server must parse token scopes into exact elements, never using `contains("orders:read")` on an unparsed string. If tenant IDs can contain delimiters, enforce a uniform escaping/encoding rule or use a separate claim to avoid ambiguity.

If scope strings contain tenants, clients must never be allowed to inject `tenant:tenant-north:orders:read`. The AS must grant scopes strictly based on verified membership and policy. The backend must still compare the tenant in the scope against the accessed resource's tenant.

## 8. Token Exchange When Switching Tenant or Resource

A service may need to exchange an incoming token for one targeting a different audience or a new tenant context. OAuth 2.0 Token Exchange (RFC 8693) can support this when implemented by the AS and permitted by policy.

For example, a user holds token `T1` for `portal-api`, tenant Acme. The BFF wants to call `orders-api`:

```mermaid
sequenceDiagram
    autonumber
    participant B as BFF
    participant A as Authorization Server
    participant O as orders-api
    B->>A: Exchange T1, audience=orders-api, scope=orders:read
    Note over A: Verify subject, client, tenant-acme membership
    A-->>B: T2 (aud=orders-api, tenant_id=tenant-acme)
    B->>O: GET /orders + Bearer T2
    Note over O: Verify T2 and order permissions
    O-->>B: Only tenant-acme data
```

If the BFF wants to switch to tenant North, it must not tamper with `T2`'s `tenant_id` claim. It must request the AS to issue/exchange a token in North's context; the AS verifies that Alice has corresponding membership and scope in North. Otherwise, the exchange is denied.

For service-to-service exchange, the AS must also check:

- Which client/actor is requesting the exchange.
- Whether the subject token is valid and what its source tenant context is.
- Whether the target tenant falls within the subject/actor's delegation scope.
- Whether the target audience/resource and scope are permitted for that tenant.
- Whether the new token has an appropriate lifetime and preserves required actor/subject context.

Do not assume token `T2` is automatically revoked when `T1` is revoked. Impact depends on whether the AS tracks source-to-exchanged token links, token format, and the resource server's status-checking mechanism. For sensitive tenants, use short TTLs or revocation/introspection mechanisms matching revocation goals.

## 9. Tenant-Specific Scope for Service Accounts

A service account may be authorized to operate for a single tenant or a set of tenants:

| Service Account | Audience | Scope | Tenant Binding |
|---|---|---|---|
| `acme-order-worker` | `inventory-api` | `inventory:reserve` | `tenant-acme` |
| `north-order-worker` | `inventory-api` | `inventory:reserve` | `tenant-north` |
| `billing-worker-acme` | `payments-api` | `payments:charge` | `tenant-acme` |

Two clients share the `inventory:reserve` scope but have different tenant bindings. `inventory-api` must verify caller identity and tenant context, then reserve inventory only within the matching tenant.

A shared multi-tenant worker can be authorized against an AS-approved list of tenants, though blast radius must be weighed. For sensitive tasks, consider separate per-tenant service accounts or exchanging short-lived tokens for the active tenant. Never use a single global client secret with permissions over all tenants without commensurate justification and controls.

If a message queue carries `tenant_id`, the worker must verify that the message came from a trusted producer/queue and that the tenant falls within the service account's allowed scope. A header or message field sent by the caller does not become an authorization context on its own.

## 10. Tenant Switching, Membership, and Token Lifecycle

### 10.1. Membership Changes

A user may be removed from a tenant, suspended, or lose a role while their access token is still unexpired. Offline-verified JWTs cannot know updated membership when claims are a snapshot from issuance time.

Options:

- Short access token lifetimes to narrow the stale-permission window.
- Introspection or live membership checks at the API for sensitive operations.
- Revocation/denylist or invalidation events to block revoked tokens/sessions.
- Active-tenant-scoped tokens to shrink the impacted scope.
- Resource-level permission checks in the backend even when scope and tenant claim are valid.

### 10.2. Refresh Tokens

Refresh tokens are used with the AS to obtain new access tokens, never to call APIs directly. On refresh, the AS must re-apply current policy: is the tenant membership still active, are the scopes still granted, is the client still authorized? Never let an old refresh token preserve access to a tenant the user was removed from.

With refresh token rotation, handle concurrent refresh requests properly, detect reuse per AS capabilities, and store new tokens securely. A BFF must bind authorized clients/refresh tokens to the right subject, client registration, and tenant context; never use Acme's refresh token to obtain a token for North unless the AS verifies permissions.

### 10.3. Caching and Lifetimes

Caches for introspection, token exchange, or authorization decisions must partition by tenant. TTL must not exceed `exp`, AS caching headers, or the acceptable revocation delay budget. Cache hits must never extend `active=true` indefinitely.

A conceptual cache key:

```text
cache_key =
    issuer
    + token_fingerprint
    + subject_or_client
    + tenant_context
    + audience
    + scope_context
    + policy_version
```

When membership or tenant policy changes, invalidate by version/event or wait out the TTL within the defined SLA. Never key a cache solely by `sub`, as the same user can have different tenants and scopes.

## 11. Common Security Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Trusting client-sent `X-Tenant-ID` | Client switches tenants arbitrarily | Derive tenant from verified token/context; cross-check header if used |
| Checking only `orders:read`, omitting tenant | Cross-tenant data access | Enforce tenant binding and resource authorization |
| Checking only tenant claim, omitting scope | User reads/writes beyond granted actions | Check scope per HTTP method + route |
| Trusting tenant ID in body/path | IDOR or confused deputy | Derive tenant from principal; verify resource ownership |
| Using a multi-tenant token for all requests | Large blast radius if token leaks | Active-tenant tokens or restricted tenant lists |
| Using namespaced scopes with substring matching | Accidental tenant/action match | Parse grammar strictly, verify exact membership |
| Allowing client to inject tenant-scoped strings into scope | Privilege escalation | AS issues scopes only after verifying membership |
| Caching by `sub` or bare resource ID | Mixed tenant data/permissions | Include tenant, audience, scope, and policy context in cache key |
| Switching tenants via header alone | Old token stays bound to prior tenant | Request/exchange a token for the new tenant |
| Membership revoked while JWT still unexpired | Stale permissions remain usable | Short TTL, revocation/introspection, and live policy checks |
| Token with `aud=portal-api` used to call `orders-api` | Wrong-resource token | Token exchange or access token with the right audience |
| Single global service account across all tenants | One workload can pivot across tenants | Per-workload and per-tenant accounts/credentials/policies |
| RLS context not reset in connection pool | Subsequent request inherits prior tenant | Set/reset inside transaction, test connection reuse |
| HTTP response caching without tenant partitioning | Tenant A's data served to B | `no-store` for sensitive data or proper cache partitioning |
| Mixing refresh tokens/token caches across tenants | Issuing tokens for wrong tenant | Partition token stores by subject/client/tenant |
| Over-logging tokens or tenant data | Credential and customer data leaks | Redaction, minimization, access control, and auditing |

## 12. Testing Tenant Isolation

Create at least two tenants, `tenant-acme` and `tenant-north`, each with its own users, service accounts, and orders. Use test tokens issued by a trusted AS:

| Test Case | Token/Request | Expected Result |
|---|---|---|
| Valid same-tenant read | Token `tenant_id=tenant-acme`, scope `orders:read`, read Acme order | Succeeds if record permissions pass |
| Cross-tenant read | Acme token reading North order | 403/404 per policy; return no body or metadata |
| Spoofed header | Acme token with `X-Tenant-ID=tenant-north` | Reject tenant mismatch |
| Missing scope | Acme token with only `orders:create`, calling GET | 403 |
| Wrong audience | Token with `aud=portal-api`, calling `orders-api` | 401 |
| Revoked membership | Unexpired old token after user left tenant | Blocked within published revocation/membership policy |
| Non-existent tenant ID | Requesting random tenant | AS issues no token; API leaks no data |
| Malformed namespaced scope | `tenant:tenant-acme:orders:read-extra` | Not treated as `orders:read` |
| Multi-tenant token | Tenant list includes Acme/North | Access only granted tenants and allowed actions |
| Cross-tenant cache mixing | Same `sub`, sequential requests for Acme then North | No reuse of wrong-tenant response/token cache |
| Refresh after tenant removal | Old Acme refresh token | AS re-evaluates current membership; does not preserve old access forever |
| Exchange to switch tenants | T1 Acme requests T2 North | Succeeds only if AS verifies North membership/delegation |
| Cross-tenant service account | `acme-order-worker` sends request for North | Denied |
| Background job | Message claims tenant North while worker is Acme-only | Does not execute |
| Database RLS | Direct query omitting application tenant predicate | RLS still blocks cross-tenant reads if configured |
| Connection pool reuse | Acme request followed by North on the same connection | Context is reset; no tenant leakage |
| Expired/revoked token | `exp` passed or introspection `active=false` | 401, even after old cache TTL expires |

Testing must cover APIs, repositories, databases, caches, search, object storage, message consumers, and background tasks. Testing only gateway endpoints is insufficient if backend services can be called directly.

## 13. Illustrative Policy Example

Conceptual policy for `orders-api`:

```yaml
resourceServer:
  issuer: https://id.example.com
  audience: orders-api

tenantAuthorization:
  tenantClaim: tenant_id
  requireActiveMembership: true
  rejectClientTenantMismatch: true

routes:
  - method: GET
    path: /orders/**
    requiredScopes: [orders:read]
    resourceTenantField: tenant_id

  - method: POST
    path: /orders
    requiredScopes: [orders:create]
    resourceTenantFromVerifiedPrincipal: true

  - method: POST
    path: /orders/*/cancel
    requiredScopes: [orders:cancel]
    resourceTenantField: tenant_id

cache:
  authorizationDecision:
    includeTenant: true
    includePolicyVersion: true
    absoluteExpiration: true
```

This is an illustrative configuration, not a default schema for Spring Security, a gateway, or any specific authorization server. Actual route/action mappings and tenant predicates must be implemented in the application; a declarative policy has no effect unless enforced.

## 14. Design and Operations Checklist

- **Define the tenant model:** canonical tenant ID, user/service–tenant relations, membership status, permissions, and data ownership.
- **Choose token representation:** generic scopes + tenant claim usually scale best; tenant namespaces or tenant lists only when justified with matching governance.
- **Issue tokens from trusted sources:** AS verifies membership/client/delegation before writing tenant claims or granting tenant-specific scopes.
- **Bind audience and scope:** each resource server validates its own audience, proper action scopes, and valid token type.
- **Never trust client-declared tenants:** headers/paths/bodies are inputs only; compare against the verified tenant context.
- **Protect data everywhere:** every query, cache, search, object storage, queue, and background job must maintain the tenant boundary.
- **Manage the lifecycle:** define SLAs for access token lifetimes, refresh, token exchange, revocation, introspection/JWKS caching, and membership changes.
- **Isolate service accounts:** issue credentials, audiences, scopes, and tenant grants only to workloads that need them.
- **Observability and auditing:** log subject/client, tenant, audience, action, decision, and request ID at a safe level; never log tokens.
- **Negative testing:** cross-tenant IDOR, forged tenant headers, cache poisoning, membership revocation, token reuse, RLS, and connection pool reuse.

### Reasoning Exercise

Alice belongs to `tenant-acme` and `tenant-north`. The AS issues a JWT:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "tenant_id": "tenant-acme",
  "exp": 1795509000
}
```

**Case A:** Alice sends a GET for an Acme order without a tenant header. The backend extracts the tenant from the verified claim and checks record-level permissions. The request can succeed.

**Case B:** Alice sends the same token but adds `X-Tenant-ID: tenant-north`. The backend must deny because the request tenant does not match the token's tenant context.

**Case C:** Alice changes the path to a North order and omits the header. The backend still queries with `tenant_id=tenant-acme`; it finds no record in that tenant or denies per policy, and must never query by order ID alone.

**Case D:** Alice truly gets read permission in North. She needs a new token/context issued by the AS after verifying North membership; she cannot modify `tenant_id` in the old token.

**Case E:** Alice is removed from Acme while the JWT is still unexpired. If the API checks only the signature and `exp`, the old tenant claim may continue to be accepted. The system must enforce lifetime/revocation/membership-check policies suited to revocation requirements.

**Core principle:** *scope determines the action, tenant binding determines the data space, audience determines the receiving API, and resource authorization determines whether a specific record may be accessed.* All four layers must stay consistent across the token lifecycle to prevent one tenant from exercising another tenant's permissions.

### Reference Standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9396 — OAuth 2.0 Rich Authorization Requests](https://www.rfc-editor.org/rfc/rfc9396)

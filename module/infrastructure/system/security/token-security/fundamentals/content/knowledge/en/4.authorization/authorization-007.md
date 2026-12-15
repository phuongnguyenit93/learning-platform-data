# Tenant-Based Authorization

A SaaS platform serves two companies, **Alpha** and **Beta**. Minh is an administrator at Alpha, yet holds only viewer permissions at Beta. Minh signs in successfully, receives a valid access token with scope `orders:read`, and calls `GET /tenants/beta/orders/42`. Should order 42 be returned?

**There is not enough basis to allow it.** The API must prove three things: the token is genuinely valid and intended for this API; Minh has permission to read orders **within tenant Beta**; and order 42 belongs to Beta and Minh is allowed to view that exact order. Being an admin at Alpha or holding an order-reading scope does not grant access to all of Beta's data.

This lesson belongs to the **Authorization** section of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its goal is to connect trust models and JWT/opaque, access/refresh token lifecycles in OAuth 2.0/OIDC with **per-tenant data and permission boundaries**. We will examine issuance, verifying `iss`/`aud`/`scope`, tenant selection, membership checks, data isolation, permission revocation, and preventing stolen/replayed tokens.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish user, client/service principal, tenant, membership, per-tenant roles, OAuth scopes, and resource permissions.
- Describe how tenant context binds to access tokens and how APIs verify the tenant across URL, token, and record.
- Design authorization for multi-tenant users, tenant switching, API Gateways, and service-to-service calls.
- Prevent cross-tenant access and IDOR/BOLA even when tokens carry valid signatures and scopes.
- Test leakage vectors across queries, caches, search, background jobs, files, queues, and entitlement lifecycles.

## 2. Foundational Concepts

A **tenant** is the logical/administrative isolation boundary for a customer, organization, or business unit. It may share an application and database with other tenants, or have its own schema/database. Storage models vary, yet **every request must enforce tenant-based authorization**.

| Concept | Example | Key Point to Remember |
|---|---|---|
| **Subject / principal** | `user-742`, `service-importer` | Entity performing the action; can be a user or a service. |
| **Tenant** | `tenant-anpha`, `tenant-beta` | Data/permission isolation boundary. |
| **Membership** | `(user-742, tenant-beta)` | Subject's relationship with a tenant, carrying its own status and permissions. |
| **Tenant role** | `admin` at Alpha, `viewer` at Beta | Roles must be bound to a tenant, never bleeding across tenants. |
| **Permission / policy** | `orders.read`, `orders.cancel` | Specific rule permitting an operation. |
| **OAuth scope** | `orders:read` | Scope granted to the token by the Authorization Server; does not prove rights in every tenant. |
| **Audience (`aud`)** | `orders-api` | Resource Server permitted to accept the access token; not synonymous with tenant. |
| **Issuer (`iss`)** | `https://login.example.com` | Token-issuing authority configured as trusted by the API. |
| **Active tenant** | `tenant-beta` | Tenant currently requested/executed under trusted context. |
| **Resource tenant** | `order-42.tenant_id = tenant-beta` | Tenant that actually owns the data. |

Data example:

~~~text
user-742:
  membership tenant-anpha: admin, active
  membership tenant-beta:  viewer, active
  membership tenant-gamma: none

orders:
  order-42:  tenant-beta
  order-93:  tenant-anpha
~~~

If code stores `user-742 -> admin` and applies that role across all tenants, it erases a critical boundary. The proper relationship is **`(principal, tenant) -> role/permissions`**.

### 2.1. Authentication, Token Validation, and Authorization Differ

- **Authentication** answers "who is this?" via password, MFA, passkey, or suitable authentication mechanism.
- **Token validation** answers "was the token issued by a trusted issuer, still valid, and intended for this API?".
- **Tenant-based authorization** answers "is this subject allowed to act on this resource **in the target tenant**?".

Strong MFA does not permit bypassing tenant policies. A valid JWT does not guarantee the user has rights to every order. A token for API A cannot be used at API B merely because both share the same Authorization Server.

## 3. Security Invariants When Authorizing by Tenant

In a **token bound to a single active tenant** model, the allow decision can be expressed as:

~~~text
ALLOW =
    valid_access_token
    AND intended_for_this_resource_server
    AND request_tenant == trusted_token_tenant
    AND principal_is_active_in_tenant
    AND scope_allows_action
    AND tenant_policy_allows_action
    AND resource.tenant_id == trusted_token_tenant
    AND resource_level_policy_allows
    AND business_and_risk_checks_pass
~~~

Not every system must bind a token to a single active tenant. Some issue access tokens that only identify the principal, then query membership for the request's tenant. In that model, replace `request_tenant == token_tenant` with a **verified check that the principal is authorized to act in the target tenant**. The invariant remains unchanged: **the resource tenant must match an authorized tenant**, and privileges in tenant A never extend to B.

Two common mistakes:

1. Checking only `scope: orders:read` without looking up tenant-level permissions.
2. Checking only tenant membership without verifying whether the record belongs to that tenant or falls within the user's permission scope.

Someone can be a member of tenant Beta yet not allowed to read another team's orders within Beta. That is why **resource-level authorization** remains necessary.

## 4. Where Does the Request's Tenant Come From?

| Source | Example | Trust Level |
|---|---|---|
| URL path/query | `/tenants/tenant-beta/orders` | Client can alter; only indicates the *requested* tenant. |
| Subdomain | `beta.example.com` | Useful for routing; does not prove permission by itself. |
| Request header | `X-Tenant-Id: tenant-beta` | Untrusted if supplied directly by the client. |
| Request body | `{"tenantId":"tenant-beta"}` | Untrusted before permission checks. |
| Verified token claim | `"tenant_id":"tenant-beta"` | Trustworthy per issuer contract and freshness policy. |
| Trusted introspection | `active=true` and tenant metadata | Usable when published by AS and checked properly by Resource Server. |
| Membership/permission backend | `user_tenant_memberships` table or PDP | Source of current entitlements when appropriately protected. |
| `tenant_id` in database | `orders.tenant_id` | Authoritative source of which tenant owns the record. |

**Never treat a client-supplied tenant ID as proof of authorization.** The backend must compare the requested tenant against verified context and permission checks.

### 4.1. Single-Active-Tenant Token

The Authorization Server (AS) may issue a token after the user selects tenant Beta and the AS verifies membership in Beta. The access token contains `tenant_id=tenant-beta`. When the user calls `/tenants/tenant-anpha/...` with the Beta token, the API denies it. To switch to Alpha, the client uses an AS-supported mechanism to obtain an Alpha token/context after the AS verifies permissions.

Pros: easy to detect mismatches, scopes and roles can be narrowed to one tenant, lowers risk of accidental cross-tenant privilege use. Cons: extra work when switching tenants; claims can go stale if membership/roles are revoked.

### 4.2. Multi-Tenant or Tenantless Tokens

Some designs include a list of tenants in the token, while others issue tokens identifying only the principal and let the API look up memberships. In this case, the API must explicitly determine the target tenant from the request/resource, verify membership, and check the **principal's role in the target tenant**. Never infer permissions from whichever tenant is open in the UI or roles outside the target tenant context.

Membership lists inside a JWT can become stale. Systems handling sensitive privileges should consider checking current state, short token TTLs, or revocation mechanisms.

### 4.3. Determining the Target Tenant

For `GET /tenants/{tenantId}/orders/{id}`, the path specifies the requested tenant. For `GET /orders/{id}`, the backend must use the verified tenant context or look up the resource's owning tenant reliably before verifying membership. Never set the tenant from a client body to bypass the record's actual tenant.

## 5. JWT Access Token Carrying Tenant Context

An AS might issue the following illustrative JWT access token:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": ["orders-api"],
  "client_id": "shop-web",
  "tenant_id": "tenant-beta",
  "tenant_roles": ["viewer"],
  "scope": "orders:read",
  "iat": 1893452400,
  "nbf": 1893452400,
  "exp": 1893456000,
  "jti": "at-beta-52a8"
}
~~~

`tenant_id` and `tenant_roles` are **custom claims under the AS–Resource Server contract**, not OAuth/OIDC claims with mandatory semantics in every system. The number and names of remaining claims depend on the JWT profile used by the issuer. Never guess token structure by splitting strings or Base64URL-decoding without cryptographic verification.

The API must verify:

1. It is an **access token** matching the profile accepted by the Resource Server; never use an ID token or refresh token as an access token.
2. `iss` belongs to the trusted issuer set; JWKS keys/verification algorithms are bound to the right issuer, never fetching keys arbitrarily from a URL in the token header.
3. Valid signature, `aud` contains `orders-api`, valid `exp` and `nbf`; verify mandatory claims per token profile.
4. `tenant_id` follows contract semantics and matches the tenant the request needs to access under the single-active-tenant model.
5. Scope, tenant role/policy, and resource-level permissions all permit the action; account for revoked entitlements.

**JWT signatures guarantee integrity, not payload encryption.** Avoid placing sensitive internal data or overly broad permission lists in tokens unless necessary.

### 5.1. Distinguishing Tenant and Audience

Suppose both Orders API and Payments API serve tenant Beta. An access token with `aud=payments-api` and `tenant_id=tenant-beta` cannot be used to call `orders-api`: **right tenant, wrong audience**.

Conversely, a token with `aud=orders-api` and `tenant_id=tenant-anpha` cannot be used for Beta's orders: **right audience, wrong tenant**.

Only when both match does the API proceed to verify scope, membership, and record-level permissions.

### 5.2. Opaque Tokens and Introspection

Access tokens can be opaque strings. The Resource Server uses a lookup or OAuth 2.0 Token Introspection with a trusted AS:

~~~json
{
  "active": true,
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "orders-api",
  "scope": "orders:read",
  "tenant_id": "tenant-beta",
  "exp": 1893456000
}
~~~

The response above illustrates agreed-upon metadata. Beyond `active`, fields depend on the AS. The Resource Server must call the endpoint over TLS, authenticate the caller properly when required, and check `active` plus metadata before granting access.

**`active=true` does not grant access to every tenant.** The system still requires tenant, scope, and resource-level checks. Caching introspection reduces latency, yet can allow revoked permissions to remain accepted during the cache window.

### 5.3. Why Are ID Tokens and Refresh Tokens Not Used at APIs?

- OIDC **ID tokens** describe the login event and usually set `aud` to `client_id`, such as `shop-web`. They are meant for the OIDC Client and are not authorization proof to call `orders-api`.
- **Refresh tokens** are sent by clients to the **AS token endpoint** to obtain new access tokens; never send them to business APIs.
- Only an **access token intended for the right Resource Server** may be evaluated by the API, and tenant checks still apply.

## 6. End-to-End Flow: From Sign-In to Data Query

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as SaaS Client
    participant AS as Authorization Server
    participant API as Orders API
    participant P as Membership/Policy
    participant DB as Orders DB
    U->>C: Sign in and select tenant Beta
    C->>AS: Authorization Code + PKCE, request tenant context
    AS->>AS: Authenticate, check Beta membership
    AS-->>C: Authorization code
    C->>AS: Exchange code + PKCE verifier
    AS-->>C: Access token for orders-api, tenant-beta
    C->>API: GET /tenants/tenant-beta/orders/42 + Bearer
    API->>API: Verify token, iss, aud, exp, scope
    API->>API: Compare path tenant with verified context
    API->>P: Can user-742 read orders in Beta?
    P-->>API: Allow/Deny
    API->>DB: Query order WHERE tenant_id=Beta AND id=42
    DB-->>API: Record or no result
    API->>API: Check permissions on specific order
    API-->>C: 200, 403, or 404 per result
~~~

**Note:** OAuth 2.0 does not define a single universal mandatory `tenant` parameter across all Authorization Servers. Tenant selection during authorization and token issuance is a system-specific contract; the client requests context, and the AS decides whether to grant it.

### 6.1. Three Comparisons That Must Hold

In the active-tenant model, the API must enforce:

~~~text
request.tenant_id == verified_access_token.tenant_id
resource.tenant_id == verified_access_token.tenant_id
policy.can(principal, verified_access_token.tenant_id, action, resource)
~~~

A valid token with the right issuer and audience is only the first condition. If the resource belongs to another tenant, the request must fail even if the ID was guessed accurately or the user is an admin in the current tenant.

## 7. Per-Tenant Policies: RBAC, ABAC, and ReBAC

| Model | Applied per Tenant | Example |
|---|---|---|
| **RBAC** | Roles bound to tenant membership | Minh is `admin` in Alpha yet `viewer` in Beta |
| **ABAC** | Check attributes of principal, resource, tenant, and context | Only edit orders in user's department, before locked state |
| **ReBAC** | Check user–team–project–resource relationships | Only the team handling the order can view customer details |

Scope `orders:write` may be granted to the client by the AS, yet if Minh is a `viewer` in Beta, the API **must not** allow deleting orders in Beta. Conversely, if Minh holds an admin role in Alpha while the token lacks the scope for the endpoint, that endpoint still cannot be called.

### 7.1. Illustrative Policy Matrix

| Principal / Tenant | Token Scope | Role in Tenant | Action | Outcome |
|---|---|---|---|---|
| Minh / Alpha | `orders:read` | admin | Read Alpha order | May be allowed if context and record match |
| Minh / Beta | `orders:read` | viewer | Read Beta order | May be allowed after ownership/team check |
| Minh / Beta | `orders:write` | viewer | Delete Beta order | Denied due to insufficient tenant permission |
| Minh / Gamma | `orders:read` | Not a member | Read Gamma order | Denied |
| Backup service / Beta | `backup:run` | Beta service permission | Backup Beta | Allowed only if service binding policy matches |
| Backup service / Gamma | `backup:run` | No Gamma permission | Backup Gamma | Denied |

If the policy engine is unavailable, tenant context is missing, or membership is unclear, default to **deny** rather than granting broader access.

## 8. Verification Algorithm at the Resource Server

Illustrative pseudocode for a token bound to **one active tenant**:

~~~text
function getOrder(request, tenantPath, orderId):
    bearer = readBearerToken(request.Authorization)
    principal = verifyAccessToken(
        bearer,
        trustedIssuer = "https://login.example.com",
        audience = "orders-api",
        allowedKeysAndAlgorithms = configuredPolicy
    )
    if principal.invalid:
        return 401

    activeTenant = principal.trustedClaims.tenant_id
    if activeTenant is missing OR activeTenant != tenantPath:
        return 403

    if "orders:read" not in principal.scopes:
        return 403

    if not membership.isActive(principal.subject, activeTenant):
        return 403

    if not policy.can(principal.subject, activeTenant, "orders.read"):
        return 403

    order = repository.findByTenantAndId(activeTenant, orderId)
    if order is missing:
        return 404

    if not policy.canReadOrder(principal.subject, activeTenant, order):
        return 403

    return 200, serializeAllowedFields(order)
~~~

`verifyAccessToken` must use a properly configured JWT/introspection library; never write custom cryptography. The pseudocode omits error handling, auditing, rate limiting, and full application policies.

### 8.1. Spring Security Example

Assume the application has configured OAuth2 Resource Server to verify **issuer, audience, algorithms, and JWT claims**. Illustrative controller example:

~~~java
@GetMapping("/tenants/{tenantId}/orders/{orderId}")
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto readOrder(
        @PathVariable String tenantId,
        @PathVariable UUID orderId,
        @AuthenticationPrincipal Jwt jwt) {

    String tokenTenant = jwt.getClaimAsString("tenant_id");
    if (tokenTenant == null || !tokenTenant.equals(tenantId)) {
        throw new AccessDeniedException("Invalid tenant context");
    }

    String subject = jwt.getSubject();
    if (!tenantPolicy.activeMemberCanReadOrders(subject, tenantId)) {
        throw new AccessDeniedException("Not allowed in tenant");
    }

    Order order = orderRepository
        .findByTenantIdAndId(tenantId, orderId)
        .orElseThrow(() -> new ResponseStatusException(
            HttpStatus.NOT_FOUND));

    if (!tenantPolicy.canReadOrder(subject, tenantId, order)) {
        throw new AccessDeniedException("Not allowed for this order");
    }

    return orderMapper.toDto(order);
}
~~~

**What must be verified in a real application:**

1. `@AuthenticationPrincipal Jwt` is safe only after passing through token-verifying filters/decoders; never convert a client payload into a principal manually.
2. `hasAuthority('SCOPE_orders:read')` checks scope, **not tenant**; hence tenant policy is needed in the service.
3. `findByTenantIdAndId` must genuinely filter both tenant and ID; check repository definitions, constraints/indexes.
4. Move shared authorization logic into a domain/policy service so all endpoints enforce it consistently.
5. With opaque tokens, obtain context from a trusted principal/introspection result rather than assuming a `Jwt` is always present.

### 8.2. Protecting at the SQL Level

~~~sql
SELECT id, tenant_id, owner_id, status
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND id = :order_id;
~~~

Write statements must preserve the tenant boundary as well:

~~~sql
UPDATE orders
SET status = :new_status
WHERE tenant_id = :authorized_tenant_id
  AND id = :order_id
  AND status = :expected_status;
~~~

The `:authorized_tenant_id` parameter must originate from a **verified and authorized** context. If a client sends `tenantId` in the body when creating an order, the backend must compare or discard that value per contract; never create arbitrary data in another tenant.

## 9. Data Isolation: Database, Joins, RLS

### 9.1. Shared Database / Shared Schema

Tenant data tables typically include `tenant_id`. Every query, filter, pagination, aggregate, join, update, delete, and export must retain the tenant filter.

~~~sql
SELECT o.id, i.sku
FROM orders o
JOIN order_items i
  ON i.tenant_id = o.tenant_id
 AND i.order_id = o.id
WHERE o.tenant_id = :authorized_tenant_id;
~~~

Joining solely on `order_id` can mix data if IDs are not unique or imported data is inconsistent. Composite keys/indexes/foreign keys on `(tenant_id, id)` help reinforce boundaries.

Database **Row-Level Security (RLS)** can serve as an additional defense layer. However, the application must set the right tenant context on the transaction/connection, avoiding context leakage across requests in a connection pool; the database account must not inadvertently bypass policies. RLS does not replace business-level permissions on individual records.

### 9.2. Separate Schema or Database per Tenant

Even with clearer physical isolation, the backend must still **check permissions before selecting a connection/schema/database**. If clients can choose the schema themselves, cross-tenant access can still occur despite isolated storage.

### 9.3. Places Where Tenant Context Easily Gets Lost

- **Cache:** keys like `order:{id}` or `reports:last` can accidentally return another tenant's results. Include tenant and, where needed, principal/permissions in keys; define per-tenant invalidation.
- **Full-text/vector search:** enforce server-side tenant filters and check permissions on results.
- **File/object storage:** signed URLs, paths, and download rights must be issued only after checking resource ownership; limit URL lifetimes.
- **Reports/exports:** background jobs must carry a trusted tenant context and re-check at runtime if policy requires.
- **Queues/events:** consumers must not blindly trust `tenant_id` in messages from unauthenticated sources; specify which services/producers may affect which tenants.
- **Batch & pagination:** every item and count/aggregate must be tenant-scoped; never leak counts or metadata of other customers.
- **Audit & logging:** record verified tenant, authorization decision, and correlation ID; never log raw access/refresh tokens.
- **Idempotency:** deduplication keys should include tenant and operation/principal as appropriate to prevent cross-tenant collisions.

## 10. Switching Tenants and Permissions Changing Over Time

A user may belong to both Alpha and Beta while holding an access token with `tenant_id=tenant-anpha`. Clicking "Switch to Beta" in the UI or tampering with `X-Tenant-Id` does not grant Beta privileges. In a single-active-tenant design, the client must obtain a Beta token/context via an AS-approved flow after the AS checks membership.

If tokens are tenant-agnostic and permissions are queried per request, the client can change the target tenant in the URL, yet the API **must still verify membership/role in the new tenant**. When switching tenants, the client must segregate caches, UI state, and in-flight tasks so data from the old tenant does not bleed into the new one.

### 10.1. Role Revoked After Token Issuance

Suppose an admin removes Minh's Beta membership at 10:05; Minh's JWT still has `exp` at 10:15 and carries the old role claim. If the API only verifies the signature locally, it may still accept the old permissions during this window.

Risk-based options:

1. **Short access token TTL** to bound permission staleness.
2. API queries current membership/roles or uses token/policy versions for sensitive actions.
3. Opaque tokens + introspection, denylist, or stateful revocation mechanisms; mind caching.
4. Revoke refresh tokens/sessions to block further issuance, though **do not assume** already-issued access JWTs immediately become invalid.
5. Synchronize membership change events to invalidate caches, with fallback handling if events are delayed or lost.

A new access token's **`iat`** timestamp does not by itself prove tenant permissions were re-checked during a refresh grant, unless the AS genuinely enforces that policy.

## 11. Service-to-Service and Cross-Tenant Administration

With OAuth 2.0 `client_credentials`, the principal is typically an **application/service**, not an end user. A backup service called internally does not imply permission across all tenants.

~~~text
principal = verifyAccessToken(token, audience="backup-api")
tenant = resolveAndValidateTargetTenant(job)

if "backup:run" not in principal.scopes:
    deny
if not servicePolicy.canBackup(principal.clientId, tenant):
    deny

runBackupRestrictedTo(tenant)
~~~

When service A calls service B, the token must have an audience suitable for B; never arbitrarily forward access tokens intended for another API. If acting on behalf of a user, use an AS-supported delegation/token-exchange mechanism preserving subject, actor/client, audience, scope, and tenant.

**Platform-admin** privileges or multi-tenant operations must have dedicated controls: specialized principal/permissions, strong authentication, access justification, time/scope limits, and auditing. Never interpret one tenant's `tenant_admin` as a system-wide administrator.

### 11.1. API Gateway and Forwarded Identity

A gateway may validate access tokens and pass principal/tenant context to microservices, yet downstream services should trust headers only from an **authenticated gateway**. Strip externally supplied identity headers from clients, protect internal connections, and maintain resource policies in the data-owning service. `X-User-Id` or `X-Tenant-Id` from the internet is never trustworthy evidence.

## 12. Common Mistakes

| Mistake | Example | Consequence and Fix |
|---|---|---|
| **BOLA/IDOR** | Swapping `orderId` to another tenant's record | Query by `tenant_id + id`, check resource ownership |
| **Trusting tenant header/path** | Client sends `X-Tenant-Id: tenant-beta` | Always verify token/membership context |
| **Global roles** | Alpha admin Minh deletes Beta data | Bind roles to `(principal, tenant)` |
| **Checking only scope** | `orders:write` used to edit any order | Add tenant policy and resource policy |
| **Ignoring audience** | Token for billing calls orders | Require `aud` matching the exact API |
| **Using ID token at API** | Sign-in ID token accepted as access token | Accept only purpose-matched access tokens |
| **Trusting unverified JWT payload** | Client tampers with `tenant_id` | Verify signature, issuer, algorithm, and claims |
| **Joins without tenant filter** | Another tenant's items leak into order | Join on `tenant_id` and primary key |
| **Unpartitioned cache** | Key `orders:list` shared across tenants | Partition cache keys and permissions by tenant |
| **Jobs dropping context** | Cron exports all tenants' data | Carry tenant context across pipeline and re-verify |
| **Stale permissions** | Removed member's JWT still unexpired | TTL, refresh policy, revocation, or live state lookup |
| **Unsafe default tenant** | Missing tenant claim falls back to `main` | Fail closed; never fall back implicitly |
| **Arbitrary wildcard admin** | `tenant=*` opens all data | Design dedicated global privilege with audit |

**403 or 404?** With a valid token lacking permission, usually 403. For records belonging to another tenant, 404 may be returned to avoid disclosing existence; policy must be consistent and never leak data via errors, counts, or response timing. Missing/expired/invalid tokens usually yield 401. If only scope is missing, `insufficient_scope` per OAuth Bearer may be used.

## 13. Scenario Practice

An invoice management system has:

~~~text
User: user-742
  tenant-anpha: billing_admin
  tenant-beta:  billing_viewer
  tenant-gamma: no membership

Access token:
  iss       = https://login.example.com
  aud       = invoices-api
  sub       = user-742
  tenant_id = tenant-beta
  scope     = invoices:read invoices:write
  exp       = unexpired

Resources:
  invoice-100: tenant-beta,  draft
  invoice-101: tenant-anpha, draft
  invoice-102: tenant-gamma, approved
~~~

Using the **single-active-tenant** model; `billing_viewer` may only read invoices in their own tenant.

| Request | Conclusion | Reason |
|---|---|---|
| `GET /tenants/tenant-beta/invoices/100` | May be allowed | Token is for Beta, read role and resource belong to Beta; record policy still applies |
| `PATCH /tenants/tenant-beta/invoices/100` | Denied | Viewer role is insufficient even though token has write scope |
| `GET /tenants/tenant-anpha/invoices/101` | Denied with current token | Token is scoped to Beta; needs valid Alpha context/token |
| `GET /tenants/tenant-beta/invoices/101` | Return no data | Invoice 101 belongs to Alpha |
| `GET /tenants/tenant-gamma/invoices/102` | Denied | No Gamma membership, mismatched token tenant |
| `POST /tenants/tenant-beta/invoices` with body `tenant_id=tenant-gamma` | Deny or ignore body value per contract | Tenant is assigned from verified context |

### 13.1. Negative Test Matrix

1. Validly signed token, yet **wrong issuer**, wrong audience, expired, or missing tenant claim.
2. Tampered `tenant_id`/role payload without re-signing: must reject.
3. Alpha token calling Beta path or spoofing header `X-Tenant-Id: beta`.
4. User is admin in Alpha, viewer in Beta: must not use Alpha admin rights in Beta.
5. Alpha record ID used in Beta endpoint: no data leaked via result/error/cache.
6. Sufficient scope, yet user no longer holds Beta membership or Beta tenant is locked.
7. Service token using `client_credentials` mistakenly granted user permissions.
8. Batch/search/export/reports mixing records and counts from other tenants.
9. Cache populated from tenant Alpha must not be read from Beta under an equivalent key.
10. Revoked tokens, refresh token rotation, and newly changed permissions must honor designed validity windows.
11. Background job starts in Beta, then tenant is locked before job execution.
12. API Gateway receives forged identity headers from the internet: downstream must not trust them.

### 13.2. Self-Check Questions

**Q1.** A JWT has valid issuer, audience, and scope; claim `tenant_id=tenant-anpha`. Is a request to `/tenants/tenant-beta` allowed?  
**No** in the active-tenant model. Beta context must be issued/verified per policy.

**Q2.** Minh is a Beta member and has order-read scope. Can the tenant filter in SQL be omitted if the controller already checked membership?  
**No.** Data must still be fetched scoped to the authorized tenant; membership does not confirm every `orderId` belongs to Beta.

**Q3.** Does deleting Minh's refresh token after leaving Beta immediately invalidate all already-issued access JWTs?  
**Not necessarily.** If the Resource Server validates JWTs locally without extra revocation/state checks, tokens may remain accepted until `exp`.

**Q4.** When an API grants an internal service permission to back up Beta, can that token implicitly be used to back up Gamma?  
**No.** Service principals also require per-tenant authorization; being "internal" is not a permission.

## 14. Revocation, Anti-Replay, and Per-Tenant Token Lifecycle

A stolen bearer token can be replayed by someone else while it remains valid. A JWT signature alone only verifies issuer and integrity; **it does not prove the current request comes from the user who just signed in**. To mitigate risk:

- **Minimal scopes and audience**, short access token TTL, preferring tenant-context binding where appropriate.
- Protect tokens with HTTPS, secure storage per client type, and never log tokens in URLs/logs/analytics.
- Refresh token rotation or sender-constraining per AS policy; never use refresh tokens to call business APIs.
- When membership/role/tenant changes, apply revocation/introspection, current-state checks, or cache invalidation if rapid revocation is required.
- Consider DPoP or mTLS sender-constrained access tokens, **and actually verify** proof of key possession, request binding, and protocol-appropriate replay protection.
- For long-running work or mid-session tenant switches, ensure tenant context and policy are checked at execution time; avoid race conditions between authorization check and write.

Sender-constrained token mechanisms reduce misuse of a merely copied token; they **do not replace** tenant policies and resource ownership checks. System-wide permissions must still be evaluated at each data access point.

## 15. Implementation Checklist

- [ ] Tenant, membership, role, and permission are defined by **`(principal, tenant)`**.
- [ ] APIs accept only access tokens with valid issuer, audience, signature/algorithm or introspection, lifetime, and token type.
- [ ] Tenant context is verified; client-supplied URLs/headers/bodies are never treated as proof of permission.
- [ ] Every request checks scope, membership, role/permission, and policies on the specific resource.
- [ ] Every query, join, update/delete, batch, aggregate, report, and export preserves the tenant filter.
- [ ] Caches, search indexes, object storage, queues, background jobs, and audits never mix tenant contexts.
- [ ] Tenant switching has a mechanism to update context/tokens and isolate UI data appropriately.
- [ ] Service-to-service calls have distinct audiences and per-tenant permissions; global admin is a separate audited privilege.
- [ ] TTL, revocation, membership changes, and cache invalidation have explicit policies.
- [ ] Tests cover cross-tenant IDOR/BOLA, wrong issuer/audience, wrong scope, missing tenant, stale roles, and replay.
- [ ] When policy or tenant context is invalid/unavailable, the system **fails closed**.

**Key Takeaway:** Token verification only proves the credential is trustworthy and intended for the API; `scope` limits the operation category; **tenant-based authorization** requires that the subject actually holds rights **within the target tenant** and the resource actually **belongs to that tenant**. A valid access token is never a blanket pass to every customer's data.

### Reference Standards

- **RFC 6749** — The OAuth 2.0 Authorization Framework.
- **RFC 6750** — OAuth 2.0 Bearer Token Usage.
- **RFC 7519** — JSON Web Token (JWT), `iss`, `aud`, `exp`, and `sub` claims.
- **RFC 7662** — OAuth 2.0 Token Introspection.
- **RFC 9068** — JWT Profile for OAuth 2.0 Access Tokens.
- **RFC 8693** — OAuth 2.0 Token Exchange.
- **RFC 9700** — Best Current Practice for OAuth 2.0 Security.
- **OWASP API Security Top 10** — Broken Object Level Authorization and API authorization flaws.
- **OWASP Authorization Cheat Sheet** — deny by default, per-request authorization, and object-level access.

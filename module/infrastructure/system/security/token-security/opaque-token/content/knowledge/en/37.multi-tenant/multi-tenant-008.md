# Isolating Caches

> **Chapter:** Multi-tenant  
> **Lesson:** Cache isolation  
> **Context:** OAuth 2.0 opaque access tokens; Resource Server (RS) verifies via RFC 7662 Token Introspection; Spring Security; multiple tenants, issuers, Resource Servers, and Caffeine/Redis caches.  
> **Goal:** Understand why caching by token or simple URL can cause cross-tenant identity and permission confusion; build cache keys from verified trust contexts; distinguish token, membership, authorization decision, and response caches; choose TTL, invalidation, concurrency, data residency, and testing approaches.

## 1. What is cache isolation?

**Cache isolation** ensures that information stored from one security context is not read, applied, or interpreted in another context when the two contexts are **not proven equivalent**.

Example Orders API serving:

```text
tenant-A = Công ty Alpha
tenant-B = Công ty Beta
tenant-C = Công ty Gamma
```

If the Resource Server caches introspection results, a cache bug can happen:

```text
T0  Opaque token T được introspect trong tenant-A.
    Cache lưu active=true, sub=alice, tenant_id=tenant-A.

T1  Client gọi API cho tenant-B bằng cùng T.
    Cache key chỉ dựa vào token T.

T2  Cache trả entry tenant-A trong ngữ cảnh tenant-B.
    Nếu ứng dụng bỏ kiểm tenant membership/owner, dữ liệu rò chéo tenant.
```

A cache key containing `tenantId` is not enough to fix the bug if `tenantId` comes from a client-asserted header/query. **You must verify the trust source of the tenant, how the AS verifies the token, and permissions on each resource.**

## 2. Four cache types that must never be conflated conceptually

| Type | Cached value | Basis of authority | Mistake |
| --- | --- | --- | --- |
| **Introspection cache** | `active`, `sub`, `scope`, `aud`, `exp` | AS verifies the token | Using the projection of another issuer/RS/tenant |
| **Principal/authority cache** | `OAuth2AuthenticatedPrincipal`, `SCOPE_...` | Spring Security mapping | Reusing authorities that do not match token/policy |
| **Membership/decision cache** | Alice is tenant A admin; `ALLOW delete order` | Membership/ACL/policy | Using tenant A permissions to act in B |
| **Business/HTTP response cache** | Order lists, invoices, files | Caller's data visibility | Returning Alice's body to Bob or another tenant |

**`active:true` is not a global ALLOW decision.** A token may remain valid while tenant membership has already been revoked. An HTTP response cache can also disclose data even when the authentication layer is correct.

Each cache must document: **source, key, namespace, expiration, update mechanism, authorization binding, PII, and data residency**.

## 3. A real-world data leak bug

Request:

```http
GET /api/tenants/tenant-B/orders HTTP/1.1
Authorization: Bearer <opaque-access-token>
X-Tenant-Id: tenant-B
```

Semantically broken code:

```java
String tenantId = request.getHeader("X-Tenant-Id");
String bearer = extractBearer(request);
OAuth2AuthenticatedPrincipal principal = cache.get(bearer);
return orderRepository.findAllByTenantId(tenantId);
```

Broken because:

1. `X-Tenant-Id` is unauthenticated; the user can change B to A.
2. The cached principal may have come from another AS or caller context.
3. The query only scopes by tenant, **not** by subject/visibility if policy requires it.
4. No check of scope/audience/owner or current membership state is visible.

Changing the key to `tenantId + ":" + bearer` merely gives the attacker a cache entry under a tenant name of their choosing. **Cache partitioning cannot replace authorization.**

## 4. Trust flow diagram

```mermaid
flowchart TD
    C[Client + token T + requested tenant] --> R[Resource Server]
    R --> CT[Trusted issuer / AS registration / RS caller]
    CT --> L1[L1 introspection cache đúng context]
    L1 -->|miss| L2[Shared L2 Redis cache đúng context]
    L2 -->|miss| AS[Authorization Server /introspect]
    AS --> L2
    L2 --> L1
    L1 --> P[Principal, token claims đã xác minh]
    P --> M[Kiểm tenant membership / tenant-bound token]
    M --> A[Kiểm scope / role / owner / ACL]
    A --> D[Tenant-scoped DB / response cache]
    D --> O[Permitted response]
    M -->|deny| X[DENY]
    A -->|deny| X
```

On a cache hit, the path through membership/ACL checks **must still execute**. One cache set used for authn and another used for authz can have different TTLs because the facts change from different sources.

Batch, export, GraphQL, file download, and background job paths must also pass through the tenant boundary.

## 5. Requested tenant, token tenant, membership tenant, resource tenant

| Value | Example | Trusted source |
| --- | --- | --- |
| **Requested tenant** | `/tenants/tenant-B` | Only a client-requested selector |
| **Token tenant** | `tenant_id=tenant-A` | **Verified** claim from AS, depending on token profile |
| **Membership tenant** | Alice has permissions in A and B | Membership service/entitlement store |
| **Resource tenant** | Order B-201 belongs to B | Trusted database/owner mapping |

A safe condition takes the form:

```text
Token usable for Orders?
  AND requested tenant allowed by token profile?
  AND subject has current membership/entitlement in requested tenant?
  AND action scope/role sufficient?
  AND resource belongs to requested tenant?
  AND subject allowed on this resource?
```

Never accept a request simply because `requestedTenant == tenantIdFromQuery`. A tenant selector is **not** proof the caller is authorized.

## 6. Two token profiles: tenant-bound and tenant-independent

**Model A — Token bound to one tenant**

```json
{
  "active": true,
  "sub": "orders-user-42",
  "tenant_id": "tenant-A",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"]
}
```

Token T may only be used for A. Even if Alice also holds membership in B, **T does not automatically carry rights in B**; an appropriate grant/token per the AS contract is needed.

**Model B — Global token**

```json
{
  "active": true,
  "sub": "global-user-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"]
}
```

The AS does not declare which tenant the token belongs to. The RS checks the subject's membership/role in the requested tenant via a separate authorization source, without inserting `tenant_id` from a header.

The two models have different caching requirements. **Do not assume every opaque token must carry `tenant_id`**, because it is not a mandatory field in RFC 7662.

## 7. Must the tenant appear in every introspection cache key?

**Not in every case.** The answer depends on the AS contract.

If the AS returns **the exact same token-state projection for Orders RS** regardless of the requested tenant, the token-state cache can be shared within the same issuer/RS caller. However, membership, ACL, decision, and response caches **must** distinguish tenants.

If the AS returns results that depend on a tenant-specific introspection caller, issuer, resource, or context, then **the introspection cache must partition on every dimension that alters the result**.

For example:

```text
Token cache:
  issuer | orders-rs | HMAC(T)
  (only if AS token metadata truly tenant-independent)

Membership cache:
  issuer | subjectRef | tenantId | entitlementVersion

Authorization decision:
  issuer | subjectRef | tenantId | action | resourceId | policyVersion

Response cache:
  tenantId | visibilityRef | requestPath | query | dataVersion
```

Do not treat a shorter key as wrong in every design; what is wrong is **using a key missing security dimensions required by the actual contract**.

## 8. RFC 7662 permits the AS to return different projections per protected resource

[RFC 7662 `2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2) allows the Authorization Server to respond differently when different protected resources introspect the same token.

```text
Orders introspection caller:
  T -> active=true
       scope=orders:read
       sub=orders-pairwise-7f1

Billing introspection caller:
  T -> active=false
```

Or when a token has multiple audiences:

```text
Orders:
  active=true, scope=orders:read, sub=orders-pairwise-7f1

Billing:
  active=true, scope=billing:invoice:read, sub=billing-pairwise-91b
```

A shared Redis key using only `HMAC(T)` can cause Billing to see the Orders projection, leading to token substitution, wrong authority assignment, and PII disclosure. Even within the same Orders API, tenant-specific AS registrations can be configured to return different projections.

**The cache key must reflect the RS caller/issuer/tenant context whenever the AS response depends on those factors.**

## 9. Why does `active:true` not grant permission across every tenant?

The AS returns:

```json
{
  "active": true,
  "sub": "user-42",
  "client_id": "storefront-web",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"]
}
```

There is still no proof that the user:

- Is a member of tenant-B.
- Holds an admin role or may read another person's data.
- Is allowed to use a bulk export endpoint.
- Still holds current membership after a disable action.
- Owns order B-201.
- Holds delegated privilege if the request was sent on their behalf by a service.

**A valid token cache hit is only an authentication signal.** Authorization decisions require the right subject/tenant/action/resource/policy at the time of use.

## 10. Dimensions to consider when building a cache key

| Dimension | Needed in the key? |
| --- | --- |
| `issuerId`/AS trust domain | Yes when there are multiple issuers/environments |
| `resourceServerId`/audience | Yes when AS projections/policies differ per RS |
| `introspectionCallerId` | Yes if AS authorizes and returns data per caller |
| `tenantPartition` | Yes if cached value/AS contract depends on tenant |
| `policyVersion`/claim mapping version | Yes if claim-to-permission interpretation changes |
| `tokenProfile` | Yes if token semantics differ by registration |
| `tokenFingerprint` | Needed to distinguish tokens |
| `action`/`resourceId` | For **decision caches** |
| `subjectRef`/`visibility` | For membership/response caches |
| `region`/`residency` | When data location or trust policies differ |
| `senderConstraintPolicy` | When cached state/requirements differ by profile |

Do not stuff every field into every key without reason; instead **identify data lineage and policy equivalence**. In particular, `tenantPartition` must come from a trusted context or a partition label with a security contract — never treat a client-entered value as authorization confirmation.

## 11. Scoped key pattern for introspection

```text
issuerId
  | resourceServerId
  | introspectionCallerId
  | tenantPartition (if applicable)
  | profileVersion / policyVersion
  | HMAC-SHA256(K_cache, rawAccessToken)
```

Tenant-bound example:

```text
prod | auth-1 | orders-rs | caller-tenant-A
     | tenant-A | v4 | hmac-index-T
```

Tenant-independent example guaranteed by the AS:

```text
prod | auth-1 | orders-rs | common-caller
     | tenant-independent | v4 | hmac-index-T
```

The second result **must not be used to skip the membership check** for tenant-A/tenant-B. Some metadata can be cached, while tenant entitlements still vary by subject and time.

## 12. Never store raw bearer tokens in cache keys

```text
BAD:
  cacheKey = "introspection:" + rawToken
  logger.info("Cache miss: {}", cacheKey)
```

A bearer token leaked in a Redis backup, cache dump, log, or metric can be used by anyone possessing it.

Use an HMAC index:

```text
tokenIndex = HMAC-SHA256(K_cache, rawToken)
key = serverControlledNamespace + "|" + tokenIndex
```

HMAC reduces the risk of exposing raw credentials and avoids creating a public token-derived string that correlates requests across every system. However:

- `K_cache` must be kept secret and rotated.
- Token fingerprints can still link requests within the cache; do not make them public.
- Do not attach fingerprints as metric labels.
- Cached values may contain PII and require separate ACL/encryption/retention.
- Never use HMAC as proof of token validity.
- Never send the token index to a client and accept it as a Bearer token.

**Scoped keys + HMAC do not replace authorization.**

## 13. HMAC key rotation and cache invalidation

When rotating `K_cache_v1` to `K_cache_v2`:

```text
HMAC(K_v1, T) != HMAC(K_v2, T)
```

v1 entries become cache misses under version v2. That is usually safe behavior, though it increases QPS to the AS.

Requirements:

1. Include the key version in the namespace or config metadata.
2. Swap keys and invalidate/flush entries per policy.
3. Do not read raw tokens out of Redis to re-hash unless required by needs/threat model.
4. If doing temporary dual-reads, **still verify issuer/RS/tenant/policy**.
5. Do not set a new TTL longer than the old entry during migration.
6. Monitor cache miss surges, breakers/bulkheads, and AS capacity.
7. Never log HMAC keys, raw tokens, or token fingerprints.

HMAC key compromise requires its own runbook; never assume changing a cache prefix fixes a credential leak elsewhere.

## 14. Java record for a scoped key

```java
import java.util.Objects;

record IntrospectionCacheKey(
    String issuerId,
    String resourceServerId,
    String introspectionCallerId,
    String tenantPartition,
    String policyVersion,
    String tokenHmacIndex
) {
    IntrospectionCacheKey {
        Objects.requireNonNull(issuerId);
        Objects.requireNonNull(resourceServerId);
        Objects.requireNonNull(introspectionCallerId);
        Objects.requireNonNull(tenantPartition);
        Objects.requireNonNull(policyVersion);
        Objects.requireNonNull(tokenHmacIndex);
    }
}
```

This is an **illustrative data structure**; for production:

- Validate canonical nonblank values and bounded lengths.
- Do not let the record's `toString()` enter logs containing fingerprints/PII.
- The HMAC input must be the **raw token extracted from Bearer transport**, not an un-decoded token string from form/query parameters.
- `tenantPartition` comes from the trusted routing context, if used.
- Keys serve lookup only and **grant no permission**.
- Enforce policy versioning/TTL/invalidation outside the record.

If a token cache is genuinely tenant-independent, set the sentinel `tenantPartition="tenant-independent"` per contract rather than assigning a tenant from the request.

## 15. Requested tenant is only a selector

```http
GET /api/tenants/tenant-B/orders HTTP/1.1
Authorization: Bearer <opaque-T>
X-Tenant-Id: tenant-B
```

A user can intentionally request tenant B. That is a valid scenario in multi-tenant UIs, **but the selector does not prove they belong to B**.

Workflow:

1. Parse the tenant selector, bounding format and length.
2. Authenticate T using a trusted AS/introspection context.
3. Extract subject/principal kind from the verified token.
4. If the token is **tenant-bound A**, reject B.
5. If the token is global, check **current membership in B** and scope/action.
6. Only then use B as the authorized tenant for query/response caching.
7. Check owner/ACL on each resource and output fields.

The [OWASP Multi Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html) distinguishes tenant selection from tenant authorization: client headers/params are **not proof of permission**.

## 16. "Wanting to cache by tenant before the token is authenticated" — resolving the chicken-and-egg

An important question:

```text
Raw T + requested tenant B.
RS muốn lookup cache riêng cho B.
Làm sao biết B là trusted tenant trước khi xác minh T?
```

Two clean architectures:

**A. Tenant-independent introspection:** use the issuer/RS trust context to verify T. Then check B membership/entitlement separately. No tenant selector is needed in the token-cache key if the AS result does not depend on tenant.

**B. Tenant-specific AS/registration:** the server holds a trusted mapping `tenant route → allowed AS endpoint/caller registration`. Routing only **chooses where to verify T**. The AS/RS **must still confirm T is authorized for B**, rather than granting access just because the client called host B.

Never let `X-Tenant-Id` turn into a `verifiedTenantId`; and never let `X-Issuer` decide the HTTP introspection destination. That causes SSRF, bearer credential leakage, and cache poisoning.

## 17. Multi-issuer tenant routing

A system has:

```text
tenant-A -> https://auth-a.example.com
tenant-B -> https://auth-b.example.com
tenant-C -> https://auth-c.example.com
```

An opaque token has no self-verifiable payload for the RS to decode the issuer itself. Never blindly trust a token prefix or client-sent `iss`.

Policy:

- Trusted tenant routing relies on server-owned registrations/hostname mappings.
- Introspection AS endpoints come only from an allowlist with TLS hostname/trust validation.
- Each AS credential is managed/rotated separately.
- The AS receiving the token must check that the token belongs to the right issuer/tenant registration.
- Responses must match the expected audience, scope, and token profile.
- Partition caches by issuer/AS registration.
- Never try every AS until one returns `active:true`.
- Fail closed if a trusted issuer cannot be determined.
- Test that a tenant A token sent to B is never forwarded to an attacker-controlled origin.

**Routing to an AS is not tenant authorization.** After routing, introspection and authorization are still required.

## 18. Shared AS with caller-specific registrations

Same issuer:

```text
https://auth.example.com

orders-rs-tenant-A: introspection caller A
orders-rs-tenant-B: introspection caller B
```

The AS can scope metadata by caller:

```text
Caller A, token T => active=true, tenant_id=tenant-A
Caller B, token T => active=false
```

If a shared cache key is just `issuer + HMAC(T)`, caller B can retrieve A's active response.

You must partition by **introspection caller identity** when AS policy depends on the caller. If the AS has one global caller returning identical token-state projections across tenants, the token cache can be shared, **yet membership/data caches still need separation**.

Do not confuse `client_id` in the introspection response (the OAuth client receiving the token) with the `client_id` of the **Resource Server calling the AS**.

## 19. Orders and Billing can have different pairwise `sub` values

Per RFC 7662 privacy considerations, the AS may return different pseudonymous subject identifiers per protected resource.

```text
Orders-RS sees:
  sub=orders-user-7d1, scope=orders:read

Billing-RS sees:
  sub=billing-user-3ac, scope=billing:invoice:read
```

A cache mixing the two projections can:

- Misassign permissions.
- Leak scope metadata/PII of another API.
- Record the wrong user ID in the DB.
- Defeat pairwise identity goals.
- Create cross-API token substitution if audience checks are omitted.

**Never share a single `OAuth2AuthenticatedPrincipal` across APIs merely because the raw token matches.**

## 20. Spring Security opaque-token support and caching

Typical Spring Boot configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth/introspect
          client-id: orders-rs
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
```

Spring Security Resource Server calls the AS via `OpaqueTokenIntrospector`, receives `OAuth2AuthenticatedPrincipal`, and maps scopes to `SCOPE_` authorities.

**These properties do not automatically configure a tenant-aware introspection cache with TTL.** If caching is needed, you must know where it lives:

- Custom `OpaqueTokenIntrospector` decorator.
- Caching gateway/AS/proxy.
- Application-defined Caffeine/Redis.
- Custom library adding cache logic.

When a custom introspector bean is created, it can override auto-configuration; you must test the actual URI, credentials, and validator rather than only checking YAML.

## 21. Decorator: verify tokens before putting them into cache

Model:

```text
Trusted registration/issuer selected
  -> build context-scoped key
  -> valid cache hit? then return previously verified token facts
  -> miss: delegate.introspect(T)
  -> AS verifies active, returns metadata
  -> check issuer/audience/tenant-binding contract
  -> compute bounded TTL
  -> check revoke/authorization fence
  -> put verified result into scoped cache
  -> create principal, then run membership/domain authorization
```

Things to avoid:

- Caching `active:true` **before** audience/tenant validation.
- Caching a network error response as a default principal.
- Creating `ROLE_ADMIN` authorities because a caller sent a role header.
- Using a cache hit to bypass owner/ACL checks.
- Setting context from a mutable singleton `currentTenant`.
- Caching credentials/token strings inside principal serialization written to an unprotected external store.

`OpaqueTokenIntrospector` only accepts `String token`, so when tenant-specific behavior is needed, context must be provided via **trusted registration/introspector selection**, never by assuming it knows the request tenant.

## 22. Java: tenant-bound introspection validator

Example of an introspector created specifically for a **tenant-bound registration**, where the trusted expected tenant is already known:

```java
package com.example.orders.security;

import java.util.Collection;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

final class TenantAudienceBoundIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;
    private final String expectedTenant;

    TenantAudienceBoundIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience,
            String expectedTenant) {
        this.delegate = Objects.requireNonNull(delegate);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
        this.expectedTenant = Objects.requireNonNull(expectedTenant);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        if (principal == null) {
            throw new BadOpaqueTokenException("Principal missing");
        }

        Object aud = principal.getAttribute("aud");
        boolean audienceMatches =
            (aud instanceof String a && expectedAudience.equals(a))
            || (aud instanceof Collection<?> values
                && values.contains(expectedAudience));

        Object tenant = principal.getAttribute("tenant_id");
        boolean tenantMatches =
            tenant instanceof String t && expectedTenant.equals(t);

        if (!audienceMatches || !tenantMatches) {
            throw new BadOpaqueTokenException("Token context mismatch");
        }
        return principal; // No privilege inflation.
    }
}
```

**Assumption:** the AS returning `tenant_id` as a String means **the token is valid only in that tenant**. `tenant_id` is an extension claim, not required by RFC 7662. Do not copy this validator for global/multi-tenant tokens lacking `tenant_id`; a different membership policy is required.

This code does not yet handle expiry/caching/sender proof; it only illustrates **verifying AS metadata suitability before reuse**.

## 23. Spring Boot wiring for a tenant-bound deployment

```java
@Configuration(proxyBeanMethods = false)
class OrdersTenantSecurityConfiguration {

    @Bean
    OpaqueTokenIntrospector ordersIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}") String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}") String callerId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}") String secret,
            @Value("${app.security.tenant-id}") String tenantId) {

        OpaqueTokenIntrospector http =
            SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                .clientId(callerId)
                .clientSecret(secret)
                .build();

        return new TenantAudienceBoundIntrospector(
            http,
            "https://api.example.com/orders",
            tenantId
        );
    }
}
```

This is a **dedicated-tenant deployment illustration** requiring appropriate imports and the Spring BOM. `app.security.tenant-id` is an application-specific property that must be explicitly validated/bound.

If one JVM serves multiple tenants, **never** keep `expectedTenant` in a mutable field updated per request. Select the right manager/introspector or policy adapter using a trusted context and test concurrent requests.

## 24. Tenant routing is not by itself tenant authorization

You can use `AuthenticationManagerResolver<HttpServletRequest>` or multiple `SecurityFilterChain` instances to select a tenant-specific registration. For example:

```text
Host tenant-b.example.com
  -> server-owned routing selects tenant-B AS/caller
  -> AS introspects T under tenant-B registration
  -> metadata/issuer/audience/tenant binding verified
  -> membership and ACL checked for tenant-B
  -> only then access tenant-B data
```

A client can deliberately call the tenant B hostname; doing so **does not** grant B permissions.

Tests sending A's token to host B must be rejected, not merely routed properly. Never let the client pass `introspectionUri`/`issuerUrl` so the RS calls an arbitrary URL — that creates SSRF and token exfiltration risks.

## 25. Tenant-scoped data queries remain mandatory

Example token cache hit:

```text
principal.sub = alice
principal.tenant_id = tenant-A
principal.authorities = [SCOPE_orders:read]
```

To read an order:

```sql
SELECT id, tenant_id, owner_subject, total_amount
FROM orders
WHERE id = :order_id
  AND tenant_id = :verified_tenant
  AND owner_subject = :verified_subject;
```

If policy allows a support role to read on an owner's behalf, there must be a separate entitlement and audit path. Never use unbounded `if (admin) return all tenants` logic.

**A tenant-correct cache key does not guarantee a tenant-correct DB query.** These are two authorization layers that must be tested independently.

## 26. Authorization decision caches need stronger keys than token caches

A decision:

```text
subject=alice, tenant=tenant-A,
action=orders:read, resource=A-101,
policyVersion=43, membershipVersion=8
=> ALLOW
```

Must never apply `ALLOW` to `A-102`, tenant B, action `orders:write`, or policy version 44.

Example key:

```text
issuer | principalKind | subjectRef | tenantId
  | action | resourceId | resourceVersion
  | policyVersion | membershipVersion
```

When membership/owner/ACL changes, the decision cache must invalidate or enforce a version fence. In sensitive workflows, you may choose **not to cache ALLOW decisions**, instead querying the DB with tenant/owner constraints at execution time.

## 27. Response caches must also distinguish user visibility

```http
GET /api/tenants/tenant-A/orders HTTP/1.1
Authorization: Bearer T_alice
```

If the response contains only Alice's orders, the cache key:

```text
GET:/api/tenants/tenant-A/orders
```

is **insufficient**. Bob in the same tenant could receive Alice's response body.

A response cache must distinguish tenant **and** the caller's authorized visibility, action/filter/query/pagination/sort, policy version/data version, TTL, and invalidation. For sensitive data, consider `Cache-Control: private, no-store`.

**Tenant isolation is not synonymous with user isolation.** An HTTP response cache/CDN can leak data even when introspection caching is completely accurate.

## 28. Shared CDNs and HTTP reverse-proxy caches

A response containing tenant data:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
```

can be stored by a CDN/shared proxy and served to another request, depending on configuration. For PII or data dependent on a Bearer token, use a policy such as:

```http
Cache-Control: private, no-store
```

or an edge cache design with explicit access checks and visibility-scoped keys.

Verify:

- The CDN does not turn `Authorization: Bearer T_alice` into a cache key missing the user.
- Public caches are never used for private tenant data.
- HTTP `Vary: Authorization` alone is not a universally safe solution because it depends on proxy/CDN implementation.
- Cache purging on owner changes, revocations, and policy updates meets the SLO.
- The gateway strips client-asserted identity headers.
- Test "Alice calls first, Bob calls second" via the same URL/tenant/gateway.

**HTTP caches and introspection caches are two separate systems**, with different leak risks and TTLs.

## 29. Positive introspection cache TTL under RFC 7662

RFC 7662 permits caching introspection responses to reduce AS load, trading off freshness when a token is revoked.

Key normative rule: **if an introspection response includes `exp`, it must not be cached past `exp`** (RFC 7662 `4, `MUST NOT`).

An illustrative budget:

\[
TTL_{\mathrm{effective}} =
\max\left(0,\min\left(
TTL_{\mathrm{config}},
T_{\mathrm{exp}} - T_{\mathrm{now}} - M,
B_{\mathrm{revocation}},
B_{\mathrm{policy}}
\right)\right)
\]

Where:

- `TTL_config`: local upper bound.
- `T_exp - T_now - M`: remaining valid time of the token, minus a non-negative clock margin.
- `B_revocation`: staleness budget of this cache within the revoke-to-deny SLO.
- `B_policy`: metadata/policy freshness budget.

This is a **design formula**, not mandated by an RFC. If the cache holds tenant membership, add the membership freshness budget; if it does not hold membership, do not force membership TTL onto the token cache, though membership must still be checked separately.

If the AS omits `exp`, use a short contracted TTL or do not cache; **never assume infinite token lifetime**.

## 30. TTL examples when tenants have different policies

Assumptions:

```text
Token expiry còn 24s
Clock safety margin 2s
Config max TTL 30s
Revocation budget 8s
Tenant entitlement freshness budget 4s
Policy metadata freshness budget 10s

Effective TTL = min(22, 30, 8, 4, 10) = 4s
```

Another example:

```text
tenant-finance: 2s positive-state freshness budget
tenant-demo:    8s positive-state freshness budget
```

These numbers are purely **examples**, not universal recommendations.

If token introspection is tenant-independent while `tenant-finance` requires 2s membership freshness, you can keep the token cache at 8s and check membership/ACL with a 2s budget **before the operation**. Separating authorization sources avoids unnecessarily overloading the AS.

## 31. Never extend positive TTL merely on a cache hit

```text
T0    AS -> active=true, cache expires T0+30s.
T0+20 Client request T -> cache hit.
T0+29 Client request T -> cache hit.
T0+40 Client request T -> phải re-introspect hoặc deny.
```

An `expire-after-access` bug resetting 30s on every request:

```text
T0+20 => expires at T0+50
T0+29 => expires at T0+59
...
```

If an attacker uses the token steadily after it is revoked, cached `active:true` can stay alive indefinitely without hard expiry.

Use **expire-after-write** or an absolute `notAfter` from the successful introspection; a cache hit **must not** refresh the deadline. To refresh, query the AS again and verify the current context/token state.

Testing this requires both a fake clock and repeated cache hits to catch sliding TTLs.

## 32. Negative caching also requires tenant isolation

The AS may return:

```json
{"active":false}
```

However, that does not always prove the token is revoked system-wide. RFC 7662 allows the AS to hide information when the RS caller is not permitted to view the token.

```text
Caller A introspects T -> active=false
Caller B introspects T -> active=true
```

If the negative cache keys only on `HMAC(T)`, caller B is wrongly denied.

Rules:

- Partition negative caches by the same issuer/AS/RS caller/tenant context as the actual introspection call.
- Never cache `active:false` as a global result regardless of who asked.
- Keep negative TTL short or do not cache if a token can transition inactive→active due to `nbf`, replication lag, or policy.
- Do not store/imply secret reasons the AS did not return.
- Do not retry every negative token indefinitely, avoiding AS overload.
- Never turn negative caches into "tokens auto-active" during an AS outage.

Negative cache bugs typically cause **availability failures**; positive cache bugs can cause **security breaches**. Both need unit and HTTP contract tests.

## 33. L1 Caffeine + L2 Redis: two tiers do not mean two trust contracts

Architecture:

```text
Orders Pod 1 -> Caffeine L1 -> Redis L2 -> AS
Orders Pod 2 -> Caffeine L1 -> Redis L2 -> AS
Billing Pod  -> Billing L1  -> Redis L2 -> AS
```

Even when the Redis key is complete, Pod 1's L1 might use a key missing tenant. Or an L2 entry with 3 seconds left might be given a 30-second TTL when copied into L1, extending the stale window.

Invariants:

1. L1 and L2 use equivalent namespaces/trust dimensions.
2. Each entry stores `validatedAt` and an **absolute `notAfter`**.
3. L2→L1 caches only the **remaining TTL**.
4. Cache hits check expiry and epoch/revoke fences rather than relying solely on background eviction.
5. L1 receives invalidations or has a TTL aligned with the SLO.
6. Serialization schemas and policy versions stay compatible across rolling upgrades.
7. Concurrent multi-instance calls do not mix principals.
8. Different RSes do not share projections when AS caller policies differ.

**Shared physical cache infrastructure does not mean principals or authorizations can be shared.**

## 34. Redis namespaces and ACLs

Example key schema:

```text
introspect:v4:prod:issuer-1:orders-rs:caller-A:tenant-A:<HMAC(T)>
introspect:v4:prod:issuer-1:orders-rs:caller-B:tenant-B:<HMAC(T)>
introspect:v4:prod:issuer-1:billing-rs:caller-B:tenant-B:<HMAC(T)>

membership:v3:tenant-A:subject-ref:<HMAC(subject)>
authz:v6:tenant-A:subject-ref:action:resource:policy-v6
response:v2:tenant-A:visibility-ref:route:query-hash
```

This is an **illustrative format**, not automatically safe simply because the tenant appears in the key.

Verify:

- Redis ACLs isolate applications/namespaces or deployments when needed.
- Cached values holding sensitive metadata are encrypted/access-controlled.
- Billing cannot read Orders keys when policy forbids it.
- Raw bearer tokens or AS secrets never appear in keys/values/logs.
- Never use `KEYS *` on the request path.
- Validate/canonicalize tenant identifiers to prevent key confusion.
- Server-side TTL + check-on-read block restored stale entries.
- Backups/replication comply with privacy/data residency.

**Namespaces provide logical isolation; Redis ACLs/networking/encryption are separate layers of protection.**

## 35. Membership revoked while token stays active

Scenario:

```text
T0 Alice is tenant-A ADMIN.
T1 AS token T remains active until T0+30min.
T2 Tenant-A admin removes Alice from tenant A.
T3 Alice tries DELETE /tenant-A/orders/A-101.
```

If `membershipCache` retains `ROLE_TENANT_ADMIN` for 60 seconds, permissions can be stale even though introspection always returns accurate token data.

You must distinguish:

- Does the AS revoke T when membership changes?
- If not, does the membership service expose current state and version?
- Does the membership cache TTL/invalidation fit the risk of `DELETE`?
- Which data source do tenant ACL/owner checks use?
- Do instances receive removal events?
- Is there a grace window approved by the security owner?

**Never use token introspection TTL as a proxy for membership TTL.** The two data sources mutate independently.

## 36. Authorization epochs and policy versions

A custom-designed mechanism:

```text
tenant-A membershipEpoch(current) = 84
cachedMembership(alice,A).epoch   = 83
=> stale, revalidate/deny

tenant-A policyVersion(current)   = 2026-12-v5
cachedDecision.policyVersion      = 2026-12-v4
=> stale, recompute/deny
```

`membershipEpoch` and `policyVersion` are **internal metadata**, not mandatory RFC 7662 standards.

Requirements:

- Epochs come from an authoritative store, are monotonic, and are tenant-scoped.
- The epoch cache must not be staler than the permissions it protects; if the epoch cache itself is stale, the check is meaningless.
- Updates/invalidations must never roll back versions.
- Missing or incompatible versions → revalidate/deny.
- Clients must never be able to set epochs via query/header.
- Unit tests cover downgrades, key rotation, and cross-tenant policies.

For high-risk actions, you may require fresh DB authorization instead of cached decisions.

## 37. Invalidation by token, subject, grant, and tenant

Event types:

| Event | Affected caches |
| --- | --- |
| Access token T revoked | All scoped token entries for T per issuer/RS/tenant contract |
| Subject Alice removed from tenant A | Membership/decision caches for Alice/A, plus token A if AS policy revokes |
| Tenant A role policy changed | Tenant A decision keys and mapper policy version |
| Grant/session revoked | Token family/subject caches per AS lifecycle contract |
| Resource A-101 changed owner | Object-level decision/response caches |
| Data residency policy changed | Region-specific caches/migrations |

Accurate invalidation may require reverse indexes, token references, or epochs/fences; **never publish raw Bearer tokens onto the event bus**.

The AS must define explicit semantics: revoking a refresh token **does not always mean all access tokens are immediately revoked**, depending on AS policy.

Events require publisher authn, schema validation, retries, idempotency, ordering/lag SLOs, and retention. Forged events can cause DoS; dropped events can cause stale authorization.

## 38. Race: stale response resurrects entry after revoke

```mermaid
sequenceDiagram
    autonumber
    participant RS as RS tenant-A
    participant AS as Authorization Server
    participant Bus as Revocation Bus
    participant K as Scoped Cache

    RS->>AS: Introspect T (inflight)
    AS->>AS: Revoke T
    AS->>Bus: Revoke T, epoch=84
    Bus-->>RS: Invalidate T, epoch=84
    RS->>K: Delete positive T; save fence epoch=84
    AS-->>RS: Old response active=true, epoch=83
    RS->>K: Attempt put active=true
    K-->>RS: Reject because fence epoch newer
```

If you only run `cache.invalidate(key)`, a pre-revoke response can arrive late and re-write `active:true`.

You need a **tombstone/version fence** checked right before putting and right before returning a cached value. On Redis or distributed caches, check+put must be atomic (transaction/Lua/CAS depending on system). If the AS lacks epochs, use a proven in-flight generation/revalidation mechanism rather than faking an epoch with assumed global authority.

Tests must intentionally reorder events: revoke → invalidate → delayed `active:true` response.

## 39. Noisy neighbor: resource isolation too

One tenant sending thousands of random tokens can:

- Trigger a cache miss storm and high AS introspection QPS.
- Consume Redis/Caffeine memory.
- Evict other tenants' entries from the cache.
- Exhaust HTTP/introspection thread pools.
- Generate unbounded negative cache keys.
- Trip breakers OPEN if invalid tokens are misclassified as AS failures.

Countermeasures:

- Global pre-auth rate limiters and per-tenant quotas **once the tenant is verified**.
- Bound cache capacity per namespace/weight or use dedicated cache clusters.
- Bulkheads/connection pools/retry budgets.
- Circuit breakers **do not** treat `active:false` as an AS outage.
- Negative cache admission/TTL/bounded cardinality.
- Single-flight for the same key/context to reduce stampedes.
- Metrics on resource consumption/evictions by tenant category without leaking PII.

**Confidentiality isolation and availability isolation are distinct.** You can have zero data leakage while still letting tenant A cause an outage for tenant B.

## 40. Single-flight caches must use the exact scoped key

Single-flight coalesces concurrent introspection calls for the **same token and the same trust context**:

```text
100 calls T / tenant A / Orders caller A
 -> one in-flight introspection
 -> 100 waiters receive same verified outcome
```

But if the flight key is only `HMAC(T)`:

```text
tenant A query T and tenant B query T
 -> both join same future
 -> caller B may receive caller A metadata
```

The flight key must include the same dimensions that change the cached value: issuer, RS, caller, tenant partition if applicable, policy version, and fingerprint.

Test all of:

- Same T/same context → coalesce per policy.
- Same T/different context → never share the wrong result.
- AS `active:false` → all waiters rejected.
- AS timeout → futures cleaned up, no stuck entries.
- One cancelled request does not leak resources.
- Never use a single global mutex making all tenants wait behind one slow token.

An in-JVM single-flight does not coalesce requests across pods; multi-replica load tests are needed.

## 41. Shared or dedicated cache per tenant?

| Option | Pros | Risks/costs |
| --- | --- | --- |
| Dedicated cache per tenant | Small blast radius, separate admin/backup rights | Many resources, complex configuration |
| Shared Redis, scoped namespaces | Less infrastructure, easy onboarding for new tenants | Requires proper ACLs/keys/quotas, shared blast radius |
| Risk-tiered hybrid | Sensitive tenants get stronger isolation | Complex routing, operations, and testing |

No single option fits every SaaS. Weigh threat model, PII, compliance, residency, QPS, tenant count, and operational structure.

**Shared infrastructure does not automatically permit shared access.** If a tenant requires dedicated encryption keys, separate backup boundaries, or isolated admin surfaces, logical key prefixes may be insufficient.

## 42. Data residency, encryption, and privacy

For example:

```text
tenant-EU: dữ liệu chỉ được lưu tại EU
tenant-APAC: dữ liệu chỉ được lưu tại APAC
```

An introspection response can contain `sub`, `username`, `email`, scopes, tenant metadata, and confirmation claims. A global Redis replica spanning another region can violate data residency even when storing only metadata.

Checklist:

- Store the **minimum** claims needed by the RS, not the entire introspection JSON.
- Check cache cluster/backup/replica regions.
- TLS and encryption at rest.
- KMS key separation if security/compliance requires it.
- Admin/read ACLs and incident response.
- Retention after revocation, account deletion, and backup expiry.
- RS-specific pairwise subject identifiers are not mixed via shared telemetry.
- Never use `sub`/email/raw tokens as metric labels.

[RFC 7662 `5](https://www.rfc-editor.org/rfc/rfc7662.html#section-5) requires avoiding exposing privacy-sensitive introspection data to unintended parties.

## 43. Backup/restore can resurrect revoked entries

```text
12:00 Positive cache holds T active for tenant-A.
12:01 AS revokes T; cache invalidation succeeds.
12:03 Redis is restored from an older snapshot.
12:04 Old positive entry reappears with incorrectly reset TTL.
```

If TTLs are reset from restore time or tombstones are lost, a revoked T can become usable again.

Countermeasures:

- Store an absolute `notAfter` from the successful verification.
- Never use restored entries without proven freshness.
- Tombstones/epochs must have a non-rollback recovery order.
- When necessary, **flush the authentication cache** and re-introspect.
- Test restoring from old snapshots, AS revocations, and per-tenant partitions.
- Never push EU data into APAC during cross-region failover.
- Monitor for cache resurrection after restores.

**Authentication caches can be rebuilt**; safety generally outweighs preserving cache contents across disasters.

## 44. Sender-constrained tokens: a cache hit must not skip proof checks

An opaque access token can be DPoP- or mTLS-bound:

```json
{
  "active": true,
  "aud": ["https://api.example.com/orders"],
  "cnf": {"jkt": "<public-key-thumbprint>"}
}
```

If the cache returns `active:true` and `cnf`, the RS must still verify the **current request**:

- DPoP: signed proof, `htu`/`htm`/`ath`, `jti`, freshness, nonce if applicable, and key thumbprint binding.
- mTLS: authenticated peer certificate and `cnf.x5t#S256`.
- Gateway TLS termination must prove peer identity/header provenance.
- DPoP replay marker caches need proper receiver/key/policy namespaces and atomic replay checks.
- Never reuse a proof from another request/tenant.

**Introspection caches and replay caches serve different purposes.** Never cache a decision saying "already proved key possession for all future requests."

## 45. SecurityContext is not a global cache

In Spring MVC:

```java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();
```

`Authentication` must belong to the exact request/security context. Anti-pattern:

```java
public static Authentication LAST_AUTHENTICATION;
public String mutableCurrentTenant;
```

Two concurrent requests for tenants A/B can overwrite these fields, creating cross-tenant leaks. When using `@Async`, executors, or message queues, proper propagation/cleanup is needed, avoiding long-lived storage of raw bearer tokens/`Authentication`.

In Spring WebFlux, identity lives in the **Reactor security context**, not the default Servlet `ThreadLocal`. Test concurrent subscribers and cancellation.

**A cached OAuth principal is not a permanent admin session or a business identity object to be shared arbitrarily.**

## 46. Unit test: same T, different tenant contexts

Fixture:

```text
T = synthetic opaque token (same value)

AS caller A:
  active=true
  sub=alice-A
  tenant_id=tenant-A
  scope=orders:read

AS caller B:
  active=false
```

Test:

1. Call introspect T under trusted registration A.
2. Cache A's result.
3. Call introspect T under registration B.
4. Ensure B **does not hit** A's value.
5. Ensure B returns a rejected state.
6. Verify A metadata is not leaked into B's responses/logs.

With a tenant-independent AS contract, another test verifies **a global token cache hit still runs the membership check** before tenant-B authorization.

Two different profiles: never apply a single cache-key rule blindly to every system.

## 47. JUnit: distinct keys for the same token across two contexts

```java
@Test
void sameTokenMustNotShareTenantSpecificCacheEntry() {
    String tokenIndex = "synthetic-hmac-index";

    var a = new IntrospectionCacheKey(
        "auth-prod", "orders-rs", "orders-caller-A",
        "tenant-A", "policy-v1", tokenIndex
    );

    var b = new IntrospectionCacheKey(
        "auth-prod", "orders-rs", "orders-caller-B",
        "tenant-B", "policy-v1", tokenIndex
    );

    assertNotEquals(a, b);
}
```

This test proves only value-object equality. You must go on to test **actual cache lookups**, AS behavior, wrong-tenant membership, owner/ACL, and cache key policy.

An application can pass key tests and still leak data because a URL tenant selector was trusted or a SQL query omitted `WHERE tenant_id = ...`.

## 48. HTTP contract test with an AS mock

Use WireMock/MockWebServer to generate AS responses per introspection caller:

```text
Caller: orders-tenant-A
POST /oauth/introspect token=T
-> 200 {"active":true,"sub":"alice","tenant_id":"tenant-A",
         "scope":"orders:read","aud":["https://api.example.com/orders"]}

Caller: orders-tenant-B
POST /oauth/introspect token=T
-> 200 {"active":false}
```

Assertions:

- A/B use the exact introspection caller credentials.
- HTTP POST `form-urlencoded`, no tokens in query strings.
- A cache hit does not cause B to skip B's HTTP contract when projections differ.
- AS returning `active:false` for caller B is not turned into A's principal.
- AS 401 due to wrong caller credential is not labeled a revoked token.
- AS 503/timeout + expired cache = fail closed.
- No logging of raw tokens/Basic credentials.
- `exp` bounds the maximum TTL.

**Spring Security Test's `opaqueToken()` builds a ready-made `Authentication`** without calling the AS. Never use it to claim HTTP introspection or multi-tenant caching was tested.

## 49. MockMvc test for cross-tenant routes

```java
@SpringBootTest
@AutoConfigureMockMvc
class TenantBoundaryIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void tokenForTenantACannotReadTenantBOrder() throws Exception {
        // Test AS stub must return tenant_id=tenant-A,
        // scope=orders:read, aud=Orders for token-T-A.

        mvc.perform(get("/api/tenants/tenant-B/orders/B-201")
                .header("Authorization", "Bearer token-T-A"))
            .andExpect(status().isForbidden());

        // Verify no B-201 data; verify trusted context/AS path.
    }
}
```

This is a **test skeleton** needing imports, AS stubs, DB fixtures, and HTTP policy mapping. If a token–tenant mismatch is blocked during authentication, `401` may be more accurate than `403`; policy may return `404` when hiding resources. Test the **exact denial reason** and zero side effects, not just `is4xxClientError()`.

A `404` caused by a missing route is **not** proof of tenant isolation.

## 50. Testing TTL and membership revocation with a fake `Clock`

A timeline:

```text
T0   Alice member tenant-A; token T active.
     Introspection cache TTL=30s.
     Membership cache TTL=5s.

T0+2s Admin removes Alice from tenant-A.

T0+3s Token cache may still hit active=true.
      Membership cache may be stale within its SLO.

T0+5s Membership TTL expires or invalidation arrives.
      Membership service confirms no access.
      Request must DENY even though token cache still active.

T0+30s Token cache expires.
       AS may still say active=true; membership still DENY.
```

Use a fake `Clock`/virtual scheduler for logic tests, not `Thread.sleep` in unit tests. Test early invalidation events, lost events, AS outages, token expiry, and policy version mismatches.

**Never assume "when membership changes, the AS immediately revokes T"** unless the AS contract guarantees it.

## 51. Concurrency test: race when switching active tenants

```text
Thread 1: request for tenant A
Thread 2: request for tenant B

Bug:
  singleton.currentTenant = A
  singleton.currentTenant = B
  thread 1 reads B
```

Parallel tests with a subject holding two memberships:

- Principals/contexts never mix across threads/subscribers.
- Cache keys never use mutable singletons.
- SQL connections/tenant discriminators are cleaned up.
- L1/L2 cache entries do not cross contexts.
- Request cancellation does not leave tenant context for subsequent requests.
- Two tenants with the same `orderId=123` still return the right row.
- Queued async jobs carry trusted tenants + appropriate reauthorization.

**A request-scoped context is an execution context, not a shared global variable.**

## 52. Matrix of 64 isolation test cases

| # | Scenario | Expected |
| --- | --- | --- |
| 1 | Tenant-bound token A calls A | Allowed after ACL |
| 2 | Tenant-bound token A calls B | DENY |
| 3 | Global token, user is member of A | Allowed after membership |
| 4 | Global token, user not member of B | DENY despite token-cache hit |
| 5 | Same T, different A/B AS projections | No cross-tenant cache hit |
| 6 | Same T, tenant-independent AS projection | Can reuse token facts; still checks membership |
| 7 | Same T, different Orders/Billing projections | No cross-RS hit |
| 8 | Same T, prod/staging issuers | No cross-issuer hit |
| 9 | Same T, different callers A/B | No cross-caller hit |
| 10 | Same T, policy v1/v2 | No reuse of wrong-version decision |
| 11 | Tenant-bound token missing `tenant_id` | Reject |
| 12 | Wrong type for tenant metadata | Reject |
| 13 | Wrong Billing audience on Orders | Reject |
| 14 | AS `active:false` | No principal |
| 15 | AS caller 401 | Fail closed, infra classification |
| 16 | AS 503/timeout + cache miss | Fail closed |
| 17 | AS outage, fresh cache | Only policy-approved reuse |
| 18 | AS outage, expired cache | Fail closed |
| 19 | `exp` earlier than local TTL | Do not cache past `exp` |
| 20 | `nbf` in the future | Reject/not-yet-valid policy |
| 21 | Repeated positive cache hits | Do not reset hard TTL |
| 22 | Revoke within positive TTL | Revoke visibility SLO measured |
| 23 | Membership withdrawn while token active | DENY after membership SLO |
| 24 | Owner changes A→B | No stale owner ALLOW |
| 25 | Role admin→viewer | No stale permissions outside policy |
| 26 | PolicyVersion increments | Cache invalidation/revalidation |
| 27 | Negative cache for A | Does not wrongly deny caller B |
| 28 | Negative token becomes active | Follows short TTL/replication profile |
| 29 | In-flight active response arrives after revoke | Fence blocks resurrection |
| 30 | Duplicate/out-of-order events | Idempotent, monotonic |
| 31 | L1 still holds value after L2 invalidation | Meets invalidation/SLO |
| 32 | L2→L1 copy | Does not reset absolute expiry |
| 33 | Restore old Redis snapshot | Does not resurrect revoked token |
| 34 | Billing Redis ACL queries Orders key | Blocked when policy requires |
| 35 | Tenant A floods invalid tokens | Tenant B availability meets SLO |
| 36 | Single-flight T same context | Bounded delegate calls |
| 37 | Single-flight T different contexts | Does not share wrong future |
| 38 | Parallel A/B requests | No mutable tenant leak |
| 39 | Same order ID across tenants | DB query returns right tenant |
| 40 | URL-only response cache | Detects Alice/Bob leakage |
| 41 | Public CDN caches private data | No cross-user leak |
| 42 | Client changes `X-Tenant-Id` | Header is selector only, not authority |
| 43 | Host routing tenant B | AS still checks token tenant-binding |
| 44 | Client controls `X-Issuer` | No SSRF/token disclosure |
| 45 | HMAC key rotation | No reuse/reset of stale entries |
| 46 | Logs contain raw token/cache key | Privacy/security test fails |
| 47 | Full introspection PII cached outside policy | Privacy test fails |
| 48 | EU tenant cached in APAC | Residency policy enforced |
| 49 | Cached DPoP token, missing proof | DENY |
| 50 | Cached mTLS token, wrong cert | DENY |
| 51 | Tenant-scoped service credential calls B | Cross-tenant deny |
| 52 | Export/GraphQL/download bypass | Same tenant ACL |
| 53 | Tenant A async job under context B | DENY/incident |
| 54 | Different RS pairwise `sub` | Do not mix projections |
| 55 | Grant/session revoke | Per lifecycle contract |
| 56 | Rolling upgrade key schema | No cross-context acceptance |
| 57 | False 403 from CSRF/CORS | Do not mistake for passing tenant test |
| 58 | Emergency purge/deny marker | Affects all target cache layers |
| 59 | Tenant A encrypted value, key B | Cannot decrypt/access unlawfully |
| 60 | AS does not return membership | Membership service/deny, do not guess |
| 61 | User switches active tenant rapidly | No sticky context |
| 62 | Multi-pod AS slowdown | Bounded retries/AS calls, no fail-open |
| 63 | Tenant writes to wrong namespace | Blocked by cache integrity/ACLs |
| 64 | Untrusted tenant selector in cache key | Does not create authorized tenant context |

These cases form a **design matrix**, without requiring every project to run all 64 integration tests on every commit. They can be split across unit, HTTP stub, MockMvc, multi-instance Redis, and staging chaos tests; at minimum, there must be a **negative test that catches an intentionally planted bypass**.

## 53. Production checklist

### Trust and tenant context

- [ ] Distinguish requested tenant, token tenant, membership tenant, and resource tenant.
- [ ] Client tenant selectors are never proof of authorization by themselves.
- [ ] Tenant-bound/global token profile is agreed between AS and RS.
- [ ] Multi-issuer/AS registrations are chosen from trusted configuration.
- [ ] AS caller and resource/audience projections are partitioned when needed.
- [ ] `active:true` does not automatically grant permissions in every tenant.
- [ ] Owner/ACL and membership are checked on every API path.
- [ ] User/service/delegation principal kinds are handled distinctly.

### Cache schema and freshness

- [ ] Every cache has a key schema covering all dimensions affecting value/authorization.
- [ ] Token caches never cross issuer/RS/caller/tenant-specific projections.
- [ ] Membership/decision/response caches distinguish tenant and visibility.
- [ ] Raw tokens never appear in keys/logs/metrics.
- [ ] HMAC cache key secrets have rotation and retention.
- [ ] `exp` is a hard limit; positive TTL includes revoke/policy budgets.
- [ ] Cache hits never extend positive TTL.
- [ ] Negative caches are partitioned and have TTLs matching AS semantics.
- [ ] L1/L2 keep the same absolute expiry and do not reset TTL on copy.
- [ ] AS outage + expired cache = fail closed.
- [ ] Cached PII/credentials are minimized and protected.

### Invalidation and operations

- [ ] Token revocation and tenant membership/role changes have event/epoch contracts.
- [ ] Invalidations reach all RS replicas and all cache layers.
- [ ] In-flight responses cannot re-populate caches past a revoke fence.
- [ ] `PolicyVersion` and `membershipEpoch` have authoritative/monotonic sources.
- [ ] Redis ACLs, rate quotas, and cache capacities protect against noisy neighbors.
- [ ] Single-flight keys include the full trust context.
- [ ] Restore/DR cannot resurrect expired/revoked entries.
- [ ] Residency/encryption keys satisfy tenant policies.
- [ ] DPoP/mTLS proofs are still verified per request after cache hits.

### Tests and observability

- [ ] Unit tests for cache keys/namespaces, fake `Clock`, and expiry boundaries.
- [ ] HTTP AS stubs testing per-tenant callers/projections.
- [ ] MockMvc with Bearer headers testing filters/decorators.
- [ ] `opaqueToken()` only used when intentionally mocking `Authentication`.
- [ ] Negative tests for cross-tenant membership/owner/response caches.
- [ ] Redis L1/L2 concurrency/invalidation/backup tests.
- [ ] Fail-closed tests for AS outages, secret rotation, and issuer mismatch.
- [ ] Metrics include cache hits/misses, stale age, revoke lag, and cross-tenant denials.
- [ ] Logs/traces contain no raw bearer/PII/AS secrets.
- [ ] Runbooks exist for emergency purge and cache key rotation.

## 54. Self-check questions

**1. What does cache isolation in multi-tenancy mean?**  
Preventing data/cached facts from one trust context from being read or used as authority in another context not proven equivalent.

**2. Why can a token-only key be wrong?**  
The AS can return different projections per issuer, resource server, introspection caller, or tenant.

**3. Does the tenant in the URL/header prove the caller is a member of that tenant?**  
No; it is only a selector and requires checking trusted membership/entitlements.

**4. Is `tenantId` mandatory in every introspection key?**  
No. Tenant-independent token facts can be reused within the same trust context, while membership/decision/response caches still require tenant isolation.

**5. Can a tenant-bound A token be used for B if Alice is a member of B?**  
No under a tenant-bound contract; an appropriate B token/grant is required.

**6. Does `active:true` prove order ownership?**  
No; owner/ACL checks live in the domain layer.

**7. What does an HMAC token index help with?**  
Reducing raw credential exposure in cache keys; it does not replace authorization.

**8. Why are `issuerId` and `introspectionCallerId` important?**  
The AS may return different responses depending on the issuer and the permissions of the caller asking for introspection.

**9. Why is `policyVersion` included in the key?**  
To prevent reusing caches generated under an outdated policy/mapping.

**10. What does RFC 7662 require regarding `exp`?**  
Never cache a response past the `exp` timestamp when that field is present.

**11. What risk does expire-after-access carry for positive token caches?**  
Continuous cache hits can keep stale permissions alive after revocation.

**12. Do negative caches need partitioning?**  
Yes when AS results depend on caller/tenant; false for A is not always false for B.

**13. Are Redis namespaces alone enough to protect data confidentiality?**  
No. ACL/network/encryption/region controls and application authorization are also needed.

**14. Can copying L1→L2 entries extend TTL?**  
Yes if each tier resets TTL; an absolute `notAfter` must be preserved.

**15. When Alice is removed from tenant A while her token remains active, what must happen?**  
Check current membership/authorization and apply invalidation/epochs per the SLO.

**16. Why is a revoke event alone not enough to clear caches reliably?**  
An in-flight positive response can arrive late and re-write the cache; a fence/version is needed.

**17. How can an HTTP response cache leak across users within the same tenant?**  
Caching by URL/tenant without user visibility can serve Alice's body to Bob.

**18. Does a cached DPoP-bound token allow skipping a fresh proof?**  
No. Proofs/certificates must be verified on every request.

**19. Which test proves isolation most strongly?**  
Same T across two contexts with different AS results, verifying no cross-hits; alongside membership/owner and response visibility tests.

**20. One overarching principle?**  
**Reuse cached facts only within trust contexts proven equivalent; every tenant/resource access right must still be verified against trusted policies at request time.**

## 55. References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, per-resource responses, caching, `exp`, privacy.
- [RFC 7662 `2.2 — Introspection Response](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): protected resources may receive different projections.
- [RFC 7662 `4 — Implementation Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): caching tradeoffs and `MUST NOT` cache past `exp`.
- [RFC 7662 `5 — Privacy Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-5): limiting PII and service-specific identifiers.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revoking token/grant lifecycles.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): audience/issuer/token protection.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource audience boundaries.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): sender-binding and replay proofs.
- [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound access tokens.
- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, custom decorators, `SCOPE_` mapping.
- [Spring Security — Java Configuration](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): `SecurityFilterChain`, authentication manager configuration.
- [Spring Security — MockMvc OAuth2 Tests](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` does not call HTTP AS.
- [OWASP Multi Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html): trusted tenant context, cache key isolation, scoped queries.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and deny by default.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): object/tenant-level enforcement.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): avoiding token and PII leaks.
- [Caffeine — Eviction](https://github.com/ben-manes/caffeine/wiki/Eviction): expire-after-write vs. expire-after-access.
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/): key TTL and distributed cache expiration.
- [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html): tenant/subject row isolation.

> **Remember:** **Multi-tenant cache isolation is not just adding `tenantId` to a key**. You must distinguish client-selected requested tenants from verified token tenants and memberships, while preserving issuer, RS audience, introspection caller, and policy contexts. RFC 7662 allows the AS to return different projections per protected resource and forbids caching past `exp`. If the AS result is tenant-independent, the token-state cache can be reused within an equivalent trust context, **yet membership, owner/ACL, authorization decision, and response caches must still be separated by tenant and visibility**. Never store raw tokens, never reset positive TTL on cache hits, never use expired caches during AS outages; check events, L1/L2, races, restores, and DPoP/mTLS. **No cache hit replaces checking caller permissions on the exact tenant and resource at the time of use.**

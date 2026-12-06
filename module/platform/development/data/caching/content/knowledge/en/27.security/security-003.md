# Preventing Cross-User and Cross-Tenant Reads

A SaaS system can serve thousands of companies (*tenants*) and millions of users through a single cluster of Spring Boot, Redis, and PostgreSQL. If the application caches the result of `GET /orders/42` under the key `order:42` without distinguishing tenants, **a user from tenant B can receive tenant A's order 42**. If profile data is cached by `userId` while ignoring authorization state, someone whose permissions were revoked can still read information simply because the object remains in Caffeine or Redis.

This is a **data-scoping design flaw**, not merely "the cache hasn't refreshed yet". A short TTL does not guarantee leak prevention: during those few seconds of lifetime, responses can still contain another user's or tenant's transaction data. The more cache layers exist—browser/CDN, Spring Cache, Caffeine, Redis, Hibernate, or query caches—the more strictly a **consistent permission boundary** must be maintained.

The lesson **"Preventing Cross-User and Cross-Tenant Reads"** belongs to the **Security** chapter of the **DATA_CACHING** module. The goal is to design caches that reduce latency and data-source load while controlling **correctness, freshness, and capacity**; and to understand how to use **cache keys, TTL, eviction, invalidation, stampede protection, distributed caching, Caffeine, Redis, and Spring Cache** without weakening access control. The material covers threat models, tenant/user scopes, key construction, authorization on cache hits, changing permissions, HTTP/CDN, Spring patterns, testing, and operations.

## 1. A Cache Hit Can Become an Information Security Incident

Suppose two tenants share the same internal business ID:

```text
Tenant A:
    orderId=42
    customer="An"
    totalMinor=2500000

Tenant B:
    orderId=42
    customer="Bình"
    totalMinor=710000
```

A dangerous cache-aside implementation:

```text
GET tenant=A, orderId=42
    -> Redis MISS
    -> SELECT ... WHERE tenant_id=A AND order_id=42
    -> Redis SET order:42 = A's order

GET tenant=B, orderId=42
    -> Redis HIT order:42
    -> API returns A's order to B's user
```

Even though every PostgreSQL query includes `WHERE tenant_id = ...`, the **cache hit path never queries PostgreSQL**, so SQL-layer protection is never applied on the second read.

### Key Takeaway

**Every reused cached value must be valid for the request's current principal, tenant, permission scope, and representation.** You need both *partitioning* (never mixing keys/values) and *authorization* (access rights are always enforced). Missing either one can still leak data.

## 2. Distinguishing Tenant, Principal, Resource Owner, and Audience

Concepts frequently conflated:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Tenant** | Organizational unit with isolated data space and policies | Company A, Company B |
| **Principal** | Authenticated subject sending the request | User U-15, service account S-8 |
| **Resource owner** | Business owner of the object | Merchant M-21 belonging to tenant A |
| **Authorized scope** | Set of objects/fields/operations the principal is permitted to use | View orders for shop M-21, not other shops |
| **Role** | One input contributing to permission decisions | Viewer, finance-admin |
| **Policy version** | Generation of rules/permissions used to make decisions | acl-v7 |
| **Representation** | Specific content returned by the server for an audience | Admin view with PII, public view with PII masked |

A single user **can belong to multiple tenants**, and within the same tenant may only view specific merchants or projects. Therefore, a key `tenantId:resourceId` may suffice to partition **tenant-wide data permitted to be shared**, yet **not suffice** for data scoped by merchant, actor, or field visibility.

### Example of Varying Scope

```text
User U is a member of tenant A:
    finance role: sees cost price, revenue, payout bank account

User V is also a member of tenant A:
    support role: sees order ID, status, cannot see cost price
```

If both users hit `orderDetails:t:A:id:42` and the cached payload holds PII and cost price, a tenant-level key alone is **insufficient**. Either **cache a shareable projection** and filter fields after verifying permissions, or partition representations by **effective visibility policy**.

## 3. Three Types of Leaks to Prevent Simultaneously

1. **Cross-tenant read:** tenant A's resource is returned to tenant B.
2. **Cross-user read:** data belonging only to U1 is returned to U2 within the same tenant.
3. **Cross-privilege read:** a lower-privileged user receives a projection created/cached by a higher-privileged user.

```mermaid
flowchart TD
    R[Request: principal, tenant, resource, view] --> A[Authentication]
    A --> B[Verify membership and authorization]
    B -->|DENIED| X[403/404 per policy, do not read protected cache]
    B -->|ALLOWED| C[Select representation by effective scope]
    C --> K[Build canonical scoped cache key]
    K --> H{Cache lookup}
    H -->|HIT fresh enough/valid scope| OUT[Return representation]
    H -->|MISS/INVALID| L[Scoped source load]
    L --> DB[(PostgreSQL tenant predicates/RLS)]
    DB --> P[Projection + policy-safe cache put]
    P --> OUT
```

No step in this diagram may be skipped merely because Redis or Caffeine returns a HIT. **A HIT is a technical outcome**, not a security permit.

## 4. Threat Model: What Can an Attacker Do?

A malicious user does not need Redis admin privileges to exploit a cache:

- Create an object with the same business ID as an object in another tenant.
- Alter the tenant ID via query parameter, HTTP header, or GraphQL variable.
- Send multiple requests with varying filters to cause key collisions.
- Send two concurrent requests during a cold cache to exploit context races.
- After losing permissions, keep requesting an already-cached object.
- Change locale/media type to receive the wrong representation.
- Measure latency differences between cache hits and misses.
- Use list endpoints/search counts to infer the existence of forbidden records.
- Exploit a CDN caching private responses under a public URL.
- Leverage a background worker/job still holding a previous task's tenant context.

For internal privileged actors, other failures can occur: a custom serializer accidentally stores PII, a snapshot from tenant A is reused for tenant B, or a cache admin script deletes/publishes to the wrong namespace.

**Protection goal:** regardless of matching IDs, warm/cold cache states, changed permissions, or backend failures, the application must never return data outside the current scope.

## 5. Resolving Tenant from an Authenticated Source

Consider a request:

```http
GET /api/tenants/tenant-B/orders/42 HTTP/1.1
Authorization: Bearer <redacted>
X-Tenant-ID: tenant-A
```

Never blindly take `X-Tenant-ID` as the authorized tenant. A tenant ID appearing in a URL, header, or body is usually **only what the caller is requesting**, not yet authorized.

Proper flow:

1. Authenticate the token/session/service identity via the appropriate mechanism.
2. Verify the principal is authorized to **select tenant B** at request time.
3. Verify the principal is authorized to read order 42 and the requested view.
4. Construct `AuthorizedScope`/`AuthorizedQuery` from the verified information.
5. Use the **authorized scope** to build the cache key and query the origin.

### Multi-Tenant Privileges Do Not Mean All-Tenant Privileges

An admin may have permissions in tenants A and C, but not B. Seeing claim `roles:["ADMIN"]` alone is insufficient to assume admin across every tenant. Roles and memberships are typically bound to tenant/resource scopes.

**Validating the tenant ID source must happen even before cache key generation if the key could cause the app to accidentally read the wrong namespace.**

## 6. Design Rule: Authorization Before Cache Lookup

Wrong:

```java
@Cacheable(cacheNames = "order", key = "#orderId")
public OrderDetails read(UserPrincipal principal, UUID orderId) {
    authorization.assertCanRead(principal, orderId);
    return repository.load(orderId);
}
```

With Spring `@Cacheable`, on a cache hit **the method body may not run**, skipping `authorization.assertCanRead(...)`.

Architecturally sounder:

```text
REST/GraphQL handler
    -> AuthenticatedPrincipal
    -> OrderAuthorizationFacade.view(...)
        -> verify tenant membership and resource permission
        -> choose appropriate representation
        -> ScopedOrderCacheReader.read(authorizedQuery)
            -> cache hit/miss
            -> source fallback
```

Place authorization at an entry point **that executes on every request**, independent of the cache provider. Ensure no other code path calls the cached reader directly with a forged query.

### Defense in Depth

- The reader enforces `tenant_id`/scope when querying the source.
- Database row-level security (if used) or tested tenant predicates.
- Cached values include tenant/scope metadata verified upon return.
- Keys are partitioned by scope.
- Schema/code reviews prevent bypassing the facade.
- Test both cache hits and misses.

**Separating a facade alone does not guarantee safety** if the cached reader bean is invoked directly elsewhere. Use package/module boundaries, unexported interfaces, policy checks inside the reader, or backend tenant isolation to reduce risk.

## 7. Tenant-Wide Data vs. User-Specific Data

Not every cache needs a user ID.

| Data | Sensible Storage Scope | Condition |
| --- | --- | --- |
| Public configuration of a tenant | Tenant ID + config version | All readers are allowed to see that version |
| Shared product catalog within a tenant | Tenant + catalog/view version | Tenant read permission checked on every request |
| Contract pricing per merchant | Tenant + merchant + contract/visibility | Never shared with other merchants |
| Personal shopping cart | Tenant + user/cart ID + permission | Never reused for other users |
| Unread notification count | Tenant + user + filter/window | Never serve another user's count |
| Admin dashboard with PII | Tenant + audience/policy scope | Viewer must hold the corresponding role/permission |
| Team-scoped report | Tenant + authorized team/report scope | Membership/revocation verified before lookup |
| Non-personalized public article | Shared public namespace + representation | Contains no private/hidden data |

If every user in a tenant reads **the exact same payload**, adding user ID to the key adds no security over checking permissions; it only multiplies copies and lowers hit rates. Conversely, if the payload varies by user, **missing user/visibility scope is a security flaw**.

### Decision Rule

\[
\text{Reuse}(V, A, B) \text{ is safe}
\iff
A \text{ and } B \text{ are both authorized to see the same representation } V
\]

Evaluate **both data and permissions at read time**, not merely ID equality.

## 8. Choosing Cache Boundaries by Shareable Data

Two practical strategies exist:

**A. Cache raw tenant-owned entity and build representation after authorization**

```text
Tenant-scoped entity cache
  -> authorized facade
  -> per-request projection/filter/masking
  -> response
```

Pros: a single tenant-wide record can serve multiple views. Risks: the raw cached entity holds PII/secrets and requires strict internal protection; never send raw entities over HTTP or to logs.

**B. Cache pre-filtered representations per audience**

```text
(tenant, merchant, view, policyVersion)
  -> already-redacted DTO
```

Pros: cache entries exclude fields that the audience is forbidden to see. Risks: wrong view/policy versions or revoked permissions invalidate the representation; high cardinality when personalized per user.

**Both require authorization on every read.** No single strategy is optimal for every system.

## 9. Minimal Cache Keys Must Carry Exact Query Identity

**Unsafe** examples:

```text
order:42
userProfile:123
report:2026-12-05
dashboard:merchant-17
```

Keys improved with business scope:

```text
order:prod:v3:t:tenant-A:order:42
profile:prod:v2:t:tenant-A:u:user-123
report:prod:dv5:t:tenant-A:merchant:17:day:2026-12-05
dashboard:prod:v4:t:tenant-A:scope:finance:merchant:17
```

These are **logical shapes**, not a requirement that cache keys contain raw tenant/user IDs when privacy constraints apply; use non-sensitive internal IDs or opaque deterministic scope identifiers.

### Frequently Forgotten Dimensions

- Environment and cache namespace.
- Tenant ID **accepted by authorization**, not self-declared input.
- Resource ID with its corresponding uniqueness scope.
- User/merchant/team subject if the payload is private.
- Policy/view/role *corresponding to the representation*, not just a role label.
- Locale, currency, timezone if payload differs.
- Projection/schema/serialization version.
- Filters, sort, pagination, time range.
- Snapshot revision/generation when keys are versioned.
- Feature flag/plan tier if it alters readable content.

**Do not add dimensions by guesswork.** Separating `tenant+user` does not replace proving every field in the response belongs to that scope.

## 10. Collisions: Why Unstructured String Concatenation Leaks Data

An ad-hoc key builder:

```java
String key = tenantId + ":" + userId + ":" + resourceId;
```

If components can contain the separator and are unescaped, two distinct tuples yield the same key:

```text
tenant = "a:b", user = "c",   resource = "d"
tenant = "a",   user = "b:c", resource = "d"

Same string: "a:b:c:d"
```

Or `t=12,u=3` collides with `t=1,u=23` when concatenated without a delimiter:

```text
"12" + "3" = "123"
"1" + "23" = "123"
```

**Key collision is a correctness bug and can cause data leaks.**

Better practices:

1. Use a typed `CacheKey` object with typed fields.
2. Encode each component unambiguously (length-prefixing, stable escaping).
3. Normalize IDs/case only when business semantics allow.
4. Include namespace/version.
5. If hashing tuples, use stable canonical serialization and an appropriate hash.
6. Test collisions using tuples containing delimiters, Unicode, and nulls.
7. Never use Java `Object.hashCode()` for stable cross-JVM Redis keys.

**Hashing does not replace authorization.** If two tuples produce the same hash (however rare), misrouting remains possible; use collision-resistant techniques and verify scope inside the value when required.

## 11. Typed Keys in Java: Built by the Backend, Not Caller Input

An intentional example:

```java
import java.util.UUID;

record TenantId(UUID value) {}
record UserId(UUID value) {}
record OrderId(UUID value) {}

record ScopedOrderKey(
    TenantId tenantId,
    OrderId orderId,
    int representationVersion
) {
    ScopedOrderKey {
        if (tenantId == null || orderId == null
                || representationVersion <= 0) {
            throw new IllegalArgumentException("Invalid scoped key");
        }
    }

    String toRedisKey() {
        // UUIDs contain no ':'; namespace is backend-fixed.
        return "orders:prod:v" + representationVersion
            + ":t:" + tenantId.value()
            + ":id:" + orderId.value();
    }
}
```

This illustrates a **tenant-owned resource sharing the same representation after authorization**. If the order view varies by user or permission, the key must include **audience/visibility identity**, or cache the raw tenant entity and project per request under strict security controls.

### Verify Origin After Key

Even with key `orders:prod:v3:t:A:id:42`, the origin query must constrain scope:

```sql
SELECT id, tenant_id, status, amount_minor
FROM orders
WHERE tenant_id = :authorized_tenant
  AND id = :order_id;
```

Never write `WHERE id = :id` trusting "the cache key already has the right tenant" as your origin safeguard. On a Redis miss, SQL must still protect tenant boundaries.

## 12. Cache Values Should Also Carry Metadata to Catch Scope Mismatches

Example cache envelope:

```json
{
  "schemaVersion": 3,
  "tenantId": "tenant-A",
  "resourceId": "order-42",
  "audience": "merchant-owner-view-v2",
  "sourceRevision": 91,
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {
    "orderId": "order-42",
    "status": "PAID",
    "amountMinor": 2500000
  }
}
```

On read:

- The key builder computes the expected tenant/scope.
- The envelope carries tenant/resource/audience/schema metadata.
- The adapter **compares** envelope scope with expected scope.
- Mismatch → **CACHE_INVALID_SECURITY_SCOPE**; do not return the value.
- Quarantine/invalidate that specific key, alert, and fall back safely.
- Validate TTL/hard deadline and revision separately.
- Never log the full envelope or PII.

**Metadata does not prove authorization.** It catches key collisions/poisoning/serializer bugs as defense in depth; the principal must still be authorized to read the resource right now.

## 13. Authorization Must Reflect Current Permissions, Not Fill-Time Permissions

Timeline:

```text
T0 User U is finance-admin in tenant A
T1 U reads report; Redis caches result containing financial fields
T2 Admin revokes U's finance-admin permission
T3 U sends GET report again; key still has an entry
T4 If the system only sees Redis HIT -> it may return stale data
```

**A long TTL widens the leak window, yet even TTL=5s fails to prevent a 5s violation** if policy mandates immediate revocation.

Two mandatory steps:

1. Run authorization on every request at a trusted boundary.
2. When caches hold affected representations or permission decisions, implement a **revocation/invalidation/version strategy** matching the SLO.

### When a User Account Is Disabled Entirely

A non-expired token for a disabled account is a **session-revocation problem**. If business rules require immediate revocation, check trusted revocation status in auth middleware or use an appropriate token/session architecture; **no Redis data cache automatically invalidates a JWT**.

## 14. "Previously Authorized" Differs from "Still Permitted"

There are two separate state layers:

- **Entity state:** order p-42 exists, status PAID.
- **Authorization state:** whether user U is still allowed to view order p-42.

Caching an entity for 10 minutes **does not mean** permissions can also be cached for 10 minutes. When permissions change independently of entities, entity freshness does not guarantee current authorization.

Example:

```text
Entity cache:
  order42 -> rev91, hard TTL 120s

Permission:
  U -> finance role revoked at T+2s

At T+3s:
  entity still fresh
  permission NOT valid
  -> deny
```

Never use an entity's `hardExpiresAt` as the expiration for permissions, or vice versa.

### Dedicated Permission Cache

A `permissionDecisionCache` can help when permission checks are expensive, yet it is a **security-sensitive cache** with its own TTL/invalidation/revocation SLO. If the permission backend is unavailable, fallback must follow a fail-closed/trust policy; never treat "lookup error" as `ALLOW`.

## 15. Caching Permission Decisions: Strict Semantics for DENY/ALLOW

If a policy decision point returns:

```text
canRead(principal=U, tenant=A, resource=order42) = ALLOW
```

then the key must reflect at least:

- Principal identity or effective group/audience.
- Tenant/resource/operation.
- Permission/policy revision or trusted expiration.
- Scope of dependent data, such as merchant membership.
- Dynamic conditions that genuinely affect decisions: feature flags, account state, location/time if used by policy.

Example logical key:

```text
authz:v4:t:A:p:U:action:READ_ORDER:r:42:policy:g188
```

Even with a proper key, **policy generation validity must be checked** after revocation. If current is `g189` while the app reads `g188` from a stale local cache, the user can still be wrongly allowed.

### When Not to Cache ALLOW

- Permissions require near-instant revocation without reliable invalidation.
- Decisions depend on per-request context not fully captured in the key.
- Data is highly sensitive.
- The permission backend failed without a trustworthy fail-closed mechanism.
- Correct scope or expiration cannot be proven.

A permission cache can reduce latency, **but typically demands tighter freshness than general content caches**.

## 16. Distinguishing 401, 403, 404 from Cache Misses and Backend Errors

| Result | Meaning | Proper Cause |
| --- | --- | --- |
| `401 Unauthorized` | No valid authentication | Invalid or missing token/session |
| `403 Forbidden` | Authenticated but not permitted | Authorization from policy |
| `404 Not Found` | Not found or hidden per policy | Valid origin/authorization policy |
| `200 OK` + data | Permitted to read with representation | Authorized origin/cache hit |
| `304 Not Modified` | Client-held representation still valid per HTTP | Must still authorize/revalidate properly |
| `503` | Cannot serve/verify due to origin failure | Infrastructure/degraded |
| Redis `MISS` | Key absent from cache | **Unknown** HTTP status yet |

An API may **intentionally return 404 instead of 403** to avoid disclosing resource existence, per security policy. However, never emit 404 due to a **Redis timeout** or absent cache key, because nothing has been verified yet.

### Be Careful with Negative Caching

If U1 is denied and the API returns 404 per policy, **do not cache a shared 404 by resource ID alone** or authorized U2 will also be blocked. Negative caches may need scoping by principal/permission context, and permission changes must invalidate stale entries.

## 17. A Safer Spring Flow: Facade Followed by Scoped Cached Reader

Two-bean example so caching never replaces authorization:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;
import java.util.UUID;

record AuthorizedOrderQuery(
    UUID tenantId,
    UUID orderId,
    int viewVersion
) {}

record OrderView(
    UUID tenantId,
    UUID orderId,
    String status,
    long amountMinor
) {}

@Service
class OrderViewFacade {
    private final OrderAccessPolicy accessPolicy;
    private final ScopedOrderReader reader;

    OrderViewFacade(OrderAccessPolicy accessPolicy,
                    ScopedOrderReader reader) {
        this.accessPolicy = accessPolicy;
        this.reader = reader;
    }

    public OrderView read(UserPrincipal principal,
                          UUID requestedTenantId,
                          UUID orderId) {
        accessPolicy.assertCanReadOrder(
            principal, requestedTenantId, orderId);
        // Policy just verified principal/tenant/resource. Only use
        // tenant from a policy-approved context/contract.
        return reader.load(
            new AuthorizedOrderQuery(requestedTenantId, orderId, 3));
    }
}

@Service
class ScopedOrderReader {
    private final OrderViewRepository repository;

    ScopedOrderReader(OrderViewRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "tenantOrderViewV3",
        cacheManager = "redisCacheManager",
        key = "#p0.tenantId().toString() + ':'"
            + " + #p0.orderId().toString() + ':'"
            + " + #p0.viewVersion()"
    )
    public OrderView load(AuthorizedOrderQuery query) {
        return repository.loadTenantScoped(
            query.tenantId(), query.orderId());
    }
}
```

This is an illustrative skeleton: `OrderAccessPolicy`, `OrderViewRepository`, `UserPrincipal`, missing/error handling, bean config, and imports must be implemented. It is **safe only when `OrderView` has identical content for every principal allowed to read this resource**. If data is filtered by user/role, add query/view scope or project after authorization.

### Critical Caveat

`AuthorizedOrderQuery` in this example is a plain record that **any caller can instantiate**. To make it a stronger capability in production, restrict constructors/factories, enforce policy at protected boundaries, or re-verify scope in the reader. Never treat the class name "Authorized" as proof authorization ran.

## 18. `@PreAuthorize` and `@Cacheable`: Do Not Rely on Implicit Advice Ordering

An application might write:

```java
@PreAuthorize("@policy.canReadOrder(authentication, #tenantId, #orderId)")
@Cacheable(cacheNames = "orderView")
public OrderView read(UUID tenantId, UUID orderId) { ... }
```

The intent is to check permissions before caching. Yet in practice you also face:

- Method security interceptor, caching interceptor, and advice ordering.
- Spring proxy (JDK/CGLIB) configuration.
- Self-invocation bypassing the proxy.
- Bean methods called within the same class.
- Whether the cache key includes sufficient tenant/view/visibility dimensions.
- Whether authorization backend errors fail open.
- Whether policy applies at HTTP/endpoint before or after caching.
- Whether async/reactive methods retain context during evaluation.

**Do not deduce execution order by glancing at annotation placement in source code.** Test with real beans/proxies and a revoked user; or separate the authorization facade from the cached reader for clarity, plus defense in depth at the origin.

## 19. Caching Raw Data and Masking After Hit: Benefits and Risks

Example source entity:

```json
{
  "tenantId": "tenant-A",
  "customerName": "An",
  "email": "an@example.test",
  "totalMinor": 2500000,
  "internalCostMinor": 1800000
}
```

Public/support view may only expose:

```json
{
  "customerName": "A***",
  "totalMinor": 2500000
}
```

One option is caching the tenant-scoped source entity and **masking fields after authorization** per request. Risks:

- A controller accidentally serializes the raw entity directly.
- The cached object is mutable; one request mutates/strips fields, corrupting other requests.
- Logging/tracing prints raw fields.
- Redis cache values lack sufficient encryption/internal protection.
- Role-based projection is omitted on the hit path.

### Operational Rules

- Never pass raw entities to public response layers.
- Construct immutable view-specific DTOs.
- Maintain an explicit boundary between cached entities and representations.
- Never mutate cached objects per user.
- Snapshots carry verified tenant/schema metadata.
- Write integration tests verifying responses across multiple roles.

**The more sensitive data a cache holds, the higher the cost of securing internal access.** For highly sensitive data, consider not caching raw values or isolating them in restricted cache instances/namespaces.

## 20. Sharing Mutable Cached Objects Between Users Is a Distinct Bug

In Caffeine, the same object instance can be returned to multiple requests inside one JVM:

```java
OrderDto cached = cache.getIfPresent(key);
cached.setCustomerName(maskFor(principal)); // DANGEROUS
return cached;
```

If U1 mutates a field on the shared object and U2 reads it, U2 sees data modified for U1. This bug occurs **even when the tenant key is completely accurate**.

Mitigations:

- Immutable cached values, such as Java `record`s with immutable nested components.
- Never mutate cached payloads on the request path.
- Create a fresh output DTO for each representation.
- Avoid sharing mutable collections/maps.
- Defensively copy when mutable objects are unavoidable.
- Run concurrency tests with two principals across multiple threads.

**Caffeine caches by object reference**, whereas Redis usually deserializes fresh objects; however, custom serializers or adapters can still reuse references. Never assume every tier shares identical mutation semantics.

## 21. Redis and Caffeine L1/L2 Must Share Canonical Scoped Identity

Architecture:

```mermaid
flowchart TD
    API[Authorized tenant/user request] --> KEY[Canonical authorized scope key]
    KEY --> L1[Caffeine L1 per JVM]
    L1 -->|MISS| L2[Redis L2 shared]
    L2 -->|MISS| DB[(Tenant-scoped PostgreSQL)]
    DB --> L2
    L2 --> L1
    L1 --> OUT[Authorized response projection]
```

A subtle bug:

```text
Redis key: t:A:order:42
Caffeine key: order:42
```

Redis L2 partitions by tenant, while L1 **does not**; tenant B requests can hit A's L1 entry and never reach Redis. Scoped keys must stay consistent **across every tier**.

### Do Not Reset Permissions When Promoting L2 to L1

When copying a Redis value to Caffeine, preserve:

- Tenant/visibility/representation scope.
- Data source revision.
- Validated timestamp and hard freshness deadline.
- Schema version.
- Policy/permission generation if the value genuinely depends on it.

A fresh L1 physical TTL must never extend revoked permissions or push stale origin data past its deadline.

## 22. Redis Cluster Hash Tags Are Not Tenant Isolation

A key:

```text
order:{tenant-A:order42}:v3
```

Braces `{...}` in Redis Cluster mainly control **hash slot placement**, keeping multi-key operations in the same slot when designed properly. They **do not grant or restrict access permissions for tenant A**.

Two applications with Redis credentials covering the same namespace can still read each other's keys unless server ACLs/networking constrain them.

### Layers to Distinguish

| Mechanism | What It Solves |
| --- | --- |
| Tenant ID in key | Logical partitioning in the application cache |
| Value envelope scope validation | Detects key/value scope mismatches |
| Redis Cluster hash tag | Co-location for multi-key operations |
| Redis ACL/key patterns | Restricts Redis credential permissions by pattern/command |
| Network TLS/VPC/firewall | Restricts backend access and eavesdropping |
| Separate Redis instance/cluster | Stronger operational boundary if required |
| Application authorization | Determines which data a user may read |
| DB tenant predicate/RLS | Protects origin reads/writes |

**Do not treat a hash slot as a security boundary.** Redis Cluster distributes load; it does not enforce SaaS tenant IAM.

## 23. Cross-Tenant Risks When Caching Aggregated Data

A query:

```sql
SELECT COUNT(*)
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID';
```

If the key is just `paidOrderCount`, tenant B users can receive tenant A's paid order count. Even a bare number without names or PII can disclose business secrets or transaction existence.

A better key:

```text
summary:prod:v4:t:tenant-A:status:PAID:
    scope:merchant-17:window:2026-12-05
```

For role/team dashboards, include visibility scope or cache an aggregate **already protected at the tenant/merchant level** and enforce policy on return.

### Filter-Sensitive Queries

If a user is permitted to view merchant M1 yet sends `merchant=M2`, reject before reading the cache. Never rely on Redis lacking key `M2` to block attacks; once an authorized user warms that key, unauthorized users would receive cached data if authorization is skipped.

## 24. Negative Caches Must Also Follow Tenant and Principal Scope

If the origin returns `NOT_FOUND` for tenant A:

```text
product:{tenant-A}:p-42 -> NOT_FOUND
```

that **does not mean** tenant B also lacks `p-42`. If a service masks `FORBIDDEN` as 404, a shared 404 cache can cause users **who are authorized** to receive false 404s.

Cases to separate:

| Cache Result | Domain Semantics | Caution |
| --- | --- | --- |
| Key absent | CACHE_MISS | Domain result not yet known |
| `FOUND(value)` tenant A | Origin has the object | Do not return to B |
| `NOT_FOUND` tenant A | Absent/hidden in A per policy | Negative TTL and scope |
| `FORBIDDEN` user U | U lacks permission | Do not turn into global NOT_FOUND |
| Redis timeout | CACHE_UNAVAILABLE | Do not write negative entry |
| DB timeout | SOURCE_UNAVAILABLE | Do not fake 404 |
| `COUNT=0` tenant A | Valid aggregate of zero | Do not reuse B's count |

Consider **not caching authorization-derived 404s** when reliable scoped keys and invalidation are hard to build. Newly created items may need ultra-short negative TTLs or read-your-writes bypasses.

## 25. Tenant-Scoped Pagination, Search, and Filters

A list endpoint:

```text
GET /orders?status=PAID&page=0&size=20&sort=createdAt,desc
```

can vary by:

- Tenant.
- Merchants/teams the user is permitted to see.
- Status/filters/search text.
- Page/size/sort.
- Locale/timezone and soft-delete policy.
- View/schema version.
- ACL/policy version if selection varies by permissions.

Key `orderSearch:PAID:0` is insufficient. Use canonical query identity:

```text
q = {
  tenant: authorizedTenantId,
  visibleMerchantIds: sortedEffectiveScope,
  filters: normalizedFilters,
  page: 0,
  size: 20,
  sort: ["createdAt:desc", "id:desc"],
  viewVersion: 4
}
key = "order-list:v4:" + stableHash(canonicalEncode(q))
```

Use a stable hash over canonical encoding rather than unescaped string concatenation. **Be careful hashing huge permission lists**; a policy scope ID/version may be better if it accurately represents the authorized dataset.

### Lists Changing with Permissions

If a user is removed from merchant M2, an earlier cached list may still contain M2's orders. Checking only "is user still in tenant A" is insufficient; verify the **effective resource scope** of the list at read time or use permission-scoped representation caches appropriately.

## 26. Distinguishing View Authorization from Data Freshness Version

A snapshot:

```json
{
  "tenantId": "tenant-A",
  "resourceRevision": 91,
  "policyRevision": 7,
  "viewVersion": 3,
  "asOf": "2026-12-05T03:00:00Z"
}
```

Three versions with distinct meanings:

1. `resourceRevision`: origin content changed.
2. `policyRevision`: permissions/view policy changed.
3. `viewVersion`: schema/projection changed.

Never assume `resourceRevision=91` increments whenever a user's permissions are revoked. When permissions change independently, a cached rev91 resource can be data-fresh yet **unfit for the current audience**.

### Cache Hit Validity

A valid hit requires at minimum:

\[
ValidHit = ScopeMatches \land Authorized
\land SchemaCompatible \land FreshEnough
\land RevisionSatisfiesRequest
\]

When the representation depends on permission generation, add `PolicyGenerationCompatible` to the condition. Never rely on `TTL > 0` alone.

## 27. Invalidation After Membership and Permission Changes

Suppose U is removed from tenant A:

```mermaid
sequenceDiagram
    participant ADM as Admin
    participant AUTH as Authorization DB
    participant EVT as Outbox/Events
    participant C as Redis/Caffeine
    participant U as Former member U
    ADM->>AUTH: Revoke membership U in tenant A; COMMIT
    AUTH->>EVT: Publish revocation event
    EVT-->>C: Invalidate policy cache / bump generation
    U->>C: Attempt GET cached order A
    Note over C: Data cache may still contain value
    C-->>U: No data returned without renewed authorization
```

Goals:

- Deny per the revocation contract, **without waiting for entity cache TTL**.
- Cached data may remain present yet must never be returned to someone who lost access.
- Permission caches require dedicated invalidation/versioning/short deadlines.
- Do not confuse "user revoked" with "all tenant data must be deleted immediately" in every architecture.
- If privacy/deletion policy requires removing stored data, add **cache purge/data lifecycle**, not just access denial.

**Never promise instant revocation if policy cache/event propagation has an uncontrolled delay window.** Define the SLO and use a trustworthy authorization authority.

## 28. Difference Between Data Invalidation and Permission Invalidation

`OrderUpdated(rev92)` changes order content; `UserRemovedFromMerchant(U,M)` changes **who may view** orders. Both events have different impacts:

| Event | Tier to Review | Do Not Assume |
| --- | --- | --- |
| Order status changes | Data cache, aggregate/list cache | Permission cache is automatically invalidated |
| User removed from merchant | Permission/scope cache, personalized views | Every tenant entity changes revision |
| Support role downgraded to viewer | Effective view cache, field visibility | Tenant-only cached value is safe for viewer |
| Tenant disabled | Auth/session/account gate; optional purge | Caffeine/Redis automatically blocks requests |
| Public product price changes | Public/read-model cache + CDN | Security scope changed without policy change |
| GDPR/data deletion | All stored copies per policy | Access denial alone satisfies retention requirements |

Build a **dependency graph** across subjects, tenants, merchants, resources, and cache regions. If you evict only `userPermissions:U` while a rendered `dashboard:scope:finance` still holds data U may no longer view, enforce protection at the request boundary before reuse.

### Do Not Turn Every Revocation into `FLUSHALL`

Wiping the entire Redis Cluster to revoke one user triggers a cache cold storm, impacting all tenants and hurting availability. Prefer targeted permission cache invalidation, generation-based identity, or authoritative checks; only perform broad purges for incident/retention requirements with origin-load protection.

## 29. Rapidly Changing Permissions: Generations and Version Floors

An approach for permissions:

```text
authzGeneration(tenant=A, user=U) = 188

permission cache key:
    authz:tenant-A:user-U:gen188:read:merchant-17
```

When U loses permissions:

```text
DB: revoke membership, revision 189
Auth service: current generation becomes 189
Next request: uses key gen189; never reuses gen188 as current policy
```

Strict requirements:

- Generation updates must be observed **promptly** per the revocation SLO.
- Never regress from 189 back to 188 after a Redis failover/restart.
- If generation lookup is unavailable for sensitive permissions, **do not fall back to treating gen188 as still valid**.
- Permission-change events must be idempotent and ordered; stale events must not lower generation.
- Local Caffeine generation caches need an appropriate TTL that does not hollow out the revocation promise.
- Cached values must bind the correct audience/scope.

A monotonic `max(current, eventRevision)` update within scope guards against duplicate/reordered events; however, **Redis is not inherently durable** across all failovers. For strong revocation, the authorization source must hold the authoritative version.

## 30. Java `ThreadLocal` and Tenant Context Leaking Across Requests

Some applications use:

```java
TenantContextHolder.setTenant(authorizedTenant);
try {
    return service.read(...);
} finally {
    TenantContextHolder.clear();
}
```

Forgetting `clear()` in a thread pool leaves the reused thread holding the previous tenant:

```text
Thread T:
  Request A -> tenant A set
  exception -> cleanup missed

  Request B -> tenant B, context not properly reset
  cachedReader uses stale tenant A context
```

In practice, the bug may hide at the HTTP controller and surface only when a custom cache key generator or DB tenant resolver reads the stale `ThreadLocal`.

### Safe Practices

- Pass `AuthorizedScope` as an **immutable parameter** to cache keys and repositories.
- When `ThreadLocal` is unavoidable, use `try/finally` and test exception paths.
- Never rely on `InheritableThreadLocal` to guarantee tenant context across thread pools.
- With asynchronous executors, never assume security context propagates automatically.
- Perform proper cleanup in filters/interceptors.
- Test interleaved A/B requests on the same worker thread.

**A tenant context is authorization data, not a convenient global variable.**

## 31. Spring Security Context and `@Async`

When a service invokes `@Async` or `CompletableFuture.supplyAsync`, work may run on a different thread. The HTTP thread's `SecurityContextHolder` may be **absent** or propagate differently than intended on the executor.

Conceptually flawed:

```java
@Async
public CompletableFuture<OrderView> readAsync(UUID orderId) {
    UUID tenant = TenantThreadLocal.get(); // May be null or wrong.
    return CompletableFuture.completedFuture(
        cachedOrderReader.load(tenant, orderId));
}
```

Cleaner boundary:

```text
HTTP request
    -> authenticate/authorize tenant, operation, resource
    -> create immutable authorized query
    -> submit async work carrying explicit scoped query
    -> async cache adapter reads with scoped key
    -> source enforces tenant predicate/RLS
```

If async work needs **re-authorization at execution time** (because it may sit queued), carrying an old authorization result is insufficient. Carry actor ID + requested scope and query the authoritative policy right before executing sensitive work.

### Do Not Treat "Principal ID in Task" as a Permanent Capability

A request authorized at T0 may execute at T+10 minutes after the user is revoked. The domain must define whether tasks complete under submission-time permissions or must re-verify at execution time. For sensitive data exports, re-checking permissions at both execution and download is usually necessary.

## 32. Reactor Context in WebFlux: Tenant Must Travel with the Subscription

In a reactive stack, permissions/scope may live in the Reactor Context rather than a stable `ThreadLocal`. Illustrative example:

```java
Mono<OrderView> readReactive(UUID orderId) {
    return Mono.deferContextual(ctx -> {
        AuthorizedScope scope = ctx.get("authorizedScope");

        // Scope must be created by policy, not copied from request headers.
        ScopedOrderKey key = new ScopedOrderKey(
            new TenantId(scope.tenantId()),
            new OrderId(orderId),
            3
        );

        return reactiveCache.getOrLoad(
            key.toRedisKey(),
            () -> repository.readTenantScoped(
                scope.tenantId(), orderId)
        );
    });
}
```

This is **pseudocode**: `AuthorizedScope`, the reactive cache adapter, repository, and context lifecycle must be implemented. Do not treat `ctx.get("authorizedScope")` as an authority source just because the key exists; middleware must ensure it holds a verified scope.

### Common Pitfalls

- Capturing the tenant in a method **before subscription** and caching a shared publisher.
- Putting a `Mono` built from U1's context into a cache shared with U2.
- Using `ThreadLocal` to read principal after `publishOn` or scheduler hops.
- Keying solely by `orderId` while the query depends on runtime tenant context.
- Using `onErrorResume` to swallow permission backend errors.
- `@Cacheable` on reactive methods caching/reusing results while policy checks inside the publisher body are skipped on cache hits.
- Pushing scope-specific data into a hot shared `Flux` visible to new subscribers.

**Distinguish publisher assembly, subscription, cache lookup, and authorization lifecycles**; test with two concurrent Reactor contexts.

## 33. Reactive `Mono.cache()` Can Share Data Across Audiences

Example:

```java
Mono<UserProfile> shared = loadProfileFromRequestContext().cache();
```

If `shared` is a singleton field or reused across requests and `loadProfileFromRequestContext` selects the user from the first subscriber's context, subsequent subscribers receive the first user's cached profile.

A cached publisher is safe to share only when:

- Every subscriber is allowed to see the same result.
- Origin selection does not depend on subscriber-specific security context.
- Authorization still runs per request.
- Cache keys/publisher lifecycles are properly partitioned by scope.
- Cancellation/error caching and TTL are appropriate.

**Never use a global `Mono.cache()` for personalized data.** Keep publishers per-request or use a cache adapter with full keys and permission checks.

## 34. GraphQL DataLoader Usually Needs a Request-Scoped Cache

GraphQL uses DataLoader to batch and memoize lookups within a request. If a DataLoader holds:

```text
load(orderId = 42)
```

while the loader depends on the request's tenant, registering a **singleton DataLoader across HTTP requests** can reuse tenant A's result for tenant B.

Safe guidelines:

- Instantiate DataLoader registries per **request or authorized execution scope**.
- When using a cross-request cache, keys must carry tenant/principal/visibility like any cache.
- Batch queries still require `WHERE tenant_id = :authorizedTenant`.
- Resolvers check resource-level permissions, not just tenant membership.
- Sensitive fields enforce authorization at field/resolver boundaries where needed.
- Test multiple GraphQL aliases with the same ID under two auth contexts.
- Never cache GraphQL errors/permission failures as a global negative result.

**Batching to eliminate N+1 queries never justifies skipping permission checks.**

## 35. Hibernate/JPA Second-Level Cache and Query Cache

A team may guard Redis keys carefully yet overlook other caches:

- Hibernate second-level entity cache.
- Natural ID cache.
- Query result cache.
- Application memoization/static maps.
- Repository abstractions with internal caches.
- ORM/session-level identity maps.

An ORM L2 cache stores entries by entity ID and provider conventions. In a multi-tenant application, **verify that cache regions, key factories, and tenant identifier resolvers integrate properly**. Never assume every custom tenant filter/`@Filter` is automatically reflected in L2/query cache keys.

### Typical Risk

```text
Query tenant=A -> SELECT orders WHERE tenant_id=A
Hibernate query cache stores result based on query/params.

Query tenant=B:
    tenant selection is implemented by an implicit filter
    but cache key/custom integration accidentally omits tenant
    -> reuse A result IDs/values
```

This is an illustrative scenario to test, not a claim that every Hibernate version behaves identically. Developers must inspect their actual provider/version/config and **test tenant A/B end-to-end on hits and misses**.

For data requiring strong isolation, consider disabling ORM query result caching for queries with hard-to-prove security filters, using an explicit read-model cache with canonical scope keys instead.

## 36. PostgreSQL Row-Level Security Is an Additional Layer of Protection

With PostgreSQL RLS, a policy can require a tenant ID on the transaction session:

```sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_select
ON orders
FOR SELECT
USING (
    tenant_id =
    current_setting('app.tenant_id', true)::uuid
);
```

This is an **outline** requiring DBA review of table ownership, roles, default deny, null/invalid settings, write policies, bypass roles (`BYPASSRLS`), connection pooling, and transaction lifecycles.

A request can set scope within a transaction:

```sql
BEGIN;
SET LOCAL app.tenant_id = '00000000-0000-0000-0000-00000000000a';
SELECT * FROM orders WHERE id = :order_id;
COMMIT;
```

**Never take a UUID from an unauthorized header and pass it to `SET LOCAL`.** `SET LOCAL` must execute within the proper transaction/connection; using session-level `SET` with a connection pool without resetting can leak tenants across pooled connection reuse.

### RLS Does Not Protect Cache Hits Directly

If Redis already holds tenant A's wrong data under B's key, a cache hit executes no SQL, so RLS **is never invoked**. RLS is **defense in depth at the origin**, not a substitute for scoped cache keys and hit-time authorization.

## 37. Separate Tenant Datasources/Schemas Do Not Solve All Caches Automatically

A SaaS architecture may use:

- Shared database, shared schema + `tenant_id`.
- Shared database, per-tenant schema.
- Per-tenant database.
- Hybrid by customer tier.

Even when origins use completely isolated databases, **one shared Redis cluster with key `order:42`** still leaks data. Origin isolation and cache isolation are **separate boundaries**.

Conversely, even with per-tenant Redis instances, an app picking the wrong connection/namespace from forged input still reads the wrong tenant.

**Partitioning strength must be consistent across data sources, caches, search indexes, object stores, CDNs, and async jobs.**

## 38. Protecting Redis at the Infrastructure Layer

Properly scoped cache keys do not replace securing the Redis backend.

Controls to consider by environment:

1. Never expose Redis directly to the public internet.
2. Network segmentation/firewall/VPC and private endpoints.
3. TLS for Redis traffic where required.
4. Authentication/ACLs per app/service with appropriate key patterns/commands.
5. Avoid sharing one broad credential across all app groups when privileges can be separated.
6. Restrict dangerous commands and admin privileges.
7. Secret rotation; never log credentials.
8. Backup/replication/encryption-at-rest per data classification and infrastructure.
9. Restrict read access to dumps/snapshots/replicas, not just Redis commands.
10. Monitor anomalous access and ACL failures.
11. Define retention and PII classification for cached payloads.
12. Review blast radius of Redis Cluster failovers, migrations, and shared namespaces.

### Which Isolation Level Fits?

A shared Redis Cluster with logical namespaces lowers cost and boosts hit rates, **yet is not hard tenant isolation**. Customers with strict regulatory/contractual requirements may require dedicated instances, accounts, networks, or encryption boundaries.

**Cluster separation does not replace application authorization.** If tenant A's app credentials are used to query origin B due to a bug, data leakage can still happen.

## 39. Encrypting Cache Values: Which Layer Does It Protect?

Encryption reduces risk when:

- Redis snapshots/backups suffer unauthorized access.
- Redis operator privileges exceed permission to view plaintext data.
- Sensitive data needs protection beyond TLS.
- Data stored in shared environments requires an encryption boundary.

Distinguish clearly:

- **TLS:** protects data in transit.
- **Encryption at rest:** protects certain disk/backup storage forms.
- **Application-level encryption:** ciphertext inside the cache, with key management at app/KMS.

Encryption does not help if the application **decrypts tenant A's value and returns it to tenant B** due to key/authorization bugs. Nor does it help if the app's decryption credentials leak.

### If Using Per-Tenant Encryption Keys

Manage:

- Tenant/key IDs and key versions.
- Key rotation and access policies.
- Auditing of decrypt operations.
- Cache invalidation when keys are revoked.
- Failure behavior when KMS is unavailable.
- Memory/CPU overhead, latency, and origin fallback.
- Cross-tenant key selection never driven by forged inputs.
- No plaintext secrets in keys or logs.

**Encryption is defense in depth**, not proof a cached response matches the audience.

## 40. Do Not Put PII or Secrets in Cache Keys

Redis keys commonly show up in:

- Monitoring/tracing and logs.
- Key discovery/debugging tools.
- Redis snapshots/backups.
- Alerting and admin interfaces.
- Internal CLI transcripts.

Wrong:

```text
profile:tenant-A:an@example.test
session:Bearer-eyJhbGciOi...
report:salary:0123456789
```

Prefer non-sensitive surrogate/opaque IDs or canonical keyed digests where appropriate, plus versioned namespaces:

```text
profile:v3:t:<opaqueTenantId>:u:<opaqueUserId>
```

If using HMAC to keep keys from exposing raw identities, keep the secret safe and plan rotation; **HMAC does not replace cache-value encryption** or authorization.

### High-Cardinality Logs and Metrics

Do not use raw `userId`/`tenantId`/authorization tokens as per-request metric labels. Metric cardinality explodes while creating duplicate identifying data in observability systems. Use `cacheRegion`, `outcome`, `permissionDecisionType`, and bounded-cardinality groups; trace IDs require their own retention/PII policies.

## 41. HTTP Cache and CDN: Shared Responses Are Dangerous When Personalized

An API returning:

```http
GET /api/me/profile HTTP/1.1
Authorization: Bearer <redacted>
```

if containing private data while a proxy/CDN keys solely by **URL**, can serve the previous user's body to another request.

Check:

- Response `Cache-Control`.
- CDN cache key and whether auth/cookies/tenant context are forwarded.
- Cache behavior on authenticated requests.
- `Vary` on headers that change the representation.
- Authorization before returning 200 or 304.
- Logout/revocation behavior with browser private caches.
- Avoid shared caches for sensitive data without guaranteed partitioning.

### Policies Commonly Considered

```http
Cache-Control: private, no-cache
Vary: Accept-Language
```

`private` directs responses to private caches; `no-cache` allows storage yet requires revalidation before reuse. For highly sensitive data or data that must not outlive a session:

```http
Cache-Control: no-store
```

These example headers **do not replace actual security checks**. `private` does not make browsers delete already-stored bodies when permissions are revoked; `no-store` intends to restrict storage, yet browser/client implementations and previously stored copies still need analysis.

### Beware `Vary: Authorization`

Setting `Vary: Authorization` alone is not a safe strategy for enabling `public` on personalized responses. Shared-cache semantics and CDN configurations can be subtle; unless partitioning and policy are proven, **default to never sharing private responses**.

## 42. `ETag` and `304` Must Not Bypass Permissions

Timeline:

```text
T0 U is authorized to read account statement -> ETag "view-r42"
T1 U loses permissions
T2 U sends GET If-None-Match: "view-r42"
T3 Server compares ETag alone and returns 304
T4 Browser keeps using body cached at T0
```

A `304 Not Modified` carries no body, yet instructs the client to reuse the **stored representation**. Returning 304 **before checking permissions** can sustain unauthorized access to sensitive data after revocation.

**Authorize before deciding 304**, just as before returning 200.

### ETag per Representation

If an admin sees a full profile and a viewer sees a redacted profile, strong ETags must reflect **the actual representation**; never carelessly reuse the same strong tag across different byte sequences. Yet even a properly scoped validator **does not replace authorization**.

If a CDN revalidates with origin and serves a cached body, ensure edge cache keys/policies do not mix audiences. A 304 at origin does not specify which client may receive the stored body.

## 43. Caching Tenant Data in Object Storage or Export Reports

A 500 MB report does not belong in Redis; it can be generated in object storage with metadata cached:

```text
reportJob:t:A:reportId:567
    -> objectStorageKey, edition, asOf, owner/scope
```

If user B guesses `reportId=567`, never return a download URL from cached metadata without checking permissions. Even short-lived signed URLs can be shared and act as a **capability** that must be issued carefully.

Checkpoints:

- Authorization when **starting** the report job.
- Scope binding when the **worker builds** the report.
- Authorization when **checking job status**.
- Authorization when **fetching URLs/downloading**, per policy.
- Store report objects under tenant-specific namespaces/ACLs.
- Artifact versioning, retention, and deletion workflows.
- Tokens/URLs in logs can leak download rights; avoid logging details.

**Metadata caching must never turn a report ID into a permit to access the report body.**

## 44. Background Workers and Message Consumers Must Carry Valid Tenant Scope

A consumer receives an event:

```json
{
  "eventId": "evt-123",
  "tenantId": "tenant-A",
  "orderId": "order-42",
  "revision": 91
}
```

Even for post-commit events from trusted sources, `tenantId` must be validated against **schema, publisher identity, and business data** when updating projections/caches. If a consumer accepts messages from untrusted sources to write Redis keys for another tenant, **cache poisoning** occurs.

### Common Mistakes

- A job uses a leftover `ThreadLocal` tenant from a prior job.
- An event invalidates generic `order:42` instead of `tenant-A:order:42`.
- Consumer trusts payload tenant unverified instead of the source record.
- DLQ replay for tenant B writes into namespace A.
- Batch processing spans multiple tenants while the origin loader omits `tenant_id`.
- Permission-change events fail to reach permission caches or reach only one JVM.
- Multi-key Lua scripts operate on keys from different tenants in one operation.
- Retries after timeouts rebuild snapshots under a changed tenant context.

**Event-driven pipelines are cache write paths requiring authorization/trust boundaries**, not just HTTP controllers.

## 45. Invalidation Fan-Out and Event Channels Do Not Guarantee Every JVM Updated

With 20 Spring Boot instances, a permission change may need to affect:

```text
Redis permission cache
Caffeine permission caches on 20 JVMs
Redis personalized projections
Caffeine L1 views on some JVMs
HTTP/CDN cached variants
Active sessions/tokens
```

With Redis Pub/Sub notifications, disconnected subscribers miss events (depending on design); with Kafka sharing one consumer group, **do not assume every JVM receives every event**. Broadcasting local invalidation to every instance requires an appropriate fan-out mechanism or key generation/freshness revalidation.

### A Coordination Approach

- The permission source holds the **authoritative generation**.
- Writers commit + emit durable change events.
- Redis cache regions update/invalidate by version.
- L1 Caffeine uses permission values only while their generation remains valid.
- When permissions cannot be verified and policy requires strict revocation, **fail closed**.
- Keep bounded TTLs plus reconciliation/monitoring for missed events.
- Audit revoke-effect latency.

Never design around a single "Redis DEL succeeded" message and assume every browser/JVM has dropped private copies.

## 46. Side Channels via HIT/MISS Differences

Even when response bodies hide PII, observers can inspect:

- HTTP status 403 vs. 404.
- Response times between cache hits and misses.
- Response sizes/headers.
- Presence or variants of `ETag`.
- `Cache-Control`/`Age`/`Via` headers.
- Error rates when resources exist vs. do not exist.

If an attacker can send requests with someone else's ID, those differences can disclose **whether a resource exists**.

### Appropriate Controls

- Check authorization before resource-specific cache lookups in use cases needing existence hiding.
- Return errors under a consistent API existence-hiding policy.
- Never expose cache keys, tenant names, or internal metadata in responses.
- Rate-limit enumeration and monitor abnormal failures.
- Do not assume "all responses will have constant latency"; uniform padding is hard and resource-heavy—evaluate against your threat model.
- Review negative cache entries: HIT NOT_FOUND timing differing from MISS origin lookup can leak signals.
- For highly sensitive resources, consider reducing caching or using explicit secure access paths.

**Protecting the body is necessary but not sufficient**: existence and timing can also be sensitive signals.

## 47. Cache Poisoning via Uncanonicalized Parameters

If keys are built from only part of the inputs:

```text
Key = tenantId + ":" + productId

Request A:
  ?fields=id,name,status (low visibility)
  -> caches low-view

Request B:
  ?fields=id,name,internalCost (high visibility)
  -> caches high-view under the same key
```

If request B warms the cache first, request A may receive `internalCost` without permission. If request A warms first, request B receives incomplete data. Both prove **representation identity is insufficient**.

Watch out for:

- `fields`/`include` expansions.
- Locale, country, currency.
- Account plan/feature flags.
- Sort/pagination/filters.
- HTTP media types and compression.
- Masking/redaction policies.
- Query param casing/Unicode canonicalization.
- Spoofed tenant ID or role headers.

**Build keys from the canonical representation of an authorized query**, never from unvalidated request URL strings.

## 48. Security Must Not Trade Authorization for Low TTLs

A common objection:

> "The cache only lives 5 seconds, so we don't need tenant in the key."

This is broken at the correctness level. Consider two requests 5ms apart:

```text
T=0ms Tenant A reads order 42 -> cache put
T=5ms Tenant B reads order 42 -> cache hit A
T=5000ms Key finally expires
```

The data leak has already occurred regardless of later expiration. TTLs serve to **bound staleness or retention**, never to replace scope isolation or authorization.

Likewise, adding `eviction`/`maximumSize` does not stop serving a wrong hit. The faster the cache, the harder the bug can be to notice because no query reaches the origin where tenant predicates live.

## 49. Capacity and Performance of Per-User Keys

Out of fear of leaks, a team decides to use `tenantId:userId:resourceId` for every value. This can multiply copies dramatically.

Suppose:

```text
10,000 users
1,000 products shared within one tenant
Each ProductCard cache footprint ~2 KiB
```

If each user gets a separate copy of every product:

\[
10{,}000\times1{,}000=10{,}000{,}000\text{ entries}
\]

\[
10{,}000{,}000\times2\text{ KiB}
=19{,}531.25\text{ MiB}
\approx19.07\text{ GiB}
\]

This excludes key/metadata/allocator/replica overhead, and does not assume every user reads every product. Conversely, if the product view is **genuinely identical** for all authorized users, a tenant-scoped entity cuts cardinality drastically.

**Choose a cache scope narrow enough for the representation**, neither so broad as to leak data nor so narrow as to waste memory. Protect access via **per-request authorization**, not infinite cache duplication.

### Which Tier Should Hold Personalized Data?

- Caffeine L1 keeps separate copies per JVM, multiplying RAM across replicas.
- Redis L2 shares versions by scope.
- Browser private caches may hold data past logout until cleared per policy.
- Shared CDNs are usually unsuitable for personalized views unless partitioning safety is proven.

Measure hit ratios, unique scoped keys, memory weight, evictions, and origin QPS by **cache region**; avoid raw principal IDs in metrics.

## 50. Fail-Open vs. Fail-Closed When Authorization Backends or Caches Fail

A permission cache can encounter:

```text
GET authz:tenant-A:user-U:... -> Redis TIMEOUT
```

This means **the cached decision could not be checked**, neither default `ALLOW` nor `DENY`. Behavior depends on verification ability:

1. Query the authoritative authorization source within timeout/budget if available.
2. If unable to verify and the operation is sensitive, **fail closed** or degrade per policy.
3. Never reuse stale ALLOW beyond the revocation SLO.
4. Never turn a cache timeout into a fake HTTP 404 unless that matches API policy.
5. Never cache source errors as `ALLOW` decisions.
6. Track `authz_source_unavailable` and `denied_due_to_unverifiable_policy` separately.
7. Do not flood the permission DB without bounds during a Redis outage; use circuit breakers/bulkheads while **preserving security during load shedding**.

### Data Caches Differ from Authorization Caches

A failing Redis product cache may be bypassed to read DB if budget remains. A failing Redis permission cache may require **halting the action** if no alternative permission authority exists. Both raise Redis exceptions, yet carry **different security semantics**.

**Never apply one global `ignoreCacheErrors=true` across both data caches and authorization caches.**

## 51. Cross-Tenant and Cross-User Anti-Leak Test Matrix

| Case | Setup | Expectation |
| --- | --- | --- |
| 1 | Tenant A and B both have `orderId` 42 | Different scoped keys and payloads; no leak |
| 2 | Users U1/U2 in same tenant; only U1 may view order | U2 denied even when cache warmed by U1 |
| 3 | Admin sees `internalCost`, viewer does not | Viewer never gets cached admin view |
| 4 | User membership revoked after cache warm | Next request denied per revocation SLO |
| 5 | User's allowed merchants change | List cache drops revoked merchant |
| 6 | Request spoofs `X-Tenant-ID` | Unauthorized tenant rejected |
| 7 | Source SQL query misses tenant predicate | Test fails / DB RLS blocks |
| 8 | Caffeine L1 key misses tenant, Redis key has tenant | Test catches leak from L1 |
| 9 | Caffeine scoped key, Redis L2 key misses tenant | Test catches leak from L2 |
| 10 | Cached value has tenant metadata mismatch | Value rejected, alert/invalidation triggered |
| 11 | Key concatenation tuples with `:` | No collisions |
| 12 | Reordered equivalent query filters | Canonicalized properly without mixing scopes |
| 13 | Different roles/views for same resource | Key/representation boundaries hold |
| 14 | Cached `COUNT=0` for tenant A | Not returned for tenant B |
| 15 | Negative `NOT_FOUND` for tenant A | Not applied to B |
| 16 | U1 gets 404 from deny, U2 is permitted | U2 not blocked by global negative cache |
| 17 | Redis timeout | Never converted to permission ALLOW |
| 18 | Permission source timeout | Fail-closed/degraded per policy |
| 19 | Cache hit from a revoked role | Denied before returning |
| 20 | Data TTL valid, permission expired | Authorization verified separately |
| 21 | Cache PUT from old-rev loader after revoke/commit | Version/policy guard blocks |
| 22 | Spring `@Cacheable` hit | Authorization facade still executes |
| 23 | Spring self-invocation | Test catches proxy bypass |
| 24 | WebFlux two concurrent Reactor Context tenants | No publisher/value reuse across tenants |
| 25 | `@Async` task runs after tenant switch | Scope explicitly passed/re-verified |
| 26 | `ThreadLocal` not cleared on exception | Test catches context leak |
| 27 | GraphQL DataLoader reused across requests | Test prevents cross-request memoization |
| 28 | ORM L2/query cache per tenant | No mixing when entity IDs collide |
| 29 | HTTP CDN public cache of personalized response | Test prevents public storage/leak |
| 30 | ETag matches yet permissions revoked | No `304` before auth |
| 31 | Browser keeps private response after logout | Privacy/retention policy enforced |
| 32 | Report job status by tenant | Never returns another tenant's metadata/link |
| 33 | Signed download URL from cached report | Authorization/scope verified |
| 34 | Spoofed tenant in background event | Validation/permission/trust boundary holds |
| 35 | Redis PubSub invalidation subscriber misses event | Permission freshness/fail-closed still meets SLO |
| 36 | Redis Cluster reshard/failover | Cache unavailable never becomes ALLOW |
| 37 | Cache backend ACL denied | Privileges not widened to mask error |
| 38 | Mixed user roles concurrent requests | Shared Caffeine cached objects never mutated |
| 39 | Security-sensitive data key logging | No raw PII/tokens logged |
| 40 | Attacker enumerates record IDs | Status/timing leaks assessed per threat model |
| 41 | Schema/policy upgrade | Versioned keys never read old high-privilege projection |
| 42 | Same resource ID across two environments | Prod/staging namespaces do not collide |
| 43 | Tenant deletion | Data/keys/artifacts erased per retention policy |
| 44 | High-cardinality personalized keys | Capacity/admission stay within budget |
| 45 | Permission generation reset after failover | Old ALLOW not resurrected |

Run these tests **on both cache hits and misses** against real Redis/Caffeine/Spring Cache at the integration level. A unit test on `cacheKeyFor(tenant)` does not prove controller security and cache interceptors work together.

## 52. Integration Test: Warm Cache with Authorized User, Then Test Another User

The most important test pattern is **positive warm-up + unauthorized read**:

```java
@Test
void cacheHitMustNotBypassAuthorization() throws Exception {
    UUID tenantA = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();
    UserPrincipal allowed = userAllowedFor(tenantA, orderId);
    UserPrincipal denied = anotherUserDeniedFor(tenantA, orderId);

    // Authorized user warms the entry.
    OrderView first =
        facade.read(allowed, tenantA, orderId);

    assertEquals(tenantA, first.tenantId());

    // Once entry exists, unauthorized user must still be blocked.
    assertThrows(
        AccessDeniedException.class,
        () -> facade.read(denied, tenantA, orderId)
    );
}
```

This is a test skeleton: `facade`, `userAllowedFor`, `anotherUserDeniedFor`, imports, and fixtures must exist in the project. Crucially, **do not clear the cache before the second user's call**, because the test must prove the cache hit path preserves authorization.

### Two Mandatory Follow-Up Checks

- Warm with tenant A for `orderId=42`, read the same ID as tenant B, and assert A's data is never returned.
- Warm with an admin view, read as a viewer, and assert restricted fields **do not appear** in the response or serialized payload.

A test checking only status codes can miss field leaks; compare the **full JSON response against policy**, including nested fields and list items.

## 53. Concurrency Test with Two Principals and Key Collisions

A race test:

```text
N concurrent threads:
    50% requests actor U1 (tenant A)
    50% requests actor U2 (tenant B)

Identical business order ID: "42"
Cold Caffeine L1, Redis L2
Loaders finish in random order

Invariant:
    Every U1 response contains tenant A
    Every U2 response contains tenant B
    No field of A in B's response or vice versa
    Cache keys/value envelopes never collide
```

Additional tests:

- Handler exception between setting and clearing `TenantThreadLocal`.
- JVM thread-pool thread reuse across many iterations.
- Async executor/scheduler context switching.
- Caffeine single-flight loader not merging two tenants into one key.
- Redis GET from tenant A finishing after request B starts.
- Invalidation/permission update events interleaving with cache puts.
- Multi-version rolling deployment where one JVM runs an older projection.

**Do not rely on random sleeps as your entire testing strategy.** Use latches/barriers to force the exact interleavings of the bugs you want to catch.

## 54. HTTP/CDN Security and Revalidation Testing

End-to-end flow:

```text
1. User A logs in, GET /api/me/orders -> 200, body A.
2. Verify Cache-Control/Vary/ETag against policy.
3. User A logs out or is revoked.
4. User B logs in on the same browser/test proxy.
5. GET same URL, possibly sending A's If-None-Match.
6. Must not return A's body or 304 using A's validator.
7. Shared edge caches do not store private responses against policy.
8. If browser retains A's body locally, verify logout/privacy requirements.
```

Specifically:

- A `304` without a body is still authorization to reuse an old body.
- `private` does not mean browsers cannot retain sensitive bodies.
- `no-store` is the stronger directive for responses that must not be stored by HTTP caching.
- Never emit ETags containing secrets or raw user IDs.
- CDN rules/edge scripts must be tested like security code.
- Compression/locale variants need valid cache keys/`Vary`, yet never replace auth.

### Why Spring MockMvc Alone Is Insufficient

MockMvc typically does not execute production CDN/edge rules, browser caches, or reverse proxy configurations. Integration/E2E tests through the **actual HTTP architecture** are required to verify cross-user data isolation.

## 55. Runbook When a Cross-Tenant Cache Leak Is Detected

This is a **security incident**, not merely a performance issue.

1. **Contain scope:** identify affected cache regions, key patterns, tenants/users, timeframe, versions, and endpoints.
2. **Stop serving wrong data immediately:** disable the unsafe cache path or force permission checks/bypass under an origin-protection plan.
3. **Preserve required evidence:** logs/traces/audit records per policy, without spreading PII further.
4. **Verify origins are unmixed:** DB tenant predicates/RLS, read models, report artifacts.
5. **Inspect all cache tiers:** per-JVM Caffeine, Redis, ORM, CDN/browsers, GraphQL DataLoader.
6. **Prevent stale re-entry:** fix scoped keys, payload validation, authorization ordering, and policy generations.
7. **Purge contaminated entries accurately:** alongside TTL/generations and traffic-aware warm-up; avoid blind `FLUSHALL` when targeted purges work.
8. **Determine disclosure scope:** who accessed which data and during what window, based on audit evidence.
9. **Evaluate notification/legal obligations** per organizational policy and applicable law.
10. **Recover with tests:** warm-hit cross-tenant tests, revoked roles, concurrency, HTTP/CDN.
11. **Monitor post-remediation:** denied cache hits, tenant mismatches, payload scope errors, and origin QPS.
12. **Root-cause review:** do not stop at "forgot tenant in key"; check for bypassed permissions or insufficient cache variants.
13. **Add CI tests and threat-model checklists** for endpoints sharing the same pattern.
14. **Review retention** so out-of-scope copies do not remain in backups/object stores if policy requires removal.

**Never silently patch a cache key and declare the incident over.** Determine whether data was actually served to unauthorized parties and follow proper security accountability.

## 56. Quantitative Analysis: Small Bugs Multiply Rapidly

Suppose a SaaS runs:

```text
40 Spring API JVMs
Caffeine L1 hit = 90%
Redis L2 hit = 95% of L1 misses
API read traffic = 20,000 req/s
One endpoint omits tenant from cache key
This endpoint accounts for 5% of traffic
```

Affected endpoint requests:

\[
Q_{\text{endpoint}}=20{,}000\times0.05=1{,}000/\text{s}
\]

If a small 0.1% fraction of endpoint requests experience a cross-tenant key collision and receive the wrong value (an illustrative audit assumption, **not an empirical rate**):

\[
N_{\text{wrong}}=1{,}000\times0.001=1\text{ response/s}
\]

Over 10 minutes:

\[
1\times600=600\text{ responses}
\]

This illustrative calculation shows that **low-probability bugs on cache hit paths still cause many exposures at high traffic**. That does not mean every collision leaks bodies; real logs/evidence must determine incident scope.

### Hit Rate Does Not Measure Security

Combined hit ratio:

\[
H_{\text{combined}}
=0.90+(1-0.90)\times0.95
=99.5\%
\]

looks operationally strong, **yet proves zero isolation**. Repeatedly hitting a wrong cross-tenant entry **increases hit rates** while making security worse.

Therefore, measure correctness and isolation via dedicated tests and signals rather than treating cache performance as proof of valid permissions.

## 57. Observability and Alerting Specifically for Security Scope

Signals to capture:

| Signal | Purpose |
| --- | --- |
| `cache_scope_mismatch_total` | Key/value envelope mismatched tenant/audience |
| `cache_lookup_total{outcome}` | Explicit HIT/MISS/ERROR/INVALID |
| `authz_decision_total{decision,operation}` | Allow/deny rates without raw identity |
| `authz_source_error_total` | Authorization could not be verified |
| `authz_generation_lag_seconds` | Delay observing permission changes |
| `revocation_to_enforced_lag_seconds` | Revocation commit to enforcement across all paths |
| `cache_stale_scope_rejected_total` | Cached result rejected due to policy revision |
| `http_private_response_shared_cache_violation_total` | Bad CDN/public policy caught by tests/monitors |
| `cache_key_cardinality_by_region` | Detect personalized cache explosions |
| `cache_eviction_total` / used memory | Capacity shifts affecting access/fallbacks |
| `source_tenant_guard_fail_total` | Origin query missing/wrong tenant predicate detected |
| `security_incident_indicator_total` | Anomalies in ID enumeration or cross-scope attempts |
| `data_deletion_purge_backlog` | Pending retention/deletion propagation |
| `http_304_total` and authorization checks | Revalidation not skipping permissions |

Never create metric labels per user ID or tenant ID across millions of identities. For specific investigations, use **access-controlled, retention-bounded, redacted audit/tracing**.

### High-Priority Alerts

If `cache_scope_mismatch_total > 0` on an endpoint serving private data, treat it as an important signal for immediate investigation rather than raising TTLs or restarting Redis. Still verify against false positives from schema migrations before asserting active exploitation without evidence.

## 58. Deployment Runbook for Caching a New Multi-Tenant Endpoint

**Before adding caching:**

1. Classify the resource and sensitive fields.
2. Identify tenant/resource/field owners.
3. List who is allowed to view **the exact same representation**.
4. Resolve tenant membership and permissions from a trusted source.
5. Define key identity: tenant, principal/visibility, filters, schema.
6. Choose where authorization runs on every cache hit.
7. Define policy update/revocation SLOs.
8. Identify existing cache layers: ORM, Caffeine, Redis, HTTP/CDN, DataLoader.
9. Define TTL/hard deadlines and privacy deletion handling.
10. Design warm-hit cross-user/cross-tenant tests.

**When coding and integrating:**

- Typed authorized query + canonical key.
- Tenant predicate/RLS at origin.
- Immutable cached values.
- Payload scope metadata.
- Tested authorization facade or method boundary.
- Origin fallbacks preserve tenant scope.
- Scoped negative caching; never cache errors as 404.
- Separate event invalidation/generation for data vs. permissions.
- Redis ACL/network/secrets and logging hygiene.

**During rollout:**

- Canary and inspect responses across multiple principals.
- Verify HTTP/CDN cache headers.
- Monitor mismatches and revocation lag.
- Track key cardinality, memory, and cold misses.
- Never enable public caching for personalized data.
- Provide a kill switch/bypass for unsafe cache paths.
- Prepare incident response/retention workflows.

## 59. Case Study Exercise: Multi-Tenant SaaS Order Management

A platform runs:

```text
20 Spring Boot JVMs
Caffeine L1 (TTL 20s)
Redis Cluster L2 (TTL 60s)
PostgreSQL shared schema + tenant_id

Tenants:
    A and B both have orderId=42.
    A has users U1 (finance admin), U2 (support), U3 (former member).
    B has user V1 (merchant manager).

Views:
    Finance view: internalCostMinor, customerPII, revenue.
    Support view: orderId, maskedCustomerName, status.
    Merchant view: only orders within authorized merchants.

Current implementation:
    Spring @Cacheable(key="#orderId") on service.
    Authorization inside the method body.
    Redis L2 key tries adding tenant, while Caffeine L1 key stays orderId.
    GET /api/me/dashboard sets Cache-Control: public, max-age=30.
    App uses ThreadLocal for tenant inside @Async report generator.

Events:
    T0 U1 warms order 42.
    T1 U2 reads order 42.
    T2 U3 is revoked from tenant A.
    T3 U3 sends If-None-Match from a previously viewed report.
    T4 V1 in tenant B requests orderId=42.
    T5 Redis Cluster failover causes permission cache timeout.
```

### Questions

1. Which points can cause cross-tenant and cross-user data leaks?
2. Why is adding tenant to the Redis key while leaving the Caffeine key as `orderId` still broken?
3. Why is authorization inside a `@Cacheable` method body not guaranteed to run on hits?
4. Which cached DTO can finance view and support view safely share?
5. Should user ID always be added to a tenant-wide product catalog key?
6. U3 is revoked while Redis TTL has not expired; what must the system do?
7. Can U3's `If-None-Match` receive `304` without checking permissions?
8. Why is `Cache-Control: public` dangerous on `/api/me/dashboard`?
9. Does `Vary: Authorization` alone protect a shared CDN in all cases?
10. How can an async report job reading tenant from `ThreadLocal` fail?
11. If the Redis permission cache times out, can the app default to ALLOW for U3?
12. When tenants A and B share order IDs, what constraint does origin SQL need?
13. Can PostgreSQL RLS eliminate the need for scoped Redis cache keys?
14. How can a delimiter-free key `tenantId + userId` collide?
15. How do tenant A's `COUNT=0` and tenant B's `NOT_FOUND` differ?
16. Why is letting admin U1 mutate a Caffeine cached object to mask fields for U2 unsafe?
17. Does Redis Cluster hash tag `{tenant-A}` provide tenant ACLs?
18. What risk does losing a Redis Pub/Sub revoke event create, and what fix is needed?
19. What flaw does a global GraphQL DataLoader cache keyed by `orderId` have?
20. At how many points must object-storage report exports check permissions?
21. Which metrics detect cache scope mismatches without logging PII?
22. Which integration tests must warm the cache with U1 before invoking U2/U3/V1?
23. When personal data erasure is required, does denying the API alone satisfy retention policies?
24. Does a 99.5% cache hit rate prove zero data leaks?
25. Design a runbook when tenant B is found to have received tenant A's order.

### Guided Solution

- **Identity:** cache keys cover tenant + proper audience/visibility + resource + representation version; never trust unauthorized tenant inputs.
- **Authorization:** always run before cache lookup and before `304`; permissions must remain valid after revocation.
- **Payload:** immutable DTOs, never mutate Caffeine cached objects per principal; cached values carry scope metadata to catch mismatches.
- **Origin:** tested tenant predicates or RLS, never mistaking RLS for hit-path protection.
- **Multi-tier:** identical canonical key logic across Caffeine L1 and Redis L2.
- **HTTP:** `private`/`no-store` appropriate for personal data; shared CDNs must never reuse personalized responses without strict partitioning.
- **Async/reactive:** context must be propagated/read per lifecycle; background jobs verify scope per policy.
- **Revocation:** authorization source/generation/invalidation meets SLO, not merely entity TTL.
- **Failures:** permission cache timeouts never default to ALLOW; bounded fallback or fail-closed.
- **Operations:** warm-hit tests U1→U2/U3/V1, concurrency, proxies, DataLoader, 304, Redis failover, and data deletion.

### Acceptance Checklist

- [ ] Tenant ID is verified from authenticated principal/membership.
- [ ] User/resource/field permissions are checked on every request.
- [ ] Cache keys carry complete tenant, visibility, resource, and representation dimensions.
- [ ] Key canonicalization is collision-free and exposes no PII.
- [ ] Caffeine L1, Redis L2, and ORM/query caches use proper scopes.
- [ ] Cached values contain schema/tenant/audience metadata and are immutable.
- [ ] Cached objects are never mutated to construct per-user responses.
- [ ] Tenant-wide data is clearly distinguished from personalized data.
- [ ] Spring `@Cacheable` hits never bypass authorization.
- [ ] Method security/proxy ordering or facades are tested against real proxies.
- [ ] GraphQL DataLoader/request memoization stays within scope.
- [ ] WebFlux Reactor Context and async executors never leak tenants.
- [ ] Permission revocation is not delayed past SLO by caches.
- [ ] Permission cache failures never default to ALLOW.
- [ ] HTTP/CDNs never shared-cache private responses against policy.
- [ ] `ETag`/`304` never bypasses authorization.
- [ ] Negative 404 caches never mix principals.
- [ ] Origin DB queries enforce valid tenant predicates/RLS.
- [ ] Redis ACL/network/TLS/secret handling are controlled.
- [ ] Cache values/keys/logs/metrics contain no unnecessary secrets.
- [ ] Report exports/object storage enforce permissions and retention.
- [ ] Erased/revoked data undergoes policy-compliant data lifecycle purging.
- [ ] Warm-cache tests exist: allowed actor → denied actor.
- [ ] Concurrency tests exist with colliding order IDs across multiple tenants.
- [ ] Incident runbook, scope-mismatch metrics, and revocation-lag tracking are in place.

## Conclusion

**Preventing cross-user and cross-tenant reads is an end-to-end security requirement, not merely adding `tenantId` to a Redis key.** A valid cache hit must match **tenant, resource, effective visibility/role, representation, schema, version, and freshness**, while the reader **remains authorized at request time**. Under-scoped keys leak data across tenants; overly broad role caching leaks sensitive fields; per-user keys without revocation checks still serve users who lost access.

In **DATA_CACHING**, Caffeine, Redis, Spring Cache, ORMs, GraphQL DataLoader, and HTTP/CDNs must all honor the same **authorization boundary**. Derive scopes from authenticated sources, use canonical keys, immutable DTOs, origin tenant predicates/RLS, separate permission freshness, post-revocation invalidation/generations, and fail-closed handling when permissions cannot be verified. Validate with **warm-hit cross-tenant/cross-user tests, concurrency tests, reactive/async context tests, and 304/CDN tests**, and monitor scope mismatches and revocation lag. **Caching may accelerate authorized reads; it must never manufacture new read privileges simply because an entry exists.**

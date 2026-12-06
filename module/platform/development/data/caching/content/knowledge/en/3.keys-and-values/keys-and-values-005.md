# Partitioning Keys by Tenant and User

In **multi-tenant** applications serving multiple organizational customers, the same user ID, resource ID, or configuration name can appear across multiple **tenants**. If a cache uses only `userId` or `resourceId` as the key, two tenants can point to the same cache entry. The consequence is not merely wrong results: one tenant can receive data belonging to another tenant, causing **cross-tenant data leakage**.

This lesson belongs to the **Keys and Values** chapter of the **DATA_CACHING** module. Its goal is to design cache keys that accurately reflect **data scope**, determine when `tenantId`, `userId`, and other dimensions are needed, and place keys inside a proper **authentication – authorization – retrieval – invalidation** flow. This is the foundation for reducing latency and origin load with Caffeine, Redis, and Spring Cache while maintaining control over correctness, freshness, and capacity.

## 1. Why Can Missing `tenantId` Cause Data Leakage?

Suppose a SaaS system manages user profiles for two companies:

| Tenant | User ID Within Tenant | Profile Value |
| --- | --- | --- |
| `tenant-A` | `user-42` | An's profile at Company A |
| `tenant-B` | `user-42` | Bình's profile at Company B |

An incorrect key construction:

```text
key = "user:" + userId

tenant-A / user-42 -> user:user-42
tenant-B / user-42 -> user:user-42    # KEY COLLISION
```

If the application loads profile A into Redis first, a request for B can hit the cache (**cache hit**) and receive profile A. The bug may appear only after the cache is warmed, so direct database tests miss it.

Minimal key scoped by tenant and user:

```text
tenant-A / user-42 -> userProfile:v1:t:tenant-A:u:user-42
tenant-B / user-42 -> userProfile:v1:t:tenant-B:u:user-42
```

**Invariant to maintain:** two results that can differ by tenant **must not share a cache key**. Likewise, two results that differ by user within the same tenant must not share a key.

> Including `tenantId` in the key prevents **namespace collisions** when implemented properly. It **does not grant access permission by itself**. A user in tenant A must still not be allowed to request tenant B's key without authorization; the system must verify permissions before reading from the cache, even when data is already present.

## 2. Distinguishing Tenant, Subject Owner, and Accessing Viewer

In a multi-tenant application, separate three identities:

- **`tenantId`:** the organizational unit that contains or owns the data. One person can belong to multiple tenants.
- **`subjectUserId` / `ownerUserId`:** the user whom the **record describes** or belongs to.
- **`viewerUserId` / `actorId`:** the user sending the read request. An administrator may view another member's profile if authorized.

For example, administrator `admin-9` reads `user-42`'s profile in `tenant-A`. If the cached value is a **pure profile** identical for all authorized viewers, a key `tenant-A + user-42` may suffice; authorization still runs per request. However, if the response contains fields like `canEdit`, `isFollowing`, `visiblePrivateFields`, or viewer-personalized data, that value **also depends on `viewerUserId` and current permissions**.

| Value to Cache | Reasonable Key Scope | Condition |
| --- | --- | --- |
| Shared public config identical across all tenants | `global + configName + version` | Only when genuinely independent of tenant, user, or permissions |
| Tenant-specific configuration | `tenantId + configName + version` | Everyone authorized within the tenant reads the exact same value |
| Base user profile within a tenant | `tenantId + subjectUserId + representationVersion` | Always verify viewer permissions before returning the profile |
| Per-user preferences | `tenantId + subjectUserId + settingName` | Value scoped to a tenant and one specific user |
| Viewer-personalized response | `tenantId + subjectUserId + viewerUserId + variant dimensions` | Must have a refresh strategy when permissions, relationships, or preferences change |
| Filtered lists | `tenantId + filter + sort + page + locale + ...` | Canonicalized representation of all result-changing params; authorization remains independent |

**Not every result needs `viewerUserId`.** Multiplying keys by viewer count increases memory usage and invalidation complexity. For sensitive data, it is usually better to cache **viewer-independent data** and then check permissions and build personalized display fields after reading. Cache full personalized responses only when measured benefits justify it and invalidation on permission changes is timely.

## 3. Defining Key Boundaries by Business Function

Before concatenating strings, answer these questions in order:

1. **What is the authoritative data source?** For instance, `users` in PostgreSQL has composite key `(tenant_id, user_id)`; source queries must filter by tenant rather than relying solely on caching.
2. **Along which dimensions does the result vary?** Tenant, owner, viewer, permissions, language, filters, time boundary, or schema version?
3. **Who may share the result?** All users, everyone in a tenant, or only the accessing user?
4. **When the source changes, which keys must expire?** A single profile, all lists containing that user, or all results under a policy version?
5. **When a tenant is deleted or offboarded, how is cached data purged?** TTL, index-based deletion, namespaces, or dedicated cache regions must satisfy retention policies.

Key scope reflects **meaningful inputs that produce the result**. There is no single `tenantId:userId` template that fits all data types: an endpoint returning a tenant's invoice list also depends on page, filters, data permissions, and query parameters.

## 4. Designing a Consistent Key Structure

A readable template for logical keys:

```text
<app>:<environment>:<resource>:<schemaVersion>:t:<tenantId>:u:<userId>[:<dimension>:<value>...]
```

Examples (with already validated and canonicalized IDs):

```text
billing:prod:userProfile:v3:t:0ab1...:u:94f2...:lang:vi-VN
billing:prod:userSettings:v2:t:0ab1...:u:94f2...
billing:prod:tenantPolicy:v5:t:0ab1...
billing:prod:publicCountries:v2:lang:vi-VN
```

### Role of Each Component

| Component | Purpose | Notes |
| --- | --- | --- |
| `app` / `resource` | Separate service and value type | Avoid reusing `user:42` for profile, permissions, and preferences |
| `environment` | Prevent test environment keys from mixing into production | Also isolate infrastructure/credentials across environments when possible |
| `schemaVersion` | Avoid misreading data serialized under an old structure | Plan version transitions and cleanup of old keys |
| `tenantId` | Isolate results across tenants | Derived from authenticated & authorized context; use stable IDs |
| `userId` | Isolate data by involved user | Distinguish **subject** and **viewer** if the result depends on both |
| `lang`, `filter`, `page`... | Distinguish result variants | Canonicalize formats and include only dimensions that affect the value |

**Do not put secrets in keys.** Redis keys can surface in logs, traces, admin tools, snapshots, or error messages. Avoid emails, phone numbers, access tokens, session secrets, or sensitive identifiers. Prefer opaque internal IDs without business meaning and restrict cache system access.

### String Concatenation Collisions and Arbitrary Input

Unseparated concatenation can collide:

```text
tenant="ab", user="c"  -> "abc"
tenant="a",  user="bc" -> "abc"
```

Even colon-delimited concatenation is ambiguous if IDs can contain `:` or control characters. Reliable options include **canonical UUIDs**, character-restricted internal codes, **length-prefixed values**, or Base64url-encoded components with consistent rules. Never improvise a `replace(":", "_")` helper, as distinct inputs can map to the same output.

If large query filters must be hashed, **canonicalize the input data before hashing** (field order, types, date/time formats, whitespace) and choose a hash function suited to your collision risk; hashing does not replace tenant and permission checks. Never generate a new key for the same query merely because JSON serialized fields in a different order.

## 5. Key Generation Example in Java and Spring Cache

Assume tenant IDs and user IDs are internal UUIDs. The function below builds a key only from three validated values; supported languages are bounded to avoid unbounded keys from arbitrary headers:

```java
package com.example.cache;

import java.util.Set;
import java.util.UUID;

public final class CacheKeys {
    private static final Set<String> SUPPORTED_LANGUAGES =
            Set.of("vi-VN", "en-US");

    private CacheKeys() {}

    public static String userProfile(UUID tenantId, UUID subjectUserId,
                                     String languageTag) {
        if (tenantId == null || subjectUserId == null) {
            throw new IllegalArgumentException("tenant/user must be set");
        }
        if (!SUPPORTED_LANGUAGES.contains(languageTag)) {
            throw new IllegalArgumentException("Unsupported language");
        }
        return "profile:v3:t:" + tenantId + ":u:" + subjectUserId
                + ":lang:" + languageTag;
    }
}
```

This logical key must be used **identically everywhere**: reads, writes, updates, invalidations, and error diagnostics. If one branch puts `tenantId` first while another omits `tenantId`, the system produces two incompatible key sets and breaks invalidation correctness.

### Proper Flow: Authorize First, Read Cache Second

```mermaid
flowchart TD
    A[Receive request and authenticated identity] --> B{Is actor authorized for tenant and subject?}
    B -->|No| F[Deny per authorization policy]
    B -->|Yes| C[Build key by tenant, subject, and variants]
    C --> D{Cache hit?}
    D -->|Yes| E[Return authorized data]
    D -->|No| G[Read source filtered by tenantId and userId]
    G --> H[Write cache under chosen key]
    H --> E
```

Example illustrating two separated layers: the **application layer** checks permissions; the **cache-reading layer** is called only after validation. Specific Redis/Caffeine configuration is omitted to focus on responsibility boundaries.

```java
// Caller layer: invoked for both cache hits and cache misses.
@Service
public class ProfileService {
    private final AccessPolicy accessPolicy;
    private final CachedProfileReader cachedReader;

    public ProfileDto getProfile(Actor actor, UUID tenantId,
                                 UUID subjectUserId, String languageTag) {
        accessPolicy.requireCanReadProfile(actor, tenantId, subjectUserId);
        return cachedReader.read(tenantId, subjectUserId, languageTag);
    }
}

// Separate bean so Spring Cache proxy intercepts the call.
@Service
public class CachedProfileReader {
    private final ProfileRepository repository;

    @Cacheable(cacheNames = "profileV3",
        key = "T(com.example.cache.CacheKeys).userProfile(#p0, #p1, #p2)",
        unless = "#result == null")
    public ProfileDto read(UUID tenantId, UUID subjectUserId, String languageTag) {
        return repository.findByTenantIdAndUserId(tenantId, subjectUserId)
                .map(profile -> toDto(profile, languageTag))
                .orElse(null);
    }
}
```

The Java snippet above is **structural illustration**, not a standalone compilable project: dependencies, constructors, `Actor`, `ProfileDto`, `ProfileRepository`, and error handling must be wired per project. `#p0`, `#p1`, `#p2` are positional method parameters so the example does not depend on parameter names in bytecode. `toDto` should build only **viewer-independent** fields; viewer-dependent data must be separated or given matching key dimensions.

**Why authorize outside `CachedProfileReader`?** A `@Cacheable`-wrapped method can return a cache hit without executing the method body. Never place all authorization logic solely inside the `@Cacheable` method body and expect it to run on every request. Under complex AOP configurations, do not rely on annotation ordering to infer safety; ensure every call path, including internal and direct calls to the reader, passes through a designed and tested authorization boundary.

Furthermore, the **repository must still filter by `tenantId`**. A correct cache key does not compensate for a flawed SQL query. If `findById(userId)` accidentally fetches a record from another tenant, the application stores **wrong data under a seemingly valid key**.

### Using Redis with Spring Cache

In the example, `profileV3` is the cache name; Spring's `RedisCacheManager` typically prepends the cache name and separator to the physical Redis key (depending on serializer/prefix settings). Thus, a logical key `profile:v3:t:...` may become `profileV3::profile:v3:t:...`. Inspect the actual configuration rather than assuming documentation examples match raw Redis key bytes.

In **Caffeine** running inside each instance, the same key does not synchronize values or invalidations across instances. In **shared Redis**, multiple instances read the same key, so omitting `tenantId` has wider blast radius. Both choices require identical key-generation rules and permission checks.

## 6. Special Case: One User Belonging to Multiple Tenants

Suppose global user `person-7` belongs to two organizations:

```text
tenant-A / person-7 -> accountant role, language vi-VN
tenant-B / person-7 -> viewer role, language en-US
```

Using key `profile:person-7` can return the wrong preferences, membership status, or organizational role. **A globally unique user ID does not make `tenantId` redundant** when the value contains per-tenant data.

Separate data categories if the business domain allows:

```text
globalIdentity:v1:user:person-7                # Global attributes managed by identity service
tenantMembership:v2:t:tenant-A:u:person-7       # Membership in A
tenantMembership:v2:t:tenant-B:u:person-7       # Membership in B
tenantPreferences:v1:t:tenant-A:u:person-7      # Preferences in A
tenantPreferences:v1:t:tenant-B:u:person-7      # Preferences in B
```

Never cache recently revoked authorization states for long periods and treat them as proof of permission. You may cache membership data for display, yet **security decisions** require verification fresh enough for the business's revocation window. Depending on your authorization model, use policy versions, short-lived tokens, revocation lists, or checks against the authoritative service.

## 7. Tenant Context Must Be Verified and Propagated End-to-End

Applications often receive tenant from route `/tenants/{tenantId}`, subdomain, or header `X-Tenant-Id`. These values represent only **the tenant the caller requests**, not proof of authorized access. The safe flow is:

1. Authenticate the caller using an appropriate mechanism.
2. Identify the requested tenant and verify the actor belongs to it or holds explicit delegated access.
3. Verify access permissions to the **specific resource** (`subjectUserId`, role, policy, field-level permissions).
4. Pass the verified `tenantId` to both key generation and source queries.
5. Return data only after authorization succeeds, even on cache hits.

If using `ThreadLocal` to hold tenant context in Java, ensure **cleanup after the request** and proper context propagation across async tasks. In reactive pipelines, schedulers, or workers, context does not automatically follow every thread; use framework-appropriate context propagation. **Dropping or leaking tenant context across requests can produce wrong keys even when the key builder itself is bug-free.**

Avoid silently replacing a missing `tenantId` with `default` in a shared cache. When mandatory tenant context is absent, return an explicit error rather than collapsing multiple tenants into a default namespace.

## 8. Invalidating the Right Tenant, Right User, and Right Variants

Suppose `tenant-A/user-42` updates their display name. The application has two language versions and a member-list cache:

```text
profile:v3:t:tenant-A:u:user-42:lang:vi-VN
profile:v3:t:tenant-A:u:user-42:lang:en-US
members:v2:t:tenant-A:page:1:sort:name

profile:v3:t:tenant-B:u:user-42:lang:vi-VN  # tenant B, must stay independent
```

Deleting only `lang:vi-VN` leaves `en-US` stale. Deleting by a pattern without tenant scope can mistakenly wipe B's cache or overload the entire system. A name change can also make cached lists out of order or stale in content.

### Event-Driven Invalidation Design

```text
Event: UserProfileChanged
  tenantId = tenant-A
  subjectUserId = user-42
  version = 18

Consumer:
  - identify profile variants of tenant-A/user-42
  - delete or refresh them with version control rules
  - invalidate dependent lists within tenant-A
  - do not touch tenant-B/user-42
```

Notifications should be emitted **after the source transaction commits**; if missed events are unacceptable, consider a transactional outbox or equivalent. Consumers must tolerate duplicate and out-of-order events, and avoid reloading stale versions from a lagging read replica.

In Spring Cache, `@CacheEvict(cacheNames="profileV3", key=...)` evicts a single variant if the key matches the read path identically. However, `@CacheEvict(allEntries=true)` on a shared cache wipes **all tenants and users** in that region; use it only when intentionally cooling the entire region and the origin can handle the load. Business update methods must mind commit timing and not rely solely on eviction having been invoked.

**Do not run `KEYS prefix*` routinely on production Redis** to locate all keys for a tenant: `KEYS` can block on large keyspaces. Paginated `SCAN` is less blocking yet still has overhead and cannot replace key indexes, versioned namespaces, or dependency maps. When deleting a tenant, consider dedicated cache regions, per-tenant key-index sets, versioned keys, or rate-limited observable cleanup jobs.

## 9. TTL, Eviction, and Capacity in Multi-Tenant Systems

Partitioning keys keeps data accurate, but entry counts can grow quickly. Illustrative estimate:

```text
100 tenants × 5,000 users/tenant × 3 variants/user = 1,500,000 entries
Average value 2 KiB/entry -> ~2.86 GiB raw data
```

These numbers **exclude memory for keys, metadata, Redis/Caffeine structures, allocator overhead, and replication**. If one tenant creates an unusually large number of variants, it can consume most of the memory and evict other tenants' data (**noisy neighbor**).

Measures to consider:

- **Bound cardinality:** cache only actively used variants, canonicalize locales, sort/filters, and bound page sizes; do not cache unbounded query-string combinations.
- **TTL by data category:** slowly changing profiles may differ from permission configs needing fast revocation. Long TTLs do not compensate for missing invalidation; short TTLs do not guarantee safety for sensitive actions.
- **Capacity/weight limits:** Caffeine supports local limits via `maximumSize` or `maximumWeight`; Redis applies memory limits and eviction policies per config. Test actual eviction behavior.
- **Fairness across tenants:** evaluate quotas, rate limits, key partitioning, or dedicated cache clusters/regions for tenants with strict isolation requirements and heavy usage.
- **Cold-start / cache-stampede control:** when many keys expire together or a large tenant undergoes bulk invalidation, use concurrency limits, coalescing/single-flight, TTL jitter, and fallback paths that protect origin load.

Redis Cluster provides **hash tags** `{...}` to pin keys to the same slot. Putting every key of a large tenant inside one hash tag can create a single-slot/node hotspot. Colocate slots only when multi-key operations strictly require it and load distribution has been evaluated; **separating tenants in key names does not require grouping a tenant into one slot**.

## 10. Specific Pitfalls of Negative Caching and Authorization Data

Caching "not found" results reduces repeated lookups yet easily gets scoping wrong:

```text
Wrong: missingUser:user-42
Right: missingUser:v1:t:tenant-A:u:user-42
```

A resource absent in tenant A may exist in tenant B. If a negative key lacks tenant scope, A's `not found` can hide a valid record in B. When new data is created, invalidate related negative keys; negative TTLs usually need to be short and tuned to creation frequency.

**Do not cache `403 Forbidden` as if it were a shared `404 Not Found`**, and do not turn one actor's denied access into a global truth for other tenants or users. Distinguish:

```text
404: resource does not exist within the authoritative lookup scope
403: current actor is not permitted to access this resource
```

Depending on security policy, the API may intentionally conceal whether a resource exists, yet the authorization and cache layers must still preserve accurate internal semantics. Permissions can change often; if caching an access decision, the key must include the **complete decision context** and invalidate promptly when policies/relationships change per security requirements. For many systems, checking permissions against a trusted source on every critical operation is simpler and safer.

## 11. Verification with a Scenario Matrix

Before considering a key strategy complete, verify at least these scenarios:

| Scenario | Expected Outcome |
| --- | --- |
| Tenant A and B share `userId` | Two distinct keys; reading B never returns A's record even when A's cache is warm |
| Same person in two tenants with different roles | Responses, settings, and permissions never cross between tenants |
| Two actors in the same tenant view the same profile | Share neutral data if allowed; personalized data stays properly separated |
| Unauthorized actor when key already exists | Still denied; cache hit never bypasses authorization |
| Cache-miss read | Source query enforces `tenantId`; never writes another tenant's data |
| Reads with `vi-VN` and `en-US` | Two distinct variants when content differs; unsupported locales cannot spawn arbitrary keys |
| Update profile in tenant A | A's variants and dependent lists refresh; B's cache is untouched |
| Create user after a `not found` | Negative cache is invalidated or expires within committed window |
| Change/revoke permissions while cache is warm | Does not keep exposing content just because an old entry is alive |
| Tenant context lost in async task | Fails/denies operation, never falls back to a default tenant |
| One tenant generates very high load | Memory limits and origin throttling protect remaining tenants per operational targets |

When measuring effectiveness, monitor **hit/miss rate, p95/p99 latency, cache memory, evictions, origin load, invalidation errors, and staleness**. Do not use `tenantId` or `userId` across millions of entities as standalone Prometheus labels due to high cardinality; aggregate by tenant tier or service plan, and use controlled logs/tracing to investigate specific tenants. Logs must redact sensitive data and enforce access controls.

## 12. Workflow for a New Endpoint

Suppose you need to cache `GET /tenants/{tenantId}/users/{userId}/preferences?lang=vi-VN`:

1. **Identify value nature:** user preferences within a tenant, possibly varying by `lang`.
2. **Identify authoritative source:** repository/query fetches by **both `tenantId` and `userId`**.
3. **Check actor:** authenticate and verify permission to read the resource inside the requested tenant.
4. **Canonicalize variant dimensions:** validate UUIDs, canonicalize locale, and select schema version.
5. **Build key:** e.g., `preferences:v2:t:<tenantId>:u:<userId>:lang:vi-VN` with safe identifiers.
6. **Choose TTL and failure policy:** staleness tolerance must fit preference impact; decide whether Redis errors read from source or fail.
7. **Map invalidations:** changing a preference must invalidate all affected representations in the exact tenant and user.
8. **Measure and test adversarial cases:** test tenant collisions, cache hits under denied permissions, DB misses, multi-language, cold cache, and concurrent load.

The key takeaway is that **cache keys must accurately describe the scope of the stored value**, while **authorization and source queries must actually enforce that scope**. When all three layers are designed together, tenant- and user-scoped caching reduces latency and database load while preventing cross-customer leaks, supporting controlled TTL/invalidation, and scaling cleanly with Caffeine, Redis, or Spring Cache.

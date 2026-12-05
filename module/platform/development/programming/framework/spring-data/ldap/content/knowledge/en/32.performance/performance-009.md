# Caching Lookups with Freshness and Authorization Trade-offs

Repeated LDAP lookups for the same information can generate excessive round trips, increase directory server load, and make an application heavily dependent on network latency. Caching helps cut search counts, yet directory data changes across account lifecycles, group memberships, read permissions, and replication between servers. A fast cached result can already be stale; worse, a cache key missing tenant or authorization scope can leak one user's data to another.

In the **Spring Data LDAP** module, caching must be designed alongside DNs, base DNs, search scopes, filters, schemas, ACLs, and CRUD flows. This lesson belongs to the **Performance** chapter and focuses on **"Caching Lookups with Freshness and Authorization Trade-offs"**. It guides you through selecting cache-appropriate data, building scope-trusted cache keys, configuring TTLs, handling post-write invalidation, coordinating across multiple instances, and testing freshness/security.

> **Principle:** a cache is a temporary copy of directory data. It never replaces LDAP ACLs, authentication, authorization, or live account-status checks when required. Before returning cached data, the application must still verify that the caller is authorized to read that data under current policy.

## 1. Why Cache LDAP Lookups?

An application may look up the same user multiple times in a single session:

- Fetching a display name after login.
- Displaying employee info across multiple screens.
- Reading group memberships to build navigation menus.
- Resolving a DN from a UID or email.
- Reading department info for business logic.
- Loading attributes for an aggregated API.

If every call hits LDAP, the application issues many identical search requests. Cache-aside reduces request counts and latency when data is read frequently and changes infrequently.

Example:

```text
Request A ── search uid=u1001 ──► LDAP
             receives PersonSummary
                    │
                    ▼
                 Cache
                    ▲
                    │ hit
Request B ──────────┘
                    │
                    ▼
             returns PersonSummary
             without LDAP search
```

Typical benefits:

- Eliminates repeated searches.
- Reduces load on the LDAP server and connection pool.
- Lowers latency for common read requests.
- Helps the application absorb brief directory latency spikes.
- Can reduce costs for frequently read group or metadata lookups.

However, caching only helps when you can clearly define **what data is cached, who may read it, how long staleness is acceptable, and how entries are evicted when data changes**.

## 2. Distinguish Connection Pools from Result Caches

These two mechanisms solve different problems:

| Mechanism | What It Reuses | Does It Skip LDAP Searches? |
|---|---|---|
| LDAP connection pool | Open connections/contexts to cut connection setup cost | No |
| Result cache | Previously received search/lookup results | Yes, on cache hit |
| HTTP response cache | Generated API responses | Potentially, at the HTTP layer |
| ORM/entity cache | Entities or state managed by a persistence framework | Depends on ORM/store |

A connection pool is not a data cache. Reusing an LDAP connection still sends a search operation to fetch fresh entries. Conversely, a result cache returns data without issuing an LDAP operation for that request.

Never claim that raising connection pool size caches lookups. Likewise, never use a result cache to hide connection leaks or pool exhaustion.

## 3. Which Data Types Are Suitable for Caching?

Not all LDAP results should be cached alike:

| Data | Cache Suitability | Notes |
|---|---|---|
| Display name, employee code | Usually suitable | Pick TTL matching freshness needs |
| Infrequently changing department info | Potentially suitable | Evict after provisioning/updates |
| UID-to-DN resolution | Potentially suitable | Evict on rename/move/delete |
| Infrequently changing schema metadata | Potentially suitable | Version by schema/deployment |
| Group membership | Requires caution | Acceptable for UI display; do not treat cached copy as authorization authority |
| Account enabled/locked/expired | Avoid caching for login decisions | Bind/server policy must be checked live |
| Authorization decisions | Only with clear policy versioning/revocation strategy | Otherwise recently revoked privileges remain usable |
| Passwords, bind credentials | Never cache | Never store secrets in a result cache |
| Raw LDAP contexts/connections | Never cache as app data | Manage via connection pool/lifecycle |

Caching profile attributes can be a solid choice. Caching authentication outcomes or security state usually introduces more risk than benefit.

## 4. Choose Caching Based on Freshness Requirements

Before setting a TTL, answer:

1. How frequently does the data change?
2. After an admin updates an entry, how soon must users see the change?
3. Are there operations needing fresh reads immediately after a write?
4. Does the data affect login, permissions, or security decisions?
5. If a directory replica lags, how much longer can caching extend staleness?
6. Is the cache multi-instance or single-process?

Example policy:

| Data Type | Illustrative TTL | Refresh Approach |
|---|---:|---|
| Display name | 1–5 minutes | TTL + evict after update |
| UID → DN resolution | 15–60 seconds | Evict after rename/move |
| Group membership for UI | 10–30 seconds | Evict when membership changes |
| Account status for login | Do not use result cache for bind decisions | Verify against directory |
| Data requiring read-after-write | Bypass cache or evict then read source | After successful mutation |

These numbers are starting points for benchmarking. Actual TTLs must reflect business rules, invalidation capability, server load, and data sensitivity.

**Long TTLs reduce LDAP reads but widen the stale-data window. Short TTLs shrink staleness at the cost of higher load and more cache misses.**

## 5. Cache-Aside Architecture for Spring Data LDAP

Cache-aside is a standard pattern:

1. The application receives a lookup request.
2. Resolves the caller and permitted directory scope.
3. Builds a cache key from the scope and normalized criteria.
4. Queries the cache.
5. On hit, checks current authorization and returns data.
6. On miss, executes the LDAP search within the allowed base/scope.
7. Maps results to an appropriate DTO and caches if eligible.
8. After a write, evicts affected keys or publishes an invalidation event.

```text
HTTP request
    │
    ▼
Resolve authenticated principal
    │
    ▼
Resolve trusted directory scope
    │
    ▼
Authorize lookup
    │
    ▼
Build complete cache key
    │
    ▼
Cache lookup
    ├── HIT ──► Re-check resource authorization ──► Return
    │
    └── MISS
          │
          ▼
      LDAP search
          │
          ▼
      Map DTO
          │
          ▼
      Cache eligible result
          │
          ▼
        Return

LDAP write ──► successful mutation ──► evict/update cache
```

Never let cache lookup run before the application resolves tenant/scope and read rights. If a cache is keyed by UID alone, two tenants with the same UID can collide on the same cached entry.

## 6. Cache Keys Must Represent the Full Query Scope

An incomplete cache key can return wrong data. For a UID lookup, the key typically needs:

- Logical directory/partition being queried.
- Authenticated tenant or scope ID.
- Scope/policy version or authorization version.
- UID normalized per application rules.
- Projection/schema version if different screens cache different attribute subsets.
- Caller/role fingerprint if read permissions genuinely vary per caller.

Example key:

```java
public record PersonLookupKey(
        String directoryAlias,
        String scopeId,
        long authorizationVersion,
        String normalizedUid,
        String projectionVersion
) {}
```

A Java record implements field-based `equals`/`hashCode`, making it suitable as a Spring Cache key. `directoryAlias`, `scopeId`, and `authorizationVersion` must come from a trusted security context or scope resolver, never verbatim from the HTTP request.

You do not necessarily need the username in the key if all callers within a scope share identical profile read rights and authorization runs on every request. When visibility differs by user/role, include the corresponding security dimension in the key or avoid sharing a single cache for permission-filtered outputs.

### Avoid Arbitrary String Key Concatenation

Avoid doing this:

```java
String key = tenantId + ":" + uid;
```

If fields contain the delimiter, logical collisions can occur, and versioning/scoping becomes brittle. Use a record key or a structured `KeyGenerator`.

## 7. Authorization Must Run on Every Cache Hit

A cache does not re-evaluate LDAP ACLs on its own. This matters especially when the application binds with **a shared service account**:

- The LDAP server evaluates ACLs against the service account.
- The service account can often read more entries than an end user.
- The cache holds results fetched with the service account's broader privileges.
- Returning cached values directly can expose data an end user is not allowed to see.

Therefore, enforce application-layer authorization both before and after cache lookup:

1. Identify the authenticated principal.
2. Resolve tenant/base DN from the principal.
3. Verify the caller may perform this type of lookup.
4. Read from the cache or LDAP.
5. Verify the caller may read the specific entry/fields.
6. Return only the permitted projection.

When LDAP ACLs differ per user bind, shared caching is even riskier. Never use a cache hit to substitute for an operation meant to execute under the user's own identity. In such cases, either include the full authorization identity in the key while still checking live rights, or skip caching altogether.

**Never cache authorization decisions longer than the system's guaranteed revocation window.** If permissions must be cached, include a policy version/epoch incremented whenever roles, groups, or ACLs change, backed by reliable invalidation.

## 8. Configuring Spring Cache with Caffeine

Spring Cache provides abstractions like `@Cacheable`, `@CacheEvict`, and `CacheManager`. TTL and eviction policies depend on the cache provider. With Caffeine, you can configure maximum size and expire-after-write:

```java
import java.time.Duration;
import java.util.List;

import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCache;
import org.springframework.cache.support.SimpleCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.cache.annotation.EnableCaching;

@Configuration
@EnableCaching
public class DirectoryCacheConfiguration {

    @Bean
    CacheManager cacheManager() {
        CaffeineCache peopleByUid = new CaffeineCache(
                "ldapPersonByUid",
                Caffeine.newBuilder()
                        .maximumSize(20_000)
                        .expireAfterWrite(Duration.ofSeconds(30))
                        .recordStats()
                        .build());

        CaffeineCache groupMembership = new CaffeineCache(
                "ldapGroupMembership",
                Caffeine.newBuilder()
                        .maximumSize(5_000)
                        .expireAfterWrite(Duration.ofSeconds(15))
                        .recordStats()
                        .build());

        SimpleCacheManager manager = new SimpleCacheManager();
        manager.setCaches(List.of(peopleByUid, groupMembership));
        return manager;
    }
}
```

Include Caffeine and Spring Cache dependencies in the application. In Spring Boot, use the appropriate cache starter and configure the provider for your project version.

In this example:

- `maximumSize` bounds the number of cached entries.
- `expireAfterWrite` sets maximum age since cache write.
- `recordStats` enables Caffeine hit/miss/eviction metrics.
- The two caches use different TTLs because profile data and group memberships have different freshness sensitivity.

This is a local in-JVM cache. Across multiple instances, each instance maintains its own cache; Caffeine configuration does not synchronize invalidations across nodes.

## 9. Caching Lookups with `@Cacheable`

Example service reading a profile by UID within a resolved scope:

```java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.cache.annotation.Cacheable;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.stereotype.Component;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public record PersonSummary(
        String uid,
        String commonName,
        String email) {}

@Component
public class CachedDirectoryPersonReader {

    private final LdapTemplate ldapTemplate;
    private final DirectoryScopeResolver scopeResolver;

    public CachedDirectoryPersonReader(
            LdapTemplate ldapTemplate,
            DirectoryScopeResolver scopeResolver) {
        this.ldapTemplate = ldapTemplate;
        this.scopeResolver = scopeResolver;
    }

    @Cacheable(
            cacheNames = "ldapPersonByUid",
            key = "#p0",
            unless = "#result == null")
    public PersonSummary find(PersonLookupKey key) {
        DirectoryScope scope =
                scopeResolver.resolve(key.scopeId());

        if (!scope.directoryAlias().equals(key.directoryAlias())
                || scope.authorizationVersion()
                        != key.authorizationVersion()) {
            throw new IllegalStateException(
                    "Directory scope version changed");
        }

        LdapQuery request = query()
                .base(scope.baseDn())
                .searchScope(scope.searchScope())
                .countLimit(2)
                .attributes("uid", "cn", "mail")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(key.normalizedUid());

        List<PersonSummary> matches =
                ldapTemplate.search(request, attrs ->
                        new PersonSummary(
                                read(attrs, "uid"),
                                read(attrs, "cn"),
                                read(attrs, "mail")));

        if (matches.size() > 1) {
            throw new IllegalStateException(
                    "UID is not unique in the selected scope");
        }

        return matches.isEmpty() ? null : matches.get(0);
    }

    private static String read(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        return attribute == null || attribute.size() == 0
                ? null
                : String.valueOf(attribute.get());
    }
}
```

`unless = "#result == null"` prevents storing `null` results in this cache, meaning not-found lookups will query LDAP again next time. If you want negative caching, design it separately with a short TTL and consider enumeration/race issues when users are newly created.

Note on Spring proxies: the cached method must be invoked through the Spring bean proxy. Calling `find()` from another method inside the same instance (self-invocation) bypasses the cache interceptor under default proxy configuration.

## 10. Resolve Scope and Permissions Before Calling the Cached Reader

The cached reader above only accepts a key. A facade/service should build the key from the authenticated principal and enforce authorization on every request:

```java
import java.security.Principal;
import org.springframework.stereotype.Service;

@Service
public class DirectoryPeopleLookup {

    private final DirectoryScopeResolver scopeResolver;
    private final DirectoryAuthorization authorization;
    private final CachedDirectoryPersonReader cachedReader;

    public DirectoryPeopleLookup(
            DirectoryScopeResolver scopeResolver,
            DirectoryAuthorization authorization,
            CachedDirectoryPersonReader cachedReader) {
        this.scopeResolver = scopeResolver;
        this.authorization = authorization;
        this.cachedReader = cachedReader;
    }

    public PersonSummary findByUid(
            Principal principal,
            String rawUid) {

        DirectoryScope scope =
                scopeResolver.requireReadScope(principal);

        authorization.requireCanSearchPeople(principal, scope);

        String uid = normalizeUid(rawUid);
        PersonLookupKey key = new PersonLookupKey(
                scope.directoryAlias(),
                scope.id(),
                scope.authorizationVersion(),
                uid,
                "person-summary-v1");

        PersonSummary person = cachedReader.find(key);

        if (person != null) {
            authorization.requireCanReadPerson(
                    principal, scope, person);
        }

        return person;
    }

    private static String normalizeUid(String rawUid) {
        if (rawUid == null || rawUid.isBlank()) {
            throw new IllegalArgumentException("UID is required");
        }
        String uid = rawUid.strip();
        if (uid.length() > 64) {
            throw new IllegalArgumentException("UID is too long");
        }
        return uid;
    }
}
```

`DirectoryScopeResolver` and `DirectoryAuthorization` are application components implemented to match your security model. The key points are:

- `scope` is resolved from `principal`, never from an arbitrary `tenantId` in the request.
- Authorization runs before a cache hit is returned.
- Resource-level authorization runs after obtaining the entry.
- `authorizationVersion` changes whenever relevant policies/scopes change.
- The cached reader searches only the base DN supplied by the trusted scope resolver.

Spring Cache skips the entire method body on a cache hit. Consequently, resolving current scope and checking permissions must never live solely inside the `@Cacheable` method; the facade must run them on every request prior to invoking the cached reader. Post-lookup resource-level checks must also execute for both cache hits and cache misses.

If field-level read permissions differ, DTO projections and cache keys must reflect them too; better yet, cache a minimal projection and filter fields per live authorization.

## 11. Caching Complex Search Results Is Harder Than ID Lookups

A dynamic search can depend on:

- Base DN.
- Search scope.
- LDAP filter.
- Sort keys.
- Page size and cookie.
- Attribute projection.
- Tenant and principal.
- Directory schema/version.

If a cache key omits any dimension, the cache can serve results for a different query. Conversely, putting raw filter strings in keys blows up cardinality and risks storing PII.

Recommendations:

- Prefer caching lookups keyed by stable identifiers like UID or DN.
- Cache search lists only when query shapes are bounded and repeat frequently.
- Normalize filters from validated AST/criteria rather than raw client strings.
- Include base/scope, tenant, sort, projection, and query version in the key.
- Never cache a page with its cookie as if the cookie were an independent query.
- Enforce tight maximum sizes and short TTLs on search caches.
- Never cache whole-directory browsing under a shared key.

For high-cardinality searches, the hit rate can be lower than the overhead of storing keys/results and invalidating them.

## 12. Negative Caching: Caching Not-Found Results

Negative caching stores a "not found" state briefly. It can curb repeated searches for nonexistent UIDs, yet requires care:

- A newly provisioned user may appear nonexistent until the negative TTL expires.
- Attackers sending random UIDs can bloat the cache.
- Cached negative responses can become a side-channel if public responses differ.
- Entry creation must evict any corresponding negative cache key.

If using negative caching:

1. Use a shorter TTL than positive caches.
2. Cap maximum size tightly.
3. Rate-limit lookup misses.
4. Return neutral public responses.
5. Evict the negative key immediately after successful entry creation.
6. Never cache timeouts, TLS errors, or directory-unavailable errors as "user not found."

Distinguish **not found** from **directory unavailable**. Never turn infrastructure failures into negative cache entries.

## 13. Invalidation After Create, Update, Rename, and Delete

Cache-aside does not automatically detect directory changes. After a successful write, the application must invalidate affected keys.

| LDAP Mutation | Caches to Consider |
|---|---|
| Create person | Positive/negative lookups by new UID and DN |
| Update profile | UID, DN, profile projections, and related search lists |
| Rename UID | Both old UID and new UID keys |
| Move entry to another OU | Keys for old/new scopes, DNs, and search caches |
| Delete person | UID, DN, group memberships, and negative caches |
| Add/remove group membership | Membership cache, group summary, and authorization version |
| ACL/policy change | Cache key/policy version and authorization cache |

Do not evict only the UID key if other caches key by DN, email, or group membership. Maintain a registry of affected caches/keys or a scope/version invalidation strategy.

### Evict After Successful Write

Example:

```java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Service;

@Service
public class DirectoryPersonWriter {

    private final PersonRepository repository;
    private final CacheManager cacheManager;

    public DirectoryPersonWriter(
            PersonRepository repository,
            CacheManager cacheManager) {
        this.repository = repository;
        this.cacheManager = cacheManager;
    }

    public void update(
            DirectoryPerson updated,
            PersonLookupKey oldKey,
            PersonLookupKey newKey) {

        repository.save(updated);

        Cache cache = cacheManager.getCache("ldapPersonByUid");
        if (cache != null) {
            cache.evict(oldKey);
            cache.evict(newKey);
        }
    }
}
```

This assumes `oldKey` and `newKey` are constructed from trusted scope/version data and represent the exact cached projection. In production code, if a rename/move affects other caches, evict those keys too or advance a scope generation to invalidate the group.

LDAP writes do not automatically form multi-entry ACID transactions. In multi-step workflows, tie invalidation to each successful mutation or to a clearly defined final workflow state. If part of a workflow already modified the directory and a later step fails, do not retain stale cache data for the modified entry.

## 14. TTL Is a Backstop, Not a Replacement for Invalidation

TTL ensures cache entries do not live forever, but it does not replace post-write invalidation:

- With a 5-minute TTL, users can see stale data for nearly 5 minutes.
- If an update succeeds without evicting the cache, TTL only caps how long staleness lasts.
- If a cache key lacks tenant or scope, TTL never fixes the authorization bug.
- If an invalidation event is dropped, TTL acts as the final recovery net.

Prefer `expireAfterWrite` when bounding data age since the cache entry was populated. `expireAfterAccess` keeps hot entries alive longer because every read resets the expiration timer, which can extend staleness unexpectedly.

You can add jitter to TTLs or refresh schedules to prevent thousands of keys from expiring simultaneously. Never use stale-while-revalidate for account status, memberships, or data requiring immediate revocation under policy.

## 15. Multi-Instance Applications Need Distributed Invalidation

With a local Caffeine cache:

```text
Instance A ── Cache A
     │
     └────── LDAP directory

Instance B ── Cache B
     │
     └────── LDAP directory
```

When Instance A updates an entry and evicts only Cache A, Cache B serves stale data until its TTL expires.

Options:

| Strategy | Advantage | Limitation |
|---|---|---|
| Local cache + short TTL | Simple, low latency | Instances may diverge within the TTL window |
| Publish invalidation events | Instances evict keys nearly simultaneously | Must ensure event delivery and handle duplicates |
| Distributed cache | Shared cached data | Adds network dependency, security, and ops overhead |
| Version/generation key | Advancing version makes old keys unreachable | Requires a consistent version source |
| Skip caching freshness-sensitive data | Simpler consistency | Higher LDAP traffic |

An invalidation event should carry the logical directory alias, scope/entity identifier, and version to advance; avoid broadcasting raw passwords, full LDAP entries, or sensitive attributes.

If a write succeeds but event publishing fails, peer instances may keep stale entries. You can use application-level retries or an outbox if a suitable durable store exists, with short TTLs as a backstop. Because LDAP and a database outbox typically do not share an atomic transaction, design reconciliation rather than assuming atomic commits.

## 16. Race Condition: Stale Cache Fill Arriving After Invalidation

A tricky scenario:

1. Request A misses the cache and starts an LDAP search.
2. Request B updates the entry in LDAP and evicts the cache.
3. Request A receives an older response from a replica or an in-flight search started before the update.
4. Request A writes the stale result into the cache after B evicted it.

Stale data resurrects after invalidation.

Mitigations:

- Include a generation/version token in the cache key.
- Advance the generation after a write; responses from an older generation cannot populate the current key.
- For read-after-write flows, bypass the cache and read from the authoritative source.
- Use controlled write-through if appropriate.
- Keep short TTLs as a final staleness ceiling.
- When strong consistency is required, do not cache that data.

A version embedded in the key:

```java
public record ScopedCacheKey(
        String scopeId,
        long generation,
        String uid
) {}
```

After invalidation, increment the scope's generation. New requests read under the new generation key; late responses write only to the old generation and remain invisible to new requests. This requires an appropriately consistent generation store and cleanup for old keys.

## 17. Caching and LDAP Replication

Even without an application cache, a directory may run multiple replicas/DCs. A write on Server A may not appear immediately on Server B.

Distinguish two sources of staleness:

- **Cache staleness:** the application returns an older stored result.
- **Replication lag:** an LDAP replica returns data before receiving the change.

Evicting the cache and then reading an unsynced replica can still yield stale data. When a use case needs read-after-write:

- Read from the authoritative endpoint/server that accepted the write, if topology allows.
- Bypass the application cache.
- Optionally verify using schema-appropriate version or modify timestamps.
- Use bounded retries with backoff only when replication delay is acceptable.
- Never claim a cache miss guarantees the newest data.

Never use caching to mask replication lag for logins, lockouts, or recently revoked permissions.

## 18. Cache Stampedes and Load Spikes

When a popular key's TTL expires, many concurrent requests can miss the cache and query LDAP simultaneously. That is a cache stampede.

Mitigations:

- Use single-flight/synchronized loading supported by the cache provider.
- Refresh ahead of expiration for non-sensitive profile data.
- Add TTL jitter so many keys do not expire at the exact same instant.
- Cap refresh/search concurrency.
- Apply backoff when the LDAP server is overloaded.
- Configure appropriate circuit breakers and timeouts for dependencies.
- Never retry cache-miss loads infinitely.

Some providers support per-key synchronized loading. `@Cacheable(sync = true)` can curb duplicate loads within a supporting cache manager/provider, though you must check provider semantics and limits. It does not synchronize loads across separate JVMs for a local cache.

Never serve stale data past security policy just to soften a stampede.

## 19. Caching Errors and Sensitive Data

Cache only clearly defined business results. Avoid caching:

- Passwords or bind credentials.
- Raw `Authentication` objects.
- `DirContext` or LDAP connections.
- Exceptions, timeouts, and TLS failures as if they were empty results.
- Account locked/disabled/expired flags as the sole basis for login decisions.
- Authorization decisions lacking policy versioning and a revocation model.
- Full entries when APIs only need a small projection.

Cached DTOs should be immutable, contain only needed fields, and follow retention policies. For sensitive data, evaluate memory dumps, heap dumps, backups, distributed cache encryption, access control, and key logging. In-memory caches can still appear in heap dumps.

If a cache stores PII, minimize fields, TTL, and access; never log raw cache keys or values containing UIDs/emails.

## 20. Measure Cache Effectiveness Instead of Just Turning It On

Track:

- Hit rate and miss rate by cache name.
- Eviction and expiration counts.
- Load duration and LDAP search latency.
- Number of LDAP searches saved.
- Cache size and estimated weight.
- Load error and timeout counts.
- Invalidation events published and received.
- Delay from LDAP write to cache invalidation across instances.
- Fraction of requests bypassing the cache for freshness or authorization.

Never use username, DN, email, tenant ID, or raw filters as high-cardinality metric labels. Use bounded labels like `cache=person|group`, `outcome=hit|miss|load_error`, and `directory=primary|secondary`.

Compare before-and-after p50/p95/p99 latency alongside LDAP server load. A high hit rate is no win if data is stale or invalidation is broken.

## 21. Testing Freshness, Invalidation, and Authorization

### Unit Tests

- Identical scope, UID, and projection produce identical keys.
- Two tenants with the same UID produce distinct keys.
- Different authorization versions never share cached entries.
- Cache hits still invoke the authorization facade.
- Blank or oversized UIDs are rejected before lookup.
- Not-found lookups are not accidentally negative-cached.
- Updates evict both old and new keys on rename.
- Deletes evict profiles, DNs, and related caches.
- Timeouts/TLS/directory-unavailable errors are never cached.
- Bypass paths skip the cache for read-after-write use cases.

### Integration Tests Against an LDAP Test Server

| Test Case | Expectation |
|---|---|
| First read | Cache miss and LDAP search executed |
| Second read with same key | Cache hit; no duplicate search |
| TTL expires | Cache miss and data reloaded |
| Update via service | Key evicted after successful write |
| Rename UID | Both old and new UIDs handled properly |
| Delete entry | Cache stops serving deleted profile |
| Two tenants with same UID | No cross-tenant data leak |
| Caller loses permission | Cache hit never bypasses authorization |
| Authorization version changes | Old key not reused under new policy |
| Replica lag | Cache bypass may still see stale replica; document behavior |
| Multiple instances | Invalidation event evicts peer node caches |
| Dropped event | TTL/reconciliation bounds staleness |
| Concurrent misses | Does not amplify load beyond policy |
| Directory timeout | Error not cached as not found |
| Heap/log inspection | No passwords or raw credentials exposed |

### Testing Staleness Bounds

Define a concrete requirement, e.g., "general profile data may be stale for at most 30 seconds while event invalidation is healthy." Then test:

1. Read a profile to populate the cache entry.
2. Update the entry through the write service.
3. Verify the local instance evicts immediately after the write succeeds.
4. Verify peer instances receive the invalidation event.
5. Disable the event consumer to verify TTL acts as the backstop.
6. Measure elapsed time until fresh data appears.
7. Document limits if replica lag exceeds cache TTL.

Never claim stronger consistency guarantees than your tests and topology actually prove.

## 22. Practice Exercise

An HR application uses Spring Data LDAP. Its profile page displays `uid`, `cn`, `mail`, and `departmentNumber`. Profiles are read repeatedly; admins can update departments, rename UIDs, or delete accounts. The application runs three instances and uses a single service account to read LDAP.

Design:

1. An immutable DTO containing only fields needed by the profile page.
2. A cache key including directory alias, scope/tenant ID, authorization version, UID, and projection version.
3. A scope resolver deriving base DN from the authenticated principal.
4. Authorization before cache lookup and resource-level checks after cache hits.
5. A Caffeine cache with appropriate maximum size and TTL.
6. `@Cacheable` caching only valid profile results.
7. A write service evicting old and new UID/DN keys after successful mutations.
8. Invalidation events so the other two instances evict their caches.
9. TTL as a backstop if event delivery fails.
10. A read-after-write path bypassing the cache or reading from the authoritative server.
11. Rules prohibiting caching passwords, bind results, account lockouts, or long-lived authorization decisions.
12. Unit/integration tests for cross-tenant isolation, permission revocation, renames, deletes, replica lag, and concurrent misses.

**Self-check questions:**

- How does a connection pool differ from a result cache?
- Why is a cache key containing only UID unsafe in a multi-tenant application?
- Why must authorization be rechecked on a cache hit?
- How does `expireAfterWrite` differ from `expireAfterAccess`?
- Why does negative caching require a short TTL and invalidation on create?
- Why is evicting the local cache on Instance A insufficient across three instances?
- How can a cache invalidation race resurrect stale data?
- Why does a cache miss not guarantee reading the latest data from a replica?

## 23. Pre-Release Checklist

- [ ] Identified which data is cached and which data must never be cached.
- [ ] Distinguished connection pooling from result caching.
- [ ] Cache keys include directory, tenant/scope, authorization version, and query/projection dimensions.
- [ ] Scope/base DN derives from the principal or trusted resolver, never arbitrary requests.
- [ ] Authorization runs on every request, including cache hits.
- [ ] Cache is never used as a substitute for LDAP ACLs or user binds.
- [ ] Passwords, credentials, and bind results are never cached.
- [ ] Cached account status or authorization is never relied upon for security decisions unless freshness is guaranteed.
- [ ] TTL is derived from staleness tolerance and paired with a maximum size.
- [ ] Invalidation covers create/update/rename/move/delete/group membership changes.
- [ ] Both old and new keys are handled on renames/moves.
- [ ] Multi-instance deployments use distributed invalidation or explicitly accept bounded staleness.
- [ ] TTL/reconciliation serves as a backstop when invalidation events fail.
- [ ] Cache stampede mitigations are in place.
- [ ] Negative caches have short TTLs and never cache infrastructure errors.
- [ ] Read-after-write paths use cache bypass/eviction and target replication topology appropriately.
- [ ] Raw LDAP contexts, connections, and exceptions are never cached.
- [ ] Cached DTOs hold only required fields and protect PII.
- [ ] Metrics never use UID/DN/email as labels.
- [ ] Tests cover cross-tenant isolation, permission revocation, invalidation, TTL, replica lag, and multi-instance setups.
- [ ] Measured hit rate, LDAP latency, p95/p99, and actual staleness windows.

### References

- [Spring Framework — Cache Abstraction](https://docs.spring.io/spring-framework/reference/integration/cache.html) — `@Cacheable`, `@CacheEvict`, cache keys, and `CacheManager`.
- [Spring Boot — Caching](https://docs.spring.io/spring-boot/reference/io/caching.html) — configuring cache providers in Spring Boot applications.
- [Caffeine — User Guide](https://github.com/ben-manes/caffeine/wiki) — size-based eviction, expiration, and statistics.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — `LdapTemplate`, context sources, and repository abstractions.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511) — search, update, and LDAP operation semantics.
- [OWASP Cheat Sheet Series — Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — per-request authorization checks and least privilege.

**Conclusion:** LDAP caching can cut repeated searches and latency, but it is safe only when cache keys capture the full directory scope and query, authorization runs on every request, TTLs reflect acceptable staleness, and write paths invalidate all affected keys. Across multiple instances, distribute invalidation or accept a bounded staleness window. Never cache credentials, bind results, or security decisions as profile data; when read-after-write or live account status is required, bypass the cache and verify directly with the directory.

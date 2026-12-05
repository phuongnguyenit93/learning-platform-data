# Controlling Directory Data Caching and Expiration

## 1. Why Must LDAP Caching Be an Application Design Decision?

An application using **Spring LDAP** often looks up the same account repeatedly: fetching a display name to render the UI, reading a work email, resolving a department, checking groups, or locating an entry's DN. Reading directly from the directory on every request introduces network latency, consumes **ContextSource** connections, increases load on the LDAP server, and makes the application sensitive to connection slowdowns.

Caching reduces query volume, yet introduces a data source **that can lag behind the directory**. For example:

1. At 09:00, the application caches employee Lan's LDAP groups with a 5-minute TTL.
2. At 09:01, an administrator removes Lan from the group permitted to access confidential documents.
3. At 09:03, the API still reads group membership from the cache.
4. If the API uses the stale result to authorize access, Lan can continue accessing resources despite being revoked in the directory.

A 5-minute TTL may be acceptable for a **display name**, yet typically fails requirements for **immediate permission revocation**. Thus the question is not simply *"where do we turn caching on?"* but *"which data may be cached, how stale can it get, who may use stale data, and when must we read LDAP directly?"*

In the **Application Design** chapter, we build the boundary between the **domain/application service** and the LDAP adapter, define freshness policies by data category, use **LdapTemplate** alongside Caffeine for TTL-bounded caching, and handle invalidation, outages, multi-instance setups, and testing. These principles also apply if you switch to **LdapClient** or Spring LDAP ODM: the query technology can change while the freshness and safety contract remains intact.

## 2. Key Concepts to Distinguish

| Term | Meaning | Design Consequence |
| --- | --- | --- |
| **Cache hit** | A valid result is present in the cache | No LDAP call needed for that request |
| **Cache miss** | No entry or entry has expired | Must read the data source per policy |
| **TTL (Time To Live)** | Duration for which a cached entry is considered valid | Caps entry age in the storing cache |
| **Expire after write** | Expires a fixed time after write/refresh | Continuous reads will not keep data alive forever |
| **Expire after access** | Resets expiration on every read | Easily keeps stale data alive indefinitely under frequent traffic |
| **Negative caching** | Caches valid "not found" outcomes | Reduces repeated miss load, but delays recognizing newly created entries |
| **Invalidation** | Actively evicts a key or group of keys | Reduces update lag when reliable events exist |
| **Stale data** | Data still in cache that no longer matches the source | May affect only display, or cause authorization bugs |
| **Cache stampede** | Many concurrent requests re-read a key on expiration | Causes LDAP traffic spikes unless cache loading is coordinated |

A local cache TTL **does not guarantee** data reflects LDAP changes within that window if LDAP itself returns stale data from a replica, has upstream sync lag, or sits behind additional caches. End-to-end staleness must consider the entire path from **write source → LDAP/replica → cache → user**.

## 3. Classify Data Before Setting TTLs

Never apply a single TTL across all LDAP attributes. An initial policy might look like the following; **these numbers are illustrative starting points** and must be tuned to actual SLAs, change frequency, and risk levels.

| Data Category | Examples | Illustrative Policy | When Data Is Stale |
| --- | --- | --- | --- |
| Display profile data | **cn**, display name, small avatar | Cache 2–10 minutes, with invalidation | Name/photo updates appear slightly late; usually acceptable |
| Contact attributes | **mail**, department, work phone | Cache 1–5 minutes depending on business need | Could send notifications to the wrong person; exercise caution |
| Organizational catalog | Unit names, OUs used for lookup | Bounded cache with periodic refresh | Tree structure or entry paths change |
| Empty search results | **uid=lan** not found | Very short negative TTL, e.g., 5–15 seconds | Newly provisioned entries are not visible immediately |
| Groups/entitlements for UI display | Groups shown in an admin dashboard | Short TTL with invalidation | UI displays outdated roles |
| Groups/entitlements governing permissions | **member**, **memberOf**, or revocation state | Do not casually reuse profile caches; define a dedicated freshness contract, possibly checking the source directly | Risk of granting access after revocation |
| Account lock/disable status | Account disabled, auth state | Dedicated security policy prioritizing reliable checks at decision points | Risk of permitting a locked account |
| Passwords, credentials, bind results | Passwords, login outcomes | **Do not cache** using profile caching mechanisms | Security risk and masks credential changes |

If the application has a requirement like "permission revocation must take effect within 30 seconds," design the entire read and invalidation chain to satisfy that bound. A 30-second local TTL is **not enough** if a directory replica lags by another 60 seconds. For highly sensitive use cases, check directly against an authoritative source, use session/token revocation, or apply a **fail-closed** policy when permissions cannot be verified.

### Freshness Is a Use-Case Requirement

A profile page may tolerate a 5-minute-old **displayName**. However, a **DeleteDocument** API should not automatically rely on that 5-minute-old group membership to decide deletion rights. The right design is to split **DirectoryProfileReader** and **DirectoryAuthorizationReader**, or specify explicit freshness policies on separate ports.

Do not return a single DTO containing email, name, groups, and account-lock flags from one shared cache and reuse every field across every decision. Doing so lets the TTL of a low-risk attribute dictate security outcomes.

## 4. Which Layer Owns the Cache?

~~~mermaid
flowchart TB
    API["REST / UI"]
    UC["Application service"]
    PORT["DirectoryPersonReader (port)"]
    CACHE["CachedDirectoryPersonReader (decorator)"]
    LDAP["SpringLdapDirectoryPersonReader (adapter)"]
    TPL["LdapTemplate / LdapClient"]
    CS["ContextSource + TLS"]
    DIR[("LDAP directory")]
    EVICT["Event/invalidation handler"]

    API --> UC --> PORT
    CACHE -. "implements" .-> PORT
    CACHE --> LDAP --> TPL --> CS --> DIR
    EVICT -. "invalidate" .-> CACHE
~~~

The **domain** does not know whether data came from a cache or LDAP. The **port** describes business data; the **LDAP adapter** manages DNs, schemas, filters, **LdapTemplate**, and directory exceptions. The **cache decorator** manages keys, TTLs, capacity limits, and invalidation.

Separating the cache from the LDAP adapter provides three benefits:

1. You can unit-test caching logic with a fake port without standing up an LDAP server.
2. You can swap Caffeine for Redis or Spring Cache without touching domain logic.
3. You can bypass caching for a sensitive use case while still reusing the LDAP query adapter.

If the application connects to multiple directory sources, the cache must distinguish **directory source** and **tenant** accordingly. If search results depend on the bind principal's read permissions, sharing cached results across principals can leak data. Share a cache only when the data and read permissions for all consumers in that scope are truly equivalent.

## 5. Designing Cache Keys: Never Use Display Names Alone

The cache key determines whether two requests can share a result. Include every factor that changes the meaning of a query:

| Factor | Why It Matters |
| --- | --- |
| **Directory source ID** | The same login may exist in two independent directories |
| **Tenant or organizational scope** | Different tenants may share login names |
| **Query type** | Looking up by **uid** differs from looking up by email or DN |
| **Query identifier** | Login, entry UUID, or group ID per contract |
| **Search scope / base** | Querying inside **ou=people** differs from searching the whole tree |
| **Projection / attribute set** | A public profile cache must not serve queries expecting admin attributes |
| **Read permission context (if applicable)** | Do not share data restricted by principal or ACL |

Example key for a single-directory app: **(sourceId="corp-ldap", lookupType="uid", login="lan")**. If caching by stable ID, use **entryUUID** (per OpenLDAP schema) or **objectGUID** (Active Directory) alongside the source ID. **A DN can change when entries are renamed or moved across OUs**, so do not assume it is a stable identity; if temporarily caching DNs for entry operations, invalidate when entries move.

For case-sensitive logins per schema, do not blindly call **toLowerCase()** without verifying matching rules. Key normalization must match how LDAP searches. Trimming **" Lan "** to **"lan"** or folding Unicode variants is valid only if both the domain and directory define it. A safe starting point is **keeping the exact validated input**, accepting a few extra cache misses.

**Never build keys from passwords, tokens, secrets, or raw filters.** If serving multiple search types, use structured keys instead of concatenating strings without unambiguous delimiters.

## 6. Building the Directory Reader Port and Spring LDAP Adapter

Examples use **Java 17**, **Spring LDAP**, and a hypothetical OpenLDAP server with **uid**, **cn**, **mail**, and **entryUUID**. Each **public** declaration lives in its own Java file.

~~~java
// domain/DirectorySubject.java
package com.example.directory.domain;

public record DirectorySubject(String sourceId, String entryId) {}
~~~

~~~java
// domain/DirectoryPerson.java
package com.example.directory.domain;

public record DirectoryPerson(
        DirectorySubject subject,
        String login,
        String displayName,
        String email
) {}
~~~

~~~java
// application/DirectoryPersonReader.java
package com.example.directory.application;

import com.example.directory.domain.DirectoryPerson;
import java.util.Optional;

public interface DirectoryPersonReader {
    Optional<DirectoryPerson> findByLogin(String login);
}
~~~

Technical errors are translated into application errors so the cache never has to inspect Spring LDAP exceptions:

~~~java
// application/DirectoryFailure.java
package com.example.directory.application;

public final class DirectoryFailure extends RuntimeException {
    public enum Code { UNAVAILABLE, ACCESS_DENIED, INVALID_DATA, OPERATION_FAILED }

    private final Code code;

    public DirectoryFailure(Code code, Throwable cause) {
        super("Directory operation failed: " + code, cause);
        this.code = code;
    }

    public DirectoryFailure(Code code, String message) {
        super(message);
        this.code = code;
    }

    public Code code() { return code; }
}
~~~

The adapter handles directory communication and mapping to the model:

~~~java
// infrastructure/ldap/SpringLdapDirectoryPersonReader.java
package com.example.directory.infrastructure.ldap;

import com.example.directory.application.DirectoryFailure;
import com.example.directory.application.DirectoryPersonReader;
import com.example.directory.domain.DirectoryPerson;
import com.example.directory.domain.DirectorySubject;
import java.util.List;
import java.util.Optional;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Repository;

@Repository("ldapPersonReader")
public final class SpringLdapDirectoryPersonReader
        implements DirectoryPersonReader {

    private final LdapTemplate ldap;

    public SpringLdapDirectoryPersonReader(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    @Override
    public Optional<DirectoryPerson> findByLogin(String login) {
        if (login == null || login.isBlank()) {
            throw new IllegalArgumentException("Login must not be blank");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .attributes("uid", "cn", "mail", "entryUUID")
                .where("uid").is(login);

        try {
            List<DirectoryPerson> rows = ldap.search(
                    query,
                    (ContextMapper<DirectoryPerson>) context -> {
                        DirContextOperations entry =
                                (DirContextOperations) context;
                        String id = entry.getStringAttribute("entryUUID");
                        String uid = entry.getStringAttribute("uid");
                        if (id == null || id.isBlank()
                                || uid == null || uid.isBlank()) {
                            throw new DirectoryFailure(
                                    DirectoryFailure.Code.INVALID_DATA,
                                    "Entry is missing required identifiers");
                        }
                        return new DirectoryPerson(
                                new DirectorySubject("corp-ldap", id),
                                uid,
                                entry.getStringAttribute("cn"),
                                entry.getStringAttribute("mail"));
                    });

            if (rows.size() > 1) {
                throw new DirectoryFailure(
                        DirectoryFailure.Code.INVALID_DATA,
                        "Multiple entries matched the same login");
            }
            return rows.stream().findFirst();
        } catch (org.springframework.ldap.CommunicationException ex) {
            throw new DirectoryFailure(
                    DirectoryFailure.Code.UNAVAILABLE, ex);
        } catch (org.springframework.ldap.AuthenticationException ex) {
            throw new DirectoryFailure(
                    DirectoryFailure.Code.ACCESS_DENIED, ex);
        } catch (org.springframework.ldap.NamingException ex) {
            throw new DirectoryFailure(
                    DirectoryFailure.Code.OPERATION_FAILED, ex);
        }
    }
}
~~~

This adapter reads from **one LDAP source**. With multiple directories, select the adapter/ContextSource using a source ID validated at the application layer. With Active Directory, an **objectGUID** mapper typically reads binary bytes; do not reuse OpenLDAP **entryUUID** string reading across all servers.

**LdapQueryBuilder** escapes filter values; never concatenate filter strings from login. **base("ou=people")** in the example is relative to **ContextSource.base = dc=example,dc=org**. If the query finds no entry, the adapter returns **Optional.empty()**; network failures, insufficient bind permissions, or invalid data **must never be turned into an empty result**.

## 7. Cache Decorator with Separate TTLs for Present and Absent Accounts

The example uses **Caffeine 3.x** as an in-memory cache in a Spring application. Add the Caffeine dependency and bean support according to your build tool. The example does not require **@EnableCaching**, because we use the Caffeine API directly.

We set a **3-minute TTL for existing profiles**, a **10-second TTL for not-found results**, and **maximumSize of 10,000 entries**. Caffeine uses monotonic time for expiration via **Ticker**, avoiding dependence on wall-clock shifts.

~~~java
// infrastructure/cache/CachedDirectoryPersonReader.java
package com.example.directory.infrastructure.cache;

import com.example.directory.application.DirectoryPersonReader;
import com.example.directory.domain.DirectoryPerson;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import com.github.benmanes.caffeine.cache.Ticker;
import java.time.Duration;
import java.util.Optional;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Primary;
import org.springframework.stereotype.Component;

@Component
@Primary
public final class CachedDirectoryPersonReader
        implements DirectoryPersonReader {

    private static final String SOURCE_ID = "corp-ldap";
    private static final long POSITIVE_TTL =
            Duration.ofMinutes(3).toNanos();
    private static final long NEGATIVE_TTL =
            Duration.ofSeconds(10).toNanos();

    private final DirectoryPersonReader delegate;
    private final Cache<LookupKey, LookupValue> cache;

    @Autowired
    public CachedDirectoryPersonReader(
            @Qualifier("ldapPersonReader") DirectoryPersonReader delegate) {
        this(delegate, Ticker.systemTicker());
    }

    // Constructor usable in unit tests with a fake ticker.
    CachedDirectoryPersonReader(
            DirectoryPersonReader delegate, Ticker ticker) {
        this.delegate = delegate;
        this.cache = Caffeine.newBuilder()
                .maximumSize(10_000)
                .recordStats()
                .ticker(ticker)
                .expireAfter(new Expiry<LookupKey, LookupValue>() {
                    @Override
                    public long expireAfterCreate(
                            LookupKey key, LookupValue value,
                            long currentTime) {
                        return value.person().isPresent()
                                ? POSITIVE_TTL : NEGATIVE_TTL;
                    }

                    @Override
                    public long expireAfterUpdate(
                            LookupKey key, LookupValue value,
                            long currentTime, long currentDuration) {
                        return value.person().isPresent()
                                ? POSITIVE_TTL : NEGATIVE_TTL;
                    }

                    @Override
                    public long expireAfterRead(
                            LookupKey key, LookupValue value,
                            long currentTime, long currentDuration) {
                        // Reads do not extend the entry's TTL.
                        return currentDuration;
                    }
                })
                .build();
    }

    @Override
    public Optional<DirectoryPerson> findByLogin(String login) {
        if (login == null || login.isBlank()) {
            throw new IllegalArgumentException("Login must not be blank");
        }

        LookupKey key = new LookupKey(SOURCE_ID, login);
        return cache.get(
                key,
                ignored -> new LookupValue(delegate.findByLogin(login))
        ).person();
    }

    public void invalidate(String login) {
        cache.invalidate(new LookupKey(SOURCE_ID, login));
    }

    private record LookupKey(String sourceId, String login) {}
    private record LookupValue(Optional<DirectoryPerson> person) {}
}
~~~

**Behavior explained:**

1. **Caffeine.get(key, mappingFunction)** loads synchronously per key on miss, reducing concurrent requests hitting LDAP for the *same key* (single-flight within one cache instance).
2. **LookupValue(Optional.empty())** is genuine negative caching; it does not depend on how another abstraction handles **null**.
3. Successful results are cached with **expire-after-write**. Repeated reads do not extend the TTL indefinitely.
4. If the delegate throws **DirectoryFailure**, the loader does not return a **LookupValue**, so **connection/permission errors are never cached as "account does not exist."**
5. **@Primary** ensures the application injects the cached port by default; **@Qualifier("ldapPersonReader")** lets the decorator call the real adapter without self-referencing.
6. The **Ticker** constructor lets unit tests verify TTL without calling **Thread.sleep()**. In production, TTL and size settings can be externalized into properties per data type.

**Example scope limits:** this is a local cache for a single directory source and display profile data. It does not handle authorization, provide strong freshness, or broadcast invalidations to other nodes. Never use this same cache to decide whether a locked account can access sensitive data.

**Design note:** if a command writes to LDAP and updates cached data, cached values can still go stale due to in-flight loads or external changes. Invalidation lowers the probability of stale reads, yet does not replace ordering/versioning mechanisms when strict consistency is needed.

## 8. TTLs Should Start from the Allowed Staleness Budget

A good TTL is not based solely on cache hit ratio. Define a **freshness latency budget** per use case.

For example, suppose a company requires display email updates to appear within at most 4 minutes after HR edits them:

~~~text
Estimated maximum total lag =
  HR-to-directory propagation lag
  + LDAP replication / read-source lag
  + cache entry age
  + UI / downstream cache lag
~~~

Suppose HR→LDAP takes up to 60 seconds, the LDAP replica adds 30 seconds, and the frontend caches for 30 seconds. Then a **4-minute** backend cache would exceed the 4-minute budget in the worst case. Balance all stages, usually with shorter TTLs and event-driven invalidation from reliable sources.

### Expire After Write vs. Expire After Access

For directory data, **expireAfterWrite** is usually the clearer starting point because a profile record should refresh after a fixed interval even under continuous reads. **ExpireAfterAccess** helps reclaim memory for rarely accessed items, yet should not be used as the **sole freshness policy** for mutable information.

**Refresh ahead / refreshAfterWrite** can smooth load distribution, but understand your library's semantics: stale results may continue to be served during async refreshes, and failed refreshes may leave stale entries alive until evicted. Never treat **refreshAfterWrite** as a hard TTL for access control. If a hard bound is required, design an explicit absolute expiration and defined behavior when refresh fails.

### Negative TTL Must Stay Short

If the directory responds "uid=lan does not exist" and the app caches that for 10 minutes, a newly provisioned user will not see their account even after LDAP creates it. Negative TTLs should be shorter than positive TTLs in most systems; for critical onboarding flows, consider **not caching absent results at all**.

Negative caching is also risky when LDAP uses a wrong search base or ACLs hide entries. Only cache **empty results from a completed query with verified configuration/semantics**; never cache exceptions or infer from every empty search that a user was deleted.

## 9. Invalidation When LDAP or the Application Changes

TTL is a **safety net**. If the application has just successfully written directory data, actively invalidate the affected keys:

~~~java
// In the application/infrastructure layer after the LDAP write is confirmed:
ldapWriter.replaceEmail(subject, "new@example.org");
cachedDirectoryPersonReader.invalidate(oldLogin);
// If login changed: invalidate both old and new keys.
~~~

When updating an account, multiple cache keys may reference it: **uid**, email, stable ID, OU membership lists, and groups containing the entry. If you invalidate only the **uid lookup cache** and forget the **email lookup cache**, data stays stale along another query path.

| Change Source | Invalidation Approach |
| --- | --- |
| Application writes attributes via LdapTemplate/ODM | After confirming the write succeeded, invalidate affected keys |
| DN change, login change, or OU move | Invalidate keys under both old and new names, projections, and related group caches |
| Admin edits LDAP directly | Use change notifications/sync feeds if supported by the directory, or reconciliation/TTL |
| HR/IdM updates LDAP via another system | Consume events from a trusted source, process idempotently, and reconcile |
| Lagging directory replica | Verify changes against an appropriate read source; do not reload from a stale replica and treat it as fresh |
| Update outcome unknown due to timeout | Do not populate cache with desired command data; re-read/verify, then invalidate |

**Invalidation events can arrive late, duplicated, or out of order.** When possible, use an event ID and version/sequence guaranteed by the source system to deduplicate and identify newer versions. Never assume every LDAP server provides a change log or global sequence number.

In multi-instance deployments, calling **invalidate()** on one node clears only that node's cache. You need a broadcast mechanism (message bus/pub-sub), a shared cache with appropriate consistency semantics, or a TTL short enough to satisfy requirements. If events are dropped, TTL and reconciliation jobs act as secondary defenses.

## 10. Preventing Stale Data from Overwriting Fresh Data After Invalidation

Consider a race condition:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant Cache as Cache
    participant LDAP as LDAP
    participant B as Directory update / event
    A->>Cache: miss(uid=lan)
    Cache->>LDAP: search(uid=lan)
    Note over LDAP: Returns stale data
    B->>LDAP: update mail
    B->>Cache: invalidate(uid=lan)
    LDAP-->>Cache: stale data arrives late
    Note over Cache: Loader may reintroduce stale entry
    A-->>Cache: reads result
~~~

With a simple cache, **invalidating a key does not automatically guarantee that in-flight requests will not repopulate an older version**. Exact behavior depends on whether cache loading is synchronous, event design, and operation ordering. Clarify system requirements before choosing a mechanism:

- If used solely for display, you can accept bounded staleness up to the TTL alongside invalidation.
- If **read-your-writes** is needed within a use case, return the model confirmed by the write operation or force a read from a suitably consistent source instead of a shared cache.
- If old versions must be strictly rejected after an event, track a **per-subject version/epoch** and refuse to store loads carrying an older epoch; this requires synchronized implementation and race testing.
- If **immediate permission revocation** is required, never make authorization correctness depend on a profile cache lacking freshness guarantees.

The difference between **invalidated** and **fresh version observed** should be reflected clearly in internal APIs, monitoring, and tests.

## 11. When LDAP Is Unavailable: Can You Serve Stale Cache?

An outage can stem from network failures, timeouts, a service account unable to bind, or expired TLS certificates. The system must define an explicit policy per use case.

| Use Case | Can Serve Stale Data? | Reason |
| --- | --- | --- |
| Displaying names on a history page | Yes, optionally noting when data was fetched | Display lag is usually low-severity |
| Sending work emails | Policy-dependent; consider re-verifying | Stale email may deliver to the wrong person |
| Enrolling a new member by LDAP identity | Usually must verify current identity | Cache may retain deleted or changed accounts |
| Checking groups for sensitive authorization | **Do not arbitrarily fall back** | Risk of preserving revoked permissions |
| Password authentication | **Never use profile cache for authentication** | Bind/IdP requires a dedicated auth flow |

**Stale-if-error** can be useful for non-security data, but must be explicitly designed: store a **fetchedAt** timestamp, define **maxStale**, specify which error types allow fallback, and signal to consumers that data is stale. The hard-TTL Caffeine cache above **does not provide stale-if-error**; once expired, load failures propagate outward.

Never catch **CommunicationException** and return **Optional.empty()** or default to "belongs to no groups" everywhere. **Not found**, **unable to verify**, and **unauthorized** are distinct states. For security decisions, the policy should typically deny when unable to verify, while returning an appropriate service error rather than falsely claiming the account disappeared.

## 12. Secure and Performant LDAP Configuration

Spring Boot example configuring connections with **LDAPS**:

~~~yaml
spring:
  ldap:
    urls:
      - ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Infrastructure principles that directly affect caching:

1. **LDAPS or StartTLS** must be properly configured with certificate and hostname verification; never disable TLS verification just to reduce timeouts.
2. **ContextSource** uses a least-privilege principal. If ACLs yield different result sets depending on the bind account, never share cached entries across unequal permission scopes.
3. Configure **connect/read timeouts**, search base/filter limits, result size limits, and referral handling. A cache miss must never turn into an unbounded LDAP request.
4. **Pooling** reduces connection overhead but must be compatible with TLS/StartTLS and bind state. Never carelessly share connections authenticated under another principal.
5. Whether choosing **LdapTemplate** or **LdapClient/ODM**, keep data mappers inside the adapter; cache minimal application DTOs rather than **DirContextOperations**, **Attributes**, connection contexts, or LDAP-lifecycle objects.
6. **Never cache** passwords, password hashes, userPassword, tokens, bind credentials, or raw exceptions. Watch out for **PII** exposure in memory dumps, Redis, logs, and backups.

If using a distributed cache like Redis, evaluate **TLS**, authentication, tenant namespacing, ACLs, encryption of sensitive data where required, TTL bounds, eviction policies, and memory capacity. A distributed cache introduces a new operational dependency; do not let that distract from LDAP freshness bounds.

## 13. Capacity Limits, Stampede Protection, and Measuring Effectiveness

TTLs alone do not bound memory. An endpoint allowing lookups of arbitrary random logins can flood the cache with negative entries. You need **maximumSize**, input validation, rate limiting, and short negative TTLs.

**Cache stampede:** after mass expiration, many concurrent requests miss and query LDAP simultaneously. The Caffeine example uses **Cache.get(key, loader)** to coalesce loads per key within a single process. Across multiple nodes, each node may still query LDAP once per key; with many nodes, consider TTL jitter, controlled prewarming, or appropriate distributed coordination.

**Do not prewarm the entire directory** without a genuine need, as it creates heavy load, caches unnecessary sensitive data, and retains rarely used entries in memory. With large LDAP lists, also account for pagination, server size limits, and data changing between pages; caching a single page does not inherently create a consistent snapshot.

Monitor at a minimum:

| Metric | What It Diagnoses |
| --- | --- |
| **Hit/miss ratio** by key type | Whether caching actually reduces directory queries |
| **LDAP request rate / p95–p99 latency** | Load and latency on misses; detects stampedes |
| **Cache size / eviction count** | Capacity pressure and churn |
| **Negative cache hit rate** | High volume of nonexistent lookups or anomalous queries |
| **Age of data / staleness incidents** | Whether freshness SLAs are violated |
| **Invalidation lag / event backlog** | Whether IdM/HR events reach nodes slowly |
| **Directory error rate** | Distinguishes outages from absent data |
| **Authorization decision freshness** | Tracked separately for permission checks if a dedicated cache exists |

Never put logins, emails, or full DNs into **metric labels**, because cardinality explodes and personal data leaks. Use directory source, operation type, error code, and data-age buckets; log details only when genuinely necessary and under strict access control.

## 14. Testing TTL and Invalidation

### 14.1. Unit Tests with Fake Port and Fake Ticker

The package-private **Ticker** constructor in section 7 lets you test time progression without waiting in real time:

~~~java
// In package infrastructure.cache; illustrative code for a JUnit 5 @Test.
java.util.concurrent.atomic.AtomicInteger reads =
        new java.util.concurrent.atomic.AtomicInteger();
java.util.concurrent.atomic.AtomicLong nanos =
        new java.util.concurrent.atomic.AtomicLong();

com.github.benmanes.caffeine.cache.Ticker ticker = nanos::get;
DirectoryPersonReader fake = login -> {
    reads.incrementAndGet();
    return java.util.Optional.of(new DirectoryPerson(
            new DirectorySubject("corp-ldap", "stable-123"),
            login, "Nguyễn Lan", "lan@example.org"));
};

CachedDirectoryPersonReader cached =
        new CachedDirectoryPersonReader(fake, ticker);

cached.findByLogin("lan");
cached.findByLogin("lan");
org.junit.jupiter.api.Assertions.assertEquals(1, reads.get());

nanos.addAndGet(java.time.Duration.ofMinutes(4).toNanos());
cached.findByLogin("lan");
org.junit.jupiter.api.Assertions.assertEquals(2, reads.get());
~~~

Additional tests should verify that **Optional.empty()** expires after 10 seconds; **DirectoryFailure** is never cached; calling **invalidate("lan")** forces the next request to re-read LDAP; two distinct logins produce two keys; and repeated reads **do not extend TTL**.

### 14.2. Integration Tests with a Real Directory or Test Container

| Scenario | Expected Behavior |
| --- | --- |
| LDAP has one matching entry | Data is cached; subsequent reads within TTL do not query LDAP |
| No entry exists | Negative cache persists briefly, then refreshes |
| Account created after a negative hit | New entry becomes visible after invalidation or negative TTL expiry |
| **cn/mail** edited outside the app | UI updates once invalidation/TTL takes effect |
| **uid** changed or OU moved | Affected keys are invalidated; old DN is not reused |
| Group membership revoked | Authorization honors its own freshness contract rather than stale profile cache |
| LDAP server stops abruptly | Miss returns an infrastructure error; never becomes empty |
| LDAP lacks permission or TLS fails | Error is clearly classified and never cached as a result |
| Multiple concurrent misses for one key | Does not trigger one search per request within a single node |
| Two nodes cache an entry, then an update event arrives | Both nodes receive invalidation or expire within SLA |

### 14.3. Race Condition and Failure Testing

Execute controlled sequences: Request A begins loading first, B updates LDAP and invalidates, A finishes late; an event is delivered twice; one node misses an event; a replica still returns stale data; the cache backend is unavailable; and LDAP is simultaneously unavailable. Verify fallback policies per use case rather than testing cache hits alone.

If using Spring Cache annotations (**@Cacheable**), watch out for Spring proxies (self-invocation bypasses the cache), key expressions, provider null/Optional handling, cache manager TTLs, and how **@CacheEvict** behaves across nodes. Adding an annotation does not automatically provide freshness guarantees, distinct negative-cache TTLs, or distributed invalidation.

## 15. Common Mistakes

| Design Mistake | Consequence | Fix |
| --- | --- | --- |
| Caching all LDAP attributes with a single 10-minute TTL | Groups/permissions go stale alongside profiles | Classify by purpose and freshness SLA |
| Using **expireAfterAccess** for authorization data | Frequent requests keep stale permissions alive forever | Enforce absolute age limits and dedicated revocation policies |
| Caching bind/password results | Breaks security model and hides credential changes | Authenticate directly through a dedicated mechanism |
| Caching empty results for too long | Newly created users appear nonexistent | Keep negative TTL short and invalidate on provisioning |
| Catching LDAP exceptions and caching **Optional.empty()** | Outages look like deleted users | Never store infrastructure errors in the result cache |
| Using only **login** as the key in multi-tenant setups | Data leaks across sources/tenants | Include source, tenant, and query context in keys |
| Evicting cache on only one instance | Other nodes keep serving stale data | Broadcast invalidation or shared cache with defensive TTL |
| Invalidating only the UID cache when email changes | Other lookup paths remain stale | Identify and evict every affected index/key |
| Assuming a high cache hit ratio is enough | Can increase authorization incidents | Measure freshness and stale-data incidents per use case |
| Using a profile cache as an authorization source | Permission revocations take effect late | Use a dedicated authorization port and freshness contract |
| Leaving negative entries or query rates unbounded | Exhausts RAM and loads the directory | Enforce maximum size, input validation, and rate limits |

## 16. Practice Exercise

A company uses OpenLDAP to manage employees and groups. A Spring Boot application supports viewing profiles, inviting employees to workspaces, and accessing confidential documents. Display names may lag by up to 5 minutes; after removal from the **confidential-readers** group, access must be denied within at most 30 seconds. The application runs three instances reading from two LDAP replicas with non-fixed replication lag.

Design:

1. **Two ports or two read policies**: display profiles vs. access authorization. Choose which data is cached, TTLs, and behavior when LDAP disconnects.
2. **Cache keys** including directory source, tenant, query type, and ID; explain why login, DN, and stable ID have different lifecycles.
3. **Negative cache** for user lookups: what TTL avoids slowing down provisioning? Which keys are invalidated on create/delete events?
4. **Invalidation across three instances**: how events are received, how duplicate/dropped events are handled, fallback TTL, and lag monitoring.
5. **When replica lag exceeds 30 seconds**: how to change the authorization check source or revocation mechanism so the SLA still holds.
6. **Unit/integration tests** using a fake ticker, LDAP test server, simulated outages, cache stampedes, stale data, and load-vs-invalidation races.

Evaluate your design against four questions: **How stale can a cached entry get at most? Who is permitted to use stale data? Which keys are invalidated when data changes? How does the system respond when the directory cannot be verified?**

**Conclusion:** LDAP caching is part of the application's data contract, not merely a performance optimization. Good design separates caching from the Spring LDAP adapter, uses context-rich keys, sets appropriate positive and negative TTLs, applies controlled invalidation, and handles races and outages explicitly. Profile data can accept display-SLA staleness; authentication and authorization require stricter freshness policies, especially when permissions are revoked.

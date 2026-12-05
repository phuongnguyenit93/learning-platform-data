# Caching Lookup Results and Directory Change Reflection Windows

In the **Application Integration** chapter of **SPRING_DATA_LDAP**, an application frequently looks up the same LDAP employee or group multiple times within a short window: fetching a profile by UID, rendering names on screen, checking account status, or assembling group member lists. Every Search crosses the network, Bind/connection pool, LDAP server, schema, ACLs, and entry-to-Java mapping. When data changes infrequently yet is read constantly, caching can cut latency and reduce directory load.

However, caching raises a critical business question: **once an entry changes in LDAP, how long will the application keep returning stale data?** A cache with a 10-minute TTL may still return an old email right after an employee updates it. For a display name, that lag may be acceptable; for disabled status, authorization memberships, or revoked privileges, the exact same delay creates a security risk.

Therefore, designing a cache for LDAP requires explicitly defining **what data is cached, which scope the key represents, how long the TTL is, how writes invalidate entries, how multiple instances stay in sync, and how the app behaves when the directory fails**. Spring Cache provides abstractions like `@Cacheable`/`@CacheEvict`; Caffeine or a distributed cache supplies storage and expiration policies. Those abstractions do not automatically detect LDAP entry changes, automatically receive every directory event, or provide cross-system consistency on their own.

**Goal:** design cache-aside for LDAP lookups; choose keys safely scoped by directory/tenant/identity; distinguish positive and negative caching; size TTLs from sensitivity and staleness budgets; invalidate on writes, renames/moves, and membership updates; handle multiple application instances, timeouts, and race conditions; test cache hits/misses/expiry/invalidation; and observe data freshness.

## 1. Why Cache LDAP Lookup Results?

Suppose an API displays employee profiles:

```text
GET /employees/lan
    -> Search LDAP by uid=lan
    -> map uid, cn, mail, telephoneNumber
    -> return EmployeeSummary
```

If a dashboard hits this API repeatedly within a minute, the same entry gets searched over and over. A cache can retain verified read results so subsequent requests avoid hitting the directory immediately.

### 1.1. Benefits and Costs

| Benefit | Cost / Risk to Manage |
| --- | --- |
| Reduces repeated LDAP Searches | Results can be stale after directory updates |
| Lowers read-path latency | Wrong cache keys can mix tenants/directories |
| Relieves LDAP server and connection pool load | Synchronized cache misses/refreshes can trigger a thundering herd |
| Temporary cushion when directory slows, if policy allows stale data | Cache can mask outages or serve revoked data |
| Avoids repeated ODM/DTO mapping overhead | Mutable objects or sensitive fields can leak across requests |

A cache is a **time-bounded copy** of directory data. It does not replace LDAP as the system of record, does not replace ACLs, and does not solve consistency automatically.

### 1.2. What LDAP Data Is Suitable for Caching?

| Data | Suitability | Notes |
| --- | --- | --- |
| Display name, public organizational description | Generally suitable | TTL can be longer if rarely changed |
| Employee profile rendered in UI | Can be suitable | Cache only fields permitted for reading |
| UID → DN lookup | Can be suitable | Must invalidate on rename/move or namespace changes |
| Metadata such as `entryUUID`/`modifyTimestamp` | Can fit read models | Do not treat timestamps as a complete event stream |
| Group membership | Requires caution | May affect authorization; short TTL and explicit invalidation |
| Account enabled/disabled/locked | Very high caution | Stale values can permit access after revocation |
| Passwords, password hashes, Bind credentials | Never cache in ordinary lookup apps | Never store secrets in cache |
| Final authorization decisions | Avoid long-lived caching | Depends on policy, tenant, resource, session, and account state |

Do not cache every attribute simply because LDAP returned it. Define a **minimal read model** for the use case, then cache that DTO.

## 2. Cache-Aside: Basic Flow

A controllable pattern is **cache-aside**:

1. The application checks the cache by key.
2. If a valid entry exists, return it.
3. On miss/expiration, Search LDAP.
4. Map the result to a safe DTO.
5. Store the DTO in the cache with a TTL.
6. When the application writes changes to LDAP, evict or update affected cache entries.

```mermaid
flowchart TD
    A["Application request"] --> B["Build cache key"]
    B --> C{"Cache hit?"}
    C -->|Yes| D["Return cached DTO"]
    C -->|No| E["Search LDAP"]
    E --> F{"Search succeeded?"}
    F -->|Entry found| G["Map read DTO"]
    F -->|No entry| H["Not found / negative result"]
    F -->|Error or partial| I["Propagate dependency error"]
    G --> J["Put cache with TTL"]
    H --> K["Optional short-TTL negative cache"]
    J --> D
    K --> D
```

**Never turn an LDAP error into a cache miss or not-found.** A search that succeeded with zero entries, a search that timed out, and a rejected Bind are three distinct outcomes. Catching every exception and caching `null` makes the cache report "does not exist" when the directory is merely down temporarily.

### 2.1. Cache Keys Must Represent the Exact Data Scope

A bare key like `lan` is insufficient when the app connects to multiple directories, tenants, or naming contexts. For example:

```text
directory=corp-east, tenant=vn, uid=lan
directory=corp-west, tenant=vn, uid=lan
directory=corp-east, tenant=partner, uid=lan
```

These three keys can refer to three distinct entries. Keys should include components distinguishing the **data source and namespace**:

- Logical directory/endpoint ID, not necessarily a connection URL containing secrets.
- Tenant or naming context when one cache serves multiple tenants.
- Lookup identifier normalized per business rules and LDAP matching rules.
- If results vary by projection or caller authorization scope, differentiate that scope or avoid caching caller-filtered results.

**Do not blindly lowercase UIDs.** Case sensitivity depends on attribute matching rules and directory conventions. Key normalization must match verified lookup semantics; never collapse two distinct identities into one.

### 2.2. DN or UID as the Key?

| Key | Pros | Risks |
| --- | --- | --- |
| UID | Easy to use in APIs | Can change, collide across OUs/tenants, or have specific matching rules |
| DN | Pinpoints entry position in DIT | Changes on rename/move; DN strings can vary in escaping/casing |
| Server-issued stable ID (`entryUUID`) | Useful for tracking across renames if server guarantees semantics | Not supported by every directory; does not replace authorization |
| Composite key | Separates directory/tenant/namespace | Requires consistent canonicalization and invalidation |

For UID lookups, you can cache `PersonSummary` under a composite key while storing the DN inside the DTO. If an entry is renamed or moved, evict all related old keys. When references must survive renames, consider a directory-provided ID (such as `entryUUID` where supported), after verifying its lifecycle and replication behavior.

### 2.3. Never Use Raw DNs as Keys Without Normalization

DNs involve escaping, multi-valued RDNs, descriptors/OIDs, and matching rules. Two DN strings can look different while naming the same entry. If keys rely on DNs:

- Parse using `LdapName`/`Name` rather than `split(",")`.
- Normalize using rules defined for the application; do not blindly lowercase the whole DN.
- Never use filter escaping instead of DN parsing.
- Test DNs with escaped commas, plus signs, backslashes, and multi-AVA RDNs.
- Consider server-issued stable IDs when cached items must survive renames.

## 3. Spring Cache: @Cacheable for LDAP Lookups

Spring Framework provides a cache abstraction so lookup methods execute only on a cache miss or expiration. Example DTOs:

```java
public record PersonSummary(
    String uid,
    String commonName,
    String email,
    String distinguishedName
) {}

public record PersonCacheKey(
    String directoryId,
    String tenantId,
    String uid
) {}
```

This is an immutable read model. Keep passwords, credentials, raw LDAP `Attributes`, and unnecessary administrative fields out of the DTO.

### 3.1. Cached Lookup Service

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CachedPersonLookup {
    private final PersonDirectoryReader directoryReader;

    public CachedPersonLookup(PersonDirectoryReader directoryReader) {
        this.directoryReader = directoryReader;
    }

    @Cacheable(
        cacheNames = "ldap-person-by-key",
        key = "#p0",
        unless = "#result == null"
    )
    public PersonSummary find(PersonCacheKey key) {
        return directoryReader.findByUid(
            key.directoryId(),
            key.tenantId(),
            key.uid()
        );
    }
}
```

`PersonDirectoryReader` is an application adapter calling `LdapTemplate` or a repository to search LDAP. `PersonCacheKey` is the key object; local caches like Caffeine can use records directly as keys. Distributed caches require stable serialization and key/value versioning.

`unless = "#result == null"` prevents caching null results under typical Spring Cache setups. How not-found is represented can vary by service; if negative caching is desired, use an explicit typed result (e.g., `Optional` or a wrapper) with its own TTL instead of accidentally caching nulls.

**Proxy caveat:** Spring Cache annotations usually operate via proxies/AOP. Calling `find` from another method in the same object (self-invocation) bypasses the proxy and skips caching. Place the cache boundary on an appropriate bean/service and verify with a real Spring context.

### 3.2. Avoid Caching Mutable Entities Unnecessarily

Caching mutable objects invites bugs:

```text
Request A receives cached PersonEntry
Request A mutates email field in memory
Request B receives the same object reference
Request B sees the modified email even though LDAP was never updated
```

Prefer caching immutable DTOs/records. If mutable objects must be cached, enforce copying or serialization boundaries and verify references are never shared mutably across requests.

### 3.3. Configuring Caffeine TTL

Illustrative configuration:

```java
import java.time.Duration;

import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LdapCacheConfiguration {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("ldap-person-by-key");

        manager.setCaffeine(
            Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofMinutes(2))
        );
        return manager;
    }
}
```

This configures an **in-JVM local cache** with Caffeine; add the matching Spring Cache and Caffeine dependencies in your project. `maximumSize` caps entries under eviction policy; `expireAfterWrite` counts down from the latest write to the cache. A two-minute TTL is illustrative only, not a universal recommendation for all LDAP data.

Local caching means every application instance maintains its own cache. With three pods, the same key can hold three different values expiring at three different times. Multi-instance invalidation is covered later.

## 4. Choosing TTLs Based on Staleness Budgets

TTL determines **how long the cache may keep a copy without re-reading the source**. It does not guarantee freshness throughout the TTL, nor does it solve replication lag or failed invalidations by itself.

### 4.1. TTL Depends on the Impact of Stale Data

| Data Category | Starting TTL for Discussion | Rationale |
| --- | ---: | --- |
| Display name, avatar reference, rarely changing description | 5–30 minutes | Brief staleness usually has low impact |
| Contact profile rendered in UI | 1–5 minutes | Bounded update delay is acceptable |
| UID → DN lookup | 30 seconds–2 minutes | Renames/moves should reflect relatively quickly |
| Group membership for display | 30–120 seconds | Group relationships can change via provisioning |
| Account enabled/disabled/locked | Do not cache, or very short TTL per policy | Stale state can allow unauthorized access |
| Authorization decision | Avoid long-lived caching without revocation | Must account for principal, resource, tenant, and policy version |

These numbers are **starting points for measurement and agreement**, not guaranteed safe defaults. An internal HR portal might tolerate 10-minute stale profiles; a sensitive access-control system may reject membership caching for that same window.

### 4.2. A Staleness Budget Is a Business Contract

Example requirements:

```text
Profile display:
    changes must reflect within at most 5 minutes

Account disabled:
    must stop granting access once disablement is confirmed

Group membership:
    role revocation must take effect within at most 30 seconds
```

Pick TTLs that fit these targets alongside invalidation capabilities and replica lag. A mental model:

```text
Observed staleness may include:
    remaining cache TTL
  + detection/invalidation delay
  + event propagation delay between instances
  + directory replication lag
  + refresh/read-back delay
```

This is an analytical model, not an exact SLA formula for every cache provider. When invalidation works synchronously and cleanly, entries clear earlier than TTL. When events drop or replicas serve old values, a one-minute TTL alone cannot guarantee users see updates within one minute.

### 4.3. TTL Does Not Equal Data Modification Time

`expireAfterWrite(2 minutes)` expires entries relative to when the cache wrote/refreshed them — **not**:

- The LDAP entry's `modifyTimestamp`.
- When the server received Modify.
- When all replicas synchronized.
- When every node received the invalidation event.

If a cache refreshes from a lagging replica, it can re-store a stale value and extend staleness. For critical data, specify **which endpoint to read from**, whether read-after-write consistency exists, and how replica convergence is verified.

## 5. Positive Caching and Negative Caching

### 5.1. Positive Cache

Positive caching stores found entries:

```text
key: (corp-directory, vn, uid=lan)
value: PersonSummary(uid=lan, cn=Lan Nguyen, ...)
TTL: 2 minutes
```

It helps repeated lookups. However, when an entry is deleted, renamed, or moved out of base, the cache may keep serving the old profile until invalidated or expired.

### 5.2. Negative Cache

Negative caching stores **searches that succeeded with no matching entry**:

```text
key: (corp-directory, vn, uid=unknown-user)
value: NOT_FOUND
TTL: 10 seconds
```

Negative caching reduces repeated queries for non-existent UIDs and dampens some enumeration load. However, it can delay visibility of newly provisioned users.

Keep the TTL short, especially when accounts may be provisioned right after a failed lookup. Never cache errors:

- LDAP timeouts.
- Service account Bind failures.
- TLS/certificate errors.
- `sizeLimitExceeded` or `timeLimitExceeded`.
- Unhandled referrals/partial results.
- Server unavailable.

**Cache Not-Found only when Search completed successfully within the defined scope.**

### 5.3. Data Type Representing Negative Results

You can use a wrapper:

```java
public sealed interface PersonLookupResult {
    record Found(PersonSummary person) implements PersonLookupResult {}
    record NotFound() implements PersonLookupResult {}
}
```

This is an illustrative application model. If sharing one cache for positive and negative entries, differentiate TTL/eviction policies or embed expiration timestamps in values. A simpler pattern uses two separate caches:

- `ldap-person-found`: TTL sized to profile freshness.
- `ldap-person-not-found`: very short TTL.

Never return `NotFound` for an LDAP exception and cache it.

## 6. Invalidation After LDAP Writes

TTL is the fallback time barrier; **proactive invalidation** makes application-initiated changes visible faster.

Suppose the cache holds:

```text
ldap-person-by-key[(corp-directory, vn, lan)]
    = mail: lan@example.org
```

An API updates the email via a successful LDAP Modify. Without invalidation, the next read can still return the old email.

### 6.1. Evicting After a Successful Modify

A service can use the Spring Cache abstraction:

```java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Service;

@Service
public class PersonUpdateService {
    private final PersonDirectoryWriter directoryWriter;
    private final CacheManager cacheManager;

    public PersonUpdateService(
            PersonDirectoryWriter directoryWriter,
            CacheManager cacheManager) {
        this.directoryWriter = directoryWriter;
        this.cacheManager = cacheManager;
    }

    public void changeEmail(PersonCacheKey key, String newEmail) {
        Cache cache = cacheManager.getCache("ldap-person-by-key");
        try {
            directoryWriter.replaceEmail(key, newEmail);
        } finally {
            // Evict even when outcome is unknown due to timeout after sending Modify.
            if (cache != null) {
                cache.evict(key);
            }
        }
    }
}
```

This example uses `finally` to evict the key even if the writer throws an exception. That helps because a timeout can happen **after the server already applied Modify but before the client received the response**. Eviction safely forces a cache miss next time; it does not prove the LDAP write succeeded. The caller still must handle uncertain outcomes and read-back/reconcile when needed.

If you only use:

```java
@CacheEvict(cacheNames = "ldap-person-by-key", key = "#p0")
public void changeEmail(PersonCacheKey key, String newEmail) {
    directoryWriter.replaceEmail(key, newEmail);
}
```

Spring Cache evicts after the method completes normally by default. If a timeout throws an exception even though the server wrote the change, annotation-based eviction may not run. You can use `beforeInvocation=true` or explicit eviction in `finally` per your semantics; note that pre-evicting also forces a miss if the write failed, yet prevents the cache from holding stale data when outcomes are uncertain.

### 6.2. Which Keys Should Be Evicted?

One write can affect multiple lookups:

| LDAP Change | Caches to Consider |
| --- | --- |
| Update `mail` | Person summary by UID/DN; search result caches filtering by mail |
| Update `cn` | Profile caches, prefix search caches, display lists |
| Change `uid`/RDN | Old and new keys, DN lookups, search results, and references |
| Move to another OU | Keys by old and new DN/base; tenant/OU caches |
| Delete entry | Positive caches, negative caches, result lists, and group links |
| Modify `member`/`memberUid` | Group caches and user membership caches |
| Disable/lock account | Account state, session/authorization caches per policy |

One UID key is insufficient if the same entry is also cached by DN or ID. Maintain a **dependency map** between LDAP operations and cache entries to evict. Avoid caching arbitrary multi-attribute queries unless you have a matching invalidation strategy.

### 6.3. Update Cache or Evict?

After an LDAP Modify succeeds, two strategies exist:

- **Evict:** remove the key so the next read re-fetches from the directory. Safer when mappers or metadata are complex.
- **Update / write-through:** update the cached DTO with the new value once the write is confirmed. Faster, but requires knowing every affected field and cache variant.

For LDAP entries with attributes managed across multiple systems, **eviction is usually easier to keep safe**. When updating cache entries, never reconstruct an entire entity solely from a `newEmail` command and overwrite other fields in the cache.

## 7. Multiple Application Instances: Local Caches Do Not Sync Automatically

Suppose three instances are running:

```text
             LDAP directory
              /    |    \
             /     |     \
          App A   App B   App C
          Cache   Cache   Cache
```

If App A updates an email and evicts only its local cache, App B and App C retain stale values. TTL will eventually refresh them, without immediate invalidation.

### 7.1. Strategies

| Strategy | Pros | Limitations |
| --- | --- | --- |
| **Local cache + short TTL** | Simple, needs no event infrastructure | Each node stays stale up to TTL |
| **Distributed cache** | Instances share one cache namespace | Requires infrastructure, network latency, serializers, availability policy |
| **Pub/sub invalidation** | Peer nodes receive events and evict keys | Events can lag/drop; requires retries, idempotency, reconciliation |
| **Provisioning events** | Integrates naturally with identity create/edit/delete flows | Complete only if all writes go through event-emitting workflows |
| **Directory change tracking** | Can detect changes made outside the app | Depends on server/controls, cursors, ACLs, vendor semantics |

### 7.2. Pub/Sub Invalidation

An event can describe the change:

```json
{
  "eventType": "LDAP_ENTRY_CHANGED",
  "directoryId": "corp-directory",
  "tenantId": "vn",
  "entryId": "91c1a756-3d7f-4ac2-a38a-03d6de825b35",
  "oldUid": "lan",
  "newUid": "lan",
  "changedAttributes": ["mail"],
  "changeVersion": "provisioning-18421"
}
```

This is an **application/provisioning-workflow event schema**, not JSON emitted natively by the LDAP server. Consumers can:

1. Verify directory and tenant.
2. Evict cache keys by old/new UID, DN, or stable ID.
3. Evict search result caches depending on changed attributes.
4. Track event versions to ignore stale or duplicate events.
5. Measure latency from write until all instances finish processing.

Events must be idempotent: re-processing the same event causes no error. If payloads lack specific keys, evict a narrow namespace or increment a cache generation/version to invalidate older entries.

### 7.3. No Atomic Transaction Between LDAP and Message Brokers

A sequence:

```text
LDAP Modify succeeds
    -> publish invalidation event
```

has a gap if the app crashes after Modify but before publishing. The database outbox pattern bridges database + events, yet **does not span LDAP in a single transaction**. When high reliability is required:

- Execute LDAP changes and event publishing inside a stateful provisioning workflow.
- Record operation IDs and LDAP outcomes.
- Implement retries/reconciliation to replay invalidations if publishing fails.
- Retain TTL as the final backstop.
- Monitor unprocessed events and unacknowledged nodes.

Never claim pub/sub guarantees absolute consistency without durable delivery, retries, consumer acknowledgments, and reconciliation.

## 8. External Changes: LDAP Does Not Automatically Call Spring Cache

The directory can be modified by:

- Administrators using LDAP admin tools.
- Another provisioning application.
- HR/IAM synchronization.
- Import or migration jobs.
- Another domain controller or replica.

Those writes bypass the app's `PersonUpdateService`, so `@CacheEvict` never fires. To reflect external changes, use one of:

1. Short TTLs matching the staleness budget.
2. Routing all writers through an event-emitting provisioning workflow.
3. Server-supported directory change tracking/notifications.
4. Checkpointed polling/reconciliation detecting changes.
5. A cache generation/version managed by the sync system.

### 8.1. modifyTimestamp Is Not a Complete Change Event Stream

`modifyTimestamp` can help locate entries updated since a cutoff if the server/schema supports matching rules and read ACLs. However, it is not a full CDC protocol:

- Timestamp granularity can group multiple changes under the same value.
- Deleted entries vanish and cannot be found by searching `modifyTimestamp`.
- Renames/moves can shift entries out of the old base.
- Replication lag may prevent replicas from showing new values immediately.
- Data can mutate mid-pagination.
- Searches can hit size/time limits or referrals.

Therefore, polling `modifyTimestamp>=lastSeen` can **surface change candidates** within a verified design, yet cannot guarantee zero missed changes without overlap windows, safe checkpoints, delete handling, and reconciliation.

### 8.2. LDAP Content Synchronization (RFC 4533)

Some LDAP servers support the **LDAP Content Synchronization Operation** (RFC 4533), letting clients sync content via cookies/sync state and receive changes/deletions as supported by the server. This is a protocol extension; not every server supports it, and clients must handle cookies, refresh/persist phases, scopes, ACLs, referrals, and cookie state.

Never assume RFC 4533 works just because an endpoint claims "LDAPv3". Check Root DSE `supportedControl`, vendor documentation, and test against your exact topology.

### 8.3. Active Directory DirSync and Vendor-Specific Mechanisms

Active Directory exposes sync mechanisms such as the **DirSync control** and other APIs/controls with distinct semantics. They are not identical to RFC 4533 or `modifyTimestamp`. Verify:

- Required OIDs/controls and privileges.
- Per-domain-controller cookies/USNs/change tracking.
- Handling of deleted objects and tombstones.
- Naming contexts and Global Catalog behavior.
- Replication across domain controllers.
- Behavior when cookies expire or servers fail over.

Other LDAP products may offer persistent search, changelogs, or custom plugins. **Never write one generic polling adapter assuming every server shares identical event semantics.**

## 9. Caching Group Memberships and Authorization

Caching groups is tempting because many requests inspect groups to build authorities. However, this data affects security:

```text
User Lan belongs to group app-readers
    -> cache effective groups
Admin removes Lan from group
    -> cache still holds app-readers
    -> application may continue allowing resource reads
```

### 9.1. Separate Profile Caching from Permission Caching

| Cache | Contents | Policy |
| --- | --- | --- |
| Person profile | Displayable UID, CN, email | TTL aligned with UI freshness |
| Direct group membership | Direct groups from `member`/`memberOf` | Shorter TTL than profiles; invalidate on group/user edits |
| Effective/nested membership | Group graph closure | Requires cache versioning/dependencies and explicit staleness bounds |
| Authorization decision | Principal + action + resource + policy | Avoid long caching; must support revocation and policy versioning |

A user's effective permissions also depend on tenant, resource, account status, policy version, and time. Caching a group list does not mean caching an "allow" decision safely.

### 9.2. Revocation Requires Its Own SLA

If policy requires revoking roles within 30 seconds, setting a 30-second group cache TTL alone is insufficient when:

- LDAP replicas lag by 45 seconds.
- An invalidation event drops.
- One node misses an event.
- Sessions/tokens already embed old authorities without revalidating.
- An authorization decision cache has a longer TTL than the group cache.

Account for the **entire permission path**: directory write → replication/change detection → event → cache eviction → session/token refresh → policy evaluation. If tokens embed roles until expiration, an LDAP cache TTL cannot revoke roles already signed inside the token.

### 9.3. Never Cache Passwords or Bind Outcomes as Long-Lived Auth Proof

Never store plaintext/hashed passwords, Bind credentials, or "password valid" flags in cache to bypass future logins. Authentication must obey policy and session lifecycles; credential rotation, lockouts, and disablement can occur anytime.

If caching account state, treat it as a **TTL-bounded read model** and never skip required checks during sensitive operations.

## 10. Race Conditions Between Cache Misses, LDAP Writes, and Puts

A subtle bug:

```text
T0: Request A cache miss
T1: A searches LDAP -> mail=old@example.org
T2: Request B modifies LDAP -> mail=new@example.org
T3: B evicts cache
T4: A puts stale result mail=old@example.org into cache
T5: Request C cache hit -> receives old mail
```

Here invalidation occurred, yet an older in-flight read completed afterward and **re-populated the cache with stale data**.

### 10.1. Ways to Reduce Races

- **Generation/version keys:** increment generation on every change; stale reads can only write under the generation they read from.
- **Write timestamps/versions:** attach versions to cached values; refuse overwriting newer versions with older ones when reliable versions exist.
- **Per-key locks / single-flight:** limit concurrent misses searching and putting simultaneously; still handle write races.
- **Ordered read/write eviction:** serialize reads and writes per key when strong ordering is needed.
- **Short TTL + reconciliation:** cap blast radius when full read/write locking is impractical.

Not every LDAP server supplies monotonic per-entry versions. `modifyTimestamp` can help, yet cannot be assumed unique, collision-free, or consistent across replicas. When using generations, the application/provisioning service can manage and synchronize them across instances.

### 10.2. Illustrative Cache Generation Pattern

One design:

```text
key = (directory, tenant, uid, generation)

On read:
    g = currentGeneration(directory, tenant, uid)
    value = cache.get(key + g)
    if miss -> Search LDAP -> put under key + g

On write/invalidation:
    increment generation
    all old generation keys are no longer accessed
```

This is a **design pattern**, not a built-in Spring Cache API. Generations must be shared across nodes or reliably broadcast; if each pod increments a local counter independently, other pods keep reading old generations.

## 11. Cache Invalidation on Rename, Move, or Delete

An entry:

```text
uid=lan,ou=people,dc=example,dc=org
```

is moved to:

```text
uid=lan,ou=contractors,dc=example,dc=org
```

If the cache contains keys:

```text
byUid(corp, vn, lan)
byDn(corp, uid=lan,ou=people,...)
byDn(corp, uid=lan,ou=contractors,...)
searchByOu(corp, people)
```

then invalidation must cover **old DN, new DN, UID lookups, and search result caches**. Evicting only the new DN key leaves stale entries under the old DN.

### 11.1. Use Stable IDs When Available

If the directory exposes a stable ID such as `entryUUID`, use it internally to link cache variants while maintaining index mappings:

```text
entryUUID -> current DN
entryUUID -> current UID
```

On rename/move:

1. Update ID → DN/UID mappings.
2. Evict old lookups.
3. Evict or rebuild profiles/search results tied to the old/new DN or OU.
4. Reconcile group references and membership caches.

Without a stable ID, rename events must carry both old and new DNs or identifiers sufficient to locate all affected keys.

### 11.2. Deletes and Negative Caches

When deleting an entry, evict positive caches immediately and consider a short negative cache. If delete events lag, peer nodes may still serve the old profile until TTL expires. If an entry is later recreated with the same UID, evict or expire old negative cache entries too.

Never confuse "entry not found" with "entry deleted" if Search was constrained by base/ACL or the directory errored.

## 12. Caching When LDAP Is Unavailable

Caching can keep certain features serving older data during brief directory outages, though this is a business policy decision:

| Use Case | Serve Stale Cache on LDAP Error? | Conditions |
| --- | --- | --- |
| Displaying names/emails on open pages | Possible | UI flags potentially stale data if needed |
| Rendering internal directory | Possible | Approved TTL/stale window |
| Password authentication | Never substitute cached results for Bind | Never cache credentials/auth proofs |
| Checking account disabled/locked | Usually no | Stale data may permit unauthorized access |
| Sensitive authorization decisions | Only with explicit fallback policy | Never default to allow when LDAP errors |
| Syncing data to external systems | Depends on contract | Must track checkpoints and completeness |

### 12.1. Stale-While-Revalidate

Some cache providers support asynchronous refresh or stale-while-revalidate via specific settings. Pattern:

1. Entries within the stale window are returned quickly.
2. A background task refreshes from LDAP.
3. On refresh success, replace value and reset timer.
4. On refresh failure, keep or drop the stale value per policy and metrics.

Do not assume Caffeine's `refreshAfterWrite` promises identical stale-while-revalidate semantics across providers: it has specific behavior (triggering refresh upon access after the refresh threshold) and requires an appropriate loader/config. Check your provider/version and test refresh failures.

### 12.2. Never Cache Errors as Data

Never do:

```java
try {
    return ldapReader.find(uid);
} catch (Exception ex) {
    return null; // and then caches null as NotFound
}
```

Distinguish:

- **Found:** Search succeeded and returned an entry.
- **NotFound:** Search succeeded with no matching entry in the defined scope.
- **Unavailable/Failure:** outcome could not be verified.
- **Partial:** incomplete results due to limits/referrals/paging.

Cache only states permitted by contract. Never cache partial results as complete lists.

## 13. End-to-End Example: Lookup Cache and Post-Update Eviction

### 13.1. Reader Without Credential Caching

```java
public interface PersonDirectoryReader {
    PersonSummary findByUid(
        String directoryId,
        String tenantId,
        String uid
    );
}
```

Implementations can use `LdapTemplate` or `PersonRepository`. Base DN, Bind principal, filters, and projections must be determined by configuration/use case; never accept raw bases/filters from cache keys or HTTP callers.

### 13.2. Namespace-Aware Cache Key

```java
public record PersonCacheKey(
    String directoryId,
    String tenantId,
    String uid
) {}
```

Construct the key after resolving tenant/directory from an **authenticated context**. If an API accepts `tenantId` in a request, verify caller authorization for that tenant before constructing the cache key. Never let callers switch tenants to read cached data.

### 13.3. Cached Reader

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class PersonLookupService {
    private final PersonDirectoryReader reader;

    public PersonLookupService(PersonDirectoryReader reader) {
        this.reader = reader;
    }

    @Cacheable(
        cacheNames = "ldap-person-by-key",
        key = "#p0",
        unless = "#result == null"
    )
    public PersonSummary find(PersonCacheKey key) {
        return reader.findByUid(
            key.directoryId(),
            key.tenantId(),
            key.uid()
        );
    }
}
```

This method must be invoked through the Spring proxy for the cache interceptor to run. To cache negative results, switch the return type to a wrapper with explicit semantics and a separate TTL configuration.

### 13.4. Writer Evicting Even on Uncertain Outcomes

```java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Service;

@Service
public class PersonProfileCommandService {
    private final PersonDirectoryWriter writer;
    private final CacheManager cacheManager;

    public PersonProfileCommandService(
            PersonDirectoryWriter writer,
            CacheManager cacheManager) {
        this.writer = writer;
        this.cacheManager = cacheManager;
    }

    public void changeEmail(PersonCacheKey key, String newEmail) {
        Cache cache = cacheManager.getCache("ldap-person-by-key");
        try {
            writer.replaceEmail(key, newEmail);
        } finally {
            if (cache != null) {
                cache.evict(key);
            }
        }
    }
}
```

This example handles **one profile cache key by UID**. If additional caches exist by DN, email search, group membership, or list results, the writer must evict dependent caches or emit an event carrying enough context for consumers.

If the writer can time out after LDAP committed the change, evicting in `finally` prevents this node from continuing to serve stale cached values. It does not replace verifying write outcomes and does not automatically invalidate caches on other nodes.

## 14. Configuring Multiple Caches with Different TTLs

Avoid applying a single TTL to every data category. For example, Caffeine can configure distinct caches:

```java
import java.time.Duration;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DirectoryCaches {
    @Bean
    CacheManager directoryCacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager();

        manager.registerCustomCache(
            "ldap-person-profile",
            Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofMinutes(3))
                .build()
        );

        manager.registerCustomCache(
            "ldap-person-not-found",
            Caffeine.newBuilder()
                .maximumSize(2_000)
                .expireAfterWrite(Duration.ofSeconds(10))
                .build()
        );

        manager.registerCustomCache(
            "ldap-group-membership",
            Caffeine.newBuilder()
                .maximumSize(5_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .build()
        );
        return manager;
    }
}
```

This example targets Caffeine versions supporting `registerCustomCache`; verify the API against your actual dependencies. One `CacheManager` can manage multiple cache names, each with its own TTL and capacity. A 30-second membership TTL is illustrative only; stricter revocation SLAs require invalidation/versioning and session/token controls rather than merely shrinking TTLs.

When using a distributed cache like Redis, TTL, serialization, eviction, and pub/sub follow different configurations. Never assume local Caffeine and a distributed cache share identical failure semantics or invalidation latency.

## 15. Observability: Measure Freshness, Not Just Cache Hits

A high cache hit rate does not prove data is fresh. A cache with a 99% hit rate serving disabled accounts as active is still broken.

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `cache_hit_total` / `cache_miss_total` | Hit/miss counts by cache name |
| `cache_eviction_total` | Entries evicted by writes, invalidation, or size bounds |
| `cache_expiration_total` | Entries expired by TTL |
| `ldap_search_duration` | Source read latency on miss/refresh |
| `ldap_search_error_total` | LDAP errors by cause category |
| `invalidation_lag_seconds` | Time from write/event until node processes invalidation |
| `cached_value_age_seconds` | Age of cached data when served, when reliable timestamps exist |
| `stale_response_total` | Responses served stale under policy |
| `negative_cache_hit_total` | Hits served from negative cache |
| `invalidation_event_lag` | Event lag from producer to consumer |

Example event log:

```json
{
  "event": "ldap_cache_invalidation",
  "directory_id": "corp-directory",
  "cache_name": "ldap-person-profile",
  "reason": "directory_write",
  "scope": "single_entry",
  "outcome": "evicted",
  "duration_ms": 4
}
```

This is application-defined telemetry. Never put UIDs, DNs, emails, entryUUIDs, high-cardinality tenant IDs, or raw LDAP filters into metric labels. When user-level correlation is needed, use access-controlled audit logs with an explicit retention policy.

### 15.1. Alerts Should Reflect SLAs

Examples:

- Invalidation lag exceeds the membership staleness budget.
- Cache hits serve data older than permitted thresholds.
- LDAP errors rise while cache hits mask a dependency outage.
- Negative cache hits spike right after provisioning.
- Cache size or evictions climb due to unbounded key cardinality.
- Consumer event lag rises or invalidation events land in dead-letter queues.

Do not alert solely on LDAP Search errors; prolonged stale caching can be an incident even while the directory itself is healthy.

## 16. Testing Caches and Change Reflection Windows

Tests must prove **caching cuts duplicate Searches**, **writes evict cached entries**, and **staleness stays within contract** under simulated conditions.

### 16.1. Core Test Matrix

| Test Case | Action | Verification Goal |
| --- | --- | --- |
| Cache miss | First UID lookup | Calls LDAP once, caches value |
| Cache hit | Repeat lookup for same key | No second LDAP Search |
| Namespace isolation | Same UID, different directory | Never serves wrong directory's value |
| Tenant isolation | Same UID, different tenant | No cross-tenant data leakage |
| Key normalization | UID per chosen matching rule | Key and LDAP lookup stay consistent |
| Positive expiry | Wait for TTL expiration | Re-searches LDAP and gets updated value |
| Negative cache | Repeated missing UID lookup | Optional short-TTL NotFound cache |
| Provision after negative | Create user after negative hit | Invalidation or short TTL makes user visible |
| LDAP timeout | Search throws timeout | Never caches fake NotFound |
| Partial Search | Size/time limit or referral | Never caches incomplete list as complete |
| Write success | Modify email succeeds | Evicts affected keys |
| Write timeout after commit | Server writes, response lost | Evicts key; read-back/reconcile before retry |
| Write rejected | ACL/schema denial | Cache is not updated to unwritten value |
| Rename | Change RDN | Evicts old/new keys and DN caches |
| Move | Change OU | Evicts search caches tied to old/new base |
| Delete | Delete entry | Evicts positive cache; negative cache per policy |
| Membership change | Add/remove group member | Evicts direct/effective membership caches |
| Account disable | Disable user | Cached active state cannot bypass policy |
| Multi-instance | Write on node A, read node B | Invalidation event or TTL meets SLA |
| Duplicate event | Consumer receives event twice | Idempotent eviction |
| Lost event | Producer dies after LDAP write | Reconciliation/TTL eventually recovers |
| Read/write race | Stale read puts after eviction | Generation/ordering prevents stale reinsertion or TTL bounds it |
| Cache outage | Distributed cache unavailable | Policy fallback without unbounded LDAP load |
| Cache stampede | Concurrent misses on same key | Single-flight / bounded load |
| Authorization | Stale membership cache | Privileges revoked within defined SLA |

### 16.2. Unit Testing with the Cache Abstraction

Service behavior can be tested with a test cache manager:

```java
import org.junit.jupiter.api.Test;
import org.springframework.cache.CacheManager;
import org.springframework.cache.concurrent.ConcurrentMapCacheManager;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class PersonLookupCacheTest {
    @Test
    void repeatedLookupUsesCachedValue() {
        PersonDirectoryReader reader =
            mock(PersonDirectoryReader.class);
        CacheManager cacheManager =
            new ConcurrentMapCacheManager("ldap-person-by-key");

        // In a real Spring test, enable the cache proxy/AOP
        // and inject the proxied PersonLookupService.
        PersonCacheKey key =
            new PersonCacheKey("corp", "vn", "lan");
        PersonSummary expected =
            new PersonSummary("lan", "Lan Nguyen",
                "lan@example.org", "uid=lan,ou=people,dc=example,dc=org");

        when(reader.findByUid("corp", "vn", "lan"))
            .thenReturn(expected);

        // Call the service proxy twice; verify reader is invoked only once.
        // CacheManager must be wired with the Spring Cache interceptor.
    }
}
```

This is an **illustrative skeleton**, not a standalone runnable test: configure a Spring test context, `@EnableCaching`, the proxied service bean, and the cache manager. `ConcurrentMapCacheManager` does not simulate Caffeine TTLs; use a real provider or supported fake ticker/clock to test expiration deterministically without long `Thread.sleep` calls.

### 16.3. Integration Testing with an LDAP Directory

An integration test should:

1. Seed a person entry in the test directory.
2. Call the cached service once and verify Search executes.
3. Call it a second time with the same key and verify cache hit.
4. Update `mail` in LDAP via the writer.
5. Run invalidation via the production path.
6. Call lookup again and confirm the new email is returned.
7. Verify cache keys for other tenants/directories remain unaffected.
8. Test rename/move/delete and membership changes per designed dependencies.

Do not assert only on the new DTO; run a direct LDAP Search or independent adapter to confirm the true source changed. A mocked writer cannot prove the LDAP server applied the Modify.

### 16.4. Multi-Instance Testing

If production runs multiple pods:

- Run two application contexts with separate local caches or sharing the distributed cache matching production topology.
- Write to LDAP via instance A.
- Emit the invalidation event.
- Verify instance B evicts the key and subsequent reads return updated data.
- Test duplicate events, delayed events, out-of-order events, broker disconnects, and consumer restarts.
- Verify TTL/reconciliation recovers when an event is lost.

Testing one JVM with one local cache does not prove cross-pod invalidation works.

## 17. Common Design Mistakes

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Cache key is just UID | Mixes directories/tenants | Composite key with namespace |
| Lowercasing all DNs/UIDs | Merges non-equivalent identities | Normalize per schema/matching rules |
| Caching raw mutable entities | One request mutating an object affects others | Cache immutable DTOs |
| Caching null/errors as NotFound | Directory outage creates negative cache entries | Separate NotFound from Failure/Partial |
| Long TTL for memberships | Privilege revocation lags | Short TTL, invalidation, and policy |
| Evicting only on writing node | Peer nodes keep serving stale data | Distributed cache / pub-sub / reconciliation |
| Treating `modifyTimestamp` as complete CDC | Misses deletes/renames/replication | Sync protocol / change tracking + reconciliation |
| `@CacheEvict` only on success when timeout leaves outcome unknown | Cache holds old value though server wrote | Evict in `finally` / on unknown outcome + read-back |
| Stale read puts after eviction | Stale value re-enters cache | Generations/versions/per-key ordering |
| Caching every arbitrary Search filter | Hard invalidation, key explosion | Cache specific use cases with bounded keys |
| Caching authorization decisions long-term | Revoked rights persist | Revalidate, version, revoke |
| Using cache on TLS/Bind failure for auth | Bypasses credential verification | Never cache authentication proofs |
| Always serving stale data on LDAP errors | Masks dependency outages and revocations | Data-specific stale policy |
| Not measuring invalidation lag | Unknown whether freshness SLA holds | Metrics and alerts tied to staleness budget |

## 18. LDAP Cache Design Checklist

1. **Select data to cache:** profile DTOs, DN lookups, group memberships, or account state.
2. **Never cache secrets:** passwords, Bind credentials, password hashes, or auth proofs.
3. **Design composite keys:** directory, tenant, namespace, and identifier; never lowercase arbitrarily.
4. **Cache immutable DTOs:** avoid sharing mutable entities/LDAP Attributes.
5. **Separate Found/NotFound/Failure/Partial:** cache only verified outcomes.
6. **Set TTLs from staleness budgets:** UI data and authorization data have different demands.
7. **Evict after writes:** including uncertain outcomes, renames/moves/deletes, and dependent caches.
8. **Sync across instances:** distributed cache, invalidation events, or short TTL with reconciliation.
9. **Track external changes:** provisioning events or server-supported directory change tracking.
10. **Do not treat `modifyTimestamp` as CDC:** handle deletes, renames, paging, and replication.
11. **Protect membership/authorization:** align TTL, tokens/sessions, and revocation policies.
12. **Handle races:** stale reads putting after eviction, duplicate/delayed events, write timeouts.
13. **Bound load:** max size, TTL, single-flight, timeouts, and concurrency limits.
14. **Observe freshness:** hit rate, cached value age, invalidation lag, stale responses.
15. **Test realistic topology:** matching provider, server, ACLs, and instance count as production.

## 19. Self-Check Questions

1. **How does cache-aside work?** Check cache first; on miss, Search LDAP, map DTO, and store in cache with TTL.
2. **Does a high cache hit rate prove data is fresh?** No. Measure cached value age and invalidation lag.
3. **Why can a UID-only key be wrong?** UIDs can collide across directories/tenants/OUs or vary by namespace.
4. **Should all UIDs and DNs be lowercased for cache keys?** No. Follow verified matching rules and identity conventions.
5. **How do positive and negative caching differ?** Positive caches found entries; negative caches confirmed NotFound results.
6. **Should an LDAP timeout be cached as NotFound?** No. A timeout is a failure, not a successful Search with zero entries.
7. **Does a two-minute TTL guarantee data is never more than two minutes stale?** No, if replica lag, delayed/lost invalidation, or refreshes from lagging replicas occur.
8. **Does `@Cacheable` automatically cache an internal method called via self-invocation?** Usually not, because it bypasses the proxy so the interceptor does not run.
9. **Why must the cache be evicted after an LDAP Modify?** The cache does not automatically know the entry changed.
10. **Why is evicting in `finally` helpful on timeouts?** The server may have applied the write while the client lost the response; clearing stale cache forces the next read to check again.
11. **Does evicting a local cache on node A clear node B's cache?** No, unless using a shared cache or an invalidation event mechanism.
12. **Can `modifyTimestamp` serve as a complete event stream?** No. It does not handle deletes, renames, paging, timestamp collisions, or replication by itself.
13. **Do all LDAP servers support RFC 4533?** No; it is an extension requiring verification of supported controls and implementation.
14. **Is AD DirSync equivalent to RFC 4533?** No. It is an Active Directory-specific sync mechanism.
15. **Why shouldn't authorization decisions be cached long-term?** Membership, account state, policies, and resources change; revoked access could persist.
16. **What problem does a stale read putting after invalidation cause?** Stale data re-enters the cache; use generations/versions or ordering.
17. **What risk comes with caching mutable DTOs?** One request mutating an object affects other requests sharing that reference.
18. **When can stale cache entries be returned during an LDAP outage?** Only when policy permits for that data type; never use stale data to bypass authentication or grant sensitive permissions.
19. **How do you test multi-pod invalidation?** Run multiple cache instances/contexts, write on one node, emit the event, and confirm peer nodes evict; also test event delays/losses.
20. **Does testing only with mocked repositories prove LDAP caching works?** No. You must test caching behavior and integration against a real directory.

**Takeaway:** An LDAP cache is a time-bounded copy, so your design must answer **what is cached, which namespace keys cover, how stale data may get, and who invalidates on change**. Spring Cache/Caffeine helps implement cache-aside and TTLs, yet does not automatically detect directory edits, synchronize local caches across pods, or turn `modifyTimestamp` into CDC. Cache minimal DTOs, separate NotFound from errors/partial results, evict on writes including uncertain outcomes, coordinate invalidation across instances, and enforce stricter policies for memberships, account state, and authorization. Measure cached value age and invalidation lag, then test against the real LDAP server and app topology to prove change reflection windows meet business requirements.

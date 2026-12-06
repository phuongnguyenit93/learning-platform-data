# Using Versions or Freshness Checks When Reading L1

> **Module:** DATA_CACHING · **Chapter:** Multilevel Caching
>
> In a system with **per-JVM Caffeine L1** and **shared Redis L2**, L1 hits return very fast. Yet this advantage brings a risk: **L1 bypasses Redis and can return stale data even when L2 or the database holds a newer version**. This lesson covers using revisions/versions, read-path freshness checks at L1, and copy trust limits, while accurately weighing trade-offs across latency, source load, memory, and consistency.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe stale-read risks when **L1 cache hits bypass L2**, and what Redis `DEL`, TTLs, and replication do not guarantee on their own.
2. Distinguish **data revision**, **cache key/schema version**, **epoch/generation**, and **timestamps** when evaluating freshness.
3. Compare hard TTLs, push invalidation, **L1 read-time version checks**, versioned keys, and cache bypass for operations needing live state.
4. Design reliable revision providers, handle post-commit events, avoid version regressions, and define true achievable consistency scopes.
5. Implement Java/Spring read flows combining Caffeine L1, Redis L2, and a DB source; quantify the cost of a Redis round trip on every L1 hit.
6. Identify check-to-return races, stale loader fills, replica lag, cache stampedes, and failure modes when version keys vanish.
7. Test and monitor freshness, read-your-writes, Redis/DB load, per-tier hit rates, and p95/p99 to pick the right policy.

## 2. Why Can an L1 Hit Be Wrong Even After L2 Updates?

Suppose an app runs across three pods, each caching `ProductCard` in Caffeine, with Redis L2 and an authoritative DB primary:

~~~text
                       DB primary (revision 12)
                             ▲
                             |
                  Redis L2 (revision 12)
                     ▲        ▲
                     |        |
            Pod A Caffeine   Pod B Caffeine
             revision 11      revision 12
                  ▲                ▲
             Client A           Client B
~~~

When Pod A holds `revision=11` and serves a `GET` via Caffeine hit, it **never touches Redis**. Redis holding revision 12 cannot alert Pod A that L1 is stale. Thus:

- L2 updates or invalidations **do not automatically update every pod's L1**.
- Redis TTL **does not bound Caffeine entry age** if L1 maintains an independent TTL.
- High L1 hit rates can coincide with low latency **and** severe data staleness.
- After a commit, one pod's read path can return the new revision while another pod returns the old one.

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as DB Primary
    participant R as Redis L2
    participant A as Pod A L1
    participant B as Pod B L1
    participant U as Client
    Note over A,B: Both initially hold rev 11
    W->>D: UPDATE -> COMMIT rev 12
    W->>R: DEL dataKey or refresh rev 12
    R-->>W: ACK
    U->>A: GET product
    A-->>U: L1 Hit, rev 11
    U->>B: GET product
    B-->>U: May hit rev 12
    Note over A,R: No automatic L1 synchronization
~~~

**Separate two questions:** (1) *which version* produced the cached entry? (2) *is that version still allowed to be served* at read time? Storing the revision in the value answers only the first question.

## 3. Types of "Version" That Must Never Be Confused

| Type | Example | What Is It Used For? | What It Does Not Prove |
| --- | --- | --- | --- |
| **Source/data revision** | `productId=982, revision=42` | Compares **business** versions of an aggregate/entity | Current authoritative revision if inspected only inside cache |
| **Cache key version** | `product-card:v3:tenant:42:id:982` | Switches namespaces when changing key format/cache contract | Whether the DB has newer data |
| **Serialization/schema version** | `schemaVersion=2` in DTO | Selects serialization/deserialization format across rolling deploys | Whether business content is up to date |
| **Epoch/generation** | `catalogEpoch=18` | Invalidates a **group** of keys when a dataset generation shifts | Which key in the group has latest payload if epoch updates lag |
| **Source updatedAt** | `2026-12-05T02:10:00Z` | Records when source changed, aiding audits | Clock sync across hosts or whether cache is stale |
| **ObservedAt/fetchedAt** | `10:02:03` | Bounds **age since source observation** | Whether a newer commit happened right after observation |

**Revision recommendation:** for each entity, use a revision incremented/defined unambiguously at the source. If revisions increase monotonically within one aggregate, `42 > 41` is meaningful. Never compare revisions across unrelated entities or incompatible epochs as a global order.

If IDs can be DELETEd and re-CREATEd, handle **identity generations/tombstones**. Resetting revision back to 1 after reaching 50 can fool caches or consumers into treating old values as "newer." Use epochs per ID lifecycle, monotonically scoped versions, or non-reused IDs depending on domain rules.

### Observable Value Envelope

~~~json
{
  "schemaVersion": 2,
  "tenantId": 42,
  "productId": 982,
  "dataRevision": 42,
  "sourceObservedAt": "2026-12-05T02:10:03Z",
  "displayName": "Engineering Notebook",
  "displayPrice": "120000"
}
~~~

`dataRevision` provides the number to compare; to decide whether to serve it, the read path **still needs the minimum/current revision** from reliable metadata or a bounded TTL/invalidation contract.

## 4. Strategies for Controlling L1 Freshness

| Strategy | On L1 Hit | Benefits | Main Limitations |
| --- | --- | --- | --- |
| **Hard L1 TTL** | Serve if unexpired | Zero Redis calls on hit; ultra-fast | Stale up to TTL; source/replica lag extends skew |
| **Push invalidation** | Serve unless invalidated | Cheap local hits; actively shrinks staleness | Events can lag/drop; offline pods miss; stale-fill races |
| **Pull version on every L1 hit** | GET current revision/epoch from Redis/source and compare | Detects mismatches immediately **once metadata updates** | Adds a network call to every hit; metadata lag/timeouts remain |
| **Periodic pull / check interval** | Trust L1 within check window; revalidate on expiry | Cuts Redis traffic vs. per-hit checks | Adds stale window = check interval + metadata lag |
| **Versioned / epoch keys** | Resolve active revision/epoch, then query versioned L1 key | Old values cannot overwrite **same key** as new version | Needs reliable active version source; old versions consume RAM until cleaned |
| **Bypass L1/L2 on critical paths** | Query/check authoritative source directly | Fits strict consistency operations | Higher read cost; transactions/conditional updates still needed |

No single strategy fits every API. Product display cards may allow tens of seconds of staleness, while revoked permissions or checkout inventory checks usually require authoritative verification instead of trusting L1 hits.

### A Warning About "Check on Read"

**L1 revision == Redis current revision** only proves **two stores agree on one revision number**. It **does not prove** Redis holds the latest DB primary revision. If outbox workers lag or Redis metadata has not updated yet, L1 revision 41 matches Redis revision 41 even though the DB committed 42.

Version checks must therefore come with metadata update SLAs and clear failure policies. If you genuinely need every read to reflect every commit instantaneously, an out-of-band Redis GET outside the DB transaction cannot deliver that guarantee.

## 5. Lifecycle of an L1 Read with Revision Checks

Controlled flow:

1. Authenticate and authorize; normalize key across tenant, locale, projection, and schema.
2. Fetch L1 entry (if present) with its source revision and observation metadata.
3. Per policy, **inspect current revision** from the appropriate metadata store.
4. If metadata is **trustworthy**, revisions match, and entry is within hard age: return L1.
5. On mismatch, evict/skip stale L1; query L2 with revision checks.
6. If L2 is absent or fails checks, load authoritative source, build versioned DTO, and write caches safely.
7. If metadata is unavailable, **never assume a match**. Fall back per freshness contract: read source, allow bounded staleness, or error.

~~~mermaid
flowchart TD
    A["Auth + canonical key"] --> B["GET Caffeine L1"]
    B --> C{"L1 entry present?"}
    C -->|Yes| D["Check revision/epoch per policy"]
    D --> E{"Metadata trusted, revision matches, hard age ok?"}
    E -->|Yes| F["Return L1"]
    E -->|No| G["Skip or evict stale L1"]
    C -->|No| G
    G --> H["GET Redis L2"]
    H --> I{"L2 valid for required revision?"}
    I -->|Yes| J["Populate L1 with right version"]
    I -->|No| K["Load fresh source + single-flight"]
    K --> L["Write L2 and L1 with guards"]
    L --> M["Return valid result"]
    J --> M
~~~

This flowchart shows the design intent; for metadata failures, implement dedicated fallback branches matching your staleness budget. Never quietly downgrade "cannot read revision" into "accept stale value" on freshness-critical APIs.

## 6. Where Should Reference Revisions Come From?

A dangerous anti-pattern is reading the revision from the L1 entry itself and comparing it against itself—always true, zero staleness detection. Use an **independent reference**:

| Reference Store | Advantages | Risks / Latency |
| --- | --- | --- |
| **DB primary** | Closest to source of truth | Every L1 hit calls DB; isolation level still governs visibility |
| **Read replica** | Offloads primary | Replication lag; version may trail commits |
| **Redis current-revision key** updated post-commit | Lighter GET than full DB query; shared across pods | Post-commit events can lag/drop; Redis eviction/expiry or failover can lose state |
| **Pub/Sub invalidation + L1 epoch** | L1 hits stay completely local; low cost | Disconnected subscribers miss messages; needs replay/reconciliation and hard expiry |
| **Kafka/CDC/outbox offset or epoch** | Retained history and recovery if structured well | Consumer lag, ordering, per-pod apply tracking, ops cost |
| **Client/session revision token** | Enables read-your-writes if signed/validated and scoped | Client knows only its own commits, not other writers' |

In this lesson, `knownRevision` means the **minimum revision published to readers by a trusted source**. It is not necessarily the latest DB commit if events have not reached Redis yet. When revisions increase monotonically per entity without resets:

~~~text
cached.dataRevision < knownRevision  => cache is definitely stale per metadata
cached.dataRevision = knownRevision  => cache matches known watermark
cached.dataRevision > knownRevision  => cache may reflect a newer load than feed
                                     (verify provenance/read source)
~~~

If `knownRevision` is a **known minimum floor** rather than exact current revision, `cachedRevision >= knownRevision` can be safe under those assumptions. When metadata publishes exact current revisions, equality may be required. Never compare numbers across unordered versions, distinct epochs, or different aggregates.

### Requirements for a Reliable Version Feed

- **Update post-DB-commit**; never publish revisions from transactions that later roll back.
- **Never regress** when revision 42 arrives before 41. Use atomic per-key max/CAS updates within the same lineage.
- **Never lose update intent on crash**: consider outbox/CDC with retries and backlog monitoring.
- **Never interpret a missing key as revision 0** and accept stale L1 entries. Keys can be evicted, deleted, or lost in Redis failover.
- **Define rules for DELETE, tombstones, ID reuse, migrations, and revision resets.**
- **Scope independently by tenant/aggregate** and never confuse source revisions with schema/key versions.

If these guarantees cannot be upheld, classify the version feed as a **best-effort convergence optimization**, not linearizable read proof.

## 7. Write Path: DB Commit, Version Feed Update, Then L1 Convergence

A typical architecture pairs the DB with a transactional outbox:

~~~mermaid
sequenceDiagram
    participant W as Write API
    participant D as DB Primary
    participant O as Outbox worker
    participant R as Redis revision feed + L2
    participant L as Caffeine L1
    W->>D: BEGIN; UPDATE rev 42; INSERT outbox; COMMIT
    D-->>W: Commit OK
    Note over D,R: Window where metadata still shows rev 41
    O->>D: Read committed event rev 42
    D-->>O: ProductChanged rev 42
    O->>R: Advance minRevision to 42 (non-regressive)
    O->>R: Invalidate old L2 snapshot
    O-->>L: Publish invalidation hint (optional)
    Note over R,L: Read-path rev checks will catch L1 rev 41
~~~

**Source writes and Redis writes do not share a transaction.** The outbox records event intent inside the DB transaction, while Redis updates asynchronously after commit. If workers lag, L1 can still match stale Redis revisions despite newer DB commits; hard TTLs and monitoring add bounds where appropriate.

### 7.1. Order of Updating Versions vs. L2

If a worker updates the Redis revision before deleting old L2 data, readers see an L1 mismatch and hit L2; unless **L2's revision is also checked**, they will re-promote stale data back into L1. Thus readers must check revisions **at both L1 and L2** before using values.

If the worker deletes L2 first and updates the version second, a reader hitting an L2 miss can load stale data from a lagging replica and write it into L2 right before the new version arrives. Subsequent metadata checks catch and reject that stale snapshot.

No sequence of two independent Redis commands turns the DB, metadata, L2, and L1s into **one distributed transaction**. Redis Lua/transactions can coordinate state **within Redis**, yet gaps with the DB and concurrent load/commit ordering still require handling.

### 7.2. Stopping Old Events from Overwriting Newer Versions

For the same product:

~~~text
Event E42 -> Redis knownRevision = 42
Late event E41 arrives

Wrong: SET knownRevision = 41
Right for monotonic revisions: keep max(42, 41) = 42
~~~

Conditional updates keeping only larger values must execute **atomically** (e.g., via a Redis script, not separate `GET`/`SET` calls across racing workers). Define semantics for DELETE/re-CREATE too; **numeric max** fails if revisions reset.

Version feeds may require dedicated tombstones or retention. When `minRevision` is evicted or expired, treat metadata as **unknown** and trigger defined fallbacks—never accept stale caches just because the version marker disappeared.

## 8. Trade-Off of Checking Versions on Every L1 Hit

Caffeine L1's speed comes from JVM RAM lookups. Calling Redis `GET knownRevision` before returning every hit stops the read path from being local:

~~~text
No version check:
    request -> Caffeine L1 hit -> return

Per-hit check:
    request -> Caffeine L1 hit -> network Redis GET revision
            -> compare -> return
~~~

| Approach | Cost on L1 Hit | Expected Freshness Once Metadata Catches Up |
| --- | --- | --- |
| TTL-only | Local RAM lookup | Stale up to hard TTL |
| Reliable push invalidation within scope | Local RAM + background event handling | Converges at event latency; needs missed-event recovery |
| Check Redis on every hit | At least one Redis RTT | Detects mismatch immediately once Redis updates |
| Check Redis every 5s / every K requests | Mostly local RAM, periodic Redis calls | Unchecked window up to check period + metadata lag |
| Version from request/session token | Local RAM if token present and trusted | Only aware of commits reflected in token |
| Bypass cache | Higher source cost | Depends on source transaction and consistency |

**Optimization trade-off to measure:** with a 95% L1 hit rate, calling Redis `GET revision` on **every request** hits Redis at nearly 100% of API traffic, even though DB reads fell. That raises network dependency, p99 latency, and blast radius during Redis outages. Where sub-millisecond reads matter, weigh **push invalidation + periodic validation/hard TTL** against per-hit pulls.

### 8.1. Estimating Check Load

Suppose an API serves 10,000 req/s with a 90% L1 hit rate:

~~~text
L1 hits per second = 10,000 × 90% = 9,000

Check Redis revision on every L1 hit:
    at least ~9,000 GET revision/sec for L1 hits alone

If checking once every 5 seconds per hot key:
    GET revision count depends on active key count and check coalescing,
    CANNOT be derived solely from total RPS.
~~~

Illustrative figures exclude L1 misses, L2 GETs, retries, pooling, replication, and parallel metadata fetches. Time-based revalidation slashes load when many requests hit few hot keys, yet millions of low-repeat keys still burn metadata RAM and lookups.

### 8.2. Stale Window with Periodic Checks

Suppose each L1 key checks metadata at most once every 5s, the metadata feed converges within at most 4s **when bounded**, and no other races intervene. Worst-case staleness could reach:

~~~text
knownRevision propagation lag (4s)
+ L1 revalidation interval (5s)
≈ 9 seconds after commit, before factoring races/clock skew/replicas
~~~

This is a **conditional budget model**, not proof of a hard upper bound. If outbox events drop, workers stall, or checks hit lagging Redis replicas, metadata propagation **loses its 4s bound**. Even when L1 loads right after a check, enforce hard TTLs from load time alongside reconciliation and cross-tier age limits.

## 9. Java Example: Checking Revision Before Serving L1

This example illustrates a **read path** for cacheable product cards. Assumptions:

- DB primary is authoritative; every `ProductCard` carries a `dataRevision` monotonic over the aggregate lifecycle.
- A **Redis version feed** maintained post-commit by an outbox tracks known `minRevision` per product.
- L1 uses Caffeine; L2 uses Redis storing DTOs with revision and observation time.
- When **metadata is untrusted** (e.g., Redis down or revision key missing), this read path **bypasses cache and reads primary**. That favors freshness and is not mandatory for all domains.

### 9.1. Data Types and Dependency Contracts

~~~java
// ProductKey.java
public record ProductKey(long tenantId, long productId) {}

// ProductCard.java
public record ProductCard(
        long tenantId,
        long productId,
        long dataRevision,
        String title) {}

// CachedCard.java
import java.time.Instant;
public record CachedCard(ProductCard card, Instant sourceObservedAt) {}
~~~

In Java, each `public` type belongs in its own matching file; these are three illustrative snippets. The interfaces below decouple revision lookup, Redis L2, and the DB:

~~~java
// Dependency contracts; application must implement and configure.
interface RevisionFeed {
    java.util.OptionalLong minRevision(ProductKey key);
}

interface L2CardStore {
    java.util.Optional<CachedCard> find(ProductKey key);

    // Write only without lowering the published revision in Redis.
    // Must check/write atomically to uphold this guarantee.
    void putIfRevisionAllowed(ProductKey key, CachedCard candidate);
}

interface ProductSource {
    ProductCard loadFromPrimary(ProductKey key);
}
~~~

`L2CardStore.putIfRevisionAllowed` is a **desired contract**, not a built-in `RedisCacheManager` method. A Redis implementation must define fencing/revision sources and atomic Redis updates to prevent regressions—and it still **does not synchronize atomically with DB primary**.

### 9.2. Version-Checking Service Across Both Tiers

~~~java
// VersionAwareProductReader.java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;
import java.util.OptionalLong;

public final class VersionAwareProductReader {
    private static final Duration MAX_L1_AGE =
            Duration.ofSeconds(30);

    private final Cache<ProductKey, CachedCard> l1 =
            Caffeine.newBuilder()
                    .maximumSize(20_000)
                    .expireAfterWrite(MAX_L1_AGE)
                    .recordStats()
                    .build();

    private final RevisionFeed revisions;
    private final L2CardStore l2;
    private final ProductSource source;
    private final Clock clock;

    public VersionAwareProductReader(
            RevisionFeed revisions,
            L2CardStore l2,
            ProductSource source,
            Clock clock) {
        this.revisions = revisions;
        this.l2 = l2;
        this.source = source;
        this.clock = clock;
    }

    public ProductCard read(ProductKey key) {
        // Principal authenticated, tenant & permissions checked at boundary.
        // minRevision() may throw if Redis is unavailable.
        OptionalLong required = revisions.minRevision(key);
        if (required.isEmpty()) {
            return source.loadFromPrimary(key); // Do not trust L1/L2.
        }

        long minRevision = required.getAsLong();
        CachedCard local = l1.getIfPresent(key);
        if (isUsable(local, key, minRevision)) {
            return local.card();
        }

        l1.invalidate(key);
        Optional<CachedCard> remote = l2.find(key);
        if (remote.isPresent()
                && isUsable(remote.get(), key, minRevision)) {
            l1.put(key, remote.get());
            return remote.get().card();
        }

        ProductCard fresh = source.loadFromPrimary(key);
        if (fresh.dataRevision() < minRevision) {
            // Primary/routing problem or feed lineage mismatch.
            throw new IllegalStateException("Source behind known revision");
        }

        CachedCard candidate = new CachedCard(fresh, clock.instant());
        // Re-check to narrow window for publishing an already-stale flight.
        OptionalLong afterLoad = revisions.minRevision(key);
        if (afterLoad.isPresent()
                && fresh.dataRevision() >= afterLoad.getAsLong()) {
            l2.putIfRevisionAllowed(key, candidate);
            l1.put(key, candidate);
        }
        return fresh; // Primary snapshot at load time.
    }

    private boolean isUsable(
            CachedCard entry, ProductKey key, long minRevision) {
        if (entry == null) return false;
        ProductCard card = entry.card();
        if (card.tenantId() != key.tenantId()
                || card.productId() != key.productId()) return false;
        if (card.dataRevision() < minRevision) return false;
        Instant hardExpiry = entry.sourceObservedAt()
                .plus(MAX_L1_AGE);
        return !clock.instant().isAfter(hardExpiry);
    }
}
~~~

This is a **bounded teaching example**, not a linearizability-certified implementation. `>= minRevision` assumes monotonic revisions and that the feed tracks **known minimum floors**; if the feed publishes **exact** current versions, adjust checks accordingly. It also omits `NotFound`/DELETE/tombstones, timeouts, serializers, Redis error handling, metrics, atomic version updates, and multi-node invalidations—all needed in production.

Specifically, the second check **still leaves a gap** between `afterLoad` and `l1.put`: a writer can commit right between check and put. Strictly preventing stale writes requires **revision fencing/epochs, stronger sync protocols, or source-only reads** on critical paths. Never advertise this pattern as "never stale."

### 9.3. Minimal Redis Version Feed with StringRedisTemplate

~~~java
// RedisRevisionFeed.java
import java.util.OptionalLong;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisRevisionFeed implements RevisionFeed {
    private final StringRedisTemplate redis;

    public RedisRevisionFeed(StringRedisTemplate redis) {
        this.redis = redis;
    }

    @Override
    public OptionalLong minRevision(ProductKey key) {
        String redisKey = "meta:product:minrev:tenant:"
                + key.tenantId() + ":id:" + key.productId();
        String value = redis.opsForValue().get(redisKey);
        if (value == null) return OptionalLong.empty();
        return OptionalLong.of(Long.parseLong(value));
    }
}
~~~

`OptionalLong.empty()` means **metadata absent**, not revision 0. Redis connection failures throw client/framework exceptions; at the service boundary, choose **fail closed**, primary read, or bounded stale if permitted. Never catch all exceptions and return `OptionalLong.of(0)`, which would abruptly validate stale L1 entries.

**Availability note:** querying Redis metadata on every request (even on L1 hits) illustrates version-feed correctness yet may be too expensive. Measure check frequency, push invalidation, or versioned keys before choosing.

## 10. Using Versioned Keys to Isolate Data Generations in L1

Instead of storing one `product:982` key and comparing value revisions, embed revision directly in the cache key:

~~~text
L1:
  product-card:v3:tenant:42:id:982:rev:41 -> ProductCard(rev=41)
  product-card:v3:tenant:42:id:982:rev:42 -> ProductCard(rev=42)

Current revision metadata:
  meta:product:tenant:42:id:982 -> 42
~~~

Read path:

1. Obtain `requiredRevision` from a trusted version source per contract.
2. Build the key containing that revision.
3. If L1 holds that revision's entry, return after checking scope/hard age.
4. On miss, query L2 or source, **caching only under the key matching the loaded content's revision**.
5. Expire/evict old revision keys via TTL; never let them accumulate indefinitely.

Big advantage: a leader loading revision 41 **cannot overwrite revision 42's entry because their keys differ**. Still, if a reader gets `requiredRevision=41` due to metadata lag, it still reads version 41. Versioned keys prevent **same-key overwrites**, not stale current-revision feeds.

### 10.1. Spring Cache with Explicit Revision Parameter

This pattern splits fetching current version and caching by version into two beans, highlighting that **revision must be part of the cache key**.

~~~java
// RevisionScopedCardLoader.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class RevisionScopedCardLoader {
    private final ProductSource source;

    public RevisionScopedCardLoader(ProductSource source) {
        this.source = source;
    }

    @Cacheable(
        cacheNames = "cardsByRevision",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':rev:' + #p1",
        sync = true
    )
    public ProductCard load(ProductKey key, long requiredRevision) {
        ProductCard fromPrimary = source.loadFromPrimary(key);
        if (fromPrimary.dataRevision() != requiredRevision) {
            // Never store a mismatched revision under the chosen key.
            throw new IllegalStateException("Revision changed; retry routing");
        }
        return fromPrimary;
    }
}
~~~

~~~java
// ProductCardFacade.java
import org.springframework.stereotype.Service;

@Service
public class ProductCardFacade {
    private final RevisionFeed revisions;
    private final RevisionScopedCardLoader loader;
    private final ProductSource source;

    public ProductCardFacade(
            RevisionFeed revisions,
            RevisionScopedCardLoader loader,
            ProductSource source) {
        this.revisions = revisions;
        this.loader = loader;
        this.source = source;
    }

    public ProductCard read(ProductKey key) {
        var version = revisions.minRevision(key);
        if (version.isEmpty()) return source.loadFromPrimary(key);
        return loader.load(key, version.getAsLong());
    }
}
~~~

Technical note: `loader.load(...)` is called **from another bean through the Spring proxy**, because self-invocation bypasses `@Cacheable` in proxy mode. Enable `@EnableCaching`, configure Caffeine `CacheManager` for L1, and set timeouts/TTL/`maximumSize`. `sync=true` reduces duplicate same-key loads **where supported by the provider**, without creating distributed single-flight across JVMs.

**Trade-off:** if the version feed trails the DB (`requiredRevision=41` while primary moved to 42), the method throws. Production needs bounded retries, reliable revision synchronization, or cache bypass returning the primary snapshot—never infinite retries. Even while caching `rev:42`, old `rev:41` keys still need TTL/eviction to free RAM.

### 10.2. When to Use Epochs Instead of Per-ID Revisions?

When a catalog batch mutates **thousands of derived keys**, invalidating each key individually is costly and error-prone. An option is a **per-tenant or query-group epoch**:

~~~text
meta:catalog-epoch:tenant:42           = 19
L1 key: catalog-card:v3:tenant:42:epoch:19:product:982
L1 key: catalog-search:v3:tenant:42:epoch:19:filter:{digest}
~~~

When source data in that catalog scope changes, increment the trusted epoch; subsequent requests query the new epoch key. That retires old cache entries by **generation**, at some cost:

- A tiny update invalidates the whole epoch, causing cold misses and source load spikes.
- Old-epoch keys occupy RAM until TTL/eviction removes them.
- Readers must learn the new epoch; lagging feeds leave readers on old epochs.
- If the epoch lives only in Redis and is lost, never reset to 0 and collide with unexpired old keys.
- Scope epochs tightly to tenant, locale, view type, or dependency group; avoid global bumps for minor changes.

Use coarse epochs only when multi-key invalidation is a verified bottleneck and post-bump source loads are budgeted.

## 11. Races Still Exist Around Revision Check Timing

Checking revisions does not put cache GETs inside a DB transaction.

### 11.1. Writer Commits Between Check and Return

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant V as Redis revision feed
    participant L as Caffeine L1
    participant W as Writer
    participant D as DB Primary
    R->>V: GET minRevision
    V-->>R: 41
    R->>L: GET card
    L-->>R: rev 41
    W->>D: COMMIT revision 42
    R-->>R: Revision matches 41 read earlier
    R-->>R: Return card revision 41
    Note over R,D: Stale version can be served after commit 42
~~~

This is a **time-of-check-to-time-of-use (TOCTOU) race**. Even if Redis metadata updated instantaneously on commit, the reader fetched 41 beforehand. Re-checking right before returning only shifts the race window; it never makes independent systems an atomic snapshot.

If the API only promises *bounded staleness*, manage this via metadata propagation bounds, revalidation intervals, and hard expiry, testing with barriers. If business logic must decide based on state **at transaction commit time**, enforce conditions inside a source transaction/conditional update—never from an L1 snapshot.

### 11.2. Old Reader Repopulates L1/L2 After Writer Invalidates

~~~mermaid
sequenceDiagram
    participant R as Reader leader
    participant D as DB Primary
    participant W as Writer
    participant C as Redis L2
    participant L as Caffeine L1
    R->>C: GET card -> miss
    R->>D: SELECT card -> rev 41
    W->>D: COMMIT rev 42
    W->>C: DEL old card
    C-->>W: ACK
    R->>C: SET card rev 41
    R->>L: put card rev 41
    Note over C,L: Post-invalidation stale-write race
~~~

To reduce this risk:

1. Embed `sourceRevision` inside the value, not only the key or logs.
2. Before publishing, compare against the latest known version floor and reject lower versions.
3. For stronger guarantees, pair **fencing/epochs** atomically with cache writes. Version fences must **outlive evicted data keys**.
4. With versioned keys, ensure old leaders write only under old revision keys while readers resolve active revisions accurately.
5. When metadata is untrusted or contested, return source snapshots per contract without blindly caching.

**Insufficient:** a Redis script saying "only SET if `candidate.rev` > existing value's revision" still fails right after a writer `DEL`s the key: the existing entry is gone, so the old reader sees an empty slot and writes stale data. Compare against a persistent **lineage-accurate fence/metadata**, not solely against surviving cached entries.

### 11.3. Lost Events and Lagging Replica Reads

Version checks miss staleness when:

- DB primary committed rev 42 while the outbox worker stalled or backed up; Redis feed stays at 41.
- Consumers bumped the feed, yet a Redis failover rolled the revision key backward per topology/persistence.
- An L1 miss loads rev 41 from a lagging DB read replica and grants a fresh TTL while primary holds 42.
- Pub/Sub invalidation fired while a pod was offline without replay; restarted pods with persisted local caches or running pods retain stale entries.

When relying on a fast reference feed, include **recovery and reconciliation**: retried outbox/CDC, event age/lag monitoring, out-of-order handling, hard TTLs, periodic checks, and clean fallbacks. Never treat an evictable Redis key as absolute proof that L1 is fresh.

## 12. When Metadata or Cache Fails: Explicit Policy Required

Version checks add a dependency: the Redis metadata store or revision service. If it fails, the app must know **whether stale L1 is permitted**.

| Scenario | Policy for Staleness-Tolerant Display Paths | Policy for Strict Freshness Paths |
| --- | --- | --- |
| Redis version GET timeout | May serve L1 within **hard age** and approved stale window; log degraded metric | Bypass cache to strong source or return controlled error |
| Version key absent | Treat metadata as unknown; optionally serve bounded L1 per contract | Never default to revision=0; read primary/current version |
| Redis L2 timeout after revision retrieved | Use L1 if revision satisfied; on miss, bounded source fallback | Follow source path per contract |
| Transient DB primary error | Serve stale within separate approved grace | Error / refuse transaction; never fabricate source state |
| L1 revision trails known floor | **Reject** stale entry per version guard; evict/bypass | Source-only or error if unverifiable |
| Revision feed exceeds DB primary read | Possible misrouted replica/region, lineage mismatch, or metadata bug | Never write lower revision to cache; investigate and fail safely |
| Key evicted due to RAM | L1 miss; reload L2 or source | Do not treat capacity eviction as consistency failure |
| Replayed or out-of-order events | Advance revision feed monotonically; idempotent invalidation | Never downgrade versions or publish stale snapshots |
| Entity DELETEd | Use tombstones/versions cleanly; clear old `Found` entries | Never rely on cached `Found` to assume entity still exists |

**Never use `try/catch (Exception) { return l1.getIfPresent(key); }`** indiscriminately across all APIs. That fallback can serve revoked access, stale balances, or wrong checkout prices. Resilience and correctness are **coupled contracts** evaluated together.

### 12.1. Read-Your-Writes and Minimum Revision Tokens

Suppose a user edits a product and the DB commits revision 42. The response can return the committed data or a token carrying:

~~~text
minimumVisibleRevision = 42
aggregate = tenant:42:product:982
~~~

On subsequent reads, ensure returned values have revision **at least 42**. Even if L1 has rev 41 and the Redis feed lags, the request token blocks stale responses. Route to primary or wait boundedly for L2/replicas to catch up.

Security note: clients must never forge arbitrary minimum revisions to bypass access controls; bind tokens to identity/aggregate/tenant and validate them. Tokens constrain **minimum data freshness**, never granting authorization. Every request still runs authorization.

Without a client token, the shared version feed governs visibility per published consistency level. Read-your-writes for **the writer** does not make other readers linearizable immediately post-commit.

### 12.2. Negative Caching and Deleted Records

L1 can store `NotFound` instead of `Found`. Pair negative entries with suitable version/tombstone rules because state transitions include:

~~~text
Absent -> CREATE -> Found
Found -> DELETE -> Absent
DELETE -> CREATE same ID (if allowed) -> Found (new generation)
~~~

Never assume positive-value monotonic revisions automatically order `NotFound` entries: negative results lack source revisions unless the source emits explicit markers/versions/tombstones. Keep negative TTLs short, invalidate on CREATE, and guard against readers SETting `NotFound` after a concurrent commit. Critical read-after-create paths can bypass negative L1/L2 caches.

### 12.3. Access Control and Properly Scoped Keys

A product card can vary by tenant, locale, currency, projection, and visibility policy. Checking a generic `productId` while caching per-user variations fails even with perfect version checks if keys are under-scoped:

~~~text
Wrong: L1 key = "product:982"
Better for this example:
       "product-card:v3:tenant:42:id:982:locale:vi:currency:VND"
~~~

Include only dimensions that genuinely alter the value. Still authenticate and authorize **every request before returning data**, even on an L1 hit with matching versions. Version metadata also requires matching tenant/scope namespaces so Tenant A never affects Tenant B.

## 13. TTL, Capacity, Eviction, and Stampedes in L1/L2

Version checks do not replace cache lifecycle management. A version-valid L1 entry can still expire via TTL, evict via `maximumSize`, or vanish on JVM restart.

### 13.1. Cross-Tier TTLs Can Chain Stale Windows

Suppose Redis L2 updates via events while Caffeine L1 uses `expireAfterWrite(5 minutes)`. If L1 relies solely on TTL without version checks, stale values linger long after Redis updated.

Conversely, if every L1 miss copies a **stale** snapshot from Redis L2 and resets L1 TTL, you prolong stale visibility. Store `sourceObservedAt`/revision inside the envelope and enforce hard age against **source observation** rather than resetting timestamps when copying L2 → L1.

| Event | Impact on Data | Interaction with Version Checks |
| --- | --- | --- |
| L1 TTL expiry | L1 miss; may reload from L2 | Does not prove L2 holds active revision |
| L1 capacity eviction | Key dropped before TTL | New misses trigger metadata checks, raising Redis QPS |
| L2 TTL expiry | Redis miss | L1 may still hit independently; apply L1 freshness rules |
| L2 capacity eviction | L2 key dropped early | Source load rises; metadata keys risk eviction too if sharing Redis |
| Redis restart/failover | Data/metadata unavailable or rolled back per persistence | Read path must not assume absent metadata = revision 0 |
| Pod Caffeine restart | L1 wiped clean | Simultaneous pod cold starts can trigger miss bursts |

When version feeds share a Redis instance with data entries, check whether `maxmemory-policy` can evict **critical version markers**. Isolate consistency metadata into a reliably configured store/tier—or at minimum ensure safe fallback when markers disappear.

### 13.2. L1 Invalidation Triggering Mass Misses

Bumping a tenant-wide epoch invalidates thousands of L1 keys at once—a cache stampede even when every key was hot. Mitigations:

- **Per-key single-flight/coalescing** within a JVM (e.g., Caffeine loading APIs); note multiple pods still run separate leaders.
- **TTL jitter** across distinct keys where hard synchronous cutoffs aren't required; does not coalesce concurrent requests on one key.
- **Selective warm-up** for hot keys with concurrency limits protecting the DB.
- **Source bulkheads/rate limits**, timeouts, and backpressure when Redis degrades.
- **Refresh-ahead** or staggered invalidation **only if** freshness contracts allow; never serve revoked access just to avoid misses.

Dropping L1 TTL from 5 minutes to 5 seconds reduces staleness while spiking Redis/DB QPS. Raising TTL to 30 minutes boosts hit rates without fixing missing invalidation. Measure **hit rate, stale violations, p99, and source load** together.

## 14. Measuring L1 Freshness and Version-Check Cost

Never judge by cache hit rate alone. If an old policy serves L1 rev 41 while the DB has rev 42, hit rate looks high **while violating the contract**. If a new policy checks Redis on every request, freshness improves **while latency and Redis QPS climb**.

| Category | Required Metrics | Question to Answer |
| --- | --- | --- |
| **L1** | Local hits/misses, evictions/expirations, entry count, heap | Is L1 saving cost and fitting the working set? |
| **Version check** | Checks/s, match/mismatch/unknown, metadata errors, check p95/p99 | How many L1 hits pass? What does verification cost? |
| **L2 Redis** | Hits/misses, data GET QPS, revision GET QPS, memory, expired/evicted keys, RTT | Are version checks turning every request into a Redis dependency? |
| **Source DB** | Read QPS, p95/p99, CPU/pool, replica lag | Are invalidations or mismatches pushing load onto the DB? |
| **Events** | Commit-to-feed lag, outbox backlog, retries, event age, missed/reconciled versions | Why hasn't metadata seen recent commits? |
| **Consistency** | L1 revision gap, stale reads over budget, read-your-writes violations | Are copies meeting business commitments? |
| **Concurrency** | Concurrent loads per key, duplicate leaders, stampede bursts | Is single-flight/refresh needed to damp load spikes? |
| **Resilience** | Redis unavailable, missing metadata, source fallbacks, fail-closed errors | Does losing the version feed break correctness or crash the DB? |

### 14.1. Hit Rates Must Use Tier-Appropriate Denominators

Example across 1,000 requests:

~~~text
800 requests: L1 hit passing version check
150 requests: L1 miss/mismatch, valid L2 hit
 50 requests: L1/L2 miss, source read

Source avoidance rate   = (800 + 150) / 1,000 = 95%
L1 served share         = 800 / 1,000 = 80%
Conditional L2 hit rate = 150 / (150 + 50) = 75%
~~~

This simple model excludes background refreshes, bypasses, batching, and retries. If every request queries Redis revision before deciding, **100% of requests made at least one Redis metadata query** even though 80% served payloads from L1. Separate **data hits** from **metadata checks**.

### 14.2. Measure Real Staleness Instead of Value Age Alone

To detect stale caches, compare the returned version against the **source-committed revision** per contract:

~~~text
sourceRevisionAtCheck = 42
returnedRevision = 41
=> stale under this observation/test
~~~

Checking source revision at a different instant from the request can reflect normal concurrent races under your consistency model. When measuring SLOs, define **commit time, read start/end times, and violation rules** precisely. Use synthetic probes or controlled sampling with reliable sequences/timestamps—never infer staleness from `now - sourceUpdatedAt`, since an unchanged record can legitimately be years old.

Distinguish **percentile SLOs** from **hard bounds**: 99.9% of invalidations finishing under 5s says nothing about the remaining 0.1% if there is no hard cap at 30s. If contracts promise a hard cutoff, fallback/expiry must handle lost events.

### 14.3. Avoid High-Cardinality Labels and Data Leakage

Never put raw keys, product IDs, tenant IDs, tokens, or sensitive query parameters in Prometheus/Micrometer labels. Use bounded labels like `cache_name`, `layer=L1/L2`, `check_result=match/mismatch/unknown`, `fallback_reason`, API operation, and payload/TTL buckets. For per-key debugging, use sampled, anonymized, access-controlled traces.

## 15. Testing Multilevel Interleavings with Barriers

A unit test checking "Caffeine hits matching version on one thread" verifies only the trivial path. Actively interleave reader/writer threads, event workers, and Redis:

| Scenario | How to Reproduce | Expectation |
| --- | --- | --- |
| L1 rev 41, L2 rev 42, metadata 42 | Seed mismatched tier states | L1 mismatch skipped; L2 rev 42 served |
| L1 rev 41, L2 rev 41, metadata 42 | Advance metadata prior to L2 refresh | Stale L2 not promoted into L1 despite L2 hit |
| DB rev 42, Redis metadata still 41 | Stall outbox worker | Measure staleness per contract; never claim metadata stops all staleness |
| Reader checks 41, writer commits 42 right after | Barrier between check and return | Demonstrates TOCTOU window; do not claim linearizability |
| Reader loads 41, writer commits + DELs, reader puts 41 | Barrier before cache SET | Versioned keys/fencing or stale limits handle safely |
| Event rev 42 then rev 41 | Deliver events out of order | Redis `minRevision` never regresses |
| Same ID DELETEd then CREATEd | Simulate ID lifecycle with revision reset | Tombstone/epoch prevents generation mix-ups |
| Version key evicted | Delete metadata key explicitly | Never assume version=0 and serve stale L1 |
| Redis timeout on L1 hit | Drop Redis only for metadata GET | Bypass, budgeted stale, or error per contract |
| Redis data GET fails while metadata ok | L1 mismatch followed by L2 error | Bounded source fallback; never return mismatched L1 |
| Replica lag | DB primary rev 42, replica rev 41 | Never publish rev 41 when `minRevision=42` |
| Event lost while one pod offline | Disconnect subscriber, commit updates, reconnect | Reconciliation/hard TTL restores pod to right version |
| Pod A evicts L1 while Pod B holds rev 41 | Interleave reads across pods | Freshness SLO holds across reader scope |
| Tenant-wide epoch increment | Many keys switch version together | Evaluate peak Redis/DB QPS and stampede controls |
| User updates and reads immediately | Pass minimum revision token 42 | Never return < 42 even while feed holds 41 |
| Two tenants share product ID | Concurrent traffic for tenants 42 and 84 | No shared keys/values/version feeds across tenants |
| Cold cache start | Restart Caffeine/Redis in test harness | No DB overload; single-flight/rate limits active |

### Barrier Test for Pre-Commit Reader Check

~~~text
Reader R: Redis GET minRevision -> 41
             [wait at barrier]
Writer W: DB COMMIT -> revision 42
Writer W: Outbox/Redis metadata -> 42
             [release R]
Reader R: L1 GET rev 41
Reader R: if trusting only earlier check -> returns rev 41
~~~

Log this test as documenting a **known race window**, not necessarily a bug if the contract allows bounded staleness. If post-update read-your-writes requires rev 42, add minimum revision tokens or primary bypass and test that exact path.

### Barrier Test for Stale Repopulation

~~~text
Reader A: Cache miss, SELECT DB -> rev 41
             [pause before Redis L2 write]
Writer B: COMMIT rev 42
Writer B: Advance minRevision to 42; invalidate old cache
             [release Reader A]
Reader A: attempts SET rev 41 into Redis L2
Reader C: GET via L1/L2
~~~

With atomic revision guards, Reader A must not publish rev 41 as valid past the fence. With TTL/best-effort invalidation alone, verify staleness stays within limits and test stalled workers / dropped events too.

**Never use `sleep(100)` hoping races trigger.** Barriers/latches or hooks around `check → source read → commit → cache put` produce deterministic interleavings. Run Redis/DB fault injection in controlled test environments—never against real customer data.

## 16. Practice Scenarios

### A. L1 Hit Rate Is High, Yet Updated Products Show Old Names

Pod A holds Caffeine rev 11 with a 10-minute TTL. The DB committed rev 12 and Redis L2 refreshed, yet Pod A keeps serving L1 hits without touching Redis.

**Analysis:** a fresh L2 does not update L1 automatically. If the contract allows max 30s staleness, keep L1 TTL/hard expiry within that bound, use monitored multi-pod invalidation, or check revisions with an appropriate delay cap. Measure commit-to-visible at **each pod**, not only Redis.

### B. Checking Redis Every Request Ruins L1 Speed

An API handles 50,000 req/s with a 98% L1 hit rate. After adding `GET revision` before every L1 hit, p99 rises and Redis network QPS surges even as DB QPS drops.

**Analysis:** per-hit version checks shift nearly all API traffic onto Redis. If bounded staleness is acceptable, evaluate replayable push invalidation, key-coalesced periodic checks, and hard TTLs. Canary with representative loads; never relax check frequency if doing so breaks freshness SLOs.

### C. Outbox Lags; L1 and Redis Agree on an Old Version

Primary committed rev 99. Redis metadata remains 98 because the worker is stuck. Both L1 and L2 hold rev 98. The service compares revisions, sees a match, and serves 98.

**Analysis:** **both caches agree yet both are stale**. Monitor event age/backlog, enforce post-hard-TTL fallbacks, run periodic source reconciliation, or use minimum revision tokens for writers. Equality between L1 and Redis alone never catches unpropagated commits.

### D. Redis Evicts Metadata Keys

Redis runs `allkeys-lru` and hits memory pressure, evicting `meta:product:minrev:...` while L1 keeps rev 18. A developer writes "if Redis GET returns null, treat current revision = 0" and allows the L1 hit.

**Analysis:** null metadata means **unknown**, never revision 0. Read the DB or allow bounded staleness only if contracted; isolate version metadata from evictable data caches and plan for Redis `maxmemory`/failover. Unexpired cached entries never verify current revision.

### E. Versioned Keys Prevent Overwrites, Not Stale Reads

Reader A looks up metadata epoch 7; writer bumps epoch to 8; Reader A still returns a value from `catalog:epoch:7`. No `SET` ever overwrote epoch 8's key.

**Analysis:** versioned keys prevent **overwriting newer entries at the same key**, not reading obsolete keys. Bound the window between fetching metadata and returning values. For read-your-writes, pass tokens or route to guaranteed fresh sources.

### F. Updating One Product Cold-Starts an Entire Tenant

The team bumps tenant-wide `catalogEpoch` on every product title edit. Each bump misses thousands of search/card keys simultaneously and spikes DB QPS.

**Analysis:** overly broad epochs trigger stampedes and wasted work. Use narrower dependency-group epochs, selective invalidation, and load coalescing. Measure affected key counts, reuse ratios, old-epoch memory, and peak source QPS before accepting the design.

### G. Client Creates a Product Yet Still Gets NotFound from L1

The API cached `Missing` in L1; the user creates the product on DB primary before the Redis feed publishes the new revision/tombstone. The next GET lands on another pod.

**Analysis:** negative caches also need version/freshness guards. For read-after-create, return the object from the commit response, pass a minimum revision token, or bypass negative L1/read primary; back CREATE invalidations with retries/outbox. Never long-cache replica lag as `Missing`.

### H. Checkout Uses a Price That Passed a Version Check

The app reads L1 rev 42 because Redis metadata also returned rev 42. Right after the check, DB commits price rev 43. The API finalizes payment at rev 42.

**Analysis:** cache version checks are not business transaction isolation. Checkout must validate prices, promotions, and stock at the source inside an atomic transaction/conditional update per pricing contract—never commit financial actions solely from a pre-checked cache snapshot.

## 17. Checklist for Version-Aware L1 Design

- [ ] Distinguished data revision, schema/key version, epoch, and timestamps; never misusing one as proof of another.
- [ ] Identified **authoritative source**, revision lineage, and where readers fetch current/minimum revisions.
- [ ] Documented business staleness contracts; transactional decision paths verify against authoritative sources.
- [ ] Selected hard L1 TTL, push invalidation, version pulls, or a measured hybrid based on real metrics.
- [ ] For Redis revision feeds, evaluated event lag, dropped events, outbox/CDC recovery, and non-regressive updates.
- [ ] Missing revision keys or Redis errors **never** default to version 0 and unconditionally trust L1.
- [ ] Version checks at L1 and L2 share identical semantics; L2 entries below `minRevision` never promote to L1.
- [ ] Keys include all relevant tenant/scope/projection/locale fields; authorization still runs per request.
- [ ] For versioned keys/epochs, defined where **active versions** come from and how old generations expire.
- [ ] Addressed post-invalidation stale-write races and TOCTOU check-to-return races; understand limits of `DEL` and equality checks.
- [ ] Where write fencing is needed, checks are atomic and outlive evicted entries—never comparing solely against cache entries that may vanish.
- [ ] Accounted for read replica lag, negative caching, DELETE/CREATE ID reuse, rolling deploys, and schema migrations.
- [ ] For periodic revision checks, budgeted metadata propagation + check interval + dropped-event handling.
- [ ] Measured L1 hits, L2 hits, Redis metadata QPS, misses/evictions, version mismatches, and source QPS independently.
- [ ] Freshness metrics cover revision gap, commit-to-visible lag, event backlog, stale violations, and read-your-writes.
- [ ] Protected sources with single-flight, concurrency caps, timeouts, and controlled warm-up on epoch/TTL bursts.
- [ ] Tested barrier-controlled races, Redis outages/evictions, out-of-order events, offline pods, multi-tenancy, and cold starts.
- [ ] Ran canary tests with rollback triggers if version checks spike p99 or policy changes breach stale budgets.

**Key takeaway:** **Versioned L1 is not automatically fresh L1.** To validate an L1 hit, readers must know which version is permissible, where that authority comes from, and how fast reference metadata updates. Select revision checks, versioned keys, push invalidations, and TTLs according to **business contracts**, measure both read-hit Redis costs and end-to-end freshness, and accept that transactions requiring live state must still be guarded at the authoritative source.

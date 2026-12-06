# Evaluating Configuration Choices Based on Data Characteristics

> **Module:** DATA_CACHING · **Chapter:** Caffeine
>
> Caffeine builds fast in-JVM caches, yet **no single TTL, capacity, and refresh configuration fits all data**. A slow-changing catalog cache, rapidly updated inventory, CPU-intensive analytics results, and negative lookup caches all behave differently. This lesson outlines an evaluation methodology before picking `maximumSize`, `maximumWeight`, `expireAfterWrite`, `expireAfterAccess`, `refreshAfterWrite`, sync/async loaders, and related policies. The goal of DATA_CACHING remains **cutting latency and source load while keeping correctness, freshness, capacity, and operability under control**.

## 1. Learning Objectives and Central Questions

After this lesson, you can:

1. Characterize a cache workload by **read/write ratio, active working set, hot-key skew, value sizes, miss cost, freshness requirements, and source failure modes**.
2. Distinguish **capacity bounds** (`maximumSize` / `maximumWeight`), **lifetimes** (`expireAfterWrite` / `expireAfterAccess` / custom expiry), and **refresh** (`refreshAfterWrite`).
3. Pick `Cache`, `LoadingCache`, or `AsyncLoadingCache` from loading paths and request blocking tolerance.
4. Recognize why short TTLs do not guarantee consistency, long TTLs do not guarantee high hit rates, and high cache hit rates alone do not prove a healthy system.
5. Evaluate negative caching, tenant-partitioned keys, value immutability, and weak/soft reference options against real needs.
6. Formulate **testable configuration candidates**, benchmark under representative load, run concurrency/failure tests, and pick by SLO.
7. Know when **not to cache in Caffeine**, when to use Redis L2, and when to query the authoritative source directly.

Starting point: before writing a builder, answer **what are we caching, how fast does it change, how often does it repeat, how much RAM does it cost, and is serving stale data harmful?**

## 2. Caffeine Is a Local JVM Cache, Not an Authoritative Store

A typical architecture:

~~~mermaid
flowchart TD
    A["Request"] --> B["Auth + canonicalized key"]
    B --> C["Caffeine L1 in JVM"]
    C -->|"Valid hit"| D["Return data"]
    C -->|"Miss / expired / evicted"| E["Redis L2 if designed"]
    E -->|"Valid L2 hit"| F["Populate L1"]
    E -->|"L2 miss"| G["Source DB / API"]
    G --> H["Cacheable? Auth, revision, TTL"]
    H --> I["Store value in L1/L2 per policy"]
    F --> D
    I --> D
~~~

A Caffeine `Cache<K,V>` lives in the heap of **one process**. Twenty pods mean twenty independent cache regions; JVM restarts cold-start local caches. Calling `invalidate(key)` on Pod A does not clear Pod B. Cached values never automatically stay accurate after source commits.

**Four distinct decision areas:**

| Question | Configuration/design group |
| --- | --- |
| How much may be kept? | `maximumSize`, `maximumWeight`, admission/eviction, memory budget |
| How long is a value valid? | `expireAfterWrite`, `expireAfterAccess`, custom `Expiry`, source revisions |
| How to reload before/upon staleness? | `LoadingCache`, `AsyncLoadingCache`, `refreshAfterWrite`, timeouts, source concurrency |
| What happens on source updates or failures? | Post-commit invalidation, versions/epochs, negative caching, fallbacks, freshness SLOs |

A builder cannot answer business questions by itself: who is authorized to see a value, which source is authoritative, whether stale data is safe, and how concurrent DB updates synchronize.

## 3. Gathering Data Characteristics Before Picking Parameters

An initial assessment sheet should capture at least:

| Characteristic | Practical question | Impact on configuration |
| --- | --- | --- |
| **Read/write ratio** | 10,000 GET/s vs. 10 updates/s, or more writes than reads? | Whether reuse pays off; how often invalidation fires |
| **Hotness and skew** | Do top 1% keys drive 80% of reads, or are keys mostly one-off? | Capacity, admission, and Caffeine effectiveness |
| **Working set** | How many unique keys repeat within 30s or 5 minutes? | Sizes entry counts from active set rather than total DB rows |
| **Value size** | 500 B DTOs, 5 KB objects, or 2 MB blobs? p99 distribution? | `maximumSize` vs. `maximumWeight`; GC and heap |
| **Miss cost** | 3 ms DB lookup, 300 ms remote API, 2 s CPU compute? | Loading/refresh/single-flight and source timeouts |
| **Change frequency** | Immutable, updates every minute, or constantly mutating? | TTLs, invalidation, and revision guards |
| **Freshness contract** | Tolerates 30s staleness or needs read-your-writes? | Whether to cache; source-only for strict decisions |
| **NotFound / permissions** | High repeat negative queries? Varies by tenant/principal? | Negative TTL, key scope, authorization |
| **Scale-out** | One JVM or dozens of pods, post-deploy bursts? | RAM duplication, cold starts, Redis L2, invalidation sync |
| **Source reliability** | Frequent timeouts, QPS caps, or read replica lag? | Retry budgets, bounded loaders, fallbacks, stale policies |

### 3.1. Measure Access Patterns Instead of Guessing

Suppose a system has 2 million products, yet over any 10-minute window only **12,000 keys** are queried, with 500 hot keys dominating. Setting `maximumSize(2_000_000)` just because the DB table has 2 million rows wastes memory. A cache of a few thousand to tens of thousands of entries may cover the working set, though you must test actual active key counts, access sequences, and size variance.

Conversely, if 80% of keys are read only once, keeping everything with long TTLs causes **cache pollution**: un-reused entries consume RAM and displace hot keys. Caffeine uses access-aware admission/eviction, yet still requires sensible capacity bounds and production trace validation.

### 3.2. Define Freshness by Business Rules

A product description may allow 60-second staleness. An account balance or revoked access permission typically **cannot** be decided from stale cache data. When read-your-writes is mandatory, use minimum revision tokens, commit-tied invalidation, or primary reads; **even a 1-second TTL does not create an atomic DB–cache transaction**.

Never slap the same `expireAfterWrite(5 minutes)` onto catalogs, permission policies, inventory, and checkout pricing just because they are all Java DTOs.

## 4. First Question: When Should You Not Cache?

Caching pays off only when savings outweigh RAM, maintenance, invalidation, and staleness risks.

- **Zero or negligible reuse:** results keyed by unique nonces or request IDs that appear once.
- **Excessively large values:** multi-megabyte image/video blobs strain heap and GC; CDNs/object storage fit better.
- **Data changing almost every read:** constant misses/evictions/invalidations cost overhead for minimal hits.
- **Commit-critical decisions:** checkout prices, stock reservations, quotas, active permissions; enforce conditional checks at the source and cache only display views if useful.
- **Unscoped keys:** never cache multi-tenant or permission-sensitive data before defining complete keys and authorization; never trade data leaks for hit rate.
- **Already cheap sources:** if lookups are cheap and the working set is huge, caching can cost more complexity than it saves.

Even when skipping caching, still optimize queries and bound source load. "Uncacheable" never means firing unbounded DB calls per request.

## 5. Choosing Capacity Policy: maximumSize vs. maximumWeight

### 5.1. maximumSize: Entry Counts Fit Uniform Payloads

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<ProductKey, ProductCard> cards = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofMinutes(2))
        .recordStats()
        .build();
~~~

`maximumSize(20_000)` bounds entry count under Caffeine's eviction policy, **not bytes**. Maintenance/reclamation runs lazily across accesses or maintenance passes, so `estimatedSize()` need not match active valid entries to the exact instant.

This is the simplest starting choice for small, relatively uniform payloads: product cards, compact lookup codes, catalog DTOs.

### 5.2. maximumWeight: Bounding by Logical Holding Cost

~~~java
Cache<ProductKey, ProductCard> weighted = Caffeine.newBuilder()
        .maximumWeight(2_000_000)
        .weigher((ProductKey k, ProductCard v) ->
                Math.max(1, v.title().length()))
        .build();
~~~

This example defines "weight" as **title character count**, not heap bytes; `maximumWeight(2_000_000)` does not equal 2 MB of RAM. Production weighers may estimate serialized bytes or element counts while accounting for keys, object headers, references, JVM layout, and weigher computation cost.

**How to choose?**

| Characteristic | Recommended choice | Why |
| --- | --- | --- |
| DTOs similar in size | `maximumSize` | Simple to configure and test |
| Values vary 100× in size | `maximumWeight` + weigher | Prevents oversized items counting equal to tiny ones |
| Values have complex object graphs | Profile heap and calibrate estimator carefully | "1 entry" can retain many nested objects |
| Cache holds only a few hundred entries | `maximumSize` usually suffices | Avoid needless complexity |
| Multi-MB blobs per value | Consider keeping out of JVM heap | GC overhead, per-pod RAM multiplication, eviction spikes |

A `weigher` normally runs on entry creation/update and **does not automatically reflect mutations inside mutable values**. Use immutable values so weights and freshness stay stable.

### 5.3. Caffeine Is Not Simple LRU

Caffeine uses an access-optimized admission/eviction policy commonly described as variants of **Window TinyLFU**, not a strict `LinkedHashMap` LRU. Never assume "the strictly oldest untouched key is definitely evicted next." Evaluate **hit rates and evictions against realistic access traces** rather than predicting individual victim keys.

## 6. Estimating Heap Budgets and Per-Pod Duplication

A rough starting formula for initial hypotheses:

\[
M_{\text{cache/JVM}}\approx N_{\text{entry}}\times
(\overline{M}_{\text{key}}+\overline{M}_{\text{value}}+
\overline{M}_{\text{metadata}})
\]

Illustrative assumption: 20,000 entries averaging 2 KB each across key/value/overhead:

~~~text
20,000 × 2 KB = ~40 MB per JVM (estimated units)
20 pods × 40 MB = ~800 MB total cache footprint cluster-wide
~~~

This **is not an exact heap measurement**. GC, object alignment, string encodings, object graphs, references, transient old/new coexistence, class metadata, and JVM overhead shift actual numbers. Measure live heap, allocation rates, GC pauses, and `OutOfMemoryError` risk under realistic load.

Never allocate the entire heap to caching: request buffers, DB clients, thread stacks, temporary allocations, GC headroom, and frameworks all share it. With Caffeine L1 across multiple pods, hot entries are **replicated per pod**, even if Redis L2 keeps one shared copy.

## 7. Choosing Time Policy: expireAfterWrite vs. expireAfterAccess

### 7.1. expireAfterWrite: When Copy Age Must Be Capped

~~~java
Cache<ProductKey, ProductCard> cards = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .build();
~~~

`expireAfterWrite` tracks elapsed time since creation/update in the cache, **never resetting on reads**. Even scorching-hot keys expire on schedule, forcing subsequent requests to miss and reload.

Pros: gives a clear ceiling on **age since cache write** when entries are not rewritten; easy to reason about and test. Cons: entries loaded together expire in lockstep, creating miss bursts. Plus, if loaders read lagging replicas or keep rewriting old snapshots, "fresh cache write" still does not mean **fresh business data**.

### 7.2. expireAfterAccess: Evicting Unused Entries

~~~java
Cache<ProductKey, ProductCard> recentlyUsed = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterAccess(Duration.ofMinutes(10))
        .build();
~~~

`expireAfterAccess` helps retain active working sets while pruning cold keys. For example, caching immutable versioned datasets or strictly version-keyed templates: hot keys stay cached indefinitely while cold ones clear.

**Major risk:** if source values mutate without invalidation and you rely solely on `expireAfterAccess`, a key hit every second retains **stale data indefinitely**. Thus `expireAfterAccess` is **unsuitable** as the primary staleness bound for mutable data.

### 7.3. Both Can Be Combined

~~~java
Cache<ProductKey, ProductCard> bounded = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterAccess(Duration.ofMinutes(10))
        .expireAfterWrite(Duration.ofSeconds(60))
        .build();
~~~

An entry expires once **either constraint trips**: too old since write or idle too long. Combining fits when you want both a hard write-age ceiling **and** early eviction of cold entries.

| Data | Initial suggestion | Conditions for safety |
| --- | --- | --- |
| Product metadata changing a few times/day | `expireAfterWrite` tens of seconds/minutes per stale budget | Post-commit invalidation and revision tracking |
| Versioned immutable country-code table | `expireAfterAccess` or long TTL + capacity bound | Version/key never mutated silently in place |
| Sessions/permissions | Avoid caching strong decisions; if cached, tight TTL/invalidation | Revocation takes effect within contract |
| Parameterized search results | Short TTL + tight size/admission | Bounded key cardinality and controlled index lag |
| CPU-heavy reports versioned by day/period | Keyed by period/version; longer TTL possible | Purely deterministic on all inputs/version |

**Seconds/minutes here are design examples, not universal defaults.** Derive numbers from business rules and measurements.

### 7.4. Logical Expiration vs. Physical Reclamation

Once TTL passes, the cache stops serving expired entries per policy, yet objects may linger inside internal structures until maintenance runs. `estimatedSize()` can temporarily include expired entries, and GC reclaims memory only once unreachable. Call `cache.cleanUp()` in tests to force maintenance; **never call it after every production request**.

## 8. Refresh vs. Expiry: Choose by Miss Cost and Staleness Contract

`refreshAfterWrite` does not run a timer reloading keys after N seconds regardless of traffic. In `LoadingCache` with an eligible loader, entries past refresh age become **eligible for refresh on access**; reloads can run asynchronously while requests continue receiving existing values during the reload.

~~~java
import com.github.benmanes.caffeine.cache.LoadingCache;

LoadingCache<ProductKey, ProductCard> cache = Caffeine.newBuilder()
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofSeconds(30))
        .expireAfterWrite(Duration.ofMinutes(3))
        .recordStats()
        .build(key -> repository.loadFromPrimary(key));
~~~

Valid only if the repository returns sound results and handles NotFound/errors per policy. Never assume the very first request past 30 seconds **definitely** sees new data; while refresh runs or if it fails, old data keeps serving **up to expiry limits**. Unbounded loader timeouts still hurt availability.

### 8.1. When Should You Use refreshAfterWrite?

- **Hot keys** changing infrequently on relatively stable yet slow-to-load sources.
- Display contracts permitting brief stale reads while refreshing.
- Avoiding request stalls across many concurrent callers right when entries age out.

Never rely on refresh for strong consistency on balances, revoked permissions, or transaction prices. In-flight refreshes can serve stale values; use authoritative source reads whenever strict freshness is required.

### 8.2. Both Timers Must Be Designed Together

~~~text
refreshAfterWrite = 30 seconds:
  entry becomes eligible to try refreshing on access.

expireAfterWrite  = 180 seconds:
  entry stops being servable under expiry policy if not refreshed.

Long periods without access:
  refresh does not automatically fire; entry may expire.
~~~

When a refresh succeeds and updates the entry, expiry resets from that write. Yet if the loader read an old snapshot from a lagging replica, "fresh cache age" still does not equal "fresh source data".

### 8.3. Refresh Failures and Availability

Designs must cover source timeouts, retry budgets, prolonged source outages, concurrent multi-key refreshes, and executor threads. Caffeine handles refresh errors per loading/refresh semantics, yet apps **must never skip monitoring** or permit infinite staleness.

| Situation | Question to answer |
| --- | --- |
| Refresh times out | Can old values keep serving, and for how long? |
| Source reports NotFound | Should stale Found vanish immediately? Negative TTL? |
| Refresh reads replica rev 7 while L1 holds rev 8 | Is version regression blocked? |
| 100 hot keys hit refresh age simultaneously | Are total concurrent source loads bounded? |
| Multiple pods run L1 | Each pod refreshes independently; can DB survive? |

**Error semantics note:** "Refresh failed" does not mean "source confirmed object deleted". Never turn exceptions into `null` and cache NotFound. When `DELETE`/permission revocation demands quick propagation, use invalidation, versioned keys, or authoritative checks.

## 9. Distinct TTLs by Value Type: Custom Expiry vs. Two Separate Caches

One API can return `Found` or `NotFound`. Positive entries typically live longer than negative ones:

~~~text
Existing ProductCard, rarely changing: positive TTL e.g. 120s
Valid ID, confirmed absent:            negative TTL e.g. 10s
Source 500/timeout:                    never cache as NotFound
~~~

Options:

1. **Two separate caches**: `positiveCards` with longer TTL and `negativeCards` with shorter TTL; carefully prevent conflicting entries both looking valid after `CREATE`/`DELETE` (revision/epoch tagging helps prevent stale repopulation).
2. **Single typed-result cache** like `Found(value) | Missing` with custom per-value `Expiry`; keeps one key mapped to one outcome at a time.
3. **Skip negative caching** when NotFound repeats rarely, visibility/permissions are sensitive, or invalidation is hard to verify.

Caffeine supports `expireAfter(Expiry)` for per-entry rules. Semantic pseudocode:

~~~java
// Policy sketch only, not a complete Expiry class:
long ttlFor(LookupResult result) {
    if (result instanceof LookupResult.Missing) {
        return Duration.ofSeconds(10).toNanos();
    }
    return Duration.ofMinutes(2).toNanos();
}

// expireAfterCreate: return TTL for value.
// expireAfterUpdate: compute TTL for updated value.
// expireAfterRead: return currentDuration if reads must not extend TTL.
~~~

When writing real `Expiry`, honor `expireAfterCreate`, `expireAfterUpdate`, and `expireAfterRead` contracts in **nanoseconds**, verify update behavior and valid TTL bounds, and test with a fake ticker. Pseudocode illustrates policy only—never assume Caffeine detects a `ttlFor` helper automatically.

**Consistency trap:** a `Missing` read from a lagging replica is not an authoritative NotFound. Read-after-create paths may need negative-cache bypass or minimum revision tokens; shortening negative TTL alone does not guarantee post-commit visibility.

## 10. Choosing Sync Loaders, Async Loaders, or Manual Caches

| Style | API example | Best fit | Limits |
| --- | --- | --- | --- |
| **Manual Cache** | `Cache.getIfPresent`; `Cache.get(key, fn)` | Custom cache-aside, e.g., checking Redis L2 | App manages loader/fallbacks |
| **LoadingCache** | `build(loader)`; `get(key)` | Uniform loading rule across all keys | Sync loader blocks request threads on misses |
| **AsyncLoadingCache** | `buildAsync(loader)`; `get(key)` returns future | Heavy I/O, async requests avoiding caller blocks | Requires executor, future, timeout, cancellation, source control |
| **AsyncCache** | `get(key, asyncMappingFunction)` | Service-supplied async load paths | Does not make blocking DB calls non-blocking |

### 10.1. Manual get When Adding Redis L2

~~~java
Cache<ProductKey, ProductCard> l1 =
        Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .build();

ProductCard result = l1.get(key, k -> {
    // Pseudocode: l2.get(k) already validated scope/revision/TTL.
    ProductCard fromL2 = l2.get(k);
    if (fromL2 != null) return fromL2;
    ProductCard fromPrimary = repository.loadFromPrimary(k);
    l2.putWithTtl(k, fromPrimary);
    return fromPrimary;
});
~~~

Here `l2` and `repository` are illustrative dependencies, not Caffeine APIs. `Cache.get(k, loader)` coalesces same-key misses inside the JVM, yet does not verify whether Redis holds the latest DB state. With L2 replica lag, Caffeine can load stale snapshots under a fresh TTL.

### 10.2. AsyncLoadingCache: When Multiple Requests Await I/O

~~~java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

AsyncLoadingCache<ProductKey, ProductCard> async =
        Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .buildAsync((ProductKey k, Executor executor) ->
                        CompletableFuture.supplyAsync(
                                () -> repository.loadFromPrimary(k),
                                executor));

CompletableFuture<ProductCard> future = async.get(key);
// Caller handles future per request lifecycle; never join blindly.
~~~

`buildAsync` shares futures across concurrent same-key loads within one cache; this example **still invokes the repository synchronously on the executor**. It does not convert JDBC queries into non-blocking I/O. With an unbounded executor, distinct misses can flood the DB. Production needs bounded executors/bulkheads, query timeouts, queued-task caps, resource cleanup, and error propagation. Never rely on `CompletableFuture.cancel(true)` to reliably abort already-dispatched DB queries.

### 10.3. Choosing by Workload

- **Fast loads, rare misses:** manual `Cache.get(key, loader)` or `LoadingCache` usually suffices.
- **Concurrent hot-key misses:** favor per-key coalescing APIs and test actual source load counts.
- **Slow I/O loads in async/reactive apps:** consider `AsyncLoadingCache`, verifying loader/executor fit.
- **L1 → Redis L2 → DB pipelines:** build explicit orchestration with revisions/fallbacks rather than one naive `get`.
- **Multi-key transactional snapshots:** cache loaders cannot enforce them; handle at the source.

## 11. Sample Configuration for Small, Read-Heavy Catalog Caches

A fuller example: product cards with short titles, rare edits, thousands of requests/s, and brief UI stale tolerance. Explicit assumptions: must isolate tenant/locale, source is primary DB, post-commit invalidation exists, and source QPS is bounded. This config is a **benchmarking baseline**, not a universal default.

~~~java
// ProductKey.java
public record ProductKey(
        long tenantId,
        long productId,
        String locale
) {}
~~~

~~~java
// ProductCard.java
public record ProductCard(
        long tenantId,
        long productId,
        String locale,
        long dataRevision,
        String title
) {}
~~~

~~~java
// ProductCardRepository.java
import java.util.Optional;

public interface ProductCardRepository {
    // empty: only when authoritative source confirms NotFound.
    // DB timeouts/500s must throw, never return empty.
    Optional<ProductCard> findFromPrimary(ProductKey key);
}
~~~

~~~java
// CatalogCardCache.java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.stats.CacheStats;
import java.time.Duration;
import java.util.Optional;

public final class CatalogCardCache {
    private final ProductCardRepository repository;
    private final Cache<ProductKey, ProductCard> cards;

    public CatalogCardCache(ProductCardRepository repository) {
        this.repository = repository;
        this.cards = Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(45))
                .recordStats()
                .build();
    }

    public Optional<ProductCard> get(ProductKey key) {
        validate(key);
        // Authorization must run before this call.
        // Cache.get coordinates same-key loads within this JVM.
        ProductCard value = cards.get(key, k ->
                repository.findFromPrimary(k)
                        .map(found -> {
                            verifyIdentity(k, found);
                            return found;
                        })
                        .orElse(null));
        return Optional.ofNullable(value);
    }

    public void putVerified(ProductKey key, ProductCard card) {
        validate(key);
        verifyIdentity(key, card);
        cards.put(key, card);
    }

    public void invalidateAfterCommit(ProductKey key) {
        cards.invalidate(key); // Only in this cache instance.
    }

    public CacheStats stats() {
        return cards.stats();
    }

    private static void validate(ProductKey key) {
        if (key == null
                || key.tenantId() <= 0
                || key.productId() <= 0
                || key.locale() == null
                || key.locale().isBlank()) {
            throw new IllegalArgumentException("Invalid ProductKey");
        }
    }

    private static void verifyIdentity(
            ProductKey key, ProductCard value) {
        if (value.tenantId() != key.tenantId()
                || value.productId() != key.productId()
                || !key.locale().equals(value.locale())) {
            throw new IllegalStateException("Source/cache scope mismatch");
        }
    }
}
~~~

### 11.1. Explaining the Configuration Decisions

| Choice | Initial rationale | When to revisit |
| --- | --- | --- |
| `maximumSize(20_000)` | Assumed working set of tens of thousands of tiny DTOs | Key cardinality grows, evictions climb, or heap runs tight |
| `expireAfterWrite(45s)` | UI accepts short staleness; need write-age ceiling | Source mutates rapidly, outbox lags, or DB QPS spikes |
| `Cache.get(key, loader)` | Cuts duplicate loads on concurrent hot-key misses in one JVM | Slow I/O, multi-pod misses requiring async/timeouts/bulkheads |
| `recordStats()` | Needed to compare hits/misses/loads/evictions | When adding request-level metrics and source instrumentation |
| No negative cache here | NotFound cost/repeat rate unmeasured | If repeated negative misses grow, add typed Missing with short TTL |
| No refresh here | Keeps baseline simple and measurable | If expiry causes load spikes and stale-while-refresh is allowed |

**Technical boundary:** `get` can return a snapshot that went stale right before a writer invalidated it. A reader loading revision 7 can also finish after a writer committed revision 8 and put revision 7 back despite `invalidateAfterCommit` having run. Blocking contract-violating regressions requires revision fences, versioned keys, or stronger source checks. `Cache.get` only coalesces per-key work; it never joins DB and cache into one transaction.

### 11.2. Adapt to Size Variance Rather Than Copying Blindly

If titles are 50 chars while some DTOs carry thousands of tags or embedded images, `maximumSize` stops tracking memory uniformly. Evaluate `maximumWeight` and strip heavy blobs from the DTO. If only 300 hot keys exist, `maximumSize(20_000)` wastes heap that requests/GC could use. If hit rate is low, never raise TTL without checking **whether keys repeat at all**.

## 12. Key and Value Traits Shape Cache Effectiveness

### 12.1. Keys Must Express Semantic Identity

~~~text
Insufficient: product:982
Better:       product-card:v3:tenant:42:id:982:locale:vi
~~~

Include every dimension that genuinely changes output—and nothing more. If `productId` overlaps across tenants, omitting tenant leaks data. If values vary by locale, currency, or visibility, encode them in key/cache logic; authorization still runs on every request.

Never include raw user tokens, current timestamps, or request UUIDs unless they actually alter the cached output: they turn **every request into a unique key**, killing reuse and bloating RAM. In JVM memory, immutable record keys fit well; mutable keys whose `hashCode` shifts post-`put` break lookups.

### 12.2. Values Should Be Immutable to Avoid Shared Mutable State

Caffeine retains **object references**, never cloning on `get`. A caller mutating a `List` inside a cached DTO corrupts data seen by other requests without touching the source. `record` makes only field references final; wrap mutable `List`s with defensive copies.

~~~java
public record SearchSummary(
        long tenantId,
        java.util.List<Long> productIds
) {
    public SearchSummary {
        productIds = java.util.List.copyOf(productIds);
    }
}
~~~

Never cache request-scoped state, ORM entities with session-bound lazy relations, closeable streams, or objects holding sensitive contexts. With large object graphs, GC/reference retention matters just as much as TTL.

### 12.3. Weak/Soft References Do Not Replace Intentional Sizing

Caffeine supports reference policies like `weakKeys`, `weakValues`, and `softValues`. They couple entry lifetimes to GC, making **hit rates unpredictable**, and must never replace `maximumSize`/`maximumWeight` as a lazy OOM shield.

| Policy | Key behavior | When to consider |
| --- | --- | --- |
| Strong references (default) | Retains keys/values until expiry/eviction/invalidation | Usually the clearest, most measurable baseline |
| `weakKeys` | Entries disappear once key loses strong refs; compares keys by **identity** rather than `equals` | Only when key object lifetime and identity semantics genuinely fit |
| `weakValues` | Values can be GC'd, typically identity-based; hit rate fluctuates with GC | Rare edge cases, only after trying proper sizing |
| `softValues` | Retention depends unpredictably on heap pressure/GC; not a hard cap | Usually avoid for caches needing stable latency/hit rates |

If keys are freshly allocated every request while `weakKeys` compares by object identity, two equal records **miss every time**. Enabling weak references as a "RAM optimization" without understanding identity equality can tank hit rates to near zero.

## 13. Write Frequency and Consistency Determine TTL/Invalidation

Choosing `expireAfterWrite` from "how many updates/minute?" is not enough. Equally vital are **how fast updates must appear on reads** and what happens when invalidation events drop.

### 13.1. Post-Commit Invalidation

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as DB Primary
    participant E as Event/Outbox
    participant C as Caffeine L1
    participant R as Reader
    W->>D: UPDATE -> COMMIT revision 42
    D-->>W: Commit OK
    W->>E: Emit invalidation intent rev 42
    E->>C: invalidate(key)
    R->>C: get(key)
    C-->>R: miss
    R->>D: Load revision 42
~~~

This is the **happy path**, not an atomic DB–JVM transaction. If the process crashes post-commit before emitting, Caffeine retains stale data. Transactional outboxes persist intent alongside source commits for recovery, yet consumers still see lag, retries, duplicates, and out-of-order delivery.

On a single pod, direct post-commit invalidation may suffice within stale tolerance. Across multiple pods, **every local cache** must receive invalidations or use revisions/epochs/hard TTLs to bound staleness. Deleting Redis L2 does not clear L1 on sibling pods.

### 13.2. Reader Writing Stale Data After Invalidation

~~~text
t0 Reader A cache miss, SELECT primary -> revision 41
t1 Writer B UPDATE primary -> COMMIT revision 42
t2 Writer B cache.invalidate(K)
t3 Reader A cache.put(K, revision 41)
t4 Reader C reads cache -> revision 41
~~~

`invalidate` **is not a fence** stopping a slow loader from re-inserting stale snapshots. For eventual display data, TTLs and detection cap damage; for stricter contracts, use versioned keys, durable revision fences/epochs that survive entry deletion, or authoritative source checks. `cache.asMap().compute` compares/writes **atomically inside the local map**, yet cannot join DB transactions or prevent regression once the newer entry was deleted.

### 13.3. Replica Lag Extends Staleness on Reloads

~~~text
10:00:00 DB primary commits rev 42
10:00:01 read replica still at rev 41
10:00:01 Caffeine misses -> loader reads replica rev 41
10:00:01 cache.put(rev 41) with 60s TTL
10:00:03 replica catches up to rev 42
~~~

By 10:00:03 the replica is caught up, yet Caffeine can keep serving rev 41 until TTL/invalidation. **TTL is not an absolute bound from DB commit** when loaders read lagging replicas; enforce read preferences or minimum revisions if fresh data is required.

### 13.4. Never Use Caches to Decide Transactions

A cache hit is fine for displaying a product name, not for deducting inventory or confirming payments. Decisions like "sell only if stock suffices" or "is actor still allowed to act?" must read and conditionally update at the authoritative source. Caffeine accelerates **UI reads**, never replacing business locks or transactions.

## 14. Spring Cache with Caffeine: Choose Policies per Cache Name

Spring Cache provides `@Cacheable`, `@CachePut`, and `@CacheEvict`. It does not infer per-data TTLs automatically: **`CaffeineCacheManager`** and each underlying cache determine capacity and expiry.

### 14.1. Configuring a Cache Group Sharing One Policy

~~~java
// CatalogCachingConfig.java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CatalogCachingConfig {
    @Bean
    CaffeineCacheManager cacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager("productCards");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(45))
                .recordStats());
        return manager;
    }
}
~~~

~~~java
// CatalogCacheAdapter.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CatalogCacheAdapter {
    private final ProductCardRepository repository;

    public CatalogCacheAdapter(ProductCardRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productCards",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()",
        sync = true
    )
    public ProductCard load(ProductKey key) {
        return repository.findFromPrimary(key).orElse(null);
    }
}
~~~

This creates a **local cache** with a 45-second TTL; the adapter method is skipped on cache hits by the Spring proxy. Hence **authorization/validation must run at a boundary invoked on every request**, and keys must carry full scope. `sync=true` asks the provider to synchronize same-key loading within supported scope; for Caffeine, that is JVM-local, not a distributed lock.

### 14.2. Why Not Share One Policy Across All Cache Names?

`productCards` might use 45s TTL and 20,000 entries, `countryCodes` a long TTL and 200 entries, and `negativeProductLookups` just 10s. Passing one builder to a shared `CaffeineCacheManager` forces **identical settings onto mismatched caches**. Register individually configured `CaffeineCache` instances, use separate mapped managers, or use the Caffeine API directly when policies diverge.

Never assume every Spring/provider version supports per-entry TTLs via `@Cacheable`. Verify framework/provider semantics, especially around null caching, `Optional.empty`, and `sync=true`.

### 14.3. Self-Invocation and Eviction Timing

Under proxy-based Spring Cache, a method calling another `@Cacheable` method on `this` in the same bean **bypasses advice**. If `@CacheEvict` runs before DB commit or inside a transaction that later rolls back, cache state diverges from reality. Design clean bean boundaries, transaction-aware operations, or **post-commit** events, and test actual call paths.

Spring `@Transactional` does not make an in-JVM cache atomic with DB transactions. Reliable invalidation across crashes needs retries/outboxes and monitoring; adding an annotation never eliminates stale races.

### 14.4. Multiple Instances and Redis L2

Combining Caffeine L1 and Redis L2 gives each tier its own TTL, capacity, serializer, and invalidation. L1 hits **skip Redis**, so fresher L2 data can remain hidden behind stale L1 entries. Use two tiers only when measurements show latency/source gains outweigh coherence costs, with an explicit freshness contract.

## 15. Policy Selection Matrix by Data Type

The matrix below lists **starting hypotheses to test**, not numbers to copy blindly to production. Validate each choice against your actual sources, key distributions, load budgets, and freshness SLOs.

| Data type | Key traits | Starting configuration/architecture | What must be guarded |
| --- | --- | --- | --- |
| **Public ProductCard** | Read-heavy, small values, skewed hotness, occasional updates | `maximumSize` + `expireAfterWrite`; `Cache.get` coalescing; stats | Post-publish/update invalidation; never mix locale/tenant |
| **Versioned immutable lookups (CountryCode)** | Few keys, unchanged within a version | Long TTL or `expireAfterAccess`, small size, versioned keys | Bump key/epoch on dataset updates; never mutate values |
| **Multi-filter search results** | Huge key cardinality, changing payloads, many keys/page | Short TTL, tight capacity/admission; skip caching rare queries | Combinatorial filter RAM blowup; index lag and invalidation |
| **CPU-heavy aggregated reports** | Very costly misses, versioned by period, large payloads | Period/snapshot keys, `maximumWeight`/size; coalescing/async loaders | Timeouts/bulkheads, complete param keys, block stale overwrite |
| **Displayed prices** | Frequent updates, brief UI staleness tolerable | Short TTL + invalidation/revision, source read when needed | Never use cached price to confirm checkout |
| **Inventory counts for decisions** | Write-heavy, contended, must be exact at commit | Cache for display only if needed; confirm at DB/source | Never oversell from a Caffeine hit |
| **Revoked permissions** | Security-critical, instant effect possible | Avoid long decision caching; strong source/version checks | Revocation must take effect within contract |
| **NotFound on valid IDs** | Repeats often, yet new IDs can be created | Typed `Missing`, short negative TTL, bounded admission | Never cache DB errors/403 as Missing; invalidate after CREATE |
| **Per-user/tenant personal data** | Needs tight scope and deletion compliance | Scoped caching with strict policies or avoid caching | Data leaks, stale data after deletion/revocation |
| **Large blobs / media** | High memory cost, low JVM reuse | CDN/object storage; cache small metadata only | Heap/GC and per-pod memory amplification |
| **Displayed exchange rates** | External feed updates on defined freshness schedule | TTL aligned with feed cadence + refresh/fallback | Never mistake stale quotes for guaranteed trade rates |

### 15.1. Do Not Choose by Domain Name Alone

"Price" on a catalog page and "price" inside a checkout transaction are **two separate read paths** with different freshness contracts. Likewise, "permission" used to hide UI buttons never replaces backend execution authorization. Tailor policies to **how results are used**, not merely DTO or table names.

### 15.2. UPDATE and DELETE Events May Require Different Policies

- **UPDATE title:** stale values show slightly outdated display text, acceptable within stale budget.
- **DELETE product:** stale values can expose deleted items; requires prompt invalidation/revision handling.
- **DELETE personal data or revoke permissions:** carries strict security/compliance deadlines; "wait for TTL" is unacceptable.
- **CREATE after NotFound:** negative entries hide newly created entities; requires invalidation and read-your-writes handling.

Never treat a single `expireAfterWrite` as a universal answer for all four mutation types.

## 16. Making Decisions via Measured Candidate Comparisons

Instead of debating "is 30s or 60s TTL better?", define **hypothesis-driven** candidates and benchmark on identical workloads.

### 16.1. Three Candidates for ProductCard

| Candidate | Policy | Hypothesis | Risk |
| --- | --- | --- | --- |
| A | `maximumSize(5_000)`, write TTL 15s, no refresh | Low RAM, short stale age | Higher misses and source QPS |
| B | `maximumSize(20_000)`, write TTL 45s, post-commit invalidation | Balances RAM and reuse | Delayed invalidation causes staleness; test bursts |
| C | `maximumSize(20_000)`, refresh 30s, expire 180s, source bulkhead | Reduces waits on hot-key reload | Serves stale during refresh; higher background I/O |

Run under identical request traces/distributions, holding pod count, dataset, source capacity, and UPDATE/DELETE rates constant. When testing warm caches, distinguish warmup from steady state. A winner at 99% warm hit rate can fall apart on cold starts after deployment.

### 16.2. Evaluate Multi-Objective Targets, Not Hit Rate Alone

The system must simultaneously meet:

~~~text
API p95/p99 latency       <= published SLO
DB/API source QPS         <= safe source ceiling
Live heap / GC pauses     <= JVM budget
Stale reads               <= business freshness budget
Errors/timeouts           <= reliability SLO
Cross-tenant access       = zero allowed
~~~

Never collapse these constraints into a single composite score that hides correctness bugs. A candidate with amazing p99 that leaks cross-tenant data or honors revoked permissions must be rejected **regardless of hit rate**.

### 16.3. Rough Latency Formula for Forming Hypotheses

Suppose average cache hit takes 0.1 ms, miss to source takes 20 ms, and hit rate is 80%. Ignoring overhead and queuing:

\[
E[L]\approx 0.8\cdot 0.1+0.2\cdot20=4.08\text{ ms}
\]

This is an **idealized mean**, not a p99 prediction. When 20% misses hit concurrently, source pools saturate and miss latency jumps multiple times; refreshes or aligned TTLs can also trigger bursts. Users feel p95/p99, not just mean latency.

### 16.4. Measuring True Source-Load Reduction

~~~text
Cache hit ratio       = hitCount / (hitCount + missCount)
Source load ratio     = actualSourceLoads / applicationRequests
Source load reduction = 1 - sourceLoadsWithCache / baselineSourceLoads
~~~

Compare only runs with matching workloads. `missCount` does not always equal `sourceLoads`: concurrent same-key misses can coalesce onto one loader; with L1 + Redis L2, L1 misses can hit L2 without touching DB. Conversely, retries or background refreshes raise source attempts beyond what hit/miss counters show.

### 16.5. Write Rate Drives Invalidation Cost

10 updates/minute behaves very differently from 10,000 updates/second. Measure invalidations/s, unique affected keys, L1 replicas across pods, event lag, post-invalidation misses, and peak source QPS. For write-heavy data allowing zero staleness, caching may **cost more than reuse ever repays**.

## 17. Operational Metrics and Misconfiguration Symptoms

| Symptom | Likely cause | What to measure/adjust |
| --- | --- | --- |
| Low hit rate, high evictions | `maximumSize` too small or high key cardinality | Windowed working set, key reuse, memory; admission/sizing |
| Low hit rate, near-zero evictions | TTL too short or non-repeating keys | Expiration, cardinality, source load; consider skipping cache |
| High hit rate yet stale data | TTL too long, `expireAfterAccess` on mutable data, broken invalidation | Commit-to-visible lag, revision gap, event lag; fix consistency |
| Heap/GC spikes | Large values, too many entries, retained object graphs | Live heap, allocations, value size, weights, max bounds |
| Periodic p99 spikes | Synchronized key expirations | TTL alignment, miss bursts, DB pool; jitter/refresh/source caps |
| High loader error rates | Slow source, overly tight timeouts, unbounded retries | Error types, load durations, executor queues, circuit breakers |
| High refresh QPS with little gain | Hot keys refreshing too aggressively | Refresh rate, DB QPS, version churn, stale SLO |
| New pods spike DB QPS | Cold Caffeine L1s missing together | Warmup, single-flight, source concurrency/Redis L2 |
| `NotFound` dominates entries | Bot/random IDs or overly long negative TTL | Negative reuse, RAM, input validation, rate limits |
| `weakKeys` cache hits near 0 | Fresh key instance per request under identity equality | Verify `weakKeys`/equality; revert to strong keys |
| L1 and L2 return different revisions | Slow invalidation, independent TTLs, replica lag | Versions/epochs and per-tier checks, not hit rate alone |

### 17.1. Keep Caffeine Stats Separate from Source Metrics

~~~java
// Cache created with recordStats().
var snapshot = cards.stats();
System.out.println("hits=" + snapshot.hitCount());
System.out.println("misses=" + snapshot.missCount());
System.out.println("loadSuccess=" + snapshot.loadSuccessCount());
System.out.println("loadFailure=" + snapshot.loadFailureCount());
System.out.println("evictions=" + snapshot.evictionCount());
System.out.println("estimateSize=" + cards.estimatedSize());
~~~

`stats()` reports only what **Caffeine observes through its cache API**, not all DB queries in the app. If a service calls the repository directly and calls `cache.put`, Caffeine does not increment loader counts the way loader APIs do. Instrument repositories/DB, API latency, GC, and invalidation events separately.

### 17.2. Control Cardinality and Avoid Data Leaks in Metrics

Never tag Prometheus/Micrometer metrics with raw keys, userIds, unbounded tenant IDs, tokens, or sensitive query strings; they explode time-series counts and leak secrets. Use cache name, operation, outcome, layer, loader error class, and size buckets. Use sampled, masked, access-controlled tracing for hot-key debugging.

## 18. Testing Configuration Choices: Time, Capacity, Concurrency, and Failures

A cache policy is never proven by one "get returns the right value" unit test. Test **entry validity**, **actual source load**, and **behavior under competing concurrent events**.

### 18.1. Testing TTL with a Fake Ticker Instead of Sleep

~~~java
// CaffeinePolicyTest.java - JUnit 5
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class CaffeinePolicyTest {
    @Test
    void expireAfterWriteDoesNotResetOnRead() {
        AtomicLong nanos = new AtomicLong();
        Cache<String, String> cache = Caffeine.newBuilder()
                .ticker(nanos::get)
                .expireAfterWrite(Duration.ofSeconds(10))
                .build();

        cache.put("k", "rev7");
        nanos.addAndGet(Duration.ofSeconds(9).toNanos());
        assertEquals("rev7", cache.getIfPresent("k"));

        // Despite reading at second 9, write TTL expires at second 10.
        nanos.addAndGet(Duration.ofSeconds(1).toNanos());
        assertNull(cache.getIfPresent("k"));
    }

    @Test
    void expireAfterAccessResetsOnAccess() {
        AtomicLong nanos = new AtomicLong();
        Cache<String, String> cache = Caffeine.newBuilder()
                .ticker(nanos::get)
                .expireAfterAccess(Duration.ofSeconds(10))
                .build();

        cache.put("k", "rev7");
        nanos.addAndGet(Duration.ofSeconds(9).toNanos());
        assertEquals("rev7", cache.getIfPresent("k"));

        nanos.addAndGet(Duration.ofSeconds(9).toNanos());
        assertEquals("rev7", cache.getIfPresent("k"));

        nanos.addAndGet(Duration.ofSeconds(10).toNanos());
        assertNull(cache.getIfPresent("k"));
    }
}
~~~

This test uses `AtomicLong` as a monotonic clock for Caffeine; zero `Thread.sleep` keeps it machine-independent. These two tests distinguish **expiry** policies without proving rev 7 stays valid after source commits.

### 18.2. Testing Capacity Without Assuming Strict LRU Ordering

~~~java
@Test
void capacityIsBoundedAfterMaintenance() {
    Cache<Integer, String> cache = Caffeine.newBuilder()
            .maximumSize(2)
            .build();

    cache.put(1, "A");
    cache.put(2, "B");
    cache.put(3, "C");
    cache.cleanUp();

    assertTrue(cache.estimatedSize() <= 2);
    // Do not assert which exact key left: policy is not strict LRU.
}
~~~

In real projects, add payload size tests, `maximumWeight`, and heap metrics. A 3-entry unit test cannot predict W-TinyLFU admission across millions of keys.

### 18.3. Testing Coalescing for Same Key and Distinct Keys

~~~java
@Test
void concurrentGetLoadsOnceForSameKey() throws Exception {
    var cache = Caffeine.newBuilder().<String, String>build();
    var loads = new java.util.concurrent.atomic.AtomicInteger();
    var start = new java.util.concurrent.CountDownLatch(1);
    var loading = new java.util.concurrent.CountDownLatch(1);
    var release = new java.util.concurrent.CountDownLatch(1);
    var pool = java.util.concurrent.Executors.newFixedThreadPool(8);

    try {
        var futures = new java.util.ArrayList<
                java.util.concurrent.Future<String>>();
        for (int i = 0; i < 8; i++) {
            futures.add(pool.submit(() -> {
                start.await();
                return cache.get("hot", key -> {
                    loads.incrementAndGet();
                    loading.countDown();
                    try {
                        if (!release.await(
                                3, java.util.concurrent.TimeUnit.SECONDS)) {
                            throw new IllegalStateException("Load timeout");
                        }
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(interrupted);
                    }
                    return "ok";
                });
            }));
        }
        start.countDown();
        assertTrue(loading.await(3, java.util.concurrent.TimeUnit.SECONDS));
        release.countDown();
        for (var f : futures) {
            assertEquals("ok",
                    f.get(3, java.util.concurrent.TimeUnit.SECONDS));
        }
        assertEquals(1, loads.get());
    } finally {
        release.countDown();
        pool.shutdownNow();
    }
}
~~~

This test method fits inside `CaffeinePolicyTest` above (same imports) and needs Java 17+/JUnit 5. It shows single-flight for one key inside one JVM; also test 8 distinct keys to ensure no global lock bottleneck, plus loader exceptions, NotFound, timeouts, and caller cancellation.

### 18.4. Refresh Tests Must Control Both Access Timing and Loaders

For `refreshAfterWrite`, key test steps are:

1. Load revision 7 initially; observe one source call.
2. Advance fake ticker past the refresh threshold **without reading**; verify no automatic reload is assumed.
3. Trigger a read while gating the rev 8 loader via latch; assert rev 7 returns while refreshing if policy expects it.
4. Release latch, await refresh completion, verify revision 8 and source load count.
5. Force refresh to throw; verify errors never turn into Missing or fake snapshots.
6. Advance ticker to `expireAfterWrite` without a succeeded refresh; verify hard expiry/fallback.

Never use `sleep(100)` to guess "refresh probably finished"; use controllable test doubles/executors or await explicit completion signals with deadlines.

### 18.5. Correctness and Failure Test Matrix

| Scenario | Minimum expectation |
| --- | --- |
| Same `productId` across two tenants | Never share keys or Found/Missing across scopes |
| Value locale differs from key | Blocked from caching or never returned wrongly |
| DB timeout/500 | Never cached as NotFound; errors/fallbacks follow contract |
| NotFound becomes Found after CREATE | Negative entry cleared or bypassed by revision/read-your-writes |
| Reader loads rev 7, writer commits rev 8, reader puts | Race detected; staleness stays within contract |
| Lagging DB replica | Never treat fresh `expireAfterWrite` as fresh source revision |
| Redis L2 failure | Fallback stays within source budget; L1 stale not served unless allowed |
| Unique key per request | Cache never grows unboundedly or evicts hot keys via pollution |
| Burst of hot keys expiring together | DB pool/QPS protected by source caps |
| Multiple pods cold-starting together | Local single-flight never mistaken for cluster-wide |
| `weakKeys` with newly allocated keys per request | Check key equality/hit rate; avoid accidental identity mismatches |
| Caller mutates value | Defensive copies/immutable values prevent corruption |
| Stats enabled/disabled | Counts match actual cache API calls |

Benchmarks require representative load, whereas **deterministic concurrency tests** require barriers/latches; both complement each other. Never flood production sources with live user data for experiments.

## 19. Real-World Configuration Evaluation Scenarios

### Scenario A — Using expireAfterAccess for Product Cards

Product 982 is read every second. The cache uses `expireAfterAccess(10 minutes)` with no invalidation. An admin updates the product name in DB. Thirty minutes later, Caffeine still returns the old name because the hot key is never "idle" for 10 minutes.

**Evaluation:** Access TTL optimizes hot-key retention, not mutable value staleness. If UI allows 60s staleness, use `expireAfterWrite` within bounds plus post-commit invalidation; if stricter, add revisions/source checks. Measure commit-to-visible lag, not just hit rate.

### Scenario B — `maximumSize(100_000)` Triggers Long JVM GC Pauses

Values range from 1 KB to 3 MB. A 100,000-entry report cache holds many huge objects while staying below the entry-count cap.

**Evaluation:** Entry counts ignore payload variance. Try `maximumWeight` with a sound estimator, move huge reports off heap, or skip caching rare reports. Profile live heap, p99 GC pauses, value size p95/p99, eviction frequency, and net benefit. Never treat weights as exact bytes without measuring.

### Scenario C — Negative Caching Causes 404s for New Products

Missing ID 982 was cached with a 5-minute negative TTL. One minute later, a writer CREATEs it; one pod's L1 keeps returning Missing despite DB and Redis L2 having it.

**Evaluation:** Size negative TTLs to post-CREATE tolerance; add multi-pod invalidation, version tokens/read-your-writes, or bypass negative cache for creators. If Missing came from replica lag, never cache it as authoritative proof.

### Scenario D — Refresh Drives Up Source QPS

A team switches from 60s write TTL to `refreshAfterWrite(5s)` across 100,000 keys; many keys get read frequently across independent per-pod Caffeine caches. Redis/DB load spikes even though API p99 dipped slightly.

**Evaluation:** Refresh cuts read-path waiting, yet **is not free**. Count source loads split by initial vs. refresh, refresh failures, executor queues, pod counts, and bandwidth. Widen refresh intervals, limit refreshes to truly worthy hot keys, add source bulkheads, or drop refresh. Never remove hard expiry when staleness caps matter.

### Scenario E — WeakKeys Drops Hit Rate Near Zero

Every request instantiates `new ProductKey(42, 982, "vi")`. Two records satisfy `equals`, yet Caffeine `weakKeys()` compares keys by object identity.

**Evaluation:** Keep default strong keys when expecting value/`equals` deduplication. `weakKeys` is not a universal RAM saver; test hit rates and object lifetimes on workloads creating fresh keys. Set capacity/TTLs explicitly before using special reference policies.

### Scenario F — High Hit Rate Yet Revoked Permissions Stay Active

`canEdit(user, document)` is cached for 10 minutes with a 99.9% hit rate. An admin revokes permission immediately, yet one pod keeps returning `true`.

**Evaluation:** That is a security bug, not a "successful" hit. Evaluate permissions at an authoritative source honoring revocation SLAs, or use reliable versioning/invalidation failing closed. Sensitive auth data often should not be cached this way; never sacrifice authorization integrity for p99.

### Scenario G — 1 Million Arbitrary Queries Cached for 24 Hours

A search API receives endless filter combinations that rarely repeat. With `maximumSize(50_000)` and a 24-hour TTL, entries churn continuously and truly hot searches miss.

**Evaluation:** The root cause is **high key cardinality and low reuse**. Constrain filters/batches, normalize queries, cache only popular queries, enforce strict capacity/admission, and shorten TTLs. Caffeine's admission helps, yet cannot invent reuse for one-off keys. Raising TTL makes it worse.

### Scenario H — Two Pods Hold Different Versions Despite Updated Redis

Pod A has Caffeine rev 41, Pod B rev 42, Redis L2 rev 42. Pod A keeps hitting locally without asking L2.

**Evaluation:** L1 and L2 have separate lifecycles. Enforce TTL/hard age limits, invalidation events/epochs, or version checks per SLA. Measure per-pod staleness/commit-to-visible and recovery when events drop. Adding Redis without coherent L1 invalidation/reads does not sync L1 automatically.

### Scenario I — Costly CPU Math Cached with Under-Scoped Key

A statistical computation depends on `period`, `tenant`, `currency`, and `algorithmVersion` and takes 2 seconds. A developer keys it solely by `period` to boost reuse, leaking cached results across tenants.

**Evaluation:** That is a **broken cache key**, not a TTL bug. Keys must include every input affecting outputs plus caller permission checks. For deterministic versioned functions, versioned keys with long TTL/weight bounds work well—paired with CPU caps, async loaders, and duplicate-load coalescing.

### Scenario J — Enabling Refresh to Stop Stampedes Yet DB Overloads Post-Deploy

20 new pods boot with empty caches; first requests all miss. `refreshAfterWrite` has no existing entries to refresh, so every pod cold-loads from DB.

**Evaluation:** Refresh only acts on **existing eligible entries**, never turning cold misses into hits. Use selective warmup, Redis L2 where justified, source concurrency caps, and per-JVM single-flight; add distributed coordination only when measurements prove multi-pod cold misses overwhelm the source.

## 20. Data-Driven Configuration Selection Checklist

- [ ] Identified source of truth, freshness SLO, data owner, and when caching must never decide business outcomes.
- [ ] Measured read/write ratios, key cardinality, hot-key skew, windowed working sets, and burst rates.
- [ ] Measured value sizes, memory/GC, and per-pod L1 replication; never equated `maximumSize` with bytes.
- [ ] Chose `maximumSize` for uniform values or `maximumWeight`/weigher for wide payload variance.
- [ ] Understood Caffeine's admission/eviction is not pure LRU; tested under realistic traces.
- [ ] Chose `expireAfterWrite` to cap age since write; never relied on `expireAfterAccess` alone for mutable data without invalidation.
- [ ] When combining write/access expiry, verified expiry rules and source miss capacity.
- [ ] When using `refreshAfterWrite`, verified it is access-driven, may serve stale during load, and is not an unconditional periodic job.
- [ ] Enforced timeouts, executors/bulkheads, retry budgets, and separate refresh vs. initial load metrics.
- [ ] Chose manual `Cache`, `LoadingCache`, or `AsyncLoadingCache` by load path without mistaking async for non-blocking DB I/O.
- [ ] Never cached NotFound from source errors, 403s, or replica lag; typed `Missing` has short negative TTL and post-CREATE invalidation.
- [ ] Keys are stable, immutable, scoped by tenant/locale/projection/permissions; auth runs even on cache hits.
- [ ] Values are reference-safe without dangerous mutable objects, sessions, or streams.
- [ ] Avoided weak/soft references as lazy sizing replacements; understood identity equality and GC-driven eviction.
- [ ] Defined post-commit invalidation/refresh handling slow-reader stale-overwrite races.
- [ ] Multi-pod / Redis L2 setups address L1 coherence, event lag, fallbacks, and cold starts.
- [ ] Spring Cache setups verified per-cache-name `CacheManager`, proxies/self-invocation, `sync=true`, and transaction boundaries.
- [ ] Metrics track Caffeine hits/misses, load success/failure, evictions, source QPS, p95/p99, live heap, GC, and stale violations.
- [ ] Tests use fake tickers for expiry, barriers for concurrent loaders, plus errors, NotFound, invalidation, multi-tenant, and cold starts.
- [ ] Benchmarked at least two candidates on **the same workload** with canary/rollback, disqualifying fast configs that violate correctness.

**Remember:** **Good Caffeine configuration flows from data traits and staleness tolerance, never copied TTL/size numbers.** For small, read-heavy, slow-changing data, start with capacity bounds + `expireAfterWrite` and measure. For large values, check weights and heap. For costly misses, consider coalescing/refresh while protecting sources. For commit-exact or revocation-sensitive data, restrict caches to display support or skip caching. Always evaluate **latency, source load, capacity, and correctness together**.

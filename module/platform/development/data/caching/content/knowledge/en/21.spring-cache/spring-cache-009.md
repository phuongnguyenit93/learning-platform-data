# Using `sync` and Verifying Library Support

When a cache entry just expired, many requests can simultaneously see a **cache miss** and query PostgreSQL at the same time. For a hot product receiving 8,000 requests/second with a 250 ms source query, roughly 2,000 requests can arrive before the first load completes. A sound cache should not only hold results after loading, but also consider **whether to coordinate concurrent requests loading the same key**.

Spring Cache offers `@Cacheable(sync = true)` to *ask* the cache library to synchronize value loading. However, **Spring Cache is an abstraction, not a lock service**. Actual effectiveness depends on the `CacheManager`, `Cache` implementation, library version, and deployment topology. Caffeine can coalesce loads within one cache instance/JVM; shared Redis reduces cold misses once populated, yet **does not automatically ensure only one loader across all JVMs** merely by enabling `sync=true`.

This lesson, **"Using `sync` and Verifying Library Support"**, belongs to the **Spring Cache** chapter of the **DATA_CACHING** module. The module's goal is to reduce latency and source load while controlling correctness, freshness, and capacity; practicing cache keys, TTL, eviction, invalidation, stampede prevention, and distributed caching with **Caffeine, Redis, and Spring Cache**, then measuring operational results. Here we clarify **the semantics of `sync=true`, annotation restrictions, the provider API Spring invokes, how to test support in practice, and what additional safeguards are needed across multiple JVMs**.

## 1. What problem is same-key load coalescing solving?

Suppose a catalog application has a method:

```java
ProductCard findCard(UUID tenantId, UUID productId) {
    return repository.loadCard(tenantId, productId);
}
```

With standard `@Cacheable`, the first request loads data and populates the cache. Yet when 100 concurrent requests **arrive before the cache is populated**, some cache implementations let multiple requests enter the method, causing **duplicate source queries**.

```mermaid
sequenceDiagram
    participant R1 as Request A
    participant R2 as Request B
    participant C as Cache
    participant DB as PostgreSQL
    R1->>C: GET key K
    R2->>C: GET key K
    C-->>R1: Miss
    C-->>R2: Miss
    R1->>DB: Load K
    R2->>DB: Load K
    DB-->>R1: Rev 17
    DB-->>R2: Rev 17
    R1->>C: PUT K
    R2->>C: PUT K
```

Two duplicate operations occur:

1. **Loading the same key**: A and B both query PostgreSQL for K.
2. **Writing the same key**: A and B both put results into the cache, potentially arriving out of order.

`sync=true` targets **the first problem** when the cache provider supports it. It **does not solve** the second problem of source-revision ordering, and certainly does not make Redis + PostgreSQL an atomic transaction.

### Distinguishing key terms

| Term | Meaning |
| --- | --- |
| **Cache hit** | Valid value already present, returned immediately |
| **Cache miss** | No valid entry exists in the cache |
| **Single-flight/load coalescing** | Multiple callers for the same key share one load operation |
| **Per-key synchronization** | Coordinates per key without necessarily blocking other keys |
| **Global mutex** | Broad lock that can make unrelated keys wait on one another |
| **Distributed coordination** | Coordination across multiple processes/nodes |
| **Backpressure** | Capping in-flight loads or waiting callers |
| **Freshness/version guard** | Preventing serving or writing stale copies violating data contracts |

**Load coalescing is not a cache hit.** Subsequent callers wait on an in-flight loader and only receive the result once the loader finishes.

## 2. What is `@Cacheable(sync = true)`?

In Spring Cache, `@Cacheable` caches a method's return value. The `sync` attribute asks the cache provider to attempt **synchronizing value computation** when multiple threads request the same key.

```java
@Cacheable(
    cacheNames = "productCard",
    key = "#p0.toString() + ':' + #p1.toString()",
    sync = true
)
public ProductCard read(UUID tenantId, UUID productId) {
    return repository.loadCard(tenantId, productId);
}
```

Intended behavior:

```text
Thread A -> cache miss K -> becomes loader for K
Thread B -> also needs K -> waits/coalesces onto loader K
Thread C -> also needs K -> waits/coalesces onto loader K

When A finishes:
  Cache receives value K
  A/B/C receive corresponding results

Ideal repository calls for this wave: 1
```

This is **expected behavior when the provider actually supports synchronized loading**, not an unconditional guarantee across all cache adapters.

### How does `sync = false` differ?

By default `sync` is disabled. On the normal cache-miss path, you may see:

```text
lookup miss -> call method -> put
lookup miss -> call method -> put
lookup miss -> call method -> put
```

A provider might optimize concurrency at its own layer, yet **you must never assume `@Cacheable` performs per-key single-flight by default**.

### Roles of Spring vs. the provider

- **Spring interceptor** resolves the operation, key, cache, and loader callable.
- **Spring `Cache` API** exposes get-or-compute via `get(key, Callable)`.
- **Provider `Cache` implementation** decides how that call actually coordinates threads.
- **Data source** still determines what query runs and the consistency level of the result.

Good practice is **enabling the option and verifying against the real provider**, rather than glancing at annotation syntax and concluding "stampede solved".

## 3. Execution path when `sync=true`

A simplified view of the control flow:

```mermaid
flowchart TD
    R[Call via Spring caching proxy] --> K[Compute key, select single cache]
    K --> G[Cache.get key, Callable loader]
    G --> H{Provider finds valid entry?}
    H -->|Yes| V[Return value from cache]
    H -->|No| Q{Provider coalesces concurrently?}
    Q -->|Yes| L[One loader/key within provider scope]
    Q -->|No| M[Multiple loaders may execute]
    L --> DB[Execute method to read source]
    M --> DB
    DB --> P[Provider caches value per contract]
    P --> V
```

Key point: `sync=true` is not a fixed Java `synchronized` block placed around every method by Spring. It is **a cooperative mechanism delegated to the cache implementation**.

### Does not lock the whole system per method

If called concurrently:

```text
read(tenant-A, product-42)    -> key K1
read(tenant-A, product-42)    -> key K1
read(tenant-A, product-43)    -> key K2
```

Ideally the two K1 calls coalesce while K2 loads independently. However, a provider's actual locking scope may be wider than a single key, especially with locking writers or backends lacking per-key single-flight.

Therefore, never claim **every provider syncs strictly per key and unrelated keys are never blocked**. Test both **same-key** and **different-key** concurrency.

## 4. Restrictions of `@Cacheable(sync=true)`

Under the Spring Cache contract, synchronized mode carries key limitations:

1. **Only one cache** may be specified for an operation using `sync=true`.
2. **Never use `unless`** with this synchronized operation.
3. **Do not combine a sync operation with other cache operations on the same method** in unsupported annotation combinations.
4. **The provider must support** synchronized get-or-compute semantics.
5. Locking/coalescing **is bounded by provider scope**, not spanning multiple JVMs by default.

Valid intent example:

```java
@Cacheable(
    cacheManager = "caffeineCacheManager",
    cacheNames = "productCardL1",
    key = "#p0 + ':' + #p1",
    sync = true
)
public ProductCard read(UUID tenantId, UUID productId) {
    return repository.loadCard(tenantId, productId);
}
```

### Never combine `unless` with `sync=true`

```java
// INVALID under sync cache operation restrictions:
@Cacheable(
    cacheNames = "productCard",
    key = "#p0",
    sync = true,
    unless = "#result == null"
)
public ProductCard read(UUID productId) {
    return repository.loadCard(productId);
}
```

`unless` needs to inspect **the result after the method runs** to decide whether to write, whereas `get(key, Callable)` delegates loading and storing to the provider. Spring does not allow `unless` in this mode.

**If you need result-based cache skipping, design differently:** use an explicit outcome type, a cache adapter with admission control, or a non-`sync` path paired with an alternative duplicate-load control. Never strip `unless` and accidentally begin caching nulls/negatives uncontrollably.

### Never specify multiple cache names

```java
// DO NOT USE: sync with multiple cache regions.
@Cacheable(
    cacheNames = {"productCardL1", "productCardL2"},
    sync = true
)
public ProductCard read(UUID id) {
    return repository.loadCard(id);
}
```

Even without `sync=true`, listing multiple cache names on one annotation **does not create a full-semantics L1→L2 hierarchy**. With sync mode, specifying multiple regions directly violates constraints.

### Never mix cache operations arbitrarily

Example to avoid:

```java
// DO NOT USE: mixing sync @Cacheable with @CachePut.
@Caching(
    cacheable = @Cacheable(cacheNames = "product", sync = true),
    put = @CachePut(cacheNames = "product")
)
public ProductCard read(UUID id) {
    return repository.loadCard(id);
}
```

`@CachePut` wants to execute the method and write the result; `@Cacheable` may skip the method on hits. Under sync mode, this combination violates the operation contract.

**Check for configuration errors both at startup and at runtime**, as detection timing varies by Spring version and execution path.

## 5. Can `condition` replace `unless`?

`condition` and `unless` mean different things:

- `condition` checks **before the cache operation takes effect**, typically from call parameters.
- `unless` checks **after the method runs**, to decide **not to cache**.

Example skipping cache when query is too long:

```java
@Cacheable(
    cacheNames = "catalogSearch",
    key = "#p0 + ':' + #p1",
    condition = "#p1.length() <= 80",
    sync = true
)
public SearchResult search(UUID tenantId, String query) {
    return repository.search(tenantId, query);
}
```

This is **parameter-based bypassing**. Test in your framework version to ensure the condition applies as intended.

However:

```text
condition: query.length <= 80
    -> known before loader runs

unless: result.size > 500
    -> known only after loader runs
```

**`condition` cannot replace `unless` for result-dependent rules**, such as payload > 1 MiB, 0 rows, exceptions, or stale source revisions. When post-load admission is needed, place the policy in an adapter or choose another strategy.

## 6. Which API does Spring call to request synchronized loading?

A central Spring Cache API method is:

```java
<T> T get(Object key, Callable<T> valueLoader);
```

Meaning: return the existing value or invoke `valueLoader` on miss. The interface contract aims to support **synchronized loading**, yet does not mandate identical algorithms or lock scopes across all implementations.

Direct call example:

```java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;

class CacheAdapter {
    private final CacheManager manager;
    private final ProductRepository repository;

    CacheAdapter(CacheManager manager, ProductRepository repository) {
        this.manager = manager;
        this.repository = repository;
    }

    ProductCard read(ProductKey key) {
        Cache cache = manager.getCache("productCard");
        if (cache == null) {
            throw new IllegalStateException("Missing productCard cache region");
        }
        return cache.get(key, () -> repository.loadCard(key));
    }
}
```

**The question is not just "does the cache have this `get` method?", but "how does it execute loaders when 100 threads request K simultaneously?"**

One implementation may use atomic concurrent computation; another might run non-atomic steps or lock broader scopes than a single key. Test each provider and version using **real concurrency experiments against the real cache implementation**.

### What if the provider does not support it?

Never assume Spring injects a global lock on the provider's behalf. Depending on implementation and version, you may encounter **unsupported errors**, failure to coalesce as hoped, or a different synchronization scheme. Test:

- Does `get(key, Callable)` execute cleanly?
- Is the loader called once for the same key in one wave?
- Are unrelated keys blocked unnecessarily?
- When the loader throws, what do waiting followers receive?
- Across multiple instances, how much coordination actually occurs?

## 7. `@EnableCaching` and Spring proxies are prerequisites

A `@Cacheable(sync=true)` method **has no effect** if the caching interceptor is not enabled or callers bypass the Spring proxy.

Configuration:

```java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CacheFeatureConfiguration {
}
```

Service usage:

```java
import java.util.UUID;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductCardReader {
    private final ProductRepository repository;

    public ProductCardReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheManager = "caffeineCacheManager",
        cacheNames = "productCardL1",
        key = "#p0.toString() + ':' + #p1.toString()",
        sync = true
    )
    public ProductCard read(UUID tenantId, UUID productId) {
        return repository.loadCard(new ProductKey(tenantId, productId));
    }
}
```

Here `ProductRepository`, `ProductKey`, and `ProductCard` are application domain types that must be defined.

### Self-invocation trap

```java
@Service
class WrongProductService {

    public ProductCard controllerPath(UUID tenant, UUID product) {
        return this.readCached(tenant, product);
    }

    @Cacheable(cacheNames = "productCardL1", sync = true)
    public ProductCard readCached(UUID tenant, UUID product) {
        return repository.loadCard(new ProductKey(tenant, product));
    }
}
```

In standard Spring proxy mode, `this.readCached(...)` **bypasses the proxy** and skips the caching interceptor; `sync=true` cannot rescue it.

The cleanest approach: place cached readers in a **separate bean**, invoke through Spring-managed injection, and assert repository call counts in integration tests. If using AspectJ weaving, interception semantics differ and require specific configuration and testing.

### Test at the real boundary

Never write a unit test like:

```java
new ProductCardReader(repository).read(tenant, id)
```

and conclude `@Cacheable` is broken. That call **bypasses the Spring container/proxy**. Always include integration tests calling through a Spring-injected bean.

## 8. Caffeine: a provider suited for local single-flight

Caffeine is an in-process Java cache offering atomic per-key APIs such as `Cache.get(key, mappingFunction)`. Spring's `CaffeineCache` adapter delegates `get(key, Callable)` to those underlying primitives.

Configuration:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CaffeineCacheConfig {

    @Bean("caffeineCacheManager")
    public CacheManager caffeineCacheManager() {
        var manager = new CaffeineCacheManager("productCardL1");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .recordStats());
        return manager;
    }
}
```

With `@Cacheable(sync=true)` pointing to that manager, a wave of 100 threads requesting the same key inside **one cache instance** typically coalesces into one load.

**Still, its limits are clear:**

- It is **one Caffeine cache object in one JVM**.
- It does not coordinate Caffeine across other JVMs.
- It does not cap loader count if 20,000 distinct keys miss together.
- It does not guarantee loaded values match PostgreSQL's latest revision.
- It does not fan out invalidation when one instance updates the DB.
- It does not replace `maximumSize`, `maximumWeight`, TTL, and heap/GC monitoring.

### Why is native `Cache.get` useful as a baseline?

To separate Spring AOP issues from provider behavior, test directly:

```java
Cache<ProductKey, ProductCard> nativeCache =
    Caffeine.newBuilder().maximumSize(1000).build();

ProductCard result = nativeCache.get(
    new ProductKey(tenantId, productId),
    key -> repository.loadCard(key));
```

If direct Caffeine `get` coalesces cleanly yet `@Cacheable(sync=true)` does not, inspect **proxies, bean/cache names, cache adapters, and call paths**. If both coalesce in one JVM yet cluster-wide source loads stay high, that is a **distributed scope limit**, not necessarily a configuration bug.

## 9. Same key across multiple JVMs: local sync still produces multiple loaders

Suppose there are 12 Spring Boot instances. Each JVM holds its own `CaffeineCacheManager` and `productCardL1`.

```mermaid
flowchart TD
    LB[Load balancer] --> A[API JVM A]
    LB --> B[API JVM B]
    LB --> C[API JVM C]
    A --> CA[Caffeine A: local sync K]
    B --> CB[Caffeine B: local sync K]
    C --> CC[Caffeine C: local sync K]
    CA --> DB[(PostgreSQL)]
    CB --> DB
    CC --> DB
```

If all JVMs miss K together, you can observe:

```text
JVM A: 100 requests K -> one loader A
JVM B: 100 requests K -> one loader B
JVM C: 100 requests K -> one loader C
...
JVM L: 100 requests K -> one loader L

Ideal local sync result:
    1,200 same-key requests
    -> roughly 12 source loads, not 1
```

In general, with \(J\) JVMs and one same-key loader per JVM for **one steady miss wave**:

\[
N_{\text{load,cluster}}\approx J
\]

That is an **ideal single-wave estimate**, not an upper bound. Loader errors, retries, TTLs, invalidations, overlapping waves, or cache-bypassing paths can generate **more than \(J\) loads**.

**Spring `sync=true` is not a distributed mutex**, even when the annotation looks identical across all instances.

## 10. Redis provider: same annotation, semantics must be re-verified

Replacing Caffeine with Redis:

```java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productCardL2",
    key = "#p0.toString() + ':' + #p1.toString()",
    sync = true
)
public ProductCard read(UUID tenantId, UUID productId) {
    return repository.loadCard(new ProductKey(tenantId, productId));
}
```

Redis is a remote shared cache: multiple JVMs see the key once populated. That is a major win after **warmup**. Yet when the key is missing, 12 JVMs can all enter the loader branch **before any JVM writes the value**.

### Three distinct questions

1. **Redis holds shared key/value state**: after one successful write, other JVMs hit.
2. **Does the Spring Redis cache implementation deduplicate loaders within one application context?**: depends on version/provider.
3. **Is there distributed per-key single-flight across all JVMs?**: requires extra mechanisms/contracts, never implied by `sync=true`.

Do not claim broadly that **every `RedisCache` guarantees** a single cluster-wide loader, nor deny that specialized providers might implement custom coordination. Inspect the **cache implementation class/version**, writer config, and measure source loads under real contention.

### `RedisCacheWriter`: locking vs. non-locking

Spring Data Redis offers **locking/non-locking** cache writer options depending on version and configuration. They affect overlapping cache operations and contention costs.

Still, be careful:

- A locking writer **does not equate to** a fault-tolerant distributed per-key lock across all failure modes.
- Some Redis cache writer locking mechanisms scope by **cache region** rather than individual keys, affecting independent keys.
- Locking to sequence cache commands **does not replace PostgreSQL transactions**.
- Redis failovers, timeouts, lock leases, client crashes, and concurrent loaders must be tested separately.
- **Never pick a locking writer by name** and declare cluster-wide cache stampedes solved.

To learn actual behavior, test **two separate API instances**, the same key, real Redis, and measure **cluster-wide source invocations**—do not just read `@Cacheable(sync=true)`.

## 11. Simple in-memory providers also require testing

Not every cache provider is Caffeine or Redis. Spring can use `ConcurrentMap`-based implementations, JCache/JSR-107, or other adapters.

Questions to verify:

| Question | Why it matters |
| --- | --- |
| Does the provider support `Cache.get(key, Callable)`? | `sync=true` relies on suitable get-or-compute semantics |
| Does it genuinely coalesce the same key? | Having the API does not prove the source runs only once |
| Is sync scoped per key, cache, JVM, or cluster? | Impacts throughput and cluster-wide load |
| Are nulls/negative values cached? | `unless` cannot be used with `sync=true` |
| How are loader errors propagated to followers? | Avoid retry storms |
| How do entry TTL/size/eviction behave? | Single-flight does not keep data alive forever |
| What happens on invalidation mid-load? | Prevent stale fills per data contract |
| How do async/reactive providers behave? | Never assume identical behavior to synchronous caches |
| How are serialization/connection errors reported? | Distinguish misses from unavailable |
| Which provider did Spring Boot actually wire? | Avoid testing in-memory while production runs Redis |

**This verification checklist is part of using `sync`, not optional post-incident work.**

## 12. Support matrix: never assign an unconditional "Yes"

The table below is **a guide to what must be tested**, not a compatibility promise across every library version.

| Provider/implementation | Storage scope | Typical expectation | What must be proven |
| --- | --- | --- | --- |
| **`CaffeineCache`** | In-JVM | Coalesces same-key via local loader | Proxy intact, loader count=1 inside one JVM |
| **`ConcurrentMapCache`** | In-JVM | May leverage concurrent-map ops | Exact `get(key,Callable)` semantics in active version |
| **`RedisCache`** | Remote Redis | Shared entry after cache put | Same-key loads under *multi-JVM* contention |
| **JCache provider** | Implementation-defined | Depends on JCache provider | Per-key atomics, loader/errors, and multi-node behavior |
| **Custom `Cache`** | Design-defined | Zero guarantees until code is audited | What `get(key,Callable)` actually does |
| **Custom tiered Cache** | L1 + L2 | May coalesce at one tier | Fallthrough, promotion, deadlines, lock scope, invalidation |

A system using Caffeine in its test profile and Redis in production can **pass local single-flight tests while still suffering stampedes in production**. Run dedicated tests against **the exact production profile/provider**.

## 13. Verifying which `CacheManager` is active

Enabling `sync=true` while targeting the wrong manager produces completely unexpected behavior.

```java
@Cacheable(
    cacheManager = "caffeineCacheManager",
    cacheNames = "productCardL1",
    key = "#p0 + ':' + #p1",
    sync = true
)
public ProductCard read(...) {
    ...
}
```

Checks:

1. How many **`CacheManager` beans** exist in the Spring context?
2. Is `caffeineCacheManager` truly a `CaffeineCacheManager`?
3. Does `CacheManager.getCache("productCardL1")` return a `CaffeineCache`?
4. Do method calls pass through the caching proxy?
5. Which method's `@Cacheable` is actually executing?
6. Is a wrapper/custom cache hiding `get(key,Callable)` behavior?
7. Does the active config match production scope/TTL/serializer?

Diagnostic snippet (not intended to log on every request):

```java
CacheManager manager = applicationContext.getBean(
    "caffeineCacheManager", CacheManager.class);

org.springframework.cache.Cache cache =
    manager.getCache("productCardL1");

if (cache == null) {
    throw new IllegalStateException("Cache region not found");
}

System.out.println("Cache implementation: " + cache.getClass().getName());
```

Run this inside **controlled tests/diagnostics**, never printing class names or sensitive keys into per-request logs. The class name identifies the adapter, yet **does not prove behavior under concurrency**; load tests are still needed.

## 14. Do not confuse the annotation with Java `synchronized`

Writing:

```java
public synchronized ProductCard load(UUID id) {
    return repository.loadCard(id);
}
```

uses a Java object monitor lock that blocks multiple calls to that method even when keys differ. It:

- Fails to distinguish individual cache keys.
- Does not coordinate across other objects/JVMs.
- Can throttle overall service throughput.
- Does not ensure response freshness or DB commit safety.

Conversely, `@Cacheable(sync=true)` requests **cache-operation coordination** per key through the provider. Both share the word "sync" yet differ fundamentally in scope, lock timing, and concurrency.

### Never use a global lock to fix one hot key

A method-wide monitor makes `read(product-42)` block `read(product-43)` even though the keys are independent. If the DB slows down, API queues back up and p99 degrades.

Pick properly scoped mechanisms:

- Coalesce **same key**.
- Bulkhead **all source loads**.
- Distributed coordination **when multi-JVM duplicate source loads are too expensive**.
- Timeouts/queue budgets **for followers**.
- Version guards **for result correctness**.

## 15. Quantifying with vs. without single-flight

Suppose:

```text
Hot key: product p-42
Traffic: 8,000 GET/s
Source load: 250 ms
Spring Boot JVMs: 20
Load evenly balanced
All JVMs miss local cache simultaneously
```

Requests arriving during 250 ms:

\[
N_{\text{wave}} \approx 8{,}000\times0.25=2{,}000
\]

Average per JVM:

\[
N_{\text{per JVM}}\approx2{,}000/20=100
\]

Ideal comparison:

| Design | Requests in wave | Possible source loads |
| --- | ---: | ---: |
| Uncoalesced misses | 2,000 | Near 2,000 if every request loads |
| Caffeine with `sync=true` working per JVM | 2,000 | Roughly 20 |
| Shared Redis cache where all miss before put | 2,000 | Possibly still ~20 or more |
| Complete distributed coordination | 2,000 | Near 1, though not strictly guaranteed |

This is an **ideal single-wave model**. Leader timeouts, Redis failovers, consecutive waves, or mid-load invalidations can raise load counts.

### Fewer queries, yet what about follower latency?

With a 250 ms loader, ~100 same-key requests per JVM **all wait until the leader finishes**. Source QPS drops sharply, while user p99 can stay near loader latency. To lower p99, add **proactive refresh, bounded soft TTL/stale-while-revalidate, faster sources, or prewarming**.

**Fewer source loads** and **low user latency** are related goals, not identical ones.

## 16. A decisive same-key test suite

Testing `sync=true` by sending 100 sequential requests **is insufficient**. By the second request, the cache already hits; it does not prove that while the cache was **still empty**, concurrent threads coalesced.

Test with an **intentionally blocked loader** while concurrent callers request the same key.

### JUnit/Spring integration test skeleton

Assume the test has:

- `reader` as a Spring bean **wrapped in a caching proxy**.
- `repository` as a fake/spy able to block a load.
- `cacheManager` with a dedicated test region cleared before the test.
- Fresh `tenantId` and `productId` generated per test run.

```java
@Test
void sameKeyRequestsShouldShareOneLoadInOneJvm() throws Exception {
    UUID tenant = UUID.randomUUID();
    UUID product = UUID.randomUUID();

    int callers = 16;
    CountDownLatch ready = new CountDownLatch(callers);
    CountDownLatch start = new CountDownLatch(1);
    CountDownLatch loaderStarted = new CountDownLatch(1);
    CountDownLatch allowLoad = new CountDownLatch(1);

    AtomicInteger sourceCalls = new AtomicInteger();

    // Fake repository: increment, signal, then wait until test releases.
    fakeRepository.onLoad((key) -> {
        sourceCalls.incrementAndGet();
        loaderStarted.countDown();
        if (!allowLoad.await(3, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Loader timeout in test");
        }
        return new ProductCard(product, "Balo", 250000L);
    });

    ExecutorService pool = Executors.newFixedThreadPool(callers);
    try {
        List<Future<ProductCard>> futures = new ArrayList<>();

        for (int i = 0; i < callers; i++) {
            futures.add(pool.submit(() -> {
                ready.countDown();
                start.await();
                return reader.read(tenant, product);
            }));
        }

        assertTrue(ready.await(3, TimeUnit.SECONDS));
        start.countDown();
        assertTrue(loaderStarted.await(3, TimeUnit.SECONDS));

        allowLoad.countDown();

        for (Future<ProductCard> future : futures) {
            assertEquals(product, future.get(3, TimeUnit.SECONDS).productId());
        }

        assertEquals(1, sourceCalls.get());
    } finally {
        allowLoad.countDown();
        start.countDown();
        pool.shutdownNow();
    }
}
```

This is an **assumption-based integration skeleton**: `fakeRepository.onLoad`, the `reader` bean, `ProductCard`, and imports must be supplied by the project's test fixture. The essence is **one cache instance called through a Spring proxy**, multiple same-key tasks, and counting source invocations.

The test uses barriers to align contention, while thread scheduling remains OS-managed. Repeat multiple times or add synchronization ensuring followers enter the interceptor before releasing the loader if testing exact interleavings.

### Tests must start with an empty cache

If the entry already exists, 16 requests hit with `sourceCalls=0`. That **does not prove single-flight**. Ensure:

```java
cacheManager.getCache("productCardL1").evict(testKey);
```

with a key **matching identically** the cached method's expression/key generator. Using random UUIDs and dedicated test regions isolates tests.

## 17. Different-key testing to detect overly broad locking

Once the same-key test passes, test two distinct keys:

```text
K1 = product p-42, loader blocked for 500ms
K2 = product p-43, loader very fast

Expectation:
    K2 finishes within its own budget,
    not blocked hundreds of ms by K1 simply for sharing a cache region.
```

If K2 waits on K1, the provider may use **coarse locks**, the thread pool may be saturated, or loaders share a bottleneck resource. Never blame Spring `sync` prematurely; trace:

- Lock/provider wait times.
- Waiting thread counts.
- DB connection pool saturation.
- Thread/CPU contention.
- Network/Redis latency.

**Good single-flight eliminates duplicate work without creating needless global queues.** Same-key contention is one concern; distinct keys should proceed within source budgets, not serialize unconditionally.

## 18. Multi-JVM testing to prove true scope limits

A test inside one Spring `TestContext` or one JVM **cannot prove distributed coalescing**. Run at least **two independent application processes/JVMs** sharing test Redis and DB.

### Scenario

```text
Process A (Spring Boot) -> CacheManager A
Process B (Spring Boot) -> CacheManager B

Both A and B share:
    same Redis cache namespace
    same product key K
    same test source with centralized counter

T0 delete key K in Redis
T1 send 50 concurrent K requests to A
T1 send 50 concurrent K requests to B
T2 hold source loader slow for 300ms
T3 count cluster-wide source loads
```

Expectations to verify against:

1. **Local Caffeine:** each JVM can trigger a separate load for K.
2. **Shared Redis without verified distributed coordination:** both can hit the source when both miss.
3. **Providers with built-in distributed single-flight:** claim it only if tests confirm behavior under normal **and failure cases**.
4. During Redis timeouts/failovers: fallbacks **must never flood the DB**, regardless of load counts in healthy conditions.

### How to count source loads

Never count `repository.load` with a static `AtomicInteger` inside one JVM and call it a cluster-wide count. Use:

- Counters/metrics collected across **every instance** and summed in observability.
- A test HTTP/DB source proxy with a single shared counter.
- Tracing with correlation IDs measuring real query execution.
- DB query logs/query counts in an isolated test environment.

**Never extrapolate "16 requests -> 1 load in JVM A" into "100 requests -> 1 load cluster-wide" without testing B, C, and D.**

## 19. When a loader fails, followers can trigger a new retry storm

A coalesced wave:

```text
500 requests for K
    -> 1 loader for K
    -> DB timeout after 400ms
    -> 500 callers receive error
    -> 500 callers immediately retry
    -> new miss wave
```

`sync=true` cuts duplicate loads **for a successful or in-flight load**. When the loader fails, no successful entry is stored, so subsequent calls miss again.

### Distinct policies per error type

- **DB/HTTP timeout:** may retry within budget; never turn into `NOT_FOUND`.
- **Valid business `NOT_FOUND`:** can use short-TTL negative cache if explicitly designed.
- **Authorization failure:** never cache globally under a key lacking actor/role.
- **Serialization error:** alert; never treat as absent key.
- **Redis unavailable:** need fallbacks/rate limits; never retry indefinitely.
- **Interrupt/cancellation:** restore interrupt status and honor deadlines.

If hundreds of followers fail and retry together, enforce **exponential backoff + jitter, circuit breakers, controlled cooldowns, source bulkheads, and overall deadlines**. Never let every caller reject an error and immediately fire a fresh loader as if no cache existed.

### Should exceptions be cached?

Never store exceptions as successful business hits just to curb retries. Certain cases warrant a dedicated **failure cooldown** explicitly modeled as `TEMPORARILY_UNAVAILABLE`—never `NOT_FOUND`. Keep cooldowns short and business-driven rather than turning network glitches into data assertions.

## 20. `sync=true` and `null`/`Optional.empty()` values

This is a frequent bug source when switching from regular `@Cacheable` to `sync=true`.

In regular caching, developers often write:

```java
@Cacheable(
    cacheNames = "productById",
    key = "#p0",
    unless = "#result == null"
)
public ProductCard find(UUID id) {
    return repository.findCard(id).orElse(null);
}
```

Because `unless` cannot be combined with sync mode, you cannot merely add `sync=true` to this code.

### Define negative outcomes explicitly

Example domain type:

```java
sealed interface ProductLookup
    permits FoundProduct, MissingProduct {}

record FoundProduct(ProductCard value) implements ProductLookup {}
record MissingProduct() implements ProductLookup {}
```

If caching `MissingProduct`, pick an appropriate **negative TTL** and invalidate on CREATE. If caching only `FoundProduct`, you need admission/adapters/providers capable of skipping post-load storage while preserving coalescing, or an alternative to `sync=true`.

**Never use an empty string `""` as `NOT_FOUND`** if it can also be a valid description. And never treat Redis nil, JSON `null`, Java null, and business `NOT_FOUND` as identical states.

### Spring Cache null support depends on provider

- Native Caffeine does not store raw null values.
- Spring adapters may wrap cached nulls in a sentinel when configured.
- Redis Cache provides options such as `disableCachingNullValues()`.
- `Optional.empty()` may receive special unwrapping by Spring Cache depending on version/contract.

**Integration-test null, empty, and `Optional`** both with `sync` on and off. With `sync=true`, specifically verify how the provider handles a loader returning null and whether it gets stored or reloaded endlessly.

## 21. `sync=true` does not replace TTL, admission, or eviction

A Caffeine setup:

```java
Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((ProductKey key, ProductView value) ->
        Math.max(1, value.estimatedWeight()))
    .expireAfterWrite(Duration.ofSeconds(20))
    .build();
```

Caffeine can load the same key once, yet:

- Oversized values still cause heap pressure before or during admission.
- Per-JVM L1 across 20 JVMs replicates entries 20 times.
- Entries can be evicted **before TTL**, triggering repeated miss waves.
- Short TTLs expiring keys together can cause miss storms.
- `maximumWeight` relies on app-computed weights, not a hard heap limit.

In Redis, `maxmemory`, eviction policies, TTLs, and replication/networking impose other costs. Spring `sync` sets neither `maxmemory` nor byte limits.

### Cache stampedes have two dimensions

1. **Same key:** `sync`/coalescing works well.
2. **Many distinct keys together:** even with one loader per key, 10,000 missing keys still trigger 10,000 source reads.

**Never replace source concurrency limits with `sync=true`.** Add bulkheads, admission rules, TTL jitter, and rate limits when many keys expire or evict together.

## 22. Backpressure for multiple keys and multiple instances

A simple per-JVM source limiter:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

class BoundedProductLoader {
    private final ProductRepository repository;
    private final Semaphore permits = new Semaphore(24);

    ProductCard load(ProductKey key) {
        boolean acquired = false;
        try {
            acquired = permits.tryAcquire(50, TimeUnit.MILLISECONDS);
            if (!acquired) {
                throw new SourceBusyException("source load budget exhausted");
            }
            return repository.loadCard(key);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new SourceBusyException("interrupted", interrupted);
        } finally {
            if (acquired) {
                permits.release();
            }
        }
    }
}
```

`SourceBusyException` and `ProductRepository` are application-defined; the snippet needs matching constructors/imports. `tryAcquire(50ms)` only bounds **permit wait time**, without canceling JDBC queries after 50 ms.

If 20 JVMs each allow 24 concurrent loads:

\[
L_{\text{max local limits, cluster}}=20\times24=480
\]

If PostgreSQL safely handles only **200 concurrent loads**, this config under-protects the cluster. Allocate per-instance quotas, use a shared rate limiter, or enforce limits at the gateway/source service, and measure under autoscaling.

### Followers consume resources too

One loader for K may hold only one DB connection, yet **2,000 waiting followers** still consume threads/futures/memory. Enforce:

- Maximum wait timeouts aligned with request deadlines.
- Bounded queues/follower budgets.
- Avoiding careless cancellation of shared tasks still needed by others.
- Degraded/error responses under overload.
- Metrics on waiter counts and follower latency.

**Single-flight is not free**; it trades duplicate source work for **controlled queuing**.

## 23. Does `sync=true` work on asynchronous methods?

Recent Spring Framework versions have improved support for `CompletableFuture` and certain async/reactive return types, yet **cache adaptation depends on Spring version and cache implementation**.

Do not assume:

```java
@Cacheable(sync = true, cacheNames = "asyncProducts")
public CompletableFuture<ProductCard> loadAsync(UUID id) {
    ...
}
```

behaves identically to synchronous `ProductCard` across every Spring Boot version and provider.

Verify:

1. Does your Spring version support that return type and cache adaptation?
2. Does the cache provider expose compatible async retrieval APIs?
3. Does the cache store the **future/placeholder** or **resolved value upon completion**, per version contract?
4. Do same-key callers share the in-flight work?
5. Does one caller canceling affect other followers?
6. Are failed futures cached as failures?
7. Does the loader perform blocking JDBC inside `supplyAsync`?
8. Are executors/queues bounded with timeouts?

Native Caffeine example:

```java
AsyncLoadingCache<ProductKey, ProductCard> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .buildAsync((key, executor) ->
            CompletableFuture.supplyAsync(
                () -> repository.loadCard(key),
                executor));
```

This illustrates how multiple callers in one async cache share a single future/load—**not proof that Spring `sync=true` behaves identically on all providers**. With reactive I/O, avoid calling `block()` on event-loop threads just to force synchronous caching.

## 24. Distributed locks: when 20 JVMs still generate 20 loads

When the source is very expensive and 20 instances miss one key together, you can add a **distributed load coordinator**.

Concept with Redis:

```text
Readers A/B/C:
  1. GET cached value -> miss
  2. Try to acquire lock for key K
  3. Winning leader -> load source, version-guarded cache put
  4. Followers -> bounded wait, retry GET with backoff/jitter
  5. Leader releases using owner token
```

Illustrative lease acquisition command:

```redis
SET "load-lock:{tenant-A:p-42}" "random-owner-token" NX PX 3000
```

Token-safe release:

```lua
-- KEYS[1] = lock key; ARGV[1] = holder's token
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

Keep in mind:

- Locks are a **duplicate-load reduction measure**, not an exactly-once guarantee under all failures.
- Lease expires while leader still runs: another leader may start loading.
- Client timeout after `SET NX` leaves unknown whether lock was acquired.
- Redis failovers can lose un-replicated lock state.
- Releasing via raw `DEL` without owner checks can delete a new holder's lock.
- Followers must have deadlines; never busy-loop.
- In Redis Cluster, keys in multi-key scripts must share the same hash slot.
- Leaders can return old revisions, so puts still need version guards.

**Never replace PostgreSQL transactions/idempotency with Redis locks** for payments, inventory, or permissions.

## 25. Fencing and stale fills: single-flight does not handle old results

Consider this timeline:

```mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as PostgreSQL
    participant W as Writer
    participant C as Cache
    A->>DB: SELECT product revision=17
    DB-->>A: Revision 17
    W->>DB: UPDATE revision=18; COMMIT
    W->>C: Invalidate K
    A->>C: Put K revision=17 after deletion
    Note over C: Stale fill can occur
```

Even when `sync=true` guarantees **only one loader on JVM A**, that loader could still fetch **rev17** before rev18 commits and return late.

### Cache puts do not compare revisions automatically

`@Cacheable` writes method results per contract; it does not know:

- Whether the DB already committed a higher revision.
- Whether the cache was just invalidated by revision 18.
- Whether the reader requires at least revision 18.
- Whether the source DB replica is lagging.
- Whether another JVM already holds a newer revision.

If regressions are forbidden, you need:

1. **Source revisions** at the right data granularity.
2. Atomic **CAS/put-if-newer** in a supporting cache implementation.
3. **Version floors/tombstones** to remember revision watermarks even if the value key is deleted.
4. **After-commit invalidation** with reliable events/retries.
5. **Read-your-writes `minRevision`** for requests requiring just-written data.

With Redis, CAS logic can use Lua on the same slot for multiple keys; with Caffeine, `asMap().compute` compares existing values **inside one JVM**, without knowing deleted watermarks or values in other JVMs.

**Correct routing/locking/single-flight does not prove cached data is accurate.** Freshness must still be designed separately.

## 26. Transaction commit and cache eviction order must not be confused

Methods sometimes carry both `@Transactional` and cache annotations. Authors often assume eviction runs **after DB commit** merely because `@CacheEvict` defaults to running after the method.

In reality, the order between **Spring caching proxies and transaction proxies** depends on advice ordering configuration and call paths. "After method returns normally" does not equal "after transaction actually commits" across all setups.

### Premature invalidation race

```text
T0 Writer begins transaction
T1 UPDATE product -> rev18 (uncommitted)
T2 Redis/Caffeine invalidates K
T3 Reader misses K, reads DB rev17, cache-puts rev17
T4 Writer commits rev18
```

At T4, the cache can still hold rev17.

### After-commit event design

Pattern:

```java
record ProductChanged(UUID tenantId, UUID productId, long revision) {}

@Component
class ProductInvalidationListener {
    private final ProductCacheInvalidator invalidator;

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onChanged(ProductChanged event) {
        invalidator.invalidate(event.tenantId(),
                               event.productId(),
                               event.revision());
    }
}
```

This is a Spring skeleton requiring proper imports, injection, and event publishing. **In-process after-commit listeners are not durable**: crashes between commit and listener, or Redis unavailability during invalidation, still drop updates. For reliability, use outbox/CDC, controlled retries, and reconciliation.

**`sync=true` neither makes invalidation commit-safe** nor broadcasts events across Caffeine instances.

## 27. Spring `CacheErrorHandler` does not replace retry budgets

When Redis times out, serialization fails, or providers are down, applications can use `CacheErrorHandler` or custom adapters to govern cache error handling.

Distinguish clearly:

```text
Cache MISS:
    key validly absent

Cache UNAVAILABLE:
    Redis connection timeout, failover, retries exhausted

Cache PROTOCOL ERROR:
    serializer error, wrong type, key schema mismatch

Source NOT_FOUND:
    database confirmed object does not exist
```

Catching all exceptions and returning `null`:

```java
try {
    return redisCacheRead(key);
} catch (Exception ex) {
    return null; // EXTREMELY DANGEROUS if business interprets as NOT_FOUND
}
```

turns a Redis outage into thousands of false `404`s or thousands of DB loads flooding the source.

### When `sync=true` and the loader fails

Exceptions thrown inside `Callable` may be wrapped by providers/cache abstractions per contract (e.g., value retrieval exceptions). Ensure:

- Inspect real provider/version exception types and causes.
- Never cache errors as business values.
- Never swallow invalidation failures and commit event offsets as successful.
- Never let all followers retry together.
- Emit cache error metrics *distinct from* miss metrics.

**`CacheErrorHandler` does not create distributed locks, source semaphores, or durable retries.** It is merely an error-handling hook; business policies must be built separately.

## 28. Cache keys and access control are especially critical with `sync=true`

If the cache key omits tenant:

```java
// UNSAFE for multi-tenant data:
@Cacheable(cacheNames = "productCard", key = "#productId", sync = true)
public ProductCard read(UserPrincipal actor, UUID productId) {
    authorization.assertCanRead(actor, productId);
    return repository.loadVisible(actor, productId);
}
```

Two actors in different tenants sharing `productId` can **coalesce onto one loader**, receive the same cached value, and the second caller **skips the method body and bypasses permission checks**.

The issue is **not just a stale hit**: under-scoped keys let single-flight **share one caller's result directly with another caller**.

### Safer pattern

```java
@Service
class AuthorizedProductFacade {
    private final ProductAuthorization authorization;
    private final CachedProductReader reader;

    public ProductCard read(UserPrincipal actor,
                            UUID tenantId, UUID productId) {
        authorization.assertCanRead(actor, tenantId, productId);
        return reader.read(tenantId, productId);
    }
}

@Service
class CachedProductReader {
    private final ProductRepository repository;

    @Cacheable(
        cacheManager = "caffeineCacheManager",
        cacheNames = "productCardL1",
        key = "#p0.toString() + ':' + #p1.toString()",
        sync = true
    )
    public ProductCard read(UUID tenantId, UUID productId) {
        return repository.loadCard(new ProductKey(tenantId, productId));
    }
}
```

Supply constructors/injections/domain types per application. Key principles:

- **Authorization at the facade always runs before lookup**, covering hits and coalesced followers.
- Keys include `tenantId` and `productId`.
- If payloads depend on locale/role/priceTier/feature flags, keys or architecture must reflect them.
- Never put raw tokens/PII into cache keys or metric labels.

**A fast coalesced result with the wrong scope is a security breach, not a performance victory.**

## 29. `sync=true` in Caffeine L1 + Redis L2 architectures

A multi-tier cache path:

```mermaid
flowchart LR
    A[API JVM A] --> LA[Caffeine A]
    B[API JVM B] --> LB[Caffeine B]
    LA -->|miss| R[(Redis L2)]
    LB -->|miss| R
    R -->|miss| DB[(PostgreSQL)]
```

When L1 uses `@Cacheable(sync=true)`, each JVM coalesces same-key requests before touching L2. Yet when L2 misses, multiple JVMs can still hit the DB together.

Important: **declaring two `CacheManager` beans does not create L1→L2 automatically**.

```java
@Bean CacheManager caffeineCacheManager() { /* ... */ }
@Bean CacheManager redisCacheManager() { /* ... */ }
```

True L1→L2 requires an adapter/tiered cache implementation or service orchestration:

```text
read K:
    L1 get
    if valid HIT -> return

    L2 get
    if valid HIT -> optionally promote to L1 -> return

    coalesce/limit source load
    load from source
    put L2/L1 only if data is sufficiently fresh and admission permits
    return
```

### Which tier does `sync=true` coalesce?

If `@Cacheable` wraps Caffeine L1 while **the loader method reads Redis L2**, Caffeine can coalesce **both L2+DB work** inside one JVM. That is a sensible structure when local single-flight is desired.

If the method wraps only Redis L2, coalescing depends on the Redis cache adapter. **Never assume any Redis manager coordinates across the cluster automatically.**

### L1 must never reset source age

Suppose Redis L2 holds a value verified at the source at T=0 with hard deadline T=60; Caffeine L1 fetches it at T=55 with a 20-second TTL. Without preserving metadata, L1 can serve it until T=75.

`sync=true` does not fix this. Carry `validatedAt`/`hardExpiresAt` and source revisions across tiers, checking before serving or capping L1 TTL to the remaining lifetime.

## 30. How do Redis Cluster and failovers affect single-flight?

During Redis Cluster resharding or failover, clients encounter:

- `MOVED` or `ASK` as slot owners change.
- `TRYAGAIN` mid-migration.
- `CLUSTERDOWN` when cluster is unavailable.
- `READONLY` when writing to a demoted node.
- Connection resets/timeouts during reconnects.
- Lost keys or stale values depending on replication/timing.

Cluster-aware clients must handle routing/redirects and **bounded topology refreshes**. If Redis misses/unavailability get mistaken for valid cache misses, JVMs can stampede the DB together.

### Why can using `sync` still overload the source?

Suppose:

```text
24 JVMs
Per-JVM local sync on same key -> max 1 load/JVM per wave
Key queried continuously, Redis L2 times out
Source safely handles at most 8 concurrent expensive queries
```

Then **24 loaders** still exceed the source budget of 8. Local `sync=true` worked as designed yet the system still overloads. Add service-wide quotas/bulkheads or distributed coordination instead of merely bumping max redirects or retrying Redis endlessly.

**Never treat `MOVED` as business `NOT_FOUND`**; it is a routing signal, not DB absence.

## 31. Which metrics prove `sync=true` actually helps?

Measuring only `cache_hit_rate` is insufficient. Hits after the first load do not prove **concurrent misses** shared a loader.

| Metric | Question answered |
| --- | --- |
| `cache_lookup_total{outcome="hit/miss/error"}` | How often does the cache hit? |
| `source_load_started_total` | How many loaders actually started? |
| `source_load_completed_total{result="ok/error"}` | How many loaders succeeded/failed? |
| `source_load_inflight` | How many source loads run concurrently? |
| `source_load_duration_seconds` p95/p99 | How long do leaders take? |
| `cache_waiter_inflight` | How many callers wait on leaders? |
| `cache_waiter_duration_seconds` p95/p99 | How long do followers wait? |
| `cache_wait_timeout_total` | Are requests exhausting deadlines while waiting? |
| `cache_eviction_total` | Are keys evicted heavily before TTL? |
| `redis_l2_get_rate`, `redis_timeout_total` | Does local sync cut Redis load, or do errors trigger fallback? |
| `db_query_qps`, `db_pool_wait` | Is source load genuinely reduced? |
| `cache_put_rejected_older_total` | Are stale loaders being blocked? |
| `commit_to_visible_lag` | Does freshness still meet SLO? |
| JVM heap/GC and Redis memory | What RAM cost do coalescing/waiters/values impose? |

Neither Spring Cache nor Caffeine `CacheStats` automatically tracks **waiter count**. You usually instrument your adapter/loader and request correlation to measure followers.

### Conditional coalescing ratio definition

For a uniform same-key wave:

\[
R=1-\frac{N_{\text{actual source loads}}}
{N_{\text{cache-miss requests}}}
\]

If 1,000 requests miss together yet only 10 source loads run:

\[
R=1-\frac{10}{1{,}000}=99\%
\]

This is an **illustrative per-wave formula**, not a built-in Spring metric. Ratios can mislead if denominators mix multiple keys, async refreshes, negative results, or L2 caches. Standardize counting and compare before/after under identical workloads.

**Never use unbounded raw keys/actors/tenant IDs as metric labels**; stick to cache region, provider, outcome, and controlled top-K sampling.

## 32. Test matrix required before accepting a provider

| Case | Result to verify |
| --- | --- |
| `@Cacheable(sync=true)` via proxy, cold cache | Loader called, result cached |
| 16 threads same key, one JVM, blocked loader | Source load count matches provider contract, ideally 1 |
| 16 threads different keys in one JVM | No unintended global serialization |
| 12 JVMs missing same key | Cluster-wide source load count measured; never assume 1 |
| Direct Caffeine `cache.get` vs. Spring adapter | Comparable coalescing, no AOP bug hidden |
| `RedisCache` normal vs. locking writer | Measure contention, source loads, throughput, latency |
| `sync=true` with `unless` | Invalid config caught, never assumed valid |
| `sync=true` with multiple cache names | Rejected/never relies on unsupported behavior |
| `sync=true` mixed with `@CachePut` | Never relies on forbidden combinations |
| `condition=false` | Bypasses per parameter if properly supported |
| Method self-invocation | Cache proxy bypassed on internal path |
| Wrong `CacheManager`/region | Fails clearly instead of silently hitting another provider |
| Loader returns null | Provider's null cache/skip semantics verified |
| Loader returns `Optional.empty()` | Negative/null semantics explicit |
| Loader throws exception | Followers receive proper error; never cached as `NOT_FOUND` |
| Followers retry immediately after loader error | Backoff/circuit breaker stops retry storms |
| Slow loader, thousands of followers | Timeouts, queues, and heap stay within budget |
| 10,000 distinct keys missing together | Source bulkhead caps concurrency |
| Entry TTL expires mid-wave | No infinite loops or deadlocks |
| Invalidation mid-load | Stale fill handled per data contract |
| Writer commits rev18 after loader read rev17 | `minRevision`/version floor policy holds |
| Two tenants sharing ID | Never coalesces across tenants |
| Actor permission revoked between calls | Authorization still runs on cache hits |
| Redis failover/timeout | Cache errors never become fake misses/404s |
| Redis L2 hit from another instance | No DB query; L1 promotion preserves deadline |
| Caffeine L1 has rev17, L2 has rev18 | Never serves stale past SLO |
| Source DB unavailable | Controlled fail/degrade, no unbounded retries |
| Rolling deploy changing serializer | Keys/values never mis-decoded across versions |
| Instance restart with cold cache | Does not trigger cluster-wide DB stampede |

For concurrency, use **barriers/latches and fault injection**; for Redis Cluster, use a real/representative Redis environment to test timeouts, failovers, and slot migration. In-memory mocks cannot prove Redis locking/failover semantics.

## 33. Investigation workflow when `sync=true` "does not work"

If production still shows thousands of duplicate queries after enabling `sync=true`, investigate in order:

1. **Is it really the same key?** Check key generation, tenant, locale, request parameters, and serialization.
2. **Is the cache actually missing?** Measure TTLs, evictions, invalidation events, and per-region hit/miss.
3. **Does the call pass through the Spring proxy?** Check self-invocation, bean lifecycle, and call sites.
4. **Right `CacheManager` and cache name?** Inspect the runtime `Cache` class.
5. **How does the provider implement `get(key,Callable)`?** Run direct concurrency tests.
6. **Are requests in one JVM or across JVMs?** Caffeine does not link separate JVMs.
7. **Is the loader bypassed elsewhere?** Search for paths querying repository and calling `cache.put` manually.
8. **Are multiple waves occurring?** Loader errors, short expirations, or immediate evictions trigger new waves.
9. **Is there a retry storm?** Followers aggressively retrying after one loader failure.
10. **Distinct keys hitting the same source?** Per-key single-flight cannot tell two keys run the same query.
11. **Redis unavailable or cluster redirects?** Never treat provider errors as normal misses.
12. **Does the source have concurrency limits?** Per-key single-flight does not throttle across many keys.
13. **Stale-fill/invalidation races?** Fresh puts immediately wiped by commits.
14. **Are metrics aggregated accurately across all JVMs?** Single-JVM counters prove nothing cluster-wide.

Never swap `sync=true` for a global `synchronized` just to pass a single-load test if it serializes independent keys and hurts p99. Fix the issue **at its true scope**.

## 34. Case study exercise: Spring Cache across 20 JVMs during flash sale

A hypothetical e-commerce platform:

```text
Spring Boot: 20 JVMs
ProductCard:
  GET rate = 8,000 req/s
  Mostly requesting product p-42
  DB product load = 250ms
  Cold cache at T0

Caffeine L1:
  @Cacheable(sync=true)
  expireAfterWrite=15s
  maximumWeight per JVM heap budget

Redis L2:
  Shared Redis Cluster
  Positive TTL = 60s
  Some shards may timeout during failover

PostgreSQL:
  Authoritative data source
  Safe max 200 concurrent source loads across service

Business rules:
  ProductCard display may lag within freshness SLO
  Final price and stock reservation verified at source
  Tenant A and B may share product IDs
```

### Questions

1. How does `sync=true` differ from `synchronized` in timing and coordination scope?
2. Which API method does Spring Cache call to ask the provider to load on miss?
3. What restrictions apply regarding `unless`, multiple caches, and operation combinations?
4. If 2,000 requests arrive in 250 ms across 20 JVMs, how many hit each JVM on average?
5. If Caffeine coalesces cleanly, roughly how many DB loads occur cluster-wide in one wave ideally?
6. Why can't you claim only one load **cluster-wide**?
7. If Redis L2 also misses, does the shared cache automatically act as a distributed lock?
8. If a Redis cache writer is named "locking", how do you verify whether it coalesces loaders per key/across JVMs?
9. What test distinguishes true single-flight from 100 sequential cache-hit requests?
10. If 10,000 distinct keys miss together, how well does `sync=true` cap total DB concurrency?
11. One loader failure makes 500 followers retry at once: what extra mechanisms are needed?
12. If a rev17 leader finishes after COMMIT rev18 and invalidation, can it write back the stale copy?
13. If final checkout price must be verified at transaction time, should it rely on a Caffeine hit?
14. Why might authorization inside a `@Cacheable` method body be skipped on a hit?
15. L1 fetches from Redis at T=55 a value verified by source at T=0 with hard deadline T=60: can L1 set expiry to T=70?
16. Which metrics prove source loads dropped without raising waiter p99/GC or stale reads?
17. If each JVM allows 24 permits across 20 JVMs, what is the cluster max concurrent source loads under local caps? Does it fit the 200 DB budget?
18. When Redis Cluster failover returns `MOVED`/`CLUSTERDOWN`, is that `NOT_FOUND`?
19. If negative caching is desired while `unless` is forbidden with `sync=true`, what design options exist?
20. What is the final acceptance check proving the active provider supports `sync` as expected?

### Calculation hints

In 250 ms:

\[
8{,}000\times0.25=2{,}000\text{ requests}
\]

Distributed across 20 JVMs:

\[
2{,}000/20=100\text{ requests/JVM}
\]

With clean per-JVM Caffeine same-key coalescing in **one wave**, source loads drop from roughly **2,000 to 20**. Yet JVMs act independently, so **never 1** without distributed coordination.

If each JVM allows 24 concurrent source loads:

\[
20\times24=480\text{ loads}
\]

480 exceeds the illustrative 200 DB budget. Lower per-instance quotas or enforce service/source-wide limits; `sync=true` does not adapt to DB budgets automatically.

**Freshness:** invalidate after commit and add revision guards when needed; hard deadlines must never be extended when copying L2→L1. **Security:** keys include tenant and authorization runs before caching proxies. **Availability:** Redis failover is a cache condition, never business `NOT_FOUND`.

### Acceptance checklist for `sync=true`

- [ ] Use `sync=true` only on supported `@Cacheable` operations.
- [ ] Never combine `unless` with sync operations.
- [ ] Never declare multiple cache names or unsupported operation combinations.
- [ ] Methods invoked via Spring caching proxies, free of self-invocation.
- [ ] Runtime uses the intended `CacheManager`, `Cache` implementation, and version.
- [ ] Tested `get(key,Callable)` against the real provider.
- [ ] Multi-thread same-key tests show expected source invocation reduction.
- [ ] Different-key tests confirm no broad lock contention inflating p99.
- [ ] Multi-JVM tests measure cluster-wide source loads.
- [ ] Explicit semantics for loader errors, null/`Optional`, and negative caching.
- [ ] Bounded retry/backoff, source bulkheads, and follower timeouts present.
- [ ] Never replace TTL, eviction, admission, or memory headroom with `sync=true`.
- [ ] Tested after-commit invalidation and stale-fill policies.
- [ ] Never extend source hard deadlines during multi-tier promotion.
- [ ] Authorization always runs, and keys capture tenant/representation scope.
- [ ] If using Redis locks, enforce leases/owner tokens, failure recovery, and version guards.
- [ ] Measure cache hits, actual source loads, waiter p99, DB QPS, heap/GC, and freshness.
- [ ] Redis unavailability never mistaken for cache miss or `NOT_FOUND`.
- [ ] Canary/rollback plan ready when changing `sync`, provider, or topology.

## Conclusion

**`@Cacheable(sync=true)` asks the cache provider to coordinate loading when multiple callers miss the same key together.** It is neither Java's global `synchronized` nor a distributed lock. Caffeine typically reduces duplicate loaders **within one cache instance/JVM**; shared Redis shares populated entries yet **does not by default** ensure a single cluster-wide loader. For other providers, verify `Cache.get(key, Callable)`, annotation restrictions, lock scopes, and real concurrency behavior with tests.

For DATA_CACHING applications to lower latency and source load safely, `sync=true` must pair with **tenant-scoped keys, active proxy interception, TTL/eviction, source bulkheads, follower deadlines, bounded retries, after-commit invalidation, and version guards as needed**. Only by measuring **actual source loads, follower wait times, p95/p99, Redis/DB QPS, and data freshness** can you confirm synchronized caching helps without sacrificing correctness.

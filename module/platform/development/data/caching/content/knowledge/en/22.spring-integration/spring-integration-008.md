# Asynchronous and Reactive Methods: Verifying Support by Version

A Java method returning `CompletableFuture<ProductCard>` and a WebFlux method returning `Mono<ProductCard>` may share the semantic intent "return product information", yet **their execution mechanisms, result readiness timing, and caching behavior differ fundamentally from synchronous methods**. Applying `@Cacheable` out of habit without checking the **Spring Framework version, cache provider, and actual call path** can cause the app to cache a future/publisher handle instead of the value, execute the same query multiple times, buffer huge streams, or serve cache hits violating freshness guarantees.

Starting with **Spring Framework 6.1**, Spring Cache added clearer adaptation support for **`CompletableFuture` and reactive Reactor `Mono`/`Flux` return types**, caching the emitted value once the asynchronous work completes. This mechanism **requires the cache implementation to support suitable asynchronous retrieval**. In older environments or with unsupported providers, never assume the annotation carries the same semantics. A system can still use `@Cacheable` for standard synchronous methods, while caching for methods returning futures or publishers must be verified separately.

This lesson, **"Asynchronous and Reactive Methods: Verifying Support by Version"**, belongs to the **Spring Integration** chapter of the **DATA_CACHING** module. The module focuses on cutting latency and origin load while controlling **cache keys, TTL, eviction, invalidation, stampedes, distributed caching, and correctness** with **Caffeine, Redis, and Spring Cache**. We cover version-dependent semantics, provider setup, Java/WebFlux examples, concurrency and failure tests, and deciding when to **use annotations** versus writing an **explicit asynchronous/reactive adapter**.

## 1. Three Method Kinds, Three Result Timelines

Distinguish a synchronous method from a future and a publisher:

```java
ProductCard readSync(ProductKey key);

CompletableFuture<ProductCard> readAsync(ProductKey key);

Mono<ProductCard> readReactive(ProductKey key);
```

| Return Type | When the Java Method Returns | When the Business Value Exists | Caching Question |
| --- | --- | --- | --- |
| `ProductCard` | Holds value or threw exception | Immediately upon method exit | Cache the value directly |
| `CompletableFuture<ProductCard>` | Holds a handle to an operation | When the future **completes** | Cache the **future** or the **completed `ProductCard`**? |
| `Mono<ProductCard>` | Holds a Publisher, possibly without running I/O yet | When subscribed and emitting at most one item | Cache the **publisher** or the **emitted signal/value**? |
| `Flux<ProductCard>` | Holds a Publisher emitting 0..N items | Once the stream emits and completes | Cache the **publisher** or the **collected sequence**? |

**A method returning quickly does not mean the origin work has finished.** A `CompletableFuture` may still be pending; a `Mono.defer` may not execute any query until subscribed.

### Sequence Timeline

```mermaid
sequenceDiagram
    participant Caller as Caller
    participant Proxy as Spring Cache proxy
    participant Source as Source task
    participant Cache as Cache provider
    Caller->>Proxy: readAsync(key)
    Proxy->>Cache: Lookup key
    Cache-->>Proxy: Miss
    Proxy->>Source: Create future / publisher
    Proxy-->>Caller: Asynchronous handle
    Note over Source: Origin work executes / gets subscribed
    Source-->>Proxy: Completed result via adaptation
    Proxy->>Cache: Store value per version contract
```

This is a **conceptual diagram**, not an assertion that every provider blocks an interceptor waiting on futures or spawns a separate thread. Verify **when the cache receives the value** and **when callers observe errors or completion**.

## 2. Step One: Confirm the Exact Runtime Versions

With Spring Cache, answering **"does this annotation cache `Mono` properly?"** cannot be decided solely by reading `@Cacheable` in source code. You must verify **runtime versions**, not merely expected dependency files.

### Key Version Milestones

| Scope | What to Remember |
| --- | --- |
| Spring Framework prior to **6.1** | Do not assume **completed-value caching** for futures/Reactor as in 6.1+; publishers may be treated like ordinary returned objects |
| Spring Framework **6.1 and later** | Provides adaptation for `CompletableFuture`, Reactor `Mono`, and `Flux` when backed by supporting async caches/providers |
| Spring Boot | Boot bundles specific versions of Spring, Data Redis, Reactor, and Caffeine; **never guess features mechanically from Boot's major version alone** |
| Caffeine | Supports sync and async caches; Spring's adapter must enable the right mode for async caching |
| Redis / Spring Data Redis | Async retrieval, writers, and value caching vary by **version and configuration**; do not treat every Redis cache manager alike |
| Other providers / JCache / custom | Inspect the concrete `Cache` implementation, especially async SPI methods |

This table marks **capability boundaries**, not a guarantee that any Spring 6.1+ combination with any Redis provider works out of the box. Spring Framework continues evolving past 6.1; verify against **running binaries**, API docs, and integration tests rather than guessing from a version prefix.

### Printing Versions in Tests/Diagnostics

```java
import org.springframework.boot.SpringBootVersion;
import org.springframework.core.SpringVersion;

System.out.println("Spring Framework = " + SpringVersion.getVersion());
System.out.println("Spring Boot = " + SpringBootVersion.getVersion());

var cache = cacheManager.getCache("productCardAsync");
System.out.println("Cache adapter = "
    + (cache == null ? "<missing>" : cache.getClass().getName()));
```

This assumes a Spring Boot application with an injected `cacheManager`. Never log sensitive configuration or print diagnostics on every request.

Beyond Framework/Boot versions, record the **artifact versions** of Spring Data Redis, Caffeine, Reactor, Lettuce/Jedis drivers, and the runtime `Cache` class. Package manifest versions sometimes return `null`; use dependency reports or appropriate runtime metadata instead of assuming version strings are always populated.

## 3. Why Caching a `Publisher` as an Object Easily Goes Wrong

Before examining modern adaptation, understand the trap when a framework caches only the **`Mono`/`Flux` object itself**.

```java
Mono<ProductCard> read(ProductKey key) {
    return Mono.defer(() -> reactiveRepository.load(key));
}
```

`Mono.defer` creates a **cold publisher**: each subscription executes a fresh origin call here.

If the cache stores **the `Mono` object itself**:

```text
Call 1 -> returns Mono M; stores M
Subscribe #1 to M -> DB query 1

Call 2 -> cache hit, also returns Mono M
Subscribe #2 to M -> DB query 2

Method/publisher-object cache hit
    != DB query reused
```

That is why dashboards can show **high hit rates** while **DB QPS drops by zero** when a cold reactive publisher is cached as an object.

### Caching After the Publisher Emits Its Value

An implementation aware of reactive return types can:

1. Receive `Mono<ProductCard>` on method return.
2. Observe the emitted value and completion.
3. Cache **`ProductCard`** upon successful completion.
4. On cache hits, return a fresh Publisher replaying the **cached value**.

For `Flux<T>`, Spring Framework 6.1+ support typically **collects emitted elements into a `List`** before caching, then replays the `Flux` from that stored list on hits.

**The two models differ drastically** in query count, memory, streaming/backpressure, and error handling. Successful compilation of annotations **does not prove which model is active**.

## 4. Spring Cache 6.1+: Adaptation Does Not Change Data Rules

Even with async/reactive adaptation, Spring Cache must still satisfy every cache rule:

- Does the key include tenant, user scope, locale, and view version?
- When was the value validated against the origin?
- Who enforces TTL and eviction?
- Can a cache put land **after** a newer commit/invalidation?
- May `NOT_FOUND` be negatively cached, and for what TTL?
- Are concurrent misses coalesced when 100 requests hit the same key?
- When Redis is unavailable, how much fallback traffic can the origin absorb?
- How large can values or collected streams grow?

**Adaptation changes only how the return type is unwrapped**, adding no built-in consistency, transaction, or distributed coordination logic. A `Mono<ProductCard>` carrying source revision 17 cached upon completion is already stale if the DB committed revision 18 while the async load was in flight.

### Three Timestamps to Measure

```text
T0  @Cacheable method invoked
T1  Future completes / publisher emits and completes
T2  Cache put actually becomes visible

T0 != T1; T1 and T2 may also differ due to provider/async writes.
```

If an async task is cancelled, times out, or errors before T1, no entry should be stored as a success. Verify this against your concrete implementation rather than guessing from method signatures.

## 5. Spring Cache SPI Has Asynchronous Retrieval Paths

Beyond familiar `Cache.get(key)` and `Cache.get(key, Callable)`, Spring Framework 6.1+ introduces **asynchronous retrieval** SPI methods such as:

```java
CompletableFuture<?> retrieve(Object key);

<T> CompletableFuture<T> retrieve(
    Object key,
    Supplier<CompletableFuture<T>> valueLoader);
```

Conceptually, the cache returns a future for the lookup/load, letting callers compose with in-flight work instead of blocking a thread.

### Do Not Confuse "Method Exists" with "Fully Supported"

Verify against your concrete `Cache` implementation and version:

1. Is `retrieve(key)` genuinely implemented or does it throw unsupported?
2. How does the provider distinguish an **immediate miss** from a **late async miss**?
3. Does `retrieve(key, supplier)` coalesce concurrent calls to `supplier` for the same key?
4. How are `null`/negative outcomes represented?
5. Are failed or cancelled futures prevented from being cached?
6. When does the completed result become visible in the cache?
7. Does any operation perform blocking network I/O on a path advertised as async?
8. Could overly coarse locks serialize unrelated keys?

Never blindly call `cache.retrieve(key).join()`: depending on contract, immediate misses have specific representations, and `join()` blocks the calling thread or event loop. In applications, **prefer letting Spring/provider adapters manage it** or write an adapter with explicit contracts and integration tests.

## 6. Configuring Caffeine for Async Caching

Caffeine supports async caches in Java; in Spring, enable the appropriate **asynchronous cache mode** rather than merely adding the Caffeine dependency.

For instance, Spring Framework provides `CaffeineCacheManager.setAsyncCacheMode(true)`:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AsyncCaffeineConfiguration {

    @Bean("asyncCaffeineCacheManager")
    CacheManager asyncCaffeineCacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
            "productCardAsync",
            "productCardReactive",
            "searchPageReactive"
        );

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .recordStats());

        manager.setAsyncCacheMode(true);
        return manager;
    }
}
```

**Scope:** this builds Caffeine caches inside the **current JVM/application context**, not a cache shared across instances. Using this API requires compatible Spring/Caffeine runtime versions and `@EnableCaching` (or equivalent). Never assume setting async mode on `CaffeineCacheManager` automatically picks an appropriate executor for blocking loaders in your app.

### Differences from Standard Caffeine

| Configuration | Purpose |
| --- | --- |
| `CaffeineCacheManager` in sync cache mode | Synchronous method caching in JVM heap |
| `CaffeineCacheManager` with `setAsyncCacheMode(true)` | Uses async cache adapter supporting future/reactive adaptation on supported versions |
| `Caffeine.newBuilder().maximumSize(...)` | Caps entry count, not bytes |
| `expireAfterWrite(...)` | Sets residence lifetime from write/update per policy |
| `recordStats()` | Collects provider statistics when operations are recorded by the provider |

**Async mode does not make database queries non-blocking.** JDBC remains blocking I/O; running it inside `CompletableFuture.supplyAsync` occupies an executor thread.

## 7. `CompletableFuture`: Service Example Using a Controlled Executor

For blocking JDBC sources, an async method can offload work to an executor sized for blocking I/O:

```java
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

record ProductKey(UUID tenantId, UUID productId) {}

record ProductCard(UUID productId, String name,
                   long priceMinor, long sourceRevision) {}

@Service
public class AsyncProductReader {
    private final ProductRepository repository;
    private final Executor productReadExecutor;

    public AsyncProductReader(ProductRepository repository,
                              Executor productReadExecutor) {
        this.repository = repository;
        this.productReadExecutor = productReadExecutor;
    }

    @Cacheable(
        cacheManager = "asyncCaffeineCacheManager",
        cacheNames = "productCardAsync",
        key = "#p0.toString() + ':' + #p1.toString()"
    )
    public CompletableFuture<ProductCard> read(
        UUID tenantId, UUID productId) {

        ProductKey key = new ProductKey(tenantId, productId);
        return CompletableFuture.supplyAsync(
            () -> repository.loadCard(key),
            productReadExecutor
        );
    }
}
```

This assumes `ProductRepository.loadCard(ProductKey)` performs a blocking query. With Spring 6.1+ and a compatible async provider, caching targets the **completed `ProductCard`**, not an indefinitely retained `CompletableFuture` wrapper.

### Executors Must Have Budgets

Do not default to `ForkJoinPool.commonPool()` for heavy JDBC I/O. Configure:

- A dedicated thread pool sized to DB connection pools and origin capacity.
- Bounded queues and explicit rejection policies.
- Timeouts for both DB queries **and** overall requests.
- Per-instance concurrent load limits.
- Rate limits/circuit breakers when Redis or the origin degrades.
- Monitoring for `executor.active`, queue depth, rejected tasks, and task duration.

**Fast async cache hits do not eliminate heap/GC or origin load during cache-miss waves.**

## 8. `@Async` and `@Cacheable` Are Not the Same Mechanism

Two distinct annotations:

- `@Async`: changes **where/how the method executes** via async interception/executors.
- `@Cacheable`: changes **how method results are looked up/stored** via cache interception.

Confusing pattern to avoid:

```java
@Async("productExecutor")
@Cacheable(cacheNames = "productCardAsync")
public CompletableFuture<ProductCard> read(ProductKey key) {
    return CompletableFuture.completedFuture(repository.loadCard(key));
}
```

**Do not copy this pattern assuming it works as expected.** Both rely on proxies/advice whose interception order, thread boundaries, and future unwrapping can vary by configuration and version.

### Reducing Ambiguity

A cleaner structure:

```text
HTTP/API
  -> AuthorizedProductFacade
      -> CachedAsyncProductReader (@Cacheable, returns CompletableFuture)
          -> ProductLoader (runs on dedicated executor)
              -> JDBC repository
```

Spring's cache interceptor wraps the cached reader method, while the executor is explicitly selected inside the loader. This makes testing straightforward:

- Does caching hit?
- How many times is the loader invoked?
- Which thread completes the future?
- How do errors reach callers?
- Is the event loop ever blocked?

Never call `this.readCached(...)` inside the same bean if Spring AOP interception is expected; self-invocation in proxy mode can bypass both caching and async advice.

## 9. Verifying Cache Population After Future Completion

Tests must verify **temporal semantics**, not just two sequential calls:

```text
T0: cache is cold
T1: call read(K) -> returns incomplete CompletableFuture F1
T2: call read(K) -> F2, possibly sharing load if provider/sync supports it
T3: complete source future with ProductCard rev17
T4: F1/F2 complete successfully
T5: call read(K) again
T6: verify no new origin load ran due to hit
```

Verify:

1. Before T3, a **pending future** is never treated as a completed cached `ProductCard`.
2. After T3, wait for async caching side effects via contract hooks or deadline-bounded polling in tests—never arbitrary sleeps.
3. The T5 read targets the **same cache key**.
4. Count actual source calls instead of relying only on response time.
5. On loader failure, verify no fake success entry was stored.
6. Test concurrent T1/T2 single-flight **explicitly**, never assuming every provider provides it.

### Why "Completed" Matters

A future can exist before any value is known. Marking an entry valid too early risks handing followers an unexpected pending handle, or letting the first caller's cancellation/failure break later callers.

Sharing an in-flight future is a valid **coalescing technique**, provided contracts clearly define cancellation, timeouts, and error propagation. Caching **confirmed results** and coalescing **in-flight computations** are related yet distinct concerns.

## 10. Reactor `Mono<T>`: Zero or One Value

`Mono<T>` emits at most one element, and may complete empty or with an error.

Reactive repository example:

```java
import java.util.UUID;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactiveProductReader {
    private final ReactiveProductRepository repository;

    public ReactiveProductReader(ReactiveProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheManager = "asyncCaffeineCacheManager",
        cacheNames = "productCardReactive",
        key = "#p0.toString() + ':' + #p1.toString()"
    )
    public Mono<ProductCard> read(UUID tenantId, UUID productId) {
        return repository.findByTenantIdAndProductId(tenantId, productId)
            .map(entity -> new ProductCard(
                entity.productId(),
                entity.name(),
                entity.priceMinor(),
                entity.revision()
            ));
    }
}
```

This is a sample snippet: `ReactiveProductRepository`, entities, and query methods are project-defined. On **Spring Framework 6.1+ with an actually supporting async cache provider**, adaptation caches the **emitted `ProductCard` value**, not merely the `Mono` instance.

### Cold vs. Hot Publishers

- `Mono.defer(...)` triggers fresh work on every subscription.
- `Mono.just(value)` already holds its value and performs no origin work per subscription.
- Hot/promise-backed `Mono` sources follow distinct semantics.
- `@Cacheable` does not turn arbitrary publishers into safely cancellable shared hot streams.

To evaluate caching effectiveness, **count actual source subscriptions/query executions**, not just Java method calls.

## 11. `Mono.empty()` Is Not Automatically Properly Cached Business `NOT_FOUND`

A repository may return `Mono.empty()` when a query finds no rows. Through Spring Cache, distinguish:

```text
Cache MISS:
    no valid cache entry exists

Reactive source Mono.empty():
    a publisher that completed without emitting a ProductCard

Business NOT_FOUND:
    authoritative origin confirmed the product does not exist
    within the request's scope and permissions

Cache UNAVAILABLE:
    the cache provider failed to respond
```

Providers may handle empty completions via null/sentinels or skip caching depending on config. **Never assume `Mono.empty()` automatically becomes a short-TTL negative cache**, and never map DB errors to `Mono.empty()`.

### Explicit Status Result Modeling

```java
sealed interface ProductLookup
    permits ProductFound, ProductMissing {}

record ProductFound(ProductCard value) implements ProductLookup {}
record ProductMissing() implements ProductLookup {}
```

A method can return `Mono<ProductLookup>` emitting **one explicit result value** after a valid query:

```java
public Mono<ProductLookup> readLookup(UUID tenantId, UUID productId) {
    return repository.findByTenantIdAndProductId(tenantId, productId)
        .<ProductLookup>map(entity ->
            new ProductFound(toProductCard(entity)))
        .defaultIfEmpty(new ProductMissing());
}
```

Separating `ProductMissing` clarifies **negative TTLs, post-CREATE invalidation**, and metrics. If the same region holds both positive and negative outcomes, per-result TTLs require a **dedicated adapter** because `@Cacheable` does not set two TTLs dynamically by value.

## 12. Reactor `Flux<T>`: The Risk of Collecting Entire Streams

Example returning query results:

```java
@Cacheable(
    cacheManager = "asyncCaffeineCacheManager",
    cacheNames = "searchPageReactive",
    key = "#p0.toString() + ':' + #p1.toString() + ':' + #p2"
)
public Flux<ProductCard> search(UUID tenantId, String category, int page) {
    return repository.findPage(tenantId, category, page)
        .map(this::toProductCard);
}
```

With Spring Framework 6.1+ and a compatible provider, caching a `Flux` generally **collects all emitted items into a list** upon completion and replays items from that list on cache hits.

### Practical Consequences

- The **publisher must complete** before the full entry can be cached.
- The cached value is the **entire `List`**, not individual elements.
- Unsuitable for **infinite or unbounded streams**.
- Very large streams buffer in memory, raising heap and network costs.
- A `Flux` pushing **live updates** should never be treated as a static snapshot cache.
- Caching does not automatically understand application backpressure, page boundaries, or changes mid-stream.

### Size Estimation

Suppose a search-page `Flux` emits 2,000 items, each DTO averaging **4 KiB**:

\[
B_{\text{payload}}\approx2{,}000\times4\text{ KiB}=8{,}000\text{ KiB}
\]

\[
8{,}000/1{,}024\approx7.8125\text{ MiB}
\]

If 20 JVMs each cache one such entry:

\[
20\times7.8125\approx156.25\text{ MiB}
\]

That covers raw payload estimates only, **excluding List/object overhead, keys, cache metadata, transient allocations, and GC**. Caching a few hundred such queries consumes massive RAM.

**Usually it is better to cache a bounded page DTO** (`Mono<PageDto>` or `Mono<List<ProductCard>>`) rather than caching an open-ended streaming `Flux`.

## 13. Cache a Bounded Page DTO Instead of an Unbounded Stream

A clearer pattern:

```java
record ProductPage(
    java.util.List<ProductCard> items,
    int page,
    int size,
    long sourceRevision
) {}

@Cacheable(
    cacheManager = "asyncCaffeineCacheManager",
    cacheNames = "searchPageReactive",
    key = "#p0.toString() + ':' + #p1.toString() + ':' + #p2",
    sync = true
)
public Mono<ProductPage> searchPage(
    UUID tenantId, String category, int page) {

    int pageSize = 50;

    return repository.findPage(tenantId, category, page, pageSize)
        .map(this::toProductCard)
        .collectList()
        .map(items -> new ProductPage(
            java.util.List.copyOf(items),
            page,
            pageSize,
            revisionProvider.revisionFor(tenantId, category)
        ));
}
```

This is an **architectural illustration**: `revisionProvider.revisionFor` must be non-blocking on event loops and reflect the snapshot/query accurately. Never stamp a "current" revision onto stale query results and claim freshness.

Benefits:

- Caps item count per entry.
- Enables memory estimation and admission control.
- Aligns API responses with one snapshot unit.
- Lets envelopes carry source metadata and hard deadlines.
- Clarifies empty results: `ProductPage(items=[])` is a **valid empty result**, not a cache miss.

### Does `sync=true` Work on This Mono?

Only when Spring, the framework, and the provider support **compatible async retrieval/coalescing**. Setting `sync=true` on an unsupported provider never provides a cluster lock, and sync operations **disallow `unless`** or unsupported multi-cache combinations.

## 14. Why `sync=true` Must Be Tested Separately for Async Return Types

For synchronous methods, `sync=true` typically delegates to `Cache.get(key, Callable)` for provider-level load coordination.

For `CompletableFuture` or Reactor return types on adapted versions, coalescing *in-flight* work requires a matching **asynchronous retrieval path**; synchronizing only the few microseconds spent **constructing the future/publisher object** does not coalesce the underlying DB load.

```text
Request A -> builds Mono M1 instantly -> method returns
Request B -> builds Mono M2 instantly -> method returns

Both M1 and M2 start querying only upon subscription.
If sync only guards method invocation:
    two subscriptions still query the DB concurrently
```

Verify **a single origin query**, not merely "method body invoked once" in an unsubscribed test.

### Annotation Constraints Still Apply

Under `@Cacheable(sync=true)`, respect standard limits:

- Single cache per operation.
- Cannot combine with `unless`.
- Cannot stack unsupported cache operations on the same method.
- The provider must actually support the coordination mechanism used.
- Never assume distributed locking across JVMs.

Avoid:

```java
// DO NOT USE: sync + unless on the same @Cacheable
@Cacheable(
    cacheNames = "productCardReactive",
    sync = true,
    unless = "#result == null"
)
public Mono<ProductCard> read(UUID productId) {
    return repository.load(productId);
}
```

When result-based cache skipping is needed, build an **adapter/admission** layer or explicit result model instead of violating annotation contracts.

## 15. Redis Cache with Async/Reactive Types: Never Promise Before Testing

An app might configure `RedisCacheManager` instead of Caffeine:

```java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productCardL2",
    key = "#p0.toString() + ':' + #p1.toString()"
)
public Mono<ProductCard> read(UUID tenantId, UUID productId) {
    return reactiveRepository.findByTenantIdAndProductId(
        tenantId, productId).map(this::toProductCard);
}
```

**Never assume** every `RedisCache`/Spring Data Redis version provides `Cache.retrieve` or non-blocking behavior suitable for reactive adaptation. Actual behavior depends on **cache writer, connection factory, driver, serializer, async retrieval support, and runtime configuration**.

### Mandatory Questions for Redis

1. Which exact versions of Spring Framework and Spring Data Redis are running?
2. Which `Cache` implementation is used, and does it support `retrieve`?
3. Do `RedisCacheWriter` and the driver support non-blocking async retrieval?
4. During `Mono` execution, does any **blocking Redis I/O** run on the event loop?
5. How are completed cache values serialized?
6. Are `Mono.empty`/`Optional.empty` stored, and in what format?
7. Could cache timeouts or cluster redirects be misinterpreted as `Mono.empty`?
8. Do concurrent misses across **two JVMs** actually coalesce?
9. Within what deadline are Redis Cluster `MOVED`/`ASK`/failovers retried?
10. Are TTL/hard deadlines preserved when copying from Redis L2 to Caffeine L1?

If WebFlux truly requires end-to-end non-blocking Redis I/O that your Spring Cache adapter cannot provide, consider **`ReactiveRedisTemplate` or an explicit reactive client** with documented cache-aside, async, and invalidation contracts rather than forcing annotations to deliver capabilities the provider lacks.

## 16. What Does `ReactiveRedisTemplate` Mean for Spring Cache Annotations?

`ReactiveRedisTemplate` provides a Reactor-based Redis API, yet **having this bean does not automatically convert `@Cacheable` into a reactive Redis cache**.

Two distinct architectural paths:

```text
A) Annotation abstraction:
    @Cacheable -> Spring Cache -> CacheManager -> Cache adapter

B) Explicit reactive Redis client:
    Mono/Flux service -> ReactiveRedisTemplate -> Redis
                      -> reactive repository fallback
```

Path B gives code direct control over:

- `Mono.defer` so I/O runs only upon subscription.
- Non-blocking Redis GET/SET via the underlying driver.
- Error classification, timeouts, and retries.
- Nil/empty/negative envelopes.
- In-JVM coalescing or distributed coordination.
- Cache population after source success.
- Freshness and version guards.

In exchange, the app maintains explicit cache-aside code or wraps it in a library. **Neither choice is universally superior**: when Spring Cache async providers handle your workload cleanly and pass tests, annotations stay concise. When streaming, strict non-blocking guarantees, or complex CAS logic are required, explicit adapters are easier to reason about.

## 17. Single-Flight Scope: One JVM Is Not the Whole Cluster

Suppose 16 Spring Boot JVMs run WebFlux, each with its own async Caffeine cache:

```mermaid
flowchart TD
    LB[Load balancer] --> A[JVM A]
    LB --> B[JVM B]
    LB --> C[JVM C]
    A --> CA[Caffeine Async A]
    B --> CB[Caffeine Async B]
    C --> CC[Caffeine Async C]
    CA --> DB[(PostgreSQL / Origin)]
    CB --> DB
    CC --> DB
```

If 100 requests for the same key hit each JVM while cold:

```text
JVM A: ideally 100 callers -> 1 source load
JVM B: ideally 100 callers -> 1 source load
...
JVM P: ideally 100 callers -> 1 source load

Cluster-wide: still ~16 loads in one wave
```

**There is no cluster-wide lock** merely from `sync=true` and Caffeine async mode. Shared Redis L2 lets later JVMs hit, yet 16 JVMs **missing L2 simultaneously before the first put** can still hit the origin together.

### The Many-Keys Problem

If 10,000 distinct keys miss simultaneously, even perfect per-key coalescing still sends **10,000 loads** to the origin. You still need:

- Origin bulkheads and rate limiters.
- Executor and connection-pool budgets.
- Bounded waiter queues.
- TTL jitter, refresh policies, or selective prewarming.
- Admission control and value size limits.
- End-to-end deadlines across requests, loads, and retries.

**Per-key single-flight never replaces origin-wide backpressure.**

## 18. Reactive Still Requires Timeouts and Bulkheads

In an async pipeline:

```java
return reactiveRepository.findByTenantIdAndProductId(tenantId, productId)
    .timeout(Duration.ofMillis(500));
```

`timeout` bounds how long the Reactor pipeline waits, **not whether the backend query actually cancels** or stops consuming origin resources. Cancellation effectiveness depends on the driver and repository.

If a cache path wraps blocking JDBC inside `supplyAsync`, an outer Reactor `timeout` **does not interrupt** the running JDBC thread unless explicit cancellation/statement timeouts exist.

### Separate Three Deadlines

| Deadline | What It Bounds | Consequence If Missing |
| --- | --- | --- |
| **Request deadline** | How long the user waits | Threads/futures hang indefinitely |
| **Loader/source deadline** | When origin I/O aborts | Origin burns resources after callers give up |
| **Cache/coalescing wait deadline** | How long followers wait on a leader | One stalled leader holds thousands of followers |

Also bound **in-flight loader count**, **waiting follower count**, and **retry budgets**. Never attach unbounded `retry()` after misses or errors; an outage will amplify into a self-inflicted stampede.

## 19. Cancellation Consequences for Shared Futures and Publishers

Coalescing relies on sharing one origin computation. When one caller cancels:

```text
Caller A and Caller B both await load K
A times out / cancels at its 100ms deadline
B still wants the result within its 400ms deadline
```

If the cache layer lets **A directly cancel the shared task**, B fails needlessly despite having budget left. Conversely, keeping unneeded work running when all callers vanish wastes resources.

**No single cancellation rule fits every provider.** Verify:

- Does `future.cancel(true)` interrupt the underlying loader?
- Does each follower receive an independent derived future or the shared instance?
- Does cancelling one `Mono` cancel the shared upstream subscription?
- Are pending entries evicted or kept after cancellation?
- Can orphaned loads keep running after every subscriber disconnects?
- Does a late successful completion still populate the cache per contract?

In custom adapters, separate **"one caller stopped waiting"** from **"cancel the shared loader"** using reference counting or explicit ownership policies. Avoid handing a raw shared `CompletableFuture` to callers that might arbitrarily call `complete`/`cancel` and affect other consumers.

## 20. Cache Errors Differ from Absent Origin Results

A reactive pipeline can terminate in distinct ways:

```text
onNext(ProductCard) + onComplete
    -> valid FOUND

onComplete without onNext
    -> empty source result; requires business interpretation

onError(databaseTimeout)
    -> origin failure, NOT NOT_FOUND

onError(redisUnavailable)
    -> cache/provider failure, origin state unknown

onCancel
    -> caller stopped waiting, NOT cache MISS
```

Dangerous code:

```java
return repository.findById(id)
    .onErrorResume(error -> Mono.empty());
```

This converts a **DB timeout** into **product absent**, which can then be cached as an empty/negative result unintentionally.

Better:

```java
return repository.findById(id)
    .onErrorMap(DatabaseDriverException.class,
        error -> new SourceUnavailableException("DB unavailable", error));
```

Exception classes are illustrative; match actual driver exceptions. The API layer decides between bounded fallbacks or returning `503`. **Negative caching is valid only when the origin confirms `NOT_FOUND`**, never to mask driver errors.

### Spring Cache Provider Errors

Spring Cache handles cache errors via `CacheErrorHandler` for covered operations, yet that handler **does not automatically catch every async error occurring after method return** or every reactive signal. Write integration tests to trace how errors reach subscribers, futures, metrics, and fallbacks.

## 21. Null, Empty, Negative, and "Cached Value" in Async Mode

Keep these states separate:

| State | Example | Cache as Value? |
| --- | --- | --- |
| `CACHE_MISS` | No valid key entry | Must load origin |
| `FOUND(ProductCard)` | Origin returns object | Cacheable |
| `FOUND("")` | Valid empty string | Cacheable |
| `FOUND([])` | Successful search with 0 hits | Cacheable |
| `NOT_FOUND` | Origin confirms absent | Negative cache only with dedicated TTL/invalidation |
| `Mono.empty()` | Publisher completes with no items | Explicitly map to domain/entry policy |
| `CompletableFuture.completedFuture(null)` | Future completes with null | Must test provider/Spring null policy |
| `UNAVAILABLE` | Redis/DB timeout | Never cache as `NOT_FOUND` |
| `CANCELLED` | Caller unsubscribed | Does not mean data is absent |

### `unless` and `sync`

With `@Cacheable(sync=true)`, Spring forbids combining `unless`. Never convert:

```java
@Cacheable(cacheNames = "productCard", unless = "#result == null")
```

to:

```java
@Cacheable(
    cacheNames = "productCard",
    unless = "#result == null",
    sync = true
)
```

expecting it to remain valid. Use an **explicit outcome wrapper or admission adapter** to filter positive/negative/null results after async completion.

Even on non-sync `@Cacheable` with async return types, **how `#result` evaluates upon completion** can depend on features and versions; test it directly rather than extrapolating from synchronous paths.

## 22. Reactive Context and Authorization: Never Let Hits Skip Security

In reactive stacks, security/tenant context often lives in the **Reactor Context**, not in a `ThreadLocal` when the Java method is called. Meanwhile, Spring's cache interceptor typically computes keys from **method parameters at invocation time**.

Dangerous example:

```java
@Cacheable(cacheNames = "productCardReactive", key = "#productId")
public Mono<ProductCard> read(UUID productId) {
    return ReactiveSecurityContextHolder.getContext()
        .flatMap(ctx -> authorization.assertCanRead(ctx, productId))
        .then(reactiveRepository.load(productId));
}
```

On a cache hit where the method body is skipped, the permission check **inside the returned Publisher** may never execute. Keying solely on `productId` also omits tenant/actor scope.

### Separate Authorization from the Cached Reader

```java
@Service
class AuthorizedReactiveProductFacade {
    private final ReactiveAuthorization authorization;
    private final ReactiveProductReader reader;

    Mono<ProductCard> read(Authentication actor,
                           UUID tenantId, UUID productId) {
        return authorization.assertCanRead(actor, tenantId, productId)
            .then(Mono.defer(() -> reader.read(tenantId, productId)));
    }
}
```

Design principles:

1. Every subscription through the facade **checks authorization**.
2. Only after authorization succeeds is the cached reader invoked.
3. The reader's key contains **`tenantId`/`productId`** and all value-affecting dimensions.
4. If payloads vary by role, locale, pricing tier, or feature flag, keys/architecture must distinguish them too.
5. Never embed raw JWTs, emails, or PII into cache keys or metric labels just to pass context.

This code is a **structural illustration** needing imports, constructors, and a `ReactiveAuthorization` contract returning `Mono<Void>` (or equivalent). Cached methods must be invoked through Spring beans/proxies.

**A fast reactive cache hit returning another tenant's data is a security breach.** Framework upgrades never fix underscoped keys.

## 23. AOP Traps, Self-Invocation, and Publisher-Returning Methods

Suppose:

```java
@Service
class ProductService {
    public Mono<ProductCard> read(UUID tenantId, UUID productId) {
        return this.readCached(tenantId, productId);
    }

    @Cacheable(cacheNames = "productCardReactive")
    public Mono<ProductCard> readCached(UUID tenantId, UUID productId) {
        return reactiveRepository.load(tenantId, productId);
    }
}
```

In standard Spring proxy mode, `this.readCached(...)` is **self-invocation** and bypasses the cache interceptor, silently disabling caching even on fully supported async frameworks/providers.

Related bugs:

- Creating services with `new` instead of using Spring beans.
- Calling methods not intercepted by the proxy.
- Misplacing cache annotations on classes/methods invisible to current proxy config.
- Mixing `@Async` and `@Cacheable` without verifying advice order.
- Returning cold publishers and asserting **method call count** instead of **subscription count**.

### Testing the Right Boundaries

- Boot a real Spring application context.
- Obtain the service via dependency injection/proxy.
- Subscribe to `Mono`/`Flux` or `join` futures within a test deadline.
- Count actual origin queries/subscriptions.
- Verify the value is cached only after completion.
- Repeat against production-matching providers and versions.

Never draw conclusions from compilation alone or unit tests calling `new ProductService(...)`.

## 24. Reactive Transactions and After-Commit Invalidation

An async read can run concurrently with a write:

```mermaid
sequenceDiagram
    participant R as Reactive Reader
    participant DB as Database
    participant W as Writer
    participant C as Cache
    R->>DB: Read product revision=17
    DB-->>R: Revision 17
    W->>DB: UPDATE revision=18; COMMIT
    W->>C: Invalidate product key
    R->>C: Async load completes, puts revision=17
    Note over C: Stale fill without version guard
```

The mechanism mirrors synchronous caching, yet **the wider gap between invocation and completion** makes testing this race essential.

### Reactive Transactional Events Have Specific Rules

In imperative code, `@TransactionalEventListener(phase = AFTER_COMMIT)` works with thread-bound transactions. In **reactive transactions**, transaction context flows through the **Reactor Context**, not `ThreadLocal`. Spring versions supporting reactive transactional events require propagating context properly, such as via **`TransactionalEventPublisher`** per API docs.

Never copy an imperative listener into a reactive transaction assuming after-commit execution works automatically. Test:

- When the transaction commits, does the event fire?
- When it rolls back, are spurious invalidations avoided?
- Does the event pipeline carry exact revisions and aggregate IDs?
- When consumers or Redis fail, are events retried or lost?
- If the process crashes post-commit, can invalidations recover?

**An in-process after-commit listener is not a durable event queue.** For strict freshness, use a transactional outbox/CDC with idempotent consumers, retries, and reconciliation.

## 25. Versioned Updates to Prevent Async Stale Fills

A simpler approach than bare `@Cacheable` stores metadata with the payload:

```json
{
  "schemaVersion": 3,
  "sourceRevision": 18,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {
    "productId": "p-42",
    "name": "Backpack"
  }
}
```

In an async flow:

```text
T0 load A starts, reads rev17
T1 writer COMMITs rev18
T2 cache invalidated
T3 load B reads rev18, puts rev18
T4 load A finishes late, tries to put rev17
```

**`sync=true` does not stop A from another JVM or separate loader path from regressing the cache.** Choose safeguards matching consistency needs:

- **Bounded eventual freshness:** TTL/hard deadline plus post-commit invalidation.
- **Read-your-writes:** pass `minRevision` on post-write reads.
- **CAS / put-if-newer:** compare and write atomically by revision.
- **Version floor / tombstone:** retain the minimum revision even after payloads are `DEL`eted/expired.
- **Authoritative origin:** financial writes, inventory deductions, and immediately revoked permissions.

In Redis Cluster, multi-key value + revision-floor Lua/transactions must share a slot via hash tags. In Caffeine, `asMap().compute` is atomic per key **within one JVM**, not across multiple JVMs.

**Cache puts after future completion must uphold the exact same consistency contract as synchronous puts—never relax rules just because APIs are async.**

## 26. Two-Tier Caffeine L1 and Redis L2: Never Reset Data Age

A read pipeline:

```mermaid
flowchart LR
    API[WebFlux API] --> L1{Caffeine async L1}
    L1 -->|Miss| L2{Redis L2}
    L2 -->|Miss| DB[(Data origin)]
    L2 -->|Hit| P[Promote with deadline/version]
    P --> L1
    DB --> W[Version-aware cache fill]
    W --> L2
    W --> L1
```

**Declaring two `CacheManager` beans does not build this pipeline.** You need a multi-tier adapter or explicit orchestration code.

Suppose:

```text
T=0   PostgreSQL validated rev18, hard deadline T=60
T=55  Redis L2 hits; JVM A promotes to Caffeine L1
      with expireAfterWrite 20s
T=60  Origin hard freshness expires
T=70  Caffeine may still physically hold the value
```

Checking only L1 TTL serves expired data. Carry `hardExpiresAt`/revision from the origin and validate deadlines on hits, or cap L1 residence to remaining time.

### Reactive Redis Outage

When L1 misses and Redis times out:

- Never convert timeouts into `Mono.empty()` or `ProductMissing`.
- Fall back to the DB only within concurrency/rate budgets.
- If stale fallback is permitted, serve stale entries **only within the declared hard deadline**.
- If the origin also fails and freshness is strict, fail or degrade cleanly.
- Never let every subscriber retry indefinitely and multiply origin load.

## 27. Testing `CompletableFuture` Against Real Providers

Tests should use:

- A Spring context with `@EnableCaching`.
- `asyncCaffeineCacheManager` with async mode enabled.
- Calls routed **through the Spring proxy**.
- A fake or mock repository able to hold an incomplete future.
- Fresh region/keys per test for cold state.
- A counter tracking **actual origin calls**.

Test skeleton:

```java
@Test
void cachesCompletedFutureValue() {
    UUID tenant = UUID.randomUUID();
    UUID product = UUID.randomUUID();

    ProductCard card = new ProductCard(
        product, "Backpack", 250000L, 17L);

    CompletableFuture<ProductCard> pending = new CompletableFuture<>();
    AtomicInteger sourceCalls = new AtomicInteger();

    fakeRepository.onRead(key -> {
        sourceCalls.incrementAndGet();
        return pending;
    });

    // cachedReader is a real Spring bean, not new Class().
    CompletableFuture<ProductCard> first =
        cachedReader.read(tenant, product);

    pending.complete(card);
    assertEquals(card, first.join());

    // Await async cache write completion using an adapter/condition.
    CompletableFuture<ProductCard> second =
        cachedReader.read(tenant, product);

    assertEquals(card, second.join());
    assertEquals(1, sourceCalls.get());
}
```

This is **Java/JUnit integration pseudocode**, not standalone compilable code: `fakeRepository.onRead` must match real loader signatures and completion mechanics alongside fields, constructors, imports, and Spring test setup.

**Avoid tests using pre-completed futures**, as they hide bugs where pending handles are cached or async cache writes lag. Avoid `Thread.sleep` for synchronization; use promises/latches and bounded deadlines.

### Test Concurrent Same-Key Coalescing Separately

Hold the future pending, send 16 concurrent callers for the same key through the cache proxy, then complete it; **count `sourceCalls` before completion**. If the provider supports single-flight, duplicate loads drop. Sequential calls after completion test cache hits, not in-flight coalescing.

## 28. Testing `Mono` by Subscription Count

For Reactor, count **subscriptions to the origin**, not just how many times the Java method returned a `Mono`.

Conceptual example:

```java
AtomicInteger subscriptions = new AtomicInteger();

Mono<ProductCard> source = Mono.defer(() -> {
    subscriptions.incrementAndGet();
    return Mono.just(card);
});

fakeReactiveRepository.returnFor(key, source);

// reader is a bean obtained through the Spring caching proxy.
StepVerifier.create(reader.read(tenant, product))
    .expectNext(card)
    .verifyComplete();

StepVerifier.create(reader.read(tenant, product))
    .expectNext(card)
    .verifyComplete();

assertEquals(1, subscriptions.get());
```

Requires `reactor-test`, a fake repository fixture, and test cache isolation. When cache writes occur **asynchronously**, wait on the cache-updated condition with a deadline rather than assuming instantaneous availability.

### Why This Test Catches Version Differences

If a cache stores only **the cold `Mono` object**, two subscriptions query the origin twice even though the second method call "hit" the cache. When **completed-value adaptation** works, the post-completion request reads the cached value without re-subscribing to the origin.

**Prove that behavior at runtime rather than inferring it from `pom.xml`/`build.gradle` versions.**

## 29. Testing `Flux`: Values, Completion, and Size Bounds

For `Flux<ProductCard>`, verify:

1. How many items did the origin actually emit?
2. Is the entry cached only after **valid completion**?
3. On a hit, are items replayed in the expected order and structure?
4. If upstream emits `onError` partway through, is a partial list prevented from being cached?
5. If a subscriber cancels early, is an incomplete snapshot prevented from being saved?
6. For infinite `Flux` streams, is unbounded buffering prevented?
7. What are the memory and serialization footprints of the cached `List`?
8. Do query keys include full pagination, filters, and sort order?

Test snippet:

```java
StepVerifier.create(reader.searchPage(tenant, "backpacks", 1))
    .expectNextMatches(page -> page.items().size() == 2)
    .verifyComplete();

StepVerifier.create(reader.searchPage(tenant, "backpacks", 1))
    .expectNextMatches(page -> page.items().size() == 2)
    .verifyComplete();

verify(fakeRepository, times(1))
    .findPage(eq(tenant), eq("backpacks"), eq(1), anyInt());
```

This tests a finite `Mono<ProductPage>`. For raw `Flux`, also assert emission counts and source subscriptions—not just repository method calls.

### Memory and Backpressure

Real-time streaming `Flux` pipelines may emit millions of items or never complete. **Collect-to-list caching** does not fit them. Prefer:

- Caching metadata or **bounded snapshots**.
- Paginating results.
- Caching size-bounded `Mono<List<T>>`.
- Dedicated stream/event stores for continuous feeds.
- Skipping caching when reuse is low or lifetimes are tiny.

## 30. Provider/Version Support Test Matrix

| Scenario | What to Verify |
| --- | --- |
| Spring Framework < 6.1 returning `Mono.defer` | Caches publisher object or value? Do two subscriptions repeat origin calls? |
| Spring Framework 6.1+ with async Caffeine mode | Stores value after completion per contract |
| Caffeine manager without async mode enabled | Is async retrieval supported or what fails? |
| Pending `CompletableFuture` | Never treated as completed cached business value |
| Successfully completed `CompletableFuture` | Next call hits without invoking a new loader |
| Future completed exceptionally | Never cached as a valid success entry |
| Cancelled future | Never converted to `NOT_FOUND` or invalid cached error |
| `Mono.just(value)` | Value read and cached per expected semantics |
| `Mono.defer(source)` | Count origin subscriptions, not just method invocations |
| `Mono.empty()` | Null/negative policy verified explicitly |
| `Mono.error(timeout)` | Never turned into empty/`NOT_FOUND` |
| Finite `Flux` | Collected and replayed with exact order and size |
| `Flux` errors after second emission | Partial snapshot never cached |
| Never-completing `Flux` | No unbounded buffering/caching |
| `@Cacheable(sync=true)` same key in one JVM | Provider coalesces **real** async work |
| `sync=true` with `unless` | Unsupported combination avoided |
| Two cache names + `sync=true` | Operation restriction surfaced |
| `@Async` alongside `@Cacheable` | Runtime advice order and thread execution verified |
| Self-invocation | Exposes bypassed proxy |
| Reactor Context carrying actor/tenant | Cache hits never skip authorization |
| Two tenants sharing one product ID | Zero cross-tenant values served |
| `RedisCache` provider/version | Whether `Cache.retrieve` is actually supported |
| Redis timeout / Cluster redirect | Treated as `CACHE_UNAVAILABLE`, not business miss |
| Two JVMs missing L2 simultaneously | Never assumed distributed single-flight |
| Caffeine L1 promotes entry nearing hard deadline | Does not extend origin lifetime |
| Writer COMMITs after loader read old value | Version guard/floor enforced per policy |
| Reactive post-commit transactional event | Fires at right time with proper context |
| Autoscale/restart cold cache | Origin budget stays respected |
| Cache memory under large values | Heap/GC/eviction remain within budget |
| Provider version upgrade | Re-run compatibility and concurrency suite |

Run tests across your **real deployment matrix**: Framework + Boot + Reactor + provider + serializer/driver. Focus on versions actively deployed or slated for upgrade.

## 31. Hands-On Verification of Provider Capabilities

A brief runtime checklist for any async cache region:

```text
1. Record Framework, Boot, and provider versions.
2. Identify runtime CacheManager and Cache implementation classes.
3. Verify Cache.retrieve support for your use case.
4. Pick a cold key and make the loader return a pending Future/Mono.
5. Send multiple same-key requests while the loader is pending.
6. Count actual origin loads/subscriptions.
7. Complete successfully -> verify subsequent call hits cache.
8. Repeat with exceptions, null/empty, cancellation, and timeouts.
9. Repeat with distinct keys to catch overly coarse locking.
10. Repeat across two JVMs with real Redis when multi-instance.
11. Measure memory, origin QPS, waiter p99, and commit-to-visible lag.
12. Enable in production via canary only once SLOs pass.
```

### Direct Cache SPI Probe When Appropriate

```java
org.springframework.cache.Cache cache =
    cacheManager.getCache("productCardReactive");

if (cache == null) {
    throw new IllegalStateException("Unknown cache region");
}

// Run only in test/diagnostic environments:
// Cache.retrieve(key) may throw UnsupportedOperationException;
// immediate misses follow Cache SPI semantics.
try {
    var asyncLookup = cache.retrieve(testKey);
    // Never join/block on an event loop.
    // Subsequent assertions must inspect outcome per provider contract.
} catch (UnsupportedOperationException unsupported) {
    // Flag this provider/region as lacking async retrieve support.
}
```

**Never treat a non-throwing `retrieve` call as sufficient proof.** Test loading, completion, concurrency, nulls/errors, and real request execution. An adapter may expose the method while still blocking threads or locking too broadly.

## 32. When to Use Annotations vs. Writing Reactive Cache-Aside

| Requirement | `@Cacheable` with Supporting Provider | Explicit Reactive Adapter |
| --- | --- | --- |
| Small, bounded snapshot reads | Usually suitable | Works, though more code |
| Simple `CompletableFuture<T>` | Suitable if 6.1+ adapter behaves properly | Needed for custom cancellation/admission |
| Single-value `Mono<T>` | Suitable if source-subscription tests pass | Needed for non-blocking I/O when provider lacks it |
| Unbounded streaming `Flux<T>` | Usually **unsuitable** (collect-to-list) | Can cache discrete snapshots/pages, not the stream |
| Negative TTL distinct from positive | Needs custom region/adapter | Easy to make outcomes and TTLs explicit |
| Source-revision CAS | Annotations alone are insufficient | Needs adapter/version-aware put |
| Multi-tier L1/L2 promotion | Two managers do not self-orchestrate | Requires explicit orchestration |
| Cross-JVM single-flight | Not provided by default | Needs dedicated coordinator if justified |
| Complex Redis error policies | Limited hooks; requires testing | Direct error classification and fallbacks are clearer |
| Development speed | Very helpful for simple semantics | Depends on maintenance overhead |

**The decision is not "reactive always requires manual code."** When Spring and the provider support your return type cleanly under a simple contract, annotations are safe and concise. When hard deadlines, CAS, multi-tiering, or true streaming apply, explicit adapters are much easier to test and control.

## 33. Post-Deployment Observability

To prove async/reactive caching actually reduces origin load, look beyond Spring hit counters:

| Signal | Meaning |
| --- | --- |
| `cache_lookup_total{outcome="hit/miss/unavailable"}` | Are caches genuinely hitting? |
| `source_subscription_total` | Actual subscriptions/queries reaching the reactive origin |
| `source_future_started_total` | Async origin tasks initiated |
| `source_future_completed_total{result="success/error/cancel"}` | Completions by outcome |
| `loader_inflight` and `loader_duration_seconds` | Concurrent origin work and leader p99 |
| `cache_waiter_inflight`, `cache_wait_duration_seconds` | Are single-flight waits inflating p99? |
| `executor_active_threads`, `executor_queue_depth` | Are async JDBC wrappers saturating executors? |
| `reactive_subscriber_cancel_total` | Rate of caller cancellations |
| `flux_elements_collected` / payload bytes | Are streams buffering excessively? |
| `cache_load_error_total` | Exceptions and serialization failures |
| `redis_get_rate`, Redis latency/timeouts | Is Redis L2 absorbing load or failing? |
| `db_query_qps`, DB pool wait | Is caching genuinely sparing the DB? |
| `caffeine_estimated_size`, JVM heap/GC | How much RAM do values, futures, and lists consume? |
| `commit_to_visible_lag`, revision gap | Are responses staying within freshness SLOs? |

**Caffeine `CacheStats` does not provide all of these metrics out of the box.** Source subscriptions, waiter counts, cancellations, and commit-to-visible lag typically require application/adapter instrumentation.

Never attach raw cache keys, emails, actor IDs, or unbounded tenant IDs as metric labels. Use bounded labels like cache region, provider, outcome, aggregate type, and controlled sampling.

### Never Confuse Method-Call Hits with Source Reuse

A `Mono.defer` cached as an object can produce:

```text
Spring-level method cache hit: 90%
Actual DB subscription reduction: 0%
```

This failure mode is completely real under improper adaptation. **Actual source query count** proves technical value, while freshness and security make that value valid.

## 34. Case Study: WebFlux Catalog Across 16 JVMs

Hypothetical setup:

```text
16 Spring Boot JVMs running WebFlux
Spring Framework version: must verify at runtime
Caffeine L1: local, aiming to use async mode
Redis L2: shared, possibly Clustered
PostgreSQL: authoritative origin

APIs:
  GET /products/{id} -> Mono<ProductCard>
  GET /search?page=... -> Flux<ProductCard>
  loadCardAsync(...) -> CompletableFuture<ProductCard>

Traffic:
  Hot product p-42: 8,000 GET/s
  Origin load p95: 250ms
  Each JVM starts with cold caches after rolling deploy

Constraints:
  ProductCard may only be stale within published bounds
  Checkout prices must be verified at the origin
  Tenant A and B may share the same product ID
  Redis outages must not overload PostgreSQL
```

### Comprehension Questions

1. Why might Spring Framework prior to 6.1 cache `Mono` differently from 6.1+?
2. If Spring caches a `Mono.defer` as an object, why can two subscriptions execute two DB queries?
3. From 6.1 onward, should `CompletableFuture` cache the Future object or the completed value under adaptation?
4. With Caffeine, which setting must be checked to enable async cache mode?
5. Does the existence of `Cache.retrieve(key)` prove a provider is non-blocking and coalesces properly?
6. Why is an unbounded streaming `Flux` unsuitable for collect-to-list caching?
7. If a page holds 2,000 DTOs × 4 KiB, roughly how many MiB is the payload on one JVM?
8. Across 16 JVMs caching that same page, what is the estimated fleet payload in MiB?
9. If two same-key requests coalesce on one JVM, does that mean only one loader runs across all 16 JVMs?
10. Does `Mono.empty()` automatically give a 5-second TTL negative cache?
11. If Redis times out, should you add `onErrorResume(err -> Mono.empty())` to "keep the API up"?
12. When combining `@Async` and `@Cacheable`, what must be verified about proxy/advice ordering?
13. Why should authorization never live solely inside the `@Cacheable` method body?
14. When a method reads tenant from Reactor Context while the cache key holds only `productId`, what goes wrong?
15. After a writer commits rev18, a rev17 loader finishes late: what mechanism is needed?
16. If Redis L2 hits at T=55 for a value with hard deadline T=60, may L1 receive a fresh TTL extending to T=75?
17. If method cache hits rise while source subscriptions keep climbing, what should be investigated?
18. When one follower cancels a shared future, what impact on sibling followers must be checked?
19. Which metrics prove caching reduces queries without hurting p99 or heap?
20. Which criteria decide between annotations vs. explicit reactive cache-aside?

### Quantitative Hints

Within 250 ms, hot-key arrivals:

\[
8{,}000\times0.25=2{,}000\text{ requests}
\]

Distributed evenly across 16 JVMs:

\[
2{,}000/16=125\text{ requests/JVM}
\]

If each JVM coalesces same-key loads cleanly within one wave, total origin loads drop from thousands to **roughly 16 loads**. That is an ideal model, **not a distributed single-load guarantee**. If Redis L2 already holds a valid entry, origin loads can be lower; if loaders error/retry, they can be higher.

For a 2,000-item page × 4 KiB: **8,000 KiB ≈ 7.8125 MiB/JVM**; across 16 JVMs roughly **125 MiB** of payload, excluding overhead/GC. As hot pages multiply or unbounded `Flux` streams grow, memory can become the bottleneck before the DB.

### Acceptance Checklist

- [ ] Recorded exact runtime versions of Spring Framework, Boot, providers, Reactor, and drivers.
- [ ] Verified the difference between caching a publisher object vs. caching completed values.
- [ ] Tested `CompletableFuture` pending, success, error, and cancellation cases.
- [ ] Tested `Mono.defer` using **origin subscription counts**.
- [ ] Tested `Mono.empty`, negative/null caching, and error classification.
- [ ] Cached only finite `Flux` sequences with explicit memory bounds; preferred bounded page snapshots.
- [ ] Enabled Caffeine async mode matching the runtime provider/API version.
- [ ] Verified Redis `Cache.retrieve`/writer/driver behavior empirically rather than guessing.
- [ ] Followed `sync=true` annotation restrictions and tested same-key coalescing.
- [ ] Tested distinct-key bursts and multi-JVM behavior to verify true locking scope.
- [ ] Avoided unverified self-invocation or `@Async` advice ordering.
- [ ] Bounded executors, JDBC pools, and waiting follower counts.
- [ ] Prevented cache/DB errors or cancellations from turning into `NOT_FOUND`.
- [ ] Kept authorization running on every call and scoped keys by tenant/view/locale.
- [ ] Coordinated post-commit invalidation properly with reactive transaction contexts.
- [ ] Enforced revision guards and hard deadlines where freshness SLOs require them.
- [ ] Avoided mistaking two `CacheManager` beans for L1/L2 orchestration.
- [ ] Measured DB queries, subscriptions, cache hits, p99, memory, and freshness.
- [ ] Tested Redis timeouts/failovers and ran version-upgrade canaries.

## Conclusion

**Caching for asynchronous and reactive methods must be verified against exact Spring Framework versions and concrete cache provider capabilities.** From Spring Framework 6.1 onward, the cache abstraction adapts `CompletableFuture` and Reactor `Mono`/`Flux` to cache results **after completion**—collecting finite `Flux` streams into lists before storing. Caffeine requires enabling its corresponding async cache mode; Redis and other providers must be verified for `Cache.retrieve`, driver/writer behavior, and non-blocking I/O via integration tests rather than library names alone.

**`@Cacheable` does not make blocking publishers non-blocking, does not guarantee a single cluster-wide loader, and does not solve transactions, invalidation, authorization, or source revisions.** To fulfill `DATA_CACHING` goals, verify **runtime versions, proxy paths, actual origin subscriptions, completion/error/cancellation behavior, TTLs, hard deadlines, RAM bounds, origin load, and Redis failure fallbacks**. Only once tests confirm **real query reduction, healthy p95/p99, and scoped, sufficiently fresh data** is async/reactive cache integration ready for production.

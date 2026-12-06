# Distinguishing Synchronous Lookup from Asynchronous Data Loading

> **Chapter:** Lookup and Loading  
> **Module:** DATA_CACHING  
> **Focus:** Selecting cache lookup and data loading approaches to reduce latency and source load while controlling correctness, freshness, and operational resources.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **synchronous lookup** from **asynchronous loading**, recognizing them as two related design choices that are not strictly opposites.
2. Trace request behavior across **cache hit, cache miss, loading-in-progress, load success, and load failure** states.
3. Choose among **waiting for fresh data**, **serving bounded stale data**, and **preloading** based on the business freshness contract.
4. Use `LoadingCache` and `AsyncLoadingCache` in Caffeine conceptually, while understanding limitations when integrating Redis and Spring Cache.
5. Design concurrency limits, timeouts, cache stampede protection, invalidation, and effectiveness metrics for asynchronous loading flows.

## 1. Two Terms Describing Two Different Parts of the Data Flow

**Cache lookup** is the act of checking whether a value exists for a cache key. **Data loading** is the act of fetching or computing a value from an authoritative source when data is absent or no longer usable.

- **Synchronous lookup:** the lookup call returns a result (or absence of result) directly to the calling thread; if the API combines lookup and synchronous loading, the calling thread waits for loading to finish on a miss.
- **Asynchronous loading:** the work of fetching/computing data can run off the calling thread and is represented by a `CompletableFuture`, `CompletionStage`, `Mono`, or equivalent mechanism; the result is not necessarily available immediately.

A common source of confusion is assuming *lookup* and *load* are synonymous. For example, you can perform a **very fast synchronous** in-memory cache lookup, then kick off an **asynchronous** task to load data if it misses. Conversely, reading Redis via an asynchronous client does not inherently include loading data from a database on a miss.

### Two Design Axes to Evaluate Separately

| Axis | Option 1 | Option 2 | Meaning |
| --- | --- | --- | --- |
| Lookup API | Returns result directly | Returns `Future`/reactive type | How callers receive the value or eventual result |
| How miss loads run | Runs on calling thread | Runs on another executor/thread or async I/O | Where fetching/computation work happens |
| How requests respond | Waits for fresh result | Serves stale/placeholder or available result | Correctness and UX decision |
| Cache location | Inside the same JVM | Over the network like Redis | Lookup cost and cross-instance sharing |

A method returning `CompletableFuture<T>` does not by itself prove the underlying I/O is non-blocking: if the method runs synchronous JDBC on a separate thread pool, the operation is still **blocking**, merely without directly blocking the original calling thread.

## 2. Cache Hits and Misses Determine Execution Flow

Suppose an API `GET /catalog/categories?tenant=t-42&locale=vi-VN` needs categories from a database. Three situations arise:

1. **Hit:** the cache holds a valid value. The application reads and returns it by key without querying the source.
2. **Miss:** the cache has no value yet. The application must query the source or decide it cannot return a result yet.
3. **In-flight load:** an earlier request has started loading the same key but has not finished. The application can share the in-flight work or launch duplicate work if no coordination exists.

Two basic flow patterns:

```mermaid
flowchart TD
    A["Request by key"] --> B{"Cache hit?"}
    B -- "Yes" --> C["Return valid value"]
    B -- "No" --> D{"Miss policy?"}
    D -- "Synchronous load" --> E["Caller executes/waits for load"]
    E --> F["Store in cache, return result"]
    D -- "Asynchronous load" --> G["Start/share Future"]
    G --> H{"Caller needs fresh data now?"}
    H -- "Yes" --> I["Await Future with timeout"]
    I --> F
    H -- "No, stale permitted" --> J["Return stale/fallback per contract"]
    G --> K["Load completes and updates cache"]
```

**Important:** if the caller still awaits (`await`) data on a miss, asynchronous loading can improve thread utilization yet **does not eliminate the DB/API wait time** experienced by the user. Only by serving stale/placeholder values, staging responses, or preloading can response wait times drop; in those cases, data quality and freshness must be explicitly specified.

## 3. How Do Synchronous Lookup and Loading Work?

With **synchronous cache-aside**:

```text
Request thread
  |
  +-- cache.get(key)
        |
        +-- HIT  -> return value
        |
        +-- MISS -> call database/API or compute
                    -> cache.put(key, value)
                    -> return value
```

If the source takes 180 ms to respond, the request thread may wait for most of that duration. On a cache hit, cost can be tiny for local caches; on a miss, latency roughly equals source time plus lookup/cache-write overhead.

### When Synchronous Is Appropriate

- Loading work is fast and stable, misses are rare, or concurrency is low.
- The API must return fresh values and waiting is acceptable.
- The system has enough thread/connection resources; sequential logic is easy to follow and inspect for errors.
- Business workflows have strict correctness requirements, needing authoritative source reads instead of stale copies.

### Risks to Understand

- When the cache is cold or many keys expire together, many requests can pile up waiting on the source.
- With bounded request threads or connection pools, waiting can increase queuing and timeouts.
- A hand-written `get-if-missing -> load -> put` implementation can cause many concurrent requests missing the same key to query the source together; this is a form of **cache stampede**. Per-key load coordination (single-flight) is needed if keys are hot and loads are expensive.

Synchronous does not mean "inefficient": with high hit rates, simple operations, and manageable load, it can be the easiest option to operate.

## 4. How Does Asynchronous Loading Work?

An asynchronous loading API typically returns an object representing a future result:

```text
Request thread
  |
  +-- asyncCache.get(key)
        |
        +-- HIT: already completed or immediately completable Future
        |
        +-- MISS: create/find in-flight Future
                       |
                       +-- executor / async DB client / async HTTP client
                       +-- completes with success or failure
```

Callers can register callbacks/continuations instead of tying up the request thread while waiting:

```java
CompletableFuture<ProductDto> pending = asyncCache.get(key);

return pending.thenApply(product ->
    new ProductResponse(product.id(), product.name())
);
```

This snippet is illustrative: `asyncCache` and DTO types are supplied by the application. If the caller immediately invokes `pending.join()` or `pending.get()` on the request thread, the calling thread is still blocked. When using a web framework supporting asynchronous completion, returning `CompletableFuture` at the controller boundary lets the framework manage completing the response.

### Real Benefits

- Reduces time **holding the calling thread** while waiting on I/O if the rest of the pipeline stays non-blocking.
- Supports composing multiple independent tasks when several pieces of data are needed for one response.
- Enables sharing an in-flight Future among multiple callers for the same key (if the cache/provider guarantees this behavior).
- Fits refresh/prefetch flows and paths permitting bounded stale data.

### Real Costs

- Managing Futures, exceptions, timeouts, cancellations, and context propagation.
- Requires bounded thread pools, queues, or async clients; firing unbounded tasks can overload the DB.
- Prone to out-of-order update bugs: a load from an older snapshot can finish after an invalidation.
- Must track who consumes the result and what to return when loading fails.

Asynchrony is a **work-orchestration** model; it does not guarantee fresh data, does not automatically raise hit rates, and does not reduce source load when all keys miss.

## 5. Comparison Table by Operational Criteria

| Criterion | Synchronous Lookup/Load | Asynchronous Loading |
| --- | --- | --- |
| Value on hit | Usually returned directly | May receive an already-completed Future; interface depends on API |
| On miss | Caller waits for load work | Receives Future/task; can wait, compose, or serve stale |
| Request thread | Can be held until load finishes | Can be released back to framework if pipeline is non-blocking |
| Miss latency to fresh data | Depends on source cost | Still depends on source cost, plus scheduling overhead |
| Error handling | Throws or returns error directly | Future fails; must handle at async boundaries |
| Concurrent misses | Must avoid duplicate source loads | Can share in-flight Future; must verify sharing scope |
| Observability/debugging | Straight call flow, easy stack traces | Requires cross-task tracing, measuring queue time and completion errors |
| Specific risks | Ties up threads and connections when source slows | Queue backlog, missing concurrency bounds, failing callbacks, overdue loads |
| When suitable | Fast loads, moderate load, immediate fresh data required | Slow I/O, high concurrency, composing multiple tasks, or refresh/prefetch |

Performance numbers are meaningful only when measured against comparable workloads and data sources. Waiting on a query via a Future does not turn a 200 ms query into a 2 ms query.

## 6. Practical Example with Caffeine LoadingCache

In Caffeine, `LoadingCache<K,V>` attaches a loader to value retrieval. Illustrative Java example:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

public class CategoryService {
    private final CategoryRepository repository;
    private final LoadingCache<CategoryKey, CategoryDto> categories;

    public CategoryService(CategoryRepository repository) {
        this.repository = repository;
        this.categories = Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(10))
            .recordStats()
            .build(key -> repository.loadCategory(key));
    }

    public CategoryDto get(CategoryKey key) {
        return categories.get(key);
    }
}
```

`CategoryRepository`, `CategoryKey`, and `CategoryDto` are assumed application types; the example is not a standalone compilable application.

Flow:

1. `categories.get(key)` is called.
2. If a valid value is already present, returns the stored result.
3. If not present, the loader invokes the repository to load it.
4. Upon completion, the value is stored and returned if valid per cache rules.

Caffeine provides cache-integrated loading that coordinates concurrent calls for the same key within one instance; do **not** assume cross-JVM single-flight. A failed loader must be handled at the service boundary and never silently turn source errors into valid values.

If data updates before TTL expires, accurate invalidation is still necessary. The 10-minute TTL in this example is illustrative, **not a recommended TTL for every category**.

## 7. Practical Example with Caffeine AsyncLoadingCache

`AsyncLoadingCache<K,V>` supports a model returning `CompletableFuture<V>`, allowing the application to await asynchronously.

```java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public class AsyncCategoryService {
    private final AsyncLoadingCache<CategoryKey, CategoryDto> categories;

    public AsyncCategoryService(
        CategoryRepository repository,
        Executor boundedIoExecutor
    ) {
        this.categories = Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(10))
            .executor(boundedIoExecutor)
            .recordStats()
            .buildAsync((key, executor) ->
                CompletableFuture.supplyAsync(
                    () -> repository.loadCategory(key), executor
                )
            );
    }

    public CompletableFuture<CategoryDto> get(CategoryKey key) {
        return categories.get(key);
    }
}
```

**Accurate analysis of the example's behavior:**

- `repository.loadCategory(key)` is assumed here to be a synchronous call. `supplyAsync` offloads the blocking operation onto a thread from `boundedIoExecutor`; it **does not convert JDBC into non-blocking I/O**.
- The executor must be configured with bounded workers/queues, an intentional overload policy, and alignment with the DB connection pool; never spawn a new thread per request.
- Calling `get()` returns a Future quickly in many cases, yet obtaining a **fresh value** on a miss still waits on the repository.
- Returning the Future to a suitable controller/framework avoids blocking request threads while waiting. Calling `join()` immediately forfeits most thread-freeing benefits.
- Sharing one in-flight Future per key depends on the API/provider and cache scope; here, it applies only within a single instance.
- Non-existent results must be handled per an explicit contract rather than caching `null` by default or retaining errors permanently.

Example of non-blocking continuation:

```java
public CompletableFuture<CategoryView> getView(CategoryKey key) {
    return categories.get(key)
        .thenApply(category -> new CategoryView(
            category.id(),
            category.displayName()
        ));
}
```

Running CPU-heavy work inside `thenApply` can occupy the thread completing the Future; when resource isolation is needed, pick an appropriate executor and composition method.

## 8. When Must Callers Still Wait?

There are at least three valid API contracts for a cache miss, chosen based on business needs:

| Miss Response Style | What Does the Caller Receive? | Best Suited For | What Must Be Controlled |
| --- | --- | --- | --- |
| **Wait for fresh** | Waits for load success or error/timeout | Prices, access permissions, strictly accurate data | Latency, timeouts, source load, single-flight |
| **Stale while revalidate** | Stale value within given bounds; fresh load runs behind | Categories, recommendations, display content tolerating staleness | Data age, refresh failures, never serving expired stale |
| **Prefetch/warm-up** | Chance to hit before request arrives | Known hot keys, predictable load | Preload cost, data freshness, concurrency limits |

### 8.1. Wait for Fresh Data

Even using a Future, the endpoint responds only when loading finishes:

```text
request -> cache miss -> start async load -> await -> response
```

This can improve web-layer throughput by freeing threads during waits, though p95 latency of missed requests still includes source latency. Choose this when stale data is unacceptable.

### 8.2. Serve Stale and Refresh Under Control

If the business permits data up to 60 seconds stale, the application can return the stale entry while refreshing concurrently. However, distinguish **expire** from **refresh**:

- Expired entries may no longer exist to be returned. A cold miss normally has no stale value available.
- Refresh mechanisms can serve the old value while a refresh runs, depending on policy/provider; you must know the maximum lifetime of that stale value.
- If the source fails, keeping stale entries indefinitely violates freshness contracts.

In Caffeine, `refreshAfterWrite` enables refreshing after a configured interval upon access; this does not ensure entries refresh precisely on schedule without traffic, nor does it replace strict maximum-staleness bounds. When combining expiry and refresh, verify actual provider behavior.

### 8.3. Prefetch

Systems can preload caches for high-read tenants/locales after deployment or upon update events. You need a sensible key list and load-rate limits so prefetching does not turn into an expensive DB query storm.

**Remember:** asynchronous loading is merely an **execution mechanism**. Deciding whether to return fresh data, stale data, placeholders, or errors is a **business contract**.

## 9. Timeouts, Errors, and Cancellation

With synchronous loading, errors typically unwind down the call stack. With asynchronous loading, errors surface when the Future completes, possibly even after the HTTP request has timed out.

Explicitly define:

1. **Request deadline:** how long will the caller wait at most for a result?
2. **Load task deadline:** does the source DB/API have its own timeout?
3. **Timeout handling:** return an error, use a bounded fallback, or keep loading for other callers?
4. **Retryable errors:** distinguish transient timeouts from business outcomes like "not found" or "unauthorized".
5. **What happens after cancellation:** a caller canceling its Future does not necessarily stop an in-flight DB query or cancel other requests sharing that Future.

Service-layer handling example:

```java
public CompletableFuture<CategoryDto> getChecked(CategoryKey key) {
    return categories.get(key)
        .thenApply(category -> {
            if (category == null) {
                throw new IllegalStateException("Category unavailable");
            }
            return category;
        });
}
```

This snippet only checks data post-load and **sets no deadline yet**. Production systems need client/database timeouts, a deadline at the request boundary, and clear error mapping. Do not carelessly call `orTimeout(...)` directly on a shared Future: mutating a shared Future affects other callers. Create a dependent Future per request and apply the timeout at the caller's wait layer.

Never cache transient errors indefinitely. If **negative caching** (e.g., "product not found") is needed, define the cached result type, short/measured TTL, and invalidation on record creation. Never cache authorization denials as shared user results unless keys are fully partitioned.

## 10. Cache Stampede: Async Does Not Automatically Eliminate Duplicate Load

Suppose a hot key receives 1,000 requests in one second just after the cache expires. If every request launches a DB task:

- Request threads may spend less time blocked.
- Yet the data source can still be hit by **1,000 duplicate queries** at once.
- Executor queues grow; timeouts rise, and the cache may populate late after the value has already changed.

Concurrent misses on the same key must be coalesced into a **single-flight** task:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Async cache
    participant DB as Data source
    A->>C: get(key)
    C->>DB: load(key) once
    B->>C: get(key)
    C-->>B: same in-flight Future
    DB-->>C: result
    C-->>A: Future completes
    C-->>B: Future completes
```

Suitable cache loaders can coordinate calls for the same key **within one instance**. Across multiple replicas sharing Redis, each replica can still miss and query the DB; evaluate distributed single-flight, bounded locks with proper fencing/version handling, rate limits, throttled refresh, or pre-calculated source capacity.

A simple distributed lock does not guarantee correctness on its own: a worker can outlive its lock lease and still write; preventing stale overwrites requires versions/checks and testing completion orders.

### Concurrency Limits Are as Important as Single-Flight

Single-flight prevents duplicates for the **same key**, not 10,000 distinct keys missing together. Therefore you need:

- Bounded executors and queues.
- Limits on active loads, optionally by tenant, dataset group, or downstream dependency.
- Deadlines/timeouts at the DB/API layer.
- Controlled rejection or load-shedding strategies when saturated.
- Monitoring for pending loads, queue wait times, and timeout rates.

In particular, never let cache misses queue indefinitely waiting on futures, exhausting memory and connections.

## 11. Invalidation and Races Across Loads

A common scenario:

1. Request A misses and begins loading version `v1`.
2. Request B updates the source to `v2` and invalidates the cache.
3. A finishes late and writes `v1` into the cache.
4. Request C receives stale data even though B committed successfully.

This can happen with **both sync and async**, though asynchrony makes in-flight work and completion ordering harder to control.

```mermaid
sequenceDiagram
    participant A as Request A
    participant Cache as Cache
    participant DB as DB
    participant B as Writer B
    A->>Cache: miss key K
    Cache->>DB: read v1
    B->>DB: commit v2
    B->>Cache: invalidate K
    DB-->>Cache: v1 result finishes late
    Note over Cache: If written blindly, v1 re-enters cache
```

Mitigations depend on freshness requirements:

- **Version keys:** cache by `entityId + revision` or `rulesVersion`; after updates, new requests must read the current revision.
- **Check version before publishing:** write to cache only if the loaded copy matches the current data generation.
- **Invalidate after transaction commit:** change events must fire at the right time and reliability level.
- **Test races:** deliberately test loads completing before/after updates, dropped events, multiple instances, retries, and timeouts.

Do not assume a single `invalidate(key)` automatically prevents every running Future from writing back stale values. Depending on the provider, this behavior differs and must be verified against the API used.

## 12. Spring Cache and Redis: Clarify Which Layer Is Asynchronous

In Spring, `@Cacheable` describes method-level caching. How lookup/loading executes depends on return types, Spring version, and cache provider. A synchronous method returning a DTO usually causes the caller thread to wait on a cache miss.

```java
@Cacheable(cacheNames = "product-details", key = "#productId")
public ProductDto getProduct(String productId) {
    return repository.findById(productId);
}
```

The snippet above is minimal; if data differs by tenant or locale, keys must include those fields. Invalidation rules and permission checks still need explicit design.

### Does a Method Returning CompletableFuture Mean Async Cache?

Not by default. Check at least three things:

1. Does your framework version support caching the result of asynchronous return types?
2. Do the `CacheManager` and cache provider support the required asynchronous retrieval operations?
3. Is the underlying loader truly non-blocking, or is it running blocking calls in a thread pool?

Recent Spring Cache versions support asynchronous return types subject to provider constraints and conditions; when choosing this approach, verify documentation and behavior for your **exact version**. Do not assume combining `@Async` and `@Cacheable` automatically yields single-flight, non-blocking execution, or accurate invalidation. Proxy/aspect ordering and executor configuration can alter behavior.

### Redis and Async I/O

Redis is a network-shared cache. An async Redis client can return a future/reactive publisher without holding a thread while waiting on network responses. However:

- **Reading Redis asynchronously** is only how the cache lookup is performed.
- If Redis misses and the service makes a blocking database call on the request thread, **loading is still synchronous**.
- If the service loads using a worker pool or an async driver, **loading is asynchronous** by design.
- Multiple instances sharing Redis do not automatically share an application-layer in-flight loading Future.

Choosing by requirements:

| Need | Caffeine | Redis / Spring |
| --- | --- | --- |
| Very fast intra-JVM lookup | `Cache`/`LoadingCache` | Not the primary goal of remote Redis |
| Load returning Future in one instance | `AsyncLoadingCache` | Needs wiring with suitable service/provider |
| Shared cache across replicas | Each replica keeps a separate cache with Caffeine alone | Redis enables sharing, at network cost |
| Integration with business logic | Direct Caffeine API or adapter | `@Cacheable` and `CacheManager` depending on provider capabilities |
| Cross-replica duplicate-load prevention | Not provided out of the box | Redis does not provide this with plain GET/SET; needs extra design |

Select tools after defining fresh/stale serving requirements, concurrency, topology, and observability.

## 13. Comparing Numbers: Reducing Thread Blocking Differs from Reducing Latency

Suppose a dataset has:

- Hit rate `h = 90%`.
- Cache hit takes 2 ms.
- Cache miss reads source in 200 ms; ignore minor overhead for simplicity.

Approximate mean response time if requests **always wait for fresh data**:

\[
E[T] \approx 0.9 \times 2 + 0.1 \times 200 = 21.8\ \text{ms}
\]

With async loading where callers still await misses, mean response time remains near 21.8 ms, plus scheduling and queuing overhead. The potential gain comes from freeing request threads during the wait, increasing capacity to accept other requests within system limits.

If using **serve stale then refresh**, response times when stale values are available can stay near cache-hit times, though stale results are valid only within business limits. Cold misses lack stale entries, so they usually still wait or return an explicitly specified alternative response.

When evaluating, distinguish:

| Metric | What Does It Reflect? |
| --- | --- |
| Cache hit rate | Degree of entry reuse |
| End-to-end p50/p95/p99 | User wait time for responses |
| Loader latency | DB/API/computation time to build data |
| Queue wait | Time tasks wait for an executor slot |
| In-flight loads | Loading tasks actively running or waiting |
| Requests / source | Actual DB/upstream call count |
| Thread utilization | Threads held/waiting and CPU utilization |
| Stale-served count/age | How often stale data is returned and how old it is |
| Load errors/timeouts | Reliability on misses/refreshes |
| Memory/eviction | Cache footprint and cost |

Never deduce p95 from mean formulas. Load-test with hot-key sets, cold starts, sudden traffic spikes, simultaneous expirations, slow sources, and partial failures.

## 14. Process for Selecting an Endpoint Architecture

Take an endpoint displaying product recommendations. Output from a recommendation service may take 150–500 ms; different users can receive different results.

1. **Define exact keys:** by tenant, user segment, or user ID if truly personalized; include locale, model version, and meaningful inputs.
2. **Measure reuse:** if each user reads once, async loading will not increase hit rate. Consider caching shared segments or precomputing popular groups.
3. **Document freshness contract:** can recommendations be 2 minutes stale, or must they change immediately after a transaction?
4. **Choose hit/miss behavior:** return hits immediately; on miss wait on Future, return a safe fallback, or stage UI responses.
5. **Choose where loads execute:** if upstream has an async HTTP client, avoid blocking threads; for blocking JDBC, use a bounded executor matching the DB pool.
6. **Design concurrency:** share in-flight loads per key, cap total distinct-key loads, and avoid flooding upstream on misses.
7. **Ensure updates propagate:** when `modelVersion` or source data changes, new keys/invalidation must prevent stale results from matching wrong versions.
8. **Measure and compare:** user latency, throughput, threads, queues, source load, errors, stale volume, and memory under identical load patterns.

Decisions can differ per section of a single response: stable metadata read synchronously from Caffeine; computed recommendations loaded asynchronously; payment/inventory decisions verified at the authoritative source.

## 15. Common Implementation Mistakes

- **Confusing async with faster:** missed requests still wait on the source when fresh data is needed.
- **Creating a Future then calling `join()` immediately:** still blocks threads while adding async management overhead.
- **Sending all JDBC calls into an unbounded pool:** stops blocking request threads yet creates backlogs and overloads the DB.
- **Failing to coalesce same-key misses:** hundreds of identical tasks query the source simultaneously.
- **Assuming Redis shares Futures across JVMs:** distributed caches share stored entries, not all in-progress computations.
- **Serving stale without bounds:** when the source fails, stale values can outlive business limits.
- **Ignoring Future errors:** failing callbacks, timeouts, or cancellations can turn into hanging requests or logless failures.
- **Invalidating at the wrong time:** stale Futures finish late and put old data back into the cache.
- **Under-keyed cached results:** omitting tenant/locale/permission/modelVersion returns wrong-context responses.
- **Tracking only hit rate:** misses queue wait, p99 latency, DB pressure, and volume of stale data served.

## 16. Practice Exercise and Reference Answers

A service has three data flows:

| Flow | Characteristics | Business Contract |
| --- | --- | --- |
| **A. Country codes** | 80,000 reads/day, 200 keys, source takes 15 ms | Stale up to 24 hours acceptable |
| **B. Recommendation estimates** | 40,000 reads/day, 2,000 keys, upstream takes 300 ms | Stale up to 30 seconds acceptable; if absent, must return clear error or approved fallback |
| **C. Payment limit check** | 20,000 reads/day, data changes frequently | Every payment decision must rely on current authoritative state |

**Questions:**

1. For A, why might synchronous lookup and loading with Caffeine be enough? When is refresh needed?
2. For B, what does async loading do for request threads? If callers must wait for fresh data, what still governs latency?
3. How do you prevent B from sending hundreds of upstream requests for the same key when the cache is cold?
4. For C, should stale-while-revalidate be used to authorize payments? Why?
5. Select at least six metrics to evaluate effectiveness and correctness when testing B.

**Reference Answers:**

- **A:** few keys, repeated reads, fairly fast source; `LoadingCache` with proper TTL/invalidation is simple and effective. Refreshing is needed only if cold misses/source latency become noticeable or business requires scheduled refreshes.
- **B:** `AsyncLoadingCache` or async upstream integration frees waiting threads and supports task composition; time to obtain fresh data still pays upstream latency. Must use in-flight deduplication, bounded concurrency, and timeouts. Serve stale only within 30 seconds if business-approved.
- **C:** caches can serve non-decisional display info, yet stale copies must never replace authoritative limit verification during payment decisions.
- **Metrics for B:** hits/misses, upstream call counts, load latency, queue wait, in-flight loads, p95/p99 request latency, timeouts/errors, stale response count and age, memory/eviction. Test both when upstream slows/fails and when `modelVersion` changes.

### Flow Design Exercise

Diagram the flow for `GET /recommendations` when a second request arrives for the same key while the first request is loading. Specify:

- Which Future the second request shares.
- Who decides each request's deadline and handles timeouts.
- How the system handles an old model version result finishing late.
- When the cache is allowed to return stale data and the maximum allowed age.

A sound design must answer **when data is available**, **source load bounds**, and **correctness of served values**.

## Conclusion

**Synchronous lookup** describes how a call requests and receives a result on the execution thread; **asynchronous loading** describes how work producing data on a miss is executed or awaited. They can be combined within the same system. Asynchrony helps organize resources and coordinate work, yet it does not make fresh data appear faster by itself, does not automatically fix cache stampedes, and does not replace TTL, invalidation, or freshness contracts.

When designing with Caffeine, Redis, and Spring Cache, decide hit/miss behavior first, then design cache keys, loader type, wait/stale policies, concurrency limits, error handling, and operational metrics. That is how you lower latency and source load while keeping correctness, freshness, and capacity under control.

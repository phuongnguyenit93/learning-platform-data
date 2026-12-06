# Testing Cache Hit, Cache Miss, and Load Failure Paths

> **Chapter:** Testing  
> **Module:** DATA_CACHING

An endpoint `GET /products/42` returns data from **Caffeine** in 2 ms on a cache hit, reads **Redis** in 5 ms on an L1 miss, and calls the database in 80 ms when both tiers miss. If the repository fails, the endpoint may return 503, serve an allowed stale copy, or report `NOT_FOUND` when the database **genuinely confirms** that the product does not exist. These three distinct cases are easily conflated into a single `null` branch: code "has caching" yet fails to prove it saved queries, caches system errors as 404s, or pushes old data into Redis after a failed load.

The lesson **"Testing Cache Hit, Cache Miss, and Load Failure Paths"** belongs to the **Testing** chapter of the **DATA_CACHING** module. The module aims to reduce latency and data source load while keeping **correctness, freshness, and capacity** under control; covering cache keys, TTL, eviction, invalidation, cache stampede prevention, and distributed caching; practicing with **Caffeine, Redis, and Spring Cache** and then measuring effectiveness. Therefore, a test does not merely ask "does the API return HTTP 200?"—it must also prove **which data path executed, whether the source was called unexpectedly, which version was returned, and what happened to the cache after an error**.

The Java snippets use JUnit 5, Mockito, Spring Cache, Caffeine, and Redis in an illustrative style. They define the contract and test structure; some project helpers/DTOs need to be implemented, and specific APIs must be verified against the library versions in use. The lesson focuses on testing **HIT / MISS / LOAD FAILURE** behavior; TTL, distributed invalidation, security, and capacity are included only when they directly affect these three paths.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish cache **hit**, **miss**, **loader success**, **loader returning domain absent/empty**, and **loader throwing an exception/timeout**.
2. Write tests with the **right oracle**: response/value, source invocation count, cache mutations, version, errors, and side effects.
3. Build unit tests with JUnit/Mockito for cache-aside and integration tests through the Spring proxy.
4. Use a **controllable Ticker/Clock** to test TTL without relying on `Thread.sleep`.
5. Perform negative testing: do not cache when the loader fails; do not return 404 due to a Redis/DB error; do not equate null with an empty list.
6. Test Redis connection errors, serializer errors, cache write failures, and deadline-bounded fallbacks.
7. Organize deterministic concurrency tests for multiple callers on the same key and across different keys.
8. Understand the scope of Caffeine/Spring Cache single-flight compared to two JVMs and shared Redis.
9. Test read-your-writes, version barriers, stale repopulation, cold caches, and hit/miss metrics.
10. Build a test matrix, fault-injection harness, acceptance criteria, and checklist to safely take caching to production.

## 2. The Three-Read-Path Contract

The basic read path:

~~~mermaid
flowchart TD
    A[Read request with key K] --> B{Cache lookup}
    B -->|Valid HIT| C[Return cached value]
    B -->|MISS| D[Call authoritative loader]
    B -->|ERROR| E[Apply cache failure policy]
    D -->|Found| F[Validate and cache value]
    D -->|Domain ABSENT| G[Return not-found; optional negative cache]
    D -->|Exception or timeout| H[Propagate error or approved fallback]
    E -->|Source allowed| D
    E -->|No safe fallback| I[Fail closed / explicit error]
    F --> J[Return loaded value]
~~~

**HIT** means an entry **permitted for use** according to key, version, TTL, and permissions was retrieved; merely "having bytes in Redis" does not guarantee a valid HIT. **MISS** means there is no usable entry under the contract. **LOAD FAILURE** means the loader failed to obtain an authoritative result. Branches may produce the same HTTP status in some APIs, yet require separate telemetry and tests.

### Minimum Test Oracle

| Branch | Result | Source loader | Cache write | What must not happen |
| --- | --- | --- | --- | --- |
| Valid HIT | Cached value | **0 times** for that request | Usually not needed | Unnecessary DB calls, returning wrong tenant/version |
| MISS + source FOUND | Value from source | **1 time** in sequential flow | May PUT per policy | Skipping validation and caching wrong object |
| MISS + source ABSENT | Substantiated 404/`ABSENT` | **1 time** | Only if negative-cache policy | Treating Redis miss as business absent |
| MISS + source EMPTY | Valid empty collection | **1 time** | May store empty result | Equating empty with failure |
| MISS + source ERROR | Exception/5xx/valid fallback | **1 time or allowed retry count** | **Do not PUT as success** | Storing fake null/404 as real data |
| Cache GET error | Per fallback policy | Depends on budget | May try PUT on recovery | Treating network error as cached ABSENT |
| Source success + Cache PUT error | May return source value | Per miss | PUT error is measured | Turning source success into domain NOT_FOUND |

The loader counts in the table apply to **sequential requests without automatic retries**. In flows with retries, batching, or concurrency, the expected invocation count must be defined explicitly—never assume one request always equals exactly one DB query.

## 3. Distinguish Five States Rather Than Only Null

An adapter can define:

~~~java
sealed interface CacheLookup<T> {
    record Hit<T>(T value, long sourceVersion)
        implements CacheLookup<T> {}
    record Miss<T>() implements CacheLookup<T> {}
    record Failure<T>(String category)
        implements CacheLookup<T> {}
}

sealed interface SourceOutcome<T> {
    record Found<T>(T value, long sourceVersion)
        implements SourceOutcome<T> {}
    record Absent<T>(long sourceVersion)
        implements SourceOutcome<T> {}
    record Failed<T>(String category)
        implements SourceOutcome<T> {}
}
~~~

This is an illustrative model; Java sealed interfaces are not mandatory. What must be verified:

- `CacheLookup.Miss`: Redis/Caffeine does not yet have a usable entry.
- `SourceOutcome.Absent`: **the source completed successfully** and confirmed no record exists.
- `Found(emptyList)`: the query succeeded with an empty result, neither absent nor failed.
- `CacheLookup.Failure`: backend timeout, connection loss, deserialization error, etc.
- `SourceOutcome.Failed`: source timeout, unavailable, DB exception, or version requirement not met.

If a repository returns `Optional.empty()` for both "does not exist" and "query timeout", tests cannot distinguish them; **fix the repository contract first**.

## 4. Running Fixture

Assume a tenant-scoped product:

~~~java
record ProductKey(String tenantId, long productId) {}

record ProductDto(
    long id,
    String sku,
    BigDecimal price
) {}

record VersionedProduct(
    ProductDto value,
    long sourceVersion
) {}
~~~

Fixtures used in tests:

~~~text
K_A = ProductKey("tenant-a", 42)
K_B = ProductKey("tenant-b", 42)
P18 = VersionedProduct(ProductDto(42, "KEY-42", 99000), version=18)
P19 = VersionedProduct(ProductDto(42, "KEY-42", 109000), version=19)
~~~

A standard test:

~~~text
Given: L1/L2 cache state + repository behavior.
When: read(K_A, minVersion=18).
Then: returned value, exact source calls, cache mutations,
      sourceVersion, failure classification match policy.
~~~

### Fixtures Must Be Isolated Between Tests

Do not let a HIT test depend on a preceding MISS test. Use a fresh cache instance/namespace per test, delete test-run data, and reset mocks and artificial clocks. For Redis integration, avoid `FLUSHALL` on a shared instance; prefer Testcontainers or a dedicated test namespace with controlled cleanup.

## 5. Cache Testing Pyramid

| Tier | Goal | Suggested tools | What it cannot prove |
| --- | --- | --- | --- |
| **Unit** | HIT/MISS, calls, negative/failure handling | JUnit 5, Mockito, fake cache | Network, Redis serializer, Spring proxy |
| **Provider contract** | Caffeine TTL/eviction/loading; Redis TTL/serialization | Caffeine Ticker, Redis container | Full application path |
| **Spring integration** | `@Cacheable`, key SpEL, CacheManager/advice | `@SpringBootTest`, managed beans | Cross-JVM L1 if single JVM |
| **Component/system** | L1/L2/source, network faults, concurrency | Two app processes, Redis + test DB | All production timings |
| **Load/chaos** | DB protection, stampede, cold-cache p95/p99 | Workload replay, fault injection | Correctness if measuring throughput only |

Mockito and HTTP 200 alone **do not prove** that the Spring proxy, Redis TTL, serializer, or Caffeine concurrency work properly.

## 6. Test Oracle Before Implementation

A good test separates **external** outcomes (the value the user sees) from **internal** ones (side effects/source load).

~~~text
Test: hitReturnsCachedValueWithoutRepositoryCall
Given: Cache K_A = P18. Repository configured to fail if invoked.
When: Read K_A.
Then: returned value P18/version18.
      expensive repository loader called 0 times.
      cache entry remains valid.
~~~

If a test only asserts that the response equals P18 while the repository is still called every time, the cache fails its load-reduction goal. If it only asserts that the repository was not called while the value is tenant B's P18, the test **passes performance while failing correctness**.

Mockito's `verifyNoInteractions(repository)` works for HIT when the repository genuinely has no other reason to be called. However, authorization or `sourceVersion` checks might still need to query the source to protect freshness/permissions. Define **which type of source call must be zero** rather than lumping all DB calls together.

## 7. Java Baseline: Cache-Aside Testable with a Real Cache

Caffeine is a local JVM cache, well-suited to being used directly in unit tests:

~~~java
interface ProductRepository {
    VersionedProduct findRequired(ProductKey key);
}

final class ProductCacheAside {
    private final Cache<ProductKey, VersionedProduct> cache;
    private final ProductRepository repository;

    ProductCacheAside(
            Cache<ProductKey, VersionedProduct> cache,
            ProductRepository repository) {
        this.cache = cache;
        this.repository = repository;
    }

    VersionedProduct read(ProductKey key) {
        VersionedProduct hit = cache.getIfPresent(key);
        if (hit != null) return hit;
        VersionedProduct loaded = repository.findRequired(key);
        cache.put(key, loaded);
        return loaded;
    }
}
~~~

This is a baseline **supporting found values only**: it lacks `minVersion`, a negative-cache policy, coalescing, and a source bulkhead. Do not copy it directly into systems with consistency or authorization requirements without adding guardrails. The first tests focus on HIT/MISS/FAILURE of a single loader.

## 8. HIT: Value Must Be Right and Loader Must Not Be Called

~~~java
@Test
void hit_returnsCachedValue_withoutSourceLoad() {
    ProductRepository repo = mock(ProductRepository.class);
    Cache<ProductKey, VersionedProduct> cache =
        Caffeine.newBuilder().maximumSize(100).build();
    ProductKey key = new ProductKey("tenant-a", 42);
    VersionedProduct expected = new VersionedProduct(
        new ProductDto(42, "KEY-42", new BigDecimal("99000")), 18L);
    cache.put(key, expected);

    ProductCacheAside reader = new ProductCacheAside(cache, repo);
    VersionedProduct result = reader.read(key);

    assertEquals(expected, result);
    verifyNoInteractions(repo);
    assertSame(expected, cache.getIfPresent(key));
}
~~~

`assertSame` here verifies that the local cache returns the **same object reference**, which is not a requirement for Redis: Redis deserialization can create a new object. In cache correctness, comparing **content, version, and scope** matters more than identity.

### Does Hitting Twice Mean One Loader Call?

Only if the cache was cold beforehand:

~~~text
First call: MISS -> loader once -> PUT.
Second call: HIT -> loader zero additional times.
Total loader invocations: 1.
~~~

A test starting from an already warm cache must verify **zero** source calls, not one. Do not confuse total calls across the test with the calls triggered by the request under inspection.

## 9. MISS: Load From Source Then Subsequent Read Must HIT

~~~java
@Test
void miss_loadsExactlyOnce_andPopulatesCache() {
    ProductRepository repo = mock(ProductRepository.class);
    Cache<ProductKey, VersionedProduct> cache =
        Caffeine.newBuilder().maximumSize(100).build();
    ProductKey key = new ProductKey("tenant-a", 42);
    VersionedProduct expected = new VersionedProduct(
        new ProductDto(42, "KEY-42", new BigDecimal("99000")), 18L);
    when(repo.findRequired(key)).thenReturn(expected);

    ProductCacheAside reader = new ProductCacheAside(cache, repo);
    assertEquals(expected, reader.read(key));  // MISS
    assertEquals(expected, reader.read(key));  // HIT

    verify(repo, times(1)).findRequired(key);
    assertEquals(expected, cache.getIfPresent(key));
}
~~~

The test verifies both the **loader call count** and the **PUT effect**. If `cache.put` is removed, results still match, but the repository is called twice and the test fails. If the loader wrongly returns tenant B's data, assertions on key/tenant/scope must catch it.

### One MISS Does Not Mean Only One DB Query

`findRequired` might execute a multi-table JOIN or call another API. When the goal is reducing source load, instrument the number of **actual SQL statements/HTTP calls/CPU time** in integration/load tests; Mockito only confirms method invocation, not internal query fan-out.

## 10. Loader Failure: Do Not Cache Errors as Successful Results

~~~java
@Test
void failedLoad_doesNotPopulateCache_andLaterRequestCanRetry() {
    ProductRepository repo = mock(ProductRepository.class);
    Cache<ProductKey, VersionedProduct> cache =
        Caffeine.newBuilder().maximumSize(100).build();
    ProductKey key = new ProductKey("tenant-a", 42);
    VersionedProduct recovered = new VersionedProduct(
        new ProductDto(42, "KEY-42", new BigDecimal("99000")), 18L);

    when(repo.findRequired(key))
        .thenThrow(new IllegalStateException("source unavailable"))
        .thenReturn(recovered);

    ProductCacheAside reader = new ProductCacheAside(cache, repo);
    assertThrows(IllegalStateException.class, () -> reader.read(key));
    assertNull(cache.getIfPresent(key));

    assertEquals(recovered, reader.read(key));
    verify(repo, times(2)).findRequired(key);
    assertEquals(recovered, cache.getIfPresent(key));
}
~~~

For an API, the exception can map to 503/500 per contract; what matters is **not turning a loader failure into a fake `ABSENT`/404**. If the system intentionally caches a failure very briefly to shed load, it must use a separate **failure circuit state** with a deadline and alert, not label it as domain not-found.

### Do Not Accidentally Cache Partial Results

If a loader builds a list of 100 items and fails at item 70, do not cache the 70-item list as a full success unless the API has a **partial-result contract** (completeness marker, source version, pagination semantics). Test output, cache entry, and completeness flag.

## 11. When the Loader Returns Null: Define the Meaning of Null

A standard Caffeine synchronous cache **does not store null values** as usable entries. With `Cache.get(key, mappingFunction)`, if the mapping function returns null, do not assume null became a negative-cache hit. A `null` value can appear when:

- The repository did not find a record and a legacy API represents absent as null.
- An exception was swallowed and a mapper returned null.
- Business data has nullable fields, though the overall result object is not necessarily null.
- A Redis wrapper returns null to represent a lookup miss.

It is recommended to use a tagged result `FOUND`/`ABSENT`/`FAILED`. For example, a Caffeine cache can store `Optional<ProductDto>`, where `Optional.empty()` represents an `ABSENT` **confirmed by the source**:

~~~java
Cache<ProductKey, Optional<ProductDto>> negativeAware =
    Caffeine.newBuilder()
        .maximumSize(1_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .build();
~~~

When using `Optional.empty()`, test to ensure source errors **throw an exception** rather than being mapped to `Optional.empty()`. For domains requiring metadata, use a record/tag containing `sourceVersion`, `validatedAt`, and `reason` instead of `Optional`. Negative TTL can differ from positive TTL; the single configuration above only illustrates the architecture and does not yet set distinct TTLs per value type.

## 12. Negative Cache: Source ABSENT Is a Valid Result

~~~text
First request K:
  Caffeine MISS -> repository confirms ABSENT at generation 18.
  Cache tagged ABSENT for up to 10 seconds.
Second request K:
  Cache HIT ABSENT -> 404, repository not called.
Source INSERT K with generation 19:
  Invalidate/bump generation; next read not stale ABSENT.
~~~

### Negative Test Matrix

| Input/test | Expected result | Source calls |
| --- | --- | --- |
| Cold K, DB confirms absent | Substantiated 404, optional negative PUT | 1 |
| Repeat K before negative TTL | 404 cache HIT | 0 additional |
| DB timeout on cold K | Error/fallback, **do not cache ABSENT** | Per retry budget |
| INSERT K after cached ABSENT | Found after invalidate/version check | Source re-read |
| Tenant B has K, tenant A does not | Do not mix negative and positive | Per exact scope |
| Negative TTL expired | Source reloads, may be Found | 1 for new miss |

Do not test negative caching with a single `cache.getIfPresent` returning null: null can simply be a MISS. Use a wrapper/tag and domain-level assertions.

## 13. EMPTY_LIST Is Neither ABSENT Nor Error

Suppose `GET /products?category=unknown` returns `[]` because the query succeeded with no matching products:

~~~text
Cache MISS -> DB query returns empty list -> 200 [].
Cache the empty list if query policy allows.
Next request -> cache HIT empty list, no DB query.
~~~

If the DB query times out, `[]` is **not a valid result to cache** because an empty query was never verified. Tests must distinguish:

- `200 []` from a successful query.
- `404` from looking up a resource and confirming it does not exist.
- `503` from a source error/timeout.
- `MISS` in Caffeine/Redis because no usable result exists yet.

### Membership Invalidation

A query returning empty can change after an `INSERT`; invalidating only by record IDs previously in the result will not know about the new object. Empty-result caching needs tests for **query generation/group invalidation**, not just TTL.

## 14. Test TTL Without Sleeping Using a Controllable Ticker

Do not write:

~~~java
Thread.sleep(1_100);
assertNull(cache.getIfPresent(key));
~~~

Such tests are slow and flaky under CI overload, scheduler delays, or time-unit rounding. With Caffeine, inject a `Ticker` using nanoseconds:

~~~java
@Test
void expiresAfterWrite_withoutSleeping() {
    AtomicLong nanos = new AtomicLong(0);
    Cache<String, String> cache = Caffeine.newBuilder()
        .ticker(nanos::get)
        .expireAfterWrite(Duration.ofSeconds(10))
        .build();

    cache.put("K", "value");
    assertEquals("value", cache.getIfPresent("K"));

    nanos.addAndGet(TimeUnit.SECONDS.toNanos(9));
    assertEquals("value", cache.getIfPresent("K"));

    nanos.addAndGet(TimeUnit.SECONDS.toNanos(2));
    assertNull(cache.getIfPresent("K"));
}
~~~

This tests TTL **by get visibility**. Caffeine maintenance/cleanup can happen lazily; an expired entry must not be returned by `getIfPresent`, though it is not necessarily removed physically from the internal map at that exact nanosecond. Do not use `estimatedSize()` as an absolute oracle for immediate physical eviction.

### Expire-After-Access Differs From Expire-After-Write

~~~text
expireAfterWrite(10 s):
  Repeated reads do not extend write-based deadline.

expireAfterAccess(10 s):
  Successful access can extend idle expiration deadline.
~~~

For an `expireAfterAccess` test, advance the ticker to 9 s, HIT, then to 18 s from the start: the entry can still be alive if the access reset the idle period. Test the final boundary from the **most recent access**, not from the PUT time.

## 15. TTL Does Not Guarantee a Cache Entry Survives Until Expiry

A cache entry can be evicted due to capacity **before its TTL**:

~~~java
Cache<String, String> cache = Caffeine.newBuilder()
    .maximumSize(1)
    .expireAfterWrite(Duration.ofHours(1))
    .build();

cache.put("A", "first");
cache.put("B", "second");
cache.cleanUp();
~~~

With `maximumSize(1)`, after maintenance the cache cannot keep both A and B in steady state, but the eviction/admission policy decides which entry stays—**do not assert that A must vanish and B must remain** if the selection algorithm does not guarantee that. Test the bound invariant and that an evicted entry reloads properly, rather than overfitting the implementation.

### Distinguish Expire, Evict, and Explicit Invalidate

- Expire: TTL/TTI reached limit; lookup must MISS per contract.
- Evict: capacity/admission dropped the entry before TTL.
- Invalidate: code/event proactively removed or changed version.
- Cache read error: backend unreachable/deserialization failed; **not equivalent to the three MISS types above**.

When a test simulates a source failure at the exact moment a key expires, verify the error is handled properly; do not silently return the expired value as a HIT unless the contract permits stale serving.

## 16. Use Clock for Domain Deadlines; Do Not Confuse It With Ticker

`Ticker` in Caffeine measures monotonic elapsed time for internal expiry; `Clock` in the application provides UTC/business timestamps:

~~~java
record CacheEnvelope<T>(
    T value,
    long sourceVersion,
    Instant validatedAt,
    Instant hardDeadline
) {}
~~~

With a fake `Clock.fixed(...)` or mutable `Clock` in unit tests, you can check:

~~~text
Given: envelope.validatedAt = 10:00 UTC
       envelope.hardDeadline = 10:05 UTC
When:  at 10:04 UTC, sourceVersion >= minVersion
Then:  cache HIT allowed

When:  at 10:06 UTC
Then:  entry rejected as stale, source reload or error
~~~

Test that `validatedAt/hardDeadline` are not reset when promoting a value from Redis L2 to Caffeine L1; otherwise, a 4-minute-old copy could be "rejuvenated" for another 5 minutes in the new tier.

### Determinism Note

Do not call `Instant.now()` directly in time-sensitive assertions; inject a clock. With real Redis TTL integration, bounded polling with a timeout can be used instead of a fake clock because Redis server time belongs to another process.

## 17. Testing Stale Values: Existing in Cache Does Not Mean a Valid HIT

An entry may still have bytes yet carry a `sourceVersion` lower than required by the request:

~~~text
Redis entry for K: P18, sourceVersion=18, not expired.
Read request: minVersion=19.
Expected: reject cached P18, load current snapshot or return
          bounded error, never respond P18 as valid HIT.
~~~

The test needs two assertions: **do not return the lower-version value** and **the source path is invoked or an error is reported per contract**. If `getIfPresent` returns the value immediately without checking `minVersion`, a long Caffeine TTL cannot save correctness.

### When the Source Replica Is Also Lagging

~~~text
DB primary committed P19.
DB replica still returns P18.
Cache P18 rejected because minVersion=19.
Loader uses lagging replica and returns P18.
~~~

The system still fails RYW. Tests must inject source replica lag and require the loader to route to primary, wait for a bounded watermark, or report `SourceNotFresh`; never PUT P18 back under the current revision/key.

## 18. Testing Cache GET Failure Differently From Cache MISS

A Redis GET can:

- Return null/MISS according to the defined protocol/serializer.
- Throw a Redis connection error or timeout.
- Read bytes whose deserialization fails.
- Return a value with wrong schema/version/tenant or checksum.

An adapter should return or throw a **typed failure** rather than flattening all cases into null. Testing a fake adapter:

~~~java
@Test
void redisReadError_isNotBusinessNotFound() {
    RemoteCache remote = mock(RemoteCache.class);
    ProductRepository repo = mock(ProductRepository.class);
    when(remote.get(any())).thenThrow(
        new CacheUnavailableException("redis unavailable"));

    // Example: the system chooses to fail closed when source budget is exhausted.
    ResilientReader reader = fixtureReader(remote, repo, noSourcePermits());
    assertThrows(SourceOverloadedException.class,
        () -> reader.read(new ProductKey("tenant-a", 42)));

    verifyNoInteractions(repo);
}
~~~

`RemoteCache`, `ResilientReader`, and fixture helpers are **hypothetical application APIs**. The test target is the policy: a cache failure does not become `ABSENT`; when no source permits remain, the request does not accidentally query the source. If the API chooses source fallback, another test must prove source load is **bounded**.

## 19. Testing Source Success With Cache PUT Failure

Scenario:

~~~text
Redis GET K -> MISS.
Database load K -> FOUND P18.
Redis SET K -> connection timeout / OOM.
~~~

For a normal data cache, **P18 from the source can still be returned successfully** if policy allows, even when the cache write fails. Test:

~~~text
Then:
  return P18 / 200 if source and authorization valid;
  cachePutFailure counter increments;
  do not convert to 404 or retry Redis SET endlessly;
  next request may MISS again and re-read source,
  bounded by source budget / circuit breaker.
~~~

A system that depends on cache writes for consistency or deduplication has a different contract; do not generalize this rule into "all Redis PUT errors can be ignored". In particular, **cache EVICT/DELETE errors after a DB write** carry stale-data risk and must be handled differently from PUT errors.

## 20. Testing That Source Timeouts Are Not Cached as ABSENT

Dangerous code smell:

~~~java
try {
    return repository.find(key);
} catch (RuntimeException ex) {
    return Optional.empty(); // Wrong if empty means not-found.
}
~~~

If `Optional.empty()` is negatively cached, subsequent requests may receive 404 even though the data truly exists. The test should simulate:

~~~text
1. Source timeout.
2. Cache has no ABSENT/FOUND entry for key.
3. API returns 503 or allowed fallback (not fake 404).
4. Source recovers; next request returns FOUND.
5. Later HIT returns FOUND without extra source load.
~~~

With a circuit breaker that intentionally holds a brief failure state, store failure metadata outside the domain cache and verify exception classification. Do not use `null` for both source timeout and non-existent record.

## 21. Testing Retry Budgets and Deadlines: Failures Must Not Multiply

Suppose Redis timeout is 300 ms, DB timeout is 400 ms, and code retries three times while the HTTP deadline is 500 ms. With independent timeouts, a request can hold a thread too long and exhaust the pool.

### Contract to Test

- Overall deadline at the request boundary.
- Redis lookup timeout must not consume all the budget reserved for source/fallback.
- Retries only for retryable errors, with exponential backoff/jitter and a bounded total attempt count.
- Do not endlessly retry Redis `OOM` or serialization errors like transient network failures.
- A request whose deadline has expired must not later PUT a stale/wrong-generation partial result.
- Cancellation/future completion callbacks release semaphores/connections.

A test using a fake clock/executor or controllable async futures can assert attempt counts and state transitions; for real timeouts in integration tests, use polling/bounded waits and thresholds with buffer to avoid flaky CI.

### Policy Example

~~~text
Request deadline: 500ms
Redis GET budget: 30ms max, no more than 1 retry
Source gate wait: 30ms
Source attempt: bounded by remaining deadline
Retry allowed only if remaining budget sufficient
~~~

These numbers are examples, not a universal SLA. Tests must check an **elapsed upper bound with reasonable tolerance** and attempt counters, not assert an exact 500,000,000 ns wall time on a CI machine.

## 22. Key Correctness Is Part of HIT/MISS Testing

Two resources sharing `productId=42` across different tenants:

~~~text
K_A = tenant-a / 42 -> Product A.
K_B = tenant-b / 42 -> Product B.
~~~

If the key generator uses only `productId`, a test can observe request B hitting cached Product A without calling the source—this is a **wrong hit**, more dangerous than an extra miss.

### Three Assertions

1. `cacheKey(K_A) != cacheKey(K_B)` under domain isolation.
2. After warming `K_A`, reading `K_B` must MISS and call source B, never returning A.
3. After warming both, reading each key returns the right value/scope with no extra source load.

Also test currency, locale, schema, rule/algorithm version, and user permission scope whenever they affect output. Even a SHA-256-hashed cache key whose canonical serializer **drops an important field** is still wrong; test that semantically significant input changes produce distinct keys.

## 23. Spring Cache: Tests Must Go Through the Real Proxy

Example service:

~~~java
@Service
class SpringProductReader {
    private final ProductRepository repository;

    SpringProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "products", key = "#p0")
    public VersionedProduct get(ProductKey key) {
        return repository.findRequired(key);
    }
}
~~~

When `@EnableCaching` is active and the bean is invoked through the Spring proxy, `@Cacheable` can short-circuit the method body on a HIT. However:

~~~java
SpringProductReader reader = new SpringProductReader(mockRepo);
reader.get(key);
reader.get(key);
~~~

This creates a plain object **not wrapped by a proxy**, so the annotation has no effect in proxy mode. Tests must obtain `SpringProductReader` from `ApplicationContext`, using a real `CacheManager` and a source mock/spy inside the context.

### Testing the Contract Through the Spring Context

~~~text
Given:
  Spring @EnableCaching configured with chosen CacheManager.
  Cache "products" clear in isolated test environment.
  Mock repository returns P18 for K_A.
When:
  Call Spring-managed reader.get(K_A) twice.
Then:
  First is MISS, second is HIT.
  Repository invoked exactly once.
  Cache contains P18 under expected serialized key.
~~~

Integration tests should assert both result and source calls. Asserting only `CacheManager.getCache("products") != null` does not prove the interceptor actually works.

## 24. Spring Self-Invocation Misleads HIT Tests

~~~java
@Service
class SelfCallingReader {
    @Cacheable("products")
    public VersionedProduct load(ProductKey key) {
        return repository.findRequired(key);
    }

    public VersionedProduct read(ProductKey key) {
        return this.load(key);
    }
}
~~~

With Spring proxy-based AOP, `this.load` bypasses the caching advice; two calls to `read(key)` can hit the source twice. This cannot be fixed merely with `proxyTargetClass=true`. Tests should:

1. Call the bean method `read(key)` twice and verify loader call count.
2. Call `load(key)` through the external Spring proxy twice as a control.
3. Move `load` to a **separate bean** injected into the facade and re-verify.

### Should You Only Count Source Calls?

If the service has a mandatory per-request authorization check, a repo spy may record other invocations. Verify that the **expensive product loader method** runs once while the authorization gate runs **twice**—never remove the check just to make a test look clean.

## 25. Spring Key SpEL and CacheManager Must Be Verified

With `@Cacheable(cacheNames="products", key="#p0")`, the first method argument is used as the key object. Behavior across ConcurrentMap, Caffeine, and Redis depends on `KeyGenerator`, key serializer, and configuration.

### Pitfalls to Test

- Using `#id` when parameter names are not retained in compiler metadata can prevent SpEL from resolving as intended; `#p0` is positionally explicit.
- Key contains a mutable DTO: `equals/hashCode` changes after cache put.
- Key omits tenant, currency, or algorithm/schema version.
- Key hash/serialization differs between App A and B.
- Multiple `CacheManager` beans exist and the annotation references the wrong name.
- Wrong cache name → fails to create or access the intended cache under test.
- `@Cacheable` placed on a private or self-invoked method → bypasses the proxy under default configuration.

Tests must use **business-meaningful key identity** and verify that GET/PUT/evict operations hit the right cache provider, rather than merely checking HTTP 200.

## 26. Spring `sync=true`: Test Within Provider Boundaries

~~~java
@Cacheable(
    cacheNames = "products",
    key = "#p0",
    sync = true
)
public VersionedProduct get(ProductKey key) {
    return repository.findRequired(key);
}
~~~

`sync=true` asks the provider to synchronize computation for the same key in supporting APIs; how it is implemented and whether it is supported depend on the `Cache` implementation. A Caffeine-backed Spring cache can use per-JVM load-function coalescing; a Redis-backed implementation **does not by default** guarantee only one loader across all JVMs.

### Valid Test

~~~text
Given:
  Cache empty, 10 callers same key, Spring-managed bean.
  Repository loader blocked by a test barrier.
When:
  Start callers concurrently, release loader once.
Then:
  All callers receive expected P18.
  Loader invocation count meets provider's
  documented per-instance contract.
  No stuck waiters; failures propagate consistently.
~~~

Do not conclude cluster-wide exactly-once execution across a Redis Cluster from a 10-thread test in one JVM. Do not combine `sync=true` with incompatible cache settings (e.g., multiple cache names/`unless`) without checking the Spring API version and integration behavior.

## 27. Spring CacheErrorHandler and the Load Failure Path

In some implementations, Spring's `CacheInterceptor` invokes `CacheErrorHandler` when GET/PUT/EVICT/CLEAR encounters a runtime exception.

~~~java
@Configuration
@EnableCaching
class CacheErrors implements CachingConfigurer {
    @Override
    public CacheErrorHandler errorHandler() {
        return new CacheErrorHandler() {
            @Override
            public void handleCacheGetError(
                    RuntimeException e, Cache c, Object k) {
                // GET error: policy may allow target method to run.
            }

            @Override
            public void handleCachePutError(
                    RuntimeException e, Cache c,
                    Object k, Object v) {
                // Record metrics, allow source success if appropriate.
            }

            @Override
            public void handleCacheEvictError(
                    RuntimeException e, Cache c, Object k) {
                throw e; // Do not hide invalidation failure.
            }

            @Override
            public void handleCacheClearError(
                    RuntimeException e, Cache c) {
                throw e;
            }
        };
    }
}
~~~

Test with the real `CacheManager`/provider and a fault-injecting adapter to confirm the exact behavior of the Spring version in use. A **handler that swallows GET errors** can allow the target method to execute, but there must be a separate **source bulkhead/rate budget**; do not open the floodgates to the database during a Redis outage.

### PUT vs EVICT Failure

Source returns P18 successfully while Redis PUT fails: returning P18 and alerting is acceptable if the cache is a best-effort data cache. DB updates to P19 while Redis EVICT fails: cached P18 may continue being served, so **the error must not be swallowed silently** when the consistency contract requires invalidation. A generic "Redis exception ignored" test is insufficient.

## 28. Integration Testing Caffeine vs Redis Cache Managers

With `CaffeineCacheManager`:

- Single-JVM test; `Ticker` can be controlled if the underlying cache is configured with injection.
- A `@Cacheable` HIT can return the same immutable object instance.
- Resetting `ApplicationContext` typically leaves L1 cold.

With `RedisCacheManager`:

- Verify key serializer, value serializer, cache name prefix, and actual entry `TTL`.
- TTL is server-side; tests typically use bounded polling instead of a Caffeine fake ticker.
- The value after a HIT can be a newly deserialized object; assert **equal value/schema/sourceVersion**, not same reference.
- Redis GET/PUT failures and serialization mismatches require fault injection.
- Test namespace collisions across multiple services/tenants and rolling serialization changes.

### L1 + L2 Do Not Automatically Form From Two Managers

`CompositeCacheManager` mainly picks a cache from its list of managers; it **does not automatically create a pipeline** of "Caffeine MISS → Redis HIT → Caffeine promotion" for the same key. If the application has a dual-tier adapter, write integration tests for **that adapter itself**. Never test L1/L2 behavior against a configuration not actually used.

## 29. Cache Annotations Are Not a Security Boundary

Example:

~~~java
@Cacheable(cacheNames = "profiles", key = "#id")
public Profile getProfile(long id) {
    auth.requireCanRead(id);
    return repository.find(id);
}
~~~

On a HIT, the method body can be skipped, causing `auth.requireCanRead(id)` not to run. Test:

~~~text
Given: User A is authorized, populates cache.
When: User B is unauthorized, requests same profile key.
Then: Access denied; no profile bytes returned.
~~~

The design should move authorization into a facade/guard running **before** the cached data method; HIT tests must verify that **the security check executes on every request** and the cache key retains tenant/scope. Never optimize for zero source calls by removing mandatory current-permission checks.

## 30. Redis Integration: Must Verify Real Bytes and Real TTL

Mocking Redis GET/SET does not prove the serializer, key prefix, network, TTL, or Redis Server behavior. An **isolated test Redis instance** can be spun up with Testcontainers:

~~~java
@Testcontainers
@SpringBootTest
class RedisCacheIntegrationTest {
    @Container
    static GenericContainer<?> redis = new GenericContainer<>(
        DockerImageName.parse("redis:7-alpine"))
        .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
            () -> redis.getMappedPort(6379));
    }

    // @Autowired service/cache manager and real assertions below.
}
~~~

This example targets Spring Boot with `spring.data.redis.*` properties and requires Testcontainers/JUnit/Spring imports and dependencies. The `redis:7-alpine` tag only illustrates a test environment; projects should pin and test a version compatible with production. If Docker/containers are unavailable in CI, report that the test did not run rather than claiming a pass.

### Concrete Assertions

~~~text
Given Redis test owned namespace is empty.
When read K_A:
  Cache MISS -> source returns P18 -> Redis stores.
Then:
  Redis entry exists under expected prefix/serializer.
  A second read hits cache, no additional source load.
  Redis PTTL positive and at most configured TTL.
  Decoded payload has correct schema, version, tenant.
~~~

Do not assert TTL down to the exact millisecond because network and command scheduling take time. Use range tolerances and timeouts. `PTTL` returns negative codes for absent/no-expiry; assert an expected positive TTL per policy, and do not mistake `-1` (no expiration) for success.

## 31. Redis Serialization: Equal Result Does Not Require Same Object

Serialization can break caching even on a cache HIT:

- String key and JDK serialization key do not match the same raw Redis key.
- JSON enum/record/`BigDecimal` changes representation across releases.
- A new serializer cannot read an old DTO schema.
- The cached value lacks `sourceVersion` in the serializer.
- Key prefix or method arguments differ between JVM A and B.

### Required Checks

1. App A writes P18 through the real serializer.
2. Read back in App A and verify value equality/version.
3. Read through a bean/instance using the production-like serializer config.
4. If testing rolling upgrades, App B on the new version reads the old entry: accept or reject **according to the compatibility plan**.
5. On schema mismatch, the app records a metric and falls back properly; never return null/`ABSENT` as a business result.

**Do not use Java native object serialization for untrusted data** by default; format selection and deserialization safeguards require review. In tests, use DTOs/serializers matching production rather than substituting `StringRedisTemplate` if the real system uses a JSON codec with its own metadata.

## 32. Redis Key Deleted While HIT in Caffeine

With an L1→L2 pipeline:

~~~text
App A L1 holds P18.
Redis L2 P18 is explicitly deleted.
App A read K -> L1 HIT P18, Redis not queried.
App B L1 cold -> Redis MISS, loads source.
~~~

Do not assume Redis `DEL` causes App A to MISS. Test the exact path the adapter executes:

- Warm L1 A/L2 and verify source call counts.
- Delete the specific Redis test key; never use shared `FLUSHALL`.
- Call App A and verify L1 HIT with Redis GET delta = 0 if the adapter prioritizes L1.
- Call local-cold App B and verify Redis MISS and controlled source load.
- If there is an invalidation/version event contract, verify A stops serving P18 once v19 is required.

A system using `RedisCacheManager` directly will not exhibit this behavior; tests must reflect the **actual topology**, not an imagined behavior.

## 33. Concurrent MISS: Deterministic Tests Instead of Sleep

When multiple threads read a cold key, the baseline snippet in Section 7 using separate `getIfPresent` and `put` **does not coalesce**. Two callers can both miss and query the DB twice.

### Barrier Setup

~~~text
Given cache K empty.
Loader enters and blocks on controllable latch.
Start 16 callers reading K; wait until all started.
Release loader once; gather all Futures with deadline.
Then assert:
  - All successful values are correct and versioned.
  - Source invocation count fits implementation contract.
  - No thread is stuck; in-flight state released.
  - Error handling is deterministic if loader fails.
~~~

`ready`/`start` latches and timeouts are needed so tests do not hang CI. `CountDownLatch.await(timeout)`, `ExecutorService`, and `Future.get(timeout)` are far better than `Thread.sleep(100)` for "creating concurrency".

### Three Expectations by Implementation

| Implementation | Expectation |
| --- | --- |
| Unlocked `getIfPresent` → compute → `put` | Duplicate loads **can happen**; do not assert once |
| Caffeine `cache.get(K, mappingFunction)` | Mapping function has appropriate atomic per-key loading within one instance; test per contract |
| Distributed Redis cache across two JVMs | Not single-loader by default; requires separate coordination for bounded global duplicates |

Do not alter the implementation just to force a "called once" test if the product requirement never promised single-flight; measure duplicate load cost and choose an appropriate design.

## 34. Caffeine `Cache.get`: Testing Coalescing Within Its True Scope

Example of coalesced loading **within a single Caffeine cache instance**:

~~~java
Cache<ProductKey, VersionedProduct> cache =
    Caffeine.newBuilder().maximumSize(100).build();

AtomicInteger loads = new AtomicInteger();
VersionedProduct result = cache.get(key, k -> {
    loads.incrementAndGet();
    return expensiveSourceLoad(k);
});
~~~

A concurrency test with 16 callers on the same `cache.get(key, loader)`, holding loader completion via a latch and measuring `loads.get()`: for a successful loader and identical key, Caffeine provides atomic mapping semantics on this API. Tests should also verify:

- All callers receive the same version/result, and no mutable result is modified after a HIT.
- No deadlock occurs from the mapping function invoking unsuitable recursive cache operations.
- When the mapping function throws, the exception propagates properly and the entry is not cached as a result.
- A retry after failure is allowed to load again once the source recovers.
- Independent keys are not accidentally serialized across the entire throughput by a global lock.

`Cache.get` does not mean a loader runs once across **all JVMs**; repeat the test across App A/B to confirm that boundary.

## 35. Concurrent Failures: Every Waiter Must Know the Loader Failed

Suppose 20 callers await the same in-flight `CompletableFuture` for key K:

~~~text
Caller A creates future for K.
Callers B..T await same future.
Source load throws TimeoutException.
Future completes exceptionally for all waiters.
In-flight entry is removed/retired according to policy.
Next request after recovery may start a new load.
~~~

Tests must verify **error fan-out** and cleanup, not just the first request:

- All waiters receive the same failure category or approved fallback; none receive a fake `ABSENT`.
- Failed futures are not retained indefinitely if policy permits retries.
- One caller cancelling does not cancel the job serving other waiters unless specified by contract.
- Retries after failure use backoff and bounded concurrency; do not unleash a 20-call retry storm against the source.
- Source permits are released after timeout/cancellation.

A cache layer may intentionally keep a very brief failure sentinel to shed backend load; test that **separately** and never equate the sentinel with domain not-found.

## 36. Multi-JVM Testing: Local Caffeine, Shared Redis

Two threads inside a single `@SpringBootTest` still share the same heap. To test per-JVM L1, run **two independent Spring Boot processes A and B** against a shared test Redis L2 and DB:

~~~mermaid
flowchart TB
    T[Test harness HTTP client] --> A[App A JVM]
    T --> B[App B JVM]
    A --> CA[(Caffeine L1 A)]
    B --> CB[(Caffeine L1 B)]
    A --> R[(Redis L2 test)]
    B --> R
    A --> DB[(Database test)]
    B --> DB
~~~

### Warm/Hit/Miss Test

~~~text
1. A/B healthy, instance IDs different, Redis test empty.
2. GET K via A -> A L1 MISS, Redis L2 MISS, source returns P18.
3. GET K via A -> A L1 HIT, no Redis/source request.
4. GET K via B -> B L1 MISS, Redis L2 HIT, no source load.
5. GET K via B -> B L1 HIT.
6. Restart A only -> A L1 cold, Redis L2 still warm.
7. GET K via A -> Redis L2 HIT, no source load.
~~~

If the system uses `RedisCacheManager` only, drop the L1 expectations. If a dual-tier adapter still calls Redis on every HIT to check generation, the expected Redis GET delta must reflect that policy. **Tests must match the actual code path**.

### Identity of the Two Processes

The harness needs a test-only endpoint reporting `appInstanceId`/`cacheInstanceId` or an equivalent mechanism; verify they differ. Route HTTP directly to A and B—never let a load balancer silently send both requests to A and falsely conclude Redis sharing works.

## 37. Redis Failure Across Two JVMs: Local HIT and Remote MISS

Scenario:

~~~text
A has valid L1 P18, B has no L1 entry.
Redis suddenly unavailable (network fault only in test).
A read K -> allowed L1 HIT under freshness contract.
B read K -> Redis GET ERROR, not MISS.
B tries source within budget or returns explicit 503.
Redis recovers -> B may repopulate L2, A remains correct.
~~~

Tests must assert that **remote cache errors are not interpreted as domain not-found**, and that Redis timeouts do not consume the entire request deadline. Check source load/concurrency when many keys on B need fallback simultaneously.

### Do Not Treat a Network Error as Lost Redis Data

An unreachable Redis service may **still hold keys**. When connectivity returns, the app must not automatically `FLUSHALL` and re-warm everything. Test both cases separately: a transient disconnect and a genuinely empty keyspace.

## 38. Race: Old Loader Finishes After Key Invalidation

~~~mermaid
sequenceDiagram
    participant A as App A loader
    participant DB as Source
    participant W as Writer App B
    participant R as Redis
    A->>DB: Read product P18
    DB-->>A: P18
    A->>A: Hold before cache PUT
    W->>DB: COMMIT update P19
    W->>R: Invalidate old key / generation
    A->>R: Attempt PUT P18 after commit
    Note over R: Stale repopulation risk!
~~~

This is a **timing bug** that cannot be reliably tested with sleep. Place a barrier right **after the loader reads P18 and before PUT**:

1. Start A GET K, capture P18.
2. Commit P19 on B, obtaining `committedVersion=19`.
3. Execute invalidation/version update with proof per contract.
4. Release A so it attempts to publish P18.
5. GET K with `minVersion=19` must **not** return P18; verify cache state/version.

If versioned immutable keys are used (`product:42:v18` and `product:42:v19`), A can store P18 under its **separate v18 key**, while requests requiring current v19 must not select it. If using the same key, atomic publication/version fencing or appropriate reconciliation is needed. Client-side `GET version` followed by a separate `SET` is not atomic against an interleaving writer.

## 39. Test Invalidation and Negative INSERT in One Matrix

| Mutation path | Prior cache | Source after commit | Assertion |
| --- | --- | --- | --- |
| UPDATE P18→P19 | Positive P18 | P19 | Current read does not return P18 |
| DELETE P18 | Positive P18 | ABSENT | Read returns new ABSENT, does not retain old positive |
| INSERT K | Negative ABSENT | P19 | Negative entry invalidated/version-rejected |
| UPDATE category membership | Query `[]` or old list | New list | Query generation changes, does not return old empty |
| Source write ROLLBACK | P18 | P18 | Does not publish uncommitted P19 |
| Invalidation event lost | L1 P18 on App B | P19 | RYW/minVersion still does not return P18 |
| Loader P18 completes late | Initial MISS | P19 | Must not overwrite P19 entry |
| Redis DEL error | P18 still remote | P19 | Error reported; retries/version barrier |

These tests extend HIT/MISS to **correctness when the source changes**. Avoid tests that only verify `@CacheEvict` was invoked, because invocation does not guarantee that Redis or another JVM actually removed the entry and prevented stale reload.

## 40. Fault Injection: Pick Representative Failures Without Breaking Shared Services

| Injection point | Simulation | Primary oracle |
| --- | --- | --- |
| Repository method | `SQLException`, timeout, slow query | Do not cache failure as `ABSENT` |
| L1 Cache | Explicit invalidate, capacity eviction | Source/L2 path correct |
| Redis GET | Socket timeout/connection refused | Failure distinguished from MISS |
| Redis SET | Connection/OOM error | Source result still correct per policy |
| Redis DEL | Error after source commit | Do not mask stale risk; durable retry |
| Redis value bytes | Serializer/schema mismatch | Do not return wrong DTO or fake empty |
| Redis key expired | TTL under test clock/server | Loader reruns per policy |
| Concurrent same key | Barrier before source return | Coalescing per provider contract |
| Concurrent different keys | Burst of unique keys | Global source budget |
| DB replica | Version lower than `minVersion` | Do not cache or return stale result |
| Event relay | Message delay/loss/reorder | Reconciliation, monotonic version |
| App restart | L1 cold, L2 warm | L2 hit or bounded source load |
| Full Redis cold | Empty test cache keyspace | No DB overload |

Run `FLUSHDB`, network partition simulations, Redis restarts, or destructive operations **only on a test container/instance owned by the test run**. Never test on production or shared environments to "verify" a branch.

## 41. Per-Tier Metrics and Assertions

Suppose:

- $N$: requests reaching the read adapter.
- $H_1$: L1 hits.
- $M_1 = N - H_1$: L1 misses.
- $H_2$: L2 hits among requests reaching L2.
- $M_2 = M_1 - H_2$: L2 misses, ignoring errors/bypasses in the simple model.

Then:

$$
\text{L1 hit rate}=\frac{H_1}{N}
\qquad
\text{L2 conditional hit rate}=\frac{H_2}{M_1}
$$

$$
\text{End-to-end cache hit rate}
=\frac{H_1+H_2}{N}
$$

If $N=1000$, $H_1=700$, $H_2=240$, then L1 hit rate is 70%, L2 conditional hit rate is $240/300=80\%$, combined hit rate is 94%, with roughly 60 requests reaching the source **in a model without retries or failures**.

### Metrics to Observe

| Suggested metric | Helps verify |
| --- | --- |
| `cache_l1_hits/misses` | How many requests Caffeine actually intercepts |
| `cache_l2_hits/misses/errors` | Redis HIT/MISS/ERROR separated |
| `cache_key_version_rejects` | Entries present but unusable |
| `source_loader_invocations` | How many times the loader **actually** runs |
| `source_db_queries` | Internal query fan-out and retries |
| `cache_put_failures` | Source succeeded but write failed |
| `cache_evict_failures` | Post-commit consistency risk |
| `load_failures_by_category` | Timeout vs not-found vs invalid input |
| `inflight_loads` | Concurrency/stampede |
| `retry_attempts` | Retry storm |
| `source_queue_wait/pool_pending` | Backpressure/DB saturation |
| `cache_entry_age/source_version` | Freshness and RYW |
| `http_request_p50/p95/p99` | User-observed latency |
| `redis_memory/evicted_keys` | Capacity effect |

Metric names are **instrumentation examples**, not a claim that Caffeine/Redis exporters provide all of them out of the box. Do not attach raw cache keys or user IDs as metric labels due to cardinality, performance, and privacy. Use cache region, result class, failure category, source type, and version bucket.

### Do Not Trust Hit Rate If the Denominator Is Wrong

Redis `keyspace_misses` counts Redis operations only, **not L1 hits**. A low Redis hit rate behind a hot Caffeine L1 is insufficient to conclude the cache is performing poorly. Likewise, a high combined hit rate does not prove **correctness**; value, `sourceVersion`, and tenant must be tested, not just counters.

## 42. Case Study: A "Fast" Endpoint Whose Cache Tests Must Still Fail

**Hypothetical scenario:** a Spring Boot service has 8 JVMs, a 30-second Caffeine L1, and a 5-minute Redis L2. The endpoint reads tenant-scoped product info and supports `minVersion` for read-your-writes; the API distinguishes FOUND, ABSENT, and load errors. On a cache HIT, the goal is to avoid running the expensive product loader; on a MISS, load from the source and cache valid results; on loader failure, preserve correctness.

### Flawed Initial Design

~~~java
@Cacheable(cacheNames = "products", key = "#p0.productId()")
public ProductDto get(ProductKey key) {
    try {
        return repository.find(key).orElse(null);
    } catch (RuntimeException ex) {
        return null;
    }
}
~~~

Flaws:

1. Key includes only `productId`, omitting tenant and version → can HIT the wrong tenant.
2. `null` conflates ABSENT and ERROR → lacks source failure semantics.
3. If the cache provider/wrapper caches null sentinels, DB errors can be stored as negative entries.
4. `@Cacheable` does not enforce `minVersion`/RYW; there is no version envelope.
5. A unit test instantiating `new ProductService(...)` bypasses the Spring proxy.
6. When multiple JVMs miss concurrently, they can all hit the database together.

### Old Test (Insufficient)

~~~java
@Test
void getReturnsProduct() {
    when(repository.find(any()))
        .thenReturn(Optional.of(expected));
    assertEquals(expected, new ProductService(repository).get(key));
}
~~~

This test only verifies the **source method happy path**. It does not test Spring Cache, has no second HIT call, does not verify source count, injects no errors, and checks neither tenant nor version. An implementation with no cache at all would still PASS.

### Valuable New Tests

| Test | Given | When | Then |
| --- | --- | --- | --- |
| HIT avoids DB | Warm K_A/P18 | Read K_A | P18, loader zero |
| MISS populates | Empty K_A | Read twice | P18, loader exactly one |
| Load failure | Empty; DB timeout | Read | 503/fallback, no ABSENT PUT |
| Source recovers | First fail, next FOUND | Two reads | Second succeeds/populates cache |
| Domain absent | DB confirms absent | Two reads | 404 per negative policy |
| Empty query | Query returns `[]` | Two reads | 200 [], not 503/404 |
| Tenant mismatch | Warm tenantA/42 | Read tenantB/42 | No cross-tenant HIT |
| RYW version | Cache P18, minVersion19 | Read | Never return P18 |
| TTL expire | Fake time crosses deadline | Read | Loader invoked under policy |
| Redis GET error | L1 cold, Redis timeout | Read | Distinct error, source gate |
| Redis PUT error | DB returns P18 | Read | Source result correct; metric |
| Two JVMs | A warm, B L1 cold | Read B | Redis L2 HIT if configured |
| Concurrent same key | 20 callers cold | Read together | Loader calls meet coalescing contract |
| Old loader race | P18 load held, commit P19 | Release loader | P18 cannot overwrite current P19 |

### Effectiveness Metrics

Assume traffic $Q=2{,}000$ reads/s, Caffeine hit rate 75%, Redis conditional hit rate 80%:

$$
Q_{\mathrm{source}}
=2000(1-0.75)(1-0.80)=100\ \text{loads/s}
$$

If Redis L2 is wiped completely while L1 still hits at 75%, source load **can climb to around 500/s** without coalescing. If the database's safe budget is only 250/s, tests must cover **bounded source admission** rather than functionality alone. These numbers are illustrative, not a real benchmark.

### Acceptance Criteria for Handoff

- Results can be compared by value, `sourceVersion`, and tenant, not just HTTP status.
- Unit, provider, Spring, and 2-JVM tests are layered and run independently.
- Redis keys/serializers, source error semantics, and TTL have concrete assertions.
- Concurrency tests use barriers/deadlines and do not over-rely on timing.
- Source load errors are never stored as fake 404s or cached successes.
- After a v19 update, no HIT/fallback path returns v18 when `minVersion=19`.
- Source load and p95/p99 remain within budget even on a cold cache.

## 43. Test Matrix Ready for a Test Plan

| Cache state | Source state | Request | Expected outcome | What to verify |
| --- | --- | --- | --- | --- |
| HIT P18 | Healthy | minVersion18 | P18 | loader 0 |
| HIT P18 | Down | minVersion18 | P18 if source check not needed | no out-of-contract loader call |
| HIT P18 | Healthy | minVersion19 | Reject P18 → source | watermark |
| HIT P18 expired | Healthy P19 | current | P19 | source load + PUT |
| HIT P18 expired | Timeout | current | Error or permitted stale | do not cache timeout |
| MISS | FOUND P18 | minVersion18 | P18 + cache | source exactly once sequential |
| MISS | ABSENT confirmed | ordinary GET | 404 + optional negative entry | no fake DB error |
| MISS | Empty query | search | 200 [] | empty distinct from absent |
| MISS | Timeout | ordinary GET | 5xx/fallback | no success PUT |
| MISS | P18 replica | minVersion19 | bounded error/primary | no stale P18 |
| Redis GET ERROR | Healthy source | ordinary GET | Bounded fallback | GET error metric |
| Redis GET ERROR | Overloaded source | ordinary GET | 503/approved fallback | no unbounded loader |
| Redis PUT ERROR | FOUND P18 | ordinary GET | P18 if best-effort policy | PUT failure metric |
| Redis EVICT ERROR | Source committed P19 | current GET | version gate/retry | no stale success |
| Caffeine L1 MISS | Redis HIT P18 | minVersion18 | P18, promote L1 | source 0 |
| Caffeine L1 HIT | Redis MISS | minVersion18 | P18 if allowed | Redis 0 if local-first |
| Both tiers MISS | Source FOUND | ordinary GET | P18, L2/L1 repopulate | actual source loads |
| Both tiers cold | Many unique keys | burst | bounded throughput | source QPS/queue |
| Both tiers MISS | Source throws | concurrent same key | consistent errors | waiters cleanup |
| Negative HIT ABSENT | INSERT committed | minVersion new | Found after invalidation | no stale 404 |
| Query empty HIT | New product INSERT | query generation new | New list | membership invalidation |
| Old loader P18 | Commit P19 while loading | current | never overwrite v19 | fence/CAS |

### Test Priority

**P0 correctness:** cross-tenant HIT, caching errors as 404, RYW version rejection, loader stale repopulation, and authorization bypass. **P0 resilience:** repeated cold MISSes do not overwhelm the source; Redis timeouts do not turn into fake successes. **P1 performance:** hit rate, coalescing, TTL/capacity under normal workloads. Exact priority depends on the system, but never skip correctness tests just because happy-path hit rates look good.

## 44. Scenario Exercises With Suggested Answers

### Exercise A — Is Testing "Cache Works" Enough?

A test calls `getProduct(42)` once, asserts the returned `ProductDto` is right, using a service created via `new`. Does this prove Spring `@Cacheable` HIT works?

**Hint:** No. You need a Spring-managed proxy and at least two calls with the same key, verifying repository loader count and actual cache state.

### Exercise B — HIT and Source

The cache already holds P18, and the mock repository is also configured to return P18. The test only asserts the result equals P18. Why is that insufficient?

**Hint:** The code could still be calling the repository needlessly. Verify **zero** loader invocations on the HIT path, alongside value/version/tenant assertions.

### Exercise C — MISS Without PUT

The first MISS returns P18, and the second call also returns P18, but the repository is called twice. Where should the test fail?

**Hint:** Expect only one load for two sequential calls within TTL; verify total repo invocations = 1 and that the cache holds the expected P18.

### Exercise D — DB Timeout Converted to Null

The repository catches a timeout and returns `null`; the controller maps `null` to 404. Can null/negative be cached?

**Hint:** No. A timeout does not prove absence. Use a typed error/exception and never cache it as domain NOT_FOUND.

### Exercise E — Negative HIT

The DB confirms ID 42 does not exist; the app caches `ABSENT` for 10 seconds. How many additional DB calls should a second query for the same key make?

**Hint:** 0 if the entry is still valid; however, distinguish an absent marker from a cache MISS.

### Exercise F — INSERT After Negative Cache

DB INSERT of ID 42 succeeds while the negative entry still has a 10-second TTL. Should 404 continue to be returned for a request requiring a new `minVersion`?

**Hint:** No, if policy requires read-your-writes/current state. The negative entry must be invalidated or rejected by the version check.

### Exercise G — Empty List

GET for a category with no products returns `200 []`. The DB later times out; the test uses `Optional.empty()` for both. What is the problem?

**Hint:** Semantics between a valid query result and an infrastructure failure are lost; distinct result types are needed, plus a test that source errors do not cache empty.

### Exercise H — Testing TTL With Sleep

A test runs `Thread.sleep(1001)` and asserts expiration. Why is it prone to flakiness?

**Hint:** Scheduler/CI load and timing tolerances; use an artificial Caffeine `Ticker`, and bounded polling for Redis integration.

### Exercise I — Capacity Eviction

A cache with `maximumSize(1)` PUTs A then B. The test always asserts A is gone and B remains. Is that guaranteed?

**Hint:** Do not depend on eviction/admission order not promised by the policy. Assert the capacity invariant and reload semantics.

### Exercise J — Redis GET Timeout

Redis experiences a socket timeout, yet the handler returns `CacheMiss`. Meanwhile, the source is down, and the API maps that to 404. Which test catches this?

**Hint:** Inject a cache read failure separately and assert 5xx/fail-closed or policy fallback, never cached ABSENT.

### Exercise K — Redis SET Failure

DB FOUND P18, and Redis SET is rejected. Must this return HTTP 500?

**Hint:** Depends on contract. For a best-effort data cache, returning P18 while recording a cache-put error can be valid; do not turn it into 404.

### Exercise L — Redis EVICT Failure

DB commits P19 and then Redis DEL fails. Can it be ignored like a PUT failure?

**Hint:** Not by default. There is stale-read risk; durable invalidation/reconciliation/version barrier and alerting are needed.

### Exercise M — Self-Invocation

`this.load(key)` calls a `@Cacheable` method. Testing through the Spring facade shows the loader runs twice. Why?

**Hint:** The call does not go through the Spring proxy; extract the cached method into another bean or invoke the adapter directly.

### Exercise N — Cache Key Missing Tenant

Tenant A and B share `productId=42`, and the cache key is just `42`. Can a "DB not called a second time" test PASS while still being broken?

**Hint:** Yes. B could receive A's cached Product. Test key isolation and cross-tenant correctness.

### Exercise O — `sync=true` Across Two JVMs

A 16-thread test in App A proves the loader runs once. Is that enough to claim Redis distributed single-flight?

**Hint:** No. Test across a separate App B JVM; provider behavior and cluster-wide coordination differ from local coalescing.

### Exercise P — Concurrent Source Load for One Key

Baseline `getIfPresent → load → put` hits 20 concurrent callers. If the DB is called 20 times, is the cache implementation broken?

**Hint:** That may match a design without coalescing. If per-key single-flight is desired, use Caffeine `Cache.get(K, mappingFunction)` or an in-flight future and write a new test.

### Exercise Q — Loader Exception on a Shared Future

All callers await a future and the loader times out. One caller receives `ABSENT`, while another hangs forever. What is missing from the tests?

**Hint:** Exceptional completion fan-out, waiter cleanup, and bounded deadlines; do not keep failed futures indefinitely.

### Exercise R — Caffeine vs Redis Result Identity

A Redis HIT test uses `assertSame(resultBefore, resultAfter)`. Should it?

**Hint:** No; Redis serialization normally creates a new object. Assert semantic equality/version/schema, not reference identity.

### Exercise S — Redis TTL

Redis `PTTL(key)` returns `-1` after PUT; the test only asserts GET has a value. What mistake was made?

**Hint:** `-1` means the key exists without expiration; assert a positive TTL within limits whenever retention policy mandates expiry.

### Exercise T — P18 Cached, Request `minVersion=19`

Caffeine HIT finds unexpired P18 and code returns it immediately. Should the test fail?

**Hint:** Yes, when RYW/minVersion is part of the contract. The version check must reject P18 regardless of TTL.

### Exercise U — Loader PUT After Invalidation

App A reads P18, B commits P19 + evicts, and A PUTs P18 last. Why is asserting `DEL succeeded` insufficient?

**Hint:** Stale repopulation. Use a barrier after source read and before publish; assert version fencing or current key behavior.

### Exercise V — Redis Cluster Node Failure

A standalone Redis integration test passes when blocking GET. Is that enough to guarantee Redis Cluster hash-slot failure behavior?

**Hint:** Not yet. Topology-specific integration requires a real Cluster with appropriate routing and timeouts.

### Exercise W — Miscalculating Hit Rate

Out of 1000 requests: 700 L1 HITs; among 300 L1 misses, 240 Redis HITs. What are the L2 conditional hit rate and combined hit rate?

**Hint:** $240/300=80\%$; combined $(700+240)/1000=94\%$, with around 60 source loads in a no-retry/no-error model.

### Exercise X — Cold Cache During Rollout

Redis L2 loses all keys and App A/B restarts leave L1 cold; DB safe budget is 250 loads/s while workload creates 2000 unique misses/s. Is a functional test checking each key returns 200 enough?

**Hint:** No. You need a source concurrency/rate budget, load shedding, bounded queues, p95/p99/DB QPS measurement, and correctness safeguards when fallback is rejected.

### Exercise Y — Authorization Inside a Cached Method Body

Authorized User A populates a profile in cache. Unauthorized User B shares the key; the method body's `checkAuth` does not run on a HIT. What must the test cover?

**Hint:** Spring integration with two principals; verify the gate executes on every request outside the cached method and B never receives the protected value.

### Exercise Z — When Is a Test Considered Passing?

A Redis GET timeout test passes because the response is 503. Does anything else need checking?

**Hint:** Yes. No negative-caching of the error, no unbounded retries, source permits/threads released, accurate metrics, no stale/error result left in cache, and subsequent requests recover properly.

## 45. Execution and Test Suite Review Checklist

### Contract Design

- [ ] Clearly define `HIT`, `MISS`, `CACHE_ERROR`, `FOUND`, `ABSENT`, `EMPTY_RESULT`, `LOAD_FAILURE`.
- [ ] Domain not-found is produced only from a **successful** source query, never from timeouts/connection errors.
- [ ] Version/tenant/permission scope is included in the test oracle, not just HTTP 200.
- [ ] Specify when stale serving is permitted and which `hardDeadline`/`minVersion` is mandatory.
- [ ] Define a separate negative-caching mechanism and appropriate ABSENT retention duration.
- [ ] Define whether cache write failures still allow returning source success; evict failures must follow a different policy.
- [ ] Set retry budgets, overall deadlines, and source concurrency budgets for error paths.

### Unit/Provider Tests

- [ ] Test cache HIT value + **zero expensive loader calls** at the proper boundary.
- [ ] Test cold MISS, loader FOUND, cache PUT, and subsequent HIT.
- [ ] Test cache loader throws/timeouts leave no false ABSENT/success entry.
- [ ] Test source recovery after failure and that the cache can repopulate.
- [ ] Test domain ABSENT, empty-list, invalid input, and source exception as distinct outcomes.
- [ ] Test negative TTL and that INSERT renders negative entries stale.
- [ ] Test tenant/key differentiation, canonical keys, and schema/algorithm versions.
- [ ] Caffeine uses test Ticker/Clock, not long sleeps, to verify TTL.
- [ ] Test expiration visibility separately from immediate physical cleanup/`estimatedSize`.
- [ ] Test capacity eviction without relying on unguaranteed victim ordering.
- [ ] Test immutable cached results or defensive copying if the API returns mutable DTOs.

### Spring/Redis Integration

- [ ] `@EnableCaching` is enabled in the context under test.
- [ ] Tests invoke the Spring-managed bean through the proxy, not just `new`.
- [ ] Test key SpEL/`KeyGenerator`, cache name, and `CacheManager` for the right provider.
- [ ] Test self-invocation/proxy call paths and the real cache adapter, not just annotations.
- [ ] Test that `@Cacheable` HITs do not skip mandatory authorization/validation.
- [ ] Test `sync=true` per actual provider behavior/version; do not assume a distributed lock.
- [ ] Redis tests have an **isolated instance/namespace owned by the test run**.
- [ ] Assert Redis serializer/prefix/schema/`PTTL` and result version on real entries.
- [ ] Test Redis GET timeout separately from actual MISS.
- [ ] Redis SET/PUT OOM/network failures do not turn source success into not-found.
- [ ] Redis EVICT/CLEAR failures are not swallowed if they impact correctness.
- [ ] Rolling serializer/version compatibility has dedicated acceptance tests when multiple apps share Redis.

### Concurrency and Multi-Process

- [ ] Per-key coalescing tests use barriers/latches and futures with deadlines.
- [ ] Shared loader failure among waiters does not cause unbounded retries or hung futures.
- [ ] Cancellation releases source permits and does not break other waiters outside the contract.
- [ ] Many-unique-key MISS bursts respect a global source rate/concurrency budget.
- [ ] Include tests with **two independent JVMs**, separate Caffeine L1 A/B, and shared Redis L2.
- [ ] Redis deletion is not mistakenly assumed to clear Caffeine L1 across all JVMs.
- [ ] Redis outage is separated from Redis dataset loss; recovery avoids unwarranted mass flushes.
- [ ] Loader P18 finishing after commit P19 cannot stale-repopulate the current key.
- [ ] DB replica lag never returns a version lower than a mandatory `minVersion`.
- [ ] Event/permission/invalidation gaps do not let cached HITs leak unauthorized or stale-version data.

### Test Reliability and Operations

- [ ] Fixtures are isolated with deterministic setup/cleanup and no test-order dependency.
- [ ] Never run `FLUSHALL`, stop Redis, or inject faults on shared/production environments.
- [ ] Concurrent/barrier tests have timeouts on every path and clean up executors.
- [ ] Never use `Thread.sleep` as the primary test synchronization mechanism.
- [ ] Asynchronous tests use bounded polling/condition-based waits rather than absolute timing assertions.
- [ ] Measure actual source method invocations **and** SQL/API fan-out.
- [ ] Per-tier HIT/MISS/ERROR metrics have accurate denominators.
- [ ] Measure source QPS/queue/pool/p95/p99 and duplicate computations on cold caches.
- [ ] Do not put raw keys, user IDs, or PII into high-cardinality metric labels.
- [ ] Test reports explicitly state cases skipped due to missing Docker/Redis/topology.
- [ ] Acceptance covers correctness, availability, and performance; never treat high hit rate alone as sufficient proof.

### Caution When Fixing Code After a Failed Test

Do not "fix the test to pass" by removing source-call assertions or hiding exceptions. First ask: is the wrong result caused by **cache logic**, **unisolated test fixtures**, **an inactive Spring proxy**, **misunderstood provider API behavior**, or an **unclear contract**? If the contract is incomplete, decide at the domain level first, then update both implementation and tests.

## 46. Summary

**Testing cache hit, cache miss, and load failure paths** is the foundation for using caching without trading away correctness. A **HIT** must return the right value/version/scope and avoid unnecessary expensive source loads; a **MISS** must load from an authoritative source, store valid results, and produce a HIT on subsequent reads; a **LOAD FAILURE** must preserve the distinction between infrastructure errors and `ABSENT`, `EMPTY_RESULT`, or a valid business value.

With **Caffeine**, use a real cache instance and fake `Ticker` to test expiry, eviction, negative caching, and per-key load concurrency. With **Spring Cache**, tests must go through the **Spring-managed proxy**, verifying cache names/key SpEL and ensuring HITs never bypass authorization. With **Redis**, test the real provider in an isolated environment to check serialization, TTL, connectivity, and cache read/write failures. With **L1 + L2**, at least two independent JVMs are required to verify local/remote cache semantics and the case where one pod is still cold.

Do not measure only HTTP 200 or hit rate. A good cache test also proves **source load count, side effects, exception classification, `sourceVersion`/`minVersion`, stale repopulation, queues/deadlines, and recovery capability**. The hardest bugs surface when many requests miss concurrently or an old loader completes after invalidation, so use barriers and controlled fault injection instead of relying on random timing.

**Final rule:** every cache branch must have a test oracle explaining **where data was read from, what data was returned, how many times the source was called, and how errors/versions were handled**. Only when HIT, MISS, and LOAD FAILURE are verified across the appropriate test layers can caching reduce latency and source load while protecting data accuracy, freshness, and operational budgets.

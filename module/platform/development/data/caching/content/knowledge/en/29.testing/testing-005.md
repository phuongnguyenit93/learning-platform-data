# Testing Invalidation After Writes, Deletes, and Rollbacks

## 1. Why Must Invalidation Be Tested as a Correctness Contract?

In **DATA_CACHING**, caching reduces latency and source load, yet it only adds value when **correctness, freshness, and capacity** stay under control. Cache keys, TTL, eviction, stampede prevention, distributed caching, **Caffeine**, **Redis**, and **Spring Cache** can all run fast on normal reads; the hardest failures usually surface at **write and transaction boundaries**.

Suppose an API reads product `P42` from the cache:

~~~text
T0: DB has Product P42, price=100, version=7.
T1: GET /products/P42 -> cache HIT version=7.
T2: PATCH /products/P42/price -> DB COMMIT price=120, version=8.
T3: GET /products/P42 -> cache HIT version=7 (wrong if contract demands the new version).
~~~

The bug is not Redis GET speed—it is that **the v7 entry was not invalidated or was written back after deletion**. A test checking only that HTTP `PATCH` returns `200` misses this bug.

With deletes and rollbacks, failures are even subtler:

- **Successful DELETE:** an existing cached value may keep being served, or an in-flight loader writes back the deleted object.
- **Rollback:** the transaction fails, yet the cache already `put` the uncommitted copy, or evicted early so a reader loaded old state while the writer had not committed.
- **Consecutive writes:** event v8 arrives after v9; out-of-order invalidation/updates can regress the cache back to older data.
- **Multiple JVMs:** one process evicts Redis while another process's Caffeine L1 still holds v7.
- **List/search caches:** changing a product affects even pages that previously **did not contain** that product.

> **Principle:** Tests must not merely assert "`evict` was called". They must prove **which state a read passing through the real cache path returns after the commit/rollback boundary**, for the right tenant, version, and deadline, and under errors/races.

## 2. Define the Consistency Contract Before Writing Tests

You cannot test "cache is always fresh" if the system never promises that. Choose the business contract for each read path:

| Contract | After successful write/delete | After rollback | What to test |
| --- | --- | --- | --- |
| **Strong / read-after-commit** on a read path | Reads after commit must see new state or read directly from authoritative source | Must never see uncommitted state | Version gates, ordering, atomic publish, transaction boundaries |
| **Read-your-writes** for writer/session | The writer sees at least the version it just committed | Rolled-back changes never confirmed | Minimum version/session context or bypass |
| **Bounded eventual consistency** | Stale copy may be served up to the published stale budget | Uncommitted copies must not be served | Invalidation/TTL lag, sampled verification |
| **Best-effort public catalog** | May be briefly stale; never leaks drafts/restricted data | Never publishes rolled-back drafts | TTL, visibility scope, reconciliation |
| **Authoritative decision** (stock reservation, balance) | Decisions rely on authoritative source/transaction | Transaction aborted properly | Never use cached values to commit transactions |

For example, requiring `GET /products/P42` **immediately after a successful PATCH** to return at least `version=8` within 500 ms is a testable contract. Conversely, if "catalog allows staleness up to 60 seconds after publish", tests must measure **from the publish instant** rather than simply calling `Thread.sleep(60_000)` and asserting.

**Important:** `@CacheEvict` does not automatically provide linearizability across DB, Redis, multiple Caffeine instances, and CDNs. Strong contracts require proper versioning/transaction architecture; tests only detect violations rather than making an eventual mechanism immediately consistent.

## 3. Distinguishing Evict, Invalidate, Expire, Refresh, and Source Delete

| Action | What changes? | Guarantees source was written? |
| --- | --- | --- |
| `Cache.evict(key)` / Redis `DEL` | Removes cached entry in the target backend | **No** |
| TTL expiration | Entry expires per policy | No |
| Cache refresh | Loads fresh value from source per refresh mechanism | Does not guarantee the required version by itself |
| Redis `SET` / Spring `@CachePut` | Updates cached value | Does not guarantee DB commit |
| Database `UPDATE` / `DELETE` | Modifies source inside transaction | Only after successful commit |
| Transaction rollback | Reverts changes **within transaction scope** | Does not automatically roll back independent cache writes |
| Outbox event | Records sync intent in the same DB transaction | Does not by itself prove consumer processed it |

**An exception on Redis `DEL` does not always mean the key still exists:** the server may have deleted it and lost the ACK; conversely, a `DEL` success does not prove all JVM L1s and CDNs have evicted.

### Three Outcome Classification Axes

- **Source result:** `COMMITTED`, `ROLLED_BACK`, `UNKNOWN` based on real transaction outcome.
- **Cache operation result:** `ACKNOWLEDGED`, `ERROR/TIMEOUT`, `PENDING`.
- **Read consistency result:** `CURRENT`, `STALE_WITHIN_BUDGET`, `STALE_OVER_BUDGET`, `UNAUTHORIZED`.

Never collapse all three into a single boolean `success`, because these systems lack a default distributed transaction.

## 4. A Versioned Data Model as a Test Oracle

Consider a catalog service: DB stores products, Redis caches shared snapshots, and Caffeine is per-instance local cache.

~~~java
public record ProductSnapshot(
        String tenantId,
        String productId,
        String name,
        long priceMinor,
        boolean published,
        long version) {}
~~~

Logical keys:

~~~text
product-detail:v4:<tenantRef>:<productId>
catalog-search:v5:<hash(scope+filter+sort+page+generation)>
~~~

**Do not put raw sensitive data into real keys:** `tenantRef`/`productId` must follow security policy; if identifiers are personal or sensitive, consider opaque/HMAC keys. **Never drop tenant/visibility** from keys just to shorten them.

The test oracle compares more than `priceMinor`. Compare:

- **Primary key** and tenant scope.
- **Version** of source and value.
- **`published`/deleted state** or tombstones when present.
- `name`/`price` fields appearing in list/search responses.
- For immutable snapshots, concurrent reading threads cannot mutate cached values.

With soft deletes, `deleted=true` or `deletedAt` must be interpreted per domain semantics; `@CacheEvict` after soft delete must keep public queries from returning the product.

## 5. State Transition Table to Test for Three Mutations

| Source action | Before | After source transaction | Expected cache under strong contract |
| --- | --- | --- | --- |
| UPDATE v7→v8 | Cache v7 | **Commit v8** | GET after commit does not use v7 |
| UPDATE v7→v8 | Cache v7 | **Rollback**, DB still v7 | Must not return uncommitted v8 |
| DELETE v7 | Cache v7 | **Commit delete** | GET does not return v7; source returns `NOT_FOUND` |
| DELETE v7 | Cache v7 | **Rollback**, DB still v7 | GET continues returning valid v7 |
| INSERT v1 | Negative cache `NOT_FOUND` | **Commit create** | Negative entry does not mask v1 |
| INSERT v1 | Negative cache `NOT_FOUND` | **Rollback** | Non-existent v1 entry never appears |
| UPDATE v8→v9 | Pending v8 loader | **Commit v9** | v8 loader never overwrites v9 |
| Permission revoke | Old-scope cache | **Commit new policy** | Never serves out-of-permission values |
| Batch status update | Several cached lists | **Commit entire batch** | Query membership/order/count consistent per contract |

**Never assert `cache.getIfPresent(key) == null` alone.** `null` could stem from a miss, wrong key, or TTL; it does not prove the next read returns the fresh state with proper permissions. Tests must invoke **the API/service through the caching layer** and compare against the source oracle.

## 6. Setting Time Boundaries: Before Commit, After Commit, and After Rollback

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database
    participant C as Cache
    participant R as Reader
    W->>DB: BEGIN, UPDATE v8 (uncommitted)
    Note over W,DB: Transaction still open
    R->>C: GET key
    C-->>R: v7 valid per contract
    alt COMMIT succeeds
        W->>DB: COMMIT v8
        DB-->>W: Success
        W->>C: Invalidate/publish new version
        R->>C: GET key after publish point
        C-->>R: MISS or v8
    else ROLLBACK
        W->>DB: ROLLBACK
        DB-->>W: Rolled back
        Note over C: Uncommitted v8 never appears
    end
~~~

This diagram shows the **desired model**; never assume there is **no stale window** between `COMMIT` and Redis invalidation completing. If the contract demands immediate read-after-commit, add a protocol bridging that window (minimum version, write fence, authoritative read, etc.).

A test using `CountDownLatch` can pause the writer **before commit** to inspect cache state. Another test pauses a loader **before cache fill** to reproduce stale resurrection. Random sleeps make tests flaky and fail to guarantee ordering.

## 7. Organizing the Testing Pyramid by Failure Scope

| Test level | What is used | Bugs caught |
| --- | --- | --- |
| **Unit** | Fake in-memory cache/repository, virtual clock | Keys, invalidation policy, event decisions |
| **Integration Spring** | Spring context, AOP, `@Transactional`, test DB | Transaction commit/rollback, proxies, event phase |
| **Integration Redis** | Redis Testcontainers + real serializer | DEL/SET/TTL/Redis errors, physical keys |
| **Multi-instance** | Two Spring contexts/processes or test nodes | Separate L1, shared Redis L2, invalidation fanout |
| **Concurrency** | Latches/barriers/controllable repository | Late loaders, concurrent write/delete, out-of-order events |
| **Fault injection** | Redis proxy, disconnects, event consumer errors | Unknown outcomes, retries, recovery, stale windows |
| **End-to-end/canary** | Public API + source oracle + metrics | SLOs, stale-read frequency, source QPS, p99 |

Do not use `ConcurrentMapCache` to "prove Redis transaction behavior"; it lacks network, serializers, failover, and distributed invalidation. Conversely, **no Redis container is needed** to test a pure function computing which query families to invalidate.

A solid suite progresses from **fast deterministic invariants** to integration tests verifying real boundaries.

## 8. Unit Testing Invalidation Decisions Is Fastest

Isolate the logic deciding **which scopes need invalidation** into a testable component. Example:

~~~java
public record ProductChanged(
        String tenantId,
        String productId,
        String oldCategory,
        String newCategory,
        long newVersion) {}

public record InvalidationPlan(
        String productKey,
        Set<String> queryScopes) {}

public final class ProductInvalidationPlanner {
    public InvalidationPlan plan(ProductChanged event) {
        Set<String> scopes = new HashSet<>();
        scopes.add(event.tenantId() + ":" + event.oldCategory());
        scopes.add(event.tenantId() + ":" + event.newCategory());
        return new InvalidationPlan(
                event.tenantId() + ":" + event.productId(),
                Set.copyOf(scopes));
    }
}
~~~

This is an **illustrative example** (`Set`/`HashSet` imports omitted). `tenantId` in intermediate strings is not yet a physical Redis key; real key writes must apply key-encoding/tenant-scope policy. For queries with complex filters and sorts, `oldCategory`/`newCategory` alone **are insufficient**; the planner must mirror the defined dependency model.

JUnit 5:

~~~java
@Test
void changingCategoryInvalidatesBothOldAndNewScopes() {
    ProductChanged event = new ProductChanged(
            "t7", "P42", "office", "books", 8);

    InvalidationPlan plan = new ProductInvalidationPlanner()
            .plan(event);

    assertTrue(plan.queryScopes().contains("t7:office"));
    assertTrue(plan.queryScopes().contains("t7:books"));
    assertEquals("t7:P42", plan.productKey());
}
~~~

This test verifies the **scope decision**; it does not prove Redis deleted keys, search indices converged, or price/status/keyword caches updated. Integration tests in later sections cover those.

## 9. Why Spring `@CacheEvict` Is Not Guaranteed to Be "After Commit"

In Spring Cache, `@CacheEvict` defaults to `beforeInvocation=false`: eviction normally runs **after the method returns normally**, which does not guarantee **after the DB transaction has committed**.

~~~java
@Service
public class ProductService {
    @Transactional
    @CacheEvict(cacheNames = "productById",
                key = "#tenantId + ':' + #productId")
    public void changePrice(
            String tenantId, String productId, long newPrice) {
        repository.updatePrice(tenantId, productId, newPrice);
    }
}
~~~

The transaction and caching interceptors have **advisor ordering/proxy configuration**; never assume `afterInvocation` equals `afterCommit`. Cache eviction can execute before transaction commit depending on advice ordering. Nor should annotations alone be assumed to give `CacheManager` transaction synchronization.

If eviction runs **before commit**, another reader can MISS, load v7 from the still-committed old snapshot, write v7 into the cache, and then the writer COMMITs v8—leaving v7 cached.

With `@CacheEvict(beforeInvocation=true)`, the cache can even be cleared **before the method executes**, even if the transaction later fails; use this only when policy intentionally accepts and controls it.

**Tests must verify real ordering and transaction hooks** on the exact Spring stack used; never make guarantees from annotations alone.

## 10. After-Commit Protocol: Distinguish Event Emission From Completed Invalidation

One way to structure it:

~~~java
public record ProductCommitted(
        String tenantId, String productId, long version) {}

@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    @Transactional
    public void changePrice(String tenantId, String productId,
                            long newPrice) {
        long version =
                repository.updatePrice(tenantId, productId, newPrice);
        publisher.publishEvent(
                new ProductCommitted(tenantId, productId, version));
    }
}
~~~

And listener:

~~~java
@Component
public class ProductCacheInvalidator {
    private final Cache productCache;

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductCommitted event) {
        productCache.evict(
                event.tenantId() + ":" + event.productId());
    }
}
~~~

Classes, beans, repository, and key generation are **illustrative**; wire injection and imports in the real application. **Critical condition:** the event must be published *inside a real transaction*, and `AFTER_COMMIT` listeners run only when that transaction commits. Without an active managed transaction, the listener does not run by default (unless `fallbackExecution` is configured).

**In-process event limitation:** the process can crash **after DB commit and before the listener evicts Redis**, losing the event. `AFTER_COMMIT` controls execution timing; it **does not provide durable delivery, distributed fanout, or linearizable cache reads**.

Therefore, separate tests for:

1. Successful commit → listener receives the event.
2. Rollback → `AFTER_COMMIT` listener **does not** execute.
3. Redis evict genuinely succeeds or errors are handled.
4. Crash/event loss → outbox/reconciliation or freshness budget recovers.

## 11. `TransactionAwareCacheManager` and Guarantees Not to Infer

Spring provides transaction-aware cache decorators/managers that can defer certain `put`/`evict`/`clear` operations until **after successful transaction commit** when Spring-managed transaction synchronization is active.

However, **do not treat it as a distributed transaction**:

- Does not apply when code runs outside matching transaction synchronization.
- Certain cache operations such as immediate put/evict APIs have distinct semantics; verify against your Spring version/adapter.
- After commit, Redis can still time out or the app can crash; **the DB commit does not roll back**.
- Other JVMs' Caffeine caches and CDNs are not invalidated automatically.
- TTL, value versions, and late loaders still need separate protection.
- Deferred cache operations alter when users observe new values; test against the contract.

To test transaction-aware caches, inspect **when the physical cache operation actually occurs** relative to commit, rather than counting mocked `Cache.evict` calls. At integration level, use a real Spring transaction manager and real cache adapter or properly placed spy.

## 12. Do Not Let `@Transactional` on Tests Hide Real Commits

A common pitfall in Spring integration tests:

~~~java
@SpringBootTest
@Transactional
class ProductCacheIT {
    @Test
    void shouldInvalidateAfterWrite() {
        service.changePrice(...);
        // Test is still inside the outer test transaction.
    }
}
~~~

Spring Test normally rolls back the **outer test transaction** after the test. Consequently:

- An inner `@Transactional(REQUIRED)` method participates in the outer transaction.
- `@TransactionalEventListener(AFTER_COMMIT)` **has not fired yet** when the test asserts.
- The DB commit has not happened even though the service method returned.
- The test accidentally reads inside the same transaction/persistence context instead of an independent post-commit reader.
- `@Commit` changes cleanup behavior yet still does not fix concurrency assertions made before commit.

**How to test the boundary properly:** use `TransactionTemplate` or omit class-level `@Transactional`, execute the write in a real transaction, let it commit, and then use an **independent read transaction/connection** to assert source and cache state.

In tests deliberately controlling commit timing, `TestTransaction.flagForCommit()` + `TestTransaction.end()` can work when configured appropriately for Spring Test's transaction lifecycle. Know clearly whether a test is inside a transaction and how DB cleanup runs afterward.

## 13. Testing Update Commits: Source Is New, Cache Must Not Return v7

An **Arrange – Act – Assert** test structure:

~~~text
Arrange:
  DB: product P42 version=7, price=100.
  Redis: physical key product(t7,P42) = v7.
  Caffeine L1: optionally warm v7.
Act:
  Call update price=120 via real Spring proxy service.
  Transaction COMMITs successfully.
  Run/await invalidation per contract.
Assert:
  DB independent read -> version=8, price=120.
  Application GET via caching facade -> version>=8, price=120.
  No response belongs to another tenant scope.
  If cache populated: new entry has right key/version.
~~~

If an eventual-consistency contract allows 2 seconds of lag, use **deadline-bounded polling** instead of asserting at $t=0$, while ensuring convergence finishes within 2 seconds. Avoid `sleep(2000)` hoping the job finished—fixed sleeps are slow and flaky.

Do not only assert `cache.evict(key)` was called. Verify the **real read path after the transaction**, including cache abstraction/proxy, serializer, and key factory.

### Illustrative JUnit Skeleton

~~~java
@Test
void committedUpdateMustNotServeOlderVersion() {
    fixture.insertAndCommit("t7", "P42", 100, 7);
    fixture.warmCache("t7", "P42");

    command.changePrice("t7", "P42", 120);
    ProductSnapshot source =
            fixture.readFromIndependentTransaction("t7", "P42");

    assertEquals(8, source.version());
    assertEquals(120, source.priceMinor());

    ProductSnapshot visible = query.getProduct("t7", "P42");
    assertEquals(8, visible.version());
    assertEquals(120, visible.priceMinor());
}
~~~

`fixture`, `command`, and `query` are illustrative test collaborators, not built-in JUnit APIs. The test must decide whether to wait for invalidation per contract and confirm Spring AOP is genuinely active.

## 14. Testing UPDATE Rollbacks: Do Not Leak Uncommitted v8

~~~text
Arrange:
  DB: P42 v7=100.
  Cache: P42 v7=100.
Act:
  Inside transaction update price=120, version=8.
  Deliberately throw RuntimeException before COMMIT to force rollback.
Assert:
  DB independent read = v7.
  Application GET never returns v8 (including from Redis/Caffeine).
  AFTER_COMMIT invalidation event never runs.
  Read path continues returning v7 if contract permits valid cache.
~~~

Example intentional failure:

~~~java
@Transactional
public void updateThenFail(String tenantId, String productId) {
    repository.updatePrice(tenantId, productId, 120);
    publisher.publishEvent(
            new ProductCommitted(tenantId, productId, 8));
    throw new IllegalStateException("Force rollback for test");
}
~~~

Under Spring `@Transactional` defaults, **unchecked exceptions** trigger rollback while checked exceptions follow different rules unless `rollbackFor` is set. Therefore tests must assert **the transaction actually rolled back**, not just `assertThrows`.

Never catch the exception **inside** the transaction and accidentally commit:

~~~java
@Transactional
public void badRollbackTest() {
    try {
        repository.updatePrice(...);
        throw new IllegalStateException("planned");
    } catch (IllegalStateException ignored) {
        // Method returns normally: may COMMIT!
    }
}
~~~

`...` is pseudocode illustrating the bug, not a complete method. Prefer an explicit test failure or `setRollbackOnly` per contract, and verify source state after the transaction finishes.

Rollback tests should also consider `@CacheEvict(beforeInvocation=true)`: entries may be cleared despite DB rollback; this **does not produce wrong values** if the loader reads committed source data, yet it causes MISSes and potential stampedes. If policy requires rollbacks to **leave cache state untouched** for performance, assert that explicitly—do not conflate "evicted after rollback" with "served v8".

## 15. Testing DELETE Commits and Rollbacks: Never Resurrect Deleted Records

**Hard delete** removes the DB row; **soft delete** may keep the row with `deleted=true`/`published=false`, yet public APIs in that scope must still stop returning the product.

~~~text
Arrange: DB has P42 v7; Redis/Caffeine warm P42 v7.
Act:     DELETE product P42, transaction COMMITs; invalidation converges.
Assert:  DB independent read no longer returns public product.
         GET via cached service does not return v7.
         List/search pages no longer include P42 after convergence.
~~~

JUnit example:

~~~java
@Test
void committedDeleteCannotReturnCachedProduct() {
    fixture.insertAndCommit("t7", "P42", 100, 7);
    assertEquals(7, query.getProduct("t7", "P42").version());

    command.deleteProduct("t7", "P42");

    assertTrue(fixture.isDeletedInCommittedSource("t7", "P42"));
    assertThrows(ProductNotFoundException.class,
            () -> query.getProduct("t7", "P42"));
}
~~~

`fixture`, `query`, `command`, and `ProductNotFoundException` are illustrative collaborators, not JUnit APIs. The contract may return `Optional.empty()` or HTTP 404 instead of throwing; assert the real API behavior. Under eventual consistency, use **deadline-bounded polling** to measure stale duration since commit, rather than fixed sleep.

**DELETE rollback:** after a delete transaction rolls back, the source still holds P42 v7 and cached GET must return valid P42 v7. Early eviction can trigger an unnecessary MISS without necessarily returning wrong data if the loader reads committed state. If policy requires "rollback must not mutate cache state" to protect source load, assert eviction counts and hit/miss separately without confusing it with value correctness.

## 16. Testing INSERT Commits: Do Not Let Negative Caches Mask New Entities

Cache penetration protection may store "product does not exist":

~~~text
T0 GET P99 -> DB NOT_FOUND; negative cache entry created.
T1 INSERT P99 version=1 -> DB COMMIT.
T2 GET P99 -> negative cache HIT, wrongly returns NOT_FOUND.
~~~

Tests must **genuinely warm the negative entry** before creating the product; never test `evict` on a key that was never cached.

~~~java
@Test
void committedInsertInvalidatesNegativeEntry() {
    assertTrue(query.findProduct("t7", "P99").isEmpty());
    assertTrue(fixture.negativeCacheContains("t7", "P99"));

    command.createProduct("t7", "P99", 150);

    ProductSnapshot source =
            fixture.requireCommittedProduct("t7", "P99");
    ProductSnapshot actual =
            query.findProduct("t7", "P99").orElseThrow();
    assertEquals(source.version(), actual.version());
}
~~~

`NOT_FOUND` may be cached only after a **successful source answer**, never on a Redis/DB timeout. When INSERT rolls back, an uncommitted v1 must never be cached; the prior negative marker may remain valid. Extend tests to **empty search pages, counts, and facets**, as newly inserted records can appear in queries that previously excluded them.

## 17. Integration With Real Redis: Testcontainers and Spring Proxy

In-memory fake caches cannot validate serializers, TTL, Redis `DEL`, network faults, or physical keys. Use an **isolated** Redis via Testcontainers plus a test database to verify the real flow:

~~~java
@Testcontainers
@SpringBootTest
class RedisProductCacheIT {
    @Container
    static GenericContainer<?> redis =
            new GenericContainer<>(
                    DockerImageName.parse("redis:7-alpine"))
                    .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProps(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
                () -> redis.getMappedPort(6379));
    }

    @Autowired ProductCommandService command;
    @Autowired ProductQueryService query;

    @Test
    void commitThenReadReturnsUpdatedVersion() {
        // Warm DB version 7 and Redis cache via proxied query.
        // Call command.changePrice(...) so transaction COMMITs.
        // Observe invalidation or version policy per contract.
        // Assert independent source and query both reflect version 8.
    }
}
~~~

This example requires Testcontainers/JUnit 5, Spring Boot test, Redis client, test DB, and project fixtures. `redis:7-alpine` is an **illustrative** tag, not an endorsement of a specific current/production version; pin image versions per project. With customized Spring Boot/Spring Data Redis configs, verify connection properties **bind to the actual `RedisConnectionFactory`**.

Tests must verify:
- `CacheManager` uses the **Redis test container**, not an accidental `ConcurrentMapCache`.
- The physical key exists after warmup and disappears or becomes invalid per policy after commit.
- The Redis serializer works with `ProductSnapshot`.
- Two GET calls through the proxy bean produce a HIT without a second source load.
- Tenant and key schema are right; other tenants' keys remain untouched.
- Clean up DB/cache/test events between tests. **Never use production Redis** or `FLUSHALL` on a shared server.

## 18. Spring AOP and Key Factory: Test the Real Call Path

In Spring proxy mode, self-invocation can bypass `@Cacheable`/`@CacheEvict`:

~~~java
@Service
public class ProductFacade {
    public ProductSnapshot publicGet(String id) {
        return this.cachedGet(id); // May bypass the proxy.
    }

    @Cacheable(cacheNames = "productById", key = "#p0")
    public ProductSnapshot cachedGet(String id) {
        return repository.read(id);
    }
}
~~~

A unit test running `new ProductFacade()` does not test annotations. Inject `ProductQueryService` from `ApplicationContext`, invoke via the bean, and verify repository calls on first vs HIT calls. Separate command and query cache beans to avoid unintended self-invocation.

**Identical keys across GET and EVICT** is an invariant:

~~~java
public final class ProductCacheKeys {
    public String forProduct(String tenantRef, String productId) {
        return "product:v4:" + tenantRef + ":" + productId;
    }
}

@Cacheable(cacheNames = "productById",
    key = "@productCacheKeys.forProduct(#p0, #p1)")
public ProductSnapshot get(String tenantRef, String productId) {
    return repository.read(tenantRef, productId);
}

@CacheEvict(cacheNames = "productById",
    key = "@productCacheKeys.forProduct(#p0, #p1)")
public void evict(String tenantRef, String productId) {
    // Illustrative example; must be called at proper after-commit boundary.
}
~~~

Do not put sensitive `tenantRef` or raw PII directly into physical keys in production if policy forbids it; use opaque/HMAC identifiers per security contract. Above all, readers, writers, and evictors must share the exact **key factory, cache name, tenant scope, and version**.

Test:
1. Same tenant/product → identical key across GET and EVICT.
2. Different tenant, same `productId` → distinct keys.
3. Key schema v3/v4 during rolling deployments → no wrong reuse.
4. SpEL parameter positions `#p0`/`#p1` match reality.
5. Correct `CacheManager` backend when multiple managers exist.
6. `@CacheEvict` runs after real transaction commit, not merely after method return.

## 19. Late Loader: Deleted Yet v7 Gets Written Back

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant C as Redis
    participant DB as Database
    participant B as Writer B
    A->>C: GET key
    C-->>A: MISS
    A->>DB: SELECT P42 v7
    DB-->>A: v7
    Note over A: Reader A pauses before cache SET
    B->>DB: COMMIT P42 v8
    B->>C: DEL key
    C-->>B: ACK
    A->>C: SET key=v7
    Note over C: Stale v7 resurrects
~~~

Use `CountDownLatch`/barriers to enforce the exact ordering:

~~~java
CountDownLatch loaderReadV7 = new CountDownLatch(1);
CountDownLatch allowOldFill = new CountDownLatch(1);

// Hook inside Reader A's loader:
ProductSnapshot old = source.read("t7", "P42");
loaderReadV7.countDown();

if (!allowOldFill.await(3, TimeUnit.SECONDS)) {
    throw new AssertionError("Barrier timed out");
}
cache.put(cacheKey, old);
~~~

Test sequence: warm source v7 and cache MISS; start Reader A; wait for latch confirming v7 read; Writer B commits v8 and runs invalidation; release latch; GET after B must **not return out-of-contract v7**. Clean up executors and latches in `finally` so failed assertions never hang the suite.

When using `@Cacheable` with interceptor-managed fills, place the test hook right between **source read and cache publish** (via cache adapter/test double or async completion), rather than pausing before the method begins.

**Protections must be tested, not merely described:** versioned namespace `product:v8:id`, conditional CAS/fencing on cache PUT, or authoritative read/minimum version when required. A plain post-commit Redis `DEL` **cannot block** an old in-flight loader.

## 20. Version/Generation: Prevent Old Loaders From Polluting New Namespaces

Protocol:

~~~text
T0 activeGeneration(product:t7:P42) = g7.
T1 Reader A captures g7, loads v7, and pauses.
T2 Writer B COMMITs v8, publishes activeGeneration=g8.
T3 New reader selects key(g8), loads v8.
T4 Reader A PUTs v7 into key(g7), never touching key(g8).
~~~

Invariants to test:

- Reader captures generation **before querying the source**, and uses **that exact generation** when filling.
- Never fetch `g8` at PUT time and tag v7 under `g8`.
- Readers requiring minimum version (read-your-writes) never pick `g7` after `g8` is published.
- Out-of-order event `g7` never regresses `activeGeneration` from `g8`.
- Old `g7` entries are reclaimed by TTL/eviction without leaking capacity forever.
- The active version registry is sufficiently durable/reliable; **asynchronous Redis replication** alone does not guarantee monotonicity across failovers.
- With conditional writes, compare and put must be **atomic** on the authoritative backend/slot.

For list/search query caches, a **single product's** version cannot represent the whole dataset; use category/index generation, a dependency graph, or an explicit bounded stale window.

## 21. Multi-Instance: Redis L2 Evicted Yet Caffeine L1 Still Stale

Across two separate JVMs, deleting from Redis does not automatically clear local caches:

~~~text
JVM A Caffeine L1: P42 v7
JVM B Caffeine L1: P42 v7
Redis L2 shared:  P42 v7

Writer A COMMIT v8:
  Redis DEL P42.
  JVM A invalidates L1.
  JVM B still holds v7 until event/version arrives.
~~~

~~~mermaid
flowchart LR
    A["Spring A / Caffeine L1"] --> R[("Redis shared L2")]
    B["Spring B / Caffeine L1"] --> R
    W["Writer A COMMIT v8"] --> R
    W --> E["Version/event bus"]
    E --> A
    E --> B
~~~

A test sharing **one Caffeine instance** across A and B misses this bug. Use two independent `Cache` instances—ideally two Spring contexts/processes—sharing one Redis Testcontainer.

**Multi-instance matrix:**

1. Warm both A and B at v7; confirm both serve local HITs.
2. Commit v8 update on A, evicting Redis and A's L1.
3. Block event delivery to B; measure **how long B keeps serving v7** against the contract.
4. Deliver the event or feed B the new generation; B must stop serving v7.
5. Take B offline during event broadcast, then reconnect; TTL/version reconciliation must work.
6. Redis `DEL` times out on A: never assume the cluster is invalidated merely because the writer succeeded.
7. Rolling deployment with key schema v3/v4 must not mix cached representations.
8. If an HTTP CDN sits in front, test purge/`ETag`/`Cache-Control` **separately**; Redis `DEL` never clears edge caches.

`CompositeCacheManager` does not automatically implement read-through L1→L2 or multi-JVM invalidation. Tests must run against the **real multi-tier adapter**, measuring from source commit until the last stale version served.

## 22. Transactional Outbox: Testing Crash and Replay After Commit

DB commits and Redis invalidations do not share a default atomic transaction:

~~~text
T0 DB COMMIT product v8.
T1 Process crashes before Redis DEL.
T2 Redis still has v7; readers may HIT v7.
~~~

When the domain requires **never losing invalidation intent**, use a **transactional outbox**: update the entity and insert an outbox event **inside the same DB transaction**, then let a consumer update Redis.

~~~sql
BEGIN;
UPDATE products SET price_minor=120, version=8
 WHERE tenant_id='t7' AND id='P42';
INSERT INTO outbox(event_id, entity_id, version, event_type)
 VALUES('event-8','P42',8,'PRODUCT_CHANGED');
COMMIT;
~~~

This SQL is illustrative, not a production schema; design keys, tenant columns, transaction semantics, and idempotency accordingly.

**Successful commit tests:**

- Entity v8 and outbox record v8 commit together.
- Pause consumer, restart worker: event stays pending and can be replayed.
- Inject a single Redis `DEL` failure; the event must not be marked processed.
- Subsequent retry converges the cache; source remains v8.
- Duplicate event delivery does not regress cache or load wrong data.
- Measure delivery lag, pending count, retry attempts, and last stale served.

**Rollback tests:**

- Entity v8 update and outbox v8 roll back together.
- Database stays at v7; no v8 event is committed.
- Consumer must never emit invalidation/publish from a rolled-back transaction.
- Cached GET never returns uncommitted v8 data.

**Limitation:** an outbox persists sync intent, yet **does not guarantee all JVMs/CDNs stop serving v7 at the exact instant of DB COMMIT**. Immediate read-after-commit requires stronger protocols (version gates, authoritative reads, session minimum version) or a bounded stale contract.

## 23. Testing Duplicate and Out-of-Order Events

Two consecutive commits:

~~~text
Committed: v8, then v9.
Consumer receives event v9 first, v8 second.
~~~

If the consumer updates the cached value directly:

~~~text
SET cache=v9 (right).
SET cache=v8 (wrong: stale regression).
~~~

Illustrative JUnit:

~~~java
@Test
void olderEventMustNotRegressCacheVersion() {
    consumer.apply(event("t7", "P42", 9, 130));
    consumer.apply(event("t7", "P42", 8, 120));

    ProductSnapshot current = query.getProduct("t7", "P42");
    assertEquals(9, current.version());
}
~~~

`event` is a test fixture. If the consumer only runs `DEL`, a late older event can evict the freshly filled v9 entry: usually causing a MISS/source load, yet still risking races with older loaders. With generations, active generation **must never decrease from g9 to g8**.

Also test: event v9 delivered twice; two consumers running concurrently; timeout after Redis executes the command before returning ACK; dead-letter replay hours later; source version beating older events; and tenant `t8` with the same `productId` never getting evicted accidentally.

**Idempotent event handling** means reprocessing the same event never introduces unintended domain state changes. Meanwhile, **authorization** must still execute before cache HITs on permissioned paths; invalidation tests must not accidentally bypass security boundaries by calling repositories or cache adapters directly.

**Important:** `GET version; compare; SET` as two separate commands is **not atomic**. When correctness relies on fencing, write tests pausing between compare and `SET` to expose interleaving; use CAS/Lua scripts or an appropriate transaction protocol on the right Redis node/slot.

## 24. List/Search Invalidation: Test Queries That Previously Excluded the Entity

After an UPDATE:

~~~text
Before: P42 in category=office, price=100.
After:  P42 moved to category=books, price=250.
~~~

Affected results:

- Product detail P42.
- List for category **office** (P42 leaves).
- List for category **books** (P42 enters).
- Price ranges 0–150 and 200–300.
- Sorting by price/`updatedAt`, current page and neighboring pages.
- Total counts and facets by category/status/brand.
- Public search must not return draft/unpublished items.
- Search index membership/ranking and query generations.
- Negative/empty search pages that previously excluded P42.

**Invalidating only pages that previously contained P42 is incomplete**: queries that formerly omitted P42 may now need to include it after the update.

| Mutation | Cache to test | Oracle |
| --- | --- | --- |
| Category move | Old and new category lists | P42 leaves old, appears in new |
| Price change | Sorted pages 0/1 | Total order, no duplicates per snapshot contract |
| Unpublish | Public list/search | Never exposes draft |
| INSERT | Empty search | No negative cache hiding new result |
| DELETE | Facets/count | Counts match updated source |
| Relevance policy change | Ranked search pages | New policy key/namespace version |
| Index refresh lag | DB v8, index g7 | Never publish g8 key holding g7 results |

When using dataset/index generations, **publish the new active generation only after the corresponding representation/index is queryable**. Test delaying the index consumer and requesting a cache fill to catch premature generation bumps.

## 25. Rollback When Modifying Multiple Entities, Lists, and Counts

A transaction can modify multiple rows:

~~~text
BEGIN:
  P42 moved office -> books.
  P51 unpublished.
  Category counts updated.
ROLLBACK:
  P42 remains in office.
  P51 remains public.
  Counts return to prior values.
~~~

If cache `put`/invalidation runs mid-transaction, another reader may see **partial uncommitted results** or suffer mass MISSes before the DB is ready.

An integration test should:

1. Warm entity detail, category pages, counts, and facets from pre-transaction source state.
2. Start a write transaction, update multiple rows, and **pause before COMMIT** using a latch.
3. Read through the cache using an **independent reader connection/transaction**; uncommitted state must not leak per isolation contract.
4. Force ROLLBACK and verify the source kept P42/P51/counts intact.
5. Query every cache family again; never return mixed state from the failed transaction.
6. The batch's outbox record rolls back with the transaction; no new generation is published.
7. If `@CachePut` runs before commit, the test must catch the cached uncommitted value.
8. If early eviction only causes MISSes while the source returns right data, classify **performance** bugs separately from **data correctness** bugs.

**Isolation level matters:** under `READ COMMITTED`, other readers never see uncommitted writes; under snapshot isolation, a reader transaction may hold an older snapshot per contract. Tests must not read inside the writer's JPA persistence context, which corrupts the oracle.

## 26. Redis DEL/SET Timeouts: Testing Uncertain Outcomes

Two possibilities when `DEL` times out:

~~~text
A. DEL never reached Redis; key still exists.
B. DEL executed on Redis; ACK was lost and client timed out.
~~~

Similarly for `SET`: Redis may have stored the snapshot even though the client timed out.

| Injected fault | What to verify |
| --- | --- |
| Block before `DEL` | Post-commit retry/reconciliation exists; not marked done early |
| Lost ACK after `DEL` | Do not assume key remains; replay does not corrupt |
| Consumer dies before publish | Outbox stays pending |
| Lost ACK after `SET` | Retries include proper version/fencing |
| Redis failover loses unreplicated write | Source read/version never regresses |
| B misses L1 invalidation | TTL/version reconciliation per SLA |
| Network heals after partition | Backlog does not trigger retry storm or stale regression |

A Redis timeout **is not a MISS**. Tests must check `CacheErrorHandler` or adapter fallback: on Redis errors, source reads run under bulkhead/rate limits per SLO, and **DB errors are never cached as `NOT_FOUND`**.

A replayed `DEL` arriving late can evict a freshly populated value—not necessarily wrong data, yet causing MISSes/stampedes. If the contract forbids that, use versioned namespaces or conditional invalidation. Measure **source QPS, retry amplification, p95/p99, and stale-read lag** alongside per-command outcomes.

## 27. Negative Cache and Bidirectional DELETE/INSERT

| Initial entry | Mutation | DB after transaction | Cache path must yield |
| --- | --- | --- | --- |
| Positive P42 v7 | DELETE commit | P42 gone | Must not return v7 |
| Positive P42 v7 | DELETE rollback | P42 v7 remains | Returns valid v7 |
| Negative P99 | INSERT commit | P99 v1 exists | Must not return stale `NOT_FOUND` |
| Negative P99 | INSERT rollback | P99 still absent | Must not cache positive v1 |
| Positive P42 v7 | UPDATE commit v8 | P42 v8 | Must not return v7 beyond SLA |
| Positive P42 v7 | UPDATE rollback | P42 v7 | Must not return uncommitted v8 |
| Denied User A | Permission policy changes | Access scope changed | Never reuse A's negative for User B |

**Distinguish Redis nil, Spring cached null, and negative markers.** With Spring `Cache.get(key)`, a non-null `ValueWrapper` can wrap a valid cached null; a null wrapper itself denotes a MISS in that API. Never turn Redis `ERROR` or DB timeout into a negative result.

Another key race:

~~~text
T0 Reader A loads NOT_FOUND from DB, pauses before cache fill.
T1 Writer INSERTs P99 v1, COMMITs, and evicts negative key.
T2 Reader A resumes, writes NOT_FOUND into cache after eviction.
~~~

Repeat the **late-loader** test for both **positive** and **negative** values. Where an endpoint exposes account existence, negative caching must also respect user-enumeration defenses, permissions, and dedicated retention.

## 28. Testing TTL and Stale Budgets Does Not Replace Transaction Tests

Some systems intentionally tolerate eventual consistency within a window, e.g., public catalog staleness ≤ 30 seconds. Tests then measure:

$$
T_{\mathrm{observedStaleness}}=
T_{\mathrm{lastObservedStale}}-T_{\mathrm{sourceCommit}}.
$$

Probing every 5 seconds has **limited resolution**; you cannot prove zero staleness between probes. Across multi-JVM/CDN pipelines, probe across regions or verify authoritative watermarks/active generations.

Test suite practices:

- Use Caffeine fake clock/ticker to drive `expireAfterWrite` without sleeping.
- Run Redis TTL against test containers; use deadline-bounded polling instead of single-millisecond assertions.
- After UPDATE commit, stale loaders must never extend v7's TTL indefinitely.
- Evaluate L1 TTL, L2 TTL, and CDN `Cache-Control` **across the whole chain**; never treat Redis TTL as the entire system's bound.
- Redis outage → cache `ERROR` distinct from `MISS`, fallback bounded by rate limit/bulkhead.
- DB/search timeouts never become `NOT_FOUND`.
- After failover, stale Redis L2 copies must not be promoted into Caffeine L1 if policy forbids it.
- Synchronized hot-key expiry → test stampede defenses (coalescing, jitter, source QPS).

TTL **does not protect against transaction rollbacks**: it merely ages out entries and never makes uncommitted data valid.

## 29. Choosing Concurrency Control Tools for Non-Flaky Tests

| Tool | When to use | Pitfall to avoid |
| --- | --- | --- |
| `CountDownLatch` | Pause reader/writer at exact points | Missing timeouts; hanging tests forever |
| `CyclicBarrier` | Coordinate threads reaching a barrier together | Leaving broken barriers uncleaned |
| `CompletableFuture` | Async loaders/consumers and deadline joins | Unbounded `join()`; unclosed executors |
| Fake Caffeine Ticker | Testing JVM-local TTL/age | Confusing fake time with DB/network time |
| Test Clock/Instant | Testing `now`/generation policy | Unstable wall-clock assertions |
| `TransactionTemplate` | Explicit commit/rollback control | Outer test transactions masking commits |
| `TestTransaction` | Managing Spring Test transaction lifecycle | Not knowing whether a transaction is active |
| Testcontainers Redis | Real Redis GET/SET/DEL/TTL/serializers | Shared Redis or missing cleanup |
| Network fault proxy | Timeouts/dropped connections/ACK loss | Confusing `RST` with silent timeouts |
| Embedded/test DB | Deterministic fixtures | Test DB isolation differing from production |
| Observability probes | Tracking stale/read versions over time | Over-claiming beyond probe resolution |

Example concurrency test with explicit deadlines:

~~~java
Future<ProductSnapshot> reader = executor.submit(
        () -> query.getProduct("t7", "P42"));
assertTrue(loaderReadV7.await(3, TimeUnit.SECONDS));

command.changePrice("t7", "P42", 120);

allowOldFill.countDown();
ProductSnapshot result = reader.get(3, TimeUnit.SECONDS);
assertNotNull(result);
~~~

This snippet is only the **coordination skeleton**, omitting the pause inside the real cache PUT. Reader A's `result` may legitimately be v7 if it read before commit, depending on contract; correctness assertions should focus on **a fresh GET after B commits**, rather than forcing A to return v8 for an operation started before B wrote.

Use `try/finally` to release latches and shut down executors even on test failure; never use random sleeps or unbounded `await()` in CI.

### Writing an Accurate Oracle

An oracle must query an **independent DB/source transaction after commit** and track source versions, never reading expected state from the cache under test. For lists/searches, compare **membership, sort order, paging metadata, permission scope, and source/index generation** per contract.

## 30. Minimum Pre-Release Integration Test Matrix

A suite should span **all three axes**: business operation, transaction outcome, and environment/failure mode.

| Case | Source state | Prior cache | Action | Key assertion |
| --- | --- | --- | --- | --- |
| U1 | P42 v7 | Positive v7 | UPDATE v8 COMMIT | GET after convergence no longer returns v7 |
| U2 | P42 v7 | Positive v7 | UPDATE v8 ROLLBACK | DB v7, cache never serves v8 |
| D1 | P42 v7 | Positive v7 | DELETE COMMIT | GET `NOT_FOUND`, lists exclude P42 |
| D2 | P42 v7 | Positive v7 | DELETE ROLLBACK | DB/GET still return v7 |
| C1 | P99 absent | Negative | INSERT COMMIT v1 | GET returns v1, no negative HIT |
| C2 | P99 absent | Negative | INSERT ROLLBACK | DB still absent, no positive v1 |
| R1 | P42 v7 | MISS, loader pending v7 | UPDATE COMMIT v8, late loader fill | GET after B never regresses to v7 |
| R2 | P99 absent | Pending negative load | INSERT v1, late negative fill | GET after B returns no fake `NOT_FOUND` |
| M1 | P42 v7 | L1 A/B and Redis v7 | UPDATE COMMIT on A | B converges within SLA |
| E1 | P42 v7 | Redis v7 | Event lost/retried | Outbox durable, cache converges |
| E2 | P42 v7 | Redis v7 | v9 event arrives before v8 | Version never regresses |
| F1 | P42 v7 | Redis v7 | `DEL` timeout after ACK loss | Retry/reconcile leaves right state |
| F2 | P42 v7 | Redis down | UPDATE COMMIT v8 | Bounded fallback, no wrong permissions |
| Q1 | Product changes category | Hot list+facets | UPDATE COMMIT | Old/new lists and counts accurate |
| Q2 | Index g7 | Search page g7 | Slow g8 publish | Never cache g7 under key g8 |
| S1 | Tenants t7/t8 | Same `productId` | t7 UPDATE/DELETE | Never evict or HIT t8 data |
| P1 | Role editor | Cached draft | Revoke permission | Never serve draft per policy |
| T1 | P42 v7 | Short TTL | UPDATE COMMIT | Stale window stays within contract |

**Two assertion layers:**

- **Technical:** real transaction commit/rollback, eviction events/Redis commands, key version/TTL/serializer, retry counts.
- **User/source:** response version, tenant, membership/sort, zero uncommitted values, stale interval within contract, source QPS within budget.

If U1 passes while R1 fails, the system still fails a strong contract on new GETs. Hence **happy-path tests alone are insufficient**.

## 31. Observability and Metrics Verifying Invalidation

An invalidation event should carry non-sensitive operational metadata:

~~~text
eventType=PRODUCT_CHANGED
cacheFamily=productById
sourceVersion=8
decision=INVALIDATE
deliveryAttempt=2
outcome=SUCCESS
~~~

**Do not put raw tokens, emails, sensitive cache keys, or individual `productId`s into metric labels.** Aggregate by event/cache family, error class, region, and policy version. With permissioned, sampled tracing, an opaque correlation ID can link source transactions to consumers.

| Metric | Why needed? |
| --- | --- |
| `cache_invalidation_total{outcome=...}` | Counts successes/failures/retries |
| `cache_invalidation_duration` | Measures `DEL`/evict operation latency |
| `outbox_pending` | Undelivered events |
| `outbox_delivery_lag` | Lag from commit to processing |
| `stale_read_total` | Stale reads detected by samples/probes |
| `cache_version_mismatch_total` | Cached values differing from source/version |
| `source_load_total` | Source load triggered by invalidation MISSes |
| `cache_hit_miss_error_total` | Distinguishes cold caches from Redis errors |
| `l1_invalidation_lag` | Multi-JVM local cache convergence |
| `redis_error_total` | Failover/timeout/serialization failures |
| `cache_eviction_count` | Capacity pressure impacting HITs |
| `http_request_p95_p99` | User-facing latency impact during changes |

**Do not equate Redis `DEL` latency with total consistency lag.** When business requires every new read after commit to see the new version, verify the post-commit GET path; for eventual consistency, measure source commit → last stale response observed (within probe resolution).

During tests, assert **counters increment accurately** on COMMIT/ROLLBACK scenarios and zero invalidation events fire on rolled-back transactions—do not rely on glancing at dashboards.

## 32. Case Study: Price PATCH Succeeds Yet Cache Still Returns Old Price

A catalog system uses Spring Boot, Redis L2, and Caffeine L1 across 8 replicas. DB is the source of truth; search listing pages are indexed asynchronously.

**Observed incident:**

~~~text
T0 GET P42 on JVM B -> Caffeine HIT price=100,v7.
T1 Admin PATCH P42 -> DB COMMIT price=120,v8.
T2 JVM A calls Redis DEL P42 -> ACK.
T3 JVM A invalidates local Caffeine P42.
T4 JVM B has not received event -> GET P42 still price=100,v7.
T5 Search loader on JVM C reads index g7 before g8 publishes.
T6 Loader writes old search page into Redis after a DEL.
~~~

A naive `assert(redis.get(key) == null)` at T3 passes while users on JVM B still see v7 and the search page on JVM C "resurrects".

**Test and remediation plan:**

1. Run **2+ JVM cache instances**, Redis Testcontainers, and a test DB, warming v7 on both A and B.
2. Add `ProductSnapshot.version` and query `indexGeneration` for a clear oracle.
3. PATCH through the real Spring proxy; confirm DB COMMIT v8 via an independent connection.
4. Block event delivery to JVM B; measure B's stale duration against the contract. Never mistake Redis `DEL` ACK for cluster-wide convergence.
5. Add a version registry or reliable invalidation fanout, then test B reconnecting after missing events.
6. Pause reader C right **after reading g7 and before PUT**; publish g8; release loader and ensure g7 is not written to `g8` namespace.
7. For lists/searches, test pages P42 enters and exits, counts/facets, and index publish lag.
8. Add an outbox so invalidation intent survives post-commit crashes.
9. Test PATCH rollback: produces no v8 product or v8 event; GET continues returning v7.
10. Inject Redis `DEL` timeout/ACK loss; classify as `UNKNOWN` rather than assuming the command never ran.
11. Measure source QPS, cache HIT/MISS, invalidation lag, and HTTP p95/p99 across test/failure windows.
12. Canary on real traffic after completing tests; never treat a single test run as proof of zero bugs.

**Takeaway:** invalidation correctness is an **end-to-end property spanning transactions, cache tiers, indices, and read paths**. A single successful `Cache.evict()` call is only one small signal.

## 33. Anti-Patterns When Writing Cache Invalidation Tests

| Anti-pattern | Test blind spot | Replacement |
| --- | --- | --- |
| Asserting only `evict(key)` was called | Unknown if transaction committed or readers still HIT stale | Assert source + cached GET after commit |
| Putting `@Transactional` on tests and asserting `AFTER_COMMIT` | Outer transaction usually has not committed | `TransactionTemplate`/`TestTransaction` per lifecycle |
| Using `ConcurrentMapCache` only | Misses Redis serialization/network/failover | Redis Testcontainers integration |
| Testing only one Caffeine instance | Misses stale L1 on other JVMs | Two contexts/instances |
| Testing UPDATE happy path only | Misses DELETE, INSERT, negative cache, rollback | Operations × outcomes matrix |
| Using `sleep(500)` to simulate races | Flaky, no guaranteed interleaving | Latches/barriers/controllable hooks |
| Asserting only Redis key absence | Key may be wrong or L1 still stale | Assert physical keys and responses |
| Rollback tests using `assertThrows` only | Exception might be caught and transaction committed | Independent DB read post-transaction |
| Assuming `beforeInvocation=false` equals after commit | AOP advice ordering differs from transaction boundary | Verify commit-time behavior |
| Assuming `AFTER_COMMIT` events are durable | Crashes can lose in-memory events | Outbox/replay tests |
| Letting old events overwrite newer cache | Source regression on out-of-order delivery | Atomic version fence |
| Deleting entity key without lists | Lists/facets stay stale | Dependency/index generation tests |
| Treating negative cache as Redis nil | Conflates `NOT_FOUND`/`ERROR` | Explicit negative markers/source outcomes |
| Relying on TTL to prove rollback safety | Uncommitted values can still be cached | Verify uncommitted state never leaks |
| Testing a single tenant | Can mix or evict wrong scope | Cross-tenant isolation |
| Source oracle shares writer's transaction | Sees uncommitted state | Independent transaction/connection |
| Counting Redis timeout as `MISS` | Masks errors and source overload | `ERROR` outcomes/fault injection |
| Not cleaning test Redis/Caffeine | Order-dependent/flaky tests | Namespace/fixture cleanup |
| Ignoring source QPS/latency metrics | Correct invalidation still causes stampede | Monitor p95/p99 and source load |
| Testing rollback with hardcoded key differing from factory | Misses key mismatch | Use real factory, verify physical key |

## 34. Completion Checklist Before Handing Off the Test Suite

~~~yaml
# Illustrative architecture checklist, not runnable Spring configuration.
service: DATA_CACHING
chapter: Testing
topic: Testing Invalidation After Writes, Deletes, and Rollbacks
contract:
  consistency: declared-per-use-case
  allowedStaleWindow: defined
  readYourWrites: explicit-when-required
  sourceOfTruth: database-or-authoritative-service
fixtures:
  tenantIsolation: yes
  entityVersion: monotonic
  positiveAndNegativeCache: warm-before-mutation
  independentSourceOracle: required
transactions:
  commitActuallyOccursInTest: yes
  rollbackVerifiedFromIndependentRead: yes
  postCommitEvictionBoundary: verified
  afterCommitEventDelivery: tested
operations:
  - update-commit-rollback
  - delete-commit-rollback
  - insert-commit-rollback
  - permission-revocation
  - list-search-membership
  - count-facets
concurrency:
  lateLoader: controlled-by-latches
  oldEventReplay: tested
  duplicateOutOfOrderDelivery: tested
  versionCompare: atomic-if-used
distributed:
  redisPhysicalKeys: tested
  caffeineTwoJvms: tested
  missedInvalidation: recovery-tested
  outboxCrashRetry: if-required
resilience:
  redisDelSetUnknownOutcome: tested
  sourceFallback: bounded
  ttl: not-substitute-for-commit-correctness
observability:
  - source-and-cache-version
  - invalidation-success-failure
  - delivery-and-stale-lag
  - source-qps
  - api-p95-p99
privacy:
  noRawKeyOrPersonalLabels: yes
validation:
  - deterministic-and-cleanup-safe
  - no-SLEEP-based-concurrency-asserts
  - no-uncommitted-data-on-read
  - no-stale-revival-after-commit
~~~

Verification questions:
1. Which contract applies: read-after-commit, read-your-writes, or eventual with SLA?
2. Are cache keys and cache names identical across GET, PUT, and EVICT?
3. Did the test source genuinely commit, or is it inside a JUnit/Spring Test `@Transactional`?
4. Was rollback verified via an **independent source read**, or only by an exception?
5. Are Redis/Caffeine/HTTP caches tested across the exact layers running in production?
6. Are two L1 JVMs tested, including one missing an invalidation event?
7. Are both positive and negative caches tested after INSERT/DELETE?
8. Are pending loaders paused before `SET` and out-of-order events tested?
9. Are outbox retry/replay/crash scenarios tested if the architecture requires durable delivery?
10. Are price/category/status changes tested against lists/searches/`totalCount`/facets?
11. Does every test have bounded timeouts/latch cleanup so CI never hangs?
12. Under Redis outages, is cache `ERROR` distinct from `MISS` with budgeted source fallbacks?
13. After updates, are source versions/generations reconciled against cached reads?
14. Do metrics track stale lag, invalidation errors, source QPS, and HTTP p99?
15. Are cross-tenant/permission isolation tests in place so invalidation never leaks data?
16. What does the test assert **users actually see**, beyond commands and counters?

## 35. Self-Check Questions

1. Why is a test verifying only that `Cache.evict(key)` was called insufficient to prove correct invalidation?
2. How does `@CacheEvict(beforeInvocation=false)` differ from `@TransactionalEventListener(AFTER_COMMIT)`?
3. Why can a `@Transactional` Spring test prevent an `AFTER_COMMIT` listener from running by assertion time?
4. How do you verify an UPDATE transaction truly rolled back rather than merely throwing an exception?
5. What versions must be asserted across DB, Redis, and HTTP GET after an UPDATE v7→v8 commit?
6. How must cached GET differ between DELETE commit and DELETE rollback?
7. Under what scenario can a new INSERT be masked by a negative cache?
8. Why can a negative loader starting before INSERT commit cause `NOT_FOUND` after commit?
9. Can `beforeInvocation=true` cause a cache MISS even when the DB rolls back?
10. Name at least three bugs that `ConcurrentMapCache` cannot detect.
11. Why must tests call a Spring bean via proxy rather than `this.cachedGet()`?
12. What risks arise when `@Cacheable` and `@CacheEvict` use different key factories?
13. Why does a Redis `DEL` ACK not prove all JVMs' Caffeine L1 cleared?
14. How do you test a JVM missing an invalidation event while offline?
15. What is the step sequence in a late-loader race?
16. Which approaches protect a v8 cache against a late v7 loader: generation keys or conditional version publishing?
17. Why does a single product's source version not represent an entire search query result?
18. What does a DB outbox provide when a process crashes right after commit?
19. Does an outbox automatically deliver immediate read-after-commit across all JVMs?
20. If event v9 arrives before v8, what should the test assert about the active version?
21. Is retrying Redis `SET` after a timeout always safe?
22. How can `DEL` replay hurt performance even without returning wrong values?
23. When a product moves from `office` to `books`, why invalidate both category scopes?
24. In a price-sorted list, is deleting only the page that used to contain the product sufficient?
25. If the search index is still at g7, why must active generation g8 not be published early?
26. Why must the source oracle use a separate connection/transaction from the writer?
27. Why is `CountDownLatch` better than sleep for race tests?
28. How do a fake Caffeine `Ticker` and a Redis TTL test container differ?
29. When Redis is unavailable, what bounds must source fallback enforce to avoid cache stampedes?
30. How do you distinguish correctness bugs from hit-rate drops caused by early eviction on rollback?
31. Design a test for permission revocation while a user still holds a cache entry from an older role.
32. Which test proves a previously empty query sees a newly inserted product?
33. If the system only promises staleness ≤ 30s, from which instant and at what probe resolution should staleness be measured?
34. In the two-JVM case study, explain why GET from JVM B stays stale despite Redis `DEL`.
35. Draft a test plan covering happy path, rollback, races, distributed failures, and observability for a `ProductService`.

## 36. Conclusion: Testing What Readers Observe Across Transaction Boundaries

**Testing invalidation after writes, deletes, and rollbacks** verifies correctness across transactions, key identity, cache tiers, event delivery, and real read paths. **UPDATE/DELETE/INSERT commits** must converge cached results per contract; **rollbacks** must never leak uncommitted state; negative caches, lists/searches, and permission scopes must all be tested. Completing `@CacheEvict` does not imply a consistent transaction across DB, Redis, Caffeine, and CDNs.

In **DATA_CACHING**, combine unit tests for invalidation decisions, Spring integration tests for commit/rollback and AOP, Redis Testcontainers for physical cache operations, multi-instance tests for Caffeine L1, latch/barrier tests for stale loaders, outbox/retry tests for delivery, and version/generation source oracles. Measure **stale-read lag, source QPS, hit/miss/error, p95/p99, eviction, and memory** to see whether correct invalidation slows or overloads the system.

**A trustworthy cache test suite does not merely confirm a delete call occurred; it proves every new read under the contract observes valid committed source state, never sees rolled-back changes, and is never resurrected with stale data by races or distributed failures.**

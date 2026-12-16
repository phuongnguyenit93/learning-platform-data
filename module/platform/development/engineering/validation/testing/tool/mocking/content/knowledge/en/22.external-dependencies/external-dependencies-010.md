# Testing Caches and the Limits of Stateless Mocks

## 1. The Problem: Caching Reduces Queries but Introduces State

In a Java application, a service may read product data from a repository or external API and store the result in a **cache** for subsequent calls. A familiar pattern is **cache-aside**:

~~~text
                       Real ProductService
                              |
                              v
                       Cache.get(key)
                         /        \
                     HIT          MISS
                      |             |
                      v             v
                Return data     Store.findById(key)
                                    |
                             Data found?
                              /           \
                            Yes            No
                             |              |
                       Cache.put(key)    Report not found
                             |
                         Return data
~~~

When a product is updated, the service can **evict the cache entry** so the next read fetches fresh data from the source:

~~~text
Store.save(new product) succeeds
               |
               v
         Cache.evict(key)
               |
               v
       Next read: cache miss
~~~

With Mockito, it is easy to write `when(cache.get("P-1")).thenReturn(...)` and then `verify(cache).put(...)`. However, a **regular mock has no built-in cache storage**: calling `put` on the mock does not make `get` return the stored value, and `evict` does not remove a previously stubbed value.

That is a central learning boundary in the **External Dependencies** chapter: unit tests with mocks excel at verifying a service's **decisions and interactions**, whereas testing **cache state, TTL, eviction, concurrency, and distributed consistency** requires different techniques and test levels.

Lesson goals:

- Test **cache hit**, **cache miss**, **not found**, and **cache eviction after update** branches individually.
- Understand why `verify(cache).put(...)` does not prove the next read will be a cache hit.
- Distinguish a **stateless mock/stub** from an **in-memory stateful fake cache**.
- Use `ArgumentCaptor` or selective `verify` to check payloads and genuinely important business ordering.
- Recognize the limits of unit tests regarding TTL, stale data, cache stampedes, Redis outages, and concurrency.
- Know when to use integration tests with a real cache, controlled clocks, and multiple clients.

## 2. Defining the Test Contract Before Writing Mockito

Suppose `ProductService` has two operations:

**Read product – `getById(id)`:**

1. Blank or `null` ID → reject before touching cache or repository.
2. `cache.get(id)` returns `Optional.of(product)` → return the product immediately without calling the repository.
3. Cache miss → call `store.findById(id)`. If found, call `cache.put(id, product)` and return the product.
4. Cache miss and store does not find it → throw `ProductNotFoundException`; do not put fake data into the cache.

**Update price – `updatePrice(id, newPrice)`:**

1. Invalid ID or non-positive price → reject before I/O.
2. Look up current product, create updated version, and call `store.save(updated)`.
3. **Only after `save` returns successfully**, call `cache.evict(id)` so the next read can fetch fresh data.
4. If `save` throws an exception, do not evict the cache and propagate the error to the caller in this illustrative contract.

| Scenario | Result to Assert | Interactions Worth Verifying |
| --- | --- | --- |
| Cache hit | Returns the cached product. | Does not query repository; does not re-write cache. |
| Cache miss, store has data | Returns the found product. | One store read and `put` with right key/payload. |
| Cache miss, store empty | Throws not-found error. | Does not `put` nonexistent data. |
| Update succeeds | Returns saved product. | Writes store first, then `evict`s corresponding key. |
| Save fails | Throws the right exception. | Does not `evict` when `save` has not succeeded. |
| Repeated read | Queries store only once **if cache holds state**. | Use a stateful fake cache or integration test. |

This is an **illustrative contract**, not a mandatory rule for all systems. Some products require write-through, write-behind, refresh-ahead, negative caching, or updating the cache directly after save. Pick a strategy consistent with business requirements rather than verifying every cache operation out of habit.

## 3. Why Does a Mockito Mock Not Remember `put` Automatically?

Example:

~~~java
ProductCache cache = mock(ProductCache.class);
Product product = new Product("P-1", "Bàn phím", 250_000L);

when(cache.get("P-1")).thenReturn(Optional.empty());

cache.put("P-1", product);
assertEquals(Optional.empty(), cache.get("P-1"));
~~~

`ProductCache` and `Product` will be defined in the complete example below. Here `cache.put(...)` is a **call to a mock**. Mockito records the invocation, yet **writes nothing into an internal map**, because `ProductCache` is an interface and the test configured no stateful behavior on the mock.

`cache.get("P-1")` still matches the stub returning `Optional.empty()`. Even without stubbing `get`, Mockito supplies a default answer for `Optional`, such as `Optional.empty()`; neither means a real cache is empty.

Three concepts to separate clearly:

| Operation in Test | What Happens on Default Mock | What Does **Not** Happen Automatically |
| --- | --- | --- |
| `when(cache.get(k)).thenReturn(v)` | Configures response for matching calls. | Does not create a real cache entry. |
| `cache.put(k, value)` | Mockito records one invocation. | Does not make `get(k)` switch to returning `value`. |
| `cache.evict(k)` | Mockito records one invocation. | Does not erase or alter existing stubbing. |
| `verify(cache).put(k, value)` | Confirms the call occurred. | Does not prove data was stored, has a TTL, or is visible to other processes. |

**Conclusion:** tests using pure mocks should be named like "service requests caching with right payload," not "cache saved successfully and next read hits" if there is no real state to observe.

## 4. Complete Java 17, JUnit 5, and Mockito Example

We build `ProductService` with two dependencies:

- `ProductStore` – source of truth, mocked in unit tests.
- `ProductCache` – either a stateless mock or a stateful fake `MapProductCache` in RAM.

`Product` is an immutable Java `record` so value comparisons stay readable and tests cannot be affected by shared mutation from multiple places.

### 4.1. Test Dependencies

In a Maven project with a test runner supporting JUnit Jupiter, example versions can be declared as:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-junit-jupiter</artifactId>
    <version>5.15.2</version>
    <scope>test</scope>
</dependency>
~~~

Version numbers are **pinned examples**, not claims about the latest releases. The Java file below needs no Spring, Redis, database, or real network.

### 4.2. Self-Contained Test File

Create `src/test/java/demo/ProductCacheBehaviorTest.java`:

~~~java
package demo;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class ProductCacheBehaviorTest {

    record Product(String id, String title, long priceCents) {}

    interface ProductStore {
        Optional<Product> findById(String id);
        Product save(Product product);
    }

    interface ProductCache {
        Optional<Product> get(String id);
        void put(String id, Product product);
        void evict(String id);
    }

    static final class ProductNotFoundException
            extends RuntimeException {
        ProductNotFoundException(String id) {
            super("Không tìm thấy sản phẩm: " + id);
        }
    }

    // Real subject under test.
    static final class ProductService {
        private final ProductStore store;
        private final ProductCache cache;

        ProductService(ProductStore store, ProductCache cache) {
            this.store = store;
            this.cache = cache;
        }

        Product getById(String id) {
            validateId(id);

            Optional<Product> cached = cache.get(id);
            if (cached.isPresent()) {
                return cached.get();
            }

            Product fromStore = store.findById(id)
                .orElseThrow(() -> new ProductNotFoundException(id));

            cache.put(id, fromStore);
            return fromStore;
        }

        Product updatePrice(String id, long newPriceCents) {
            validateId(id);
            if (newPriceCents <= 0L) {
                throw new IllegalArgumentException(
                    "Giá phải dương");
            }

            Product old = store.findById(id)
                .orElseThrow(() -> new ProductNotFoundException(id));
            Product changed =
                new Product(id, old.title(), newPriceCents);

            Product saved = store.save(changed);
            cache.evict(id);
            return saved;
        }

        private static void validateId(String id) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException(
                    "ID sản phẩm không hợp lệ");
            }
        }
    }

    // Fake actually retains state; does not simulate TTL or transactions.
    static final class MapProductCache implements ProductCache {
        private final Map<String, Product> entries = new HashMap<>();

        @Override
        public Optional<Product> get(String id) {
            return Optional.ofNullable(entries.get(id));
        }

        @Override
        public void put(String id, Product product) {
            entries.put(id, product);
        }

        @Override
        public void evict(String id) {
            entries.remove(id);
        }

        boolean contains(String id) {
            return entries.containsKey(id);
        }
    }

    @Mock
    ProductStore store;

    @Mock
    ProductCache cache;

    ProductService service;

    @BeforeEach
    void setUp() {
        // Instantiate only the real service; no broad stubbing across tests.
        service = new ProductService(store, cache);
    }

    @Test
    void cacheHitDoesNotQuerySource() {
        Product cached =
            new Product("P-1", "Bàn phím", 250_000L);
        when(cache.get("P-1")).thenReturn(Optional.of(cached));

        assertEquals(cached, service.getById("P-1"));

        verify(cache).get("P-1");
        verifyNoInteractions(store);
        verify(cache, never())
            .put(anyString(), any(Product.class));
    }

    @Test
    void cacheMissLoadsAndRequestsCaching() {
        Product found =
            new Product("P-2", "Chuột", 180_000L);
        when(cache.get("P-2")).thenReturn(Optional.empty());
        when(store.findById("P-2"))
            .thenReturn(Optional.of(found));

        Product actual = service.getById("P-2");

        assertEquals(found, actual);
        verify(store).findById("P-2");

        ArgumentCaptor<Product> cachedValue =
            ArgumentCaptor.forClass(Product.class);
        verify(cache).put(eq("P-2"), cachedValue.capture());
        assertEquals(found, cachedValue.getValue());

        // Only verifies put was REQUESTED, not that put persisted durably.
    }

    @Test
    void missingProductIsNotCached() {
        when(cache.get("P-404")).thenReturn(Optional.empty());
        when(store.findById("P-404"))
            .thenReturn(Optional.empty());

        ProductNotFoundException failure = assertThrows(
            ProductNotFoundException.class,
            () -> service.getById("P-404"));

        assertEquals(
            "Không tìm thấy sản phẩm: P-404",
            failure.getMessage());
        verify(cache, never())
            .put(anyString(), any(Product.class));
    }

    @Test
    void successfulSaveRequestsEvictionAfterSave() {
        Product old =
            new Product("P-4", "Tai nghe", 350_000L);
        Product changed =
            new Product("P-4", "Tai nghe", 390_000L);

        when(store.findById("P-4"))
            .thenReturn(Optional.of(old));
        when(store.save(changed)).thenReturn(changed);

        Product saved = service.updatePrice("P-4", 390_000L);

        assertEquals(changed, saved);
        InOrder sequence = inOrder(store, cache);
        sequence.verify(store).save(changed);
        sequence.verify(cache).evict("P-4");

        // InOrder protects only the order required by the contract.
    }

    @Test
    void failedSaveDoesNotEvictExistingEntry() {
        Product old =
            new Product("P-5", "Màn hình", 2_000_000L);
        Product changed =
            new Product("P-5", "Màn hình", 1_900_000L);

        when(store.findById("P-5"))
            .thenReturn(Optional.of(old));
        when(store.save(changed))
            .thenThrow(new IllegalStateException(
                "database unavailable"));

        IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> service.updatePrice("P-5", 1_900_000L));

        assertEquals("database unavailable", error.getMessage());
        verifyNoInteractions(cache);
    }

    @Test
    void plainMockDoesNotRememberPutAcrossReads() {
        Product found =
            new Product("P-6", "Loa", 780_000L);

        // Stub keeps returning miss for EVERY matching call.
        when(cache.get("P-6"))
            .thenReturn(Optional.empty());
        when(store.findById("P-6"))
            .thenReturn(Optional.of(found));

        assertEquals(found, service.getById("P-6"));
        assertEquals(found, service.getById("P-6"));

        verify(store, times(2)).findById("P-6");
        verify(cache, times(2)).put("P-6", found);

        // Do not conclude ProductService is buggy just because the mock
        // does not turn get from miss to hit after put.
    }

    @Test
    void statefulFakeRemembersPutAndAvoidsSecondRead() {
        Product found =
            new Product("P-7", "Webcam", 950_000L);
        MapProductCache fakeCache = new MapProductCache();
        ProductService withFake =
            new ProductService(store, fakeCache);

        when(store.findById("P-7"))
            .thenReturn(Optional.of(found));

        assertEquals(found, withFake.getById("P-7"));
        assertTrue(fakeCache.contains("P-7"));
        assertEquals(found, withFake.getById("P-7"));

        verify(store, times(1)).findById("P-7");
    }

    @Test
    void statefulFakeEvictsAndReloadsUpdatedProduct() {
        Product before =
            new Product("P-8", "Máy ảnh", 4_000_000L);
        Product after =
            new Product("P-8", "Máy ảnh", 3_800_000L);
        MapProductCache fakeCache = new MapProductCache();
        ProductService withFake =
            new ProductService(store, fakeCache);

        // Call 1: initial load; Call 2: update reads old copy;
        // Call 3: after evict, loads updated copy.
        when(store.findById("P-8")).thenReturn(
            Optional.of(before),
            Optional.of(before),
            Optional.of(after));
        when(store.save(after)).thenReturn(after);

        assertEquals(before, withFake.getById("P-8"));
        assertTrue(fakeCache.contains("P-8"));

        assertEquals(after, withFake.updatePrice(
            "P-8", 3_800_000L));
        assertFalse(fakeCache.contains("P-8"));

        assertEquals(after, withFake.getById("P-8"));
        assertTrue(fakeCache.contains("P-8"));

        verify(store, times(3)).findById("P-8");
        verify(store).save(after);
    }

    @Test
    void invalidInputDoesNotContactExternalDependencies() {
        assertThrows(IllegalArgumentException.class,
            () -> service.getById(" "));
        assertThrows(IllegalArgumentException.class,
            () -> service.updatePrice("P-9", 0L));

        verifyNoInteractions(cache, store);
    }
}
~~~

In the example, there are **nine independent tests**. `MockitoExtension` re-initializes mocks per test; `@BeforeEach` constructs only the service without stubbing shared values for unneeded branches. The two stateful tests use a **stateful fake cache** while still mocking the data source, so zero external storage connections occur.

Run in a Maven project with Surefire configured for JUnit Jupiter:

~~~powershell
mvn -Dtest=ProductCacheBehaviorTest test
~~~

Expected result for the sample code is **9 tests, 0 failures, 0 errors**. This is the expected design result, not a claim that Maven was executed in the workspace.

## 5. Understanding Hit, Miss, and Not-Found Branches

### Cache Hit: Protecting Against Calling the External Source

~~~java
when(cache.get("P-1")).thenReturn(Optional.of(cached));

assertEquals(cached, service.getById("P-1"));
verifyNoInteractions(store);
~~~

The value of this test is not just returning the right product. It also protects the business/technical rule: **on a hit, do not query the store**. If the service bypasses the cache and queries the repository unnecessarily, the test fails.

There is no need to add `verifyNoMoreInteractions(cache, store)` in every test. Recording telemetry, metrics, or harmless helpers may change without altering the contract. Verify only what relates to the cache hit and I/O boundary.

### Cache Miss: Checking Data Passed to the Cache Port

~~~java
when(cache.get("P-2")).thenReturn(Optional.empty());
when(store.findById("P-2")).thenReturn(Optional.of(found));

assertEquals(found, service.getById("P-2"));

ArgumentCaptor<Product> captor =
    ArgumentCaptor.forClass(Product.class);
verify(cache).put(eq("P-2"), captor.capture());
assertEquals(found, captor.getValue());
~~~

`ArgumentCaptor` extracts the exact object the service sent to the cache. This assertion helps when cached values have many fields, are mapped from entities, or include version/expiration metadata.

In a small example using a value-equal `record`, `verify(cache).put("P-2", found)` also suffices. Choose a captor **because you need to inspect payload fields**, not merely to use a Mockito API for its own sake.

### Source Lacks the Product

`Optional.empty()` from `ProductStore` means not found. The service throws `ProductNotFoundException` and does not call `cache.put(...)`. That is the example's **no negative caching** policy.

In another system, **negative caching** may be needed to reduce load when many requests query the same nonexistent ID. In that case, the cache must explicitly distinguish "confirmed absent" along with an expiration time for that state. Never use `null` ambiguously, as it easily conflates **cache miss** and **cached absence**.

## 6. Common Mistake: Stubbing `get` to Always Miss and Expecting It to Turn Into a Hit

Test `plainMockDoesNotRememberPutAcrossReads` intentionally invokes the service twice. Even though the service called `cache.put("P-6", found)` on the first read, Mockito is configured with:

~~~java
when(cache.get("P-6"))
    .thenReturn(Optional.empty());
~~~

Hence both reads miss; the service queries the store twice. **That is the behavior of a stateless stub**, not proof that the service ignored the cache. If you add an assertion "repository is called only once" to a test using a mock configured like this, the assertion contradicts your own mock setup.

Three ways to choose the technique:

| Test Goal | Appropriate Approach | Caveat |
| --- | --- | --- |
| Test how the service handles a single hit or miss | Mockito mock with `thenReturn(...)`. | Do not infer state after `put`. |
| Simulate different responses by call count | `thenReturn(Optional.empty(), Optional.of(product))`. | Only a **scripted sequence**, does not model real `put/evict`. |
| Test cache write → read again → evict cycle | Stateful `Map` fake cache or real cache in integration test. | Specify which semantics the fake supports; do not ascribe TTL/concurrency it lacks. |

Sequential stubbing example:

~~~java
when(cache.get("P-6")).thenReturn(
    Optional.empty(),
    Optional.of(found));
~~~

This makes the first `get` miss and the next hit, **even if the service never called `put`**. Thus it is useful for testing response flows, yet **does not prove** the service actually wrote to the cache. To protect write behavior, the test must still verify `put` or use a stateful fake.

A similar mistake is using `thenReturn(Optional.of(product))`, calling `evict(id)`, and expecting the next read to miss. The stub keeps returning the product until the test changes the stubbing; mocks do not clear stubbing automatically when `evict` runs.

## 7. Stateful Fake Cache: What Can It Test and What Is Still Missing?

`MapProductCache` in the example maintains a real `Map<String, Product>`:

~~~java
final class MapProductCache implements ProductCache {
    private final Map<String, Product> entries = new HashMap<>();

    public Optional<Product> get(String key) {
        return Optional.ofNullable(entries.get(key));
    }

    public void put(String key, Product product) {
        entries.put(key, product);
    }

    public void evict(String key) {
        entries.remove(key);
    }
}
~~~

In `statefulFakeRemembersPutAndAvoidsSecondRead`:

1. First read: fake misses, service calls store and writes product into the fake.
2. Second read: fake already holds the entry and returns a hit.
3. Mockito verification on **store** confirms only one lookup occurred.

In `statefulFakeEvictsAndReloadsUpdatedProduct`:

1. Prior read: fake holds the old-price product.
2. Update: store mock returns the new price; service asks the fake to evict.
3. Subsequent read: fake misses; service fetches the new price from store.

These tests verify **state transitions in a simple cache model**. They still do not prove Redis, Caffeine, Ehcache, or a real distributed cache behaves identically under deployment conditions.

| Capability | Example `HashMap` Fake | Production Cache May Require |
| --- | --- | --- |
| Single-thread `get/put/evict` | Yes. | Yes, plus serialization/network/layers. |
| TTL / clock-based expiration | No. | May have TTL, expiration, or refresh. |
| Capacity limits / eviction policy | No. | LRU, LFU, size/weight limits, or other policies. |
| Thread safety under concurrent access | Not guaranteed by `HashMap`. | Synchronization or thread-safe cache implementation. |
| Shared across app instances | No. | Centralized cache or distributed consistency mechanisms. |
| Network failures, timeouts, deserialization errors | No. | Can occur and require handling policies. |
| Consistency with database | Only whatever the fake is coded to do. | Depends on transactions, update events, and invalidation order. |

**Do not pick a fake just because it makes tests stay green more easily.** If the main problem is service coordination in a given case, a mock may be clearer. If the requirement requires proving state across multiple operations, a contract-faithful fake helps more than isolated stubs.

### Can You Turn a Mockito Mock into a "Temporary Fake" with `Answer`?

Yes. For instance, a test can back a mock's methods with a `Map` via `thenAnswer` and `doAnswer`:

~~~java
Map<String, Product> memory = new HashMap<>();

when(cache.get(anyString())).thenAnswer(invocation -> {
    String id = invocation.getArgument(0, String.class);
    return Optional.ofNullable(memory.get(id));
});

doAnswer(invocation -> {
    String id = invocation.getArgument(0, String.class);
    Product value = invocation.getArgument(1, Product.class);
    memory.put(id, value);
    return null;
}).when(cache).put(anyString(), any(Product.class));

doAnswer(invocation -> {
    memory.remove(invocation.getArgument(0, String.class));
    return null;
}).when(cache).evict(anyString());
~~~

This snippet runs inside **a test that has the mock fields and `Product` type from the main example**, not as a standalone Java class. It does give state to the mock, yet as logic grows, a named `MapProductCache` class with an explicit contract is usually **easier to read, extend, and test**.

## 8. Invalidation: The Right Call Does Not Guarantee Fresh Data

Test `successfulSaveRequestsEvictionAfterSave` uses:

~~~java
InOrder sequence = inOrder(store, cache);
sequence.verify(store).save(changed);
sequence.verify(cache).evict("P-4");
~~~

In the example's contract, this order matters because the service should invalidate **only after saving succeeds**. Yet even when Mockito confirms the call order, the test still does not prove:

- That `store.save(...)` committed to the database; the mock only returned a staged value.
- That Redis/Caffeine actually deleted the entry in the real cache.
- That other instances no longer hold a stale entry.
- That no concurrent request **repopulated the cache with the old price** right after eviction.

### A Classic Cache-Aside Race Condition

~~~text
Request R1 (read)                  Request R2 (update)
-----------------                  -------------------
Cache miss
Store reads OLD price
                                   Store saves NEW price
                                   Cache.evict(key)
R1 cache.put(key, OLD price)

Result: the cache can again contain the OLD price after invalidation.
~~~

Merely checking `verify(store).save(...)` then `verify(cache).evict(...)` in a sequential unit test **cannot catch this race**. Mitigating stale data may require version-aware cache entries, post-commit invalidation, appropriate TTLs, read/write coordination, or another design tailored to requirements.

No mechanism should be assumed "always consistent" from its name alone. Clarify whether the product accepts **eventual consistency**, requires **read-your-writes**, or needs **linearizable** reads on certain operations.

## 9. TTL and Expiration: Avoid Testing with `Thread.sleep`

A cache with TTL needs tests for:

1. An unexpired entry is read as a cache hit.
2. An entry right at/past expiration is not returned as valid data.
3. Refresh or cleanup after expiration follows the chosen policy.
4. Expiration uses the right clock source, time zone/unit, and boundary comparison.

Mockito `verify(cache).put(...)` proves none of these. For caches or adapters whose timing logic you control, a good approach is **injecting `Clock`** for exact tests:

~~~java
Instant start = Instant.parse("2030-01-15T00:00:00Z");
Clock atStart = Clock.fixed(start, ZoneOffset.UTC);
Clock afterTtl = Clock.offset(atStart, Duration.ofSeconds(61));

// Example if TTL = 60 seconds:
// cacheWithClock(atStart): entry is still valid at creation time.
// cacheWithClock(afterTtl): same entry is expired if policy is 60s TTL.
~~~

This snippet illustrates how to control time; it requires importing `java.time.Instant`, `Clock`, `ZoneOffset`, and `Duration`, along with a cache implementation designed to accept `Clock`. Those two `Clock` objects **do not change Redis's clock or a cache library that does not support clock injection**.

If your cache library provides a test **ticker/scheduler**, use its official mechanism. Do not abuse `Thread.sleep(60_000)`: tests become slow, flaky, and still fail to prove exact TTL boundaries.

### Caching Nonexistent Data

If you want to cache `not found`, distinguish at least three states: **not looked up**, **looked up and confirmed absent**, and **product present**. A single `Optional<Product>` from `cache.get` as in the main example distinguishes only presence vs. absence of a returned value, so it **does not fully express negative caching**.

When business needs demand it, design a result type such as `CacheLookup.Miss`, `CacheLookup.Absent`, `CacheLookup.Found(product)`, or a similar model. Do not overload `Optional.empty()` to mean both "miss" and "cached absent" without defining it explicitly.

## 10. Cache Stampede, Multiple Threads, and Multiple Processes

A common scenario:

~~~text
Thread A: get(k) -> miss
Thread B: get(k) -> miss
Thread C: get(k) -> miss
          |        |        |
          v        v        v
        Store    Store    Store
          \        |        /
           \       |       /
             cache.put(k)
~~~

Three concurrent misses can trigger multiple queries or a load spike (*cache stampede*). A sequential unit test with `when(cache.get(k)).thenReturn(Optional.empty())` can invoke the service three times to prove behavior **on repeated misses**, yet **does not test locking, single-flight, or real synchronization**.

To test anti-stampede mechanisms:

- If synchronization logic lives in a dedicated class (such as per-key locking or future deduplication), unit test that class with a controlled executor and synchronization primitives like `CountDownLatch`.
- If the protocol relies on Redis locks/leases, cache clients, or distributed locks, run integration tests with real components.
- If multiple app instances share keys, testing one instance with a `HashMap` proves nothing about cross-instance coordination.
- If the system tolerates minor duplicate load, do not add complex locking just to satisfy a mock-test assertion that "repository was called once."

In multithreaded tests, **avoid using Section 4's `HashMap` fake as a thread-safe cache**. Replace it with a concurrency-safe implementation, control the executor, bound timeouts, and assert final data/metrics once tasks finish.

## 11. Cache Errors, Timeouts, and Fallback Policies

External dependencies can throw exceptions from `get`, `put`, or `evict`. **Decide upfront** what the service should do:

| Situation | Some Valid Policies Depending on Requirements | How to Test |
| --- | --- | --- |
| `cache.get` times out | Fall back to reading store, or fail fast if cached data is mandatory. | Mockito `thenThrow` to verify the specified branch. |
| `cache.put` fails after reading store | Still return store data, or report error if contract requires caching to succeed. | `doThrow` for `void` methods; assert appropriate result and exception. |
| `cache.evict` fails after update | Mark for retry, emit invalidation event, or propagate error per policy. | Unit test error path; integration test retries and real cache state. |
| Store fails during cache miss | Propagate error, serve stale-if-error if designed, or switch to fallback source. | Stub store throwing exception; never invent undeclared policies. |
| Cache is stale yet holds an entry | Use version/TTL or accept stale within a time window. | Fake/version tests + integration tests on ordering and time. |

**In the example `ProductService`**, cache exceptions propagate out because the service does not catch cache errors. That is only **this example's specific contract**; do not assume production systems must fail fast. If the requirement is "cache is best-effort," update the service to catch the right exception types and test the fallback path separately.

In particular, if `store.save` succeeds and `cache.evict` throws, the client may see the update fail **even though the data was saved**. A blind retry can produce unintended effects. Therefore, beyond testing logic branches, define **transaction boundaries**, idempotency, and cache-sync strategies in real systems.

## 12. Choosing the Appropriate Testing Layer

| Goal | Unit Test with Mock | In-Memory Fake/Cache | Integration Test |
| --- | --- | --- | --- |
| Service skips store on cache hit | **Very suitable**. | Also testable. | Usually unnecessary for this rule alone. |
| Service writes right key/payload on miss | **Very suitable** with `verify`/`ArgumentCaptor`. | Also verifies state after write. | Useful when serialization/key encoding matters. |
| `put` causes subsequent `get` to hit | Pure mocks **do not prove**. | **Suitable** with stateful fake. | Needed if real cache has implementation details worth testing. |
| `evict` removes entry | Mocks only verify the call. | Testable in simulation. | Needed to prove the real cache adapter. |
| TTL, size eviction, refresh policy | Tests only coordination and fake responses. | Use implementation with ticker/clock. | Needed for real library/cache policies. |
| Multiple processes reading/writing keys | Does not prove. | Simple fake does not prove. | **Required** with real cache and synchronization. |
| Redis timeout/reconnect/serialization | Tests only reaction to simulated errors. | Usually not modeled accurately. | **Required** to test real adapter in controlled environment. |
| Cache invalidation synchronized with DB commit | Mocks check call order only. | No real transactions. | **Required**: DB/cache/transaction integration tests per contract. |

Not every project must write every kind of integration test. Prioritize **risks that corrupt business outcomes or cause operational incidents**. A short, clear suite of unit tests for hit/miss/invalidation paired with targeted integration tests usually beats a massive mock-only test suite that never touches real state.

## 13. Common Mistakes

| Mistake | Why It Is Untrustworthy | How to Improve |
| --- | --- | --- |
| `verify(cache).put(...)` then claiming the next read hits | Mocks do not store state automatically. | Use a `Map` fake or cache integration test. |
| Stub `get` 1st miss, 2nd hit, then claim `put` works | Scripted sequential responses are independent of `put`. | Verify `put` separately or use a stateful fake. |
| Call `evict` on mock and expect `get` to switch from hit to miss | Existing stubbing is not erased automatically. | Use a fake and re-check state. |
| Test only cache hit; skip miss/store missing | Leaves fallback and error branches untested. | Cover every branch per contract. |
| Stub repository and cache in `@BeforeEach` for all tests | Some branches do not use them; risks `UnnecessaryStubbingException`. | Place stubs in the tests that need them. |
| `anyString()` for all keys regardless of contract | Can hide key-building bugs or tenant mix-ups. | Verify exact keys, especially with tenant/version prefixes. |
| Use `verifyNoMoreInteractions(...)` everywhere | Breaks easily on unrelated telemetry/helpers. | Verify truly meaningful interactions. |
| Use `Thread.sleep` to test TTL | Slow, flaky, fails to verify exact boundaries. | Inject `Clock` or test ticker. |
| Use `HashMap` fake to prove thread safety | `HashMap` provides no concurrency safety. | Use proper cache implementation and concurrent integration tests. |
| Mock cache put/evict pass, so claim DB consistency | Mocks have no transactions or multiple instances. | Test DB/cache at real boundaries with consistency policy. |
| Spy directly on an I/O cache client | Unstubbed methods can hit real implementation. | Mock the interface in unit tests; real adapter in integration tests. |

### A Note on Mockito Matchers

When a call has multiple arguments, if one argument uses a matcher, the remaining arguments **in that same call** must also be matchers:

~~~java
// RIGHT: eq(...) paired with capture() are both matchers.
verify(cache).put(eq("P-2"), captured.capture());

// WRONG if mixing a literal with a matcher:
// verify(cache).put("P-2", any(Product.class));
~~~

For single-parameter methods like `get(String key)`, passing the literal directly usually protects the key contract better than an overly broad `anyString()`.

## 14. Practice Exercises and Checklist

Starting from `ProductCacheBehaviorTest`, run these experiments independently:

1. **Distinguish hit/miss:** in `cacheHitDoesNotQuerySource`, change the hit stub to `Optional.empty()` without stubbing `store`. Observe the outcome and explain why the test no longer covers the original branch.
2. **Verify payload:** in `cacheMissLoadsAndRequestsCaching`, temporarily change the key passed to `cache.put` inside the service. Use `verify` or a captor to catch the wrong key.
3. **See stateless mocks clearly:** in `plainMockDoesNotRememberPutAcrossReads`, try asserting the repository was called only once. Explain why that assertion conflicts with an always-miss stub.
4. **Verify the fake:** run get → get with `MapProductCache`. Check that the fake holds the entry after the first read and the repository was called only once.
5. **Prove invalidation:** run old get → `updatePrice` → new get as in `statefulFakeEvictsAndReloadsUpdatedProduct`. Temporarily remove `cache.evict(id)` from the service and see which test fails.
6. **Test save failure:** configure `store.save(...)` to throw an exception; confirm the service does not call `cache.evict` before saving succeeds.
7. **Design TTL tests:** assume TTL is 60 seconds. Write a test list for just before, right at, and after expiration using `Clock`/ticker instead of sleeping. State whether expiration at `== TTL` is inclusive or exclusive.
8. **Analyze stale race:** using the two-request diagram in Section 8, propose how versioning or invalidation policies reduce stale repopulation. Identify which tests require a real cache or thread coordination.
9. **Cache failure scenarios:** decide the policy when `cache.get` times out, `cache.put` fails, and `cache.evict` fails after DB save; write unit tests matching the policy without inventing undeclared expectations.
10. **Test the real adapter:** outline a short integration test with Redis/Caffeine or your real cache library covering put, get, evict, TTL, serialization, and cross-test cleanup boundaries.

Before claiming a cache works properly, ask:

- Does the test use a **stateless Mockito mock**, a `Map` fake, or a real cache implementation?
- Does the assertion prove **the service requested `put/evict`** or **the entry actually changed state**?
- Are hit, miss, not-found, update, and dependency-failure paths all covered?
- Do keys include tenant/locale/version when the contract requires it?
- Are TTL/eviction tested with an appropriate clock/ticker rather than `sleep`?
- Are there risks of races, stale repopulation, cache stampedes, or multi-instance requests?
- If cache fails after DB commit, is the error/retry policy clear and tested at the right layer?
- Do test names accurately describe **the level of evidence** they provide?

**Completion criterion:** the learner can write Mockito tests for cache hits/misses and invalidation, accurately explain why a mock does not retain state after `put`, use a stateful fake cache to test multi-operation cycles, and distinguish unit tests from integration/concurrency tests for TTL, consistency, and real cache behavior.

**Remember:** `verify(cache).put(...)` or `verify(cache).evict(...)` says only that **the service sent a call to the mock**, not that the cache stored, deleted, or synchronized real data. Use mocks to verify logic branches and boundary interactions; use fakes when observing in-memory state; use cache adapter/integration tests when proving expiration, concurrency, infrastructure failures, and out-of-process consistency.

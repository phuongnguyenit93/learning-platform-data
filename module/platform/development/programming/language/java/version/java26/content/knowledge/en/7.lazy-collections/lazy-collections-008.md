# Testing access order, exceptions, and concurrent access

## Objectives

After this lesson, you will be able to:

- Verify that an element of a lazy list is computed only when that index is accessed.
- Verify that a value of a lazy map is computed only when the corresponding key is accessed.
- Distinguish the invocation order of the computing function from Map iteration order.
- Test behavior when the computing function throws an exception, returns null, or recurses.
- Test concurrent access from multiple threads on the same index/key and verify single successful initialization.
- Recognize operations such as `toString()`, `hashCode()`, `equals()`, `values()`, and `entrySet()` that can trigger additional elements.
- Enable preview properly and avoid shipping unstable APIs into libraries or production unless the risk is accepted.

## 1. Scope of APIs under test

JDK 26 adds two lazy factory methods to the Collections Framework:

~~~java
List.ofLazy(int size, IntFunction<? extends E> computingFunction)

Map.ofLazy(
    Set<? extends K> keys,
    Function<? super K, ? extends V> computingFunction
)
~~~

Both are **preview APIs** in Java 26, located in `java.base`, with no incubator module required. They create unmodifiable collections:

- A lazy list has a fixed size. Each index has a value computed independently on first access to that index.
- A lazy map receives a key set up front. Each value is computed independently on first access to the corresponding key.
- Successfully initialized values are retained; re-accessing the same index/key returns that value.
- Null elements or values are disallowed. If the computing function returns null, the access operation throws `NullPointerException`.
- Collection-mutating methods throw `UnsupportedOperationException`.

Laziness applies per element or per key, not to the whole collection at once. Creating the collection does not compute all values. List size and Map key set are fixed right at creation time.

## 2. Testing access order of List.ofLazy

For a list, `IntFunction` receives the index being accessed. You can record accessed indexes in a side list to verify computation order:

~~~java
List<Integer> computedIndexes = new ArrayList<>();

List<String> values = List.ofLazy(5, index -> {
    computedIndexes.add(index);
    return "value-" + index;
});

assertEquals(5, values.size());
assertTrue(computedIndexes.isEmpty());

assertEquals("value-3", values.get(3));
assertEquals("value-1", values.get(1));
assertEquals("value-3", values.get(3));

assertEquals(List.of(3, 1), computedIndexes);
~~~

The output shows:

1. Creating the list and calling `size()` computes no elements.
2. `get(3)` computes only the element at index 3.
3. `get(1)` computes the element at index 1.
4. Calling `get(3)` again uses the stored result without calling the function again.

Each index has an independent initialization lifecycle. Having computed index 3 does not automatically compute indexes 0, 1, 2, or 4.

### Index boundary cases

- Valid indexes lie between 0 and `size() - 1`.
- A negative index or one greater than or equal to size causes `get(index)` to throw `IndexOutOfBoundsException`.
- A negative size when calling `List.ofLazy` causes the factory to throw `IllegalArgumentException`.
- An empty list has size 0 and no valid indexes to access.

Do not write tests asserting whether invalid indexes run the computing function; out-of-bounds indexes do not represent valid elements.

## 3. Testing access order of Map.ofLazy

A lazy map receives a pre-defined `Set` of keys. The function is invoked with the key whose value is needed:

~~~java
List<String> computedKeys = new ArrayList<>();
Set<String> keys = Set.of("alpha", "beta", "gamma");

Map<String, String> values = Map.ofLazy(keys, key -> {
    computedKeys.add(key);
    return key.toUpperCase(Locale.ROOT);
});

assertEquals(3, values.size());
assertTrue(computedKeys.isEmpty());

assertEquals("BETA", values.get("beta"));
assertEquals("ALPHA", values.get("alpha"));
assertEquals("BETA", values.get("beta"));

assertEquals(List.of("beta", "alpha"), computedKeys);
~~~

The map computes values only for accessed keys. Calling `get("beta")` again does not re-invoke the function once that key's value has initialized successfully.

You can check a known key without reading its value:

~~~java
assertTrue(values.containsKey("gamma"));
assertFalse(computedKeys.contains("gamma"));
~~~

The key set is fixed when the map is created; checking membership does not require creating a value for the key. Calling `get()` with a key absent from the initial set means the map has no mapping for it and returns `null`; the computing function is not called to dynamically add new keys.

**Do not test Map iteration order against the input Set order.** The `Map.ofLazy` API does not guarantee encounter order for mappings. To test computation order, call `get(key)` in a deterministic key sequence and record function invocations as shown above.

## 4. Using counters to confirm each element computes successfully once

Counters help detect unexpected re-invocations of the function:

~~~java
AtomicInteger[] calls = {
    new AtomicInteger(),
    new AtomicInteger(),
    new AtomicInteger()
};

List<String> items = List.ofLazy(3, index -> {
    calls[index].incrementAndGet();
    return "item-" + index;
});

items.get(2);
items.get(0);
items.get(2);

assertEquals(1, calls[0].get());
assertEquals(0, calls[1].get());
assertEquals(1, calls[2].get());
~~~

For maps, you can use `ConcurrentHashMap` to store per-key call counts:

~~~java
ConcurrentHashMap<String, AtomicInteger> calls = new ConcurrentHashMap<>();

Map<String, Integer> scores = Map.ofLazy(
    Set.of("A", "B"),
    key -> {
        calls.computeIfAbsent(key, ignored -> new AtomicInteger())
             .incrementAndGet();
        return key.length();
    }
);

scores.get("A");
scores.get("A");
scores.get("B");

assertEquals(1, calls.get("A").get());
assertEquals(1, calls.get("B").get());
~~~

In these examples, the counter only records function invocations. It is not part of the lazy collection's state. When testing multiple threads, use thread-safe counters like `AtomicInteger` or `ConcurrentHashMap`; `ArrayList` is unsuitable for multiple suppliers concurrently appending to one list.

## 5. Testing when the computing function throws an exception

If the function throws an exception, the exception is propagated back to the caller triggering computation. No value is recorded for that index/key. A later access can run the function again.

List example:

~~~java
AtomicInteger attempts = new AtomicInteger();

List<String> values = List.ofLazy(1, index -> {
    if (attempts.incrementAndGet() == 1) {
        throw new IllegalStateException("Data source temporarily unavailable");
    }
    return "ready";
});

assertThrows(IllegalStateException.class, () -> values.get(0));

assertEquals("ready", values.get(0));
assertEquals("ready", values.get(0));
assertEquals(2, attempts.get());
~~~

The first attempt fails, so index 0 is not initialized yet. The second attempt retries and succeeds. The third call retrieves the stored value.

What must be tested is that **each index/key is initialized successfully at most once**. Do not misunderstand this as the function being called only once in all scenarios. Failed attempts can cause the function to run again until a successful result is produced.

For a lazy map, semantics are identical but independent per key:

~~~java
AtomicInteger attempts = new AtomicInteger();

Map<String, String> values = Map.ofLazy(Set.of("config"), key -> {
    if (attempts.incrementAndGet() == 1) {
        throw new IllegalStateException("Config not ready");
    }
    return "loaded";
});

assertThrows(IllegalStateException.class, () -> values.get("config"));
assertEquals("loaded", values.get("config"));
assertEquals(2, attempts.get());
~~~

Do not put side effects in the function that cannot be safely repeated. If the first attempt writes business data and then throws an exception, a later access can execute that side effect again. Make suppliers idempotent, separate preparation from commit steps, or guard against duplicate execution.

## 6. Testing when the function returns null

Lazy list and lazy map do not allow storing null. If the function returns null, the access throws `NullPointerException` and no value is recorded. The next call can retry.

~~~java
AtomicInteger attempts = new AtomicInteger();

List<String> values = List.ofLazy(1, index -> {
    if (attempts.incrementAndGet() == 1) {
        return null;
    }
    return "available";
});

assertThrows(NullPointerException.class, () -> values.get(0));
assertEquals("available", values.get(0));
assertEquals(2, attempts.get());
~~~

If business logic needs to distinguish "computed with no result" from "not yet computed", use `Optional` as the element type:

~~~java
List<Optional<String>> values = List.ofLazy(
    3,
    index -> index == 1
        ? Optional.empty()
        : Optional.of("value-" + index)
);
~~~

Here the collection contains no null; `Optional.empty()` is a valid initialized value.

## 7. Testing concurrent access on the same index or key

Lazy collections guarantee the function is invoked successfully at most once per index/key, even under concurrent multi-threaded access. While an element is being computed, threads competing to access that element wait until computation completes or terminates abnormally.

JUnit 5 example testing two threads fetching the same index:

~~~java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

@Test
void sameListIndexIsSuccessfullyComputedOnlyOnce() throws Exception {
    AtomicInteger calls = new AtomicInteger();
    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);
    CountDownLatch aboutToGet = new CountDownLatch(2);
    CountDownLatch supplierStarted = new CountDownLatch(1);
    CountDownLatch releaseSupplier = new CountDownLatch(1);

    List<String> values = List.ofLazy(1, index -> {
        calls.incrementAndGet();
        supplierStarted.countDown();

        try {
            if (!releaseSupplier.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Test timed out");
            }
            return "shared";
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(error);
        }
    });

    ExecutorService pool = Executors.newFixedThreadPool(2);

    try {
        Callable<String> task = () -> {
            ready.countDown();
            start.await();
            aboutToGet.countDown();
            return values.get(0);
        };

        Future<String> first = pool.submit(task);
        Future<String> second = pool.submit(task);

        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();

        assertTrue(aboutToGet.await(5, TimeUnit.SECONDS));
        assertTrue(supplierStarted.await(5, TimeUnit.SECONDS));
        releaseSupplier.countDown();

        assertEquals("shared", first.get(5, TimeUnit.SECONDS));
        assertEquals("shared", second.get(5, TimeUnit.SECONDS));
        assertEquals(1, calls.get());
    } finally {
        releaseSupplier.countDown();
        pool.shutdownNow();
    }
}
~~~

Both tasks start close together and both call `get(0)`. The supplier is held with a latch to create a contention window. Once the supplier is released to finish, both futures must receive the same value and the counter must equal 1.

You can write an analogous test for `Map.ofLazy`: have two tasks both call `map.get("shared-key")`, with a latched supplier and a counter; once complete, both must receive the same value and the function must have only one successful initialization.

### Testing different indexes or keys

Another important point is that lazy collections compute each element independently. Two threads accessing two different indexes do not share a single result:

~~~java
AtomicInteger[] calls = {
    new AtomicInteger(),
    new AtomicInteger()
};

List<String> values = List.ofLazy(2, index -> {
    calls[index].incrementAndGet();
    return "value-" + index;
});
~~~

Run `values.get(0)` and `values.get(1)` on two threads; once both finish, each counter must equal 1. Do not write assertions requiring that two suppliers strictly execute in parallel: the API guarantees per-index/key results, not a specific execution schedule or parallel speedup.

### Avoid timing- or thread-state-dependent tests

Do not use `Thread.sleep()` to infer that the second thread is definitely blocked. Scheduling depends on the OS scheduler and CI environment. Use `CountDownLatch`, `Future.get(timeout, unit)`, and counters for deterministic synchronization. The timeout in the test is solely a safeguard so the test does not hang indefinitely; it is not a timeout of the lazy collection API.

## 8. Testing recursion on the same index or key

If the computing function calls back into the same lazy collection to access the exact index/key currently being computed, the API throws `IllegalStateException`.

List example:

~~~java
AtomicReference<List<String>> reference = new AtomicReference<>();

reference.set(List.ofLazy(
    1,
    index -> reference.get().get(index)
));

assertThrows(
    IllegalStateException.class,
    () -> reference.get().get(0)
);
~~~

Map example:

~~~java
AtomicReference<Map<String, String>> reference = new AtomicReference<>();

reference.set(Map.ofLazy(
    Set.of("loop"),
    key -> reference.get().get(key)
));

assertThrows(
    IllegalStateException.class,
    () -> reference.get().get("loop")
);
~~~

This is a useful test to catch suppliers that depend on the very result they are producing. If the function accesses a different index/key, analyze the dependency graph separately; avoid creating indirect cycles across multiple elements.

## 9. Seemingly read-only operations can also initialize elements

Not only `get(index)` or `get(key)` can trigger computation. Certain traversal or collection-representation operations need to read inner values.

For a lazy list:

- `subList()` and `reversed()` create views that preserve lazy behavior.
- `equals()`, `hashCode()`, and `toString()` may trigger one or more elements.
- Iterating via iterator, stream, or converting to an array needs to read the elements traversed by that operation.

For a lazy map:

- `values()` and `entrySet()` are views with lazy values; reading an entry's value can trigger the corresponding function.
- `equals()`, `hashCode()`, and `toString()` may trigger one or more values.
- Iterating all entries or values can cause many keys to initialize.

For example, the following log statements can initialize many elements unexpectedly:

~~~java
logger.debug("Loaded items: {}", lazyItems);
logger.debug("Configuration map: {}", lazyConfig);
~~~

If the logger evaluates arguments and invokes `toString()`, the collection may compute many elements. In code that needs to preserve lazy behavior, log metadata such as `size()` or the key list instead of stringifying the entire collection.

Do not write tests requiring `toString()` to initialize an exact single element or follow a specific order. The Javadoc states only that Object methods may trigger one or more elements; exact counts and order are not a contract to depend on.

## 10. Verifying boundaries and unmodifiability

Lazy list and lazy map are unmodifiable collections. Mutation operations such as `add`, `set`, `remove`, `put`, or `clear` are unsupported and throw `UnsupportedOperationException`.

~~~java
List<String> list = List.ofLazy(2, i -> "v" + i);
Map<String, String> map = Map.ofLazy(
    Set.of("a"),
    key -> "value-" + key
);

assertThrows(UnsupportedOperationException.class, () -> list.set(0, "changed"));
assertThrows(UnsupportedOperationException.class, () -> map.put("b", "new"));
~~~

An unmodifiable collection does not imply objects stored inside are deeply immutable. If the function returns a mutable object, callers can still mutate that object's state. Choose immutable values or manage mutability at the application layer.

Neither lazy list nor lazy map is Serializable under the JDK 26 API contract. Do not rely on serialization to persist the state of already-initialized elements.

## 11. Essential test matrix

| Test group | Lazy List | Lazy Map | Expectation |
|---|---|---|---|
| Collection creation | Create with size | Create with key Set | Computing function not yet called |
| First access | `get(index)` | `get(key)` | Computes exact element/key |
| Repeated access | Same index | Same key | Reuses result |
| Access order | Record index | Record key | Matches `get` call sequence in test |
| Accessing another slot | Different index | Different key | Computed independently |
| Exception | Function throws error | Function throws error | Exception propagated to caller; no value recorded |
| Retry | Re-access failed index | Re-access failed key | Can recompute and succeed |
| Null | Function returns null | Function returns null | Throws NPE; null not stored |
| Recursion | Re-calls same index | Re-calls same key | Throws IllegalStateException |
| Concurrency | Multiple threads, same index | Multiple threads, same key | Single successful initialization; same result |
| Object methods | equals/hashCode/toString | equals/hashCode/toString | May trigger elements/values |
| Mutators | add/set/remove | put/remove/clear | UnsupportedOperationException |

## 12. Running tests with JDK 26 preview

`List.ofLazy` and `Map.ofLazy` are preview APIs in JDK 26. To compile and run tests, use JDK 26 and enable preview for both compiler and runtime.

For standalone Java source code:

~~~bash
javac --release 26 --enable-preview -d out LazyCollectionsExample.java
java --enable-preview -cp out LazyCollectionsExample
~~~

With JUnit, apply the equivalent build-tool configuration:

- Compiler uses release 26 and `--enable-preview`.
- Test-runner JVM also receives `--enable-preview`.
- Test runtime uses JDK 26.
- Record the JDK vendor and build in CI runs.

Do not enable preview only at compile time. If the runtime does not enable preview, classes using preview APIs may fail to run. Preview features are tied to a specific release; do not assume classes compiled for JDK 26 preview will run on another release.

## 13. Interpreting test results and making decisions

A sound test should verify the API contract rather than implementation details:

- Use counters to confirm the count of successful initializations per index/key.
- Use explicit access sequences to confirm function invocation order.
- Use latches to create thread contention and future timeouts to prevent test hangs.
- Verify exceptions propagate to callers and subsequent accesses can retry.
- Do not assert Map iteration order.
- Do not assert the exact number of elements initialized by `toString()`, `hashCode()`, or `equals()`.
- Do not use timing tests to infer whether suppliers run in parallel or sequentially.

If a test shows an element recomputing after already succeeding, shrink the test to check whether the first run actually threw an exception or returned null. Under multi-threaded access, confirm all threads share the exact same lazy collection instance and the exact same index/key.

## 14. Status and scope of use

`List.ofLazy` and `Map.ofLazy` are Java 26 preview APIs, not stable Java SE APIs. You can use them to experiment with and evaluate the per-element/per-key lazy model on JDK 26. Before using them in production or public libraries, verify API status on the target JDK and the project's willingness to accept a preview dependency.

The testing principles in this lesson remain valuable for any memoization/lazy collection abstraction: separate uncomputed, computing, succeeded, and failed states; test retries; test contention; and prevent observation operations from accidentally triggering expensive work.

## Conclusion

Testing lazy collections requires tracking each list index or each map key individually. Creating the collection does not invoke the computing function; the first access initializes the corresponding value; repeated accesses reuse the successful result. Exceptions and nulls record no value so subsequent calls can retry; multiple threads accessing the same index/key perform at most one successful initialization while competing threads wait for the result. Watch out for views and Object methods that can trigger extra values, and never assume Map iteration order. On JDK 26, both `List.ofLazy` and `Map.ofLazy` are preview APIs, so preview must be enabled at both compile and run time.

## References

- [Java 26 API – List.ofLazy](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html)
- [Java 26 API – Map.ofLazy](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html)
- [Java 26 Core Libraries Guide – Lazy Lists and Lazy Maps](https://docs.oracle.com/en/java/javase/26/core/lazy-constants.html)
- [Java 26 javac Command – --enable-preview](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
- [Java 26 java Command – --enable-preview](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)

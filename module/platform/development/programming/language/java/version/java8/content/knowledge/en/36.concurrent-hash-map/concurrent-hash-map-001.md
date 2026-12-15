# ConcurrentHashMap: compute, computeIfAbsent, and merge by Key

**Parent topic:** `ConcurrentHashMap`. **Problem statement:** Using `compute`, `computeIfAbsent`, and `merge` when multiple threads concurrently create/update a key's mapping; distinguishing when the callback is invoked, what a `null` return value means, the level of atomicity guaranteed, and the practical limits of updating multiple keys or mutable values. The examples focus on **per-key mapping atomicity**, avoiding the `get`-then-`put` style that causes lost updates.

**Version:** `ConcurrentHashMap` has existed since Java versions prior to Java 8, while the functional compute/merge methods were added to the Map/ConcurrentMap family in **Java 8** and remain current APIs. `LongAdder` has also been available since Java 8. Standalone programs use **JDK 17+**, the `javac --release 17` command, and verifiable stdout; no obsolete synchronization techniques or deprecated libraries are needed.

> **Principle:** `ConcurrentHashMap.compute(key, fn)`, `computeIfAbsent(key, fn)`, and `merge(key, value, fn)` perform **the computation/update of the corresponding mapping atomically**. In the `ConcurrentHashMap` implementation, the `compute` callback is invoked once per invocation, whereas the `computeIfAbsent` callback is only invoked when the key is absent at the time the operation executes. However, atomicity **does not extend to the entire map, other keys, or retrieved mutable contents**. The callback must be **short, simple, and must not update this map itself**, because some other update operations may have to wait while the callback is running.

## 1. The problem: get then put is not an atomic operation

Imagine multiple requests concurrently incrementing the view count for the key `"article-7"`:

```java
ConcurrentHashMap<String, Integer> counters =
        new ConcurrentHashMap<>();
counters.put("article-7", 0);

// Anti-pattern when multiple threads run concurrently:
Integer old = counters.get("article-7");
counters.put("article-7", old + 1);
```

This is an **illustrative snippet inside a method**, not a standalone multithreaded demo. Even though both `get` and `put` on `ConcurrentHashMap` are thread-safe, the `get -> increment -> put` sequence is **not atomic**. Two threads can both read 0, and then both write 1, resulting in a final value of 1 instead of 2 (*lost update*).

This is the difference between:

- **Safety for each individual map call:** not corrupting the internal data structure when multiple threads read/write.
- **Atomicity of the entire read–modify–write operation:** no other thread interleaves while a key's new value is being computed.

`compute` and `merge` let you express a *read–modify–write* on a single mapping in **one atomic call**:

```java
counters.compute(
        "article-7",
        (key, oldValue) -> oldValue == null ? 1 : oldValue + 1);

counters.merge("article-7", 1, Integer::sum);
```

In the example, the two calls are executed **sequentially**, after which the count is 2. If multiple threads execute concurrently, each update takes effect sequentially on the target key, avoiding lost increments like a `get/put` sequence.

**Distinction to make:** Creating a new `Integer` value and assigning it into the map is atomic per key. If the map value is an `ArrayList` and threads call `list.add(...)` outside the map method, CHM **does not automatically make ArrayList thread-safe**.

## 2. ConcurrentHashMap does not contain null: The foundation of compute semantics

`ConcurrentHashMap` **does not accept null keys or null values**. It is designed so that `get(key) == null` reliably means **there is currently no mapping**.

Example:

```java
ConcurrentHashMap<String, Integer> map =
        new ConcurrentHashMap<>();

map.put("ok", 10);   // Valid.
// map.put("bad", null); // Throws NullPointerException.
// map.put(null, 20);   // Throws NullPointerException.
```

This is a **method-body snippet**; the commented-out lines are intentionally invalid calls.

However, `null` **inside a callback** has special semantics:

- In `compute`, if the callback returns `null` → **removes the mapping if present**, or leaves it absent if absent.
- In `computeIfAbsent`, if the callback returns `null` → **creates no mapping**.
- In `merge`, if the merge function is called for an existing key and returns `null` → **removes the mapping**.
- In `computeIfPresent`, if the callback returns `null` → **removes the mapping**.

Here `null` is **not stored in the map**. It is an **operation control signal**, not a `key -> null` value state.

Note specifically: `merge(key, value, fn)` requires the **`value` argument to be non-null**. Passing `null` as the value to `merge` throws `NullPointerException`; this differs from when the remapping function is called and *returns* `null` to remove the mapping.

## 3. Four commonly compared operations

| Method | Calls callback when key is absent? | Calls callback when key is present? | What does callback receive? | When callback returns null |
| --- | --- | --- | --- | --- |
| `compute(key, f)` | **Yes** | **Yes** | `(key, oldValue)`, `oldValue` is null if absent | Creates no mapping or removes mapping |
| `computeIfAbsent(key, f)` | **Yes** | **No** | `(key)` | Creates no mapping |
| `computeIfPresent(key, f)` | **No** | **Yes** | `(key, oldValue)`, `oldValue` non-null | Removes mapping |
| `merge(key, value, f)` | **No**; inserts parameter value directly | **Yes** | `(oldValue, incomingValue)` | Removes mapping if callback is called |

Each row describes `ConcurrentHashMap` when **no other concurrent update interleaves outside the atomic semantics of the call itself**. With multiple threads, a key's presence can change before the method executes the operation; the conditions above are evaluated **at the point of atomic execution**, not based on a `containsKey` result the caller read earlier.

### 3.1. Actual API signatures

```java
V compute(
        K key,
        BiFunction<? super K, ? super V, ? extends V> fn);

V computeIfAbsent(
        K key,
        Function<? super K, ? extends V> fn);

V computeIfPresent(
        K key,
        BiFunction<? super K, ? super V, ? extends V> fn);

V merge(
        K key,
        V value,
        BiFunction<? super V, ? super V, ? extends V> fn);
```

These are **illustrative signatures using generics** taken from the API, not a standalone Java declaration (`K`/`V` must be type parameters of a class/interface). `compute` and `computeIfPresent` pass **key + old value**; `merge` passes **old value + incoming value**, **without passing the key** into the callback. Mixing up this order will produce wrong calculations even though the program compiles.

### 3.2. Return value of the whole method

These methods return **the current or new value after the operation**, or `null` if no mapping remains. They do not always return the **old value** like `put`.

For example, `map.merge("count", 1, Integer::sum)` when the key is absent returns **1** and stores 1. Next time, if the old value is 1, it returns **2** and stores 2. `map.compute("count", ..., null)` can return `null` because it removes the mapping.

If the caller needs to know whether a business operation actually granted permission for a specific request, an appropriate return data/state must be designed rather than inferring it from `compute` returning 0.

## 4. `compute`: Updating regardless of whether the key exists

`compute(key, remappingFunction)` runs the callback with:

- `key`: the key being updated.
- `oldValue`: the existing value, or `null` if the key is absent (since CHM does not support null values).
- The value returned by the callback: becomes the new mapping if non-null; if null, the mapping is removed or remains absent.

Recipe for incrementing by one:

```java
map.compute(
        "hits",
        (key, oldValue) ->
                oldValue == null ? 1 : oldValue + 1);
```

This is a **method-body snippet**; `map` is `ConcurrentHashMap<String,Integer>`. If there is no mapping, it creates `"hits" -> 1`; if it currently holds 7, it becomes 8. The function is executed once per invocation of `CHM.compute` per the API contract.

### 4.1. Returning null to remove

```java
map.compute("hits", (key, oldValue) -> null);
```

If `"hits"` exists, the mapping is **removed**. If it does not exist, the map still does not contain that key. This does **not** create a `"hits" -> null` mapping.

### 4.2. Keeping unchanged when a condition is not met

You can return `oldValue` to leave the mapping unchanged when a condition is not met:

```java
map.compute("balance", (key, old) -> {
    if (old == null) {
        return null; // Do not create a new balance automatically.
    }
    return old >= 10 ? old - 10 : old;
});
```

This is a method-body snippet. If absent, it stays absent; if `old=5`, it stays 5; if `old=15`, it decreases to 5. **Do not place blocking I/O, sleep, or long retries inside the callback**, because other updates on the same map may be affected while waiting on internal locks.

### 4.3. Avoiding NullPointerException on unboxing

This is an **anti-pattern**:

```java
map.compute("new", (key, old) -> old + 1);
```

If `"new"` is absent, `old == null`, and `old + 1` unboxing `Integer` will cause a `NullPointerException`. Use `old == null ? initial : old + delta`, or `merge` with an incoming value when the logic is purely addition/combining.

### 4.4. Value immutability still matters

If the map stores `Integer`, each update computes a new `Integer` and replaces the mapping. If the map stores a mutable object, having the callback return the **same reference** after mutating the object may not protect those changes from other threads holding that reference. For state with multiple fields that must be updated together per key, you should generally store an **immutable value** and create a new value inside the callback.

## 5. `computeIfAbsent`: Initializing when a mapping is missing

`computeIfAbsent(key, mappingFunction)` fits when a key **does not yet have a value** and you want to create **an initial value**:

```java
ConcurrentHashMap<String, String> cache =
        new ConcurrentHashMap<>();

String first = cache.computeIfAbsent(
        "language", key -> key.toUpperCase());
// "LANGUAGE"

String second = cache.computeIfAbsent(
        "language", key -> "WRONG");
// Still "LANGUAGE"; the second callback is not invoked.
```

This is a method-body snippet. If the key has a non-null mapping, the method returns the existing value **without running the factory**.

### 5.1. Atomicity of initialization

`ConcurrentHashMap` overrides this method: the entire invocation is performed atomically. If the key is absent, the mapping function is invoked **exactly once within that invocation**; if the key is present, it is not invoked. When multiple threads concurrently try to create **an absent key**, and one callback returns a non-null value to install into the map, the other calls may wait and read the created mapping instead of overwriting it or creating multiple stored values.

**Do not over-interpret this as "the factory is called at most once during the lifetime of the key":**

- If the factory returns `null`, no mapping exists, and a later call may still run the factory again.
- If the factory throws an exception, no mapping was created; a subsequent call may retry.
- If a thread removes the mapping after creation, the next `computeIfAbsent` call may recreate it.
- If the value is changed by other logic, the current factory may never run because the key is not absent.
- This is the specific contract of **`ConcurrentHashMap`**, not automatically applicable to every implementation of `ConcurrentMap`.

### 5.2. `null` is not a cache entry

`cache.computeIfAbsent("missing", key -> null)` returns `null`, and `cache.containsKey("missing")` remains **false**. If a service needs to cache the "no data found" case as well, design an appropriate **sentinel/result type**, such as an agreed-upon non-null `Optional<Value>`, rather than expecting CHM to store null.

**Be careful:** `Optional.empty()` is a non-null object, so CHM can store it; however, you must clearly define the TTL of negative results and invalidation to avoid caching "not found" forever.

### 5.3. Callbacks should be short and must not mutate the map itself

`computeIfAbsent` is commonly used to create lightweight objects, for example:

```java
ConcurrentHashMap<String, LongAdder> frequency =
        new ConcurrentHashMap<>();

frequency.computeIfAbsent(
        "java", key -> new LongAdder())
        .increment();
```

Constructing a `LongAdder` is cheap and has no network/database dependency. Conversely:

```java
// Anti-pattern: function performs blocking I/O and may take a long time.
cache.computeIfAbsent(
        "remote", key -> slowNetworkRequest(key));
```

This is an anti-pattern snippet; `slowNetworkRequest` is undeclared and **does not run standalone**. Because some other updates may be blocked while the function is running, a callback performing slow I/O easily causes latency spikes and even increases deadlock risk when resources have cyclic dependencies.

If you need to load from a DB/HTTP service, design a separate **async cache/single-flight** mechanism, or compute the value outside the map and then use a controlled atomic insertion strategy. However, computing outside the map and then calling `putIfAbsent` can cause multiple threads to perform **redundant** computations; choose the right trade-off for your requirements.

## 6. `merge`: Merging incoming values by key

`merge(key, value, remappingFunction)` takes the **new value to add** as the `value` parameter (must be non-null):

- If the key is absent → **associates `value` directly**, **without calling the callback**.
- If the key is present → calls `remappingFunction(oldValue, value)`; a non-null result replaces the value.
- If the callback returns `null` → removes the current mapping.
- If the callback throws a RuntimeException/Error → the original mapping remains unchanged.

### 6.1. Counting occurrences with merge

```java
ConcurrentHashMap<String, Integer> counts =
        new ConcurrentHashMap<>();

counts.merge("java", 1, Integer::sum); // 1
counts.merge("java", 1, Integer::sum); // 2
counts.merge("go", 1, Integer::sum);   // 1
```

This is a method-body snippet. No prior `get` check is needed; the absent/present behavior is resolved atomically in a single call.

### 6.2. Merging cases that may remove the mapping

```java
counts.merge("java", 1, (oldCount, incoming) -> null);
// Removes "java" if it currently exists.
```

Returning `null` from the **callback** is the removal signal. In contrast:

```java
// Anti-pattern, NPE because incoming value must be non-null:
counts.merge("java", null, Integer::sum);
```

Note on conditional removal: if the callback returns null when the sum reaches 0, a `merge` call on an **absent** key will **insert the incoming value immediately**, without calling the callback to check. For example, `merge(key, -1, Integer::sum)` when absent will insert **-1**, which may be wrong for a domain that forbids negative numbers. When you need to control the absent state or enforce multiple conditions, `compute` is usually more appropriate.

### 6.3. When to choose compute instead of merge?

Use `merge` for a rule of the form "new value = old combined with incoming" when the **incoming value is already available**: adding scores, merging statistics, picking the higher version, merging immutable sets, etc.

Use `compute` when you need to know **whether the key is absent or present**, need to create/keep/remove based on complex conditions, or need the new value to depend directly on the key. For example, decrementing remaining stock while **disallowing negative values** should use `compute` returning `old` if insufficient, rather than `merge` with a negative number and then having to fix it afterward.

**There is no single method optimal for every business case:** `computeIfAbsent` is a factory on absence, `merge` is a combination with an incoming value, and `compute` is a general state transition.

## 7. Java 17+ program: Exact comparison of the four operations

Create the file **`ConcurrentMapMethodsDemo.java`**:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

public class ConcurrentMapMethodsDemo {
    public static void main(String[] args) {
        ConcurrentHashMap<String, Integer> map =
                new ConcurrentHashMap<>();

        System.out.println("compute absent: "
                + map.compute("counter",
                        (key, old) -> old == null ? 1 : old + 1));
        System.out.println("compute present: "
                + map.compute("counter",
                        (key, old) -> old == null ? 1 : old + 1));
        System.out.println("compute no mapping: "
                + map.compute("ignored", (key, old) -> null));
        System.out.println("ignored present: "
                + map.containsKey("ignored"));

        AtomicInteger factoryCalls = new AtomicInteger();
        System.out.println("first default: "
                + map.computeIfAbsent("default", key -> {
                    factoryCalls.incrementAndGet();
                    return 10;
                }));
        System.out.println("second default: "
                + map.computeIfAbsent("default", key -> {
                    factoryCalls.incrementAndGet();
                    return 20;
                }));
        System.out.println("factory calls: "
                + factoryCalls.get());

        System.out.println("merge absent: "
                + map.merge("sum", 3, Integer::sum));
        System.out.println("merge present: "
                + map.merge("sum", 4, Integer::sum));
        System.out.println("merge remove: "
                + map.merge("sum", 1, (old, add) -> null));
        System.out.println("sum exists: "
                + map.containsKey("sum"));

        System.out.println("ifPresent: "
                + map.computeIfPresent(
                        "counter", (key, old) -> old + 5));
        System.out.println("counter final: "
                + map.get("counter"));
    }
}
```

Run:

```bash
javac --release 17 ConcurrentMapMethodsDemo.java
java ConcurrentMapMethodsDemo
```

**Exact stdout:**

```text
compute absent: 1
compute present: 2
compute no mapping: null
ignored present: false
first default: 10
second default: 10
factory calls: 1
merge absent: 3
merge present: 7
merge remove: null
sum exists: false
ifPresent: 7
counter final: 7
```

**Result analysis:**

1. The `compute` callback runs both when the key is absent and when it is present. The first time it receives `old=null`, the next time it receives `old=1`.
2. For the key `"ignored"`, the callback returns null: no mapping is created.
3. `computeIfAbsent` creates `"default" -> 10` once; the next call reads 10 and **does not call the factory** even though the second lambda could return 20.
4. `merge` initially associates 3 directly, then runs `Integer::sum` to produce 7.
5. `merge`'s callback returning null removes `"sum"`; `containsKey` confirms the key is gone.
6. `computeIfPresent` only updates `"counter"` when its existing value is 2, adding 5 to make 7.
7. The program prints each value individually and **does not depend on `ConcurrentHashMap` iteration order**, so stdout is deterministic.

## 8. Per-key atomicity and how it interacts with multiple threads

The special guarantee of `ConcurrentHashMap` is that **the entire invocation of the compute/merge methods is performed atomically** with respect to the mapping being processed. Two concurrent calls to `compute("count",...)` cannot both read the same old value and overwrite each other causing a lost update like a `get/put` sequence.

A pipeline can be understood as state transitions for a key:

```text
count = 0
thread A compute(count, +1) -> count = 1
thread B compute(count, +1) -> count = 2
...
```

This diagram **illustrates one equivalent order**, not asserting that thread A always runs before B. The runtime may choose a different order, but if each update adds exactly 1, the final result equals the total number of successful updates.

### 8.1. Not a "whole-map lock"

`ConcurrentHashMap` aims for the ability to update multiple keys concurrently, but it does not guarantee that **every other key is definitely never blocked**. The Javadoc states that some attempted updates by other threads may be blocked while remapping is in progress, for instance due to internal coordination/collision/resizing mechanisms.

Therefore, `compute` must not be described as a whole-map transaction, nor as an absolutely lock-free operation. `get` is generally non-blocking per CHM characteristics, whereas writers may experience contention.

### 8.2. One stable key, how many callbacks?

With `ConcurrentHashMap.compute`, the callback is invoked **exactly once per invocation**. With `computeIfAbsent`, the callback is invoked once **if the key is absent at the time of the operation**, or not invoked if already present. This is why the example can count how many times the factory creates a non-null value under contention.

**Do not blindly apply** the conclusion "the callback is invoked once" to every `ConcurrentMap` type: **default methods** on the interface may use a compare-and-replace loop and re-evaluate the callback under contention. Especially if a library only declares `ConcurrentMap`, check the **actual implementation** before relying on callback invocation counts to design side effects.

Even though CHM guarantees the callback is not invoked repeatedly within a single invocation, **external side effects** such as sending email, deducting money in a DB, or calling an API cannot roll back automatically if the callback or update fails. Keep callbacks simple and pure with respect to the old input; tasks outside the map should have their own transactions/idempotency and architecture.

## 9. Java 17+: Controlled stress test, no lost updates

Create the file **`ConcurrentKeyAtomicityDemo.java`**. Eight workers start nearly simultaneously, each incrementing two independent keys 1,000 times:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

public class ConcurrentKeyAtomicityDemo {
    public static void main(String[] args) throws Exception {
        final int workers = 8;
        final int rounds = 1_000;

        ConcurrentHashMap<String, Integer> map =
                new ConcurrentHashMap<>();
        map.put("compute", 0);

        AtomicInteger constructions = new AtomicInteger();
        ExecutorService pool =
                Executors.newFixedThreadPool(workers);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<?>> tasks = new ArrayList<>();

        try {
            for (int i = 0; i < workers; i++) {
                tasks.add(pool.submit(() -> {
                    start.await();
                    for (int j = 0; j < rounds; j++) {
                        map.compute(
                                "compute", (key, old) -> old + 1);
                        map.merge("merge", 1, Integer::sum);
                        map.computeIfAbsent(
                                "once", key -> {
                                    constructions.incrementAndGet();
                                    return 7;
                                });
                    }
                    return null;
                }));
            }

            start.countDown();
            for (Future<?> task : tasks) {
                task.get(); // Propagate worker errors.
            }

            System.out.println("compute count: "
                    + map.get("compute"));
            System.out.println("merge count: "
                    + map.get("merge"));
            System.out.println("created: "
                    + constructions.get());
            System.out.println("once: "
                    + map.get("once"));
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
```

Run:

```bash
javac --release 17 ConcurrentKeyAtomicityDemo.java
java ConcurrentKeyAtomicityDemo
```

**Stdout:**

```text
compute count: 8000
merge count: 8000
created: 1
once: 7
```

**Why this test is meaningful:**

- `CountDownLatch` makes workers wait for the same starting signal, increasing the chance of contention, yet the test **does not rely on a specific execution order**.
- `Future.get()` waits for all tasks to complete and **propagates worker exceptions to the main thread**. Only then are the final values read.
- `compute` and `merge` yield exactly 8 × 1,000, proving no lost updates with **immutable `Integer` values replaced atomically per key**.
- The `computeIfAbsent` factory creates `"once" -> 7`. Because there is no key removal, after one thread succeeds, subsequent calls read the existing value and do not run the factory; the counter equals 1.
- `AtomicInteger constructions` is only used in the **test to observe the callback**, not as a recommendation to perform business side effects inside callbacks.
- `pool.shutdownNow()` in `finally` is cleanup in a demo that has already awaited all Futures via `get`; in real applications, use graceful shutdown and an appropriate termination wait policy.

**Important note:** A passing stress test result **does not prove an entire multithreaded program is always correct**. It verifies the contract for the two keys and the set of operations tested. For multi-key logic or mutable values, additional dedicated synchronization mechanisms are needed.

## 10. `LongAdder`: Frequency map under high load

The `ConcurrentHashMap` Javadoc introduces a pattern for counting occurrences per key:

```java
ConcurrentHashMap<String, LongAdder> frequencies =
        new ConcurrentHashMap<>();

frequencies.computeIfAbsent(
        "java", key -> new LongAdder()).increment();
```

**The mechanism consists of two distinct parts:**

1. `computeIfAbsent` creates/ensures **one `LongAdder` is stored** for an absent key. Initializing the mapping is an atomic per-key operation.
2. `increment()` updates **the retrieved `LongAdder`**, using `LongAdder`'s own thread-safe mechanism, **without** relying on CHM's internal locking for every increment.

This point is important: if the value is an `ArrayList`, the same syntax `computeIfAbsent(...).add(...)` **does not automatically make `ArrayList` thread-safe**. With `LongAdder`, both the map initialization step and the counter increment step have their respective thread-safe mechanisms, but they **do not compose into a single atomic transaction** across other map operations such as `remove`.

### 10.1. When is LongAdder better than Integer + merge?

`merge(key, 1, Integer::sum)` is easy to read, atomic per key, and suitable for counters that must be exact after each update. However, every increment on a hot key must update the mapping itself under CHM's synchronization mechanism.

`LongAdder` distributes updates across multiple internal counter cells under contention, typically yielding higher throughput when many threads increment **a single hot key**, at the cost of more memory and `sum()` **not being an atomic snapshot** while concurrent updates are occurring. After all workers finish, `sum()` returns the exact result of the increments performed.

For operations requiring an **atomic read–condition–write** on a value (such as selling only while stock remains), `LongAdder` is **not a direct replacement for `compute` or `AtomicInteger.compareAndSet`**. It is ideal for statistics/frequency counting, not every state machine.

### 10.2. Do not remove a LongAdder while it is still being updated

If one thread calls `map.computeIfAbsent(k,...).increment()`, while another thread calls `map.remove(k)`, the first thread may increment a **`LongAdder` that has already been detached from the map**. In that case, the increment is missing from the current map value. The thread safety of CHM and `LongAdder` **does not make the entire get-value-then-mutate sequence atomic with respect to `remove`/`replace`**.

Therefore, for statistics with reset/rotation, you need an epoch policy, snapshot, stop-the-world/quiescence, or a dedicated synchronized structure. `LongAdder.sumThenReset()` also does not guarantee an exact snapshot under concurrent updates; do not use it like an accounting transaction.

## 11. Java 17+ program: LongAdder across multiple workers

Create the file **`LongAdderFrequencyDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.LongAdder;

public class LongAdderFrequencyDemo {
    public static void main(String[] args) throws Exception {
        final int workers = 4;
        final int rounds = 2_500;

        ConcurrentHashMap<String, LongAdder> counts =
                new ConcurrentHashMap<>();
        ExecutorService pool =
                Executors.newFixedThreadPool(workers);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<?>> tasks = new ArrayList<>();

        try {
            for (int i = 0; i < workers; i++) {
                tasks.add(pool.submit(() -> {
                    start.await();
                    for (int j = 0; j < rounds; j++) {
                        counts.computeIfAbsent(
                                "java", key -> new LongAdder())
                                .increment();

                        counts.computeIfAbsent(
                                "go", key -> new LongAdder())
                                .add(2);
                    }
                    return null;
                }));
            }

            start.countDown();
            for (Future<?> task : tasks) {
                task.get();
            }

            System.out.println("java: "
                    + counts.get("java").sum());
            System.out.println("go: "
                    + counts.get("go").sum());
            System.out.println("keys: " + counts.size());
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
```

Run:

```bash
javac --release 17 LongAdderFrequencyDemo.java
java LongAdderFrequencyDemo
```

**Stdout:**

```text
java: 10000
go: 20000
keys: 2
```

**Explanation:** Four workers increment `"java"` by 1 each round across 2,500 rounds, totaling 10,000; `"go"` is incremented by 2 each round, totaling 20,000. Because main only reads after every `Future` has `get()` succeed, there are no concurrent updates when `sum()` is called. If `sum()` is read while workers are running, it is only a current observation, not an atomic snapshot.

## 12. Computing complex state: Immutable values per key

A common use case is **inventory**, **allocations**, or **quotas**. A single key may have multiple fields that must be updated consistently, such as `available` and `sold`.

Design an immutable value:

```java
record Stock(int available, int sold) {}
```

`record` is Java 16+ syntax and works with `--release 17`. Each `compute` call takes the old value and creates a **new `Stock`** containing the two consistently computed fields.

```java
map.compute("SKU-1", (key, old) -> {
    if (old == null || old.available() == 0) {
        return old;
    }
    return new Stock(
            old.available() - 1, old.sold() + 1);
});
```

This is a **method-body snippet** with `map` of type `ConcurrentHashMap<String,Stock>` and the `Stock` record declared in a valid scope.

**Why not split into two maps?** If `available` and `sold` live under two separate keys or two separate maps, two `compute` calls **do not form an atomic transaction across both variables**. When they coexist inside a single immutable value bound to one key, a single `compute` call can replace both fields **consistently at the moment the new mapping is published**.

### 12.1. Why not mutate the object inside the callback?

`compute(key, (k, stock) -> { stock.available--; stock.sold++; return stock; })` with a mutable value can cause races for threads that already hold a reference and read the value directly outside `compute`. Even though updating the *mapping* is atomic, writing multiple fields on one object **does not become an isolated transaction** for unsynchronized readers.

Immutable values help:

- No state where one field has changed and the other has not is visible through a published reference.
- Less need for manual synchronization on object contents.
- Easy to test the invariant `available + sold == constant` when logic only sells and does not restock.
- The value structure acts as a clean snapshot for one key.

However, this does **not** mean reading **multiple keys** concurrently from the map gives a consistent snapshot.

## 13. Java 17+: Competing to sell three items without overselling

Create the file **`ConcurrentInventoryDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ConcurrentInventoryDemo {
    record Stock(int available, int sold) {}

    public static void main(String[] args) throws Exception {
        ConcurrentHashMap<String, Stock> inventory =
                new ConcurrentHashMap<>();
        inventory.put("SKU-1", new Stock(3, 0));

        ExecutorService pool =
                Executors.newFixedThreadPool(8);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<?>> requests = new ArrayList<>();

        try {
            for (int i = 0; i < 8; i++) {
                requests.add(pool.submit(() -> {
                    start.await();
                    inventory.compute("SKU-1", (key, old) -> {
                        if (old == null || old.available() == 0) {
                            return old;
                        }
                        return new Stock(
                                old.available() - 1,
                                old.sold() + 1);
                    });
                    return null;
                }));
            }

            start.countDown();
            for (Future<?> request : requests) {
                request.get();
            }

            Stock finalState = inventory.get("SKU-1");
            System.out.println("sold: "
                    + finalState.sold()
                    + ", available: "
                    + finalState.available());
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
```

Run:

```bash
javac --release 17 ConcurrentInventoryDemo.java
java ConcurrentInventoryDemo
```

**Stdout:**

```text
sold: 3, available: 0
```

Although eight requests concurrently try to decrement stock, only three subtractions succeed because thereafter `available == 0` and subsequent callbacks preserve the state. `sold` is also updated within the **same new value**, preventing the two fields from diverging.

**Very important limitation:** The demo only guarantees inventory **for one key inside one process sharing one `ConcurrentHashMap`**. If the application has multiple servers/pods or needs to simultaneously update orders, wallets, and inventory in a database, `ConcurrentHashMap.compute` cannot be treated as a distributed transaction. You need storage-layer or orchestration mechanisms such as SQL transactions/optimistic locking/unique constraints/idempotency per system design.

## 14. Exceptions, null, and keeping the mapping unchanged

Errors inside callbacks must have clear semantics:

- If a `compute` / `merge` / `computeIfPresent` callback throws an unchecked exception or `Error`, the callback does not return a valid value and **the existing mapping is not modified by that invocation**. The exception is thrown to the caller.
- For `computeIfAbsent`, if the callback throws an unchecked exception, the absent mapping remains unset.
- If the callback returns `null`, that is **not an exception**; it is the rule **do not create / remove the mapping**.
- If `merge` receives a **null incoming value**, CHM throws `NullPointerException` before any merge can occur.
- If the key or callback function is null in these methods, CHM throws `NullPointerException`.

**Note on exceptions and side effects:** The "mapping unchanged" guarantee applies only to **the mapping of the CHM being operated on**. If the callback already sent an email, wrote to a file, deducted money, or mutated an external object before throwing an exception, those side effects **are not rolled back** by CHM. Therefore callbacks should be pure / free of significant side effects.

### 14.1. `Math.addExact` to detect overflow

`Integer::sum` uses standard `int` addition, which can **overflow** silently when the sum exceeds the `int` range without throwing an exception. If the application must detect overflow, you can use:

```java
counts.merge("total", 1, Math::addExact);
```

This is a method-body snippet with `counts` of type `ConcurrentHashMap<String,Integer>`. When addition overflows, `Math.addExact` throws `ArithmeticException`; in a `merge` operation on a present mapping, the old mapping is preserved. For long-lived, high-frequency counts, consider `Long`, `LongAdder`, or an appropriate domain structure.

However, `merge` only calls the callback when the key is present; if absent, the incoming value is installed directly without calling `addExact`. This is fine for incrementing by 1, but may be wrong if the incoming value itself violates domain rules; validate inputs before calling.

## 15. Java 17+ program: Callback failures and null signals

Create the file **`ConcurrentMapFailureDemo.java`**:

```java
import java.util.concurrent.ConcurrentHashMap;

public class ConcurrentMapFailureDemo {
    public static void main(String[] args) {
        ConcurrentHashMap<String, Integer> map =
                new ConcurrentHashMap<>();
        map.put("stable", 9);

        boolean failedCompute = false;
        try {
            map.compute("stable", (key, old) -> {
                throw new IllegalArgumentException("invalid");
            });
        } catch (IllegalArgumentException ex) {
            failedCompute = true;
        }
        System.out.println("compute exception: "
                + failedCompute);
        System.out.println("stable after compute: "
                + map.get("stable"));

        boolean failedMerge = false;
        try {
            map.merge("stable", 1, (old, add) -> {
                throw new IllegalStateException("oops");
            });
        } catch (IllegalStateException ex) {
            failedMerge = true;
        }
        System.out.println("merge exception: "
                + failedMerge);
        System.out.println("stable after merge: "
                + map.get("stable"));

        System.out.println("null from ifAbsent: "
                + map.computeIfAbsent(
                        "missing", key -> null));
        System.out.println("missing exists: "
                + map.containsKey("missing"));

        boolean nullValueRejected = false;
        try {
            map.merge("stable", null, Integer::sum);
        } catch (NullPointerException ex) {
            nullValueRejected = true;
        }
        System.out.println("null merge value rejected: "
                + nullValueRejected);

        System.out.println("remove via compute: "
                + map.compute("stable", (key, old) -> null));
        System.out.println("stable exists: "
                + map.containsKey("stable"));
    }
}
```

Run:

```bash
javac --release 17 ConcurrentMapFailureDemo.java
java ConcurrentMapFailureDemo
```

**Stdout:**

```text
compute exception: true
stable after compute: 9
merge exception: true
stable after merge: 9
null from ifAbsent: null
missing exists: false
null merge value rejected: true
remove via compute: null
stable exists: false
```

**Group-by-group explanation:** `stable` retains its value 9 after both callback throws; `computeIfAbsent` returns null without inserting `missing`; `merge` rejects an incoming null; `compute` returning null removes `stable`. These are four distinct cases and should not be lumped together as "null breaks the map."

## 16. Major warning: Do not modify this map inside a compute callback

The `ConcurrentHashMap` Javadoc requires that **the mapping/remapping function must not modify this map during computation**. This applies to `compute`, `computeIfAbsent`, `computeIfPresent`, and `merge`.

**Anti-pattern — do not run in production:**

```java
ConcurrentHashMap<String, Integer> map =
        new ConcurrentHashMap<>();

map.computeIfAbsent("A", key -> {
    map.put("B", 1); // Violates the callback rule.
    return 2;
});
```

This is an **anti-pattern snippet**; do not rely on it to prove deterministic failure behavior. Even though it modifies a different key, `put("B",1)` is still **updating the same map** inside the callback. It can collide with internal locking/collision mechanisms, cause waiting, or break the program; do not use it.

### 16.1. Calling compute recursively on the same key

```java
// Anti-pattern: recursive update on the same ConcurrentHashMap.
map.computeIfAbsent("A", key ->
        map.computeIfAbsent("A", nestedKey -> 5));
```

This is an anti-pattern snippet; the implementation may throw `IllegalStateException` when it **detects** recursion that risks never terminating. The word "detectably" in the Javadoc is important: there is **no guarantee** every dangerous callback pattern will be detected or will always throw immediately.

**Solution:** Compute auxiliary data **before** the compute invocation, or move it to another structure/transaction with a clear contract; inside the callback, only compute the new value from `key`, `oldValue`, and pre-prepared immutable inputs. If multiple keys must be updated together, do not rely on nested `compute` calls on one map as a multi-key transaction.

### 16.2. Can a callback call a read API of the map?

The documentation specifically forbids **modifying** the map inside the callback and advises keeping the callback short. Although some read calls might work, **do not design callbacks that depend on a snapshot of other keys**, because the map undergoes concurrent updates and has no whole-map atomic snapshot. If logic depends on multiple keys, a higher-level synchronization/transaction mechanism is needed rather than assuming reads inside the callback are stable.

### 16.3. How dangerous is putting blocking I/O in a callback?

When a callback runs for a long time, the Javadoc warns that some other update operations may be blocked. This not only reduces throughput, it also easily introduces **lock-ordering / resource-cycle** issues when the callback waits on another task that needs to update the same map. Separate data loading, complex computation, and side effects from the callback when low latency is required.

Some cache applications need "only one thread invokes the loader," yet the loader is slow. In those cases, design **single-flight via a per-key future**, a dedicated cache loader, or a caching library mechanism; do not stuff a long HTTP call into `computeIfAbsent` and assume the map will still behave well under load.

## 17. Mutable values: Why a synchronized map is not enough

Retrieving a mutable value from CHM does not grant permission to **mutate it safely**:

```java
ConcurrentHashMap<String, java.util.List<String>> map =
        new ConcurrentHashMap<>();

map.computeIfAbsent(
        "topic", key -> new java.util.ArrayList<>())
        .add("java");
```

This is an **anti-pattern for multithreaded use**, not a recommendation. `computeIfAbsent` ensures a `List` is initialized for an absent key, but `ArrayList.add` is not thread-safe. Two threads obtaining the same list can race, corrupting data or losing elements.

### 17.1. Using thread-safe collection values

If you need **multiple values per key**, you can use a concurrent set:

```java
ConcurrentHashMap<String, java.util.Set<String>> tags =
        new ConcurrentHashMap<>();

tags.computeIfAbsent(
        "topic", key -> ConcurrentHashMap.<String>newKeySet())
        .add("java");
```

`ConcurrentHashMap.newKeySet()` creates a concurrent `Set`, suitable for unique elements per key. `ConcurrentLinkedQueue` may fit if multiple elements with duplicates are needed; `CopyOnWriteArrayList` fits when reads greatly outnumber writes and high copy cost per addition is acceptable.

**A limitation still remains:** `computeIfAbsent` returns the set reference, and then `set.add` happens **after** the map operation, not in the same transaction as `map.remove`/`replace`. If a thread removes the mapping while another thread holds the old set, new elements may be added to **a set no longer referenced by the map**.

### 17.2. What if you want to update the entire entry atomically?

You can store an **immutable value** (such as `Set.copyOf(...)` where appropriate) and create a new value inside `compute`. This protects the per-key mapping replacement, though copying the entire set on every update can be expensive. Choose the structure based on read/write frequency, snapshot needs, and mapping removal/replacement policy.

For multi-key aggregate problems requiring transactions, a CHM containing nested concurrent collections does not automatically provide cross-key atomicity.

## 18. Java 17+: Adding multiple tags to a concurrent set

Create the file **`ConcurrentMultiValueDemo.java`**:

```java
import java.util.Set;
import java.util.TreeSet;
import java.util.concurrent.ConcurrentHashMap;

public class ConcurrentMultiValueDemo {
    public static void main(String[] args) {
        ConcurrentHashMap<String, Set<String>> tags =
                new ConcurrentHashMap<>();

        tags.computeIfAbsent(
                "topic",
                key -> ConcurrentHashMap.<String>newKeySet())
                .add("java");

        tags.computeIfAbsent(
                "topic",
                key -> ConcurrentHashMap.<String>newKeySet())
                .add("concurrency");

        System.out.println("topic tags: "
                + new TreeSet<>(tags.get("topic")));
    }
}
```

Run:

```bash
javac --release 17 ConcurrentMultiValueDemo.java
java ConcurrentMultiValueDemo
```

**Stdout:**

```text
topic tags: [concurrency, java]
```

`ConcurrentHashMap.newKeySet` provides a thread-safe set, while `new TreeSet<>(...)` is **used solely to print in a deterministic order** after the demo operations have completed. `ConcurrentHashMap` and its key sets **do not guarantee iteration order**, so tests should not assert natural order without sorting explicitly.

## 19. Per-key atomicity does not span multiple keys

A dangerous misconception is:

```java
balances.compute("A", (key, old) -> old - amount);
balances.compute("B", (key, old) -> old + amount);
```

This is an **architectural anti-pattern** with hypothetical `balances` and `amount`. Both `compute` calls are atomic **for each individual key**, but the overall "transfer money from A to B" is **not atomic across the two keys**:

- Another thread can observe A debited while B has not yet been credited.
- If the second step throws an error, the total balance can become unbalanced.
- If multiple servers have separate in-memory maps, no single CHM synchronizes data across processes.
- If A and B are the same key or the amount exceeds the balance, business invariants must also be checked.

**Do not use `ConcurrentHashMap` as a distributed financial transaction store.** When multi-key or multi-entity consistency is required, choose database transactions, domain-level locks, single-key state design when feasible, or an orchestration protocol with compensation/idempotency suited to the system.

### 19.1. What is thread-safe in CHM?

CHM guarantees individual map operations per its contract, and per-key happens-before for retrievals observing updated values. It does **not**:

- Automatically synchronize mutable state inside any `V`.
- Provide an atomic snapshot of all entries while the map is changing.
- Turn a caller's sequence of `get`, `containsKey`, `put` into a transaction.
- Guarantee keys follow any particular iteration order.
- Persist data across crashes/process restarts like a database.
- Ensure multiple maps in two processes share data.

### 19.2. Iterators, size, and mappingCount under concurrent updates

CHM's Iterator/Spliterator are designed to be **weakly consistent**: they may reflect elements observed at or after iterator creation, but are **not an atomic snapshot**. They do not throw `ConcurrentModificationException` merely because other threads update the map. `size`, `isEmpty`, `containsValue`, or `mappingCount` during writes may reflect **transient/estimated state**.

Do not make critical decisions like "if `size < quota` then `put`" assuming the check and update are atomic. Place the quota condition into an appropriate state/transaction, or use another admission control mechanism.

## 20. Comparing compute and merge with CAS operations on the map

`ConcurrentMap` also has useful methods:

| API | When is it appropriate? | Difference from compute/merge |
| --- | --- | --- |
| `putIfAbsent(key, value)` | Insert an already-built value if key is absent | Does not call a factory; value may be computed redundantly |
| `replace(key, expectedOld, newValue)` | CAS-like replace if mapping equals expected value | Caller controls retry loop if needed |
| `remove(key, expectedValue)` | Remove only if value still equals expected | Useful to avoid removing a value just replaced by another thread |
| `compute(key, fn)` | General per-key RMW | Callback sees current old value and returns new state |
| `computeIfAbsent(key, fn)` | Initialize on absence | Skips factory if already present |
| `merge(key, incoming, fn)` | Add/combine incoming with old | Callback does not run when absent |
| `computeIfPresent(key, fn)` | Modify existing mapping only | Does not create a new entry |

`replace(key, expectedOld, newValue)` and `remove(key, expectedValue)` are very useful conditional update primitives when operating based on a previously read state. However, if multiple fields/values must be kept consistent simultaneously, an immutable record with `compute` or an appropriate transaction remains easier to express.

### 20.1. When you want "check then act"

The snippet:

```java
if (!map.containsKey(key)) {
    map.put(key, value);
}
```

is not atomic under concurrent updates, so another thread can interleave after `containsKey`. Use `putIfAbsent` when the value is ready or `computeIfAbsent` when initialization on absence is needed.

Similarly, if you want to remove when the value is still a specific version, `remove(key, expectedValue)` is safer than `if (Objects.equals(map.get(key),expected)) map.remove(key)`.

### 20.2. Why not synchronize the entire map?

Locking externally around the map with `synchronized` serializes caller operations and forfeits concurrency benefits if the lock is too coarse. `compute`/`merge` let you express **a per-key update** directly via CHM's contract. However, when you truly must protect **invariants across multiple keys**, a shared synchronization mechanism or transaction may be necessary; do not leave data incorrect out of fear of locks.

## 21. Performance and operability

All three methods are **correctness** tools before they are speed optimizations. Actual runtime depends on:

- **Per-key contention**: A "hot" key updated by all threads will experience more contention than distributed keys.
- **Callback cost**: A slow computation makes other update operations wait longer, sometimes affecting keys sharing a bin.
- **HashCode quality**: Keys with high hash collisions cause extra contention and degrade performance.
- **Map size/resizing**: Resizing, allocating new values, and GC can impact latency.
- **Boxing overhead**: `Integer`/`Long` continually allocate/box values, which must be considered at high load.
- **Data shape**: `LongAdder` uses striped counter cells, trading extra memory for throughput under contention.
- **Value creation count**: `computeIfAbsent` initializes only when absent, whereas `putIfAbsent(key, expensiveCreate())` evaluates `expensiveCreate()` before the call even if the key is already present.
- **External resources**: Blocking DB/HTTP calls inside a callback are usually far worse than a few additions.

### 21.1. Choosing a structure by requirement

| Requirement | Direction to consider |
| --- | --- |
| Exact per-key Integer increment | `merge(key,1,Integer::sum)` or `compute` |
| Cheap object initialization when absent | `computeIfAbsent` |
| High-frequency hot-key counting | `ConcurrentHashMap<K, LongAdder>` |
| Adjusting complex single-key state | `compute` + immutable value |
| Multi-value needing concurrent mutation | `ConcurrentHashMap.newKeySet()` / suitable concurrent collection |
| Remove if value still equals expected | `remove(key, expectedValue)` |
| Atomic multi-key update | Domain transaction/lock, **not just CHM.compute** |
| Cache loading slow I/O data | Cache library / single-flight / async architecture, short callbacks |
| Lookup only with no updates | Immutable/read-only map may be simpler than CHM |

### 21.2. Benchmarking without misconceptions

When comparing `merge` with `LongAdder`, measure throughput and latency with a **realistic key distribution**: one hot key differs from many rare keys. JMH helps with microbenchmarking; application load tests evaluate GC, memory, request latency, contention, and downstream effects. Do not conclude `LongAdder` is always faster than `merge` for every traffic pattern; under low contention, implementation overhead and entry count may decide.

### 21.3. Warnings about `null`, overflow, and memory

All keys/values stored in CHM must be non-null. When using `Integer`, summing large numbers can overflow. With `LongAdder`, `sum()` is not an atomic snapshot during updates; with a reference to a mutable object, accessing its contents must still obey that object's thread-safety contract.

## 22. Boundary test suite to include

| Case | Main expectation |
| --- | --- |
| `compute` on absent key | Callback invoked with `old=null` |
| `compute` on present key | Callback sees non-null `old` |
| `compute` callback returns null | Removes mapping or stays absent |
| `computeIfAbsent` first time | Can initialize a non-null mapping |
| `computeIfAbsent` second time when present | Factory does not run |
| `computeIfAbsent` returns null | Creates no mapping |
| `computeIfAbsent` throws error | Absent mapping is not created |
| `computeIfPresent` when absent | Callback does not run |
| `computeIfPresent` returns null | Removes mapping |
| `merge` when absent | Installs incoming value, callback does not run |
| `merge` when present | Callback receives old and incoming |
| `merge` callback returns null | Removes mapping |
| `merge` null incoming value | `NullPointerException` |
| Compute/merge callback throws RuntimeException | Present mapping remains unchanged |
| Multiple workers `compute(key,+1)` | No lost updates, exact total |
| Multiple workers `merge(key,1,Integer::sum)` | No lost updates, exact total |
| `computeIfAbsent` factory same key | When callback produces non-null and mapping is not removed, only one value is created |
| Multiple workers `LongAdder.increment` | Exact total after joining workers |
| Recursive update in callback | Do not do it; must test architecture avoids it, do not expect deadlock to always be auto-detected |
| Single-key inventory | Non-negative if callback enforces condition |
| Remove/replace mapping while mutable value in use | Needs additional policy, do not assume atomic |
| Hash collisions / many keys | Check latency under load; do not assume other keys are never blocked |
| Reading size/iteration during updates | Do not assume consistent snapshot |
| Multiple maps/servers | Do not expect distributed atomicity |

**Testing principle:** When demonstrating concurrency, use `CountDownLatch` to orchestrate contention, `Future.get()` to surface errors and wait for completion, and then assert **invariant results**. Do not write tests relying on `Thread.sleep` or thread names/order assuming the scheduler always behaves the same.

## 23. Java 17+: Key-based computation contract test

Create the file **`ConcurrentMapBoundaryChecks.java`**. The `check` method explicitly throws `AssertionError`, independent of the `-ea` flag.

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

public class ConcurrentMapBoundaryChecks {
    static void check(boolean valid, String message) {
        if (!valid) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        ConcurrentHashMap<String, Integer> map =
                new ConcurrentHashMap<>();

        check(map.compute("k", (key, old) ->
                        old == null ? 1 : old + 1) == 1,
                "compute absent");
        check(map.compute("k", (key, old) ->
                        old == null ? 1 : old + 1) == 2,
                "compute present");
        System.out.println("Compute: PASS");

        AtomicInteger calls = new AtomicInteger();
        check(map.computeIfAbsent("seed", key -> {
                    calls.incrementAndGet();
                    return 4;
                }) == 4, "ifAbsent first");
        check(map.computeIfAbsent("seed", key -> {
                    calls.incrementAndGet();
                    return 99;
                }) == 4, "ifAbsent second");
        check(calls.get() == 1, "factory called twice");
        check(map.computeIfAbsent(
                        "none", key -> null) == null,
                "null factory");
        check(!map.containsKey("none"), "unexpected null key");
        System.out.println("ComputeIfAbsent: PASS");

        check(map.merge("sum", 3, Integer::sum) == 3,
                "merge insert");
        check(map.merge("sum", 4, Integer::sum) == 7,
                "merge sum");
        check(map.merge(
                        "sum", 1, (old, add) -> null) == null,
                "merge remove");
        check(!map.containsKey("sum"), "not removed");
        System.out.println("Merge: PASS");

        check(map.computeIfPresent(
                        "k", (key, old) -> old + 3) == 5,
                "ifPresent");
        check(map.compute(
                        "k", (key, old) -> null) == null,
                "compute remove");
        check(!map.containsKey("k"), "compute did not remove");
        System.out.println("Removal: PASS");

        boolean rejected = false;
        try {
            map.merge("seed", null, Integer::sum);
        } catch (NullPointerException ex) {
            rejected = true;
        }
        check(rejected, "null merge value accepted");
        System.out.println("Null validation: PASS");

        check(map.get("seed") == 4, "seed changed");
        System.out.println("All checks: PASS");
    }
}
```

Run:

```bash
javac --release 17 ConcurrentMapBoundaryChecks.java
java ConcurrentMapBoundaryChecks
```

**Stdout:**

```text
Compute: PASS
ComputeIfAbsent: PASS
Merge: PASS
Removal: PASS
Null validation: PASS
All checks: PASS
```

This test suite verifies the **API boundary cases when executed sequentially**. It should be combined with `ConcurrentKeyAtomicityDemo` and `LongAdderFrequencyDemo` for same-key contention, `ConcurrentInventoryDemo` for value invariants, and load/domain-rule tests when the product actually handles concurrent requests. It does not claim CHM solves multi-key transactions.

## 24. Common mistakes to avoid

1. **Using `get(key)` then `put(key, old+1)` across multiple threads:** each call is thread-safe, but the sequence is not atomic and can lose updates.
2. **Thinking `computeIfAbsent` always runs the callback:** if the key already exists, the callback does not run.
3. **Thinking `compute` only runs when the key exists:** the callback runs when absent too, with `old=null`.
4. **Thinking the `merge` callback runs when absent:** when absent, the incoming value is installed directly.
5. **Confusing `merge` callback parameters as `(key,old)`:** they are `(old,incoming)`.
6. **Using `old + 1` in `compute` without handling `old=null`:** can cause `NullPointerException` on unboxing.
7. **Thinking returning `null` from a callback stores `key->null`:** CHM forbids null values; `null` signals do not create / remove the mapping.
8. **Passing incoming `null` to `merge` to request removal:** throws NPE; to remove conditionally, have the remapping callback return `null` or use `remove`/`compute`.
9. **Using `computeIfAbsent` to cache a null result:** `null` is not stored; subsequent calls can keep recomputing.
10. **Believing the factory runs at most once over the key's entire lifetime:** removals, errors, or returning `null` can cause the factory to run again on a later invocation.
11. **Assuming the once-per-invocation callback guarantee applies to all `ConcurrentMap`s:** default implementations can retry the callback under contention.
12. **Modifying the same CHM inside a callback:** violates the contract and can trigger `IllegalStateException` or cause waiting/deadlock.
13. **Calling slow I/O APIs inside a callback:** can block other updates and increase latency.
14. **Performing financial/HTTP side effects inside a callback:** CHM does not roll back external actions when the callback throws an exception.
15. **Storing an `ArrayList` in CHM and having multiple threads call `list.add`:** CHM does not make mutable values thread-safe.
16. **Calling `computeIfAbsent(...).increment()` with `LongAdder` and thinking the whole chain is atomic with `remove(key)`:** incrementing happens on the separate value, not atomically with entry removal.
17. **Using `LongAdder` for atomic quota checks:** `sum()` is not an atomic snapshot under concurrent updates.
18. **Using `size() < limit` then `put` to enforce a cap:** the check and `put` are separate operations.
19. **Believing two `compute` calls on two keys form a transaction:** there is no multi-key atomicity guarantee.
20. **Believing an in-RAM map synchronizes across multiple pods:** each process has its own memory unless a shared mechanism is used.
21. **Using `Integer::sum` for large counts without considering overflow:** `int` addition can overflow; consider `long`/`Math.addExact`/`LongAdder`.
22. **Believing `computeIfPresent`'s callback runs when the key is absent:** it only runs when present.
23. **Assuming a CHM iterator reflects a fixed snapshot:** it is weakly consistent and does not guarantee whole-map consistency at one instant.
24. **Printing `map.toString` directly and asserting order:** CHM does not guarantee iteration order.
25. **Using `putIfAbsent(key, expensiveCreate())` thinking the factory runs only when absent:** `expensiveCreate()` is evaluated before calling `putIfAbsent`.
26. **Using `merge(key,-1,Integer::sum)` to decrement quota without checking absence:** if absent, it inserts `-1`.
27. **Splitting multi-field logic across multiple values/keys and expecting global consistency:** requires an immutable value under one key or a different transaction mechanism.
28. **Ignoring callback exceptions:** the update may not happen, and the caller must handle it.
29. **Thinking CHM `compute` guarantees updates on all other keys are non-blocking:** collisions/coordination details may make some writers wait.
30. **Increasing thread count to optimize a hot key:** the bottleneck is per-key contention; design appropriate counters/concurrency patterns.
31. **Removing a `LongAdder` while workers are still incrementing it:** threads may increment the old detached object, losing visible counts.
32. **Thinking every `LongAdder.sum()` chart during live updates is a consistent snapshot:** the Javadoc explicitly notes `sum` is not an atomic snapshot.
33. **Using an unsynchronized structure as a map cache in a multithreaded service:** CHM makes sense when concurrent writes/reads actually occur; if data is read-only, an immutable map can be simpler.
34. **Assuming `compute`/`merge` return the old value:** they return the new value, or `null` if no mapping remains.
35. **Not awaiting `Future.get` in concurrency tests:** can read early or silently ignore worker exceptions.

## 25. API selection checklist before code review

- [ ] Am I **initializing on absence**, **adding/merging**, or performing a **general state transition**?
- [ ] If only initializing when absent, is `computeIfAbsent` suitable?
- [ ] If adding/merging a non-null incoming value, is `merge` simpler than `compute`?
- [ ] If I need to check the absent state, return null/remove, or apply complex conditions, is `compute` clearer?
- [ ] Does the callback **handle `old=null` properly** when using `compute`?
- [ ] Do I understand that returning `null` differs from passing `null` to `merge`?
- [ ] Is the callback truly **short, simple, free of blocking I/O**, and not modifying this map itself?
- [ ] Are there external side effects inside the callback that an exception would fail to fully roll back?
- [ ] Is the value **immutable**, or does it have its own thread-safety mechanism when mutated by multiple threads?
- [ ] Does the update need atomicity on **one key** or **multiple keys/services**?
- [ ] Am I misusing `size`/iteration as a snapshot or concurrency precondition?
- [ ] Am I using `LongAdder` because profiling showed sufficient contention, and do I understand `sum` is not atomic?
- [ ] If removing/replacing a value concurrently with mutating that value, is there a protective policy?
- [ ] Is there any overflow risk for `Integer`/`Long` data?
- [ ] Do unit tests cover absent, present, null, exceptions, and callback call counts?
- [ ] Do concurrency tests use latches/futures and assert totals after workers finish?
- [ ] Am I relying on **`ConcurrentHashMap`**'s contract rather than misattributing it to every `ConcurrentMap` implementation?
- [ ] If the application spans multiple processes/DBs, are transactions/locks/idempotency scoped properly?

## 26. Review questions

1. Why are `ConcurrentHashMap.get` and `put` individually thread-safe, yet a `get -> put` sequence can lose increments?
2. Is `compute("x",(k,old)->...)` called when the key is absent? What is `old`?
3. Does `computeIfAbsent` call the factory when the key already has a non-null value?
4. Does `merge("x",1,Integer::sum)` with an absent key call `Integer::sum`?
5. Does `merge`'s callback receive `(key,old)` or `(old,incoming)`?
6. When a remapping callback returns null for `compute` or `merge`, what happens to an existing entry?
7. Why is `merge(key,null,fn)` different from the callback returning null?
8. When `computeIfAbsent`'s factory returns null, does the key stay absent? Can a subsequent call run the factory?
9. With a `ConcurrentHashMap<K,LongAdder>`, does `increment` occur under CHM's internal lock or on the `LongAdder` object?
10. Why is `LongAdder.sum()` unsuitable as an atomic snapshot while multiple threads are updating?
11. Why is `computeIfAbsent(k, x -> new ArrayList<>()).add(v)` not automatically safe for multiple threads?
12. May a `computeIfAbsent` callback update another key of the same CHM?
13. How does an exception from a `compute`/`merge` callback affect the old mapping? Does it roll back database side effects?
14. Do two `compute` calls on accounts A/B form a money transfer transaction?
15. When should you use `putIfAbsent` instead of `computeIfAbsent`?
16. Why must multithreaded tests await `Future.get` before asserting results?
17. In the 3-unit quota example, can eight concurrent requests oversell past three if `compute` is used properly with an immutable record?
18. Do `ConcurrentMap` default methods necessarily share the same callback invocation count guarantee as `ConcurrentHashMap` overrides?

**Suggested answers:** (1) Two threads can read the same `old` and overwrite each other. (2) Yes; `old=null` because CHM contains no null values. (3) No. (4) No; it inserts 1 directly. (5) `old,incoming`. (6) Removes the mapping if present; absent stays absent. (7) `merge` requires non-null incoming and throws NPE when null. (8) Remains absent, and a later call may run it again. (9) On `LongAdder`; creating the new value is the atomic part of `computeIfAbsent`. (10) `sum` is not an atomic snapshot. (11) `ArrayList` is not thread-safe. (12) No; the callback must not modify that map. (13) The mapping is preserved; external side effects are not rolled back. (14) No. (15) When the value is already prepared and only conditional insertion is needed. (16) To wait for workers to finish/propagate errors before checking final results. (17) No, `sold` is at most three if all updates go through the same shared key/map with a proper callback. (18) No; check the implementation.

**Conclusion:** `ConcurrentHashMap.compute`, `computeIfAbsent`, and `merge` are tools for **atomic updates per key mapping**. `compute` fits general state transitions, `computeIfAbsent` initializes on absence, and `merge` combines incoming values. A `null` callback return is a **signal not to create / to remove**, not a stored value. Callbacks must be **short and must not modify the map**, and atomicity does not extend to mutable values, multiple keys, or multiple processes. For hot counters, `LongAdder` is useful if snapshot limits are understood; for complex single-key state, immutable values + `compute` help preserve invariants. Combining unit tests for absent/present/null/exception cases with concurrency tests using latches and Futures keeps code correct and maintainable on modern Java.

## Official Java documentation still applicable

- `ConcurrentHashMap` (Java SE 26): specific contract for `compute`, `computeIfAbsent`, `computeIfPresent`, `merge`, atomic invocation, short callbacks, and prohibition on recursive map updates: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html
- `ConcurrentMap` (Java SE 26): interface contract, default methods that may retry under contention: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentMap.html
- `Map` (Java SE 26): general semantics of compute/merge and null: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html
- `LongAdder` (Java SE 26): `increment`, `add`, `sum`, and snapshot limitations: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html
- `AtomicInteger` (Java SE 26): atomic counter and `compareAndSet` when value-level synchronization is needed: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html
- `CountDownLatch` / `Future` / `ExecutorService`: building concurrency tests with waiting, error propagation, and cleanup: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountDownLatch.html and https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html

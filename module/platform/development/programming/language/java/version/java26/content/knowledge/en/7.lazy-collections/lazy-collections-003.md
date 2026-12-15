# Pre-defining list size or key sets

> **Update milestone: November 27, 2026.** This hands-on guide uses the current JDK 27 preview APIs: `List.ofLazy(int, IntFunction)` and `Map.ofLazy(Set, Function)`. Both APIs remain in Preview under JEP 531 (Lazy Constants, Third Preview) and are not yet stable Java SE APIs. The content focuses on two fixed data domains: the element count of a List and the key set of a Map.

## 1. Objective

In many applications, we know in advance how many positions a list has or which keys a Map will contain, yet we do not need to compute all values right at initialization time. For example:

- A list of 24 shards, where each shard is created only when a request needs that shard.
- A list of report pages with a predetermined page count, where each page's content is built on demand.
- A configuration map for a known set of routes, where each configuration is loaded only when the corresponding route is accessed.
- A cache for a finite set of product codes or parameters, where values are computed on first read.

Java 27 provides two preview factories to model this directly:

| Factory | Pre-defined domain | Value-computing function |
|---|---|---|
| `List.ofLazy(size, computingFunction)` | Number of elements and indexes from `0` to `size - 1`. | `IntFunction<? extends E>`, taking the index. |
| `Map.ofLazy(keys, computingFunction)` | Key set passed in when creating the Map. | `Function<? super K, ? extends V>`, taking the key. |

Both create structurally unmodifiable collections. Values are computed only when accessed, and the computing function is called at most once per index or key, even when multiple threads concurrently access the same element.

## 2. API status and usage conditions

`List.ofLazy` and `Map.ofLazy` are Java Platform Preview APIs. They were introduced in JDK 26 and continue under the JDK 27 preview contract with JEP 531. They must not be treated as stable APIs or assumed to be present by default in every JDK.

| Version | How to interpret |
|---|---|
| JDK 26 | The lazy collection factories first appeared as preview features. |
| JDK 27 | Remain Preview APIs; must be compiled and run with preview enabled. |
| Future JDKs | Must check the Preview API List and Javadoc of that exact version; do not assume preview signatures or behavior stay unchanged. |

Compile and run with JDK 27:

```text
javac --release 27 --enable-preview -Xlint:preview LazyCollectionsDemo.java
java --enable-preview LazyCollectionsDemo
```

Both compiler and runtime must use JDK 27. You cannot compile preview code with JDK 26 and run it on a JDK 27 runtime as if they share the same contract. When upgrading the JDK, recompile and address preview changes.

## 3. Pre-defining List size with List.ofLazy

### 3.1. Signature and execution model

API signature:

```java
static <E> List<E> ofLazy(
        int size,
        IntFunction<? extends E> computingFunction
)
```

When calling the factory, the application provides:

- `size`: the fixed size of the list.
- `computingFunction`: the function that creates an element when an index is accessed for the first time.

Example:

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicIntegerArray;

record ReportPage(int pageNumber, String title) {}

public class LazyListExample {
    private static final int PAGE_COUNT = 12;

    private static final AtomicIntegerArray COMPUTE_COUNTS =
            new AtomicIntegerArray(PAGE_COUNT);

    private static final List<ReportPage> PAGES =
            List.ofLazy(PAGE_COUNT, index -> {
                COMPUTE_COUNTS.incrementAndGet(index);
                System.out.println("Building page " + index);
                return new ReportPage(
                        index,
                        "Report page " + (index + 1)
                );
            });

    public static void main(String[] args) {
        System.out.println("Size = " + PAGES.size());

        // Only index 7 is computed on this access.
        ReportPage page = PAGES.get(7);
        System.out.println(page.title());

        // Same index: returns the already-computed value.
        System.out.println(PAGES.get(7) == page);

        // Index 2 has not been requested, so the supplier for index 2 has not run.
        System.out.println("Count[2] = " + COMPUTE_COUNTS.get(2));
        System.out.println("Count[7] = " + COMPUTE_COUNTS.get(7));
    }
}
```

Sample output:

```text
Size = 12
Building page 7
Report page 8
true
Count[2] = 0
Count[7] = 1
```

`size()` reports the number of positions right when the List is created. It does not need to build all elements. Only calling `get(index)` requests computing that index's value. Unaccessed indexes do not need to be computed yet.

### 3.2. Important rules of List.ofLazy

- Size is fixed at creation time; elements cannot be added, removed, or replaced.
- Valid indexes range from `0` to `size - 1`; out-of-range access throws `IndexOutOfBoundsException`.
- A negative size causes the factory to throw `IllegalArgumentException`.
- The computing function must not be `null`; passing `null` throws `NullPointerException`.
- Elements must not be `null`. If the function returns null, that index transitions to an error state.
- Each index is computed at most once. Multiple threads concurrently accessing an index currently being computed wait for the result or for abnormal termination of the computation.
- The List is unmodifiable, supports random access, and `subList()` / `reversed()` views preserve laziness for their respective elements.
- The returned lazy List is not Serializable.
- The List belongs to value-based collections; do not use the List instance itself as a synchronization lock and do not depend on instance identity.

List.ofLazy is suitable when the index domain is fixed and each position can be created independently. It is unsuitable for lists whose element count grows and shrinks with business logic.

### 3.3. Views and operations that can trigger element computation

The following operations do not have the same cost:

| Operation | Requires computing values? |
|---|---|
| `size()` | Does not require computing elements. |
| `get(i)` | Computes the element at index `i` if not yet present. |
| `subList(from, to)` | Creates a view; elements are still computed when accessed through the view. |
| `reversed()` | Creates a reversed-order view; elements are still computed when accessed. |
| Iterating the entire List | Will access and compute all traversed elements. |
| `equals()`, `hashCode()`, `toString()` | May trigger computation of one or more elements. |

A common observation mistake is logging the entire List immediately after creation:

```java
System.out.println(PAGES);
```

`toString()` may access elements to build the string, causing many or all pages to be initialized. Therefore, when testing lazy behavior, log only `size()` or specific indexes; do not log the whole collection if you want unaccessed elements to remain uncomputed.

## 4. Pre-defining Map key sets with Map.ofLazy

### 4.1. Signature and execution model

API signature:

```java
static <K, V> Map<K, V> ofLazy(
        Set<? extends K> keys,
        Function<? super K, ? extends V> computingFunction
)
```

The application must know the possible keys in advance. When creating the Map, the key domain is fixed; the corresponding value is computed only on first access.

Example:

```java
import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;

record RouteConfig(String path, int timeoutSeconds) {}

public class LazyMapExample {
    private static final AtomicInteger COMPUTE_COUNT =
            new AtomicInteger();

    private static final Set<String> ROUTE_KEYS =
            Set.of("profile", "orders", "billing");

    private static final Map<String, RouteConfig> ROUTES =
            Map.ofLazy(ROUTE_KEYS, key -> {
                COMPUTE_COUNT.incrementAndGet();
                System.out.println("Loading route " + key);

                return switch (key) {
                    case "profile" ->
                            new RouteConfig("/api/profile", 2);
                    case "orders" ->
                            new RouteConfig("/api/orders", 4);
                    case "billing" ->
                            new RouteConfig("/api/billing", 5);
                    default -> throw new IllegalArgumentException(
                            "Unsupported route: " + key
                    );
                };
            });

    public static void main(String[] args) {
        // Keys are already known at Map creation time.
        System.out.println(ROUTES.keySet());

        // Value for orders is computed on first access.
        RouteConfig orders = ROUTES.get("orders");
        System.out.println(orders);

        // Subsequent read retrieves the same value.
        System.out.println(ROUTES.get("orders") == orders);

        // A key outside the declared domain has no mapping.
        System.out.println(ROUTES.get("unknown"));

        System.out.println("Computed values = " + COMPUTE_COUNT.get());
    }
}
```

Key print order is not guaranteed. Sample output:

```text
[profile, billing, orders]
Loading route orders
RouteConfig[path=/api/orders, timeoutSeconds=4]
true
null
Computed values = 1
```

Key points to read accurately:

- `keySet()` represents the pre-defined keys; it does not need to compute all values.
- `get("orders")` requests the value for key `orders`.
- Reading the same key again returns the initialized value.
- `get("unknown")` returns null because that key is not in the declared key set. This is not a null value produced by the computing function.

### 4.2. Rules of Map.ofLazy

- The key set is fixed when calling the factory; the Map does not support adding or removing keys.
- Values are computed per key on first access.
- Each key is computed at most once, even when multiple threads concurrently access the same key.
- A null key, null Set, or null computing function causes the factory to throw `NullPointerException`.
- Null values are disallowed; a function returning null transitions that mapping to an error state.
- If the key Set is modified after creating the Map, the returned Map does not reflect that change.
- The key Set must use `equals()` as its equivalence relation, or its comparator must be consistent with `equals()`; otherwise, behavior is undefined.
- The Map does not guarantee key iteration order.
- The Map is unmodifiable and not Serializable.
- The Map belongs to value-based collections; do not use the Map instance itself as a synchronization lock and do not depend on instance identity.

**Keep keys stable.** If a key is a mutable object and mutating the object changes `equals()` or `hashCode()`, Map behavior may no longer be well-defined. Prefer String, enums, or records with stable components as keys.

### 4.3. Views and operations that can trigger values

| Operation | Behavior |
|---|---|
| `keySet()` | Returns a view of the known key domain; does not need to compute values. |
| `containsKey(key)` | Checks whether the key belongs to the Map domain. |
| `get(key)` | Computes the value if the key exists and the value has not yet been computed. |
| `values()` | Values in the view are computed when accessed. |
| `entrySet()` | Values in the entry view are also computed when accessed. |
| `equals()`, `hashCode()`, `toString()` | May trigger computation of one or more values. |

Be careful when calling:

```java
System.out.println(ROUTES);
System.out.println(ROUTES.values());
System.out.println(ROUTES.entrySet());
```

These operations may require values to build display output or perform comparisons. They can negate laziness benefits if the goal is to initialize only a few keys.

## 5. Comparing index domain and key domain

| Criterion | `List.ofLazy` | `Map.ofLazy` |
|---|---|---|
| Pre-defined domain | Integer size `size`. | Set of keys. |
| Element identifier | Integer index. | Key. |
| Computing function | `IntFunction`. | `Function`. |
| Value computation timing | First access to index. | First access to key. |
| At-most-once guarantee unit | Each index. | Each key. |
| Structural mutation | Cannot add/remove/replace elements. | Cannot add/remove/modify mappings. |
| Ordering | By List index. | No key order guaranteed. |
| Views | `subList()`, `reversed()` remain lazy. | `values()`, `entrySet()` remain lazy. |
| Serialization | Not Serializable. | Not Serializable. |

API selection guide:

- Data naturally modeled by position, such as shard 0 through shard N-1: use List.
- Data modeled by identifier, such as route name or enum: use Map.
- If the element domain is unknown up front or changes frequently: use a mutable collection or an appropriate cache structure.

## 6. Exercise 1 — Creating a fixed-size shard list

A service has 8 logical shards. Each shard holds a connection-managing object and is created only when a request targets that shard.

```java
import java.util.List;

record Shard(int id, String name) {}

final class ShardRegistry {
    private static final int SHARD_COUNT = 8;

    private static final List<Shard> SHARDS =
            List.ofLazy(SHARD_COUNT, id -> {
                System.out.println("Initialize shard " + id);
                return new Shard(id, "shard-" + id);
            });

    static Shard shard(int id) {
        return SHARDS.get(id);
    }

    static int shardCount() {
        return SHARDS.size();
    }
}
```

Try calling:

```java
System.out.println(ShardRegistry.shardCount());
System.out.println(ShardRegistry.shard(3));
System.out.println(ShardRegistry.shard(3));
System.out.println(ShardRegistry.shard(6));
```

Observations:

- Size is 8 from the beginning.
- Shard 3 is initialized only once.
- Shard 6 is initialized when accessed.
- Shards 0, 1, 2, 4, 5, and 7 do not need to be initialized yet.

Do not use an index derived from user input without bounds checking. If a request can supply an index outside 0–7, validate it and return a clear business error before calling `get()`.

## 7. Exercise 2 — Configuration map for a fixed route set

An API gateway has a route set known at startup. Each route's configuration can be read from a configuration source when the route is actually called.

```java
import java.util.Map;
import java.util.Set;

record GatewayRoute(String path, int maxAttempts) {}

final class GatewayRoutes {
    private static final Set<String> ROUTE_KEYS =
            Set.of("users", "payments", "reports");

    private static final Map<String, GatewayRoute> ROUTES =
            Map.ofLazy(ROUTE_KEYS, GatewayRoutes::load);

    private static GatewayRoute load(String key) {
        System.out.println("Load route configuration: " + key);

        return switch (key) {
            case "users" -> new GatewayRoute("/v1/users", 2);
            case "payments" -> new GatewayRoute("/v1/payments", 1);
            case "reports" -> new GatewayRoute("/v1/reports", 3);
            default -> throw new IllegalArgumentException(key);
        };
    }

    static GatewayRoute route(String key) {
        return ROUTES.get(key);
    }

    static boolean supports(String key) {
        return ROUTES.containsKey(key);
    }
}
```

Try calling:

```java
System.out.println(GatewayRoutes.supports("payments"));
System.out.println(GatewayRoutes.route("payments"));
System.out.println(GatewayRoutes.supports("unknown"));
System.out.println(GatewayRoutes.route("unknown"));
```

Verify that checking whether a key is supported does not build the route configuration. Only retrieving the value invokes the computing function.

Do not use Map.ofLazy as a plugin registry if plugins can be registered or unregistered at runtime. This Map's key set is fixed once the factory is called.

## 8. Exercise 3 — Testing concurrency on the same index and key

Each index/key has its own lazy state. Threads competing for the same index or key wait for the result of a single computation.

Example testing the same index:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicIntegerArray;

record WorkerSlot(int index) {}

public class LazyListConcurrency {
    public static void main(String[] args) throws Exception {
        int workers = 32;
        int targetIndex = 4;
        var counts = new AtomicIntegerArray(8);

        List<WorkerSlot> slots = List.ofLazy(8, index -> {
            counts.incrementAndGet(index);
            return new WorkerSlot(index);
        });

        var ready = new CountDownLatch(workers);
        var start = new CountDownLatch(1);

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<WorkerSlot>> results =
                    new ArrayList<>(workers);

            for (int i = 0; i < workers; i++) {
                results.add(executor.submit(() -> {
                    ready.countDown();
                    start.await();
                    return slots.get(targetIndex);
                }));
            }

            ready.await();
            start.countDown();

            WorkerSlot first = results.getFirst().get();
            for (Future<WorkerSlot> result : results) {
                if (result.get() != first) {
                    throw new AssertionError("Different values");
                }
            }
        }

        System.out.println("Compute count = " + counts.get(targetIndex));
    }
}
```

Expected output:

```text
Compute count = 1
```

You can create a similar exercise for Map by having all workers call `routes.get("payments")` and using an `AtomicInteger` to count how many times the computing function runs.

For different indexes or different keys, do not design suppliers assuming all computations run sequentially. Treat independent computations as potentially concurrent and avoid sharing unsynchronized mutable state.

## 9. Error handling and common pitfalls

Lazy List and lazy Map share an error contract similar to LazyConstant:

| Scenario | Behavior |
|---|---|
| Function throws unchecked exception | Element/key transitions to error state; first call throws `NoSuchElementException` with original exception as cause. |
| Re-accessing failed element/key | Throws `NoSuchElementException` without cause; message includes class name of original error. Function does not re-run. |
| Function returns null | Throws `NoSuchElementException` with `NullPointerException` as cause; null is not stored. |
| Function recursively calls same index/key | Throws `NoSuchElementException` with `IllegalStateException` as cause. |
| Multiple threads access computing element | Competing threads wait until value is computed or computation fails. |

Example of a List whose function returns null:

```java
List<String> names = List.ofLazy(3, index -> null);

try {
    names.get(1);
} catch (java.util.NoSuchElementException error) {
    System.out.println(error.getCause().getClass().getSimpleName());
}
```

Expected output:

```text
NullPointerException
```

If the data domain must represent potentially absent values, return an `Optional` object instead of null:

```java
import java.util.List;
import java.util.Optional;

List<Optional<String>> aliases =
        List.ofLazy(4, index -> Optional.empty());
```

With Map, `get(key)` returns null when the key is not in the declared domain. However, if the key exists and the function returns null, that is an initialization error. Use `containsKey(key)` to distinguish a nonexistent key from a key whose value needs to be computed.

## 10. Comparison with other structures

### 10.1. List.ofLazy vs. ArrayList

| Need | Suitable choice |
|---|---|
| Fixed number of positions, elements created by index on demand, no structural mutation | `List.ofLazy` |
| Adding, removing, replacing elements per business logic | `ArrayList` |
| All values already available and an unmodifiable snapshot is desired | `List.copyOf` |

`ArrayList` typically initializes elements when the application adds them. It does not automatically memoize the result of a function per index.

### 10.2. Map.ofLazy vs. computeIfAbsent

`Map.computeIfAbsent` is an operation on an existing Map. It is suited when keys can arise at runtime and the Map can change. `Map.ofLazy` is suited when the key set is already known and does not change.

| Criterion | `Map.ofLazy` | `computeIfAbsent` |
|---|---|---|
| Key domain | Fixed at creation. | Can add new keys. |
| Structure | Unmodifiable. | Implementation-dependent; usually a mutable Map. |
| When computed | First access to value of a declared key. | When key has no mapping or mapping is null. |
| Null from function | Error; key transitions to error state. | Does not record mapping; next call can recompute. |
| Unchecked exception | Error state; next call does not re-invoke function. | Exception thrown; no mapping recorded, next call can retry. |
| Use when | Lookup table with a fixed key domain. | Dynamic cache or registry. |

Do not replace a dynamic cache with Map.ofLazy simply to get laziness. First confirm whether the key domain is genuinely finite and fixed, as well as the retry policy after failures.

### 10.3. Lazy collections vs. Stream

A Stream pipeline is also lazy at intermediate operations, yet it is not a List with a pre-existing fixed size and indexes, nor does it automatically guarantee per-index/key memoization. When you need a random-access collection that can be read repeatedly and remembers each element after the first read, a lazy collection fits better. When you need single-pass data pipeline processing, Stream fits better.

## 11. Memory, side effects, and performance

### 11.1. The computing function may be retained

A lazy List holds a strong reference to the computing function at least until all elements have been successfully initialized or transitioned to an error state. A lazy Map also retains the computing function while uncomputed values remain. Once all elements have completed or entered an error state, the implementation note states that the function is no longer strongly held and can be reclaimed by the garbage collector.

For a partially accessed List or Map, the computing function may remain retained for the entire lifetime of the collection. If the lambda captures a service, class loader, or large object graph, those objects may also remain reachable. Keep the function lean and capture only dependencies that are truly needed.

If a lambda captures a large service graph, the collection can keep that graph in memory longer than expected. Avoid capturing unnecessary large objects. For Map, keys are also retained in the collection throughout the Map's lifetime.

### 11.2. Unmodifiable does not mean deep immutable

The collection prevents adding, removing, or replacing elements. Yet the returned objects themselves may still be mutable:

```java
record MutableHolder(java.util.List<String> values) {}

List<MutableHolder> holders =
        List.ofLazy(1, index ->
                new MutableHolder(new java.util.ArrayList<>())
        );

holders.get(0).values().add("changed");
```

The List structure stays unchanged, while the contents of the inner object changed. If an immutable snapshot is needed, return immutable objects or defensive copies in the computing function.

### 11.3. Constant folding is an optimization opportunity, not a guarantee

After a value is computed, the JVM may optimize repeated reads of the value via constant folding in suitable reference structures. Favorable conditions include a reference path from a `static final` field through trusted fields to a lazy collection or lazy constant.

That does not mean every call to `List.get()` or `Map.get()` is guaranteed to be folded into a constant. The JVM decides based on implementation, bytecode, initialization state, and JIT optimizations. Do not write code assuming lazy collections are always faster than eager collections.

When measuring performance:

- Separate collection creation cost, first element access cost, and post-initialization access cost.
- Use JMH or an appropriate benchmark harness; avoid drawing conclusions from a single `nanoTime()` loop.
- Keep benchmark results observable to prevent dead-code elimination.
- Run enough forks and warm-ups for JIT stabilization.
- Measure heap and retained objects if the computing function captures many objects.
- Compare against `ArrayList`, `List.copyOf`, `Map.of`, or an appropriate cache under the same workload.

## 12. Comprehensive exercises

Run using JDK 27 with preview enabled:

1. Create a lazy List with 1,000 positions. Access only indexes 2, 17, and 999; record how many times the computing function runs.
2. Call the already-accessed indexes again and verify each index is computed only once.
3. Create a lazy Map with 5 configuration keys. Access two keys; verify the remaining keys have not yet been computed.
4. Test a nonexistent key and a key whose function returns null. Explain why the two cases yield different results.
5. Modify the original key Set after creating the Map and observe that the Map does not reflect that change.
6. Access the same index/key from 32 virtual threads; verify the function runs once for that unit.
7. Call `toString()` or iterate the entire collection; observe that values can be initialized unexpectedly.
8. Test a function that throws an exception and re-access it; confirm the error state does not auto-retry.
9. Compare with `computeIfAbsent` on a mutable Map when the function throws an exception or returns null.
10. Measure eager vs. lazy initialization time for a workload accessing only a small fraction of elements.

Results table:

| Experiment | Data to record | Expected result |
|---|---|---|
| 1,000-element List | Accessed indexes, function run count | Only requested indexes are computed. |
| Repeated access | Per-index count | At most once per index. |
| 5-key Map | Accessed keys, function run count | Only requested keys are computed. |
| Out-of-domain key | `containsKey`, `get` | No mapping; `get` returns null. |
| Null from function | Exception and cause | Error state with NullPointerException as cause. |
| Multiple threads on same key/index | Count and object identity | Function runs once; same unit receives same value. |
| `toString()` / iteration | Counts before and after | May trigger multiple values. |
| Throwing function | Exception on attempt 1/attempt 2 | Subsequent call does not re-invoke function. |
| Eager vs. lazy | Startup, first access, retained heap | Conclusion based on access ratio and real workload. |

## 13. API selection checklist

- [ ] Can the element count be determined up front as an integer? If yes, consider `List.ofLazy`.
- [ ] Can the key set be determined up front as a Set? If yes, consider `Map.ofLazy`.
- [ ] Does the collection need keys or elements added/removed at runtime? If yes, choose a mutable collection.
- [ ] Can the function return null or require retries? Design `Optional` and an explicit error policy.
- [ ] Can the function run concurrently for different indexes/keys? Protect shared mutable state.
- [ ] Is there any risk of the function blocking indefinitely or recursing? Handle this before placing it in a lazy collection.
- [ ] Is logging or debugging printing the entire collection? Check because doing so can trigger computing many values.
- [ ] Does anything depend on serialization or key ordering? These two lazy collections are not Serializable and Map does not guarantee iteration order.
- [ ] Are build and runtime both preview-enabled on the same JDK 27? Recheck when upgrading.
- [ ] Have you benchmarked the actual workload instead of assuming lazy is always faster?

## Official references

- [JEP 531: Lazy Constants (Third Preview)](https://openjdk.org/jeps/531)
- [List API — Java SE 27, List.ofLazy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html)
- [Map API — Java SE 27, Map.ofLazy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html)
- [LazyConstant API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html)
- [Java SE 27 Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html)
- [javac Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [java Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)

# Memoization in Multithreaded Environments with Mutable Inputs

A promotional pricing function may have to traverse thousands of line items, normalize product codes, and look up price tables. If multiple requests share **the same input**, storing computed results avoids redoing the work. This technique is **memoization**: caching the result of a computation to reuse when encountering **the same arguments by value**.

Problems arise when **multiple threads call the function concurrently**, or **the input changes after being cached**:

~~~java
// Conceptual idea, not a safe implementation for all cases:
// if (cache.containsKey(input)) return cache.get(input);
// Result result = expensiveCalculation(input);
// cache.put(input, result);
// return result;
~~~

With a shared `HashMap`, concurrent reads/writes are unprotected. Even when replacing `HashMap` with `ConcurrentHashMap`, we must still answer: **Does "same key" really mean same data and same result?** If the key is a `List` or a mutable object, the answer may be no.

This lesson belongs to the **Performance and Resources** chapter, **FUNCTIONAL_PROGRAMMING** module. Beyond improving speed, we apply thinking around **pure functions**, **immutable data**, **higher-order functions**, **composition**, reasoning about **side effects**, and the trade-offs of bringing functional techniques into multithreaded Java systems.

After this lesson, you can:

- Describe conditions for memoization to preserve **computation meaning**, and the difference between memoization and an expiring cache.
- Identify bugs caused by **mutable keys**, mutable values, unstable `equals`/`hashCode`, or computations depending on clocks, databases, and external state.
- Analyze **atomic cache population**, `computeIfAbsent`, cache stampedes, visibility, publication, recursion, and exceptions.
- Design **immutable snapshots**, **versioned keys**, **content-addressed keys**, and invalidation policies when sources change.
- Distinguish **container thread-safety** from business correctness and snapshot consistency.
- Evaluate speed, latency, memory, lock contention, TTL, eviction, and data copying costs.
- Write a **Java 17** program with a multithreaded cache and JUnit tests for same-key concurrency, post-cache mutation, changing keys, computation errors, and non-leaking mutable references.

Examples use Java 17. Short code snippets may be standalone section illustrations; a **complete program** and test suite are presented in the case study section. Do not treat illustrative benchmarks or timing values as measurements of a specific production environment.

## 1. What Is Memoization and What Is It Not?

Suppose a function:

\[
f : X \rightarrow Y
\]

is called repeatedly with the same `x`. Memoization attempts to avoid recomputing `f(x)` by storing a mapping:

~~~text
call f(x)
   |
   v
  cache contains key(x)?
     | yes                | no
     v                    v
return cached y      calculate y=f(x)
                           |
                           v
                       store key -> y
                           |
                           v
                       return y
~~~

If `f` is a **pure function**, a properly hidden cache can change **computation cost** without altering **return values**. However, internal cache state remains mutable at runtime: whether the memoized function behaves equivalently to a pure function depends on **accurate keys, immutability, no leaked state**, and error/resource conditions.

### 1.1. Memoization Differs from Caching External Data

| Aspect | Memoization of Computation | Caching Data from External Sources |
| --- | --- | --- |
| Stored value | Result `f(x)` | Copy/state of database, HTTP, file... |
| Dependencies | Primarily arguments and function logic | Depends on source state and fetch timestamp |
| Invalidation | May be unnecessary if inputs and algorithm are truly stable | Usually needs TTL, versions, change events, or protocol consistency |
| Main risks | Mutable keys, mutable values, missing dependencies in key | Staleness, races with source updates, invalidation failures |

A function reading live stock prices from an API is **an I/O, time-dependent function**. Caching its output without putting timestamp/data version into the contract is no longer memoization in the sense of substituting for a pure function.

### 1.2. Memoization Does Not Equal Lazy Evaluation

**Lazy evaluation** defers computation until needed. **Memoization** reuses a result after it is computed. Some systems combine both (*call-by-need*), yet Java lambdas, `Supplier<T>`, or Streams do not automatically cache results across multiple uses.

~~~java
java.util.function.Supplier<Integer> supplier = () -> 2 * 3;

System.out.println(supplier.get()); // 6
System.out.println(supplier.get()); // 6
// Supplier.get() may execute the computation twice.
~~~

To achieve *lazy + memoized*, you need an implementation storing initialized state, with explicit thread-safety and error policies.

## 2. Correctness Condition: "Same Key" Must Yield the Same Result

A correct cache requires the property:

\[
\operatorname{key}(x_1)=\operatorname{key}(x_2)
\quad\Rightarrow\quad
f(x_1)=f(x_2)
\]

within the scope of **fixed dependencies**. This is the core condition: if two input states have **equal keys yet must yield different results**, the cache will return wrong stale results.

The converse is **not mandatory**: two distinct keys can happen to produce the same result. That only increases misses/memory, without necessarily breaking correctness.

### 2.1. Put Every Dependency Affecting Results into the Key

Example:

~~~java
long calculatePrice(String productId, int quantity) {
    return quantity * currentCatalog.priceFor(productId);
}
~~~

The result depends not only on `productId` and `quantity`, but also on **the current price catalog**. Caching by `(productId, quantity)` becomes wrong after the catalog updates.

Options:

- Add a **catalog version** with a unique-per-update contract to the key.
- Pass an **immutable catalog snapshot** as part of the arguments/key.
- Invalidate all affected entries when the catalog changes, using a proper synchronization protocol.
- Explicitly adopt a policy **accepting stale data within a time bound** if business rules allow.

No method named `memoize` automatically understands these hidden dependencies.

### 2.2. Distinguish Input Value from Object Identity

~~~text
Order@A: sku="JAVA", quantity=2
Order@B: sku="JAVA", quantity=2
~~~

If the function depends only on `sku` and `quantity`, two objects at different addresses share the same **business value**. Caching by **reference identity** misses reuse opportunities. Conversely, if one object mutates from quantity 2 to 3 while keyed by identity, the stale entry gets reused erroneously.

Choose keys from **the necessary and sufficient data set**, not trivially from references or `toString()`.

## 3. Why Does a Mutable Key Break HashMap?

An easily reproducible bug uses `ArrayList` as a key:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

List<String> key = new ArrayList<>(List.of("A"));
Map<List<String>, Integer> cache = new HashMap<>();

cache.put(key, 10);
System.out.println(cache.get(key)); // 10

key.add("B");
// NO LONGER A STABLE CONTRACT for the key in HashMap.
// cache.get(key) may return null, even using the same key object.
~~~

`List.hashCode()` depends on its elements. Mutating the list after `put` can give a new `hashCode` differing from the one used when placing the entry in its bucket. Lookups may search the wrong bucket; removals and updates also become unpredictable.

**Remember:** the cache does not necessarily throw an exception to warn you. It may silently miss, recompute, and store another entry, inflating memory and giving wrong results.

### 3.1. Replacing HashMap with ConcurrentHashMap Does Not Cure Mutable Keys

~~~java
java.util.concurrent.ConcurrentHashMap<List<String>, Integer> cache =
    new java.util.concurrent.ConcurrentHashMap<>();

List<String> key = new ArrayList<>(List.of("A"));
cache.put(key, 10);
key.add("B"); // Still violates stable hash/equality contract.
~~~

`ConcurrentHashMap` protects **the map structure under concurrency**, not freezing the objects used as keys. For a correct cache, ensure keys **do not change in fields participating in equality/hashing** during the entry's lifetime.

### 3.2. HashMap Also Has an Independent Thread-Safety Issue

A shared `HashMap` accessed via `get`/`put` across threads with unsynchronized concurrent writes can yield inconsistent results. **Two independent layers of bugs:**

1. **Container race**: multiple threads update a map without a synchronization protocol.
2. **Semantic race**: key data is mutated, even when using a concurrent collection.

Fixing layer 1 **does not automatically fix** layer 2.

## 4. `equals`/`hashCode`: Survival Requirements for Cache Keys

For keys used in hashed maps:

- Two keys considered equal by `equals` must have equal `hashCode`.
- `hashCode` values and `equals` outcomes must remain stable across the key's defining fields **while the key resides in the map**.
- Comparators, data normalization, nullability, and domain identity must follow consistent rules.

Broken example:

~~~java
final class MutableKey {
    String sku;
    int quantity;

    MutableKey(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableKey that
            && sku.equals(that.sku)
            && quantity == that.quantity;
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(sku, quantity);
    }
}
~~~

Because `sku` and `quantity` can change, the key is unsafe if callers still retain a reference.

Better example using a record holding only immutable values:

~~~java
record PriceKey(String sku, int quantity, long catalogVersion) {
    PriceKey {
        java.util.Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || quantity <= 0 || catalogVersion < 0) {
            throw new IllegalArgumentException("Invalid key");
        }
    }
}
~~~

`record` generates equality/hashing from its components. Because these components are `String`, `int`, and `long` with no setters, the key is value-stable.

### 4.1. A `record` Holding a Mutable Collection Remains Dangerous

~~~java
record BadKey(List<String> tags) {}

List<String> tags = new ArrayList<>(List.of("java"));
BadKey key = new BadKey(tags);

tags.add("fp"); // key.tags() contents have changed.
~~~

A `record` has final fields yet does not automatically deep-copy referenced data. Use a compact constructor to copy:

~~~java
record TagKey(List<String> tags) {
    TagKey {
        java.util.Objects.requireNonNull(tags, "tags");
        tags = List.copyOf(tags);
    }
}
~~~

When the List contains immutable `String`s, this is a sufficient snapshot for structure/values. If the list contains mutable elements, you still must convert **each element** to an immutable type.

### 4.2. Do Not Use `System.identityHashCode` as a Data Fingerprint

Identity hash relies only on object identity within one runtime, not content. If content changes while identity stays the same, identity-keyed caches risk staleness; if a new object with identical content is created, they miss.

A **content hash** also needs collision protection if used as a unique key: a finite digest cannot be assumed absolutely collision-free. For strict correctness, use complete keys, secondary value equality checks, or a clear-contract versioning mechanism.

## 5. Immutable Snapshots: Severing Links with Mutable Inputs

A practical strategy:

~~~text
MutableRequest (caller may still mutate)
             |
             | read and snapshot values
             v
ImmutableRequestSnapshot
             |
             | stable equals/hash
             v
ConcurrentHashMap<Snapshot, Result>
~~~

Example:

~~~java
import java.util.ArrayList;
import java.util.List;

record LineSnapshot(String sku, int quantity) {}
record BasketKey(List<LineSnapshot> lines) {
    BasketKey {
        lines = List.copyOf(lines);
    }
}

final class DraftLine {
    String sku;
    int quantity;
    DraftLine(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }
}

List<DraftLine> draft = new ArrayList<>(List.of(
    new DraftLine("A", 2),
    new DraftLine("B", 3)
));

BasketKey key = new BasketKey(draft.stream()
    .map(x -> new LineSnapshot(x.sku, x.quantity))
    .toList());

draft.get(0).quantity = 100;
System.out.println(key.lines().get(0).quantity()); // 2
~~~

`LineSnapshot` holds only `String` and primitive; `BasketKey` captures the List structure. Mutating `DraftLine` after creating the key does not alter captured values.

### 5.1. How Deep Should the Snapshot Be?

If `LineSnapshot` contains `List<MutableDiscount>`, `List.copyOf` only copies the list structure, while each `MutableDiscount` can keep mutating. You must snapshot meaningful fields into an immutable `DiscountSnapshot`.

### 5.2. A Snapshot Can Be Inconsistent at Creation Time

If one thread modifies `sku` and `quantity` while another thread snapshots them, the snapshot may combine values from **before/after two different updates**. `List.copyOf` is not a synchronization primitive and does not guarantee an **atomic snapshot** of the entire object graph.

To capture consistently:

- Read under **the same lock** all writers are required to hold.
- Or read an **immutable object snapshot** already safely published (e.g., via `AtomicReference`).
- Or use a properly designed consistent-read version/protocol.
- Or snapshot inside a database transaction with suitable isolation if backed by a database.

**A key remaining unchanged after creation** and **a key describing a consistent point-in-time state** are two distinct properties.

## 6. Mutable Values: Even the Right Key Can Return Wrong Results

Suppose a cache stores a `List` returned directly to callers:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;

ConcurrentHashMap<String, List<String>> cache = new ConcurrentHashMap<>();
cache.put("A", new ArrayList<>(List.of("x", "y")));

List<String> first = cache.get("A");
first.add("MUTATION");

System.out.println(cache.get("A")); // [x, y, MUTATION]
~~~

Key `"A"` is completely immutable and the map is thread-safe, yet one caller **mutated the very value object stored in the cache**.

### 6.1. Safe Strategies

| Strategy | Advantage | Limitation |
| --- | --- | --- |
| Store `List.copyOf(values)` | Disallows structural mutation | Does not deep-copy mutable elements |
| Convert to immutable records/DTOs | Severs source aliases, easy value comparison | Allocation/conversion cost |
| Defensive copy **on every get** | Callers can mutate their private copy | Repeated copying; must copy deeply enough |
| Copy-on-write/persistent structure | Shares immutable structure efficiently | Needs suitable design/library |
| Do not cache resource/handle-bearing results | Reduces lifecycle bugs | May lose caching benefit |

Do not directly cache lifecycle-bound objects such as `ResultSet`, single-use streams, connections, lazy ORM proxies, or request-scoped objects and share them across threads without explicit thread-safety and resource contracts.

### 6.2. Immutable Value Does Not Mean `final` Reference

`final List<Item>` only prevents reassigning the reference, not `add`, `remove`, or mutating `Item`. Test both **collection structure** and **mutable inner elements**.

## 7. `HashMap`, `synchronizedMap`, and `ConcurrentHashMap`

Three common choices:

| Structure | Concurrency | Use for Memoization |
| --- | --- | --- |
| `HashMap<K,V>` | Unsafe for unsynchronized multi-thread writes or read+write | Fits single-thread scope or fully lock-protected |
| `Collections.synchronizedMap(map)` | Synchronizes individual methods via wrapper | `containsKey` + `put` combo is not atomic; needs proper lock scope |
| `ConcurrentHashMap<K,V>` | Operations support concurrent access | Has atomic `computeIfAbsent`, but does not protect mutable keys/values or external dependencies |

**Common mistake**:

~~~java
if (!cache.containsKey(key)) {
    cache.put(key, expensiveCalculation(key));
}
return cache.get(key);
~~~

Even when `cache` is a `ConcurrentHashMap`, two threads can **both see absent**, and then **both compute**. Thread-safe individual operations **do not make an entire check-then-act sequence atomic**.

### 7.1. Using `computeIfAbsent` for a Synchronous Computation

~~~java
import java.util.concurrent.ConcurrentHashMap;

ConcurrentHashMap<PriceKey, Long> cache = new ConcurrentHashMap<>();

PriceKey key = new PriceKey("JAVA", 2, 10L);
long total = cache.computeIfAbsent(
    key,
    k -> Math.multiplyExact(150L, k.quantity())
);
~~~

With `ConcurrentHashMap`, `computeIfAbsent` evaluates/inserts the entry atomically, rather than stitching `containsKey` and `put` manually. Conditions: the **mapping function** must be compact, well-defined, not recursively mutate the map, and not perform side effects required to happen exactly once across failures.

## 8. `computeIfAbsent`: Practical Contract and Limits

With `ConcurrentHashMap<K,V>`:

- When the key already maps to a non-null value, returns the value **without calling the mapping function**.
- When the key is absent, mapping creation executes **atomically**. For a computation completing successfully with a non-null result, the application does not have to resolve two threads inserting two different values for the same key.
- Some updates from other threads may block while computation runs; the mapping function should be **short and simple**, avoiding long blocking if possible.
- If the mapping function **returns `null`**, no new mapping is stored. `ConcurrentHashMap` forbids `null` keys/values.
- If the mapping function **throws an unchecked exception**, no mapping is established by that call; later calls can recompute.
- **Recursive** updates to the same map inside the mapping function are unsafe and can be rejected with `IllegalStateException`.

### 8.1. Diagram of Two Threads on the Same Key

~~~text
Thread A: computeIfAbsent(K, compute)
             | absent
             v
          compute(K) -----> cached V

Thread B: computeIfAbsent(K, compute)
             | waits/joins per map contract
             v
           receives cached V
~~~

This avoids duplicate calculations **within a single map/JVM instance** for the same key when computation succeeds. It is not **distributed exactly-once** across processes, and does not solve crashes or external side effects.

### 8.2. Do Not Cache `null`: Representing Absence Intentionally

Example:

~~~java
ConcurrentHashMap<String, java.util.Optional<String>> cache =
    new ConcurrentHashMap<>();

java.util.Optional<String> name = cache.computeIfAbsent(
    "missing-user",
    id -> java.util.Optional.empty()
);
~~~

If "not found" is a valid outcome worth remembering, you can store **`Optional.empty()` as a non-null object** (*negative caching*). However, when source data can change, an empty entry **risks staleness** once the entity is created. Negative caching needs separate versioning/TTL/invalidation.

### 8.3. Do Not Use `computeIfAbsent` to Send Emails

~~~java
// Anti-pattern:
// cache.computeIfAbsent(orderId, id -> {
//     mailClient.sendConfirmation(id);
//     return "done";
// });
~~~

Within one JVM, a cache hit may prevent resending; yet on cache eviction, process restart, mapper exceptions, or multi-node clusters, side effects can repeat or be lost. **Memoization is not an idempotency or I/O transaction mechanism.**

### 8.4. Key Mapping Must Be Decoupled from External State

~~~java
PriceKey key = new PriceKey(sku, quantity, version);
long total = cache.computeIfAbsent(
    key,
    k -> pricingService.currentPrice(k.sku()) * k.quantity()
);
~~~

Here the key carries `version`, yet the mapper still reads **current price** which can change. Without guaranteeing `pricingService` returns the price **matching the exact version in the key**, the cache can store a result mislabeled with the wrong version. It is far better to **capture an immutable price-book snapshot** first and use it in **both key and computation**.

## 9. Key Data Types: Identity, Value, Version, and Digest

| Key Type | Example | When Suitable | Risks |
| --- | --- | --- | --- |
| Identity | object reference | When identity truly defines outcome and object has clear lifecycle | Content mutation does not change key |
| Value snapshot | `record Key(String sku,int qty)` | Function depends on captured values | Snapshot/hashing cost |
| Versioned key | `(entityId, revision)` | Each revision identifies retained immutable data | Version reused/wrapped, mapper reads wrong revision |
| Content-based key | Hash of canonical content + equivalence check | Large data shared across places | Collisions, inconsistent canonicalization |
| Composite key | `(inputSnapshot, rulesVersion, catalogSnapshot)` | Function has many dependencies | Large keys, expensive hashing, memory |

**No single optimal choice exists.** If computation is cheaper than computing `hashCode` of a huge key, memoization can slow things down instead of speeding them up.

### 9.1. A Version Must Represent a Consistent State

If `catalogVersion=42` yet the price table is mutated in-place while keeping version 42, the cache cannot distinguish old from new. The contract must guarantee **no version is ever reused for different content** within the cache's effective scope, and computations use the matching snapshot.

### 9.2. Immutable Data + Versioning Helps Reasoning

~~~text
PriceBookSnapshot(version=42, immutable prices)
              |
              +--> cache key holds stable snapshot/version
              |
              +--> computation reads that exact snapshot

Atomic publish PriceBookSnapshot(version=43)
              |
              v
New key -> recompute when needed
~~~

This way, "is the old result right?" is answered within **version 42's context**. A result computed for an old version remains valid for computing against that version, even if the current UI needs the newer version.

## 10. Thread-Safety Does Not Mean Business Correctness

Saying "this cache is thread-safe" can mean several things:

1. **Does not corrupt the map structure** under concurrent thread access.
2. **Does not double-compute one key** when multiple threads miss simultaneously.
3. **All readers observe safely published values** per the Java Memory Model.
4. **No mutable key or value is modified unsynchronized**.
5. **One key always maps to the same business result**, even when referenced data changes.
6. **Has update, expiration, and error policies** matching requirements.

`ConcurrentHashMap` strongly supports layer 1, and `computeIfAbsent`'s atomic mechanism solves much of layer 2; **neither class automatically delivers all the other layers**.

### 10.1. Three Bugs Sharing the Name "Race"

~~~text
Container race:
  Thread A put(K,V1)
  Thread B put(K,V2)
  Plain Map lacks synchronization

Snapshot race:
  Thread A reads sku then quantity
  Thread B updates both sku and quantity in between
  Key captures an invalid combination

Invalidation race:
  Thread A is computing from old price book
  Thread B updates price book and clears cache
  Thread A writes old result back after clear
~~~

Three bugs require **three kinds of solutions**: concurrent/atomic containers, consistent snapshots, and controlled versioning/invalidation protocols.

### 10.2. Thread-Safe Yet Still Returning Stale Data

A cache of real-time data can be completely free of data races yet still return **prices older than the contract permits**. That is a **freshness/consistency** bug, not merely a thread-safety bug.

Choosing among "always latest", "fresh at request start", and "at most X seconds stale" must be formalized as a **testable contract**.

## 11. Java Memory Model: Visibility and Safe Publication

Even after one thread finishes computing `Result`, other threads need a **safe publication** mechanism to see properly initialized state.

`ConcurrentHashMap` provides synchronization guarantees for inserting and retrieving values placed in the map. A `put` or computation placing a valid mapping establishes an appropriate happens-before relationship for subsequent threads retrieving that value. However:

- This only guarantees **publication of state properly constructed** before insertion into the map.
- If the value is mutable and a thread keeps mutating it **after publication** without synchronization, reader threads can still observe inconsistent state.
- If a constructor lets `this` escape unfinished, or keys/values hold externally mutated objects, the map cannot fix broken ownership design.

### 11.1. Finish Construction Before Publishing

~~~java
record Score(String userId, long value) {}

java.util.concurrent.ConcurrentHashMap<String, Score> cache =
    new java.util.concurrent.ConcurrentHashMap<>();

Score score = new Score("U1", 42);
cache.put("U1", score);
~~~

`Score` is a record holding `String`/`long`, with no mutable components. It is well suited as a cache value. If a value holds an `ArrayList` that was built yet can still be mutated by callers, you cannot rely on the map's concurrency alone.

### 11.2. `volatile` Does Not Create Multi-Field Snapshots

~~~java
final class MutablePrice {
    volatile long priceCents;
    volatile long version;
}
~~~

Two separate `volatile` fields guarantee certain visibility/ordering properties for **individual accesses**, but do not turn reading `(priceCents, version)` into a two-field atomic transaction. A thread can read **a price from a different version** if a writer updates between the two reads.

An easier-to-reason-about option:

~~~java
record PriceSnapshot(long version, long priceCents) {}

java.util.concurrent.atomic.AtomicReference<PriceSnapshot> current =
    new java.util.concurrent.atomic.AtomicReference<>(
        new PriceSnapshot(1, 100)
    );

PriceSnapshot observed = current.get(); // One consistent immutable object.
current.set(new PriceSnapshot(2, 120)); // Publish a new snapshot.
~~~

`AtomicReference.get()` reads a safely published reference. Readers get **one complete `PriceSnapshot`**, never mixing price and version from two different objects.

## 12. Cache Stampede and Single-Flight

**Cache stampede** occurs when many requests miss the cache together and simultaneously run an expensive computation. If calculation accesses an external service, concurrent requests can spike sharply.

~~~text
100 threads -> simultaneously miss key K
           -> 100 calls computing F(K)
           -> competing for resources
~~~

There are two separate goals:

- **Result caching:** calls **after completion** reuse the result.
- **Single-flight:** **concurrent calls while computing** wait together on one computation.

`ConcurrentHashMap.computeIfAbsent` can combine both goals for a synchronous non-null computation, yet a slow mapping function can block other map updates. For I/O-heavy computations, timeouts, or cancellation needs, a dedicated future/task mechanism offers clearer lifecycle control.

### 12.1. Cache a Future Instead of an Uncomputed Value

Idea:

~~~text
Map<K, Future<V>>

Thread A: creates Future for K -> puts into map -> computes -> completes
Thread B: sees Future for K -> awaits result
Thread C: sees Future for K -> awaits result
~~~

The map stores only a **handle to the work** before calculation runs; callers do not hold a map lock during computation.

### 12.2. Single-Flight Example Retaining Successful Results

~~~java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Function;

final class SingleFlightCache<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> values =
        new ConcurrentHashMap<>();
    private final Function<? super K, ? extends V> computation;

    SingleFlightCache(Function<? super K, ? extends V> computation) {
        this.computation = Objects.requireNonNull(computation);
    }

    V get(K key) {
        Objects.requireNonNull(key, "key");
        CompletableFuture<V> fresh = new CompletableFuture<>();
        CompletableFuture<V> existing = values.putIfAbsent(key, fresh);

        if (existing != null) {
            // If computation failed, join throws CompletionException.
            return existing.join();
        }

        try {
            V result = Objects.requireNonNull(
                computation.apply(key), "computation result"
            );
            fresh.complete(result);
            return result;
        } catch (RuntimeException | Error failure) {
            fresh.completeExceptionally(failure);
            // Remove entry only if it is still this exact Future.
            values.remove(key, fresh);
            throw failure;
        }
    }
}
~~~

**Meaning and limitations:**

- `putIfAbsent` elects **one creator** for the key when no entry exists.
- Other callers receive the registered `CompletableFuture` and await completion.
- **Successful** results remain cached for subsequent calls.
- On calculation failure, the failed entry is removed; later callers can retry.
- Waiting callers may receive `CompletionException` wrapping the cause; real systems must standardize error normalization.
- In a brief window right after removing a failed entry, a new attempt may start while the previous caller is still handling the exception; there is no guarantee of "at most one attempt per failure across all time".
- If computation hangs indefinitely, futures can block callers unboundedly because the example calls `join`; production needs timeouts, cancellation, and recovery policies.

**Specifically:** if computation for key K calls `get(K)` on the same cache and awaits K's future, the thread can deadlock on itself forever. You must forbid **same-key recursion** or implement cycle detection.

This example focuses on **synchronous computations throwing no checked exceptions** and retaining successful entries long-term. It is not a general replacement for cache libraries offering eviction, timeouts, monitoring, and lifecycles.

### 12.3. Do Not Confuse Single-Flight with Cross-Process Exactly-Once

When a process restarts or two distinct nodes handle a key, each node has its own cache. An external write invoked during computation can still repeat. If an operation must be **exactly-once per business key**, design idempotency/transactions in the target system, not just an in-memory map.

## 13. Reentrancy and Recursion in Memoization

Recursion is central in FP: Fibonacci, dynamic programming, and tree computations often memoize intermediate results. Yet caches using `computeIfAbsent` must be designed to avoid invalid **recursive map updates**.

Example to avoid:

~~~java
// WARNING: do not use recursive computeIfAbsent on the same map
// without proving safety per key and implementation.
//
// ConcurrentHashMap<Integer, Long> memo = new ConcurrentHashMap<>();
// long fib(int n) {
//     return memo.computeIfAbsent(n, k ->
//         k < 2 ? (long) k : fib(k - 1) + fib(k - 2));
// }
~~~

During recursive mapping, nested calls attempt to update the same `ConcurrentHashMap` while a computation is still active. The `ConcurrentHashMap.computeIfAbsent` contract requires that the mapping function **must not attempt to update other mappings of this map**; doing so can throw `IllegalStateException` or block depending on implementation conditions.

### 13.1. Safe Approaches: Pure Subproblems + Separate Storage Strategy

Options:

- Use **bottom-up** dynamic programming with an array/local map scoped to one call, returning an immutable value.
- Use a cache structure with an **explicitly supported recursion protocol**, detecting cycles and avoiding unsuitable per-key locking.
- Decompose subcomputations into futures forming a dependency DAG, managing loops and timeouts.
- For small inputs, accept sequential uncached computation if synchronization complexity outweighs benefits.

Not every single-threaded memoization trick can be copied verbatim from `HashMap` to `ConcurrentHashMap.computeIfAbsent`.

### 13.2. Same-Key Recursion vs. Different-Key Recursion

`K -> K` recursion is usually a direct cycle. `K -> K-1 -> ...` can be a valid algorithmic DAG, yet the concurrent cache mechanism **must still safely support nested updates**. Map contract and computation lifecycle matter just as much as the mathematical formula.

## 14. Which Outcomes Should Be Cached: Null, Empty, Errors, and Timeouts?

A computation can yield:

~~~text
Success(value)
Success(no value)
Failure(validation)
Failure(network timeout)
Cancelled
~~~

The cache policy must decide each case:

| Outcome | Cache It? | Reason |
| --- | --- | --- |
| Pure successful immutable value | Usually yes | Can be stably reused |
| "Not found" as pure result of fixed-version snapshot | Possibly | Version-accurate negative cache |
| "Not found" from live database | Only with suitable TTL/invalidation | New records can be created later |
| Deterministic validation error per input | Possibly, if error is a defined domain value | Do not mix with infrastructure exceptions |
| Transient timeout/network error | Usually not long-term | Avoid locking transient failures into long-lived results |
| Cancellation by one caller | Should not become global result | Other callers may still need the computation |

### 14.1. Exceptions Prevent Recording a Mapping

~~~java
ConcurrentHashMap<Integer, Integer> cache = new ConcurrentHashMap<>();

// Suppose for k=0 division throws ArithmeticException:
// cache.computeIfAbsent(0, k -> 100 / k);
// No entry for 0 is stored after the mapping throws an exception.
~~~

If a caller invokes the same key `0` again, computation can rerun and throw again. When an error is genuinely **deterministic** for the input, you can define `Result<Value,Error>` as an **immutable value** and cache it; yet consider size, error policy, avoiding sensitive data leaks, and rule updates.

### 14.2. `Optional.empty` as a Cached Value

~~~java
ConcurrentHashMap<String, java.util.Optional<String>> cache =
    new ConcurrentHashMap<>();

java.util.Optional<String> value = cache.computeIfAbsent(
    "K",
    key -> java.util.Optional.empty()
);
~~~

Key K now **has an entry**, with value `Optional.empty` (a non-null object). However, when looking up a time-varying source, caching empty forever can hide **newly created records** from users.

### 14.3. Errors Can Cause Side Effects to Happen Multiple Times

If a mapper both writes to a database and computes, then throws an exception **after writing**, the map writes no cache entry while the database already changed. Retries can write again. Keep mappers **pure computations**, separating I/O from memoization or designing idempotency protocols at the service layer.

## 15. Invalidation: Clearing Cache Is Insufficient If Old Computations Are Still Running

Suppose the cache key is only `productId` and computation reads a live price table:

~~~text
T1: computeIfAbsent("A") begins computing old price 100
T2: price changes to 120
T2: cache.remove("A")  // entry may not even exist yet
T1: computation finishes, stores 100 in cache
T3: lookup "A" returns 100 even though current is 120
~~~

**Deleting an entry on update** does not necessarily solve **in-flight calculations**. You must define an invalidation protocol and snapshot capture timing.

### 15.1. Versioned Keys Prevent Version-Mismatched Overwrites

~~~text
T1 reads PriceBookSnapshot v10 -> cache key (A, v10) -> result 100
T2 publishes snapshot v11      -> cache key (A, v11) -> result 120

Entry v10 remains accurate for the question "price at v10".
Requests needing fresh data must use snapshot v11.
~~~

If the whole system reads **an immutable snapshot** and uses that exact snapshot in both key and computation, old results cannot pollute new versions' keys.

This solves **snapshot-consistent computation**; the application still must decide when requests transition to new snapshots and when old-version entries are cleaned up.

### 15.2. Eviction/Invalidation Is a State Transition with Its Own Races

One thread can remove an entry while another is reading or creating a new one. If you need to guarantee "no stale results after commit time T", you need a protocol with a clear *linearization point*, or read/write under a versioning protocol. Do not just call `cache.clear()` and claim every active request now uses the new version.

## 16. TTL, LRU, Size Limits, and Memory

Memoization without eviction can grow with **the number of distinct inputs**:

~~~text
100 distinct keys  -> 100 entries
1,000,000 keys     -> up to 1,000,000 entries
Unbounded growth   -> heap and GC pressure
~~~

With keys containing large `List`s/Maps and large results, each entry can retain entire object graphs, causing steep memory growth. Never call unbounded memoization a "performance optimization" if the workload has a huge key space.

### 16.1. Eviction Strategies

| Strategy | Effect | Limitations |
| --- | --- | --- |
| Maximum size | Bounds approximate entry count | Huge entries can push memory over expectations |
| Maximum weight | Assigns weight by size/cost | Requires accurate weight estimation |
| LRU / recency | Prefers keeping recently accessed entries | Metadata/synchronization carries cost |
| TTL / expire-after-write | Drops data after a fixed lifetime | Does not guarantee freshness before TTL |
| Expire-after-access | Keeps frequently used entries | A stale hot key can stay long without versioning |
| Explicit invalidation | Proactively drops entries when data updates | Races with in-flight computations |
| Weak/soft references | Gives GC chances to reclaim in some designs | No deterministic bound on timing/retention |

A production cache can use a maintained library with **maximum size/weight, expiration, hit/miss statistics, and eviction**, such as Caffeine in the Java ecosystem; specific APIs and behavior must be verified against the version used. This lesson requires neither installing libraries nor modifying projects.

### 16.2. TTL Does Not Replace Versioning

If the price book changes after 1 second yet TTL is 10 minutes, keys holding only `productId` can return stale prices for most of the TTL window. This is **valid only** if business rules accept that maximum staleness.

If the requirement is "prices must match the latest committed update", versioned snapshots and protocol-backed invalidation fit better. TTL can supplement **memory cleanup**, not prove freshness by itself.

### 16.3. Clocks and Purity

TTL usually depends on a clock, causing "hit/miss" behavior to vary over time. That does not necessarily alter **return values** if computation is pure, yet makes **cost and evaluation timing** depend on external time. If results come from a live source, the clock can affect **values** as well.

Testing TTL should use a **controllable clock** in the cache component where supported, avoiding long `Thread.sleep` calls and flaky tests.

## 17. Real Costs: Hashing, Copying, Contention, and GC

Let:

~~~text
C = cost to compute f(x) without cache
H = cost of key creation + hash/equals + lookup
M = average amortized memory/GC/eviction cost
p = cache hit ratio
~~~

A simple per-call model:

\[
T_\text{cache}
\approx H + M + (1-p)C
\]

versus uncached:

\[
T_\text{direct} \approx C.
\]

Caching pays off when:

\[
pC > H + M.
\]

**This is an approximate model**, omitting contention, locking, stalled misses, tail latency, TTL/eviction, locality shifts, or JIT compilation.

### 17.1. Illustrative Example with Hypothetical Numbers

If:

~~~text
C = 5 ms
H = 0.1 ms
M = 0.05 ms
p = 0.8
~~~

then:

~~~text
T_cache ≈ 0.1 + 0.05 + 0.2 × 5 = 1.15 ms
T_direct ≈ 5.00 ms
~~~

In this idealized model, caching helps. Yet if `C=0.01 ms` while **snapshotting/hashing** costs `0.1 ms`, memoizing can be much slower.

### 17.2. Hit Ratio Alone Is Insufficient to Measure Tail Latency

Suppose 99% of requests hit fast, while 1% miss and invoke a multi-second service **blocking on the same key group**. A high hit ratio can coincide with **terrible p99 latency**. When evaluating, measure:

- Throughput, p50, p95, p99 latency.
- Hits/misses/load successes/load failures.
- In-flight load count and waiting callers.
- Copy/key hashing cost.
- Heap, GC, churn, entry count/weight.
- Impact of eviction bursts and cold starts.

### 17.3. Avoid Single-Run Benchmarks

JIT, GC, CPU scaling, key distributions, and thread contention make single-run `System.nanoTime()` hard to generalize. For Java microbenchmarks, JMH supports warmups, forks, dead-code elimination control, and multi-thread runs; compare real numbers, not just single timings.

## 18. Checking Purity: Is Memoization Hiding a Side Effect?

Example:

~~~java
AtomicInteger ids = new AtomicInteger();
Function<String, Integer> allocate = key -> ids.incrementAndGet();
~~~

Given the same key `"A"`, `allocate("A")` returns incrementing numbers. Memoizing it causes subsequent calls to return **an old number**, changing the function's meaning. This is no longer a behavior-preserving optimization; it **alters ID allocation semantics**.

Similarly:

- `now()` depends on time.
- `random()` depends on PRNG state unless seed/state is an input.
- `database.getCurrentBalance(accountId)` depends on database state.
- `log()` and `sendEmail()` have side effects.
- `getConfig(key)` depends on configuration version.

### 18.1. Turn Hidden Dependencies into Parameters

Instead of:

~~~java
long discount(String sku) {
    return pricingApi.currentDiscount(sku);
}
~~~

separate:

~~~java
record PricingSnapshot(long version, Map<String, Long> discounts) {
    PricingSnapshot {
        discounts = Map.copyOf(discounts);
    }
}

static long discount(PricingSnapshot prices, String sku) {
    return prices.discounts().getOrDefault(sku, 0L);
}
~~~

`discount(prices,sku)` behaves purely when `PricingSnapshot` is immutable, the map contains immutable `String`/`Long`, and there is no hidden mutable state. **Reading current prices** from the API occurs at another boundary, creating the snapshot.

### 18.2. Cache Is an Optimization, Not the Source of Truth

There should be a computation function independent of caching:

~~~text
pureCompute(inputSnapshot, policySnapshot) -> immutableResult

Memoized wrapper:
  snapshot -> key -> lookup or pureCompute -> result
~~~

All business invariants must be verifiable on the computation function itself; the cache merely helps avoid recomputation. This allows:

- Testing correctness independently of hits/misses.
- Disabling caching while debugging without changing business logic.
- Comparing cached/uncached outputs on identical datasets.
- Trying different cache strategies without modifying domain calculations.

## 19. Key Strategy: Full Snapshot or Identifying Version?

An important architectural question: **should the key hold all data or only a version identifier?**

~~~text
Option A: key = (orderSnapshot, completePriceBookSnapshot)
Option B: key = (orderSnapshot, immutablePriceBookVersion)
Option C: key = contentHash(orderSnapshot, priceBook)
~~~

### 19.1. Key Containing Full Snapshot

Pros:

- Different contents will not accidentally share a key due to accidental version reuse.
- Easy to explain with `record`/`equals`: the key is literally the values computation depends on.
- Within a single JVM, well suited for demos and small datasets.

Trade-offs:

- `hashCode()` of a large Map or List can be expensive on every lookup.
- Entries may hold references to substantial immutable contents, increasing heap.
- Two price books with equivalent content in different objects still satisfy `equals`, yet comparing many fields has cost.

### 19.2. Key by Immutable Version

Pros:

- Small key, fast hashing, retains minimal object graphs in the map.
- Easy to clean up by version or tenant.

**Mandatory conditions:**

1. Versions must never be reused for two different datasets while old entries exist.
2. Computation runs on **the exact snapshot corresponding to the key's version**.
3. Publishing version and snapshot must be synchronized—never reading a new version paired with old data.
4. There is a memory/invalidation policy for unused versions.

If any condition is unmet, `(productId, version)` is merely **a label that looks stable**, not a business-valid key.

### 19.3. Content Hashes Are Not Magic Signatures

A SHA-256 digest has minuscule collision probability when used properly, yet is not an **absolute mathematical guarantee of zero collisions**. To use a digest as a public key or for data requiring strict proof, select canonical serialization, algorithm versioning, and appropriate equivalence verification policies. Never use `Object.hashCode()` as a persistent content digest across processes.

## 20. Case Study: Mutable Cart, Snapshot Price Book, Memoized Report

### 20.1. Problem Statement

A draft shopping cart can mutate `sku` or `quantity` as the user edits it. Each request must compute a monetary report against **a consistent cart state** and **an immutable price book**. Identical pairs of snapshots can reuse results.

Requirements:

1. `DraftOrder` is mutable at **the boundary layer**, yet all mutations and snapshot creation synchronize on the object's own lock.
2. `OrderSnapshot` holds `List<Line>` where `Line` is an immutable record; snapshots must **sever aliases** to mutable lines.
3. `PriceBook` is an immutable snapshot copying the price map; `version` component is retained for revision tracking.
4. `CacheKey` uses **both full `OrderSnapshot` and `PriceBook`** so it does not rely solely on assuming version uniqueness.
5. `computePure(key)` computes amounts solely from values in the key; reads no global current price, clock, or I/O.
6. `MemoizedPricing` uses `ConcurrentHashMap.computeIfAbsent`, storing immutable `Receipt`s without leaking mutable lists or objects.
7. Source mutations after a call produce a new snapshot/key; old results remain valid values for old snapshots.
8. For **same key, successful non-null computation**, concurrent callers on the same map share the stored result.
9. Totals use `BigInteger` so summing many lines never overflows `long`; unit prices remain non-negative `long`.

### 20.2. Complete Java 17 Program

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

public final class MemoizedPricingDemo {

    // Line item snapshot: holds only immutable values.
    record Line(String sku, int quantity) {
        Line {
            sku = Objects.requireNonNull(sku, "sku")
                .strip()
                .toUpperCase(Locale.ROOT);

            if (sku.isEmpty() || quantity <= 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }
    }

    record OrderSnapshot(List<Line> lines) {
        OrderSnapshot {
            Objects.requireNonNull(lines, "lines");
            lines = List.copyOf(lines);
        }
    }

    // Mutable source without exposing direct List/line references.
    static final class DraftOrder {
        private static final class MutableLine {
            String sku;
            int quantity;

            MutableLine(String sku, int quantity) {
                this.sku = sku;
                this.quantity = quantity;
            }
        }

        private final List<MutableLine> lines = new ArrayList<>();

        synchronized void addLine(String sku, int quantity) {
            Line checked = new Line(sku, quantity);
            lines.add(new MutableLine(
                checked.sku(), checked.quantity()
            ));
        }

        synchronized void changeQuantity(int index, int quantity) {
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity <= 0");
            }
            lines.get(index).quantity = quantity;
        }

        synchronized void changeSku(int index, String sku) {
            Line checked = new Line(sku, lines.get(index).quantity);
            lines.get(index).sku = checked.sku();
        }

        // All writers must go through this same lock.
        synchronized OrderSnapshot snapshot() {
            List<Line> captured = lines.stream()
                .map(x -> new Line(x.sku, x.quantity))
                .toList();
            return new OrderSnapshot(captured);
        }
    }

    record PriceBook(long version, Map<String, Long> prices) {
        PriceBook {
            if (version < 0) {
                throw new IllegalArgumentException("version < 0");
            }
            Objects.requireNonNull(prices, "prices");

            for (Map.Entry<String, Long> e : prices.entrySet()) {
                String sku = Objects.requireNonNull(
                    e.getKey(), "price sku"
                );
                Long cents = Objects.requireNonNull(
                    e.getValue(), "price cents"
                );
                if (sku.isEmpty()
                        || !sku.equals(sku.strip().toUpperCase(Locale.ROOT))
                        || cents < 0) {
                    throw new IllegalArgumentException("Invalid price book");
                }
            }

            // Snapshot map structure; String/Long are immutable.
            prices = Map.copyOf(prices);
        }
    }

    // Key includes the actual computation data, not just mutable IDs.
    record CacheKey(OrderSnapshot order, PriceBook priceBook) {
        CacheKey {
            Objects.requireNonNull(order, "order");
            Objects.requireNonNull(priceBook, "priceBook");
        }
    }

    record LineTotal(
        String sku,
        int quantity,
        long unitPriceCents,
        BigInteger lineAmountCents
    ) {
        LineTotal {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(lineAmountCents, "lineAmountCents");
        }
    }

    record Receipt(
        List<LineTotal> lines,
        BigInteger totalCents
    ) {
        Receipt {
            Objects.requireNonNull(lines, "lines");
            Objects.requireNonNull(totalCents, "totalCents");
            lines = List.copyOf(lines);
        }
    }

    // Functional core: unaware of cache, locks, I/O, or time.
    static Receipt computePure(CacheKey key) {
        List<LineTotal> amounts = key.order().lines().stream()
            .map(line -> {
                Long price = key.priceBook().prices().get(line.sku());
                if (price == null) {
                    throw new IllegalArgumentException(
                        "Unknown SKU: " + line.sku()
                    );
                }
                BigInteger lineAmount = BigInteger
                    .valueOf(price)
                    .multiply(BigInteger.valueOf(line.quantity()));

                return new LineTotal(
                    line.sku(), line.quantity(), price, lineAmount
                );
            })
            .toList();

        BigInteger total = amounts.stream()
            .map(LineTotal::lineAmountCents)
            .reduce(BigInteger.ZERO, BigInteger::add);

        return new Receipt(amounts, total);
    }

    // Cache is an optimization wrapper, carrying no pricing rules.
    static final class MemoizedPricing {
        private final ConcurrentHashMap<CacheKey, Receipt> cache =
            new ConcurrentHashMap<>();
        private final AtomicInteger computationCount =
            new AtomicInteger();

        Receipt price(DraftOrder draft, PriceBook priceBook) {
            Objects.requireNonNull(draft, "draft");
            Objects.requireNonNull(priceBook, "priceBook");

            // Snapshot first: never use DraftOrder as key.
            OrderSnapshot frozen = draft.snapshot();
            CacheKey key = new CacheKey(frozen, priceBook);

            return cache.computeIfAbsent(key, stable -> {
                // Counter only observes computation invocations.
                computationCount.incrementAndGet();
                return computePure(stable);
            });
        }

        int computationCount() {
            return computationCount.get();
        }

        int cacheSize() {
            return cache.size();
        }
    }

    public static void main(String[] args) {
        DraftOrder draft = new DraftOrder();
        draft.addLine(" java ", 2);
        draft.addLine("FP", 1);

        Map<String, Long> mutablePrices = new HashMap<>();
        mutablePrices.put("JAVA", 100L);
        mutablePrices.put("FP", 200L);

        PriceBook bookV1 = new PriceBook(1L, mutablePrices);
        MemoizedPricing memoized = new MemoizedPricing();

        Receipt first = memoized.price(draft, bookV1);
        Receipt repeated = memoized.price(draft, bookV1);

        System.out.println(first.totalCents());      // 400
        System.out.println(repeated.totalCents());   // 400
        System.out.println(memoized.computationCount()); // 1

        // Mutate source AFTER capturing the first snapshot.
        draft.changeQuantity(0, 3);
        Receipt changedOrder = memoized.price(draft, bookV1);
        System.out.println(changedOrder.totalCents()); // 500
        System.out.println(first.totalCents());        // 400

        // Mutating source map DOES NOT alter created PriceBook.
        mutablePrices.put("JAVA", 900L);
        System.out.println(bookV1.prices().get("JAVA")); // 100

        // Publish another PriceBook snapshot.
        PriceBook bookV2 = new PriceBook(
            2L, Map.of("JAVA", 150L, "FP", 200L)
        );
        Receipt changedPrices = memoized.price(draft, bookV2);
        System.out.println(changedPrices.totalCents()); // 650
        System.out.println(memoized.computationCount()); // 3
    }
}
~~~

### 20.3. Why Is the Key Right When DraftOrder Changes?

Before mutation:

~~~text
OrderSnapshot([(JAVA,2),(FP,1)])
  + PriceBook(version=1, JAVA=100, FP=200)
  -> CacheKey A -> Receipt total=400
~~~

After `draft.changeQuantity(0,3)`:

~~~text
OrderSnapshot([(JAVA,3),(FP,1)])
  + PriceBook(version=1, JAVA=100, FP=200)
  -> CacheKey B != A -> Receipt total=500
~~~

Key point: **the cache does not hold mutable `DraftOrder`**, only `OrderSnapshot` with immutable `Line`s. Key A does not change after DraftOrder is edited, so the old entry still means "price of the cart before editing".

### 20.4. Why Does Changing the Price Book Not Pollute Old Entries?

`PriceBook` captures the `Map` with `Map.copyOf`, and `String`/`Long` components are immutable. Mutating `mutablePrices` afterward does not change `bookV1`. `bookV2` is an object with a different value; the key holds the entire `PriceBook`, so the new key **does not collide** with the old key even if book contents changed while version accidentally stayed the same.

**Trade-off:** when a price book has hundreds of thousands of SKUs, putting the entire Map into `CacheKey.equals/hashCode` can be very costly. Production code can use **an immutable version ID guaranteed unique** and a version-indexed snapshot store, while maintaining the exact contracts analyzed in Section 19.

### 20.5. Why Does a Synchronized Snapshot Make Sense?

All methods mutating `DraftOrder.lines` and `DraftOrder.snapshot()` are **synchronized on the same instance**. While one thread captures a snapshot, writers using those methods cannot mutate the list during snapshot reads. Thus `sku` and `quantity` for every line are read within a **shared critical section**.

Never grant callers direct access to `MutableLine` or `List<MutableLine>` to write without holding the lock; opening such an API invalidates this proof.

### 20.6. Receipt Values Disallow Structural Mutation

`Receipt` stores `List.copyOf` of `LineTotal`. Each `LineTotal` contains only `String`, `int`, `long`, and `BigInteger`, all immutable values as used in this lesson. Thus callers cannot mutate `Receipt` by modifying `DraftOrder`, changing the old price map, or calling `receipt.lines().add(...)`.

A different `Report` holding `List<MutableDiscount>` would require deep-copying/converting elements, rather than merely repeating `List.copyOf`.

### 20.7. Computation Counter Is Not Business Logic

`AtomicInteger` in the wrapper only **observes how many cache misses were computed**. It has measurement side effects; hence the overall wrapper is not a pure function at the implementation level. Still, **the `Receipt` value** equals `computePure` for the same key when the cache behaves properly.

In production, metrics must also be low-overhead with clear collection policies; never use this counter as a **unique ID**, billing charge, or proof of exactly-once execution.

## 21. One Call, One Snapshot: Choosing "As Of" Semantics

If a user modifies the cart **while** pricing is running, two calls can capture two different snapshots:

~~~text
Thread A: draft.snapshot() -> quantity=2
Thread B: changeQuantity(3)
Thread C: draft.snapshot() -> quantity=3

Thread A computes with snapshot quantity=2
Thread C computes with snapshot quantity=3
~~~

This is **not necessarily a bug**. Each call computed consistently against the snapshot it captured under the lock. However, if the API promises **"results must reflect changes committed prior to returning the response"**, you need an additional **post-compute version check, retry, or transaction protocol**.

### 21.1. Policy Accepting Older Snapshots

A reasonable contract:

> Each computation uses a snapshot of the cart and price book captured at the start of processing; if the user edits the cart after snapshot capture, subsequent requests will compute against the new snapshot.

Under this contract, snapshot-keyed caching is valid and straightforward to test. If linearization with another update transaction is required, design beyond `ConcurrentHashMap`.

### 21.2. When "Latest Only" Is Required

You can attach a `revision` incremented whenever the draft changes under lock, then after computing **check whether revision** still matches the start; if changed, re-snapshot/recompute up to a retry bound. However:

- Ensure revision and data updates share **the same synchronization protocol**.
- Retries can fail to terminate if the source mutates continuously.
- Define timeout/abort policies and response semantics.

Do not describe a "read version before and after" check as an atomic snapshot if writers do not follow the same protocol.

## 22. JUnit: Testing Same Key, Mutable Input, and Price Data

Place the test class in **the same package** as `MemoizedPricingDemo`. The example below uses JUnit Jupiter 5; dependencies and test runners must be configured in a real project.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class MemoizedPricingDemoTest {

    static MemoizedPricingDemo.DraftOrder draft() {
        var order = new MemoizedPricingDemo.DraftOrder();
        order.addLine(" java ", 2);
        order.addLine("FP", 1);
        return order;
    }

    static MemoizedPricingDemo.PriceBook prices() {
        return new MemoizedPricingDemo.PriceBook(
            1L, Map.of("JAVA", 100L, "FP", 200L)
        );
    }

    @Test
    void sameSnapshotReusesResult() {
        var memo = new MemoizedPricingDemo.MemoizedPricing();
        var order = draft();
        var book = prices();

        var first = memo.price(order, book);
        var second = memo.price(order, book);

        assertEquals(BigInteger.valueOf(400), first.totalCents());
        assertEquals(first, second);
        assertEquals(1, memo.computationCount());
        assertEquals(1, memo.cacheSize());
    }

    @Test
    void changingMutableInputCreatesDifferentKey() {
        var memo = new MemoizedPricingDemo.MemoizedPricing();
        var order = draft();
        var book = prices();

        var before = memo.price(order, book);
        order.changeQuantity(0, 3);
        var after = memo.price(order, book);

        assertEquals(BigInteger.valueOf(400), before.totalCents());
        assertEquals(BigInteger.valueOf(500), after.totalCents());
        assertEquals(2, memo.computationCount());
        assertEquals(2, memo.cacheSize());
    }

    @Test
    void changingSourceMapDoesNotChangePriceSnapshot() {
        Map<String, Long> mutable = new HashMap<>();
        mutable.put("JAVA", 100L);
        mutable.put("FP", 200L);

        var book = new MemoizedPricingDemo.PriceBook(1L, mutable);
        var memo = new MemoizedPricingDemo.MemoizedPricing();
        var order = draft();

        var first = memo.price(order, book);
        mutable.put("JAVA", 900L);
        var second = memo.price(order, book);

        assertEquals(BigInteger.valueOf(400), second.totalCents());
        assertEquals(first, second);
        assertEquals(Long.valueOf(100), book.prices().get("JAVA"));
        assertEquals(1, memo.computationCount());
    }

    @Test
    void newPriceBookCreatesNewCacheEntry() {
        var memo = new MemoizedPricingDemo.MemoizedPricing();
        var order = draft();

        var before = memo.price(order, prices());
        var version2 = new MemoizedPricingDemo.PriceBook(
            2L, Map.of("JAVA", 150L, "FP", 200L)
        );
        var after = memo.price(order, version2);

        assertEquals(BigInteger.valueOf(400), before.totalCents());
        assertEquals(BigInteger.valueOf(500), after.totalCents());
        assertEquals(2, memo.computationCount());
    }

    @Test
    void equalValueSnapshotsAreEqualKeys() {
        var memo = new MemoizedPricingDemo.MemoizedPricing();
        var a = draft();
        var b = draft();

        assertNotSame(a, b);
        assertEquals(a.snapshot(), b.snapshot());
        assertEquals(
            memo.price(a, prices()),
            memo.price(b, prices())
        );
        assertEquals(1, memo.computationCount());
    }

    @Test
    void cachedReceiptCannotBeModifiedViaCollection() {
        var memo = new MemoizedPricingDemo.MemoizedPricing();
        var receipt = memo.price(draft(), prices());

        assertThrows(
            UnsupportedOperationException.class,
            () -> receipt.lines().add(
                new MemoizedPricingDemo.LineTotal(
                    "X", 1, 1, BigInteger.ONE
                )
            )
        );
        assertEquals(BigInteger.valueOf(400), receipt.totalCents());
    }

    @Test
    void exceptionDoesNotBecomeCachedSuccess() {
        var memo = new MemoizedPricingDemo.MemoizedPricing();
        var order = new MemoizedPricingDemo.DraftOrder();
        order.addLine("UNKNOWN", 2);
        var book = prices();

        assertThrows(
            IllegalArgumentException.class,
            () -> memo.price(order, book)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> memo.price(order, book)
        );

        assertEquals(2, memo.computationCount());
        assertEquals(0, memo.cacheSize());
    }

    @Test
    void manyThreadsShareOneSuccessfulComputation()
            throws Exception {
        final int workers = 12;
        var memo = new MemoizedPricingDemo.MemoizedPricing();
        var order = draft();
        var book = prices();

        var ready = new CountDownLatch(workers);
        var start = new CountDownLatch(1);
        ExecutorService pool =
            Executors.newFixedThreadPool(workers);

        try {
            List<Future<MemoizedPricingDemo.Receipt>> jobs =
                new ArrayList<>();

            for (int i = 0; i < workers; i++) {
                jobs.add(pool.submit(() -> {
                    ready.countDown();
                    start.await();
                    return memo.price(order, book);
                }));
            }

            assertTrue(ready.await(30, TimeUnit.SECONDS));
            start.countDown();

            var expected = jobs.get(0).get(30, TimeUnit.SECONDS);
            for (var job : jobs) {
                assertEquals(
                    expected,
                    job.get(30, TimeUnit.SECONDS)
                );
            }

            assertEquals(BigInteger.valueOf(400), expected.totalCents());
            assertEquals(1, memo.computationCount());
            assertEquals(1, memo.cacheSize());
        } finally {
            start.countDown();  // Do not leave workers waiting if test fails.
            pool.shutdownNow();
        }
    }

    @Test
    void pureComputeAndCachedComputeAgree() {
        var order = draft();
        var book = prices();
        var key = new MemoizedPricingDemo.CacheKey(
            order.snapshot(), book
        );

        var expected = MemoizedPricingDemo.computePure(key);
        var actual = new MemoizedPricingDemo.MemoizedPricing()
            .price(order, book);

        assertEquals(expected, actual);
    }
}
~~~

### 22.1. What Do These Tests Prove?

- `sameSnapshotReusesResult`: identical input values trigger no new load after the first success.
- `changingMutableInputCreatesDifferentKey`: modifying input and calling again does not receive the old total.
- `changingSourceMapDoesNotChangePriceSnapshot`: constructor protects map aliasing.
- `newPriceBookCreatesNewCacheEntry`: new prices produce a new key.
- `equalValueSnapshotsAreEqualKeys`: keys are **value-based**, not `DraftOrder` identity.
- `cachedReceiptCannotBeModifiedViaCollection`: receipt list cannot be modified.
- `exceptionDoesNotBecomeCachedSuccess`: failing mapper is not treated as cached success.
- `manyThreadsShareOneSuccessfulComputation`: concurrent calls for the same key on one cache instance return the expected result and computation count.
- `pureComputeAndCachedComputeAgree`: caching does not alter algorithm values.

### 22.2. Why Use CountDownLatch?

If 12 tasks are submitted and awaited one-by-one via `future.get()`, later tasks may execute after the cache is already warm; the test won't generate real contention. `ready` ensures every task reaches the starting gate, and `start` releases them simultaneously.

However, **passing a concurrency test does not prove every execution schedule is safe**. It is a helpful contract check that must be combined with reasoning from concurrency APIs and stress tests when required.

### 22.3. Avoiding Flaky Tests

- Use **finite wait timeouts** on `CountDownLatch` and `Future.get`.
- Release the start latch in `finally` even if an earlier assertion fails.
- Call `shutdownNow` in `finally` to avoid leaking test executors.
- Never assert **thread names** or scheduler ordering.
- Never assert exact milliseconds as a business property.
- Separate tests involving `Thread.sleep`, TTL, and clocks from pure logic tests.

### 22.4. Results Do Not Alias Mutable Inputs

The test for `Receipt` can be made even stronger by **saving expected values as literals**, mutating DraftOrder/source prices, and asserting every field:

~~~java
var order = draft();
var book = prices();
var memo = new MemoizedPricingDemo.MemoizedPricing();
var receipt = memo.price(order, book);

order.changeSku(0, "OTHER");
order.changeQuantity(1, 50);

assertEquals("JAVA", receipt.lines().get(0).sku());
assertEquals(2, receipt.lines().get(0).quantity());
assertEquals(BigInteger.valueOf(400), receipt.totalCents());
~~~

This is a "mutate source after caching" test proving **the snapshot leaks no aliases**. Merely writing `assertEquals(receipt, receipt)` would be meaningless because it compares the same object reference.

## 23. Testing Update Races: Distinguishing Two Consistency Models

`DraftOrder.snapshot()` is synchronized, so tests with a writer thread can check that each snapshot corresponds to **a complete state published by synchronized methods**.

For instance, if a business action must update **both SKU and quantity** at once, provide:

~~~java
// Method sketch on DraftOrder if an atomic update is needed:
// synchronized void changeLine(int i, String sku, int quantity) {
//     // validate both first
//     // update both sku and quantity inside the same critical section
// }
~~~

If callers call `changeSku` and then `changeQuantity` as **two separate calls**, a snapshot can observe an **intermediate state between the two methods**. The lock still works properly; the flaw is in **the business transaction boundary**. A two-field update needing atomicity must be combined into one operation.

### 23.1. Testing Execution Schedules with Versioned Records

When ensuring snapshots contain only valid `(sku,qty)` pairs, design a fake DraftOrder with an atomic `changeLine` method and run concurrent writers/readers repeatedly. Assert snapshots belong to the set:

~~~text
("JAVA", 2)
("FP", 3)
~~~

never mixed combinations:

~~~text
("JAVA", 3)
("FP", 2)
~~~

If the implementation truly has one atomic operation updating both, readers using the same lock will never observe a torn state.

### 23.2. "Always Latest Data" Is a Stronger Contract

Even when `snapshot()` is consistent, a request can start before a new publish and finish afterward. If the system must reject any "stale" response after commit, use a **version-check / linearizable read protocol** rather than hoping the test scheduler always orders threads desirably.

### 23.3. Performance Tests Must Not Corrupt Correctness Tests

Putting `Thread.sleep(20)` inside computation to "catch races" slows tests down and still fails to explore all interleavings. Use barriers/latches to coordinate critical points and check invariants afterward; use short delays only when clearly justified, never as the primary oracle.

## 24. Property-Based and Metamorphic Tests for Memoization

A case study can have millions of combinations of SKUs, quantities, price books, and versions. Property-based testing checks more general relations than fixed fixtures.

### 24.1. Property 1: Cached/Uncached Equivalence

\[
\operatorname{memoized}(x,p)
=\operatorname{pureCompute}(\operatorname{snapshot}(x),p)
\]

for valid inputs and price book **held fixed during comparison**. The cached function may have internal state, yet **Receipt values** must match.

### 24.2. Property 2: Stability Under Post-Snapshot Mutation

~~~text
s1 = snapshot(draft)
r1 = memoized.price(draft, book)
mutate(draft)

assert r1 unchanged
assert s1 unchanged
assert memoized.price(draft, book) == pureCompute(snapshot(draft), book)
~~~

When mutated inputs **happen to yield an equal final value**, no new entry may be created; that remains valid if keys and results are value-stable. Never assert a broken property that **every setter call must always increase cache size**.

### 24.3. Property 3: Input Order

In the case study, `Receipt.lines` preserves snapshot line order. Thus:

~~~text
price([(A,1),(B,1)],book).lines
    may differ from
price([(B,1),(A,1)],book).lines
~~~

even when `totalCents` is identical. Never assert permuting inputs keeps **the entire Receipt** equal if line order is part of the contract.

If the cart should be treated as a **multiset**, canonicalize line order before building keys and merge duplicate SKUs per business rules. Note that is a **model change**, not merely a cache optimization.

### 24.4. Property 4: Different Price Books with Same Version

Because `CacheKey` contains the **complete** `PriceBook`, two PriceBooks sharing `version=1` with different prices still produce distinct keys in this example. This is a strong test for catching mutants like "drop the map from the key, keep only version" when version uniqueness is unguaranteed.

### 24.5. Property 5: Errors Do Not Become Fake Values

For an SKU absent from the price book, `computePure` throws `IllegalArgumentException`. The wrapper must not cache a default zero-total Receipt or turn errors into `Optional.empty()` if the contract requires failing.

### 24.6. Property 6: Concurrent Calls

Given N callers on the same immutable key, all callers completing successfully must receive **equivalent values**. With a `computeIfAbsent` implementation having no eviction and a non-null mapping, `computationCount` for the first key from an empty cache is 1 once all callers finish.

When eviction/TTL is active, the "computed exactly once" property **no longer holds over the entire lifetime**; it must be scoped to **one concurrent miss wave** or entry lifetime.

## 25. Systemic Mistakes When Implementing Caches

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Using unsynchronized global `HashMap` | Race under concurrent reads/writes | Use proper cache, locking, or `ConcurrentHashMap` |
| Using `containsKey` then `put` on concurrent map | Two threads compute on miss | Use `computeIfAbsent` or single-flight |
| Using mutable `List`/POJO as key | Hash/equality changes after insertion | Snapshot immutable keys |
| Using `record` holding mutable List without copying | Key still has mutable alias | Copy collection, convert mutable elements |
| Using `this`/object identity as key when content determines result | Content mutation causes stale cache hits | Key by values capturing all dependencies |
| Key has only ID while computation reads current config | Config changes while cache serves stale values | Include version/snapshot in key |
| Key carries new version yet mapper reads different live version | Stores result under wrong version | Compute directly from immutable snapshot |
| Returning `ArrayList` value directly | Caller pollutes shared cache | Store immutable values or copy on get |
| Using TTL to guarantee immediate accuracy after update | Stale until TTL expires | Versioning/invalidation with explicit protocol |
| Calling `cache.clear()` amid in-flight computations assuming clean cache | Old computation can write back | Versioned keys/generations or protocol |
| Caching all exceptions forever | Transient errors become persistent outages | Error policy, eviction/short retry, typed Result |
| Caching `Optional.empty()` from live database forever | Newly created records stay invisible | Negative-cache TTL/version/invalidation |
| Mapper doing long I/O inside `computeIfAbsent` | Contention and blocked updates | Single-flight future + proper executor/lifecycle |
| Mapper recursively updating the same map | Errors or deadlocks | Avoid recursive map updates; recursion-aware cache |
| Unbounded key cache | Logical memory leak, GC pressure | Maximum size/weight/expiry |
| Watching only hit ratio | Masks miss latency and blocking | Measure p95/p99/load duration/memory |
| Using memoized results to allocate IDs | Breaks non-pure business logic | Separate side effects; do not memoize |
| Using `computeIfAbsent` for exactly-once payments | Caches lack distributed transactions | Idempotency/transactions in external systems |
| Cache key missing tenant/locale/currency | Data leakage or wrong rules applied | Include all value-affecting context |
| Testing "same object reference" instead of value | Misses aliasing or wrong values | Compare immutable values, check sources |
| Benchmarking hot keys with a single loop | Misses real key distributions | Measure cold/hot/mixed, concurrency, eviction |

### 25.1. Security Context and Permissions Are Also Dependencies

Consider a function generating a report for a user:

~~~java
Report reportFor(String documentId, UserContext currentUser);
~~~

If output is **filtered by `currentUser` permissions**, caching solely by `documentId` can serve **user A's report to user B**. You must:

- Determine whether the underlying document is truly permission-independent.
- Separate public-data caches from permission-scoped result caches.
- Include context **affecting output** in keys or re-verify permissions at the right layer.
- Have revocation policies when permissions, roles, or policies change.

Memoizing user-specific data is a **security boundary** decision, not just a CPU optimization.

### 25.2. Locale, Timezone, and Rounding Policy

A formatting function can depend on:

~~~text
format(amount, currency, locale, roundingMode, policyVersion)
~~~

If the key only holds `amount`, the same number can yield different display strings across locales/currencies. Same for time: timezone, calendar, and DST policies matter. A computation is pure **only when all dependencies become immutable inputs**.

### 25.3. Algorithm Code Changes Also Change the Function

A cache whose lifetime spans **multiple deployments** (such as Redis or a persistent cache) can retain results from an older algorithm. Include an `algorithmVersion`/schema version or migration/invalidation strategy when computation logic changes.

In single-JVM in-memory caches, restarts usually wipe entries, yet do not apply that assumption to distributed caches.

## 26. When Should You Not Memoize?

Memoization helps when **identical inputs repeat**, computation is expensive enough, inputs are relatively cheap to value-snapshot, results can be stored safely, and memory permits.

Avoid enabling by default if:

- The function is trivial and hashing/snapshotting costs more than computing.
- The key space is nearly unbounded and hit rates are low.
- Results are huge or retain expensive object graphs/resources.
- Inputs/logic depend on constantly changing state without versioning/invalidation.
- Side effects are a mandatory part of every call.
- Results contain mutable/lazy ORM entities or request-bound objects.
- Correctness requires transactionally always-fresh data without cache protocol support.
- Computation retry/cancellation/timeout handling is overly complex relative to benefit.

### 26.1. Decide Based on Measured Data

Before memoizing, measure:

~~~text
Without cache:
  calls/second, time per calculation, GC

With cache:
  hit rate
  cost to snapshot/hash key
  number of distinct keys
  memory per entry
  hit latency vs miss latency
  contention on same/hot keys
  eviction/expiration behavior
  correctness with mutable source and version updates
~~~

A cache that boosts throughput yet raises p99 latency or serves stale records beyond policy still **fails product requirements**.

### 26.2. When Data Changes Too Frequently

If nearly every call forces invalidating all entries, memoization gets few hits. Better options may include:

- Computing directly.
- Batching identical requests to compute once within a transaction.
- Creating periodic snapshots at defined intervals and computing against those snapshots.
- Refactoring the algorithm, using incremental computation, or precomputing with clear semantics.

### 26.3. Keep APIs Cleanly Separated

A testable design:

~~~java
// Pure core: unaware of cache.
static long square(long x) {
    return Math.multiplyExact(x, x);
}

// Wrapper: cache state is a separate optimization.
static java.util.function.LongUnaryOperator memoizedSquares() {
    java.util.concurrent.ConcurrentHashMap<Long, Long> cache =
        new java.util.concurrent.ConcurrentHashMap<>();

    return x -> cache.computeIfAbsent(
        x,
        key -> square(key)
    );
}
~~~

Here the wrapper creates **a separate cache per factory call**. For `long` keys spanning many distinct values, boxing and memory growth can make this less efficient than calling `square` directly. It illustrates design boundaries, **not a recommended optimization for squaring**.

### 26.4. Accuracy vs. Performance Trade-offs

A compact `(id,version)` key can be faster than a full-snapshot key, yet is valid only if versions guarantee **each immutable state has a unique identity** within cache scope. If the versioning protocol cannot be proved, keeping full snapshots and paying the hashing cost may be safer for small modules.

The goal is not the fastest cache at all costs, but **a cache that preserves function meaning**; then optimize based on benchmarks.

## 27. Practice Exercises with Solutions

### Exercise 1 — Distinguishing Memoization and Live Data Caching

Function `multiply(x,y)` returns integer products and `currentBalance(accountId)` queries a database. Which fits direct memoization better?

**Solution:** `multiply`, provided arithmetic domain/overflow is defined and the computation is costly enough to warrant caching, since output depends strictly on the two arguments. `currentBalance` depends on database state, requiring snapshots/versions, TTL, and freshness contracts—or no caching. Memoizing cheap arithmetic can also be **slower overall**, even if semantically valid.

### Exercise 2 — A Mutable Key in HashMap

~~~java
List<String> key = new ArrayList<>(List.of("A"));
Map<List<String>, Integer> cache = new HashMap<>();
cache.put(key, 10);
key.add("B");
~~~

**Question:** why might `cache.get(key)` fail to find the entry?

**Solution:** `List.hashCode()` depends on its contents. Adding an element changes the hash after `put`, leaving the key in a bucket that no longer matches its new hash. Use `List.copyOf(key)` as the key upon insertion and avoid holding mutable elements inside the list.

### Exercise 3 — Does Switching to ConcurrentHashMap Fix Mutable Keys?

If `HashMap` is changed to `ConcurrentHashMap`, does Exercise 2 stop failing?

**Solution:** **No.** `ConcurrentHashMap` protects the map's structure under concurrent access, but does not freeze Lists used as keys. You must create **value-immutable keys**.

### Exercise 4 — Record Containing a List

~~~java
record Key(List<String> tags) {}
~~~

**Question:** is `Key` automatically immutable because it is a record?

**Solution:** No. The component reference is final, yet the List can still mutate. Use:

~~~java
record Key(List<String> tags) {
    Key {
        tags = List.copyOf(tags);
    }
}
~~~

With immutable `String`s, the key is stable at both structural and element levels. With `List<MutableTag>`, each Tag must be snapshotted into an immutable type.

### Exercise 5 — Missing Dependency in Key

A pricing function depends on `(sku, quantity, catalogVersion)`, yet the key is only `(sku, quantity)`. When prices change, what happens?

**Solution:** Two inputs needing different prices are treated as **the same key**, so the cache can return stale prices. Put version/catalog snapshot into the key and compute from that exact snapshot, or use invalidation with a guaranteed protocol.

### Exercise 6 — Right Key, Wrong Computation

Key is `(sku,quantity,version=10)`, yet the mapper reads `catalog.getCurrentPrice(sku)` after prices moved to version 11. Is a stable key enough for correctness?

**Solution:** Not yet. A result stored under version 10 key may come from version 11 data. Fetch **the price from the exact version 10 snapshot**, not live state untied to the key.

### Exercise 7 — Non-Atomic Snapshot

A writer updates `sku` then `quantity` in two separate fields; a reader reads sequentially to build a record key. Even though the record is immutable after construction, what bug remains?

**Solution:** The record can contain a combination **that was never a valid single transaction state** if the writer interleaved in between. Capture under a shared lock, a safely published immutable snapshot, or an exact transaction/version protocol.

### Exercise 8 — Mutable Value

~~~java
ConcurrentHashMap<String, List<Integer>> cache =
    new ConcurrentHashMap<>();
cache.put("K", new ArrayList<>(List.of(1, 2)));
cache.get("K").add(3);
~~~

**Solution:** The caller mutated the exact value stored in the cache. A thread-safe map does not protect the List. Use `List.copyOf` when storing or return appropriate defensive copies, and check mutable inner elements if any.

### Exercise 9 — Check-Then-Act

Why can `if (!cache.containsKey(k)) cache.put(k, f(k))` compute `f(k)` twice even when `cache` is a `ConcurrentHashMap`?

**Solution:** Two threads can both observe `k` absent before either calls `put`; **the combined sequence is not atomic**. Use `computeIfAbsent(k, ...)` or single-flight when one computation per concurrent miss is needed.

### Exercise 10 — `computeIfAbsent` Returns Null

If the mapping function returns `null`, does `ConcurrentHashMap` store an entry for the key?

**Solution:** **No.** `ConcurrentHashMap` forbids null values. To cache "not found" as a normal state, store `Optional.empty()` **as a non-null value**, paired with a freshness policy.

### Exercise 11 — Exception in Mapping Function

A mapper throws `IllegalArgumentException` for a non-existent SKU. Can a later call with the same key recompute?

**Solution:** Yes. No mapping is created due to the exception, so later calls trigger a fresh computation. In the case study, two failed calls for the same key increment `computationCount` twice while `cacheSize` stays 0.

### Exercise 12 — What Goes Wrong with Negative Caching?

Today user `"U9"` does not exist, so the cache stores `Optional.empty()`. Tomorrow user U9 is created, yet the cache still returns empty. Where is the bug?

**Solution:** An absence result fetched from a **live source** was retained too long without invalidation/TTL/versioning. Negative caching needs freshness policies just like caching present values.

### Exercise 13 — Cache Stampede

100 threads call a very expensive function for the same key while the cache is empty. Does `ConcurrentHashMap.get` then `put` ensure single computation?

**Solution:** No. Use `computeIfAbsent` for synchronous non-blocking computations or a **single-flight Future** so all callers await one computation. Error/timeout/cancellation handling must be defined.

### Exercise 14 — Is a Single-Flight Cache Always Exactly-Once?

One process uses `ConcurrentHashMap<K,Future<V>>` to send emails. Can we conclude every email across the whole cluster is sent exactly once?

**Solution:** No. The cache coordinates callers only within the same instance/process during its lifetime. Crashes, restarts, other nodes, or retries can duplicate sends; use idempotency keys and transactional protocols in the email system.

### Exercise 15 — Recursion and `computeIfAbsent`

Is `memo.computeIfAbsent(n,k -> fib(k-1)+fib(k-2))` automatically safe on `ConcurrentHashMap`?

**Solution:** Do not assume so. Mapping functions must not recursively update the map in violation of its contract; nested recursion can cause `IllegalStateException`, blocking, or logic bugs. Use local dynamic programming or a cache mechanism explicitly supporting recursion/cycles.

### Exercise 16 — Invalidation Race

Thread A is computing an old price, thread B changes the price and calls `cache.remove(key)`, then A inserts the old result. Is `remove` sufficient?

**Solution:** No. In-flight computations can write back stale values. Use snapshot/versioned keys, generations, or an invalidation protocol with a clear synchronization point; new requests must use the new snapshot.

### Exercise 17 — Unbounded Cache Growth

A service receives requests with random IDs that rarely repeat. Cache hit ratio is near 0 yet it stores every result. Should we memoize?

**Solution:** Usually ineffective: key/hash/memory/GC costs can outweigh benefits. Evaluate real workloads, bound size/weight/TTL if still caching, or compute directly.

### Exercise 18 — TTL Does Not Guarantee Immediate Freshness

TTL is 5 minutes, and prices change after 10 seconds. Business rules require new prices immediately after commit. Is TTL enough?

**Solution:** No. TTL only limits **entry age** per policy; entries can remain stale for 4 minutes and 50 seconds. Use versioned snapshots or an invalidation/transaction protocol matching requirements.

### Exercise 19 — Safe Publication

A thread constructs a mutable `Result`, puts it into `ConcurrentHashMap`, and then keeps mutating an `ArrayList` inside `Result`. Are other threads guaranteed to see a stable snapshot?

**Solution:** No. Map publication makes state built prior to `put` visible, not turning **post-publication** mutations into thread-safe reads. Finish building an immutable result before publishing, or synchronize all subsequent reads/writes.

### Exercise 20 — Same DraftOrder at Different Times

In the case study, `DraftOrder` has quantity 2 and yields Receipt 400. After `changeQuantity(0,3)`, recomputing yields 500. Why is deleting the old key immediately unnecessary for correctness?

**Solution:** The cache key is an **immutable `OrderSnapshot`**, not a reference to `DraftOrder`. Old and new snapshots are distinct keys; the old entry remains accurate for the old snapshot. Still, **clean up memory** when old snapshots are no longer useful.

### Exercise 21 — Two PriceBooks with Same Version but Different Prices

Two price books share `version=7`, yet `"JAVA"` is priced at 100 and 150 respectively. Can the case study distinguish them?

**Solution:** Yes, because `CacheKey` contains **the entire `PriceBook`**, including both version and immutable map. If production stores only version in the key, you must guarantee one version never maps to two different price tables within cache scope.

### Exercise 22 — Are Multithreaded Tests Deterministic in Scheduling?

A test calls `memo.price` 12 times and observes correct values. Must it assert **thread 1 computes before thread 2**?

**Solution:** No. Scheduler ordering is not a contract. Tests should assert **equal Receipt values**, a single cache entry, and one successful computation for the same key; use barriers to increase concurrent miss probability and finite wait timeouts.

### Exercise 23 — Ordered Outputs

`OrderSnapshot` uses `List<Line>` in insertion order. Two carts with the same lines in reverse order can have different `Receipt.equals`. Is the cache broken?

**Solution:** Not if **line ordering is part of the Receipt contract**. If the business treats carts as multisets, canonicalize line order/merge duplicates under a separate rule. Never alter equality definitions just to boost hit ratios without changing domain semantics.

### Exercise 24 — Testing Cached vs. Pure

Propose the single most important property test for memoization.

**Solution:** For all valid `CacheKey`s, `memoized(key)` must return **a value equivalent to `computePure(key)`**, even after arbitrary cache access sequences, provided key dependencies are fixed. Supplement with tests that key snapshots resist source mutation, results are immutable, and errors do not turn into successes.

### Exercise 25 — User-Dependent Filtering

A function `renderDashboard(documentId, userRole)` filters different information for `"admin"` and `"viewer"` roles. What risk arises if cached solely by `documentId`?

**Solution:** Data leakage or serving wrong dashboards across authorization levels. Include **output-affecting permission context** in keys or isolate caches and enforce authorization at the right boundary; policy changes require versioning/invalidation.

### Exercise 26 — Cost Model

Suppose `C=5 ms`, `H=0.1 ms`, `M=0.05 ms`, and hit ratio `p=0.8`. Under Section 17's simple model, what is average time with caching?

**Solution:**

\[
H+M+(1-p)C
=0.1+0.05+0.2\times5
=1.15\text{ ms}.
\]

This is an **idealized estimate**. When many threads contend on the same key or misses hit slow I/O, p99 and throughput can differ greatly.

## 28. Design and Testing Checklist for Safe Memoization

### 28.1. Value Correctness

1. **Is the computation truly pure over the described input domain?** Any hidden clock, random, database, live config, or global state?
2. **Does the key capture every dependency determining output?** Tenant, locale, currency, pricing policy, algorithm version?
3. **Does the same key always lead to the same output per defined snapshot?**
4. **Are input object identity and input value distinguished?**
5. **Does the key have stable `equals`/`hashCode` over entry lifetime?**
6. **Are there nested mutable collections/elements inside record keys?** Copied deeply enough?
7. **Is the input snapshot consistent?** Do all writers obey locking/transactions/versioning?
8. **Does computation read the exact snapshot matching the key?** Or still query live services?
9. **Is output immutable?** Any leaked `List`, `Map`, array, or mutable entity?
10. **Are errors/absences modeled with clear types?** Never masking errors as false cache hits.

### 28.2. Concurrency Correctness

11. **Is an appropriate concurrent map/lock used?** Any check-then-act races?
12. **Is single-flight needed when the same key misses?** `computeIfAbsent` or Futures appropriate?
13. **Does computation block long inside mapping functions?** Map contention risk?
14. **Are recursive updates to the same cache possible?** Cycle/deadlock risks?
15. **Is the value fully built before publication?** Any unsynchronized post-publication mutation?
16. **Can in-flight computations write stale entries after invalidation?**
17. **Are version/policy snapshots published atomically and used consistently?**
18. **Is the time window when requests may observe old snapshots defined?**
19. **Are exceptions, cancellations, and timeouts for waiting callers handled by policy?**
20. **Have you avoided using caches as an exactly-once mechanism for mandatory I/O?**

### 28.3. Resources and Testing

21. **How large is the key space?** Maximum size/weight/TTL/eviction configured?
22. **How are entries for old versions cleaned up?**
23. **Are key/value sizes and retained object graphs controlled?**
24. **Have snapshot/hash/equality costs been measured?** Is caching actually cheaper than recomputing?
25. **Does hit ratio reflect real workloads?** Hot/cold/mixed keys and concurrency?
26. **Are p95/p99, load times, failures, contention, heap, and GC tracked?**
27. **Are there same-key multi-thread tests with barriers and finite timeouts?**
28. **Are there tests mutating inputs after caching?** Old keys and results must stay intact.
29. **Are there tests mutating source maps after creating `PriceBook`?**
30. **Are failures tested to verify no entry is recorded and retry policies work?**
31. **Are cached vs. pure outputs and equality of distinct-object, equal-value snapshots tested?**
32. **Have mutation tests tried removing defensive copies or dropping key components?**
33. **If cache TTL/version changes, is time/version-based freshness tested?**
34. **Are correctness tests separated from benchmarks and stress tests?**
35. **Are all trade-offs in consistency, memory, and latency documented?**

## 29. Summary: Performance Has Value Only When Semantics Are Preserved

Memoization bridges **Functional Programming** and **high-performance system design**: a pure computation over immutable data can run once and be reused, reducing CPU, intermediate memory, and latency on workloads with repeated inputs.

When brought into multithreaded Java with mutable data sources, reason across **three independent layers**:

~~~text
1. SEMANTICS
   Pure computation + full dependencies
   same key  => same result value
                 |
                 v
2. OWNERSHIP
   Immutable key snapshot + immutable value
   no external mutable aliases
                 |
                 v
3. CONCURRENCY / LIFECYCLE
   Atomic insertion + safe publication
   single-flight, errors, invalidation, bounds
                 |
                 v
   Cache returns right results, uses controlled resources
~~~

`ConcurrentHashMap.computeIfAbsent` is a solid tool to prevent multiple threads from redundantly populating successful mappings for the same key; it **does not automatically guarantee** immutable keys/values, consistent snapshots, computation purity, data freshness, TTL, memory bounds, or exactly-once I/O outside the JVM.

To avoid mistakes, **capture all dependencies in immutable data**: snapshot inputs under a consistent protocol, convert mutable objects into immutable value records, put snapshots or genuinely valid versions into keys, compute results without side effects, and publish immutable results. When sources change, **new keys reflect new states**; old entries stay valid for old snapshots while requiring memory cleanup policies.

Finally, measure the real problem: computation speed, hashing/snapshotting cost, hit ratios, contention, tail latency, and GC. Memoization is **an optional optimization**, not a rule to apply everywhere. A sustainable foundation rests on **functions easy to reason about, clearly owned data, contract-accurate synchronization, and intentional resource management**.

# Cost of retaining data after values have been computed

A lazy collection defers computing an element until that element is accessed. Once computed successfully, the value is memoized so subsequent reads do not have to recompute it. Therefore, **lazy does not mean data disappears automatically after use**: computed values remain held by the collection via strong references throughout the collection's lifetime.

Java 26 introduced two preview factories, `List.ofLazy(size, function)` and `Map.ofLazy(keys, function)`. JDK 27 keeps both APIs in preview and adds `Set.ofLazy(candidates, predicate)`. These APIs are useful when only a small fraction of a finite set is accessed, yet you must account for the cost of retaining materialized values, tracking state for uncomputed elements, and the lifetime of the computing function.

## 1. Lazy collections memoize results

`List.ofLazy` creates a fixed-size list. Its `IntFunction` receives an index and is called when the element at that index is accessed for the first time, typically via `get(index)`. `Map.ofLazy` creates a map with a key set known from the start; its `Function` receives a key and computes the value only when that key's value is accessed.

Example:

```java
private static final int CHUNK_COUNT = 12;

private static final List<byte[]> CHUNKS =
        List.ofLazy(CHUNK_COUNT, Archive::loadChunk);

static byte[] chunk(int index) {
    return CHUNKS.get(index);
}
```

The first call to `chunk(3)` invokes `Archive.loadChunk(3)` to create the byte array, and the list remembers the result at position 3. Subsequent calls return that same computed value. Accessing position 8 computes a different value; unaccessed positions still do not need to create byte arrays.

For a map:

```java
private static final Set<String> LANGUAGES =
        Set.of("vi", "en", "ja");

private static final Map<String, MessageBundle> BUNDLES =
        Map.ofLazy(LANGUAGES, MessageBundle::load);

static MessageBundle bundle(String language) {
    return BUNDLES.get(language);
}
```

`MessageBundle.load` is called only when the corresponding key's value is requested. The key set is fixed when creating the map; adding or removing elements in the input set afterward does not modify the lazy map. Querying a key absent from the key set returns `null` per the `Map.get` contract.

The factories return unmodifiable collections. That prevents adding, removing, or replacing elements through the collection, yet does not make element objects deeply immutable. For instance, an element that is a `byte[]` or `ArrayList` can still have its contents mutated after retrieval.

## 2. Computed values remain retained in memory

Lazy collections optimize *when* objects are created. Once an element is computed successfully, it becomes a memoized value and continues to be held by the collection. The collection has no reset, TTL, eviction, or automatic capacity limit.

In the `CHUNKS` example:

- No elements accessed: no chunk arrays have been created, yet the list still has size 12 and must track the state of each position.
- Only position 3 accessed: chunk 3's array is created and retained; other positions remain uncomputed.
- More positions accessed: each newly created array is retained after computation.
- Entire list accessed: eventually every chunk is created and retained. Memory consumption then approaches eager creation of all data, plus the structural and state overhead of the lazy collection.

Do not confuse deferred initialization with keeping only a subset of data in memory forever. If the application eventually traverses the entire list, a lazy collection merely postpones allocation; it does not reduce the total number of objects that must exist once traversed.

```mermaid
flowchart TD
    A["Create lazy collection"] --> B["Only structure and uncomputed states exist"]
    B --> C["Access an index or key"]
    C --> D["Compute value for the first time"]
    D --> E["Memoize and hold strong reference"]
    E --> F["Subsequent read: use stored value"]
    E --> G["Access another index/key"]
    G --> D
```

Conceptually, the API documentation describes a lazy list as a list of `LazyConstant` slots by index and a lazy map as a map of `LazyConstant` slots by key. The actual implementation may optimize memory and performance better than that conceptual model; do not use the conceptual object count to calculate exact heap bytes. Even so, you must still budget memory for element states and for values already materialized.

## 3. Multiple kinds of lifecycle costs

| Phase | Potential costs | What to control |
|---|---|---|
| Collection creation | Structure storing indexes/keys, initialization states, and reference to computing function | Do not create collections with a size or key set larger than needed |
| Before access | Computing function and objects captured by the lambda may remain reachable | Avoid capturing services, sessions, or large object graphs |
| First access | CPU, I/O, object graph allocation, and computing function latency | Measure first-access latency; avoid unbounded work in suppliers |
| After successful computation | Values and entire object graphs reachable from those values are retained | Estimate retained heap when many elements have been accessed |
| Once all elements are processed | Computing function may be released; computed values remain held | Distinguish releasing the supplier from releasing cached values |

If the computing function captures a large object, the collection can retain that captured object as long as uncomputed elements remain. For example, a lambda accessing a service field can pull along the service, configuration, clients, or registries. The API documentation explicitly notes that the computing function is strongly retained at least while uninitialized elements remain. Per JDK 26 implementation notes, the computing function can be released after all elements initialize successfully; JDK 27 also allows releasing it once all elements have either initialized successfully or entered an error state.

Consequently, a list with a single unaccessed element can continue holding the computing function and captured objects, even when nearly every other element has been computed. Use method references or small suppliers where possible; capture only small, immutable data truly needed for the computation.

## 4. Seemingly read-only operations can materialize all data

Calling `get(index)` or `Map.get(key)` is not the only way to trigger computation. Operations that iterate or compare contents can access many elements:

- Iterating the entire list via a loop, iterator, or stream accesses each element; iterating to completion can eventually materialize the entire list.
- `toArray()` needs to build a result array containing elements, so it accesses the elements transferred into the array.
- `toString()` and `hashCode()` may trigger initialization of one or more elements; `equals()` may also need to access elements for comparison.
- Iterating `Map.values()` or `Map.entrySet()` accesses the corresponding values. These views remain lazy per element accessed, yet iterating the entire view can compute all values.

For example, logging the entire list for debugging:

```java
System.out.println(CHUNKS);
```

can cause many or all chunks to be computed merely to build the log string. Similarly, calling `hashCode()` to use a list as a key or comparing two lists can trigger reading elements the business logic had not previously needed.

Avoid logging, comparing, or converting entire collections on hot paths if the goal is to initialize only the used subset. When inspection is needed, log the size, an application-tracked count of accessed elements, or a few representative elements instead of printing the whole collection.

## 5. Views can retain the backing collection

`List.subList(...)` and `List.reversed()` on a lazy list preserve lazy evaluation behavior. They are views over the backing list, not independent copies of elements. Therefore, retaining a small view can continue retaining the backing list and its entire state structure.

Example:

```java
List<byte[]> firstTwoChunks = CHUNKS.subList(0, 2);
```

`firstTwoChunks` represents only the first two positions, yet the view still rests on `CHUNKS`. If the backing list has millions of positions, holding only a small view does not mean the backing structure gets freed. If you need to detach a subset with an independent lifecycle, make an explicit copy of the elements actually needed; copying triggers computation of the copied elements and allocates separate storage.

## 6. Concurrency and computation failure costs

`List.ofLazy` guarantees that the computing function for an index is invoked at most once upon successful initialization; `Map.ofLazy` offers the same guarantee per key. When multiple threads concurrently access an index or key currently being computed, competing threads wait for the result or for the computation to terminate abnormally.

This avoids creating duplicate copies of the same value, yet can make multiple threads wait if the first computation is slow. Avoid placing unbounded I/O waits or tasks that call back into the element currently initializing inside the computing function. If the computing function calls back into the same collection to retrieve the same index/key, recursive initialization fails.

Failure behavior changes across JDK versions:

- **JDK 26:** if the computing function throws an exception, the exception is passed to the caller and the element is not recorded as initialized. A subsequent access can run the computing function again. If the function returns `null`, `NullPointerException` is thrown.
- **JDK 27:** unchecked errors transition the element to an error state. The first access receives `NoSuchElementException` with the original cause; subsequent accesses continue receiving `NoSuchElementException` without re-invoking the computing function. A `null` return also leads to an error state, with `NullPointerException` as the cause.

This difference affects both latency and recovery. On JDK 26, a failed computation can be retried on a subsequent read and continues retaining the supplier. On JDK 27, a failed element does not auto-retry; you must design error reporting and create a new collection if retries are needed. Do not rely on JDK 26's implicit retry when upgrading.

## 7. What do lazy list, lazy map, and lazy set retain?

| API | Fixed at creation | Computed on access | Retained state |
|---|---|---|---|
| `List.ofLazy(size, function)` — JDK 26 | Size and index positions | Value for index via `get(index)` | Computed values per index |
| `Map.ofLazy(keys, function)` — JDK 26 | Key set | Value for key via `get(key)` | Key set and computed values per key |
| `Set.ofLazy(candidates, predicate)` — JDK 27 | Candidate set | Set membership status via `contains(candidate)` | Candidates and computed membership states |

`Set.ofLazy` is an addition in JDK 27 and does not exist in JDK 26. It fits when a finite candidate list is known yet determining membership is costly. Both `true` and `false` states are memoized. Thus, a lazy set is neither an automatically growing/shrinking list nor an evicting cache.

Lazy collections do not allow `null` values; to represent a potentially absent result, you can use `Optional<T>` as a non-null value. These collections do not support serialization under the API contract. Check persistence/transmission requirements before choosing them.

## 8. When should you use lazy collections?

Lazy collections fit when the index/key/candidate set is finite and stable, computing one element is relatively expensive, and each run typically accesses only a small fraction. Examples include a small pool of controllers initialized on demand, a set of language bundles where each process uses only a few languages, or the states of certain configuration options.

Consider alternatives when:

- Most elements are always traversed: eager creation with `List.of(...)`, `List.copyOf(...)`, or an appropriate collection can be simpler and more predictable.
- Only single-pass sequential processing is needed without random re-access by index/key: use a `Stream` or iterator to process element by element without holding all results in a collection.
- Data volume is large, unknown in advance, or constantly changing: use paging, paginated queries, or capacity-bounded caches.
- Results must expire, refresh, be removed, or be released over time: use a cache with TTL/eviction and an explicit lifecycle.
- Values are rarely accessed yet their object graphs are too large to retain long-term: recompute on demand or store in a weak/bounded cache, depending on consistency needs.

A lazy collection does not automatically cap the number of computed values. If a map has 100,000 keys and the application eventually accesses all 100,000 keys, the map retains computed values for the entire key set. In that case, a lazy map cannot replace a capacity-bounded cache.

## 9. Preview status and how to enable it by version

`List.ofLazy` and `Map.ofLazy` were added in JDK 26 as preview APIs and remain preview in JDK 27. `Set.ofLazy` was added starting in JDK 27 as a preview API. Therefore, they are not yet stable APIs to expose in public contracts of libraries needing long-term compatibility.

Experimenting with `List.ofLazy` or `Map.ofLazy` on JDK 26 requires enabling preview at both compile and run time:

```bash
javac --release 26 --enable-preview -d out src/LazyCollectionExample.java
java --enable-preview -cp out LazyCollectionExample
```

On JDK 27, use JDK 27 consistently for both steps:

```bash
javac --release 27 --enable-preview -d out src/LazyCollectionExample.java
java --enable-preview -cp out LazyCollectionExample
```

Do not treat class files compiled with JDK 26 preview as artifacts compatible with JDK 27 preview. When upgrading the JDK, recompile and verify per-element failure behavior. If a production system needs stable APIs, use eager collections or application-managed lazy/cache mechanisms until these APIs are finalized.

## 10. Measuring and controlling retained heap

When evaluating lazy collections, do not measure only collection creation time or first-access latency. Measure at least three states:

1. After creating the collection but before accessing any element.
2. After accessing a small percentage of elements, such as 1% or 10%.
3. After iterating the entire collection or after a realistic load cycle.

Monitor live heap after GC, the application-recorded count of materialized elements, retained size of large values, and object graphs captured by suppliers. A heap dump with a dominator tree helps trace reference paths from the collection to computed values. If the collection lives in a static field, check class loader lifetime as well; if it is an instance field, check its owner and any registries/callbacks still holding the owner.

Include both first computations and cached reads in benchmarks. When the collection is stored in a suitable field such as `static final`, the JVM can optimize access to computed values, such as via constant folding; this is an optimization opportunity, not a guarantee for every execution path. Access optimization does not free memory: lazy collections can reduce startup cost when few elements are used, yet first reads still pay computation and allocation costs; once computed, values occupy heap until the collection and associated references are no longer reachable.

## 11. Key takeaways

- Lazy collections defer initialization and memoize results; computed values are not automatically evicted or collected when no longer read.
- `List.ofLazy` retains computed values by index; `Map.ofLazy` retains a fixed key set and computed values by key.
- JDK 27 adds `Set.ofLazy`, which memoizes membership status per candidate.
- The computing function is retained while unprocessed elements remain; JDK 26 releases it after all elements succeed, while JDK 27 also releases it once all elements have transitioned to an error state. Computed values remain retained by the collection.
- Traversing the entire collection, converting to an array, comparing, hashing, or stringifying can trigger unexpected computations.
- Views such as `subList` or `reversed` remain backed by the original list and can extend the lifetime of the backing structure.
- JDK 26 can retry after computation failures; JDK 27 turns unchecked errors into a non-retrying error state.
- Lazy collections in JDK 26/27 remain preview features. Use a cache with TTL/eviction, paging, or streams if memory bounds or data lifecycles are needed.

## References

- [Java SE 26 API: `List.ofLazy`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html)
- [Java SE 26 API: `Map.ofLazy`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html)
- [Java SE 27 API: `List.ofLazy` — failure state and retained computing function](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html)
- [Java SE 27 API: `Map.ofLazy` — fixed keys and lazy values](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html)
- [Java SE 27 API: `Set.ofLazy`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html)
- [JEP 526: Lazy Constants (Second Preview), JDK 26](https://openjdk.org/jeps/526)
- [JEP 531: Lazy Constants (Third Preview), JDK 27](https://openjdk.org/jeps/531)
- [Inside Java: Performance Improvements in JDK 26](https://inside.java/2026/06/09/jdk-26-performance-improvements/)

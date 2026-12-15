# Computing values by index or key on access

## 1. Goal and version context

Java provides two factories for creating collections whose values are computed on demand:

- `List.ofLazy(int size, IntFunction<? extends E> computingFunction)`: computes an element when an index is accessed for the first time.
- `Map.ofLazy(Set<? extends K> keys, Function<? super K, ? extends V> computingFunction)`: computes a value when a declared key is accessed for the first time.

These two APIs belong to the Lazy Constants group:

| Version | JEP | Status |
|---|---|---|
| JDK 26 | JEP 526 — Lazy Constants | Second Preview |
| JDK 27 | JEP 531 — Lazy Constants | Third Preview |

As of November 27, 2026, JDK 27 is the newer feature release. `List.ofLazy` and `Map.ofLazy` are still preview APIs in JDK 27; they are not yet stable Java SE contracts. JDK 26 was also a short-term feature release and reached the end of its support lifecycle on Oracle's roadmap in September 2026. Actual support policies depend on the JDK vendor.

This lesson uses the Java 27 API as the current baseline while pointing out an important difference in error handling between JDK 26 and JDK 27. Do not expose these two preview APIs in libraries or services requiring long-term compatibility unless the organization accepts the risk of preview changes.

## 2. How do Lazy List and Lazy Map work?

A regular collection typically holds pre-existing elements or values when created. With a lazy collection, creation defines only the structure and computation rule. A specific element or value is computed only when the program accesses the corresponding position or key.

Example:

~~~java
List<String> pages = List.ofLazy(
        100,
        index -> loadPage(index)
);
~~~

The statement above creates a list with 100 positions. It does not need to call `loadPage` for all 100 positions yet. Only when the program calls `pages.get(42)` is the computing function invoked for index 42. Subsequent reads at the same index retrieve the already-initialized value.

For a map:

~~~java
Set<String> supportedLocales = Set.of("en", "vi", "ja");

Map<String, Bundle> bundles = Map.ofLazy(
        supportedLocales,
        locale -> loadBundle(locale)
);
~~~

The map knows three valid keys up front. The value for `"vi"` is computed only when that key is accessed. Accessing `"en"` or `"ja"` does not require initializing the `"vi"` value.

You can picture this mechanism as a collection of independent value cells. Each cell holds a computing function and its own initialization state. When a cell is accessed, it is computed once; subsequent reads use the existing result.

Lazy elements are built on the Lazy Constants model. After a value is initialized, the JVM can treat the link to that value as a constant, and the value may qualify for optimizations such as constant folding. This is a runtime optimization opportunity, not a guarantee that every read will be compiled into a constant or that the application will definitely be faster. Measure against real workloads.

## 3. Creating an index-computed list with List.ofLazy

### 3.1. Syntax and parameter semantics

~~~java
List<E> values = List.ofLazy(
        int size,
        IntFunction<? extends E> computingFunction
);
~~~

- `size`: number of elements in the list. The size is fixed at creation time.
- `computingFunction`: accepts an `int` index and returns the corresponding element.
- `get(index)`: triggers computing the element at the index if that element has not yet been initialized.

A negative size causes `IllegalArgumentException`; a `null` computing function causes `NullPointerException`. Access indexes must still lie within `0` to `size - 1`, just like any `List`.

Example of a numbered report-name list:

~~~java
List<String> reports = List.ofLazy(
        5,
        index -> "report-" + (index + 1)
);

System.out.println(reports.size()); // 5
System.out.println(reports.get(2)); // report-3
System.out.println(reports.get(2)); // report-3, reuses result
System.out.println(reports.get(4)); // report-5
~~~

The list has size 5 as soon as it is created. Calling `size()` does not require computing element contents. Indexes are 0-based, just like every regular `List`.

### 3.2. Example with an expensive computation

Suppose a system has many report pages, yet each request views only a few pages:

~~~java
private static Report loadReport(int pageIndex) {
    // Read data, aggregate, and build a report for one page.
    return new Report("Page " + pageIndex);
}

private static final List<Report> REPORTS = List.ofLazy(
        1_000,
        LazyReportExample::loadReport
);
~~~

When a user opens page 18:

~~~java
Report report = REPORTS.get(18);
~~~

Only the element at index 18 is requested for computation. If another request accesses index 18 again, the list returns the same initialized value instead of calling the computing function again.

A lazy list fits when:

- The number of positions is known in advance.
- Each position can be requested independently.
- The cost of computing one element is significant.
- Not every element is guaranteed to be accessed.

Do not use a lazy list as an infinite list. The API requires a finite, fixed size at creation time.

### 3.3. Views preserve laziness

The Java SE 27 documentation specifies that elements in the `subList()` and `reversed()` views of a lazy list are also computed lazily.

~~~java
List<String> pages = List.ofLazy(
        10,
        index -> "page-" + index
);

List<String> middlePages = pages.subList(3, 7);
String page = middlePages.get(1); // corresponds to index 4 of pages

List<String> reversePages = pages.reversed();
String lastPage = reversePages.get(0); // corresponds to index 9 of pages
~~~

Creating a view does not mean computing all elements. Only when a position in the view is accessed is the corresponding element of the backing list requested.

A lazy list and its views implement `RandomAccess`. Even so, do not assume every operation on the list is free: some methods may need to read many elements and therefore trigger many computations.

## 4. Creating a key-computed map with Map.ofLazy

### 4.1. Syntax and parameter semantics

~~~java
Map<K, V> values = Map.ofLazy(
        Set<? extends K> keys,
        Function<? super K, ? extends V> computingFunction
);
~~~

- `keys`: set of valid keys determined right when creating the map.
- `computingFunction`: accepts a key and produces the corresponding value.
- `get(key)`: if the key belongs to the declared key set, the value is computed on first access.

Both the key set and computing function must be non-`null`; the key set must not contain `null` keys. The computing function must return a non-`null` value.

Example computing dialing codes by country code:

~~~java
Set<String> countryCodes = Set.of("VN", "JP", "US");

Map<String, String> callingCodes = Map.ofLazy(
        countryCodes,
        country -> switch (country) {
            case "VN" -> "+84";
            case "JP" -> "+81";
            case "US" -> "+1";
            default -> throw new IllegalArgumentException(country);
        }
);

System.out.println(callingCodes.get("VN")); // +84
System.out.println(callingCodes.get("VN")); // reuses computed value
System.out.println(callingCodes.get("FR")); // null: key does not exist
~~~

Valid keys are known from the start. `"FR"` is not in the key set, so it is not passed to the computing function; `get("FR")` returns `null`.

### 4.2. The key set is fixed

The map is created with a fixed set of keys. If the original `Set` is modified after calling `Map.ofLazy`, the created map does not reflect those changes.

~~~java
Set<String> keys = new HashSet<>(Set.of("A", "B"));

Map<String, String> values = Map.ofLazy(
        keys,
        key -> "value-" + key
);

keys.add("C");

System.out.println(values.get("C")); // null
~~~

This differs from a `HashMap`, where keys can be added via `put`. `Map.ofLazy` is not a cache map whose key set can expand at runtime.

The input key set must not be `null` and must not contain `null` keys. The `Set`'s equivalence relation must be consistent with `equals`; if a `Set` has a comparator inconsistent with `equals`, behavior is undefined under the API contract.

### 4.3. Map views can also trigger computation

Values in the `values()` and `entrySet()` views are also computed lazily. Example:

~~~java
Map<String, String> messages = Map.ofLazy(
        Set.of("en", "vi", "ja"),
        locale -> loadMessageBundle(locale)
);

String vietnamese = messages.get("vi"); // computes only the vi value

messages.values().forEach(System.out::println);
// Iterating values will also access any uninitialized values.
~~~

If the goal is to load only a few values, avoid accidentally calling operations that traverse the entire map. `equals()`, `hashCode()`, and `toString()` on a lazy map may also trigger computation of one or more values.

## 5. Complete example for both List and Map

Create the file `LazyCollectionsDemo.java`:

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;

public class LazyCollectionsDemo {
    private static final AtomicInteger PAGE_COMPUTATIONS =
            new AtomicInteger();

    private static final List<String> PAGES = List.ofLazy(
            5,
            index -> {
                PAGE_COMPUTATIONS.incrementAndGet();
                System.out.println("Computing page index " + index);
                return "Page " + (index + 1);
            }
    );

    private static final AtomicInteger BUNDLE_COMPUTATIONS =
            new AtomicInteger();

    private static final Set<String> LOCALES =
            Set.of("en", "vi", "ja");

    private static final Map<String, String> BUNDLES = Map.ofLazy(
            LOCALES,
            locale -> {
                BUNDLE_COMPUTATIONS.incrementAndGet();
                System.out.println("Computing locale " + locale);

                return switch (locale) {
                    case "en" -> "English bundle";
                    case "vi" -> "Vietnamese bundle";
                    case "ja" -> "Japanese bundle";
                    default -> throw new IllegalArgumentException(locale);
                };
            }
    );

    public static void main(String[] args) {
        System.out.println("List size: " + PAGES.size());
        System.out.println("Page computations: "
                + PAGE_COMPUTATIONS.get());

        System.out.println(PAGES.get(2));
        System.out.println(PAGES.get(2));

        System.out.println("Page computations: "
                + PAGE_COMPUTATIONS.get());

        System.out.println(BUNDLES.get("vi"));
        System.out.println(BUNDLES.get("vi"));
        System.out.println(BUNDLES.get("fr"));

        System.out.println("Bundle computations: "
                + BUNDLE_COMPUTATIONS.get());
    }
}
~~~

Sample output:

~~~text
List size: 5
Page computations: 0
Computing page index 2
Page 3
Page 3
Page computations: 1
Computing locale vi
Vietnamese bundle
Vietnamese bundle
null
Bundle computations: 1
~~~

What to observe:

1. Creating the list and calling `size()` does not compute any elements.
2. The first `get(2)` calls the computing function for index 2.
3. The second `get(2)` does not call the computing function again.
4. The first `get("vi")` computes the Vietnamese bundle; subsequent reads reuse the result.
5. Key `"fr"` is not in the key set, so it returns `null` without calling the computing function.

## 6. Thread safety under multi-threaded access

Both `List.ofLazy` and `Map.ofLazy` guarantee that the computing function is called at most once per index or per key, even when multiple threads access the same element concurrently.

If one thread is computing the element at index 3 and another thread also calls `get(3)`, the second thread waits for the result of the ongoing computation. It does not start a second computation for the same index.

Example testing the same index from multiple threads:

~~~java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

AtomicInteger computations = new AtomicInteger();

List<Integer> values = List.ofLazy(1, index -> {
    computations.incrementAndGet();
    return 42;
});

IntStream.range(0, 1_000)
        .parallel()
        .forEach(ignored -> values.get(0));

if (computations.get() != 1) {
    throw new AssertionError("Expected one computation");
}
~~~

When multiple threads concurrently access index 0, the computing function is called only once. The remaining concurrent reads wait for that element to finish computing.

However, different indexes or keys can be computed concurrently. Therefore:

- The computing function must be thread-safe when running concurrently for different indexes/keys.
- Do not rely on the order in which elements are initialized.
- Limit shared side effects such as writing to a non-thread-safe collection.
- Do not use the lazy collection's own monitor to synchronize business logic.
- Avoid recursive calls that recompute the exact index or key currently being initialized.

The mechanism guarantees at-most-once per value cell; it does not make shared state inside the computing function thread-safe.

## 7. Error handling and null values on JDK 27

This section requires special attention when migrating from JDK 26 to JDK 27.

### 7.1. Computing function returns null

Lazy List and Lazy Map cannot contain `null` elements or values. If the computing function returns `null`, the access fails with `NoSuchElementException` having `NullPointerException` as its cause.

If business logic must represent "no result", use a non-null value type such as `Optional`:

~~~java
List<Optional<String>> results = List.ofLazy(
        3,
        index -> findValue(index)
                ? Optional.of(loadValue(index))
                : Optional.empty()
);
~~~

### 7.2. Computing function throws an unchecked exception

Under the JDK 27 API contract, when the computing function throws an unchecked exception for an index or key:

1. The element transitions to an error state.
2. The access that triggered the computation receives `NoSuchElementException` with the original exception as its cause.
3. Subsequent accesses for the same index/key continue to receive `NoSuchElementException`, without re-invoking the computing function.

Thus, computation failures are remembered for that value cell over the lifetime of the lazy collection. Do not treat subsequent accesses as an opportunity for automatic retry.

If retries are needed when an external service transiently fails, design a separate retry/cache mechanism or use an appropriate mutable structure. A lazy collection is not a self-healing cache for unreliable I/O operations.

### 7.3. Recursion into the same index or key

If the computing function directly or indirectly calls back into the same lazy list/map to compute the very index or key currently running, the API detects the recursion and throws `NoSuchElementException` with `IllegalStateException` as its cause.

Extract the computation into an independent function or arrange dependencies in a direction that does not circle back to the value cell currently initializing.

### 7.4. Error differences between JDK 26 and JDK 27

The JDK 26 API documentation specifies that if the computing function throws an exception, the exception is propagated to the first caller and no value is recorded; a later access may invoke the computing function again.

JDK 27 changes this rule: the value cell transitions to an error state and subsequent accesses do not call the computing function again. Therefore, when upgrading from JDK 26 to JDK 27, audit code that relies on re-reading to retry computation.

Use JDK 27 behavior as the baseline for new designs. Do not write logic that depends on a preview API potentially reverting in a future release.

## 8. Limitations and operations that can trigger computation

| Characteristic | Lazy List | Lazy Map |
|---|---|---|
| Size/structure | Fixed size | Fixed key set |
| Trigger point | Index access, e.g. `get(index)` | Key value access, e.g. `get(key)` |
| Recomputation | At most once per index | At most once per key |
| Concurrency | Multiple threads on same index wait on one computation | Multiple threads on same key wait on one computation |
| Collection mutation | Cannot add, remove, or replace elements | Cannot add, remove, or replace values |
| Null values | Not allowed | Not allowed |
| Serialization | Not Serializable | Not Serializable |

Several operations can cause many elements to be initialized:

- Iterating through the entire list or map.
- Calling `toString()`, `hashCode()`, or `equals()`.
- Iterating `values()` or `entrySet()` of a lazy map.
- Converting the lazy collection into another collection by copying or collecting all data.

Consequently, a log statement like:

~~~java
logger.debug("pages={}", pages);
~~~

may call `toString()` and cause many elements to be initialized. If computing data is expensive, avoid directly logging the whole lazy collection when you only need the size or a single element.

Lazy collections are unmodifiable, not deeply immutable. If an element is a mutable object, that object's internal state can still change after it is returned. Use immutable value types or control mutability if stable data is required.

## 9. Comparison with standard collection APIs

| API | How it works | When to use |
|---|---|---|
| `List.of(...)` / `Map.of(...)` | Values supplied right at creation | Small collections, data already ready |
| `List.copyOf(...)` / `Map.copyOf(...)` | Copies existing values into an unmodifiable collection | Need an unmodifiable snapshot |
| `List.ofLazy(...)` | Computes by index on first access | List with known size, elements computed independently |
| `Map.ofLazy(...)` | Computes by declared key on first access | Fixed key set, values expensive to compute |
| `ConcurrentHashMap.computeIfAbsent(...)` | Computes and inserts value into mutable map when key is absent | Dynamic cache needing new keys and an appropriate retry policy |

Do not confuse `Map.ofLazy` with `Map.computeIfAbsent`:

- `Map.ofLazy` does not change its key set or already-initialized values; the map is unmodifiable.
- `ConcurrentHashMap.computeIfAbsent` inserts values into a mutable map and is better suited to caches with keys arising at runtime.
- `computeIfAbsent` does not have Lazy Constants' lazy-constant value model; do not expect the same JVM optimization mechanisms.
- If the computing function can fail transiently and needs retries on subsequent accesses, a mutable cache with an explicitly designed failure policy is usually more suitable.

There is no need to hand-roll an `AbstractList` or `AbstractMap` solely to defer per-index/key computation when these standard factories are available. However, because the factories remain in preview, choose a stable solution if the application cannot accept preview APIs.

## 10. When should and shouldn't you use them?

### Worth considering

- A list with a fixed number of positions where most elements are rarely accessed.
- A pool of a fixed number of expensive-to-initialize components; each slot needs to be created only when the first consumer arrives.
- A map with a finite, known key set where each value must be computed independently.
- Computed values that can be retained for the lifetime of the collection.
- Computing functions that do not depend on access order and are safe when different keys/indexes are computed in parallel.

### Should not use

- Key sets that change frequently or lists needing elements added/removed.
- Data sources that may be infinite or have unknown size up front.
- Computing functions relying on side effects that must execute strictly once in a business-defined order.
- Computing functions performing network calls or queries that can fail transiently and need automatic retry.
- Values that may be `null` without being wrapped in a holder type.
- Applications needing stable APIs for public libraries or older runtimes that do not support preview.

A lazy collection defers work and remembers results. It does not replace a distributed cache, does not manage expiration, does not refresh data automatically, and does not guarantee identical results across different application instances.

## 11. Compiling and running with preview APIs

The `List.ofLazy` and `Map.ofLazy` factories are preview APIs. Preview must be enabled at both compile time and runtime, using the same feature release.

JDK 27:

~~~bash
javac --release 27 --enable-preview -d out LazyCollectionsDemo.java
java --enable-preview -cp out LazyCollectionsDemo
~~~

JDK 26:

~~~bash
javac --release 26 --enable-preview -d out LazyCollectionsDemo.java
java --enable-preview -cp out LazyCollectionsDemo
~~~

No incubator module needs to be added because the APIs live in `java.util`. Do not use `--enable-preview` on a JDK version different from the one used to compile the preview bytecode.

If the compiler does not recognize `List.ofLazy` or `Map.ofLazy`, check:

1. Is the JDK compiler version 26 or newer?
2. Is `--release` set lower than 26?
3. Was `--enable-preview` enabled during compilation?
4. Are the IDE, CI, and runtime using the same feature release?

### Related extension in JDK 27

JDK 27 adds `Set.ofLazy(Set, Predicate)` in the same Lazy Constants preview group. A lazy set computes whether a candidate belongs to the set when membership is queried. This extends the pattern to per-element condition checks; this lesson focuses on the two APIs retrieving values by index and key.

## 12. Conclusion

`List.ofLazy` and `Map.ofLazy` provide a standard way to compute values on demand without building custom memoizing collections:

- List pre-defines its size and computes each element when its index is accessed.
- Map pre-defines its key set and computes each value when its key is accessed.
- Each index or key is computed at most once, even under concurrent multi-threaded access.
- The collections are unmodifiable and cannot contain null values.
- On JDK 27, computation failures are recorded as an error state; subsequent reads do not auto-retry.
- Both APIs remain preview in JDK 27. Use them only when the project accepts the preview flag requirement and API change risk.

When a dynamic cache, retries, or a stable contract is required, choose mutable collections and an appropriate synchronization/caching mechanism. When using lazy collections, keep the slot or key set stable, make the computing function thread-safe, and avoid operations that accidentally traverse all data.

## Official references

- [JEP 526 — Lazy Constants (Second Preview, JDK 26)](https://openjdk.org/jeps/526)
- [JEP 531 — Lazy Constants (Third Preview, JDK 27)](https://openjdk.org/jeps/531)
- [List — Java SE 26 API, ofLazy](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html)
- [Map — Java SE 26 API, ofLazy](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html)
- [List — Java SE 27 API, ofLazy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html)
- [Map — Java SE 27 API, ofLazy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html)
- [Set — Java SE 27 API, ofLazy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html)
- [Lazy Constants — Java SE 26 Core Libraries Guide](https://docs.oracle.com/en/java/javase/26/core/lazy-constants.html)
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Java Release Support Timeline](https://ops.java/releases/?lang=en)
- [Performance Improvements in JDK 27 — Inside Java](https://inside.java/2026/09/28/performance-update-jdk27/)

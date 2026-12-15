# List.ofLazy and Map.ofLazy in the lazy constant preview API group

Some applications know the structure of a collection in advance, yet do not need to create all elements immediately. For example, a screen has 200 data cells but the user only opens a few; an application supports 12 locales but each run only uses one or two; or a lookup table has a fixed set of keys whose values are expensive to build from configuration.

Java 26 adds `List.ofLazy()` and `Map.ofLazy()` to represent such collections. These two factories create unmodifiable collections that preserve the structure or key set up front, and then compute each element or value on its first access. They belong to the preview API group of JEP 526, following the same design direction as `LazyConstant<T>`.

## 1. What problem do the two factories solve?

Regular collections typically compute values before placing them into the collection:

```java
List<Report> reports = new ArrayList<>();
for (int i = 0; i < 100; i++) {
    reports.add(loadReport(i));
}
```

The code above calls `loadReport()` all 100 times right when creating the list, even when most reports are never used. If creating each report costs I/O, memory, or CPU, the initialization cost scales with the entire element count.

With `List.ofLazy()`, the application declares the size and an element-computing function. An element is computed only when an operation needs the value at that index. With `Map.ofLazy()`, the application declares the set of valid keys and a value-computing function; a value is computed only when first accessed by key.

| API | Declared up front | Lazily computed by | Computing function type |
|---|---|---|---|
| `List.ofLazy(size, computingFunction)` | Size and index positions | Index | `IntFunction<? extends E>` |
| `Map.ofLazy(keys, computingFunction)` | Key set | Key | `Function<? super K, ? extends V>` |

Both collections are unmodifiable—elements or mappings cannot be added, removed, or replaced. They are not arbitrarily mutable caches; each position or key has a single result that is computed and retained after successful initialization.

## 2. List.ofLazy: computing elements by index

API signature on JDK 26:

```java
static <E> List<E> ofLazy(
        int size,
        IntFunction<? extends E> computingFunction)
```

`size` is the fixed size of the list. `computingFunction` takes a `0`-based index and returns the element at that index. Creating the list does not invoke the element-computing function.

`computingFunction` must be non-`null`; if `size` is negative, the factory throws `IllegalArgumentException`. An empty list with `size == 0` is valid and the computing function is not invoked.

### 2.1. Example: creating reports when opened by the user

```java
import java.util.List;

record Report(int id, String content) {}

final class ReportStore {
    private static final int REPORT_COUNT = 100;

    private static final List<Report> REPORTS =
            List.ofLazy(REPORT_COUNT, index -> loadReport(index));

    static Report reportAt(int index) {
        return REPORTS.get(index);
    }

    private static Report loadReport(int index) {
        // Replace with actual query or processing.
        return new Report(index, "Report " + index);
    }
}
```

When the `ReportStore` class is initialized, `REPORTS` has a size of 100, yet no report has been created. The first time `reportAt(7)` is called, the computing function receives `7` and creates the report at that index. Subsequent accesses to index `7` return the same already-computed element; the other indexes still do not need to be created.

The size and valid indexes are determined right at list creation time. If `size` is negative, `List.ofLazy()` throws `IllegalArgumentException`. Accessing an out-of-range index still throws `IndexOutOfBoundsException` per the `List` contract.

### 2.2. Creating objects by position

Another suitable case is a set of positionally indexed objects, such as per-shard processors or tab configurations:

```java
private static final int SHARD_COUNT = 16;

private static final List<ShardReader> READERS =
        List.ofLazy(SHARD_COUNT, shardId -> new ShardReader(shardId));

static ShardReader readerFor(int shardId) {
    return READERS.get(shardId);
}
```

Each index has its own `ShardReader`, created when that shard is first used. If `ShardReader` opens files or builds large data structures, deferring creation can reduce startup cost.

Do not use this pattern to create a pool whose element count changes continuously. The size of a lazy list is fixed; if the shard count varies by configuration, determine the size before creating the list or use another structure suited to the data lifecycle.

## 3. Map.ofLazy: computing values by key

API signature on JDK 26:

```java
static <K, V> Map<K, V> ofLazy(
        Set<? extends K> keys,
        Function<? super K, ? extends V> computingFunction)
```

The key set is determined at map creation time; the computing function accepts a key and returns a value. These keys exist in the map from the start, while the corresponding values are computed only when needed.

The arguments `keys` and `computingFunction` must be non-`null`; the key set must not contain `null`. If an empty map is needed, pass `Set.of()`; in that case the computing function is not invoked.

### 3.1. Example: loading configuration by locale

```java
import java.util.Locale;
import java.util.Map;
import java.util.Set;

record Messages(String welcome, String goodbye) {}

final class MessageCatalog {
    private static final Set<Locale> SUPPORTED = Set.of(
            Locale.US,
            Locale.UK,
            Locale.FRANCE,
            Locale.JAPAN);

    private static final Map<Locale, Messages> CATALOG =
            Map.ofLazy(SUPPORTED, locale -> loadMessages(locale));

    static Messages forLocale(Locale locale) {
        return CATALOG.get(locale);
    }

    private static Messages loadMessages(Locale locale) {
        // Can be replaced with reading a resource bundle or configuration.
        return new Messages("Welcome (" + locale + ")", "Goodbye");
    }
}
```

When `MessageCatalog` is initialized, the map already knows the four valid locales, yet no message bundle has been loaded. On the first call to `forLocale(Locale.FRANCE)`, `loadMessages()` runs only for that key. Later accesses to the same key return the stored value. Unused locales still do not need to be loaded.

`Map.ofLazy()` creates mappings only for keys present in `keys`. Calling `get()` with a key not in this set returns `null`, matching the standard `Map` contract when no mapping exists. If the application needs to report an error for unsupported locales, explicitly validate the result or key set at the business layer.

### 3.2. Using enum keys for a handler table

When the key set is an enum, `Map.ofLazy()` helps express the supported set of tasks:

```java
import java.util.Map;
import java.util.Set;

enum DocumentKind {
    PDF, CSV, XML
}

final class ParserRegistry {
    private static final Map<DocumentKind, DocumentParser> PARSERS =
            Map.ofLazy(
                    Set.of(DocumentKind.PDF, DocumentKind.CSV, DocumentKind.XML),
                    ParserRegistry::createParser);

    static DocumentParser parserFor(DocumentKind kind) {
        return PARSERS.get(kind);
    }

    private static DocumentParser createParser(DocumentKind kind) {
        return switch (kind) {
            case PDF -> new PdfParser();
            case CSV -> new CsvParser();
            case XML -> new XmlParser();
        };
    }
}
```

Each parser is created only when the corresponding document kind is requested for the first time. A fixed key set makes the registry explicitly show which document kinds are supported. When adding a new document kind, update both the key set and the factory method together.

## 4. Concurrency guarantees and error handling

Both factories are designed for safe concurrent use across multiple threads. For the same list index or the same map key, the computing function is invoked successfully at most once. If multiple threads simultaneously request an element currently being computed, competing threads wait until the element finishes being created or the computing function terminates abnormally.

This prevents two concurrent requests from creating two successful copies of the same element. However, element computation still executes on the thread performing the first access; other threads may block while waiting. This is not an asynchronous processing API and does not provide built-in timeouts.

### 4.1. Computing function throws an exception

On JDK 26, if the computing function throws an exception, the exception is propagated to the first calling thread and no value is recorded for that index/key. A subsequent access can invoke the computing function again. Therefore, the computing function must be safe to retry and should clean up resources if it fails partway through.

```java
List<Configuration> CONFIGS = List.ofLazy(4, index -> {
    try {
        return readConfiguration(index);
    } catch (java.io.IOException ex) {
        throw new java.io.UncheckedIOException(ex);
    }
});
```

`IntFunction` and `Function` do not declare checked exceptions, so checked errors must be wrapped in an appropriate unchecked exception or handled inside the computing function. Avoid irreversible side effects before points where the function can fail, because a later access may retry it.

### 4.2. Nulls are not allowed

Like collections created with `List.of()` and `Map.of()`, a lazy list does not allow `null` elements, and a lazy map does not allow `null` keys or values. If the computing function returns `null`, the access operation throws `NullPointerException` and that value is not recorded.

If you need to represent an absent result, use `Optional` as the element/value type:

```java
List<Optional<User>> USERS = List.ofLazy(
        20,
        index -> Optional.ofNullable(findUser(index)));

Map<String, Optional<Feature>> FEATURES = Map.ofLazy(
        Set.of("search", "export", "billing"),
        name -> Optional.ofNullable(loadFeature(name)));
```

`Optional.empty()` is a valid object, unlike returning `null`.

### 4.3. Avoiding recursive initialization of the same slot

If a list computing function accesses the same list at the index currently being computed, or a map computing function requests the same key currently being computed, the API throws `IllegalStateException`. This indicates a dependency cycle in the initialization graph.

Example of an unsafe design:

```java
// Illustrates a circular dependency error; do not use in applications.
final class CircularValues {
    private static List<String> values;

    static {
        values = List.ofLazy(1, index -> values.get(index));
    }
}
```

The computing function must produce a value from independent data or from other dependencies that do not loop back to the position/key currently being computed. Design the dependency graph to be acyclic (one-way) to avoid cycles.

## 5. Operations that can trigger lazy evaluation

Creating the collection, reading its size, or inspecting the key set does not necessarily create all values. However, operations that require the contents can trigger the computing function.

For a list, `get(index)` creates the element at that index. Views such as `subList()` and `reversed()` preserve lazy behavior. Operations that must traverse or compare elements can initialize multiple indexes; specifically, `equals()`, `hashCode()`, and `toString()` are explicitly documented by the API as potentially triggering initialization of one or more elements.

For a map, `get(key)` computes the value for that key. The `values()` and `entrySet()` views also preserve lazy behavior when reading values. Operations that traverse values or compare the entire map can cause multiple values to be computed; `equals()`, `hashCode()`, and `toString()` are explicitly documented by the API as potentially triggering initialization.

For example, logging the entire collection directly can unintentionally negate the benefit of laziness:

```java
System.out.println(REPORTS); // toString() may request many reports.
System.out.println(CATALOG); // toString() may request many values.
```

When you only want to observe state, log the size, the key set, or metadata instead of calling `toString()` on the whole collection. Never assume a debugging operation is always side-effect-free.

## 6. Unmodifiable collection does not mean immutable elements

`List.ofLazy()` returns a list where elements cannot be added, removed, or replaced. `Map.ofLazy()` returns a map where keys cannot be added or removed and mappings cannot be updated. However, this immutability applies only to the collection structure.

If an element or value is a mutable object, code can still mutate that object's state:

```java
List<StringBuilder> buffers = List.ofLazy(
        2,
        index -> new StringBuilder("buffer-" + index));

buffers.get(0).append("-updated"); // The collection is unchanged; the inner object changes.
```

If immutable data is required, return an immutable type, a record with immutable components, or an unmodifiable copy. If elements must be mutable, clearly define state ownership and how synchronization works when multiple threads share the object.

Lists and maps created by these factories are also *value-based*: do not rely on instance identity as part of a contract, do not compare with `==` to infer they are the same collection, and do not use the collection itself as a monitor for `synchronized`. Use `equals()` when value comparison is needed; however, remember that `equals()` may trigger computation of elements/values.

## 7. Lifecycle, memory, and limitations

- **The computing function is retained while uninitialized elements remain.** The collection must retain the function to create missing values. A lambda that captures a large object can keep that entire object graph alive longer than expected. Once all elements/values have been successfully initialized, the JDK implementation may drop the strong reference to the function.
- **Serialization is not supported.** Lazy lists and lazy maps created by these two factories do not implement `Serializable`. If persistence or transmission is needed, materialize into a regular collection after deciding which elements are required.
- **Map does not guarantee iteration order.** `Map.ofLazy()` returns a `Map`; the traversal order of mappings is not guaranteed. Do not use it if an algorithm depends on insertion order or sorted order.
- **The collection has a finite size.** A list requires knowing the size and a map requires knowing all keys at creation time. This is not an appropriate structure for unbounded dynamically generated keys or caches with eviction.
- **Does not replace a mutable cache.** There is no API to remove a computed element, replace a value, set a TTL, or bound the number of created elements.
- **Not asynchronous loading.** The thread making the first call performs the computation; other threads needing the same element may wait. If background loading, cancellation, or timeouts are required, use an appropriate asynchronous task/cache mechanism.
- **No savings guaranteed if everything is eventually used.** If every element is accessed, all of them are still computed and the collection also incurs the overhead of holding the function while incomplete.

## 8. Comparison with regular collections and caches

| Need | Suitable API/structure | Key difference |
|---|---|---|
| Small list, values already available | `List.of(...)` | Computes values before calling factory; list is unmodifiable |
| Copy existing data into an unmodifiable list | `List.copyOf(...)` | Copies structure and element references at call time |
| List supporting add, remove, replace | `ArrayList` | Mutable, suitable when size or contents change |
| Fixed key set, expensive values, only a subset used | `Map.ofLazy(...)` | Keys known up front, values computed on access |
| Map changing per request or needing removal/eviction | `HashMap` or dedicated cache | Supports updates, removals, and appropriate lifecycle policies |
| Computing a single independent lazy value | `LazyConstant<T>` | Single content set at most once |

Choose `List.ofLazy()` when there is a fixed index range and each position can be requested independently. Choose `Map.ofLazy()` when the key domain is known and values only need to be computed for keys actually used. If data changes over time, the count is not fixed, or eviction is needed, use an updatable collection or cache.

## 9. Preview status and how to enable it on JDK 26

`List.ofLazy()` and `Map.ofLazy()` were added in JDK 26 and are preview APIs in JEP 526 (*Lazy Constants, Second Preview*). They are not final Java SE APIs. JEP 526 also changed the design significantly compared to JEP 502 (*Stable Values*, first preview in JDK 25); when writing code for JDK 26, use the exact signatures `List.ofLazy(int, IntFunction)` and `Map.ofLazy(Set, Function)` in the Java SE 26 API Specification.

Compile and run with JDK 26, enabling preview in both steps:

```bash
javac --release 26 --enable-preview LazyCollectionsDemo.java
java --enable-preview LazyCollectionsDemo
```

If using Maven or Gradle, enable preview for both the compiler and the JVM running tests/apps. Enabling it only at compile time is not sufficient. JDK 26 preview features are tied specifically to release 26; bytecode using preview features is not guaranteed to run on JDK 25 or JDK 27. When upgrading the JDK, re-read the JEP and API Specification of the target version, then recompile and re-test the source code.

If the project requires stable non-preview APIs, you can create regular collections with `List.of()`, `List.copyOf()`, `Map.of()`, or `Map.copyOf()` after computing data; if deferred computation is needed, implement a lazy holder/cache using stable APIs suited to the application's lifecycle and concurrency policies. Do not expose `ofLazy()` in a public library contract if library consumers cannot accept JDK 26 preview constraints.

## References

- [JEP 526: Lazy Constants (Second Preview)](https://openjdk.org/jeps/526)
- [Java SE 26 API: List.ofLazy](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html#ofLazy(int,java.util.function.IntFunction))
- [Java SE 26 API: Map.ofLazy](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html#ofLazy(java.util.Set,java.util.function.Function))
- [Java SE 26 API: LazyConstant](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/LazyConstant.html)
- [JEP 502: Stable Values (First Preview in JDK 25)](https://openjdk.org/jeps/502)

# Practice using current Java 27 preview APIs

*Version status verified as of November 27, 2026.*

Java 27 is already an official general-availability (GA) JDK release, yet the lazy collection factories remain preview APIs. In JDK 27, the three available factories are `List.ofLazy(...)`, `Map.ofLazy(...)`, and `Set.ofLazy(...)`. The first two appeared in JDK 26; `Set.ofLazy(...)` was added starting in JDK 27.

These factories create unmodifiable collections with a fixed structure. List elements, Map values, or Set membership states are computed only when accessed. Each position, key, or candidate is computed successfully at most once; if multiple threads concurrently request an item currently being computed, competing threads wait for the result. When the computing function fails, how subsequent accesses behave depends on the JDK version.

These are preview APIs in the standard `java.base` module. When compiling and running with JDK 27, `--enable-preview` must be enabled in both steps; no incubator module is required.

## 1. Distinguishing the three factories

| Factory | Input parameters | Lazily computed part | Triggering access |
|---|---|---|---|
| `List.ofLazy(size, function)` | Fixed size and `IntFunction` taking index | Value at each index | `list.get(index)` |
| `Map.ofLazy(keys, function)` | Fixed key set and `Function` taking key | Value associated with each key | `map.get(key)` |
| `Set.ofLazy(candidates, predicate)` | Fixed candidate set and `Predicate` | Whether each candidate belongs to the Set | `set.contains(candidate)` |

You can remember the differences with three sentences:

- List knows in advance **how many positions exist**, but does not yet know the value at each position.
- Map knows in advance **which keys exist**, but has not yet computed the corresponding values.
- Set knows in advance **which elements may be considered**, but has not yet determined which candidates are actually members.

Lazy collections are not collections that grow automatically or accept new keys. The set of positions, keys, and candidates is fixed when the collection is created.

## 2. Practicing List.ofLazy

API signature:

```java
static <E> List<E> ofLazy(
        int size,
        IntFunction<? extends E> computingFunction
)
```

The List has a fixed size. The value-providing function takes an `int` index and returns the corresponding element. When the program calls `get(index)` for the first time, the function is called to create that element. Other indexes have independent initialization states.

Example creating a list of reports:

```java
import java.util.List;

record Report(int id, String title) {}

public class LazyListDemo {
    private static Report loadReport(int index) {
        System.out.println("Computing report " + index);
        return new Report(index, "Report-" + index);
    }

    public static void main(String[] args) {
        List<Report> reports =
                List.ofLazy(4, LazyListDemo::loadReport);

        System.out.println("List size: " + reports.size());

        Report first = reports.get(2);
        Report second = reports.get(2);

        System.out.println(first);
        System.out.println("Same object: " + (first == second));
        System.out.println(reports.get(0));
    }
}
```

Execution flow:

1. `List.ofLazy(4, ...)` creates a List with four positions. No report has been loaded yet.
2. `reports.size()` returns `4` without creating the reports because the size is already known.
3. `reports.get(2)` triggers the function with index `2`.
4. The subsequent `get(2)` call returns the stored value without running the function again.
5. `reports.get(0)` separately triggers computation at index `0`.

Access order does not have to follow index order. If the application only needs a few elements from a large list, the remaining elements may never be computed.

Key characteristics to remember:

- A negative size causes `List.ofLazy()` to throw `IllegalArgumentException`.
- A `null` computing function causes the factory to throw `NullPointerException`.
- Computed elements must not be `null`.
- The List does not allow adding, removing, or replacing elements; modification operations throw `UnsupportedOperationException`.
- `subList()` and `reversed()` preserve lazy evaluation behavior.
- The List and these views support `RandomAccess`.
- Lazy Lists do not implement `Serializable`.

The `equals()`, `hashCode()`, and `toString()` methods may trigger initialization of one or more elements. Therefore, logging the entire List or comparing two Lists can trigger many computations that the program did not explicitly request via `get()`.

## 3. Practicing Map.ofLazy

API signature:

```java
static <K, V> Map<K, V> ofLazy(
        Set<? extends K> keys,
        Function<? super K, ? extends V> computingFunction
)
```

Unlike List, Map takes a preexisting Set of keys. These keys are known as soon as the Map is created; only each key's value is computed lazily. The value-providing function accepts a key and returns the corresponding value.

Example loading country information by code:

```java
import java.util.Map;
import java.util.Set;

record Country(String code, String name) {}

public class LazyMapDemo {
    private static Country loadCountry(String code) {
        System.out.println("Loading " + code);
        return switch (code) {
            case "VN" -> new Country(code, "Vietnam");
            case "JP" -> new Country(code, "Japan");
            case "US" -> new Country(code, "United States");
            default -> throw new IllegalArgumentException(code);
        };
    }

    public static void main(String[] args) {
        Map<String, Country> countries = Map.ofLazy(
                Set.of("VN", "JP", "US"),
                LazyMapDemo::loadCountry
        );

        System.out.println(countries.containsKey("JP"));

        Country first = countries.get("JP");
        Country second = countries.get("JP");

        System.out.println(first);
        System.out.println("Same value: " + (first == second));

        System.out.println(countries.get("FR"));
    }
}
```

Execution flow:

1. `Map.ofLazy(...)` receives three keys `VN`, `JP`, and `US`. No country name has been loaded yet.
2. `containsKey("JP")` checks the known keys without needing to call the value-computing function.
3. The first `get("JP")` calls the function with key `JP` and stores the result.
4. The next `get("JP")` returns the stored value.
5. `get("FR")` returns `null` because `FR` is not in the provided key set; the computing function is not invoked for this key.

Limitations of a lazy Map:

- The input key set and computing function must not be `null`; null keys are not allowed.
- Keys must have an equivalence relation consistent with `equals()`.
- If the input key Set is modified after creating the Map, the created Map does not reflect those changes.
- The Map does not allow adding, removing, or updating mappings.
- Returned values must not be `null`. If business logic may find no value, return `Optional<V>`.
- `values()` and `entrySet()` also preserve lazy evaluation behavior.
- `equals()`, `hashCode()`, and `toString()` may trigger initialization of one or more values.
- Lazy Maps do not implement `Serializable`.

A lazy Map is useful when the key domain is fixed, yet creating each value is costly. Examples include configuration tables by country code, metadata by document type, computation tables for a known set of parameters, or service components selected by key.

Do not use `Map.ofLazy()` as an unbounded cache. It does not accept arbitrary keys, has no eviction, and has no refresh operation.

## 4. Practicing Set.ofLazy

`Set.ofLazy()` was added starting in JDK 27. API signature:

```java
static <E> Set<E> ofLazy(
        Set<? extends E> elementCandidates,
        Predicate<? super E> computingFunction
)
```

Instead of computing a value, this factory computes membership status for each candidate. The `Predicate` returns:

- `true`: the candidate is an element of the Set.
- `false`: the candidate is not an element of the Set.

Example checking enabled permissions:

```java
import java.util.EnumSet;
import java.util.Set;

enum Permission {
    READ, WRITE, ADMIN
}

public class LazySetDemo {
    private static boolean isEnabled(Permission permission) {
        System.out.println("Checking " + permission);

        return switch (permission) {
            case READ, WRITE -> true;
            case ADMIN -> false;
        };
    }

    public static void main(String[] args) {
        Set<Permission> enabled = Set.ofLazy(
                EnumSet.allOf(Permission.class),
                LazySetDemo::isEnabled
        );

        System.out.println(enabled.contains(Permission.READ));
        System.out.println(enabled.contains(Permission.READ));
        System.out.println(enabled.contains(Permission.ADMIN));
    }
}
```

Execution flow:

1. `EnumSet.allOf(Permission.class)` supplies the candidate set containing `READ`, `WRITE`, and `ADMIN`.
2. Creating the lazy Set does not call `isEnabled()`.
3. The first `contains(READ)` invokes the predicate for `READ` and stores the `true` result.
4. The second `contains(READ)` uses the stored result.
5. `contains(ADMIN)` now invokes the predicate for `ADMIN` and stores `false`.

A lazy Set evaluates only candidates in the input set. Calling `contains()` with an element outside the candidate set returns `false` and the predicate is not invoked for that element.

Points to note:

- The candidate set, the elements in the set, and the predicate must not be `null`.
- The candidate set must use `equals()` as its equivalence relation, or its comparator must be consistent with `equals()`.
- If the input candidate set is modified after creating the lazy Set, the resulting Set does not reflect those changes.
- The resulting Set does not allow adding or removing elements.
- The predicate is invoked at most once per candidate, even when multiple threads concurrently call `contains()`.
- Lazy Sets do not implement `Serializable`.

Operations that must iterate or compare the entire Set can cause multiple candidates to be evaluated. Just like List and Map, `equals()`, `hashCode()`, and `toString()` may trigger membership initialization for one or more candidates.

## 5. Guarantees under concurrent multi-threaded access

All three factories guarantee that the computing function is invoked successfully at most once per unit:

| Collection | Independent initialization unit |
|---|---|
| Lazy List | Each index |
| Lazy Map | Each key |
| Lazy Set | Each candidate |

If one thread is computing the element at index 2, another thread calling `get(2)` must wait for the result. The same applies to the same Map key and the same Set candidate. Different elements have separate initialization states.

The factories do not turn computation into an asynchronous task. The computing function is invoked when an access needs the result; the thread triggering the first access may have to wait for the function to finish. Therefore:

- Do not place I/O operations that could block indefinitely inside the computing function if multiple threads can access it concurrently.
- Do not recursively call the same collection with the same index, key, or candidate currently being computed.
- Do not use a lazy collection as a replacement for an executor, future, or timeout/cancellation mechanism.
- If the computing function depends on external mutable state, clearly define snapshots and synchronization of that state.

Thread-safe collection access does not automatically make stored objects thread-safe. If an element is a mutable object, threads must still synchronize when modifying that object's internal state.

## 6. Error handling and differences between Java 26 and Java 27

This is a difference to check when upgrading. In JDK 26, only `List.ofLazy()` and `Map.ofLazy()` exist; if the computing function throws an exception, the exception is propagated to the initial access and no value is recorded. A subsequent access can invoke the computing function again.

In JDK 27, lazy collections use a stored error state per index, key, or candidate:

| Scenario | Java 26 – List/Map | Java 27 – List/Map/Set |
|---|---|---|
| Computing function succeeds | Stores result and reuses it | Stores result and reuses it |
| Computing function throws unchecked exception | Propagates exception to caller; later access may retry | Transitions that unit to error state; first call throws `NoSuchElementException` with original exception as cause |
| Re-accessing a unit in error state | Can invoke computing function again | Throws `NoSuchElementException` again without re-invoking computing function |
| List/Map function returns `null` | Throws `NullPointerException`; does not store value | Transitions to error state and throws `NoSuchElementException` with `NullPointerException` as cause |
| Recursive computing function on same index/key/candidate | Throws `IllegalStateException` | Throws `NoSuchElementException` with `IllegalStateException` as cause |

Set has no case where the predicate returns null because `Predicate.test()` returns a primitive boolean.

Example testing List failure behavior on Java 27:

```java
import java.util.List;
import java.util.NoSuchElementException;

public class LazyFailureDemo {
    public static void main(String[] args) {
        List<String> values = List.ofLazy(2, index -> {
            if (index == 1) {
                throw new IllegalStateException("Cannot load item");
            }
            return "item-" + index;
        });

        for (int attempt = 1; attempt <= 2; attempt++) {
            try {
                System.out.println(values.get(1));
            } catch (NoSuchElementException e) {
                System.out.println("Attempt " + attempt);
                System.out.println("Cause: " + e.getCause());
            }
        }
    }
}
```

The first access to index 1 causes the computing function to throw `IllegalStateException`. Java 27 transitions this index to the error state and throws `NoSuchElementException` with a cause. The next access does not re-run the computing function; it continues to throw `NoSuchElementException`, but without a cause.

Therefore, the computing function should be deterministic and able to complete reliably. If the application needs retries when an external service fails transiently, implement retries inside the computing function or in the service layer before results enter the lazy collection. Do not assume subsequent collection calls will automatically retry as List/Map behaved in JDK 26.

## 7. Operations that can trigger unexpected initialization

Not only `get()` and `contains()` cause computation to occur. Operations that need to read elements can also trigger the computing function:

| Collection | Direct access | Other operations that may trigger computation |
|---|---|---|
| List | `get(index)` | `subList()` view when read, `reversed()` view when read, `equals()`, `hashCode()`, `toString()` |
| Map | `get(key)` | Iterating `values()` or `entrySet()`, `equals()`, `hashCode()`, `toString()` |
| Set | `contains(candidate)` | Iteration, comparison, `equals()`, `hashCode()`, `toString()` |

For example, logging:

```java
System.out.println(lazyList);
System.out.println(lazyMap);
System.out.println(lazySet);
```

can trigger many computing functions because `toString()` needs to represent the contents. Similarly, a debugger or monitoring tool calling `toString()` to display the collection can accidentally trigger expensive work.

When inspecting state, log information that does not force the collection to traverse elements—such as the known List size or the known Map keys. Avoid logging entire lazy collections on latency-sensitive execution paths.

## 8. Distinguishing lazy collections from Streams and regular collections

| Characteristic | Lazy collection | Stream |
|---|---|---|
| Data domain | Size, keys, or candidates fixed at creation | Source data and pipeline described; element count may depend on source |
| Computation timing | When each index, key, or candidate is accessed | When a terminal operation runs |
| Result storage | Each unit's result is memoized and reused | Regular Streams do not store processed results for reuse |
| Repeated access | Can retrieve computed elements again | Stream is one-shot; cannot be reused after terminal operation |
| Collection modification | Structural modification disallowed | Stream is not a collection to modify |
| Purpose | Hold a fixed dataset and initialize parts on demand | Transform, filter, and process a sequence of data |

Stream example:

```java
import java.util.List;
import java.util.stream.IntStream;

List<Report> reports = IntStream.range(0, 100)
        .mapToObj(LazyListDemo::loadReport)
        .toList();
```

The terminal operation `toList()` must consume the pipeline to build the List, so the reports are created during that execution. If you want to access index 2 repeatedly while computing the report only once, `List.ofLazy()` is a better fit.

Not every Stream pipeline is eager at creation time; Streams defer execution until the terminal operation. The difference is that after the terminal operation, a Stream is not a container that memoizes each result for repeated access.

## 9. Design limitations and when to use them

Lazy collections are designed for collections with a stable structure whose elements can be computed independently and are not necessarily all needed up front.

Good candidates:

- A List with a fixed number of positions where each element is expensive to load or create.
- A Map with a known key set where values are needed only for a subset of keys.
- A Set with a finite candidate set where determining membership is expensive.
- Computed values that can be retained for the entire lifetime of the collection.
- Computing functions that do not require per-item timeouts, cancellation, or refresh.

Poor fits:

- Lists that frequently need elements added or removed.
- Maps that must accept new keys per request.
- Sets that must add candidates after initialization.
- Values requiring expiration, refresh, or eviction.
- Computing functions with side effects that must re-run on every read.
- Data requiring direct nullability without a wrapper.
- Objects with resource lifecycles requiring periodic closing/opening or release.

All three collections are unmodifiable, yet that only protects the collection structure. If a value is a mutable object, its internal state can still change. For stable data easily shared across threads, return records or immutable objects.

Initialized elements may become eligible for certain JVM optimizations such as constant folding, similar to Lazy Constants. This is an optimization opportunity, not a guarantee that every access will be constant-folded or that every workload will be faster. Measure performance with a representative workload, accounting for initialization cost, the number of elements actually accessed, retained memory, and thread wait time.

## 10. Compiling and running with JDK 27

The lazy collection factories reside in `java.util` within the `java.base` module and are preview APIs. Use JDK 27 for both compilation and execution:

```bash
javac --enable-preview --release 27 -d out LazyCollectionsDemo.java
java --enable-preview -cp out LazyCollectionsDemo
```

`--add-modules` is not required because this is not an incubator module. Omitting `--enable-preview` causes the compiler or runtime to reject usage of the preview API.

Class files compiled with Java 27 preview must run on JDK 27 with preview enabled. Do not treat Java 27 preview class files as compatible with a Java 26 runtime. Before investigating errors, verify your toolchain:

```bash
javac -version
java -version
```

If compatibility with Java 26 must be preserved, use only `List.ofLazy()` and `Map.ofLazy()`, compiled and run with JDK 26 with preview enabled. `Set.ofLazy()` does not exist in the Java 26 API. In addition, re-check exception handling because JDK 26 and JDK 27 have different failure semantics.

## 11. Hands-on exercises

1. Create a List of 10,000 elements using `List.ofLazy()`. Log the index inside the computing function, and read only indexes 10 and 9000. Verify that the other indexes have not been computed.
2. Create a Map from a fixed set of product codes. The computing function loads the product description. Call the same key repeatedly, call a nonexistent key, and observe how many times the function executes.
3. Create a Set from `EnumSet.allOf()` for system features. The predicate reads an enabled/disabled setting. Call the same candidate repeatedly and compare check counts.
4. Have a computing function throw an unchecked exception at one index. On Java 27, access that index twice and observe `NoSuchElementException` with a cause the first time, followed by the remembered error state the second time.
5. Call `toString()` on a lazy List before and after reading an element. Observe which elements get initialized.
6. Compare the cost of an eager List, a Stream terminal operation, and `List.ofLazy()` when accessing 1%, 50%, and 100% of elements.

Upon completion, you should be able to explain: when the candidate set is fixed, which operations trigger computation, how many times each unit is computed, how errors are remembered, and which JDK version is permitted to run each example.

## References

1. [Oracle Java SE 27 API – List.ofLazy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html#ofLazy(int,java.util.function.IntFunction))
2. [Oracle Java SE 27 API – Map.ofLazy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html#ofLazy(java.util.Set,java.util.function.Function))
3. [Oracle Java SE 27 API – Set.ofLazy](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html#ofLazy(java.util.Set,java.util.function.Predicate))
4. [Oracle Java SE 26 API – List.ofLazy](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html#ofLazy(int,java.util.function.IntFunction))
5. [Oracle Java SE 26 API – Map.ofLazy](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html#ofLazy(java.util.Set,java.util.function.Function))
6. [Oracle – JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
7. [JEP 531 – Lazy Constants (Third Preview)](https://openjdk.org/jeps/531)
8. [Inside.java – Performance Improvements in JDK 27](https://inside.java/2026/09/28/performance-update-jdk27/)

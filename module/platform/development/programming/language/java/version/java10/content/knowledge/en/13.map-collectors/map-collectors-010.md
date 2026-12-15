# Comparing `Collectors.toUnmodifiableMap` with `Collectors.toMap` and `toConcurrentMap`

**Topic:** Map Collectors — Java 10 and later.

When turning a `Stream<T>` into a `Map<K,V>`, Java has three easily confused collector groups: `Collectors.toMap(...)`, `Collectors.toConcurrentMap(...)`, and `Collectors.toUnmodifiableMap(...)`. All of them take key and value mapper functions, and all must handle **duplicate keys**, yet they differ significantly in **result mutability**, **`CONCURRENT`/`UNORDERED` characteristics**, **implementation selection**, and **null rules**.

`toUnmodifiableMap` appeared in Java 10 and remains a current API; `toMap`/`toConcurrentMap` also continue to be used. This lesson focuses on the rules that still apply in modern Java. The four complete programs below have been verified with `javac --release 10`; no dependencies outside the JDK are needed.

## 1. Mental Model: Same Problem, Three Contracts

Suppose a stream contains strings `"ant"`, `"bear"`, `"cat"`. We want the first character as the key and the string length as the value:

~~~java
s -> s.substring(0, 1)  // keyMapper: String -> String
String::length          // valueMapper: String -> Integer
~~~

These are **illustrative function expressions**, valid only when placed inside `collect(...)` or a context with a suitable functional interface.

The three statements look like this:

~~~java
Map<String, Integer> ordinary = words.stream()
        .collect(Collectors.toMap(
                s -> s.substring(0, 1), String::length));

Map<String, Integer> immutable = words.stream()
        .collect(Collectors.toUnmodifiableMap(
                s -> s.substring(0, 1), String::length));

ConcurrentMap<String, Integer> concurrent = words.parallelStream()
        .collect(Collectors.toConcurrentMap(
                s -> s.substring(0, 1), String::length));
~~~

*This snippet assumes `words` is `List<String>`, proper imports exist, and keys are unique.*

In terms of final data, all three can yield the mappings `a=3, b=4, c=3`. However:

- **`toUnmodifiableMap`**: returns a `Map<K,V>` **whose mappings cannot be modified** after collection.
- **`toMap`**: returns a `Map<K,V>`; the specification **makes no guarantees** about concrete implementation class, mutability, serializability, or thread-safety. If you **need a guaranteed** mutable map type, use the overload with `mapFactory`.
- **`toConcurrentMap`**: returns a `ConcurrentMap<K,V>` using a collector with **`CONCURRENT`** and **`UNORDERED`** characteristics. It fits parallel accumulation that does not need to preserve encounter order; **do not confuse** that with a guarantee that the result is always a specific implementation or always permits every mutation operation.

In particular, **"returning a `Map`" does not mean "that map is guaranteed mutable,"** and **"collecting from a parallel stream" does not mean "you must use `toConcurrentMap`."**

## 2. Overview Comparison Table

| Property | `toMap` | `toConcurrentMap` | `toUnmodifiableMap` |
| --- | --- | --- | --- |
| Return type | `Map<K,V>` | `ConcurrentMap<K,V>` | `Map<K,V>` |
| `CONCURRENT` collector | **No** | **Yes** | **No** |
| `UNORDERED` collector | Not marked `UNORDERED` in these overloads | **Yes** | Not a concurrent collector; does not promise Map order as a contract |
| Guaranteed unmodifiable result? | **No guarantee** | **No mutability guarantee** | **Yes** |
| Has `mapFactory` overload? | **Yes** (4 arguments) | **Yes** (4 arguments, supplier creates `ConcurrentMap`) | **No** |
| 2 arguments with duplicate key | `IllegalStateException` | `IllegalStateException` | `IllegalStateException` |
| Has `mergeFunction` overload? | Yes | Yes | Yes |
| Works on `parallelStream()`? | Yes | Yes | Yes |
| Optimization for unordered parallel accumulation | Must merge intermediate maps | Concurrent/unordered collector can help | Returns unmodifiable result; not a concurrent collector |
| `null` from key/value mapper | Depends on contract/implementation; do not rely on null acceptance, 2-arg `toMap` on tested JDK throws NPE on null value | Common default implementations reject null keys/values; tested example throws NPE | **Explicitly rejects both null keys and null values with NPE** |
| Iteration order of returned `Map` | No class/iteration-order guarantee without choosing a factory | Does not rely on encounter order | No iteration-order guarantee |

**Read the table carefully:** `CONCURRENT` is a characteristic of the **collector**, not a substitute guarantee for thread safety of every object stored inside the map. `UNORDERED` is a collection characteristic, not a promise that the map will sort keys. For `toConcurrentMap`, even though the return type is `ConcurrentMap`, the API still does not guarantee a concrete class name or mutability; if you specifically need a mutable `ConcurrentHashMap`, select an explicit factory.

## 3. Overloads to Know

### `Collectors.toMap`

~~~java
toMap(keyMapper, valueMapper)
toMap(keyMapper, valueMapper, mergeFunction)
toMap(keyMapper, valueMapper, mergeFunction, mapFactory)
~~~

- **Two arguments:** each key must appear at most once according to `equals`; otherwise, `collect` throws `IllegalStateException`.
- **Three arguments:** on duplicate keys, combine two values using `BinaryOperator<U> mergeFunction`.
- **Four arguments:** choose the map implementation via `Supplier<M> mapFactory`. For example, `LinkedHashMap::new` when a mutable map with insertion order is needed, or `TreeMap::new` when keys must be sorted by natural/custom comparator.

`toMap` is not a concurrent collector, yet it can still **be used with parallel streams**: the stream framework merges intermediate maps. That can incur the cost of merging many entries; it does not mean parallelizing `toMap` is wrong or unsafe when used properly with the Stream API.

### `Collectors.toConcurrentMap`

~~~java
toConcurrentMap(keyMapper, valueMapper)
toConcurrentMap(keyMapper, valueMapper, mergeFunction)
toConcurrentMap(keyMapper, valueMapper, mergeFunction, mapFactory)
~~~

This group returns a `ConcurrentMap` and is a `CONCURRENT`/`UNORDERED` collector. The four-argument overload requires a factory producing a `ConcurrentMap`, such as `ConcurrentHashMap::new` or `ConcurrentSkipListMap::new` for compatible key types.

It does not guarantee the stream will automatically run faster. Performance depends on element count, key distribution, contention when many elements produce the same key, computation cost, and environment. Measure on realistic workloads if performance is the goal.

### `Collectors.toUnmodifiableMap` — introduced in Java 10

~~~java
toUnmodifiableMap(keyMapper, valueMapper)
toUnmodifiableMap(keyMapper, valueMapper, mergeFunction)
~~~

There are only **two** overloads in this API group. There is no overload taking `mapFactory`, and the result is guaranteed to be an **unmodifiable `Map`**. If you need a sorted structure or a specific implementation and want to expose a read-only view, design data creation/publication separately; `toUnmodifiableMap` does not let you pick the output class.

This method **does not ignore nulls**: per the Java API, if `keyMapper` or `valueMapper` returns `null`, collection throws `NullPointerException`. That condition must be handled before calling the collector.

## 4. Complete Example 1 — Same Input, Three Results, and Two Explicit Factories

Save as **`CollectorComparisonDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

public class CollectorComparisonDemo {
    static String key(String text) {
        return text.substring(0, 1);
    }

    public static void main(String[] args) {
        List<String> words = List.of("ant", "bear", "cat");

        Map<String, Integer> standard = words.stream()
                .collect(Collectors.toMap(
                        CollectorComparisonDemo::key, String::length));

        Map<String, Integer> immutable = words.stream()
                .collect(Collectors.toUnmodifiableMap(
                        CollectorComparisonDemo::key, String::length));

        ConcurrentMap<String, Integer> concurrent = words.parallelStream()
                .collect(Collectors.toConcurrentMap(
                        CollectorComparisonDemo::key, String::length));

        System.out.println("toMap=" + new TreeMap<>(standard));
        System.out.println("unmodifiable=" + new TreeMap<>(immutable));
        System.out.println("concurrent=" + new TreeMap<>(concurrent));

        try {
            immutable.put("d", 5);
        } catch (UnsupportedOperationException expected) {
            System.out.println("unmodifiable-put=UnsupportedOperationException");
        }

        LinkedHashMap<String, Integer> chosen = words.stream()
                .collect(Collectors.toMap(
                        CollectorComparisonDemo::key,
                        String::length,
                        (left, right) -> right,
                        LinkedHashMap::new));
        chosen.put("d", 5);
        System.out.println("chosen=" + chosen);

        ConcurrentHashMap<String, Integer> chosenConcurrent = words.parallelStream()
                .collect(Collectors.toConcurrentMap(
                        CollectorComparisonDemo::key,
                        String::length,
                        Integer::sum,
                        ConcurrentHashMap::new));
        chosenConcurrent.put("d", 5);
        System.out.println("chosen-concurrent=" + new TreeMap<>(chosenConcurrent));
    }
}
~~~

Compile and run on a JDK still supporting target Java 10:

~~~bash
javac --release 10 CollectorComparisonDemo.java
java CollectorComparisonDemo
~~~

**Exact stdout:**

~~~text
toMap={a=3, b=4, c=3}
unmodifiable={a=3, b=4, c=3}
concurrent={a=3, b=4, c=3}
unmodifiable-put=UnsupportedOperationException
chosen={a=3, b=4, c=3, d=5}
chosen-concurrent={a=3, b=4, c=3, d=5}
~~~

Explanation:

1. The first three lines share identical mappings thanks to identical `keyMapper` and `valueMapper`. They use `new TreeMap<>(...)` solely **to print in deterministic order**, not asserting that the source maps are sorted.
2. `immutable.put("d", 5)` throws `UnsupportedOperationException`, matching the `toUnmodifiableMap` contract.
3. `chosen` uses supplier `LinkedHashMap::new`. Being an explicitly specified mutable class, `put` succeeds; on a sequential stream with no duplicates, insertion order reflects source word order.
4. `chosenConcurrent` uses supplier `ConcurrentHashMap::new`. This is the explicit choice when the author **specifically needs a mutable concurrent map**; `put` succeeds.
5. `standard` from two-argument `toMap` **is not tested for mutability** because the contract does not guarantee every version/implementation returns a mutable map. When certainty is needed, use a factory like `chosen`.

Do not conclude from this small example that `toConcurrentMap` will be faster. This demonstrates *contract* and result types, not a benchmark.

## 5. Duplicate Keys — Throw by Default, Combine When Merged

A **duplicate key** occurs when two input elements are mapped by `keyMapper` into two keys considered equal according to `equals`, not only when the input objects are identical.

For `"ant"` and `"apple"`, both produce key `"a"`. With the two-argument overload:

~~~java
words.stream().collect(Collectors.toMap(keyMapper, valueMapper));
words.stream().collect(Collectors.toUnmodifiableMap(keyMapper, valueMapper));
words.stream().collect(Collectors.toConcurrentMap(keyMapper, valueMapper));
~~~

*These three lines are syntax illustrations inside a method, assuming `words`, `keyMapper`, and `valueMapper`.* All three **throw `IllegalStateException`** on duplicate keys.

Do not confuse this exception with `IllegalArgumentException` from `Map.of(...)` when passing duplicate literal keys. In these Collector APIs, **`IllegalStateException`** is the exception thrown when a two-argument overload encounters duplicates.

### Using `mergeFunction` for duplicates

~~~java
Map<String, Integer> totals = words.stream()
        .collect(Collectors.toMap(
                s -> s.substring(0, 1), String::length, Integer::sum));
~~~

When two values for key `"a"` are `3` and `5`, `Integer::sum` gives `8`. Similar merge functions can be used with `toConcurrentMap` and `toUnmodifiableMap`.

**Merge design notes:**

- To work smoothly in parallel collection, the merge should be **associative** and, when order is not guaranteed (especially with concurrent/unordered collectors), **commutative** if results must be order-independent.
- `Integer::sum` is an easy-to-verify example: adding small non-overflowing integers yields the same result regardless of grouping order.
- Merge functions like `(oldValue, newValue) -> oldValue` or ordered string joining can **depend on processing order**; with `toConcurrentMap` on parallel streams, do not expect the "first" value in encounter order to win.
- A merge function under `Map.merge` returning `null` can cause the mapping to be removed; it is not a general way to keep a nullable value. Design duplicate policies transparently.
- Mappers and merge functions must obey the Stream API's non-interference rules; do not mutate the source or shared state without proper synchronization.

### Complete Example 2 — Throwing vs. Resolving Duplicates with `Integer::sum`

Save **`DuplicateKeysDemo.java`**:

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

public class DuplicateKeysDemo {
    static String key(String text) {
        return text.substring(0, 1);
    }

    static void check(String label, Runnable action) {
        try {
            action.run();
            System.out.println(label + "=accepted");
        } catch (IllegalStateException expected) {
            System.out.println(label + "=IllegalStateException");
        }
    }

    public static void main(String[] args) {
        List<String> words = List.of("ant", "apple", "bee");

        check("toMap-duplicate", () -> words.stream()
                .collect(Collectors.toMap(DuplicateKeysDemo::key, String::length)));

        check("toUnmodifiableMap-duplicate", () -> words.stream()
                .collect(Collectors.toUnmodifiableMap(DuplicateKeysDemo::key, String::length)));

        check("toConcurrentMap-duplicate", () -> words.stream()
                .collect(Collectors.toConcurrentMap(DuplicateKeysDemo::key, String::length)));

        Map<String, Integer> standard = words.stream()
                .collect(Collectors.toMap(
                        DuplicateKeysDemo::key, String::length, Integer::sum));

        Map<String, Integer> immutable = words.stream()
                .collect(Collectors.toUnmodifiableMap(
                        DuplicateKeysDemo::key, String::length, Integer::sum));

        ConcurrentMap<String, Integer> concurrent = words.parallelStream()
                .collect(Collectors.toConcurrentMap(
                        DuplicateKeysDemo::key, String::length, Integer::sum));

        System.out.println("toMap-sum=" + new TreeMap<>(standard));
        System.out.println("unmodifiable-sum=" + new TreeMap<>(immutable));
        System.out.println("concurrent-sum=" + new TreeMap<>(concurrent));
    }
}
~~~

Run:

~~~bash
javac --release 10 DuplicateKeysDemo.java
java DuplicateKeysDemo
~~~

Stdout:

~~~text
toMap-duplicate=IllegalStateException
toUnmodifiableMap-duplicate=IllegalStateException
toConcurrentMap-duplicate=IllegalStateException
toMap-sum={a=8, b=3}
unmodifiable-sum={a=8, b=3}
concurrent-sum={a=8, b=3}
~~~

The last three results match in **data**, which does not mean the collectors are identical in thread-safety, mutability, or ordering rules.

## 6. Comparing Null Rules

**`toUnmodifiableMap` has the strongest null guarantee among the three**: it neither creates `null` keys nor creates `null` values. If a mapper returns null, `collect` throws `NullPointerException`. Sanitize inputs before collecting.

For `toMap` and `toConcurrentMap`, statements should be more careful:

- Two-argument `toMap` on the tested JDK throws NPE when `valueMapper` returns null. Do not rely on **null keys** definitely being accepted: the API does not guarantee a concrete map implementation; `HashMap` and `TreeMap` have different null policies. When specifying `mapFactory`, follow that class's contract.
- Default `toConcurrentMap` on the tested JDK throws NPE if the key or value mapper returns null. Common concurrent maps like `ConcurrentHashMap` also reject null keys/values. Even with a custom factory, avoid using null to signal missing data in a concurrent pipeline.
- With `toUnmodifiableMap`, **both null keys and null values are forbidden by the Javadoc contract**, independent of implementation quirks.

If a mapper can return null, pick one of three approaches:

1. **Drop** records missing required data using `filter` before `collect`, or filter after a `map` step that may produce null.
2. **Substitute a valid domain value**, such as a non-null default key, if business rules permit.
3. **Fail explicitly** with `Objects.requireNonNull(value, "message")` or validate input data before the pipeline, rather than letting the collector throw a generic error.

Do not silently filter away a required record if null indicates a data error.

### Complete Example 3 — Null Keys/Values and a Sanitized Pipeline

Save **`NullAndMappingDemo.java`**:

~~~java
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class NullAndMappingDemo {
    static void check(String label, Runnable action) {
        try {
            action.run();
            System.out.println(label + "=accepted");
        } catch (NullPointerException expected) {
            System.out.println(label + "=NullPointerException");
        }
    }

    public static void main(String[] args) {
        check("unmodifiable-null-key", () -> Stream.of("a", "bad")
                .collect(Collectors.toUnmodifiableMap(
                        s -> "bad".equals(s) ? null : s, String::length)));

        check("unmodifiable-null-value", () -> Stream.of("a", "bad")
                .collect(Collectors.toUnmodifiableMap(
                        s -> s, s -> "bad".equals(s) ? null : s.length())));

        check("concurrent-null-key", () -> Stream.of("a", "bad")
                .collect(Collectors.toConcurrentMap(
                        s -> "bad".equals(s) ? null : s, String::length)));

        check("concurrent-null-value", () -> Stream.of("a", "bad")
                .collect(Collectors.toConcurrentMap(
                        s -> s, s -> "bad".equals(s) ? null : s.length())));

        check("toMap-null-value", () -> Stream.of("a", "bad")
                .collect(Collectors.toMap(
                        s -> s, s -> "bad".equals(s) ? null : s.length())));

        Map<String, Integer> cleaned = Stream.of("a", null, "bb")
                .filter(Objects::nonNull)
                .collect(Collectors.toUnmodifiableMap(s -> s, String::length));
        System.out.println("cleaned=" + new TreeMap<>(cleaned));
    }
}
~~~

Compile/run:

~~~bash
javac --release 10 NullAndMappingDemo.java
java NullAndMappingDemo
~~~

**Exact stdout:**

~~~text
unmodifiable-null-key=NullPointerException
unmodifiable-null-value=NullPointerException
concurrent-null-key=NullPointerException
concurrent-null-value=NullPointerException
toMap-null-value=NullPointerException
cleaned={a=1, bb=2}
~~~

These error checks demonstrate the behavior of the JDK running the example. The rule **directly guaranteed by the API documentation** in this group is that `toUnmodifiableMap` rejects null keys and values. `cleaned` shows filtering nulls from the source before invoking `String::length` and the collector.

**Note on failure location:** If `valueMapper` is `String::length` and the input itself is null, invoking the mapper throws NPE before the collector handles any value. When diagnosing a stack trace, check **which step actually dereferenced null**, instead of assuming NPE always came from the map factory.

## 7. How Does a Concurrent Collector Differ from a Parallel Stream?

`parallelStream()` asks the Stream API to allow parallel pipeline execution when appropriate. Yet the **`CONCURRENT`** characteristic is a **collector** promise about how it accumulates into a result container; the two concepts are not identical.

- `toMap` can consume data from a parallel stream, though the collector itself **does not carry `CONCURRENT`**. The framework accumulates intermediate results and uses a *combiner* to merge maps.
- `toConcurrentMap` carries `CONCURRENT` and `UNORDERED`, so under suitable conditions it can accumulate concurrently into a concurrent result container. It does not require sorted keys and does not guarantee encounter order.
- `toUnmodifiableMap` can also be used on parallel streams; the finished product is unmodifiable. **Running on a parallel stream does not turn it into a concurrent collector**, nor does it make mutable value objects thread-safe.

### Complete Example 4 — Same Counting Result, Different Collector Characteristics

Save **`ParallelMapCollectorsDemo.java`**:

~~~java
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collector;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class ParallelMapCollectorsDemo {
    public static void main(String[] args) {
        Collector<Integer, ?, Map<Integer, Integer>> ordinaryCollector =
                Collectors.toMap(n -> n % 4, n -> 1, Integer::sum);

        Collector<Integer, ?, ConcurrentMap<Integer, Integer>> concurrentCollector =
                Collectors.toConcurrentMap(n -> n % 4, n -> 1, Integer::sum);

        Collector<Integer, ?, Map<Integer, Integer>> immutableCollector =
                Collectors.toUnmodifiableMap(n -> n % 4, n -> 1, Integer::sum);

        Map<Integer, Integer> ordinary = IntStream.rangeClosed(1, 1000)
                .parallel().boxed().collect(ordinaryCollector);

        ConcurrentMap<Integer, Integer> concurrent = IntStream.rangeClosed(1, 1000)
                .parallel().boxed().collect(concurrentCollector);

        Map<Integer, Integer> immutable = IntStream.rangeClosed(1, 1000)
                .parallel().boxed().collect(immutableCollector);

        System.out.println("ordinary=" + new TreeMap<>(ordinary));
        System.out.println("concurrent=" + new TreeMap<>(concurrent));
        System.out.println("unmodifiable=" + new TreeMap<>(immutable));

        System.out.println("toMap-CONCURRENT=" + ordinaryCollector.characteristics()
                .contains(Collector.Characteristics.CONCURRENT));

        System.out.println("toConcurrentMap-CONCURRENT=" + concurrentCollector.characteristics()
                .contains(Collector.Characteristics.CONCURRENT));

        System.out.println("toConcurrentMap-UNORDERED=" + concurrentCollector.characteristics()
                .contains(Collector.Characteristics.UNORDERED));

        System.out.println("toUnmodifiableMap-CONCURRENT=" + immutableCollector.characteristics()
                .contains(Collector.Characteristics.CONCURRENT));
    }
}
~~~

Run:

~~~bash
javac --release 10 ParallelMapCollectorsDemo.java
java ParallelMapCollectorsDemo
~~~

Stdout:

~~~text
ordinary={0=250, 1=250, 2=250, 3=250}
concurrent={0=250, 1=250, 2=250, 3=250}
unmodifiable={0=250, 1=250, 2=250, 3=250}
toMap-CONCURRENT=false
toConcurrentMap-CONCURRENT=true
toConcurrentMap-UNORDERED=true
toUnmodifiableMap-CONCURRENT=false
~~~

`IntStream.rangeClosed(1, 1000)` has 1,000 numbers, with each remainder modulo 4 appearing 250 times. Since `Integer::sum` produces results independent of merge order in this range, all three collectors yield the same map. However, only `toConcurrentMap` has the two collector characteristics noted above.

**Do not infer a performance advantage from stdout.** To choose between `toMap` and `toConcurrentMap` for large datasets, run methodical benchmarks: element count, distinct key count, contention on duplicate keys, mapper/merge cost, thread count, JVM flags, and GC all affect results.

## 8. Choosing Ordering, Concrete Map Type, and Mutability

### If you need a mutable Map of a specific class

Use the four-argument overload of `toMap`:

~~~java
LinkedHashMap<String, Integer> ordered = words.stream()
        .collect(Collectors.toMap(
                s -> s.substring(0, 1),
                String::length,
                (left, right) -> right,
                LinkedHashMap::new));
~~~

This is an **illustrative snippet inside a method**, assuming `words` holds strings and appropriate imports exist. With a sequential stream having encounter order, `LinkedHashMap` preserves insertion order. However, the `(left, right) -> right` policy **selects the right-hand value** on key collisions; verify this matches business logic rather than adding it just to satisfy the method signature.

If you want a map with sorted keys, choose `TreeMap::new` with compatible key types/comparator. If concurrent access and a concrete class are needed, use the four-argument overload of `toConcurrentMap` with `ConcurrentHashMap::new` or a suitable `ConcurrentMap` implementation.

### If you need an unmodifiable Map

When mappers are non-null and no specific implementation class is required:

~~~java
Map<String, Integer> result = words.stream()
        .collect(Collectors.toUnmodifiableMap(
                s -> s.substring(0, 1),
                String::length,
                Integer::sum));
~~~

`result` cannot be modified via `put` or `remove`; this is the **guaranteed** distinction compared to the other two collector groups. However, if values are mutable `List`s or domain objects, `toUnmodifiableMap` does not deep-copy them.

If you already have a previously constructed mutable map, `Map.copyOf(mutableMap)` can also produce an unmodifiable result from existing mappings. That is an option for a **snapshot from an existing map**, unlike `toUnmodifiableMap` which collects **directly from a Stream**. Neither automatically deep-freezes mutable values.

### If you need a map that is both sorted and unmodifiable to callers

`toUnmodifiableMap` takes no map factory, so it promises no iteration order. One custom design option is to populate a `TreeMap` and return only `Collections.unmodifiableSortedMap(...)` through the API, while **never exposing or mutating the backing map**. This wrapper is a view, not automatically a deep snapshot; if anything else mutates the backing map, observed contents can change. Which choice fits depends on ordering requirements, data ownership, and concurrent access.

## 9. Thread-Safety, Immutability, and Limitations to Remember

### `ConcurrentMap` does not make keys/values automatically thread-safe

`toConcurrentMap` provides a container adhering to the `ConcurrentMap` concurrent-access contract. Yet if a value is an `ArrayList` or an object with unsynchronized setters, fetching the value and mutating it can still cause data races. A concurrent map **does not automatically make objects inside the map thread-safe**.

When aggregating values from parallel streams, use merge functions without unsynchronized side effects, and do not mutate a shared list outside clearly designed concurrency rules.

### `Unmodifiable` does not necessarily mean deep immutable

`toUnmodifiableMap` blocks modifying **the mapping pairs at the map layer**, yet if a value is held as a reference to a mutable object, state inside the value can still change. For a deeper snapshot, copy or convert each value (and key if needed) to an appropriate immutable structure **before finalizing** the map.

### `parallelStream()` does not guarantee speed

For small datasets or cheap mappers, the overhead of splitting work and combining results can outweigh the benefits. `toConcurrentMap` can help when elements are mostly independent and encounter order does not matter, though high key contention can create lock/CAS contention. Decide based on profiling/benchmarking rather than collector names.

### Do not mutate the source while the Stream is running

Avoid mutating the source collection from inside `map`/`merge` pipeline steps or from another thread without an appropriate synchronization protocol or source mode. A concurrent collector does not make arbitrary source mutation safe.

## 10. Process for Choosing a Collector by Requirement

| Requirement | Initial Recommendation | What to Verify |
| --- | --- | --- |
| Build a read-only lookup map to expose via API | `toUnmodifiableMap` | Mappers never return null; duplicates handled; whether values are immutable |
| Collect into a map by key from a normal stream | `toMap` | Any duplicates? Need a factory to guarantee mutability/iteration order? |
| Specifically need a mutable `HashMap`/`LinkedHashMap` | `toMap(..., merge, factory)` | Appropriate merge policy and exact supplier class |
| Need a `ConcurrentMap` interface result with a concurrent/unordered collector | `toConcurrentMap` | Encounter order not needed; merge safe in parallel |
| Specifically need a mutable `ConcurrentHashMap` | `toConcurrentMap(..., merge, ConcurrentHashMap::new)` | Valid keys/values; do not rely on iteration order |
| Keys may repeat, want to sum quantities | Any of the three with `Integer::sum` | Check overflow for large counts; merge must fit |
| Keys may repeat, want the "latest record" by a time field | Merge based on explicit timestamp/priority | Do not use thread execution order to decide "latest" |
| Mapper may return null | Validate/filter/remodel before `collect` | `toUnmodifiableMap` rejects nulls; do not rely on accidental behavior of a map implementation |
| Need a Map with stable key order | Choose `TreeMap` via `toMap` factory, or separate strategy | `toUnmodifiableMap`/`toConcurrentMap` make no default order guarantee |
| Already have a map and want an unmodifiable snapshot | `Map.copyOf(existingMap)` | Still a shallow copy of keys/values; concurrent source mutations must be managed separately |

**Short checklist:** determine (1) can keys repeat; (2) merge policy; (3) are nulls possible; (4) must the map be modified afterward; (5) is concurrent aggregation needed; (6) is ordering required; (7) are keys/values mutable. Answering these upfront avoids picking collectors by guesswork.

## 11. Common Mistakes and Fixes

**Mistake 1 — "Default `toMap` always returns a mutable `HashMap`."** Not guaranteed by Javadoc. If code requires a specific mutable map, use the overload with a supplier.

**Mistake 2 — "`toConcurrentMap` cannot be used with sequential streams."** False. This collector can still be used with `stream()`; its concurrent/unordered characteristics describe how it may be used, not a requirement that the source be parallel.

**Mistake 3 — "`toMap` cannot be used with `parallelStream()`."** False. It can be used in parallel; the framework combines intermediate maps. The difference from `toConcurrentMap` lies in accumulation mechanics and collector characteristics, not a prohibition.

**Mistake 4 — "`toUnmodifiableMap` has a `mapFactory` overload."** It does not. If a specific map type or ordering is required, design map creation/publication differently.

**Mistake 5 — "On duplicate keys, the collector overwrites the old value automatically."** In the two-argument overloads of all three groups, duplicate keys throw `IllegalStateException`. To overwrite or combine, supply an appropriate merge function.

**Mistake 6 — "Using `(a,b)->a` with parallel/concurrent always keeps the first Stream element."** Do not expect this with `toConcurrentMap`, which is an unordered collector. If you need a record by business criterion, explicitly compare timestamp/sequence ID and define tie-breaking rules.

**Mistake 7 — "`toUnmodifiableMap` skips nulls or creates null entries."** False; a mapper returning a null key or value causes `NullPointerException`. If null is valid in the domain, model or handle it beforehand.

**Mistake 8 — "An unmodifiable Map means immutable values."** False; mutable values can still be modified through another reference. Freeze or copy layers as needed.

**Mistake 9 — "A concurrent Map guarantees thread-safe mutations on value objects."** No. Only the container obeys the concurrent map contract; internal value state remains the program's responsibility.

**Mistake 10 — "Printing a Map directly and asserting order is a reliable unit test."** Not for maps with no guaranteed order. Compare `Map.equals` or `size`/`get`; if ordered printing is needed, use `new TreeMap<>(result)` when keys support sorting.

## 12. Self-Check Questions

1. All three collectors take `keyMapper` and `valueMapper`. What is the clearest difference in mutability between `toUnmodifiableMap` and `toMap`?
2. Can `toMap` be used on a parallel stream? Is it a concurrent collector?
3. What are the two important collector characteristics of `toConcurrentMap`?
4. When using the two-argument overload and two elements produce equal keys, how do all three collectors behave?
5. Why is `Integer::sum` suitable for parallel counting/summing?
6. If a key from the mapper is `null`, what does `toUnmodifiableMap` do? Should you rely on a `toMap` implementation sometimes accepting a null key?
7. When specifically needing a mutable `LinkedHashMap`, which overload do you use?
8. When using `toUnmodifiableMap` to build `Map<String, List<String>>`, does a mutable list value automatically become unmodifiable?
9. Why isn't `toConcurrentMap` on a parallel stream guaranteed to always be faster than `toMap`?
10. To get an unmodifiable map from an already-existing map, which API can you use instead of collecting a Stream?

**Answers:**

1. `toUnmodifiableMap` **guarantees** an unmodifiable result; `toMap` does not guarantee mutability of the returned map type.
2. Yes, it can; however, `toMap` is not a `CONCURRENT` collector.
3. `CONCURRENT` and `UNORDERED`.
4. All three throw `IllegalStateException` on duplicate keys without a merge function.
5. Addition (when non-overflowing) is associative and commutative; results do not depend on merge order.
6. `NullPointerException`; no, handle nulls explicitly.
7. `Collectors.toMap(keyMapper, valueMapper, mergeFunction, LinkedHashMap::new)`.
8. No; the outer map is unmodifiable, but inner lists remain the same references and must be handled separately.
9. Overhead, contention levels, key counts, merge cost, and runtime environment can differ; measure.
10. `Map.copyOf(existingMap)`, remembering that key/value objects are still shallow-copied.

## 13. Java Documentation References Still Applicable

- **Oracle Javadoc — `Collectors` (Java SE 26), containing `toMap`, `toConcurrentMap`, and `toUnmodifiableMap` overloads:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html
- **Oracle Javadoc — `Collector.Characteristics`:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collector.Characteristics.html
- **Oracle Javadoc — `ConcurrentMap`:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentMap.html
- **Oracle Javadoc — `Map` and `Map.copyOf`:** https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html
- **Oracle Core Libraries Guide — Creating Unmodifiable Lists, Sets, and Maps:** https://docs.oracle.com/en/java/javase/21/core/creating-immutable-lists-sets-and-maps.html

**Conclusion:** Choose `toUnmodifiableMap` when **an unmodifiable map result is required** and data is valid; choose `toMap` for general map collection or when specifying a concrete implementation; choose `toConcurrentMap` when a **concurrent/unordered collector** returning a `ConcurrentMap` is required. With all three, handle **duplicate keys**, **nulls**, **merge functions**, **ordering**, and **key/value mutability** based on actual API contracts, not accidental default JDK classes.

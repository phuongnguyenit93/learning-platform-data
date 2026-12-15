# IDENTITY_FINISH, UNORDERED, and CONCURRENT in custom Java Collectors

## 1. Why does a Collector have Characteristics?

In Java Stream, `collect(Collector)` is a **terminal operation** that performs *mutable reduction*: traversing elements and accumulating them into one or more containers. A `Collector<T, A, R>` describes how to perform this process through:

- `T`: the type of incoming elements.
- `A`: the type of the intermediate accumulation container, sometimes hidden from the caller.
- `R`: the type of the final result returned by `collect`.
- `supplier()`: creates an empty container.
- `accumulator()`: inserts an element `T` into container `A`.
- `combiner()`: merges two `A` containers, especially during parallel execution.
- `finisher()`: converts `A` into `R` after accumulation finishes.

Beyond the four functions, a collector has `characteristics()` returning a `Set<Collector.Characteristics>`. These characteristics tell the Stream framework **what behavior the collector promises** and allow it to select an appropriate reduction strategy. They are **not decorative annotations or switches for automatic modes**.

From Java 8 through current JDKs, there are exactly **three enum values** to learn in `Collector.Characteristics`:

| Characteristic | Core promise |
| --- | --- |
| `IDENTITY_FINISH` | The finisher is effectively the identity function: `A` can be used directly as `R`, so the framework is allowed to **skip the finisher step**. |
| `UNORDERED` | The collector **does not promise** to preserve the *encounter order* of input elements when determining the result. |
| `CONCURRENT` | The accumulator may be called **concurrently from multiple threads on the same container `A`** while remaining correct. |

Each flag is an **implementation contract**, not a "try it to see if it runs faster" option. Declaring one inaccurately can let code appear to work on small datasets while dropping elements, returning wrong ordering, skipping transformations, or introducing race conditions on parallel streams.

## 2. The accumulation cycle and meaning of the flags

For a **sequential** stream, this can be visualized as:

~~~text
supplier() -> container A
  -> accumulator(A, x1)
  -> accumulator(A, x2)
  -> ...
  -> finisher(A) -> result R
~~~

When running in **parallel**, the framework may create multiple separate containers so tasks can process partitions of the input and then combine them:

~~~text
supplier -> A1    +    supplier -> A2
    |                       |
accumulate group 1     accumulate group 2
    |                       |
    +--- combiner(A1,A2) ---+
                 |
             finisher
                 |
                 R
~~~

For a collector with the `CONCURRENT` characteristic and suitable ordering conditions, the implementation **is allowed** to have multiple threads feed elements into **the same container** rather than creating and merging multiple containers. The framework is not forced to use that strategy on every run.

**Two foundational laws that must not be violated:**

1. **Identity constraint of the combiner:** combining an accumulated result with an empty container must produce an equivalent result.
2. **Associativity constraint:** how the data is split into parts and combined must not change the meaning of the reduction. For an ordered collector, results must be equivalent while preserving encounter order; for an unordered collector, differences solely due to ordering may be acceptable.

For example, adding numbers can be grouped in multiple ways; whereas "picking the last element based on whichever task finishes first" typically **does not satisfy** the required associativity and determinism.

## 3. IDENTITY_FINISH: no final container transformation needed

### 3.1. When may it be marked?

`IDENTITY_FINISH` means the finisher is the identity function and may be omitted. If this characteristic is set, an unchecked cast from `A` to `R` must succeed according to the Java contract.

Appropriate examples:

- `A = List<String>`, `R = List<String>`, where the container itself is already the result to return.
- `A = Set<Integer>`, `R = Set<Integer>`, with no need to construct a different result type.
- The `Collector.of(supplier, accumulator, combiner)` factory **automatically attaches `IDENTITY_FINISH`** for that three-component form.

Example of `Collector.of` building a list-collecting collector:

~~~java
Collector<String, List<String>, List<String>> toList =
        Collector.of(
                ArrayList::new,
                List::add,
                (left, right) -> {
                    left.addAll(right);
                    return left;
                });
~~~

This is **illustrative code inside a class that has imported `Collector`, `ArrayList`, and `List`**. `supplier` creates an empty List; `accumulator` appends a string; `combiner` merges two lists in left-then-right order; the final result is the accumulated List itself, so no type-converting finisher is needed. On an ordered source, this merge preserves encounter order even when the Stream splits partitions to run in parallel.

### 3.2. When must it NOT be marked?

If the intermediate container must be converted into another type, the collector does not have an identity finish.

Example storing `count` and `sum` in `long[2]` and then returning a report string:

~~~java
Collector<Integer, long[], String> report = Collector.of(
        () -> new long[2],
        (a, n) -> {
            a[0]++;
            a[1] += n;
        },
        (a, b) -> {
            a[0] += b[0];
            a[1] += b[1];
            return a;
        },
        a -> "count=" + a[0] + ", sum=" + a[1],
        Collector.Characteristics.UNORDERED);
~~~

This is an **illustrative snippet with appropriate imports**. `A = long[]`, `R = String`: the finisher actually constructs a string, so `IDENTITY_FINISH` **must not** be declared. `UNORDERED` is valid here because count and sum do not depend on element order, assuming no overflow or external side effects.

If `IDENTITY_FINISH` is declared erroneously, the framework may skip `finisher` and return the intermediate container directly; the program can receive the wrong type and encounter a `ClassCastException`. Do not use the finisher solely for mandatory logging: with identity finish, it is allowed **not to be called**.

### 3.3. collectingAndThen and finisher

`Collectors.collectingAndThen(downstream, finisher)` wraps a collector and applies a final transformation. The resulting wrapped collector **must not be assumed to still have `IDENTITY_FINISH`**, even if the downstream collector does.

~~~java
Collector<String, ?, List<String>> readOnlyCollector =
        Collectors.collectingAndThen(
                Collectors.toList(),
                Collections::unmodifiableList);
~~~

This is an **illustrative snippet** using Java 8 APIs. The final wrapping creates an unmodifiable view over the returned result. With a custom collector, a step that finalizes results, freezes a structure, or converts to a DTO is a normal reason to keep a real finisher and **omit `IDENTITY_FINISH`**.

**Remember:** "`A` and `R` appear to have the same type name" is not enough to conclude identity finish. Check whether the finisher performs an essential transformation or constructs a new object/value. If it does, do not mark that characteristic.

## 4. UNORDERED: accepting removal of the encounter order constraint

### 4.1. What is encounter order?

Many Stream sources have an *encounter order*: `List.stream()` and `Stream.of(...)` normally emit elements in a deterministic order. For an ordered pipeline, a collector returning a List must have semantics consistent with this order.

The `UNORDERED` characteristic states that **the collector does not promise to preserve input encounter order**. It can be appropriate for:

- Set-typed results where the problem only cares about element presence/uniqueness.
- Commutative aggregations such as **counting, summing, or order-independent statistics**.
- Concurrent sets or concurrent maps storing results by key where input order has no meaning.

Conversely, a collector building a list `["a", "b", "c"]` in encounter order **should not be marked `UNORDERED`** if the caller expects that exact order.

### 4.2. UNORDERED does not mean automatic shuffling

- `UNORDERED` does not force the framework to scramble element order; a single run might still happen to yield the same order as the input.
- `UNORDERED` does not automatically activate `parallel()`.
- `stream.unordered()` is a pipeline operation declaring that the stream need not preserve encounter order; this is a **pipeline-side** decision, distinct from a **collector** characteristic.
- A `Set` does not guarantee iteration order merely because printed output looks stable on one run. If deterministic iteration order is a business requirement, pick an appropriate collection and **do not mark UNORDERED on a reduction that must preserve order**.

An intuitive example:

~~~java
// Order preservation required: do not declare UNORDERED.
List<String> names = Stream.of("B", "A", "C")
        .parallel()
        .collect(Collectors.toList());

// Only distinct names needed, no order preservation required:
Set<String> distinctNames = Stream.of("B", "A", "C")
        .parallel()
        .collect(Collectors.toSet());
~~~

This is **illustrative code**. `names` preserves `[B, A, C]` because the source has an encounter order; `distinctNames` is a Set with three elements, without promising any iteration order.

## 5. CONCURRENT: safe when accumulator writes to the same container concurrently

### 5.1. Exact meaning

`CONCURRENT` is a promise that **multiple threads may simultaneously invoke `accumulator(A, t)` on the same container `A`**. Therefore:

- Container `A` and every operation used by the accumulator must properly support concurrency.
- There must be no unsynchronized external mutable state (such as plain counter variables or a shared `ArrayList`).
- `combiner` must still be implemented properly: the framework may still choose to create separate containers and merge them.
- The collector must also satisfy identity/associativity, with valid parallel data merging.

**`parallelStream()` does not require a collector to carry `CONCURRENT`.** An ordinary collector (such as accumulating into an `ArrayList` per task) can still be used safely when the framework isolates separate containers per task and combines them afterward.

**`CONCURRENT` does not mean every parallel run always uses a single shared container.** It is a capability that the collector permits; the framework decides the runtime strategy.

### 5.2. Conditions under which the framework may perform concurrent reduction

According to current Java `java.util.stream` documentation, concurrent accumulation into **the same container** is only appropriate when all three hold:

1. The pipeline is running in **parallel**.
2. The collector has the **`CONCURRENT`** characteristic.
3. **Either** the stream is **unordered**, **or** the collector has the **`UNORDERED`** characteristic.

~~~text
Concurrent reduction may occur
    = parallel stream
      AND collector.CONCURRENT
      AND (stream unordered OR collector.UNORDERED)
~~~

| Case | Can a single container run accumulator concurrently? |
| --- | --- |
| Sequential stream + CONCURRENT/UNORDERED collector | No parallel execution to take advantage of |
| Parallel ordered stream + non-CONCURRENT collector | No; framework may partition containers and combine them |
| Parallel ordered stream + collector that is only CONCURRENT | Should not perform concurrent reduction when encounter order must be preserved |
| Parallel unordered stream + CONCURRENT collector | Possible; not guaranteed |
| Parallel ordered stream + CONCURRENT **and** UNORDERED collector | Possible; collector accepts not preserving encounter order |

These conditions explain why a concurrency-supporting collection alone is not enough: **ordering** also determines whether the framework can feed elements into the same container concurrently.

### 5.3. Example of a safe concurrent collector

`ConcurrentHashMap.newKeySet()` creates a Set that supports concurrent element insertion. The collector below stores distinct strings **without needing to preserve order**:

~~~java
Collector<String, Set<String>, Set<String>> concurrentSet =
        Collector.of(
                () -> ConcurrentHashMap.<String>newKeySet(),
                Set::add,
                (left, right) -> {
                    left.addAll(right);
                    return left;
                },
                Collector.Characteristics.CONCURRENT,
                Collector.Characteristics.UNORDERED);
~~~

This is an **illustrative snippet**; complete runnable code is in section 7. It uses the `Collector.of` overload **without an explicit finisher**, so it automatically adds `IDENTITY_FINISH`. We additionally declare `CONCURRENT` and `UNORDERED` because:

- The container is genuinely a concurrent Set, and `Set::add` supports multiple threads on that container.
- A Set fits the uniqueness requirement, where encounter order does not matter.
- The accumulated result is already the `Set<String>` to be returned, with no type conversion.

Like all `ConcurrentHashMap`-backed structures, this example **does not accept `null` elements**. The input precondition is non-null strings; do not copy this collector onto data that may contain null without handling it beforehand.

## 6. Runnable code: three collectors with different characteristic sets

Create file **CollectorCharacteristicsDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;
import java.util.concurrent.ConcurrentHashMap;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public class CollectorCharacteristicsDemo {
    public static void main(String[] args) {
        List<String> input = Arrays.asList("b", "a", "c", "a");

        // A = R = List<String>: contract preserves encounter order.
        Collector<String, List<String>, List<String>> orderedList =
                Collector.of(
                        ArrayList::new,
                        List::add,
                        (left, right) -> {
                            left.addAll(right);
                            return left;
                        });

        List<String> ordered = input.parallelStream().collect(orderedList);
        System.out.println("ordered = " + ordered);
        System.out.println("list identity = " + orderedList.characteristics()
                .contains(Collector.Characteristics.IDENTITY_FINISH));
        System.out.println("list unordered = " + orderedList.characteristics()
                .contains(Collector.Characteristics.UNORDERED));
        System.out.println("list concurrent = " + orderedList.characteristics()
                .contains(Collector.Characteristics.CONCURRENT));

        // A = long[2], R = String: needs finisher, and addition is order-independent.
        Collector<Integer, long[], String> report =
                Collector.of(
                        () -> new long[2],
                        (state, n) -> {
                            state[0]++;
                            state[1] += n;
                        },
                        (left, right) -> {
                            left[0] += right[0];
                            left[1] += right[1];
                            return left;
                        },
                        state -> "count=" + state[0] + ", sum=" + state[1],
                        Collector.Characteristics.UNORDERED);

        String stats = Arrays.asList(2, 3, 4, 5)
                .parallelStream().collect(report);
        System.out.println("stats = " + stats);
        System.out.println("report identity = " + report.characteristics()
                .contains(Collector.Characteristics.IDENTITY_FINISH));
        System.out.println("report unordered = " + report.characteristics()
                .contains(Collector.Characteristics.UNORDERED));
        System.out.println("report concurrent = " + report.characteristics()
                .contains(Collector.Characteristics.CONCURRENT));

        // Concurrent Set: concurrent insertion, order-independent.
        Collector<String, Set<String>, Set<String>> concurrentSet =
                Collector.of(
                        () -> ConcurrentHashMap.<String>newKeySet(),
                        Set::add,
                        (left, right) -> {
                            left.addAll(right);
                            return left;
                        },
                        Collector.Characteristics.CONCURRENT,
                        Collector.Characteristics.UNORDERED);

        Set<String> unique = input.parallelStream().collect(concurrentSet);
        // Use TreeSet only to print deterministic output, not implying order of unique.
        System.out.println("unique sorted = " + new TreeSet<>(unique));
        System.out.println("set identity = " + concurrentSet.characteristics()
                .contains(Collector.Characteristics.IDENTITY_FINISH));
        System.out.println("set unordered = " + concurrentSet.characteristics()
                .contains(Collector.Characteristics.UNORDERED));
        System.out.println("set concurrent = " + concurrentSet.characteristics()
                .contains(Collector.Characteristics.CONCURRENT));

        // Finisher turns List into an unmodifiable view:
        // the wrapped collector does not have IDENTITY_FINISH.
        Collector<String, ?, List<String>> readOnly =
                Collectors.collectingAndThen(
                        Collectors.toList(),
                        Collections::unmodifiableList);
        List<String> view = Arrays.asList("x", "y")
                .stream().collect(readOnly);
        System.out.println("view = " + view);
        System.out.println("view identity = " + readOnly.characteristics()
                .contains(Collector.Characteristics.IDENTITY_FINISH));
    }
}
~~~

Compile on JDK 17+ targeting Java 8 API/bytecode compatibility:

~~~bash
javac --release 8 CollectorCharacteristicsDemo.java
java CollectorCharacteristicsDemo
~~~

**Expected stdout (independent of parallel execution schedule):**

~~~text
ordered = [b, a, c, a]
list identity = true
list unordered = false
list concurrent = false
stats = count=4, sum=14
report identity = false
report unordered = true
report concurrent = false
unique sorted = [a, b, c]
set identity = true
set unordered = true
set concurrent = true
view = [x, y]
view identity = false
~~~

**Why is the result reliable?**

- The List collector **does not declare UNORDERED**, and its combiner joins `left` before `right`, so the result of an ordered stream preserves encounter order.
- The statistics collector counts and sums; the result does not depend on partitioning or reordering (for small values without overflow). Because it uses the overload with a finisher and does not pass IDENTITY_FINISH, `report identity` is `false`.
- The Set collector allows concurrent accumulation. `TreeSet` is created only **after collect finishes** to display results alphabetically; the order of `unique` itself is not guaranteed.
- The `Collector.of(supplier, accumulator, combiner, characteristics...)` overload automatically sets IDENTITY_FINISH in addition to the two flags passed in the concurrent Set example.
- `collectingAndThen` performs a final transformation, so `view identity` is `false`. The view is **structurally** unmodifiable, though it does not automatically make objects stored inside deeply immutable.

## 7. Distinguishing Collector characteristics from collection types

### 7.1. List, Set, and Map do not alone determine characteristics

The result type is only one factor. A custom collector can produce a List and still be `UNORDERED` **if the collector's own contract does not promise element order**. Conversely, building a Set such as `LinkedHashSet` to preserve meaningful business insertion order **should not** be marked `UNORDERED` if the result is required to reflect encounter order.

`CONCURRENT` refers to **the safety of the accumulator on a single container**, not just the class name. For example:

- `ArrayList` + `add` is unsafe when multiple threads mutate one container concurrently: **do not attach CONCURRENT**.
- `ConcurrentHashMap.newKeySet()` + `add` used properly: may attach `CONCURRENT`.
- `Map<K, List<V>>` where the Map supports concurrency **does not prove** that the value Lists also support concurrent modification.

### 7.2. Built-in collectors

| Collector/API | What to know about characteristics |
| --- | --- |
| `Collectors.toList()` | Contract preserves encounter order if source is ordered; do not assume concrete List class or mutability |
| `Collectors.toSet()` | **UNORDERED** collector; do not assume Set iteration order |
| `Collectors.toCollection(LinkedHashSet::new)` | Chooses a Set type preserving insertion order; no need to force UNORDERED |
| `Collectors.groupingBy(key)` | Not a concurrent collector; in parallel usually accumulates separate Maps and merges |
| `Collectors.groupingByConcurrent(key)` | Concurrent **and** unordered collector; returns `ConcurrentMap`, but **value Lists are not guaranteed thread-safe after return** |
| `Collectors.toConcurrentMap(...)` | Concurrent, unordered collector family when suited for key/value tasks; handle duplicate keys with a merge function when needed |

Do not rely on a specific Map class or return order if the Javadoc does not promise it. For custom collectors, **inspect via `collector.characteristics()`** and more importantly prove that the collector's own functions satisfy the declared characteristics.

### 7.3. ConcurrentMap does not mean every value is safe to mutate

Illustrative example with full imports assumed:

~~~java
Map<String, List<String>> byFirstChar = words.parallelStream()
        .collect(Collectors.groupingByConcurrent(
                s -> s.substring(0, 1)));
~~~

This is an **illustrative snippet**; `words` is a `Collection<String>` without null or empty strings. The API return value itself is a `ConcurrentMap`, yet the `List` values **have no thread-safety guarantee for multiple threads modifying them concurrently after collect**. Do not use a collector's `CONCURRENT` characteristic to infer deep thread safety of the entire object graph.

## 8. Common misdeclarations that cause bugs

### Mistake 1. Attaching CONCURRENT to ArrayList

~~~java
// DO NOT use: ArrayList.add is unsafe when the same List is mutated by multiple threads.
Collector<Integer, List<Integer>, List<Integer>> wrong =
        Collector.of(
                ArrayList::new,
                List::add,
                (a, b) -> {
                    a.addAll(b);
                    return a;
                },
                Collector.Characteristics.CONCURRENT,
                Collector.Characteristics.UNORDERED);
~~~

This is **code illustrating a wrong declaration; do not put it into production or benchmarks**. Because both flags are enabled, a parallel stream can invoke the accumulator on **the same ArrayList** from multiple threads, losing data or corrupting state. If order preservation is needed, use a regular non-concurrent List collector; if concurrency without order is needed, use a genuinely concurrent container.

### Mistake 2. Attaching IDENTITY_FINISH to a type-converting collector

~~~java
// DO NOT declare like this: A = StringBuilder, R = String.
Collector<String, StringBuilder, String> wrong =
        Collector.of(
                StringBuilder::new,
                StringBuilder::append,
                (a, b) -> a.append(b),
                StringBuilder::toString,
                Collector.Characteristics.IDENTITY_FINISH);
~~~

This snippet **illustrates a contract violation**; do not run it. If the framework skips the finisher, the result remains a `StringBuilder` while the caller expects a `String`. Even though `StringBuilder` and `String` both represent character sequences, they are **not** type-equivalent.

### Mistake 3. Attaching UNORDERED when order is required

When processing log lines or building an ordered list, every merge must respect encounter order. Do not declare `UNORDERED` for a reduction where order carries business meaning; doing so permits the framework to change processing order.

### Mistake 4. Combiner drops data or lacks associativity

~~~java
// Wrong: drops all elements of the right container.
(left, right) -> left
~~~

This is an **illustrative lambda expression**, not a complete Java program. Sequentially it might happen not to call the combiner, whereas in parallel many elements can be lost. A collector must satisfy identity and associativity even when the framework splits the source into many partitions.

### Mistake 5. Confusing "collector is CONCURRENT" with "input source is thread-safe"

Sharing and modifying an input `ArrayList` while the source is being traversed by a Stream can still violate non-interference, even if the collector uses a concurrent Set. Ensure the source data is used consistently while the pipeline runs; output characteristics **do not protect the source**.

### Mistake 6. Creating shared mutable state outside supplier

~~~java
// Conceptually wrong: the same List is reused across multiple supplier() calls.
List<String> shared = new ArrayList<>();
Collector<String, List<String>, List<String>> wrong =
        Collector.of(
                () -> shared,
                List::add,
                (a, b) -> {
                    a.addAll(b);
                    return a;
                });
~~~

This is **unsafe illustrative code**. `supplier()` must provide a new, independent container on each call. Returning the same global variable can break the collector even without marking `CONCURRENT`.

### Mistake 7. Relying on how many times supplier/combiner/finisher are called

Implementations may choose different partitioning plans or optimizations. Do not rely on callback counts, invocation timing, execution threads, or side effects like logging to define result semantics. Characteristics help the framework optimize; **they do not define a fixed execution schedule**.

### Mistake 8. Turning on parallel just because CONCURRENT is set

`parallel()` incurs splitting, combining, scheduling, and contention overhead; it is not guaranteed to be faster than sequential execution. Measure with realistic data and workloads, and avoid accumulators that take global locks unnecessarily. Above all, result correctness must be proven before optimizing performance.

## 9. Verifying a custom Collector

When designing a new collector, check step by step:

1. **Types:** What are `T`/`A`/`R`? If final type conversion is needed, do not use `IDENTITY_FINISH`.
2. **Supplier:** creates an independent empty container each time; avoid accidentally sharing mutable state.
3. **Accumulator:** adds one element to its container properly. With `CONCURRENT`, prove the operation is safe when multiple threads mutate **the very same container**.
4. **Combiner:** merges all data without dropping a branch; merging with an empty container remains equivalent to the original result.
5. **Associativity:** changing how input is split/merged does not alter result semantics. For ordered collectors, merge partitions in the proper order.
6. **UNORDERED:** enable only if dropping encounter order does not violate requirements.
7. **IDENTITY_FINISH:** enable only when the finisher can be omitted and casting `A` to `R` is safe.
8. **CONCURRENT:** enable only if the container/accumulator and all related state are genuinely safe under concurrent access.
9. **Sources:** test sequential/parallel, ordered/unordered, empty source, duplicates, large inputs, and boundary values.
10. **Memory discipline:** collecting an unbounded source may never terminate or may consume excessive RAM; if only a short answer is needed, consider an appropriate short-circuiting terminal operation.

### Decision table examples

| Problem | IDENTITY_FINISH | UNORDERED | CONCURRENT |
| --- | --- | --- | --- |
| Ordered list preserving encounter order, returning accumulated List | Can be **yes** | **No** | Usually **no** with ArrayList |
| Count/sum statistics, array container converted to String | **No** | **Can be yes** | **No** if array does not support concurrent updates |
| Concurrent Set, caring only about distinct elements | **Yes** if returning original container | **Yes** | **Yes** when `add` is genuinely thread-safe |
| Result via finisher creating another view/DTO | **No** | Depends on semantics | Depends on accumulator/container |

Characteristics are **logical promises**, not a default combination of flags. In many problems, a custom collector is unnecessary: use `Collectors.toList()`, `toSet()`, `counting()`, `groupingBy()`, or `groupingByConcurrent()` when their contracts already fit.

## 10. Self-check

**Question 1.** Why does `Collector.of(ArrayList::new, List::add, combiner)` have `IDENTITY_FINISH`?

**Answer:** Because the three-component overload uses the accumulation container itself as the final result, requiring no type-converting finisher. This characteristic is added automatically by the factory.

**Question 2.** If `A = long[]` and `R = String`, may `IDENTITY_FINISH` be declared?

**Answer:** No. The finisher must convert the array into a String; skipping it would fail to return the right result type.

**Question 3.** Does `UNORDERED` force the Stream to run in parallel or scramble order?

**Answer:** No. It only states that the result does not promise to preserve encounter order; a particular run may still happen to keep the order.

**Question 4.** An ordered stream runs in parallel, and the collector has `CONCURRENT` but not `UNORDERED`: is it guaranteed that multiple threads write to the same container concurrently?

**Answer:** No. When encounter order must be preserved, the framework should not perform concurrent reduction on an ordered source. It can still run in parallel using multiple containers and the combiner.

**Question 5.** Why is `ConcurrentHashMap.newKeySet()` better suited for a concurrent Set collector than `ArrayList`?

**Answer:** Because insertion on a concurrent key set supports concurrent writes to the same container; `ArrayList.add` has no such guarantee.

**Question 6.** If a collector has all three characteristics, is the returned Map/List always safe for multiple threads to mutate afterward?

**Answer:** No. The flags describe reduction/finisher/ordering; they do not automatically prove that nested values or all downstream uses of the result are thread-safe.

**Question 7.** In a custom collector, why must a combiner never return `left` while ignoring `right`?

**Answer:** Because parallel execution needs to merge all sub-containers; ignoring `right` loses data and violates the associativity/identity constraints of reduction.

## 11. Summary

- **`IDENTITY_FINISH`**: the accumulation container itself is the result; the finisher may be skipped; do not use if `A` must be transformed into a different `R`.
- **`UNORDERED`**: the collector does not promise encounter order; does not mean output is guaranteed to be reordered and does not enable parallel execution by itself.
- **`CONCURRENT`**: the accumulator is genuinely safe when multiple threads write to the same container; cannot be inferred from collection names alone or toggled just for speed.
- **Concurrent reduction** requires a parallel stream, a `CONCURRENT` collector, and at least one of: an unordered stream or an `UNORDERED` collector.
- **Normal collectors still run validly in parallel** via independent containers and a proper combiner; `CONCURRENT` is an option expressing a different capability.
- **Identity and associativity of the combiner** must always hold. Characteristics are a contract enabling framework optimization; misdeclaring them makes results unsafe.
- These three characteristics have existed since **Java 8** and continue to apply in current JDKs.

### Official documentation

- [Oracle Java SE 8 — Collector.Characteristics](https://docs.oracle.com/javase/8/docs/api/java/util/stream/Collector.Characteristics.html)
- [Oracle Java SE 26 — Collector.Characteristics](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collector.Characteristics.html)
- [Oracle Java SE 26 — Collector (supplier, accumulator, combiner, finisher, constraints)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collector.html)
- [Oracle Java SE 26 — java.util.stream (Reduction, concurrency, and ordering)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html)
- [Oracle Java SE 26 — Collectors](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html)
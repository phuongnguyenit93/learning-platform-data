# Collecting Sequential and Parallel Streams with List and Set Collectors (Java 10+)

## 1. Goal: Same Data, Two Execution Modes, Understanding the Result Contract

A Java Stream can execute a pipeline **sequentially** or **in parallel**. One of the most common terminal operations is `collect(Collector)`: gathering elements after `filter`, `map`, `distinct`, and other transformations into a `List` or `Set`.

```java
var input = java.util.List.of("An", "Binh", "An", "Chi");

// Sequential stream
var sequential = input.stream()
        .collect(java.util.stream.Collectors.toUnmodifiableList());

// Parallel stream
var parallel = input.parallelStream()
        .collect(java.util.stream.Collectors.toUnmodifiableList());

System.out.println(sequential);               // [An, Binh, An, Chi]
System.out.println(parallel);                 // [An, Binh, An, Chi]
System.out.println(sequential.equals(parallel)); // true
```

With a `List` source having **encounter order**, `Collectors.toUnmodifiableList()` preserves that order even when the pipeline executes in parallel. Parallelism **does not mean the list collector result gets scrambled**.

However, when collecting into a `Set`:

```java
var unique = input.parallelStream()
        .collect(java.util.stream.Collectors.toUnmodifiableSet());

System.out.println(unique.size());        // 3
System.out.println(unique.contains("An")); // true
// Do not assert that unique.toString() always prints [An, Binh, Chi].
```

A `Set` holds only distinct elements and **makes no iteration order guarantee** for this collector.

This lesson focuses on List and Set collectors, especially `Collectors.toList()`, `Collectors.toSet()`, `Collectors.toUnmodifiableList()`, `Collectors.toUnmodifiableSet()`, and `Collectors.toCollection(...)`. Both `toUnmodifiableList` and `toUnmodifiableSet` were introduced in Java 10 and remain current in modern Java. Runnable examples target Java 17 or later.

**After this lesson, you can:**

- Distinguish `stream()` and `parallelStream()`, along with `sequential()`/`parallel()`.
- Predict the **contents, order, and mutability** of results when using List/Set collectors in both modes.
- Explain the **supplier – accumulator – combiner – finisher** mechanism during parallel collection.
- Avoid pitfalls involving shared mutable state, side effects, `forEach`, and `Collectors.toList()`.
- Understand `null`, duplicates, `equals/hashCode`, and unmodifiable set representatives.
- Know when `LinkedHashSet`, `TreeSet`, `ArrayList`, or another collector is a better fit.
- Verify correctness and performance without relying on unguaranteed thread scheduling.

## 2. How Do Sequential and Parallel Streams Differ?

A pipeline consists of a **data source**, intermediate operations, and a **terminal operation**:

```java
var result = numbers.stream()       // source + sequential mode
        .filter(n -> n % 2 == 0)     // intermediate
        .map(n -> n * n)            // intermediate
        .collect(Collectors.toList()); // terminal: collect
```

This snippet assumes `numbers` is a `List<Integer>` and `Collectors` is imported. `stream()` creates a sequential stream; replacing it with `parallelStream()` allows the Stream Framework to process elements across multiple threads.

```java
var sequential = numbers.stream()
        .map(n -> n * n)
        .collect(Collectors.toList());

var parallel = numbers.parallelStream()
        .map(n -> n * n)
        .collect(Collectors.toList());
```

Both variables have the same static type `List<Integer>`. When the source has a deterministic traversal order (such as `ArrayList` or `List.of`) and the transformation does not interfere with state, both lists have the **same encounter order** and corresponding elements.

**Do not assume** `parallelStream()` always spawns exactly N threads, runs each element on a different thread, or is guaranteed to be faster. Scheduling is an implementation detail.

### Switching Modes with `parallel()` and `sequential()`

```java
var seq = numbers.stream().sequential();
var par = numbers.stream().parallel();
```

`BaseStream.isParallel()` reports the stream's parallel mode at the point of call:

```java
System.out.println(numbers.stream().isParallel());         // false
System.out.println(numbers.parallelStream().isParallel()); // true
```

This describes the **pipeline mode**, without guaranteeing actual thread counts or higher performance. Streams are typically lazy; intermediate operations do not execute until a terminal operation runs.

## 3. Encounter Order Differs from Thread Execution Order

**Encounter order** is the logical order in which elements are received from the source by the stream, if the source is ordered.

- `List` or arrays have index-based encounter order.
- `LinkedHashSet` typically iterates in insertion order; a stream from it carries that encounter order.
- `HashSet` has no encounter order guaranteed by contract.
- `sorted(...)` can establish a logical order; `unordered()` permits dropping the ordering constraint.
- Some terminal operations such as `forEach(...)` are allowed to process elements in any order, especially in parallel mode.

**Boundary to understand:**

```java
var data = java.util.List.of(1, 2, 3, 4, 5);

var result = data.parallelStream()
        .map(x -> x * 10)
        .collect(java.util.stream.Collectors.toUnmodifiableList());

System.out.println(result); // [10, 20, 30, 40, 50]
```

There is no guarantee that `map` runs in order 1→2→3→4→5 across threads. Even so, the list collector preserves encounter order in the result.

By contrast:

```java
data.parallelStream().forEach(System.out::println);
```

This printing can produce varying orders. It is not collecting into a list. If output must follow encounter order, `forEachOrdered` respects order for ordered streams, yet you should still use `collect` when you need **a result collection**; `forEachOrdered` does not produce a collection.

### If the Source Is Inherently Unordered

```java
var setSource = new java.util.HashSet<Integer>();
setSource.add(3);
setSource.add(1);
setSource.add(2);

var list = setSource.parallelStream()
        .collect(java.util.stream.Collectors.toUnmodifiableList());
```

The output has three values, yet **do not assume `[1,2,3]`**, because `HashSet` guarantees no encounter order. Switching from `parallelStream()` back to `stream()` **does not** turn an unordered source into an ordered one.

If the application needs a specific order, sort explicitly:

```java
var ordered = setSource.parallelStream()
        .sorted()
        .collect(java.util.stream.Collectors.toUnmodifiableList());
System.out.println(ordered); // [1, 2, 3]
```

## 4. How Does `collect(Collector)` Work in Parallel?

A `Collector<T,A,R>` describes how to gather elements of type `T` into a result of type `R`, typically via an intermediate accumulation container of type `A`. Its basic components:

1. **supplier:** creates a new accumulation container.
2. **accumulator:** folds one element into an intermediate container.
3. **combiner:** merges two intermediate containers after the pipeline may have been split into parts.
4. **finisher:** converts the intermediate state into the final result; for collectors with `IDENTITY_FINISH`, the accumulated container can be used directly.
5. **characteristics:** attributes such as `CONCURRENT`, `UNORDERED`, and `IDENTITY_FINISH` guide how the framework is permitted to implement the reduction.

Conceptual diagram for `parallelStream().collect(...)`:

```text
Source with encounter order: [A, B, C, D]
                   |
              split work
              /           \
           [A, B]        [C, D]
             |              |
      container X      container Y
      accumulator      accumulator
             \              /
                combiner
                   |
                finisher
                   |
                 result
```

This is purely an **explanatory model**; Java does not promise exactly two partitions or a fixed combining tree.

**Key point:** a non-`CONCURRENT` collector such as `Collectors.toList()` can still be used safely in a parallel stream. The framework typically creates and populates **separate containers** and merges them; the application does not have to pass a single unsynchronized `ArrayList` to all threads.

### Why Must a Collector Obey Associativity?

A parallelizable reduction must yield a correct result regardless of how the framework splits and merges segments. `combiner` must compose cleanly with `accumulator` to preserve associativity and identity constraints per `Collector`.

For example, merging lists with `addAll` does not mean threads may freely write into **the same** external `ArrayList`. Use collectors with valid contracts; writing a custom collector requires a solid grasp of supplier/accumulator/combiner/characteristics.

Never write a stateful reduction depending on thread execution order and expect `parallel()` to match a sequential `for` loop.

## 5. Collecting into a `List`: Order Is Preserved When the Source Is Ordered

### 5.1. `Collectors.toList()`

```java
var names = java.util.List.of("An", "Binh", "Chi");

var sequential = names.stream()
        .collect(java.util.stream.Collectors.toList());

var parallel = names.parallelStream()
        .collect(java.util.stream.Collectors.toList());

System.out.println(sequential);             // [An, Binh, Chi]
System.out.println(parallel);               // [An, Binh, Chi]
System.out.println(sequential.equals(parallel)); // true
```

`Collectors.toList()` collects elements in **encounter order**. However, the Javadoc **does not guarantee** implementation type, mutability, serializability, or thread-safety of the resulting list. Do not write code depending on it always being an `ArrayList` or always being modifiable just because your current JDK returns one.

### 5.2. `Collectors.toUnmodifiableList()` (Java 10+)

```java
var names = java.util.List.of("An", "Binh", "Chi");
var result = names.parallelStream()
        .collect(java.util.stream.Collectors.toUnmodifiableList());

System.out.println(result); // [An, Binh, Chi]
// result.add("Du");        // Throws UnsupportedOperationException if executed
```

Properties:

- Preserves **encounter order** if the stream is ordered.
- Result **cannot be modified** via List API mutators.
- **Rejects `null`**, throwing `NullPointerException` if an element fed to the collector is `null`.
- Mutable referenced elements can still change state via aliases; this is **not a deep copy**.
- None of these properties change merely because the stream is parallel.

### 5.3. `Stream.toList()` (Java 16+) Is Not the Same as `Collectors.toList()`

```java
var result = java.util.List.of("An", "Binh")
        .parallelStream()
        .toList();
```

`Stream.toList()` preserves encounter order (if present) and returns an **unmodifiable** list. This API has existed since **Java 16**, not as an original Java 10 feature. Key differences to remember:

- `Collectors.toList()` **makes no guarantee** on mutability.
- `Stream.toList()` **guarantees** an unmodifiable result and **permits `null`** if the stream emits `null`.
- `Collectors.toUnmodifiableList()` **guarantees** an unmodifiable result yet **does not accept `null`**.

Do not swap between these APIs solely due to similar names without checking `null` and mutability contracts.

### 5.4. Need to Guarantee a Mutable `ArrayList`?

```java
var editable = names.parallelStream()
        .collect(java.util.stream.Collectors.toCollection(
                java.util.ArrayList::new));

editable.add("Du");
```

`Collectors.toCollection(ArrayList::new)` guarantees creating the collection via the supplied factory; `ArrayList` is mutable. With an ordered `List` source, this collector accumulates in encounter order, even during parallel execution.

If elements simply need to be edited afterward, do not rely on the undocumented mutability of `Collectors.toList()`.

## 6. Collecting into a `Set`: Unique by `equals`, No Order Guarantee

### 6.1. `Collectors.toSet()`

```java
var words = java.util.List.of("An", "Binh", "An", "Chi");
var sequential = words.stream()
        .collect(java.util.stream.Collectors.toSet());
var parallel = words.parallelStream()
        .collect(java.util.stream.Collectors.toSet());

System.out.println(sequential.equals(parallel)); // true
System.out.println(parallel.size());             // 3
```

`Collectors.toSet()` is an **UNORDERED collector**; there are no guarantees on implementation, mutability, serializability, or thread-safety of the returned `Set`. Do not assume it is a `HashSet` supporting `add` or that it always iterates in source appearance order.

When input has duplicate values under `equals`, the resulting set represents distinct values. Element `equals/hashCode` rules must be consistent so lookup and deduplication work properly.

### 6.2. `Collectors.toUnmodifiableSet()` (Java 10+)

```java
var unique = java.util.List.of("An", "Binh", "An", "Chi")
        .parallelStream()
        .collect(java.util.stream.Collectors.toUnmodifiableSet());

System.out.println(unique.size());          // 3
System.out.println(unique.contains("An")); // true
// unique.add("Du");                       // Throws UnsupportedOperationException
```

This collector:

- Returns an unmodifiable `Set`.
- **Does not accept `null`.**
- Is an **UNORDERED collector**; guarantees no iteration order.
- When multiple elements are **equal** yet distinct objects, an **arbitrary** representative is retained; **no guarantee for first or last element**.

Parallel execution can alter how partial results are combined; it is even more unwise to use `toUnmodifiableSet()` to pick “the first record by ID”. If representative selection matters to business logic, resolve that policy before constructing the set.

### 6.3. Need to Keep Appearance Order and Deduplicate? `LinkedHashSet`

```java
var words = java.util.List.of("B", "A", "B", "C");

var inEncounterOrder = words.parallelStream()
        .collect(java.util.stream.Collectors.toCollection(
                java.util.LinkedHashSet::new));

System.out.println(inEncounterOrder); // [B, A, C]
```

`LinkedHashSet` preserves insertion order. `toCollection` accumulates in encounter order because the source is an ordered `List`. **This result is mutable.** If you need the returned reference to disallow modifications while preserving encounter order, create a private `LinkedHashSet` copy and wrap it with `Collections.unmodifiableSet(...)` without leaking the backing set.

Note: if the source is unordered, `LinkedHashSet` cannot magically recover a “true appearance order” that the source never guaranteed.

### 6.4. Need a Set Sorted by Comparator? `TreeSet`

```java
var sorted = java.util.List.of("B", "A", "B", "C")
        .parallelStream()
        .collect(java.util.stream.Collectors.toCollection(
                java.util.TreeSet::new));

System.out.println(sorted); // [A, B, C]
```

`TreeSet` orders elements by natural ordering or a comparator; **the comparator's equivalence relation** decides which elements are considered duplicates in the sorted set. If the comparator is inconsistent with `equals`, `TreeSet` can yield a different element count than `HashSet`/`toUnmodifiableSet`. Choose a comparator reflecting actual business semantics.

## 7. Collector Comparison Table for Sequential vs. Parallel

| Terminal / Collector | Result Characteristics | Encounter order of `List` source | Guaranteed modifiable? | `null` |
| --- | --- | --- | --- | --- |
| `collect(Collectors.toList())` | `List`; implementation/mutability not guaranteed | **Preserved** in both sequential/parallel | **Not guaranteed** | No explicit `null` ban in collector |
| `collect(Collectors.toUnmodifiableList())` | Unmodifiable `List` | **Preserved** in both | No | **Rejected** |
| `stream.toList()` | Unmodifiable `List`, Java 16+ | **Preserved** in both | No | **Allowed** |
| `collect(Collectors.toCollection(ArrayList::new))` | `ArrayList` | **Preserved** in both | Yes | `ArrayList` can hold `null` |
| `collect(Collectors.toSet())` | `Set`, UNORDERED | Set order **not guaranteed** | **Not guaranteed** | No explicit `null` ban in collector |
| `collect(Collectors.toUnmodifiableSet())` | Unmodifiable `Set`, UNORDERED | Set order **not guaranteed** | No | **Rejected** |
| `collect(Collectors.toCollection(LinkedHashSet::new))` | `LinkedHashSet` | **Preserves encounter order** when source ordered | Yes | `LinkedHashSet` can hold `null` |
| `collect(Collectors.toCollection(TreeSet::new))` | `TreeSet` | Sorted by natural order/comparator, independent of encounter order | Yes | Depends on comparator and type; e.g., natural-order `String` rejects `null` |

Use `Stream.toList()` and `Collectors.toUnmodifiableList()` according to their **specific contracts**; do not treat them as exact aliases because they differ on `null`. Across all rows, “preserves encounter order” applies only when **the stream source has an encounter order**.

## 8. Handling `null` and Duplicates in Both Modes

### 8.1. `null` Behavior Is Independent of Sequential vs. Parallel

```java
var input = java.util.Arrays.asList("A", null, "B");

var allowNull = input.parallelStream().toList();
System.out.println(allowNull.size());      // 3
System.out.println(allowNull.get(1) == null); // true
```

However:

```java
// Throws NullPointerException:
// input.parallelStream().collect(Collectors.toUnmodifiableList());
// input.parallelStream().collect(Collectors.toUnmodifiableSet());
```

Both `toUnmodifiableList` and `toUnmodifiableSet` reject `null` **in both sequential and parallel modes**. In parallel mode, the exception may occur on another worker task and propagate to the terminal operation; do not rely on the message, order, or exact detection point.

If business rules require removing `null`, filter **before** collecting:

```java
var nonNull = input.parallelStream()
        .filter(java.util.Objects::nonNull)
        .collect(java.util.stream.Collectors.toUnmodifiableList());

System.out.println(nonNull); // [A, B]
```

Filtering is an application policy, not something the collector performs on its own.

### 8.2. Duplicate Elements: List Preserves, Set Merges

```java
var input = java.util.List.of("A", "B", "A");

var asList = input.parallelStream()
        .collect(java.util.stream.Collectors.toUnmodifiableList());

var asSet = input.parallelStream()
        .collect(java.util.stream.Collectors.toUnmodifiableSet());

System.out.println(asList.size()); // 3
System.out.println(asSet.size());  // 2
```

Running in parallel **does not** cause `List` to deduplicate, nor does it cause `Set` to allow duplicates. Both collectors obey **their respective data contracts**.

### 8.3. Distinct Objects Equal by `equals`

```java
record Key(String id) {}

var one = new Key("K-1");
var two = new Key("K-1");

var items = java.util.List.of(one, two);
System.out.println(items.parallelStream()
        .collect(java.util.stream.Collectors.toUnmodifiableList()).size()); // 2
System.out.println(items.parallelStream()
        .collect(java.util.stream.Collectors.toUnmodifiableSet()).size()); // 1
```

A `record` generates `equals/hashCode` from its components (here `id` is a `String`), supported on Java 17+. If custom business comparison is needed, define appropriate `equals/hashCode`; the collector does not guess a business key.

## 9. Is Parallel Collection into `ArrayList` Safe?

**Yes, when using standard collectors properly.** Example:

```java
var result = java.util.stream.IntStream.range(0, 1_000)
        .parallel()
        .boxed()
        .collect(java.util.stream.Collectors.toCollection(
                java.util.ArrayList::new));

System.out.println(result.size()); // 1000
```

`ArrayList` is not a concurrent collection, yet `Stream.collect(Collector)` can use multiple isolated intermediate containers and combine them. There is **no need** to wrap in `synchronizedList` just because you call `parallelStream().collect(toCollection(ArrayList::new))`.

Completely different is sharing an external `ArrayList` outside the pipeline:

```java
// Anti-pattern — DO NOT use:
var shared = new java.util.ArrayList<Integer>();
java.util.stream.IntStream.range(0, 1_000)
        .parallel()
        .forEach(shared::add);
```

Here multiple threads can concurrently call `add` on **the same unsynchronized `shared` object**; this is a data race that can lose elements, corrupt state, or throw errors. Never use a single test run showing “still 1000 elements” as proof of safety.

The right way:

```java
var collected = java.util.stream.IntStream.range(0, 1_000)
        .parallel()
        .boxed()
        .collect(java.util.stream.Collectors.toList());
```

Or, when a mutable `ArrayList` must be guaranteed:

```java
var collected = java.util.stream.IntStream.range(0, 1_000)
        .parallel()
        .boxed()
        .collect(java.util.stream.Collectors.toCollection(
                java.util.ArrayList::new));
```

**Do not confuse** safe collection by standard collectors with thread safety of the **returned list after `collect`**. If multiple threads continue mutating the resulting list afterward, you still need appropriate synchronization.

## 10. Intermediate Functions Should Be Stateless and Non-Interfering

The framework may split work and execute across different threads or times. Functions in `filter`, `map`, and intermediate operations should be:

- **Stateless:** not depending on external mutable state changing during execution.
- **Non-interfering:** not modifying the stream source while the pipeline runs (unless the source API is specifically designed for concurrent modification).
- **Focused:** only returning/testing data, not using side effects as output instead of `collect`.

Good example:

```java
var upper = words.parallelStream()
        .map(s -> s.toUpperCase(java.util.Locale.ROOT))
        .collect(java.util.stream.Collectors.toUnmodifiableList());
```

If `words` is a `List<String>` and is not modified during execution, this per-element transformation is easy to reason about and preserves encounter order.

Conceptually wrong example:

```java
// Do not do this:
var external = new java.util.ArrayList<String>();
words.parallelStream()
        .map(s -> {
            external.add(s); // side effect on shared mutable state
            return s.toUpperCase(java.util.Locale.ROOT);
        })
        .collect(java.util.stream.Collectors.toList());
```

When you want both original and transformed outputs, collect each separately or run clear pipelines; never rely on side effects outside the collector.

### `peek` and Logging

`peek(...)` can help with diagnostics, yet core functionality must not rely on its side-effect order. In a parallel pipeline, logs from different threads can interleave; optimizations and lazy evaluation also mean assuming “`peek` is guaranteed to run once per element” is not a safe contract to rely on.

## 11. `Collector.Characteristics` and What Is a Concurrent Reduction?

Some collectors allow the framework to accumulate concurrently into a single shared result container when safe. This does not happen for every collector.

Three common characteristics:

- **`CONCURRENT`:** the accumulator may be called concurrently on the same result container.
- **`UNORDERED`:** the collector does not promise to preserve encounter order.
- **`IDENTITY_FINISH`:** the intermediate result can be used directly as the final result under API constraints.

Under the Stream contract, a **concurrent reduction** is eligible only when:

1. The stream runs in parallel.
2. The collector has `CONCURRENT`.
3. The stream is unordered **or** the collector has `UNORDERED`.

`Collectors.toList()` and `Collectors.toUnmodifiableList()` are **not** concurrent collectors simply because they work with `parallelStream`. They can still execute in parallel via partial containers and a combiner.

`Collectors.toSet()` has `UNORDERED`, yet **`UNORDERED` does not mean `CONCURRENT`**. Never try to speed up code by having multiple threads push into a shared `HashSet`.

For other problems beyond lists and sets, Java provides collectors such as `groupingByConcurrent`. They carry trade-offs in ordering and concurrency; do not swap collectors just to see “Concurrent” in the name without examining data-ordering requirements.

## 12. Preserve Order When Needed, Drop Order When Justified

### Need Original List Order

```java
var ids = java.util.List.of(5, 1, 3);
var output = ids.parallelStream()
        .map(id -> "id=" + id)
        .collect(java.util.stream.Collectors.toUnmodifiableList());

System.out.println(output); // [id=5, id=1, id=3]
```

Fits when users need results in input positional/order/priority sequence.

### Do Not Need Order, Only a Set of Unique Values

```java
var unique = ids.parallelStream()
        .collect(java.util.stream.Collectors.toUnmodifiableSet());

System.out.println(unique.equals(java.util.Set.of(1, 3, 5))); // true
```

No need to print `unique` and compare order; `Set.equals` compares elements per the set contract.

### Want to Drop Ordering Constraint to Aid Optimization

```java
var unique = ids.parallelStream()
        .unordered()
        .collect(java.util.stream.Collectors.toUnmodifiableSet());
```

`unordered()` indicates the application **does not require encounter order** for the remainder of the pipeline. This *may* allow some parallel operations to relax constraints, yet **does not guarantee a speedup** and does not give `toUnmodifiableSet` a deterministic iteration order.

If you need a sorted `List`, use `sorted(...)` before collecting or sort explicitly afterward. Never use `unordered()` if any downstream step genuinely depends on encounter order.

## 13. Is Parallel Guaranteed to Be Faster?

**No.** `parallelStream()` involves trade-offs:

- Splitting work, scheduling tasks, allocating partial containers, and merging results carry overhead.
- Small datasets or very cheap per-element operations can run **slower** than sequential execution.
- Ordered collectors (especially List) incur extra constraints to preserve encounter order.
- Work involving I/O, shared locks, or scarce resources may not benefit; side effects introduce correctness risks.
- Speed depends on input size, source Spliterator, computation cost, core count, and system load.
- On application servers, multiple parallel pipelines can contend for CPU/threads with other workloads.

Java does not guarantee that `parallelStream()` will saturate all cores or beat sequential execution. **Prioritize correctness**, then benchmark realistic workloads with a warmed-up JVM, representative inputs, and proper variance control (e.g., JMH for microbenchmarks). Never draw conclusions from a single `System.nanoTime()` measurement on a tiny example.

**Pragmatic rule:** start sequential for readable code; enable parallel when data/computation cost is large enough, operations are independent, the collector fits, and measurements prove a benefit.

## 14. Standalone Java 17+ Program with Deterministic Output

Create the file **`SequentialParallelCollectorsDemo.java`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class SequentialParallelCollectorsDemo {
    public static void main(String[] args) {
        var words = List.of("An", "Binh", "An", "Chi", "Binh");

        var sequentialList = words.stream()
                .collect(Collectors.toUnmodifiableList());
        var parallelList = words.parallelStream()
                .collect(Collectors.toUnmodifiableList());

        System.out.println("sequentialList=" + sequentialList);
        System.out.println("parallelList=" + parallelList);
        System.out.println("listsEqual=" + sequentialList.equals(parallelList));

        var sequentialSet = words.stream()
                .collect(Collectors.toUnmodifiableSet());
        var parallelSet = words.parallelStream()
                .collect(Collectors.toUnmodifiableSet());

        System.out.println("setsEqual=" + sequentialSet.equals(parallelSet));
        System.out.println("setSize=" + parallelSet.size());
        System.out.println("sortedSet=" + new TreeSet<>(parallelSet));

        var orderedSet = words.parallelStream()
                .collect(Collectors.toCollection(LinkedHashSet::new));
        System.out.println("orderedSet=" + orderedSet);

        var editable = words.parallelStream()
                .collect(Collectors.toCollection(ArrayList::new));
        editable.add("Du");
        System.out.println("editableLast=" + editable.get(editable.size() - 1));
        System.out.println("editableSize=" + editable.size());

        var numbers = IntStream.range(0, 100).boxed().toList();
        var sequentialSquares = numbers.stream()
                .map(n -> n * n)
                .collect(Collectors.toList());
        var parallelSquares = numbers.parallelStream()
                .map(n -> n * n)
                .collect(Collectors.toList());

        System.out.println("squaresEqual="
                + sequentialSquares.equals(parallelSquares));
        System.out.println("squareCount=" + parallelSquares.size());
        System.out.println("squareEndpoints=" + parallelSquares.get(0)
                + "," + parallelSquares.get(99));

        var even = IntStream.range(0, 10)
                .parallel()
                .filter(n -> n % 2 == 0)
                .boxed()
                .collect(Collectors.toUnmodifiableList());
        System.out.println("even=" + even);

        var withNull = Arrays.asList("A", null, "B");
        var tolerantList = withNull.parallelStream().toList();
        System.out.println("streamToListNull="
                + (tolerantList.get(1) == null));

        try {
            withNull.parallelStream()
                    .collect(Collectors.toUnmodifiableList());
        } catch (NullPointerException expected) {
            System.out.println("rejectListNull=true");
        }

        try {
            withNull.parallelStream()
                    .collect(Collectors.toUnmodifiableSet());
        } catch (NullPointerException expected) {
            System.out.println("rejectSetNull=true");
        }

        var filtered = withNull.parallelStream()
                .filter(Objects::nonNull)
                .collect(Collectors.toUnmodifiableList());
        System.out.println("filtered=" + filtered);

        try {
            parallelList.add("Extra");
        } catch (UnsupportedOperationException expected) {
            System.out.println("unmodifiableList=true");
        }

        var unique = words.parallelStream()
                .unordered()
                .collect(Collectors.toUnmodifiableSet());
        System.out.println("unorderedEqual=" + unique.equals(
                Set.of("An", "Binh", "Chi")));

        System.out.println("parallelFlag="
                + words.parallelStream().isParallel());
    }
}
```

Compile and run with JDK 17+:

```bash
javac --release 17 -encoding UTF-8 SequentialParallelCollectorsDemo.java
java SequentialParallelCollectorsDemo
```

**Deterministic stdout guaranteed by the API contract (independent of Set order):**

```text
sequentialList=[An, Binh, An, Chi, Binh]
parallelList=[An, Binh, An, Chi, Binh]
listsEqual=true
setsEqual=true
setSize=3
sortedSet=[An, Binh, Chi]
orderedSet=[An, Binh, Chi]
editableLast=Du
editableSize=6
squaresEqual=true
squareCount=100
squareEndpoints=0,9801
even=[0, 2, 4, 6, 8]
streamToListNull=true
rejectListNull=true
rejectSetNull=true
filtered=[A, B]
unmodifiableList=true
unorderedEqual=true
parallelFlag=true
```

### Breakdown by Group

1. `sequentialList` and `parallelList` preserve the encounter order of `words`. Duplicates are **not** removed from the List.
2. `toUnmodifiableSet` holds only the three distinct strings. Because the set itself is not printed directly, output does not depend on unguaranteed ordering. `TreeSet` is used solely for **sorting at display time**.
3. `LinkedHashSet` created by `toCollection` keeps the source list's encounter order despite parallel execution.
4. `editable` is guaranteed to be an `ArrayList` created by the factory; elements can be added afterward.
5. `numbers` is a list with encounter order from `IntStream.range`; `Stream.toList` produces an unmodifiable list. `Collectors.toList` in the squaring branch must still keep encounter order, so both results are equal.
6. `even` filters even numbers in parallel, yet the resulting list order remains `0, 2, 4, 6, 8`.
7. `Stream.toList()` retains `null`, whereas both `toUnmodifiable...` collectors reject `null`.
8. `unorderedEqual` compares **Set membership**, not order. `parallelFlag=true` reports mode, not the thread count used during that run.

## 15. Faulty Code Patterns and How to Fix Them

### Mistake A: Sharing One `ArrayList` Directly as the Target of `parallelStream().forEach`

```java
var output = new ArrayList<String>();
words.parallelStream().forEach(output::add); // Unsafe
```

**Fix:**

```java
var output = words.parallelStream()
        .collect(Collectors.toCollection(ArrayList::new));
```

Distinguish a collector managing intermediate containers from multiple threads calling `add` directly on one shared object.

### Mistake B: Assuming `Collectors.toList()` Is Mutable by Default

```java
var result = words.stream().collect(Collectors.toList());
// result.add("Du"); // Not guaranteed to always be supported
```

**Fix:** use `toCollection(ArrayList::new)` when a mutable list is genuinely required, or `toUnmodifiableList()` when guaranteed read-only behavior is desired.

### Mistake C: Assuming `parallelStream()` Loses Order for Every Collector

```java
var result = List.of(1, 2, 3)
        .parallelStream()
        .collect(Collectors.toUnmodifiableList());
System.out.println(result); // [1, 2, 3]
```

**Corrected understanding:** with a list collector and an ordered source, encounter order is preserved. Worker thread timing may vary, yet **the logical result still matches the source**.

### Mistake D: Assuming `Collectors.toSet()` or `toUnmodifiableSet()` Has a Fixed Order

```java
var set = words.parallelStream()
        .collect(Collectors.toUnmodifiableSet());
// Do not compare set.toString() against "[An, Binh, Chi]".
```

**Fix:** compare with `Set.equals`/`contains`/`size`; when order is needed, use `LinkedHashSet` or `TreeSet` depending on requirements.

### Mistake E: Assuming `Collectors.toUnmodifiableList()` Accepts `null` Like `Stream.toList()`

```java
var source = Arrays.asList("A", null);
var accepted = source.parallelStream().toList(); // allows null
// source.parallelStream().collect(Collectors.toUnmodifiableList()); // NPE
```

**Fix:** pick the API matching the data policy, or filter `null` explicitly if dropping missing records is permitted.

### Mistake F: Inconsistent `equals/hashCode` When Merging into a Set

If two objects are equal by `equals` yet have different `hashCode` values, the class violates the Java contract; `HashSet`/`toSet` collectors can fail to deduplicate or look up properly. **Fix:** define consistent `equals` and `hashCode` over immutable fields.

### Mistake G: Relying on Which Representative an Unmodifiable Set Keeps

Two business records sharing the same `equals` key with different payloads collapse to one element in the set. `toUnmodifiableSet()` does not promise to keep the first record, whether sequential or parallel.

**Fix:** if “first-wins”, “last-wins”, or “latest” is needed, select the representative using an explicit rule before building the set; avoid using a set collector as a record-selection algorithm.

### Mistake H: Using `parallel()` When a Mapper Causes External Side Effects

```java
var logs = new ArrayList<String>();
var result = words.parallelStream()
        .map(s -> {
            logs.add(s); // thread contention / unsafe
            return s.toUpperCase();
        })
        .collect(Collectors.toList());
```

**Fix:** separate tasks, eliminate side effects and use pure `collect`/`map`, or use a purpose-built concurrency API if shared state is strictly required.

### Mistake I: Choosing Speed Over Correctness

Parallel execution can incur higher overhead on small inputs or make code harder to reason about. **Fix:** verify result correctness and benchmark on realistic workloads before enabling parallel; do not use tiny examples as performance numbers.

## 16. Collector Selection and Review Workflow Before Enabling Parallel

1. **Determine whether the input has an encounter order.** Is the source a `List`, array, `LinkedHashSet`, `HashSet`, or already `sorted`/`unordered`?
2. **Need to preserve duplicates?** Use List if yes; choose Set if deduplicating by `equals`.
3. **What output order is required?** Encounter order, sorted order, or don't-care? Use `toUnmodifiableList`, `toCollection(LinkedHashSet::new)`, or `toCollection(TreeSet::new)` as needed.
4. **Does the result need to be mutable?** `toCollection(ArrayList::new)` yields a mutable list; `toUnmodifiableList` and `toUnmodifiableSet` forbid mutation. `Collectors.toList/toSet` do not guarantee mutability.
5. **Are `null` elements possible?** Know the difference with `Stream.toList()`; sanitize data per policy rather than silently dropping data.
6. **Do objects implement `equals/hashCode` properly?** Especially when a set must deduplicate.
7. **Are mappers and filters stateless and non-interfering?** Do not modify the source or external shared containers during pipeline execution.
8. **Does the collector satisfy the parallel contract?** For standard Java collectors, follow the API; if writing a custom collector, design consistent supplier/accumulator/combiner behavior.
9. **Verify contents with deterministic tests.** Ordered lists use `List.equals`; sets use `Set.equals` and size; never rely on log order or `Set.toString()`.
10. **Measure performance after correctness.** Use representative workloads/benchmarks; never assume parallel is always faster.
11. **Consider memory and merging costs.** Some collectors and operations allocate multiple intermediate containers in parallel mode.
12. **Ensure the collected result is used properly afterward.** Parallel collection does not make the returned list/set thread-safe if multiple threads subsequently mutate it.

## 17. Self-Check Exercises

**Question 1.** With `List.of("A","B","A")`, do sequential and parallel `toUnmodifiableList()` results have the same order? Do they keep duplicates?

**Question 2.** With the same source, how many elements does `toUnmodifiableSet()` produce? Can you assert an iteration order?

**Question 3.** Why is `parallelStream().collect(Collectors.toCollection(ArrayList::new))` safer than `parallelStream().forEach(sharedArrayList::add)`?

**Question 4.** Does `Collectors.toList()` guarantee returning a mutable `ArrayList`?

**Question 5.** How do `Collectors.toUnmodifiableList()` and `Stream.toList()` differ when the stream contains `null`?

**Question 6.** How can you deduplicate by `equals` while still iterating in the original `List` appearance order?

**Question 7.** If the source is a `HashSet`, does switching from sequential to parallel guarantee the resulting List is sorted in ascending order?

**Question 8.** `Collectors.toSet()` has the `UNORDERED` characteristic. Does that mean it is `CONCURRENT` and can accumulate into the same `HashSet`?

**Question 9.** Why is `parallelStream()` not necessarily faster than `stream()` for 30 short strings?

**Question 10.** Is a test that prints `parallelSet.toString()` and compares against a fixed-order string resilient?

**Question 11.** If you want to process data across multiple threads while keeping element order in the target list, which collector should you pick?

**Question 12.** Given two objects equal by `equals` with different metadata, does `toUnmodifiableSet()` keep the object appearing first?

**Answers:**

1. Same encounter order `[A, B, A]` when the source is an ordered `List`; the list keeps duplicates.
2. Two distinct elements; no iteration order guarantee.
3. With a collector, the Framework manages partial containers and the combiner; external `forEach` causes unsafe concurrent writes to a single `ArrayList`.
4. No; Javadoc guarantees neither implementation nor mutability.
5. `Stream.toList()` allows `null` elements and returns an unmodifiable list; `toUnmodifiableList()` rejects `null` with `NullPointerException`.
6. `collect(Collectors.toCollection(LinkedHashSet::new))` with an ordered source. The result is mutable by default.
7. No. `HashSet` guarantees no encounter order; `sorted(...)` is needed for deterministic ordering.
8. No. `UNORDERED` ≠ `CONCURRENT`. Do not share one `HashSet` across threads yourself.
9. Scheduling/partitioning/combining overhead can outweigh processing cost on small datasets.
10. No; `Set` collectors promise no iteration order. Check contents with `Set.equals`, `contains`, and `size`.
11. `Collectors.toUnmodifiableList()` or `Collectors.toList()`, or `toCollection(ArrayList::new)` if mutability is needed; with an ordered source, all three must preserve order.
12. No. `toUnmodifiableSet()` may keep an arbitrary representative object; an explicit selection policy is needed if metadata matters.

## 18. Takeaways and Current Java Documentation

- **Sequential/parallel is an execution mode; result content and order must follow the collector and stream source contracts.**
- With **List collectors**, if the source is ordered, the result preserves encounter order even when tasks execute in parallel.
- With **Set collectors**, duplicates are merged and iteration order is not guaranteed. `toUnmodifiableSet()` also reserves an arbitrary representative rule when objects are equal.
- **`Collectors.toUnmodifiableList()` and `toUnmodifiableSet()` have existed since Java 10** and remain current APIs; they do not accept `null`.
- **`Stream.toList()` was added in Java 16**, returning an unmodifiable List that allows `null`.
- `Collectors.toList()/toSet()` do not guarantee mutability; use `toCollection(...)` when a concrete collection type is required.
- `parallelStream().collect(collector)` is safe with standard collectors even when the ordinary accumulation container is not thread-safe; this is completely different from sharing mutable state via `forEach` or `map`.
- **Do not rely on log/thread order, and do not assume parallel is faster**; test correctness first, benchmark later.

Official sources (rules still apply):

1. [Java SE 27 – `Collectors`: `toList`, `toSet`, `toCollection`, `toUnmodifiableList`, `toUnmodifiableSet`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Collectors.html): encounter order, unmodifiability, null, duplicates, and characteristics.
2. [Java SE 27 – `Stream.collect(Collector)` and `Stream.toList()`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html): parallel reduction and list output.
3. [Java SE 27 – `java.util.stream` package](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/package-summary.html): ordering, non-interference, statelessness, reduction, and concurrent collectors.
4. [Java SE 27 – `Collector`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Collector.html): supplier/accumulator/combiner/finisher, characteristics, and reduction constraints.
5. [Java SE 27 – `List`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html): List contract and element ordering.
6. [Java SE 27 – `Set`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html): element uniqueness and unmodifiable sets.
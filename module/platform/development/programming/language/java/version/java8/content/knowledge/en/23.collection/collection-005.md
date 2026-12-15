# Collection.stream(), parallelStream(), and spliterator()

## 1. Lesson Objectives

`Collection<E>` is the common interface for data structures such as `List`, `Set`, and `Queue` in Java. Since Java 8, this interface has provided three particularly important methods:

- **`stream()`**: obtains a **sequential** `Stream<E>` to filter, transform, and aggregate data.
- **`parallelStream()`**: obtains a **possibly parallel** `Stream<E>` so the runtime has the opportunity to partition processing work.
- **`spliterator()`**: obtains a `Spliterator<E>`, a low-level object used to **traverse** and, if the source supports it, **split** work over the collection.

All of these remain supported APIs in modern Java; they are not legacy techniques. Examples in this article use JDK 17 or newer and explicitly note which APIs have been available since Java 8.

Given a list of customers, the three methods answer three different needs:

1. Filter eligible customers and extract emails? Use `customers.stream()`.
2. Process large amounts of independent, CPU-bound data where parallelism is proven beneficial? Consider `customers.parallelStream()`.
3. Build a custom Stream source, actively pull individual elements, or split a source? Use `customers.spliterator()`.

**Principle:** Most business code should start with `stream()`. `parallelStream()` is not a "faster by default" shortcut; `spliterator()` is a low-level tool and is unnecessary just to filter or sum data.

## 2. API Signatures and Relationship Between the Three Methods

The three methods are defined in `java.util.Collection<E>`:

```java
// API signatures for learning, not a standalone program.
default Stream<E> stream();

default Stream<E> parallelStream();

default Spliterator<E> spliterator();
```

`Stream` belongs to `java.util.stream`, while `Spliterator` belongs to `java.util`.

| Method | Return Type | Purpose | Subsequent Methods Used |
| --- | --- | --- | --- |
| `collection.stream()` | `Stream<E>` | Sequential pipeline | `filter`, `map`, `collect`, `count`... |
| `collection.parallelStream()` | `Stream<E>` | Pipeline eligible for parallel execution | Same `Stream` operations, with concurrency considerations |
| `collection.spliterator()` | `Spliterator<E>` | Cursor for traversing/splitting a source | `tryAdvance`, `forEachRemaining`, `trySplit`... |

Example:

```java
// Illustrative code; corresponding types are imported in a full program.
List<String> names = Arrays.asList("An", "Binh", "Chi");

Stream<String> seq = names.stream();
Stream<String> par = names.parallelStream();
Spliterator<String> cursor = names.spliterator();
```

A `Collection` **is not converted into** a Stream by this call; it remains the source collection. Neither does `Stream` automatically copy all elements to create a new list.

### 2.1. Relationship with Spliterator

You can visualize it as:

```text
                     Collection<E>
                           |
                    spliterator()
                           v
                     Spliterator<E>
                      /            \
       StreamSupport.stream(s, false)
                                    StreamSupport.stream(s, true)
                      |                      |
              sequential Stream         parallel-mode Stream

Collection.stream() and Collection.parallelStream()
provide simpler entry points for common needs.
```

The **default implementation** of `Collection.stream()` creates a sequential Stream from the spliterator; the default implementation of `Collection.parallelStream()` creates a parallel Stream from the spliterator. Specific collections may override these implementations if the source contract requires it.

A subtle detail in the Javadoc: `parallelStream()` returns a **possibly parallel Stream**; an implementation **is permitted to return a sequential Stream**. Therefore, there is no universal contract that every collection returns `isParallel() == true` from `parallelStream()`.

## 3. stream(): Processing a Collection with a Sequential Pipeline

`stream()` is suited to expressing a processing chain:

1. **Source:** the source collection.
2. **Intermediate operations:** `filter`, `map`, `distinct`, `sorted`... Typically evaluated **lazily**.
3. **Terminal operation:** `collect`, `reduce`, `sum` on primitive streams, `count`, `findFirst`, or `forEach`.

Example:

```java
// Illustrative code; users is a List<String>.
List<String> normalized = users.stream()
    .map(String::trim)
    .filter(s -> s.length() >= 3)
    .map(s -> s.toUpperCase(Locale.ROOT))
    .collect(Collectors.toList());
```

The pipeline produces a **result**; it does not mutate the strings in the source collection. If a mapper creates different objects, the result holds those objects; if a mapper only forwards references to existing mutable objects, the result is not implicitly a deep copy.

### Example 1 — CollectionStreamDemo.java

Create file **CollectionStreamDemo.java**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.stream.Collectors;

public class CollectionStreamDemo {
    public static void main(String[] args) {
        List<String> users = Arrays.asList(
            "an", " Binh ", "Chi", "Dung"
        );

        List<String> normalized = users.stream()
            .map(String::trim)
            .filter(s -> s.length() >= 3)
            .map(s -> s.toUpperCase(Locale.ROOT))
            .collect(Collectors.toList());

        System.out.println("normalized=" + normalized);

        System.out.println("sequential=" +
            users.stream().isParallel());

        System.out.println("parallel=" +
            users.parallelStream().isParallel());

        List<Integer> nums = Arrays.asList(2, 4, 6);
        int sum = nums.stream()
            .mapToInt(Integer::intValue)
            .sum();

        System.out.println("sum=" + sum);
    }
}
```

```bash
javac CollectionStreamDemo.java
java CollectionStreamDemo
```

Output with `Arrays.asList(...)` on the JDK used:

```text
normalized=[BINH, CHI, DUNG]
sequential=false
parallel=true
sum=12
```

Explanation:

- The string `"an"` has only two characters, so it is filtered out.
- `" Binh "` is trimmed, then converted to `"BINH"`.
- `stream().isParallel()` returns `false`; `parallelStream().isParallel()` returns `true` for the list implementation in this example. Do not use this result to assert that every custom Collection always returns a parallel Stream.
- `List<Integer>.stream()` has type `Stream<Integer>`. `mapToInt(Integer::intValue)` creates an `IntStream`, enabling `sum()` on primitives without a custom boxed accumulator.

### 3.1. A Stream Is a Single-Use Pass, Not a Collection

A Stream object can only be used to execute **one terminal pipeline**. After calling `count()`, `collect()`, or `findFirst()`, do not call another terminal operation on **the same Stream instance**. If you want to compute another metric, call `collection.stream()` again to create a new Stream from the source.

Example:

```java
// Illustrative snippet.
long count = users.stream().count();

List<String> upper = users.stream()
    .map(s -> s.toUpperCase(Locale.ROOT))
    .collect(Collectors.toList());
```

Two calls to `stream()` create two independent Streams; `users` itself remains a collection that can be traversed again if the source permits.

### 3.2. Data Is Not Copied Automatically

`users.stream()` does not capture an immutable snapshot of the collection. If a snapshot is needed, you must proactively create a copy as required and understand **shallow copy** semantics. For instance, `new ArrayList<>(users)` creates a new container without cloning mutable objects inside.

Do not mutate the source collection while a pipeline is consuming it unless the source supports such operations; this principle applies to both sequential and parallel execution.

## 4. parallelStream(): Splitting Capability and Parallel Execution

`parallelStream()` creates a pipeline that can execute units of work across multiple tasks. The runtime typically uses the source's splitting capability (via Spliterator) to divide elements, process them, and combine results.

**Do not infer "faster" from "parallel".** Task creation/splitting/merging overhead, barriers of operations like `sorted` and `distinct`, data size, CPU contention, and per-element work all affect performance.

Several things are **not guaranteed**:

- No guarantee of one thread per element.
- No guarantee that mappers run in exact encounter order.
- No guarantee that `parallelStream()` always produces a parallel Stream for every `Collection` implementation.
- No guarantee of outperforming `stream()` on small problems.
- No guarantee that code mutating a shared mutable variable is safe.

Stream behavioral parameters (lambdas, predicates, mappers) should be **non-interfering** and generally **stateless**. This allows the runtime to vary partitioning without changing results.

### 4.1. Switching Modes on a Stream

Two related Stream methods:

```java
// Illustrative snippet; items is a Collection<String>.
Stream<String> a = items.stream().parallel();
Stream<String> b = items.parallelStream().sequential();
```

- `parallel()` sets the pipeline to parallel mode.
- `sequential()` sets it to sequential mode.
- `isParallel()` checks the current mode.
- `unordered()` is a **different** concept: it relaxes encounter order constraints if present, rather than directly toggling parallel mode.

For standard collections, `collection.stream().parallel()` generally expresses intent close to `collection.parallelStream()`. However, do not rely on every implementation constructing the pipeline identically.

## 5. Example 2 — Parallel Aggregation Without Mutating Shared State

Create file **ParallelAggregationDemo.java**:

```java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class ParallelAggregationDemo {
    public static void main(String[] args) {
        List<Integer> values = IntStream.rangeClosed(1, 10)
            .boxed()
            .collect(Collectors.toList());

        int seqSum = values.stream()
            .mapToInt(Integer::intValue)
            .sum();

        int parSum = values.parallelStream()
            .mapToInt(Integer::intValue)
            .sum();

        List<Integer> evenSquares = values.parallelStream()
            .filter(n -> n % 2 == 0)
            .map(n -> n * n)
            .collect(Collectors.toList());

        Map<String, Integer> groupSums = values.parallelStream()
            .collect(Collectors.groupingBy(
                n -> n % 2 == 0 ? "even" : "odd",
                TreeMap::new,
                Collectors.summingInt(Integer::intValue)
            ));

        System.out.println("sequentialSum=" + seqSum);
        System.out.println("parallelSum=" + parSum);
        System.out.println("evenSquares=" + evenSquares);
        System.out.println("groupSums=" + groupSums);
    }
}
```

```bash
javac ParallelAggregationDemo.java
java ParallelAggregationDemo
```

Stdout:

```text
sequentialSum=55
parallelSum=55
evenSquares=[4, 16, 36, 64, 100]
groupSums={even=30, odd=25}
```

**Why is this correct in parallel?**

1. `filter` and `map` do not mutate the source or external variables.
2. `sum()` has an aggregation mechanism suited to addition; the values in the example do not cause overflow.
3. `Collectors.toList()` is coordinated by the library through intermediate accumulation containers and an appropriate combiner. No `ArrayList` shared across threads is needed.
4. The `List` source has encounter order, so the list collector result preserves value order even though the mapper may run in a different order.
5. `groupingBy(..., TreeMap::new, ...)` produces a map of sums under the two keys `even` and `odd`, while using `TreeMap` to display keys in deterministic order.

For numbers `1..10`, even numbers sum to `30` and odd numbers sum to `25`. `parallelSum` equaling `sequentialSum` demonstrates correctness of the sum in this specific case, **not proof** that the parallel version is faster.

### Anti-pattern: Shared Mutable Result in forEach

```java
// WRONG: illustrative example, do not run on real data.
List<Integer> result = new ArrayList<>();

values.parallelStream().forEach(n -> result.add(n * n));
```

`ArrayList` is not a structure that permits multiple threads to add elements concurrently without synchronization. The code can suffer races, dropped elements, or corrupted state.

Replacement:

```java
// Illustrative snippet; values is already declared.
List<Integer> result = values.parallelStream()
    .map(n -> n * n)
    .collect(Collectors.toList());
```

If you specifically need an `ArrayList`, use `Collectors.toCollection(ArrayList::new)`. With Java 16+, `Stream.toList()` returns an unmodifiable list; `Collectors.toList()` has existed since Java 8, though it does not guarantee a concrete type or mutability.

## 6. spliterator(): Low-Level Traversal and Splitting

`Spliterator<E>` represents a traversable range of elements. It is not a new collection or an automatic snapshot.

Important methods:

| API | Role | Return Value |
| --- | --- | --- |
| `tryAdvance(action)` | Processes **at most one** next element; if exhausted, does not call action | `boolean` |
| `forEachRemaining(action)` | Processes **all remaining elements** of the cursor | `void` |
| `trySplit()` | Attempts to split off a portion of unprocessed work into a new Spliterator | `Spliterator<E>` or `null` |
| `estimateSize()` | Estimates the number of remaining elements | `long` |
| `getExactSizeIfKnown()` | Exact count if known per `SIZED`; `-1` if unknown | `long` |
| `characteristics()` | Bitmask of source characteristics | `int` |
| `hasCharacteristics(mask)` | Checks whether the requested characteristics are present | `boolean` |

### 6.1. tryAdvance and forEachRemaining Share the Traversal Position

Suppose the source has elements `["A","B","C","D"]`:

```text
initial cursor: A | B | C | D

tryAdvance(print)    -> prints A, returns true
forEachRemaining     -> prints B, C, D; returns void
tryAdvance(print)    -> nothing left, returns false
```

`forEachRemaining` does not rewind to the start. An exhausted Spliterator has no general `reset()`. To traverse again, obtain a new Spliterator from the source collection when allowed.

### 6.2. trySplit Only Splits Remaining Work

If the source has `ORDERED`, a successful `trySplit()` creates a Spliterator for a **prefix** of the untraversed range; the original cursor manages the remainder. If splitting is not possible, it returns `null`.

There is no guarantee that every split divides evenly in half or that one Spliterator corresponds to one thread. `trySplit()` **does not automatically run in parallel**; it only provides splitting capability for a scheduler or the Stream runtime.

## 7. Example 3 — Inspecting Order, Size, and Splitting a Source

Create file **SpliteratorInspectionDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Spliterator;

public class SpliteratorInspectionDemo {
    public static void main(String[] args) {
        List<String> items = Arrays.asList("A", "B", "C", "D");
        Spliterator<String> cursor = items.spliterator();

        System.out.println("ordered=" +
            cursor.hasCharacteristics(Spliterator.ORDERED));

        System.out.println("sized=" +
            cursor.hasCharacteristics(Spliterator.SIZED));

        System.out.println("initialEstimate=" +
            cursor.estimateSize());

        boolean first = cursor.tryAdvance(
            s -> System.out.println("first=" + s)
        );

        System.out.println("advanced=" + first);
        System.out.println("remainingEstimate=" +
            cursor.estimateSize());

        Spliterator<String> prefix = cursor.trySplit();
        List<String> remaining = new ArrayList<>();

        if (prefix != null) {
            prefix.forEachRemaining(remaining::add);
        }

        cursor.forEachRemaining(remaining::add);

        System.out.println("remaining=" + remaining);
        System.out.println("exhausted=" +
            cursor.tryAdvance(x ->
                System.out.println("unreachable=" + x)));
    }
}
```

```bash
javac SpliteratorInspectionDemo.java
java SpliteratorInspectionDemo
```

Stdout:

```text
ordered=true
sized=true
initialEstimate=4
first=A
advanced=true
remainingEstimate=3
remaining=[B, C, D]
exhausted=false
```

First, `tryAdvance` consumed `A`. The remaining elements are `B,C,D`. If `trySplit()` succeeds, the code traverses the prefix first and the suffix second; if it fails, the cursor still holds the entire remainder. With an ordered source, both cases output `[B,C,D]`.

`SIZED` allows knowing the exact remaining element count of this source. However, **do not deduce that every Spliterator is SIZED**; `estimateSize` may be only an estimate depending on the implementation.

### 7.1. A Spliterator Is Not Inherently Multi-Threaded

Calling `forEachRemaining` simply traverses remaining elements according to its contract. To distribute work across multiple threads, the application must provide a management mechanism. In typical business code, letting `parallelStream()` coordinate is usually simpler than manually calling `trySplit` and managing tasks.

Do not share the same ordinary Spliterator across multiple threads calling `tryAdvance` concurrently unless the implementation documents support for it.

## 8. Encounter Order Is Not the Same as Parallel Mode

**Encounter order** is the meaningful traversal order of a source (e.g., positional order in a `List`); **parallel** mode is how execution is organized.

A pipeline can be **ordered and parallel at the same time**. For a `List`, `parallelStream().map(...).collect(Collectors.toList())` still returns elements in encounter order. However, `parallelStream().forEach(...)` **does not guarantee the order of actions**.

When actions must follow order, `forEachOrdered` respects encounter order if the source defines one. That does not mean the entire pipeline runs on one thread or retains parallel performance benefits.

### Example 4 — List, HashSet, and LinkedHashSet

Create file **EncounterOrderDemo.java**:

```java
import java.util.Arrays;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.Spliterator;
import java.util.StringJoiner;
import java.util.stream.Collectors;

public class EncounterOrderDemo {
    public static void main(String[] args) {
        List<String> words = Arrays.asList("a", "b", "c", "d");

        List<String> collected = words.parallelStream()
            .map(s -> s.toUpperCase(Locale.ROOT))
            .collect(Collectors.toList());

        StringJoiner joined = new StringJoiner(",");
        words.parallelStream()
            .map(s -> s.toUpperCase(Locale.ROOT))
            .forEachOrdered(joined::add);

        Set<String> hash = new HashSet<>(words);
        Set<String> linked = new LinkedHashSet<>(words);

        System.out.println("collected=" + collected);
        System.out.println("orderedAction=" + joined);

        System.out.println("hashSetOrdered=" +
            hash.spliterator()
                .hasCharacteristics(Spliterator.ORDERED));

        System.out.println("linkedHashSetOrdered=" +
            linked.spliterator()
                  .hasCharacteristics(Spliterator.ORDERED));
    }
}
```

```bash
javac EncounterOrderDemo.java
java EncounterOrderDemo
```

Stdout:

```text
collected=[A, B, C, D]
orderedAction=A,B,C,D
hashSetOrdered=false
linkedHashSetOrdered=true
```

`HashSet` does not promise iteration order, even if printing sometimes looks stable. `LinkedHashSet` preserves traversal order per its class contract. `List` also has a clear encounter order. In the example, `StringJoiner` is updated via `forEachOrdered`, where actions are coordinated in order; **do not change this to `parallel().forEach(joined::add)`**, because concurrent updates to `StringJoiner` are unsafe.

For ordinary string joining, using `Collectors.joining(",")` is usually cleaner and avoids managing an external mutable object.

## 9. Important Spliterator Characteristics

A collection can provide a Spliterator with different flags depending on the nature of the source:

| Flag | What Does the Guarantee Mean? | What Does It NOT Mean? |
| --- | --- | --- |
| `ORDERED` | Has a defined encounter order | Every parallel `forEach` runs in order |
| `SIZED` | Exact size per contract at the appropriate time | Every source knows its count in advance |
| `SUBSIZED` | Spliterators created by further splitting are also `SIZED` | Every split is equal in size |
| `DISTINCT` | Elements are reported as unique per API criteria | Every `List` is DISTINCT |
| `SORTED` | Elements are sorted by a comparator or appropriate natural order | Every ORDERED source is SORTED |
| `NONNULL` | Elements are non-null | Every collection forbids null |
| `IMMUTABLE` | Source cannot be structurally modified per contract | Always has a deep-copy snapshot |
| `CONCURRENT` | Source is designed for concurrent structural changes per contract | All operations on elements and cursors are thread-safe |

Flags belong to the **Spliterator**, not a control knob to "speed things up". Anyone writing a custom Spliterator must only declare characteristics that the source truly guarantees.

### 9.1. Specific Collections Affect Stream and Spliterator

| Source | Typically Guaranteed Order | Notes |
| --- | --- | --- |
| `ArrayList`, `LinkedList`, `Arrays.asList` | Positional order of elements | Suitable when encounter order is needed |
| `LinkedHashSet` | Iteration order per class contract | Ordered results when processed properly |
| `TreeSet` | Sorted order | May carry the `SORTED` characteristic |
| `HashSet` | Not guaranteed | Do not rely on run-to-run order |
| Concurrent collections | Per each class contract | May have traversal semantics other than snapshot |

Do not assume every collection has `ORDERED`, `SIZED`, or `CONCURRENT`. When you genuinely need to know, read the implementation's contract and check `hasCharacteristics(...)`.

## 10. Modifying the Source While a Stream Is Active: Non-Interference

An important Stream principle is **non-interference with the source** while the pipeline executes, unless the source is designed to support concurrent modification.

Dangerous pattern:

```java
// WRONG: illustrates anti-pattern on ArrayList.
List<Integer> source = new ArrayList<>(
    Arrays.asList(1, 2, 3, 4)
);

source.stream().forEach(n -> {
    if (n % 2 == 0) {
        source.remove(n);
    }
});
```

Structurally modifying an `ArrayList` while a Stream traverses it can cause `ConcurrentModificationException` or undesired behavior. Fail-fast only helps detect some invalid modifications; it is **not** a way to guarantee thread safety.

Similarly, another thread mutating an `ArrayList` while the pipeline runs is dangerous. If the source is a concurrent collection, consult that type's traversal semantics; do not generalize that every collection shares the same consistency mechanism.

### Example 5 — Finish Processing First, Then Modify the Source

Create file **SourceSafetyDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

public class SourceSafetyDemo {
    public static void main(String[] args) {
        List<Integer> source = new ArrayList<>(
            Arrays.asList(1, 2, 3, 4)
        );

        List<Integer> doubled = source.stream()
            .map(n -> n * 2)
            .collect(Collectors.toList());

        // The Stream above has finished; now mutate source.
        source.removeIf(n -> n % 2 == 0);

        System.out.println("sourceAfter=" + source);
        System.out.println("collected=" + doubled);
        System.out.println("newStreamCount=" +
            source.stream().count());
    }
}
```

```bash
javac SourceSafetyDemo.java
java SourceSafetyDemo
```

Stdout:

```text
sourceAfter=[1, 3]
collected=[2, 4, 6, 8]
newStreamCount=2
```

`doubled` is a separate result collection. After the terminal operation, `removeIf` removing even numbers from `source` does not remove values already collected. The final `source.stream()` creates a new Stream, so `count()` is `2`.

If elements are **mutable objects**, `collect(toList())` only creates the result container; it does not deep-copy the objects. Achieving a completely independent snapshot requires an appropriate copying strategy.

## 11. Creating a Stream Directly from a Spliterator with StreamSupport

`StreamSupport.stream(spliterator, parallel)` bridges a Spliterator with the Stream API:

```java
// Illustrative snippet; spliterator has type Spliterator<T>.
Stream<T> seq = StreamSupport.stream(spliterator, false);
```

- `false` requests a sequential Stream.
- `true` requests parallel mode.
- The Stream consumes the provided Spliterator; do not simultaneously traverse the same cursor elsewhere.
- If the Spliterator cannot split, requesting parallel does not turn it into an efficiently splittable source.

### Example 6 — StreamSupportDemo.java

Create file **StreamSupportDemo.java**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.StreamSupport;

public class StreamSupportDemo {
    public static void main(String[] args) {
        List<Integer> numbers = Arrays.asList(4, 5, 6);

        int fromCollection = numbers.stream()
            .mapToInt(Integer::intValue)
            .sum();

        int fromSpliterator = StreamSupport.stream(
                numbers.spliterator(),
                false
            )
            .mapToInt(Integer::intValue)
            .sum();

        System.out.println("collectionSum=" + fromCollection);
        System.out.println("spliteratorSum=" + fromSpliterator);
    }
}
```

```bash
javac StreamSupportDemo.java
java StreamSupportDemo
```

Stdout:

```text
collectionSum=15
spliteratorSum=15
```

Both approaches give the same result in this example. For an ordinary `List`, `numbers.stream()` is clearer. `StreamSupport` is especially valuable when you **already have a Spliterator** or are building a data source / custom Collection.

### 11.1. When Implementing a Custom Collection

The `Collection` Javadoc notes that `stream`/`parallelStream` should be overridden when `spliterator()` cannot return a Spliterator suitable with respect to `IMMUTABLE`, `CONCURRENT`, or *late-binding*. This is the responsibility of **custom Collection implementers**, not something an `ArrayList` user needs to do to filter a list.

Decisions about how a spliterator binds to its source and handles structural modification must follow a concrete contract. Never falsely declare `IMMUTABLE` or `CONCURRENT` just to make a Stream appear faster.

## 12. Map, Primitive Streams, and Source Types

### 12.1. Map Is Not a Collection

`Map<K,V>` does not extend `Collection`, so there is no direct `map.stream()`. To process a collection view, choose:

```java
// Illustrative snippet: map is declared as Map<String, Integer>.
map.keySet().stream();
map.values().stream();
map.entrySet().stream();
```

When both keys and values are needed, `entrySet().stream()` is better than streaming over keys and looking up values again. These views retain characteristics and source-interference rules depending on the Map implementation.

### 12.2. List<Integer>.stream Does Not Return IntStream

`List<Integer>.stream()` is a `Stream<Integer>`. To perform integer arithmetic using primitive APIs:

```java
// Illustrative snippet.
int sum = numbers.stream()
    .mapToInt(Integer::intValue)
    .sum();
```

Using `IntStream` avoids unnecessary boxing/unboxing across multiple steps. If the source contains `null`, the method reference `Integer::intValue` can throw `NullPointerException`; handle nulls according to data rules rather than silently treating missing values as 0.

### 12.3. APIs with Version Requirements Beyond Java 8

`Collection.stream()`, `parallelStream()`, `spliterator()`, `Collectors.toList()`, and `StreamSupport.stream(...)` have existed since Java 8. Modern Java adds `Stream.toList()` since Java 16 and other utilities; do not use newer methods if the project **must compile on JDK 8**, yet do not ignore current APIs in JDK 17+ projects either.

## 13. Performance and Choosing the Right Strategy

When considering `parallelStream()`, evaluate:

1. **Data size:** few elements usually cannot offset splitting/merging overhead.
2. **Cost per operation:** trivial operations benefit far less from parallelism than independent CPU-heavy tasks.
3. **`trySplit` capability and work balance:** a Spliterator that splits poorly limits parallelism.
4. **Encounter order:** preserving order in `forEachOrdered` or `limit` on an ordered parallel stream can add overhead.
5. **Combiner properties:** reductions require valid identity/associativity contracts.
6. **Shared mutable state:** can lead to races, contention, or locks that negate benefits.
7. **Blocking I/O:** database/network calls do not become faster merely by using a parallel Stream; consider appropriate executor models and concurrency limits.
8. **Overall application load:** parallelism affects not only one method, but also other tasks on the machine.

Do not draw conclusions from a single measurement using `System.currentTimeMillis()`. When performance matters, benchmark with a reliable tool (such as JMH for microbenchmarks) using production-equivalent data, JDK, and hardware.

### 13.1. When Order Is a Business Requirement

If side effects must happen in list order (writing reports, sending sequential notifications), `stream()` or `forEachOrdered` may fit better than `parallelStream().forEach`. However, for data transformations, the most maintainable approach is usually **returning results** via `map`/`collect`, rather than triggering side effects in lambdas.

## 14. Practical Choice Comparison

| Need | Recommended Choice | Explanation |
| --- | --- | --- |
| Filter and map a list | `list.stream()` | Simple, sequential, easy to test |
| CPU-heavy aggregation on a large source after benchmarking | `collection.parallelStream()` | Runtime can split work if benefits outweigh overhead |
| Need controlled single-element consumption | `spliterator.tryAdvance(action)` | Each successful call processes one element |
| Need to process all remaining elements | `spliterator.forEachRemaining(action)` | Does not allocate a Stream pipeline |
| Need to attempt splitting a source | `spliterator.trySplit()` | Produces a prefix when supported |
| Have a custom Spliterator and want the Stream API | `StreamSupport.stream(spl, false/true)` | Connects low-level API with Stream |
| Need action ordering matching a List | `forEachOrdered` or sequential pipeline | Parallel `forEach` does not promise order |
| Process Map keys/values | `map.entrySet().stream()` | Map does not extend Collection |
| Sum boxed Integers | `stream().mapToInt(...).sum()` | Uses the appropriate primitive stream |

## 15. Common Mistakes

**Mistake 1 — Thinking `parallelStream()` is definitely faster.** In practice, you must consider size, work per element, overhead, and whether the source splits well. Measure it.

**Mistake 2 — Thinking `parallelStream()` must always return a parallel Stream.** The `Collection` Javadoc allows returning a possibly parallel Stream, including a sequential Stream.

**Mistake 3 — Writing to a shared `ArrayList` from `parallelStream().forEach(...)`.** This is shared mutable state subject to races. Use an appropriate collector.

**Mistake 4 — Thinking a parallel Stream always loses order.** It can still be ordered; distinguish encounter order from action execution order of each terminal operation.

**Mistake 5 — Relying on the order of `HashSet`.** `HashSet` does not guarantee order; use an ordered source when order matters.

**Mistake 6 — Thinking `spliterator()` returns a `Stream`.** It returns a `Spliterator<E>`, a traversal/splitting object distinct from a pipeline.

**Mistake 7 — Ignoring `trySplit() == null`.** Not every source can be split.

**Mistake 8 — Treating `forEachRemaining` as automatically multithreaded.** This method traverses remaining elements; it does not create a parallel scheduler.

**Mistake 9 — Mutating the source collection inside a stream lambda.** Can cause source interference or `ConcurrentModificationException`. Separate reading and updating steps.

**Mistake 10 — Reusing an already consumed Stream.** After a terminal operation, obtain a new Stream from the collection.

**Mistake 11 — Assuming every Spliterator has `ORDERED` or `SIZED`.** Characteristics depend on the source; check the contract and flags.

**Mistake 12 — Calling `map.stream()` directly on a Map.** Choose `entrySet()`, `keySet()`, or `values()` first.

**Mistake 13 — Thinking `collect(toList())` is a deep copy.** It collects values/references into a container without deep-copying each object.

**Mistake 14 — Enabling parallel for blocking I/O without resource controls.** This can increase contention or overload external systems.

**Mistake 15 — Using `estimateSize()` as a definite check for remaining elements.** On non-`SIZED` sources, it may be only an estimate; to traverse, use `tryAdvance`.

## 16. Self-Check Questions

**Question 1:** What type does `Collection.stream()` return?  
**Answer:** A sequential `Stream<E>`.

**Question 2:** Must `Collection.parallelStream()` always return a parallel-executing stream?  
**Answer:** No; the contract describes it as a *possibly parallel Stream*.

**Question 3:** Does `Collection.spliterator()` return a Stream?  
**Answer:** No; it returns a `Spliterator<E>` used to traverse or split a source.

**Question 4:** Why can a parallel `List` still produce a result `List` in exact order?  
**Answer:** The source's encounter order is preserved when the terminal operation/collector has an order-preserving contract.

**Question 5:** What does `tryAdvance` return when no elements remain?  
**Answer:** `false`, without invoking the action.

**Question 6:** Is `trySplit()` returning `null` an error?  
**Answer:** No; being unable to split is valid.

**Question 7:** Should you use `values.parallelStream().forEach(result::add)` when `result` is a shared `ArrayList`?  
**Answer:** No, because multiple threads may write concurrently into a non-thread-safe container.

**Question 8:** To process both keys and values from a `Map<String,Integer>` with a Stream, what should you write?  
**Answer:** `map.entrySet().stream()`.

**Question 9:** Do `LinkedHashSet` and `HashSet` provide the same traversal order guarantees?  
**Answer:** No. `LinkedHashSet` has a contractual traversal order; `HashSet` makes no guarantee.

**Question 10:** Can a Stream on which `count()` was called be reused for `collect()`?  
**Answer:** No; obtain a new Stream from the collection.

**Question 11:** If `parallelStream()` produces the right result, is that enough reason to use it?  
**Answer:** Not yet. You must verify workload suitability, ordering, resource safety, and performance benchmarks.

**Question 12:** Is `StreamSupport.stream(collection.spliterator(), false)` required instead of `collection.stream()`?  
**Answer:** No. For ordinary Collections, `collection.stream()` is more readable and preferred.

## 17. Official Documentation

- [Oracle Java SE 25 — Collection](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html): current contracts of `stream`, `parallelStream`, and `spliterator`.
- [Oracle Java SE 25 — Stream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): lazy pipelines, terminal operations, `forEach`, and `forEachOrdered`.
- [Oracle Java SE 25 — Spliterator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Spliterator.html): `tryAdvance`, `forEachRemaining`, `trySplit`, and characteristics.
- [Oracle Java SE 25 — StreamSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/StreamSupport.html): creating Streams from Spliterators.
- [Oracle Java SE 25 — java.util.stream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html): non-interference, stateless behavior, and encounter order.

**Key takeaway:** `Collection.stream()` is best for starting ordinary data processing; `Collection.parallelStream()` enables runtime parallelism when the problem truly benefits; `Collection.spliterator()` is for low-level traversal/splitting control. All three require respecting **source characteristics**, **data ordering**, and the rule of **not interfering with a collection currently being consumed**.

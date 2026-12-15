# Stream Sources, Pipelines, and Lazy Evaluation

> **Scope:** Java 27 — chapter **Stream Data Processing**. This lesson clarifies where Streams come from, how to build a pipeline, why intermediate steps are lazily evaluated (*lazy evaluation*), short-circuiting scenarios, limitations of Stream reuse, and resource management. The examples use current Java APIs without requiring preview features.

## 1. What Is a Stream and How Does It Differ from a Collection?

`java.util.stream.Stream<T>` represents a sequence of elements that can be processed using declaratively composed operations: filtering, mapping, grouping, aggregating, and searching. Primitive specializations include `IntStream`, `LongStream`, and `DoubleStream`.

A Stream **is not a data structure that stores elements upfront** like a `List` or `Set`. A Stream is a description of a **data source** and the processing operations on that data. The source can be a collection, an array, a generator function, a file, text splitting results, or a custom source.

| Criterion | Collection | Stream |
| --- | --- | --- |
| Primary role | Stores and manages elements | Describes and executes a chain of processing operations |
| Can be traversed again? | Usually yes, while the collection remains usable | A pipeline can only be consumed once |
| Must elements be stored upfront? | Has data managed by the collection | No; the source can generate data on demand |
| `filter`/`map` operations | Not part of the core Collection API | Intermediate operations build a pipeline |
| When does computation start? | Depends on the call on the collection | Most work begins only at the terminal operation |
| Number of elements | Usually finite | Can be finite or infinite |
| Is original data modified during filter/map? | Not applicable | Stream operations do not mutate the source themselves |

Example:

~~~java
import java.util.List;

List<String> names = List.of("Lan", "Binh", "Linh");

List<String> result = names.stream()
        .filter(name -> name.startsWith("L"))
        .map(String::toUpperCase)
        .toList();

System.out.println(result); // [LAN, LINH]
System.out.println(names);  // [Lan, Binh, Linh]
~~~

`names.stream()` **does not remove** elements from `names`. `toList()` creates a new result after the pipeline runs; this result is a `List` that does not allow modification via mutation methods under the `Stream.toList()` contract.

## 2. The Three-Part Model of a Stream Pipeline

A pipeline has three components:

1. **Source**: where elements are obtained or generated.
2. **Zero or more intermediate operations**: define transformation steps, such as `filter`, `map`, `sorted`.
3. **Terminal operation**: requests computation of a result or causes a defined side effect, such as `toList`, `count`, `findFirst`.

~~~text
  Source                      Intermediate (lazy)            Terminal
┌─────────────┐           ┌──────────┐    ┌──────────┐    ┌──────────────┐
│ List<Order> │─stream()─▶│ filter   │───▶│ map      │───▶│ toList()     │
└─────────────┘           └──────────┘    └──────────┘    └──────────────┘
                                                            │
                                                            ▼
                                                      List<Result>
~~~

Example using a record as the data model:

~~~java
import java.util.List;

record Order(String id, long amount) {}

List<Order> orders = List.of(
        new Order("A", 150),
        new Order("B", 50),
        new Order("C", 300));

List<String> importantIds = orders.stream() // Source
        .filter(order -> order.amount() >= 100) // Intermediate
        .map(Order::id)                         // Intermediate
        .toList();                              // Terminal

System.out.println(importantIds); // [A, C]
~~~

Before `toList()`, the `filter` and `map` steps have not yet run on the elements. The terminal operation triggers the processing of elements through the pipeline.

### 2.1. A Pipeline Can Have No Intermediate Operations

~~~java
long count = List.of("A", "B", "C")
        .stream()        // Source
        .count();        // Terminal, no intermediate
~~~

Note: do not confuse **creating a Stream** with `stream()` with **consuming a Stream** with `count()`.

## 3. Common Stream Sources in Java 27

Supported sources include collections, arrays, factory methods, generators, files, and JDK APIs. Choosing a source should be based on data characteristics, element count, resource-closing capability, and encounter order requirements.

### 3.1. Collection.stream() and parallelStream()

~~~java
import java.util.List;
import java.util.stream.Stream;

List<String> languages = List.of("Java", "Kotlin", "Scala");

Stream<String> sequential = languages.stream();
long count = sequential.count(); // 3
~~~

`Collection.stream()` creates a sequential stream. `Collection.parallelStream()` creates a stream in parallel mode; it **does not mean** every operation will run faster or every operation will split into beneficial parallel tasks.

~~~java
long total = List.of(10, 20, 30)
        .parallelStream()
        .mapToLong(Integer::longValue)
        .sum();

System.out.println(total); // 60
~~~

A `List` source typically has an **encounter order** based on element position. `HashSet` does not guarantee encounter order; `LinkedHashSet` and `TreeSet` have ordering according to their implementation contract. Source order affects `findFirst`, `forEachOrdered`, and several stateful operations.

### 3.2. Arrays.stream and Stream.of

~~~java
import java.util.Arrays;
import java.util.stream.IntStream;
import java.util.stream.Stream;

String[] words = {"java", "streams", "pipeline"};

Stream<String> wordStream = Arrays.stream(words);
IntStream values = Arrays.stream(new int[] {3, 5, 8});

System.out.println(wordStream.count()); // 3
System.out.println(values.sum());       // 16
~~~

`Stream.of(...)` is suitable when you already have a few elements:

~~~java
var result = Stream.of("red", "green", "blue")
        .filter(color -> color.length() > 3)
        .toList();

System.out.println(result); // [green, blue]
~~~

**Pitfall with primitive arrays:**

~~~java
int[] numbers = {1, 2, 3};

// One element of type int[]:
Stream<int[]> oneArray = Stream.of(numbers);

// Three primitive numbers:
IntStream threeInts = Arrays.stream(numbers);

System.out.println(oneArray.count()); // 1
System.out.println(threeInts.count()); // 3
~~~

You should use `Arrays.stream(int[])` or `IntStream.of(int...)` when you need a stream containing individual primitive numbers, not a stream containing **a single array**.

### 3.3. Stream.empty and Stream.ofNullable

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<String> empty = Stream.empty();
System.out.println(empty.count()); // 0

String optionalLabel = null;

List<String> labels = Stream.ofNullable(optionalLabel)
        .map(String::strip)
        .toList();

System.out.println(labels); // []
~~~

`Stream.ofNullable(value)` creates a stream with **0 elements if value is null**, or **1 element if non-null**. This is a convenient way to feed an optional value into a pipeline without creating a temporary collection.

`Stream.ofNullable` is not an operation that filters all null elements out of an existing stream. To process an existing stream that may contain null, you can use `filter(java.util.Objects::nonNull)` if appropriate for the data contract.

### 3.4. Stream.builder

When you want to incrementally add a number of elements before creating a stream:

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream.Builder<String> builder = Stream.builder();
builder.add("receive");
builder.add("validate");
builder.add("publish");

List<String> stages = builder.build().toList();
System.out.println(stages); // [receive, validate, publish]
~~~

After `build()`, the builder is no longer in a state that allows adding elements to build again. This is not a tool for updating a stream that has already begun processing.

### 3.5. IntStream.range, rangeClosed, and Primitive Streams

~~~java
import java.util.stream.IntStream;

int sum = IntStream.range(1, 5).sum();       // 1 + 2 + 3 + 4 = 10
int sumClosed = IntStream.rangeClosed(1, 5).sum(); // 15

System.out.println(sum);
System.out.println(sumClosed);
~~~

| Source | Characteristics |
| --- | --- |
| `IntStream.range(a, b)` | Includes `a`, excludes `b` |
| `IntStream.rangeClosed(a, b)` | Includes both endpoints |
| `LongStream.range(a, b)` | `long` range source |
| `IntStream.of(int...)` | Specific primitive values |
| `Arrays.stream(int[])` | Individual elements of a primitive array |
| `Stream<T>.mapToInt(...)` | Converts an object stream to a primitive stream |

Primitive specializations help avoid unnecessary boxing/unboxing in many numeric operations. However, you still need to watch out for **overflow** when aggregating large amounts of data; for example, `IntStream.sum()` returns `int`, not an arbitrary-precision integer.

### 3.6. Stream.iterate and Stream.generate

`Stream.iterate(seed, next)` generates a sequential series of elements according to an iterative rule. Without a termination condition, the stream can be **infinite**:

~~~java
import java.util.List;
import java.util.stream.Stream;

List<Integer> powersOfTwo = Stream
        .iterate(1, n -> n * 2)
        .limit(5)
        .toList();

System.out.println(powersOfTwo); // [1, 2, 4, 8, 16]
~~~

Overload with a termination predicate:

~~~java
List<Integer> values = Stream
        .iterate(1, n -> n <= 5, n -> n + 1)
        .toList();

System.out.println(values); // [1, 2, 3, 4, 5]
~~~

`Stream.generate(supplier)` creates an **unordered** sequential stream, typically unbounded in element count:

~~~java
import java.util.List;
import java.util.stream.Stream;

List<String> defaults = Stream
        .generate(() -> "unknown")
        .limit(3)
        .toList();

System.out.println(defaults); // [unknown, unknown, unknown]
~~~

For infinite sources, a pipeline only completes if there is a termination mechanism compatible with the chain of operations. `limit` and `findFirst` are components that can do this, but they **do not guarantee** every pipeline containing them will terminate (for example, when `sorted` precedes `limit` on an infinite source).

### 3.7. Streams from Files and I/O Sources

`Files.lines(path, charset)` opens a stream of lines in a file; lines are supplied as the pipeline is traversed:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.io.IOException;

public class LogCounter {
    public static long countErrors(Path path) throws IOException {
        try (var lines = Files.lines(path, StandardCharsets.UTF_8)) {
            return lines
                    .filter(line -> line.contains("ERROR"))
                    .count();
        }
    }
}
~~~

**Important:** I/O-backed streams may hold file descriptors, channels, or OS resources. Use `try-with-resources` to ensure `close()` is called, even if the pipeline throws an exception.

Similar sources requiring resource lifecycle attention:

- `Files.lines(path)` and `BufferedReader.lines()` (close the externally owned reader when appropriate).
- `Files.list(dir)`, `Files.walk(dir)`, `Files.find(...)`.
- Streams created by a database access API or third-party API if the API specifies that closing is required.

Conversely, streams originating from a `List`, array, `Stream.of`, or `IntStream.range` typically **do not** manage external resources and do not need to be closed after use.

### 3.8. Custom Sources with Spliterator

For specialized data sources, `StreamSupport.stream(spliterator, parallel)` or the overload accepting `Supplier<Spliterator>` allows connecting a `Spliterator` to the Stream API.

~~~java
import java.util.List;
import java.util.stream.StreamSupport;

var source = List.of("A", "B", "C");
var spliterator = source.spliterator();

var result = StreamSupport.stream(spliterator, false)
        .map(String::toLowerCase)
        .toList();

System.out.println(result); // [a, b, c]
~~~

`Spliterator` describes how to traverse/split the source and reports characteristics such as `ORDERED`, `SIZED`, `SORTED`, `DISTINCT`, `CONCURRENT`, `IMMUTABLE`. **Do not misreport** characteristics because the pipeline may optimize based on them and produce unexpected results.

For ordinary applications, prefer Stream sources already provided by the standard library instead of writing a custom Spliterator unless there is a real need.

## 4. Intermediate Operations: Building a Pipeline Without Running It Yet

Intermediate methods return a stream, either of the same type or carrying a new type. They are **lazy**: calling a method to build a pipeline stage does not mean the source has been traversed.

| Operation | Category | Description |
| --- | --- | --- |
| `filter(predicate)` | Stateless | Keeps elements matching the condition |
| `map(mapper)` | Stateless | Transforms each element |
| `mapToInt/mapToLong/mapToDouble` | Stateless | Converts to a primitive stream |
| `flatMap(mapper)` | Stateless (in operation nature) | Flattens sub-streams into one stream |
| `mapMulti(mapper)` | Stateless as the mapper is designed | One input element can produce 0/many outputs |
| `peek(consumer)` | Stateless if callback holds no state | Observes elements when the pipeline actually processes them |
| `distinct()` | Stateful | Removes duplicates, needs to remember prior data |
| `sorted()/sorted(comparator)` | Stateful | Sorts, may need to retain all data |
| `limit(n)` | Short-circuiting, stateful | Limits the number of elements after preceding steps |
| `skip(n)` | Stateful | Skips the first n elements in encounter order |
| `takeWhile(predicate)` | Short-circuiting, stateful on ordered stream | Takes the prefix still satisfying the condition |
| `dropWhile(predicate)` | Stateful on ordered stream | Drops the prefix still satisfying the condition |
| `gather(gatherer)` | Custom extension, often stateful | Advanced transformations with Gatherers |

All operations in the table are intermediate, but **that does not mean zero memory cost**. `sorted` must have enough information to emit the right order, `distinct` may have to remember seen elements, and `gather` may hold state according to the Gatherer's rules.

### 4.1. filter and map Do Not Automatically Create Intermediate Lists

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<Integer> pipeline = List.of(1, 2, 3, 4).stream()
        .filter(n -> n % 2 == 0)
        .map(n -> n * 10);

// No elements have been processed by filter/map above yet.
List<Integer> result = pipeline.toList();

System.out.println(result); // [20, 40]
~~~

In the example, `pipeline` is a processing description waiting for a terminal operation. The pipeline is not required to allocate separate `List` instances for the results of each `filter` and `map` step. When possible, stateless steps are *fused* into a single pass over the source.

### 4.2. flatMap Example: Each Element Produces a Sub-Source

~~~java
import java.util.List;

List<List<String>> batches = List.of(
        List.of("A", "B"),
        List.of("C"),
        List.of("D", "E"));

List<String> all = batches.stream()
        .flatMap(List::stream)
        .toList();

System.out.println(all); // [A, B, C, D, E]
~~~

`flatMap` is well suited for "flattening" a multi-level nested collection. Each sub-stream is closed once its contents have been placed into the pipeline, per the `flatMap` contract. Callbacks must not modify the source being traversed.

### 4.3. Stream Gatherers Are Now an Official API

`Stream.gather(Gatherer)` and `java.util.stream.Gatherers` have been an official API since Java 24 (JEP 485) and remain available in Java 27. They allow building custom intermediate operations, including stateful transformations such as partitioning a stream into window groups:

~~~java
import java.util.List;
import java.util.stream.Gatherers;

List<List<Integer>> windows = List.of(1, 2, 3, 4, 5)
        .stream()
        .gather(Gatherers.windowFixed(2))
        .toList();

System.out.println(windows); // [[1, 2], [3, 4], [5]]
~~~

`gather` is still intermediate and executes on demand from the terminal operation. A Gatherer can hold state or require buffering, so do not assume every gatherer consumes O(1) memory.

## 5. Proving Laziness with a Traced Example

To see the execution order, use a simple **sequential** example with the terminal call `findFirst`:

~~~java
import java.util.List;
import java.util.Optional;
import java.util.stream.Stream;

public class LazyDemo {
    public static void main(String[] args) {
        Stream<String> pipeline = List.of(
                "  ", " Java ", " Kotlin ")
                .stream()
                .filter(s -> {
                    System.out.println("filter: [" + s + "]");
                    return !s.isBlank();
                })
                .map(s -> {
                    System.out.println("map: [" + s + "]");
                    return s.strip();
                });

        System.out.println("Pipeline ready");

        Optional<String> first = pipeline.findFirst();
        System.out.println(first.orElse("none"));
    }
}
~~~

Output for this sequential example:

~~~text
Pipeline ready
filter: [  ]
filter: [ Java ]
map: [ Java ]
Java
~~~

Explanation:

1. When calling `filter`/`map`, Java only **connects the pipeline**; it has not called the lambdas on elements yet.
2. `Pipeline ready` prints first because there is no terminal operation yet.
3. `findFirst` begins consuming the source.
4. Element `"  "` is discarded by `filter`, so `map` does not run for it.
5. Element `" Java "` passes the filter and is mapped to `"Java"`.
6. `findFirst` already has a result, so it does not need to traverse `" Kotlin "`.

This is the observed behavior for an ordered, sequential pipeline without stateful operations preventing short-circuiting. **Do not treat the number of callback invocations as a general contract** of every pipeline: the Stream implementation has the right to optimize and may skip some stages as long as the terminal result remains correct.

## 6. Element-by-Element Execution, Though Not Always

For stateless steps, Java typically processes one element through multiple stages before moving on to the next element:

~~~text
Source [A, B, C, D]
   │
   ├─ A → filter → map → terminal
   ├─ B → filter (discard)
   ├─ C → filter → map → terminal
   └─ D → filter → map → terminal
~~~

This mode of operation avoids creating large temporary collections. However, a pipeline with a **stateful intermediate operation** may have to retain elements:

~~~java
import java.util.List;

List<Integer> sorted = List.of(4, 1, 3, 2).stream()
        .filter(n -> n > 0)
        .sorted()
        .limit(2)
        .toList();

System.out.println(sorted); // [1, 2]
~~~

For arbitrary data, `sorted()` must examine the entire input to guarantee that the emitted element is the smallest. Therefore, placing `limit(2)` **after** `sorted()` does not necessarily stop reading the source after two elements.

Conversely:

~~~java
List<Integer> firstTwoSorted = List.of(4, 1, 3, 2).stream()
        .limit(2)
        .sorted()
        .toList();

System.out.println(firstTwoSorted); // [1, 4]
~~~

The two pipelines differ in **semantics**, not just performance:

- `sorted().limit(2)` = takes the two smallest values in the entire set.
- `limit(2).sorted()` = takes the first two values in encounter order, then sorts them.

**Do not reorder intermediate operations just for optimization if doing so changes the problem semantics.**

## 7. Terminal Operations Trigger the Pipeline

Some common terminal operations:

| Terminal | Result | Notes |
| --- | --- | --- |
| `toList()` | Unmodifiable `List<T>` | Available since Java 16; preserves encounter order if present |
| `collect(collector)` | Value per collector | E.g., `Collectors.groupingBy`, `toSet` |
| `count()` | `long` | Can optimize by skipping element traversal |
| `reduce(...)` | Aggregated value | Requires a suitable associative combiner, especially when parallel |
| `min/max` | `Optional<T>` | Requires a comparator |
| `findFirst()` | `Optional<T>` | Short-circuiting, respects encounter order if present |
| `findAny()` | `Optional<T>` | Short-circuiting, does not guarantee a specific element |
| `anyMatch/allMatch/noneMatch` | `boolean` | Short-circuits based on condition |
| `forEach` | `void` | Side-effect terminal, does not guarantee encounter order when parallel |
| `forEachOrdered` | `void` | Respects encounter order when the source is ordered |
| `IntStream.sum()/average()` | Number or `OptionalDouble` | Primitive terminal |

A few examples:

~~~java
import java.util.List;

List<Integer> nums = List.of(2, 5, 8, 11);

long evens = nums.stream()
        .filter(n -> n % 2 == 0)
        .count(); // 2

boolean hasLarge = nums.stream()
        .anyMatch(n -> n > 10); // true

int sum = nums.stream()
        .mapToInt(Integer::intValue)
        .sum(); // 26
~~~

Each operation above creates a **new stream from the source**. Do not reuse the same `Stream` after it has been consumed.

### 7.1. count() Can Bypass Intermediate Operations

Laziness also enables stronger optimizations: if the source already knows its element count and intermediate steps do not alter the size, `count()` can answer without performing traversal:

~~~java
import java.util.List;

long size = List.of("A", "B", "C")
        .stream()
        .peek(s -> System.out.println("seen: " + s))
        .count();

System.out.println(size); // 3
~~~

The `peek` call **might print nothing** in this example. That is valid behavior: `count` can obtain the size from the source without traversing elements; the `peek` callback does not need to run to preserve the value of `count`.

Key points:

- **Lazy** does not mean "every callback is guaranteed to run later."
- A terminal operation may **not need** to invoke all preceding callbacks.
- Do not rely on `peek`/`map` as places for mandatory audit logging, transaction counting, or executing business logic.

Use `peek` primarily for controlled observation/debugging, not as a prerequisite for result correctness.

### 7.2. Some Terminal Operations Are Exceptions to Eagerness

`iterator()` and `spliterator()` are special terminal operations: they return a mechanism for the caller to **control traversal themselves** afterward, rather than traversing everything before returning.

~~~java
import java.util.List;
import java.util.Iterator;

Iterator<String> it = List.of("A", "B")
        .stream()
        .map(String::toLowerCase)
        .iterator();

System.out.println(it.next()); // a
~~~

Do not take this as a reason to call `iterator()` and then keep attaching intermediate operations to the old stream: the pipeline has transferred traversal control to the iterator and cannot be reused.

## 8. Short-Circuiting: Stopping Early Once Results Are Sufficient

Short-circuiting allows a pipeline to stop once sufficient information has been obtained. There are two groups:

- **Short-circuiting intermediate**: `limit(n)` and `takeWhile(predicate)` can produce a finite stream from an infinite source.
- **Short-circuiting terminal**: `findFirst`, `findAny`, `anyMatch`, `allMatch`, `noneMatch` can stop without traversing the entire source.

Example:

~~~java
import java.util.stream.IntStream;

boolean hasEven = IntStream.range(1, 1_000_000)
        .anyMatch(n -> n % 2 == 0);

System.out.println(hasEven); // true, can stop at 2
~~~

`anyMatch` only needs to see **one matching element**. `allMatch` can stop upon encountering **one non-matching element**; `noneMatch` can stop upon encountering **one matching element**.

### 8.1. Empty Cases of Match Operations

~~~java
import java.util.stream.Stream;

System.out.println(Stream.<Integer>empty()
        .anyMatch(n -> n > 0)); // false

System.out.println(Stream.<Integer>empty()
        .allMatch(n -> n > 0)); // true

System.out.println(Stream.<Integer>empty()
        .noneMatch(n -> n > 0)); // true
~~~

`allMatch` and `noneMatch` return `true` on an empty stream by logical quantifier rules; this is not a bug or an unusual special case.

### 8.2. Short-Circuiting Does Not Always Guarantee Termination

~~~java
import java.util.stream.Stream;

// Dangerous: infinite source, sorted cannot determine the final order.
// var neverFinishes = Stream.iterate(0, n -> n + 1)
//         .sorted()
//         .limit(5)
//         .toList();
~~~

Even with `limit(5)`, `sorted` must inspect the source before knowing the "five smallest elements," so this pipeline has no normal termination condition. Similarly, `filter` on an infinite source with no matching elements may never produce a first result for `findFirst`.

When dealing with a source of unknown size, analyze **each stage's ability to complete**, not just the terminal operation.

### 8.3. takeWhile and dropWhile

~~~java
import java.util.List;

List<Integer> values = List.of(2, 4, 6, 3, 8);

System.out.println(values.stream()
        .takeWhile(n -> n % 2 == 0)
        .toList()); // [2, 4, 6]

System.out.println(values.stream()
        .dropWhile(n -> n % 2 == 0)
        .toList()); // [3, 8]
~~~

`takeWhile` is not equivalent to `filter`: it takes the **contiguous prefix** until the condition first fails. `dropWhile` drops that prefix without removing even elements in the remaining part.

With an **unordered stream**, these operations are allowed by contract to select a different subset/order because there is no fixed encounter-order prefix. When order is a business condition, keep an ordered source.

## 9. Encounter Order and the Difference Between findFirst and findAny

Encounter order is determined by the source (if any) and can be affected by operations such as `unordered()`, `sorted()`. Example:

~~~java
import java.util.List;

String first = List.of("A", "B", "C")
        .stream()
        .findFirst()
        .orElseThrow();

System.out.println(first); // A
~~~

With an ordered source, `findFirst` returns the first element in encounter order. `findAny` merely returns **an** element if present, with no guarantee that it is the first, especially in parallel pipelines.

~~~java
import java.util.Set;

var result = Set.of("A", "B", "C")
        .parallelStream()
        .findAny();
~~~

Do not write tests requiring `result` to always equal `"A"`: a `Set.of` source has no guaranteed encounter order, and `findAny` is inherently nondeterministic by contract.

### 9.1. forEach and forEachOrdered

~~~java
import java.util.List;

List<Integer> values = List.of(1, 2, 3);

values.parallelStream()
        .forEach(System.out::println);
// Print order is not guaranteed.

values.parallelStream()
        .forEachOrdered(System.out::println);
// 1, 2, 3 in encounter order.
~~~

`forEachOrdered` preserves order when encounter order exists, but enforcing ordering can reduce parallel optimization opportunities. Do not choose `parallelStream()` merely because a pipeline "looks long"; measure actual performance.

## 10. Streams Are Single-Use

A Stream is not like a collection that can be traversed infinitely many times. Each Stream pipeline can only be operated on once.

Error example:

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<String> source = List.of("A", "B", "C").stream();

long count = source.count();   // Stream has been consumed
// List<String> copy = source.toList(); // IllegalStateException (common)
~~~

The Javadoc states that operating again on an already-consumed pipeline is **illegal**; the implementation may throw `IllegalStateException` when detected, though it cannot always detect every reuse case. Do not design logic around "retrying a stream and seeing if it throws an exception."

### 10.1. The Right Way: Create a New Stream from a Reusable Source

~~~java
import java.util.List;

List<String> values = List.of("A", "B", "C");

long count = values.stream().count();
List<String> upper = values.stream()
        .map(String::toUpperCase)
        .toList();
~~~

The source collection can still be used to create two independent pipelines.

If you want to defer pipeline creation, you can use `Supplier<Stream<T>>`:

~~~java
import java.util.List;
import java.util.function.Supplier;
import java.util.stream.Stream;

Supplier<Stream<String>> freshStream =
        () -> List.of("A", "B", "C").stream();

System.out.println(freshStream.get().count()); // 3
System.out.println(freshStream.get().toList()); // [A, B, C]
~~~

Each call to the supplier creates a **new Stream**; do not write a supplier that keeps returning the same already-consumed Stream instance.

### 10.2. Do Not Fork One Stream into Two Separate Branches

~~~java
import java.util.stream.Stream;

Stream<Integer> base = Stream.of(1, 2, 3);
Stream<Integer> even = base.filter(n -> n % 2 == 0);

// Do not continue using base to create another pipeline:
// Stream<Integer> odd = base.filter(n -> n % 2 != 0);
~~~

Once an intermediate stage is attached, the source stream can no longer be used as a branching point for independent execution. If you need multiple computations, create a new stream from the source or compute them together in one traversal using an appropriate collector/reduction.

## 11. Modifying the Source While a Pipeline Is Executing: Non-Interference

Callbacks passed to `filter`, `map`, `sorted(comparator)`, and many other operations must be **non-interfering**: do not modify the stream source while the pipeline is running, except in special cases allowed by contract (for example, certain concurrent sources).

Mistake:

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> values = new ArrayList<>(
        List.of("A", "B", "C"));

// Do not do this:
// values.stream().forEach(v -> {
//     if (v.equals("A")) {
//         values.remove(v);
//     }
// });
~~~

Behavior may be unstable, throw `ConcurrentModificationException`, or produce unexpected results. Fail-fast exceptions are not a data-safety guarantee mechanism.

If you need to remove elements from a collection:

~~~java
List<String> values = new ArrayList<>(
        List.of("A", "B", "C"));

values.removeIf("A"::equals);
System.out.println(values); // [B, C]
~~~

If you want to create a new collection without modifying the source:

~~~java
List<String> retained = values.stream()
        .filter(v -> !v.equals("A"))
        .toList();
~~~

These two solutions have different contracts: `removeIf` **modifies the source collection**, whereas the `filter(...).toList()` pipeline **creates a new result**.

### 11.1. Stateful Lambdas and Mutable Sources

~~~java
int[] counter = {0};

// Avoid: result depends on external mutable state;
// especially error-prone when parallel or when Stream optimizes the pipeline.
var labels = List.of("A", "B", "C").stream()
        .map(s -> (++counter[0]) + "-" + s)
        .toList();
~~~

The example above is not a good design pattern: the lambda both increments a counter and transforms the value. If you need indices, use an `IntStream.range` source with a clear domain:

~~~java
import java.util.List;
import java.util.stream.IntStream;

List<String> values = List.of("A", "B", "C");

List<String> indexed = IntStream.range(0, values.size())
        .mapToObj(i -> (i + 1) + "-" + values.get(i))
        .toList();

System.out.println(indexed); // [1-A, 2-B, 3-C]
~~~

This solution is suitable when the source is an index-accessible list. For streams without a natural index, clearly define ordering requirements before numbering.

## 12. Side Effects: Why peek Is Not a Business Tool

Because pipelines can be lazy, short-circuiting, and optimized, callbacks should not be used to perform mandatory tasks such as:

- Recording mandatory transaction/audit entries that must not be lost.
- Sending emails, processing payments, or writing to a database.
- Incrementing a counter that must match the exact number of source elements.
- Mutating global state that determines the results of subsequent elements.
- Locking/unlocking external resources.

Design mistake example:

~~~java
// Do not use peek for mandatory side effects:
// orders.stream()
//       .peek(order -> auditService.record(order))
//       .map(Order::id)
//       .count();
~~~

`count()` can bypass traversal when it already has enough information; `peek` may therefore never run. With `findFirst`, the pipeline processes only the necessary elements; with parallel pipelines, callback execution order and threads may differ from expectations.

If you genuinely need to record an audit **for each order**, use a processing step with an explicit side-effect contract, proper error/transaction management, and no reliance on Stream optimizations:

~~~java
for (Order order : orders) {
    auditService.record(order);
}
~~~

This example only illustrates control flow; `orders` and `auditService` are hypothetical domain objects. You must implement retries, idempotency, transactions, and error handling per application requirements, not merely swap a method call.

For pure data transformation, prefer **pure** lambdas: outputs depend solely on inputs without mutating external state.

## 13. Closing Streams and Resource Lifecycles

Stream implements `AutoCloseable` (via `BaseStream`), but **terminal operations do not automatically call close()**. This is crucial when the source is backed by a file, socket, or external resource.

### 13.1. The Right Way with Files.lines

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public final class TextLoader {
    public static List<String> nonBlankLines(Path path)
            throws IOException {

        try (var stream = Files.lines(path, StandardCharsets.UTF_8)) {
            return stream
                    .map(String::strip)
                    .filter(s -> !s.isEmpty())
                    .toList();
        }
    }
}
~~~

`try-with-resources` closes the stream whether processing succeeds or throws an exception. The output `List<String>` is already materialized inside the block, so it can be safely returned after the file closes.

Do not directly return `Files.lines(path)` from a method that already closed the stream inside:

~~~java
// Wrong: returns an already-closed Stream.
// static Stream<String> lines(Path path) throws IOException {
//     try (Stream<String> s = Files.lines(path)) {
//         return s;
//     }
// }
~~~

If an API is designed to return a Stream for the caller to consume, its contract must clearly state that **the caller owns closing responsibility** and the stream is single-use. For small-scale APIs, returning a materialized `List` may be easier to use; for large files, balance memory usage against resource lifecycle management.

### 13.2. onClose

`BaseStream.onClose(Runnable)` registers a callback that runs when `close()` is called, not when the terminal operation finishes:

~~~java
import java.util.stream.Stream;

try (Stream<String> stream = Stream.of("A", "B")
        .onClose(() -> System.out.println("closed"))) {
    System.out.println(stream.count()); // 2
}
// closed
~~~

Do not use `onClose` as a way to guarantee a callback runs "after toList/count" unless you are certain code calls `close()`.

### 13.3. Checked Exceptions from File Sources

`Files.lines` can throw `IOException` when opening the file. In addition, I/O errors while continuing to read inside the pipeline can surface as `UncheckedIOException`. When processing untrusted input files, account for errors both **at stream creation** and **during stream consumption**. Try-with-resources handles closing resources; it does not replace business error handling.

## 14. Sequential and Parallel Do Not Change Laziness Principles

`Stream.parallel()` or `Collection.parallelStream()` requests the pipeline to operate in parallel mode. The source and intermediate operations still build a lazy pipeline, and the terminal operation still triggers execution.

~~~java
import java.util.List;

long sum = List.of(1L, 2L, 3L, 4L).stream()
        .parallel()
        .mapToLong(Long::longValue)
        .sum();

System.out.println(sum); // 10
~~~

Pitfalls to avoid:

- Do not rely on the order of `map/filter/peek` callbacks across threads.
- Do not update an external `ArrayList` or mutable counter from a parallel stream.
- An ordered source does not make parallel `forEach` preserve order; use `forEachOrdered` when actually needed.
- Stateful operations like `sorted` and `distinct` may require large buffers or data merging.
- `parallel()` is not guaranteed to be faster; small datasets, blocking I/O, and strict ordering often make overhead outweigh the benefit.

### 14.1. Reduction Is Better Than Shared Mutable State

Do not write:

~~~java
// Wrong when parallel: race condition
// long[] total = {0L};
// values.parallelStream().forEach(v -> total[0] += v);
~~~

Replace with standard reduction:

~~~java
import java.util.List;

List<Long> values = List.of(10L, 20L, 30L);

long total = values.parallelStream()
        .mapToLong(Long::longValue)
        .sum();

System.out.println(total); // 60
~~~

With custom reductions, the combining operation must be **associative** and have an appropriate identity to parallelize correctly. Do not automatically assume floating-point calculations yield identical bit results across all summation orders; rounding errors depend on associativity grouping.

## 15. When to Use a Collection Instead of a Stream?

A Stream fits a **single-use** transformation/aggregation sequence, especially when step-by-step element control is unnecessary.

Collections or traditional loops may be more suitable when:

- You need to traverse data multiple times or access elements by index.
- You must update the source collection in a controlled manner.
- There is complex state machine logic, per-step error reporting, or multiple I/O side effects to coordinate.
- You need out-of-band resource lifecycle management or backpressure from a reactive system.
- You need to model state across multiple events over time, not just process a single source stream.

**Java Streams are not continuous asynchronous data streams** like reactive streams; `Stream<T>` is primarily an abstraction for aggregate operations and traversal, typically executing synchronously on the calling thread (or parallel fork/join depending on implementation). Do not use it as a default replacement for `Flow.Publisher` or a backpressure-aware messaging system.

## 16. Comprehensive Example: Filtering and Aggregating Orders

Requirement: receive a list of orders with region and amount; take only completed orders in a specific region, sort by descending value, and then take at most three IDs for display.

~~~java
import java.util.Comparator;
import java.util.List;

record Purchase(
        String id,
        String region,
        long amount,
        boolean completed) {}

public class PurchaseReport {
    public static List<String> topCompletedIds(
            List<Purchase> purchases,
            String region,
            int limit) {

        if (limit < 0) {
            throw new IllegalArgumentException("limit must be >= 0");
        }

        return purchases.stream()                  // Source
                .filter(Purchase::completed)       // Stateless
                .filter(p -> p.region().equals(region)) // Stateless
                .sorted(Comparator.comparingLong(
                        Purchase::amount).reversed()) // Stateful
                .limit(limit)                      // Short-circuiting
                .map(Purchase::id)                 // Stateless
                .toList();                         // Terminal
    }

    public static void main(String[] args) {
        List<Purchase> purchases = List.of(
                new Purchase("A", "HN", 100, true),
                new Purchase("B", "HCM", 400, true),
                new Purchase("C", "HCM", 250, false),
                new Purchase("D", "HCM", 300, true),
                new Purchase("E", "HCM", 200, true)
        );

        System.out.println(topCompletedIds(purchases, "HCM", 2));
        // [B, D]
    }
}
~~~

Pipeline breakdown:

1. `purchases.stream()` creates a source from the list.
2. Two `filter` calls discard ineligible orders.
3. `sorted` must inspect retained candidates to determine descending order.
4. `limit(limit)` keeps the first N candidates **after sorting**.
5. `map` converts records to IDs.
6. `toList()` executes the pipeline and returns an unmodifiable result list.

This example uses small, finite data. For very large datasets or data stored in a database, push filtering, sorting, and limiting down to the storage layer via appropriate queries/indexes to avoid loading everything onto the heap. Stream does not automatically turn a query on a `List` into a database query.

### 16.1. Optimizations Must Preserve Meaning

Moving `limit(2)` before `sorted` can change the top-2 result because it only sorts the first two filtered elements rather than considering all qualifying orders. Valid optimizations must respect the data domain and required result semantics, not merely reduce element count early.

## 17. Table of Common Mistakes

| Mistake | Why It Is Wrong | Proper Approach |
| --- | --- | --- |
| Calling `filter/map` expecting lambdas to run immediately | Intermediate operations are lazy | Add a terminal operation when a result is needed |
| Treating a Stream like a List storing elements | Stream describes a pipeline, not a storage collection | Materialize with `toList`/`collect` when needed |
| Calling a terminal operation twice on the same Stream | A pipeline can only be used once | Create a new Stream from the source or supplier |
| Treating `peek` as mandatory auditing | Optimizer/short-circuiting may skip callbacks | Use a separately managed side-effect step |
| Thinking `limit` always reads at most N source elements | Preceding filter/stateful stages may read more | Analyze each stage and the position of `limit` |
| Placing `sorted` on an infinite source before `limit` | Cannot complete sorting an infinite stream | Place the limit earlier if valid for the business logic, or change the algorithm |
| Mutating the source collection inside a callback | Violates non-interference | Use `removeIf` or create a new result collection |
| Using a mutable counter array in a parallel stream | Data race and nondeterministic results | Use reduction or an index source |
| Using `findAny` while expecting the first element | `findAny` does not guarantee encounter order | Use `findFirst` when the first is needed |
| Using parallel `forEach` to print in order | Callbacks may run out of order | Use `forEachOrdered` if needed |
| Forgetting to close `Files.lines` | Leaks file descriptors/channels | Use try-with-resources |
| Thinking terminal operations auto-close the Stream | Terminals consume; they do not call `close()` | Close resource-managing streams explicitly |
| Using `Stream.of(intArray)` expecting int values | Usually creates a Stream containing one array | Use `Arrays.stream(intArray)` |
| Thinking `parallel()` is always faster | Task splitting, state, and ordering overhead | Benchmark and choose per workload |
| Relying on source size while mutating the source during traversal | Stream does not guarantee collection-snapshot behavior | Keep the source stable or use an explicit concurrent mechanism |

## 18. Checklist When Designing a Stream Pipeline

- [ ] Identified whether the source is a collection, array, generator, I/O, or custom source.
- [ ] Determined whether the source is finite/unbounded, ordered/unordered, and mutable/immutable.
- [ ] Distinguished intermediate operations from terminal operations.
- [ ] Not relying on callback side effects to guarantee business results.
- [ ] Checked whether stateful steps need to retain all data.
- [ ] Evaluated short-circuiting capability and termination conditions if the source is infinite.
- [ ] Did not reorder `sorted/limit/filter` if doing so changes result meaning.
- [ ] Not operating again on an already-consumed or closed Stream.
- [ ] When multiple computations are needed, created fresh streams from the source rather than forking a single pipeline.
- [ ] Callbacks do not modify the source and do not depend on shared mutable state.
- [ ] When using parallel, evaluated thread safety, encounter order, reduction, and overhead.
- [ ] When the stream comes from I/O, used try-with-resources or an explicit ownership contract.
- [ ] Distinguished live sources, lazy traversal, and materialized result snapshots.
- [ ] Considered `IntStream/LongStream/DoubleStream` to avoid boxing and accounted for overflow.
- [ ] Decided whether the result should be unmodifiable `toList()` or an intentionally mutable collection.
- [ ] Tested empty streams, single-element streams, large datasets, ordered sources, and early-termination cases.

## 19. Official References

- [Java SE 27 API — java.util.stream package](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/package-summary.html) — overview of sources, pipelines, laziness, stateful/stateless, short-circuiting, and non-interference.
- [Java SE 27 API — Stream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html) — all intermediate/terminal operations, optimization, reuse, `toList`, `gather`.
- [Java SE 27 API — BaseStream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/BaseStream.html) — `parallel`, `sequential`, `iterator`, `spliterator`, `onClose`, `close`.
- [Java SE 27 API — IntStream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/IntStream.html) — primitive streams, `range`, `iterate`, `sum`.
- [Java SE 27 API — Files](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html) — `lines`, `list`, `walk`, `find`, and I/O resources.
- [Java SE 27 API — StreamSupport](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/StreamSupport.html) — creating custom sources from a Spliterator.
- [Java SE 27 API — Spliterator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Spliterator.html) — traversal/splitting and source characteristics.
- [Java SE 27 API — Collectors](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Collectors.html) — common reductions/collectors.
- [Java SE 27 API — Gatherers](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html) — current intermediate gatherers.
- [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485) — standardization of the extension point for intermediate operations since JDK 24.

**Conclusion:** In Java 27, a Stream is a **processing pipeline triggered upon consumption**, not a data-storing collection. Laziness enables step fusion, avoids unnecessary materialization, and stops early when possible; however, it does not guarantee every lambda runs, does not eliminate stateful operation costs, does not allow reuse, and does not automatically close I/O sources. Understanding **source → intermediate → terminal** is essential for designing pipelines that are semantically correct, efficient, and safe.

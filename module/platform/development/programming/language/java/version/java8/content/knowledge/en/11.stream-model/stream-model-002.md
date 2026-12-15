# Source, Intermediate Operations, and Terminal Operations in Java Streams

## 1. Overview: What Does a Stream Pipeline Consist Of?

The **Java Stream API** (`java.util.stream`) was introduced in Java 8 and remains a core tool for processing sequences of elements declaratively. Instead of manually writing multiple loops and temporary variables, you describe **where data comes from, how it is transformed/filtered, and how the final result is obtained**.

A *stream pipeline* consists of three parts:

1. **Source**: data or an element generator, such as a `List`, array, numeric range, or a stream reading lines from a file.
2. **Zero or more intermediate operations**: return another Stream to build the pipeline, such as `filter`, `map`, `flatMap`, `distinct`, `sorted`, `limit`.
3. **One terminal operation**: initiates pipeline evaluation to produce a result or side effect, such as `toList`, `collect`, `count`, `reduce`, `findFirst`, `anyMatch`, `forEach`.

General diagram:

~~~text
SOURCE                     INTERMEDIATE OPERATIONS                 TERMINAL
List<String>  -> stream -> filter(...) -> map(...) -> distinct() -> toList()
                                   \___ pipeline built first ___/
~~~

Short example for JDK 17+:

~~~java
import java.util.List;

List<String> names = List.of("An", "Binh", "Anh", "Bao");

List<String> result = names.stream()
        .filter(name -> name.startsWith("A"))
        .map(String::toUpperCase)
        .toList();

System.out.println(result); // [AN, ANH]
~~~

This is an **illustrative code snippet** inside a method with appropriate Java context; it is not a standalone runnable file. How to read the pipeline: take names from `names`, keep those starting with `A`, convert them to uppercase, and collect the results into a list.

**Important:** `List.of` was added in Java 9 and `Stream.toList()` in Java 16. The source–intermediate–terminal model and operations like `filter`/`map` have existed since Java 8. These examples prioritize JDK 17+ and only use APIs that remain suitable in modern Java.

## 2. A Stream Is Not a Collection and Does Not Hold Independent Data

A `Stream<T>` is a **description of an operation pipeline over elements**, not a container like `List<T>` or `Set<T>`.

| Characteristic | `Collection` | `Stream` |
| --- | --- | --- |
| Primary purpose | Store/access a set of elements | Declare and execute element-processing operations |
| Re-traversable | Normally yes | Cannot reuse a consumed stream |
| Mutating ops like `add`/`remove` | Depends on collection | No |
| Chainable lazy operations | Not the core model | Yes |
| Creating new results | Can use collection APIs | Uses terminal ops like `collect`, `toList` |
| External resources | Implementation-dependent | Some Stream sources require closing resources |

The statement:

~~~java
Stream<String> stream = names.stream();
~~~

does not mean all elements are copied into another list. The Stream wraps the declared source and provides a mechanism to traverse it when the pipeline is evaluated.

If you need to **process the same data again**, create a **new stream from the source**:

~~~java
long count = names.stream().count();
List<String> copy = names.stream().toList();
~~~

These are two separate streams. Do not store a `Stream` in a field expecting to reuse it multiple times like a `List`.

## 3. Common Stream Sources

### 3.1. Collection

~~~java
List<String> items = List.of("java", "kotlin", "go");
Stream<String> stream = items.stream();
~~~

`Collection.stream()` creates a sequential stream; `parallelStream()` creates a stream in parallel mode. Enabling parallel mode does not automatically guarantee faster execution.

### 3.2. Arrays

~~~java
String[] words = {"java", "stream"};
Stream<String> all = java.util.Arrays.stream(words);
~~~

For primitive arrays, `Arrays.stream(int[])` returns an `IntStream`, not a `Stream<Integer>`. Primitive streams such as `IntStream`, `LongStream`, and `DoubleStream` support sum, average, and avoid unnecessary boxing.

### 3.3. Directly Supplied Values

~~~java
Stream<Integer> numbers = Stream.of(1, 2, 3, 4);
Stream<String> empty = Stream.empty();
~~~

`Stream.of(...)` takes the passed elements; `Stream.empty()` creates an empty source.

### 3.4. Numeric Ranges

~~~java
java.util.stream.IntStream range =
        java.util.stream.IntStream.range(1, 5);
~~~

`IntStream.range(1, 5)` generates the numbers `1, 2, 3, 4`: start **inclusive**, end **exclusive**. `IntStream.rangeClosed(1, 5)` includes `5` as well.

### 3.5. On-Demand Element Generation

~~~java
Stream<Double> randoms = Stream.generate(Math::random).limit(3);
~~~

`Stream.generate` can produce an infinite sequence. `limit(3)` makes the source finite in this illustrative pipeline; random values have no fixed stdout. `Stream.iterate` also supports sequence generation; the overload with a termination predicate was added in Java 9.

### 3.6. I/O-Backed Sources

~~~java
// Illustrative snippet, requires import java.nio.file.*;
try (Stream<String> lines =
             java.nio.file.Files.lines(
                     java.nio.file.Path.of("input.txt"))) {
    long nonEmpty = lines.filter(s -> !s.isBlank()).count();
    System.out.println(nonEmpty);
}
~~~

`Files.lines` returns a stream tied to a file resource. Use **try-with-resources** to close the stream; the `count()` terminal operation must not be assumed to automatically close resources. This example needs an actual `input.txt` file and has no fixed stdout. `Path.of` and `String.isBlank` require Java 11+.

## 4. Intermediate Operations: Building a Pipeline and Returning a Stream

An **intermediate operation** takes a Stream as input and returns another Stream; it typically only records how elements will be processed and **does not traverse data immediately**.

For example:

~~~java
Stream<String> pipeline = Stream.of(" java ", "go", "scala")
        .map(String::trim)
        .filter(s -> s.length() > 2);
~~~

At the time of assigning the `pipeline` variable, normally neither `trim` nor the `filter` predicate has been called on the elements yet; the pipeline is only being configured. When `pipeline.toList()` is called, processing is actually requested.

### Table of Common Intermediate Operations

| Operation | Meaning | Notes |
| --- | --- | --- |
| `filter(Predicate)` | Keeps elements matching the condition | Element count may decrease |
| `map(Function)` | Transforms each element to another value | Can change type `T -> R` |
| `flatMap(Function)` | Maps each element to a Stream then flattens | Useful for nested lists |
| `distinct()` | Keeps unique elements per `equals` | May need to store state |
| `sorted()`/`sorted(Comparator)` | Sorts elements | May need to collect/buffer |
| `limit(n)` | Limits to at most `n` elements | Short-circuits under appropriate conditions |
| `skip(n)` | Skips the first `n` elements | On ordered streams |
| `peek(Consumer)` | Observes elements in the pipeline | Should not be used for mandatory side effects |
| `mapToInt`/`mapToLong`/`mapToDouble` | Converts to a primitive stream | Good for numeric computations |

Java 9 added `takeWhile` and `dropWhile`; Java 16 added `mapMulti`. These capabilities are still used today, but should not be labeled as Java 8 APIs.

### `filter`: Filtering by Predicate

~~~java
Stream.of(1, 2, 3, 4, 5)
        .filter(n -> n % 2 == 0)
        .toList(); // [2, 4]
~~~

### `map`: Each Element Becomes a New Element

~~~java
Stream.of("one", "two")
        .map(String::length)
        .toList(); // [3, 3]
~~~

`map` can turn a `Stream<String>` into a `Stream<Integer>`. It does not directly mutate the source strings. If the lambda in `map` mutates the state of a referenced object, a side effect still occurs, but that is the lambda author's choice, not the core meaning of `map`.

### `flatMap`: From Nested Streams to One

~~~java
List<List<Integer>> matrix =
        List.of(List.of(1, 2), List.of(3, 4));
List<Integer> flattened = matrix.stream()
        .flatMap(List::stream)
        .toList(); // [1, 2, 3, 4]
~~~

If you only use `map(List::stream)`, the result type is `Stream<Stream<Integer>>`, not a flattened sequence of `Integer`s.

### `sorted`, `distinct`, `limit`

~~~java
Stream.of(5, 2, 5, 1, 2)
        .distinct()
        .sorted()
        .limit(2)
        .toList(); // [1, 2]
~~~

`distinct()` removes duplicates via `Object.equals`; `sorted()` requires comparable elements or an appropriate comparator. `limit(2)` is an intermediate operation, **not** terminal, even though it can stop source traversal early.

## 5. Terminal Operations: Where Pipeline Evaluation Is Triggered

A terminal operation produces a result, final effect, or completion signal. For a simple sequential stream, it typically triggers pulling elements from the source and running intermediate stages along the pipeline.

| Terminal | Common Result Type | Purpose |
| --- | --- | --- |
| `toList()` | `List<T>` | Collects results into a List unmodifiable via the List API |
| `collect(Collector)` | Depends on Collector | Collect, group, join strings, summarize |
| `count()` | `long` | Count elements |
| `reduce(...)` | Depends on overload: `T` or `Optional<T>` | Combine elements with an associative operation |
| `findFirst()` | `Optional<T>` | Find the first element in encounter order if present |
| `findAny()` | `Optional<T>` | Find any element, especially in parallel |
| `anyMatch`/`allMatch`/`noneMatch` | `boolean` | Test a condition, can short-circuit |
| `min`/`max` | `Optional<T>` | Select extremum |
| `forEach(Consumer)` | `void` | Perform an action on elements |
| `forEachOrdered(Consumer)` | `void` | Respect encounter order if the stream is ordered |

Certain terminals do not necessarily traverse the entire source, and some can be optimized not to invoke intermediate expressions when the result can be determined directly. Therefore **do not use side effects in `map`/`peek` to count how many elements were actually processed**.

### `Stream.toList()` and `Collectors.toList()` Are Not Completely Equivalent

- `stream.toList()` (Java 16+) returns an **unmodifiable** list: calling `add`, `remove`, or `set` throws `UnsupportedOperationException`.
- `stream.collect(Collectors.toList())` has existed since Java 8; it **makes no guarantees** about implementation type, mutability, serializability, or thread safety of the returned list.
- If you need a mutable list, write explicitly:
  `stream.collect(Collectors.toCollection(ArrayList::new))`.
- If you need an unmodifiable fixed result, `toList()` expresses intent clearly on JDK 16+.

Do not convert all Java 8 examples to `toList()` without noting the minimum version; conversely, a Java 17+ codebase does not need to avoid `toList()` just because it was added after Java 8.

## 6. Laziness and the Difference Between a Built Pipeline and an Executed Pipeline

A common misconception: **calling an intermediate operation does not mean the logic has been executed on the data**.

~~~java
Stream<Integer> prepared = Stream.of(1, 2, 3)
        .filter(n -> {
            System.out.println("checking " + n);
            return n > 1;
        });
// Up to here, "checking ..." is normally not printed yet.
~~~

When calling a terminal operation:

~~~java
List<Integer> answer = prepared.toList();
~~~

predicate evaluation is requested. In a sequential pipeline without complex stateful stages, evaluation is typically **fused**: take one element, filter, transform, pass downstream, and only then take the next element. It does not need to build a temporary list after each operation.

However, **do not claim that every intermediate operation always runs once per element**. The Stream API allows pipeline optimizations, especially when the terminal knows the result from the source size or when operations short-circuit; `peek` is not a mandatory callback guaranteed to run if the element does not need to be evaluated.

### Why Is `count()` an Example Requiring Caution?

For a sized source and a pipeline that does not alter element count, `count()` can return the result without **traversing** individual elements, so side effects in `peek` or `map` might not occur. That is not a bug. If business logic must execute for every element, design that logic explicitly instead of relying on `peek` being invoked during `count()`.

## 7. Complete Runnable Example 1 — A Pipeline with Source, Intermediate, and Terminal Operations

Create the file **StreamPipelineDemo.java**:

~~~java
import java.util.List;
import java.util.Locale;

public class StreamPipelineDemo {

    public static void main(String[] args) {
        List<String> source = List.of(
                "  java  ", "kotlin", "java",
                "  go ", "scala", "JAVA");

        List<String> result = source.stream()        // SOURCE
                .map(String::trim)                   // INTERMEDIATE
                .filter(s -> s.length() >= 4)       // INTERMEDIATE
                .map(s -> s.toUpperCase(Locale.ROOT))// INTERMEDIATE
                .distinct()                         // INTERMEDIATE
                .sorted()                           // INTERMEDIATE
                .toList();                          // TERMINAL

        System.out.println("source-size=" + source.size());
        System.out.println("source-unchanged="
                + source.get(0).equals("  java  "));
        System.out.println("result=" + result);
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac StreamPipelineDemo.java
java StreamPipelineDemo
~~~

**Exact stdout:**

~~~text
source-size=6
source-unchanged=true
result=[JAVA, KOTLIN, SCALA]
~~~

Step-by-step walkthrough:

1. `List.of(...)` creates a **source** with 6 elements.
2. `source.stream()` creates a `Stream<String>`.
3. `map(String::trim)` trims leading/trailing whitespace; it does not mutate `source` because `String` is immutable and `map` produces new values.
4. `filter(s -> s.length() >= 4)` drops `"go"`.
5. `map(...toUpperCase(Locale.ROOT))` converts to uppercase using a stable locale, avoiding surprises from the machine's default locale.
6. `distinct()` removes duplicate `JAVA` entries based on `equals`.
7. `sorted()` sorts using `String`'s natural ordering.
8. `toList()` **triggers the pipeline** and produces an unmodifiable result list.

The check `source-unchanged=true` proves that in this example the pipeline does not modify the original data. Do not infer that all lambdas are side-effect-free: a lambda can intentionally mutate a mutable object, though that is usually a risky design.

## 8. Short-Circuit: A Terminal Can Stop Before Exhausting the Source

Not every terminal needs all elements. Terminals such as `findFirst`, `findAny`, `anyMatch`, `allMatch`, and `noneMatch` can **short-circuit** — stop pulling more elements once the result is determined.

Short example:

~~~java
boolean exists = Stream.of(1, 3, 6, 8)
        .anyMatch(n -> n % 2 == 0);
// true: can stop when encountering 6.
~~~

For a sequential stream with encounter order like `Stream.of`, `findFirst()` returns the first element satisfying the pipeline. For **unordered** or parallel streams, stopping behavior and evaluation schedules may differ; do not rely on side-effect logs to infer general ordering.

### Complete Runnable Example 2 — When Execution Actually Happens

Create the file **StreamLazyDemo.java**:

~~~java
import java.util.Optional;
import java.util.stream.Stream;

public class StreamLazyDemo {

    public static void main(String[] args) {
        System.out.println("building");

        Stream<Integer> pipeline = Stream.of(1, 2, 3, 4, 5)
                .filter(n -> {
                    System.out.println("filter=" + n);
                    return n % 2 == 0;
                })
                .map(n -> {
                    System.out.println("map=" + n);
                    return n * 10;
                });

        System.out.println("before-terminal");
        Optional<Integer> result = pipeline.findFirst();
        System.out.println("first=" + result.orElse(-1));
    }
}
~~~

Compile/run:

~~~bash
javac StreamLazyDemo.java
java StreamLazyDemo
~~~

**Exact stdout:**

~~~text
building
before-terminal
filter=1
filter=2
map=2
first=20
~~~

Explanation:

- Writing `Stream.of(...).filter(...).map(...)` only builds the pipeline; before `findFirst()`, neither `filter` nor `map` prints anything.
- `findFirst()` starts pulling elements. `1` is rejected so it never reaches `map`.
- `2` passes `filter`, `map` transforms it to `20`; since it is the first element reaching the end of the pipeline, `findFirst` has its result and stops.
- `3, 4, 5` are not processed in this sequential example.
- `Optional<Integer>` holds the value; `orElse(-1)` is the fallback when empty. It does not make `findFirst` choose `-1` if `0` were a valid element.

**Note:** this output order is deterministic for this specific **ordered sequential stream** example. Do not use this order to guarantee logging behavior when switching to `parallel()`.

## 9. Stateless vs. Stateful Intermediates: Why Is `sorted` Different from `filter`?

Some intermediate operations can process each element relatively independently:

- `filter`: decides whether to keep/drop an element via a predicate.
- `map`: transforms one element via a mapper.
- `peek`: performs an action as an element is consumed (though not guaranteed to run if optimized away).

These operations are typically called **stateless intermediate operations** provided the passed functions also comply with not relying on external mutable state.

Conversely:

- `sorted` needs to know relative order and generally must collect/buffer many elements before emitting sorted output.
- `distinct` must remember which elements have already been seen to deduplicate; state storage can be significant.
- `limit`/`skip` handle slicing, involving counts and encounter order; on parallel ordered streams, coordination overhead may arise.

Therefore **lazy does not mean zero memory usage** and **a pipeline without intermediate lists** does not mean every operation runs online per element with O(1) memory. `sorted()` on a large source can require memory to sort.

### Intermediate Order Affects Both Cost and Result

For example:

~~~java
Stream.of(9, 1, 8, 2, 7)
        .filter(n -> n % 2 == 0)
        .sorted()
        .toList(); // [2, 8]
~~~

Filtering before sorting lets `sorted` see fewer elements. However, swapping `limit` and `sorted` can **change the meaning**:

~~~java
Stream.of(9, 1, 8, 2, 7)
        .limit(3)
        .sorted()
        .toList(); // [1, 8, 9]

Stream.of(9, 1, 8, 2, 7)
        .sorted()
        .limit(3)
        .toList(); // [1, 2, 7]
~~~

These are illustrative snippets. Reordering a pipeline for optimization must preserve **required semantics**, not focus solely on speed.

## 10. `flatMap` and Nested Streams

A source may be a collection of lists. To process **every element across all lists**, use `flatMap`:

~~~java
List<List<Integer>> groups = List.of(
        List.of(1, 2), List.of(3, 4), List.of(5));

List<Integer> flattened = groups.stream()
        .flatMap(List::stream)
        .toList();

// [1, 2, 3, 4, 5]
~~~

Look at the types:

- `groups.stream()`: `Stream<List<Integer>>`.
- `map(List::stream)`: `Stream<Stream<Integer>>`.
- `flatMap(List::stream)`: `Stream<Integer>`.
- `toList()`: `List<Integer>`.

`flatMap` is appropriate when each source element corresponds to **0, 1, or more output elements**. When you need to filter and transform while keeping a 1-to-1 relationship (aside from filtering), `map` is usually enough.

### Complete Runnable Example 3 — Flattening and Unmodifiable Result Lists

Create the file **StreamFlatMapDemo.java**:

~~~java
import java.util.List;

public class StreamFlatMapDemo {

    public static void main(String[] args) {
        List<List<Integer>> groups = List.of(
                List.of(1, 2),
                List.of(3, 4),
                List.of(5));

        List<Integer> result = groups.stream()
                .flatMap(List::stream)
                .filter(n -> n % 2 == 0)
                .map(n -> n * 10)
                .toList();

        System.out.println("groups=" + groups.size());
        System.out.println("result=" + result);

        try {
            result.add(60);
        } catch (UnsupportedOperationException expected) {
            System.out.println("unmodifiable=true");
        }
    }
}
~~~

Compile/run on JDK 17+:

~~~bash
javac StreamFlatMapDemo.java
java StreamFlatMapDemo
~~~

**Exact stdout:**

~~~text
groups=3
result=[20, 40]
unmodifiable=true
~~~

Because `toList()` returns an unmodifiable list, `result.add(60)` throws `UnsupportedOperationException`, which is caught to print the result. Do **not** infer from this that object elements inside the list are deeply immutable; this example uses immutable `Integer`s.

If a modifiable list is needed, choose the terminal `collect(Collectors.toCollection(ArrayList::new))` and import `Collectors` and `ArrayList` accordingly.

## 11. Important Terminals Beyond `toList()`

### `count`

~~~java
long count = Stream.of("a", "bb", "ccc")
        .filter(s -> s.length() >= 2)
        .count(); // 2
~~~

`count()` has return type `long`, not `int`. It can optimize based on source/pipeline characteristics, so do not use side effects to infer how many times a mapper was called.

### `reduce`

~~~java
int sum = Stream.of(2, 3, 5)
        .reduce(0, Integer::sum); // 10
~~~

`0` is the identity; `Integer::sum` is an appropriate associative operation. Especially with parallel streams, the accumulator/combiner must satisfy identity, associativity, and compatibility requirements for correct results. Do not write a `reduce` that depends on non-guaranteed ordering or uses a mutable global variable as an accumulator.

The overload without an identity returns `Optional<T>` because the stream may be empty:

~~~java
java.util.Optional<Integer> max =
        Stream.<Integer>empty().reduce(Integer::max);
// Optional.empty()
~~~

### `collect`

~~~java
String joined = Stream.of("Java", "Stream", "API")
        .collect(java.util.stream.Collectors.joining(" | "));
// "Java | Stream | API"
~~~

`collect` accepts a collector to organize results; it can collect into a list, set, map, groups, partitions, or numeric summaries. It is **terminal**: unlike `map`/`filter`, which return a stream to continue the pipeline.

### `findFirst` and `findAny`

- `findFirst` picks the first element in **encounter order** if an order exists; the result is `Optional<T>`.
- `findAny` can pick any matching element; useful in some parallel pipelines when preferring the first element is unnecessary.
- If a stream contains `null` and a terminal attempts to wrap `null` into an `Optional`, some operations like `findFirst` may throw `NullPointerException`; avoid assuming Stream always converts `null` into `Optional.empty()`.

### `anyMatch`, `allMatch`, `noneMatch`

~~~java
boolean anyEven = Stream.of(1, 3, 4).anyMatch(n -> n % 2 == 0);
// true

boolean allPositive = Stream.of(1, 2, 3).allMatch(n -> n > 0);
// true

boolean noneNegative = Stream.of(1, 2, 3).noneMatch(n -> n < 0);
// true
~~~

On an empty stream: `anyMatch` returns `false`; `allMatch` and `noneMatch` return `true` by the corresponding logical rules. Do not write an "allMatch" validator assuming an empty stream will automatically be rejected. If business rules require at least one element, check that condition separately.

## 12. Complete Runnable Example 4 — Terminal `collect`, `sum`, `count`, `max`

Create the file **StreamTerminalDemo.java**:

~~~java
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class StreamTerminalDemo {

    record Sale(String category, int units) {}

    public static void main(String[] args) {
        List<Sale> sales = List.of(
                new Sale("book", 2),
                new Sale("pen", 3),
                new Sale("book", 5),
                new Sale("pen", 1));

        Map<String, Integer> totals = sales.stream()
                .collect(Collectors.groupingBy(
                        Sale::category,
                        TreeMap::new,
                        Collectors.summingInt(Sale::units)));

        int totalUnits = sales.stream()
                .mapToInt(Sale::units)
                .sum();

        long biggerThanTwo = sales.stream()
                .filter(sale -> sale.units() > 2)
                .count();

        String categoryOfMax = sales.stream()
                .max(Comparator.comparingInt(Sale::units))
                .map(Sale::category)
                .orElse("none");

        System.out.println("totals=" + totals);
        System.out.println("sum=" + totalUnits);
        System.out.println("count=" + biggerThanTwo);
        System.out.println("max-category=" + categoryOfMax);
    }
}
~~~

Run command with JDK 17+ (`record` was standardized in Java 16):

~~~bash
javac StreamTerminalDemo.java
java StreamTerminalDemo
~~~

**Exact stdout:**

~~~text
totals={book=7, pen=4}
sum=11
count=2
max-category=book
~~~

Explanation:

1. `sales.stream()` creates a **new stream for each pass**; it never reuses a consumed stream.
2. `collect(groupingBy(...))` groups by `category`, uses `TreeMap` for stable key ordering (`book`, `pen`), and `summingInt` adds `units`.
3. `mapToInt(Sale::units).sum()` uses `IntStream` and the `sum()` terminal operation to compute `2 + 3 + 5 + 1 = 11`.
4. `filter(...).count()` counts the two sales with units greater than 2 (3 and 5).
5. `max(...)` returns `Optional<Sale>` for the sale with the most units (5); `map(Sale::category)` extracts `book`. `orElse("none")` handles the empty case.
6. Using `TreeMap` here is an **intentional** choice so stdout does not depend on `HashMap` iteration order in a teaching example.

**Design perspective:** when a pipeline needs multiple distinct aggregations, separate terminal operations on new streams are a clear approach. If the source is extremely large or I/O-heavy, you can design a single collector that aggregates multiple metrics in one pass, provided the collector obeys the combination rules, especially for parallel processing.

## 13. Streams Are Single-Use

One classic mistake is trying to call two terminal operations on the same stream:

~~~java
Stream<String> values = Stream.of("A", "B");
long count = values.count();
List<String> list = values.toList(); // Wrong: stream is already consumed.
~~~

The code above **intentionally fails at runtime**: it compiles, but the second terminal call throws `IllegalStateException` because the stream has already been consumed. Use only one terminal operation per stream; create a new stream when you need to run again.

### Complete Runnable Example 5 — Stream Reuse and Error Handling

Create the file **StreamSingleUseDemo.java**:

~~~java
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class StreamSingleUseDemo {

    public static void main(String[] args) {
        Stream<String> pipeline = Stream.of("A", "B");

        String joined = pipeline.collect(Collectors.joining(","));
        System.out.println("joined=" + joined);

        try {
            pipeline.count();
        } catch (IllegalStateException expected) {
            System.out.println("reused=blocked");
        }

        long freshCount = Stream.of("A", "B").count();
        System.out.println("fresh-count=" + freshCount);
    }
}
~~~

Compile/run:

~~~bash
javac StreamSingleUseDemo.java
java StreamSingleUseDemo
~~~

**Exact stdout:**

~~~text
joined=A,B
reused=blocked
fresh-count=2
~~~

After `collect`, `pipeline` has been consumed; there is no `reset` operation to re-run it. For re-traversable data sources like `List`, call `list.stream()` again. For single-pass I/O sources, you must know how to reopen or recreate the source rather than trying to reuse a closed stream.

### Do Not Attach More Intermediates After a Stream Is Consumed

It is also invalid to attach additional `filter`, `map`, or other operations onto a stream that has already been operated upon. A stream pipeline is fundamentally for **a single evaluation pass**; operating on an already-used object can throw `IllegalStateException`.

Do not try to fix this by calling `parallel()`, `sequential()`, or `unordered()` on an already-used stream; those mode-switching methods do not reset data.

## 14. Infinite Sources and Termination Conditions

`Stream.generate` and certain `iterate` variants can produce unbounded sequences:

~~~java
Stream.generate(() -> 7);
~~~

This statement only **creates a source**; it does not immediately loop infinitely. However, if you apply a terminal that requires processing all elements on an infinite sequence:

~~~java
// INTENTIONALLY DO NOT RUN: terminal may never terminate.
Stream.generate(() -> 7).count();
~~~

the result cannot be determined by traversing all elements. You must add a termination condition when the problem requires finite processing:

~~~java
long count = Stream.generate(() -> 7)
        .limit(4)
        .count(); // 4
~~~

Depending on the pipeline, short-circuiting terminals like `findFirst` or `anyMatch` can terminate on an infinite source if a matching condition is found; however, if the condition is never met and the source never ends, `anyMatch` can run forever.

### Do Not Assume `limit` Automatically Makes Everything Cheap

With `sorted` placed before `limit` on an infinite source, `sorted` may need to examine the entire source before knowing the order; the pipeline risks never terminating or consuming excessive memory. Conversely, `limit(n)` before `sorted` only sorts the first `n` elements of the source, which **does not equal** "the smallest `n` elements of the entire source."

Choose the ordering based on semantics: do you need the top-N of a finite source, or just the first N elements and then processing on them?

## 15. Encounter Order and Parallel Processing

A Stream may have an **encounter order** depending on its source:

- `List.stream()` normally has encounter order matching the order of elements in the List.
- `Stream.of(...)` is ordered according to the provided elements.
- `HashSet.stream()` does not guarantee a stable encounter order like `List`.
- `sorted()` imposes a result order according to the comparator.
- `unordered()` can drop the encounter-order constraint; it does not mean automatically shuffling elements.

During sequential execution, many examples observe elements in source order. However, you should not design logic that depends on the side-effect invocation order of intermediates, especially when switching to parallel.

### `forEach` and `forEachOrdered`

~~~java
// Illustrative snippet:
List.of(1, 2, 3).parallelStream()
        .forEach(System.out::println);
~~~

`forEach` on a parallel stream **does not guarantee print order**. Do not state a fixed stdout for this snippet.

If you need to preserve encounter order:

~~~java
List.of(1, 2, 3).parallelStream()
        .forEachOrdered(System.out::println);
~~~

`forEachOrdered` respects encounter order (if the stream is ordered), though maintaining order may reduce parallel gains. Do not assume `parallelStream()` makes code faster: splitting/merging overhead, data size, and stateful operations can make it less efficient.

### `findFirst` vs. `findAny`

For an ordered stream, `findFirst` means "the first element in encounter order." `findAny` is allowed to return any element, giving greater flexibility in parallel processing. If an algorithm requires a specific first element, use `findFirst` and ensure the source has a defined order; do not assume `findAny` will always return the first element just because it did in a few runs on your machine.

## 16. Functions Passed to Streams Should Be Non-Interfering and Stateless

The Stream API expects behavioral parameters of most operations—such as predicates, mappers, and comparators—to be **non-interfering** (not interfering with the source) and **stateless** (not depending on changing state that corrupts results) unless a specific API specifies otherwise.

Risky design example:

~~~java
// INTENTIONALLY illustrates a habit to avoid:
List<Integer> numbers = new ArrayList<>(List.of(1, 2, 3));

List<Integer> output = numbers.stream()
        .peek(n -> numbers.add(n * 10))
        .toList();
~~~

The snippet above requires imports `List` and `ArrayList`; **do not run it as valid logic**. Modifying the source collection while the stream is traversing can cause `ConcurrentModificationException`, inconsistent behavior, or other errors depending on the source and execution path.

A clearer approach:

~~~java
List<Integer> numbers = List.of(1, 2, 3);
List<Integer> output = numbers.stream()
        .map(n -> n * 10)
        .toList(); // [10, 20, 30]
~~~

This is a JDK 17+ illustrative snippet. Results are transformed separately without modifying the source.

### Do Not Use `peek` for Important Side Effects

`peek` is useful for observing/debugging a pipeline, but it does not guarantee its callback will always be called as business logic requires. A terminal may short-circuit; another pipeline may be optimized to avoid traversing each element. Do not use `peek` to write mandatory audit logs, send emails, save to a database, or add money to shared state.

If you truly need per-element side effects, define an explicit processing operation, choose a controlled `forEach` model or an appropriate loop, and pay attention to ordering and exceptions. Using a stream does not exempt code from thread-safety and idempotence requirements.

### Element Mutability Does Not Disappear

Even though Stream does not directly mutate the source when using pure mappers, elements inside can be mutable objects. A lambda like `item.setPrice(...)` still mutates state. Do not interpret "functional pipeline" as a language-level immutability guarantee; safety comes from designing behavioral parameters and data properly.

## 17. Resource Management: Terminal Does Not Mean `close`

Most streams from `List`, `Stream.of`, and `Arrays.stream` do not hold external resources needing closure. However, some I/O sources such as `Files.lines(Path)` hold resources that must be closed.

Correct example:

~~~java
// Illustrative snippet, use when the file actually exists:
try (Stream<String> lines = Files.lines(path)) {
    List<String> nonBlank = lines
            .filter(line -> !line.isBlank())
            .toList();
    use(nonBlank);
}
~~~

This snippet needs imports `Files`, `Stream`, `List`, a `path` variable of type `Path`, and a `use` method. Try-with-resources ensures `close()` is called upon exiting the block, even if an exception occurs. Do not store `lines` outside and use it after the block closes.

### Stream Closing Mechanism and `onClose`

You can register handlers via `BaseStream.onClose(Runnable)`, then call `close()` or use try-with-resources. **A terminal operation does not automatically close a stream** simply because the pipeline finished. For resource-backed sources, ownership boundaries and lifecycle must be clearly documented.

In code with nested streams, avoid closing I/O sources prematurely. When using `flatMap` with nested streams, Java has a mechanism to close child streams in a defined order, but you must still manage closing the **outer resource stream** if the outer stream owns a resource.

### Exception Handling in I/O Pipelines

Do not turn checked I/O exceptions into fake results without a policy. `Files.lines` can throw `IOException` on open; I/O errors during reading can surface as appropriate unchecked I/O exceptions. Define where to catch/log/retry and how to close resources when errors happen.

## 18. Empty Streams, Null, and `Optional`

### Empty Streams

~~~java
long total = Stream.<String>empty().count(); // 0
java.util.Optional<String> first =
        Stream.<String>empty().findFirst();   // Optional.empty()
~~~

Do not dereference `Optional.get()` without checking for presence. Typically use `orElse`, `orElseGet`, `ifPresent`, `map`, or `orElseThrow` as appropriate to the contract.

### Null in the Source

`Stream.of((String) null)` has one `null` element; it is **not** an empty stream:

~~~java
// Illustrative snippet:
Stream.of((String) null)
        .filter(java.util.Objects::nonNull)
        .toList(); // []
~~~

If you call `map(String::length)` and encounter `null`, the pipeline may throw `NullPointerException`. Filter out nulls or design the source to be null-free as required.

`Stream.ofNullable(value)` was added in Java 9 and produces a 0- or 1-element stream depending on whether `value` is null:

~~~java
Stream.ofNullable(null).count(); // 0
Stream.ofNullable("x").count();  // 1
~~~

### `allMatch` on an Empty Source

As noted, `allMatch` returns `true` for an empty stream. If business logic requires "the list is non-empty and all elements are valid," check emptiness on the source or design a collector/predicate that explicitly handles both conditions; do not treat `allMatch` as proof that data exists.

## 19. Choosing Between Loops and Streams

Streams excel when operations are clear **filter — transform — group/summarize** chains with minimal side effects and readable pipeline expression:

~~~java
List<String> valid = names.stream()
        .filter(s -> s != null && !s.isBlank())
        .map(String::trim)
        .toList();
~~~

This JDK 17+ snippet does not mandate using Stream everywhere. For a short loop with multiple branches, step-by-step I/O tasks, complex error handling, state tracking, or clear early-exit semantics, a traditional loop is sometimes easier to understand and more reliable.

When optimizing performance, measure with benchmarks and representative data. Do not assume Stream is faster than a loop, or `parallel()` is faster than `sequential()`. Factors like boxing, allocation, source size, pipeline statefulness, encounter order, and collector cost all matter.

## 20. Common Mistakes and Fixes

| Misconception / Error | Why It Is Wrong | How to Handle It |
| --- | --- | --- |
| `map` or `filter` runs immediately when building the pipeline | Intermediates are usually lazy | Attach a terminal operation and understand evaluation timing |
| `limit` is a terminal operation | It still returns a Stream | Add an appropriate terminal operation |
| `Stream` holds data like `List` | Stream is a processing abstraction, not a container with element-mutation APIs | Keep a Collection source if long-lived data is needed |
| Calling two terminals on the same Stream | Streams are single-use | Create a new Stream from the source |
| `count` definitely calls `peek` once per element | Traversal may be optimized away | Do not place important side effects in `peek` |
| Every intermediate uses O(1) memory | `sorted`/`distinct` can be stateful | Check memory cost and source scale |
| `sorted().limit(3)` equals `limit(3).sorted()` | Results can differ | Choose the order matching intended semantics |
| `map(List::stream)` flattens elements | Returns a nested stream | Use `flatMap(List::stream)` |
| `findAny` always returns the first element | No such guarantee | Use `findFirst` if the first element is required |
| `parallel().forEach` always prints in order | Does not guarantee encounter order | Use `forEachOrdered` if needed |
| `Stream.toList()` returns a mutable List | Since Java 16 it returns an unmodifiable list | Use a `toCollection` collector when mutability is needed |
| `Collectors.toList()` always returns `ArrayList` | No implementation/mutability guarantee | Specify an explicit collector |
| `Files.lines` auto-closes after `count()` | Terminal does not auto-close resources | Use try-with-resources |
| `allMatch` on an empty source must be false | Vacuous truth: result is true | Check non-empty separately |
| Infinite stream with an exhaustive terminal always terminates | No stopping point | Use `limit` or a valid termination condition |
| Java 8 has `Stream.toList()` | `toList()` was introduced in Java 16 | Use `collect(Collectors.toList())` if truly targeting Java 8 |

## 21. Practice Exercises

**Exercise 1 — Operation classification.** In `list.stream().map(...).filter(...).distinct().sorted().toList()`, identify the source, intermediates, and terminal. State when processing begins.

**Exercise 2 — Output prediction.** For `Stream.of(5, 2, 5, 1).distinct().sorted().limit(2).toList()`, write the result and explain it. Move `limit(2)` before `sorted()` and compare.

**Exercise 3 — Checking laziness.** Put `System.out.println` inside `filter` and `map`, build the pipeline, and only then call `findFirst`. Predict the print order on an ordered sequential source. Try `anyMatch` and analyze when short-circuiting occurs.

**Exercise 4 — Flattening.** Given a `List<List<Integer>>` containing `[1,2]`, `[3]`, `[4,5]`, use `flatMap` to create a List of odd numbers. Compare the return type when replacing `flatMap` with `map`.

**Exercise 5 — Multiple terminals.** Write a program calling `count()` then `toList()` on the same stream and observe the exception. Fix it using two calls to `source.stream()` or a single controlled collection pass.

**Exercise 6 — Collect.** Given a list of orders with `category` and `units`, use `groupingBy` + `summingInt` to compute totals per category. For deterministic stdout, use `TreeMap`.

**Exercise 7 — Empty stream.** Test `findFirst`, `anyMatch`, `allMatch`, and `noneMatch` on an empty stream. Explain why `allMatch` is true yet does not prove the input had elements.

**Exercise 8 — Infinite source.** Create `Stream.generate(() -> "x")`, add `limit(3)`, and collect into a List. Analyze what happens if `limit` is removed and an exhaustive terminal is called.

**Exercise 9 — Resources.** Read lines from a file using `Files.lines`, filter out empty lines, and count them. Use try-with-resources and handle open/read errors per I/O contract.

**Exercise 10 — Parallel execution.** Try `List.of(1,2,3,4).parallelStream().forEach(System.out::println)` several times and compare with `forEachOrdered`. Do not conclude from a single run that `forEach` guarantees order.

**Exercise 11 — Choosing version-appropriate APIs.** Using real Java 8, write a pipeline returning a `List` via `collect(Collectors.toList())`. On Java 17, replace it with `toList()` and verify the mutability difference experimentally.

## 22. Checklist Before Merging a Stream Pipeline

- Is the data source clear, finite, and does it have an appropriate encounter order?
- How many intermediate operations are there; are they lazy, stateful, or short-circuiting?
- Which terminal is actually needed: list, count, collect, sum, find, match, or side effect?
- If using `sorted`/`distinct`, have memory cost and large datasets been considered?
- Does the order of `limit`, `sorted`, and `filter` preserve the intended semantics?
- Are lambdas non-interfering/stateless and avoiding modifying the source during traversal?
- Are you accidentally relying on `peek` or `map` for mandatory side effects?
- Is a Stream being reused after a terminal operation or after closing?
- Are null, empty stream, and `Optional` handled per contract?
- Are `Files.lines` or other I/O sources closed with try-with-resources?
- If using parallel, is it truly needed, and are correctness and ordering guaranteed?
- Are APIs chosen to match the target JDK: Java 8 baseline, `List.of` Java 9, `toList` Java 16, records Java 16?
- Have output, exceptions, performance, and edge cases been tested with realistic data?

## 23. Core Summary

A **Stream pipeline** begins with a **source**, chains **zero or more intermediate operations**, and finishes with **one terminal operation**. Intermediates like `filter`, `map`, `flatMap`, `distinct`, and `sorted` are typically lazy; terminals like `toList`, `collect`, `count`, `sum`, `findFirst`, and `anyMatch` trigger pipeline evaluation.

Understanding this model helps avoid three major mistakes: thinking intermediates run immediately, reusing a consumed Stream, and placing side effects inside lambdas without understanding short-circuiting/optimization. When a source holds resources, close them promptly; when using parallel or infinite sources, define ordering and termination conditions. These principles from Java 8 remain fully applicable in modern Java.

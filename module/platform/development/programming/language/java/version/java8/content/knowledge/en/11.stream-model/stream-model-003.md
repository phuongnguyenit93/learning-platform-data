# Lazy Evaluation and When Traversal Begins in Java Streams

## 1. Properly Understanding Stream Laziness

One of the most important characteristics of the **Java Stream API** is **lazy evaluation**: calling **intermediate operations** such as `filter()`, `map()`, `flatMap()`, or `sorted()` only **sets up a pipeline**. They do not request element-by-element processing of the source immediately at declaration time.

Most source traversal begins when the program invokes a **terminal operation** such as `collect()`, `forEach()`, `reduce()`, `sum()`, `findFirst()`, or `anyMatch()`. At that point, the Stream can fuse operations, process each element through multiple stages, stop early, and even skip certain stages when the result does not change.

For example:

```java
List<String> names = Arrays.asList("An", "Binh", "Chi");

Stream<String> pipeline = names.stream()
        .filter(name -> name.length() >= 3)
        .map(String::toUpperCase);

// Up to here, filter or map need not run on any element yet.

List<String> result = pipeline
        .collect(Collectors.toList());

// Upon collect, the pipeline is executed to produce the result.
```

This snippet requires imports `java.util.*` and `java.util.stream.*`. Given the input data, `result` is `["BINH", "CHI"]`. The example does not need two separate loops to build a filtered list and then an uppercase list; Stream can fuse stages to process elements sequentially one by one.

**Distinguish two moments:**

1. **Building the pipeline:** creating the Stream source and chaining intermediate operations. Java may evaluate argument expressions, validate parameters, and set up metadata here, but `filter`/`map` functions do not yet have to traverse elements.
2. **Requesting the result:** calling the terminal operation, causing the Stream to perform the operations required to produce a result. **This does not mean a terminal always traverses every element**, because of short-circuiting and optimizations.

This rule is still documented in current Java SE, not behavior exclusive to Java 8.

## 2. Structure of a Stream Pipeline

A Stream pipeline typically consists of three components:

```text
SOURCE
  List / array / generator / file / Spliterator
     |
     v
INTERMEDIATE OPERATIONS
  filter -> map -> distinct -> limit -> ...
     |
     v
TERMINAL OPERATION
  collect / reduce / count / sum / findFirst / ...
     |
     v
RESULT or requested effect
```

### 2.1. Source: Where Does the Data Come From?

A Stream source can be:

- Collection: `list.stream()`, `set.stream()`.
- Array: `Arrays.stream(array)`.
- Numeric range: `IntStream.range(0, n)`.
- Fixed set of elements: `Stream.of("a", "b")`.
- Generator: `Stream.generate(supplier)`, `Stream.iterate(seed, next)`.
- I/O: `Files.lines(path)` or other resource-backed streams.

**A Stream source does not necessarily reside entirely in memory.** A Stream can traverse on demand or represent an unbounded sequence of elements. Therefore, lazy/short-circuit policies are especially valuable for large or infinite sources.

However, **lazy traversal does not mean every source-creation task is deferred**. For example, `Files.lines(path)` may open the I/O resource immediately when the factory method is called; it does not wait for the terminal operation to open the file. Additionally, arguments to `Stream.of(...)` are evaluated by Java before the factory method is invoked.

### 2.2. Intermediate: Describing Transformations Without Emitting Final Results

An intermediate operation accepts a Stream and returns a Stream for further chaining:

```java
Stream<String> filtered = names.stream()
        .filter(s -> s.length() > 2);

Stream<Integer> lengths = filtered.map(String::length);
```

Both `filter` and `map` here are **lazy**: neither predicate nor mapper has executed on the source elements yet. Creating the variables `filtered` and `lengths` also does not allow you to traverse the same Stream multiple times; each pipeline is a single-use mechanism.

Key intermediate operations:

| Operation | Role | Primary Category |
| --- | --- | --- |
| `filter(predicate)` | Keeps elements satisfying the condition | Stateless, lazy |
| `map(mapper)` | Transforms each element | Stateless, lazy |
| `mapToInt(mapper)` | Transforms to a primitive stream | Stateless, lazy |
| `flatMap(mapper)` | Expands each element into a sub-stream then flattens | Lazy, content form can change element count |
| `peek(action)` | Attaches an observation action to elements | Stateless, lazy; note optimization |
| `distinct()` | Removes duplicate elements per `equals` | Stateful, lazy |
| `sorted()` | Establishes sorted order | Stateful, lazy |
| `limit(n)` | Allows at most `n` elements through the stage | Short-circuiting intermediate |
| `skip(n)` | Skips the first `n` elements | Stateful intermediate per API spec |
| `takeWhile(predicate)` | Keeps the prefix still satisfying the condition | Java 9+, short-circuiting intermediate |
| `dropWhile(predicate)` | Drops the initial prefix satisfying the condition | Java 9+, stateful intermediate |

**Versioning:** the standalone runnable examples below use operations available since Java 8. `takeWhile`/`dropWhile` are mentioned for Java 9+ orientation and clearly marked with their source-level requirement.

### 2.3. Terminal: Requesting a Result or Action

A terminal operation does not return a Stream for further chaining on the same pipeline; instead, it requests processing or grants traversal control:

| Terminal operation | Result Type / Role | Can Finish Early? |
| --- | --- | --- |
| `collect(collector)` | Collects into a collection/summary | Usually requires all needed inputs |
| `toArray()` | Creates an array | Usually requires resulting elements |
| `reduce(...)` | Combines elements | Usually requires traversing relevant elements |
| `count()` | Counts elements | **Can optimize without traversing** |
| `forEach(action)` | Performs action on traversed elements | Not a short-circuit terminal |
| `forEachOrdered(action)` | Action in encounter order if present | Not a short-circuit terminal |
| `findFirst()` | Gets first element in encounter order if present | Yes |
| `findAny()` | Gets any element | Yes |
| `anyMatch(predicate)` | Whether any element matches | Yes |
| `allMatch(predicate)` | Whether all elements match | Yes |
| `noneMatch(predicate)` | Whether no element matches | Yes |
| `min(comparator)` / `max(comparator)` | Extremum value | Usually needs to inspect necessary inputs |
| `iterator()` / `spliterator()` | Hands traversal control to the client | **Exception: non-eager terminal** |

Terminal operations are typically eager, meaning they complete the computation before returning; the two **escape hatches** `iterator()` and `spliterator()` are important exceptions. They return a traversal tool to external code, so element work can occur afterward as the client uses the iterator/spliterator.

## 3. Verifiable Example: Without a Terminal, Element-Processing Lambdas Do Not Run

The code below places logs inside `filter` and `map` to illustrate the difference between **building a pipeline** and **traversing a pipeline**:

```java
List<String> languages =
        Arrays.asList("java", "go", "kotlin", "js");

System.out.println("build");
Stream<String> pipeline = languages.stream()
        .filter(s -> {
            System.out.println("filter " + s);
            return s.length() > 2;
        })
        .map(s -> {
            System.out.println("map " + s);
            return s.toUpperCase(Locale.ROOT);
        });

System.out.println("before collect");
List<String> result =
        pipeline.collect(Collectors.toList());

System.out.println("result " + result);
```

With a **sequential Stream**, a `List` source with encounter order, and elements filtered/transformed strictly as defined, the observed order in this example is:

```text
build
before collect
filter java
map java
filter go
filter kotlin
map kotlin
filter js
result [JAVA, KOTLIN]
```

Note:

- `"build"` and `"before collect"` appear before any logs from `filter`/`map`.
- `filter java` is immediately followed by `map java`; the pipeline does not have to run `filter` across all elements before running `map` across all elements.
- `"go"` and `"js"` are rejected at `filter` and thus never passed to `map`.
- `collect(Collectors.toList())` produces the result `[JAVA, KOTLIN]`.

**Emphasis:** putting `println` inside callbacks is only suitable for *observing a controlled example*. Do not build business logic assuming every `map` or `peek` callback will necessarily be invoked — the JDK is allowed to elide stages if it can prove the result is unaffected. In the case above, `filter` must check length and `map` must produce the actual strings for `collect`, making it a clear teaching example of traversal mechanics; the optimization discussion in Section 7 clarifies the boundaries.

## 4. When a Terminal Is Called, Does the Stream Always Traverse All Elements?

**No.** "A terminal operation starts evaluation" does not mean "every source element will be visited" or "every callback in the pipeline will run."

There are three key reasons:

1. **Short-circuiting:** the result may be known after traversing a prefix or part of the source.
2. **Stateful stages:** stages like `sorted` may need to read/buffer nearly the entire source before emitting the next element; thus traversal extent depends on stage order.
3. **Metadata-based optimizations:** terminals like `count()` can return a result using the known source size without applying individual callbacks.

Additionally, the source may be **empty**, so a terminal like `anyMatch` returns `false` without invoking the predicate at all. Never infer callback invocation counts solely from the terminal operation's name.

## 5. Short-Circuit: Stopping as Soon as Enough Information Is Available

### 5.1. `limit(n)` Allows Terminating a Long Source

`limit(2)` is a lazy intermediate operation with short-circuiting capability. It allows at most the first two elements of the stream **at the exact position where `limit` is placed**.

```java
List<Integer> odds = Stream.of(1, 2, 3, 4, 5, 6)
        .filter(n -> n % 2 != 0)
        .limit(2)
        .collect(Collectors.toList());

// odds = [1, 3]
```

With a sequential source having encounter order, the pipeline only needs to inspect `1`, `2`, `3` to find the first two odd numbers. It does not need to process `4`, `5`, `6`. This mechanism can significantly reduce time and data read.

**Stage order matters greatly:**

```java
List<Integer> a = Stream.of(1, 2, 3, 4, 5)
        .filter(n -> n % 2 == 0)
        .limit(2)
        .collect(Collectors.toList());
// a = [2, 4]

List<Integer> b = Stream.of(1, 2, 3, 4, 5)
        .limit(2)
        .filter(n -> n % 2 == 0)
        .collect(Collectors.toList());
// b = [2]
```

`a` limits to **two even numbers after filtering**; `b` limits to **the first two source elements and then filters**. These are two different business semantics; you cannot arbitrarily swap `filter` and `limit` for optimization.

### 5.2. `findFirst()` May Not Need to Inspect the Entire Source

```java
Optional<String> found = Stream.of(
        "go", "js", "java", "kotlin")
    .filter(s -> s.length() >= 4)
    .findFirst();

// found = Optional["java"] in terms of value.
```

In the given source, `java` is the first matching element, so when a sequential pipeline has no stage forcing full traversal, it only needs to inspect up to it. `findFirst()` returns `Optional<String>`; if no matching element exists, it returns `Optional.empty()`.

Do not assume `findFirst` always reads only one element. If preceded by `sorted()` or a stateful stage requiring the entire source, producing the result may require traversing/buffering many elements.

### 5.3. Matchers Often Terminate Early

```java
boolean any = Stream.of(2, 4, 7, 9)
        .anyMatch(n -> n % 2 != 0); // true

boolean all = Stream.of(2, 4, 6, 7)
        .allMatch(n -> n % 2 == 0); // false

boolean none = Stream.of(2, 4, 7)
        .noneMatch(n -> n < 0); // true
```

- `anyMatch` can stop upon finding one **true** element.
- `allMatch` can stop upon finding one **false** element.
- `noneMatch` can stop upon finding one **true** element.

On an empty Stream:

| Expression | Result | Is Predicate Called? |
| --- | --- | --- |
| `Stream.empty().anyMatch(p)` | `false` | No |
| `Stream.empty().allMatch(p)` | `true` | No |
| `Stream.empty().noneMatch(p)` | `true` | No |

In the table, `p` represents a valid predicate; the rows are illustrative expressions with appropriate generic types. The behavior of `allMatch`/`noneMatch` on an empty set corresponds to *vacuous truth* in logical quantification.

### 5.4. `findAny()` Makes No Commitment to Pick the First Element

`findAny()` is allowed to return **any** element, especially to optimize parallel streams. Do not use it as a substitute for `findFirst()` when business logic requires the first element in encounter order.

In a sequential stream of a specific implementation, `findAny` may happen to match the first element, but **you should not build a contract on that**. Ordering the input does not automatically turn `findAny` into a terminal meaning "first."

## 6. Stateless and Stateful: Both Lazy, Different Costs

### 6.1. Stateless Intermediate Operations

`map`, `filter`, and many other transformations can process an element without needing to remember all previously seen elements. With sequential Streams, stateless stages are typically **fused** into a single per-element processing path.

For example:

```java
long count = Stream.of("a", "abcd", "xy", "java")
        .filter(s -> s.length() >= 3)
        .map(String::toUpperCase)
        .count();
```

`filter` changes the element count, so to compute `count` accurately in general, the Stream must determine which elements pass the filter. However, `map(String::toUpperCase)` **does not change the count**, so an implementation is permitted to skip creating uppercase strings if it does not affect the `count` result. The result is still `2`.

This demonstrates that **operations are not guaranteed to run every callback merely because a terminal is present**.

### 6.2. Stateful Intermediate Operations

Stages such as `sorted()` and `distinct()` may need information from multiple elements.

```java
List<Integer> sorted = Stream.of(5, 2, 4, 1)
        .sorted()
        .collect(Collectors.toList());

// sorted = [1, 2, 4, 5]
```

To sort a finite source properly, an implementation generally needs to know the input elements before it can emit the first sorted element. Thus `sorted` **is still a lazy intermediate operation**, but when the pipeline is actually traversed, it may **buffer the entire input**.

`distinct()` must track elements already seen to remove duplicates. Memory usage and traversal strategy depend on the source, encounter order, parallel/sequential mode, and applicable optimizations.

### 6.3. Do Not Use Unconditional `sorted()` on an Infinite Source

```java
Stream<Integer> infinite =
        Stream.iterate(0, n -> n + 1);

// Dangerous design: needs to inspect infinite elements
// before sorted can produce its first result.
// infinite.sorted().limit(5).collect(Collectors.toList());
```

This is a warning illustration; **do not execute** the commented line. The `iterate` source here is infinite; a full sort before `limit` cannot wait to "finish reading the source" in finite time.

If the requirement is simply to take the first five elements and sort them, the required order is:

```java
List<Integer> finite = Stream.iterate(0, n -> n + 1)
        .limit(5)
        .sorted()
        .collect(Collectors.toList());

// finite = [0, 1, 2, 3, 4]
```

Placing `limit` before `sorted` is not merely an optimization: it **changes the scope of data being sorted**, and is only right if it matches business requirements.

## 7. Special Case: `count()` May Not Traverse the Source

The Oracle Javadoc for `Stream.count()` explicitly states that an implementation **may choose not to execute the pipeline** if it can compute the result directly from the source. For example, with a sized `List` and intermediate operations that only transform elements without **adding or removing elements**, the element count can be determined without traversal.

```java
List<String> values = Arrays.asList("A", "B", "C");

long count = values.stream()
        .peek(System.out::println)
        .count();

System.out.println("count=" + count);
```

**Do not rely on the three letters `A`, `B`, `C` being printed.** `peek` only performs a side effect, while `count` can be computed directly from size 3; modern implementations can omit `peek` altogether. The only output guaranteed in this example is `count=3`.

Similarly, with a `map` that does not change element count, the callback might not be called if the final result only needs the count. This is **valid behavior under the Stream contract**, not a bug.

### 7.1. Why Does Adding `filter` Change the Situation?

`filter` can drop elements; the post-filter count cannot generally be deduced solely from the source size:

```java
long longNames = Arrays.asList("A", "AB", "ABC")
        .stream()
        .filter(s -> s.length() >= 2)
        .count(); // 2
```

To return the correct result in general, the Stream must determine which elements satisfy the predicate; `count` cannot simply use the source size of 3 as in the `peek` example.

Even so, **you still should not rely on side effects inside a predicate as a call-count contract**. Optimizations and execution strategies belong to the implementation, while business results must be expressed via pure operations.

### 7.2. Practical Guidelines

- Need to **count**: use `count()` and use its return value.
- Need to **transform data**: use `map` then `collect`/`reduce` as appropriate.
- Need to **log every processed element** under an explicit contract: design logging at an appropriate consumption point and control parallelism, rather than expecting `peek().count()`.
- Need **per-element side effects**: `forEach`/`forEachOrdered` provide clearer terminal semantics, while still requiring attention to ordering and thread safety.

**Key point to remember:** a terminal operation is the **trigger point for evaluating the result** under the pipeline model, not a command requiring "invoke every lambda in every stage."

## 8. `iterator()` and `spliterator()`: Exceptions to Eagerness

Most terminal operations perform the computation before returning. However, `BaseStream.iterator()` and `spliterator()` are two **escape-hatch terminal operations**: they hand traversal control to code outside the pipeline.

```java
Stream<String> stream = Stream.of("a", "b")
        .map(String::toUpperCase);

Iterator<String> it = stream.iterator();

// Elements are requested as the client advances the iterator.
String first = it.next();  // "A"
String second = it.next(); // "B"
```

Calling `iterator()` does not mean all stream work has already completed automatically like `collect()`. Depending on the pipeline, source preparation or buffering may occur at different times; the crucial point is that **the client controls pulling elements**.

`spliterator()` is similar in letting external code call `tryAdvance`, `forEachRemaining`, etc. However, when managing a spliterator manually, you must also handle consumption, encounter order, splitting characteristics, and closing resources if any.

Do not infer that `stream.iterator()` returns an iterator capable of "resetting the stream." Once a Stream has had a terminal called, it follows the single-use model; it is not an infinitely re-traversable collection.

## 9. Streams Cannot Be Reused After Consumption

A Stream normally has **one traversal lifecycle**. After a terminal operation, the pipeline is considered consumed. Do not call another terminal on the same Stream object to reuse the source.

```java
Stream<String> s = Stream.of("x", "y");
long count = s.count(); // 2

// DO NOT REUSE THE STREAM:
// s.forEach(System.out::println);
```

An implementation may detect this and throw `IllegalStateException`, though the API documentation also emphasizes that not every reuse case is easily detected. The right way is to create a new Stream from the source:

```java
List<String> values = Arrays.asList("x", "y");

long count = values.stream().count();
List<String> copy =
        values.stream().collect(Collectors.toList());
```

Here there are **two independent Streams** from the same `List`, not one Stream reset after a terminal.

### 9.1. Intermediate Operations Are Also Part of the Single-Use Model

Do not branch one shared Stream into two pipelines:

```java
Stream<String> base = Stream.of("a", "bb", "ccc");

Stream<String> longer = base.filter(s -> s.length() > 1);

// WRONG UNDER THE STREAM USAGE MODEL:
// Stream<Integer> sizes = base.map(String::length);
```

Do not interpret "filter hasn't run yet because it is lazy" as "base can still spawn multiple branching pipelines." The contract requires a Stream to be operated on once, including intermediate operations. If you need two independent results, create two Streams from a reproducible source or use an appropriate collector.

## 10. Data Sources and When Traversal Starts

### 10.1. The Pipeline Is Lazy, Yet Source-Creation Expressions May Run Immediately

```java
static String createValue() {
    System.out.println("createValue called");
    return "value";
}

Stream<String> s = Stream.of(createValue());
```

This is an illustrative snippet: `createValue()` is evaluated **before** `Stream.of(...)` is invoked due to Java's argument evaluation rules. There is no terminal operation here, yet the side effect of the **source-creation expression** has already occurred.

Contrast this with a generator:

```java
Stream<String> generated = Stream.generate(() -> {
    System.out.println("generate value");
    return "value";
});
```

The `Supplier` in `Stream.generate` is invoked **when the pipeline needs elements**. Simply calling `Stream.generate(supplier)` does not mean the generator has run to produce all data. `generate` is an infinite source by contract unless bounded/short-circuited; never call `collect(toList())` directly on an infinite generator without a way to terminate.

### 10.2. A Late-Binding Example on Collections

According to the Oracle package documentation, well-behaved collection sources typically avoid traversing the source until the terminal operation begins. With `ArrayList`:

```java
List<String> items =
        new ArrayList<>(Arrays.asList("A", "B"));

Stream<String> stream = items.stream();
items.add("C"); // Modified before the terminal begins.

List<String> collected =
        stream.collect(Collectors.toList());

// With this standard collection source: [A, B, C].
```

Note:

- This is not a license to **modify the collection while traversal is in progress**.
- `ArrayList` is not a concurrent collection; modifying the source inside a callback or from another thread while the pipeline is running can cause incorrect results or `ConcurrentModificationException`.
- Not every source created by third-party libraries is late-binding like standard collection sources. Check the specific `Spliterator`/supplier contract.
- If you truly need a snapshot, copy the data into a snapshot structure before building the pipeline rather than relying on implicit evaluation timing.

### 10.3. I/O Streams: Laziness Does Not Auto-Close Resources

`Files.lines(Path)` may open a file or I/O resource when creating the stream. Even though lines are read as the pipeline traverses, **the caller must still close the Stream**:

```java
static long nonEmptyLines(java.nio.file.Path path)
        throws java.io.IOException {

    try (Stream<String> lines =
                 java.nio.file.Files.lines(
                         path, java.nio.charset.StandardCharsets.UTF_8)) {
        return lines.filter(line -> !line.trim().isEmpty())
                .count();
    }
}
```

This is an **illustrative method** requiring `java.util.stream.Stream` imported or fully qualified. `try-with-resources` guarantees closing the stream even when an exception occurs; a terminal operation like `count()` **does not automatically close the stream**. For collection/array-backed streams, there are typically no external resources to close; for I/O-backed streams, explicit lifecycle management is required.

## 11. Infinite Streams: Laziness Combined with Short-Circuiting

A Stream can represent an infinite sequence:

~~~java
Stream<Integer> numbers = Stream.iterate(1, n -> n + 1);
~~~

If only five elements are requested:

~~~java
int sum = Stream.iterate(1, n -> n + 1)
        .limit(5)
        .mapToInt(Integer::intValue)
        .sum();

// sum = 1 + 2 + 3 + 4 + 5 = 15
~~~

`limit(5)` is a short-circuiting stage; the terminal `sum` receives a finite bounded set and therefore finishes.

However:

~~~java
// AVOID: pipeline has no finite termination condition.
// Stream.iterate(1, n -> n + 1).count();
~~~

In this warning example, the source never ends and has no effective short-circuit. `count()` cannot guess an infinite element count to complete normally. Avoid running such code in applications.

### 11.1. `takeWhile` and `dropWhile` Are Java 9+ Utilities

If the project uses Java 9 or later:

~~~java
List<Integer> prefix = Stream.iterate(1, n -> n + 1)
        .takeWhile(n -> n < 5)
        .collect(Collectors.toList());

// prefix = [1, 2, 3, 4]
~~~

`takeWhile` takes the prefix still matching the condition, so it can stop upon hitting a non-matching element. **This syntax/API does not exist in Java 8**, so standalone demo programs still use `limit` to preserve Java 8 compilation compatibility.

`dropWhile` was also introduced in Java 9, but does not itself guarantee an infinite Stream will finish: if the predicate is always true and the source is infinite, the operation can keep dropping elements forever. Do not group every operation containing "while" as short-circuiting in every context.

## 12. Sequential and Parallel: Equally Lazy, Traversal Order May Differ

`stream()` normally creates a **sequential stream**; `parallelStream()` or `parallel()` requests **parallel execution mode**. Both use lazy intermediates and terminals.

However, in a parallel pipeline:

- Elements may be processed across multiple threads.
- Execution order of side effects in `map`/`filter`/`peek` need not match encounter order.
- Stateful stages like `sorted`/`distinct` or ordered `limit` may increase buffering/synchronization.
- `findAny()` can return different elements across runs.
- Short-circuiting may **touch more elements than the minimum** because parallel work has already been scheduled.

**Do not assume** that `parallel().limit(2)` will always invoke the predicate exactly twice, or that `peek` over elements will print in source order.

### 12.1. `forEach` and `forEachOrdered`

`forEach` is a terminal operation for side effects on each traversed element, but on a parallel stream the order may vary:

~~~java
Stream.of("a", "b", "c")
        .parallel()
        .forEach(System.out::println);
~~~

Output may differ from `a,b,c`. If encounter order is required:

~~~java
Stream.of("a", "b", "c")
        .parallel()
        .forEachOrdered(System.out::println);
~~~

`forEachOrdered` guarantees respecting encounter order **if the source has encounter order**; this may reduce parallel gains. Neither is an appropriate substitute for `collect` when the goal is producing new data for further processing.

### 12.2. Side Effects Should Be Stateless and Non-Interfering

A `Predicate`/`Function` passed to a Stream should be **non-interfering** (not modifying the source being traversed) and in most cases **stateless**.

Error-prone design:

~~~java
List<String> source = new ArrayList<>(
        Arrays.asList("a", "b", "c"));

// AVOID: modifying the source itself inside the pipeline.
// source.stream()
//       .peek(source::remove)
//       .count();
~~~

The example above is an anti-pattern. Some terminals or metadata can elide `peek`, making the code look "okay" in one run, while changing the terminal or data source exposes invalid behavior. Do not use side effects in intermediate operations for critical business logic.

Better:

~~~java
List<String> normalized = source.stream()
        .map(s -> s.toUpperCase(Locale.ROOT))
        .collect(Collectors.toList());
~~~

The pipeline creates a new collection without modifying the original collection. This is easier to test, easier to reason about, and offers better optimization potential.

## 13. Errors and When Exceptions Appear

Laziness also affects **when exceptions are thrown**. If a lambda inside an intermediate operation throws an exception while processing an element, the error typically occurs **when the pipeline evaluates that element**, rather than immediately when registering the lambda.

~~~java
Stream<Integer> pipeline = Stream.of("2", "bad", "4")
        .map(Integer::parseInt);

// Up to here, map has not parsed the strings yet.

// terminal needs values so it will hit "bad":
// List<Integer> values = pipeline.collect(Collectors.toList());
~~~

The commented section, if run, normally throws `NumberFormatException` when processing `"bad"` inside the terminal. However, do not conclude that every terminal definitely throws the error from `map`:

- Short-circuiting may **never reach** the offending element.
- Optimizations (like `count` on a source with known size) may **skip the mapper altogether** if it does not affect the result.
- Some exceptions from **invalid arguments to an intermediate method** or **argument expressions** can occur **immediately when building the pipeline**.

For example:

~~~java
// Can throw NullPointerException immediately upon calling filter
// because predicate must not be null:
// Stream.of("a").filter(null);
~~~

Therefore, when debugging errors, distinguish **pipeline configuration time** from **element-processing time**. Do not rely on side effects or the absence of an exception to claim a stage "has already run."

## 14. Complete Java Program: When Traversal Begins

Create the file **`LazyStreamTraversalDemo.java`**. The program uses Java 8-compatible Stream APIs and runs on JDK 17+. The illustrative outputs are chosen in a **sequential** context, with `List`/`Stream.of` sources having encounter order, to clearly inspect execution timing.

```java
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class LazyStreamTraversalDemo {

    public static void main(String[] args) {
        System.out.println("1. create");

        Stream<String> pipeline =
                Arrays.asList("java", "go", "kotlin", "js")
                      .stream()
                      .filter(s -> {
                          System.out.println("filter " + s);
                          return s.length() > 2;
                      })
                      .map(s -> {
                          System.out.println("map " + s);
                          return s.toUpperCase(Locale.ROOT);
                      });

        System.out.println("2. before collect");

        List<String> result =
                pipeline.collect(Collectors.toList());
        System.out.println("3. result " + result);

        System.out.println("4. short circuit");
        List<Integer> odds = Stream.of(1, 2, 3, 4, 5, 6)
                .filter(n -> {
                    System.out.println("test " + n);
                    return n % 2 != 0;
                })
                .limit(2)
                .collect(Collectors.toList());
        System.out.println("odds " + odds);

        System.out.println("5. anyMatch");
        boolean found = Stream.of(4, 7, 8, 9)
                .anyMatch(n -> {
                    System.out.println("checking " + n);
                    return n % 2 != 0;
                });
        System.out.println("found " + found);

        System.out.println("6. infinite limited");
        int sum = Stream.iterate(1, n -> n + 1)
                .limit(5)
                .mapToInt(Integer::intValue)
                .sum();
        System.out.println("sum " + sum);

        System.out.println("7. iterator");
        Iterator<String> it = Stream.of("a", "b")
                .map(s -> s.toUpperCase(Locale.ROOT))
                .iterator();
        System.out.println("next " + it.next());
        System.out.println("next " + it.next());

        System.out.println("8. new stream");
        System.out.println("count "
                + Stream.of("a", "bb", "ccc").count());
    }
}
```

Compile and run commands:

```bash
javac LazyStreamTraversalDemo.java
java LazyStreamTraversalDemo
```

**Program stdout:**

```text
1. create
2. before collect
filter java
map java
filter go
filter kotlin
map kotlin
filter js
3. result [JAVA, KOTLIN]
4. short circuit
test 1
test 2
test 3
odds [1, 3]
5. anyMatch
checking 4
checking 7
found true
6. infinite limited
sum 15
7. iterator
next A
next B
8. new stream
count 3
```

**Reading the output section by section:**

1. `1. create` appears before creating the pipeline. After this step, no `filter` or `map` logs appear.
2. `2. before collect` continues to appear without callback logs. This illustrates **building a pipeline does not traverse the source**.
3. When `collect` executes, each element passes through `filter`; matching elements proceed to `map`; finally `[JAVA, KOTLIN]` is created.
4. In `filter(...).limit(2)`, checking `1`, `2`, `3` suffices to obtain two odd numbers; it stops before `4`. Result `[1, 3]`.
5. `anyMatch` encounters the odd number `7` at the second element. The predicate need not inspect `8` or `9`; returns `true`.
6. `Stream.iterate` is an infinite source, but `limit(5)` creates a finite data portion for `sum` to return 15.
7. `iterator()` hands traversal control to the client; two `next()` calls return `A` then `B` respectively. There is no upfront collection of the whole result list.
8. `count()` on a new Stream returns 3. The example makes no assumption about which callbacks are invoked while counting; it cares only about the result.

The example includes logs in `filter` to teach sequential pipeline mechanics; placing side-effecting callbacks in real logic is discouraged. For callbacks that can be elided in optimizations—especially `peek` or `map` serving only a `count`—never rely on logs as guaranteed behavior.

## 15. Timing Table: Which Calls Actually Cause Traversal?

| Call | Traverses Source Elements Immediately? | Notes |
| --- | --- | --- |
| `list.stream()` | Normally not yet | Creates Stream from collection; standard sources are usually late-binding |
| `Stream.of(value)` | Does not traverse pipeline | But argument expressions have already been evaluated |
| `Stream.generate(supplier)` | Does not call generator just by creating Stream | Supplier is invoked when elements are needed |
| `stream.filter(predicate)` | **No** | Lazy intermediate |
| `stream.map(mapper)` | **No** | Lazy intermediate |
| `stream.sorted()` | **No** | Lazy intermediate, but during traversal may buffer whole source |
| `stream.limit(n)` | **No** | Short-circuiting intermediate |
| `stream.collect(...)` | Starts requesting result | Usually traverses needed elements |
| `stream.findFirst()` | Starts requesting result | Can stop early |
| `stream.anyMatch(...)` | Starts requesting result | Can stop early |
| `stream.count()` | **May not need traversal** | Uses source size/metadata if valid |
| `stream.iterator()` | **Not eager in the usual terminal sense** | Client drives iterator traversal |
| `stream.spliterator()` | **Not eager in the usual terminal sense** | Client drives spliterator traversal |
| `Files.lines(path)` | May open resource upon creation | Must close after use |
| `stream.close()` | Not an element-processing terminal | Releases resources/runs close handlers per contract |

In the table, "not yet traversed" only means **not yet processing source elements along the pipeline**. It does not negate that argument expressions, source factories, validation, or resource creation may run immediately.

## 16. Common Misconceptions

### Misconception 1: "`map()` runs immediately when called"

False. `map` creates an intermediate stage. The callback is evaluated when an element actually needs processing, and might not run at all in pipelines where the implementation can optimize the stage away.

### Misconception 2: "Calling a terminal always traverses the entire source"

False. `findFirst`, `anyMatch`, `limit`, and many short-circuit situations stop early. `count` can even return a result from metadata without traversing.

### Misconception 3: "Lazy means zero CPU/memory cost when the pipeline runs"

False. `sorted`/`distinct` are lazy intermediates yet can require processing and storing many elements **after traversal starts**. Laziness does not mean zero cost or automatic optimization of every case.

### Misconception 4: "`peek()` is guaranteed to print every element"

False. `peek` is an intermediate; when a terminal can compute its result by skipping traversal, side effects may not run. Do not use `peek` for mandatory logging, auditing, database writes, or updating business counters.

### Misconception 5: "A Stream is always an in-memory list"

False. A Stream can represent an infinite generator or lines from a file. It is a **computation/traversal model**, not a collection storing all elements.

### Misconception 6: "A lazy Stream can be used over and over again"

False. Even if callbacks have not executed yet, a Stream is not designed as a collection that can be rewound or branched arbitrarily. Create a new Stream from the source when another pass is needed.

### Misconception 7: "`iterator()` is not a terminal"

Inaccurate. `iterator()` and `spliterator()` belong to **terminal escape-hatch operations**, differing from many other terminals because traversal can be driven by the client after the method returns.

### Misconception 8: "`Files.lines` is lazy so it does not need closing"

False. Creating the source may open a resource, and a terminal does not guarantee closing it. Use `try-with-resources` for I/O-backed Streams.

### Misconception 9: "You can freely swap the order of `limit` and `filter`"

False. `filter(...).limit(2)` takes the first two matching elements; `limit(2).filter(...)` filters only the first two source elements. Both results and inspected elements can differ.

### Misconception 10: "`parallel` still runs predicates in print order"

False. Parallel streams are still lazy before the terminal, but callback execution order and threads used are not an encounter-order contract like sequential logs. Use terminals with explicit ordering semantics when genuinely needed.

### Misconception 11: "The source collection cannot change once `stream()` is called"

Not true in general. Many standard sources are late-binding and can reflect changes made prior to the terminal operation. However, **do not** take that as permission to modify the source while the pipeline is traversing.

### Misconception 12: "Seeing no exception means the mapper has no bugs"

Not certain. The mapper might not have been called yet or might have been optimized away, especially when the terminal does not need the transformed values. Tests must pick a terminal that actually uses the mapper's results, not just call `count()`.

## 17. Designing Understandable and Safe Pipelines

When writing data-processing code with Streams, follow this sequence:

1. **Define the target result** before picking a terminal: collect into a collection, sum, count, find an element, or cause an effect.
2. **Create a source** suited to finiteness/infiniteness and required resource management.
3. **Keep intermediate operations pure transformations** if possible: do not modify the source, do not depend on external mutable variables.
4. **Place stages in semantically accurate order**: `filter` before or after `limit` can alter results; `sorted` before `limit` can incur heavy cost.
5. **Choose short-circuiting when only part of the result is needed**: `findFirst`, `anyMatch`, `limit` instead of automatically collecting everything into a List.
6. **Avoid critical logic in `peek`**: optimizations can elide callbacks.
7. **Do not assume callback invocation counts**: focus on verifying resulting values, especially with `parallel`/`count`.
8. **Create a new Stream for each consumption pass** if the source permits; do not reuse a Stream that already has intermediate or terminal operations attached.
9. **Close I/O sources** in `try-with-resources`; do not expect laziness to manage resource lifetimes.
10. **Test empty sources, long sources, mapper errors, short-circuiting, and ordering** to avoid relying on accidental runtime behavior.
11. **Benchmark performance with real data**: stateful stages can cause buffering; parallelism is not automatically faster.
12. **Use version-appropriate APIs**: `filter/map/limit/collect/findFirst` since Java 8; `takeWhile/dropWhile` require Java 9+; `Stream.toList()` is Java 16+.

### 17.1. When Should a `for`-Loop Be Used Instead of a Stream?

Streams fit well when the model is **filter → transform → aggregate** with pure functions. A loop can be more readable when business logic relies on multiple sequentially updated states, complex `break`/`continue` branches, or step-by-step resource control. Do not turn every loop into a Stream merely for "modern syntax."

Conversely, do not reject Streams due to the misconception that every intermediate stage allocates a temporary collection. Stateless stages can fuse into a single pass, reducing unnecessary work.

## 18. Self-Check

1. With `stream.filter(p).map(f)` and no terminal called yet, have predicate `p` and mapper `f` processed the source elements?
2. Why can `filter` and `map` often run interleaved per element instead of requiring two full loops?
3. Is `findFirst()` allowed to stop before inspecting the entire source? When does a preceding `sorted()` sharply increase cost?
4. Does `Stream.iterate(0,n->n+1).limit(5).count()` always invoke the mapper or `next` function the exact number of times you guess?
5. Why is `stream.peek(log).count()` not a reliable mandatory logging mechanism?
6. Why is `iterator()` classified as terminal yet still allows the client to traverse afterward?
7. If the source is a `List` and you want to run two independent computations, should you reuse the same Stream twice or create two new Streams?
8. What is the difference between `filter(even).limit(2)` and `limit(2).filter(even)`?
9. What resource might `Files.lines(path)` create immediately when the factory is called? When must it be closed?
10. With an infinite source and a `sorted` stage before `limit`, what prevents the program from terminating?
11. If the source has encounter order, does `parallel().forEach(...)` guarantee printing in that order?
12. Why is mutating an `ArrayList` from inside a Stream callback unsafe behavior?
13. If `count()` returns the correct size while `map` did not run, is that a bug or valid behavior?
14. When does `Stream.generate` invoke its `Supplier` compared to evaluating an expression passed to `Stream.of(...)`?
15. Why does "lazy" not mean "no side effects can happen while building the pipeline"?

**Conclusion:** Java Stream intermediate operations are **lazy**: they construct a computation plan without immediately traversing source elements. A terminal operation is normally the **trigger point requesting a result**, though traversal can stop early, buffer at stateful stages, or be optimized away completely. The two escape hatches `iterator()` and `spliterator()` uniquely allow the client to control when elements are pulled. Writing effective pipelines requires understanding **when data is actually requested, stage ordering, short-circuiting potential, single-use constraints, and resource management**—not just memorizing "Streams run at the terminal."

## Authoritative References

- Java SE 26, **`java.util.stream` package summary** — laziness, sources, intermediate/terminal, stateful, short-circuiting, non-interference, side effects: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html
- Java SE 26, **`Stream` API** — terminal operations, `count()` optimization, and stream reuse: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html
- Java SE 26, **`BaseStream` API** — `iterator()`, `spliterator()`, and `close()`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/BaseStream.html
- Java SE 26, **`Files.lines` API** — I/O resources and close requirements: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#lines(java.nio.file.Path)

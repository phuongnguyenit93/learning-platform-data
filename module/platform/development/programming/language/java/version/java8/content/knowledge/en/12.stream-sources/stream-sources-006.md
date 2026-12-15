# Stream.concat and Concatenating Sources in Java

## 1. Goal: Concatenating Stream Sources Without Creating an Intermediate List

When processing data with the Java Stream API, we often have **two sources** to feed into the same pipeline: old and new records, results from two collections, two file sources, or two groups of events. Since Java 8, `java.util.stream.Stream` provides the static method:

```java
static <T> Stream<T> concat(
        Stream<? extends T> a,
        Stream<? extends T> b)
```

`Stream.concat(a, b)` creates a **lazily concatenated Stream**. Logically, elements from `a` appear **before** elements from `b`. If **both** input Streams have an encounter order, the resulting Stream is also **ordered**. If **at least one** input is in parallel mode, the resulting Stream is in parallel mode. When the resulting Stream is closed, close handlers of **both** inputs are invoked.

Basic example:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

List<String> before = Arrays.asList("A", "B");
List<String> after  = Arrays.asList("C", "D");

List<String> combined = Stream.concat(
        before.stream(),
        after.stream()
).collect(Collectors.toList());

System.out.println(combined); // [A, B, C, D]
```

`Stream.concat` only builds **a combined Stream**. It does not join two `List`s by appending elements from `after` into `before`. The source collections remain untouched unless your callbacks mutate them. Only `collect` creates the resulting List.

**Four things to remember immediately:**

1. **Concatenates, does not merge/sort:** `concat` joins two element sequences end-to-end; it does not sort, deduplicate, or match elements with identical keys.
2. **Lazy traversal:** creating the resulting Stream does not mean processing all elements immediately.
3. **Single-use consumption:** the input Streams have been attached to the concatenation and must not be reused separately; nor can the resulting Stream run two independent terminal operations.
4. **Resource management:** `concat` combines close handlers, but calling `count`/`collect` does not automatically close the Stream; if a source is backed by I/O, design `try-with-resources` properly.

These rules from Java 8 remain valid on modern Java SE. This lesson does not need legacy libraries.

## 2. Visualizing: Source A, Source B, Concatenated Stream

```text
Stream A: [a1, a2, a3]
                    \
                     \ 
                    Stream.concat(A, B)
                     /
                    /
Stream B: [b1, b2]

Logical result with encounter order:
[a1, a2, a3, b1, b2]
```

Two layers of meaning must be kept separate:

- **Logical result order**: when both sources have an encounter order, elements of A precede B in the resulting sequence. This is the semantics of `concat`.
- **Actual callback execution order**: in a parallel pipeline, callbacks inside `map`, `filter`, or `peek` may be scheduled differently. Even with ordered sources, parallel `forEach` does not guarantee log print order.

Therefore, `concat` does not mean the JVM will always finish processing every element of A before starting any work related to B in every execution mode. **The order of values after concatenation** differs from **the execution order of side effects across stages**.

### 2.1. Behavior with an Empty Source

```java
List<String> result = Stream.concat(
        Stream.<String>empty(),
        Stream.of("X", "Y")
).collect(Collectors.toList());
// [X, Y]
```

Concatenating an empty Stream at the start does not alter the remaining element sequence. Likewise, concatenating an empty Stream at the end adds no new values.

`Stream.empty()` is a **valid Stream with zero elements**, unlike passing a `null` reference for an input argument.

### 2.2. Concatenation Inserts No Separator Element

```java
List<String> result = Stream.concat(
        Stream.of("A", "B"),
        Stream.of("C", "D")
).collect(Collectors.toList());
// [A, B, C, D], no separator inserted.
```

If a marker must be inserted between two sources, represent it explicitly as data:

```java
Stream<String> withMarker = Stream.concat(
        Stream.concat(Stream.of("A", "B"), Stream.of("|")),
        Stream.of("C", "D")
);
```

The example above joins three small sources validly. For **many** sources, avoid nesting `concat` into an overly deep tree; see the `flatMap` solution in Section 11.

## 3. Generic Signature and Type Inference

Signature:

```java
static <T> Stream<T> concat(
        Stream<? extends T> a,
        Stream<? extends T> b)
```

allows the two sources to have elements of compatible subtypes of a common target type `T`.

### 3.1. Two Streams of the Same Type

```java
Stream<String> names = Stream.concat(
        Stream.of("An", "Binh"),
        Stream.of("Chi")
);
```

`T` is inferred as `String`. This is the simplest case.

### 3.2. Two Streams with Different but Compatible Element Types

```java
Stream<Number> numbers = Stream.<Number>concat(
        Stream.of(1, 2),
        Stream.of(3.5, 4.5)
);

double sum = numbers.mapToDouble(Number::doubleValue)
        .sum(); // 11.0
```

`Stream<Integer>` and `Stream<Double>` can both be viewed via `Stream<? extends Number>`. `Stream.<Number>concat(...)` uses a **type witness** to specify that the resulting element type is `Number`.

This does not cast integers to doubles during concatenation. Element objects keep their runtime types, and `Number::doubleValue` reads each number uniformly to sum them.

### 3.3. Watch Out for Generic Invariance

`Stream<Integer>` is not a subtype of `Stream<Number>` under Java generics. Thus, `concat`'s `? extends T` signature is helpful: it accepts producer sources of subtypes. However, outputting `Stream<Number>` does not automatically convert all elements into a single concrete `Number` subclass at runtime.

If you genuinely need a uniform data representation, write an appropriate `map` instead of an unchecked cast.

### 3.4. Concatenating Streams Differs from Concatenating Two `Collection`s

Example:

```java
List<String> left = Arrays.asList("a", "b");
List<String> right = Arrays.asList("c");

Stream<String> combined = Stream.concat(
        left.stream(), right.stream());
```

`concat` accepts **Streams**, not `Collection`s directly:

```java
// DOES NOT COMPILE:
// Stream.concat(left, right);
```

If a List result is needed, call `collect` or `toList()` depending on your Java version. `Stream.toList()` exists since Java 16; Java 8-compatible examples in this lesson use `Collectors.toList()`.

## 4. `concat` Is Lazy, but Understand When Sources Are Bound

Current Javadoc describes `concat` as creating a **lazily concatenated stream**. That means elements are not traversed, mapped, or collected immediately when `concat` is called.

```java
Stream<String> joined = Stream.concat(
        Stream.of("a", "b").map(s -> {
            System.out.println("left map " + s);
            return s.toUpperCase();
        }),
        Stream.of("c").map(s -> {
            System.out.println("right map " + s);
            return s.toUpperCase();
        })
);

System.out.println("pipeline built");

List<String> firstTwo =
        joined.limit(2).collect(Collectors.toList());
```

In this **sequential, ordered** pipeline, two elements from the left source suffice to satisfy `limit(2)`. Thus it can finish without invoking the right source's mapper; callbacks inside the `map` stages do not run when merely constructing `joined`.

However, there is a detail more important than "lazy":

> Per the `Stream.concat` Javadoc, concatenation **binds each input stream to its source**.

This means `concat` acts on both input Streams to bind them to their sources; subsequent modifications to an input Stream's source **may not be reflected** in the concatenated result. Do not rely on traversal laziness as a guarantee that sources remain late-binding after calling `concat`.

### 4.1. Lazy Element Traversal Is Not Lazy Object Construction

```java
static String loadName() {
    System.out.println("load name");
    return "A";
}

Stream<String> joined = Stream.concat(
        Stream.of(loadName()),
        Stream.of("B")
);
```

This is an **illustrative snippet inside a class defining `loadName()`**. Java evaluates argument expressions before calling `Stream.of`. Therefore, `loadName()` runs **immediately while building the source**, before any terminal operation. `concat` does not make already-evaluated call arguments lazy.

To produce elements on demand, you can use a supplier source like `Stream.generate`, while keeping in mind such sources are typically **infinite** and need bounding when only a finite number is wanted.

### 4.2. Do Not Rely on Mutating the Source After Concatenation

```java
List<String> left = new ArrayList<>(
        Arrays.asList("A"));

Stream<String> leftStream = left.stream();
Stream<String> joined = Stream.concat(
        leftStream, Stream.of("B"));

left.add("C"); // Do not rely on C appearing in joined.
```

This snippet illustrates **what not to rely on**; do not run a terminal operation afterward and assert the output is always a fixed list across every source/implementation. Per the `concat` contract, input streams may already be bound to their sources at concatenation time; later mutations may not appear.

Solution when a fixed dataset is required: prepare an **explicit snapshot before creating Streams**, or build Streams **after** finishing collection updates.

### 4.3. Concatenating Does Not Mean Materializing

`Stream.concat(a,b)` creates a Stream representing the concatenation. It is not equivalent to executing:

```java
List<T> both = new ArrayList<>();
both.addAll(listA);
both.addAll(listB);
```

The snippet above is **Java pseudocode using generic `T`** in the context of existing variables; it creates a new collection by copying references. `concat` defers consuming elements until a terminal needs results, and can short-circuit without traversing entire sources.

## 5. Encounter Order: The A-Before-B Rule

Per the `Stream.concat` API, the resulting Stream is ordered **if both input Streams are ordered**.

With `List`:

```java
List<String> first = Arrays.asList("A1", "A2");
List<String> second = Arrays.asList("B1", "B2");

List<String> result = Stream.concat(
        first.stream(), second.stream())
    .collect(Collectors.toList());

// [A1, A2, B1, B2]
```

Source order is preserved by contract. Because `Collectors.toList()` preserves the encounter order of an ordered stream, the final values are deterministic.

### 5.1. What If One Input Is Unordered?

`HashSet` generally has no guaranteed encounter order:

```java
Set<String> set = new HashSet<>(
        Arrays.asList("X", "Y", "Z"));

Stream<String> left = set.stream();
Stream<String> right = Stream.of("A", "B");

Stream<String> combined = Stream.concat(left, right);
```

Because we cannot state that both sources are ordered, `combined` **has no ordered guarantee** from concatenation. Do not use output observed in a single run to assert the order of X/Y/Z or a fixed sorting rule.

When stable ordering is required, sort or pick an ordered collection first:

```java
List<String> stable = Stream.concat(
        set.stream().sorted(),
        Stream.of("A", "B")
).collect(Collectors.toList());

// If set contains X, Y, Z: [X, Y, Z, A, B].
```

`sorted` imposes order on the left branch. It may need to collect/buffer elements within the left branch, so it is not necessarily optimal for performance; however, when business logic demands order, this approach is unambiguous.

### 5.2. Parallel Mode Does Not Erase Encounter Order Semantics

```java
List<String> result = Stream.concat(
        Stream.of("A", "B").parallel(),
        Stream.of("C", "D")
).collect(Collectors.toList());

// [A, B, C, D]
```

The resulting Stream is in parallel mode because the left branch is parallel. Yet the **ordered result** still keeps A/B before C/D when the collector respects encounter order. What is not guaranteed is which callback runs on which thread, and when.

## 6. Parallel Mode of the Stream After Concatenation

The Javadoc states explicitly:

> The resulting stream is parallel if either of the input streams is parallel.

Decision table:

| A | B | `Stream.concat(A,B).isParallel()` |
| --- | --- | --- |
| Sequential | Sequential | `false` |
| Parallel | Sequential | `true` |
| Sequential | Parallel | `true` |
| Parallel | Parallel | `true` |

Observable via:

```java
boolean sequential = Stream.concat(
        Stream.of(1), Stream.of(2)
).isParallel(); // false

boolean parallel = Stream.concat(
        Stream.of(1).parallel(), Stream.of(2)
).isParallel(); // true
```

**Note:** parallel state is an execution mode, not a promise that the pipeline always uses multiple workers or runs faster. With two tiny sources, parallel overhead can far outweigh any benefit.

### 6.1. Switching Mode After Concatenation

```java
Stream<String> combined = Stream.concat(
        Stream.of("A").parallel(),
        Stream.of("B")
).sequential();

boolean mode = combined.isParallel(); // false
```

You can change the mode of the **resulting Stream** via `sequential()` or `parallel()`. However, the `concat` Javadoc notes that subsequent mode changes on the resulting Stream **are not guaranteed to propagate to the input streams**.

Therefore, do not rely on changing the mode of the resulting Stream to claim every individual input stream had its mode changed. For data correctness, focus on the final pipeline contract and avoid shared mutable state.

### 6.2. `forEach` vs. `forEachOrdered`

```java
Stream.concat(
        Stream.of("A", "B").parallel(),
        Stream.of("C", "D")
).forEach(System.out::println);
```

With a parallel Stream, `forEach` **does not guarantee print order**. Do not treat output from this snippet as fixed sample stdout.

If order is required:

```java
Stream.concat(
        Stream.of("A", "B").parallel(),
        Stream.of("C", "D")
).forEachOrdered(System.out::println);
```

Output in encounter order in this example:

```text
A
B
C
D
```

`forEachOrdered` contracts the order of terminal actions by encounter order; it **does not** mean all upstream intermediate callbacks execute sequentially or on the same thread.

## 7. Terminal Operations After `concat`

After concatenation, you can use ordinary intermediate and terminal operations of `Stream<T>`:

```java
List<String> names = Stream.concat(
        Stream.of("an", "binh"),
        Stream.of("chi", "duong")
)
.filter(s -> s.length() >= 3)
.map(s -> s.toUpperCase(Locale.ROOT))
.collect(Collectors.toList());

// [BINH, CHI, DUONG]
```

Concatenation merely builds a logical four-element source; `filter` and `map` remain lazy intermediate stages. `collect` actually requests the data.

### 7.1. `limit(n)`: Can Avoid Traversing Branch B

```java
List<Integer> firstThree = Stream.concat(
        Stream.of(1, 2, 3, 4),
        Stream.of(100, 200)
)
.limit(3)
.collect(Collectors.toList());

// [1, 2, 3]
```

In a sequential, ordered pipeline, only the first three elements from the left branch are needed. The right branch does not need to be traversed to produce this result. That can save CPU resources when the right branch has expensive transformations.

**Do not conclude, however, that the right branch had zero initialization cost.** `Stream.concat` already received both Stream arguments, so expressions constructing the right source and setup tasks may already have occurred when assembling the pipeline.

### 7.2. `skip(n)`: Skips the Head of Left Source Then Right Source

```java
List<Integer> tail = Stream.concat(
        Stream.of(1, 2, 3),
        Stream.of(4, 5)
)
.skip(4)
.collect(Collectors.toList());

// [5]
```

With two ordered sources, `skip(4)` skips the first four elements of the combined logical sequence `[1,2,3,4,5]`, not four elements separately from each source.

### 7.3. `findFirst()`: Favors A When A Has a Matching Element

```java
Optional<String> first = Stream.concat(
        Stream.of("A", "B"),
        Stream.of("C", "D")
).findFirst();

// Optional[A].
```

With ordered sources, `findFirst()` takes the first element of the concatenated sequence. If branch A is empty, the first element of branch B is the next candidate.

When adding `filter`:

```java
Optional<String> firstLong = Stream.concat(
        Stream.of("A", "BB"),
        Stream.of("CCC")
).filter(s -> s.length() > 1)
 .findFirst();

// Optional[BB].
```

Do not switch `findFirst` to `findAny` if business logic requires preferring the first element in concatenation order. `findAny` can return any matching element, especially in parallel.

### 7.4. `count()`: Counting Does Not Imply Running All Callbacks

```java
long count = Stream.concat(
        Stream.of(1, 2),
        Stream.of(3, 4, 5)
).count(); // 5
```

The `concat` Javadoc notes that binding sources enables optimizations when exact sizes of both inputs are known. `count()` can use metadata instead of traversing every element in some pipelines. Hence, never write business logic relying on `peek` or `map` definitely running when the terminal only needs the count.

```java
long n = Stream.concat(
        Stream.of("A", "B").peek(System.out::println),
        Stream.of("C")
).count();

// n == 3, but there is no guarantee "A", "B" are printed.
```

Optimizations eliding callbacks that do not affect the result are valid behavior. `peek` is primarily useful for debugging observation, **not mandatory auditing/logging**.

## 8. Concatenating Sources with Duplicates and Nulls

### 8.1. `concat` Does Not Deduplicate

```java
List<Integer> result = Stream.concat(
        Stream.of(1, 2, 2),
        Stream.of(2, 3)
).collect(Collectors.toList());

// [1, 2, 2, 2, 3]
```

If business logic wants unique values, that is a **separate** step:

```java
List<Integer> unique = Stream.concat(
        Stream.of(1, 2, 2),
        Stream.of(2, 3)
).distinct().collect(Collectors.toList());

// [1, 2, 3].
```

On ordered streams, `distinct()` keeps the earliest element in encounter order. Thus a duplicate from B does not replace an earlier occurrence from A. However, `distinct` can be a stateful operation requiring memory proportional to seen distinct values.

### 8.2. Null Elements vs. a Null Stream Argument

Sources can contain null elements:

```java
List<String> result = Stream.concat(
        Stream.of((String) null),
        Stream.of("ok")
).collect(Collectors.toList());

// [null, ok]
```

`concat` does not filter nulls automatically and does not verify whether elements satisfy a non-null contract. If a downstream mapper calls `s.length()` when `s == null`, a `NullPointerException` can occur.

If the application rejects null elements, filter explicitly:

```java
List<String> result = Stream.concat(
        Stream.of((String) null),
        Stream.of("ok")
).filter(Objects::nonNull)
 .collect(Collectors.toList());

// [ok].
```

By contrast, **the Stream arguments** to `concat` must be non-null:

```java
// INVALID at runtime: passing a null Stream.
// Stream.concat(Stream.of("A"), null);
```

This throws `NullPointerException`; it is not interpreted as concatenating with an empty Stream. If an input may be absent, define a policy converting it to `Stream.empty()` or returning an explicit error instead of silently ignoring it.

## 9. Stream Concatenation Does Not Mean String Concatenation

The word "concat" appears in both `String.concat(String)` and `Stream.concat(Stream, Stream)` with different types and outputs.

```java
String value = "A".concat("B"); // "AB"

Stream<String> values = Stream.concat(
        Stream.of("A"), Stream.of("B")
);
// Stream containing two elements "A" and "B".
```

If you want **a single String** built from multiple elements, use `Collectors.joining`:

```java
String joined = Stream.concat(
        Stream.of("A", "B"),
        Stream.of("C", "D")
).collect(Collectors.joining("-"));

// "A-B-C-D"
```

`Collectors.joining("-")` inserts the delimiter when **reducing Stream<String> into a String**, not at the `Stream.concat` step. Thus, do not confuse `concat` with `Collectors.joining` or `StringBuilder.append`.

## 10. Concatenating Two Primitive Streams

Java has three primitive stream variants in the Stream API:

```java
IntStream.concat(IntStream a, IntStream b)
LongStream.concat(LongStream a, LongStream b)
DoubleStream.concat(DoubleStream a, DoubleStream b)
```

They stay in primitive form to fit arithmetic pipelines:

```java
int sum = IntStream.concat(
        IntStream.of(1, 2, 3),
        IntStream.of(4, 5)
).sum(); // 15

long longSum = LongStream.concat(
        LongStream.of(1L, 2L),
        LongStream.of(3L)
).sum(); // 6

double doubleSum = DoubleStream.concat(
        DoubleStream.of(1.5, 2.5),
        DoubleStream.of(3.0)
).sum(); // 7.0
```

These APIs exist since Java 8 and remain in use. They share lazy concatenation semantics and corresponding ordered/parallel/close rules per the API documentation.

### 10.1. Do Not Pass `IntStream` Directly to `Stream.concat`

`IntStream` is not a `Stream<Integer>`. Therefore:

```java
// DOES NOT COMPILE:
// Stream.concat(IntStream.of(1), IntStream.of(2));
```

If both sources are primitive, choose `IntStream.concat`. If they must enter an object pipeline as `Stream<Integer>`, call `boxed()`:

```java
Stream<Integer> boxed = Stream.concat(
        IntStream.of(1, 2).boxed(),
        IntStream.of(3, 4).boxed()
);
```

Boxing has its own representation overhead; prefer primitive Streams when the goal is simple arithmetic.

### 10.2. Large Numeric Sources and Associativity

`IntStream.concat` does not automatically prove your `reduce` computation is safe for parallel execution. If callbacks use shared mutable state or a non-associative reduction, correctness can still break. General advice: use `sum`, `average`, `summaryStatistics`, or a well-contracted reduction when appropriate.

## 11. Concatenating More Than Two Streams: Why Consider `flatMap`?

`Stream.concat` accepts only **two Streams**. With three Streams, you can nest calls:

```java
Stream<String> a = Stream.of("A");
Stream<String> b = Stream.of("B");
Stream<String> c = Stream.of("C");

Stream<String> all =
        Stream.concat(Stream.concat(a, b), c);
```

With three small sources, this code is fine. However, if you write a loop concatenating a new Stream onto the previous result **thousands or tens of thousands of times**, the structure becomes very deep. The `Stream.concat` Javadoc warns of **deep call chains** and even `StackOverflowError` when accessing elements on a deeply nested `concat` Stream.

**Recommended approach when you have many sources:**

```java
Stream<String> all = Stream.of(
        Stream.of("A"),
        Stream.of("B"),
        Stream.of("C")
).flatMap(Function.identity());

List<String> result =
        all.collect(Collectors.toList());

// [A, B, C]
```

This is Java 8-compatible code. `Stream.of(s1, s2, s3)` creates a **Stream<Stream<String>>**, and `flatMap(Function.identity())` flattens the inner Streams into a single sequence of elements.

The `concat` Javadoc also cites `Stream.of(s1,s2,s3,s4).flatMap(s -> s)` as an option to combine multiple sources **without nested `concat` calls**.

### 11.1. Do Not Confuse a Stream of Streams with an Element Stream

```java
Stream<Stream<String>> nested = Stream.of(
        Stream.of("A"),
        Stream.of("B")
);
```

`nested` holds **two Stream objects**, not directly the two values `"A"`, `"B"`. If you immediately collect with `toList()`, the result will be a List of Streams, not List<String>.

Correct:

```java
List<String> values = Stream.of(
        Stream.of("A"),
        Stream.of("B")
).flatMap(Function.identity())
 .collect(Collectors.toList());

// [A, B].
```

### 11.2. Is Your Source Already a `List<List<T>>` or `List<Collection<T>>`?

When sources already live inside a collection, you usually do not need to create individual Streams by hand:

```java
List<List<String>> groups = Arrays.asList(
        Arrays.asList("a", "b"),
        Arrays.asList("c"),
        Arrays.asList("d", "e")
);

List<String> flattened = groups.stream()
        .flatMap(List::stream)
        .collect(Collectors.toList());

// [a, b, c, d, e].
```

Here `flatMap` matches the model: **each List in groups is a sub-source**, and we concatenate elements from those sources in group order. When `groups` is an ordered List and each group is ordered, a sequential pipeline gives cleanly ordered results.

### 11.3. Use `concat` or `flatMap`?

| Scenario | Common suitable approach |
| --- | --- |
| Exactly two clear Streams | `Stream.concat(a, b)` — simple, direct |
| Three small, fixed sources | A couple nested `concat` calls or `Stream.of(...).flatMap(...)` |
| Many Stream sources | `Stream.of(streams...).flatMap(Function.identity())` or a source supplying streams |
| Have `List<List<T>>` | `groups.stream().flatMap(List::stream)` |
| Concatenating primitive streams | `IntStream/LongStream/DoubleStream.concat` or corresponding `flatMapToInt` |
| Want to merge records by key, sort, or deduplicate | `concat` alone is insufficient; add suitable operations |
| Sources backed by I/O resources | Design explicit close/ownership before choosing an expression |

There is no rule that "flatMap is always faster than concat" or vice versa. With exactly two sources, `concat` is concise and has size-optimization opportunities. With many dynamic sources, avoiding deeply nested chains is an architectural reason more important than microbenchmarks.

## 12. Closing the Resulting Stream and Both Sources

This is one of the key behaviors of `concat` explicitly documented in the Javadoc:

> When the resulting stream is closed, the close handlers of **both input streams** are invoked.

Example:

```java
Stream<String> left = Stream.of("A")
        .onClose(() -> System.out.println("close left"));

Stream<String> right = Stream.of("B")
        .onClose(() -> System.out.println("close right"));

try (Stream<String> joined = Stream.concat(left, right)) {
    System.out.println(
            joined.collect(Collectors.joining(",")));
}
// Closing joined will trigger handlers of both left and right.
```

This snippet illustrates the closing mechanism; if you need strictly deterministic stdout, do not depend on a close-handler log order unless verified against the API contract itself. In the standalone runnable program later in this lesson, close verification collects labels and sorts them before printing.

### 12.1. A Terminal Operation Does Not Automatically Close the Stream

```java
Stream<String> left = Stream.of("A")
        .onClose(() -> System.out.println("closed"));

Stream<String> joined =
        Stream.concat(left, Stream.of("B"));

long count = joined.count(); // 2
// The "closed" handler does not automatically run just because count() finished.

joined.close(); // This is the actual close operation.
```

`close()` is distinct from terminal operations like `count()` or `collect()`. Having read all elements is not automatically equivalent to `close()`. With ordinary Collection/array sources, closing is usually unnecessary to release OS resources; with files/sockets/I/O, an explicit close policy is required.

### 12.2. `onClose` for Registering Cleanup

`BaseStream.onClose(Runnable)` registers a handler that runs when the Stream is closed. This is a lifecycle API, not a per-element intermediate operation.

```java
Stream<String> s = Stream.of("A")
        .onClose(() -> releaseSomeResource());
```

`releaseSomeResource()` here is a **hypothetical application method**, not part of Java SE; the snippet only illustrates the meaning of `onClose`. The handler runs when the Stream is closed, not once per traversed element.

Do not use `onClose` in place of `map`/`forEach`, or expect it to run automatically after every terminal operation.

### 12.3. Exceptions When Closing Multiple Sources

A close handler may throw an exception. The Stream API ensures all relevant close handlers are still executed; the first exception can be thrown and subsequent exceptions added as suppressed exceptions per contract. Do not silently swallow resource-closing exceptions in file-processing code.

With I/O, `try-with-resources` ensures closing even when a terminal operation throws during traversal. When handling both I/O and cleanup failures, inspect suppressed exceptions as well so diagnostic details are not lost.

## 13. Concatenating Two File Sources: Proper Resource Management

A common scenario is concatenating lines from two files. `Files.lines(path)` returns a `Stream<String>` backed by an I/O resource, so it must be closed after use.

Java 8-compatible method example:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

static List<String> readBoth(Path first, Path second)
        throws IOException {

    try (Stream<String> a =
                 Files.lines(first, StandardCharsets.UTF_8);
         Stream<String> b =
                 Files.lines(second, StandardCharsets.UTF_8);
         Stream<String> combined = Stream.concat(a, b)) {

        return combined.collect(Collectors.toList());
    }
}
```

This is **an illustrative method inside a class**, not a standalone runnable file. Sources `a` and `b` are managed with `try-with-resources`, and `combined` also closes in the same scope. When `combined.close()` runs, the close handlers of both input streams are called; closing `b`/`a` again via `try-with-resources` is idempotent per the `BaseStream.close()` contract.

Declaring the sources in the resource list guarantees that if **opening the second file fails**, the already-opened first resource is still closed per `try-with-resources` rules. This is safer than creating two `Files.lines` calls inline inside `Stream.concat(...)` without handling partial initialization:

```java
// Not recommended when both factories open resources:
// Stream<String> both = Stream.concat(
//         Files.lines(first), Files.lines(second));
```

If `Files.lines(second)` throws an exception after the first source was opened, you may lack a variable owning the first source for proper cleanup. Use explicit resource scoping as in the prior example.

### 13.1. `concat` Does Not Mean Reading File A Completely Before Opening File B

`Files.lines` may open the resource when the factory is called; both factories `a` and `b` run **before** `concat` and before the terminal traverses lines. What is guaranteed is the **logical sequence** of output elements when both sources are ordered: lines from file A precede lines from file B.

If you need "read file A, close A completely, and **only then open** file B," design sequential source logic separately instead of assuming `Stream.concat(Files.lines(a),Files.lines(b))` has that open/close sequence.

### 13.2. Stopping Early Does Not Exempt You from Closing

```java
try (Stream<String> a = Files.lines(first);
     Stream<String> b = Files.lines(second);
     Stream<String> both = Stream.concat(a, b)) {

    Optional<String> match = both.filter(s -> s.contains("ERROR"))
            .findFirst();
}
```

This snippet illustrates code inside a method with `Path first, second` and proper `IOException` handling. `findFirst()` may terminate before reading both files completely, yet both opened sources still need to be closed.

Note on character encoding: if `StandardCharsets.UTF_8` is omitted, the modern `Files.lines(Path)` overload defaults to UTF-8 per API. When systems use another encoding, specify the charset matching the data contract.

## 14. Concatenating Ordered Sources: Business Use-Case Examples

### 14.1. Historical Data Before Live Data

```java
List<String> history = Arrays.asList("H1", "H2");
List<String> live = Arrays.asList("L1", "L2");

List<String> events = Stream.concat(
        history.stream(),
        live.stream()
).collect(Collectors.toList());

// [H1, H2, L1, L2]
```

This is *append semantics*: historical events are placed before live events. However, it does not inspect timestamps. If `live` contains an event with an older timestamp than `history`, `concat` still follows source order and **does not merge chronologically**.

If a global timeline by timestamp is required, you must sort or use a merge algorithm with a comparator. That carries different costs and semantics.

### 14.2. Combining Primary and Fallback Data

```java
Stream<String> preferred = Stream.of("A", "B");
Stream<String> fallback = Stream.of("C");

List<String> results = Stream.concat(
        preferred, fallback)
        .collect(Collectors.toList());

// [A, B, C].
```

**Do not confuse with failover:** `concat` joins **both sources**; it does not mean "run fallback only if preferred has no results." If business logic truly needs "if A is empty then use B," check conditions explicitly and design a fallback that delays opening B when unnecessary.

You can combine `findFirst` with a secondary source in some cases to avoid traversing B, but **that does not guarantee B is never initialized**, since both Streams are constructed before calling `concat`.

### 14.3. Concatenating Paginated Results

```java
List<String> page1 = Arrays.asList("P1-A", "P1-B");
List<String> page2 = Arrays.asList("P2-A", "P2-B");

List<String> all = Stream.concat(
        page1.stream(),
        page2.stream()
).collect(Collectors.toList());
```

For a small number of pages already in memory, `concat` works well. For **many pages or network-loaded pages**, design a lazily loaded source with backpressure and explicit access limits; avoid deep `concat` trees or firing all requests upfront before processing.

### 14.4. Concatenating Sources While Deduplicating by Key

`distinct()` uses element `equals`/`hashCode`. If data consists of business records where "duplicate" is defined by `id`, use an explicit key-based strategy. There is no built-in `distinctByKey` parameter in the Java 8 Stream API. You can:

- Define `equals`/`hashCode` on a value object to reflect true business identity when appropriate.
- Use a collector building a `Map<Id,Record>` with an explicit merge policy.
- Use an explicit grouping or conflict-resolution step by id.

Do not alter a domain entity's `equals` just to make one `concat(...).distinct()` snippet behave as desired when doing so conflicts with system-wide semantics.

## 15. Consumption Timing and Stream Reuse Errors

A Stream is not a re-iterable Collection. Once input streams are passed into `Stream.concat(a,b)`, those input streams have joined a new pipeline, so they must not be used again as independent sources.

```java
Stream<String> a = Stream.of("A", "B");
Stream<String> b = Stream.of("C");

Stream<String> combined = Stream.concat(a, b);
long count = combined.count(); // 3

// INVALID under the single-use principle:
// long again = a.count();
// long twice = combined.count();
```

An implementation typically detects reuse and throws `IllegalStateException`, though the API does not guarantee all forms of misuse are detected uniformly. Do not treat an incidental successful call as proof the code is valid.

If you need two independent computations from two Collections, **create fresh Streams each time**:

```java
List<String> a = Arrays.asList("A", "B");
List<String> b = Arrays.asList("C");

long count = Stream.concat(a.stream(), b.stream()).count();

List<String> copy = Stream.concat(a.stream(), b.stream())
        .collect(Collectors.toList());
```

Here `a.stream()` and `b.stream()` are called again, producing **fresh Streams** from the source collections (assuming the collections remain in a valid state).

## 16. Infinite Streams When Concatenating: A Logic Trap

A Stream source can be infinite, such as `Stream.iterate` or `Stream.generate`. With logical A-before-B ordering, if A is infinite and unbounded, ordinary ordered sequential traversals will never reach B's elements:

```java
Stream<Long> infinite = Stream.iterate(0L, n -> n + 1);
Stream<Long> finite = Stream.of(100L, 200L);

// DO NOT RUN unbounded collect() on the following line:
// Stream.concat(infinite, finite)
//       .collect(Collectors.toList());
```

Because input A never ends, a terminal wanting all elements cannot complete normally.

### 16.1. Limit Branch A Before Concatenating

```java
List<Long> values = Stream.concat(
        Stream.iterate(0L, n -> n + 1).limit(3),
        Stream.of(100L, 200L)
).collect(Collectors.toList());

// [0, 1, 2, 100, 200].
```

`limit(3)` on **branch A** makes A finite, allowing the resulting Stream to reach B.

### 16.2. `limit` After concat Differs from `limit` on Branch A

```java
List<Long> first = Stream.concat(
        Stream.iterate(0L, n -> n + 1),
        Stream.of(100L)
).limit(3).collect(Collectors.toList());

// [0, 1, 2].
```

Here `limit(3)` applies to the **resulting Stream**, so only the first three elements of A appear and B is never reached. Both examples terminate, yet their business meanings differ.

Determine whether you want **N elements from the entire concatenated source** or **N elements from the first source followed by the second**. Never swap `limit` placement casually.

## 17. How Do `concat`, `flatMap`, `reduce`, and `collect` Differ?

| Tool | Mental model | When to use |
| --- | --- | --- |
| `Stream.concat(a,b)` | Joins two Streams into one sequence | Exactly two Streams, wanting logical order A then B |
| `Stream.of(s1,s2,...).flatMap(identity)` | Flattens a Stream of Streams | Many sources, avoiding deep nesting |
| `groups.stream().flatMap(Collection::stream)` | Flattens a Collection of Collections | Multiple groups already stored in a Collection |
| `collect(Collectors.toList())` | Materializes Stream into a result List | Need stored results |
| `collect(Collectors.joining(...))` | Joins string elements into one String | Output is a single text string |
| `reduce(...)` | Combines elements into one value via associative op | Sums, products, suitable aggregations |
| `sorted(comparator)` | Sorts elements | Need ordering by key/comparator |
| `distinct()` | Removes duplicate elements by equality | Need unique elements |
| `flatMap` with mapper yielding a Stream | One source element can emit multiple output elements | One-to-many expansion |

A common mistake is using `concat` when you actually need to **join** two datasets by key. `concat` merely lines elements up in sequence; it does not pair items, look up by key, or merge fields.

## 18. Common Mistakes and Fixes

### Mistake 1: Thinking `concat` Immediately Creates a New List

`Stream.concat` returns `Stream<T>`, not `List<T>`. When a list is needed, use a terminal `collect(Collectors.toList())` or `toList()` on supported JDKs.

### Mistake 2: Assuming `concat` Deduplicates or Sorts Automatically

It joins two sequences. If uniqueness or sorting is needed, add `distinct` or `sorted` according to semantics. Adding those stages can increase cost and forfeit lazy streaming benefits.

### Mistake 3: Using `Stream.of(a,b)` with Two Streams and Forgetting `flatMap`

`Stream.of(a,b)` creates `Stream<Stream<T>>`, not `Stream<T>`. Use `Stream.concat(a,b)` or `Stream.of(a,b).flatMap(Function.identity())`.

### Mistake 4: Concatenating Thousands of Streams via a Deeply Nested `concat` Chain

The Javadoc warns of deep call chains and `StackOverflowError` risk. For very many sources, use a Stream of Streams + `flatMap` or a suitable source design to avoid deep nesting.

### Mistake 5: Mutating the Source After `concat` and Expecting Updated Results

`concat` binds input streams to sources. Do not rely on mutating collections after concatenation as a way to update the resulting Stream; prepare data before creating the pipeline, or design a source with an explicit update contract.

### Mistake 6: Assuming `concat` Is Always Sequential

If **either** input is parallel, the result is parallel. Check `isParallel()` when it matters; switch mode on the resulting Stream if needed. Never treat mode as proof of thread count.

### Mistake 7: Believing Parallel `forEach` Preserves A-Before-B Order in Logs

Under parallel execution, `forEach` does not preserve encounter order. Use `forEachOrdered` if side effects require order, or gather results with an ordered collector.

### Mistake 8: Passing a Null Input Stream Expecting It to Act as Empty

`null` is not `Stream.empty()`. Never pass null to `concat`; define an explicit policy when a source is absent.

### Mistake 9: Reusing Input Streams or the Concatenated Stream

Streams are single-use. Once inputs are passed into concatenation, do not continue consuming the two input Streams as separate pipelines. Create fresh Streams when another computation is needed.

### Mistake 10: Assuming Terminal Operations Call `close()` Automatically

`count`, `collect`, and `findFirst` do not replace `close`. When sources are backed by files/sockets/I/O, use `try-with-resources` and manage resources even on short-circuit.

### Mistake 11: Closing the Resulting Stream While Expecting Inputs to Stay Open

Closing the resulting Stream invokes close handlers of both input streams. Do not share resource-backed input streams across multiple owners without defining clear lifecycle ownership.

### Mistake 12: Using `concat` with an Infinite Source A While Expecting to Reach B

If A is infinite, ordered sequential traversal never reaches B unless A is bounded. Put `limit` on branch A according to business meaning.

### Mistake 13: Expecting `peek` to Always Run Completely in `concat(...).count()`

`count` can use size metadata to optimize. Side effects inside intermediate stages are not a reliable auditing/logging contract.

### Mistake 14: Trying to Read File B "Only When Needed" While Creating `Files.lines(B)` Upfront

`Files.lines` can open the resource when the factory is invoked, even before data is traversed. `concat` receives two already-created Streams. If the goal is deferring **opening** B, design an explicit resource supplier/lazy source instead of relying solely on terminal short-circuiting.

### Mistake 15: Passing `IntStream` Directly to `Stream.concat`

Primitive streams use `IntStream.concat`, `LongStream.concat`, or `DoubleStream.concat`. If an object Stream is needed, call `boxed()`.

## 19. Complete Java Program: Concatenating Sources, Semantics, and Lifecycle

Create file **`ConcatSourcesDemo.java`**. The program uses only Java 8 APIs, compiles/runs with JDK 17+, and **does not depend on parallel worker scheduling** for deterministic stdout.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import java.util.stream.Stream;

public class ConcatSourcesDemo {

    public static void main(String[] args) {
        List<String> first = Arrays.asList("A", "B");
        List<String> second = Arrays.asList("C", "D");

        List<String> basic = Stream.concat(
                first.stream(), second.stream())
                .collect(Collectors.toList());
        System.out.println("Basic: " + basic);

        boolean parallel = Stream.concat(
                first.stream().parallel(), second.stream())
                .isParallel();
        System.out.println("Parallel mode: " + parallel);

        List<String> ordered = Stream.concat(
                first.parallelStream(), second.stream())
                .collect(Collectors.toList());
        System.out.println("Parallel ordered: " + ordered);

        System.out.println("Pipeline creation:");
        Stream<String> lazy = Stream.concat(
                Stream.of("a", "b").map(s -> {
                    System.out.println("left map " + s);
                    return s.toUpperCase(Locale.ROOT);
                }),
                Stream.of("c").map(s -> {
                    System.out.println("right map " + s);
                    return s.toUpperCase(Locale.ROOT);
                })
        );
        System.out.println("Before terminal:");
        List<String> two = lazy.limit(2)
                .collect(Collectors.toList());
        System.out.println("First two: " + two);

        List<Integer> unique = Stream.concat(
                Stream.of(1, 2, 2),
                Stream.of(2, 3))
                .distinct()
                .collect(Collectors.toList());
        System.out.println("Unique: " + unique);

        List<String> many = Stream.of(
                Stream.of("L"),
                Stream.of("M"),
                Stream.of("R"))
                .flatMap(Function.identity())
                .collect(Collectors.toList());
        System.out.println("Many sources: " + many);

        int primitiveSum = IntStream.concat(
                IntStream.of(1, 2),
                IntStream.of(3, 4))
                .sum();
        System.out.println("Primitive sum: " + primitiveSum);

        Optional<String> firstValue = Stream.concat(
                Stream.of("X", "Y"),
                Stream.of("Z")).findFirst();
        System.out.println("First value: " + firstValue.get());

        List<String> events = new ArrayList<>();
        Stream<String> left = Stream.of("left")
                .onClose(() -> events.add("left"));
        Stream<String> right = Stream.of("right")
                .onClose(() -> events.add("right"));

        try (Stream<String> combined =
                     Stream.concat(left, right)) {
            long count = combined.count();
            System.out.println("Before close events: "
                    + events.size());
            System.out.println("Close demo count: " + count);
        }

        Collections.sort(events);
        System.out.println("Close events: " + events);

        long count = Stream.concat(
                Stream.of("A", "B"),
                Stream.of("C")).count();
        System.out.println("Count: " + count);
    }
}
```

Compile/run:

```bash
javac ConcatSourcesDemo.java
java ConcatSourcesDemo
```

**Program stdout:**

```text
Basic: [A, B, C, D]
Parallel mode: true
Parallel ordered: [A, B, C, D]
Pipeline creation:
Before terminal:
left map a
left map b
First two: [A, B]
Unique: [1, 2, 3]
Many sources: [L, M, R]
Primitive sum: 10
First value: X
Before close events: 0
Close demo count: 2
Close events: [left, right]
Count: 3
```

### Program Explanation

1. **Basic**: concatenates two ordered List sources into `[A,B,C,D]`.
2. **Parallel mode**: left input is in parallel mode so the resulting Stream has `isParallel() == true`.
3. **Parallel ordered**: the collector result still preserves the encounter order of both Lists; no logs are emitted from callbacks in parallel pipelines.
4. **Pipeline creation**: merely creates `Stream.concat` and registers mappers; no `left map` or `right map` log appears before `Before terminal`.
5. **Short-circuit**: `limit(2)` on an ordered sequential Stream needs only two elements from the left branch; the right branch's mapper does not participate in fetching result elements.
6. **Unique**: `distinct` after concatenation removes duplicates and keeps the first occurrence on an ordered stream.
7. **Many sources**: `Stream.of(streams...).flatMap(Function.identity())` flattens three sources in order L, M, R without nested `concat` trees.
8. **Primitive sum**: `IntStream.concat` stays in a primitive pipeline, summing 1+2+3+4 = 10.
9. **First value**: `findFirst` takes X from the start of the left source in the ordered sequence.
10. **Lifecycle**: `count()` finishes without firing close handlers; `events.size() == 0` before leaving `try-with-resources`.
11. **Close both**: on exiting `try`, `combined.close()` invokes close handlers for both left and right. We sort the labels before printing so **we make no assumption about handler execution order** when the test only verifies both were invoked.
12. **Count**: `count()` on another source returns 3; the program does not rely on side-effect callbacks being called.

**QA note:** the example avoids printing `parallel forEach` order, thread names, or timings, as those values are not fixed by the Java Stream API. Compile-error and infinite-source examples from earlier sections are kept separate and excluded from this runnable file.

## 20. Testing When Using `concat` in Production

### 20.1. Testing Order and Values

Write tests for these cases:

- A has elements, B has elements.
- A is empty, B has elements.
- A has elements, B is empty.
- Both are empty.
- Overlapping elements between A and B.
- A source containing null if allowed by contract.
- Two sources with encounter order, and one unordered source.
- Sources with many elements and a short-circuiting pipeline.

Assert order only when **both sources and operations promise encounter order**. If a source is an unordered `HashSet`, tests should compare sets or sort outputs before comparing.

### 20.2. Testing Mode Without Testing Thread Count

If business logic needs to verify mode:

```java
boolean p = Stream.concat(
        Stream.of(1).parallel(), Stream.of(2)
).isParallel(); // true
```

Do not assert "exactly 4 workers" or "which ForkJoinPool runs the mapper," as those are not stable contracts of concatenation.

### 20.3. Testing Close on Both Sources

Use `onClose` or fake closeable resources to assert that when the **resulting Stream is closed**, cleanup of both sources occurs. Test terminal errors and resource-close errors separately. Never test only the happy-path terminal and assume all resources were cleaned up.

### 20.4. Testing Non-Reuse

If an API returns a concatenated Stream to a caller, explicitly document that **the caller owns, consumes, and closes the Stream**. Never simultaneously expose the two input streams externally for other parts of the application to consume again. If data reuse is needed, pass Collections, arrays, or a `Supplier<Stream<T>>` contracted to produce fresh sources.

### 20.5. Testing Source Count and Scalability

For two small sources, `concat` is simple. With thousands of sources, test chain depth, resource open duration, memory footprint, and cancellation/closing. Avoid writing:

```java
Stream<T> result = Stream.empty();
for (Stream<T> next : sources) {
    result = Stream.concat(result, next);
}
```

This is **illustrative generic code assuming `sources` exists**, not a standalone runnable file. It builds an increasingly deep concatenation chain. If the source list is large, prefer a stream supplying streams plus `flatMap`, or design an appropriate custom Spliterator when requirements demand it.

## 21. Quick Decision Table

| Need | Recommended solution | Warning |
| --- | --- | --- |
| Join A then B, both are Streams | `Stream.concat(a,b)` | Input streams are single-use |
| Join two Lists into one result List | `Stream.concat(a.stream(),b.stream()).collect(toList())` | Does not deep-copy elements |
| Concatenate primitive ints | `IntStream.concat(a,b)` | Avoid unnecessary boxing |
| Concatenate many Streams | `Stream.of(...).flatMap(identity)` | Manage source/lifecycle clearly |
| Concatenate multiple Collections in a List | `groups.stream().flatMap(Collection::stream)` | Do not assume unordered groups have order |
| Want unique elements | `concat(...).distinct()` | Equality, stateful/buffering |
| Want global sort | `concat(...).sorted(comparator)` | Must compare all relevant elements |
| Want only N elements of combined sequence | `concat(a,b).limit(n)` | May traverse only A |
| Want N elements of A followed by B | `concat(a.limit(n),b)` | Different semantics from limit after concat |
| Want a single text string | `concat(...).collect(joining(delimiter))` | Delimiter comes from collector |
| Want parallel processing | Use parallel input or `parallel()` on result when appropriate | Does not guarantee faster run or callback order |
| Two file sources | `Files.lines` + `try-with-resources` + `concat` | Open/close resources safely, even on errors |
| Want fallback if A is empty | Design explicit fallback condition | `concat` always takes both logical sources |
| Want merge by timestamp/key | Appropriate merge/sort/grouping algorithm | `concat` does not join by key |

## 22. Checklist Before Shipping Stream Concatenation Code

1. Are there **exactly two Streams** or many dynamic sources? With many sources, consider `flatMap`.
2. Do the sources have an **encounter order**? If so, do you need A-before-B order preserved?
3. Have any input Stream objects already been consumed earlier? Never reuse.
4. Did you pick the right **generic element type**? For primitives, consider `IntStream/LongStream/DoubleStream.concat`.
5. Could there be a **null Stream argument**? Handle via explicit policy; never treat null as empty.
6. Could there be **null elements**? Do downstream operations handle them properly?
7. Do you need **distinct/sorted/keyed join**? `concat` does not do those.
8. Is any source infinite? If so, can the pipeline ever reach source B's elements?
9. Is `limit` placed in the right spot per business logic: before or after concatenation?
10. Do you understand that `concat` **binds inputs to sources** and later source mutations may not show up in results?
11. Are I/O sources used? If so, are resources opened/closed safely even if opening source B or the terminal throws?
12. Is Stream ownership defined after concatenation? Who will consume and close it?
13. Is parallel mode needed? Have you avoided unsynchronized side effects and source interference?
14. Are you testing unstable stdout caused by parallel callbacks, thread scheduling, or close order?
15. Could size optimizations apply? Never rely on `peek` definitely running during `count`.
16. Are you building an overly deep `concat` tree? Avoid the `StackOverflowError` risk warned in the Javadoc.
17. If sources are mutable Collections, is data prepared before concatenation or properly snapshotted?
18. Have you tested empty sources, single-populated source, duplicates, short-circuiting, and resource failures?
19. What is the required Java source level? `Stream.concat`, primitive `concat`, `flatMap`, and `Collectors.toList` all exist since Java 8; `Stream.toList` is Java 16+.
20. Could a simpler loop or List copy express the logic more clearly? Never use Streams just to create complex syntax when the data model is simple.

## 23. Knowledge Self-Check

1. Does `Stream.concat(a,b)` return `List<T>` or `Stream<T>`?
2. When do elements in B appear after A in encounter order?
3. If A is sequential and B is parallel, what does `concat(a,b).isParallel()` return?
4. Why is `concat(a,b)` lazy yet modifying a source collection **after calling concat** might not be reflected in the result?
5. How does `Stream.concat(Stream.empty(), Stream.of("A"))` differ from `Stream.concat(null, Stream.of("A"))`?
6. Is `Stream.concat(Stream.of("A"),Stream.of("B")).count()` guaranteed to run every `peek` callback?
7. What element types does `Stream.of(streamA,streamB)` contain? What operation is needed to obtain `Stream<T>`?
8. Why can looping `result=Stream.concat(result,next)` thousands of times be dangerous?
9. Can `IntStream.of(1,2)` be passed directly into `Stream.concat`?
10. If A is an infinite unbounded Stream, can `concat(A,B).collect(toList())` terminate normally?
11. What is the difference between `concat(A.limit(3), B)` and `concat(A,B).limit(3)`?
12. If both input streams have `onClose` handlers, which handlers are affected when closing the concatenated Stream?
13. Does calling `collect` automatically close a file-backed Stream?
14. If opening file A succeeds but opening file B fails, how should `try-with-resources` be arranged to avoid leaking resource A?
15. Why can an ordered `collect(toList())` result have the right order even if callbacks run out of order in parallel?
16. Does `concat` automatically deduplicate elements across the two sources?
17. To merge two record sets by timestamp, is `concat` alone enough?
18. Why shouldn't you rely on `findAny` to prefer an element from source A?
19. Should two Streams passed into `concat` continue to be consumed separately?
20. When should you choose `flatMap` instead of `concat`?

**Conclusion:** `Stream.concat(a,b)` is the standard, direct tool for **joining two Streams** into one lazy sequence in Java. It preserves A-then-B semantics when sources have encounter order, puts the resulting Stream in parallel mode if either input is parallel, and propagates close responsibility to both sources. However, `concat` also **binds inputs to sources**, accepts only two Streams, does not automatically deduplicate/sort/key-join, and does not turn I/O sources into self-closing resources after terminal operations. For two clear sources, use `concat`; for many sources, consider `Stream.of(streams...).flatMap(Function.identity())`; for resource-backed sources, always design verifiable ownership and closing.

## Standard References

- Java SE 25 API, **`java.util.stream.Stream.concat`** (lazy concatenation, ordered/parallel, close propagation, binding input sources, deep-concat warning): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html#concat(java.util.stream.Stream,java.util.stream.Stream)
- Java SE 25 API, **`java.util.stream.Stream`** (intermediate/terminal, `flatMap`, `count`, `collect`): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html
- Java SE 25 API, **`IntStream.concat`**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/IntStream.html#concat(java.util.stream.IntStream,java.util.stream.IntStream)
- Java SE 25 API, **`LongStream.concat`**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/LongStream.html#concat(java.util.stream.LongStream,java.util.stream.LongStream)
- Java SE 25 API, **`DoubleStream.concat`**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/DoubleStream.html#concat(java.util.stream.DoubleStream,java.util.stream.DoubleStream)
- Java SE 25 API, **`java.util.stream.BaseStream`** (single-use, close, onClose): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/BaseStream.html
- Java SE 25 API, **`Files.lines`** (I/O resources, UTF-8, close): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html#lines(java.nio.file.Path)
- Java SE 25, **`java.util.stream` package summary** (pipeline, ordering, parallel, stateless callbacks): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html

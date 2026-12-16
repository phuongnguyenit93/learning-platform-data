# limit, skip, takeWhile, and dropWhile in Sequence Processing

When processing a sequence of data with the **Java Stream API**, we often do not need all elements. A page of results shows only 20 records; a log reader needs to skip already-processed events; an ascending stream of numbers only needs values below a threshold; an algorithm wants to discard an invalid opening segment and process everything that follows.

Four intermediate operations are especially useful in these cases: **`limit`, `skip`, `takeWhile`, and `dropWhile`**. All four transform an element stream, yet they **do not share the same meaning**:

- `limit(n)` takes at most **the first `n` elements**.
- `skip(n)` drops **the first `n` elements**, keeping the rest.
- `takeWhile(predicate)` takes the **contiguous prefix** matching the condition and stops where the condition ceases to hold, on ordered streams.
- `dropWhile(predicate)` drops the **contiguous prefix** matching the condition and keeps everything afterward, on ordered streams.

The distinction between **“take/drop by count”** and **“take/drop by a condition-matching prefix”** is central to this lesson. Mistaking `takeWhile` for `filter`, or applying `dropWhile` to an unordered source, can cause a program to return a completely unintended result set even though it compiles cleanly.

This lesson belongs to the **Stream API** chapter of the **FUNCTIONAL_PROGRAMMING** module. We connect the semantics of these four operations to **functional data transformation**, **lazy evaluation**, **pure functions**, **side-effect observation order**, composition laws, and trade-offs when optimizing Java Streams in real systems.

Examples use **Java 17**. `limit`/`skip` exist since Java 8; `takeWhile`/`dropWhile` were added in **Java 9**. Examples using `Stream.toList()` require Java 16 or later. Each snippet illustrates a focused point; when combining into one Java file, place `import` statements and class/method scopes appropriately.

## 1. A Stream Is a Computation with a Source, Intermediate Steps, and a Consumption Point

A Stream pipeline typically consists of:

~~~text
Data source
    │
    ▼
filter / map / limit / skip / takeWhile / dropWhile
    │
    ▼
Terminal operation: toList / count / sum / findFirst ...
    │
    ▼
Result value
~~~

Example:

~~~java
import java.util.List;

class FirstFourSquares {
    static List<Integer> run() {
        return List.of(1, 2, 3, 4, 5, 6, 7).stream()
            .map(n -> n * n)
            .limit(4)
            .toList();
    }
}

// Result: [1, 4, 9, 16]
~~~

`map` and `limit` are **intermediate operations**: they build the pipeline without automatically pulling all elements to produce a list. `toList()` is a **terminal operation**: it requests elements to construct the result.

Most Stream intermediate operations are **lazily evaluated**: callback work happens when the terminal operation needs data. Thus, “how many elements does the pipeline process?” depends not only on the source, but also on **the operation at the end**, stage order, and whether the stream has an encounter order.

### What Is Encounter Order?

**Encounter order** is the order a source or pipeline specifies for elements:

~~~java
import java.util.List;

List<Integer> numbers = List.of(5, 1, 8, 2);
List<Integer> result = numbers.stream().toList();

System.out.println(result); // [5, 1, 8, 2]
~~~

A Stream created from a `List` generally has encounter order matching element positions. A Stream created from a source like `HashSet` does not guarantee a list-like encounter order. Operations processing a **prefix** must heed this: **“beginning of the sequence” has stable meaning only when the source/pipeline defines a suitable order**.

## 2. limit(n): Taking at Most the First n Elements

`limit(long maxSize)` returns a Stream containing **at most the first `maxSize` elements** of an ordered stream:

~~~java
import java.util.List;

class LimitExamples {
    static void demo() {
        List<Integer> values = List.of(10, 20, 30, 40, 50);

        System.out.println(values.stream().limit(3).toList());
        // [10, 20, 30]

        System.out.println(values.stream().limit(20).toList());
        // [10, 20, 30, 40, 50]

        System.out.println(values.stream().limit(0).toList());
        // []
    }
}
~~~

Key points:

1. `limit(3)` does not invent elements if the source has only two elements: the result has **at most three**, not always exactly three.
2. `limit(0)` produces an empty result stream.
3. `limit(-1)` is invalid and throws `IllegalArgumentException`.
4. With an **ordered stream**, the result is the **prefix in encounter order**. With an **unordered stream**, rely only on the element count limit, not on the identity of the “first three elements”.

~~~java
import java.util.stream.IntStream;

class LimitPrimitive {
    static void demo() {
        int[] selected = IntStream.rangeClosed(1, 10)
            .limit(4)
            .toArray();

        System.out.println(java.util.Arrays.toString(selected));
        // [1, 2, 3, 4]
    }
}
~~~

`limit` works across `Stream<T>`, `IntStream`, `LongStream`, and `DoubleStream`; it does not force boxing primitives into wrappers.

### limit Is a Short-Circuiting Intermediate Operation

When needing just five elements from a very long source, `limit(5)` can avoid **consuming the entire source**. In Stream API terminology, `limit` is a **stateful short-circuiting intermediate operation**.

This **does not guarantee** upstream callbacks will be called **exactly five times** in every pipeline: implementations may optimize, elements can be dropped by `filter`, sized sources can enable strong optimizations, and parallel pipelines may evaluate more elements than needed and discard extras. Trust **results and the Stream contract**, never invocation counts of side-effecting callbacks.

## 3. skip(n): Discarding the First n Elements

`skip(long n)` discards **the first `n` elements** of an ordered stream, then passes remaining elements downstream.

~~~java
import java.util.List;

class SkipExamples {
    static void demo() {
        List<String> stages = List.of(
            "draft", "review", "approved", "released"
        );

        System.out.println(stages.stream().skip(2).toList());
        // [approved, released]

        System.out.println(stages.stream().skip(0).toList());
        // [draft, review, approved, released]

        System.out.println(stages.stream().skip(100).toList());
        // []
    }
}
~~~

Like `limit`, a negative argument is invalid:

~~~java
import java.util.stream.Stream;

try {
    Stream.of(1, 2, 3).skip(-2);
} catch (IllegalArgumentException ex) {
    System.out.println("Number of elements to skip must be non-negative");
}
~~~

**“Skipping” does not mean “removing from the source”.** On an immutable list or ordinary array, `skip` only specifies which part of the pipeline flows forward; it does not mutate the input collection.

~~~java
import java.util.List;

List<Integer> original = List.of(1, 2, 3, 4);
List<Integer> suffix = original.stream().skip(2).toList();

System.out.println(suffix);   // [3, 4]
System.out.println(original); // [1, 2, 3, 4]
~~~

### skip Is Not a Content-Based Search

`skip(2)` discards two elements regardless of their **values**. If the intent is “skip all leading negative numbers”, you need a prefix condition, not a fixed count. We will use `dropWhile` for that need in Section 6.

## 4. Combining skip and limit to Build a Result Page

A simple application of the two operations is paginating an ordered sequence:

~~~java
import java.util.List;

class PagingExample {
    static void demo() {
        List<String> codes = List.of(
            "A", "B", "C", "D", "E", "F", "G", "H"
        );

        List<String> page = codes.stream()
            .skip(3)
            .limit(3)
            .toList();

        System.out.println(page); // [D, E, F]
    }
}
~~~

With a **0-based page index**:

\[
\operatorname{offset} = \operatorname{pageIndex}\times \operatorname{pageSize}
\]

Then:

\[
\operatorname{page}(source)
= source.\operatorname{skip}(offset).\operatorname{limit}(pageSize)
\]

A named function helps validate parameters:

~~~java
import java.util.List;

class Paging {
    static <T> List<T> page(
        List<T> items,
        long pageIndex,
        long pageSize
    ) {
        if (pageIndex < 0 || pageSize <= 0) {
            throw new IllegalArgumentException(
                "pageIndex >= 0 and pageSize > 0 are required"
            );
        }

        long offset = Math.multiplyExact(pageIndex, pageSize);

        return items.stream()
            .skip(offset)
            .limit(pageSize)
            .toList();
    }

    static void demo() {
        List<Integer> values = List.of(0, 1, 2, 3, 4, 5, 6);
        System.out.println(page(values, 0, 3)); // [0, 1, 2]
        System.out.println(page(values, 1, 3)); // [3, 4, 5]
        System.out.println(page(values, 2, 3)); // [6]
    }
}
~~~

`Math.multiplyExact` detects `long` overflow; if the product exceeds range, it throws `ArithmeticException`, which should be mapped to an appropriate input error at API boundaries. `pageSize` may also need a **maximum cap** to prevent overly large responses.

### Pagination Must Rely on a Stable Order

If the dataset has no deterministic order, “page 2” has no stable meaning. If the source changes between requests, offset pagination can also **miss or duplicate elements** even when Stream processes each snapshot accurately.

For instance, if a new element is inserted at the front between loading page 1 and page 2, offsets of older elements shift. You need **snapshots, consistent sort keys, or cursor/keyset pagination** if the application requires stable cross-request pagination.

**Important:** `list.stream().skip(...).limit(...)` slices data **already in memory**. If records live in a database, consider pushing pagination and sorting into the query; loading millions of rows only to `skip` in Java is not optimal I/O.

## 5. takeWhile(predicate): Taking a Contiguous Prefix

`takeWhile` was added in **Java 9**. On an **ordered stream**, it returns the **longest prefix** of consecutive elements from the start satisfying `predicate`. Upon encountering the first element **not matching**, that element and all subsequent elements **are excluded from the result**.

~~~java
import java.util.List;

class TakeWhileExample {
    static void demo() {
        List<Integer> samples = List.of(1, 2, 3, 9, 4, 5);

        System.out.println(
            samples.stream().takeWhile(n -> n < 6).toList()
        );
        // [1, 2, 3]
    }
}
~~~

Element `9` fails `n < 6`. Even though later elements `4` and `5` still satisfy the condition, `takeWhile` **does not include them**.

### Prefix, Not All Valid Elements

Difference from `filter`:

~~~java
import java.util.List;

List<Integer> values = List.of(1, 2, 3, 9, 4, 5);

List<Integer> prefix = values.stream()
    .takeWhile(n -> n < 6)
    .toList();

List<Integer> selected = values.stream()
    .filter(n -> n < 6)
    .toList();

System.out.println(prefix);   // [1, 2, 3]
System.out.println(selected); // [1, 2, 3, 4, 5]
~~~

**`takeWhile` answers “how far from the start does the condition remain true?”**, whereas **`filter` answers “which elements anywhere in the stream satisfy the condition?”**.

### Three Boundary Cases

~~~java
import java.util.stream.IntStream;

System.out.println(
    IntStream.of(2, 3, 4).takeWhile(n -> n < 10)
        .boxed().toList()
); // [2, 3, 4]: all match.

System.out.println(
    IntStream.of(20, 3, 4).takeWhile(n -> n < 10)
        .boxed().toList()
); // []: the first element already fails.

System.out.println(
    IntStream.empty().takeWhile(n -> n < 10)
        .boxed().toList()
); // []: empty source.
~~~

`takeWhile` is a **stateful short-circuiting intermediate operation** in the Stream model. On ordered sources, it is useful when a predicate defines a **sequence boundary**.

## 6. dropWhile(predicate): Discarding a Contiguous Prefix

`dropWhile` also arrived in Java 9. On an **ordered stream**, it drops the **longest contiguous prefix** from the start matching the condition, then **keeps all remaining elements**, including later elements that match the condition again.

~~~java
import java.util.List;

class DropWhileExample {
    static void demo() {
        List<Integer> samples = List.of(1, 2, 3, 9, 4, 5);

        System.out.println(
            samples.stream().dropWhile(n -> n < 6).toList()
        );
        // [9, 4, 5]
    }
}
~~~

`dropWhile` drops `1,2,3`. When it reaches `9`, it **stops dropping by the condition**, and **does not individually drop later failing/matching elements**: every element from the switch point onward is retained, including `4` and `5`.

### Comparison with Negated filter

~~~java
import java.util.List;

List<Integer> data = List.of(1, 2, 3, 9, 4, 5);

System.out.println(
    data.stream().dropWhile(n -> n < 6).toList()
); // [9, 4, 5]

System.out.println(
    data.stream().filter(n -> n >= 6).toList()
); // [9]
~~~

`filter(n -> n >= 6)` removes **every element smaller than 6** anywhere in the stream, whereas `dropWhile(n -> n < 6)` drops only **the leading segment**.

### Three Boundary Cases

~~~java
import java.util.stream.IntStream;

System.out.println(
    IntStream.of(1, 2, 3).dropWhile(n -> n < 10)
        .boxed().toList()
); // []: drops the entire source.

System.out.println(
    IntStream.of(20, 1, 2).dropWhile(n -> n < 10)
        .boxed().toList()
); // [20, 1, 2]: the first element fails.

System.out.println(
    IntStream.empty().dropWhile(n -> n < 10)
        .boxed().toList()
); // []: empty source.
~~~

`dropWhile` is a **stateful intermediate operation**, but **should not be equated with `takeWhile`'s ability to short-circuit the whole pipeline**. It may still have to forward the entire tail when the terminal operation requests it, and on a source where every element matches, it must scan to see if any element ends the prefix.

## 7. takeWhile and dropWhile Split an Ordered Stream in Two

Given a fixed ordered sequence `xs` and a **pure, deterministic** predicate `p`, we can define:

\[
\begin{aligned}
\text{prefix} &= \operatorname{takeWhile}(p,\ xs)\\
\text{suffix} &= \operatorname{dropWhile}(p,\ xs)
\end{aligned}
\]

For a **finite** sequence:

\[
xs = \text{prefix}\mathbin{+\!\!+}\text{suffix}
\]

where `++` is list concatenation. The split point is **the first element not satisfying `p`**:

~~~text
           Ordered elements
     1 ── 2 ── 3 ── 9 ── 4 ── 5
     └───────┘    └───────────┘
      takeWhile       dropWhile
       n < 6           n < 6
~~~

Verification example in Java:

~~~java
import java.util.ArrayList;
import java.util.List;

class PrefixPartition {
    static void demo() {
        List<Integer> source = List.of(1, 2, 3, 9, 4, 5);

        List<Integer> prefix = source.stream()
            .takeWhile(n -> n < 6)
            .toList();

        List<Integer> suffix = source.stream()
            .dropWhile(n -> n < 6)
            .toList();

        List<Integer> reconstructed = new ArrayList<>(prefix);
        reconstructed.addAll(suffix);

        System.out.println(reconstructed.equals(source)); // true
    }
}
~~~

**Why call `source.stream()` twice?** A Stream object consumed by a terminal operation cannot be reused. To obtain both prefix and suffix via two independent operations, create **two fresh streams from the same data snapshot** or build a single-pass splitter with an explicit contract.

If the source is a mutating queue, a single-read connection, or a live event stream, do not assume two Stream creations observe **the exact same sequence**. The reconstruction property above requires **the same ordered sequence and the same deterministic predicate**.

### Which Condition Should Split the Sequence?

A common case is time-ordered data:

~~~text
08:00, 08:10, 08:30, 09:00, 09:05
                ↑
       Boundary 08:30
~~~

When records are sorted **ascending**, `takeWhile(time < 08:30)` captures records before the cutoff; `dropWhile(time < 08:30)` captures the segment starting from the cutoff. If the order is scrambled or late-arriving records exist, the result is no longer “all records before/after the cutoff” in the set sense.

## 8. filter and takeWhile Are Equivalent Only Under Matching Conditions

With **an ascending sequence by value** and predicate `n < bound`, all matching elements precede all non-matching elements. Then:

~~~java
import java.util.stream.IntStream;

int[] taken = IntStream.rangeClosed(1, 10)
    .takeWhile(n -> n < 6)
    .toArray();

int[] filtered = IntStream.rangeClosed(1, 10)
    .filter(n -> n < 6)
    .toArray();

System.out.println(java.util.Arrays.equals(taken, filtered));
// true: both [1, 2, 3, 4, 5]
~~~

However, **this is a property of the data and predicate**, not a general law of Streams. Example:

~~~java
import java.util.List;

List<Integer> unsorted = List.of(1, 2, 9, 3, 4);

System.out.println(
    unsorted.stream().takeWhile(n -> n < 6).toList()
); // [1, 2]

System.out.println(
    unsorted.stream().filter(n -> n < 6).toList()
); // [1, 2, 3, 4]
~~~

Use `takeWhile` when **a position-based cutoff is meaningful**. Use `filter` when wanting to **test each element independently**. If a collection guarantees no order yet requires filtering by condition, `filter` usually expresses the right intent.

### takeWhile Does Not Sort Data

`takeWhile(n -> n < 6)` does not mean “take everything under 6 and put them first”. It **only observes the sequence in its existing order**.

When the source is finite and ascending order is genuinely required, you can sort intentionally:

~~~java
import java.util.List;

List<Integer> selected = List.of(9, 2, 4, 1, 8).stream()
    .sorted()
    .takeWhile(n -> n < 6)
    .toList();

System.out.println(selected); // [1, 2, 4]
~~~

However, `sorted()` is a **stateful** operation that normally must collect data before emitting sorted results. On an infinite source, placing `sorted()` before `takeWhile` **can prevent the pipeline from producing any output**, because an arbitrary infinite sequence cannot be sorted globally.

## 9. Lazy Evaluation: Pipelines Do Not Run at Declaration Time

~~~java
import java.util.List;
import java.util.stream.Stream;

class LazyPipeline {
    static void demo() {
        List<String> trace = new java.util.ArrayList<>();

        Stream<Integer> pipeline = Stream.of(1, 2, 3, 4)
            .map(n -> {
                trace.add("map:" + n);
                return n * 2;
            })
            .limit(2);

        System.out.println(trace); // []

        List<Integer> result = pipeline.toList();

        System.out.println(result); // [2, 4]
        System.out.println(trace);  // Experimental observation; do not use as a business contract.
    }
}
~~~

Before `toList()`, the `map` callbacks have not run because the pipeline has no terminal operation yet. In a simple sequential pipeline with such a source, steps are typically pulled on demand by `limit(2)`. Yet **never rely on execution counts of effectful callbacks as a contract**: the Stream API allows optimizing stages, while stateful or parallel pipelines may evaluate differently.

`trace.add(...)` is a **side effect** solely for learning observation. In business code, `map` callbacks should only construct new values from inputs. If logging or event emission is mandatory, place it at an explicitly orchestrated I/O boundary.

### A Stream Is for One Consumption Pass Only

~~~java
import java.util.stream.Stream;

Stream<Integer> stream = Stream.of(1, 2, 3);
long count = stream.limit(2).count(); // 2

// Do not reuse the same stream:
// stream.skip(1).toList();
// Can throw IllegalStateException because the pipeline was already consumed.
~~~

If the source is a replayable `List` or array, create a **new** Stream for the next computation. If the source is a single-read resource, select a suitable pipeline or result-caching strategy before consuming.

## 10. Infinite Sequences: limit and takeWhile Produce Finite Results

A stream can have an **unbounded number of elements**. Java provides `Stream.iterate`, `IntStream.iterate`, and `Stream.generate` to describe such sources.

### limit Bounds by Count

~~~java
import java.util.stream.IntStream;

int[] firstFive = IntStream.iterate(1, n -> n + 1)
    .limit(5)
    .toArray();

System.out.println(java.util.Arrays.toString(firstFive));
// [1, 2, 3, 4, 5]
~~~

`iterate(1, n -> n + 1)` conceptually generates consecutive numbers with no source-imposed stop. `limit(5)` requests only what is needed for up to the first five elements.

### takeWhile Bounds by Value

~~~java
import java.util.stream.IntStream;

int[] beforeSix = IntStream.iterate(1, n -> n + 1)
    .takeWhile(n -> n < 6)
    .toArray();

System.out.println(java.util.Arrays.toString(beforeSix));
// [1, 2, 3, 4, 5]
~~~

Here the condition turns `false` at `6`, so prefix collection stops. **The condition must genuinely reach a stopping point on the sequence used** if the terminal operation is to complete.

### Java 9's Bounded iterate Can Also Be Used

~~~java
import java.util.stream.IntStream;

int[] bounded = IntStream.iterate(
    1,
    n -> n < 6,
    n -> n + 1
).toArray();

System.out.println(java.util.Arrays.toString(bounded));
// [1, 2, 3, 4, 5]
~~~

This three-argument overload directly describes **a finite source with a termination predicate**. `takeWhile` is useful when the source comes from elsewhere or the pipeline needs to slice conditionally at a specific stage.

### Watch Out for Overflow in Unbounded Sources

`IntStream.iterate(1, n -> n + 1)` uses 32-bit `int`; if run long enough, addition overflows. The small example above finishes well before that. For long business sequences, choose proper bounds and numeric types; a Stream being “infinite” does not turn `int` into unbounded mathematical integers.

## 11. dropWhile on an Infinite Source May Never Yield Elements

`dropWhile` must **find the first non-matching element** before forwarding elements downstream. On an ascending source, it can work usefully:

~~~java
import java.util.stream.IntStream;

int[] selected = IntStream.iterate(1, n -> n + 1)
    .dropWhile(n -> n < 100)
    .limit(3)
    .toArray();

System.out.println(java.util.Arrays.toString(selected));
// [100, 101, 102]
~~~

`dropWhile(n -> n < 100)` discards the first 99 elements, and `limit(3)` takes only three elements after the cutoff.

But there is a dangerous case:

~~~java
import java.util.stream.IntStream;

// Do not run in normal practice:
// IntStream.generate(() -> 1)
//     .dropWhile(n -> n == 1)
//     .limit(3)
//     .toArray();
~~~

The source endlessly produces `1`, every element matching the drop condition. `dropWhile` will **never find a first element to keep**, so a downstream `limit(3)` **cannot rescue** the pipeline to emit three elements.

Similarly:

~~~java
import java.util.stream.IntStream;

// Do not run: takeWhile is always true on an infinite source.
// IntStream.iterate(1, n -> n + 1)
//     .takeWhile(n -> true)
//     .count();
~~~

When designing Streams over potentially infinite sources, verify whether **the stopping condition is genuinely reachable**, and whether downstream operations can short-circuit. A terminal operation needing all data cannot return if the pipeline lacks a valid finite bound.

## 12. Operation Order Changes the Result

Stream composition is generally **not commutative**: placing `skip`, `limit`, `filter`, or `takeWhile` in different orders can alter the outcome.

### limit Then skip Differs from skip Then limit

~~~java
import java.util.stream.IntStream;

System.out.println(
    IntStream.rangeClosed(1, 8)
        .limit(4)
        .skip(2)
        .boxed().toList()
); // [3, 4]

System.out.println(
    IntStream.rangeClosed(1, 8)
        .skip(2)
        .limit(4)
        .boxed().toList()
); // [3, 4, 5, 6]
~~~

Interpretation:

- `limit(4).skip(2)`: first **cap at four elements**, then discard the first two of that group.
- `skip(2).limit(4)`: first skip the first two source elements, then **take the next four elements**.

For pagination, the second form `skip(offset).limit(size)` is normally the right intent.

### filter Then limit Differs from limit Then filter

~~~java
import java.util.stream.IntStream;

System.out.println(
    IntStream.rangeClosed(1, 10)
        .filter(n -> n % 2 == 0)
        .limit(3)
        .boxed().toList()
); // [2, 4, 6]

System.out.println(
    IntStream.rangeClosed(1, 10)
        .limit(3)
        .filter(n -> n % 2 == 0)
        .boxed().toList()
); // [2]
~~~

If the requirement is “**the first three even numbers**”, filter first then limit. If the requirement is “**among the first three elements, keep the even ones**”, limit first then filter.

### takeWhile Before map Differs from takeWhile After map

~~~java
import java.util.stream.IntStream;

int[] first = IntStream.of(1, 2, 3, 4)
    .takeWhile(n -> n < 3)
    .map(n -> n * 10)
    .toArray();

int[] second = IntStream.of(1, 2, 3, 4)
    .map(n -> n * 10)
    .takeWhile(n -> n < 30)
    .toArray();

System.out.println(java.util.Arrays.toString(first));  // [10, 20]
System.out.println(java.util.Arrays.toString(second)); // [10, 20]
~~~

Both yield the same result **because the predicate was adjusted consistently**. Keeping `n < 3` after `map(n -> n*10)` would yield an empty array. When reordering stages, examine **types, values, and monotonicity of the transformation**, not just code line positions.

### sorted Before takeWhile May Process the Entire Source

~~~java
import java.util.List;

List<Integer> ordered = List.of(5, 1, 4, 2, 9).stream()
    .sorted()
    .takeWhile(n -> n < 6)
    .toList();

System.out.println(ordered); // [1, 2, 4, 5]
~~~

The output looks like just four elements, yet to sort the finite source properly, `sorted` must generally inspect elements across the whole source. Do not estimate cost purely from “output count” while forgetting stages before the cutoff.

## 13. Ordered, Unordered, and Parallel: When Is a Prefix Meaningful?

Prefix operations rely on **encounter order**. A source can be ordered or unordered; calling `unordered()` also lets the pipeline **relax ordering constraints** where appropriate.

### Ordered Stream: The Prefix Is Well-Defined

~~~java
import java.util.List;

List<Integer> values = List.of(1, 2, 9, 3, 4);

System.out.println(
    values.stream().takeWhile(n -> n < 6).toList()
); // [1, 2]
~~~

Because `List` carries encounter order, `takeWhile` means “take up until `9`”.

### Unordered Stream: No Unique Prefix Is Guaranteed

On a stream **without encounter order**, the `takeWhile` spec permits selecting **any subset of elements matching the predicate**, rather than requiring a specific prefix. For `dropWhile`, the implementation may drop **any subset of matching elements**; non-matching elements must still be retained.

~~~java
import java.util.List;

List<Integer> values = List.of(1, 2, 9, 3, 4);

List<Integer> unspecifiedPrefix = values.stream()
    .unordered()
    .takeWhile(n -> n < 6)
    .toList();

// Do not predict exactly which elements will be chosen.
// Do not rely on the result above as "all elements before 9".
~~~

Do not assume that one run happening to return `[1,2]` means it will behave identically on every JDK, configuration, or run.

**When the problem requires a genuine prefix, keep an ordered stream.** When the problem only cares about some arbitrary elements and needs no order, `unordered()` can enable better optimization, provided you accept **positionally nondeterministic selection**.

### limit/skip on an Unordered Stream

~~~java
import java.util.List;

List<Integer> arbitraryThree = List.of(1, 2, 3, 4, 5)
    .parallelStream()
    .unordered()
    .limit(3)
    .toList();

System.out.println(arbitraryThree.size()); // 3
// Do not rely on this always being [1, 2, 3].
~~~

Here the element count is capped, while the identity/distribution of chosen elements follows no committed encounter order.

### Parallel Ordered Streams Can Be More Expensive

To take or drop an exact prefix in a **parallel ordered** pipeline, the runtime must preserve the meaning of leading elements in encounter order. That can incur **synchronization, buffering, or coordination between tasks**, especially for `takeWhile`/`dropWhile`.

If dropping encounter order still meets business rules, `unordered()` can sometimes improve performance. Never **discard ordering merely for speed** if the result feeds pagination, chronological log analysis, or any rule needing an exact sequence boundary.

## 14. Callbacks Must Be Non-Interfering and Avoid Shared State

The Stream API imposes vital requirements on callbacks: **non-interfering** (do not mutate the source while the pipeline traverses it) and typically **stateless** (do not depend on changing mutable state). When stopping conditions depend on a variable mutated inside a callback, prefix semantics become hard to reason about.

Pure predicate example:

~~~java
import java.util.function.IntPredicate;

IntPredicate beforeThreshold = n -> n < 100;
~~~

With the same `n` and fixed threshold, the predicate result is stable.

Example to avoid:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

AtomicInteger seen = new AtomicInteger();

// Do not use a stateful predicate like this to
// simulate limit(3).
int[] values = IntStream.rangeClosed(1, 10)
    .takeWhile(n -> seen.incrementAndGet() <= 3)
    .toArray();
~~~

In one specific sequential pipeline, you might observe a result resembling a count limit. Yet the predicate turned “does the value match?” into “which call number is this?”, depending on runtime execution. Under parallelism or pipeline optimization, predicate call count and order **cannot be treated as a contract**. To cap at three elements, use `limit(3)`.

### Do Not Modify the Source While Streaming

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> data = new ArrayList<>(List.of(1, 2, 3, 4));

// Do not do this:
// data.stream()
//     .filter(n -> {
//         data.remove(Integer.valueOf(n));
//         return n % 2 == 0;
//     })
//     .toList();
~~~

Mutating the source collection during traversal can cause `ConcurrentModificationException` or unexpected behavior. To transform data immutably, **produce a new result** and decide on source updates at a separate boundary.

### peek Is Only for Observation/Debugging, Not Mandatory Actions

~~~java
import java.util.stream.IntStream;

long count = IntStream.range(0, 100)
    .peek(n -> System.out.println("seen " + n))
    .count();
~~~

With a `SIZED` source and certain terminal operations like `count()`, Stream implementations can compute the count **without traversing and invoking every `peek`** when permitted by the result contract. Therefore, **never use `peek` for mandatory business logging, event emission, or reliable counter updates**.

Side effects inside `takeWhile`/`dropWhile` should likewise not be used as a counter of “how many elements were definitely read”. Separate **condition checking** from **executing effectful work**.

## 15. Practical Case: Slicing an Event Sequence by Time

Suppose we have log events sorted ascending by time. We want events inside **[startInclusive, endExclusive)**.

~~~java
import java.util.List;

record Event(long epochSeconds, String message) {}

class EventWindow {
    static List<Event> between(
        List<Event> eventsOrderedByTime,
        long startInclusive,
        long endExclusive
    ) {
        if (endExclusive < startInclusive) {
            throw new IllegalArgumentException("invalid interval");
        }

        return eventsOrderedByTime.stream()
            .dropWhile(e -> e.epochSeconds() < startInclusive)
            .takeWhile(e -> e.epochSeconds() < endExclusive)
            .toList();
    }

    static void demo() {
        List<Event> events = List.of(
            new Event(10, "boot"),
            new Event(20, "ready"),
            new Event(25, "connected"),
            new Event(40, "shutdown")
        );

        System.out.println(
            between(events, 20, 40).stream()
                .map(Event::message)
                .toList()
        );
        // [ready, connected]
    }
}
~~~

Explanation:

1. `dropWhile(e -> e.epochSeconds() < startInclusive)` discards events before the start boundary.
2. `takeWhile(e -> e.epochSeconds() < endExclusive)` keeps events from the start boundary up to just before the end boundary.
3. No logging or mutation happens inside callbacks; each transformation only reads values.

**Critical precondition:** `eventsOrderedByTime` must **actually have encounter order ascending by `epochSeconds`**. A variable name does not prove that. If a late event with a smaller timestamp arrives after the pipeline has seen an event past the end boundary, `takeWhile` will already have stopped and **will miss that late event**.

### What If the Data Is Unsorted?

If you just need “all events with timestamp in the interval” regardless of input order, `filter` is the right operation:

~~~java
import java.util.List;

static List<Event> betweenUnordered(
    List<Event> events,
    long startInclusive,
    long endExclusive
) {
    return events.stream()
        .filter(e ->
            e.epochSeconds() >= startInclusive &&
            e.epochSeconds() < endExclusive
        )
        .toList();
}
~~~

If the output must be sorted ascending by timestamp, add `sorted(java.util.Comparator.comparingLong(Event::epochSeconds))` at an appropriate place for a **finite source**. Sorting cost and memory usage must be considered, especially when events come from a large store.

## 16. Practical Case: Resuming After a Checkpoint

A sequential event processor may want to skip **already-processed** items. If events strictly increase by `sequence`:

~~~java
import java.util.List;

record Message(long sequence, String payload) {}

class ResumeAfter {
    static List<Message> pending(
        List<Message> ordered,
        long lastProcessed,
        int maxBatch
    ) {
        if (maxBatch < 0) {
            throw new IllegalArgumentException("maxBatch must be >= 0");
        }

        return ordered.stream()
            .dropWhile(m -> m.sequence() <= lastProcessed)
            .limit(maxBatch)
            .toList();
    }
}
~~~

Here:

- `dropWhile(m -> m.sequence() <= lastProcessed)` skips the **leading** processed segment.
- `limit(maxBatch)` takes a bounded batch.

If the data is sorted by `sequence` without out-of-order duplicates per storage guarantees, these two operations mean “resume after cursor”. Without guaranteed ordering, `dropWhile` is **not equivalent** to “filter all items with sequence greater than cursor”.

### Streams Do Not Guarantee Exactly-Once Processing

The snippet above only selects **a batch of items to process**. It does not persist `lastProcessed`, confirm success, or handle cancellations and timeouts. When multiple workers read the same feed or a worker crashes after performing an effect but before updating the cursor, **duplicate processing** can occur.

Operational correctness requires persisted cursors, checkpoints, idempotency keys, transactions, or queue protocols. **Pure Stream operations do not replace concurrency control and state persistence.**

## 17. Performance: Taking Fewer Elements Does Not Always Mean Scanning Less Data

Complexity depends on **the source**, **stage order**, **terminal operation type**, and **whether order must be kept**.

| Pipeline | Meaning | Things to consider |
| --- | --- | --- |
| `list.stream().limit(k)` | Take at most the first k elements | Source may support skipping the tail; optimizations depend on source traits |
| `list.stream().skip(n)` | Skip the first n elements | May have to step through/locate n elements; not an indexed DB query |
| `stream.filter(p).limit(k)` | Take the first k matching elements | May scan far more than k source elements to find enough matches |
| `stream.takeWhile(p)` | Take the matching prefix | Can stop at the cutoff on sequential ordered sources; depends on predicate and source |
| `stream.dropWhile(p).limit(k)` | Drop prefix then take next k | If the prefix is very long, must still traverse it before yielding data |
| `stream.sorted().limit(k)` | Take first k elements of sorted sequence | `sorted` may need to process the entire source before emitting output |
| `parallelStream().skip/limit/takeWhile` | Preserve prefix contract in parallel | Preserving encounter order can incur heavy coordination overhead |

### Large skip Offsets Do Not Equal O(1) Random Access

~~~java
import java.util.List;

List<Integer> result = values.stream()
    .skip(1_000_000)
    .limit(20)
    .toList();
~~~

This snippet only states **skip one million elements of the stream**; it does not promise `O(1)` time for every source. Certain `Spliterator`s support more efficient slicing, yet do not assume that across all Streams.

If data lives in an indexed database, prefer a **cursor or sort-key query** instead of loading massive data into memory and skipping in Java. If the source is an existing `ArrayList`, `subList` with bounds checks can be simpler than creating a pipeline, depending on data ownership and shared-view considerations.

### Benchmark Before Claiming Speed

Real measurement needs to know:

- Is the source `ArrayList`, `LinkedList`, `IntStream.range`, a file, or a generator?
- Is the source ordered? Is `parallel()` enabled?
- Is the predicate CPU-heavy, reading environment state, or doing I/O?
- Is the terminal operation `toList()`, `count()`, `findFirst()`, or another aggregation?
- How is data distributed: cutoff near the start, near the end, or never hit?

For hot paths, use JMH and measure latency, allocations, and GC. One microbenchmark does not prove an approach is optimal across all sources and input sizes.

## 18. Laws and Properties for Reasoning About Pipelines

On **finite ordered streams** with a stable source and state-free operations, several useful intuitions hold.

### Limiting Twice

\[
\operatorname{limit}(a,\operatorname{limit}(b,xs))
= \operatorname{limit}(\min(a,b),xs)
\]

For `a,b >= 0`, limiting multiple times equals limiting by the smaller bound:

~~~java
import java.util.List;

List<Integer> source = List.of(1, 2, 3, 4, 5);

System.out.println(
    source.stream().limit(4).limit(2).toList()
); // [1, 2]
~~~

### Skipping Twice

For non-negative counts whose sum does not overflow `long`:

\[
\operatorname{skip}(a,\operatorname{skip}(b,xs))
= \operatorname{skip}(a+b,xs)
\]

~~~java
import java.util.List;

List<Integer> source = List.of(1, 2, 3, 4, 5, 6);

System.out.println(
    source.stream().skip(1).skip(2).toList()
); // [4, 5, 6]
~~~

If `a + b` in `long` could overflow, validate bounds or use `Math.addExact` before rewriting expressions.

### takeWhile and dropWhile Are Two Sides of the Split Point

On a finite ordered source with a pure predicate and unchanging data:

\[
xs =
\operatorname{takeWhile}(p,xs)
\mathbin{+\!\!+}
\operatorname{dropWhile}(p,xs)
\]

This is a **value-level law**, not a license to run or fuse effectful pipelines arbitrarily. Two reads from a live source can observe different sequences; an effectful callback can yield different side effects or traces.

### No Arbitrary Commutativity

~~~text
limit(4) then skip(2) ≠ skip(2) then limit(4)
filter(p) then limit(3) ≠ limit(3) then filter(p)
takeWhile(p) ≠ filter(p) on an arbitrary sequence
dropWhile(p) ≠ filter(not p) on an arbitrary sequence
~~~

Counterexamples appeared earlier. When refactoring pipelines, prove equivalence based on **types, encounter order, predicate semantics, and terminal operations**.

## 19. Testing: Verify Both Boundaries and Ordering Assumptions

These operations have boundary cases that must be explicitly tested.

### Testing limit and skip

~~~java
import java.util.List;

class StreamBoundaryTest {
    static void run() {
        List<Integer> values = List.of(1, 2, 3, 4, 5);

        if (!values.stream().limit(0).toList().isEmpty()) {
            throw new AssertionError("limit(0) should be empty");
        }
        if (!values.stream().skip(0).toList().equals(values)) {
            throw new AssertionError("skip(0) should keep data");
        }
        if (!values.stream().skip(99).toList().isEmpty()) {
            throw new AssertionError("skip beyond end should be empty");
        }
        if (!values.stream().skip(2).limit(2).toList()
                .equals(List.of(3, 4))) {
            throw new AssertionError("incorrect page");
        }
    }
}
~~~

### Testing takeWhile and dropWhile

~~~java
import java.util.List;

class PrefixBoundaryTest {
    static void run() {
        List<Integer> numbers = List.of(1, 2, 8, 3, 4);

        List<Integer> taken = numbers.stream()
            .takeWhile(n -> n < 5)
            .toList();

        List<Integer> dropped = numbers.stream()
            .dropWhile(n -> n < 5)
            .toList();

        if (!taken.equals(List.of(1, 2))) {
            throw new AssertionError("incorrect prefix");
        }
        if (!dropped.equals(List.of(8, 3, 4))) {
            throw new AssertionError("incorrect suffix");
        }
    }
}
~~~

### Properties to Test Across Diverse Sequences

1. `limit(n)` returns at most `n` elements.
2. `skip(n)` keeps elements from index `n` onward when the ordered stream is long enough.
3. `takeWhile(p)` on an ordered stream returns **a prefix** where every element satisfies `p`.
4. `dropWhile(p)` on an ordered stream returns **the suffix starting at the first element failing `p`**.
5. Concatenating `takeWhile` prefix and `dropWhile` suffix reconstructs the original finite sequence for pure predicates.
6. Negative arguments to `limit` and `skip` throw errors.
7. On non-ascending sequences, `takeWhile(p)` can differ from `filter(p)`.
8. Do not test unordered/parallel streams by asserting an ordering that the contract **does not guarantee**.

These tests verify **value contracts**. They do not replace integration tests against real sources where I/O failures, concurrent changes, cancellation, or non-terminating streams can arise.

## 20. Common Mistakes

| Pattern or assumption | Problem | Fix |
| --- | --- | --- |
| `takeWhile(p)` to keep all matching elements | Stops at first mismatch on ordered streams | Use `filter(p)` if all matches are needed |
| `dropWhile(p)` as `filter(p.negate())` | Drops only the leading matching prefix, not later matches | Choose based on prefix vs. whole-set intent |
| `limit(k).skip(offset)` for pagination | Caps before skipping, returning too few items | Normally use `skip(offset).limit(k)` |
| Paginating an unordered `Set` | No positionally stable pages | Establish/maintain a stable encounter order |
| Believing `limit` makes every pipeline read only k items | `filter`, `sorted`, parallelism, and sources behave differently | Analyze the full pipeline and benchmark |
| `dropWhile` on an infinite always-matching source | Never finds first kept element, so may hang | Bound at source or redesign |
| `sorted().takeWhile(...)` on an infinite source | Sorting the whole source may never complete | Use finite sources or avoid global sort |
| `unordered().takeWhile(p)` treated as a fixed prefix | No encounter order preserved | Keep stream ordered if position matters |
| Predicate mutating a shared counter | Outcome depends on execution strategy | Keep predicates pure; use `limit` for counts |
| Logging/calling APIs in `peek` before `count` | Callback may not execute as expected | Orchestrate effects outside the pipeline |
| Reusing the same Stream after a terminal op | Stream already consumed | Create a fresh Stream from a replayable source |
| Large `skip` assumed as efficient as DB paging | Loads data or steps past many elements | Sort/paginate in storage when appropriate |
| Negative arguments or overflowing offset | Runtime exception or wrong data | Validate bounds; use `Math.multiplyExact` |
| Ignoring a mutating source | Pages/cursors can repeat or skip records | Use snapshots, revisions, cursors, and consistency policies |

A syntactically valid transformation is not necessarily right for **business semantics**. Before picking `takeWhile` or `dropWhile`, sketch an **unsorted counterexample sequence** and ask whether you want a prefix/suffix or an arbitrary subset.

## 21. Practice Exercises

Predict **both order and element count** before running the code. Keep callbacks pure unless an exercise explicitly asks to observe effects.

### Exercise 1 — limit and skip on an Ordered List

Given `List.of("A", "B", "C", "D", "E", "F")`. Determine the results of:

~~~java
values.stream().limit(3).toList();
values.stream().skip(2).toList();
values.stream().limit(3).skip(2).toList();
values.stream().skip(2).limit(3).toList();
~~~

Explain why the last two pipelines are not equivalent.

### Exercise 2 — Pagination with Input Validation

Write `page(List<T>, long pageIndex, long pageSize)` using `skip` and `limit`. Validate `pageIndex >= 0`, `pageSize > 0`, add a page size cap if appropriate, and prevent overflow when computing offset. Test a **partially filled final page** and a page past the end.

### Exercise 3 — takeWhile, filter, and Non-Ascending Sequences

With `[1, 2, 9, 3, 4, 10]` and predicate `n < 6`, compare `takeWhile` and `filter`. Explain why you cannot say “`takeWhile` grabs all numbers under 6” when data is not sorted ascending.

### Exercise 4 — dropWhile and the Tail

With `[0, 0, 0, 5, 0, 6]`, use `dropWhile(n -> n == 0)`. The result must keep **the `0` appearing after `5`**. Compare with `filter(n -> n != 0)` and describe the exact condition for using each.

### Exercise 5 — Two Halves of a Split Point

Given a number list and pure predicate, compute `takeWhile` and `dropWhile` using **two fresh streams from the same list**, then concatenate them to reconstruct the source. Test empty, all-matching, first-element-failing, and true→false→true cases.

### Exercise 6 — Unbounded Sequences

Use `IntStream.iterate(1, n -> n + 1)` to produce:

- The first ten numbers using `limit`.
- Numbers from 100 to 104 using `dropWhile` then `limit`.
- Numbers less than 50 using `takeWhile`.

Explain why `IntStream.generate(() -> 1).dropWhile(n -> n == 1).limit(5).toArray()` produces no result.

### Exercise 7 — Operation Order with filter

From `IntStream.rangeClosed(1, 20)`, write two pipelines: “take the first five even numbers” and “among the first five elements, keep only even numbers”. Indicate where `filter` and `limit` belong. Explain why output sizes differ.

### Exercise 8 — Chronological Event Data

Define `record Event(long timestamp, String message)` and a list sorted ascending by `timestamp`. Use `dropWhile` then `takeWhile` to take events in `[start, end)`. Append an event with an older timestamp at **the end of the list**, and explain why the ordered-by-time assumption broke. Rewrite with `filter` when order cannot be trusted.

### Exercise 9 — Unordered and Parallel

Create a Stream with `List.of(...).parallelStream().unordered()` and apply `limit(3)` and `takeWhile`. Without guessing exact returned elements, write assertions that are **valid under the contracts** of both operations. Explain when `unordered()` is a valid optimization and when it breaks business logic.

### Exercise 10 — Effects and Short-Circuiting

Create a pipeline whose `map` records traces into a list, followed by `limit(3).toList()`. Observe the result on a sequential source; then consider a `SIZED` source with terminal `count()` and a parallel pipeline. Why should trace counts **never be a contract**? Design mandatory event recording at a different boundary.

### Exercise 11 — Law-Based Refactoring

On a finite ordered source with `a, b >= 0`, compare `limit(a).limit(b)` with `limit(min(a,b))`. Compare `skip(a).skip(b)` with `skip(a+b)` after overflow checks. Find a counterexample for `limit(a).skip(b)` vs. `skip(b).limit(a)`.

### Exercise 12 — Real-World Pagination Trade-Offs

An application has millions of database records and needs to display 25-item pages ordered by ID. Compare loading everything into Java and running `skip/limit` against paginating in the DB. Discuss large-offset efficiency, consistency during inserts, and when cursor/keyset pagination fits.

## 22. Sequence Operation Selection Checklist

Before writing a pipeline, answer in order:

1. **Does the source have encounter order?** If not, do not treat “leading prefix” as a deterministic set.
2. **Do you need to bound by count or by condition?** Choose `limit/skip` or `takeWhile/dropWhile`.
3. **Does the condition have prefix semantics?** If you need every matching element, use `filter`.
4. **Is the required data ordering guaranteed?** Never treat variable names or single-run output as proof.
5. **Can the source be infinite?** Ensure a valid termination path; watch out for `dropWhile` on always-matching sources.
6. **Is stage ordering business-correct?** `filter`, `sorted`, `skip`, `limit`, and `takeWhile` cannot be freely swapped.
7. **Are callbacks pure and non-interfering?** Avoid external mutable state and mandatory effects inside pipelines.
8. **Is parallel really needed?** Weigh encounter-order preservation cost and correctness before optimizing.
9. **Is data in memory or in an external store?** Do not use Java `skip` as a substitute for database pagination when inappropriate.
10. **Have boundary cases been tested?** Empty source, first element failing, all matching, mid-sequence cutoff, huge offset, and unordered data.

## Key Takeaways

**`limit` and `skip` slice a sequence by count; `takeWhile` and `dropWhile` slice a sequence by a contiguous matching prefix on ordered sources.** `takeWhile` takes the segment before the split point; `dropWhile` keeps from the split point onward. `filter` differs from both because it evaluates **every element** rather than merely marking one sequence boundary.

Stream operations belong to a **lazily evaluated pipeline**: callbacks do not execute merely upon pipeline declaration, a Stream cannot be reused after a terminal operation, and early termination does not guarantee exact side-effect counts in callbacks. On unordered or parallel sources, do not infer a **stable prefix** beyond what the API contract guarantees.

To use them reliably in production systems, establish **data ordering**, **stopping conditions**, **effect-handling obligations**, **source consistency**, and **full-pipeline cost**. Small pure functions in Streams make Java code easier to reason about, yet do not replace database pagination, cursor protocols, concurrency control, or operational testing.

# Stateless, Stateful, and Short-Circuiting Operations in the Java Stream Model

## 1. Learning Objectives

The Stream API, introduced in Java 8 and **still widely used on modern JDKs**, provides a way to describe a sequence of data-processing steps as a **pipeline**. To write correct code with predictable performance, you must distinguish **three non-synonymous concepts**:

1. **Stateless intermediate operation** — an intermediate operation that processes an element without needing to remember data from earlier elements; e.g., `filter`, `map`.
2. **Stateful intermediate operation** — an intermediate operation that requires state across multiple elements or must observe part/much of the input; e.g., `distinct`, `sorted`, `skip`, `limit`.
3. **Short-circuiting operation** — an operation *capable* of finishing without processing the entire input, or turning an infinite stream into a finite one. Examples: `limit` (intermediate), `findFirst`, `anyMatch` (terminal).

An operation **can be both stateful and short-circuiting**, such as `limit(n)`. Conversely, `sorted()` is stateful yet **not short-circuiting**; `skip(n)` is also stateful yet **not** classified as short-circuiting. This is the core distinction of this lesson.

After studying this lesson, you will be able to:

- Identify a pipeline's source, intermediate operations, and terminal operation.
- Correctly classify common methods, including `takeWhile`/`dropWhile` from Java 9+.
- Understand lazy evaluation, fusion, buffering, and why some operations cannot emit output early.
- Know when a pipeline containing a short-circuiting operation still **cannot terminate** on an infinite source.
- Avoid side effects and stateful lambdas, especially in parallel streams.
- Analyze the impact of encounter order on `distinct`, `limit`, `findFirst`, and parallel processing.
- Run a complete Java program with deterministic stdout and design tests for edge cases.

This lesson uses rules currently specified in the **modern official Java Stream API**. The complete example requires only Java 8 APIs so it runs easily on maintained JDKs with `--release 8`; features introduced from Java 9 onward are marked separately and not claimed to exist in Java 8.

## 2. How Does a Stream Pipeline Actually Work?

General structure:

~~~text
Source (List / array / IntStream / generator / I/O)
   |
   v
Intermediate 1: filter(...)
   |
   v
Intermediate 2: map(...)
   |
   v
Intermediate 3: limit(...)
   |
   v
Terminal: collect(...) / count() / findFirst() / anyMatch()
   |
   v
Result
~~~

Example:

~~~java
List<Integer> output = Arrays.asList(1, 2, 3, 4, 5, 6)
    .stream()
    .filter(n -> n % 2 == 0)
    .map(n -> n * 10)
    .limit(2)
    .collect(java.util.stream.Collectors.toList());
// output = [20, 40]
~~~

The snippet above illustrates a pipeline, not a standalone Java file. Interpretation:

- **Source:** `List<Integer>` with encounter order `1,2,3,4,5,6`.
- **`filter`:** keeps only even numbers, a **stateless** intermediate operation.
- **`map`:** multiplies numbers passing `filter` by 10, a **stateless** intermediate operation.
- **`limit(2)`:** lets at most two results proceed, a **stateful + short-circuiting** intermediate operation.
- **`collect`:** terminal operation that starts pipeline execution and gathers the results.

### Lazy Evaluation Is the Foundational Property

Intermediate operations in general **do not process elements immediately when you call** `filter`/`map`/`limit`. They build a pipeline description; most work occurs when the terminal operation initiates execution.

~~~java
java.util.stream.Stream<Integer> pipeline =
    java.util.stream.Stream.of(1, 2, 3)
        .map(n -> n * 10);       // Has not started traversing the source yet.

java.util.List<Integer> list =
    pipeline.collect(java.util.stream.Collectors.toList());
// list = [10, 20, 30]
~~~

With a sequential pipeline of stateless operations, the framework can typically process one element through multiple stages before moving to the next element. Implementations may optimize execution; **never** treat lambda execution count or side-effect ordering as a public contract for all pipelines.

**A Stream is not a collection.** A Stream does not usually hold all data like a `List`, and a stream object is designed to be **consumed once**. After running a terminal operation, create a new stream if you need to analyze the same data differently.

## 3. Stateless Operations: No Need to Remember Earlier Elements

A **stateless intermediate operation** retains no state from previously seen elements to decide how to process the current element. Common examples:

| Operation | Function | Classification |
| --- | --- | --- |
| `filter(Predicate)` | Selects elements matching predicate | Stateless intermediate |
| `map(Function)` | Transforms each element to another value | Stateless intermediate |
| `mapToInt`, `mapToLong`, `mapToDouble` | Maps to a primitive stream | Stateless intermediate |
| `flatMap(Function)` | Replaces one element with elements from another stream | Stateless intermediate |
| `peek(Consumer)` | Observes passing elements for debugging/side effects | Stateless intermediate, **does not** guarantee every action runs |

~~~java
java.util.List<String> names =
    java.util.Arrays.asList(" Lan ", "Minh", "  An");

java.util.List<String> normalized = names.stream()
    .map(String::trim)
    .filter(s -> s.length() >= 3)
    .collect(java.util.stream.Collectors.toList());
// [Lan, Minh]
~~~

Note `"  An".trim()` becomes `"An"` with length 2 and is dropped. Each `trim` and length check needs only **the current value being examined**, not results from earlier elements.

### A Stateless Operation Differs from a Stateless Lambda

A `map` operation **is defined** as stateless, yet **the lambda passed into it can violate the stateless requirement**:

~~~java
int[] counter = {0};
java.util.List<Integer> bad =
    java.util.Arrays.asList(1, 2, 3).stream()
        .map(n -> n + ++counter[0])
        .collect(java.util.stream.Collectors.toList());
~~~

This code is not a safe choice for a stream pipeline: the lambda mutates shared state, making the result depend on traversal strategy, optimizations, and especially parallel execution. Even if you observe a specific output on your machine, **do not turn it into a pipeline contract**.

Write it functionally:

~~~java
java.util.List<Integer> good =
    java.util.Arrays.asList(1, 2, 3).stream()
        .map(n -> n * 2)
        .collect(java.util.stream.Collectors.toList());
// [2, 4, 6]
~~~

**Non-interfering** means behavioral parameters must not modify the data source being traversed by the stream (except for properly designed concurrent sources). **Stateless** means the processing result must not depend on state that changes during pipeline execution. These two conditions are related, yet **not identical**.

## 4. Stateful Operations: Must Remember, Sort, or Count Elements

A **stateful intermediate operation** may need to remember information from earlier elements, hold buffers, or observe enough input before emitting certain results.

| Operation | Why Stateful? | Short-Circuiting? |
| --- | --- | --- |
| `distinct()` | Must know which values have been seen, using `equals` (and usually `hashCode`) | Not classified as short-circuiting |
| `sorted()` | Needs sufficient data to determine sort order | No |
| `sorted(Comparator)` | Must compare/sort multiple elements | No |
| `limit(n)` | Must count how many elements have been emitted | **Yes** |
| `skip(n)` | Must count how many elements have been skipped | No |
| `takeWhile(predicate)` — Java 9+ | Must track the matching prefix boundary | **Yes** |
| `dropWhile(predicate)` — Java 9+ | Must track whether the prefix to drop has passed | No |

**Important:** Stateful **does not automatically** mean buffering the **entire** input. `limit` and `skip` mainly require counting state; `distinct` may require a set of seen values; `sorted` normally needs all finite data before it can sort accurately. Memory needs and blocking behavior vary widely.

### 4.1. `distinct()`: Uniqueness and Encounter Order

~~~java
java.util.List<Integer> values =
    java.util.Arrays.asList(3, 1, 3, 2, 1);

java.util.List<Integer> unique = values.stream()
    .distinct()
    .collect(java.util.stream.Collectors.toList());
// [3, 1, 2]
~~~

For an **ordered stream**, `distinct` retains the first element in encounter order among equal elements. For an unordered stream, there is no guarantee of "keeping the first occurrence." When working with application objects, correctness of `equals`/`hashCode` is crucial; a mutable object whose hash changes during processing can make results unpredictable.

In parallel pipelines with encounter order, preserving stable distinctness can cost more buffering and synchronization than sequential processing. Use `unordered()` only if business logic **does not require** preserving order.

### 4.2. `sorted()`: Must See Sufficient Input

~~~java
java.util.List<Integer> sorted =
    java.util.Arrays.asList(5, 1, 4, 2, 3)
        .stream()
        .sorted()
        .collect(java.util.stream.Collectors.toList());
// [1, 2, 3, 4, 5]
~~~

To be certain of the smallest element in the data, the sorter must inspect the corresponding entire finite source. Therefore, with an **infinite source**, a pipeline like `Stream.iterate(...).sorted().findFirst()` normally cannot return a result even with `findFirst` at the end: `sorted` must determine the order first.

`sorted()` without a comparator requires elements compatible with natural ordering; otherwise execution may throw `ClassCastException`. `sorted(comparator)` requires a consistent, non-interfering comparator; if the comparator uses changing state, correctness can break.

### 4.3. `limit(n)`: Stateful **and** Short-Circuiting

~~~java
java.util.List<Integer> firstThree =
    java.util.stream.Stream.iterate(10, n -> n + 1)
        .limit(3)
        .collect(java.util.stream.Collectors.toList());
// [10, 11, 12]
~~~

`Stream.iterate(seed, next)` can generate indefinitely, yet `limit(3)` retains **at most** 3 elements, making the pipeline's result finite. This is a strong example of a short-circuiting intermediate. If `n == 0`, output is empty; if `n < 0`, `limit` throws `IllegalArgumentException`.

In parallel ordered streams, `limit(n)` can be expensive because it must retain **the first `n` elements in encounter order**, not just any `n` elements. `unordered()` is only appropriate if changes in ordering are permitted by business logic.

### 4.4. `skip(n)`: Stateful Yet Not Short-Circuiting

~~~java
java.util.List<Integer> page =
    java.util.Arrays.asList(1, 2, 3, 4, 5, 6)
        .stream()
        .skip(2)
        .collect(java.util.stream.Collectors.toList());
// [3, 4, 5, 6]
~~~

`skip(2)` remembers to drop the first two elements, then lets all remaining elements pass through: **it does not bound an output stream to be finite** if the initial source is infinite.

~~~java
// Still produces an infinite stream if the terminal needs to collect everything:
// Stream.iterate(0, n -> n + 1).skip(100).collect(Collectors.toList());
~~~

For pagination on a finite source, `skip(offset).limit(pageSize)` can be combined, though you should consider the cost of skipping a large offset and source stability semantics across multiple pagination calls.

## 5. Short-Circuiting Is Orthogonal to Stateful/Stateless

An **intermediate operation** is *short-circuiting* if, given an infinite input, it **can** produce a finite stream. A **terminal operation** is *short-circuiting* if, given an infinite input, it **can** complete in finite time.

The word **can** is important: not every execution exits early. For instance, `anyMatch(x -> x < 0)` on an infinite sequence of non-negative integers will find no matching element; even though `anyMatch` is a short-circuiting terminal, it may **never terminate**.

### Common Short-Circuiting Terminals

| Terminal | Returns | Early-Stop Condition |
| --- | --- | --- |
| `anyMatch(predicate)` | `boolean` | Finds at least one matching element |
| `allMatch(predicate)` | `boolean` | Finds at least one **non**-matching element |
| `noneMatch(predicate)` | `boolean` | Finds at least one matching element |
| `findFirst()` | `Optional<T>` | Finds the first element in encounter order if defined |
| `findAny()` | `Optional<T>` | Finds any element, useful in parallel |

~~~java
java.util.List<Integer> numbers =
    java.util.Arrays.asList(1, 2, 3, 4, 5, 6);

boolean hasEven = numbers.stream().anyMatch(n -> n % 2 == 0); // true
boolean allPositive = numbers.stream().allMatch(n -> n > 0);  // true
boolean noNegative = numbers.stream().noneMatch(n -> n < 0);  // true
java.util.Optional<Integer> firstEven =
    numbers.stream().filter(n -> n % 2 == 0).findFirst();      // Optional[2]
~~~

Each terminal uses **a fresh stream**, never reusing a stream after a terminal. These calls can terminate early depending on conditions, though Stream implementations may traverse/evaluate differently in parallel mode and are free to optimize per contract.

### Terminals That Usually Do Not Short-Circuit

`collect`, `toArray`, `count`, `reduce`, `sum` (primitive stream), and `forEach` typically need to process all remaining inputs to produce an aggregate result. Some terminals like `count` can optimize using known source size **without invoking intermediate lambdas**; this does not make `count` a general short-circuiting operation.

Do not predict how many times `peek`/`map` are invoked based on `count`: Java is allowed to omit stages when it can prove the result remains unchanged.

### Empty Stream Case: Vacuous Truth

~~~java
boolean any = java.util.stream.Stream.<Integer>empty()
    .anyMatch(n -> n > 0);    // false

boolean all = java.util.stream.Stream.<Integer>empty()
    .allMatch(n -> n > 0);    // true

boolean none = java.util.stream.Stream.<Integer>empty()
    .noneMatch(n -> n > 0);   // true
~~~

- `anyMatch` is false because no element matches.
- `allMatch` is true because there is **no counterexample**.
- `noneMatch` is true because no element matches.

This is correct logical behavior of the Stream API, not a bug. Predicates here do not need to be invoked on an empty stream.

## 6. Lazy + Short-Circuit: Why Are Fewer Elements Processed?

Consider a sequential pipeline with an ordered source:

~~~java
java.util.List<Integer> numbers =
    java.util.Arrays.asList(1, 2, 3, 4, 5, 6, 7, 8);

java.util.List<Integer> result = numbers.stream()
    .filter(n -> n % 2 == 0)
    .map(n -> n * 10)
    .limit(2)
    .collect(java.util.stream.Collectors.toList());
// result = [20, 40]
~~~

For sequential traversal of this pipeline, the first two qualifying values appear after reading `1,2,3,4`. Once two elements pass `limit`, the source need not be traversed further to return the result. Under optimization, **correctness of the final result** is the contract; do not claim every implementation or parallel mode is guaranteed to call a lambda exactly 4 times in every case.

Illustrative diagram for sequential traversal:

~~~text
Source   filter even?   map *10   limit(2)   collect
1        no             —         —          —
2        yes            20        first      [20]
3        no             —         —          [20]
4        yes            40        second     [20,40]
5..8     not needed in this sequential traversal
~~~

A major advantage of **stateless intermediate operations** is that they can be combined element-by-element (*fusion*) without materializing a list between `filter` and `map`. Stateful stages like `sorted` can introduce a **barrier** preventing immediate element-by-element forwarding.

### Stage Order Can Change Both Performance and Result

~~~java
java.util.List<Integer> a = java.util.Arrays.asList(5, 1, 4, 2, 3)
    .stream().limit(2).sorted()
    .collect(java.util.stream.Collectors.toList());
// [1, 5]

java.util.List<Integer> b = java.util.Arrays.asList(5, 1, 4, 2, 3)
    .stream().sorted().limit(2)
    .collect(java.util.stream.Collectors.toList());
// [1, 2]
~~~

- `limit(2).sorted()` picks the first two elements **in encounter order first**, then sorts them.
- `sorted().limit(2)` sorts **the entire source first**, then picks the two smallest elements.

These are two different problems. Never "optimize" by swapping operations without proving semantic equivalence.

## 7. Infinite Sources and Termination Rules

Common infinite source:

~~~java
java.util.stream.Stream<Integer> infinite =
    java.util.stream.Stream.iterate(0, n -> n + 1);
~~~

Never call a terminal that requires consuming the entire source on an infinite stream unless the pipeline **guarantees** bounding it. Compare:

~~~java
// Finishes: truncates to finite before sorting.
java.util.List<Integer> ok =
    java.util.stream.Stream.iterate(0, n -> n + 1)
        .limit(5)
        .sorted(java.util.Comparator.reverseOrder())
        .collect(java.util.stream.Collectors.toList());
// [4, 3, 2, 1, 0]
~~~

~~~java
// DO NOT run: sorted() needs the entire infinite source before limit().
// Stream.iterate(0, n -> n + 1)
//     .sorted()
//     .limit(5)
//     .collect(Collectors.toList());
~~~

The second snippet is **commented out** because it may never terminate and/or exhaust resources. `limit` placed after `sorted` cannot help `sorted` finish on an unbounded infinite source.

Another example:

~~~java
// No negative elements: even though anyMatch is short-circuiting,
// the pipeline never finds a stopping condition on this stream.
// Stream.iterate(0, n -> n + 1)
//     .anyMatch(n -> n < 0);
~~~

Conversely:

~~~java
boolean found = java.util.stream.Stream.iterate(0, n -> n + 1)
    .anyMatch(n -> n == 3);
// true: can stop when seeing 3.
~~~

**Practical rule:** having a short-circuit somewhere in the pipeline is a **potentially necessary condition**, not a sufficient guarantee that a computation on an infinite stream will terminate. Inspect all preceding stages and whether the stopping condition can ever be satisfied.

### Truly Infinite Sources and Overflow Risk

`Stream.iterate(0, n -> n + 1)` is an unbounded source; with `Integer`, if a program traverses long enough, addition can overflow under Java rules. Examples use it **only** with small limits/early stops, not to suggest building an unbounded history of increasing integers.

## 8. Java 9+: `takeWhile` and `dropWhile` Are Not `filter`

These two operations appeared in **Java 9** and remain in the modern Stream API. They operate on a **prefix** in an ordered stream, unlike `filter` which tests each element independently.

~~~java
java.util.List<Integer> values =
    java.util.Arrays.asList(1, 2, 3, 0, 4, 5);

// Requires JDK 9+:
java.util.List<Integer> taken = values.stream()
    .takeWhile(n -> n > 0)
    .collect(java.util.stream.Collectors.toList());
// [1, 2, 3]

java.util.List<Integer> dropped = values.stream()
    .dropWhile(n -> n > 0)
    .collect(java.util.stream.Collectors.toList());
// [0, 4, 5]

java.util.List<Integer> filtered = values.stream()
    .filter(n -> n > 0)
    .collect(java.util.stream.Collectors.toList());
// [1, 2, 3, 4, 5]
~~~

- `takeWhile` on an ordered stream returns the **longest matching prefix**: encountering `0` stops the prefix and skips `4` and `5`. It is a **short-circuiting stateful intermediate**.
- `dropWhile` on an ordered stream **drops** the matching prefix up to `0`, then lets subsequent elements pass through even if they match the predicate. It is **stateful but not short-circuiting**.
- `filter` keeps all positive numbers at any position; it is **stateless** and does not work by prefix.

Do not compile these snippets with `--release 8` because Java 8 **does not have** `takeWhile`/`dropWhile`. Use `javac --release 17` or another release actually supported by the project when illustrating Java 9+ code.

### On an Unordered Stream, Results Can Differ

On an **unordered stream**, there is no "longest prefix" by encounter order to apply like `List.stream()`. The Javadoc allows `takeWhile` to take a matching **subset** (possibly empty) and `dropWhile` to drop a matching **subset** (possibly empty), not a stable prefix. If business logic requires "take every element matching the predicate," use `filter` instead of `takeWhile` on an unordered stream.

## 9. Encounter Order, Unordered, and Parallel Streams

**Encounter order** is the element order defined by the source/pipeline. `List.stream()` and array streams are ordered; other sources like `HashSet` do not provide a meaningful encounter order. `unordered()` can relax the requirement to preserve order, which **does not mean forcibly reversing or randomizing data**.

| Operation | Ordered | Unordered |
| --- | --- | --- |
| `findFirst()` | Guarantees the first element in encounter order if non-empty | No fixed meaningful "first" element |
| `findAny()` | May return any matching element | May return any matching element |
| `distinct()` | Stable: keeps first occurrence of each value | Does not guarantee first occurrence |
| `limit(n)` | Takes first `n` elements in order if available | May take any `n` matching elements from the source |
| `skip(n)` | Skips first `n` elements in order | No stable concept of "first `n` elements" |
| `takeWhile`/`dropWhile` | Processes longest matching prefix | Subset semantics per Javadoc |
| `forEach()` in parallel | Does not guarantee action order | Does not guarantee action order |

### `findFirst` and `findAny` in Parallel

~~~java
java.util.List<Integer> numbers =
    java.util.Arrays.asList(10, 20, 30, 40);

int first = numbers.parallelStream()
    .findFirst().orElse(-1);   // 10: List is an ordered stream.
~~~

`findFirst()` must obey encounter order when the stream is ordered. `findAny()` intentionally allows picking any element and typically reduces synchronization constraints in parallel processing. Do not write tests asserting `findAny()` is always `10`, or always picks from a specific thread.

### Parallel Is Not Automatically Faster

Stateful operations can require buffering/synchronization and multi-step execution. With `distinct` on an ordered parallel stream, stability may force a full barrier and large memory usage. With `limit`/`skip` on an ordered parallel stream, ensuring **exact first `n` elements** can be costly.

Consider `unordered()` if the result does not need order, but only after re-testing **semantics**. If order is part of the API contract, you cannot add `unordered()` simply because a benchmark runs faster.

### Difference Between `forEach` and `forEachOrdered`

`forEach` on a parallel stream can run actions on multiple threads without following encounter order. `forEachOrdered` respects encounter order for the action on an ordered stream, though that does not mean all preceding operations run sequentially or all lambdas run on the same thread. If you need an ordered list of results, `collect` into an appropriate container is usually clearer than a `println` side effect.

## 10. Side Effects and Pipeline Optimizations

The Stream API encourages **non-interfering** and **stateless** behavioral parameters. Side effects like incrementing counters, writing to a shared `ArrayList`, making network calls, or mutating objects in the source make pipelines hard to test and especially error-prone in parallel mode.

### `peek` Is Not a Program Contract

~~~java
long count = java.util.Arrays.asList(1, 2, 3)
    .stream()
    .peek(System.out::println)
    .count();
~~~

Do not assert that this program always prints three lines. With a `SIZED` source and a pipeline that does not alter element count, a Stream implementation can determine `count() == 3` without traversing elements or executing the `peek` action. The Javadoc explicitly notes that some behavioral parameters may **not be invoked** if omitting them does not change the result.

Use `peek` primarily for debugging; never place auditing, billing, mandatory metrics, or business state updates solely inside `peek`. To guarantee an action runs for every element under a contract, design an appropriate terminal operation or use an explicit loop, still managing errors, concurrency, and idempotence.

### Why Are Stateful Lambdas Dangerous?

~~~java
java.util.List<Integer> output = new java.util.ArrayList<Integer>();

// Avoid using on parallel streams:
// numbers.parallelStream().forEach(output::add);
~~~

A regular `ArrayList` is not thread-safe. Concurrent writes can lose elements, throw errors, or yield wrong results. Use:

~~~java
java.util.List<Integer> output =
    java.util.Arrays.asList(1, 2, 3).parallelStream()
        .map(n -> n * 2)
        .collect(java.util.stream.Collectors.toList());
~~~

Use an appropriate collector to avoid application-managed mutable shared accumulators. `Collectors.toList()` does not promise a concrete list type or mutability; if a specific mutable `ArrayList` is needed, pick a suitable collector such as `Collectors.toCollection(ArrayList::new)`.

### Do Not Rely on Predicate Execution Count in Parallel

`anyMatch` and `findAny` can reach a result without evaluating every element, yet already-started parallel tasks may run concurrently and test more elements than the minimum. Write tests against **return values** or contract-guaranteed effects, not an imagined predicate call count.

## 11. Standalone Java Program: Observing the Three Operation Modes

Create the file **`StreamOperationModesDemo.java`** with UTF-8 encoding. The program uses APIs available since Java 8; it compiles on any modern JDK supporting target Java 8.

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public final class StreamOperationModesDemo {
    public static void main(String[] args) {
        List<Integer> numbers =
            Arrays.asList(1, 2, 3, 4, 5, 6, 7, 8);

        AtomicInteger visited = new AtomicInteger();

        Stream<Integer> pipeline = numbers.stream()
            .filter(n -> {
                visited.incrementAndGet();
                return n % 2 == 0;
            })
            .map(n -> n * 10)
            .limit(2);

        System.out.println("lazy-before: " + visited.get());

        List<Integer> result =
            pipeline.collect(Collectors.toList());

        System.out.println("result: " + result);
        System.out.println("visited: " + visited.get());

        List<Integer> unique = Arrays.asList(3, 1, 3, 2, 1)
            .stream()
            .distinct()
            .collect(Collectors.toList());
        System.out.println("distinct: " + unique);

        List<Integer> sorted = Arrays.asList(5, 1, 4, 2, 3)
            .stream()
            .sorted()
            .collect(Collectors.toList());
        System.out.println("sorted: " + sorted);

        List<Integer> page = numbers.stream()
            .skip(2)
            .limit(3)
            .collect(Collectors.toList());
        System.out.println("skip-limit: " + page);

        Optional<Integer> first = numbers.stream()
            .filter(n -> n > 3)
            .findFirst();
        System.out.println("findFirst: " + first);

        boolean any = numbers.stream().anyMatch(n -> n == 7);
        System.out.println("anyMatch: " + any);

        System.out.println("anyMatch-empty: "
            + Stream.<Integer>empty().anyMatch(n -> n > 0));
        System.out.println("allMatch-empty: "
            + Stream.<Integer>empty().allMatch(n -> n > 0));
        System.out.println("noneMatch-empty: "
            + Stream.<Integer>empty().noneMatch(n -> n > 0));

        List<Integer> finite = Stream.iterate(10, n -> n + 1)
            .limit(4)
            .collect(Collectors.toList());
        System.out.println("infinite-first: " + finite);
    }
}
~~~

**Run with `javac`/`java`:**

~~~text
javac --release 8 -encoding UTF-8 StreamOperationModesDemo.java
java StreamOperationModesDemo
~~~

**Exact expected stdout (12 lines):**

~~~text
lazy-before: 0
result: [20, 40]
visited: 4
distinct: [3, 1, 2]
sorted: [1, 2, 3, 4, 5]
skip-limit: [3, 4, 5]
findFirst: Optional[4]
anyMatch: true
anyMatch-empty: false
allMatch-empty: true
noneMatch-empty: true
infinite-first: [10, 11, 12, 13]
~~~

### Explanation of Why This Output Is Produced

1. Before terminal `collect`, the lazy pipeline has not been traversed: counter is 0.
2. In the **sequential ordered pipeline of this example**, `filter` inspects `1,2,3,4` to find the first two even numbers; `map` produces `20` and `40`; `limit(2)` blocks further elements. Hence `visited: 4` is printed. This **illustrates traversal in this concrete case**, not a promise of invocation counts for all optimizers/parallel streams.
3. `distinct` on an ordered stream keeps values in order of first appearance: `3,1,2`.
4. `sorted` waits for finite values to sort naturally: `1,2,3,4,5`.
5. `skip(2).limit(3)` skips 1 and 2, taking 3, 4, 5.
6. `findFirst` after filter `n > 3` returns `Optional[4]`.
7. `anyMatch(n -> n == 7)` returns true because element 7 exists.
8. The three empty-stream results are false/true/true per `anyMatch`/`allMatch`/`noneMatch` logic.
9. `Stream.iterate` creates a source without an intrinsic bound; `limit(4)` yields four values 10–13 and stops.

**Do not use `AtomicInteger` as a production stream design merely to count predicate calls.** It is used here to demonstrate lazy evaluation and stopping points in a sequential educational test. A real program normally should not observe lambda side effects as a business output.

## 12. Concept Checks: Proper Classification Matters More Than Memorizing Names

### Scenario A — All-Stateless Pipeline, Exhaustive Terminal

~~~java
long count = java.util.Arrays.asList("a", "bb", "ccc").stream()
    .map(String::length)
    .filter(length -> length >= 2)
    .count();
// 2
~~~

`map` and `filter` are stateless. `count` is terminal; the pipeline is finite so it finishes. Do **not** infer that `map` always runs once for every element across all variants, because the optimizer is permitted to change traversal if the result stays the same.

### Scenario B — Stateful `sorted` Before `limit`

~~~java
java.util.List<Integer> topTwo = java.util.Arrays.asList(9, 1, 8, 2)
    .stream().sorted().limit(2)
    .collect(java.util.stream.Collectors.toList());
// [1, 2]
~~~

Both intermediate operations are stateful, yet only `limit` is short-circuiting. `sorted` must have sufficient input data to determine output. On an infinite source, `limit` placed after `sorted` cannot "save" the pipeline.

### Scenario C — Combining `filter` and `anyMatch`

~~~java
boolean result = java.util.Arrays.asList(1, 2, 3, 4, 5)
    .stream()
    .filter(n -> n % 2 == 0)
    .anyMatch(n -> n >= 4);
// true
~~~

`filter` is stateless; `anyMatch` is a short-circuiting terminal. It can return true upon seeing `4` without inspecting `5` in this sequential pipeline.

### Scenario D — `distinct` Before `limit`

~~~java
java.util.List<Integer> result =
    java.util.Arrays.asList(2, 2, 2, 4, 4, 6, 8)
        .stream()
        .distinct()
        .limit(2)
        .collect(java.util.stream.Collectors.toList());
// [2, 4]
~~~

`distinct` remembers seen values and `limit` counts results **after `distinct`**. Therefore enough elements must be inspected to see **two distinct values**, not just the first two source elements.

### Scenario E — `limit` Before `distinct`

~~~java
java.util.List<Integer> result =
    java.util.Arrays.asList(2, 2, 2, 4, 4, 6, 8)
        .stream()
        .limit(2)
        .distinct()
        .collect(java.util.stream.Collectors.toList());
// [2]
~~~

Here `limit(2)` takes `2,2`, then `distinct` collapses them to a single value. Pipelines D and E are **not equivalent**.

### Scenario F — Invalid Arguments

~~~java
// When the terminal triggers the operation, negative values are invalid:
// Stream.of(1, 2, 3).limit(-1);
// Stream.of(1, 2, 3).skip(-2);
~~~

`limit` and `skip` accept non-negative integers; passing negative values throws `IllegalArgumentException`. Never pass unvalidated user offsets/page sizes straight into a pipeline.

## 13. Performance, Memory, and Choosing Pipelines

There is no rule saying "stateful is always bad" or "parallel is always fast." Choose operations by **business semantics** first, then benchmark real cases:

1. **Push reasonable filters ahead of an expensive sort**, if reordering preserves semantics, to reduce the number of elements sorted.
2. If you only need top-k, evaluate a heap/selection algorithm rather than always doing `sorted().limit(k)` on massive datasets; ensure you preserve comparator, tie-breaking, and contract.
3. **`distinct` can consume memory proportional to unique values**; for very large or unbounded data, define a clear size/resource strategy.
4. **`skip(offset)` with large offsets** still traverses skipped elements; on large sources or DB pagination, consider paginating at the source/data store rather than streaming everything and skipping.
5. With **ordered parallel streams**, `distinct`/`limit`/`skip` can incur overhead due to stable encounter order. Drop order only when correctness is guaranteed.
6. If the source is I/O, stream traversal may open resources; use `try-with-resources` when a Stream requires closing (e.g., `Files.lines`). Do not assume short-circuiting auto-closes resources; close the stream per the source contract.
7. Avoid pipelines on infinite sources placed before **blocking stateful operations** that cannot complete.
8. Benchmark with warm-up and representative workloads; never judge speed from one small run or thread counts observed via `peek`.

Example protecting resources when only the first matching line is needed:

~~~java
// Java 8+, fragment inside a method handling IOException:
try (java.util.stream.Stream<String> lines =
         java.nio.file.Files.lines(path)) {
    java.util.Optional<String> found = lines
        .filter(s -> s.startsWith("ERROR"))
        .findFirst();
    // Use found; stream is closed after the block.
}
~~~

`findFirst` can stop traversal early, yet it **does not replace** `close()` for I/O-created streams. With normal `List` streams, `close` is usually unnecessary for external resources.

## 14. Common Mistakes and Fixes

| Misconception | Correct Fact |
| --- | --- |
| "Stateful means short-circuiting." | `sorted` and `distinct` are stateful but not short-circuiting; `limit` is both stateful and short-circuiting |
| "`skip(n)` truncates an infinite stream to finite." | `skip` only drops a prefix of `n` elements; the remainder can still be infinite |
| "Placing `limit` after `sorted` suffices for an infinite stream." | `sorted` must inspect the entire input source first, so it never finishes |
| "`takeWhile` is the same as `filter`." | On an ordered stream, `takeWhile` processes a prefix; `filter` keeps matching elements at any position |
| "`dropWhile` short-circuits." | `dropWhile` is stateful, yet lets elements after the prefix pass through |
| "`map` always runs as soon as it is called." | Intermediate operations are lazy; the terminal starts consumption |
| "`peek` is always called on every element." | Optimizer or short-circuiting can omit calls |
| "`findAny` in parallel returns the first element." | No such guarantee; use `findFirst` if encounter order is mandatory |
| "Adding `unordered()` never changes semantics." | It can change selected elements and stability; use only when order does not matter |
| "A lambda using a mutable counter is safe because `map` is stateless." | The operation is stateless, yet a lambda with shared mutable state is flawed design |
| "Having a short-circuit guarantees an infinite stream finishes." | Only makes it possible; an unmet condition or preceding blocking stage can still fail to terminate |
| "You can reuse a stream after a terminal operation." | Streams are single-use; create a new stream from the source |
| "Parallel is guaranteed to be faster." | Stateful barriers, ordering, and thread scheduling can slow it down |
| "`Collectors.toList()` always returns a mutable `ArrayList`." | The API does not promise a concrete implementation or mutability |

### Code Review Checklist

- [ ] Is the source finite or potentially infinite; can the terminal operation bound it?
- [ ] Are intermediate operations classified as stateless/stateful, and are there barriers or large buffers?
- [ ] Is short-circuiting placed before or after any blocking stateful stage?
- [ ] Is encounter order needed? Are `findFirst` vs. `findAny` used appropriately?
- [ ] Are predicates/mappers/comparators non-interfering and independent of mutable shared state?
- [ ] Is critical logic kept out of `peek`, with no assumptions about lambda invocation counts?
- [ ] Are I/O stream resources closed even when short-circuiting occurs?
- [ ] Are `limit/skip` bounds non-negative and validated?
- [ ] Is each Stream consumed only once?
- [ ] Are APIs matched to the release: `takeWhile`/`dropWhile` Java 9+ only, `Stream.toList()` Java 16+ only?
- [ ] If using parallel, have correctness, ordering, memory, and performance all been verified on real data?

## 15. Exercises and Answer Guidelines

**Exercise 1 — Classification.** For `filter`, `map`, `distinct`, `sorted`, `limit`, `skip`, `findFirst`, `anyMatch`, make a table of stateless/stateful/intermediate/terminal/short-circuit. Core answer: `filter`/`map` stateless intermediate; `distinct`/`sorted`/`skip` stateful non-short-circuiting intermediate; `limit` stateful short-circuiting intermediate; `findFirst`/`anyMatch` short-circuiting terminal.

**Exercise 2 — Operation order.** Compute the result of `Stream.of(5,1,4,2,3).limit(2).sorted()` vs. `sorted().limit(2)`. Answer: `[1,5]` and `[1,2]`; the two pipelines are not equivalent.

**Exercise 3 — `distinct` vs. `limit`.** On `[2,2,2,4,4,6]`, compute `distinct().limit(2)` vs. `limit(2).distinct()`. Answer: `[2,4]` and `[2]`.

**Exercise 4 — Early stop on a finite set.** From `1..100`, find a number divisible by 13 using `anyMatch`. Answer: true; on a sequential stream it can stop upon encountering 13. Do not use a side-effect variable to treat invocation counts as an API contract.

**Exercise 5 — Empty stream.** Predict `anyMatch`, `allMatch`, `noneMatch` on `Stream.empty()`. Answer: false/true/true.

**Exercise 6 — Infinite source.** Explain why `Stream.iterate(0,n->n+1).sorted().limit(5).collect(...)` does not complete under the normal model. Answer: blocking stateful sort requires the entire source; change to `limit(5).sorted()` if the intent is to sort the first five elements.

**Exercise 7 — Java 9+ prefix.** Given `[1,2,0,3,4]`, compute `takeWhile(n>0)`, `dropWhile(n>0)`, and `filter(n>0)` on an ordered stream. Answer: `[1,2]`, `[0,3,4]`, `[1,2,3,4]`.

**Exercise 8 — Parallel ordering.** Compare `findFirst`/`findAny` on a parallel stream backed by a `List`. Conclusion: `findFirst` preserves the first in encounter order; `findAny` makes no guarantee on which element is returned. Do not write tests asserting a fixed `findAny` result when multiple elements match.

**Exercise 9 — Debugging.** Explain why `stream.peek(System.out::println).count()` does not necessarily print every element from a `List`. Answer: the optimizer can use the known size to return `count` without calling `peek`.

**Exercise 10 — Side effects.** Fix `parallelStream().forEach(sharedArrayList::add)`. Answer: use `collect(Collectors.toList())` (with appropriate ordering requirements) or a properly designed collector; do not mutate a non-thread-safe list from multiple tasks.

**Exercise 11 — Pagination.** On ordered `1..10`, compute `skip(3).limit(4)`. Answer: `[4,5,6,7]`; `skip` does not short-circuit, but `limit` placed afterward makes the output finite.

**Exercise 12 — I/O stream.** Write a `try-with-resources` using `Files.lines`, `filter`, and `findFirst`. Show that the stream is closed when leaving scope, even when `findFirst` stops early.

**Exercise 13 — Algorithm choice.** You need the top 100 highest-scoring records out of 10 million records. State when `sorted().limit(100)` is semantically valid, and why a top-k heap can reduce memory/cost if data, comparator, and tie-breaking allow.

**Exercise 14 — New runtime, old syntax.** Write a `takeWhile`/`dropWhile` example under `javac --release 8` and observe the compile error. Change the target to Java 17 or newer supported by the project; explain the difference between Stream's introduction in Java 8 and operations added in Java 9.

**Passing criteria:** You do not equate stateful with short-circuiting; you accurately predict results when swapping `sorted`/`limit` and `distinct`/`limit`, understand laziness and side effects, analyze infinite sources, preserve ordering semantics in parallel streams, and run the program in Section 11 matching all **12 lines of stdout**.

## 16. Authoritative Documentation Still Applicable

- **Java SE 25, package `java.util.stream`** — pipelines, stateless/stateful, short-circuiting, non-interference, ordering, side effects: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html
- **Java SE 25, `java.util.stream.Stream`** — Javadoc for `filter`, `map`, `distinct`, `sorted`, `limit`, `skip`, `takeWhile`, `dropWhile`, `findFirst`, `findAny`, `anyMatch`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html
- **Dev.java — Intermediate operations** (modern Java learning documentation): https://dev.java/learn/api/streams/intermediate-operation/
- **Java SE 25, `BaseStream`** — encounter order and sequential/parallel: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/BaseStream.html
- **Java SE 25, `Collectors`** — collectors and result contracts: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html

**Remember:** **Stateless/stateful** describes how much state an *intermediate stage* needs to maintain during processing; **short-circuiting** describes *the capability to stop without consuming the entire source*. Check all three factors — **stage type, encounter order, and termination condition** — before optimizing a pipeline, especially with infinite sources or parallel streams.

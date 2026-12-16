# Laziness and When Element Traversal Begins

A Java Stream snippet often looks as though elements are processed right when we write `filter`, `map`, or `peek`. In reality, **most intermediate transformations in the Stream API are lazy**: they primarily describe a *pipeline*, while element traversal usually begins only when a **terminal operation** requests a result.

Understanding evaluation timing accurately matters more than memorizing API names. It helps predict why a lambda has not run yet, why `findFirst` does not read the entire source, why `sorted` may have to wait for many elements, why `count()` sometimes does not invoke `map`, and why putting I/O or mutation inside `peek` is a dangerous design.

This lesson belongs to the **Stream API** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will connect laziness to higher-order functions, composition of pure transformations, immutable data, and side-effect boundaries. Examples use Java 17 and later and explicitly note Java 9/16 cases; no external libraries beyond the JDK are needed.

**Learning objectives:** After this lesson, you can distinguish source, intermediate operations, and terminal operations; determine **when traversal starts**, **the order and extent of element evaluation**; explain short-circuiting, stateful operations, and Stream optimizations; use resource-backed Streams with proper lifecycle management; and write pipelines that avoid relying on callback side effects.

> **Key idea:** “Streams are lazy” does not mean “no work happens when creating a Stream”, nor does it mean “every element will eventually be traversed”. What is primarily deferred is **consuming elements through the pipeline**; the actual amount of work is determined by the terminal operation, intermediate stages, and source characteristics.

## 1. The Three Parts of a Pipeline

A Stream pipeline has three components:

1. **Source:** a list, array, generator, file, `Spliterator`, etc.
2. **Intermediate operations:** `filter`, `map`, `flatMap`, `distinct`, `sorted`, `limit`, `peek`...
3. **A terminal operation:** `toList`, `collect`, `reduce`, `findFirst`, `anyMatch`, `count`, `forEach`...

~~~text
source                  intermediate stages                    terminal
  |                           |                                   |
  v                           v                                   v
List<Integer> ----> filter(even) ----> map(square) ----> toList()
                          \                /
                            lazy pipeline

When building the pipeline: primarily stores transformation structure.
At the terminal operation: requests the result; the source can be traversed.
~~~

Example:

~~~java
import java.util.List;

List<Integer> numbers = List.of(1, 2, 3, 4, 5, 6);

List<Integer> squaresOfEven = numbers.stream()
        .filter(n -> n % 2 == 0)
        .map(n -> n * n)
        .toList();

System.out.println(squaresOfEven); // [4, 16, 36]
~~~

In this expression:

- `numbers.stream()` creates a Stream from the list.
- `filter` and `map` are **intermediate**: each returns a Stream allowing further steps to be chained.
- `toList()` is **terminal**: it requests materializing the result into a list.

**Do not assume by default** that `filter` traverses the entire list to build a temporary list, and then `map` traverses that temporary list. For many sequential pipelines, Stream can **fuse stages** and process each element through multiple stages in a single pass.

## 2. Experiment: Lambdas in Intermediate Operations Are Not Invoked Immediately

To observe the difference, we use `System.out.println` **strictly as an experimental tool**. In business design, callbacks producing side effects are not a good default choice.

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<Integer> pipeline = List.of(1, 2, 3).stream()
        .map(n -> {
            System.out.println("map " + n);
            return n * 10;
        });

System.out.println("Pipeline created");
// Up to here, there are no "map 1", "map 2", "map 3" lines.

List<Integer> result = pipeline.toList();

System.out.println(result); // [10, 20, 30]
~~~

With a typical sequential Stream in this example, we observe:

~~~text
Pipeline created
map 1
map 2
map 3
[10, 20, 30]
~~~

The distinction: **the `map(...)` method call itself occurred**, but **the lambda body passed to `map` was not yet evaluated on elements**. It is called when `toList()` needs to obtain the results.

Without a terminal operation, the callback may never run at all:

~~~java
Stream<Integer> neverConsumed = List.of(1, 2, 3).stream()
        .map(n -> {
            System.out.println("This might never run");
            return n + 1;
        });

// No terminal operation is called.
// No request to traverse elements.
~~~

**Caution:** A Stream is not required to keep every intermediate operation in its execution plan. Implementations are permitted to elide certain callback calls when they can prove those calls do not affect the result under the Stream contract. A later section examines the `count()` example.

## 3. Things That Still Happen Immediately When Building a Pipeline

The statement “Streams are lazy” is easily over-interpreted. Java still evaluates **method arguments and expressions outside lambdas** under normal language rules.

~~~java
import java.util.List;
import java.util.function.Function;

static Function<Integer, Integer> createMapper() {
    System.out.println("Create mapper");
    return n -> {
        System.out.println("Map " + n);
        return n * 2;
    };
}

// Inside a method body:
var pipeline = List.of(1, 2, 3).stream()
        .map(createMapper());

System.out.println("Pipeline created");
~~~

`createMapper()` runs **immediately**, because Java must evaluate the argument to pass to `map`. However, the body of the returned lambda `n -> ...` has not yet executed.

Similarly, this statement executes I/O **before the Stream is used**:

~~~java
// Does not defer the readAllLines call:
// var stream = Files.readAllLines(path).stream();
~~~

`Files.readAllLines(path)` reads and materializes the data before a Stream is obtained from the list. Laziness of subsequent intermediate operations **does not undo** the cost already incurred at source creation.

With a file source such as `Files.lines(path)`, **opening the file resource** can happen when calling `Files.lines`, whereas line contents are fetched lazily during consumption. Hence, we must distinguish *opening a resource* from *traversing elements*.

## 4. When Traversal Begins and Demand-Driven Evaluation

With a standard `List` source, element traversal is usually requested when the terminal operation starts. For example:

~~~java
import java.util.List;
import java.util.stream.Stream;

List<String> names = List.of("An", "Bình", "Chi");

Stream<String> selected = names.stream()
        .filter(name -> name.length() >= 3);

// Not yet traversing elements to filter.
boolean hasName = selected.findAny();
// From here the pipeline is consumed to find a matching element.
~~~

`findAny` only needs **one matching element**, not necessarily all elements. On this specific sequential Stream, searching may stop after encountering `"Bình"`. Yet `findAny` does not guarantee choosing the first element on ordered sources; if you need the first element in *encounter order*, use `findFirst`.

A useful perspective:

\[
\text{Result}
=
\operatorname{terminal}
\bigl(\operatorname{pipeline}(\operatorname{source})\bigr).
\]

Intermediate operations define **how the flow transforms**; the terminal operation decides **when and how many** results are needed.

This means two different terminal operations on **two fresh Streams from the same source** can consume different numbers of elements, even when `filter`/`map` stages are identical.

## 5. Pipelines Are Often Fused Element by Element

Consider an example observing processing order in a sequential stream:

~~~java
import java.util.List;

var result = List.of(1, 2, 3).stream()
        .filter(n -> {
            System.out.println("filter " + n);
            return n > 1;
        })
        .map(n -> {
            System.out.println("map " + n);
            return n * 10;
        })
        .toList();

System.out.println(result);
~~~

With a typical sequential Stream implementation, the observable order can be:

~~~text
filter 1
filter 2
map 2
filter 3
map 3
[20, 30]
~~~

This illustrates **fusion** (combining stages), instead of traversing the entire source once per stage. Distinguish **the order data is logically traversed** from **guarantees on callback side effects**: the Stream API does not promise that every intermediate operation is always invoked an exact number of times or with an identical log order under all optimizations.

From a functional programming mindset, `filter` and `map` with **pure** callbacks are much easier to reason about because we do not need to rely on exact callback execution timing.

### Logical Processing Model

~~~text
n = 1 -> filter(false) -> dropped
n = 2 -> filter(true)  -> map(2) -> 20
n = 3 -> filter(true)  -> map(3) -> 30
                                   |
                                   v
                              [20, 30]
~~~

The output set does not depend on whether a manual loop or a pipeline is used, provided transformations are equivalent and have no observable side effects.

## 6. Short-Circuiting: Stopping Early Once Enough Information Is Known

A **short-circuiting terminal operation** can return a result without traversing the entire source.

| Terminal operation | Condition enabling early stop |
| --- | --- |
| `findFirst()` | Found the first element in encounter order |
| `findAny()` | Found one element |
| `anyMatch(p)` | Found an element satisfying `p` |
| `allMatch(p)` | Found an element **not** satisfying `p` |
| `noneMatch(p)` | Found an element satisfying `p` |

Example:

~~~java
import java.util.List;

boolean hasNegative = List.of(4, 5, -1, 9, -3).stream()
        .anyMatch(n -> {
            System.out.println("Checking " + n);
            return n < 0;
        });

System.out.println(hasNegative); // true
~~~

In a sequential pipeline without special stages, once `anyMatch` encounters `-1` it has enough information to return `true`; values `9` and `-3` do not need to be checked.

**Note:** early termination is a semantic capability of the operation, not a promise on predicate invocation counts under every parallel/optimizer configuration. If a callback causes side effects, do not make log counts part of your business contract.

### First Element vs. Arbitrary Element

~~~java
import java.util.Optional;

Optional<Integer> first = List.of(8, 4, 6).stream()
        .findFirst(); // Optional[8]

Optional<Integer> any = List.of(8, 4, 6).parallelStream()
        .findAny(); // Could be 8, 4, or 6.
~~~

When a source has **encounter order**, `findFirst` must respect that order. `findAny` can take advantage of choosing any element freely, especially in parallel streams. Do not write a test asserting `findAny() == 8` if the API does not guarantee it.

## 7. `limit`, `skip`, and Infinite Sources

A **short-circuiting intermediate operation** such as `limit(n)` can bound the number of output elements that need to be produced from the source.

~~~java
import java.util.List;
import java.util.stream.Stream;

List<Integer> firstFive = Stream
        .iterate(1, n -> n + 1)
        .map(n -> n * 10)
        .limit(5)
        .toList();

System.out.println(firstFive);
// [10, 20, 30, 40, 50]
~~~

`Stream.iterate(1, n -> n + 1)` can logically generate an infinite sequence. `limit(5)` makes the consumption finite.

However, an infinite source **without a bound** may never terminate:

~~~java
// Do not do this without a termination strategy:
// Stream.iterate(1, n -> n + 1).toList();
~~~

`skip(n)` skips `n` elements, though it typically still has to advance past them to reach the next element unless the source supports an appropriate optimization.

~~~java
var values = Stream.iterate(1, n -> n + 1)
        .skip(3)
        .limit(4)
        .toList();

System.out.println(values); // [4, 5, 6, 7]
~~~

**Stage ordering affects how many elements are processed:**

~~~java
// Take at most 5 numbers, then keep only even ones:
var a = Stream.iterate(1, n -> n + 1)
        .limit(5)
        .filter(n -> n % 2 == 0)
        .toList(); // [2, 4]

// Take 5 even numbers:
var b = Stream.iterate(1, n -> n + 1)
        .filter(n -> n % 2 == 0)
        .limit(5)
        .toList(); // [2, 4, 6, 8, 10]
~~~

`limit` and `filter` **cannot be arbitrarily swapped**. Transformations in functional programming have composition laws, but a rewrite is valid only when both expressions share the same semantics.

## 8. `takeWhile` and `dropWhile`: Condition-Based Stopping

Java 9 added `takeWhile` and `dropWhile`. On a source **with encounter order**, they operate on a **prefix** of the stream:

~~~java
import java.util.List;

List<Integer> numbers = List.of(2, 4, 6, 7, 8, 10);

var beforeOdd = numbers.stream()
        .takeWhile(n -> n % 2 == 0)
        .toList(); // [2, 4, 6]

var afterPrefix = numbers.stream()
        .dropWhile(n -> n % 2 == 0)
        .toList(); // [7, 8, 10]
~~~

Do not confuse `takeWhile` with `filter`:

- `filter` keeps **every element matching the condition** as elements are traversed.
- `takeWhile` on an ordered source keeps the **longest contiguous prefix** matching the condition, stopping upon encountering the first failing element.
- `dropWhile` discards the matching prefix and keeps everything afterward, including later elements that match the predicate.

In an **unordered stream**, especially in parallel, the subset selection semantics of `takeWhile`/`dropWhile` differ from a “prefix” on an ordered list; do not depend on an order that the source does not guarantee.

## 9. Not Every Intermediate Operation Can Pass Elements Through Immediately

Operations like `map` and `filter` are called **stateless intermediate operations**: processing one element requires no memory of other elements.

Conversely, `sorted`, `distinct`, and certain order-bounded operations are **stateful intermediate operations**, because to work properly they may need to maintain state about previously seen elements.

~~~java
import java.util.List;

var ordered = List.of(9, 1, 7, 3).stream()
        .sorted()
        .limit(2)
        .toList();

System.out.println(ordered); // [1, 3]
~~~

Even though only two output elements are needed, `sorted()` on an unsorted list source **must know about the other elements** to correctly select the two smallest ones. Implementations typically collect or sort data before downstream receives enough output.

Compare:

~~~java
var firstTwoSorted = List.of(9, 1, 7, 3).stream()
        .limit(2)
        .sorted()
        .toList();

System.out.println(firstTwoSorted); // [1, 9]
~~~

`sorted().limit(2)` and `limit(2).sorted()` **differ in meaning**, not just in performance.

### `distinct` May Need to Remember Seen Values

~~~java
var unique = List.of(1, 1, 2, 3, 2).stream()
        .distinct()
        .toList();

System.out.println(unique); // [1, 2, 3]
~~~

To deduplicate, `distinct` may need memory proportional to seen values. In parallel streams, preserving encounter order with `distinct` can add coordination overhead. Laziness **does not mean** constant memory usage across every pipeline.

### `flatMap` Also Affects Work Volume

One input element can produce many output elements. A downstream `limit` can stop early, yet exactly how many elements from secondary sources get generated depends on implementation and stage ordering.

~~~java
var words = List.of("ab", "cd").stream()
        .flatMap(word -> word.chars().mapToObj(c -> (char) c))
        .limit(3)
        .toList();

System.out.println(words); // [a, b, c]
~~~

Do not assume every `flatMap` consumes all substreams completely before returning results; nor should you rely on supplier call counts or side effects of substreams.

## 10. `count()` May Return Without Invoking `map`/`peek`

This is an important trap when observing pipelines. With a known-size source such as a `List`, `count()` **can compute the element count directly** if the pipeline does not alter element count.

~~~java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

long count = List.of("a", "b", "c").stream()
        .map(s -> {
            calls.incrementAndGet();
            return s.toUpperCase();
        })
        .count();

System.out.println(count);       // 3
// calls may be 0 because map can be elided.
~~~

There is no bug in Java if `map` does not run in this example. The contract of `count()` only requires **returning the correct element count**, not executing every side effect placed in intermediate stages. Java 9 and later include such optimizations for eligible pipelines.

Similarly:

~~~java
var count = List.of(1, 2, 3).stream()
        .peek(System.out::println)
        .count(); // May print nothing at all.
~~~

**Never use `peek` or `map` to “force” audit logging, billing, sending emails, or incrementing a business counter**. If the application must execute meaningful side effects, place them in an orchestration flow with its own contract, not inside intermediate callbacks that Stream is allowed to elide.

A `filter` normally changes element count so `count()` must determine how many elements survive; however, the actual work done still depends on source properties and optimizations. The point is not “every `filter` always calls its predicate exactly N times”, but **do not reason about side effects beyond the pipeline's result contract**.

## 11. `peek`: An Observation Tool, Not a Home for Business Logic

`peek` takes a `Consumer<T>` and returns a Stream. It is commonly used to inspect elements flowing through a pipeline:

~~~java
var result = List.of(1, 2, 3).stream()
        .peek(n -> System.out.println("Source: " + n))
        .map(n -> n * 2)
        .toList();
~~~

When the stream is consumed and stages run normally, log lines appear as elements flow past. However, the Stream specification allows **optimizing away stages** if the result is unaffected. With short-circuiting, only part of the source may be traversed; with parallel streams, log order may differ from result order.

Therefore:

- Use `peek` deliberately for **debugging**, never for business logic.
- Do not treat log line counts as proof of how many elements had to be processed.
- For data-producing pipelines, test **output values** rather than relying on stage side effects.
- If reliable auditing is needed, separate it into an explicit I/O step with proper error handling, retries, and exactly-once semantics per system design.

`peek` is not a data transformation like `map`; it only observes values, and that observation must not be a dependency for business correctness.

## 12. Lazy Does Not Mean Caching: A Stream Is Consumed Only Once

A Stream **is not a precomputed list of cached results**, nor is it a source that can be re-iterated indefinitely via the same Stream object.

~~~java
import java.util.stream.Stream;

Stream<Integer> stream = Stream.of(1, 2, 3);

long count = stream.count(); // 3

// INVALID AT RUNTIME:
// var values = stream.toList();
// Can throw IllegalStateException: stream has already been operated upon or closed.
~~~

After a terminal operation, the Stream has been consumed; to run another pipeline, create a **new Stream** from the source.

~~~java
import java.util.List;

List<Integer> source = List.of(1, 2, 3);

long total = source.stream().mapToLong(Integer::longValue).sum();

List<Integer> doubled = source.stream()
        .map(n -> n * 2)
        .toList();
~~~

Here `source` is an immutable list and can create multiple independent Streams. Do not store a single `Stream` as a reusable data field.

If you need to **reuse results** without rerunning transformations, materialize them into an appropriate structure:

~~~java
List<Integer> cached = source.stream()
        .map(n -> n * 2)
        .toList();

// cached can be read many times.
System.out.println(cached.size());
System.out.println(cached.get(0));
~~~

`Stream.toList()` (Java 16+) returns an **unmodifiable** list. However, the list can still hold **mutable element objects**; `toList()` does not automatically deep-copy every element.

## 13. Resource-Backed Sources: `Files.lines` and `try-with-resources`

When the source is a file, distinguish:

1. **Opening the source:** may occur right when calling `Files.lines(path)`.
2. **Reading/parsing lines:** usually happens as the terminal operation consumes the Stream.
3. **Closing the source:** must be explicitly managed, even on early termination or error.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

static List<String> readFirstNonBlankLines(
        Path path,
        long maxLines
) throws IOException {
    if (maxLines < 0) {
        throw new IllegalArgumentException("maxLines must be non-negative");
    }

    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(line -> !line.isBlank())
                .limit(maxLines)
                .toList();
    }
}
~~~

Using `try-with-resources` guarantees closing the Stream and underlying resource upon leaving the scope, **even when taking only a few lines**.

Key points to remember:

- `Files.lines(path)` can throw a **checked `IOException` upon opening**.
- I/O errors occurring **during lazy consumption** of a Stream can be reported via **`UncheckedIOException`**.
- Do not return a file-backed Stream out of a `try` block that closes the resource before the caller consumes it.
- Not every Stream from a `List` or array needs closing; close management is crucial for `Files.lines`, JDBC, sockets, and resource-holding sources.
- `findFirst` or `limit` can stop traversal early, yet **do not replace closing the resource**.

### Avoid Returning a Stream Whose Source Has Already Closed

~~~java
// Counterexample: Returned Stream depends on a closed source.
//
// static Stream<String> broken(Path path) throws IOException {
//     try (Stream<String> lines = Files.lines(path)) {
//         return lines.filter(s -> !s.isBlank());
//     }
// }
//
// Caller consuming the stream after close -> can fail.
~~~

If you want the caller to process the Stream, the API contract must specify **who is responsible for closing**. Another option is executing the terminal operation within the resource-management scope and returning the materialized value.

## 14. Short-Circuiting Does Not Cancel External Side Effects

`findFirst` or `limit(3)` can reduce the number of elements retrieved, but that does not mean **already-started external tasks get canceled**.

If a `map` lambda calls an API, opens a file, or mutates a database, stopping the pipeline does not guarantee rollback mechanisms for those operations. In a parallel stream, multiple tasks may already have started before the termination condition is met.

~~~java
// Unsuitable for business logic with significant side effects:
//
// boolean paid = orders.parallelStream()
//     .map(order -> chargeCreditCard(order))
//     .anyMatch(PaymentResult::successful);
~~~

For payment charging, you must explicitly manage **transactions, idempotency keys, retries, cancellations, and per-request outcomes**. Do not infer “only one charge happened” from `anyMatch`.

The functional programming idea here is **separating pure decisions** (`order -> eligibility`) from **executing side effects** (submitting payment requests). Streams fit data transformation, selection, and aggregation; high-reliability effects should have dedicated orchestration steps.

## 15. Parallel Streams Change the Traversal Plan

With `parallelStream()` or `.parallel()`, the runtime can split data and process across multiple threads. However:

- `parallel()` **does not run the pipeline** before a terminal operation is invoked.
- The **callback evaluation order** is not necessarily the element encounter order.
- Results of some terminal operations must still respect encounter order if required by contract, such as `toList()` on an ordered source; that does not mean log order is preserved.
- `findAny`, `unordered()`, and some limiting operations can benefit from not having to preserve order.
- Stateful operations like `sorted` and `distinct` may require extra memory, synchronization, or coordination barriers.
- Side effects on shared mutable structures can cause race conditions.

Example avoiding updating a shared list inside a callback:

~~~java
import java.util.List;

// Unsafe:
// List<Integer> output = new ArrayList<>();
// List.of(1, 2, 3).parallelStream()
//     .forEach(n -> output.add(n * 2));

// Let Stream collect the result instead:
List<Integer> output = List.of(1, 2, 3).parallelStream()
        .map(n -> n * 2)
        .toList();

System.out.println(output); // [2, 4, 6]
~~~

`toList()` returns results in the encounter order of the ordered source, even though `map` may run on different threads. Do not use `System.out.println` order inside `map` to verify result correctness.

### Parallel Is Not Automatically Faster

For small pipelines or very cheap operations, the cost of splitting work, synchronizing, and combining results can exceed the gains. With blocking I/O, using a parallel Stream can have unpredictable impact on the thread pool. Deciding to run in parallel must be grounded in **data size, per-element cost, resources, and real measurements**.

## 16. When to Use Loops Instead of Streams?

A loop can be a better choice when:

- A complex workflow requires an explicit **side-effect ordering** constraint.
- Step-by-step stopping, resource management, or error recovery makes Stream code harder to read.
- Tight control over allocations/memory is needed on a hot path.
- Operations involve complex data dependencies poorly expressed with `map`/`filter`.

Example of a pure search with a loop:

~~~java
import java.util.List;
import java.util.Optional;

static Optional<Integer> firstEven(List<Integer> values) {
    for (int value : values) {
        if (value % 2 == 0) {
            return Optional.of(value);
        }
    }
    return Optional.empty();
}
~~~

Stream version:

~~~java
static Optional<Integer> firstEvenStream(List<Integer> values) {
    return values.stream()
            .filter(value -> value % 2 == 0)
            .findFirst();
}
~~~

Both express the same meaning when `values` is valid, unmodified during traversal, and has encounter order. Stream highlights **the selection condition and target result**; loops can be easier to read when algorithms need multi-step state management or error handling.

**Do not equate Streams with the definition of functional programming.** It is merely an API supporting declarative data processing; the core principles are pure transformations, immutability, and clear composition semantics.

## 17. Testing Laziness and Testing Results

When verifying whether an API you wrote defers work until a terminal operation, you can use a counter **in tests**, without turning that counter into part of business results.

~~~java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

AtomicInteger calls = new AtomicInteger();

Stream<Integer> pipeline = List.of(1, 2, 3).stream()
        .filter(n -> {
            calls.incrementAndGet();
            return n > 1;
        });

System.out.println(calls.get()); // 0, no terminal operation yet.

List<Integer> output = pipeline.toList();
System.out.println(output);       // [2, 3]
~~~

The experiment shows **when** a callback can be called in this scenario. However, do not write tests for arbitrary pipelines asserting `map` or `peek` must run exactly `N` times, since optimizers can skip stages that do not affect the result.

### Data-Driven Correctness Testing

| Scenario | What should be verified |
| --- | --- |
| No terminal operation | Pipeline has not been requested for consumption |
| `filter` then `toList` | Output value set is correct |
| `findFirst` | First matching element in encounter order |
| `findAny` in parallel | Result belongs to the permitted set, without forcing one position |
| `sorted().limit(n)` | First `n` values of the sorted set |
| `limit(n).sorted()` | Sorts at most the first `n` elements |
| `count` with `SIZED` source | Correct count; no expectation of side effects in `map` |
| `Files.lines` source | Resource closed on success, error, and early termination |
| Parallel pipeline | Valid result; no reliance on callback log order |

This testing style stays close to **semantic reasoning**, rather than relying on implementation details of a particular JVM version.

## 18. Common Misconceptions

| Claim | Accurate understanding |
| --- | --- |
| “Calling `map` performs mapping right away.” | `map` returns an intermediate Stream; callbacks usually run at a terminal operation. |
| “Creating a Stream does nothing at all.” | Arguments outside lambdas evaluate immediately; I/O sources can open right away. |
| “Each stage processes the whole source before the next stage.” | Stateless stages can typically be fused element by element. |
| “Terminal operations always traverse the whole Stream.” | Short-circuiting can stop early; some optimizations may skip traversing the source. |
| “`count()` always invokes `peek` and `map`.” | With known-size sources, callbacks that do not affect element count can be elided. |
| “`limit(5)` always makes the pipeline read only 5 elements.” | Earlier stages like `filter` or `sorted` may need more elements. |
| “`sorted().limit(2)` and `limit(2).sorted()` are identical.” | No, limiting before vs. after sorting has different semantics. |
| “`peek` is suitable for sending business events.” | No, callbacks may be elided or run out of order. |
| “A Stream can be reused many times like a List.” | A Stream has a single-consumption lifecycle; create a fresh Stream from the source when needed. |
| “`Stream.toList()` creates a mutable list.” | From Java 16, the returned list cannot be structurally modified via its API. |
| “`Files.lines` opens the file only when the terminal runs.” | Opening the resource can occur when calling `Files.lines`; reading lines is evaluated lazily. |
| “Early stopping automatically cancels all started I/O.” | No; cancellation and resource management are separate responsibilities. |
| “`parallel()` guarantees faster execution.” | Performance depends on data size, stages, and coordination overhead. |
| “Using Streams means code is automatically pure.” | Lambdas can still perform I/O or mutate shared state. |

## 19. Practice Exercises

**Exercise 1 — Determine execution timing.** Given `Stream<Integer> s = List.of(1,2,3).stream().map(n -> n * 2)`. At this line, have the multiplications necessarily executed? What changes when `s.toList()` is called?

**Exercise 2 — Expressions outside lambdas.** Given `map(createMapper())`, where `createMapper()` logs and returns a lambda. Does the log inside `createMapper()` happen when building the pipeline or when the terminal operation runs? What about the log inside the returned lambda?

**Exercise 3 — Early termination.** With source `List.of(3,5,8,10)`, call `anyMatch(n -> n % 2 == 0)`. What is the result? In a simple sequential pipeline, does `10` need to be checked?

**Exercise 4 — Reordering stages.** Compare `Stream.iterate(1,n->n+1).limit(5).filter(n->n%2==0)` with `Stream.iterate(1,n->n+1).filter(n->n%2==0).limit(5)`. What are the two output lists, and why do they differ?

**Exercise 5 — Stateful operations.** With `List.of(9,1,7,3)`, compute the results of `sorted().limit(2)` and `limit(2).sorted()`. Why might the first pipeline need to inspect more source elements?

**Exercise 6 — `peek` pitfalls.** A system puts `sendEmail(order)` inside `peek` and then calls `count()`. Why can't this be relied on to guarantee sending one email per order?

**Exercise 7 — Reusing a Stream.** After `stream.findFirst()`, can you call `stream.toList()` on the same variable? Rewrite it by creating fresh Streams from the same `List` source.

**Exercise 8 — I/O sources.** Distinguish file opening time from line consumption time when using `Files.lines(path)`. Write a `try-with-resources` block to take only three non-empty lines while still closing the resource.

**Exercise 9 — Parallelism.** Why is `parallelStream().forEach(sharedArrayList::add)` dangerous? How should you replace it to collect results? Can you rely on log order inside `map` to verify output element order?

**Exercise 10 — Choosing tools.** Write two versions finding the first even number: one with a `for` loop, one with `stream().filter(...).findFirst()`. State the conditions under which they are equivalent in value.

**Exercise 11 — `count` optimization.** Why might `List.of(1,2,3).stream().map(f).count()` not call `f`? If `f` writes mandatory audit records, where should this logic be moved?

**Exercise 12 — Infinite sources.** Generate the first five numbers from `Stream.iterate(1,n->n+1)`. What could happen if you drop `limit(5)` and call `toList()`? When using `takeWhile`, how does the result depend on the stopping condition?

**Reference answers:** Ex 1: mapper is not necessarily called at pipeline creation; terminal consumes to build the result. Ex 2: `createMapper()` runs immediately; the lambda body runs when requested during consumption and not elided. Ex 3: `true`, can stop at `8`. Ex 4: `[2,4]` and `[2,4,6,8,10]`. Ex 5: `[1,3]` and `[1,9]`; `sorted` must examine other elements. Ex 6: `count` can skip `peek`; extract auditing into I/O with its own contract. Ex 7: no; must create a new Stream. Ex 8: `Files.lines` opens the source, lines are pulled during consumption; use `try-with-resources`. Ex 9: race condition; use `map(...).toList()`, do not rely on callback order. Ex 10: same ordered source, equivalent predicate, no interfering mutation. Ex 11: source-size optimization; auditing does not belong in intermediate callbacks. Ex 12: may never terminate/exhaust resources; `limit`/`takeWhile` conditions must ensure finite termination.

---

**Remember:** In the Java Stream API, **intermediate operations typically defer element processing**, and the **terminal operation** is where pipeline consumption usually begins. However, a terminal can finish early, stateful stages may need to buffer many elements, and optimizers can elide callbacks that do not affect the result. Therefore, distinguish **pipeline construction time**, **resource opening time**, **element traversal time**, and **resource closing time**. Keep data-transforming callbacks as pure as possible, never place mandatory side effects inside `peek`/`map`, and choose Streams or loops based on clarity and execution contracts.
